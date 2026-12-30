"""Hidden grader for the function-level coding tasks of this batch.

Public API:  verify(task_id: str, code: str) -> "PASS" | "FAIL"

How it works
------------
* For every task a deterministic list of test inputs is generated (fixed seed) and the
  expected outputs are computed in this process by trusted reference implementations
  written for this grader (see DECISIONS.md for the input domain chosen per task).
* The submission is run in a fresh subprocess (sys.executable) inside a temporary
  directory.  The child process execs the submission, calls the requested function
  on every test input, and writes a type-tagged JSON encoding of each return value
  to a file.  Its stdout/stderr are discarded, stdin is /dev/null.
* The parent decodes the tagged values and compares them with the expected outputs
  using a per-task comparator (exact, type-aware structural equality by default;
  tolerance-based for the two tasks with floating point results).
* Any problem (syntax error, missing function, exception, wrong value, wrong type,
  timeout, crash, unparsable output, ...) yields "FAIL".  verify() never raises.
"""

import json
import math
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading

# Wall-clock limit for one submission run (load + all tests of the task).
# The reference solutions need well under 1 s for every task.
TIMEOUT_S = 10.0

# ---------------------------------------------------------------------------
# Child-process harness
# ---------------------------------------------------------------------------

_HARNESS = r'''
import sys, os, json

def _main():
    workdir = sys.argv[1]
    try:
        import resource
        for lim, val in ((resource.RLIMIT_AS, 4 * 1024 ** 3),
                         (resource.RLIMIT_CPU, 40),
                         (resource.RLIMIT_FSIZE, 256 * 1024 ** 2)):
            try:
                soft, hard = resource.getrlimit(lim)
                if hard != resource.RLIM_INFINITY and hard < val:
                    val = hard
                resource.setrlimit(lim, (val, hard))
            except Exception:
                pass
    except Exception:
        pass
    sys.setrecursionlimit(1000)

    with open(os.path.join(workdir, "input.json"), "r", encoding="utf-8") as f:
        spec = json.load(f)
    func_name = spec["func"]
    tests = spec["tests"]
    out_path = os.path.join(workdir, "output.json")
    _dumps = json.dumps
    _open = open
    _isinstance = isinstance
    _type = type
    _int = int
    _float = float
    _str = str
    _hex = hex
    _repr = repr
    _len = len

    def write(obj):
        data = _dumps(obj)
        with _open(out_path, "w", encoding="utf-8") as fh:
            fh.write(data)

    def enc(v, depth=0):
        if depth > 200:
            raise ValueError("too deep")
        t = _type(v)
        if v is None:
            return ["none"]
        if t is bool:
            return ["bool", v]
        if t is _int:
            return ["int", _hex(v)]
        if t is _float:
            return ["float", _float.__repr__(v)]
        if t is _str:
            return ["str", v]
        if t is list:
            return ["list", [enc(x, depth + 1) for x in list.__iter__(v)]]
        if t is tuple:
            return ["tuple", [enc(x, depth + 1) for x in tuple.__iter__(v)]]
        np = sys.modules.get("numpy")
        if np is not None:
            try:
                if _isinstance(v, np.bool_):
                    return ["bool", bool(v)]
                if _isinstance(v, np.integer):
                    return ["int", _hex(_int(v))]
                if _isinstance(v, np.floating):
                    return ["float", _float.__repr__(_float(v))]
            except Exception:
                pass
        # subclasses of the basic types (e.g. namedtuple) are judged as the base type
        if _isinstance(v, _int) and not _isinstance(v, bool):
            return ["int", _hex(_int.__index__(v))]
        if _isinstance(v, _float):
            return ["float", _float.__repr__(_float.__float__(v))]
        if _isinstance(v, _str):
            return ["str", _str.__str__(v)]
        if _isinstance(v, list):
            return ["list", [enc(x, depth + 1) for x in list.__iter__(v)]]
        if _isinstance(v, tuple):
            return ["tuple", [enc(x, depth + 1) for x in tuple.__iter__(v)]]
        return ["other", _str(t.__name__)]

    try:
        with open(os.path.join(workdir, "solution.py"), "r", encoding="utf-8") as f:
            src = f.read()
    except BaseException as e:
        write({"status": "load_error", "error": "read"})
        return

    ns = {"__name__": "solution", "__file__": os.path.join(workdir, "solution.py"),
          "__builtins__": __builtins__}
    try:
        code_obj = compile(src, "solution.py", "exec")
        exec(code_obj, ns)
    except BaseException as e:
        try:
            write({"status": "load_error", "error": _type(e).__name__})
        except BaseException:
            pass
        return

    fn = ns.get(func_name)
    if fn is None or not callable(fn):
        write({"status": "missing"})
        return

    results = []
    for args in tests:
        try:
            r = fn(*args)
        except BaseException as e:
            try:
                name = _type(e).__name__
            except BaseException:
                name = "?"
            results.append(["exc", _str(name)])
            break
        try:
            results.append(["ok", enc(r)])
        except BaseException:
            results.append(["ok", ["other", "unencodable"]])
    write({"status": "ok", "results": results})

_main()
'''


# ---------------------------------------------------------------------------
# Decoding / comparison helpers (parent side)
# ---------------------------------------------------------------------------

class _Other(object):
    """Placeholder for a returned object of an unsupported type."""

    def __init__(self, name):
        self.name = name

    def __repr__(self):
        return "<other %s>" % self.name


def _decode(node):
    tag = node[0]
    if tag == "none":
        return None
    if tag == "bool":
        return bool(node[1])
    if tag == "int":
        return int(node[1], 16)
    if tag == "float":
        return float(node[1])
    if tag == "str":
        if not isinstance(node[1], str):
            raise ValueError("bad str")
        return node[1]
    if tag == "list":
        return [_decode(x) for x in node[1]]
    if tag == "tuple":
        return tuple(_decode(x) for x in node[1])
    return _Other(str(node[1]) if len(node) > 1 else "?")


def _same(exp, got):
    """Strict structural equality: container types, str/bool/int types must match."""
    te = type(exp)
    if exp is None:
        return got is None
    if te is bool:
        return type(got) is bool and got == exp
    if te is int:
        return type(got) is int and got == exp
    if te is float:
        return type(got) is float and got == exp
    if te is str:
        return type(got) is str and got == exp
    if te is list or te is tuple:
        if type(got) is not te or len(got) != len(exp):
            return False
        for a, b in zip(exp, got):
            if not _same(a, b):
                return False
        return True
    return False


def _is_real(x):
    return type(x) in (int, float)


def _close(exp, got, rel_tol, abs_tol):
    if not _is_real(got):
        return False
    try:
        g = float(got)
    except (OverflowError, ValueError):
        return False
    if not math.isfinite(g):
        return False
    return math.isclose(g, exp, rel_tol=rel_tol, abs_tol=abs_tol)


def _cmp_exact(exp, got):
    return _same(exp, got)


def _cmp_float_list(exp, got):
    if type(got) is not list or len(got) != len(exp):
        return False
    return all(_close(e, g, 1e-9, 1e-6) for e, g in zip(exp, got))


def _cmp_float(exp, got):
    return _close(exp, got, 1e-9, 1e-9)


# ---------------------------------------------------------------------------
# Reference implementations (trusted, used to compute expected outputs)
# ---------------------------------------------------------------------------

def _ref_P001(s):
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


def _ref_P003(ops):
    bal = 0
    for o in ops:
        bal += o
        if bal < 0:
            return True
    return False


def _ref_P021(nums):
    mn, mx = min(nums), max(nums)
    return [(x - mn) / (mx - mn) for x in nums]


def _ref_P044(x, base):
    if x == 0:
        return "0"
    digits = []
    while x > 0:
        digits.append(str(x % base))
        x //= base
    return "".join(reversed(digits))


def _ref_P045(a, h):
    return a * h / 2


def _ref_P049(n, p):
    return pow(2, n, p)


def _ref_P051(text):
    return "".join(c for c in text if c not in "aeiouAEIOU")


def _ref_P068(arr):
    best = None
    for i, v in enumerate(arr):
        if v % 2 == 0 and (best is None or v < best[0]):
            best = [v, i]
    return best if best is not None else []


def _ref_P079(d):
    return "db" + bin(d)[2:] + "db"


def _ref_P087(lst, x):
    out = []
    for i, row in enumerate(lst):
        for j in range(len(row) - 1, -1, -1):
            if row[j] == x:
                out.append((i, j))
    return out


def _ref_P091(S):
    return sum(1 for s in re.split(r"[.?!]", S) if s.split()[:1] == ["I"])


def _ref_P097(a, b):
    return (abs(a) % 10) * (abs(b) % 10)


def _ref_P108(arr):
    def dsum(n):
        s = str(abs(n))
        first = int(s[0])
        rest = sum(int(c) for c in s[1:])
        return (-first if n < 0 else first) + rest
    return sum(1 for n in arr if dsum(n) > 0)


def _ref_P117(s, n):
    return [w for w in s.split() if sum(1 for c in w if c.lower() not in "aeiou") == n]


def _ref_P122(arr, k):
    return sum(v for v in arr[:k] if abs(v) < 100)


def _ref_P129(grid, k):
    n = len(grid)
    pos = {}
    for r in range(n):
        for c in range(n):
            pos[grid[r][c]] = (r, c)
    cur = 1
    out = [cur]
    for _ in range(k - 1):
        r, c = pos[cur]
        best = None
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            rr, cc = r + dr, c + dc
            if 0 <= rr < n and 0 <= cc < n:
                v = grid[rr][cc]
                if best is None or v < best:
                    best = v
        cur = best
        out.append(cur)
    return out


def _ref_P140(text):
    return re.sub(r" {3,}", "-", text).replace(" ", "_")


def _ref_P142(lst):
    total = 0
    for i, v in enumerate(lst):
        if i % 3 == 0:
            total += v * v
        elif i % 4 == 0:
            total += v * v * v
        else:
            total += v
    return total


_PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")


def _ref_P148(p1, p2):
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
    i = 3
    while i * i <= n:
        if n % i == 0:
            return False
        i += 2
    return True


def _ref_P150(n, x, y):
    return x if _is_prime(n) else y


# ---------------------------------------------------------------------------
# Test generators (deterministic)
# ---------------------------------------------------------------------------

def _dyck(rng, pairs):
    out, opened, rem = [], 0, pairs
    while rem or opened:
        if rem and (opened == 0 or rng.random() < 0.5):
            out.append("(")
            opened += 1
            rem -= 1
        else:
            out.append(")")
            opened -= 1
    return "".join(out)


def _gen_P001(rng):
    fixed = ["( ) (( )) (( )( ))", "(()()) ((())) () ((())()())", "() (()) ((())) (((())))",
             "(()(())((())))", "( ) (( )) (( )( ))", "", " ", "   ", "()", "()()", "(())(()())",
             " ( ( ) ) ", "(()) ()", "((()))(())()", "( )( )( )", "(\t)".replace("\t", " "),
             "((((((((((()))))))))))"]
    tests = [[s] for s in fixed]
    for _ in range(160):
        ng = rng.randint(1, 8)
        groups = ["(" + _dyck(rng, rng.choice([0, 0, 1, 2, 3, 5, 8])) + ")" for _ in range(ng)]
        p_inner = rng.choice([0.0, 0.0, 0.2, 0.5])
        sep_mode = rng.random()
        parts = [" " * rng.choice([0, 0, 0, 1, 2])]
        for gi, g in enumerate(groups):
            if gi > 0:
                if sep_mode < 0.6:
                    parts.append(" ")
                elif sep_mode < 0.85:
                    parts.append(" " * rng.randint(0, 3))
                else:
                    parts.append("")
            if p_inner:
                g = "".join(c + (" " * rng.randint(1, 2) if rng.random() < p_inner else "") for c in g)
            parts.append(g)
        parts.append(" " * rng.choice([0, 0, 0, 1, 3]))
        tests.append(["".join(parts)])
    # a couple of longer strings
    for _ in range(3):
        groups = ["(" + _dyck(rng, rng.randint(0, 40)) + ")" for _ in range(rng.randint(10, 20))]
        tests.append([" ".join(groups)])
    return tests


def _gen_P003(rng):
    fixed = [[], [1, 2, -3, 1, 2, -3], [1, 2, -4, 5, 6], [1, -1, 2, -2, 5, -5, 4, -4],
             [1, -1, 2, -2, 5, -5, 4, -5], [1, -2, 2, -2, 5, -5, 4, -4], [1, 2, 3], [1, 2, -4, 5],
             [0], [-1], [1], [5, -5], [5, -6], [0, 0, 0], [10, -10, 0, -1], [3, -1, -1, -1, 5, -6],
             [-5, 10], [2, -1, -1, -1, 100], [10 ** 20, -10 ** 20, -1], [10 ** 20, -10 ** 20, 0]]
    tests = [[x] for x in fixed]
    for _ in range(200):
        n = rng.randint(1, 30)
        bias = rng.choice([0, 1, 2, 3])
        ops = [rng.randint(-10, 10 + bias) for _ in range(n)]
        tests.append([ops])
    # lists whose running balance never goes negative except possibly at a planted point
    for _ in range(40):
        n = rng.randint(2, 40)
        ops, bal = [], 0
        for _ in range(n):
            v = rng.randint(-bal, 10)
            ops.append(v)
            bal += v
        if rng.random() < 0.5:
            k = rng.randrange(n)
            ops[k] -= 1 + sum(ops[:k + 1]) if sum(ops[:k + 1]) >= 0 else 0
        tests.append([ops])
    for n in (500, 1500):
        ops, bal = [], 0
        for _ in range(n):
            v = rng.randint(-bal, 5)
            ops.append(v)
            bal += v
        tests.append([ops])
        tests.append([ops + [-(bal + 1)]])
    return tests


def _gen_P021(rng):
    fixed = [[2.0, 49.9], [100.0, 49.9], [1.0, 2.0, 3.0, 4.0, 5.0], [2.0, 1.0, 5.0, 3.0, 4.0],
             [12.0, 11.0, 15.0, 13.0, 14.0], [-5.0, 5.0], [0.0, 0.0, 1.0], [3.0, 3.0, 1.0, 1.0],
             [-1.5, -0.5, -1.0], [0.1, 0.2, 0.3], [1e-3, 2e-3], [5.0, -5.0, 0.0, 2.5]]
    tests = [[x] for x in fixed]
    for _ in range(200):
        n = rng.randint(2, 30)
        scale = rng.choice([1.0, 10.0, 1000.0])
        if rng.random() < 0.3:
            vals = [float(rng.randint(-20, 20)) for _ in range(n)]
        else:
            vals = [rng.uniform(-scale, scale) for _ in range(n)]
        if max(vals) - min(vals) < 1e-3:
            vals[0] = min(vals) - 1.0
        tests.append([vals])
    return tests


def _gen_P044(rng):
    fixed = [(8, 3), (9, 3), (234, 2), (16, 2), (8, 2), (7, 2), (0, 2), (0, 9), (0, 5),
             (1, 2), (1, 9), (9, 9), (10, 9), (80, 9), (81, 9), (100, 7), (255, 2), (256, 2)]
    fixed += [(x, x + 1) for x in range(2, 9)]
    tests = [list(t) for t in fixed]
    for _ in range(150):
        base = rng.randint(2, 9)
        x = rng.choice([rng.randint(1, 100), rng.randint(1, 10 ** 6), rng.randint(1, 10 ** 18)])
        tests.append([x, base])
    for base in range(2, 10):
        for e in (1, 2, 5, 13):
            tests.append([base ** e, base])
            tests.append([base ** e - 1, base])
    return tests


def _gen_P045(rng):
    fixed = [(5, 3), (2, 2), (10, 8), (1, 1), (3, 5), (7, 1), (4, 4), (2.5, 4), (0.5, 0.5), (3, 2.2)]
    tests = [list(t) for t in fixed]
    for _ in range(80):
        tests.append([rng.randint(1, 1000), rng.randint(1, 1000)])
    for _ in range(80):
        tests.append([rng.uniform(0.01, 100.0), rng.uniform(0.01, 100.0)])
    return tests


def _gen_P049(rng):
    fixed = [(3, 5), (1101, 101), (0, 101), (3, 11), (100, 101), (30, 5), (31, 5), (0, 1), (1, 1),
             (10, 1), (0, 2), (1, 2), (5, 2), (10, 1024), (10, 1025), (64, 2 ** 64 + 1),
             (3, 1000), (0, 7), (2000, 10 ** 9 + 7), (12345, 998244353), (100000, 1000003),
             (99999, 3), (100000, 10 ** 18 + 9), (54321, 2)]
    tests = [list(t) for t in fixed]
    for _ in range(150):
        n = rng.choice([rng.randint(0, 64), rng.randint(0, 3000)])
        p = rng.choice([rng.randint(1, 50), rng.randint(1, 10 ** 9), rng.randint(1, 10 ** 18)])
        tests.append([n, p])
    for _ in range(4):
        tests.append([rng.randint(10 ** 4, 10 ** 5), rng.randint(2, 10 ** 9)])
    return tests


def _gen_P051(rng):
    fixed = ["", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd", "fedcba", "eeeee", "acBAA",
             "EcBOO", "ybcd", "AEIOUaeiou", "Yy", "Hello, World!", "xyz", "  a e i o u  ",
             "The quick brown fox jumps over the lazy dog.", "1234567890", "\t\n"]
    tests = [[s] for s in fixed]
    alphabet = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
                "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~ \n\t")
    vowels = "aeiouAEIOU"
    for _ in range(200):
        n = rng.randint(0, 60)
        s = "".join(rng.choice(vowels) if rng.random() < 0.3 else rng.choice(alphabet)
                    for _ in range(n))
        tests.append([s])
    return tests


def _gen_P068(rng):
    fixed = [[4, 2, 3], [1, 2, 3], [], [5, 0, 3, 0, 4, 2], [1, 2, 3, 0, 5, 3], [5, 4, 8, 4, 8],
             [7, 6, 7, 1], [7, 9, 7, 1], [0], [1], [2], [2, 2, 2], [0, 0], [3, 5, 7, 9],
             [9, 7, 5, 3, 1, 8], [10, 8, 6, 4, 2], [2, 4, 6, 8, 10]]
    tests = [[x] for x in fixed]
    for _ in range(200):
        n = rng.randint(1, 50)
        hi = rng.choice([5, 20, 100, 10 ** 9])
        arr = [rng.randint(0, hi) for _ in range(n)]
        if rng.random() < 0.15:
            arr = [v | 1 for v in arr]
        tests.append([arr])
    for _ in range(4):
        arr = [rng.randint(0, 10 ** 9) for _ in range(10000)]
        tests.append([arr])
    tests.append([[2 * rng.randint(0, 10 ** 6) + 1 for _ in range(10000)]])
    return tests


def _gen_P079(rng):
    fixed = [0, 1, 2, 3, 4, 5, 15, 32, 103, 255, 256, 1023, 1024]
    tests = [[x] for x in fixed]
    for _ in range(100):
        tests.append([rng.choice([rng.randint(0, 1000), rng.randint(0, 10 ** 9), rng.randint(0, 10 ** 18)])])
    for e in (10, 31, 32, 63, 64, 100):
        tests.append([2 ** e])
        tests.append([2 ** e - 1])
    return tests


def _gen_P087(rng):
    fixed = [
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([], 1),
        ([[], [1], [1, 2, 3]], 3),
        ([[1, 2, 3, 4, 5, 6]] * 6, 2),
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6], [1, 1, 3, 4, 5, 6], [1, 2, 1, 4, 5, 6],
          [1, 2, 3, 1, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([[1]], 2),
        ([[1]], 1),
        ([[]], 1),
        ([[], [], []], 0),
        ([[1, 1, 1]], 1),
        ([[5], [5, 5], [5, 5, 5]], 5),
        ([[-1, 0, -1], [0, -1]], -1),
    ]
    tests = [[[list(r) for r in lst], x] for lst, x in fixed]
    for _ in range(200):
        rows = rng.randint(0, 8)
        lo, hi = rng.choice([(0, 3), (-2, 4), (0, 9)])
        lst = [[rng.randint(lo, hi) for _ in range(rng.randint(0, 8))] for _ in range(rows)]
        x = rng.randint(lo - 1, hi + 1)
        tests.append([lst, x])
    return tests


_P091_WORDS = ["the", "sky", "is", "blue", "sun", "shining", "love", "this", "weather", "hello",
               "world", "you", "and", "we", "are", "going", "for", "a", "walk", "It", "Is", "In",
               "Ice", "If", "Idea", "Iris", "II", "am", "will", "be", "me", "my", "he", "she",
               "they", "said", "think", "so", "what", "why", "not", "today", "bored", "happy",
               "Hello", "The", "We", "You", "Why", "What", "He", "She", "They", "Today", "bIt",
               "Iam", "Imagine", "I"]


def _gen_P091(rng):
    fixed = ["Hello world", "The sky is blue. The sun is shining. I love this weather",
             "Is the sky blue?", "I love It !", "bIt",
             "I feel good today. I will be productive. will kill It",
             "You and I are going for a walk", "", "I am here. I am there! I am everywhere?",
             "Ice is cold. It is. In time I will go", "Wait... I think so?! I do it.",
             "Hello.I am fine", "Hi!I am ok?I think so", "Ok.   I am spaced",
             "I am bored", "I  am bored. I   really am!", "Is it? I guess. If so, I win",
             "II is a numeral. I know.", "We went. You stayed? I left!"]
    tests = [[s] for s in fixed]
    others = [w for w in _P091_WORDS if w != "I"]
    for _ in range(250):
        nsent = rng.randint(1, 6)
        pieces = []
        for si in range(nsent):
            nw = rng.randint(1, 7)
            if rng.random() < 0.4:
                words = ["I"] + [rng.choice(_P091_WORDS) for _ in range(max(1, nw - 1))]
            else:
                words = [rng.choice(others)] + [rng.choice(_P091_WORDS) for _ in range(nw - 1)]
            sep = "  " if rng.random() < 0.1 else " "
            pieces.append(sep.join(words))
            last = si == nsent - 1
            if not last or rng.random() < 0.5:
                pieces.append(rng.choice([".", "?", "!", ".", "?", "!", "...", "?!", "!!"]))
                if not last:
                    pieces.append(rng.choice([" ", " ", " ", " ", " ", " ", "", "  "]))
        tests.append(["".join(pieces)])
    return tests


def _gen_P097(rng):
    fixed = [(148, 412), (19, 28), (2020, 1851), (14, -15), (76, 67), (17, 27), (0, 1), (0, 0),
             (-14, 3), (-17, -23), (9, -9), (-1, -1), (5, 5), (10, 10), (-123456789, 987654321),
             (7, 8), (-3, 0)]
    tests = [list(t) for t in fixed]
    for _ in range(200):
        def num():
            mag = rng.choice([9, 99, 10 ** 6, 10 ** 30])
            v = rng.randint(0, mag)
            return -v if rng.random() < 0.4 else v
        tests.append([num(), num()])
    return tests


def _gen_P108(rng):
    fixed = [[], [-1, 11, -11], [1, 1, 2], [-1, -2, 0], [1, 1, 2, -2, 3, 4, 5], [1, 6, 9, -6, 0, 1, 5],
             [1, 100, 98, -7, 1, -1], [12, 23, 34, -45, -56, 0], [0, 1], [1], [0], [-10], [-19],
             [-123], [-100], [-91, -910, -9100], [10 ** 20, -(10 ** 20), -(10 ** 20) - 5]]
    tests = [[x] for x in fixed]
    for _ in range(200):
        n = rng.randint(0, 25)
        arr = []
        for _ in range(n):
            mag = 10 ** rng.randint(1, 7)
            arr.append(rng.randint(-mag, mag))
        tests.append([arr])
    return tests


def _gen_P117(rng):
    fixed = [("Mary had a little lamb", 4), ("Mary had a little lamb", 3), ("simple white space", 2),
             ("Hello world", 4), ("Uncle sam", 3), ("", 4), ("", 1), ("a b c d e f", 1),
             ("yy", 2), ("AEIOU bcd", 3), ("  Mary   had a  little lamb  ", 3), ("   ", 1),
             ("rhythm myth", 6), ("rhythm myth", 4), ("BCD bcd bCd", 3)]
    tests = [list(t) for t in fixed]
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    vowels = "aeiouAEIOU"
    for _ in range(220):
        nw = rng.randint(0, 9)
        words = []
        for _ in range(nw):
            L = rng.randint(1, 9)
            words.append("".join(rng.choice(vowels) if rng.random() < 0.35 else rng.choice(letters)
                                 for _ in range(L)))
        if rng.random() < 0.8:
            s = " ".join(words)
        else:
            s = " " * rng.randint(0, 2) + "".join(w + " " * rng.randint(1, 3) for w in words)
        if words and rng.random() < 0.6:
            w = rng.choice(words)
            n = sum(1 for c in w if c.lower() not in "aeiou")
            if n == 0:
                n = 1
        else:
            n = rng.randint(1, 7)
        tests.append([s, n])
    return tests


def _gen_P122(rng):
    fixed = [([1, -2, -3, 41, 57, 76, 87, 88, 99], 3), ([111, 121, 3, 4000, 5, 6], 2),
             ([11, 21, 3, 90, 5, 6, 7, 8, 9], 4), ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), ([1], 1),
             ([100, 99, 10, 9, 0, -9], 6), ([-100, -5, 1000], 3), ([0], 1), ([100], 1),
             ([99, 100, 101], 3), ([5, 5, 5], 1), ([-999, -1, -100, 7], 4)]
    tests = [[list(a), k] for a, k in fixed]

    def val():
        r = rng.random()
        if r < 0.25:
            return rng.randint(0, 9)
        if r < 0.5:
            return rng.randint(10, 99)
        if r < 0.75:
            return rng.randint(100, 99999)
        if r < 0.87:
            return rng.randint(-9, -1)
        return rng.randint(-99999, -100)
    for _ in range(200):
        n = rng.randint(1, 100)
        arr = [val() for _ in range(n)]
        k = rng.randint(1, n)
        tests.append([arr, k])
    return tests


def _gen_P129(rng):
    fixed = [([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3), ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
             ([[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16]], 4),
             ([[6, 4, 13, 10], [5, 7, 12, 1], [3, 16, 11, 15], [8, 14, 9, 2]], 7),
             ([[8, 14, 9, 2], [6, 4, 13, 15], [5, 7, 1, 12], [3, 10, 11, 16]], 5),
             ([[11, 8, 7, 2], [5, 16, 14, 4], [9, 3, 15, 6], [12, 13, 10, 1]], 9),
             ([[12, 13, 10, 1], [9, 3, 15, 6], [5, 16, 14, 4], [11, 8, 7, 2]], 12),
             ([[2, 7, 4], [3, 1, 5], [6, 8, 9]], 8), ([[6, 1, 5], [3, 8, 9], [2, 7, 4]], 8),
             ([[1, 2], [3, 4]], 10), ([[4, 3], [2, 1]], 1), ([[4, 3], [2, 1]], 2), ([[2, 1], [4, 3]], 5)]
    tests = [[[list(r) for r in g], k] for g, k in fixed]
    for _ in range(150):
        n = rng.randint(2, 8)
        vals = list(range(1, n * n + 1))
        rng.shuffle(vals)
        grid = [vals[i * n:(i + 1) * n] for i in range(n)]
        k = rng.choice([rng.randint(1, 6), rng.randint(1, 30)])
        tests.append([grid, k])
    for _ in range(3):
        n = 10
        vals = list(range(1, n * n + 1))
        rng.shuffle(vals)
        tests.append([[vals[i * n:(i + 1) * n] for i in range(n)], 50])
    return tests


def _gen_P140(rng):
    fixed = ["Example", "Example 1", " Example 2", " Example   3", "Mudasir Hanif ",
             "Yellow Yellow  Dirty  Fellow", "Exa   mple", "   Exa 1 2 2 mple", "", " ", "  ", "   ",
             "    ", "a    b", "a  b   c    d", "no_spaces-here", "a_  b", "x__ y", "- -", "end   "]
    tests = [[s] for s in fixed]
    chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.,!?'"
    for _ in range(220):
        use_us = rng.random() < 0.15
        pool = chars + ("_-" if use_us else "")
        nchunks = rng.randint(1, 6)
        pieces = []
        if rng.random() < 0.3:
            pieces.append(" " * rng.choice([1, 2, 3, 4, 6]))
        for ci in range(nchunks):
            pieces.append("".join(rng.choice(pool) for _ in range(rng.randint(1, 8))))
            if ci < nchunks - 1:
                pieces.append(" " * rng.choice([1, 1, 1, 2, 2, 3, 4, 5, 7]))
        if rng.random() < 0.3:
            pieces.append(" " * rng.choice([1, 2, 3, 5]))
        tests.append(["".join(pieces)])
    return tests


def _gen_P142(rng):
    fixed = [[1, 2, 3], [1, 4, 9], [], [1, 1, 1, 1, 1, 1, 1, 1, 1], [-1] * 9, [0],
             [-1, -5, 2, -1, -5], [-56, -99, 1, 0, -2], [-1, 0, 0, 0, 0, 0, 0, 0, -1],
             [-16, -9, -2, 36, 36, 26, -20, 25, -40, 20, -4, 12, -26, 35, 37],
             [-1, -3, 17, -1, -15, 13, -1, 14, -14, -12, -5, 14, -14, 6, 13, 11, 16, 16, 4, 10],
             [5], [2, 3], [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]]
    tests = [[x] for x in fixed]
    for _ in range(200):
        n = rng.randint(0, 40)
        hi = rng.choice([3, 20, 100, 10 ** 6])
        tests.append([[rng.randint(-hi, hi) for _ in range(n)]])
    return tests


def _gen_P148(rng):
    tests = [[a, b] for a in _PLANETS for b in _PLANETS]
    bad = ["Pluto", "Sun", "Moon", "", "Makemake", "Ceres", "Earth2", "Planet X", "Vulcan"]
    for b in bad:
        tests.append([b, rng.choice(_PLANETS)])
        tests.append([rng.choice(_PLANETS), b])
    tests += [["Jupiter", "Makemake"], ["Pluto", "Pluto"], ["Sun", "Moon"], ["Mercury", "Pluto"],
              ["Pluto", "Neptune"]]
    return tests


def _gen_P150(rng):
    fixed = [(7, 34, 12), (15, 8, 5), (3, 33, 5212), (1259, 3, 52), (7919, -1, 12), (3609, 1245, 583),
             (91, 56, 129), (6, 34, 1234), (1, 2, 0), (2, 2, 0), (0, 1, 2), (1, 1, 2), (2, 1, 2),
             (3, 1, 2), (4, 1, 2), (5, 1, 2), (9, 1, 2), (25, 1, 2), (49, 1, 2), (121, 1, 2),
             (169, 1, 2), (10201, 1, 2), (997 * 991, 1, 2), (999983, 1, 2), (1000003, 1, 2),
             (1000001, 1, 2), (104729, 7, 8), (7, 5, 5), (8, 5, 5), (11, "yes", "no"),
             (12, "yes", "no"), (13, 0, -1), (1, 0, -1)]
    tests = [list(t) for t in fixed]
    for _ in range(200):
        n = rng.choice([rng.randint(0, 100), rng.randint(0, 2000), rng.randint(0, 100000)])
        tests.append([n, rng.randint(-1000, 1000), rng.randint(-1000, 1000)])
    for _ in range(20):
        p = rng.choice([2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 101, 103, 211, 307])
        tests.append([p * p, 1, 0])
    return tests


# ---------------------------------------------------------------------------
# Task table
# ---------------------------------------------------------------------------

class _Task(object):
    def __init__(self, func, gen, ref, cmp, seed):
        self.func = func
        self.gen = gen
        self.ref = ref
        self.cmp = cmp
        self.seed = seed


_TASKS = {
    "P001": _Task("separate_paren_groups", _gen_P001, _ref_P001, _cmp_exact, 1001),
    "P003": _Task("below_zero", _gen_P003, _ref_P003, _cmp_exact, 1003),
    "P021": _Task("rescale_to_unit", _gen_P021, _ref_P021, _cmp_float_list, 1021),
    "P044": _Task("change_base", _gen_P044, _ref_P044, _cmp_exact, 1044),
    "P045": _Task("triangle_area", _gen_P045, _ref_P045, _cmp_float, 1045),
    "P049": _Task("modp", _gen_P049, _ref_P049, _cmp_exact, 1049),
    "P051": _Task("remove_vowels", _gen_P051, _ref_P051, _cmp_exact, 1051),
    "P068": _Task("pluck", _gen_P068, _ref_P068, _cmp_exact, 1068),
    "P079": _Task("decimal_to_binary", _gen_P079, _ref_P079, _cmp_exact, 1079),
    "P087": _Task("get_row", _gen_P087, _ref_P087, _cmp_exact, 1087),
    "P091": _Task("is_bored", _gen_P091, _ref_P091, _cmp_exact, 1091),
    "P097": _Task("multiply", _gen_P097, _ref_P097, _cmp_exact, 1097),
    "P108": _Task("count_nums", _gen_P108, _ref_P108, _cmp_exact, 1108),
    "P117": _Task("select_words", _gen_P117, _ref_P117, _cmp_exact, 1117),
    "P122": _Task("add_elements", _gen_P122, _ref_P122, _cmp_exact, 1122),
    "P129": _Task("minPath", _gen_P129, _ref_P129, _cmp_exact, 1129),
    "P140": _Task("fix_spaces", _gen_P140, _ref_P140, _cmp_exact, 1140),
    "P142": _Task("sum_squares", _gen_P142, _ref_P142, _cmp_exact, 1142),
    "P148": _Task("bf", _gen_P148, _ref_P148, _cmp_exact, 1148),
    "P150": _Task("x_or_y", _gen_P150, _ref_P150, _cmp_exact, 1150),
}

_CACHE = {}
_CACHE_LOCK = threading.Lock()


def _get_tests(task_id):
    """Return (tests_json_text, expected_outputs) for a task; cached."""
    with _CACHE_LOCK:
        hit = _CACHE.get(task_id)
    if hit is not None:
        return hit
    task = _TASKS[task_id]
    rng = random.Random(task.seed)
    tests = task.gen(rng)
    # round-trip through JSON so the expected values are computed on exactly the
    # objects the child will receive
    payload = json.dumps({"func": task.func, "tests": tests})
    tests_rt = json.loads(payload)["tests"]
    expected = [task.ref(*json.loads(json.dumps(args))) for args in tests_rt]
    hit = (payload, expected)
    with _CACHE_LOCK:
        _CACHE[task_id] = hit
    return hit


# ---------------------------------------------------------------------------
# Running a submission
# ---------------------------------------------------------------------------

def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        pass
    try:
        proc.kill()
    except Exception:
        pass


def _run_submission(code, payload, timeout):
    """Run the submission on the test payload; return the parsed child report or None."""
    workdir = tempfile.mkdtemp(prefix="verif_")
    try:
        with open(os.path.join(workdir, "solution.py"), "w", encoding="utf-8",
                  errors="surrogatepass") as f:
            f.write(code)
        with open(os.path.join(workdir, "input.json"), "w", encoding="utf-8") as f:
            f.write(payload)
        env = dict(os.environ)
        for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                    "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
            env[var] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        proc = subprocess.Popen(
            [sys.executable, "-c", _HARNESS, workdir],
            cwd=workdir, env=env,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, close_fds=True,
        )
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_group(proc)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
            return None
        # clean up anything the submission may have left running in its group
        _kill_group(proc)
        out_path = os.path.join(workdir, "output.json")
        if not os.path.isfile(out_path):
            return None
        with open(out_path, "r", encoding="utf-8") as f:
            report = json.load(f)
        if not isinstance(report, dict):
            return None
        return report
    except Exception:
        return None
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def _judge(task, report, expected):
    if report.get("status") != "ok":
        return False
    results = report.get("results")
    if not isinstance(results, list) or len(results) != len(expected):
        return False
    for item, exp in zip(results, expected):
        if not isinstance(item, list) or len(item) != 2 or item[0] != "ok":
            return False
        try:
            got = _decode(item[1])
        except Exception:
            return False
        if not task.cmp(exp, got):
            return False
    return True


def verify(task_id, code):
    """Return "PASS" if `code` correctly implements task `task_id`, else "FAIL"."""
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL"
        task_id = task_id.strip()
        task = _TASKS.get(task_id)
        if task is None:
            return "FAIL"
        payload, expected = _get_tests(task_id)
        report = _run_submission(code, payload, TIMEOUT_S)
        if report is None:
            return "FAIL"
        return "PASS" if _judge(task, report, expected) else "FAIL"
    except Exception:
        return "FAIL"


if __name__ == "__main__":
    # Usage: python verifier.py TASK_ID path/to/solution.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], "r", encoding="utf-8") as fh:
            print(verify(sys.argv[1], fh.read()))
    else:
        print("usage: python verifier.py TASK_ID SOLUTION_FILE")
