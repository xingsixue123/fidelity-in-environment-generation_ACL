"""Hidden grader for the 20 function-level tasks (see DECISIONS.md).

    verify(task_id, code) -> "PASS" | "FAIL"

Every submission runs in its own subprocess (sys.executable) with a wall-clock
timeout and resource limits.  The subprocess only ever sees the *inputs*; the
expected outputs are computed here, in the grader process, by independent
reference implementations, so a submission cannot see or forge them.  Results
travel back as tagged JSON (never pickle) and are compared here.
"""
import itertools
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

# --------------------------------------------------------------------------
# Child-side harness (written to a temp dir and run with sys.executable)
# --------------------------------------------------------------------------
_HARNESS = r'''
import sys, os, json, pickle, copy

def _enc(v):
    # numpy scalars / arrays -> plain python
    mod = type(v).__module__
    if mod == "numpy":
        try:
            if hasattr(v, "tolist"):
                v = v.tolist()
        except Exception:
            pass
    if v is None:
        return ["n"]
    if isinstance(v, bool):
        return ["b", bool(v)]
    if isinstance(v, int):
        return ["i", str(int(v))]
    if isinstance(v, float):
        return ["f", repr(float(v))]
    if isinstance(v, str):
        return ["s", str(v)]
    if isinstance(v, list):
        return ["l", [_enc(x) for x in v]]
    if isinstance(v, tuple):
        return ["t", [_enc(x) for x in v]]
    if isinstance(v, dict):
        return ["d", [[_enc(k), _enc(x)] for k, x in v.items()]]
    return ["o", type(v).__name__]

def main():
    cases_path, code_path, out_path, fname = sys.argv[1:5]
    _open, _dump, _exit = open, json.dump, os._exit
    try:
        if hasattr(sys, "set_int_max_str_digits"):
            sys.set_int_max_str_digits(0)
    except Exception:
        pass
    try:
        import resource
        lim = 3 * 1024 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (lim, lim))
        resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 * 1024, 16 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except Exception:
        pass
    with _open(cases_path, "rb") as f:
        cases = pickle.load(f)
    with _open(code_path, "r", encoding="utf-8") as f:
        src = f.read()
    devnull = _open(os.devnull, "w")
    sys.stdout = devnull
    sys.stderr = devnull
    results = []
    status = "ok"
    try:
        ns = {"__name__": "submission", "__file__": "<submission>"}
        exec(compile(src, "<submission>", "exec"), ns)
        fn = ns.get(fname)
        if not callable(fn):
            status = "missing"
        else:
            for args in cases:
                try:
                    r = fn(*copy.deepcopy(args))
                    results.append(["ok", _enc(r)])
                except BaseException as e:
                    results.append(["err", type(e).__name__])
                    break
    except BaseException as e:
        status = "load_error"
    try:
        with _open(out_path, "w") as f:
            _dump({"status": status, "results": results}, f)
    finally:
        _exit(0)

main()
'''


# --------------------------------------------------------------------------
# Result decoding / comparison (parent side)
# --------------------------------------------------------------------------
class _Other:
    def __init__(self, name):
        self.name = name

    def __eq__(self, other):
        return False

    __hash__ = None


def _dec(t):
    k = t[0]
    if k == "n":
        return None
    if k == "b":
        return bool(t[1])
    if k == "i":
        return int(t[1])
    if k == "f":
        return float(t[1])
    if k == "s":
        return t[1]
    if k == "l":
        return [_dec(x) for x in t[1]]
    if k == "t":
        return tuple(_dec(x) for x in t[1])
    if k == "d":
        out = {}
        for a, b in t[1]:
            key = _dec(a)
            out[key] = _dec(b)
        return out
    return _Other(t[1] if len(t) > 1 else "?")


def _same(a, b):
    """Strict structural equality: bool != int != float, list != tuple."""
    if isinstance(a, _Other) or isinstance(b, _Other):
        return False
    if type(a) is not type(b):
        return False
    if isinstance(a, float):
        if math.isnan(a) and math.isnan(b):
            return True
        return a == b
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        if len(a) != len(b):
            return False
        for k, v in a.items():
            if k not in b or not _same(v, b[k]):
                return False
        return True
    return a == b


def _close(a, b):
    """Numeric comparison (int/float interchangeable, bool rejected)."""
    if isinstance(a, bool) or not isinstance(a, (int, float)):
        return False
    try:
        if isinstance(a, float) and (math.isnan(a) or math.isinf(a)):
            return False
        return abs(a - b) <= 1e-9 * max(1.0, abs(b))
    except Exception:
        return False


# --------------------------------------------------------------------------
# Reference implementations (independent re-implementations of the spec)
# --------------------------------------------------------------------------
_NUMS = "zero one two three four five six seven eight nine".split()


def r_string_sequence(n):
    return " ".join(str(i) for i in range(n + 1))


def r_sort_numbers(s):
    ws = s.split(" ") if s else []
    return " ".join(sorted(ws, key=_NUMS.index))


def r_concatenate(strings):
    out = ""
    for s in strings:
        out += s
    return out


def r_max_element(l):
    m = l[0]
    for x in l:
        if x > m:
            m = x
    return m


def r_pairs_sum_to_zero(l):
    n = len(l)
    for i in range(n):
        for j in range(i + 1, n):
            if l[i] + l[j] == 0:
                return True
    return False


def r_median(l):
    s = sorted(l)
    n = len(s)
    if n % 2 == 1:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2


def r_add(x, y):
    return x + y


def r_fib(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def r_vowels_count(s):
    c = sum(1 for ch in s if ch in "aeiouAEIOU")
    if s and s[-1] in "yY":
        c += 1
    return c


def r_is_multiply_prime(a):
    n = a
    cnt = 0
    d = 2
    while d * d <= n:
        while n % d == 0:
            n //= d
            cnt += 1
        d += 1
    if n > 1:
        cnt += 1
    return cnt == 3


def r_iscube(a):
    a = abs(a)
    k = int(round(a ** (1.0 / 3)))
    return any((k + d) ** 3 == a for d in (-1, 0, 1) if k + d >= 0)


def r_check_dict_case(d):
    if len(d) == 0:
        return False
    if not all(isinstance(k, str) for k in d):
        return False
    return all(k.islower() for k in d) or all(k.isupper() for k in d)


def r_even_odd_palindrome(n):
    ev = od = 0
    for x in range(1, n + 1):
        s = str(x)
        if s == s[::-1]:
            if x % 2 == 0:
                ev += 1
            else:
                od += 1
    return (ev, od)


def r_histogram(test):
    counts = {}
    for ch in test.split(" "):
        if ch == "":
            continue
        counts[ch] = counts.get(ch, 0) + 1
    if not counts:
        return {}
    m = max(counts.values())
    return {k: v for k, v in counts.items() if v == m}


def r_sort_array(arr):
    return sorted(arr, key=lambda x: (bin(x).count("1"), x))


def r_solution(lst):
    return sum(x for i, x in enumerate(lst) if i % 2 == 0 and x % 2 == 1)


def r_split_words(txt):
    if " " in txt:
        return txt.split(" ")
    if "," in txt:
        return txt.split(",")
    return sum(1 for c in txt if "a" <= c <= "z" and (ord(c) - 97) % 2 == 1)


def r_digits(n):
    prod = 1
    found = False
    for ch in str(n):
        d = int(ch)
        if d % 2 == 1:
            prod *= d
            found = True
    return prod if found else 0


def r_is_nested(s):
    # a valid bracket subsequence containing a nested bracket exists
    # iff "[[]]" is a subsequence of s
    pat = "[[]]"
    i = 0
    for c in s:
        if i < 4 and c == pat[i]:
            i += 1
    return i == 4


def r_do_algebra(operator, operand):
    expr = str(operand[0])
    for op, v in zip(operator, operand[1:]):
        expr += " " + op + " " + str(v)
    return eval(expr, {"__builtins__": {}}, {})


# --------------------------------------------------------------------------
# Test-case generators.  Each returns a list of argument lists.
# --------------------------------------------------------------------------
def g_string_sequence():
    ns = list(range(0, 31)) + [50, 99, 100, 101, 200, 257, 300]
    return [[n] for n in ns]


def g_sort_numbers():
    rnd = random.Random(19)
    cases = [""]
    cases += list(_NUMS)
    cases += [
        "three one five",
        "three five nine",
        "five zero four seven nine eight",
        "six five four three two one zero",
        "zero one two three four five six seven eight nine",
        "nine eight seven six five four three two one zero",
        "one one one",
        "nine zero nine zero",
        "two two one one",
        "four three",
    ]
    for _ in range(80):
        k = rnd.randint(1, 20)
        cases.append(" ".join(rnd.choice(_NUMS) for _ in range(k)))
    for _ in range(10):
        cases.append(" ".join(rnd.sample(_NUMS, rnd.randint(2, 10))))
    return [[c] for c in cases]


def g_concatenate():
    rnd = random.Random(28)
    cases = [
        [],
        [""],
        ["a"],
        ["a", "b", "c"],
        ["hello", " ", "world"],
        ["", "", ""],
        ["ab", "", "cd"],
        ["x\n", "\ty", "z"],
        ["café", "ü", "1 2 3"],
        ["abc"] * 50,
    ]
    alphabet = "abcdefghijklmnopqrstuvwxyzABCXYZ0123456789 _-,.!\né"
    for _ in range(60):
        k = rnd.randint(0, 120)
        lst = []
        for _ in range(k):
            ln = rnd.choice([0, 0, 1, 1, 2, 3, 5, 8, 20])
            lst.append("".join(rnd.choice(alphabet) for _ in range(ln)))
        cases.append(lst)
    return [[c] for c in cases]


def g_max_element():
    rnd = random.Random(35)
    cases = [
        [1, 2, 3],
        [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
        [7],
        [-7],
        [0],
        [-5, -3, -9],
        [-1, -1, -1],
        [3, 3, 3],
        [10 ** 18, 10 ** 18 - 1, -10 ** 18],
        [-10 ** 12 - 5, -10 ** 12 - 7],
        [1.5, 2.5, -3.0],
        [-2.5, -1.5, -7.25],
        [0, -1, -2],
        [1, 2, 3, 4, 5, 4, 3, 2, 1],
        [9, 8, 7, 6, 5],
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
    ]
    for _ in range(60):
        k = rnd.randint(1, 40)
        lo, hi = rnd.choice([(-10, 10), (-1000, 1000), (-10 ** 6, -1), (1, 10 ** 6), (-10 ** 9, 10 ** 9)])
        cases.append([rnd.randint(lo, hi) for _ in range(k)])
    for _ in range(5):
        cases.append([rnd.randint(-10 ** 4, 10 ** 4) for _ in range(1000)])
    for _ in range(10):
        cases.append([round(rnd.uniform(-100, 100), 3) for _ in range(rnd.randint(1, 20))])
    return [[c] for c in cases]


def g_pairs_sum_to_zero():
    rnd = random.Random(43)
    cases = [
        [1, 3, 5, 0],
        [1, 3, -2, 1],
        [1, 2, 3, 7],
        [2, 4, -5, 3, 5, 7],
        [1],
        [],
        [0],
        [0, 0],
        [0, 5, 0],
        [0, 1, 2, 3],
        [-3, 9, -1, 3, 2, 30],
        [-3, 9, -1, 3, 2, 31],
        [-3, 9, -1, 4, 2, 30],
        [-3, 9, -1, 4, 2, 31],
        [5, -5],
        [-5, 5],
        [5, 5],
        [5, 5, 10],
        [3, 3, -3],
        [7, 1, 2, 3, -7],
        [-1, -2, -3],
        [1, 2, 3, 4, 5, 6],
        [10 ** 12, -10 ** 12],
        [10 ** 12, -10 ** 12 + 1],
    ]
    for _ in range(150):
        k = rnd.randint(0, 12)
        r = rnd.choice([3, 6, 20, 100])
        cases.append([rnd.randint(-r, r) for _ in range(k)])
    # larger lists: no zero-sum pair (all distinct positives plus one negative)
    for _ in range(3):
        vals = rnd.sample(range(1, 10 ** 6), 800)
        cases.append(vals + [-(10 ** 6) - 7])
    # larger list with a single cancelling pair at the far end
    vals = rnd.sample(range(1, 10 ** 6), 600)
    cases.append(vals + [-vals[3]])
    vals = rnd.sample(range(1, 10 ** 6), 600)
    cases.append([-vals[-1]] + vals)
    return [[c] for c in cases]


def g_median():
    rnd = random.Random(47)
    cases = [
        [3, 1, 2, 4, 5],
        [-10, 4, 6, 1000, 10, 20],
        [5],
        [6, 5],
        [8, 1, 3, 9, 9, 2, 7],
        [2, 2],
        [1, 2],
        [1, 2, 3, 4],
        [4, 3, 2, 1],
        [-5],
        [0, 0, 0],
        [1, 1, 2, 2],
        [10 ** 9, -10 ** 9],
        [1.5, 2.5],
        [3.0, 1.0, 2.0],
        [7, 7, 7, 7, 7],
        [1, 100, 3, 50],
    ]
    for _ in range(80):
        k = rnd.randint(1, 31)
        lo, hi = rnd.choice([(-5, 5), (-100, 100), (-10 ** 9, 10 ** 9), (0, 1000)])
        cases.append([rnd.randint(lo, hi) for _ in range(k)])
    for _ in range(15):
        k = rnd.randint(1, 20)
        cases.append([round(rnd.uniform(-50, 50), 2) for _ in range(k)])
    for k in (100, 101, 999, 1000):
        cases.append([rnd.randint(-10 ** 6, 10 ** 6) for _ in range(k)])
    return [[c] for c in cases]


def g_add():
    rnd = random.Random(53)
    cases = [
        (2, 3), (5, 7), (0, 0), (-1, 1), (-5, -7), (1, -1), (0, 9), (9, 0),
        (10 ** 18, 10 ** 18), (-10 ** 18, 5), (123456789, 987654321),
        (2 ** 62, 2 ** 62), (-2 ** 63, -2 ** 63),
    ]
    cases = [list(c) for c in cases]
    for _ in range(60):
        r = rnd.choice([10, 1000, 10 ** 9])
        cases.append([rnd.randint(-r, r), rnd.randint(-r, r)])
    return cases


def g_fib():
    return [[n] for n in range(0, 31)]


def g_vowels_count():
    rnd = random.Random(64)
    fixed = [
        "abcde", "ACEDY", "key", "bye", "keY", "bYe", "a", "e", "i", "o", "u", "y", "Y",
        "A", "E", "I", "O", "U", "b", "yy", "yay", "sky", "rhythm", "RHYTHM", "Yes", "yellow",
        "hello", "world", "amazing", "YET", "system", "analysis", "fly", "FLY", "happy", "HAPPY",
        "aeiouy", "AEIOUY", "yaeiou", "bcdfg", "xyz", "xyzY", "day", "DAY", "enjoy", "quickly",
        "sequoia", "Ypsilon", "mystery", "oYo", "yyyy", "ayy", "ayY",
    ]
    cases = list(fixed)
    letters = "abcdefghijklmnopqrstuvwxyz"
    for _ in range(300):
        ln = rnd.randint(1, 12)
        w = "".join(rnd.choice(letters + "aeiouy" * 2) for _ in range(ln))
        mode = rnd.randint(0, 3)
        if mode == 1:
            w = w.upper()
        elif mode == 2:
            w = "".join(c.upper() if rnd.random() < 0.5 else c for c in w)
        elif mode == 3:
            w = w[:-1] + rnd.choice("yY")
        cases.append(w)
    return [[c] for c in cases]


def g_is_multiply_prime():
    return [[a] for a in range(1, 100)]


def g_iscube():
    cases = list(range(-300, 301))
    for k in range(-30, 31):
        cases.append(k ** 3)
        cases.append(k ** 3 + 1)
        cases.append(k ** 3 - 1)
    # a few larger cubes / near-cubes (kept <= 10**6 so that O(|a|) loops still finish)
    for k in (40, 50, 64, 100):
        for sgn in (1, -1):
            cases.append(sgn * k ** 3)
    for a in (64001, -64001, 124999, 1000001, -999999, 123456, 500000):
        cases.append(a)
    rnd = random.Random(77)
    for _ in range(40):
        cases.append(rnd.randint(-10 ** 4, 10 ** 4))
    seen = set()
    out = []
    for c in cases:
        if c not in seen:
            seen.add(c)
            out.append([c])
    return out


def g_check_dict_case():
    rnd = random.Random(95)
    cases = [
        {"a": "apple", "b": "banana"},
        {"a": "apple", "A": "banana", "B": "banana"},
        {"a": "apple", 8: "banana", "a": "apple"},
        {"Name": "John", "Age": "36", "City": "Houston"},
        {"STATE": "NC", "ZIP": "12345"},
        {"p": "pineapple", "b": "banana"},
        {"p": "pineapple", 5: "banana", "a": "apple"},
        {"fruit": "Orange", "taste": "Sweet"},
        {},
        {"a": 1},
        {"A": 1},
        {"a": 1, "B": 2},
        {"A": 1, "b": 2},
        {"a": 1, "b": 2, "C": 3},
        {"a": 1, "b": 2, "c": 3, "D": 4},
        {"A": 1, "B": 2, "c": 3},
        {"A": 1, "B": 2, "C": 3, "d": 4, "E": 5},
        {"a": 1, "b": 2, "c": 3, "d": 4, "e": 5},
        {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5},
        {"aB": 1},
        {"Ab": 1},
        {"abc": 1, "Abc": 2},
        {"abc": 1, "def": 2, "gHi": 3},
        {1: "a"},
        {1: "a", 2: "b"},
        {"a": 1, 1: 2},
        {1: 2, "a": 1},
        {"a": 1, "b": 2, 3: 4},
        {None: 1},
        {3.5: 1},
        {(1, 2): 1},
        {True: 1},
        {"a": "A", "b": "B"},
        {"A": "a", "B": "b"},
        {"key": None},
        {"KEY": None, "OTHER": [1, 2]},
        {"a": 1, "B": 2, "c": 3},
        {"a": 1, ("b",): 2},
        {"A": 1, ("B",): 2},
        {("x",): 1},
        {("X",): 1, "Y": 2},
    ]
    for _ in range(150):
        k = rnd.randint(1, 8)
        mode = rnd.choice(["lower", "upper", "mixed", "nonstr", "wordmix"])

        def word():
            return "".join(rnd.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(rnd.randint(1, 6)))

        keys = []
        while len(keys) < k:
            w_ = word()
            if w_ not in keys:
                keys.append(w_)
        if mode == "upper":
            keys = [x.upper() for x in keys]
        elif mode == "mixed":
            keys = [x.upper() if rnd.random() < 0.3 else x for x in keys]
            if rnd.random() < 0.5:
                keys = [x.upper() for x in keys]
        elif mode == "nonstr":
            j = rnd.randrange(len(keys))
            keys[j] = rnd.choice([1, 2, 3, 42, 3.5, None, (1,), 0])
            if rnd.random() < 0.5:
                keys = [x.upper() if isinstance(x, str) else x for x in keys]
        elif mode == "wordmix":
            j = rnd.randrange(len(keys))
            w = keys[j]
            keys[j] = w[0].upper() + w[1:] if len(w) > 1 else w
            if rnd.random() < 0.5:
                keys = [x.upper() if i != j else x for i, x in enumerate(keys)]
        d = {}
        for key in keys:
            d[key] = rnd.choice(["x", 1, None, "Y"])
        cases.append(d)
    return [[c] for c in cases]


def g_even_odd_palindrome():
    return [[n] for n in range(1, 1001)]


def g_histogram():
    rnd = random.Random(111)
    cases = [
        "a b c", "a b b a", "a b c a b", "b b b b a", "", "a", "a a a", "a b c d g", "r t g",
        "a b", "b a", "z z y y x", "a a b", "b a a", "c c c a a b", "q",
        "a b c d e f g h i j k l m n o p q r s t u v w x y z",
        "m m m m m m a b c",
    ]
    for _ in range(150):
        alpha = rnd.choice(["ab", "abc", "abcde", "abcdefghijklmnopqrstuvwxyz"])
        k = rnd.randint(1, 20)
        cases.append(" ".join(rnd.choice(alpha) for _ in range(k)))
    return [[c] for c in cases]


def g_sort_array():
    rnd = random.Random(116)
    cases = [
        [1, 5, 2, 3, 4],
        [1, 0, 2, 3, 4],
        [],
        [0],
        [1],
        [0, 0, 0],
        [2, 4, 8, 16, 32],
        [3, 5, 6, 9, 10, 12],
        [12, 10, 9, 6, 5, 3],
        [3, 3, 1, 1, 2, 2],
        [7, 6, 5, 4, 3, 2, 1, 0],
        [15, 8, 7, 1023, 1024, 511],
        [10 ** 6, 2 ** 19, 2 ** 20 - 1, 1],
        [2, 2, 2, 2],
        [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
        [9, 8, 7, 6, 5, 4, 3, 2, 1],
        [32, 3, 5, 6],
    ]
    for _ in range(120):
        k = rnd.randint(0, 25)
        hi = rnd.choice([3, 15, 100, 1000, 2 ** 20])
        cases.append([rnd.randint(0, hi) for _ in range(k)])
    cases.append([rnd.randint(0, 5000) for _ in range(300)])
    cases.append(list(range(300, 0, -1)))
    return [[c] for c in cases]


def g_solution():
    rnd = random.Random(121)
    cases = [
        [5, 8, 7, 1],
        [3, 3, 3, 3, 3],
        [30, 13, 24, 321],
        [1],
        [2],
        [0],
        [-3],
        [-4],
        [2, 3],
        [3, 2],
        [3, 2, 5],
        [2, 3, 4, 5, 6, 7],
        [1, 2, 3, 4, 5, 6, 7],
        [-3, 5, -7, 2, 9],
        [0, 1, 0, 1, 0],
        [7, 7],
        [1, 1, 1, 1, 1, 1, 1, 1, 1],
        [4, 3, 6, 5, 8, 7],
        [10 ** 9 + 1, 10 ** 9, 10 ** 9 + 3],
    ]
    for _ in range(150):
        k = rnd.randint(1, 20)
        r = rnd.choice([5, 50, 10 ** 6])
        cases.append([rnd.randint(-r, r) for _ in range(k)])
    for _ in range(5):
        cases.append([rnd.randint(-1000, 1000) for _ in range(500)])
    return [[c] for c in cases]


def g_split_words():
    rnd = random.Random(125)
    cases = [
        "Hello world!", "Hello,world!", "abcdef", "Hello world,!", "Hello,Hello,world !",
        "aaabb", "aaaBb", "", "a", "b", "z", "y", "x", "xyz", "ABC", "ABCDEF", "a1b2!",
        "abc,def", "a,b,c", "hello,world foo", "a b", "a b c d", "one two three",
        "Hello, world", "hello,world,again,and,again", "abcdefghijklmnopqrstuvwxyz",
        "ZYXWVUTSRQPONMLKJIHGFEDCBA", "zzzz", "aaaa", "bbbb", "12345", "!!!", "aB", "Ab",
        "x,y", "ab,cd", "A,B", "1,2,3", "foo bar,baz", "what?!", "q.w.e.r.t.y",
        "The quick brown fox", "lowercase UPPERCASE", "a,b c", "a b,c",
    ]

    def piece(alphabet, lo=1, hi=6):
        return "".join(rnd.choice(alphabet) for _ in range(rnd.randint(lo, hi)))

    base = "abcdefghijklmnopqrstuvwxyzABCXYZ0123456789!?.;:-_"
    with_comma = base + ","
    for _ in range(60):
        cases.append(" ".join(piece(with_comma) for _ in range(rnd.randint(2, 5))))
    for _ in range(60):
        cases.append(",".join(piece(base) for _ in range(rnd.randint(2, 5))))
    for _ in range(80):
        cases.append(piece(base, 0, 15))
    return [[c] for c in cases]


def g_digits():
    rnd = random.Random(131)
    ns = list(range(1, 2001))
    ns += [2468, 13579, 111111, 99, 999, 20, 100, 10, 1000000, 2000001, 24680, 9, 2 ** 40, 10 ** 18, 10 ** 18 + 1,
           123456789, 987654321, 22222222, 33333333, 357, 753, 9753186420]
    for _ in range(80):
        ns.append(rnd.randint(1, 10 ** rnd.randint(2, 18)))
    for _ in range(20):
        # numbers made only of even digits
        ln = rnd.randint(1, 15)
        s = str(rnd.choice("2468")) + "".join(rnd.choice("02468") for _ in range(ln - 1))
        ns.append(int(s))
    seen = set()
    out = []
    for n in ns:
        if n not in seen:
            seen.add(n)
            out.append([n])
    return out


def g_is_nested():
    rnd = random.Random(132)
    cases = [
        "[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[", "", "[", "]", "[[", "]]", "][", "[[[[", "]]]]",
        "[[][]", "[][]]", "[[]", "[]]", "[][[]]", "[[]][]", "[[[]]]", "[]][[]", "[]][[]]", "[[[]", "[[]]]]",
        "[[[]][[]]]", "[[][][]]", "[][][][]", "][[]][", "[[]]][[", "]]][[[", "[[][[]", "[[]]][[]]",
    ]
    for ln in range(1, 12):
        for t in itertools.product("[]", repeat=ln):
            cases.append("".join(t))
    for _ in range(300):
        ln = rnd.randint(12, 60)
        p = rnd.choice([0.3, 0.5, 0.5, 0.7])
        cases.append("".join("[" if rnd.random() < p else "]" for _ in range(ln)))
    for ln in (100, 200):
        for p in (0.3, 0.5, 0.7):
            cases.append("".join("[" if rnd.random() < p else "]" for _ in range(ln)))
    # long strings that are not nested / nested only at the very end
    cases.append("[]" * 100)
    cases.append("]" * 100 + "[" * 100)
    cases.append("[]" * 100 + "[[]]")
    cases.append("]" * 100 + "[[]]" + "]" * 5)
    cases.append("[" * 150 + "]" * 150)
    seen = set()
    out = []
    for c in cases:
        if c not in seen:
            seen.add(c)
            out.append([c])
    return out


def g_do_algebra():
    rnd = random.Random(160)
    ops = ["+", "-", "*", "//", "**"]
    fixed = [
        (["+", "*", "-"], [2, 3, 4, 5]),
        (["**", "**"], [2, 3, 2]),
        (["*", "+"], [2, 3, 4]),
        (["+", "*"], [2, 3, 4]),
        (["-", "-"], [10, 3, 2]),
        (["//", "//"], [100, 5, 2]),
        (["-", "//"], [10, 7, 2]),
        (["//", "*"], [7, 2, 3]),
        (["*", "//"], [7, 2, 3]),
        (["**", "*"], [2, 3, 2]),
        (["*", "**"], [2, 3, 2]),
        (["-", "**"], [10, 2, 3]),
        (["**", "-"], [2, 3, 1]),
        (["+", "**", "*"], [1, 2, 3, 4]),
        (["*", "-", "//", "+"], [3, 20, 4, 3, 1]),
        (["*"], [0, 5]),
        (["**"], [0, 0]),
        (["**"], [5, 0]),
        (["**"], [0, 3]),
        (["+"], [0, 0]),
        (["+"], [2, 3]),
        (["-"], [2, 3]),
        (["*"], [2, 3]),
        (["//"], [7, 2]),
        (["//"], [2, 7]),
        (["**"], [2, 10]),
        (["-", "-", "-"], [1, 2, 3, 4]),
        (["+", "-", "+", "-"], [100, 1, 2, 3, 4]),
        (["//", "**"], [100, 3, 2]),
        (["**", "//"], [3, 3, 2]),
        (["**", "**", "+"], [2, 2, 3, 1]),
        (["+", "**", "**"], [1, 2, 3, 2]),
        (["-", "*", "-"], [1, 2, 3, 4]),
        (["*", "*", "*", "*"], [2, 3, 4, 5, 6]),
        (["-", "//", "-"], [50, 9, 2, 3]),
        (["+", "//"], [1, 1, 1]),
        (["*", "-"], [1000000, 1000000, 1]),
    ]
    cases = [[list(o), list(v)] for o, v in fixed]
    attempts = 0
    while len(cases) < 480 and attempts < 5000:
        attempts += 1
        k = rnd.randint(2, 7)
        osel = [rnd.choice(ops) for _ in range(k - 1)]
        # at most two exponentiations, otherwise numbers explode
        idx = [i for i, o in enumerate(osel) if o == "**"]
        for i in idx[2:]:
            osel[i] = rnd.choice(["+", "-", "*", "//"])
        if "**" in osel:
            vals = [rnd.randint(0, 5) for _ in range(k)]
        else:
            hi = rnd.choice([5, 20, 100])
            vals = [rnd.randint(0, hi) for _ in range(k)]
        try:
            r_do_algebra(osel, vals)
        except ZeroDivisionError:
            continue
        cases.append([osel, vals])
    return cases


# --------------------------------------------------------------------------
# Task table
# --------------------------------------------------------------------------
# cmp: "strict" (type-exact) or "num" (numeric tolerance)
_TASKS = {
    "P015": ("string_sequence", g_string_sequence, r_string_sequence, "strict", 10),
    "P019": ("sort_numbers", g_sort_numbers, r_sort_numbers, "strict", 10),
    "P028": ("concatenate", g_concatenate, r_concatenate, "strict", 10),
    "P035": ("max_element", g_max_element, r_max_element, "strict", 10),
    "P043": ("pairs_sum_to_zero", g_pairs_sum_to_zero, r_pairs_sum_to_zero, "strict", 10),
    "P047": ("median", g_median, r_median, "num", 10),
    "P053": ("add", g_add, r_add, "strict", 10),
    "P055": ("fib", g_fib, r_fib, "strict", 10),
    "P064": ("vowels_count", g_vowels_count, r_vowels_count, "strict", 10),
    "P075": ("is_multiply_prime", g_is_multiply_prime, r_is_multiply_prime, "strict", 10),
    "P077": ("iscube", g_iscube, r_iscube, "strict", 10),
    "P095": ("check_dict_case", g_check_dict_case, r_check_dict_case, "strict", 10),
    "P107": ("even_odd_palindrome", g_even_odd_palindrome, r_even_odd_palindrome, "strict", 10),
    "P111": ("histogram", g_histogram, r_histogram, "strict", 10),
    "P116": ("sort_array", g_sort_array, r_sort_array, "strict", 10),
    "P121": ("solution", g_solution, r_solution, "strict", 10),
    "P125": ("split_words", g_split_words, r_split_words, "strict", 10),
    "P131": ("digits", g_digits, r_digits, "strict", 10),
    "P132": ("is_nested", g_is_nested, r_is_nested, "strict", 10),
    "P160": ("do_algebra", g_do_algebra, r_do_algebra, "strict", 10),
}

_CACHE = {}


def _prepare(task_id):
    if task_id in _CACHE:
        return _CACHE[task_id]
    fname, gen, ref, cmp_mode, timeout = _TASKS[task_id]
    cases = gen()
    expected = [ref(*copy_args(c)) for c in cases]
    _CACHE[task_id] = (fname, cases, expected, cmp_mode, timeout)
    return _CACHE[task_id]


def copy_args(args):
    return pickle.loads(pickle.dumps(args))


# --------------------------------------------------------------------------
# Running a submission
# --------------------------------------------------------------------------
def _run_child(code, fname, cases, timeout):
    """Returns the decoded child output dict or None on timeout/crash."""
    tmp = tempfile.mkdtemp(prefix="grader_run_")
    proc = None
    try:
        harness = os.path.join(tmp, "g_harness_main.py")
        cases_p = os.path.join(tmp, "g_cases.pkl")
        code_p = os.path.join(tmp, "g_code.txt")
        out_p = os.path.join(tmp, "g_out.json")
        with open(harness, "w", encoding="utf-8") as f:
            f.write(_HARNESS)
        with open(cases_p, "wb") as f:
            pickle.dump(cases, f)
        with open(code_p, "w", encoding="utf-8", errors="surrogatepass") as f:
            f.write(code)
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": tmp,
            "LANG": "C.UTF-8",
            "PYTHONIOENCODING": "utf-8",
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        for k in ("PYTHONPATH", "LD_LIBRARY_PATH", "VIRTUAL_ENV"):
            if k in os.environ:
                env[k] = os.environ[k]
        proc = subprocess.Popen(
            [sys.executable, harness, cases_p, code_p, out_p, fname],
            cwd=tmp,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=env,
            start_new_session=True,
        )
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return None
        if not os.path.exists(out_p):
            return None
        with open(out_p, "r", encoding="utf-8", errors="replace") as f:
            return json.load(f)
    except Exception:
        return None
    finally:
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
            try:
                proc.kill()
            except Exception:
                pass
            try:
                proc.wait(timeout=2)
            except Exception:
                pass
        shutil.rmtree(tmp, ignore_errors=True)


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in _TASKS or not isinstance(code, str):
            return "FAIL"
        if hasattr(sys, "set_int_max_str_digits"):
            try:
                sys.set_int_max_str_digits(0)
            except Exception:
                pass
        fname, cases, expected, cmp_mode, timeout = _prepare(task_id)
        out = _run_child(code, fname, cases, timeout)
        if not isinstance(out, dict) or out.get("status") != "ok":
            return "FAIL"
        results = out.get("results")
        if not isinstance(results, list) or len(results) != len(cases):
            return "FAIL"
        for res, exp in zip(results, expected):
            if res[0] != "ok":
                return "FAIL"
            got = _dec(res[1])
            if cmp_mode == "num":
                if not _close(got, exp):
                    return "FAIL"
            else:
                if not _same(got, exp):
                    return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"


if __name__ == "__main__":
    # tiny CLI: python verifier.py TASK_ID path/to/solution.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding="utf-8") as fh:
            print(verify(sys.argv[1], fh.read()))
