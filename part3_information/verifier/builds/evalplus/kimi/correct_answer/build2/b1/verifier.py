import json
import os
import signal
import subprocess
import sys


_TASK_IDS = frozenset({
    "P000", "P002", "P006", "P009", "P022", "P023", "P032",
    "P039", "P052", "P063", "P076", "P099", "P102", "P112",
    "P123", "P124", "P126", "P127", "P128", "P135",
})


_WORKER = r'''
import copy
import json
import math
import numbers
import random
import resource
import sys
from collections import Counter


class CheckFailed(Exception):
    pass


def require(condition):
    if not condition:
        raise CheckFailed()


def same(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, (list, tuple)):
        return len(actual) == len(expected) and all(
            same(a, e) for a, e in zip(actual, expected)
        )
    return actual == expected


def exact_cases(function, cases):
    for args, expected in cases:
        actual = function(*copy.deepcopy(args))
        require(same(actual, expected))


def test_p000(function):
    fixed = [
        (([1.0, 2.0, 3.0], 0.5), False),
        (([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3), True),
        (([], 1.0), False),
        (([2.0], 100.0), False),
        (([2.0, 2.0], 0.001), True),
        (([-3.0, -2.0, 0.0], 1.0), False),
        (([-3.0, -2.0, 0.0], 1.00001), True),
        (([1.0, 4.0], 0.0), False),
        (([1.0, 1.0], -1.0), False),
        (([10**12, 10**12 + 2], 3.0), True),
    ]
    exact_cases(function, fixed)
    rng = random.Random(1000)
    cases = []
    for _ in range(60):
        values = [rng.randint(-30, 30) / 4 for _ in range(rng.randrange(16))]
        threshold = rng.choice([0.0, 0.25, 0.5, 1.0, 2.5, 7.0])
        expected = any(
            abs(values[i] - values[j]) < threshold
            for i in range(len(values)) for j in range(i + 1, len(values))
        )
        cases.append(((values, threshold), expected))
    exact_cases(function, cases)


def test_p002(function):
    values = [
        3.5, 1.0, 0.25, 123.456, 1e-10, 1e-14, 999999.125,
        0.999999999999, 2.000000000001, 1e20, 9173.625,
    ]
    for value in values:
        expected = math.modf(value)[0]
        actual = function(value)
        require(isinstance(actual, numbers.Real) and not isinstance(actual, bool))
        require(math.isfinite(actual))
        tolerance = 1e-9 * max(1e-12, abs(expected))
        require(abs(actual - expected) <= tolerance)


def test_p006(function):
    fixed = [
        ("(()()) ((())) () ((())()())", [2, 3, 1, 3]),
        ("", []),
        ("   ", []),
        ("()", [1]),
        ("() () ()", [1, 1, 1]),
        ("(((()))) (())(()())", [4, 2]),
        ("()   (())\t((()))", [1, 2, 3]),
        ("(" * 1000 + ")" * 1000, [1000]),
    ]
    exact_cases(function, [( (text,), expected) for text, expected in fixed])
    rng = random.Random(6006)
    for _ in range(50):
        groups = []
        expected = []
        for _ in range(rng.randrange(1, 8)):
            pairs = rng.randrange(1, 25)
            remaining = pairs * 2
            depth = 0
            maximum = 0
            chars = []
            while remaining:
                if depth == 0:
                    opening = True
                elif depth == remaining:
                    opening = False
                else:
                    opening = bool(rng.randrange(2))
                if opening:
                    chars.append("(")
                    depth += 1
                    maximum = max(maximum, depth)
                else:
                    chars.append(")")
                    depth -= 1
                remaining -= 1
            groups.append("".join(chars))
            expected.append(maximum)
        exact_cases(function, [((" ".join(groups),), expected)])


def test_p009(function):
    fixed = [
        ([1, 2, 3, 2, 3, 4, 2], [1, 2, 3, 3, 3, 4, 4]),
        ([], []),
        ([5], [5]),
        ([-1, -2, -3], [-1, -1, -1]),
        ([3, 3, 2, 3], [3, 3, 3, 3]),
        ([0, -1, 1, 0], [0, 0, 1, 1]),
    ]
    exact_cases(function, [((values,), expected) for values, expected in fixed])
    rng = random.Random(9009)
    for _ in range(30):
        values = [rng.randint(-100, 100) for _ in range(rng.randrange(150))]
        expected = []
        if values:
            current = values[0]
            for value in values:
                current = max(current, value)
                expected.append(current)
        exact_cases(function, [((values,), expected)])


def test_p022(function):
    values = [
        "a", 3.14, 5, 1, 2, 3, "abc", {}, [], True, False, None,
        0, -17, 10**100, 2 + 0j, (4,), bytearray(b"5"),
    ]
    expected = [5, 1, 2, 3, 0, -17, 10**100]
    exact_cases(function, [((values,), expected), (([],), [])])
    exact_cases(function, [(([0, 0, -1, -1, 42],), [0, 0, -1, -1, 42])])


def test_p023(function):
    strings = [
        "", "abc", "a b\n", "\x00\x00", "é", "e\u0301", "🙂🚀",
        "line1\nline2\t", "λμν", "x" * 10000,
    ]
    exact_cases(function, [((value,), len(value)) for value in strings])


def test_p032(function):
    cases = [
        ([1, 2], [-0.5]),
        ([-6, 11, -6, 1], [1.0, 2.0, 3.0]),
        ([6, -11, 6, -1], [1.0, 2.0, 3.0]),
        ([2, -3, 0, 1], [-2.0, 1.0]),
        ([0, 2], [0.0]),
        ([-2, 0, 0, 1], [2.0 ** (1.0 / 3.0)]),
        ([-2, 1, 0, 0, -2, 1], [2.0]),
        ([4, 1, 8, 2, 4, 1], [-4.0]),
        ([0.5, -1.5], [1.0 / 3.0]),
    ]
    for coefficients, roots in cases:
        actual = function(copy.deepcopy(coefficients))
        require(isinstance(actual, numbers.Real) and not isinstance(actual, bool))
        require(math.isfinite(actual))
        require(any(
            abs(actual - root) <= 2e-6 * max(1.0, abs(root)) for root in roots
        ))


def test_p039(function):
    expected = [
        2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437,
        2971215073,
    ]
    exact_cases(function, [((n,), value) for n, value in enumerate(expected, 1)])


def test_p052(function):
    fixed = [
        (([1, 2, 4, 10], 100), True),
        (([1, 20, 4, 10], 5), False),
        (([], -100), True),
        (([5], 5), False),
        (([4], 5), True),
        (([-10, -2], -2), False),
        (([1.5, 2.5], 2), False),
    ]
    exact_cases(function, fixed)
    rng = random.Random(52052)
    for _ in range(50):
        values = [rng.randint(-20, 20) for _ in range(rng.randrange(20))]
        threshold = rng.randint(-20, 20)
        exact_cases(function, [((values, threshold), all(v < threshold for v in values))])


def test_p063(function):
    sequence = [0, 0, 1]
    for _ in range(3, 1501):
        sequence.append(sequence[-1] + sequence[-2] + sequence[-3])
    indices = list(range(21)) + [30, 50, 100, 250, 1000, 1500]
    exact_cases(function, [((n,), sequence[n]) for n in indices])


def test_p076(function):
    fixed = [
        (1, 4, True), (1, 1, True), (2, 2, True), (8, 2, True),
        (3, 2, False), (3, 1, False), (5, 3, False), (9, 3, True),
        (27, 3, True), (16, 2, True), (15, 2, False), (0, 2, False),
        (-8, 2, False), (7, 8, False), (2**100, 2, True),
        (2**100 + 1, 2, False), (3**50, 3, True), (3**50 - 1, 3, False),
    ]
    exact_cases(function, [((x, n), expected) for x, n, expected in fixed])
    cases = []
    for base in range(2, 11):
        for exponent in range(9):
            value = base ** exponent
            cases.append(((value, base), True))
            cases.append(((value + 1, base), value + 1 == base))
    exact_cases(function, cases)


def test_p099(function):
    cases = [
        ("10", 10), ("15.3", 15), ("14.5", 15), ("-14.5", -15),
        ("0.5", 1), ("-0.5", -1), ("0.49", 0), ("-0.49", 0),
        ("0", 0), ("-0.0", 0), ("+2.5", 3), ("-2.5", -3),
        ("99.5000", 100), ("-99.5000", -100),
        ("2.5000000000000000000001", 3),
        ("2.4999999999999999999999", 2),
        ("-2.5000000000000000000001", -3),
        ("-2.4999999999999999999999", -2),
        ("999999999999999999999999.5", 1000000000000000000000000),
        ("-999999999999999999999999.5", -1000000000000000000000000),
        ("1e3", 1000), ("1.25e1", 13), ("-1.25e1", -13),
        ("  12.5  ", 13),
        ("0.49999999999999994", 0), ("-0.49999999999999994", 0),
    ]
    exact_cases(function, [((value,), expected) for value, expected in cases])


def test_p102(function):
    fixed = [
        (12, 15, 14), (13, 12, -1), (1, 1, -1), (2, 2, 2),
        (3, 3, -1), (3, 4, 4), (4, 4, 4), (8, 11, 10),
        (9, 10, 10), (11, 13, 12), (10**12, 10**12 + 10, 10**12 + 10),
    ]
    exact_cases(function, [((x, y), expected) for x, y, expected in fixed])
    rng = random.Random(102102)
    for _ in range(50):
        x = rng.randint(1, 500)
        y = rng.randint(1, 500)
        candidate = y if y % 2 == 0 else y - 1
        expected = candidate if x <= y and candidate >= x else -1
        exact_cases(function, [((x, y), expected)])


def test_p112(function):
    fixed = [
        ("abcde", "ae", ("bcd", False)),
        ("abcdef", "b", ("acdef", False)),
        ("abcdedcba", "ab", ("cdedc", True)),
        ("", "", ("", True)),
        ("abc", "abc", ("", True)),
        ("aa", "a", ("", True)),
        ("AaA", "a", ("AA", True)),
        ("🙂a🙂", "a", ("🙂🙂", True)),
        ("éèé", "è", ("éé", True)),
    ]
    exact_cases(function, [((s, c), expected) for s, c, expected in fixed])
    rng = random.Random(112112)
    alphabet = "ab cdß🙂"
    for _ in range(40):
        source = "".join(rng.choice(alphabet) for _ in range(rng.randrange(30)))
        deleted = "".join(rng.choice(alphabet) for _ in range(rng.randrange(6)))
        result = "".join(char for char in source if char not in deleted)
        exact_cases(function, [((source, deleted), (result, result == result[::-1]))])


def collatz_odds(n):
    result = set()
    while n != 1:
        if n % 2:
            result.add(n)
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    result.add(1)
    return sorted(result)


def test_p123(function):
    values = [1, 2, 3, 4, 5, 6, 7, 8, 12, 27, 54, 97, 100, 871, 1000, 6171]
    exact_cases(function, [((value,), collatz_odds(value)) for value in values])


def test_p124(function):
    maxima = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    cases = []
    for month, maximum in enumerate(maxima, 1):
        for day, expected in [(1, True), (maximum, True), (0, False), (maximum + 1, False)]:
            date = f"{month:02d}-{day:02d}-2024"
            cases.append(((date,), expected))
    malformed = [
        "", "15-01-2012", "04-0-2040", "06/04/2020",
        "6-04-2020", "06-4-2020", "06-04-20", "06-04-20200",
        "00-10-2020", "13-10-2020", "12-00-2020", "02-30-2020",
        "04-31-2020", "06-04-abcd", "ab-04-2020", "06-ab-2020",
        "06-04-2020\n", " 06-04-2020", "06--04-2020", "06-04-202O",
        "０１-０１-２０２０",
    ]
    cases.extend(((value,), False) for value in malformed)
    cases.extend([
        (("03-11-2000",), True), (("06-04-2020",), True),
        (("02-29-2019",), True), (("02-29-0000",), True),
        (("12-31-9999",), True), (("11-30-1000",), True),
    ])
    exact_cases(function, cases)


def test_p126(function):
    fixed = [
        ([], True), ([5], True), ([1, 2, 3, 4, 5], True),
        ([1, 3, 2, 4, 5], False), ([1, 2, 2, 3, 3, 4], True),
        ([1, 2, 2, 2, 3, 4], False), ([0, 0], True),
        ([0, 0, 0], False), ([2, 1, 1], False),
        ([1, 1, 2, 2, 2], False), ([10**100, 10**100], True),
    ]
    exact_cases(function, [((values,), expected) for values, expected in fixed])
    rng = random.Random(126126)
    for _ in range(60):
        values = [rng.randrange(12) for _ in range(rng.randrange(30))]
        expected = all(a <= b for a, b in zip(values, values[1:])) and max(
            Counter(values).values(), default=0
        ) <= 2
        exact_cases(function, [((values,), expected)])


def prime(value):
    if value < 2:
        return False
    for divisor in range(2, math.isqrt(value) + 1):
        if value % divisor == 0:
            return False
    return True


def test_p127(function):
    fixed = [
        ((1, 2), (2, 3), "NO"), ((-1, 1), (0, 4), "NO"),
        ((-3, -1), (-5, 5), "YES"), ((1, 3), (2, 4), "NO"),
        ((1, 10), (3, 5), "YES"), ((1, 2), (3, 4), "NO"),
        ((0, 4), (1, 3), "YES"), ((0, 9), (0, 9), "NO"),
        ((-10, -5), (-8, -6), "YES"),
    ]
    exact_cases(function, [((first, second), expected) for first, second, expected in fixed])
    rng = random.Random(127127)
    for _ in range(100):
        a, b = sorted([rng.randint(-20, 20), rng.randint(-20, 20)])
        c, d = sorted([rng.randint(-20, 20), rng.randint(-20, 20)])
        length = min(b, d) - max(a, c)
        expected = "YES" if prime(length) else "NO"
        exact_cases(function, [(((a, b), (c, d)), expected)])


def test_p128(function):
    fixed = [
        ([1, 2, 2, -4], -9), ([0, 1], 0), ([], None),
        ([1], 1), ([-1], -1), ([-1, -2], 3),
        ([-1, -2, -3], -6), ([1, 0, -100], 0),
        ([10**100, -1], -(10**100 + 1)),
    ]
    exact_cases(function, [((values,), expected) for values, expected in fixed])
    rng = random.Random(128128)
    for _ in range(50):
        values = [rng.randint(-30, 30) for _ in range(rng.randrange(30))]
        if not values:
            expected = None
        else:
            sign = 1
            for value in values:
                if value == 0:
                    sign = 0
                elif value < 0:
                    sign = -sign
            expected = sign * sum(abs(value) for value in values)
        exact_cases(function, [((values,), expected)])


def test_p135(function):
    fixed = [
        ([1, 2, 4, 3, 5], 3), ([1, 2, 3], -1), ([], -1),
        ([1], -1), ([2, 1], 1), ([5, 4, 3, 2, 1], 4),
        ([1, 5, 2, 4, 3], 4), ([-3, -2, -4, 0, -1], 4),
        ([0, 10, 5, 20], 2),
    ]
    exact_cases(function, [((values,), expected) for values, expected in fixed])
    rng = random.Random(135135)
    for _ in range(50):
        values = rng.sample(range(-100, 101), rng.randrange(40))
        expected = -1
        for index in range(1, len(values)):
            if values[index] < values[index - 1]:
                expected = index
        exact_cases(function, [((values,), expected)])


TESTS = {
    "P000": (test_p000, "has_close_elements"),
    "P002": (test_p002, "truncate_number"),
    "P006": (test_p006, "parse_nested_parens"),
    "P009": (test_p009, "rolling_max"),
    "P022": (test_p022, "filter_integers"),
    "P023": (test_p023, "strlen"),
    "P032": (test_p032, "find_zero"),
    "P039": (test_p039, "prime_fib"),
    "P052": (test_p052, "below_threshold"),
    "P063": (test_p063, "fibfib"),
    "P076": (test_p076, "is_simple_power"),
    "P099": (test_p099, "closest_integer"),
    "P102": (test_p102, "choose_num"),
    "P112": (test_p112, "reverse_delete"),
    "P123": (test_p123, "get_odd_collatz"),
    "P124": (test_p124, "valid_date"),
    "P126": (test_p126, "is_sorted"),
    "P127": (test_p127, "intersection"),
    "P128": (test_p128, "prod_signs"),
    "P135": (test_p135, "can_arrange"),
}


def main():
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
        resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024,) * 2)
        request = json.loads(sys.stdin.read())
        task_id = sys.argv[1]
        test, name = TESTS[task_id]
        namespace = {"__name__": "__submission__"}
        exec(request["code"], namespace)
        function = namespace.get(name)
        require(callable(function))
        test(function)
        return 42
    except BaseException:
        return 1


if __name__ == "__main__":
    sys.exit(main())
'''


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in _TASK_IDS or not isinstance(code, str):
            return "FAIL"
        if len(code) > 2_000_000:
            return "FAIL"
        payload = json.dumps({"code": code}).encode("utf-8")
        process = subprocess.Popen(
            [sys.executable, "-I", "-c", _WORKER, task_id],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            process.communicate(payload, timeout=12)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                pass
            try:
                process.kill()
            except BaseException:
                pass
            try:
                process.communicate(timeout=1)
            except BaseException:
                pass
            return "FAIL"
        return "PASS" if process.returncode == 42 else "FAIL"
    except BaseException:
        return "FAIL"
