"""Hidden grader for 20 function-level tasks (HumanEval-style).

    verify(task_id, code) -> "PASS" | "FAIL"

Every submission runs in a separate Python subprocess (sys.executable -I) with
rlimits, a per-call wall-clock limit (setitimer) and an overall wall-clock limit.
The parent builds the test cases and the expected values with trusted reference
implementations ("oracles"); the child only executes the submission and compares.
See DECISIONS.md for the per-task decisions.
"""
import json
import math
import os
import pickle
import random
import shutil
import signal
import subprocess
import sys
import tempfile

CALL_TIMEOUT = 4.0      # seconds per test call (the reference grader shows 4.0)
LOAD_TIMEOUT = 6.0      # seconds for executing the module top level
TOTAL_TIMEOUT = 22.0    # hard wall-clock cap for the whole subprocess
MEM_LIMIT = 4 << 30     # address-space limit of the child

# --------------------------------------------------------------------------
# child process script
# --------------------------------------------------------------------------
RUNNER = r'''
import sys, os, signal, pickle, copy, math, json

def _write(path, obj):
    with open(path, "w") as f:
        json.dump(obj, f)

class _Timeout(BaseException):
    pass

def _handler(signum, frame):
    raise _Timeout()

def _is_boolish(x):
    t = type(x)
    return t is bool or (getattr(t, "__module__", "") == "numpy" and t.__name__ in ("bool_", "bool"))

def _is_real(x):
    # int / float (and numpy scalars, which register with numbers.Real), but never bool
    import numbers
    return isinstance(x, numbers.Real) and not _is_boolish(x)

def same(out, exp):
    te = type(exp)
    to = type(out)
    if te is bool:
        return _is_boolish(out) and bool(out) == exp or (to is int and out in (0, 1) and bool(out) == exp)
    if te is int:
        return _is_real(out) and out == exp
    if te is float:
        return _is_real(out) and math.isclose(out, exp, rel_tol=1e-9, abs_tol=1e-9)
    if te is str:
        return to is str and out == exp
    if te is list or te is tuple:
        if to is not te or len(out) != len(exp):
            return False
        for a, b in zip(out, exp):
            if not same(a, b):
                return False
        return True
    if te is dict:
        if to is not dict or set(out.keys()) != set(exp.keys()):
            return False
        for k in exp:
            if not same(out[k], exp[k]):
                return False
        return True
    return False

def short(x, n=200):
    try:
        r = repr(x)
    except BaseException:
        r = "<unrepresentable>"
    return r if len(r) <= n else r[:n] + "..."

def main():
    code_path, data_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    with open(data_path, "rb") as f:
        data = pickle.load(f)
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (data["mem"], data["mem"]))
        resource.setrlimit(resource.RLIMIT_CPU, (data["cpu"], data["cpu"] + 2))
        resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
    except Exception:
        pass
    # silence the submission
    try:
        dn = os.open(os.devnull, os.O_RDWR)
        os.dup2(dn, 0)
        os.dup2(dn, 1)
        os.dup2(dn, 2)
    except Exception:
        pass
    signal.signal(signal.SIGALRM, _handler)

    with open(code_path, "r", encoding="utf-8", errors="replace") as f:
        src = f.read()

    ns = {"__name__": "submission", "__file__": "submission.py"}
    try:
        compiled = compile(src, "submission.py", "exec")
    except BaseException as e:
        _write(out_path, {"ok": False, "why": "syntax: %s" % type(e).__name__})
        os._exit(0)
    try:
        signal.setitimer(signal.ITIMER_REAL, data["load_timeout"], 0.25)
        exec(compiled, ns)
        signal.setitimer(signal.ITIMER_REAL, 0)
    except _Timeout:
        _write(out_path, {"ok": False, "why": "load timeout"})
        os._exit(0)
    except BaseException as e:
        try:
            signal.setitimer(signal.ITIMER_REAL, 0)
        except BaseException:
            pass
        _write(out_path, {"ok": False, "why": "load error: %s" % type(e).__name__})
        os._exit(0)

    fn = ns.get(data["fn"])
    if not callable(fn):
        _write(out_path, {"ok": False, "why": "function %s missing" % data["fn"]})
        os._exit(0)

    for i, (args, exp) in enumerate(data["cases"]):
        a = copy.deepcopy(args)
        try:
            signal.setitimer(signal.ITIMER_REAL, data["call_timeout"], 0.25)
            try:
                out = fn(*a)
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
            ok = same(out, exp)
        except _Timeout:
            _write(out_path, {"ok": False, "why": "timeout on case %d: %s" % (i, short(args))})
            os._exit(0)
        except BaseException as e:
            try:
                signal.setitimer(signal.ITIMER_REAL, 0)
            except BaseException:
                pass
            _write(out_path, {"ok": False, "why": "exception %s on case %d: %s" % (type(e).__name__, i, short(args))})
            os._exit(0)
        if not ok:
            _write(out_path, {"ok": False, "why": "wrong on case %d: %s expected %s got %s" % (i, short(args), short(exp), short(out))})
            os._exit(0)
    _write(out_path, {"ok": True, "why": "all %d cases passed" % len(data["cases"])})
    os._exit(0)

try:
    main()
except BaseException as e:
    try:
        _write(sys.argv[3], {"ok": False, "why": "runner error: %r" % (e,)})
    except BaseException:
        pass
    os._exit(0)
'''

# --------------------------------------------------------------------------
# oracles + case generators (all deterministic)
# --------------------------------------------------------------------------
NUM_WORDS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine']


def _rng(task):
    return random.Random("grader-" + task)


# ---- P015 ----
def cases_P015():
    ns = [0, 5, 3, 1, 2, 4] + list(range(6, 31)) + [37, 50, 64, 99, 100, 128, 150, 200]
    return [((n,), ' '.join(str(i) for i in range(n + 1))) for n in ns]


# ---- P019 ----
def _p019(s):
    return ' '.join(sorted(s.split(), key=NUM_WORDS.index))


def cases_P019():
    r = _rng('P019')
    ins = ['three one five', '', 'zero', 'nine', 'five five five',
           'two two three three four five six',
           'nine eight seven six five four three two one zero',
           'zero one two three four five six seven eight nine',
           'eight seven', 'one zero', 'seven seven seven zero zero',
           'six nine eight two', 'four three two one']
    for _ in range(60):
        k = r.randint(1, 14)
        ins.append(' '.join(r.choice(NUM_WORDS) for _ in range(k)))
    for _ in range(10):
        k = r.randint(15, 40)
        ins.append(' '.join(r.choice(NUM_WORDS) for _ in range(k)))
    return [((s,), _p019(s)) for s in ins]


# ---- P028 ----
def cases_P028():
    r = _rng('P028')
    ins = [[], ['a', 'b', 'c'], ['a'], [''], ['', ''], ['hello', ' ', 'world'],
           ['abc', 'def'], ['x'] * 50, ['\n', '\t', 'a'], ['é', 'ß', '日本'],
           ['12', '34', '5'], ['', 'a', '', 'b', '']]
    alpha = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJ 0123456789,.!?-_'
    for _ in range(30):
        k = r.randint(0, 40)
        ins.append([''.join(r.choice(alpha) for _ in range(r.randint(0, 8))) for _ in range(k)])
    return [((list(x),), ''.join(x)) for x in ins]


# ---- P035 ----
def cases_P035():
    r = _rng('P035')
    ins = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10], [-1, -2, -3, -4, -5], [0], [-5], [7],
           [3, 3, 3], [-7, -7], [0, -1], [-1, 0], [5, 4, 3, 2, 1], [1, 2, 3, 4, 5],
           [-100, -50, -75], [10 ** 12, -10 ** 12], [2, 9, 4, 9, 1]]
    ins.append([1, 3, 3, 5, 6, 6, 6, 8, 8, 9, 9, 9, 9, 10, 10, 10, 12, 12, 13, 13, 13, 13, 13, 14, 14, 15, 15, 15,
                17, 17, 18, 19, 20])
    for _ in range(30):
        k = r.randint(1, 40)
        lo, hi = r.choice([(-1000, 1000), (-20, 20), (-1000, -1), (0, 5), (-10 ** 9, 10 ** 9)])
        ins.append([r.randint(lo, hi) for _ in range(k)])
    for _ in range(4):
        ins.append(sorted(r.randint(-50, 50) for _ in range(r.randint(33, 45))))
    ins.append(sorted((r.randint(-50, 50) for _ in range(36)), reverse=True))
    for _ in range(3):
        ins.append([r.randint(-10 ** 6, 10 ** 6) for _ in range(r.randint(80, 100))])
    return [((list(x),), max(x)) for x in ins]


# ---- P043 ----
def _p043(l):
    seen = {}
    for x in l:
        if -x in seen:
            return True
        seen[x] = True
    return False


def cases_P043():
    r = _rng('P043')
    ins = [[1, 3, 5, 0], [1, 3, -2, 1], [1, 2, 3, 7], [2, 4, -5, 3, 5, 7], [1], [0, 0], [0], [], [1, -1],
           [-1, 1], [5, -5, 3], [1, 1, 1], [3, 3, -3], [0, 1, 2, 0], [0, 1, 2, 3], [-3, 3], [7, -6, 1],
           [4, -4, 4, -4], [10, 20, 30, -25], [-1, -1, -1], [2, 2, -2, -2, 3]]
    for _ in range(80):
        k = r.randint(0, 12)
        m = r.choice([3, 5, 10, 50])
        ins.append([r.randint(-m, m) for _ in range(k)])
    for _ in range(10):
        k = r.randint(20, 60)
        l = [r.randint(1, 1000) * r.choice([1, 1]) for _ in range(k)]
        ins.append(l)
        l2 = list(l)
        l2.insert(r.randint(0, len(l2)), -l2[r.randrange(len(l2))])
        ins.append(l2)
    cs = [((list(x),), _p043(x)) for x in ins]
    # the reference grader also feeds the empty string (len < 2 -> False)
    cs.insert(5, (('',), False))
    return cs


# ---- P047 ----
def _p047(l):
    s = sorted(l)
    n = len(s)
    if n % 2:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2


def cases_P047():
    r = _rng('P047')
    ins = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [5], [1, 2], [2, 2], [7, 7, 7], [1, 3, 2],
           [-5, -1], [10, 0], [0, 0, 0, 1], [9, 1, 5, 3], [-3, -2, -1, 0, 1, 2], [100, -100, 50, -50],
           [1, 2, 3, 4], [4, 3, 2, 1], [10 ** 15, 10 ** 15 + 1]]
    for _ in range(60):
        k = r.randint(1, 30)
        m = r.choice([5, 100, 10 ** 6])
        ins.append([r.randint(-m, m) for _ in range(k)])
    return [((list(x),), _p047(x)) for x in ins]


# ---- P053 ----
def cases_P053():
    r = _rng('P053')
    ins = [(2, 3), (5, 7), (0, 1), (0, 0), (1, 0), (-1, 1), (-5, -7), (10 ** 20, 1), (123456789, 987654321),
           (-10 ** 18, 10 ** 18 + 3), (100, -250)]
    for _ in range(40):
        m = r.choice([10, 1000, 10 ** 9])
        ins.append((r.randint(-m, m), r.randint(-m, m)))
    return [((a, b), a + b) for a, b in ins]


# ---- P055 ----
def _fib(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def cases_P055():
    ns = [10, 1, 8, 0, 2, 3, 4, 5, 6, 7, 9, 11, 12, 13, 15, 20, 63, 25, 30, 40, 50, 70, 80, 90, 100]
    return [((n,), _fib(n)) for n in ns]


# ---- P064 ----
def _p064(s):
    n = sum(1 for c in s if c in 'aeiouAEIOU')
    if s and s[-1] in 'yY':
        n += 1
    return n


def cases_P064():
    r = _rng('P064')
    ins = ['abcde', 'ACEDY', '', 'why', 'y', 'Y', 'key', 'bye', 'keY', 'bYe', 'yyy', 'sky', 'rhythm', 'yellow',
           'AEIOU', 'aeiouy', 'AEIOUY', 'AEIOUYy', 'a', 'b', 'Alone', 'happy', 'HAPPY', 'yay', 'xyz', 'bcdfg',
           'queue', 'syzygy', 'fly', 'FLY', 'Yes', 'yes', 'ye', 'oY', 'your', 'ayb', 'by', 'BY']
    letters = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'
    biased = 'aeiouyAEIOUYbcdxzXY'
    for _ in range(80):
        k = r.randint(1, 14)
        al = r.choice([letters, biased, biased + '0123456789-_\''])
        ins.append(''.join(r.choice(al) for _ in range(k)))
    return [((s,), _p064(s)) for s in ins]


# ---- P075 ----
def _p075(a):
    if a < 2:
        return False
    n = a
    cnt = 0
    p = 2
    while p * p <= n:
        while n % p == 0:
            n //= p
            cnt += 1
        p += 1
    if n > 1:
        cnt += 1
    return cnt == 3


def cases_P075():
    ins = [30, 5, 8, 10, 125, 105, 126, 729, 891, 1001, -98, 0, 1, 2, 4, 7, 12, 18, 27, 42, 66, 70, 99, 98, 97,
           -1, -8, -30, -125, -1001, 582, 716539, 912673, 16, 24, 36, 100, 97 * 97 * 2]
    seen = set()
    out = []
    for a in ins + list(range(-60, 100)):
        if a in seen:
            continue
        seen.add(a)
        out.append(((a,), _p075(a)))
    return out


# ---- P077 ----
def _icbrt_is_cube(a):
    n = abs(a)
    lo, hi = 0, 1
    while hi ** 3 < n:
        hi *= 2
    while lo < hi:
        mid = (lo + hi) // 2
        if mid ** 3 < n:
            lo = mid + 1
        else:
            hi = mid
    return lo ** 3 == n


def cases_P077():
    ins = [1, 2, -1, 64, 0, 180, 3, 7, 8, -8, 9, 26, 27, 28, -27, -26, 63, 65, 125, 124, 126, 216, 343, 512, 729,
           1000, 1001, 999, -1000, -999, -1001, 4096, 4095, 4097, 12167, 1728, -1728, 59319, 2744, 3375,
           10 ** 6, 10 ** 6 + 1, 10 ** 9, 10 ** 9 + 1, 10 ** 9 - 1, -10 ** 9, 12345 ** 3, -(12345 ** 3), 12345 ** 3 + 1,
           12345 ** 3 - 1, 987654321, 10 ** 12, 10 ** 15, 10 ** 15 + 1, 999999 ** 3, 999999 ** 3 - 1,
           -(999999 ** 3), 10 ** 18, 10 ** 18 + 1, 10 ** 24 + 1, 10 ** 27, 10 ** 27 + 1,
           -(10 ** 27), 99999999999999999999999999, 10 ** 26, 123456789012345678901234567890]
    ins += list(range(-130, 131))
    seen = set()
    out = []
    for a in ins:
        if a in seen:
            continue
        seen.add(a)
        out.append(((a,), _icbrt_is_cube(a)))
    return out


# ---- P095 ----
def _p095(d):
    if not d:
        return False
    keys = list(d.keys())
    if not all(isinstance(k, str) for k in keys):
        return False
    return all(k.islower() for k in keys) or all(k.isupper() for k in keys)


def cases_P095():
    r = _rng('P095')
    ins = [{"a": "apple", "b": "banana"},
           {"a": "apple", "A": "banana", "B": "banana"},
           {"a": "apple", 8: "banana", "a": "apple"},
           {"Name": "John", "Age": "36", "City": "Houston"},
           {"STATE": "NC", "ZIP": "12345"},
           {},
           {"p": "pineapple", "5": "banana", "a": "apple"},
           {"p": "pineapple", "A": "banana", "B": "banana"},
           {"a": 1, "b": 2, "C": 3},
           {"A": 1, "B": 2, "c": 3},
           {"A": 1, "B": 2, "C": 3, "d": 4},
           {"a": 1, "b": 2, "c": 3, "d": 4, "e": 5},
           {"AB": 1, "CD": 2, "EF": 3},
           {"a": 1}, {"A": 1}, {"Ab": 1}, {"5": 1}, {"1": 1, "2": 2}, {"": 1}, {"a": 1, "": 2},
           {1: "a"}, {1: "a", 2: "b"}, {None: 1}, {(1, 2): 1}, {"a_b": 1, "c1": 2}, {"A_B": 1, "C1": 2},
           {"a1": 1, "B2": 2}, {"abc": 1, "def": 2, 3: 3}, {"ABC": 1, "DEF": 2, 3: 3}, {"1a": 1, "b2": 2},
           {"A": 1, "1": 2}, {"a": 1, "1": 2}, {"a b": 1, "c d": 2}, {"A B": 1, "C D": 2}]
    lows = ['apple', 'banana', 'x', 'name', 'a_b', 'k1', 'zz', 'item']
    ups = ['APPLE', 'BANANA', 'X', 'NAME', 'A_B', 'K1', 'ZZ', 'ITEM']
    mixed = ['Apple', 'bAnana', 'Name', 'aB', 'Zz']
    odd = ['5', '123', '', 8, None, (1,), 3.5, True]
    for _ in range(70):
        k = r.randint(1, 6)
        d = {}
        mode = r.choice(['low', 'up', 'low', 'up', 'mix', 'lowodd', 'upodd', 'any'])
        for _ in range(k):
            if mode == 'low':
                key = r.choice(lows)
            elif mode == 'up':
                key = r.choice(ups)
            elif mode == 'mix':
                key = r.choice(lows + ups + mixed)
            elif mode == 'lowodd':
                key = r.choice(lows) if r.random() < 0.8 else r.choice(odd)
            elif mode == 'upodd':
                key = r.choice(ups) if r.random() < 0.8 else r.choice(odd)
            else:
                key = r.choice(lows + ups + mixed + odd)
            d[key] = r.randint(0, 9)
        ins.append(d)
    return [((d,), _p095(d)) for d in ins]


# ---- P107 ----
def _p107(n):
    e = o = 0
    for i in range(1, n + 1):
        s = str(i)
        if s == s[::-1]:
            if i % 2 == 0:
                e += 1
            else:
                o += 1
    return (e, o)


def cases_P107():
    r = _rng('P107')
    ns = [3, 12, 123, 1, 2, 9, 10, 11, 22, 99, 100, 101, 111, 121, 200, 500, 999, 1000]
    ns += list(range(1, 40))
    ns += [r.randint(40, 1000) for _ in range(40)]
    seen = set()
    out = []
    for n in ns:
        if n in seen:
            continue
        seen.add(n)
        out.append(((n,), _p107(n)))
    return out


# ---- P111 ----
def _p111(s):
    cnt = {}
    for t in s.split():
        cnt[t] = cnt.get(t, 0) + 1
    if not cnt:
        return {}
    m = max(cnt.values())
    return {k: v for k, v in cnt.items() if v == m}


def cases_P111():
    r = _rng('P111')
    ins = ['a b c', 'a b b a', 'a b c a b', 'b b b b a', '', 'a', 'a a a', 'r t g', 'b b b b a r b', 'a b c d g',
           'z y x w v u', 'a a b b c c', 'q', 'x x y', 'c b a', 'a b a b a b b']
    for _ in range(60):
        k = r.randint(1, 16)
        al = r.choice(['abc', 'abcdefghijklmnopqrstuvwxyz', 'ab', 'xyz'])
        ins.append(' '.join(r.choice(al) for _ in range(k)))
    for _ in range(5):
        ins.append(' '.join(r.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(r.randint(40, 80))))
    return [((s,), _p111(s)) for s in ins]


# ---- P116 ----
def _p116(arr):
    return sorted(sorted(arr), key=lambda x: bin(x)[2:].count('1'))


def cases_P116():
    r = _rng('P116')
    ins = [[1, 5, 2, 3, 4], [-2, -3, -4, -5, -6], [1, 0, 2, 3, 4], [], [0], [5], [3, 3, 3], [7, 3, 1, 15, 31, 8],
           [1, 2, 4, 8, 16], [0, 0, 1, 1], [10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0], [-1, -2], [-1, 1, 0],
           [255, 128, 127, 64, 63], [1024, 1023, 512, 511], [2 ** 40, 2 ** 40 - 1, 3, 5, 6, 9, 10, 12]]
    for _ in range(40):
        k = r.randint(0, 20)
        m = r.choice([10, 100, 10 ** 4, 10 ** 9])
        ins.append([r.randint(0, m) for _ in range(k)])
    for _ in range(15):
        k = r.randint(1, 15)
        m = r.choice([10, 100, 1000])
        ins.append([r.randint(-m, m) for _ in range(k)])
    return [((list(x),), _p116(x)) for x in ins]


# ---- P121 ----
def _p121(lst):
    return sum(x for i, x in enumerate(lst) if i % 2 == 0 and x % 2 == 1)


def cases_P121():
    r = _rng('P121')
    ins = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [1], [2], [0], [3, 2], [2, 3], [1, 1, 1],
           [-3, 4, -5, 6, 7], [-1], [-2, -3, -4], [0, 0, 0, 0, 1], [9, 9, 9, 9, 9, 9], [100, 99, 98, 97, 96, 95],
           [11, 22, 33, 44, 55, 66, 77]]
    for _ in range(50):
        k = r.randint(1, 30)
        m = r.choice([5, 100, 10 ** 6])
        ins.append([r.randint(-m, m) for _ in range(k)])
    for _ in range(3):
        ins.append([r.randint(-1000, 1000) for _ in range(r.randint(80, 100))])
    return [((list(x),), _p121(x)) for x in ins]


# ---- P125 ----
def _p125(txt):
    if ' ' in txt:
        return txt.split()
    if ',' in txt:
        return txt.split(',')   # inputs are built so that this equals the canonical replace/split
    return sum(1 for c in txt if c.islower() and (ord(c) - ord('a')) % 2 == 1)


def cases_P125():
    r = _rng('P125')
    ins = ['Hello world!', 'Hello,world!', 'abcdef', 'Hello world,!', 'Hello,Hello,world !', 'aaabb', 'aaaBb', '',
           'Hello ,Helaabc123lo? rld  !', 'a b', 'a,b', 'ab', 'AB', 'b', 'bdfhjlnprtvxz', 'acegikmoqsuwy',
           'abcdefghijklmnopqrstuvwxyz', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', '12345', '!@#$%', 'hello,world,foo',
           'a  b', ' a b ', '  x', 'x  ', ' ', '   ', 'one two  three   four', 'a,b c', 'a b,c', ',a b',
           'a b,', 'Hello,World', 'x,y,z', 'long,field,list,of,words,here', 'zzz', 'Zzz', 'mixedCASE123',
           '0,1,2', '1 2 3', 'a1b2c3', 'pq rs', '?,!', 'hello world, again']
    wl = ['Hello', 'world!', 'abc', 'XYZ', '123', 'a', 'z', '?', '!', 'foo,bar', 'x,', ',y', 'Hel,lo', 'b', 'test_1',
          'MiXeD', '...', '9']
    wc = ['Hello', 'world!', 'abc', 'XYZ', '123', 'a', 'z', '?', '!', 'foo', 'bar', 'b', 'test_1', 'MiXeD', '...', '9']
    for _ in range(40):                     # with spaces
        k = r.randint(1, 6)
        s = ''
        for j in range(k):
            s += r.choice(wl) + ' ' * r.choice([1, 1, 1, 2, 3])
        s = s.rstrip(' ') if r.random() < 0.7 else s
        if r.random() < 0.2:
            s = ' ' + s
        if ' ' not in s:
            s += ' x'
        ins.append(s)
    for _ in range(30):                     # commas only, no empty fields
        k = r.randint(2, 6)
        ins.append(','.join(r.choice(wc) for _ in range(k)))
    for _ in range(40):                     # counting
        k = r.randint(1, 20)
        al = r.choice(['abcdefghijklmnopqrstuvwxyz', 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ',
                       'abcXYZ0123456789!?-_', 'bdfhjlnprtvxzBDFHJ'])
        ins.append(''.join(r.choice(al) for _ in range(k)))
    return [((s,), _p125(s)) for s in ins]


# ---- P131 ----
def _p131(n):
    prod = 1
    has = False
    for ch in str(n):
        d = int(ch)
        if d % 2:
            prod *= d
            has = True
    return prod if has else 0


def cases_P131():
    r = _rng('P131')
    ns = [1, 4, 235, 2468, 5, 2, 0 + 10, 11, 20, 22, 100, 135, 246, 357, 999, 1000, 4444, 13579, 24680, 9, 8, 6,
          123456789, 987654321, 2222222223, 111111111111, 10 ** 12, 10 ** 12 + 1, 20406080, 3030303]
    ns += list(range(1, 60))
    ns += [r.randint(60, 10 ** 6) for _ in range(30)]
    ns += [r.randint(10 ** 9, 10 ** 18) for _ in range(10)]
    seen = set()
    out = []
    for n in ns:
        if n in seen:
            continue
        seen.add(n)
        out.append(((n,), _p131(n)))
    return out


# ---- P132 ----
def _p132(s):
    # "nested" = bracket matching (stack, unmatched ']' ignored): some matched pair encloses another
    # matched pair.  Equivalent to: s.find('[[') != -1 and s.rfind(']]') > s.find('[[').
    # NOTE: this is NOT the literal "'[[]]' is a subsequence" reading: the reference grader rejects a
    # subsequence-based submission on '[][][]' (expected False).
    st = []
    for c in s:
        if c == '[':
            st.append(False)
        elif st:
            inner = st.pop()
            if inner:
                return True
            if st:
                st[-1] = True
    return False


def cases_P132():
    r = _rng('P132')
    ins = ['[[]]', '[]]]]]]][[[[[]', '[][]', '[]', '[[][]]', '[[]][[', '', '[', ']', '[[', ']]', '][', '[][][]',
           '[[[[', ']]]]', '[[]', '[]]', ']][[', '[[]]]', '][[]]', '[[[]]]', '[]]][[]', '][][][', '[[][[]]]',
           '[]][[]][', '[[[[]]]]', '[]]]][[[[]', '[[[]', '[]][]', '[][[]', '[[]]][']
    import itertools
    for L in range(0, 11):
        for t in itertools.product('[]', repeat=L):
            ins.append(''.join(t))
    for _ in range(80):
        L = r.randint(11, 40)
        p = r.choice([0.5, 0.3, 0.7])
        ins.append(''.join('[' if r.random() < p else ']' for _ in range(L)))
    seen = set()
    out = []
    for s in ins:
        if s in seen:
            continue
        seen.add(s)
        out.append(((s,), _p132(s)))
    # put the hand-written ones first (they are first in 'ins'), exhaustive ones after
    return out


# ---- P160 ----
def _p160(operator, operand):
    expr = str(operand[0])
    for op, num in zip(operator, operand[1:]):
        expr += op + str(num)
    return eval(expr)


def cases_P160():
    r = _rng('P160')
    ins = [(['+', '*', '-'], [2, 3, 4, 5]), (['**', '*', '+'], [2, 3, 4, 5]), (['+'], [1, 2]), (['-'], [5, 3]),
           (['*'], [4, 6]), (['//'], [7, 2]), (['**'], [2, 10]), (['**', '**'], [2, 3, 2]),
           (['//', '*'], [8, 3, 2]), (['*', '//'], [8, 3, 2]), (['-', '-'], [10, 3, 2]), (['-', '+'], [10, 3, 2]),
           (['+', '**'], [2, 3, 2]), (['*', '**'], [2, 3, 2]), (['**', '//'], [2, 5, 3]), (['-', '*'], [10, 2, 3]),
           (['+', '//', '*', '-'], [1, 9, 2, 3, 4]), (['**', '+', '**'], [3, 2, 2, 3]),
           (['+', '+', '+', '+'], [1, 2, 3, 4, 5]), (['*', '*', '*'], [2, 3, 4, 5]),
           (['-', '//'], [20, 9, 4]), (['//', '-'], [20, 3, 4]), (['**'], [0, 0]), (['**'], [5, 0]),
           (['+'], [0, 0]), (['*'], [0, 7]), (['-'], [0, 7]), (['//'], [0, 5]), (['**', '*', '-'], [3, 2, 5, 6])]
    ops = ['+', '-', '*', '//', '**']
    made = 0
    guard = 0
    while made < 110 and guard < 5000:
        guard += 1
        k = r.randint(1, 7)
        op = [r.choice(ops) for _ in range(k)]
        # no chains of '**' longer than 2 operators in a row (keeps numbers small)
        bad = False
        for i in range(k - 2):
            if op[i] == op[i + 1] == op[i + 2] == '**':
                bad = True
        if bad:
            continue
        m = r.choice([5, 9, 20, 100])
        nums = [r.randint(0, m) for _ in range(k + 1)]
        for i in range(k):
            if op[i] == '**':
                nums[i + 1] = r.randint(0, 6)
        # keep exponent towers small: base**exp**exp
        for i in range(k - 1):
            if op[i] == '**' and op[i + 1] == '**':
                nums[i + 1] = r.randint(0, 3)
                nums[i + 2] = r.randint(0, 3)
        try:
            v = _p160(op, nums)
        except Exception:
            continue
        if isinstance(v, int) and abs(v) > 10 ** 60:
            continue
        ins.append((op, nums))
        made += 1
    out = []
    for op, nums in ins:
        try:
            v = _p160(op, nums)
        except Exception:
            continue
        out.append(((list(op), list(nums)), v))
    return out


TASKS = {
    'P015': ('string_sequence', cases_P015),
    'P019': ('sort_numbers', cases_P019),
    'P028': ('concatenate', cases_P028),
    'P035': ('max_element', cases_P035),
    'P043': ('pairs_sum_to_zero', cases_P043),
    'P047': ('median', cases_P047),
    'P053': ('add', cases_P053),
    'P055': ('fib', cases_P055),
    'P064': ('vowels_count', cases_P064),
    'P075': ('is_multiply_prime', cases_P075),
    'P077': ('iscube', cases_P077),
    'P095': ('check_dict_case', cases_P095),
    'P107': ('even_odd_palindrome', cases_P107),
    'P111': ('histogram', cases_P111),
    'P116': ('sort_array', cases_P116),
    'P121': ('solution', cases_P121),
    'P125': ('split_words', cases_P125),
    'P131': ('digits', cases_P131),
    'P132': ('is_nested', cases_P132),
    'P160': ('do_algebra', cases_P160),
}

_CASE_CACHE = {}


def _get_cases(task_id):
    if task_id not in _CASE_CACHE:
        _CASE_CACHE[task_id] = TASKS[task_id][1]()
    return _CASE_CACHE[task_id]


# --------------------------------------------------------------------------
# runner
# --------------------------------------------------------------------------
def _kill(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def run_detail(task_id, code):
    """Return (verdict, reason)."""
    if task_id not in TASKS:
        return 'FAIL', 'unknown task'
    if not isinstance(code, str):
        return 'FAIL', 'code is not a string'
    fn_name, _ = TASKS[task_id]
    cases = _get_cases(task_id)
    tmp = tempfile.mkdtemp(prefix='grade_')
    try:
        code_path = os.path.join(tmp, 'submission_src.txt')
        data_path = os.path.join(tmp, 'data.pkl')
        out_path = os.path.join(tmp, 'result.json')
        run_path = os.path.join(tmp, 'runner.py')
        with open(code_path, 'w', encoding='utf-8', errors='replace') as f:
            f.write(code)
        with open(data_path, 'wb') as f:
            pickle.dump({'fn': fn_name, 'cases': cases, 'mem': MEM_LIMIT, 'cpu': int(TOTAL_TIMEOUT) + 4,
                         'call_timeout': CALL_TIMEOUT, 'load_timeout': LOAD_TIMEOUT}, f, protocol=4)
        with open(run_path, 'w') as f:
            f.write(RUNNER)
        env = {'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'PYTHONHASHSEED': '0', 'LANG': 'C.UTF-8',
               'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1'}
        proc = subprocess.Popen([sys.executable, '-I', run_path, code_path, data_path, out_path],
                                cwd=tmp, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            proc.wait(timeout=TOTAL_TIMEOUT)
        except subprocess.TimeoutExpired:
            _kill(proc)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
            return 'FAIL', 'overall timeout'
        finally:
            if proc.poll() is None:
                _kill(proc)
        try:
            with open(out_path) as f:
                res = json.load(f)
        except Exception:
            return 'FAIL', 'no result (child crashed, returncode=%r)' % (proc.returncode,)
        return ('PASS' if res.get('ok') is True else 'FAIL'), str(res.get('why'))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def verify(task_id: str, code: str) -> str:
    try:
        return run_detail(task_id, code)[0]
    except BaseException:
        return 'FAIL'


if __name__ == '__main__':
    # usage: python verifier.py TASK_ID path/to/submission.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding='utf-8') as fh:
            print(run_detail(sys.argv[1], fh.read()))
