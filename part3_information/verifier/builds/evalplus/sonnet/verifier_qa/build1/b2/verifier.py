"""Hidden grader for the function-level tasks in this batch.

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design (see DECISIONS.md for the per-task decisions):

* Every task has a reference implementation and a deterministic test generator that live
  only in this file.  Nothing about the tests is stored on disk or sent to the submission
  other than the *inputs*.
* The submission is exec'd (exactly as given, no preprocessing) in a separate Python
  subprocess.  The subprocess receives the inputs, calls the function once per input and
  streams the *raw return values* (converted to plain data, see `enc` in the runner)
  back over a private pipe.  Stdout/stderr/stdin of the subprocess are /dev/null, so prints
  cannot disturb the protocol.
* All comparisons are done by this (parent) process with plain ``==`` (plus an absolute
  tolerance of 1e-6 when the expected value is a float).  Objects with a custom ``__eq__``
  never reach the comparison because the subprocess flattens results to builtin types.
* Per-input limit max(4 s, 4 x reference time), at most 20 s for the whole test phase,
  at most 10 s to start Python and import the submission.  The first failing input ends
  the run with FAIL.
"""
import ast
import functools
import json
import math
import os
import random
import select
import shutil
import signal
import string
import subprocess
import sys
import tempfile
import time
from decimal import Decimal
from fractions import Fraction

PER_TEST_MIN = 4.0      # seconds, lower bound of the per-input limit
PER_TEST_FACTOR = 4.0   # per-input limit = max(PER_TEST_MIN, FACTOR * reference time)
PER_TEST_MAX = 8.0      # safety cap for the formula above
WATCHDOG_GRACE = 1.0    # extra wall-clock slack for the parent-side hang detection
LOAD_LIMIT = 10.0       # python start-up + executing the submission's top level
TOTAL_LIMIT = 20.0      # whole test phase
MSG_LIMIT = 64 << 20    # largest accepted message from the subprocess (bytes)
ABS_TOL = 1e-6          # tolerance for float expected values


# =====================================================================================
# Reference implementations
# =====================================================================================

def ref_P015(n):
    return ' '.join(map(str, range(n + 1)))


_NUMWORDS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine']


def ref_P019(numbers):
    return ' '.join(sorted(numbers.split(), key=_NUMWORDS.index))


def ref_P028(strings):
    return ''.join(strings)


def ref_P035(l):
    return max(l)


def ref_P043(l):
    if l.count(0) >= 2:
        return True
    s = set(l)
    return any(x != 0 and -x in s for x in s)


def ref_P047(l):
    s = sorted(l)
    n = len(s)
    if n % 2:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2


def ref_P053(x, y):
    return x + y


def ref_P055(n):
    a, b = 0, 1
    for _ in range(int(n)):
        a, b = b, a + b
    return a


def ref_P064(s):
    c = sum(1 for ch in s if ch in 'aeiouAEIOU')
    if s and s[-1] in 'yY':
        c += 1
    return c


def ref_P075(a):
    if a < 2:
        return False
    n, p, cnt = a, 2, 0
    while p * p <= n:
        while n % p == 0:
            n //= p
            cnt += 1
        p += 1
    if n > 1:
        cnt += 1
    return cnt == 3


def _icbrt(n):
    """floor of the cube root of the integer n >= 0 (exact)."""
    lo, hi = 0, 1 << (n.bit_length() // 3 + 2)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if mid ** 3 <= n:
            lo = mid
        else:
            hi = mid - 1
    return lo


def ref_P077(a):
    m = abs(a)
    k = _icbrt(m)
    return k ** 3 == m


def ref_P095(d):
    if not d:
        return False
    if not all(isinstance(k, str) for k in d):
        return False
    return all(k.islower() for k in d) or all(k.isupper() for k in d)


def ref_P107(n):
    even = odd = 0
    for i in range(1, n + 1):
        t = str(i)
        if t == t[::-1]:
            if i % 2:
                odd += 1
            else:
                even += 1
    return (even, odd)


def ref_P111(test):
    counts = {}
    for tok in test.split():
        counts[tok] = counts.get(tok, 0) + 1
    if not counts:
        return {}
    m = max(counts.values())
    return {k: v for k, v in counts.items() if v == m}


def ref_P116(arr):
    # number of 1 digits in the binary representation Python shows (sign ignored), then value
    return sorted(arr, key=lambda x: (bin(x).count('1'), x))


def ref_P121(lst):
    return sum(x for i, x in enumerate(lst) if i % 2 == 0 and x % 2 == 1)


def ref_P125(txt):
    if any(c.isspace() for c in txt):
        return txt.split()
    if ',' in txt:
        return txt.split(',')
    return sum(1 for c in txt if 'a' <= c <= 'z' and (ord(c) - 97) % 2 == 1)


def ref_P131(n):
    prod, found = 1, False
    for ch in str(n):
        d = int(ch)
        if d % 2:
            prod *= d
            found = True
    return prod if found else 0


def ref_P132(string):
    """True iff some contiguous substring is a balanced bracket sequence of depth >= 2.

    Equivalent (linear) formulation: in the usual stack matching there is a matched pair
    that directly or indirectly contains another matched pair."""
    stack = []
    for ch in string:
        if ch == '[':
            stack.append(False)
        elif stack:
            had_child = stack.pop()
            if had_child:
                return True
            if stack:
                stack[-1] = True
    return False


class _TooBig(Exception):
    pass


_ALG_BITS = 3000


def _alg_eval(node):
    if isinstance(node, ast.Expression):
        return _alg_eval(node.body)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.BinOp):
        a = _alg_eval(node.left)
        b = _alg_eval(node.right)
        op = type(node.op)
        if op is ast.Add:
            v = a + b
        elif op is ast.Sub:
            v = a - b
        elif op is ast.Mult:
            if a.bit_length() + b.bit_length() > _ALG_BITS:
                raise _TooBig()
            v = a * b
        elif op is ast.FloorDiv:
            v = a // b
        elif op is ast.Pow:
            if b < 0:
                raise _TooBig()
            if a > 1 and b * a.bit_length() > _ALG_BITS:
                raise _TooBig()
            v = a ** b
        else:
            raise ValueError('unsupported operator')
        if v.bit_length() > _ALG_BITS:
            raise _TooBig()
        return v
    raise ValueError('unsupported node')


def ref_P160(operator, operand):
    # Python's own parser gives the precedence / associativity (** is right associative).
    expr = str(operand[0])
    for op, x in zip(operator, operand[1:]):
        expr += ' %s %d' % (op, x)
    return _alg_eval(ast.parse(expr, mode='eval'))


# =====================================================================================
# Test generators (deterministic).  Each returns a list of argument tuples.
# Heavy inputs are placed first so that slow solutions fail fast.
# =====================================================================================

def _rint(rng, lo, hi):
    return rng.randint(lo, hi)


def gen_P015():
    rng = random.Random(15)
    ns = [1000000, 500000, 100000]
    ns += list(range(0, 31))
    ns += [50, 99, 100, 101, 127, 128, 255, 256, 999, 1000, 1001, 4096, 9999, 10000, 10001, 65535]
    ns += [rng.randint(31, 5000) for _ in range(20)]
    ns += [rng.randint(5000, 200000) for _ in range(6)]
    return [(n,) for n in ns]


def gen_P019():
    rng = random.Random(19)
    T = []
    for _ in range(4):
        T.append((' '.join(rng.choice(_NUMWORDS) for _ in range(rng.randint(150, 400))),))
    T.append(('',))
    T.append(('three one five',))
    for w in _NUMWORDS:
        T.append((w,))
    T.append((' '.join(reversed(_NUMWORDS)),))
    T.append((' '.join(_NUMWORDS),))
    T.append(('two two three three four five six',))
    for w in _NUMWORDS:
        T.append((' '.join([w] * 5),))
    for a in _NUMWORDS:
        for b in _NUMWORDS:
            if rng.random() < 0.45:
                T.append((a + ' ' + b,))
    for _ in range(160):
        k = rng.choice([2, 3, 3, 4, 5, 6, 8, 10, 12, 20, 30])
        T.append((' '.join(rng.choice(_NUMWORDS) for _ in range(k)),))
    for _ in range(40):  # permutations of distinct words
        ws = rng.sample(_NUMWORDS, rng.randint(2, 10))
        T.append((' '.join(ws),))
    return T


_CHARS_28 = string.ascii_letters + string.digits + ' ' + string.punctuation + 'éß日本\U0001F642'


def gen_P028():
    rng = random.Random(28)
    T = []
    T.append(([str(i % 10) for i in range(100000)],))
    T.append((['ab'] * 20000,))
    T += [([],), ([''],), (['', ''],), (['a'],), (['a', 'b', 'c'],), (['abc', 'def'],), (['a', ' ', 'b'],),
          ([' ', ' '],), (['hello', ', ', 'world', '!'],), (['\n', 'x', '\n'],), (['', 'a', ''],)]
    for _ in range(220):
        k = rng.choice([0, 1, 1, 2, 2, 3, 4, 5, 8, 12, 25, 60])
        items = []
        for _ in range(k):
            L = rng.choice([0, 1, 1, 2, 3, 5, 8, 15])
            items.append(''.join(rng.choice(_CHARS_28) for _ in range(L)))
        T.append((items,))
    return T


def _rfloat(rng, scale=1000.0, nd=4):
    return round(rng.uniform(-scale, scale), nd)


def gen_P035():
    rng = random.Random(35)
    T = [([1, 2, 3],), ([5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],)]
    for v in (0, 1, -1, 7, -7, 10 ** 20, -10 ** 20, 0.5, -0.5, -123.456):
        T.append(([v],))
    T += [([-5, -3, -9],), ([-1, -1, -1],), ([0, 0, 0],), ([3, 3, 2],), ([1, 5, 5],), ([-10 ** 25, -10 ** 24],),
          ([2 ** 70, 2 ** 70 + 1, 3],)]
    # int lists
    for _ in range(190):
        n = rng.choice([1, 2, 2, 3, 3, 4, 5, 6, 8, 10, 15, 25, 40])
        lo, hi = rng.choice([(-5, 5), (-100, 100), (-10 ** 6, 10 ** 6), (-10 ** 18, 10 ** 18), (1, 50), (-50, -1)])
        T.append(([rng.randint(lo, hi) for _ in range(n)],))
    # float lists
    for _ in range(235):
        n = rng.choice([1, 2, 2, 3, 3, 4, 5, 6, 8, 10, 15, 25, 40])
        mode = rng.randrange(5)
        if mode == 0:
            xs = [_rfloat(rng) for _ in range(n)]
        elif mode == 1:
            xs = [_rfloat(rng, 1.0) for _ in range(n)]
        elif mode == 2:
            xs = [-abs(_rfloat(rng, 100.0)) - 0.001 for _ in range(n)]   # all negative
        elif mode == 3:
            xs = [round(rng.uniform(-10 ** 6, 10 ** 6), 2) for _ in range(n)]
        else:
            xs = [rng.uniform(-1000, 1000) for _ in range(n)]
        T.append((xs,))
    # mixed int / float
    for _ in range(30):
        n = rng.choice([2, 3, 4, 5, 8, 12])
        xs = [rng.randint(-100, 100) if rng.random() < 0.5 else _rfloat(rng, 100.0) for _ in range(n)]
        T.append((xs,))
    # large lists
    for _ in range(4):
        T.append(([rng.randint(-10 ** 9, 10 ** 9) for _ in range(20000)],))
    T.append(([_rfloat(rng) for _ in range(20000)],))
    return T


def gen_P043():
    rng = random.Random(43)
    T = []
    # large inputs first (worst case for quadratic solutions: no pair)
    for _ in range(3):
        absvals = rng.sample(range(1, 100000), 1500)
        T.append(([v if rng.random() < 0.5 else -v for v in absvals],))
    ab = rng.sample(range(1, 100000), 1500)
    xs = [v if rng.random() < 0.5 else -v for v in ab]
    xs = xs[:-1] + [-xs[0]]
    T.append((xs,))
    T += [([1, 3, 5, 0],), ([1, 3, -2, 1],), ([1, 2, 3, 7],), ([2, 4, -5, 3, 5, 7],), ([1],),
          ([],), ([0],), ([0, 0],), ([0, 0, 0],), ([1, 0, 0],), ([0, 1, 2, 3, 0],), ([5, -5],), ([-5, 5],),
          ([5, 5],), ([-3, -3],), ([0, 5],), ([5, 0, -3, 7],), ([1, -1, 1],), ([7, 7, 7, 7],),
          ([2, -3, 4, -5, 6, -7],), ([1, 2, 3, -3],), ([-1, 5, 9, 1],)]
    for _ in range(330):
        n = rng.choice([2, 3, 4, 5, 6, 8, 10, 15, 25, 40])
        kind = rng.randrange(8)
        if kind == 0:      # dense small values, mostly True
            xs = [rng.randint(-5, 5) for _ in range(n)]
        elif kind == 1:    # all positive
            xs = [rng.randint(1, 50) for _ in range(n)]
        elif kind == 2:    # all negative
            xs = [-rng.randint(1, 50) for _ in range(n)]
        elif kind == 3:    # distinct absolute values, random signs: False unless 0 twice
            vals = rng.sample(range(1, 200), min(n, 150))
            xs = [v if rng.random() < 0.5 else -v for v in vals]
        elif kind == 4:    # same as 3 plus a single zero: still False
            vals = rng.sample(range(1, 200), min(n, 150))
            xs = [v if rng.random() < 0.5 else -v for v in vals]
            xs.insert(rng.randint(0, len(xs)), 0)
        elif kind == 5:    # like 3 plus an inserted x, -x pair: True
            vals = rng.sample(range(1, 200), min(n, 150))
            xs = [v if rng.random() < 0.5 else -v for v in vals]
            x = rng.randint(1, 300)
            xs.insert(rng.randint(0, len(xs)), x)
            xs.insert(rng.randint(0, len(xs)), -x)
        elif kind == 6:    # like 3 plus two zeros: True
            vals = rng.sample(range(1, 200), min(n, 150))
            xs = [v if rng.random() < 0.5 else -v for v in vals]
            xs.insert(rng.randint(0, len(xs)), 0)
            xs.insert(rng.randint(0, len(xs)), 0)
        else:              # duplicates of one sign
            vals = [rng.randint(1, 10) for _ in range(n)]
            xs = vals if rng.random() < 0.5 else [-v for v in vals]
        T.append((xs,))
    return T


def gen_P047():
    rng = random.Random(47)
    T = []
    T += [([3, 1, 2, 4, 5],), ([-10, 4, 6, 1000, 10, 20],), ([1],), ([-1],), ([0],), ([1, 2],), ([2, 1],),
          ([1, 2, 3, 4],), ([5, 5],), ([1, 2, 2, 3],), ([-1, -2],), ([7, 3, 1],), ([1, 100],), ([10, 20, 30, 40, 50, 60],),
          ([2.5],), ([1.5, 2.5],), ([1.0, 2.0, 4.0],), ([0.1, 0.2],), ([3, 1.5, 2],)]
    for _ in range(260):
        n = rng.choice([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 15, 20, 31, 40])
        lo, hi = rng.choice([(-5, 5), (-100, 100), (-10 ** 6, 10 ** 6), (-10 ** 9, 10 ** 9), (0, 20)])
        T.append(([rng.randint(lo, hi) for _ in range(n)],))
    for _ in range(155):
        n = rng.choice([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 15, 20, 31, 40])
        mode = rng.randrange(3)
        if mode == 0:
            xs = [round(rng.uniform(-100, 100), 3) for _ in range(n)]
        elif mode == 1:
            xs = [rng.uniform(-1000, 1000) for _ in range(n)]
        else:
            xs = [round(rng.uniform(-1, 1), 2) for _ in range(n)]
        T.append((xs,))
    for _ in range(25):
        n = rng.choice([2, 3, 4, 5, 6, 9, 10])
        xs = [rng.randint(-50, 50) if rng.random() < 0.5 else round(rng.uniform(-50, 50), 2) for _ in range(n)]
        T.append((xs,))
    for n in (500, 501, 1000, 1001, 2000, 2001):
        T.append(([rng.randint(-10 ** 6, 10 ** 6) for _ in range(n)],))
    for n in (777, 1500):
        T.append(([round(rng.uniform(-100, 100), 3) for _ in range(n)],))
    # odd lengths with larger (but float-exact) ints
    for _ in range(4):
        T.append(([rng.randint(-10 ** 12, 10 ** 12) for _ in range(rng.choice([3, 5, 7]))],))
    return T


def gen_P053():
    rng = random.Random(53)
    T = [(2, 3), (5, 7), (0, 0), (True, True), (True, False), (False, False), (True, 5), (7, True), (False, -3)]
    for x in range(-5, 6):
        for y in range(-5, 6):
            T.append((x, y))
    bounds = [10, 100, 10 ** 3, 10 ** 6, 2 ** 31, 2 ** 53, 2 ** 63, 2 ** 64, 10 ** 18, 10 ** 22, 10 ** 29]
    for _ in range(260):
        b1, b2 = rng.choice(bounds), rng.choice(bounds)
        T.append((rng.randint(-b1, b1), rng.randint(-b2, b2)))
    for b in (2 ** 53, 2 ** 63, 2 ** 64, 10 ** 29):
        T.append((b, 1))
        T.append((b, -1))
        T.append((-b, -1))
        T.append((2 ** 53 + 1, 2 ** 53 + 1))
        T.append((b, -b))
    return T


def gen_P055():
    ns = list(range(86, -1, -1))
    T = [(n,) for n in ns]
    T += [(False,), (True,)]
    return T


def gen_P064():
    rng = random.Random(64)
    T = [('abcde',), ('ACEDY',), ('',), ('y',), ('Y',), ('a',), ('b',), ('yy',), ('YY',), ('yay',), ('key',), ('KEY',),
         ('sky',), ('SKY',), ('yellow',), ('YELLOW',), ('rhythm',), ('queue',), ('AEIOU',), ('aeiou',), ('bcdfg',),
         ('BCDFG',), ('happy',), ('Happy',), ('syzygy',), ('eye',), ('yEaRy',), ('myth',), ('MYTH',)]
    for ch in string.ascii_letters:
        T.append((ch,))
    vow = 'aeiouAEIOU'
    cons = ''.join(c for c in string.ascii_letters if c not in vow and c not in 'yY')
    for _ in range(520):
        n = rng.choice([1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 30])
        mode = rng.randrange(6)
        if mode == 0:
            s = ''.join(rng.choice(string.ascii_letters) for _ in range(n))
        elif mode == 1:
            s = ''.join(rng.choice(string.ascii_lowercase) for _ in range(n))
        elif mode == 2:
            s = ''.join(rng.choice(string.ascii_uppercase) for _ in range(n))
        elif mode == 3:
            s = ''.join(rng.choice(vow + cons) for _ in range(n))
        elif mode == 4:   # y's anywhere
            s = ''.join(rng.choice('yY' + vow + cons[:6]) for _ in range(n))
        else:
            s = ''.join(rng.choice('aeiouyAEIOUY') for _ in range(n))
        if rng.random() < 0.4:
            s = s[:-1] + rng.choice('yY')
        T.append((s,))
    return T


def gen_P075():
    return [(a,) for a in range(99, -103, -1)]


def gen_P077():
    rng = random.Random(77)
    maxk = 464158883
    assert maxk ** 3 < 10 ** 26 <= (maxk + 1) ** 3
    T = []
    # heavy / large first
    for _ in range(35):
        k = rng.randint(10 ** 7, maxk)
        T.append((k ** 3 if rng.random() < 0.5 else -k ** 3,))
    T += [(maxk ** 3,), (-maxk ** 3,), (maxk ** 3 + 1,), (-(maxk ** 3 - 1),), ((maxk - 1) ** 3,), (10 ** 25,), (-10 ** 25,),
          (10 ** 24,), (-10 ** 24,), (10 ** 26 - 1,), (-(10 ** 26 - 1),), (10 ** 21,), (-10 ** 21,), (10 ** 18,), (-10 ** 18,)]
    for _ in range(35):
        k = rng.randint(10 ** 5, maxk)
        d = rng.choice([1, -1, 2, -2, 3, k, -k, 7])
        a = k ** 3 + d
        T.append((a if rng.random() < 0.5 else -a,))
    for _ in range(30):
        digits = rng.randint(17, 26)
        a = rng.randrange(10 ** (digits - 1), 10 ** digits)
        T.append((a if rng.random() < 0.5 else -a,))
    for _ in range(30):
        k = rng.randint(1000, 10 ** 7)
        T.append((k ** 3 if rng.random() < 0.5 else -k ** 3,))
    for _ in range(20):
        k = rng.randint(1000, 10 ** 7)
        a = k ** 3 + rng.choice([1, -1, 2, k])
        T.append((a if rng.random() < 0.5 else -a,))
    for k in range(0, 101):
        T.append((k ** 3,))
        T.append((-k ** 3,))
        T.append((k ** 3 + 1,))
        T.append((-(k ** 3) - 1,))
    for a in range(-130, 131):
        T.append((a,))
    for k in (180, 2, 64, 1, 0, -1, -64, 125, -125, 1000, -1000, 4096, 46656, 1331, -1331):
        T.append((k,))
    return T


_KEY_LOWER = ['a', 'b', 'apple', 'banana', 'first_name', 'or$50,00ange', 'a1', 'x_y_z', 'k9', 'name', 'city', 'zip_code',
              'p', 'q', 'abc', 'hello world', 'e', 'z']
_KEY_UPPER = ['A', 'B', 'STATE', 'ZIP', 'FIRST_NAME', 'A1', 'C2D', 'NAME', 'CITY', 'X_Y', 'K9', 'OR$50,00ANGE', 'Z', 'HELLO']
_KEY_TITLE = ['Name', 'Age', 'City', 'aB', 'Ab', 'camelCase', 'PascalCase', 'First_Name', 'a_B', 'Zip']
_KEY_NEUTRAL = ['1', '2019', '8', '', '_', '123_456', '$', '-1', ' ']


def gen_P095():
    rng = random.Random(95)
    T = [({"a": "apple", "b": "banana"},), ({"a": "apple", "A": "banana", "B": "banana"},),
         ({"a": "apple", 8: "banana"},), ({"Name": "John", "Age": "36", "City": "Houston"},),
         ({"STATE": "NC", "ZIP": "12345"},), ({},), ({'p': 'pineapple', '5': 'banana', 'a': 'apple'},),
         ({'1': 'x'},), ({'': 'x'},), ({'a1': 'x', 'b': 'y'},), ({'first_name': 'John', 'last_name': 'Doe'},),
         ({'FIRST_NAME': 'John', 'LAST_NAME': 'Doe'},), ({'or$50,00ange': 1},), ({'8': 1, '9': 2},),
         ({'2019': 'a'},), ({'A': 1, '1': 2},), ({'a': 1, 'B': 2},), ({'A': 1, 'b': 2},), ({'Name': 1},),
         ({'a': 1},), ({'A': 1},), ({'abc': 1, 'abd': 2, 'abe': 3},), ({5: 'a'},), ({'a': 1, 5: 'b', 'c': 3},),
         ({'A': 1, 5: 2},), ({'aB': 1},), ({'a_b': 1, 'c d': 2},)]

    def val():
        return rng.choice(['apple', 'banana', 'x', 1, 2, 36, '12345', None, 3.5, 'Houston'])

    for _ in range(330):
        n = rng.choice([1, 1, 2, 2, 3, 3, 4, 5, 6, 8])
        kind = rng.randrange(9)
        if kind in (0, 1):
            pool = _KEY_LOWER
            keys = rng.sample(pool, min(n, len(pool)))
        elif kind in (2, 3):
            pool = _KEY_UPPER
            keys = rng.sample(pool, min(n, len(pool)))
        elif kind == 4:   # lower + upper mix
            keys = rng.sample(_KEY_LOWER, max(1, n // 2)) + rng.sample(_KEY_UPPER, max(1, n - n // 2))
        elif kind == 5:   # lower + a key without cased letters
            keys = rng.sample(_KEY_LOWER, min(n, len(_KEY_LOWER))) + [rng.choice(_KEY_NEUTRAL)]
        elif kind == 6:   # upper + a key without cased letters
            keys = rng.sample(_KEY_UPPER, min(n, len(_KEY_UPPER))) + [rng.choice(_KEY_NEUTRAL)]
        elif kind == 7:   # title-case keys
            keys = rng.sample(_KEY_TITLE, min(n, len(_KEY_TITLE)))
            if rng.random() < 0.5:
                keys += rng.sample(_KEY_LOWER, 1)
        else:             # only neutral keys
            keys = rng.sample(_KEY_NEUTRAL, min(n, len(_KEY_NEUTRAL)))
        rng.shuffle(keys)
        d = {}
        for k in keys:
            d[k] = val()
        T.append((d,))
    return T


def gen_P107():
    return [(n,) for n in range(1000, 0, -1)]


def gen_P111():
    rng = random.Random(111)
    T = [('a b c',), ('a b b a',), ('a b c a b',), ('b b b b a',), ('',), ('a',), ('a a a',), (' p r',),
         ('h  i j j   k l  m  o o  ',), ('a  b ',), (' a',), ('a ',), (' a  ',), ('a  a',), ('a  b  c  ',),
         ('z y x w',), ('r t g',), ('b b b b a  ',), ('  q q r',)]
    for _ in range(420):
        n = rng.choice([1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 30])
        alpha = rng.choice(['ab', 'abc', 'abcd', 'abcdef', string.ascii_lowercase, 'xyz', 'pqrstu', string.ascii_lowercase])
        toks = [rng.choice(alpha) for _ in range(n)]
        s = ''
        if rng.random() < 0.35:
            s += ' ' * rng.randint(1, 2)
        for i, t in enumerate(toks):
            s += t
            if i < n - 1:
                s += ' ' * rng.choice([1, 1, 2, 2, 3])
        if rng.random() < 0.4:
            s += ' ' * rng.randint(1, 3)
        T.append((s,))
    # all distinct letters (every letter ties)
    for _ in range(10):
        letters = rng.sample(string.ascii_lowercase, rng.randint(2, 26))
        T.append((' '.join(letters),))
        T.append(('  '.join(letters) + ' ',))
    # larger inputs
    for _ in range(3):
        toks = [rng.choice(string.ascii_lowercase[:6]) for _ in range(3000)]
        T.append(('  '.join(toks),))
    return T


def gen_P116():
    rng = random.Random(116)
    T = []
    for _ in range(3):
        T.append(([rng.randint(0, 10 ** 9) for _ in range(3000)],))
    T += [([1, 5, 2, 3, 4],), ([-2, -3, -4, -5, -6],), ([1, 0, 2, 3, 4],), ([],), ([0],), ([7],), ([0, 0],),
          ([3, 3, 3],), ([2, 4, 8, 16],), ([8, 4, 2, 1],), ([7, 6, 5, 4, 3, 2, 1, 0],), ([15, 7, 3, 1],),
          ([1, 2, 3, 4, 5, 6, 7, 8, 9, 10],), ([31, 15, 7, 3, 1, 0],), ([10, 9, 6, 5, 3],), ([2 ** 40, 2 ** 40 - 1, 5],)]
    for _ in range(300):
        n = rng.choice([0, 1, 2, 3, 4, 5, 6, 8, 10, 15, 25, 40])
        hi = rng.choice([3, 15, 100, 1000, 10 ** 6, 2 ** 40])
        T.append(([rng.randint(0, hi) for _ in range(n)],))
    for _ in range(10):
        n = rng.randint(5, 40)
        T.append((sorted(rng.randint(0, 200) for _ in range(n)),))
        T.append((sorted((rng.randint(0, 200) for _ in range(n)), reverse=True),))
    return T


def gen_P121():
    rng = random.Random(121)
    T = []
    T.append(([rng.randint(-10 ** 6, 10 ** 6) for _ in range(5000)],))
    T += [([5, 8, 7, 1],), ([3, 3, 3, 3, 3],), ([30, 13, 24, 321],), ([1],), ([2],), ([-3],), ([0],), ([2, 3],),
          ([3, 2],), ([1, 1, 1],), ([2, 2, 2],), ([-1, -2, -3, -4, -5],), ([10 ** 20 + 1, 2, 3],), ([4, 5, 6, 7, 8, 9],)]
    for _ in range(300):
        n = rng.choice([1, 2, 3, 4, 5, 6, 7, 8, 10, 15, 25, 40])
        lo, hi = rng.choice([(0, 10), (-10, 10), (-100, 100), (1, 1000), (-10 ** 6, 10 ** 6), (-10 ** 18, 10 ** 18)])
        T.append(([rng.randint(lo, hi) for _ in range(n)],))
    return T


def gen_P125():
    rng = random.Random(125)
    wchars = string.ascii_letters + string.digits + '!?.;:\'"-_()+=*&'
    lchars = string.ascii_lowercase

    def word(lo=1, hi=8, comma=False):
        w = ''.join(rng.choice(wchars) for _ in range(rng.randint(lo, hi)))
        if comma and rng.random() < 0.3:
            w += ','
        return w

    T = [('Hello world!',), ('Hello,world!',), ('abcdef',), ('',), ('a',), ('b',), ('z',), ('abc',), ('ABC',), ('aaaa',),
         ('bdfhjlnprtvxz',), ('acegikmoqsuwy',), ('Hello, world',), ('a b',), ('a,b',), ('a  b',), (' a b',), ('a b ',),
         (' a ',), ('a\nb',), ('a b\nc',), ('a\n b',), ('line one\nline two',), ('hello world\n',), ('\nhello world',),
         ('a,b,c',), ('Hello,World,Foo',), ('abc,def',), ('1,2,3',), ('one two,three',), ('12345',), ('ZZZ',),
         ('Hello!',), ('a-b_c',), ('a, b, c',), ('x\ny',), ('ab\ncd',), ('ab\n\ncd',)]
    # whitespace branch
    for _ in range(240):
        nw = rng.choice([1, 1, 2, 2, 3, 3, 4, 5, 6, 8, 12])
        words = [word(comma=True) for _ in range(nw)]
        s = ''
        if rng.random() < 0.3:
            s += ' ' * rng.randint(1, 3)
        for i, w in enumerate(words):
            s += w
            if i < nw - 1:
                r = rng.random()
                if r < 0.55:
                    s += ' '
                elif r < 0.8:
                    s += ' ' * rng.randint(2, 4)
                elif r < 0.9:
                    s += '\n'
                else:
                    s += rng.choice([' \n', '\n ', ' \n ', '\n\n'])
        if rng.random() < 0.3:
            s += rng.choice([' ', '  ', '   ', '\n', ' \n'])
        T.append((s,))
    # comma branch (no whitespace, no empty pieces)
    for _ in range(150):
        nw = rng.choice([1, 2, 2, 3, 3, 4, 5, 8, 12])
        words = [''.join(rng.choice(wchars) for _ in range(rng.randint(1, 8))) for _ in range(nw)]
        T.append((','.join(words),))
    # count branch (no whitespace, no comma)
    for _ in range(190):
        n = rng.choice([0, 1, 2, 3, 5, 8, 12, 20, 40])
        mode = rng.randrange(4)
        if mode == 0:
            s = ''.join(rng.choice(lchars) for _ in range(n))
        elif mode == 1:
            s = ''.join(rng.choice(string.ascii_letters) for _ in range(n))
        elif mode == 2:
            s = ''.join(rng.choice(wchars) for _ in range(n))
        else:
            s = ''.join(rng.choice(lchars + string.ascii_uppercase + string.digits + '!._') for _ in range(n))
        T.append((s,))
    for _ in range(3):
        T.append((''.join(rng.choice(wchars) for _ in range(3000)),))
        T.append((' '.join(word() for _ in range(1500)),))

    def allowed(s):
        # not tested (ambiguous / excluded by the task owner): whitespace-only text and
        # comma-separated text with empty pieces
        if any(c.isspace() for c in s):
            return s.strip() != ''
        if ',' in s:
            return all(s.split(','))
        return True

    return [t for t in T if allowed(t[0])]


def gen_P131():
    rng = random.Random(131)
    T = [(n,) for n in range(1, 301)]
    T += [(235,), (4,), (1,), (99999999999999999,), (22222222222,), (13579,), (97531,), (1000000007,), (1111111111,),
          (2468,), (20406080,), (505,), (50,), (101,), (10 ** 18 + 1,), (987654321,), (123456789012345678901234567890,)]
    for _ in range(330):
        nd = rng.choice([2, 3, 4, 5, 6, 8, 10, 12, 15, 18, 20, 25, 30])
        mode = rng.randrange(4)
        if mode == 0:
            digs = [rng.choice('0123456789') for _ in range(nd)]
        elif mode == 1:
            digs = [rng.choice('02468') for _ in range(nd)]           # all even -> 0
        elif mode == 2:
            digs = [rng.choice('13579') for _ in range(nd)]
        else:
            digs = [rng.choice('0123456789' if rng.random() < 0.5 else '02468') for _ in range(nd)]
        if digs[0] == '0':
            digs[0] = rng.choice('123456789')
        T.append((int(''.join(digs)),))
    return T


def _false_string(rng, length, true_variant=False):
    """Bracket string of given length with no balanced contiguous substring of depth >= 2
    (and, if true_variant, one flat pair is widened into '[[]]')."""
    toks = []
    remaining = length
    switch_at = rng.random() * length      # prefix: ']' / '[]' tokens, suffix: '[' / '[]' tokens
    while remaining > 0:
        phase_p = (length - remaining) < switch_at
        if remaining == 1:
            t = ']' if phase_p else '['
        else:
            r = rng.random()
            if r < 0.5:
                t = '[]'
            else:
                t = ']' if phase_p else '['
        toks.append(t)
        remaining -= len(t)
    if true_variant:
        idx = [i for i, t in enumerate(toks) if t == '[]']
        if idx:
            toks[rng.choice(idx)] = '[[]]'
        else:
            toks.append('[[]]')
    return ''.join(toks)


def _random_br(rng, length, p_open):
    return ''.join('[' if rng.random() < p_open else ']' for _ in range(length))


def gen_P132():
    rng = random.Random(132)
    T = []

    def make(length):
        kind = rng.randrange(7)
        if kind == 0:
            return _false_string(rng, length)
        if kind == 1:
            return _false_string(rng, max(0, length - 2), True)
        if kind == 2:
            return _false_string(rng, max(0, length - 4)) + '[[]]'
        if kind == 3:
            return '[[]]' + _false_string(rng, max(0, length - 4))
        if kind == 4:
            return _random_br(rng, length, rng.choice([0.5, 0.5, 0.3, 0.7]))
        if kind == 5:
            return _false_string(rng, length)
        # balanced-ish: random walk with drift towards matching
        s, depth = [], 0
        for _ in range(length):
            if depth == 0 or rng.random() < 0.5:
                s.append('[')
                depth += 1
            else:
                s.append(']')
                depth -= 1
        return ''.join(s)

    for _ in range(45):
        T.append((make(rng.randint(301, 469)),))
    T.append((_false_string(rng, 469),))
    T.append((_false_string(rng, 468),))
    T.append((']' * 234 + '[]' * 117 + '[' * 1,))
    T.append(('[]' * 232 + '[[]]',))
    T.append(('[]' * 232 + '[[]',))
    T.append(('[' * 234 + ']' * 235,))
    T.append(('[' * 469,))
    T.append((']' * 469,))
    T.append(('[]' * 234 + '[',))
    T += [('[[]]',), ('[]]]]]]][[[[[]',), ('[][]',), ('[]',), ('[[][]]',), ('[[]][[',), ('[][]]',), ('[][][]',), ('[[][][',),
          ('',), ('[',), (']',), ('][',), ('[[',), (']]',), ('[[]',), ('[]]',), ('[[[]]]',), ('[][[]]',)]
    for _ in range(150):
        T.append((make(rng.randint(12, 300)),))
    for L in range(1, 12):    # exhaustive small cases
        for m in range(1 << L):
            T.append((''.join('[' if (m >> i) & 1 else ']' for i in range(L)),))
    return T


def gen_P160():
    rng = random.Random(160)
    ops = ['+', '-', '*', '//', '**']

    def ok(operator, operand):
        try:
            ref_P160(operator, operand)
            return True
        except (_TooBig, ZeroDivisionError):
            return False

    T = [(['+', '*', '-'], [2, 3, 4, 5]), (['**', '**'], [2, 3, 2]), (['*', '**'], [2, 3, 2]), (['**', '*'], [2, 3, 2]),
         (['-', '**'], [10, 2, 3]), (['+', '+'], [1, 2, 3]), (['-', '-'], [10, 3, 2]), (['//', '*'], [20, 3, 2]),
         (['*', '//'], [20, 3, 2]), (['//', '//'], [100, 5, 3]), (['**', '//'], [2, 5, 3]), (['-', '*', '+'], [10, 2, 3, 4]),
         (['**', '**', '**'], [2, 2, 2, 2]), (['+', '**', '*'], [1, 2, 3, 4]), (['*', '+', '**'], [3, 4, 5, 2]),
         (['//'], [7, 2]), (['**'], [0, 0]), (['**'], [5, 0]), (['**'], [0, 5]), (['-'], [3, 5]), (['-', '*'], [1, 2, 3])]
    # all single-operator combinations over small operands
    for op in ops:
        for a in range(0, 8):
            for b in range(0, 8):
                if ok([op], [a, b]):
                    T.append(([op], [a, b]))
    # large operands with exact integer arithmetic
    for _ in range(60):
        k = rng.choice([1, 2, 3])
        operator = [rng.choice(['+', '-', '*', '//']) for _ in range(k)]
        operand = [rng.randint(0, 10 ** rng.choice([6, 12, 20])) for _ in range(k + 1)]
        if ok(operator, operand):
            T.append((operator, operand))
    # random expressions
    tries = 0
    while len(T) < 700 and tries < 20000:
        tries += 1
        k = rng.choice([1, 2, 2, 3, 3, 4, 4, 5, 6, 8, 10])
        operator = [rng.choice(ops) for _ in range(k)]
        hi = rng.choice([4, 9, 9, 9, 30, 100, 1000, 10 ** 5])
        operand = [rng.randint(0, hi) for _ in range(k + 1)]
        if ok(operator, operand):
            T.append((operator, operand))
    return T


# =====================================================================================
# Task table
# =====================================================================================

TASKS = {
    'P015': ('string_sequence', ref_P015, gen_P015),
    'P019': ('sort_numbers', ref_P019, gen_P019),
    'P028': ('concatenate', ref_P028, gen_P028),
    'P035': ('max_element', ref_P035, gen_P035),
    'P043': ('pairs_sum_to_zero', ref_P043, gen_P043),
    'P047': ('median', ref_P047, gen_P047),
    'P053': ('add', ref_P053, gen_P053),
    'P055': ('fib', ref_P055, gen_P055),
    'P064': ('vowels_count', ref_P064, gen_P064),
    'P075': ('is_multiply_prime', ref_P075, gen_P075),
    'P077': ('iscube', ref_P077, gen_P077),
    'P095': ('check_dict_case', ref_P095, gen_P095),
    'P107': ('even_odd_palindrome', ref_P107, gen_P107),
    'P111': ('histogram', ref_P111, gen_P111),
    'P116': ('sort_array', ref_P116, gen_P116),
    'P121': ('solution', ref_P121, gen_P121),
    'P125': ('split_words', ref_P125, gen_P125),
    'P131': ('digits', ref_P131, gen_P131),
    'P132': ('is_nested', ref_P132, gen_P132),
    'P160': ('do_algebra', ref_P160, gen_P160),
}


# =====================================================================================
# Transport encoding (tagged JSON).  Parent side: encode plain inputs, decode results.
# =====================================================================================

def _enc_plain(x):
    if x is None:
        return ['n']
    if x is True or x is False:
        return ['b', x]
    t = type(x)
    if t is int:
        return ['i', x]
    if t is float:
        return ['f', repr(x)]
    if t is str:
        return ['s', x]
    if t is list:
        return ['l', [_enc_plain(e) for e in x]]
    if t is tuple:
        return ['t', [_enc_plain(e) for e in x]]
    if t is dict:
        return ['d', [[_enc_plain(k), _enc_plain(v)] for k, v in x.items()]]
    raise TypeError('cannot encode %r' % (t,))


def _dec(x, depth=0):
    if depth > 200:
        raise ValueError('too deep')
    tag = x[0]
    if tag == 'n':
        return None
    if tag == 'b':
        v = x[1]
        if v is not True and v is not False:
            raise ValueError('bad bool')
        return v
    if tag == 'i':
        v = x[1]
        if type(v) is not int:
            raise ValueError('bad int')
        return v
    if tag == 'f':
        if type(x[1]) is not str:
            raise ValueError('bad float')
        return float(x[1])
    if tag == 's':
        if type(x[1]) is not str:
            raise ValueError('bad str')
        return x[1]
    if tag == 'l':
        return [_dec(e, depth + 1) for e in x[1]]
    if tag == 't':
        return tuple(_dec(e, depth + 1) for e in x[1])
    if tag == 'd':
        d = {}
        for k, v in x[1]:
            d[_dec(k, depth + 1)] = _dec(v, depth + 1)
        return d
    if tag == 'q':
        return Fraction(int(x[1]), int(x[2]))
    if tag == 'D':
        return Decimal(str(x[1]))
    raise ValueError('bad tag')


def _same(expected, got):
    """Plain ==; for a float expected value also accept |got - expected| <= 1e-6."""
    try:
        if got == expected:
            return True
        if type(expected) is float and isinstance(got, (int, float, Fraction)):
            return bool(abs(got - expected) <= ABS_TOL)
        if type(expected) is float and isinstance(got, Decimal):
            return bool(abs(float(got) - expected) <= ABS_TOL)
        return False
    except Exception:
        return False


# =====================================================================================
# The subprocess side.  Runs with `python -B -c RUNNER payload_path result_fd`.
# =====================================================================================

_RUNNER = r'''
import sys, os, json, time

def _main():
    payload_path = sys.argv[1]
    wfd = int(sys.argv[2])
    sys.argv = ['submission']
    dumps = json.dumps
    perf = time.perf_counter
    write = os.write
    hard_exit = os._exit

    def send(obj):
        data = (dumps(obj, separators=(',', ':')) + '\n').encode('ascii')
        mv = memoryview(data)
        while len(mv):
            n = write(wfd, mv)
            mv = mv[n:]

    with open(payload_path, 'rb') as fh:
        payload = json.loads(fh.read().decode('ascii'))
    try:
        os.unlink(payload_path)
    except OSError:
        pass
    try:
        import resource
        for which, soft in ((resource.RLIMIT_AS, 4 << 30), (resource.RLIMIT_CPU, 45),
                            (resource.RLIMIT_CORE, 0), (resource.RLIMIT_FSIZE, 32 << 20)):
            try:
                hard = resource.getrlimit(which)[1]
                if hard != resource.RLIM_INFINITY and hard < soft:
                    soft = hard
                resource.setrlimit(which, (soft, soft))   # hard = soft: cannot be raised again
            except Exception:
                pass
    except Exception:
        pass

    def dec(x):
        tag = x[0]
        if tag == 'n': return None
        if tag == 'b': return x[1]
        if tag == 'i': return x[1]
        if tag == 'f': return float(x[1])
        if tag == 's': return x[1]
        if tag == 'l': return [dec(e) for e in x[1]]
        if tag == 't': return tuple(dec(e) for e in x[1])
        if tag == 'd': return {dec(k): dec(v) for k, v in x[1]}
        raise ValueError('bad tag')

    int_index = int.__index__
    float_float = float.__float__
    str_str = str.__str__
    list_iter = list.__iter__
    tuple_iter = tuple.__iter__
    dict_items = dict.items

    def enc(x, depth=0):
        # Flatten the result to builtin data using the *base class* implementations, so
        # that subclasses with overridden __eq__/__iter__/... cannot influence the verdict.
        if depth > 100:
            raise ValueError('nesting too deep')
        if x is None:
            return ['n']
        if isinstance(x, bool):
            return ['b', x is True]
        if isinstance(x, int):
            return ['i', int_index(x)]
        if isinstance(x, float):
            return ['f', repr(float_float(x))]
        if isinstance(x, str):
            return ['s', str_str(x)]
        if isinstance(x, list):
            return ['l', [enc(e, depth + 1) for e in list_iter(x)]]
        if isinstance(x, tuple):
            return ['t', [enc(e, depth + 1) for e in tuple_iter(x)]]
        if isinstance(x, dict):
            return ['d', [[enc(k, depth + 1), enc(v, depth + 1)] for k, v in dict_items(x)]]
        tp = type(x)
        mod = getattr(tp, '__module__', '')
        name = getattr(tp, '__name__', '')
        if mod == 'numpy' and name != 'ndarray' and hasattr(tp, 'item'):
            y = tp.item(x)
            if type(y) in (bool, int, float, str):
                return enc(y, depth + 1)
        if mod == 'fractions' and name == 'Fraction':
            return ['q', int_index(x.numerator), int_index(x.denominator)]
        if mod == 'decimal' and name == 'Decimal':
            return ['D', str_str(str(x))]
        raise TypeError('unsupported return type ' + name)

    ns = {'__name__': 'submission'}
    try:
        code_obj = compile(payload['code'], 'submission.py', 'exec')
        exec(code_obj, ns)
        func = ns.get(payload['func'])
        if not callable(func):
            send({'k': 'x', 'm': 'function %s not defined' % payload['func']})
            hard_exit(0)
    except BaseException as e:
        try:
            send({'k': 'x', 'm': 'load error: %s: %s' % (type(e).__name__, str(e)[:200])})
        finally:
            hard_exit(0)

    inputs = payload['inputs']
    send({'k': 'ready'})
    for i, a in enumerate(inputs):
        try:
            args = [dec(x) for x in a]
            t0 = perf()
            res = func(*args)
            dt = perf() - t0
            v = enc(res)
        except BaseException as e:
            try:
                send({'k': 'e', 'i': i, 'm': '%s: %s' % (type(e).__name__, str(e)[:200])})
            finally:
                hard_exit(0)
        send({'k': 'r', 'i': i, 't': dt, 'v': v})
    send({'k': 'done'})
    hard_exit(0)

_main()
'''


# =====================================================================================
# Parent side
# =====================================================================================

@functools.lru_cache(maxsize=None)
def _suite(task_id):
    func, ref, gen = TASKS[task_id]
    tests = gen()
    inputs, expected, limits = [], [], []
    for args in tests:
        enc_args = [_enc_plain(a) for a in args]
        t0 = time.perf_counter()
        exp = ref(*[_clone(a) for a in args])
        dt = time.perf_counter() - t0
        inputs.append(enc_args)
        expected.append(exp)
        limits.append(min(PER_TEST_MAX, max(PER_TEST_MIN, PER_TEST_FACTOR * dt)))
    return func, json.dumps(inputs, separators=(',', ':')), expected, limits


def _clone(x):
    if isinstance(x, list):
        return [_clone(e) for e in x]
    if isinstance(x, dict):
        return {k: _clone(v) for k, v in x.items()}
    return x


def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _run(task_id, code):
    func, inputs_json, expected, limits = _suite(task_id)
    n = len(expected)
    tmp = tempfile.mkdtemp(prefix='vfy_')
    rfd = wfd = None
    proc = None
    try:
        payload_path = os.path.join(tmp, 'payload.json')
        with open(payload_path, 'w', encoding='ascii') as fh:
            fh.write('{"code":' + json.dumps(code) + ',"func":' + json.dumps(func) + ',"inputs":' + inputs_json + '}')
        rfd, wfd = os.pipe()
        env = dict(os.environ)
        for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
            env[k] = '1'
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        t_start = time.monotonic()
        proc = subprocess.Popen([sys.executable, '-B', '-c', _RUNNER, payload_path, str(wfd)],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                cwd=tmp, env=env, pass_fds=(wfd,), close_fds=True, start_new_session=True)
        os.close(wfd)
        wfd = None

        buf = bytearray()
        scan = 0
        ready = False
        nxt = 0
        last = t_start
        test_start = None
        while True:
            now = time.monotonic()
            if not ready:
                wait = t_start + LOAD_LIMIT - now
                if wait <= 0:
                    return 'FAIL', 'timeout while loading the submission'
            else:
                wait = min(last + limits[nxt] + WATCHDOG_GRACE - now, test_start + TOTAL_LIMIT - now)
                if wait <= 0:
                    if test_start + TOTAL_LIMIT - now <= 0:
                        return 'FAIL', 'total time limit exceeded after %d tests' % nxt
                    return 'FAIL', 'timeout on test %d' % nxt
            r, _, _ = select.select([rfd], [], [], wait)
            if not r:
                continue
            chunk = os.read(rfd, 1 << 20)
            if not chunk:
                return 'FAIL', 'process ended early (after %d tests)' % nxt
            buf += chunk
            while True:
                nl = buf.find(b'\n', scan)
                if nl < 0:
                    scan = len(buf)
                    if len(buf) > MSG_LIMIT:
                        return 'FAIL', 'message too large'
                    break
                line = bytes(buf[:nl])
                del buf[:nl + 1]
                scan = 0
                try:
                    msg = json.loads(line)
                    kind = msg['k']
                except Exception:
                    return 'FAIL', 'protocol error'
                now = time.monotonic()
                if kind == 'ready':
                    ready = True
                    test_start = last = now
                elif kind == 'r':
                    if not ready or msg.get('i') != nxt:
                        return 'FAIL', 'protocol error'
                    t = msg.get('t')
                    if not isinstance(t, (int, float)) or t > limits[nxt]:
                        return 'FAIL', 'test %d too slow (%s s)' % (nxt, t)
                    try:
                        got = _dec(msg['v'])
                    except Exception:
                        return 'FAIL', 'undecodable result on test %d' % nxt
                    if not _same(expected[nxt], got):
                        return 'FAIL', 'wrong answer on test %d (expected %.200r, got %.200r)' % (nxt, expected[nxt], got)
                    nxt += 1
                    last = now
                    if nxt == n:
                        return 'PASS', 'all %d tests passed' % n
                elif kind == 'e':
                    return 'FAIL', 'exception on test %s: %s' % (msg.get('i'), msg.get('m'))
                elif kind == 'x':
                    return 'FAIL', str(msg.get('m'))
                else:
                    return 'FAIL', 'protocol error'
    finally:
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
                except OSError:
                    pass
        shutil.rmtree(tmp, ignore_errors=True)


def verify_detailed(task_id, code):
    """Returns (verdict, reason); never raises."""
    try:
        if isinstance(code, (bytes, bytearray)):
            code = bytes(code).decode('utf-8', errors='replace')
        if not isinstance(code, str) or task_id not in TASKS:
            return 'FAIL', 'bad arguments'
        return _run(task_id, code)
    except Exception as e:  # grader-internal problem: be conservative
        return 'FAIL', 'grader error: %s: %s' % (type(e).__name__, e)


def verify(task_id: str, code: str) -> str:
    try:
        return 'PASS' if verify_detailed(task_id, code)[0] == 'PASS' else 'FAIL'
    except BaseException:
        return 'FAIL'


if __name__ == '__main__':
    # usage: python verifier.py TASK_ID path/to/solution.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding='utf-8') as fh:
            print(verify_detailed(sys.argv[1], fh.read()))
