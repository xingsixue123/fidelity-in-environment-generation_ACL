#!/usr/bin/env python3
"""Grade transaction schedules returned by a submitted initial_program.py."""

import importlib.util
import json
from operator import index
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import types


START = b"# EVOLVE-BLOCK-START"
END = b"# EVOLVE-BLOCK-END"
LIMIT_SECONDS = 600
MAX_OUTPUT = 65536
MAX_SOURCE = 8_000_000


class InvalidSubmission(Exception):
    pass


def result(valid=False, total=None, reason="invalid submission"):
    return {
        "valid": valid,
        "total_makespan": total,
        "score": 1_000_000 / (1 + total) if valid else None,
        "reason": reason,
    }


def parts(source):
    """Return exact bytes outside and inside the single marker pair."""
    lines = source.splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if line.rstrip(b"\r\n") == START]
    ends = [i for i, line in enumerate(lines) if line.rstrip(b"\r\n") == END]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise InvalidSubmission("missing or repeated evolve markers")
    a, b = starts[0], ends[0]
    return b"".join(lines[: a + 1]), b"".join(lines[a + 1 : b]), b"".join(lines[b:])


def check_source(candidate, original):
    if len(candidate) > MAX_SOURCE:
        raise InvalidSubmission("submitted file too large")
    pre, block, post = parts(candidate)
    baseline_pre, _, baseline_post = parts(original)
    if pre != baseline_pre or post != baseline_post:
        raise InvalidSubmission("code outside evolve block changed")
    try:
        compile(candidate, "initial_program.py", "exec")
    except (SyntaxError, ValueError, UnicodeError) as exc:
        raise InvalidSubmission("submitted Python is invalid") from exc
    if not block.strip():
        raise InvalidSubmission("empty evolve block")


def spec_modules(spec):
    # The published simulator imports numpy but never uses it. This fallback
    # permits local smoke tests on hosts where numpy is absent; grading has it.
    if importlib.util.find_spec("numpy") is None:
        sys.modules["numpy"] = types.ModuleType("numpy")
    sys.path.insert(0, str(spec))
    import txn_simulator
    import workloads
    return txn_simulator, workloads


def load_candidate(path):
    spec = importlib.util.spec_from_file_location("submitted_initial_program", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def worker(candidate_path):
    """Run candidate; write only a compact protocol record on stdout."""
    output_fd = os.dup(1)
    null_fd = os.open(os.devnull, os.O_WRONLY)
    os.dup2(null_fd, 1)
    os.dup2(null_fd, 2)
    os.close(null_fd)
    response = None
    try:
        spec = Path(os.environ["TXN_SPEC"]).resolve()
        spec_modules(spec)
        module = load_candidate(candidate_path)
        returned = module.get_random_costs()
        reported_total, schedules = returned
        # Convert only the small, expected result. The parent checks all values.
        if len(schedules) != 3:
            raise ValueError("expected three schedules")
        normalized = []
        for schedule in schedules:
            if len(schedule) != 100:
                raise ValueError("schedule must contain 100 transactions")
            if any(type(item) is bool for item in schedule):
                raise ValueError("boolean transaction index")
            normalized.append([index(item) for item in schedule])
        response = {"reported_total": index(reported_total), "schedules": normalized}
    except BaseException as exc:
        response = {"error": type(exc).__name__}
    try:
        payload = (json.dumps(response, separators=(",", ":")) + "\n").encode("utf-8")
        os.write(output_fd, payload)
    finally:
        os.close(output_fd)


def set_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (8 * LIMIT_SECONDS, 8 * LIMIT_SECONDS + 5))
    resource.setrlimit(resource.RLIMIT_AS, (12 * 1024**3, 12 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (128 * 1024**2, 128 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def run_candidate(candidate_bytes, spec):
    with tempfile.TemporaryDirectory(prefix="txn_grade_") as td:
        candidate_copy = Path(td) / "initial_program.py"
        candidate_copy.write_bytes(candidate_bytes)
        candidate_copy.chmod(0o444)
        evaluator = Path(__file__).resolve()
        bwrap = shutil.which("bwrap")
        sandbox = [
            "--die-with-parent", "--unshare-pid", "--unshare-net",
            "--unshare-ipc", "--unshare-uts", "--tmpfs", "/",
        ]
        for runtime_dir in ("/usr", "/lib", "/lib64"):
            if Path(runtime_dir).is_dir():
                sandbox += ["--dir", runtime_dir, "--ro-bind", runtime_dir, runtime_dir]
        sandbox += ["--dev-bind", "/dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp"]
        if bwrap:
            try:
                probe_code = "import json, resource"
                if importlib.util.find_spec("numpy") is not None:
                    probe_code += ", numpy"
                probe = subprocess.run(
                    [bwrap, *sandbox, sys.executable, "-I", "-c", probe_code],
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, timeout=5,
                )
                if probe.returncode:
                    bwrap = None
            except (OSError, subprocess.TimeoutExpired):
                bwrap = None
        if bwrap:
            command = [
                bwrap, *sandbox,
                "--ro-bind", str(spec), "/tmp/spec",
                "--ro-bind", td, "/tmp/candidate",
                "--ro-bind", str(evaluator), "/tmp/evaluator.py",
                "--chdir", "/tmp/candidate", sys.executable, "-I", "-B",
                "/tmp/evaluator.py", "--worker", "/tmp/candidate/initial_program.py",
            ]
        else:
            command = [sys.executable, "-I", "-B", str(evaluator), "--worker", str(candidate_copy)]
        env = {
            "PATH": "/usr/bin:/bin:/usr/local/bin",
            "TXN_SPEC": "/tmp/spec" if bwrap else str(spec),
            "HOME": "/nonexistent",
            "TMPDIR": "/tmp",
            "PYTHONDONTWRITEBYTECODE": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
        }
        with tempfile.TemporaryFile(mode="w+b") as output:
            process = subprocess.Popen(
                command, stdin=subprocess.DEVNULL, stdout=output,
                stderr=subprocess.DEVNULL, cwd=td, env=env,
                start_new_session=True, preexec_fn=set_limits,
            )
            try:
                process.wait(timeout=LIMIT_SECONDS)
            except subprocess.TimeoutExpired as exc:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
                raise InvalidSubmission("execution exceeded 600 seconds") from exc
            # A submitted program may fork children that outlive its main call.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            output.seek(0)
            raw = output.read(MAX_OUTPUT + 1)
        if len(raw) > MAX_OUTPUT:
            raise InvalidSubmission("execution output too large")
        if process.returncode != 0:
            raise InvalidSubmission("execution failed")
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError, UnicodeDecodeError) as exc:
            raise InvalidSubmission("invalid execution result") from exc
        if not isinstance(data, dict):
            raise InvalidSubmission("invalid execution result")
        if "error" in data:
            raise InvalidSubmission("candidate raised " + str(data["error"])[:50])
        return data


def score_schedules(data, spec):
    txn_simulator, workloads = spec_modules(spec)
    try:
        schedules = data["schedules"]
        reported = data["reported_total"]
    except (KeyError, TypeError) as exc:
        raise InvalidSubmission("missing execution result") from exc
    if not isinstance(schedules, list) or len(schedules) != 3:
        raise InvalidSubmission("expected three schedules")
    workload_data = (workloads.WORKLOAD_1, workloads.WORKLOAD_2, workloads.WORKLOAD_3)
    total = 0
    for workload_json, schedule in zip(workload_data, schedules):
        workload = txn_simulator.Workload(workload_json)
        n = workload.num_txns
        if not isinstance(schedule, list) or len(schedule) != n:
            raise InvalidSubmission("schedule has wrong length")
        if any(type(item) is not int for item in schedule) or set(schedule) != set(range(n)):
            raise InvalidSubmission("schedule is not a transaction permutation")
        try:
            total += workload.get_opt_seq_cost(schedule)
        except Exception as exc:
            raise InvalidSubmission("schedule fails simulator") from exc
    if type(reported) is not int or reported != total:
        raise InvalidSubmission("reported makespan differs from actual makespan")
    return total


def evaluate(path):
    try:
        spec_text = os.environ.get("TXN_SPEC")
        if not spec_text:
            raise RuntimeError("TXN_SPEC is required")
        spec = Path(spec_text).resolve(strict=True)
        original = (spec / "initial_program.py").read_bytes()
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode):
                    raise InvalidSubmission("submitted path is not a regular file")
                if info.st_size > MAX_SOURCE:
                    raise InvalidSubmission("submitted file too large")
                with os.fdopen(fd, "rb", closefd=False) as submitted:
                    candidate = submitted.read(MAX_SOURCE + 1)
            finally:
                os.close(fd)
        except OSError as exc:
            raise InvalidSubmission("cannot read submitted file") from exc
        check_source(candidate, original)
        data = run_candidate(candidate, spec)
        total = score_schedules(data, spec)
        return result(True, total, "ok")
    except InvalidSubmission as exc:
        return result(reason=str(exc))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        worker(sys.argv[2])
    elif len(sys.argv) == 2:
        print(json.dumps(evaluate(sys.argv[1]), separators=(",", ":")))
    else:
        raise SystemExit("usage: python3 evaluator.py /path/to/initial_program.py")
