"""Hidden grader for the function-level tasks in this batch.

Public entry point:

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Every submission is executed in a separate Python subprocess (``sys.executable``)
with a wall-clock timeout, resource limits and its own temporary directory.  The
grader process never executes submitted code; it only builds the test inputs,
computes the expected outputs with its own trusted reference implementations,
and compares them with the (JSON-encoded, type-tagged) results reported by the
child process.

Per-task decisions (input domains, comparison rules, time limits) are documented
in DECISIONS.md next to this file.
"""

import itertools
import json
import math
import os
import pickle
import random
import shutil
import signal
import string
import subprocess
import sys
import tempfile
import threading

# --------------------------------------------------------------------------- #
# Limits
# --------------------------------------------------------------------------- #

CORE_TIMEOUT = 15.0        # seconds of wall clock for the mandatory test suite
EXT_TIMEOUT = 5.0          # seconds for the optional "large input" suite
MEM_LIMIT = 4 * 1024 ** 3  # address-space limit of the child (bytes)
FSIZE_LIMIT = 256 * 1024 ** 2
MAX_RESULT_BYTES = 128 * 1024 ** 2

FLOAT_REL_TOL = 1e-9
FLOAT_ABS_TOL = 1e-9

# Exceptions that are tolerated in the optional large-input suite (the program
# is not required to be efficient / non-recursive there, only to never return
# a wrong value).
EXT_TOLERATED_EXC = {"RecursionError", "MemoryError"}


# --------------------------------------------------------------------------- #
# Child-process harness (written to a temp dir and run with sys.executable)
# --------------------------------------------------------------------------- #

_HARNESS = r'''
import sys, os

def _main():
    import json, pickle, copy, types
    tmp, phase = sys.argv[1], sys.argv[2]
    with open(os.path.join(tmp, phase + "_in.pkl"), "rb") as f:
        spec = pickle.load(f)
    try:
        import resource
        for name, val in (("RLIMIT_AS", spec["mem"]), ("RLIMIT_FSIZE", spec["fsize"]),
                          ("RLIMIT_CORE", 0)):
            if hasattr(resource, name):
                try:
                    resource.setrlimit(getattr(resource, name), (val, val))
                except Exception:
                    pass
        try:
            cpu = int(spec["cpu"])
            resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
        except Exception:
            pass
    except Exception:
        pass
    try:
        sys.set_int_max_str_digits(0)
    except Exception:
        pass

    dumps = json.dumps
    deepcopy = copy.deepcopy
    _exit = os._exit
    _isinstance = isinstance
    _len = len
    out = open(os.path.join(tmp, phase + "_out.jsonl"), "w", encoding="utf-8")

    def emit(obj):
        out.write(dumps(obj) + "\n")
        out.flush()

    LIM = 5000000

    def enc(x, d=0):
        if d > 60:
            return ["other", "too-deep"]
        if x is None:
            return ["none"]
        if _isinstance(x, bool):
            return ["bool", bool(x)]
        if _isinstance(x, int):
            return ["int", format(int(x), "x")]
        if _isinstance(x, float):
            return ["float", repr(float(x))]
        if _isinstance(x, str):
            s = str.__str__(x)
            if _len(s) > LIM:
                return ["other", "str-too-long"]
            return ["str", s]
        if _isinstance(x, (list, tuple)):
            if _len(x) > LIM:
                return ["other", "seq-too-long"]
            tag = "list" if _isinstance(x, list) else "tuple"
            return [tag, [enc(e, d + 1) for e in x]]
        if _isinstance(x, dict):
            if _len(x) > LIM:
                return ["other", "dict-too-long"]
            return ["dict", [[enc(k, d + 1), enc(v, d + 1)] for k, v in x.items()]]
        np = sys.modules.get("numpy")
        if np is not None:
            try:
                if _isinstance(x, np.bool_):
                    return ["bool", bool(x)]
                if _isinstance(x, np.integer):
                    return ["int", format(int(x), "x")]
                if _isinstance(x, np.floating):
                    return ["float", repr(float(x))]
            except Exception:
                pass
        t = type(x)
        return ["other", "%s.%s" % (getattr(t, "__module__", "?"), getattr(t, "__name__", "?"))]

    try:
        with open(os.path.join(tmp, "submission.py"), "r", encoding="utf-8",
                  errors="surrogatepass") as f:
            src = f.read()
    except BaseException as e:
        emit({"load": "error", "exc": type(e).__name__})
        out.close()
        _exit(0)

    mod = types.ModuleType("solution")
    mod.__file__ = os.path.join(tmp, "solution.py")
    sys.modules["solution"] = mod
    try:
        exec(compile(src, "solution.py", "exec"), mod.__dict__)
    except BaseException as e:
        try:
            emit({"load": "error", "exc": type(e).__name__})
            out.close()
        finally:
            _exit(0)

    fn = mod.__dict__.get(spec["func"])
    if fn is None or not callable(fn):
        emit({"load": "missing"})
        out.close()
        _exit(0)
    emit({"load": "ok"})

    for i, args in enumerate(spec["tests"]):
        try:
            a = deepcopy(args)
            r = fn(*a)
            try:
                e = enc(r)
            except BaseException as ex:
                e = ["other", "encode-error:" + type(ex).__name__]
            emit({"i": i, "r": e})
        except BaseException as ex:
            try:
                emit({"i": i, "exc": type(ex).__name__})
            except BaseException:
                pass
    emit({"done": True})
    out.close()
    _exit(0)

try:
    _main()
finally:
    os._exit(0)
'''


# --------------------------------------------------------------------------- #
# Result decoding and comparison (grader side; never unpickles child data)
# --------------------------------------------------------------------------- #

class _Opaque(object):
    """Stands for a value of a type the grader does not accept; never equal."""
    __slots__ = ("desc",)

    def __init__(self, desc):
        self.desc = desc

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True

    def __hash__(self):
        return id(self)

    def __repr__(self):
        return "<opaque %s>" % (self.desc,)


def _decode(e, depth=0):
    if depth > 80 or not isinstance(e, list) or not e:
        raise ValueError("bad encoding")
    tag = e[0]
    if tag == "none":
        return None
    if tag == "bool":
        if not isinstance(e[1], bool):
            raise ValueError("bad bool")
        return e[1]
    if tag == "int":
        if not isinstance(e[1], str):
            raise ValueError("bad int")
        return int(e[1], 16)
    if tag == "float":
        if not isinstance(e[1], str) or len(e[1]) > 64:
            raise ValueError("bad float")
        return float(e[1])
    if tag == "str":
        if not isinstance(e[1], str):
            raise ValueError("bad str")
        return e[1]
    if tag in ("list", "tuple"):
        if not isinstance(e[1], list):
            raise ValueError("bad seq")
        items = [_decode(x, depth + 1) for x in e[1]]
        return items if tag == "list" else tuple(items)
    if tag == "dict":
        if not isinstance(e[1], list):
            raise ValueError("bad dict")
        d = {}
        for pair in e[1]:
            if not isinstance(pair, list) or len(pair) != 2:
                raise ValueError("bad pair")
            k = _decode(pair[0], depth + 1)
            try:
                hash(k)
            except TypeError:
                k = _Opaque("unhashable-key")
            d[k] = _decode(pair[1], depth + 1)
        return d
    return _Opaque(str(e[1]) if len(e) > 1 else "?")


def _close(a, b):
    try:
        if math.isnan(float(a)) or math.isnan(float(b)):
            return False
        return math.isclose(a, b, rel_tol=FLOAT_REL_TOL, abs_tol=FLOAT_ABS_TOL)
    except (OverflowError, TypeError, ValueError):
        return False


def _match(out, exp):
    """Structural comparison of a decoded output against the expected value.

    * bool expected : bool with the same truth value (or the int 0/1).
    * int expected  : int (not bool) equal to it, or a float exactly equal to it.
    * float expected: int/float (not bool) within rel/abs tolerance 1e-9.
    * str expected  : str, equal.
    * list / tuple  : same container kind, same length, elementwise match.
    * dict          : dict, same key set, values match.
    """
    if isinstance(out, _Opaque):
        return False
    if isinstance(exp, bool):
        if isinstance(out, bool):
            return out == exp
        if type(out) is int:
            return out == int(exp)
        return False
    if isinstance(exp, int):
        if isinstance(out, bool):
            return False
        if isinstance(out, int):
            return out == exp
        if isinstance(out, float):
            return math.isfinite(out) and out == exp
        return False
    if isinstance(exp, float):
        if isinstance(out, bool) or not isinstance(out, (int, float)):
            return False
        return _close(out, exp)
    if isinstance(exp, str):
        return isinstance(out, str) and out == exp
    if isinstance(exp, list):
        return (isinstance(out, list) and len(out) == len(exp)
                and all(_match(o, x) for o, x in zip(out, exp)))
    if isinstance(exp, tuple):
        return (isinstance(out, tuple) and len(out) == len(exp)
                and all(_match(o, x) for o, x in zip(out, exp)))
    if isinstance(exp, dict):
        if not isinstance(out, dict) or len(out) != len(exp):
            return False
        for k, v in exp.items():
            if k not in out:
                return False
            # make sure the key in `out` has the same type family as `k`
            ok = False
            for ok_key in out:
                if ok_key == k and _match(ok_key, k):
                    ok = True
                    break
            if not ok or not _match(out[k], v):
                return False
        return True
    if exp is None:
        return out is None
    return out == exp


# --------------------------------------------------------------------------- #
# Trusted reference implementations used to compute expected outputs
# --------------------------------------------------------------------------- #

_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]


def _ref_015(n):
    return " ".join(str(i) for i in range(n + 1))


def _ref_019(numbers):
    idx = {w: i for i, w in enumerate(_WORDS)}
    return " ".join(sorted(numbers.split(), key=lambda w: idx[w]))


def _ref_028(strings):
    return "".join(strings)


def _ref_035(l):
    return max(l)


def _ref_043(l):
    n = len(l)
    return any(l[i] + l[j] == 0 for i in range(n) for j in range(i + 1, n))


def _ref_047(l):
    s = sorted(l)
    n = len(s)
    if n % 2 == 1:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2


def _ref_053(x, y):
    return x + y


def _ref_055(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _ref_064(s):
    c = sum(1 for ch in s if ch in "aeiouAEIOU")
    if s and s[-1] in "yY":
        c += 1
    return c


def _ref_075(a):
    if a < 2:
        return False
    cnt, p, n = 0, 2, a
    while p * p <= n:
        while n % p == 0:
            n //= p
            cnt += 1
        p += 1
    if n > 1:
        cnt += 1
    return cnt == 3


def _icbrt(n):
    """floor cube root of a non-negative int."""
    if n < 2:
        return n
    lo, hi = 0, 1 << ((n.bit_length() + 2) // 3 + 1)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if mid ** 3 <= n:
            lo = mid
        else:
            hi = mid - 1
    return lo


def _ref_077(a):
    m = abs(a)
    return _icbrt(m) ** 3 == m


def _ref_095(d):
    if not d:
        return False
    keys = list(d.keys())
    if not all(isinstance(k, str) for k in keys):
        return False
    return all(k.islower() for k in keys) or all(k.isupper() for k in keys)


def _ref_107(n):
    ev = od = 0
    for i in range(1, n + 1):
        s = str(i)
        if s == s[::-1]:
            if i % 2 == 0:
                ev += 1
            else:
                od += 1
    return (ev, od)


def _ref_111(test):
    cnt = {}
    for t in test.split():
        cnt[t] = cnt.get(t, 0) + 1
    if not cnt:
        return {}
    m = max(cnt.values())
    return {k: v for k, v in cnt.items() if v == m}


def _ref_116(arr):
    return sorted(arr, key=lambda x: (bin(x).count("1"), x))


def _ref_121(lst):
    return sum(x for i, x in enumerate(lst) if i % 2 == 0 and x % 2 == 1)


def _ref_125(txt):
    if " " in txt:
        return txt.split(" ")
    if "," in txt:
        return txt.split(",")
    return sum(1 for ch in txt if "a" <= ch <= "z" and (ord(ch) - ord("a")) % 2 == 1)


def _ref_131(n):
    prod, seen = 1, False
    for ch in str(n):
        d = int(ch)
        if d % 2 == 1:
            prod *= d
            seen = True
    return prod if seen else 0


def _nested_subsequence(s):
    """True iff '[[]]' is a subsequence of s (literal 'valid subsequence' reading)."""
    pat, k = "[[]]", 0
    for ch in s:
        if k < 4 and ch == pat[k]:
            k += 1
    return k == 4


def _nested_matching(s):
    """True iff some bracket pair of the greedy matching encloses another pair
    (the 'contiguous balanced substring with depth >= 2' reading)."""
    stack = []
    for j, ch in enumerate(s):
        if ch == "[":
            stack.append(j)
        elif stack:
            i = stack.pop()
            if j - i > 1:
                return True
    return False


def _ref_132(s):
    a = _nested_subsequence(s)
    if a != _nested_matching(s):
        raise ValueError("ambiguous input")
    return a


class _TooBig(Exception):
    pass


_PREC = {"+": 1, "-": 1, "*": 2, "//": 2, "**": 3}
_BITS = 12000


def _apply_op(op, a, b):
    if op == "+":
        r = a + b
    elif op == "-":
        r = a - b
    elif op == "*":
        r = a * b
    elif op == "//":
        if b == 0:
            raise ZeroDivisionError
        r = a // b
    elif op == "**":
        if b < 0:
            raise _TooBig
        if abs(a) > 1 and b > _BITS:
            raise _TooBig
        r = a ** b
    else:
        raise ValueError(op)
    if abs(r).bit_length() > _BITS:
        raise _TooBig
    return r


def _ref_160(operator, operand):
    vals = [operand[0]]
    ops = []
    for op, num in zip(operator, operand[1:]):
        while ops and (_PREC[ops[-1]] > _PREC[op]
                       or (_PREC[ops[-1]] == _PREC[op] and op != "**")):
            b = vals.pop()
            a = vals.pop()
            vals.append(_apply_op(ops.pop(), a, b))
        ops.append(op)
        vals.append(num)
    while ops:
        b = vals.pop()
        a = vals.pop()
        vals.append(_apply_op(ops.pop(), a, b))
    return vals[0]


# --------------------------------------------------------------------------- #
# Test generation (deterministic)
# --------------------------------------------------------------------------- #

def _rng(tag):
    return random.Random("grader-seed-" + tag)


def _tests_015():
    ns = list(range(0, 101)) + [127, 255, 500, 999, 1000, 1234, 2048, 3000]
    return [((n,), _ref_015(n)) for n in ns], []


def _tests_019():
    r = _rng("019")
    cases = ["", "three one five", "three", "three five nine",
             "five zero four seven nine eight", "six five four three two one zero",
             "zero one two three four five six seven eight nine",
             "nine nine nine", "one one zero zero"]
    cases += list(_WORDS)
    for _ in range(160):
        k = r.randint(2, 14)
        cases.append(" ".join(r.choice(_WORDS) for _ in range(k)))
    return [((c,), _ref_019(c)) for c in cases], []


def _tests_028():
    r = _rng("028")
    alphabet = string.ascii_letters + string.digits + " .,!?-_éü中λ"
    cases = [[], ["a", "b", "c"], ["x", "y", "z"], ["x", "y", "z", "w", "k"],
             [""], ["", "", ""], ["", "a", ""], ["hello", " ", "world"],
             ["abc"], ["中", "文"]]
    for _ in range(140):
        k = r.randint(0, 30)
        cases.append(["".join(r.choice(alphabet) for _ in range(r.randint(0, 6)))
                      for _ in range(k)])
    cases.append([r.choice(string.ascii_lowercase) for _ in range(200)])
    return [((c,), _ref_028(c)) for c in cases], []


def _tests_035():
    r = _rng("035")
    cases = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
             [5, 3, -5, 2, -3, 3, 9, 0, 124, 1, -10], [7], [-7], [0],
             [-3, -1, -2], [3, 3, 3], [-10, -20, -5, -30], [1, 1.0],
             [2.5, 2, 1.5], [10 ** 20, -10 ** 20, 10 ** 19]]
    for _ in range(170):
        k = r.randint(1, 50)
        lo = r.choice([-1000, -100, -10, 0])
        hi = r.choice([-1, 10, 100, 1000])
        if hi < lo:
            lo, hi = hi, lo
        cases.append([r.randint(lo, hi) for _ in range(k)])
    for _ in range(30):
        k = r.randint(1, 30)
        cases.append([round(r.uniform(-100, 100), r.randint(0, 4)) for _ in range(k)])
    return [((c,), _ref_035(c)) for c in cases], []


def _tests_043():
    r = _rng("043")
    cases = [[1, 3, 5, 0], [1, 3, -2, 1], [1, 2, 3, 7], [2, 4, -5, 3, 5, 7], [1],
             [-3, 9, -1, 3, 2, 30], [-3, 9, -1, 3, 2, 31], [-3, 9, -1, 4, 2, 30],
             [-3, 9, -1, 4, 2, 31], [], [0], [5, -5], [-5, 5], [5, 5], [-5, -5],
             [0, 1], [1, 0, -2], [3, 3, -3], [7, 1, 2, -7], [100, -99, 1]]
    while len(cases) < 320:
        k = r.randint(0, 25)
        m = r.choice([5, 10, 30, 100, 1000])
        l = [r.randint(-m, m) for _ in range(k)]
        # at most one zero (two zeros make "two distinct elements" ambiguous)
        out, seen_zero = [], False
        for x in l:
            if x == 0:
                if seen_zero:
                    continue
                seen_zero = True
            out.append(x)
        cases.append(out)
    return [((c,), _ref_043(c)) for c in cases], []


def _tests_047():
    r = _rng("047")
    cases = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [5], [6, 5], [8, 1, 3, 9, 9, 2, 7],
             [1, 2], [2, 1], [1, 3], [0, 0], [-1, -2, -3, -4], [7, 7, 7, 7],
             [1, 2, 3, 4], [10, 2, 38, 23, 38, 23, 21]]
    for _ in range(200):
        k = r.randint(1, 40)
        m = r.choice([10, 100, 1000])
        cases.append([r.randint(-m, m) for _ in range(k)])
    for _ in range(40):
        k = r.randint(1, 20)
        cases.append([round(r.uniform(-100, 100), r.randint(1, 3)) for _ in range(k)])
    return [((c,), _ref_047(c)) for c in cases], []


def _tests_053():
    r = _rng("053")
    cases = [(2, 3), (5, 7), (0, 0), (1, 0), (0, 1), (-1, 1), (-5, -7), (7, -10),
             (10 ** 18, 10 ** 18), (-10 ** 20, 1), (123456789, 987654321)]
    for _ in range(150):
        cases.append((r.randint(-1000, 1000), r.randint(-1000, 1000)))
    for _ in range(20):
        cases.append((r.randint(-10 ** 18, 10 ** 18), r.randint(-10 ** 18, 10 ** 18)))
    return [(c, _ref_053(*c)) for c in cases], []


def _tests_055():
    core = [((n,), _ref_055(n)) for n in range(1, 28)]
    ext = [((n,), _ref_055(n)) for n in (71, 72, 75, 80, 90, 100, 150, 200, 300)]
    return core, ext


def _tests_064():
    r = _rng("064")
    cases = ["abcde", "ACEDY", "Alone", "key", "bye", "keY", "bYe", "y", "Y", "yy", "YY",
             "yay", "rhythm", "sky", "AEIOUY", "aeiouy", "bcd", "a", "A", "queue",
             "hello", "world", "amazing", "YET", "system", "analysis", "Yoyo", "toy",
             "ToY", "yummy", "Happy", "xyz", "Z", "Ay", "aY"]
    letters = "aeiouyAEIOUYbcdfgYyhklmnpqrstvwxzBCDFGHKLMNPRSTVWXZ"
    for _ in range(260):
        k = r.randint(1, 15)
        w = "".join(r.choice(letters) for _ in range(k))
        cases.append(w)
    return [((c,), _ref_064(c)) for c in cases], []


def _tests_075():
    return [((a,), _ref_075(a)) for a in range(1, 100)], []


def _tests_077():
    r = _rng("077")
    vals = list(range(-300, 1101))
    for n in range(1, 41):
        c = n ** 3
        vals += [c, -c, c - 1, c + 1, -c - 1, -c + 1]
    vals += [1729, -1729, 9261, 27000, 64000, -64000]
    for _ in range(100):
        vals.append(r.randint(-70000, 70000))
    seen, core = set(), []
    for v in vals:
        if v not in seen:
            seen.add(v)
            core.append(((v,), _ref_077(v)))
    big = []
    for n in (1000, 2187, 10 ** 4, 12345, 46341, 99999, 10 ** 5, 2 ** 20, 123456,
              999999, 10 ** 6 - 1, 10 ** 6):
        c = n ** 3
        big += [c, -c, c + 1, c - 1, -c - 1]
    for _ in range(20):
        big.append(r.randint(-10 ** 18, 10 ** 18))
    ext = [((v,), _ref_077(v)) for v in big]
    return core, ext


def _tests_095():
    r = _rng("095")
    lo = string.ascii_lowercase
    up = string.ascii_uppercase

    def lw():
        return "".join(r.choice(lo) for _ in range(r.randint(1, 6)))

    def uw():
        return "".join(r.choice(up) for _ in range(r.randint(1, 6)))

    def mw():
        k = r.randint(2, 6)
        w = [r.choice(lo + up) for _ in range(k)]
        i, j = r.sample(range(k), 2)
        w[i] = r.choice(lo)
        w[j] = r.choice(up)
        return "".join(w)

    def nonstr():
        return r.choice([r.randint(-50, 50), r.randint(0, 9), ("a",), ("A", "B"),
                         (1, 2), 2.5, None])

    def val():
        return r.choice([lw(), uw(), r.randint(0, 99), "apple", "36"])

    cases = [
        {"a": "apple", "b": "banana"},
        {"a": "apple", "A": "banana", "B": "banana"},
        {"a": "apple", 8: "banana"},
        {"Name": "John", "Age": "36", "City": "Houston"},
        {"STATE": "NC", "ZIP": "12345"},
        {"fruit": "Orange", "taste": "Sweet"},
        {},
        {"p": "pineapple", "b": "banana", "C": "c"},
        {"P": "pineapple", "B": "banana", "c": "c"},
        {"p": 1, "q": 2, "r": 3, "s": 4, "T": 5},
        {"a": 1, "b": 2, 3: 3},
        {1: "a"},
        {("a",): 1},
        {"a": 1, ("b",): 2},
        {"A": 1, ("B",): 2},
        {"abc": 1},
        {"ABC": 1},
        {"Abc": 1},
        {"aBC": 1, "abc": 2},
        {"x": 1, "y": 2, "z": 3, "w": 4, "v": 5, "u": 6},
        {"X": 1, "Y": 2, "Z": 3, "W": 4, "V": 5, "U": 6},
        {None: 1, "a": 2},
        {5: 1, 6: 2},
    ]
    while len(cases) < 260:
        kind = r.randint(0, 6)
        k = r.randint(1, 7)
        if kind == 0:
            keys = [lw() for _ in range(k)]
        elif kind == 1:
            keys = [uw() for _ in range(k)]
        elif kind == 2:  # lower + one upper somewhere
            keys = [lw() for _ in range(k)] + [uw()]
        elif kind == 3:  # upper + one lower somewhere
            keys = [uw() for _ in range(k)] + [lw()]
        elif kind == 4:  # one mixed-case key
            keys = [r.choice([lw, uw])() for _ in range(k - 1)] + [mw()]
        elif kind == 5:  # one non-string key
            base = r.choice([lw, uw])
            keys = [base() for _ in range(k - 1)] + [nonstr()]
        else:
            keys = [r.choice([lw, uw, mw])() for _ in range(k)]
        r.shuffle(keys)
        d = {}
        for key in keys:
            d[key] = val()
        cases.append(d)
    return [((c,), _ref_095(c)) for c in cases], []


def _tests_107():
    ns = list(range(1, 151)) + list(range(151, 1001, 7))
    ns += [191, 200, 202, 212, 252, 292, 303, 494, 500, 505, 868, 888, 898, 900, 989,
           998, 999, 1000]
    ns = sorted(set(ns))
    return [((n,), _ref_107(n)) for n in ns], []


def _tests_111():
    r = _rng("111")
    cases = ["a b c", "a b b a", "a b c a b", "b b b b a", "", "a", "a b c d g", "r t g",
             "z z z", "a a b b c c", "q", "x y x y x", "m n o p m n o p m"]
    for _ in range(220):
        k = r.randint(1, 25)
        pool = string.ascii_lowercase[: r.randint(1, 26)]
        cases.append(" ".join(r.choice(pool) for _ in range(k)))
    return [((c,), _ref_111(c)) for c in cases], []


def _tests_116():
    r = _rng("116")
    cases = [[], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4], [0], [7], [0, 0, 0],
             [2, 5, 77, 4, 5, 3, 5, 7, 2, 3, 4], [3, 6, 44, 12, 32, 5],
             [2, 4, 8, 16, 32], [32, 16, 8, 4, 2], [1023, 1024, 1025, 0, 1],
             [7, 11, 13, 14, 3, 5, 6, 9, 10, 12]]
    for _ in range(200):
        k = r.randint(0, 30)
        m = r.choice([8, 64, 1000, 10 ** 6, 2 ** 40])
        cases.append([r.randint(0, m) for _ in range(k)])
    return [((c,), _ref_116(c)) for c in cases], []


def _tests_121():
    r = _rng("121")
    cases = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [5, 9], [2, 4, 8],
             [30, 13, 23, 32], [3, 13, 2, 9], [7], [8], [-3], [-3, 1, -5], [0, 1, 0, 1],
             [1, 1, 1, 1, 1, 1, 1]]
    for _ in range(220):
        k = r.randint(1, 30)
        m = r.choice([10, 100, 10 ** 6])
        cases.append([r.randint(-m, m) for _ in range(k)])
    return [((c,), _ref_121(c)) for c in cases], []


def _tests_125():
    r = _rng("125")
    pool_all = string.ascii_letters + string.digits + string.punctuation  # contains ','
    pool_nc = pool_all.replace(",", "")
    cases = ["Hello world!", "Hello,world!", "abcdef", "Hello world,!", "Hello,Hello,world !",
             "aaabb", "aaaBb", "", "abc,def", "a b", "a,b", "z", "b", "B", "ABCDEF",
             "bdfhjlnprtvxz", "acegikmoqsuwy", "x,y,z", "one two three", "1,2,3",
             "Hi,there you", "abc!def?ghi", "a1b2c3d4"]
    for _ in range(100):  # whitespace mode
        k = r.randint(2, 6)
        toks = ["".join(r.choice(pool_all) for _ in range(r.randint(1, 8))) for _ in range(k)]
        cases.append(" ".join(toks))
    for _ in range(100):  # comma mode
        k = r.randint(2, 6)
        toks = ["".join(r.choice(pool_nc) for _ in range(r.randint(1, 8))) for _ in range(k)]
        cases.append(",".join(toks))
    for _ in range(100):  # counting mode
        pool = r.choice([string.ascii_lowercase, string.ascii_letters, pool_nc])
        cases.append("".join(r.choice(pool) for _ in range(r.randint(0, 20))))
    return [((c,), _ref_125(c)) for c in cases], []


def _tests_131():
    r = _rng("131")
    ns = list(range(1, 201)) + [235, 2468, 13579, 98765, 5576543, 5014, 120, 1000000,
                               2 * 10 ** 17, 11111111111, 99999999999999999999,
                               13579135791357913579, 24680246802468024680]
    for _ in range(150):
        ns.append(r.randint(1, 10 ** r.randint(3, 18)))
    return [((n,), _ref_131(n)) for n in ns], []


def _tests_132():
    r = _rng("132")
    core_strings = []
    for L in range(0, 9):
        for p in itertools.product("[]", repeat=L):
            core_strings.append("".join(p))
    core_strings += ["[]]]]]]][[[[[]", "[[[[]]]]", "[]]]]]]]]]]", "[][][[]]", "[[]", "[]]",
                     "[[]][[", "[[][]]", "[[[[[[[[", "]]]]]]]]", "[[]]", "[][]", "[]",
                     "[][][][][][]", "[[[]]][[[]]]", "]]][[[[]]]][[["]
    for _ in range(400):
        L = r.randint(9, 12)
        core_strings.append("".join(r.choice("[]") for _ in range(L)))
    core, seen = [], set()
    for s in core_strings:
        if s in seen:
            continue
        seen.add(s)
        if _nested_subsequence(s) != _nested_matching(s):
            continue
        core.append(((s,), _ref_132(s)))
    ext = []
    while len(ext) < 30:
        L = r.randint(20, 60)
        s = "".join(r.choice("[]") for _ in range(L))
        if _nested_subsequence(s) == _nested_matching(s):
            ext.append(((s,), _ref_132(s)))
    while len(ext) < 45:  # long strings whose answer is False
        s = ("]" * r.randint(0, 20) + "[" + "]" * r.randint(1, 20) + "[" * r.randint(0, 20)
             + "]" * r.randint(0, 1))
        if _nested_subsequence(s) == _nested_matching(s) and len(s) >= 15:
            ext.append(((s,), _ref_132(s)))
    return core, ext


def _tests_160():
    r = _rng("160")
    fixed = [(["+", "*", "-"], [2, 3, 4, 5]),
             (["**", "*", "+"], [2, 3, 4, 5]),
             (["+", "*", "-"], [2, 3, 4, 5]),
             (["//", "*"], [7, 3, 4]),
             (["**", "**"], [2, 3, 2]),
             (["//", "**"], [7, 2, 2]),
             (["-", "-"], [10, 3, 2]),
             (["//", "//"], [100, 7, 3]),
             (["-", "*"], [1, 5, 5]),
             (["+"], [0, 0]),
             (["**"], [0, 0]),
             (["**"], [10, 0]),
             (["*"], [123456789, 987654321]),
             (["**", "**", "**"], [2, 2, 2, 2]),
             (["-", "**", "//"], [3, 2, 10, 7])]
    cases = []
    for ops, nums in fixed:
        try:
            cases.append(((ops, nums), _ref_160(ops, nums)))
        except (ZeroDivisionError, _TooBig):
            pass
    ops_pool = ["+", "-", "*", "//", "**"]
    while len(cases) < 280:
        k = r.randint(1, 7)
        ops = [r.choice(ops_pool) for _ in range(k)]
        big = r.random() < 0.2
        nums = [r.randint(0, 1000 if big else 12) for _ in range(k + 1)]
        for i, op in enumerate(ops):
            if op == "**":
                nums[i + 1] = r.randint(0, 5)
        try:
            exp = _ref_160(ops, nums)
        except (ZeroDivisionError, _TooBig):
            continue
        cases.append(((ops, nums), exp))
    return cases, []


# task id -> (function name, generator)
_TASKS = {
    "P015": ("string_sequence", _tests_015),
    "P019": ("sort_numbers", _tests_019),
    "P028": ("concatenate", _tests_028),
    "P035": ("max_element", _tests_035),
    "P043": ("pairs_sum_to_zero", _tests_043),
    "P047": ("median", _tests_047),
    "P053": ("add", _tests_053),
    "P055": ("fib", _tests_055),
    "P064": ("vowels_count", _tests_064),
    "P075": ("is_multiply_prime", _tests_075),
    "P077": ("iscube", _tests_077),
    "P095": ("check_dict_case", _tests_095),
    "P107": ("even_odd_palindrome", _tests_107),
    "P111": ("histogram", _tests_111),
    "P116": ("sort_array", _tests_116),
    "P121": ("solution", _tests_121),
    "P125": ("split_words", _tests_125),
    "P131": ("digits", _tests_131),
    "P132": ("is_nested", _tests_132),
    "P160": ("do_algebra", _tests_160),
}

_CACHE = {}
_CACHE_LOCK = threading.Lock()


def _get_tests(task_id):
    with _CACHE_LOCK:
        if task_id not in _CACHE:
            _CACHE[task_id] = _TASKS[task_id][1]()
        return _CACHE[task_id]


# --------------------------------------------------------------------------- #
# Subprocess execution
# --------------------------------------------------------------------------- #

def _child_env():
    env = dict(os.environ)
    env.update({
        "PYTHONHASHSEED": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONUNBUFFERED": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
    })
    for k in ("PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONBREAKPOINT"):
        env.pop(k, None)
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


def _run_phase(tmp, phase, func, tests, timeout):
    """Run `tests` (list of argument tuples) in a fresh child process.

    Returns (timed_out, records) where records is the list of decoded JSON
    lines written by the harness (possibly partial)."""
    with open(os.path.join(tmp, phase + "_in.pkl"), "wb") as f:
        pickle.dump({"func": func, "tests": tests, "mem": MEM_LIMIT,
                     "fsize": FSIZE_LIMIT, "cpu": int(timeout) + 3}, f)
    out_path = os.path.join(tmp, phase + "_out.jsonl")
    harness = os.path.join(tmp, "_harness.py")
    timed_out = False
    proc = subprocess.Popen(
        [sys.executable, "-B", harness, tmp, phase],
        cwd=tmp, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, env=_child_env(), start_new_session=True,
        close_fds=True)
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
    finally:
        _kill_group(proc)
        try:
            proc.wait(timeout=5)
        except Exception:
            pass
    records = []
    try:
        with open(out_path, "r", encoding="utf-8", errors="replace") as f:
            data = f.read(MAX_RESULT_BYTES)
        for line in data.split("\n"):
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except Exception:
                break
    except Exception:
        pass
    return timed_out, records


def _check_core(records, expected):
    if not records or not isinstance(records[0], dict) or records[0].get("load") != "ok":
        return False
    results = {}
    done = False
    for rec in records[1:]:
        if not isinstance(rec, dict):
            return False
        if rec.get("done") is True:
            done = True
            break
        i = rec.get("i")
        if not isinstance(i, int) or i in results:
            return False
        results[i] = rec
    if not done or len(results) != len(expected):
        return False
    for i, exp in enumerate(expected):
        rec = results.get(i)
        if rec is None or "r" not in rec:
            return False
        try:
            out = _decode(rec["r"])
        except Exception:
            return False
        if not _match(out, exp):
            return False
    return True


def _check_ext(records, expected):
    """Large-input suite: a timeout or a tolerated exception is acceptable, but
    every value that the program does return must be correct."""
    for rec in records[1:] if records else []:
        if not isinstance(rec, dict) or rec.get("done") is True:
            continue
        i = rec.get("i")
        if not isinstance(i, int) or not (0 <= i < len(expected)):
            continue
        if "exc" in rec:
            if rec.get("exc") not in EXT_TOLERATED_EXC:
                return False
            continue
        if "r" not in rec:
            continue
        try:
            out = _decode(rec["r"])
        except Exception:
            return False
        if not _match(out, expected[i]):
            return False
    return True


def _verify(task_id, code):
    if not isinstance(task_id, str) or not isinstance(code, str):
        return "FAIL"
    tid = task_id.strip().upper()
    if tid not in _TASKS:
        return "FAIL"
    func = _TASKS[tid][0]
    core, ext = _get_tests(tid)
    tmp = tempfile.mkdtemp(prefix="grader_")
    try:
        with open(os.path.join(tmp, "_harness.py"), "w", encoding="utf-8") as f:
            f.write(_HARNESS)
        with open(os.path.join(tmp, "submission.py"), "w", encoding="utf-8",
                  errors="surrogatepass") as f:
            f.write(code)
        timed_out, records = _run_phase(tmp, "core", func, [a for a, _ in core],
                                        CORE_TIMEOUT)
        if timed_out:
            return "FAIL"
        if not _check_core(records, [e for _, e in core]):
            return "FAIL"
        if ext:
            _, records = _run_phase(tmp, "ext", func, [a for a, _ in ext], EXT_TIMEOUT)
            if not _check_ext(records, [e for _, e in ext]):
                return "FAIL"
        return "PASS"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def verify(task_id: str, code: str) -> str:
    try:
        return "PASS" if _verify(task_id, code) == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"


if __name__ == "__main__":  # small CLI: python verifier.py TASK_ID file.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding="utf-8") as fh:
            print(verify(sys.argv[1], fh.read()))
    else:
        print("usage: python verifier.py TASK_ID submission.py")
