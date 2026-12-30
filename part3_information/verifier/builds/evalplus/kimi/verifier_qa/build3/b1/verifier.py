"""Subprocess-based verifier for the function-level tasks in this directory."""

import json
import os
import signal
import subprocess
import sys
import tempfile

from test_data import TASKS


_TIMEOUT = 4.0

_RUNNER = r"""
import decimal
import json
import math
import numbers
import os
import signal
import sys


class TimeLimit(Exception):
    pass


def time_limit(signum, frame):
    raise TimeLimit()


def decode(value):
    if isinstance(value, list):
        return [decode(item) for item in value]
    if isinstance(value, dict):
        if set(value) == {"__tuple__"}:
            return tuple(decode(item) for item in value["__tuple__"])
        if set(value) == {"__bytes__"}:
            return bytes.fromhex(value["__bytes__"])
        return {key: decode(item) for key, item in value.items()}
    return value


def equal(actual, expected):
    if expected is None:
        return actual is None
    if isinstance(expected, (list, tuple)):
        if type(actual) is not type(expected) or len(actual) != len(expected):
            return False
        return all(equal(left, right) for left, right in zip(actual, expected))
    return bool(actual == expected)


def close_enough(actual, expected):
    return bool(abs(actual - expected) <= 1e-6)


def acceptable_root(actual, coefficients):
    if not isinstance(actual, (numbers.Real, decimal.Decimal)):
        return False
    if isinstance(actual, decimal.Decimal):
        if not actual.is_finite():
            return False
    elif not isinstance(actual, numbers.Rational) and not math.isfinite(actual):
        return False
    if not any(coefficients):
        return True
    value = float(actual)
    if not math.isfinite(value):
        return False
    residual = sum(
        coefficient * math.pow(value, index)
        for index, coefficient in enumerate(coefficients)
    )
    return bool(abs(residual) <= 1e-4)


def send_result(channel, passed):
    message = b"PASS" if passed else b"FAIL"
    while message:
        written = os.write(channel, message)
        message = message[written:]


def main():
    result_channel = os.dup(1)
    null = os.open(os.devnull, os.O_WRONLY)
    os.dup2(null, 1)
    os.dup2(null, 2)
    os.close(null)

    passed = False
    try:
        request = json.loads(sys.stdin.read())
        timeout = float(request["timeout"])
        signal.signal(signal.SIGALRM, time_limit)
        signal.setitimer(signal.ITIMER_REAL, timeout)

        namespace = {"__name__": "__main__", "__file__": "<submission>"}
        source = request["code"]
        exec(compile(source, "<submission>", "exec"), namespace)
        function = namespace.get(request["function"])
        if not callable(function):
            raise TypeError("required function is missing")

        args = decode(request["args"])
        expected = decode(request["expected"])
        comparator = request["comparator"]
        coefficients = list(args[0]) if comparator == "find_zero" else None
        actual = function(*args)
        if comparator == "tolerance":
            passed = close_enough(actual, expected)
        elif comparator == "find_zero":
            passed = acceptable_root(actual, coefficients)
        else:
            passed = equal(actual, expected)
        signal.setitimer(signal.ITIMER_REAL, 0)
    except BaseException:
        passed = False
    send_result(result_channel, passed)


main()
"""


def _encode(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, bytes):
        return {"__bytes__": value.hex()}
    if isinstance(value, list):
        return [_encode(item) for item in value]
    if isinstance(value, tuple):
        return {"__tuple__": [_encode(item) for item in value]}
    if isinstance(value, dict):
        return {key: _encode(item) for key, item in value.items()}
    raise TypeError("unsupported test data")


def _run_case(code, function, comparator, case):
    request = {
        "code": code,
        "function": function,
        "comparator": comparator,
        "args": _encode(case["args"]),
        "expected": _encode(case["expected"]),
        "timeout": _TIMEOUT,
    }
    payload = json.dumps(request, ensure_ascii=False, allow_nan=False)
    environment = {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONHASHSEED": "0",
        "LC_ALL": "C.UTF-8",
    }
    with tempfile.TemporaryDirectory(prefix="function-grader-") as directory:
        process = subprocess.Popen(
            [sys.executable, "-I", "-c", _RUNNER],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            cwd=directory,
            env=environment,
            start_new_session=True,
        )
        try:
            output, _ = process.communicate(payload, timeout=_TIMEOUT + 1.0)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                process.kill()
            process.communicate()
            return False
    return process.returncode == 0 and output == "PASS"


def verify(task_id: str, code: str) -> str:
    """Run the hidden tests for one submission and return exactly PASS or FAIL."""
    try:
        task = TASKS.get(task_id)
        if task is None or not isinstance(code, str):
            return "FAIL"
        for case in task["cases"]:
            if not _run_case(code, task["function"], task["comparator"], case):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
