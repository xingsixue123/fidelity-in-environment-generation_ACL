"""Hidden grader for 20 function-level tasks (HumanEval-style, EvalPlus-like test sets).

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design (see DECISIONS.md for the per-task decisions):
  * the grader process never executes submitted code;
  * for each call the grader builds the test cases (arguments + expected value, the latter from
    an independent reference implementation written here), pickles them, and starts a fresh
    subprocess (sys.executable) that execs the submission as a standalone program, then runs
    all cases with a per-call alarm; the subprocess writes a small JSON verdict file;
  * anything abnormal (syntax/load error, missing function, exception, wrong value, timeout,
    crash, no verdict file) is a FAIL.
"""
import json
import math
import os
import pickle
import random
import re
import signal
import subprocess
import sys
import tempfile

__all__ = ["verify", "verify_detail"]

TOTAL_TIMEOUT = 20.0      # wall-clock limit for the whole subprocess (seconds)
PER_CALL_TIMEOUT = 5.0    # limit for loading the program and for each single test call
MEM_LIMIT = 4 * 1024 ** 3  # address-space limit of the subprocess

# --------------------------------------------------------------------------------------------
# Runner executed in the subprocess
# --------------------------------------------------------------------------------------------
_RUNNER = r'''
import sys, os, pickle, json, copy, signal

def _write(path, obj):
    with open(path, "w") as f:
        json.dump(obj, f)
        f.flush()
        os.fsync(f.fileno())

class _Timeout(BaseException):
    pass

def _alarm(signum, frame):
    raise _Timeout()

def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)

def _close(a, b):
    # same rule as numpy.allclose(a, b, rtol=1e-7, atol=1e-6)
    try:
        return abs(a - b) <= 1e-6 + 1e-7 * abs(b)
    except Exception:
        return False

def _match(kind, out, exp):
    if kind == "float":
        if out == exp:
            return True
        return _is_num(out) and _close(out, exp)
    if kind == "floatlist":
        if type(out) is not list or len(out) != len(exp):
            return False
        for a, b in zip(out, exp):
            if not (a == b or (_is_num(a) and _close(a, b))):
                return False
        return True
    return bool(out == exp)

def _short(x, n=200):
    try:
        s = repr(x)
    except BaseException:
        s = "<unrepresentable>"
    return s if len(s) <= n else s[:n] + "..."

def main():
    case_file, code_file, out_file, per_call = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
    mem_limit = int(sys.argv[5])
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (mem_limit, mem_limit))
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024 * 1024, 64 * 1024 * 1024))
    except Exception:
        pass
    with open(case_file, "rb") as f:
        spec = pickle.load(f)
    with open(code_file, "rb") as f:
        code = f.read().decode("utf-8", "replace")
    sys.argv = ["solution"]
    real_stdout, real_stderr = sys.stdout, sys.stderr
    devnull = open(os.devnull, "w")
    sys.stdout = devnull
    sys.stderr = devnull
    try:
        sys.stdin = open(os.devnull, "r")
    except Exception:
        pass
    signal.signal(signal.SIGALRM, _alarm)
    g = {"__name__": "solution", "__builtins__": __builtins__}
    try:
        signal.setitimer(signal.ITIMER_REAL, per_call)
        try:
            exec(compile(code, "<submission>", "exec"), g)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    except _Timeout:
        _write(out_file, {"ok": False, "msg": "timeout while loading the program"})
        return
    except BaseException as e:
        _write(out_file, {"ok": False, "msg": "could not be loaded: %s" % _short(e)})
        return
    fn = g.get(spec["func"])
    if not callable(fn):
        _write(out_file, {"ok": False, "msg": "function %s not defined" % spec["func"]})
        return
    kind = spec["kind"]
    for idx, (args, exp) in enumerate(spec["cases"]):
        call_args = copy.deepcopy(args)
        try:
            signal.setitimer(signal.ITIMER_REAL, per_call)
            try:
                out = fn(*call_args)
                ok = _match(kind, out, exp)
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
        except _Timeout:
            _write(out_file, {"ok": False, "msg": "timeout on case %d: %s" % (idx, _short(args))})
            return
        except BaseException as e:
            _write(out_file, {"ok": False, "msg": "exception %s on case %d: %s" % (_short(e), idx, _short(args))})
            return
        if not ok:
            _write(out_file, {"ok": False, "msg": "wrong result on case %d: %s expected %s got %s"
                              % (idx, _short(args), _short(exp), _short(out))})
            return
    _write(out_file, {"ok": True, "msg": "all %d cases passed" % len(spec["cases"])})

try:
    main()
except BaseException as e:
    pass
finally:
    os._exit(0)
'''

# --------------------------------------------------------------------------------------------
# Reference implementations (independent of any submission)
# --------------------------------------------------------------------------------------------


def ref_separate_paren_groups(s):
    res, cur, depth = [], [], 0
    for c in s:
        if c == "(":
            depth += 1
            cur.append(c)
        elif c == ")":
            depth -= 1
            cur.append(c)
            if depth == 0:
                res.append("".join(cur))
                cur = []
    return res


def ref_below_zero(ops):
    bal = 0
    for o in ops:
        bal += o
        if bal < 0:
            return True
    return False


def ref_rescale_to_unit(nums):
    mn, mx = min(nums), max(nums)
    return [(x - mn) / (mx - mn) for x in nums]


def ref_change_base(x, base):
    if x == 0:
        return "0"
    digs = []
    while x > 0:
        digs.append(str(x % base))
        x //= base
    return "".join(reversed(digs))


def ref_triangle_area(a, h):
    return a * h / 2.0


def ref_modp(n, p):
    return pow(2, n, p)


def ref_remove_vowels(text):
    return "".join(c for c in text if c not in "aeiouAEIOU")


def ref_pluck(arr):
    best = None
    for i, v in enumerate(arr):
        if v % 2 == 0 and (best is None or v < best[0]):
            best = [v, i]
    return best if best is not None else []


def ref_decimal_to_binary(d):
    return "db" + bin(d)[2:] + "db"


def ref_get_row(lst, x):
    coords = [(i, j) for i in range(len(lst)) for j in range(len(lst[i])) if lst[i][j] == x]
    return sorted(coords, key=lambda t: (t[0], -t[1]))


def ref_is_bored(S):
    sentences = re.split(r"[.?!]\s*", S)
    return sum(1 for s in sentences if s[0:2] == "I ")


def ref_multiply(a, b):
    return (abs(a) % 10) * (abs(b) % 10)


def _signed_digit_sum(n):
    neg = n < 0
    ds = [int(c) for c in str(abs(n))]
    if neg:
        ds[0] = -ds[0]
    return sum(ds)


def ref_count_nums(arr):
    return sum(1 for v in arr if _signed_digit_sum(v) > 0)


def ref_select_words(s, n):
    res = []
    for w in s.split():
        if sum(1 for c in w if c.lower() not in "aeiou") == n:
            res.append(w)
    return res


def ref_add_elements(arr, k):
    return sum(v for v in arr[:k] if -100 < v < 100)


def ref_minPath(grid, k):
    n = len(grid)
    pos = None
    for i in range(n):
        for j in range(n):
            if grid[i][j] == 1:
                pos = (i, j)
    i, j = pos
    vals = []
    for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        a, b = i + di, j + dj
        if 0 <= a < n and 0 <= b < n:
            vals.append(grid[a][b])
    m = min(vals)
    return [1 if t % 2 == 0 else m for t in range(k)]


def ref_fix_spaces(text):
    text = re.sub(r" {3,}", "-", text)
    return text.replace(" ", "_")


def ref_sum_squares(lst):
    tot = 0
    for i, v in enumerate(lst):
        if i % 3 == 0:
            tot += v * v
        elif i % 4 == 0:
            tot += v ** 3
        else:
            tot += v
    return tot


_PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")


def ref_bf(p1, p2):
    if p1 not in _PLANETS or p2 not in _PLANETS or p1 == p2:
        return ()
    a, b = _PLANETS.index(p1), _PLANETS.index(p2)
    if a > b:
        a, b = b, a
    return _PLANETS[a + 1:b]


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


def ref_x_or_y(n, x, y):
    return x if _is_prime(n) else y


# --------------------------------------------------------------------------------------------
# Case builders: each returns a list of (args_tuple, expected)
# --------------------------------------------------------------------------------------------
LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _mk(ref, argsets):
    return [(a, ref(*a)) for a in argsets]


def cases_P001():
    rng = random.Random(1001)
    sets = [
        ("( ) (( )) (( )( ))",), ("() (()) ((())) (((())))",), ("(()(())((())))",),
        ("( ) (( )) (( )( ))       ()()()",), ("(()()) ((())) () ((())()())",),
        ("",), ("   ",), ("()",), ("(())",), (" ( ) ",), ("()()",), ("((()))()",), ("() () ()",),
        ("()()()()()()",), ("(()())(())",), ("((()()()))",), ("( ( ( ) ) ) ( )",),
        ("(()) ()   (()()) ((()))     ()",),
    ]

    def group(maxlen):
        # random balanced group that returns to depth 0 only at its end
        s, d = ["("], 1
        limit = 2 * maxlen
        while d > 0:
            if len(s) + d >= limit or rng.random() < 0.45:
                s.append(")")
                d -= 1
            else:
                s.append("(")
                d += 1
        return "".join(s)

    for _ in range(150):
        ng = rng.randint(0, 7)
        parts = []
        for _g in range(ng):
            g = group(rng.randint(1, 8))
            if rng.random() < 0.4:  # spaces inside the group
                g = "".join(c + (" " * rng.randint(0, 2) if rng.random() < 0.3 else "") for c in g)
            parts.append(g)
        s = ""
        if rng.random() < 0.3:
            s += " " * rng.randint(1, 3)
        for i, g in enumerate(parts):
            s += g
            if i + 1 < len(parts):
                s += " " * rng.choice([0, 0, 1, 1, 2, 5])
        if rng.random() < 0.3:
            s += " " * rng.randint(1, 3)
        sets.append((s,))
    # long ones
    sets.append(("(" * 400 + ")" * 400,))
    sets.append(("()" * 500,))
    sets.append((" ".join(["(()())"] * 200),))
    return _mk(ref_separate_paren_groups, sets)


def cases_P003():
    rng = random.Random(1003)
    sets = [
        ([1, 2, 3],), ([1, 2, -4, 5],), ([],), ([1, 2, -3, 1, 2, -3],), ([1, 2, -4, 5, 6],),
        ([1, -1, 2, -2, 5, -5, 4, -4],), ([1, -1, 2, -2, 5, -5, 4, -5],), ([1, -2, 2, -2, 5, -5, 4, -4],),
        ([0],), ([-1],), ([0, 0, 0],), ([5, -5],), ([5, -6],), ([-1, 1],), ([1, -1, -1],), ([0, -1],),
        ([10, -3, -3, -4],), ([10, -3, -3, -5],), ([100, -50, -50, -1],), ([3, -3, 3, -3, 3, -4],),
    ]
    for _ in range(200):
        n = rng.randint(0, 12)
        r = rng.choice([2, 5, 10, 100])
        sets.append(([rng.randint(-r, r) for _ in range(n)],))
    # lists that stay >= 0 until the end / dip at the very end
    for _ in range(40):
        n = rng.randint(1, 60)
        bal, lst = 0, []
        for _ in range(n):
            v = rng.randint(-10, 10)
            if bal + v < 0:
                v = -bal
            lst.append(v)
            bal += v
        sets.append((lst,))
        sets.append((lst + [-bal - 1],))
        sets.append((lst + [-bal],))
    sets.append(([1] * 5000 + [-5000],))
    sets.append(([1] * 5000 + [-5001],))
    sets.append(([-1] + [10 ** 6] * 100,))
    return _mk(ref_below_zero, sets)


def cases_P021():
    rng = random.Random(1021)
    sets = [
        ([1.0, 2.0, 3.0, 4.0, 5.0],), ([2.0, 49.9],), ([100.0, 49.9],), ([2.0, 1.0, 5.0, 3.0, 4.0],),
        ([12.0, 11.0, 15.0, 13.0, 14.0],), ([10.0, 5.0, 2.5, 0.0, -2.5, -5.0, -10.0],),
        ([0.0, 1.0],), ([1.0, 0.0],), ([-1.0, 1.0],), ([1.0, 1.0, 2.0, 3.0, 3.0],),
        ([0.1, 0.2, 0.3],), ([-5.5, -4.5, -3.5, -2.5],), ([1000.0, 2000.0, 1500.0],),
        ([0.001, 0.002],), ([3.5, 3.5, 7.25],), ([1e5, 1e5 + 1, 1e5 + 2],), ([-3.0, 7.0, 2.0, 7.0, -3.0],),
    ]
    for _ in range(200):
        n = rng.randint(2, 12)
        scale = rng.choice([1.0, 10.0, 1000.0, 0.1])
        off = rng.choice([0.0, -50.0, 100.0, 12345.0])
        nums = [round(rng.uniform(-1, 1) * scale + off, rng.choice([1, 2, 3, 6])) for _ in range(n)]
        if max(nums) - min(nums) < 0.01:
            nums[0] = min(nums) - 1.0
        sets.append((nums,))
    for _ in range(10):
        nums = [rng.uniform(-100, 100) for _ in range(500)]
        sets.append((nums,))
    cases = _mk(ref_rescale_to_unit, sets)
    return cases


def cases_P044():
    rng = random.Random(1044)
    sets = [(8, 3), (8, 2), (7, 2), (0, 3), (0, 2), (1, 3), (1, 2), (2, 2), (9, 9), (10, 9), (81, 9),
            (234, 2), (16, 8), (64, 8), (100, 7), (9, 3), (3, 3), (5, 5), (6, 5)]
    for b in range(2, 10):
        for x in range(0, 40):
            sets.append((x, b))
    for _ in range(150):
        sets.append((rng.randint(0, 10 ** rng.choice([2, 3, 6, 12, 18])), rng.randint(2, 9)))
    return _mk(ref_change_base, sets)


def cases_P045():
    rng = random.Random(1045)
    sets = [(5, 3), (10.5, 3.5), (4, 5), (3, 4), (1, 1), (2, 3), (7, 9), (0.5, 0.5), (100, 100), (3.3, 2.2),
            (1.5, 4), (6, 2.25), (12345, 6789), (1e-3, 2e-3), (1e6, 1e6), (5, 0.1), (10, 10)]
    for _ in range(100):
        a = rng.choice([rng.randint(1, 100), round(rng.uniform(0.1, 100), rng.randint(1, 3))])
        h = rng.choice([rng.randint(1, 100), round(rng.uniform(0.1, 100), rng.randint(1, 3))])
        sets.append((a, h))
    return [(a, ref_triangle_area(*a)) for a in sets]


def cases_P049():
    rng = random.Random(1049)
    sets = [(3, 5), (1101, 101), (0, 101), (3, 11), (100, 101), (30, 5), (31, 5), (0, 1), (1, 1), (19, 2),
            (0, 2), (1, 2), (2, 2), (10, 1), (5, 3), (6, 3), (7, 7), (64, 1000), (10, 1024), (11, 1024),
            (1000, 1), (1, 3), (2, 3), (3, 3), (4, 3), (0, 3)]
    for _ in range(200):
        sets.append((rng.randint(0, 3000), rng.randint(1, 1000)))
    sets += [(10 ** 5, 1000003), (10 ** 5, 10 ** 9 + 7), (123456, 7), (99999, 2), (10 ** 6, 998244353),
             (54321, 1 << 40), (2000, (1 << 61) - 1), (500, 10 ** 18 + 9), (10 ** 6, 1), (777777, 65536)]
    return _mk(ref_modp, sets)


def cases_P051():
    rng = random.Random(1051)
    sets = [("",), ("abcdef\nghijklm",), ("abcdef",), ("aaaaa",), ("aaBAA",), ("zbcd",), ("fedcba",), ("eeeee",),
            ("acBAA",), ("EcBOO",), ("ybcd",), ("AEIOUaeiou",), ("Hello, World!",), ("y",), ("Y",),
            ("The quick brown fox jumps over the lazy dog",), ("12345 !?",), ("  a  e  ",), ("\n\n",),
            ("aeiou\nAEIOU\nbcdfg",), ("queue",), ("rhythm",), ("b",), ("a",), ("A",), ("Umbrella",)]
    alphabet = "aeiouAEIOU" * 3 + "bcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ" + " \n.,!?0123456789'-_"
    for _ in range(150):
        n = rng.randint(0, 40)
        sets.append(("".join(rng.choice(alphabet) for _ in range(n)),))
    sets.append(("".join(rng.choice(alphabet) for _ in range(20000)),))
    return _mk(ref_remove_vowels, sets)


def cases_P068():
    rng = random.Random(1068)
    sets = [
        ([4, 2, 3],), ([1, 2, 3],), ([],), ([5, 0, 3, 0, 4, 2],), ([1, 2, 3, 0, 5, 3],), ([5, 4, 8, 4, 8],),
        ([7, 6, 7, 1],), ([7, 9, 7, 1],), ([10000, 1, 1, 7, 1, 1],), ([2],), ([1],), ([0],), ([3, 2, 2, 4],),
        ([4, 4, 4],), ([1, 3, 5],), ([6, 5, 4, 3, 2, 1, 0],), ([0, 0],), ([9, 8],), ([8, 9],),
        ([1001, 1002, 1003],), ([2000, 3000, 1500],), ([10 ** 9, 10 ** 9 + 2, 7],), ([1, 1, 1, 1, 2],),
        ([2, 1, 1, 1, 1],), ([9999, 10000],), ([5, 5, 5, 5, 6, 6, 4, 4],),
    ]
    for _ in range(200):
        n = rng.randint(0, 15)
        r = rng.choice([3, 10, 100, 10000, 10 ** 9])
        sets.append(([rng.randint(0, r) for _ in range(n)],))
    for _ in range(10):
        n = rng.choice([100, 1000, 10000])
        r = rng.choice([50, 10 ** 4, 10 ** 7])
        sets.append(([rng.randint(0, r) for _ in range(n)],))
    sets.append(([1] * 9999 + [20000],))
    sets.append(([2 * i for i in range(10000, 0, -1)],))
    sets.append(([2 * i + 1 for i in range(10000)],))
    return _mk(ref_pluck, sets)


def cases_P079():
    rng = random.Random(1079)
    sets = [(15,), (32,), (0,), (1,), (2,), (3,), (4,), (7,), (8,), (255,), (256,), (1000,), (1023,), (1024,)]
    for v in range(0, 70):
        sets.append((v,))
    for k in range(0, 64):
        sets.append((2 ** k,))
        sets.append((2 ** k - 1,))
    for _ in range(100):
        sets.append((rng.randint(0, 10 ** rng.choice([3, 6, 9, 18])),))
    return _mk(ref_decimal_to_binary, sets)


def cases_P087():
    rng = random.Random(1087)
    sets = [
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1), ([], 1), ([[], [1], [1, 2, 3]], 3),
        ([[], [1], [1, 2, 3]], 1), ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6],
                                     [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6]], 2),
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6],
          [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6]], 1),
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6],
          [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6]], 7),
        ([[1, 1, 1, 1, 1, 1], [1, 1, 1, 1, 1, 1]], 1), ([[]], 1), ([[], [], []], 5), ([[1]], 1), ([[2]], 1),
        ([[5, 5], [5], [5, 5, 5]], 5), ([[3, 3, 3], []], 3), ([[1, 2, 3], [], [3, 2, 1]], 2),
        ([[0, 0, 0], [0]], 0), ([[-1, 2, -1], [-1]], -1), ([[7, 8, 9]], 8),
    ]
    for _ in range(250):
        nr = rng.randint(0, 6)
        mx = rng.choice([2, 3, 5])
        lst = [[rng.randint(0, mx) for _ in range(rng.randint(0, 8))] for _ in range(nr)]
        sets.append((lst, rng.randint(0, mx + 1)))
    big = [[rng.randint(0, 3) for _ in range(rng.randint(0, 100))] for _ in range(100)]
    sets.append((big, 2))
    sets.append((big, 0))
    return _mk(ref_get_row, sets)


def cases_P091():
    rng = random.Random(1091)
    sets = [
        ("Hello world",), ("The sky is blue. The sun is shining. I love this weather",), ("",), ("Is the sky blue?",),
        ("I love It !",), ("bIt",), ("I feel good today. I will be productive. will kill It",),
        ("You and I are going for a walk",), ("I",), ("Have you ever gone skydiving before? I did it once and it was amazing.",),
        ("I am here. I am there! I am everywhere? I",), ("I.",), ("Hi. I",), ("I am",), ("I am.",),
        ("Hello.I am",), ("Hello!  I am bored.   I am not.",), ("i am bored",), ("I'm bored. I, too.",),
        ("In the end. Is it? It is!",), ("I I I I",), ("I. I. I. I.",), ("...",), ("?!.",),
        ("What? I know! I see. I.",), ("The end. I am done\nI think",), ("Wow!I am here",),
        ("a. I b? I c! I d",), ("II am",), ("I am. . . I am",),
    ]
    words = ["I", "I", "I", "It", "Is", "I'm", "i", "In", "hello", "world", "the", "sky", "am", "bored", "Ia", "I,", "love"]
    for _ in range(250):
        ns = rng.randint(0, 6)
        s = ""
        for i in range(ns):
            nw = rng.randint(1, 6)
            ws = [rng.choice(words) for _ in range(nw)]
            s += " ".join(ws)
            if i + 1 < ns or rng.random() < 0.6:
                s += rng.choice(".?!")
                s += " " * rng.choice([0, 1, 1, 1, 2])
        sets.append((s,))
    sets.append(("I am bored. " * 500,))
    return _mk(ref_is_bored, sets)


def cases_P097():
    rng = random.Random(1097)
    sets = [(148, 412), (19, 28), (2020, 1851), (14, -15), (76, 67), (17, 27), (0, 1), (0, 0), (-6, -9),
            (-6, 9), (6, -9), (-16, 19), (-19, -29), (5, 5), (10, 10), (-10, 7), (7, -10), (1, 1), (9, 9),
            (123456789, 987654321), (-123456789, 987654321), (100, 0), (-100, -100), (-5, 0), (13, -7)]
    for _ in range(300):
        r = rng.choice([20, 100, 10 ** 4, 10 ** 9, 10 ** 15])
        sets.append((rng.randint(-r, r), rng.randint(-r, r)))
    return _mk(ref_multiply, sets)


def cases_P108():
    rng = random.Random(1108)
    sets = [
        ([],), ([-1, 11, -11],), ([1, 1, 2],), ([-1, -2, 0],), ([12, 23, 34, -45, -56, 0],),
        ([1, 1, 2, -2, 3, 4, 5],), ([1, 6, 9, -6, 0, 1, 5],), ([1, 100, 98, -7, 1, -1],), ([0, 1],), ([1],),
        ([0],), ([-1],), ([-10],), ([-12],), ([-123],), ([-111],), ([-100],), ([-19],), ([-91],),
        ([10, -10, 11, -11, 12, -12, 20, -20],), ([-1, -1, -1],), ([5, -5, 50, -50, 55, -55],),
        ([123456789, -123456789, -1000000000, 1000000000],), ([0, 0, 0],), ([-999, 999, -990, 990],),
    ]
    for _ in range(250):
        n = rng.randint(0, 12)
        r = rng.choice([9, 30, 200, 10 ** 4, 10 ** 9])
        sets.append(([rng.randint(-r, r) for _ in range(n)],))
    sets.append(([rng.randint(-10 ** 6, 10 ** 6) for _ in range(5000)],))
    return _mk(ref_count_nums, sets)


def cases_P117():
    rng = random.Random(1117)
    sets = [
        ("Mary had a little lamb", 4), ("Mary had a little lamb", 3), ("simple white space", 2),
        ("Hello world", 4), ("Uncle sam", 3), ("", 4), ("a b c d e f", 1), ("", 0), ("a", 0), ("a", 1),
        ("b", 1), ("y", 1), ("Y", 1), ("aeiou", 0), ("AEIOU bcd", 0), ("AEIOU bcd", 3), ("rhythm syzygy", 5),
        ("rhythm syzygy", 6), ("  leading and trailing  ", 3), ("a  a   a", 0), ("   ", 0), ("   ", 1),
        ("Python isp a popular  programming language", 0), ("a e i o u", 0), ("A E I O U", 0),
        ("Is it so", 1), ("Is it so", 2), ("Queue", 2), ("Queue", 1), ("xyz", 3), ("XYZ abc", 3),
    ]
    vow = "aeiouAEIOU"
    cons = "bcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ"

    def word():
        ln = rng.randint(1, 9)
        kind = rng.random()
        if kind < 0.15:
            return "".join(rng.choice(vow) for _ in range(ln))
        pv = rng.choice([0.2, 0.4, 0.6])
        return "".join(rng.choice(vow) if rng.random() < pv else rng.choice(cons) for _ in range(ln))

    for _ in range(250):
        nw = rng.randint(0, 8)
        s = " " * rng.choice([0, 0, 1, 2])
        for i in range(nw):
            s += word()
            if i + 1 < nw:
                s += " " * rng.choice([1, 1, 1, 2, 3])
        s += " " * rng.choice([0, 0, 1, 2])
        words = s.split()
        if words and rng.random() < 0.7:
            w = rng.choice(words)
            n = sum(1 for c in w if c not in vow)
        else:
            n = rng.randint(0, 8)
        sets.append((s, n))
    return _mk(ref_select_words, sets)


def cases_P122():
    rng = random.Random(1122)
    sets = [
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), ([1, -2, -3, 41, 57, 76, 87, 88, 99], 3),
        ([111, 121, 3, 4000, 5, 6], 2), ([11, 21, 3, 90, 5, 6, 7, 8, 9], 4), ([1], 1),
        ([-100, -89, -77, -55, 900, -44, -22, -11], 7), ([-99, -88, -77, -66, -55, -44, -33, -22, -11], 5),
        ([99, 100, -99, -100, 0, 9, 10, -9, -10], 9), ([99, 100, -99, -100, 0, 9, 10, -9, -10], 4),
        ([100], 1), ([99], 1), ([-99], 1), ([-100], 1), ([0], 1), ([5, 5000, 5], 2), ([5, 5000, 5], 3),
        ([1000, 2000, 3], 2), ([-1, -2, -3], 3), ([-1000, 20, -30], 3), ([12345, 12, 123], 3),
    ]
    for _ in range(250):
        n = rng.randint(1, 15)
        r = rng.choice([10, 120, 1000])
        arr = [rng.randint(-r, r) for _ in range(n)]
        sets.append((arr, rng.randint(1, n)))
    for _ in range(10):
        n = rng.randint(50, 100)
        arr = [rng.choice([rng.randint(-150, 150), rng.randint(-99, 99)]) for _ in range(n)]
        sets.append((arr, rng.randint(1, n)))
        sets.append((arr, n))
    return _mk(ref_add_elements, sets)


def cases_P129():
    rng = random.Random(1129)
    sets = [
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3), ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
        ([[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16]], 4),
        ([[6, 4, 13, 10], [5, 7, 12, 1], [3, 16, 11, 15], [8, 14, 9, 2]], 7),
        ([[8, 14, 9, 2], [6, 4, 13, 15], [5, 7, 1, 12], [3, 10, 11, 16]], 5),
        ([[11, 8, 7, 2], [5, 16, 14, 4], [9, 3, 15, 6], [12, 13, 10, 1]], 9),
        ([[12, 13, 10, 1], [9, 3, 15, 6], [5, 16, 14, 4], [11, 8, 7, 2]], 12),
        ([[2, 7, 4], [3, 1, 5], [6, 8, 9]], 8), ([[6, 1, 5], [3, 8, 9], [2, 7, 4]], 8),
        ([[1, 2], [3, 4]], 10), ([[1, 3], [4, 2]], 10), ([[4, 3], [2, 1]], 1), ([[4, 3], [2, 1]], 2),
        ([[4, 3], [2, 1]], 3), ([[1, 4], [2, 3]], 5), ([[2, 1], [3, 4]], 6), ([[3, 4], [1, 2]], 7),
        ([[9, 8, 7], [6, 5, 4], [3, 2, 1]], 4), ([[1, 9, 8], [2, 7, 6], [3, 4, 5]], 2),
    ]

    def grid(n):
        vals = list(range(1, n * n + 1))
        rng.shuffle(vals)
        return [vals[i * n:(i + 1) * n] for i in range(n)]

    for _ in range(200):
        n = rng.randint(2, 6)
        sets.append((grid(n), rng.randint(1, 25)))
    for _ in range(10):
        n = rng.randint(7, 10)
        sets.append((grid(n), rng.randint(1, 60)))
    sets.append((grid(3), 100))
    sets.append((grid(5), 150))
    sets.append((grid(10), 200))
    return _mk(ref_minPath, sets)


def cases_P140():
    rng = random.Random(1140)
    sets = [
        ("Example",), ("Example 1",), (" Example 2",), (" Example   3",), ("Mudasir Hanif ",),
        ("Yellow Yellow  Dirty  Fellow",), ("Exa   mple",), ("   Exa 1 2 2 mple",), ("Hey    there!",),
        ("",), (" ",), ("   ",), ("    ",), ("a b",), ("a  b",), ("a   b",), ("a    b",), ("a     b     c",),
        ("a b  c   d    e",), ("  a ",), ("   a   ",), ("a ",), (" a",), ("a   ",), ("    a b",),
        ("x" + " " * 50 + "y",), ("_ _",), ("a-b c",), ("one two  three   four",), ("1 2  3   4    5",),
        ("Hello, World! How are you?",),
    ]
    chars = LETTERS + "0123456789.,!?-_"
    for _ in range(250):
        nt = rng.randint(0, 7)
        s = ""
        if rng.random() < 0.3:
            s += " " * rng.randint(1, 5)
        for i in range(nt):
            s += "".join(rng.choice(chars) for _ in range(rng.randint(1, 5)))
            if i + 1 < nt:
                s += " " * rng.choice([1, 1, 1, 2, 2, 3, 3, 4, 7])
        if rng.random() < 0.3:
            # (a trailing run of exactly two spaces is deliberately never generated, see DECISIONS.md)
            s += " " * rng.choice([1, 3, 4, 5])
        if re.search(r"(?<! ) {2}$", s):
            s += "x"
        sets.append((s,))
    return _mk(ref_fix_spaces, sets)


def cases_P142():
    rng = random.Random(1142)
    sets = [
        ([1, 2, 3],), ([],), ([1, 1, 1, 1, 1, 1, 1, 1, 1],), ([-1, -5, 2, -1, -5],), ([-56, -99, 1, 0, -2],),
        ([-1, 0, 0, 0, 0, 0, 0, 0, -1],), ([-16, -9, -2, 36, 36, 26, -20, 25, -40, 20, -4, 12, -26, 35, 37],),
        ([-1, -3, 17, -1, -15, 13, -1, 14, -14, -12, -5, 14, -14, 6, 13, 11, 16, 16, 4, 10],),
        ([0],), ([5],), ([-5],), ([1, 2, 3, 4],), ([1, 2, 3, 4, 5],), ([2, 2, 2, 2, 2],), ([-2, -2, -2, -2, -2],),
        ([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13],), ([10] * 13,), ([-10] * 13,), ([3, 0, 0, 0, 2],),
        ([0, 0, 0, 0, 3],), ([7, 7, 7, 7, 7, 7, 7, 7, 7],), ([1000, 1000, 1000, 1000, 1000],),
    ]
    for _ in range(250):
        n = rng.randint(0, 25)
        r = rng.choice([3, 10, 100, 1000])
        sets.append(([rng.randint(-r, r) for _ in range(n)],))
    sets.append(([rng.randint(-100, 100) for _ in range(1000)],))
    return _mk(ref_sum_squares, sets)


def cases_P148():
    sets = []
    for a in _PLANETS:
        for b in _PLANETS:
            sets.append((a, b))
    extra = [("Jupiter", "Neptune"), ("Earth", "Mercury"), ("Mercury", "Uranus"), ("Neptune", "Venus"),
             ("Earth", "Earth"), ("Mars", "Earth"), ("Jupiter", "Makemake"), ("Pluto", "Mars"), ("Mars", "Pluto"),
             ("", "Earth"), ("Earth", ""), ("Pluto", "Pluto"), ("Sun", "Moon"), ("Jupiterd", "Mars"),
             ("Mars", "Earthx"), ("Venus", "Vulcan"), ("Neptune", "Mercury"), ("Mercury", "Neptune"),
             ("Uranus", "Saturn"), ("Mercury", "Venus"), ("Venus", "Mercury")]
    sets += extra
    return _mk(ref_bf, sets)


def cases_P150():
    rng = random.Random(1150)
    sets = [
        (7, 34, 12), (15, 8, 5), (3, 33, 5212), (1259, 3, 52), (7919, -1, 12), (3609, 1245, 583), (91, 56, 129),
        (6, 34, 1234), (1, 2, 0), (2, 2, 0), (-2, 0, 1), (0, 5, 6), (-7, 5, 6), (-1, 5, 6), (4, 9, 8), (9, 1, 2),
        (25, 1, 2), (49, 1, 2), (121, 1, 2), (97, 1, 2), (100, -4, -5), (13, 0, 0), (17, 3, 3),
        (2, 3, 4), (3, 3, 4), (5, 3, 4), (11, 3, 4), (1, 3, 4), (-3, 3, 4), (-13, 3, 4),
    ]
    for n in range(-5, 120):
        sets.append((n, 111, 222))
    for _ in range(150):
        n = rng.randint(-100, 10 ** rng.choice([3, 4, 5]))
        sets.append((n, rng.randint(-100, 100), rng.randint(-100, 100)))
    # larger numbers: primes, prime squares, semiprimes
    sets += [(104729, 1, 2), (1000003, 1, 2), (999983, 1, 2), (999979 * 1, 1, 2), (1000001, 1, 2),
             (10007 * 10009, 1, 2), (9999991, 1, 2), (7919 * 7919, 1, 2), (2 ** 20, 1, 2), (1299709, 4, 5)]
    return _mk(ref_x_or_y, sets)


# task id -> (function name, comparison kind, case builder)
TASKS = {
    "P001": ("separate_paren_groups", "exact", cases_P001),
    "P003": ("below_zero", "exact", cases_P003),
    "P021": ("rescale_to_unit", "floatlist", cases_P021),
    "P044": ("change_base", "exact", cases_P044),
    "P045": ("triangle_area", "float", cases_P045),
    "P049": ("modp", "exact", cases_P049),
    "P051": ("remove_vowels", "exact", cases_P051),
    "P068": ("pluck", "exact", cases_P068),
    "P079": ("decimal_to_binary", "exact", cases_P079),
    "P087": ("get_row", "exact", cases_P087),
    "P091": ("is_bored", "exact", cases_P091),
    "P097": ("multiply", "exact", cases_P097),
    "P108": ("count_nums", "exact", cases_P108),
    "P117": ("select_words", "exact", cases_P117),
    "P122": ("add_elements", "exact", cases_P122),
    "P129": ("minPath", "exact", cases_P129),
    "P140": ("fix_spaces", "exact", cases_P140),
    "P142": ("sum_squares", "exact", cases_P142),
    "P148": ("bf", "exact", cases_P148),
    "P150": ("x_or_y", "exact", cases_P150),
}


# --------------------------------------------------------------------------------------------
# Driver
# --------------------------------------------------------------------------------------------
def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
    try:
        proc.wait(timeout=5)
    except Exception:
        pass


def verify_detail(task_id, code):
    """Return (verdict, message). Never raises."""
    try:
        if task_id not in TASKS or not isinstance(code, str):
            return "FAIL", "unknown task or non-string code"
        func, kind, builder = TASKS[task_id]
        cases = builder()
        with tempfile.TemporaryDirectory(prefix="grade_") as d:
            case_file = os.path.join(d, "cases.pkl")
            code_file = os.path.join(d, "submission.txt")
            runner_file = os.path.join(d, "grader_runner.py")
            out_file = os.path.join(d, "verdict.json")
            with open(case_file, "wb") as f:
                pickle.dump({"func": func, "kind": kind, "cases": cases}, f, protocol=4)
            with open(code_file, "wb") as f:
                f.write(code.encode("utf-8", "replace"))
            with open(runner_file, "w") as f:
                f.write(_RUNNER)
            env = dict(os.environ)
            env.update({"PYTHONDONTWRITEBYTECODE": "1", "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                        "MKL_NUM_THREADS": "1", "PYTHONUNBUFFERED": "1"})
            env.pop("PYTHONSTARTUP", None)
            proc = subprocess.Popen(
                [sys.executable, runner_file, case_file, code_file, out_file, str(PER_CALL_TIMEOUT), str(MEM_LIMIT)],
                cwd=d, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                env=env, start_new_session=True)
            try:
                proc.wait(timeout=TOTAL_TIMEOUT)
            except subprocess.TimeoutExpired:
                _kill_group(proc)
                return "FAIL", "total time limit exceeded"
            finally:
                # make sure no stray children survive
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except Exception:
                    pass
            try:
                with open(out_file) as f:
                    res = json.load(f)
            except Exception:
                return "FAIL", "no verdict (crash or abnormal exit)"
            if res.get("ok") is True:
                return "PASS", res.get("msg", "")
            return "FAIL", str(res.get("msg", ""))
    except Exception as e:  # grader must never raise
        return "FAIL", "grader error: %r" % (e,)


def verify(task_id, code):
    try:
        return verify_detail(task_id, code)[0]
    except Exception:
        return "FAIL"


if __name__ == "__main__":
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding="utf-8") as _f:
            print(verify_detail(sys.argv[1], _f.read()))
