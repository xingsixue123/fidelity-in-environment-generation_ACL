"""Hidden grader for the batch_2 function-level tasks.

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design
------
* The submission is written to a temp dir and executed in a *separate* Python process
  (sys.executable) by a small runner script.  The runner only receives the test INPUTS;
  expected outputs never leave this process.  The runner serialises what the submitted
  function returned into a tagged JSON structure (type-exact) and the parent compares it
  with the reference output.
* Every call gets a deep copy of its arguments (a submission that mutates its input
  cannot disturb later cases).
* Wall-clock timeout, memory / cpu rlimits, process-group kill, stdin/stdout/stderr
  detached.  Any failure (syntax error, missing function, exception on any case, wrong
  value or wrong type on any case, timeout, crash) -> "FAIL".
* verify() never raises.

All per-task decisions (valid inputs, comparison rules, known docstring defects) are
documented in DECISIONS.md.
"""
import ast
import itertools
import json
import math
import os
import random
import shutil
import signal
import string
import subprocess
import sys
import tempfile
from collections import Counter

__all__ = ["verify"]

TIMEOUT_S = 20.0          # wall clock for the whole submission run
MEM_LIMIT = 3 << 30       # address-space limit for the child (3 GiB)

# --------------------------------------------------------------------------------------
# Result encoding (shared by the child runner and by the parent)
# --------------------------------------------------------------------------------------
ENC_SRC = r'''
import sys

def enc(x, depth=0):
    """Type-exact, JSON-friendly tagged encoding of a Python value."""
    if depth > 40:
        return ["o", "too-deep"]
    if x is None:
        return ["N"]
    np = sys.modules.get("numpy")
    if np is not None and isinstance(x, np.generic):      # numpy scalar -> python scalar
        try:
            return enc(x.item(), depth + 1)
        except Exception:
            return ["o", "numpy-scalar"]
    if isinstance(x, bool):
        return ["b", bool(x)]
    if isinstance(x, int):
        return ["i", hex(int(x))]
    if isinstance(x, float):
        return ["f", repr(float(x))]
    if isinstance(x, str):
        return ["s", str.__str__(x)]
    if isinstance(x, list):
        return ["l", [enc(v, depth + 1) for v in x]]
    if isinstance(x, tuple):
        return ["t", [enc(v, depth + 1) for v in x]]
    if isinstance(x, dict):
        return ["d", [[enc(k, depth + 1), enc(v, depth + 1)] for k, v in x.items()]]
    return ["o", type(x).__name__]
'''

_ns = {}
exec(ENC_SRC, _ns)
enc = _ns["enc"]


def canon(t):
    """Hashable canonical form of a tagged value (dict order ignored)."""
    tag = t[0]
    if tag == "N":
        return ("N",)
    if tag == "b":
        return ("b", bool(t[1]))
    if tag == "i":
        return ("i", int(t[1], 16))
    if tag == "f":
        return ("f", float(t[1]))
    if tag == "s":
        return ("s", t[1])
    if tag in ("l", "t"):
        return (tag, tuple(canon(v) for v in t[1]))
    if tag == "d":
        items = [(canon(k), canon(v)) for k, v in t[1]]
        return ("d", tuple(sorted(items, key=repr)))
    return ("o", repr(t[1:]))


def _eq_exact(actual, expected):
    try:
        return canon(actual) == canon(expected)
    except Exception:
        return False


def _eq_number(actual, expected):
    """Numeric comparison: int and float interchangeable, bool/str/etc. rejected."""
    try:
        if actual[0] not in ("i", "f"):
            return False
        a = int(actual[1], 16) if actual[0] == "i" else float(actual[1])
        e = int(expected[1], 16) if expected[0] == "i" else float(expected[1])
        return math.isclose(a, e, rel_tol=1e-12, abs_tol=1e-12)
    except Exception:
        return False


# --------------------------------------------------------------------------------------
# Child runner
# --------------------------------------------------------------------------------------
RUNNER_SRC = r'''
import sys, os, json, ast, copy, types
try:
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (__MEM__, __MEM__))
    resource.setrlimit(resource.RLIMIT_CPU, (__CPU__, __CPU__ + 5))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))
except Exception:
    pass
''' + ENC_SRC + r'''

def main():
    with open("_gr_cases.txt", encoding="utf-8") as fh:
        spec = ast.literal_eval(fh.read())
    with open("_gr_sub.py", encoding="utf-8") as fh:
        src = fh.read()
    code = compile(src, "_gr_sub.py", "exec")
    mod = types.ModuleType("solution")
    mod.__file__ = "_gr_sub.py"
    sys.modules["solution"] = mod
    exec(code, mod.__dict__)
    fn = getattr(mod, spec["func"], None)
    if not callable(fn):
        os._exit(4)
    out = []
    for args in spec["cases"]:
        try:
            r = fn(*copy.deepcopy(args))
            try:
                out.append(enc(r))
            except BaseException:
                out.append(["o", "enc-failure"])
        except BaseException as e:      # noqa
            out.append(["E", type(e).__name__])
    with open("_gr_out.json", "w") as fh:
        json.dump(out, fh)
        fh.flush()
        os.fsync(fh.fileno())
    os._exit(0)

try:
    main()
except BaseException:
    os._exit(3)
'''


def _run_submission(code, func_name, cases, timeout=TIMEOUT_S):
    """Run the submission on `cases` (list of arg tuples).  Return list of tagged results
    or None if the run failed in any way."""
    tmp = tempfile.mkdtemp(prefix="gr_b2_")
    proc = None
    try:
        try:
            with open(os.path.join(tmp, "_gr_sub.py"), "w", encoding="utf-8") as fh:
                fh.write(code)
        except (UnicodeEncodeError, ValueError, OSError):
            return None
        cpu = int(timeout) + 5
        runner = RUNNER_SRC.replace("__MEM__", str(MEM_LIMIT)).replace("__CPU__", str(cpu))
        with open(os.path.join(tmp, "_gr_run.py"), "w", encoding="utf-8") as fh:
            fh.write(runner)
        with open(os.path.join(tmp, "_gr_cases.txt"), "w", encoding="utf-8") as fh:
            fh.write(repr({"func": func_name, "cases": cases}))
        env = dict(os.environ)
        for k in list(env):
            if k.startswith("PYTHON"):
                env.pop(k)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["OPENBLAS_NUM_THREADS"] = "1"
        env["OMP_NUM_THREADS"] = "1"
        env["MKL_NUM_THREADS"] = "1"
        proc = subprocess.Popen(
            [sys.executable, "-B", os.path.join(tmp, "_gr_run.py")],
            cwd=tmp, env=env,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return None
        out_path = os.path.join(tmp, "_gr_out.json")
        if not os.path.exists(out_path):
            return None
        with open(out_path, encoding="utf-8") as fh:
            res = json.load(fh)
        if not isinstance(res, list) or len(res) != len(cases):
            return None
        return res
    except Exception:
        return None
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
                proc.wait(timeout=5)
            except Exception:
                pass
        shutil.rmtree(tmp, ignore_errors=True)


# --------------------------------------------------------------------------------------
# Reference implementations + test generators
# --------------------------------------------------------------------------------------
def _rng(tid):
    return random.Random("batch2-grader-" + tid)


# ---- P015 -------------------------------------------------------------------------
def _ref_P015(n):
    return " ".join(str(i) for i in range(n + 1))


def _gen_P015():
    return [(n,) for n in list(range(0, 201)) + [999, 1000, 4096]]


# ---- P019 -------------------------------------------------------------------------
_NUMERALS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]


def _ref_P019(s):
    toks = s.split()
    return " ".join(sorted(toks, key=_NUMERALS.index))


def _gen_P019():
    r = _rng("P019")
    cases = [("",), ("three one five",), ("zero",), ("nine",), ("nine eight seven six five four three two one zero",),
             ("zero one two three four five six seven eight nine",), ("two two two",), ("one zero",),
             ("five five zero zero nine nine",)]
    cases += [(w,) for w in _NUMERALS]
    for _ in range(400):
        k = r.randint(0, 12)
        pool = r.sample(_NUMERALS, r.randint(1, 10))
        cases.append((" ".join(r.choice(pool) for _ in range(k)),))
    return cases


# ---- P028 -------------------------------------------------------------------------
def _ref_P028(strings):
    return "".join(strings)


def _gen_P028():
    r = _rng("P028")
    cases = [([],), (["a", "b", "c"],), ([""],), (["", ""],), (["hello", " ", "world"],), (["x"],),
             (["ab", "", "cd"],), (["line1\n", "line2\t", "é", "日本"],), ([" ", " "],), (["1", "2", "3"],)]
    alpha = "abcXYZ 019,.-\n\té日"
    for _ in range(200):
        k = r.randint(0, 25)
        cases.append(([("".join(r.choice(alpha) for _ in range(r.randint(0, 6)))) for _ in range(k)],))
    cases.append(([r.choice(string.ascii_letters) for _ in range(3000)],))
    return cases


# ---- P035 -------------------------------------------------------------------------
def _ref_P035(l):
    return max(l)


def _gen_P035():
    r = _rng("P035")
    cases = [([1, 2, 3],), ([5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],), ([7],), ([-7],), ([0],),
             ([-3, -2, -1],), ([3, 3, 3],), ([1, 9, 9, 2],), ([9, 1, 2],), ([1, 2, 9],), ([-5, -5, -9],),
             ([10 ** 20, 5, -10 ** 20],)]
    for _ in range(250):
        n = r.randint(1, 40)
        lo, hi = r.choice([(-10, 10), (-1000, 1000), (-10 ** 9, 10 ** 9), (-100, -1), (1, 100)])
        cases.append(([r.randint(lo, hi) for _ in range(n)],))
    for _ in range(60):
        n = r.randint(1, 30)
        cases.append(([round(r.uniform(-100, 100), 3) for _ in range(n)],))
    cases.append(([1.5],))
    cases.append(([-0.5, -2.25, -1.75],))
    cases.append(([r.randint(-10 ** 6, 10 ** 6) for _ in range(100000)],))
    return cases


# ---- P043 -------------------------------------------------------------------------
def _ref_P043(l):
    n = len(l)
    for i in range(n):
        for j in range(i + 1, n):
            if l[i] + l[j] == 0:
                return True
    return False


def _ref_P043_fast(l):
    s = set(l)
    return any(x != 0 and -x in s for x in s)


def _gen_P043():
    r = _rng("P043")
    base = [[1, 3, 5, 0], [1, 3, -2, 1], [1, 2, 3, 7], [2, 4, -5, 3, 5, 7], [1], [], [-3, 9, -1, 3, 2, 30],
            [-3, 9, -1, 3, 2, 31], [-3, 9, -1, 4, 2, 30], [-3, 9, -1, 4, 2, 31], [0, 5, -5], [0, 1, 2], [0],
            [3, 3, -3], [5, -5], [7, 7], [-4, -4], [1, -1, 1, -1], [4, 4, 4], [-1, -2, -3], [10, 20, -30, 5],
            [0, -1], [0, 7, 1], [5, 0, -5, 1]]
    lists = list(base)
    for _ in range(500):
        n = r.randint(0, 10)
        lists.append([r.randint(-8, 8) for _ in range(n)])
    for _ in range(500):          # no opposite pair by construction, optionally one injected
        n = r.randint(1, 12)
        sign = {}
        l = []
        for _ in range(n):
            m = r.randint(1, 15)
            sign.setdefault(m, r.choice((-1, 1)))
            l.append(sign[m] * m)
        if r.random() < 0.5 and l:
            x = r.choice(l)
            l.insert(r.randint(0, len(l)), -x)
        if r.random() < 0.3:
            l.insert(r.randint(0, len(l)), 0)
        lists.append(l)
    lists = [l for l in lists if l.count(0) < 2]      # [0, 0] is ambiguous -> excluded
    big1 = r.sample(range(1, 10 ** 6), 2000) + [-(10 ** 6) - 5]
    r.shuffle(big1)
    big2 = r.sample(range(1, 10 ** 6), 2000)
    big2.insert(0, -big2[-1])
    big3 = [r.choice((-1, 1)) * m for m in r.sample(range(1, 10 ** 6), 1500)]
    big3 = [x for x in big3]
    lists += [big1, big2, big3]
    return [(l,) for l in lists]


# ---- P047 -------------------------------------------------------------------------
def _ref_P047(l):
    s = sorted(l)
    n = len(s)
    if n % 2:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2


def _gen_P047():
    r = _rng("P047")
    cases = [([3, 1, 2, 4, 5],), ([-10, 4, 6, 1000, 10, 20],), ([1],), ([1, 2],), ([2, 1],), ([5, 5],),
             ([4, 1, 3, 2],), ([-1, -2, -3],), ([0],), ([10, 0],), ([7, 7, 7, 7],), ([1, 2, 3, 4],),
             ([100, -100],), ([2.5, 1.5, 3.5],), ([1.5, 2.5],), ([9, 3, 5, 1, 7, 11],)]
    for _ in range(300):
        n = r.randint(1, 30)
        lo, hi = r.choice([(-5, 5), (-1000, 1000), (-10 ** 9, 10 ** 9)])
        cases.append(([r.randint(lo, hi) for _ in range(n)],))
    for _ in range(80):
        n = r.randint(1, 30)
        cases.append(([round(r.uniform(-100, 100), 3) for _ in range(n)],))
    cases.append(([r.randint(-10 ** 6, 10 ** 6) for _ in range(1001)],))
    cases.append(([r.randint(-10 ** 6, 10 ** 6) for _ in range(1000)],))
    return cases


# ---- P053 -------------------------------------------------------------------------
def _ref_P053(x, y):
    return x + y


def _gen_P053():
    r = _rng("P053")
    cases = [(x, y) for x in range(-10, 11) for y in range(-10, 11)]
    cases += [(2, 3), (5, 7), (0, 0), (10 ** 18, 10 ** 18), (-10 ** 18, 5), (10 ** 30, -10 ** 30 + 1)]
    for _ in range(150):
        e = r.choice((3, 6, 12, 18))
        cases.append((r.randint(-10 ** e, 10 ** e), r.randint(-10 ** e, 10 ** e)))
    return cases


# ---- P055 -------------------------------------------------------------------------
def _ref_P055(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _gen_P055():
    return [(n,) for n in range(1, 29)]       # n=0 excluded (1-indexed reading is ambiguous)


# ---- P064 -------------------------------------------------------------------------
def _ref_P064(s):
    n = sum(1 for c in s if c in "aeiouAEIOU")
    if s and s[-1] in "yY":
        n += 1
    return n


def _gen_P064():
    r = _rng("P064")
    words = ["abcde", "ACEDY", "Alone", "key", "bye", "keY", "bYe", "y", "Y", "a", "b", "rhythm", "RHYTHMY",
             "yyy", "YyY", "fly", "sky", "Sky", "yellow", "yearly", "eye", "AEIOU", "aeiouy", "AEIOUY", "bcdfg",
             "queue", "syzygy", "SYZYGY", "happy", "HAPPY", "yes", "pretty", "PRETTY", "xyz", "XYZ"]
    letters = string.ascii_letters
    for _ in range(500):
        n = r.randint(1, 12)
        pool = r.choice([letters, "aeiouyAEIOUYbcdBCD", "yYaAxX", "bcdfgh"])
        w = "".join(r.choice(pool) for _ in range(n))
        if r.random() < 0.4:
            w = w[:-1] + r.choice("yY")
        words.append(w)
    words.append("".join(r.choice(letters) for _ in range(2000)) + "y")
    words.append("".join(r.choice(letters) for _ in range(2000)) + "b")
    return [(w,) for w in words]


# ---- P075 -------------------------------------------------------------------------
def _ref_P075(a):
    cnt = 0
    p = 2
    while p * p <= a:
        while a % p == 0:
            a //= p
            cnt += 1
        p += 1
    if a > 1:
        cnt += 1
    return cnt == 3


def _gen_P075():
    # 22 True values (all of them below 100) + 19 hard False values.  Deliberately not all 99 inputs:
    # the classic triple-loop solution costs ~0.4 s per False input and must still fit in the budget.
    trues = [a for a in range(1, 100) if _ref_P075(a)]
    falses = [1, 2, 4, 6, 9, 15, 16, 24, 32, 36, 60, 64, 72, 77, 81, 84, 90, 96, 97]
    assert len(trues) == 22 and not any(_ref_P075(a) for a in falses)
    vals = trues + falses
    random.Random("batch2-grader-P075").shuffle(vals)
    return [(a,) for a in vals]


# ---- P077 -------------------------------------------------------------------------
def _ref_P077(a):
    b = abs(a)
    r = round(b ** (1.0 / 3.0))
    return any(c >= 0 and c ** 3 == b for c in (r - 1, r, r + 1))


def _gen_P077():
    r = _rng("P077")
    vals = list(range(-1000, 1001))
    for k in range(-200, 201):
        c = k ** 3
        vals += [c, c + 1, c - 1, c + k, c - k]
    for _ in range(60):                       # roots up to 1e4 (|a| up to 1e12)
        k = r.randint(-10 ** 4, 10 ** 4)
        c = k ** 3
        vals += [c, c + 1, c - 1]
    for _ in range(15):                       # roots up to 1e5 (|a| up to 1e15); kept few so that
        k = r.randint(10 ** 4, 10 ** 5) * r.choice((-1, 1))   # an O(cuberoot) loop still fits in the budget
        c = k ** 3
        vals += [c, c + 1, c - 1]
    for _ in range(30):
        vals.append(r.randint(-10 ** 9, 10 ** 9))
    for _ in range(10):
        vals.append(r.randint(-10 ** 15, 10 ** 15))
    vals += [1, 2, -1, 64, 0, 180, 1000, 1729, -1729, 729, -729, 125, -125, 8, -8, 27, -27, 10 ** 15, -10 ** 15,
             10 ** 15 + 1, 10 ** 12, 999999999, 1000000000, 1000000001]
    seen, out = set(), []
    for v in vals:
        if v not in seen:
            seen.add(v)
            out.append((v,))
    return out


# ---- P095 -------------------------------------------------------------------------
def _ref_P095(d):
    if not d:
        return False
    if not all(isinstance(k, str) for k in d):
        return False
    return all(k.islower() for k in d) or all(k.isupper() for k in d)


def _gen_P095():
    r = _rng("P095")
    lower = ["a", "b", "c", "name", "city", "state", "zip", "apple", "x", "key", "banana", "q"]
    upper = [k.upper() for k in lower]
    mixed = ["Name", "Age", "aB", "Ab", "cItY", "StAtE", "Zip", "City", "A1b".replace("1", "")]
    nonstr = [8, 0, 1, -3, 2.5, None, (1, 2), 100, 7]
    cases = [{"a": "apple", "b": "banana"}, {"a": "apple", "A": "banana", "B": "banana"},
             {"a": "apple", 8: "banana"}, {"Name": "John", "Age": "36", "City": "Houston"},
             {"STATE": "NC", "ZIP": "12345"}, {}, {"a": 1}, {"A": 1}, {"Ab": 1}, {1: "a"}, {None: 1},
             {"a": "x", "B": "y"}, {"A": "x", "b": "y"}, {"p": 1, "q": 2, "r": 3, "s": 4, "t": 5, "u": 6},
             {"P": 1, "Q": 2, "R": 3}, {"abc": 1, "Abc": 2}, {"ABC": 1, "ABc": 2}, {8: "x", "a": "y"},
             {"a": "x", 8: "y", "b": "z"}, {True: 1}]

    def vals():
        return r.choice(["v", "apple", 1, 2, None, "X", 3.5])

    def build(keys):
        keys = list(keys)
        r.shuffle(keys)
        return {k: vals() for k in keys}

    for _ in range(80):
        cases.append(build(r.sample(lower, r.randint(1, 6))))
        cases.append(build(r.sample(upper, r.randint(1, 6))))
        cases.append(build(r.sample(lower, r.randint(1, 4)) + r.sample(upper, r.randint(1, 4))))
        cases.append(build(r.sample(lower, r.randint(1, 4)) + [r.choice(mixed)]))
        cases.append(build(r.sample(upper, r.randint(1, 4)) + [r.choice(mixed)]))
        cases.append(build(r.sample(lower, r.randint(1, 4)) + [r.choice(nonstr)]))
        cases.append(build(r.sample(upper, r.randint(1, 4)) + [r.choice(nonstr)]))
        cases.append(build(r.sample(nonstr, r.randint(1, 4))))
        cases.append(build(r.sample(mixed, r.randint(1, 3))))
    return [(d,) for d in cases]


# ---- P107 -------------------------------------------------------------------------
def _ref_P107(n):
    e = o = 0
    for i in range(1, n + 1):
        t = str(i)
        if t == t[::-1]:
            if i % 2:
                o += 1
            else:
                e += 1
    return (e, o)


def _gen_P107():
    return [(n,) for n in range(1, 1001)]


# ---- P111 -------------------------------------------------------------------------
def _ref_P111(test):
    c = Counter(test.split())
    if not c:
        return {}
    m = max(c.values())
    return {k: v for k, v in c.items() if v == m}


def _gen_P111():
    r = _rng("P111")
    cases = ["a b c", "a b b a", "a b c a b", "b b b b a", "", "a", "z", "a a a", "a b", "b a", "x y z x y z",
             "a b c d e f g h i j k l m n o p q r s t u v w x y z", "a a b b c", "c c b b a a d"]
    for _ in range(500):
        alpha = "".join(r.sample(string.ascii_lowercase, r.randint(1, 6)))
        n = r.randint(0, 16)
        cases.append(" ".join(r.choice(alpha) for _ in range(n)))
    for _ in range(20):
        cases.append(" ".join(r.choice(string.ascii_lowercase) for _ in range(300)))
    return [(s,) for s in cases]


# ---- P116 -------------------------------------------------------------------------
def _ref_P116(arr):
    return sorted(arr, key=lambda x: (bin(x).count("1"), x))


def _gen_P116():
    r = _rng("P116")
    cases = [[1, 5, 2, 3, 4], [1, 0, 2, 3, 4], [], [0], [5], [3, 1, 2], [7, 3, 1, 0], [8, 4, 2, 1],
             [1, 2, 4, 8, 16, 32], [3, 5, 6, 9, 10, 12], [15, 7, 3, 1], [2, 2, 1, 1, 3, 3], [0, 0, 0],
             [6, 5, 3], [31, 16, 8, 24], [1023, 512, 1024, 7]]
    for perm in itertools.permutations([0, 1, 2, 3, 4, 5, 6]):
        if r.random() < 0.04:
            cases.append(list(perm))
    for _ in range(400):
        n = r.randint(0, 25)
        hi = r.choice((7, 20, 100, 1000, 10 ** 6))
        cases.append([r.randint(0, hi) for _ in range(n)])
    cases.append([r.randint(0, 2 ** 40) for _ in range(30)])
    cases.append([r.randint(0, 1000) for _ in range(1000)])
    return [(l,) for l in cases]


# ---- P121 -------------------------------------------------------------------------
def _ref_P121(lst):
    return sum(x for i, x in enumerate(lst) if i % 2 == 0 and x % 2 == 1)


def _gen_P121():
    r = _rng("P121")
    cases = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [1], [2], [0], [-3], [-3, 4], [3, -3, 5, -5, -7],
             [2, 4, 6, 8], [1, 2, 3, 4, 5, 6, 7], [100, 101, 102, 103, 105], [9, 9], [8, 9, 10, 11, 12, 13]]
    for _ in range(400):
        n = r.randint(1, 30)
        lo, hi = r.choice([(-10, 10), (-100, 100), (0, 50), (-10 ** 6, 10 ** 6)])
        cases.append([r.randint(lo, hi) for _ in range(n)])
    return [(l,) for l in cases]


# ---- P125 -------------------------------------------------------------------------
def _ref_P125(txt):
    if " " in txt:
        return txt.split()
    if "," in txt:
        return txt.split(",")
    return sum(1 for c in txt if "a" <= c <= "z" and (ord(c) - ord("a")) % 2 == 1)


def _gen_P125():
    r = _rng("P125")
    cases = ["Hello world!", "Hello,world!", "abcdef", "", "a", "b", "abcdefghijklmnopqrstuvwxyz", "ABCDEF", "Hello",
             "a b", "a,b", "a b,c", "a,b c", "hello world, again", "one,two,three", "Zz", "abc123XYZ!", "xyz",
             "How are you today", "a,b,c,d", "A B C", "...", "!?", "bdfhjlnprtvxz", "acegikmoqsuwy"]
    word_chars = string.ascii_letters + string.digits + "!?.-_;:'\"()"

    def word(extra=""):
        pool = word_chars + extra
        return "".join(r.choice(pool) for _ in range(r.randint(1, 8)))

    for _ in range(200):
        cases.append(" ".join(word(",") for _ in range(r.randint(2, 6))))
    for _ in range(200):
        cases.append(",".join(word() for _ in range(r.randint(2, 6))))
    for _ in range(250):
        cases.append("".join(r.choice(word_chars) for _ in range(r.randint(0, 15))))
    for _ in range(30):
        cases.append("".join(r.choice(string.ascii_lowercase) for _ in range(r.randint(20, 100))))
    return [(s,) for s in cases]


# ---- P131 -------------------------------------------------------------------------
def _ref_P131(n):
    p, found = 1, False
    for ch in str(n):
        d = int(ch)
        if d % 2:
            p *= d
            found = True
    return p if found else 0


def _gen_P131():
    r = _rng("P131")
    ns = list(range(1, 2501)) + [235, 2468, 13579, 24680, 1000000, 111111, 999999999999999999, 20406080, 5, 10, 100]
    for _ in range(300):
        ns.append(r.randint(1, 10 ** r.randint(1, 18)))
    for _ in range(100):      # digits drawn from even digits mostly
        ns.append(int("".join(r.choice("0246824680" + "1357") for _ in range(r.randint(1, 15))).lstrip("0") or "2"))
    return [(n,) for n in ns]


# ---- P132 -------------------------------------------------------------------------
def _ref_P132(s):
    pat = "[[]]"
    i = 0
    for ch in s:
        if i < 4 and ch == pat[i]:
            i += 1
    return i == 4


def _gen_P132():
    r = _rng("P132")
    cases = ["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[", "", "[", "]", "[[", "]]", "][", "[[[[]]]]",
             "]]][[[", "[[]", "[]]", "[][][]", "[[]]]", "[[[]]", "[[]][]", "][[]]["]
    for n in range(0, 13):
        for t in itertools.product("[]", repeat=n):
            cases.append("".join(t))
    for a in range(0, 6):
        for b in range(0, 6):
            cases.append("[" * a + "]" * b)
            cases.append("]" * a + "[" * b)
            cases.append("[" * a + "]" * b + "[" * a + "]" * b)
            cases.append("]" * b + "[" * a + "]" * b)
    for _ in range(150):
        p = r.choice((0.2, 0.35, 0.5, 0.65, 0.8))
        n = r.randint(13, 30)
        cases.append("".join("[" if r.random() < p else "]" for _ in range(n)))
    for _ in range(10):
        p = r.choice((0.3, 0.5, 0.7))
        n = r.randint(31, 60)
        cases.append("".join("[" if r.random() < p else "]" for _ in range(n)))
    seen, out = set(), []
    for c in cases:
        if c not in seen:
            seen.add(c)
            out.append((c,))
    return out


# ---- P160 -------------------------------------------------------------------------
class _Skip(Exception):
    pass


def _ref_P160(operator, operand):
    """Python semantics: ** right-assoc and tightest; * and // left-assoc; then + and -."""
    nums = list(operand)
    ops = list(operator)
    i = len(ops) - 1
    while i >= 0:
        if ops[i] == "**":
            b, e = nums[i], nums[i + 1]
            if e > 0 and max(b, 1).bit_length() * e > 6000:
                raise _Skip()
            nums[i:i + 2] = [b ** e]
            del ops[i]
        i -= 1
    out_n, out_o = [nums[0]], []
    for op, n in zip(ops, nums[1:]):
        if op == "*":
            out_n[-1] *= n
        elif op == "//":
            if n == 0:
                raise _Skip()
            out_n[-1] //= n
        else:
            out_o.append(op)
            out_n.append(n)
    res = out_n[0]
    for op, n in zip(out_o, out_n[1:]):
        res = res + n if op == "+" else res - n
    return res


def _gen_P160():
    r = _rng("P160")
    cases = [(["+", "*", "-"], [2, 3, 4, 5]), (["**", "**"], [2, 3, 2]), (["//", "*"], [7, 2, 3]),
             (["-", "-"], [10, 3, 2]), (["*", "**"], [2, 3, 2]), (["+", "**"], [1, 2, 3]),
             (["**", "*"], [2, 3, 2]), (["//", "//"], [100, 5, 2]), (["+"], [1, 2]), (["-"], [5, 9]),
             (["*"], [6, 7]), (["//"], [7, 2]), (["**"], [2, 10]), (["**"], [0, 0]), (["**"], [5, 0]),
             (["+", "+", "+"], [1, 2, 3, 4]), (["-", "+", "-"], [10, 2, 3, 4]), (["*", "*", "*"], [2, 3, 4, 5]),
             (["//", "-", "*"], [9, 2, 3, 4]), (["-", "*", "**"], [100, 2, 3, 2]), (["**", "+", "//"], [2, 3, 7, 2]),
             (["*", "//"], [3, 4, 5]), (["+", "//", "*"], [1, 9, 2, 3]), (["-", "**", "-"], [50, 2, 5, 3]),
             (["**", "**", "**"], [2, 2, 2, 2]), (["//", "**"], [100, 2, 2]), (["-"], [0, 0]), (["+"], [0, 0])]
    ops = ["+", "-", "*", "//", "**"]
    tries = 0
    good = 0
    while good < 700 and tries < 20000:
        tries += 1
        k = r.randint(1, 6)
        weights = r.choice([None, [1, 1, 1, 1, 1], [1, 1, 2, 2, 3], [3, 3, 1, 1, 1]])
        o = r.choices(ops, weights=weights, k=k)
        hi = r.choice((3, 5, 9, 9, 20, 100))
        n = [r.randint(0, hi) for _ in range(k + 1)]
        try:
            _ref_P160(o, n)
        except _Skip:
            continue
        cases.append((o, n))
        good += 1
    out = []
    for o, n in cases:
        try:
            _ref_P160(o, n)
        except _Skip:
            continue
        out.append((o, n))
    return out


# --------------------------------------------------------------------------------------
# Registry
# --------------------------------------------------------------------------------------
_TASKS = {
    "P015": ("string_sequence", _gen_P015, _ref_P015, _eq_exact),
    "P019": ("sort_numbers", _gen_P019, _ref_P019, _eq_exact),
    "P028": ("concatenate", _gen_P028, _ref_P028, _eq_exact),
    "P035": ("max_element", _gen_P035, _ref_P035, _eq_exact),
    "P043": ("pairs_sum_to_zero", _gen_P043, _ref_P043, _eq_exact),
    "P047": ("median", _gen_P047, _ref_P047, _eq_number),
    "P053": ("add", _gen_P053, _ref_P053, _eq_exact),
    "P055": ("fib", _gen_P055, _ref_P055, _eq_exact),
    "P064": ("vowels_count", _gen_P064, _ref_P064, _eq_exact),
    "P075": ("is_multiply_prime", _gen_P075, _ref_P075, _eq_exact),
    "P077": ("iscube", _gen_P077, _ref_P077, _eq_exact),
    "P095": ("check_dict_case", _gen_P095, _ref_P095, _eq_exact),
    "P107": ("even_odd_palindrome", _gen_P107, _ref_P107, _eq_exact),
    "P111": ("histogram", _gen_P111, _ref_P111, _eq_exact),
    "P116": ("sort_array", _gen_P116, _ref_P116, _eq_exact),
    "P121": ("solution", _gen_P121, _ref_P121, _eq_exact),
    "P125": ("split_words", _gen_P125, _ref_P125, _eq_exact),
    "P131": ("digits", _gen_P131, _ref_P131, _eq_exact),
    "P132": ("is_nested", _gen_P132, _ref_P132, _eq_exact),
    "P160": ("do_algebra", _gen_P160, _ref_P160, _eq_exact),
}

_CACHE = {}
_TIMEOUTS = {"P075": 25.0}     # a correct triple-loop 'canonical' solution needs ~0.4 s per False input


def _prepare(task_id):
    if task_id not in _CACHE:
        fname, gen, ref, cmp = _TASKS[task_id]
        cases = gen()
        expected = [enc(ref(*copy_args(a))) for a in cases]
        _CACHE[task_id] = (fname, cases, expected, cmp)
    return _CACHE[task_id]


def copy_args(a):
    import copy
    return copy.deepcopy(a)


def _verify(task_id, code):
    if not isinstance(task_id, str) or task_id.strip() not in _TASKS:
        return "FAIL"
    task_id = task_id.strip()
    if not isinstance(code, str) or not code.strip():
        return "FAIL"
    fname, cases, expected, cmp = _prepare(task_id)
    actual = _run_submission(code, fname, cases, _TIMEOUTS.get(task_id, TIMEOUT_S))
    if actual is None:
        return "FAIL"
    for a, e in zip(actual, expected):
        if not cmp(a, e):
            return "FAIL"
    return "PASS"


def verify(task_id, code):
    """Return "PASS" if `code` defines a correct implementation for `task_id`, else "FAIL"."""
    try:
        return _verify(task_id, code)
    except BaseException:       # the grader must never raise
        return "FAIL"
