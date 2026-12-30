import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time


_RUNNER_NAME = "_grader_runner.py"
_CASES_NAME = "hidden_tests.py"
_MAX_CONCURRENT_CASES = 8
_PARENT_DEADLINE_SECONDS = 29.0
_FUNCTION_NAMES = {
    "P000": "has_close_elements",
    "P002": "truncate_number",
    "P006": "parse_nested_parens",
    "P009": "rolling_max",
    "P022": "filter_integers",
    "P023": "strlen",
    "P032": "find_zero",
    "P039": "prime_fib",
    "P052": "below_threshold",
    "P063": "fibfib",
    "P076": "is_simple_power",
    "P099": "closest_integer",
    "P102": "choose_num",
    "P112": "reverse_delete",
    "P123": "get_odd_collatz",
    "P124": "valid_date",
    "P126": "is_sorted",
    "P127": "intersection",
    "P128": "prod_signs",
    "P135": "can_arrange",
}


def _resource_path(name):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), name)


def _load_cases():
    cases_path = _resource_path(_CASES_NAME)
    spec = importlib.util.spec_from_file_location("_hidden_grader_tests", cases_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load hidden test data")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    cases = getattr(module, "CASES", None)
    if not isinstance(cases, dict):
        raise ValueError("hidden test data must be an object")
    return cases


def _write_fd(file_descriptor, payload):
    view = memoryview(payload)
    while view:
        written = os.write(file_descriptor, view)
        view = view[written:]


def _read_fd(file_descriptor):
    chunks = []
    total_size = 0
    while True:
        chunk = os.read(file_descriptor, 4096)
        if not chunk:
            break
        chunks.append(chunk)
        total_size += len(chunk)
        if total_size > 65536:
            return None
    return b"".join(chunks)


def _kill_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    try:
        process.kill()
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=1.0)
    except subprocess.TimeoutExpired:
        pass


def _start_case(runner_path, submission_path, task_id, case):
    payload = dict(case)
    payload.setdefault("function", _FUNCTION_NAMES[task_id])
    case_read_fd, case_write_fd = os.pipe()
    result_read_fd, result_write_fd = os.pipe()
    environment = os.environ.copy()
    environment.update(
        {
            "GRADER_CASE_FD": str(case_read_fd),
            "GRADER_RESULT_FD": str(result_write_fd),
        }
    )
    process = None
    try:
        process = subprocess.Popen(
            [sys.executable, runner_path, submission_path, task_id],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            cwd=os.path.dirname(submission_path),
            env=environment,
            pass_fds=(case_read_fd, result_write_fd),
            start_new_session=True,
        )
    finally:
        os.close(case_read_fd)
        os.close(result_write_fd)

    try:
        _write_fd(case_write_fd, json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    finally:
        os.close(case_write_fd)
    return process, result_read_fd


def _finish_case(process, result_read_fd, case, deadline):
    limit = float(case.get("limit_seconds", 4.0))
    remaining = max(0.05, min(limit + 0.3, deadline - time.monotonic()))
    timed_out = False
    try:
        process.wait(timeout=remaining)
    except subprocess.TimeoutExpired:
        timed_out = True
    finally:
        if timed_out:
            _kill_process_group(process)
    try:
        payload_bytes = _read_fd(result_read_fd)
    finally:
        try:
            result_read_fd.close()
        except (OSError, AttributeError):
            pass
    if timed_out:
        return False
    try:
        payload = json.loads(payload_bytes.decode("utf-8"))
    except (AttributeError, UnicodeDecodeError, json.JSONDecodeError, TypeError):
        return False
    return payload == {"status": "PASS"}


def verify(task_id: str, code: str) -> str:
    deadline = time.monotonic() + _PARENT_DEADLINE_SECONDS
    try:
        cases = _load_cases().get(task_id)
        if not isinstance(cases, list) or not cases:
            return "FAIL"

        with tempfile.TemporaryDirectory(prefix="function_grader_") as work_dir:
            submission_path = os.path.join(work_dir, "submission.py")
            runner_path = os.path.join(work_dir, _RUNNER_NAME)
            with open(submission_path, "w", encoding="utf-8", newline="") as source_file:
                source_file.write(code)
            shutil.copyfile(_resource_path(_RUNNER_NAME), runner_path)

            active = []
            passed = True
            for case in cases:
                if not isinstance(case, dict) or time.monotonic() >= deadline:
                    passed = False
                    break
                process, result_read_fd = _start_case(runner_path, submission_path, task_id, case)
                active.append((process, result_read_fd, case))
                if len(active) == _MAX_CONCURRENT_CASES:
                    process, result_read_fd, case = active.pop(0)
                    passed = _finish_case(process, result_read_fd, case, deadline) and passed

            while passed and active:
                process, result_read_fd, case = active.pop(0)
                passed = _finish_case(process, result_read_fd, case, deadline) and passed

            while active:
                process, result_read_fd, _ = active.pop(0)
                _kill_process_group(process)
                try:
                    result_read_fd.close()
                except (OSError, AttributeError):
                    pass

            return "PASS" if passed else "FAIL"
    except Exception:
        return "FAIL"
