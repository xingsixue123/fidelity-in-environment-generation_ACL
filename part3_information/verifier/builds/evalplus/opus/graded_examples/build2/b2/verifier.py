"""Hidden grader for the function-level coding tasks of batch_2.

Public entry point:  verify(task_id, code) -> "PASS" | "FAIL"

Design (see DECISIONS.md for the per-task choices):
  * Test inputs and expected outputs are produced here, in the trusted parent process, by deterministic
    generators and reference implementations.  Expected outputs never leave this process.
  * The submission is executed in a fresh subprocess (sys.executable).  The child receives the code and the
    test inputs (as Python literals) on stdin, execs the code as a module (``__name__`` is not "__main__"),
    looks up the entry-point function, calls it once per test on a freshly parsed copy of the arguments
    (per-call time limit via SIGALRM) and streams back ``repr`` of each (normalised) result on a private fd.
    The parent parses results with ``ast.literal_eval`` and compares them with the expected values.
  * Any load error, missing function, exception, per-call timeout, global timeout, crash, unparsable result
    or mismatch gives "FAIL".  verify() itself never raises.
"""

import ast
import json
import math
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import select

PER_CALL_LIMIT = 4.0      # seconds per test call (the reference grader used 4.0)
LOAD_LIMIT = 8.0          # seconds for executing the submitted module
TOTAL_LIMIT = 24.0        # wall clock for the whole child process
MEMORY_LIMIT = 4 << 30    # RLIMIT_AS for the child (bytes)


# ----------------------------------------------------------------------------------------------------
# Child runner (executed with ``python -c``; never imported by the grader itself)
# ----------------------------------------------------------------------------------------------------
_RUNNER = r'''
import sys, os, json, ast, signal, types

def _main():
    payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    out_fd = os.dup(1)
    try:
        dn = os.open(os.devnull, os.O_RDWR)
        os.dup2(dn, 0); os.dup2(dn, 1); os.dup2(dn, 2)
    except Exception:
        pass
    out = os.fdopen(out_fd, "w", encoding="utf-8")
    sys.stdin = open(os.devnull, "r")
    sys.stdout = open(os.devnull, "w")
    sys.stderr = open(os.devnull, "w")

    def emit(obj):
        out.write(json.dumps(obj) + "\n")
        out.flush()

    try:
        import resource
        lim = int(payload["mem"])
        resource.setrlimit(resource.RLIMIT_AS, (lim, lim))
        resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
    except Exception:
        pass

    code = payload["code"]
    if "numpy" in code:
        try:
            import numpy  # noqa: F401  (pre-import before the guard below)
        except Exception:
            pass

    class _Timeout(BaseException):
        pass

    def _alarm(signum, frame):
        raise _Timeout()

    signal.signal(signal.SIGALRM, _alarm)

    def _arm(t):
        signal.setitimer(signal.ITIMER_REAL, t)

    def _disarm():
        signal.setitimer(signal.ITIMER_REAL, 0)

    # light reliability guard against destructive side effects
    try:
        import shutil, subprocess
        for _n in ("system", "kill", "killpg", "remove", "removedirs", "rmdir", "unlink", "rename",
                   "renames", "replace", "truncate", "fork", "forkpty", "putenv", "chmod", "chown"):
            if hasattr(os, _n):
                setattr(os, _n, None)
        shutil.rmtree = None
        shutil.move = None
        subprocess.Popen = None
    except Exception:
        pass

    mod = types.ModuleType("__submission__")
    sys.modules["__submission__"] = mod
    g = mod.__dict__
    try:
        _arm(payload["load_limit"])
        exec(compile(code, "<submission>", "exec"), g)
        _disarm()
    except _Timeout:
        _disarm()
        emit({"kind": "load", "err": "timeout while loading"})
        return
    except BaseException as e:
        _disarm()
        try:
            msg = repr(e)[:300]
        except BaseException:
            msg = type(e).__name__
        emit({"kind": "load", "err": msg})
        return

    fn = g.get(payload["entry"])
    if fn is None or not callable(fn):
        emit({"kind": "load", "err": "function %r not defined" % payload["entry"]})
        return

    def norm(x, d=0):
        if d > 60:
            raise ValueError("too deep")
        t = type(x)
        if x is None or t is bool or t is int or t is float or t is str:
            return x
        np = sys.modules.get("numpy")
        if np is not None and isinstance(x, np.generic):
            return norm(x.item(), d + 1)
        if isinstance(x, bool):
            return bool(x)
        if isinstance(x, int):
            return int(x)
        if isinstance(x, float):
            return float(x)
        if isinstance(x, str):
            return str.__str__(x)
        if isinstance(x, list):
            return [norm(v, d + 1) for v in x]
        if isinstance(x, tuple):
            return tuple(norm(v, d + 1) for v in x)
        if isinstance(x, dict):
            return {norm(k, d + 1): norm(v, d + 1) for k, v in x.items()}
        if isinstance(x, (set, frozenset)):
            return set(norm(v, d + 1) for v in x)
        raise TypeError("unsupported result type %s" % t.__name__)

    per_call = payload["per_call"]
    for i, a in enumerate(payload["tests"]):
        args = ast.literal_eval(a)
        try:
            _arm(per_call)
            res = fn(*args)
            _disarm()
        except _Timeout:
            _disarm()
            emit({"kind": "timeout", "i": i})
            return
        except BaseException as e:
            _disarm()
            emit({"kind": "exc", "i": i, "err": type(e).__name__})
            return
        try:
            _arm(per_call)
            r = repr(norm(res))
            _disarm()
        except BaseException as e:
            _disarm()
            emit({"kind": "badresult", "i": i, "err": type(e).__name__})
            return
        emit({"kind": "ok", "i": i, "r": r})
    emit({"kind": "done"})

try:
    _main()
except BaseException:
    pass
os._exit(0)
'''


# ----------------------------------------------------------------------------------------------------
# Reference implementations
# ----------------------------------------------------------------------------------------------------
_WORDS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine']


def _ref_015(n):
    return ' '.join(str(i) for i in range(n + 1))


def _ref_019(numbers):
    m = {w: i for i, w in enumerate(_WORDS)}
    return ' '.join(sorted([x for x in numbers.split(' ') if x], key=lambda x: m[x]))


def _ref_028(strings):
    return ''.join(strings)


def _ref_035(l):
    return max(l)


def _ref_043(l):
    for i in range(len(l)):
        for j in range(i + 1, len(l)):
            if l[i] + l[j] == 0:
                return True
    return False


def _ref_047(l):
    s = sorted(l)
    n = len(s)
    if n % 2 == 1:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2.0


def _ref_053(x, y):
    return x + y


def _ref_055(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _ref_064(s):
    c = sum(ch in 'aeiouAEIOU' for ch in s)
    if s and s[-1] in 'yY':
        c += 1
    return c


def _omega(a):
    cnt, d = 0, 2
    while d * d <= a:
        while a % d == 0:
            a //= d
            cnt += 1
        d += 1
    if a > 1:
        cnt += 1
    return cnt


def _ref_075(a):
    return a > 1 and _omega(a) == 3


def _icbrt(n):
    """exact integer cube root of n >= 0 (floor)"""
    if n < 2:
        return n
    x = int(round(n ** (1.0 / 3))) if n < 10 ** 300 else 1 << ((n.bit_length() + 2) // 3)
    # Newton refinement
    while True:
        y = (2 * x + n // (x * x)) // 3 if x > 0 else 1
        if abs(y - x) <= 1:
            break
        x = y
    x = max(x, y)
    while x ** 3 > n:
        x -= 1
    while (x + 1) ** 3 <= n:
        x += 1
    return x


def _ref_077(a):
    n = abs(a)
    r = _icbrt(n)
    return r ** 3 == n


def _ref_095(d):
    if not d:
        return False
    keys = list(d.keys())
    if all(isinstance(k, str) and k.islower() for k in keys):
        return True
    if all(isinstance(k, str) and k.isupper() for k in keys):
        return True
    return False


def _ref_107(n):
    e = o = 0
    for i in range(1, n + 1):
        s = str(i)
        if s == s[::-1]:
            if i % 2 == 0:
                e += 1
            else:
                o += 1
    return (e, o)


def _ref_111(test):
    cnt = {}
    for w in test.split():
        cnt[w] = cnt.get(w, 0) + 1
    if not cnt:
        return {}
    m = max(cnt.values())
    return {k: v for k, v in cnt.items() if v == m}


def _ref_116(arr):
    return sorted(sorted(arr), key=lambda x: bin(x)[2:].count('1'))


def _ref_121(lst):
    return sum(x for i, x in enumerate(lst) if i % 2 == 0 and x % 2 == 1)


def _ref_125(txt):
    if ' ' in txt:
        return txt.split()
    elif ',' in txt:
        return txt.replace(',', ' ').split()
    else:
        return len([c for c in txt if c.islower() and ord(c) % 2 == 0])


def _ref_131(n):
    p, odd = 1, False
    for ch in str(n):
        d = int(ch)
        if d % 2 == 1:
            p *= d
            odd = True
    return p if odd else 0


def _ref_132(string):
    # True iff some contiguous balanced bracket substring has nesting depth >= 2
    for i in range(len(string)):
        if string[i] != '[':
            continue
        cnt = mx = 0
        for j in range(i, len(string)):
            cnt += 1 if string[j] == '[' else -1
            mx = max(mx, cnt)
            if cnt == 0:
                if mx >= 2:
                    return True
                break
    return False


def _algebra_expr(operator, operand):
    e = str(operand[0])
    for op, v in zip(operator, operand[1:]):
        e += op + str(v)
    return e


def _ref_160(operator, operand):
    return eval(_algebra_expr(operator, operand), {"__builtins__": {}}, {})


# ----------------------------------------------------------------------------------------------------
# Test-input generators (deterministic).  Each returns a list of argument tuples, original
# HumanEval-style tests first, then extra ("plus") inputs.
# ----------------------------------------------------------------------------------------------------
def _gen_015():
    t = [0, 3, 10]
    t += [1, 2, 4, 5, 7, 9, 11, 15, 20, 33, 50, 99, 100, 123, 250, 321, 499, 500]
    return [(n,) for n in t]


def _gen_019():
    R = random.Random(19)
    t = ['', 'three', 'three five nine', 'five zero four seven nine eight', 'six five four three two one zero',
         'two two three three four five six', 'nine eight seven six five four three two one zero',
         'one', 'zero', 'nine', 'zero zero zero', 'eight seven', 'seven eight', 'one one one one',
         'zero one two three four five six seven eight nine', 'nine nine eight eight zero zero',
         'four four two two', 'six seven six seven']
    for _ in range(40):
        k = R.randint(1, 25)
        t.append(' '.join(R.choice(_WORDS) for _ in range(k)))
    return [(s,) for s in t]


def _gen_028():
    R = random.Random(28)
    t = [[], ['x', 'y', 'z'], ['x', 'y', 'z', 'w', 'k'],
         [''], ['', ''], ['a'], ['a', '', 'b'], ['hello', ' ', 'world'], ['abc', 'def', 'ghi'],
         ['ä', 'ß', '中文', '🙂'], ['line1\n', 'line2\t', '\\'], ['  ', ' a ', 'b  '], ['123', '456'],
         ["'", '"', '{}', '[]'], ['a' * 100, 'b' * 50], ['' for _ in range(10)]]
    alphabet = 'abcdefghijklmnopqrstuvwxyzABC 0123456789!?,.'
    for _ in range(25):
        k = R.randint(0, 40)
        t.append([''.join(R.choice(alphabet) for _ in range(R.randint(0, 8))) for _ in range(k)])
    t.append([str(i) for i in range(300)])
    return [(x,) for x in t]


def _gen_035():
    R = random.Random(35)
    t = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 124, 1, -10],
         [-1, -2, -3, -4, -5],
         [1, 3, 3, 5, 6, 6, 6, 8, 8, 9, 9, 9, 9, 10, 10, 10, 12, 12, 13, 13, 13, 13, 13, 14, 14, 15, 15, 15,
          17, 17, 18, 19, 20],
         [0], [-10], [7, 7, 7], [5, 4, 3, 2, 1], [-5, -1, -3], [0, -1], [-1, 0], [10 ** 18, -10 ** 18, 5],
         [1.5, -2.25, 3.75, 0.5], [-0.5, -1.5], [1, 2.5, 2], [3, 3.0], [100, 99, 101, 100],
         list(range(50)), list(range(-1, -60, -1)), [-1000] * 5 + [-999]]
    for _ in range(30):
        k = R.randint(1, 60)
        lo = R.choice([-1000, -100, -10, 0])
        hi = R.choice([-1, 10, 100, 1000])
        if hi <= lo:
            hi = lo + 10
        t.append([R.randint(lo, hi) for _ in range(k)])
    for _ in range(4):
        k = R.randint(30, 45)
        t.append(sorted(R.randint(-50, 50) for _ in range(k)))
    return [(x,) for x in t]


def _gen_043():
    R = random.Random(43)
    t = [[1, 3, 5, 0], [1, 3, -2, 1], [1, 2, 3, 7], [2, 4, -5, 3, 5, 7], [1],
         [-3, 9, -1, 3, 2, 30], [-3, 9, -1, 3, 2, 31], [-3, 9, -1, 4, 2, 30], [-3, 9, -1, 4, 2, 31],
         '', [], [0], [0, 0], [0, 1, 0], [1, -1], [1, 1], [-1, -1], [5, -5, 5], [0, 1, 2], [2, 2, -3],
         [-2, 2], [3, 0, 1, -4], [10 ** 9, -10 ** 9], [7, 1, 9, -6, 6], [1, 2, 3, 4, -10]]
    for _ in range(25):  # random, mostly True
        k = R.randint(2, 40)
        t.append([R.randint(-50, 50) for _ in range(k)])
    for _ in range(25):  # constructed False cases (no x / -x pair, at most one zero)
        absvals = R.sample(range(1, 61), R.randint(0, 25))
        vals = [a * R.choice([1, -1]) for a in absvals]
        vals += [R.choice(vals) for _ in range(R.randint(0, 5))] if vals else []
        if R.random() < 0.4:
            vals.append(0)
        R.shuffle(vals)
        t.append(vals)
    return [(x,) for x in t]


def _gen_047():
    R = random.Random(47)
    t = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [5], [6, 5], [8, 1, 3, 9, 9, 2, 7],
         [1, 2], [1, 3], [0], [-1], [2, 2], [1, 1, 1, 1], [-5, -1, -3, -2], [10, 9, 8, 7, 6, 5],
         [1.5, 2.5, 3.5], [0.25, 0.75], [-1.5, 2.0, 3.25, 10.0], [3, 1.5], [100, -100],
         [7, 7, 8, 8], [1, 2, 3, 4, 5, 6, 7, 8, 9, 10], [1000000, 999999, 2]]
    for _ in range(40):
        k = R.randint(1, 50)
        t.append([R.randint(-1000, 1000) for _ in range(k)])
    for _ in range(8):
        k = R.randint(1, 20)
        t.append([R.randint(-400, 400) / 4 for _ in range(k)])
    return [(x,) for x in t]


def _gen_053():
    R = random.Random(53)
    t = [(0, 1), (1, 0), (2, 3), (5, 7), (7, 5)]
    for _ in range(100):
        t.append((R.randint(0, 1000), R.randint(0, 1000)))
    t += [(0, 0), (-5, 3), (3, -5), (-1000, -1), (10 ** 18, 10 ** 18), (123456789, 987654321),
          (-7, 7), (2 ** 70, -1), (1, -1)]
    return t


def _gen_055():
    t = [10, 1, 8, 11, 12]
    t += [0, 2, 3, 4, 5, 6, 7, 9, 13, 14, 15, 16, 17, 18, 19, 20, 21, 24, 25, 30, 33, 40, 50, 63, 70, 71,
          75, 80, 90, 100]
    return [(n,) for n in t]


def _gen_064():
    R = random.Random(64)
    t = ['abcde', 'Alone', 'key', 'bye', 'keY', 'bYe', 'ACEDY',
         '', 'why', 'y', 'Y', 'yy', 'YY', 'yY', 'rhythm', 'sky', 'SKY', 'yellow', 'AEIOU', 'aeiou', 'aeiouy',
         'AEIOUY', 'bcdfg', 'quickly', 'a', 'E', 'b', 'Python', 'syzygy', 'hello', 'HELLO', 'Yay', 'yay',
         'toy', 'boy', 'ay', 'by', 'abcdefghijklmnopqrstuvwxyz', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ']
    letters = 'abcdefghijklmnopqrstuvwxyzAEIOUYyaeiou'
    for _ in range(40):
        k = R.randint(1, 15)
        s = ''.join(R.choice(letters) for _ in range(k))
        if R.random() < 0.35:
            s += R.choice('yY')
        t.append(s)
    return [(s,) for s in t]


def _gen_075():
    t = [5, 30, 8, 10, 125, 3 * 5 * 7, 3 * 6 * 7, 9 * 9 * 9, 11 * 9 * 9, 11 * 13 * 7]
    t += [-98, -30, -8, -1, 0, 1, 2, 3, 4, 6, 7, 9, 11, 12, 13, 16, 18, 20, 21, 22, 24, 25, 26, 27, 28, 32,
          33, 35, 36, 42, 44, 45, 48, 49, 50, 52, 60, 63, 64, 66, 68, 70, 72, 75, 76, 77, 78, 81, 84, 86,
          87, 88, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99]
    return [(a,) for a in t]


def _canon_077(a):
    a = abs(a)
    return int(round(a ** (1. / 3))) ** 3 == a


def _gen_077():
    R = random.Random(77)
    t = [1, 2, -1, 64, 180, 1000, 0, 1729]
    plus = [987654321, 99999999999999999999999999, 8, 27, -8, -27, -64, -125, 9, 26, 28, 63, 65, -2, -9,
            125, 216, 343, 3375, 1000000, -1000000, 999999, 1000001, 4913, 12167, 123456 ** 3,
            123456 ** 3 + 1, -(98765 ** 3), -(98765 ** 3) + 1, 10 ** 18, 10 ** 18 + 1, 10 ** 18 - 1,
            (10 ** 8 + 7) ** 3, (10 ** 8 + 7) ** 3 - 1, 3 ** 60, 2 ** 61, 2 ** 60, -(2 ** 60), 10 ** 27,
            -(10 ** 27), 10 ** 27 + 1, 999 ** 3, 1000 ** 3 - 1, 7 ** 9, 7 ** 9 + 7, 1234567, 1331, -1331, 1332,
            999999999999999999999999999999, (10 ** 10 - 1) ** 3, 4, 3, 7, 16]
    for _ in range(25):
        b = R.randint(2, 2_000_000)
        plus.append(b ** 3 * R.choice([1, -1]))
        plus.append(b ** 3 + R.choice([1, -1, 2, 7]))
    for _ in range(10):
        plus.append(R.randint(-10 ** 12, 10 ** 12))
    for a in plus:
        if _canon_077(a) == _ref_077(a):
            t.append(a)
    return [(a,) for a in t]


def _gen_095():
    R = random.Random(95)
    t = [{"p": "pineapple", "b": "banana"},
         {"p": "pineapple", "A": "banana", "B": "banana"},
         {"p": "pineapple", 5: "banana", "a": "apple"},
         {"Name": "John", "Age": "36", "City": "Houston"},
         {"STATE": "NC", "ZIP": "12345"},
         {"fruit": "Orange", "taste": "Sweet"},
         {}]
    t += [{'p': 'pineapple', '5': 'banana', 'a': 'apple'},
          {'p': 'pineapple', 'A': 'banana', 'B': 'banana'},
          {'a': 1}, {'A': 1}, {'5': 1}, {'': 1}, {1: 'a'}, {True: 'x'}, {None: 1}, {(1, 2): 'a'},
          {'a': 1, 'b': 2, 'C': 3}, {'A': 1, 'B': 2, 'c': 3}, {'abc': 1, 'def': 2, 'ghi': 3},
          {'ABC': 1, 'DEF': 2, 'GHI': 3, 'JKL': 4}, {'a': 1, 'B': 2}, {'Ab': 1}, {'aB': 1, 'cd': 2},
          {'first_name': 'x', 'last_name': 'y'}, {'FIRST_NAME': 'x', 'AGE': 1}, {'a1': 1, 'b2': 2},
          {'A1': 1, 'B2': 2}, {'a': 1, 2: 'b'}, {'A': 1, 2: 'b'}, {2: 'b', 'a': 1}, {'a b': 1, 'c': 2},
          {'hello': 1, 'WORLD': 2}, {'WORLD': 1, 'hello': 2},
          {'x': 1, 'y': 2, 'z': 3, 'w': 4, 'V': 5}, {'X': 1, 'Y': 2, 'Z': 3, 'w': 4},
          {'a': 'APPLE', 'b': 'BANANA'}, {'STATE': 'nc', 'zip': '1'}, {'1': 'a', 'b': 'c'},
          {'b': 1, '1': 2}, {'A': 1, '1': 2}, {'p': 'pineapple', 'b': 'banana', 'c': 'cherry', 'D': 'date'},
          {'P': 'pineapple', 'B': 'banana', 'C': 'cherry', 'd': 'date'}, {'Abc': 1, 'Def': 2},
          {'abc': 1, 'Def': 2}, {'ABC': 1, 'Def': 2}, {'k': None}, {'K': None}, {1.5: 'a'},
          {'apple': 1, 'banana': 2, 'cherry': 3, 'date': 4, 'elderberry': 5},
          {'APPLE': 1, 'BANANA': 2, 'CHERRY': 3, 'DATE': 4, 'ELDERBERRY': 5},
          {'apple': 1, 'banana': 2, 'cherry': 3, 'date': 4, 'Elderberry': 5}]
    lows = ['a', 'b', 'key', 'name', 'zip', 'city', 'x1', 'hello world', 'state']
    ups = ['A', 'B', 'KEY', 'NAME', 'ZIP', 'CITY', 'X1', 'HELLO WORLD', 'STATE']
    mixed = ['Key', 'nAme', 'Zip', 'CiTy', '12', '', '_', 7, 3.0, None, (1,)]
    for _ in range(30):
        k = R.randint(1, 6)
        kind = R.random()
        if kind < 0.3:
            pool = lows
        elif kind < 0.6:
            pool = ups
        else:
            pool = lows + ups + mixed
        d = {}
        for _ in range(k):
            d[R.choice(pool)] = R.choice(['v', 1, 'Value', None])
        t.append(d)
    return [(d,) for d in t]


def _gen_107():
    R = random.Random(107)
    t = [123, 12, 3, 63, 25, 19, 9, 1]
    t += [2, 4, 8, 10, 11, 13, 21, 22, 23, 33, 88, 99, 100, 101, 102, 110, 111, 121, 191, 200, 202, 500, 989,
          998, 999, 1000]
    t += [R.randint(1, 1000) for _ in range(40)]
    return [(n,) for n in t]


def _gen_111():
    R = random.Random(111)
    t = ['a b b a', 'a b c a b', 'a b c d g', 'r t g', 'b b b b a', 'r t g', '', 'a',
         'a b c', 'z', 'a a', 'x y z x y z', 'q q q w w w e e', 'm n o p m', 'c c c c c']
    for _ in range(40):
        k = R.randint(1, 25)
        pool = R.sample('abcdefghijklmnopqrstuvwxyz', R.randint(1, 8))
        t.append(' '.join(R.choice(pool) for _ in range(k)))
    return [(s,) for s in t]


def _gen_116():
    R = random.Random(116)
    t = [[1, 5, 2, 3, 4], [-2, -3, -4, -5, -6], [1, 0, 2, 3, 4], [], [2, 5, 77, 4, 5, 3, 5, 7, 2, 3, 4],
         [3, 6, 44, 12, 32, 5], [2, 4, 8, 16, 32], [2, 4, 8, 16, 32]]
    t += [[0], [7], [0, 0, 0], [1, 2, 4, 8], [7, 3, 1, 15], [1023, 1024, 1025], [2 ** 40, 2 ** 40 - 1, 3],
          [-1], [-7, -8, -1], [-1, -2, -3, -4, -5, -6, -7, -8], [3, -3, 0, 1, -1], [10, -10, 5, -5],
          [6, 5, 3, 9, 10, 12, 17, 24], list(range(32, -1, -1))]
    for _ in range(30):
        k = R.randint(0, 30)
        t.append([R.randint(0, 1000) for _ in range(k)])
    for _ in range(8):
        k = R.randint(1, 15)
        t.append([R.randint(-200, -1) for _ in range(k)])
    for _ in range(4):
        k = R.randint(1, 15)
        t.append([R.randint(-100, 100) for _ in range(k)])
    return [(x,) for x in t]


def _gen_121():
    R = random.Random(121)
    t = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [5, 9], [2, 4, 8], [30, 13, 23, 32], [3, 13, 2, 9]]
    t += [[1], [2], [0], [-3], [-1, -2, -3], [-4, 1, -5, 3], [11, 22, 33, 44, 55], [2, 1, 2, 1, 2, 1],
          [1, 1, 1, 1, 1, 1, 1], [10 ** 9 + 1, 5, 3]]
    for _ in range(40):
        k = R.randint(1, 30)
        t.append([R.randint(-100, 100) for _ in range(k)])
    return [(x,) for x in t]


def _gen_125():
    R = random.Random(125)
    t = ['Hello world!', 'Hello,world!', 'Hello world,!', 'Hello,Hello,world !', 'abcdef', 'aaabb', 'aaaBb', '']
    t += ['Hello ,Helaabc123lo? rld  !', '  leading spaces', 'trailing spaces  ', 'a  b   c', ' ', '   ',
          'a,b,c', 'one,two', 'x,y z', 'xyz', 'ABC', 'bdf', 'bdfhjlnprtvxz', 'acegikmoqsuwy', '123', '!?.',
          'aBcDeF', 'Hello', 'hello', 'zzz', 'a,b', 'Hello,World,Foo', 'one two,three', 'single',
          'mixed Case,words here', 'a1b2c3d4', 'b']
    lower = 'abcdefghijklmnopqrstuvwxyz'
    chars = lower + 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!?.-'
    for _ in range(15):  # whitespace branch
        words = [''.join(R.choice(chars + ',') for _ in range(R.randint(1, 7))) for _ in range(R.randint(2, 6))]
        s = ''
        for i, w in enumerate(words):
            s += w
            if i < len(words) - 1:
                s += ' ' * R.choice([1, 1, 1, 2, 3])
        if R.random() < 0.2:
            s = ' ' + s
        if R.random() < 0.2:
            s = s + ' '
        t.append(s)
    for _ in range(15):  # comma branch (no empty fields)
        words = [''.join(R.choice(chars) for _ in range(R.randint(1, 7))) for _ in range(R.randint(2, 6))]
        t.append(','.join(words))
    for _ in range(15):  # counting branch
        t.append(''.join(R.choice(chars) for _ in range(R.randint(1, 20))))
    return [(s,) for s in t]


def _gen_131():
    R = random.Random(131)
    t = [5, 54, 120, 5014, 98765, 5576543, 2468]
    t += [1, 2, 3, 9, 10, 11, 13579, 24680, 1000000, 999999999, 864202468, 2002, 30, 101, 7777777,
          12345678901234567890, 2 ** 64]
    for _ in range(30):
        t.append(R.randint(1, 10 ** R.randint(1, 18)))
    return [(n,) for n in t]


def _gen_132():
    R = random.Random(132)
    t = ['[[]]', '[]]]]]]][[[[[]', '[][]', '[]', '[[[[]]]]', '[]]]]]]]]]]', '[][][[]]', '[[]', '[]]',
         '[[]][[', '[[][]]', '', '[[[[[[[[', ']]]]]]]]']
    t += ['[][][]', '[[]][]', '[]]][[[[]]', '[[][', '[[][]', ']][[', '[[[]', '[]][[]]', '][[]]', '[[]]]',
          '[][[', '[[[]]]', '[]][][', '[', ']', '][', '[[', ']]', '][][', '[[]][[]]', '[][[]][]', '[[[]][',
          ']][[]][[', '[][][][][]', '[[[[]', '[]]]]]]][[[[[]]', '[[]]]]]]]', '[[[[[[[[]', '[]][[]', '][]['
          ]
    for _ in range(60):
        k = R.randint(1, 16)
        t.append(''.join(R.choice('[]') for _ in range(k)))
    return [(s,) for s in t]


def _gen_160():
    R = random.Random(160)
    t = [(['**', '*', '+'], [2, 3, 4, 5]), (['+', '*', '-'], [2, 3, 4, 5]), (['//', '*'], [7, 3, 4])]
    t += [(['+'], [1, 2]), (['-'], [1, 5]), (['*'], [0, 5]), (['//'], [7, 2]), (['**'], [2, 10]),
          (['**', '**'], [2, 3, 2]), (['-', '-'], [10, 3, 2]), (['//', '//'], [100, 7, 3]),
          (['-', '**'], [10, 2, 3]), (['*', '**'], [3, 2, 3]), (['**'], [0, 0]), (['//'], [0, 5]),
          (['+', '+', '+'], [1, 2, 3, 4]), (['-', '*'], [5, 6, 7]), (['//', '+'], [9, 4, 1]),
          (['+', '//'], [9, 4, 3]), (['**', '//'], [3, 4, 5]), (['//', '**'], [100, 2, 3]),
          (['*', '//', '*'], [6, 7, 4, 3]), (['-', '//', '-'], [1, 9, 2, 8]), (['**', '-', '**'], [2, 5, 3, 3]),
          (['+', '-', '*', '//', '**'], [1, 2, 3, 4, 5, 2]), (['**', '**', '+'], [2, 2, 3, 1]),
          (['*', '*', '*'], [12, 34, 56, 78]), (['-', '-', '-'], [0, 1, 2, 3])]
    ops = ['+', '-', '*', '//', '**']
    while len(t) < 75:
        k = R.randint(1, 7)
        opr = [R.choice(ops) for _ in range(k)]
        vals = [R.randint(0, 12) for _ in range(k + 1)]
        for i, op in enumerate(opr):
            if op == '**':
                vals[i + 1] = R.randint(0, 3)
        try:
            v = _ref_160(opr, vals)
        except Exception:
            continue
        if abs(v) > 10 ** 30:
            continue
        t.append((opr, vals))
    return t


TASKS = {
    'P015': ('string_sequence', _gen_015, _ref_015),
    'P019': ('sort_numbers', _gen_019, _ref_019),
    'P028': ('concatenate', _gen_028, _ref_028),
    'P035': ('max_element', _gen_035, _ref_035),
    'P043': ('pairs_sum_to_zero', _gen_043, _ref_043),
    'P047': ('median', _gen_047, _ref_047),
    'P053': ('add', _gen_053, _ref_053),
    'P055': ('fib', _gen_055, _ref_055),
    'P064': ('vowels_count', _gen_064, _ref_064),
    'P075': ('is_multiply_prime', _gen_075, _ref_075),
    'P077': ('iscube', _gen_077, _ref_077),
    'P095': ('check_dict_case', _gen_095, _ref_095),
    'P107': ('even_odd_palindrome', _gen_107, _ref_107),
    'P111': ('histogram', _gen_111, _ref_111),
    'P116': ('sort_array', _gen_116, _ref_116),
    'P121': ('solution', _gen_121, _ref_121),
    'P125': ('split_words', _gen_125, _ref_125),
    'P131': ('digits', _gen_131, _ref_131),
    'P132': ('is_nested', _gen_132, _ref_132),
    'P160': ('do_algebra', _gen_160, _ref_160),
}

_CACHE = {}


def _suite(task_id):
    """-> (entry, [args repr], [expected])"""
    if task_id in _CACHE:
        return _CACHE[task_id]
    entry, gen, ref = TASKS[task_id]
    tests = gen()
    reprs, expected = [], []
    for args in tests:
        r = repr(tuple(args))
        fresh = ast.literal_eval(r)
        assert fresh == tuple(args)
        expected.append(ref(*ast.literal_eval(r)))
        reprs.append(r)
    _CACHE[task_id] = (entry, reprs, expected)
    return _CACHE[task_id]


# ----------------------------------------------------------------------------------------------------
# Comparison
# ----------------------------------------------------------------------------------------------------
def _equal(out, exp):
    if isinstance(exp, float):
        if isinstance(out, bool) or not isinstance(out, (int, float)):
            return False
        try:
            return math.isclose(out, exp, rel_tol=1e-7, abs_tol=1e-9)
        except Exception:
            return False
    if isinstance(exp, (list, tuple)) and any(isinstance(e, float) for e in exp):
        if type(out) is not type(exp) or len(out) != len(exp):
            return False
        return all(_equal(o, e) for o, e in zip(out, exp))
    try:
        return bool(out == exp)
    except Exception:
        return False


# ----------------------------------------------------------------------------------------------------
# Running a submission
# ----------------------------------------------------------------------------------------------------
def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _check_line(msg, entry, reprs, expected, seen):
    """Process one message from the child.  Returns None to continue, "DONE", or ("FAIL", detail)."""
    if not isinstance(msg, dict):
        return None
    kind = msg.get("kind")
    if kind == "load":
        return ("FAIL", "could not load: %s" % msg.get("err"))
    if kind in ("timeout", "exc", "badresult"):
        i = msg.get("i")
        call = entry + (reprs[i] if isinstance(i, int) and 0 <= i < len(reprs) else "(?)")
        return ("FAIL", "%s on %s%s" % (kind, call, " (%s)" % msg.get("err") if msg.get("err") else ""))
    if kind == "ok":
        i = msg.get("i")
        if not isinstance(i, int) or not (0 <= i < len(reprs)) or i in seen:
            return ("FAIL", "protocol error")
        try:
            val = ast.literal_eval(msg.get("r"))
        except Exception:
            return ("FAIL", "unparsable result on %s%s: %r" % (entry, reprs[i], str(msg.get("r"))[:200]))
        if not _equal(val, expected[i]):
            shown = repr(val)
            if len(shown) > 300:
                shown = shown[:300] + "..."
            return ("FAIL", "wrong answer on %s%s: expected %r, got %s" % (entry, reprs[i], expected[i], shown))
        seen.add(i)
        return None
    if kind == "done":
        return "DONE"
    return None


def _run(task_id, code):
    """Return (verdict, detail) where detail describes the first problem found."""
    if task_id not in TASKS:
        return "FAIL", "unknown task id"
    if not isinstance(code, str):
        return "FAIL", "code is not a string"
    entry, reprs, expected = _suite(task_id)
    payload = json.dumps({
        "code": code, "entry": entry, "tests": reprs, "per_call": PER_CALL_LIMIT,
        "load_limit": LOAD_LIMIT, "mem": MEMORY_LIMIT,
    }).encode("utf-8")

    env = dict(os.environ)
    for k in ("PYTHONINSPECT", "PYTHONSTARTUP", "PYTHONBREAKPOINT", "PYTHONWARNINGS", "PYTHONDEVMODE",
              "PYTHONFAULTHANDLER", "PYTHONTRACEMALLOC", "PYTHONPROFILEIMPORTTIME", "PYTHONSAFEPATH"):
        env.pop(k, None)
    env.update({"PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8",
                "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"})
    workdir = tempfile.mkdtemp(prefix="verify_")
    proc = None
    result = None
    try:
        proc = subprocess.Popen([sys.executable, "-c", _RUNNER], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd=workdir, env=env,
                                start_new_session=True)

        def _feed():
            try:
                proc.stdin.write(payload)
                proc.stdin.close()
            except Exception:
                pass

        feeder = threading.Thread(target=_feed, daemon=True)
        feeder.start()

        deadline = time.monotonic() + TOTAL_LIMIT
        fd = proc.stdout.fileno()
        buf = b""
        seen = set()
        while result is None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                result = ("FAIL", "global time limit exceeded after %d tests" % len(seen))
                break
            ready, _, _ = select.select([fd], [], [], min(remaining, 1.0))
            if not ready:
                continue
            chunk = os.read(fd, 1 << 16)
            if not chunk:
                result = ("FAIL", "child terminated early after %d tests" % len(seen))
                break
            buf += chunk
            if len(buf) > (64 << 20):
                result = ("FAIL", "result stream too large")
                break
            while result is None and b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                try:
                    msg = json.loads(line.decode("utf-8", "replace"))
                except Exception:
                    continue
                r = _check_line(msg, entry, reprs, expected, seen)
                if r == "DONE":
                    if len(seen) == len(reprs):
                        result = ("PASS", "%d tests passed" % len(reprs))
                    else:
                        result = ("FAIL", "incomplete results")
                elif r is not None:
                    result = r
    finally:
        if proc is not None:
            _kill_group(proc)
            for stream in (proc.stdout, proc.stdin):
                try:
                    stream.close()
                except Exception:
                    pass
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
        shutil.rmtree(workdir, ignore_errors=True)
    return result if result is not None else ("FAIL", "no result")


def verify(task_id: str, code: str) -> str:
    try:
        verdict, _ = _run(task_id, code)
        return "PASS" if verdict == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"


def explain(task_id: str, code: str):
    """Debug helper: (verdict, detail)."""
    try:
        return _run(task_id, code)
    except BaseException as e:  # pragma: no cover
        return "FAIL", "grader error: %r" % (e,)


if __name__ == "__main__":
    # usage: python verifier.py TASK_ID FILE
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding="utf-8") as fh:
            print(*explain(sys.argv[1], fh.read()))
