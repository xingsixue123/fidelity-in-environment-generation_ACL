import math
import os
import random
import resource
import signal
import subprocess
import sys
from numbers import Real


TASK_IDS = {
    "P000", "P002", "P006", "P009", "P022", "P023", "P032", "P039",
    "P052", "P063", "P076", "P099", "P102", "P112", "P123", "P124",
    "P126", "P127", "P128", "P135",
}


def _same(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(
            _same(a, e) for a, e in zip(actual, expected)
        )
    if isinstance(expected, tuple):
        return len(actual) == len(expected) and all(
            _same(a, e) for a, e in zip(actual, expected)
        )
    try:
        return bool(actual == expected)
    except Exception:
        return False


def _expect(function, args, expected):
    actual = function(*args)
    if not _same(actual, expected):
        raise AssertionError((args, expected, actual))


def _check_p000(function):
    cases = [
        ([], 0.1), ([1.0], 2.0), ([1.0, 1.0], 0.0),
        ([1.0, 1.0], 0.0001), ([1.0, 2.0, 3.0], 0.5),
        ([1.0, 2.0, 3.0, 4.0, 5.0], 1.0),
        ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
        ([1.0, 2.0, 5.9, 4.0, 5.0], 0.95),
        ([-5.0, -4.0, 8.0, -4.5], 0.5),
        ([-5.0, -4.0, 8.0, -4.5], 0.50001),
        ([10**12, 10**12 + 0.25, -10**12], 0.5),
    ]
    for numbers, threshold in cases:
        expected = any(
            abs(numbers[i] - numbers[j]) < threshold
            for i in range(len(numbers)) for j in range(i + 1, len(numbers))
        )
        _expect(function, (list(numbers), threshold), expected)
    rng = random.Random(1000)
    for _ in range(70):
        numbers = [rng.randint(-30, 30) / 4 for _ in range(rng.randrange(18))]
        threshold = rng.choice([0.0, 0.25, 0.5, 1.0, 2.0, 7.0])
        expected = any(
            abs(numbers[i] - numbers[j]) < threshold
            for i in range(len(numbers)) for j in range(i + 1, len(numbers))
        )
        _expect(function, (numbers, threshold), expected)
    _expect(function, ([float(i) for i in range(2500)], 0.5), False)
    _expect(function, ([float(i) for i in range(2500)] + [2499.25], 0.5), True)


def _check_p002(function):
    values = [
        3.5, 1e-323, 5e-324, 1.0, 0.0, 0.1, 0.9999999999999999,
        1.25, 123456.789, 1e20, 1.7976931348623155e308, 2.2250738585072014e-308,
    ]
    for value in values:
        _expect(function, (value,), value % 1.0)


def _balanced_group(rng, pairs):
    parts = []
    for _ in range(pairs):
        if parts and rng.random() < 0.45:
            at = rng.randrange(len(parts) + 1)
            parts.insert(at, "(")
            parts.append(")")
        else:
            parts.extend("()")
    text = "".join(parts)
    depth = maximum = 0
    for char in text:
        depth += 1 if char == "(" else -1
        maximum = max(maximum, depth)
    return text, maximum


def _check_p006(function):
    cases = {
        "": [], " ": [], "()": [1], "   ()   ": [1],
        "(()()) ((())) () ((())()())": [2, 3, 1, 3],
        "()()": [1], "() ()": [1, 1], "((())) (()) (()())": [3, 2, 2],
        "((((()))))": [5], "()(())": [2],
    }
    for text, expected in cases.items():
        _expect(function, (text,), expected)
    rng = random.Random(6006)
    for _ in range(60):
        groups = [_balanced_group(rng, rng.randrange(1, 9)) for _ in range(rng.randrange(1, 8))]
        text = " ".join(group for group, _ in groups)
        _expect(function, (text,), [depth for _, depth in groups])
    _expect(function, ("(" * 1000 + ")" * 1000,), [1000])


def _check_p009(function):
    cases = [
        [], [0], [-3], [1, 2, 3, 2, 3, 4, 2],
        [-1, -2, -3, -4, -5, -4, -3, -2, -1],
        [3, 2, 1, 0, -1], [0, 0, -1, 0], [5, 5, 5, 5],
        [-(10**30), 10**30, 0, 10**30 + 1],
    ]
    for numbers in cases:
        expected = []
        for number in numbers:
            expected.append(max(number, expected[-1]) if expected else number)
        _expect(function, (list(numbers),), expected)
    rng = random.Random(9009)
    for _ in range(70):
        numbers = [rng.randint(-100, 100) for _ in range(rng.randrange(40))]
        expected = []
        for number in numbers:
            expected.append(max(number, expected[-1]) if expected else number)
        _expect(function, (numbers,), expected)


def _check_p022(function):
    cases = [
        [], ["a", 3.14, 5], [1, 2, 3, "abc", {}, []],
        [True, False, None, 0, -10, "test", [], {}, 3.14],
        [False, 1, True, 0, -1], [1.0, 2.0, 2, -0.0, 4],
        [10**100, -(10**100), "1", b"2", (3,), {4}, 5j],
    ]
    for values in cases:
        expected = [value for value in values if type(value) is int]
        _expect(function, (list(values),), expected)


def _check_p023(function):
    values = ["", "abc", " ", "a b\n", "\x00", "é", "🙂🙂", "a" * 10000]
    for value in values:
        _expect(function, (value,), len(value))


def _check_p032(function):
    cases = [
        ([1, 2], [-0.5]),
        ([-6, 11, -6, 1], [1.0, 2.0, 3.0]),
        ([-12, 3, -4, 1], [4.0]),
        ([63, 9, 7, 1], [-7.0]),
        ([0, 4, 0, 1], [0.0]),
        ([-2, 1, -4, 2, -2, 1], [2.0]),
        ([63, 9, 42, 6, 7, 1], [-7.0]),
        ([3, -2, 0, 0], [1.5]),
        ([9450000, 9, -7, 3, 2, 6, 1, -4, -10, 6, 17, -1], [17.3124550475086016391533573]),
        ([9450000, 9, -7, 3, 2, 8, 2, -4, -10, 6, 5, -1], [5.89848932240696260161377671]),
    ]
    for coefficients, roots in cases:
        result = function(list(coefficients))
        if isinstance(result, bool) or not isinstance(result, Real):
            raise AssertionError((coefficients, roots, result))
        result = float(result)
        if not math.isfinite(result) or not any(
            math.isclose(result, root, rel_tol=1e-10, abs_tol=1e-10) for root in roots
        ) or not math.isclose(result, roots[0], rel_tol=0.0, abs_tol=1e-12):
            raise AssertionError((coefficients, roots, result))


def _check_p039(function):
    expected = [
        2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437,
        2971215073, 99194853094755497,
    ]
    for n, value in enumerate(expected, 1):
        _expect(function, (n,), value)


def _check_p052(function):
    cases = [
        ([], 5), ([], -100), ([1, 2, 4, 10], 100),
        ([1, 20, 4, 10], 5), ([1, 2, 3], 3), ([1, 2, 3], 4),
        ([-5, -2, -9], -1), ([-5, -2, -9], -5), ([0], 0), ([0], 1),
        ([10**100], 10**100 + 1), ([10**100], 10**100),
    ]
    for values, threshold in cases:
        _expect(function, (list(values), threshold), all(x < threshold for x in values))
    rng = random.Random(52052)
    for _ in range(50):
        values = [rng.randint(-20, 20) for _ in range(rng.randrange(20))]
        threshold = rng.randint(-20, 20)
        _expect(function, (values, threshold), all(x < threshold for x in values))


def _fibfib(n):
    a, b, c = 0, 0, 1
    if n < 3:
        return (0, 0, 1)[n]
    for _ in range(3, n + 1):
        a, b, c = b, c, a + b + c
    return c


def _check_p063(function):
    values = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 20, 40, 57, 75, 90, 150]
    for n in values:
        _expect(function, (n,), _fibfib(n))


def _simple_power(x, n):
    if x == 1:
        return True
    if n in (0, 1, -1):
        return n == 0 and x == 0 or n == -1 and x == -1
    power = 1
    while abs(power) < abs(x):
        power *= n
    return power == x


def _check_p076(function):
    cases = [
        (1, 4), (1, 1), (1, 0), (1, -1), (2, 2), (8, 2), (3, 2),
        (3, 1), (82, 1), (5, 3), (-2, -2), (4, -2), (-8, -2),
        (-4, -2), (-243, -3), (243, -3), (16, 2), (16, -2),
        (0, 0), (0, 2), (0, -2), (-1, -1), (-1, 1), (-1, 2),
        (64, 2), (64, 4), (64, 8), (64, 3), (27, -3), (9, -3),
        (1024, 2), (1023, 2), (10**60, 10), (10**60 + 1, 10),
    ]
    for x, n in cases:
        _expect(function, (x, n), _simple_power(x, n))


def _check_p099(function):
    values = [
        "10", "15.3", "14.5", "-14.5", "-6.5", "6.5", "0", "-0",
        "0.49", "0.5", "-0.49", "-0.5", "1.499999", "1.500000",
        "-1.499999", "-1.500000", "2.5", "-2.5", "99.50001",
        "1e-10", "-1e-10", "1.25e2", "-1.25e2", "1e20", "-1e20",
        "-578000000007654321.12345", "578000000007654321.12345",
    ]
    for value in values:
        number = float(value)
        expected = math.floor(number + 0.5) if number >= 0 else math.ceil(number - 0.5)
        _expect(function, (value,), expected)


def _check_p102(function):
    cases = [
        (12, 15), (13, 12), (1, 1), (2, 2), (1, 2), (1, 3),
        (3, 3), (3, 4), (4, 4), (8, 8), (9, 10), (11, 11),
        (20, 10), (99, 101), (100, 100), (101, 101), (999, 1001),
    ]
    for x, y in cases:
        candidate = y if y % 2 == 0 else y - 1
        expected = candidate if x <= y and candidate >= x else -1
        _expect(function, (x, y), expected)


def _check_p112(function):
    cases = [
        ("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
        ("", ""), ("", "a"), ("abc", ""), ("abc", "abc"),
        ("aaaa", "aa"), ("ababa", "c"), ("ababa", "ab"), ("Abba", ""),
        ("Abba", "b"), ("é🙂🙂é", ""), ("é🙂🙂é", "🙂"), ("abc", "cc"),
    ]
    for s, c in cases:
        result = "".join(char for char in s if char not in c)
        _expect(function, (s, c), (result, result == result[::-1]))
    rng = random.Random(112112)
    for _ in range(70):
        s = "".join(rng.choice("ab cd🙂") for _ in range(rng.randrange(30)))
        c = "".join(rng.choice("ab cd🙂") for _ in range(rng.randrange(8)))
        result = "".join(char for char in s if char not in c)
        _expect(function, (s, c), (result, result == result[::-1]))


def _odd_collatz(n):
    result = []
    while True:
        if n % 2:
            result.append(n)
        if n == 1:
            return sorted(result)
        n = n // 2 if n % 2 == 0 else 3 * n + 1


def _check_p123(function):
    values = [
        1, 2, 3, 4, 5, 6, 7, 8, 10, 14, 27, 31, 97, 255, 256,
        837799, 10**12 + 39, 9999999999999999999999999999999999,
    ]
    for n in values:
        _expect(function, (n,), _odd_collatz(n))


def _check_p124(function):
    valid = [
        "03-11-2000", "06-04-2020", "01-01-0000", "12-31-9999",
        "02-29-2001", "02-29-1900", "04-30-2024", "01-31-2024",
        "05-31-0001", "07-01-1000", "10-31-2099", "11-30-2022",
    ]
    invalid = [
        "", "15-01-2012", "04-0-2040", "06/04/2020", "04-02-2-20",
        "01-04-2022-32-2000", "00-01-2000", "13-01-2000", "01-00-2000",
        "01-32-2000", "04-31-2000", "06-31-2000", "09-31-2000",
        "11-31-2000", "02-30-2000", "02-00-2000", "1-01-2000",
        "01-1-2000", "01-01-200", "01-01-20000", " 01-01-2000",
        "01-01-2000 ", "01--01-2000", "aa-bb-cccc", "01.01.2000",
        "01-01", "01-01-20a0", "+1-01-2000", "01-+1-2000",
    ]
    for value in valid:
        _expect(function, (value,), True)
    for value in invalid:
        _expect(function, (value,), False)
    days = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    for month in range(1, 13):
        for day in (1, days[month - 1], days[month - 1] + 1):
            value = f"{month:02d}-{day:02d}-2024"
            _expect(function, (value,), day <= days[month - 1])


def _sorted_expected(values):
    return all(values[i] <= values[i + 1] for i in range(len(values) - 1)) and all(
        values.count(value) <= 2 for value in set(values)
    )


def _check_p126(function):
    cases = [
        [], [5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5],
        [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6, 7],
        [1, 3, 2, 4, 5, 6, 7], [1, 2, 2, 3, 3, 4],
        [1, 2, 2, 2, 3, 4], [0], [0, 0], [0, 0, 0],
        [2, 2, 1], [1, 1, 2, 2, 3, 3], [1, 2, 3, 2, 1],
        [10**30, 10**30, 10**30 + 1],
    ]
    for values in cases:
        _expect(function, (list(values),), _sorted_expected(values))
    rng = random.Random(126126)
    for _ in range(80):
        values = [rng.randrange(8) for _ in range(rng.randrange(18))]
        if rng.random() < 0.5:
            values.sort()
        _expect(function, (values,), _sorted_expected(values))


def _prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    for divisor in range(3, math.isqrt(n) + 1, 2):
        if n % divisor == 0:
            return False
    return True


def _check_p127(function):
    cases = [
        ((1, 2), (2, 3)), ((1, 3), (2, 4)), ((-1, 1), (0, 4)),
        ((-3, -1), (-5, 5)), ([10, 20], [15, 25]),
        ((1, 10), (20, 30)), ((1, 2), (3, 4)), ((1, 1), (1, 1)),
        ((0, 2), (0, 2)), ((0, 3), (1, 2)), ((-10, 20), (-20, -5)),
        ((-1000000001, 20), [-1000000001, 20]),
        ((0, 1000000000), (0, 1000000000)),
        ((-(10**12), 10**12), (-2, 1)),
    ]
    for first, second in cases:
        start = max(first[0], second[0])
        end = min(first[1], second[1])
        expected = "YES" if start <= end and _prime(end - start) else "NO"
        _expect(function, (first, second), expected)


def _check_p128(function):
    cases = [
        [], [0], [1], [-1], [1, 2, 2, -4], [0, 1], [1, 2, 3],
        [-1, -2, -3], [-1, 2, -3], [0, -100, 200], [10**100, -10**100],
        [5, 0, -2, 0], [-7], [2, -3, -4, 5],
    ]
    rng = random.Random(128128)
    for _ in range(50):
        cases.append([rng.randint(-100, 100) for _ in range(rng.randrange(15))])
    for values in cases:
        if not values:
            expected = None
        else:
            sign = 1
            for value in values:
                sign *= (value > 0) - (value < 0)
            expected = sign * sum(abs(value) for value in values)
        _expect(function, (list(values),), expected)


def _check_p135(function):
    cases = [
        [], [1], [1, 2, 4, 3, 5], [1, 2, 3], [6, 0, 1, 2, 3],
        [2, 1], [1, 0, 2, 1, 3], [5, 4, 3, 2, 1], [1, 3, 2, 0],
        [-3, -2, -1], [-1, -3, -2], [10**20, -(10**20), 0],
    ]
    rng = random.Random(135135)
    for _ in range(60):
        values = list(range(rng.randrange(1, 20)))
        rng.shuffle(values)
        if rng.random() < 0.3:
            values.sort()
        cases.append(values)
    for values in cases:
        expected = -1
        for i in range(1, len(values)):
            if values[i] < values[i - 1]:
                expected = i
        _expect(function, (list(values),), expected)


CHECKERS = {
    "P000": _check_p000, "P002": _check_p002, "P006": _check_p006,
    "P009": _check_p009, "P022": _check_p022, "P023": _check_p023,
    "P032": _check_p032, "P039": _check_p039, "P052": _check_p052,
    "P063": _check_p063, "P076": _check_p076, "P099": _check_p099,
    "P102": _check_p102, "P112": _check_p112, "P123": _check_p123,
    "P124": _check_p124, "P126": _check_p126, "P127": _check_p127,
    "P128": _check_p128, "P135": _check_p135,
}


FUNCTION_NAMES = {
    "P000": "has_close_elements", "P002": "truncate_number",
    "P006": "parse_nested_parens", "P009": "rolling_max",
    "P022": "filter_integers", "P023": "strlen", "P032": "find_zero",
    "P039": "prime_fib", "P052": "below_threshold", "P063": "fibfib",
    "P076": "is_simple_power", "P099": "closest_integer", "P102": "choose_num",
    "P112": "reverse_delete", "P123": "get_odd_collatz", "P124": "valid_date",
    "P126": "is_sorted", "P127": "intersection", "P128": "prod_signs",
    "P135": "can_arrange",
}


def _worker(task_id):
    code = sys.stdin.read()
    namespace = {"__name__": "__submission__"}
    exec(compile(code, "<submission>", "exec"), namespace)
    function = namespace.get(FUNCTION_NAMES[task_id])
    if not callable(function):
        raise AssertionError("required function is missing")
    CHECKERS[task_id](function)


def _child_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (4, 4))
    resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024, 1024 * 1024 * 1024))
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except (OSError, ValueError):
        pass


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in TASK_IDS or not isinstance(code, str) or len(code) > 1000000:
            return "FAIL"
        process = subprocess.Popen(
            [sys.executable, os.path.abspath(__file__), "--worker", task_id],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
            start_new_session=True,
            preexec_fn=_child_limits,
        )
        try:
            process.communicate(code, timeout=5.0)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (OSError, ProcessLookupError):
                process.kill()
            process.communicate()
            return "FAIL"
        return "PASS" if process.returncode == 0 else "FAIL"
    except BaseException:
        return "FAIL"


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--worker":
    try:
        if sys.argv[2] not in TASK_IDS:
            raise AssertionError("unknown task")
        _worker(sys.argv[2])
    except BaseException:
        os._exit(1)
    os._exit(0)
