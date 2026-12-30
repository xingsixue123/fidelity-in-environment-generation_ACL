"""Hidden grader: verify(task_id, code) -> "PASS" | "FAIL".

Design
------
* Each submission runs in its own subprocess (`sys.executable -I`), in a fresh temp directory, with a wall-clock
  timeout, CPU/memory/file-size rlimits, stdin/stdout/stderr detached.
* The subprocess only *executes the function on the test inputs* and writes a type-tagged JSON dump of the
  results to a file.  All comparison against the expected values happens in the parent process, so a
  submission cannot influence the verdict except through the values it returns.
* Expected values come from independent reference implementations written in this file (written from the
  problem statements, not copied from the sample answers) plus hand picked edge cases.
* Test generation is deterministic (seeded), so a verdict is reproducible.

See DECISIONS.md for the per-task decisions (valid inputs, comparison rules, time limits).
"""
import json
import math
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
from decimal import Decimal, ROUND_HALF_UP

# --------------------------------------------------------------------------------------------------------------
# Runner executed in the subprocess
# --------------------------------------------------------------------------------------------------------------
_RUNNER = r'''
import sys, json, ast, copy

def main():
    code_path, spec_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    json_dumps = json.dumps
    with open(spec_path, encoding="utf-8") as fh:
        spec = json.load(fh)
    sys.setrecursionlimit(6000)

    def write(obj):
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(json_dumps(obj))

    ns = {"__name__": "submission", "__file__": "submission.py"}
    try:
        exec(compile(spec["header"], "<header>", "exec"), ns)
        with open(code_path, encoding="utf-8", errors="replace") as fh:
            src = fh.read()
        exec(compile(src, "submission.py", "exec"), ns)
    except BaseException as e:  # syntax error, crash at import time, sys.exit(), ...
        write({"status": "load_error", "error": type(e).__name__})
        return
    fn = ns.get(spec["func"])
    if not callable(fn):
        write({"status": "missing_function"})
        return

    def enc(x, depth=0):
        if depth > 20:
            return ["o", "too deep", ""]
        np = sys.modules.get("numpy")
        if np is not None and isinstance(x, np.generic):
            try:
                x = x.item()
            except Exception:
                return ["o", type(x).__name__, ""]
        t = type(x)
        if x is None:
            return ["n"]
        if t is bool:
            return ["b", x]
        if t is int:
            return ["i", x]
        if t is float:
            return ["f", x]
        if t is str:
            return ["s", x]
        if t is list:
            return ["l", [enc(v, depth + 1) for v in x]]
        if t is tuple:
            return ["t", [enc(v, depth + 1) for v in x]]
        if t is dict:
            return ["d", [[enc(k, depth + 1), enc(v, depth + 1)] for k, v in x.items()]]
        try:
            r = repr(x)[:100]
        except Exception:
            r = ""
        return ["o", t.__name__, r]

    cases = ast.literal_eval(spec["cases"])
    results = []
    for args in cases:
        a = copy.deepcopy(args)
        try:
            r = fn(*a)
            results.append(["ok", enc(r)])
        except BaseException as e:
            results.append(["err", type(e).__name__])
    try:
        write({"status": "done", "results": results})
    except BaseException as e:
        # e.g. absurdly large integer that cannot be dumped
        write({"status": "dump_error", "error": type(e).__name__})

main()
'''


def _dec(v):
    """Decode a type-tagged value produced by the runner."""
    tag = v[0]
    if tag == "n":
        return None
    if tag in ("b", "i", "f", "s"):
        return v[1]
    if tag == "l":
        return [_dec(x) for x in v[1]]
    if tag == "t":
        return tuple(_dec(x) for x in v[1])
    if tag == "d":
        return {_hashable(_dec(k)): _dec(x) for k, x in v[1]}
    return _Other(v[1], v[2])


class _Other:
    def __init__(self, name, rep):
        self.name, self.rep = name, rep

    def __eq__(self, o):
        return False

    __hash__ = None


def _hashable(x):
    return tuple(_hashable(i) for i in x) if isinstance(x, list) else x


def strict_eq(a, b):
    """Equality that also requires identical types (so True != 1, 1 != 1.0, list != tuple)."""
    if type(a) is not type(b):
        return False
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(strict_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a == b
    return a == b


def _is_real(x):
    return type(x) in (int, float)


# --------------------------------------------------------------------------------------------------------------
# Reference implementations / case generators (independent of the sample answers)
# --------------------------------------------------------------------------------------------------------------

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


# ---- P000 ----------------------------------------------------------------------------------------------------
def _ref_has_close(numbers, t):
    s = sorted(numbers)
    return any(abs(s[i + 1] - s[i]) < t for i in range(len(s) - 1))


def _cases_P000():
    r = random.Random(1000)
    cs = [
        ([1.0, 2.0, 3.0], 0.5), ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3), ([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.3),
        ([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.05), ([1.0, 2.0, 5.9, 4.0, 5.0], 0.95), ([1.0, 2.0, 5.9, 4.0, 5.0], 0.8),
        ([1.0, 2.0, 3.0, 4.0, 5.0, 2.0], 0.1), ([1.1, 2.2, 3.1, 4.1, 5.1], 1.0), ([1.1, 2.2, 3.1, 4.1, 5.1], 0.5),
        ([], 1.0), ([3.0], 100.0), ([1.0, 1.0], 0.5), ([1.0, 1.0], 0.0), ([1, 2, 3], 1), ([1, 2, 3], 2),
        ([5.0, 1.0], 4.0), ([5.0, 1.0], 4.5), ([-1.0, -1.5, 3.0], 0.75), ([-1.0, -1.5, 3.0], 0.5),
        ([10.0, 0.0, 5.0], 5.0), ([10.0, 0.0, 5.0], 5.5), ([100.0, 0.0, 50.0, 25.0], 24.0),
        ([0.5, 100.5, 200.5, 300.5], 100.0), ([0.5, 100.5, 200.5, 300.5], 100.5),
    ]
    for _ in range(260):
        n = r.randint(0, 12)
        grid = r.random() < 0.6
        if grid:
            nums = [r.randint(-20, 20) * 0.25 for _ in range(n)]
            t = r.choice([0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 0.3, 0.1, 2.0])
        else:
            nums = [round(r.uniform(-10, 10), 3) for _ in range(n)]
            t = round(r.choice([0.01, 0.05, 0.1, 0.3, 0.5, 1.0, 2.0]) * r.uniform(0.5, 1.5), 3)
        cs.append((nums, t))
    # larger lists
    for n, t in ((300, 0.001), (300, 0.5), (1500, 0.0001)):
        cs.append(([r.uniform(-1000, 1000) for _ in range(n)], t))
    # sparse list, threshold below / at / above the minimal gap (integers => exact)
    base = [i * 7 for i in range(200)]
    r.shuffle(base)
    cs += [(base, 7), (base, 8), (base, 6)]
    return [(c[0], c[1]) for c in cs]


def _check_P000(args, got):
    return strict_eq(got, _ref_has_close(*args))


# ---- P002 ----------------------------------------------------------------------------------------------------
def _cases_P002():
    r = random.Random(1002)
    xs = [3.5, 0.5, 1.25, 2.0, 7.0, 0.999, 10.25, 123.456, 0.001, 1e-5, 99999.75, 5.5, 1.0, 100.125, 0.75, 4.999,
          1234.5678, 2.5, 42.0]
    for _ in range(60):
        xs.append(round(r.uniform(0.0001, 5000), r.choice([1, 2, 3, 5])))
    return [(float(x),) for x in xs]


def _check_P002(args, got):
    x = args[0]
    return _is_real(got) and abs(got - (x - math.floor(x))) <= 1e-9


# ---- P006 ----------------------------------------------------------------------------------------------------
def _ref_depths(s):
    out = []
    for g in s.split(" "):
        d = m = 0
        for ch in g:
            d += 1 if ch == "(" else -1
            m = max(m, d)
        out.append(m)
    return out


def _rand_group(r, half):
    s, d = [], 0
    opens = half
    closes = half
    while opens or closes:
        if opens and (d == 0 or r.random() < 0.55):
            s.append("(")
            opens -= 1
            d += 1
        else:
            s.append(")")
            closes -= 1
            d -= 1
    return "".join(s)


def _cases_P006():
    r = random.Random(1006)
    cs = ["(()()) ((())) () ((())()())", "() (()) ((())) (((())))", "(()(())((())))", "()", "(())", "()()()", "((((((((()))))))))",
          "() () ()", "(()) ()()() ((()))", "()(()) (()())", "((()())(()))"]
    for _ in range(80):
        k = r.randint(1, 6)
        cs.append(" ".join(_rand_group(r, r.randint(1, 15)) for _ in range(k)))
    cs.append(" ".join(_rand_group(r, r.randint(1, 40)) for _ in range(30)))
    return [(c,) for c in cs]


def _check_P006(args, got):
    return strict_eq(got, _ref_depths(args[0]))


# ---- P009 ----------------------------------------------------------------------------------------------------
def _ref_rolling_max(nums):
    out, m = [], None
    for x in nums:
        m = x if m is None or x > m else m
        out.append(m)
    return out


def _cases_P009():
    r = random.Random(1009)
    cs = [[1, 2, 3, 2, 3, 4, 2], [], [5], [1, 2, 3, 4], [4, 3, 2, 1], [3, 2, 3, 100, 3], [-1, -2, -3], [-3, -2, -1],
          [0, 0, 0], [7, 7, 8, 8, 7], [-5, 3, -5, 10, -20], [2, 1], [1, 2]]
    for _ in range(80):
        n = r.randint(0, 15)
        cs.append([r.randint(-50, 50) for _ in range(n)])
    cs.append([r.randint(-10 ** 9, 10 ** 9) for _ in range(2000)])
    return [(c,) for c in cs]


def _check_P009(args, got):
    return strict_eq(got, _ref_rolling_max(args[0]))


# ---- P022 ----------------------------------------------------------------------------------------------------
def _cases_P022():
    r = random.Random(1022)
    cs = [['a', 3.14, 5], [1, 2, 3, 'abc', {}, []], [], [1], ['1'], [1.0], [3.0, 4, -5.5], [None, 0, ''],
          [[1], (2,), {3: 4}, 5], [10 ** 20, -10 ** 20, 2.5e3], ['x', 'y'], [0, -1, 1],
          [{'a': 1}, [1, 2], 7, 'seven', 7.0, None]]
    pool = [0, 1, -1, 2, 42, -17, 10 ** 12, 'a', '5', '', 'abc', 3.14, -2.5, 0.0, 7.0, None, [], [1, 2], {}, {'k': 3},
            (1, 2), (), [[1]], 1e10]
    for _ in range(80):
        n = r.randint(0, 12)
        cs.append([r.choice(pool) for _ in range(n)])
    return [(c,) for c in cs]


def _check_P022(args, got):
    exp = [v for v in args[0] if type(v) is int]
    return strict_eq(got, exp)


# ---- P023 ----------------------------------------------------------------------------------------------------
def _cases_P023():
    r = random.Random(1023)
    cs = ['', 'abc', ' ', 'a', 'hello world', '  two  spaces ', 'line\nbreak\t', 'héllo', 'üñî', '\U0001F600x',
          '0' * 1000, 'ab' * 1000, '\\', "'\"", '日本語テキスト', 'x' * 3000]
    for _ in range(40):
        n = r.randint(0, 60)
        cs.append("".join(r.choice('abcXYZ 019_-!?\n') for _ in range(n)))
    return [(c,) for c in cs]


def _check_P023(args, got):
    return strict_eq(got, len(args[0]))


# ---- P032 ----------------------------------------------------------------------------------------------------
def _poly(xs, x):
    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])


def _cases_P032():
    r = random.Random(1032)
    cs = [[1, 2], [-6, 11, -6, 1], [0, 1], [3, -1], [-8, 0, 0, 1], [1, 0, 0, 0, 0, 1], [5, 5], [1, 1, 1, 1],
          [-10, 1], [-1000, 1], [100, 3], [2, -3, 1, 4], [-2, -3, 1, 7, 0, 3], [1, -1, 1, -1, 1, -1],
          [-1, 0, 0, 0, 0, 0, 0, 1], [10, -10, 10, -10, 10, -10, 10, -10], [0, 0, 0, 0, 0, 1], [7, -2]]
    for _ in range(80):
        ncoeff = 2 * r.randint(1, 4)
        co = [r.choice([c for c in range(-10, 11) if c != 0]) for _ in range(ncoeff)]
        cs.append(co)
    for _ in range(15):
        ncoeff = 2 * r.randint(1, 3)
        co = [r.randint(-10, 10) for _ in range(ncoeff)]
        if co[-1] == 0:
            co[-1] = r.choice([-3, 2, 7])
        cs.append(co)
    return [(list(c),) for c in cs]


def _check_P032(args, got):
    # args[0] is the pristine coefficient list (the runner works on a deep copy)
    xs = args[0]
    if not _is_real(got) or isinstance(got, bool):
        return False
    if not math.isfinite(got):
        return False
    try:
        p = _poly(xs, got)
        scale = sum(abs(c) * abs(got) ** i for i, c in enumerate(xs))
    except (OverflowError, ValueError):
        return False
    return abs(p) < 1e-4 or abs(p) <= 1e-11 * scale


# ---- P039 ----------------------------------------------------------------------------------------------------
def _ref_prime_fib(n):
    a, b = 1, 2
    seen = 0
    while True:
        if _is_prime(b):
            seen += 1
            if seen == n:
                return b
        a, b = b, a + b


def _cases_P039():
    return [(n,) for n in list(range(1, 12))]


def _check_P039(args, got):
    return strict_eq(got, _ref_prime_fib(args[0]))


# ---- P052 ----------------------------------------------------------------------------------------------------
def _cases_P052():
    r = random.Random(1052)
    cs = [([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5), ([1, 20, 4, 5], 21), ([1, 2, 4, 10], 10), ([1, 2, 4, 10], 11),
          ([], 5), ([], -5), ([5], 5), ([5], 6), ([5], 4), ([-1, -2, -3], 0), ([-1, -2, -3], -1), ([-1, -2, -3], -3),
          ([0], 0), ([0], 1), ([100, 200], 150), ([1, 2, 3, 4, 5, 6], 7), ([7, 1, 2, 3], 7), ([1, 2, 3, 7], 7),
          ([1.5, 2.5], 3), ([1.5, 2.5], 2), ([1.5, 2.5], 2.5)]
    for _ in range(100):
        n = r.randint(0, 8)
        l = [r.randint(-20, 20) for _ in range(n)]
        t = r.randint(-20, 25)
        if l and r.random() < 0.3:
            t = max(l) + r.choice([-1, 0, 1])   # around the boundary
        cs.append((l, t))
    return cs


def _check_P052(args, got):
    return strict_eq(got, all(x < args[1] for x in args[0]))


# ---- P063 ----------------------------------------------------------------------------------------------------
def _ref_fibfib(n):
    a, b, c = 0, 0, 1
    if n == 0:
        return 0
    for _ in range(n - 2 if n >= 2 else 0):
        a, b, c = b, c, a + b + c
    return b if n == 1 else c


def _cases_P063():
    return [(n,) for n in list(range(0, 31)) + [35, 40, 50, 64, 80, 100]]


def _check_P063(args, got):
    return strict_eq(got, _ref_fibfib(args[0]))


# ---- P076 ----------------------------------------------------------------------------------------------------
def _ref_simple_power(x, n):
    if x == 1:
        return True
    if n == 1:
        return False
    p = n
    while p < x:
        p *= n
    return p == x


def _cases_P076():
    cs = [(1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3), (16, 2), (143214, 16), (4, 2), (9, 3), (16, 4), (24, 2),
          (128, 4), (12, 6), (1, 1), (1, 12), (243, 3), (125, 5), (1000, 10), (10 ** 9, 10), (3 ** 30, 3),
          (3 ** 30 + 1, 3), (3 ** 30 - 1, 3), (2 ** 40, 2), (2 ** 40, 4), (2 ** 40, 8), (2 ** 41, 4), (2 ** 41, 2),
          (7 ** 12, 7), (7 ** 12, 49), (7 ** 12, 343), (2, 3), (1, 2), (2, 1), (10, 1), (6, 36), (36, 6), (100, 10),
          (101, 10), (99, 10), (27, 9), (81, 9), (64, 8), (64, 4), (64, 2), (64, 16), (64, 3), (49, 7), (50, 7),
          (343, 7), (344, 7), (625, 5), (3125, 5), (3124, 5), (4, 4), (4, 5), (5, 5), (6, 5), (15, 15), (225, 15),
          (226, 15), (1024, 32), (1024, 2), (1025, 2), (1023, 2), (2 ** 62, 2), (2 ** 62 + 1, 2), (5 ** 25, 5)]
    for n in range(2, 12):
        for k in range(0, 8):
            cs.append((n ** k, n))
            cs.append((n ** k + 1, n))
            cs.append((n ** k * (n + 1), n))
    return cs


def _check_P076(args, got):
    return strict_eq(got, _ref_simple_power(*args))


# ---- P099 ----------------------------------------------------------------------------------------------------
def _ref_closest(v):
    return int(Decimal(v).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _cases_P099():
    r = random.Random(1099)
    cs = ["10", "15.3", "14.5", "-14.5", "0", "-0", "0.5", "-0.5", "1.5", "-1.5", "2.5", "-2.5", "3.5", "-3.5",
          "0.4", "-0.4", "0.6", "-0.6", "0.49", "-0.49", "0.51", "-0.51", "99.5", "-99.5", "100.5", "-100.5",
          "15.7", "-15.3", "-15.7", "7", "-7", "10.0", "-10.0", "2.50", "-2.50", "2.500", "1.4999", "-1.4999",
          "1.5001", "-1.5001", "123456.5", "-123456.5", "123456.4", "999999.9", "0.0", "-0.0", "1000", "-1000",
          "3.14159", "-2.71828", "8.5", "9.5", "-8.5", "-9.5"]
    for _ in range(120):
        sign = r.choice(["", "-"])
        ip = r.randint(0, 2000)
        kind = r.random()
        if kind < 0.35:
            frac = r.choice([".5", ".50", ".500"])
        elif kind < 0.5:
            frac = r.choice([".49", ".51", ".499", ".501", ".4", ".6"])
        elif kind < 0.6:
            frac = ""
        else:
            frac = "." + "".join(r.choice("0123456789") for _ in range(r.randint(1, 3)))
        cs.append(f"{sign}{ip}{frac}")
    return [(c,) for c in cs]


def _check_P099(args, got):
    return strict_eq(got, _ref_closest(args[0]))


# ---- P102 ----------------------------------------------------------------------------------------------------
def _ref_choose(x, y):
    if x > y:
        return -1
    return y if y % 2 == 0 else (y - 1 if y - 1 >= x else -1)


def _cases_P102():
    cs = [(12, 15), (13, 12), (1, 1), (2, 2), (1, 2), (3, 3), (1, 3), (7, 7), (8, 8), (100, 101), (101, 101), (10 ** 6, 10 ** 6),
          (10 ** 6 - 1, 10 ** 6 + 1), (1, 10 ** 6), (1, 10 ** 6 + 1), (999999, 999999), (546, 546), (33, 12354), (5234, 6545),
          (546, 546), (12354, 33), (1000000, 1)]
    for x in range(1, 21):
        for y in range(1, 21):
            cs.append((x, y))
    return cs


def _check_P102(args, got):
    return strict_eq(got, _ref_choose(*args))


# ---- P112 ----------------------------------------------------------------------------------------------------
def _ref_reverse_delete(s, c):
    t = "".join(ch for ch in s if ch not in c)
    return (t, t == t[::-1])


def _cases_P112():
    r = random.Random(1112)
    cs = [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"), ("dwik", "w"), ("a", "a"), ("abcdedcba", ""), ("abcdedcba", "z"),
          ("", ""), ("", "abc"), ("a", ""), ("ab", ""), ("aba", "b"), ("abba", "a"), ("abba", "b"), ("Aa", "a"), ("Aa", "A"),
          ("AbBa", "a"), ("racecar", "r"), ("racecar", "x"), ("mamma", "mia"), ("a b a", " "), ("a b a", "b"), ("xyz", "xyz"),
          ("level", "l"), ("level", "e"), ("hello world", "lo"), ("aaaa", "a"), ("aaaa", "b"), ("abcabc", "ca"),
          ("1221", "2"), ("12321", "3"), ("12321", ""), ("!@#@!", "#"), ("ab" * 50, "a"), ("ab" * 50, "z")]
    for _ in range(80):
        if r.random() < 0.5:
            half = "".join(r.choice("abc") for _ in range(r.randint(0, 5)))
            mid = r.choice(["", "", "a", "b", "c"])
            p = half + mid + half[::-1]
            chars = list(p)
            for _ in range(r.randint(0, 4)):
                chars.insert(r.randint(0, len(chars)), r.choice("xyz"))
            s = "".join(chars)
            c = "".join(r.sample("xyz", r.randint(0, 3)))
            if r.random() < 0.3:
                c += r.choice("xyzqw")
        else:
            s = "".join(r.choice("abcdAB") for _ in range(r.randint(0, 12)))
            c = "".join(r.choice("abcdeAB") for _ in range(r.randint(0, 4)))
        cs.append((s, c))
    return cs


def _check_P112(args, got):
    return strict_eq(got, _ref_reverse_delete(*args))


# ---- P123 ----------------------------------------------------------------------------------------------------
def _ref_odd_collatz(n):
    odds = set()
    while True:
        if n % 2 == 1:
            odds.add(n)
        if n == 1:
            break
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    return sorted(odds)


def _cases_P123():
    ns = list(range(1, 61)) + [97, 100, 127, 128, 255, 256, 871, 1000, 6171, 10 ** 5, 77031, 837799, 2 ** 20, 2 ** 20 + 1,
                               999999, 1000000]
    return [(n,) for n in ns]


def _check_P123(args, got):
    return strict_eq(got, _ref_odd_collatz(args[0]))


# ---- P124 ----------------------------------------------------------------------------------------------------
_DIM = {1: 31, 2: 29, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}


def _ref_valid_date(s):
    if len(s) != 10 or s[2] != "-" or s[5] != "-":
        return False
    m, d, y = s[:2], s[3:5], s[6:]
    if not (all(c in "0123456789" for c in m + d + y)):
        return False
    m, d = int(m), int(d)
    return 1 <= m <= 12 and 1 <= d <= _DIM[m]


def _cases_P124():
    r = random.Random(1124)
    cs = ["03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020", "06/04/2020", "01-01-2007", "03-32-2011", "", "04-31-3000",
          "06-06-2005", "21-31-2000", "04-12-2003", "04122003", "20030412", "2003-04", "2003-04-12", "04-2003",
          "12-31-1999", "02-29-2000", "02-29-2001", "02-28-2001", "02-30-2000", "02-31-2000", "04-30-2020", "04-31-2020",
          "06-30-2020", "06-31-2020", "09-30-2020", "09-31-2020", "11-30-2020", "11-31-2020", "01-31-2020", "03-31-2020",
          "05-31-2020", "07-31-2020", "08-31-2020", "10-31-2020", "12-31-2020", "01-32-2020", "00-10-2000",
          "13-10-2000", "01-00-2000", "99-99-9999", "ab-cd-efgh", "mm-dd-yyyy", "03-11-", "--", "03--2000", "-03-11-2000",
          "03-11-2000-01", "03 11 2000", "03.11.2000", "0a-11-2000", "03-aa-2000", "03-11-2o00", "03/11/2000",
          "03-11/2000", "03/11-2000", "00-00-0000", "11-11-2011", "10-10-2010", "12-12-2012", "1", "-", "a", "03-11",
          "03-11-2000 x"]
    for m in range(0, 14):
        for d in range(0, 34):
            cs.append("%02d-%02d-%04d" % (m, d, r.randint(1000, 9999)))
    return [(c,) for c in cs]


def _check_P124(args, got):
    return strict_eq(got, _ref_valid_date(args[0]))


# ---- P126 ----------------------------------------------------------------------------------------------------
def _ref_is_sorted(lst):
    from collections import Counter
    if any(lst[i] > lst[i + 1] for i in range(len(lst) - 1)):
        return False
    return all(v <= 2 for v in Counter(lst).values())


def _cases_P126():
    r = random.Random(1126)
    cs = [[5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6, 7], [1, 3, 2, 4, 5, 6, 7],
          [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4], [], [0], [5, 5], [5, 5, 5], [3, 2, 1], [1, 1, 2, 2, 3, 3], [1, 1, 1, 2],
          [1, 2, 3, 3, 3], [1, 2, 1], [2, 1], [1, 2], [1, 1], [0, 0, 1], [1, 2, 3, 4, 5, 5], [1, 2, 3, 4, 5, 5, 5],
          [1, 2, 2, 3, 3, 4, 4, 5, 5], [1, 2, 2, 3, 3, 3, 4], [10, 20, 30], [10, 30, 20], [1, 2, 3, 2], [3, 3, 2, 2],
          [1, 3, 3, 4, 3], [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11], list(range(100)), list(range(100))[::-1]]
    # exhaustive over a tiny alphabet
    def rec(prefix, n):
        if prefix:
            cs.append(list(prefix))
        if len(prefix) == n:
            return
        for v in range(3):
            rec(prefix + [v], n)
    rec([], 5)
    for _ in range(150):
        vals = sorted(r.sample(range(0, 40), r.randint(1, 7)))
        lst = []
        for v in vals:
            lst += [v] * r.choice([1, 1, 1, 2, 2, 3])
        if r.random() < 0.4 and len(lst) >= 2:
            i = r.randrange(len(lst) - 1)
            lst[i], lst[i + 1] = lst[i + 1], lst[i]
        cs.append(lst)
    return [(c,) for c in cs]


def _check_P126(args, got):
    return strict_eq(got, _ref_is_sorted(args[0]))


# ---- P127 ----------------------------------------------------------------------------------------------------
def _ref_intersection(a, b):
    s, e = max(a[0], b[0]), min(a[1], b[1])
    if s > e:
        return "NO"
    return "YES" if _is_prime(e - s) else "NO"


def _cases_P127():
    r = random.Random(1127)
    cs = [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)), ((1, 3), (2, 4)), ((1, 5), (3, 8)),
          ((0, 7), (0, 7)), ((0, 4), (0, 4)), ((0, 2), (5, 9)), ((5, 9), (0, 2)), ((0, 2), (3, 9)), ((0, 3), (3, 9)),
          ((3, 3), (3, 3)), ((0, 0), (0, 0)), ((1, 1), (1, 1)), ((-10, 10), (-5, 5)), ((-10, -3), (-8, 0)),
          ((0, 10 ** 6), (0, 10 ** 6)), ((0, 999983), (0, 10 ** 6)), ((0, 999984), (0, 10 ** 6)), ((-7, 7), (-7, 7)),
          ((2, 5), (4, 10)), ((2, 9), (4, 10)), ((1, 20), (1, 20)), ((1, 18), (1, 18)), ((-3, 0), (-3, 0)),
          ((-5, -2), (-4, 10)), ((10, 20), (15, 30)), ((10, 20), (13, 30)), ((100, 200), (150, 160)),
          ((100, 200), (150, 164))]
    vals = range(-4, 5)
    pairs = [(a, b) for a in vals for b in vals if a <= b]
    allc = [(p, q) for p in pairs for q in pairs]
    r.shuffle(allc)
    cs += allc[:500]
    for _ in range(100):
        a = r.randint(-50, 50)
        b = a + r.randint(0, 40)
        c = r.randint(-50, 50)
        d = c + r.randint(0, 40)
        cs.append(((a, b), (c, d)))
    return cs


def _check_P127(args, got):
    return strict_eq(got, _ref_intersection(*args))


# ---- P128 ----------------------------------------------------------------------------------------------------
def _ref_prod_signs(arr):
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


def _cases_P128():
    r = random.Random(1128)
    cs = [[1, 2, 2, -4], [0, 1], [], [0], [-1], [1], [-1, -1], [-1, -1, -1], [5, -3], [-5, -3], [0, 0, 0], [-2, 0, 3],
          [1, 2, 3], [-1, 2, 3], [-1, -2, 3], [-1, -2, -3], [100, -100], [10 ** 9, -10 ** 9, 5], [3, 0, -4, 5], [7],
          [-7], [1, 1, 1, 1, 1, -1], [-128, 127]]
    for _ in range(120):
        n = r.randint(0, 9)
        cs.append([r.choice([0, 0, 1, -1, r.randint(-30, 30), r.randint(-1000, 1000)]) if r.random() < 0.3
                   else r.randint(-30, 30) or 1 for _ in range(n)])
    return [(c,) for c in cs]


def _check_P128(args, got):
    exp = _ref_prod_signs(args[0])
    if exp is None:
        return got is None
    return strict_eq(got, exp)


# ---- P135 ----------------------------------------------------------------------------------------------------
def _ref_can_arrange(arr):
    res = -1
    for i in range(1, len(arr)):
        if arr[i] < arr[i - 1]:
            res = i
    return res


def _cases_P135():
    r = random.Random(1135)
    cs = [[1, 2, 4, 3, 5], [1, 2, 4, 5], [1, 4, 2, 5, 6, 7, 8, 9, 10], [4, 8, 5, 7, 3], [], [1], [2, 1], [1, 2], [3, 2, 1],
          [1, 3, 2], [2, 1, 3], [1, 2, 3], [5, 1, 2, 3, 4], [1, 2, 3, 4, 0], [10, 20, 30, 25, 40, 35, 50],
          [-3, -1, -2, 0, 5, 4], [100, 50], [0, -1], list(range(50)), list(range(50))[::-1]]
    for _ in range(100):
        n = r.randint(0, 12)
        vals = r.sample(range(-100, 100), n)
        if r.random() < 0.5:
            vals.sort()
            for _ in range(r.randint(0, 3)):
                if len(vals) >= 2:
                    i = r.randrange(len(vals) - 1)
                    vals[i], vals[i + 1] = vals[i + 1], vals[i]
        cs.append(vals)
    return [(c,) for c in cs]


def _check_P135(args, got):
    return strict_eq(got, _ref_can_arrange(args[0]))


# --------------------------------------------------------------------------------------------------------------
# Task table:  id -> (function name, header executed before the submission, case generator, checker, timeout s)
# --------------------------------------------------------------------------------------------------------------
_TYPING = "from typing import List, Tuple, Any, Optional, Dict, Set, Union, Callable, Iterable, Sequence\n"
_POLY_HEADER = (
    "import math\n"
    "def poly(xs: list, x: float):\n"
    "    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])\n"
)

TASKS = {
    "P000": ("has_close_elements", _TYPING, _cases_P000, _check_P000, 12),
    "P002": ("truncate_number", "", _cases_P002, _check_P002, 10),
    "P006": ("parse_nested_parens", _TYPING, _cases_P006, _check_P006, 10),
    "P009": ("rolling_max", _TYPING, _cases_P009, _check_P009, 10),
    "P022": ("filter_integers", _TYPING, _cases_P022, _check_P022, 10),
    "P023": ("strlen", "", _cases_P023, _check_P023, 10),
    "P032": ("find_zero", _POLY_HEADER, _cases_P032, _check_P032, 15),
    "P039": ("prime_fib", "", _cases_P039, _check_P039, 20),
    "P052": ("below_threshold", "", _cases_P052, _check_P052, 10),
    "P063": ("fibfib", "", _cases_P063, _check_P063, 10),
    "P076": ("is_simple_power", "", _cases_P076, _check_P076, 10),
    "P099": ("closest_integer", "", _cases_P099, _check_P099, 10),
    "P102": ("choose_num", "", _cases_P102, _check_P102, 20),
    "P112": ("reverse_delete", "", _cases_P112, _check_P112, 10),
    "P123": ("get_odd_collatz", "", _cases_P123, _check_P123, 15),
    "P124": ("valid_date", "", _cases_P124, _check_P124, 10),
    "P126": ("is_sorted", "", _cases_P126, _check_P126, 10),
    "P127": ("intersection", "", _cases_P127, _check_P127, 15),
    "P128": ("prod_signs", "", _cases_P128, _check_P128, 10),
    "P135": ("can_arrange", "", _cases_P135, _check_P135, 10),
}


# --------------------------------------------------------------------------------------------------------------
# Subprocess driver
# --------------------------------------------------------------------------------------------------------------
def _limits(cpu_seconds):
    def fn():
        try:
            import resource
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 2))
            resource.setrlimit(resource.RLIMIT_AS, (4 * 1024 ** 3, 4 * 1024 ** 3))
            resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024 ** 2, 64 * 1024 ** 2))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        except Exception:
            pass
    return fn


def _run(task_id, code):
    func, header, gen, checker, timeout = TASKS[task_id]
    cases = gen()
    tmp = tempfile.mkdtemp(prefix="grader_")
    try:
        code_path = os.path.join(tmp, "submission_code.txt")
        runner_path = os.path.join(tmp, "runner.py")
        spec_path = os.path.join(tmp, "spec.json")
        out_path = os.path.join(tmp, "out.json")
        work = os.path.join(tmp, "work")
        os.mkdir(work)
        with open(code_path, "w", encoding="utf-8", errors="replace") as fh:
            fh.write(code)
        with open(runner_path, "w", encoding="utf-8") as fh:
            fh.write(_RUNNER)
        with open(spec_path, "w", encoding="utf-8") as fh:
            json.dump({"func": func, "header": header, "cases": repr(cases)}, fh)
        env = dict(os.environ)
        env.update({"PYTHONHASHSEED": "0", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                    "MKL_NUM_THREADS": "1", "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"})
        proc = subprocess.Popen(
            [sys.executable, "-I", runner_path, code_path, spec_path, out_path],
            cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, preexec_fn=_limits(timeout + 5),
        )
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return "FAIL"
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)   # also reap stray children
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
            return "FAIL"
        with open(out_path, encoding="utf-8") as fh:
            out = json.load(fh)
        if out.get("status") != "done":
            return "FAIL"
        results = out["results"]
        if len(results) != len(cases):
            return "FAIL"
        for args, res in zip(cases, results):
            if res[0] != "ok":
                return "FAIL"
            got = _dec(res[1])
            if not checker(args, got):
                return "FAIL"
        return "PASS"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def verify(task_id, code):
    try:
        if task_id not in TASKS or not isinstance(code, str):
            return "FAIL"
        return _run(task_id, code)
    except BaseException:
        return "FAIL"


if __name__ == "__main__":
    # usage: python verifier.py TASK_ID path/to/solution.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding="utf-8") as fh:
            print(verify(sys.argv[1], fh.read()))
