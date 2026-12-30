"""Subprocess based functional grader for the twenty supplied tasks."""

import json
import math
import os
import random
import re
import signal
import subprocess
import sys
from decimal import Decimal, localcontext


NAMES = {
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
    for k in range(3, math.isqrt(n) + 1, 2):
        if n % k == 0:
            return False
    return True


def _reference(task_id, *a):
    if task_id == "P000":
        nums, t = a
        return any(abs(x-y) < t for i, x in enumerate(nums) for y in nums[:i])
    if task_id == "P002":
        return a[0] - math.floor(a[0])
    if task_id == "P006":
        out = []
        for group in a[0].split():
            d = maximum = 0
            for ch in group:
                d += 1 if ch == "(" else -1
                maximum = max(maximum, d)
            out.append(maximum)
        return out
    if task_id == "P009":
        out = []
        for n in a[0]:
            out.append(max(n, out[-1]) if out else n)
        return out
    if task_id == "P022":
        return [x for x in a[0] if type(x) is int]
    if task_id == "P023":
        return len(a[0])
    if task_id == "P039":
        return [2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437,
                2971215073, 99194853094755497][a[0]-1]
    if task_id == "P052":
        return all(x < a[1] for x in a[0])
    if task_id == "P063":
        n = a[0]
        v = [0, 0, 1]
        for _ in range(3, n+1):
            v.append(sum(v[-3:]))
        return v[n]
    if task_id == "P076":
        x, n = a
        if x == 1:
            return True
        if n == 0:
            return x == 0
        if n == 1:
            return False
        if n == -1:
            return x == -1
        power = 1
        while abs(power) < abs(x):
            power *= n
        return power == x
    if task_id == "P099":
        x = float(a[0])
        whole = math.trunc(x)
        return whole + (1 if x > 0 else -1) if abs(x - whole) >= .5 else whole
    if task_id == "P102":
        x, y = a
        z = y if y % 2 == 0 else y - 1
        return z if z >= x else -1
    if task_id == "P112":
        s, c = a
        result = "".join(ch for ch in s if ch not in c)
        return (result, result == result[::-1])
    if task_id == "P123":
        n = a[0]
        odds = []
        while n != 1:
            if n % 2:
                odds.append(n)
                n = 3*n + 1
            else:
                n //= 2
        odds.append(1)
        return sorted(odds)
    if task_id == "P124":
        s = a[0]
        if re.fullmatch(r"[0-9]{2}-[0-9]{2}-[0-9]{4}", s) is None:
            return False
        m, d, _ = map(int, s.split("-"))
        if not 1 <= m <= 12:
            return False
        limit = 29 if m == 2 else 30 if m in (4, 6, 9, 11) else 31
        return 1 <= d <= limit
    if task_id == "P126":
        v = a[0]
        return all(v[i] <= v[i+1] for i in range(len(v)-1)) and all(
            v[i] != v[i+2] for i in range(len(v)-2))
    if task_id == "P127":
        left = max(a[0][0], a[1][0])
        right = min(a[0][1], a[1][1])
        return "YES" if _prime(right-left) else "NO"
    if task_id == "P128":
        arr = a[0]
        if not arr:
            return None
        if 0 in arr:
            return 0
        sign = -1 if sum(x < 0 for x in arr) % 2 else 1
        return sign * sum(abs(x) for x in arr)
    if task_id == "P135":
        v = a[0]
        return next((i for i in range(len(v)-1, 0, -1) if v[i] < v[i-1]), -1)
    raise ValueError(task_id)


def _cases(t):
    r = random.Random(20261210)
    if t == "P000":
        cases = [([], .1), ([1.], 100.), ([1., 2., 3., 4., 5.], 1.),
                 ([1., 2., 5.9, 4., 5.], .95), ([2., 2.], .001),
                 ([1., 1.], 0.), ([-2., -1.9], .1), ([1., 3., 2.1], 1.)]
        for _ in range(45):
            cases.append((r.sample(range(-40, 41), r.randrange(0, 12)), r.choice([0, .5, 1, 2, 5])))
        return cases
    if t == "P002":
        return [(x,) for x in [3.5, 1e-323, .001, .999999, 1., 1234.75,
                              1e20, 7.125] + [r.randint(0, 100)+r.random() for _ in range(25)]]
    if t == "P006":
        cases = [(x,) for x in ["", " ", "()", "(())", "(()()) ((())) () ((())()())",
                               "  ()   ((()))  ", "()()", "((()())) ()(())"]]
        def group():
            d = 0
            chars = []
            for _ in range(r.randrange(1, 8)):
                if d == 0 or r.randrange(2):
                    chars.append("("); d += 1
                else:
                    chars.append(")"); d -= 1
            chars.extend(")" * d)
            return "".join(chars)
        cases += [(" ".join(group() for _ in range(r.randrange(1, 7))),) for _ in range(30)]
        return cases
    if t == "P009":
        cases = [([],), ([1, 2, 3, 2, 3, 4, 2],),
                 ([-1, -2, -3, -4, -5, -4, -3, -2, -1],), ([0],)]
        return cases + [([r.randint(-30, 30) for _ in range(r.randrange(1, 25))],) for _ in range(35)]
    if t == "P022":
        return [([],), ([True, False, None, 0, -10, "test", [], {}, 3.14],),
                ([1, 2, 3, "abc", {}, []],), ([1., 1, "1", True],),
                ([False],), ([0, -1, 100],)]
    if t == "P023":
        return [(s,) for s in ["", "a", "abc", "hello world", "é", "🙂", "a\n\tb", "\0"] +
                ["".join(r.choice("ab 01") for _ in range(r.randrange(0, 100))) for _ in range(20)]]
    if t == "P032":
        return [([1, 2],), ([-6, 11, -6, 1],), ([0, 1],),
                ([8, -12, 6, -1],), ([2, 0, 0, 1],), ([12, -5, -3, 1],),
                ([-4, 0, 0, 1],), ([1, 0, 0, 0, 0, 1],),
                ([9450000, 9, -7, 3, 2, 6, 1, -4, -10, 6, 17, -1],),
                ([9450000, 9, -7, 3, 2, 8, 2, -4, -10, 6, 5, -1],)]
    if t == "P039":
        return [(n,) for n in range(1, 13)]
    if t == "P052":
        return [([], 5), ([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5),
                ([1, 2, 3], 3), ([-2, -1], 0)] + [
                    ([r.randint(-30, 30) for _ in range(r.randrange(0, 15))], r.randint(-30, 30)) for _ in range(30)]
    if t == "P063":
        return [(n,) for n in list(range(0, 21)) + [30, 40, 50, 57, 70]]
    if t == "P076":
        cases = [(1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (82, 1), (-2, -2),
                 (0, 0), (1, 0), (-1, -1), (4, -2), (-8, -2), (0, 2)]
        return cases + [(r.randint(-100, 100), r.randint(-6, 6)) for _ in range(80)]
    if t == "P099":
        return [(x,) for x in ["10", "15.3", "14.5", "-14.5", "-6.5", "0.5",
                              "-0.5", "2.49", "-2.49", "-578000000007654321.12345",
                              "1e2", "-0.01"] + [str(r.randint(-1000, 1000)+r.choice([.1, .49, .5, .51, .9])) for _ in range(35)]]
    if t == "P102":
        return [(12, 15), (13, 12), (1, 1), (1, 2), (2, 2), (3, 3), (14, 14)] + [
            (r.randint(1, 100), r.randint(1, 100)) for _ in range(60)]
    if t == "P112":
        return [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
                ("", ""), ("abc", ""), ("aaa", "a"), ("Aba", "b"),
                ("a b a", " ")] + [("".join(r.choice("abca") for _ in range(r.randrange(0, 18))),
                                    "".join(r.choice("abc") for _ in range(r.randrange(0, 4)))) for _ in range(30)]
    if t == "P123":
        return [(n,) for n in list(range(1, 51)) + [97, 127, 871, 9999999999999999999999999999999999]]
    if t == "P124":
        base = ["", "03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020",
                "06/04/2020", "04-02-2-20", "01-04-2022-32-2000", "02-29-2001",
                "02-30-2000", "00-01-2000", "12-00-2000", "13-01-2000",
                "04-31-2000", "01-31-0000", "01-31-9999", "1-01-2020",
                "01-1-2020", "01-01-20a0", " 01-01-2000", "01-01-2000\n"]
        return [(x,) for x in base] + [(f"{r.randint(0,14):02d}-{r.randint(0,33):02d}-{r.randint(0,9999):04d}",)
                                       for _ in range(60)]
    if t == "P126":
        return [([],), ([5],), ([1, 2, 2, 3, 3, 4],), ([1, 2, 2, 2, 3, 4],),
                ([1, 3, 2, 4],)] + [(sorted(r.randint(0, 20) for _ in range(r.randrange(0, 15))),)
                                      for _ in range(50)] + [
                    ([r.randint(0, 20) for _ in range(r.randrange(2, 15))],) for _ in range(30)]
    if t == "P127":
        cases = [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)),
                 ((10, 20), (15, 25)), ((-1000000001, 20), (-1000000001, 20)),
                 ((0, 3), (0, 3)), ((0, 2), (0, 2)), ((0, 4), (0, 4))]
        for _ in range(75):
            x, y = r.randint(-30, 30), r.randint(-30, 30)
            cases.append(((x, x+r.randint(0, 30)), (y, y+r.randint(0, 30))))
        return cases
    if t == "P128":
        return [([],), ([1, 2, 2, -4],), ([0, 1],), ([0],), ([-1],),
                ([-1, -2],)] + [([r.randint(-9, 9) for _ in range(r.randrange(0, 20))],) for _ in range(45)]
    if t == "P135":
        return [([],), ([1],), ([1, 2, 4, 3, 5],), ([6, 0, 1, 2, 3],),
                ([1, 2, 3],)] + [(r.sample(range(-100, 101), r.randrange(0, 30)),) for _ in range(60)]
    raise ValueError(t)


def _zero_ok(coeffs, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        if not math.isfinite(value):
            return False
        with localcontext() as ctx:
            ctx.prec = 70
            x = Decimal(value)
            power = Decimal(1)
            terms = []
            for c in coeffs:
                terms.append(Decimal(c) * power)
                power *= x
            scale = max(sum(abs(z) for z in terms), Decimal(1))
            return abs(sum(terms)) <= scale * Decimal("1e-12")
    except Exception:
        return False


def _equal(t, actual, expected):
    if t == "P002":
        return type(actual) in (int, float) and not isinstance(actual, bool) and math.isclose(
            actual, expected, rel_tol=1e-12, abs_tol=0)
    if expected is None:
        return actual is None
    if isinstance(expected, bool):
        return type(actual) is bool and actual == expected
    if isinstance(expected, int):
        return type(actual) is int and actual == expected
    if isinstance(expected, list):
        return type(actual) is list and len(actual) == len(expected) and all(
            _equal("P023", x, y) for x, y in zip(actual, expected))
    if isinstance(expected, tuple):
        return type(actual) is tuple and len(actual) == len(expected) and all(
            _equal("P023", x, y) for x, y in zip(actual, expected))
    return type(actual) is type(expected) and actual == expected


def _worker():
    try:
        data = json.loads(sys.stdin.read())
        t, code = data["task_id"], data["code"]
        if t not in NAMES or not isinstance(code, str):
            return False
        ns = {"__name__": "__submission__"}
        signal.setitimer(signal.ITIMER_REAL, 4.0)
        with open(os.devnull, "w") as null:
            old_out, old_err = sys.stdout, sys.stderr
            try:
                sys.stdout = sys.stderr = null
                exec(compile(code, "<submission>", "exec"), ns)
                fn = ns.get(NAMES[t])
                if not callable(fn):
                    return False
                for args in _cases(t):
                    signal.setitimer(signal.ITIMER_REAL, 4.0)
                    copied = json.loads(json.dumps(args))
                    actual = fn(*copied)
                    if t == "P032":
                        if not _zero_ok(args[0], actual):
                            return False
                    elif not _equal(t, actual, _reference(t, *args)):
                        return False
            finally:
                sys.stdout, sys.stderr = old_out, old_err
        return True
    except BaseException:
        return False


def verify(task_id: str, code: str) -> str:
    """Return PASS if all selected valid inputs behave correctly, else FAIL."""
    try:
        if task_id not in NAMES or not isinstance(code, str):
            return "FAIL"
        completed = subprocess.run(
            [sys.executable, os.path.abspath(__file__), "--worker"],
            input=json.dumps({"task_id": task_id, "code": code}),
            text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=25, cwd=os.path.dirname(os.path.abspath(__file__)),
        )
        return "PASS" if completed.returncode == 0 and completed.stdout.strip() == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"


if __name__ == "__main__" and sys.argv[1:] == ["--worker"]:
    try:
        os.write(1, b"PASS" if _worker() else b"FAIL")
    except BaseException:
        os.write(1, b"FAIL")
