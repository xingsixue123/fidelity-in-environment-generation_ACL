"""Subprocess based hidden tests for the twenty function tasks in this batch."""

import json
import math
import os
import random
import subprocess
import sys
from decimal import Decimal, ROUND_HALF_UP


FUNCTIONS = {
    "P000": "has_close_elements", "P002": "truncate_number",
    "P006": "parse_nested_parens", "P009": "rolling_max",
    "P022": "filter_integers", "P023": "strlen", "P032": "find_zero",
    "P039": "prime_fib", "P052": "below_threshold",
    "P063": "fibfib", "P076": "is_simple_power",
    "P099": "closest_integer", "P102": "choose_num",
    "P112": "reverse_delete", "P123": "get_odd_collatz",
    "P124": "valid_date", "P126": "is_sorted",
    "P127": "intersection", "P128": "prod_signs",
    "P135": "can_arrange",
}


def _pack(value):
    if value is None:
        return ["none", None]
    if type(value) is bool:
        return ["bool", value]
    if type(value) is int:
        return ["int", value]
    if type(value) is float:
        return ["float", value]
    if type(value) is str:
        return ["str", value]
    if type(value) is list:
        return ["list", [_pack(x) for x in value]]
    if type(value) is tuple:
        return ["tuple", [_pack(x) for x in value]]
    raise TypeError("unsupported result type")


RUNNER = r'''
import contextlib, io, json, math, os, sys

def pack(value):
    if type(value).__module__.startswith("numpy") and hasattr(value, "item"):
        return pack(value.item())
    if value is None: return ["none", None]
    if type(value) is bool: return ["bool", value]
    if type(value) is int: return ["int", value]
    if type(value) is float: return ["float", value]
    if type(value) is str: return ["str", value]
    if type(value) is list: return ["list", [pack(x) for x in value]]
    if type(value) is tuple: return ["tuple", [pack(x) for x in value]]
    raise TypeError("unsupported result type")

try:
    payload = json.load(sys.stdin)
    namespace = {"__name__": "__submission__"}
    with open(os.devnull, "w") as null, contextlib.redirect_stdout(null), contextlib.redirect_stderr(null):
        exec(compile(payload["code"], "<submission>", "exec"), namespace)
        fn = namespace.get(payload["function"])
        if not callable(fn): raise TypeError("required function missing")
        results = [pack(fn(*args)) for args in payload["cases"]]
    sys.stdout.write(json.dumps({"ok": True, "results": results}, allow_nan=False))
except BaseException:
    sys.stdout.write(json.dumps({"ok": False}))
'''


def _fibfib(n):
    a, b, c = 0, 0, 1
    if n < 3:
        return (a, b, c)[n]
    for _ in range(3, n + 1):
        a, b, c = b, c, a + b + c
    return c


def _collatz_odds(n):
    odds = set()
    while True:
        if n % 2:
            odds.add(n)
        if n == 1:
            return sorted(odds)
        n = n // 2 if n % 2 == 0 else 3 * n + 1


def _valid_date(s):
    if len(s) != 10 or s[2] != "-" or s[5] != "-":
        return False
    if not all("0" <= s[i] <= "9" for i in (0, 1, 3, 4, 6, 7, 8, 9)):
        return False
    month, day = int(s[:2]), int(s[3:5])
    days = (0, 31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    return 1 <= month <= 12 and 1 <= day <= days[month]


def _is_prime(n):
    if n < 2:
        return False
    for k in range(2, math.isqrt(n) + 1):
        if n % k == 0:
            return False
    return True


def _cases(task_id):
    rng = random.Random(49317 + int(task_id[1:]))
    cases = []

    def add(args, expected):
        cases.append((list(args), expected))

    if task_id == "P000":
        for a, t in [([], .5), ([1.0], 2), ([1, 2, 3], .5),
                     ([1, 2, 3], 1), ([1, 2, 3], 1.01),
                     ([4, -1, 4], .001), ([0, .29, .61], .3),
                     ([1, 3, 2.8], .21), ([0, 0], 0), ([0, 0], -.1)]:
            add((a, t), any(abs(x - y) < t for i, x in enumerate(a) for y in a[i + 1:]))
        for _ in range(20):
            a = [rng.randint(-30, 30) / 4 for _ in range(rng.randrange(0, 12))]
            t = rng.choice([0, .25, .5, 1, 2])
            add((a, t), any(abs(x - y) < t for i, x in enumerate(a) for y in a[i + 1:]))

    elif task_id == "P002":
        for x in [.125, .5, .999, 1.0, 3.5, 12.375, 100.0625, 999.999, 0.01]:
            add((x,), x - math.floor(x))

    elif task_id == "P006":
        groups = ["()", "(())", "(()())", "((()))", "()()", "((())()())", "(())()"]
        for s in ["", "()", "(())", "(()()) ((())) () ((())()())", "  ()   (())  "]:
            levels = []
            for group in s.split():
                depth = peak = 0
                for ch in group:
                    depth += 1 if ch == "(" else -1
                    peak = max(peak, depth)
                levels.append(peak)
            add((s,), levels)
        for _ in range(20):
            s = " ".join(rng.choice(groups) for _ in range(rng.randrange(1, 8)))
            levels = []
            for group in s.split():
                depth = peak = 0
                for ch in group:
                    depth += 1 if ch == "(" else -1
                    peak = max(peak, depth)
                levels.append(peak)
            add((s,), levels)

    elif task_id == "P009":
        for a in [[], [1], [-3, -2, -5], [3, 2, 1], [1, 2, 3], [2, 2, 2], [1, 2, 3, 2, 3, 4, 2]]:
            add((a,), [max(a[:i + 1]) for i in range(len(a))])
        for _ in range(20):
            a = [rng.randint(-20, 20) for _ in range(rng.randrange(0, 20))]
            add((a,), [max(a[:i + 1]) for i in range(len(a))])

    elif task_id == "P022":
        for a in [[], [True, False], [1, 2.0, "3", None, False, 4],
                  ["a", 3.14, 5], [1, 2, 3, "abc", {}, []],
                  [0, -7, 10**20, True, [1], {"x": 3}]]:
            add((a,), [x for x in a if type(x) is int])

    elif task_id == "P023":
        for s in ["", "a", "abc", "a b\n", "é", "🙂", "e\u0301", "αβγ", "a" * 100]:
            add((s,), len(s))

    elif task_id == "P032":
        for xs in [[1, 2], [-6, 11, -6, 1], [0, 1], [3, -1],
                   [0, 0, 0, 1], [-2, 1, -2, 1], [3, 1, 3, 1],
                   [2, 0, 2, 0, 2, 1], [-1, 0, -1, 0, -1, 1]]:
            add((xs,), None)  # Any sufficiently accurate real root is accepted.

    elif task_id == "P039":
        for i, n in enumerate([2, 3, 5, 13, 89, 233, 1597, 28657, 514229], 1):
            add((i,), n)

    elif task_id == "P052":
        for a, t in [([], 0), ([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5),
                     ([5], 5), ([-1, -2], 0), ([0, 1, 2], 3)]:
            add((a, t), all(x < t for x in a))
        for _ in range(20):
            a = [rng.randint(-10, 20) for _ in range(rng.randrange(0, 12))]
            t = rng.randint(-10, 20)
            add((a, t), all(x < t for x in a))

    elif task_id == "P063":
        for n in range(0, 26):
            add((n,), _fibfib(n))

    elif task_id == "P076":
        for x, n in [(1, 1), (1, 2), (2, 2), (3, 2), (8, 2), (3, 1),
                     (5, 3), (64, 4), (81, 3), (16, 8), (100, 10)]:
            value = 1
            answer = x == 1
            for _ in range(1, 16):
                value *= n
                answer |= value == x
                if value > x or n == 1:
                    break
            add((x, n), answer)
        for _ in range(20):
            n = rng.randint(2, 12)
            x = rng.randint(1, 500)
            value = 1
            answer = x == 1
            while value < x:
                value *= n
                answer |= value == x
            add((x, n), answer)

    elif task_id == "P099":
        for s in ["10", "15.3", "14.5", "-14.5", "0.5", "-0.5",
                  "2.49", "-2.49", "2.50", "-2.50", "0", "-0.01",
                  "99.999", "-99.999", "12.5001", "-12.5001"]:
            d = Decimal(s)
            result = int(d.copy_abs().quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            add((s,), result if d >= 0 else -result)

    elif task_id == "P102":
        for x, y in [(12, 15), (13, 12), (1, 1), (1, 2), (2, 2),
                     (3, 3), (4, 5), (5, 4), (99, 100), (100, 99)]:
            add((x, y), (y if y % 2 == 0 else y - 1) if x <= y and (y if y % 2 == 0 else y - 1) >= x else -1)
        for _ in range(20):
            x, y = rng.randint(1, 100), rng.randint(1, 100)
            even = y - y % 2
            add((x, y), even if x <= even else -1)

    elif task_id == "P112":
        for s, c in [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
                     ("", ""), ("aaaa", "a"), ("AbBa", "b"), ("racecar", ""),
                     ("abcABC", "aC")]:
            result = "".join(ch for ch in s if ch not in c)
            add((s, c), (result, result == result[::-1]))
        for _ in range(20):
            s = "".join(rng.choice("abcABC") for _ in range(rng.randrange(0, 18)))
            c = "".join(rng.choice("abcABC") for _ in range(rng.randrange(0, 5)))
            result = "".join(ch for ch in s if ch not in c)
            add((s, c), (result, result == result[::-1]))

    elif task_id == "P123":
        for n in [1, 2, 3, 5, 6, 7, 9, 11, 17, 27, 31, 97, 100]:
            add((n,), _collatz_odds(n))

    elif task_id == "P124":
        for s in ["", "03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020",
                  "06/04/2020", "02-29-1900", "02-30-2024", "02-01-0000",
                  "04-30-2024", "04-31-2024", "12-31-9999", "00-01-2020",
                  "01-00-2020", "01-32-2020", "1-01-2020", "01-1-2020",
                  "01-01-20", "01-01-20200", "01-01-20x0", " 1-01-2020"]:
            add((s,), _valid_date(s))
        for _ in range(20):
            s = f"{rng.randint(0, 13):02d}-{rng.randint(0, 32):02d}-{rng.randint(0, 9999):04d}"
            add((s,), _valid_date(s))

    elif task_id == "P126":
        for a in [[], [5], [1, 2, 3, 4, 5], [1, 3, 2, 4],
                  [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3], [0, 0], [0, 0, 0]]:
            add((a,), all(a[i] <= a[i + 1] for i in range(len(a) - 1)) and all(a.count(x) <= 2 for x in a))
        for _ in range(20):
            a = [rng.randint(0, 10) for _ in range(rng.randrange(0, 10))]
            add((a,), all(a[i] <= a[i + 1] for i in range(len(a) - 1)) and all(a.count(x) <= 2 for x in a))

    elif task_id == "P127":
        pairs = [((1, 3), (2, 4)), ((1, 2), (2, 3)), ((-1, 1), (0, 4)),
                 ((-3, -1), (-5, 5)), ((1, 6), (2, 4)), ((0, 10), (3, 8)),
                 ((0, 2), (4, 6)), ((2, 2), (2, 2))]
        for _ in range(20):
            p = sorted((rng.randint(-10, 10), rng.randint(-10, 10)))
            q = sorted((rng.randint(-10, 10), rng.randint(-10, 10)))
            pairs.append((tuple(p), tuple(q)))
        for p, q in pairs:
            add((p, q), "YES" if _is_prime(min(p[1], q[1]) - max(p[0], q[0])) else "NO")

    elif task_id == "P128":
        for a in [[], [0], [1], [-1], [1, 2, 2, -4], [0, 1],
                  [-2, -3], [2, -3, -4], [0, -3, -4]]:
            sign = 0 if 0 in a else (-1 if sum(x < 0 for x in a) % 2 else 1)
            add((a,), None if not a else sign * sum(abs(x) for x in a))
        for _ in range(20):
            a = [rng.randint(-9, 9) for _ in range(rng.randrange(0, 10))]
            sign = 0 if 0 in a else (-1 if sum(x < 0 for x in a) % 2 else 1)
            add((a,), None if not a else sign * sum(abs(x) for x in a))

    elif task_id == "P135":
        for a in [[], [1], [1, 2, 4, 3, 5], [1, 2, 3], [3, 2, 1], [3, 1, 4, 2, 5]]:
            add((a,), max((i for i in range(1, len(a)) if a[i] < a[i - 1]), default=-1))
        for _ in range(20):
            a = rng.sample(range(-30, 30), rng.randrange(0, 14))
            add((a,), max((i for i in range(1, len(a)) if a[i] < a[i - 1]), default=-1))

    return cases


def _match(task_id, actual, expected, args):
    if task_id == "P032":
        if actual[0] not in ("float", "int") or type(actual[1]) not in (int, float):
            return False
        x = actual[1]
        if not math.isfinite(x):
            return False
        xs = args[0]
        value = 0.0
        for coeff in reversed(xs):
            value = value * x + coeff
        scale = sum(abs(c) * abs(x) ** i for i, c in enumerate(xs))
        return math.isfinite(value) and abs(value) <= 1e-6 * max(1.0, scale)
    target = _pack(expected)
    if task_id == "P002" and actual[0] in ("int", "float") and type(actual[1]) in (int, float):
        return math.isfinite(actual[1]) and abs(actual[1] - expected) <= 1e-9
    return actual == target


def verify(task_id: str, code: str) -> str:
    """Return PASS only when a submission passes all cases for its task."""
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        cases = _cases(task_id)
        payload = {"code": code, "function": FUNCTIONS[task_id],
                   "cases": [args for args, _ in cases]}
        completed = subprocess.run(
            [sys.executable, "-I", "-c", RUNNER],
            input=json.dumps(payload), text=True, capture_output=True,
            timeout=8, cwd=os.path.dirname(os.path.abspath(__file__)),
        )
        if completed.returncode != 0:
            return "FAIL"
        response = json.loads(completed.stdout)
        if not response.get("ok") or len(response.get("results", [])) != len(cases):
            return "FAIL"
        return "PASS" if all(_match(task_id, actual, expected, args)
                             for actual, (args, expected) in zip(response["results"], cases)) else "FAIL"
    except BaseException:
        return "FAIL"
