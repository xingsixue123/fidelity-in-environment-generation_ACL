"""Hidden grader for the function-level tasks of batch_1.

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design
------
* Every task has a reference implementation (written here, independent of any
  submission), a deterministic list of test inputs and a judge that decides
  whether the value returned by the submission is acceptable.
* The submission is NEVER executed in this process.  It is written to a fresh
  temp directory and run by a small runner script in a separate interpreter
  (`sys.executable -I`), with a wall clock timeout, per-call alarm, address
  space / cpu / file size limits, stdin/stdout/stderr detached.
* The runner only receives the *inputs*.  It sends back a type tagged, JSON
  encoded copy of every returned value; the expected values and the comparison
  stay in this process.
* Any crash, missing function, syntax error, timeout, wrong value or wrong
  type -> "FAIL".  `verify` never raises.

See DECISIONS.md for the per task decisions (valid inputs, tolerances, ...).
"""
import json
import math
import os
import pickle
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction

TOTAL_TIMEOUT = 20.0   # seconds, whole submission (all test calls)
CASE_TIMEOUT = 6       # seconds, a single call to the submitted function

# --------------------------------------------------------------------------
# Runner executed in the child interpreter
# --------------------------------------------------------------------------
_RUNNER = r'''
import sys, os, json, pickle, signal, builtins

CASE_TIMEOUT = %(case_timeout)d


class _Timeout(BaseException):
    pass


def _alarm(signum, frame):
    raise _Timeout()


def _limits():
    try:
        import resource
    except Exception:
        return
    for name, val in (("RLIMIT_AS", 4 << 30), ("RLIMIT_CPU", 40),
                      ("RLIMIT_FSIZE", 32 << 20), ("RLIMIT_CORE", 0)):
        try:
            res = getattr(resource, name)
            resource.setrlimit(res, (val, val))
        except Exception:
            pass


def enc(x, depth=0):
    if depth > 40:
        return ["other", "too deep"]
    if x is None:
        return ["none"]
    np = sys.modules.get("numpy")
    if np is not None:
        try:
            if isinstance(x, np.generic):
                x = x.item()
        except Exception:
            return ["other", "numpy"]
    if isinstance(x, bool):
        return ["bool", bool(x)]
    if isinstance(x, int):
        try:
            return ["int", str(int(x))]
        except Exception:
            return ["other", "bigint"]
    if isinstance(x, float):
        return ["float", repr(float(x))]
    if isinstance(x, str):
        return ["str", str.__str__(x)]
    if isinstance(x, (list, tuple)):
        if len(x) > 300000:
            return ["other", "too long"]
        kind = "list" if isinstance(x, list) else "tuple"
        return [kind, [enc(e, depth + 1) for e in x]]
    return ["other", type(x).__name__]


def main():
    workdir = sys.argv[1]
    _limits()
    with open(os.path.join(workdir, "task.pkl"), "rb") as f:
        task = pickle.load(f)
    with open(os.path.join(workdir, "sub.py"), "rb") as f:
        src = f.read()
    out_path = os.path.join(workdir, "out.json")

    devnull = open(os.devnull, "w")
    sys.stdout = devnull
    sys.stderr = devnull
    signal.signal(signal.SIGALRM, _alarm)

    def finish(payload):
        with open(out_path, "w") as fo:
            json.dump(payload, fo)

    ns = {"__name__": "submission", "__builtins__": builtins}
    try:
        signal.setitimer(signal.ITIMER_REAL, 10)
        exec(compile(task["preamble"], "<statement>", "exec"), ns)
        exec(compile(src, "<submission>", "exec"), ns)
        signal.setitimer(signal.ITIMER_REAL, 0)
        fn = ns.get(task["fname"])
        if not callable(fn):
            finish({"status": "missing"})
            return
    except BaseException as e:
        try:
            signal.setitimer(signal.ITIMER_REAL, 0)
        except Exception:
            pass
        finish({"status": "load_error", "error": type(e).__name__})
        return

    results = []
    status = "ok"
    for blob in task["cases"]:
        args = pickle.loads(blob)
        try:
            signal.setitimer(signal.ITIMER_REAL, CASE_TIMEOUT)
            r = fn(*args)
            signal.setitimer(signal.ITIMER_REAL, 0)
            results.append(enc(r))
        except BaseException as e:
            try:
                signal.setitimer(signal.ITIMER_REAL, 0)
            except Exception:
                pass
            status = "error"
            results.append(["error", type(e).__name__])
            break
    finish({"status": status, "results": results})


main()
''' % {"case_timeout": CASE_TIMEOUT}


# --------------------------------------------------------------------------
# Decoding / comparing returned values
# --------------------------------------------------------------------------
class _Other(object):
    """Value of a type that is not a plain python scalar / list / tuple."""

    def __init__(self, name):
        self.name = name


def _dec(e):
    k = e[0]
    if k == "none":
        return None
    if k == "bool":
        return bool(e[1])
    if k == "int":
        return int(e[1])
    if k == "float":
        return float(e[1])
    if k == "str":
        return e[1]
    if k == "list":
        return [_dec(x) for x in e[1]]
    if k == "tuple":
        return tuple(_dec(x) for x in e[1])
    return _Other(e[1] if len(e) > 1 else "?")


def _strict_eq(a, b):
    """Equal value AND equal type (True != 1, 2.0 != 2, tuple != list)."""
    if type(a) is not type(b):
        return False
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(_strict_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, float):
        return a == b or (a != a and b != b)
    if isinstance(a, _Other):
        return False
    return a == b


def _ref_judge(ref, eq=_strict_eq):
    def judge(args, actual):
        return eq(actual, ref(*args))
    return judge


def _is_prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    i = 3
    while i * i <= n:
        if n % i == 0:
            return False
        i += 2
    return True


# --------------------------------------------------------------------------
# P000 has_close_elements
# --------------------------------------------------------------------------
def _ref_000(numbers, threshold):
    s = sorted(numbers)
    for i in range(len(s) - 1):
        if s[i + 1] - s[i] < threshold:
            return True
    return False


def _spec_000():
    r = random.Random(1000)
    c = []
    c.append(([1.0, 2.0, 3.0], 0.5))
    c.append(([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3))
    c.append(([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.3))
    c.append(([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.05))
    c.append(([1.0, 2.0, 5.9, 4.0, 5.0], 0.95))
    c.append(([1.0, 2.0, 5.9, 4.0, 5.0], 0.8))
    c.append(([1.0, 2.0, 3.0, 4.0, 5.0, 2.0], 0.1))
    c.append(([1.1, 2.2, 3.1, 4.1, 5.1], 1.0))
    c.append(([1.1, 2.2, 3.1, 4.1, 5.1], 0.5))
    c.append(([], 0.5))
    c.append(([], 100.0))
    c.append(([7.0], 0.5))
    c.append(([7.0], 100.0))
    c.append(([1.0, 1.0], 0.5))
    c.append(([1.0, 1.0], 1e-9))
    c.append(([1.0, 1.0], 0.0))          # distance 0 is not < 0
    c.append(([0.0, 1.0], 1.0))          # exactly threshold -> not closer
    c.append(([0.0, 1.0], 1.0000001))
    c.append(([0.0, 1.0], 0.9999999))
    c.append(([1.0, 2.0, 3.0], 1.0))
    c.append(([0, 5, 10], 5))
    c.append(([0, 5, 10], 5.5))
    c.append(([10, 0, 5], 5))
    c.append(([0.0, 0.5], 0.5))
    c.append(([0.1, 0.2], 0.1))
    c.append(([0.3, 0.1], 0.2))
    c.append(([-1.0, -1.5], 0.6))
    c.append(([-1.0, -1.5], 0.5))
    c.append(([-5, 5], 9))
    c.append(([-5, 5], 11))
    c.append(([1.0, 10.0, 20.0, 1.05], 0.1))       # close pair is first/last
    c.append(([1.0, 10.0, 20.0, 1.05], 0.01))
    c.append(([5.0, 1.0, 9.0, 1.5, 13.0], 0.6))    # non adjacent in input order
    c.append(([3, 1, 2], 1))
    c.append(([3, 1, 2], 2))
    c.append(([100.0, -100.0, 0.0], 99.9))
    c.append(([100.0, -100.0, 0.0], 100.1))
    c.append(([1e9, 1e9 + 1], 2.0))
    c.append(([1e9, 1e9 + 1], 1.0))
    # large, well separated (no early exit) -> no close pair / one close pair
    big = [i * 10.0 + r.random() for i in range(2000)]
    r.shuffle(big)
    c.append((list(big), 5.0))
    big2 = list(big) + [big[7] + 0.5]
    r.shuffle(big2)
    c.append((big2, 1.0))
    # random
    for _ in range(300):
        n = r.randint(0, 9)
        t = r.choice([0.01, 0.1, 0.3, 0.5, 1.0, 2.0, 5.0])
        if r.random() < 0.5:
            nums = [round(r.uniform(-20, 20), r.choice([1, 2, 3])) for _ in range(n)]
        else:
            # spread out values (gaps > t) -> expect False, then maybe perturb
            nums = [i * (t * 1.5 + 0.01) for i in range(n)]
            r.shuffle(nums)
            if n >= 2 and r.random() < 0.5:
                nums[r.randrange(n)] = nums[r.randrange(n)] + t * r.choice([0.5, 0.99, 1.01])
        c.append((nums, t))
    return dict(fname="has_close_elements", preamble="from typing import List\n",
                cases=c, judge=_ref_judge(_ref_000))


# --------------------------------------------------------------------------
# P002 truncate_number
# --------------------------------------------------------------------------
def _ref_002(x):
    return x - math.floor(x)


def _judge_002(args, actual):
    if type(actual) not in (int, float):
        return False
    return abs(actual - _ref_002(*args)) <= 1e-9


def _spec_002():
    r = random.Random(1002)
    vals = [3.5, 1.33, 0.5, 0.1, 0.25, 0.999999, 1.0, 2.0, 5.0, 100.25, 1234.5678,
            123.456, 3.14159265, 2.718281828, 1e-7 + 1, 7.0000001, 0.3, 10.1, 99.99,
            123456.789, 999999.999, 1000000.5, 0.000123, 42.42, 1e5 + 0.125, 8.875,
            15.7, 0.7, 12.3456789, 1.5e-5, 65536.00390625]
    for _ in range(80):
        vals.append(round(r.uniform(0.001, 1000), r.choice([1, 2, 3, 5, 8])))
    for _ in range(40):
        vals.append(r.uniform(0.0, 1e6))
    for _ in range(20):
        vals.append(r.uniform(0.0, 1.0))
    return dict(fname="truncate_number", preamble="", cases=[(float(v),) for v in vals],
                judge=_judge_002)


# --------------------------------------------------------------------------
# P006 parse_nested_parens
# --------------------------------------------------------------------------
def _ref_006(s):
    out = []
    for group in s.split():
        depth = best = 0
        for ch in group:
            if ch == "(":
                depth += 1
                best = max(best, depth)
            elif ch == ")":
                depth -= 1
        out.append(best)
    return out


def _rand_paren_group(r, pairs):
    """random balanced group with `pairs` pairs"""
    s = []
    opened = closed = 0
    while closed < pairs:
        if opened < pairs and (opened == closed or r.random() < 0.55):
            s.append("(")
            opened += 1
        else:
            s.append(")")
            closed += 1
    return "".join(s)


def _spec_006():
    r = random.Random(1006)
    c = [
        ("(()()) ((())) () ((())()())",),
        ("() (()) ((())) (((())))",),
        ("(()(())((())))",),
        ("()",), ("(())",), ("((()))",), ("()()()",), ("(())(())",), ("()(())()",),
        ("",), (" ",), ("   ",),
        ("() ()",), ("()  (())",), ("  ()  ((()))  ",), (" (()) ",), ("()   ()   ()",),
        ("(" * 300 + ")" * 300,),
        ("(" * 50 + ")" * 50 + " " + "()" * 100,),
        (" ".join(["()"] * 500),),
        ("(()()) ((())) () ((())()()) (((()))) ()()() (()(()(())))",),
    ]
    for _ in range(150):
        k = r.randint(1, 6)
        groups = [_rand_paren_group(r, r.randint(1, 8)) for _ in range(k)]
        s = ""
        if r.random() < 0.15:
            s += " "
        for i, g in enumerate(groups):
            s += g
            if i < k - 1:
                s += " " * (1 if r.random() < 0.8 else r.randint(2, 3))
        if r.random() < 0.15:
            s += " "
        c.append((s,))
    return dict(fname="parse_nested_parens", preamble="from typing import List\n",
                cases=c, judge=_ref_judge(_ref_006))


# --------------------------------------------------------------------------
# P009 rolling_max
# --------------------------------------------------------------------------
def _ref_009(nums):
    out = []
    cur = None
    for v in nums:
        cur = v if cur is None or v > cur else cur
        out.append(cur)
    return out


def _spec_009():
    r = random.Random(1009)
    c = [([1, 2, 3, 2, 3, 4, 2],), ([],), ([5],), ([1, 2, 3, 4],), ([4, 3, 2, 1],),
         ([3, 2, 3, 100, 3],), ([-3, -2, -5, -1, -9],), ([-1],), ([0, 0, 0],),
         ([-5, -5, -5],), ([2, 2, 2, 3, 3, 1],), ([10 ** 20, 1, 10 ** 20 + 1, 5],),
         ([7, 1],), ([1, 7],), ([1, 1],)]
    for _ in range(150):
        n = r.randint(0, 12)
        c.append(([r.randint(-20, 20) for _ in range(n)],))
    c.append(([r.randint(-10 ** 9, 10 ** 9) for _ in range(2000)],))
    c.append((list(range(2000)),))
    c.append((list(range(2000, 0, -1)),))
    return dict(fname="rolling_max", preamble="from typing import List, Tuple\n",
                cases=c, judge=_ref_judge(_ref_009))


# --------------------------------------------------------------------------
# P022 filter_integers
# --------------------------------------------------------------------------
def _ref_022(values):
    return [v for v in values if type(v) is int]


def _spec_022():
    r = random.Random(1022)
    # NOTE: booleans are deliberately never used as input values (ambiguous).
    c = [
        (["a", 3.14, 5],), ([1, 2, 3, "abc", {}, []],), ([],), ([1],), (["x"],),
        ([3.14],), ([5, 3.0],), ([2.0, 7, 4.0, 8],), ([[], {}, (), set()],),
        ([None, 1, None, 2],), ([-3, 0, 4],), (["1", "2", 3],),
        ([10 ** 30, 1e30, -10 ** 30],), ([1, [2], 3, (4,), {5: 6}, 7],),
        ([1j, 2, 3 + 4j],), ([b"1", 2],), ([float("inf"), float("nan"), 9],),
        ([[1, 2, 3]],), ([0, 0.0, "0"],), ([1, 1, 1, 2, 2],), (["a", "b", "c"],),
        ([-0.5, -1, 1e-3, 100],), ([1.5, 2.5, 3.5, 4],), ([{"a": 1}, 2, [3]],),
    ]
    pool = [0, 1, -1, 7, 42, 1000, -999, 2 ** 40, 3.14, 2.0, -0.5, 1e10, "a", "12",
            "", None, [], [1], {}, {"k": 1}, (), (1, 2), 2j, b"z"]
    for _ in range(120):
        n = r.randint(0, 10)
        c.append(([r.choice(pool) for _ in range(n)],))
    return dict(fname="filter_integers", preamble="from typing import List, Any\n",
                cases=c, judge=_ref_judge(_ref_022))


# --------------------------------------------------------------------------
# P023 strlen
# --------------------------------------------------------------------------
def _spec_023():
    c = [("",), ("abc",), ("a",), (" ",), ("  ",), ("hello world",), ("x" * 1000,),
         ("x" * 1000000,), ("a\nb",), ("a\tb\n",), ("\x00",), ("a\x00b",),
         ("héllo",), ("日本語",), ("\U0001F600",), ("\U0001F600a",),
         ("12345",), ("\\n",), ("'",), ('"',), ("a b c d",), ("0",),
         ("The quick brown fox jumps over the lazy dog",), ("\r\n",)]
    return dict(fname="strlen", preamble="", cases=c, judge=_ref_judge(len))


# --------------------------------------------------------------------------
# P032 find_zero
# --------------------------------------------------------------------------
def _poly(xs, x):
    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])


def _exact_poly(xs, x):
    """Exact value of the polynomial at the rational x (Horner, Fractions)."""
    acc = Fraction(0)
    for c in reversed(xs):
        acc = acc * x + Fraction(c)
    return acc


def _judge_032(args, actual):
    """Accept x if poly(x) is (numerically) zero:
    * |poly(x)| < 1e-4            (the usual HumanEval criterion), or
    * a true real root lies within 1e-6 * max(1, |x|) of x (exact sign change
      test) -- needed for steep polynomials where 1e-4 on the residual would
      demand more than 1e-10 accuracy on x.
    """
    if type(actual) not in (int, float):
        return False
    try:
        x = float(actual)
    except Exception:
        return False
    if not math.isfinite(x):
        return False
    xs = args[0]
    try:
        if abs(_poly(xs, x)) < 1e-4:
            return True
    except Exception:
        pass
    try:
        w = Fraction(1, 10 ** 6) * max(Fraction(1), abs(Fraction(x)))
        fx = Fraction(x)
        lo = _exact_poly(xs, fx - w)
        hi = _exact_poly(xs, fx + w)
        return lo == 0 or hi == 0 or ((lo < 0) != (hi < 0))
    except Exception:
        return False


def _spec_032():
    r = random.Random(1032)
    c = [
        ([1, 2],), ([-6, 11, -6, 1],), ([0, 1],), ([3, -2],), ([-1, 1],), ([1, 1],),
        ([5, 0, 0, 1],), ([-8, 0, 0, 1],), ([1, 0, 0, 0, 0, 1],), ([2, 3, 0, 0, 0, 1],),
        ([0, -1, 0, 2],),
        ([-100000, 1],), ([100000, -1],), ([200000, 2],), ([-300000, 3],),
        ([-1e9, 0, 0, 1],), ([1e9, 0, 0, 1],), ([-5, 0, 0, 0, 0, 1],),
        ([-2, 3, -3, 1],),
        ([-1, 0, 0, 0, 0, 0, 0, 1],), ([10, -3, 1, 2, 0, 0, 0, 1],),
        ([-3, 2, 1, 0, 0, 3],), ([0.5, 1.5],), ([-0.25, 0.5, 0, 1],),
    ]
    for _ in range(80):
        ncoeff = 2 * r.randint(1, 4)
        co = []
        for _ in range(ncoeff):
            v = r.randint(-10, 10)
            if v == 0:
                v = 1
            co.append(v)
        c.append((co,))
    for _ in range(25):
        ncoeff = 2 * r.randint(1, 3)
        co = [r.randint(-10, 10) for _ in range(ncoeff - 1)]
        co.append(r.choice([-3, -2, -1, 1, 2, 3, 5]))
        c.append((co,))
    return dict(fname="find_zero",
                preamble=("import math\n\n\n"
                          "def poly(xs: list, x: float):\n"
                          "    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])\n"),
                cases=c, judge=_judge_032)


# --------------------------------------------------------------------------
# P039 prime_fib
# --------------------------------------------------------------------------
_PRIME_FIB = [2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437, 2971215073]


def _ref_039(n):
    return _PRIME_FIB[n - 1]


def _spec_039():
    r = random.Random(1039)
    order = list(range(1, 12))
    shuffled = order[:]
    r.shuffle(shuffled)
    seq = order + shuffled + [1, 11, 5, 5, 10, 2]
    return dict(fname="prime_fib", preamble="", cases=[(n,) for n in seq],
                judge=_ref_judge(_ref_039))


# --------------------------------------------------------------------------
# P052 below_threshold
# --------------------------------------------------------------------------
def _ref_052(l, t):
    return all(v < t for v in l)


def _spec_052():
    r = random.Random(1052)
    c = [([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5), ([], 5), ([], -5), ([5], 5), ([4], 5),
         ([6], 5), ([1, 2, 3], 3), ([1, 2, 3], 4), ([3, 2, 1], 3), ([3, 2, 1], 4),
         ([-1, -2, -3], 0), ([-1, -2, -3], -1), ([-1, -2, -3], -3), ([0], 0), ([0], 1),
         ([1.5, 2.5], 2.6), ([1.5, 2.6], 2.6), ([1.5, 2.5], 2.5), ([100, 200, 300], 301),
         ([100, 200, 300], 300), ([5, 5, 5], 5), ([5, 5, 5], 6), ([10 ** 12], 10 ** 12 + 1),
         ([10 ** 12], 10 ** 12), ([-10 ** 12, 1], 2), ([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 10),
         ([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 11), ([11, 2, 3], 10), ([2, 3, 11], 10),
         (list(range(5000)), 5000), (list(range(5000)), 4999), ([0] * 5000, 1)]
    for _ in range(200):
        n = r.randint(0, 8)
        lst = [r.randint(-10, 10) for _ in range(n)]
        t = r.randint(-10, 12)
        c.append((lst, t))
    return dict(fname="below_threshold", preamble="", cases=c, judge=_ref_judge(_ref_052))


# --------------------------------------------------------------------------
# P063 fibfib
# --------------------------------------------------------------------------
def _ref_063(n):
    a, b, c = 0, 0, 1
    if n == 0:
        return a
    if n == 1:
        return b
    for _ in range(n - 2):
        a, b, c = b, c, a + b + c
    return c


def _spec_063():
    seq = list(range(0, 21)) + [25, 40, 41, 50, 64, 100, 150, 200, 300, 5, 1, 0, 14, 8, 2]
    return dict(fname="fibfib", preamble="", cases=[(n,) for n in seq],
                judge=_ref_judge(_ref_063))


# --------------------------------------------------------------------------
# P076 is_simple_power
# --------------------------------------------------------------------------
def _ref_076(x, n):
    if n == 1:
        return x == 1
    if x < 1:
        return False
    p = 1
    while p < x:
        p *= n
    return p == x


def _spec_076():
    r = random.Random(1076)
    c = [(1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3), (1, 1), (1, 2), (1, 100),
         (0, 5), (0, 1), (0, 2), (16, 2), (27, 3), (81, 3), (80, 3), (243, 3), (244, 3),
         (100, 10), (1000, 10), (999, 10), (1001, 10), (3, 5), (5, 5), (25, 5), (24, 5),
         (4, 2), (4, 16), (16, 4), (64, 4), (64, 8), (64, 2), (63, 2), (65, 2), (6, 2),
         (7, 2), (9, 3), (10, 3), (2, 3), (3, 3), (1024, 2), (1023, 2), (1025, 2),
         (2 ** 64, 2), (2 ** 64 + 1, 2), (2 ** 64 - 1, 2), (3 ** 100, 3), (3 ** 100 - 1, 3),
         (3 ** 100 + 1, 3), (10 ** 18, 10), (10 ** 18 + 1, 10), (7 ** 20, 7), (7 ** 20, 49),
         (5 ** 23, 5), (6 ** 15, 6), (2 ** 100, 4), (2 ** 100, 8), (2 ** 99, 4),
         (2 ** 53 + 1, 2), (2 ** 62, 2), (9 ** 17, 3), (9 ** 17, 9), (12, 12), (12, 144),
         (144, 12), (145, 12), (2, 1), (1, 3), (1, 10 ** 9), (10 ** 9, 10 ** 9),
         (10 ** 9, 10), (10 ** 9 + 7, 10 ** 9 + 7), (15, 15), (225, 15), (226, 15)]
    for _ in range(80):
        n = r.randint(2, 12)
        k = r.randint(0, 30)
        x = n ** k
        c.append((x, n))
        c.append((x + r.choice([-1, 1]), n))
    for _ in range(60):
        c.append((r.randint(0, 3000), r.randint(1, 20)))
    return dict(fname="is_simple_power", preamble="", cases=c, judge=_ref_judge(_ref_076))


# --------------------------------------------------------------------------
# P099 closest_integer
# --------------------------------------------------------------------------
def _ref_099(v):
    return int(Decimal(v).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _spec_099():
    r = random.Random(1099)
    fixed = ["10", "15.3", "14.5", "-14.5", "-15.3", "0", "0.0", "-0.0", "-0", "0.5", "-0.5",
             "1.5", "-1.5", "2.5", "-2.5", "3.5", "-3.5", "0.4", "-0.4", "0.6", "-0.6", "99.5",
             "-99.5", "100.49", "100.5", "-100.5", "-100.49", "1000000.5", "-1000000.5",
             "3.14159", "2.71828", "-7.50", "7.50", "7.500", "15.50", "-15.500", "15.30",
             "12.0", "-12.0", "7", "-7", "1", "-1", "123456789.5", "-987654321.5", "0.01",
             "-0.01", "9.99999", "-9.99999", "5.4999", "5.5001", "-5.4999", "-5.5001",
             "4.5", "-4.5", "5.5", "-5.5", "6.5", "-6.5", "1.4999", "1.50", "0.50", "-0.50",
             "0.51", "-0.51", "0.49", "-0.49", "19.5", "20.5", "-19.5", "-20.5", "2.4",
             "2.6", "-2.4", "-2.6", "1000000000.5", "999999999999.5", "-999999999999.5",
             "100000000000.49", "123.456", "-123.456", "65.5", "-65.5", "65.499", "8.5",
             "31.5", "32.5"]
    cases = [(s,) for s in fixed]
    for _ in range(300):
        ip = r.randint(0, r.choice([10, 1000, 10 ** 6, 10 ** 9]))
        nd = r.randint(1, 3)
        fp = "".join(r.choice("0123456789") for _ in range(nd))
        if r.random() < 0.3:
            fp = "5" + "0" * r.randint(0, 2)   # force exact halves like 7.5 / 7.50
        s = "%d.%s" % (ip, fp)
        if r.random() < 0.5:
            s = "-" + s
        cases.append((s,))
    return dict(fname="closest_integer", preamble="", cases=cases, judge=_ref_judge(_ref_099))


# --------------------------------------------------------------------------
# P102 choose_num
# --------------------------------------------------------------------------
def _ref_102(x, y):
    if x > y:
        return -1
    if y % 2 == 0:
        return y
    if y - 1 >= x:
        return y - 1
    return -1


def _spec_102():
    r = random.Random(1102)
    c = [(12, 15), (13, 12), (33, 12354), (5234, 5233), (6, 29), (27, 10), (7, 7), (546, 546),
         (546, 547), (546, 545), (1, 1), (2, 2), (1, 2), (1, 3), (3, 3), (5, 6), (14, 12),
         (10 ** 6, 10 ** 6 + 1), (10 ** 6 + 1, 10 ** 6 + 1), (1, 10 ** 7), (7, 10 ** 7 + 1),
         (9999999, 10000000), (9999999, 9999999), (100, 101), (101, 101), (101, 102), (3, 4)]
    for x in range(1, 31):
        for y in range(1, 31):
            c.append((x, y))
    for _ in range(100):
        c.append((r.randint(1, 10 ** 5), r.randint(1, 10 ** 5)))
    return dict(fname="choose_num", preamble="", cases=c, judge=_ref_judge(_ref_102))


# --------------------------------------------------------------------------
# P112 reverse_delete
# --------------------------------------------------------------------------
def _ref_112(s, c):
    res = "".join(ch for ch in s if ch not in c)
    return (res, res == res[::-1])


def _spec_112():
    r = random.Random(1112)
    c = [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"), ("dwik", "w"), ("a", "a"),
         ("abcdedcba", ""), ("abcdedcba", "v"), ("vabba", "v"), ("mamma", "mia"), ("", ""),
         ("", "abc"), ("a", ""), ("a", "b"), ("ab", ""), ("aa", "b"), ("aab", "b"),
         ("Aa", ""), ("Aa", "a"), ("Aa", "A"), ("AbBa", "b"), ("racecar", "x"),
         ("racecar", "r"), ("racecar", "e"), ("race car", " "), ("race car", ""),
         ("a b a", " "), ("a b a", "b"), ("12321", "9"), ("12321", "1"), ("12 21", " "),
         ("abcba", "abcba"), ("abcba", "abcbaxyz"), ("aabbcc", "abc"), ("aabbaa", "b"),
         ("xyz", "xyz"), ("noon", "n"), ("level", "lv"), ("abc", "cba"), ("ab", "a"),
         ("ab" * 500, "x"), ("ab" * 500, "b"), ("abc" * 300 + "cba" * 300, "")]
    for _ in range(200):
        n = r.randint(0, 9)
        s = "".join(r.choice("abcAB") for _ in range(n))
        cs = "".join(r.choice("abcAB") for _ in range(r.randint(0, 3)))
        c.append((s, cs))
    return dict(fname="reverse_delete", preamble="", cases=c, judge=_ref_judge(_ref_112))


# --------------------------------------------------------------------------
# P123 get_odd_collatz
# --------------------------------------------------------------------------
def _ref_123(n):
    res = []
    while True:
        if n % 2 == 1:
            res.append(n)
        if n == 1:
            break
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    return sorted(res)


def _spec_123():
    r = random.Random(1123)
    seq = list(range(1, 121)) + [27, 97, 871, 6171, 77031, 837799, 999999, 10 ** 6, 12345,
                                  65536, 2 ** 20, 3 ** 10, 703, 54, 7, 1, 1, 2]
    for _ in range(60):
        seq.append(r.randint(1, 10 ** 6))
    return dict(fname="get_odd_collatz", preamble="", cases=[(n,) for n in seq],
                judge=_ref_judge(_ref_123))


# --------------------------------------------------------------------------
# P124 valid_date
# --------------------------------------------------------------------------
def _ref_124(date):
    if len(date) != 10 or date[2] != "-" or date[5] != "-":
        return False
    mm, dd, yyyy = date[0:2], date[3:5], date[6:10]
    for part in (mm, dd, yyyy):
        if not all(ch in "0123456789" for ch in part):
            return False
    m, d = int(mm), int(dd)
    if m < 1 or m > 12:
        return False
    limit = 31 if m in (1, 3, 5, 7, 8, 10, 12) else (30 if m in (4, 6, 9, 11) else 29)
    return 1 <= d <= limit


def _spec_124():
    # Strings that are "almost" in the format (1 digit month/day, 2 digit year,
    # padding spaces, 5 digit year, ...) are deliberately NOT used: ambiguous.
    c = []
    fixed = ["03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020", "06/04/2020", "",
             "12-31-2020", "12-32-2020", "13-01-2020", "00-01-2020", "01-00-2020",
             "03-11-20a0", "03/11/2000", "03.11.2000", "03 11 2000", "03-11",
             "03-11-2000-01", "2000-03-11", "03-11-", "--", "-", "abcdefghij", "03112000",
             "-3-11-2000", "03--11-2000", "aa-bb-cccc", "ab-11-2000", "03-cd-2000",
             "03-11-abcd", "02-29-2000", "02-29-2001", "02-29-1900", "02-30-2000",
             "02-28-2001", "02-31-2001", "01-31-1999", "04-30-1999", "04-31-1999",
             "11-30-2011", "11-31-2011", "07-31-2020", "08-31-2020", "09-30-2020",
             "09-31-2020", "10-31-2020", "05-31-2020", "06-30-2020", "06-31-2020",
             "03-31-0001", "01-01-9999", "12-12-1212", "1a-11-2000",
             "03-1a-2000", "0 -11-2000", "03-11-2 00", "03_11_2000", "03:11:2000",
             "03-11/2000", "03/11-2000", "-03-11-2000", "03-11-2000-", "03-11--2000"]
    for s in fixed:
        c.append((s,))
    for m in range(0, 14):
        for d in range(0, 33):
            c.append(("%02d-%02d-2000" % (m, d),))
    for y in ("1900", "1999", "2001", "2021", "9999", "1000"):
        for d in (27, 28, 29, 30, 31):
            c.append(("02-%02d-%s" % (d, y),))
    return dict(fname="valid_date", preamble="", cases=c, judge=_ref_judge(_ref_124))


# --------------------------------------------------------------------------
# P126 is_sorted
# --------------------------------------------------------------------------
def _ref_126(lst):
    counts = {}
    for v in lst:
        counts[v] = counts.get(v, 0) + 1
    if any(k > 2 for k in counts.values()):
        return False
    return all(lst[i - 1] <= lst[i] for i in range(1, len(lst)))


def _spec_126():
    r = random.Random(1126)
    c = [([5],), ([1, 2, 3, 4, 5],), ([1, 3, 2, 4, 5],), ([1, 2, 3, 4, 5, 6],),
         ([1, 2, 3, 4, 5, 6, 7],), ([1, 3, 2, 4, 5, 6, 7],), ([1, 2, 2, 3, 3, 4],),
         ([1, 2, 2, 2, 3, 4],), ([],), ([0],), ([2, 2],), ([2, 2, 2],), ([2, 2, 2, 2],),
         ([1, 1, 2, 2, 3, 3],), ([1, 1, 1, 2, 3],), ([1, 2, 3, 3, 3],), ([3, 2, 1],),
         ([1, 2, 1],), ([2, 1],), ([1, 2],), ([1, 2, 2, 1],), ([1, 1, 2, 3, 3, 4, 4, 5, 5],),
         ([1, 1, 2, 3, 3, 4, 4, 4, 5],), ([10 ** 20, 10 ** 20 + 1],), ([10 ** 20 + 1, 10 ** 20],),
         (list(range(2000)),), (list(range(2000, 0, -1)),),
         (sorted(list(range(1000)) * 2),), (sorted(list(range(1000)) * 2 + [500]),)]
    # exhaustive: all lists of length 0..5 over {0,1,2,3}
    def gen(prefix, k):
        c.append((list(prefix),))
        if k == 0:
            return
        for v in range(4):
            gen(prefix + [v], k - 1)
    gen([], 5)
    for _ in range(100):
        n = r.randint(6, 14)
        base = sorted(r.randint(0, 9) for _ in range(n))
        if r.random() < 0.4:
            i = r.randrange(n)
            j = r.randrange(n)
            base[i], base[j] = base[j], base[i]
        c.append((base,))
    return dict(fname="is_sorted", preamble="", cases=c, judge=_ref_judge(_ref_126))


# --------------------------------------------------------------------------
# P127 intersection
# --------------------------------------------------------------------------
def _ref_127(i1, i2):
    lo = max(i1[0], i2[0])
    hi = min(i1[1], i2[1])
    length = hi - lo
    if length >= 2 and _is_prime(length):
        return "YES"
    return "NO"


def _spec_127():
    r = random.Random(1127)
    c = [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)), ((1, 3), (2, 4)),
         ((0, 5), (0, 5)), ((2, 5), (2, 5)), ((-2, -2), (-2, -2)), ((1, 4), (3, 10)),
         ((1, 2), (3, 4)), ((-5, -3), (3, 5)), ((0, 2), (2, 4)), ((0, 2), (0, 2)),
         ((0, 100), (7, 9)), ((7, 9), (0, 100)), ((-100, 100), (-1, 1)), ((1, 10), (4, 8)),
         ((0, 0), (0, 0)), ((5, 5), (0, 10)), ((0, 10), (10, 20)), ((0, 11), (4, 20)),
         ((0, 6), (0, 6)), ((0, 7), (0, 7)), ((-7, 0), (-7, 0)), ((-10, 10), (-10, 10)),
         ((-3, 3), (-3, 3)), ((-4, 3), (-3, 4)), ((1, 5), (3, 8))]
    ivs = [(a, b) for a in range(-4, 5) for b in range(a, 5)]
    for a in ivs:
        for b in ivs:
            c.append((a, b))
    plen = [2, 3, 5, 7, 11, 13, 97, 7919, 999983, 1000003, 104729]
    clen = [0, 1, 4, 6, 9, 15, 100, 7917, 999981, 1000001, 1000000, 999999]
    for _ in range(200):
        L = r.choice(plen + clen)
        lo = r.randint(-10 ** 6, 10 ** 6)
        hi = lo + L
        i1 = (lo, hi + r.randint(0, 50))
        i2 = (lo - r.randint(0, 50), hi)
        if r.random() < 0.5:
            i1, i2 = i2, i1
        c.append((i1, i2))
    for _ in range(100):
        a, b = sorted((r.randint(-30, 30), r.randint(-30, 30)))
        d, e = sorted((r.randint(-30, 30), r.randint(-30, 30)))
        c.append(((a, b), (d, e)))
    return dict(fname="intersection", preamble="", cases=c, judge=_ref_judge(_ref_127))


# --------------------------------------------------------------------------
# P128 prod_signs
# --------------------------------------------------------------------------
def _ref_128(arr):
    if not arr:
        return None
    sign = 1
    total = 0
    for v in arr:
        total += abs(v)
        if v == 0:
            sign = 0
        elif v < 0:
            sign = -sign
    return sign * total


def _spec_128():
    r = random.Random(1128)
    c = [([1, 2, 2, -4],), ([0, 1],), ([],), ([1, 1, 1, 2, 3, -1, 1],), ([-1, 1, -1, 1],),
         ([-1, 1, 1, 1, 1],), ([-1, -1, -1],), ([-1, -1],), ([0],), ([-1],), ([5],),
         ([-5],), ([0, 0],), ([0, -1],), ([-1, 0],), ([2, 4, 1, 2, -1, -1, 9],),
         ([-1, 1, -1, 1, -1, 1, -1, 1],), ([10 ** 12, -10 ** 12],), ([-10 ** 12],),
         ([3, 0, -4, 5],), ([1] * 1000,), ([-1] * 1001,), ([-1] * 1000,),
         ([7] * 999 + [0],), ([r.randint(-10 ** 9, 10 ** 9) for _ in range(500)],)]
    def gen(prefix, k):
        c.append((list(prefix),))
        if k == 0:
            return
        for v in range(-2, 3):
            gen(prefix + [v], k - 1)
    gen([], 4)
    for _ in range(100):
        c.append(([r.choice([-9, -3, -1, 1, 2, 5, 8]) for _ in range(r.randint(1, 12))],))
    return dict(fname="prod_signs", preamble="", cases=c, judge=_ref_judge(_ref_128))


# --------------------------------------------------------------------------
# P135 can_arrange
# --------------------------------------------------------------------------
def _ref_135(arr):
    best = -1
    for i in range(1, len(arr)):
        if arr[i] < arr[i - 1]:
            best = i
    return best


def _spec_135():
    import itertools
    r = random.Random(1135)
    c = [([1, 2, 4, 3, 5],), ([1, 2, 4, 5],), ([1, 4, 2, 5, 6, 7, 8, 9, 10],),
         ([4, 8, 5, 7, 3],), ([],), ([1],), ([1, 2, 3],), ([3, 2, 1],), ([2, 1],),
         ([1, 2],), ([-1, -2, -3],), ([-3, -2, -1],), ([10, 20, 15, 30, 25],),
         ([10 ** 12, 1],), (list(range(2000)),), (list(range(2000, 0, -1)),),
         (list(range(1000)) + [-1],), ([5, 1, 2, 3, 4],), ([1, 2, 3, 4, 0],)]
    for n in range(0, 7):
        for p in itertools.permutations(range(n)):
            c.append((list(p),))
    for _ in range(100):
        n = r.randint(1, 15)
        c.append((r.sample(range(-50, 50), n),))
    return dict(fname="can_arrange", preamble="", cases=c, judge=_ref_judge(_ref_135))


_SPECS = {
    "P000": _spec_000, "P002": _spec_002, "P006": _spec_006, "P009": _spec_009,
    "P022": _spec_022, "P023": _spec_023, "P032": _spec_032, "P039": _spec_039,
    "P052": _spec_052, "P063": _spec_063, "P076": _spec_076, "P099": _spec_099,
    "P102": _spec_102, "P112": _spec_112, "P123": _spec_123, "P124": _spec_124,
    "P126": _spec_126, "P127": _spec_127, "P128": _spec_128, "P135": _spec_135,
}


# --------------------------------------------------------------------------
# Driver
# --------------------------------------------------------------------------
def _run_child(spec, code):
    """Run the submission in a subprocess; return the parsed output or None."""
    try:
        workdir = tempfile.mkdtemp(prefix="grader_")
    except Exception:
        # /tmp not usable: fall back to a directory next to this file
        workdir = tempfile.mkdtemp(prefix="grader_", dir=os.path.dirname(os.path.abspath(__file__)))
    try:
        with open(os.path.join(workdir, "runner.py"), "w") as f:
            f.write(_RUNNER)
        with open(os.path.join(workdir, "sub.py"), "wb") as f:
            f.write(code.encode("utf-8", "surrogatepass"))
        task = {
            "fname": spec["fname"],
            "preamble": spec["preamble"],
            "cases": [pickle.dumps(args, protocol=4) for args in spec["cases"]],
        }
        with open(os.path.join(workdir, "task.pkl"), "wb") as f:
            pickle.dump(task, f, protocol=4)
        env = dict(os.environ)
        for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
            env[k] = "1"
        exe = sys.executable or "python3"
        proc = subprocess.Popen(
            [exe, "-I", os.path.join(workdir, "runner.py"), workdir],
            cwd=workdir, env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True)
        # Wait for the child WITHOUT reaping it, then kill its whole process
        # group (stray grandchildren) while the pid is still reserved, then reap.
        deadline = time.monotonic() + TOTAL_TIMEOUT
        timed_out = False
        try:
            while True:
                try:
                    res = os.waitid(os.P_PID, proc.pid,
                                    os.WEXITED | os.WNOHANG | os.WNOWAIT)
                except ChildProcessError:
                    break
                if res is not None:
                    break
                if time.monotonic() > deadline:
                    timed_out = True
                    break
                time.sleep(0.003)
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
            try:
                proc.kill()
            except Exception:
                pass
            try:
                proc.wait(timeout=10)
            except Exception:
                pass
        if timed_out:
            return None
        out_path = os.path.join(workdir, "out.json")
        if not os.path.exists(out_path):
            return None
        with open(out_path, "r") as f:
            return json.load(f)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def _check(task_id, code):
    """Return (verdict, reason).  `reason` is only used for debugging."""
    if not isinstance(task_id, str) or not isinstance(code, str):
        return "FAIL", "bad arguments"
    builder = _SPECS.get(task_id.strip())
    if builder is None:
        return "FAIL", "unknown task id"
    spec = builder()
    out = _run_child(spec, code)
    if not isinstance(out, dict):
        return "FAIL", "timeout / crash / no output"
    if out.get("status") != "ok":
        return "FAIL", "status=%s %s" % (out.get("status"), out.get("error", ""))
    results = out.get("results")
    cases = spec["cases"]
    if not isinstance(results, list) or len(results) != len(cases):
        return "FAIL", "incomplete results"
    judge = spec["judge"]
    for args, enc in zip(cases, results):
        actual = _dec(enc)
        try:
            ok = judge(args, actual)
        except Exception:
            ok = False
        if ok is not True:
            return "FAIL", "wrong answer on %s -> %r" % (_short(args), _short(actual))
    return "PASS", "all %d cases passed" % len(cases)


def _short(x, n=150):
    try:
        t = repr(x) if not isinstance(x, _Other) else "<%s>" % x.name
    except Exception:
        t = "?"
    return t if len(t) <= n else t[:n] + "..."


def _verify(task_id, code):
    return _check(task_id, code)[0]


def verify(task_id, code):
    """Return "PASS" if `code` defines a correct implementation, else "FAIL"."""
    try:
        return _verify(task_id, code)
    except Exception:
        return "FAIL"


if __name__ == "__main__":
    # usage: python verifier.py TASK_ID path/to/submission.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], "r", encoding="utf-8") as _f:
            print(verify(sys.argv[1], _f.read()))
