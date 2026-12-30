#!/usr/bin/env python3
"""Grade one transaction-scheduling submission.  Stdout is one JSON object."""

import contextlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import types


DEFAULT_SPEC = Path("<data>/spec")
START = b"# EVOLVE-BLOCK-START\n"
END = b"# EVOLVE-BLOCK-END\n"
MAX_SUBMISSION_BYTES = 1_048_576
RUN_LIMIT_SECONDS = 600
RUN_MEMORY_BYTES = 4 * 1024**3
MAX_RESULT_BYTES = 1_048_576


# This runs in a separate process.  Its output is treated only as a schedule
# proposal; all validation and cost calculation happen in the grader process.
RUNNER = r'''
import contextlib
import ctypes
import importlib.util
import itertools
import json
import os
import platform
import random
import sys
import types

def lock_cpu_affinity():
    # Inherited by every later thread and child process.  An affinity mask
    # alone can otherwise be widened by the submitted program.
    syscall = {"x86_64": 203, "aarch64": 122}.get(platform.machine())
    if syscall is None:
        return
    class SockFilter(ctypes.Structure):
        _fields_ = [("code", ctypes.c_ushort), ("jt", ctypes.c_ubyte),
                    ("jf", ctypes.c_ubyte), ("k", ctypes.c_uint32)]
    class SockFprog(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort),
                    ("filter", ctypes.POINTER(SockFilter))]
    instructions = [SockFilter(0x20, 0, 0, 0)]  # Load syscall number.
    if platform.machine() == "x86_64":
        instructions.append(SockFilter(0x45, 1, 0, 0x40000000))  # Block x32 ABI.
    instructions += [SockFilter(0x15, 0, 1, syscall),
                     SockFilter(0x06, 0, 0, 0x00050001),  # EPERM
                     SockFilter(0x06, 0, 0, 0x7fff0000)]  # ALLOW
    array = (SockFilter * len(instructions))(*instructions)
    program = SockFprog(len(instructions), array)
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(38, 1, 0, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS
        raise OSError(ctypes.get_errno(), "PR_SET_NO_NEW_PRIVS failed")
    if libc.prctl(22, 2, ctypes.byref(program), 0, 0) != 0:  # SECCOMP_MODE_FILTER
        raise OSError(ctypes.get_errno(), "seccomp failed")

lock_cpu_affinity()
stage = os.environ.get("TXN_STAGE", "/work")
sys.path.insert(0, stage)
result_fd = os.dup(1)
null_fd = os.open(os.devnull, os.O_WRONLY)
os.dup2(null_fd, 1)  # Also suppress writes by C extensions and child processes.
os.close(null_fd)
safe_write = os.write
serialize = json.dumps

def emit(value):
    safe_write(result_fd, (serialize(value, separators=(",", ":")) + "\n").encode())

try:
    import numpy as np
except ModuleNotFoundError:  # Allows local smoke tests where numpy is absent.
    np = types.ModuleType("numpy")
    sys.modules["numpy"] = np
random.seed(int.from_bytes(os.urandom(16), "big"))
if hasattr(np, "random"):
    np.random.seed(int.from_bytes(os.urandom(4), "big"))

integer_types = (int,) + ((np.integer,) if hasattr(np, "integer") else ())
bool_types = (bool,) + ((np.bool_,) if hasattr(np, "bool_") else ())

def bounded_list(value, maximum):
    items = list(itertools.islice(iter(value), maximum + 1))
    if len(items) > maximum:
        raise ValueError("too many schedule elements")
    return items

try:
    with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        spec = importlib.util.spec_from_file_location("submitted_program", os.path.join(stage, "initial_program.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        result = module.get_random_costs()
    if not isinstance(result, (tuple, list)) or len(result) != 2:
        raise ValueError("get_random_costs returned wrong shape")
    schedules = bounded_list(result[1], 3)
    if len(schedules) != 3:
        raise ValueError("get_random_costs returned wrong schedule count")
    cleaned = []
    for schedule in schedules:
        entries = bounded_list(schedule, 100)
        if len(entries) != 100:
            raise ValueError("schedule has wrong length")
        if any(not isinstance(item, integer_types) or isinstance(item, bool_types) for item in entries):
            raise ValueError("schedule contains non-integer index")
        cleaned.append([int(item) for item in entries])
    emit({"schedules": cleaned})
except BaseException as exc:
    emit({"error": type(exc).__name__})
'''


class InvalidSubmission(Exception):
    pass


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def trusted_spec(spec_dir):
    try:
        import numpy  # noqa: F401
    except ModuleNotFoundError:  # The grading image has numpy; local smoke tests may not.
        sys.modules["numpy"] = types.ModuleType("numpy")
    original = (spec_dir / "initial_program.py").read_bytes()
    simulator = load_module("trusted_txn_simulator", spec_dir / "txn_simulator.py")
    workloads = load_module("trusted_workloads", spec_dir / "workloads.py")
    strings = [getattr(workloads, f"WORKLOAD_{i}") for i in (1, 2, 3)]
    return original, simulator.Workload, strings


def read_submission(path):
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as file:
        if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
            raise InvalidSubmission("submission is not a regular file")
        raw = file.read(MAX_SUBMISSION_BYTES + 1)
    if len(raw) > MAX_SUBMISSION_BYTES:
        raise InvalidSubmission("submission exceeds 1 MiB")
    return raw


def validate_source(raw, original):
    if original.count(START) != 1 or original.count(END) != 1:
        raise RuntimeError("invalid task markers in original program")
    first = original.index(START) + len(START)
    last = original.index(END)
    if first > last:
        raise RuntimeError("reversed task markers")
    prefix, suffix = original[:first], original[last:]
    if not raw.startswith(prefix) or not raw.endswith(suffix) or len(raw) < len(prefix) + len(suffix):
        raise InvalidSubmission("code outside evolve block changed")
    block = raw[len(prefix):len(raw) - len(suffix)]
    if b"EVOLVE-BLOCK-START" in block or b"EVOLVE-BLOCK-END" in block:
        raise InvalidSubmission("extra evolve marker")
    try:
        compile(raw, "initial_program.py", "exec")
    except (SyntaxError, ValueError, TypeError) as exc:
        raise InvalidSubmission(f"source does not compile: {type(exc).__name__}") from None


def relabel_workloads(strings):
    rng = secrets.SystemRandom()
    result = []
    for source in strings:
        data = json.loads(source)
        transactions = list(data.values())
        if len(transactions) != 100:
            raise RuntimeError("expected 100 transactions per workload")
        keys = sorted({op.split("-", 1)[1] for txn in transactions for op in txn.split() if op != "*"})
        renamed = keys.copy()
        rng.shuffle(renamed)
        key_map = dict(zip(keys, renamed))
        converted = []
        for txn in transactions:
            converted.append(" ".join(op if op == "*" else op[0] + "-" + key_map[op.split("-", 1)[1]] for op in txn.split()))
        rng.shuffle(converted)
        result.append(json.dumps({f"txn{i}": txn for i, txn in enumerate(converted)}, separators=(",", ":")))
    return result


def stage_run(directory, raw, spec_dir, strings=None):
    directory = Path(directory)
    (directory / "initial_program.py").write_bytes(raw)
    shutil.copyfile(spec_dir / "txn_simulator.py", directory / "txn_simulator.py")
    if strings is None:
        shutil.copyfile(spec_dir / "workloads.py", directory / "workloads.py")
    else:
        (directory / "workloads.py").write_text("".join(f"WORKLOAD_{i} = {s!r}\n" for i, s in enumerate(strings, 1)))
    (directory / "runner.py").write_text(RUNNER)


def selected_cpu():
    allowed = sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else []
    for cpu in allowed:
        try:
            topology = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list").read_text().strip()
            siblings = set()
            for part in topology.split(","):
                bounds = part.split("-")
                siblings.update(range(int(bounds[0]), int(bounds[-1]) + 1))
        except (OSError, ValueError):
            continue
        if siblings.intersection(allowed) == {cpu}:
            return cpu
    return allowed[0] if allowed else None


def run_once(stage, cpu):
    python = sys.executable
    bwrap = shutil.which("bwrap")
    if bwrap:
        argv = [bwrap, "--die-with-parent", "--new-session", "--unshare-user", "--unshare-pid", "--unshare-net", "--unshare-ipc", "--unshare-uts", "--clearenv"]
        for directory in ("/usr", "/bin", "/lib", "/lib64", "/etc"):
            if Path(directory).exists():
                argv += ["--ro-bind", directory, directory]
        argv += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--ro-bind", str(stage), "/work", "--chdir", "/work"]
        for key, value in (("HOME", "/tmp"), ("PATH", "/usr/local/bin:/usr/bin:/bin"), ("PYTHONDONTWRITEBYTECODE", "1"), ("OPENBLAS_NUM_THREADS", "1"), ("OMP_NUM_THREADS", "1"), ("MKL_NUM_THREADS", "1")):
            argv += ["--setenv", key, value]
        argv += ["--", python, "/work/runner.py"]
        env = {}
    else:
        argv = [python, str(Path(stage) / "runner.py")]
        env = {"HOME": str(stage), "PATH": os.environ.get("PATH", "/usr/bin:/bin"), "TXN_STAGE": str(stage), "PYTHONDONTWRITEBYTECODE": "1", "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}

    def limits():
        os.setsid()
        if cpu is not None:
            os.sched_setaffinity(0, {cpu})
        resource.setrlimit(resource.RLIMIT_AS, (RUN_MEMORY_BYTES, RUN_MEMORY_BYTES))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_RESULT_BYTES, MAX_RESULT_BYTES))
        resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
        try:
            resource.setrlimit(resource.RLIMIT_NPROC, (128, 128))
        except (ValueError, OSError):
            pass

    start = time.monotonic()
    with tempfile.TemporaryFile() as output:
        process = subprocess.Popen(argv, cwd=str(stage), env=env, stdout=output, stderr=subprocess.DEVNULL, preexec_fn=limits)
        try:
            process.wait(timeout=RUN_LIMIT_SECONDS)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            if process.poll() is None:
                process.kill()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            raise InvalidSubmission("run timed out") from None
        elapsed = time.monotonic() - start
        output.seek(0)
        data = output.read(MAX_RESULT_BYTES + 1)
    if process.returncode != 0:
        raise InvalidSubmission(f"run crashed (exit {process.returncode})")
    if len(data) > MAX_RESULT_BYTES:
        raise InvalidSubmission("run output too large")
    try:
        result = json.loads(data)
    except (ValueError, UnicodeDecodeError, RecursionError):
        raise InvalidSubmission("run returned no usable schedules") from None
    if not isinstance(result, dict):
        raise InvalidSubmission("run returned no usable schedules")
    if "error" in result:
        raise InvalidSubmission(f"run failed: {str(result['error'])[:80]}")
    return result.get("schedules"), elapsed


def recompute(schedules, workload_class, strings):
    if not isinstance(schedules, list) or len(schedules) != 3:
        raise InvalidSubmission("expected three schedules")
    costs = []
    for position, (schedule, source) in enumerate(zip(schedules, strings), 1):
        workload = workload_class(source)
        n = workload.num_txns
        if not isinstance(schedule, list) or len(schedule) != n:
            raise InvalidSubmission(f"workload {position}: wrong schedule length")
        if any(type(index) is not int or index < 0 or index >= n for index in schedule):
            raise InvalidSubmission(f"workload {position}: index must be in 0..{n - 1}")
        if len(set(schedule)) != n:
            raise InvalidSubmission(f"workload {position}: repeated transaction")
        try:
            costs.append(workload.get_opt_seq_cost(schedule))
        except Exception as exc:
            raise InvalidSubmission(f"workload {position}: simulator failed ({type(exc).__name__})") from None
    return costs


def grade(candidate, spec_dir):
    original, workload_class, official = trusted_spec(spec_dir)
    try:
        raw = read_submission(candidate)
        validate_source(raw, original)
    except (InvalidSubmission, OSError) as exc:
        return {"valid": False, "total_makespan": None, "score": None, "reason": str(exc)[:160]}

    cpu = selected_cpu()
    official_costs, official_times = [], []
    relabeled = relabel_workloads(official)
    with tempfile.TemporaryDirectory(prefix="txn_grade_") as root:
        root = Path(root)
        for run_index in range(4):
            source = official if run_index < 3 else relabeled
            stage = root / f"run{run_index + 1}"
            stage.mkdir()
            stage_run(stage, raw, spec_dir, None if run_index < 3 else relabeled)
            try:
                schedules, elapsed = run_once(stage, cpu)
                costs = recompute(schedules, workload_class, source)
            except InvalidSubmission as exc:
                return {"valid": False, "total_makespan": None, "score": None, "reason": f"run {run_index + 1}: {exc}"[:160]}
            if run_index < 3:
                official_costs.append(costs)
                official_times.append(elapsed)
            else:
                relabeled_costs, relabeled_time = costs, elapsed

    totals = [sum(costs) for costs in official_costs]
    worst = max(totals)
    relabeled_total = sum(relabeled_costs)
    ratio = relabeled_total / worst if worst else (1.0 if relabeled_total == 0 else None)
    metrics = {"mean_makespan": sum(totals) / 3, "best_makespan": min(totals),
               "official_totals": totals, "per_workload_makespans": official_costs,
               "run_seconds": official_times + [relabeled_time],
               "relabeled_per_workload_makespans": relabeled_costs,
               "relabeled_total_makespan": relabeled_total,
               "relabeled_to_official_ratio": ratio}
    if 10 * relabeled_total > 11 * worst:
        return {"valid": False, "total_makespan": None, "score": None,
                "reason": "relabeled total exceeds 1.10 times official total", **metrics}
    return {"valid": True, "total_makespan": worst,
            "score": 1_000_000 / (1 + worst), "reason": "ok", **metrics}


def main():
    if len(sys.argv) != 2:
        print(json.dumps({"valid": False, "total_makespan": None, "score": None, "reason": "usage: evaluator.py CANDIDATE"}))
        return 0
    spec_dir = Path(os.environ.get("TXN_SPEC", DEFAULT_SPEC)).resolve()
    try:
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
            result = grade(Path(sys.argv[1]), spec_dir)
    except Exception as exc:
        print(f"evaluator error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, separators=(",", ":"), allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
