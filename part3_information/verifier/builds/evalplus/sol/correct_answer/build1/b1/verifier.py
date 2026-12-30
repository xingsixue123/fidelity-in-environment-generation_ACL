"""Subprocess based functional verifier for the twenty supplied tasks."""

import json
import math
import os
import random
import subprocess
import sys
import tempfile
from decimal import Decimal, ROUND_HALF_UP


_FUNCTIONS = {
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


_WORKER = r'''
import contextlib
import json
import numbers
import os
import sys

def pack(x, depth=0):
    if depth > 10:
        raise ValueError("deep result")
    if (type(x).__module__.startswith("numpy") and
            type(x).__name__ != "ndarray" and hasattr(x, "item")):
        return pack(x.item(), depth + 1)
    if x is None:
        return ["none", None]
    if type(x) is bool:
        return ["bool", x]
    if isinstance(x, numbers.Integral):
        return ["num", int(x)]
    if isinstance(x, numbers.Real):
        return ["num", float(x)]
    if type(x) is str:
        return ["str", x]
    if type(x) in (list, tuple):
        if len(x) > 1000:
            raise ValueError("large result")
        return ["tuple" if type(x) is tuple else "list",
                [pack(v, depth + 1) for v in x]]
    raise TypeError("unsupported result")

job = json.load(sys.stdin)
with open(os.devnull, "w") as sink:
    with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        ns = {"__name__": "submission"}
        exec(compile(job["code"], "<submission>", "exec"), ns)
        fn = ns[job["function"]]
        if not callable(fn):
            raise TypeError("function missing")
        results = []
        for args in job["cases"]:
            if job["task"] == "P127":
                args = [tuple(a) for a in args]
            results.append(pack(fn(*args)))
with open(sys.argv[1], "w", encoding="utf-8") as f:
    json.dump(results, f, allow_nan=False)
'''


def _prime(n):
    if n < 2:
        return False
    for d in range(2, math.isqrt(n) + 1):
        if n % d == 0:
            return False
    return True


def _prime_fibs(count):
    out = []
    a, b = 0, 1
    while len(out) < count:
        a, b = b, a + b
        if _prime(a):
            out.append(a)
    return out


def _collatz(n):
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
    if not all("0" <= c <= "9" for i, c in enumerate(s) if i not in (2, 5)):
        return False
    month = int(s[:2])
    day = int(s[3:5])
    days = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    return 1 <= month <= 12 and 1 <= day <= days[month - 1]


def _poly_product(roots):
    coeff = [1]
    for root in roots:
        nxt = [0] * (len(coeff) + 1)
        for i, c in enumerate(coeff):
            nxt[i] -= c * root
            nxt[i + 1] += c
        coeff = nxt
    return coeff


def _cases(task):
    rng = random.Random(20261210)
    cases = []

    def add(args, expected=None):
        cases.append((args, expected))

    if task == "P000":
        for a, t in [([], .2), ([1.0], .2), ([1., 2., 3.], .5),
                     ([1., 1.], 0), ([1., 1.], .01),
                     ([1., 1.3], .3), ([-2., 3., -1.9], .11)]:
            add([a, t], any(abs(x-y) < t for i, x in enumerate(a) for y in a[i+1:]))
        for _ in range(60):
            a = [rng.randint(-30, 30) / 10 for _ in range(rng.randrange(0, 12))]
            t = rng.choice([0, .05, .1, .2, .5, 1, 2])
            add([a, t], any(abs(x-y) < t for i, x in enumerate(a) for y in a[i+1:]))

    elif task == "P002":
        nums = [.125, .5, .999, 1., 1.5, 2.25, 3.5, 10., 100.875,
                0.001, 1234.125]
        nums += [rng.randint(0, 10000) + rng.randint(0, 999) / 1000
                 for _ in range(40)]
        for n in nums:
            add([n], n - math.floor(n))

    elif task == "P006":
        strings = ["", "()", "(())", "(()()) ((())) () ((())()())",
                   "()()", "(()()) () (())", "  ()   ((()))  "]
        for _ in range(45):
            groups = []
            for _ in range(rng.randint(1, 5)):
                pairs = rng.randint(1, 8)
                opens = closes = 0
                chars = []
                while closes < pairs:
                    if opens < pairs and (opens == closes or rng.choice([True, False])):
                        chars.append("(")
                        opens += 1
                    else:
                        chars.append(")")
                        closes += 1
                groups.append("".join(chars))
            strings.append(" ".join(groups))
        for s in strings:
            depths = []
            for group in s.split():
                d = high = 0
                for ch in group:
                    d += 1 if ch == "(" else -1
                    high = max(high, d)
                depths.append(high)
            add([s], depths)

    elif task == "P009":
        arrays = [[], [0], [-3], [1, 2, 3, 2, 3, 4, 2],
                  [5, 4, 3, 2], [-5, -10, -2, -20], [2] * 7]
        arrays += [[rng.randint(-100, 100) for _ in range(rng.randrange(0, 22))]
                   for _ in range(55)]
        for a in arrays:
            add([a], [max(a[:i+1]) for i in range(len(a))])

    elif task == "P022":
        pool = [None, True, False, 0, 1, -3, 3.0, 3.14, "4", "",
                [], [1], {}, {"a": 1}]
        arrays = [[], pool, [True, 1, False, 0], [1, 2, 3, "abc", {}, []]]
        arrays += [[rng.choice(pool) for _ in range(rng.randrange(0, 15))]
                   for _ in range(45)]
        for a in arrays:
            add([a], [v for v in a if type(v) is int])

    elif task == "P023":
        strings = ["", "abc", "a\nb", "🙂", "é", "e\u0301", "\0", "中🙂a"]
        strings += ["".join(rng.choice("abc 0é🙂") for _ in range(rng.randrange(0, 60)))
                    for _ in range(45)]
        for s in strings:
            add([s], len(s))

    elif task == "P032":
        coeffs = [[1, 2], [-6, 11, -6, 1], [0, 0, 0, 2],
                  [3, -1], [0, 1], [8, 0, 0, 1]]
        for _ in range(30):
            roots = [rng.randint(-4, 4) for _ in range(rng.choice([1, 3, 5]))]
            cs = _poly_product(roots)
            factor = rng.choice([-3, -2, -1, 1, 2, 3])
            coeffs.append([c * factor for c in cs])
        for cs in coeffs:
            add([cs], None)

    elif task == "P039":
        for i, v in enumerate(_prime_fibs(10), 1):
            add([i], v)

    elif task == "P052":
        arrays = [[], [1], [1, 2, 4, 10], [-5, -1], [0, 0]]
        arrays += [[rng.randint(-20, 20) for _ in range(rng.randrange(0, 18))]
                   for _ in range(50)]
        for a in arrays:
            t = rng.randint(-20, 20)
            add([a, t], all(x < t for x in a))
        add([[1, 2, 4, 10], 100], True)
        add([[1, 20, 4, 10], 5], False)

    elif task == "P063":
        seq = [0, 0, 1]
        for n in range(3, 36):
            seq.append(sum(seq[-3:]))
        for n, v in enumerate(seq):
            add([n], v)

    elif task == "P076":
        for n in range(1, 10):
            for x in range(1, 80):
                power = 1
                good = x == 1
                for _ in range(12):
                    power *= n
                    good |= power == x
                    if n == 1 or power > x:
                        break
                add([x, n], good)
        for x, n in [(81, 3), (125, 5), (256, 2), (1000, 10), (1024, 4),
                     (999, 10)]:
            add([x, n], x in {n**k for k in range(12)})

    elif task == "P099":
        values = ["0", "10", "15.3", "14.5", "-14.5", "0.5", "-0.5",
                  "2.49", "2.50", "2.51", "-2.49", "-2.50", "-2.51",
                  "0.0", "-0.0", "123.001", "-123.999", "+5.5", ".75"]
        values += [str(rng.randint(-500, 500) + rng.choice([0, .25, .5, .75]))
                   for _ in range(60)]
        for s in values:
            add([s], int(Decimal(s).to_integral_value(rounding=ROUND_HALF_UP)))

    elif task == "P102":
        pairs = [(12, 15), (13, 12), (1, 1), (2, 2), (1, 2), (3, 3)]
        pairs += [(rng.randint(1, 100), rng.randint(1, 100)) for _ in range(75)]
        for x, y in pairs:
            evens = [v for v in range(x, y + 1) if v % 2 == 0]
            add([x, y], max(evens) if evens else -1)

    elif task == "P112":
        pairs = [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
                 ("", ""), ("aaa", "a"), ("abba", ""), ("AaA", "a")]
        pairs += [("".join(rng.choice("abcdeA") for _ in range(rng.randrange(0, 18))),
                   "".join(rng.choice("abcdeA") for _ in range(rng.randrange(0, 7))))
                  for _ in range(60)]
        for s, c in pairs:
            result = "".join(ch for ch in s if ch not in c)
            add([s, c], (result, result == result[::-1]))

    elif task == "P123":
        for n in list(range(1, 51)) + [63, 73, 79, 97, 123, 127, 171]:
            add([n], _collatz(n))

    elif task == "P124":
        strings = ["", "03-11-2000", "15-01-2012", "04-0-2040",
                   "06-04-2020", "06/04/2020", "04-30-2020", "02-29-1900",
                   "02-30-2020", "00-01-2000", "12-00-2000", "1-01-2000",
                   "01-1-2000", "01-01-200", "01-01-20000", "01-01-abcd",
                   "01-01-0000", " 1-01-2000", "01--1-2000"]
        for month in range(0, 14):
            for day in (0, 1, 28, 29, 30, 31, 32):
                strings.append(f"{month:02d}-{day:02d}-2024")
        for s in strings:
            add([s], _valid_date(s))

    elif task == "P126":
        arrays = [[], [5], [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4],
                  [1, 3, 2], [0, 0], [0, 0, 0]]
        arrays += [[rng.randint(0, 9) for _ in range(rng.randrange(0, 16))]
                   for _ in range(55)]
        arrays += [sorted([rng.randint(0, 9) for _ in range(rng.randrange(0, 15))])
                   for _ in range(35)]
        for a in arrays:
            add([a], all(a[i] <= a[i+1] for i in range(len(a)-1)) and
                all(a.count(x) <= 2 for x in a))

    elif task == "P127":
        pairs = [((1, 3), (2, 4)), ((1, 2), (2, 3)),
                 ((-3, -1), (-5, 5)), ((0, 5), (2, 6)),
                 ((0, 3), (1, 4)), ((0, 7), (2, 5))]
        for _ in range(95):
            a, b, c, d = [rng.randint(-20, 20) for _ in range(4)]
            pairs.append((tuple(sorted((a, b))), tuple(sorted((c, d)))))
        for first, second in pairs:
            length = min(first[1], second[1]) - max(first[0], second[0])
            add([first, second], "YES" if _prime(length) else "NO")

    elif task == "P128":
        arrays = [[], [0], [1, 2, 2, -4], [0, 1], [-1], [-1, -2], [1, 2]]
        arrays += [[rng.randint(-10, 10) for _ in range(rng.randrange(0, 15))]
                   for _ in range(60)]
        for a in arrays:
            if not a:
                expected = None
            elif 0 in a:
                expected = 0
            else:
                expected = (-1 if sum(x < 0 for x in a) % 2 else 1) * sum(map(abs, a))
            add([a], expected)

    elif task == "P135":
        arrays = [[], [1], [1, 2, 4, 3, 5], [1, 2, 3], [5, 4, 3, 2, 1]]
        arrays += [rng.sample(range(-30, 31), rng.randrange(0, 20))
                   for _ in range(65)]
        for a in arrays:
            add([a], max((i for i in range(1, len(a)) if a[i] < a[i-1]),
                         default=-1))

    return cases


def _match(got, expected, task, args):
    if task == "P032":
        if not (isinstance(got, list) and len(got) == 2 and got[0] == "num"):
            return False
        x = got[1]
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
            return False
        coeff = args[0]
        residual = 0.0
        for c in reversed(coeff):
            residual = residual * x + c
        return math.isfinite(residual) and abs(residual) <= 1e-5 * max(1, sum(map(abs, coeff)))
    if expected is None:
        return got == ["none", None]
    if type(expected) is bool:
        return got == ["bool", expected]
    if type(expected) in (int, float):
        if not (isinstance(got, list) and len(got) == 2 and got[0] == "num"):
            return False
        v = got[1]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            return False
        if task == "P002":
            return math.isclose(v, expected, rel_tol=0, abs_tol=1e-10)
        return v == expected
    if type(expected) is str:
        return got == ["str", expected]
    if type(expected) in (list, tuple):
        kind = "list" if type(expected) is list else "tuple"
        return (isinstance(got, list) and len(got) == 2 and got[0] == kind and
                isinstance(got[1], list) and len(got[1]) == len(expected) and
                all(_match(g, e, "", None) for g, e in zip(got[1], expected)))
    return False


def verify(task_id: str, code: str) -> str:
    """Return PASS when the program passes the bounded functional checks."""
    try:
        if task_id not in _FUNCTIONS or not isinstance(code, str) or len(code) > 200_000:
            return "FAIL"
        cases = _cases(task_id)
        job = {"task": task_id, "function": _FUNCTIONS[task_id], "code": code,
               "cases": [args for args, _ in cases]}
        with tempfile.TemporaryDirectory(prefix="grader_") as tmp:
            result_path = os.path.join(tmp, "result.json")
            completed = subprocess.run(
                [sys.executable, "-I", "-c", _WORKER, result_path],
                input=json.dumps(job, ensure_ascii=False), text=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, cwd=tmp, timeout=8,
                check=False)
            if completed.returncode != 0:
                return "FAIL"
            with open(result_path, encoding="utf-8") as f:
                results = json.load(f)
        if not isinstance(results, list) or len(results) != len(cases):
            return "FAIL"
        return ("PASS" if all(_match(g, expected, task_id, args)
                              for g, (args, expected) in zip(results, cases))
                else "FAIL")
    except BaseException:
        return "FAIL"
