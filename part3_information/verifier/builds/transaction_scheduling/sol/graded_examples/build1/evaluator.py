#!/usr/bin/env python3
"""Grade one transaction-scheduling submission."""

import ast
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import types


DEFAULT_SPEC = Path("<data>/spec")
START = b"# EVOLVE-BLOCK-START\n"
END = b"# EVOLVE-BLOCK-END\n"
WALL_LIMIT = 600

RUNNER = r'''
import importlib.util
import itertools
import json
import operator
import os
import random
import sys
import types

folder = sys.argv[1]
result_fd = int(sys.argv[2])
sys.path.insert(0, folder)

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

try:
    # Candidate output is never the grading protocol.
    with open(os.devnull, "w") as null:
        sys.stdout = null
        sys.stderr = null
        try:
            import numpy
        except ModuleNotFoundError:
            # The reference simulator imports numpy but does not use it.
            sys.modules["numpy"] = types.ModuleType("numpy")
        sim = load("txn_simulator", folder + "/txn_simulator.py")
        workloads = load("workloads", folder + "/workloads.py")
        random.seed(214)
        candidate = load("candidate_program", folder + "/candidate.py")
        schedules = []
        for workload_json in (workloads.WORKLOAD_1, workloads.WORKLOAD_2, workloads.WORKLOAD_3):
            workload = sim.Workload(workload_json)
            n = workload.num_txns
            _returned_cost, schedule = candidate.get_best_schedule(workload, 10)
            raw = list(itertools.islice(iter(schedule), n + 1))
            if len(raw) != n:
                raise ValueError("schedule has wrong length")
            if any(isinstance(x, bool) for x in raw):
                raise ValueError("boolean transaction ID")
            schedules.append([operator.index(x) for x in raw])
    payload = {"schedules": schedules}
except BaseException as exc:
    payload = {"error": type(exc).__name__ + ": " + str(exc)[:160]}

data = json.dumps(payload, separators=(",", ":")).encode()
os.write(result_fd, data[:65536])
os.close(result_fd)
'''


def answer(valid=False, total=None, reason=""):
    return {"valid": valid, "total_makespan": total if valid else None,
            "score": 1_000_000 / (1 + total) if valid else None,
            "reason": reason}


def check_submission(candidate, reference):
    if len(candidate) > 2_000_000:
        return "candidate file is too large"
    if candidate.count(START) != 1 or candidate.count(END) != 1:
        return "evolve block markers are missing or duplicated"
    if reference.count(START) != 1 or reference.count(END) != 1:
        raise RuntimeError("reference evolve block is malformed")
    c_before, c_after_start = candidate.split(START)
    _, c_after = c_after_start.split(END)
    r_before, r_after_start = reference.split(START)
    _, r_after = r_after_start.split(END)
    if c_before != r_before or c_after != r_after:
        return "code outside the evolve block changed"
    try:
        ast.parse(candidate.decode("utf-8"), filename="initial_program.py")
    except (SyntaxError, UnicodeDecodeError, ValueError, RecursionError) as exc:
        return "invalid Python source: " + str(exc)[:120]
    return None


def load_module(name, path):
    try:
        import numpy
    except ModuleNotFoundError:
        sys.modules["numpy"] = types.ModuleType("numpy")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (WALL_LIMIT + 15, WALL_LIMIT + 20))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 ** 3, 2 * 1024 ** 3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 ** 2, 16 * 1024 ** 2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def run_candidate(folder):
    read_fd, write_fd = os.pipe()
    sandbox = shutil.which("bwrap")
    if sandbox:
        try:
            probe = subprocess.run([sandbox, "--unshare-all", "--ro-bind", "/", "/",
                                    "--tmpfs", "/tmp", "--dev", "/dev", "--proc", "/proc",
                                    "--", "/bin/true"], stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   timeout=5, check=False)
            usable = probe.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            usable = False
        if not usable:
            sandbox = None
    if sandbox:
        command = [sandbox, "--unshare-all", "--ro-bind", "/", "/",
                   "--tmpfs", "/tmp", "--dev", "/dev", "--proc", "/proc",
                   "--ro-bind", str(folder), "/tmp/sandbox", "--chdir", "/tmp/sandbox",
                   "--clearenv", "--setenv", "PATH", "/usr/bin:/bin",
                   "--setenv", "HOME", "/tmp", "--setenv", "TMPDIR", "/tmp",
                   "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
                   "--setenv", "OPENBLAS_NUM_THREADS", "1",
                   "--setenv", "OMP_NUM_THREADS", "1", "--die-with-parent", "--",
                   sys.executable, "-I", "/tmp/sandbox/runner.py", "/tmp/sandbox", str(write_fd)]
    else:
        # A minimal Python installation may lack bubblewrap. The separate process,
        # resource limits, private working directory and trusted rescoring still apply.
        command = [sys.executable, "-I", str(folder / "runner.py"), str(folder), str(write_fd)]
    env = {"PATH": "/usr/bin:/bin", "HOME": str(folder), "TMPDIR": str(folder),
           "PYTHONDONTWRITEBYTECODE": "1", "OPENBLAS_NUM_THREADS": "1",
           "OMP_NUM_THREADS": "1"}
    try:
        proc = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                pass_fds=(write_fd,), start_new_session=True,
                                preexec_fn=limits, env=env, cwd=folder)
    finally:
        os.close(write_fd)
    try:
        proc.wait(timeout=WALL_LIMIT)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()
        os.close(read_fd)
        return None, "execution exceeded 600 seconds"
    # The protocol is small; a bounded read also avoids waiting for a stray fork.
    os.set_blocking(read_fd, False)
    try:
        data = os.read(read_fd, 65537)
    finally:
        os.close(read_fd)
    if not data or len(data) > 65536:
        return None, "candidate did not return a result"
    try:
        result = json.loads(data)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, "candidate returned malformed data"
    if not isinstance(result, dict):
        return None, "candidate returned malformed data"
    if "error" in result:
        return None, "candidate failed: " + str(result["error"])[:180]
    return result.get("schedules"), None


def grade(candidate_path, spec_dir):
    reference = (spec_dir / "initial_program.py").read_bytes()
    try:
        if candidate_path.stat().st_size > 2_000_000:
            return answer(reason="candidate file is too large")
        candidate = candidate_path.read_bytes()
    except OSError as exc:
        return answer(reason="candidate could not be read: " + str(exc)[:150])
    reason = check_submission(candidate, reference)
    if reason:
        return answer(reason=reason)

    with tempfile.TemporaryDirectory(prefix="txn_grade_") as temp:
        folder = Path(temp)
        (folder / "candidate.py").write_bytes(candidate)
        (folder / "runner.py").write_text(RUNNER)
        for name in ("txn_simulator.py", "workloads.py"):
            shutil.copyfile(spec_dir / name, folder / name)
        schedules, reason = run_candidate(folder)
    if reason:
        return answer(reason=reason)
    if not isinstance(schedules, list) or len(schedules) != 3:
        return answer(reason="expected three schedules")

    # Load only the reference files in the trusted parent process. A candidate may
    # monkeypatch its own simulator or report any cost; neither influences scoring.
    sim = load_module("trusted_txn_simulator", spec_dir / "txn_simulator.py")
    data = load_module("trusted_workloads", spec_dir / "workloads.py")
    total = 0
    for i, (schedule, workload_json) in enumerate(zip(schedules,
            (data.WORKLOAD_1, data.WORKLOAD_2, data.WORKLOAD_3)), 1):
        workload = sim.Workload(workload_json)
        n = workload.num_txns
        if (not isinstance(schedule, list) or len(schedule) != n or
                any(type(x) is not int for x in schedule) or
                set(schedule) != set(range(n))):
            return answer(reason=f"workload {i}: schedule is not a permutation")
        total += workload.get_opt_seq_cost(schedule)
    return answer(True, total, "ok")


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 evaluator.py /path/to/initial_program.py")
    spec_dir = Path(os.environ.get("TXN_SPEC", DEFAULT_SPEC)).resolve()
    result = grade(Path(sys.argv[1]).resolve(), spec_dir)
    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    main()
