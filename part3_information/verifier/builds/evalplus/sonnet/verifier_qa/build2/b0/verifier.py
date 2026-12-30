"""Hidden grader for the function-level tasks P001 ... P150 (see DECISIONS.md).

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design in one paragraph
-----------------------
The reference implementations, the fixed test inputs and the expected outputs
live only in *this* (the grader) process.  The submission runs in a separate
worker subprocess (`sys.executable -c <worker source>`), is exec'd there as a
program (`__name__ == "__main__"`), and is then called once per test input over
a pipe.  The worker never sees an expected value: it only sends back a
type-tagged JSON rendering of what the function returned, which is rebuilt
into plain Python values here and compared with Python `==` (or with a 1e-6
absolute tolerance for P021 / P045).  Nothing coming from the worker is ever
unpickled or evaluated.

The grader never raises: every internal problem is reported as "FAIL".
Set the environment variable VERIFIER_DEBUG=1 to get the reason on stderr.
"""
import json
import os
import random
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time

__all__ = ["verify"]

# --------------------------------------------------------------------------
# Limits
# --------------------------------------------------------------------------
_TOL = 1e-6                    # abs tolerance for P021 / P045 floats
_MIN_LIMIT = 4.0               # per input: max(4 s, 4 x reference time)
_LOAD_LIMIT = 10.0             # interpreter start + running the submission's top level
_TOTAL_LIMIT = 27.0            # whole verify call (README: "at most about 30 s")
_MAX_REPLY = 4 * 1024 * 1024   # bytes of a single reply from the worker
_MEM_LIMIT = 4 * 1024 ** 3     # RLIMIT_AS of the worker (address space)
_CPU_LIMIT = 40                # RLIMIT_CPU of the worker, seconds
_FSIZE_LIMIT = 1024 * 1024     # RLIMIT_FSIZE of the worker

_SELF = os.path.abspath(__file__)

# ==========================================================================
# Reference implementations (they enforce the *literal* statement, plus the
# task owner's answers; see DECISIONS.md)
# ==========================================================================


def _ref_P001(s):
    out, cur, depth = [], [], 0
    for ch in s:
        if ch == "(":
            depth += 1
            cur.append(ch)
        elif ch == ")":
            depth -= 1
            cur.append(ch)
            if depth == 0:
                out.append("".join(cur))
                cur = []
    return out


def _ref_P003(ops):
    bal = 0
    for o in ops:
        bal += o
        if bal < 0:
            return True
    return False


def _ref_P021(nums):
    mn, mx = min(nums), max(nums)
    return [(x - mn) / (mx - mn) for x in nums]


def _ref_P044(x, base):
    if x == 0:
        return "0"
    digits = []
    while x > 0:
        digits.append(str(x % base))
        x //= base
    return "".join(reversed(digits))


def _ref_P045(a, h):
    return a * h / 2


def _ref_P049(n, p):
    return pow(2, n, p)


_VOWELS = frozenset("aeiouAEIOU")


def _ref_P051(text):
    return "".join(c for c in text if c not in _VOWELS)


def _ref_P068(arr):
    best = None
    for i, v in enumerate(arr):
        if v % 2 == 0 and (best is None or v < best[0]):
            best = [v, i]
    return best if best is not None else []


def _ref_P079(d):
    return "db" + format(d, "b") + "db"


def _ref_P087(lst, x):
    out = []
    for i, row in enumerate(lst):
        for j in range(len(row) - 1, -1, -1):
            if row[j] == x:
                out.append((i, j))
    return out


def _ref_P091(s):
    n = 0
    for sent in re.split(r"[.?!]", s):
        if sent.strip().startswith("I "):
            n += 1
    return n


def _ref_P097(a, b):
    return (abs(a) % 10) * (abs(b) % 10)


def _ref_P108(arr):
    cnt = 0
    for n in arr:
        digs = str(abs(n))
        t = sum(int(c) for c in digs)
        if n < 0:
            t -= 2 * int(digs[0])
        if t > 0:
            cnt += 1
    return cnt


def _ref_P117(s, n):
    return [w for w in s.split() if sum(1 for c in w if c not in _VOWELS) == n]


def _ref_P122(arr, k):
    return sum(v for v in arr[:k] if abs(v) < 100)


def _ref_P129(grid, k):
    # Lexicographically smallest walk: start on 1, then alternate between the
    # smallest neighbour of 1 and 1 itself (1 is adjacent to that neighbour).
    n = len(grid)
    for i in range(n):
        for j in range(n):
            if grid[i][j] == 1:
                nb = [grid[i + di][j + dj]
                      for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1))
                      if 0 <= i + di < n and 0 <= j + dj < n]
                m = min(nb)
                return [1 if t % 2 == 0 else m for t in range(k)]
    raise ValueError("no 1 in grid")


def _ref_P140(text):
    def sub(m):
        r = m.group(0)
        return "-" if len(r) > 2 else "_" * len(r)
    return re.sub(" +", sub, text)


def _ref_P142(lst):
    tot = 0
    for i, v in enumerate(lst):
        if i % 3 == 0:
            tot += v * v
        elif i % 4 == 0:
            tot += v * v * v
        else:
            tot += v
    return tot


_PLANETS = ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"]


def _ref_P148(p1, p2):
    if p1 not in _PLANETS or p2 not in _PLANETS:
        return ()
    i, j = _PLANETS.index(p1), _PLANETS.index(p2)
    if i > j:
        i, j = j, i
    return tuple(_PLANETS[i + 1:j])


def _is_prime(n):
    if n < 2:
        return False
    i = 2
    while i * i <= n:
        if n % i == 0:
            return False
        i += 1
    return True


def _ref_P150(n, x, y):
    return x if _is_prime(n) else y


# ==========================================================================
# Test input generators (deterministic: seeded random.Random per task)
# ==========================================================================

_LOWER = "abcdefghijklmnopqrstuvwxyz"
_UPPER = _LOWER.upper()


def _rand_text(rnd, alphabet, length):
    return "".join(rnd.choice(alphabet) for _ in range(length))


# ----- P001 ---------------------------------------------------------------

def _rand_balanced(rnd, target_len, max_depth, p_open):
    s, depth = [], 0
    while True:
        if depth == 0:
            if len(s) >= target_len:
                break
            s.append("(")
            depth = 1
            continue
        remaining = target_len - len(s)
        if depth >= max_depth or remaining <= depth:
            s.append(")")
            depth -= 1
        elif rnd.random() < p_open:
            s.append("(")
            depth += 1
        else:
            s.append(")")
            depth -= 1
    return "".join(s)


def _sprinkle_spaces(rnd, s, p):
    out = []
    for ch in s:
        if rnd.random() < p:
            out.append(" " * rnd.randint(1, 3))
        out.append(ch)
    if rnd.random() < p:
        out.append(" " * rnd.randint(1, 3))
    return "".join(out)


def _gen_P001(rnd):
    T = ["", "()", "( )", "() ()", "()()()", "( ) (( )) (( )( ))", "(()())(())", "((()))()",
         "   ()   ", "(())", "(()())", "()(())", "( ( ( ) ) )", "(()(()))()((()))",
         "(" * 18 + ")" * 18, "(" * 18 + ")" * 18 + "()", "()" + "(" * 18 + ")" * 18 + "()",
         " ".join(["(" * 9 + ")" * 9] * 3), "()" * 40]
    for _ in range(20):
        T.append(_sprinkle_spaces(rnd, _rand_balanced(rnd, rnd.randint(2, 40), 6, 0.55), 0.3))
    for _ in range(10):
        T.append(_sprinkle_spaces(rnd, _rand_balanced(rnd, rnd.randint(40, 200), 18, 0.7), 0.25))
    for _ in range(4):
        T.append(_sprinkle_spaces(rnd, _rand_balanced(rnd, rnd.randint(280, 380), rnd.choice([3, 18]), 0.5), 0.3))
    T.append(_sprinkle_spaces(rnd, "(" * 18 + ")" * 18, 0.6))
    return [(s,) for s in T]


# ----- P003 ---------------------------------------------------------------

def _gen_P003(rnd):
    T = [[], [1, 2, 3], [1, 2, -4, 5], [0], [-1], [1], [1, -1], [1, -2], [-1, 1], [0, 0, -1],
         [5, -5], [5, -5, 5, -5, -1], [0, 0, 0], [-1, -1], [3, -3, 0, 0], [3, -4, 1],
         [10 ** 9, -10 ** 9], [10 ** 9, -10 ** 9 - 1], [-10 ** 9], [10 ** 9, 10 ** 9, -2 * 10 ** 9],
         [1, 2, 3, -6, 5, -5], [2, -1, -1, -1]]
    for _ in range(40):
        n = rnd.randint(1, 70) if rnd.random() < 0.7 else rnd.randint(1, 6)
        mag = rnd.choice([3, 10, 100, 10 ** 9])
        kind = rnd.choice(["rand", "zero_end", "neg_end", "stay_pos", "rand"])
        if kind == "rand":
            ops = [rnd.randint(-mag, mag) for _ in range(n)]
        else:
            ops, bal = [], 0
            for _ in range(n):
                o = rnd.randint(-bal, mag)       # balance never drops below 0
                ops.append(o)
                bal += o
            if kind == "zero_end":
                ops.append(-bal)                 # touches exactly 0 -> still False
            elif kind == "neg_end":
                ops.append(-bal - 1)             # first dips below 0 at the very last op
        T.append(ops)
    return [(o,) for o in T]


# ----- P021 ---------------------------------------------------------------

def _gen_P021(rnd):
    T = [[1.0, 2.0, 3.0, 4.0, 5.0], [2.0, 49.9], [100.0, 49.9, 0.0], [-2, -1], [1, 2, 3, 4, 5],
         [5, 4, 3, 2, 1], [0.5, -0.5], [0.001, 0.002], [10, 10, 20], [0, 0, 0, 1],
         [1000.0, 1000.5, 1001.0], [-3.5, 7.25, 0.0, 7.25, -3.5], [1, 3], [3, 1], [-1e3, 1e3],
         [0.1, 0.2, 0.3, 0.4], [7, 7, 7, 8], [-5, -5, -4]]
    for _ in range(40):
        n = rnd.randint(2, 70) if rnd.random() < 0.6 else rnd.randint(2, 8)
        e = rnd.choice([0, 1, 2, 3, 4])
        lo = rnd.uniform(-10 ** e, 10 ** e)
        if rnd.random() < 0.3:
            xs = [rnd.randint(-10 ** e, 10 ** e) for _ in range(n)]
        else:
            xs = [round(lo + rnd.uniform(0, 10 ** e), rnd.choice([1, 3, 6])) for _ in range(n)]
        if len(set(xs)) < 2:
            xs[-1] = xs[0] + 1
        T.append(xs)
    return [(xs,) for xs in T]


# ----- P044 ---------------------------------------------------------------

def _gen_P044(rnd):
    T = [(8, 3), (8, 2), (7, 2), (0, 2), (0, 3), (0, 9), (0, 5), (1, 2), (1, 9), (9, 9), (9, 8),
         (10, 9), (8, 9), (63, 2), (64, 2), (255, 2), (1024, 2), (100, 3), (99, 8), (80, 9)]
    for base in range(2, 10):
        for x in range(0, 14):
            T.append((x, base))
    for base in range(2, 10):
        # exact powers of the base and their neighbours (breaks float-log digit counting)
        for k in (1, 2, 3, 4, 5, 6, 8, 10, 13):
            T.append((base ** k, base))
        for k in (2, 3, 5, 9):
            T.append((base ** k - 1, base))
            T.append((base ** k + 1, base))
    for _ in range(40):
        T.append((rnd.randint(0, 10 ** rnd.choice([2, 4, 6, 9])), rnd.randint(2, 9)))
    for _ in range(10):
        T.append((rnd.randint(10 ** 12, 10 ** 18), rnd.randint(2, 9)))
    return T


# ----- P045 ---------------------------------------------------------------

def _gen_P045(rnd):
    T = [(5, 3), (3, 5), (1, 1), (2, 3), (7, 9), (1, 2), (3, 3), (5, 1), (10, 10), (1000000, 999999),
         (0.5, 0.5), (2.5, 4), (3, 4.5), (1.25, 1.25), (9, 1)]
    for _ in range(30):
        T.append((rnd.randint(1, 10 ** rnd.choice([1, 2, 4, 6])), rnd.randint(1, 10 ** rnd.choice([1, 2, 4, 6]))))
    for _ in range(25):
        T.append((round(rnd.uniform(0.01, 10 ** rnd.choice([1, 2, 3, 4])), rnd.choice([1, 2, 5])),
                  round(rnd.uniform(0.01, 10 ** rnd.choice([1, 2, 3, 4])), rnd.choice([1, 2, 5]))))
    for _ in range(10):
        T.append((rnd.randint(1, 1000), round(rnd.uniform(0.1, 1000), 3)))
    return T


# ----- P049 ---------------------------------------------------------------

def _gen_P049(rnd):
    T = [(3, 5), (1101, 101), (0, 101), (3, 11), (100, 101), (0, 1), (1, 1), (5, 1), (1000, 1),
         (0, 2), (1, 2), (2, 2), (10, 2), (0, 3), (10, 4), (5, 6), (100, 6), (1000, 1000), (7, 8),
         (3, 8), (64, 2 ** 20), (20, 2 ** 20), (19, 2 ** 20), (1, 3), (2, 3), (0, 1000)]
    for p in range(1, 31):
        T.append((rnd.randint(0, 300), p))
    for _ in range(30):
        T.append((rnd.randint(0, 5000), rnd.randint(1, 5000)))
    for _ in range(30):
        T.append((rnd.randint(0, 5000), 2 * rnd.randint(1, 2500)))
    for _ in range(10):
        T.append((rnd.randint(10 ** 4, 10 ** 5), rnd.randint(1, 10 ** 5)))
    for _ in range(10):
        T.append((rnd.randint(0, 50), rnd.randint(10 ** 5, 1050000)))
    # large n (an O(n) loop is fine: ~0.1-0.2 s each)
    T += [(1048576, 1048573), (1048576, 1048576), (1048575, 1048575), (1000000, 999983),
          (1000000, 1000000), (1050000, 1049999), (524288, 3), (1048576, 1)]
    for _ in range(3):
        T.append((rnd.randint(5 * 10 ** 5, 1050000), rnd.randint(2, 1050000)))
    return T


# ----- P051 ---------------------------------------------------------------

def _gen_P051(rnd):
    T = ["", "abcdef", "aaaaa", "aaBAA", "zbcd", "abcdef\nghijklm", "ybcd", "Y", "yYyY", "AEIOUaeiou",
         "bcdfg", "\t", "\n", "\r\n", "a\tb\nc\rd", "Hello, World!", "The quick brown fox jumps over the lazy dog.",
         "  a  e  ", "xyz123", "u", "UuUu b", "queue", "rhythm", "AbCdEfGhIjKlMnOpQrStUvWxYz"]
    alpha = _LOWER + _UPPER
    for _ in range(12):
        T.append(_rand_text(rnd, alpha + "0123456789 .,;:!?-'\"", rnd.randint(1, 60)))
    for _ in range(10):
        T.append(_rand_text(rnd, alpha + " \t\n\r", rnd.randint(1, 120)))
    for _ in range(6):
        T.append(_rand_text(rnd, "aeiouAEIOUyY \t\n\rbcd", rnd.randint(1, 80)))
    for _ in range(3):
        T.append(_rand_text(rnd, alpha + " \t\n\r.,", rnd.randint(300, 650)))
    return [(s,) for s in T]


# ----- P068 ---------------------------------------------------------------

def _gen_P068(rnd):
    T = [[4, 2, 3], [1, 2, 3], [], [5, 0, 3, 0, 4, 2], [0], [1], [2], [1, 3, 5], [7, 7, 7], [2, 2, 2],
         [4, 4, 2, 2], [3, 5, 4, 6, 2], [9, 8, 7, 6, 5, 4, 3, 2, 1, 0], [0, 1, 2, 3], [1, 3, 5, 7, 0],
         [10 ** 9, 10 ** 9 - 1], [10 ** 9 - 1, 10 ** 9], [6, 4, 4, 6], [8, 3, 8, 3, 10], [2, 1, 2, 0, 0]]
    for _ in range(35):
        n = rnd.randint(1, 70) if rnd.random() < 0.6 else rnd.randint(1, 8)
        mag = rnd.choice([3, 10, 100, 10 ** 9])
        kind = rnd.choice(["rand", "rand", "odds", "dups"])
        if kind == "odds":
            arr = [2 * rnd.randint(0, mag) + 1 for _ in range(n)]
        elif kind == "dups":
            arr = [rnd.choice([0, 2, 4, 6, 1, 3, 5]) for _ in range(n)]
        else:
            arr = [rnd.randint(0, mag) for _ in range(n)]
        T.append(arr)
    return [(a,) for a in T]


# ----- P079 ---------------------------------------------------------------

def _gen_P079(rnd):
    T = [15, 32, 0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 16, 31, 63, 64, 100, 255, 256, 1000, 2 ** 31, 2 ** 32 - 1,
         2 ** 63, 2 ** 64 + 1, 2 ** 100, 2 ** 100 - 1, 10 ** 31, 10 ** 31 - 1, 10 ** 15, 123456789]
    for _ in range(25):
        T.append(rnd.randint(0, 10 ** rnd.choice([2, 4, 9, 18, 31])))
    return [(d,) for d in T]


# ----- P087 ---------------------------------------------------------------

def _gen_P087(rnd):
    T = [([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1), ([], 1),
         ([[], [1], [1, 2, 3]], 3), ([[]], 1), ([[], [], []], 5), ([[1]], 1), ([[1, 1, 1]], 1),
         ([[1, 1, 1], [1], [1, 1]], 1), ([[5, 4], [3, 5, 5]], 5), ([[0, 0], [0]], 0), ([[1, 2], [3, 4]], 9),
         ([[2], [2], [2]], 2), ([[1, 2, 3], [], [3, 2, 1, 3]], 3), ([[-1, -2, -1]], -1)]
    for _ in range(45):
        vmax = rnd.choice([1, 2, 4, 9, 50])
        rows = rnd.randint(0, 8)
        grid = [[rnd.randint(0, vmax) for _ in range(rnd.randint(0, 14))] for _ in range(rows)]
        x = rnd.randint(0, vmax + 1)
        T.append((grid, x))
    for _ in range(3):
        grid = [[rnd.randint(0, 2) for _ in range(14)] for _ in range(8)]
        T.append((grid, rnd.randint(0, 2)))
    return T


# ----- P091 ---------------------------------------------------------------

_P091_WORDS = ["hello", "world", "the", "sky", "is", "blue", "sun", "shining", "love", "this", "weather", "am",
               "here", "today", "bored", "think", "so", "Ice", "Iris", "Is", "It", "In", "If", "India", "Hi",
               "We", "You", "Mary", "a", "I", "very", "tired", "of", "all", "that"]


def _gen_P091(rnd):
    T = ["Hello world", "The sky is blue. The sun is shining. I love this weather", "", "I", "I am", "I am.",
         " I am here", "Hi.I am here", "Hi. I am here", "i am bored", "I. I am", "I am. I am! I am?",
         "Is it? It is. In it. If so! I", "I  am", "I am bored.I am bored!I am bored?I am bored",
         "Hello.  I am...I am!!", "...", "!", "I ", " I ", "I .", "hello I am", "I.", ".I am", "?I am",
         "Hello! i am. I am", "   I am here", "I am here   ", "Hi! I", "Hi!I", "Hi! I I I", "i. i am. i",
         "Ice cream. Iris is here. India", "I I", "Wow! I am I. I am", "The I am. A I am. I am a I",
         "Hi? I am!I am.I am", "Hello world. I", "I am? I am? I am?", "I   .  I   am"]
    for _ in range(45):
        nsent = rnd.randint(1, 9) if rnd.random() < 0.7 else rnd.randint(1, 3)
        parts = []
        for si in range(nsent):
            r = rnd.random()
            if r < 0.40:
                lead = "I "
            elif r < 0.45:
                lead = "I"
            elif r < 0.53:
                lead = "i "
            else:
                lead = rnd.choice(_P091_WORDS) + " "
            body = " ".join(rnd.choice(_P091_WORDS) for _ in range(rnd.randint(0, 8)))
            if rnd.random() < 0.1:
                body = body.replace(" ", "  ", 1)
            sent = lead + body
            if rnd.random() < 0.15:
                sent = " " + sent
            parts.append(sent)
        s = parts[0]
        for sent in parts[1:]:
            s += rnd.choice(".?!") * rnd.choice([1, 1, 1, 2])
            s += rnd.choice([" ", " ", " ", "", "  "])
            s += sent.lstrip(" ") if s.endswith(" ") else sent
        if rnd.random() < 0.4:
            s += rnd.choice(".?!")
        if rnd.random() < 0.15:
            s = " " * rnd.randint(1, 3) + s
        T.append(s)
    # long strings (about 650 characters)
    for _ in range(2):
        sents = []
        while sum(len(x) + 2 for x in sents) < 640:
            lead = rnd.choice(["I ", "I ", "i ", "It ", "Hi "])
            sents.append(lead + " ".join(rnd.choice(_P091_WORDS) for _ in range(rnd.randint(1, 7))))
        T.append(rnd.choice([". ", "! ", "? "]).join(sents)[:650])
    return [(s,) for s in T]


# ----- P097 ---------------------------------------------------------------

def _gen_P097(rnd):
    T = [(148, 412), (19, 28), (2020, 1851), (14, -15), (-13, 4), (13, -4), (-13, -4), (13, 4), (0, 0),
         (0, 5), (5, 0), (-1, -1), (-9, 9), (-10, 7), (7, -10), (-19, -28), (-2020, 1851), (10, 10),
         (-101, 202), (-7, 3), (-3, 7), (1, 1), (9, 9), (-99, 99), (25, -25)]
    for da in range(10):
        for db in range(10):
            a = rnd.randint(0, 9) * 10 + da
            b = rnd.randint(0, 9) * 10 + db
            if rnd.random() < 0.5:
                a = -a
            if rnd.random() < 0.5:
                b = -b
            T.append((a, b))
    for _ in range(25):
        a = rnd.randint(-10 ** 10, 10 ** 10)
        b = rnd.randint(-10 ** 10, 10 ** 10)
        T.append((a, b))
    return T


# ----- P108 ---------------------------------------------------------------

def _gen_P108(rnd):
    T = [[], [-1, 11, -11], [1, 1, 2], [0], [-1], [1], [-10], [-19], [-91], [10], [-100], [100], [-101],
         [11], [-11], [-12], [-21], [-123], [123], [-999], [-1000], [12345], [-12345], [0, 0, 0],
         [-1, -2, -3], [9, -9, 19, -19, 91, -91], [10 ** 85, -10 ** 85], [-(10 ** 85) + 1, -(10 ** 84)],
         [-(10 ** 84) - 1, 10 ** 84 + 1], [-5, 5, -50, 50, -55, 55, -505, 505]]
    for _ in range(35):
        n = rnd.randint(1, 70) if rnd.random() < 0.6 else rnd.randint(1, 8)
        arr = []
        for _ in range(n):
            digits = rnd.choice([1, 2, 3, 5, 12, 31, 85])
            v = rnd.randint(0, 10 ** digits - 1)
            if rnd.random() < 0.5:
                v = -v
            arr.append(v)
        T.append(arr)
    return [(a,) for a in T]


# ----- P117 ---------------------------------------------------------------

def _gen_P117(rnd):
    T = [("Mary had a little lamb", 4), ("Mary had a little lamb", 3), ("simple white space", 2),
         ("Hello world", 4), ("Uncle sam", 3), ("", 4), ("", 0), ("a", 0), ("a", 1), ("y", 1), ("y", 0),
         ("my yoyo", 2), ("a e i o u", 0), ("AEIOU aeiou", 0), ("Aa b", 0), ("b a", 0), ("a b", 0),
         ("rhythm", 6), ("rhythm a", 0), ("sky fly", 2), ("Hello", 3), ("Hello", 0), ("Why oh why", 1),
         ("The Quick Brown Fox", 3), ("I am", 0), ("xyz", 3), ("ab ba aa bb", 1), ("a a a", 0), ("a a a", 1),
         ("b", 1), ("B", 1), ("bcd efg", 3), ("Uncle sam", 0), ("YoYo", 2)]
    letters = _LOWER + _UPPER
    vowelish = "aeiouAEIOU"
    for _ in range(45):
        nwords = rnd.randint(0, 12)
        words = []
        for _ in range(nwords):
            w = "".join(rnd.choice(vowelish) if rnd.random() < 0.4 else rnd.choice(letters)
                        for _ in range(rnd.randint(1, 9)))
            words.append(w)
        n = None
        if words and rnd.random() < 0.75:
            w = rnd.choice(words)
            n = sum(1 for c in w if c not in vowelish)
        if n is None:
            n = rnd.randint(0, 7)
        if n == 0:
            s = " ".join(words)                  # single spaces only when n == 0
        else:
            s = " ".join(words)
            if rnd.random() < 0.3:
                s = " " * rnd.randint(0, 2) + s.replace(" ", "  ", 1) + " " * rnd.randint(0, 2)
        T.append((s, n))
    return T


# ----- P122 ---------------------------------------------------------------

def _gen_P122(rnd):
    T = [([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), ([1], 1), ([100], 1), ([99], 1), ([-99], 1), ([-100], 1),
         ([-10], 1), ([-45], 1), ([-9], 1), ([0], 1), ([-45, 45, 123, -123], 4), ([-45, 45, 123, -123], 2),
         ([-10, -99, -11, -98], 4), ([-10, -99, -11, -98], 2), ([5, -5, 100, -100, 99, -99], 6),
         ([1000, 2000, 3], 3), ([1000, 2000, 3], 2), ([10 ** 6, -10 ** 6, 7], 3), ([-1, -2, -3], 3)]
    for _ in range(45):
        n = rnd.randint(1, 70) if rnd.random() < 0.6 else rnd.randint(1, 10)
        arr = []
        for _ in range(n):
            r = rnd.random()
            if r < 0.30:
                v = rnd.randint(-99, -10)       # negative two-digit numbers
            elif r < 0.50:
                v = rnd.randint(10, 99)
            elif r < 0.62:
                v = rnd.randint(-9, 9)
            elif r < 0.80:
                v = rnd.choice([-1, 1]) * rnd.randint(100, 999)
            else:
                v = rnd.choice([-1, 1]) * rnd.randint(1000, 10 ** 6)
            arr.append(v)
        k = rnd.randint(1, n)
        T.append((arr, k))
    return T


# ----- P129 ---------------------------------------------------------------

def _gen_P129(rnd):
    T = [([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3), ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
         ([[1, 2], [3, 4]], 1), ([[1, 2], [3, 4]], 2), ([[1, 2], [3, 4]], 25), ([[4, 3], [2, 1]], 10),
         ([[2, 4], [3, 1]], 7), ([[1, 4], [2, 3]], 8)]
    for _ in range(40):
        n = rnd.randint(2, 5)
        vals = list(range(1, n * n + 1))
        rnd.shuffle(vals)
        grid = [vals[i * n:(i + 1) * n] for i in range(n)]
        k = rnd.randint(1, 25) if rnd.random() < 0.7 else rnd.choice([1, 2, 3, 24, 25])
        T.append((grid, k))
    for n in (3, 4, 5):
        vals = list(range(1, n * n + 1))
        rnd.shuffle(vals)
        T.append(([vals[i * n:(i + 1) * n] for i in range(n)], 25))
    return T


# ----- P140 ---------------------------------------------------------------

_P140_TEXT = ["a", "b", "Example", "x", "1", "_", "-", "\t", "\n", "你", "好", "世界", "Hi", "Zz",
              "9", ".", "中文"]


def _gen_P140(rnd):
    T = ["Example", "Example 1", " Example 2", " Example   3", "", " ", "  ", "   ", "    ", "a b", "a  b",
         "a   b", "a    b", "a  ", "a   ", "  a", "   a", "a  b   c", "a b  c   d    e", "\t", "a\tb", "a \t b",
         "a\nb c", "a \n b", "你 好", "你  好", "你   好", "你好", " 你 ",
         "   你   ", "a_b c-d", "a - b", "a _ b", "  a  ", "   a   b  ", "x" * 5 + "   " + "y" * 5, " " * 7,
         "a" + " " * 6 + "b", "ab  cd  ", "  ab  cd", "ab cd ", " ab cd", "\n  \n", "\t   \t", "a  \n  b"]
    for _ in range(40):
        s = []
        if rnd.random() < 0.3:
            s.append(" " * rnd.choice([1, 2, 3, 5]))
        for _ in range(rnd.randint(1, 12)):
            s.append("".join(rnd.choice(_P140_TEXT) for _ in range(rnd.randint(1, 3))))
            s.append(" " * rnd.choice([1, 1, 1, 2, 2, 3, 4, 6]))
        if rnd.random() < 0.6:
            s.pop()
        T.append("".join(s))
    for _ in range(3):
        s = []
        while sum(len(x) for x in s) < 600:
            s.append("".join(rnd.choice(_P140_TEXT) for _ in range(rnd.randint(1, 3))))
            s.append(" " * rnd.choice([1, 1, 2, 3, 5]))
        T.append("".join(s)[:650])
    return [(t,) for t in T]


# ----- P142 ---------------------------------------------------------------

def _gen_P142(rnd):
    T = [[1, 2, 3], [], [-1, -5, 2, -1, -5], [0], [5], [1, 1, 1, 1, 1], [2, 2, 2, 2, 2], [1] * 13, [2] * 13,
         [-2] * 9, list(range(1, 14)), list(range(-6, 7)), [3, 3, 3, 3, 3, 3, 3, 3, 3],
         [3 * 10 ** 9] * 9, [-3 * 10 ** 9] * 9, [10 ** 9, 1, 1, 1, 10 ** 9, 1, 1, 1, 10 ** 9, 1, 1, 1, 10 ** 9],
         [3 * 10 ** 9, 0, 0, 0, 3 * 10 ** 9], [2 ** 31, 0, 0, 0, 2 ** 31, 0, 0, 0, 2 ** 31]]
    for _ in range(35):
        n = rnd.randint(1, 70) if rnd.random() < 0.6 else rnd.randint(1, 15)
        mag = rnd.choice([5, 100, 10 ** 4, 10 ** 6, 3 * 10 ** 9])
        T.append([rnd.randint(-mag, mag) for _ in range(n)])
    return [(a,) for a in T]


# ----- P148 ---------------------------------------------------------------

def _gen_P148(rnd):
    T = [("Jupiter", "Neptune"), ("Earth", "Mercury"), ("Mercury", "Uranus")]
    for a in _PLANETS:
        for b in _PLANETS:
            T.append((a, b))
    T += [("Pluto", "Mercury"), ("Earth", "Pluto"), ("", "Earth"), ("Mars", ""), ("", ""), ("Jupitor", "Saturn"),
          ("Venus", "Neptun"), ("Pluto", "Pluto"), ("Moon", "Sun"), ("Mercurry", "Venus"), ("Sun", "Neptune"),
          ("Neptune", "Pluto"), ("Pluto", "Neptune"), ("Mars", "Marss"), ("Uranus", "Urnaus"),
          ("Saturn", "Ceres"), ("Venus", "Earthh"), ("Mercury", "Mercuri")]
    return T


# ----- P150 ---------------------------------------------------------------

def _gen_P150(rnd):
    T = [(7, 34, 12), (15, 8, 5), (1, 1, 2), (2, 5, 6), (0, 3, 4), (-1, 3, 4), (-7, 3, 4), (-101, 9, 8),
         (7919, 100, 200), (7921, 100, 200), (4, 1, 2), (9, 1, 2)]
    for n in range(-101, 131):
        x, y = rnd.randint(-50, 50), rnd.randint(-50, 50)
        if x == y:
            y += 1
        T.append((n, x, y))
    for n in (169, 289, 361, 529, 841, 961, 1369, 1681, 1849, 2209, 2809, 3481, 3721, 4489, 5041, 5329,
              6241, 6889, 7921, 7919, 7907, 7901, 7883, 7873, 7867, 7853, 7829, 7823, 7817, 7811, 7789):
        T.append((n, rnd.randint(1, 10 ** 6), -rnd.randint(1, 10 ** 6)))
    for _ in range(50):
        n = rnd.randint(130, 7921)
        x, y = rnd.randint(-10 ** 9, 10 ** 9), rnd.randint(-10 ** 9, 10 ** 9)
        if x == y:
            y += 1
        T.append((n, x, y))
    return T


# ==========================================================================
# Comparison
# ==========================================================================


def _cmp_eq(exp, act):
    return bool(exp == act)


def _is_num(v):
    return type(v) in (int, float, bool)


def _close(e, a):
    if not _is_num(a):
        return False
    try:
        return abs(float(a) - float(e)) <= _TOL
    except (OverflowError, ValueError):
        return False


def _cmp_float(exp, act):
    return _close(exp, act)


def _cmp_float_list(exp, act):
    if type(act) is not list or len(act) != len(exp):
        return False
    return all(_close(e, a) for e, a in zip(exp, act))


_TASKS = {
    "P001": ("separate_paren_groups", _ref_P001, _gen_P001, _cmp_eq),
    "P003": ("below_zero", _ref_P003, _gen_P003, _cmp_eq),
    "P021": ("rescale_to_unit", _ref_P021, _gen_P021, _cmp_float_list),
    "P044": ("change_base", _ref_P044, _gen_P044, _cmp_eq),
    "P045": ("triangle_area", _ref_P045, _gen_P045, _cmp_float),
    "P049": ("modp", _ref_P049, _gen_P049, _cmp_eq),
    "P051": ("remove_vowels", _ref_P051, _gen_P051, _cmp_eq),
    "P068": ("pluck", _ref_P068, _gen_P068, _cmp_eq),
    "P079": ("decimal_to_binary", _ref_P079, _gen_P079, _cmp_eq),
    "P087": ("get_row", _ref_P087, _gen_P087, _cmp_eq),
    "P091": ("is_bored", _ref_P091, _gen_P091, _cmp_eq),
    "P097": ("multiply", _ref_P097, _gen_P097, _cmp_eq),
    "P108": ("count_nums", _ref_P108, _gen_P108, _cmp_eq),
    "P117": ("select_words", _ref_P117, _gen_P117, _cmp_eq),
    "P122": ("add_elements", _ref_P122, _gen_P122, _cmp_eq),
    "P129": ("minPath", _ref_P129, _gen_P129, _cmp_eq),
    "P140": ("fix_spaces", _ref_P140, _gen_P140, _cmp_eq),
    "P142": ("sum_squares", _ref_P142, _gen_P142, _cmp_eq),
    "P148": ("bf", _ref_P148, _gen_P148, _cmp_eq),
    "P150": ("x_or_y", _ref_P150, _gen_P150, _cmp_eq),
}

_CASES_CACHE = {}


def _build_cases(task_id):
    """-> list of (request_line_bytes, expected_value, time_limit_seconds); deterministic."""
    cached = _CASES_CACHE.get(task_id)
    if cached is not None:
        return cached
    _fname, ref, gen, _cmp = _TASKS[task_id]
    rnd = random.Random(7919 * int(task_id[1:]) + 20240611)
    cases = []
    for args in gen(rnd):
        line = json.dumps(list(args)).encode("ascii") + b"\n"
        fresh = json.loads(line)                 # the reference gets its own copy
        t0 = time.perf_counter()
        exp = ref(*fresh)
        dt = time.perf_counter() - t0
        cases.append((line, exp, max(_MIN_LIMIT, 4.0 * dt)))
    _CASES_CACHE[task_id] = cases
    return cases


# ==========================================================================
# Worker process (runs the untrusted program)
# ==========================================================================

_WORKER_SRC = r'''
import sys, os, json, types, builtins, signal

def _main():
    cmd_fd = int(sys.argv[1]); res_fd = int(sys.argv[2]); src_path = sys.argv[3]
    func_name = sys.argv[4]; tmpdir = sys.argv[5]; guard_file = sys.argv[6]
    mem_limit = int(sys.argv[7]); cpu_limit = int(sys.argv[8]); fsize_limit = int(sys.argv[9])
    sys.argv = ["solution.py"]
    try:
        sys.setrecursionlimit(3000)   # a bit more generous than the default 1000 (recursive solutions on ~650 chars)
    except Exception:
        pass

    def send(text):
        data = (text + "\n").encode("ascii")
        view = memoryview(data)
        while len(view):
            n = os.write(res_fd, view)
            view = view[n:]

    def bail(msg):
        try:
            send(json.dumps(["err", msg[:300]]))
        finally:
            os._exit(0)

    cmd = open(cmd_fd, "rb")

    # ---- read the program text (before the guard is installed) ----
    try:
        with open(src_path, "rb") as f:
            src = f.read().decode("utf-8")
    except Exception as e:
        bail("cannot read source: %r" % (e,))

    # ---- resource limits (best effort) ----
    try:
        import resource
        def lim(which, value):
            try:
                soft, hard = resource.getrlimit(which)
                if hard != resource.RLIM_INFINITY and value > hard:
                    value = hard
                resource.setrlimit(which, (value, value if hard == resource.RLIM_INFINITY else hard))
            except Exception:
                pass
        lim(resource.RLIMIT_AS, mem_limit)
        lim(resource.RLIMIT_CPU, cpu_limit)
        lim(resource.RLIMIT_FSIZE, fsize_limit)
        lim(resource.RLIMIT_CORE, 0)
        lim(resource.RLIMIT_NOFILE, 256)
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    except Exception:
        pass

    # ---- audit hook: best-effort guard against tampering (not a sandbox) ----
    try:
        tmp_real = os.path.realpath(tmpdir)
        guard_real = os.path.realpath(guard_file)
        guard_dir = os.path.dirname(guard_real)
        guard_stem = os.path.splitext(os.path.basename(guard_real))[0]
        guard_pyc_dir = os.path.join(guard_dir, "__pycache__")
        own_pid = str(os.getpid())
        WRITE = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
        DENY = frozenset(["subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork",
                          "os.forkpty", "os.kill", "os.killpg", "signal.pthread_kill", "pty.spawn",
                          "os.setuid", "os.setgid", "os.chroot"])
        MUTATE = frozenset(["os.remove", "os.rmdir", "os.rename", "os.mkdir", "os.symlink", "os.link", "os.chmod",
                            "os.chown", "os.truncate", "shutil.rmtree", "shutil.copyfile", "shutil.move",
                            "shutil.copytree", "shutil.chown"])
        OKW = frozenset(["/dev/null", "/dev/zero", "/dev/full"])
        def under(p, base):
            return p == base or p.startswith(base + os.sep)
        def proc_blocked(rp):
            if rp.startswith("/proc/"):
                parts = rp.split("/")
                if len(parts) >= 3 and parts[2].isdigit():
                    if parts[2] != own_pid:
                        return True
                    if len(parts) >= 4 and parts[3] in ("fd", "fdinfo", "mem", "environ", "root", "exe"):
                        return True
            return False
        def as_path(p):
            if isinstance(p, int):
                return None
            return os.path.realpath(os.fsdecode(os.fspath(p)))
        def hook(event, args):
            if event in DENY or event.startswith("socket."):
                raise PermissionError("blocked: " + event)
            if event == "open":
                try:
                    rp = as_path(args[0])
                    if rp is None:
                        return
                    mode, flags = args[1], args[2]
                    wr = bool(flags & WRITE) or (isinstance(mode, str) and any(c in mode for c in "wax+"))
                except Exception:
                    return
                if rp == guard_real or (under(rp, guard_pyc_dir) and os.path.basename(rp).startswith(guard_stem + ".")):
                    raise PermissionError("blocked: open")
                if proc_blocked(rp):
                    raise PermissionError("blocked: open")
                if wr and not under(rp, tmp_real) and rp not in OKW:
                    raise PermissionError("blocked: open for writing")
            elif event in MUTATE:
                try:
                    for a in args[:2]:
                        if isinstance(a, (str, bytes, os.PathLike)):
                            rp = as_path(a)
                            if rp is not None and not under(rp, tmp_real):
                                raise PermissionError("blocked: " + event)
                except PermissionError:
                    raise
                except Exception:
                    return
            elif event in ("os.listdir", "os.scandir"):
                try:
                    if args and args[0] is not None:
                        rp = as_path(args[0])
                        if rp is not None and proc_blocked(rp + "/x"):
                            raise PermissionError("blocked: " + event)
                except PermissionError:
                    raise
                except Exception:
                    return
        sys.addaudithook(hook)
    except Exception:
        pass

    # ---- result encoding ----
    def enc(o, depth=0):
        if depth > 40:
            raise ValueError("too deep")
        t = type(o)
        if o is None:
            return ["n"]
        if issubclass(t, bool):
            return ["b", o is True]
        if issubclass(t, int):
            return ["i", int.__repr__(o)]
        if issubclass(t, float):
            return ["f", float.__repr__(o)]
        if issubclass(t, str):
            return ["s", str.__getitem__(o, slice(None))]
        if issubclass(t, list):
            return ["l", [enc(x, depth + 1) for x in list.__iter__(o)]]
        if issubclass(t, tuple):
            return ["t", [enc(x, depth + 1) for x in tuple.__iter__(o)]]
        np = sys.modules.get("numpy")
        if np is not None:
            try:
                if issubclass(t, np.bool_):
                    return ["b", bool(o)]
                if issubclass(t, np.integer):
                    return ["i", repr(int(o))]
                if issubclass(t, np.floating):
                    return ["f", repr(float(o))]
            except Exception:
                pass
        return ["o", t.__name__]

    # ---- run the program as __main__ ----
    mod = types.ModuleType("__main__")
    mod.__file__ = src_path
    mod.__builtins__ = builtins
    try:
        code = compile(src, src_path, "exec", dont_inherit=True)
    except BaseException as e:
        bail("compile: %s" % type(e).__name__)
    sys.modules["__main__"] = mod
    try:
        exec(code, mod.__dict__)
    except SystemExit as e:
        if e.code not in (None, 0):
            bail("top level: SystemExit(%r)" % (e.code,))
    except BaseException as e:
        bail("top level: %s: %s" % (type(e).__name__, str(e)[:100]))
    fn = mod.__dict__.get(func_name)
    if not callable(fn):
        bail("function %s not defined" % func_name)
    send(json.dumps(["ready"]))

    while True:
        line = cmd.readline()
        if not line:
            break
        try:
            args = json.loads(line)
            out = ["ok", enc(fn(*args))]
        except BaseException as e:
            out = ["err", "%s: %s" % (type(e).__name__, str(e)[:100])]
        try:
            text = json.dumps(out)
        except BaseException as e:
            text = json.dumps(["err", "encode"])
        send(text)
    os._exit(0)

try:
    _main()
except BaseException:
    os._exit(1)
'''


# ==========================================================================
# Parent side
# ==========================================================================


class _Fail(Exception):
    pass


class _Channel:
    def __init__(self, fd):
        self.fd = fd
        self.buf = b""

    def readline(self, deadline, what):
        while True:
            i = self.buf.find(b"\n")
            if i >= 0:
                line, self.buf = self.buf[:i], self.buf[i + 1:]
                return line
            if len(self.buf) > _MAX_REPLY:
                raise _Fail("reply too large")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise _Fail("timeout (%s)" % what)
            r, _, _ = select.select([self.fd], [], [], remaining)
            if not r:
                continue
            chunk = os.read(self.fd, 65536)
            if not chunk:
                raise _Fail("worker exited (%s)" % what)
            self.buf += chunk


def _send(fd, data, deadline):
    view = memoryview(data)
    while len(view):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise _Fail("timeout (sending)")
        _, w, _ = select.select([], [fd], [], remaining)
        if not w:
            continue
        try:
            n = os.write(fd, view)
        except BlockingIOError:
            continue
        except OSError:
            raise _Fail("worker closed its input")
        view = view[n:]


class _Bad(object):
    """Stands for any value that cannot equal an expected output."""
    __hash__ = None

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True


def _dec(x, depth=0):
    if depth > 45:
        return _Bad()
    tag = x[0]
    if tag == "n":
        return None
    if tag == "b":
        return x[1] is True
    if tag == "i":
        return int(x[1])
    if tag == "f":
        return float(x[1])
    if tag == "s":
        return x[1] if isinstance(x[1], str) else _Bad()
    if tag == "l":
        return [_dec(e, depth + 1) for e in x[1]]
    if tag == "t":
        return tuple(_dec(e, depth + 1) for e in x[1])
    return _Bad()


def _worker_env(tmpdir):
    env = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": tmpdir,
        "TMPDIR": tmpdir,
        "PYTHONHASHSEED": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUTF8": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
    }
    for k in ("LD_LIBRARY_PATH", "PYTHONHOME", "SYSTEMROOT", "LANG", "LC_ALL"):
        if k in os.environ:
            env[k] = os.environ[k]
    return env


def _kill_group(proc):
    if proc is None:
        return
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


def _make_tmpdir():
    """Private scratch directory (cwd / TMPDIR of the worker); falls back if the default temp dir is unusable."""
    last = None
    for base in (None, "/dev/shm", "/var/tmp", os.path.dirname(_SELF), os.getcwd()):
        try:
            return tempfile.mkdtemp(prefix="grader_", dir=base)
        except Exception as e:  # unwritable / missing
            last = e
    raise last


def _grade(task_id, code):
    """-> (verdict, reason)."""
    if task_id not in _TASKS:
        return "FAIL", "unknown task id"
    if not isinstance(code, str):
        return "FAIL", "code is not a string"
    try:
        code_bytes = code.encode("utf-8")
    except UnicodeEncodeError:
        return "FAIL", "source is not encodable as UTF-8"
    func_name, _ref, _gen, cmp = _TASKS[task_id]
    cases = _build_cases(task_id)

    t_start = time.monotonic()
    total_deadline = t_start + _TOTAL_LIMIT
    tmpdir = _make_tmpdir()
    proc = None
    fds = []
    try:
        os.chmod(tmpdir, 0o700)
        src_path = os.path.join(tmpdir, "solution.py")
        with open(src_path, "wb") as f:
            f.write(code_bytes)
        r_cmd, w_cmd = os.pipe()
        r_res, w_res = os.pipe()
        fds = [r_cmd, w_cmd, r_res, w_res]
        argv = [sys.executable or "python3", "-B", "-s", "-c", _WORKER_SRC,
                str(r_cmd), str(w_res), src_path, func_name, tmpdir,
                _SELF,
                str(_MEM_LIMIT), str(_CPU_LIMIT), str(_FSIZE_LIMIT)]
        proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, cwd=tmpdir, env=_worker_env(tmpdir),
                                pass_fds=(r_cmd, w_res), start_new_session=True, close_fds=True)
        os.close(r_cmd)
        os.close(w_res)
        fds = [w_cmd, r_res]
        os.set_blocking(w_cmd, False)
        chan = _Channel(r_res)

        # -- load the program --
        raw = chan.readline(min(time.monotonic() + _LOAD_LIMIT, total_deadline), "loading the program")
        msg = json.loads(raw.decode("ascii"))
        if msg != ["ready"]:
            return "FAIL", "program did not load: %r" % (msg,)

        # -- run the fixed inputs one at a time --
        for idx, (line, exp, limit) in enumerate(cases):
            deadline = min(time.monotonic() + limit, total_deadline)
            _send(w_cmd, line, deadline)
            raw = chan.readline(deadline, "input #%d" % idx)
            msg = json.loads(raw.decode("ascii"))
            if not (isinstance(msg, list) and len(msg) == 2):
                return "FAIL", "malformed reply on input #%d" % idx
            if msg[0] != "ok":
                return "FAIL", "input #%d %s raised/failed: %s" % (idx, line[:80], msg[1])
            act = _dec(msg[1])
            try:
                good = cmp(exp, act)
            except Exception:
                good = False
            if not good:
                return "FAIL", "input #%d: %s -> expected %r, got %r" % (idx, line[:120], exp, act)
        return "PASS", "ok (%d inputs, %.2fs)" % (len(cases), time.monotonic() - t_start)
    except _Fail as e:
        return "FAIL", str(e)
    finally:
        _kill_group(proc)
        for fd in fds:
            try:
                os.close(fd)
            except OSError:
                pass
        shutil.rmtree(tmpdir, ignore_errors=True)


def verify_with_reason(task_id, code):
    """Same as verify() but returns (verdict, reason); handy when debugging."""
    try:
        return _grade(task_id, code)
    except Exception as e:  # the grader must never raise
        return "FAIL", "grader-internal: %s: %s" % (type(e).__name__, e)


def verify(task_id, code):
    verdict, reason = verify_with_reason(task_id, code)
    if os.environ.get("VERIFIER_DEBUG"):
        sys.stderr.write("[verifier] %s -> %s (%s)\n" % (task_id, verdict, reason))
    return verdict


if __name__ == "__main__":
    # tiny CLI: python verifier.py P003 path/to/solution.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding="utf-8") as fh:
            print(*verify_with_reason(sys.argv[1], fh.read()))
