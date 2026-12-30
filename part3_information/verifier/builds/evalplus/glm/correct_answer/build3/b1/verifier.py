import copy
import json
import math
import os
import signal
import subprocess
import sys
import tempfile


_TIMEOUT_SECONDS = 10.0

_RUNNER_SOURCE = r'''
import copy
import json
import math
import os
import runpy
import sys


def write_result(path, payload):
    data = (json.dumps(payload, default=repr) + "\n").encode("utf-8")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, data)
    finally:
        os.close(fd)


def is_integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def values_equal(actual, expected):
    if expected is None:
        return actual is None
    if isinstance(expected, bool):
        return isinstance(actual, bool) and actual == expected
    if isinstance(expected, int):
        return is_integer(actual) and actual == expected
    if isinstance(expected, float):
        return isinstance(actual, float) and math.isclose(
            actual, expected, rel_tol=1e-9, abs_tol=1e-12
        )
    if isinstance(expected, str):
        return isinstance(actual, str) and actual == expected
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(values_equal(a, e) for a, e in zip(actual, expected))
        )
    return actual == expected


def required_type_ok(value, required_type):
    if required_type == "bool":
        return isinstance(value, bool)
    if required_type == "int":
        return is_integer(value)
    if required_type == "float":
        return isinstance(value, float)
    if required_type == "str":
        return isinstance(value, str)
    if required_type == "list":
        return isinstance(value, list)
    if required_type == "tuple":
        return isinstance(value, tuple)
    if required_type == "none":
        return value is None
    return True


def polynomial_value(coefficients, x):
    return sum(coeff * x ** index for index, coeff in enumerate(coefficients))


def polynomial_scale(coefficients, x):
    return sum(abs(coeff) * abs(x) ** index for index, coeff in enumerate(coefficients))


def case_ok(case, actual, default_mode="exact"):
    mode = case.get("mode", default_mode)
    if mode == "root":
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            return False
        x = float(actual)
        if not math.isfinite(x):
            return False
        coefficients = case["args"][0]
        residual = abs(polynomial_value(coefficients, x))
        tolerance = 1e-6 * max(1.0, polynomial_scale(coefficients, x))
        return residual <= tolerance

    if mode == "approx":
        if not required_type_ok(actual, case.get("type")):
            return False
        expected = case["expected"]
        return math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-12)

    if not required_type_ok(actual, case.get("type")):
        return False
    expected = case.get("expected")
    if isinstance(actual, tuple):
        return values_equal(list(actual), expected)
    return values_equal(actual, expected)


def main():
    result_path = sys.argv[3]
    try:
        with open(sys.argv[1], "r", encoding="utf-8") as cases_file:
            cases_data = json.load(cases_file)
        module = runpy.run_path(sys.argv[2], run_name="__submission__")
        function = module.get(cases_data["function"])
        if not callable(function):
            write_result(result_path, {"status": "fail", "reason": "missing function"})
            return
        for index, case in enumerate(cases_data["cases"]):
            actual = function(*copy.deepcopy(case["args"]))
            if not case_ok(case, actual, cases_data.get("mode", "exact")):
                write_result(result_path, {
                    "status": "fail",
                    "reason": "test case failed",
                    "case": index,
                    "actual": actual,
                })
                return
        write_result(result_path, {"status": "pass"})
    except BaseException as error:
        try:
            write_result(result_path, {
                "status": "fail",
                "reason": type(error).__name__,
                "detail": str(error),
            })
        except BaseException:
            pass


main()
'''


def _load_tests():
    path = os.path.join(os.path.dirname(__file__), "test_data.json")
    with open(path, "r", encoding="utf-8") as test_file:
        return json.load(test_file)


def _stop_process(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except OSError:
        pass
    try:
        process.wait(timeout=2.0)
    except subprocess.TimeoutExpired:
        pass


def _run_submission(code, task_tests):
    with tempfile.TemporaryDirectory(prefix="function-verifier-") as directory:
        runner_path = os.path.join(directory, "runner.py")
        submission_path = os.path.join(directory, "submission.py")
        cases_path = os.path.join(directory, "cases.json")
        result_path = os.path.join(directory, "result.json")

        with open(runner_path, "w", encoding="utf-8") as runner_file:
            runner_file.write(_RUNNER_SOURCE)
        with open(submission_path, "w", encoding="utf-8") as submission_file:
            submission_file.write(code)
        with open(cases_path, "w", encoding="utf-8") as cases_file:
            json.dump(task_tests, cases_file)

        environment = {
            "PATH": "/usr/bin:/bin",
            "HOME": directory,
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "PYTHONHASHSEED": "0",
        }
        process = subprocess.Popen(
            [sys.executable, "-I", runner_path, cases_path, submission_path, result_path],
            cwd=directory,
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            process.wait(timeout=_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            _stop_process(process)
            return False

        try:
            with open(result_path, "r", encoding="utf-8") as result_file:
                result = json.load(result_file)
        except (OSError, ValueError, UnicodeError):
            return False
        return result.get("status") == "pass"


def verify(task_id: str, code: str) -> str:
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL"
        tests = _load_tests()
        task_tests = tests.get(task_id)
        if not isinstance(task_tests, dict):
            return "FAIL"
        return "PASS" if _run_submission(code, task_tests) else "FAIL"
    except Exception:
        return "FAIL"
