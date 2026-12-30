import itertools
import json
import math
import os
import re
import subprocess
import sys
from decimal import Decimal, ROUND_HALF_UP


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


def _same(actual, expected):
    if expected is None:
        return actual is None
    if isinstance(expected, bool):
        return type(actual) is bool and actual == expected
    if isinstance(expected, int):
        return type(actual) is int and actual == expected
    if isinstance(expected, str):
        return type(actual) is str and actual == expected
    if isinstance(expected, list):
        return (
            type(actual) is list
            and len(actual) == len(expected)
            and all(_same(a, e) for a, e in zip(actual, expected))
        )
    if isinstance(expected, tuple):
        return (
            type(actual) is tuple
            and len(actual) == len(expected)
            and all(_same(a, e) for a, e in zip(actual, expected))
        )
    return actual == expected


def _run_cases(function, cases, reference):
    for args in cases:
        expected = reference(*args)
        actual = function(*args)
        if not _same(actual, expected):
            return False
    return True


def _ref_close_elements(numbers, threshold):
    ordered = sorted(numbers)
    return any(b - a < threshold for a, b in zip(ordered, ordered[1:]))


def _check_p000(function):
    cases = [
        ([], 0.1), ([1.0], 2.0), ([1.0, 1.0], 0.0),
        ([1.0, 2.0, 3.0], 0.5),
        ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
        ([1.0, 1.0001], 0.0002), ([1.0, 1.0001], 0.00001),
        ([-5.0, -2.0, 3.0], 3.0), ([-5.0, -2.0, 3.0], 3.1),
        ([4.0, -1.0, 2.0, 8.0], 3.0),
        ([4.0, -1.0, 2.0, 8.0], 2.9),
        ([0.0, 10.0, 5.0, 20.0], 5.0),
        ([0.0, 10.0, 5.0, 20.0], 5.00001),
        ([1.0, 2.0], 0.0), ([1.0, 2.0], -1.0),
    ]
    return _run_cases(function, cases, _ref_close_elements)


def _check_p002(function):
    values = [
        3.5, 1.0, 1.25, 0.999999, 10.75, 123456.125,
        0.0000001, 1000000000000.25, 2.0000000001, 999.999,
    ]
    for value in values:
        expected = value % 1.0
        actual = function(value)
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            return False
        if not math.isfinite(float(actual)):
            return False
        if not math.isclose(float(actual), expected, rel_tol=1e-12, abs_tol=1e-12):
            return False
    return True


def _ref_nested_parens(paren_string):
    result = []
    for group in paren_string.split():
        depth = maximum = 0
        for character in group:
            if character == "(":
                depth += 1
                maximum = max(maximum, depth)
            elif character == ")":
                depth -= 1
        result.append(maximum)
    return result


def _check_p006(function):
    cases = [
        ("",), ("()",), ("((()))",), ("() () ()",),
        ("(()()) ((())) () ((())()())",),
        ("  (())   (()())  ((())(()))  ",),
        ("((()())()) (())(()())",), ("(((())(())))",),
    ]
    return _run_cases(function, cases, _ref_nested_parens)


def _ref_rolling_max(numbers):
    result = []
    current = None
    for number in numbers:
        current = number if current is None else max(current, number)
        result.append(current)
    return result


def _check_p009(function):
    cases = [
        ([],), ([5],), ([1, 2, 3, 2, 3, 4, 2],),
        ([-3, -1, -4, -2, -5],), ([5, 4, 3, 2, 1],),
        ([1, 1, 1, 1],), ([0, -2, 4, 3, 4, -10, 8],),
        ([10 ** 12, -(10 ** 12), 0, 10 ** 12 + 1],),
    ]
    return _run_cases(function, cases, _ref_rolling_max)


def _check_p022(function):
    cases = [
        ([],), (["a", 3.14, 5],), ([1, 2, 3, "abc", {}, []],),
        ([True, False, 0, 1, 2.0, -3.0],),
        ([None, "4", (1,), {"x": 1}, complex(2, 0), -7],),
        ([0, -1, 10 ** 30],),
    ]
    return _run_cases(function, cases, lambda values: [x for x in values if type(x) is int])


def _check_p023(function):
    cases = [("",), ("abc",), ("a b\n",), ("héllo",), ("🙂🙂",), ("e\u0301",), ("\x00",)]
    return _run_cases(function, cases, len)


def _coefficients(roots):
    result = [1.0]
    for root in roots:
        expanded = [0.0] * (len(result) + 1)
        for index, coefficient in enumerate(result):
            expanded[index] -= coefficient * root
            expanded[index + 1] += coefficient
        result = expanded
    return result


def _valid_root(coefficients, root):
    if isinstance(root, bool) or not isinstance(root, (int, float)):
        return False
    try:
        root = float(root)
    except (ValueError, TypeError, OverflowError):
        return False
    if not math.isfinite(root):
        return False
    value = 0.0
    scale = 0.0
    for coefficient in reversed(coefficients):
        value = value * root + coefficient
        scale = scale * abs(root) + abs(coefficient)
    return math.isfinite(value) and abs(value) <= 1e-7 * max(1.0, scale)


def _check_p032(function):
    coefficient_lists = [
        [1, 2], [-6, 11, -6, 1], [0, 4], [-3, -6],
        _coefficients((-2.0, 0.5, 3.0)),
        _coefficients((-4.0, -1.0, 0.25, 2.0, 5.0)),
        [-value for value in _coefficients((-10.0, 1.0, 4.0))],
        _coefficients((100.0,)),
    ]
    return all(_valid_root(coefficients, function(coefficients)) for coefficients in coefficient_lists)


def _is_prime(value):
    if value < 2:
        return False
    if value % 2 == 0:
        return value == 2
    divisor = 3
    while divisor * divisor <= value:
        if value % divisor == 0:
            return False
        divisor += 2
    return True


def _ref_prime_fib(n):
    previous, current = 0, 1
    found = 0
    while found < n:
        previous, current = current, previous + current
        if _is_prime(previous):
            found += 1
    return previous


def _check_p039(function):
    return _run_cases(function, [(n,) for n in range(1, 12)], _ref_prime_fib)


def _check_p052(function):
    cases = [
        ([], 0), ([], -1), ([1, 2, 4, 10], 100),
        ([1, 20, 4, 10], 5), ([1, 2, 3], 3),
        ([1, 2, 3], 4), ([-5, -2, -9], -2),
        ([-5, -2, -9], -1), ([0], 1), ([0], 0),
    ]
    return _run_cases(function, cases, lambda values, threshold: all(x < threshold for x in values))


def _ref_fibfib(n):
    if n < 2:
        return 0
    if n == 2:
        return 1
    a, b, c = 0, 0, 1
    for _ in range(3, n + 1):
        a, b, c = b, c, a + b + c
    return c


def _check_p063(function):
    cases = [(n,) for n in range(36)] + [(50,), (75,), (100,)]
    return _run_cases(function, cases, _ref_fibfib)


def _ref_simple_power(x, n):
    power = 1
    while power < x:
        power *= n
        if n == 1:
            break
    return power == x


def _check_p076(function):
    cases = [(x, n) for x in range(1, 41) for n in range(1, 7)]
    cases += [
        (1, 999), (64, 2), (64, 4), (64, 8), (64, 3),
        (81, 3), (1024, 2), (1025, 2), (49, 7),
        (7 ** 12, 7), (7 ** 12 + 1, 7), (2 ** 60, 2),
        (2 ** 60, 4), (2 ** 60, 8), (2 ** 60, 32),
    ]
    return _run_cases(function, cases, _ref_simple_power)


def _check_p099(function):
    values = [
        "10", "15.3", "14.5", "-14.5", "0.5", "-0.5",
        "0.49", "-0.49", "-0.0", "+2.5", "-2.5000",
        "1.499999", "1.500001", "  -12.5  ", "1e3",
        "2.5e-1", "-2.5e-1", "0.499999999999999999",
        "1.5000000000000000001", "-0.5000000000000000001",
    ]
    reference = lambda value: int(Decimal(value).to_integral_value(rounding=ROUND_HALF_UP))
    return _run_cases(function, [(value,) for value in values], reference)


def _ref_choose_num(x, y):
    if x > y:
        return -1
    candidate = y if y % 2 == 0 else y - 1
    return candidate if candidate >= x else -1


def _check_p102(function):
    cases = [(x, y) for x in range(1, 26) for y in range(1, 26)]
    cases += [(2, 2), (3, 3), (10 ** 12 + 1, 10 ** 12 + 5)]
    return _run_cases(function, cases, _ref_choose_num)


def _ref_reverse_delete(s, c):
    result = "".join(character for character in s if character not in c)
    return result, result == result[::-1]


def _check_p112(function):
    cases = [
        ("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
        ("", ""), ("", "a"), ("abc", "abc"), ("abba", ""),
        ("abca", "x"), ("AaA", "a"), ("🙂a🙂", "a"),
        ("hello world", "lo"), ("aaaa", "b"), ("ab", "ab"),
    ]
    return _run_cases(function, cases, _ref_reverse_delete)


def _ref_odd_collatz(n):
    odds = set()
    while n != 1:
        if n % 2:
            odds.add(n)
            n = 3 * n + 1
        else:
            n //= 2
    odds.add(1)
    return sorted(odds)


def _check_p123(function):
    values = list(range(1, 101)) + [127, 128, 255, 256, 703, 871, 6171, 837799, 2 ** 60, 2 ** 80 + 1]
    return _run_cases(function, [(n,) for n in values], _ref_odd_collatz)


def _ref_valid_date(date):
    if not isinstance(date, str) or re.fullmatch(r"[0-9]{2}-[0-9]{2}-[0-9]{4}", date) is None:
        return False
    month = int(date[0:2])
    day = int(date[3:5])
    if not 1 <= month <= 12:
        return False
    limits = {1: 31, 2: 29, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}
    return 1 <= day <= limits[month]


def _check_p124(function):
    dates = [
        "", "03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020", "06/04/2020",
        "01-31-2020", "01-32-2020", "04-30-2020", "04-31-2020", "02-29-2001",
        "02-30-2000", "02-00-2000", "00-10-2000", "13-10-2000", "12-01-0000",
        "1-01-2020", "01-1-2020", "01-01-20", "01-01-20200", " 01-01-2020",
        "01-01-2020 ", "01-01-2020\n", "01-01-2020x", "aa-bb-cccc", "٠١-٠١-٢٠٢٠",
        "11-31-2020", "09-31-2020", "06-00-2020", "07-31-2020", "08-31-2020",
    ]
    return _run_cases(function, [(date,) for date in dates], _ref_valid_date)


def _ref_is_sorted(values):
    return all(a <= b for a, b in zip(values, values[1:])) and all(values.count(x) <= 2 for x in values)


def _check_p126(function):
    cases = [([],), ([5],), ([1, 2, 2, 3, 3, 4],), ([1, 2, 2, 2, 3, 4],)]
    cases += [(list(values),) for length in range(5) for values in itertools.product(range(4), repeat=length)]
    return _run_cases(function, cases, _ref_is_sorted)


def _ref_intersection(first, second):
    length = min(first[1], second[1]) - max(first[0], second[0])
    return "YES" if _is_prime(length) else "NO"


def _check_p127(function):
    intervals = [(start, end) for start in range(-4, 5) for end in range(start, 5)]
    cases = [(first, second) for first in intervals for second in intervals]
    return _run_cases(function, cases, _ref_intersection)


def _ref_prod_signs(values):
    if not values:
        return None
    sign_product = 1
    for value in values:
        sign_product *= 1 if value > 0 else -1 if value < 0 else 0
    return sum(abs(value) for value in values) * sign_product


def _check_p128(function):
    cases = [([],), ([1, 2, 2, -4],), ([0, 1],), ([10 ** 20, -10 ** 20],)]
    cases += [(list(values),) for length in range(1, 4) for values in itertools.product(range(-2, 3), repeat=length)]
    return _run_cases(function, cases, _ref_prod_signs)


def _ref_can_arrange(values):
    result = -1
    for index in range(1, len(values)):
        if values[index] < values[index - 1]:
            result = index
    return result


def _check_p135(function):
    cases = [([],), ([1],), ([1, 2, 4, 3, 5],), ([1, 2, 3],), ([-2, 0, -1, 4, 3],)]
    cases += [(list(values),) for length in range(1, 6) for values in itertools.permutations(range(length))]
    return _run_cases(function, cases, _ref_can_arrange)


CHECKERS = {
    "P000": _check_p000,
    "P002": _check_p002,
    "P006": _check_p006,
    "P009": _check_p009,
    "P022": _check_p022,
    "P023": _check_p023,
    "P032": _check_p032,
    "P039": _check_p039,
    "P052": _check_p052,
    "P063": _check_p063,
    "P076": _check_p076,
    "P099": _check_p099,
    "P102": _check_p102,
    "P112": _check_p112,
    "P123": _check_p123,
    "P124": _check_p124,
    "P126": _check_p126,
    "P127": _check_p127,
    "P128": _check_p128,
    "P135": _check_p135,
}


def _worker_main():
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
    except BaseException:
        pass
    try:
        if len(sys.argv) != 3 or sys.argv[1] != "--worker" or sys.argv[2] not in TASK_FUNCTIONS:
            return 1
        task_id = sys.argv[2]
        payload = json.loads(sys.stdin.read())
        code = payload["code"]
        namespace = {"__name__": "__submission__"}
        exec(compile(code, "<submission>", "exec"), namespace)
        function = namespace.get(TASK_FUNCTIONS[task_id])
        if not callable(function):
            return 1
        return 0 if CHECKERS[task_id](function) else 1
    except BaseException:
        return 1


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in TASK_FUNCTIONS or not isinstance(code, str) or len(code) > 1000000:
            return "FAIL"
        environment = os.environ.copy()
        environment["OPENBLAS_NUM_THREADS"] = "1"
        environment["OMP_NUM_THREADS"] = "1"
        process = subprocess.Popen(
            [sys.executable, os.path.abspath(__file__), "--worker", task_id],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
            start_new_session=True,
            env=environment,
        )
        try:
            process.communicate(json.dumps({"code": code}), timeout=10)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, 9)
            except BaseException:
                try:
                    process.kill()
                except BaseException:
                    pass
            try:
                process.communicate(timeout=1)
            except BaseException:
                pass
            return "FAIL"
        return "PASS" if process.returncode == 0 else "FAIL"
    except BaseException:
        return "FAIL"


if __name__ == "__main__":
    raise SystemExit(_worker_main())
