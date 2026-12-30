"""Hidden grader for the function-level coding tasks in this batch."""

from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any


_TIME_LIMIT_PER_TEST = 4.0
_TOTAL_TIME_BUDGET = 29.0
_RUNNER_SOURCE = '''\
import json
import math
import numbers
import os
import sys


def _is_builtin_container_type(value, name):
    return type(value) is getattr(__builtins__, name, None) or (
        type(value).__module__ == "builtins" and type(value).__name__ == name
    )


def _compare(task_id, result, expected):
    if task_id == "P032":
        if not isinstance(result, numbers.Real) or not math.isfinite(float(result)):
            return False
        xs = json.loads(os.environ["VERIFIER_POLY"])
        try:
            residual = sum(coeff * math.pow(float(result), index)
                           if index else coeff
                           for index, coeff in enumerate(xs))
        except (ArithmeticError, ValueError, TypeError, OverflowError):
            return False
        return math.isfinite(residual) and abs(residual) <= 1e-4

    if task_id == "P002":
        if not isinstance(result, numbers.Real):
            return False
        return math.isfinite(float(result)) and abs(float(result) - expected) <= 1e-6

    if expected is None:
        return result is None

    expected_type = type(expected)
    if task_id == "P112" and expected_type is list:
        expected_type = tuple
    if expected_type is list:
        if not _is_builtin_container_type(result, "list") or len(result) != len(expected):
            return False
        return all(_compare(task_id, item, wanted)
                   for item, wanted in zip(result, expected))

    if expected_type is tuple:
        if not _is_builtin_container_type(result, "tuple") or len(result) != len(expected):
            return False
        return all(_compare(task_id, item, wanted)
                   for item, wanted in zip(result, expected))

    return bool(result == expected)


def _main():
    submission_path = sys.argv[1]
    task_id = sys.argv[2]
    case_index = int(sys.argv[3])
    namespace = runpy_run(submission_path)
    function_name = os.environ["VERIFIER_FUNCTION"]
    if function_name not in namespace:
        return
    case = json.loads(os.environ["VERIFIER_CASE"])
    result = namespace[function_name](*case["args"])
    result_path = os.environ["VERIFIER_RESULT_PATH"]
    verdict = _compare(task_id, result, case["expected"])
    with open(result_path, "w", encoding="utf-8") as result_file:
        result_file.write("PASS" if verdict else "FAIL")


def runpy_run(path):
    import runpy
    return runpy.run_path(path, run_name="__main__")


if __name__ == "__main__":
    _main()
'''


def _fibfib(n: int) -> int:
    values = [0, 0, 1]
    if n < 3:
        return values[n]
    for _ in range(3, n + 1):
        values = [values[1], values[2], values[0] + values[1] + values[2]]
    return values[2]


def _collatz_odd(n: int) -> list[int]:
    values = set()
    current = n
    while True:
        if current % 2:
            values.add(current)
            if current == 1:
                return sorted(values)
            current = 3 * current + 1
        else:
            current //= 2


def _poly_from_roots(roots, scale=1):
    coefficients = [scale]
    for root in roots:
        coefficients = [0] + coefficients
        for index in range(len(coefficients) - 1):
            coefficients[index] -= coefficients[index + 1] * root
    return coefficients


def _is_prime(value: int) -> bool:
    if value < 2:
        return False
    for prime in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if value % prime == 0:
            return value == prime
    d = value - 1
    shift = 0
    while d % 2 == 0:
        d //= 2
        shift += 1
    for base in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        x = pow(base, d, value)
        if x in (1, value - 1):
            continue
        for _ in range(shift - 1):
            x = (x * x) % value
            if x == value - 1:
                break
        else:
            return False
    return True


_TEST_CASES: dict[str, list[dict[str, Any]]] = {
    "P000": [
        {"args": ([], 1.0), "expected": False},
        {"args": ([1.0], 1.0), "expected": False},
        {"args": ([1.0, 2.0, 3.0, 4.0, 5.0], 1.0), "expected": False},
        {"args": ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3), "expected": True},
        {"args": ([1.0, 2.0, 3.0, 2.9, 5.0, 6.0], 0.1), "expected": False},
        {"args": ([0.1, 0.5, 1.0, 1.5, 2.0], 0.4), "expected": False},
        {"args": ([-1.0, -1.05, 2.0], 0.1), "expected": True},
    ],
    "P002": [
        {"args": (3.5,), "expected": 0.5},
        {"args": (1.0,), "expected": 0.0},
        {"args": (1000000000.0,), "expected": 0.0},
        {"args": (123456789.25,), "expected": 0.25},
        {"args": (1e-13,), "expected": 1e-13},
        {"args": (1e-323,), "expected": 1e-323},
        {"args": (2900000000.125,), "expected": 0.125},
    ],
    "P006": [
        {"args": ("",), "expected": []},
        {"args": ("(()()) ((())) () ((())()())",), "expected": [2, 3, 1, 3]},
        {"args": ("()",), "expected": [1]},
        {"args": ("((()))",), "expected": [3]},
        {"args": ("() (()) ((()))",), "expected": [1, 2, 3]},
    ],
    "P009": [
        {"args": ([],), "expected": []},
        {"args": ([1],), "expected": [1]},
        {"args": ([1, 2, 3, 2, 3, 4, 2],), "expected": [1, 2, 3, 3, 3, 4, 4]},
        {"args": ([5, 4, 3, 2, 1],), "expected": [5, 5, 5, 5, 5]},
        {"args": ([-3, -1, -4, 0, -2, 7],), "expected": [-3, -1, -1, 0, 0, 7]},
    ],
    "P022": [
        {"args": (["a", 3.14, 5],), "expected": [5]},
        {"args": ([True, False, None, 0, -10, "test", [], {}, 3.14],),
         "expected": [0, -10]},
        {"args": ([1, 2, 3, "abc", {}, []],), "expected": [1, 2, 3]},
        {"args": ([[], [1], 2, 3.0],), "expected": [2]},
    ],
    "P023": [
        {"args": ("",), "expected": 0},
        {"args": ("abc",), "expected": 3},
        {"args": ("àèìòùáéíóúýâêîôûãñõäëïöüÿç",), "expected": 26},
        {"args": ("a" * 301,), "expected": 301},
    ],
    "P032": [
        {"args": ([1, 2],), "expected": None},
        {"args": ([-6, 11, -6, 1],), "expected": None},
        {"args": (_poly_from_roots([0, 1, 2]),), "expected": None},
        {"args": (_poly_from_roots([-2, 0, 3], 1900000000),), "expected": None},
        {"args": ([1, -2, 1, 0],), "expected": None},
        {"args": ([0, 0],), "expected": None},
        {"args": ([0] * 8,), "expected": None},
        {"args": (_poly_from_roots([-4, -1, 1, 3, 5, 7], 123456789),),
         "expected": None},
    ],
    "P039": [
        {"args": (1,), "expected": 2},
        {"args": (2,), "expected": 3},
        {"args": (5,), "expected": 89},
        {"args": (10,), "expected": 433494437},
        {"args": (12,), "expected": 99194853094755497},
    ],
    "P052": [
        {"args": ([], 5), "expected": True},
        {"args": ([], 0), "expected": True},
        {"args": ([], -1), "expected": True},
        {"args": ([1, 8, 4, 10], 10), "expected": False},
        {"args": ([1, 2, 3], 5), "expected": True},
        {"args": ([-1, 0, 2], 3), "expected": True},
    ],
    "P063": [
        {"args": (0,), "expected": _fibfib(0)},
        {"args": (1,), "expected": _fibfib(1)},
        {"args": (2,), "expected": _fibfib(2)},
        {"args": (5,), "expected": _fibfib(5)},
        {"args": (8,), "expected": _fibfib(8)},
        {"args": (30,), "expected": _fibfib(30)},
        {"args": (102,), "expected": _fibfib(102)},
    ],
    "P076": [
        {"args": (1, 0), "expected": True},
        {"args": (1, 4), "expected": True},
        {"args": (0, 0), "expected": True},
        {"args": (0, 2), "expected": False},
        {"args": (-1, 0), "expected": False},
        {"args": (16, -2), "expected": True},
        {"args": (-2, -2), "expected": True},
        {"args": (-8, 2), "expected": False},
        {"args": (125, 5), "expected": True},
        {"args": (3, 1), "expected": False},
        {"args": (2 ** 72, 2), "expected": True},
        {"args": (2 ** 72 + 1, 2), "expected": False},
        {"args": (3 ** 44, 3), "expected": True},
    ],
    "P099": [
        {"args": ("10",), "expected": 10},
        {"args": ("15.3",), "expected": 15},
        {"args": ("14.5",), "expected": 15},
        {"args": ("-14.5",), "expected": -15},
        {"args": ("0.5",), "expected": 1},
        {"args": ("-0.5",), "expected": -1},
        {"args": ("-6.00",), "expected": -6},
        {"args": ("0900",), "expected": 900},
        {"args": ("09.999",), "expected": 10},
        {"args": ("11.",), "expected": 11},
        {"args": (".5",), "expected": 1},
        {"args": ("-.27859",), "expected": 0},
        {"args": ("-0",), "expected": 0},
        {"args": ("39456789009000000001",), "expected": 39456789008999997440},
    ],
    "P102": [
        {"args": (12, 15), "expected": 14},
        {"args": (13, 12), "expected": -1},
        {"args": (1, 1), "expected": -1},
        {"args": (2, 2), "expected": 2},
        {"args": (999999, 1000001), "expected": 1000000},
    ],
    "P112": [
        {"args": ("abcde", "ae"), "expected": ("bcd", False)},
        {"args": ("abcdef", "b"), "expected": ("acdef", False)},
        {"args": ("abcdedcba", "ab"), "expected": ("cdedc", True)},
        {"args": ("", "abc"), "expected": ("", True)},
        {"args": ("aeiou", "aeiou"), "expected": ("", True)},
    ],
    "P123": [
        {"args": (1,), "expected": [1]},
        {"args": (2,), "expected": [1]},
        {"args": (5,), "expected": [1, 5]},
        {"args": (6,), "expected": [1, 3, 5]},
        {"args": (27,), "expected": _collatz_odd(27)},
        {"args": (10 ** 34 + 123456789,), "expected": _collatz_odd(10 ** 34 + 123456789)},
    ],
    "P124": [
        {"args": ("03-11-2000",), "expected": True},
        {"args": ("06-04-2020",), "expected": True},
        {"args": ("02-29-2021",), "expected": True},
        {"args": ("02-29-2000",), "expected": True},
        {"args": ("15-01-2012",), "expected": False},
        {"args": ("04-0-2040",), "expected": False},
        {"args": ("2-29-2001",), "expected": False},
        {"args": ("06-04-202",), "expected": False},
        {"args": ("06-04-2020 ",), "expected": False},
        {"args": ("06-04-2020\n",), "expected": False},
        {"args": ("06/04/2020",), "expected": False},
        {"args": ("13-01-2020",), "expected": False},
        {"args": ("00-01-2020",), "expected": False},
        {"args": ("01-00-2020",), "expected": False},
        {"args": ("02-30-2020",), "expected": False},
        {"args": ("04-31-2020",), "expected": False},
    ],
    "P126": [
        {"args": ([],), "expected": True},
        {"args": ([5],), "expected": True},
        {"args": ([1, 2, 3, 4, 5],), "expected": True},
        {"args": ([1, 3, 2, 4, 5],), "expected": False},
        {"args": ([1, 2, 2, 3, 3, 4],), "expected": True},
        {"args": ([1, 2, 2, 2, 3, 4],), "expected": False},
        {"args": ([0, 0, 1],), "expected": True},
    ],
    "P127": [
        {"args": ([1, 2], [2, 3]), "expected": "NO"},
        {"args": ([-1, 1], [0, 4]), "expected": "NO"},
        {"args": ([-3, -1], [-5, 5]), "expected": "YES"},
        {"args": ([1, 3], [2, 4]), "expected": "NO"},
        {"args": ([1, 5], [2, 6]), "expected": "YES"},
        {"args": ([0, 1099999997], [0, 1099999997]), "expected": "YES"},
        {"args": ([0, 1099999998], [0, 1099999998]), "expected": "NO"},
    ],
    "P128": [
        {"args": ([],), "expected": None},
        {"args": ([1, 2, 2, -4],), "expected": -9},
        {"args": ([0, 1],), "expected": 0},
        {"args": ([-1, -2, -3],), "expected": -6},
        {"args": ([-1, 2, -3],), "expected": 6},
        {"args": ([0, 0, -1],), "expected": 0},
    ],
    "P135": [
        {"args": ([1, 2, 4, 3, 5],), "expected": 3},
        {"args": ([1, 2, 3],), "expected": -1},
        {"args": ([2, 1],), "expected": 1},
        {"args": ([1, 3, 2, 4, 0],), "expected": 4},
        {"args": ([5, 4, 3, 2, 1],), "expected": 4},
    ],
}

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


def _write_runner(path: Path) -> None:
    path.write_text(_RUNNER_SOURCE, encoding="utf-8")


def _kill_process_group(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, 15)
    except (ProcessLookupError, PermissionError):
        pass
    try:
        process.wait(timeout=0.2)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, 9)
        except (ProcessLookupError, PermissionError):
            pass
        process.wait(timeout=1.0)


def _verify(task_id: str, code: str) -> str:
    if task_id not in _FUNCTION_NAMES:
        return "FAIL"
    if not isinstance(code, str):
        return "FAIL"

    temporary_directory = tempfile.mkdtemp(prefix="function_grader_")
    try:
        submission_path = Path(temporary_directory) / "submission.py"
        runner_path = Path(temporary_directory) / "runner.py"
        result_path = Path(temporary_directory) / "result.txt"
        submission_path.write_text(code, encoding="utf-8")
        _write_runner(runner_path)

        deadline = time.monotonic() + _TOTAL_TIME_BUDGET
        for index, test_case in enumerate(_TEST_CASES[task_id]):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return "FAIL"
            timeout = min(_TIME_LIMIT_PER_TEST, remaining)
            if result_path.exists():
                result_path.unlink()

            environment = os.environ.copy()
            environment.update({
                "VERIFIER_CASE": json.dumps(test_case, separators=(",", ":")),
                "VERIFIER_FUNCTION": _FUNCTION_NAMES[task_id],
                "VERIFIER_RESULT_PATH": str(result_path),
                "PYTHONIOENCODING": "utf-8",
            })
            if task_id == "P032":
                environment["VERIFIER_POLY"] = json.dumps(test_case["args"][0])

            process = subprocess.Popen(
                [sys.executable, "-I", str(runner_path), str(submission_path),
                 task_id, str(index)],
                cwd=temporary_directory,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            timed_out = False
            try:
                return_code = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                _kill_process_group(process)
            if timed_out or process.returncode != 0 or not result_path.exists():
                return "FAIL"
            verdict = result_path.read_text(encoding="ascii", errors="ignore").strip()
            if verdict != "PASS":
                return "FAIL"
        return "PASS"
    finally:
        shutil.rmtree(temporary_directory, ignore_errors=True)


def verify(task_id: str, code: str) -> str:
    """Return PASS only when the submitted program passes every hidden test."""
    try:
        return _verify(task_id, code)
    except BaseException:
        return "FAIL"
