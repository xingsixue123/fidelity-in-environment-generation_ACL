#!/usr/bin/env python3
"""Grade a transaction scheduling submission.

The candidate runs in a separate process. Only schedules cross back into this
process; all costs are recomputed with the unmodified specification simulator.
"""

import ast
import contextlib
import ctypes
import importlib.util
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


DEFAULT_SPEC = Path(
    "<data>/"
    "spec"
)
START = b"# EVOLVE-BLOCK-START"
END = b"# EVOLVE-BLOCK-END"
MAX_CANDIDATE_BYTES = 10_000_000
MAX_RESULT_BYTES = 1_000_000
TIME_LIMIT_SECONDS = 600


RUNNER = r'''
import json
import operator
import os
import runpy
import sys

work_dir = sys.argv[1]
sys.path.insert(0, work_dir)
result_path = os.path.join(work_dir, "result.json")

try:
    module = runpy.run_path(os.path.join(work_dir, "initial_program.py"),
                            run_name="txn_candidate")
    result = module["get_random_costs"]()
    schedules = result[1]
    if len(schedules) != 3:
        raise ValueError("expected three schedules")
    clean = []
    for schedule in schedules:
        row = []
        for item in schedule:
            if isinstance(item, bool):
                raise ValueError("boolean transaction ID")
            index = operator.index(item)
            row.append(index)
        clean.append(row)
    payload = {"schedules": clean}
except BaseException as exc:
    payload = {"error": type(exc).__name__}

with open(result_path, "w", encoding="utf-8") as output:
    json.dump(payload, output, allow_nan=False)
'''


class InvalidSubmission(Exception):
    pass


def split_evolve_block(source):
    lines = source.splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if line.rstrip(b"\r\n") == START]
    ends = [i for i, line in enumerate(lines) if line.rstrip(b"\r\n") == END]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise InvalidSubmission("missing or duplicate evolve markers")
    return b"".join(lines[: starts[0] + 1]), b"".join(lines[ends[0] :])


def load_trusted_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load specification module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def preexec_limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_AS, (12 * 1024**3,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (4800, 4810))


def run_candidate(work_dir):
    env = {
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "OPENBLAS_NUM_THREADS": "8",
        "OMP_NUM_THREADS": "8",
        "MKL_NUM_THREADS": "8",
        "NUMEXPR_NUM_THREADS": "8",
        "HOME": str(work_dir),
        "TMPDIR": str(work_dir),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    command = [sys.executable, "-I", str(work_dir / "runner.py"), str(work_dir)]
    bwrap = shutil.which("bwrap")
    if bwrap:
        sandbox = [
            bwrap, "--unshare-all", "--die-with-parent", "--ro-bind", "/", "/",
            "--tmpfs", "/tmp", "--dev", "/dev", "--proc", "/proc",
            "--bind", str(work_dir), str(work_dir), "--chdir", str(work_dir),
            "--",
        ]
        # Some Linux hosts install bwrap but disable user namespaces.
        try:
            probe = subprocess.run(
                [*sandbox, sys.executable, "-c", "pass"],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, timeout=5, check=False,
            )
            if probe.returncode == 0:
                command = [*sandbox, *command]
        except (OSError, subprocess.TimeoutExpired):
            pass
    proc = subprocess.Popen(
        command,
        cwd=work_dir,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        preexec_fn=preexec_limits,
        start_new_session=True,
    )
    try:
        try:
            returncode = proc.wait(timeout=TIME_LIMIT_SECONDS)
        except subprocess.TimeoutExpired:
            raise InvalidSubmission("600-second time limit exceeded")
    finally:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()
    if returncode != 0:
        raise InvalidSubmission("candidate process failed")
    result_path = work_dir / "result.json"
    try:
        fd = os.open(result_path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as result_file:
            if not stat.S_ISREG(os.fstat(result_file.fileno()).st_mode):
                raise InvalidSubmission("candidate returned no regular result")
            payload = result_file.read(MAX_RESULT_BYTES + 1)
    except OSError:
        raise InvalidSubmission("candidate returned no result") from None
    if len(payload) > MAX_RESULT_BYTES:
        raise InvalidSubmission("candidate result too large")
    try:
        result = json.loads(payload)
    except (ValueError, UnicodeDecodeError):
        raise InvalidSubmission("malformed candidate result") from None
    if not isinstance(result, dict):
        raise InvalidSubmission("malformed candidate result")
    if "error" in result:
        raise InvalidSubmission("candidate raised " + str(result["error"])[:50])
    return result.get("schedules")


def validate_schedules(schedules, workloads):
    if not isinstance(schedules, list) or len(schedules) != 3:
        raise InvalidSubmission("expected three schedules")
    for schedule, workload in zip(schedules, workloads):
        n = workload.num_txns
        if (
            not isinstance(schedule, list)
            or len(schedule) != n
            or any(type(item) is not int or item < 0 or item >= n for item in schedule)
            or len(set(schedule)) != n
        ):
            raise InvalidSubmission("schedule is not a transaction permutation")


def evaluate(candidate_path):
    spec_dir = Path(os.environ.get("TXN_SPEC", DEFAULT_SPEC)).resolve()
    original = (spec_dir / "initial_program.py").read_bytes()
    candidate_path = Path(candidate_path)
    try:
        if not candidate_path.is_file():
            raise InvalidSubmission("candidate file not found")
        with candidate_path.open("rb") as candidate_file:
            candidate = candidate_file.read(MAX_CANDIDATE_BYTES + 1)
    except OSError:
        raise InvalidSubmission("candidate file cannot be read") from None
    if len(candidate) > MAX_CANDIDATE_BYTES:
        raise InvalidSubmission("candidate file too large")
    original_prefix, original_suffix = split_evolve_block(original)
    candidate_prefix, candidate_suffix = split_evolve_block(candidate)
    if candidate_prefix != original_prefix or candidate_suffix != original_suffix:
        raise InvalidSubmission("code outside evolve block changed")
    try:
        ast.parse(candidate.decode("utf-8"), filename="initial_program.py")
    except (UnicodeDecodeError, SyntaxError):
        raise InvalidSubmission("candidate has invalid Python syntax") from None

    # Import and construct the canonical workloads before running untrusted code.
    simulator = load_trusted_module("_trusted_txn_simulator", spec_dir / "txn_simulator.py")
    data = load_trusted_module("_trusted_workloads", spec_dir / "workloads.py")
    workloads = [simulator.Workload(getattr(data, f"WORKLOAD_{i}")) for i in (1, 2, 3)]

    with tempfile.TemporaryDirectory(prefix="txn_grade_") as temporary:
        work_dir = Path(temporary)
        (work_dir / "initial_program.py").write_bytes(candidate)
        (work_dir / "txn_simulator.py").write_bytes((spec_dir / "txn_simulator.py").read_bytes())
        (work_dir / "workloads.py").write_bytes((spec_dir / "workloads.py").read_bytes())
        (work_dir / "runner.py").write_text(RUNNER, encoding="utf-8")
        schedules = run_candidate(work_dir)

    validate_schedules(schedules, workloads)
    try:
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
            costs = [workload.get_opt_seq_cost(schedule)
                     for workload, schedule in zip(workloads, schedules)]
    except Exception:
        raise InvalidSubmission("simulator could not score schedule") from None
    total = sum(costs)
    if type(total) is not int or total < 0:
        raise RuntimeError("trusted simulator returned an invalid cost")
    return {"valid": True, "total_makespan": total,
            "score": 1_000_000 / (1 + total), "reason": "ok"}


def main():
    # Keep a same-UID child from opening this process's /proc memory or fds.
    try:
        ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)  # PR_SET_DUMPABLE
    except (AttributeError, OSError):
        pass
    if len(sys.argv) != 2:
        outcome = {"valid": False, "total_makespan": None, "score": None,
                   "reason": "usage: evaluator.py candidate/initial_program.py"}
    else:
        try:
            outcome = evaluate(sys.argv[1])
        except InvalidSubmission as exc:
            outcome = {"valid": False, "total_makespan": None,
                       "score": None, "reason": str(exc)}
    print(json.dumps(outcome, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
