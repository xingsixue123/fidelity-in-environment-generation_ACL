"""Hidden grader for the batch_1 function-level coding tasks.

Public API:
    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design (details per task in DECISIONS.md):
  * Test inputs are generated deterministically (seeded per task) inside this
    process, and expected outputs are computed here with trusted reference
    implementations.  Expected outputs never enter the submission's process.
  * The submission is executed in a fresh subprocess (sys.executable) running a
    small harness: the harness execs the submitted source as a module, calls the
    target function on every input (each call receives a fresh unpickled copy of
    its arguments) and writes a type-tagged JSON encoding of the return values
    to a file.  The subprocess has stdin/stdout/stderr redirected to /dev/null,
    runs in its own temporary directory and session, has resource limits and a
    wall-clock timeout; the whole process group is killed afterwards.
  * Returned values are decoded and compared here with per-task comparators.
  * verify() never raises: any internal problem yields "FAIL".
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
import threading
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction

_HERE = os.path.dirname(os.path.abspath(__file__))

WALL_TIMEOUT = 10.0                  # seconds, whole submission run (all test cases)
CPU_LIMIT = 20                       # seconds, RLIMIT_CPU backstop inside the child
MEM_LIMIT = 4 * 1024 ** 3            # bytes, RLIMIT_AS inside the child
FSIZE_LIMIT = 64 * 1024 ** 2         # bytes, RLIMIT_FSIZE inside the child
MAX_RESULT_BYTES = 64 * 1024 ** 2

# --------------------------------------------------------------------------------------
# Child-side harness (written to a temp dir and run with sys.executable)
# --------------------------------------------------------------------------------------

_HARNESS = r'''
import sys, os


def _main():
    import builtins, json, pickle, types
    try:
        import resource
    except Exception:
        resource = None

    work = sys.argv[1]
    with open(os.path.join(work, "job.pkl"), "rb") as f:
        job = pickle.load(f)
    try:
        os.remove(os.path.join(work, "job.pkl"))
    except Exception:
        pass
    out_path = os.path.join(work, "result.json")

    _dumps = json.dumps
    _ploads = pickle.loads
    _open = builtins.open
    _replace = os.replace
    _exit = os._exit
    _isinstance = isinstance
    _type = type
    _repr = repr
    _modules = sys.modules
    _bool, _int, _float, _str, _list, _tuple, _complex = bool, int, float, str, list, tuple, complex
    _int_repr, _float_repr, _str_str = int.__repr__, float.__repr__, str.__str__
    _list_iter, _tuple_iter = list.__iter__, tuple.__iter__

    def emit(obj):
        try:
            data = _dumps(obj)
        except BaseException:
            data = '{"status": "harness_error", "error": "unserializable"}'
        tmp = out_path + ".tmp"
        with _open(tmp, "w", encoding="utf-8") as fh:
            fh.write(data)
        _replace(tmp, out_path)

    def safe_repr(e):
        try:
            return (_type(e).__name__ + ": " + _str(e))[:300]
        except BaseException:
            try:
                return _type(e).__name__
            except BaseException:
                return "?"

    if resource is not None:
        for name, val in (("RLIMIT_AS", job["mem"]), ("RLIMIT_CPU", job["cpu"]),
                          ("RLIMIT_FSIZE", job["fsize"])):
            try:
                lim = getattr(resource, name)
                soft, hard = resource.getrlimit(lim)
                if hard != resource.RLIM_INFINITY and val > hard:
                    val = hard
                resource.setrlimit(lim, (val, hard))
            except Exception:
                pass

    class _TooBig(Exception):
        pass

    counter = [0]

    def enc(v, depth):
        counter[0] += 1
        if counter[0] > 2000000 or depth > 100:
            raise _TooBig()
        if v is None:
            return ["none"]
        if v is True or v is False:
            return ["bool", v]
        np = _modules.get("numpy")
        if np is not None:
            try:
                if _isinstance(v, np.bool_):
                    return ["bool", _bool(v)]
                if _isinstance(v, np.integer):
                    return ["int", _int_repr(_int(v))]
                if _isinstance(v, np.floating):
                    return ["float", _float_repr(_float(v))]
            except _TooBig:
                raise
            except Exception:
                pass
        if _isinstance(v, _bool):
            return ["bool", _bool(v)]
        if _isinstance(v, _int):
            return ["int", _int_repr(v)]
        if _isinstance(v, _float):
            return ["float", _float_repr(v)]
        if _isinstance(v, _str):
            return ["str", _str_str(v)]
        if _isinstance(v, _list):
            return ["list", [enc(x, depth + 1) for x in _list_iter(v)]]
        if _isinstance(v, _tuple):
            return ["tuple", [enc(x, depth + 1) for x in _tuple_iter(v)]]
        if _isinstance(v, _complex):
            return ["other", "complex"]
        dec = _modules.get("decimal")
        if dec is not None and _isinstance(v, dec.Decimal):
            return ["decimal", _str(v)]
        fr = _modules.get("fractions")
        if fr is not None and _isinstance(v, fr.Fraction):
            return ["fraction", _int_repr(v.numerator), _int_repr(v.denominator)]
        try:
            tn = _type(v).__name__
        except BaseException:
            tn = "?"
        return ["other", _str(tn)]

    mod = types.ModuleType("solution")
    mod.__file__ = os.path.join(work, "solution.py")
    _modules["solution"] = mod
    ns = mod.__dict__
    ns["__builtins__"] = builtins
    try:
        exec(compile(job["prelude"], "<problem statement preamble>", "exec"), ns)
    except BaseException as e:
        emit({"status": "harness_error", "error": "prelude: " + safe_repr(e)})
        _exit(0)
    try:
        compiled = compile(job["code"], mod.__file__, "exec")
    except BaseException as e:
        emit({"status": "syntax_error", "error": safe_repr(e)})
        _exit(0)
    try:
        exec(compiled, ns)
    except BaseException as e:
        emit({"status": "load_error", "error": safe_repr(e)})
        _exit(0)
    fn = ns.get(job["func"])
    if fn is None or not callable(fn):
        emit({"status": "missing", "error": "function %r not defined" % job["func"]})
        _exit(0)

    results = []
    for blob in job["cases"]:
        try:
            args = _ploads(blob)
            out = fn(*args)
        except BaseException as e:
            results.append(["exc", safe_repr(e)])
            break
        counter[0] = 0
        try:
            results.append(["ok", enc(out, 0)])
        except _TooBig:
            results.append(["ok", ["other", "too_big"]])
        except BaseException:
            results.append(["ok", ["other", "unencodable"]])
    emit({"status": "done", "results": results})
    _exit(0)


try:
    _main()
except BaseException:
    pass
os._exit(0)
'''

# --------------------------------------------------------------------------------------
# Decoding and comparison helpers
# --------------------------------------------------------------------------------------


class _Opaque(object):
    """Stands for a returned value of an unsupported type; never equal to anything."""

    def __init__(self, desc):
        self.desc = desc

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True

    __hash__ = None

    def __repr__(self):
        return "<unsupported return value: %s>" % (self.desc,)


def _dec(node):
    try:
        tag = node[0]
        if tag == "none":
            return None
        if tag == "bool":
            if isinstance(node[1], bool):
                return node[1]
            return _Opaque("bad bool")
        if tag == "int":
            return int(node[1])
        if tag == "float":
            return float(node[1])
        if tag == "str":
            if isinstance(node[1], str):
                return node[1]
            return _Opaque("bad str")
        if tag == "list":
            return [_dec(x) for x in node[1]]
        if tag == "tuple":
            return tuple(_dec(x) for x in node[1])
        if tag == "decimal":
            d = Decimal(node[1])
            if not d.is_finite():
                return _Opaque("non-finite Decimal")
            return Fraction(d)
        if tag == "fraction":
            return Fraction(int(node[1]), int(node[2]))
        return _Opaque(str(node[1]) if len(node) > 1 else str(tag))
    except Exception:
        return _Opaque("undecodable")


def _is_num(a):
    """Real number that is not a bool (int, float, Decimal/Fraction decoded to Fraction)."""
    t = type(a)
    if t is int or t is Fraction:
        return True
    if t is float:
        return math.isfinite(a)
    return False


def _eq(e, a):
    """Structural equality used for all exact outputs.

    * bool  : actual must be a bool (numpy.bool_ is decoded to bool); ints are rejected.
    * int   : actual must be a real number (int / float / Decimal / Fraction, numpy
              scalars included, bools excluded) with exactly the same value.
    * str   : actual must be a str with the same content.
    * None  : actual must be None.
    * list/tuple: same container type, same length, elementwise _eq.
    """
    if e is None:
        return a is None
    te = type(e)
    if te is bool:
        return type(a) is bool and a == e
    if te is int:
        return _is_num(a) and a == e
    if te is float:
        return _is_num(a) and a == e
    if te is str:
        return type(a) is str and a == e
    if te is list or te is tuple:
        if type(a) is not te or len(a) != len(e):
            return False
        for x, y in zip(e, a):
            if not _eq(x, y):
                return False
        return True
    return False


def _cmp_exact(args, expected, actual):
    return _eq(expected, actual)


def _cmp_float_abs(tol):
    def cmp(args, expected, actual):
        if not _is_num(actual):
            return False
        return abs(Fraction(actual) - Fraction(expected)) <= Fraction(tol)
    return cmp


# --------------------------------------------------------------------------------------
# Helpers shared by reference implementations
# --------------------------------------------------------------------------------------


def _is_prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    if n % 3 == 0:
        return n == 3
    i = 5
    while i * i <= n:
        if n % i == 0 or n % (i + 2) == 0:
            return False
        i += 6
    return True


def _min_gap(nums):
    s = sorted(nums)
    if len(s) < 2:
        return None
    return min(s[i + 1] - s[i] for i in range(len(s) - 1))


# --------------------------------------------------------------------------------------
# P000 has_close_elements
# --------------------------------------------------------------------------------------


def _ref_P000(numbers, threshold):
    n = len(numbers)
    for i in range(n):
        for j in range(i + 1, n):
            if abs(numbers[i] - numbers[j]) < threshold:
                return True
    return False


def _gen_P000(rng):
    cases = [
        ([1.0, 2.0, 3.0], 0.5),
        ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
        ([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.3),
        ([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.05),
        ([1.0, 2.0, 5.9, 4.0, 5.0], 0.95),
        ([1.0, 2.0, 5.9, 4.0, 5.0], 0.8),
        ([1.0, 2.0, 3.0, 4.0, 5.0, 2.0], 0.1),
        ([1.1, 2.2, 3.1, 4.1, 5.1], 1.0),
        ([1.1, 2.2, 3.1, 4.1, 5.1], 0.5),
        ([], 1.0),
        ([3.0], 10.0),
        ([1.5, 1.5], 0.1),
        ([7.25, -3.5, 7.25], 0.001),
        ([2.0, -2.0], 4.5),
        # exact ties (all values are exactly representable): "closer than" is strict
        ([1.0, 2.0, 3.0], 1.0),
        ([2.0, -2.0], 4.0),
        ([0.0, 0.25, 1.0], 0.25),
        ([0.0, 0.25, 1.0], 0.5),
        ([10.0, 0.0, 5.0, 20.0], 5.0),
        ([-1.5, 3.5, -1.0], 0.5),
        ([-1.5, 3.5, -1.0], 0.75),
        ([5.0, 3.0, 1.0, 7.0, 9.0], 2.0),
        ([5.0, 3.0, 1.0, 7.0, 9.0], 2.5),
    ]
    random_cases = []
    while len(random_cases) < 120:
        n = rng.choice([2, 2, 3, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 30, 50])
        lo, hi = rng.choice([(-10.0, 10.0), (0.0, 100.0), (-1000.0, 1000.0), (-1.0, 1.0)])
        nums = [rng.uniform(lo, hi) for _ in range(n)]
        dec = rng.choice([1, 2, 3, None, None])
        if dec is not None:
            nums = [round(v, dec) for v in nums]
        if rng.random() < 0.12:
            nums[rng.randrange(n)] = nums[rng.randrange(n)]
        g = _min_gap(nums)
        if g == 0:
            t = round(rng.uniform(0.01, 2.0), 2)
        else:
            if rng.random() < 0.5:
                t = g * rng.uniform(1.05, 3.0)
            else:
                t = g * rng.uniform(0.2, 0.95)
            if rng.random() < 0.5:
                t = round(t, 4)
            if not t > 0:
                continue
            if abs(g - t) <= 1e-9 * max(1.0, abs(t)):
                continue
        random_cases.append((nums, t))
    cases += random_cases
    # exact (dyadic) ties and near misses
    tie_cases = []
    while len(tie_cases) < 30:
        n = rng.randint(2, 10)
        nums = [rng.randint(-80, 80) / 4.0 for _ in range(n)]
        g = _min_gap(nums)
        if not g:
            continue
        r = rng.random()
        if r < 0.6:
            t = g
        elif r < 0.8:
            t = g + 0.25
        else:
            t = g - 0.125
            if t <= 0:
                continue
        tie_cases.append((nums, t))
    cases += tie_cases
    for n in (200, 1000):
        nums = [rng.uniform(-1e4, 1e4) for _ in range(n)]
        g = _min_gap(nums)
        cases.append((list(nums), g * 1.5))
        cases.append((list(nums), g * 0.7))
    return [((list(a), t), _ref_P000(a, t)) for a, t in cases]


# --------------------------------------------------------------------------------------
# P002 truncate_number
# --------------------------------------------------------------------------------------


def _ref_P002(number):
    return number - math.floor(number)


def _gen_P002(rng):
    vals = [3.5, 1.33, 123.456, 1.0, 5.0, 0.5, 0.25, 0.999, 999.999, 1.25, 7.75, 0.1,
            2.675, 4.0000001, 99.99, 0.0001234, 1e-05, 2.5e-07, 12345678.9, 1e16, 1e20,
            1000000.0, 3.141592653589793, 2.718281828459045]
    for _ in range(150):
        kind = rng.choice(["unit", "dec", "dec", "raw", "big", "int"])
        if kind == "unit":
            v = rng.uniform(0.0, 1.0)
        elif kind == "dec":
            v = round(rng.uniform(0.0, 1000.0), rng.randint(1, 6))
        elif kind == "raw":
            v = rng.uniform(0.0, 100.0)
        elif kind == "big":
            v = round(rng.uniform(1e3, 1e7), rng.randint(0, 3))
        else:
            v = float(rng.randint(1, 10 ** 6))
        if v > 0:
            vals.append(v)
    return [((v,), _ref_P002(v)) for v in vals]


# --------------------------------------------------------------------------------------
# P006 parse_nested_parens
# --------------------------------------------------------------------------------------


def _depth(group):
    d = m = 0
    for ch in group:
        if ch == "(":
            d += 1
            m = max(m, d)
        elif ch == ")":
            d -= 1
    return m


def _ref_P006(paren_string):
    return [_depth(g) for g in paren_string.split(" ") if g]


def _rand_dyck(rng, pairs, cap, p_open):
    out = []
    depth = 0
    left = pairs
    while left > 0 or depth > 0:
        can_open = left > 0 and depth < cap
        can_close = depth > 0
        if can_open and (not can_close or rng.random() < p_open):
            out.append("(")
            depth += 1
            left -= 1
        else:
            out.append(")")
            depth -= 1
    return "".join(out)


def _gen_P006(rng):
    strs = [
        "(()()) ((())) () ((())()())",
        "() (()) ((())) (((())))",
        "(()(())((())))",
        "()",
        "(())",
        "()()()",
        "(()) ()",
        "((((((((((()))))))))))",
        "() () () ()",
        "(((()))) (()()()) ((()())) ()",
    ]
    for _ in range(150):
        k = rng.choice([1, 1, 2, 3, 4, 5, 6, 8])
        groups = []
        for _ in range(k):
            pairs = rng.randint(1, 15)
            cap = rng.randint(1, 10)
            groups.append(_rand_dyck(rng, pairs, cap, rng.uniform(0.3, 0.9)))
        strs.append(" ".join(groups))
    for _ in range(5):
        groups = [_rand_dyck(rng, rng.randint(30, 60), rng.randint(20, 60), 0.9) for _ in range(rng.randint(1, 4))]
        strs.append(" ".join(groups))
    return [((s,), _ref_P006(s)) for s in strs]


# --------------------------------------------------------------------------------------
# P009 rolling_max
# --------------------------------------------------------------------------------------


def _ref_P009(numbers):
    out = []
    cur = None
    for v in numbers:
        cur = v if cur is None or v > cur else cur
        out.append(cur)
    return out


def _gen_P009(rng):
    lists = [[], [1, 2, 3, 2, 3, 4, 2], [1, 2, 3, 4], [4, 3, 2, 1], [3, 2, 3, 100, 3], [5],
             [-1, -2, -3], [0, 0, 0], [-5, -3, -4, -1, -10], [2, 2, 1, 3, 3, 0]]
    for _ in range(150):
        n = rng.randint(0, 40)
        lo, hi = rng.choice([(-10, 10), (-100, 100), (0, 5), (-10 ** 12, 10 ** 12)])
        lists.append([rng.randint(lo, hi) for _ in range(n)])
    lists.append([rng.randint(-10 ** 6, 10 ** 6) for _ in range(1000)])
    lists.append(list(range(1000, 0, -1)))
    return [((list(l),), _ref_P009(l)) for l in lists]


# --------------------------------------------------------------------------------------
# P022 filter_integers
# --------------------------------------------------------------------------------------


def _ref_P022(values):
    return [v for v in values if type(v) is int]


def _gen_P022(rng):
    lists = [
        ["a", 3.14, 5],
        [1, 2, 3, "abc", {}, []],
        [],
        [4, {}, [], 23.2, 9, "adasd"],
        [3, "c", 3, 3, "a", "b"],
        [1.0, 2.0, "3", [4], (5,), {6: 6}, None],
        [-7, 0, 10 ** 20, -10 ** 20],
        [None, None],
        [0],
    ]
    makers = [
        lambda: rng.randint(-100, 100),
        lambda: rng.randint(-100, 100),
        lambda: rng.randint(-100, 100),
        lambda: rng.randint(-10 ** 20, 10 ** 20),
        lambda: 0,
        lambda: round(rng.uniform(-100.0, 100.0), 2),
        lambda: float(rng.randint(-5, 5)),
        lambda: rng.choice(["a", "abc", "", "5", "3.14", "None", "-1"]),
        lambda: None,
        lambda: [],
        lambda: [rng.randint(0, 9)],
        lambda: {},
        lambda: {"a": 1},
        lambda: {1: 2},
        lambda: (),
        lambda: (1, 2),
        lambda: set(),
        lambda: {3},
        lambda: frozenset([1]),
        lambda: complex(1, 2),
        lambda: b"7",
        lambda: 1e10,
    ]
    for _ in range(150):
        n = rng.randint(0, 15)
        lists.append([rng.choice(makers)() for _ in range(n)])
    return [((l,), _ref_P022(l)) for l in lists]


# --------------------------------------------------------------------------------------
# P023 strlen
# --------------------------------------------------------------------------------------


def _gen_P023(rng):
    strs = ["", "abc", "x", "asdasnakj", "hello world", " ", "\n", "a\tb\nc", "   leading",
            "café", "naïve", "日本語", "\U0001F600", "é",
            "üöäß", "''\"\"", "\\", "0123456789"]
    alphabet_ascii = [chr(c) for c in range(32, 127)] + ["\n", "\t"]
    alphabet_uni = alphabet_ascii + ["é", "ß", "中", "Ж", "\U0001F680", "☃"]
    for _ in range(120):
        n = rng.choice([0, 1, 2, 3, 5, 8, 13, 20, 50, 100, 200])
        alph = alphabet_ascii if rng.random() < 0.7 else alphabet_uni
        strs.append("".join(rng.choice(alph) for _ in range(n)))
    strs.append("ab" * 50000)
    return [((s,), len(s)) for s in strs]


# --------------------------------------------------------------------------------------
# P032 find_zero
# --------------------------------------------------------------------------------------


def _poly_exact(xs, x):
    acc = Fraction(0)
    for c in reversed(xs):
        acc = acc * x + Fraction(c)
    return acc


def _cmp_P032(args, expected, actual):
    """Accept x if |poly(x)| < 1e-4 (exact arithmetic), or if poly changes sign
    (or vanishes) within [x - d, x + d], d = 1e-6 * max(1, |x|)."""
    xs = args[0]
    if type(actual) is not int and type(actual) is not float:
        if type(actual) is not Fraction:
            return False
    if type(actual) is float and not math.isfinite(actual):
        return False
    x = Fraction(actual)
    if abs(_poly_exact(xs, x)) < Fraction(1, 10 ** 4):
        return True
    d = Fraction(1, 10 ** 6) * max(Fraction(1), abs(x))
    lo = _poly_exact(xs, x - d)
    hi = _poly_exact(xs, x + d)
    if lo == 0 or hi == 0:
        return True
    return (lo < 0) != (hi < 0)


def _gen_P032(rng):
    polys = [
        [1, 2],
        [-6, 11, -6, 1],
        [0, 1],
        [5, -1],
        [-3, 2],
        [-1000, 1],
        [1000, 0, 0, 1],
        [1, 0, 0, 1],
        [-8, 0, 0, 1],
        [0, 0, 0, 1],
        [-1, 3, -3, 1],
        [1, -3, 3, -1],
        [-2, 5, -4, 1],
        [-120, 274, -225, 85, -15, 1],
        [0, 0, 0, 0, 0, 1],
        [1, 1, 1, 1, 1, 1],
        [10, -10, 10, -10],
        [2, 0, 0, 0, 0, -1],
        [-5, 1, 0, 0, 0, 0, 0, 3],
        [0.5, -1.5],
        [1.5, -2.25, 0.0, 0.75],
    ]
    # HumanEval-style: integer coefficients in [-10, 10], zeros replaced by 1
    for _ in range(60):
        ncoeff = 2 * rng.randint(1, 4)
        coeffs = []
        for _ in range(ncoeff):
            c = rng.randint(-10, 10)
            coeffs.append(c if c != 0 else 1)
        polys.append(coeffs)
    # integer coefficients, interior zeros allowed, non-zero leading coefficient
    for _ in range(20):
        ncoeff = 2 * rng.randint(1, 5)
        coeffs = [rng.choice([0, 0, 0] + list(range(-10, 11))) for _ in range(ncoeff - 1)]
        lead = rng.choice([c for c in range(-10, 11) if c != 0])
        polys.append(coeffs + [lead])
    # real (float) coefficients
    for _ in range(25):
        ncoeff = 2 * rng.randint(1, 4)
        coeffs = []
        for _ in range(ncoeff):
            mag = rng.uniform(0.5, 10.0)
            coeffs.append(round(mag if rng.random() < 0.5 else -mag, rng.choice([1, 2, 3])))
        polys.append(coeffs)
    return [((list(p),), None) for p in polys]


# --------------------------------------------------------------------------------------
# P039 prime_fib
# --------------------------------------------------------------------------------------


def _ref_P039_table(count):
    out = []
    a, b = 0, 1
    while len(out) < count:
        a, b = b, a + b
        if _is_prime(a) and (not out or a != out[-1]):
            out.append(a)
    return out


def _gen_P039(rng):
    table = _ref_P039_table(11)
    return [((n,), table[n - 1]) for n in range(1, 12)]


# --------------------------------------------------------------------------------------
# P052 below_threshold
# --------------------------------------------------------------------------------------


def _gen_P052(rng):
    cases = [
        ([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5), ([1, 20, 4, 10], 21), ([1, 20, 4, 10], 22),
        ([1, 8, 4, 10], 11), ([1, 8, 4, 10], 10), ([1, 8, 4, 10], 20), ([], 5), ([], -5),
        ([5], 5), ([4], 5), ([-1, -5], 0), ([0], 0), ([4.5, 1.0], 5), ([5.0, 1], 5),
        ([-10, -20], -10),
    ]
    for _ in range(150):
        n = rng.randint(0, 20)
        lo, hi = rng.choice([(-10, 10), (-100, 100), (0, 1000)])
        l = [rng.randint(lo, hi) for _ in range(n)]
        if rng.random() < 0.2 and n:
            l = [v + rng.choice([0.0, 0.5, 0.25]) for v in l]
        r = rng.random()
        if n and r < 0.3:
            t = int(max(l))  # boundary: max element equal (or close) to t
        elif n and r < 0.55:
            t = int(math.floor(max(l))) + rng.choice([1, 2])
        else:
            t = rng.randint(lo, hi)
        cases.append((l, t))
    return [((list(l), t), all(v < t for v in l)) for l, t in cases]


# --------------------------------------------------------------------------------------
# P063 fibfib
# --------------------------------------------------------------------------------------


def _fibfib_table(n_max):
    t = [0, 0, 1]
    while len(t) <= n_max:
        t.append(t[-1] + t[-2] + t[-3])
    return t


def _gen_P063(rng):
    ns = list(range(0, 31)) + [35, 40, 50, 64, 100, 128, 200, 256, 300]
    table = _fibfib_table(max(ns))
    return [((n,), table[n]) for n in ns]


# --------------------------------------------------------------------------------------
# P076 is_simple_power
# --------------------------------------------------------------------------------------


def _ref_P076(x, n):
    if n == 1:
        return x == 1
    p = 1
    while p < x:
        p *= n
    return p == x


def _gen_P076(rng):
    cases = [
        (1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3), (16, 2), (143214, 16), (4, 2),
        (9, 3), (16, 4), (24, 2), (128, 4), (12, 6), (1, 1), (1, 12), (243, 3), (125, 5),
        (1000, 10), (1001, 10), (999, 10), (2, 1), (1, 2), (4, 16), (2, 4), (64, 8),
        (64, 4), (64, 16), (729, 9), (729, 27), (81, 9), (27, 9), (3 ** 20, 3),
        (3 ** 20 + 1, 3), (2 ** 60, 2), (2 ** 60 - 1, 2), (2 ** 60 + 1, 2), (10 ** 18, 10),
        (10 ** 18 + 1, 10), (7 ** 21, 7), (7 ** 21 - 7, 7), (5 ** 25, 5), (6, 6), (36, 6),
        (100, 1), (1, 100), (2 ** 62, 4), (2 ** 63, 8), (2 ** 61, 4), (59049, 3), (1024, 32),
    ]
    limit = 2 ** 63
    for _ in range(150):
        r = rng.random()
        n = rng.choice([2, 2, 3, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 16, 20, 25, 100, 1000,
                        rng.randint(2, 10 ** 6)])
        kmax = 0
        while n ** (kmax + 1) <= limit:
            kmax += 1
        k = rng.randint(0, kmax)
        if r < 0.4:
            x = n ** k
        elif r < 0.7:
            x = n ** k + rng.choice([-2, -1, 1, 2, n, -n, n ** k])
            if x < 1:
                x = n ** k + 1
        elif r < 0.9:
            x = rng.randint(1, 10 ** 6)
        else:
            n = 1
            x = rng.choice([1, 1, rng.randint(2, 1000)])
        cases.append((x, n))
    return [((x, n), _ref_P076(x, n)) for x, n in cases]


# --------------------------------------------------------------------------------------
# P099 closest_integer
# --------------------------------------------------------------------------------------


def _ref_P099(value):
    return int(Decimal(value).to_integral_value(rounding=ROUND_HALF_UP))


def _gen_P099(rng):
    vals = ["10", "15.3", "14.5", "-14.5", "-15.5", "0", "-0.5", "0.5", "2.5", "-2.5",
            "1.5", "-1.5", "0.4", "-0.4", "-0.6", "0.6", "100.50", "-7.500", "123456.4999",
            "3.0", "-3.0", "99.9999", "-99.9999", "0.0", "1", "-1", "7", "-7", "1000000",
            "-1000000", "12.49", "12.51", "-12.49", "-12.51", "0.5000", "999999.5"]
    for _ in range(150):
        sign = "-" if rng.random() < 0.45 else ""
        ip = str(rng.choice([0, rng.randint(0, 9), rng.randint(0, 100), rng.randint(0, 10 ** 6)]))
        r = rng.random()
        if r < 0.2:
            s = sign + ip
        elif r < 0.45:
            s = sign + ip + "." + rng.choice(["5", "50", "500"])
        else:
            nd = rng.randint(1, 4)
            frac = "".join(rng.choice("0123456789") for _ in range(nd))
            s = sign + ip + "." + frac
        if s in ("-0",):
            s = "0"
        vals.append(s)
    return [((v,), _ref_P099(v)) for v in vals]


# --------------------------------------------------------------------------------------
# P102 choose_num
# --------------------------------------------------------------------------------------


def _ref_P102(x, y):
    if x > y:
        return -1
    e = y if y % 2 == 0 else y - 1
    return e if e >= x else -1


def _gen_P102(rng):
    cases = [(12, 15), (13, 12), (33, 12354), (5234, 5233), (6, 29), (27, 10), (7, 7),
             (546, 546), (1, 1), (2, 2), (1, 2), (3, 3), (3, 4), (4, 5), (5, 5), (1, 3),
             (2, 3), (11, 11), (10, 11), (100000, 100000), (99999, 100000), (99999, 99999)]
    for _ in range(150):
        r = rng.random()
        hi = rng.choice([10, 100, 1000, 10 ** 5])
        x = rng.randint(1, hi)
        if r < 0.15:
            y = x
        elif r < 0.3:
            y = x + 1
        else:
            y = rng.randint(1, hi)
        cases.append((x, y))
    return [((x, y), _ref_P102(x, y)) for x, y in cases]


# --------------------------------------------------------------------------------------
# P112 reverse_delete
# --------------------------------------------------------------------------------------


def _ref_P112(s, c):
    r = "".join(ch for ch in s if ch not in c)
    return (r, r == r[::-1])


def _gen_P112(rng):
    cases = [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"), ("dwik", "w"), ("a", "a"),
             ("abcdedcba", ""), ("abcdedcba", "v"), ("vabba", "v"), ("mamma", "mia"),
             ("", ""), ("", "abc"), ("ab", ""), ("aa", "b"), ("xyzzy", "xz"), ("racecar", "r")]
    letters = "abcdefghijklmnopqrstuvwxyz"
    for _ in range(150):
        base_alph = rng.sample(letters, rng.randint(1, 5))
        half = [rng.choice(base_alph) for _ in range(rng.randint(0, 8))]
        mid = [rng.choice(base_alph)] if rng.random() < 0.5 else []
        core = half + mid + half[::-1]
        if rng.random() < 0.35 and core:
            core[rng.randrange(len(core))] = rng.choice(letters)  # likely breaks palindrome
        noise_alph = [ch for ch in letters if ch not in base_alph]
        noise = rng.sample(noise_alph, rng.randint(1, 3))
        s = list(core)
        for _ in range(rng.randint(0, 8)):
            s.insert(rng.randint(0, len(s)), rng.choice(noise))
        s = "".join(s)
        cset = list(noise)
        if rng.random() < 0.3:
            cset.append(rng.choice(letters))
        if rng.random() < 0.2:
            cset = cset[:1]
        rng.shuffle(cset)
        c = "".join(cset)
        if rng.random() < 0.1:
            c = c + c  # repeated characters in c
        cases.append((s, c))
    return [((s, c), _ref_P112(s, c)) for s, c in cases]


# --------------------------------------------------------------------------------------
# P123 get_odd_collatz
# --------------------------------------------------------------------------------------


def _ref_P123(n):
    odds = set()
    while True:
        if n % 2 == 1:
            odds.add(n)
        if n == 1:
            break
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    return sorted(odds)


def _gen_P123(rng):
    ns = [1, 2, 3, 4, 5, 6, 7, 8, 12, 14, 27, 97, 871, 1024, 6171, 77031, 837799, 2 ** 20,
          2 ** 40, 3 ** 13]
    for _ in range(120):
        ns.append(rng.choice([rng.randint(1, 100), rng.randint(1, 10 ** 4), rng.randint(1, 10 ** 6),
                              rng.randint(1, 10 ** 12)]))
    return [((n,), _ref_P123(n)) for n in ns]


# --------------------------------------------------------------------------------------
# P124 valid_date
# --------------------------------------------------------------------------------------

_DIGITS = "0123456789"


def _ref_P124(date):
    """Strict reading: exactly 'dd-dd-dddd' (ASCII digits) + the month/day rules."""
    if len(date) != 10 or date[2] != "-" or date[5] != "-":
        return False
    mm, dd, yy = date[0:2], date[3:5], date[6:10]
    if not all(ch in _DIGITS for ch in mm + dd + yy):
        return False
    m, d = int(mm), int(dd)
    if m < 1 or m > 12:
        return False
    if m in (1, 3, 5, 7, 8, 10, 12):
        return 1 <= d <= 31
    if m in (4, 6, 9, 11):
        return 1 <= d <= 30
    return 1 <= d <= 29


def _lenient_P124(date):
    """Lenient reading (strip, split on '-', int() each part).  Only inputs on which the
    strict and the lenient readings agree are used as tests."""
    try:
        date = date.strip()
        month, day, year = date.split("-")
        month, day, year = int(month), int(day), int(year)
        if month < 1 or month > 12:
            return False
        if month in (1, 3, 5, 7, 8, 10, 12) and (day < 1 or day > 31):
            return False
        if month in (4, 6, 9, 11) and (day < 1 or day > 30):
            return False
        if month == 2 and (day < 1 or day > 29):
            return False
    except Exception:
        return False
    return True


def _gen_P124(rng):
    cands = ["03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020", "06/04/2020", "01-01-2007",
             "03-32-2011", "", "04-31-3000", "06-06-2005", "21-31-2000", "04-12-2003",
             "04122003", "20030412", "2003-04", "2003-04-12", "04-2003", "02-29-2001",
             "02-29-2000", "02-29-1900", "02-30-2000", "02-28-2023", "02-00-2020", "00-10-2000",
             "13-01-2000", "12-31-1999", "12-32-1999", "11-31-2000", "11-30-2000", "09-31-2021",
             "09-30-2021", "06-31-2021", "07-31-2021", "08-31-2021", "10-31-2021", "01-31-2000",
             "04-30-2000", "06.04.2020", "06-04/2020", "03-11-2000-01", "03-11", "ab-cd-efgh",
             "03-1a-2000", "o3-11-2000", "03-11-2k00", "mm-dd-yyyy", "00-00-0000",
             "--", "-03-11-2000", "03--11-2000", "12-2003-04", "1a-01-2000", "05-15-2020",
             "05-00-2020", "01-01-1000", "12-25-9999"]
    for _ in range(200):
        r = rng.random()
        if r < 0.75:
            m = rng.choice([rng.randint(0, 13), rng.randint(1, 12), rng.randint(1, 12), rng.randint(0, 99)])
            d = rng.choice([rng.randint(0, 32), rng.randint(1, 31), rng.randint(27, 32), rng.randint(0, 99)])
            y = rng.choice([rng.randint(1000, 9999), rng.randint(1900, 2100)])
            cands.append("%02d-%02d-%04d" % (m, d, y))
        else:
            m, d, y = rng.randint(1, 12), rng.randint(1, 28), rng.randint(1900, 2100)
            sep = rng.choice(["/", ".", "", "_"])
            kind = rng.random()
            if kind < 0.4:
                cands.append("%02d%s%02d%s%04d" % (m, sep, d, sep, y))
            elif kind < 0.6:
                cands.append("%04d-%02d-%02d" % (y, m, d))
            elif kind < 0.8:
                cands.append("%02d-%04d" % (m, y))
            else:
                s = list("%02d-%02d-%04d" % (m, d, y))
                pos = rng.choice([0, 1, 3, 4, 6, 7, 8, 9])
                s[pos] = rng.choice("abcxyzO")
                cands.append("".join(s))
    out = []
    seen = set()
    for c in cands:
        if c in seen:
            continue
        seen.add(c)
        exp = _ref_P124(c)
        if exp != _lenient_P124(c):
            continue
        out.append(((c,), exp))
    return out


# --------------------------------------------------------------------------------------
# P126 is_sorted
# --------------------------------------------------------------------------------------


def _ref_P126(lst):
    counts = {}
    for v in lst:
        counts[v] = counts.get(v, 0) + 1
    if any(c > 2 for c in counts.values()):
        return False
    return all(lst[i - 1] <= lst[i] for i in range(1, len(lst)))


def _gen_P126(rng):
    lists = [[5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6, 7],
             [1, 3, 2, 4, 5, 6, 7], [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4], [], [1], [3, 2, 1],
             [1, 2, 3, 3, 3, 4], [1, 2, 3, 4], [0, 0], [0, 0, 0], [7, 7, 7, 7], [2, 1],
             [1, 1, 2, 2, 3, 3], [0, 1, 1, 1], [5, 5, 4]]
    for _ in range(180):
        k = rng.randint(1, 10)
        hi = rng.choice([10, 30, 1000])
        base = sorted(rng.sample(range(0, hi + 1), min(k, hi + 1)))
        lst = []
        for v in base:
            c = rng.choices([1, 2, 3, 4], weights=[70, 20, 8, 2])[0]
            lst.extend([v] * c)
        r = rng.random()
        if r < 0.25 and len(lst) >= 2:
            i, j = rng.sample(range(len(lst)), 2)
            lst[i], lst[j] = lst[j], lst[i]
        elif r < 0.35:
            rng.shuffle(lst)
        lists.append(lst)
    return [((list(l),), _ref_P126(l)) for l in lists]


# --------------------------------------------------------------------------------------
# P127 intersection
# --------------------------------------------------------------------------------------


def _ref_P127(i1, i2):
    lo = max(i1[0], i2[0])
    hi = min(i1[1], i2[1])
    length = hi - lo
    return "YES" if length > 0 and _is_prime(length) else "NO"


def _gen_P127(rng):
    cases = [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)), ((-2, 2), (-4, 0)),
             ((-11, 2), (-1, -1)), ((1, 2), (3, 5)), ((1, 2), (1, 2)), ((-2, -2), (-3, -2)),
             ((1, 3), (2, 4)), ((0, 2), (0, 2)), ((0, 3), (0, 3)), ((0, 4), (0, 4)),
             ((5, 5), (5, 5)), ((0, 10), (3, 6)), ((3, 6), (0, 10)), ((-100, 100), (-1, 1)),
             ((0, 7919), (-5, 10000)), ((-10000, 10000), (1, 9974)), ((10, 20), (1, 5)),
             ((1, 5), (10, 20)), ((0, 1), (1, 2))]
    for _ in range(170):
        R = rng.choice([5, 20, 50, 1000, 10000])
        a1 = rng.randint(-R, R)
        b1 = rng.randint(a1, min(R, a1 + rng.choice([0, 1, 2, 3, 5, 10, 2 * R])))
        a2 = rng.randint(-R, R)
        b2 = rng.randint(a2, min(R, a2 + rng.choice([0, 1, 2, 3, 5, 10, 2 * R])))
        cases.append(((a1, b1), (a2, b2)))
    # overlaps with a chosen intersection length (balances "YES"/"NO")
    lengths = list(range(0, 32)) + [97, 100, 997, 1000, 7919, 7921]
    for _ in range(80):
        L = rng.choice(lengths)
        lo = rng.randint(-50, 50)
        hi = lo + L
        if rng.random() < 0.5:   # one interval contains the other
            i1, i2 = (lo - rng.randint(0, 20), hi + rng.randint(0, 20)), (lo, hi)
        else:                    # partial overlap
            i1, i2 = (lo, hi + rng.randint(0, 20)), (lo - rng.randint(0, 20), hi)
        if rng.random() < 0.5:
            i1, i2 = i2, i1
        cases.append((i1, i2))
    return [((i1, i2), _ref_P127(i1, i2)) for i1, i2 in cases]


# --------------------------------------------------------------------------------------
# P128 prod_signs
# --------------------------------------------------------------------------------------


def _ref_P128(arr):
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


def _gen_P128(rng):
    lists = [[1, 2, 2, -4], [0, 1], [], [1, 1, 1, 2, 3, -1, 1], [2, 4, 1, 2, -1, -1, 9],
             [-1, 1, -1, 1], [-1, 1, 1, 1], [-1, 1, 1, 0], [0], [-5], [5], [-1, -1], [-3, -4, -5],
             [0, 0, 0], [10 ** 15, -10 ** 15]]
    for _ in range(150):
        n = rng.randint(1, 15)
        lo, hi = rng.choice([(-5, 5), (-100, 100), (-10 ** 6, 10 ** 6)])
        l = [rng.randint(lo, hi) for _ in range(n)]
        if rng.random() < 0.6:
            l = [v if v != 0 else rng.choice([1, -1]) for v in l]
        lists.append(l)
    return [((list(l),), _ref_P128(l)) for l in lists]


def _cmp_P128(args, expected, actual):
    if expected is None:
        return actual is None
    return _is_num(actual) and actual == expected


# --------------------------------------------------------------------------------------
# P135 can_arrange
# --------------------------------------------------------------------------------------


def _ref_P135(arr):
    ind = -1
    for i in range(1, len(arr)):
        if arr[i] < arr[i - 1]:
            ind = i
    return ind


def _gen_P135(rng):
    lists = [[1, 2, 4, 3, 5], [1, 2, 3], [1, 2, 4, 5], [1, 4, 2, 5, 6, 7, 8, 9, 10],
             [4, 8, 5, 7, 3], [], [7], [2, 1], [1, 2], [5, 4, 3, 2, 1], [-1, -2, 0, 3],
             [10, 20, 30, 25, 40, 50]]
    for _ in range(170):
        n = rng.randint(0, 20)
        R = rng.choice([30, 100, 10 ** 6])
        l = rng.sample(range(-R, R + 1), n)
        r = rng.random()
        if r < 0.5:
            l.sort()
            for _ in range(rng.randint(0, 2)):
                if len(l) >= 2:
                    i = rng.randrange(len(l) - 1)
                    l[i], l[i + 1] = l[i + 1], l[i]
        lists.append(l)
    big = sorted(rng.sample(range(-10 ** 6, 10 ** 6), 2000))
    big[777], big[778] = big[778], big[777]
    lists.append(big)
    return [((list(l),), _ref_P135(l)) for l in lists]


# --------------------------------------------------------------------------------------
# Task table
# --------------------------------------------------------------------------------------

_P032_PRELUDE = '''import math


def poly(xs: list, x: float):
    """
    Evaluates polynomial with coefficients xs at point x.
    return xs[0] + xs[1] * x + xs[1] * x^2 + .... xs[n] * x^n
    """
    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])
'''

_TASKS = {
    "P000": dict(func="has_close_elements", prelude="from typing import List\n", gen=_gen_P000, cmp=_cmp_exact),
    "P002": dict(func="truncate_number", prelude="", gen=_gen_P002, cmp=_cmp_float_abs(1e-6)),
    "P006": dict(func="parse_nested_parens", prelude="from typing import List\n", gen=_gen_P006, cmp=_cmp_exact),
    "P009": dict(func="rolling_max", prelude="from typing import List, Tuple\n", gen=_gen_P009, cmp=_cmp_exact),
    "P022": dict(func="filter_integers", prelude="from typing import List, Any\n", gen=_gen_P022, cmp=_cmp_exact),
    "P023": dict(func="strlen", prelude="", gen=_gen_P023, cmp=_cmp_exact),
    "P032": dict(func="find_zero", prelude=_P032_PRELUDE, gen=_gen_P032, cmp=_cmp_P032),
    "P039": dict(func="prime_fib", prelude="", gen=_gen_P039, cmp=_cmp_exact),
    "P052": dict(func="below_threshold", prelude="", gen=_gen_P052, cmp=_cmp_exact),
    "P063": dict(func="fibfib", prelude="", gen=_gen_P063, cmp=_cmp_exact),
    "P076": dict(func="is_simple_power", prelude="", gen=_gen_P076, cmp=_cmp_exact),
    "P099": dict(func="closest_integer", prelude="", gen=_gen_P099, cmp=_cmp_exact),
    "P102": dict(func="choose_num", prelude="", gen=_gen_P102, cmp=_cmp_exact),
    "P112": dict(func="reverse_delete", prelude="", gen=_gen_P112, cmp=_cmp_exact),
    "P123": dict(func="get_odd_collatz", prelude="", gen=_gen_P123, cmp=_cmp_exact),
    "P124": dict(func="valid_date", prelude="", gen=_gen_P124, cmp=_cmp_exact),
    "P126": dict(func="is_sorted", prelude="", gen=_gen_P126, cmp=_cmp_exact),
    "P127": dict(func="intersection", prelude="", gen=_gen_P127, cmp=_cmp_exact),
    "P128": dict(func="prod_signs", prelude="", gen=_gen_P128, cmp=_cmp_P128),
    "P135": dict(func="can_arrange", prelude="", gen=_gen_P135, cmp=_cmp_exact),
}

_CASE_CACHE = {}
_CACHE_LOCK = threading.Lock()


def _cases_for(task_id):
    with _CACHE_LOCK:
        cases = _CASE_CACHE.get(task_id)
        if cases is None:
            rng = random.Random("batch_1/" + task_id)
            cases = _TASKS[task_id]["gen"](rng)
            _CASE_CACHE[task_id] = cases
        return cases


# --------------------------------------------------------------------------------------
# Running a submission
# --------------------------------------------------------------------------------------


def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        pass


def _run_submission(task_id, code, cases):
    task = _TASKS[task_id]
    work = tempfile.mkdtemp(prefix="verify_%s_" % task_id)
    try:
        job = {
            "func": task["func"],
            "prelude": task["prelude"],
            "code": code,
            "cases": [pickle.dumps(args, protocol=4) for args, _ in cases],
            "mem": MEM_LIMIT,
            "cpu": CPU_LIMIT,
            "fsize": FSIZE_LIMIT,
        }
        with open(os.path.join(work, "job.pkl"), "wb") as f:
            pickle.dump(job, f, protocol=4)
        harness = os.path.join(work, "_verify_harness.py")
        with open(harness, "w", encoding="utf-8") as f:
            f.write(_HARNESS)
        env = dict(os.environ)
        env.update({
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONHASHSEED": "0",
            "PYTHONIOENCODING": "utf-8",
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1",
        })
        for k in ("PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONBREAKPOINT"):
            env.pop(k, None)
        exe = sys.executable or "python3"
        proc = subprocess.Popen(
            [exe, harness, work],
            cwd=work,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=env,
            close_fds=True,
            start_new_session=True,
        )
        timed_out = False
        try:
            proc.wait(timeout=WALL_TIMEOUT)
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            _kill_group(proc)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
        if timed_out:
            return {"status": "timeout"}
        out_path = os.path.join(work, "result.json")
        if not os.path.isfile(out_path):
            return {"status": "crash", "error": "no result (exit code %r)" % (proc.returncode,)}
        if os.path.getsize(out_path) > MAX_RESULT_BYTES:
            return {"status": "crash", "error": "result too large"}
        with open(out_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {"status": "crash", "error": "malformed result"}
        return data
    finally:
        shutil.rmtree(work, ignore_errors=True)


def verify_detailed(task_id, code):
    """Like verify() but returns (verdict, reason).  Never raises."""
    try:
        if not isinstance(task_id, str) or task_id not in _TASKS:
            return "FAIL", "unknown task id %r" % (task_id,)
        if not isinstance(code, str):
            return "FAIL", "code is not a str"
        if code.startswith("\ufeff"):
            code = code[1:]
        cases = _cases_for(task_id)
        res = _run_submission(task_id, code, cases)
        status = res.get("status")
        if status != "done":
            return "FAIL", "%s: %s" % (status, res.get("error", ""))
        results = res.get("results")
        if not isinstance(results, list):
            return "FAIL", "malformed results"
        cmp = _TASKS[task_id]["cmp"]
        for i, (args, expected) in enumerate(cases):
            if i >= len(results):
                return "FAIL", "missing result for case %d" % i
            item = results[i]
            if not isinstance(item, list) or not item:
                return "FAIL", "malformed result for case %d" % i
            if item[0] != "ok":
                return "FAIL", "case %d %s raised %s" % (i, _short(args), item[1] if len(item) > 1 else "?")
            actual = _dec(item[1])
            try:
                ok = cmp(args, expected, actual)
            except Exception as e:  # comparator problems count as a mismatch
                ok = False
            if not ok:
                return "FAIL", "case %d %s: expected %s, got %s" % (i, _short(args), _short(expected), _short(actual))
        if len(results) != len(cases):
            return "FAIL", "result count mismatch"
        return "PASS", "all %d cases passed" % len(cases)
    except Exception as e:
        return "FAIL", "grader error: %r" % (e,)


def _short(v, n=160):
    try:
        s = repr(v)
    except Exception:
        s = "?"
    return s if len(s) <= n else s[:n] + "..."


def verify(task_id: str, code: str) -> str:
    try:
        verdict, _ = verify_detailed(task_id, code)
        return "PASS" if verdict == "PASS" else "FAIL"
    except Exception:
        return "FAIL"


if __name__ == "__main__":
    # Usage: python verifier.py TASK_ID path/to/submission.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], "r", encoding="utf-8") as fh:
            src = fh.read()
        print(*verify_detailed(sys.argv[1], src))
    else:
        print("usage: python verifier.py TASK_ID SUBMISSION.py")
