"""Subprocess-based verifier for the function-level tasks in this directory."""

from __future__ import annotations

import ast
import base64
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json
import math
import os
import pickle
import random
import signal
import subprocess
import sys
import tempfile


TASK_FUNCTIONS = {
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

MAX_SOURCE_CHARS = 200_000
MAX_AST_NODES = 20_000
TIMEOUT_SECONDS = 8


# This program, rather than submitted code, is the only code executed by the
# grader process. Input pickles are produced here from trusted, fixed test data
# and are decoded before the submission is executed.
RUNNER = r'''
import base64
import contextlib
import copy
import io
import json
import os
import pickle
import sys


def encode(value):
    kind = type(value)
    if value is None:
        return {"t": "none"}
    if kind is bool:
        return {"t": "bool", "v": value}
    if kind is int:
        if value.bit_length() > 100000:
            return {"t": "oversize"}
        return {"t": "int", "v": str(value)}
    if kind is float:
        return {"t": "float", "v": value.hex()}
    if kind is str:
        if len(value) > 100000:
            return {"t": "oversize"}
        return {"t": "str", "v": value}
    if kind is list or kind is tuple:
        if len(value) > 20000:
            return {"t": "oversize"}
        return {
            "t": "list" if kind is list else "tuple",
            "v": [encode(item) for item in value],
        }
    return {"t": "other", "v": kind.__module__ + "." + kind.__qualname__}


def emit(message):
    sys.stdout.write(json.dumps(message, separators=(",", ":")))
    sys.stdout.write("\n")
    sys.stdout.flush()


try:
    request = json.load(sys.stdin)
    all_arguments = pickle.loads(base64.b64decode(request["arguments"]))
    namespace = {"__name__": "__submission__"}
    with open(os.devnull, "w") as null_output:
        with contextlib.redirect_stdout(null_output), contextlib.redirect_stderr(null_output):
            exec(compile(request["source"], "<submission>", "exec"), namespace)
            function = namespace.get(request["name"])
            if not callable(function):
                raise TypeError("required function is missing or not callable")
            results = []
            for arguments in all_arguments:
                try:
                    answer = function(*copy.deepcopy(arguments))
                    results.append({"ok": True, "value": encode(answer)})
                except BaseException as error:
                    results.append({"ok": False, "error": type(error).__name__})
                    break
    emit({"results": results})
except BaseException as error:
    emit({"fatal": type(error).__name__})
'''


def _is_prime(number: int) -> bool:
    if number < 2:
        return False
    small_primes = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for prime in small_primes:
        if number % prime == 0:
            return number == prime
    odd_part = number - 1
    shifts = 0
    while odd_part % 2 == 0:
        shifts += 1
        odd_part //= 2
    if number < 2**64:
        bases = (2, 325, 9375, 28178, 450775, 9780504, 1795265022)
    else:
        bases = small_primes + (41, 43, 47, 53, 59, 61, 67, 71)
    for base in bases:
        if base % number == 0:
            continue
        value = pow(base, odd_part, number)
        if value in (1, number - 1):
            continue
        for _ in range(shifts - 1):
            value = value * value % number
            if value == number - 1:
                break
        else:
            return False
    return True


def _prime_fib_values(count: int) -> list[int]:
    values = []
    previous, current = 0, 1
    while len(values) < count:
        previous, current = current, previous + current
        if _is_prime(previous):
            values.append(previous)
    return values


def _polynomial_product(*factors: list[int]) -> list[int]:
    result = [1]
    for factor in factors:
        product = [0] * (len(result) + len(factor) - 1)
        for left_index, left in enumerate(result):
            for right_index, right in enumerate(factor):
                product[left_index + right_index] += left * right
        result = product
    return result


def _build_cases(task_id: str):
    cases = []

    def add(arguments, expected):
        cases.append((tuple(arguments), expected))

    if task_id == "P000":
        def oracle(numbers, threshold):
            return any(
                abs(numbers[left] - numbers[right]) < threshold
                for left in range(len(numbers))
                for right in range(left + 1, len(numbers))
            )

        fixed = [
            ([1.0, 2.0, 3.0], 0.5),
            ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
            ([], 1.0), ([1.0], 100.0), ([2.0, 2.0], 0.1),
            ([1.0, 3.0], 2.0), ([1.0, 3.0], 2.0001),
            ([1.0, 3.0], 0.0), ([1.0, 1.0], -1.0),
            ([-5.0, -4.5, 10.0], 0.75),
            ([8.0, -8.0, 7.5], 0.25),
            ([0.0, 0.1, 0.30000000000000004], 0.2),
            ([10**12, 10**12 + 1, -10**12], 1.5),
        ]
        for numbers, threshold in fixed:
            add(([ *numbers ], threshold), oracle(numbers, threshold))
        rng = random.Random(1000)
        for _ in range(70):
            numbers = [rng.randint(-1000, 1000) / 8 for _ in range(rng.randrange(35))]
            threshold = rng.randint(-10, 100) / 10
            add((numbers, threshold), oracle(numbers, threshold))

    elif task_id == "P002":
        numbers = [
            3.5, 1.0, 0.125, 0.999999, 1.0000000000000002,
            123456.789, 2.0 + 2**-52, 1e20, 1e100,
            sys.float_info.max, sys.float_info.min, 5e-324,
        ]
        for number in numbers:
            add((number,), number % 1.0)

    elif task_id == "P006":
        def oracle(text):
            depths = []
            for group in text.split():
                depth = maximum = 0
                for character in group:
                    depth += 1 if character == "(" else -1
                    maximum = max(maximum, depth)
                depths.append(maximum)
            return depths

        fixed = [
            "", "   ", "()", "() ()", "(()()) ((())) () ((())()())",
            "  (())   ()  ", "(((()))) (()(())) (())()",
            "(" * 200 + ")" * 200,
        ]
        rng = random.Random(1006)
        for _ in range(50):
            groups = []
            for _ in range(rng.randrange(1, 8)):
                depth = 0
                group = []
                for _ in range(rng.randrange(1, 30)):
                    if depth == 0 or (depth < 8 and rng.random() < 0.55):
                        group.append("(")
                        depth += 1
                    else:
                        group.append(")")
                        depth -= 1
                group.extend(")" * depth)
                groups.append("".join(group))
            fixed.append((" " * rng.randrange(1, 4)).join(groups))
        for text in fixed:
            add((text,), oracle(text))

    elif task_id == "P009":
        def oracle(numbers):
            result = []
            maximum = None
            for number in numbers:
                maximum = number if maximum is None else max(maximum, number)
                result.append(maximum)
            return result

        fixed = [[], [5], [1, 2, 3, 2, 3, 4, 2], [0, -1, -2],
                 [-3, -3, -4, -1], [10**100, -10**100, 10**100]]
        rng = random.Random(1009)
        fixed.extend(
            [rng.randint(-10**8, 10**8) for _ in range(rng.randrange(100))]
            for _ in range(60)
        )
        for numbers in fixed:
            add((numbers,), oracle(numbers))

    elif task_id == "P022":
        import http

        values = [
            "a", 3.14, 5, 1, 2, 3, "abc", {}, [], True, False, None,
            0, -7, 10**100, 2.0, (4,), {5}, b"6", 7 + 0j,
            [8], {"integer": 9}, object(), http.HTTPStatus.OK,
        ]
        add((values,), [value for value in values if type(value) is int])
        add(([],), [])
        add(([False, 0, True, 1, 2.0, -3],), [0, 1, -3])

    elif task_id == "P023":
        for string in ["", "abc", "a b\n", "\x00", "é", "e\u0301", "😀", "😀😀", "汉语", "a" * 5000]:
            add((string,), len(string))

    elif task_id == "P032":
        polynomials = [
            [1, 2], [-6, 11, -6, 1], [0, 7], [5, -2], [-10, 2],
            [-2, 1, -2, 1],
            _polynomial_product([1, 1], [4, -4, 1]),
            _polynomial_product([-1, 2], [1, 0, 1], [4, 0, 1]),
            _polynomial_product([2, -3], [3, 0, 2]),
            _polynomial_product([-3, 10], [-2, 1], [1, 1], [5, 0, 2]),
            [10**12 + 1, 2],
        ]
        for coefficients in polynomials:
            add((coefficients,), None)

    elif task_id == "P039":
        for index, value in enumerate(_prime_fib_values(11), 1):
            add((index,), value)

    elif task_id == "P052":
        fixed = [([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5),
                 ([], 0), ([1], 1), ([1], 2), ([-5, -2], -2),
                 ([0.5, 1.5], 2), ([10**100], 10**100)]
        rng = random.Random(1052)
        fixed.extend(
            ([rng.randint(-1000, 1000) for _ in range(rng.randrange(40))], rng.randint(-1000, 1000))
            for _ in range(60)
        )
        for numbers, threshold in fixed:
            add((numbers, threshold), all(number < threshold for number in numbers))

    elif task_id == "P063":
        def oracle(number):
            if number < 2:
                return 0
            if number == 2:
                return 1
            first, second, third = 0, 0, 1
            for _ in range(3, number + 1):
                first, second, third = second, third, first + second + third
            return third

        indices = list(range(31)) + [40, 75, 100, 257, 1000, 5000, 10000]
        for index in indices:
            add((index,), oracle(index))

    elif task_id == "P076":
        def oracle(value, base):
            if value == 1:
                return True
            if base == 1:
                return False
            power = 1
            while power < value:
                power *= base
            return power == value

        fixed = [(1, 4), (1, 1), (2, 2), (8, 2), (3, 2), (3, 1),
                 (5, 3), (4, 8), (8, 4), (16, 2), (17, 2),
                 (2**1000, 2), (2**1000 + 1, 2),
                 ((10**30 + 1)**4, 10**30 + 1),
                 (10**100, 10**100), (10**100, 10**101)]
        fixed.extend((value, base) for value in range(1, 101) for base in range(1, 16))
        for value, base in fixed:
            add((value, base), oracle(value, base))

    elif task_id == "P099":
        values = [
            "10", "15.3", "14.5", "-14.5", "0", "-0", "0.49",
            "0.5", "-0.5", "1.49", "1.5", "2.5", "-2.5", "+14.5",
            " 15.3 ", "1e3", "1.25e1", "-1.25e1", "4.9e-1",
            "1e-100", "9007199254740991", "123456789.5", ".5", "-.5",
        ]
        for value in values:
            expected = int(Decimal(value).to_integral_value(rounding=ROUND_HALF_UP))
            add((value,), expected)

    elif task_id == "P102":
        def oracle(left, right):
            if left > right:
                return -1
            candidate = right if right % 2 == 0 else right - 1
            return candidate if candidate >= left else -1

        fixed = [(12, 15), (13, 12), (1, 1), (1, 2), (2, 2),
                 (3, 3), (3, 4), (4, 3), (99, 101),
                 (10**12 - 3, 10**12 + 3)]
        fixed.extend((rng, rng + delta) for rng in range(1, 40)
                     for delta in (-2, 0, 1, 5) if rng + delta >= 1)
        for left, right in fixed:
            add((left, right), oracle(left, right))

    elif task_id == "P112":
        def oracle(string, characters):
            remaining = "".join(character for character in string if character not in characters)
            return remaining, remaining == remaining[::-1]

        fixed = [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
                 ("", ""), ("", "a"), ("abc", ""), ("abc", "abc"),
                 ("aa", "a"), ("😀a😀", "a"), ("e\u0301e", "e"), ("ababa", "c")]
        rng = random.Random(1112)
        alphabet = "abccc😀é"
        for _ in range(60):
            string = "".join(rng.choice(alphabet) for _ in range(rng.randrange(40)))
            characters = "".join(rng.choice(alphabet) for _ in range(rng.randrange(8)))
            fixed.append((string, characters))
        for string, characters in fixed:
            add((string, characters), oracle(string, characters))

    elif task_id == "P123":
        def oracle(number):
            odds = set()
            while number != 1:
                if number % 2:
                    odds.add(number)
                number = number // 2 if number % 2 == 0 else 3 * number + 1
            odds.add(1)
            return sorted(odds)

        rng = random.Random(1123)
        numbers = [1, 2, 3, 5, 6, 7, 27, 97, 703, 6171, 10000, 2**20]
        numbers.extend(rng.randrange(1, 500) for _ in range(70))
        for number in numbers:
            add((number,), oracle(number))

    elif task_id == "P124":
        def oracle(date):
            if len(date) != 10 or date[2] != "-" or date[5] != "-":
                return False
            month_text, day_text, year_text = date[:2], date[3:5], date[6:]
            if not all(part and all("0" <= char <= "9" for char in part)
                       for part in (month_text, day_text, year_text)):
                return False
            month, day = int(month_text), int(day_text)
            if not 1 <= month <= 12:
                return False
            limits = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
            return 1 <= day <= limits[month - 1]

        fixed = [
            "03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020",
            "06/04/2020", "", "01-01-0000", "02-29-1900", "02-29-2000",
            "02-30-2000", "04-30-2020", "04-31-2020", "06-31-2020",
            "11-31-2020", "12-31-9999", "00-10-2020", "13-01-2020",
            "01-00-2020", "01-32-2020", "1-01-2020", "01-1-2020",
            "01-01-200", "01-01-20000", "01-01-2000\n", " 01-01-2000",
            "01--01-2000", "01-01-abcd", "０１-０１-２０２０",
        ]
        for month in range(0, 14):
            for day in (0, 1, 28, 29, 30, 31, 32):
                fixed.append(f"{month:02d}-{day:02d}-2024")
        for date in fixed:
            add((date,), oracle(date))

    elif task_id == "P126":
        def oracle(numbers):
            counts = {}
            for index, number in enumerate(numbers):
                if index and number < numbers[index - 1]:
                    return False
                counts[number] = counts.get(number, 0) + 1
                if counts[number] > 2:
                    return False
            return True

        fixed = [[], [5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5],
                 [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4], [1, 1],
                 [1, 1, 1], [0, 0, 1, 1, 2], [3, 3, 2], [0, 10**100, 10**100]]
        rng = random.Random(1126)
        for _ in range(70):
            numbers = [rng.randrange(12) for _ in range(rng.randrange(35))]
            if rng.random() < 0.5:
                numbers.sort()
            fixed.append(numbers)
        for numbers in fixed:
            add((numbers,), oracle(numbers))

    elif task_id == "P127":
        def oracle(first, second):
            length = min(first[1], second[1]) - max(first[0], second[0])
            return "YES" if _is_prime(length) else "NO"

        fixed = [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)),
                 ((1, 3), (2, 4)), ((1, 4), (2, 3)), ((0, 2), (5, 9)),
                 ((0, 3), (1, 2)), ((-10, -5), (-8, -6)),
                 ((0, 1_000_000_007), (2, 2_000_000_000))]
        rng = random.Random(1127)
        for _ in range(90):
            first_start = rng.randint(-1000, 1000)
            second_start = rng.randint(-1000, 1000)
            first = (first_start, first_start + rng.randrange(100))
            second = (second_start, second_start + rng.randrange(100))
            fixed.append((first, second))
        for first, second in fixed:
            add((first, second), oracle(first, second))

    elif task_id == "P128":
        def oracle(numbers):
            if not numbers:
                return None
            sign = 1
            magnitude_sum = 0
            for number in numbers:
                if number == 0:
                    sign = 0
                elif number < 0:
                    sign = -sign
                magnitude_sum += abs(number)
            return sign * magnitude_sum

        fixed = [[1, 2, 2, -4], [0, 1], [], [1], [-1], [-1, -2],
                 [-1, -2, -3], [0, -4, 5], [10**100, -10**100]]
        rng = random.Random(1128)
        fixed.extend([rng.randint(-100, 100) for _ in range(rng.randrange(40))] for _ in range(70))
        for numbers in fixed:
            add((numbers,), oracle(numbers))

    elif task_id == "P135":
        def oracle(numbers):
            return max((index for index in range(1, len(numbers))
                        if numbers[index] < numbers[index - 1]), default=-1)

        fixed = [[1, 2, 4, 3, 5], [1, 2, 3], [], [1], [2, 1],
                 [1, 3, 2, 0], [-3, -1, -2, 5], [5, 4, 3, 2, 1]]
        rng = random.Random(1135)
        for _ in range(70):
            numbers = list(range(rng.randrange(1, 50)))
            rng.shuffle(numbers)
            if rng.random() < 0.3:
                numbers.sort()
            fixed.append(numbers)
        for numbers in fixed:
            add((numbers,), oracle(numbers))

    return cases


def _encode(value):
    kind = type(value)
    if value is None:
        return {"t": "none"}
    if kind is bool:
        return {"t": "bool", "v": value}
    if kind is int:
        return {"t": "int", "v": str(value)}
    if kind is float:
        return {"t": "float", "v": value.hex()}
    if kind is str:
        return {"t": "str", "v": value}
    if kind in (list, tuple):
        return {"t": "list" if kind is list else "tuple", "v": [_encode(item) for item in value]}
    return {"t": "other"}


def _ordinary_equal(actual, expected) -> bool:
    if not isinstance(actual, dict) or actual.get("t") != expected.get("t"):
        return False
    kind = expected["t"]
    if kind in ("list", "tuple"):
        actual_values = actual.get("v")
        return (
            isinstance(actual_values, list)
            and len(actual_values) == len(expected["v"])
            and all(_ordinary_equal(left, right) for left, right in zip(actual_values, expected["v"]))
        )
    if kind == "none":
        return True
    return actual.get("v") == expected.get("v")


def _valid_root(actual, coefficients) -> bool:
    if not isinstance(actual, dict) or actual.get("t") not in ("int", "float"):
        return False
    try:
        if actual["t"] == "int":
            point = Decimal(int(actual["v"]))
        else:
            value = float.fromhex(actual["v"])
            if not math.isfinite(value):
                return False
            point = Decimal(value)
        value = Decimal(0)
        scale = Decimal(0)
        magnitude = abs(point)
        for coefficient in reversed(coefficients):
            value = value * point + coefficient
            scale = scale * magnitude + abs(coefficient)
        if scale == 0:
            return value == 0
        return abs(value) <= Decimal("1e-7") * scale
    except (ArithmeticError, InvalidOperation, ValueError, TypeError, OverflowError):
        return False


def _source_is_allowed(task_id: str, code: str) -> bool:
    if not isinstance(code, str) or not code or len(code) > MAX_SOURCE_CHARS or "\x00" in code:
        return False
    try:
        tree = ast.parse(code, filename="<submission>")
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return False
    if sum(1 for _ in ast.walk(tree)) > MAX_AST_NODES:
        return False
    function_name = TASK_FUNCTIONS[task_id]
    if not any(isinstance(node, ast.FunctionDef) and node.name == function_name for node in tree.body):
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(alias.name == "verifier" or alias.name.startswith("verifier.") for alias in node.names):
                return False
        elif isinstance(node, ast.ImportFrom):
            if node.level or (node.module and (node.module == "verifier" or node.module.startswith("verifier."))):
                return False
    return True


def _run_submission(task_id: str, code: str, arguments):
    request = {
        "source": code,
        "name": TASK_FUNCTIONS[task_id],
        "arguments": base64.b64encode(pickle.dumps(arguments, protocol=5)).decode("ascii"),
    }
    with tempfile.TemporaryDirectory(prefix="function_grader_") as directory:
        process = subprocess.Popen(
            [sys.executable, "-I", "-c", RUNNER],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=directory,
            start_new_session=True,
        )
        try:
            stdout, _ = process.communicate(json.dumps(request), timeout=TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                process.kill()
            process.communicate()
            return None
    if process.returncode != 0 or len(stdout) > 20_000_000:
        return None
    try:
        message = json.loads(stdout)
        results = message.get("results")
        return results if isinstance(results, list) else None
    except (json.JSONDecodeError, AttributeError, TypeError):
        return None


def verify(task_id: str, code: str) -> str:
    """Return PASS only when code satisfies all tests for task_id."""
    try:
        if task_id not in TASK_FUNCTIONS or not _source_is_allowed(task_id, code):
            return "FAIL"
        cases = _build_cases(task_id)
        results = _run_submission(task_id, code, [arguments for arguments, _ in cases])
        if results is None or len(results) != len(cases):
            return "FAIL"
        for result, (arguments, expected) in zip(results, cases):
            if not isinstance(result, dict) or result.get("ok") is not True or "value" not in result:
                return "FAIL"
            actual = result["value"]
            if task_id == "P002":
                if not isinstance(actual, dict) or actual.get("t") not in ("int", "float"):
                    return "FAIL"
                try:
                    value = int(actual["v"]) if actual["t"] == "int" else float.fromhex(actual["v"])
                except (ValueError, TypeError, OverflowError):
                    return "FAIL"
                if not math.isfinite(value) or not math.isclose(value, expected, rel_tol=1e-9, abs_tol=1e-12):
                    return "FAIL"
            elif task_id == "P032":
                if not _valid_root(actual, arguments[0]):
                    return "FAIL"
            elif not _ordinary_equal(actual, _encode(expected)):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
