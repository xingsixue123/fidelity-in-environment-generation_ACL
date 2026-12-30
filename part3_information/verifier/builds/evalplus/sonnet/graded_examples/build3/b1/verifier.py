"""Hidden grader for the function-level tasks (see DECISIONS.md).

    verify(task_id, code) -> "PASS" | "FAIL"

Every submission runs in its own subprocess (sys.executable) in a scratch
directory.  The parent process only builds tests (reference implementations
live here, in the parent), writes them to disk, and reads back a one-line
verdict.  The submission is executed exactly as submitted: nothing from the
task header (imports, helper functions) is injected.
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

PER_CALL_LIMIT = 4.0      # seconds per test call (the reference grader used 4.0)
TOTAL_LIMIT = 24.0        # wall clock for the whole subprocess

# ---------------------------------------------------------------------------
# Runner (executed in the subprocess)
# ---------------------------------------------------------------------------
RUNNER = r'''
import sys, os, json, ast, signal, time, math

def main():
    tmp, token = sys.argv[1], sys.argv[2]
    resf = os.path.join(tmp, "result.txt")

    def emit(s):
        with open(resf, "a") as f:
            f.write(s + "\n")

    try:
        import resource
        for lim, val in ((resource.RLIMIT_AS, 8 << 30), (resource.RLIMIT_FSIZE, 64 << 20),
                         (resource.RLIMIT_CORE, 0)):
            try:
                resource.setrlimit(lim, (val, val))
            except Exception:
                pass
    except Exception:
        pass

    spec = json.load(open(os.path.join(tmp, "spec.json"), encoding="utf-8"))
    fname = spec["func"]
    per_call = spec["per_call"]
    tests = [(ast.literal_eval(t["a"]), ast.literal_eval(t["e"]), t.get("k", "eq")) for t in spec["tests"]]
    code = open(os.path.join(tmp, "_gr_sub.py"), "rb").read().decode("utf-8", "surrogatepass")

    devnull = open(os.devnull, "w")
    sys.stdout = devnull
    sys.stderr = devnull

    class _Timeout(BaseException):
        pass

    def on_alarm(signum, frame):
        raise _Timeout()
    signal.signal(signal.SIGALRM, on_alarm)

    # watchdog: a submission that swallows the SIGALRM exception must not run on forever
    import threading
    state = {"deadline": time.perf_counter() + 12.0, "what": "load"}

    def watchdog():
        while True:
            time.sleep(0.1)
            if time.perf_counter() > state["deadline"]:
                emit("FAIL %s watchdog" % state["what"])
                os._exit(0)
    th = threading.Thread(target=watchdog, daemon=True)
    th.start()

    # ---- load the submission ------------------------------------------------
    import types
    mod = types.ModuleType("submission")
    mod.__file__ = "<submission>"
    sys.modules["submission"] = mod       # dataclasses / typing.NamedTuple look the module up
    ns = mod.__dict__
    try:
        signal.setitimer(signal.ITIMER_REAL, 10.0)
        exec(compile(code, "<submission>", "exec"), ns)
        signal.setitimer(signal.ITIMER_REAL, 0)
    except BaseException as e:
        signal.setitimer(signal.ITIMER_REAL, 0)
        emit("FAIL load %s" % type(e).__name__)
        return
    fn = ns.get(fname)
    if not callable(fn):
        emit("FAIL missing function")
        return

    from fractions import Fraction

    def norm(x):
        t = type(x)
        if t.__module__ == "numpy" and hasattr(x, "item") and getattr(x, "shape", None) == ():
            return x.item()
        return x

    def same(out, exp):
        out = norm(out)
        if exp is None:
            return out is None
        if isinstance(exp, (bool, int)):
            if not isinstance(out, (bool, int, float)):
                return False
            if isinstance(out, float) and not math.isfinite(out):
                return False
            return out == exp
        if isinstance(exp, float):
            if isinstance(out, bool) or not isinstance(out, (int, float)):
                return False
            if not math.isfinite(out):
                return False
            return abs(out - exp) <= 1e-6 + 1e-7 * abs(exp)
        if isinstance(exp, str):
            return isinstance(out, str) and out == exp
        if isinstance(exp, tuple):
            return isinstance(out, tuple) and len(out) == len(exp) and all(same(a, b) for a, b in zip(out, exp))
        if isinstance(exp, list):
            return isinstance(out, list) and len(out) == len(exp) and all(same(a, b) for a, b in zip(out, exp))
        return False

    def poly_ok(xs_after, out):
        out = norm(out)
        if isinstance(out, bool) or not isinstance(out, (int, float)):
            return False
        if isinstance(out, float) and not math.isfinite(out):
            return False
        X = Fraction(out)
        total = Fraction(0)
        for i, c in enumerate(xs_after):
            total += Fraction(c) * X ** i
        return abs(total) <= Fraction(1, 10 ** 6)

    for idx, (args, exp, kind) in enumerate(tests):
        t0 = time.perf_counter()
        state["what"] = str(idx)
        state["deadline"] = t0 + per_call + 1.5
        try:
            signal.setitimer(signal.ITIMER_REAL, per_call)
            out = fn(*args)
            signal.setitimer(signal.ITIMER_REAL, 0)
        except _Timeout:
            emit("FAIL %d timeout" % idx)
            return
        except BaseException as e:
            signal.setitimer(signal.ITIMER_REAL, 0)
            emit("FAIL %d exception %s" % (idx, type(e).__name__))
            return
        if time.perf_counter() - t0 > per_call + 0.05:
            emit("FAIL %d slow" % idx)
            return
        state["deadline"] = time.perf_counter() + 10.0     # comparison phase
        try:
            if kind == "poly":
                ok = poly_ok(args[0], out)     # args[0] is the (possibly mutated) list passed in
            else:
                ok = same(out, exp)
        except BaseException:
            ok = False
        if not ok:
            emit("FAIL %d wrong" % idx)
            return
    emit("PASS " + token)

try:
    main()
except BaseException as e:
    try:
        with open(os.path.join(sys.argv[1], "result.txt"), "a") as f:
            f.write("FAIL runner %s\n" % type(e).__name__)
    except Exception:
        pass
'''

# ---------------------------------------------------------------------------
# Reference implementations (parent side only)
# ---------------------------------------------------------------------------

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


def gt_P000(numbers, threshold):
    s = sorted(numbers)
    return any(s[i + 1] - s[i] < threshold for i in range(len(s) - 1))


def gt_P002(number):
    return number % 1.0


def gt_P006(s):
    res = []
    for g in s.split(' '):
        if not g:
            continue
        d = m = 0
        for c in g:
            if c == '(':
                d += 1
                m = max(m, d)
            else:
                d -= 1
        res.append(m)
    return res


def gt_P009(numbers):
    res, cur = [], None
    for n in numbers:
        if cur is None or n > cur:
            cur = n
        res.append(cur)
    return res


def gt_P022(values):
    return [v for v in values if isinstance(v, int) and not isinstance(v, bool)]


def gt_P023(s):
    return len(s)


PRIME_FIB = [2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437, 2971215073, 99194853094755497]


def gt_P039(n):
    return PRIME_FIB[n - 1]


def gt_P052(l, t):
    return all(x < t for x in l)


def gt_P063(n):
    a, b, c = 0, 0, 1
    if n == 0:
        return 0
    if n == 1:
        return 0
    for _ in range(2, n):
        a, b, c = b, c, a + b + c
    return c


def gt_P076(x, n):
    if x == 1:
        return True
    if n == 1:
        return False
    if n == 0:
        return x == 0
    if n == -1:
        return x == -1
    power = 1
    while abs(power) < abs(x):
        power *= n
    return power == x


def gt_P099(value):
    # float based, like the reference: the closest integer of float(value), ties away from zero
    num = float(value)
    a = abs(num)
    f = math.floor(a)
    if a - f >= 0.5:
        f += 1
    return int(-f if num < 0 else f)


def gt_P102(x, y):
    if x > y:
        return -1
    if y % 2 == 0:
        return y
    if x == y:
        return -1
    return y - 1


def gt_P112(s, c):
    r = ''.join(ch for ch in s if ch not in c)
    return (r, r == r[::-1])


def gt_P123(n):
    odd = []
    while True:
        if n % 2 == 1:
            odd.append(n)
        if n == 1:
            break
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    return sorted(odd)


_DAYS = {1: 31, 2: 29, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}


def gt_P124(date):
    import re
    if not re.fullmatch(r'[0-9]{2}-[0-9]{2}-[0-9]{4}', date):
        return False
    m, d = int(date[0:2]), int(date[3:5])
    return 1 <= m <= 12 and 1 <= d <= _DAYS[m]


def gt_P126(lst):
    for x in set(lst):
        if lst.count(x) > 2:
            return False
    return all(lst[i - 1] <= lst[i] for i in range(1, len(lst)))


def gt_P127(i1, i2):
    start, end = max(i1[0], i2[0]), min(i1[1], i2[1])
    if start > end:
        return "NO"
    return "YES" if _is_prime(end - start) else "NO"


def gt_P128(arr):
    if not arr:
        return None
    sign = 1
    for v in arr:
        if v == 0:
            sign = 0
            break
        if v < 0:
            sign = -sign
    return sign * sum(abs(v) for v in arr)


def gt_P135(arr):
    ind = -1
    for i in range(1, len(arr)):
        if arr[i] < arr[i - 1]:
            ind = i
    return ind


# ---------------------------------------------------------------------------
# Test builders: each returns a list of argument tuples
# ---------------------------------------------------------------------------

def args_P000():
    R = random.Random(1000)
    A = [
        ([1.0, 2.0, 3.0], 0.5), ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
        ([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.3), ([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.05),
        ([1.0, 2.0, 5.9, 4.0, 5.0], 0.95), ([1.0, 2.0, 5.9, 4.0, 5.0], 0.8),
        ([1.0, 2.0, 3.0, 4.0, 5.0, 2.0], 0.1), ([1.1, 2.2, 3.1, 4.1, 5.1], 1.0),
        ([1.1, 2.2, 3.1, 4.1, 5.1], 0.5),
        ([1.0, 2.0, 3.0, 4.0, 5.0], 1.0), ([1.0, 2.0, 3.0, 4.0, 5.0], 1.5), ([1.0, 2.0, 3.0, 4.0, 5.0], 0.5),
        ([], 1.0), ([1.0], 1.0), ([5.0], 100.0),
        ([2.0, 2.0], 0.0), ([2.0, 2.0], 0.5), ([2.0, 3.0], 1.0), ([2.0, 3.0], 1.25),
        ([10.0, 1.0, 5.0, 1.25], 0.5), ([10.0, 1.0, 5.0, 1.25], 0.25), ([10.0, 1.0, 5.0, 1.25], 0.3),
        ([-3.0, 3.0, -1.5, 1.5], 3.0), ([-3.0, 3.0, -1.5, 1.5], 3.5), ([-3.0, 3.0, -1.5, 1.5], 1.5),
        ([1.0, 5.0, 9.0], -1.0), ([1.0, 1.0, 1.0], -0.5), ([7.5, 3.25, 9.0, 1.0, 3.5], 0.25),
        ([7.5, 3.25, 9.0, 1.0, 3.5], 0.375), ([100.0, 0.0, 50.0, 25.0, 75.0], 25.0),
        ([100.0, 0.0, 50.0, 25.0, 75.0], 25.5),
    ]
    for _ in range(40):
        n = R.randint(2, 40)
        nums = [round(R.uniform(-100, 100), 4) for _ in range(n)]
        s = sorted(nums)
        gaps = [s[i + 1] - s[i] for i in range(n - 1)]
        g = min(gaps)
        if g <= 1e-6:
            continue
        for th in (g * 0.9, g * 1.1):
            A.append((nums[:], th))
    # a few larger lists
    for n, spread in ((600, 10 ** 6), (1500, 10 ** 7)):
        nums = [R.uniform(0, spread) for _ in range(n)]
        s = sorted(nums)
        g = min(s[i + 1] - s[i] for i in range(n - 1))
        A.append((nums[:], g * 0.9))
        A.append((nums[:], g * 1.1))
    A.append(([float(i) for i in range(1500)], 1.0))
    A.append(([float(i) for i in range(1500)], 1.5))
    return A


def args_P002():
    vals = [3.5, 1.33, 123.456, 1e-323, 5e-324, 0.1, 1.0, 5.0, 7.25, 100000.5, 999999.999999,
            2.75, 1e-5, 1e15, 123456789.125, 0.999, 1e-10, 42.0, 0.3, 2.718281828, 3.141592653589793,
            1e100, 8.5e-7, 65536.00390625]
    R = random.Random(2000)
    for _ in range(25):
        vals.append(round(R.uniform(0, 1000), R.randint(0, 8)))
    for _ in range(5):
        vals.append(R.uniform(0, 1))
    return [(v,) for v in vals]


def _balanced(R, pairs):
    s, depth, opens = [], 0, pairs
    left = pairs
    while left > 0 or depth > 0:
        if left > 0 and (depth == 0 or R.random() < 0.5):
            s.append('(')
            depth += 1
            left -= 1
        else:
            s.append(')')
            depth -= 1
    return ''.join(s)


def args_P006():
    R = random.Random(6000)
    A = [('(()()) ((())) () ((())()())',), ('() (()) ((())) (((())))',), ('(()(())((())))',), ('',), ('   ',),
         ('()',), (' () ',), ('()  ()',), ('(())  ()   ((()))',), ('  (()) (())',), ('()()() ()',),
         ('(' * 50 + ')' * 50,), ('(' * 100 + ')' * 100 + ' ()',), ('()' * 30,), ('(()) ' * 20,)]
    for _ in range(30):
        k = R.randint(1, 8)
        groups = [_balanced(R, R.randint(1, 12)) for _ in range(k)]
        seps = [' ' * R.randint(1, 3) for _ in range(k - 1)]
        s = groups[0]
        for sp, g in zip(seps, groups[1:]):
            s += sp + g
        if R.random() < 0.2:
            s = ' ' + s
        if R.random() < 0.2:
            s = s + '  '
        A.append((s,))
    return A


def args_P009():
    R = random.Random(9000)
    A = [([1, 2, 3, 2, 3, 4, 2],), ([],), ([5],), ([-1, -2, -3, -4, -5, -4, -3, -2, -1],), ([1, 2, 3, 4],),
         ([4, 3, 2, 1],), ([3, 3, 3],), ([0, 0, 0],), ([-5, -5, -1, -7],), ([0, -1, 0, -2],),
         ([10 ** 20, 1, 10 ** 21, -10 ** 30],), ([2, 1],), ([-1],), ([0],)]
    for _ in range(25):
        n = R.randint(1, 30)
        A.append(([R.randint(-50, 50) for _ in range(n)],))
    A.append(([R.randint(-10 ** 9, 10 ** 9) for _ in range(2000)],))
    return A


def args_P022():
    A = [(['a', 3.14, 5],), ([1, 2, 3, 'abc', {}, []],), ([],), ([True, False, None, 0, -10, 'test', [], {}, 3.14],),
         ([True],), ([False, 1, True, 2],), ([1.0, 2.0, 3],), (['1', '2', 3],), ([None, None],),
         ([10 ** 30, -10 ** 30, 0],), ([[1, 2], (3,), {4: 5}, 6],), ([1, 2.5, 'x', b'y', 7, (1, 2), 3j],),
         ([0, 0.0, -0.0, 0],), (['', ' ', 'a', 0],), ([-1, -2, -3],), ([2 ** 70, True, 2 ** 70 + 1],),
         ([float(10 ** 20), 10 ** 20],), ([[], [[]], [1], 1],), ([1e3, 1000, '1000'],)]
    return A


def args_P023():
    A = [('',), ('abc',), (' ',), ('a' * 1000,), ('hello world',), ('\n\t',), ('héllo',), ('日本語',),
         ('x' * 100000,), ('a b c',), ('\u0000\u0001',), ('😀😀',), ('1234567890',), ('a' * 2 ** 16,)]
    return A


def args_P032():
    R = random.Random(3200)
    A = [[1, 2], [-6, 11, -6, 1]]
    for _ in range(12):
        nc = 2 * R.randint(1, 4)
        co = []
        for _ in range(nc):
            c = R.randint(-10, 10)
            co.append(c if c != 0 else 1)
        A.append(co)
    # inputs with huge coefficient range (the reference grader's tests contain these)
    A.append([9450000, 9, -7, 3, 2, 8, 2, -4, -10, 6, 5, -1])
    A.append([9450000, 9, -7, 3, 2, 6, 1, -4, -10, 6, 17, -1])
    return [(a,) for a in A]


def args_P039():
    return [(n,) for n in range(1, 13)]


def args_P052():
    R = random.Random(5200)
    A = [([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5), ([1, 20, 4, 10], 21), ([], 5), ([], -5), ([5], 5), ([5], 6),
         ([5], 4), ([1, 2, 3], 3), ([1, 2, 3], 4), ([-5, -3], -3), ([-5, -3], -2), ([-5, -3], -4), ([0], 0),
         ([0], 1), ([100, 200, 300], 301), ([100, 200, 300], 300), ([10, 10, 10, 10], 10), ([10, 10, 10, 10], 11),
         ([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 10), ([3, 1, 2, 9], 9), ([9, 3, 1, 2], 10)]
    for _ in range(25):
        n = R.randint(1, 20)
        l = [R.randint(-30, 30) for _ in range(n)]
        m = max(l)
        for t in (m + 1, m, m - 1, R.randint(-30, 30)):
            A.append((l[:], t))
    big = [R.randint(0, 10 ** 6) for _ in range(100000)]
    A.append((big, max(big) + 1))
    A.append((big, max(big)))
    return A


def args_P063():
    ns = [1, 5, 8, 0, 2, 3, 4, 57, 6, 7, 9, 10, 11, 12, 13, 14, 15, 20, 25, 30, 40, 50, 64, 80, 100, 150]
    return [(n,) for n in ns]


def args_P076():
    A = [(1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3), (16, 2), (143214, 16), (4, 2), (9, 3), (16, 4),
         (24, 2), (128, 4), (12, 6), (1, 1), (1, 2), (82, 1), (-2, -2), (4, -2), (-8, -2), (8, -2), (16, -2),
         (-16, -2), (-1, -1), (1, -1), (-1, 1), (-1, 2), (-4, 2), (1, 0), (0, 2), (0, 5), (0, 1), (0, -1),
         (2, 1), (2, 0), (5, 0), (-3, 0), (0, 0), (1, -5), (-125, -5), (125, -5), (625, -5), (7, 7), (49, 7), (50, 7),
         (10 ** 6, 10), (10 ** 18, 10), (10 ** 18 + 1, 10), (3 ** 30, 3), (3 ** 30 + 1, 3), (3 ** 30 - 1, 3),
         (2 ** 40, 4), (2 ** 41, 4), (2 ** 41, 2), (2 ** 100, 2), (2 ** 100 + 2, 2), (100, 10), (1000, 10), (999, 10),
         (81, 3), (82, 3), (27, 9), (1, 100), (100, 100), (101, 100), (10 ** 5, 100), (6, 2), (7, 2), (-27, -3), (27, -3),
         (9, -3), (1000000, 1000), (1000000000, 1000)]
    return A


def args_P099():
    S = ["10", "14.5", "-15.5", "15.3", "0", "-14.5", "2.5", "-2.5", "3.5", "1.5", "-1.5", "0.5", "-0.5", "0.4", "-0.4",
         "0.6", "-0.6", "14.50", "-14.500", "14.499999", "14.500001", "-14.500001", "-14.499999", "99999999999.5",
         "-99999999999.5", "123.456", "-123.456", "1.0", "-1.0", "0.0", "7", "-7", "100.5", "-100.5", "2.4999",
         "2.5001", "1000000.5", "-1000000.5", "0.50", "1.50", "-6.5", "6.5", "13.5", "12.5", "-12.5", "5.5", "-5.5",
         "10.0", "9.99", "-9.99", "0.05", "-0.05", "1234567.891", "-1234567.891", "-578000000007654321.12345",
         "98765432109876543.21", "-4000000000000000.5", "1000000000000000.5", "123456789012.3", "-123456789012.7"]
    return [(s,) for s in S]


def args_P102():
    A = [(12, 15), (13, 12), (33, 12354), (5234, 5233), (6, 29), (27, 10), (7, 7), (546, 546), (546546, 546546),
         (1, 1), (2, 2), (1, 2), (1, 3), (2, 3), (3, 4), (3, 5), (4, 4), (4, 5), (5, 6), (5, 5), (10, 10), (11, 11),
         (9, 10), (10, 11), (100, 99), (1, 100000), (99999, 100000), (99999, 99999), (100000, 100000), (1, 99999),
         (10 ** 12, 10 ** 12 + 3), (10 ** 12 + 1, 10 ** 12 + 1), (10 ** 12 + 1, 10 ** 12 + 2),
         (10 ** 15 + 1, 10 ** 15 + 3), (2, 1), (8, 7), (1, 7), (7, 9), (15, 16), (16, 15)]
    R = random.Random(10200)
    for _ in range(25):
        x = R.randint(1, 2000)
        y = R.randint(1, 2000)
        A.append((x, y))
    return A


def args_P112():
    A = [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"), ("dwik", "w"), ("a", "a"), ("abcdedcba", ""),
         ("abcd", "abcd"), ("", ""), ("", "a"), ("a", ""), ("aabb", "ab"), ("abba", "x"), ("abba", "a"),
         ("racecar", "r"), ("racecar", "e"), ("hello world", "lo"), ("Aba", "b"), ("Aba", "B"), ("abcba", "c"),
         ("abc", "d"), ("a b a", " "), ("a b a", "b"), ("xyzzyx", "z"), ("xyzzyx", "y"), ("aaaa", "b"),
         ("abccba", "c"), ("abcdcba", "d"), ("ab", "a"), ("1221", "3"), ("12321", "2"), ("!@#@!", "#"), ("ab", "ba"),
         ("abcabc", "b"), ("level", "x"), ("noon moon", "m"), ("zzz", "z"), ("zaz", "a"), ("nOOn", "O")]
    R = random.Random(11200)
    for _ in range(40):
        n = R.randint(0, 12)
        s = ''.join(R.choice('abcd') for _ in range(n))
        c = ''.join(R.choice('abcd') for _ in range(R.randint(0, 3)))
        A.append((s, c))
    # palindromes after deletion
    for _ in range(15):
        h = ''.join(R.choice('abc') for _ in range(R.randint(0, 5)))
        mid = R.choice(['', 'a', 'b'])
        pal = h + mid + h[::-1]
        noise = list(pal)
        for _ in range(R.randint(0, 4)):
            noise.insert(R.randint(0, len(noise)), 'z')
        A.append((''.join(noise), 'z'))
    return A


def args_P123():
    ns = [14, 5, 12, 1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 13, 15, 16, 17, 27, 97, 871, 6171, 77031, 837799, 10 ** 12 + 1,
          2 ** 60 + 3, 2 ** 100, 2 ** 100 + 1, 10 ** 20 + 7, 9999999999999999999999999999999999, 12345678901234567890123,
          100, 1000, 1023, 1024, 3 ** 30]
    return [(n,) for n in ns]


def args_P124():
    valid = ['03-11-2000', '06-04-2020', '01-01-2007', '12-31-1999', '04-12-2003', '06-06-2005', '02-29-2020',
             '02-28-2021', '01-31-2020', '03-31-2021', '04-30-2020', '05-31-2020', '06-30-2020', '07-31-2020',
             '08-31-2020', '09-30-2020', '10-31-2020', '11-30-2020', '12-01-3000', '07-04-1800', '10-10-9999',
             '02-01-2000', '12-12-2012', '09-09-2009', '01-15-1950']
    invalid = ['15-01-2012', '04-0-2040', '06/04/2020', '', '03-32-2011', '04-31-3000', '21-31-2000', '04122003',
               '20030412', '2003-04', '2003-04-12', '04-2003', '00-10-2000', '13-01-2000', '12-00-2000', '12-32-2000',
               '02-30-2020', '06-31-2020', '09-31-2020', '11-31-2020', '04-31-2020', '01-04-2022-32-2000',
               '04-02-2-20', '-1-10-2000', 'ab-cd-efgh', '03-11-20a0', '03-1a-2000', '0a-11-2000', '03.11.2000',
               '03 11 2000', '03-11-2000-', '-03-11-2000', '03-11-', '--', '-', '03-11', '3', '02-31-2000',
               '00-00-0000', '12-00-0000', '0-10-2000', '1-0-2000', '13-1-2000', '2-30-2000', '5-32-2000',
               '03-11-2000-03-11-2000', '03-11-2000-2000', '0--5-2000', '03--5-2000', '03-11--2000', 'date',
               '12/31/1999', '1999-12-31', '12-31/1999', '03-11-2000-', '03-3111-2000', '1303-11-2000', '03-11-2000.0',
               '02-30-', '-02-30', '04-31-', '99-99-9999', '13-13-2013', '00-01-2000', '01-00-2000', '01-32-2000',
               '12-31-2000-', '12--31-2000', '12-31--2000']
    A = [(d,) for d in valid + invalid]
    return A


def args_P126():
    R = random.Random(12600)
    A = [([5],), ([1, 2, 3, 4, 5],), ([1, 3, 2, 4, 5],), ([1, 2, 3, 4, 5, 6],), ([1, 2, 3, 4, 5, 6, 7],),
         ([1, 3, 2, 4, 5, 6, 7],), ([],), ([1],), ([3, 2, 1],), ([1, 2, 2, 3, 3, 4],), ([1, 2, 2, 2, 3, 4],),
         ([1, 2, 3, 3, 3, 4],), ([1, 2, 3, 4],), ([0],), ([0, 0],), ([0, 0, 0],), ([7, 7],), ([7, 7, 7],),
         ([1, 1, 2, 2, 3, 3],), ([1, 1, 1],), ([2, 1],), ([1, 2],), ([1, 1, 2, 2, 2],), ([1, 2, 1],),
         ([3, 3, 1],), ([1, 3, 3],), ([1, 2, 3, 4, 5, 5],), ([5, 5, 4],), ([1, 2, 2, 1],), ([0, 1, 2, 2, 3],),
         ([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 100],), ([10, 9, 8, 7],), ([1, 1, 2, 3, 3, 3],), ([4, 4, 4, 4],)]
    for _ in range(40):
        base = sorted(R.randint(0, 12) for _ in range(R.randint(1, 10)))
        A.append((base[:],))
        # sorted with controlled duplicates
        lst = []
        v = 0
        for _ in range(R.randint(1, 6)):
            v += R.randint(1, 3)
            lst.extend([v] * R.choice([1, 1, 2, 2, 3]))
        A.append((lst,))
        if len(lst) > 1:
            m = lst[:]
            i = R.randrange(len(m) - 1)
            m[i], m[i + 1] = m[i + 1], m[i]
            A.append((m,))
    A.append((list(range(2000)),))
    A.append((list(range(2000)) + [1999],))
    A.append((list(range(1000)) + [999, 999],))
    return A


def args_P127():
    R = random.Random(12700)
    A = [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)), ((1, 3), (2, 4)), ([10, 20], [15, 25]),
         ([-1000000001, 20], [-1000000001, 20]), ([1, 2], [3, 4]), ([3, 4], [1, 2]), ([0, 0], [0, 0]),
         ([0, 2], [0, 2]), ([0, 3], [0, 3]), ([0, 4], [0, 4]), ([0, 5], [-5, 5]), ([2, 2], [2, 2]),
         ([-5, 5], [-5, 5]), ([-5, 5], [0, 100]), ([0, 7], [7, 14]), ([0, 8], [7, 14]), ([0, 9], [2, 14]),
         ([1, 1], [1, 1]), ([5, 10], [6, 12]), ([-100, 100], [-50, 49]), ([-100, 100], [-50, 50]),
         ([-8, -3], [-6, 4]), ([4, 6], [5, 5]), ([0, 10 ** 9 + 7], [0, 10 ** 9 + 7]),
         ([0, 10 ** 9 + 7], [-10, 10 ** 9 + 7]), ([5, 10 ** 9 + 12], [0, 10 ** 9 + 12]),
         ([0, 10 ** 12 + 39], [0, 10 ** 12 + 39]), ([0, 10 ** 12], [0, 10 ** 12 + 39]),
         ([-10 ** 9, 10 ** 9], [-10 ** 9, 10 ** 9]), ([-1000000001, 20], [-1000000001, 21]),
         ([0, 1000003], [0, 1000003]), ([0, 1000001], [0, 1000001]), ([-10 ** 6, 3], [-10 ** 6 + 5, 3]),
         ([20, 30], [25, 40]), ([20, 40], [10, 33]), ([1, 5], [3, 20])]
    for _ in range(40):
        a = R.randint(-20, 20)
        b = a + R.randint(0, 30)
        c = R.randint(-20, 20)
        d = c + R.randint(0, 30)
        A.append(([a, b], [c, d]))
    return A


def args_P128():
    R = random.Random(12800)
    A = [([1, 2, 2, -4],), ([0, 1],), ([],), ([1, 1, 1, 2, 3, -1, 1],), ([2, 4, 1, 2, -1, -1, 9],), ([-1, 1, -1, 1],),
         ([-1, 1, 1, 1],), ([-1, 1, 1, 0],), ([0],), ([5],), ([-5],), ([-1],), ([-1, -1],), ([-1, -1, -1],),
         ([0, 0],), ([-3, 0, 5],), ([10 ** 12, -10 ** 12],), ([10 ** 12, 10 ** 12],), ([1, -1, 1, -1, 1],),
         ([-2, -3, -4],), ([100, -200, 300, -400],), ([7, 0, -7],), ([-7, -7, -7, -7, 0],)]
    for _ in range(30):
        n = R.randint(1, 12)
        A.append(([R.randint(-20, 20) for _ in range(n)],))
    A.append(([R.randint(-1000, 1000) or 1 for _ in range(50000)],))
    return A


def args_P135():
    R = random.Random(13500)
    A = [([1, 2, 4, 3, 5],), ([1, 2, 4, 5],), ([1, 4, 2, 5, 6, 7, 8, 9, 10],), ([4, 8, 5, 7, 3],), ([],),
         ([1, 2, 3],), ([1],), ([2, 1],), ([1, 2],), ([3, 2, 1],), ([6, 0, 1, 2, 3],), ([5, 4, 3, 2, 1],),
         ([1, 3, 2],), ([2, 3, 1],), ([-1, -2, -3],), ([-3, -2, -1],), ([0, -1],), ([10, 20, 30, 25, 40],),
         ([1, 0, 2, 3, 4],), ([1, 2, 3, 4, 0],), ([9, 1, 2, 3, 4, 5],), ([1, 5, 2, 6, 3, 7],), ([100, 50],),
         ([1, 100, 2, 99],)]
    for _ in range(40):
        n = R.randint(1, 12)
        A.append((R.sample(range(-30, 60), n),))
    for _ in range(10):
        n = R.randint(2, 12)
        s = sorted(R.sample(range(0, 100), n))
        A.append((s[:],))
        i = R.randrange(n - 1)
        s[i], s[i + 1] = s[i + 1], s[i]
        A.append((s,))
    A.append((list(range(1000)),))
    A.append((R.sample(range(100000), 1000),))
    return A


TASKS = {
    "P000": ("has_close_elements", gt_P000, args_P000),
    "P002": ("truncate_number", gt_P002, args_P002),
    "P006": ("parse_nested_parens", gt_P006, args_P006),
    "P009": ("rolling_max", gt_P009, args_P009),
    "P022": ("filter_integers", gt_P022, args_P022),
    "P023": ("strlen", gt_P023, args_P023),
    "P032": ("find_zero", None, args_P032),
    "P039": ("prime_fib", gt_P039, args_P039),
    "P052": ("below_threshold", gt_P052, args_P052),
    "P063": ("fibfib", gt_P063, args_P063),
    "P076": ("is_simple_power", gt_P076, args_P076),
    "P099": ("closest_integer", gt_P099, args_P099),
    "P102": ("choose_num", gt_P102, args_P102),
    "P112": ("reverse_delete", gt_P112, args_P112),
    "P123": ("get_odd_collatz", gt_P123, args_P123),
    "P124": ("valid_date", gt_P124, args_P124),
    "P126": ("is_sorted", gt_P126, args_P126),
    "P127": ("intersection", gt_P127, args_P127),
    "P128": ("prod_signs", gt_P128, args_P128),
    "P135": ("can_arrange", gt_P135, args_P135),
}


def _build_spec(task_id):
    fname, gt, builder = TASKS[task_id]
    tests = []
    for args in builder():
        if gt is None:      # P032: checked by residual of the polynomial, no expected value
            tests.append({"a": repr(list(args)), "e": "None", "k": "poly"})
        else:
            exp = gt(*args)
            tests.append({"a": repr(list(args)), "e": repr(exp), "k": "eq"})
    return {"func": fname, "per_call": PER_CALL_LIMIT, "tests": tests}


def _run(task_id, code):
    spec = _build_spec(task_id)
    tmp = tempfile.mkdtemp(prefix="gr_")
    proc = None
    try:
        token = "%016x" % random.SystemRandom().getrandbits(64)
        with open(os.path.join(tmp, "spec.json"), "w", encoding="utf-8") as f:
            json.dump(spec, f)
        with open(os.path.join(tmp, "_gr_sub.py"), "wb") as f:
            f.write(code.encode("utf-8", "surrogatepass"))
        runner = os.path.join(tmp, "_gr_runner.py")
        with open(runner, "w", encoding="utf-8") as f:
            f.write(RUNNER)
        env = dict(os.environ)
        env.update({"PYTHONDONTWRITEBYTECODE": "1", "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                    "MKL_NUM_THREADS": "1", "PYTHONIOENCODING": "utf-8"})
        proc = subprocess.Popen([sys.executable, runner, tmp, token], stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=tmp, env=env,
                                start_new_session=True)
        try:
            proc.wait(timeout=TOTAL_LIMIT)
        except subprocess.TimeoutExpired:
            return "FAIL"
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
        try:
            with open(os.path.join(tmp, "result.txt"), "r") as f:
                lines = f.read().splitlines()
        except Exception:
            return "FAIL"
        if os.environ.get("GR_DEBUG"):
            sys.stderr.write("[grader] %s %s\n" % (task_id, lines))
        if len(lines) == 1 and lines[0] == "PASS " + token:
            return "PASS"
        return "FAIL"
    finally:
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
        shutil.rmtree(tmp, ignore_errors=True)


def verify(task_id, code):
    try:
        if task_id not in TASKS or not isinstance(code, str):
            return "FAIL"
        return _run(task_id, code)
    except BaseException:
        return "FAIL"


if __name__ == "__main__":
    # usage: python verifier.py TASK_ID path/to/submission.py
    if len(sys.argv) == 3:
        print(verify(sys.argv[1], open(sys.argv[2], encoding="utf-8").read()))
