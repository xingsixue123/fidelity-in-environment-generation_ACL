"""Hidden grader for the batch_0 function-level tasks.

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

The submission is written to a temp dir and executed in a separate interpreter
(`sys.executable -I`) by a small harness.  The harness imports the submission
(never in this process), calls the target function on a fixed, seeded list of
test inputs and writes a type-tagged JSON encoding of every result to a file.
All comparisons against the reference implementations happen here, in the
grader process.  See DECISIONS.md for the per-task decisions (valid inputs,
comparison rules, time limits).

Compatible with Python 3.10 - 3.12, standard library only.
"""
import copy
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

try:  # the grader itself may be asked to handle huge ints
    sys.set_int_max_str_digits(0)
except Exception:  # pragma: no cover
    pass

# --------------------------------------------------------------------------
# configuration
# --------------------------------------------------------------------------
TOTAL_TIMEOUT = 20.0          # seconds for the whole submission subprocess
MEM_LIMIT = 4 << 30           # address-space limit for the subprocess
RECURSION_LIMIT = 20000       # P068 allows 10000 nodes -> allow plain recursion

# --------------------------------------------------------------------------
# result encoding (shared by harness and grader)
# --------------------------------------------------------------------------
COMMON_SRC = r'''
import sys

def enc(x, _d=0):
    """Type-tagged, JSON-safe snapshot of a value."""
    if _d > 60:
        return {"t": "o", "v": "too deep"}
    np = sys.modules.get("numpy")
    if np is not None:
        try:
            if isinstance(x, np.generic):
                x = x.item()
        except Exception:
            pass
    if x is None:
        return {"t": "n"}
    if isinstance(x, bool):
        return {"t": "b", "v": bool(x)}
    if isinstance(x, int):
        return {"t": "i", "v": str(int(x))}
    if isinstance(x, float):
        return {"t": "f", "v": repr(float(x))}
    if isinstance(x, str):
        return {"t": "s", "v": str.__str__(x)}
    if isinstance(x, list):
        return {"t": "l", "v": [enc(e, _d + 1) for e in list(x)]}
    if isinstance(x, tuple):
        return {"t": "u", "v": [enc(e, _d + 1) for e in tuple(x)]}
    return {"t": "o", "v": type(x).__name__}
'''

_ns = {}
exec(COMMON_SRC, _ns)
enc = _ns["enc"]

HARNESS_SRC = COMMON_SRC + r'''
import builtins, copy, json, os, pickle, resource, traceback

def main():
    code_path, in_path, out_path, fname, mem, reclimit = sys.argv[1:7]
    try:
        sys.set_int_max_str_digits(0)
    except Exception:
        pass
    _open = builtins.open
    _dump = json.dump
    _deepcopy = copy.deepcopy
    _enc = enc
    with _open(in_path, "rb") as f:
        cases = pickle.load(f)
    with _open(code_path, "r", encoding="utf-8-sig") as f:
        code = f.read()

    def finish(obj):
        with _open(out_path, "w", encoding="utf-8") as f:
            _dump(obj, f)

    # silence the submission
    devnull = _open(os.devnull, "w")
    sys.stdout = devnull
    sys.stderr = devnull
    sys.stdin = _open(os.devnull, "r")

    try:
        m = int(mem)
        resource.setrlimit(resource.RLIMIT_AS, (m, m))
    except Exception:
        pass
    try:
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
    except Exception:
        pass
    sys.setrecursionlimit(int(reclimit))

    ns = {"__name__": "solution", "__file__": code_path, "__builtins__": builtins}
    try:
        compiled = compile(code, "<submission>", "exec")
    except BaseException as e:
        finish({"status": "compile_error", "msg": type(e).__name__})
        return
    try:
        exec(compiled, ns)
    except BaseException as e:   # tolerate failing demo code *after* the def
        pass
    fn = ns.get(fname)
    if not callable(fn):
        finish({"status": "no_function"})
        return

    results = []
    status = "ok"
    for args in cases:
        try:
            r = fn(*_deepcopy(args))
            results.append(_enc(r))
        except BaseException as e:
            status = "exception"
            results.append({"t": "x", "v": type(e).__name__})
            break
    finish({"status": status, "results": results})

main()
'''

# --------------------------------------------------------------------------
# comparison helpers
# --------------------------------------------------------------------------

def _num(a):
    """Numeric value of an encoded int/float (bool excluded) or None."""
    try:
        if a.get("t") == "f":
            return float(a["v"])
        if a.get("t") == "i":
            return float(int(a["v"]))
    except Exception:
        return None
    return None


def _close(a, e, tol):
    x = _num(a)
    if x is None or not math.isfinite(x):
        return False
    return abs(x - e) <= tol * max(1.0, abs(e))


def cmp_exact(act, exp):
    return act == enc(exp)


def cmp_number(tol):
    def f(act, exp):
        return _close(act, float(exp), tol)
    return f


def cmp_number_list(tol):
    def f(act, exp):
        if act.get("t") != "l" or len(act["v"]) != len(exp):
            return False
        return all(_close(a, float(e), tol) for a, e in zip(act["v"], exp))
    return f


# --------------------------------------------------------------------------
# reference implementations
# --------------------------------------------------------------------------

def ref_P001(s):
    out, cur, depth = [], [], 0
    for ch in s:
        if ch == " ":
            continue
        cur.append(ch)
        depth += 1 if ch == "(" else -1
        if depth == 0:
            out.append("".join(cur))
            cur = []
    return out


def ref_P003(ops):
    bal = 0
    for o in ops:
        bal += o
        if bal < 0:
            return True
    return False


def ref_P021(nums):
    lo, hi = min(nums), max(nums)
    return [(x - lo) / (hi - lo) for x in nums]


def ref_P044(x, base):
    digits = []
    while x > 0:
        digits.append(str(x % base))
        x //= base
    return "".join(reversed(digits))


def ref_P045(a, h):
    return a * h / 2.0


def ref_P049(n, p):
    return pow(2, n, p)


def ref_P051(text):
    return "".join(c for c in text if c not in "aeiouAEIOU")


def ref_P068(arr):
    best = None
    for i, v in enumerate(arr):
        if v % 2 == 0 and (best is None or v < best[0]):
            best = [v, i]
    return best if best is not None else []


def ref_P079(d):
    return "db" + bin(d)[2:] + "db"


def ref_P087(lst, x):
    res = [(i, j) for i, row in enumerate(lst) for j, v in enumerate(row) if v == x]
    res.sort(key=lambda t: (t[0], -t[1]))
    return res


def ref_P091(S):
    n = 0
    for seg in re.split(r"[.?!]", S):
        w = seg.split()
        if w and w[0] == "I":
            n += 1
    return n


def ref_P097(a, b):
    return (abs(a) % 10) * (abs(b) % 10)


def _signed_digit_sum(n):
    sign = -1 if n < 0 else 1
    ds = [int(c) for c in str(abs(n))]
    ds[0] *= sign
    return sum(ds)


def ref_P108(arr):
    return sum(1 for n in arr if _signed_digit_sum(n) > 0)


def ref_P117(s, n):
    return [w for w in s.split() if sum(1 for c in w if c not in "aeiouAEIOU") == n]


def ref_P122(arr, k):
    return sum(x for x in arr[:k] if len(str(abs(x))) <= 2)


def ref_P129(grid, k):
    N = len(grid)
    m = None
    for i in range(N):
        for j in range(N):
            if grid[i][j] == 1:
                nb = []
                for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    a, b = i + di, j + dj
                    if 0 <= a < N and 0 <= b < N:
                        nb.append(grid[a][b])
                m = min(nb)
    return [1 if t % 2 == 0 else m for t in range(k)]


def ref_P140(text):
    out, i, n = [], 0, len(text)
    while i < n:
        if text[i] == " ":
            j = i
            while j < n and text[j] == " ":
                j += 1
            out.append("-" if j - i > 2 else "_" * (j - i))
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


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


PLANETS = ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"]


def ref_P148(p1, p2):
    if p1 not in PLANETS or p2 not in PLANETS:
        return ()
    a, b = PLANETS.index(p1), PLANETS.index(p2)
    if a > b:
        a, b = b, a
    return tuple(PLANETS[a + 1:b])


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


def ref_P150(n, x, y):
    return x if _is_prime(n) else y


# --------------------------------------------------------------------------
# test-input generators (deterministic; every case is (args_list))
# --------------------------------------------------------------------------

def _rng(task_id):
    return random.Random("batch0-grader-" + task_id)


def _rand_prim_group(rng, depth):
    if depth <= 0:
        return "()"
    k = rng.choice([0, 0, 1, 1, 2, 3])
    return "(" + "".join(_rand_prim_group(rng, depth - 1) for _ in range(k)) + ")"


def _sprinkle(rng, s, style):
    if style == 0:
        return s
    out = []
    for ch in s:
        if style == 1:
            if rng.random() < 0.3:
                out.append(" " * rng.randint(1, 2))
        elif style == 2:
            if rng.random() < 0.7:
                out.append(" " * rng.randint(1, 3))
        out.append(ch)
    if style == 2 or rng.random() < 0.3:
        out.append(" " * rng.randint(0, 3))
    return "".join(out)


def gen_P001():
    rng = _rng("P001")
    cases = [
        "( ) (( )) (( )( ))",
        "(()()) ((())) () ((())()())",
        "() (()) ((())) (((())))",
        "(()(())((())))",
        "()", "(())", "()()()", "() ()", "(()) ()", "((((((()))))))",
        "(()())(())", "()(())()", " ( ) ", "  ()  ( ( ) )  ", "(  )(  )",
        "(()()()())()((()))",
    ]
    for _ in range(160):
        ng = rng.randint(1, 7)
        groups = [_rand_prim_group(rng, rng.randint(0, 5)) for _ in range(ng)]
        sep_style = rng.randint(0, 3)
        if sep_style == 0:
            s = "".join(groups)
        elif sep_style == 1:
            s = " ".join(groups)
        elif sep_style == 2:
            s = _sprinkle(rng, "".join(groups), 1)
        else:
            s = _sprinkle(rng, "".join(groups), 2)
        cases.append(s)
    return [[c] for c in cases]


def gen_P003():
    rng = _rng("P003")
    cases = [[1, 2, 3], [1, 2, -4, 5], [], [0], [-1], [1, -1], [1, -2], [-1, 1], [5, -5, 5, -5],
             [0, 0, 0], [3, -3, -1], [1, 2, -3, 1, 2, -3], [10, -10], [10, -11],
             [-5, 10, 10], [1, 1, 1, -3, 1], [100, -50, -50, 1], [100, -50, -51, 1]]
    for _ in range(60):  # arbitrary
        n = rng.randint(0, 25)
        cases.append([rng.randint(-10, 10) for _ in range(n)])
    for _ in range(50):  # never below zero (often touches zero)
        n = rng.randint(1, 30)
        bal, ops = 0, []
        for _ in range(n):
            if bal > 0 and rng.random() < 0.5:
                w = rng.randint(1, bal)
                ops.append(-w)
                bal -= w
            else:
                d = rng.randint(0, 9)
                ops.append(d)
                bal += d
        cases.append(ops)
    for _ in range(40):  # exactly one dip, somewhere
        n = rng.randint(1, 25)
        ops = [rng.randint(0, 6) for _ in range(n)]
        pos = rng.randrange(n)
        bal = sum(ops[:pos])
        ops[pos] = -(bal + rng.randint(1, 5))
        for i in range(pos + 1, n):
            ops[i] = abs(ops[i]) + 20
        cases.append(ops)
    cases.append([rng.randint(-3, 4) for _ in range(1000)])
    cases.append([1] * 500 + [-500] + [1] * 5)
    cases.append([1] * 500 + [-501])
    cases.append([10 ** 12, -10 ** 12, 1])
    cases.append([10 ** 12, -10 ** 12 - 1])
    return [[c] for c in cases]


def gen_P021():
    rng = _rng("P021")
    cases = [[1.0, 2.0, 3.0, 4.0, 5.0], [2.0, 49.9], [100.0, 49.9], [-1.0, 0.0], [0.0, 1.0],
             [5.0, 1.0, 3.0], [1.5, 2.5, 3.5], [-3.0, -2.0, -1.0], [10.0, 10.0, 20.0],
             [3.0, 3.0, 1.0, 1.0], [1000.5, 1001.5], [-50.0, 50.0, 0.0]]
    for _ in range(120):
        n = rng.randint(2, 30)
        style = rng.randint(0, 4)
        if style == 0:
            xs = [rng.uniform(-100, 100) for _ in range(n)]
        elif style == 1:
            xs = [float(rng.randint(-20, 20)) for _ in range(n)]
        elif style == 2:
            xs = [round(rng.uniform(-10, 10), 2) for _ in range(n)]
        elif style == 3:
            off = rng.choice([-1000.0, 500.0, 1000.0])
            xs = [off + rng.uniform(0, 3) for _ in range(n)]
        else:
            xs = [rng.uniform(1e-3, 1e3) for _ in range(n)]
        if max(xs) - min(xs) < 0.5:
            xs[0] = min(xs) - 1.0
        cases.append(xs)
    return [[c] for c in cases]


def gen_P044():
    rng = _rng("P044")
    cases = [(8, 3), (8, 2), (7, 2)]
    for b in range(2, 10):
        for x in list(range(1, 30)) + [63, 64, 65, 100, 255, 256, 1000, 4095, 4096]:
            cases.append((x, b))
    for _ in range(120):
        cases.append((rng.randint(1, 10 ** 6), rng.randint(2, 9)))
    for _ in range(25):
        cases.append((rng.randint(1, 10 ** 18), rng.randint(2, 9)))
    return [[x, b] for x, b in cases]


def gen_P045():
    rng = _rng("P045")
    cases = [(5, 3), (3, 5), (1, 1), (7, 3), (4, 3), (10, 10), (2, 1), (9, 9), (100, 1), (1, 99), (3, 7)]
    for _ in range(60):
        cases.append((rng.randint(1, 100), rng.randint(1, 100)))
    for _ in range(60):
        cases.append((round(rng.uniform(0.1, 100), rng.randint(0, 3)) or 1.0,
                      round(rng.uniform(0.1, 100), rng.randint(0, 3)) or 1.0))
    for _ in range(30):
        cases.append((rng.randint(1, 50), round(rng.uniform(0.5, 50), 2)))
        cases.append((round(rng.uniform(0.5, 50), 2), rng.randint(1, 50)))
    cases += [(12345, 6789), (0.5, 0.5), (1e6, 3.0)]
    return [[a, h] for a, h in cases]


def gen_P049():
    rng = _rng("P049")
    cases = [(3, 5), (1101, 101), (0, 101), (3, 11), (100, 101), (0, 2), (1, 2), (5, 2), (10, 1000),
             (7, 10), (64, 1000), (1000, 7), (62, 10 ** 9 + 7), (63, 2 ** 61 - 1), (1023, 97),
             (1024, 97), (1100, 1000), (2000, 13), (4, 16), (3, 3), (0, 3)]
    for _ in range(60):
        cases.append((rng.randint(0, 100), rng.randint(2, 200)))
    for _ in range(50):
        cases.append((rng.randint(0, 5000), rng.randint(2, 10 ** 6)))
    for _ in range(40):
        cases.append((rng.randint(0, 10000), rng.randint(2, 10 ** 12)))
    for _ in range(12):  # big n and big / awkward moduli (float- or fixed-width shortcuts break here)
        cases.append((rng.randint(1024, 10000), rng.choice([101, 10 ** 9 + 7, 998244353, 1000, 2 ** 31 - 1,
                                                            2 ** 61 - 1, rng.randint(2, 10 ** 15)])))
    for p in (10 ** 9 + 7, 1000003, 97, 2 ** 64 + 13):
        cases.append((10000, p))
    return [[n, p] for n, p in cases]


def gen_P051():
    rng = _rng("P051")
    cases = ["", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd", "AEIOUaeiou", "yY", "Hello, World!",
             "The quick brown fox jumps over the lazy dog", "THE QUICK BROWN FOX", "bcdfg", "BCDFG", " ",
             "a e i o u", "123 abc 456", "\n\n", "\ta\tb", "Programming Is Fun", "uUoOiIeEaA", "xyz", "Why?"]
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    vow = "aeiouAEIOU"
    cons = "".join(c for c in letters if c not in vow)
    punct = " \n\t.,;:!?-_()0123456789"
    for _ in range(120):
        n = rng.randint(0, 40)
        style = rng.randint(0, 3)
        if style == 0:
            s = "".join(rng.choice(letters + punct) for _ in range(n))
        elif style == 1:
            s = "".join(rng.choice(vow + "bcd ") for _ in range(n))
        elif style == 2:
            s = "".join(rng.choice(cons + punct) for _ in range(n))
        else:
            s = "".join(rng.choice(vow) for _ in range(n))
        cases.append(s)
    cases.append("".join(rng.choice(letters + punct) for _ in range(5000)))
    return [[c] for c in cases]


def gen_P068():
    rng = _rng("P068")
    cases = [[4, 2, 3], [1, 2, 3], [], [5, 0, 3, 0, 4, 2], [1], [2], [0], [1, 3, 5], [7, 7, 7, 6, 6],
             [2, 2, 2], [10, 8, 6, 4, 2], [2, 4, 6, 8], [3, 1, 4, 1, 5, 9, 2, 6], [0, 0, 0],
             [1, 0], [9, 8, 7], [100, 50, 51, 52, 50], [6, 4, 4, 6, 2, 2, 8], [1, 1, 1, 1, 2],
             [5, 6, 3, 2, 8, 2, 0, 1, 0]]
    for _ in range(100):
        n = rng.randint(1, 15)
        hi = rng.choice([5, 10, 30, 1000])
        cases.append([rng.randint(0, hi) for _ in range(n)])
    for _ in range(25):
        n = rng.randint(1, 15)
        cases.append([2 * rng.randint(0, 20) + 1 for _ in range(n)])
    for _ in range(25):  # evens only / minimum repeated
        n = rng.randint(2, 15)
        m = 2 * rng.randint(0, 5)
        arr = [m + 2 * rng.randint(0, 8) + (1 if rng.random() < 0.3 else 0) for _ in range(n)]
        arr[rng.randrange(n)] = m
        arr[rng.randrange(n)] = m
        cases.append(arr)
    big = [rng.randint(0, 10 ** 6) for _ in range(10000)]
    cases.append(big)
    cases.append([2 * rng.randint(0, 10 ** 5) + 1 for _ in range(10000)])
    cases.append([5] * 9999 + [4])
    cases.append([4] + [6] * 9999)
    return [[c] for c in cases]


def gen_P079():
    rng = _rng("P079")
    cases = list(range(0, 70)) + [100, 127, 128, 129, 255, 256, 1000, 1023, 1024, 4096, 65535, 65536]
    for _ in range(60):
        cases.append(rng.randint(0, 10 ** 6))
    for _ in range(25):
        cases.append(rng.randint(0, 2 ** 64))
    cases += [2 ** 100, 2 ** 100 - 1]
    return [[c] for c in cases]


def gen_P087():
    rng = _rng("P087")
    cases = [([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1), ([], 1),
             ([[], [1], [1, 2, 3]], 3), ([[]], 1), ([[], [], []], 0), ([[1]], 1), ([[1]], 2),
             ([[1, 1, 1]], 1), ([[1, 1], [1, 1]], 1), ([[5, 5], [], [5]], 5), ([[0, 1], [1, 0]], 0),
             ([[2, 3], [3, 2], [2, 3, 2]], 2), ([[7]], 7)]
    for _ in range(150):
        nrows = rng.randint(0, 7)
        hi = rng.choice([2, 3, 5, 9])
        lst = []
        for _ in range(nrows):
            ln = rng.choice([0, 1, 2, 3, 4, 5, 8, 12])
            lst.append([rng.randint(0, hi) for _ in range(ln)])
        x = rng.randint(0, hi + 1)
        cases.append((lst, x))
    lst = [[rng.randint(0, 3) for _ in range(rng.randint(0, 200))] for _ in range(60)]
    cases.append((lst, 2))
    return [[l, x] for l, x in cases]


_W_NORMAL = ["Hello", "world", "The", "sky", "is", "blue", "sun", "shining", "love", "this", "weather",
             "am", "bored", "today", "we", "go", "home", "You", "are", "late", "Wait", "what", "do", "you", "mean"]
_W_I_LIKE = ["It", "Is", "In", "If", "Ice", "Itself", "Inside", "Its", "Idea", "i", "am", "ill", "Ill", "hI",
             "iI", "II", "Island", "Iron"]


def gen_P091():
    rng = _rng("P091")
    cases = ["Hello world", "The sky is blue. The sun is shining. I love this weather",
             "I am bored", "I am bored.", "I am bored. I am bored. I am bored", "Is it? I think so! It is",
             "i am not. It is. Is it?", "Hello. I am here.", "Hi I am here", "What?! I know", "Wait... I know",
             "No. I do! I did? Not I", "The end. I", "I", "Really? I see.I see. I see",
             "Ice cream. Island time. In here. If so. Its mine. Itself."]
    cases = [c for c in cases if c not in ("I", "The end. I")]  # lone "I" sentence: ambiguous -> excluded
    delims = [".", ".", "?", "!"]
    for _ in range(220):
        ns = rng.randint(1, 6)
        parts = []
        for k in range(ns):
            nw = rng.randint(1, 6)
            words = []
            for _ in range(nw):
                r = rng.random()
                words.append(rng.choice(_W_NORMAL) if r < 0.6 else rng.choice(_W_I_LIKE))
            r = rng.random()
            if r < 0.40:
                words = ["I"] + words
            elif r < 0.50 and len(words) > 1:
                words[rng.randrange(1, len(words))] = "I"   # 'I' not at sentence start
            if words[0] == "I" and len(words) == 1:
                words.append(rng.choice(_W_NORMAL))
            parts.append(" ".join(words))
        s = parts[0]
        for k in range(1, len(parts)):
            d = rng.choice(delims)
            if rng.random() < 0.06:
                d += rng.choice([".", "!", "?"])
            sp = rng.choice(["", " ", " ", " ", "  "])
            s += d + sp + parts[k]
        if rng.random() < 0.55:
            s += rng.choice([".", "?", "!"])
            if rng.random() < 0.1:
                s += " "
        cases.append(s)
    return [[c] for c in cases]


def gen_P097():
    rng = _rng("P097")
    cases = [(148, 412), (19, 28), (2020, 1851), (14, -15), (0, 0), (0, 7), (7, 0), (1, 1), (9, 9), (10, 10),
             (-1, -1), (-9, 9), (-19, 28), (-148, 412), (148, -412), (-10, 5), (5, -10), (99, 99),
             (-99, -99), (123456789, 987654321), (10 ** 12 + 7, 10 ** 9 + 3), (-12, 34), (35, 45), (-35, 45)]
    for _ in range(100):
        cases.append((rng.randint(-1000, 1000), rng.randint(-1000, 1000)))
    for _ in range(40):
        cases.append((rng.randint(-10 ** 9, 10 ** 9), rng.randint(-10 ** 9, 10 ** 9)))
    for _ in range(20):
        cases.append((rng.randint(-9, 9), rng.randint(-9, 9)))
    return [[a, b] for a, b in cases]


def gen_P108():
    rng = _rng("P108")
    cases = [[], [-1, 11, -11], [1, 1, 2], [0], [-1], [1], [10], [-10], [-101], [-102], [101], [-123], [123],
             [-12, -23, -34], [0, 0, 0], [9, -9, 10, -10, 11, -11], [-19, 19], [-91, 91], [-100, 100],
             [-1, -2, -3], [-1, 1], [-11, -12, 12, 21], [-1000, -999, 999, 1000, 0],
             [-12345, 12345, -54321, -90000, 90000, -10001, 10001]]
    for _ in range(80):
        n = rng.randint(0, 15)
        cases.append([rng.randint(-200, 200) for _ in range(n)])
    for _ in range(30):
        n = rng.randint(1, 12)
        cases.append([rng.randint(-10 ** 6, 10 ** 6) for _ in range(n)])
    for _ in range(20):
        n = rng.randint(1, 12)
        cases.append([rng.randint(-12, 12) for _ in range(n)])
    cases.append([rng.randint(-10 ** 9, 10 ** 9) for _ in range(500)])
    return [[c] for c in cases]


def _rand_word(rng, ln, cons_bias):
    vow = "aeiouAEIOU"
    cons = "bcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ"
    return "".join(rng.choice(cons) if rng.random() < cons_bias else rng.choice(vow) for _ in range(ln))


def gen_P117():
    rng = _rng("P117")
    cases = [("Mary had a little lamb", 4), ("Mary had a little lamb", 3), ("simple white space", 2),
             ("Hello world", 4), ("Uncle sam", 3), ("", 4), ("", 1), ("a b c d e f", 1), ("Hello world", 1),
             ("Hello world", 3), ("Hello world", 5), ("Hello world", 2), ("a", 1), ("b", 1), ("B", 1),
             ("AEIOU bcdfg", 5), ("AEIOU bcdfg", 1), ("Why try fly", 3), ("YES yes", 2), ("rhythm", 6),
             ("  Mary   had  a little lamb  ", 4), ("  Mary   had  a little lamb  ", 3), ("   ", 1),
             ("Mary", 3), ("Mary", 2), ("UNCLE SAM", 3), ("xyz abc", 3), ("xyz abc", 2), ("aXb", 2)]
    for _ in range(200):
        nw = rng.randint(0, 8)
        words = [_rand_word(rng, rng.randint(1, 8), rng.choice([0.3, 0.55, 0.8])) for _ in range(nw)]
        sep = rng.choice([" ", " ", " ", "  "])
        s = sep.join(words)
        if rng.random() < 0.1:
            s = " " + s
        if rng.random() < 0.1:
            s = s + " "
        if words and rng.random() < 0.8:
            w = rng.choice(words)
            n = sum(1 for c in w if c not in "aeiouAEIOU")
            if n == 0:
                n = rng.randint(1, 5)
        else:
            n = rng.randint(1, 6)
        cases.append((s, n))
    return [[s, n] for s, n in cases]


def gen_P122():
    rng = _rng("P122")
    cases = [([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), ([1, -2, -3, 41, 57, 76, 87, 88, 99], 3),
             ([111, 121, 3, 4000, 5, 6], 2), ([11, 21, 3, 90, 5, 6, 7, 8, 9], 4), ([1], 1),
             ([100], 1), ([99], 1), ([10], 1), ([9], 1), ([0], 1), ([-5], 1), ([-100], 1),
             ([100, 99, 10, 9, 0], 5), ([100, 99, 10, 9, 0], 3), ([1, 2, 3, 4, 5], 2),
             ([1000, 2000, 3000, 4], 3), ([1000, 2000, 3000, 4], 4), ([-1, -2, 150, -150, 5], 5), ([-15], 1), ([-99, -10, -9, -100], 4), ([-15, 20, -30, 5], 3),
             ([5, 5, 5, 123456], 4), ([5, 5, 5, 123456], 3)]

    def val():
        r = rng.random()
        if r < 0.35:
            return rng.randint(0, 9)
        if r < 0.6:
            return rng.randint(10, 99)
        if r < 0.8:
            return rng.randint(100, 99999)
        if r < 0.9:
            return rng.randint(-99, 0)       # includes negative two-digit numbers (-10 .. -99)
        return -rng.randint(100, 99999)

    for _ in range(150):
        n = rng.randint(1, 20)
        arr = [val() for _ in range(n)]
        cases.append((arr, rng.randint(1, n)))
    for _ in range(10):
        n = rng.randint(80, 100)
        arr = [val() for _ in range(n)]
        cases.append((arr, rng.randint(1, n)))
    return [[a, k] for a, k in cases]


def gen_P129():
    rng = _rng("P129")
    cases = [([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3), ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
             ([[1, 2], [3, 4]], 1), ([[1, 2], [3, 4]], 2), ([[1, 2], [3, 4]], 3), ([[1, 3], [2, 4]], 4),
             ([[4, 3], [2, 1]], 5), ([[2, 4], [3, 1]], 6),
             ([[6, 4, 13, 10], [5, 7, 12, 1], [3, 16, 11, 15], [8, 14, 9, 2]], 7),
             ([[8, 14, 9, 2], [6, 4, 13, 15], [5, 7, 1, 12], [3, 10, 11, 16]], 5),
             ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 10), ([[9, 8, 7], [6, 1, 5], [4, 3, 2]], 6),
             ([[9, 8, 7], [6, 5, 4], [3, 2, 1]], 4), ([[2, 1, 3], [4, 5, 6], [7, 8, 9]], 4)]
    for _ in range(120):
        N = rng.choice([2, 2, 3, 3, 3, 4, 4, 5])
        vals = list(range(1, N * N + 1))
        rng.shuffle(vals)
        grid = [vals[i * N:(i + 1) * N] for i in range(N)]
        kmax = 10 if N <= 4 else 8
        cases.append((grid, rng.randint(1, kmax)))
    for N in (6, 7):
        vals = list(range(1, N * N + 1))
        rng.shuffle(vals)
        grid = [vals[i * N:(i + 1) * N] for i in range(N)]
        cases.append((grid, rng.randint(1, 6)))
    return [[g, k] for g, k in cases]


def gen_P140():
    rng = _rng("P140")
    cases = ["Example", "Example 1", " Example 2", " Example   3", "", " ", "  ", "   ", "    ", "a b", "a  b",
             "a   b", "a    b", "a b  c   d    e", "  a", "   a", "a  ", "a   ", "a ", " a ", "  a  ",
             "   a   ", "Mudasir Hanif ", "Yellow Yellow  Dirty  Fellow", "Exa   mple", "   Exa 1 2 2 mple",
             "a_b c-d", "a_ b", "a -b", "x  y  z  ", "x  y  z", " x y z ", "        ", "a" + " " * 10 + "b",
             "ab  cd   ef    gh     ij"]
    alpha = "abcXYZ019_-.,"
    for _ in range(200):
        n = rng.randint(0, 25)
        w = rng.choice([0.2, 0.4, 0.6])
        s = "".join(" " if rng.random() < w else rng.choice(alpha) for _ in range(n))
        cases.append(s)
    for _ in range(40):  # explicit run lengths, incl. leading/trailing runs
        k = rng.randint(1, 6)
        s = ""
        for _ in range(k):
            s += " " * rng.choice([0, 1, 2, 3, 4, 5]) + "".join(rng.choice(alpha) for _ in range(rng.randint(0, 3)))
        s += " " * rng.choice([0, 1, 2, 3, 4])
        cases.append(s)
    return [[c] for c in cases]


def gen_P142():
    rng = _rng("P142")
    cases = [[1, 2, 3], [], [-1, -5, 2, -1, -5], [0], [1], [-1], [2], [1, 1, 1, 1, 1], [1, 1, 1, 1, 1, 1, 1, 1, 1],
             [3, 2, 1, 0, 5, 4, 3, 2, 1, 0], [1, 2, 3, 4], [1, 2, 3, 4, 5], [5, 5, 5, 5, 5, 5, 5, 5, 5],
             [-3, -3, -3, -3, -3, -3, -3, -3, -3], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 7]]
    # index 12 is a multiple of 3 and of 4 -> must be squared, not cubed
    cases.append([1] * 12 + [3])
    cases.append([0] * 12 + [-3])
    cases.append([0] * 8 + [2] + [0] * 3 + [5])
    for _ in range(120):
        n = rng.randint(0, 30)
        cases.append([rng.randint(-20, 20) for _ in range(n)])
    for _ in range(20):
        n = rng.randint(1, 40)
        cases.append([rng.randint(-1000, 1000) for _ in range(n)])
    cases.append([rng.randint(-100, 100) for _ in range(500)])
    return [[c] for c in cases]


def gen_P148():
    cases = []
    for a in PLANETS:
        for b in PLANETS:
            cases.append((a, b))
    cases += [("Jupiter", "Neptune"), ("Earth", "Mercury"), ("Mercury", "Uranus"), ("Neptune", "Mercury"),
              ("Mercury", "Neptune")]
    bad = ["Pluto", "Sun", "Moon", "Foo", "", "Planet", "Ceres", "X", "Mars2", "Marss"]
    for b in bad:
        cases.append((b, "Earth"))
        cases.append(("Earth", b))
        cases.append((b, b))
    cases += [("Pluto", "Mercury"), ("Neptune", "Pluto"), ("Mercury", "Eris")]
    return [[a, b] for a, b in cases]


def gen_P150():
    rng = _rng("P150")
    primes_small = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97]
    cases = [(7, 34, 12), (15, 8, 5), (3, 33, 5212), (1259, 3, 52), (7919, -1, 12), (3609, 1245, 583),
             (91, 56, 129), (6, 34, 1234), (1, 2, 0), (2, 2, 0), (2, 5, 9), (4, 5, 9), (9, 1, 2), (25, 1, 2),
             (49, 1, 2), (121, 1, 2), (169, 1, 2), (1, 7, 8), (8, 7, 1), (97, 1, 2), (100, 1, 2),
             (104729, 1, 2), (104730, 1, 2), (99991, 3, 4), (99999, 3, 4), (1000003, 5, 6),
             (7, "x", "y"), (8, "x", "y"), (11, "yes", "no"), (12, "yes", "no"), (13, -5, -6), (14, -5, -6),
             (89, 0, 1), (90, 0, 1)]
    for p in primes_small:
        cases.append((p, 100 + p, -p))
        cases.append((p * p if p < 50 else p + 1, 100 + p, -p))
    for n in range(1, 120):
        cases.append((n, 1000 + n, 2000 + n))
    for _ in range(60):
        n = rng.randint(2, 100000)
        cases.append((n, rng.randint(-50, 50), rng.randint(51, 99)))
    # semiprimes with larger prime factors (defeat "check only small divisors")
    for _ in range(15):
        p, q = rng.choice(primes_small[5:]), rng.choice(primes_small[5:])
        cases.append((p * q, 1, 2))
    return [[n, x, y] for n, x, y in cases]


# --------------------------------------------------------------------------
# task table
# --------------------------------------------------------------------------
TASKS = {
    "P001": ("separate_paren_groups", gen_P001, ref_P001, cmp_exact),
    "P003": ("below_zero", gen_P003, ref_P003, cmp_exact),
    "P021": ("rescale_to_unit", gen_P021, ref_P021, cmp_number_list(1e-6)),
    "P044": ("change_base", gen_P044, ref_P044, cmp_exact),
    "P045": ("triangle_area", gen_P045, ref_P045, cmp_number(1e-9)),
    "P049": ("modp", gen_P049, ref_P049, cmp_exact),
    "P051": ("remove_vowels", gen_P051, ref_P051, cmp_exact),
    "P068": ("pluck", gen_P068, ref_P068, cmp_exact),
    "P079": ("decimal_to_binary", gen_P079, ref_P079, cmp_exact),
    "P087": ("get_row", gen_P087, ref_P087, cmp_exact),
    "P091": ("is_bored", gen_P091, ref_P091, cmp_exact),
    "P097": ("multiply", gen_P097, ref_P097, cmp_exact),
    "P108": ("count_nums", gen_P108, ref_P108, cmp_exact),
    "P117": ("select_words", gen_P117, ref_P117, cmp_exact),
    "P122": ("add_elements", gen_P122, ref_P122, cmp_exact),
    "P129": ("minPath", gen_P129, ref_P129, cmp_exact),
    "P140": ("fix_spaces", gen_P140, ref_P140, cmp_exact),
    "P142": ("sum_squares", gen_P142, ref_P142, cmp_exact),
    "P148": ("bf", gen_P148, ref_P148, cmp_exact),
    "P150": ("x_or_y", gen_P150, ref_P150, cmp_exact),
}


# --------------------------------------------------------------------------
# running a submission
# --------------------------------------------------------------------------

def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _run_submission(code, fname, cases):
    """Returns the harness' JSON result dict or None on crash/timeout."""
    import pickle
    tmp = tempfile.mkdtemp(prefix="b0grade_")
    try:
        code_path = os.path.join(tmp, "submission.py")
        harness_path = os.path.join(tmp, "harness.py")
        in_path = os.path.join(tmp, "cases.pkl")
        out_path = os.path.join(tmp, "result.json")
        work = os.path.join(tmp, "cwd")
        os.mkdir(work)
        with open(code_path, "w", encoding="utf-8", errors="surrogatepass") as f:
            f.write(code)
        with open(harness_path, "w", encoding="utf-8") as f:
            f.write(HARNESS_SRC)
        with open(in_path, "wb") as f:
            pickle.dump(cases, f)
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "HOME": work,
            "LANG": "C.UTF-8",
        }
        cmd = [sys.executable, "-I", harness_path, code_path, in_path, out_path, fname,
               str(MEM_LIMIT), str(RECURSION_LIMIT)]
        proc = subprocess.Popen(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                start_new_session=True)
        try:
            proc.wait(timeout=TOTAL_TIMEOUT)
        except subprocess.TimeoutExpired:
            _kill_group(proc)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
            return None
        finally:
            # make sure no stray child processes survive
            _kill_group(proc)
        if not os.path.exists(out_path):
            return None
        with open(out_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def verify(task_id, code):
    try:
        if task_id not in TASKS or not isinstance(code, str):
            return "FAIL"
        fname, gen, ref, cmp = TASKS[task_id]
        cases = gen()
        expected = [ref(*copy.deepcopy(args)) for args in cases]
        res = _run_submission(code, fname, cases)
        if not isinstance(res, dict) or res.get("status") != "ok":
            return "FAIL"
        results = res.get("results")
        if not isinstance(results, list) or len(results) != len(cases):
            return "FAIL"
        for act, exp in zip(results, expected):
            if not cmp(act, exp):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"


if __name__ == "__main__":  # tiny CLI: verifier.py TASK_ID file.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding="utf-8") as _f:
            print(verify(sys.argv[1], _f.read()))
