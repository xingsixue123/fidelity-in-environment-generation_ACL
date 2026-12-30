from __future__ import annotations

import ast
import json
import math
import os
import random
import subprocess
import sys
import tempfile


_SUBPROCESS_TIMEOUT = 5.0
_TASK_IDS = (
    "P000", "P002", "P006", "P009", "P022", "P023", "P032", "P039", "P052",
    "P063", "P076", "P099", "P102", "P112", "P123", "P124", "P126", "P127",
    "P128", "P135",
)


def verify(task_id: str, code: str) -> str:
    if task_id not in _TASK_IDS:
        return "FAIL"

    if not _is_safe_module(code):
        return "FAIL"

    root = os.path.dirname(__file__)
    with tempfile.TemporaryDirectory(prefix="function_grader_") as directory:
        submission_path = os.path.join(directory, "submission.py")
        harness_path = os.path.join(directory, "harness.py")
        try:
            with open(submission_path, "w", encoding="utf-8") as file:
                file.write(code)
            with open(harness_path, "w", encoding="utf-8") as file:
                file.write(_HARNESS_TEMPLATE)
        except OSError:
            return "FAIL"

        command = [
            sys.executable,
            harness_path,
            submission_path,
            task_id,
            json.dumps({"seed": 25001998}),
        ]
        try:
            result = subprocess.run(
                command,
                cwd=directory,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=_SUBPROCESS_TIMEOUT,
                check=False,
                env={"PATH": "/usr/bin:/bin", "PYTHONHASHSEED": "0"},
            )
        except (subprocess.TimeoutExpired, OSError):
            return "FAIL"

    if result.returncode != 0 or result.stdout != b"PASS\n":
        return "FAIL"
    return "PASS"


def _is_safe_module(code: str) -> bool:
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, TypeError):
        return False
    return all(not isinstance(node, node_type) for node in tree.body for node_type in _BANNED_TOP_LEVEL)


_BANNED_TOP_LEVEL = (
    ast.Import,
    ast.ImportFrom,
    ast.Assign,
    ast.AnnAssign,
    ast.AugAssign,
    ast.ClassDef,
    ast.Delete,
    ast.Global,
    ast.If,
    ast.For,
    ast.While,
    ast.With,
    ast.Try,
    ast.Raise,
    ast.Assert,
    ast.Pass,
    ast.Expr,
)


_HARNESS_TEMPLATE = """from __future__ import annotations

import json
import random
import runpy
import sys


def _run_cases(function, cases):
    for args, expected in cases:
        result = function(*args)
        if result != expected and not (isinstance(expected, bool) and result == expected):
            raise RuntimeError("wrong result")


def _away_from_zero(value):
    sign = -1 if value.startswith("-") else 1
    integer_text, _, decimal_text = value.lstrip("-").partition(".")
    integer = int(integer_text)
    first = int(decimal_text[0]) if decimal_text else 0
    if first >= 5:
        return sign * (integer + 1)
    return sign * integer


def _poly(xs, x):
    return sum(coeff * (x ** index) for index, coeff in enumerate(xs))


def _assert_close(left, right, tolerance):
    if abs(left - right) > tolerance:
        raise RuntimeError("not close")


task_id = sys.argv[2]
seed = int(json.loads(sys.argv[3])["seed"])

try:
    module = runpy.run_path(sys.argv[1])
    function = None
    for key, value in module.items():
        if key == task_id:
            function = value
            break
except BaseException:
    function = None

if function is None:
    sys.exit(7)

try:
    rng = random.Random(seed)
    if task_id == "P000":
        cases = [
            (([1.0, 2.0, 3.0], 0.5), False),
            (([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3), True),
            (([], 0.1), False),
            (([1.0], 0.1), False),
            (([0.0, 0.0999999999], 0.1), True),
            (([0.0, 0.1], 0.1), False),
            (([-1.0, -0.9, 2.0], 0.11), True),
        ]
        for _ in range(30):
            values = [rng.uniform(-100.0, 100.0) for _ in range(rng.randrange(0, 24))]
            threshold = rng.uniform(0.001, 10.0)
            expected = any(
                abs(values[i] - values[j]) < threshold
                for i in range(len(values)) for j in range(i + 1, len(values))
            )
            cases.append(((values, threshold), expected))
        _run_cases(function, cases)
    elif task_id == "P002":
        cases = [(3.5, 0.5), (0.25, 0.25), (123.125, 0.125), (1.0, 0.0)]
        for _ in range(50):
            integer = rng.randrange(0, 1000000)
            decimals = rng.randrange(1, 1000) / 1000.0
            value = integer + decimals
            cases.append((value, value - integer))
        for value, expected in cases:
            result = function(value)
            _assert_close(result, expected, 1e-9)
    elif task_id == "P006":
        cases = [
            ("(()()) ((())) () ((())()())", [2, 3, 1, 3]),
            ("", []),
            ("() ()", [1, 1]),
            ("(())", [2]),
        ]
        for _ in range(35):
            groups = []
            expected = []
            for _ in range(rng.randrange(0, 8)):
                depth = rng.randrange(0, 8)
                text = ""
                open_count = 0
                for _ in range(2 * depth):
                    if open_count == 0 or (open_count < depth and rng.getrandbits(1)):
                        text += "("
                        open_count += 1
                    else:
                        text += ")"
                        open_count -= 1
                groups.append(text)
                expected.append(depth)
            cases.append((" ".join(groups), expected))
        _run_cases(function, cases)
    elif task_id == "P009":
        cases = [([1, 2, 3, 2, 3, 4, 2], [1, 2, 3, 3, 3, 4, 4]), ([], [])]
        for _ in range(40):
            values = [rng.randrange(-100, 101) for _ in range(rng.randrange(0, 30))]
            expected = [max(values[:i + 1]) for i in range(len(values))]
            cases.append((values, expected))
        _run_cases(function, cases)
    elif task_id == "P022":
        class SubclassedInt(int):
            pass
        cases = [
            (["a", 3.14, 5], [5]),
            ([1, 2, 3, "abc", {}, []], [1, 2, 3]),
            ([True, False], []),
            ([SubclassedInt(3), 2.0, None], [SubclassedInt(3)]),
            ([], []),
        ]
        _run_cases(function, cases)
    elif task_id == "P023":
        cases = [("", 0), ("abc", 3), (" ", 1), ("a\\x00b", 3)]
        _run_cases(function, cases)
    elif task_id == "P032":
        cases = [([1, 2], -0.5), ([-6, 11, -6, 1], 1.0)]
        for _ in range(35):
            degree = rng.randrange(0, 6)
            xs = [rng.randrange(-8, 9) for _ in range(degree)]
            xs.append(rng.choice([-1, 1]))
            bracket = 0.0
            left = -1.0
            right = 1.0
            left_value = _poly(xs, left)
            right_value = _poly(xs, right)
            while left_value * right_value > 0:
                left *= 2.0
                right *= 2.0
                left_value = _poly(xs, left)
                right_value = _poly(xs, right)
            for _ in range(90):
                mid = (left + right) / 2.0
                mid_value = _poly(xs, mid)
                if left_value * mid_value <= 0:
                    right = mid
                    right_value = mid_value
                else:
                    left = mid
                    left_value = mid_value
            bracket = (left + right) / 2.0
            cases.append((xs, bracket))
        for xs, expected in cases:
            result = function(xs)
            if not isinstance(result, (int, float)):
                raise RuntimeError("non-numeric result")
            if abs(_poly(xs, float(result))) > 1e-5:
                raise RuntimeError("not a zero")
    elif task_id == "P039":
        expected = [2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437]
        cases = [(index + 1, value) for index, value in enumerate(expected)]
        _run_cases(function, cases)
    elif task_id == "P052":
        cases = [([1, 2, 4, 10], 100, True), ([1, 20, 4, 10], 5, False), ([], 0, True)]
        for _ in range(35):
            values = [rng.randrange(-25, 51) for _ in range(rng.randrange(0, 25))]
            threshold = rng.randrange(-25, 51)
            cases.append((values, threshold, all(value < threshold for value in values)))
        _run_cases(function, cases)
    elif task_id == "P063":
        expected = [0, 0, 1, 1, 2, 4, 7, 13, 24, 44, 81, 149]
        cases = [(index, value) for index, value in enumerate(expected)]
        _run_cases(function, cases)
    elif task_id == "P076":
        cases = [(1, 4, True), (2, 2, True), (8, 2, True), (3, 2, False), (3, 1, False), (5, 3, False), (1, 1, True), (0, 2, False)]
        for _ in range(45):
            base = rng.randrange(-6, 7)
            exponent = rng.randrange(0, 9)
            value = base ** exponent
            cases.append((value, base, base != 0 or value == 1))
        _run_cases(function, cases)
    elif task_id == "P099":
        cases = [("10", 10), ("15.3", 15), ("14.5", 15), ("-14.5", -15), ("0.5", 1), ("-0.5", -1), ("0", 0)]
        for _ in range(45):
            integer = rng.randrange(-1000, 1001)
            decimals = rng.randrange(0, 1000)
            positive = f"{integer}.{decimals:03d}"
            negative = "-" + positive if integer != 0 else "-0." + f"{decimals:03d}"
            cases.append((positive, _away_from_zero(positive)))
            cases.append((negative, _away_from_zero(negative)))
        _run_cases(function, cases)
    elif task_id == "P102":
        cases = [(12, 15, 14), (13, 12, -1), (14, 14, 14), (13, 13, -1)]
        for _ in range(35):
            x = rng.randrange(1, 1000)
            y = rng.randrange(1, 1000)
            expected = max((value for value in range(x, y + 1) if value % 2 == 0), default=-1)
            cases.append((x, y, expected))
        _run_cases(function, cases)
    elif task_id == "P112":
        cases = [("abcde", "ae", ("bcd", False)), ("abcdef", "b", ("acdef", False)), ("abcdedcba", "ab", ("cdedc", True)), ("", "abc", ("", True))]
        for _ in range(40):
            s = "".join(rng.choice("abcde") for _ in range(rng.randrange(0, 20)))
            c = "".join(rng.choice("abcde") for _ in range(rng.randrange(1, 5)))
            result = "".join(character for character in s if character not in c)
            cases.append((s, c, (result, result == result[::-1])))
        _run_cases(function, cases)
    elif task_id == "P123":
        cases = [(1, [1]), (5, [1, 5]), (6, [1, 3]), (7, [1, 7])]
        for _ in range(30):
            n = rng.randrange(1, 1000)
            value = n
            odds = set()
            while True:
                if value % 2:
                    odds.add(value)
                if value == 1:
                    break
                value = value // 2 if value % 2 == 0 else 3 * value + 1
            cases.append((n, sorted(odds)))
        _run_cases(function, cases)
    elif task_id == "P124":
        valid = [(3, 11, 2000), (4, 30, 1900), (2, 29, 2000)]
        invalid = [(15, 1, 2012), (4, 0, 2040), (2, 30, 2000), (2, 29, 1900), (13, 1, 2000), (0, 1, 2000)]
        cases = [(f"{m:02d}-{d:02d}-{y:04d}", True) for m, d, y in valid]
        cases += [(f"{m:02d}-{d:02d}-{y:04d}", False) for m, d, y in invalid]
        for _ in range(35):
            m = rng.randrange(0, 14)
            d = rng.randrange(0, 33)
            y = rng.randrange(1800, 2100)
            if m == 2:
                expected = d in range(1, 30) and not (d == 29 and y % 4 != 0)
            elif m in (1, 3, 5, 7, 8, 10, 12):
                expected = d in range(1, 32)
            elif m in (4, 6, 9, 11):
                expected = d in range(1, 31)
            else:
                expected = False
            cases.append((f"{m:02d}-{d:02d}-{y:04d}", expected))
        _run_cases(function, cases)
    elif task_id == "P126":
        cases = [([5], True), ([1, 2, 3, 4, 5], True), ([1, 3, 2, 4, 5], False), ([1, 2, 2, 3, 3, 4], True), ([1, 2, 2, 2, 3, 4], False), ([], True)]
        for _ in range(45):
            values = []
            count = rng.randrange(0, 12)
            for _ in range(count):
                values.append(rng.choice(values) if values and rng.getrandbits(2) == 0 else rng.randrange(0, 12))
            values.sort()
            counts = {}
            for value in values:
                counts[value] = counts.get(value, 0) + 1
            cases.append((values, len(values) < 2 or (all(values[i] <= values[i + 1] for i in range(len(values) - 1)) and max(counts.values()) < 3)))
        _run_cases(function, cases)
    elif task_id == "P127":
        cases = [((1, 2), (2, 3), "NO"), ((-1, 1), (0, 4), "NO"), ((-3, -1), (-5, 5), "YES"), ((2, 3), (3, 6), "NO"), ((2, 4), (3, 5), "NO")]
        for _ in range(55):
            a_start = rng.randrange(-10, 11)
            a_end = a_start + rng.randrange(0, 8)
            b_start = rng.randrange(-10, 11)
            b_end = b_start + rng.randrange(0, 8)
            length = min(a_end, b_end) - max(a_start, b_start) + 1
            expected = "YES" if length > 1 and any(length % value == 0 for value in range(2, int(length ** 0.5) + 1)) is False and length > 1 else "NO"
            cases.append(((a_start, a_end), (b_start, b_end), expected))
        _run_cases(function, cases)
    elif task_id == "P128":
        cases = [([1, 2, 2, -4], -9), ([0, 1], 0), ([], None)]
        for _ in range(40):
            values = [rng.randrange(-12, 13) for _ in range(rng.randrange(0, 18))]
            if not values:
                expected = None
            else:
                sign = 1
                for value in values:
                    if value < 0:
                        sign *= -1
                    elif value == 0:
                        sign = 0
                expected = sign * sum(abs(value) for value in values)
            cases.append((values, expected))
        _run_cases(function, cases)
    elif task_id == "P135":
        cases = [([1, 2, 4, 3, 5], 3), ([1, 2, 3], -1), ([2, 1], 1)]
        for _ in range(45):
            values = []
            for _ in range(rng.randrange(0, 18)):
                value = rng.randrange(0, 30)
                while value in values:
                    value = rng.randrange(0, 30)
                values.append(value)
            expected = max((i for i in range(1, len(values)) if values[i] <= values[i - 1]), default=-1)
            cases.append((values, expected))
        _run_cases(function, cases)
    else:
        raise RuntimeError("unknown task")
except BaseException:
    sys.exit(8)


def _run_cases(function, cases):
    for args, expected in cases:
        result = function(*args)
        if result != expected and not (isinstance(expected, bool) and result == expected):
            raise RuntimeError("wrong result")


def _away_from_zero(value):
    sign = -1 if value.startswith("-") else 1
    integer_text, _, decimal_text = value.lstrip("-").partition(".")
    integer = int(integer_text)
    first = int(decimal_text[0]) if decimal_text else 0
    if first >= 5:
        return sign * (integer + 1)
    return sign * integer


def _poly(xs, x):
    return sum(coeff * (x ** index) for index, coeff in enumerate(xs))


def _assert_close(left, right, tolerance):
    if abs(left - right) > tolerance:
        raise RuntimeError("not close")
"""
