"""Hidden grader for function-level tasks, batch 2.

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

How it works
------------
* For every task there is a reference implementation and a deterministic test-case
  generator (seeded ``random.Random``) living in this file.  Expected answers are
  computed in the grader process and never written to disk / given to the submission.
* The submission is written to a fresh temporary directory and run in a separate
  interpreter (``sys.executable``) with a wall-clock timeout, resource limits, a new
  session (process group is killed afterwards), stdin/stdout/stderr -> /dev/null.
  The child only *evaluates* the inputs and reports the raw outputs through a tagged
  JSON file (type-preserving: bool/int/float/str/list/tuple/dict/None).  It never sees
  the expected values.
* The grader process compares outputs with task specific, type-aware comparators.
* Anything unexpected (syntax error, missing function, exception on any input,
  timeout, malformed output, internal grader error) => "FAIL".

See DECISIONS.md for the per-task decisions (valid inputs, comparison, time limits).
"""

import copy
import json
import math
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile

# --------------------------------------------------------------------------------------
# Type-preserving codec (shared verbatim between grader and child process)
# --------------------------------------------------------------------------------------

_CODEC_SRC = r'''
def enc(v):
    if v is None:
        return ["n"]
    if isinstance(v, bool):
        return ["b", bool(v)]
    if isinstance(v, int):
        return ["i", hex(int(v))]
    if isinstance(v, float):
        return ["f", repr(float(v))]
    if isinstance(v, str):
        return ["s", str.__str__(v)]
    if isinstance(v, (bytes, bytearray)):
        return ["y", bytes(v).hex()]
    if isinstance(v, tuple):
        return ["t", [enc(x) for x in v]]
    if isinstance(v, list):
        return ["l", [enc(x) for x in v]]
    if isinstance(v, dict):
        return ["d", [[enc(k), enc(x)] for k, x in v.items()]]
    tp = type(v)
    if getattr(tp, "__module__", "") == "numpy" and hasattr(v, "item") and getattr(v, "shape", None) == ():
        return enc(v.item())          # numpy scalar -> python scalar
    return ["o", getattr(tp, "__name__", "?")]


class _Other(object):
    def __eq__(self, other):
        return False
    __hash__ = object.__hash__


def dec(x):
    t = x[0]
    if t == "n":
        return None
    if t == "b":
        return bool(x[1])
    if t == "i":
        return int(x[1], 16)
    if t == "f":
        return float(x[1])
    if t == "s":
        return x[1]
    if t == "y":
        return bytes.fromhex(x[1])
    if t == "t":
        return tuple(dec(e) for e in x[1])
    if t == "l":
        return [dec(e) for e in x[1]]
    if t == "d":
        return {dec(k): dec(v) for k, v in x[1]}
    return _Other()
'''

_ns = {}
exec(_CODEC_SRC, _ns)
enc = _ns["enc"]
dec = _ns["dec"]
_Other = _ns["_Other"]

# --------------------------------------------------------------------------------------
# Child process harness
# --------------------------------------------------------------------------------------

_HARNESS_BODY = r'''

import os, sys, json

def _main():
    here = os.path.dirname(os.path.abspath(__file__))
    out_path = os.path.join(here, "_results.json")
    _dumps = json.dumps
    _loads = json.loads
    try:
        import resource
        mem = 4 << 30
        resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
        cpu = int(sys.argv[1])
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
        resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except Exception:
        pass
    try:
        sys.set_int_max_str_digits(0)
    except Exception:
        pass
    sys.setrecursionlimit(3000)

    with open(os.path.join(here, "_cases.json"), "r", encoding="utf-8") as fh:
        spec = _loads(fh.read())
    with open(os.path.join(here, "_submission_code.py"), "r", encoding="utf-8", errors="surrogatepass") as fh:
        code = fh.read()
    func_name = spec["func"]
    cases = spec["cases"]

    def finish(payload):
        data = _dumps(payload)
        fd = os.open(out_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        view = memoryview(data.encode("utf-8", "surrogatepass"))
        while len(view):
            n = os.write(fd, view)
            view = view[n:]
        os.close(fd)
        os._exit(0)

    sink = open(os.devnull, "w")
    sys.stdout = sink
    sys.stderr = sink

    g = {"__name__": "submission", "__file__": "submission.py", "__builtins__": __builtins__}
    try:
        exec(compile(code, "submission.py", "exec"), g)
    except BaseException as e:
        finish({"ok": False, "why": "load: " + type(e).__name__})
    fn = g.get(func_name)
    if not callable(fn):
        finish({"ok": False, "why": "function missing"})

    outs = []
    for args in cases:
        try:
            a = [dec(x) for x in args]
            r = fn(*a)
            outs.append(enc(r))
        except BaseException as e:
            finish({"ok": False, "why": "raised %s at case %d" % (type(e).__name__, len(outs)), "n": len(outs)})
    finish({"ok": True, "outs": outs})

_main()
'''

_HARNESS_SRC = _CODEC_SRC + _HARNESS_BODY


def _run_child(func, cases, code, timeout):
    """Run the submission on `cases` (encoded arg lists). Returns decoded outputs, or None on any failure."""
    try:
        tmp = tempfile.mkdtemp(prefix="grade_")
    except Exception:
        tmp = tempfile.mkdtemp(prefix="grade_", dir=os.path.dirname(os.path.abspath(__file__)))
    proc = None
    try:
        with open(os.path.join(tmp, "_harness.py"), "w", encoding="utf-8") as fh:
            fh.write(_HARNESS_SRC)
        with open(os.path.join(tmp, "_submission_code.py"), "w", encoding="utf-8", errors="surrogatepass") as fh:
            fh.write(code)
        with open(os.path.join(tmp, "_cases.json"), "w", encoding="utf-8") as fh:
            json.dump({"func": func, "cases": cases}, fh)
        env = dict(os.environ)
        for k in ("PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONBREAKPOINT", "PYTHONOPTIMIZE", "PYTHONWARNINGS"):
            env.pop(k, None)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
            env[k] = "1"
        devnull = open(os.devnull, "r+b")
        try:
            proc = subprocess.Popen(
                [sys.executable or "python3", "-B", os.path.join(tmp, "_harness.py"), str(int(timeout) + 2)],
                stdin=devnull, stdout=devnull, stderr=devnull,
                cwd=tmp, env=env, start_new_session=True,
            )
        finally:
            devnull.close()
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return None
        res_path = os.path.join(tmp, "_results.json")
        if not os.path.exists(res_path):
            return None
        with open(res_path, "r", encoding="utf-8", errors="surrogatepass") as fh:
            payload = json.loads(fh.read())
        if not isinstance(payload, dict) or payload.get("ok") is not True:
            return None
        outs = payload["outs"]
        if not isinstance(outs, list) or len(outs) != len(cases):
            return None
        return [dec(o) for o in outs]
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
# Comparators
# --------------------------------------------------------------------------------------

def strict_eq(a, b):
    """Type-aware equality: bool != int, int != float, list != tuple (recursively)."""
    if type(a) is not type(b):
        return False
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(strict_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        if len(a) != len(b):
            return False
        for k, v in a.items():
            if k not in b or not strict_eq(v, b[k]):
                return False
        return True
    if isinstance(a, float):
        return a == b or (a != a and b != b)
    return a == b


def num_close(exp, got):
    """Numeric result (int or float, not bool) equal up to float rounding."""
    if isinstance(got, bool) or not isinstance(got, (int, float)):
        return False
    try:
        return math.isclose(float(got), float(exp), rel_tol=1e-9, abs_tol=1e-9)
    except (OverflowError, ValueError):
        return False


# --------------------------------------------------------------------------------------
# Reference implementations and case generators
# --------------------------------------------------------------------------------------

# ---- P015 -----------------------------------------------------------------------------
def ref_P015(n):
    return " ".join(str(i) for i in range(n + 1))


def gen_P015(rng):
    ns = list(range(0, 31)) + [49, 50, 99, 100, 101, 250, 500, 999]
    ns += [rng.randint(31, 600) for _ in range(10)]
    return [(n,) for n in ns]


# ---- P019 -----------------------------------------------------------------------------
_NUMS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]


def ref_P019(s):
    return " ".join(sorted(s.split(" ") if s else [], key=_NUMS.index))


def gen_P019(rng):
    cs = ["three one five", "", "zero", "nine", "one", "two one", "one two", "one one one", "five zero five zero",
          "nine eight seven six five four three two one zero", "zero one two three four five six seven eight nine",
          "four four three three", "seven six", "six seven", "eight zero", "two zero nine"]
    cs += [w for w in _NUMS]
    for _ in range(150):
        k = rng.randint(1, 15)
        cs.append(" ".join(rng.choice(_NUMS) for _ in range(k)))
    for _ in range(15):
        k = rng.randint(30, 80)
        cs.append(" ".join(rng.choice(_NUMS) for _ in range(k)))
    return [(c,) for c in cs]


# ---- P028 -----------------------------------------------------------------------------
def ref_P028(strings):
    return "".join(strings)


def gen_P028(rng):
    cs = [[], [""], ["a"], ["a", "b", "c"], ["", "x", ""], ["hello", " ", "world"], ["b", "a"], ["é", "日本"],
          ["line1\n", "line2\n"], ["1", "2", "3"], ["", "", ""], ["abc", "", "def"], ["ab", "cd", "ef", "gh"],
          ["x"] * 50, ["tab\t", "sep"]]
    alpha = "abcdefghijklmnopqrstuvwxyz ABC,.-_0123456789"
    for _ in range(60):
        k = rng.randint(0, 12)
        cs.append(["".join(rng.choice(alpha) for _ in range(rng.randint(0, 6))) for _ in range(k)])
    cs.append([rng.choice(alpha) for _ in range(500)])
    cs.append(["".join(rng.choice(alpha) for _ in range(rng.randint(0, 10))) for _ in range(300)])
    return [(c,) for c in cs]


# ---- P035 -----------------------------------------------------------------------------
def ref_P035(l):
    return max(l)


def gen_P035(rng):
    cs = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10], [7], [-7], [0], [-5, -3, -9, -1, -8], [3, 3, 3],
          [1, 2, 3, 3], [10, 2, 3], [1, 9], [9, 1], [-1, -1, -2], [10 ** 30, 5, -10 ** 30], [-10 ** 20, -10 ** 25],
          [1.5, 2.5, 0.5], [-1.5, -0.5, -2.5], [1, 2.5, 2], [-3, -2.75], [0, -1, -2], [-1, 0, -2],
          [100, 99, 98, 97], [97, 98, 99, 100], [0.0, -0.5], [2.25]]
    for _ in range(120):
        size = rng.choice([1, 2, 3, 4, 5, 8, 10, 25, 50])
        lo, hi = rng.choice([(-100, 100), (-1000, -1), (1, 1000), (-10 ** 6, 10 ** 6), (-5, 5)])
        cs.append([rng.randint(lo, hi) for _ in range(size)])
    for _ in range(25):
        size = rng.randint(1, 12)
        cs.append([round(rng.uniform(-50, 50), 3) for _ in range(size)])
    for _ in range(15):
        size = rng.randint(2, 12)
        cs.append([rng.randint(-50, 50) if rng.random() < 0.5 else rng.randint(-50, 50) + 0.5 for _ in range(size)])
    for size in (300, 700):
        cs.append([rng.randint(-10 ** 9, 10 ** 9) for _ in range(size)])
        cs.append([-rng.randint(1, 10 ** 9) for _ in range(size)])
    return [(c,) for c in cs]


# ---- P043 -----------------------------------------------------------------------------
def ref_P043(l):
    n = len(l)
    for i in range(n):
        for j in range(i + 1, n):
            if l[i] + l[j] == 0:
                return True
    return False


def gen_P043(rng):
    cs = [[1, 3, 5, 0], [1, 3, -2, 1], [1, 2, 3, 7], [2, 4, -5, 3, 5, 7], [1], [-3, 9, -1, 3, 2, 30],
          [-3, 9, -1, 3, 2, 31], [-3, 9, -1, 4, 2, 30], [-3, 9, -1, 4, 2, 31],
          [], [0], [0, 0], [0, 1], [1, 0], [0, 0, 0], [5, -5], [-5, 5], [5, 5], [-5, -5], [3, 3, -3], [4], [-4],
          [1, -1], [1, 1, 1], [7, 0, 7], [0, 7, 7, 0], [2, 2, 2, -2], [10, 20, 30, -30], [-30, 10, 20, 30],
          [1, 2, 3, 4, 5, -6], [1, 2, 3, 4, 5, -5], [100, -100, 50], [10 ** 12, -10 ** 12], [10 ** 12, 10 ** 12],
          [1, 2, 3, 4, -1], [-1, 2, 3, 4, 1]]
    for _ in range(250):
        size = rng.randint(0, 8)
        cs.append([rng.randint(-6, 6) for _ in range(size)])
    for _ in range(40):
        size = rng.randint(2, 40)
        cs.append([rng.randint(-100, 100) for _ in range(size)])
    for _ in range(25):  # no pair: single sign per absolute value (and at most one zero)
        size = rng.randint(1, 40)
        absvals = rng.sample(range(1, 200), size)
        lst = [a if rng.random() < 0.5 else -a for a in absvals]
        if rng.random() < 0.3:
            lst.append(0)
        if rng.random() < 0.5:  # duplicates of the same sign: still no pair
            lst += [rng.choice(lst) for _ in range(rng.randint(1, 5))]
        rng.shuffle(lst)
        cs.append(lst)
    for _ in range(15):  # exactly one pair, placed anywhere (often at the ends)
        size = rng.randint(2, 40)
        absvals = rng.sample(range(1, 500), size)
        lst = [a if rng.random() < 0.5 else -a for a in absvals]
        k = rng.choice(lst)
        lst.append(-k)
        if rng.random() < 0.5:
            rng.shuffle(lst)
        cs.append(lst)
    cs.append([rng.randint(1, 10 ** 6) for _ in range(1000)])
    cs.append([-rng.randint(1, 10 ** 6) for _ in range(1000)])
    big = [rng.randint(1, 10 ** 6) for _ in range(999)] + [-5]
    big[0] = 5
    cs.append(big)
    return [(c,) for c in cs]


# ---- P047 -----------------------------------------------------------------------------
def ref_P047(l):
    s = sorted(l)
    n = len(s)
    if n % 2 == 1:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2.0


def gen_P047(rng):
    cs = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1], [1, 2], [2, 1], [5, 5], [1, 3], [1, 2, 3, 4], [4, 3, 2, 1],
          [0], [0, 0], [-1, -2], [-3, 7], [7, -3, 0], [1, 1, 1, 2], [2, 1, 1, 1], [9, 1, 5], [100, 1, 2, 3, 4, 200],
          [5, 4, 3, 2, 1], [1.5, 2.5], [0.1, 0.2, 0.3], [10, 20, 30, 40, 50, 60, 70, 80], [-5, -1, -3],
          [1, 2, 2, 3, 3, 3], [8, 7, 7, 8]]
    for _ in range(150):
        size = rng.randint(1, 30)
        lo, hi = rng.choice([(-100, 100), (-10 ** 4, 10 ** 4), (0, 10), (-3, 3)])
        cs.append([rng.randint(lo, hi) for _ in range(size)])
    for _ in range(30):
        size = rng.randint(1, 20)
        cs.append([round(rng.uniform(-100, 100), 2) for _ in range(size)])
    for _ in range(10):
        size = rng.randint(2, 12)
        cs.append([rng.randint(-20, 20) if rng.random() < 0.5 else round(rng.uniform(-20, 20), 1) for _ in range(size)])
    for size in (301, 500, 999, 1000):
        cs.append([rng.randint(-10 ** 6, 10 ** 6) for _ in range(size)])
    return [(c,) for c in cs]


# ---- P053 -----------------------------------------------------------------------------
def ref_P053(x, y):
    return x + y


def gen_P053(rng):
    cs = [(2, 3), (5, 7), (0, 0), (0, 1), (1, 0), (7, 5), (-1, 1), (1, -1), (-5, -7), (-3, 10), (10, -3),
          (10 ** 20, 1), (-10 ** 18, 10 ** 18), (123456789, 987654321), (2 ** 63, 2 ** 63), (-2 ** 63, -1), (1000, 1000)]
    cs += [(rng.randint(0, 1000), rng.randint(0, 1000)) for _ in range(40)]
    cs += [(rng.randint(-1000, 1000), rng.randint(-1000, 1000)) for _ in range(40)]
    cs += [(rng.randint(-10 ** 9, 10 ** 9), rng.randint(-10 ** 9, 10 ** 9)) for _ in range(15)]
    return cs


# ---- P055 -----------------------------------------------------------------------------
def ref_P055(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def gen_P055(rng):
    return [(n,) for n in list(range(0, 31)) + [30, 29, 28, 27]]


# ---- P064 -----------------------------------------------------------------------------
def ref_P064(s):
    return sum(1 for c in s if c in "aeiouAEIOU") + (1 if s and s[-1] in "yY" else 0)


def gen_P064(rng):
    cs = ["abcde", "ACEDY", "key", "bye", "keY", "bYe", "y", "Y", "yy", "yyy", "Yay", "happy", "rhythm", "sky", "fly",
          "AEIOU", "aeiou", "aeiouy", "AEIOUY", "bcdfg", "syzygy", "yellow", "Yesterday", "beauty", "queue", "a", "e",
          "i", "o", "u", "b", "Z", "xyz", "xyY", "yx", "ayb", "Apple", "BANANA", "rhythmY", "Rhythm", "mY", "my",
          "eye", "EYE", "EYe", "yEy", "bcdy", "bcdY", "Ybcd", "abcdefghijklmnopqrstuvwxyz",
          "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "quiet", "hymn", "pry", "PRY", "Pry", "cwm", "queueing", "onomatopoeia"]
    letters = "abcdefghijklmnopqrstuvwxyz"
    for _ in range(300):
        k = rng.randint(1, 12)
        w = "".join(rng.choice(letters) for _ in range(k))
        if rng.random() < 0.4:
            w = "".join(c.upper() if rng.random() < 0.4 else c for c in w)
        if rng.random() < 0.25:
            w = w[:-1] + rng.choice("yY")
        cs.append(w)
    return [(c,) for c in cs]


# ---- P075 -----------------------------------------------------------------------------
def ref_P075(a):
    n = a
    cnt = 0
    p = 2
    while p * p <= n:
        while n % p == 0:
            n //= p
            cnt += 1
        p += 1
    if n > 1:
        cnt += 1
    return cnt == 3


def gen_P075(rng):
    return [(a,) for a in range(1, 100)]


# ---- P077 -----------------------------------------------------------------------------
def ref_P077(a):
    b = abs(a)
    lo, hi = 0, 1
    while hi ** 3 < b:
        hi *= 2
    while lo < hi:
        mid = (lo + hi) // 2
        if mid ** 3 < b:
            lo = mid + 1
        else:
            hi = mid
    return lo ** 3 == b


def gen_P077(rng):
    vals = list(range(-300, 301))
    for k in list(range(-100, 101)) + [1000, -1000, 12345, -12345, 99999, 10 ** 5, 10 ** 6, 999999, 123457, -10 ** 6]:
        for d in (0, 1, -1, 2, -2):
            vals.append(k ** 3 + d)
    vals += [1728, 1729, 4096, 4097, 3375, 9261, 10 ** 9, 10 ** 9 + 1, 10 ** 12, 10 ** 12 - 1, -10 ** 9, -(10 ** 9) - 1]
    vals += [rng.randint(-10 ** 6, 10 ** 6) for _ in range(40)]
    seen, out = set(), []
    for v in vals:
        if v not in seen:
            seen.add(v)
            out.append((v,))
    return out


# ---- P095 -----------------------------------------------------------------------------
def ref_P095(d):
    if len(d) == 0:
        return False
    if all(isinstance(k, str) and k.islower() for k in d):
        return True
    if all(isinstance(k, str) and k.isupper() for k in d):
        return True
    return False


def gen_P095(rng):
    cs = [{"a": "apple", "b": "banana"},
          {"a": "apple", "A": "banana", "B": "banana"},
          {"a": "apple", 8: "banana"},
          {"Name": "John", "Age": "36", "City": "Houston"},
          {"STATE": "NC", "ZIP": "12345"},
          {"p": "pineapple", "b": "banana"},
          {"p": "pineapple", "A": "banana", "B": "banana"},
          {"p": "pineapple", 5: "banana", "a": "apple"},
          {"fruit": "Orange", "taste": "Sweet"},
          {},
          {"a": 1}, {"A": 1}, {"Ab": 1}, {"aB": 1}, {"abc": 1, "DEF": 2}, {"ABC": 1, "def": 2},
          {1: 1}, {1: "a", 2: "b"}, {None: 1}, {1.5: "x"}, {("a",): 1}, {b"a": 1}, {True: 1},
          {"a": 1, "b": 2, "c": 3}, {"A": 1, "B": 2, "C": 3},
          {"a": 1, "b": 2, "c": 3, "D": 4}, {"A": 1, "B": 2, "c": 3}, {"a": 1, "b": 2, "C": 3},
          {"A": 1, "B": 2, "C": 3, "d": 4}, {"a": 1, "b": 2, "c": 3, 4: 5}, {"a": 1, "b": 2, "c": 3, None: 5},
          {"A": 1, "B": 2, 3: 4}, {"a": 1, "B": 2}, {"A": 1, "b": 2},
          {"a1": 1, "b2": 2}, {"A1": 1, "B2": 2}, {"a1": 1, "B2": 2}, {"first name": 1, "last name": 2},
          {"FIRST NAME": 1, "LAST NAME": 2}, {"First name": 1, "last name": 2}, {"x_y": 1, "z_w": 2},
          {"X_Y": 1, "Z_W": 2}, {"x_Y": 1}, {"a": "APPLE", "b": "BANANA"}, {"A": "apple", "B": "banana"},
          {"a": 1, "b": 2, "c": 3, "d": 4, "e": 5, "f": 6, "g": 7, "H": 8},
          {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6, "G": 7, "h": 8},
          {"a": 1, "b": 2, "c": 3, "d": 4, "e": 5, "f": 6, "g": 7, "h": 8},
          {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6, "G": 7, "H": 8},
          {"abc": 1, "def": 2, 7: 3}, {7: "a", "abc": 1}, {"a": 1, ("b",): 2}]
    pool_l = ["a", "b", "key", "name", "x1", "zz", "first name", "q_r"]
    pool_u = ["A", "B", "KEY", "NAME", "X1", "ZZ", "FIRST NAME", "Q_R"]
    pool_m = ["Ab", "aB", "Key", "NAMe", "Zz"]
    pool_o = [1, 2.5, None, (1, 2), b"k", False]
    for _ in range(120):
        d = {}
        mode = rng.choice(["l", "u", "l", "u", "mixed", "other"])
        k = rng.randint(1, 7)
        for _ in range(k):
            if mode == "l":
                key = rng.choice(pool_l)
            elif mode == "u":
                key = rng.choice(pool_u)
            elif mode == "mixed":
                key = rng.choice(pool_l + pool_u + pool_m)
            else:
                key = rng.choice(pool_l + pool_u + pool_o)
            d[key] = rng.randint(0, 9)
        cs.append(d)
    return [(c,) for c in cs]


# ---- P107 -----------------------------------------------------------------------------
def ref_P107(n):
    e = o = 0
    for i in range(1, n + 1):
        s = str(i)
        if s == s[::-1]:
            if i % 2 == 0:
                e += 1
            else:
                o += 1
    return (e, o)


def gen_P107(rng):
    return [(n,) for n in range(1, 1001)]


# ---- P111 -----------------------------------------------------------------------------
def ref_P111(test):
    cnt = {}
    for w in test.split(" "):
        if w:
            cnt[w] = cnt.get(w, 0) + 1
    if not cnt:
        return {}
    m = max(cnt.values())
    return {k: v for k, v in cnt.items() if v == m}


def gen_P111(rng):
    cs = ["a b c", "a b b a", "a b c a b", "b b b b a", "", "a", "a a a", "z y x", "r t g", "a b c d g", "b a",
          "a a b", "a b b", "c c c b b a", "x y z x y z", "m", "m m", "q w e r t y u i o p",
          "a b c d e f g h i j k l m n o p q r s t u v w x y z",
          "a a a a a b b b b b c c c c c", "a b a b a b c", "z z y y x x w", "k j j k k"]
    letters = "abcdefghijklmnopqrstuvwxyz"
    for _ in range(250):
        alpha = rng.sample(letters, rng.randint(1, 6))
        k = rng.randint(1, 25)
        cs.append(" ".join(rng.choice(alpha) for _ in range(k)))
    for _ in range(20):
        k = rng.randint(30, 120)
        alpha = rng.sample(letters, rng.randint(2, 26))
        cs.append(" ".join(rng.choice(alpha) for _ in range(k)))
    return [(c,) for c in cs]


# ---- P116 -----------------------------------------------------------------------------
def ref_P116(arr):
    return sorted(arr, key=lambda x: (bin(x).count("1"), x))


def gen_P116(rng):
    cs = [[1, 5, 2, 3, 4], [1, 0, 2, 3, 4], [], [0], [1], [2], [3], [3, 2, 1], [0, 0], [5, 5, 3, 3], [7, 3, 1, 0],
          [8, 4, 2, 1], [1, 2, 4, 8, 16], [15, 7, 3, 1], [6, 5, 3], [10, 12, 9, 6, 3], [1000, 999, 1023, 1024],
          list(range(0, 33)), list(range(32, -1, -1)), [2 ** 40, 2 ** 40 - 1, 3], [255, 256, 257, 254]]
    for _ in range(150):
        size = rng.randint(1, 20)
        hi = rng.choice([5, 16, 100, 1000, 10 ** 6])
        cs.append([rng.randint(0, hi) for _ in range(size)])
    for _ in range(10):
        cs.append([rng.randint(0, 10 ** 9) for _ in range(rng.randint(50, 200))])
    cs.append(rng.sample(range(0, 1000), 300))
    return [(c,) for c in cs]


# ---- P121 -----------------------------------------------------------------------------
def ref_P121(lst):
    return sum(x for i, x in enumerate(lst) if i % 2 == 0 and x % 2 == 1)


def gen_P121(rng):
    cs = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [5, 9], [2, 3, 4], [1], [2], [0], [-3], [-4], [-3, 4, -5],
          [3, -3], [-1, -1, -1], [2, 2, 2, 2], [1, 1, 1, 1, 1, 1], [9, 8, 7, 6, 5, 4, 3, 2, 1], [0, 1, 0, 1, 0, 1],
          [11, 0, 13, 0, 15], [1, 2], [2, 1], [100, 101, 102, 103, 104], [7, 2, 8, 2, 9],
          [-2, 5, -7, 8, -9, 10], [2 ** 40 + 1, 5, 2 ** 40 + 3]]
    for _ in range(200):
        size = rng.randint(1, 15)
        lo, hi = rng.choice([(0, 10), (-10, 10), (-1000, 1000), (0, 100)])
        cs.append([rng.randint(lo, hi) for _ in range(size)])
    for _ in range(5):
        cs.append([rng.randint(-10 ** 6, 10 ** 6) for _ in range(rng.randint(100, 800))])
    return [(c,) for c in cs]


# ---- P125 -----------------------------------------------------------------------------
_ODD_LETTERS = set("bdfhjlnprtvxz")


def ref_P125(txt):
    if " " in txt:
        return txt.split(" ")
    if "," in txt:
        return txt.split(",")
    return sum(1 for c in txt if c in _ODD_LETTERS)


def gen_P125(rng):
    cs = ["Hello world!", "Hello,world!", "abcdef", "Hello world,!", "Hello,Hello,world !", "aaabb", "aaaBb", "",
          "a b", "a,b", "a", "b", "z", "A", "HELLO", "one two three", "x y z w", "abc,def", "a,b,c", "Hello,Hello,world",
          "bdfhjlnprtvxz", "acegikmoqsuwy", "abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "Hello!",
          "123", "b2d", "ab-cd", "?!", "hello", "world", "a b,c d", "a,b c", "Hello, world", "x,y z,w", "1 2 3", "1,2,3",
          "one,two", "word", "Word", "WORD", "wOrD", "!!bb!!", "zzzz", "yyyy", "a.b", "a;b c", "abc def,ghi jkl",
          "q r s", "pneumonoultramicroscopicsilicovolcanoconiosis", "The quick brown fox", "The,quick,brown,fox"]
    lower = "abcdefghijklmnopqrstuvwxyz"
    chars = lower + lower.upper() + "0123456789!?.;:-_"
    for _ in range(80):  # whitespace-separated words (single spaces), commas may appear inside words
        nw = rng.randint(2, 6)
        words = []
        for _ in range(nw):
            w = "".join(rng.choice(chars + ("," if rng.random() < 0.4 else "")) for _ in range(rng.randint(1, 7)))
            words.append(w)
        cs.append(" ".join(words))
    for _ in range(60):  # comma separated, no spaces, no empty fields
        nw = rng.randint(2, 6)
        words = ["".join(rng.choice(chars) for _ in range(rng.randint(1, 7))) for _ in range(nw)]
        cs.append(",".join(words))
    for _ in range(100):  # neither -> count
        cs.append("".join(rng.choice(chars) for _ in range(rng.randint(0, 20))))
    for _ in range(30):
        cs.append("".join(rng.choice(lower) for _ in range(rng.randint(1, 40))))
    return [(c,) for c in cs]


# ---- P131 -----------------------------------------------------------------------------
def ref_P131(n):
    prod = 1
    found = False
    for ch in str(n):
        d = int(ch)
        if d % 2 == 1:
            prod *= d
            found = True
    return prod if found else 0


def gen_P131(rng):
    ns = list(range(1, 1501)) + [235, 2468, 24680, 13579, 97531, 111111, 222222, 20406080, 1000000, 1000001, 999999999,
                                 123456789, 2 ** 40, 10 ** 18, 10 ** 18 + 1, 99999999999999999, 357, 705, 5005, 4004,
                                 50, 500, 3000, 3002, 30003, 7, 9, 8, 6]
    ns += [rng.randint(1, 10 ** 18) for _ in range(60)]
    ns += [rng.randint(1, 10 ** 6) for _ in range(60)]
    seen, out = set(), []
    for n in ns:
        if n not in seen:
            seen.add(n)
            out.append((n,))
    return out


# ---- P132 -----------------------------------------------------------------------------
def ref_P132(s):
    pat = "[[]]"
    j = 0
    for ch in s:
        if j < 4 and ch == pat[j]:
            j += 1
    return j == 4


def gen_P132(rng):
    cs = ["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[", "", "[", "]", "[[", "]]", "][", "[[[]]]", "[[]", "[]]",
          "]]][[[", "[[[[]]]]", "[]][[]", "[][][]", "[[]][]", "[]][]", "]][[[]]", "[[]]]]", "[[[[", "]]]]", "[[]]][[",
          "[][[]]", "[[]][]", "[[][]", "[[]][", "[]]]][[]", "[[][][]]", "[][][][][]", "[]" * 20, "[" * 10 + "]" * 10,
          "[" * 30, "]" * 30, "]" * 30 + "[" * 30, "[" * 30 + "]" * 30, "[]" * 30 + "[[]]", "][" * 25, "[[]" + "]" * 30,
          "[" * 30 + "]" * 1, "[" * 2 + "]" * 1 + "[" * 20 + "]", "[]" + "[" * 5 + "]" * 5 + "[]"]
    for ln in range(1, 11):  # exhaustive up to length 10
        for m in range(2 ** ln):
            cs.append("".join("[" if (m >> i) & 1 else "]" for i in range(ln)))
    for _ in range(300):
        ln = rng.randint(11, 60)
        p = rng.choice([0.3, 0.5, 0.7])
        cs.append("".join("[" if rng.random() < p else "]" for _ in range(ln)))
    for _ in range(40):  # long, mostly "unnested" patterns with a possible late nest
        k = rng.randint(1, 20)
        s = "[]" * k
        if rng.random() < 0.5:
            pos = rng.randint(0, len(s))
            s = s[:pos] + "[[" + s[pos:] + "]]" if rng.random() < 0.3 else s[:pos] + "[]" + s[pos:]
        cs.append(s)
    seen, out = set(), []
    for c in cs:
        if c not in seen:
            seen.add(c)
            out.append((c,))
    return out


# ---- P160 -----------------------------------------------------------------------------
class _Big(Exception):
    pass


def ref_P160(operator, operand):
    vals = list(operand)
    ops = list(operator)
    i = len(ops) - 1
    while i >= 0:  # ** is right associative and binds tightest
        if ops[i] == "**":
            b, e = vals[i], vals[i + 1]
            if e > 400 or (b > 1 and e * b.bit_length() > 4000):
                raise _Big()
            vals[i:i + 2] = [b ** e]
            del ops[i]
        i -= 1
    v2, o2 = [vals[0]], []
    for op, v in zip(ops, vals[1:]):
        if op == "*":
            v2[-1] = v2[-1] * v
        elif op == "//":
            if v == 0:
                raise ZeroDivisionError()
            v2[-1] = v2[-1] // v
        else:
            o2.append(op)
            v2.append(v)
    res = v2[0]
    for op, v in zip(o2, v2[1:]):
        res = res + v if op == "+" else res - v
    return res


def gen_P160(rng):
    cs = [(["+", "*", "-"], [2, 3, 4, 5]), (["+"], [1, 2]), (["-"], [3, 5]), (["*"], [4, 5]), (["//"], [7, 2]),
          (["**"], [2, 3]), (["-", "*"], [10, 2, 3]), (["*", "+"], [2, 3, 4]), (["+", "*"], [2, 3, 4]),
          (["**", "**"], [2, 3, 2]), (["*", "**"], [2, 3, 2]), (["**", "*"], [2, 3, 2]), (["//", "*"], [7, 2, 3]),
          (["*", "//"], [7, 2, 3]), (["-", "-"], [10, 3, 2]), (["//", "//"], [100, 5, 2]), (["-", "**"], [10, 2, 3]),
          (["**", "-"], [2, 3, 1]), (["//", "**"], [100, 2, 2]), (["+", "//"], [1, 7, 2]), (["**"], [0, 0]),
          (["**"], [5, 0]), (["**"], [0, 5]), (["//"], [0, 5]), (["**", "**"], [2, 2, 3]),
          (["**", "**", "**"], [2, 2, 2, 2]), (["+", "-", "*", "//", "**"], [2, 9, 5, 4, 3, 2]),
          (["-", "+"], [1, 5, 2]), (["//", "+", "*"], [20, 3, 4, 5]), (["*", "*", "*"], [1, 2, 3, 4]),
          (["+", "+", "+"], [0, 0, 0, 0]), (["-", "**", "+"], [5, 2, 3, 1]), (["**", "//"], [3, 3, 2]),
          (["//", "-"], [9, 2, 10]), (["+", "**", "**"], [1, 2, 2, 3]), (["*", "-", "//"], [3, 4, 20, 6]),
          (["-"], [0, 0]), (["-", "-", "-"], [100, 1, 2, 3]), (["//"], [5, 5]), (["//"], [5, 6]), (["**"], [10, 3]),
          (["+", "*", "-", "//"], [100, 20, 30, 40, 7])]
    ops_all = ["+", "-", "*", "//", "**"]
    tries = 0
    target = 300
    while len(cs) < 40 + target and tries < 20000:
        tries += 1
        k = rng.randint(2, 9)
        small = rng.random() < 0.5
        hi = 9 if small else rng.choice([20, 100, 1000])
        nums = [rng.randint(0, hi) for _ in range(k)]
        ops = []
        chain = 0
        for i in range(k - 1):
            op = rng.choice(ops_all)
            if op == "**":
                if chain >= 2:
                    op = rng.choice(["+", "-", "*", "//"])
                else:
                    chain += 1
                    nums[i + 1] = min(nums[i + 1], 6)
                    nums[i] = min(nums[i], 12)
            if op != "**":
                chain = 0
            if op == "//" and nums[i + 1] == 0:
                nums[i + 1] = rng.randint(1, max(1, hi))
            ops.append(op)
        try:
            if ref_P160(ops, nums).bit_length() > 3000:
                continue
        except Exception:
            continue
        cs.append((ops, nums))
    return [(o, n) for o, n in cs]


# --------------------------------------------------------------------------------------
# Task table
# --------------------------------------------------------------------------------------

def _cmp_strict(exp, got):
    return strict_eq(exp, got)


def _cmp_num(exp, got):
    return num_close(exp, got)


TASKS = {
    "P015": dict(func="string_sequence", gen=gen_P015, ref=ref_P015, cmp=_cmp_strict),
    "P019": dict(func="sort_numbers", gen=gen_P019, ref=ref_P019, cmp=_cmp_strict),
    "P028": dict(func="concatenate", gen=gen_P028, ref=ref_P028, cmp=_cmp_strict),
    "P035": dict(func="max_element", gen=gen_P035, ref=ref_P035, cmp=_cmp_strict),
    "P043": dict(func="pairs_sum_to_zero", gen=gen_P043, ref=ref_P043, cmp=_cmp_strict),
    "P047": dict(func="median", gen=gen_P047, ref=ref_P047, cmp=_cmp_num),
    "P053": dict(func="add", gen=gen_P053, ref=ref_P053, cmp=_cmp_strict),
    "P055": dict(func="fib", gen=gen_P055, ref=ref_P055, cmp=_cmp_strict, timeout=12),
    "P064": dict(func="vowels_count", gen=gen_P064, ref=ref_P064, cmp=_cmp_strict),
    "P075": dict(func="is_multiply_prime", gen=gen_P075, ref=ref_P075, cmp=_cmp_strict),
    "P077": dict(func="iscube", gen=gen_P077, ref=ref_P077, cmp=_cmp_strict),
    "P095": dict(func="check_dict_case", gen=gen_P095, ref=ref_P095, cmp=_cmp_strict),
    "P107": dict(func="even_odd_palindrome", gen=gen_P107, ref=ref_P107, cmp=_cmp_strict),
    "P111": dict(func="histogram", gen=gen_P111, ref=ref_P111, cmp=_cmp_strict),
    "P116": dict(func="sort_array", gen=gen_P116, ref=ref_P116, cmp=_cmp_strict),
    "P121": dict(func="solution", gen=gen_P121, ref=ref_P121, cmp=_cmp_strict),
    "P125": dict(func="split_words", gen=gen_P125, ref=ref_P125, cmp=_cmp_strict),
    "P131": dict(func="digits", gen=gen_P131, ref=ref_P131, cmp=_cmp_strict),
    "P132": dict(func="is_nested", gen=gen_P132, ref=ref_P132, cmp=_cmp_strict),
    "P160": dict(func="do_algebra", gen=gen_P160, ref=ref_P160, cmp=_cmp_strict),
}

_DEFAULT_TIMEOUT = 10


def build_cases(task_id):
    """Return (arg tuples, expected outputs) for a task (deterministic)."""
    spec = TASKS[task_id]
    rng = random.Random("batch2-grader-v1-" + task_id)
    cases = spec["gen"](rng)
    expected = [spec["ref"](*copy.deepcopy(c)) for c in cases]
    return cases, expected


def _verify(task_id, code):
    if task_id not in TASKS or not isinstance(code, str):
        return "FAIL"
    spec = TASKS[task_id]
    cases, expected = build_cases(task_id)
    enc_cases = [[enc(a) for a in c] for c in cases]
    outs = _run_child(spec["func"], enc_cases, code, spec.get("timeout", _DEFAULT_TIMEOUT))
    if outs is None or len(outs) != len(expected):
        return "FAIL"
    cmp = spec["cmp"]
    for e, g in zip(expected, outs):
        if not cmp(e, g):
            return "FAIL"
    return "PASS"


def verify(task_id, code):
    try:
        return _verify(task_id, code)
    except Exception:
        return "FAIL"
