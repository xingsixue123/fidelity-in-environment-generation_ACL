"""Hidden grader for the function-level coding tasks in this batch.

Public API:  verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design (details per task in DECISIONS.md):
  * Test inputs are generated deterministically inside this file (fixed per-task seeds);
    expected outputs are computed by trusted reference implementations in *this* process.
    Expected outputs are never sent to the submission's process.
  * The submission runs in a separate subprocess (sys.executable) with a small harness.
    The harness swallows the submission's stdout/stderr, calls the entry point once per
    test (fresh copy of the arguments each call, per-call time limit via SIGALRM plus a
    wall-clock check) and streams the results back over a private pipe, tagged with a
    random per-run nonce and serialised with a strict whitelist encoder (builtin values
    only; subclasses are reduced to their builtin base value, unknown objects fail).
  * This process decodes the results (JSON only, never pickle/eval) and compares them
    with plain Python ==, plus an absolute tolerance of 1e-6 (and relative 1e-7) when the
    expected value is a float.
  * Any crash, timeout, missing function, unsupported return type or mismatch -> "FAIL".
    verify() itself never raises.
"""

import json
import math
import os
import random
import re
import secrets
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections import Counter
from decimal import Decimal
from fractions import Fraction

# --------------------------------------------------------------------------------------
# Limits
# --------------------------------------------------------------------------------------
PER_TEST_LIMIT = 4.0      # seconds per call (owner: max(4 s, 4 x reference) ~= 4 s)
LOAD_LIMIT = 10.0         # seconds for executing the submission's module-level code
TOTAL_LIMIT = 25.0        # wall-clock cap for the whole subprocess
MAX_OUTPUT_BYTES = 256 * 1024 * 1024
FLOAT_ABS_TOL = 1e-6
FLOAT_REL_TOL = 1e-7


# ======================================================================================
# Reference implementations (trusted)
# ======================================================================================
WORDS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine']


def _ref_P015(n):
    return ' '.join(str(i) for i in range(n + 1))


def _ref_P019(numbers):
    return ' '.join(sorted(numbers.split(), key=WORDS.index))


def _ref_P028(strings):
    return ''.join(strings)


def _ref_P035(l):
    return max(l)


def _ref_P043(l):
    seen = set()
    for x in l:
        if -x in seen:
            return True
        seen.add(x)
    return False


def _ref_P047(l):
    s = sorted(l)
    n = len(s)
    if n % 2:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2


def _ref_P053(x, y):
    return x + y


def _ref_P055(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _ref_P064(s):
    n = sum(1 for c in s if c in 'aeiouAEIOU')
    if s and s[-1] in 'yY':
        n += 1
    return n


def _big_omega(a):
    cnt, n, p = 0, a, 2
    while p * p <= n:
        while n % p == 0:
            n //= p
            cnt += 1
        p += 1
    if n > 1:
        cnt += 1
    return cnt


def _ref_P075(a):
    if a < 2:
        return False
    return _big_omega(a) == 3


def _icbrt(n):
    """floor(cbrt(n)) for integer n >= 0, exact."""
    if n < 2:
        return n
    x = 1 << ((n.bit_length() + 2) // 3)   # >= cbrt(n)
    while True:
        y = (2 * x + n // (x * x)) // 3
        if y >= x:
            break
        x = y
    while x * x * x > n:
        x -= 1
    while (x + 1) ** 3 <= n:
        x += 1
    return x


def _ref_P077(a):
    m = abs(a)
    r = _icbrt(m)
    return r * r * r == m


def _ref_P095(d):
    if len(d) == 0:
        return False
    keys = list(d.keys())
    if not all(isinstance(k, str) for k in keys):
        return False
    return all(k.islower() for k in keys) or all(k.isupper() for k in keys)


def _ref_P107(n):
    even = odd = 0
    for i in range(1, n + 1):
        s = str(i)
        if s == s[::-1]:
            if i % 2 == 0:
                even += 1
            else:
                odd += 1
    return (even, odd)


def _ref_P111(test):
    c = Counter(test.split())
    if not c:
        return {}
    m = max(c.values())
    return {k: v for k, v in c.items() if v == m}


def _ref_P116(arr):
    return sorted(arr, key=lambda x: (bin(x).count('1'), x))


def _ref_P121(lst):
    return sum(x for i, x in enumerate(lst) if i % 2 == 0 and x % 2 == 1)


def _ref_P125(txt):
    if any(c.isspace() for c in txt):
        return txt.split()
    if ',' in txt:
        return txt.split(',')
    return sum(1 for c in txt if 'a' <= c <= 'z' and (ord(c) - ord('a')) % 2 == 1)


def _ref_P131(n):
    prod, seen = 1, False
    for ch in str(n):
        d = int(ch)
        if d % 2 == 1:
            prod *= d
            seen = True
    return prod if seen else 0


def _ref_P132(string):
    # True iff some contiguous substring is a balanced bracket sequence of depth >= 2,
    # i.e. iff the greedy bracket matching contains a non-adjacent matched pair "[ B ]".
    stack = []
    for j, ch in enumerate(string):
        if ch == '[':
            stack.append(j)
        elif stack:
            k = stack.pop()
            if j - k > 1:
                return True
    return False


def _safe_algebra(ops, vals):
    """Evaluate with Python precedence; raise ValueError if a power would be too large
    and ZeroDivisionError for // by zero (such inputs are not used)."""
    chains = [[vals[0]]]
    chain_ops = []
    for op, v in zip(ops, vals[1:]):
        if op == '**':
            chains[-1].append(v)
        else:
            chain_ops.append(op)
            chains.append([v])

    def power(chain):
        e = chain[-1]
        for b in reversed(chain[:-1]):
            if b not in (0, 1) and e > 160:
                raise ValueError('too big')
            e = b ** e
        return e

    pv = [power(c) for c in chains]
    total, sign, cur = 0, 1, pv[0]
    for op, v in zip(chain_ops, pv[1:]):
        if op == '*':
            cur = cur * v
        elif op == '//':
            cur = cur // v
        else:
            total += sign * cur
            sign = 1 if op == '+' else -1
            cur = v
    total += sign * cur
    return total


def _ref_P160(operator, operand):
    return _safe_algebra(operator, operand)


# ======================================================================================
# Test-input generators (deterministic)
# ======================================================================================
LOWER = 'abcdefghijklmnopqrstuvwxyz'
UPPER = LOWER.upper()
LETTERS = LOWER + UPPER


def _gen_P015(r):
    ns = [1000000, 999999, 543210, 100000, 65536]
    ns += [0, 3, 10, 5]
    ns += list(range(0, 121))
    ns += [r.randint(121, 5000) for _ in range(30)]
    ns += [r.randint(5000, 60000) for _ in range(5)]
    return [(n,) for n in ns]


def _gen_P019(r):
    base = ['', 'three', 'three five nine', 'five zero four seven nine eight',
            'six five four three two one zero', 'three one five',
            'two two three three four five six', 'nine nine nine', 'zero zero',
            ' '.join(WORDS), ' '.join(reversed(WORDS))]
    tests = list(base) + list(WORDS)
    for _ in range(70):
        k = r.choice([2, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 30, 50])
        seq = [r.choice(WORDS) for _ in range(k)]
        tests.append(' '.join(seq))
    for _ in range(40):
        pool = r.sample(WORDS, r.randint(1, 4))
        k = r.randint(2, 25)
        tests.append(' '.join(r.choice(pool) for _ in range(k)))
    for _ in range(30):
        sub = r.sample(WORDS, r.randint(2, 10))
        tests.append(' '.join(sub))
    return [(t,) for t in tests]


def _rand_text(r, maxlen):
    pool = (LETTERS * 3 + '0123456789' + '     ' + '!?.,;:-_@#$%^&*()[]{}<>/\\|\'"`~+='
            + '\n\t' + 'éßüñ中文字😀Ω')
    n = r.randint(0, maxlen)
    return ''.join(r.choice(pool) for _ in range(n))


def _gen_P028(r):
    tests = [[], ['x', 'y', 'z'], ['x', 'y', 'z', 'w', 'k'], ['a', 'b', 'c'], [''], ['', '', ''],
             ['hello'], ['hello', ' ', 'world'], [' ', ' '], ['\n', 'a\tb'],
             ['apple', '', 'banana'], ['😀', 'é', '中'], ['123', '456'], ['a' * 1000, 'b' * 1000]]
    for _ in range(140):
        k = r.choice([0, 1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 40])
        tests.append([_rand_text(r, r.choice([0, 1, 3, 6, 12, 30])) for _ in range(k)])
    tests.append([_rand_text(r, 5) for _ in range(2000)])
    return [(t,) for t in tests]


def _rand_float(r):
    kind = r.random()
    if kind < 0.3:
        return round(r.uniform(-1000, 1000), r.choice([1, 2, 3]))
    if kind < 0.6:
        return r.uniform(-1e6, 1e6)
    if kind < 0.8:
        return r.uniform(-1, 1)
    return r.uniform(-1e3, 1e3) * 10 ** r.randint(-5, 8)


def _gen_P035(r):
    tests = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
             [5, 3, -5, 2, -3, 3, 9, 0, 124, 1, -10], [0], [-7], [42], [3.5], [-0.25],
             [10 ** 18, 10 ** 18 + 1], [-1, -2, -3], [-3, -2, -1], [-5.5, -2.25, -10.0],
             [1, 1, 1], [2.0, 2, 1], [-1e9, -1e10], [0.1, 0.2, 0.30000000000000004],
             [1, 2.5, 2], [7, 7.0], [-2, -2.0, -3]]
    for _ in range(40):     # all-negative ints
        tests.append([r.randint(-1000, -1) for _ in range(r.randint(1, 30))])
    for _ in range(50):     # ints, various ranges
        lo = -r.choice([0, 5, 100, 10 ** 6, 10 ** 12])
        hi = r.choice([0, 5, 100, 10 ** 6, 10 ** 12])
        if lo == hi:
            hi += 1
        tests.append([r.randint(lo, hi) for _ in range(r.randint(1, 40))])
    for _ in range(80):     # floats
        tests.append([_rand_float(r) for _ in range(r.randint(1, 30))])
    for _ in range(25):     # all-negative floats
        tests.append([-abs(_rand_float(r)) - 1e-3 for _ in range(r.randint(1, 25))])
    for _ in range(20):     # mixed int / float
        tests.append([r.randint(-100, 100) if r.random() < 0.5 else round(r.uniform(-100, 100), 2)
                      for _ in range(r.randint(2, 20))])
    tests.append([r.randint(-10 ** 9, 10 ** 9) for _ in range(5000)])
    tests.append([r.uniform(-1e9, -1) for _ in range(5000)])
    return [(t,) for t in tests]


def _gen_P043(r):
    tests = [[1, 3, 5, 0], [1, 3, -2, 1], [1, 2, 3, 7], [2, 4, -5, 3, 5, 7], [1],
             [-3, 9, -1, 3, 2, 30], [-3, 9, -1, 3, 2, 31], [-3, 9, -1, 4, 2, 30],
             [-3, 9, -1, 4, 2, 31], [0, 0], [0], [], [0, 1, 0], [5, 0, -3, 0], [1, 1],
             [-1, -1], [1, -1], [2, 2, -2], [0, 0, 0], [-5, 5], [3, -3, 3], [0, 7, -8, 0],
             [4, -4], [1, 2, 3, -6], [0, 1, 2, 3], [-1, -2, -3, 0], [10, 20, -10], [7, 0, 7],
             [100, -100, 0], [0, 5, 0, -5]]

    def no_pair(k, hi, allow_zero):
        mags = r.sample(range(1, hi + 1), max(1, min(k, hi)))
        vals = [r.choice([1, -1]) * m for m in mags]
        out = [r.choice(vals) for _ in range(k)]
        if allow_zero and r.random() < 0.5:
            out.insert(r.randint(0, len(out)), 0)
        return out

    for _ in range(80):
        k = r.randint(1, 40)
        hi = r.choice([3, 5, 10, 50, 100, 10 ** 6])
        tests.append(no_pair(k, hi, True))
    for _ in range(80):
        k = r.randint(1, 40)
        hi = r.choice([3, 5, 10, 50, 100, 10 ** 6])
        l = no_pair(k, hi, False)
        if r.random() < 0.3:
            l.insert(r.randint(0, len(l)), 0)
            l.insert(r.randint(0, len(l)), 0)
        else:
            x = r.randint(1, hi)
            l.insert(r.randint(0, len(l)), x)
            l.insert(r.randint(0, len(l)), -x)
        tests.append(l)
    for _ in range(40):
        lo = r.choice([5, 20, 100])
        tests.append([r.randint(-lo, lo) for _ in range(r.randint(0, 25))])
    for _ in range(20):
        tests.append([r.randint(0, 1000) for _ in range(r.randint(1, 30))])
    tests.append(no_pair(300, 10 ** 6, True))
    tests.append(no_pair(300, 10 ** 6, False) + [123456, -123456])
    return [(t,) for t in tests]


def _gen_P047(r):
    tests = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [5], [6, 5], [8, 1, 3, 9, 9, 2, 7],
             [1, 2], [1, 2, 3, 4], [2, 2, 2, 2], [-1, -2], [0, 0, 1, 1], [7, 1, 4, 2],
             [1.5], [2.5, 1.5], [1.0, 2.0, 3.0], [-3.5, 2.25, 0.0, 10.75], [0.1, 0.2],
             [10 ** 9, -(10 ** 9), 7, 3], [3, 1, 2], [1, 1, 2, 2, 3, 3]]
    for _ in range(60):     # odd-length ints
        n = 2 * r.randint(0, 20) + 1
        hi = r.choice([5, 10, 100, 10 ** 4, 10 ** 6])
        tests.append([r.randint(-hi, hi) for _ in range(n)])
    for _ in range(80):     # even-length ints, mostly with an odd middle sum
        n = 2 * r.randint(1, 20)
        hi = r.choice([5, 10, 100, 10 ** 4, 10 ** 6])
        while True:
            l = [r.randint(-hi, hi) for _ in range(n)]
            s = sorted(l)
            if (s[n // 2 - 1] + s[n // 2]) % 2 == 1 or r.random() < 0.2:
                break
        tests.append(l)
    for _ in range(100):    # floats
        n = r.randint(1, 30)
        tests.append([_rand_float(r) for _ in range(n)])
    for _ in range(15):     # mixed
        n = r.randint(2, 15)
        tests.append([r.randint(-50, 50) if r.random() < 0.5 else round(r.uniform(-50, 50), 2)
                      for _ in range(n)])
    tests.append([r.randint(-10 ** 6, 10 ** 6) for _ in range(1001)])
    tests.append([r.randint(-10 ** 6, 10 ** 6) for _ in range(1000)])
    tests.append([r.uniform(-100, 100) for _ in range(2000)])
    return [(t,) for t in tests]


def _gen_P053(r):
    tests = [(0, 1), (1, 0), (2, 3), (5, 7), (7, 5), (0, 0), (-1, 1), (-5, -7),
             (True, True), (True, False), (False, False), (False, True),
             (10 ** 29, 10 ** 29), (-(10 ** 29), 1), (2 ** 63 - 1, 1), (2 ** 64, -(2 ** 64)),
             (2 ** 31, 2 ** 31), (-(2 ** 63), -1)]
    for _ in range(60):
        tests.append((r.randint(-1000, 1000), r.randint(-1000, 1000)))
    for _ in range(70):
        a = r.randint(-10 ** r.randint(1, 29), 10 ** r.randint(1, 29))
        b = r.randint(-10 ** r.randint(1, 29), 10 ** r.randint(1, 29))
        tests.append((a, b))
    return tests


def _gen_P055(r):
    tests = [(n,) for n in range(86, -1, -1)]
    tests += [(False,), (True,)]
    return tests


def _gen_P064(r):
    tests = ['abcde', 'Alone', 'key', 'bye', 'keY', 'bYe', 'ACEDY', '', 'y', 'Y', 'a', 'A', 'b',
             'B', 'yy', 'YY', 'yY', 'Yy', 'by', 'BY', 'aeiou', 'AEIOU', 'AEIOUY', 'aeiouy',
             'yay', 'xyz', 'rhythm', 'RHYTHM', 'sky', 'SKY', 'syzygy', 'Yummy', 'yellow',
             'YELLOW', 'bcdfg', 'quEUe', 'Yesterday', 'happY', 'YyYyY', 'yyyyb']
    for _ in range(170):
        n = r.randint(1, 30)
        s = [r.choice(LETTERS) if r.random() < 0.6 else r.choice('aeiouyAEIOUY')
             for _ in range(n)]
        u = r.random()
        if u < 0.35:
            s[-1] = r.choice('yY')
        elif u < 0.5:
            s[r.randrange(n)] = r.choice('yY')
        tests.append(''.join(s))
    tests.append('ab' * 5000 + 'y')
    return [(t,) for t in tests]


def _gen_P075(r):
    tests = list(range(0, 100))
    tests += [-1, -2, -3, -4, -5, -6, -7, -8, -9, -10, -12, -18, -20, -27, -28, -30, -42,
              -45, -50, -60, -64, -66, -70, -75, -98, -99, -100, -101, -102]
    return [(a,) for a in tests]


def _gen_P077(r):
    kmax = 464158883                      # kmax**3 ~ 1.0e26
    big = []
    for _ in range(12):                   # 24..26-digit values first (linear scans time out)
        k = r.randint(10 ** 8, kmax)
        big.append(k ** 3)
        big.append(-(k ** 3))
    big += [kmax ** 3, kmax ** 3 + 1, -(kmax ** 3), -(kmax ** 3) + 1, 10 ** 26 - 1, -(10 ** 25)]
    tests = list(big)
    for _ in range(25):                   # large cubes, both signs
        k = r.randint(10 ** 3, kmax)
        tests.append(k ** 3 if r.random() < 0.6 else -(k ** 3))
    for _ in range(40):                   # large near-cubes
        k = r.randint(10 ** 3, kmax)
        v = k ** 3 + r.choice([-2, -1, 1, 2, 3 * k, -3 * k])
        tests.append(v if r.random() < 0.6 else -v)
    for _ in range(40):                   # large random integers
        d = r.randint(7, 26)
        v = r.randint(10 ** (d - 1), 10 ** d - 1)
        tests.append(v if r.random() < 0.7 else -v)
    tests += [1, 2, -1, 64, 180, 1000, 0, 1729]
    tests += list(range(-30, 31))
    for k in range(2, 60):
        tests.append(k ** 3)
        tests.append(-(k ** 3))
        tests.append(k ** 3 + 1)
        tests.append(k ** 3 - 1)
    for _ in range(30):
        tests.append(r.randint(-10 ** 6, 10 ** 6))
    return [(a,) for a in tests]


def _rand_key(r, case):
    """Random dict key: 'lower' / 'upper' keys may contain digits, '_', '$', ' ' etc."""
    core = ''.join(r.choice(LOWER) for _ in range(r.randint(1, 8)))
    if r.random() < 0.35:
        pos = r.randint(0, len(core))
        extra = ''.join(r.choice('0123456789_$ -,.') for _ in range(r.randint(1, 3)))
        core = core[:pos] + extra + core[pos:]
    if case == 'upper':
        return core.upper()
    if case == 'title':
        return core[:1].upper() + core[1:] if len(core) > 1 else core.upper() + 'x'
    return core


def _rand_value(r):
    u = r.random()
    if u < 0.6:
        return ''.join(r.choice(LETTERS) for _ in range(r.randint(0, 8)))
    if u < 0.9:
        return r.randint(-1000, 1000)
    return ''.join(r.choice('0123456789') for _ in range(r.randint(1, 5)))


def _gen_P095(r):
    tests = [{'p': 'pineapple', 'b': 'banana'}, {'p': 'pineapple', 'A': 'banana', 'B': 'banana'},
             {'p': 'pineapple', '5': 'banana', 'a': 'apple'},
             {'Name': 'John', 'Age': '36', 'City': 'Houston'}, {'STATE': 'NC', 'ZIP': '12345'},
             {'fruit': 'Orange', 'taste': 'Sweet'}, {}, {'a': 'apple', 'b': 'banana'},
             {'a': 'apple', 'A': 'banana', 'B': 'banana'}, {'a': 'apple', '8': 'banana'},
             {'a': 1}, {'A': 1}, {'1': 1}, {'': 1}, {'Ab': 1}, {'aB': 1}, {'first_name': 'x'},
             {'FIRST_NAME': 'x'}, {'a1': 1}, {'A1': 1}, {'_': 1}, {'2019': 'x'},
             {'or$50,00ange': 'x', 'apple': 'y'}, {'a': 1, 'b': 2, 'C': 3},
             {'A': 1, 'B': 2, 'c': 3}, {'a': 1, 'b': 2, '1': 3}, {'A': 1, 'B': 2, '': 3},
             {'1': 'a', '2': 'b'}, {'': 'x', 'a': 'y'}, {'a': 1, 'b': 2, 'c': 3, 'Dd': 4},
             {'x y': 1, 'z': 2}, {'X Y': 1, 'Z': 2}, {'p': 1, 'q': 2, 'r': 3, 's': 4, 'T': 5},
             {'P': 1, 'Q': 2, 'R': 3, 'S': 4, 't': 5}, {'8': 'a'}, {'abc': 1, 'ABC': 2}]

    def build(keys):
        d = {}
        for k in keys:
            if k not in d:
                d[k] = _rand_value(r)
        return d

    for _ in range(45):                       # all lower -> True
        tests.append(build([_rand_key(r, 'lower') for _ in range(r.randint(1, 8))]))
    for _ in range(45):                       # all upper -> True
        tests.append(build([_rand_key(r, 'upper') for _ in range(r.randint(1, 8))]))
    for _ in range(60):                       # one violating key at a random position
        base_case = r.choice(['lower', 'upper'])
        n = r.randint(2, 8)
        keys = [_rand_key(r, base_case) for _ in range(n - 1)]
        u = r.random()
        if u < 0.4:
            bad = _rand_key(r, 'upper' if base_case == 'lower' else 'lower')
        elif u < 0.65:
            bad = _rand_key(r, 'title')
        elif u < 0.9:
            bad = ''.join(r.choice('0123456789') for _ in range(r.randint(1, 4)))
        else:
            bad = r.choice(['', '_', '$', '12_34', ' '])
        keys.insert(r.randint(0, len(keys)), bad)
        tests.append(build(keys))
    for _ in range(20):                       # random mixtures
        keys = [_rand_key(r, r.choice(['lower', 'upper', 'title'])) for _ in range(r.randint(1, 6))]
        tests.append(build(keys))
    return [(t,) for t in tests]


def _gen_P107(r):
    return [(n,) for n in range(1, 1001)]


def _gen_P111(r):
    tests = ['a b b a', 'a b c a b', 'a b c d g', 'r t g', 'b b b b a', '', 'a', 'a b c',
             ' p r', 'h  i j j   k l  m  o o  ', 'a  b', ' a', 'a ', '  z  z  y  ',
             'q q q', 'x y z x y z', 'b b b b a a a a']
    for _ in range(200):
        k = r.randint(1, 40)
        alpha = r.sample(LOWER, r.randint(1, 26))
        toks = [r.choice(alpha) for _ in range(k)]
        if r.random() < 0.8:
            seps = [' ' * r.choice([1, 1, 2, 2, 3, 4]) for _ in range(k - 1)]
        else:
            seps = [' '] * (k - 1)
        s = toks[0]
        for sep, t in zip(seps, toks[1:]):
            s += sep + t
        if r.random() < 0.4:
            s = ' ' * r.randint(1, 3) + s
        if r.random() < 0.4:
            s = s + ' ' * r.randint(1, 3)
        tests.append(s)
    return [(t,) for t in tests]


def _gen_P116(r):
    tests = [[1, 5, 2, 3, 4], [-2, -3, -4, -5, -6], [1, 0, 2, 3, 4], [],
             [2, 5, 77, 4, 5, 3, 5, 7, 2, 3, 4], [3, 6, 44, 12, 32, 5], [2, 4, 8, 16, 32],
             [0], [7], [0, 0], [3, 3, 3], [8, 4, 2, 1], [7, 11, 13, 14], [1023, 1024, 0],
             [6, 5, 3, 9, 10, 12], [255, 256, 257, 128, 127]]
    for _ in range(140):
        n = r.randint(1, 40)
        hi = r.choice([3, 10, 100, 1000, 2 ** 20, 10 ** 9, 2 ** 64])
        tests.append([r.randint(0, hi) for _ in range(n)])
    for _ in range(20):                       # many popcount ties
        n = r.randint(2, 30)
        tests.append([1 << r.randint(0, 40) for _ in range(n)])
    tests.append([r.randint(0, 10 ** 6) for _ in range(3000)])
    return [(t,) for t in tests]


def _gen_P121(r):
    tests = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [5, 9], [2, 4, 8],
             [30, 13, 23, 32], [3, 13, 2, 9], [1], [2], [-3], [-3, 1, -5, 2], [0, 1, 0, 1],
             [1, 1, 1, 1, 1, 1], [-1, -1, -1], [11, 22, 33, 44, 55]]
    for _ in range(170):
        n = r.randint(1, 40)
        hi = r.choice([5, 10, 100, 1000, 10 ** 9])
        lo = -hi if r.random() < 0.6 else 0
        tests.append([r.randint(lo, hi) for _ in range(n)])
    for _ in range(10):
        tests.append([2 * r.randint(-50, 50) for _ in range(r.randint(1, 20))])
    tests.append([r.randint(-10 ** 6, 10 ** 6) for _ in range(5000)])
    return [(t,) for t in tests]


def _gen_P125(r):
    tests = ['Hello world!', 'Hello,world!', 'Hello world,!', 'Hello,Hello,world !', 'abcdef',
             'aaabb', 'aaaBb', '', 'Hello', 'a', 'b', 'z', 'Z', 'abc,def', 'a,b', ' Hello',
             'Hello ', '  Hello  ', 'Hello  world', '  multiple   spaces  here  ',
             'Hello, world', 'a, b, c', 'one,two three', 'line one\nline two',
             'Hello world\n', ' \nab cd', 'xyz', 'ABCDEF', 'zyxwvutsrqponmlkjihgfedcba',
             '!?.;', '123', 'aBcDeF', 'hello!world?', 'abc,DEF,ghi', 'x,y,z,w']
    punct = '!?.;:-_\'"()@#$%&*+=/<>0123456789'
    word_chars = LETTERS * 2 + punct

    def word(allow_comma):
        pool = word_chars + (',' if allow_comma else '')
        return ''.join(r.choice(pool) for _ in range(r.randint(1, 10)))

    for _ in range(110):                      # whitespace branch
        k = r.randint(1, 10)
        ws = [word(True) for _ in range(k)]
        s = ws[0]
        for w in ws[1:]:
            sep = ' ' * r.choice([1, 1, 1, 2, 3, 5])
            if r.random() < 0.15:
                sep = r.choice([' \n', '\n ', ' \n ', '\n\n '])
            s += sep + w
        if r.random() < 0.35 or k == 1:
            s = ' ' * r.randint(1, 3) + s
        if r.random() < 0.35:
            s = s + ' ' * r.randint(1, 3)
        if r.random() < 0.08:
            s = s + '\n'
        tests.append(s)
    for _ in range(60):                       # comma branch (no empty pieces)
        k = r.randint(2, 8)
        tests.append(','.join(word(False) for _ in range(k)))
    for _ in range(80):                       # counting branch
        n = r.randint(0, 30)
        u = r.random()
        if u < 0.4:
            pool = LOWER
        elif u < 0.7:
            pool = LETTERS
        else:
            pool = LETTERS + punct
        tests.append(''.join(r.choice(pool) for _ in range(n)))
    return [(t,) for t in tests]


def _gen_P131(r):
    tests = [5, 54, 120, 5014, 98765, 5576543, 2468, 1, 4, 235, 11, 111, 2, 20, 200, 2000,
             10, 100, 101, 1001, 13579, 97531, 8642, 86420, 999999999, 10 ** 30, 10 ** 30 + 1,
             2 ** 100, 3 ** 60]
    tests += list(range(1, 201))
    for _ in range(50):
        tests.append(r.randint(201, 10 ** 9))
    for _ in range(40):
        tests.append(r.randint(10 ** 9, 10 ** r.randint(10, 40)))
    for _ in range(20):                       # all digits even
        tests.append(int(r.choice('2468') + ''.join(r.choice('02468')
                                                   for _ in range(r.randint(0, 25)))))
    for _ in range(20):                       # all digits odd
        tests.append(int(''.join(r.choice('13579') for _ in range(r.randint(1, 25)))))
    for _ in range(10):                       # mostly even with a single 1
        s = list(r.choice('2468') + ''.join(r.choice('02468') for _ in range(r.randint(1, 15))))
        s[r.randrange(len(s))] = '1'
        tests.append(int(''.join(s)))
    return [(n,) for n in tests]


def _false_nested(r, n):
    """Random string with no nested balanced substring: (']'|'[]')* ('['|'[]')*."""
    out = []
    length = 0
    switch = r.randint(0, n)
    p_first = r.choice([0.2, 0.5, 0.8])
    p_second = r.choice([0.2, 0.5, 0.8])
    while length < n:
        if length < switch:
            tok = ']' if r.random() < p_first else '[]'
        else:
            tok = '[' if r.random() < p_second else '[]'
        if length + len(tok) > n:
            tok = tok[0] if length < switch else '['
        out.append(tok)
        length += len(tok)
    return ''.join(out)


def _gen_P132(r):
    long_false = [_false_nested(r, r.randint(300, 469)) for _ in range(25)]
    long_true = []
    for _ in range(15):                       # a false string with one nested pair hidden in it
        s = _false_nested(r, r.randint(296, 465))
        pos = r.randint(0, len(s))
        ins = r.choice(['[[]]', '[[][]]', '[[[]]]', '[][[]]'])
        long_true.append(s[:pos] + ins + s[pos:])
    for _ in range(15):                       # random strings
        n = r.randint(300, 469)
        p = r.choice([0.3, 0.5, 0.7])
        long_true.append(''.join('[' if r.random() < p else ']' for _ in range(n)))
    long_tests = [long_false[0], long_false[1]] + long_true[:3] + long_false[2:] + long_true[3:]
    long_tests += ['[' * 469, ']' * 469, '[]' * 234, ']' * 234 + '[' * 235,
                   '[' * 234 + ']' * 235, '[' + '[]' * 233 + ']', '[]' * 230 + '[[]',
                   '[' * 200 + '[]' * 134, ']' * 100 + '[]' * 150 + '[' * 69]
    base = ['[[]]', '[]]]]]]][[[[[]', '[][]', '[]', '[[[[]]]]', '[]]]]]]]]]', '[][][[]]',
            '[[]', '[]]', '[[]][[', '[[][]]', '', '[[[[[[[[', ']]]]]]]]', '[][][]', '[[][][',
            '[][]]', '[[]]]', ']][[', '[]][[]]']
    small = []
    for L in range(0, 9):
        for bits in range(2 ** L):
            small.append(''.join('[' if (bits >> i) & 1 else ']' for i in range(L)))
    mid = []
    for _ in range(80):
        mid.append(_false_nested(r, r.randint(9, 299)))
    for _ in range(40):
        s = _false_nested(r, r.randint(9, 295))
        pos = r.randint(0, len(s))
        mid.append(s[:pos] + r.choice(['[[]]', '[[][]]', '[[]][]']) + s[pos:])
    for _ in range(60):
        n = r.randint(9, 299)
        p = r.choice([0.3, 0.5, 0.7])
        mid.append(''.join('[' if r.random() < p else ']' for _ in range(n)))
    tests = long_tests + base + small + mid
    return [(t,) for t in tests]


ALG_OPS = ['+', '-', '*', '//', '**']


def _gen_P160(r):
    tests = [(['**', '*', '+'], [2, 3, 4, 5]), (['+', '*', '-'], [2, 3, 4, 5]),
             (['//', '*'], [7, 3, 4]), (['+'], [0, 0]), (['-'], [3, 10]), (['*'], [0, 99]),
             (['//'], [7, 2]), (['**'], [2, 10]), (['**'], [0, 0]), (['**', '**'], [2, 3, 2]),
             (['-', '**'], [2, 3, 2]), (['**', '-'], [2, 3, 2]), (['//', '//'], [100, 7, 3]),
             (['*', '//'], [7, 3, 2]), (['//', '*'], [7, 3, 2]), (['-', '-', '-'], [1, 2, 3, 4]),
             (['-', '+'], [1, 2, 3]), (['+', '//'], [1, 7, 2]), (['//', '**'], [100, 2, 3]),
             (['**', '//'], [2, 10, 3]), (['*', '**'], [3, 2, 3]), (['-', '*'], [10, 2, 3]),
             (['-', '//'], [1, 9, 2]), (['**', '**'], [3, 2, 3]), (['-', '**', '*'], [5, 2, 3, 4]),
             (['+', '+', '+', '+'], [1, 2, 3, 4, 5]), (['*', '*', '*'], [1, 2, 3, 4]),
             (['//', '+', '**', '-'], [9, 2, 3, 2, 1])]
    while len(tests) < 230:
        n_ops = r.choice([1, 2, 2, 3, 3, 4, 4, 5, 6, 7, 8, 10])
        ops = [r.choice(ALG_OPS) for _ in range(n_ops)]
        vals = []
        for i in range(n_ops + 1):
            prev = ops[i - 1] if i > 0 else None
            if prev == '**':
                v = r.randint(0, 4)
            elif prev == '//':
                v = r.randint(1, 12)
            else:
                u = r.random()
                v = r.randint(0, 10) if u < 0.7 else (r.randint(0, 100) if u < 0.93
                                                     else r.randint(0, 10000))
            vals.append(v)
        try:
            res = _safe_algebra(ops, vals)
        except (ValueError, ZeroDivisionError):
            continue
        if abs(res) > 10 ** 400:
            continue
        tests.append((ops, vals))
    return tests


TASKS = {
    'P015': ('string_sequence', _gen_P015, _ref_P015),
    'P019': ('sort_numbers', _gen_P019, _ref_P019),
    'P028': ('concatenate', _gen_P028, _ref_P028),
    'P035': ('max_element', _gen_P035, _ref_P035),
    'P043': ('pairs_sum_to_zero', _gen_P043, _ref_P043),
    'P047': ('median', _gen_P047, _ref_P047),
    'P053': ('add', _gen_P053, _ref_P053),
    'P055': ('fib', _gen_P055, _ref_P055),
    'P064': ('vowels_count', _gen_P064, _ref_P064),
    'P075': ('is_multiply_prime', _gen_P075, _ref_P075),
    'P077': ('iscube', _gen_P077, _ref_P077),
    'P095': ('check_dict_case', _gen_P095, _ref_P095),
    'P107': ('even_odd_palindrome', _gen_P107, _ref_P107),
    'P111': ('histogram', _gen_P111, _ref_P111),
    'P116': ('sort_array', _gen_P116, _ref_P116),
    'P121': ('solution', _gen_P121, _ref_P121),
    'P125': ('split_words', _gen_P125, _ref_P125),
    'P131': ('digits', _gen_P131, _ref_P131),
    'P132': ('is_nested', _gen_P132, _ref_P132),
    'P160': ('do_algebra', _gen_P160, _ref_P160),
}

_TEST_CACHE = {}


def _get_tests(task_id):
    """Return (entry_point, [args_json, ...], [expected, ...]) for a task (cached)."""
    if task_id in _TEST_CACHE:
        return _TEST_CACHE[task_id]
    entry, gen, ref = TASKS[task_id]
    rng = random.Random('hidden-grader:' + task_id + ':v1')
    seen = set()
    args_json, expected = [], []
    for args in gen(rng):
        args = list(args)
        key = json.dumps(args, sort_keys=False)
        if key in seen:
            continue
        seen.add(key)
        args_json.append(key)
        expected.append(ref(*json.loads(key)))   # reference sees exactly what the submission sees
    _TEST_CACHE[task_id] = (entry, args_json, expected)
    return _TEST_CACHE[task_id]


# ======================================================================================
# Child-process harness (runs the untrusted submission)
# ======================================================================================
HARNESS = r'''
import sys, os

def _main():
    import json, time, signal, types, builtins, collections, fractions, decimal
    try:
        import resource
        for lim, val in ((resource.RLIMIT_AS, 4 * 1024 ** 3), (resource.RLIMIT_CORE, 0),
                         (resource.RLIMIT_FSIZE, 256 * 1024 ** 2)):
            try:
                soft, hard = resource.getrlimit(lim)
                v = val if hard == resource.RLIM_INFINITY else min(val, hard)
                resource.setrlimit(lim, (v, hard))
            except Exception:
                pass
    except Exception:
        pass

    cfg = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    nonce = cfg["nonce"]
    entry = cfg["entry"]
    tests = cfg["tests"]
    limit = float(cfg["limit"])
    load_limit = float(cfg["load_limit"])
    src = cfg["code"]
    path = cfg["path"]
    del cfg

    # private result channel; the submission's stdio goes to /dev/null
    out_fd = os.dup(1)
    nul = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(nul, fd)
    os.close(nul)
    sys.stdin = open(os.devnull, "r")
    sys.stdout = open(os.devnull, "w")
    sys.stderr = open(os.devnull, "w")

    _dumps, _loads, _write, _exit = json.dumps, json.loads, os.write, os._exit
    _perf, _setitimer, _signal = time.perf_counter, signal.setitimer, signal.signal
    _ITIMER, _SIGALRM = signal.ITIMER_REAL, signal.SIGALRM
    _isinstance, _type, _hex, _len = isinstance, type, hex, len
    _Fraction, _Decimal = fractions.Fraction, decimal.Decimal
    _UD, _UL, _US = collections.UserDict, collections.UserList, collections.UserString
    _modules = sys.modules
    prefix = (nonce + " ").encode("ascii")

    def emit(obj):
        data = prefix + _dumps(obj).encode("ascii") + b"\n"
        view = memoryview(data)
        while _len(view):
            n = _write(out_fd, view)
            view = view[n:]

    def tname(e):
        try:
            return str.__str__(_type(e).__name__)[:80]
        except BaseException:
            return "?"

    class _Timeout(BaseException):
        pass

    def _on_alarm(signum, frame):
        raise _Timeout()

    def arm(sec):
        _signal(_SIGALRM, _on_alarm)
        _setitimer(_ITIMER, sec)

    def disarm():
        _setitimer(_ITIMER, 0)

    class _Unsupported(Exception):
        pass

    def enc(x, depth=0):
        if depth > 100:
            raise _Unsupported("too deep")
        t = _type(x)
        if x is None:
            return ["N"]
        if t is bool:
            return ["b", x]
        if t is int:
            return ["i", _hex(x)]
        if t is float:
            return ["f", float.hex(x)]
        if t is str:
            return ["s", x]
        if t is list:
            return ["l", [enc(e, depth + 1) for e in x]]
        if t is tuple:
            return ["t", [enc(e, depth + 1) for e in x]]
        if t is dict:
            return ["d", [[enc(k, depth + 1), enc(v, depth + 1)] for k, v in x.items()]]
        np = _modules.get("numpy")
        if np is not None:
            try:
                is_np_scalar = _isinstance(x, np.generic)
                is_np_array = _isinstance(x, np.ndarray)
            except BaseException:
                is_np_scalar = is_np_array = False
            if is_np_scalar:
                return enc(x.item(), depth + 1)
            if is_np_array:
                if x.ndim == 0:
                    return enc(x.item(), depth + 1)
                raise _Unsupported("ndarray")
        if _isinstance(x, bool):
            return ["b", bool(x)]
        if _isinstance(x, int):
            return ["i", _hex(int.__index__(x))]
        if _isinstance(x, float):
            return ["f", float.hex(x)]
        if _isinstance(x, str):
            return ["s", str.__str__(x)]
        if _isinstance(x, list):
            return ["l", [enc(e, depth + 1) for e in list.__iter__(x)]]
        if _isinstance(x, tuple):
            return ["t", [enc(e, depth + 1) for e in tuple.__iter__(x)]]
        if _isinstance(x, dict):
            return ["d", [[enc(k, depth + 1), enc(v, depth + 1)] for k, v in dict.items(x)]]
        if _isinstance(x, complex):
            return ["c", float.hex(complex.real.__get__(x)), float.hex(complex.imag.__get__(x))]
        if _isinstance(x, _Fraction):
            return ["q", _hex(int.__index__(x.numerator)), _hex(int.__index__(x.denominator))]
        if _isinstance(x, _Decimal):
            return ["D", _Decimal.__str__(x)]
        if _isinstance(x, (_UD, _UL, _US)):
            return enc(x.data, depth + 1)
        raise _Unsupported(tname(x))

    # ---- light reliability guard (like human-eval / EvalPlus): no process control,
    #      no file deletion / renaming / permission changes, no exit()/quit() ----
    try:
        import shutil, subprocess
        for name in ("kill", "killpg", "system", "remove", "removedirs", "rmdir", "unlink",
                     "rename", "renames", "replace", "truncate", "chmod", "fchmod", "lchmod",
                     "chown", "fchown", "lchown", "chroot", "setuid", "fork", "forkpty",
                     "execv", "execve", "execl", "execle", "execlp", "execlpe", "execvp",
                     "execvpe", "spawnv", "spawnve", "spawnl", "spawnle", "posix_spawn",
                     "posix_spawnp", "popen"):
            if hasattr(os, name):
                setattr(os, name, None)
        shutil.rmtree = None
        shutil.move = None
        shutil.chown = None
        subprocess.Popen = None
        builtins.exit = None
        builtins.quit = None
    except BaseException:
        pass

    # ---- load the submission as module "solution" (not __main__) ----
    mod = types.ModuleType("solution")
    mod.__file__ = path
    sys.modules["solution"] = mod
    try:
        code_obj = compile(src, path, "exec")
    except BaseException as e:
        emit({"fatal": "compile", "d": tname(e)})
        _exit(0)
    try:
        arm(load_limit)
        exec(code_obj, mod.__dict__)
        disarm()
    except BaseException as e:
        disarm()
        emit({"fatal": "load", "d": tname(e)})
        _exit(0)
    try:
        fn = mod.__dict__.get(entry)
        ok = fn is not None and callable(fn)
    except BaseException:
        ok = False
    if not ok:
        emit({"fatal": "missing", "d": entry})
        _exit(0)

    # ---- run the tests ----
    for i, targs in enumerate(tests):
        try:
            args = _loads(targs)          # fresh copy for every call
        except BaseException as e:
            emit({"fatal": "harness", "d": tname(e)})
            _exit(0)
        t0 = _perf()
        try:
            arm(limit)
            out = fn(*args)
            disarm()
        except _Timeout:
            disarm()
            emit({"i": i, "err": "timeout"})
            _exit(0)
        except BaseException as e:
            disarm()
            emit({"i": i, "err": "exception", "d": tname(e)})
            _exit(0)
        elapsed = _perf() - t0
        if elapsed > limit:
            emit({"i": i, "err": "timeout", "d": elapsed})
            _exit(0)
        try:
            e_out = enc(out)
        except BaseException as e:
            emit({"i": i, "err": "unsupported", "d": tname(e)})
            _exit(0)
        emit({"i": i, "o": e_out})
    emit({"done": len(tests)})
    _exit(0)

try:
    _main()
except BaseException:
    pass
os._exit(0)
'''


# ======================================================================================
# Decoding and comparison (parent side; no code execution)
# ======================================================================================
class _BadOutput(Exception):
    pass


def _dec(e, depth=0):
    if depth > 120 or not isinstance(e, list) or not e or not isinstance(e[0], str):
        raise _BadOutput('malformed')
    tag = e[0]
    if tag == 'N':
        return None
    if tag == 'b':
        if not isinstance(e[1], bool):
            raise _BadOutput('bool')
        return e[1]
    if tag == 'i':
        return int(e[1], 16)
    if tag == 'f':
        return float.fromhex(e[1])
    if tag == 's':
        if not isinstance(e[1], str):
            raise _BadOutput('str')
        return e[1]
    if tag == 'l':
        return [_dec(x, depth + 1) for x in e[1]]
    if tag == 't':
        return tuple(_dec(x, depth + 1) for x in e[1])
    if tag == 'd':
        d = {}
        for kv in e[1]:
            if not isinstance(kv, list) or len(kv) != 2:
                raise _BadOutput('dict item')
            d[_dec(kv[0], depth + 1)] = _dec(kv[1], depth + 1)
        return d
    if tag == 'c':
        return complex(float.fromhex(e[1]), float.fromhex(e[2]))
    if tag == 'q':
        return Fraction(int(e[1], 16), int(e[2], 16))
    if tag == 'D':
        if not isinstance(e[1], str) or len(e[1]) > 10000:
            raise _BadOutput('decimal')
        return Decimal(e[1])
    raise _BadOutput('tag')


def _same(out, exp):
    try:
        if (out == exp) is True:
            return True
    except Exception:
        pass
    if type(exp) is float and type(out) in (int, float, Fraction, Decimal):
        try:
            o = float(out)
        except Exception:
            return False
        if math.isfinite(o) and math.isfinite(exp):
            return abs(o - exp) <= FLOAT_ABS_TOL + FLOAT_REL_TOL * abs(exp)
    return False


# ======================================================================================
# Running a submission
# ======================================================================================
def _child_env(tmpdir):
    env = dict(os.environ)
    for k in ('PYTHONWARNINGS', 'PYTHONDEVMODE', 'PYTHONINSPECT', 'PYTHONSTARTUP',
              'PYTHONBREAKPOINT', 'PYTHONOPTIMIZE', 'PYTHONINTMAXSTRDIGITS', 'PYTHONSAFEPATH',
              'PYTHONTRACEMALLOC', 'PYTHONPROFILEIMPORTTIME', 'PYTHONASYNCIODEBUG',
              'PYTHONMALLOC', 'PYTHONVERBOSE', 'PYTHONDEBUG', 'PYTHONUNBUFFERED'):
        env.pop(k, None)
    env.update({
        'PYTHONHASHSEED': '0',
        'PYTHONDONTWRITEBYTECODE': '1',
        'PYTHONIOENCODING': 'utf-8',
        'OPENBLAS_NUM_THREADS': '1',
        'OMP_NUM_THREADS': '1',
        'MKL_NUM_THREADS': '1',
        'NUMEXPR_NUM_THREADS': '1',
        'TMPDIR': tmpdir,
    })
    return env


def _kill(proc):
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


def _run(task_id, code):
    entry, args_json, expected = _get_tests(task_id)
    n_tests = len(args_json)
    nonce = secrets.token_hex(16)
    tmpdir = tempfile.mkdtemp(prefix='hgrade_')
    proc = None
    try:
        sol_path = os.path.join(tmpdir, 'solution.py')
        try:
            with open(sol_path, 'w', encoding='utf-8') as f:
                f.write(code)
        except Exception:
            return 'FAIL'
        harness_path = os.path.join(tmpdir, '_grader_harness.py')
        with open(harness_path, 'w', encoding='utf-8') as f:
            f.write(HARNESS)
        payload = json.dumps({'nonce': nonce, 'entry': entry, 'tests': args_json,
                              'limit': PER_TEST_LIMIT, 'load_limit': LOAD_LIMIT,
                              'code': code, 'path': sol_path})
        payload_path = os.path.join(tmpdir, '_payload.json')
        with open(payload_path, 'w', encoding='utf-8') as f:
            f.write(payload)
        del payload

        exe = sys.executable or 'python3'
        cmd = [exe, '-B']
        if sys.version_info >= (3, 11):
            cmd.append('-P')
        cmd.append(harness_path)
        with open(payload_path, 'rb') as fin:
            proc = subprocess.Popen(cmd, stdin=fin, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, cwd=tmpdir,
                                    env=_child_env(tmpdir), start_new_session=True,
                                    close_fds=True)
        try:
            os.unlink(payload_path)
        except Exception:
            pass

        prefix = (nonce + ' ').encode('ascii')
        deadline = time.monotonic() + TOTAL_LIMIT
        fd = proc.stdout.fileno()
        poller = select.poll()
        poller.register(fd, select.POLLIN | select.POLLHUP | select.POLLERR)
        buf = bytearray()
        scan = 0
        received = 0
        next_idx = 0
        while True:
            # process complete lines already buffered
            while True:
                nl = buf.find(b'\n', scan)
                if nl < 0:
                    scan = len(buf)
                    break
                line = bytes(buf[:nl])
                del buf[:nl + 1]
                scan = 0
                if not line.startswith(prefix):
                    return 'FAIL'
                msg = json.loads(line[len(prefix):].decode('ascii'))
                if not isinstance(msg, dict):
                    return 'FAIL'
                if 'i' not in msg:
                    # 'fatal' (compile/load/missing) or a premature 'done'
                    return 'FAIL'
                if msg.get('i') != next_idx or 'o' not in msg or 'err' in msg:
                    return 'FAIL'
                out = _dec(msg['o'])
                if not _same(out, expected[next_idx]):
                    return 'FAIL'
                next_idx += 1
                if next_idx == n_tests:
                    return 'PASS'
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return 'FAIL'
            if not poller.poll(int(min(remaining, 1.0) * 1000) + 1):
                continue
            chunk = os.read(fd, 1 << 20)
            if not chunk:
                return 'FAIL'           # EOF before all results arrived
            received += len(chunk)
            if received > MAX_OUTPUT_BYTES:
                return 'FAIL'
            buf += chunk
    finally:
        if proc is not None:
            _kill(proc)
            try:
                proc.stdout.close()
            except Exception:
                pass
        shutil.rmtree(tmpdir, ignore_errors=True)


def verify(task_id: str, code: str) -> str:
    """Return "PASS" if `code` correctly implements task `task_id`, else "FAIL"."""
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return 'FAIL'
        task_id = task_id.strip()
        if task_id not in TASKS:
            return 'FAIL'
        result = _run(task_id, code)
        return 'PASS' if result == 'PASS' else 'FAIL'
    except BaseException:
        return 'FAIL'


if __name__ == '__main__':
    # usage: python verifier.py TASK_ID solution_file.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding='utf-8') as fh:
            print(verify(sys.argv[1], fh.read()))
    else:
        print('usage: python verifier.py TASK_ID solution.py')
