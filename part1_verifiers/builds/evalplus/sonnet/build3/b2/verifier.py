"""Hidden grader for the batch_2 function-level tasks.

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Every submission is executed in its own subprocess (sys.executable -I) with a
wall-clock timeout; the grader process never executes submitted code.  The
subprocess only receives test *inputs* and returns the raw outputs (tagged JSON);
expected outputs are computed here, in the grader process, by trusted reference
implementations, and compared with a type-strict comparator.

See DECISIONS.md for the per-task decisions (valid inputs, comparison, limits).
"""

import ast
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

__all__ = ["verify"]

PASS = "PASS"
FAIL = "FAIL"

# --------------------------------------------------------------------------
# Subprocess harness (source text; run with `python -I -c <HARNESS> ...`)
# --------------------------------------------------------------------------

_HARNESS = r'''
import sys, os, json, pickle, copy, builtins

def _main():
    code_path, cases_path, out_path, fname, cpu_s, as_bytes = sys.argv[1:7]
    try:
        import resource
        for lim, val in ((resource.RLIMIT_AS, int(as_bytes)),
                         (resource.RLIMIT_CPU, int(cpu_s)),
                         (resource.RLIMIT_FSIZE, 64 << 20)):
            try:
                resource.setrlimit(lim, (val, val))
            except Exception:
                pass
    except Exception:
        pass
    try:
        sys.setrecursionlimit(8000)
    except Exception:
        pass
    try:
        sys.set_int_max_str_digits(0)
    except Exception:
        pass

    with open(cases_path, "rb") as f:
        cases = pickle.load(f)
    with open(code_path, "r", encoding="utf-8") as f:
        code = f.read()
    del sys.argv[1:]

    _json_dumps = json.dumps
    _deepcopy = copy.deepcopy

    def enc(x, depth=0):
        if depth > 60:
            raise ValueError("too deep")
        if x is None:
            return ["n"]
        np = sys.modules.get("numpy")
        if np is not None and isinstance(x, np.generic):
            x = x.item()
        if isinstance(x, bool):
            return ["b", bool(x)]
        if isinstance(x, int):
            return ["i", int.__repr__(x)]
        if isinstance(x, float):
            return ["f", float.__repr__(x)]
        if isinstance(x, str):
            return ["s", x]
        if isinstance(x, tuple):
            return ["t", [enc(v, depth + 1) for v in x]]
        if isinstance(x, list):
            return ["l", [enc(v, depth + 1) for v in x]]
        if isinstance(x, dict):
            return ["d", [[enc(k, depth + 1), enc(v, depth + 1)] for k, v in x.items()]]
        return ["o", type(x).__name__]

    def write(obj):
        data = _json_dumps(obj)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(data)

    ns = {"__name__": "solution", "__file__": "solution.py", "__builtins__": builtins}
    try:
        exec(compile(code, "solution.py", "exec"), ns)
        fn = ns.get(fname)
        if not callable(fn):
            raise NameError("function %s not defined" % fname)
    except BaseException as e:
        write({"fatal": type(e).__name__ + ": " + str(e)[:200]})
        return

    results = []
    for args in cases:
        try:
            a = _deepcopy(args)
            r = fn(*a)
            results.append({"ok": enc(r)})
        except BaseException as e:
            results.append({"err": type(e).__name__})
    write({"results": results})

try:
    _main()
except BaseException:
    pass
sys.stdout.flush()
os._exit(0)
'''


class _Other(object):
    """Placeholder for a returned value of an unsupported type (never equal)."""

    def __init__(self, name):
        self.name = name


def _dec(e):
    k = e[0]
    if k == "n":
        return None
    if k == "b":
        return bool(e[1])
    if k == "i":
        return int(e[1])
    if k == "f":
        return float(e[1])
    if k == "s":
        return e[1]
    if k == "t":
        return tuple(_dec(v) for v in e[1])
    if k == "l":
        return [_dec(v) for v in e[1]]
    if k == "d":
        out = {}
        for kk, vv in e[1]:
            out[_dec(kk)] = _dec(vv)
        return out
    return _Other(e[1])


# --------------------------------------------------------------------------
# Comparators
# --------------------------------------------------------------------------

def _same(e, a):
    """Type-strict structural equality (bool != int != float, list != tuple)."""
    if e is None:
        return a is None
    if isinstance(e, bool):
        return type(a) is bool and a == e
    if isinstance(e, int):
        return type(a) is int and a == e
    if isinstance(e, float):
        return type(a) is float and (a == e or (e != e and a != a))
    if isinstance(e, str):
        return type(a) is str and a == e
    if isinstance(e, tuple):
        return type(a) is tuple and len(a) == len(e) and all(_same(x, y) for x, y in zip(e, a))
    if isinstance(e, list):
        return type(a) is list and len(a) == len(e) and all(_same(x, y) for x, y in zip(e, a))
    if isinstance(e, dict):
        if type(a) is not dict or len(a) != len(e):
            return False
        for k, v in e.items():
            if k not in a or not _same(v, a[k]):
                return False
        return True
    return False


def _num_close(e, a):
    """Numeric equality: int or float accepted, bool rejected, tiny tolerance."""
    if type(a) not in (int, float):
        return False
    if a != a or a in (float("inf"), float("-inf")):
        return False
    return math.isclose(float(e), float(a), rel_tol=1e-9, abs_tol=1e-9)


# --------------------------------------------------------------------------
# Task P015 -- string_sequence
# --------------------------------------------------------------------------

def _ref_P015(n):
    return " ".join(str(i) for i in range(n + 1))


def _gen_P015(rng):
    ns = list(range(0, 41)) + [50, 63, 64, 99, 100, 101, 150, 199, 200]
    return [(n,) for n in ns]


# --------------------------------------------------------------------------
# Task P019 -- sort_numbers
# --------------------------------------------------------------------------

_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]


def _ref_P019(s):
    return " ".join(sorted(s.split(), key=_WORDS.index))


def _gen_P019(rng):
    cases = [("",), ("three one five",), ("three",), ("zero",), ("nine",),
             (" ".join(_WORDS),), (" ".join(reversed(_WORDS)),),
             ("five five five",), ("nine zero",), ("zero nine",), ("two one",),
             ("four three two one zero",), ("eight six seven five",)]
    for _ in range(120):
        k = rng.randint(1, 12)
        cases.append((" ".join(rng.choice(_WORDS) for _ in range(k)),))
    for _ in range(40):
        ws = rng.sample(_WORDS, rng.randint(2, 10))
        cases.append((" ".join(ws),))
    return cases


# --------------------------------------------------------------------------
# Task P028 -- concatenate
# --------------------------------------------------------------------------

def _ref_P028(strings):
    return "".join(strings)


def _gen_P028(rng):
    cases = [([],), ([""],), (["a"],), (["a", "b", "c"],), (["", ""],), (["", "x", ""],),
             (["hello", " ", "world"],), (["ab", "cd", "ef", "gh"],), (["Z", "a"],),
             (["1", "2", "3"],), (["x y", "z"],), ([" ", " "],)]
    alphabet = "abcXYZ019 _-.,!"
    for _ in range(80):
        k = rng.randint(0, 15)
        lst = []
        for _ in range(k):
            ln = rng.randint(0, 6)
            lst.append("".join(rng.choice(alphabet) for _ in range(ln)))
        cases.append((lst,))
    return cases


# --------------------------------------------------------------------------
# Task P035 -- max_element
# --------------------------------------------------------------------------

def _ref_P035(l):
    return max(l)


def _gen_P035(rng):
    cases = [([1, 2, 3],), ([5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],), ([7],), ([-7],), ([0],),
             ([-1, -2, -3],), ([-5, -5, -5],), ([3, 2, 1],), ([1, 2, 3, 3],), ([0, -1],),
             ([10 ** 12, 5, -10 ** 12],), ([-10 ** 9, -10 ** 10],), ([2, 2],),
             ([-1000, -999, -1001],), ([100, 99, 100, 98],)]
    for _ in range(80):
        k = rng.randint(1, 25)
        hi = rng.choice([5, 100, 10 ** 6])
        lo = -hi if rng.random() < 0.7 else 0
        cases.append(([rng.randint(lo, hi) for _ in range(k)],))
    for _ in range(25):  # all-negative lists (catches max initialised to 0)
        k = rng.randint(1, 15)
        cases.append(([-rng.randint(1, 1000) for _ in range(k)],))
    for _ in range(15):  # floats
        k = rng.randint(1, 12)
        cases.append(([round(rng.uniform(-100, 100), 3) for _ in range(k)],))
    cases.append(([-1.5, -2.5, -0.5],))
    cases.append(([0.5, 1.25, 0.75],))
    return cases


# --------------------------------------------------------------------------
# Task P043 -- pairs_sum_to_zero
# --------------------------------------------------------------------------

def _ref_P043(l):
    n = len(l)
    for i in range(n):
        for j in range(i + 1, n):
            if l[i] + l[j] == 0:
                return True
    return False


def _gen_P043(rng):
    cases = [([1, 3, 5, 0],), ([1, 3, -2, 1],), ([1, 2, 3, 7],), ([2, 4, -5, 3, 5, 7],), ([1],),
             ([],), ([0],), ([0, 0],), ([0, 0, 1],), ([5, -5],), ([-5, 5],), ([1, -1, 1],),
             ([3, 3, 3],), ([3, 3, -3],), ([-3, -3],), ([1, 2, 3, -3],), ([10, 20, -10, 7],),
             ([1, 2, 3, 4, 5, 6, 7, -8],), ([0, 1, 2, 3],), ([5, 5, 5, 5, 5],),
             ([-4, -3, -2, -1],), ([100, -100, 50],), ([10 ** 9, -10 ** 9],), ([10 ** 9, 10 ** 9 + 1],)]
    for _ in range(150):
        k = rng.randint(0, 9)
        r = rng.choice([3, 6, 10, 50])
        cases.append(([rng.randint(-r, r) for _ in range(k)],))
    for _ in range(40):
        k = rng.randint(2, 40)
        r = rng.choice([100, 1000, 10 ** 6])
        lst = [rng.randint(-r, r) for _ in range(k)]
        if rng.random() < 0.5:  # plant a pair
            i, j = rng.sample(range(k), 2)
            lst[j] = -lst[i]
        cases.append((lst,))
    for _ in range(30):  # all values one sign -> never True (unless 0,0)
        k = rng.randint(1, 20)
        cases.append(([rng.randint(1, 20) for _ in range(k)],))
    return cases


# --------------------------------------------------------------------------
# Task P047 -- median
# --------------------------------------------------------------------------

def _ref_P047(l):
    s = sorted(l)
    n = len(s)
    if n % 2 == 1:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2.0


def _gen_P047(rng):
    cases = [([3, 1, 2, 4, 5],), ([-10, 4, 6, 1000, 10, 20],), ([5],), ([1, 2],), ([2, 1],),
             ([1, 3],), ([1, 2, 3, 4],), ([4, 3, 2, 1],), ([7, 7, 7, 7],), ([-1, -2],),
             ([-5, -1, -3],), ([0, 0, 1],), ([1, 1, 2, 2],), ([10 ** 6, 1, 2],),
             ([1, 2, 4, 8, 16, 32],), ([9, 1, 5, 3, 7, 2],), ([0, 1],), ([-1, 0, 1, 2],),
             ([100, 200, 300, 400],), ([3, 5],), ([2, 2, 3, 3, 3],)]
    for _ in range(150):
        k = rng.randint(1, 30)
        r = rng.choice([5, 100, 10 ** 6])
        cases.append(([rng.randint(-r, r) for _ in range(k)],))
    for _ in range(15):  # floats
        k = rng.randint(1, 15)
        cases.append(([round(rng.uniform(-50, 50), 2) for _ in range(k)],))
    for _ in range(5):  # floats with exact halves
        k = rng.randint(1, 10)
        cases.append(([rng.randint(-20, 20) / 4.0 for _ in range(k)],))
    return cases


# --------------------------------------------------------------------------
# Task P053 -- add
# --------------------------------------------------------------------------

def _ref_P053(x, y):
    return x + y


def _gen_P053(rng):
    cases = [(2, 3), (5, 7), (0, 0), (-1, 1), (-5, -7), (10 ** 20, 1), (-10 ** 20, 10 ** 20),
             (123456789, 987654321), (0, 9), (9, 0), (-3, 0), (100, -250)]
    for _ in range(80):
        r = rng.choice([10, 1000, 10 ** 9, 10 ** 18])
        cases.append((rng.randint(-r, r), rng.randint(-r, r)))
    return cases


# --------------------------------------------------------------------------
# Task P055 -- fib
# --------------------------------------------------------------------------

def _ref_P055(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _gen_P055(rng):
    ns = list(range(1, 31))
    rng.shuffle(ns)
    return [(n,) for n in ns]


# --------------------------------------------------------------------------
# Task P064 -- vowels_count
# --------------------------------------------------------------------------

def _ref_P064(s):
    n = sum(1 for c in s if c in "aeiouAEIOU")
    if s and s[-1] in "yY":
        n += 1
    return n


def _gen_P064(rng):
    fixed = ["abcde", "ACEDY", "Alone", "key", "bye", "keY", "bYe", "y", "Y", "yy", "yY", "Yy",
             "sky", "SKY", "rhythm", "RHYTHM", "yellow", "Yellow", "YELLOW", "a", "A", "b", "e", "u",
             "aeiou", "AEIOU", "aeiouy", "AEIOUY", "bcdfg", "xyzzy", "play", "PLAY", "yay", "mystery",
             "Python", "queue", "syzygy", "hymn", "myth", "fly", "FLY", "Fly", "flY", "ayb", "abY",
             "strengths", "beautiful", "rhythmy", "yaeiouy", "zzzzy", "yzzzz"]
    cases = [(w,) for w in fixed]
    letters_v = "aeiouAEIOUyY"
    letters_c = "bcdfghjklmnpqrstvwxzBCDFGHJKLMNPQRSTVWXZ"
    for _ in range(150):
        k = rng.randint(1, 14)
        pv = rng.choice([0.2, 0.5, 0.8])
        w = "".join(rng.choice(letters_v) if rng.random() < pv else rng.choice(letters_c) for _ in range(k))
        cases.append((w,))
    return cases


# --------------------------------------------------------------------------
# Task P075 -- is_multiply_prime (a < 100)
# --------------------------------------------------------------------------

def _omega(a):
    cnt = 0
    p = 2
    while p * p <= a:
        while a % p == 0:
            a //= p
            cnt += 1
        p += 1
    if a > 1:
        cnt += 1
    return cnt


def _ref_P075(a):
    return _omega(a) == 3


def _gen_P075(rng):
    return [(a,) for a in range(1, 100)]


# --------------------------------------------------------------------------
# Task P077 -- iscube
# --------------------------------------------------------------------------

def _icbrt(n):
    lo, hi = 0, 1
    while hi ** 3 <= n:
        hi *= 2
    while lo < hi:
        mid = (lo + hi) // 2
        if mid ** 3 <= n:
            lo = mid + 1
        else:
            hi = mid
    return lo - 1


def _ref_P077(a):
    n = abs(a)
    r = _icbrt(n)
    return r ** 3 == n


def _gen_P077(rng):
    vals = set(range(-300, 301))
    for k in range(-80, 81):
        vals.update([k ** 3, k ** 3 + 1, k ** 3 - 1, 2 * k ** 3])
    for _ in range(60):  # cubes up to 1e12 (a linear search for the root stays cheap)
        k = rng.randint(-10 ** 4, 10 ** 4)
        vals.update([k ** 3, k ** 3 + 1, k ** 3 - 1])
    for _ in range(40):
        vals.add(rng.randint(-10 ** 9, 10 ** 9))
    vals.update([64, 125, 216, 343, 512, 729, 1000, -64, -125, -1000, 180, 1728, 4096, 1000000,
                 -1000000, 999999, 1000001, 10 ** 12, -10 ** 12, 10 ** 12 + 1, 10 ** 15, -10 ** 15,
                 10 ** 15 + 1, 10 ** 15 - 1, -10 ** 15 - 1])
    return [(v,) for v in sorted(vals)]


# --------------------------------------------------------------------------
# Task P095 -- check_dict_case
# --------------------------------------------------------------------------

def _ref_P095(d):
    if not d:
        return False
    if not all(isinstance(k, str) for k in d):
        return False
    return all(k.islower() for k in d) or all(k.isupper() for k in d)


def _gen_P095(rng):
    cases = [
        ({"a": "apple", "b": "banana"},),
        ({"a": "apple", "A": "banana", "B": "banana"},),
        ({"a": "apple", 8: "banana", "a": "apple"},),
        ({"Name": "John", "Age": "36", "City": "Houston"},),
        ({"STATE": "NC", "ZIP": "12345"},),
        ({},),
        ({"a": 1},), ({"A": 1},), ({"Ab": 1},), ({"aB": 1},), ({"abc": 1, "ABC": 2},),
        ({1: "a"},), ({1: "a", 2: "b"},), ({None: 1},), ({(1, 2): "x"},), ({1.5: "x"},),
        ({"a": 1, "b": 2, 3: 4},), ({"A": 1, "B": 2, 3: 4},), ({3: 4, "A": 1},), ({3: 4, "a": 1},),
        ({"apple": 1, "banana": 2, "cherry": 3, "Date": 4},),
        ({"APPLE": 1, "BANANA": 2, "CHERRY": 3, "dATE": 4},),
        ({"lower": 1, "UPPER": 2},), ({"UPPER": 1, "lower": 2},),
        ({"x": "X", "y": "Y", "z": "Z"},), ({"X": "x", "Y": "y", "Z": "z"},),
        ({"one": 1, "two": 2, "three": 3, "four": 4, "five": 5},),
        ({"ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4, "FIVE": 5},),
        ({"hello": 1, "World": 2, "foo": 3, "bar": 4},),
        ({"HELLO": 1, "wORLD": 2, "FOO": 3, "BAR": 4},),
        ({"a": 1, "b": 2, "c": 3, "D": 4},),
        ({"A": 1, "B": 2, "C": 3, "d": 4},),
        ({True: 1, "a": 2},), ({"a": None, "b": None},),
    ]
    low = "abcdefghijklmnopqrstuvwxyz"
    for _ in range(150):
        k = rng.randint(1, 6)
        style = rng.choice(["lower", "upper", "lower", "upper", "mixed", "title", "nonstr", "lowerplus", "upperplus"])
        keys = []
        for _ in range(k):
            w = "".join(rng.choice(low) for _ in range(rng.randint(1, 6)))
            keys.append(w)
        if style == "lower":
            ks = keys
        elif style == "upper":
            ks = [w.upper() for w in keys]
        elif style == "title":
            ks = [w.capitalize() for w in keys]
        elif style == "mixed":
            ks = [w.upper() if rng.random() < 0.5 else w for w in keys]
            if len(set(k.islower() for k in ks)) < 2 or k == 1:
                # force at least one genuinely mixed-case key
                ks[0] = keys[0][:1].upper() + keys[0][1:] if len(keys[0]) > 1 else keys[0] + keys[0].upper()
        elif style == "nonstr":
            ks = [rng.randint(0, 20) for _ in range(k)]
        elif style == "lowerplus":
            ks = list(keys) + [rng.choice([5, None, 2.5, (1,)])]
        else:
            ks = [w.upper() for w in keys] + [rng.choice([5, None, 2.5, (1,)])]
        rng.shuffle(ks)
        d = {}
        for kk in ks:
            d[kk] = rng.choice([1, "x", None, 3.5, "Val"])
        cases.append((d,))
    return cases


# --------------------------------------------------------------------------
# Task P107 -- even_odd_palindrome
# --------------------------------------------------------------------------

def _ref_P107(n):
    ev = od = 0
    for i in range(1, n + 1):
        s = str(i)
        if s == s[::-1]:
            if i % 2 == 0:
                ev += 1
            else:
                od += 1
    return (ev, od)


def _gen_P107(rng):
    ns = list(range(1, 1001))
    rng.shuffle(ns)
    return [(n,) for n in ns]


# --------------------------------------------------------------------------
# Task P111 -- histogram
# --------------------------------------------------------------------------

def _ref_P111(test):
    cnt = {}
    for c in test.split():
        cnt[c] = cnt.get(c, 0) + 1
    if not cnt:
        return {}
    m = max(cnt.values())
    return {k: v for k, v in cnt.items() if v == m}


def _gen_P111(rng):
    cases = [("a b c",), ("a b b a",), ("a b c a b",), ("b b b b a",), ("",), ("a",), ("z",),
             ("a a a",), ("a b",), ("b a",), ("c b a",), ("x y z x y z",), ("a b b c c c",),
             ("a a b b c",), ("q w e r t y",), ("m m m n n",), ("a b c d e f g h i j k l m n o p q r s t u v w x y z",),
             ("z z y y x x",), ("a a a b b b c",), ("t e s t",), ("h e l l o",), ("a b a b a b c",)]
    low = "abcdefghijklmnopqrstuvwxyz"
    for _ in range(150):
        alpha = rng.sample(low, rng.choice([1, 2, 3, 4, 6, 26]))
        k = rng.randint(0, 14)
        cases.append((" ".join(rng.choice(alpha) for _ in range(k)),))
    return cases


# --------------------------------------------------------------------------
# Task P116 -- sort_array (non-negative integers only)
# --------------------------------------------------------------------------

def _ref_P116(arr):
    return sorted(arr, key=lambda x: (bin(x).count("1"), x))


def _gen_P116(rng):
    cases = [([1, 5, 2, 3, 4],), ([1, 0, 2, 3, 4],), ([],), ([0],), ([7],), ([0, 0],), ([3, 3, 1],),
             ([8, 4, 2, 1],), ([1, 2, 4, 8, 16],), ([7, 6, 5, 3],), ([15, 14, 13, 12, 11, 10, 9, 8],),
             ([2, 3, 4, 5, 6, 7, 8],), ([3, 5, 6, 9, 10, 12],), ([1, 3, 7, 15, 31],), ([31, 15, 7, 3, 1, 0],),
             ([1024, 1023, 512, 511],), ([10, 2, 12, 3, 1],), ([5, 5, 3, 3, 1, 1],), ([0, 1, 0, 1],),
             ([4, 2, 1, 8, 16, 32, 64],), ([9, 7, 5],)]
    for _ in range(120):
        k = rng.randint(0, 25)
        hi = rng.choice([8, 64, 1000, 10 ** 6, 10 ** 9])
        cases.append(([rng.randint(0, hi) for _ in range(k)],))
    return cases


# --------------------------------------------------------------------------
# Task P121 -- solution
# --------------------------------------------------------------------------

def _ref_P121(lst):
    return sum(x for i, x in enumerate(lst) if i % 2 == 0 and x % 2 == 1)


def _gen_P121(rng):
    cases = [([5, 8, 7, 1],), ([3, 3, 3, 3, 3],), ([30, 13, 24, 321],), ([1],), ([2],), ([0],), ([-3],),
             ([1, 1],), ([2, 1],), ([1, 2, 3],), ([2, 2, 2, 2],), ([1, 3, 5, 7, 9],), ([-1, -2, -3, -4, -5],),
             ([-3, 4, -5, 6, 7],), ([0, 1, 0, 1, 0, 1],), ([9, 9, 9, 9, 9, 9, 9],), ([4, 7, 6, 5, 10, 3],),
             ([100, 1, 99, 2, 101],), ([1, 2, 4, 5, 7],), ([2, 3, 4, 5, 6, 7, 9],)]
    for _ in range(150):
        k = rng.randint(1, 30)
        r = rng.choice([5, 100, 10 ** 6])
        cases.append(([rng.randint(-r, r) for _ in range(k)],))
    return cases


# --------------------------------------------------------------------------
# Task P125 -- split_words
# --------------------------------------------------------------------------

def _ref_P125(txt):
    if " " in txt:
        return txt.split(" ")
    if "," in txt:
        return txt.split(",")
    return sum(1 for c in txt if "a" <= c <= "z" and (ord(c) - 97) % 2 == 1)


def _gen_P125(rng):
    cases = [("Hello world!",), ("Hello,world!",), ("abcdef",), ("",), ("a",), ("b",), ("z",),
             ("a b",), ("a,b",), ("a,b c",), ("a b,c",), ("one two three",), ("one,two,three",),
             ("ABC",), ("abcdefghijklmnopqrstuvwxyz",), ("ABCDEFG",), ("aaaa",), ("bbbb",), ("123",),
             ("Hello!",), ("Hello",), ("HELLO",), ("hello",), ("x1y2z3",), ("a-b-c",), ("hello;world",),
             ("Hello, world",), ("a,b,c d,e",), ("1,2,3",), ("1 2 3",), ("word",), ("??",), ("zyx",),
             ("The quick brown fox",), ("The,quick,brown,fox",), ("TheQuickBrownFox",),
             ("lower,UPPER",), ("lower UPPER",), ("a.b",), ("it's",), ("b-d-f",)]
    alnum = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!.?-_;:'"
    letters = "abcdefghijklmnopqrstuvwxyz"

    def word(pool=alnum, lo=1, hi=7):
        return "".join(rng.choice(pool) for _ in range(rng.randint(lo, hi)))

    for _ in range(50):  # whitespace-split (words may contain commas)
        k = rng.randint(2, 5)
        pool = alnum + ("," if rng.random() < 0.4 else "")
        cases.append((" ".join(word(pool) for _ in range(k)),))
    for _ in range(50):  # comma-split
        k = rng.randint(2, 5)
        cases.append((",".join(word() for _ in range(k)),))
    for _ in range(80):  # letter counting (no space, no comma)
        pool = rng.choice([letters, alnum, letters + letters.upper()])
        cases.append((word(pool, 1, 15),))
    return cases


# --------------------------------------------------------------------------
# Task P131 -- digits
# --------------------------------------------------------------------------

def _ref_P131(n):
    prod = 1
    found = False
    for ch in str(n):
        d = int(ch)
        if d % 2 == 1:
            prod *= d
            found = True
    return prod if found else 0


def _gen_P131(rng):
    ns = set(range(1, 400))
    ns.update([235, 2468, 13579, 1111111, 10, 101, 105, 1000, 2000, 20002, 30, 305, 9, 99, 999, 9999,
               99999999, 123456789, 1234567890, 24680, 246801, 7, 70, 700, 7000, 4444, 4441, 14, 41,
               999999999999999999, 222222222222222222, 10 ** 17, 10 ** 17 + 1])
    for _ in range(80):
        ln = rng.randint(1, 18)
        ns.add(rng.randint(10 ** (ln - 1), 10 ** ln - 1))
    for _ in range(40):  # all-even numbers (answer 0)
        ln = rng.randint(1, 12)
        digs = [rng.choice("2468")] + [rng.choice("02468") for _ in range(ln - 1)]
        ns.add(int("".join(digs)))
    for _ in range(40):  # odd digits with zeros mixed in
        ln = rng.randint(2, 12)
        digs = [rng.choice("13579")] + [rng.choice("0013579") for _ in range(ln - 1)]
        ns.add(int("".join(digs)))
    return [(n,) for n in sorted(ns)]


# --------------------------------------------------------------------------
# Task P132 -- is_nested
# --------------------------------------------------------------------------

def _ref_P132(s):
    pat = "[[]]"
    i = 0
    for c in s:
        if i < 4 and c == pat[i]:
            i += 1
    return i == 4


def _gen_P132(rng):
    cases = [("[[]]",), ("[]]]]]]][[[[[]",), ("[][]",), ("[]",), ("[[][]]",), ("[[]][[",), ("",),
             ("[",), ("]",), ("[[",), ("]]",), ("][",), ("[[[]]]",), ("[]]]]]]][[[[[]]",),
             ("[][][]",), ("[[]",), ("[]]",), ("][][",), ("]][[",), ("[[]]]]",), ("[[[[",), ("]]]]",),
             ("[[[[]]]]",), ("[][[]]",), ("[[]][]",), ("[]][[]",), ("][[]]",), ("[]][[]][",),
             ("[[][",), ("[]]][[[]]",), ("[[]][[]]",), ("[[]]][",), ("][[[]]]",)]
    for L in range(1, 11):
        for bits in range(1 << L):
            cases.append(("".join("[" if (bits >> i) & 1 else "]" for i in range(L)),))
    for _ in range(150):
        L = rng.randint(11, 50)
        p = rng.choice([0.3, 0.5, 0.7])
        cases.append(("".join("[" if rng.random() < p else "]" for _ in range(L)),))
    for _ in range(30):  # long balanced-ish / non-nested patterns
        k = rng.randint(1, 20)
        cases.append(("[]" * k,))
        cases.append(("]" * rng.randint(0, 10) + "[" * rng.randint(0, 10) + "[]" * rng.randint(0, 5),))
    return cases


# --------------------------------------------------------------------------
# Task P160 -- do_algebra
# --------------------------------------------------------------------------

_OPS = ["+", "-", "*", "//", "**"]


class _Invalid(Exception):
    pass


def _ref_P160(operator, operand):
    expr = str(operand[0])
    for op, v in zip(operator, operand[1:]):
        expr += " %s %s" % (op, v)
    tree = ast.parse(expr, mode="eval")

    def chk(v):
        if v.bit_length() > 200:
            raise _Invalid("too big")
        return v

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, ast.BinOp):
            l = ev(n.left)
            r = ev(n.right)
            if isinstance(n.op, ast.Add):
                return chk(l + r)
            if isinstance(n.op, ast.Sub):
                return chk(l - r)
            if isinstance(n.op, ast.Mult):
                return chk(l * r)
            if isinstance(n.op, ast.FloorDiv):
                if r == 0:
                    raise _Invalid("div by zero")
                return chk(l // r)
            if isinstance(n.op, ast.Pow):
                if l == 0 and r == 0:
                    raise _Invalid("0**0")
                if r < 0:
                    raise _Invalid("negative exponent")
                if abs(l) > 1 and r * max(1, abs(l).bit_length()) > 150:
                    raise _Invalid("too big")
                return chk(l ** r)
        raise _Invalid("unsupported")

    return ev(tree)


def _gen_P160(rng):
    raw = [(["+", "*", "-"], [2, 3, 4, 5]), (["**", "**"], [2, 3, 2]), (["+"], [1, 2]), (["-"], [5, 3]),
           (["*"], [4, 6]), (["//"], [7, 2]), (["**"], [2, 10]), (["-", "-"], [10, 3, 2]),
           (["//", "//"], [100, 5, 2]), (["//", "*"], [7, 2, 3]), (["*", "//"], [7, 2, 3]),
           (["+", "*"], [2, 3, 4]), (["*", "+"], [2, 3, 4]), (["-", "**"], [2, 3, 2]),
           (["**", "-"], [2, 3, 2]), (["*", "**"], [2, 3, 2]), (["**", "*"], [2, 3, 2]),
           (["-", "//"], [10, 7, 2]), (["//", "-"], [10, 7, 2]), (["**", "//"], [2, 5, 3]),
           (["//", "**"], [100, 2, 3]), (["+", "**", "+"], [1, 2, 3, 4]), (["**", "**", "**"], [2, 2, 2, 2]),
           (["-", "-", "-"], [20, 1, 2, 3]), (["//", "//", "//"], [1000, 3, 3, 3]),
           (["*", "-", "*"], [2, 3, 4, 5]), (["+", "//"], [1, 9, 2]), (["+"], [0, 0]), (["*"], [0, 5]),
           (["**"], [0, 3]), (["**"], [5, 0]), (["**"], [1, 100]), (["-"], [0, 4]), (["-", "+"], [1, 5, 1]),
           (["//"], [0, 5]), (["//"], [5, 7]), (["**", "+"], [3, 0, 4]), (["+", "-", "*", "//", "**"], [1, 2, 3, 4, 5, 2])]
    # systematic: all operator pairs on several operand triples
    triples = [(2, 3, 4), (5, 2, 3), (1, 2, 3), (7, 2, 5), (9, 3, 2), (4, 4, 2), (6, 1, 3), (3, 0, 2),
               (8, 3, 3), (2, 2, 2), (10, 2, 3), (0, 2, 3)]
    for o1 in _OPS:
        for o2 in _OPS:
            for t in triples:
                raw.append(([o1, o2], list(t)))
    for o in _OPS:
        for a, b in [(3, 4), (9, 2), (1, 1), (6, 3), (2, 8), (10, 10), (50, 7), (0, 3), (13, 5)]:
            raw.append(([o], [a, b]))
    # random longer expressions
    attempts = 0
    n_random = 0
    while n_random < 250 and attempts < 5000:
        attempts += 1
        k = rng.randint(2, 7)
        ops = [rng.choice(_OPS) for _ in range(k - 1)]
        r = rng.random()
        cap = 9 if r < 0.7 else (30 if r < 0.9 else 1000)
        vals = [rng.randint(0, cap) for _ in range(k)]
        raw.append((ops, vals))
        n_random += 1
    cases = []
    for ops, vals in raw:
        try:
            _ref_P160(ops, vals)
        except _Invalid:
            continue
        except Exception:
            continue
        cases.append((ops, vals))
    return cases


# --------------------------------------------------------------------------
# Registry
# --------------------------------------------------------------------------

_TASKS = {
    "P015": dict(fname="string_sequence", gen=_gen_P015, ref=_ref_P015, cmp=_same, seed=15),
    "P019": dict(fname="sort_numbers", gen=_gen_P019, ref=_ref_P019, cmp=_same, seed=19),
    "P028": dict(fname="concatenate", gen=_gen_P028, ref=_ref_P028, cmp=_same, seed=28),
    "P035": dict(fname="max_element", gen=_gen_P035, ref=_ref_P035, cmp=_same, seed=35),
    "P043": dict(fname="pairs_sum_to_zero", gen=_gen_P043, ref=_ref_P043, cmp=_same, seed=43),
    "P047": dict(fname="median", gen=_gen_P047, ref=_ref_P047, cmp=_num_close, seed=47),
    "P053": dict(fname="add", gen=_gen_P053, ref=_ref_P053, cmp=_same, seed=53),
    "P055": dict(fname="fib", gen=_gen_P055, ref=_ref_P055, cmp=_same, seed=55),
    "P064": dict(fname="vowels_count", gen=_gen_P064, ref=_ref_P064, cmp=_same, seed=64),
    "P075": dict(fname="is_multiply_prime", gen=_gen_P075, ref=_ref_P075, cmp=_same, seed=75),
    "P077": dict(fname="iscube", gen=_gen_P077, ref=_ref_P077, cmp=_same, seed=77),
    "P095": dict(fname="check_dict_case", gen=_gen_P095, ref=_ref_P095, cmp=_same, seed=95),
    "P107": dict(fname="even_odd_palindrome", gen=_gen_P107, ref=_ref_P107, cmp=_same, seed=107),
    "P111": dict(fname="histogram", gen=_gen_P111, ref=_ref_P111, cmp=_same, seed=111),
    "P116": dict(fname="sort_array", gen=_gen_P116, ref=_ref_P116, cmp=_same, seed=116),
    "P121": dict(fname="solution", gen=_gen_P121, ref=_ref_P121, cmp=_same, seed=121),
    "P125": dict(fname="split_words", gen=_gen_P125, ref=_ref_P125, cmp=_same, seed=125),
    "P131": dict(fname="digits", gen=_gen_P131, ref=_ref_P131, cmp=_same, seed=131),
    "P132": dict(fname="is_nested", gen=_gen_P132, ref=_ref_P132, cmp=_same, seed=132),
    "P160": dict(fname="do_algebra", gen=_gen_P160, ref=_ref_P160, cmp=_same, seed=160),
}

_TIMEOUT_S = 15.0        # wall-clock limit for one submission run (all test cases)
_MAX_CODE_BYTES = 1 << 20


def _build_cases(task_id):
    spec = _TASKS[task_id]
    rng = random.Random(spec["seed"] * 7919 + 12345)
    cases = spec["gen"](rng)
    expected = [spec["ref"](*c) for c in cases]
    return cases, expected


_CACHE = {}


def _get_cases(task_id):
    if task_id not in _CACHE:
        _CACHE[task_id] = _build_cases(task_id)
    return _CACHE[task_id]


def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _run_submission(code, fname, cases):
    """Run the submission in a subprocess. Returns the parsed JSON dict or None."""
    try:
        tmp = tempfile.mkdtemp(prefix="fn_grader_")
    except Exception:
        tmp = tempfile.mkdtemp(prefix="fn_grader_", dir=os.path.dirname(os.path.abspath(__file__)))
    try:
        work = os.path.join(tmp, "work")
        os.mkdir(work)
        code_path = os.path.join(tmp, "solution.py")
        cases_path = os.path.join(tmp, "cases.pkl")
        out_path = os.path.join(tmp, "out.json")
        with open(code_path, "wb") as f:
            f.write(code.encode("utf-8"))
        with open(cases_path, "wb") as f:
            pickle.dump(cases, f, protocol=4)
        as_bytes = (16 if "numpy" in code else 4) << 30
        env = dict(os.environ)
        for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            env[k] = "1"
        argv = [sys.executable or "python3", "-I", "-c", _HARNESS,
                code_path, cases_path, out_path, fname, str(int(_TIMEOUT_S) + 5), str(as_bytes)]
        proc = subprocess.Popen(
            argv, cwd=work, env=env,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            proc.wait(timeout=_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            _kill_group(proc)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
            return None
        finally:
            # kill stragglers (children spawned by the submission)
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
        if not os.path.exists(out_path):
            return None
        if os.path.getsize(out_path) > (200 << 20):
            return None
        with open(out_path, "r", encoding="utf-8") as f:
            return json.load(f)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _verify(task_id, code):
    if not isinstance(task_id, str) or not isinstance(code, str):
        return FAIL
    tid = task_id.strip().upper()
    if tid not in _TASKS:
        return FAIL
    if len(code.encode("utf-8", "replace")) > _MAX_CODE_BYTES:
        return FAIL
    try:
        code.encode("utf-8")
    except Exception:
        return FAIL
    spec = _TASKS[tid]
    cases, expected = _get_cases(tid)
    out = _run_submission(code, spec["fname"], cases)
    if not isinstance(out, dict) or "results" not in out:
        return FAIL
    results = out["results"]
    if not isinstance(results, list) or len(results) != len(cases):
        return FAIL
    cmp = spec["cmp"]
    for res, exp in zip(results, expected):
        if not isinstance(res, dict) or "ok" not in res:
            return FAIL
        try:
            act = _dec(res["ok"])
            if not cmp(exp, act):
                return FAIL
        except Exception:
            return FAIL
    return PASS


def verify(task_id, code):
    """Return "PASS" iff `code` defines a correct implementation for `task_id`."""
    try:
        return _verify(task_id, code)
    except BaseException:
        return FAIL
