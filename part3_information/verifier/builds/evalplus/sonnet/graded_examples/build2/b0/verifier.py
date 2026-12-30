"""Hidden grader for the function-level tasks (see DECISIONS.md).

    verify(task_id, code) -> "PASS" | "FAIL"

Each submission is executed in a separate Python subprocess (sys.executable).
The parent builds the test cases (deterministic, seeded) and the expected
results from its own reference implementations; the child process loads the
submission, calls the target function on deep copies of the inputs and compares
the results (so expected values never live in the same process as untrusted
code is *loaded* from, but are only needed for the comparison).  The child
stops at the first mismatch.
"""
import json
import math
import os
import pickle
import random
import shutil
import subprocess
import sys
import tempfile

# --------------------------------------------------------------------------- #
# configuration
# --------------------------------------------------------------------------- #
PER_CALL_TIMEOUT = 5.0     # seconds for one call of the submitted function
LOAD_TIMEOUT = 5.0         # seconds for loading (executing) the submission
TOTAL_TIMEOUT = 20.0       # hard wall-clock limit for the whole child process
MEM_LIMIT = 3 * 1024 ** 3  # address-space limit of the child (bytes)

FUNC_NAMES = {
    "P001": "separate_paren_groups",
    "P003": "below_zero",
    "P021": "rescale_to_unit",
    "P044": "change_base",
    "P045": "triangle_area",
    "P049": "modp",
    "P051": "remove_vowels",
    "P068": "pluck",
    "P079": "decimal_to_binary",
    "P087": "get_row",
    "P091": "is_bored",
    "P097": "multiply",
    "P108": "count_nums",
    "P117": "select_words",
    "P122": "add_elements",
    "P129": "minPath",
    "P140": "fix_spaces",
    "P142": "sum_squares",
    "P148": "bf",
    "P150": "x_or_y",
}

# --------------------------------------------------------------------------- #
# child process (runs the untrusted submission)
# --------------------------------------------------------------------------- #
_RUNNER = r'''
import sys, os, pickle, signal, json, math, copy, time

D = sys.argv[1]
RES = os.path.join(D, "result.json")


def write(obj):
    with open(RES, "w") as f:
        json.dump(obj, f)


class _Timeout(BaseException):
    pass


def _alarm(signum, frame):
    raise _Timeout()


def short(v, n=300):
    try:
        r = repr(v)
    except BaseException:
        r = "<unrepresentable>"
    return r if len(r) <= n else r[:n] + "..."


def same(exp, got):
    if isinstance(exp, bool):
        return isinstance(got, (bool, int)) and got == exp
    if isinstance(exp, int):
        if isinstance(got, bool):
            return False
        if isinstance(got, int):
            return got == exp
        if isinstance(got, float):
            return got == exp
        return False
    if isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)):
            return False
        if isinstance(got, float) and (math.isnan(got) or math.isinf(got)):
            return False
        return abs(got - exp) <= 1e-6 + 1e-9 * abs(exp)
    if isinstance(exp, str):
        return type(got) is str and got == exp
    if type(exp) is list:
        return type(got) is list and len(got) == len(exp) and all(same(a, b) for a, b in zip(exp, got))
    if type(exp) is tuple:
        return type(got) is tuple and len(got) == len(exp) and all(same(a, b) for a, b in zip(exp, got))
    return type(got) is type(exp) and got == exp


def main():
    try:
        import resource
        lim = int(sys.argv[2])
        resource.setrlimit(resource.RLIMIT_AS, (lim, lim))
    except BaseException:
        pass
    with open(os.path.join(D, "cases.pkl"), "rb") as f:
        spec = pickle.load(f)
    with open(os.path.join(D, "sub.txt"), encoding="utf-8", errors="surrogatepass") as f:
        code = f.read()
    fname = spec["fname"]
    cases = spec["cases"]
    per_call = spec["per_call"]
    load_t = spec["load_t"]

    devnull = open(os.devnull, "w")
    sys.stdout = devnull
    sys.stderr = devnull
    try:
        sys.stdin = open(os.devnull, "r")
    except BaseException:
        pass

    signal.signal(signal.SIGALRM, _alarm)
    ns = {"__name__": "submission", "__builtins__": __builtins__}
    try:
        signal.setitimer(signal.ITIMER_REAL, load_t)
        try:
            obj = compile(code, "<submission>", "exec")
            exec(obj, ns)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    except _Timeout:
        write({"ok": False, "why": "timeout while loading"})
        return
    except BaseException as e:
        write({"ok": False, "why": "load error: %s" % short(e)})
        return
    fn = ns.get(fname)
    if not callable(fn):
        write({"ok": False, "why": "function %s missing" % fname})
        return

    for i, (args, exp) in enumerate(cases):
        a = copy.deepcopy(args)
        try:
            signal.setitimer(signal.ITIMER_REAL, per_call)
            try:
                got = fn(*a)
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
        except _Timeout:
            write({"ok": False, "why": "timeout on case %d: %s" % (i, short(args))})
            return
        except BaseException as e:
            write({"ok": False, "why": "exception %s on case %d: %s" % (short(e), i, short(args))})
            return
        try:
            good = same(exp, got)
        except BaseException:
            good = False
        if not good:
            write({"ok": False, "why": "case %d %s: expected %s got %s" % (i, short(args), short(exp), short(got))})
            return
    write({"ok": True, "why": "all %d cases passed" % len(cases)})


try:
    main()
except BaseException as e:
    try:
        write({"ok": False, "why": "runner error: %s" % short(e)})
    except BaseException:
        pass
sys.stdout = sys.__stdout__
os._exit(0)
'''

# --------------------------------------------------------------------------- #
# reference implementations + test generators
# --------------------------------------------------------------------------- #


def _rng(tid):
    return random.Random("grader-" + tid)


# ---- P001 ------------------------------------------------------------------
def ref_P001(s):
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


def _rand_group(r, depth, maxdepth):
    kids = []
    if depth < maxdepth:
        for _ in range(r.choice([0, 0, 1, 1, 2, 3])):
            kids.append(_rand_group(r, depth + 1, maxdepth))
    return "(" + "".join(kids) + ")"


def _spaced(r, s, p):
    out = []
    for _ in range(r.randint(0, 3) if r.random() < 0.3 else 0):
        out.append(" ")
    for ch in s:
        out.append(ch)
        if r.random() < p:
            out.append(" " * r.randint(1, 4))
    return "".join(out)


def cases_P001():
    r = _rng("P001")
    ins = [
        "( ) (( )) (( )( ))",
        "(()()) ((())) () ((())()())",
        "( ) (( )) (( )( ))       ()()()",
        "()",
        "(())",
        "()()()",
        "(()(())((())))",
        "() (()) ((())) (((())))",
        "   ( )   ",
        "(( )) ( )",
        "",
        "   ",
        "((()))(())()",
        "( ( ( ) ) ) ( ( ) ) ( )",
        "(" * 40 + ")" * 40,
        "()" * 200,
    ]
    for _ in range(60):
        groups = [_rand_group(r, 0, r.choice([1, 2, 3, 5])) for _ in range(r.randint(1, 8))]
        base = "".join(groups)
        if r.random() < 0.5:
            ins.append(_spaced(r, base, r.choice([0.1, 0.3, 0.6])))
        else:
            ins.append(" ".join(groups) + " " * r.randint(0, 3))
    return [((s,), ref_P001(s)) for s in ins]


# ---- P003 ------------------------------------------------------------------
def ref_P003(ops):
    b = 0
    for o in ops:
        b += o
        if b < 0:
            return True
    return False


def cases_P003():
    r = _rng("P003")
    ins = [
        [], [1, 2, 3], [1, 2, -4, 5], [1, 2, -3, 1, 2, -3], [-1], [0], [0, 0, 0], [0, -1],
        [10, -10], [10, -11], [1, -1, -1], [5, -2, -3], [5, -2, -3, -1], [1, 2, -3, 1, 2, -3, 1],
        [-5, 10], [100, -50, -50, -1], [3, -1, -1, -1, -1], [2, 3, 5, -10, 20],
        [10 ** 9, -10 ** 9], [10 ** 9, -10 ** 9 - 1], [0] * 50 + [-1],
    ]
    for _ in range(80):
        n = r.randint(1, 15)
        span = r.choice([3, 10, 100])
        ins.append([r.randint(-span, span) for _ in range(n)])
    for _ in range(10):
        # non-negative balance throughout (False) and a late dip (True)
        n = r.randint(5, 40)
        lst, b = [], 0
        for _ in range(n):
            v = r.randint(-5, 10)
            if b + v < 0:
                v = -b
            lst.append(v)
            b += v
        ins.append(lst)
        ins.append(lst + [-b - 1])
    ins.append([r.randint(-3, 4) for _ in range(20000)])
    return [((x,), ref_P003(x)) for x in ins]


# ---- P021 ------------------------------------------------------------------
def ref_P021(nums):
    mn, mx = min(nums), max(nums)
    return [(x - mn) / (mx - mn) for x in nums]


def cases_P021():
    r = _rng("P021")
    ins = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, 49.9],
        [10.0, 5.0, 2.5, 0.0, -2.5, -5.0, -10.0],
        [49.9, 2.0],
        [-1.0, 1.0],
        [0.0, 1.0],
        [1.0, 0.0],
        [3.0, 3.0, 4.0, 3.0],
        [100.0, 200.0, 150.0, 175.0, 125.0],
        [-5.5, -3.25, -9.75],
        [1e6, -1e6, 0.0],
        [0.001, 0.002, 0.0015],
        [5, 10],
        [1.5, 2.5, 2.5, 1.5],
        [7.0, 1.0, 7.0, 1.0, 4.0],
    ]
    for _ in range(60):
        n = r.randint(2, 12)
        scale = r.choice([1.0, 10.0, 1000.0, 1e5])
        lst = [round(r.uniform(-scale, scale), r.choice([1, 2, 3, 6])) for _ in range(n)]
        if max(lst) - min(lst) < 1e-3:
            lst[0] += 1.0
        ins.append(lst)
    return [((x,), ref_P021(x)) for x in ins]


# ---- P044 ------------------------------------------------------------------
def ref_P044(x, base):
    if x == 0:
        return "0"
    out = []
    while x > 0:
        out.append(str(x % base))
        x //= base
    return "".join(reversed(out))


def cases_P044():
    r = _rng("P044")
    ins = [(8, 3), (8, 2), (7, 2), (0, 3), (0, 2), (0, 9), (1, 3), (1, 2), (2, 2), (9, 9), (8, 9), (10, 9),
           (100, 7), (255, 2), (1000, 5), (81, 3), (80, 3), (64, 8), (63, 8), (123456, 9),
           (10 ** 18, 2), (10 ** 18, 9), (2 ** 40, 3)]
    for _ in range(80):
        ins.append((r.choice([r.randint(0, 20), r.randint(0, 1000), r.randint(0, 10 ** 7)]), r.randint(2, 9)))
    return [(a, ref_P044(*a)) for a in ins]


# ---- P045 ------------------------------------------------------------------
def cases_P045():
    r = _rng("P045")
    ins = [(5, 3), (10.5, 3.5), (2, 2), (1, 1), (4, 5), (3, 4), (7, 2), (0.5, 0.5), (100, 100), (12, 7),
           (3.3, 2.2), (1000000, 3), (9, 9), (6, 10), (2.5, 4)]
    for _ in range(50):
        if r.random() < 0.5:
            ins.append((r.randint(1, 200), r.randint(1, 200)))
        else:
            ins.append((round(r.uniform(0.1, 300), r.choice([1, 2, 3])), round(r.uniform(0.1, 300), r.choice([1, 2, 3]))))
    return [(a, a[0] * a[1] / 2.0) for a in ins]


# ---- P049 ------------------------------------------------------------------
def cases_P049():
    r = _rng("P049")
    ins = [(3, 5), (1101, 101), (0, 101), (3, 11), (100, 101), (0, 1), (19, 2), (5, 1), (1, 2), (0, 2), (1, 1),
           (10, 1024), (10, 1000), (64, 1000003), (1000, 7), (999, 2), (30, 1000000007), (2000, 13),
           (100000, 97), (100000, 2 ** 31 - 1), (500000, 1000003)]
    for _ in range(60):
        ins.append((r.choice([r.randint(0, 30), r.randint(0, 3000), r.randint(0, 30000)]),
                    r.choice([r.randint(1, 20), r.randint(1, 1000), r.randint(1, 10 ** 6)])))
    return [(a, pow(2, a[0], a[1])) for a in ins]


# ---- P051 ------------------------------------------------------------------
def ref_P051(t):
    return "".join(c for c in t if c not in "aeiouAEIOU")


def cases_P051():
    r = _rng("P051")
    ins = ["", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd", "ybcd", "YyYy", "AEIOUaeiou", "bcdfg",
           "Hello, World!", "The quick brown fox jumps over the lazy dog", "  ", "a e i o u", "123 abc 456",
           "\n\n", "xyz", "queueing", "rhythm", "AbEcIdOfU", "e", "B", "Python is fun; isn't it?",
           "a" * 1000 + "b" * 1000]
    alpha = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    alpha_all = alpha + "0123456789 .,;:!?'-_\n\t"
    for _ in range(60):
        pool = r.choice([alpha, alpha_all, "aeiouAEIOUbcdBCD y"])
        ins.append("".join(r.choice(pool) for _ in range(r.randint(0, 40))))
    return [((s,), ref_P051(s)) for s in ins]


# ---- P068 ------------------------------------------------------------------
def ref_P068(arr):
    best = None
    for i, v in enumerate(arr):
        if v % 2 == 0 and (best is None or v < best[0]):
            best = [v, i]
    return best if best is not None else []


def cases_P068():
    r = _rng("P068")
    ins = [[4, 2, 3], [1, 2, 3], [], [5, 0, 3, 0, 4, 2], [10000, 1, 1, 7, 1, 1], [1], [2], [0], [1, 3, 5, 7],
           [2, 2, 2], [8, 6, 4, 2, 0], [0, 0], [7, 4, 7, 4], [3, 1, 4, 1, 5, 9, 2, 6], [1, 1, 1, 2], [6, 5, 5, 5],
           [1001, 1002], [1002, 1001, 1000], [2000, 3000], [10 ** 9, 10 ** 9 + 1], [10 ** 12 + 1, 10 ** 12],
           [5, 7, 9, 11, 13, 15, 17, 19, 21, 4], [4, 5, 7, 9, 11, 13, 15, 17, 19, 21], [9, 3, 2, 8, 2, 6]]
    for _ in range(80):
        n = r.randint(1, 15)
        hi = r.choice([3, 10, 100, 5000, 10 ** 6])
        ins.append([r.randint(0, hi) for _ in range(n)])
    for _ in range(10):
        n = r.randint(2, 15)
        ins.append([2 * r.randint(0, 50) + 1 for _ in range(n)])
    ins.append([r.randint(0, 20000) for _ in range(10000)])
    ins.append([2 * r.randint(0, 20000) + 1 for _ in range(9999)] + [20000])
    ins.append([20000] + [2 * r.randint(0, 20000) + 1 for _ in range(9999)])
    return [((x,), ref_P068(x)) for x in ins]


# ---- P079 ------------------------------------------------------------------
def cases_P079():
    r = _rng("P079")
    ins = [15, 32, 0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 16, 31, 63, 64, 100, 255, 256, 1000, 1023, 1024,
           65535, 10 ** 6, 2 ** 31, 2 ** 40 + 1, 10 ** 18]
    for _ in range(50):
        ins.append(r.choice([r.randint(0, 64), r.randint(0, 10 ** 5), r.randint(0, 10 ** 12)]))
    return [((n,), "db" + bin(n)[2:] + "db") for n in ins]


# ---- P087 ------------------------------------------------------------------
def ref_P087(lst, x):
    res = []
    for i, row in enumerate(lst):
        for j in range(len(row) - 1, -1, -1):
            if row[j] == x:
                res.append((i, j))
    return res


def cases_P087():
    r = _rng("P087")
    ins = [
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([], 1),
        ([[], [1], [1, 2, 3]], 3),
        ([[]], 1),
        ([[], [], []], 1),
        ([[1]], 1),
        ([[1]], 2),
        ([[1, 1, 1]], 1),
        ([[1, 1], [1, 1]], 1),
        ([[2, 2, 2], [2], [2, 2]], 2),
        ([[5, 4, 3], [3, 4, 5], [], [3]], 3),
        ([[1, 2], [3, 4], [5, 6]], 7),
        ([[0, 0, 0, 0]], 0),
        ([[1, 2, 3], [], [3, 2, 1], [1, 2, 3, 3, 3]], 3),
        ([[-1, 2, -1], [-1]], -1),
        ([[10, 20], [20, 10, 20]], 20),
    ]
    for _ in range(80):
        rows = r.randint(0, 7)
        hi = r.choice([1, 2, 4, 9])
        lst = [[r.randint(0, hi) for _ in range(r.randint(0, 8))] for _ in range(rows)]
        ins.append((lst, r.randint(0, hi + 1)))
    big = [[r.randint(0, 3) for _ in range(r.randint(0, 40))] for _ in range(100)]
    ins.append((big, 2))
    return [(a, ref_P087(*a)) for a in ins]


# ---- P091 ------------------------------------------------------------------
def ref_P091(s):
    import re
    return sum(1 for t in re.split(r"[.?!]\s*", s) if t[0:2] == "I ")


_P091_WORDS = ["Hello", "world", "The", "sky", "is", "blue", "I", "I", "I", "love", "this", "weather", "am",
               "bored", "Is", "In", "it", "i", "IT", "Iron", "you", "did", "once", "and", "was", "amazing",
               "we", "They", "a", "going", "to", "think"]


def cases_P091():
    r = _rng("P091")
    ins = [
        "Hello world",
        "The sky is blue. The sun is shining. I love this weather",
        "I",
        "I am bored",
        "I am bored.",
        "Have you ever gone skydiving before? I did it once and it was amazing.",
        "I. I. I.",
        "Hello. I",
        "Hello! I am here! I am there? I am nowhere.",
        "I love it. I hate it! I need it? I want it",
        "i am bored. I am Bored",
        "Is this boring? I think so",
        "Is bored. I am not",
        "Wow... I am bored",
        "",
        ".",
        "...",
        "?!",
        "Hello.I am here",
        "Hello.   I am here",
        "I am. I am. I am. I am.",
        "I   am many spaces",
        "He said I am here. I am",
        "Is I. I a",
        "IT is. I t",
        "I.",
        "Me. I",
        "I I I I I",
        "a. I b. c! I d? I e",
        "I am I. I am I? I am I!",
        "Hi , I am. I am .",
    ]
    for _ in range(80):
        nsent = r.randint(1, 6)
        parts = []
        for k in range(nsent):
            nw = r.randint(1, 6)
            ws = [r.choice(_P091_WORDS) for _ in range(nw)]
            if r.random() < 0.5:
                ws[0] = "I"
            if nw == 1 and ws[0] == "I" and r.random() < 0.5:
                ws.append(r.choice(["am", "love"]))
            parts.append(" ".join(ws))
        s = parts[0]
        for p in parts[1:]:
            s += r.choice(".?!") + " " * r.choice([0, 1, 1, 1, 2, 3]) + p
        if r.random() < 0.4:
            s += r.choice([".", "?", "!", "!!", "...", ". ", "? "])
        ins.append(s)
    return [((s,), ref_P091(s)) for s in ins]


# ---- P097 ------------------------------------------------------------------
def cases_P097():
    r = _rng("P097")
    ins = [(148, 412), (19, 28), (2020, 1851), (14, -15), (-6, -9), (0, 0), (0, 5), (5, 0), (-1, 1), (-10, 7),
           (9, 9), (-9, -9), (-19, 28), (19, -28), (-148, 412), (123456789, 987654321), (-123456789, -987654321),
           (10, 10), (100, -100), (-5, 5), (7, -3), (-13, 13), (1, 1), (-21, 34), (65, -45)]
    for _ in range(80):
        ins.append((r.choice([r.randint(-20, 20), r.randint(-1000, 1000), r.randint(-10 ** 9, 10 ** 9)]),
                    r.choice([r.randint(-20, 20), r.randint(-1000, 1000), r.randint(-10 ** 9, 10 ** 9)])))
    return [(a, (abs(a[0]) % 10) * (abs(a[1]) % 10)) for a in ins]


# ---- P108 ------------------------------------------------------------------
def _dsum(n):
    neg = n < 0
    ds = [int(c) for c in str(abs(n))]
    if neg:
        ds[0] = -ds[0]
    return sum(ds)


def ref_P108(arr):
    return sum(1 for v in arr if _dsum(v) > 0)


def cases_P108():
    r = _rng("P108")
    ins = [[], [-1, 11, -11], [1, 1, 2], [-1, -2, 0], [12, 23, 34, -45, -56, 0], [0], [0, 0], [-10], [10],
           [-11], [11], [-12], [-21], [-100], [100], [-101], [-111], [-99], [99], [-19], [-91], [-123], [-129],
           [-1234], [-9, 9, -9], [123456789, -123456789], [-5, 5, -50, 50, -55, 55], [7], [-7],
           [-1000000], [-1000001], [-1000009], [2 ** 40, -(2 ** 40)], [-18, -27, 36, -45, 54]]
    for _ in range(80):
        n = r.randint(0, 12)
        hi = r.choice([9, 99, 1000, 10 ** 6, 10 ** 12])
        ins.append([r.randint(-hi, hi) for _ in range(n)])
    return [((x,), ref_P108(x)) for x in ins]


# ---- P117 ------------------------------------------------------------------
def ref_P117(s, n):
    return [w for w in s.split() if sum(1 for c in w if c.lower() not in "aeiou") == n]


def cases_P117():
    r = _rng("P117")
    ins = [
        ("Mary had a little lamb", 4), ("Mary had a little lamb", 3), ("simple white space", 2),
        ("Hello world", 4), ("Uncle sam", 3), ("", 4), ("", 0), ("a e i o u", 0), ("a  a   a", 0),
        ("  a  b  ", 0), ("  a  b  ", 1), ("abc  def", 3), ("Mary  had a little lamb", 3),
        (" Mary had", 3), ("Mary had ", 3), ("Hello World", 4), ("HELLO WORLD", 3), ("hELLO wORLD", 4),
        ("rhythm", 6), ("yes why", 2), ("yes why", 1), ("AEIOU aeiou", 0), ("bcd BCD", 3), ("a", 0), ("a", 1),
        ("b", 1), ("b", 0), ("   ", 0), ("   ", 1), ("The quick brown fox jumps over the lazy dog", 3),
        ("The quick brown fox jumps over the lazy dog", 2), ("Python isp a popular programming language", 0),
    ]
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    vow = "aeiouAEIOU"
    for _ in range(80):
        nw = r.randint(0, 8)
        words = []
        for _ in range(nw):
            pool = r.choice([letters, vow + "bcd", letters])
            words.append("".join(r.choice(pool) for _ in range(r.randint(1, 8))))
        mode = r.random()
        if mode < 0.5:
            s = " ".join(words)
        else:
            s = " " * r.choice([0, 0, 1, 2])
            for w in words:
                s += w + " " * r.randint(1, 3)
            if r.random() < 0.5:
                s = s.rstrip(" ")
        ins.append((s, r.randint(0, 8)))
    return [(a, ref_P117(*a)) for a in ins]


# ---- P122 ------------------------------------------------------------------
def ref_P122(arr, k):
    return sum(v for v in arr[:k] if abs(v) < 100)


def cases_P122():
    r = _rng("P122")
    ins = [
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
        ([-100, -89, -77, -55, 900, -44, -22, -11], 7),
        ([-99, -88, -77, -66, -55, -44, -33, -22, -11], 5),
        ([1], 1), ([100], 1), ([99], 1), ([-99], 1), ([-100], 1), ([0], 1), ([-9], 1), ([-10], 1), ([10], 1),
        ([1, 2, 3], 3), ([1, 2, 3], 1), ([1, 2, 3], 2), ([1000, 2000, 5], 3), ([1000, 2000, 5], 2),
        ([5, 100, 5], 3), ([5, 99, 5, 100], 4), ([-5, -99, -100, -101], 4), ([-5, -99, -100, -101], 2),
        ([100, 101, 102], 3), ([99, -99, 98, -98], 4), ([12345, 12, 1234], 3), ([12345, 12, 1234], 2),
        ([-1000, 1000, 50, -50], 4), ([10 ** 6, -10 ** 6, 7], 3),
    ]
    for _ in range(80):
        n = r.randint(1, 20)
        hi = r.choice([9, 99, 150, 1000, 10 ** 6])
        arr = [r.randint(-hi, hi) for _ in range(n)]
        ins.append((arr, r.randint(1, n)))
    for _ in range(5):
        arr = [r.randint(-300, 300) for _ in range(100)]
        ins.append((arr, r.randint(1, 100)))
    ins.append(([r.randint(-300, 300) for _ in range(100)], 100))
    return [(a, ref_P122(*a)) for a in ins]


# ---- P129 ------------------------------------------------------------------
def ref_P129(grid, k):
    n = len(grid)
    pr = pc = None
    for i in range(n):
        for j in range(n):
            if grid[i][j] == 1:
                pr, pc = i, j
    m = min(grid[i][j] for i, j in ((pr - 1, pc), (pr + 1, pc), (pr, pc - 1), (pr, pc + 1))
            if 0 <= i < n and 0 <= j < n)
    return [1 if t % 2 == 0 else m for t in range(k)]


def cases_P129():
    r = _rng("P129")
    ins = [
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3),
        ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
        ([[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16]], 4),
        ([[6, 4, 13, 10], [5, 7, 12, 1], [3, 16, 11, 15], [8, 14, 9, 2]], 7),
        ([[8, 14, 9, 2], [6, 4, 13, 15], [5, 7, 1, 12], [3, 10, 11, 16]], 5),
        ([[11, 8, 7, 2], [5, 16, 14, 4], [9, 3, 15, 6], [12, 13, 10, 1]], 9),
        ([[12, 13, 10, 1], [9, 3, 15, 6], [5, 16, 14, 4], [11, 8, 7, 2]], 12),
        ([[2, 7, 4], [3, 1, 5], [6, 8, 9]], 8),
        ([[6, 1, 5], [3, 8, 9], [2, 7, 4]], 8),
        ([[1, 2], [3, 4]], 10),
        ([[1, 3], [4, 2]], 10),
        ([[1, 2], [3, 4]], 1),
        ([[4, 3], [2, 1]], 2),
        ([[4, 3], [2, 1]], 5),
        ([[2, 1], [3, 4]], 7),
        ([[3, 4], [1, 2]], 3),
        ([[9, 8, 7], [6, 5, 4], [3, 2, 1]], 4),
        ([[9, 8, 7], [6, 1, 4], [3, 2, 5]], 6),
        ([[2, 3, 4], [5, 6, 7], [8, 9, 1]], 9),
        ([[1, 5, 6], [2, 7, 8], [3, 4, 9]], 5),
    ]
    for _ in range(60):
        n = r.randint(2, 5)
        vals = list(range(1, n * n + 1))
        r.shuffle(vals)
        grid = [vals[i * n:(i + 1) * n] for i in range(n)]
        k = r.choice([r.randint(1, 4), r.randint(1, 8), r.randint(1, 12)])
        ins.append((grid, k))
    return [(a, ref_P129(*a)) for a in ins]


# ---- P140 ------------------------------------------------------------------
def ref_P140(text):
    import re
    return re.sub(r" {3,}", "-", text).replace(" ", "_")


def cases_P140():
    r = _rng("P140")
    ins = ["Example", "Example 1", " Example 2", " Example   3", "Hey    there!", "Mudasir Hanif ", "", " ", "  ",
           "   ", "    ", "a b", "a  b", "a   b", "a    b", "a     b", "a  b   c    d", "  a", "   a", "a  ", "a   ",
           "a b c d", "a  b  c", "   a   b   ", "     ", "x y  z   w", "Hello World", "Hello  World", "Hello   World",
           "a_b c", "a-b  c", "a\tb c", "a\nb   c", " a b ", "a" * 50, " " * 50, "a" + " " * 10 + "b",
           "  a   b    c     d      e"]
    for _ in range(80):
        out = []
        for _ in range(r.randint(0, 8)):
            out.append("".join(r.choice("abcXYZ019.,_-!") for _ in range(r.randint(1, 4))))
            out.append(" " * r.choice([0, 1, 1, 2, 2, 3, 4, 7]))
        s = "".join(out)
        if r.random() < 0.3:
            s = " " * r.randint(0, 5) + s
        ins.append(s)
    return [((s,), ref_P140(s)) for s in ins]


# ---- P142 ------------------------------------------------------------------
def ref_P142(lst):
    t = 0
    for i, v in enumerate(lst):
        if i % 3 == 0:
            t += v * v
        elif i % 4 == 0:
            t += v ** 3
        else:
            t += v
    return t


def cases_P142():
    r = _rng("P142")
    ins = [[1, 2, 3], [], [-1, -5, 2, -1, -5], [1], [2], [-3], [0], [1, 1], [1, 1, 1, 1], [1, 1, 1, 1, 1],
           [2, 2, 2, 2, 2], [1, 2, 3, 4, 5, 6, 7, 8, 9], [-1, -2, -3, -4, -5, -6, -7, -8, -9],
           [1] * 13, [2] * 13, [0] * 10, [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13],
           [-1, -1, -1, -1, -1, -1, -1, -1, -1], [100, -100, 100, -100, 100], [5, 4, 3, 2, 1, 0, -1, -2, -3, -4, -5],
           [3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3]]
    for _ in range(80):
        n = r.randint(0, 25)
        hi = r.choice([3, 10, 100, 1000])
        ins.append([r.randint(-hi, hi) for _ in range(n)])
    ins.append([r.randint(-50, 50) for _ in range(1000)])
    return [((x,), ref_P142(x)) for x in ins]


# ---- P148 ------------------------------------------------------------------
_PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")


def ref_P148(a, b):
    if a not in _PLANETS or b not in _PLANETS:
        return ()
    i, j = _PLANETS.index(a), _PLANETS.index(b)
    if i > j:
        i, j = j, i
    return tuple(_PLANETS[i + 1:j])


def cases_P148():
    r = _rng("P148")
    ins = [("Jupiter", "Neptune"), ("Earth", "Mercury"), ("Mercury", "Uranus")]
    for a in _PLANETS:
        for b in _PLANETS:
            ins.append((a, b))
    bad = ["Pluto", "earth", "EARTH", "", "Sun", "Moon", " Earth", "Earth ", "mercury", "Neptun", "Venus2", "Ceres"]
    for b in bad:
        ins.append((b, "Earth"))
        ins.append(("Earth", b))
        ins.append((b, b))
    ins.append(("Pluto", "Sun"))
    ins.append(("Neptune", "Pluto"))
    ins.append(("Mercury", "Neptune"))
    ins.append(("Neptune", "Mercury"))
    return [(a, ref_P148(*a)) for a in ins]


# ---- P150 ------------------------------------------------------------------
def _is_prime(n):
    if n < 2:
        return False
    i = 2
    while i * i <= n:
        if n % i == 0:
            return False
        i += 1
    return True


def cases_P150():
    r = _rng("P150")
    ns = [7, 15, -2, 0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 13, 17, 19, 23, 25, 27, 29, 31, 37, 49, 51, 91, 97, 100,
          101, 121, 127, 169, 221, 223, 289, 997, 1000, 7919, 7921, 10007, 10009, 100003, 100007, 1000003,
          1000001, 999983, -1, -3, -7, -11, -13, -100, -97, 1000000, 5000011, 5000009]
    ins = []
    for n in ns:
        ins.append((n, r.randint(-100, 100), r.randint(-100, 100)))
    ins.append((7, 34, 12))
    ins.append((15, 8, 5))
    ins.append((2, 1, 0))
    ins.append((1, 1, 0))
    ins.append((0, 0, 1))
    ins.append((-2, 0, 1))
    ins.append((13, 5, 5))
    ins.append((12, 5, 5))
    for _ in range(40):
        n = r.choice([r.randint(-20, 100), r.randint(0, 5000), r.randint(0, 10 ** 6)])
        ins.append((n, r.randint(-1000, 1000), r.randint(-1000, 1000)))
    return [(a, a[1] if _is_prime(a[0]) else a[2]) for a in ins]


CASES = {
    "P001": cases_P001, "P003": cases_P003, "P021": cases_P021, "P044": cases_P044, "P045": cases_P045,
    "P049": cases_P049, "P051": cases_P051, "P068": cases_P068, "P079": cases_P079, "P087": cases_P087,
    "P091": cases_P091, "P097": cases_P097, "P108": cases_P108, "P117": cases_P117, "P122": cases_P122,
    "P129": cases_P129, "P140": cases_P140, "P142": cases_P142, "P148": cases_P148, "P150": cases_P150,
}

# --------------------------------------------------------------------------- #
# driver
# --------------------------------------------------------------------------- #


def run_detail(task_id, code):
    """Return (verdict, detail). Never raises."""
    tmp = None
    try:
        if task_id not in CASES or not isinstance(code, str):
            return "FAIL", "unknown task or non-string code"
        cases = CASES[task_id]()
        tmp = tempfile.mkdtemp(prefix="grader_")
        with open(os.path.join(tmp, "runner.py"), "w") as f:
            f.write(_RUNNER)
        with open(os.path.join(tmp, "cases.pkl"), "wb") as f:
            pickle.dump({"fname": FUNC_NAMES[task_id], "cases": cases,
                         "per_call": PER_CALL_TIMEOUT, "load_t": LOAD_TIMEOUT}, f)
        with open(os.path.join(tmp, "sub.txt"), "w", encoding="utf-8", errors="surrogatepass") as f:
            f.write(code)
        env = dict(os.environ)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONHASHSEED"] = "0"
        proc = subprocess.Popen(
            [sys.executable, os.path.join(tmp, "runner.py"), tmp, str(MEM_LIMIT)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            cwd=tmp, env=env, start_new_session=True,
        )
        try:
            proc.wait(timeout=TOTAL_TIMEOUT)
        except subprocess.TimeoutExpired:
            _kill_group(proc)
            return "FAIL", "total timeout"
        _kill_group(proc)  # reap stray children the submission may have started
        res_path = os.path.join(tmp, "result.json")
        if not os.path.exists(res_path):
            return "FAIL", "no result (crash / killed), rc=%s" % proc.returncode
        with open(res_path) as f:
            res = json.load(f)
        return ("PASS" if res.get("ok") is True else "FAIL"), str(res.get("why"))
    except BaseException as e:  # the grader itself must never raise
        return "FAIL", "grader error: %r" % (e,)
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def _kill_group(proc):
    try:
        os.killpg(proc.pid, 9)
    except BaseException:
        pass
    try:
        proc.kill()
    except BaseException:
        pass
    try:
        proc.wait(timeout=2)
    except BaseException:
        pass


def verify(task_id, code):
    try:
        return run_detail(task_id, code)[0]
    except BaseException:
        return "FAIL"


if __name__ == "__main__":
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding="utf-8") as fh:
            print(run_detail(sys.argv[1], fh.read()))
