#!/usr/bin/env python3
"""Grade one transaction-scheduling submission.  Standard-library grader code."""

from __future__ import annotations

from contextlib import redirect_stdout
import ctypes
import json
import os
from pathlib import Path
import random
import resource
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import types


START = b"# EVOLVE-BLOCK-START\n"
END = b"# EVOLVE-BLOCK-END\n"
MAX_SOURCE = 1_048_576
MAX_RESULT = 65_536
MEMORY_BYTES = 4 * 1024**3
TIME_LIMIT = 600.0
SEEDS = (271828, 314159, 161803, 141421)


# This file is copied into each execution directory.  It runs before the
# submission, but its output is still treated as untrusted by the parent.
RUNNER = r'''
import ctypes
import importlib.util
import itertools
import json
import operator
import os
import platform
import random
import sys

workdir, seed_text = sys.argv[1:]
sys.path.insert(0, workdir)
seed = int(seed_text)
random.seed(seed)
import numpy as np
np.random.seed(seed)
BOOL_TYPES = (bool, np.bool_)
ISINSTANCE = isinstance
ISLICE = itertools.islice
INDEX = operator.index
DUMP = json.dump

def lock_affinity():
    # Descendants inherit the parent's single-CPU affinity.  A small seccomp
    # filter prevents candidate code from widening it again on known ABIs.
    number = {"x86_64": 203, "amd64": 203, "aarch64": 122}.get(
        platform.machine().lower())
    if number is None:
        return
    class Filter(ctypes.Structure):
        _fields_ = [("code", ctypes.c_ushort), ("jt", ctypes.c_ubyte),
                    ("jf", ctypes.c_ubyte), ("k", ctypes.c_uint)]
    class Program(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ushort),
                    ("filters", ctypes.POINTER(Filter))]
    rules = (Filter * 4)(
        Filter(0x20, 0, 0, 0),             # load syscall number
        Filter(0x15, 0, 1, number),        # equal to sched_setaffinity?
        Filter(0x06, 0, 0, 0x00050001),   # EPERM
        Filter(0x06, 0, 0, 0x7fff0000),   # allow
    )
    program = Program(4, rules)
    libc = ctypes.CDLL(None)
    if libc.prctl(38, 1, 0, 0, 0) == 0:
        libc.prctl(22, 2, ctypes.byref(program), 0, 0)

lock_affinity()

spec = importlib.util.spec_from_file_location(
    "submitted_initial_program", os.path.join(workdir, "initial_program.py"))
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)

reported_total, schedules = module.get_random_costs()
outer = list(ISLICE(schedules, 4))
if len(outer) != 3:
    raise ValueError("expected three schedules")
result = []
for seq in outer:
    values = list(ISLICE(seq, 101))
    converted = []
    for value in values:
        if ISINSTANCE(value, BOOL_TYPES):
            raise ValueError("Boolean is not a transaction index")
        converted.append(INDEX(value))
    result.append(converted)

with open(os.path.join(workdir, "result.json"), "w", encoding="utf-8") as out:
    DUMP(result, out, separators=(",", ":"))
'''


def invalid(reason: str, **details: object) -> dict:
    return {"valid": False, "total_makespan": None, "score": None,
            "reason": reason, **details}


def load_module(path: Path, name: str):
    # Compile directly so reading trusted SPEC files never creates __pycache__.
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(path.read_bytes(), str(path), "exec"), module.__dict__)
    return module


def check_source(candidate: Path, original: bytes) -> tuple[bytes | None, str | None]:
    try:
        fd = os.open(candidate, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as inp:
            info = os.fstat(inp.fileno())
            if not stat.S_ISREG(info.st_mode):
                return None, "submission is not a regular file"
            if info.st_size > MAX_SOURCE:
                return None, "submission exceeds 1 MiB"
            source = inp.read(MAX_SOURCE + 1)
    except OSError:
        return None, "cannot read submission"
    if len(source) > MAX_SOURCE:
        return None, "submission exceeds 1 MiB"
    if original.count(START) != 1 or original.count(END) != 1:
        raise RuntimeError("starting program has unexpected markers")
    prefix, old_tail = original.split(START, 1)
    _, suffix = old_tail.split(END, 1)
    if not source.startswith(prefix + START) or not source.endswith(END + suffix):
        return None, "code outside EVOLVE block changed"
    block = source[len(prefix + START):len(source) - len(END + suffix)]
    if START in block or END in block:
        return None, "extra EVOLVE marker in block"
    try:
        compile(source, str(candidate), "exec", dont_inherit=True)
    except (SyntaxError, ValueError, TypeError, RecursionError, OverflowError, MemoryError):
        return None, "submission does not compile"
    return source, None


def relabel(raw_workloads: list[str]) -> list[str]:
    rng = random.SystemRandom()
    parsed = [json.loads(raw) for raw in raw_workloads]
    keys = set()
    for workload in parsed:
        for ops in workload.values():
            for op in ops.split(" "):
                if op != "*":
                    keys.add(op.split("-", 1)[1])
    originals = sorted(keys)
    replacements = originals.copy()
    rng.shuffle(replacements)
    key_map = dict(zip(originals, replacements))
    result = []
    for workload in parsed:
        txns = list(workload.values())
        rng.shuffle(txns)
        remapped = {}
        for index, ops in enumerate(txns):
            changed = []
            for op in ops.split(" "):
                if op == "*":
                    changed.append(op)
                else:
                    kind, key = op.split("-", 1)
                    changed.append(kind + "-" + key_map[key])
            remapped[f"txn{index}"] = " ".join(changed)
        result.append(json.dumps(remapped, separators=(",", ":")))
    return result


def available_core() -> int | None:
    if not hasattr(os, "sched_getaffinity"):
        return None
    cores = sorted(os.sched_getaffinity(0))
    return cores[0] if cores else None


def child_limits(core: int | None) -> None:
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024 * 1024,) * 2)
    if core is not None:
        os.sched_setaffinity(0, {core})


def protect_parent() -> None:
    # Otherwise a same-UID child without a PID namespace can open
    # /proc/<grader-pid>/fd/1 and forge grader stdout.
    if ctypes.CDLL(None).prctl(4, 0, 0, 0, 0) != 0:  # PR_SET_DUMPABLE = 4
        raise RuntimeError("cannot protect grader process")


def usable_bwrap(python_exe: str = sys.executable) -> bool:
    executable = shutil.which("bwrap")
    if not executable:
        return False
    try:
        with tempfile.TemporaryDirectory(prefix="txn-bwrap-test-") as tmp:
            output = Path(tmp) / "result.json"
            output.touch()
            test = subprocess.run(
                [executable, "--unshare-user", "--unshare-pid", "--unshare-net",
                 "--die-with-parent", "--ro-bind", "/", "/",
                 "--dev", "/dev", "--proc", "/proc",
                 "--tmpfs", "/tmp", "--ro-bind", tmp, "/tmp/work",
                 "--bind", str(output), "/tmp/work/result.json",
                 "--chdir", "/tmp", "--", python_exe, "-I",
                 "-c", "pass"],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, timeout=10, check=False,
            )
        return test.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def execute(source: bytes, simulator: bytes, workloads_py: bytes,
            seed: int, use_bwrap: bool, core: int | None,
            python_exe: str) -> tuple[object | None, float, str | None]:
    with tempfile.TemporaryDirectory(prefix="txn-grade-") as tmp:
        run_dir = Path(tmp)
        (run_dir / "initial_program.py").write_bytes(source)
        (run_dir / "txn_simulator.py").write_bytes(simulator)
        (run_dir / "workloads.py").write_bytes(workloads_py)
        (run_dir / "runner.py").write_text(RUNNER, encoding="utf-8")
        result_file = run_dir / "result.json"
        if use_bwrap:
            result_file.touch()
            command = [
                shutil.which("bwrap"), "--unshare-user", "--unshare-pid",
                "--unshare-net", "--die-with-parent", "--ro-bind", "/", "/",
                "--dev", "/dev", "--proc", "/proc",
                "--tmpfs", "/tmp", "--ro-bind", str(run_dir), "/tmp/work",
                "--bind", str(result_file), "/tmp/work/result.json",
                "--chdir", "/tmp", "--", python_exe, "-I",
                "/tmp/work/runner.py", "/tmp/work", str(seed),
            ]
        else:
            command = [python_exe, "-I", str(run_dir / "runner.py"),
                       str(run_dir), str(seed)]
        environment = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": "/tmp" if use_bwrap else str(run_dir),
            "TMPDIR": "/tmp" if use_bwrap else str(run_dir),
            "LANG": "C.UTF-8",
            "PYTHONDONTWRITEBYTECODE": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1",
        }
        started = time.monotonic()
        try:
            process = subprocess.Popen(
                command, cwd=run_dir, env=environment,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, start_new_session=True,
                preexec_fn=lambda: child_limits(core),
            )
        except OSError:
            raise RuntimeError("cannot start candidate process")
        try:
            process.wait(timeout=max(0.0, TIME_LIMIT - (time.monotonic() - started)))
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            return None, time.monotonic() - started, "600-second limit exceeded"
        finally:
            # Reap any descendants still in the process group.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        seconds = time.monotonic() - started
        if seconds > TIME_LIMIT:
            return None, seconds, "600-second limit exceeded"
        if process.returncode != 0:
            return None, seconds, "candidate crashed or exceeded resource limit"
        try:
            fd = os.open(result_file, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, "rb") as inp:
                info = os.fstat(inp.fileno())
                if not stat.S_ISREG(info.st_mode):
                    return None, seconds, "candidate result is not a regular file"
                if info.st_size > MAX_RESULT:
                    return None, seconds, "candidate result too large"
                data = inp.read(MAX_RESULT + 1)
            if len(data) > MAX_RESULT:
                return None, seconds, "candidate result too large"
            result = json.loads(data)
        except (OSError, ValueError, UnicodeError):
            return None, seconds, "candidate returned no usable schedules"
        return result, seconds, None


def validate_and_score(schedules: object, raw_workloads: list[str],
                       workload_class: type) -> tuple[list[int] | None, str | None]:
    if type(schedules) is not list or len(schedules) != 3:
        return None, "expected three schedules"
    costs = []
    with open(os.devnull, "w", encoding="utf-8") as sink, redirect_stdout(sink):
        for number, (seq, raw) in enumerate(zip(schedules, raw_workloads), 1):
            workload = workload_class(raw)
            n = workload.num_txns
            if type(seq) is not list or len(seq) != n:
                return None, f"workload {number}: wrong schedule length"
            if any(type(index) is not int or not 0 <= index < n for index in seq):
                return None, f"workload {number}: invalid transaction index"
            if len(set(seq)) != n:
                return None, f"workload {number}: repeated transaction"
            try:
                costs.append(workload.get_opt_seq_cost(seq))
            except Exception:
                return None, f"workload {number}: simulator failed"
    return costs, None


def workload_module_bytes(raw_workloads: list[str]) -> bytes:
    return ("\n".join(f"WORKLOAD_{i} = {raw!r}" for i, raw in
                      enumerate(raw_workloads, 1)) + "\n").encode("utf-8")


def grade(candidate: Path, spec_dir: Path, python_exe: str = sys.executable) -> dict:
    protect_parent()
    original = (spec_dir / "initial_program.py").read_bytes()
    source, source_error = check_source(candidate, original)
    if source_error:
        return invalid(source_error)
    assert source is not None
    simulator_file = spec_dir / "txn_simulator.py"
    workloads_file = spec_dir / "workloads.py"
    simulator_bytes = simulator_file.read_bytes()
    workloads_bytes = workloads_file.read_bytes()
    workloads_module = load_module(workloads_file, "_trusted_txn_workloads")
    simulator_module = load_module(simulator_file, "_trusted_txn_simulator")
    official_raw = [getattr(workloads_module, f"WORKLOAD_{i}") for i in (1, 2, 3)]
    use_bwrap = usable_bwrap(python_exe)
    core = available_core()
    runs = []
    for seed in SEEDS[:3]:
        returned, seconds, error = execute(source, simulator_bytes, workloads_bytes,
                                           seed, use_bwrap, core, python_exe)
        if error:
            return invalid(error, official_runs=runs)
        costs, error = validate_and_score(returned, official_raw, simulator_module.Workload)
        if error:
            return invalid(error, official_runs=runs)
        assert costs is not None
        runs.append({"total_makespan": sum(costs),
                     "per_workload_makespans": costs,
                     "seconds": round(seconds, 6)})
    worst = max(run["total_makespan"] for run in runs)
    best = min(run["total_makespan"] for run in runs)
    mean = sum(run["total_makespan"] for run in runs) / 3
    relabeled_raw = relabel(official_raw)
    returned, seconds, error = execute(source, simulator_bytes,
                                       workload_module_bytes(relabeled_raw),
                                       SEEDS[3], use_bwrap, core, python_exe)
    if error:
        return invalid("relabeling run: " + error, official_runs=runs)
    costs, error = validate_and_score(returned, relabeled_raw, simulator_module.Workload)
    if error:
        return invalid("relabeling run: " + error, official_runs=runs)
    assert costs is not None
    relabeled_total = sum(costs)
    ratio = relabeled_total / worst if worst else (1.0 if relabeled_total == 0 else None)
    relabeled_run = {"total_makespan": relabeled_total,
                     "per_workload_makespans": costs,
                     "seconds": round(seconds, 6)}
    details = {
        "mean_total_makespan": mean,
        "best_total_makespan": best,
        "official_runs": runs,
        "per_workload_makespans": [run["per_workload_makespans"] for run in runs],
        "seconds_per_run": [run["seconds"] for run in runs] + [relabeled_run["seconds"]],
        "relabeled_run": relabeled_run,
        "relabeled_to_official_ratio": ratio,
    }
    if relabeled_total * 10 > worst * 11:
        return invalid("relabeling makespan exceeds 110% of official worst", **details)
    return {"valid": True, "total_makespan": worst,
            "score": 1_000_000 / (1 + worst), "reason": "ok", **details}


def main() -> int:
    if len(sys.argv) != 2:
        print(json.dumps(invalid("expected one submission path")))
        return 0
    spec = os.environ.get("TXN_SPEC")
    if not spec:
        print("TXN_SPEC is unset", file=sys.stderr)
        return 1
    try:
        result = grade(Path(sys.argv[1]), Path(spec))
    except Exception as exc:
        print(f"evaluator failure: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, separators=(",", ":"), allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
