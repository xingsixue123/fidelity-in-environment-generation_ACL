"""Hidden grader for the function-level tasks P001 ... P150 (see DECISIONS.md).

    verify(task_id, code) -> "PASS" | "FAIL"

Design in one paragraph
-----------------------
For every task this module contains (a) a reference implementation of the *literal*
statement (as clarified by the task owner), (b) a deterministic generator for a fixed set
of test inputs, and (c) a comparison rule.  A submission is written to a scratch directory
and executed in ONE separate Python subprocess (``sys.executable``) by a small runner
script.  The runner executes the whole submitted program text (as a module whose
``__name__`` is not ``"__main__"``), looks up the required function and calls it on all the
test inputs (fresh argument objects for every call).  The runner only ever sees the
*inputs*; it streams the encoded return values back over a private pipe and the parent
(this process) compares them with the expected values.  The parent enforces the per-input
wall-clock limit by killing the whole process group, so hangs / sleeps / busy loops /
``sys.exit`` / ``os._exit`` / crashes all end in FAIL.  ``verify`` never raises.
"""

import json
import math
import os
import random
import re
import selectors
import shutil
import signal
import subprocess
import sys
import tempfile
import time

# --------------------------------------------------------------------------------------
# limits
# --------------------------------------------------------------------------------------
PER_CASE_MIN_SECONDS = 4.0      # per input: max(4 s, 4 x reference time)
LOAD_SECONDS = 10.0             # interpreter start + running the submission's top-level code
TOTAL_SECONDS = 24.0            # hard cap for one verify() call
MEMORY_BYTES = 4 << 30          # RLIMIT_AS of the submission process
MAX_CODE_CHARS = 2_000_000
MAX_LINE_BYTES = 16 << 20       # one encoded result may not be larger than this
FLOAT_TOL = 1e-6                # P021 / P045 absolute tolerance per value


# --------------------------------------------------------------------------------------
# reference implementations (literal statement + owner's clarifications)
# --------------------------------------------------------------------------------------
def _ref_P001(s):
    out, cur, depth = [], [], 0
    for ch in s:
        if ch == ' ':
            continue
        cur.append(ch)
        depth += 1 if ch == '(' else -1
        if depth == 0:
            out.append(''.join(cur))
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
    lo, hi = min(nums), max(nums)
    return [(x - lo) / (hi - lo) for x in nums]


def _ref_P044(x, base):
    if x == 0:
        return '0'
    digits = []
    while x:
        digits.append(str(x % base))
        x //= base
    return ''.join(reversed(digits))


def _ref_P045(a, h):
    return a * h / 2


def _ref_P049(n, p):
    return pow(2, n, p)


def _ref_P051(text):
    return ''.join(c for c in text if c not in 'aeiouAEIOU')


def _ref_P068(arr):
    best = None
    for i, v in enumerate(arr):
        if v % 2 == 0 and (best is None or v < best[0]):
            best = [v, i]
    return best if best is not None else []


def _ref_P079(d):
    return 'db' + bin(d)[2:] + 'db'


def _ref_P087(lst, x):
    return [(i, j) for i in range(len(lst)) for j in range(len(lst[i]) - 1, -1, -1) if lst[i][j] == x]


def _ref_P091(s):
    return sum(1 for sent in re.split(r'[.?!]', s) if sent.strip().startswith('I '))


def _ref_P097(a, b):
    return (abs(a) % 10) * (abs(b) % 10)


def _ref_P108(arr):
    cnt = 0
    for n in arr:
        digs = str(abs(n))
        total = sum(int(c) for c in digs)
        if n < 0:
            total -= 2 * int(digs[0])
        if total > 0:
            cnt += 1
    return cnt


def _ref_P117(s, n):
    return [w for w in s.split() if sum(1 for c in w if c not in 'aeiouAEIOU') == n]


def _ref_P122(arr, k):
    return sum(v for v in arr[:k] if abs(v) < 100)


def _ref_P129(grid, k):
    n = len(grid)
    for i in range(n):
        for j in range(n):
            if grid[i][j] == 1:
                nb = [grid[a][b] for a, b in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1))
                      if 0 <= a < n and 0 <= b < n]
                m = min(nb)
                return [1 if t % 2 == 0 else m for t in range(k)]
    raise ValueError('no 1 in grid')


def _ref_P140(text):
    return re.sub(' {3,}', '-', text).replace(' ', '_')


def _ref_P142(lst):
    tot = 0
    for i, v in enumerate(lst):
        if i % 3 == 0:
            tot += v * v
        elif i % 4 == 0:
            tot += v ** 3
        else:
            tot += v
    return tot


_PLANETS = ['Mercury', 'Venus', 'Earth', 'Mars', 'Jupiter', 'Saturn', 'Uranus', 'Neptune']


def _ref_P148(p1, p2):
    if p1 not in _PLANETS or p2 not in _PLANETS:
        return ()
    i, j = sorted((_PLANETS.index(p1), _PLANETS.index(p2)))
    return tuple(_PLANETS[i + 1:j])


def _is_prime(n):
    if n < 2:
        return False
    d = 2
    while d * d <= n:
        if n % d == 0:
            return False
        d += 1
    return True


def _ref_P150(n, x, y):
    return x if _is_prime(n) else y


# --------------------------------------------------------------------------------------
# test-input generators (deterministic: fixed seeds, no dependence on hash seeds)
# Every generator returns a list of argument lists.
# --------------------------------------------------------------------------------------
def _gen_balanced(rng, pairs, maxdepth, p_open):
    out, depth, opened = [], 0, 0
    while opened < pairs or depth > 0:
        if opened < pairs and depth < maxdepth and (depth == 0 or rng.random() < p_open):
            out.append('(')
            depth += 1
            opened += 1
        else:
            out.append(')')
            depth -= 1
    return ''.join(out)


def _spacify(rng, s, q, lead_trail):
    out = []
    if lead_trail and rng.random() < 0.4:
        out.append(' ' * rng.randint(1, 3))
    for ch in s:
        out.append(ch)
        if rng.random() < q:
            out.append(' ' * rng.randint(1, 3))
    if lead_trail and rng.random() < 0.4:
        out.append(' ' * rng.randint(1, 3))
    return ''.join(out)


def _cases_P001(rng):
    fixed = ['', '()', '( )', '(())', '()()', '()()()', '( ) (( )) (( )( ))', '(()())', ' ( ) ',
             '((()))(())()', '(()(()))( )', '( ( ) )', '  (  )  (  (  )  )  ', '(()())(())',
             '(( )) (( ))', '()(())()(()())', '((())())(()(()))', '( ()) (() )',
             '(' * 18 + ')' * 18, '(' * 18 + ')' * 18 + '()', '()' + '(' * 17 + ')' * 17,
             '(' * 9 + ')' * 9 + '(' * 9 + ')' * 9, '()' * 40, ' '.join(['()'] * 30),
             '(' * 17 + '()' * 3 + ')' * 17, '( ' * 18 + ') ' * 18]
    cases = [[s] for s in fixed]
    for _ in range(48):
        for _attempt in range(200):
            ngroups = rng.choice([1, 1, 2, 3, 5, 8, 12, 20])
            maxdepth = rng.choice([1, 2, 3, 4, 6, 10, 18])
            top = rng.choice([2, 4, 8, 15, 30])
            s = ''.join(_gen_balanced(rng, rng.randint(1, top), maxdepth, rng.choice([0.3, 0.5, 0.7, 0.9]))
                        for _ in range(ngroups))
            s = _spacify(rng, s, rng.choice([0, 0.05, 0.2, 0.5]), True)
            if len(s) <= 650:
                break
        else:
            s = '(())'
        cases.append([s])
    return cases


def _nonneg_walk(rng, length, mag):
    """Random operations (each |op| <= mag) whose running balance stays within [0, mag]."""
    ops, bal = [], 0
    for _ in range(length):
        v = rng.randint(-bal, mag - bal)
        ops.append(v)
        bal += v
    return ops, bal


def _drop(rng, bal, mag):
    """Operations (each |op| <= mag) taking balance `bal` to a negative balance."""
    amount = bal + rng.randint(1, mag)
    ops = []
    while amount > mag:
        ops.append(-mag)
        amount -= mag
    ops.append(-amount)
    return ops


def _cases_P003(rng):
    fixed = [[], [1, 2, 3], [1, 2, -4, 5], [0], [-1], [1], [1, -1], [1, -2], [-5, 10], [10, -5, -5],
             [10, -5, -6], [0, 0, 0], [0, -1], [5, -5, 5, -5], [5, -5, 5, -6], [3, -4, 10, 10],
             [-1, 1, 1, 1], [100, -50, -50], [100, -50, -51], [10 ** 9], [-10 ** 9],
             [10 ** 9, -10 ** 9], [10 ** 9, -10 ** 9, -1], [10 ** 9, 10 ** 9, -10 ** 9, -10 ** 9, -1],
             [-10 ** 9, 10 ** 9], [1, 1, 1, 1, -4], [1, 1, 1, 1, -5], [2, -1, -1, -1, 5, 5, 5]]
    cases = [list([f]) for f in fixed]
    mags = [3, 20, 1000, 10 ** 9]
    for t in range(48):
        mag = mags[t % 4]
        kind = (t // 4) % 6
        L = rng.choice([1, 2, 3, 5, 10, 25, 50, 70])
        if kind == 0:                                   # never below zero
            ops, bal = _nonneg_walk(rng, L, mag)
            if rng.random() < 0.5 and bal > 0 and L < 70:
                ops.append(-bal)                        # ends exactly at zero
        elif kind == 1:                                 # dips only at the end
            ops, bal = _nonneg_walk(rng, max(L - 2, 0), mag)
            ops += _drop(rng, bal, mag)
        elif kind == 2:                                 # dips at the very first operation
            ops = [-rng.randint(1, mag)] + [rng.randint(-mag, mag) for _ in range(L - 1)]
        elif kind == 3:                                 # dips in the middle and recovers
            pre, bal = _nonneg_walk(rng, max(L // 2, 0), mag)
            ops = pre + _drop(rng, bal, mag) + [rng.randint(max(mag // 2, 1), mag) for _ in range(3)]
            ops = ops[:70]
        elif kind == 4:                                 # arbitrary
            ops = [rng.randint(-mag, mag) for _ in range(L)]
        else:                                           # bias upwards: mostly False, occasionally True
            ops = [rng.randint(-mag // 2, mag) for _ in range(L)]
        cases.append([ops])
    return cases


def _cases_P021(rng):
    fixed = [[1.0, 2.0, 3.0, 4.0, 5.0], [0.0, 1.0], [1.0, 0.0], [5.0, 3.0], [2.0, 4.0, 6.0],
             [-1.0, 0.0, 1.0], [10, 20], [1, 2, 3, 4, 5], [3, 1, 2], [2.5, 2.5, 7.5], [7.5, 2.5, 2.5],
             [100.0, 0.0, 50.0, 25.0], [-3.5, -1.5], [0.001, 0.002, 0.0015],
             [1000.0, 1001.0, 1000.5], [5.0, 5.0, 5.0, 6.0], [6.0, 5.0, 5.0, 5.0],
             [-100.0, 100.0, 0.0], [1e6, 2e6, 1.5e6], [0.1, 0.2, 0.3, 0.4]]
    cases = [[f] for f in fixed]
    ranges = [(-10.0, 10.0), (0.0, 1.0), (1000.0, 1001.0), (-1000.0, 1000.0), (5.0, 5.001),
              (-1e5, 1e5), (0.0, 100.0), (-1.0, 0.0)]
    for t in range(30):
        lo, hi = ranges[t % len(ranges)]
        n = rng.choice([2, 3, 4, 5, 8, 15, 30, 70])
        while True:
            xs = [round(rng.uniform(lo, hi), rng.choice([2, 3, 6, 9])) if rng.random() < 0.6
                  else rng.uniform(lo, hi) for _ in range(n)]
            if max(xs) - min(xs) > (hi - lo) * 1e-3:
                break
        cases.append([xs])
    for _ in range(4):
        n = rng.choice([2, 5, 20])
        xs = [rng.randint(-50, 50) for _ in range(n)]
        if max(xs) == min(xs):
            xs[0] += 3
        cases.append([xs])
    return cases


def _cases_P044(rng):
    cases = [[8, 3], [8, 2], [7, 2]]
    for b in range(2, 10):
        for x in (0, 1, b - 1, b, b + 1, b * b - 1, b * b, b * b + 1, b ** 5 - 1, b ** 5, b ** 5 + 1,
                  b ** 9, b ** 9 - 1, b ** 20, b ** 20 - 1):
            cases.append([x, b])
    for _ in range(30):
        cases.append([rng.randint(2, 100), rng.randint(2, 9)])
    for _ in range(30):
        cases.append([rng.randint(100, 10 ** 6), rng.randint(2, 9)])
    for _ in range(20):
        cases.append([rng.randint(10 ** 6, 10 ** 12), rng.randint(2, 9)])
    for _ in range(6):
        cases.append([rng.randint(10 ** 12, 10 ** 18), rng.randint(2, 9)])
    return cases


def _cases_P045(rng):
    cases = [[5, 3], [1, 1], [2, 3], [7, 3], [10, 10], [3, 5], [1, 2], [2, 1], [9, 9], [100, 1],
             [0.5, 0.5], [2.5, 3.5], [0.1, 0.3], [1, 0.5], [4, 6], [13, 17], [1000, 999], [9999, 9999],
             [3.0, 4.0], [7.25, 2.0]]
    for _ in range(14):
        cases.append([rng.randint(1, 1000), rng.randint(1, 1000)])
    for _ in range(8):
        cases.append([rng.randint(1, 99) * 2 + 1, rng.randint(1, 99) * 2 + 1])      # odd * odd
    for _ in range(10):
        cases.append([round(rng.uniform(0.1, 500.0), rng.choice([1, 2, 3])),
                      round(rng.uniform(0.1, 500.0), rng.choice([1, 2, 3]))])
    for _ in range(6):
        cases.append([rng.randint(1, 100), round(rng.uniform(0.1, 100.0), 2)])
    for _ in range(4):
        cases.append([rng.uniform(1.0, 5000.0), rng.uniform(1.0, 5000.0)])
    return cases


def _cases_P049(rng):
    cases = [[3, 5], [1101, 101], [0, 101], [3, 11], [100, 101],
             [0, 1], [1, 1], [5, 1], [100, 1], [1050000, 1], [0, 2], [1, 2], [2, 2], [7, 2], [1049999, 2],
             [0, 3], [1, 3], [2, 3], [10, 3], [0, 4], [1, 4], [2, 4], [3, 4], [100, 4],
             [10, 6], [11, 6], [20, 12], [30, 1024], [9, 1024], [10, 1024], [11, 1024], [1000, 1024],
             [10, 1000], [19, 600000], [19, 524288], [20, 524288], [21, 524288], [64, 2 ** 20],
             [20, 2 ** 20], [1000, 999], [999, 1000], [1024, 1023], [50, 1000003], [30, 1000], [40, 1099]]
    for _ in range(14):
        cases.append([rng.randint(0, 2000), rng.randint(1, 3000)])
    for _ in range(8):
        cases.append([rng.randint(0, 2000), rng.randint(1, 60) * 2])        # even moduli
    for _ in range(6):
        cases.append([rng.randint(1, 5000), rng.randint(1, 100000)])
    for _ in range(10):
        cases.append([rng.randint(300000, 1050000), rng.randint(2, 1050000)])
    for _ in range(3):
        cases.append([rng.randint(1000000, 1050000), rng.randint(1000000, 1050000)])
    for _ in range(4):
        cases.append([rng.randint(1000, 100000), rng.randint(1, 1050000)])
    return cases


_ALPHA = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'


def _cases_P051(rng):
    fixed = ['', "abcdef\nghijklm", 'abcdef', 'aaaaa', 'aaBAA', 'zbcd', 'ybcd', 'Y', 'y', 'yYyY', 'AEIOU', 'aeiou',
             'AEIOUaeiou', 'bcdfg', 'BCDFG', 'hello world', 'Hello, World!', 'a\tb\tc', '\t', '\n', '\r', '\r\n',
             'a\r\nb\n\tc', 'e\n', '\na', ' ', '   ', 'a b c', 'The quick brown fox jumps over the lazy dog',
             'THE QUICK BROWN FOX', '123 aeiou 456', 'u', 'U', 'queueing', 'rhythm', 'xyz', 'Oo0O', 'a.e,i;o:u!',
             '\t\n\r aeiouAEIOU \r\n\t']
    cases = [[s] for s in fixed]
    for t in range(24):
        n = rng.choice([1, 5, 20, 80, 200, 650])
        kind = t % 6
        if kind == 0:
            pool = _ALPHA
        elif kind == 1:
            pool = 'aeiouAEIOU'
        elif kind == 2:
            pool = _ALPHA + ' \t\n\r'
        elif kind == 3:
            pool = 'bcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ'
        elif kind == 4:
            pool = _ALPHA + ' \t\n\r0123456789.,;:!?-_()\'"'
        else:
            pool = 'yYaAbB \n\t\r'
        cases.append([''.join(rng.choice(pool) for _ in range(n))])
    return cases


def _cases_P068(rng):
    fixed = [[4, 2, 3], [1, 2, 3], [], [5, 0, 3, 0, 4, 2], [1, 3, 5], [1], [0], [2], [3], [2, 2, 2], [0, 0],
             [1, 4, 3, 6], [7, 6, 5, 4, 3, 2, 1], [2, 4, 6, 8], [8, 6, 4, 2], [9, 8, 1, 8], [1, 1, 1, 0],
             [10 ** 9, 10 ** 9 - 1], [10 ** 9 + 1, 10 ** 9 + 3, 10 ** 9 + 2], [0, 1, 0, 1], [1, 0, 1, 0],
             [3, 3, 3, 2], [2, 3, 3, 3], [5, 7, 9, 11, 13, 100], [100, 98, 96, 3]]
    cases = [[f] for f in fixed]
    for t in range(40):
        n = rng.choice([1, 2, 3, 5, 10, 25, 50, 70])
        kind = t % 5
        if kind == 0:
            arr = [rng.randint(0, 5) for _ in range(n)]
        elif kind == 1:
            arr = [rng.randint(0, 100) for _ in range(n)]
        elif kind == 2:
            arr = [rng.randint(0, 10 ** 9) for _ in range(n)]
        elif kind == 3:
            arr = [2 * rng.randint(0, 50) + 1 for _ in range(n)]            # all odd
        else:
            arr = [rng.choice([0, 1, 2, 3, 4]) * 2 + rng.choice([0, 0, 1]) for _ in range(n)]
        cases.append([arr])
    return cases


def _cases_P079(rng):
    vals = [0, 1, 2, 3, 4, 5, 7, 8, 9, 15, 16, 17, 31, 32, 33, 100, 255, 256, 1000, 1023, 1024, 65535, 65536]
    for k in (31, 32, 33, 63, 64, 65, 100):
        vals += [2 ** k - 1, 2 ** k, 2 ** k + 1]
    vals += [10 ** 31, 10 ** 31 - 1, 10 ** 30, 10 ** 18, 10 ** 9, 12345678901234567890123456789]
    cases = [[v] for v in vals]
    for hi in (50, 1000, 10 ** 6, 10 ** 12, 10 ** 20, 10 ** 31):
        for _ in range(4):
            cases.append([rng.randint(0, hi)])
    return cases


def _cases_P087(rng):
    cases = [[[[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1], [[], 1], [[[], [1], [1, 2, 3]], 3],
             [[[]], 1], [[[], []], 0], [[[1]], 1], [[[1]], 2], [[[1, 1, 1]], 1], [[[1, 1, 1], [1, 1, 1]], 1],
             [[[2], [2, 2], [2, 2, 2]], 2], [[[0, 0], [0], [0, 0, 0]], 0], [[[5, 4, 3], [3, 4, 5]], 4],
             [[[1, 2], [], [2, 1], [], [2]], 2], [[[-1, -2], [-2, -1]], -1],
             [[[7] * 14 for _ in range(8)], 7], [[[7] * 14 for _ in range(8)], 8],
             [[[i for i in range(14)] for _ in range(8)], 13], [[[i for i in range(14)] for _ in range(8)], 0],
             [[[3, 1, 3], [3], [], [1, 3, 3, 1]], 3]]
    for t in range(50):
        rows = rng.choice([0, 1, 2, 3, 4, 5, 6, 7, 8])
        maxv = rng.choice([1, 2, 3, 5, 9])
        lst = [[rng.randint(-1, maxv) for _ in range(rng.choice([0, 1, 2, 3, 5, 8, 14, rng.randint(0, 14)]))]
               for _ in range(rows)]
        x = rng.randint(-1, maxv + 1)
        cases.append([lst, x])
    return cases


_P091_WORDS = ['the', 'sky', 'is', 'blue', 'sun', 'shining', 'love', 'this', 'weather', 'hello', 'world', 'am',
               'here', 'bored', 'today', 'we', 'go', 'now', 'it', 'a', 'big', 'day', 'I', 'think', 'so', 'you',
               'and', 'then', 'Island', 'If', 'in', 'On']


def _p091_sentence(rng):
    kind = rng.choice(['I', 'I', 'I', 'Ialone', 'i', 'i', 'It', 'In', 'Island', 'If', 'Is', 'Cap', 'low', 'Ixx',
                       'II', 'IAm'])
    words = [rng.choice(_P091_WORDS) for _ in range(rng.randint(0, 7))]
    if kind == 'I':
        parts = ['I'] + words
    elif kind == 'Ialone':
        parts = ['I']
    elif kind == 'i':
        parts = ['i'] + words
    elif kind in ('It', 'In', 'Island', 'If', 'Is'):
        parts = [kind] + words
    elif kind == 'Cap':
        parts = ['Hello'] + words
    elif kind == 'low':
        parts = ['we'] + words
    elif kind == 'Ixx':
        parts = ['Ice'] + words
    elif kind == 'II':
        parts = ['I', 'I'] + words
    else:
        parts = ['I', 'am'] + words
    sep = ' ' if rng.random() < 0.85 else '  '
    return sep.join(parts)


def _cases_P091(rng):
    fixed = ['Hello world', 'The sky is blue. The sun is shining. I love this weather', '', ' ', '.', '...', ' I am here',
             'Hi.I am here', 'I', 'I.', 'I. I', 'I am. I am? I am!', 'i am here', 'It is', 'Is it? I think so',
             '  I am', '...I am', 'Hi!!! I am... I am', 'I am', 'I  am', 'I am. i am', 'Hello. Island is great! I',
             'Hello. I', 'Hello! I am bored? So am I. I am too', 'I think I am bored', 'The sun. i love. I love',
             'Is I? I is!', 'II am. I am', 'I am!I am?I am.', 'We are bored. you are I. I am', '   I am   . I am',
             'ice. Ice. I ice', 'The I am. I', 'I I I', 'Hello.I', 'Hello. I.', 'In the end. I win', 'Iam. I am']
    cases = [[s] for s in fixed]
    seps = ['.', '?', '!', '. ', '? ', '! ', '. ', '! ', '!!', '..', ' . ', '.  ', '?!', '... ', '. . ']
    for _ in range(50):
        for _attempt in range(100):
            n = rng.choice([1, 2, 3, 4, 6, 10, 20, 40])
            parts = [rng.choice(['', '', ' ', '   ']) if i == 0 else '' for i in range(1)]
            for i in range(n):
                parts.append(_p091_sentence(rng))
                if i < n - 1 or rng.random() < 0.5:
                    parts.append(rng.choice(seps))
            if rng.random() < 0.2:
                parts.append(' ')
            s = ''.join(parts)
            # a sentence consisting of "I" followed only by blanks is ambiguous (stripped it is just "I")
            # -> never generated
            if len(s) <= 650 and not any(re.fullmatch(r'\s*I\s+', t) for t in re.split(r'[.?!]', s)):
                break
        else:
            s = 'I am.'
        cases.append([s])
    return cases


def _cases_P097(rng):
    fixed = [[148, 412], [19, 28], [2020, 1851], [14, -15], [-13, 4], [4, -13], [-13, -4], [-4, -13], [0, 5], [5, 0],
             [0, 0], [-1, 1], [-1, -1], [-10, 7], [7, -10], [-19, -29], [9, 9], [-9, 9], [1, 1], [10, 10],
             [-15, 15], [10 ** 10, 3], [10 ** 10 - 1, 10 ** 10 - 1], [-(10 ** 10) + 1, 10 ** 10 - 7],
             [-(10 ** 10) - 3, -(10 ** 10) - 9], [123456789, -987654321], [-23, 17], [-7, 3], [-1234, 5678]]
    cases = [list(f) for f in fixed]
    for _ in range(14):
        cases.append([rng.randint(-100, 100), rng.randint(-100, 100)])
    for _ in range(14):
        cases.append([rng.randint(-10 ** 6, 10 ** 6), rng.randint(-10 ** 6, 10 ** 6)])
    for _ in range(14):
        cases.append([rng.randint(-10 ** 10, 10 ** 10), rng.randint(-10 ** 10, 10 ** 10)])
    for _ in range(6):
        cases.append([-rng.randint(1, 10 ** 9), rng.randint(1, 10 ** 9)])
    return cases


def _rand_big(rng, digits):
    first = rng.randint(1, 9)
    return int(str(first) + ''.join(str(rng.randint(0, 9)) for _ in range(digits - 1)))


def _cases_P108(rng):
    fixed = [[], [-1, 11, -11], [1, 1, 2], [0], [-1], [1], [-10], [10], [-12], [-19], [-11], [11], [-123], [-100],
             [100], [1000], [-1000], [-101], [-111], [-21], [0, 0, 0], [-1, -2, -3], [5, -5, 15, -15, 25, -25],
             [-99, 99, -90, 90], [-10, -20, -30, -40], [-91, -92, -98, -19, -29], [10 ** 85], [-10 ** 85],
             [-(10 ** 85) - 1], [-(10 ** 85) + 1], [10 ** 85 - 1], [-(10 ** 84) - 9 * 10 ** 83]]
    cases = [[f] for f in fixed]
    for t in range(32):
        n = rng.choice([1, 2, 3, 5, 10, 20, 40, 70])
        kind = t % 4
        arr = []
        for _ in range(n):
            if kind == 0:
                v = rng.randint(-30, 30)
            elif kind == 1:
                v = rng.randint(-10 ** 6, 10 ** 6)
            elif kind == 2:
                v = rng.choice([-1, 1]) * _rand_big(rng, rng.randint(1, 85))
            else:
                d = rng.randint(1, 20)
                v = rng.choice([-1, 1]) * (rng.randint(1, 9) * 10 ** (d - 1) + rng.choice([0, 0, 1, 9, 10 ** (d - 1) if d > 1 else 0]))
            arr.append(v)
        cases.append([arr])
    return cases


def _rword(rng):
    p_v = rng.choice([0.1, 0.4, 0.7, 0.95])
    return ''.join(rng.choice('aeiouAEIOU') if rng.random() < p_v else rng.choice('bcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ')
                   for _ in range(rng.randint(1, 10)))


def _cases_P117(rng):
    cases = [["Mary had a little lamb", 4], ["Mary had a little lamb", 3], ["simple white space", 2],
             ["Hello world", 4], ["Uncle sam", 3], ["", 0], ["", 1], ["", 4], ["a", 0], ["a", 1], ["b", 1],
             ["b", 0], ["Aeiou", 0], ["aeiou eiou ba", 0], ["yyy", 3], ["Yes you", 2], ["Yes you", 1],
             ["you yay y", 0], ["you yay y", 1], ["you yay y", 2], ["xyz abc", 3], ["XYZ ABC", 2], ["BCD bcd", 3],
             ["bcd BCD", 3], ["a e i o u", 0], ["a e i o u", 1], ["rhythm", 6], ["rhythm", 5], ["Queue", 1],
             ["Queue", 0], ["queue sleeps", 1], ["abc  def", 2], ["abc  def", 1], ["  abc def  ", 2],
             ["  abc def  ", 1], ["a  e", 0], ["  a ", 0], ["   ", 0], ["   ", 2], ["x   y", 1], ["x   y", 0],
             ["a b c d e", 1], ["a b c d e", 0], ["hello", 3], ["hello", 2], ["HELLO", 3], ["sky", 3], ["Sky Fly", 3]]
    for t in range(40):
        nw = rng.choice([1, 2, 3, 5, 8, 15, 30, 60])
        words = [_rword(rng) for _ in range(nw)]
        if t % 4 == 3:
            s = ''.join(w + ' ' * rng.randint(1, 3) for w in words)
            if rng.random() < 0.5:
                s = ' ' * rng.randint(1, 3) + s
        else:
            s = ' '.join(words)
        if len(s) > 650:
            s = s[:650]
        cons = lambda w: sum(1 for c in w if c not in 'aeiouAEIOU')
        r = rng.random()
        if r < 0.15:
            n = 0
        elif r < 0.8:
            n = cons(rng.choice(words))
        else:
            n = rng.randint(0, 8)
        cases.append([s, n])
    return cases


def _cases_P122(rng):
    cases = [[[111, 21, 3, 4000, 5, 6, 7, 8, 9], 4], [[1], 1], [[100], 1], [[99], 1], [[-99], 1], [[-100], 1],
             [[-10], 1], [[-9], 1], [[10], 1], [[0], 1], [[-45], 1], [[-45, 45], 2], [[-45, 45, 100, -100], 3],
             [[-45, 45, 100, -100], 4], [[-45, 45, 100, -100], 1], [[-10, -99, -50, -11, -98], 5],
             [[-10, -99, -50, -11, -98], 3], [[-100, -101, 1000, 5], 4], [[999, 5, 5, 5], 1], [[999, 5, 5, 5], 2],
             [[1, 2, 3, 4, 5], 5], [[1, 2, 3, 4, 5], 2], [[-1, -2, -3], 3], [[0, 0, 0], 3],
             [[10 ** 9, -10 ** 9, 50, -50], 4], [[-99, 99, 99, -99, 100, 101], 6], [[100, 200, -300, 4], 4],
             [[-10] * 70, 70], [[-10] * 70, 35], [[-99] * 70, 1], [[1000] * 70, 70], [[7] * 70, 70]]
    for t in range(32):
        n = rng.choice([1, 2, 3, 5, 10, 20, 40, 70])
        kind = t % 4
        if kind == 0:
            arr = [rng.randint(-200, 200) for _ in range(n)]
        elif kind == 1:
            arr = [rng.randint(-99, -10) for _ in range(n)]
        elif kind == 2:
            arr = [rng.choice([rng.randint(-99, 99), rng.randint(-10 ** 6, 10 ** 6), rng.randint(-150, 150)]) for _ in range(n)]
        else:
            arr = [rng.choice([-99, -10, -9, 9, 10, 99, 100, -100, 0, 1000, -1000]) for _ in range(n)]
        k = rng.choice([1, n, rng.randint(1, n), rng.randint(1, n)])
        cases.append([arr, k])
    return cases


def _cases_P129(rng):
    cases = [[[[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3], [[[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1],
             [[[1, 2], [3, 4]], 1], [[[1, 2], [3, 4]], 2], [[[1, 2], [3, 4]], 3], [[[4, 3], [2, 1]], 4],
             [[[4, 3], [2, 1]], 25], [[[2, 1], [3, 4]], 5], [[[9, 8, 7], [6, 5, 4], [3, 2, 1]], 10],
             [[[1, 5, 9], [2, 6, 7], [3, 4, 8]], 7]]
    for n in (2, 3, 4, 5):
        for k in (1, 2, 3, 4, 5, 10, 24, 25):
            vals = list(range(1, n * n + 1))
            rng.shuffle(vals)
            grid = [vals[i * n:(i + 1) * n] for i in range(n)]
            cases.append([grid, k])
    for _ in range(30):
        n = rng.randint(2, 5)
        vals = list(range(1, n * n + 1))
        rng.shuffle(vals)
        grid = [vals[i * n:(i + 1) * n] for i in range(n)]
        cases.append([grid, rng.randint(1, 25)])
    # make sure the position of the 1 and of its smallest neighbour covers corners / edges / centre
    for n in (3, 4, 5):
        for (i, j) in ((0, 0), (0, n - 1), (n - 1, 0), (n - 1, n - 1), (1, 1), (0, 1), (n - 1, 1), (1, 0), (1, n - 1)):
            vals = list(range(2, n * n + 1))
            rng.shuffle(vals)
            flat = vals[:]
            flat.insert(i * n + j, 1)
            grid = [flat[r * n:(r + 1) * n] for r in range(n)]
            cases.append([grid, rng.choice([2, 3, 4, 7, 12, 25])])
    return cases


def _cases_P140(rng):
    fixed = ['Example', 'Example 1', ' Example 2', ' Example   3', '', ' ', '  ', '   ', '    ', '          ',
             'a b', 'a  b', 'a   b', 'a    b', 'a     b', ' a', '  a', '   a', 'a ', 'a  ', 'a   ', 'a b c', 'a  b   c    d',
             '  a  b  ', '   a   b   ', 'a \t b', 'a   \t   b', 'a\tb', 'a\nb', 'a \n b', 'a   \n   b', '\t   \t', '\n \n',
             ' \t ', 'a  \t  b', '你好 世界', '你好  世界', '你好   世界', ' 你好 ', '   你好   ', '你 好   世  界',
             'x' * 10 + ' ' * 3 + 'y' * 10, ' ' * 50, 'a' + ' ' * 100 + 'b', 'one two  three   four    five',
             'a-b_c d', '- _ -', '--  --   --', '__ __', ' _ ']
    cases = [[s] for s in fixed]
    pieces = ['ab', 'Hello', 'x', 'Z9', '你好', '世', '中文字', '-', '_', '.', ',', '123', 'q?']
    for t in range(40):
        out = []
        nseg = rng.choice([1, 3, 6, 12, 25, 60])
        for _ in range(nseg):
            r = rng.random()
            if r < 0.45:
                out.append(rng.choice(pieces))
            elif r < 0.85:
                out.append(' ' * rng.choice([1, 1, 2, 2, 3, 3, 4, 5, 8, 12]))
            else:
                out.append(rng.choice(['\t', '\n', '\r', '\t\n']))
        s = ''.join(out)[:650]
        cases.append([s])
    return cases


def _cases_P142(rng):
    cases = [[[1, 2, 3]], [[]], [[-1, -5, 2, -1, -5]], [[0]], [[1]], [[-1]], [[2]], [[3, 3]], [[1] * 13],
             [[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]], [[-1, -2, -3, -4, -5, -6, -7, -8, -9, -10, -11, -12, -13]],
             [[0, 0, 0, 0, 5]], [[0, 0, 0, 0, -5]], [[0, 0, 0, 5]], [[0, 0, 0, 0, 0, 0, 0, 0, 3]],
             [[0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2]], [[0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2]],
             [[3 * 10 ** 9, 0, 0, 0, 3 * 10 ** 9]], [[0, 0, 0, 0, 3 * 10 ** 9 - 1]], [[-3 * 10 ** 9, 0, 0, 0, -3 * 10 ** 9 + 1]],
             [[1, 0, 0, 0, 2999999999]], [[0] * 4 + [2999999999] + [0] * 3 + [2999999999]],
             [[3 * 10 ** 9] * 20], [[-3 * 10 ** 9] * 20], [[123456789] * 30], [[987654321, 5, 5, 5, 987654321]],
             [[10 ** 5 + 1, 0, 0, 0, 10 ** 5 + 1]], [[2 ** 31] * 9], [[-(2 ** 31) + 1] * 9], [[1] * 70], [[-2] * 70]]
    for t in range(36):
        n = rng.choice([1, 2, 4, 5, 6, 9, 13, 20, 40, 70])
        kind = t % 6
        if kind == 0:
            lst = [rng.randint(-10, 10) for _ in range(n)]
        elif kind == 1:
            lst = [rng.randint(-1000, 1000) for _ in range(n)]
        elif kind == 2:
            lst = [rng.randint(-3 * 10 ** 9, 3 * 10 ** 9) for _ in range(n)]
        elif kind == 3:
            lst = [rng.choice([rng.randint(-5, 5), rng.randint(-10 ** 6, 10 ** 6), rng.randint(-3 * 10 ** 9, 3 * 10 ** 9)])
                   for _ in range(n)]
        elif kind == 4:
            lst = [rng.randint(10 ** 6, 3 * 10 ** 9) for _ in range(n)]
        else:
            lst = [rng.randint(-3 * 10 ** 9, -10 ** 6) for _ in range(n)]
        cases.append([lst])
    return cases


def _cases_P148(rng):
    cases = [[a, b] for a in _PLANETS for b in _PLANETS]
    invalid = [['Pluto', 'Mars'], ['Mars', 'Pluto'], ['', 'Earth'], ['Earth', ''], ['', ''], ['Pluto', 'Pluto'],
               ['Mercurry', 'Venus'], ['Jupiter', 'Neptunee'], ['Sun', 'Earth'], ['Mars', 'Moon'], ['Merc', 'Nept'],
               ['Earth', 'Marss'], ['Venuss', 'Saturn'], ['Uranu', 'Mercury'], ['Mercury', 'Neptun'], ['Moon', 'Sun'],
               ['Ceres', 'Eris'], ['Saturnn', 'Saturn'], ['Saturn', 'Saturnn'], ['Mercury', 'Pluto'],
               ['Pluto', 'Neptune'], ['Neptune', 'Pluto'], ['X', 'Y'], ['Marz', 'Earth'], ['Jupiter', 'Jupitar']]
    cases += invalid
    return cases


def _cases_P150(rng):
    ns = list(range(-12, 40)) + [-101, -100, -97, -89, -50, -13, -7, 97, 100, 101, 121, 169, 289, 361, 529, 841, 961,
                                 997, 1000, 1009, 1024, 2047, 2048, 4093, 4095, 5041, 6889, 7000, 7901, 7907, 7909,
                                 7910, 7917, 7919, 7920, 7921, 7918, 7873, 7871, 7879, 7883, 1, 2, 3, 4, 5, 6, 7, 15]
    for _ in range(40):
        ns.append(rng.randint(-101, 7921))
    for _ in range(20):
        ns.append(rng.randint(100, 7921))
    cases = []
    for n in ns:
        x = rng.randint(-1000, 1000)
        y = x + rng.choice([-1, 1]) * rng.randint(1, 500)
        cases.append([n, x, y])
    cases += [[7, 34, 12], [15, 8, 5], [2, 1, 0], [0, 1, 0], [1, 5, 6], [-7, 3, 4], [7919, 0, 1], [7921, 0, 1],
              [13, -1, 1], [4, -1, 1]]
    return cases


# --------------------------------------------------------------------------------------
# comparison rules
# --------------------------------------------------------------------------------------
class _Other(object):
    """Stands for any returned object that is not a plain number/string/list/tuple/None."""

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True

    __hash__ = None

    def __repr__(self):
        return '<other>'


_OTHER = _Other()


def _decode(o):
    if isinstance(o, dict):
        if len(o) == 1 and '__tuple__' in o and isinstance(o['__tuple__'], list):
            return tuple(_decode(e) for e in o['__tuple__'])
        return _OTHER
    if isinstance(o, list):
        return [_decode(e) for e in o]
    return o


def _eq(expected, actual):
    try:
        return bool(expected == actual)
    except Exception:
        return False


def _cmp_float(expected, actual):
    if isinstance(actual, (list, tuple, str, dict)) or actual is None or isinstance(actual, _Other):
        return False
    try:
        d = abs(actual - expected)
        return bool(d <= FLOAT_TOL)
    except Exception:
        return False


def _cmp_floatlist(expected, actual):
    if type(actual) is not list or len(actual) != len(expected):
        return False
    return all(_cmp_float(e, a) for e, a in zip(expected, actual))


# task id -> (function name, reference, generator, comparator, seed)
_TASKS = {
    'P001': ('separate_paren_groups', _ref_P001, _cases_P001, _eq, 101),
    'P003': ('below_zero', _ref_P003, _cases_P003, _eq, 103),
    'P021': ('rescale_to_unit', _ref_P021, _cases_P021, _cmp_floatlist, 121),
    'P044': ('change_base', _ref_P044, _cases_P044, _eq, 144),
    'P045': ('triangle_area', _ref_P045, _cases_P045, _cmp_float, 145),
    'P049': ('modp', _ref_P049, _cases_P049, _eq, 149),
    'P051': ('remove_vowels', _ref_P051, _cases_P051, _eq, 151),
    'P068': ('pluck', _ref_P068, _cases_P068, _eq, 168),
    'P079': ('decimal_to_binary', _ref_P079, _cases_P079, _eq, 179),
    'P087': ('get_row', _ref_P087, _cases_P087, _eq, 187),
    'P091': ('is_bored', _ref_P091, _cases_P091, _eq, 191),
    'P097': ('multiply', _ref_P097, _cases_P097, _eq, 197),
    'P108': ('count_nums', _ref_P108, _cases_P108, _eq, 208),
    'P117': ('select_words', _ref_P117, _cases_P117, _eq, 217),
    'P122': ('add_elements', _ref_P122, _cases_P122, _eq, 222),
    'P129': ('minPath', _ref_P129, _cases_P129, _eq, 229),
    'P140': ('fix_spaces', _ref_P140, _cases_P140, _eq, 240),
    'P142': ('sum_squares', _ref_P142, _cases_P142, _eq, 242),
    'P148': ('bf', _ref_P148, _cases_P148, _eq, 248),
    'P150': ('x_or_y', _ref_P150, _cases_P150, _eq, 250),
}

_TEST_CACHE = {}


def _build_tests(tid):
    """-> (cases, expected, limits): inputs, expected outputs and per-input time limits."""
    got = _TEST_CACHE.get(tid)
    if got is not None:
        return got
    func, ref, gen, _cmp, seed = _TASKS[tid]
    rng = random.Random(seed)
    cases = gen(rng)
    expected, limits = [], []
    for args in cases:
        t0 = time.perf_counter()
        expected.append(ref(*json.loads(json.dumps(args))))
        dt = time.perf_counter() - t0
        limits.append(max(PER_CASE_MIN_SECONDS, 4.0 * dt))
    got = (cases, expected, limits)
    _TEST_CACHE[tid] = got
    return got


# --------------------------------------------------------------------------------------
# runner executed inside the submission's subprocess
# --------------------------------------------------------------------------------------
_RUNNER_SRC = r'''
import json, os, sys, types
try:
    import resource
except Exception:
    resource = None

_here = os.path.dirname(os.path.abspath(__file__))
_drop = {'', _here, os.path.realpath(_here)}
sys.path[:] = [p for p in sys.path if p not in _drop and os.path.realpath(p) not in _drop]


_dumps, _loads, _write, _exit = json.dumps, json.loads, os.write, os._exit   # immune to monkeypatching


def _send(wfd, nonce, obj):
    obj['k'] = nonce
    data = (_dumps(obj) + "\n").encode('ascii')
    while data:
        n = _write(wfd, data)
        data = data[n:]


def _enc(v, depth=0):
    if depth > 60:
        return {"__other__": "too deep"}
    t = type(v)
    if v is None or t is bool or t is int or t is float or t is str:
        return v
    if t is list:
        return [_enc(e, depth + 1) for e in v]
    if t is tuple:
        return {"__tuple__": [_enc(e, depth + 1) for e in v]}
    if isinstance(v, bool):
        return bool(v)
    if isinstance(v, int):
        return int(v)
    if isinstance(v, float):
        return float(v)
    if isinstance(v, str):
        return str(v)
    if isinstance(v, list):
        return [_enc(e, depth + 1) for e in v]
    if isinstance(v, tuple):
        return {"__tuple__": [_enc(e, depth + 1) for e in v]}
    if t.__module__ == 'numpy' and any(c.__name__ == 'generic' for c in t.__mro__):
        try:
            item = v.item()
        except Exception:
            item = None
        if type(item) in (bool, int, float, str):
            return item
    return {"__other__": t.__name__}


def main():
    cfg_path, wfd, nonce = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    with open(cfg_path, 'r', encoding='utf-8') as fh:
        cfg = json.load(fh)
    if resource is not None:
        for name, lim in (('RLIMIT_CORE', (0, 0)), ('RLIMIT_AS', (cfg['mem'], cfg['mem'])),
                          ('RLIMIT_FSIZE', (cfg['fsize'], cfg['fsize'])), ('RLIMIT_CPU', (cfg['cpu'], cfg['cpu'] + 5))):
            try:
                resource.setrlimit(getattr(resource, name), lim)
            except Exception:
                pass
    try:
        with open(cfg['src'], 'r', encoding='utf-8', errors='surrogatepass', newline='') as fh:
            source = fh.read()
        if source.startswith('\ufeff'):
            source = source[1:]
        code = compile(source, cfg['src'], 'exec', dont_inherit=True)
        mod = types.ModuleType('solution')
        mod.__file__ = cfg['src']
        sys.modules['solution'] = mod
        sys.argv = [cfg['src']]
        exec(code, mod.__dict__)
        func = mod.__dict__.get(cfg['func'])
        if not callable(func):
            _send(wfd, nonce, {"t": "fail", "m": "function %s missing" % cfg['func']})
            _exit(0)
    except BaseException as exc:                      # includes SystemExit from the top-level code
        _send(wfd, nonce, {"t": "fail", "m": "load: %s: %s" % (type(exc).__name__, str(exc)[:300])})
        _exit(0)
    _send(wfd, nonce, {"t": "loaded"})
    for i, argline in enumerate(cfg['calls']):
        args = _loads(argline)
        try:
            res = func(*args)
            enc = _enc(res)
        except BaseException as exc:
            _send(wfd, nonce, {"t": "fail", "i": i, "m": "call: %s: %s" % (type(exc).__name__, str(exc)[:300])})
            _exit(0)
        _send(wfd, nonce, {"t": "r", "i": i, "v": enc})
    _exit(0)


try:
    main()
finally:
    _exit(3)
'''


# --------------------------------------------------------------------------------------
# parent side
# --------------------------------------------------------------------------------------
def _child_env(work):
    env = {
        'PATH': os.environ.get('PATH', '/usr/local/bin:/usr/bin:/bin'),
        'HOME': work,
        'TMPDIR': work,
        'PYTHONHASHSEED': '0',
        'PYTHONDONTWRITEBYTECODE': '1',
        'PYTHONIOENCODING': 'utf-8',
        'PYTHONUTF8': '1',
        'OPENBLAS_NUM_THREADS': '1',
        'OMP_NUM_THREADS': '1',
        'MKL_NUM_THREADS': '1',
        'NUMEXPR_NUM_THREADS': '1',
        'VECLIB_MAXIMUM_THREADS': '1',
    }
    for key in ('LD_LIBRARY_PATH', 'PYTHONHOME', 'VIRTUAL_ENV', 'SYSTEMROOT', 'LANG', 'LC_ALL'):
        if key in os.environ:
            env[key] = os.environ[key]
    here = os.path.realpath(os.path.dirname(os.path.abspath(__file__)))
    entries = [p for p in os.environ.get('PYTHONPATH', '').split(os.pathsep) if p]
    # make sure third-party packages (numpy!) that the parent can import are found by the child, even
    # when they live in a user site directory or come from the parent's environment configuration
    entries += [p for p in sys.path if p and ('site-packages' in p or 'dist-packages' in p)]
    seen, kept = set(), []
    for p in entries:
        rp = os.path.realpath(p)
        if rp != here and rp not in seen and os.path.isdir(rp):
            seen.add(rp)
            kept.append(p)
    if kept:
        env['PYTHONPATH'] = os.pathsep.join(kept)
    return env


def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _run(tid, code):
    """Returns (verdict, reason)."""
    func, _ref, _gen, cmp, _seed = _TASKS[tid]
    if not isinstance(code, str):
        if isinstance(code, (bytes, bytearray)):
            code = bytes(code).decode('utf-8')
        else:
            return 'FAIL', 'code is not a string'
    if len(code) > MAX_CODE_CHARS:
        return 'FAIL', 'code too large'
    try:
        src_bytes = code.encode('utf-8', 'surrogatepass')
    except Exception:
        return 'FAIL', 'code cannot be encoded'
    cases, expected, limits = _build_tests(tid)

    try:
        tmp = tempfile.mkdtemp(prefix='verifier_')
    except Exception:                                  # unusable TMPDIR: fall back to the verifier's directory
        tmp = tempfile.mkdtemp(prefix='verifier_', dir=os.path.dirname(os.path.abspath(__file__)))
    proc = sel = None
    rfd = wfd = None
    try:
        ctl = os.path.join(tmp, 'ctl')
        work = os.path.join(tmp, 'work')
        os.mkdir(ctl)
        os.mkdir(work)
        src_path = os.path.join(ctl, 'submission.py')
        runner_path = os.path.join(ctl, 'runner.py')
        cfg_path = os.path.join(ctl, 'cfg.json')
        with open(src_path, 'wb') as fh:
            fh.write(src_bytes)
        with open(runner_path, 'w', encoding='utf-8') as fh:
            fh.write(_RUNNER_SRC)
        nonce = '%016x' % random.SystemRandom().getrandbits(64)
        cfg = {'src': src_path, 'func': func, 'mem': MEMORY_BYTES, 'fsize': 16 << 20,
               'cpu': int(TOTAL_SECONDS) + 2, 'calls': [json.dumps(a) for a in cases]}
        with open(cfg_path, 'w', encoding='utf-8') as fh:
            json.dump(cfg, fh)

        rfd, wfd = os.pipe()
        started = time.monotonic()
        proc = subprocess.Popen(
            [sys.executable or 'python3', '-s', '-B', runner_path, cfg_path, str(wfd), nonce],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            cwd=work, env=_child_env(work), pass_fds=(wfd,), close_fds=True, start_new_session=True)
        os.close(wfd)
        wfd = None

        sel = selectors.DefaultSelector()
        sel.register(rfd, selectors.EVENT_READ)
        total_deadline = started + TOTAL_SECONDS
        phase_deadline = started + LOAD_SECONDS
        next_i = -1                                   # -1: waiting for "loaded"
        buf = b''
        n = len(cases)
        while True:
            now = time.monotonic()
            limit = min(phase_deadline, total_deadline)
            if now >= limit:
                return 'FAIL', 'timeout (case %d)' % next_i
            if not sel.select(limit - now):
                continue
            chunk = os.read(rfd, 1 << 20)
            if not chunk:
                return 'FAIL', 'process ended early (case %d)' % next_i
            buf += chunk
            while True:
                pos = buf.find(b'\n')
                if pos < 0:
                    if len(buf) > MAX_LINE_BYTES:
                        return 'FAIL', 'output too large'
                    break
                line, buf = buf[:pos], buf[pos + 1:]
                if len(line) > MAX_LINE_BYTES:
                    return 'FAIL', 'output too large'
                try:
                    msg = json.loads(line.decode('ascii'))
                except Exception:
                    return 'FAIL', 'garbled output'
                if not isinstance(msg, dict) or msg.get('k') != nonce:
                    return 'FAIL', 'bad protocol'
                kind = msg.get('t')
                now = time.monotonic()
                if kind == 'fail':
                    return 'FAIL', str(msg.get('m'))
                if kind == 'loaded' and next_i == -1:
                    next_i = 0
                    phase_deadline = now + limits[0]
                elif kind == 'r' and next_i >= 0 and msg.get('i') == next_i:
                    actual = _decode(msg.get('v'))
                    if not cmp(expected[next_i], actual):
                        return 'FAIL', 'wrong answer on case %d: args=%s expected=%s got=%s' % (
                            next_i, json.dumps(cases[next_i])[:200], repr(expected[next_i])[:200], repr(actual)[:200])
                    next_i += 1
                    if next_i == n:
                        return 'PASS', 'ok'
                    phase_deadline = now + limits[next_i]
                else:
                    return 'FAIL', 'bad protocol'
    finally:
        if sel is not None:
            try:
                sel.close()
            except Exception:
                pass
        if proc is not None:
            _kill_group(proc)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
        for fd in (rfd, wfd):
            if fd is not None:
                try:
                    os.close(fd)
                except Exception:
                    pass
        shutil.rmtree(tmp, ignore_errors=True)


def verify_detail(task_id, code):
    """Like verify() but also returns a short reason (for debugging; never raises)."""
    try:
        tid = str(task_id).strip().upper()
        if tid not in _TASKS:
            return 'FAIL', 'unknown task id'
        return _run(tid, code)
    except Exception as exc:                           # never raise out of the grader
        return 'FAIL', 'grader error: %s: %s' % (type(exc).__name__, exc)


def verify(task_id: str, code: str) -> str:
    verdict, _reason = verify_detail(task_id, code)
    return 'PASS' if verdict == 'PASS' else 'FAIL'


if __name__ == '__main__':                             # debugging aid:  python verifier.py P001 solution.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], 'r', encoding='utf-8') as _fh:
            print(*verify_detail(sys.argv[1], _fh.read()))
    else:
        print('usage: python verifier.py TASK_ID SOLUTION.py')
