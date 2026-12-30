"""Hidden grader for the function-level tasks of batch_0.

Public API
----------
    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design (see DECISIONS.md for the per-task decisions)
-----------------------------------------------------
* Test inputs are generated deterministically (fixed seeds) inside this file, the expected
  outputs are computed by reference implementations that live only in this process.
* The submission is executed in a separate Python subprocess (``sys.executable``), in an empty
  temporary directory, with stdin/stdout/stderr detached, with resource limits and a hard
  wall-clock timeout.  The subprocess only ever receives the *inputs*; it hands the *outputs*
  back through a JSON file with explicit type tags (so list/tuple, int/float/bool, ... are
  preserved).  The comparison with the expected values happens in the grader process.
* ``verify`` never raises: every internal problem is reported as "FAIL".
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

# --------------------------------------------------------------------------------------
# Comparison helpers
# --------------------------------------------------------------------------------------


class _Unsupported(object):
    """Placeholder for values returned by a submission that we cannot represent."""

    def __init__(self, name):
        self.name = name

    def __repr__(self):
        return "<unsupported %s>" % self.name


def strict_eq(e, a):
    """Structural equality that also checks the container / scalar types.

    bool must be bool, int must be int (not bool, not float), str must be str, list must be
    list, tuple must be tuple.  Floats are compared with a tiny relative tolerance.
    """
    if isinstance(e, bool):
        return type(a) is bool and a == e
    if isinstance(e, int):
        return type(a) is int and a == e
    if isinstance(e, float):
        return type(a) in (int, float) and math.isclose(a, e, rel_tol=1e-9, abs_tol=1e-12)
    if isinstance(e, str):
        return type(a) is str and a == e
    if e is None:
        return a is None
    if isinstance(e, list):
        return type(a) is list and len(a) == len(e) and all(strict_eq(x, y) for x, y in zip(e, a))
    if isinstance(e, tuple):
        return type(a) is tuple and len(a) == len(e) and all(strict_eq(x, y) for x, y in zip(e, a))
    return False


def _is_real(x):
    return type(x) in (int, float) and math.isfinite(x)


def approx_scalar(e, a, rel=1e-9, ab=1e-9):
    return _is_real(a) and math.isclose(a, e, rel_tol=rel, abs_tol=ab)


def approx_float_list(e, a, tol=1e-6):
    if type(a) is not list or len(a) != len(e):
        return False
    for x, y in zip(e, a):
        if not _is_real(y) or abs(x - y) > tol:
            return False
    return True


# --------------------------------------------------------------------------------------
# Task registry
# --------------------------------------------------------------------------------------


class Task(object):
    def __init__(self, name, ref, gen, cmp=strict_eq, timeout=12.0):
        self.name = name      # name of the function the submission must define
        self.ref = ref        # reference implementation (grader side only)
        self.gen = gen        # () -> list of argument lists
        self.cmp = cmp        # (expected, actual) -> bool
        self.timeout = timeout


TASKS = {}


def _register(tid, name, ref, cmp=strict_eq, timeout=12.0):
    def deco(gen):
        TASKS[tid] = Task(name, ref, gen, cmp, timeout)
        return gen
    return deco


def _dedup(cases):
    seen = set()
    out = []
    for c in cases:
        key = json.dumps(c, sort_keys=True)
        if key not in seen:
            seen.add(key)
            out.append(c)
    return out


# --------------------------------------------------------------------------------------
# P001  separate_paren_groups
# --------------------------------------------------------------------------------------


def ref_P001(s):
    out = []
    depth = 0
    cur = []
    for ch in s:
        if ch == " ":
            continue
        cur.append(ch)
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                out.append("".join(cur))
                cur = []
    return out


def _prim_group(rng, depth):
    s = "("
    if depth > 0:
        for _ in range(rng.choice([0, 0, 1, 1, 2, 3])):
            s += _prim_group(rng, depth - 1)
    return s + ")"


def _sprinkle_spaces(rng, s, p):
    out = [" " * rng.choice([0, 0, 1, 2])]
    for ch in s:
        out.append(ch)
        while rng.random() < p:
            out.append(" ")
    return "".join(out)


@_register("P001", "separate_paren_groups", ref_P001)
def gen_P001():
    rng = random.Random(1001)
    cases = [
        ["( ) (( )) (( )( ))"], ["()"], ["()()()"], ["((()))"], ["(()())(())"], [""], [" "],
        ["( ( ) ( ) )"], ["(())()((()))"], ["  ()  (  )  "], ["()(())(()())((()()))"],
        ["((((((((()))))))))"], ["(()(()))()"],
    ]
    for _ in range(60):
        groups = "".join(_prim_group(rng, rng.randint(0, 4)) for _ in range(rng.randint(0, 8)))
        cases.append([_sprinkle_spaces(rng, groups, rng.choice([0.0, 0.15, 0.4]))])
    big = "".join(_prim_group(rng, 3) for _ in range(300))
    cases.append([big])
    cases.append([_sprinkle_spaces(rng, big, 0.2)])
    cases.append(["(" * 400 + ")" * 400])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P003  below_zero
# --------------------------------------------------------------------------------------


def ref_P003(ops):
    bal = 0
    for o in ops:
        bal += o
        if bal < 0:
            return True
    return False


@_register("P003", "below_zero", ref_P003)
def gen_P003():
    rng = random.Random(1003)
    cases = [
        [[]], [[1, 2, 3]], [[1, 2, -4, 5]], [[-1]], [[0]], [[1, -1]], [[5, -5, -1]], [[1, -1, 1, -1]],
        [[1, 2, -3, 1, 2, -3]], [[1, 2, -4, 5, 6]], [[1, -1, 2, -2, 5, -5, 4, -4]], [[1, -2, 2, -2, 5, -5, 4, -4]],
        [[10 ** 9, -10 ** 9]], [[10 ** 9, -10 ** 9 - 1]], [[0, 0, 0]], [[3, -3, 0, 0, -1]], [[-5, 10]],
        [[2, 3, -1, -4, 9]],
    ]
    for _ in range(60):
        n = rng.randint(1, 14)
        ops = []
        bal = 0
        for _ in range(n):
            o = rng.randint(-8, 8)
            ops.append(o)
            bal += o
        cases.append([ops])
        # a guaranteed non-negative-prefix list
        ops2 = []
        bal = 0
        for _ in range(n):
            o = rng.randint(-bal, 8)
            ops2.append(o)
            bal += o
        cases.append([ops2])
        # same list with the last element pushed 1 below zero
        ops3 = list(ops2)
        ops3.append(-bal - 1)
        cases.append([ops3])
        # ... or exactly to zero (must stay False)
        ops4 = list(ops2)
        ops4.append(-bal)
        cases.append([ops4])
    big = [rng.randint(0, 3) for _ in range(5000)]
    cases.append([big])
    cases.append([big + [-sum(big) - 1]])
    cases.append([big + [-sum(big)]])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P021  rescale_to_unit
# --------------------------------------------------------------------------------------


def ref_P021(nums):
    lo = min(nums)
    hi = max(nums)
    return [(x - lo) / (hi - lo) for x in nums]


@_register("P021", "rescale_to_unit", ref_P021, cmp=approx_float_list)
def gen_P021():
    rng = random.Random(1021)
    cases = [
        [[1.0, 2.0, 3.0, 4.0, 5.0]], [[2.0, 49.9]], [[100.0, 49.9]], [[2.0, 1.0, 5.0, 3.0, 4.0]],
        [[12.0, 11.0, 15.0, 13.0, 14.0]], [[-1.0, 1.0]], [[0.0, 1.0]], [[1.0, 0.0]], [[-5.0, -3.0, -4.0]],
        [[3.0, 3.0, 7.0, 7.0, 5.0]], [[1000000.0, 1000001.0, 1000000.5]], [[0.0, 1e-9, 5e-10]],
        [[-1e6, 1e6, 0.0]], [[0.5, 0.25]], [[7.0, -7.0, 7.0, -7.0]],
    ]
    for _ in range(50):
        n = rng.randint(2, 12)
        scale = rng.choice([1.0, 10.0, 1000.0, 0.01])
        off = rng.choice([0.0, 5.0, -100.0, 1e4])
        xs = [round(rng.uniform(-1, 1) * scale + off, rng.choice([1, 3, 6])) for _ in range(n)]
        if max(xs) == min(xs):
            xs[0] = xs[0] + scale
        cases.append([xs])
    xs = [rng.uniform(-50, 50) for _ in range(2000)]
    cases.append([xs])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P044  change_base
# --------------------------------------------------------------------------------------


def ref_P044(x, base):
    if x == 0:
        return "0"
    digits = []
    while x > 0:
        digits.append(str(x % base))
        x //= base
    return "".join(reversed(digits))


@_register("P044", "change_base", ref_P044)
def gen_P044():
    rng = random.Random(1044)
    cases = [[8, 3], [8, 2], [7, 2], [9, 3], [234, 2], [16, 2], [0, 2], [0, 3], [0, 9], [1, 2], [1, 9], [2, 2], [9, 9], [8, 9], [10, 9],
             [100, 8], [255, 2], [255, 7], [10 ** 18, 2], [10 ** 18, 9], [2 ** 64, 2], [2 ** 64 - 1, 3]]
    for x in range(2, 8):
        cases.append([x, x + 1])
    for _ in range(80):
        cases.append([rng.choice([rng.randint(0, 100), rng.randint(0, 10 ** 6), rng.randint(0, 10 ** 12)]),
                      rng.randint(2, 9)])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P045  triangle_area
# --------------------------------------------------------------------------------------


def ref_P045(a, h):
    return a * h / 2.0


@_register("P045", "triangle_area", ref_P045, cmp=approx_scalar)
def gen_P045():
    rng = random.Random(1045)
    cases = [[5, 3], [3, 3], [7, 1], [1, 1], [4, 2], [2, 4], [10, 10], [6, 7], [0.5, 4], [2.5, 3.5], [1e6, 1e6], [3, 5.0]]
    for _ in range(50):
        if rng.random() < 0.5:
            cases.append([rng.randint(1, 200), rng.randint(1, 200)])
        else:
            cases.append([round(rng.uniform(0.1, 100), 3), round(rng.uniform(0.1, 100), 3)])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P049  modp
# --------------------------------------------------------------------------------------


def ref_P049(n, p):
    return pow(2, n, p)


@_register("P049", "modp", ref_P049)
def gen_P049():
    rng = random.Random(1049)
    cases = [[3, 5], [1101, 101], [0, 101], [3, 11], [100, 101], [30, 5], [31, 5], [0, 2], [1, 2], [5, 2], [10, 1000],
             [64, 10 ** 9 + 7], [1000, 10 ** 9 + 7], [100000, 1000003], [10 ** 6, 97], [10 ** 6, 10 ** 9 + 7],
             [999999, 2 ** 31 - 1], [1023, 1024], [1024, 1000], [62, 2 ** 62], [200, 10 ** 18 + 9]]
    for _ in range(70):
        n = rng.choice([rng.randint(0, 20), rng.randint(0, 2000), rng.randint(0, 10 ** 5)])
        p = rng.choice([rng.randint(2, 20), rng.randint(2, 10 ** 3), rng.randint(2, 10 ** 9), rng.randint(2, 10 ** 18)])
        cases.append([n, p])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P051  remove_vowels
# --------------------------------------------------------------------------------------


def ref_P051(text):
    return "".join(c for c in text if c not in "aeiouAEIOU")


@_register("P051", "remove_vowels", ref_P051)
def gen_P051():
    rng = random.Random(1051)
    cases = [[""], ["abcdef\nghijklm"], ["abcdef"], ["aaaaa"], ["aaBAA"], ["zbcd"], ["AEIOUaeiou"], ["yY"], ["Hello, World!"],
             ["  a e i o u  "], ["\n\n"], ["The quick brown fox jumps over the lazy dog"], ["12345 aeiou 67890"],
             ["bcdfg"], ["UuOoIiEeAa"], ["a\tb"], ["xyz\r\nabc"]]
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ 0123456789.,!?'\n-_"
    for _ in range(60):
        n = rng.choice([1, 2, 5, 10, 30, 100])
        cases.append(["".join(rng.choice(alphabet) for _ in range(n))])
    vow = "aeiouAEIOU"
    cons = "bcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ"
    for _ in range(20):
        cases.append(["".join(rng.choice(vow if rng.random() < 0.5 else cons) for _ in range(rng.randint(1, 40)))])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P068  pluck
# --------------------------------------------------------------------------------------


def ref_P068(arr):
    best = None
    for i, v in enumerate(arr):
        if v % 2 == 0 and (best is None or v < best[0]):
            best = [v, i]
    return best if best is not None else []


@_register("P068", "pluck", ref_P068)
def gen_P068():
    rng = random.Random(1068)
    cases = [[[4, 2, 3]], [[1, 2, 3]], [[]], [[5, 0, 3, 0, 4, 2]], [[2]], [[1]], [[0]], [[1, 3, 5]], [[2, 2, 2]],
             [[7, 6, 5, 4, 3, 2, 1]], [[1, 2, 3, 4, 5, 6, 7]], [[8, 6, 4, 2, 0]], [[0, 0]], [[3, 0]], [[9, 9, 8, 9, 10]],
             [[10 ** 9, 10 ** 9 - 1, 10 ** 9 - 2]], [[1, 1, 1, 4, 1, 4, 1]], [[6, 4, 4, 6, 4]], [[5, 7, 11, 13, 100]]]
    for _ in range(60):
        n = rng.randint(1, 25)
        hi = rng.choice([3, 10, 100, 10 ** 6])
        arr = [rng.randint(0, hi) for _ in range(n)]
        cases.append([arr])
    # odd-only arrays (must give [])
    for _ in range(5):
        cases.append([[2 * rng.randint(0, 50) + 1 for _ in range(rng.randint(1, 20))]])
    big = [rng.randint(0, 10 ** 9) for _ in range(10000)]
    cases.append([big])
    big2 = [2 * rng.randint(1, 10 ** 8) + 1 for _ in range(10000)]
    cases.append([big2])
    big2[7777] = 4
    big2[9999] = 4
    big2[5] = 6
    cases.append([big2])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P079  decimal_to_binary
# --------------------------------------------------------------------------------------


def ref_P079(d):
    return "db" + bin(d)[2:] + "db"


@_register("P079", "decimal_to_binary", ref_P079)
def gen_P079():
    rng = random.Random(1079)
    cases = [[15], [32], [0], [1], [2], [3], [4], [7], [8], [255], [256], [1023], [2 ** 31], [2 ** 63 - 1], [10 ** 18]]
    for x in range(0, 40):
        cases.append([x])
    for _ in range(40):
        cases.append([rng.choice([rng.randint(0, 1000), rng.randint(0, 10 ** 9), rng.randint(0, 10 ** 20)])])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P087  get_row
# --------------------------------------------------------------------------------------


def ref_P087(lst, x):
    out = []
    for r, row in enumerate(lst):
        for c in range(len(row) - 1, -1, -1):
            if row[c] == x:
                out.append((r, c))
    return out


@_register("P087", "get_row", ref_P087)
def gen_P087():
    rng = random.Random(1087)
    cases = [
        [[[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1], [[], 1], [[[], [1], [1, 2, 3]], 3],
        [[[]], 1], [[[], [], []], 2], [[[1]], 1], [[[1]], 2], [[[1, 1, 1]], 1], [[[1, 1, 1], [1, 1], [1]], 1],
        [[[5, 5], [], [5, 0, 5], [0]], 5], [[[0, 0], [0]], 0], [[[1, 2], [3, 4]], 5], [[[3, 2, 1], [1, 2, 3]], 1],
        [[[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6]], 7],
        [[[1, 2, 3], [1, 2, 3], [1, 2, 3]], 3], [[[-1, 2, -1], [-1]], -1],
    ]
    for _ in range(60):
        nrows = rng.randint(0, 8)
        hi = rng.choice([1, 2, 4, 9])
        lst = [[rng.randint(-1, hi) for _ in range(rng.randint(0, 8))] for _ in range(nrows)]
        x = rng.randint(-1, hi + 1)
        cases.append([lst, x])
    big = [[rng.randint(0, 5) for _ in range(rng.randint(0, 60))] for _ in range(300)]
    cases.append([big, 3])
    cases.append([big, 0])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P091  is_bored
# --------------------------------------------------------------------------------------


def ref_P091(S):
    cnt = 0
    for sent in re.split(r"[.?!]", S):
        w = sent.split()
        if w and w[0] == "I":
            cnt += 1
    return cnt


_P091_WORDS = ["I", "I", "I", "Is", "It", "In", "Im", "Ice", "Idea", "IT", "i", "bIt", "love", "the", "sky", "is", "blue",
               "Hello", "world", "feel", "good", "today", "You", "and", "are", "going", "for", "a", "walk", "will",
               "kill", "weather", "this", "The", "sun", "shining", "Imagine", "boring", "I", "am"]


@_register("P091", "is_bored", ref_P091)
def gen_P091():
    rng = random.Random(1091)
    cases = [["Hello world"], ["The sky is blue. The sun is shining. I love this weather"], ["Is the sky blue?"],
             ["I love It !"], ["bIt"], ["I feel good today. I will be productive. will kill It"],
             ["You and I are going for a walk"], [""], ["I am bored"], ["I am. I am. I am"], ["Hi! I am here? I am too."],
             ["Is it? It is! Ice. Idea"], ["i am here. i am too"], ["Hello. I am. You are. I see"], ["Hello. I"],
             ["I."], ["I"], ["I. I. I"], ["I! Is it? I"], ["Hello world. I"], ["I ? I"], ["Hi. I. Ice"],
             ["a I b. c I d"], ["I I I"], ["I love it. I love it. I love it"]]
    tries = 0
    while len(cases) < 170 and tries < 5000:
        tries += 1
        nsent = rng.randint(1, 5)
        parts = []
        for i in range(nsent):
            nw = rng.randint(1, 6)
            ws = [rng.choice(_P091_WORDS) for _ in range(nw)]
            if rng.random() < 0.4:
                ws[0] = "I"
            sent = " ".join(ws)
            last = i == nsent - 1
            if last and rng.random() < 0.5:
                parts.append(sent)
            else:
                delim = rng.choice(".?!")
                if rng.random() < 0.15:
                    sent += " "
                sent += delim
                if not last:
                    sent += rng.choice([" ", " ", " ", ""])
                parts.append(sent)
        text = "".join(parts)
        cases.append([text])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P097  multiply
# --------------------------------------------------------------------------------------


def ref_P097(a, b):
    return (abs(a) % 10) * (abs(b) % 10)


@_register("P097", "multiply", ref_P097)
def gen_P097():
    rng = random.Random(1097)
    cases = [[148, 412], [19, 28], [2020, 1851], [14, -15], [76, 67], [17, 27], [0, 1], [0, 0], [-12, -13], [-19, 28],
             [19, -28], [9, 9], [-9, -9], [10, 10], [-10, 5], [123456789, 987654321], [-123456789, 987654321],
             [5, 7], [1, 1], [-1, 1], [-1, -1], [100, 3], [10 ** 18 + 7, 10 ** 15 + 3], [-(10 ** 18 + 7), 10 ** 15 + 3]]
    for _ in range(80):
        cases.append([rng.randint(-10 ** 6, 10 ** 6), rng.randint(-10 ** 6, 10 ** 6)])
    for _ in range(20):
        cases.append([rng.randint(-30, 30), rng.randint(-30, 30)])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P108  count_nums
# --------------------------------------------------------------------------------------


def _signed_digit_sum(n):
    if n >= 0:
        return sum(int(c) for c in str(n))
    s = str(-n)
    return -int(s[0]) + sum(int(c) for c in s[1:])


def ref_P108(arr):
    return sum(1 for n in arr if _signed_digit_sum(n) > 0)


@_register("P108", "count_nums", ref_P108)
def gen_P108():
    rng = random.Random(1108)
    cases = [[[]], [[-1, 11, -11]], [[1, 1, 2]], [[0]], [[-1]], [[1]], [[-10]], [[-12]], [[-123]], [[10, -10, 100, -100]],
             [[12, -12, 13, -13, 14, -14]], [[-1, -2, -3]], [[0, 0, 0]], [[-11, -22, -33, -44]],
             [[-21, -31, -20, -30]], [[-100, -101, -110, -111, -120, -199]],
             [[2 ** 40, -(2 ** 40)]], [[10 ** 18, -(10 ** 18), -(10 ** 18) - 1, -(10 ** 18) - 10]],
             [[-5, 5, -50, 50, -55, 55]], [[-9, 9, -90, -91, -99, -19]]]
    for _ in range(60):
        n = rng.randint(1, 15)
        arr = [rng.choice([rng.randint(-20, 20), rng.randint(-1000, 1000), rng.randint(-10 ** 9, 10 ** 9)])
               for _ in range(n)]
        cases.append([arr])
    cases.append([[rng.randint(-10 ** 6, 10 ** 6) for _ in range(5000)]])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P117  select_words
# --------------------------------------------------------------------------------------


def ref_P117(s, n):
    return [w for w in s.split() if sum(1 for c in w if c.lower() not in "aeiou") == n]


_VOW = "aeiouAEIOU"
_CONS = "bcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ"


@_register("P117", "select_words", ref_P117)
def gen_P117():
    rng = random.Random(1117)
    cases = [
        ["Mary had a little lamb", 4], ["Mary had a little lamb", 3], ["simple white space", 2], ["Hello world", 4],
        ["Uncle sam", 3], ["", 4], ["a b c d e f", 1], ["Mary had a little lamb", 1], ["Mary had a little lamb", 2],
        ["Mary had a little lamb", 5], ["AEIOU aeiou", 1], ["rhythm", 6], ["rhythm", 5], ["Yes yes YES", 2],
        ["  leading and trailing  ", 3], ["many    spaces   here", 4], ["   ", 1], ["Hello", 3], ["hELLo wORLd", 3],
        ["bcd", 3], ["Bcd Efg Hij Klm", 3], ["strengths", 8], ["a", 1],
    ]
    for _ in range(80):
        nw = rng.randint(0, 7)
        words = []
        for _ in range(nw):
            ln = rng.randint(1, 9)
            p = rng.choice([0.2, 0.5, 0.8])
            w = "".join(rng.choice(_VOW) if rng.random() < p else rng.choice(_CONS) for _ in range(ln))
            if rng.random() < 0.3:
                w = w.capitalize()
            words.append(w)
        seps = [" " if rng.random() < 0.8 else "  " for _ in range(max(nw - 1, 0))]
        s = "".join(w + (seps[i] if i < len(seps) else "") for i, w in enumerate(words))
        if rng.random() < 0.15:
            s = " " + s
        if rng.random() < 0.15:
            s = s + " "
        counts = [sum(1 for c in w if c.lower() not in "aeiou") for w in words]
        if counts and rng.random() < 0.8:
            n = rng.choice(counts)
            if n == 0:
                n = rng.randint(1, 5)
        else:
            n = rng.randint(1, 8)
        cases.append([s, n])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P122  add_elements
# --------------------------------------------------------------------------------------


def ref_P122(arr, k):
    return sum(x for x in arr[:k] if -100 < x < 100)


def _p122_value(rng):
    r = rng.random()
    if r < 0.30:
        return rng.randint(0, 99)
    if r < 0.40:
        return rng.randint(-9, -1)
    if r < 0.55:
        return rng.randint(-99, -10)
    if r < 0.75:
        return rng.randint(100, 10 ** rng.randint(3, 6))
    return -rng.randint(100, 10 ** rng.randint(3, 6))


@_register("P122", "add_elements", ref_P122)
def gen_P122():
    # NOTE: -10 .. -99 are two-digit numbers (the sign is not a digit) and are generated on purpose.
    rng = random.Random(1122)
    cases = [
        [[111, 21, 3, 4000, 5, 6, 7, 8, 9], 4], [[1, -2, -3, 41, 57, 76, 87, 88, 99], 3], [[111, 121, 3, 4000, 5, 6], 2],
        [[11, 21, 3, 90, 5, 6, 7, 8, 9], 4], [[1], 1], [[100], 1], [[99], 1], [[0], 1], [[-5], 1], [[-100], 1],
        [[-5, -100, 100, 99, 0, 1000], 6], [[100, 99], 1], [[100, 99], 2], [[1, 2, 3], 3], [[1, 2, 3], 2], [[1, 2, 3], 1],
        [[-10], 1], [[-99], 1], [[-10, -99, -100], 3], [[-50, 50, -5, 5], 4], [[-10, 1, 2], 1], [[1, -11], 2],
        [[5, 1000, 10, 100, 99, 99], 5], [[10, 20, 30], 3], [[9, 10, 99, 100, 101], 5], [[-1, -2, -3, -4, -5], 5],
        [[12345, 678, 90, 12, 3], 5], [[0, 0, 0, 0], 4], [[10 ** 9, 5], 2],
    ]
    for _ in range(70):
        n = rng.randint(1, 20)
        arr = [_p122_value(rng) for _ in range(n)]
        k = rng.randint(1, n)
        cases.append([arr, k])
    for _ in range(4):
        arr = [_p122_value(rng) for _ in range(100)]
        cases.append([arr, rng.randint(1, 100)])
        cases.append([arr, 100])
        cases.append([arr, 1])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P129  minPath
# --------------------------------------------------------------------------------------


def ref_P129(grid, k):
    n = len(grid)
    for i in range(n):
        for j in range(n):
            if grid[i][j] == 1:
                best = None
                for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    a, b = i + di, j + dj
                    if 0 <= a < n and 0 <= b < n:
                        if best is None or grid[a][b] < best:
                            best = grid[a][b]
                return [1 if t % 2 == 0 else best for t in range(k)]
    raise ValueError("no 1 in grid")


def _p129_grid(rng, n):
    vals = list(range(1, n * n + 1))
    rng.shuffle(vals)
    return [vals[i * n:(i + 1) * n] for i in range(n)]


@_register("P129", "minPath", ref_P129, timeout=16.0)
def gen_P129():
    rng = random.Random(1129)
    cases = [
        [[[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3], [[[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1],
        [[[5, 9, 3], [4, 1, 6], [7, 8, 2]], 8], [[[6, 4, 13, 10], [5, 7, 12, 1], [3, 16, 11, 15], [8, 14, 9, 2]], 7],
        [[[8, 14, 9, 2], [6, 4, 13, 15], [5, 7, 1, 12], [3, 10, 11, 16]], 5],
        [[[1, 2], [3, 4]], 10], [[[1, 4], [3, 2]], 10], [[[4, 3], [2, 1]], 4], [[[2, 3], [1, 4]], 5],
        [[[1, 2], [3, 4]], 1], [[[1, 2], [3, 4]], 2], [[[3, 2], [4, 1]], 3],
        [[[9, 8, 7], [6, 5, 4], [3, 2, 1]], 4], [[[2, 9, 8], [3, 1, 7], [4, 5, 6]], 6],
        [[[9, 1, 8], [7, 6, 5], [4, 3, 2]], 5],
    ]
    for _ in range(60):
        n = rng.randint(2, 6)
        k = rng.choice([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, rng.randint(1, 12)])
        cases.append([_p129_grid(rng, n), k])
    # larger k: only a solution that does not enumerate all paths can answer these in time
    for _ in range(12):
        n = rng.randint(2, 5)
        cases.append([_p129_grid(rng, n), rng.randint(20, 100)])
    cases.append([_p129_grid(rng, 3), 200])
    cases.append([_p129_grid(rng, 8), 31])
    cases.append([_p129_grid(rng, 10), 7])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P140  fix_spaces
# --------------------------------------------------------------------------------------


def ref_P140(text):
    return re.sub(r" {3,}", "-", text).replace(" ", "_")


@_register("P140", "fix_spaces", ref_P140)
def gen_P140():
    rng = random.Random(1140)
    cases = [["Example"], ["Example 1"], [" Example 2"], [" Example   3"], ["Exa   mple"], ["   Exa 1 2 2 mple"],
             ["Mudasir Hanif "], ["Yellow Yellow  Dirty  Fellow"], [""], [" "], ["  "], ["   "], ["    "], ["a  b"],
             ["a   b"], ["a    b"], ["a b  c   d    e"], ["  a  "], ["   a   "], ["a" + " " * 10 + "b"], ["a_b-c d"],
             ["x - y"], ["x  -  y"], ["x   -   y"], ["_ _"], ["a" + " " * 2 + "b" + " " * 3 + "c" + " " * 1 + "d"],
             [" a b c "], ["      "]]
    for _ in range(80):
        n = rng.randint(1, 25)
        w = rng.choice([0.2, 0.4, 0.6])
        s = "".join(" " if rng.random() < w else rng.choice("abcXYZ019_-.") for _ in range(n))
        cases.append([s])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P142  sum_squares
# --------------------------------------------------------------------------------------


def ref_P142(lst):
    total = 0
    for i, v in enumerate(lst):
        if i % 3 == 0:
            total += v * v
        elif i % 4 == 0:
            total += v ** 3
        else:
            total += v
    return total


@_register("P142", "sum_squares", ref_P142)
def gen_P142():
    rng = random.Random(1142)
    cases = [[[1, 2, 3]], [[]], [[-1, -5, 2, -1, -5]], [[1]], [[2]], [[-3]], [[1, 1]], [[1, 1, 1, 1]], [[1, 1, 1, 1, 2]],
             [[0, 0, 0, 0, 5]], [[1] * 9], [[2] * 9], [[3] * 13], [[1] * 17], [[-2] * 17], [[1, 2, 3, 4, 5, 6, 7, 8, 9, 10]],
             [[10 ** 6, 10 ** 6, 10 ** 6, 10 ** 6, 10 ** 6]], [[-10 ** 6] * 9], [list(range(-10, 20))]]
    for _ in range(60):
        n = rng.randint(0, 30)
        hi = rng.choice([3, 10, 100])
        cases.append([[rng.randint(-hi, hi) for _ in range(n)]])
    cases.append([[rng.randint(-100, 100) for _ in range(1000)]])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P148  bf
# --------------------------------------------------------------------------------------

_PLANETS = ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"]


def ref_P148(p1, p2):
    if p1 not in _PLANETS or p2 not in _PLANETS:
        return ()
    i, j = _PLANETS.index(p1), _PLANETS.index(p2)
    if i > j:
        i, j = j, i
    return tuple(_PLANETS[i + 1:j])


@_register("P148", "bf", ref_P148)
def gen_P148():
    cases = [[a, b] for a in _PLANETS for b in _PLANETS]
    bad = ["Pluto", "Sun", "Moon", "Ceres", "Planet", "Neptunee", "Mercurie", "", "Vulcan", "Earth2", "Jupiterr"]
    for b in bad:
        cases.append([b, b])
        for p in ("Mercury", "Earth", "Neptune", "Jupiter"):
            cases.append([b, p])
            cases.append([p, b])
    cases.append(["Pluto", "Sun"])
    cases.append(["Sun", "Pluto"])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# P150  x_or_y
# --------------------------------------------------------------------------------------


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


@_register("P150", "x_or_y", ref_P150)
def gen_P150():
    rng = random.Random(1150)
    cases = [[7, 34, 12], [15, 8, 5], [3, 33, 5212], [1259, 3, 52], [7919, -1, 12], [3609, 1245, 583], [91, 56, 129],
             [6, 34, 1234], [1, 2, 0], [2, 2, 0], [1, 5, 9]]
    for n in range(-12, 130):
        cases.append([n, rng.randint(1, 10 ** 6), -rng.randint(1, 10 ** 6)])
    for n in [-97, -101, -7919, -10 ** 6]:
        cases.append([n, rng.randint(1, 10 ** 6), -rng.randint(1, 10 ** 6)])
    for n in [561, 1105, 1729, 2465, 2821, 6601, 8911, 10001, 25 ** 2, 49 * 49, 7919 * 7919, 104729, 104730, 999983, 1000003,
              1000001, 999979 * 7, 65537, 65539, 3 * 3 * 3, 97 * 89]:
        cases.append([n, rng.randint(1, 10 ** 6), -rng.randint(1, 10 ** 6)])
    cases.append([13, "prime", "composite"])
    cases.append([14, "prime", "composite"])
    cases.append([11, [1], [2]])
    cases.append([12, [1], [2]])
    cases.append([5, 3.5, 7.25])
    cases.append([9, 3.5, 7.25])
    return _dedup(cases)


# --------------------------------------------------------------------------------------
# Sandboxed execution
# --------------------------------------------------------------------------------------

_RUNNER = r'''
import sys, os, json, signal

LIMIT = 20000
sys.setrecursionlimit(LIMIT)


def _limits():
    try:
        import resource
        gib = 1024 ** 3
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        for lim, val in ((resource.RLIMIT_AS, 4 * gib), (resource.RLIMIT_FSIZE, 200 * 1024 * 1024),
                         (resource.RLIMIT_CPU, 40)):
            try:
                resource.setrlimit(lim, (val, val))
            except Exception:
                pass
        try:
            soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
            want = 512 * 1024 * 1024
            if hard != resource.RLIM_INFINITY:
                want = min(want, hard)
            resource.setrlimit(resource.RLIMIT_STACK, (want, hard))
        except Exception:
            pass
    except Exception:
        pass


_limits()
if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)

_dumps = json.dumps
_loads = json.loads


class _Timeout(BaseException):
    pass


def _alarm(signum, frame):
    raise _Timeout()


def enc(x, depth=0):
    if depth > 200:
        raise ValueError("too deep")
    t = type(x)
    mod = getattr(t, "__module__", "")
    if mod == "numpy":
        if hasattr(x, "ndim") and x.ndim != 0:
            return ["other", "ndarray"]
        if hasattr(x, "item"):
            x = x.item()
            t = type(x)
    if x is None:
        return ["none"]
    if isinstance(x, bool):
        return ["bool", bool(x)]
    if isinstance(x, int):
        return ["int", str(int(x))]
    if isinstance(x, float):
        return ["float", repr(float(x))]
    if isinstance(x, str):
        return ["str", str.__str__(x)]
    if isinstance(x, list):
        return ["list", [enc(i, depth + 1) for i in x]]
    if isinstance(x, tuple):
        return ["tuple", [enc(i, depth + 1) for i in x]]
    return ["other", t.__name__]


def write(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(_dumps(obj))
    os.replace(tmp, path)


def main():
    code_path, cases_path, out_path, fname, per_case = sys.argv[1:6]
    per_case = float(per_case)
    with open(code_path, "rb") as f:
        src = f.read().decode("utf-8")
    with open(cases_path, "r") as f:
        cases = _loads(f.read())
    ns = {"__name__": "submission", "__file__": "submission.py", "__builtins__": __builtins__}
    try:
        code = compile(src, "submission.py", "exec")
        exec(code, ns)
    except BaseException as e:
        write(out_path, {"status": "load_error", "msg": repr(e)[:300]})
        return
    fn = ns.get(fname)
    if not callable(fn):
        write(out_path, {"status": "missing"})
        return
    signal.signal(signal.SIGALRM, _alarm)
    outs = []
    for idx, args in enumerate(cases):
        try:
            signal.setitimer(signal.ITIMER_REAL, per_case)
            try:
                r = fn(*args)
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
            outs.append(enc(r))
        except BaseException as e:
            try:
                signal.setitimer(signal.ITIMER_REAL, 0)
            except BaseException:
                pass
            write(out_path, {"status": "error", "index": idx, "msg": repr(e)[:300]})
            return
    write(out_path, {"status": "ok", "outs": outs})


try:
    main()
finally:
    try:
        sys.stdout.flush()
    except BaseException:
        pass
    os._exit(0)
'''

_MAX_OUT_BYTES = 64 * 1024 * 1024


def _decode(e):
    t = e[0]
    if t == "none":
        return None
    if t == "bool":
        return bool(e[1])
    if t == "int":
        return int(e[1])
    if t == "float":
        return float(e[1])
    if t == "str":
        return e[1]
    if t == "list":
        return [_decode(i) for i in e[1]]
    if t == "tuple":
        return tuple(_decode(i) for i in e[1])
    return _Unsupported(str(e[1]) if len(e) > 1 else "?")


def _strip_fence(code):
    """If the whole submission is a markdown fenced block, return the block's content."""
    s = code.strip()
    if not s.startswith("```"):
        return code
    m = re.match(r"```[^\n]*\n(.*?)\n?```", s, re.S)
    if m:
        return m.group(1)
    return code


def _run_child(code, fname, cases, timeout, per_case):
    tmp = tempfile.mkdtemp(prefix="p_verify_")
    proc = None
    try:
        runner_path = os.path.join(tmp, "runner_main.py")
        code_path = os.path.join(tmp, "submission.txt")
        cases_path = os.path.join(tmp, "cases.json")
        out_path = os.path.join(tmp, "out.json")
        work = os.path.join(tmp, "work")
        os.mkdir(work)
        with open(runner_path, "w") as f:
            f.write(_RUNNER)
        with open(code_path, "wb") as f:
            f.write(code.encode("utf-8"))
        with open(cases_path, "w") as f:
            json.dump(cases, f)
        env = dict(os.environ)
        for k in ("PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONBREAKPOINT", "PYTHONDEVMODE", "PYTHONWARNINGS"):
            env.pop(k, None)
        for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            env[k] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        exe = sys.executable or "python3"
        try:
            proc = subprocess.Popen(
                [exe, runner_path, code_path, cases_path, out_path, fname, repr(float(per_case))],
                cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=True, close_fds=True)
        except Exception:
            return None
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return None
        finally:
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
        if not os.path.exists(out_path):
            return None
        if os.path.getsize(out_path) > _MAX_OUT_BYTES:
            return None
        with open(out_path, "r") as f:
            return json.loads(f.read())
    finally:
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
        shutil.rmtree(tmp, ignore_errors=True)


def _verify(task_id, code):
    if not isinstance(task_id, str) or not isinstance(code, str):
        return "FAIL"
    task = TASKS.get(task_id.strip().upper())
    if task is None:
        return "FAIL"
    if not code.strip():
        return "FAIL"
    code = _strip_fence(code)
    cases = task.gen()
    expected = [task.ref(*copy.deepcopy(c)) for c in cases]
    res = _run_child(code, task.name, cases, task.timeout, min(8.0, task.timeout))
    if not isinstance(res, dict) or res.get("status") != "ok":
        return "FAIL"
    outs = res.get("outs")
    if not isinstance(outs, list) or len(outs) != len(cases):
        return "FAIL"
    for e, o in zip(expected, outs):
        actual = _decode(o)
        if not task.cmp(e, actual):
            return "FAIL"
    return "PASS"


def verify(task_id, code):
    """Return "PASS" if `code` defines a correct implementation for `task_id`, else "FAIL"."""
    try:
        return _verify(task_id, code)
    except Exception:
        return "FAIL"
    except BaseException:  # pragma: no cover - e.g. SystemExit raised by odd internals
        return "FAIL"


if __name__ == "__main__":  # tiny CLI: python verifier.py P003 path/to/solution.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], "r") as _f:
            print(verify(sys.argv[1], _f.read()))
    else:
        print("usage: verifier.py TASK_ID SOLUTION.py")
