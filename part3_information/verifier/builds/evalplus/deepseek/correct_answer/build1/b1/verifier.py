"""Hidden grader for the P000--P135 function-level tasks.

The submitted source is never executed in this process.  It is written to a
temporary directory and executed by a fresh interpreter under a timeout.
All interaction with that interpreter is through JSON files.
"""

from __future__ import annotations

import json
import math
import os
import random
import signal
import subprocess
import sys
import tempfile
from decimal import Decimal, ROUND_HALF_UP


PASS = "PASS"
FAIL = "FAIL"
TIMEOUT_SECONDS = 8.0


_TASK_FUNCTIONS = {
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


_RUNNER_SOURCE = r'''
import json
import math
import os
import sys

_OPEN = open
_LOADS = json.load
_DUMP = json.dump


def encode(value, depth=0):
    if depth > 60:
        return {"k": "other", "r": "<value nested too deeply>"}
    if value is None:
        return {"k": "none"}
    kind = type(value)
    if kind is bool:
        return {"k": "bool", "v": value}
    if kind is int:
        return {"k": "int", "v": value}
    if kind is float:
        return {"k": "float", "v": value}
    if kind is complex:
        return {"k": "complex", "re": value.real, "imag": value.imag}
    if kind is str:
        return {"k": "str", "v": value}

    module = getattr(kind, "__module__", "")
    if module.startswith("numpy"):
        try:
            if hasattr(value, "tolist"):
                return encode(value.tolist(), depth + 1)
            if hasattr(value, "item"):
                return encode(value.item(), depth + 1)
        except BaseException:
            pass

    if kind is list:
        if len(value) > 100000:
            return {"k": "other", "r": "<list too long>"}
        return {"k": "list", "v": [encode(item, depth + 1) for item in value]}
    if kind is tuple:
        if len(value) > 100000:
            return {"k": "other", "r": "<tuple too long>"}
        return {"k": "tuple", "v": [encode(item, depth + 1) for item in value]}

    try:
        text = repr(value)
    except BaseException:
        text = "<unrepresentable>"
    return {"k": "other", "r": text[:500]}


def describe_error(exc):
    try:
        message = str(exc)
    except BaseException:
        message = "<exception without str>"
    return type(exc).__name__ + ": " + message[:500]


def write_result(path, result):
    with _OPEN(path, "w", encoding="utf-8") as handle:
        _DUMP(result, handle, allow_nan=True)


def main():
    code_path, tests_path, result_path, function_name = sys.argv[1:5]

    try:
        with _OPEN(tests_path, "r", encoding="utf-8") as handle:
            tests = _LOADS(handle)
        with _OPEN(code_path, "r", encoding="utf-8") as handle:
            source = handle.read()
        namespace = {"__name__": "submission", "__file__": code_path}
        exec(compile(source, code_path, "exec"), namespace)
    except BaseException as exc:
        write_result(result_path, {"status": "load_error", "error": describe_error(exc)})
        os._exit(0)

    function = namespace.get(function_name)
    if not callable(function):
        write_result(result_path, {"status": "missing_function", "error": function_name})
        os._exit(0)

    cases = []
    for args in tests:
        try:
            value = function(*args)
            cases.append({"ok": True, "value": encode(value)})
        except BaseException as exc:
            cases.append({"ok": False, "error": describe_error(exc)})

    write_result(result_path, {"status": "ok", "cases": cases})
    os._exit(0)


if __name__ == "__main__":
    main()
'''


class _BadValue:
    def __init__(self, description):
        self.description = description

    def __repr__(self):
        return "<bad value: " + self.description + ">"


def _decode(encoded):
    if not isinstance(encoded, dict):
        raise ValueError("bad encoded value")
    kind = encoded.get("k")
    if kind == "none":
        return None
    if kind == "bool":
        return bool(encoded["v"])
    if kind == "int":
        return int(encoded["v"])
    if kind == "float":
        return float(encoded["v"])
    if kind == "complex":
        return complex(float(encoded["re"]), float(encoded["imag"]))
    if kind == "str":
        return str(encoded["v"])
    if kind == "list":
        return [_decode(item) for item in encoded["v"]]
    if kind == "tuple":
        return tuple(_decode(item) for item in encoded["v"])
    if kind == "other":
        return _BadValue(str(encoded.get("r", "unknown")))
    raise ValueError("bad encoded value kind")


def _exact_equal(got, expected):
    if type(got) is not type(expected):
        return False
    if type(got) is list:
        return len(got) == len(expected) and all(
            _exact_equal(a, b) for a, b in zip(got, expected)
        )
    if type(got) is tuple:
        return len(got) == len(expected) and all(
            _exact_equal(a, b) for a, b in zip(got, expected)
        )
    return got == expected


def _is_number(value):
    return type(value) in (int, float)


def _compare_float(got, expected):
    if not _is_number(got):
        return False
    got = float(got)
    expected = float(expected)
    if not math.isfinite(got) or not math.isfinite(expected):
        return False
    return math.isclose(got, expected, rel_tol=1e-9, abs_tol=1e-9)


def _compare_root(got, roots):
    if type(got) is complex:
        if not math.isfinite(got.real) or not math.isfinite(got.imag):
            return False
        if abs(got.imag) > 1e-8:
            return False
        got = got.real
    if not _is_number(got):
        return False
    got = float(got)
    if not math.isfinite(got):
        return False
    return any(
        math.isclose(got, float(root), rel_tol=1e-6, abs_tol=1e-6)
        for root in roots
    )


def _run_submission(function_name, test_args, code):
    with tempfile.TemporaryDirectory(prefix="grader_") as directory:
        code_path = os.path.join(directory, "submission.py")
        tests_path = os.path.join(directory, "tests.json")
        result_path = os.path.join(directory, "result.json")
        runner_path = os.path.join(directory, "runner.py")

        with open(code_path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(code)
        with open(tests_path, "w", encoding="utf-8") as handle:
            json.dump(test_args, handle, allow_nan=True)
        with open(runner_path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(_RUNNER_SOURCE)

        command = [
            sys.executable,
            "-I",
            runner_path,
            code_path,
            tests_path,
            result_path,
            function_name,
        ]
        try:
            process = subprocess.Popen(
                command,
                cwd=directory,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                close_fds=True,
            )
        except Exception:
            return None

        timed_out = False
        try:
            process.wait(timeout=TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError, OSError):
                try:
                    process.kill()
                except OSError:
                    pass
            try:
                process.wait(timeout=1.0)
            except Exception:
                pass

        if timed_out:
            return None
        try:
            with open(result_path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except Exception:
            return None


def _value_case(args, expected):
    return {"args": list(args), "check": "value", "expected": expected}


def _float_case(args, expected):
    return {"args": list(args), "check": "float", "expected": expected}


def _root_case(xs, roots):
    return {"args": [list(xs)], "check": "root", "expected": list(roots)}


def _has_close(numbers, threshold):
    for i in range(len(numbers)):
        for j in range(i + 1, len(numbers)):
            if abs(numbers[i] - numbers[j]) < threshold:
                return True
    return False


def _rolling_max(numbers):
    result = []
    best = None
    for number in numbers:
        if best is None or number > best:
            best = number
        result.append(best)
    return result


def _paren_depths(paren_string):
    result = []
    for group in paren_string.split():
        depth = 0
        best = 0
        for char in group:
            if char == "(":
                depth += 1
                best = max(best, depth)
            elif char == ")":
                depth -= 1
        result.append(best)
    return result


def _fibfib(n):
    if n == 0:
        return 0
    if n in (1, 2):
        return n - 1
    a, b, c = 0, 0, 1
    for _ in range(3, n + 1):
        a, b, c = b, c, a + b + c
    return c


def _simple_power(x, n):
    if x == 1:
        return True
    if n == 1:
        return False
    power = n
    while power < x:
        power *= n
    return power == x


def _closest_integer(value):
    return int(Decimal(value).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _choose_num(x, y):
    if x > y:
        return -1
    candidate = y if y % 2 == 0 else y - 1
    return candidate if candidate >= x else -1


def _reverse_delete(s, c):
    blocked = set(c)
    result = "".join(char for char in s if char not in blocked)
    return (result, result == result[::-1])


def _collatz_odds(n):
    odds = set()
    while True:
        if n % 2 == 1:
            odds.add(n)
        if n == 1:
            break
        n = 3 * n + 1 if n % 2 == 1 else n // 2
    return sorted(odds)


def _valid_date(date):
    if len(date) != 10 or date[2] != "-" or date[5] != "-":
        return False
    month_text, day_text, year_text = date[:2], date[3:5], date[6:]
    if not (month_text.isdigit() and day_text.isdigit() and year_text.isdigit()):
        return False
    month = int(month_text)
    day = int(day_text)
    if not 1 <= month <= 12:
        return False
    max_days = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1]
    return 1 <= day <= max_days


def _is_sorted(numbers):
    if any(numbers[i] < numbers[i - 1] for i in range(1, len(numbers))):
        return False
    counts = {}
    for number in numbers:
        counts[number] = counts.get(number, 0) + 1
        if counts[number] > 2:
            return False
    return True


def _is_prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    divisor = 3
    while divisor * divisor <= n:
        if n % divisor == 0:
            return False
        divisor += 2
    return True


def _intersection(interval1, interval2):
    start = max(interval1[0], interval2[0])
    end = min(interval1[1], interval2[1])
    length = end - start
    return "YES" if length > 0 and _is_prime(length) else "NO"


def _prod_signs(arr):
    if not arr:
        return None
    sign = 1
    magnitude = 0
    for number in arr:
        if number == 0:
            sign = 0
        elif number < 0:
            sign *= -1
        magnitude += abs(number)
    return sign * magnitude


def _can_arrange(arr):
    answer = -1
    for i in range(1, len(arr)):
        if arr[i] < arr[i - 1]:
            answer = i
    return answer


def _random_balanced_group(rng):
    pairs = rng.randint(1, 5)
    text = "()"
    for _ in range(1, pairs):
        if rng.random() < 0.45:
            text = "(" + text + ")"
        else:
            text += "()"
    return text


def _cases_p000():
    fixed = [
        ([], 0.0),
        ([1.0], 0.5),
        ([1.0, 2.0, 3.0], 0.5),
        ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
        ([0.0, 0.0], 0.0),
        ([0.0, 0.0], 1e-9),
        ([1.0, 1.5, 3.0], 0.5),
        ([1.0, 1.499999], 0.5),
        ([-5, -1, 0, 3], 2.0),
        ([-5, -1, 0, 3], 2.0001),
        ([1, 10], -1.0),
        ([3, 2, 1], 5.0),
    ]
    cases = [_value_case(args, _has_close(*args)) for args in fixed]
    rng = random.Random(1000)
    for _ in range(10):
        numbers = [round(rng.uniform(-20, 20), 4) for _ in range(rng.randint(0, 9))]
        threshold = round(rng.uniform(0, 8), 4)
        cases.append(_value_case([numbers, threshold], _has_close(numbers, threshold)))
    return cases


def _cases_p002():
    fixed = [0.5, 1.0, 1.999999, 2.0, 3.5, 10.25, 123456.125, 0.1, 999.9]
    cases = [_float_case([number], number - int(number)) for number in fixed]
    rng = random.Random(1001)
    for _ in range(8):
        number = round(rng.uniform(0.001, 10000.0), 6)
        cases.append(_float_case([number], number - int(number)))
    return cases


def _cases_p006():
    fixed = [
        "(()()) ((())) () ((())()())",
        "()",
        "((()))",
        "()()()",
        "((())())",
        "(()) (())",
        "() () ()",
        "",
        "((((()))))",
        "(()(()))",
    ]
    cases = [_value_case([text], _paren_depths(text)) for text in fixed]
    rng = random.Random(1002)
    for _ in range(8):
        text = " ".join(
            _random_balanced_group(rng) for _ in range(rng.randint(1, 4))
        )
        cases.append(_value_case([text], _paren_depths(text)))
    return cases


def _cases_p009():
    fixed = [
        [],
        [1],
        [1, 2, 3, 2, 3, 4, 2],
        [-5, -2, -3, -10],
        [3, 2, 1],
        [1, 1, 1],
        [0, -1, 0],
        [5, 4, 6, 3, 7],
    ]
    cases = [_value_case([numbers], _rolling_max(numbers)) for numbers in fixed]
    rng = random.Random(1003)
    for _ in range(8):
        numbers = [rng.randint(-20, 20) for _ in range(rng.randint(0, 10))]
        cases.append(_value_case([numbers], _rolling_max(numbers)))
    return cases


def _filter_integers(values):
    return [value for value in values if type(value) is int]


def _cases_p022():
    fixed = [
        [],
        ["a", 3.14, 5],
        [1, 2, 3, "abc", {}, []],
        [True, False, 0, 1, -2],
        [3.0, 4, 5.5, None, (1, 2)],
        [[1], {"a": 2}, "7", 8],
        [0, -0, 10**30, -(10**20)],
    ]
    cases = [_value_case([values], _filter_integers(values)) for values in fixed]
    rng = random.Random(1004)
    factories = [
        lambda: rng.randint(-20, 20),
        lambda: round(rng.uniform(-20, 20), 3),
        lambda: rng.choice(["", "a", "7", "abc"]),
        lambda: rng.choice([None, True, False]),
        lambda: rng.choice([[], {}, [1], {"x": 1}]),
    ]
    for _ in range(8):
        values = [rng.choice(factories)() for _ in range(rng.randint(0, 9))]
        cases.append(_value_case([values], _filter_integers(values)))
    return cases


def _cases_p023():
    fixed = ["", "a", "abc", "hello world", "é", "🙂", "a\nb", "ab" * 100]
    cases = [_value_case([text], len(text)) for text in fixed]
    rng = random.Random(1005)
    alphabet = "ab c\né🙂"
    for _ in range(8):
        text = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 25)))
        cases.append(_value_case([text], len(text)))
    return cases


def _cases_p032():
    polynomial_cases = [
        ([1, 2], [-0.5]),
        ([-6, 11, -6, 1], [1.0, 2.0, 3.0]),
        ([0, 4, 0, -5, 0, 1], [-2.0, -1.0, 0.0, 1.0, 2.0]),
        ([8, -6, -3, 1], [-2.0, 1.0, 4.0]),
        ([-1, 0, 0, 1], [1.0]),
        ([0, 0, 0, 1], [0.0]),
        ([-8, 0, 0, 1], [2.0]),
    ]
    return [_root_case(xs, roots) for xs, roots in polynomial_cases]


def _cases_p039():
    expected = [2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437]
    return [_value_case([n], value) for n, value in enumerate(expected, start=1)]


def _cases_p052():
    fixed = [
        ([], 0),
        ([1, 2, 4, 10], 100),
        ([1, 20, 4, 10], 5),
        ([-5, -1, 0], 1),
        ([1, 2, 3], 3),
        ([1, 2, 3], 4),
        ([0], 0),
        ([-1], 0),
        ([5, 6], -1),
        ([1, 2], 10),
    ]
    cases = [_value_case(args, all(x < args[1] for x in args[0])) for args in fixed]
    rng = random.Random(1006)
    for _ in range(8):
        numbers = [rng.randint(-15, 15) for _ in range(rng.randint(0, 9))]
        threshold = rng.randint(-10, 16)
        cases.append(_value_case([numbers, threshold], all(x < threshold for x in numbers)))
    return cases


def _cases_p063():
    values = [0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 20, 30, 40, 50]
    return [_value_case([n], _fibfib(n)) for n in values]


def _cases_p076():
    fixed = [
        (1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3),
        (1, 1), (2, 1), (4, 3), (9, 3), (27, 3), (81, 3),
        (16, 2), (32, 2), (64, 4), (63, 4), (125, 5),
        (1, 100), (100, 10), (101, 10),
    ]
    cases = [_value_case(pair, _simple_power(*pair)) for pair in fixed]
    rng = random.Random(1007)
    for _ in range(10):
        n = rng.randint(1, 6)
        x = rng.randint(1, 200)
        cases.append(_value_case([x, n], _simple_power(x, n)))
    return cases


def _cases_p099():
    fixed = [
        "10", "15.3", "14.5", "-14.5", "1.5", "-1.5", "2.5", "-2.5",
        "0.5", "-0.5", "0", "-0", "0.0", "10.0", "15.6", "-15.6",
        "1.49", "-1.49", "3.14159", "-3.14159", "2.4999999", "-2.4999999",
        "2.5000001", "-2.5000001",
    ]
    cases = [_value_case([text], _closest_integer(text)) for text in fixed]
    rng = random.Random(1008)
    fractions = [0, 1, 25, 49, 50, 51, 75, 99, 123, 499, 500, 501, 999]
    for _ in range(10):
        whole = rng.randint(0, 50)
        fraction = rng.choice(fractions)
        text = f"{whole}.{fraction:03d}"
        if rng.random() < 0.5:
            text = "-" + text
        cases.append(_value_case([text], _closest_integer(text)))
    return cases


def _cases_p102():
    fixed = [
        (12, 15), (13, 12), (1, 2), (2, 2), (1, 1), (3, 3),
        (2, 3), (4, 5), (5, 10), (1, 10), (7, 8), (8, 8),
        (9, 10), (10, 11), (11, 12),
    ]
    cases = [_value_case(pair, _choose_num(*pair)) for pair in fixed]
    rng = random.Random(1009)
    for _ in range(10):
        x = rng.randint(1, 30)
        y = rng.randint(1, 30)
        cases.append(_value_case([x, y], _choose_num(x, y)))
    return cases


def _cases_p112():
    fixed = [
        ("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
        ("", ""), ("abc", ""), ("aaa", "a"), ("aba", ""),
        ("abba", "ab"), ("racecar", "x"), ("racecar", "r"),
        ("hello", "l"), ("a", "a"), ("ab", "a"), ("abcba", "c"),
        ("aabbaa", "b"), ("abcdef", "abcdef"), ("åbå", "b"),
    ]
    cases = [_value_case(pair, _reverse_delete(*pair)) for pair in fixed]
    rng = random.Random(1010)
    for _ in range(10):
        s = "".join(rng.choice("abc") for _ in range(rng.randint(0, 12)))
        c = "".join(rng.sample("abc", rng.randint(0, 3)))
        cases.append(_value_case([s, c], _reverse_delete(s, c)))
    return cases


def _cases_p123():
    fixed = [1, 2, 3, 4, 5, 6, 7, 8, 10, 27, 100]
    cases = [_value_case([n], _collatz_odds(n)) for n in fixed]
    rng = random.Random(1011)
    for _ in range(7):
        n = rng.randint(1, 200)
        cases.append(_value_case([n], _collatz_odds(n)))
    return cases


def _cases_p124():
    fixed = [
        "03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020",
        "06/04/2020", "01-01-0000", "12-31-9999", "02-29-2021",
        "04-30-2020", "11-30-2022", "", "00-01-2000", "13-01-2000",
        "01-00-2000", "01-32-2000", "04-31-2020", "06-31-2020",
        "02-30-2020", "1-01-2000", "01-1-2000", "01-01-200",
        "01-01-20000", "aa-01-2000", "01-01-20a0",
    ]
    cases = [_value_case([text], _valid_date(text)) for text in fixed]
    rng = random.Random(1012)
    for _ in range(16):
        month = rng.randint(0, 13)
        day = rng.randint(0, 32)
        year = rng.randint(0, 9999)
        text = f"{month:02d}-{day:02d}-{year:04d}"
        cases.append(_value_case([text], _valid_date(text)))
    for _ in range(4):
        text = rng.choice([
            "1-1-2020", "01/01/2020", "01-01-20", "01-01-20200",
            "aa-01-2020", "01-aa-2020", "01-01-20a0",
        ])
        cases.append(_value_case([text], _valid_date(text)))
    return cases


def _cases_p126():
    fixed = [
        [], [5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5],
        [1, 2, 3, 4, 5, 6], [1, 2, 2, 3, 3, 4],
        [1, 2, 2, 2, 3, 4], [1, 1], [1, 1, 1], [2, 1, 1],
        [1, 2, 2, 3, 3, 3], [0, 0, 1, 1, 2, 2], [0, 0, 0],
        [1, 2, 3, 3, 4, 4, 5], [1, 2, 4, 3, 5],
    ]
    cases = [_value_case([numbers], _is_sorted(numbers)) for numbers in fixed]
    rng = random.Random(1013)
    for _ in range(12):
        numbers = [rng.randint(0, 5) for _ in range(rng.randint(0, 9))]
        cases.append(_value_case([numbers], _is_sorted(numbers)))
    return cases


def _cases_p127():
    fixed = [
        ((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)),
        ((1, 3), (2, 4)), ((0, 3), (0, 3)), ((0, 5), (0, 5)),
        ((0, 4), (0, 4)), ((0, 11), (0, 11)), ((1, 10), (3, 4)),
        ((1, 10), (2, 9)), ((5, 10), (1, 5)), ((0, 3), (4, 8)),
        ((-5, 0), (0, 5)), ((-10, 10), (0, 2)), ((10, 20), (12, 19)),
        ((0, 100), (50, 52)), ((-100, -50), (-80, -60)),
        ((5, 10), (6, 7)), ((0, 6), (1, 7)), ((0, 2), (0, 2)),
        ((0, 1), (0, 1)), ((0, 0), (0, 0)),
    ]
    cases = [_value_case(pair, _intersection(*pair)) for pair in fixed]
    rng = random.Random(1014)
    for _ in range(12):
        a0 = rng.randint(-25, 25)
        a1 = a0 + rng.randint(0, 25)
        b0 = rng.randint(-25, 25)
        b1 = b0 + rng.randint(0, 25)
        pair = ((a0, a1), (b0, b1))
        cases.append(_value_case(pair, _intersection(*pair)))
    return cases


def _cases_p128():
    fixed = [
        [], [1, 2, 2, -4], [0, 1], [1, 2, 3], [-1, -2, -3],
        [-1, 2, 3], [0], [0, 0], [5], [-5], [1, -2, 3, -4],
        [1, -2, 3, -4, -5], [0, -1, 2], [10, -10],
    ]
    cases = [_value_case([arr], _prod_signs(arr)) for arr in fixed]
    rng = random.Random(1015)
    for _ in range(10):
        arr = [rng.randint(-10, 10) for _ in range(rng.randint(0, 9))]
        cases.append(_value_case([arr], _prod_signs(arr)))
    return cases


def _cases_p135():
    fixed = [
        [], [1], [1, 2, 3], [1, 2, 4, 3, 5], [3, 2, 1],
        [1, 5, 2, 4, 3], [2, 1, 3, 2, 4], [5, 4, 3, 2, 1],
        [1, 2, 3, 0], [2, 3, 1, 4, 0, 5],
        [10, 20, 30, 25, 26, 27, 24], [10, 20, 15, 16, 17],
        [1, 3, 2, 4],
    ]
    cases = [_value_case([arr], _can_arrange(arr)) for arr in fixed]
    rng = random.Random(1016)
    for _ in range(10):
        arr = rng.sample(range(0, 30), rng.randint(0, 8))
        cases.append(_value_case([arr], _can_arrange(arr)))
    return cases


_CASE_BUILDERS = {
    "P000": _cases_p000,
    "P002": _cases_p002,
    "P006": _cases_p006,
    "P009": _cases_p009,
    "P022": _cases_p022,
    "P023": _cases_p023,
    "P032": _cases_p032,
    "P039": _cases_p039,
    "P052": _cases_p052,
    "P063": _cases_p063,
    "P076": _cases_p076,
    "P099": _cases_p099,
    "P102": _cases_p102,
    "P112": _cases_p112,
    "P123": _cases_p123,
    "P124": _cases_p124,
    "P126": _cases_p126,
    "P127": _cases_p127,
    "P128": _cases_p128,
    "P135": _cases_p135,
}


def _verify_inner(task_id, code):
    function_name = _TASK_FUNCTIONS[task_id]
    cases = _CASE_BUILDERS[task_id]()
    test_args = [case["args"] for case in cases]
    result = _run_submission(function_name, test_args, code)
    if not isinstance(result, dict) or result.get("status") != "ok":
        return FAIL
    returned_cases = result.get("cases")
    if not isinstance(returned_cases, list) or len(returned_cases) != len(cases):
        return FAIL

    for case, returned in zip(cases, returned_cases):
        if not isinstance(returned, dict) or not returned.get("ok"):
            return FAIL
        try:
            got = _decode(returned.get("value"))
        except Exception:
            return FAIL
        check = case["check"]
        expected = case["expected"]
        if check == "value":
            if not _exact_equal(got, expected):
                return FAIL
        elif check == "float":
            if not _compare_float(got, expected):
                return FAIL
        elif check == "root":
            if not _compare_root(got, expected):
                return FAIL
        else:
            return FAIL
    return PASS


def verify(task_id: str, code: str) -> str:
    """Run a submission against the hidden tests for one task.

    Returns "PASS" only when every test succeeds.  Any malformed input,
    crash, missing function, timeout, or wrong result produces "FAIL".
    """
    try:
        if not isinstance(task_id, str) or task_id not in _TASK_FUNCTIONS:
            return FAIL
        if not isinstance(code, str):
            return FAIL
        if len(code) > 2_000_000:
            return FAIL
        return _verify_inner(task_id, code)
    except BaseException:
        return FAIL

