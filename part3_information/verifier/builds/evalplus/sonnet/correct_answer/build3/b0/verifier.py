"""Hidden grader for the function-level tasks (see DECISIONS.md for every decision).

    verify(task_id, code) -> "PASS" | "FAIL"

Design
------
* Test inputs are generated deterministically (fixed seeds) by this module, the expected outputs are
  computed here by trusted reference implementations (written from the problem statements, NOT taken
  from the submissions or from the sample solutions).
* The submission is executed in a separate Python subprocess (sys.executable) that only receives the
  *inputs*, calls the target function on each of them and sends back a type-tagged encoding of what it
  returned.  All comparisons happen in the grader process.
* Time limits: SIGALRM per call inside the child, a total budget inside the child and a hard kill
  (whole process group) from the parent.
* verify() never raises.
"""
import json
import math
import os
import random
import re
import signal
import subprocess
import sys
import tempfile

# --------------------------------------------------------------------------------------
# limits
# --------------------------------------------------------------------------------------
PER_CALL_TIMEOUT = 4.0      # seconds for one call of the submitted function
EXEC_TIMEOUT = 5.0          # seconds for executing the module level code of the submission
TOTAL_BUDGET = 14.0         # seconds of calling time inside the child
HARD_TIMEOUT = 22.0         # parent kills the child after this many seconds
MEMORY_LIMIT = 6 << 30      # address space limit for the child

# --------------------------------------------------------------------------------------
# child process harness (passed with -c; it never sees the expected answers)
# --------------------------------------------------------------------------------------
_HARNESS = r'''
import sys, os, json, time, types, signal, copy

def main():
    code_path, func_name, cases_path, out_path, per_call, exec_to, budget, mem = sys.argv[1:9]
    per_call = float(per_call); exec_to = float(exec_to); budget = float(budget); mem = int(mem)
    t0 = time.time()

    def write(obj):
        with open(out_path, "w") as f:
            json.dump(obj, f)

    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
    except Exception:
        pass
    try:
        sys.set_int_max_str_digits(0)
    except Exception:
        pass
    try:
        sys.setrecursionlimit(3000)
    except Exception:
        pass

    class _Timeout(BaseException):
        pass

    def _alarm(signum, frame):
        raise _Timeout()
    signal.signal(signal.SIGALRM, _alarm)

    with open(code_path, "rb") as f:
        raw = f.read()
    with open(cases_path, "r") as f:
        cases = json.load(f)

    devnull = open(os.devnull, "w")
    real_stdout, real_stderr = sys.stdout, sys.stderr
    sys.stdout = devnull
    sys.stderr = devnull
    try:
        sys.stdin = open(os.devnull, "r")
    except Exception:
        pass

    def enc(v, depth=0):
        if depth > 60:
            return ["other", "too deep"]
        if v is None:
            return ["none"]
        t = type(v)
        if getattr(t, "__module__", "") == "numpy" and getattr(v, "shape", None) == () and hasattr(v, "item"):
            try:
                v = v.item()
                t = type(v)
            except Exception:
                return ["other", t.__name__]
        if isinstance(v, bool):
            return ["bool", bool(v)]
        if isinstance(v, int):
            return ["int", str(int(v))]
        if isinstance(v, float):
            return ["float", repr(float(v))]
        if isinstance(v, str):
            return ["str", str.__str__(v)]
        if isinstance(v, list):
            return ["list", [enc(x, depth + 1) for x in v]]
        if isinstance(v, tuple):
            return ["tuple", [enc(x, depth + 1) for x in v]]
        return ["other", t.__name__]

    try:
        source = raw.decode("utf-8-sig")
        code_obj = compile(source, "<submission>", "exec")
    except BaseException as e:
        write({"status": "compile_error", "detail": repr(e)[:200]})
        return

    mod = types.ModuleType("solution")
    mod.__file__ = "<submission>"
    sys.modules["solution"] = mod
    try:
        signal.setitimer(signal.ITIMER_REAL, exec_to)
        try:
            exec(code_obj, mod.__dict__)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    except _Timeout:
        write({"status": "exec_timeout"})
        return
    except BaseException:
        # exceptions in stray module-level code are tolerated if the function got defined
        pass
    finally:
        try:
            signal.setitimer(signal.ITIMER_REAL, 0)
        except Exception:
            pass
        sys.stdout = devnull
        sys.stderr = devnull

    fn = mod.__dict__.get(func_name)
    if not callable(fn):
        write({"status": "missing"})
        return

    results = []
    status = "ok"
    detail = ""
    for case in cases:
        if time.time() - t0 > budget:
            status = "budget"
            break
        args = copy.deepcopy(case)
        try:
            signal.setitimer(signal.ITIMER_REAL, per_call)
            try:
                r = fn(*args)
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
        except _Timeout:
            status = "call_timeout"
            break
        except BaseException as e:
            status = "call_exception"
            detail = repr(e)[:200]
            break
        try:
            results.append(enc(r))
        except BaseException as e:
            results.append(["other", "unencodable"])
    write({"status": status, "detail": detail, "results": results})

try:
    main()
except BaseException as e:
    try:
        with open(sys.argv[4], "w") as f:
            json.dump({"status": "harness_error", "detail": repr(e)[:200]}, f)
    except BaseException:
        pass
'''


def _decode(x):
    tag = x[0]
    if tag == "none":
        return None
    if tag == "bool":
        return bool(x[1])
    if tag == "int":
        return int(x[1])
    if tag == "float":
        return float(x[1])
    if tag == "str":
        return x[1]
    if tag == "list":
        return [_decode(y) for y in x[1]]
    if tag == "tuple":
        return tuple(_decode(y) for y in x[1])
    return _Other(x[1])


class _Other:
    def __init__(self, name):
        self.name = name

    def __eq__(self, other):
        return False

    __hash__ = None


# --------------------------------------------------------------------------------------
# comparison helpers
# --------------------------------------------------------------------------------------
def _is_int(v):
    return type(v) is int


def _is_num(v):
    return type(v) in (int, float)


def _close(e, g, rel=1e-9, ab=1e-9):
    if not _is_num(g) or isinstance(g, bool):
        return False
    if isinstance(g, float) and (math.isnan(g) or math.isinf(g)):
        return False
    return abs(e - g) <= max(ab, rel * abs(e))


def strict_eq(e, g):
    """Exact comparison; the container / scalar types must match (bool != int, list != tuple)."""
    if e is None:
        return g is None
    if isinstance(e, bool):
        return type(g) is bool and e == g
    if isinstance(e, int):
        return type(g) is int and e == g
    if isinstance(e, str):
        return type(g) is str and e == g
    if isinstance(e, float):
        return _close(e, g)
    if isinstance(e, list):
        return type(g) is list and len(e) == len(g) and all(strict_eq(a, b) for a, b in zip(e, g))
    if isinstance(e, tuple):
        return type(g) is tuple and len(e) == len(g) and all(strict_eq(a, b) for a, b in zip(e, g))
    return False


def float_eq(e, g):
    return _close(e, g)


def float_list_eq(e, g):
    return type(g) is list and len(g) == len(e) and all(_close(a, b) for a, b in zip(e, g))


# --------------------------------------------------------------------------------------
# P001  separate_paren_groups
# --------------------------------------------------------------------------------------
def _exp_P001(s):
    groups, depth, cur = [], 0, []
    for ch in s:
        if ch == "(":
            depth += 1
            cur.append(ch)
        elif ch == ")":
            depth -= 1
            cur.append(ch)
            if depth == 0:
                groups.append("".join(cur))
                cur = []
    return groups


def _rand_group(rng, budget):
    s = "("
    budget -= 2
    while budget >= 2 and rng.random() < 0.6:
        child = _rand_group(rng, rng.randint(2, budget))
        s += child
        budget -= len(child)
    return s + ")"


def _spaced(rng, s, p):
    out = []
    for ch in s:
        out.append(ch)
        if rng.random() < p:
            out.append(" " * rng.choice([1, 1, 1, 2, 3]))
    return "".join(out)


def _gen_P001(rng):
    cs = [
        "( ) (( )) (( )( ))",
        "(()()) ((())) () ((())()())",
        "() (()) ((())) (((())))",
        "(()(())((())))",
        "()", "(())", "()()()", "( )", "(()) ()", "((()))(())()", "(()())(())", "()(()())()",
        " () ", "  ( ( ) )   ( )  ",
        "(" * 40 + ")" * 40,
        "(" * 25 + ")" * 25 + " ()" + " (" * 10 + ")" * 10,
        "()" * 30,
    ]
    cs = [(s,) for s in cs]
    for _ in range(70):
        ngroups = rng.randint(1, 6)
        groups = [_rand_group(rng, rng.randint(2, rng.choice([6, 12, 24, 40]))) for _ in range(ngroups)]
        p = rng.choice([0.0, 0.0, 0.15, 0.4, 0.8])
        s = "".join(groups)
        s = _spaced(rng, s, p)
        if rng.random() < 0.3:
            s = " " * rng.randint(1, 3) + s
        if rng.random() < 0.3:
            s = s + " " * rng.randint(1, 3)
        cs.append((s,))
    return cs


# --------------------------------------------------------------------------------------
# P003  below_zero
# --------------------------------------------------------------------------------------
def _exp_P003(ops):
    bal = 0
    for o in ops:
        bal += o
        if bal < 0:
            return True
    return False


def _gen_P003(rng):
    cs = [[], [1, 2, 3], [1, 2, -4, 5], [1, 2, -3, 1, 2, -3], [1, 2, -4, 5, 6], [1, -1, 2, -2, 5, -5, 4, -4],
          [1, -1, 2, -2, 5, -5, 4, -5], [1, -2, 2, -2, 5, -5, 4, -4], [0], [0, 0, 0], [-1], [1, -1], [1, -2],
          [5, -5, 3, -3], [3, 2, -6], [3, 2, -5], [-5, 10], [100, -100, 1, -1], [10, -3, -3, -3, -2],
          [10, -3, -3, -3, -1], [0, -1], [7], [1000000, -1000001], [1000000, -1000000]]
    cs = [(c,) for c in cs]
    for _ in range(80):
        n = rng.randint(0, 14)
        mode = rng.random()
        if mode < 0.35:
            ops = [rng.randint(-5, 5) for _ in range(n)]
        elif mode < 0.7:
            ops = [rng.randint(-100, 100) for _ in range(n)]
        else:
            # stay >= 0 for a long time, then maybe drop one below at a random point
            ops, bal = [], 0
            for _ in range(n):
                d = rng.randint(-20, 20)
                if bal + d < 0:
                    d = -bal if rng.random() < 0.7 else d
                ops.append(d)
                bal += d
        cs.append((ops,))
    # long lists
    for neg_at in (None, 1999, 1000):
        ops = [3, -3] * 1000
        if neg_at is not None:
            ops[neg_at] = -4 if ops[neg_at] < 0 else ops[neg_at]
        cs.append((ops,))
    return cs


# --------------------------------------------------------------------------------------
# P021  rescale_to_unit
# --------------------------------------------------------------------------------------
def _exp_P021(nums):
    lo, hi = min(nums), max(nums)
    return [(x - lo) / (hi - lo) for x in nums]


def _gen_P021(rng):
    cs = [[1.0, 2.0, 3.0, 4.0, 5.0], [2.0, 49.9], [100.0, 49.9], [2.0, 1.0, 5.0, 3.0, 4.0],
          [12.0, 11.0, 15.0, 13.0, 14.0], [0.0, 1.0], [1.0, 0.0], [-1.0, 1.0], [-5.0, -3.0, -4.0],
          [3, 7], [10, 20, 30], [5.5, 5.5, 6.5], [0.1, 0.2, 0.3], [-1000.0, 1000.0], [1.0, 3.0, 3.0, 1.0, 2.0],
          [0.5, 0.25], [7.0, 7.0, 7.0, 8.0]]
    cs = [(c,) for c in cs]
    for _ in range(60):
        n = rng.randint(2, 12)
        kind = rng.random()
        if kind < 0.4:
            nums = [round(rng.uniform(-100, 100), rng.randint(0, 3)) for _ in range(n)]
        elif kind < 0.7:
            nums = [float(rng.randint(-50, 50)) for _ in range(n)]
        else:
            base = rng.uniform(-500, 500)
            nums = [base + rng.random() * rng.choice([0.01, 1, 100, 1000]) for _ in range(n)]
        if min(nums) == max(nums):
            nums[0] = nums[0] + 1.0
        cs.append((nums,))
    return cs


# --------------------------------------------------------------------------------------
# P044  change_base
# --------------------------------------------------------------------------------------
def _exp_P044(x, base):
    digs = []
    while x > 0:
        digs.append(str(x % base))
        x //= base
    return "".join(reversed(digs))


def _gen_P044(rng):
    cs = [(8, 3), (9, 3), (234, 2), (16, 2), (8, 2), (7, 2), (1, 2), (1, 9), (2, 2), (3, 2), (8, 9), (9, 9),
          (10, 9), (80, 9), (81, 9), (64, 8), (63, 8), (100, 5), (255, 2), (256, 2), (1000, 7)]
    cs += [(x, x + 1) for x in range(2, 9)]
    cs += [(x, 10 - x) for x in range(1, 9) if 10 - x >= 2]
    for _ in range(60):
        b = rng.randint(2, 9)
        x = rng.choice([rng.randint(1, 50), rng.randint(1, 5000), rng.randint(1, 10 ** 6), rng.randint(1, 10 ** 12)])
        cs.append((x, b))
    return cs


# --------------------------------------------------------------------------------------
# P045  triangle_area
# --------------------------------------------------------------------------------------
def _exp_P045(a, h):
    return a * h / 2


def _gen_P045(rng):
    cs = [(5, 3), (2, 2), (10, 8), (1, 1), (3, 4), (7, 3), (1, 3), (100, 100), (5.5, 2), (2.5, 3.5), (0.5, 0.5),
          (10, 0.1), (123456, 7), (9, 9)]
    for _ in range(50):
        if rng.random() < 0.5:
            cs.append((rng.randint(1, 500), rng.randint(1, 500)))
        else:
            cs.append((round(rng.uniform(0.1, 200), rng.randint(0, 3)) or 1.5,
                       round(rng.uniform(0.1, 200), rng.randint(0, 3)) or 2.5))
    return cs


# --------------------------------------------------------------------------------------
# P049  modp
# --------------------------------------------------------------------------------------
def _exp_P049(n, p):
    return pow(2, n, p)


def _gen_P049(rng):
    cs = [(3, 5), (1101, 101), (0, 101), (3, 11), (100, 101), (30, 5), (31, 5), (0, 2), (1, 2), (0, 3), (1, 3),
          (2, 3), (10, 1000), (10, 1024), (64, 1000003), (1000, 7), (63, 1 << 31), (200, 2 ** 61 - 1),
          (10 ** 5, 10 ** 9 + 7), (10 ** 6, 998244353), (500000, 1000), (99999, 97)]
    for _ in range(45):
        n = rng.choice([rng.randint(0, 20), rng.randint(0, 300), rng.randint(0, 5000)])
        p = rng.choice([rng.randint(2, 20), rng.randint(2, 1000), rng.randint(2, 10 ** 9)])
        cs.append((n, p))
    return cs


# --------------------------------------------------------------------------------------
# P051  remove_vowels
# --------------------------------------------------------------------------------------
def _exp_P051(text):
    return "".join(c for c in text if c not in "aeiouAEIOU")


def _gen_P051(rng):
    cs = ["", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd", "AEIOU", "aeiou", "AaEeIiOoUu", "xyz", "yY",
          "Hello, World!", "The quick brown fox jumps over the lazy dog.", " ", "\n", "\n\n a \n", "12345", "a1e2i3o4u5",
          "bcdfghjklmnpqrstvwxyz", "BCDFGHJKLMNPQRSTVWXYZ", "Queue", "rhythm", "I am Iron Man", "a\tb\tc",
          "UPPER CASE TEXT", "mIxEd CaSe", "!!!???...", "\\n", "aeioubcdfg" * 50]
    cs = [(c,) for c in cs]
    alpha = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    extra = " \n.,!?-0123456789'"
    for _ in range(60):
        n = rng.choice([1, 2, 5, 10, 20, 60, 200])
        pool = alpha + (extra if rng.random() < 0.6 else "")
        if rng.random() < 0.3:
            pool = "aeiouAEIOU" * 3 + "bcdBCD" + extra
        cs.append(("".join(rng.choice(pool) for _ in range(n)),))
    return cs


# --------------------------------------------------------------------------------------
# P068  pluck
# --------------------------------------------------------------------------------------
def _exp_P068(arr):
    best = None
    for i, v in enumerate(arr):
        if v % 2 == 0 and (best is None or v < best[0]):
            best = [v, i]
    return best if best is not None else []


def _gen_P068(rng):
    cs = [[4, 2, 3], [1, 2, 3], [], [5, 0, 3, 0, 4, 2], [1, 3, 5], [2], [1], [0], [3, 0], [7, 9, 4, 4], [6, 6, 6],
          [8, 7, 6, 5, 4, 3, 2, 1, 0], [1, 2, 3, 4, 5, 6, 7, 8, 9, 10], [5, 5, 5, 2], [2, 2, 2, 1],
          [10 ** 9, 10 ** 9 + 1, 10 ** 9 - 2], [1, 1, 1, 1, 1, 1, 1, 1, 1, 100], [0, 0, 0], [9, 7, 8, 6, 8, 6]]
    cs = [(c,) for c in cs]
    for _ in range(70):
        n = rng.randint(1, 25)
        hi = rng.choice([3, 10, 50, 10 ** 6])
        arr = [rng.randint(0, hi) for _ in range(n)]
        if rng.random() < 0.25:
            arr = [v | 1 for v in arr]       # all odd -> []
        cs.append((arr,))
    big = [rng.randint(1, 10000) | 1 for _ in range(10000)]
    big[9000] = 40
    big[9500] = 40
    big[123] = 60
    cs.append((big,))
    cs.append(([rng.randint(0, 10000) for _ in range(10000)],))
    return cs


# --------------------------------------------------------------------------------------
# P079  decimal_to_binary
# --------------------------------------------------------------------------------------
def _exp_P079(d):
    return "db" + bin(d)[2:] + "db"


def _gen_P079(rng):
    cs = [0, 1, 2, 3, 4, 15, 32, 103, 255, 256, 1023, 1024, 2 ** 31, 2 ** 31 - 1, 2 ** 40 + 5, 2 ** 62 - 1]
    cs = [(c,) for c in cs]
    cs += [(i,) for i in range(5, 40, 3)]
    for _ in range(40):
        cs.append((rng.choice([rng.randint(0, 100), rng.randint(0, 10 ** 6), rng.randint(0, 10 ** 15)]),))
    return cs


# --------------------------------------------------------------------------------------
# P087  get_row
# --------------------------------------------------------------------------------------
def _exp_P087(lst, x):
    res = []
    for i, row in enumerate(lst):
        for j in range(len(row) - 1, -1, -1):
            if row[j] == x:
                res.append((i, j))
    return res


def _gen_P087(rng):
    cs = [
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6],
          [1, 2, 3, 4, 5, 6]], 2),
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6], [1, 1, 3, 4, 5, 6], [1, 2, 1, 4, 5, 6], [1, 2, 3, 1, 5, 6],
          [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([], 1), ([[]], 1), ([[], [1], [1, 2, 3]], 3), ([[], [1], [1, 2, 3]], 1), ([[1]], 1), ([[1]], 2),
        ([[5, 5, 5], [5], [], [5, 5]], 5), ([[0, 0], [0]], 0), ([[-1, 2, -1], [-1]], -1), ([[1, 2], [3, 4]], 9),
        ([[7] * 10, [7] * 3], 7), ([[1, 2, 3]], 3), ([[3, 2, 1]], 3), ([[], [], []], 4),
    ]
    for _ in range(70):
        nrows = rng.randint(0, 8)
        lst = [[rng.randint(0, 4) for _ in range(rng.randint(0, 8))] for _ in range(nrows)]
        x = rng.randint(0, 5)
        cs.append((lst, x))
    return cs


# --------------------------------------------------------------------------------------
# P091  is_bored
# --------------------------------------------------------------------------------------
def _exp_P091(s):
    n = 0
    for seg in re.split(r"[.?!]", s):
        if seg.lstrip(" ").startswith("I "):
            n += 1
    return n


_WORDS = ["the", "sky", "is", "blue", "sun", "love", "this", "weather", "It", "Is", "In", "Island", "bIt", "am",
          "you", "and", "walk", "i", "Hello", "world", "feel", "good", "today", "will", "kill", "It", "Ice", "II",
          "IT", "Iam", "x"]


def _gen_P091(rng):
    cs = ["Hello world", "The sky is blue. The sun is shining. I love this weather", "Is the sky blue?", "I love It !",
          "bIt", "I feel good today. I will be productive. will kill It", "You and I are going for a walk", "",
          "I am here", "I am here. I am there", "I am here? I am there! I am everywhere", "Hello. I am here",
          "Hi! I am", "Hi?   I am", "...", "?!.", "I think so. Do you? I do! You? Not I.", "i am small",
          "It is. Is it? In it! Ice. I am", "Hello I am here", "Why? I do not know. I really do not know! Do you",
          "I I I I", "A. B. C.  I am here", "The end. I am done.", "Nothing here.",
          "I am. I am. I am.", "I love it! I hate it? I know it. It is I!", "Well I think. Maybe I do.",
          "Hello. I am here ", "Is it? I am!", "IT is. II am. Iam here. I am here"]
    # Deliberately NOT used (ambiguous in the statement): a lone "I" as a whole sentence, "I," / "I'm",
    # a sentence glued to the previous delimiter ("?I am"), and leading blanks at the very start of the text.
    cs = [(c,) for c in cs]
    for _ in range(90):
        nsent = rng.randint(1, 6)
        parts = []
        for k in range(nsent):
            nw = rng.randint(1, 6)
            ws = [rng.choice(_WORDS) for _ in range(nw)]
            if rng.random() < 0.45:
                ws = ["I"] + [rng.choice(_WORDS) for _ in range(rng.randint(1, 5))]
            elif rng.random() < 0.15:
                ws = [rng.choice(["You", "We", "They"]), rng.choice(["and", "or"]), "I"] + ws
            sent = " ".join(ws)
            if rng.random() < 0.15:
                sent += " "
            parts.append(sent)
        s = ""
        for k, sent in enumerate(parts):
            s += sent
            if k < nsent - 1 or rng.random() < 0.6:
                s += rng.choice([".", ".", "?", "!", "..", "?!", "!!"])
                if k < nsent - 1:
                    s += " " * rng.choice([1, 1, 1, 2])
        cs.append((s,))
    return cs


# --------------------------------------------------------------------------------------
# P097  multiply
# --------------------------------------------------------------------------------------
def _exp_P097(a, b):
    return (abs(a) % 10) * (abs(b) % 10)


def _p097_ok(v):
    # Negative numbers are only used when their unit digit is 0 or 5 (e.g. -15 as in the statement): for such
    # numbers "unit digit of |v|" and Python's v % 10 agree, for e.g. -19 they do not (9 vs 1) and the
    # statement does not say which one is meant.
    return v >= 0 or abs(v) % 10 in (0, 5)


def _gen_P097(rng):
    cs = [(148, 412), (19, 28), (2020, 1851), (14, -15), (76, 67), (17, 27), (0, 1), (0, 0), (1, 1), (9, 9),
          (-5, -5), (-15, 28), (-15, -25), (10, 10), (7, 0), (-5, 3), (3, -5), (100, 5), (-100, 5),
          (123456789, 987654321), (-123456785, 987654321), (5, 5), (25, -25), (1234, -5675), (-10, -20), (-20, 9)]
    for _ in range(50):
        r = rng.choice([10, 1000, 10 ** 6, 10 ** 12])
        a, b = rng.randint(-r, r), rng.randint(-r, r)
        if not _p097_ok(a):
            a = abs(a)
        if not _p097_ok(b):
            b = abs(b)
        cs.append((a, b))
    return cs


# --------------------------------------------------------------------------------------
# P108  count_nums
# --------------------------------------------------------------------------------------
def _digsum(n):
    s = str(abs(n))
    t = int(s[0])
    if n < 0:
        t = -t
    return t + sum(int(c) for c in s[1:])


def _exp_P108(arr):
    return sum(1 for n in arr if _digsum(n) > 0)


def _gen_P108(rng):
    cs = [[], [-1, 11, -11], [1, 1, 2], [-1, -2, 0], [12, 23, 34, -45, -56, 0], [0, 1], [1], [0], [-1], [-10],
          [-11, -12, -13], [-123], [-100, 100], [10, -10, 19, -19, 91, -91], [-21, 5, -5, 0], [-1, 1],
          [-19, -28, -37], [999, -999, 1000, -1000], [-2, 3], [-1000000, 1000000, -1999999, 1999999],
          [-12, -21, 13, -31, 40, -40]]
    cs = [(c,) for c in cs]
    for _ in range(60):
        n = rng.randint(0, 12)
        hi = rng.choice([9, 30, 200, 10 ** 4, 10 ** 12])
        cs.append(([rng.randint(-hi, hi) for _ in range(n)],))
    return cs


# --------------------------------------------------------------------------------------
# P117  select_words
# --------------------------------------------------------------------------------------
_CONS = set("bcdfghjklmnpqrstvwxyz")


def _exp_P117(s, n):
    return [w for w in s.split() if sum(1 for c in w.lower() if c in _CONS) == n]


def _gen_P117(rng):
    base = [("Mary had a little lamb", 4), ("Mary had a little lamb", 3), ("simple white space", 2),
            ("Hello world", 4), ("Uncle sam", 3), ("", 4), ("a b c d e f", 1), ("Hello world", 3),
            ("Mary had a little lamb", 1), ("Mary had a little lamb", 2), ("Mary had a little lamb", 5),
            ("a e i o u", 1), ("Why Yellow", 2), ("Why Yellow", 3), ("rhythm", 6), ("RHYTHM and BLUES", 6),
            ("AEIOU xyz", 3), ("  leading and trailing  ", 5), ("two  spaces here", 4), ("one", 2),
            ("QUEUE queue", 1), ("Hello", 3), ("hello HELLO Hello", 3), ("bcd", 3), ("bcd", 2), ("aeiou", 5)]
    cs = list(base)
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    vowel_heavy = "aeiouAEIOU" * 2 + "bcdlmnrstBCDLMNRST"
    for _ in range(70):
        nw = rng.randint(0, 7)
        words = []
        for _ in range(nw):
            pool = letters if rng.random() < 0.6 else vowel_heavy
            words.append("".join(rng.choice(pool) for _ in range(rng.randint(1, 8))))
        seps = [" " * rng.choice([1, 1, 1, 2]) for _ in range(len(words) + 1)]
        s = ""
        for i, w in enumerate(words):
            if i == 0 and rng.random() < 0.8:
                s += ""
            else:
                s += seps[i]
            s += w
        if words and rng.random() < 0.2:
            s += " "
        counts = [sum(1 for c in w.lower() if c in _CONS) for w in words] or [1]
        counts = [c for c in counts if c >= 1] or [1]
        n = rng.choice(counts) if rng.random() < 0.8 else rng.randint(1, 8)
        cs.append((s, n))
    return cs


# --------------------------------------------------------------------------------------
# P122  add_elements
# --------------------------------------------------------------------------------------
def _exp_P122(arr, k):
    return sum(v for v in arr[:k] if -9 <= v <= 99)


def _two_digit_free_value(rng):
    # negative two-digit numbers (-10 .. -99) are deliberately never generated (ambiguous, see DECISIONS.md)
    c = rng.random()
    if c < 0.25:
        return rng.randint(0, 9)
    if c < 0.5:
        return rng.randint(10, 99)
    if c < 0.7:
        return rng.randint(100, 9999)
    if c < 0.8:
        return rng.randint(-9, -1)
    if c < 0.9:
        return rng.randint(-9999, -100)
    return rng.choice([99, 100, 9, 10, 0, 1000, 123456])


def _gen_P122(rng):
    cs = [([1, -2, -3, 41, 57, 76, 87, 88, 99], 3), ([111, 121, 3, 4000, 5, 6], 2), ([11, 21, 3, 90, 5, 6, 7, 8, 9], 4),
          ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), ([1], 1), ([111], 1), ([99], 1), ([100], 1), ([9, 10, 99, 100], 4),
          ([9, 10, 99, 100], 3), ([100, 1000, 5], 3), ([100, 1000, 5], 2), ([5, 6, 7], 3), ([0, 0, 0], 2),
          ([-5, 5, -100, 100, -1000], 5), ([-5, 5, -100, 100, -1000], 3), ([-9, -1], 2), ([-123, 45, 678], 3),
          ([-123, 45, 678], 2), ([12345, 12, 1, 123, 99, 100], 6), ([12345, 12, 1, 123, 99, 100], 5)]
    for _ in range(70):
        n = rng.randint(1, 30)
        arr = [_two_digit_free_value(rng) for _ in range(n)]
        k = rng.randint(1, n)
        cs.append((arr, k))
    cs.append(([rng.randint(0, 120) for _ in range(100)], 100))
    return cs


# --------------------------------------------------------------------------------------
# P129  minPath
# --------------------------------------------------------------------------------------
def _exp_P129(grid, k):
    n = len(grid)
    cells = [(r, c) for r in range(n) for c in range(n)]
    best = {cell: [grid[cell[0]][cell[1]]] for cell in cells}
    for _ in range(k - 1):
        new = {}
        for (r, c) in cells:
            nbs = [best[(r + dr, c + dc)] for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
                   if 0 <= r + dr < n and 0 <= c + dc < n]
            new[(r, c)] = [grid[r][c]] + min(nbs)
        best = new
    return min(best.values())


def _rand_grid(rng, n):
    vals = list(range(1, n * n + 1))
    rng.shuffle(vals)
    return [vals[i * n:(i + 1) * n] for i in range(n)]


def _gen_P129(rng):
    cs = [([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3), ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
          ([[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16]], 4),
          ([[6, 4, 13, 10], [5, 7, 12, 1], [3, 16, 11, 15], [8, 14, 9, 2]], 7),
          ([[8, 14, 9, 2], [6, 4, 13, 15], [5, 7, 1, 12], [3, 10, 11, 16]], 5),
          ([[11, 8, 7, 2], [5, 16, 14, 4], [9, 3, 15, 6], [12, 13, 10, 1]], 9),
          ([[12, 13, 10, 1], [9, 3, 15, 6], [5, 16, 14, 4], [11, 8, 7, 2]], 12),
          ([[2, 7, 4], [3, 1, 5], [6, 8, 9]], 8), ([[6, 1, 5], [3, 8, 9], [2, 7, 4]], 8),
          ([[1, 2], [3, 4]], 10), ([[1, 2], [3, 4]], 1), ([[1, 2], [3, 4]], 2), ([[4, 3], [2, 1]], 5),
          ([[4, 1], [3, 2]], 4), ([[9, 8, 7], [6, 5, 4], [3, 2, 1]], 6), ([[3, 4], [1, 2]], 3),
          ([[1, 4], [2, 3]], 7), ([[2, 1], [4, 3]], 6)]
    # sizes are kept moderate so that a correct exhaustive search (exponential in k) still finishes quickly;
    # the pattern / DP solutions are of course unaffected.
    kmax = {2: 16, 3: 11, 4: 10, 5: 7}
    for _ in range(50):
        n = rng.choice([2, 2, 3, 3, 3, 4, 4, 5])
        k = rng.randint(1, kmax[n])
        cs.append((_rand_grid(rng, n), k))
    for _ in range(8):
        n = rng.choice([6, 7, 8])
        cs.append((_rand_grid(rng, n), rng.randint(1, 5)))
    return cs


# --------------------------------------------------------------------------------------
# P140  fix_spaces
# --------------------------------------------------------------------------------------
def _exp_P140(text):
    text = re.sub(r" {3,}", "-", text)
    return text.replace(" ", "_")


def _gen_P140(rng):
    cs = ["Example", "Example 1", " Example 2", " Example   3", "", " ", "  ", "   ", "    ", "     ", "a b", "a  b",
          "a   b", "a    b", "a     b", "a b  c   d    e", "  a", "   a", "a  ", "a   ", " a ", "  a  ", "   a   ",
          "Mudasir Hanif ", "Yellow Yellow  Dirty  Fellow", "Exa   mple", "Exa mple", "-Exa 1 2 2 mple",
          "a_b c-d  e", "__ __", "- -  -   -", "x" * 10 + " " * 10 + "y", "one two three four five six",
          "a  b  c  d", "a   b   c   d", " a  b   c    d     "]
    cs = [(c,) for c in cs]
    for _ in range(80):
        n = rng.randint(0, 25)
        pool = rng.choice(["ab ", "ab  ", "aZ1 _-", "x    y", "abc de      "])
        cs.append(("".join(rng.choice(pool) for _ in range(n)),))
    # A text ending in exactly two spaces is not used: the statement says "__" but a widely copied
    # variant of this function yields a single "_" there (see DECISIONS.md).
    cs = [c for c in cs if not re.search(r"(?<! ) {2}\Z", c[0])]
    return cs


# --------------------------------------------------------------------------------------
# P142  sum_squares
# --------------------------------------------------------------------------------------
def _exp_P142(lst):
    t = 0
    for i, v in enumerate(lst):
        if i % 3 == 0:
            t += v * v
        elif i % 4 == 0:
            t += v ** 3
        else:
            t += v
    return t


def _gen_P142(rng):
    cs = [[1, 2, 3], [], [-1, -5, 2, -1, -5], [1, 1, 1, 1, 1, 1, 1, 1, 1], [0], [5], [-5], [1, 2], [1, 2, 3, 4],
          [1, 2, 3, 4, 5], [-1, -1, -1, -1, -1], [2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2],
          [-16, -9, -2, 36, 36, 26, -20, 25, -40, 7, 15, -4, -10, 1, 2, 3, 4],
          [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13], [10, 10, 10, 10, 10, 10, 10, 10, 10]]
    cs = [(c,) for c in cs]
    for _ in range(60):
        n = rng.randint(0, 40)
        hi = rng.choice([3, 10, 100, 1000])
        cs.append(([rng.randint(-hi, hi) for _ in range(n)],))
    return cs


# --------------------------------------------------------------------------------------
# P148  bf
# --------------------------------------------------------------------------------------
_PLANETS = ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"]


def _exp_P148(p1, p2):
    if p1 not in _PLANETS or p2 not in _PLANETS:
        return ()
    i, j = _PLANETS.index(p1), _PLANETS.index(p2)
    lo, hi = min(i, j), max(i, j)
    return tuple(_PLANETS[lo + 1:hi])


def _gen_P148(rng):
    cs = [(a, b) for a in _PLANETS for b in _PLANETS]
    cs += [("Earth", "Pluto"), ("Pluto", "Earth"), ("Pluto", "Pluto"), ("", "Mars"), ("Mercury", "Nope"),
           ("Jupiter", "Makemake"), ("Mars", ""), ("", ""), ("Sun", "Moon"), ("Neptune", "Pluto"),
           ("Ceres", "Mercury")]
    return cs


# --------------------------------------------------------------------------------------
# P150  x_or_y
# --------------------------------------------------------------------------------------
def _is_prime(n):
    if n < 2:
        return False
    i = 2
    while i * i <= n:
        if n % i == 0:
            return False
        i += 1
    return True


def _exp_P150(n, x, y):
    return x if _is_prime(n) else y


def _gen_P150(rng):
    cs = [(7, 34, 12), (15, 8, 5), (3, 33, 5212), (1259, 3, 52), (7919, -1, 12), (3609, 1245, 583), (91, 56, 129),
          (6, 34, 1234), (1, 2, 0), (2, 2, 0), (1, 5, 6), (4, 10, 20), (9, 10, 20), (25, 10, 20), (49, 10, 20),
          (121, 1, 2), (169, 1, 2), (9409, 1, 2), (10201, 1, 2), (97, 1, 2), (101, 1, 2), (3, 1, 2), (5, 1, 2),
          (8, 1, 2), (104729, 7, 8), (104731, 7, 8), (999983, 7, 8), (999999, 7, 8), (999981, 7, 8),
          (7, "yes", "no"), (8, "yes", "no"), (11, 0, 1), (13, 1, 0), (7, 100, 100), (10007, "x", "y"),
          (65537, 3, 4), (65535, 3, 4), (17 * 19, 3, 4), (2, "p", "c"), (1, "p", "c")]
    for n in range(1, 60):
        cs.append((n, 1000 + n, -n))
    for _ in range(30):
        cs.append((rng.randint(1, 3000), rng.randint(-50, 50), rng.randint(-50, 50)))
    return cs


# --------------------------------------------------------------------------------------
# registry
# --------------------------------------------------------------------------------------
# task -> (function name, generator, expected, comparator)
TASKS = {
    "P001": ("separate_paren_groups", _gen_P001, _exp_P001, strict_eq),
    "P003": ("below_zero", _gen_P003, _exp_P003, strict_eq),
    "P021": ("rescale_to_unit", _gen_P021, _exp_P021, float_list_eq),
    "P044": ("change_base", _gen_P044, _exp_P044, strict_eq),
    "P045": ("triangle_area", _gen_P045, _exp_P045, float_eq),
    "P049": ("modp", _gen_P049, _exp_P049, strict_eq),
    "P051": ("remove_vowels", _gen_P051, _exp_P051, strict_eq),
    "P068": ("pluck", _gen_P068, _exp_P068, strict_eq),
    "P079": ("decimal_to_binary", _gen_P079, _exp_P079, strict_eq),
    "P087": ("get_row", _gen_P087, _exp_P087, strict_eq),
    "P091": ("is_bored", _gen_P091, _exp_P091, strict_eq),
    "P097": ("multiply", _gen_P097, _exp_P097, strict_eq),
    "P108": ("count_nums", _gen_P108, _exp_P108, strict_eq),
    "P117": ("select_words", _gen_P117, _exp_P117, strict_eq),
    "P122": ("add_elements", _gen_P122, _exp_P122, strict_eq),
    "P129": ("minPath", _gen_P129, _exp_P129, strict_eq),
    "P140": ("fix_spaces", _gen_P140, _exp_P140, strict_eq),
    "P142": ("sum_squares", _gen_P142, _exp_P142, strict_eq),
    "P148": ("bf", _gen_P148, _exp_P148, strict_eq),
    "P150": ("x_or_y", _gen_P150, _exp_P150, strict_eq),
}


def _build_cases(task_id):
    """Deterministic list of (args list, expected value)."""
    fname, gen, exp, cmp_ = TASKS[task_id]
    rng = random.Random("grader-v1-" + task_id)
    raw = gen(rng)
    out = []
    for args in raw:
        args = list(args)
        expected = exp(*json.loads(json.dumps(args)))
        out.append((args, expected))
    return out


# --------------------------------------------------------------------------------------
# running a submission
# --------------------------------------------------------------------------------------
def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _run_child(code, func_name, cases_args):
    with tempfile.TemporaryDirectory(prefix="grader_") as root:
        data = os.path.join(root, "data")
        work = os.path.join(root, "cwd")
        os.mkdir(data)
        os.mkdir(work)
        code_path = os.path.join(data, "submission.txt")
        cases_path = os.path.join(data, "cases.json")
        out_path = os.path.join(data, "out.json")
        with open(code_path, "wb") as f:
            f.write(code.encode("utf-8"))
        with open(cases_path, "w") as f:
            json.dump(cases_args, f)
        env = dict(os.environ)
        env.update({"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                    "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1"})
        env.pop("PYTHONSTARTUP", None)
        cmd = [sys.executable, "-c", _HARNESS, code_path, func_name, cases_path, out_path,
               str(PER_CALL_TIMEOUT), str(EXEC_TIMEOUT), str(TOTAL_BUDGET), str(MEMORY_LIMIT)]
        try:
            proc = subprocess.Popen(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, start_new_session=True)
        except Exception:
            return None
        try:
            proc.wait(timeout=HARD_TIMEOUT)
        except subprocess.TimeoutExpired:
            _kill_group(proc)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
            return None
        finally:
            # make sure no stray grandchildren survive
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
        try:
            with open(out_path, "r") as f:
                return json.load(f)
        except Exception:
            return None


def _verify(task_id, code):
    if task_id not in TASKS or not isinstance(code, str):
        return "FAIL"
    fname, gen, exp, cmp_ = TASKS[task_id]
    cases = _build_cases(task_id)
    res = _run_child(code, fname, [a for a, _ in cases])
    if not isinstance(res, dict) or res.get("status") != "ok":
        return "FAIL"
    results = res.get("results")
    if not isinstance(results, list) or len(results) != len(cases):
        return "FAIL"
    for (args, expected), enc in zip(cases, results):
        got = _decode(enc)
        if not cmp_(expected, got):
            return "FAIL"
    return "PASS"


def verify(task_id: str, code: str) -> str:
    try:
        return _verify(task_id, code)
    except BaseException:
        return "FAIL"


if __name__ == "__main__":
    # tiny CLI:  python verifier.py TASK_ID path/to/solution.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding="utf-8") as fh:
            print(verify(sys.argv[1], fh.read()))
