"""Hidden grader for the function-level tasks (see DECISIONS.md).

    verify(task_id, code) -> "PASS" | "FAIL"

Every submission is executed in a separate Python subprocess (sys.executable, isolated mode,
resource limits, hard timeout).  The child receives only the *inputs*, runs the submitted function
on all of them and writes tagged-JSON results to a file; all comparisons with the expected values
(computed here by independent reference implementations) are done in the parent process.
The module never raises: any internal problem is reported as "FAIL".
"""
import functools
import json
import math
import os
import random
import signal
import subprocess
import sys
import tempfile
import shutil
from decimal import Decimal, ROUND_HALF_UP

# --------------------------------------------------------------------------------------
# value codec (shared by parent and child); keeps int/bool/float/tuple/list distinctions
# --------------------------------------------------------------------------------------
_CODEC = r'''
import numbers as _numbers


class _Other(object):
    def __init__(self, name):
        self.name = name

    def __repr__(self):
        return "<other %s>" % self.name


def enc(v, _d=0):
    if _d > 60:
        return {"t": "o", "n": "toodeep"}
    if v is None:
        return {"t": "n"}
    if isinstance(v, bool) or type(v).__name__ == "bool_":
        return {"t": "b", "v": bool(v)}
    if isinstance(v, int):
        return {"t": "i", "v": str(int(v))}
    if isinstance(v, float):
        return {"t": "f", "v": repr(float(v))}
    if isinstance(v, _numbers.Integral):
        return {"t": "i", "v": str(int(v))}
    if isinstance(v, _numbers.Real):
        return {"t": "f", "v": repr(float(v))}
    if isinstance(v, str):
        return {"t": "s", "v": str.__str__(v)}
    if isinstance(v, list):
        return {"t": "l", "v": [enc(x, _d + 1) for x in v]}
    if isinstance(v, tuple):
        return {"t": "u", "v": [enc(x, _d + 1) for x in v]}
    if isinstance(v, dict):
        return {"t": "d", "v": [[enc(k, _d + 1), enc(x, _d + 1)] for k, x in v.items()]}
    return {"t": "o", "n": type(v).__name__}


def dec(o):
    t = o["t"]
    if t == "n":
        return None
    if t == "b":
        return bool(o["v"])
    if t == "i":
        return int(o["v"])
    if t == "f":
        return float(o["v"])
    if t == "s":
        return o["v"]
    if t == "l":
        return [dec(x) for x in o["v"]]
    if t == "u":
        return tuple(dec(x) for x in o["v"])
    if t == "d":
        return {dec(k): dec(x) for k, x in o["v"]}
    return _Other(o.get("n", "?"))
'''

_RUNNER = r'''
import sys, os, json, builtins
''' + _CODEC + r'''

def _main():
    spec_path, out_path = sys.argv[1], sys.argv[2]
    _json_dump = json.dump
    _replace = os.replace
    with open(spec_path, "r", encoding="utf-8") as fh:
        spec = json.load(fh)

    def write(obj):
        tmp = out_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            _json_dump(obj, fh)
        _replace(tmp, out_path)

    ns = {"__name__": "solution", "__builtins__": builtins}
    try:
        exec(compile(spec["prelude"], "<prelude>", "exec"), ns)
        exec(compile(spec["code"], "<submission>", "exec"), ns)
    except BaseException as e:
        write({"fatal": "load: " + repr(e)[:300]})
        return
    f = ns.get(spec["func"])
    if not callable(f):
        write({"fatal": "function %s missing" % spec["func"]})
        return
    results = []
    for case in spec["cases"]:
        try:
            args = [dec(a) for a in case]
            r = f(*args)
            results.append({"ok": True, "v": enc(r)})
        except BaseException as e:
            results.append({"ok": False, "e": repr(e)[:200]})
    write({"results": results})


_main()
'''

# parent-side codec functions
_codec_ns = {}
exec(compile(_CODEC, "<codec>", "exec"), _codec_ns)
_enc = _codec_ns["enc"]
_dec = _codec_ns["dec"]


# --------------------------------------------------------------------------------------
# comparison helpers
# --------------------------------------------------------------------------------------
def _close(a, b, tol):
    if isinstance(b, float) and (math.isnan(b) or math.isinf(b)):
        return False
    if tol is None:
        return a == b
    return abs(a - b) <= tol


def _eq(exp, got, tol=None):
    """Strict structural equality: bool/int/float/str/list/tuple types must match
    (an int is accepted where a float is expected, when a tolerance is given)."""
    if exp is None:
        return got is None
    if isinstance(exp, bool):
        return isinstance(got, bool) and got == exp
    if isinstance(exp, int):
        return type(got) is int and got == exp
    if isinstance(exp, float):
        return type(got) in (int, float) and _close(exp, got, tol)
    if isinstance(exp, str):
        return type(got) is str and got == exp
    if isinstance(exp, list):
        return (type(got) is list and len(got) == len(exp)
                and all(_eq(e, g, tol) for e, g in zip(exp, got)))
    if isinstance(exp, tuple):
        return (type(got) is tuple and len(got) == len(exp)
                and all(_eq(e, g, tol) for e, g in zip(exp, got)))
    return False


# --------------------------------------------------------------------------------------
# task definitions: reference implementation + case generator (+ optional custom checker)
# --------------------------------------------------------------------------------------
_TASKS = {}


def _task(tid, func, prelude="", timeout=10.0, tol=None, check=None):
    def deco(gen):
        _TASKS[tid] = dict(func=func, prelude=prelude, timeout=timeout, tol=tol, check=check, gen=gen)
        return gen
    return deco


def _rng(tid):
    return random.Random(1000003 * int(tid[1:]) + 17)


_TYPING = "from typing import *\n"


# ---- P000 ----------------------------------------------------------------------------
def _ref_P000(numbers, threshold):
    for i in range(len(numbers)):
        for j in range(i + 1, len(numbers)):
            if abs(numbers[i] - numbers[j]) < threshold:
                return True
    return False


@_task("P000", "has_close_elements", prelude=_TYPING)
def _gen_P000():
    r = _rng("P000")
    c = [
        ([1.0, 2.0, 3.0], 0.5),
        ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
        ([], 1.0),
        ([3.5], 1.0),
        ([1.0, 1.0], 0.1),
        ([1.0, 2.0], 1.0),            # difference == threshold -> not closer
        ([0.0, 0.5, 1.0], 0.5),
        ([0.0, 0.5, 1.0], 0.75),
        ([1.0, 2.0, 4.0], 1.5),
        ([1.0, 5.0, 1.1], 0.2),       # close pair is not adjacent in the list
        ([5.0, 3.0, 1.0, 3.1], 0.2),
        ([1.0, 1.0], 0.0),            # nothing is closer than 0
        ([1, 2, 3], 1),
        ([1.0, 2.0, 3.0, 4.0, 5.0, 2.2], 0.3),
        ([-1.0, -1.5, 10.0, 20.0], 0.75),
        ([-1.0, -2.0, 10.0, 20.0], 0.75),
        ([10.0, 0.0, 9.5, -3.0], 0.25),
        ([10.0, 0.0, 9.5, -3.0], 0.75),
        ([100.0, 0.001, 50.0, 0.002], 0.0011),
        ([100.0, 0.001, 50.0, 0.003], 0.0011),
    ]
    for _ in range(120):
        n = r.randint(2, 25)
        nums = [round(r.uniform(-100, 100), r.choice([0, 1, 3])) for _ in range(n)]
        t = r.choice([0.05, 0.3, 1.0, 2.5, 7.0, 0.001, 3.0])
        c.append((nums, t))
    for _ in range(12):
        n = r.randint(100, 200)
        nums = [r.uniform(-1000, 1000) for _ in range(n)]
        c.append((nums, r.choice([0.001, 0.01, 1.0, 20.0])))
    # lists whose answer is False by construction (spacing 1.0 + jitter), various thresholds
    for _ in range(15):
        n = r.randint(2, 30)
        nums = [i * 2.0 + r.uniform(-0.4, 0.4) for i in range(n)]
        r.shuffle(nums)
        c.append((nums, r.choice([1.0, 1.2, 0.5])))
    return [list(x) for x in c], _ref_P000


# ---- P002 ----------------------------------------------------------------------------
def _ref_P002(number):
    return number - math.floor(number)


@_task("P002", "truncate_number", tol=1e-9)
def _gen_P002():
    r = _rng("P002")
    c = [3.5, 5.0, 0.25, 0.75, 123.456, 1.33, 3.14159265, 0.001, 7.9, 10.0, 99.99999,
         2.718281828459045, 0.5, 1e5 + 0.3, 12345.6789, 1.0, 0.0625, 100.125, 42.75, 8.999]
    for _ in range(60):
        c.append(round(r.uniform(0, 1000), r.randint(0, 9)))
    for _ in range(20):
        c.append(r.uniform(0, 10))
    for _ in range(10):
        c.append(r.uniform(0, 90000))
    return [[x] for x in c], _ref_P002


# ---- P006 ----------------------------------------------------------------------------
def _ref_P006(s):
    out = []
    for g in s.split():
        d = m = 0
        for ch in g:
            if ch == "(":
                d += 1
                m = max(m, d)
            elif ch == ")":
                d -= 1
        out.append(m)
    return out


def _rand_balanced(r, pairs):
    # random balanced parenthesis string with the given number of pairs
    out = []
    opened = 0
    left = pairs
    while left > 0 or opened > 0:
        if left > 0 and (opened == 0 or r.random() < 0.5):
            out.append("(")
            opened += 1
            left -= 1
        else:
            out.append(")")
            opened -= 1
    return "".join(out)


@_task("P006", "parse_nested_parens", prelude=_TYPING)
def _gen_P006():
    r = _rng("P006")
    c = [
        "(()()) ((())) () ((())()())",
        "() (()) ((())) (((())))",
        "(()(())((())))",
        "()",
        "(((((((((())))))))))",
        "()()()",
        "() () ()",
        "(()) ()() (())(())",
        "((()))",
        "(()()()()) (((()))) ()",
    ]
    for _ in range(80):
        k = r.randint(1, 6)
        c.append(" ".join(_rand_balanced(r, r.randint(1, 12)) for _ in range(k)))
    for _ in range(5):
        c.append(" ".join(_rand_balanced(r, r.randint(50, 300)) for _ in range(r.randint(1, 4))))
    return [[x] for x in c], _ref_P006


# ---- P009 ----------------------------------------------------------------------------
def _ref_P009(numbers):
    out = []
    cur = None
    for x in numbers:
        cur = x if cur is None or x > cur else cur
        out.append(cur)
    return out


@_task("P009", "rolling_max", prelude=_TYPING)
def _gen_P009():
    r = _rng("P009")
    c = [
        [1, 2, 3, 2, 3, 4, 2], [], [5], [3, 2, 1], [-5, -3, -4, -10], [-1], [0, 0, 0],
        [1, 1, 1, 2, 2, 1], [4, 3, 2, 1, 0, -1], [10 ** 12, 5, 10 ** 13, -1], [-7, -7, -8, -6],
        [2, 4, 6, 8], [9, 1, 9, 1, 9],
    ]
    for _ in range(80):
        n = r.randint(0, 40)
        lo, hi = r.choice([(-10, 10), (-1000, 1000), (0, 5), (-50, -1)])
        c.append([r.randint(lo, hi) for _ in range(n)])
    c.append([r.randint(-10 ** 6, 10 ** 6) for _ in range(2000)])
    return [[x] for x in c], _ref_P009


# ---- P022 ----------------------------------------------------------------------------
def _ref_P022(values):
    return [v for v in values if type(v) is int]


@_task("P022", "filter_integers", prelude=_TYPING)
def _gen_P022():
    r = _rng("P022")
    c = [
        ["a", 3.14, 5], [1, 2, 3, "abc", {}, []], [], [4, {}, [], 23.2, 9, "adasd"],
        [3, "c", 3, 3, "a", "b"], ["x", "y"], [-5, 0, 7, -123456789012345678901234567890],
        [None, 1, None, 2], [(1, 2), 3, (4,)], [[1, 2], [3], 4], [{"a": 1}, 5, {1: 2}],
        [0.5, -2.5, 1.25], ["1", "2", 3], [0], [-1, "-1"], [3.14, 2.718, 0.001],
    ]
    pool = [0, 1, -1, 7, 100, -100, 2 ** 70, "a", "", "12", 3.14, -0.5, 0.001, 1e-5, 2.5,
            None, [], {}, [1, 2], {"k": 1}, (1, 2), (), [[3]], "x y"]
    for _ in range(80):
        n = r.randint(0, 15)
        c.append([r.choice(pool) for _ in range(n)])
    return [[x] for x in c], _ref_P022


# ---- P023 ----------------------------------------------------------------------------
@_task("P023", "strlen")
def _gen_P023():
    r = _rng("P023")
    c = ["", "abc", " ", "  ", "\n", "\t\n ", "a b c", "hello world", "héllo", "日本語", "a\U0001F600b",
         "\U0001F600" * 5, "x" * 1000, "0123456789", "a\x00b", "tab\there", "line\nbreak", "ünï"]
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 !@#$%^&*()_+-=[]{};:,.<>/?\n\t"
    for _ in range(60):
        c.append("".join(r.choice(alphabet) for _ in range(r.randint(0, 80))))
    c.append("z" * 100000)
    return [[x] for x in c], lambda s: len(s)


# ---- P032 ----------------------------------------------------------------------------
_POLY_SRC = '''import math


def poly(xs: list, x: float):
    """
    Evaluates polynomial with coefficients xs at point x.
    return xs[0] + xs[1] * x + xs[1] * x^2 + .... xs[n] * x^n
    """
    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])
'''


def _check_P032(args, got):
    xs = args[0]
    if type(got) not in (int, float):
        return False
    x = float(got)
    if math.isnan(x) or math.isinf(x):
        return False
    try:
        val = sum(c * math.pow(x, i) for i, c in enumerate(xs))
        scale = sum(abs(c) * math.pow(abs(x), i) for i, c in enumerate(xs))
    except (OverflowError, ValueError):
        return False
    return abs(val) < 1e-4 + 1e-10 * scale


@_task("P032", "find_zero", prelude=_POLY_SRC, check=_check_P032)
def _gen_P032():
    r = _rng("P032")
    c = [[1, 2], [-6, 11, -6, 1], [5, 1], [0, 1], [-1000, 1], [123456, 1], [1, 0, 0, 1], [-8, 0, 0, 1],
         [0, 0, 0, 1], [3, -2], [-3, 2], [1, 1, 1, 1], [1, 2, 3, 4], [-1, 0, 0, 0, 0, 1], [2, 0, 1, 1],
         [0.5, 1.5], [-2.5, 0, 0, 0.5], [10, -10], [-10, 10, -10, 10, -10, 10], [7, 0, 0, 0, 0, 0, 0, 1],
         [1, -3, 3, -1], [-60, 47, -12, 1], [4, 4, 1, 1], [-5, 0, 3, 1, 0, 2]]
    for _ in range(100):
        n = 2 * r.randint(1, 4)
        xs = []
        for _ in range(n):
            v = r.randint(-10, 10)
            xs.append(v if v != 0 else 1)
        c.append(xs)
    for _ in range(25):
        n = 2 * r.randint(1, 5)
        xs = [r.randint(-20, 20) for _ in range(n)]
        while xs[-1] == 0:
            xs[-1] = r.randint(-20, 20)
        c.append(xs)
    for _ in range(15):
        n = 2 * r.randint(1, 3)
        xs = [round(r.uniform(-5, 5), 2) for _ in range(n)]
        while abs(xs[-1]) < 0.5:
            xs[-1] = round(r.uniform(-5, 5), 2)
        c.append(xs)
    return [[x] for x in c], None


# ---- P039 ----------------------------------------------------------------------------
_PRIME_FIBS = [2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437, 2971215073]


@_task("P039", "prime_fib", timeout=15.0)
def _gen_P039():
    return [[i + 1] for i in range(len(_PRIME_FIBS))], (lambda n: _PRIME_FIBS[n - 1])


# ---- P052 ----------------------------------------------------------------------------
def _ref_P052(l, t):
    return all(x < t for x in l)


@_task("P052", "below_threshold")
def _gen_P052():
    r = _rng("P052")
    c = [([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5), ([], 5), ([], -5), ([5], 5), ([4], 5), ([6], 5),
         ([1, 2, 3], 3), ([1, 2, 3], 4), ([-1, -2, -3], 0), ([-1, -2, -3], -1), ([-1, -2, -3], -3),
         ([0], 0), ([0], 1), ([1.5, 2.5], 2.5), ([1.5, 2.5], 2.6), ([1.5, 2], 2), ([100, 1, 1, 1], 100),
         ([1, 1, 1, 100], 100), ([1, 1, 1, 99], 100), ([10, 20, 30], 5), ([3, 3, 3], 3), ([3, 3, 3], 4)]
    for _ in range(100):
        n = r.randint(0, 15)
        l = [r.randint(-20, 20) for _ in range(n)]
        t = r.randint(-5, 25)
        c.append((l, t))
    for _ in range(30):  # boundary-heavy: threshold taken from the list itself or max+1
        n = r.randint(1, 10)
        l = [r.randint(-20, 20) for _ in range(n)]
        c.append((l, r.choice([max(l), max(l) + 1, min(l), max(l) - 1])))
    return [list(x) for x in c], _ref_P052


# ---- P063 ----------------------------------------------------------------------------
def _ref_P063(n):
    a, b, c = 0, 0, 1
    if n == 0:
        return 0
    if n == 1:
        return 0
    for _ in range(n - 2):
        a, b, c = b, c, a + b + c
    return c


@_task("P063", "fibfib", timeout=10.0)
def _gen_P063():
    ns = list(range(0, 61)) + [75, 100, 150, 200, 250]
    return [[n] for n in ns], _ref_P063


# ---- P076 ----------------------------------------------------------------------------
def _ref_P076(x, n):
    if n == 1:
        return x == 1
    p = 1
    while p < x:
        p *= n
    return p == x


@_task("P076", "is_simple_power")
def _gen_P076():
    r = _rng("P076")
    c = [(1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3), (1, 1), (1, 2), (1, 100), (2, 1), (4, 2), (9, 3),
         (16, 4), (16, 2), (27, 3), (81, 3), (243, 3), (125, 5), (1000, 10), (999, 10), (1001, 10),
         (64, 4), (64, 8), (64, 2), (64, 3), (63, 2), (65, 2), (6, 2), (12, 2), (10, 10), (100, 10),
         (3 ** 20, 3), (3 ** 20 + 1, 3), (3 ** 20 - 1, 3), (2 ** 40, 2), (2 ** 40 + 1, 2), (5 ** 17, 5),
         (7 ** 14, 7), (7 ** 14, 49), (7 ** 14, 343), (7 ** 14, 7 ** 5), (10 ** 12, 10), (10 ** 12, 100),
         (10 ** 12 + 1, 10), (6 ** 9, 6), (6 ** 9, 36), (6 ** 9, 216), (2, 3), (3, 3), (4, 3), (9, 2),
         (128, 2), (127, 2), (129, 2), (1024, 32), (1024, 4), (1024, 8), (1024, 3), (59049, 3), (59048, 3),
         (59050, 3), (1, 7), (7, 7), (49, 7), (50, 7), (48, 7), (15, 15), (225, 15), (226, 15)]
    for x in range(1, 70):
        for n in range(1, 9):
            c.append((x, n))
    for _ in range(40):
        n = r.randint(2, 30)
        k = r.randint(0, 12)
        x = n ** k + r.choice([0, 0, 0, 1, -1, 2]) if n ** k > 3 else n ** k
        c.append((max(x, 1), n))
    seen, out = set(), []
    for t in c:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return [list(x) for x in out], _ref_P076


# ---- P099 ----------------------------------------------------------------------------
def _ref_P099(value):
    return int(Decimal(value).quantize(Decimal(1), rounding=ROUND_HALF_UP))


@_task("P099", "closest_integer")
def _gen_P099():
    r = _rng("P099")
    c = ["10", "15.3", "14.5", "-14.5", "0", "0.5", "-0.5", "1.5", "2.5", "-2.5", "-1.5", "-0.4", "0.4",
         "-0.0", "0.0", "99.9", "-99.9", "1.49", "1.51", "-1.49", "-1.51", "2.4999", "2.5001", "1000000.5",
         "-1000000.5", "123456789", "-123456789", "7.0", "-7.0", "3.50", "-3.50", "100.5", "99.5", "0.51",
         "-0.51", "-1", "1", "-10", "13.5", "-13.5", "3.5", "-3.5", "4.5", "-4.5", "0.49", "-0.49",
         "15.49", "15.51", "-15.49", "-15.51", "1234567.5", "-1234567.5", "8.999", "-8.999", "0.001",
         "-0.001", "999999999999", "-999999999999", "2.675", "1.005", "0.1", "0.9", "-0.9", "-0.1",
         "5.50000", "-5.50000", "6.4999", "-6.4999", "10.5", "11.5", "12.5", "-10.5", "-11.5", "-12.5"]
    for _ in range(80):
        ip = r.randint(0, 10 ** r.choice([1, 2, 4, 6]))
        sgn = r.choice(["", "-"])
        kind = r.random()
        if kind < 0.35:
            s = "%s%d.5" % (sgn, ip)
        elif kind < 0.5:
            s = "%s%d" % (sgn, ip)
        else:
            s = "%s%d.%d" % (sgn, ip, r.randint(0, 999))
            if r.random() < 0.3:
                s += str(r.randint(0, 9))
        c.append(s)
    return [[x] for x in c], _ref_P099


# ---- P102 ----------------------------------------------------------------------------
def _ref_P102(x, y):
    for v in range(y, x - 1, -1):
        if v % 2 == 0:
            return v
    return -1


@_task("P102", "choose_num")
def _gen_P102():
    r = _rng("P102")
    c = [(12, 15), (13, 12), (33, 12354), (5234, 5233), (6, 29), (27, 10), (7, 7), (546, 546), (8, 8),
         (1, 1), (1, 2), (2, 2), (1, 3), (2, 3), (3, 4), (3, 5), (1000, 1001), (1001, 1001), (1001, 1002)]
    for x in range(1, 13):
        for y in range(1, 13):
            c.append((x, y))
    for _ in range(60):
        x = r.randint(1, 10 ** r.choice([2, 3, 5]))
        y = x + r.randint(-5, 10 ** r.choice([1, 3, 5]))
        c.append((x, max(y, 1)))
    for _ in range(10):
        x = r.randint(10 ** 9, 10 ** 12)
        c.append((x, x + r.randint(0, 3)))
    seen, out = set(), []
    for t in c:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return [list(x) for x in out], _ref_P102


# ---- P112 ----------------------------------------------------------------------------
def _ref_P112(s, c):
    res = "".join(ch for ch in s if ch not in c)
    return (res, res == res[::-1])


@_task("P112", "reverse_delete")
def _gen_P112():
    r = _rng("P112")
    c = [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"), ("dwik", "w"), ("a", "a"), ("", ""),
         ("", "abc"), ("abc", ""), ("aba", ""), ("abba", "x"), ("abc", "abc"), ("abcba", "c"),
         ("abcba", "a"), ("abcba", "b"), ("abcba", "d"), ("racecar", "r"), ("racecar", "e"), ("Aa", "a"),
         ("Aa", "A"), ("AbBa", "b"), ("ab ba", " "), ("a b", " "), ("mississippi", "s"), ("mississippi", "ip"),
         ("zzz", "z"), ("zzz", "y"), ("hello", "l"), ("hello", "lo"), ("noon", "n"), ("noon", "o"),
         ("level", "ll"), ("abccba", "aa"), ("abcd", "dcba"), ("xyzzyx", "zz"), ("x", "y"), ("ab", "a"),
         ("a1b2b1a", "2"), ("a1b2b1a", "1"), ("ab-ba", "-"), ("Abc!cbA", "!"), ("caabc", "b"), ("caabc", "c")]
    alpha = "abc"
    for _ in range(100):
        s = "".join(r.choice(alpha) for _ in range(r.randint(0, 12)))
        cc = "".join(r.choice("abcd") for _ in range(r.randint(0, 3)))
        c.append((s, cc))
    for _ in range(40):  # palindromes with junk characters inserted
        half = "".join(r.choice("abcd") for _ in range(r.randint(0, 8)))
        mid = r.choice(["", "a", "b"])
        pal = half + mid + half[::-1]
        junk = r.choice("xyz")
        s = "".join(ch + (junk if r.random() < 0.3 else "") for ch in pal)
        c.append((s, junk))
    for _ in range(20):
        s = "".join(r.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(r.randint(20, 60)))
        cc = "".join(r.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(r.randint(0, 10)))
        c.append((s, cc))
    return [list(x) for x in c], _ref_P112


# ---- P123 ----------------------------------------------------------------------------
def _ref_P123(n):
    odds = set()
    while True:
        if n % 2 == 1:
            odds.add(n)
        if n == 1:
            break
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    return sorted(odds)


@_task("P123", "get_odd_collatz")
def _gen_P123():
    ns = list(range(1, 201)) + [27, 97, 871, 6171, 77671, 837799, 10 ** 6, 999999, 1000, 4096, 4095,
                                12345, 54321, 65535, 65536]
    return [[n] for n in ns], _ref_P123


# ---- P124 ----------------------------------------------------------------------------
_MAXD = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def _ref_P124(date):
    if len(date) != 10:
        return False
    if date[2] != "-" or date[5] != "-":
        return False
    m, d, y = date[:2], date[3:5], date[6:]
    for part in (m, d, y):
        if not all(ch in "0123456789" for ch in part):
            return False
    m, d = int(m), int(d)
    if not 1 <= m <= 12:
        return False
    return 1 <= d <= _MAXD[m - 1]


@_task("P124", "valid_date")
def _gen_P124():
    r = _rng("P124")
    c = ["03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020", "06/04/2020", "01-01-2007", "03-32-2011", "",
         "04-31-3000", "06-06-2005", "21-31-2000", "04-12-2003", "04122003", "20030412", "2003-04", "2003-04-12",
         "04-2003", "04-30-2020", "04-30-2021", "02-29-2000", "02-29-2001", "02-29-2019", "02-30-2000",
         "02-31-2000", "02-28-2001", "02-01-1999", "02-00-2000", "00-10-2000", "13-10-2000", "00-00-2000",
         "12-31-1999", "12-32-1999", "12-00-1999", "11-30-1999", "11-31-1999", "09-30-2010", "09-31-2010",
         "10-31-2010", "10-32-2010", "07-31-2010", "08-31-2010", "05-31-2010", "05-32-2010", "01-31-2010",
         "01-32-2010", "03-31-2010", "06-30-2010", "06-31-2010", "04-31-2010", "99-99-9999", "abcdefghij",
         "aa-bb-cccc", "01-xx-2000", "xx-01-2000", "01-01-abcd", "0a-01-2000", "01-0b-2000", "12-12-12-12",
         "12-12", "12-12-", "-12-12-2000", "12-12-2000-", "12--2000", "04_12_2003", "04-12/2003",
         "04/12-2003", "04.12.2003", "04 12 2003", "12-31-2000", "12-30-2000", "10-10-1010", "05-05-5555",
         "07-04-1776", "01-15-3000", "11-11-1111"]
    for m in range(1, 13):
        for d in (1, 2, 9, 10, 15, _MAXD[m - 1] - 1, _MAXD[m - 1], _MAXD[m - 1] + 1, 32, 99, 0):
            y = r.choice([1000, 1500, 1900, 1999, 2000, 2001, 2004, 2020, 2100, 2400, 2999, 9999, 3000])
            c.append("%02d-%02d-%04d" % (m, d, y))
    for _ in range(40):
        c.append("%02d-%02d-%04d" % (r.randint(0, 14), r.randint(0, 35), r.randint(1000, 9999)))
    seen, out = set(), []
    for s in c:
        if s not in seen:
            seen.add(s)
            out.append(s)
    return [[x] for x in out], _ref_P124


# ---- P126 ----------------------------------------------------------------------------
def _ref_P126(lst):
    for i in range(1, len(lst)):
        if lst[i] < lst[i - 1]:
            return False
    return all(lst.count(v) <= 2 for v in set(lst))


@_task("P126", "is_sorted")
def _gen_P126():
    r = _rng("P126")
    c = [[5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6, 7], [1, 3, 2, 4, 5, 6, 7],
         [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4], [], [0], [1, 1], [1, 1, 1], [3, 3], [2, 1], [1, 2], [1, 1, 2],
         [1, 2, 2], [1, 2, 2, 2], [2, 2, 1], [1, 2, 1], [1, 1, 2, 2, 3, 3], [1, 1, 2, 2, 3, 3, 3],
         [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [9, 8, 7], [5, 5, 5, 5], [1, 2, 3, 3, 3], [1, 2, 3, 4, 3],
         [10, 20, 30, 40], [10, 20, 30, 25], [1, 3, 3], [4, 4, 5, 5, 6, 6, 7, 7], [4, 4, 5, 5, 6, 6, 7, 7, 7],
         [100, 200], [200, 100], [1, 2, 3, 2], [7, 7, 8], [7, 8, 8], [7, 8, 8, 8], [7, 7, 7, 8], [6, 7, 7, 6]]
    for _ in range(60):  # sorted, each value 1..2 times (True)
        vals = sorted(r.sample(range(0, 40), r.randint(1, 10)))
        lst = []
        for v in vals:
            lst += [v] * r.choice([1, 1, 2])
        c.append(lst)
    for _ in range(40):  # sorted, some value 3+ times (False)
        vals = sorted(r.sample(range(0, 40), r.randint(1, 8)))
        lst = []
        for v in vals:
            lst += [v] * r.choice([1, 2, 3, 4])
        c.append(lst)
    for _ in range(40):  # random lists
        c.append([r.randint(0, 6) for _ in range(r.randint(1, 8))])
    for _ in range(20):  # sorted then one swap
        lst = sorted(r.sample(range(0, 100), r.randint(2, 12)))
        i = r.randrange(len(lst) - 1)
        lst[i], lst[i + 1] = lst[i + 1], lst[i]
        c.append(lst)
    return [[x] for x in c], _ref_P126


# ---- P127 ----------------------------------------------------------------------------
def _is_prime(n):
    if n < 2:
        return False
    i = 2
    while i * i <= n:
        if n % i == 0:
            return False
        i += 1
    return True


def _ref_P127(a, b):
    lo, hi = max(a[0], b[0]), min(a[1], b[1])
    return "YES" if hi - lo >= 2 and _is_prime(hi - lo) else "NO"


@_task("P127", "intersection")
def _gen_P127():
    r = _rng("P127")
    c = [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)), ((1, 3), (2, 4)), ((1, 5), (3, 10)),
         ((0, 0), (0, 0)), ((5, 5), (5, 5)), ((1, 10), (1, 10)), ((1, 8), (1, 8)), ((1, 2), (3, 4)),
         ((3, 4), (1, 2)), ((0, 2), (0, 2)), ((0, 3), (0, 3)), ((0, 4), (0, 4)), ((0, 5), (0, 5)),
         ((0, 7), (-10, 10)), ((-10, 10), (0, 9)), ((-10, -3), (-9, 0)), ((-5, -2), (-4, -1)),
         ((-2, 2), (-2, 2)), ((-3, 3), (-3, 3)), ((2, 3), (2, 3)), ((2, 4), (3, 7)), ((10, 20), (15, 30)),
         ((10, 20), (13, 30)), ((-100, 100), (-100, 100)), ((-50, 50), (-47, 47)), ((0, 1000), (1, 998)),
         ((0, 1000), (3, 1000)), ((1, 1), (1, 1)), ((1, 1), (2, 2)), ((-1, -1), (-1, -1)),
         ((0, 100), (100, 200)), ((0, 100), (99, 200)), ((0, 100), (98, 200)), ((0, 100), (97, 200))]
    for L in range(0, 40):
        c.append(((5, 5 + L), (5, 5 + L + 3)))
        c.append(((-20, -20 + L + 4), (-20 + 4, 40)))
    for _ in range(150):
        a1 = r.randint(-30, 30)
        a2 = a1 + r.randint(0, 40)
        b1 = r.randint(-30, 30)
        b2 = b1 + r.randint(0, 40)
        c.append(((a1, a2), (b1, b2)))
    for _ in range(25):
        a1 = r.randint(-10 ** 6, 10 ** 6)
        a2 = a1 + r.randint(0, 10 ** 6)
        b1 = r.randint(a1 - 10, a2)
        b2 = b1 + r.randint(0, 10 ** 6)
        c.append(((a1, a2), (b1, b2)))
    c.append(((0, 1000003), (0, 1000003)))     # length is prime
    c.append(((0, 1000004), (0, 1000004)))
    seen, out = set(), []
    for t in c:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return [[x[0], x[1]] for x in out], _ref_P127


# ---- P128 ----------------------------------------------------------------------------
def _ref_P128(arr):
    if not arr:
        return None
    s = 1
    for v in arr:
        if v == 0:
            s = 0
            break
        if v < 0:
            s = -s
    return s * sum(abs(v) for v in arr)


@_task("P128", "prod_signs")
def _gen_P128():
    r = _rng("P128")
    c = [[1, 2, 2, -4], [0, 1], [], [0], [5], [-5], [-1, -1], [-1, -1, -1], [1, 1, 1], [-3, 0, 4], [0, 0, 0],
         [1, -2, 3, -4, 5, -6], [1, -2, 3, -4, 5], [10 ** 9, -10 ** 9], [-7, 0], [0, -7], [2, 0, -2],
         [-1, 2, -3, 4, -5, 6, -7], [100, 200, 300], [-100, -200, -300], [1, 2, 3, 4, 5, 0], [-9, -9, 9, 9],
         [-128, 0, 127], [1, -1], [-1, 1], [-1], [1], [0, 1, 2], [-2, -3, -4, 5, 0, 6]]
    for _ in range(100):
        n = r.randint(1, 12)
        lo, hi = r.choice([(-5, 5), (-20, 20), (-1000, 1000), (-3, 10), (1, 9), (-9, -1)])
        c.append([r.randint(lo, hi) for _ in range(n)])
    for _ in range(10):
        c.append([r.randint(-10 ** 6, 10 ** 6) or 1 for _ in range(r.randint(20, 200))])
    return [[x] for x in c], _ref_P128


# ---- P135 ----------------------------------------------------------------------------
def _ref_P135(arr):
    res = -1
    for i in range(1, len(arr)):
        if arr[i] < arr[i - 1]:
            res = i
    return res


@_task("P135", "can_arrange")
def _gen_P135():
    r = _rng("P135")
    c = [[1, 2, 4, 3, 5], [1, 2, 3], [], [7], [2, 1], [1, 2], [3, 2, 1], [1, 3, 2], [2, 1, 3], [3, 1, 2],
         [2, 3, 1], [1, 2, 4, 5], [4, 8, 5, 7, 3], [1, 4, 2, 5, 6, 7, 8, 9, 10], [1, 2, 4, 5], [-3, -2, -5, -1],
         [10, 9, 8, 7, 6, 5], [1, 2, 3, 4, 5, 6, 7, 8, 9, 10], [5, 1, 2, 3, 4], [1, 2, 3, 4, 0], [1, 5, 2, 6, 3, 7],
         [0, -1], [-1, 0], [100, 50, 200, 150], [1, 2, 3, 10, 4, 5, 6], [1, 2, 3, 10, 4, 5, 6, 7, 8, 9]]
    for _ in range(100):
        n = r.randint(1, 12)
        lst = r.sample(range(-30, 60), n)
        c.append(lst)
    for _ in range(30):  # mostly sorted with a few inversions
        n = r.randint(2, 15)
        lst = sorted(r.sample(range(-50, 100), n))
        for _ in range(r.randint(0, 2)):
            i, j = r.randrange(n), r.randrange(n)
            lst[i], lst[j] = lst[j], lst[i]
        c.append(lst)
    for _ in range(5):
        lst = r.sample(range(0, 10000), 500)
        c.append(lst)
    return [[x] for x in c], _ref_P135


# --------------------------------------------------------------------------------------
# execution
# --------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def _prepared(tid):
    t = _TASKS[tid]
    cases, ref = t["gen"]()
    # expected values (computed in the parent) -- deep copies are given to the reference
    expected = None
    if ref is not None:
        expected = [ref(*_copy_args(a)) for a in cases]
    enc_cases = [[_enc(a) for a in args] for args in cases]
    return cases, expected, enc_cases


def _copy_args(args):
    return [_dec(_enc(a)) for a in args]


def _limits(cpu_seconds):
    def f():
        try:
            import resource
            resource.setrlimit(resource.RLIMIT_AS, (4 << 30, 4 << 30))
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 1))
            resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        except Exception:
            pass
    return f


def _run_child(code, prelude, func, enc_cases, timeout):
    tmp = tempfile.mkdtemp(prefix="vgrade_")
    proc = None
    try:
        spec_path = os.path.join(tmp, "spec.json")
        out_path = os.path.join(tmp, "out.json")
        runner_path = os.path.join(tmp, "runner.py")
        with open(runner_path, "w", encoding="utf-8") as fh:
            fh.write(_RUNNER)
        with open(spec_path, "w", encoding="utf-8") as fh:
            json.dump({"code": code, "prelude": prelude, "func": func, "cases": enc_cases}, fh)
        env = dict(os.environ)
        env.update({"PYTHONHASHSEED": "0", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                    "MKL_NUM_THREADS": "1"})
        proc = subprocess.Popen(
            [sys.executable, "-I", runner_path, spec_path, out_path],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            cwd=tmp, env=env, start_new_session=True,
            preexec_fn=_limits(int(timeout) + 2),
        )
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return None
        if not os.path.exists(out_path):
            return None
        with open(out_path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    finally:
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
            try:
                proc.kill()
            except Exception:
                pass
            try:
                proc.wait(timeout=2)
            except Exception:
                pass
        shutil.rmtree(tmp, ignore_errors=True)


def _verify(task_id, code):
    if task_id not in _TASKS:
        return "FAIL"
    if isinstance(code, bytes):
        code = code.decode("utf-8", "replace")
    if not isinstance(code, str):
        return "FAIL"
    t = _TASKS[task_id]
    # (syntax errors etc. are detected inside the child process, never in this one)
    cases, expected, enc_cases = _prepared(task_id)
    res = _run_child(code, t["prelude"], t["func"], enc_cases, t["timeout"])
    if not res or "results" not in res:
        return "FAIL"
    results = res["results"]
    if len(results) != len(cases):
        return "FAIL"
    for i, rr in enumerate(results):
        if not rr.get("ok"):
            return "FAIL"
        got = _dec(rr["v"])
        if t["check"] is not None:
            if not t["check"](cases[i], got):
                return "FAIL"
        else:
            if not _eq(expected[i], got, t["tol"]):
                return "FAIL"
    return "PASS"


def verify(task_id, code):
    try:
        return _verify(task_id, code)
    except BaseException:
        return "FAIL"
