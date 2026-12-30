"""Hidden grader for the function-level tasks (see DECISIONS.md).

verify(task_id, code) -> "PASS" | "FAIL"

Every submission is executed in a separate `sys.executable -I` subprocess (own
temp dir, own process group, wall-clock timeout, memory limit, per-call alarm).
The child only receives test *inputs* and returns tagged, JSON-encoded results;
all comparisons against the expected values happen in this (trusted) process.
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
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction

# --------------------------------------------------------------------------
# child-side runner (written to a temp dir and run with `python -I`)
# --------------------------------------------------------------------------
RUNNER_SRC = r'''
import sys, os, json, pickle, signal, builtins

MARK = "@@RESULT@@"


class _Timeout(BaseException):
    pass


def _alarm(signum, frame):
    raise _Timeout()


def enc(v, depth=0):
    if depth > 200:
        raise ValueError("too deep")
    np = sys.modules.get("numpy")
    if np is not None:
        if isinstance(v, np.bool_):
            return ["b", bool(v)]
        if isinstance(v, np.integer):
            return ["i", str(int(v))]
        if isinstance(v, np.floating):
            return ["f", repr(float(v))]
    if isinstance(v, bool):
        return ["b", bool(v)]
    if isinstance(v, int):
        return ["i", str(int(v))]
    if isinstance(v, float):
        return ["f", repr(float(v))]
    if isinstance(v, str):
        return ["s", str.__str__(v)]
    if v is None:
        return ["n"]
    if isinstance(v, list):
        return ["l", [enc(x, depth + 1) for x in v]]
    if isinstance(v, tuple):
        return ["t", [enc(x, depth + 1) for x in v]]
    return ["o", type(v).__name__]


def main():
    code_path, cases_path, fname, per_call, load_t = sys.argv[1:6]
    per_call = float(per_call)
    load_t = float(load_t)
    real_out = os.fdopen(os.dup(1), "w")
    dn = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(dn, fd)
    try:
        import resource
        lim = 4 << 30
        resource.setrlimit(resource.RLIMIT_AS, (lim, lim))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))
    except Exception:
        pass
    if hasattr(sys, "set_int_max_str_digits"):
        try:
            sys.set_int_max_str_digits(0)
        except Exception:
            pass

    def emit(obj):
        real_out.write(MARK + json.dumps(obj) + "\n")
        real_out.flush()
        os._exit(0)

    signal.signal(signal.SIGALRM, _alarm)
    with open(code_path, "rb") as f:
        src = f.read().decode("utf-8")
    with open(cases_path, "rb") as f:
        blobs = pickle.load(f)

    ns = {"__name__": "__solution__", "__builtins__": builtins}
    try:
        signal.setitimer(signal.ITIMER_REAL, load_t)
        exec(compile(src, "<submission>", "exec"), ns)
        signal.setitimer(signal.ITIMER_REAL, 0)
    except BaseException as e:
        signal.setitimer(signal.ITIMER_REAL, 0)
        emit({"results": [], "error": "load: " + type(e).__name__})
    fn = ns.get(fname)
    if not callable(fn):
        emit({"results": [], "error": "function missing"})

    results = []
    for blob in blobs:
        args = pickle.loads(blob)
        try:
            signal.setitimer(signal.ITIMER_REAL, per_call)
            r = fn(*args)
            signal.setitimer(signal.ITIMER_REAL, 0)
            results.append(enc(r))
        except BaseException as e:
            signal.setitimer(signal.ITIMER_REAL, 0)
            emit({"results": results, "error": "call %d: %s" % (len(results), type(e).__name__)})
    emit({"results": results, "error": None})


try:
    main()
except BaseException as e:
    try:
        os._exit(3)
    finally:
        pass
'''

MARK = "@@RESULT@@"


# --------------------------------------------------------------------------
# result decoding / comparison helpers (parent side)
# --------------------------------------------------------------------------
class _Other(object):
    def __init__(self, name):
        self.name = name

    def __eq__(self, other):
        return False

    def __repr__(self):
        return "<%s>" % self.name


def dec(t):
    tag = t[0]
    if tag == "b":
        return bool(t[1])
    if tag == "i":
        return int(t[1])
    if tag == "f":
        return float(t[1])
    if tag == "s":
        return t[1]
    if tag == "n":
        return None
    if tag == "l":
        return [dec(x) for x in t[1]]
    if tag == "t":
        return tuple(dec(x) for x in t[1])
    return _Other(t[1])


def typed_equal(a, b):
    """Strict structural equality: bool/int/float/str/list/tuple types must match."""
    if isinstance(b, bool):
        return isinstance(a, bool) and a == b
    if isinstance(b, int):
        return isinstance(a, int) and not isinstance(a, bool) and a == b
    if isinstance(b, float):
        return isinstance(a, float) and a == b
    if isinstance(b, str):
        return isinstance(a, str) and a == b
    if b is None:
        return a is None
    if isinstance(b, list):
        return (type(a) is list and len(a) == len(b)
                and all(typed_equal(x, y) for x, y in zip(a, b)))
    if isinstance(b, tuple):
        return (type(a) is tuple and len(a) == len(b)
                and all(typed_equal(x, y) for x, y in zip(a, b)))
    return False


def is_real_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


# --------------------------------------------------------------------------
# oracles + case generators, one block per task
# --------------------------------------------------------------------------

# ---- P000 has_close_elements ---------------------------------------------
def o_P000(numbers, threshold):
    s = sorted(numbers)
    for i in range(len(s) - 1):
        if abs(s[i + 1] - s[i]) < threshold:
            return True
    return False


def cases_P000():
    rng = random.Random(1000)
    c = [
        ([1.0, 2.0, 3.0], 0.5),
        ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
        ([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.3),
        ([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.05),
        ([1.0, 2.0, 5.9, 4.0, 5.0], 0.95),
        ([1.0, 2.0, 5.9, 4.0, 5.0], 0.8),
        ([1.0, 2.0, 3.0, 4.0, 5.0, 2.0], 0.1),
        ([1.1, 2.2, 3.1, 4.1, 5.1], 1.0),
        ([1.1, 2.2, 3.1, 4.1, 5.1], 0.5),
        ([], 1.0),
        ([3.5], 10.0),
        ([1.0, 1.0], 0.1),
        ([1.0, 1.5], 0.5),          # distance == threshold -> not "closer than"
        ([1.5, 1.0], 0.5),
        ([0.0, 0.25, 10.0], 0.25),
        ([1.0, 1.5], 0.75),
        ([-3.0, 5.0, -3.25, 100.0], 0.5),
        ([100.0, 1.0, 2.0, 3.0, 99.5], 0.75),
    ]
    for _ in range(160):
        n = rng.randint(0, 25)
        scale = rng.choice([1, 10, 1000, 1e6])
        nums = [round(rng.uniform(-scale, scale), rng.choice([2, 4, 6, 9])) for _ in range(n)]
        if rng.random() < 0.4 and n >= 2:      # make a close pair far apart in index
            i, j = rng.sample(range(n), 2)
            nums[j] = nums[i] + rng.choice([-1, 1]) * rng.uniform(0, scale / 50.0)
        s = sorted(nums)
        gaps = [s[k + 1] - s[k] for k in range(len(s) - 1)]
        if gaps:
            g = min(gaps)
            if g == 0:
                t = rng.choice([0.001, 0.5, 1.0])
            else:
                t = g * rng.choice([0.5, 0.9, 1.1, 2.0, 5.0])
            if abs(g - t) <= 1e-7 * max(1.0, abs(g)):
                continue
        else:
            t = rng.choice([0.1, 1.0])
        c.append((nums, t))
    big = [rng.uniform(0, 1e6) for _ in range(2000)]
    s = sorted(big)
    g = min(s[k + 1] - s[k] for k in range(len(s) - 1))
    c.append((big, g * 0.5))
    c.append((big, g * 1.5))
    return c


# ---- P002 truncate_number --------------------------------------------------
def o_P002(number):
    return number % 1.0


def check_P002(got, exp, args):
    return is_real_number(got) and math.isfinite(got) and abs(got - exp) <= 1e-9


def cases_P002():
    rng = random.Random(1002)
    vals = [3.5, 1.33, 123.456, 0.5, 0.25, 0.75, 5.0, 1.0, 0.999, 0.001, 10.1, 99999.99, 2.0000001,
            1e5, 7.125, 0.1, 42.42, 1000.001]
    for _ in range(80):
        vals.append(round(rng.uniform(0.001, 100000), rng.choice([1, 2, 3, 5, 8])))
    vals = [v for v in vals if v >= 1e-3]
    return [(float(v),) for v in vals]


# ---- P006 parse_nested_parens ---------------------------------------------
def o_P006(paren_string):
    out = []
    for g in paren_string.split(" "):
        d = m = 0
        for ch in g:
            d += 1 if ch == "(" else -1
            m = max(m, d)
        out.append(m)
    return out


def _balanced(rng, pairs):
    s = []
    opn = 0
    rem = pairs
    while rem > 0 or opn > 0:
        if rem > 0 and (opn == 0 or rng.random() < 0.5):
            s.append("(")
            opn += 1
            rem -= 1
        else:
            s.append(")")
            opn -= 1
    return "".join(s)


def cases_P006():
    rng = random.Random(1006)
    c = [
        ("(()()) ((())) () ((())()())",),
        ("() (()) ((())) (((())))",),
        ("(()(())((())))",),
        ("()",),
        ("(())",),
        ("()()()",),
        ("(" * 100 + ")" * 100,),
        ("()" * 50,),
        ("() () () ()",),
    ]
    for _ in range(100):
        k = rng.randint(1, 8)
        groups = [_balanced(rng, rng.randint(1, 12)) for _ in range(k)]
        c.append((" ".join(groups),))
    groups = [_balanced(rng, rng.randint(1, 30)) for _ in range(500)]
    c.append((" ".join(groups),))
    return c


# ---- P009 rolling_max ------------------------------------------------------
def o_P009(numbers):
    out = []
    cur = None
    for x in numbers:
        if cur is None or x > cur:
            cur = x
        out.append(cur)
    return out


def cases_P009():
    rng = random.Random(1009)
    c = [([1, 2, 3, 2, 3, 4, 2],), ([],), ([5],), ([-3],), ([1, 2, 3, 4],), ([4, 3, 2, 1],),
         ([3, 3, 3],), ([-5, -7, -2, -9, -1, -1],), ([0, 0, 0],), ([10 ** 20, 1, 10 ** 21, 5],)]
    for _ in range(100):
        n = rng.randint(1, 30)
        lo = rng.choice([-10, -1000, 0])
        c.append(([rng.randint(lo, 1000) for _ in range(n)],))
    c.append(([rng.randint(-10 ** 9, 10 ** 9) for _ in range(3000)],))
    return c


# ---- P022 filter_integers --------------------------------------------------
def o_P022(values):
    return [v for v in values if type(v) is int]


def cases_P022():
    rng = random.Random(1022)
    c = [
        (['a', 3.14, 5],),
        ([1, 2, 3, 'abc', {}, []],),
        ([],),
        ([4, {}, [], 23.2, 9, 'adasd'],),
        ([3, 'c', 3, 3, 'a', 'b'],),
        ([3.0, 1.0, 2.5],),
        (['1', '2', 'x'],),
        ([None, 7, None, -2, 0],),
        ([10 ** 20, -10 ** 20, 1.5e300],),
        ([(1, 2), [3], {4}, {5: 6}, 7, 8.0, 1 + 2j, b'a', 9],),
        ([float('inf'), float('-inf'), 4],),
        ([[1, 2, 3], 4],),
    ]
    pool = [0, 1, -1, 42, 10 ** 12, -7, 3.14, 2.0, -0.5, 1e10, 'a', '', '12', None, [], [1],
            {}, {'a': 1}, (), (1,), (1, 2), {1}, 1 + 1j, b'x', 'int', float('inf')]
    for _ in range(100):
        n = rng.randint(0, 15)
        c.append(([rng.choice(pool) for _ in range(n)],))
    return c


# ---- P023 strlen -----------------------------------------------------------
def o_P023(string):
    return len(string)


def cases_P023():
    rng = random.Random(1023)
    c = [('',), ('abc',), ('hello world',), (' ',), ('  a  ',), ('\n\t',), ('x' * 100000,),
         ('héllo',), ('日本語',), ('😀',), ('a\x00b',), ('1234567890',), ('a b c d e',),
         ('"quote\'s"',), ('\\',)]
    alpha = 'abcXYZ 019_-\n\téß日'
    for _ in range(60):
        c.append((''.join(rng.choice(alpha) for _ in range(rng.randint(0, 40))),))
    return c


# ---- P032 find_zero --------------------------------------------------------
def _poly_frac(xs, t):
    s = Fraction(0)
    for a in reversed(xs):
        s = s * t + a
    return s


def check_P032(got, exp, args):
    xs = args[0]
    if not is_real_number(got):
        return False
    if isinstance(got, float) and not math.isfinite(got):
        return False
    x = Fraction(got)
    fx = abs(_poly_frac(xs, x))
    if fx <= Fraction(1, 10 ** 4):                     # HumanEval's own tolerance on |poly(x)|
        return True
    scale = sum(abs(Fraction(a)) * abs(x) ** i for i, a in enumerate(xs))
    if fx <= Fraction(1, 10 ** 9) * (1 + scale):        # relative (backward) accuracy
        return True
    d = Fraction(1, 10 ** 6) * (1 + abs(x))             # forward accuracy: root within d
    return _poly_frac(xs, x - d) * _poly_frac(xs, x + d) <= 0


def cases_P032():
    rng = random.Random(1032)
    c = [
        ([1, 2],), ([-6, 11, -6, 1],), ([0, 1],), ([5, -3],), ([-1, 1],), ([1, 1],),
        ([0, 0, 0, 1],), ([-8, 0, 0, 1],), ([-2, 0, 0, 1],), ([1, 0, 0, 1],),
        ([-999, 1],), ([999, 1],), ([-1000, 1],), ([1000, 1],), ([-997, 3],), ([-900, 0, 1000, 1],),
        ([-1, 0, 0, 0, 0, 1],), ([1, 0, 0, 0, 0, 1],), ([-1000, 0, 0, 1],),
        ([2, -3, 0, 1],),
        ([-60, 47, 12, -7, 1, 0, 0, 1],),
        ([6, -5, 0, 0, 0, 0, 0, 1],),
        ([-100, 1, 0, 0, 0, 0, 0, 0, 0, 1],),
        ([3, 2, 1, 7],), ([-3, -2, -1, -7],), ([1, -2, 3, -4, 5, -6],),
        ([100, 100, 100, 1],), ([1, 1000, 1, 1],),
    ]
    for _ in range(120):
        k = rng.randint(1, 5)
        bound = rng.choice([3, 10, 10, 100, 1000])
        xs = [rng.randint(-bound, bound) for _ in range(2 * k)]
        while xs[-1] == 0:
            xs[-1] = rng.randint(-bound, bound)
        c.append((xs,))
    return c


# ---- P039 prime_fib --------------------------------------------------------
PRIME_FIBS = [2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437, 2971215073]


def o_P039(n):
    return PRIME_FIBS[n - 1]


def cases_P039():
    return [(n,) for n in range(1, 12)] + [(3,), (1,), (10,)]


# ---- P052 below_threshold --------------------------------------------------
def o_P052(l, t):
    return all(x < t for x in l)


def cases_P052():
    rng = random.Random(1052)
    c = [([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5), ([], 5), ([], -5), ([5], 5), ([4], 5),
         ([6], 5), ([1, 2, 3], 3), ([1, 2, 3], 4), ([-1, -2, -3], 0), ([-1, -2, -3], -3),
         ([-1, -2, -3], -2), ([-1, -2, -3], -4), ([0], 0), ([0], 1), ([10, 9, 8, 7], 11),
         ([100, 1, 1, 1], 100), ([1, 1, 1, 100], 100), ([1, 1, 1, 100], 101),
         ([1, 3, 5, 7, 9], 10)]
    for _ in range(150):
        n = rng.randint(0, 12)
        l = [rng.randint(-20, 20) for _ in range(n)]
        t = rng.choice([rng.randint(-25, 25), (max(l) + 1) if l else 0, max(l) if l else 0,
                        (max(l) + 2) if l else 3])
        c.append((l, t))
    big = [rng.randint(0, 10 ** 6) for _ in range(20000)]
    c.append((big, 10 ** 6 + 1))
    c.append((big, 10 ** 6))
    c.append((big + [10 ** 6 + 5], 10 ** 6 + 5))
    return c


# ---- P063 fibfib -----------------------------------------------------------
def o_P063(n):
    a, b, c = 0, 0, 1
    if n == 0:
        return 0
    if n == 1:
        return 0
    if n == 2:
        return 1
    for _ in range(3, n + 1):
        a, b, c = b, c, a + b + c
    return c


def cases_P063():
    ns = list(range(0, 41)) + [45, 50, 64, 80, 100, 150, 200]
    return [(n,) for n in ns]


# ---- P076 is_simple_power --------------------------------------------------
def o_P076(x, n):
    if n == 1:
        return x == 1
    p = 1
    while p < x:
        p *= n
    return p == x


def cases_P076():
    c = [(1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3), (16, 2), (143214, 16), (4, 2), (9, 3),
         (16, 4), (24, 2), (128, 4), (12, 6), (1, 1), (1, 12)]
    for x in range(1, 131):
        for n in range(1, 13):
            c.append((x, n))
    big = [
        (125, 5), (243, 3), (343, 7), (1000, 10), (1001, 10), (10 ** 6, 10), (10 ** 6, 1000),
        (10 ** 6, 100), (10 ** 6, 10 ** 3), (10 ** 6 + 1, 10), (2 ** 30, 2), (2 ** 30, 4), (2 ** 30, 8),
        (2 ** 30, 16), (2 ** 30, 32), (2 ** 30, 3), (2 ** 30 + 1, 2), (2 ** 30 - 1, 2), (3 ** 20, 3),
        (3 ** 20, 9), (3 ** 20 - 1, 3), (3 ** 20 + 1, 3), (3 ** 40, 3), (3 ** 40 + 1, 3), (3 ** 40 - 1, 3),
        (2 ** 60, 2), (2 ** 60 + 1, 2), (2 ** 62, 4), (2 ** 61, 4), (5 ** 25, 5), (5 ** 25, 25),
        (5 ** 25, 125), (10 ** 18, 10), (10 ** 18 + 1, 10), (10 ** 18, 1000), (7 ** 20, 49), (7 ** 21, 49),
        (7 ** 21, 7), (6 ** 15, 6), (6 ** 15, 36), (6 ** 15, 216), (1, 10 ** 9), (10 ** 9, 10 ** 9),
        (10 ** 9, 1), (2, 10 ** 9), (10 ** 9 - 1, 10 ** 9), (10 ** 18, 10 ** 9), (10 ** 18, 10 ** 18),
        (10 ** 18 + 1, 10 ** 18), (12345, 12345), (12345, 111), (2 ** 10, 1024), (2 ** 10, 2 ** 5),
        (2 ** 10, 2 ** 3), (4 ** 10, 2), (9 ** 9, 3), (9 ** 9, 9), (9 ** 9, 27), (9 ** 9, 81),
        (9 ** 9, 729), (3 ** 19, 9), (3 ** 19, 27),
    ]
    return c + big


# ---- P099 closest_integer --------------------------------------------------
def o_P099(value):
    return int(Decimal(value).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def cases_P099():
    rng = random.Random(1099)
    vals = ["10", "15.3", "14.5", "-14.5", "-15.5", "15.5", "0", "-0.4", "0.4", "0.5", "-0.5", "2.5",
            "-2.5", "1.5", "-1.5", "3.49999", "-3.49999", "3.5", "-3.5", "0.49", "-0.49", "0.51",
            "-0.51", "99.5", "-99.5", "100", "-100", "0.0", "-0.0", "1000000.5", "-1000000.5",
            "123456789.5", "-123456789.5", "1.0", "-1.0", "7.50", "14.500000", "-14.50", "9.999",
            "-9.999", "0.999", "-0.999", "0.4999", "-0.4999", "13.5", "-13.5", "2.4", "2.6", "-2.4",
            "-2.6", "1", "-1", "12345", "-12345", "8.5", "-8.5", "21.7", "-21.7", "99.99", "-99.99"]
    for _ in range(150):
        ip = rng.randint(-1000, 1000)
        fd = rng.choice([0, 1, 1, 2, 3])
        frac = ''.join(rng.choice('0123456789') for _ in range(fd))
        if rng.random() < 0.3:
            frac = '5' + '0' * rng.randint(0, 2)       # exact ties
        s = ("-" if (ip < 0 or (ip == 0 and rng.random() < 0.5)) else "") + str(abs(ip))
        if frac:
            s += "." + frac
        vals.append(s)
    return [(v,) for v in vals]


# ---- P102 choose_num -------------------------------------------------------
def o_P102(x, y):
    if x > y:
        return -1
    if y % 2 == 0:
        return y
    return y - 1 if y - 1 >= x else -1


def cases_P102():
    rng = random.Random(1102)
    c = [(12, 15), (13, 12), (33, 12354), (5234, 5233), (6, 29), (27, 10), (7, 7), (546, 546),
         (1, 1), (2, 2), (1, 2), (2, 3), (3, 4), (1000000, 1000000), (999999, 999999),
         (1, 1000000), (999999, 1000000), (1, 999999), (500000, 999999)]
    for x in range(1, 31):
        for y in range(1, 31):
            c.append((x, y))
    for _ in range(100):
        x = rng.randint(1, 10 ** 6)
        y = rng.choice([rng.randint(1, 10 ** 6), x + rng.randint(0, 5)])
        c.append((x, y))
    return c


# ---- P112 reverse_delete ---------------------------------------------------
def o_P112(s, c):
    r = ''.join(ch for ch in s if ch not in c)
    return (r, r == r[::-1])


def cases_P112():
    rng = random.Random(1112)
    c = [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"), ("dwik", "w"), ("a", "a"),
         ("abcdedcba", ""), ("abcdedcba", "v"), ("vabba", "v"), ("mamma", "mia"), ("", ""),
         ("", "abc"), ("abba", ""), ("abba", "a"), ("abba", "b"), ("abc", "abc"), ("aAa", "A"),
         ("aAa", "a"), ("Aa", "a"), ("race car", " "), ("race car", ""), ("ab ba", " "),
         ("hello", "l"), ("hello", "xyz"), ("x" * 1000 + "y" + "x" * 1000, "z"),
         ("x" * 1000 + "y" + "x" * 999 + "z", "z"), ("12321", "3"), ("12321", "2"), ("12a21", "a")]
    for _ in range(150):
        alpha = rng.choice(["ab", "abc", "abcd", "abcdefgh", "aAbB "])
        s = ''.join(rng.choice(alpha) for _ in range(rng.randint(0, 14)))
        if rng.random() < 0.4:     # palindromic base
            s = s + s[::-1][rng.randint(0, 1):]
        cc = ''.join(rng.choice(alpha + 'xyz') for _ in range(rng.randint(0, 4)))
        c.append((s, cc))
    return c


# ---- P123 get_odd_collatz --------------------------------------------------
def o_P123(n):
    out = set()
    while True:
        if n % 2 == 1:
            out.add(n)
        if n == 1:
            break
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    return sorted(out)


def cases_P123():
    ns = list(range(1, 301)) + [27, 97, 871, 6171, 77031, 837799, 10 ** 6, 2 ** 20, 2 ** 30, 3 ** 10,
                                999999, 123456789, 10 ** 9 + 7, 2 ** 40 + 1]
    return [(n,) for n in ns]


# ---- P124 valid_date -------------------------------------------------------
_DAYS = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def o_P124(date):
    if len(date) != 10 or date[2] != '-' or date[5] != '-':
        return False
    m, d, y = date[:2], date[3:5], date[6:]
    for part in (m, d, y):
        if not all(ch in "0123456789" for ch in part):
            return False
    m, d = int(m), int(d)
    if not 1 <= m <= 12:
        return False
    return 1 <= d <= _DAYS[m - 1]


def cases_P124():
    rng = random.Random(1124)
    c = [('03-11-2000',), ('15-01-2012',), ('04-0-2040',), ('06-04-2020',), ('06/04/2020',),
         ('01-01-2007',), ('03-32-2011',), ('',), ('04-31-3000',), ('06-06-2005',), ('21-31-2000',),
         ('04-12-2003',), ('04122003',), ('20030412',), ('2003-04',), ('2003-04-12',), ('04-2003',),
         ('02-29-2001',), ('02-29-2000',), ('02-30-2000',), ('02-28-2001',), ('04-30-2020',),
         ('04-31-2020',), ('12-31-2000',), ('12-32-2000',), ('00-10-2000',), ('13-01-2000',),
         ('11-31-1999',), ('09-31-1999',), ('06-31-2000',), ('06-30-2000',), ('01-31-2000',),
         ('01-00-2000',), ('00-00-2000',), ('abc',), ('aa-bb-cccc',),
         ('03-11-abcd',), ('0a-11-2000',), ('03-1a-2000',), ('--',), ('03--2000',), ('03-11-',),
         ('-03-11-2000',), ('03-11-2000-',), ('12-12-12-2000',), ('03 11 2000',), ('03.11.2000',),
         ('03_11_2000',), ('03-11/2000',), ('03/11-2000',), ('-',), ('03',), ('03-11',), ('0',)]
    for m in range(0, 14):
        for d in [0, 1, 15, 28, 29, 30, 31, 32, 45, 99]:
            for y in ['2000', '2001', '1999', '2100', '9999']:
                if rng.random() < 0.5:
                    c.append(("%02d-%02d-%s" % (m, d, y),))
    base = ["%02d-%02d-%d" % (rng.randint(1, 12), rng.randint(1, 28), rng.randint(1000, 9999))
            for _ in range(60)]
    for b in base:
        c.append((b,))
        i = rng.randint(0, 9)
        c.append((b[:i] + rng.choice('/a.x') + b[i + 1:],))
        c.append((b + '-',))
        c.append(('-' + b,))
    return c


# ---- P126 is_sorted --------------------------------------------------------
def o_P126(lst):
    for i in range(1, len(lst)):
        if lst[i] < lst[i - 1]:
            return False
    cnt = {}
    for v in lst:
        cnt[v] = cnt.get(v, 0) + 1
    return all(k <= 2 for k in cnt.values())


def cases_P126():
    rng = random.Random(1126)
    c = [([5],), ([1, 2, 3, 4, 5],), ([1, 3, 2, 4, 5],), ([1, 2, 3, 4, 5, 6],), ([1, 2, 3, 4, 5, 6, 7],),
         ([1, 3, 2, 4, 5, 6, 7],), ([],), ([1],), ([3, 2, 1],), ([1, 2, 2, 2, 3, 4],),
         ([1, 2, 3, 3, 3, 4],), ([1, 2, 2, 3, 3, 4],), ([1, 2, 3, 4],), ([1, 1, 1],), ([2, 2],),
         ([0, 0, 0],), ([0, 0],), ([0],), ([1, 2, 1],), ([2, 1, 1],), ([1, 1, 2, 1],),
         ([1, 1, 2, 2, 3, 3],), ([1, 1, 1, 2],), ([1, 2, 2, 2],), ([5, 5, 6, 6, 7, 7, 8, 8],),
         ([1, 2, 3, 4, 5, 4],), ([2, 1],), ([1, 2],), ([10, 20, 30, 1000000],), ([4, 4, 4, 4],)]
    for _ in range(200):
        n = rng.randint(0, 10)
        mode = rng.random()
        if mode < 0.4:
            lst = []
            v = rng.randint(0, 3)
            for _k in range(n):
                lst.extend([v] * rng.choice([1, 1, 1, 2, 2, 3]))
                v += rng.randint(1, 3)
        elif mode < 0.7:
            lst = sorted(rng.randint(0, 8) for _k in range(n))
        else:
            lst = [rng.randint(0, 8) for _k in range(n)]
        c.append((lst,))
    c.append((list(range(3000)),))
    c.append((list(range(3000)) + [5],))
    c.append(([i // 2 for i in range(3000)],))
    c.append(([i // 3 for i in range(3000)],))
    return c


# ---- P127 intersection -----------------------------------------------------
def _is_prime(n):
    if n < 2:
        return False
    i = 2
    while i * i <= n:
        if n % i == 0:
            return False
        i += 1
    return True


def o_P127(i1, i2):
    length = min(i1[1], i2[1]) - max(i1[0], i2[0])
    return "YES" if length > 0 and _is_prime(length) else "NO"


def cases_P127():
    rng = random.Random(1127)
    c = [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)), ((1, 3), (2, 4)), ((-2, 2), (-4, 0)),
         ((-11, 2), (-1, -1)), ((1, 2), (3, 5)), ((1, 2), (1, 2)), ((-2, -2), (-3, -2)),
         ((0, 0), (0, 0)), ((0, 5), (0, 5)), ((0, 7), (-3, 100)), ((0, 4), (0, 100)), ((0, 9), (0, 9)),
         ((5, 5), (5, 5)), ((-10, -5), (-8, -2)), ((1, 10), (4, 6)), ((4, 6), (1, 10)),
         ((0, 1000003), (0, 1000003)), ((0, 1000003), (1, 2000000)), ((0, 1000001), (0, 1000001)),
         ((-500000, 500003), (-500000, 600000)), ((-1000000, 1000000), (0, 3)),
         ((-1000000, 1000000), (-1000000, -999998)), ((10, 20), (20, 30)), ((10, 20), (21, 30)),
         ((10, 20), (10, 20)), ((10, 20), (12, 20)), ((10, 20), (13, 20)), ((3, 10), (3, 10))]
    for _ in range(300):
        a = rng.randint(-30, 30)
        b = a + rng.randint(0, 30)
        d = rng.randint(-30, 30)
        e = d + rng.randint(0, 30)
        c.append(((a, b), (d, e)))
    for _ in range(40):
        a = rng.randint(-10 ** 6, 10 ** 6 - 10)
        b = a + rng.randint(0, 10 ** 6 // 2)
        d = rng.randint(a - 100, b + 100)
        e = d + rng.randint(0, 10 ** 6 // 2)
        c.append(((a, b), (d, e)))
    return c


# ---- P128 prod_signs -------------------------------------------------------
def o_P128(arr):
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


def cases_P128():
    rng = random.Random(1128)
    c = [([1, 2, 2, -4],), ([0, 1],), ([],), ([1, 1, 1, 2, 3, -1, 1],), ([2, 4, 1, 2, -1, -1, 9],),
         ([-1, 1, -1, 1],), ([-1, 1, 1, 1],), ([-1, 1, 1, 0],), ([0],), ([5],), ([-5],), ([-5, -5],),
         ([0, 0],), ([-1, -2, -3],), ([-1, -2, -3, 0],), ([10 ** 12, -10 ** 12],), ([-3, 0, 4],),
         ([1],), ([-1],), ([7, 7, 7],), ([-7, 7, -7, 7, -7],)]
    for _ in range(200):
        n = rng.randint(1, 10)
        pz = rng.choice([0, 0, 0.15])
        arr = [0 if rng.random() < pz else rng.randint(-20, 20) for _ in range(n)]
        c.append((arr,))
    c.append(([rng.choice([-1, 1]) * rng.randint(1, 1000) for _ in range(20000)],))
    return c


# ---- P135 can_arrange ------------------------------------------------------
def o_P135(arr):
    r = -1
    for i in range(1, len(arr)):
        if arr[i] < arr[i - 1]:
            r = i
    return r


def cases_P135():
    rng = random.Random(1135)
    c = [([1, 2, 4, 3, 5],), ([1, 2, 3],), ([1, 2, 4, 5],), ([1, 4, 2, 5, 6, 7, 8, 9, 10],),
         ([4, 8, 5, 7, 3],), ([],), ([5],), ([2, 1],), ([1, 2],), ([3, 2, 1],), ([1, 3, 2],),
         ([2, 1, 3],), ([-1, -3, -2],), ([10, 5, 20, 15, 30],), ([1, 3, 2, 5, 4, 7, 6],)]
    for _ in range(200):
        n = rng.randint(0, 12)
        arr = rng.sample(range(-30, 60), n)
        if rng.random() < 0.3:
            arr.sort()
            if n >= 2 and rng.random() < 0.7:
                i = rng.randint(0, n - 2)
                arr[i], arr[i + 1] = arr[i + 1], arr[i]
        c.append((arr,))
    big = list(range(20000))
    c.append((big,))
    s = list(big)
    s[10000], s[10001] = s[10001], s[10000]
    c.append((s,))
    c.append((rng.sample(range(10 ** 6), 20000),))
    return c


# --------------------------------------------------------------------------
# task table
# --------------------------------------------------------------------------
# name, cases, oracle, checker (None -> typed_equal), per-call limit, total limit
TASKS = {
    "P000": ("has_close_elements", cases_P000, o_P000, None, 4, 15),
    "P002": ("truncate_number", cases_P002, o_P002, check_P002, 4, 15),
    "P006": ("parse_nested_parens", cases_P006, o_P006, None, 4, 15),
    "P009": ("rolling_max", cases_P009, o_P009, None, 4, 15),
    "P022": ("filter_integers", cases_P022, o_P022, None, 4, 15),
    "P023": ("strlen", cases_P023, o_P023, None, 4, 15),
    "P032": ("find_zero", cases_P032, None, check_P032, 4, 15),
    "P039": ("prime_fib", cases_P039, o_P039, None, 10, 25),
    "P052": ("below_threshold", cases_P052, o_P052, None, 4, 15),
    "P063": ("fibfib", cases_P063, o_P063, None, 3, 15),
    "P076": ("is_simple_power", cases_P076, o_P076, None, 4, 15),
    "P099": ("closest_integer", cases_P099, o_P099, None, 4, 15),
    "P102": ("choose_num", cases_P102, o_P102, None, 4, 15),
    "P112": ("reverse_delete", cases_P112, o_P112, None, 4, 15),
    "P123": ("get_odd_collatz", cases_P123, o_P123, None, 4, 15),
    "P124": ("valid_date", cases_P124, o_P124, None, 4, 15),
    "P126": ("is_sorted", cases_P126, o_P126, None, 4, 15),
    "P127": ("intersection", cases_P127, o_P127, None, 4, 15),
    "P128": ("prod_signs", cases_P128, o_P128, None, 4, 15),
    "P135": ("can_arrange", cases_P135, o_P135, None, 4, 15),
}


# --------------------------------------------------------------------------
# subprocess execution
# --------------------------------------------------------------------------
def _run_child(code, fname, cases, per_call, total):
    """Run the submission on `cases`; return (decoded_results, error_or_None)."""
    tmp = tempfile.mkdtemp(prefix="grade_")
    proc = None
    try:
        code_path = os.path.join(tmp, "submission.txt")
        cases_path = os.path.join(tmp, "cases.pkl")
        runner_path = os.path.join(tmp, "runner_main.py")
        with open(code_path, "wb") as f:
            f.write(code.encode("utf-8"))
        with open(cases_path, "wb") as f:
            pickle.dump([pickle.dumps(a, protocol=4) for a in cases], f, protocol=4)
        with open(runner_path, "w") as f:
            f.write(RUNNER_SRC)
        env = dict(os.environ)
        env.update({"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                    "PYTHONDONTWRITEBYTECODE": "1"})
        proc = subprocess.Popen(
            [sys.executable, "-I", runner_path, code_path, cases_path, fname,
             str(per_call), str(min(5.0, total))],
            cwd=tmp, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            out, _ = proc.communicate(timeout=total)
        except subprocess.TimeoutExpired:
            return None, "timeout"
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
            try:
                proc.kill()
                proc.wait(timeout=5)
            except Exception:
                pass
        text = out.decode("utf-8", "replace")
        payload = None
        for line in text.splitlines():
            if line.startswith(MARK):
                payload = line[len(MARK):]
        if payload is None:
            return None, "no result (exit %s)" % proc.returncode
        obj = json.loads(payload)
        return [dec(r) for r in obj["results"]], obj.get("error")
    finally:
        if proc is not None:
            try:
                proc.kill()
            except Exception:
                pass
        shutil.rmtree(tmp, ignore_errors=True)


def _verify(task_id, code):
    if task_id not in TASKS:
        return "FAIL"
    if isinstance(code, bytes):
        code = code.decode("utf-8")
    if not isinstance(code, str):
        return "FAIL"
    fname, gen, oracle, checker, per_call, total = TASKS[task_id]
    cases = gen()
    results, err = _run_child(code, fname, cases, per_call, total)
    if err is not None or results is None or len(results) != len(cases):
        return "FAIL"
    for args, got in zip(cases, results):
        if checker is None:
            exp = oracle(*pickle.loads(pickle.dumps(args)))
            ok = typed_equal(got, exp)
        else:
            exp = oracle(*pickle.loads(pickle.dumps(args))) if oracle else None
            ok = bool(checker(got, exp, args))
        if not ok:
            return "FAIL"
    return "PASS"


def verify(task_id, code):
    try:
        return _verify(task_id, code)
    except BaseException:
        return "FAIL"
