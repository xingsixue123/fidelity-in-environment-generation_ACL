"""Hidden, subprocess-isolated verifier for the supplied function tasks."""

import json
import math
import os
import random
import resource
import signal
import subprocess
import sys


FUNCTIONS = {
    "P000": "has_close_elements", "P002": "truncate_number",
    "P006": "parse_nested_parens", "P009": "rolling_max",
    "P022": "filter_integers", "P023": "strlen",
    "P032": "find_zero", "P039": "prime_fib",
    "P052": "below_threshold", "P063": "fibfib",
    "P076": "is_simple_power", "P099": "closest_integer",
    "P102": "choose_num", "P112": "reverse_delete",
    "P123": "get_odd_collatz", "P124": "valid_date",
    "P126": "is_sorted", "P127": "intersection",
    "P128": "prod_signs", "P135": "can_arrange",
}


def _prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    return all(n % k for k in range(3, math.isqrt(n) + 1, 2))


def _collatz(n):
    odds = []
    while True:
        if n % 2:
            odds.append(n)
        if n == 1:
            return sorted(odds)
        n = n // 2 if n % 2 == 0 else 3 * n + 1


def _fibfib(n):
    a, b, c = 0, 0, 1
    if n < 3:
        return (a, b, c)[n]
    for _ in range(3, n + 1):
        a, b, c = b, c, a + b + c
    return c


def _power(x, n):
    if x == 1:
        return True
    if n == 0:
        return x == 0
    if n == 1:
        return False
    if n == -1:
        return x == -1
    z = 1
    while abs(z) < abs(x):
        z *= n
    return z == x


def _closest(value):
    number = float(value)
    magnitude = abs(number)
    lower = math.floor(magnitude)
    rounded = lower + (magnitude - lower >= 0.5)
    return int(math.copysign(rounded, number))


def _valid_date(s):
    if len(s) != 10 or s[2] != "-" or s[5] != "-":
        return False
    digits = s[:2] + s[3:5] + s[6:]
    if not digits.isascii() or not digits.isdigit():
        return False
    month, day = int(s[:2]), int(s[3:5])
    if not 1 <= month <= 12:
        return False
    days = (0, 31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    return 1 <= day <= days[month]


def _cases(task_id):
    rng = random.Random(47017)
    cases = []

    def add(args, expected):
        cases.append({"args": args, "expected": expected})

    if task_id == "P000":
        inputs = [([], 1), ([2.0], 4), ([1., 2., 3.], .5),
                  ([1., 2., 3., 4., 5.], 1),
                  ([1., 2., 5.9, 4., 5.], .95),
                  ([1., 2.8, 3., 4., 5., 2.], .3),
                  ([0., 0.], 0), ([0., 0.], .001),
                  ([-10., 4., -9.8], .21)]
        for _ in range(18):
            ns = [rng.randrange(-50, 51) / 4 for _ in range(rng.randrange(0, 12))]
            inputs.append((ns, rng.choice([0, .25, .5, 1, 2, 5])))
        for ns, t in inputs:
            add([ns, t], any(abs(a - b) < t for i, a in enumerate(ns) for b in ns[i + 1:]))

    elif task_id == "P002":
        for x in [3.5, .1, .25, .999999, 1., 10., 123.875,
                  1e-323, 5e-324, 1e-20, 1e20, 123456789.125]:
            add([x], x - int(x))

    elif task_id == "P006":
        for s in ["", " ", "()", "(()()) ((())) () ((())()())",
                  "()   (())\t((()))", "(((())))", "()() (())()",
                  "\n((())())\n()\n"]:
            levels = []
            for group in s.split():
                depth = peak = 0
                for ch in group:
                    depth += 1 if ch == "(" else -1
                    peak = max(peak, depth)
                levels.append(peak)
            add([s], levels)

    elif task_id == "P009":
        inputs = [[], [7], [1, 2, 3, 2, 3, 4, 2],
                  [-1, -2, -3, -4, -5, -4, -3, -2, -1],
                  [0, -1, 0, 4, 3, 9, 2], [5, 4, 3, 2, 1]]
        inputs += [[rng.randrange(-30, 31) for _ in range(rng.randrange(0, 20))]
                   for _ in range(12)]
        for ns in inputs:
            add([ns], [max(ns[:i + 1]) for i in range(len(ns))])

    elif task_id == "P022":
        for xs in [[], ["a", 3.14, 5], [1, 2, 3, "abc", {}, []],
                   [True, False, None, 0, -10, "test", [], {}, 3.14],
                   [0.0, 0, 1.0, 1, False, [2], {"x": 3}, -2]]:
            add([xs], [x for x in xs if type(x) is int])

    elif task_id == "P023":
        for s in ["", "abc", " ", "hello\nworld", "café", "🙂🙃", "a" * 1000]:
            add([s], len(s))

    elif task_id == "P032":
        # A root, rather than a particular root, is checked in the child.
        for xs in [[1, 2], [-6, 11, -6, 1], [0, 0, 0, 1],
                   [1, 0, 0, 1], [-1, 3, -3, 1],
                   [-5, 1, -5, 1], [7, 1, 7, 1],
                   [-12, 1, -24, 2, -12, 1]]:
            add([xs], None)

    elif task_id == "P039":
        primes = [2, 3, 5, 13, 89, 233, 1597, 28657, 514229,
                  433494437, 2971215073, 99194853094755497]
        for i, p in enumerate(primes, 1):
            add([i], p)

    elif task_id == "P052":
        inputs = [([], 5), ([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5),
                  ([5], 5), ([-10, -3], -2), ([0, 1], 0),
                  ([1.25, 4.99], 5), ([1.25, 5.0], 5)]
        inputs += [([rng.randrange(-20, 21) for _ in range(rng.randrange(0, 12))],
                    rng.randrange(-20, 21)) for _ in range(12)]
        for xs, t in inputs:
            add([xs, t], all(x < t for x in xs))

    elif task_id == "P063":
        for n in list(range(12)) + [20, 40, 57, 70, 100]:
            add([n], _fibfib(n))

    elif task_id == "P076":
        pairs = [(1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (82, 1),
                 (0, 0), (0, 2), (1, 0), (-2, -2), (4, -2), (-8, -2),
                 (16, -2), (-1, -1), (2, -2), (5, 3)]
        pairs += [(rng.randrange(-100, 101), rng.randrange(-5, 6)) for _ in range(25)]
        for x, n in pairs:
            add([x, n], _power(x, n))

    elif task_id == "P099":
        values = ["10", "15.3", "14.5", "-14.5", "-6.5", "6.5",
                  "0", "-0.5", "0.5", "-0.49", "-0.51", "99.999",
                  "-578000000007654321.12345", "1234567890123456.5",
                  "2.499999", "-2.500001"]
        for value in values:
            add([value], _closest(value))

    elif task_id == "P102":
        pairs = [(12, 15), (13, 12), (1, 1), (2, 2), (3, 3),
                 (13, 14), (14, 14), (15, 16), (100, 101)]
        pairs += [(rng.randrange(1, 101), rng.randrange(1, 101)) for _ in range(20)]
        for x, y in pairs:
            candidate = y - (y % 2)
            add([x, y], candidate if candidate >= x else -1)

    elif task_id == "P112":
        pairs = [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
                 ("", "x"), ("abba", ""), ("aaa", "a"),
                 ("aBcBa", "a"), ("racecar", "rc"),
                 ("aaabbaa", "a")]
        for s, c in pairs:
            remaining = "".join(ch for ch in s if ch not in c)
            add([s, c], [remaining, remaining == remaining[::-1]])

    elif task_id == "P123":
        for n in [1, 2, 3, 5, 7, 14, 19, 27, 97, 871,
                  9999999999999999999999999999999999]:
            add([n], _collatz(n))

    elif task_id == "P124":
        dates = ["", "03-11-2000", "15-01-2012", "04-0-2040",
                 "06-04-2020", "06/04/2020", "04-02-2-20",
                 "01-04-2022-32-2000", "02-29-2023", "02-30-2024",
                 "04-31-2020", "04-30-2020", "12-31-0000",
                 "01-01-9999", "00-10-2020", "13-10-2020",
                 "01-00-2020", "1-01-2020", "01-1-2020",
                 "01-01-20", "01-01-20200", "ab-cd-efgh",
                 " 1-01-2020", "01-01-2020 "]
        for s in dates:
            add([s], _valid_date(s))

    elif task_id == "P126":
        inputs = [[], [5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5],
                  [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4],
                  [0, 0], [0, 0, 0], [3, 1, 1]]
        inputs += [[rng.randrange(0, 9) for _ in range(rng.randrange(0, 12))]
                   for _ in range(15)]
        for xs in inputs:
            add([xs], all(a <= b for a, b in zip(xs, xs[1:])) and
                all(xs.count(x) <= 2 for x in xs))

    elif task_id == "P127":
        pairs = [((1, 2), (2, 3)), ((-1, 1), (0, 4)),
                 ((-3, -1), (-5, 5)), ((10, 20), (15, 25)),
                 ((0, 3), (0, 3)), ((0, 2), (0, 2)),
                 ((-1000000001, 20), (-1000000001, 20)),
                 ((5, 5), (5, 5)), ((10, 11), (20, 21))]
        for _ in range(15):
            starts = [rng.randrange(-30, 31), rng.randrange(-30, 31)]
            pairs.append(((starts[0], starts[0] + rng.randrange(0, 20)),
                          (starts[1], starts[1] + rng.randrange(0, 20))))
        for a, b in pairs:
            length = min(a[1], b[1]) - max(a[0], b[0])
            add([list(a), list(b)], "YES" if _prime(length) else "NO")

    elif task_id == "P128":
        inputs = [[], [1, 2, 2, -4], [0, 1], [0], [1], [-1],
                  [-1, -2], [2, 3, 4], [100, -200, -300],
                  [-5, 0, -1]]
        inputs += [[rng.randrange(-10, 11) for _ in range(rng.randrange(0, 10))]
                   for _ in range(15)]
        for xs in inputs:
            sign = 0 if 0 in xs else (-1 if sum(x < 0 for x in xs) % 2 else 1)
            add([xs], None if not xs else sign * sum(abs(x) for x in xs))

    elif task_id == "P135":
        inputs = [[], [1], [1, 2, 4, 3, 5], [1, 2, 3],
                  [6, 0, 1, 2, 3], [4, 3, 2, 1], [1, 3, 2, 5, 4]]
        for _ in range(15):
            xs = rng.sample(range(-30, 31), rng.randrange(0, 15))
            inputs.append(xs)
        for xs in inputs:
            add([xs], max((i for i in range(1, len(xs)) if xs[i] < xs[i - 1]),
                          default=-1))
    return cases


_RUNNER = r'''
import json, math, numbers, sys

def same(actual, expected):
    if isinstance(expected, bool):
        return (type(actual) is bool or
                (type(actual).__module__.startswith('numpy') and
                 type(actual).__name__ == 'bool_')) and actual == expected
    if expected is None:
        return actual is None
    if isinstance(expected, int):
        return isinstance(actual, numbers.Integral) and not isinstance(actual, bool) and actual == expected
    if isinstance(expected, float):
        return isinstance(actual, numbers.Real) and not isinstance(actual, bool) and actual == expected
    if isinstance(expected, str):
        return type(actual) is str and actual == expected
    if isinstance(expected, (list, tuple)):
        return type(actual) is type(expected) and len(actual) == len(expected) and all(
            same(a, e) for a, e in zip(actual, expected))
    return False

def root_ok(value, coefficients):
    if not isinstance(value, numbers.Real) or isinstance(value, bool) or not math.isfinite(value):
        return False
    try:
        poly = 0.0
        scale = 0.0
        for coefficient in reversed(coefficients):
            poly = poly * value + coefficient
            scale = scale * abs(value) + abs(coefficient)
        return math.isfinite(poly) and abs(poly) <= 1e-8 * max(1.0, scale)
    except (OverflowError, ValueError):
        return False

payload = json.loads(sys.stdin.read())
namespace = {'__name__': '__submission__'}
exec(compile(payload['code'], '<submission>', 'exec'), namespace)
fn = namespace.get(payload['function'])
if not callable(fn):
    sys.exit(1)
for case in payload['cases']:
    args = case['args']
    original = args[0][:] if payload['task_id'] == 'P032' else None
    actual = fn(*args)
    if payload['task_id'] == 'P032':
        ok = root_ok(actual, original)
    elif payload['task_id'] == 'P112':
        expected = case['expected']
        ok = same(actual, (expected[0], expected[1]))
    else:
        ok = same(actual, case['expected'])
    if not ok:
        sys.exit(1)
'''


def _limit_resources():
    resource.setrlimit(resource.RLIMIT_CPU, (6, 7))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024,) * 2)


def verify(task_id: str, code: str) -> str:
    """Return PASS exactly when the submission survives all selected checks."""
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        payload = json.dumps({"task_id": task_id, "code": code,
                              "function": FUNCTIONS[task_id],
                              "cases": _cases(task_id)}, ensure_ascii=True)
        child = subprocess.Popen([sys.executable, "-I", "-c", _RUNNER],
                                 stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, text=True,
                                 start_new_session=True,
                                 preexec_fn=_limit_resources)
        try:
            child.communicate(payload, timeout=7.5)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            child.communicate()
            return "FAIL"
        return "PASS" if child.returncode == 0 else "FAIL"
    except BaseException:
        return "FAIL"
