"""Hidden grader for the function-level coding tasks in this batch.

Public entry point:

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design (see DECISIONS.md for the per-task decisions):

* For every task a deterministic (fixed-seed) list of test inputs is generated in
  this process, and the expected outputs are computed by trusted reference
  implementations that live in this file.
* The submitted program is never executed in this process.  It is written to a
  temporary directory and executed by a small runner (``_RUNNER``) in a separate
  ``sys.executable`` subprocess with a wall-clock timeout, resource limits, its
  own session (so the whole process group can be killed), stdin/stdout/stderr
  detached.
* The runner calls the requested function on every test input (a fresh copy of
  the input for every call) and writes the results back as *type-tagged* JSON
  (list vs tuple, int vs float vs bool, str, None, "other").  No pickle is used,
  so nothing the submission produces can execute code in the grader.
* The grader decodes the results and compares them with the expected values
  using a task-specific comparator.  PASS only if every test matches.
"""

import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

# --------------------------------------------------------------------------------------
# Child-process runner
# --------------------------------------------------------------------------------------

_RUNNER = r'''
import sys, os, json
def _main():
    inp_path, code_path, out_path, fname, mem_mb, cpu_s = sys.argv[1:7]
    _open = open
    _dumps = json.dumps
    _loads = json.loads
    _isinstance = isinstance
    _type = type
    _len = len
    _repr = repr
    _hex = hex
    _float = float

    def _write(obj):
        try:
            with _open(out_path, "w") as f:
                f.write(_dumps(obj))
        except BaseException:
            pass

    try:
        import resource
        m = int(mem_mb) * 1024 * 1024
        try:
            resource.setrlimit(resource.RLIMIT_AS, (m, m))
        except Exception:
            pass
        try:
            c = int(cpu_s)
            resource.setrlimit(resource.RLIMIT_CPU, (c, c + 1))
        except Exception:
            pass
        try:
            fs = 256 * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_FSIZE, (fs, fs))
        except Exception:
            pass
    except Exception:
        pass
    try:
        sys.set_int_max_str_digits(0)
    except Exception:
        pass
    try:
        sys.setrecursionlimit(6000)
    except Exception:
        pass

    with _open(inp_path) as f:
        tests = _loads(f.read())
    with _open(code_path, encoding="utf-8", errors="surrogateescape") as f:
        code = f.read()

    devnull = _open(os.devnull, "w")
    sys.stdout = devnull
    sys.stderr = devnull
    try:
        sys.stdin = _open(os.devnull, "r")
    except Exception:
        pass

    ns = {"__name__": "__submission__", "__builtins__": __builtins__, "__file__": code_path}
    try:
        compiled = compile(code, "<submission>", "exec")
    except BaseException as e:
        _write({"status": "syntax_error", "error": _type(e).__name__})
        return
    try:
        exec(compiled, ns)
    except BaseException as e:
        _write({"status": "load_error", "error": _type(e).__name__})
        return
    fn = ns.get(fname)
    if fn is None or not callable(fn):
        _write({"status": "missing_function"})
        return

    LIMIT = [3000000]

    def enc(o, depth):
        LIMIT[0] -= 1
        if LIMIT[0] < 0 or depth > 200:
            return ["o", "too_big"]
        t = _type(o)
        if t is bool:
            return ["b", o]
        if t is int:
            return ["i", _hex(o)]
        if t is float:
            return ["f", _repr(o)]
        if t is str:
            return ["s", o]
        if o is None:
            return ["n"]
        if t is list:
            return ["l", [enc(x, depth + 1) for x in o]]
        if t is tuple:
            return ["t", [enc(x, depth + 1) for x in o]]
        np = sys.modules.get("numpy")
        if np is not None:
            try:
                if _isinstance(o, np.bool_):
                    return ["b", bool(o)]
                if _isinstance(o, np.integer):
                    return ["i", _hex(int(o))]
                if _isinstance(o, np.floating):
                    return ["f", _repr(_float(o))]
            except BaseException:
                pass
        # subclasses of the basic types
        if _isinstance(o, bool):
            return ["b", bool(o)]
        if _isinstance(o, int):
            return ["i", _hex(int.__index__(o))]
        if _isinstance(o, float):
            return ["f", _repr(float.__float__(o))]
        if _isinstance(o, str):
            return ["s", str.__str__(o)]
        if _isinstance(o, list):
            return ["l", [enc(x, depth + 1) for x in list.__iter__(o)]]
        if _isinstance(o, tuple):
            return ["t", [enc(x, depth + 1) for x in tuple.__iter__(o)]]
        try:
            name = _type(o).__module__ + "." + _type(o).__qualname__
        except BaseException:
            name = "?"
        return ["o", name]

    results = []
    for raw in tests:
        try:
            args = _loads(raw)
            r = fn(*args)
            try:
                results.append(["ok", enc(r, 0)])
            except BaseException as e:
                results.append(["err", "encode:" + _type(e).__name__])
        except BaseException as e:
            try:
                results.append(["err", _type(e).__name__])
            except BaseException:
                results.append(["err", "?"])
    _write({"status": "ok", "results": results})

_main()
'''


class _Other(object):
    """Decoded value of a type the grader does not accept (never equal to anything)."""

    def __init__(self, name):
        self.name = name

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True

    __hash__ = None

    def __repr__(self):
        return "<other %s>" % self.name


def _decode(x, depth=0):
    if depth > 300 or not isinstance(x, list) or not x:
        return _Other("bad")
    tag = x[0]
    if tag == "b" and len(x) == 2 and isinstance(x[1], bool):
        return x[1]
    if tag == "i" and len(x) == 2 and isinstance(x[1], str):
        return int(x[1], 16)
    if tag == "f" and len(x) == 2 and isinstance(x[1], str):
        return float(x[1])
    if tag == "s" and len(x) == 2 and isinstance(x[1], str):
        return x[1]
    if tag == "n":
        return None
    if tag == "l" and len(x) == 2 and isinstance(x[1], list):
        return [_decode(y, depth + 1) for y in x[1]]
    if tag == "t" and len(x) == 2 and isinstance(x[1], list):
        return tuple(_decode(y, depth + 1) for y in x[1])
    return _Other(str(x[1]) if len(x) > 1 else "?")


# --------------------------------------------------------------------------------------
# Comparators (operate on decoded results)
# --------------------------------------------------------------------------------------

def _is_num(v):
    return type(v) in (int, float)


def _cmp_str(r, e):
    return type(r) is str and r == e


def _cmp_bool(r, e):
    return type(r) is bool and r == e


def _cmp_int(r, e):
    # integer-valued answers: an int, or a float holding exactly the same value
    if type(r) is int:
        return r == e
    if type(r) is float:
        return math.isfinite(r) and r == e
    return False


def _cmp_num(r, e):
    return _is_num(r) and math.isfinite(r) and math.isclose(r, e, rel_tol=1e-9, abs_tol=1e-9)


def _cmp_float_list(r, e):
    if type(r) is not list or len(r) != len(e):
        return False
    for a, b in zip(r, e):
        if not _is_num(a) or not math.isfinite(a) or abs(a - b) > 1e-6:
            return False
    return True


def _cmp_list_str(r, e):
    return type(r) is list and len(r) == len(e) and all(type(a) is str and a == b for a, b in zip(r, e))


def _cmp_list_int(r, e):
    return type(r) is list and len(r) == len(e) and all(_cmp_int(a, b) for a, b in zip(r, e))


def _cmp_list_int_pairs(r, e):
    if type(r) is not list or len(r) != len(e):
        return False
    for a, b in zip(r, e):
        if type(a) is not tuple or len(a) != len(b):
            return False
        if not all(type(u) is int and u == v for u, v in zip(a, b)):
            return False
    return True


def _cmp_tuple_str(r, e):
    return type(r) is tuple and len(r) == len(e) and all(type(a) is str and a == b for a, b in zip(r, e))


def _cmp_exact(r, e):
    return type(r) is type(e) and r == e


# --------------------------------------------------------------------------------------
# Trusted reference implementations
# --------------------------------------------------------------------------------------

def _ref_001(s):
    res, cur, depth = [], [], 0
    for ch in s:
        if ch == "(":
            depth += 1
            cur.append(ch)
        elif ch == ")":
            depth -= 1
            cur.append(ch)
            if depth == 0:
                res.append("".join(cur))
                cur = []
    return res


def _ref_003(ops):
    bal = 0
    for o in ops:
        bal += o
        if bal < 0:
            return True
    return False


def _ref_021(nums):
    mn, mx = min(nums), max(nums)
    return [(x - mn) / (mx - mn) for x in nums]


def _ref_044(x, base):
    if x == 0:
        return "0"
    out = []
    while x > 0:
        out.append(str(x % base))
        x //= base
    return "".join(reversed(out))


def _ref_045(a, h):
    return a * h / 2


def _ref_049(n, p):
    return pow(2, n, p)


def _ref_051(text):
    return "".join(c for c in text if c not in "aeiouAEIOU")


def _ref_068(arr):
    best = None
    for i, v in enumerate(arr):
        if v % 2 == 0 and (best is None or v < best[0]):
            best = [v, i]
    return best if best is not None else []


def _ref_079(d):
    return "db" + bin(d)[2:] + "db"


def _ref_087(lst, x):
    out = []
    for i, row in enumerate(lst):
        for j in range(len(row) - 1, -1, -1):
            if row[j] == x:
                out.append((i, j))
    return out


def _bored_interpretations(S):
    """Several plausible readings of the statement; tests are kept only where all agree."""
    a = sum(1 for s in re.split(r"[.?!]\s*", S) if s[0:2] == "I ")
    b = sum(1 for s in re.split(r"[.?!]", S) if s.strip().startswith("I "))
    c = 0
    for s in re.split(r"[.?!]", S):
        w = s.split()
        if w and w[0] == "I":
            c += 1
    d = sum(1 for s in re.split(r"[.?!]", S) if re.match(r"\s*I\b", s))
    return a, b, c, d


def _ref_091(S):
    c = 0
    for s in re.split(r"[.?!]", S):
        w = s.split()
        if w and w[0] == "I":
            c += 1
    return c


def _ref_097(a, b):
    return (abs(a) % 10) * (abs(b) % 10)


def _ref_108(arr):
    def ds(n):
        digits = [int(ch) for ch in str(abs(n))]
        if n < 0:
            digits[0] = -digits[0]
        return sum(digits)
    return sum(1 for n in arr if ds(n) > 0)


def _ref_117(s, n):
    out = []
    for w in s.split():
        if sum(1 for ch in w if ch.isalpha() and ch.lower() not in "aeiou") == n:
            out.append(w)
    return out


def _ref_122(arr, k):
    return sum(x for x in arr[:k] if -99 <= x <= 99)


def _ref_129(grid, k):
    n = len(grid)
    for i in range(n):
        for j in range(n):
            if grid[i][j] == 1:
                r, c = i, j
    m = min(grid[r + dr][c + dc] for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
            if 0 <= r + dr < n and 0 <= c + dc < n)
    return [1 if t % 2 == 0 else m for t in range(k)]


def _ref_140(text):
    def repl(mo):
        run = mo.group(0)
        return "-" if len(run) > 2 else "_" * len(run)
    return re.sub(r" +", repl, text)


def _ref_142(lst):
    tot = 0
    for i, x in enumerate(lst):
        if i % 3 == 0:
            tot += x * x
        elif i % 4 == 0:
            tot += x * x * x
        else:
            tot += x
    return tot


_PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")


def _ref_148(p1, p2):
    if p1 not in _PLANETS or p2 not in _PLANETS:
        return ()
    i, j = _PLANETS.index(p1), _PLANETS.index(p2)
    lo, hi = min(i, j), max(i, j)
    return tuple(_PLANETS[lo + 1:hi])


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


def _ref_150(n, x, y):
    return x if _is_prime(n) else y


# --------------------------------------------------------------------------------------
# Test generators (deterministic)
# --------------------------------------------------------------------------------------

def _rng(task_id):
    return random.Random("hidden-grader/%s/v1" % task_id)


def _gen_001():
    rng = _rng("P001")
    tests = [
        ("( ) (( )) (( )( ))",), ("(()()) ((())) () ((())()())",), ("() (()) ((())) (((())))",),
        ("(()(())((())))",), ("()",), ("( )",), ("",), ("   ",), ("()()",), ("(())(()())()",),
        ("  ( ( ) )  ",), ("((((((((()))))))))",), ("()  ()   ()",), ("(()) ()(()) ",),
        (" ( ( ( ) ) ) ( ) ",),
    ]

    def group(depth):
        inner = []
        if depth > 0:
            for _ in range(rng.randint(0, 3)):
                inner.append(group(depth - 1))
        return "(" + "".join(inner) + ")"

    for _ in range(250):
        groups = [group(rng.randint(0, 5)) for _ in range(rng.randint(0, 7))]
        pieces = []
        for g in groups:
            if rng.random() < 0.3:
                g = "".join(ch + (" " * rng.randint(1, 2) if rng.random() < 0.3 else "") for ch in g)
            pieces.append(g)
        s = " " * rng.choice([0, 0, 0, 1, 2])
        for k, g in enumerate(pieces):
            if k:
                s += " " * rng.choice([0, 1, 1, 1, 2, 3])
            s += g
        s += " " * rng.choice([0, 0, 0, 1, 2])
        tests.append((s,))
    # a few long inputs
    for _ in range(3):
        groups = [group(rng.randint(3, 7)) for _ in range(40)]
        tests.append((" ".join(groups),))
    return tests


def _gen_003():
    rng = _rng("P003")
    tests = [
        ([1, 2, 3],), ([1, 2, -4, 5],), ([],), ([0],), ([-1],), ([1, -1],), ([1, -2],),
        ([1, -1, 2, -2, 5, -5, 4, -4],), ([1, -1, 2, -2, 5, -5, 4, -5],), ([1, -2, 2, -2, 5, -5, 4, -4],),
        ([5, -5, 0, 0, -1],), ([0, 0, 0],), ([-5, 10],), ([10, -5, -5],), ([10, -5, -6, 100],),
        ([3, -3, 3, -3, 3, -3, -1, 1000],),
    ]
    for _ in range(200):
        L = rng.randint(1, 40)
        ops = [rng.randint(-6, 8) for _ in range(L)]
        tests.append((ops,))
    # lists whose running balance touches but never goes below zero, then optionally dips once
    for _ in range(120):
        L = rng.randint(1, 40)
        ops, bal = [], 0
        for _ in range(L):
            v = rng.randint(-bal, 6)
            ops.append(v)
            bal += v
        if rng.random() < 0.5:
            ops.append(-bal - rng.randint(1, 3))
            if rng.random() < 0.5:
                ops.extend(rng.randint(0, 50) for _ in range(rng.randint(1, 5)))
        tests.append((ops,))
    for _ in range(20):
        L = rng.randint(1, 30)
        tests.append(([rng.randint(-10 ** 9, 10 ** 9) for _ in range(L)],))
    for _ in range(3):
        ops, bal = [], 0
        for _ in range(1500):
            v = rng.randint(-bal, 5)
            ops.append(v)
            bal += v
        tests.append((ops,))
    return tests


def _gen_021():
    rng = _rng("P021")
    tests = [
        ([2.0, 49.9],), ([100.0, 49.9],), ([1.0, 2.0, 3.0, 4.0, 5.0],), ([2.0, 1.0, 5.0, 3.0, 4.0],),
        ([12.0, 11.0, 15.0, 13.0, 14.0],), ([-3.0, 3.0],), ([-10.5, -2.25, -7.0],), ([0.0, 0.0, 1.0],),
        ([5.0, 5.0, 5.0, 2.0, 2.0],), ([-1.5, 0.0, 1.5, 0.75],),
    ]
    for _ in range(250):
        L = rng.randint(2, 30)
        mode = rng.random()
        if mode < 0.4:
            nums = [round(rng.uniform(-1000, 1000), rng.randint(0, 3)) for _ in range(L)]
        elif mode < 0.7:
            nums = [float(rng.randint(-20, 20)) for _ in range(L)]
        else:
            nums = [rng.uniform(-100, 100) for _ in range(L)]
        if max(nums) - min(nums) < 0.1:
            nums[0] = min(nums) - 1.0
        tests.append((nums,))
    return tests


def _gen_044():
    rng = _rng("P044")
    tests = [(8, 3), (8, 2), (7, 2), (0, 2), (0, 7), (1, 2), (1, 9), (2, 3), (9, 3), (8, 9), (80, 9),
             (234, 2), (16, 2), (8, 3), (255, 2), (100, 3), (6560, 3), (6561, 3)]
    for b in range(2, 10):
        for x in range(0, 30):
            tests.append((x, b))
        for e in range(1, 6):
            tests.append((b ** e, b))
            tests.append((b ** e - 1, b))
    for _ in range(150):
        b = rng.randint(2, 9)
        x = rng.choice([rng.randint(0, 1000), rng.randint(0, 10 ** 6), rng.randint(0, 10 ** 18)])
        tests.append((x, b))
    return tests


def _gen_045():
    rng = _rng("P045")
    tests = [(5, 3), (2, 2), (10, 8), (1, 1), (3, 7), (4, 5), (1000, 999), (2.5, 4), (0.5, 0.5), (7.3, 2.1)]
    for _ in range(100):
        tests.append((rng.randint(1, 1000), rng.randint(1, 1000)))
    for _ in range(100):
        tests.append((round(rng.uniform(0.1, 500), rng.randint(0, 4)), round(rng.uniform(0.1, 500), rng.randint(0, 4))))
    return tests


def _gen_049():
    rng = _rng("P049")
    tests = [(3, 5), (1101, 101), (0, 101), (3, 11), (100, 101), (30, 5), (31, 5), (0, 2), (1, 2), (5, 2),
             (1, 3), (0, 3), (64, 1000000007), (1000, 1000000007), (100000, 1000000007), (99999, 97),
             (54, 10 ** 17 + 3), (63, 2 ** 64), (64, 2 ** 64), (65, 2 ** 64 + 1), (2000, 10 ** 30 + 57),
             (1023, 1031), (1024, 1031), (1025, 1031), (60, 3), (61, 1000003)]
    for _ in range(120):
        tests.append((rng.randint(0, 300), rng.randint(2, 1000)))
    for _ in range(80):
        tests.append((rng.randint(54, 5000), rng.randint(2, 10 ** 9)))
    for _ in range(20):
        tests.append((rng.randint(0, 3000), rng.randint(2, 10 ** 25)))
    for _ in range(3):
        tests.append((rng.randint(50000, 100000), rng.randint(2, 10 ** 12)))
    return tests


def _gen_051():
    rng = _rng("P051")
    tests = [("",), ("abcdef\nghijklm",), ("abcdef",), ("aaaaa",), ("aaBAA",), ("zbcd",), ("AEIOUaeiou",),
             ("bcdfg",), ("Hello, World!",), ("fedcba",), ("eeeee",), ("acBAA",), ("EcBOO",),
             ("Quick brown fox\tjumps over 12 big dogs.",), ("\n\n",), ("u",), ("U",)]
    alphabet = "abcdefghijklmnopqrstuvwxzABCDEFGHIJKLMNOPQRSTUVWXZ0123456789 .,;:!?-_'\"\n\t()"
    vowelheavy = "aeiouAEIOUbcdBCD \n"
    for _ in range(200):
        pool = alphabet if rng.random() < 0.6 else vowelheavy
        L = rng.randint(0, 60)
        tests.append(("".join(rng.choice(pool) for _ in range(L)),))
    # 'y'/'Y' never appear in the inputs (see DECISIONS.md)
    assert not any("y" in t[0] or "Y" in t[0] for t in tests)
    return tests


def _gen_068():
    rng = _rng("P068")
    tests = [([4, 2, 3],), ([1, 2, 3],), ([],), ([5, 0, 3, 0, 4, 2],), ([1, 2, 3, 0, 5, 3],),
             ([5, 4, 8, 4, 8],), ([7, 6, 7, 1],), ([7, 9, 7, 1],), ([0],), ([1],), ([2],), ([2, 2, 2],),
             ([1, 3, 5, 7],), ([10 ** 12, 3, 10 ** 12 + 2],), ([9, 7, 4, 4, 6, 4],)]
    for _ in range(250):
        L = rng.randint(1, 30)
        hi = rng.choice([5, 20, 100, 10 ** 6])
        arr = [rng.randint(0, hi) for _ in range(L)]
        if rng.random() < 0.15:
            arr = [2 * rng.randint(0, hi) + 1 for _ in range(L)]
        tests.append((arr,))
    for _ in range(3):
        arr = [rng.randint(0, 10 ** 6) for _ in range(10000)]
        tests.append((arr,))
    tests.append(([2 * rng.randint(0, 10 ** 6) + 1 for _ in range(10000)],))
    return tests


def _gen_079():
    rng = _rng("P079")
    tests = [(0,), (1,), (2,), (15,), (32,), (103,), (255,), (256,), (1023,), (1024,), (2 ** 40,), (2 ** 63 - 1,)]
    for v in range(3, 70):
        tests.append((v,))
    for _ in range(150):
        tests.append((rng.choice([rng.randint(0, 1000), rng.randint(0, 10 ** 9), rng.randint(0, 10 ** 20)]),))
    return tests


def _gen_087():
    rng = _rng("P087")
    tests = [
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([], 1),
        ([[], [1], [1, 2, 3]], 3),
        ([[1, 2, 3, 4, 5, 6]] * 6, 2),
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6], [1, 1, 3, 4, 5, 6], [1, 2, 1, 4, 5, 6],
          [1, 2, 3, 1, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([[1]], 2), ([[]], 1), ([[], [], []], 0), ([[5, 5, 5], [5], [], [5, 5]], 5),
    ]
    for _ in range(250):
        rows = rng.randint(0, 8)
        lo, hi = rng.choice([(1, 3), (0, 6), (-3, 3), (1, 20)])
        lst = [[rng.randint(lo, hi) for _ in range(rng.randint(0, 9))] for _ in range(rows)]
        x = rng.randint(lo - 1, hi + 1)
        tests.append((lst, x))
    return tests


_BORED_WORDS = ["The", "sky", "is", "blue", "sun", "shining", "love", "this", "weather", "You", "and",
                "we", "Is", "It", "In", "If", "Ice", "Imagine", "Idle", "Hello", "world", "today", "my",
                "cat", "went", "out", "He", "She", "They", "what", "why", "bIt", "Iam", "I", "am", "good",
                "feel", "will", "be", "productive", "kill", "it", "a", "walk", "going", "for", "are", "In",
                "IT", "ID", "Iowa"]
_BORED_STARTERS = [w for w in _BORED_WORDS if w != "I"]


def _gen_091():
    rng = _rng("P091")
    tests = [("Hello world",), ("Is the sky blue?",), ("I love It !",), ("bIt",),
             ("I feel good today. I will be productive. will kill It",), ("You and I are going for a walk",),
             ("The sky is blue. The sun is shining. I love this weather",), ("",),
             ("I am here. I am there? I am everywhere! Is it?",), ("Hello.I am Bob",), ("Wow!I said so?I did.",),
             ("Is it. It is. In it. If it. Ice cold. Imagine that.",), ("I like it.   I do!  I really do?",)]
    for _ in range(300):
        parts = []
        nsent = rng.randint(1, 7)
        for si in range(nsent):
            if rng.random() < 0.4:
                words = ["I"] + [rng.choice(_BORED_WORDS) for _ in range(rng.randint(1, 5))]
            else:
                words = [rng.choice(_BORED_STARTERS)] + [rng.choice(_BORED_WORDS) for _ in range(rng.randint(0, 5))]
            sent = " ".join(words)
            last = si == nsent - 1
            if not last or rng.random() < 0.6:
                if rng.random() < 0.1:
                    sent += " "
                sent += rng.choice(".?!")
                if rng.random() < 0.1:
                    sent += rng.choice(".?!")
            if not last:
                sent += " " * rng.choice([0, 1, 1, 1, 1, 1, 2, 3])
            parts.append(sent)
        tests.append(("".join(parts),))
    out = []
    for t in tests:
        vals = _bored_interpretations(t[0])
        if len(set(vals)) == 1:
            out.append(t)
    return out


def _gen_097():
    rng = _rng("P097")
    tests = [(148, 412), (19, 28), (2020, 1851), (14, -15), (76, 67), (17, 27), (0, 1), (0, 0),
             (-14, 3), (3, -14), (-14, -16), (-19, -28), (-1, -1), (-7, 8), (5, -5), (-10, 9), (9, -21),
             (123456789, -987654321), (-2, 0), (1, 1)]
    for _ in range(250):
        a = rng.choice([rng.randint(-100, 100), rng.randint(-10 ** 6, 10 ** 6), rng.randint(-10 ** 15, 10 ** 15)])
        b = rng.choice([rng.randint(-100, 100), rng.randint(-10 ** 6, 10 ** 6), rng.randint(-10 ** 15, 10 ** 15)])
        tests.append((a, b))
    return tests


def _gen_108():
    rng = _rng("P108")
    tests = [([],), ([-1, 11, -11],), ([1, 1, 2],), ([1, 1, 2, -2, 3, 4, 5],), ([1, 6, 9, -6, 0, 1, 5],),
             ([1, 100, 98, -7, 1, -1],), ([12, 23, 34, -45, -56, 0],), ([-0, 1 ** 0],), ([1],), ([0],),
             ([-1],), ([-10],), ([-11],), ([-12],), ([-19],), ([-100],), ([-101],), ([-91],), ([-910],),
             ([-123],), ([-321],), ([-5, -55, -505, -5005],), ([10 ** 15, -10 ** 15],)]
    for _ in range(250):
        L = rng.randint(0, 25)
        hi = rng.choice([9, 99, 1000, 10 ** 6, 10 ** 12])
        tests.append(([rng.randint(-hi, hi) for _ in range(L)],))
    return tests


def _gen_117():
    rng = _rng("P117")
    tests = [("Mary had a little lamb", 4), ("Mary had a little lamb", 3), ("simple white space", 2),
             ("Hello world", 4), ("Uncle sam", 3), ("", 4), ("a b c d e f", 1), ("", 1),
             ("Yesterday my rhythm was dry", 2), ("Yesterday my rhythm was dry", 6), ("AEIOU aeiou", 1),
             ("  lots   of   spaces  here ", 2), ("BCDFG bcdfg", 5), ("Tryst gym myth", 4)]
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    vowel_bias = "aeiouAEIOUaeiou"
    for _ in range(250):
        words = []
        for _ in range(rng.randint(0, 8)):
            L = rng.randint(1, 8)
            words.append("".join(rng.choice(letters if rng.random() < 0.7 else vowel_bias) for _ in range(L)))
        if rng.random() < 0.8:
            s = " ".join(words)
        else:
            s = " " * rng.randint(0, 2) + "".join(w + " " * rng.randint(1, 3) for w in words)
        if words and rng.random() < 0.7:
            w = rng.choice(words)
            n = sum(1 for ch in w if ch.lower() not in "aeiou")
            if n < 1:
                n = 1
        else:
            n = rng.randint(1, 6)
        tests.append((s, n))
    return tests


def _gen_122():
    rng = _rng("P122")
    tests = [([1, -2, -3, 41, 57, 76, 87, 88, 99], 3), ([111, 121, 3, 4000, 5, 6], 2),
             ([11, 21, 3, 90, 5, 6, 7, 8, 9], 4), ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), ([1], 1),
             ([0], 1), ([99, 100, -99, -100, 10, -10, 9, -9, 0], 9), ([-10], 1), ([-99], 1), ([-100], 1),
             ([100], 1), ([10], 1), ([-45, 45, 450, -450], 4), ([5, 6, 7], 1), ([1000, -1000, 999], 3)]
    def elem():
        hi = rng.choice([9, 99, 99, 150, 999, 10 ** 5])
        return rng.randint(-hi, hi)

    for _ in range(250):
        L = rng.randint(1, 100)
        arr = [elem() for _ in range(L)]
        k = rng.randint(1, L)
        tests.append((arr, k))
    return tests


def _gen_129():
    rng = _rng("P129")
    tests = [([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3), ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
             ([[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16]], 4),
             ([[6, 4, 13, 10], [5, 7, 12, 1], [3, 16, 11, 15], [8, 14, 9, 2]], 7),
             ([[8, 14, 9, 2], [6, 4, 13, 15], [5, 7, 1, 12], [3, 10, 11, 16]], 5),
             ([[11, 8, 7, 2], [5, 16, 14, 4], [9, 3, 15, 6], [12, 13, 10, 1]], 9),
             ([[12, 13, 10, 1], [9, 3, 15, 6], [5, 16, 14, 4], [11, 8, 7, 2]], 12),
             ([[2, 7, 4], [3, 1, 5], [6, 8, 9]], 8), ([[6, 1, 5], [3, 8, 9], [2, 7, 4]], 8),
             ([[1, 2], [3, 4]], 10), ([[4, 3], [2, 1]], 1), ([[4, 3], [2, 1]], 2), ([[2, 4], [1, 3]], 5)]
    for _ in range(200):
        n = rng.randint(2, 8)
        vals = list(range(1, n * n + 1))
        rng.shuffle(vals)
        grid = [vals[i * n:(i + 1) * n] for i in range(n)]
        k = rng.choice([1, 2, 3, rng.randint(1, 12), rng.randint(1, 30)])
        tests.append((grid, k))
    for _ in range(5):
        n = rng.randint(9, 12)
        vals = list(range(1, n * n + 1))
        rng.shuffle(vals)
        grid = [vals[i * n:(i + 1) * n] for i in range(n)]
        tests.append((grid, rng.randint(1, 30)))
    return tests


def _gen_140():
    rng = _rng("P140")
    tests = [("Example",), ("Example 1",), (" Example 2",), (" Example   3",), ("Mudasir Hanif ",),
             ("Yellow Yellow  Dirty  Fellow",), ("Exa   mple",), ("   Exa 1 2 2 mple",), ("",), (" ",),
             ("  ",), ("   ",), ("    ",), ("a  ",), ("  a",), ("a   ",), ("a  b",), ("a    b",),
             ("a b  c   d    e",), ("ab  ",), ("x  y  ",)]
    chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.,!?"
    for _ in range(250):
        s = ""
        if rng.random() < 0.4:
            s += " " * rng.randint(1, 5)
        for _ in range(rng.randint(0, 6)):
            s += "".join(rng.choice(chars) for _ in range(rng.randint(1, 6)))
            s += " " * rng.choice([1, 1, 2, 2, 3, 4, 6])
        if rng.random() < 0.5:
            s = s.rstrip(" ")
            if rng.random() < 0.5:
                s += "".join(rng.choice(chars) for _ in range(rng.randint(1, 4)))
        tests.append((s,))
    return tests


def _gen_142():
    rng = _rng("P142")
    tests = [([1, 2, 3],), ([1, 4, 9],), ([],), ([1, 1, 1, 1, 1, 1, 1, 1, 1],), ([-1, -1, -1, -1, -1, -1, -1, -1, -1],),
             ([0],), ([-1, -5, 2, -1, -5],), ([-56, -99, 1, 0, -2],), ([-1, 0, 0, 0, 0, 0, 0, 0, -1],),
             ([-16, -9, -2, 36, 36, 26, -20, 25, -40, 20, -4, 12, -26, 35, 37],),
             ([-1, -3, 17, -1, -15, 13, -1, 14, -14, -12, -5, 14, -14, 6, 13, 11, 16, 16, 4, 10],), ([7],),
             ([2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14],)]
    for _ in range(250):
        L = rng.randint(0, 40)
        hi = rng.choice([5, 100, 10 ** 4])
        tests.append(([rng.randint(-hi, hi) for _ in range(L)],))
    return tests


def _gen_148():
    tests = []
    for a in _PLANETS:
        for b in _PLANETS:
            tests.append((a, b))
    bad = ["Pluto", "Sun", "Moon", "", "Makemake", "Ceres", "Planet", "Earthh", "Mercury Venus"]
    for x in bad:
        tests.append((x, "Earth"))
        tests.append(("Neptune", x))
        tests.append((x, "Mercury"))
    tests.append(("Pluto", "Sun"))
    tests.append(("Pluto", "Pluto"))
    return tests


def _gen_150():
    rng = _rng("P150")
    tests = [(7, 34, 12), (15, 8, 5), (3, 33, 5212), (1259, 3, 52), (7919, -1, 12), (3609, 1245, 583),
             (91, 56, 129), (6, 34, 1234), (1, 2, 0), (2, 2, 0), (0, 7, 3), (2, 0, 1), (4, 5, 6), (9, 1, 2),
             (25, 1, 2), (49, 1, 2), (121, 1, 2), (169, 1, 2), (961, 1, 2), (994009, 1, 2), (997, 1, 2),
             (999983, 10, 20), (1000000, 10, 20), (561, 1, 2), (7, "yes", "no"), (8, "yes", "no"),
             (0, "p", "c"), (1, "p", "c"), (13, -5, 5), (27, 3, 4), (11, 2.5, 3.5), (12, 2.5, 3.5)]
    for n in range(0, 120):
        tests.append((n, rng.randint(-100, 100), rng.randint(101, 300)))
    for _ in range(150):
        n = rng.choice([rng.randint(2, 1000), rng.randint(2, 10 ** 5), rng.randint(2, 10 ** 6)])
        x = rng.randint(-1000, 1000)
        y = x + rng.randint(1, 1000)
        if rng.random() < 0.5:
            x, y = y, x
        tests.append((n, x, y))
    # squares of primes and products of two close primes
    ps = [p for p in range(2, 1000) if _is_prime(p)]
    for _ in range(30):
        p = rng.choice(ps)
        tests.append((p * p, 1, 0))
    for i in range(len(ps) - 1):
        if i % 10 == 0:
            tests.append((ps[i] * ps[i + 1], 1, 0))
    return tests


# --------------------------------------------------------------------------------------
# Task registry
# --------------------------------------------------------------------------------------

_TASKS = {
    "P001": dict(fn="separate_paren_groups", gen=_gen_001, ref=_ref_001, cmp=_cmp_list_str),
    "P003": dict(fn="below_zero", gen=_gen_003, ref=_ref_003, cmp=_cmp_bool),
    "P021": dict(fn="rescale_to_unit", gen=_gen_021, ref=_ref_021, cmp=_cmp_float_list),
    "P044": dict(fn="change_base", gen=_gen_044, ref=_ref_044, cmp=_cmp_str),
    "P045": dict(fn="triangle_area", gen=_gen_045, ref=_ref_045, cmp=_cmp_num),
    "P049": dict(fn="modp", gen=_gen_049, ref=_ref_049, cmp=_cmp_int),
    "P051": dict(fn="remove_vowels", gen=_gen_051, ref=_ref_051, cmp=_cmp_str),
    "P068": dict(fn="pluck", gen=_gen_068, ref=_ref_068, cmp=_cmp_list_int),
    "P079": dict(fn="decimal_to_binary", gen=_gen_079, ref=_ref_079, cmp=_cmp_str),
    "P087": dict(fn="get_row", gen=_gen_087, ref=_ref_087, cmp=_cmp_list_int_pairs),
    "P091": dict(fn="is_bored", gen=_gen_091, ref=_ref_091, cmp=_cmp_int),
    "P097": dict(fn="multiply", gen=_gen_097, ref=_ref_097, cmp=_cmp_int),
    "P108": dict(fn="count_nums", gen=_gen_108, ref=_ref_108, cmp=_cmp_int),
    "P117": dict(fn="select_words", gen=_gen_117, ref=_ref_117, cmp=_cmp_list_str),
    "P122": dict(fn="add_elements", gen=_gen_122, ref=_ref_122, cmp=_cmp_int),
    "P129": dict(fn="minPath", gen=_gen_129, ref=_ref_129, cmp=_cmp_list_int),
    "P140": dict(fn="fix_spaces", gen=_gen_140, ref=_ref_140, cmp=_cmp_str),
    "P142": dict(fn="sum_squares", gen=_gen_142, ref=_ref_142, cmp=_cmp_int),
    "P148": dict(fn="bf", gen=_gen_148, ref=_ref_148, cmp=_cmp_tuple_str),
    "P150": dict(fn="x_or_y", gen=_gen_150, ref=_ref_150, cmp=_cmp_exact),
}

# Wall-clock limit for the whole batch of tests of one task (seconds).  The reference
# solutions need well under one second; the limit only stops hangs / hopeless slowness.
_TIMEOUT = {tid: 10.0 for tid in _TASKS}
_MEM_MB = 4096

_CACHE = {}


def _prepare(task_id):
    if task_id in _CACHE:
        return _CACHE[task_id]
    spec = _TASKS[task_id]
    tests = spec["gen"]()
    raw = []
    expected = []
    for args in tests:
        s = json.dumps(list(args))
        raw.append(s)
        expected.append(spec["ref"](*json.loads(s)))
    _CACHE[task_id] = (raw, expected)
    return raw, expected


def _kill(proc):
    try:
        os.killpg(proc.pid, 9)
    except Exception:
        pass
    try:
        proc.kill()
    except Exception:
        pass
    try:
        proc.wait(timeout=5)
    except Exception:
        pass


def _run(task_id, code):
    spec = _TASKS[task_id]
    raw, expected = _prepare(task_id)
    tmp = tempfile.mkdtemp(prefix="grader_")
    try:
        inp = os.path.join(tmp, "tests.json")
        src = os.path.join(tmp, "submission.py")
        out = os.path.join(tmp, "results.json")
        with open(inp, "w") as f:
            f.write(json.dumps(raw))
        with open(src, "w", encoding="utf-8", errors="surrogateescape") as f:
            f.write(code)
        timeout = _TIMEOUT[task_id]
        env = dict(os.environ)
        env.update({"PYTHONHASHSEED": "0", "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                    "MKL_NUM_THREADS": "1", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"})
        env.pop("PYTHONSTARTUP", None)
        env.pop("PYTHONINSPECT", None)
        cmd = [sys.executable, "-c", _RUNNER, inp, src, out, spec["fn"], str(_MEM_MB), str(int(timeout) + 5)]
        proc = subprocess.Popen(cmd, cwd=tmp, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill(proc)
            return "FAIL", "timeout"
        # make sure no stray children of the submission survive
        try:
            os.killpg(proc.pid, 9)
        except Exception:
            pass
        if not os.path.exists(out):
            return "FAIL", "no output (exit code %s)" % proc.returncode
        if os.path.getsize(out) > 200 * 1024 * 1024:
            return "FAIL", "output too large"
        with open(out) as f:
            data = json.loads(f.read())
        if not isinstance(data, dict) or data.get("status") != "ok":
            return "FAIL", "status %r" % (data.get("status") if isinstance(data, dict) else data)
        results = data.get("results")
        if not isinstance(results, list) or len(results) != len(expected):
            return "FAIL", "wrong number of results"
        cmp = spec["cmp"]
        for i, (res, exp) in enumerate(zip(results, expected)):
            if not isinstance(res, list) or len(res) != 2 or res[0] != "ok":
                return "FAIL", "test %d raised %s (input %s)" % (i, _safe_repr(res[1] if isinstance(res, list) and len(res) > 1 else res), raw[i][:200])
            got = _decode(res[1])
            if not cmp(got, exp):
                return "FAIL", "test %d: input %s expected %s got %s" % (i, raw[i][:200], _safe_repr(exp), _safe_repr(got))
        return "PASS", "%d tests passed" % len(expected)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _safe_repr(v, limit=300):
    try:
        r = repr(v)
    except Exception:
        r = "<unrepresentable %s>" % type(v).__name__
    return r if len(r) <= limit else r[:limit] + "..."


def verify_verbose(task_id, code):
    """Like verify() but also returns a short explanation (for debugging)."""
    try:
        if not isinstance(task_id, str) or task_id not in _TASKS:
            return "FAIL", "unknown task id"
        if not isinstance(code, str):
            return "FAIL", "code is not a string"
        return _run(task_id, code)
    except BaseException as e:  # the grader must never raise
        if isinstance(e, KeyboardInterrupt):
            raise
        return "FAIL", "grader error: %s: %s" % (type(e).__name__, e)


def verify(task_id: str, code: str) -> str:
    try:
        verdict, _ = verify_verbose(task_id, code)
        return "PASS" if verdict == "PASS" else "FAIL"
    except Exception:
        return "FAIL"


if __name__ == "__main__":
    # usage: python verifier.py TASK_ID FILE [FILE ...]
    tid = sys.argv[1]
    for path in sys.argv[2:]:
        with open(path) as f:
            t0 = time.time()
            v, why = verify_verbose(tid, f.read())
        print("%s %s %.2fs %s" % (path, v, time.time() - t0, why))
