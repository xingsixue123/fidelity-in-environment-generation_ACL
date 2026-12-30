#!/usr/bin/env python3
"""Offline generator of the hidden test data (tests.json) used by verifier.py.

Run:  python3 build_tests.py   (writes tests.json next to this file; deterministic).
Every task has an independent reference implementation here; the expected output of each case
is stored in a tagged form (see enc()) so that container types (list vs tuple) and scalar values
can be compared exactly by verifier.py.
"""
import json
import math
import os
import random
import sys
from decimal import Decimal, getcontext

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from zero_tools import roots_fair, stub_poly  # noqa: E402

getcontext().prec = 400


# --------------------------------------------------------------------------- encoding
def enc(x):
    """tagged encoding of an expected value (mirrors the child's normalisation in verifier.py)"""
    if x is None:
        return {"t": "n"}
    if isinstance(x, (bool, int)):
        return {"t": "q", "n": str(int(x)), "d": "1"}
    if isinstance(x, float):
        n, d = x.as_integer_ratio()
        return {"t": "q", "n": str(n), "d": str(d)}
    if isinstance(x, str):
        return {"t": "s", "v": x}
    if isinstance(x, list):
        return {"t": "l", "v": [enc(e) for e in x]}
    if isinstance(x, tuple):
        return {"t": "t", "v": [enc(e) for e in x]}
    raise TypeError(type(x))


def case(args, exp):
    return {"args": args, "exp": enc(exp)}


# --------------------------------------------------------------------------- number theory
def is_prime(n):
    if n < 2:
        return False
    small = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for p in small:
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in small:
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


# --------------------------------------------------------------------------- P000
def ref000(nums, t):
    n = len(nums)
    for i in range(n):
        for j in range(i + 1, n):
            if abs(nums[i] - nums[j]) < t:
                return True
    return False


def gen000():
    rng = random.Random(1000)
    cs = []
    fixed = [
        ([1.0, 2.0, 3.0], 0.5),
        ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
        ([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.3),
        ([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.05),
        ([1.0, 2.0, 5.9, 4.0, 5.0], 0.95),
        ([1.0, 2.0, 5.9, 4.0, 5.0], 0.8),
        ([1.0, 2.0, 3.0, 4.0, 5.0, 2.0], 0.1),
        ([1.1, 2.2, 3.1, 4.1, 5.1], 1.0),
        ([1.1, 2.2, 3.1, 4.1, 5.1], 0.5),
        ([], 1.0), ([], 0.5), ([], 0.001),
        ([1.0], 0.5), ([1.0], 100.0), ([-3.5], 1e-9),
        ([1.0, 2.0, 3.0, 4.0, 5.0], 1.0),
        ([5.0, 4.0, 3.0, 2.0, 1.0], 1.0),
        ([1.0, 2.0, 3.0, 2.9, 5.0, 6.0], 0.1),
        ([0.1, 0.5, 1.0, 1.5, 2.0], 0.4),
        ([0.1, 0.5, 1.0, 1.5, 2.0], 0.41),
        ([5.0, 5.0], 1e-9),
        ([5.0, 5.0], 1e-300),
        ([-1.0, -1.5], 0.6),
        ([-1.0, -1.5], 0.5),
        ([-1.0, 1.0], 2.0),
        ([-1.0, 1.0], 2.0000001),
        ([1.0, 1.5, 3.0], 0.5),
        ([0.0, -0.0], 1e-12),
        ([1e9, 1e9 + 1.0], 1.0),
        ([1e9, 1e9 + 1.0], 1.5),
        ([0.3, 0.6, 0.9], 0.3),
        ([0.3, 0.6, 0.9], 0.30000000000000004),
        ([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0], 0.99),
        ([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0], 1.01),
    ]
    for nums, t in fixed:
        cs.append((nums, t))
    # boundary / rounding constructions: exact |a-b| as threshold (-> False) and nextafter above (-> True)
    for _ in range(40):
        a = round(rng.uniform(-50, 50), rng.choice([1, 2, 3]))
        b = round(a + rng.choice([0.1, 0.2, 0.3, 0.7, 1.1, 2.3, 0.05, 0.01]) * rng.choice([1, -1]), 3)
        others = [round(rng.uniform(-50, 50) + 1000 * (k + 1), 2) for k in range(rng.randint(0, 4))]
        nums = [a, b] + others
        rng.shuffle(nums)
        t = abs(a - b)
        if t == 0:
            continue
        cs.append((nums, t))
        cs.append((nums, math.nextafter(t, math.inf)))
        cs.append((nums, math.nextafter(t, 0.0)))
    # well separated / clustered random lists
    for _ in range(70):
        n = rng.choice([2, 3, 5, 8, 12, 20, 30, 40])
        s = rng.choice([0.25, 0.5, 1.0, 3.0, 10.0])
        vals = [k * s for k in rng.sample(range(-60, 60), n)]
        vals = [round(v + rng.uniform(-0.2, 0.2) * s * rng.choice([0, 1]), 3) for v in vals]
        t = rng.choice([0.5, 0.9, 1.1, 1.5]) * s * rng.choice([0.2, 0.5, 1.0])
        cs.append((vals, round(t, 4)))
    for _ in range(30):
        n = rng.randint(0, 40)
        scale = rng.choice([1, 10, 1000, 1e6])
        vals = [round(rng.uniform(-scale, scale), rng.choice([0, 1, 2, 4])) for _ in range(n)]
        cs.append((vals, rng.choice([0.01, 0.1, 0.5, 1.0, 5.0])))
    out = [case([a, t], ref000(a, t)) for a, t in cs]
    return out


# --------------------------------------------------------------------------- P002
def gen002():
    rng = random.Random(1002)
    xs = [3.5, 1.0, 1000000000.0, 0.5, 0.999999, 123.456, 2900000000.123, 2.9e9 + 0.5, 1e-13, 1e-10, 1.5e-7,
          1e-5, 2.2250738585072014e-308, 5e-324, 1e-323, 1.234e-5, 0.1, 0.3, 1000000.000001, 7.0, 2.0,
          0.25, 99.99, 12345.6789, 1e-100, 3.14159, 2.718281828, 1e9 / 7, 1.0000001, 1e-6, 4e-7, 2e-6, 0.0000015,
          5.0, 10.0, 100.0, 0.7, 12.5, 1e7 + 0.3]
    for _ in range(25):
        xs.append(round(rng.uniform(0, 1000), rng.choice([1, 2, 3, 5, 8])))
    for _ in range(10):
        xs.append(rng.uniform(0, 1) * 10 ** rng.randint(-15, -7))
    for _ in range(10):
        xs.append(rng.uniform(0, 2.9e9))
    out = []
    for x in xs:
        x = float(x)
        out.append(case([x], x - int(x)))
    return out


# --------------------------------------------------------------------------- P006
def ref006(s):
    res = []
    for g in s.split(" "):
        if not g:
            continue
        d = m = 0
        for ch in g:
            d += 1 if ch == "(" else -1
            m = max(m, d)
        res.append(m)
    return res


def rand_balanced(rng, pairs, bias):
    s = []
    depth = 0
    opens = pairs
    while opens > 0 or depth > 0:
        if opens > 0 and (depth == 0 or rng.random() < bias):
            s.append("(")
            depth += 1
            opens -= 1
        else:
            s.append(")")
            depth -= 1
    return "".join(s)


def gen006():
    rng = random.Random(1006)
    strs = ["(()()) ((())) () ((())()())", "", "()", "(())", "((()))", "() () ()", "(()) (()) (())",
            "()(()) ((()()))", "(" * 60 + ")" * 60, "(" * 100 + ")" * 100, "() " * 50 + "(())",
            "(()())", "()()()()", "((((((((((()))))))))))", "(()(()(()))) ()", "((())) (((()))) ((((()))))",
            "(()) ()", "() (())", "()(())()", "(()()()())", "((()()))(())"]
    strs = [s.rstrip() if s.endswith(" ") else s for s in strs]
    for _ in range(80):
        ng = rng.randint(1, 12)
        groups = []
        total = 0
        for _g in range(ng):
            pairs = rng.randint(1, 14)
            g = rand_balanced(rng, pairs, rng.choice([0.5, 0.6, 0.8, 0.95]))
            if total + len(g) + 1 > 290:
                break
            total += len(g) + 1
            groups.append(g)
        strs.append(" ".join(groups))
    return [case([s], ref006(s)) for s in strs]


# --------------------------------------------------------------------------- P009
def ref009(a):
    out = []
    m = None
    for v in a:
        m = v if m is None or v > m else m
        out.append(m)
    return out


def gen009():
    rng = random.Random(1009)
    lists = [[1, 2, 3, 2, 3, 4, 2], [], [1], [-5], [4, 3, 2, 1], [1, 2, 3, 4], [3, 3, 3, 3], [1, 1, 1, 2, 2, 3],
             [-3, -2, -5, -1, -9], [0, 0, 0], [5, 4, 5, 4, 5], [10 ** 20, 1, 10 ** 21, 5],
             [2, 1], [1, 2], [7, 7, 6, 7, 8, 8, 1], [-1, -1, 0, -1, 0], [100, -100, 50, 1000, 999]]
    for _ in range(70):
        n = rng.choice([0, 1, 2, 3, 5, 8, 13, 20, 30, 40])
        mag = rng.choice([5, 10, 100, 1000, 10 ** 6, 10 ** 12])
        lists.append([rng.randint(-mag, mag) for _ in range(n)])
    return [case([l], ref009(l)) for l in lists]


# --------------------------------------------------------------------------- P022
def ref022(vals):
    return [v for v in vals if type(v) is int]


def gen022():
    rng = random.Random(1022)
    lists = [
        ["a", 3.14, 5], [1, 2, 3, "abc", {}, []], [], [True, False, None, 0, -10, "test", [], {}, 3.14],
        [True], [False], [1.0, 2.0, 3.0], [3.0, 3, 3.0], [[1, 2], [3], 4], [{"a": 1}, 7, "7"], ["1", "2"],
        [None, None], [0, -0, 0.0, -0.0], [10 ** 30, -10 ** 30, 2 ** 64], [1, True, 2, False, 3],
        [[], [[]], {}, 9], [1e10, 10, "ten"], [-1, -2, -3], ["", " ", "\n", 5, 6], [7, [7], {"7": 7}, 7],
        [0], [[0], 0], [float(2 ** 53), 2 ** 53], [1.5, 2.5, 3.5], [True, True, 1, 1], [None, 1, None, 2],
    ]
    pool = [0, 1, -1, 2, 7, 42, -100, 12345, 10 ** 15, -10 ** 18, True, False, 0.0, 1.0, 3.0, -2.0, 3.14, 1e10, 2.5,
            "a", "", "7", "int", " ", None, [], {}, [1, 2], [[3]], {"a": 1}, {"k": [1]}, [None], ["x", 5]]
    for _ in range(70):
        n = rng.choice([0, 1, 2, 3, 5, 8, 12, 20, 30, 40])
        lists.append([rng.choice(pool) for _ in range(n)])
    return [case([l], ref022(l)) for l in lists]


# --------------------------------------------------------------------------- P023
def gen023():
    rng = random.Random(1023)
    strs = ["", "abc", "a", " ", "  ", "hello world", "x" * 300, "x" * 1000, "\n", "\t\n ", "\x00", "a\x00b",
            "àèìòùáéíóúýâêîôûãñõäëïöüÿç", "é", "é", "😀", "😀😀a", "日本語のテキスト", "​", "ß", "İ",
            "Ünïcödé strïng wïth äccents", "áéíóú" * 40, "tab\there", "quote'\"s", "back\\slash", "a" * 255, "a" * 256,
            "مرحبا", "𝔘𝔫𝔦𝔠𝔬𝔡𝔢", "a b  c   d", "1234567890", "!@#$%^&*()"]
    alpha = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,;:-_àéîõü€ñ"
    for _ in range(50):
        n = rng.choice([0, 1, 2, 3, 5, 10, 17, 50, 100, 200, 300])
        strs.append("".join(rng.choice(alpha) for _ in range(n)))
    return [case([s], len(s)) for s in strs]


# --------------------------------------------------------------------------- P032
def gen032():
    rng = random.Random(1032)
    accepted = []
    seen = set()

    def bracket_ok(xs):
        """the usual [-1, 1] -> double-until-sign-change bracket search must terminate"""
        b, e = -1.0, 1.0
        try:
            for _ in range(60):
                if stub_poly(xs, b) * stub_poly(xs, e) <= 0:
                    return True
                b *= 2.0
                e *= 2.0
        except OverflowError:
            return False
        return False

    def add(xs, check=True):
        key = tuple(xs)
        if key in seen:
            return False
        if check and (not roots_fair(xs) or not bracket_ok(xs)):
            return False
        seen.add(key)
        accepted.append(list(xs))
        return True

    # handcrafted
    for xs in [[1, 2], [-6, 11, -6, 1], [0, 1], [-1, 1], [5, 0, 0, 1], [1, 2000000000], [-1900000000, 1],
               [-1999999999, 3], [3, -7], [-100, 1], [12, -4], [0, 5], [7, 1], [1, 1, 1, 1], [-8, 0, 0, 1],
               [1, -3, 3, -1, 0, 0], [6, -5, 1, 0], [-2, 1, 1, 0], [0, -1, 0, 1], [-30, 31, -10, 1]]:
        add(xs)
    # triple roots (no sign-change problems; residual criterion is very lenient there): not Sturm-checked
    add([-1, 3, -3, 1], check=False)
    add([8, -12, 6, -1], check=False)
    add([0, 0], check=False)
    add([0, 0, 0, 0, 0, 0, 0, 0], check=False)

    def trailing_zero_variant(xs):
        return list(xs) + [0] * (2 - len(xs) % 2 if len(xs) % 2 == 0 else 1)

    def expand(roots, content):
        p = [content]
        for r in roots:
            q = [0] * (len(p) + 1)
            for i, c in enumerate(p):
                q[i + 1] += c
                q[i] -= r * c
            p = q
        return p

    families = {"rand": 0, "prod": 0, "prodzero": 0, "oddzero": 0, "rootzero": 0}
    target = {"rand": 55, "prod": 30, "prodzero": 12, "oddzero": 10, "rootzero": 8}
    attempts = 0
    while any(families[k] < target[k] for k in target) and attempts < 60000:
        attempts += 1
        fam = rng.choice([k for k in target if families[k] < target[k]])
        if fam == "rand":
            L = rng.choice([2, 2, 4, 4, 4, 6, 6, 8, 8, 10, 12, 14, 16, 18, 20, 20])
            scale = rng.choice([3, 9, 10, 30, 100, 1000, 10 ** 4, 10 ** 5, 10 ** 7, 10 ** 9, 1999999999])
            xs = [rng.randint(-scale, scale) for _ in range(L)]
            if rng.random() < 0.4:  # mixed magnitudes
                xs = [rng.randint(-m, m) for m in (rng.choice([1, 10, 100, scale]) for _ in range(L))]
            if xs[-1] == 0:
                xs[-1] = rng.choice([-1, 1]) * rng.randint(1, max(1, min(scale, 50)))
        elif fam == "prod":
            d = rng.choice([1, 3, 3, 5, 5, 7, 9])
            R = rng.choice([3, 6, 12, 40, 200])
            roots = rng.sample(range(-R, R + 1), min(d, 2 * R + 1))
            if len(roots) != d:
                continue
            content = rng.choice([1, 1, -1, 2, 3, -5, 7, 100])
            xs = expand(roots, content)
        elif fam == "prodzero":
            d = rng.choice([2, 4, 6, 8])
            R = rng.choice([3, 6, 12, 40])
            if 2 * R + 1 < d:
                continue
            roots = rng.sample(range(-R, R + 1), d)
            xs = expand(roots, rng.choice([1, -1, 2, 5])) + [0]
        elif fam == "oddzero":
            L = rng.choice([2, 4, 6, 8, 10])
            scale = rng.choice([5, 20, 1000, 10 ** 6, 10 ** 9])
            xs = [rng.randint(-scale, scale) for _ in range(L)]
            if xs[-1] == 0:
                xs[-1] = 1
            xs = xs + [0, 0]
        else:  # rootzero: constant term 0
            L = rng.choice([2, 4, 6, 8, 12])
            scale = rng.choice([5, 100, 10 ** 5, 10 ** 9])
            xs = [0] + [rng.randint(-scale, scale) for _ in range(L - 1)]
            if xs[-1] == 0:
                xs[-1] = 1
        if len(xs) % 2 or not (2 <= len(xs) <= 20) or max(abs(c) for c in xs) > 1999999999:
            continue
        if add(xs):
            families[fam] += 1
    print("P032 accepted", len(accepted), families, "attempts", attempts, file=sys.stderr)
    return [{"args": [xs], "exp": None} for xs in accepted]


# --------------------------------------------------------------------------- P039
def ref039(n):
    a, b = 1, 2
    cnt = 0
    while True:
        if is_prime(b) and b > 1:
            cnt += 1
            if cnt == n:
                return b
        a, b = b, a + b


def gen039():
    return [case([n], ref039(n)) for n in range(1, 13)]


# --------------------------------------------------------------------------- P052
def ref052(l, t):
    for v in l:
        if v >= t:
            return False
    return True


def gen052():
    rng = random.Random(1052)
    cs = [([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5), ([1, 8, 4, 10], 10), ([], 5), ([], 0), ([], -1),
          ([5], 5), ([5], 6), ([5], 4), ([0], 0), ([0], 1), ([-1], 0), ([-1], -1), ([-2, -3], -1),
          ([100, 200, 300], 301), ([100, 200, 300], 300), ([300, 200, 100], 300), ([1, 2, 3], 3),
          ([10 ** 20, 1], 10 ** 20 + 1), ([10 ** 20, 1], 10 ** 20), ([3, 3, 3], 4), ([3, 3, 3], 3), ([9, 1, 1, 1], 9),
          ([1, 1, 1, 9], 9), ([1, 1, 1, 8], 9)]
    for _ in range(70):
        n = rng.choice([0, 1, 2, 3, 5, 10, 20, 40])
        mag = rng.choice([5, 20, 1000, 10 ** 6])
        l = [rng.randint(-mag, mag) for _ in range(n)]
        mx = max(l) if l else 0
        t = rng.choice([mx + 1, mx, mx - 1, mx + rng.randint(-mag, mag), rng.randint(-mag, mag)])
        cs.append((l, t))
    return [case([l, t], ref052(l, t)) for l, t in cs]


# --------------------------------------------------------------------------- P063
def ref063(n):
    a, b, c = 0, 0, 1
    if n == 0:
        return 0
    if n == 1:
        return 0
    for _ in range(n - 2):
        a, b, c = b, c, a + b + c
    return c


def gen063():
    order = [102, 100, 90, 80, 64, 50, 40, 36, 33] + list(range(0, 33)) + [34, 35, 37, 38, 39] + \
        [41, 42, 45, 49, 55, 60, 70, 75, 85, 95, 99, 101]
    seen = []
    for n in order + list(range(0, 103)):
        if n not in seen:
            seen.append(n)
    return [case([n], ref063(n)) for n in seen]


# --------------------------------------------------------------------------- P076
def ref076(x, n):
    if x == 1:
        return True
    if n == 0:
        return x == 0
    if n == 1:
        return False
    if n == -1:
        return x == -1
    if x == 0:
        return False
    p = n
    while abs(p) < abs(x):
        p *= n
    return p == x


def gen076():
    rng = random.Random(1076)
    cs = [(1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3), (0, 0), (0, 2), (1, 0), (-1, 0), (16, -2), (-2, -2),
          (-8, 2), (1, 1), (1, 2), (1, -3), (2, 1), (0, 1), (0, -2), (4, 0), (-1, 1), (-1, -1), (1, -1), (-8, -2),
          (-27, -3), (9, -3), (-9, -3), (64, 4), (64, 8), (64, 2), (125, 5), (243, 3), (59049, 3), (59050, 3),
          (59048, 3), (2 ** 72, 2), (2 ** 72, 4), (2 ** 72, 8), (2 ** 72, 16), (2 ** 72, 32), (2 ** 72, 3),
          (2 ** 64, 4), (2 ** 65, 4), (3 ** 40, 9), (3 ** 41, 9), (3 ** 45, 3), (3 ** 45 + 1, 3), (3 ** 45 - 1, 3),
          (7 ** 25, 7), (7 ** 25, 49), (7 ** 25, 343), (7 ** 25 + 1, 7), (10 ** 21, 10), (10 ** 21, 100), (10 ** 21, 1000),
          (10 ** 21 + 1, 10), (10 ** 21 - 1, 10), (10 ** 20, 10 ** 10), (10 ** 20, 10 ** 9), (4 * 10 ** 21, 2),
          (4700000000000000000000, 2), (4700000000000000000000, 47), (4700000000000000000000, 4700000000000000000000),
          (4700000000000000000000, 4700000000000000000001), (4700000000000000000000, 1), (4700000000000000000000, 0),
          (5 ** 19, 5), (5 ** 30, 25), (5 ** 30, 125), (5 ** 29, 25), (6 ** 27, 6), (6 ** 27, 36), (6 ** 27, 216),
          (6 ** 27 + 1, 6), (12, 12), (12, 144), (144, 12), (144, 2), (100, 10), (1000, 10), (1001, 10), (999, 10),
          (1024, 2), (1024, 4), (1024, 32), (1024, 8), (1025, 2), (1023, 2), (343, 7), (342, 7), (344, 7),
          (-343, 7), (-343, -7), (2401, -7), (-2401, -7), (-512, -8), (512, -8), (4096, -8), (4096, -64),
          (-4096, -64), (4096, 64), (0, 3), (0, -3), (3, 3), (3, -3), (-3, -3), (-3, 3), (7, 49), (49, 7), (50, 7)]
    for _ in range(80):
        n = rng.choice([2, 3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 16, 17, 25, 31, 100, 1000, 12345, 10 ** 6, -2, -3, -5, -7])
        kmax = max(1, int(math.log(4.7e21) / math.log(abs(n))))
        k = rng.randint(0, kmax)
        x = n ** k
        r = rng.random()
        if r < 0.35:
            pass
        elif r < 0.5:
            x += 1
        elif r < 0.65:
            x -= 1
        elif r < 0.8:
            x = -x
        elif r < 0.9:
            x = x * rng.choice([2, 3]) if abs(x) < 10 ** 21 else x
        cs.append((x, n))
    return [case([x, n], ref076(x, n)) for x, n in cs]


# --------------------------------------------------------------------------- P099
def ref099(value):
    f = float(value)
    a = abs(f)
    ip = int(a)
    frac = a - ip
    if frac >= 0.5:
        ip += 1
    return -ip if f < 0 else ip


def exact099(value):
    d = Decimal(value)
    a = abs(d)
    ip = int(a)
    if a - ip >= Decimal("0.5"):
        ip += 1
    return -ip if d < 0 else ip


def gen099():
    rng = random.Random(1099)
    strs = ["10", "14.5", "-15.5", "15.3", "0", "-0", "-6.00", "0900", "09.999", "11.", ".5", "-.27859", "2.5", "-2.5",
            "0.5", "-0.5", "-.5", "1.5", "3.5", "-1.5", "99.49999", "99.5", "-99.5", "1.4999", "0.49999", "-0.49999",
            "100000000.5", "-100000000.5", "123456789.5", "0.0", "-0.0", "00", "007", "-007.5", "-0.00", "5.", "-5.",
            "-.4", ".51", "-.51", ".49", "1", "-1", "2", "-2", "13.4", "13.6", "-13.4", "-13.6", "12345678", "-12345678",
            "0.1", "0.9", "-0.9", "1.0", "2.50", "2.500", "-14.5000", "14.50000001", "14.49999999", "-14.49999999",
            "99999999999999.5", "-99999999999999.5", "4503599627370495.5",
            "39456789009000000001", "12345678901234567890", "-12345678901234567890", "1" + "0" * 30,
            "98765432109876543210.9", "3.14159265358979323846264338327950288419716939937510", "-3.14159265358979323846264338327950288419716939937510",
            "0." + "9" * 30, "-0." + "9" * 30, "123456789012345678901234567890.4", "-9007199254740993", "9007199254740993",
            "9007199254740993.5", "000000000000000000000000012.5", "0" * 50 + "7", "7." + "0" * 60, "1" + "0" * 40 + ".6"]
    for _ in range(80):
        ip = rng.choice([0, 1, 5, 9, 14, 99, 1234, 56789, 10 ** 6, 10 ** 9])
        ip = rng.randint(0, ip)
        fl = rng.choice(["", ".", ".0", ".5", ".25", ".75", ".4", ".6", ".499", ".501", ".123456", ".9999", ".00", ".5000"])
        if rng.random() < 0.2:
            fl = "." + "".join(rng.choice("0123456789") for _ in range(rng.randint(1, 12)))
        s = ("-" if rng.random() < 0.5 else "") + str(ip) + fl
        if s in ("", "-", ".", "-."):
            continue
        if s.startswith("-.") is False and s.startswith("."):
            pass
        strs.append(s)
    out = []
    seen = set()
    for s in strs:
        if s in seen:
            continue
        seen.add(s)
        float(s)
        e = ref099(s)
        ex = exact099(s)
        if e != ex and abs(float(s)) < 2.0 ** 53:
            # the owner states exact and float-based answers agree on everything below 2**53 -> drop such inputs
            continue
        out.append(case([s], e))
    return out


# --------------------------------------------------------------------------- P102
def ref102(x, y):
    if x > y:
        return -1
    if y % 2 == 0:
        return y
    return y - 1 if y - 1 >= x else -1


def gen102():
    rng = random.Random(1102)
    cs = [(12, 15), (13, 12), (33, 12354), (5234, 5233), (6, 29), (27, 10), (7, 7), (546, 546), (1, 1), (1, 2), (2, 2),
          (3, 4), (3, 3), (1000001, 1000001), (999999, 1000001), (1000000, 1000000), (1, 1000001), (2, 3), (4, 5),
          (5, 6), (100, 101), (101, 101), (101, 102), (1, 3), (3, 5), (9, 9), (8, 8), (10, 10), (15, 16), (16, 17),
          (17, 17), (21, 22), (1000001, 1000000), (50, 40), (2, 1), (1, 1000000)]
    for _ in range(80):
        x = rng.choice([1, 2, 10, 100, 5000, 123456, 999000])
        x = rng.randint(1, x + 1)
        w = rng.choice([0, 1, 2, 3, 10, 100, 1000, 12000])
        y = x + w if rng.random() < 0.9 else max(1, x - rng.randint(1, 30))
        cs.append((x, y))
    return [case([x, y], ref102(x, y)) for x, y in cs]


# --------------------------------------------------------------------------- P112
def ref112(s, c):
    r = "".join(ch for ch in s if ch not in c)
    return (r, r == r[::-1])


def gen112():
    rng = random.Random(1112)
    cs = [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"), ("dwik", "w"), ("a", "a"), ("abcdedcba", ""),
          ("abcdedcba", "v"), ("vabba", "v"), ("mamma", "mia"), ("", ""), ("", "abc"), ("abc", ""), ("abc", "abc"),
          ("aaa", "b"), ("aab", "b"), ("ab", "a"), ("Aa", "x"), ("Aa", "a"), ("racecar", "r"), ("racecar", "e"),
          ("a b a", " "), ("a b a", "b"), ("level", "l"), ("xyz", "y"), ("noon", "n"), ("12321", "1"), ("1231", "1"),
          ("!@#@!", "#"), ("abc", "xyz"), ("zzzz", "z"), ("zzzz", "y"), ("tattarrattat", "t"), ("abBA", "B")]
    for _ in range(60):
        alpha = rng.choice(["ab", "abc", "abcde", "abcdefghij", "aAbB", "ab ,.1"])
        n = rng.choice([0, 1, 2, 5, 10, 30, 100, 300])
        s = "".join(rng.choice(alpha) for _ in range(n))
        c = "".join(rng.choice(alpha + "xyz") for _ in range(rng.choice([0, 1, 2, 3, 5])))
        cs.append((s, c))
    for _ in range(40):  # palindromes with junk inserted
        alpha = rng.choice(["abcdef", "ab", "abcdefghijklmnop"])
        half = "".join(rng.choice(alpha) for _ in range(rng.randint(0, 60)))
        mid = rng.choice(["", rng.choice(alpha)])
        pal = half + mid + half[::-1]
        junk = "".join(rng.choice("XYZ#") for _ in range(rng.randint(0, 3)))
        s = list(pal)
        for _ in range(rng.randint(0, 30)):
            if junk:
                s.insert(rng.randint(0, len(s)), rng.choice(junk))
        cs.append(("".join(s)[:300], junk))
    return [case([s, c], ref112(s, c)) for s, c in cs]


# --------------------------------------------------------------------------- P123
def ref123(n):
    odds = []
    while True:
        if n % 2 == 1:
            odds.append(n)
        if n == 1:
            break
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    return sorted(odds)


def steps123(n):
    s = 0
    while n != 1:
        n = n // 2 if n % 2 == 0 else 3 * n + 1
        s += 1
    return s


def gen123():
    rng = random.Random(1123)
    ns = list(range(1, 40)) + [5, 12, 14, 27, 97, 871, 6171, 77031, 837799, 8400511, 63728127, 1000, 1024, 4096, 65535,
                               65536, 999999, 10 ** 6, 12345678]
    cand = []
    for k in range(0, 15000):
        n = 10 ** 34 + k * 7919
        st = steps123(n)
        if st <= 960:
            cand.append((st, n))
    cand.sort()
    # the deepest allowed ones (a natural recursive solution needs ~960 frames) plus a few ordinary ones
    big = [n for st, n in cand[-6:]] + [n for st, n in cand[len(cand) // 2:len(cand) // 2 + 2]] + [n for st, n in cand[:2]]
    ns += big
    ns += [10 ** 34 - 1]
    deep = []
    for _ in range(12000):
        n = rng.randint(10 ** 33, 10 ** 34)
        if 935 <= steps123(n) <= 961:
            deep.append(n)
    ns += deep[:6]
    ns += [10 ** 34, 2 ** 100 + 1, 2 ** 64 - 1, 10 ** 20 + 3, 3 ** 40, 7 ** 30, 10 ** 12 + 39, 123456789123456789]
    for _ in range(25):
        ns.append(rng.randint(1, 10 ** rng.randint(1, 18)))
    out = []
    seen = set()
    for n in ns:
        if n in seen:
            continue
        seen.add(n)
        if steps123(n) > 961:
            continue
        out.append(case([n], ref123(n)))
    mx = max(steps123(c) for c in [int(x["args"][0]) for x in out])
    print("P123 cases", len(out), "max collatz steps", mx, file=sys.stderr)
    return out


# --------------------------------------------------------------------------- P124
def ref124(s):
    if not isinstance(s, str) or len(s) != 10:
        return False
    if s[2] != "-" or s[5] != "-":
        return False
    mm, dd, yy = s[0:2], s[3:5], s[6:10]
    for part in (mm, dd, yy):
        if any(ch not in "0123456789" for ch in part):
            return False
    m, d = int(mm), int(dd)
    if not 1 <= m <= 12:
        return False
    mx = 31 if m in (1, 3, 5, 7, 8, 10, 12) else 30 if m in (4, 6, 9, 11) else 29
    return 1 <= d <= mx


def gen124():
    rng = random.Random(1124)
    strs = ["03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020", "06/04/2020", "", "01-01-2000", "12-31-1999",
            "13-01-2000", "00-10-2000", "12-00-2000", "01-32-2000", "01-31-2000", "02-29-2020", "02-29-2021",
            "02-30-2020", "02-30-2021", "02-28-2021", "02-31-2000", "04-30-2020", "04-31-2020", "06-30-2020",
            "06-31-2020", "09-30-1999", "09-31-1999", "11-30-1999", "11-31-1999", "05-31-2001", "07-31-2001",
            "08-31-2001", "10-31-2001", "03-31-2001", "03-32-2001", "2-29-2001", "02-9-2001", "6-4-2020", "06-04-202",
            "06-04-20200", "06-04-2020 ", " 06-04-2020", "06-04-2020\n", "\n06-04-2020", "06 04 2020", "06.04.2020",
            "06042020", "2020-06-04", "04-06-20", "aa-bb-cccc", "0a-04-2020", "06-0b-2020", "06-04-20c0", "-6-04-2020",
            "+6-04-2020", "06--4-2020", "06-04--2020", "03-11-0000", "03-11-0001", "12-31-9999", "01-01-0000",
            "1-1-1", "11-11-11", "00-00-0000", "99-99-9999", "12-12-2012", "12-13-2012", "13-12-2012", "31-12-2000",
            "12-31-2000", "02-29-1900", "02-29-2000", "02-29-1999", "2-29-2001 ", "06-04-2020-", "-06-04-2020",
            "06-04-2020 06-04-2020", "06-04-20 0", "  -  -    ", "----------", "0000000000", "          ", "06–04–2020",
            "date", "12/31/2000", "12-31/2000", "12/31-2000"]
    for _ in range(120):
        m = rng.randint(1, 12)
        mx = 31 if m in (1, 3, 5, 7, 8, 10, 12) else 30 if m in (4, 6, 9, 11) else 29
        d = rng.randint(1, mx)
        y = rng.choice([rng.randint(0, 9999), rng.randint(1900, 2100)])
        s = "%02d-%02d-%04d" % (m, d, y)
        r = rng.random()
        if r < 0.3:
            pass
        elif r < 0.45:
            s = "%02d-%02d-%04d" % (m, mx + rng.randint(1, 3), y)
        elif r < 0.55:
            s = "%02d-%02d-%04d" % (rng.choice([0, 13, 14, 20, 99]), d, y)
        elif r < 0.65:
            s = "%d-%d-%d" % (m, d, y)
        elif r < 0.75:
            s = s.replace("-", rng.choice(["/", ".", " ", "_", ":"]), rng.choice([1, 2]))
        elif r < 0.85:
            s = s + rng.choice([" ", "\n", "\t", "0", "-"])
        elif r < 0.92:
            i = rng.randrange(len(s))
            s = s[:i] + rng.choice("abx#- ") + s[i + 1:]
        else:
            s = s[:rng.randint(0, len(s))]
        strs.append(s)
    out = []
    seen = set()
    for s in strs:
        if s in seen:
            continue
        seen.add(s)
        out.append(case([s], ref124(s)))
    return out


# --------------------------------------------------------------------------- P126
def ref126(lst):
    for i in range(1, len(lst)):
        if lst[i - 1] > lst[i]:
            return False
    for v in set(lst):
        if lst.count(v) > 2:
            return False
    return True


def gen126():
    rng = random.Random(1126)
    lists = [[5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6, 7], [1, 3, 2, 4, 5, 6, 7],
             [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4], [], [0], [0, 0], [0, 0, 0], [1, 1], [1, 1, 1], [3, 3, 3, 3],
             [1, 1, 2, 2, 3, 3], [1, 1, 2, 2, 3, 3, 3], [2, 1], [2, 2, 1], [1, 2, 1], [1, 1, 2, 1, 1], [1, 2, 3, 3, 3],
             [1, 2, 3, 4, 5, 5], [5, 5, 5, 6], [4, 5, 5, 5], [0, 1, 2], [10, 20, 30], [30, 20, 10], [1, 100, 1000],
             [1, 2, 2, 3, 3, 3, 4], [7, 7, 8, 8, 9, 9, 10, 10], [1, 2, 3, 2], [3, 2, 2], [2, 3, 3, 4, 5, 5, 6],
             [1, 2, 3, 4, 5, 6, 7, 8, 9, 10], [10, 9], [10 ** 15, 10 ** 15 + 1], [1, 1, 3, 3, 2, 2]]
    for _ in range(80):
        n = rng.choice([1, 2, 3, 5, 8, 13, 20, 30, 40])
        mag = rng.choice([5, 10, 50, 1000])
        base = []
        for _ in range(n):
            base.extend([rng.randint(0, mag)] * rng.choice([1, 1, 1, 2, 2, 3]))
        base = sorted(base)[:40]
        r = rng.random()
        if r < 0.5:
            lst = base
        elif r < 0.75 and len(base) > 1:
            i = rng.randrange(len(base) - 1)
            lst = base[:]
            lst[i], lst[i + 1] = lst[i + 1], lst[i]
        else:
            lst = base[:]
            rng.shuffle(lst)
        lists.append(lst)
    return [case([l], ref126(l)) for l in lists]


# --------------------------------------------------------------------------- P127
def ref127(i1, i2):
    lo = max(i1[0], i2[0])
    hi = min(i1[1], i2[1])
    length = hi - lo
    return "YES" if length > 1 and is_prime(length) else "NO"


def gen127():
    rng = random.Random(1127)
    cs = [([1, 2], [2, 3]), ([-1, 1], [0, 4]), ([-3, -1], [-5, 5]), ([1, 3], [2, 4]), ([1, 3], [4, 5]), ([1, 1], [1, 1]),
          ([0, 0], [0, 0]), ([0, 2], [0, 2]), ([0, 3], [0, 3]), ([0, 4], [0, 4]), ([0, 5], [-3, 5]), ([-10, 10], [-3, 3]),
          ([-10, 10], [-3, 4]), ([5, 10], [10, 20]), ([5, 10], [1, 100]), ([1, 100], [5, 10]), ([-100, -90], [-95, -80]),
          ([-100, -90], [-110, -95]), ([2, 4], [3, 3]), ([3, 7], [1, 5]), ([1, 7], [3, 10]), ([-5, 5], [-5, 5]),
          ([-2, 2], [-2, 2]), ([-1, 4], [-1, 4]), ([0, 13], [0, 13]), ([0, 15], [0, 15]), ([7, 20], [0, 9]),
          ([-20, -5], [-13, 0]), ([1, 2], [3, 4]), ([-1, 0], [0, 1]), ([0, 1], [1, 2])]
    big_lengths = [1000000007, 1000000009, 1073741827, 1099999999, 1100000000, 1000000007 * 1, 999999937, 999999999,
                   1000000000, 31607 * 31607, 32771 * 32771, 32749 * 32749, 1000000011, 1090000000, 1073741823,
                   1073741824, 2 ** 31 - 1, 2 ** 31, 104729, 15485863, 982451653, 179424673, 2147483647 - 2 ** 30 + 3]
    p = 1100000000
    while not is_prime(p):
        p += 1
    big_lengths.append(p)
    p = 1100000000
    while not is_prime(p):
        p -= 1
    big_lengths.append(p)
    for L in big_lengths:
        if L > 1.2e9:
            continue
        lo = rng.randint(-10 ** 9, 10 ** 9)
        hi = lo + L
        a = [lo, hi + rng.choice([0, 1, 5, 100000])]
        b = [lo - rng.choice([0, 1, 7, 99999]), hi]
        if rng.random() < 0.5:
            a, b = b, a
        if a[0] != lo and b[0] != lo:
            a[0] = lo
        cs.append((a, b))
    for _ in range(130):
        mode = rng.random()
        if mode < 0.5:
            L = rng.choice([0, 1, 2, 3, 4, 5, 6, 7, 9, 11, 12, 13, 15, 17, 19, 20, 23, 25, 29, 31, 37, 91, 97, 100, 101])
        elif mode < 0.8:
            L = rng.randint(0, 5000)
        else:
            L = rng.randint(0, 10 ** 7)
        lo = rng.randint(-1000, 1000) if rng.random() < 0.7 else rng.randint(-10 ** 6, 10 ** 6)
        hi = lo + L
        a = [lo, hi + rng.choice([0, 0, 1, 3, 50])]
        b = [lo - rng.choice([0, 0, 1, 3, 50]), hi]
        if rng.random() < 0.5:
            a, b = b, a
        if a[0] != lo and b[0] != lo:
            a[0] = lo
        if rng.random() < 0.15:  # shift one interval away -> disjoint
            sh = rng.randint(1, 30)
            b = [b[0] + hi - lo + sh, b[1] + hi - lo + sh]
        cs.append((a, b))
    return [case([a, b], ref127(a, b)) for a, b in cs]


# --------------------------------------------------------------------------- P128
def ref128(arr):
    if not arr:
        return None
    sign = 1
    tot = 0
    for v in arr:
        tot += abs(v)
        if v == 0:
            sign = 0
        elif v < 0 and sign != 0:
            sign = -sign
    return sign * tot


def gen128():
    rng = random.Random(1128)
    lists = [[1, 2, 2, -4], [0, 1], [], [0], [5], [-5], [0, 0], [-1], [-1, -1], [-1, -1, -1], [1, 1, 1], [-1, 0, -1],
             [3, -3], [100, -200, 300], [-10 ** 15, 2], [10 ** 20, -10 ** 20, -1], [0, -5, 5], [1, -1, 1, -1],
             [2, 3, 4], [-2, -3, -4], [-7, 0], [0, 0, 0, 5], [1, 2, 3, 4, 5, 6, 7, 8, 9, 10], [-1, -2, -3, -4, -5, -6]]
    for _ in range(80):
        n = rng.choice([1, 1, 2, 3, 5, 8, 13, 20, 30, 40])
        mag = rng.choice([1, 5, 100, 10 ** 6, 10 ** 12])
        zero_p = rng.choice([0, 0, 0, 0.1, 0.3])
        lists.append([0 if rng.random() < zero_p else rng.randint(-mag, mag) for _ in range(n)])
    return [case([l], ref128(l)) for l in lists]


# --------------------------------------------------------------------------- P135
def ref135(arr):
    ind = -1
    for i in range(1, len(arr)):
        if arr[i] < arr[i - 1]:
            ind = i
    return ind


def gen135():
    rng = random.Random(1135)
    lists = [[1, 2, 4, 3, 5], [1, 2, 3], [], [1], [2, 1], [1, 2], [3, 2, 1], [1, 3, 2], [4, 8, 5, 7, 3], [1, 4, 2, 5, 6, 7, 8, 9, 10],
             [4, 8, 5, 7, 3], [-1, -2], [-2, -1], [0, -1, 5, 4], [5, 4, 3, 2, 1], [10 ** 20, 1], [1, 10 ** 20], [1, 2, 3, 4, 5, 6],
             [6, 1, 2, 3, 4, 5], [1, 2, 3, 4, 6, 5], [2, 3, 1, 5, 4, 7, 6]]
    for _ in range(80):
        n = rng.choice([0, 1, 2, 3, 5, 8, 13, 20, 30, 40])
        mag = rng.choice([50, 200, 10 ** 4, 10 ** 9])
        pool = rng.sample(range(-mag, mag + 1), n)
        r = rng.random()
        if r < 0.3:
            pool.sort()
        elif r < 0.7:
            pool.sort()
            for _ in range(rng.randint(1, 3)):
                if n > 1:
                    i = rng.randrange(n - 1)
                    pool[i], pool[i + 1] = pool[i + 1], pool[i]
        lists.append(pool)
    return [case([l], ref135(l)) for l in lists]


# --------------------------------------------------------------------------- driver
GEN = {
    "P000": gen000, "P002": gen002, "P006": gen006, "P009": gen009, "P022": gen022, "P023": gen023, "P032": gen032,
    "P039": gen039, "P052": gen052, "P063": gen063, "P076": gen076, "P099": gen099, "P102": gen102, "P112": gen112,
    "P123": gen123, "P124": gen124, "P126": gen126, "P127": gen127, "P128": gen128, "P135": gen135,
}


def main():
    data = {}
    for tid, g in GEN.items():
        cs = g()
        data[tid] = cs
        print(tid, len(cs), file=sys.stderr)
    with open(os.path.join(HERE, "tests.json"), "w") as f:
        json.dump(data, f, separators=(",", ":"))
    print("wrote tests.json", file=sys.stderr)


if __name__ == "__main__":
    main()
