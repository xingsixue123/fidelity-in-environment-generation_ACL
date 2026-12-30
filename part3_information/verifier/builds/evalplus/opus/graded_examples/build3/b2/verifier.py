"""Hidden grader for the function-level tasks of this batch.

Public entry point:

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design (details per task in DECISIONS.md):
  * The test inputs of every task are built deterministically in this file (fixed random seeds);
    expected outputs come from trusted reference implementations that live in this file too.
  * The submission is never executed in this process.  A child interpreter (sys.executable) runs a
    small runtime (written to a fresh temp dir), exec's the submission in a fresh module, looks the
    entry function up by name, and calls it on every test input with a per-call wall-clock limit
    (4.0 s, SIGALRM).  The whole child also has a hard wall-clock limit and is killed (whole process
    group) if it exceeds it.
  * Outputs are serialised by the child into a tagged JSON form (never pickle), and compared in this
    process against the expected values with Python-`==`-like semantics (float tolerance only for
    tasks whose answers are floats).
"""

import json
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile

PER_CALL_LIMIT = 4.0      # seconds of wall-clock time per function call (reference used 4.0)
LOAD_LIMIT = 6.0          # seconds for exec'ing the submission source
OVERALL_LIMIT = 22.0      # hard wall-clock limit for the whole child process
MEMORY_LIMIT = 4 << 30    # address-space limit of the child (bytes)

ENTRY = {
    "P015": "string_sequence",
    "P019": "sort_numbers",
    "P028": "concatenate",
    "P035": "max_element",
    "P043": "pairs_sum_to_zero",
    "P047": "median",
    "P053": "add",
    "P055": "fib",
    "P064": "vowels_count",
    "P075": "is_multiply_prime",
    "P077": "iscube",
    "P095": "check_dict_case",
    "P107": "even_odd_palindrome",
    "P111": "histogram",
    "P116": "sort_array",
    "P121": "solution",
    "P125": "split_words",
    "P131": "digits",
    "P132": "is_nested",
    "P160": "do_algebra",
}

# tasks whose expected outputs may be floats -> numeric comparison with a small tolerance
FLOAT_TOL_TASKS = {"P047"}


# ----------------------------------------------------------------------------------------------
# Runtime shared by the grader (encoding/comparison) and the child process (everything).
# ----------------------------------------------------------------------------------------------

_RUNTIME_SRC = r'''
import math as _math

def enc(x, _depth=0):
    """Tagged, JSON-able encoding of a value (normalises subclasses, numpy scalars...)."""
    if _depth > 200:
        raise ValueError("too deep")
    d = _depth + 1
    if x is None:
        return ["N"]
    if isinstance(x, bool):
        return ["B", bool(x)]
    if isinstance(x, int):
        return ["I", format(int(x), "x")]
    if isinstance(x, float):
        return ["F", repr(float(x))]
    if isinstance(x, str):
        return ["S", str.__str__(x)]
    if isinstance(x, list):
        return ["L", [enc(i, d) for i in list(x)]]
    if isinstance(x, tuple):
        return ["T", [enc(i, d) for i in tuple(x)]]
    if isinstance(x, dict):
        return ["D", [[enc(k, d), enc(v, d)] for k, v in list(dict.items(x))]]
    if isinstance(x, (set, frozenset)):
        return ["SET", [enc(i, d) for i in list(x)]]
    mod = getattr(type(x), "__module__", "") or ""
    if mod == "numpy" or mod.startswith("numpy."):
        if getattr(x, "ndim", None) == 0 and hasattr(x, "item"):
            return enc(x.item(), d)
        return ["O", "numpy." + type(x).__name__]
    try:
        import numbers as _numbers
        if isinstance(x, _numbers.Integral):
            return ["I", format(int(x), "x")]
        if isinstance(x, _numbers.Real):
            return ["F", repr(float(x))]
    except Exception:
        pass
    if type(x).__name__ == "Decimal":
        try:
            return ["F", repr(float(x))]
        except Exception:
            pass
    return ["O", type(x).__name__]


def _num(e):
    t = e[0]
    if t == "B":
        return int(bool(e[1]))
    if t == "I":
        return int(e[1], 16)
    if t == "F":
        return float(e[1])
    return None


def _key(e):
    """Hashable canonical form of an encoded value (used for dict keys / set members)."""
    t = e[0]
    if t in ("B", "I", "F"):
        v = _num(e)
        if isinstance(v, float):
            if v != v:
                return ("nan",)
            if v.is_integer():
                return ("num", int(v))
            return ("num", v)
        return ("num", v)
    if t == "S":
        return ("S", e[1])
    if t == "N":
        return ("N",)
    if t == "T":
        return ("T",) + tuple(_key(i) for i in e[1])
    if t == "SET":
        return ("SET", frozenset(_key(i) for i in e[1]))
    # lists / dicts are unhashable -> unique, never equal to anything else
    return ("X", id(e))


def equal(exp, got, float_tol=False):
    """Python-`==`-like equality on encoded values."""
    te, tg = exp[0], got[0]
    if te in ("B", "I", "F") and tg in ("B", "I", "F"):
        a, b = _num(exp), _num(got)
        if isinstance(a, float) or isinstance(b, float):
            a, b = float(a), float(b)
            if a == b:
                return True
            if float_tol and _math.isfinite(a) and _math.isfinite(b):
                return _math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)
            return False
        return a == b
    if te != tg:
        return False
    if te == "N":
        return True
    if te == "S":
        return exp[1] == got[1]
    if te in ("L", "T"):
        if len(exp[1]) != len(got[1]):
            return False
        return all(equal(x, y, float_tol) for x, y in zip(exp[1], got[1]))
    if te == "D":
        if len(exp[1]) != len(got[1]):
            return False
        gmap = {}
        for k, v in got[1]:
            gmap[_key(k)] = v
        if len(gmap) != len(got[1]):
            return False
        for k, v in exp[1]:
            kk = _key(k)
            if kk not in gmap:
                return False
            if not equal(v, gmap[kk], float_tol):
                return False
        return True
    if te == "SET":
        return set(_key(i) for i in exp[1]) == set(_key(i) for i in got[1])
    return False


def child_main(cfg_path):
    import ast, json, os, signal, sys, types
    with open(cfg_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    res = {"load_error": None, "results": [], "done": False}

    def finish():
        try:
            with open(cfg["result_path"], "w", encoding="utf-8") as f:
                json.dump(res, f)
        finally:
            os._exit(0)

    try:
        import resource
        lim = int(cfg.get("memory_limit", 0))
        if lim > 0:
            resource.setrlimit(resource.RLIMIT_AS, (lim, lim))
    except Exception:
        pass

    class _Timeout(BaseException):
        pass

    def _alarm(signum, frame):
        raise _Timeout()

    signal.signal(signal.SIGALRM, _alarm)

    def _stop_timer():
        try:
            signal.setitimer(signal.ITIMER_REAL, 0)
        except BaseException:
            pass

    entry = cfg["entry"]
    float_tol = bool(cfg.get("float_tol", False))
    inputs = cfg["inputs"]
    expected = cfg["expected"]

    mod = types.ModuleType("__submission__")
    mod.__dict__["__file__"] = "<submission>"
    sys.modules["__submission__"] = mod
    try:
        try:
            signal.setitimer(signal.ITIMER_REAL, float(cfg["load_limit"]))
            exec(compile(cfg["code"], "<submission>", "exec"), mod.__dict__)
        finally:
            _stop_timer()
    except _Timeout:
        res["load_error"] = "timeout while loading"
        finish()
    except BaseException as e:
        try:
            res["load_error"] = type(e).__name__ + ": " + str(e)[:300]
        except BaseException:
            res["load_error"] = "error while loading"
        finish()

    fn = mod.__dict__.get(entry)
    if fn is None or not callable(fn):
        res["load_error"] = "function %r not defined" % entry
        finish()

    per_call = float(cfg["per_call"])
    for i, src in enumerate(inputs):
        args = ast.literal_eval(src)
        try:
            try:
                signal.setitimer(signal.ITIMER_REAL, per_call)
                out = fn(*args)
            finally:
                _stop_timer()
        except _Timeout:
            res["results"].append({"timeout": True})
            finish()
        except BaseException as e:
            res["results"].append({"exc": type(e).__name__})
            finish()
        try:
            e_out = enc(out)
        except BaseException:
            res["results"].append({"exc": "unencodable result"})
            finish()
        res["results"].append({"out": e_out})
        try:
            ok = equal(expected[i], e_out, float_tol)
        except BaseException:
            ok = False
        if not ok:
            finish()
    res["done"] = True
    finish()


if __name__ == "__main__":
    import sys as _sys
    child_main(_sys.argv[1])
'''

_RT = {"__name__": "_grader_runtime"}
exec(compile(_RUNTIME_SRC, "<grader_runtime>", "exec"), _RT)
_enc = _RT["enc"]
_equal = _RT["equal"]


# ----------------------------------------------------------------------------------------------
# Reference implementations (trusted)
# ----------------------------------------------------------------------------------------------

_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]


def _r015(n):
    return " ".join(str(i) for i in range(n + 1))


def _r019(numbers):
    idx = {w: i for i, w in enumerate(_WORDS)}
    return " ".join(sorted([w for w in numbers.split(" ") if w], key=lambda w: idx[w]))


def _r028(strings):
    return "".join(strings)


def _r035(l):
    m = l[0]
    for x in l:
        if x > m:
            m = x
    return m


def _r043(l):
    n = len(l)
    for i in range(n):
        for j in range(i + 1, n):
            if l[i] + l[j] == 0:
                return True
    return False


def _r047(l):
    s = sorted(l)
    n = len(s)
    if n % 2 == 1:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2


def _r053(x, y):
    return x + y


def _r055(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _r064(s):
    c = sum(1 for ch in s if ch in "aeiouAEIOU")
    if s and s[-1] in "yY":
        c += 1
    return c


def _r075(a):
    # exactly three prime factors counted with multiplicity (only inputs whose prime factors
    # are all <= 97 are used, so this equals "a == p*q*r with primes p, q, r < 101")
    if a < 2:
        return False
    cnt, d, x = 0, 2, a
    while d * d <= x:
        while x % d == 0:
            x //= d
            cnt += 1
        d += 1
    if x > 1:
        cnt += 1
    return cnt == 3


def _icbrt(n):
    if n < 2:
        return n
    lo, hi = 0, 1
    while hi ** 3 <= n:
        hi *= 2
    while lo < hi - 1:
        mid = (lo + hi) // 2
        if mid ** 3 <= n:
            lo = mid
        else:
            hi = mid
    return lo


def _r077(a):
    n = abs(a)
    return _icbrt(n) ** 3 == n


def _r095(d):
    if len(d) == 0:
        return False
    keys = list(d.keys())
    if not all(isinstance(k, str) for k in keys):
        return False
    return all(k.islower() for k in keys) or all(k.isupper() for k in keys)


def _r107(n):
    ev = od = 0
    for i in range(1, n + 1):
        s = str(i)
        if s == s[::-1]:
            if i % 2 == 0:
                ev += 1
            else:
                od += 1
    return (ev, od)


def _r111(test):
    cnt = {}
    for t in test.split(" "):
        if t:
            cnt[t] = cnt.get(t, 0) + 1
    if not cnt:
        return {}
    m = max(cnt.values())
    return {k: v for k, v in cnt.items() if v == m}


def _r116(arr):
    return sorted(sorted(arr), key=lambda x: bin(x)[2:].count("1"))


def _r121(lst):
    return sum(x for i, x in enumerate(lst) if i % 2 == 0 and x % 2 == 1)


def _r125(txt):
    if " " in txt:
        return txt.split()
    if "," in txt:
        return txt.split(",")
    return sum(1 for c in txt if "a" <= c <= "z" and (ord(c) - ord("a")) % 2 == 1)


def _r131(n):
    p, seen = 1, False
    for ch in str(n):
        d = int(ch)
        if d % 2 == 1:
            p *= d
            seen = True
    return p if seen else 0


def _r132(string):
    # True iff some contiguous balanced bracket substring has nesting depth >= 2
    n = len(string)
    for i in range(n):
        if string[i] != "[":
            continue
        cnt = mx = 0
        for j in range(i, n):
            cnt += 1 if string[j] == "[" else -1
            mx = max(mx, cnt)
            if cnt == 0:
                if mx >= 2:
                    return True
                break
    return False


def _r160(operator, operand):
    # operator precedence / associativity of Python (and of ordinary algebra): evaluate the
    # expression with a tiny precedence-climbing evaluator (no eval needed).
    toks = [operand[0]]
    for op, v in zip(operator, operand[1:]):
        toks.append(op)
        toks.append(v)
    # 1) exponentiation, right-associative
    vals, ops = [toks[0]], []
    for k in range(1, len(toks), 2):
        ops.append(toks[k])
        vals.append(toks[k + 1])
    # collapse ** from the right
    i = len(ops) - 1
    while i >= 0:
        if ops[i] == "**":
            vals[i] = vals[i] ** vals[i + 1]
            del vals[i + 1]
            del ops[i]
        i -= 1
    # 2) * and //, left-associative
    v2, o2 = [vals[0]], []
    for op, v in zip(ops, vals[1:]):
        if op == "*":
            v2[-1] = v2[-1] * v
        elif op == "//":
            v2[-1] = v2[-1] // v
        else:
            o2.append(op)
            v2.append(v)
    # 3) + and -, left-associative
    r = v2[0]
    for op, v in zip(o2, v2[1:]):
        r = r + v if op == "+" else r - v
    return r


REFS = {
    "P015": _r015, "P019": _r019, "P028": _r028, "P035": _r035, "P043": _r043,
    "P047": _r047, "P053": _r053, "P055": _r055, "P064": _r064, "P075": _r075,
    "P077": _r077, "P095": _r095, "P107": _r107, "P111": _r111, "P116": _r116,
    "P121": _r121, "P125": _r125, "P131": _r131, "P132": _r132, "P160": _r160,
}


# ----------------------------------------------------------------------------------------------
# Test inputs (each test = tuple of positional arguments)
# ----------------------------------------------------------------------------------------------

def _t015():
    ns = [0, 3, 10, 5, 1, 2, 4, 7, 9, 11, 15, 20, 37, 50, 99, 100, 123, 200]
    return [(n,) for n in ns]


def _t019():
    rnd = random.Random(19)
    tests = ["", "three", "three five nine", "five zero four seven nine eight",
             "six five four three two one zero", "three one five",
             "two two three three four five six",
             "nine eight seven six five four three two one zero",
             "zero zero zero", "nine nine", "eight seven", "one zero",
             "four two eight six zero", "seven three seven three"]
    tests += list(_WORDS)
    for _ in range(25):
        k = rnd.randint(1, 20)
        tests.append(" ".join(rnd.choice(_WORDS) for _ in range(k)))
    return [(s,) for s in tests]


def _t028():
    rnd = random.Random(28)
    tests = [[], ["x", "y", "z"], ["x", "y", "z", "w", "k"], ["a", "b", "c"],
             [""], ["", ""], ["a"], ["hello", " ", "world"], ["a", "", "b"],
             ["123", "456"], ["\n", "\t", " "], ["é", "ß", "中文"],
             ["abc"] * 5, ["x" * 100, "y" * 50], ["Hello", "World", "!"]]
    alphabet = "abcdefghijklmnopqrstuvwxyzABC0123 ,.!"
    for _ in range(20):
        k = rnd.randint(0, 15)
        tests.append(["".join(rnd.choice(alphabet) for _ in range(rnd.randint(0, 8)))
                      for _ in range(k)])
    return [(t,) for t in tests]


def _t035():
    rnd = random.Random(35)
    tests = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 124, 1, -10],
             [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
             [1, 3, 3, 5, 6, 6, 6, 8, 8, 9, 9, 9, 9, 10, 10, 10, 12, 12, 13, 13, 13, 13, 13,
              14, 14, 15, 15, 15, 17, 17, 18, 19, 20],
             [-1, -2, -3, -4, -5], [-5, -3, -10], [7], [-100], [0], [3, 3, 3],
             [1.5, 2.5, -1.0], [-2.5, -1.5], [1, 2.5, 2], [0, -1], [-7, -7, -8],
             list(range(40)), list(range(40, 0, -1)), list(range(-60, -20)),
             [10 ** 18, -10 ** 18, 10 ** 19], [-10 ** 12, -10 ** 11], [2, 1]]
    for _ in range(15):
        k = rnd.randint(1, 60)
        tests.append([rnd.randint(-1000, 1000) for _ in range(k)])
    for _ in range(3):
        k = rnd.randint(1, 30)
        tests.append([rnd.randint(-1000, -1) for _ in range(k)])
    return [(t,) for t in tests]


def _t043():
    rnd = random.Random(43)
    tests = [[1, 3, 5, 0], [1, 3, -2, 1], [1, 2, 3, 7], [2, 4, -5, 3, 5, 7], [1],
             [-3, 9, -1, 3, 2, 30], [-3, 9, -1, 3, 2, 31], [-3, 9, -1, 4, 2, 30],
             [-3, 9, -1, 4, 2, 31],
             "", [], [0], [0, 0], [1, 0, 0], [0, 1, 2, 0], [5, -5], [3, 3], [1, -1, 1],
             [-7, 7], [1, 2, -3], [10, 20, -30], [100, -100, 50], [-1, -2, -3], [4, 0, 5],
             [0, 5, -4, 7], [2, 2, -2]]
    for _ in range(20):
        k = rnd.randint(0, 30)
        tests.append([rnd.randint(-50, 50) for _ in range(k)])
    for _ in range(5):
        k = rnd.randint(50, 120)
        tests.append([rnd.randint(-1000, 1000) for _ in range(k)])
    for _ in range(3):
        k = rnd.randint(5, 40)
        tests.append(rnd.sample(range(1, 500), k))
    return [(t,) for t in tests]


def _t047():
    rnd = random.Random(47)
    tests = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [5], [6, 5], [8, 1, 3, 9, 9, 2, 7],
             [1, 2], [1, 2, 3, 4], [7], [-1, -2, -3], [2.5, 1.5], [10, 20, 30, 40, 50, 60],
             [1, 1, 1, 1], [0, 0], [-5, -1], [3, 1], [1.5], [0.1, 0.2, 0.3],
             [-1.5, 2.5, 3.5, 100.25], [4, 4, 1, 1], [9, 7, 5, 3, 1, 2], [100, -100],
             [-3, -3, -2, 7, 8]]
    for _ in range(20):
        k = rnd.randint(1, 30)
        tests.append([rnd.randint(-100, 100) for _ in range(k)])
    for _ in range(6):
        k = rnd.randint(1, 12)
        tests.append([round(rnd.uniform(-50, 50), 2) for _ in range(k)])
    return [(t,) for t in tests]


def _t053():
    rnd = random.Random(53)
    tests = [(0, 1), (1, 0), (2, 3), (5, 7), (7, 5)]
    for _ in range(100):
        tests.append((rnd.randint(0, 1000), rnd.randint(0, 1000)))
    tests += [(0, 0), (-1, 1), (-5, -7), (-100, 50), (10 ** 20, 10 ** 20),
              (-10 ** 15, 3), (123456789, 987654321)]
    return tests


def _t055():
    ns = [10, 1, 8, 11, 12, 0, 2, 3, 4, 5, 6, 7, 9, 13, 14, 15, 16, 17, 18, 19, 20, 25, 30,
          40, 50, 63, 64, 70, 71, 75, 80, 90, 100]
    return [(n,) for n in ns]


def _t064():
    rnd = random.Random(64)
    tests = ["abcde", "Alone", "key", "bye", "keY", "bYe", "ACEDY",
             "", "why", "y", "Y", "yy", "a", "b", "AEIOU", "aeiou", "bcdfg", "rhythm", "sky",
             "quay", "Yellow", "yay", "syzygy", "AbcdEy", "happy", "HAPPY", "abc123",
             "programming", "Queue", "fly", "MYSTERY", "yeY", "zzz", "AaEeIiOoUu", "xyz"]
    letters = "abcdefghijklmnopqrstuvwxyzAEIOUY"
    for _ in range(20):
        k = rnd.randint(1, 15)
        tests.append("".join(rnd.choice(letters) for _ in range(k)))
    return [(s,) for s in tests]


def _t075():
    tests = [5, 30, 8, 10, 125, 105, 126, 729, 891, 1001]
    tests += [-98, -30, -8, -12, -100, -1, -2]
    tests += list(range(0, 100))
    tests += [102, 110, 128, 130, 147, 154, 210, 231, 343, 360, 387, 388, 101, 121, 397]
    return [(a,) for a in tests]


def _t077():
    tests = [1, 2, -1, 64, 180, 1000, 0, 1729,
             987654321, 99999999999999999999999999,
             -8, -27, 8, 27, 125, -125, 343, 3, 4, 7, 9, 26, 28, 63, 65, -64, -63, -2,
             999, 1001, 1000000, 999999, 1000001, 10 ** 18, 10 ** 18 + 1, 10 ** 18 - 1,
             123456789 ** 3, -(98765 ** 3), 2 ** 30, 2 ** 31, 2 ** 60, 3 ** 33, 3 ** 33 + 1,
             46656, 46657, -1000, -1001, 1728, 4913, 4912, 10 ** 27, 10 ** 27 - 1,
             (10 ** 9 + 7) ** 3, (10 ** 9 + 7) ** 3 - 1, -(10 ** 9 + 7) ** 3]
    return [(a,) for a in tests]


def _t095():
    tests = [{"p": "pineapple", "b": "banana"},
             {"p": "pineapple", "A": "banana", "B": "banana"},
             {"p": "pineapple", 5: "banana", "a": "apple"},
             {"Name": "John", "Age": "36", "City": "Houston"},
             {"STATE": "NC", "ZIP": "12345"},
             {"fruit": "Orange", "taste": "Sweet"},
             {},
             {"a": "apple", "b": "banana"},
             {"a": "apple", "A": "banana", "B": "banana"},
             {"a": "apple", 8: "banana"},
             {"p": "pineapple", "5": "banana", "a": "apple"},
             {"a": 1}, {"A": 1}, {"5": 1}, {"1": "a", "2": "b"}, {"": 1},
             {"a5": 1, "b_c": 2}, {"A1": 1, "B_C": 2}, {"aB": 1}, {"Ab": 1, "cd": 2},
             {"abc": 1, "DEF": 2}, {"ABC": 1, "DEF": 2, "GHI": 3},
             {"a": 1, "b": 2, "C": 3}, {"A": 1, "B": 2, "c": 3}, {"x": 1, "y": 2, "z": 3},
             {1: "a"}, {1: "a", 2: "b"}, {"a": 1, 2: "b"}, {"A": 1, "5": 2},
             {"first name": 1, "last name": 2}, {"FIRST NAME": 1, "lastname": 2},
             {"hello": "WORLD", "foo": "BAR"}, {"HELLO": "world"}, {(1, 2): "x"},
             {"lower": 1, "UPPER": 2, "Mixed": 3}]
    return [(t,) for t in tests]


def _t107():
    ns = [123, 12, 3, 63, 25, 19, 9, 1, 2, 4, 5, 6, 7, 8, 10, 11, 22, 33, 50, 88, 99, 100,
          101, 111, 121, 200, 222, 333, 500, 678, 999, 1000]
    return [(n,) for n in ns]


def _t111():
    rnd = random.Random(111)
    tests = ["a b b a", "a b c a b", "a b c d g", "r t g", "b b b b a", "r t g", "", "a",
             "a b c", "z", "a a", "x y z x y z", "q q q w w w e e", "m n o p m n o p m"]
    for _ in range(25):
        k = rnd.randint(1, 30)
        pool = "abcdefghijklmnopqrstuvwxyz"[: rnd.randint(1, 26)]
        tests.append(" ".join(rnd.choice(pool) for _ in range(k)))
    return [(s,) for s in tests]


def _t116():
    rnd = random.Random(116)
    tests = [[1, 5, 2, 3, 4], [-2, -3, -4, -5, -6], [1, 0, 2, 3, 4], [],
             [2, 5, 77, 4, 5, 3, 5, 7, 2, 3, 4], [3, 6, 44, 12, 32, 5], [2, 4, 8, 16, 32],
             [2, 4, 8, 16, 32], [0], [7], [1023, 1024, 0, 1], [5, 5, 5, 3, 3],
             [-1, 0, 1, -2], [-7, 7, -8, 8, 3]]
    for _ in range(15):
        k = rnd.randint(0, 20)
        tests.append([rnd.randint(0, 1000) for _ in range(k)])
    for _ in range(3):
        k = rnd.randint(1, 10)
        tests.append([rnd.randint(-100, -1) for _ in range(k)])
    return [(t,) for t in tests]


def _t121():
    rnd = random.Random(121)
    tests = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [5, 9], [2, 4, 8],
             [30, 13, 23, 32], [3, 13, 2, 9], [7], [2], [-3, 2, 5], [-1, -1, -1], [0],
             [1, 2, 3, 4, 5, 6], [2, 1, 2, 1], [11, 11, 11, 11, 11, 11]]
    for _ in range(15):
        k = rnd.randint(1, 30)
        tests.append([rnd.randint(-100, 100) for _ in range(k)])
    return [(t,) for t in tests]


def _t125():
    tests = ["Hello world!", "Hello,world!", "Hello world,!", "Hello,Hello,world !",
             "abcdef", "aaabb", "aaaBb", "",
             "Hello ,Helaabc123lo? rld  !", "a  b", "one two  three   four", "a b ",
             "a,b,c", "x,y", "ABC", "xyz", "123", "a", "b", "abc,def ghi", "z", "Zebra",
             "hello", "HELLO", "!?", "bdfhjlnprtvxz", "acegikmoqsuwy", "aBcDeF",
             "hello,world,again", "comma,separated,Words!", "no_space_or_comma",
             "Mixed CASE words here", "1,2,3"]
    return [(s,) for s in tests]


def _t131():
    ns = [5, 54, 120, 5014, 98765, 5576543, 2468, 1, 4, 235, 2, 3, 9, 10, 11, 13579,
          123456789, 999999, 8642, 101, 20, 222, 1000000, 7777777, 864213579,
          13579135791357913579, 24680246802468024680, 102030405]
    return [(n,) for n in ns]


def _t132():
    rnd = random.Random(132)
    tests = ["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[[[]]]]", "[]]]]]]]]]]",
             "[][][[]]", "[[]", "[]]", "[[]][[", "[[][]]", "", "[[[[[[[[", "]]]]]]]]",
             "[][][]", "[[][]", "[]][[]]", "[[]]]", "]][[[]]", "[[[]", "][", "[", "]",
             "[]][]", "[][[]", "[[]]]]", "[[[]]", "][[]][", "[][[][]]", "]]][[[", "[[]][]",
             "[[]][[]]", "[]][[]][", "[[][[]", "[]][][]"]
    for _ in range(40):
        k = rnd.randint(1, 16)
        tests.append("".join(rnd.choice("[]") for _ in range(k)))
    return [(s,) for s in tests]


def _t160():
    rnd = random.Random(160)
    tests = [(["**", "*", "+"], [2, 3, 4, 5]), (["+", "*", "-"], [2, 3, 4, 5]),
             (["//", "*"], [7, 3, 4]),
             (["+"], [1, 2]), (["-"], [1, 5]), (["*"], [0, 9]), (["//"], [9, 2]),
             (["**"], [2, 10]), (["**", "**"], [2, 3, 2]), (["-", "-"], [10, 3, 2]),
             (["//", "//"], [100, 7, 2]), (["-", "**"], [5, 2, 3]), (["*", "//"], [7, 3, 2]),
             (["+", "**", "*"], [1, 2, 3, 4]), (["-", "//", "+"], [1, 7, 2, 3]),
             (["**"], [0, 0]), (["-", "*"], [3, 4, 5]), (["//", "**"], [100, 2, 3]),
             (["*", "**"], [3, 2, 3]), (["-", "-", "-"], [1, 1, 1, 1]),
             (["+", "+", "+", "+"], [1, 2, 3, 4, 5]), (["**", "-"], [3, 3, 30]),
             (["-", "//"], [3, 7, 2]), (["//", "-"], [7, 2, 10])]
    ops = ["+", "-", "*", "//", "**"]
    made = 0
    while made < 25:
        k = rnd.randint(1, 5)
        opl = [rnd.choice(ops) for _ in range(k)]
        if sum(o == "**" for o in opl) > 1:      # chained ** only in the hand-written tests
            continue
        vals = [rnd.randint(0, 9) for _ in range(k + 1)]
        try:
            r = _r160(opl, vals)
        except ZeroDivisionError:
            continue
        if abs(r) > 10 ** 30:
            continue
        tests.append((opl, vals))
        made += 1
    return tests


TEST_BUILDERS = {
    "P015": _t015, "P019": _t019, "P028": _t028, "P035": _t035, "P043": _t043,
    "P047": _t047, "P053": _t053, "P055": _t055, "P064": _t064, "P075": _t075,
    "P077": _t077, "P095": _t095, "P107": _t107, "P111": _t111, "P116": _t116,
    "P121": _t121, "P125": _t125, "P131": _t131, "P132": _t132, "P160": _t160,
}

_CACHE = {}


def _tests_for(task_id):
    """Returns (list of repr(args) strings, list of encoded expected outputs)."""
    if task_id in _CACHE:
        return _CACHE[task_id]
    import ast
    import copy
    tests = TEST_BUILDERS[task_id]()
    ref = REFS[task_id]
    srcs, exps = [], []
    for args in tests:
        src = repr(tuple(args))
        args2 = ast.literal_eval(src)          # exactly what the child will receive
        exp = ref(*copy.deepcopy(args2))
        srcs.append(src)
        exps.append(_enc(exp))
    _CACHE[task_id] = (srcs, exps)
    return srcs, exps


# ----------------------------------------------------------------------------------------------
# Running a submission
# ----------------------------------------------------------------------------------------------

def _child_env():
    env = dict(os.environ)
    for k in ("PYTHONSTARTUP", "PYTHONPATH", "PYTHONHOME", "PYTHONINSPECT", "PYTHONWARNINGS"):
        env.pop(k, None)
    env["PYTHONHASHSEED"] = "0"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
              "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        env[k] = "1"
    return env


def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        pass
    try:
        proc.kill()
    except Exception:
        pass


def run_submission(task_id, code):
    """Runs the submission on all tests of `task_id`.

    Returns (verdict, info) where info describes the first problem (for debugging)."""
    srcs, exps = _tests_for(task_id)
    float_tol = task_id in FLOAT_TOL_TASKS
    tmp = tempfile.mkdtemp(prefix="verify_%s_" % task_id)
    try:
        rt_path = os.path.join(tmp, "grader_runtime.py")
        cfg_path = os.path.join(tmp, "config.json")
        res_path = os.path.join(tmp, "result.json")
        with open(rt_path, "w", encoding="utf-8") as f:
            f.write(_RUNTIME_SRC)
        cfg = {
            "code": code,
            "entry": ENTRY[task_id],
            "inputs": srcs,
            "expected": exps,
            "float_tol": float_tol,
            "per_call": PER_CALL_LIMIT,
            "load_limit": LOAD_LIMIT,
            "memory_limit": MEMORY_LIMIT,
            "result_path": res_path,
        }
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f)
        proc = subprocess.Popen(
            [sys.executable, rt_path, cfg_path],
            cwd=tmp, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, env=_child_env(), start_new_session=True)
        try:
            proc.wait(timeout=OVERALL_LIMIT)
        except subprocess.TimeoutExpired:
            _kill_group(proc)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
            return "FAIL", "overall time limit exceeded"
        finally:
            _kill_group(proc)   # also reaps stray grandchildren of the session
        if not os.path.exists(res_path):
            return "FAIL", "child produced no result (exit code %r)" % proc.returncode
        try:
            with open(res_path, "r", encoding="utf-8") as f:
                res = json.load(f)
        except Exception as e:
            return "FAIL", "unreadable result: %r" % (e,)
        if res.get("load_error"):
            return "FAIL", "load error: %s" % res["load_error"]
        results = res.get("results") or []
        for i, exp in enumerate(exps):
            if i >= len(results):
                return "FAIL", "missing result for test %d" % i
            r = results[i]
            if not isinstance(r, dict):
                return "FAIL", "bad result record"
            if r.get("timeout"):
                return "FAIL", "test %d %s: time limit exceeded" % (i, srcs[i][:200])
            if "exc" in r:
                return "FAIL", "test %d %s: raised %s" % (i, srcs[i][:200], r["exc"])
            if "out" not in r:
                return "FAIL", "bad result record"
            try:
                ok = _equal(exp, r["out"], float_tol)
            except Exception:
                ok = False
            if not ok:
                return "FAIL", "test %d %s: expected %s got %s" % (
                    i, srcs[i][:200], json.dumps(exp)[:200], json.dumps(r["out"])[:200])
        return "PASS", "all %d tests passed" % len(exps)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in ENTRY or not isinstance(code, str):
            return "FAIL"
        verdict, _info = run_submission(task_id, code)
        return "PASS" if verdict == "PASS" else "FAIL"
    except Exception:
        return "FAIL"


if __name__ == "__main__":
    # usage: python verifier.py TASK_ID file.py   -> prints verdict and diagnostic
    if len(sys.argv) == 3:
        with open(sys.argv[2], "r", encoding="utf-8") as _f:
            print(run_submission(sys.argv[1], _f.read()))
