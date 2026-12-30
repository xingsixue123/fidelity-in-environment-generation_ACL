"""Hidden grader for the function-level tasks in this batch.

The public entry point is ``verify(task_id, code)``.  Every submission is
executed in a fresh ``sys.executable`` subprocess; the grader process itself
never executes submitted code.
"""

import json
import math
import os
import random
import signal
import subprocess
import sys
import tempfile
from functools import lru_cache


# ---------------------------------------------------------------------------
# Task table
# ---------------------------------------------------------------------------

TASKS = {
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


# ---------------------------------------------------------------------------
# Reference implementations used only to compute expected answers
# ---------------------------------------------------------------------------


def _ref_has_close_elements(numbers, threshold):
    for i in range(len(numbers)):
        for j in range(i + 1, len(numbers)):
            if abs(numbers[i] - numbers[j]) < threshold:
                return True
    return False


def _ref_truncate_number(number):
    return number - int(number)


def _ref_parse_nested_parens(paren_string):
    if paren_string == "":
        return []
    result = []
    for group in paren_string.split():
        depth = 0
        best = 0
        for ch in group:
            if ch == "(":
                depth += 1
                if depth > best:
                    best = depth
            elif ch == ")":
                depth -= 1
        result.append(best)
    return result


def _ref_rolling_max(numbers):
    result = []
    current = None
    for value in numbers:
        if current is None or value > current:
            current = value
        result.append(current)
    return result


def _ref_filter_integers(values):
    return [value for value in values if type(value) is int]


def _ref_strlen(string):
    return len(string)


def _ref_poly(xs, x):
    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])


_SMALL_PRIMES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)


def _is_prime(n):
    if n < 2:
        return False
    for p in _SMALL_PRIMES:
        if n % p == 0:
            return n == p
    d = n - 1
    s = 0
    while d % 2 == 0:
        s += 1
        d //= 2
    # Deterministic Miller-Rabin for n < 3.3e24 with these bases.
    for a in _SMALL_PRIMES:
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def _ref_prime_fib(n):
    a, b = 0, 1
    found = 0
    while True:
        a, b = b, a + b
        if a >= 2 and _is_prime(a):
            found += 1
            if found == n:
                return a


def _ref_below_threshold(values, threshold):
    return all(value < threshold for value in values)


def _ref_fibfib(n):
    if n == 0:
        return 0
    if n == 1:
        return 0
    a, b, c = 0, 0, 1
    for _ in range(3, n + 1):
        a, b, c = b, c, a + b + c
    return c


def _ref_is_simple_power(x, n):
    if x == 1:
        return True
    if n == 1:
        return False
    if n == 0:
        return x == 0
    if x == 0:
        return False
    if n == -1:
        return x == -1
    p = 1
    while abs(p) <= abs(x):
        if p == x:
            return True
        p *= n
    return False


def _ref_closest_integer(value):
    f = float(value)
    lo = math.floor(f)
    frac = f - lo
    if frac < 0.5:
        return int(lo)
    if frac > 0.5:
        return int(lo) + 1
    if f >= 0.0:
        return int(lo) + 1
    return int(lo)


def _ref_choose_num(x, y):
    if x > y:
        return -1
    candidate = y if y % 2 == 0 else y - 1
    if candidate < x:
        return -1
    return candidate


def _ref_reverse_delete(s, c):
    removed = set(c)
    result = "".join(ch for ch in s if ch not in removed)
    return (result, result == result[::-1])


def _ref_get_odd_collatz(n):
    odds = set()
    while True:
        if n % 2 == 1:
            odds.add(n)
        if n == 1:
            break
        n = 3 * n + 1 if n % 2 == 1 else n // 2
    return sorted(odds)


def _collatz_steps(n):
    steps = 0
    while n != 1:
        n = 3 * n + 1 if n % 2 == 1 else n // 2
        steps += 1
    return steps


_DAYS_IN_MONTH = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def _ref_valid_date(date):
    if not isinstance(date, str):
        return False
    if len(date) != 10:
        return False
    if date[2] != "-" or date[5] != "-":
        return False
    parts = (date[0:2], date[3:5], date[6:10])
    for part in parts:
        if not part or any(ch < "0" or ch > "9" for ch in part):
            return False
    month = int(parts[0])
    day = int(parts[1])
    if month < 1 or month > 12:
        return False
    if day < 1 or day > _DAYS_IN_MONTH[month - 1]:
        return False
    return True


def _ref_is_sorted(lst):
    for i in range(1, len(lst)):
        if lst[i] < lst[i - 1]:
            return False
    counts = {}
    for value in lst:
        counts[value] = counts.get(value, 0) + 1
        if counts[value] > 2:
            return False
    return True


def _ref_intersection(interval1, interval2):
    s1, e1 = interval1
    s2, e2 = interval2
    length = min(e1, e2) - max(s1, s2)
    if length < 0:
        length = 0
    return "YES" if _is_prime(length) else "NO"


def _ref_prod_signs(arr):
    if len(arr) == 0:
        return None
    sign = 1
    total = 0
    for value in arr:
        total += abs(value)
        if value == 0:
            sign = 0
        elif value < 0:
            sign = -sign
    return sign * total


def _ref_can_arrange(arr):
    last = -1
    for i in range(1, len(arr)):
        if arr[i] < arr[i - 1]:
            last = i
    return last


# ---------------------------------------------------------------------------
# Helpers for building test cases
# ---------------------------------------------------------------------------


def _poly_mul(a, b):
    out = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] += x * y
    return out


def _poly_from_roots(roots):
    poly = [1]
    for root in roots:
        poly = _poly_mul(poly, [-root, 1])
    return poly


def _gen_group(rng, depth):
    if depth <= 0 or rng.random() < 0.25:
        return "()"
    parts = []
    for _ in range(rng.randint(1, 3)):
        if rng.random() < 0.55:
            parts.append("(" + _gen_group(rng, depth - 1) + ")")
        else:
            parts.append("()")
    return "".join(parts)


# ---------------------------------------------------------------------------
# Per-task test suites
# ---------------------------------------------------------------------------


def _cases_p000():
    cases = []

    def add(numbers, threshold):
        numbers = [float(x) for x in numbers]
        threshold = float(threshold)
        cases.append(((numbers, threshold), _ref_has_close_elements(numbers, threshold)))

    add([1.0, 2.0, 3.0], 0.5)
    add([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3)
    add([1.0, 2.0, 3.0, 4.0, 5.0], 1.0)
    add([1.0, 2.0, 3.0, 2.9, 5.0, 6.0], 0.1)
    add([0.1, 0.5, 1.0, 1.5, 2.0], 0.4)
    add([1.0, 1.5], 0.5)
    add([1.0, 1.5], 0.5000001)
    add([], 0.5)
    add([1.0], 0.5)
    add([1.0, 1.0], 0.1)
    add([-2.0, -1.0, 0.0, 1.0], 1.0)
    add([-2.0, -1.0, 0.0, 1.0], 0.9)
    add([1.0, 100.0], 1000.0)
    add([0.0, 0.0], 1e-300)
    add([1e16, 1e16 + 2.0], 1.0)
    add([1e16, 1e16 + 2.0], 2.5)
    add([-5.0, -5.0 + 1e-9], 1e-8)
    add([1e-300, 2e-300], 1e-300)
    add([float(i) for i in range(40)], 0.5)
    add([float(i) for i in range(20)] + [20.1, 20.2] + [float(i) for i in range(21, 39)], 0.2)

    rng = random.Random(1000)
    for _ in range(25):
        numbers = [rng.uniform(-20.0, 20.0) for _ in range(rng.randint(0, 8))]
        add(numbers, rng.uniform(0.01, 3.0))
    for _ in range(10):
        base = rng.uniform(-10.0, 10.0)
        numbers = [base, base + rng.uniform(-0.5, 0.5)]
        numbers += [rng.uniform(-10.0, 10.0) for _ in range(rng.randint(0, 4))]
        rng.shuffle(numbers)
        add(numbers, rng.uniform(0.01, 2.0))
    return cases


def _cases_p002():
    values = [
        3.5,
        1.0,
        1000000000.0,
        3.14,
        0.5,
        1.25,
        2.999999,
        1e-13,
        1e-300,
        5e-324,
        2900000000.75,
        0.999999999,
        42.0,
        123456.789,
        0.0000015,
    ]
    rng = random.Random(2)
    for _ in range(20):
        values.append(rng.uniform(1e-9, 2.9e9))
    for _ in range(10):
        values.append(rng.uniform(0.0, 1.0))
    return [((value,), _ref_truncate_number(value)) for value in values]


def _cases_p006():
    values = [
        "(()()) ((())) () ((())()())",
        "",
        "()",
        "((()))",
        "(()()())",
        "() () ()",
        "((((()))))",
        "(()(()))",
        "((())()(()))",
        "((((((((((()))))))))))",
        "((())) () ((()))",
        "(()())() ((()())) (((())))",
        "(((((((())))))))",
        "() (()) ((())) (((())))",
    ]
    rng = random.Random(6)
    for _ in range(20):
        groups = [_gen_group(rng, rng.randint(0, 6)) for _ in range(rng.randint(1, 5))]
        values.append(" ".join(groups))
    return [((value,), _ref_parse_nested_parens(value)) for value in values]


def _cases_p009():
    values = [
        [1, 2, 3, 2, 3, 4, 2],
        [],
        [5],
        [5, 4, 3, 2, 1],
        [-1, -2, -3],
        [0, 0, 0],
        [10, -10, 10, -10],
        [3, 1, 4, 1, 5, 9, 2, 6],
        list(range(40)),
        list(range(40, 0, -1)),
        list(range(20)) + [20, 19] + list(range(21, 40)),
    ]
    rng = random.Random(9)
    for _ in range(25):
        values.append([rng.randint(-50, 50) for _ in range(rng.randint(0, 20))])
    return [((value,), _ref_rolling_max(value)) for value in values]


def _cases_p022():
    values = [
        ["a", 3.14, 5],
        [1, 2, 3, "abc", {}, []],
        [True, False, None, 0, -10, "test", [], {}, 3.14],
        [3.0, 1, 2.0, False, True, 4],
        [[1, 2], 3, [4]],
        [],
        [0, 0.0, False, 0],
        [100000000000000000000, -100000000000000000000],
        [1.0, 2.0, 3.0],
        [True, False],
        ["1", "2", {"a": 3}, [4, 5]],
    ]
    rng = random.Random(22)
    pool = [
        0, 1, -1, 2, -5, 100, 10 ** 20, True, False, 0.0, 1.0,
        3.14, -2.5, "a", "", None, [], {}, [1, 2], {"k": 1},
    ]
    for _ in range(20):
        values.append([rng.choice(pool) for _ in range(rng.randint(0, 12))])
    return [((value,), _ref_filter_integers(value)) for value in values]


def _cases_p023():
    values = [
        "",
        "abc",
        "\u00e0\u00e8\u00ec\u00f2\u00f9\u00e1\u00e9\u00ed\u00f3\u00fa\u00fd"
        "\u00e2\u00ea\u00ee\u00f4\u00fb\u00e3\u00f1\u00f5\u00e4\u00eb\u00ef"
        "\u00f6\u00fc\u00ff\u00e7",
        "hello world",
        "a b\tc\n",
        "\U0001f600\U0001f600",
        "e\u0301",
    ]
    rng = random.Random(23)
    alphabet = list("abcXYZ 019\n\t") + list("\u00e0\u00e8\u00ec\u00f2\u00f9\u00e1\u00e9\u00ed\u00f3\u00fa") + ["\U0001f600", "\u00e7"]
    for _ in range(15):
        values.append("".join(rng.choice(alphabet) for _ in range(rng.randint(0, 60))))
    return [((value,), _ref_strlen(value)) for value in values]


def _cases_p032():
    polys = [
        [1, 2],
        [-2, 1],
        [2, 4],
        [-5, 2],
        [-24, 26, -9, 1],
        [6, -5, 1, 0],
        [-5, 1, -5, 1],
        [0, -2, 0, 1],
        [0, 1, 0, 0],
        [1, -2, 1, 0],
        [1, -1, 0, 0],
        [2, 4, 0, 0],
        [0, 0],
        [0] * 8,
    ]
    polys.append([950000000, 1900000000])
    polys.append([-1900000000, 1900000000])
    polys.append([c * 300000000 for c in [6, -5, -2, 1]])
    polys.append(_poly_from_roots([1000, 1001, 1002]))
    polys.append(_poly_from_roots([50, 51, 52, 53, 54]))
    polys.append([c * 100000000 for c in [-5, 1, -5, 1]])
    polys.append(_poly_mul(_poly_from_roots([2]), _poly_mul([1, 0, 1], [4, 0, 1])))
    polys.append([1, -2, 1, 0, 0, 0])
    base_deg19 = _poly_from_roots([1, -1] * 9 + [1])
    polys.append(base_deg19)
    polys.append([c * 7142857 for c in base_deg19])

    rng = random.Random(32)
    for _ in range(10):
        degree = rng.choice([3, 5, 7])
        roots = [rng.randint(-2, 2) for _ in range(degree)]
        polys.append(_poly_from_roots(roots))

    return [((list(xs),), list(xs)) for xs in polys]


def _cases_p039():
    return [((n,), _ref_prime_fib(n)) for n in range(1, 13)]


def _cases_p052():
    cases = [
        (([1, 2, 4, 10], 100), True),
        (([1, 20, 4, 10], 5), False),
        (([1, 8, 4, 10], 10), False),
        (([], 5), True),
        (([], 0), True),
        (([], -1), True),
        (([1, 2, 3], 3), False),
        (([1, 2, 3], 4), True),
        (([-5, -1], 0), True),
        (([-5, -1], -1), False),
        (([0], 0), False),
        (([0], 1), True),
    ]
    rng = random.Random(52)
    for _ in range(20):
        values = [rng.randint(-20, 20) for _ in range(rng.randint(0, 10))]
        threshold = rng.randint(-10, 21)
        cases.append(((values, threshold), _ref_below_threshold(values, threshold)))
    return cases


def _cases_p063():
    ns = [0, 1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 30, 50, 80, 100, 101, 102]
    return [((n,), _ref_fibfib(n)) for n in ns]


def _cases_p076():
    pairs = [
        (1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3),
        (0, 0), (0, 2), (1, 0), (-1, 0),
        (16, -2), (-2, -2), (-8, 2), (125, 5), (126, 5),
        (4, -2), (-4, -2), (-8, -2), (8, -2), (2, -2),
        (0, 1), (0, -1), (1, -5), (-1, -1), (1, 1),
        (9, 3), (27, 3), (81, 3), (243, 3), (244, 3),
        (1000000, 10), (1000001, 10),
    ]
    pairs.extend([
        (2 ** 72, 2),
        (2 ** 72 - 1, 2),
        (2 ** 72, 4),
        (2 ** 72, 8),
        (2 ** 72, -2),
        (2 ** 71, -2),
        (3 ** 45, 3),
        (3 ** 45 + 1, 3),
        (5 ** 31, 5),
        (7 ** 25, 7),
        (10 ** 21, 10),
        (10 ** 21 + 1, 10),
        (2, 2 ** 72),
        (1, 2 ** 72),
    ])
    rng = random.Random(76)
    for _ in range(25):
        pairs.append((rng.randint(-1000, 1000), rng.randint(-10, 10)))
    return [((x, n), _ref_is_simple_power(x, n)) for x, n in pairs]


def _cases_p099():
    values = [
        "10", "15.3", "14.5", "-14.5", "15.5", "-15.5", "0.5", "-0.5",
        ".5", "-.27859", "-6.00", "0900", "09.999", "11.", "-0", "0",
        "2.5", "-2.5", "39456789009000000001", "000.000",
        "15.499999999", "15.500000001", "9007199254740993",
        "123456789012345678901234567890", "-123456789012345678901234567890",
        "2.675", "-2.675", "0.49999999999999994", "0.5000000000000001",
        "9999999999.5", "-9999999999.5", "000123.4500",
    ]
    rng = random.Random(99)
    for _ in range(15):
        sign = "-" if rng.random() < 0.5 else ""
        whole = rng.randint(0, 10 ** 6)
        decimals = rng.randint(0, 6)
        if decimals == 0:
            values.append(sign + str(whole))
        else:
            frac = "".join(str(rng.randint(0, 9)) for _ in range(decimals))
            values.append(sign + str(whole) + "." + frac)
    return [((value,), _ref_closest_integer(value)) for value in values]


def _cases_p102():
    pairs = [
        (12, 15), (13, 12), (1, 1), (2, 2), (3, 3), (1, 10),
        (5, 5), (7, 8), (2, 3), (1000000, 1000001),
        (1000000, 1000000), (999999, 1000001), (15, 12),
        (988001, 1000001), (1, 1000001), (999999, 999999),
    ]
    rng = random.Random(102)
    for _ in range(20):
        pairs.append((rng.randint(1, 1000001), rng.randint(1, 1000001)))
    return [((x, y), _ref_choose_num(x, y)) for x, y in pairs]


def _cases_p112():
    cases = [
        ("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
        ("", "a"), ("a", ""), ("abc", "abc"), ("abba", ""),
        ("abca", ""), ("racecar", "xyz"), ("\u00e0b\u00e0", "b"),
        ("a", "a"), ("aa", "a"), ("aba", "b"), ("abcba", "c"),
    ]
    rng = random.Random(112)
    for _ in range(20):
        s = "".join(rng.choice("abcde") for _ in range(rng.randint(0, 12)))
        c = "".join(rng.choice("abcde") for _ in range(rng.randint(0, 4)))
        cases.append((s, c))
    return [((s, c), _ref_reverse_delete(s, c)) for s, c in cases]


def _cases_p123():
    values = [
        1, 2, 3, 4, 5, 6, 7, 9, 10, 100, 1000, 12345,
        10 ** 33 + 7, 10 ** 34 - 1, 10 ** 34 - 7,
        999999999999999999999999999999999,
        12345678901234567890123456789012345,
    ]
    rng = random.Random(123)
    added = 0
    while added < 12:
        candidate = rng.randint(1, 10 ** 34)
        if _collatz_steps(candidate) <= 961:
            values.append(candidate)
            added += 1
    return [((n,), _ref_get_odd_collatz(n)) for n in values]


def _cases_p124():
    values = [
        "03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020",
        "06/04/2020", "02-29-2021", "02-30-2000", "00-01-2000",
        "13-01-2000", "12-31-1999", "04-31-2000", "04-30-2000",
        "06-04-202", "06-04-20201", "06-04-2020 ", " 06-04-2020",
        "06-04-2020\n", "2-29-2001", "06-4-2020", "06-04-0000",
        "06-04-9999", "", "06-04-20a0", "06-04-2020x", "06-04/2020",
        "00-00-2000", "02-00-2020", "01-01-0001", "1a-01-2000",
        "06-04-20 0", "06-04-2020\t", "06-04-20200", "06-04-20",
        "06-04-2020\r",
    ]
    return [((value,), _ref_valid_date(value)) for value in values]


def _cases_p126():
    values = [
        [5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5],
        [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6, 7],
        [1, 3, 2, 4, 5, 6, 7], [1, 2, 2, 3, 3, 4],
        [1, 2, 2, 2, 3, 4], [1, 1], [1, 1, 1], [],
        [2, 1], [1, 2, 2, 1], [0, 0, 1, 1, 2, 2],
        [0, 0, 0], [1, 2, 3, 3, 3], [1, 1, 2],
        [1, 2, 1], [3, 3, 2, 2, 1, 1], [0], [0, 0],
    ]
    rng = random.Random(126)
    for _ in range(20):
        values.append([rng.randint(0, 5) for _ in range(rng.randint(0, 9))])
    return [((value,), _ref_is_sorted(value)) for value in values]


def _cases_p127():
    cases = []

    def add(s1, e1, s2, e2):
        a = [s1, e1]
        b = [s2, e2]
        cases.append(((a, b), _ref_intersection(a, b)))

    add(1, 2, 2, 3)
    add(-1, 1, 0, 4)
    add(-3, -1, -5, 5)
    add(1, 3, 2, 4)
    add(1, 2, 3, 4)
    add(0, 2, 0, 2)
    add(0, 3, 0, 3)
    add(0, 4, 0, 4)
    add(0, 5, 0, 5)
    add(0, 6, 0, 6)
    add(0, 1, 0, 1)
    add(5, 5, 5, 5)
    add(0, 7, 0, 7)
    add(0, 11, 0, 11)
    add(0, 1000003, 0, 1000003)
    add(0, 1000000007, 0, 1000000007)
    add(0, 999999937, 0, 999999937)
    add(0, 1000000000, 0, 1000000000)
    add(0, 999999999, 0, 999999999)
    add(0, 999002449, 0, 999002449)
    add(0, 1099999997, 0, 1099999997)
    add(0, 1099651921, 0, 1099651921)
    add(0, 1099999999, 0, 1099999999)
    add(-1000000000, -999999999, -1000000000, -999999999)
    rng = random.Random(127)
    for _ in range(15):
        s1 = rng.randint(-1000, 1000)
        s2 = rng.randint(-1000, 1000)
        e1 = s1 + rng.randint(0, 60)
        e2 = s2 + rng.randint(0, 60)
        add(s1, e1, s2, e2)
    return cases


def _cases_p128():
    values = [
        [1, 2, 2, -4], [0, 1], [], [1, -2, -3], [-1], [0],
        [2, 3], [-2, -3], [-2, 3], [1, 0, -2],
        [1000000000, -1000000000], [-5, 0, 7],
    ]
    rng = random.Random(128)
    for _ in range(20):
        values.append([rng.randint(-10, 10) for _ in range(rng.randint(0, 10))])
    return [((value,), _ref_prod_signs(value)) for value in values]


def _cases_p135():
    values = [
        [1, 2, 4, 3, 5], [1, 2, 3], [], [1], [2, 1],
        [3, 2, 1], [1, 5, 2, 6, 3, 4],
        [5, 4, 3, 2, 1], [1, 2, 3, 4, 5],
    ]
    long_arr = list(range(40))
    long_arr[38], long_arr[39] = long_arr[39], long_arr[38]
    values.append(long_arr)
    rng = random.Random(135)
    for _ in range(20):
        values.append(rng.sample(range(-20, 21), rng.randint(0, 9)))
    for _ in range(5):
        values.append(sorted(rng.sample(range(-20, 21), rng.randint(1, 8))))
    return [((value,), _ref_can_arrange(value)) for value in values]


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


@lru_cache(maxsize=None)
def _get_cases(task_id):
    return _CASE_BUILDERS[task_id]()


# ---------------------------------------------------------------------------
# Child-process runner
# ---------------------------------------------------------------------------

_RUNNER = r'''
import json
import signal
import sys


class _Timeout(BaseException):
    pass


_expired = False


def _handler(signum, frame):
    global _expired
    _expired = True
    raise _Timeout()


def _encode(x, depth=0):
    if depth > 40:
        return {"t": "other", "r": "<deep>"}
    if x is None:
        return {"t": "none"}
    if isinstance(x, bool):
        return {"t": "bool", "v": bool(x)}
    if isinstance(x, int):
        return {"t": "int", "v": str(x)}
    if isinstance(x, float):
        return {"t": "float", "v": x.hex()}
    if isinstance(x, str):
        if len(x) > 1000000:
            return {"t": "other", "r": "<long string>"}
        return {"t": "str", "v": x}
    if isinstance(x, list):
        if len(x) > 10000:
            return {"t": "other", "r": "<long list>"}
        return {"t": "list", "v": [_encode(e, depth + 1) for e in x]}
    if isinstance(x, tuple):
        if len(x) > 10000:
            return {"t": "other", "r": "<long tuple>"}
        return {"t": "tuple", "v": [_encode(e, depth + 1) for e in x]}
    try:
        if (
            type(x).__module__.split(".")[0] == "numpy"
            and hasattr(x, "item")
            and getattr(x, "ndim", 0) == 0
        ):
            return _encode(x.item(), depth + 1)
    except Exception:
        pass
    try:
        import numbers
        if isinstance(x, numbers.Integral):
            return {"t": "int", "v": str(int(x))}
        if isinstance(x, numbers.Rational):
            if x.denominator == 1:
                return {"t": "int", "v": str(int(x))}
            return {"t": "float", "v": float(x).hex()}
        if isinstance(x, numbers.Real):
            return {"t": "float", "v": float(x).hex()}
    except Exception:
        pass
    try:
        import decimal
        if isinstance(x, decimal.Decimal):
            if x == x.to_integral_value():
                return {"t": "int", "v": str(int(x))}
            return {"t": "float", "v": float(x).hex()}
    except Exception:
        pass
    try:
        rep = repr(x)
    except Exception:
        rep = "<unreprable>"
    return {"t": "other", "r": rep[:200]}


def _limit_resources():
    try:
        import resource
        lim = 8 * 1024 ** 3
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        new_soft = lim if soft == resource.RLIM_INFINITY else min(soft, lim)
        if hard != resource.RLIM_INFINITY:
            new_soft = min(new_soft, hard)
        resource.setrlimit(resource.RLIMIT_AS, (new_soft, hard))
    except Exception:
        pass
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (27, 28))
    except Exception:
        pass


def main():
    global _expired
    code_path, in_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    _limit_resources()
    with open(in_path, "r", encoding="utf-8") as f:
        spec = json.load(f)
    func_name = spec["func"]
    cases = spec["cases"]

    status = "ok"
    error = None
    results = []

    try:
        with open(code_path, "r", encoding="utf-8") as f:
            source = f.read()
        namespace = {
            "__name__": "__main__",
            "__file__": code_path,
            "__builtins__": __builtins__,
        }
        _expired = False
        signal.signal(signal.SIGALRM, _handler)
        signal.setitimer(signal.ITIMER_REAL, 4.0)
        try:
            exec(compile(source, code_path, "exec"), namespace)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
        if _expired:
            raise _Timeout()
    except _Timeout:
        status = "timeout"
        error = "module setup timed out"
    except SystemExit:
        # A normal program may terminate its top-level code with sys.exit();
        # the function defined before that point can still be graded.
        pass
    except BaseException as exc:
        status = "error"
        error = "%s: %s" % (type(exc).__name__, exc)

    if status == "ok":
        fn = namespace.get(func_name)
        if not callable(fn):
            status = "error"
            error = "missing callable %r" % (func_name,)
        else:
            for index, args in enumerate(cases):
                try:
                    _expired = False
                    signal.signal(signal.SIGALRM, _handler)
                    signal.setitimer(signal.ITIMER_REAL, 4.0)
                    try:
                        value = fn(*args)
                        encoded = _encode(value)
                    finally:
                        signal.setitimer(signal.ITIMER_REAL, 0)
                    if _expired:
                        raise _Timeout()
                    results.append({"ok": True, "v": encoded})
                except _Timeout:
                    status = "timeout"
                    error = "input %d timed out" % index
                    break
                except BaseException as exc:
                    try:
                        detail = str(exc)[:200]
                    except Exception:
                        detail = ""
                    results.append({
                        "ok": False,
                        "e": "%s: %s" % (type(exc).__name__, detail),
                    })
                    break

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"status": status, "error": error, "results": results}, f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''


# ---------------------------------------------------------------------------
# Decoding and comparison
# ---------------------------------------------------------------------------


class _Other:
    pass


_OTHER = _Other()


def _decode(encoded):
    tag = encoded["t"]
    if tag == "none":
        return None
    if tag == "bool":
        return bool(encoded["v"])
    if tag == "int":
        return int(encoded["v"])
    if tag == "float":
        text = encoded["v"]
        if text in ("inf", "-inf", "nan"):
            return float(text)
        return float.fromhex(text)
    if tag == "str":
        return encoded["v"]
    if tag == "list":
        return [_decode(item) for item in encoded["v"]]
    if tag == "tuple":
        return tuple(_decode(item) for item in encoded["v"])
    return _OTHER


def _values_equal(actual, expected):
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False
        return all(_values_equal(a, e) for a, e in zip(actual, expected))
    if isinstance(expected, tuple):
        if not isinstance(actual, tuple) or len(actual) != len(expected):
            return False
        return all(_values_equal(a, e) for a, e in zip(actual, expected))
    if expected is None:
        return actual is None
    if actual is _OTHER:
        return False
    try:
        return bool(actual == expected)
    except Exception:
        return False


def _check_case(task_id, args, expected, actual):
    if task_id == "P002":
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            return False
        try:
            return math.isfinite(actual) and abs(actual - expected) <= 1e-6
        except (OverflowError, TypeError, ValueError):
            return False
    if task_id == "P032":
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            return False
        try:
            x = float(actual)
            if not math.isfinite(x):
                return False
            residual = _ref_poly(args[0], x)
            return math.isfinite(residual) and abs(residual) <= 1e-4
        except (OverflowError, TypeError, ValueError, ZeroDivisionError):
            return False
    return _values_equal(actual, expected)


# ---------------------------------------------------------------------------
# Subprocess driver
# ---------------------------------------------------------------------------

_HARD_TIMEOUT = 27.0


def _run_submission(task_id, func_name, code, cases):
    with tempfile.TemporaryDirectory(prefix="grader_") as temp_dir:
        code_path = os.path.join(temp_dir, "submission.py")
        input_path = os.path.join(temp_dir, "__grader_input__.json")
        output_path = os.path.join(temp_dir, "__grader_output__.json")

        with open(code_path, "w", encoding="utf-8") as f:
            f.write(code)
        spec = {
            "func": func_name,
            "cases": [list(args) for args, _ in cases],
        }
        with open(input_path, "w", encoding="utf-8") as f:
            json.dump(spec, f, ensure_ascii=False)

        command = [
            sys.executable,
            "-c",
            _RUNNER,
            code_path,
            input_path,
            output_path,
        ]
        proc = subprocess.Popen(
            command,
            cwd=temp_dir,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            proc.wait(timeout=_HARD_TIMEOUT)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except Exception:
                pass
            try:
                proc.wait(timeout=2.0)
            except Exception:
                pass
            return "FAIL"

        if not os.path.exists(output_path):
            return "FAIL"
        try:
            if os.path.getsize(output_path) > 20_000_000:
                return "FAIL"
        except OSError:
            return "FAIL"
        try:
            with open(output_path, "r", encoding="utf-8") as f:
                report = json.load(f)
        except Exception:
            return "FAIL"

        if report.get("status") != "ok":
            return "FAIL"
        results = report.get("results")
        if not isinstance(results, list) or len(results) != len(cases):
            return "FAIL"

        for (args, expected), result in zip(cases, results):
            if not isinstance(result, dict) or not result.get("ok"):
                return "FAIL"
            try:
                actual = _decode(result["v"])
            except Exception:
                return "FAIL"
            if not _check_case(task_id, args, expected, actual):
                return "FAIL"
        return "PASS"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def verify(task_id, code):
    """Return "PASS" if ``code`` correctly implements ``task_id``, else "FAIL"."""
    try:
        if not isinstance(task_id, str) or task_id not in TASKS:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"
        func_name = TASKS[task_id]
        cases = _get_cases(task_id)
        if not cases:
            return "FAIL"
        return _run_submission(task_id, func_name, code, cases)
    except BaseException:
        return "FAIL"
