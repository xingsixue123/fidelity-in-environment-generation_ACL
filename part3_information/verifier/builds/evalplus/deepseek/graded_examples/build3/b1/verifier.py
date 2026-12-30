"""Hidden grader for the function-level tasks in this batch.

The public entry point is ``verify(task_id, code)``.  Submitted code is never
executed in this process: a fresh Python interpreter imports it and runs the
task's cases.  The child writes its verdict to a private file, so output from
the submission cannot interfere with grading.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import math
import os
import random
import re
import signal
import subprocess
import sys
import tempfile


TASK_NAMES = {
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

OVERALL_TIMEOUT = 8.0


def verify(task_id: str, code: str) -> str:
    """Return ``"PASS"`` iff *code* correctly implements *task_id*."""

    try:
        if not isinstance(task_id, str) or task_id not in TASK_NAMES:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"

        with tempfile.TemporaryDirectory(prefix="grader_") as workdir:
            solution_path = os.path.join(workdir, "submission.py")
            result_path = os.path.join(workdir, "verdict.json")
            with open(solution_path, "w", encoding="utf-8") as handle:
                handle.write(code)

            command = [
                sys.executable,
                "-I",
                "-B",
                os.path.abspath(__file__),
                "--worker",
                task_id,
                solution_path,
                result_path,
            ]
            process = subprocess.Popen(
                command,
                cwd=workdir,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            timed_out = False
            try:
                process.wait(timeout=OVERALL_TIMEOUT)
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError, OSError):
                    try:
                        process.kill()
                    except OSError:
                        pass
                try:
                    process.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    pass

            if timed_out:
                return "FAIL"

            try:
                with open(result_path, "r", encoding="utf-8") as handle:
                    payload = json.load(handle)
                return "PASS" if payload.get("status") == "PASS" else "FAIL"
            except BaseException:
                return "FAIL"
    except BaseException:
        return "FAIL"


def _worker_entry(task_id: str, solution_path: str, result_path: str) -> None:
    # The submission should not be able to discover the verdict-file path from argv.
    sys.argv = ["submission.py"]
    try:
        reason = _grade_submission(task_id, solution_path)
    except BaseException as exc:  # a bad submission must not crash the worker
        reason = f"worker error: {type(exc).__name__}"

    payload = {"status": "PASS" if reason is None else "FAIL"}
    if reason is not None:
        payload["reason"] = str(reason)[:500]
    try:
        with open(result_path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle)
    except BaseException:
        pass


def _grade_submission(task_id: str, solution_path: str):
    function_name = TASK_NAMES[task_id]
    cases = _cases(task_id)
    equal_result = _equal_result
    zero_result_ok = _zero_result_ok
    spec = importlib.util.spec_from_file_location("_graded_submission", solution_path)
    if spec is None or spec.loader is None:
        return "could not create module"
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    function = getattr(module, function_name, None)
    if not callable(function):
        return f"missing callable {function_name}"

    for index, (args, expected) in enumerate(cases):
        call_args = copy.deepcopy(args)
        try:
            actual = function(*call_args)
        except BaseException as exc:
            return f"case {index}: {type(exc).__name__}"

        if task_id == "P032":
            if not zero_result_ok(args[0], actual):
                return f"case {index}: not a zero"
        elif not equal_result(actual, expected):
            return f"case {index}: wrong result"
    return None


def _equal_result(actual, expected) -> bool:
    try:
        if expected is None:
            return actual is None
        if isinstance(expected, bool):
            return bool(actual == expected)
        if isinstance(expected, float):
            if isinstance(actual, bool) or not isinstance(actual, (int, float)):
                return False
            if actual == expected:
                return True
            if not (math.isfinite(float(actual)) and math.isfinite(expected)):
                return False
            return abs(float(actual) - expected) <= abs(expected) * 1e-9

        comparison = actual == expected
        if isinstance(comparison, bool):
            return comparison
        if hasattr(comparison, "all"):
            return bool(comparison.all())
        return bool(comparison)
    except BaseException:
        return False


def _poly_value(coefficients, x: float) -> float:
    value = 0.0
    for coefficient in reversed(coefficients):
        value = value * x + float(coefficient)
    return value


def _poly_absolute_value(coefficients, x: float) -> float:
    value = 0.0
    for coefficient in reversed(coefficients):
        value = value * abs(x) + abs(float(coefficient))
    return value


def _zero_result_ok(coefficients, actual) -> bool:
    if isinstance(actual, bool) or not isinstance(actual, (int, float)):
        return False
    try:
        x = float(actual)
        if not math.isfinite(x):
            return False
        value = _poly_value(coefficients, x)
        scale = _poly_absolute_value(coefficients, x)
        if not math.isfinite(value) or not math.isfinite(scale):
            return False
        coefficient_scale = max(abs(float(coefficient)) for coefficient in coefficients)
        return abs(value) <= scale * 1e-8 + coefficient_scale * 1e-12
    except BaseException:
        return False


def _max_paren_depth(group: str) -> int:
    depth = 0
    maximum = 0
    for character in group:
        if character == "(":
            depth += 1
            maximum = max(maximum, depth)
        elif character == ")":
            depth -= 1
    return maximum


def _parse_nested_parens_reference(text: str):
    return [_max_paren_depth(group) for group in text.split()]


def _rolling_max_reference(numbers):
    result = []
    current = None
    for number in numbers:
        if current is None or number > current:
            current = number
        result.append(current)
    return result


def _prod_signs_reference(arr):
    if not arr:
        return None
    sign = 1
    magnitude = 0
    for number in arr:
        if number == 0:
            sign = 0
        elif number < 0:
            sign = -sign
        magnitude += abs(number)
    return sign * magnitude


def _is_prime(number: int) -> bool:
    if number < 2:
        return False
    if number % 2 == 0:
        return number == 2
    divisor = 3
    while divisor * divisor <= number:
        if number % divisor == 0:
            return False
        divisor += 2
    return True


def _intersection_reference(interval1, interval2):
    start = max(interval1[0], interval2[0])
    end = min(interval1[1], interval2[1])
    if start > end:
        return "NO"
    return "YES" if _is_prime(end - start) else "NO"


def _valid_date_reference(date) -> bool:
    if not isinstance(date, str):
        return False
    if re.fullmatch(r"[0-9]{2}-[0-9]{2}-[0-9]{4}", date) is None:
        return False
    month = int(date[0:2])
    day = int(date[3:5])
    if month < 1 or month > 12 or day < 1:
        return False
    if month in (1, 3, 5, 7, 8, 10, 12):
        return day <= 31
    if month in (4, 6, 9, 11):
        return day <= 30
    return day <= 29


def _is_sorted_reference(values) -> bool:
    if any(values[index] > values[index + 1] for index in range(len(values) - 1)):
        return False
    counts = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
        if counts[value] > 2:
            return False
    return True


def _can_arrange_reference(values):
    for index in range(len(values) - 1, 0, -1):
        if values[index] < values[index - 1]:
            return index
    return -1


def _collatz_odds_reference(number: int):
    odds = []
    while True:
        if number % 2:
            odds.append(number)
        if number == 1:
            break
        if number % 2 == 0:
            number //= 2
        else:
            number = 3 * number + 1
    return sorted(set(odds))


def _closest_integer_reference(value: str) -> int:
    number = float(value)
    if number >= 0:
        return math.floor(number + 0.5)
    return math.ceil(number - 0.5)


def _is_simple_power_reference(x, n) -> bool:
    if x == 1:
        return True
    if n == 1:
        return False
    if n == 0:
        return x == 0
    if n == -1:
        return x == -1
    power = 1
    while abs(power) < abs(x):
        power *= n
    return power == x


def _fibfib_reference(n: int) -> int:
    if n == 0 or n == 1:
        return 0
    if n == 2:
        return 1
    a, b, c = 0, 0, 1
    for _ in range(3, n + 1):
        a, b, c = b, c, a + b + c
    return c


PRIME_FIBONACCI = [
    2,
    3,
    5,
    13,
    89,
    233,
    1597,
    28657,
    514229,
    433494437,
    2971215073,
    99194853094755497,
]


def _balanced_group(rng: random.Random, max_depth: int) -> str:
    length = rng.randint(1, max_depth * 3)
    characters = []
    balance = 0
    for _ in range(length):
        if balance == 0:
            characters.append("(")
            balance = 1
        elif balance >= max_depth:
            characters.append(")")
            balance -= 1
        elif rng.random() < 0.55:
            characters.append("(")
            balance += 1
        else:
            characters.append(")")
            balance -= 1
    characters.extend(")" for _ in range(balance))
    return "".join(characters)


def _random_coeffs_with_outward_sign(rng: random.Random, degree: int):
    """Build an odd-degree polynomial with a known real root and last coeff 1."""

    root = rng.randint(-8, 8)
    coefficients = [-root, 1]
    if degree >= 3:
        a = rng.randint(-3, 3)
        b = (a * a) // 4 + 1 + rng.randint(0, 4)
        quadratic = [b, a, 1]
        product = [0] * (len(coefficients) + len(quadratic) - 1)
        for i, left in enumerate(coefficients):
            for j, right in enumerate(quadratic):
                product[i + j] += left * right
        coefficients = product
    if degree >= 5:
        a = rng.randint(-2, 2)
        b = (a * a) // 4 + 1 + rng.randint(0, 3)
        quadratic = [b, a, 1]
        product = [0] * (len(coefficients) + len(quadratic) - 1)
        for i, left in enumerate(coefficients):
            for j, right in enumerate(quadratic):
                product[i + j] += left * right
        coefficients = product
    return coefficients


def _cases(task_id: str):
    if task_id == "P000":
        cases = [
            (([], 0.5), False),
            (([1.0], 0.5), False),
            (([1.0, 2.0, 3.0], 0.5), False),
            (([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3), True),
            (([1.0, 2.0, 3.0, 4.0, 5.0], 1.0), False),
            (([1.0, 2.0, 5.9, 4.0, 5.0], 0.95), True),
            (([1.0, 1.0], 0.0), False),
            (([1.0, 1.0], 1.0), True),
            (([-1.0, -2.0], 0.9), False),
            (([0.0, 1e-10], 1e-9), True),
        ]
        rng = random.Random(1000)
        for _ in range(40):
            numbers = [rng.uniform(-10.0, 10.0) for _ in range(rng.randrange(0, 9))]
            threshold = rng.choice([0.0, rng.uniform(-1.0, 5.0)])
            expected = any(
                abs(numbers[i] - numbers[j]) < threshold
                for i in range(len(numbers))
                for j in range(i + 1, len(numbers))
            )
            cases.append(((numbers, threshold), expected))
        return cases

    if task_id == "P002":
        cases = []
        for number in (1e-323, 3.5, 3.0, 0.5, 1.0, 123.456, 0.9999999999999999):
            cases.append(((number,), number - int(number)))
        rng = random.Random(1002)
        for _ in range(30):
            number = rng.choice(
                [rng.random(), rng.random() * 1_000_000.0, rng.random() * 1e-6]
            )
            cases.append(((number,), number - int(number)))
        return cases

    if task_id == "P006":
        cases = [
            (("",), []),
            (("   ",), []),
            (("()",), [1]),
            (("() ()",), [1, 1]),
            (("(()()) ((())) () ((())()())",), [2, 3, 1, 3]),
            (("  ((()))   ()  ",), [3, 1]),
            (("((((()))))",), [5]),
        ]
        rng = random.Random(1006)
        for _ in range(40):
            groups = [
                _balanced_group(rng, rng.randint(1, 6))
                for _ in range(rng.randrange(0, 7))
            ]
            text = " ".join(groups)
            cases.append(((text,), _parse_nested_parens_reference(text)))
        return cases

    if task_id == "P009":
        cases = [
            (([],), []),
            (([1],), [1]),
            (([1, 2, 3, 2, 3, 4, 2],), [1, 2, 3, 3, 3, 4, 4]),
            (([-1, -2, -3, -4, -5, -4, -3, -2, -1],), [-1] * 9),
            (([5, 5, 5],), [5, 5, 5]),
            (([0, -1, 0],), [0, 0, 0]),
        ]
        rng = random.Random(1009)
        for _ in range(40):
            numbers = [rng.randint(-25, 25) for _ in range(rng.randrange(0, 12))]
            cases.append(((numbers,), _rolling_max_reference(numbers)))
        return cases

    if task_id == "P022":
        cases = [
            (([],), []),
            ((["a", 3.14, 5],), [5]),
            (([1, 2, 3, "abc", {}, []],), [1, 2, 3]),
            (([True, False, None, 0, -10, "test", [], {}, 3.14],), [0, -10]),
            (([True, 1, 2.0, -3, "4"],), [1, -3]),
        ]
        rng = random.Random(1022)
        pool = [True, False, None, 0, 1, -7, 42, 3.14, -0.5, "x", "", [], [1], {}]
        for _ in range(40):
            values = [copy.deepcopy(rng.choice(pool)) for _ in range(rng.randrange(0, 12))]
            expected = [value for value in values if type(value) is int]
            cases.append(((values,), expected))
        return cases

    if task_id == "P023":
        cases = [
            (("",), 0),
            (("abc",), 3),
            (("hello world",), 11),
            (("é🙂",), 2),
            (("a\nb",), 3),
        ]
        rng = random.Random(1023)
        alphabet = "abcXYZ 0123_é🙂"
        for _ in range(40):
            text = "".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 30)))
            cases.append(((text,), len(text)))
        return cases

    if task_id == "P032":
        cases = [
            (([1, 2],), None),
            (([-6, 11, -6, 1],), None),
            (([-2, 1, -2, 1],), None),
            (([1, -1],), None),
            (([2, -3],), None),
            (([0, 0, 0, 1],), None),
            (([8, -4, 2, -1],), None),
            (([9450000, 9, -7, 3, 2, 6, 1, -4, -10, 6, 17, -1],), None),
            (([9450000, 9, -7, 3, 2, 8, 2, -4, -10, 6, 5, -1],), None),
        ]
        rng = random.Random(1032)
        for _ in range(30):
            degree = rng.choice([1, 3, 5])
            cases.append(((_random_coeffs_with_outward_sign(rng, degree),), None))
        return cases

    if task_id == "P039":
        return [((n,), PRIME_FIBONACCI[n - 1]) for n in range(1, 13)]

    if task_id == "P052":
        cases = [
            (([], 5), True),
            (([1, 2, 4, 10], 100), True),
            (([1, 20, 4, 10], 5), False),
            (([1, 4], 5), True),
            (([5], 5), False),
            (([5], 6), True),
            (([-5, -2], -1), True),
            (([-5], -5), False),
        ]
        rng = random.Random(1052)
        for _ in range(40):
            values = [rng.randint(-20, 20) for _ in range(rng.randrange(0, 11))]
            threshold = rng.randint(-20, 20)
            cases.append(((values, threshold), all(value < threshold for value in values)))
        return cases

    if task_id == "P063":
        cases = [((n,), _fibfib_reference(n)) for n in (0, 1, 2, 3, 4, 5, 8, 10, 20, 57, 100)]
        return cases

    if task_id == "P076":
        cases = [
            ((1, 4), True),
            ((2, 2), True),
            ((8, 2), True),
            ((3, 2), False),
            ((3, 1), False),
            ((5, 3), False),
            ((-2, -2), True),
            ((82, 1), False),
            ((-8, -2), True),
            ((4, -2), True),
            ((-4, -2), False),
            ((8, -2), False),
            ((-8, 2), False),
            ((9, 3), True),
            ((27, 3), True),
            ((28, 3), False),
            ((1, 1), True),
            ((-1, -1), True),
            ((1, -1), True),
            ((1, 0), True),
            ((0, 0), True),
            ((0, 5), False),
        ]
        rng = random.Random(1076)
        for _ in range(40):
            base = rng.choice([-5, -4, -3, -2, 2, 3, 4, 5])
            exponent = rng.randint(0, 10)
            if rng.random() < 0.7:
                value = base ** exponent
            else:
                value = rng.randint(-100, 100)
            cases.append(((value, base), _is_simple_power_reference(value, base)))
        return cases

    if task_id == "P099":
        values = [
            "10",
            "15.3",
            "14.5",
            "-14.5",
            "-6.5",
            "0",
            "-0",
            "0.49",
            "0.5",
            "-0.5",
            "1.4999999999999999",
            "-578000000007654321.12345",
            "1e3",
            "2.5e1",
            "  7.2  ",
        ]
        cases = [((value,), _closest_integer_reference(value)) for value in values]
        rng = random.Random(1099)
        for _ in range(40):
            sign = "-" if rng.random() < 0.5 else ""
            integer = rng.randrange(0, 1_000_000)
            if rng.random() < 0.25:
                value = f"{sign}{integer}e{rng.randint(-10, 10)}"
            else:
                fraction = "".join(str(rng.randrange(10)) for _ in range(rng.randint(1, 12)))
                value = f"{sign}{integer}.{fraction}"
            cases.append(((value,), _closest_integer_reference(value)))
        return cases

    if task_id == "P102":
        cases = [
            ((12, 15), 14),
            ((13, 12), -1),
            ((12, 12), 12),
            ((13, 13), -1),
            ((13, 14), 14),
            ((14, 15), 14),
            ((15, 15), -1),
            ((1, 1), -1),
            ((1, 2), 2),
            ((1, 3), 2),
            ((2, 2), 2),
            ((100, 100), 100),
            ((101, 101), -1),
            ((7, 8), 8),
            ((8, 7), -1),
        ]
        rng = random.Random(1102)
        for _ in range(40):
            x = rng.randint(1, 5000)
            y = rng.randint(1, 5000)
            expected = -1
            if x <= y:
                candidate = y if y % 2 == 0 else y - 1
                if candidate >= x:
                    expected = candidate
            cases.append(((x, y), expected))
        return cases

    if task_id == "P112":
        cases = [
            (("abcde", "ae"), ("bcd", False)),
            (("abcdef", "b"), ("acdef", False)),
            (("abcdedcba", "ab"), ("cdedc", True)),
            (("", ""), ("", True)),
            (("abc", ""), ("abc", False)),
            (("a", "a"), ("", True)),
            (("abba", "a"), ("bb", True)),
            (("abba", "ab"), ("", True)),
            (("racecar", ""), ("racecar", True)),
            (("hello", "l"), ("heo", False)),
            (("aabbcc", "abc"), ("", True)),
        ]
        rng = random.Random(1112)
        alphabet = "abcde"
        for _ in range(40):
            s = "".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 23)))
            c = "".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 5)))
            result = "".join(character for character in s if character not in c)
            cases.append(((s, c), (result, result == result[::-1])))
        return cases

    if task_id == "P123":
        cases = [((n,), _collatz_odds_reference(n)) for n in range(1, 41)]
        for number in (9999999999999999999999999999999999, 2 ** 100):
            cases.append(((number,), _collatz_odds_reference(number)))
        return cases

    if task_id == "P124":
        cases = [
            (("03-11-2000",), True),
            (("15-01-2012",), False),
            (("04-0-2040",), False),
            (("06-04-2020",), True),
            (("06/04/2020",), False),
            (("",), False),
            (("01-01-0000",), True),
            (("12-31-9999",), True),
            (("02-29-2021",), True),
            (("02-30-2021",), False),
            (("04-31-2020",), False),
            (("11-30-2020",), True),
            (("11-31-2020",), False),
            (("00-01-2000",), False),
            (("13-01-2000",), False),
            (("01-00-2000",), False),
            (("1-01-2020",), False),
            (("01-1-2020",), False),
            (("01-01-20",), False),
            (("01-01-20200",), False),
            (("01-01-2020-1",), False),
            (("01--01-2020",), False),
            (("01-01-202a",), False),
            ((" 01-01-2020",), False),
            (("01-01-2020 ",), False),
            (("04-02-2-20",), False),
        ]
        rng = random.Random(1124)
        for _ in range(80):
            month = rng.randint(0, 13)
            day = rng.randint(0, 32)
            year = rng.randint(0, 9999)
            date = f"{month:02d}-{day:02d}-{year:04d}"
            cases.append(((date,), _valid_date_reference(date)))
        return cases

    if task_id == "P126":
        cases = [
            (([],), True),
            (([5],), True),
            (([1, 2, 3, 4, 5],), True),
            (([1, 3, 2, 4, 5],), False),
            (([1, 2, 2, 3, 3, 4],), True),
            (([1, 2, 2, 2, 3, 4],), False),
            (([1, 1],), True),
            (([1, 1, 1],), False),
            (([2, 2, 1],), False),
            (([0, 0, 1, 1, 2, 2],), True),
        ]
        rng = random.Random(1126)
        for _ in range(40):
            values = sorted(rng.randint(0, 10) for _ in range(rng.randrange(0, 11)))
            if rng.random() < 0.4 and len(values) >= 2:
                left = rng.randrange(len(values) - 1)
                right = rng.randrange(left + 1, len(values))
                values[left], values[right] = values[right], values[left]
            cases.append(((values,), _is_sorted_reference(values)))
        return cases

    if task_id == "P127":
        cases = [
            (((1, 2), (2, 3)), "NO"),
            (((-1, 1), (0, 4)), "NO"),
            (((-3, -1), (-5, 5)), "YES"),
            (((10, 20), (15, 25)), "YES"),
            (([-1000000001, 20], [-1000000001, 20]), "YES"),
            (((1, 1), (1, 1)), "NO"),
            (((0, 2), (1, 3)), "NO"),
            (((0, 4), (1, 3)), "YES"),
            (((0, 5), (1, 4)), "YES"),
            (((-10, -5), (-7, -1)), "YES"),
            (((0, 100), (0, 99)), "NO"),
        ]
        rng = random.Random(1127)
        for _ in range(40):
            a = rng.randint(-200, 200)
            b = rng.randint(a, 200)
            c = rng.randint(-200, 200)
            d = rng.randint(c, 200)
            interval1 = [a, b] if rng.random() < 0.5 else (a, b)
            interval2 = [c, d] if rng.random() < 0.5 else (c, d)
            cases.append(((interval1, interval2), _intersection_reference(interval1, interval2)))
        return cases

    if task_id == "P128":
        cases = [
            (([],), None),
            (([1, 2, 2, -4],), -9),
            (([0, 1],), 0),
            (([0],), 0),
            (([1],), 1),
            (([-1],), -1),
            (([1, -2, 3],), -6),
            (([2, -3, -4],), 9),
            (([0, 0],), 0),
        ]
        rng = random.Random(1128)
        for _ in range(40):
            values = [rng.randint(-20, 20) for _ in range(rng.randrange(0, 12))]
            cases.append(((values,), _prod_signs_reference(values)))
        return cases

    if task_id == "P135":
        cases = [
            (([1, 2, 4, 3, 5],), 3),
            (([1, 2, 3],), -1),
            (([6, 0, 1, 2, 3],), 1),
            (([],), -1),
            (([1],), -1),
            (([2, 1],), 1),
            (([2, 1, 3, 0],), 3),
            (([3, 2, 1],), 2),
            (([1, 3, 2, 4, 0, 5],), 4),
            (([-1, -2, 0],), 1),
            (([0, -1],), 1),
            (([1, 2, 3, 4],), -1),
        ]
        rng = random.Random(1135)
        for _ in range(40):
            values = rng.sample(range(-30, 31), rng.randrange(0, 11))
            cases.append(((values,), _can_arrange_reference(values)))
        return cases

    raise ValueError("unknown task")


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "--worker":
        _worker_entry(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        raise SystemExit(2)
