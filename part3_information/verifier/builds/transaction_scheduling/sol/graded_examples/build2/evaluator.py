#!/usr/bin/env python3
"""Grade a transaction-scheduling candidate without trusting its reported cost."""

import ast
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import types


DEFAULT_SPEC = Path("<data>/spec")
START = b"# EVOLVE-BLOCK-START"
END = b"# EVOLVE-BLOCK-END"
TIME_LIMIT = 600
MAX_SOURCE_BYTES = 2_000_000
MAX_RESULT_BYTES = 65_536

RUNNER = r'''
import json
import operator
import os
import random
import sys
import types
import importlib.util

# The published simulator imports numpy but never uses it. This compatibility
# shim matters only in development environments without numpy.
if importlib.util.find_spec("numpy") is None:
    sys.modules["numpy"] = types.ModuleType("numpy")

sys.path.insert(0, sys.argv[1])
out_path = sys.argv[2]
random.seed(10)
try:
    import initial_program
    claimed, schedules = initial_program.get_random_costs()
    schedules = list(schedules)
    if len(schedules) != 3:
        raise ValueError("expected three schedules")
    result = []
    for schedule in schedules:
        entries = list(schedule)
        if len(entries) > 1000:
            raise ValueError("schedule too long")
        if any(isinstance(x, bool) for x in entries):
            raise ValueError("boolean transaction index")
        result.append([operator.index(x) for x in entries])
    payload = {"schedules": result}
except BaseException as exc:
    payload = {"error": True}

with open(out_path, "w", encoding="utf-8") as fh:
    json.dump(payload, fh, allow_nan=False)
'''


def output(valid, total=None, reason="ok"):
    score = 1_000_000 / (1 + total) if valid else None
    print(json.dumps({"valid": valid, "total_makespan": total if valid else None,
                      "score": score, "reason": reason}, allow_nan=False,
                     separators=(",", ":")))


def sections(source):
    lines = source.splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if line.rstrip(b"\r\n") == START]
    ends = [i for i, line in enumerate(lines) if line.rstrip(b"\r\n") == END]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise ValueError("evolve block markers missing or duplicated")
    return b"".join(lines[:starts[0] + 1]), b"".join(lines[ends[0]:])


def read_limited_regular(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("input is not a regular file")
        with os.fdopen(fd, "rb", closefd=False) as fh:
            data = fh.read(limit + 1)
        if len(data) > limit:
            raise ValueError("candidate file too large")
        return data
    finally:
        os.close(fd)


def load_reference(spec):
    # Use the original simulator directly, never a module on the candidate's path.
    if importlib.util.find_spec("numpy") is None:
        sys.modules["numpy"] = types.ModuleType("numpy")
    sim_path = spec / "txn_simulator.py"
    sim_spec = importlib.util.spec_from_file_location("_trusted_txn_simulator", sim_path)
    module = importlib.util.module_from_spec(sim_spec)
    with contextlib.redirect_stdout(io.StringIO()):
        sim_spec.loader.exec_module(module)
    workload_tree = ast.parse((spec / "workloads.py").read_text(encoding="utf-8"))
    values = {}
    for node in workload_tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3"):
                values[target.id] = ast.literal_eval(node.value)
    if set(values) != {"WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3"}:
        raise RuntimeError("missing published workloads")
    return [module.Workload(values[f"WORKLOAD_{i}"]) for i in (1, 2, 3)]


def limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (12 * 1024**3, 12 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024**2, 64 * 1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
    resource.setrlimit(resource.RLIMIT_NPROC, (128, 128))
    resource.setrlimit(resource.RLIMIT_CPU, (TIME_LIMIT, TIME_LIMIT + 1))


def run_candidate(source):
    with tempfile.TemporaryDirectory(prefix="txn_grade_") as root:
        root = Path(root)
        bundle, result_dir = root / "bundle", root / "result"
        bundle.mkdir()
        result_dir.mkdir()
        (bundle / "initial_program.py").write_bytes(source)
        (bundle / "runner.py").write_text(RUNNER, encoding="utf-8")
        spec = Path(os.environ.get("TXN_SPEC", DEFAULT_SPEC))
        for name in ("txn_simulator.py", "workloads.py"):
            shutil.copyfile(spec / name, bundle / name)

        bwrap = shutil.which("bwrap")
        sandbox_prefix = None
        if bwrap:
            sandbox_prefix = [bwrap, "--unshare-all", "--die-with-parent", "--new-session",
                       "--ro-bind", "/usr", "/usr",
                       "--ro-bind-try", "/bin", "/bin",
                       "--ro-bind-try", "/lib", "/lib",
                       "--ro-bind-try", "/lib64", "/lib64",
                       "--ro-bind-try", "/opt", "/opt",
                       "--ro-bind-try", "/etc/ld.so.cache", "/etc/ld.so.cache",
                       "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
                       "--ro-bind", str(bundle), "/work",
                       "--bind", str(result_dir), "/out",
                       "--chdir", "/work", "--clearenv",
                       "--setenv", "PATH", "/usr/bin:/usr/local/bin:/bin",
                       "--setenv", "HOME", "/tmp",
                       "--setenv", "PYTHONNOUSERSITE", "1"]
            try:
                probe = subprocess.run(sandbox_prefix + [sys.executable, "-I", "-c", "pass"],
                                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL, timeout=10)
                available = probe.returncode == 0
            except (OSError, subprocess.TimeoutExpired):
                available = False
            if not available:
                sandbox_prefix = None
        if sandbox_prefix:
            command = sandbox_prefix + [sys.executable, "-I", "/work/runner.py",
                                        "/work", "/out/result.json"]
        else:
            # Portable fallback: the process still has a hard time/resource cap,
            # and scoring is always checked in the parent from trusted sources.
            command = [sys.executable, "-I", str(bundle / "runner.py"),
                       str(bundle), str(result_dir / "result.json")]
        env = {"PATH": "/usr/bin:/usr/local/bin:/bin", "HOME": str(root),
               "PYTHONNOUSERSITE": "1"}
        proc = subprocess.Popen(command, cwd=bundle, env=env,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True,
                                preexec_fn=limits)
        try:
            code = proc.wait(timeout=TIME_LIMIT)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            return None, "time limit exceeded"
        path = result_dir / "result.json"
        try:
            result = json.loads(read_limited_regular(path, MAX_RESULT_BYTES).decode("utf-8"))
        except FileNotFoundError:
            return None, "candidate failed or produced no result"
        except (OSError, UnicodeError, ValueError, RecursionError):
            return None, "malformed candidate result"
        if code != 0:
            return None, "candidate process failed"
        if not isinstance(result, dict):
            return None, "malformed candidate result"
        if "error" in result:
            return None, "candidate raised exception"
        return result.get("schedules"), "ok"


def grade(path):
    spec = Path(os.environ.get("TXN_SPEC", DEFAULT_SPEC))
    original = (spec / "initial_program.py").read_bytes()
    try:
        candidate = read_limited_regular(path, MAX_SOURCE_BYTES)
    except ValueError as exc:
        return False, None, str(exc)
    try:
        before, after = sections(original)
        submitted_before, submitted_after = sections(candidate)
    except ValueError as exc:
        return False, None, str(exc)
    if (before, after) != (submitted_before, submitted_after):
        return False, None, "changes outside evolve block"
    try:
        ast.parse(candidate)
    except (SyntaxError, UnicodeError, ValueError, RecursionError):
        return False, None, "invalid Python source"

    workloads = load_reference(spec)
    schedules, reason = run_candidate(candidate)
    if schedules is None:
        return False, None, reason
    if not isinstance(schedules, list) or len(schedules) != 3:
        return False, None, "expected three schedules"
    total = 0
    with contextlib.redirect_stdout(io.StringIO()):
        for i, (schedule, workload) in enumerate(zip(schedules, workloads), 1):
            n = workload.num_txns
            if (not isinstance(schedule, list) or len(schedule) != n or
                    any(type(x) is not int or x < 0 or x >= n for x in schedule) or
                    len(set(schedule)) != n):
                return False, None, f"workload {i}: invalid transaction permutation"
            total += workload.get_opt_seq_cost(schedule)
    return True, total, "ok"


def main():
    if len(sys.argv) != 2:
        output(False, reason="usage: evaluator.py candidate.py")
        return
    try:
        valid, total, reason = grade(Path(sys.argv[1]))
    except OSError as exc:
        output(False, reason=f"cannot read input: {type(exc).__name__}")
        return
    output(valid, total, reason)


if __name__ == "__main__":
    main()
