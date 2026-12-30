"""Subprocess-based grader for the supplied function tasks."""

import json
import math
import random
import re
import subprocess
import sys


FUNCTIONS = {
    "P000": "has_close_elements", "P002": "truncate_number",
    "P006": "parse_nested_parens", "P009": "rolling_max",
    "P022": "filter_integers", "P023": "strlen", "P032": "find_zero",
    "P039": "prime_fib", "P052": "below_threshold", "P063": "fibfib",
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
    for d in range(3, math.isqrt(n) + 1, 2):
        if n % d == 0:
            return False
    return True


def _collatz(n):
    odds = []
    while True:
        if n % 2:
            odds.append(n)
        if n == 1:
            return sorted(odds)
        n = n // 2 if n % 2 == 0 else 3 * n + 1


def _valid_date(s):
    if re.fullmatch(r"[0-9]{2}-[0-9]{2}-[0-9]{4}", s) is None:
        return False
    month, day = int(s[:2]), int(s[3:5])
    if not 1 <= month <= 12:
        return False
    limit = 29 if month == 2 else 30 if month in (4, 6, 9, 11) else 31
    return 1 <= day <= limit


def _simple_power(x, n):
    if x == 1:
        return True
    if n == 0:
        return x == 0
    if n == 1:
        return False
    if n == -1:
        return x == -1
    p = n
    while abs(p) < abs(x):
        p *= n
    return p == x


PRIME_FIBS = [2, 3, 5, 13, 89, 233, 1597, 28657, 514229,
              433494437, 2971215073, 99194853094755497]


def _expected(task, args):
    if task == "P000":
        a, t = args
        return any(abs(a[i] - a[j]) < t for i in range(len(a)) for j in range(i))
    if task == "P002":
        return args[0] - math.floor(args[0])
    if task == "P006":
        out = []
        for group in args[0].split():
            level = maximum = 0
            for c in group:
                level += 1 if c == "(" else -1
                maximum = max(maximum, level)
            out.append(maximum)
        return out
    if task == "P009":
        maximum = None
        out = []
        for v in args[0]:
            maximum = v if maximum is None else max(maximum, v)
            out.append(maximum)
        return out
    if task == "P022":
        return [v for v in args[0] if type(v) is int]
    if task == "P023":
        return len(args[0])
    if task == "P032":
        return None  # Roots are checked through the polynomial residual in the child.
    if task == "P039":
        return PRIME_FIBS[args[0] - 1]
    if task == "P052":
        return all(v < args[1] for v in args[0])
    if task == "P063":
        n = args[0]
        a, b, c = 0, 0, 1
        if n < 3:
            return (a, b, c)[n]
        for _ in range(3, n + 1):
            a, b, c = b, c, a + b + c
        return c
    if task == "P076":
        return _simple_power(*args)
    if task == "P099":
        v = float(args[0])
        return (1 if v >= 0 else -1) * math.floor(abs(v) + 0.5)
    if task == "P102":
        x, y = args
        candidate = y if y % 2 == 0 else y - 1
        return candidate if candidate >= x else -1
    if task == "P112":
        s, c = args
        result = "".join(ch for ch in s if ch not in c)
        return [result, result == result[::-1]]
    if task == "P123":
        return _collatz(args[0])
    if task == "P124":
        return _valid_date(args[0])
    if task == "P126":
        a = args[0]
        return all(a[i] >= a[i - 1] and (i < 2 or a[i] != a[i - 2])
                   for i in range(1, len(a)))
    if task == "P127":
        a, b = args
        return "YES" if _prime(min(a[1], b[1]) - max(a[0], b[0])) else "NO"
    if task == "P128":
        a = args[0]
        if not a:
            return None
        sign = 1
        for v in a:
            if v == 0:
                sign = 0
            elif v < 0:
                sign *= -1
        return sign * sum(abs(v) for v in a)
    if task == "P135":
        a = args[0]
        return next((i for i in range(len(a) - 1, 0, -1) if a[i] < a[i - 1]), -1)
    raise ValueError(task)


def _arguments(task):
    rng = random.Random(97031)
    if task == "P000":
        cases = [([], .5), ([1.0], 1), ([1., 2., 3., 4., 5.], 1.),
                 ([1., 2., 5.9, 4., 5.], .95), ([1, 1], 0), ([1, 1], .01),
                 ([1., 2.8, 3., 4., 5., 2.], .3), ([-2, 4, -1.9], .2)]
        cases += [(a, t) for a in ([rng.uniform(-10, 10) for _ in range(8)] for _ in range(8))
                  for t in (.01, .5, 2.)]
    elif task == "P002":
        cases = [(x,) for x in (3.5, 1e-323, .0, .9999999999999999, 1.,
                               1.125, 999999.75, 1e15 + .5, 1e-10, 27.01)]
    elif task == "P006":
        cases = [(s,) for s in ("", " ", "()", "(())", "()()", "(()()) ((())) () ((())()())",
                               "  ()   ((()))  ", "((((()))))", "()(()) (()())")]
    elif task == "P009":
        cases = [(a,) for a in ([], [1], [-1, -2, -3, -4, -5, -4, -3, -2, -1],
                               [1, 2, 3, 2, 3, 4, 2], [5, 5, 5], [-10, 0, -1, 8])]
        cases += [([rng.randrange(-30, 31) for _ in range(20)],) for _ in range(5)]
    elif task == "P022":
        cases = [(a,) for a in ([], [True, False, None, 0, -10, "test", [], {}, 3.14],
                               ["a", 3.14, 5], [1, 2, 3, "abc", {}, []],
                               [False, True], [0, -1, 10, 1.0, "2", (3,)])]
    elif task == "P023":
        cases = [(s,) for s in ("", "abc", "a", "hello world", "🙂é", "a\n\tb", "x" * 1000)]
    elif task == "P032":
        cases = [(a,) for a in ([1, 2], [-6, 11, -6, 1], [0, 1], [5, -1],
                               [-8, 0, 0, 1], [8, 0, 0, 1], [2, -3],
                               [1, 0, 0, -1], [-27, 0, 0, 1],
                               [9450000, 9, -7, 3, 2, 8, 2, -4, -10, 6, 5, -1])]
    elif task == "P039":
        cases = [(n,) for n in range(1, 13)]
    elif task == "P052":
        cases = [(a, t) for a, t in (([], 5), ([1, 2, 4, 10], 100),
                                    ([1, 20, 4, 10], 5), ([5], 5), ([-3, -2], 0),
                                    ([0, 0], 1), ([1, 2, 3], 3))]
    elif task == "P063":
        cases = [(n,) for n in (0, 1, 2, 3, 4, 5, 8, 10, 20, 35, 57, 70)]
    elif task == "P076":
        cases = [(x, n) for x, n in ((1, 4), (2, 2), (8, 2), (3, 2), (3, 1),
                                     (82, 1), (0, 0), (1, 0), (0, 2), (-2, -2),
                                     (4, -2), (-8, -2), (8, -2), (-1, -1),
                                     (1, -1), (16, 2), (17, 2), (1, 1))]
    elif task == "P099":
        cases = [(s,) for s in ("10", "15.3", "14.5", "-14.5", "-6.5", "0", "-0.5",
                               "0.5", "-0.49", "2.4999", "-578000000007654321.12345",
                               "1e3", "-1e2", "99.99")]
    elif task == "P102":
        cases = [(x, y) for x, y in ((12, 15), (13, 12), (13, 13), (14, 14),
                                     (1, 1), (1, 2), (2, 2), (2, 3), (99, 100),
                                     (101, 99), (100, 200))]
    elif task == "P112":
        cases = [(s, c) for s, c in (("abcde", "ae"), ("abcdef", "b"),
                                    ("abcdedcba", "ab"), ("", "abc"),
                                    ("aaa", "a"), ("abBA", "b"),
                                    ("racecar", "x"), ("a b a", " "))]
    elif task == "P123":
        cases = [(n,) for n in (1, 2, 3, 5, 7, 14, 27, 97, 871,
                               9999999999999999999999999999999999)]
    elif task == "P124":
        cases = [(s,) for s in ("", "03-11-2000", "15-01-2012", "04-0-2040",
                               "06-04-2020", "06/04/2020", "04-02-2-20",
                               "01-04-2022-32-2000", "02-29-2023", "02-30-2024",
                               "00-01-2000", "12-00-2000", "04-31-2020",
                               "01-31-0000", "12-31-9999", "1-01-2000",
                               "01-1-2000", "01-01-20", "01-01-20200",
                               "aa-bb-cccc", "01-01--123")]
    elif task == "P126":
        cases = [(a,) for a in ([], [5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5],
                               [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4],
                               [0, 0], [0, 0, 1, 1], [2, 1], [3, 3, 2])]
    elif task == "P127":
        cases = [(a, b) for a, b in (((1, 2), (2, 3)), ((-1, 1), (0, 4)),
                                      ((-3, -1), (-5, 5)), ((10, 20), (15, 25)),
                                      ((0, 2), (0, 2)), ((0, 3), (1, 3)),
                                      ((1, 1), (2, 2)), ((-1000000001, 20), (-1000000001, 20)),
                                      ((0, 100), (200, 300)))]
    elif task == "P128":
        cases = [(a,) for a in ([], [1, 2, 2, -4], [0, 1], [0], [-1],
                               [-1, -2], [1, 2, 3], [-5, 0, -3], [100, -1, -2])]
    elif task == "P135":
        cases = [(a,) for a in ([], [1], [6, 0, 1, 2, 3], [1, 2, 4, 3, 5],
                               [1, 2, 3], [5, 4, 3, 2, 1], [2, 1, 3, 0], [-3, -2, -1])]
    else:
        raise ValueError(task)
    return [list(a) for a in cases]


_WORKER = r'''
import contextlib
import json
import math
import os
import signal
import sys

class TimedOut(Exception):
    pass

def timeout_handler(signum, frame):
    raise TimedOut()

signal.signal(signal.SIGALRM, timeout_handler)

def same(actual, expected):
    if expected is None:
        return actual is None
    if type(expected) is bool:
        return type(actual) is bool and actual == expected
    if type(expected) is int:
        return type(actual) is int and actual == expected
    if type(expected) is float:
        return type(actual) in (int, float) and actual == expected
    if type(expected) is str:
        return type(actual) is str and actual == expected
    if type(expected) is list:
        return type(actual) is list and len(actual) == len(expected) and all(
            same(a, b) for a, b in zip(actual, expected))
    return False

def root_ok(root, xs):
    if type(root) not in (int, float) or not math.isfinite(root):
        return False
    # The root may be any real zero. Use Horner evaluation and an absolute
    # tolerance suitable for float implementations of these integer polynomials.
    try:
        value = 0.0
        for coeff in reversed(xs):
            value = value * root + coeff
        return math.isfinite(value) and abs(value) <= 1e-4
    except (OverflowError, ValueError):
        return False

try:
    payload = json.load(sys.stdin)
    namespace = {'__name__': '__submission__'}
    with open(os.devnull, 'w') as null, contextlib.redirect_stdout(null), contextlib.redirect_stderr(null):
        signal.setitimer(signal.ITIMER_REAL, 4.0)
        exec(compile(payload['code'], '<submission>', 'exec'), namespace)
        signal.setitimer(signal.ITIMER_REAL, 0)
        fn = namespace.get(payload['function'])
        if not callable(fn):
            raise RuntimeError('missing function')
        for args, expected in payload['cases']:
            original = json.loads(json.dumps(args))
            signal.setitimer(signal.ITIMER_REAL, 4.0)
            result = fn(*args)
            signal.setitimer(signal.ITIMER_REAL, 0)
            if payload['task'] == 'P032':
                good = root_ok(result, original[0])
            elif payload['task'] == 'P112':
                good = type(result) is tuple and len(result) == 2 and same(list(result), expected)
            else:
                good = same(result, expected)
            if not good:
                raise RuntimeError('wrong result')
    sys.stdout.write('PASS')
except BaseException:
    sys.stdout.write('FAIL')
'''


def verify(task_id: str, code: str) -> str:
    """Return PASS only when the submission passes the task's hidden checks."""
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str) or len(code) > 1_000_000:
            return "FAIL"
        arguments = _arguments(task_id)
        cases = [(a, _expected(task_id, a)) for a in arguments]
        payload = {"task": task_id, "function": FUNCTIONS[task_id],
                   "code": code, "cases": cases}
        result = subprocess.run(
            [sys.executable, "-I", "-c", _WORKER],
            input=json.dumps(payload), text=True, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, timeout=28, check=False,
        )
        return "PASS" if result.returncode == 0 and result.stdout == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"
