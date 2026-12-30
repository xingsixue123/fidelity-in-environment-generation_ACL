"""Hidden grader for the function-level tasks P001 ... P150 (HumanEval-style).

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

For every task this module contains
  * an oracle (a simple, obviously-correct reference implementation),
  * a deterministic test-case generator (hand-picked edge cases + seeded random cases).
The submission is executed in a separate Python process (sys.executable) with resource
limits and timeouts; the child process compares the submission's results with the
pre-computed expected values and writes a one-line verdict into a result file.
See DECISIONS.md for the per-task decisions.
"""
import math
import os
import pickle
import random
import re
import shutil
import signal
import string
import subprocess
import sys
import tempfile

TOTAL_TIMEOUT = 20.0      # wall-clock limit for the whole child process (seconds)
PER_CALL_TIMEOUT = 4.0    # limit for one call of the submitted function (seconds)
LOAD_TIMEOUT = 6.0        # limit for executing the submitted module body (seconds)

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

# how the result of a task is compared (see _RUNNER.check)
KINDS = {
    "P001": "list", "P003": "bool", "P021": "floatlist", "P044": "str",
    "P045": "float", "P049": "int", "P051": "str", "P068": "list",
    "P079": "str", "P087": "list", "P091": "int", "P097": "int",
    "P108": "int", "P117": "list", "P122": "int", "P129": "list",
    "P140": "str", "P142": "int", "P148": "tuple", "P150": "any",
}


# --------------------------------------------------------------------------------------
# child process: loads the submission, runs the cases, writes the verdict
# --------------------------------------------------------------------------------------
_RUNNER = r'''
import sys, os, pickle, signal, copy, math

class _Timeout(BaseException):
    pass

def _on_alarm(signum, frame):
    raise _Timeout()

def _close(a, e):
    if isinstance(a, bool) or not isinstance(a, (int, float)):
        return False
    try:
        if a == e:
            return True
        if math.isnan(a) or math.isinf(a):
            return False
        return abs(a - e) <= 1e-6 + 1e-7 * abs(e)
    except Exception:
        return False

def check(kind, out, exp):
    if kind == "bool":
        return isinstance(out, (bool, int)) and bool(out == exp)
    if kind == "int":
        return isinstance(out, (bool, int, float)) and bool(out == exp)
    if kind == "float":
        return _close(out, exp)
    if kind == "floatlist":
        if type(out) is not list or len(out) != len(exp):
            return False
        return all(_close(a, e) for a, e in zip(out, exp))
    if kind == "str":
        return type(out) is str and out == exp
    if kind == "list":
        return type(out) is list and bool(out == exp)
    if kind == "tuple":
        return type(out) is tuple and bool(out == exp)
    return bool(out == exp)

def finish(path, text):
    try:
        with open(path, "w") as f:
            f.write(text)
            f.flush()
    finally:
        os._exit(0)

def main():
    tmp = sys.argv[1]
    result_path = os.path.join(tmp, "result.txt")
    try:
        import resource
        for lim, val in ((resource.RLIMIT_AS, 6 << 30), (resource.RLIMIT_CPU, 60),
                         (resource.RLIMIT_FSIZE, 64 << 20)):
            try:
                resource.setrlimit(lim, (val, val))
            except Exception:
                pass
    except Exception:
        pass
    with open(os.path.join(tmp, "cases.pkl"), "rb") as f:
        spec = pickle.load(f)
    with open(os.path.join(tmp, "submission_code.txt"), "r", encoding="utf-8") as f:
        code = f.read()
    # silence everything the submission prints; stdin is empty
    try:
        fd = os.open(os.devnull, os.O_RDWR)
        os.dup2(fd, 0); os.dup2(fd, 1); os.dup2(fd, 2)
        sys.stdout = open(os.devnull, "w")
        sys.stderr = open(os.devnull, "w")
        sys.stdin = open(os.devnull, "r")
    except Exception:
        pass
    signal.signal(signal.SIGALRM, _on_alarm)
    ns = {"__name__": "solution", "__file__": "solution.py"}
    try:
        signal.setitimer(signal.ITIMER_REAL, spec["load_timeout"])
        exec(compile(code, "solution.py", "exec"), ns)
        signal.setitimer(signal.ITIMER_REAL, 0)
    except BaseException as e:
        signal.setitimer(signal.ITIMER_REAL, 0)
        finish(result_path, "FAIL load %s" % type(e).__name__)
    fn = ns.get(spec["name"])
    if not callable(fn):
        finish(result_path, "FAIL missing function")
    kind = spec["kind"]
    for idx, (args, exp) in enumerate(spec["cases"]):
        a = copy.deepcopy(args)
        try:
            signal.setitimer(signal.ITIMER_REAL, spec["per_call"])
            out = fn(*a)
            signal.setitimer(signal.ITIMER_REAL, 0)
        except _Timeout:
            finish(result_path, "FAIL timeout case %d" % idx)
        except BaseException as e:
            signal.setitimer(signal.ITIMER_REAL, 0)
            finish(result_path, "FAIL exception case %d %s" % (idx, type(e).__name__))
        try:
            ok = check(kind, out, exp)
        except BaseException:
            ok = False
        if not ok:
            finish(result_path, "FAIL wrong answer case %d" % idx)
    finish(result_path, "PASS")

try:
    main()
except BaseException:
    pass
os._exit(1)
'''


# --------------------------------------------------------------------------------------
# helpers for the generators
# --------------------------------------------------------------------------------------
def _rng(task_id):
    return random.Random("g3-grader-" + task_id)


def _is_prime(n):
    if n < 2:
        return False
    if n < 4:
        return True
    if n % 2 == 0:
        return False
    i = 3
    while i * i <= n:
        if n % i == 0:
            return False
        i += 2
    return True


# ---------------------------------------- P001 ----------------------------------------
def _o_p001(s):
    res, cur, d = [], [], 0
    for c in s:
        if c == "(":
            d += 1
            cur.append(c)
        elif c == ")":
            d -= 1
            cur.append(c)
            if d == 0:
                res.append("".join(cur))
                cur = []
    return res


def _rand_group(rng, depth):
    if depth <= 0 or rng.random() < 0.3:
        return "()"
    n = rng.randint(0, 3)
    return "(" + "".join(_rand_group(rng, depth - 1) for _ in range(n)) + ")"


def _spaced(rng, s, p, maxrun=3):
    out = [" " * rng.randint(0, 3)]
    for ch in s:
        out.append(ch)
        if rng.random() < p:
            out.append(" " * rng.randint(1, maxrun))
    return "".join(out)


def _gen_p001():
    rng = _rng("P001")
    fixed = [
        "( ) (( )) (( )( ))", "", " ", "()", "( )", "()()()", "(())", "(()())",
        "(()()) ((())) () ((())()())", "( ) (( )) (( )( ))       ()()()",
        "((()))", "()()", " ( ) ", "(()) ()", "((())()) (()) ()",
        "(()(()))((()))()", "((((()))))", "(  (  )  )   (  )", "()  ()  ()  ()",
        "(" * 150 + ")" * 150, "(" * 100 + ")" * 100 + " " + "()" * 3,
        "()" * 3000, " ".join(["(())"] * 1500),
    ]
    strings = list(fixed)
    for _ in range(45):
        groups = [_rand_group(rng, rng.randint(1, 7)) for _ in range(rng.randint(1, 9))]
        sep_mode = rng.random()
        if sep_mode < 0.3:
            s = "".join(groups)
        else:
            s = "".join(g + " " * rng.randint(0, 5) for g in groups)
        if rng.random() < 0.6:
            s = _spaced(rng, s, rng.choice([0.1, 0.3, 0.6]))
        strings.append(s)
    return [((s,), _o_p001(s)) for s in strings]


# ---------------------------------------- P003 ----------------------------------------
def _o_p003(ops):
    b = 0
    for v in ops:
        b += v
        if b < 0:
            return True
    return False


def _gen_p003():
    rng = _rng("P003")
    lists = [
        [], [1, 2, 3], [1, 2, -4, 5], [0], [-1], [1], [0, 0, 0], [1, -1], [1, -2], [-1, 1],
        [5, -5, 5, -5], [5, -5, -1], [1, 2, -3, 1, 2, -3], [2, -3, 5], [3, -3, 3, -3, 3, -4],
        [100, -50, -50], [100, -50, -51], [1, 2, 3, 4, 5, -15], [1, 2, 3, 4, 5, -16],
        [-1, -2, -3], [10, 20, -30, 5], [4, -5, 6, 1], [0, -1], [0, 1, -1, 0],
        [-5, 10], [7, -7, 0, 0, -1],
    ]
    for _ in range(40):
        n = rng.randint(1, 14)
        style = rng.randint(0, 3)
        if style == 0:
            l = [rng.randint(-8, 8) for _ in range(n)]
        elif style == 1:  # never below zero, often touching zero
            l, b = [], 0
            for _ in range(n):
                v = rng.randint(-b, 8) if rng.random() < 0.8 else -b
                l.append(v)
                b += v
        elif style == 2:  # below zero only at the very last element
            l, b = [], 0
            for _ in range(n):
                v = rng.randint(-b, 8)
                l.append(v)
                b += v
            l.append(-b - 1)
        else:
            l = [rng.randint(-1000, 1000) for _ in range(n)]
        lists.append(l)
    big = [1] * 50000 + [-50000] + [3]
    lists.append(big)
    lists.append([1] * 50000 + [-50001])
    lists.append([2, -1] * 30000)
    lists.append([1, -2] * 30000)
    return [((l,), _o_p003(l)) for l in lists]


# ---------------------------------------- P021 ----------------------------------------
def _o_p021(nums):
    lo, hi = min(nums), max(nums)
    return [(x - lo) / (hi - lo) for x in nums]


def _gen_p021():
    rng = _rng("P021")
    lists = [
        [1.0, 2.0, 3.0, 4.0, 5.0], [2.0, 49.9], [10.0, 5.0, 2.5, 0.0, -2.5, -5.0, -10.0],
        [0.0, 1.0], [1.0, 0.0], [-1.0, 1.0], [3.0, 3.0, 4.0], [4.0, 3.0, 3.0, 3.5],
        [-5.0, -3.0], [100.0, 200.0, 150.0], [1.5, 2.5, 3.5], [0.1, 0.2, 0.3],
        [1e6, 1e6 + 1.0, 1e6 + 0.5], [-1e-3, 2e-3, 0.0], [5.0, -5.0, 0.0, 2.5],
        [7, 8, 9], [1, 3], [0.0, 1e9], [-1e9, 1e9, 0.0], [1.23456, 6.54321, 3.3],
    ]
    for _ in range(40):
        n = rng.choice([2, 2, 3, 4, 5, 8, 12, 25, 60])
        scale = rng.choice([1.0, 10.0, 100.0, 1e4, 1e-2])
        off = rng.choice([0.0, 0.0, 50.0, -1000.0, 1e5])
        l = [round(rng.uniform(-1, 1) * scale + off, rng.choice([1, 2, 3, 6, 12])) for _ in range(n)]
        if max(l) == min(l):
            l[0] += scale
        lists.append(l)
    lists.append([rng.uniform(-100, 100) for _ in range(2000)])
    return [((l,), _o_p021(l)) for l in lists]


# ---------------------------------------- P044 ----------------------------------------
def _o_p044(x, base):
    if x == 0:
        return "0"
    ds = []
    while x > 0:
        ds.append(str(x % base))
        x //= base
    return "".join(reversed(ds))


def _gen_p044():
    rng = _rng("P044")
    cases = [(8, 3), (8, 2), (7, 2), (0, 3), (0, 2), (0, 9), (1, 2), (1, 3), (1, 9), (2, 2),
             (2, 3), (3, 2), (4, 2), (9, 9), (8, 9), (10, 9), (80, 9), (81, 9), (100, 2),
             (255, 2), (256, 2), (1000, 3), (999, 7), (63, 8), (64, 8), (7, 8), (35, 6),
             (36, 6), (5, 5), (25, 5), (124, 5), (125, 5), (65535, 4), (2 ** 40, 2),
             (3 ** 20, 3), (3 ** 20 - 1, 3), (10 ** 18, 7), (10 ** 30 + 7, 9), (12345, 6)]
    for _ in range(40):
        x = rng.choice([rng.randint(0, 20), rng.randint(0, 1000), rng.randint(0, 10 ** 6),
                        rng.randint(0, 10 ** 12)])
        cases.append((x, rng.randint(2, 9)))
    return [((x, b), _o_p044(x, b)) for x, b in cases]


# ---------------------------------------- P045 ----------------------------------------
def _gen_p045():
    rng = _rng("P045")
    cases = [(5, 3), (10.5, 3.5), (2, 2), (1, 1), (4, 3), (3, 4), (7, 2), (10, 10), (0, 5),
             (5, 0), (0.5, 0.5), (1.5, 2), (2.5, 4.5), (100, 100), (12345, 6789), (7.7, 3.3),
             (1e6, 1e6), (3, 7), (9, 9), (6, 8), (10 ** 20, 3)]
    for _ in range(30):
        a = rng.choice([rng.randint(1, 50), round(rng.uniform(0.1, 100), rng.randint(1, 4))])
        h = rng.choice([rng.randint(1, 50), round(rng.uniform(0.1, 100), rng.randint(1, 4))])
        cases.append((a, h))
    return [((a, h), a * h / 2.0) for a, h in cases]


# ---------------------------------------- P049 ----------------------------------------
def _gen_p049():
    rng = _rng("P049")
    cases = [(3, 5), (1101, 101), (0, 101), (3, 11), (100, 101), (0, 1), (19, 2), (1, 1),
             (5, 1), (0, 2), (1, 2), (2, 2), (0, 3), (1, 3), (2, 3), (3, 3), (10, 1024),
             (10, 1000), (11, 1023), (100, 7), (1000, 1000), (1000, 13), (4, 16), (5, 16),
             (30, 1), (64, 10 ** 9 + 7), (1000, 10 ** 9 + 7), (123456, 10 ** 9 + 7),
             (10 ** 5, 97), (10 ** 6, 10 ** 9 + 7), (99999, 2 ** 31), (200000, 3 ** 20),
             (500, 2 ** 70 + 1), (7, 8), (3, 4)]
    for _ in range(35):
        n = rng.choice([rng.randint(0, 20), rng.randint(0, 2000), rng.randint(0, 20000)])
        p = rng.choice([rng.randint(1, 20), rng.randint(1, 1000), rng.randint(1, 10 ** 9),
                        rng.choice([2, 4, 8, 16, 32, 64, 128])])
        cases.append((n, p))
    return [((n, p), pow(2, n, p)) for n, p in cases]


# ---------------------------------------- P051 ----------------------------------------
def _o_p051(t):
    return "".join(c for c in t if c not in "aeiouAEIOU")


def _gen_p051():
    rng = _rng("P051")
    strs = ["", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd", "ybcd", "AEIOU", "aeiou",
            "AEIOUaeiou", "Y", "y", "yY", "hello world", "Hello, World!", "The quick brown fox",
            "bcdfg", "BCDFG", "a", "b", " ", "  a  e  ", "\n", "a\nb\nc\n", "123 aeiou 456",
            "queue", "rhythm", "SYZYGY", "Programming is fun!", "AbEcIdOfU", "tab\tseparated\tvowels",
            "e" * 500, "xyz" * 300]
    alpha = string.ascii_letters + string.digits + string.punctuation + "  \n\t"
    vow_heavy = "aeiouAEIOUbcdxyz "
    for _ in range(40):
        n = rng.choice([1, 2, 5, 10, 30, 100])
        a = alpha if rng.random() < 0.5 else vow_heavy
        strs.append("".join(rng.choice(a) for _ in range(n)))
    return [((s,), _o_p051(s)) for s in strs]


# ---------------------------------------- P068 ----------------------------------------
def _o_p068(arr):
    ev = [v for v in arr if v % 2 == 0]
    if not ev:
        return []
    m = min(ev)
    return [m, arr.index(m)]


def _gen_p068():
    rng = _rng("P068")
    arrs = [
        [4, 2, 3], [1, 2, 3], [], [5, 0, 3, 0, 4, 2], [1], [2], [0], [1, 3, 5], [3, 5, 7, 9, 11],
        [2, 2, 2], [4, 4, 2, 2], [2, 4, 6], [6, 4, 2], [1, 1, 1, 2], [2, 1, 1, 1],
        [10000, 1, 1, 7, 1, 1], [1, 3, 5, 7, 4], [0, 0], [7, 6, 5, 4, 3, 2, 1, 0], [9, 8, 7, 6],
        [1, 2, 3, 4, 5, 6, 7, 8, 100], [100, 98, 96, 94, 2, 2], [11, 13, 15, 17, 19, 12],
        [10 ** 6 + 1, 10 ** 6, 10 ** 6 + 2], [1, 0, 1], [3, 1000, 3, 1000, 2000],
    ]
    for _ in range(45):
        n = rng.choice([1, 2, 3, 5, 8, 15, 40])
        hi = rng.choice([3, 10, 100, 10 ** 5])
        arrs.append([rng.randint(0, hi) for _ in range(n)])
    for _ in range(8):  # only odd values except possibly one
        n = rng.randint(1, 20)
        a = [rng.randrange(1, 100, 2) for _ in range(n)]
        if rng.random() < 0.5:
            a[rng.randrange(n)] = rng.randrange(0, 100, 2)
        arrs.append(a)
    big = [rng.randint(0, 10 ** 6) for _ in range(10000)]
    arrs.append(big)
    arrs.append([1] * 9999 + [2])
    arrs.append([2] * 10000)
    arrs.append([rng.randrange(1, 1000, 2) for _ in range(10000)])
    return [((a,), _o_p068(a)) for a in arrs]


# ---------------------------------------- P079 ----------------------------------------
def _gen_p079():
    rng = _rng("P079")
    vals = [15, 32, 0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 16, 31, 63, 64, 100, 127, 128, 255, 256, 1000,
            1023, 1024, 4096, 65535, 65536, 2 ** 31, 2 ** 32 - 1, 2 ** 62, 2 ** 64, 10 ** 18,
            10 ** 30]
    for _ in range(30):
        vals.append(rng.choice([rng.randint(0, 50), rng.randint(0, 5000), rng.randint(0, 10 ** 9)]))
    return [((v,), "db" + bin(v)[2:] + "db") for v in vals]


# ---------------------------------------- P087 ----------------------------------------
def _o_p087(lst, x):
    coords = [(i, j) for i in range(len(lst)) for j in range(len(lst[i])) if lst[i][j] == x]
    return sorted(coords, key=lambda c: (c[0], -c[1]))


def _gen_p087():
    rng = _rng("P087")
    cases = [
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([], 1), ([[], [1], [1, 2, 3]], 3), ([[]], 1), ([[], [], []], 5), ([[1]], 1), ([[1]], 2),
        ([[1, 1, 1], [1, 1], [1]], 1), ([[2, 2], [2, 2]], 2), ([[1, 2], [3, 4], [5, 6]], 4),
        ([[1, 2, 3], [], [3, 2, 1]], 3), ([[5], [5, 5], [5, 5, 5]], 5),
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 10), ([[0, 0], [0]], 0), ([[-1, 2, -1], [-1]], -1),
        ([[1, 2, 3, 4], [1, 2, 3], [1, 2], [1]], 1), ([[3, 1, 3, 1, 3]], 3), ([[3, 1, 3, 1, 3]], 1),
        ([[7, 7, 7, 7, 7, 7]], 7), ([[], [], [4]], 4), ([[4], [], []], 4),
    ]
    for _ in range(40):
        rows = rng.randint(0, 8)
        hi = rng.choice([2, 4, 9])
        lst = [[rng.randint(0, hi) for _ in range(rng.randint(0, 9))] for _ in range(rows)]
        cases.append((lst, rng.randint(0, hi + 1)))
    lst = [[rng.randint(0, 5) for _ in range(rng.randint(0, 60))] for _ in range(150)]
    cases.append((lst, 3))
    return [((l, x), _o_p087(l, x)) for l, x in cases]


# ---------------------------------------- P091 ----------------------------------------
def _o_p091(S):
    sentences = re.split(r"[.?!]\s*", S)
    return sum(1 for s in sentences if s[0:2] == "I ")


_P091_WORDS = ["the", "sky", "is", "blue", "I", "love", "weather", "it", "was", "amazing", "you",
               "we", "they", "went", "to", "school", "today", "and", "had", "fun", "i", "am", "an",
               "Is", "In", "It", "If", "I'm", "Ignore", "Idea", "Iron", "bored", "very", "so"]
_P091_STARTERS = ["The", "It", "In", "Is", "I'm", "If", "My", "Hello", "We", "i", "Ignore", "Idea",
                  "Have", "Do", "Why", "Hi", "Today", "Isaac", "Italy", "Ice", "A", "Wow", "Yes"]


def _gen_p091():
    rng = _rng("P091")
    strs = [
        "Hello world", "The sky is blue. The sun is shining. I love this weather", "I", "",
        "Is the sky blue?", "I am bored", "I am bored.", "I am bored. I am bored.",
        "Have you ever gone skydiving before? I did it once and it was amazing.",
        "I love it! I love it? I love it.", "I'm bored. I'm not.", "It is. In the end. If so.",
        "i am bored. i am not.", "Hello. I", "Hi! I", "Wow!!! I am amazed", "What? I do not know... I think so",
        "Hello world.I am bored", "Is it?I am sure", "Today I am bored. Tomorrow I will be bored.",
        "I think. I know. I believe. You think. You know.", "The weather is nice! I like it!",
        "Hello! How are you? I am fine. I am happy.", "I am. I am. I am.", "...", "?", "!", ".",
        "I am...I am", "Isaac is here. Italy is far. I am here.", "A. I B", "Hello.   I am here",
        "No sentences at all", "I have I and I", "Irene. Ian. I am.", "It is I. I am it.",
        "I   am bored", "x. I   am bored", "I am bored! ! ! I am bored?",
    ]
    for _ in range(45):
        parts = []
        nsent = rng.randint(1, 6)
        for k in range(nsent):
            if rng.random() < 0.45:
                first = "I"
                body = [rng.choice(_P091_WORDS) for _ in range(rng.randint(1, 5))]
            else:
                first = rng.choice(_P091_STARTERS)
                body = [rng.choice(_P091_WORDS) for _ in range(rng.randint(0, 5))]
            sent = " ".join([first] + body)
            last = k == nsent - 1
            if last and rng.random() < 0.4:
                parts.append(sent)
            else:
                delim = rng.choice(".?!") * (1 if rng.random() < 0.85 else 2)
                gap = " " * rng.choice([0, 1, 1, 1, 1, 2, 3]) if not last else rng.choice(["", " "])
                parts.append(sent + delim + gap)
        strs.append("".join(parts))
    big = " ".join(("I am bored. " if i % 3 == 0 else "It is fine! ") for i in range(3000))
    strs.append(big)
    return [((s,), _o_p091(s)) for s in strs]


# ---------------------------------------- P097 ----------------------------------------
def _gen_p097():
    rng = _rng("P097")
    cases = [(148, 412), (19, 28), (2020, 1851), (14, -15), (-6, -9), (0, 0), (0, 5), (5, 0), (1, 1),
             (9, 9), (10, 10), (-1, -1), (-19, 28), (19, -28), (-148, -412), (-12, 34), (-123, 45),
             (7, -7), (100, 99), (-100, -99), (-10, 5), (10 ** 12 + 3, 10 ** 9 + 7), (-(10 ** 15) - 9, 8),
             (123456789, 987654321), (-5, 3), (3, -5), (-2020, 1851), (65, 65), (-65, -65)]
    for _ in range(40):
        hi = rng.choice([20, 100, 10 ** 4, 10 ** 9])
        cases.append((rng.randint(-hi, hi), rng.randint(-hi, hi)))
    return [((a, b), (abs(a) % 10) * (abs(b) % 10)) for a, b in cases]


# ---------------------------------------- P108 ----------------------------------------
def _signed_digit_sum(n):
    s = str(abs(n))
    t = sum(int(c) for c in s)
    if n < 0:
        t -= 2 * int(s[0])
    return t


def _o_p108(arr):
    return sum(1 for v in arr if _signed_digit_sum(v) > 0)


def _gen_p108():
    rng = _rng("P108")
    arrs = [
        [], [-1, 11, -11], [1, 1, 2], [-1, -2, 0], [12, 23, 34, -45, -56, 0], [0], [1], [-1],
        [-10], [10], [-11], [-12], [-21], [-101], [-110], [-123], [-100], [100], [-99], [99],
        [-19, -91, -109, -190], [-1000, 1000, -1001, 1001], [0, 0, 0], [-5, -4, -3, 5, 4, 3],
        [-10, -20, -30, -11, -22, -33], [12345, -12345, 54321, -54321], [-9, 9, -90, 90, -99, 99],
        [-2000000, -1999999, -1000001, -1000000], [123456789, -123456789, -987654321],
        [-1, 2, -3, 4, -5, 6, -7, 8, -9, 10], [-31, -13, -22, -40, -4],
    ]
    for _ in range(45):
        n = rng.choice([1, 2, 4, 8, 15, 40])
        hi = rng.choice([9, 20, 100, 1000, 10 ** 6, 10 ** 12])
        arrs.append([rng.randint(-hi, hi) for _ in range(n)])
    arrs.append([rng.randint(-10 ** 5, 10 ** 5) for _ in range(5000)])
    return [((a,), _o_p108(a)) for a in arrs]


# ---------------------------------------- P117 ----------------------------------------
def _o_p117(s, n):
    res = []
    for w in s.split():
        if sum(1 for ch in w if ch.lower() not in "aeiou") == n:
            res.append(w)
    return res


def _gen_p117():
    rng = _rng("P117")
    cases = [
        ("Mary had a little lamb", 4), ("Mary had a little lamb", 3), ("simple white space", 2),
        ("Hello world", 4), ("Uncle sam", 3), ("", 0), ("", 3), ("a", 0), ("a", 1), ("b", 1),
        ("a e i o u", 0), ("A E I O U", 0), ("aEiOu bcd", 0), ("aEiOu bcd", 3), ("aEiOu bcd", 5),
        ("  leading and trailing  ", 3), ("  leading and trailing  ", 7), ("double  space  here", 2),
        ("a  a   a    a", 0), ("a  a   a    a", 1), ("   ", 0), ("   ", 1), ("Python is a popular language", 0),
        ("Python is a popular language", 1), ("Python is a popular language", 4),
        ("Python is a popular language", 6), ("Python is a popular language", 5),
        ("YyYy zZ", 2), ("YyYy zZ", 4), ("rhythm syzygy", 6), ("rhythm syzygy", 5), ("queue AEIOU", 0),
        ("Hello  World", 4), ("Hello  World", 3), ("one two three four five six", 2),
        ("one two three four five six", 3), ("one two three four five six", 1), ("x", 1), ("X", 1),
        ("The Quick Brown Fox Jumps", 3), ("The Quick Brown Fox Jumps", 4), ("The Quick Brown Fox Jumps", 2),
    ]
    letters = string.ascii_letters
    for _ in range(40):
        words = []
        for _ in range(rng.randint(0, 9)):
            w = "".join(rng.choice(letters if rng.random() < 0.5 else "aeiouAEIOUbcdxyzBCDXYZ")
                        for _ in range(rng.randint(1, 7)))
            words.append(w)
        s = " " * rng.choice([0, 0, 1, 2])
        for w in words:
            s += w + " " * rng.choice([1, 1, 1, 2, 3])
        if rng.random() < 0.5:
            s = s.rstrip(" ")
        cases.append((s, rng.randint(0, 6)))
    return [((s, n), _o_p117(s, n)) for s, n in cases]


# ---------------------------------------- P122 ----------------------------------------
def _o_p122(arr, k):
    return sum(x for x in arr[:k] if -100 < x < 100)


def _gen_p122():
    rng = _rng("P122")
    cases = [
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), ([-100, -89, -77, -55, 900, -44, -22, -11], 7),
        ([-99, -88, -77, -66, -55, -44, -33, -22, -11], 5), ([1], 1), ([100], 1), ([99], 1),
        ([-100], 1), ([-99], 1), ([0], 1), ([1000], 1), ([-1000], 1), ([5, 100, 5], 3), ([5, 100, 5], 2),
        ([5, 100, 5], 1), ([5, -100, 5], 3), ([10, 99, -99, 100, -100, 101, -101], 7),
        ([10, 99, -99, 100, -100, 101, -101], 6), ([10, 99, -99, 100, -100, 101, -101], 3),
        ([1, 2, 3, 4, 5], 5), ([1, 2, 3, 4, 5], 2), ([123, 456, 789], 3), ([-123, -456, -789], 3),
        ([9, 10, -9, -10], 4), ([9, 10, -9, -10], 2), ([99, 100, 101], 3), ([-99, -100, -101], 3),
        ([50, 60, 70, 80, 90, 100, 110], 7), ([-1, -2, -3, 1000, -4], 5), ([-1, -2, -3, 1000, -4], 4),
        ([10 ** 9, 5, -10 ** 9], 3), ([7, 7, 7, 7, 7, 7, 7, 7, 7, 7], 10), ([7, 7, 7, 7, 7, 7, 7, 7, 7, 7], 3),
    ]
    for _ in range(45):
        n = rng.choice([1, 2, 3, 5, 9, 20, 60])
        hi = rng.choice([50, 150, 1000])
        arr = [rng.randint(-hi, hi) for _ in range(n)]
        cases.append((arr, rng.randint(1, n)))
    arr = [rng.randint(-200, 200) for _ in range(100)]
    cases.append((arr, 100))
    cases.append((arr, 57))
    return [((a, k), _o_p122(a, k)) for a, k in cases]


# ---------------------------------------- P129 ----------------------------------------
def _o_p129(grid, k):
    n = len(grid)
    for r in range(n):
        for c in range(n):
            if grid[r][c] == 1:
                best = None
                for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    rr, cc = r + dr, c + dc
                    if 0 <= rr < n and 0 <= cc < n:
                        if best is None or grid[rr][cc] < best:
                            best = grid[rr][cc]
                return [1 if i % 2 == 0 else best for i in range(k)]
    raise ValueError("no 1")


def _gen_p129():
    rng = _rng("P129")
    cases = [
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3), ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
        ([[1, 2], [3, 4]], 1), ([[1, 2], [3, 4]], 2), ([[1, 2], [3, 4]], 5), ([[1, 2], [3, 4]], 10),
        ([[4, 3], [2, 1]], 4), ([[2, 1], [3, 4]], 3), ([[1, 3], [4, 2]], 6),
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 10), ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 8),
        ([[9, 8, 7], [6, 5, 4], [3, 2, 1]], 5), ([[9, 8, 7], [6, 1, 4], [3, 2, 5]], 9),
        ([[2, 7, 8, 9], [10, 11, 12, 6], [13, 14, 15, 5], [16, 4, 3, 1]], 7),
        ([[1, 10, 11, 12], [2, 9, 15, 14], [3, 8, 13, 16], [4, 5, 6, 7]], 12),
        ([[6, 1, 5], [2, 9, 7], [3, 4, 8]], 4), ([[6, 2, 5], [1, 9, 7], [3, 4, 8]], 6),
        ([[8, 7, 6], [9, 1, 5], [2, 3, 4]], 2), ([[8, 7, 6], [9, 3, 5], [2, 1, 4]], 3),
    ]
    for _ in range(40):
        n = rng.randint(2, 7)
        vals = list(range(1, n * n + 1))
        rng.shuffle(vals)
        grid = [vals[i * n:(i + 1) * n] for i in range(n)]
        k = rng.choice([1, 2, 3, 4, rng.randint(1, n * n), rng.randint(1, n * n), n * n, n * n + 1,
                        rng.randint(n * n, 3 * n * n)])
        cases.append((grid, k))
    for k in (100, 1001):
        n = 6
        vals = list(range(1, n * n + 1))
        rng.shuffle(vals)
        cases.append(([vals[i * n:(i + 1) * n] for i in range(n)], k))
    n = 10
    vals = list(range(1, n * n + 1))
    rng.shuffle(vals)
    cases.append(([vals[i * n:(i + 1) * n] for i in range(n)], 30))
    return [((g, k), _o_p129(g, k)) for g, k in cases]


# ---------------------------------------- P140 ----------------------------------------
def _o_p140(t):
    out, i = [], 0
    while i < len(t):
        if t[i] == " ":
            j = i
            while j < len(t) and t[j] == " ":
                j += 1
            out.append("-" if j - i > 2 else "_" * (j - i))
            i = j
        else:
            out.append(t[i])
            i += 1
    return "".join(out)


def _gen_p140():
    rng = _rng("P140")
    strs = [
        "Example", "Example 1", " Example 2", " Example   3", "Hey    there!", "Mudasir Hanif ", "",
        " ", "  ", "   ", "    ", "a b", "a  b", "a   b", "a    b", "a     b", "a b c d", "a  b  c",
        "a   b   c", "  a", "   a", "a  ", "a   ", "a ", "  a  ", "   a   ", " a b ", "  a  b  ",
        "Example  ", "Example   ", "Example    ", "x y  z   w    v     u", "      ", "hello  world!  ",
        "a-b c_d", "a - b", "a _ b", "- -", "_ _", " _ ", "tab\there now", "line\nbreak here", "A  B   C ",
        "one two  three   four    five     six      seven", "   leading", "trailing   ", "  both  ",
        "no_spaces-here", "1 2  3   4", "...  ...   ...", " " * 1000, "a" + " " * 1000 + "b",
        "word " * 500,
    ]
    chars = string.ascii_letters + string.digits + "_-.,!"
    for _ in range(45):
        s = " " * rng.choice([0, 0, 1, 2, 3, 5])
        for _ in range(rng.randint(0, 6)):
            s += "".join(rng.choice(chars) for _ in range(rng.randint(1, 5)))
            s += " " * rng.choice([0, 1, 1, 1, 2, 2, 3, 4, 6])
        strs.append(s)
    return [((s,), _o_p140(s)) for s in strs]


# ---------------------------------------- P142 ----------------------------------------
def _o_p142(lst):
    tot = 0
    for i, v in enumerate(lst):
        if i % 3 == 0:
            tot += v * v
        elif i % 4 == 0:
            tot += v ** 3
        else:
            tot += v
    return tot


def _gen_p142():
    rng = _rng("P142")
    lsts = [
        [1, 2, 3], [], [-1, -5, 2, -1, -5], [0], [1], [-1], [2], [-2], [1, 1], [1, 1, 1],
        [1, 1, 1, 1], [1, 1, 1, 1, 1], [2, 2, 2, 2, 2], [3, 3, 3, 3, 3, 3], [1, 2, 3, 4, 5, 6, 7, 8, 9],
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13], [-1] * 13, [2] * 13, [1] * 25, [-3, 3, -3, 3, -3, 3, -3, 3, -3, 3],
        [100, 100, 100, 100, 100], [0, 0, 0, 0, 5], [0, 0, 0, 0, 0, 0, 0, 0, 5], [0] * 12 + [5],
        [0] * 8 + [-2], [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120],
        [-100, -200, -300, -400, -500, -600, -700, -800, -900],
    ]
    for _ in range(45):
        n = rng.choice([1, 2, 3, 4, 5, 6, 9, 13, 20, 50])
        hi = rng.choice([3, 10, 100, 1000])
        lsts.append([rng.randint(-hi, hi) for _ in range(n)])
    lsts.append([rng.randint(-1000, 1000) for _ in range(5000)])
    return [((l,), _o_p142(l)) for l in lsts]


# ---------------------------------------- P148 ----------------------------------------
_PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")


def _o_p148(p1, p2):
    if p1 not in _PLANETS or p2 not in _PLANETS:
        return ()
    i, j = _PLANETS.index(p1), _PLANETS.index(p2)
    if i > j:
        i, j = j, i
    return tuple(_PLANETS[i + 1:j])


def _gen_p148():
    cases = [("Jupiter", "Neptune"), ("Earth", "Mercury"), ("Mercury", "Uranus")]
    for a in _PLANETS:
        for b in _PLANETS:
            cases.append((a, b))
    bad = ["Pluto", "Makemake", "Sun", "Moon", "", " ", "Planet X", "Mercuryy", "Jupitr", "Eart", "Ceres",
           "Neptun", "Saturns", "Mars1", "Halley", "Titan", "Eris"]
    for b in bad:
        cases.append((b, "Earth"))
        cases.append(("Mars", b))
        cases.append((b, b))
    cases.append(("Pluto", "Sun"))
    cases.append(("Neptune", "Pluto"))
    cases.append(("Pluto", "Mercury"))
    return [((a, b), _o_p148(a, b)) for a, b in cases]


# ---------------------------------------- P150 ----------------------------------------
def _gen_p150():
    rng = _rng("P150")
    ns = [7, 15, -2, 0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 16, 17, 18, 19, 20, 21, 23, 25, 27,
          29, 31, 35, 37, 49, 51, 53, 91, 97, 100, 101, 121, 143, 169, 221, 289, 341, 361, 391, 529,
          561, 1105, 1729, 7919, 7921, 8191, 10007, 10201, 65537, 99991, 104729, 104730, 524287,
          999983, 999979 * 1, 1000003, 1000001, -1, -3, -7, -11, -13, -100, -9973, -1000003]
    for _ in range(40):
        ns.append(rng.choice([rng.randint(-50, 100), rng.randint(0, 1000), rng.randint(0, 10 ** 5),
                              rng.randint(0, 10 ** 6)]))
    ns.append(2 * 3 * 5 * 7 * 11 * 13)
    ns.append(1009 * 1013)
    ns.append(10 ** 6 + 3)
    cases = []
    for n in ns:
        x = rng.randint(-100, 100)
        y = rng.randint(-100, 100)
        while y == x:
            y = rng.randint(-100, 100)
        cases.append(((n, x, y), x if _is_prime(n) else y))
    for (n, x, y) in [(7, 34, 12), (15, 8, 5), (-2, 0, 1), (2, 1, 0), (1, 5, 6), (3, 10 ** 12, -10 ** 12),
                      (4, 10 ** 12, -10 ** 12), (13, 0, 1), (9, 0, 1), (97, -5, -6), (0, 0, 1), (0, 1, 0)]:
        cases.append(((n, x, y), x if _is_prime(n) else y))
    return cases


_GENERATORS = {
    "P001": _gen_p001, "P003": _gen_p003, "P021": _gen_p021, "P044": _gen_p044, "P045": _gen_p045,
    "P049": _gen_p049, "P051": _gen_p051, "P068": _gen_p068, "P079": _gen_p079, "P087": _gen_p087,
    "P091": _gen_p091, "P097": _gen_p097, "P108": _gen_p108, "P117": _gen_p117, "P122": _gen_p122,
    "P129": _gen_p129, "P140": _gen_p140, "P142": _gen_p142, "P148": _gen_p148, "P150": _gen_p150,
}


# --------------------------------------------------------------------------------------
# public API
# --------------------------------------------------------------------------------------
_LAST = {"detail": ""}   # last child verdict text (diagnostics only)


def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _verify(task_id, code):
    if not isinstance(task_id, str) or task_id not in FUNC_NAMES:
        return "FAIL"
    if not isinstance(code, str):
        return "FAIL"
    if "\x00" in code:
        return "FAIL"
    cases = _GENERATORS[task_id]()
    spec = {
        "name": FUNC_NAMES[task_id],
        "kind": KINDS[task_id],
        "cases": cases,
        "per_call": PER_CALL_TIMEOUT,
        "load_timeout": LOAD_TIMEOUT,
    }
    tmp = tempfile.mkdtemp(prefix="g3grader_")
    proc = None
    try:
        with open(os.path.join(tmp, "cases.pkl"), "wb") as f:
            pickle.dump(spec, f, protocol=4)
        with open(os.path.join(tmp, "submission_code.txt"), "w", encoding="utf-8", errors="surrogatepass") as f:
            f.write(code)
        runner = os.path.join(tmp, "runner.py")
        with open(runner, "w", encoding="utf-8") as f:
            f.write(_RUNNER)
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
        env["PYTHONHASHSEED"] = "0"
        for v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            env[v] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        proc = subprocess.Popen(
            [sys.executable or "python3", runner, tmp],
            cwd=tmp, env=env,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            proc.wait(timeout=TOTAL_TIMEOUT)
        except subprocess.TimeoutExpired:
            _kill_group(proc)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
            return "FAIL"
        _kill_group(proc)  # stray children of the submission
        try:
            with open(os.path.join(tmp, "result.txt"), "r") as f:
                verdict = f.read().strip()
        except Exception:
            return "FAIL"
        _LAST["detail"] = verdict
        return "PASS" if verdict == "PASS" else "FAIL"
    finally:
        if proc is not None and proc.poll() is None:
            _kill_group(proc)
        shutil.rmtree(tmp, ignore_errors=True)


def verify(task_id, code):
    try:
        return _verify(task_id, code)
    except BaseException:
        return "FAIL"


if __name__ == "__main__":
    # tiny CLI: python verifier.py TASK_ID path/to/solution.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding="utf-8") as fh:
            print(verify(sys.argv[1], fh.read()))
