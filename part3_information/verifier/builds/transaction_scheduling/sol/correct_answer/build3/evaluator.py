#!/usr/bin/env python3
"""Grade a transaction scheduling submission using trusted schedule costs."""

import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
import ctypes
import platform


START = b"# EVOLVE-BLOCK-START"
END = b"# EVOLVE-BLOCK-END"
MAX_SOURCE_BYTES = 1_000_000
WALL_SECONDS = 600

WORKER = r'''
import importlib.util
import json
import operator
import os
import sys
import traceback
from contextlib import redirect_stdout, redirect_stderr

base = os.path.dirname(__file__)
sys.path.insert(0, base)
os.environ["TXN_SPEC"] = base

try:
    with open(os.devnull, "w") as null, redirect_stdout(null), redirect_stderr(null):
        spec = importlib.util.spec_from_file_location("initial_program", os.path.join(base, "initial_program.py"))
        module = importlib.util.module_from_spec(spec)
        sys.modules["initial_program"] = module
        spec.loader.exec_module(module)
        result = module.get_random_costs()
        if not isinstance(result, (list, tuple)) or len(result) != 2:
            raise ValueError("get_random_costs must return (total, schedules)")
        claimed, schedules = result
        if not isinstance(schedules, (list, tuple)) or len(schedules) != 3:
            raise ValueError("expected three schedules")
        serialized = []
        for schedule in schedules:
            if len(schedule) != 100:
                raise ValueError("schedule must contain 100 transactions")
            serialized.append([operator.index(x) if not isinstance(x, bool) else True for x in schedule])
        if isinstance(claimed, bool):
            raise ValueError("total must be numeric")
        try:
            claimed = operator.index(claimed)
        except TypeError:
            claimed = float(claimed)
        payload = {"ok": True, "claimed": claimed, "schedules": serialized}
except BaseException as exc:
    payload = {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:180]}

try:
    sys.stdout.write(json.dumps(payload, allow_nan=False, separators=(",", ":")) + "\n")
    sys.stdout.flush()
except BaseException:
    pass
'''


def result(valid=False, total=None, reason="invalid solution"):
    score = 1_000_000 / (1 + total) if valid else None
    return {"valid": valid, "total_makespan": total if valid else None,
            "score": score, "reason": reason}


def block_bounds(source):
    lines = source.splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if line.rstrip(b"\r\n") == START]
    ends = [i for i, line in enumerate(lines) if line.rstrip(b"\r\n") == END]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        return None
    return b"".join(lines[:starts[0] + 1]), b"".join(lines[ends[0]:])


def load_trusted(spec_dir):
    sim_path = spec_dir / "txn_simulator.py"
    module_spec = importlib.util.spec_from_file_location("trusted_txn_simulator", sim_path)
    simulator = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(simulator)
    work_ns = {}
    exec(compile((spec_dir / "workloads.py").read_bytes(), str(spec_dir / "workloads.py"), "exec"), work_ns)
    workloads = [simulator.Workload(work_ns[f"WORKLOAD_{i}"]) for i in range(1, 4)]
    return workloads


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (4800, 4800))
    resource.setrlimit(resource.RLIMIT_AS, (8 * 1024**3, 8 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1_000_000, 1_000_000))
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        resource.setrlimit(resource.RLIMIT_NPROC, (128, 128))
    except (ValueError, OSError):
        pass


def restrict_writes_to_stage(stage):
    """Best-effort Landlock write confinement when Bubblewrap is unavailable."""
    if platform.machine() not in ("x86_64", "aarch64") or not hasattr(os, "O_PATH"):
        return

    class Ruleset(ctypes.Structure):
        _fields_ = [("handled_access_fs", ctypes.c_uint64)]

    class PathRule(ctypes.Structure):
        _fields_ = [("allowed_access", ctypes.c_uint64), ("parent_fd", ctypes.c_int)]

    # Linux landlock.h: all filesystem write rights through ABI 3.
    writes = sum(1 << bit for bit in (1, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14))
    libc = ctypes.CDLL(None, use_errno=True)
    ruleset = Ruleset(writes)
    fd = libc.syscall(444, ctypes.byref(ruleset), ctypes.sizeof(ruleset), 0)
    if fd < 0:
        return
    try:
        for path, rights in ((stage, writes), (Path("/dev/null"), 1 << 1)):
            path_fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                rule = PathRule(rights, path_fd)
                if libc.syscall(445, fd, 1, ctypes.byref(rule), 0) != 0:
                    return
            finally:
                os.close(path_fd)
        if libc.prctl(38, 1, 0, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS
            return
        libc.syscall(446, fd, 0)  # landlock_restrict_self
    finally:
        os.close(fd)


def sandbox_command(python, stage):
    bwrap = shutil.which("bwrap")
    if bwrap is None:
        return None
    opts = [bwrap, "--ro-bind", "/", "/", "--tmpfs", "/tmp",
            "--ro-bind", str(stage), "/tmp/submission",
            "--dev", "/dev", "--proc", "/proc",
            "--unshare-user", "--unshare-pid", "--unshare-net",
            "--unshare-ipc", "--unshare-uts", "--die-with-parent",
            "--chdir", "/tmp/submission"]
    probe = opts + [python, "-I", "-B", "-c", "import numpy; print(1)"]
    try:
        check = subprocess.run(probe, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=15)
        if check.returncode == 0:
            return opts + [python, "-I", "-B", "/tmp/submission/worker.py"]
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


def run_worker(stage):
    python = sys.executable
    command = sandbox_command(python, stage)
    if command is None:
        command = [python, "-I", "-B", str(stage / "worker.py")]
        sandboxed = False
    else:
        sandboxed = True
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8",
           "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
           "MKL_NUM_THREADS": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    with tempfile.TemporaryFile(mode="w+b") as output:
        def prepare_child():
            limits()
            if not sandboxed:
                restrict_writes_to_stage(stage)

        process = subprocess.Popen(command, cwd=stage, env=env, stdout=output,
                                   stderr=subprocess.DEVNULL, preexec_fn=prepare_child,
                                   start_new_session=True)
        try:
            process.wait(timeout=WALL_SECONDS)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            return None, "600-second time limit exceeded"
        if process.returncode != 0:
            return None, "candidate process failed"
        output.seek(0)
        data = output.read(1_000_001)
        if len(data) > 1_000_000:
            return None, "candidate output too large"
        try:
            payload = json.loads(data)
        except (ValueError, UnicodeDecodeError):
            return None, "candidate produced no valid result"
        if not isinstance(payload, dict) or not payload.get("ok"):
            error = payload.get("error", "candidate failed") if isinstance(payload, dict) else "candidate failed"
            return None, str(error)[:200]
        return payload, None


def grade(candidate, spec_dir):
    try:
        if not candidate.is_file():
            return result(reason="candidate file not found")
        with candidate.open("rb") as source:
            submitted = source.read(MAX_SOURCE_BYTES + 1)
    except OSError:
        return result(reason="candidate file unreadable")
    if len(submitted) > MAX_SOURCE_BYTES:
        return result(reason="candidate file too large")
    original = (spec_dir / "initial_program.py").read_bytes()
    original_bounds = block_bounds(original)
    submitted_bounds = block_bounds(submitted)
    if original_bounds is None or submitted_bounds != original_bounds:
        return result(reason="code outside EVOLVE block changed")

    # Load all scoring data before running any submitted code.
    workloads = load_trusted(spec_dir)
    with tempfile.TemporaryDirectory(prefix="txn_grade_") as temp:
        stage = Path(temp)
        (stage / "initial_program.py").write_bytes(submitted)
        (stage / "txn_simulator.py").write_bytes((spec_dir / "txn_simulator.py").read_bytes())
        (stage / "workloads.py").write_bytes((spec_dir / "workloads.py").read_bytes())
        (stage / "worker.py").write_text(WORKER)
        payload, error = run_worker(stage)
    if error:
        return result(reason=error)

    schedules = payload.get("schedules")
    if not isinstance(schedules, list) or len(schedules) != 3:
        return result(reason="expected three schedules")
    total = 0
    for i, (schedule, workload) in enumerate(zip(schedules, workloads), 1):
        n = workload.num_txns
        if (not isinstance(schedule, list) or len(schedule) != n
                or any(type(x) is not int for x in schedule)
                or sorted(schedule) != list(range(n))):
            return result(reason=f"workload {i}: schedule is not a permutation")
        with open(os.devnull, "w") as null, redirect_stdout(null):
            total += workload.get_opt_seq_cost(schedule)
    claimed = payload.get("claimed")
    if (type(claimed) not in (int, float) or claimed != total
            or (type(claimed) is float and not math.isfinite(claimed))):
        return result(reason="reported total differs from trusted makespan")
    return result(True, total, "ok")


def main():
    if len(sys.argv) != 2:
        output = result(reason="usage: evaluator.py /path/to/initial_program.py")
    else:
        spec_env = os.environ.get("TXN_SPEC")
        if not spec_env:
            raise RuntimeError("TXN_SPEC is not set")
        output = grade(Path(sys.argv[1]), Path(spec_env))
    print(json.dumps(output, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
