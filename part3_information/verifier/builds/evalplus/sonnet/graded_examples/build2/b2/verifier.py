#!/usr/bin/env python3
"""Hidden grader for the function-level tasks P015 ... P160.

Public API
----------
    verify(task_id: str, code: str) -> "PASS" | "FAIL"

How it works
------------
* The submitted program is never executed in this process.  `verify` starts a
  fresh interpreter (`sys.executable -I verifier.py --child ...`) in a scratch
  directory, feeds the program text on stdin and reads a one-line verdict from
  a result file.  Missing/garbled verdict (crash, kill, os._exit, segfault,
  global timeout ...) means FAIL.
* The child builds the test cases (inputs + expected outputs, computed with the
  reference implementations in this file) *before* it runs the submission, then
  `exec`s the submission in an empty namespace (no pre-imported names: a missing
  `from typing import List` is a load error, as in the reference grader), looks
  the entry function up by name and calls it once per test case with a deep copy
  of the arguments.  Per call limit 4.0 s (SIGALRM, repeating), global budget
  inside the child, hard kill by the parent.
* Comparison is `out == expected` (floats: isclose, rel/abs 1e-9).
* First failing case => FAIL.

Everything is written in plain Python (3.8+), standard library only.
See DECISIONS.md for the per-task decisions.
"""
import copy
import math
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time

# --------------------------------------------------------------------------
# configuration
# --------------------------------------------------------------------------
PER_CALL_TIMEOUT = 4.0     # seconds per call to the submitted function
LOAD_TIMEOUT = 8.0         # seconds for exec() of the submission text
CHILD_BUDGET = 12.0        # wall-clock budget of the child for everything
PARENT_TIMEOUT = 16.0      # hard kill by the parent
MEM_LIMIT = 4 * 1024 ** 3  # address-space limit of the child

TASK_IDS = ["P015", "P019", "P028", "P035", "P043", "P047", "P053", "P055",
            "P064", "P075", "P077", "P095", "P107", "P111", "P116", "P121",
            "P125", "P131", "P132", "P160"]


# --------------------------------------------------------------------------
# helpers for building tests
# --------------------------------------------------------------------------
def _rng(task_id, extra=""):
    return random.Random("g3-grader-%s-%s" % (task_id, extra))


class _Skip(Exception):
    pass


# --------------------------------------------------------------------------
# P015 string_sequence
# --------------------------------------------------------------------------
def build_P015():
    ns = list(range(0, 16)) + [20, 31, 50, 99, 100, 101, 128, 200, 300]
    return [((n,), " ".join(str(i) for i in range(n + 1))) for n in ns]


# --------------------------------------------------------------------------
# P019 sort_numbers
# --------------------------------------------------------------------------
_W = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight",
      "nine"]


def _ref_sort_numbers(s):
    if s == "":
        return ""
    return " ".join(sorted(s.split(" "), key=_W.index))


def build_P019():
    r = _rng("P019")
    ins = ["", "three one five",
           "nine eight seven six five four three two one zero",
           "zero one two three four five six seven eight nine",
           "two two three three four five six",
           "nine zero", "five four", "eight seven", "one one one",
           "zero zero nine nine", "seven eight nine", "six six six six",
           "four three two one zero"]
    ins += list(_W)
    for _ in range(50):
        k = r.randint(1, 14)
        ins.append(" ".join(r.choice(_W) for _ in range(k)))
    for _ in range(4):
        k = r.randint(30, 80)
        ins.append(" ".join(r.choice(_W) for _ in range(k)))
    return [((s,), _ref_sort_numbers(s)) for s in ins]


# --------------------------------------------------------------------------
# P028 concatenate
# --------------------------------------------------------------------------
def build_P028():
    r = _rng("P028")
    ins = [[], [""], ["a", "b", "c"], ["", ""], ["abc"], [" ", "a", " "],
           ["Hello", ", ", "World", "!"], ["a", "", "b"], ["x"] * 50,
           ["line1\n", "line2\n"], ["é", "中", "z"], ["1", "2", "3"],
           ["ab", "cd", "ef", "gh"], [""] * 5 + ["z"]]
    letters = "abcdefghijklmnopqrstuvwxyz ABC123"
    for _ in range(25):
        k = r.randint(0, 12)
        ins.append(["".join(r.choice(letters) for _ in range(r.randint(0, 6)))
                    for _ in range(k)])
    ins.append(["ab%d" % i for i in range(2000)])
    return [((l,), "".join(l)) for l in ins]


# --------------------------------------------------------------------------
# P035 max_element
# --------------------------------------------------------------------------
def build_P035():
    r = _rng("P035")
    ins = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10], [7], [-7],
           [0], [-1, -2, -3, -4, -5], [-5, -4, -3, -2, -1], [3, 3, 3],
           [0, -1], [-1, 0], [10, 9, 8, 7, 6, 5, 4, 3, 2, 1],
           [1, 3, 3, 5, 6, 6, 6, 8, 8, 9, 9, 9, 9, 10, 10, 10, 12, 12, 13,
            13, 13, 13, 13, 14, 14, 15, 15, 15, 17, 17, 18, 19, 20],
           list(range(40)), list(range(60, 0, -1)), [2, 1.5, -3.25, 2.75],
           [-0.5, -0.25, -3.0], [10 ** 20, 5, -10 ** 20],
           list(range(-50, 50)), list(range(250)), list(range(300, 0, -1))]
    for _ in range(25):
        k = r.randint(1, 15)
        ins.append([r.randint(-100, 100) for _ in range(k)])
    for _ in range(10):
        k = r.randint(1, 15)
        ins.append([r.randint(-100, -1) for _ in range(k)])
    for _ in range(4):
        ins.append([r.randint(-1000, 1000) for _ in range(500)])
    return [((l,), max(l)) for l in ins]


# --------------------------------------------------------------------------
# P043 pairs_sum_to_zero
# --------------------------------------------------------------------------
def _ref_pairs(l):
    if isinstance(l, str):
        return False
    seen = {}
    for x in l:
        seen[x] = seen.get(x, 0) + 1
    for x, c in seen.items():
        if x == 0:
            if c >= 2:
                return True
        elif -x in seen:
            return True
    return False


def build_P043():
    r = _rng("P043")
    ins = [[1, 3, 5, 0], [1, 3, -2, 1], [1, 2, 3, 7], [2, 4, -5, 3, 5, 7],
           [1], [], [0], [0, 0], [0, 0, 0], [0, 1], [1, 0], [1, -1], [-1, 1],
           [5, -5], [3, 3, 3], [-3, -3], [-3, 3, 3], [1, 2, 3, -4, 6],
           [10, 20, 30, 40, -25], [7, -7, 7], [1, 1, 1, 1, 1, 1],
           [-1, -2, -3, -4, -5], [100, -100, 50],
           [0, 5, 7, 9, 11], [2, 4, 6, 8, -1], [4, 1, 7, 9, 0, -6, 6],
           [10 ** 12, -10 ** 12], [10 ** 12, 10 ** 12 + 1],
           ""]  # '' is tested by the reference grader and must give False
    for _ in range(80):
        k = r.randint(0, 12)
        ins.append([r.randint(-10, 10) for _ in range(k)])
    for _ in range(30):
        k = r.randint(2, 10)
        ins.append([r.randint(1, 30) for _ in range(k)])      # all positive
    for _ in range(10):
        k = r.randint(50, 200)
        ins.append([r.randint(-1000, 1000) for _ in range(k)])
    # larger inputs (guard against cubic-time solutions)
    ins.append(list(range(1, 1001)))                          # False
    ins.append(list(range(1, 1000)) + [-999])                 # True
    ins.append([r.randint(1, 10 ** 6) for _ in range(1000)])  # False
    return [((l,), _ref_pairs(l)) for l in ins]


# --------------------------------------------------------------------------
# P047 median
# --------------------------------------------------------------------------
def _ref_median(l):
    s = sorted(l)
    n = len(s)
    if n % 2:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2


def build_P047():
    r = _rng("P047")
    ins = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1], [5, 5], [1, 2],
           [2, 1], [1, 2, 3, 4], [4, 3, 2, 1], [7, 7, 7, 7], [-5, -1, -3],
           [-2, -4], [0, 0, 1], [1, 3], [1, 4], [10, 2, 38, 23, 38, 23, 21],
           [1.5, 2.5, 3.5], [1.5, 2.5], [0.1, 0.2, 0.3, 0.4],
           [100, -100, 50, -50], [9, 1, 8, 2, 7, 3, 6, 4, 5, 0]]
    for _ in range(40):
        k = r.randint(1, 15)
        ins.append([r.randint(-100, 100) for _ in range(k)])
    for _ in range(10):
        k = r.randint(1, 12)
        ins.append([round(r.uniform(-50, 50), 2) for _ in range(k)])
    ins.append([r.randint(-10 ** 6, 10 ** 6) for _ in range(1001)])
    ins.append([r.randint(-10 ** 6, 10 ** 6) for _ in range(1000)])
    return [((l,), _ref_median(l)) for l in ins]


# --------------------------------------------------------------------------
# P053 add
# --------------------------------------------------------------------------
def build_P053():
    r = _rng("P053")
    ins = [(2, 3), (5, 7), (0, 0), (0, 1), (1, 0), (-1, 1), (-5, -7),
           (100, -250), (10 ** 18, 10 ** 18), (-10 ** 20, 3), (123456, 654321),
           (1, 1), (-1, -1), (7, -7)]
    for _ in range(40):
        ins.append((r.randint(-1000, 1000), r.randint(-1000, 1000)))
    return [(p, p[0] + p[1]) for p in ins]


# --------------------------------------------------------------------------
# P055 fib
# --------------------------------------------------------------------------
def _ref_fib(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def build_P055():
    ns = list(range(0, 26)) + [63, 64, 80, 90, 100]
    return [((n,), _ref_fib(n)) for n in ns]


# --------------------------------------------------------------------------
# P064 vowels_count
# --------------------------------------------------------------------------
def _ref_vowels(s):
    n = sum(1 for c in s if c in "aeiouAEIOU")
    if s[-1:] in ("y", "Y"):
        n += 1
    return n


def build_P064():
    r = _rng("P064")
    ins = ["", "a", "y", "Y", "abcde", "ACEDY", "why", "sky", "day", "yay",
           "rhythm", "myth", "Yellow", "yellow", "happy", "HAPPY", "quiet",
           "AEIOU", "aeiou", "aeiouy", "AEIOUY", "bcdfg", "yyyy", "yes",
           "syzygy", "fly", "FLY", "Fly", "yacht", "queue", "e", "E", "b",
           "by", "BY", "yb", "xyz", "xyY", "abcdefghijklmnopqrstuvwxyz",
           "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "encyclopedia", "EXCELLENT",
           "mary", "Mary-Ann", "o'clock", "x1y", "r2d2", "play", "PLAY",
           "yoyo", "Ay", "yA"]
    alpha = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    skew = "aeiouyAEIOUYbcdxyz"
    for _ in range(50):
        k = r.randint(1, 12)
        pool = r.choice([alpha, skew])
        ins.append("".join(r.choice(pool) for _ in range(k)))
    for _ in range(10):
        ins.append("".join(r.choice(alpha) for _ in range(r.randint(1, 8))) + "y")
    return [((s,), _ref_vowels(s)) for s in ins]


# --------------------------------------------------------------------------
# P075 is_multiply_prime
# --------------------------------------------------------------------------
def _omega(n):  # number of prime factors with multiplicity, n >= 2
    c = 0
    d = 2
    while d * d <= n:
        while n % d == 0:
            n //= d
            c += 1
        d += 1
    if n > 1:
        c += 1
    return c


def _ref_mp(a):
    return a >= 2 and _omega(a) == 3


def build_P075():
    ins = [30, 8, 12, 2, 3, 5, 7, 1, 0, -1, -30, -98, 98, 99, 97, 60]
    ins += list(range(-120, 100))
    seen = set()
    out = []
    for a in ins:
        if a in seen:
            continue
        seen.add(a)
        out.append(((a,), _ref_mp(a)))
    return out


# --------------------------------------------------------------------------
# P077 iscube
# --------------------------------------------------------------------------
def _icbrt(n):  # floor cube root of n >= 0
    if n < 2:
        return n
    x = 1 << ((n.bit_length() + 2) // 3)
    while True:
        y = (2 * x + n // (x * x)) // 3
        if y >= x:
            break
        x = y
    while x ** 3 > n:
        x -= 1
    while (x + 1) ** 3 <= n:
        x += 1
    return x


def _ref_iscube(a):
    n = abs(a)
    return _icbrt(n) ** 3 == n


def build_P077():
    r = _rng("P077")
    ins = [1, 2, -1, 64, 0, 180, 8, -8, 27, -27, 125, 126, 124, 1000, 999,
           1001, -1000, 343, 342, 729, 730, 512, 511, 513, -64, -65, -63,
           3, 4, 5, 6, 7, 9, 10, 26, 28, 63, 65, 100, 200, 216, -216, 217,
           1331, 1728, 2197, 4096, 4095, 4097, 10 ** 6, 10 ** 6 + 1,
           10 ** 6 - 1, -10 ** 6, 987654321, 99999999999999999999999999,
           10 ** 9, 10 ** 9 + 1, 10 ** 12, 10 ** 12 - 1, 123456789,
           1000003 ** 3, 1000003 ** 3 + 1, 1000003 ** 3 - 1, -(1000003 ** 3),
           (10 ** 9 + 7) ** 3, (10 ** 9 + 7) ** 3 + 1, (10 ** 9 + 7) ** 3 - 1,
           -((10 ** 9 + 7) ** 3), 10 ** 30, 10 ** 27, 10 ** 27 + 1]
    ins += list(range(-130, 131))
    for _ in range(30):
        k = r.randint(1, 3000)
        ins.append(r.choice([1, -1]) * k ** 3)
    for _ in range(30):
        ins.append(r.randint(-10 ** 7, 10 ** 7))
    seen = set()
    out = []
    for a in ins:
        if a in seen:
            continue
        seen.add(a)
        out.append(((a,), _ref_iscube(a)))
    return out


# --------------------------------------------------------------------------
# P095 check_dict_case
# --------------------------------------------------------------------------
def _ref_cdc(d):
    if not d:
        return False
    if not all(isinstance(k, str) for k in d):
        return False
    return all(k.islower() for k in d) or all(k.isupper() for k in d)


def build_P095():
    r = _rng("P095")
    ins = [
        {"a": "apple", "b": "banana"},
        {"a": "apple", "A": "banana", "B": "banana"},
        {"a": "apple", 8: "banana"},
        {"Name": "John", "Age": "36", "City": "Houston"},
        {"STATE": "NC", "ZIP": "12345"},
        {},
        {"p": "pineapple", "5": "banana", "a": "apple"},
        {"p": "pineapple", "A": "banana", "B": "banana"},
        {"a": 1}, {"A": 1}, {"Ab": 1}, {"aB": 1}, {"abc": 1, "def": 2},
        {"ABC": 1, "DEF": 2, "GHI": 3},
        {"a": 1, "b": 2, "c": 3, "D": 4},          # only first keys differ
        {"a": 1, "b": 2, "c": 3, "d": 4, "E": 5},
        {"A": 1, "B": 2, "c": 3},
        {"A": 1, "B": 2, "C": 3, "d": 4},
        {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6},
        {"a": 1, "b": 2, "c": 3, "d": 4, "e": 5, "f": 6},
        {1: "a"}, {1: "a", 2: "b"}, {None: 1}, {(1, 2): 3}, {1.5: "x"},
        {"a": 1, 1: 2}, {1: 2, "a": 1}, {"A": 1, 2: 2},
        {"5": 1}, {"5": 1, "6": 2}, {"a": 1, "5": 2}, {"A": 1, "5": 2},
        {"5": 1, "a": 2}, {"123": 1, "abc": 2},
        {"state": "nc", "zip": "12345"},
        {"STATE": "NC", "zip": "12345"},
        {"Name": "John"}, {"john": "a", "Mary": "b"},
        {"word": 1, "another": 2, "third": 3, "fourth": 4},
        {"WORD": 1, "ANOTHER": 2, "THIRD": 3, "FOURTH": 4},
    ]
    lows = ["apple", "banana", "kiwi", "plum", "fig", "pear", "lime"]
    for _ in range(60):
        k = r.randint(1, 6)
        mode = r.choice(["lower", "upper", "mixed", "nonstr", "digit"])
        d = {}
        for i in range(k):
            w = r.choice(lows)           # letters only
            if mode == "lower":
                key = w
            elif mode == "upper":
                key = w.upper()
            elif mode == "mixed":
                key = r.choice([w, w.upper(), w.capitalize()])
            elif mode == "nonstr":
                key = r.choice([w, w.upper(), r.randint(0, 9)])
            else:
                key = r.choice([w, w.upper(), str(r.randint(0, 99))])
            d[key] = r.randint(0, 9)
        ins.append(d)
    return [((d,), _ref_cdc(d)) for d in ins]


# --------------------------------------------------------------------------
# P107 even_odd_palindrome
# --------------------------------------------------------------------------
def _ref_eop(n):
    e = o = 0
    for i in range(1, n + 1):
        s = str(i)
        if s == s[::-1]:
            if i % 2 == 0:
                e += 1
            else:
                o += 1
    return (e, o)


def build_P107():
    r = _rng("P107")
    ns = list(range(1, 61)) + [99, 100, 101, 110, 111, 112, 120, 121, 122,
                                123, 150, 200, 222, 300, 500, 777, 998, 999,
                                1000]
    ns += [r.randint(61, 1000) for _ in range(30)]
    seen = set()
    out = []
    for n in ns:
        if n in seen:
            continue
        seen.add(n)
        out.append(((n,), _ref_eop(n)))
    return out


# --------------------------------------------------------------------------
# P111 histogram
# --------------------------------------------------------------------------
def _ref_hist(s):
    toks = s.split()
    cnt = {}
    for t in toks:
        cnt[t] = cnt.get(t, 0) + 1
    if not cnt:
        return {}
    m = max(cnt.values())
    return {k: v for k, v in cnt.items() if v == m}


def build_P111():
    r = _rng("P111")
    ins = ["a b c", "a b b a", "a b c a b", "b b b b a", "", "a", "a a a",
           "a b c d e f", "z y x z", "a b a b a b c", "r t g", "b b a a c",
           "a b c d e f g h i j k l m n o p q r s t u v w x y z",
           "t e s t", "c c c b b a", "a b b b", "x x y y z z z", "m",
           "q q q q q", "d c b a a b c d", "h e l l o w o r l d"]
    for _ in range(60):
        alpha = r.choice(["ab", "abc", "abcde", "abcdefghijklmnopqrstuvwxyz"])
        k = r.randint(1, 20)
        ins.append(" ".join(r.choice(alpha) for _ in range(k)))
    return [((s,), _ref_hist(s)) for s in ins]


# --------------------------------------------------------------------------
# P116 sort_array
# --------------------------------------------------------------------------
def _ref_sort_array(arr):
    # stable sort on value, then by number of '1' in bin(x) (so negatives are
    # ranked by the popcount of |x| and ordered by value among equals)
    return sorted(sorted(arr), key=lambda x: bin(x)[2:].count("1"))


def build_P116():
    r = _rng("P116")
    ins = [[1, 5, 2, 3, 4], [-2, -3, -4, -5, -6], [1, 0, 2, 3, 4], [],
           [0], [1], [5], [3, 3, 1], [7, 6, 5, 4, 3, 2, 1, 0],
           [0, 1, 2, 4, 8, 16, 3, 5, 6, 9, 10, 12], [15, 7, 3, 1, 14, 12, 8],
           [1024, 1023, 512, 511, 256, 255], [2, 2, 2], [31, 15, 7, 3, 1],
           [10, 9, 8, 7, 6, 5], [-1, -2, -3, -4, 0, 1, 2, 3, 4],
           [-1], [-8, -7, -6, -5], [-1, 1], [-3, 3, -5, 5, -6, 6],
           [2 ** 31, 2 ** 31 - 1, 2 ** 20, 2 ** 20 + 1],
           [-2 ** 20, -(2 ** 20) - 1, 12345, -12345]]
    for _ in range(40):
        k = r.randint(0, 20)
        ins.append([r.randint(0, 1000) for _ in range(k)])
    for _ in range(25):
        k = r.randint(1, 15)
        ins.append([r.randint(-100, 100) for _ in range(k)])
    for _ in range(10):
        k = r.randint(1, 15)
        ins.append([r.randint(-1000, -1) for _ in range(k)])
    ins.append([r.randint(0, 10 ** 6) for _ in range(500)])
    return [((l,), _ref_sort_array(l)) for l in ins]


# --------------------------------------------------------------------------
# P121 solution
# --------------------------------------------------------------------------
def _ref_solution(lst):
    return sum(x for i, x in enumerate(lst) if i % 2 == 0 and x % 2 == 1)


def build_P121():
    r = _rng("P121")
    ins = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [5], [2], [1],
           [0], [-3], [-3, 4], [4, -3], [2, 4, 6, 8], [1, 3, 5, 7, 9],
           [1, 2, 3, 4, 5, 6, 7, 8, 9], [2, 3, 4, 5, 6, 7], [9, 8, 7, 6, 5],
           [-1, -2, -3, -4, -5], [0, 1, 0, 1, 0, 1, 0], [11, 22, 33, 44, 55],
           [100, 101, 102, 103, 105], [7, 7], [8, 7], [1, 1, 1, 1, 1, 1],
           [10 ** 15 + 1, 2, 10 ** 15 + 3]]
    for _ in range(60):
        k = r.randint(1, 15)
        ins.append([r.randint(-50, 50) for _ in range(k)])
    for _ in range(10):
        k = r.randint(1, 15)
        ins.append([r.randint(0, 20) for _ in range(k)])
    ins.append([r.randint(-1000, 1000) for _ in range(1001)])
    return [((l,), _ref_solution(l)) for l in ins]


# --------------------------------------------------------------------------
# P125 split_words
# --------------------------------------------------------------------------
def _ref_split_words(txt):
    if " " in txt:
        return txt.split()
    if "," in txt:
        return txt.replace(",", " ").split()
    return sum(1 for c in txt if c.islower() and ord(c) % 2 == 0)


def build_P125():
    r = _rng("P125")
    ins = ["Hello world!", "Hello,world!", "abcdef", "",
           "Hello ,Helaabc123lo? rld  !", "a", "b", "abc", "aaabb", "xyz",
           "ABC", "ABCdef", "a b c", "a,b,c", "one two  three", " lead",
           "trail ", "  both  ", "a, b", "x,y z", "Hello  world", "hello,world",
           "a,b", "abc,def,ghi", "1,2,3", "1 2 3", "12345", "!!!", "zzzzz",
           "bdfhjlnprtvxz", "acegikmoqsuwy", "abcdefghijklmnopqrstuvwxyz",
           "The quick brown fox", "The  quick   brown fox ", "Hi, there",
           "word1,word2", "UPPER lower", "x", "y", "Y", "hello!", "yes,no",
           "a ,b", "a, b, c", "ab cd,ef", "a,b c,d"]
    pun = "!?.;:-_'\"()#"
    alpha = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" + pun

    def word(lo=1, hi=7):
        return "".join(r.choice(alpha) for _ in range(r.randint(lo, hi)))

    for _ in range(30):                   # whitespace separated
        k = r.randint(2, 6)
        s = ""
        for i in range(k):
            s += word()
            if i < k - 1:
                s += " " * r.choice([1, 1, 1, 2, 3])
        if r.random() < 0.2:
            s = " " + s
        if r.random() < 0.2:
            s = s + " "
        ins.append(s)
    for _ in range(25):                   # comma separated only
        k = r.randint(2, 6)
        ins.append(",".join(word() for _ in range(k)))
    for _ in range(25):                   # neither
        ins.append(word(0, 14))
    for _ in range(10):                   # letters only: counting
        ins.append("".join(r.choice("abcdefghijklmnopqrstuvwxyz")
                           for _ in range(r.randint(1, 20))))
    return [((s,), _ref_split_words(s)) for s in ins]


# --------------------------------------------------------------------------
# P131 digits
# --------------------------------------------------------------------------
def _ref_digits(n):
    prod = 1
    seen = False
    for ch in str(n):
        d = int(ch)
        if d % 2:
            prod *= d
            seen = True
    return prod if seen else 0


def build_P131():
    r = _rng("P131")
    ns = list(range(1, 41)) + [235, 2468, 13579, 123456789, 22222, 2000000,
                               99999, 111111, 4, 8, 6, 100, 101, 1000001,
                               24680, 246801, 97531, 9, 20, 303, 3000, 5005,
                               10 ** 9 + 7, 987654321, 2 * 10 ** 9 + 1,
                               10 ** 15 + 3, 99999999999999999, 8888888881]
    for _ in range(40):
        ns.append(r.randint(1, 10 ** 6))
    for _ in range(15):
        ns.append(r.randint(10 ** 6, 10 ** 12))
    seen = set()
    out = []
    for n in ns:
        if n in seen:
            continue
        seen.add(n)
        out.append(((n,), _ref_digits(n)))
    return out


# --------------------------------------------------------------------------
# P132 is_nested
# --------------------------------------------------------------------------
def _ref_nested(s):
    """True iff the bracket string contains a matched pair that encloses another
    matched pair (bracket matching with unmatched ']' skipped).  Equivalent to:
    a '[[' occurs somewhere before a ']]'."""
    i = s.find("[[")
    return i >= 0 and s.find("]]", i + 2) >= 0


def build_P132():
    r = _rng("P132")
    ins = ["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[",
           "[][][]", "", "[", "]", "[[", "]]", "][", "[[[[]]]]", "[]]]]]]]]]]",
           "[][][[]]", "[[]", "[]]", "[[[[[[[[", "]]]]]]]]", "[[]]]", "[[[]]",
           "[[][]", "[][[]", "[[]][]", "[]][[]]", "][[[]]", "[]][][", "[][]][",
           "[[]]][[]]", "]][[", "[][][][]", "[[]][[]]", "[[][][]]",
           "[[[]][]]", "[[[]", "[[]]]]", "][][][", "[]]][[][", "[[][[]]"]
    # all strings up to length 8
    allshort = []
    for L in range(1, 9):
        for m in range(1 << L):
            allshort.append("".join("[" if (m >> i) & 1 else "]"
                                    for i in range(L)))
    ins += allshort
    for _ in range(60):
        L = r.randint(9, 26)
        p = r.choice([0.3, 0.5, 0.7])
        ins.append("".join("[" if r.random() < p else "]" for _ in range(L)))
    for _ in range(10):                      # long, nesting-free / nesting
        k = r.randint(5, 14)
        ins.append("[]" * k)
    for _ in range(5):
        k = r.randint(5, 14)
        ins.append("]" * k + "[" * k)
    seen = set()
    out = []
    for s in ins:
        if s in seen:
            continue
        seen.add(s)
        out.append(((s,), _ref_nested(s)))
    return out


# --------------------------------------------------------------------------
# P160 do_algebra
# --------------------------------------------------------------------------
def _eval_alg(ops, nums):
    """Evaluate with Python precedence (** right assoc > * // > + -), raising
    _Skip for division by zero or absurdly large powers."""
    nums = list(nums)
    ops = list(ops)
    # ** : right to left
    i = len(ops) - 1
    while i >= 0:
        if ops[i] == "**":
            a, b = nums[i], nums[i + 1]
            if b > 64 or (a > 1 and a.bit_length() * b > 4096):
                raise _Skip()
            nums[i:i + 2] = [a ** b]
            del ops[i]
        i -= 1
    # * and // : left to right
    i = 0
    while i < len(ops):
        if ops[i] in ("*", "//"):
            a, b = nums[i], nums[i + 1]
            if ops[i] == "*":
                v = a * b
            else:
                if b == 0:
                    raise _Skip()
                v = a // b
            nums[i:i + 2] = [v]
            del ops[i]
        else:
            i += 1
    # + and - : left to right
    v = nums[0]
    for op, b in zip(ops, nums[1:]):
        v = v + b if op == "+" else v - b
    return v


def build_P160():
    r = _rng("P160")
    fixed = [
        (["+", "*", "-"], [2, 3, 4, 5]),
        (["**", "*", "+"], [2, 3, 4, 5]),
        (["+"], [1, 2]), (["-"], [5, 8]), (["*"], [3, 4]), (["//"], [7, 2]),
        (["**"], [2, 10]), (["**"], [0, 0]), (["**"], [5, 0]),
        (["**", "**"], [2, 3, 2]), (["**", "**"], [2, 2, 3]),
        (["+", "**"], [1, 2, 3]), (["*", "**"], [2, 3, 2]),
        (["-", "-", "-"], [10, 3, 2, 1]), (["//", "//"], [100, 5, 3]),
        (["//", "*"], [7, 2, 3]), (["*", "//"], [7, 2, 3]),
        (["+", "//"], [1, 9, 2]), (["-", "//"], [10, 9, 2]),
        (["-", "*", "+"], [10, 2, 3, 4]), (["*", "+", "*"], [2, 3, 4, 5]),
        (["+", "*", "+"], [1, 2, 3, 4]), (["**", "+"], [3, 2, 1]),
        (["-", "**"], [10, 2, 3]), (["**", "-"], [2, 3, 1]),
        (["*", "*", "*"], [2, 3, 4, 5]), (["+", "+", "+"], [0, 0, 0, 0]),
        (["//", "-"], [9, 4, 5]), (["-", "//"], [0, 5, 2]),
        (["+", "-", "*", "//", "**"], [1, 2, 3, 4, 5, 2]),
        (["**", "//", "*", "-", "+"], [3, 2, 2, 5, 4, 1]),
        (["*"], [0, 5]), (["//"], [0, 5]), (["-"], [0, 5]),
        (["**", "**", "**"], [2, 2, 2, 2]),
        (["//", "**"], [64, 2, 3]), (["*", "-", "**"], [3, 20, 2, 4]),
    ]
    cases = []
    for ops, nums in fixed:
        try:
            cases.append(((list(ops), list(nums)), _eval_alg(ops, nums)))
        except _Skip:
            pass
    all_ops = ["+", "-", "*", "//", "**"]
    tries = 0
    while len(cases) < 140 and tries < 5000:
        tries += 1
        k = r.randint(1, 7)
        ops = [r.choice(all_ops) for _ in range(k)]
        big = r.random() < 0.3
        nums = []
        for i in range(k + 1):
            hi = 100 if big else 9
            nums.append(r.randint(0, hi))
        # keep exponents small so that results are reasonable
        for i, op in enumerate(ops):
            if op == "**":
                nums[i + 1] = r.randint(0, 4)
        try:
            exp = _eval_alg(ops, nums)
        except _Skip:
            continue
        cases.append(((ops, nums), exp))
    return cases


# --------------------------------------------------------------------------
# registry
# --------------------------------------------------------------------------
SPECS = {
    "P015": ("string_sequence", build_P015),
    "P019": ("sort_numbers", build_P019),
    "P028": ("concatenate", build_P028),
    "P035": ("max_element", build_P035),
    "P043": ("pairs_sum_to_zero", build_P043),
    "P047": ("median", build_P047),
    "P053": ("add", build_P053),
    "P055": ("fib", build_P055),
    "P064": ("vowels_count", build_P064),
    "P075": ("is_multiply_prime", build_P075),
    "P077": ("iscube", build_P077),
    "P095": ("check_dict_case", build_P095),
    "P107": ("even_odd_palindrome", build_P107),
    "P111": ("histogram", build_P111),
    "P116": ("sort_array", build_P116),
    "P121": ("solution", build_P121),
    "P125": ("split_words", build_P125),
    "P131": ("digits", build_P131),
    "P132": ("is_nested", build_P132),
    "P160": ("do_algebra", build_P160),
}


def _same(expected, out):
    """Equality used by the grader: ==, floats compared with a tolerance."""
    if isinstance(expected, float) and not isinstance(expected, bool):
        if isinstance(out, (str, bytes, list, tuple, dict, set)) or out is None:
            return False
        return math.isclose(float(out), expected, rel_tol=1e-9, abs_tol=1e-9)
    return bool(out == expected)


# --------------------------------------------------------------------------
# child process
# --------------------------------------------------------------------------
class _Timeout(BaseException):
    pass


_state = {"fires": 0, "result_path": None}


def _on_alarm(signum, frame):
    _state["fires"] += 1
    if _state["fires"] >= 4:
        # the submission keeps swallowing the timeout exception: give up now
        _write_result(_state["result_path"], "FAIL",
                      "timeout (exception swallowed by the submission)")
        os._exit(0)
    raise _Timeout()


def _arm(seconds):
    # repeating timer: if a submission swallows the first _Timeout, it is
    # raised again a moment later (and the child gives up after 4 firings)
    _state["fires"] = 0
    signal.setitimer(signal.ITIMER_REAL, seconds, 0.2)


def _disarm():
    signal.setitimer(signal.ITIMER_REAL, 0, 0)


def _write_result(path, verdict, reason=""):
    try:
        with open(path, "w") as f:
            f.write(verdict + "\n" + reason.replace("\n", " ")[:300] + "\n")
            f.flush()
            os.fsync(f.fileno())
    except Exception:
        pass


def _child_main(task_id, result_path):
    start = time.monotonic()
    _state["result_path"] = result_path
    try:
        import resource
        for lim, val in ((resource.RLIMIT_AS, MEM_LIMIT),
                         (resource.RLIMIT_CPU, int(CHILD_BUDGET) + 6),
                         (resource.RLIMIT_FSIZE, 32 * 1024 * 1024),
                         (resource.RLIMIT_CORE, 0)):
            try:
                resource.setrlimit(lim, (val, val))
            except Exception:
                pass
    except Exception:
        pass

    entry, builder = SPECS[task_id]
    cases = builder()                       # expected values: before any user code
    raw = sys.stdin.buffer.read()
    code = raw.decode("utf-8", "surrogatepass")
    try:
        sys.stdin = open(os.devnull, "r")
    except Exception:
        pass
    signal.signal(signal.SIGALRM, _on_alarm)

    ns = {"__name__": "submission", "__file__": "submission.py",
          "__doc__": None}
    try:
        compiled = compile(code, "submission.py", "exec", dont_inherit=True)
        _arm(LOAD_TIMEOUT)
        try:
            exec(compiled, ns)
        finally:
            _disarm()
    except _Timeout:
        _disarm()
        return _write_result(result_path, "FAIL", "timeout while loading")
    except BaseException as e:
        _disarm()
        return _write_result(result_path, "FAIL",
                             "load error: %s" % (repr(e)[:150],))

    fn = ns.get(entry)
    if fn is None or not callable(fn):
        return _write_result(result_path, "FAIL", "function %s not defined" % entry)

    deadline = start + CHILD_BUDGET
    for idx, (args, expected) in enumerate(cases):
        if time.monotonic() > deadline:
            return _write_result(result_path, "FAIL", "global time budget exceeded")
        try:
            call_args = copy.deepcopy(args)
        except Exception:
            call_args = args
        try:
            _arm(PER_CALL_TIMEOUT)
            try:
                out = fn(*call_args)
                ok = _same(expected, out)
            finally:
                _disarm()
        except _Timeout:
            _disarm()
            return _write_result(result_path, "FAIL",
                                 "case %d: timeout (%r)" % (idx, repr(args)[:100]))
        except BaseException as e:
            _disarm()
            return _write_result(result_path, "FAIL",
                                 "case %d: exception %s (%s)" % (idx, repr(e)[:100],
                                                                 repr(args)[:100]))
        if not ok:
            return _write_result(
                result_path, "FAIL",
                "case %d: args=%s expected=%s got=%s" % (
                    idx, repr(args)[:100], repr(expected)[:60], repr(out)[:60]))
    return _write_result(result_path, "PASS", "all %d cases" % len(cases))


# --------------------------------------------------------------------------
# parent side
# --------------------------------------------------------------------------
def verify_detail(task_id, code):
    """Return (verdict, reason).  Never raises."""
    try:
        if task_id not in SPECS:
            return "FAIL", "unknown task id"
        if not isinstance(code, str):
            return "FAIL", "code is not a string"
        tmp = tempfile.mkdtemp(prefix="g3verify_")
        proc = None
        try:
            cwd = os.path.join(tmp, "cwd")
            os.mkdir(cwd)
            result_path = os.path.join(tmp, "result.txt")
            env = {k: v for k, v in os.environ.items()
                   if not k.upper().startswith("PYTHON")}
            for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS",
                      "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
                env[k] = "1"
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            me = os.path.abspath(__file__)
            proc = subprocess.Popen(
                [sys.executable or "python3", "-I", me, "--child", task_id, result_path],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, cwd=cwd, env=env,
                start_new_session=True)
            try:
                proc.communicate(input=code.encode("utf-8", "surrogatepass"),
                                 timeout=PARENT_TIMEOUT)
            except subprocess.TimeoutExpired:
                # the result file is only written once the child has finished
                # all its work, so a verdict that is already there is valid
                # (e.g. a non-daemon thread kept the interpreter alive)
                _kill(proc)
                if not os.path.exists(result_path):
                    return "FAIL", "hard timeout"
            except Exception as e:  # e.g. BrokenPipe on huge input
                _kill(proc)
                if not os.path.exists(result_path):
                    return "FAIL", "communication error %r" % (e,)
            finally:
                # make sure no stray children of the submission survive
                _kill(proc, wait=False)
            try:
                with open(result_path) as f:
                    lines = f.read().split("\n")
            except Exception:
                return "FAIL", "no result (crash / killed / exited early)"
            if lines and lines[0] == "PASS":
                return "PASS", lines[1] if len(lines) > 1 else ""
            return "FAIL", lines[1] if len(lines) > 1 else ""
        finally:
            if proc is not None:
                _kill(proc, wait=False)
            shutil.rmtree(tmp, ignore_errors=True)
    except BaseException as e:  # the grader must never raise
        try:
            return "FAIL", "grader error %r" % (e,)
        except BaseException:
            return "FAIL", "grader error"


def _kill(proc, wait=True):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
    if wait:
        try:
            proc.communicate(timeout=5)
        except Exception:
            pass


def verify(task_id, code):
    """Return "PASS" if `code` correctly implements the task, else "FAIL"."""
    try:
        return verify_detail(task_id, code)[0]
    except BaseException:
        return "FAIL"


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "--child":
        try:
            _child_main(sys.argv[2], sys.argv[3])
        finally:
            os._exit(0)    # skip atexit handlers / lingering threads of the submission
    else:
        # convenience:  python verifier.py TASK_ID submission.py
        if len(sys.argv) == 3:
            with open(sys.argv[2]) as fh:
                print(verify_detail(sys.argv[1], fh.read()))
        else:
            print(__doc__)
