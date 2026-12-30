"""Hidden grader for the function-level tasks P000 ... P135.

Public entry point:

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design (details per task in DECISIONS.md):

* Test inputs and expected outputs are generated deterministically (fixed seeds)
  from trusted implementations written in this file; nothing from the submission
  is trusted.
* The submission is executed in a fresh child process (``sys.executable``) with a
  wall-clock timeout, resource limits, stdin/stdout/stderr detached.  The child
  only *calls* the function and serialises every return value into a tagged JSON
  form; all comparisons happen here, in the grader process.
* Every test call gets freshly built argument objects, so a submission that
  mutates its arguments cannot influence other tests or the expected values.
* ``verify`` never raises: any internal problem results in "FAIL".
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
from fractions import Fraction

PASS = "PASS"
FAIL = "FAIL"

DEFAULT_TIMEOUT = 10.0          # seconds of wall-clock time for the whole test run
MEMORY_LIMIT = 4 * 1024 ** 3    # address-space limit for the child (bytes)
MAX_RESULT_BYTES = 64 * 1024 ** 2

# --------------------------------------------------------------------------
# Child-process runner (written to a temp dir and executed with sys.executable)
# --------------------------------------------------------------------------

_RUNNER_SRC = r'''
import sys, os, json, types, numbers, builtins

def _main():
    _open = builtins.open
    _dumps = json.dumps
    _exit = os._exit
    _BE = BaseException
    _isinstance = isinstance
    _type = type
    job_path, src_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]

    def finish(obj):
        try:
            data = _dumps(obj)
        except _BE:
            data = '{"status": "encode_error"}'
        try:
            with _open(out_path, "w", encoding="utf-8") as fh:
                fh.write(data)
        finally:
            _exit(0)

    try:
        import resource
        mem = int(os.environ.get("VERIFIER_MEM_LIMIT", "0") or 0)
        if mem > 0:
            resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        fs = 256 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_FSIZE, (fs, fs))
    except _BE:
        pass

    with _open(job_path, "r", encoding="utf-8") as fh:
        job = json.load(fh)
    with _open(src_path, "r", encoding="utf-8", errors="surrogatepass") as fh:
        src = fh.read()

    def dec(e):
        t = e[0]
        if t == "N":
            return None
        if t == "b":
            return bool(e[1])
        if t == "i":
            return int(e[1])
        if t == "f":
            return float(e[1])
        if t == "s":
            return e[1]
        if t == "l":
            return [dec(v) for v in e[1]]
        if t == "t":
            return tuple(dec(v) for v in e[1])
        if t == "d":
            return {dec(k): dec(v) for k, v in e[1]}
        if t == "S":
            return set(dec(v) for v in e[1])
        raise ValueError("bad tag")

    def enc(x, depth):
        if depth > 60:
            return ["o", "too-deep"]
        if x is None:
            return ["N"]
        tp = _type(x)
        mod = getattr(tp, "__module__", "") or ""
        name = getattr(tp, "__name__", "") or ""
        if tp is bool or (mod == "numpy" and name in ("bool_", "bool")):
            return ["b", bool(x)]
        if _isinstance(x, int):
            return ["i", int.__repr__(int(x))]
        if _isinstance(x, float):
            return ["f", float.__repr__(float(x))]
        if mod == "numpy":
            if _isinstance(x, numbers.Integral):
                return ["i", int.__repr__(int(x))]
            if _isinstance(x, numbers.Real):
                return ["f", float.__repr__(float(x))]
            return ["o", "numpy." + name]
        if _isinstance(x, str):
            return ["s", str.__str__(x)]
        if _isinstance(x, list):
            return ["l", [enc(v, depth + 1) for v in list(x)]]
        if _isinstance(x, tuple):
            return ["t", [enc(v, depth + 1) for v in tuple(x)]]
        return ["o", mod + "." + name]

    mod = types.ModuleType("solution")
    ns = mod.__dict__
    ns["__file__"] = "solution.py"
    sys.modules["solution"] = mod
    try:
        exec(compile(job["preamble"], "<preamble>", "exec"), ns)
    except _BE:
        finish({"status": "internal_error"})
    try:
        code = compile(src, "solution.py", "exec")
    except _BE as e:
        finish({"status": "syntax_error", "msg": _type(e).__name__})
    try:
        exec(code, ns)
    except _BE as e:
        finish({"status": "load_error", "msg": _type(e).__name__})
    fn = ns.get(job["func"])
    if fn is None or not callable(fn):
        finish({"status": "no_function"})

    results = []
    for args_enc in job["tests"]:
        try:
            args = [dec(a) for a in args_enc]
        except _BE:
            finish({"status": "internal_error"})
        try:
            r = fn(*args)
        except _BE as e:
            try:
                results.append(["err", _type(e).__name__])
            except _BE:
                results.append(["err", "?"])
            continue
        try:
            results.append(["ok", enc(r, 0)])
        except _BE:
            results.append(["ok", ["o", "unencodable"]])
    finish({"status": "ok", "results": results})

try:
    _main()
except BaseException:
    os._exit(3)
'''

# --------------------------------------------------------------------------
# Tagged encoding of inputs (grader side) and decoding of results
# --------------------------------------------------------------------------


def _enc(x):
    if x is None:
        return ["N"]
    t = type(x)
    if t is bool:
        return ["b", x]
    if t is int:
        return ["i", repr(x)]
    if t is float:
        return ["f", repr(x)]
    if t is str:
        return ["s", x]
    if t is list:
        return ["l", [_enc(v) for v in x]]
    if t is tuple:
        return ["t", [_enc(v) for v in x]]
    if t is dict:
        return ["d", [[_enc(k), _enc(v)] for k, v in x.items()]]
    if t is set:
        return ["S", [_enc(v) for v in x]]
    raise TypeError("cannot encode %r" % (t,))


class _Other(object):
    """Stands for any returned value of a type the grader never expects."""

    def __repr__(self):
        return "<other>"


_OTHER = _Other()


def _dec(e, depth=0):
    if depth > 80 or not isinstance(e, list) or not e:
        return _OTHER
    t = e[0]
    try:
        if t == "N" and len(e) == 1:
            return None
        if t == "b" and len(e) == 2 and type(e[1]) is bool:
            return e[1]
        if t == "i" and len(e) == 2 and type(e[1]) is str and 0 < len(e[1]) <= 4000:
            return int(e[1])
        if t == "f" and len(e) == 2 and type(e[1]) is str and len(e[1]) <= 64:
            return float(e[1])
        if t == "s" and len(e) == 2 and type(e[1]) is str:
            return e[1]
        if t == "l" and len(e) == 2 and isinstance(e[1], list):
            return [_dec(v, depth + 1) for v in e[1]]
        if t == "t" and len(e) == 2 and isinstance(e[1], list):
            return tuple(_dec(v, depth + 1) for v in e[1])
    except Exception:
        return _OTHER
    return _OTHER


def _strict_eq(got, exp):
    """Type-strict equality: bool/int/float/str/None/list/tuple must match exactly."""
    if exp is None:
        return got is None
    te = type(exp)
    if type(got) is not te:
        return False
    if te is float:
        return got == exp or (math.isnan(got) and math.isnan(exp))
    if te is list or te is tuple:
        return len(got) == len(exp) and all(_strict_eq(a, b) for a, b in zip(got, exp))
    return got == exp


# --------------------------------------------------------------------------
# Trusted reference implementations (used to compute expected outputs)
# --------------------------------------------------------------------------


def _ref_P000(numbers, threshold):
    n = len(numbers)
    for i in range(n):
        for j in range(i + 1, n):
            if abs(numbers[i] - numbers[j]) < threshold:
                return True
    return False


def _ref_P002(number):
    return number - math.floor(number)


def _ref_P006(s):
    out = []
    for g in s.split(" "):
        depth = best = 0
        for ch in g:
            if ch == "(":
                depth += 1
                best = max(best, depth)
            else:
                depth -= 1
        out.append(best)
    return out


def _ref_P009(nums):
    out = []
    for v in nums:
        out.append(v if not out or v > out[-1] else out[-1])
    return out


def _ref_P022(values):
    return [v for v in values if type(v) is int]


def _ref_P023(s):
    return len(s)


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


def _ref_P039(n):
    a, b = 0, 1
    count = 0
    while True:
        a, b = b, a + b
        if _is_prime(a):
            count += 1
            if count == n:
                return a


def _ref_P052(l, t):
    return all(v < t for v in l)


def _ref_P063(n):
    a, b, c = 0, 0, 1          # fibfib(0), fibfib(1), fibfib(2)
    for _ in range(n):
        a, b, c = b, c, a + b + c
    return a


def _ref_P063_check():
    # fibfib(0..8) = 0, 0, 1, 1, 2, 4, 7, 13, 24
    seq = [0, 0, 1, 1, 2, 4, 7, 13, 24]
    for i, v in enumerate(seq):
        assert _ref_P063(i) == v, (i, _ref_P063(i), v)


def _ref_P076(x, n):
    if x == 1:
        return True
    if n == 1:
        return False
    p = 1
    while p < x:
        p *= n
    return p == x


def _ref_P099(value):
    return int(Decimal(value).to_integral_value(rounding=ROUND_HALF_UP))


def _ref_P102(x, y):
    if x > y:
        return -1
    e = y if y % 2 == 0 else y - 1
    return e if e >= x else -1


def _ref_P112(s, c):
    r = "".join(ch for ch in s if ch not in c)
    return (r, r == r[::-1])


def _ref_P123(n):
    odds = []
    while True:
        if n % 2 == 1:
            odds.append(n)
        if n == 1:
            break
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    return sorted(odds)


_P124_DAYS = {1: 31, 2: 29, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}


def _ref_P124(date):
    # strict reading: exactly "mm-dd-yyyy" with ASCII digits
    if len(date) != 10 or date[2] != "-" or date[5] != "-":
        return False
    m, d, y = date[0:2], date[3:5], date[6:10]
    for part in (m, d, y):
        if not all("0" <= ch <= "9" for ch in part):
            return False
    m, d = int(m), int(d)
    if not 1 <= m <= 12:
        return False
    return 1 <= d <= _P124_DAYS[m]


def _lenient_P124(date):
    # lenient reading (strip, split on '-', int() each field)
    try:
        date = date.strip()
        parts = date.split("-")
        if len(parts) != 3:
            return False
        m, d, y = int(parts[0]), int(parts[1]), int(parts[2])
    except Exception:
        return False
    if not 1 <= m <= 12:
        return False
    return 1 <= d <= _P124_DAYS[m]


def _ref_P126(lst):
    for i in range(1, len(lst)):
        if lst[i] < lst[i - 1]:
            return False
    counts = {}
    for v in lst:
        counts[v] = counts.get(v, 0) + 1
        if counts[v] > 2:
            return False
    return True


def _ref_P127(i1, i2):
    lo = max(i1[0], i2[0])
    hi = min(i1[1], i2[1])
    return "YES" if _is_prime(hi - lo) else "NO"


def _ref_P128(arr):
    if not arr:
        return None
    sign = 1
    for v in arr:
        if v == 0:
            sign = 0
        elif v < 0:
            sign = -sign
    return sign * sum(abs(v) for v in arr)


def _ref_P135(arr):
    ans = -1
    for i in range(1, len(arr)):
        if arr[i] < arr[i - 1]:
            ans = i
    return ans


# --------------------------------------------------------------------------
# Special checkers
# --------------------------------------------------------------------------


def _check_exact(args, exp, got):
    return _strict_eq(got, exp)


def _check_P002(args, exp, got):
    if type(got) not in (int, float):
        return False
    if type(got) is float and not math.isfinite(got):
        return False
    return abs(got - exp) <= 1e-6


def _poly_exact(xs, x):
    r = Fraction(0)
    for c in reversed(xs):
        r = r * x + c
    return r


def _check_P032(args, exp, got):
    xs = args[0]
    if type(got) not in (int, float):
        return False
    if type(got) is float and not math.isfinite(got):
        return False
    if abs(got) > 1e9:      # every test polynomial has all real roots far below this
        return False
    x = Fraction(got)
    if abs(_poly_exact(xs, x)) <= Fraction(1, 10 ** 4):
        return True
    d = Fraction(1, 10 ** 6) * max(Fraction(1), abs(x))
    a = _poly_exact(xs, x - d)
    b = _poly_exact(xs, x + d)
    return a == 0 or b == 0 or ((a < 0) != (b < 0))


def _check_P128(args, exp, got):
    if exp is None:
        return got is None
    if type(got) is int:
        return got == exp
    if type(got) is float:
        return got == exp
    return False


# --------------------------------------------------------------------------
# Test generators (deterministic)
# --------------------------------------------------------------------------


def _gen_P000(rng):
    T = []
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
        ([], 1.0),
        ([3.5], 10.0),
        ([1.0, 2.0], 1.0),          # distance equal to threshold -> not closer
        ([1.0, 2.0], 1.5),
        ([2.0, 1.0, 3.0], 1.0),
        ([0.5, 0.25], 0.25),
        ([-1.0, 1.0], 2.0),
        ([-1.0, 1.0], 2.5),
        ([3.0, 3.0], 0.5),
        ([-7.5, 10.25, -7.5], 0.125),
        ([10.0, 0.0, 5.0, 20.0, 15.0], 5.0),
        ([10.0, 0.0, 5.0, 20.0, 15.0], 5.25),
        ([100.0, -100.0], 199.5),
        ([100.0, -100.0], 200.5),
    ]
    for nums, t in fixed:
        T.append(((nums, t), _ref_P000(nums, t)))
    # random dyadic values: all arithmetic exact, thresholds never tie with a difference
    for _ in range(150):
        n = rng.choice([2, 3, 4, 5, 6, 8, 10, 15, 20, 30]) if rng.random() < 0.9 else rng.randint(50, 150)
        nums = [rng.randint(-1600, 1600) / 16.0 for _ in range(n)]
        t = (rng.randint(0, 48) + 0.5) / 16.0
        T.append(((nums, t), _ref_P000(nums, t)))
    # exact ties: threshold equal to the minimal distance -> False; slightly more -> True
    for _ in range(40):
        n = rng.randint(2, 12)
        vals = sorted(rng.sample(range(-800, 800), n))
        nums = [v / 8.0 for v in vals]
        gap = min(nums[i + 1] - nums[i] for i in range(n - 1))
        rng.shuffle(nums)
        T.append(((list(nums), gap), False))
        T.append(((list(nums), gap + 1.0 / 16.0), True))
    return T


def _gen_P002(rng):
    T = []
    fixed = [3.5, 1.33, 123.456, 5.0, 0.25, 0.999, 999999.75, 1.0, 0.5, 2.0, 7.125,
             0.001, 0.1, 10.01, 42.42, 1000.0001, 3.14159, 65536.5]
    for v in fixed:
        T.append(((v,), _ref_P002(v)))
    for _ in range(150):
        k = rng.randint(0, 6)
        lo = max(1, 10 ** k // 1000)
        hi = 10 ** (6 + k) - 1
        m = int(round(10 ** rng.uniform(math.log10(lo), math.log10(hi))))
        m = min(max(m, lo), hi)
        v = m / (10 ** k)
        T.append(((v,), _ref_P002(v)))
    return T


def _p006_group(rng, maxdepth):
    def inner(d, budget):
        if d <= 0 or budget[0] <= 0:
            return ""
        parts = []
        for _ in range(rng.randint(0, 3)):
            budget[0] -= 1
            parts.append("(" + inner(rng.randint(0, d - 1), budget) + ")")
        return "".join(parts)

    return "(" + inner(rng.randint(0, maxdepth - 1), [40]) + ")"


def _gen_P006(rng):
    T = []
    fixed = [
        "(()()) ((())) () ((())()())",
        "() (()) ((())) (((())))",
        "(()(())((())))",
        "()",
        "((((((((((()))))))))))",
        "(()(()))",
        "() () () ()",
        "(()) ()",
        "(" * 60 + ")" * 60 + " ()",
        "(()()()()()) (((()))(()))",
    ]
    for s in fixed:
        T.append(((s,), _ref_P006(s)))
    for _ in range(150):
        k = rng.randint(1, 10)
        groups = [_p006_group(rng, rng.randint(1, 8)) for _ in range(k)]
        s = " ".join(groups)
        T.append(((s,), _ref_P006(s)))
    return T


def _gen_P009(rng):
    T = []
    fixed = [[], [1, 2, 3, 4], [4, 3, 2, 1], [3, 2, 3, 100, 3], [1, 2, 3, 2, 3, 4, 2],
             [-5], [-3, -7, -1, -2], [0, 0, 0], [5, 5, 4, 6, 6]]
    for l in fixed:
        T.append(((l,), _ref_P009(l)))
    for _ in range(120):
        n = rng.randint(0, 40) if rng.random() < 0.9 else rng.randint(100, 1000)
        lo = rng.choice([-1000, -50, -10, 0])
        hi = rng.choice([-1, 10, 50, 1000])
        if hi < lo:
            lo, hi = hi, lo
        l = [rng.randint(lo, hi) for _ in range(n)]
        T.append(((l,), _ref_P009(l)))
    return T


def _p022_value(rng):
    kind = rng.randint(0, 11)
    if kind <= 3:
        return rng.choice([rng.randint(-1000, 1000), rng.randint(-10, 10), 0,
                           10 ** 20 + rng.randint(0, 99), -(10 ** 15)])
    if kind == 4:
        return rng.choice([3.14, -2.5, 0.5, 1e-3, 2.75, -0.1, 23.2, 1.5e10 + 0.5, 7.25,
                           3.0, 0.0, -2.0, 1.0, 100.0])
    if kind == 5:
        return rng.choice(["a", "abc", "", "5", "3.14", "-7", " ", "int", "None"])
    if kind == 6:
        return None
    if kind == 7:
        return rng.choice([[], [1, 2], [3], ["x"], [[4]], [1.5]])
    if kind == 8:
        return rng.choice([{}, {"a": 1}, {1: 2}, {"k": [3]}])
    if kind == 9:
        return rng.choice([(), (1,), (1, 2), ("a", 3)])
    if kind == 10:
        return rng.choice([set(), {1, 2}, {"s"}, {7}])
    return rng.randint(-100, 100)


def _gen_P022(rng):
    T = []
    fixed = [
        [],
        ["a", 3.14, 5],
        [1, 2, 3, "abc", {}, []],
        [4, {}, [], 23.2, 9, "adasd"],
        [3, "c", 3, 3, "a", "b"],
        [None, "5", 5.5, (5,), [5], {5: 5}, {5}],
        [-1, 0, 1, -(10 ** 30), 10 ** 30],
        [1, [2, 3], (4,), "6", 7.5, 8],
        [0],
        [0.5, "0", None],
        [1.0, 2, 3.0, -4.0, 5],        # integer-valued floats are floats, not integers
        [0.0, 0],
    ]
    for l in fixed:
        T.append(((l,), _ref_P022(l)))
    for _ in range(120):
        n = rng.randint(0, 25)
        l = [_p022_value(rng) for _ in range(n)]
        T.append(((l,), _ref_P022(l)))
    return T


def _gen_P023(rng):
    T = []
    fixed = ["", "x", "abc", "asdasnakj", "hello world", "  ", "\n\t", "a" * 1000,
             "naïve café", "日本語テキスト", "emoji 😀🎉", "tab\tand\nnewline", "x" * 100000]
    for s in fixed:
        T.append(((s,), _ref_P023(s)))
    alphabet = "abcdefghijklmnopqrstuvwxyzABCXYZ0123456789 .,!?-_'\"\\\n\téüß中文😀"
    for _ in range(100):
        n = rng.randint(0, 60)
        s = "".join(rng.choice(alphabet) for _ in range(n))
        T.append(((s,), _ref_P023(s)))
    return T


def _gen_P032(rng):
    T = []
    fixed = [
        [1, 2],
        [-6, 11, -6, 1],
        [-3, 1],
        [0, 1],
        [0, 0, 0, 5],                 # 5x^3, root 0
        [-8, 0, 0, 1],                # x^3 - 8
        [1, 0, 0, 1],                 # x^3 + 1
        [-1, 3, -3, 1],               # (x - 1)^3
        [2, -1, 0, 0, 0, 1],          # x^5 - x + 2
        [-150, 1],                    # root 150
        [-1728000, 0, 0, 1],          # root 120
        [60, 1],                      # root -60
        [-50, 2],                     # root 25
        [1, 1, 1, 1],                 # (x + 1)(x^2 + 1)
        [-1, 0, 0, 0, 0, 0, 0, 1],    # x^7 - 1
        [10, -10, 10, -10, 10, -10, 10, -1],
        [3, -7, 2, 5, 0, -1],
        [7, 4],
        [-10, -10, -10, 1],
    ]
    for xs in fixed:
        assert len(xs) % 2 == 0 and xs[-1] != 0
        T.append(((xs,), None))
    # HumanEval-like: 2..8 non-zero integer coefficients in [-10, 10]
    for _ in range(100):
        n = 2 * rng.randint(1, 4)
        xs = []
        for _ in range(n):
            c = 0
            while c == 0:
                c = rng.randint(-10, 10)
            xs.append(c)
        T.append(((xs,), None))
    # zero coefficients allowed except the leading one
    for _ in range(40):
        n = 2 * rng.randint(1, 4)
        xs = [rng.choice([0, 0, rng.randint(-10, 10)]) for _ in range(n - 1)]
        c = 0
        while c == 0:
            c = rng.randint(-10, 10)
        xs.append(c)
        T.append(((xs,), None))
    return T


def _gen_P039(rng):
    T = []
    order = list(range(1, 12))
    for n in order:
        T.append(((n,), _ref_P039(n)))
    shuffled = list(range(1, 12))
    rng.shuffle(shuffled)
    for n in shuffled:
        T.append(((n,), _ref_P039(n)))
    return T


def _gen_P052(rng):
    T = []
    fixed = [
        ([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5), ([1, 20, 4, 10], 21), ([1, 20, 4, 10], 22),
        ([1, 8, 4, 10], 11), ([1, 8, 4, 10], 10), ([], 0), ([], -5), ([5], 5), ([5], 6),
        ([-10, -20], -9), ([-10, -20], -10), ([4.5, 1.25], 5), ([5.0], 5), ([4.999], 5),
        ([0], 0), ([0], 1), ([-1], 0),
    ]
    for l, t in fixed:
        T.append(((l, t), _ref_P052(l, t)))
    for _ in range(150):
        n = rng.randint(1, 30)
        l = [rng.randint(-100, 100) for _ in range(n)]
        if rng.random() < 0.3:
            l = [v + rng.choice([0.5, 0.25, 0.75]) for v in l]
        mode = rng.random()
        if mode < 0.33:
            t = int(math.floor(max(l)))          # largest element >= t  -> False
        elif mode < 0.66:
            t = int(math.floor(max(l))) + 1      # largest element just below t -> True
        else:
            t = rng.randint(-120, 120)
        T.append(((l, t), _ref_P052(l, t)))
    return T


def _gen_P063(rng):
    _ref_P063_check()
    T = []
    ns = list(range(0, 41)) + [50, 64, 75, 100, 150, 200, 250, 300]
    for n in ns:
        T.append(((n,), _ref_P063(n)))
    extra = [rng.randint(0, 300) for _ in range(15)]
    for n in extra:
        T.append(((n,), _ref_P063(n)))
    return T


def _gen_P076(rng):
    T = []
    fixed = [
        (16, 2), (143214, 16), (4, 2), (9, 3), (16, 4), (24, 2), (128, 4), (12, 6), (1, 1), (1, 12),
        (1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3),
        (125, 5), (243, 3), (1000, 10), (343, 7), (2187, 3), (3125, 5), (1331, 11),
        (5 ** 13, 5), (3 ** 25, 3), (7 ** 20, 7), (10 ** 18, 10), (2 ** 62, 2), (2 ** 63, 2),
        (2 ** 62, 4), (2 ** 63, 4), (2 ** 50 + 1, 2), (2 ** 50 - 1, 2), (3 ** 30 + 1, 3),
        (3 ** 30 - 1, 3), (10 ** 15 + 1, 10), (10 ** 18, 1), (2 ** 40, 1), (1, 10 ** 9),
        (10 ** 9, 10 ** 9), (10 ** 18, 10 ** 9), (10 ** 18 + 1, 10 ** 9), (2, 4), (4, 16),
        (6 ** 17, 6), (6 ** 17, 36), (6 ** 16, 36), (99, 100), (100, 99),
    ]
    for x, n in fixed:
        T.append(((x, n), _ref_P076(x, n)))
    for n in range(1, 13):
        for x in range(1, 301):
            T.append(((x, n), _ref_P076(x, n)))
    for _ in range(60):
        n = rng.randint(2, 40)
        k = rng.randint(0, max(1, int(60 / math.log2(n))))
        x = n ** k + rng.choice([0, 0, 1, -1, n, 2])
        if x < 1:
            x = 1
        T.append(((x, n), _ref_P076(x, n)))
    return T


def _p099_str(m, k):
    sign = "-" if m < 0 else ""
    a = abs(m)
    if k == 0:
        return sign + str(a)
    ip, fp = divmod(a, 10 ** k)
    return sign + str(ip) + "." + str(fp).zfill(k)


def _gen_P099(rng):
    T = []
    fixed = ["10", "15.3", "14.5", "-14.5", "-15.5", "0", "0.5", "-0.5", "2.5", "-2.5", "3.5",
             "-3.5", "1.49", "-1.49", "1.51", "-1.51", "10.0", "14.50", "-14.500", "0.4",
             "-0.4", "99999.5", "-99999.5", "123456", "-7", "0.0", "1.0", "-1", "2.4999",
             "-2.5001", "7.75", "-7.25"]
    for s in fixed:
        T.append(((s,), _ref_P099(s)))
    for _ in range(150):
        k = rng.randint(0, 4)
        if rng.random() < 0.35 and k >= 1:
            ip = rng.randint(0, 100000)
            m = ip * 10 ** k + 5 * 10 ** (k - 1)
        else:
            m = rng.randint(0, 100000 * 10 ** k)
        if rng.random() < 0.5 and m != 0:
            m = -m
        s = _p099_str(m, k)
        T.append(((s,), _ref_P099(s)))
    return T


def _gen_P102(rng):
    T = []
    fixed = [(12, 15), (13, 12), (33, 12354), (5234, 5233), (6, 29), (27, 10), (7, 7), (546, 546),
             (1, 1), (1, 2), (2, 2), (2, 3), (3, 3), (3, 4), (1, 100000), (99999, 100000),
             (100001, 100001), (10 ** 9 - 3, 10 ** 9), (10 ** 9 + 1, 10 ** 9 + 1),
             (10 ** 12 + 1, 10 ** 12 + 2), (10 ** 9, 1), (8, 9), (9, 8)]
    for x, y in fixed:
        T.append(((x, y), _ref_P102(x, y)))
    for _ in range(150):
        x = rng.randint(1, 2000)
        y = x + rng.randint(-50, 50) if rng.random() < 0.7 else rng.randint(1, 2000)
        if y < 1:
            y = 1
        T.append(((x, y), _ref_P102(x, y)))
    return T


def _gen_P112(rng):
    T = []
    fixed = [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"), ("dwik", "w"), ("a", "a"),
             ("abcdedcba", ""), ("abcdedcba", "v"), ("vabba", "v"), ("mamma", "mia"), ("", "abc"),
             ("", ""), ("aaaa", "b"), ("ab", "ab"), ("racecar", "xyz"), ("abca", "bb"),
             ("xaybyx", "ab"), ("zzzz", "zz")]
    for s, c in fixed:
        T.append(((s, c), _ref_P112(s, c)))
    for _ in range(150):
        alpha = "abcdefghijklmnopqrstuvwxyz"[: rng.randint(2, 26)]
        if rng.random() < 0.4:
            half = "".join(rng.choice(alpha) for _ in range(rng.randint(0, 8)))
            mid = rng.choice(["", rng.choice(alpha)])
            core = half + mid + half[::-1]
            junk = "".join(rng.choice("xyz") for _ in range(rng.randint(0, 5)))
            s = list(core)
            for ch in junk:
                s.insert(rng.randint(0, len(s)), ch)
            s = "".join(s)
            c = "".join(rng.sample("xyz", rng.randint(1, 3)))
        else:
            s = "".join(rng.choice(alpha) for _ in range(rng.randint(0, 20)))
            c = "".join(rng.choice(alpha) for _ in range(rng.randint(0, 4)))
        T.append(((s, c), _ref_P112(s, c)))
    return T


def _collatz_steps(n):
    s = 0
    while n != 1:
        n = n // 2 if n % 2 == 0 else 3 * n + 1
        s += 1
    return s


def _gen_P123(rng):
    T = []
    ns = list(range(1, 101)) + [837799, 2 ** 20, 3 ** 12, 10 ** 6, 871, 6171, 77031, 2 ** 40,
                                 999999, 524287, 626331]
    for _ in range(60):
        ns.append(rng.randint(1, 10 ** 6))
    for n in ns:
        if _collatz_steps(n) <= 600:
            T.append(((n,), _ref_P123(n)))
    return T


def _gen_P124(rng):
    cands = [
        "03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020", "06/04/2020", "01-01-2007",
        "03-32-2011", "", "04-31-3000", "06-06-2005", "21-31-2000", "04-12-2003", "04122003",
        "20030412", "2003-04", "2003-04-12", "04-2003", "02-29-2001", "02-29-1900", "02-29-2000",
        "02-30-2000", "02-28-2023", "01-31-1999", "03-31-1999", "04-30-1999", "04-31-1999",
        "05-31-2010", "06-31-2010", "07-31-2010", "08-31-2010", "09-31-2010", "09-30-2010",
        "10-31-2010", "11-31-2010", "11-30-2010", "12-31-2010", "12-32-2010", "00-10-2000",
        "13-10-2000", "10-00-2000", "06.04.2020", "06 04 2020", "06042020", "ab-cd-efgh",
        "03-1a-2000", "O3-11-2000", "03-11-2000x", "03-11-2000-1", "03--11-2000",
        "-03-11-2000", "03_11_2000", "mm-dd-yyyy", "03-11--200", "--", "12-12", "1",
        "12-25-1999", "07-04-1776", "01-01-0001", "10-10-1010", "99-99-9999",
    ]
    for _ in range(400):
        m = rng.randint(0, 14) if rng.random() < 0.9 else rng.randint(15, 99)
        d = rng.randint(0, 33) if rng.random() < 0.9 else rng.randint(34, 99)
        y = rng.randint(1000, 9999)
        cands.append("%02d-%02d-%04d" % (m, d, y))
    for m in range(1, 13):
        for d in (28, 29, 30, 31, 32):
            cands.append("%02d-%02d-%04d" % (m, d, rng.randint(1000, 9999)))
    T = []
    for s in cands:
        a, b = _ref_P124(s), _lenient_P124(s)
        if a == b:            # keep only inputs on which both format readings agree
            T.append(((s,), a))
    return T


def _gen_P126(rng):
    T = []
    fixed = [[5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6, 7],
             [1, 3, 2, 4, 5, 6, 7], [], [1], [3, 2, 1], [1, 2, 2, 2, 3, 4], [1, 2, 3, 3, 3, 4],
             [1, 2, 2, 3, 3, 4], [1, 2, 3, 4], [0, 0], [0, 0, 0], [7, 7], [7, 7, 7], [2, 1, 1],
             [1, 1, 2, 2, 3, 3], [1, 1, 2, 2, 3, 3, 3], [0, 1000000], [1000000, 0], [5, 5, 4]]
    for l in fixed:
        T.append(((l,), _ref_P126(l)))
    for _ in range(150):
        k = rng.randint(1, 30) if rng.random() < 0.9 else rng.randint(200, 800)
        base = sorted(rng.sample(range(0, 5 * k + 10), k))
        l = []
        for v in base:
            l.extend([v] * rng.choice([1, 1, 1, 2, 2, 3] if rng.random() < 0.3 else [1, 1, 2]))
        r = rng.random()
        if r < 0.3 and len(l) >= 2:
            i = rng.randrange(len(l) - 1)
            l[i], l[i + 1] = l[i + 1], l[i]
        elif r < 0.4:
            rng.shuffle(l)
        T.append(((l,), _ref_P126(l)))
    return T


def _gen_P127(rng):
    T = []
    fixed = [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)), ((-2, 2), (-4, 0)),
             ((-11, 2), (-1, -1)), ((1, 2), (3, 5)), ((1, 2), (1, 2)), ((-2, -2), (-3, -2)),
             ((1, 3), (2, 4)), ((0, 2), (0, 2)), ((0, 3), (1, 10)), ((5, 5), (5, 5)),
             ((0, 100), (3, 50)), ((0, 100), (3, 52)), ((-100000, 100000), (-50000, 50021)),
             ((10, 20), (0, 5)), ((0, 5), (10, 20)), ((0, 7919), (0, 7920)), ((0, 7917), (-5, 7920))]
    for a, b in fixed:
        T.append(((a, b), _ref_P127(a, b)))
    for _ in range(200):
        span = rng.choice([10, 30, 100, 1000])
        a = sorted([rng.randint(-span, span), rng.randint(-span, span)])
        b = sorted([rng.randint(-span, span), rng.randint(-span, span)])
        i1, i2 = (a[0], a[1]), (b[0], b[1])
        T.append(((i1, i2), _ref_P127(i1, i2)))
    return T


def _gen_P128(rng):
    T = []
    fixed = [[1, 2, 2, -4], [0, 1], [], [1, 1, 1, 2, 3, -1, 1], [2, 4, 1, 2, -1, -1, 9],
             [-1, 1, -1, 1], [-1, 1, 1, 1], [-1, 1, 1, 0], [0], [-5], [5], [-3, -4], [0, -1, -2],
             [10 ** 9, -(10 ** 9), 3]]
    for l in fixed:
        T.append(((l,), _ref_P128(l)))
    for _ in range(150):
        n = rng.randint(0, 25)
        if rng.random() < 0.3:
            l = [rng.randint(-50, 50) for _ in range(n)]
        else:
            l = [rng.choice([-1, 1]) * rng.randint(1, 50) for _ in range(n)]
        T.append(((l,), _ref_P128(l)))
    return T


def _gen_P135(rng):
    T = []
    fixed = [[1, 2, 4, 3, 5], [1, 2, 4, 5], [1, 4, 2, 5, 6, 7, 8, 9, 10], [4, 8, 5, 7, 3], [],
             [1, 2, 3], [5], [2, 1], [1, 2], [3, 2, 1], [-1, -5, 0, 10], [10, 20, 30, -40]]
    for l in fixed:
        T.append(((l,), _ref_P135(l)))
    for _ in range(150):
        n = rng.randint(0, 30) if rng.random() < 0.9 else rng.randint(100, 1000)
        l = rng.sample(range(-3 * n - 10, 3 * n + 10), n)
        r = rng.random()
        if r < 0.4:
            l.sort()
            if n >= 2 and rng.random() < 0.7:
                i = rng.randrange(n - 1)
                l[i], l[i + 1] = l[i + 1], l[i]
        T.append(((l,), _ref_P135(l)))
    return T


# --------------------------------------------------------------------------
# Task table
# --------------------------------------------------------------------------

_TYPING = "from typing import List, Tuple, Any\n"
_P032_PRE = (
    "import math\n"
    "def poly(xs: list, x: float):\n"
    "    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])\n"
)

TASKS = {
    "P000": dict(func="has_close_elements", gen=_gen_P000, check=_check_exact, pre=_TYPING),
    "P002": dict(func="truncate_number", gen=_gen_P002, check=_check_P002, pre=""),
    "P006": dict(func="parse_nested_parens", gen=_gen_P006, check=_check_exact, pre=_TYPING),
    "P009": dict(func="rolling_max", gen=_gen_P009, check=_check_exact, pre=_TYPING),
    "P022": dict(func="filter_integers", gen=_gen_P022, check=_check_exact, pre=_TYPING),
    "P023": dict(func="strlen", gen=_gen_P023, check=_check_exact, pre=""),
    "P032": dict(func="find_zero", gen=_gen_P032, check=_check_P032, pre=_P032_PRE),
    "P039": dict(func="prime_fib", gen=_gen_P039, check=_check_exact, pre=""),
    "P052": dict(func="below_threshold", gen=_gen_P052, check=_check_exact, pre=""),
    "P063": dict(func="fibfib", gen=_gen_P063, check=_check_exact, pre=""),
    "P076": dict(func="is_simple_power", gen=_gen_P076, check=_check_exact, pre=""),
    "P099": dict(func="closest_integer", gen=_gen_P099, check=_check_exact, pre=""),
    "P102": dict(func="choose_num", gen=_gen_P102, check=_check_exact, pre=""),
    "P112": dict(func="reverse_delete", gen=_gen_P112, check=_check_exact, pre=""),
    "P123": dict(func="get_odd_collatz", gen=_gen_P123, check=_check_exact, pre=""),
    "P124": dict(func="valid_date", gen=_gen_P124, check=_check_exact, pre=""),
    "P126": dict(func="is_sorted", gen=_gen_P126, check=_check_exact, pre=""),
    "P127": dict(func="intersection", gen=_gen_P127, check=_check_exact, pre=""),
    "P128": dict(func="prod_signs", gen=_gen_P128, check=_check_P128, pre=""),
    "P135": dict(func="can_arrange", gen=_gen_P135, check=_check_exact, pre=""),
}

_TEST_CACHE = {}


def _seed_for(task_id):
    return 1000003 * int(task_id[1:]) + 20261208


def get_tests(task_id):
    """Return the deterministic list of (args_tuple, expected) for a task."""
    if task_id not in _TEST_CACHE:
        rng = random.Random(_seed_for(task_id))
        _TEST_CACHE[task_id] = TASKS[task_id]["gen"](rng)
    return _TEST_CACHE[task_id]


# --------------------------------------------------------------------------
# Running a submission
# --------------------------------------------------------------------------


def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        pass


def _run_submission(task, code, tests, timeout):
    tmp = tempfile.mkdtemp(prefix="verifier_")
    try:
        runner = os.path.join(tmp, "_runner.py")
        job = os.path.join(tmp, "_job.json")
        src = os.path.join(tmp, "_solution_src.txt")
        out = os.path.join(tmp, "_result.json")
        with open(runner, "w", encoding="utf-8") as fh:
            fh.write(_RUNNER_SRC)
        with open(src, "w", encoding="utf-8", errors="surrogatepass") as fh:
            fh.write(code)
        with open(job, "w", encoding="utf-8") as fh:
            json.dump({"func": task["func"], "preamble": task["pre"],
                       "tests": [[_enc(a) for a in args] for args, _ in tests]}, fh)
        env = dict(os.environ)
        for k in ("PYTHONSTARTUP", "PYTHONINSPECT"):
            env.pop(k, None)
        env.update({
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONIOENCODING": "utf-8",
            "PYTHONHASHSEED": "0",
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1",
            "VERIFIER_MEM_LIMIT": str(MEMORY_LIMIT),
        })
        proc = subprocess.Popen(
            [sys.executable, "-B", runner, job, src, out],
            cwd=tmp, env=env,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, close_fds=True,
        )
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_group(proc)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
            return None
        finally:
            _kill_group(proc)   # also reaps stray children the submission may have spawned
        if not os.path.isfile(out):
            return None
        if os.path.getsize(out) > MAX_RESULT_BYTES:
            return None
        with open(out, "r", encoding="utf-8") as fh:
            return json.load(fh)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _verify(task_id, code):
    if not isinstance(task_id, str) or task_id not in TASKS:
        return FAIL
    if not isinstance(code, str) or not code.strip():
        return FAIL
    task = TASKS[task_id]
    tests = get_tests(task_id)
    data = _run_submission(task, code, tests, task.get("timeout", DEFAULT_TIMEOUT))
    if not isinstance(data, dict) or data.get("status") != "ok":
        return FAIL
    results = data.get("results")
    if not isinstance(results, list) or len(results) != len(tests):
        return FAIL
    check = task["check"]
    for (args, exp), res in zip(tests, results):
        if not (isinstance(res, list) and len(res) == 2 and res[0] == "ok"):
            return FAIL
        got = _dec(res[1])
        if not check(args, exp, got):
            return FAIL
    return PASS


def verify(task_id: str, code: str) -> str:
    try:
        return _verify(task_id, code)
    except Exception:
        return FAIL


def explain(task_id, code):
    """Debug helper (not used by the grading harness): first failing test, if any."""
    task = TASKS[task_id]
    tests = get_tests(task_id)
    data = _run_submission(task, code, tests, task.get("timeout", DEFAULT_TIMEOUT))
    if not isinstance(data, dict):
        return "no result (timeout / crash)"
    if data.get("status") != "ok":
        return "status=%r %r" % (data.get("status"), data.get("msg"))
    for (args, exp), res in zip(tests, data["results"]):
        if res[0] != "ok":
            return "args=%r raised %s" % (args, res[1])
        got = _dec(res[1])
        if not task["check"](args, exp, got):
            return "args=%r expected=%r got=%r" % (args, exp, got)
    return "all %d tests passed" % len(tests)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding="utf-8") as fh:
            print(verify(sys.argv[1], fh.read()))
    else:
        print("usage: python verifier.py TASK_ID solution.py")
