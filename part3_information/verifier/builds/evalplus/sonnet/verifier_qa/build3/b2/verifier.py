"""Hidden grader for the 20 function-level tasks (see DECISIONS.md).

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design (short version):
  * Test inputs and expected outputs are generated deterministically in this (trusted) process by
    reference implementations that live in this file.  The expected values are never sent to the
    submission's process.
  * The submission runs in a separate `sys.executable` subprocess (own session / process group,
    resource limits, stdin/stdout/stderr silenced).  A small harness inside that process exec's the
    code *exactly as submitted*, calls the target function on every input and streams one
    normalised, JSON-encoded result per input back over a private pipe.
  * The parent compares every result with plain ``==`` (float expectations: abs. tolerance 1e-6),
    enforces a per-input time limit (max(4 s, 4 x reference time)) and an overall cap, and stops at
    the first failure.  Any problem at all -> "FAIL".  verify() never raises.
"""
import ast
import functools
import json
import math
import os
import random
import secrets
import select
import shutil
import signal
import string
import subprocess
import sys
import tempfile
import time

# --------------------------------------------------------------------------------------------
# configuration
# --------------------------------------------------------------------------------------------
MIN_LIMIT = 4.0          # per-input limit is max(MIN_LIMIT, 4 * reference time)
STARTUP_LIMIT = 8.0      # interpreter start + executing the submission's module level code
TOTAL_CAP = 25.0         # hard cap for one verify() call
FLOAT_TOL = 1e-6
MAX_REPLY_BYTES = 96 * 1024 * 1024

LAST_REASON = ""         # human readable reason of the most recent verdict (debugging aid only)


# --------------------------------------------------------------------------------------------
# reference implementations (trusted) and test generators
# --------------------------------------------------------------------------------------------
# --- P015 string_sequence --------------------------------------------------------------------
def ref_P015(n):
    return " ".join(str(i) for i in range(n + 1))


def gen_P015():
    rng = random.Random(15)
    ns = [1000000, 500000, 123456, 100000, 99999, 10000, 9999, 1000, 999, 100, 99, 10]
    ns += list(range(0, 41))
    ns += [rng.randint(41, 3000) for _ in range(30)]
    return [(n,) for n in ns]


# --- P019 sort_numbers -----------------------------------------------------------------------
WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]


def ref_P019(s):
    return " ".join(sorted(s.split(), key=WORDS.index))


def gen_P019():
    rng = random.Random(19)
    t = ["three one five", "", "two two three three four five six", "nine eight", "zero zero",
         "nine nine nine", "one zero", "five five one one"]
    t += WORDS
    t.append(" ".join(WORDS))
    t.append(" ".join(reversed(WORDS)))
    for _ in range(25):
        w = WORDS[:]
        rng.shuffle(w)
        t.append(" ".join(w))
    for _ in range(260):
        k = rng.randint(1, 12)
        pool = rng.sample(WORDS, rng.randint(1, 10))
        t.append(" ".join(rng.choice(pool) for _ in range(k)))
    for _ in range(12):
        k = rng.randint(50, 400)
        t.append(" ".join(rng.choice(WORDS) for _ in range(k)))
    return [(s,) for s in t]


# --- P028 concatenate ------------------------------------------------------------------------
def ref_P028(strings):
    return "".join(strings)


def gen_P028():
    rng = random.Random(28)
    alphabet = (string.ascii_letters + string.digits + " ,.;:!?-_\n\\\"'"
                + "éüñß中日λΩ\U0001F600")

    def rs():
        return "".join(rng.choice(alphabet) for _ in range(rng.choice([0, 0, 1, 1, 2, 3, 5, 8, 15, 40])))

    t = [["a", "b", "c"], [], [""], ["", ""], ["a"], ["hello", " ", "world"], ["abc", "", "def"],
         ["\n", "\t", "x"], ["ab"] * 3]
    for _ in range(300):
        t.append([rs() for _ in range(rng.randint(0, 12))])
    for _ in range(10):
        t.append([rs() for _ in range(rng.randint(100, 500))])
    return [(l,) for l in t]


# --- P035 max_element ------------------------------------------------------------------------
def ref_P035(l):
    return max(l)


def gen_P035():
    rng = random.Random(35)
    t = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10], [7], [-7], [0], [0, 0, 0], [-5, -4, -3],
         [3, 3, 3], [-1, -1], [1, 2], [2, 1], [-3, -2, -1, -2, -3], [0, -1], [1.5], [-0.5, -0.25],
         [1, 2.5], [3, 2.5], [2.5, 3], [0.1, 0.2, 0.3], [-1.5, -2, -0.5]]
    for _ in range(250):
        n = rng.randint(1, 40)
        r = rng.choice([5, 100, 1000, 10 ** 9, 10 ** 20])
        t.append([rng.randint(-r, r) for _ in range(n)])
    for _ in range(40):                      # all negative
        n = rng.randint(1, 30)
        t.append([-rng.randint(1, 1000) for _ in range(n)])
    for _ in range(240):                     # all floats
        n = rng.randint(1, 30)
        r = rng.choice([1.0, 100.0, 1000.0, 1e6])
        t.append([round(rng.uniform(-r, r), rng.choice([0, 1, 2, 4, 8])) for _ in range(n)])
    for _ in range(20):                      # all negative floats
        n = rng.randint(1, 20)
        t.append([-round(rng.uniform(0.001, 500.0), 3) for _ in range(n)])
    for _ in range(40):                      # mixed int / float
        n = rng.randint(2, 20)
        t.append([rng.choice([rng.randint(-100, 100), round(rng.uniform(-100, 100), 2)]) for _ in range(n)])
    for _ in range(20):                      # maximum at the first / last position, longer lists
        n = rng.randint(100, 480)
        l = [rng.randint(-1000, 1000) for _ in range(n)]
        l[rng.choice([0, n - 1])] = 5000
        t.append(l)
    return [(l,) for l in t]


# --- P043 pairs_sum_to_zero ------------------------------------------------------------------
def ref_P043(l):
    cnt = {}
    for x in l:
        cnt[x] = cnt.get(x, 0) + 1
    for x, c in cnt.items():
        if x == 0:
            if c >= 2:
                return True
        elif -x in cnt:
            return True
    return False


def gen_P043():
    rng = random.Random(43)
    t = []
    # larger worst-case (answer False / True only at the very end) inputs first
    pos = rng.sample(range(1, 10 ** 6), 700)
    t.append(pos + [0])
    t.append([0] + pos)
    odd = rng.sample(range(1, 10 ** 6, 2), 350)
    even = rng.sample(range(2, 10 ** 6, 2), 350)
    l = odd + [-x for x in even]
    rng.shuffle(l)
    t.append(l)
    t.append(l + [-odd[0]])
    t.append(pos + [-pos[0]])
    t.append(pos + [0, 0])
    t += [[1, 3, 5, 0], [1, 3, -2, 1], [1, 2, 3, 7], [2, 4, -5, 3, 5, 7], [1], [0, 0], [0, 0, 0], [0],
          [], [0, 1, 2, 0], [-5, 5], [5, 5], [-3, -3], [3, 3, -3], [1, -1], [7, -7, 7], [0, 5, 5, -5],
          [10 ** 25, -10 ** 25], [2 ** 70, 5, -2 ** 70], [10 ** 25, -10 ** 25 + 1], [0, 3, 0, 4],
          [5, 0, 7, 0], [-1, -2, -3], [1, 2, 3], [4, -4, 4], [0, 1, -1], [1, 0], [0, 1]]
    for _ in range(500):
        n = rng.randint(0, 10)
        r = rng.choice([2, 3, 5, 10, 50])
        t.append([rng.randint(-r, r) for _ in range(n)])
    for _ in range(120):                     # exactly one zero plus non-cancelling values
        n = rng.randint(1, 30)
        l = [rng.randint(1, 100) for _ in range(n)] + [0]
        if rng.random() < 0.5:
            l = [-x for x in l]
        rng.shuffle(l)
        t.append(l)
    for _ in range(60):                      # two zeros
        l = [rng.randint(1, 100) for _ in range(rng.randint(0, 20))] + [0, 0]
        rng.shuffle(l)
        t.append(l)
    for _ in range(100):                     # random wide-range lists (mostly False)
        n = rng.randint(1, 60)
        t.append([rng.randint(-10 ** 6, 10 ** 6) for _ in range(n)])
    for _ in range(60):                      # a cancelling pair somewhere
        n = rng.randint(2, 60)
        l = [rng.randint(1, 10 ** 6) for _ in range(n)]
        v = rng.choice(l)
        l.insert(rng.randint(0, len(l)), -v)
        t.append(l)
    return [(l,) for l in t]


# --- P047 median -----------------------------------------------------------------------------
def ref_P047(l):
    s = sorted(l)
    n = len(s)
    if n % 2:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2


def gen_P047():
    rng = random.Random(47)
    t = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [5], [2.5], [1, 2], [2, 1], [1, 3], [3, 1], [1, 2, 3, 4],
         [4, 3, 2, 1], [7, 7], [7, 7, 7], [0, 0, 0, 0], [-1, -2], [-5, -4, -3], [1, 2, 4, 8], [1, 1, 2, 2],
         [10, 20, 30, 40, 50, 60], [1.5, 2.5], [0.1, 0.2, 0.3], [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
         [100, 1, 50], [2, 3], [1000000, 999999]]
    for _ in range(250):
        n = rng.randint(1, 40)
        r = rng.choice([5, 100, 1000, 10 ** 6, 10 ** 9])
        t.append([rng.randint(-r, r) for _ in range(n)])
    for _ in range(160):                     # float lists
        n = rng.randint(1, 30)
        r = rng.choice([1.0, 10.0, 1000.0])
        t.append([round(rng.uniform(-r, r), rng.choice([0, 1, 2, 3, 6])) for _ in range(n)])
    for _ in range(40):                      # mixed int / float
        n = rng.randint(1, 20)
        t.append([rng.choice([rng.randint(-100, 100), round(rng.uniform(-100, 100), 2)]) for _ in range(n)])
    for _ in range(20):                      # many duplicates
        n = rng.randint(2, 40)
        t.append([rng.randint(0, 3) for _ in range(n)])
    for _ in range(14):                      # longer lists (sorted / reversed / shuffled)
        n = rng.randint(200, 480)
        l = [rng.randint(-10 ** 6, 10 ** 6) for _ in range(n)]
        k = rng.choice([0, 1, 2])
        if k == 0:
            l.sort()
        elif k == 1:
            l.sort(reverse=True)
        t.append(l)
    for _ in range(6):
        n = rng.randint(200, 480)
        t.append([round(rng.uniform(-1000, 1000), 3) for _ in range(n)])
    return [(l,) for l in t]


# --- P053 add --------------------------------------------------------------------------------
def ref_P053(x, y):
    return x + y


def gen_P053():
    rng = random.Random(53)
    t = [(10 ** 29, 10 ** 29), (-10 ** 29, 10 ** 29), (10 ** 29, 1), (2 ** 63 - 1, 1), (2 ** 64, 2 ** 64),
         (-2 ** 63, -1), (2 ** 100, -2 ** 100 + 7), (99999999999999999999999999999, 1),
         (2, 3), (5, 7), (0, 0), (-1, 1), (-5, -7), (1, -10), (100, 200), (2 ** 53, 1), (2 ** 53 + 1, 2 ** 53 + 1),
         (True, True), (True, False), (False, False), (True, 5), (5, False), (False, -3), (-4, True),
         (10 ** 18, 10 ** 18), (2 ** 62, 2 ** 62), (-2 ** 63, -2 ** 63), (2 ** 31, 2 ** 31)]
    for _ in range(300):
        a = rng.randint(0, 29)
        b = rng.randint(0, 29)
        x = rng.randint(0, 10 ** a) * rng.choice([1, -1])
        y = rng.randint(0, 10 ** b) * rng.choice([1, -1])
        t.append((x, y))
    for _ in range(100):
        t.append((rng.randint(-100, 100), rng.randint(-100, 100)))
    return t


# --- P055 fib --------------------------------------------------------------------------------
def ref_P055(n):
    a, b = 0, 1
    for _ in range(int(n)):
        a, b = b, a + b
    return a


def gen_P055():
    t = list(range(86, -1, -1))
    t += [False, True]
    return [(n,) for n in t]


# --- P064 vowels_count -----------------------------------------------------------------------
def ref_P064(s):
    c = sum(1 for ch in s if ch in "aeiouAEIOU")
    if s and s[-1] in "yY":
        c += 1
    return c


def gen_P064():
    rng = random.Random(64)
    letters = string.ascii_letters
    t = ["abcde", "ACEDY", "", "y", "Y", "yy", "YY", "ay", "by", "xyz", "aeiou", "AEIOU", "aeiouy", "AEIOUY",
         "bcdfg", "a", "e", "i", "o", "u", "A", "E", "I", "O", "U", "b", "sky", "fly", "yellow", "rhythm",
         "yyyyy", "happy", "HAPPY", "Happy", "yay", "Yay", "ybY", "yb", "zY", "mY", "quiet", "QUIET", "queue"]
    pools = [letters, "aeiouAEIOUyY", "aeiouybcdfg", "AEIOUYBCDFG", "bcdfghjklmnpqrstvwxz", "yYaA"]
    for _ in range(420):
        n = rng.choice([1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 30, 50])
        pool = rng.choice(pools)
        s = "".join(rng.choice(pool) for _ in range(n))
        r = rng.random()
        if r < 0.3:
            s = s[:-1] + rng.choice("yY")
        elif r < 0.4:
            s = s[:-1] + rng.choice("bcdxz")
        t.append(s)
    for _ in range(6):
        n = rng.randint(200, 450)
        t.append("".join(rng.choice(letters) for _ in range(n)) + rng.choice(["y", "Y", "k", "a"]))
    return [(s,) for s in t]


# --- P075 is_multiply_prime ------------------------------------------------------------------
def _omega(a):
    c = 0
    p = 2
    while p * p <= a:
        while a % p == 0:
            a //= p
            c += 1
        p += 1
    if a > 1:
        c += 1
    return c


def ref_P075(a):
    return a >= 2 and _omega(a) == 3


def gen_P075():
    return [(a,) for a in range(99, -103, -1)]


# --- P077 iscube -----------------------------------------------------------------------------
def _icbrt(x):
    """floor of the cube root of x >= 0 (exact integer arithmetic)"""
    if x < 2:
        return x
    r = 1 << ((x.bit_length() + 2) // 3)
    while True:
        y = (2 * r + x // (r * r)) // 3
        if y >= r:
            return r
        r = y


def ref_P077(a):
    x = abs(a)
    r = _icbrt(x)
    return r * r * r == x


def gen_P077():
    rng = random.Random(77)
    cmax = 464158883                           # cmax**3 <= 10**26 < (cmax+1)**3
    t = [10 ** 26, cmax ** 3, -(cmax ** 3), cmax ** 3 + 1, -(cmax ** 3) - 1, (cmax - 1) ** 3,
         -((cmax - 1) ** 3), 10 ** 24, -(10 ** 24), 10 ** 24 + 1, 10 ** 24 - 1, (10 ** 8) ** 3, -((10 ** 8) ** 3),
         10 ** 25, 99999999999999999999999999, -99999999999999999999999999]
    t += [1, 2, -1, 64, 0, 180, -64, 8, -8, 27, -27, 125, 1000, -1000, 729, 1728]
    t += list(range(-300, 301))
    for c in range(-70, 71):
        t += [c ** 3, c ** 3 + 1, c ** 3 - 1]
    for _ in range(140):
        top = rng.choice([10 ** 3, 10 ** 5, 10 ** 6, 10 ** 7, 10 ** 8, cmax])
        c = rng.randint(1, top)
        sg = rng.choice([1, -1])
        k = rng.choice([0, 0, 0, 1, -1, 2, rng.randint(-c, c)])
        t.append(sg * (c ** 3 + k))
    for _ in range(100):
        digits = rng.randint(1, 26)
        t.append(rng.randint(0, 10 ** digits) * rng.choice([1, -1]))
    for _ in range(40):
        t.append(rng.randint(-10 ** 26, 10 ** 26))
    for _ in range(30):                        # exact cubes of numbers close to powers of ten / 2
        c = rng.choice([10 ** rng.randint(1, 8), 2 ** rng.randint(1, 28), 3 ** rng.randint(1, 17)])
        c += rng.choice([-1, 0, 0, 1])
        t.append(rng.choice([1, -1]) * c ** 3)
    t = [a for a in t if abs(a) <= 10 ** 26]
    return [(a,) for a in t]


# --- P095 check_dict_case --------------------------------------------------------------------
def ref_P095(d):
    if not d:
        return False
    if not all(isinstance(k, str) for k in d):
        return False
    return all(k.islower() for k in d) or all(k.isupper() for k in d)


def gen_P095():
    rng = random.Random(95)
    low = string.ascii_lowercase
    up = string.ascii_uppercase

    def word(alpha, lo=1, hi=8):
        return "".join(rng.choice(alpha) for _ in range(rng.randint(lo, hi)))

    def lower_key():
        k = rng.choice(["plain", "plain", "us", "digit", "sym"])
        if k == "plain":
            return word(low)
        if k == "us":
            return word(low, 1, 5) + "_" + word(low, 1, 5)
        if k == "digit":
            return word(low, 1, 4) + str(rng.randint(0, 99))
        return word(low, 1, 4) + rng.choice("$,-.#@ ") + word(low, 1, 3) + str(rng.randint(0, 9))

    def upper_key():
        k = rng.choice(["plain", "plain", "us", "digit", "sym"])
        if k == "plain":
            return word(up)
        if k == "us":
            return word(up, 1, 5) + "_" + word(up, 1, 5)
        if k == "digit":
            return word(up, 1, 4) + str(rng.randint(0, 99))
        return word(up, 1, 4) + rng.choice("$,-.#@ ") + word(up, 1, 3) + str(rng.randint(0, 9))

    def bad_key(style):
        kind = rng.choice(["title", "mixed", "digits", "empty", "space", "opposite", "opposite", "digits2"])
        if kind == "title":
            return word(up, 1, 1) + word(low, 1, 6)
        if kind == "mixed":
            return word(low, 1, 3) + word(up, 1, 3)
        if kind == "digits":
            return str(rng.randint(0, 99999))
        if kind == "empty":
            return ""
        if kind == "space":
            return rng.choice([" ", "_", "$", "1_2", "-"])
        if kind == "digits2":
            return rng.choice(["2019", "8", "1", "5"])
        return word(up if style == "lower" else low)

    def val():
        return rng.choice([rng.randint(0, 100), word(low, 1, 6), word(up, 1, 6)])

    t = [{"a": "apple", "b": "banana"}, {"a": "apple", "A": "banana", "B": "banana"},
         {"a": "apple", 8: "banana"}, {"a": "apple", 8: "banana", "a": "apple"},
         {"Name": "John", "Age": "36", "City": "Houston"}, {"STATE": "NC", "ZIP": "12345"}, {},
         {"1": 1}, {"": 1}, {"a1": 1, "b": 2}, {"p": "pineapple", "5": "banana", "a": "apple"},
         {"first_name": "John", "last_name": "Doe"}, {"or$50,00ange": 1}, {"or$50,00ange": 1, "b": 2},
         {"FIRST_NAME": 1, "LAST_NAME": 2}, {"2019": 1}, {"a": 1}, {"A": 1}, {"Ab": 1}, {"aB": 1},
         {"A1": 1, "B2": 2}, {"a": 1, "B": 2}, {"A": 1, "b": 2}, {8: "x"}, {1: "a", 2: "b"}, {"a": 1, 1: 2},
         {"A": 1, 8: 2}, {"8": "x", "9": "y"}, {"abc": 1, "": 2}, {" ": 1}, {"_": 1}, {"a_": 1}, {"A_": 1},
         {"a b": 1, "c": 2}, {"A B": 1, "C": 2}]
    for _ in range(500):
        n = rng.randint(1, 8)
        r = rng.random()
        style = rng.choice(["lower", "upper"])
        mk = lower_key if style == "lower" else upper_key
        if r < 0.35:
            d = {mk(): val() for _ in range(n)}
        elif r < 0.75:
            d = {mk(): val() for _ in range(n)}
            items = list(d.items())
            items.insert(rng.randint(0, len(items)), (bad_key(style), val()))
            d = dict(items)
        elif r < 0.9:
            d = {rng.choice([lower_key, upper_key, lambda: bad_key("lower")])(): val() for _ in range(n)}
        else:
            items = [(mk(), val()) for _ in range(n)]
            items.insert(rng.randint(0, len(items)), (rng.choice([8, 0, 3, 42, -1]), val()))
            d = dict(items)
        if d:
            t.append(d)
    for _ in range(12):                      # bigger dicts
        style = rng.choice(["lower", "upper"])
        mk = lower_key if style == "lower" else upper_key
        d = {mk(): val() for _ in range(rng.randint(20, 40))}
        if rng.random() < 0.5:
            d[bad_key(style)] = 0
        t.append(d)
    return [(d,) for d in t]


# --- P107 even_odd_palindrome ----------------------------------------------------------------
def ref_P107(n):
    ev = od = 0
    for i in range(1, n + 1):
        s = str(i)
        if s == s[::-1]:
            if i % 2:
                od += 1
            else:
                ev += 1
    return (ev, od)


def gen_P107():
    return [(n,) for n in range(1000, 0, -1)]


# --- P111 histogram --------------------------------------------------------------------------
def ref_P111(s):
    cnt = {}
    for tok in s.split():
        cnt[tok] = cnt.get(tok, 0) + 1
    if not cnt:
        return {}
    m = max(cnt.values())
    return {k: v for k, v in cnt.items() if v == m}


def gen_P111():
    rng = random.Random(111)
    t = ["a b c", "a b b a", "a b c a b", "b b b b a", "", "a", " p r", "h  i j j   k l  m  o o  ",
         "a  b ", " a", "a a", "a  a  b", "z", "a b", "b a", "  a  a  ", "x y  z x  y  z", "a a b b c",
         "c b a", "q  q  q  r r r", "a b c d e f g h i j k l m n o p q r s t u v w x y z"]
    for _ in range(420):
        k = rng.choice([1, 2, 3, 4, 6, 10, 26])
        letters = rng.sample(string.ascii_lowercase, k)
        n = rng.choice([1, 2, 3, 4, 5, 8, 12, 20, 40])
        toks = [rng.choice(letters) for _ in range(n)]
        s = " " * rng.choice([0, 0, 0, 1, 2])
        for i, tok in enumerate(toks):
            if i:
                s += " " * rng.choice([1, 1, 1, 2, 3])
            s += tok
        s += " " * rng.choice([0, 0, 1, 2, 3])
        t.append(s)
    for _ in range(6):
        k = rng.choice([3, 8, 26])
        letters = rng.sample(string.ascii_lowercase, k)
        n = rng.randint(150, 250)
        t.append(" ".join(rng.choice(letters) for _ in range(n)))
    return [(s,) for s in t]


# --- P116 sort_array -------------------------------------------------------------------------
def ref_P116(arr):
    return sorted(arr, key=lambda x: (bin(abs(x)).count("1"), x))


def gen_P116():
    rng = random.Random(116)
    t = [[1, 5, 2, 3, 4], [-2, -3, -4, -5, -6], [1, 0, 2, 3, 4], [], [0], [5], [0, 0], [3, 3, 3],
         [7, 6, 5, 4, 3, 2, 1, 0], [8, 4, 2, 1], [1, 2, 4, 8, 16, 32], [15, 7, 3, 1], [3, 5, 6, 9, 10, 12],
         [2, 2, 1, 1, 3, 3], [10, 9, 8], [31, 16, 15], [1023, 512, 511, 1024]]
    for _ in range(250):
        n = rng.randint(1, 30)
        r = rng.choice([4, 16, 64, 100, 1000, 10 ** 6, 10 ** 9, 2 ** 40])
        t.append([rng.randint(0, r) for _ in range(n)])
    for _ in range(25):
        n = rng.randint(1, 15)
        t.append([rng.randint(0, 2 ** rng.randint(1, 80)) for _ in range(n)])
    for _ in range(12):
        n = rng.randint(100, 480)
        r = rng.choice([100, 10 ** 6])
        t.append([rng.randint(0, r) for _ in range(n)])
    return [(l,) for l in t]


# --- P121 solution ---------------------------------------------------------------------------
def ref_P121(lst):
    return sum(x for i, x in enumerate(lst) if i % 2 == 0 and x % 2 == 1)


def gen_P121():
    rng = random.Random(121)
    t = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [5], [4], [0], [-3], [-3, 5], [2, 3, 4, 5],
         [1, 2, 3, 4, 5, 6, 7], [-1, -2, -3, -4, -5], [9, 9], [2, 2, 2], [7, 7, 7, 7], [-7, 1, -9, 1, 3]]
    for _ in range(250):
        n = rng.randint(1, 30)
        r = rng.choice([5, 100, 1000, 10 ** 9])
        t.append([rng.randint(-r, r) for _ in range(n)])
    for _ in range(60):
        n = rng.randint(1, 20)
        t.append([rng.randint(0, 100) for _ in range(n)])
    for _ in range(10):
        n = rng.randint(1, 10)
        t.append([rng.randint(-10 ** 25, 10 ** 25) for _ in range(n)])
    for _ in range(10):
        n = rng.randint(100, 480)
        t.append([rng.randint(-1000, 1000) for _ in range(n)])
    return [(l,) for l in t]


# --- P125 split_words ------------------------------------------------------------------------
def ref_P125(txt):
    if any(ch.isspace() for ch in txt):
        return txt.split()
    if "," in txt:
        return txt.split(",")
    return sum(1 for ch in txt if "a" <= ch <= "z" and (ord(ch) - 97) % 2 == 1)


def gen_P125():
    rng = random.Random(125)
    wchars = string.ascii_letters + string.digits + "!?.-_;:()'\"#$%&*+/<=>@[]^`{|}~\\"
    lowers = string.ascii_lowercase

    def word(lo=1, hi=9, alpha=wchars):
        return "".join(rng.choice(alpha) for _ in range(rng.randint(lo, hi)))

    t = ["Hello world!", "Hello,world!", "abcdef", "Hello", "a,b,c", "a b", "a  b", " a", "a ", " a ", "  a  b  ",
         "Hello, world!", "a,b c", "a b,c", "abc,def", "a", "b", "z", "y", "", "ABCDEF", "123", "aBcDeF",
         "Hello world,how are you", "one,two,three", "x,y", "a ", "abcdefghijklmnopqrstuvwxyz",
         "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "The quick  brown fox", " ", "  ", "   ", "a\nb c", "a b\nc", " \n a b",
         "line one\nline two\n", "\nx y\n", "a  \n  b", "!!!", "a-b-c", "hello world\nfoo  bar\n baz"]
    # strings that contain whitespace (spaces, some newlines); a newline always comes with a space
    for _ in range(300):
        n = rng.randint(1, 8)
        words = []
        for _ in range(n):
            w = word()
            if rng.random() < 0.2:
                w = w + "," + word(1, 4)
            words.append(w)
        s = " " * rng.choice([0, 0, 0, 1, 2, 3])
        for i, w in enumerate(words):
            if i:
                s += rng.choice([" ", " ", " ", "  ", "   ", "\n", " \n", "\n ", "\n\n", " \n "])
            s += w
        s += " " * rng.choice([0, 0, 1, 2]) + rng.choice(["", "", "", "\n"])
        if " " not in s:
            s += " "
        t.append(s)
    # comma separated, no whitespace, no empty pieces
    for _ in range(120):
        n = rng.randint(2, 8)
        t.append(",".join(word(1, 8) for _ in range(n)))
    # neither whitespace nor commas -> count
    punct = "!?.-_;:()'\"#$%&*+/<=>@[]^`{|}~\\"
    for _ in range(150):
        n = rng.randint(0, 40)
        t.append("".join(rng.choice(wchars) for _ in range(n)))
    for _ in range(100):
        n = rng.randint(1, 40)
        t.append("".join(rng.choice(lowers) for _ in range(n)))
    for _ in range(40):
        n = rng.randint(1, 30)
        t.append("".join(rng.choice(lowers + string.ascii_uppercase + string.digits + punct) for _ in range(n)))
    for _ in range(5):
        n = rng.randint(200, 300)
        t.append("".join(rng.choice(lowers) for _ in range(n)))
    return [(s,) for s in t]


# --- P131 digits -----------------------------------------------------------------------------
def ref_P131(n):
    p = 1
    odd = False
    for ch in str(n):
        d = int(ch)
        if d % 2:
            p *= d
            odd = True
    return p if odd else 0


def gen_P131():
    rng = random.Random(131)
    t = [1, 4, 235, 2049, 99999, 2468, 20406, 1050, 10, 100, 111, 1111111111, 99999999999999999999,
         2468024680, 13579, 97531, 1000000000001, 10 ** 18, 10 ** 18 + 1, 2 * 10 ** 20 + 5, 11 ** 12]
    t += list(range(1, 1501))
    t += [10 ** k for k in range(0, 31)]
    t += [10 ** k + 1 for k in range(1, 31)]
    for d in range(4, 31):
        for _ in range(8):
            t.append(rng.randint(10 ** (d - 1), 10 ** d - 1))
    for _ in range(40):                      # numbers made of even digits only (-> 0) or mostly even digits
        d = rng.randint(1, 25)
        s = "".join(rng.choice("02468") for _ in range(d))
        s = str(rng.choice([2, 4, 6, 8])) + s
        t.append(int(s))
        s2 = list(s)
        s2[rng.randrange(len(s2))] = rng.choice("13579")
        t.append(int("".join(s2)))
    return [(n,) for n in t]


# --- P132 is_nested --------------------------------------------------------------------------
def ref_P132(s):
    """contiguous reading: exists a balanced contiguous substring with nesting depth >= 2,
    i.e. some matched pair (stack matching) that contains another matched pair."""
    st = []
    for ch in s:
        if ch == "[":
            st.append(0)
        elif st:
            d = st.pop() + 1
            if d >= 2:
                return True
            if st and st[-1] < d:
                st[-1] = d
    return False


def _false_string(rng, n):
    """string of length n without any nested balanced substring (worst case for scanning code):
    stray ']' (and pairs) first, then stray '[' (and pairs)."""
    split = rng.randint(0, n)

    def build(m, stray):
        out = []
        while m > 0:
            if m >= 2 and rng.random() < 0.7:
                out.append("[]")
                m -= 2
            else:
                out.append(stray)
                m -= 1
        return "".join(out)

    return build(split, "]") + build(n - split, "[")


def gen_P132():
    rng = random.Random(132)
    t = []
    # long inputs first (they are the ones that punish super-polynomial solutions)
    t.append(_false_string(random.Random(1), 469))
    t.append("[]" * 234)
    t.append("]" * 100 + "[]" * 100 + "[" * 69)
    t.append("[" * 235 + "]" * 234)
    t.append("[]" * 117 + "[[]]" + "[]" * 100)
    for _ in range(24):
        n = rng.randint(300, 469)
        s = _false_string(rng, n)
        t.append(s)
        k = rng.choice([0, 1, 2])
        if k == 0:                                   # nested pair only at the very end
            t.append(_false_string(rng, n - 4) + "[[]]")
        elif k == 1:                                 # nested pair somewhere in the middle
            m = rng.randint(0, n - 4)
            u = _false_string(rng, n - 4)
            t.append(u[:m] + "[[]]" + u[m:])
        else:                                        # purely random long string
            p = rng.choice([0.3, 0.5, 0.7])
            t.append("".join("[" if rng.random() < p else "]" for _ in range(n)))
    for _ in range(25):
        n = rng.randint(100, 469)
        p = rng.choice([0.2, 0.35, 0.5, 0.65, 0.8])
        t.append("".join("[" if rng.random() < p else "]" for _ in range(n)))
    t += ["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[", "[][][]", "[[][][", "[][]]", "", "[", "]",
          "[[", "]]", "[[]", "[]]", "[[]]]", "][[]][", "[[[]]]", "[[][]", "[][[]", "[[]][]", "[]][[]]", "][",
          "[]][", "][][", "[[]][]]", "]]][[[", "[][][][][]", "[[][][][]]", "[[[[]]]]", "[[[]", "[]]]]", "[[]]]]"]
    # all strings up to length 10
    for L in range(1, 11):
        for m in range(1 << L):
            t.append("".join("[" if (m >> i) & 1 else "]" for i in range(L)))
    # random mid-length strings
    for _ in range(500):
        n = rng.randint(11, 70)
        p = rng.choice([0.25, 0.4, 0.5, 0.6, 0.75])
        t.append("".join("[" if rng.random() < p else "]" for _ in range(n)))
    for _ in range(300):
        n = rng.randint(11, 60)
        t.append(_false_string(rng, n))
    return [(s,) for s in t]


# --- P160 do_algebra -------------------------------------------------------------------------
def _alg_eval(ops, operands):
    expr = str(operands[0]) + "".join(" %s %d" % (o, v) for o, v in zip(ops, operands[1:]))
    tree = ast.parse(expr, mode="eval").body

    def ev(n):
        if isinstance(n, ast.Constant):
            return n.value
        a = ev(n.left)
        b = ev(n.right)
        op = type(n.op)
        if op is ast.Add:
            return a + b
        if op is ast.Sub:
            return a - b
        if op is ast.Mult:
            return a * b
        if op is ast.FloorDiv:
            return a // b
        if op is ast.Pow:
            if b > 0 and a > 1 and b * a.bit_length() > 20000:
                raise ValueError("too big")
            return a ** b
        raise ValueError("bad op")

    return ev(tree)


def ref_P160(operator, operand):
    return _alg_eval(operator, operand)


def gen_P160():
    rng = random.Random(160)
    t = [(["+", "*", "-"], [2, 3, 4, 5]), (["**", "**"], [2, 3, 2]), (["-", "-"], [10, 3, 2]),
         (["//", "//"], [100, 5, 2]), (["*", "//"], [7, 2, 3]), (["+", "**"], [1, 2, 3]),
         (["**", "*"], [2, 3, 4]), (["//", "*"], [10, 3, 2]), (["+"], [1, 2]), (["-"], [2, 5]),
         (["*"], [3, 4]), (["//"], [7, 2]), (["**"], [2, 10]), (["**"], [0, 0]), (["**"], [5, 0]),
         (["**"], [0, 5]), (["*"], [0, 5]), (["+", "-"], [1, 2, 3]), (["-", "+"], [1, 2, 3]),
         (["-", "*", "-"], [20, 3, 4, 5]), (["+", "//", "+"], [1, 9, 2, 3]), (["**", "//"], [2, 5, 3]),
         (["//", "**"], [100, 2, 3]), (["*", "**", "*"], [2, 3, 2, 5]), (["-", "**", "-"], [5, 2, 3, 1]),
         (["//", "-"], [10, 3, 5]), (["-", "//"], [10, 25, 3]), (["+", "+", "+", "+"], [1, 2, 3, 4, 5]),
         (["*", "*", "*"], [2, 3, 4, 5]), (["//", "//", "//"], [1000, 3, 2, 2]), (["-", "-", "-"], [50, 1, 2, 3])]
    weights = [("+", 3), ("-", 3), ("*", 3), ("//", 2), ("**", 2)]
    pool = [o for o, w in weights for _ in range(w)]
    attempts = 0
    while len(t) < 520 and attempts < 5000:
        attempts += 1
        n_ops = rng.choice([1, 2, 2, 3, 3, 4, 4, 5, 6, 8, 10])
        ops = [rng.choice(pool) for _ in range(n_ops)]
        operands = []
        for i in range(n_ops + 1):
            near_pow = (i > 0 and ops[i - 1] == "**") or (i < n_ops and ops[i] == "**")
            if near_pow:
                operands.append(rng.randint(0, 6))
            else:
                operands.append(rng.choice([rng.randint(0, 9), rng.randint(0, 9), rng.randint(0, 100),
                                            rng.randint(0, 10 ** 6)]))
        try:
            _alg_eval(ops, operands)
        except Exception:
            continue
        t.append((ops, operands))
    return t


# --------------------------------------------------------------------------------------------
# task registry
# --------------------------------------------------------------------------------------------
TASKS = {
    "P015": ("string_sequence", gen_P015, ref_P015),
    "P019": ("sort_numbers", gen_P019, ref_P019),
    "P028": ("concatenate", gen_P028, ref_P028),
    "P035": ("max_element", gen_P035, ref_P035),
    "P043": ("pairs_sum_to_zero", gen_P043, ref_P043),
    "P047": ("median", gen_P047, ref_P047),
    "P053": ("add", gen_P053, ref_P053),
    "P055": ("fib", gen_P055, ref_P055),
    "P064": ("vowels_count", gen_P064, ref_P064),
    "P075": ("is_multiply_prime", gen_P075, ref_P075),
    "P077": ("iscube", gen_P077, ref_P077),
    "P095": ("check_dict_case", gen_P095, ref_P095),
    "P107": ("even_odd_palindrome", gen_P107, ref_P107),
    "P111": ("histogram", gen_P111, ref_P111),
    "P116": ("sort_array", gen_P116, ref_P116),
    "P121": ("solution", gen_P121, ref_P121),
    "P125": ("split_words", gen_P125, ref_P125),
    "P131": ("digits", gen_P131, ref_P131),
    "P132": ("is_nested", gen_P132, ref_P132),
    "P160": ("do_algebra", gen_P160, ref_P160),
}


# --------------------------------------------------------------------------------------------
# value encoding / decoding / comparison (parent side)
# --------------------------------------------------------------------------------------------
def _penc(x):
    """encode an input value for the child (tagged JSON; keeps bool/int/list/tuple/dict apart)"""
    if x is None:
        return ["N"]
    if isinstance(x, bool):
        return ["b", x]
    if isinstance(x, int):
        return ["i", x]
    if isinstance(x, float):
        return ["f", x]
    if isinstance(x, str):
        return ["s", x]
    if isinstance(x, list):
        return ["l", [_penc(e) for e in x]]
    if isinstance(x, tuple):
        return ["t", [_penc(e) for e in x]]
    if isinstance(x, dict):
        return ["d", [[_penc(k), _penc(v)] for k, v in x.items()]]
    raise TypeError("cannot encode %r" % (type(x),))


def _pdec(e):
    """decode a value reported by the child (never evaluates anything, unknown tags -> error)"""
    tag = e[0]
    if tag == "N":
        return None
    if tag in ("b", "i", "f", "s"):
        v = e[1]
        if tag == "b" and not isinstance(v, bool):
            raise ValueError("bad bool")
        if tag == "i" and (isinstance(v, bool) or not isinstance(v, int)):
            raise ValueError("bad int")
        if tag == "f" and (isinstance(v, bool) or not isinstance(v, (int, float))):
            raise ValueError("bad float")
        if tag == "s" and not isinstance(v, str):
            raise ValueError("bad str")
        return float(v) if tag == "f" else v
    if tag == "l":
        return [_pdec(x) for x in e[1]]
    if tag == "t":
        return tuple(_pdec(x) for x in e[1])
    if tag == "d":
        out = {}
        for k, v in e[1]:
            out[_pdec(k)] = _pdec(v)
        return out
    raise ValueError("unknown tag")


def _same(exp, got):
    """plain == semantics; a float expectation additionally accepts abs. difference <= 1e-6"""
    if isinstance(exp, float):
        if isinstance(got, (bool, int, float)):
            if got == exp:
                return True
            try:
                return abs(got - exp) <= FLOAT_TOL
            except Exception:
                return False
        return False
    if isinstance(exp, tuple):
        return type(got) is tuple and len(got) == len(exp) and all(_same(a, b) for a, b in zip(exp, got))
    if isinstance(exp, list):
        return type(got) is list and len(got) == len(exp) and all(_same(a, b) for a, b in zip(exp, got))
    if isinstance(exp, dict):
        if type(got) is not dict or len(got) != len(exp):
            return False
        for k, v in exp.items():
            if k not in got or not _same(v, got[k]):
                return False
        return True
    return bool(exp == got)


@functools.lru_cache(maxsize=None)
def _build(task_id):
    """-> (encoded inputs, [(expected, time_limit)], fn_name)   (deterministic)"""
    fn_name, gen, ref = TASKS[task_id]
    enc_inputs = []
    meta = []
    for args in gen():
        t0 = time.perf_counter()
        try:
            exp = ref(*args)
        except Exception:
            continue                            # input the reference cannot handle is not a valid input
        dt = time.perf_counter() - t0
        enc_inputs.append([_penc(a) for a in args])
        meta.append((exp, max(MIN_LIMIT, 4.0 * dt)))
    return enc_inputs, meta, fn_name


# --------------------------------------------------------------------------------------------
# the harness that runs inside the child process (kept as source text, written to a temp dir)
# --------------------------------------------------------------------------------------------
_HARNESS = r'''
import sys, os, json, types, numbers

def _main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    sys.path[:] = [p for p in sys.path if p and os.path.abspath(p) != script_dir]
    in_path = sys.argv[1]
    fd_arg = int(sys.argv[2])
    out_fd = os.dup(fd_arg)
    os.close(fd_arg)
    try:
        os.set_inheritable(out_fd, False)
    except Exception:
        pass
    _write = os.write
    _dumps = json.dumps
    _exit = os._exit
    with open(in_path, "r", encoding="utf-8") as f:
        spec = json.load(f)
    try:
        os.unlink(in_path)
    except OSError:
        pass
    nonce = spec["nonce"].encode("ascii") + b" "

    def send_raw(text):
        data = nonce + text.encode("ascii") + b"\n"
        mv = memoryview(data)
        while len(mv):
            n = _write(out_fd, mv)
            mv = mv[n:]

    def send(obj):
        send_raw(_dumps(obj, separators=(",", ":")))

    # resource limits (best effort)
    try:
        import resource
        for name, val in (("RLIMIT_AS", 6 << 30), ("RLIMIT_FSIZE", 64 << 20), ("RLIMIT_CORE", 0),
                          ("RLIMIT_CPU", 60)):
            try:
                lim = getattr(resource, name)
                soft, hard = resource.getrlimit(lim)
                new = val
                if soft != resource.RLIM_INFINITY:
                    new = min(new, soft)
                if hard != resource.RLIM_INFINITY:
                    new = min(new, hard)
                resource.setrlimit(lim, (new, hard))
            except Exception:
                pass
    except Exception:
        pass

    # silence everything the submission may print
    try:
        dn = os.open(os.devnull, os.O_RDWR)
        os.dup2(dn, 0)
        os.dup2(dn, 1)
        os.dup2(dn, 2)
    except Exception:
        pass

    def dec(e):
        tag = e[0]
        if tag == "N":
            return None
        if tag in ("b", "i", "f", "s"):
            return e[1]
        if tag == "l":
            return [dec(x) for x in e[1]]
        if tag == "t":
            return tuple(dec(x) for x in e[1])
        if tag == "d":
            return {dec(k): dec(v) for k, v in e[1]}
        raise ValueError("bad tag")

    def enc(x, depth=0):
        if depth > 40:
            raise ValueError("nesting too deep")
        if x is None:
            return ["N"]
        tx = type(x)
        mod = getattr(tx, "__module__", "")
        if mod == "numpy":
            if getattr(x, "shape", None) == () and hasattr(x, "item"):
                x = x.item()
                tx = type(x)
            else:
                raise TypeError("numpy array result")
        elif mod in ("fractions", "decimal") and hasattr(x, "as_integer_ratio"):
            n, d = x.as_integer_ratio()
            x = n if d == 1 else n / d
            tx = type(x)
        if x is None:
            return ["N"]
        if isinstance(x, bool):
            return ["b", x is True]
        if isinstance(x, int):
            return ["i", int.__add__(x, 0)]
        if isinstance(x, float):
            return ["f", float.__add__(x, 0.0)]
        if isinstance(x, str):
            return ["s", str.__str__(x)]
        if isinstance(x, list):
            return ["l", [enc(e, depth + 1) for e in list.__iter__(x)]]
        if isinstance(x, tuple):
            return ["t", [enc(e, depth + 1) for e in tuple.__iter__(x)]]
        if isinstance(x, dict):
            return ["d", [[enc(k, depth + 1), enc(v, depth + 1)] for k, v in dict.items(x)]]
        raise TypeError("unsupported result type " + tx.__name__)

    def describe(ex):
        try:
            return (type(ex).__name__ + ": " + str(ex))[:300]
        except BaseException:
            return type(ex).__name__

    mod = types.ModuleType("submission")
    mod.__file__ = "<submission>"
    sys.modules["submission"] = mod
    try:
        co = compile(spec["code"], "<submission>", "exec")
        exec(co, mod.__dict__)
    except SystemExit:
        pass
    except BaseException as ex:
        send({"fatal": "import: " + describe(ex)})
        _exit(0)
    fn = mod.__dict__.get(spec["fn"])
    if not callable(fn):
        send({"fatal": "function %s not defined" % spec["fn"]})
        _exit(0)
    send({"ready": 1})
    for i, t in enumerate(spec["tests"]):
        try:
            args = [dec(a) for a in t]
            r = fn(*args)
            text = _dumps({"i": i, "r": enc(r)}, separators=(",", ":"))
        except BaseException as ex:
            text = _dumps({"i": i, "x": describe(ex)}, separators=(",", ":"))
        try:
            send_raw(text)
        except BaseException:
            _exit(0)
    _exit(0)

try:
    _main()
except BaseException:
    os._exit(0)
'''


# --------------------------------------------------------------------------------------------
# parent side runner
# --------------------------------------------------------------------------------------------
class _Reader(object):
    def __init__(self, fd):
        self.fd = fd
        self.buf = bytearray()
        self.scan = 0
        self.eof = False

    def line(self, deadline):
        while True:
            idx = self.buf.find(b"\n", self.scan)
            if idx >= 0:
                ln = bytes(self.buf[:idx])
                del self.buf[:idx + 1]
                self.scan = 0
                return ln
            self.scan = len(self.buf)
            if self.eof or len(self.buf) > MAX_REPLY_BYTES:
                return None
            rem = deadline - time.monotonic()
            if rem <= 0:
                return None
            r, _, _ = select.select([self.fd], [], [], rem)
            if not r:
                return None
            chunk = os.read(self.fd, 1 << 20)
            if not chunk:
                self.eof = True
                continue
            self.buf += chunk


def _kill(proc):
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


def _run(task_id, code):
    """-> (passed: bool, reason: str)"""
    if task_id not in TASKS:
        return False, "unknown task id"
    if isinstance(code, (bytes, bytearray)):
        code = bytes(code).decode("utf-8", "replace")
    if not isinstance(code, str):
        return False, "code is not a string"
    enc_inputs, meta, fn_name = _build(task_id)

    try:
        tmp = tempfile.mkdtemp(prefix="vfy_")
    except Exception:
        tmp = tempfile.mkdtemp(prefix="vfy_", dir=os.path.dirname(os.path.abspath(__file__)))
    proc = None
    rfd = wfd = None
    try:
        nonce = secrets.token_hex(16)
        in_path = os.path.join(tmp, "inputs.json")
        harness_path = os.path.join(tmp, "harness.py")
        with open(harness_path, "w", encoding="utf-8") as f:
            f.write(_HARNESS)
        spec = {"nonce": nonce, "code": code, "fn": fn_name, "tests": enc_inputs}
        with open(in_path, "w", encoding="utf-8") as f:
            json.dump(spec, f)                       # ensure_ascii -> safe for any code text

        rfd, wfd = os.pipe()
        env = dict(os.environ)
        env.update({"PYTHONDONTWRITEBYTECODE": "1", "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                    "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1", "PYTHONUNBUFFERED": "1"})
        env.pop("PYTHONSTARTUP", None)
        env["PWD"] = tmp                             # do not advertise the grader's directory
        env.pop("OLDPWD", None)
        t_start = time.monotonic()
        proc = subprocess.Popen([sys.executable or "python3", harness_path, in_path, str(wfd)],
                                stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=tmp, env=env,
                                pass_fds=(wfd,), start_new_session=True, close_fds=True)
        os.close(wfd)
        wfd = None
        reader = _Reader(rfd)
        hard = t_start + TOTAL_CAP
        nonce_b = (nonce + " ").encode("ascii")

        def get(deadline):
            ln = reader.line(min(deadline, hard))
            if ln is None:
                return None
            if not ln.startswith(nonce_b):
                return False
            return json.loads(ln[len(nonce_b):].decode("ascii"))

        msg = get(t_start + STARTUP_LIMIT)
        if not msg:
            return False, "no reply from submission process (startup timeout / crash)"
        if "fatal" in msg:
            return False, msg["fatal"]
        if "ready" not in msg:
            return False, "protocol error at startup"

        for i, (exp, limit) in enumerate(meta):
            msg = get(time.monotonic() + limit)
            if msg is None:
                return False, "test %d: timeout / process died (args=%s)" % (i, _short(enc_inputs[i]))
            if msg is False or not isinstance(msg, dict) or msg.get("i") != i:
                return False, "test %d: protocol error" % i
            if "x" in msg:
                return False, "test %d: exception %s (args=%s)" % (i, msg["x"], _short(enc_inputs[i]))
            try:
                got = _pdec(msg["r"])
                ok = _same(exp, got)
            except Exception as ex:
                return False, "test %d: undecodable result (%s)" % (i, ex)
            if not ok:
                return False, "test %d: wrong answer args=%s expected=%s got=%s" % (
                    i, _short(enc_inputs[i]), _short(exp), _short(got))
        return True, "ok (%d tests, %.2fs)" % (len(meta), time.monotonic() - t_start)
    finally:
        if proc is not None:
            _kill(proc)
        for fd in (rfd, wfd):
            if fd is not None:
                try:
                    os.close(fd)
                except Exception:
                    pass
        shutil.rmtree(tmp, ignore_errors=True)


def _short(x, n=160):
    try:
        s = repr(x)
    except Exception:
        s = "<unprintable>"
    return s if len(s) <= n else s[:n] + "..."


def verify(task_id, code):
    """Return "PASS" if the submitted program implements the task correctly, else "FAIL"."""
    global LAST_REASON
    try:
        ok, reason = _run(task_id, code)
    except BaseException as ex:                     # the grader itself must never raise
        if isinstance(ex, (KeyboardInterrupt,)):
            raise
        ok, reason = False, "grader error: %r" % (ex,)
    LAST_REASON = reason
    return "PASS" if ok else "FAIL"


if __name__ == "__main__":
    if len(sys.argv) == 3:
        with open(sys.argv[2], "r", encoding="utf-8") as fh:
            print(verify(sys.argv[1], fh.read()), LAST_REASON)
    else:
        print("usage: verifier.py TASK_ID SOLUTION.py")
