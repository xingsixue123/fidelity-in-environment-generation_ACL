"""Hidden grader for the function-level tasks in batch_1.

    verify(task_id, code) -> "PASS" | "FAIL"

Design
------
* Every call to ``verify`` runs the submission in a fresh subprocess
  (``sys.executable``) together with a small harness.  The harness executes the
  submitted source once, then calls the target function on a fixed list of test
  inputs and writes the (type-tagged, JSON-encoded) return values to a file.
* The grader process never executes submitted code.  It compares the returned
  values with the expected values (computed by reference implementations
  that live in this file) and decides PASS / FAIL.
* Test inputs are deterministic (fixed seeds) and are described per task in
  DECISIONS.md.
* Anything abnormal (syntax error, exception at import time, missing function,
  exception on any input, wrong value, wrong type, timeout, crash of the
  subprocess, unreadable result file ...) is a FAIL.  ``verify`` never raises.
"""
import functools
import itertools
import json
import math
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction

# --------------------------------------------------------------------------
# Value codec (shared, as source text, by the grader and by the child harness)
# --------------------------------------------------------------------------
CODEC_SRC = r'''
import sys as _sys
try:
    _sys.set_int_max_str_digits(0)
except Exception:
    pass


class _Other(object):
    """A value the codec cannot represent (never equal to anything expected)."""
    def __init__(self, name):
        self.name = name


def enc(x):
    if x is None:
        return ["n"]
    tn = type(x).__name__
    mod = type(x).__module__
    if isinstance(x, bool) or (mod == "numpy" and tn in ("bool_", "bool")):
        return ["b", bool(x)]
    if isinstance(x, int) or (mod == "numpy" and "int" in tn):
        return ["i", str(int(x))]
    if isinstance(x, float) or (mod == "numpy" and "float" in tn):
        return ["f", repr(float(x))]
    if isinstance(x, str):
        return ["s", str(x)]
    if isinstance(x, list):
        return ["l", [enc(e) for e in x]]
    if isinstance(x, tuple):
        return ["t", [enc(e) for e in x]]
    if isinstance(x, dict):
        return ["d", [[enc(k), enc(v)] for k, v in x.items()]]
    return ["o", tn]


def dec(t):
    k = t[0]
    if k == "n":
        return None
    if k == "b":
        return bool(t[1])
    if k == "i":
        return int(t[1])
    if k == "f":
        return float(t[1])
    if k == "s":
        return t[1]
    if k == "l":
        return [dec(e) for e in t[1]]
    if k == "t":
        return tuple(dec(e) for e in t[1])
    if k == "d":
        return {dec(a): dec(b) for a, b in t[1]}
    return _Other(t[1])
'''
exec(CODEC_SRC, globals())

HARNESS_SRC = r'''
import json
import os
import sys
import types

_json_load, _json_dump, _os_replace, _os_exit, _open = json.load, json.dump, os.replace, os._exit, open

''' + CODEC_SRC + r'''

def _main():
    spec_path, sub_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    with _open(spec_path, "r", encoding="utf-8") as f:
        spec = _json_load(f)

    try:
        import resource
        for _name, _val in (("RLIMIT_CORE", 0), ("RLIMIT_FSIZE", 64 * 1024 * 1024),
                            ("RLIMIT_AS", 4 * 1024 ** 3), ("RLIMIT_CPU", int(spec["cpu"]))):
            try:
                resource.setrlimit(getattr(resource, _name), (_val, _val))
            except Exception:
                pass
    except Exception:
        pass

    def write(obj):
        tmp = out_path + ".tmp"
        with _open(tmp, "w", encoding="utf-8") as f:
            _json_dump(obj, f)
        _os_replace(tmp, out_path)

    mod = types.ModuleType("submission")
    mod.__file__ = sub_path
    sys.modules["submission"] = mod
    ns = mod.__dict__
    try:
        exec(compile(spec["preamble"], "<preamble>", "exec"), ns)
        with _open(sub_path, "rb") as f:
            src = f.read().decode("utf-8", "surrogatepass")
        exec(compile(src, "submission.py", "exec"), ns)
    except BaseException as e:
        write({"status": "load_error", "error": type(e).__name__})
        _os_exit(0)
    fn = ns.get(spec["func"])
    if not callable(fn):
        write({"status": "no_function"})
        _os_exit(0)
    results = []
    for call in spec["calls"]:
        try:
            args = [dec(a) for a in call]
            r = fn(*args)
            try:
                results.append(["ok", enc(r)])
            except BaseException:
                write({"status": "unencodable", "index": len(results)})
                _os_exit(0)
        except BaseException as e:
            # every test input is valid, so an exception is already a failure
            write({"status": "exception", "error": type(e).__name__, "index": len(results)})
            _os_exit(0)
    write({"status": "done", "results": results})
    _os_exit(0)


_main()
'''

# --------------------------------------------------------------------------
# Comparison of returned values
# --------------------------------------------------------------------------


def eq(e, a, tol=0.0):
    """Structural comparison of expected value ``e`` with returned value ``a``.

    * bool must be bool; int/float are interchangeable when numerically equal
      (a bool is never accepted where a number is expected);
    * list != tuple; str must be str; None must be None.
    """
    if e is None:
        return a is None
    if isinstance(e, bool):
        return isinstance(a, bool) and a == e
    if isinstance(e, (int, float)):
        if isinstance(a, bool) or not isinstance(a, (int, float)):
            return False
        if isinstance(a, float) and not math.isfinite(a):
            return False
        if tol and (isinstance(e, float) or isinstance(a, float)):
            return abs(a - e) <= tol * max(1.0, abs(e))
        return a == e
    if isinstance(e, str):
        return type(a) is str and a == e
    if isinstance(e, list):
        return (type(a) is list and len(a) == len(e)
                and all(eq(x, y, tol) for x, y in zip(e, a)))
    if isinstance(e, tuple):
        return (type(a) is tuple and len(a) == len(e)
                and all(eq(x, y, tol) for x, y in zip(e, a)))
    return False


# --------------------------------------------------------------------------
# Reference helpers
# --------------------------------------------------------------------------


def _is_prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    d = 3
    while d * d <= n:
        if n % d == 0:
            return False
        d += 2
    return True


# --------------------------------------------------------------------------
# Test-case generators.  Each returns a list of (args_tuple, expected_value).
# --------------------------------------------------------------------------


def _gen_P000():
    R = random.Random(1000)
    C = []

    def add(nums, t):
        n = len(nums)
        exp = any(abs(nums[i] - nums[j]) < t for i in range(n) for j in range(i + 1, n))
        C.append(((list(nums), t), exp))

    fixed = [
        ([1.0, 2.0, 3.0], 0.5), ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
        ([], 1.0), ([5.0], 1.0), ([1.0, 2.0], 1.0), ([1.0, 2.0], 1.5),
        ([1.0, 1.0], 0.1), ([3.0, 1.0], 2.5), ([3.0, 1.0], 2.0),
        ([10.0, 0.0, 5.0], 5.0), ([10.0, 0.0, 5.0], 5.5), ([0.0, 5.0, 10.0], 4.0),
        ([1.0, 2.0, 3.9, 4.0], 0.2), ([-1.0, -0.5], 0.75), ([-1.0, -0.5], 0.5),
        ([1.0, 2.0, 3.0, 4.0, 5.0, 6.0], 0.95), ([1.0, 2.0, 3.0, 4.0, 5.0, 6.0], 1.05),
        ([0.0, 100.0, 50.0, 25.0, 75.0], 24.0), ([0.0, 100.0, 50.0, 25.0, 75.0], 26.0),
        ([2.0, 2.0, 2.0], 0.5), ([-3.5, 7.25, 0.0, 12.5], 3.0), ([9.0, 3.0, 6.0, 0.0], 3.0),
        ([9.0, 3.0, 6.0, 0.0], 3.25),
    ]
    for nums, t in fixed:
        add(nums, t)
    # exactly representable (dyadic) values, thresholds on / around the minimal gap
    for _ in range(40):
        n = R.randint(2, 8)
        vals = [R.randint(-40, 40) / 4.0 for _ in range(n)]
        gaps = [abs(vals[i] - vals[j]) for i in range(n) for j in range(i + 1, n)]
        g = min(gaps)
        if g == 0:
            add(vals, R.choice([0.25, 0.5, 1.0]))
        else:
            add(vals, g)           # exactly on the boundary -> not "closer than"
            add(vals, g + 0.125)   # just above -> closer
            add(vals, g - 0.125 if g > 0.125 else g / 2)
    # general floats with a 1%..2x margin around the minimal gap
    for _ in range(60):
        n = R.randint(2, 10)
        vals = [R.uniform(-10, 10) for _ in range(n)]
        R.shuffle(vals)
        gaps = [abs(vals[i] - vals[j]) for i in range(n) for j in range(i + 1, n)]
        g = min(gaps)
        add(vals, g * R.choice([0.5, 0.9, 0.99, 1.01, 1.1, 2.0]))
    # well separated values with a small threshold (no self comparison)
    for n in (2, 3, 6, 12):
        add([float(10 * i) for i in range(n)][::-1], 5.0)
    return C


def _gen_P002():
    R = random.Random(2000)
    C = []
    xs = [3.5, 0.25, 1.0, 0.1, 5.75, 123.456, 100.0, 1e-5, 0.999, 99999.99, 2.0, 0.5,
          7.0625, 1234.5678, 10.001, 0.123456789, 42.42, 1e5 + 0.125, 3.999, 0.75]
    for _ in range(40):
        xs.append(R.random() * 10 ** R.randint(0, 5))
    for x in xs:
        C.append(((x,), x % 1.0))
    return C


def _depth(g):
    d = m = 0
    for ch in g:
        if ch == '(':
            d += 1
            m = max(m, d)
        else:
            d -= 1
    return m


def _rand_balanced(R, pairs):
    s = []
    opened = closed = depth = 0
    while closed < pairs:
        can_open = opened < pairs
        can_close = depth > 0
        if can_open and (not can_close or R.random() < 0.5):
            s.append('(')
            opened += 1
            depth += 1
        else:
            s.append(')')
            closed += 1
            depth -= 1
    return ''.join(s)


def _gen_P006():
    R = random.Random(6000)
    C = []
    fixed = ['(()()) ((())) () ((())()())', '()', '(())', '(()) ()', '()()()()', '((((((((()))))))))',
             '() () ()', '(()()()) ()', '((())) (()) ()', '()(()) ((()))()', '(((((((((()))))))))) ()',
             '(()(())) ()()() (((())))']
    for s in fixed:
        C.append(((s,), [_depth(g) for g in s.split(' ')]))
    for _ in range(80):
        groups = [_rand_balanced(R, R.randint(1, 9)) for _ in range(R.randint(1, 6))]
        s = ' '.join(groups)
        C.append(((s,), [_depth(g) for g in groups]))
    for _ in range(10):
        s = _rand_balanced(R, R.randint(15, 40))
        C.append(((s,), [_depth(s)]))
    return C


def _gen_P009():
    R = random.Random(9000)
    C = []

    def add(nums):
        out, m = [], None
        for v in nums:
            m = v if m is None or v > m else m
            out.append(m)
        C.append(((list(nums),), out))

    for nums in ([1, 2, 3, 2, 3, 4, 2], [], [5], [3, 2, 1], [1, 1, 1], [-3, -5, -1, -2, -9], [0],
                 [4, 4, 5, 5, 3], [10, 9, 8, 11, 7], [-1, 0, -1], [1, 2, 3, 4, 5], [5, 4, 3, 4, 5, 6],
                 [10 ** 20, 5, 10 ** 21, -10 ** 30]):
        add(nums)
    for _ in range(60):
        n = R.randint(0, 25)
        lo = R.choice([-50, -5, 0])
        add([R.randint(lo, 50) for _ in range(n)])
    return C


def _gen_P022():
    R = random.Random(22000)
    C = []
    pool = [-5, 0, 1, 2, 7, 10, 42, 10 ** 20, -10 ** 15, 'a', '', '5', 'abc', ' ', '3.14', 3.14, -2.5, 0.5,
            1e-3, 2.718, 1.5e300, None, [], {}, [1], [1, 2, [3]], (1, 2), (), {'a': 1}, [[]], ['x', 5],
            -1, 100, 12345]
    fixed = [['a', 3.14, 5], [1, 2, 3, 'abc', {}, []], [], [1], ['1'], [None], [3.14], [[1, 2]], [{}],
             [-1, 'x', -2.5, 0]]
    for v in fixed:
        C.append(((list(v),), [x for x in v if type(x) is int]))
    for _ in range(60):
        v = [R.choice(pool) for _ in range(R.randint(0, 10))]
        C.append(((v,), [x for x in v if type(x) is int]))
    return C


def _gen_P023():
    R = random.Random(23000)
    strings = ['', 'abc', ' ', 'hello world', 'a' * 1000, 'héllo', '日本語', '\n\t', '\U0001F600',
               'é', '\x00', 'a b  c', '12345', 'x' * 7, 'tab\there', 'line\nbreak', '  lead', 'trail  ',
               'üñî', 'Zebra' * 100, '\\', '"quoted"', "it's"]
    for _ in range(20):
        strings.append(''.join(R.choice('abcXYZ 019_-é中') for _ in range(R.randint(0, 40))))
    return [((s,), len(s)) for s in strings]


_P039_SEQ = [2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437, 2971215073]


def _gen_P039():
    return [((i + 1,), v) for i, v in enumerate(_P039_SEQ)]


def _gen_P052():
    R = random.Random(52000)
    C = []

    def add(l, t):
        C.append(((list(l), t), all(x < t for x in l)))

    for l, t in [([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5), ([], 5), ([], 0), ([5], 5), ([5], 6), ([5], 4),
                 ([1, 2, 3], 3), ([1, 2, 3], 4), ([-5, -3, -1], 0), ([-5, -3, -1], -1), ([-5, -3, -1], -2),
                 ([3, 3, 3], 3), ([3, 3, 3], 4), ([100, 1, 1], 100), ([1, 1, 100], 100), ([1, 1, 99], 100),
                 ([0], 0), ([0], 1), ([1.5, 2.5], 2.5), ([1.5, 2.5], 3), ([1, 2, 4, 10], 10), ([1, 2, 4, 10], 11)]:
        add(l, t)
    for _ in range(80):
        l = [R.randint(-20, 20) for _ in range(R.randint(0, 8))]
        if l and R.random() < 0.6:
            t = max(l) + R.choice([-1, 0, 0, 1, 1, 2])
        else:
            t = R.randint(-20, 25)
        add(l, t)
    return C


def _fibfib(n):
    a, b, c = 0, 0, 1
    if n == 0:
        return a
    if n == 1:
        return b
    for _ in range(n - 2):
        a, b, c = b, c, a + b + c
    return c


def _gen_P063():
    ns = list(range(0, 31)) + [35, 40, 50, 60, 75, 100, 150, 200, 300]
    return [((n,), _fibfib(n)) for n in ns]


def _simple_power(x, n):
    if x == 1:
        return True
    if n == 1:
        return False
    p = 1
    while p < x:
        p *= n
    return p == x


def _gen_P076():
    R = random.Random(76000)
    C = []
    seen = set()

    def add(x, n):
        if (x, n) in seen:
            return
        seen.add((x, n))
        C.append(((x, n), _simple_power(x, n)))

    for x, n in [(1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3), (16, 2), (143214, 16), (4, 2), (9, 3),
                 (16, 4), (24, 2), (128, 4), (12, 6), (1, 1), (1, 12), (1, 2)]:
        add(x, n)
    for x in range(1, 131):
        for n in range(1, 13):
            add(x, n)
    for n in range(2, 11):
        for k in range(0, 26):
            v = n ** k
            add(v, n)
            add(v + 1, n)
            if v > 1:
                add(v - 1, n)
            add(v * n, n)
            add(v * 2 if n != 2 else v * 3, n)
    for x, n in [(2 ** 62, 2), (2 ** 62, 4), (2 ** 61, 4), (2 ** 30, 4), (2 ** 31, 4), (3 ** 39, 3), (3 ** 39 + 1, 3),
                 (3 ** 39 - 1, 3), (10 ** 18, 10), (10 ** 18 + 1, 10), (10 ** 18, 100), (10 ** 17, 100),
                 (5 ** 25, 5), (7 ** 20, 7), (7 ** 20, 49), (7 ** 19, 49), (243, 3), (6 ** 10, 36), (6 ** 10, 6),
                 (6 ** 10, 216), (10 ** 9, 10 ** 9), (10 ** 9 + 1, 10 ** 9), (1, 10 ** 9), (10 ** 18, 10 ** 9),
                 (10 ** 18, 10 ** 6), (2 ** 100, 2), (2 ** 100, 8), (2 ** 100, 16), (2 ** 100, 32), (2 ** 100 + 1, 2),
                 (3 ** 200, 3), (3 ** 200, 9), (3 ** 200 - 1, 3), (125, 5), (125, 25), (1000, 10), (999, 10)]:
        add(x, n)
    for _ in range(60):
        n = R.randint(2, 30)
        k = R.randint(0, 12)
        x = n ** k + R.choice([0, 0, 0, 1, -1, 2]) if n ** k > 2 else n ** k
        add(x, n)
    return C


def _gen_P099():
    R = random.Random(99000)
    C = []

    def ref(s):
        return int(Decimal(s).quantize(Decimal(1), rounding=ROUND_HALF_UP))

    vals = ["10", "15.3", "14.5", "-14.5", "-15.3", "0", "0.0", "-0.4", "0.5", "-0.5", "1.5", "-1.5",
            "2.5", "-2.5", "0.4999", "-0.4999", "0.5001", "-0.5001", "99.99", "-99.99", "1000000.5",
            "-1000000.5", "3.50000", "2.49999", "10.0", "-5.0", "-10", "7", "-7", "1.4", "1.6", "-1.4",
            "-1.6", "100.5", "-100.5", "13.5", "12.5", "-13.5", "-12.5", "0.1", "-0.1", "0.9", "-0.9",
            "999999.5", "123456.4999", "-123456.5000", "5.55", "-5.55", "21.49", "21.51", "3.0000"]
    for _ in range(80):
        sign = R.choice(['', '-'])
        ip = str(R.choice([0, R.randint(0, 20), R.randint(0, 999999)]))
        nfrac = R.choice([0, 1, 1, 2, 3, 4])
        if nfrac:
            if R.random() < 0.3:
                frac = '5' + '0' * (nfrac - 1)
            else:
                frac = ''.join(R.choice('0123456789') for _ in range(nfrac))
            s = sign + ip + '.' + frac
        else:
            s = sign + ip
        vals.append(s)
    seen = set()
    for s in vals:
        if s in seen:
            continue
        seen.add(s)
        C.append(((s,), ref(s)))
    return C


def _choose_ref(x, y):
    if x > y:
        return -1
    if y % 2 == 0:
        return y
    return y - 1 if y - 1 >= x else -1


def _gen_P102():
    C = []
    for x in range(1, 31):
        for y in range(1, 31):
            C.append(((x, y), _choose_ref(x, y)))
    for x, y in [(12, 15), (13, 12), (10 ** 12 + 1, 10 ** 12 + 3), (10 ** 12, 10 ** 12 + 1), (10 ** 12 + 1, 10 ** 12 + 1),
                 (99, 100), (100, 100), (101, 101), (1, 10 ** 9), (1, 10 ** 9 + 1), (10 ** 9 + 1, 10), (33, 12),
                 (7, 7), (8, 8), (999, 1000), (2 ** 40 + 1, 2 ** 41 - 1), (50, 51)]:
        C.append(((x, y), _choose_ref(x, y)))
    return C


def _gen_P112():
    R = random.Random(112000)
    C = []

    def add(s, c):
        r = ''.join(ch for ch in s if ch not in c)
        C.append(((s, c), (r, r == r[::-1])))

    for s, c in [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"), ("", ""), ("", "abc"), ("abc", ""),
                 ("a", "a"), ("a", "b"), ("aa", "a"), ("abba", "x"), ("abba", "b"), ("abca", "c"), ("Aba", "a"),
                 ("aBa", "B"), ("race car", " "), ("race car", ""), ("a b a", ""), ("a b a", "b"),
                 ("level", "l"), ("level", "e"), ("zzzz", "zz"), ("xyz", "xyz"), ("abcba", "abcba"),
                 ("ab", "ba"), ("noon", "n"), ("noon", "o"), ("1221", "2"), ("Madam", "M"), ("hello", "l"),
                 ("hello", "xyz"), ("abcdcba", "d"), ("abcdcba", "a"), ("abcdcbaX", "X")]:
        add(s, c)
    for _ in range(100):
        alpha = R.choice(['abc', 'abcde', 'abAB', 'ab ', 'xyz'])
        s = ''.join(R.choice(alpha) for _ in range(R.randint(0, 12)))
        if R.random() < 0.4:
            half = ''.join(R.choice(alpha) for _ in range(R.randint(0, 6)))
            s = half + R.choice(['', R.choice(alpha)]) + half[::-1]
        c = ''.join(R.choice(alpha + 'q') for _ in range(R.randint(0, 3)))
        add(s, c)
    return C


def _collatz_odds(n):
    odds = []
    while True:
        if n % 2 == 1:
            odds.append(n)
        if n == 1:
            break
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    return sorted(odds)


def _collatz_steps(n):
    k = 0
    while n != 1:
        n = n // 2 if n % 2 == 0 else 3 * n + 1
        k += 1
    return k


def _gen_P123():
    R = random.Random(123000)
    ns = list(range(1, 61)) + [97, 871, 6171, 10971, 27, 127, 255, 1000, 4096, 12345, 65536, 99999]
    for _ in range(25):
        n = R.randint(61, 200000)
        if _collatz_steps(n) <= 300:
            ns.append(n)
    out = []
    seen = set()
    for n in ns:
        if n in seen:
            continue
        seen.add(n)
        out.append(((n,), _collatz_odds(n)))
    return out


def _date_ref(s):
    if len(s) != 10 or s[2] != '-' or s[5] != '-':
        return False
    mm, dd, yy = s[:2], s[3:5], s[6:]
    if not all(c in '0123456789' for c in mm + dd + yy):
        return False
    m, d = int(mm), int(dd)
    if m < 1 or m > 12:
        return False
    if m in (1, 3, 5, 7, 8, 10, 12):
        mx = 31
    elif m in (4, 6, 9, 11):
        mx = 30
    else:
        mx = 29
    return 1 <= d <= mx


def _gen_P124():
    R = random.Random(124000)
    C = []
    seen = set()

    def add(s):
        if s in seen:
            return
        seen.add(s)
        C.append(((s,), _date_ref(s)))

    for s in ['03-11-2000', '15-01-2012', '04-0-2040', '06-04-2020', '06/04/2020', '12-31-1999', '02-29-2000',
              '02-29-2001', '02-30-2000', '04-31-2020', '01-31-2020', '09-31-2020', '11-30-2020', '11-31-2020',
              '02-28-2001', '12-01-2020', '01-01-1900', '00-10-2000', '13-10-2000', '10-00-2000', '10-32-2000',
              '07-31-2010', '08-31-2010', '06-30-2010', '06-31-2010', '05-31-2010', '10-31-2010']:
        add(s)
    months = ['00', '01', '02', '03', '04', '05', '06', '07', '08', '09', '10', '11', '12', '13', '14', '19', '20', '99']
    days = ['00', '01', '09', '10', '15', '28', '29', '30', '31', '32', '40', '99']
    years = ['2000', '2001', '1999', '1900', '2020', '1234', '9999']
    for m in months:
        for d in days:
            add('%s-%s-%s' % (m, d, R.choice(years)))
    for s in ['', ' ', 'abc', '06.04.2020', '06-04/2020', '06/04-2020', '2020-06-04', '2020-04-06', '06-04',
              '06-04-2020-01', '06--2020', '-04-2020', '06-04-', '--', '---', 'mm-dd-yyyy', '06 04 2020',
              '06-04 2020', '0604-2020', '06-0420-20', '06-04-20a0', 'a6-04-2020', '06-b4-2020', '0x-04-2020',
              '06-04-2020x', 'ab-cd-efgh', '03-11-2000-', '-03-11-2000', '03-11-2000--', '03_11_2000', '03:11:2000',
              '03112000', '06042020', 'June-04-2020', '06-Apr-2020', '03-1l-2000', '0-3-11-2000', '03--11-2000',
              '1-1', '12-12', '12-12-12-12', '31-12-2000', '31-31-2000', '12-12-2000 12-12-2000']:
        add(s)
    return C


def _is_sorted_ref(lst):
    for v in lst:
        if lst.count(v) > 2:
            return False
    return all(lst[i - 1] <= lst[i] for i in range(1, len(lst)))


def _gen_P126():
    R = random.Random(126000)
    C = []
    seen = set()

    def add(l):
        k = tuple(l)
        if k in seen:
            return
        seen.add(k)
        C.append(((list(l),), _is_sorted_ref(list(l))))

    for l in ([5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6, 7], [1, 3, 2, 4, 5, 6, 7],
              [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4], [], [0], [0, 0], [0, 0, 0], [1, 1], [2, 1], [1, 1, 1, 2],
              [1, 2, 3, 3, 3], [5, 5], [5, 5, 5], [3, 2, 1], [1, 2, 3, 4, 3], [10, 20, 20, 30, 30, 40],
              [10, 20, 20, 20, 30], [7, 7, 8, 8, 9, 9], [1, 1, 2, 2, 2], [4, 3, 3], [100, 200, 300, 400],
              [1, 2, 1], [2, 2, 1], [0, 1, 0], [1, 2, 3, 2, 1]):
        add(l)
    for n in range(0, 6):
        for l in itertools.product(range(3), repeat=n):
            add(list(l))
    for _ in range(120):
        k = R.randint(1, 7)
        vals = sorted(R.sample(range(0, 30), k))
        l = []
        for v in vals:
            l.extend([v] * R.choice([1, 1, 1, 2, 2, 3]))
        r = R.random()
        if r < 0.3 and len(l) > 1:
            i = R.randrange(len(l) - 1)
            l[i], l[i + 1] = l[i + 1], l[i]
        elif r < 0.4 and len(l) > 2:
            R.shuffle(l)
        add(l)
    return C


def _inter_ref(a, b):
    s = max(a[0], b[0])
    e = min(a[1], b[1])
    return "YES" if s <= e and _is_prime(e - s) else "NO"


def _gen_P127():
    R = random.Random(127000)
    C = []

    def add(a, b):
        C.append(((a, b), _inter_ref(a, b)))

    for a, b in [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)), ((1, 3), (2, 4)), ((1, 2), (5, 9)),
                 ((1, 2), (4, 9)), ((1, 2), (6, 9)), ((5, 9), (1, 2)), ((0, 0), (0, 0)), ((3, 3), (3, 3)),
                 ((0, 5), (0, 5)), ((0, 4), (0, 4)), ((0, 7), (0, 10)), ((0, 10), (3, 5)), ((3, 5), (0, 10)),
                 ((-10, -4), (-7, -1)), ((0, 1000003), (0, 1000003)), ((0, 10 ** 6), (0, 10 ** 6)),
                 ((-1000, 1000), (0, 97)), ((-1000, 1000), (0, 91)), ((-5, 5), (-5, 5)), ((-5, 5), (6, 8)),
                 ((1, 1), (1, 1)), ((1, 10), (10, 20)), ((1, 10), (11, 20)), ((1, 10), (8, 20)), ((1, 10), (7, 20)),
                 ((2, 6), (3, 5)), ((-20, 20), (-3, 0)), ((-20, 20), (-2, 0)), ((-20, 20), (-1, 0)),
                 ((0, 100), (0, 3)), ((0, 100), (97, 200)), ((0, 100), (96, 200))]:
        add(a, b)
    for _ in range(200):
        s1 = R.randint(-15, 15)
        e1 = s1 + R.randint(0, 20)
        s2 = R.randint(-15, 15)
        e2 = s2 + R.randint(0, 20)
        add((s1, e1), (s2, e2))
    # prime / composite lengths of the intersection, with extra slack on both sides
    for ln in range(0, 30):
        add((-3, ln + 4), (0, ln))
        add((0, ln), (-3, ln + 4))
        add((10, 10 + ln), (10, 10 + ln))
    # disjoint intervals whose gap has a prime / composite size
    for gap in range(1, 12):
        add((0, 2), (2 + gap, 5 + gap))
        add((2 + gap, 5 + gap), (0, 2))
    return C


def _prod_signs_ref(arr):
    if not arr:
        return None
    sg = 1
    for v in arr:
        if v == 0:
            sg = 0
            break
        if v < 0:
            sg = -sg
    return sg * sum(abs(v) for v in arr)


def _gen_P128():
    R = random.Random(128000)
    C = []

    def add(arr):
        C.append(((list(arr),), _prod_signs_ref(arr)))

    for arr in ([1, 2, 2, -4], [0, 1], [], [0], [1], [-1], [-5], [5], [-1, -1], [-1, 1], [-1, -1, -1], [2, 3, 4],
                [-2, 3, 4], [-2, -3, 4], [-2, -3, -4], [5, 0, -3], [0, 0], [-7, 0, 7], [1, -1, 1, -1], [1, -1, 1, -1, -1],
                [100, -200, 300], [-10 ** 12, 5], [3, 3, 3, 3, 3, 3, 3, 3], [1, 2, 3, 4, 5, -6], [0, -1, -2, -3]):
        add(arr)
    for _ in range(80):
        n = R.randint(1, 9)
        lo = R.choice([-10, -3, 0])
        arr = [R.randint(lo, 10) for _ in range(n)]
        add(arr)
    for _ in range(30):
        n = R.randint(1, 9)
        add([R.choice([-1, 1]) * R.randint(1, 20) for _ in range(n)])
    add([R.choice([-1, 1]) * R.randint(1, 9) for _ in range(60)])
    return C


def _can_arrange_ref(arr):
    ind = -1
    for i in range(1, len(arr)):
        if arr[i] < arr[i - 1]:
            ind = i
    return ind


def _gen_P135():
    R = random.Random(135000)
    C = []

    def add(arr):
        C.append(((list(arr),), _can_arrange_ref(arr)))

    for arr in ([1, 2, 4, 3, 5], [1, 2, 3], [], [7], [2, 1], [1, 2], [3, 2, 1], [1, 3, 2], [2, 1, 3], [2, 3, 1],
                [5, 4, 3, 2, 1], [1, 2, 3, 4, 5, 6, 7, 8, 9, 10], [10, 9, 1, 2, 3], [1, 5, 2, 3, 4],
                [-3, -2, -5, -4], [-1, -2], [0, -1], [10, 20, 15, 30, 25, 40]):
        add(arr)
    for n in range(0, 7):
        for p in itertools.permutations(range(1, n + 1)):
            add(p)
    for _ in range(40):
        n = R.randint(0, 12)
        arr = R.sample(range(-30, 60), n)
        add(arr)
        add(sorted(arr))
        if n > 1:
            b = sorted(arr)
            i = R.randrange(n - 1)
            b[i], b[i + 1] = b[i + 1], b[i]
            add(b)
    return C


def _gen_P032():
    """Test inputs for find_zero; the expected value is None (custom check)."""
    R = random.Random(32000)
    C = []
    fixed = [[1, 2], [-6, 11, -6, 1], [0, 1], [1, 1], [-1, 1], [0, 0, 0, 1], [-1, 0, 0, 1],
             [-1, 0, 0, 0, 0, 1], [5, -7], [-1000, 1], [999, 1], [1000, 1000], [-1e6, 1000], [3, 0, 0, 2],
             [0, -2], [1, 2, 3, 4, 5, 6], [-10, 10, -10, 10, -10, 10, -10, 10], [10, 10, 10, 10, 10, 10, 10, 10],
             [10, -10, 10, -10, 10, -10, 10, -10], [-10, 0, 0, 0, 0, 0, 0, 1], [0.5, -1.5, 2.25, 0.125],
             [-0.001, 0.01], [0.25, 0.5], [2, -1, 0, 0, 0, 0, 0, 3], [-8, 0, 0, 1], [8, 0, 0, 1], [-1, 0, 1, 0, 0, 0],
             [-1, 0, 0, 0, 0, 1][::1], [7, -3, 0, 1], [-5, 1, 1, 1], [100, -10, 1, 1], [1, 10, 100, 10, 1, 1],
             [-100, 1, 1, 1], [-6, 11, -6, 1, 0, 0, 0, 0][:6] + [0, 1]]
    for xs in fixed:
        if len(xs) % 2 == 0 and xs[-1] != 0:
            C.append(((list(xs),), None))
    # canonical style: all coefficients non-zero, in [-10, 10]
    for _ in range(80):
        n = 2 * R.randint(1, 4)
        xs = []
        for _ in range(n):
            c = R.randint(-10, 10)
            xs.append(c if c != 0 else 1)
        C.append(((xs,), None))
    # zeros allowed (but non-zero leading coefficient)
    for _ in range(50):
        n = 2 * R.randint(1, 4)
        xs = [R.choice([0, 0, R.randint(-10, 10)]) for _ in range(n - 1)]
        last = 0
        while last == 0:
            last = R.randint(-10, 10)
        xs.append(last)
        C.append(((xs,), None))
    # non-integer coefficients of moderate size
    for _ in range(25):
        n = 2 * R.randint(1, 3)
        xs = [round(R.uniform(-5, 5), 2) for _ in range(n - 1)]
        last = 0.0
        while abs(last) < 0.5:
            last = round(R.uniform(-5, 5), 2)
        xs.append(last)
        C.append(((xs,), None))
    return C


def _check_P032(args, expected, a):
    xs = args[0]
    if isinstance(a, bool) or not isinstance(a, (int, float)):
        return False
    if isinstance(a, float) and not math.isfinite(a):
        return False
    x = Fraction(a)
    p = Fraction(0)
    for c in reversed(xs):
        p = p * x + Fraction(c)
    return abs(p) < Fraction(1, 10000)


# --------------------------------------------------------------------------
# Task table
# --------------------------------------------------------------------------

_TYPING = "from typing import List\n"

TASKS = {
    "P000": dict(func="has_close_elements", gen=_gen_P000, preamble=_TYPING),
    "P002": dict(func="truncate_number", gen=_gen_P002, preamble="", tol=1e-9),
    "P006": dict(func="parse_nested_parens", gen=_gen_P006, preamble=_TYPING),
    "P009": dict(func="rolling_max", gen=_gen_P009, preamble="from typing import List, Tuple\n"),
    "P022": dict(func="filter_integers", gen=_gen_P022, preamble="from typing import List, Any\n"),
    "P023": dict(func="strlen", gen=_gen_P023, preamble=""),
    "P032": dict(func="find_zero", gen=_gen_P032, check=_check_P032,
                 preamble=("import math\n\n\n"
                           "def poly(xs: list, x: float):\n"
                           "    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])\n")),
    "P039": dict(func="prime_fib", gen=_gen_P039, preamble=""),
    "P052": dict(func="below_threshold", gen=_gen_P052, preamble=""),
    "P063": dict(func="fibfib", gen=_gen_P063, preamble=""),
    "P076": dict(func="is_simple_power", gen=_gen_P076, preamble=""),
    "P099": dict(func="closest_integer", gen=_gen_P099, preamble=""),
    "P102": dict(func="choose_num", gen=_gen_P102, preamble=""),
    "P112": dict(func="reverse_delete", gen=_gen_P112, preamble=""),
    "P123": dict(func="get_odd_collatz", gen=_gen_P123, preamble=""),
    "P124": dict(func="valid_date", gen=_gen_P124, preamble=""),
    "P126": dict(func="is_sorted", gen=_gen_P126, preamble=""),
    "P127": dict(func="intersection", gen=_gen_P127, preamble=""),
    "P128": dict(func="prod_signs", gen=_gen_P128, preamble=""),
    "P135": dict(func="can_arrange", gen=_gen_P135, preamble=""),
}

TIMEOUT_DEFAULT = 8.0
TIMEOUT = {"P039": 12.0}


@functools.lru_cache(maxsize=None)
def _cases(task_id):
    return TASKS[task_id]["gen"]()


# --------------------------------------------------------------------------
# Subprocess execution
# --------------------------------------------------------------------------


def _run_child(task_id, code, timeout):
    task = TASKS[task_id]
    cases = _cases(task_id)
    try:
        tmp = tempfile.mkdtemp(prefix="vfy_")
    except Exception:
        tmp = tempfile.mkdtemp(prefix="vfy_", dir=os.path.dirname(os.path.abspath(__file__)))
    proc = None
    try:
        spec_path = os.path.join(tmp, "_vfy_spec.json")
        sub_path = os.path.join(tmp, "_vfy_sub.py")
        har_path = os.path.join(tmp, "_vfy_harness.py")
        out_path = os.path.join(tmp, "_vfy_out.json")
        spec = {"func": task["func"], "preamble": task["preamble"], "cpu": int(timeout) + 5,
                "calls": [[enc(a) for a in args] for args, _ in cases]}
        with open(spec_path, "w", encoding="utf-8") as f:
            json.dump(spec, f)
        with open(sub_path, "wb") as f:
            f.write(code.encode("utf-8", "surrogatepass"))
        with open(har_path, "w", encoding="utf-8") as f:
            f.write(HARNESS_SRC)

        py = sys.executable or "python3"
        cmd = [py]
        if sys.version_info >= (3, 11):
            cmd.append("-P")           # do not put the script directory on sys.path
        cmd += ["-B", har_path, spec_path, sub_path, out_path]
        env = dict(os.environ)
        for k in ("PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONBREAKPOINT", "PYTHONOPTIMIZE", "PYTHONWARNINGS"):
            env.pop(k, None)
        env.update({"PYTHONHASHSEED": "0", "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                    "MKL_NUM_THREADS": "1", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"})
        proc = subprocess.Popen(cmd, cwd=tmp, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                start_new_session=True)
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return None
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)   # also kills stray grandchildren
            except Exception:
                pass
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
        if not os.path.exists(out_path):
            return None
        with open(out_path, "r", encoding="utf-8") as f:
            return json.load(f)
    finally:
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
        shutil.rmtree(tmp, ignore_errors=True)


def _verify(task_id, code):
    if not isinstance(task_id, str) or not isinstance(code, str):
        return "FAIL"
    task_id = task_id.strip()
    task = TASKS.get(task_id)
    if task is None:
        return "FAIL"
    cases = _cases(task_id)
    out = _run_child(task_id, code, TIMEOUT.get(task_id, TIMEOUT_DEFAULT))
    if not isinstance(out, dict) or out.get("status") != "done":
        return "FAIL"
    results = out.get("results")
    if not isinstance(results, list) or len(results) != len(cases):
        return "FAIL"
    check = task.get("check")
    tol = task.get("tol", 0.0)
    for (args, expected), res in zip(cases, results):
        if not isinstance(res, list) or len(res) != 2 or res[0] != "ok":
            return "FAIL"
        actual = dec(res[1])
        if check is not None:
            ok = check(args, expected, actual)
        else:
            ok = eq(expected, actual, tol)
        if not ok:
            return "FAIL"
    return "PASS"


def verify(task_id, code):
    """Return "PASS" if ``code`` defines a correct implementation of task ``task_id``, else "FAIL"."""
    try:
        return _verify(task_id, code)
    except Exception:
        return "FAIL"
