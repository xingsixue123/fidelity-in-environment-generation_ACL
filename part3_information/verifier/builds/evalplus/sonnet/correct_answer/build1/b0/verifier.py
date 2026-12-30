"""Hidden grader for the function-level tasks (see DECISIONS.md).

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

The submission is written to a temp dir and executed in a separate Python
process (this very file, started in worker mode).  The worker builds the test
cases *before* it executes the submission, runs the submitted function on deep
copies of the inputs and compares with an independent reference
implementation written from the problem statement.
"""
import copy
import json
import math
import numbers
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile

PYTHON = sys.executable or "python3"
TIMEOUT_SECONDS = 16  # hard wall-clock limit for one submission (all cases)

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


# --------------------------------------------------------------------------
# helpers for comparing outputs
# --------------------------------------------------------------------------
def _is_bool(r):
    return isinstance(r, bool) or type(r).__name__ == "bool_"


def _is_int(r):
    return isinstance(r, numbers.Integral) and not _is_bool(r)


def _is_real(r):
    return isinstance(r, numbers.Real) and not _is_bool(r)


def chk_bool(r, e):
    return _is_bool(r) and bool(r) == e


def chk_int(r, e):
    return _is_int(r) and int(r) == e


def chk_str(r, e):
    return type(r) is str and r == e


def chk_list(r, e):
    return type(r) is list and r == e


def chk_tuple(r, e):
    return type(r) is tuple and r == e


def chk_float(r, e):
    if not _is_real(r):
        return False
    r = float(r)
    return math.isfinite(r) and math.isclose(r, e, rel_tol=1e-9, abs_tol=1e-9)


def chk_float_list(r, e):
    if type(r) is not list or len(r) != len(e):
        return False
    for a, b in zip(r, e):
        if not _is_real(a):
            return False
        a = float(a)
        if not math.isfinite(a) or abs(a - b) > 1e-6:
            return False
    return True


def chk_same(r, e):
    """Used for P150 where the returned object is x or y itself."""
    return type(r) is type(e) and r == e


# --------------------------------------------------------------------------
# P001  separate_paren_groups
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


def _dyck(r, pairs):
    s, opens, depth = [], pairs, 0
    while opens > 0 or depth > 0:
        if opens > 0 and (depth == 0 or r.random() < 0.5):
            s.append("(")
            opens -= 1
            depth += 1
        else:
            s.append(")")
            depth -= 1
    return "".join(s)


def _spaced(r, s, p, maxsp):
    out = []
    if r.random() < 0.5:
        out.append(" " * r.randint(0, maxsp))
    for ch in s:
        out.append(ch)
        if r.random() < p:
            out.append(" " * r.randint(1, maxsp))
    return "".join(out)


def cases_P001():
    r = random.Random("P001")
    fixed = [
        "( ) (( )) (( )( ))",
        "(()()) ((())) () ((())()())",
        "() (()) ((())) (((())))",
        "",
        "   ",
        "()",
        "(())",
        "()()()",
        "((()))",
        "(()())(())",
        " ( ( ) ) ",
        "( )( )( )",
        "(()(()))()",
        "((()())(()))",
        "()  ()    ()",
        "(  (  ) (  )  )",
    ]
    strs = list(fixed)
    for _ in range(60):
        k = r.randint(1, 6)
        groups = ["(" + _dyck(r, r.randint(0, 6)) + ")" for _ in range(k)]
        base = "".join(groups)
        strs.append(_spaced(r, base, r.choice([0.0, 0.3, 0.8]), 3))
    # a long one
    groups = ["(" + _dyck(r, r.randint(0, 8)) + ")" for _ in range(150)]
    strs.append(_spaced(r, "".join(groups), 0.3, 2))
    return [((s,), ref_P001(s)) for s in strs]


# --------------------------------------------------------------------------
# P003  below_zero
# --------------------------------------------------------------------------
def ref_P003(ops):
    b = 0
    for o in ops:
        b += o
        if b < 0:
            return True
    return False


def cases_P003():
    r = random.Random("P003")
    lists = [
        [],
        [0],
        [1, 2, 3],
        [1, 2, -4, 5],
        [-1],
        [1, -1],
        [1, -2],
        [5, -5],
        [5, -5, -1],
        [0, 0, 0],
        [-5, 10],
        [10, -10, 10, -10],
        [3, -2, -1, 4, -4, 1],
        [1, 2, -3, 1, 2, -3, -1],
        [1, -1, 1, -1, 1, -1, 1, -2],
        [1, 2, -3, 1, 2, -3, 1, 2, -3],
        [100, -50, -50, 5],
        [100, -50, -50, -5],
        [1, 1, 1, 1, -4],
        [1, 1, 1, 1, -5],
        [-3, 3, -3, 3],
        [2, -1, 2, -1, 2, -1, -4],
        [-2, 5, 7, -3, 9],
    ]
    # random lists
    for _ in range(60):
        n = r.randint(0, 25)
        lists.append([r.randint(-10, 10) for _ in range(n)])
    # lists whose prefix sums stay >= 0 (expected False) and one-off dips
    for _ in range(40):
        n = r.randint(1, 30)
        bal, ops = 0, []
        for _ in range(n):
            lo = -bal
            v = r.randint(max(lo, -8), 8)
            ops.append(v)
            bal += v
        lists.append(ops)
        if r.random() < 0.7:
            dip = list(ops)
            i = r.randrange(len(dip))
            # make the balance reach exactly -1 at some point afterwards
            pre = sum(dip[:i])
            dip[i] -= pre + 1 + (0 if r.random() < 0.5 else 0)
            lists.append(dip)
        # dip at the very end only
        bal2 = sum(ops)
        lists.append(ops + [-(bal2 + 1)])
        lists.append(ops + [-bal2])
    # long list
    lists.append([1] * 500 + [-500])
    lists.append([1] * 500 + [-501])
    lists.append([-1] + [1000] * 500)
    return [((l,), ref_P003(l)) for l in lists]


# --------------------------------------------------------------------------
# P021  rescale_to_unit
# --------------------------------------------------------------------------
def ref_P021(nums):
    mn, mx = min(nums), max(nums)
    return [(x - mn) / (mx - mn) for x in nums]


def cases_P021():
    r = random.Random("P021")
    lists = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, 49.9],
        [100.0, 49.9],
        [1.0, 2.0, 3.0, 4.0, 5.0][::-1],
        [-1.0, 0.0, 1.0],
        [3.0, 1.0, 2.0, 1.0, 3.0],
        [10.0, 20.0],
        [5.0, -5.0],
        [0.0, 1.0],
        [1.0, 0.0],
        [1e6, 1e6 + 1.0, 1e6 + 0.5],
        [0.001, 0.002, 0.0015],
        [-100.5, 200.25, 0.0, 33.3],
        [7.0, 7.0, 8.0],
        [7.0, 8.0, 8.0, 7.0],
        [11.0, 22.0, 33.0, 44.0, 55.0, 66.0],
    ]
    for _ in range(40):
        n = r.randint(2, 25)
        scale = r.choice([1.0, 10.0, 1000.0, 1e-3])
        off = r.choice([0.0, -50.0, 1e4])
        l = [round(r.uniform(-1, 1) * scale + off, r.choice([1, 3, 6])) for _ in range(n)]
        if max(l) == min(l):
            l[0] += scale
        lists.append(l)
    for _ in range(10):
        n = r.randint(2, 12)
        l = [float(r.randint(-20, 20)) for _ in range(n)]
        if max(l) == min(l):
            l[0] += 1.0
        lists.append(l)
    l = [r.uniform(-5, 5) for _ in range(1000)]
    lists.append(l)
    return [((l,), ref_P021(l)) for l in lists]


# --------------------------------------------------------------------------
# P044  change_base   (x >= 1, 2 <= base <= 9)
# --------------------------------------------------------------------------
def ref_P044(x, base):
    out = ""
    while x > 0:
        out = str(x % base) + out
        x //= base
    return out


def cases_P044():
    r = random.Random("P044")
    pairs = [(8, 3), (8, 2), (7, 2), (1, 2), (1, 9), (2, 2), (9, 9), (10, 9), (8, 9),
             (100, 2), (255, 8), (64, 8), (81, 9), (80, 9), (15, 4), (27, 3), (26, 3)]
    for b in range(2, 10):
        for x in range(1, 12):
            pairs.append((x, b))
    for _ in range(60):
        pairs.append((r.randint(1, 10 ** 6), r.randint(2, 9)))
    for _ in range(10):
        pairs.append((r.randint(1, 10 ** 18), r.randint(2, 9)))
    return [((x, b), ref_P044(x, b)) for x, b in pairs]


# --------------------------------------------------------------------------
# P045  triangle_area
# --------------------------------------------------------------------------
def cases_P045():
    r = random.Random("P045")
    pairs = [(5, 3), (4, 3), (7, 3), (10, 10), (1, 1), (3, 4), (2, 2), (6, 7), (0.5, 0.5),
             (2.5, 4), (1e6, 1e6), (100, 1), (9, 9), (3.3, 2.2), (1, 100)]
    for _ in range(30):
        pairs.append((r.randint(1, 100), r.randint(1, 100)))
    for _ in range(20):
        pairs.append((round(r.uniform(0.1, 100), 2), round(r.uniform(0.1, 100), 2)))
    for _ in range(10):
        pairs.append((r.randint(1, 100), round(r.uniform(0.1, 100), 2)))
    return [((a, h), a * h / 2) for a, h in pairs]


# --------------------------------------------------------------------------
# P049  modp   (n >= 0, p >= 2)
# --------------------------------------------------------------------------
def cases_P049():
    r = random.Random("P049")
    pairs = [(3, 5), (1101, 101), (0, 101), (3, 11), (100, 101), (0, 2), (1, 2), (5, 2),
             (10, 1000), (10, 1024), (10, 1025), (64, 10 ** 9 + 7), (1000, 10 ** 9 + 7),
             (1, 3), (2, 3), (3, 3), (0, 3), (7, 100), (100, 100), (31, 2 ** 31 - 1),
             (62, 2 ** 31), (200, 997)]
    for _ in range(40):
        pairs.append((r.randint(0, 2000), r.randint(2, 5000)))
    for _ in range(10):
        pairs.append((r.randint(0, 10 ** 5), r.randint(2, 10 ** 9)))
    pairs.append((10 ** 6, 10 ** 9 + 7))
    pairs.append((10 ** 6 - 1, 1000003))
    return [((n, p), pow(2, n, p)) for n, p in pairs]


# --------------------------------------------------------------------------
# P051  remove_vowels
# --------------------------------------------------------------------------
def ref_P051(t):
    return "".join(c for c in t if c not in "aeiouAEIOU")


def cases_P051():
    r = random.Random("P051")
    strs = ["", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd", "AEIOUaeiou", "yY",
            "Hello, World!", "The quick brown fox jumps over the lazy dog", "  a e i  ",
            "12345", "bcdfg", "\n\n", "a\nb\nc\n", "UPPER lower MiXeD", "xyz XYZ", "queue",
            "rhythm", "OUIJA", "e", "Eee", "hello\tworld", "a.b,c;d!e?"]
    alpha = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ aeiouAEIOU\n0123456789.,!?-_"
    for _ in range(50):
        strs.append("".join(r.choice(alpha) for _ in range(r.randint(0, 40))))
    strs.append("".join(r.choice(alpha) for _ in range(5000)))
    return [((s,), ref_P051(s)) for s in strs]


# --------------------------------------------------------------------------
# P068  pluck
# --------------------------------------------------------------------------
def ref_P068(arr):
    best = None
    for i, v in enumerate(arr):
        if v % 2 == 0 and (best is None or v < best[0]):
            best = [v, i]
    return best if best is not None else []


def cases_P068():
    r = random.Random("P068")
    arrs = [[4, 2, 3], [1, 2, 3], [], [5, 0, 3, 0, 4, 2], [1], [2], [0], [1, 3, 5, 7], [7, 6, 5, 4, 3, 2, 1],
            [2, 2, 2], [10, 8, 8, 6, 6], [3, 3, 3, 0], [0, 0, 0], [1, 1, 2, 1, 1], [9, 4, 9, 4, 8],
            [100, 50, 25, 12, 6, 3], [1, 0], [0, 1], [3, 1, 4, 1, 5, 9, 2, 6]]
    for _ in range(80):
        n = r.randint(1, 30)
        hi = r.choice([3, 10, 50, 1000])
        arrs.append([r.randint(0, hi) for _ in range(n)])
    # all odd, long arrays
    arrs.append([2 * r.randint(0, 10 ** 8) + 1 for _ in range(10000)])
    a = [r.randint(0, 10 ** 9) for _ in range(10000)]
    arrs.append(a)
    a = [r.randint(1, 10 ** 9) for _ in range(10000)]
    a[9999] = 0
    arrs.append(a)
    arrs.append([2 * r.randint(0, 100) for _ in range(10000)])
    return [((a,), ref_P068(a)) for a in arrs]


# --------------------------------------------------------------------------
# P079  decimal_to_binary   (non-negative ints)
# --------------------------------------------------------------------------
def cases_P079():
    r = random.Random("P079")
    ns = [15, 32, 0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 16, 31, 63, 64, 100, 255, 256, 1023, 1024, 2 ** 31, 2 ** 63 - 1]
    ns += list(range(0, 40))
    for _ in range(40):
        ns.append(r.randint(0, 10 ** r.randint(1, 18)))
    return [((n,), "db" + bin(n)[2:] + "db") for n in ns]


# --------------------------------------------------------------------------
# P087  get_row
# --------------------------------------------------------------------------
def ref_P087(lst, x):
    out = []
    for i, row in enumerate(lst):
        for j in range(len(row) - 1, -1, -1):
            if row[j] == x:
                out.append((i, j))
    return out


def cases_P087():
    r = random.Random("P087")
    cs = [
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([], 1),
        ([[], [1], [1, 2, 3]], 3),
        ([[1, 1, 1], [1, 1], [1]], 1),
        ([[]], 1),
        ([[], [], []], 5),
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6]], 7),
        ([[5]], 5),
        ([[5]], 4),
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 5),
        ([[0, 0], [0], [0, 0, 0]], 0),
        ([[3, 2, 1, 2, 3], [2, 2], [], [2]], 2),
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 2),
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 6),
    ]
    for _ in range(60):
        rows = r.randint(0, 8)
        hi = r.choice([2, 4, 9])
        lst = [[r.randint(0, hi) for _ in range(r.randint(0, 8))] for _ in range(rows)]
        cs.append((lst, r.randint(0, hi)))
    lst = [[r.randint(0, 3) for _ in range(r.randint(0, 40))] for _ in range(60)]
    cs.append((lst, 2))
    return [((l, x), ref_P087(l, x)) for l, x in cs]


# --------------------------------------------------------------------------
# P091  is_bored
#   Only "unambiguous" inputs are generated: no leading whitespace at the start
#   of the text, and the word "I" that opens a sentence is always followed by a
#   single space and at least one more word (no "I,", "I'm", "I" alone, ...).
# --------------------------------------------------------------------------
def ref_P091(s):
    return sum(1 for piece in re.split(r"[.?!]", s) if piece.lstrip(" ").startswith("I "))


def cases_P091():
    r = random.Random("P091")
    strs = [
        "Hello world",
        "The sky is blue. The sun is shining. I love this weather",
        "",
        "I am here",
        "I am here. I am there",
        "I am here! I am there? I am nowhere.",
        "Is it? It is. In it. I think so",
        "Hi. I am Bob",
        "Hello world. i am not counted",
        "You and I are friends. We know I am right",
        "I love it...I really do",
        "What?!I do not know",
        "Wow! I like it. Do you? I do",
        "......",
        "I do. I do. I do. I do",
        "Ice is cold. Fire is hot. I am neither",
        "The end.",
        "Hello.I am here",
        "A?B!C.I am",
        "Indeed I am. Isn't it?",
        "No sentence starts with it. Not even this one! Or this?",
        "I like it!   I do too?    I am sure.   Me too",
    ]
    words = ["The", "sky", "is", "blue", "Hello", "world", "I", "It", "Is", "In", "if", "i", "this", "weather",
             "love", "think", "am", "Ice", "Inside", "so", "very", "much", "Iris", "IT", "ID"]
    for _ in range(80):
        nsent = r.randint(1, 6)
        parts = []
        for k in range(nsent):
            if r.random() < 0.5:
                first = "I"
                rest = [r.choice(words) for _ in range(r.randint(1, 5))]
                sent = " ".join([first] + rest)
            else:
                ws = [r.choice(words) for _ in range(r.randint(1, 5))]
                if ws[0] == "I":
                    ws[0] = r.choice(["It", "Is", "In", "so", "i"])
                sent = " ".join(ws)
                if len(ws) == 1 and ws[0] == "I":
                    sent = "so"
            parts.append(sent)
        out = parts[0]
        for p in parts[1:]:
            out += r.choice([".", "?", "!", "..", "!!", "?."]) + " " * r.choice([0, 1, 1, 1, 2, 3]) + p
        if r.random() < 0.5:
            out += r.choice([".", "?", "!"])
        strs.append(out)
    return [((s,), ref_P091(s)) for s in strs]


# --------------------------------------------------------------------------
# P097  multiply
# --------------------------------------------------------------------------
def cases_P097():
    r = random.Random("P097")
    pairs = [(148, 412), (19, 28), (2020, 1851), (14, -15), (0, 0), (0, 5), (5, 0), (7, 8), (-7, 8),
             (-7, -8), (10, 10), (-10, 25), (123456789, 987654321), (1, 1), (9, 9), (-9, 9),
             (100, 100), (-1, -1), (5, 5), (-25, 4), (3, 17), (-123, 456), (10 ** 18 + 3, 10 ** 12 + 7)]
    for _ in range(60):
        pairs.append((r.randint(-10 ** 5, 10 ** 5), r.randint(-10 ** 5, 10 ** 5)))
    for _ in range(20):
        pairs.append((r.randint(-99, 99), r.randint(-99, 99)))
    return [((a, b), (abs(a) % 10) * (abs(b) % 10)) for a, b in pairs]


# --------------------------------------------------------------------------
# P108  count_nums
# --------------------------------------------------------------------------
def _sd(n):
    ds = [int(c) for c in str(abs(n))]
    if n < 0:
        ds[0] = -ds[0]
    return sum(ds)


def ref_P108(arr):
    return sum(1 for n in arr if _sd(n) > 0)


def cases_P108():
    r = random.Random("P108")
    arrs = [[], [-1, 11, -11], [1, 1, 2], [0], [-1], [1], [-10], [10], [-12], [-19], [-100], [100],
            [0, 0, 0], [-1, -2, -3], [-45, 45, 54, -54], [111, -111, 123, -123, 321, -321],
            [-21, 21, -30, 30], [-11, -22, -33], [12, -12, -13, 13], [-123456789, 123456789],
            [-98, 98, -99, 99, -90, 90], [-1000, 1000, -1001, 1001], [-5, 5, -50, 50, -500, 500]]
    for _ in range(50):
        n = r.randint(0, 15)
        e = r.choice([1, 2, 3, 6])
        arrs.append([r.randint(-10 ** e, 10 ** e) for _ in range(n)])
    arrs.append([r.randint(-10 ** 12, 10 ** 12) for _ in range(500)])
    return [((a,), ref_P108(a)) for a in arrs]


# --------------------------------------------------------------------------
# P117  select_words  (n >= 1; 'y' counts as a consonant per the example "Mary")
# --------------------------------------------------------------------------
def ref_P117(s, n):
    return [w for w in s.split() if sum(1 for c in w.lower() if c not in "aeiou") == n]


def cases_P117():
    r = random.Random("P117")
    cs = [
        ("Mary had a little lamb", 4),
        ("Mary had a little lamb", 3),
        ("simple white space", 2),
        ("Hello world", 4),
        ("Uncle sam", 3),
        ("", 1),
        ("", 5),
        ("   ", 2),
        ("a e i o u", 1),
        ("a e i o u", 2),
        ("Mary had a little lamb", 1),
        ("Mary had a little lamb", 2),
        ("Mary had a little lamb", 5),
        ("Mary had a little lamb", 6),
        ("Why try my rhythm", 1),
        ("Why try my rhythm", 2),
        ("Why try my rhythm", 3),
        ("Why try my rhythm", 6),
        ("AEIOU BCDFG BcDfG", 5),
        ("AEIOU BCDFG BcDfG", 0 + 1),
        ("  leading and trailing  ", 3),
        ("  leading and trailing  ", 2),
        ("multiple    spaces   here", 4),
        ("multiple    spaces   here", 2),
        ("The Quick BROWN fox", 3),
        ("The Quick BROWN fox", 2),
        ("The Quick BROWN fox", 4),
        ("a", 1),
        ("b", 1),
        ("B", 1),
        ("Ab", 1),
        ("AB", 1),
    ]
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    vow = "aeiouAEIOU"
    con = "".join(c for c in letters if c not in vow)
    for _ in range(80):
        nw = r.randint(0, 8)
        words = []
        for _ in range(nw):
            L = r.randint(1, 9)
            pv = r.choice([0.2, 0.4, 0.6])
            words.append("".join(r.choice(vow) if r.random() < pv else r.choice(con) for _ in range(L)))
        s = ""
        if r.random() < 0.2:
            s += " " * r.randint(1, 3)
        for i, w in enumerate(words):
            if i:
                s += " " * r.choice([1, 1, 1, 2, 3])
            s += w
        if r.random() < 0.2:
            s += " " * r.randint(1, 3)
        counts = [sum(1 for c in w.lower() if c not in "aeiou") for w in words if w]
        if counts and r.random() < 0.8:
            n = r.choice(counts)
        else:
            n = r.randint(1, 8)
        if n >= 1:
            cs.append((s, n))
    return [((s, n), ref_P117(s, n)) for s, n in cs]


# --------------------------------------------------------------------------
# P122  add_elements
#   Values in [-99, -10] are never generated (the statement does not say
#   whether the minus sign counts as a "digit position").
# --------------------------------------------------------------------------
def ref_P122(arr, k):
    return sum(v for v in arr[:k] if abs(v) < 100)


def _p122_val(r):
    c = r.random()
    if c < 0.25:
        return r.randint(-9, 9)
    if c < 0.55:
        return r.randint(10, 99)
    if c < 0.85:
        return r.randint(100, 5000)
    return r.randint(-5000, -100)


def cases_P122():
    r = random.Random("P122")
    cs = [
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
        ([1, -2, -3, 41, 57, 76, 87, 88, 99], 3),
        ([111, 121, 3, 4000, 5, 6], 2),
        ([11, 21, 3, 90, 5, 6, 7, 8, 9], 4),
        ([1], 1),
        ([100], 1),
        ([99], 1),
        ([10], 1),
        ([0], 1),
        ([-5], 1),
        ([-100], 1),
        ([-9, 9, -1], 3),
        ([100, 200, 300, 5], 4),
        ([100, 200, 300, 5], 3),
        ([1, 2, 3, 4, 5], 5),
        ([1, 2, 3, 4, 5], 1),
        ([1000, 999, 99, 100, 10, 9], 6),
        ([-100, -101, -1000, 7], 4),
        ([50, 60, 70, 80, 90, 100, 110], 7),
        ([50, 60, 70, 80, 90, 100, 110], 5),
    ]
    for _ in range(80):
        n = r.randint(1, 15)
        arr = [_p122_val(r) for _ in range(n)]
        cs.append((arr, r.randint(1, n)))
    arr = [_p122_val(r) for _ in range(100)]
    cs.append((arr, 100))
    cs.append((arr, 50))
    cs.append((arr, 1))
    return [((a, k), ref_P122(a, k)) for a, k in cs]


# --------------------------------------------------------------------------
# P129  minPath
#   The minimum path starts at the cell holding 1 and alternates between 1 and
#   its smallest neighbour.
# --------------------------------------------------------------------------
def ref_P129(grid, k):
    n = len(grid)
    for i in range(n):
        for j in range(n):
            if grid[i][j] == 1:
                pi, pj = i, j
    nb = []
    for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        a, b = pi + di, pj + dj
        if 0 <= a < n and 0 <= b < n:
            nb.append(grid[a][b])
    m = min(nb)
    return [1 if i % 2 == 0 else m for i in range(k)]


def cases_P129():
    r = random.Random("P129")
    cs = [
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3),
        ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 1),
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 4),
        ([[1, 3], [4, 2]], 10),
        ([[1, 3], [2, 4]], 5),
        ([[2, 1], [3, 4]], 2),
        ([[4, 3], [2, 1]], 6),
        ([[6, 4, 13, 10], [5, 7, 12, 1], [3, 16, 11, 15], [8, 14, 9, 2]], 7),
        ([[8, 14, 9, 2], [6, 4, 13, 15], [5, 7, 1, 12], [3, 10, 11, 16]], 5),
        ([[11, 8, 7, 2], [5, 16, 14, 4], [9, 3, 15, 6], [12, 13, 10, 1]], 8),
        ([[12, 13, 10, 1], [9, 3, 15, 6], [5, 16, 14, 4], [11, 8, 7, 2]], 9),
        ([[2, 7, 4], [3, 1, 5], [6, 8, 9]], 8),
        ([[6, 1, 5], [3, 8, 9], [2, 7, 4]], 8),
        ([[1, 2], [3, 4]], 1),
        ([[1, 2], [3, 4]], 2),
        ([[1, 4], [3, 2]], 7),
        ([[9, 8, 7], [6, 5, 4], [3, 2, 1]], 6),
        ([[9, 8, 7], [6, 5, 4], [3, 2, 1]], 7),
    ]
    for _ in range(40):
        n = r.randint(2, 6)
        vals = list(range(1, n * n + 1))
        r.shuffle(vals)
        grid = [vals[i * n:(i + 1) * n] for i in range(n)]
        kmax = {2: 12, 3: 10, 4: 8}.get(n, 6)
        cs.append((grid, r.randint(1, kmax)))
    # a few larger k on small grids (still cheap for DP / greedy solutions)
    for _ in range(3):
        n = 3
        vals = list(range(1, 10))
        r.shuffle(vals)
        grid = [vals[i * 3:(i + 1) * 3] for i in range(3)]
        cs.append((grid, r.choice([13, 14])))
    return [((g, k), ref_P129(g, k)) for g, k in cs]


# --------------------------------------------------------------------------
# P140  fix_spaces   (only the space character ' ' is a space)
# --------------------------------------------------------------------------
def ref_P140(t):
    def f(m):
        n = len(m.group())
        return "-" if n > 2 else "_" * n

    return re.sub(" +", f, t)


def cases_P140():
    r = random.Random("P140")
    strs = ["Example", "Example 1", " Example 2", " Example   3", "", " ", "  ", "   ", "    ", "     ",
            "a b", "a  b", "a   b", "a    b", "a     b", "a b  c   d    e", "  a", "   a", "a  ", "a   ",
            "a ", " a ", "   a   ", "  a  ", "a_b", "a-b", "a _ b", "a  -  b", "x y  z   w", "Hello World  !",
            "one two three", "   leading and trailing   ", "a b c d e f g", "ab  cd   ef    gh     ij",
            "1 2  3   4", " _ ", "-  -", "    ab"]
    alpha = "abcXYZ019_-.,"
    for _ in range(80):
        L = r.randint(0, 30)
        pieces = []
        for _ in range(L):
            if r.random() < 0.35:
                pieces.append(" " * r.choice([1, 1, 2, 2, 3, 4, 5, 7]))
            else:
                pieces.append(r.choice(alpha))
        strs.append("".join(pieces))
    strs.append("".join(r.choice(["a", " ", "  ", "   "]) for _ in range(3000)))
    return [((s,), ref_P140(s)) for s in strs]


# --------------------------------------------------------------------------
# P142  sum_squares
# --------------------------------------------------------------------------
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
    r = random.Random("P142")
    lsts = [[1, 2, 3], [], [-1, -5, 2, -1, -5], [0], [5], [-5], [1, 1, 1, 1, 1], [1, 1, 1, 1, 2],
            [1] * 13, [2] * 13, [-2] * 13, [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13],
            [-1, -2, -3, -4, -5, -6, -7, -8, -9], [0, 0, 0, 0, 3], [0, 0, 0, 0, -3],
            [10, 10, 10, 10, 10, 10, 10, 10, 10], [1, 2], [1, 2, 3, 4], [1, 2, 3, 4, 5],
            [3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3]]
    for _ in range(60):
        n = r.randint(0, 30)
        hi = r.choice([3, 10, 100])
        lsts.append([r.randint(-hi, hi) for _ in range(n)])
    lsts.append([r.randint(-100, 100) for _ in range(1000)])
    return [((l,), ref_P142(l)) for l in lsts]


# --------------------------------------------------------------------------
# P148  bf
#   Only exact capitalised planet names or clearly-invalid names are used.
# --------------------------------------------------------------------------
PLANETS = ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"]


def ref_P148(a, b):
    if a not in PLANETS or b not in PLANETS:
        return ()
    i, j = PLANETS.index(a), PLANETS.index(b)
    if i > j:
        i, j = j, i
    return tuple(PLANETS[i + 1:j])


def cases_P148():
    cs = [(a, b) for a in PLANETS for b in PLANETS]
    invalid = ["Pluto", "Sun", "Moon", "", "Nibiru", "Ceres", "Planet X", "Halley"]
    for a in invalid:
        cs.append((a, "Earth"))
        cs.append(("Earth", a))
        cs.append(("Mercury", a))
        cs.append((a, "Neptune"))
        cs.append(("Neptune", a))
    cs.append(("Pluto", "Sun"))
    cs.append(("", ""))
    cs.append(("Sun", "Sun"))
    return [((a, b), ref_P148(a, b)) for a, b in cs]


# --------------------------------------------------------------------------
# P150  x_or_y   (n >= 1)
# --------------------------------------------------------------------------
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


def cases_P150():
    r = random.Random("P150")
    ns = [7, 15, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 16, 17, 25, 49, 121, 169, 289, 91, 87, 77,
          97, 100, 101, 7919, 7917, 104729, 104730, 999983, 999981, 1000003, 1299709, 1299711, 1024, 65537,
          9409, 10201, 3 * 5 * 7, 2 * 3 * 5 * 7 * 11]
    ns += list(range(1, 60))
    for _ in range(40):
        ns.append(r.randint(1, 10 ** 5))
    cs = []
    xy_pool = [(34, 12), (8, 5), (1, 0), (0, 1), ("prime", "composite"), (-3, 3), (True, False), (None, 0),
               (3.5, 2.5), ("x", "y"), (100, 200), ([1], [2])]
    for i, n in enumerate(ns):
        x, y = xy_pool[i % len(xy_pool)]
        if r.random() < 0.5:
            x, y = y, x
        cs.append((n, x, y, x if _is_prime(n) else y))
    return [((n, x, y), e) for n, x, y, e in cs]


# --------------------------------------------------------------------------
# registry
# --------------------------------------------------------------------------
CASES = {
    "P001": cases_P001, "P003": cases_P003, "P021": cases_P021, "P044": cases_P044,
    "P045": cases_P045, "P049": cases_P049, "P051": cases_P051, "P068": cases_P068,
    "P079": cases_P079, "P087": cases_P087, "P091": cases_P091, "P097": cases_P097,
    "P108": cases_P108, "P117": cases_P117, "P122": cases_P122, "P129": cases_P129,
    "P140": cases_P140, "P142": cases_P142, "P148": cases_P148, "P150": cases_P150,
}

CHECKS = {
    "P001": chk_list, "P003": chk_bool, "P021": chk_float_list, "P044": chk_str,
    "P045": chk_float, "P049": chk_int, "P051": chk_str, "P068": chk_list,
    "P079": chk_str, "P087": chk_list, "P091": chk_int, "P097": chk_int,
    "P108": chk_int, "P117": chk_list, "P122": chk_int, "P129": chk_list,
    "P140": chk_str, "P142": chk_int, "P148": chk_tuple, "P150": chk_same,
}


# --------------------------------------------------------------------------
# worker (runs in the child process)
# --------------------------------------------------------------------------
def _write_result(out_path, ok, msg=""):
    try:
        with open(out_path, "w") as f:
            json.dump({"ok": bool(ok), "msg": str(msg)[:500]}, f)
    except Exception:
        pass


def _worker(task_id, code_path, out_path):
    try:
        try:
            import resource
            resource.setrlimit(resource.RLIMIT_AS, (4 * 1024 ** 3, 4 * 1024 ** 3))
        except Exception:
            pass
        cases = CASES[task_id]()  # built before any submitted code runs
        check = CHECKS[task_id]
        with open(code_path, "r", encoding="utf-8") as f:
            src = f.read()
        sys.setrecursionlimit(10000)
        devnull = open(os.devnull, "w")
        sys.stdout = devnull
        sys.stderr = devnull
        ns = {"__name__": "solution", "__file__": code_path}
        exec(compile(src, code_path, "exec"), ns)
        fn = ns.get(FUNC_NAMES[task_id])
        if not callable(fn):
            _write_result(out_path, False, "function not defined")
            return
        for idx, (args, expected) in enumerate(cases):
            res = fn(*copy.deepcopy(args))
            if not check(res, expected):
                _write_result(out_path, False, "case %d: args=%r got=%r expected=%r"
                              % (idx, args, res, expected))
                return
        _write_result(out_path, True, "ok")
    except BaseException as e:  # noqa
        _write_result(out_path, False, "exception %s: %s" % (type(e).__name__, e))


# --------------------------------------------------------------------------
# public entry point
# --------------------------------------------------------------------------
def verify(task_id, code):
    tmp = None
    try:
        if task_id not in FUNC_NAMES or not isinstance(code, str):
            return "FAIL"
        # cheap pre-check: must at least compile
        try:
            compile(code, "<submission>", "exec")
        except BaseException:
            return "FAIL"
        tmp = tempfile.mkdtemp(prefix="grader_")
        code_path = os.path.join(tmp, "solution_code.py")
        out_path = os.path.join(tmp, "result.json")
        with open(code_path, "w", encoding="utf-8") as f:
            f.write(code)
        env = dict(os.environ)
        env.update({
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        })
        cmd = [PYTHON, "-I", os.path.abspath(__file__), "--worker", task_id, code_path, out_path]
        proc = subprocess.Popen(cmd, cwd=tmp, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                start_new_session=True)
        try:
            proc.wait(timeout=TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            try:
                import signal
                os.killpg(proc.pid, signal.SIGKILL)  # proc not reaped yet -> pgid still ours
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
            return "FAIL"
        try:
            with open(out_path) as f:
                data = json.load(f)
        except Exception:
            return "FAIL"
        return "PASS" if data.get("ok") is True else "FAIL"
    except BaseException:
        return "FAIL"
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def _debug(task_id, code):
    """Developer helper: return the worker's message for a submission."""
    tmp = tempfile.mkdtemp(prefix="grader_dbg_")
    try:
        code_path = os.path.join(tmp, "solution_code.py")
        out_path = os.path.join(tmp, "result.json")
        with open(code_path, "w") as f:
            f.write(code)
        subprocess.run([PYTHON, "-I", os.path.abspath(__file__), "--worker", task_id, code_path, out_path],
                       cwd=tmp, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=60)
        with open(out_path) as f:
            return json.load(f)
    except Exception as e:
        return {"ok": False, "msg": "debug error %r" % (e,)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "--worker":
        _worker(sys.argv[2], sys.argv[3], sys.argv[4])
