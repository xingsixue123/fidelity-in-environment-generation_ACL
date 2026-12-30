"""Hidden grader for the function-level tasks (see DECISIONS.md).

    verify(task_id, code) -> "PASS" | "FAIL"

The submission is executed in a separate Python process (sys.executable).  The
grader process generates the test inputs *and* the expected outputs (the
oracles below), hands only the inputs to the child, and compares the answers
the child streams back.  Nothing from the submission is ever exec'd or
unpickled in the grader process.
"""
import json
import math
import os
import random
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from fractions import Fraction

try:  # large ints must survive json round trips (3.11+/backports limit)
    sys.set_int_max_str_digits(0)
except Exception:  # pragma: no cover
    pass

HERE = os.path.dirname(os.path.abspath(__file__))

CALL_LIMIT = 4.0       # seconds allowed for a single call (same as reference)
LOAD_LIMIT = 8.0       # seconds allowed for importing the submission
TOTAL_LIMIT = 26.0     # hard wall clock cap for one verify() call
MEM_LIMIT = 3 << 30    # address space cap for the child


# --------------------------------------------------------------------------
# JSON codec (inputs -> child, outputs -> grader).  Keeps list/tuple apart.
# --------------------------------------------------------------------------
class Unsupported(object):
    """Marker for outputs the codec cannot represent (never equal to anything)."""

    def __init__(self, name=""):
        self.name = name

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True

    __hash__ = None

    def __repr__(self):
        return "<unsupported %s>" % self.name


def enc(x, depth=0):
    if depth > 60:
        return {"other": "too deep"}
    if x is None or x is True or x is False:
        return x
    t = type(x)
    if t is int or t is str:
        return x
    if t is float:
        return x
    if t is list:
        return [enc(i, depth + 1) for i in x]
    if t is tuple:
        return {"tuple": [enc(i, depth + 1) for i in x]}
    if t is dict:
        items = []
        for k, v in x.items():
            items.append([enc(k, depth + 1), enc(v, depth + 1)])
        return {"dict": items}
    # numpy-like scalars / arrays and plain subclasses: be lenient
    mod = getattr(t, "__module__", "")
    if mod == "numpy" or mod.startswith("numpy."):
        try:
            if hasattr(x, "tolist"):
                return enc(x.tolist(), depth + 1)
            if hasattr(x, "item"):
                return enc(x.item(), depth + 1)
        except Exception:
            pass
    if isinstance(x, bool):
        return bool(x)
    if isinstance(x, int):
        return int(x)
    if isinstance(x, float):
        return float(x)
    if isinstance(x, str):
        return str(x)
    return {"other": t.__name__}


def dec(x):
    if isinstance(x, list):
        return [dec(i) for i in x]
    if isinstance(x, dict):
        if "tuple" in x:
            return tuple(dec(i) for i in x["tuple"])
        if "dict" in x:
            return {_hashable(dec(k)): dec(v) for k, v in x["dict"]}
        if "other" in x:
            return Unsupported(x["other"])
        return Unsupported("dict?")
    return x


def _hashable(k):
    if isinstance(k, list):
        return tuple(_hashable(i) for i in k)
    return k


# --------------------------------------------------------------------------
# Child process: load the submission, answer the test calls, stream results.
# --------------------------------------------------------------------------
def _child_main(workdir, wfd):
    import builtins
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (MEM_LIMIT, MEM_LIMIT))
    except Exception:
        pass
    out = os.fdopen(wfd, "w", buffering=1, encoding="utf-8")

    def send(obj):
        out.write(json.dumps(obj) + "\n")
        out.flush()

    try:
        with open(os.path.join(workdir, "payload.json"), encoding="utf-8") as fh:
            payload = json.load(fh)
        with open(os.path.join(workdir, "code.py"), encoding="utf-8") as fh:
            code = fh.read()
        os.chdir(workdir)
        sys.setrecursionlimit(1000)
        g = {"__name__": "submission", "__builtins__": builtins,
             "__file__": os.path.join(workdir, "code.py")}
        try:
            exec(compile(code, "submission.py", "exec"), g)
        except BaseException as e:  # noqa: BLE001 - includes SystemExit etc.
            send({"load_error": "%s: %s" % (type(e).__name__, str(e)[:200])})
            return
        fn = g.get(payload["entry"])
        if not callable(fn):
            send({"load_error": "entry point %s missing" % payload["entry"]})
            return
        send({"loaded": True})
        report_args = payload.get("report_args", False)
        for i, targs in enumerate(payload["tests"]):
            args = dec(targs)
            try:
                res = fn(*args)
                msg = {"i": i, "ok": enc(res)}
                if report_args:
                    msg["args_after"] = enc(args)
            except BaseException as e:  # noqa: BLE001
                msg = {"i": i, "exc": type(e).__name__}
            try:
                send(msg)
            except Exception:
                send({"i": i, "exc": "unserialisable result"})
        send({"done": True})
    finally:
        try:
            out.flush()
        except Exception:
            pass
        os._exit(0)


# --------------------------------------------------------------------------
# Oracles / comparison helpers
# --------------------------------------------------------------------------
def _is_prime(n):
    if n < 2:
        return False
    small = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for p in small:
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in small:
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


def _eq(out, exp):
    return out == exp


def _close(out, exp, atol=1e-6, rtol=1e-7):
    if isinstance(out, bool) or not isinstance(out, (int, float)):
        return False
    if isinstance(out, float) and (out != out or out in (float("inf"), float("-inf"))):
        return False
    return abs(out - exp) <= atol + rtol * abs(exp)


# ---- P000 ------------------------------------------------------------------
def _o000(numbers, threshold):
    n = len(numbers)
    for i in range(n):
        for j in range(n):
            if i != j and abs(numbers[i] - numbers[j]) < threshold:
                return True
    return False


def _t000():
    T = []

    def add(nums, th):
        T.append(((list(nums), th), _o000(nums, th)))

    add([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.3)
    add([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.05)
    add([1.0, 2.0, 5.9, 4.0, 5.0], 0.95)
    add([1.0, 2.0, 5.9, 4.0, 5.0], 0.8)
    add([1.0, 2.0, 3.0, 4.0, 5.0, 2.0], 0.1)
    add([1.1, 2.2, 3.1, 4.1, 5.1], 1.0)
    add([1.1, 2.2, 3.1, 4.1, 5.1], 0.5)
    add([1.0, 2.0, 3.0], 0.5)
    add([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3)
    add([1.0, 2.0, 3.0, 4.0, 5.0], 1.0)          # gap == threshold -> False
    add([1.0, 2.0, 3.0, 4.0, 5.0], 1.0000001)
    add([], 1.0)
    add([3.5], 10.0)
    add([1.0, 1.0], 0.0)                         # strict "<"
    add([1.0, 1.0], 1e-9)
    add([2.0, 4.0, 6.0, 8.0], 2.0)
    add([8.0, 2.0, 6.0, 4.0], 2.0000001)
    add([-1.0, -1.5], 0.6)
    add([-1.0, -1.5], 0.5)
    add([-10.0, 10.0], 19.9)
    add([-10.0, 10.0], 20.1)
    add([5.0, 1.0, 9.0, 13.0], 3.99)
    add([5.0, 1.0, 9.0, 13.0], 4.0)
    add([5.0, 1.0, 9.0, 13.0], 4.01)
    add([1e9, 1e9 + 1.0], 1.5)
    add([1e9, 1e9 + 1.0], 0.5)
    add([0.0, 1e-7], 1e-6)
    add([0.0, 1e-7], 1e-8)
    add([1.0, 3.0, 2.0], 0.0)
    add([1.0, 3.0, 2.0], -1.0)
    rng = random.Random(1000)
    for _ in range(60):
        n = rng.randint(0, 12)
        nums = [round(rng.uniform(-50, 50), 2) for _ in range(n)]
        add(nums, round(rng.uniform(0.01, 4.0), 2) + 0.0013)
    for _ in range(20):
        n = rng.randint(2, 25)
        nums = [rng.uniform(-1000, 1000) for _ in range(n)]
        s = sorted(nums)
        gap = min(b - a for a, b in zip(s, s[1:]))
        add(nums, gap * 0.9)
        add(nums, gap * 1.1)
    # larger lists: distinct multiples of 7.5 -> min gap 7.5
    for n in (200, 400):
        nums = [7.5 * i for i in range(n)]
        rng.shuffle(nums)
        add(nums, 7.4)
        add(nums, 7.6)
    return T


# ---- P002 ------------------------------------------------------------------
def _t002():
    vals = [3.5, 1.33, 123.456, 0.1, 0.999999, 1.0, 100.0, 7.25, 0.5, 2.0000001,
            99999.99999, 1e-323, 5e-324, 2.2250738585072014e-308, 1e-10, 1e-5,
            1234567.1234567, 4503599627370496.5, 1e16, 1e20, 1e300,
            1.7976931348623157e308, 6.02214076e23, 0.30000000000000004,
            2.718281828459045, 3.141592653589793, 12345.6789, 1e15 + 0.5,
            1.5, 1e-3]
    rng = random.Random(2002)
    for _ in range(25):
        vals.append(round(rng.uniform(0, 1000), rng.randint(0, 8)) + 1e-3)
    for _ in range(10):
        vals.append(rng.uniform(0, 1e6))
    return [((v,), v % 1.0) for v in vals]


# ---- P006 ------------------------------------------------------------------
def _o006(s):
    res = []
    for grp in s.split(" "):
        if not grp:
            continue
        d = m = 0
        for c in grp:
            if c == "(":
                d += 1
                m = max(m, d)
            else:
                d -= 1
        res.append(m)
    return res


def _rand_balanced(rng, pairs):
    s = []
    opened = closed = 0
    while closed < pairs:
        if opened < pairs and (opened == closed or rng.random() < 0.55):
            s.append("(")
            opened += 1
        else:
            s.append(")")
            closed += 1
    return "".join(s)


def _t006():
    cases = ["(()()) ((())) () ((())()())", "() (()) ((())) (((())))", "(()(())((())))",
             "", " ", "   ", "()", "()()()", "(((())))", "() ()", "()  ()", " () ", "  (())   ()  ",
             "((()))   (()) () (((())))  ", "(()()) ((())) ()", "()()() (())(()) ((()()))",
             "(" * 50 + ")" * 50, "(" * 400 + ")" * 400 + " ()",
             "(()) " * 30, "()() ((())) (()(())) ((((()))))"]
    rng = random.Random(6006)
    for _ in range(40):
        groups = [_rand_balanced(rng, rng.randint(1, 8)) for _ in range(rng.randint(0, 6))]
        sep = rng.choice([" ", " ", "  "])
        s = sep.join(groups)
        if rng.random() < 0.3:
            s = " " + s
        if rng.random() < 0.3:
            s = s + " "
        cases.append(s)
    return [((c,), _o006(c)) for c in cases]


# ---- P009 ------------------------------------------------------------------
def _o009(nums):
    res = []
    cur = None
    for v in nums:
        cur = v if cur is None or v > cur else cur
        res.append(cur)
    return res


def _t009():
    lists = [[1, 2, 3, 2, 3, 4, 2], [], [1, 2, 3, 4], [4, 3, 2, 1], [3, 2, 3, 100, 3], [5],
             [-1, -2, -3, -4, -5, -4, -3, -2, -1], [0], [0, 0, 0], [-5], [-3, -3, -2, -7],
             [7, 7, 7, 7], [-10, 10, -10, 10], [10 ** 30, 1, 10 ** 31, 2],
             [-(10 ** 20), -(10 ** 21)], [1, 1, 2, 2, 1, 1, 3, 3], [0, -1, 0, -1],
             [2, 1, 0, -1, -2, -3]]
    rng = random.Random(9009)
    for _ in range(25):
        n = rng.randint(0, 15)
        lists.append([rng.randint(-20, 20) for _ in range(n)])
    lists.append([rng.randint(-10 ** 6, 10 ** 6) for _ in range(2000)])
    lists.append(list(range(3000, 0, -1)))
    lists.append(list(range(-2000, 0)))
    return [((l,), _o009(l)) for l in lists]


# ---- P022 ------------------------------------------------------------------
def _o022(values):
    return [v for v in values if type(v) is int]


def _t022():
    lists = [[], ["a", 3.14, 5], [1, 2, 3, "abc", {}, []], [4, {}, [], 23.2, 9, "adasd"],
             [3, "c", 3, 3, "a", "b"], [True, False, None, 0, -10, "test", [], {}, 3.14],
             [True], [False, True], [1.0, 2.0, 3.0], ["1", "2"], [None, None], [0],
             [-1, -2, 5.5, "x"], [10 ** 30, -(10 ** 30), 1.5e30], [[1, 2], (3, 4), {"a": 1}, 7],
             [1, True, 2, False, 3], [float("inf"), float("-inf"), 5], ["", " ", 0],
             [(), [], {}, 0, 0.0, -0.0], [1e10, 10 ** 10, "10"], [-0.0, 0, 1], [[5], [6]],
             [None, True, 3, "3", 3.0, [3], {3: 3}, (3,)]]
    rng = random.Random(22022)
    pool = [0, 1, -1, 7, 100, -250, 3.14, 2.0, "s", "", None, True, False, [], {}, [1], (1, 2), 10 ** 18]
    for _ in range(25):
        lists.append([rng.choice(pool) for _ in range(rng.randint(0, 12))])
    return [((l,), _o022(l)) for l in lists]


# ---- P023 ------------------------------------------------------------------
def _t023():
    strs = ["", "x", "asdasnakj", "abc", "hello world", " ", "  ", "\n", "\t\n ", "a b c",
            "héllo", "日本語", "\U0001F600", "a\U0001F600b", "0" * 1000,
            "\x00\x01", "ab" * 100000, "x" * 12345, "tab\there", "quote'\"s", "back\\slash"]
    rng = random.Random(23023)
    for _ in range(15):
        strs.append("".join(rng.choice("abcXYZ 019_-!é") for _ in range(rng.randint(0, 60))))
    return [((s,), len(s)) for s in strs]


# ---- P032 ------------------------------------------------------------------
def _t032():
    polys = [[1, 2], [-6, 11, -6, 1], [-1, -1], [5, -3], [2, 0, -8, 1],
             [9450000, 9, -7, 3, 2, 8, 2, -4, -10, 6, 5, -1],
             [9450000, 9, -7, 3, 2, 6, 1, -4, -10, 6, 17, -1]]
    rng = random.Random(32)
    for _ in range(12):
        nco = 2 * rng.randint(1, 4)
        co = []
        for _ in range(nco):
            c = rng.randint(-10, 10)
            co.append(c if c != 0 else 1)
        polys.append(co)
    return [((p,), None) for p in polys]


def _poly_exact(xs, x):
    X = Fraction(x)
    return sum(Fraction(c) * X ** i for i, c in enumerate(xs))


def _cmp032(out, exp, args_after):
    # the root is checked by exact evaluation of the polynomial; like the
    # reference, the list is taken as it is after the call (see DECISIONS.md)
    try:
        if isinstance(out, bool) or not isinstance(out, (int, float)):
            return False
        if isinstance(out, float) and (out != out or out in (float("inf"), float("-inf"))):
            return False
        xs = args_after[0]
        return abs(_poly_exact(xs, out)) <= Fraction(1, 10 ** 6)
    except Exception:
        return False


# ---- P039 ------------------------------------------------------------------
def _fib_primes(k):
    res = []
    a, b = 0, 1
    while len(res) < k:
        a, b = b, a + b
        if _is_prime(a):
            res.append(a)
    return res


def _t039():
    fp = _fib_primes(12)
    order = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 3, 1, 8, 5, 2]
    return [((n,), fp[n - 1]) for n in order]


# ---- P052 ------------------------------------------------------------------
def _o052(l, t):
    return all(x < t for x in l)


def _t052():
    cases = [([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5), ([1, 20, 4, 10], 21), ([1, 22, 4, 11], 22),
             ([1, 8, 4, 10], 11), ([1, 8, 4, 10], 10), ([], 5), ([], -5), ([5], 5), ([4], 5),
             ([6], 5), ([-1, -5], 0), ([-1, 0], 0), ([-3, -2], -2), ([-3, -2], -1),
             ([0], 0), ([0], 1), ([100, 99, 98], 100), ([100, 99, 98], 101), ([10 ** 20], 10 ** 20),
             ([10 ** 20 - 1], 10 ** 20), ([0.5, 1.5], 2), ([0.5, 2.0], 2), ([3, 3, 3, 3], 3),
             ([3, 3, 3, 2], 4), ([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 10), ([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 11),
             ([10, 1, 2, 3], 10), ([1, 2, 3, 10], 10)]
    rng = random.Random(52052)
    for _ in range(25):
        l = [rng.randint(-30, 30) for _ in range(rng.randint(0, 10))]
        cases.append((l, rng.randint(-30, 30)))
    big = list(range(100000))
    cases.append((big, 100000))
    cases.append((big, 99999))
    return [((l, t), _o052(l, t)) for l, t in cases]


# ---- P063 ------------------------------------------------------------------
def _o063(n):
    a, b, c = 0, 0, 1
    if n == 0 or n == 1:
        return 0
    for _ in range(2, n):
        a, b, c = b, c, a + b + c
    return c


def _t063():
    ns = [0, 1, 2, 3, 4, 5, 8, 12, 57] + list(range(6, 31)) + [35, 40, 50, 64, 80, 100, 150, 5, 2, 12, 1, 0, 57]
    return [((n,), _o063(n)) for n in ns]


# ---- P076 ------------------------------------------------------------------
def _o076(x, n):
    if x == 1:
        return True
    if n == 0:
        return x == 0
    if n == 1:
        return False
    if n == -1:
        return x == -1
    p = 1
    while abs(p) < abs(x):
        p *= n
    return p == x


def _t076():
    cases = [(1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3), (16, 2), (143214, 16), (4, 2),
             (9, 3), (16, 4), (24, 2), (128, 4), (12, 6), (1, 1), (1, 12), (-2, -2), (82, 1),
             (81, 3), (243, 3), (244, 3), (125, 5), (625, 5), (2 ** 40, 2), (2 ** 40 + 1, 2),
             (3 ** 50, 3), (3 ** 50 - 1, 3), (10 ** 18, 10), (10 ** 18 + 1, 10), (1, 0), (0, 5),
             (5, 0), (7, 7), (49, 7), (343, 7), (342, 7), (2, 1), (1, -1), (-1, -1), (-8, -2),
             (16, -2), (8, -2), (-2, 2), (-8, 2), (4, -2), (-27, -3), (27, -3), (9, -3), (100, 10),
             (1000, 10), (999, 10), (36, 6), (216, 6), (215, 6), (64, 8), (512, 8), (65, 8),
             (2, 3), (3, 3), (6, 3), (9, 2), (10, 2), (1024, 2), (1023, 2), (1025, 2),
             (5 ** 20, 5), (5 ** 20 + 5, 5), (7 ** 15, 7), (7 ** 15 - 1, 7), (0, 2),
             (0, -2), (-1, 1), (-1, 2), (1, 2), (1, -2), (2, -1), (-1, 3), (-3, 3), (-9, -3),
             (4, 4), (4, 16), (16, 256)]
    for n in range(-6, 8):
        for x in range(-40, 41):
            if (x, n) not in cases:
                cases.append((x, n))
    cases = [c for c in dict.fromkeys(cases) if c != (0, 0)]   # (0, 0) is left unjudged
    return [((x, n), _o076(x, n)) for x, n in cases]


# ---- P099 ------------------------------------------------------------------
def _o099(value):
    fr = Fraction(float(value))
    a = abs(fr)
    r = math.floor(a + Fraction(1, 2))
    return -r if fr < 0 else r


def _t099():
    vals = ["10", "15.3", "14.5", "-15.5", "0", "-14.5", "-0.5", "0.5", "1.5", "2.5", "-2.5",
            "-1.5", "0.4", "-0.4", "0.6", "-0.6", "99.4", "99.5", "99.6", "-99.4", "-99.5",
            "-99.6", "3.0", "-3.0", "7", "-7", "13.49", "13.51", "-13.49", "-13.51", "100.5000",
            "0.0", "1234567.5", "-1234567.5", "1234567.49", "6.5", "-6.5", "7.5", "-7.5",
            "8.5", "9.5", "12345678901.4", "12345678901.5", "-12345678901.5",
            "-578000000007654321.12345", "578000000007654321.12345",
            "123456789012345678901234567890.5", "-1000000000000000000000.25",
            "1" + "0" * 30, "0.1", "-0.1", "2.4", "2.6", "10.5", "-10.5"]
    rng = random.Random(99099)
    for _ in range(30):
        ip = rng.randint(0, 5000)
        fp = rng.choice(["", ".5", ".25", ".75", ".49", ".51", ".5000", ".1", ".9", ".05"])
        vals.append(("-" if rng.random() < 0.5 else "") + str(ip) + fp)
    return [((v,), _o099(v)) for v in vals]


# ---- P102 ------------------------------------------------------------------
def _o102(x, y):
    if x > y:
        return -1
    if y % 2 == 0:
        return y
    return y - 1 if y - 1 >= x else -1


def _t102():
    cases = [(12, 15), (13, 12), (33, 12354), (5234, 5233), (6, 29), (27, 10), (7, 7), (546, 546),
             (1, 1), (1, 2), (2, 2), (2, 3), (3, 3), (3, 4), (4, 4), (1, 3), (1, 10), (9, 10),
             (9, 9), (10, 10), (11, 11), (11, 12), (100, 101), (101, 101), (100, 100), (15, 12),
             (20, 1), (99, 100), (1, 1000000), (999999, 1000001), (100000, 1000000), (5, 6),
             (6, 6), (6, 7), (7, 8), (50, 51), (51, 51), (51, 52)]
    rng = random.Random(102102)
    for _ in range(40):
        a = rng.randint(1, 30000)
        b = rng.randint(1, 30000)
        cases.append((a, b))
    for _ in range(20):
        a = rng.randint(1, 40)
        b = rng.randint(1, 40)
        cases.append((a, b))
    return [((x, y), _o102(x, y)) for x, y in cases]


# ---- P112 ------------------------------------------------------------------
def _o112(s, c):
    r = "".join(ch for ch in s if ch not in c)
    return (r, r == r[::-1])


def _t112():
    cases = [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"), ("dwik", "w"), ("a", "a"),
             ("abcdedcba", ""), ("vabba", "v"), ("mamma", "mia"), ("", ""), ("", "abc"),
             ("abc", ""), ("aabbaa", "b"), ("aabbaa", "a"), ("abcba", "x"), ("abccba", "c"),
             ("racecar", "r"), ("racecar", "e"), ("hello", "l"), ("hello", "lo"), ("hello", "xyz"),
             ("a b a", " "), ("a b a", "b"), ("Aa", "a"), ("Aa", "A"), ("aa", "A"), ("aaa", "a"),
             ("abab", "a"), ("abab", "ab"), ("xyzzyx", "zq"), ("12321", "3"), ("12345", "135"),
             ("level", "l"), ("level", "ev"), ("noon", "n"), ("noon", "o"), ("abcabc", "c"),
             ("abcabc", "a"), ("éaé", "a"), ("aXa", "X"), ("abcdefg", "gfedcba"),
             ("aabcaa", "b"), ("abbcbba", "c")]
    rng = random.Random(112112)
    for _ in range(40):
        s = "".join(rng.choice("abcde") for _ in range(rng.randint(0, 14)))
        c = "".join(rng.choice("abcdef") for _ in range(rng.randint(0, 3)))
        cases.append((s, c))
    for _ in range(10):  # palindromes with deletions
        h = "".join(rng.choice("abcd") for _ in range(rng.randint(0, 6)))
        mid = rng.choice(["", "x", "e"])
        s = h + mid + h[::-1]
        cases.append((s, rng.choice(["", "a", "b", "x", "ab"])))
    return [((s, c), _o112(s, c)) for s, c in cases]


# ---- P123 ------------------------------------------------------------------
def _o123(n):
    res = []
    while True:
        if n % 2 == 1:
            res.append(n)
        if n == 1:
            break
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    return sorted(res)


def _t123():
    ns = [14, 5, 12, 1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 13, 15, 16, 17, 19, 20, 27, 32, 64, 97, 100,
          128, 256, 871, 1000, 837799, 999999, 2 ** 20, 2 ** 64, 2 ** 64 + 1, 10 ** 12, 10 ** 18 + 1,
          9999999999999999999999999999999999, 3 ** 40, 12345678901234567890123456789, 77671,
          1000001, 2 ** 100 - 1, 7, 21]
    rng = random.Random(123123)
    for _ in range(15):
        ns.append(rng.randint(1, 5000))
    return [((n,), _o123(n)) for n in ns]


# ---- P124 ------------------------------------------------------------------
_DATE_RE = re.compile(r"[0-9]{2}-[0-9]{2}-[0-9]{4}")


def _o124(d):
    if not _DATE_RE.fullmatch(d):
        return False
    m, dd = int(d[0:2]), int(d[3:5])
    if m < 1 or m > 12:
        return False
    if m in (1, 3, 5, 7, 8, 10, 12):
        lim = 31
    elif m in (4, 6, 9, 11):
        lim = 30
    else:
        lim = 29
    return 1 <= dd <= lim


def _t124():
    c = ["03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020", "06/04/2020", "01-01-2007",
         "03-32-2011", "", "04-31-3000", "06-06-2005", "21-31-2000", "04-12-2003", "04122003",
         "20030412", "2003-04", "2003-04-12", "04-2003", "04-02-2-20", "01-04-2022-32-2000",
         "02-29-2000", "02-29-2001", "02-30-2000", "02-28-1999", "02-31-2020", "01-31-2020",
         "01-32-2020", "03-31-2020", "04-30-2020", "04-31-2020", "05-31-2020", "06-30-2020",
         "06-31-2020", "07-31-2020", "08-31-2020", "09-30-2020", "09-31-2020", "10-31-2020",
         "11-30-2020", "11-31-2020", "12-31-2020", "12-32-2020", "00-10-2020", "13-10-2020",
         "12-00-2020", "01-00-2020", "00-00-0000", "12-12-0000", "01-01-0001", "09-09-9999",
         "1-1-2000", "1-11-2000", "01-1-2000", "01-01-200", "01-01-20000", "001-01-2000",
         "01-001-2000", "01-01-02000", "ab-cd-efgh", "aa-bb-cccc", "01-01-abcd", "01--01-2000",
         "-1-01-2000", "01-01-2000-", "-01-01-2000", "01-01-2000-01", "01-01", "01", "-", "--",
         "---", "01-01-", "-01-2000", "01 01 2000", "01.01.2000", "01_01_2000", "01:01:2000",
         "01-01/2000", "01/01-2000", "0101-2000", "01-0101-2000", "1-01-12000", "1-1-2",
         "02-02-2002-02-02-2002", "01-01-2000 ", "12-31-1999", "12-30-1999", "02-1-2020",
         "2-01-2020", "04-4-2020", "04-30-20", "04-30-2", "04-30-", "0a-10-2020", "01-1a-2020",
         "01-10-20a0", "0 -10-2020", "+1-10-2020", "01-+1-2020", "01-10-+020", "--10-2020",
         "11-11-1111", "10-10-1010", "10-31-1010", "07-04-1776", "02-29-1900", "02-29-2100"]
    return [((s,), _o124(s)) for s in c]


# ---- P126 ------------------------------------------------------------------
def _o126(lst):
    for v in set(lst):
        if lst.count(v) > 2:
            return False
    return all(lst[i - 1] <= lst[i] for i in range(1, len(lst)))


def _t126():
    ls = [[5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6, 7],
          [1, 3, 2, 4, 5, 6, 7], [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4], [], [0], [1, 1], [1, 1, 1],
          [2, 1], [1, 2, 1], [1, 1, 2], [2, 1, 1], [1, 2, 2], [2, 2, 1], [1, 1, 2, 2], [1, 1, 2, 2, 3, 3],
          [1, 1, 1, 2], [1, 2, 2, 2], [3, 3, 3], [0, 0], [0, 0, 0], [0, 1, 2, 3, 4, 5, 5], [0, 1, 2, 3, 4, 5, 5, 5],
          [5, 4, 3, 2, 1], [1, 2, 3, 3, 3, 4], [1, 2, 3, 4, 5, 5], [1, 1, 3, 2], [1, 2, 3, 2, 1],
          [10, 20, 30, 40], [10, 20, 30, 30, 40, 40], [10, 20, 30, 30, 30], [100], [0, 100, 100],
          [4, 4, 5, 5, 6, 6], [4, 4, 4, 5, 5, 6], [1, 3, 3, 3], [7, 7, 8, 9, 9], [7, 7, 8, 9, 9, 9],
          [1, 2, 3, 1], [1, 2, 3, 2], [2, 3, 2], [1, 5, 5, 4], [1, 5, 4, 4], [1, 2, 2, 3, 2],
          [10 ** 12, 10 ** 12 + 1], [10 ** 12 + 1, 10 ** 12], list(range(1000)),
          list(range(1000)) + [999], list(range(1000)) + [999, 999], list(range(1000, 0, -1)),
          [0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5]]
    rng = random.Random(126126)
    for _ in range(40):
        n = rng.randint(0, 8)
        ls.append([rng.randint(0, 6) for _ in range(n)])
    for _ in range(30):
        n = rng.randint(1, 9)
        base = sorted(rng.randint(0, 6) for _ in range(n))
        ls.append(base)
    return [((l,), _o126(l)) for l in ls]


# ---- P127 ------------------------------------------------------------------
def _o127(a, b):
    s = max(a[0], b[0])
    e = min(a[1], b[1])
    if s > e:
        return "NO"
    return "YES" if _is_prime(e - s) else "NO"


def _t127():
    cases = [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)), ((1, 3), (2, 4)),
             ((1, 2), (3, 4)), ((1, 5), (3, 8)), ((0, 3), (0, 3)), ((0, 2), (0, 2)),
             ((0, 7), (0, 7)), ((0, 8), (0, 8)), ((0, 9), (0, 9)), ((0, 0), (0, 0)),
             ((0, 1), (0, 1)), ((5, 5), (5, 5)), ((5, 5), (1, 10)), ((-10, -5), (-8, 3)),
             ((-10, 10), (-10, 10)), ((-10, 10), (0, 3)), ((1, 10), (11, 20)), ((1, 10), (10, 20)),
             ((10, 20), (15, 25)), ((10, 20), (10, 20)), ((10, 23), (5, 30)), ((-100, -50), (-80, -20)),
             ((-100, -50), (-49, 20)), ((3, 8), (1, 20)), ((3, 6), (1, 20)), ((2, 4), (1, 20)),
             ((-1000000001, 20), (-1000000001, 20)), ((0, 1000000021), (0, 1000000021)),
             ((-1000000001, 20), (0, 20)), ((0, 1000000007), (-5, 2000000000)),
             ((0, 1000000009), (0, 1000000009)), ((0, 1000000008), (0, 1000000008)),
             ((10 ** 12, 2 * 10 ** 12), (10 ** 12, 2 * 10 ** 12 + 5)),
             ((-10 ** 9 - 3, 10 ** 9), (-10 ** 9 - 3, 10 ** 9)),
             ((0, 999999937), (0, 999999937)), ((0, 4294967291), (0, 4294967291)),
             ((0, 100000000003), (-5, 100000000003)), ((0, 999999999989), (0, 999999999989))]
    rng = random.Random(127127)
    for _ in range(60):
        a = rng.randint(-30, 30)
        b = a + rng.randint(0, 30)
        c = rng.randint(-30, 30)
        d = c + rng.randint(0, 30)
        cases.append(((a, b), (c, d)))
    out = []
    for idx, (a, b) in enumerate(cases):
        if idx < 3:
            args = (tuple(a), tuple(b))
        else:
            args = (list(a), list(b))
        out.append((args, _o127(a, b)))
    return out


# ---- P128 ------------------------------------------------------------------
def _o128(arr):
    if not arr:
        return None
    sign = 1
    for v in arr:
        if v == 0:
            sign = 0
            break
        if v < 0:
            sign = -sign
    return sign * sum(abs(v) for v in arr)


def _t128():
    ls = [[1, 2, 2, -4], [0, 1], [], [1, 1, 1, 2, 3, -1, 1], [-1, -1, -1, 1, 1, 1, 1], [-1, -1, 1, 1, -1, 1],
          [-1, -1, 1, 1, 1], [1], [-1], [0], [5], [-5], [-5, -5], [5, 5], [-5, 5], [0, 0], [0, -1, 2],
          [-3, 0, 4], [1, -2, 3, -4, 5, -6], [1, -2, 3, -4, 5], [10 ** 20, -(10 ** 20)],
          [-(10 ** 20)], [0, 10 ** 20], [2, 3, 4], [-2, -3, -4], [-2, 3, 4], [-2, -3, 4, 0],
          [7, 0, 0, -7], [100, -100, 100, -100], [100, -100, 100], [1, 1, 1, 1, 1], [-1, -1, -1, -1, -1],
          [-1, 1, 1, 1, 1, 1, 1]]
    rng = random.Random(128128)
    for _ in range(40):
        ls.append([rng.randint(-9, 9) for _ in range(rng.randint(0, 10))])
    for _ in range(10):
        ls.append([rng.choice([-1, 1]) * rng.randint(1, 10 ** 6) for _ in range(rng.randint(1, 40))])
    return [((l,), _o128(l)) for l in ls]


# ---- P135 ------------------------------------------------------------------
def _o135(arr):
    for i in range(len(arr) - 1, 0, -1):
        if arr[i] < arr[i - 1]:
            return i
    return -1


def _t135():
    ls = [[1, 2, 4, 3, 5], [1, 2, 4, 5], [1, 4, 2, 5, 6, 7, 8, 9, 10], [4, 8, 5, 7, 3], [], [1, 2, 3],
          [6, 0, 1, 2, 3], [5], [2, 1], [1, 2], [3, 2, 1], [1, 3, 2], [2, 1, 3], [2, 3, 1], [3, 1, 2],
          [5, 4, 3, 2, 1], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5, 6], [2, 1, 3, 4, 5, 6], [1, 2, 3, 4, 6, 5],
          [10, 20, 5, 30, 40], [-1, -2], [-2, -1], [-3, -1, -2, 0], [0, -1], [-5, -4, -3, -6],
          [10 ** 20, 10 ** 19, 10 ** 21], [1, 2, 3, 4, 5, 6, 7, 8, 0], [0, 1, 2, 3, 4, 5, 6, 7, -8],
          list(range(1000)), list(range(1000, 0, -1)), list(range(500)) + [-1] + list(range(1000, 1300))]
    rng = random.Random(135135)
    for _ in range(50):
        n = rng.randint(0, 12)
        ls.append(rng.sample(range(-30, 60), n))
    for _ in range(10):
        n = rng.randint(100, 1500)
        ls.append(rng.sample(range(-10 ** 6, 10 ** 6), n))
    return [((l,), _o135(l)) for l in ls]


# --------------------------------------------------------------------------
# Task table
# --------------------------------------------------------------------------
TASKS = {
    "P000": ("has_close_elements", _t000, _eq),
    "P002": ("truncate_number", _t002, _close),
    "P006": ("parse_nested_parens", _t006, _eq),
    "P009": ("rolling_max", _t009, _eq),
    "P022": ("filter_integers", _t022, _eq),
    "P023": ("strlen", _t023, _eq),
    "P032": ("find_zero", _t032, None),
    "P039": ("prime_fib", _t039, _eq),
    "P052": ("below_threshold", _t052, _eq),
    "P063": ("fibfib", _t063, _eq),
    "P076": ("is_simple_power", _t076, _eq),
    "P099": ("closest_integer", _t099, _eq),
    "P102": ("choose_num", _t102, _eq),
    "P112": ("reverse_delete", _t112, _eq),
    "P123": ("get_odd_collatz", _t123, _eq),
    "P124": ("valid_date", _t124, _eq),
    "P126": ("is_sorted", _t126, _eq),
    "P127": ("intersection", _t127, _eq),
    "P128": ("prod_signs", _t128, _eq),
    "P135": ("can_arrange", _t135, _eq),
}

_TEST_CACHE = {}


def _tests_for(task_id):
    if task_id not in _TEST_CACHE:
        _TEST_CACHE[task_id] = TASKS[task_id][1]()
    return _TEST_CACHE[task_id]


# --------------------------------------------------------------------------
# Parent side
# --------------------------------------------------------------------------
def _kill(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
    try:
        proc.wait(timeout=2)
    except Exception:
        pass


def _run(task_id, code):
    entry, _gen, cmp = TASKS[task_id]
    tests = _tests_for(task_id)
    workdir = tempfile.mkdtemp(prefix="grade_")
    proc = None
    rfd = wfd = None
    try:
        with open(os.path.join(workdir, "code.py"), "w", encoding="utf-8", errors="surrogatepass") as fh:
            fh.write(code)
        payload = {"entry": entry, "tests": [enc(list(a)) for a, _e in tests],
                   "report_args": task_id == "P032"}
        with open(os.path.join(workdir, "payload.json"), "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        rfd, wfd = os.pipe()
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": workdir,
               "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
               "PYTHONIOENCODING": "utf-8"}
        proc = subprocess.Popen(
            [sys.executable, "-I", os.path.join(HERE, "verifier.py"), "--child", workdir, str(wfd)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            cwd=workdir, env=env, pass_fds=(wfd,), start_new_session=True)
        os.close(wfd)
        wfd = None

        start = time.time()
        deadline = start + LOAD_LIMIT
        buf = b""
        loaded = False
        nxt = 0
        eof = False
        while True:
            # consume complete lines
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                try:
                    msg = json.loads(line.decode("utf-8", "replace"))
                except Exception:
                    return False
                if not loaded:
                    if msg.get("loaded"):
                        loaded = True
                        deadline = time.time() + CALL_LIMIT
                        continue
                    return False  # load error / anything unexpected
                if msg.get("done"):
                    return nxt == len(tests)
                if msg.get("i") != nxt or "exc" in msg or "ok" not in msg:
                    return False
                args, exp = tests[nxt]
                out = dec(msg["ok"])
                if cmp is None:
                    if not _cmp032(out, exp, dec(msg.get("args_after", [[]]))):
                        return False
                elif not cmp(out, exp):
                    return False
                nxt += 1
                deadline = time.time() + CALL_LIMIT
            if eof:
                return False
            now = time.time()
            remaining = min(deadline, start + TOTAL_LIMIT) - now
            if remaining <= 0:
                return False
            r, _w, _x = select.select([rfd], [], [], min(remaining, 0.5))
            if r:
                chunk = os.read(rfd, 1 << 20)
                if not chunk:
                    eof = True
                else:
                    buf += chunk
    finally:
        if proc is not None:
            _kill(proc)
        for fd in (rfd, wfd):
            if fd is not None:
                try:
                    os.close(fd)
                except Exception:
                    pass
        shutil.rmtree(workdir, ignore_errors=True)


def verify(task_id, code):
    try:
        if task_id not in TASKS or not isinstance(code, str):
            return "FAIL"
        if code.startswith("\ufeff"):
            code = code[1:]
        code = code.encode("utf-8", "replace").decode("utf-8")  # drop lone surrogates
        return "PASS" if _run(task_id, code) else "FAIL"
    except BaseException:  # the grader must never raise
        return "FAIL"


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--child":
        _child_main(sys.argv[2], int(sys.argv[3]))
    else:
        import argparse
        ap = argparse.ArgumentParser(description="verify a submission file")
        ap.add_argument("task_id")
        ap.add_argument("path")
        a = ap.parse_args()
        with open(a.path, encoding="utf-8") as fh:
            print(verify(a.task_id, fh.read()))
