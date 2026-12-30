import json
import math
import os
import resource
import signal
import subprocess
import sys
import tempfile
import time


def _odd_collatz(number):
    values = set()
    current = number
    while True:
        if current % 2:
            values.add(current)
        if current == 1:
            return sorted(values)
        current = 3 * current + 1 if current % 2 else current // 2


CASES = {
    "P000": [
        (([], 0.5), False),
        (([1.0], 0.5), False),
        (([1.0, 2.0, 3.0, 4.0, 5.0], 1.0), False),
        (([1.0, 2.0, 3.0, 2.9, 5.0, 6.0], 0.1), False),
        (([0.1, 0.5, 1.0, 1.5, 2.0], 0.4), False),
        (([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3), True),
        (([-1.5, 3.0, -1.4], 0.2), True),
    ],
    "P002": [
        ((3.5,), 0.5),
        ((1.0,), 0.0),
        ((1000000000.0,), 0.0),
        ((123456789.123456,), 0.123456),
        ((1e-13,), 1e-13),
        ((5e-324,), 5e-324),
        ((2890000000.75,), 0.75),
    ],
    "P006": [
        (("",), []),
        (("()()",), [1]),
        (("((()))",), [3]),
        (("(()()) ((())) () ((())()())",), [2, 3, 1, 3]),
    ],
    "P009": [
        (([],), []),
        (([7],), [7]),
        (([1, 2, 3, 2, 3, 4, 2],), [1, 2, 3, 3, 3, 4, 4]),
        (([5, 4, 3, 2, 1],), [5, 5, 5, 5, 5]),
        (([-3, -2, -4, -1],), [-3, -2, -2, -1]),
    ],
    "P022": [
        (([],), []),
        (([1, 2, 3],), [1, 2, 3]),
        ((["a", 3.14, 5],), [5]),
        (([True, False, None, 0, -10, "test", [], {}, 3.14, 3.0],), [0, -10]),
        (([2, [3], (4,), {"5": 5}],), [2]),
    ],
    "P023": [
        (("",), 0),
        (("abc",), 3),
        (("àèìòùáéíóúýâêîôûãñõäëïöüÿç",), 26),
    ],
    "P032": [
        (([1, 2],), "find_zero"),
        (([2, -3, 0, 1],), "find_zero"),
        (([1900000000, -1900000000, 1, 1],), "find_zero"),
        (([1, 2, 0, 0],), "find_zero"),
        (([0, 0],), "find_zero"),
        (([0] * 8,), "find_zero"),
    ],
    "P039": [
        ((1,), 2),
        ((2,), 3),
        ((3,), 5),
        ((5,), 89),
        ((9,), 514229),
        ((11,), 2971215073),
        ((12,), 99194853094755497),
    ],
    "P052": [
        (([], 5), True),
        (([], 0), True),
        (([], -1), True),
        (([1, 2, 4, 10], 100), True),
        (([1, 20, 4, 10], 5), False),
        (([1, 8, 4, 10], 10), False),
        (([-5, 0, 4], 1), False),
    ],
    "P063": [
        ((0,), 0),
        ((1,), 0),
        ((2,), 1),
        ((5,), 4),
        ((8,), 24),
        ((20,), 35890),
        ((102,), 180396380815100901214157639),
    ],
    "P076": [
        ((1, 0), True),
        ((1, 7), True),
        ((0, 0), True),
        ((0, 2), False),
        ((-1, 0), False),
        ((2, 2), True),
        ((8, 2), True),
        ((3, 2), False),
        ((3, 1), False),
        ((16, -2), True),
        ((-2, -2), True),
        ((-8, 2), False),
        ((2361183241434822606848, 2), True),
    ],
    "P099": [
        (("10",), 10),
        (("15.3",), 15),
        (("-6.00",), -6),
        (("0900",), 900),
        (("09.999",), 10),
        (("11.",), 11),
        ((".5",), 1),
        (("-.27859",), 0),
        (("-0",), 0),
        (("14.5",), 15),
        (("-14.5",), -15),
        (("2.5",), 3),
        (("-2.5",), -3),
        (("-0.5",), -1),
        (("-2.4999999999999996",), -2),
        (("39456789009000000001",), 39456789008999997440),
    ],
    "P099": [
        (("10",), 10),
        (("15.3",), 15),
        (("-6.00",), -6),
        (("0900",), 900),
        (("09.999",), 10),
        (("11.",), 11),
        ((".5",), 1),
        (("-.27859",), 0),
        (("-0",), 0),
        (("14.5",), 15),
        (("-14.5",), -15),
        (("2.5",), 3),
        (("-2.5",), -3),
        (("39456789009000000001",), 39456789008999997440),
    ],
    "P102": [
        ((12, 15), 14),
        ((13, 12), -1),
        ((13, 13), -1),
        ((12, 12), 12),
        ((1, 2), 2),
        ((999001, 1000001), 1000000),
    ],
    "P112": [
        (("abcde", "ae"), ("bcd", False)),
        (("abcdef", "b"), ("acdef", False)),
        (("abcdedcba", "ab"), ("cdedc", True)),
        (("", ""), ("", True)),
        (("racecar", ""), ("racecar", True)),
        (("abab", "ab"), ("", True)),
    ],
    "P123": [
        ((1,), [1]),
        ((2,), [1]),
        ((5,), [1, 5]),
        ((27,), _odd_collatz(27)),
        ((999999999999999999999999999999999,), _odd_collatz(999999999999999999999999999999999)),
    ],
    "P124": [
        (("",), False),
        (("03-11-2000",), True),
        (("06-04-2020",), True),
        (("02-29-2021",), True),
        (("15-01-2012",), False),
        (("04-0-2040",), False),
        (("2-29-2001",), False),
        (("06-04-202",), False),
        (("06-04-20200",), False),
        (("06-04-2020 ",), False),
        ((" 06-04-2020",), False),
        (("06-04-2020\n",), False),
        (("06/04/2020",), True),
        (("06-042020",), False),
        (("00-04-2020",), False),
        (("13-04-2020",), False),
        (("04-00-2020",), False),
        (("04-31-2020",), False),
        (("04-31-2020x",), False),
    ],
    "P126": [
        (([],), True),
        (([5],), True),
        (([1, 2, 3, 4, 5],), True),
        (([1, 3, 2, 4, 5],), False),
        (([1, 2, 2, 3, 3, 4],), True),
        (([1, 2, 2, 2, 3, 4],), False),
        (([1, 2, 3, 4, 5, 4],), False),
    ],
    "P127": [
        (([1, 2], [2, 3]), "NO"),
        (([-1, 1], [0, 4]), "NO"),
        (([-3, -1], [-5, 5]), "YES"),
        (([1, 3], [2, 4]), "NO"),
        (([1, 20], [2, 7]), "YES"),
        (([0, 1000000000], [63, 1100000000]), "YES"),
        (([1, 1000000000], [1100000000, 1200000000]), "NO"),
    ],
    "P128": [
        (([],), None),
        (([1, 2, 2, -4],), -9),
        (([0, 1],), 0),
        (([2, 3, -4],), -9),
        (([-1, -2, -3],), -6),
        (([-1, 2, -3, 4],), 10),
    ],
    "P135": [
        (([1, 2, 4, 3, 5],), 3),
        (([1, 2, 3],), -1),
        (([5, 4, 3],), 2),
        (([1, 3, 2, 4, 5, 4],), 5),
    ],
}


RUNNER = r'''
import json
import sys


def encode(value):
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, list):
        return {"__container__": "list", "items": [encode(item) for item in value]}
    if isinstance(value, tuple):
        return {"__container__": "tuple", "items": [encode(item) for item in value]}
    if isinstance(value, dict):
        return {"__container__": "dict", "items": [[encode(key), encode(item)] for key, item in value.items()]}
    if hasattr(value, "item") and not hasattr(value, "__iter__"):
        try:
            return value.item()
        except Exception:
            pass
    return {"__unknown__": repr(value)}


def main():
    request = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    task_name = request["task_name"]
    arguments = request["arguments"]
    try:
        module_globals = {
            "__name__": "__main__",
            "__file__": "<submission>",
            "__builtins__": __builtins__,
        }
        exec(compile(request["code"], "<submission>", "exec"), module_globals)
        function = module_globals[task_name]
        if not callable(function):
            raise TypeError("task name is not callable")
        result = function(*arguments)
        payload = {"ok": True, "result": encode(result)}
    except BaseException as exc:
        try:
            detail = f"{type(exc).__name__}: {exc}"
        except Exception:
            detail = type(exc).__name__
        payload = {"ok": False, "error": detail}
    try:
        sys.stdout.write(json.dumps(payload, separators=(",", ":"), allow_nan=True))
        sys.stdout.flush()
    except Exception:
        try:
            sys.stdout.write('{"ok": false, "error": "result serialization failed"}')
            sys.stdout.flush()
        except Exception:
            pass


main()
'''


class _SubmissionResult:
    __slots__ = ("ok", "result", "error", "timed_out")

    def __init__(self, ok, result, error, timed_out):
        self.ok = ok
        self.result = result
        self.error = error
        self.timed_out = timed_out


def _reference_poly(coefficients, x):
    return sum(coeff * math.pow(x, index) for index, coeff in enumerate(coefficients))


def _closest_reference(value):
    number = float(value)
    floor_value = math.floor(number)
    if number < 0:
        if number - floor_value <= 0.5:
            return floor_value
        return math.ceil(number)
    if number - floor_value < 0.5:
        return floor_value
    return math.ceil(number)


def _compare(expected, actual):
    if isinstance(actual, dict) and "__container__" in actual:
        expected_type = type(expected).__name__
        if expected_type != actual["__container__"]:
            return False
        if expected_type == "list":
            items = expected
        elif expected_type == "tuple":
            items = expected
        elif expected_type == "dict":
            items = [list(item) for item in expected.items()]
        else:
            return False
        actual_items = actual["items"]
        if len(items) != len(actual_items):
            return False
        if expected_type == "dict":
            try:
                actual_pairs = []
                for key_item, value_item in actual_items:
                    if isinstance(key_item, list) and len(key_item) == 2:
                        key = _plain(key_item[0]) if key_item[0] == "__scalar__" else key_item[0]
                    else:
                        key = key_item
                    actual_pairs.append((key, value_item))
                actual_pairs.sort(key=lambda pair: repr(pair[0]))
                expected_pairs = sorted(expected.items(), key=lambda pair: repr(pair[0]))
                return all(
                    _compare(expected_key, actual_key) and _compare(expected_value, actual_value)
                    for (expected_key, expected_value), (actual_key, actual_value)
                    in zip(expected_pairs, actual_pairs)
                )
            except Exception:
                return False
        return all(_compare(expected_item, actual_item) for expected_item, actual_item in zip(items, actual_items))
    if isinstance(actual, dict) and "__unknown__" in actual:
        return str(actual["__unknown__"]) == str(expected)
    try:
        return bool(actual == expected)
    except Exception:
        return False


def _run_case(code, task_name, arguments, timeout):
    with tempfile.TemporaryDirectory(prefix="hidden-grader-") as directory:
        request = json.dumps(
            {"code": code, "task_name": task_name, "arguments": arguments},
            separators=(",", ":"),
        ).encode("utf-8")
        def start_submission():
            os.setsid()
            try:
                resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 * 1024 * 1024,) * 2)
                resource.setrlimit(resource.RLIMIT_CPU, (6, 6))
                resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 * 1024,) * 2)
            except Exception:
                pass

        try:
            process = subprocess.Popen(
                [sys.executable, "-I", "-c", RUNNER],
                cwd=directory,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                preexec_fn=start_submission,
            )
        except Exception:
            return _SubmissionResult(False, None, "failed to start submission", False)
        try:
            stdout, _ = process.communicate(request, timeout=timeout)
            payload = json.loads(stdout.decode("utf-8", errors="replace"))
            if payload.get("ok"):
                return _SubmissionResult(True, payload.get("result"), None, False)
            return _SubmissionResult(False, None, payload.get("error", "submission raised"), False)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except Exception:
                try:
                    process.kill()
                except Exception:
                    pass
            try:
                process.communicate()
            except Exception:
                pass
            return _SubmissionResult(False, None, "time limit exceeded", True)
        except Exception:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except Exception:
                try:
                    process.kill()
                except Exception:
                    pass
            try:
                process.communicate()
            except Exception:
                pass
            return _SubmissionResult(False, None, "invalid submission result", False)


def _check_find_zero(coefficients, result):
    try:
        if isinstance(result, complex):
            return False
        numeric = float(result)
        return math.isfinite(numeric) and abs(_reference_poly(coefficients, numeric)) <= 1e-4
    except Exception:
        return False


def verify(task_id: str, code: str) -> str:
    start = time.monotonic()
    global_deadline = start + 29.0
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL"
        cases = CASES.get(task_id)
        if cases is None:
            return "FAIL"
        task_name = {
            "P000": "has_close_elements", "P002": "truncate_number",
            "P006": "parse_nested_parens", "P009": "rolling_max",
            "P022": "filter_integers", "P023": "strlen", "P032": "find_zero",
            "P039": "prime_fib", "P052": "below_threshold", "P063": "fibfib",
            "P076": "is_simple_power", "P099": "closest_integer",
            "P102": "choose_num", "P112": "reverse_delete", "P123": "get_odd_collatz",
            "P124": "valid_date", "P126": "is_sorted", "P127": "intersection",
            "P128": "prod_signs", "P135": "can_arrange",
        }[task_id]

        for arguments, expected in cases:
            remaining = global_deadline - time.monotonic()
            if remaining <= 0.02:
                return "FAIL"
            result = _run_case(code, task_name, list(arguments), min(4.0, remaining))
            if not result.ok:
                return "FAIL"
            if task_id == "P002":
                try:
                    if isinstance(result.result, (str, bytes)) or abs(
                        float(result.result) - float(expected)
                    ) > 1e-6:
                        return "FAIL"
                except Exception:
                    return "FAIL"
            elif task_id == "P032":
                if not _check_find_zero(arguments[0], result.result):
                    return "FAIL"
            elif task_id == "P099":
                try:
                    if not _compare(_closest_reference(arguments[0]), result.result):
                        return "FAIL"
                except Exception:
                    return "FAIL"
            elif not _compare(expected, result.result):
                return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
