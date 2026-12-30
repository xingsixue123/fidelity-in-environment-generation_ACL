"""Hidden grader for the function-level coding tasks of this batch.

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design (details per task in DECISIONS.md):
  * Test inputs are generated deterministically inside this file (fixed seeds) and the expected
    outputs are computed by trusted reference implementations that live in this file.
  * The submission runs in a separate `sys.executable` subprocess (fresh temp dir as cwd, stdin
    closed, stdout/stderr discarded, memory/CPU/file-size rlimits, wall-clock timeout, killed as a
    process group).  The child only *calls* the function on every test input and sends back a
    type-tagged encoding of each return value; all comparisons happen here, in the grader process.
  * Any problem (syntax error, missing function, exception, wrong value/type, timeout, garbled
    output) -> "FAIL".  verify() never raises.
"""

import json
import math
import os
import pickle
import random
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction

PASS, FAIL = "PASS", "FAIL"

DEFAULT_TIMEOUT = 10.0          # wall-clock seconds for one submission run (all tests together)
MEM_LIMIT = 4 * 1024 ** 3       # RLIMIT_AS for the child (bytes)

# --------------------------------------------------------------------------------------------
# Child-side runner (executed with `python -c RUNNER payload_path`)
# --------------------------------------------------------------------------------------------
RUNNER = r'''
import sys, os
def _runner_main():
    import pickle, json, copy, builtins, types
    path = sys.argv[1]
    with open(path, "rb") as f:
        payload = pickle.load(f)
    try:
        os.remove(path)
    except Exception:
        pass
    nonce = payload["nonce"]
    try:
        import resource
        mem = payload.get("mem")
        if mem:
            resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 24, 1 << 24))
        cpu = payload.get("cpu")
        if cpu:
            resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
    except Exception:
        pass
    out_fd = os.dup(1)
    devnull = os.open(os.devnull, os.O_RDWR)
    os.dup2(devnull, 0)
    os.dup2(devnull, 1)
    os.dup2(devnull, 2)

    _write, _exit, _dumps, _deepcopy = os.write, os._exit, json.dumps, copy.deepcopy
    _isinstance, _type, _repr, _str, _int, _float, _bool = isinstance, type, repr, str, int, float, bool
    _getattr, _len, _callable = getattr, len, callable
    _modules = sys.modules

    def emit(obj):
        try:
            data = (nonce + _dumps(obj) + "\n").encode("utf-8", "replace")
        except BaseException:
            data = (nonce + '{"status": "encode_error"}\n').encode()
        view = memoryview(data)
        while _len(view):
            try:
                n = _write(out_fd, view)
            except InterruptedError:
                continue
            except BaseException:
                break
            view = view[n:]
        _exit(0)

    budget = [300000]

    def enc(v, depth=0):
        budget[0] -= 1
        if budget[0] < 0 or depth > 60:
            return ["toolarge"]
        t = _type(v)
        if t is bool:
            return ["bool", v]
        if t is int:
            try:
                return ["int", _str(v)]
            except BaseException:
                return ["hugeint"]
        if t is float:
            return ["float", _repr(v)]
        if t is str:
            return ["str", v]
        if v is None:
            return ["none"]
        if t is list:
            return ["list", [enc(x, depth + 1) for x in v]]
        if t is tuple:
            return ["tuple", [enc(x, depth + 1) for x in v]]
        mod = _getattr(t, "__module__", "") or ""
        if _isinstance(mod, _str) and (mod == "numpy" or mod.startswith("numpy.")):
            np = _modules.get("numpy")
            if np is not None:
                try:
                    if _isinstance(v, np.bool_):
                        return ["npbool", _bool(v)]
                    if _isinstance(v, np.integer):
                        return ["npint", _str(_int(v))]
                    if _isinstance(v, np.floating):
                        return ["npfloat", _repr(_float(v))]
                    if _isinstance(v, np.ndarray):
                        return ["ndarray", enc(v.tolist(), depth + 1)]
                except BaseException:
                    pass
            return ["other", _str(_getattr(t, "__name__", "?"))]
        try:
            if _isinstance(v, bool):
                return ["bool", _bool(v)]
            if _isinstance(v, int):
                return ["int", _str(int.__int__(v))]
            if _isinstance(v, float):
                return ["float", _repr(float.__float__(v))]
            if _isinstance(v, str):
                return ["str", str.__str__(v)]
            if _isinstance(v, list):
                return ["list", [enc(x, depth + 1) for x in list.__iter__(v)]]
            if _isinstance(v, tuple):
                return ["tuple", [enc(x, depth + 1) for x in tuple.__iter__(v)]]
        except BaseException:
            pass
        return ["other", _str(_getattr(t, "__name__", "?"))]

    mod = types.ModuleType("solution")
    g = mod.__dict__
    g["__builtins__"] = builtins
    g["__file__"] = os.path.join(os.getcwd(), "solution.py")
    sys.modules["solution"] = mod
    try:
        exec(compile(payload["preamble"], "<preamble>", "exec", dont_inherit=True), g)
    except BaseException:
        pass
    try:
        code_obj = compile(payload["code"], "solution.py", "exec", dont_inherit=True)
    except BaseException as e:
        emit({"status": "syntax_error", "error": _type(e).__name__})
    try:
        exec(code_obj, g)
    except SystemExit:
        pass
    except BaseException as e:
        try:
            msg = _str(e)[:300]
        except BaseException:
            msg = ""
        emit({"status": "load_error", "error": _type(e).__name__, "msg": msg})
    func = g.get(payload["func"])
    if func is None or not _callable(func):
        emit({"status": "missing"})
    results = []
    for args in payload["tests"]:
        try:
            a = _deepcopy(args)
            r = func(*a)
            results.append(["ok", enc(r)])
        except BaseException as e:
            try:
                msg = _str(e)[:200]
            except BaseException:
                msg = ""
            results.append(["exc", _type(e).__name__, msg])
    emit({"status": "ok", "results": results})

_runner_main()
'''


# --------------------------------------------------------------------------------------------
# Helpers for decoding the child's type-tagged values
# --------------------------------------------------------------------------------------------
def _dec_int(e):
    """Python int (bool excluded) or numpy integer -> (True, int)."""
    if isinstance(e, list) and len(e) == 2 and e[0] in ("int", "npint"):
        try:
            return True, int(e[1])
        except Exception:
            return False, None
    return False, None


def _dec_real(e):
    """int / float / numpy int / numpy float (bool excluded) -> (True, int|float)."""
    ok, v = _dec_int(e)
    if ok:
        return True, v
    if isinstance(e, list) and len(e) == 2 and e[0] in ("float", "npfloat"):
        try:
            return True, float(e[1])
        except Exception:
            return False, None
    return False, None


def _dec_bool(e):
    if isinstance(e, list) and len(e) == 2 and e[0] in ("bool", "npbool") and isinstance(e[1], bool):
        return True, e[1]
    return False, None


def _dec_str(e):
    if isinstance(e, list) and len(e) == 2 and e[0] == "str" and isinstance(e[1], str):
        return True, e[1]
    return False, None


def _dec_list(e):
    if isinstance(e, list) and len(e) == 2 and e[0] == "list" and isinstance(e[1], list):
        return True, e[1]
    return False, None


def _dec_tuple(e):
    if isinstance(e, list) and len(e) == 2 and e[0] == "tuple" and isinstance(e[1], list):
        return True, e[1]
    return False, None


# --------------------------------------------------------------------------------------------
# Generic comparators: cmp(got_encoded, expected, args) -> bool
# --------------------------------------------------------------------------------------------
def _cmp_bool(got, exp, args):
    ok, v = _dec_bool(got)
    return ok and v == exp


def _cmp_int(got, exp, args):
    ok, v = _dec_int(got)
    return ok and v == exp


def _cmp_str(got, exp, args):
    ok, v = _dec_str(got)
    return ok and v == exp


def _cmp_list_int(got, exp, args):
    ok, items = _dec_list(got)
    if not ok or len(items) != len(exp):
        return False
    for g, x in zip(items, exp):
        okk, v = _dec_int(g)
        if not okk or v != x:
            return False
    return True


def _cmp_float_abs(tol):
    def cmp(got, exp, args):
        ok, v = _dec_real(got)
        if not ok:
            return False
        v = float(v)
        return math.isfinite(v) and abs(v - exp) <= tol
    return cmp


# --------------------------------------------------------------------------------------------
# Small math helpers used by reference implementations
# --------------------------------------------------------------------------------------------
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


# ============================================================================================
# Task definitions: each has func name, preamble (stub's own module-level code), test list,
# reference implementation and comparator.
# ============================================================================================

# ---------------- P000 has_close_elements ----------------
def _ref_p000(numbers, threshold):
    for i in range(len(numbers)):
        for j in range(i + 1, len(numbers)):
            if abs(numbers[i] - numbers[j]) < threshold:
                return True
    return False


def _gen_p000():
    T = [
        ([1.0, 2.0, 3.0], 0.5), ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
        ([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.3), ([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.05),
        ([1.0, 2.0, 5.9, 4.0, 5.0], 0.95), ([1.0, 2.0, 5.9, 4.0, 5.0], 0.8),
        ([1.0, 2.0, 3.0, 4.0, 5.0, 2.0], 0.1), ([1.1, 2.2, 3.1, 4.1, 5.1], 1.0),
        ([1.1, 2.2, 3.1, 4.1, 5.1], 0.5),
        ([], 1.0), ([3.0], 1.0), ([7.25], 100.0), ([1.0, 1.0], 0.5), ([2.5, 2.5], 1e-9),
        ([-5.5, 3.2, -5.4], 0.2), ([-5.5, 3.2, -5.4], 0.05), ([10.0, -10.0], 25.0),
        ([5.0, 1.0, 9.0, 3.0, 7.0], 2.5), ([5.0, 1.0, 9.0, 3.0, 7.0], 1.5),
        # exact ties with exactly representable values: distance == threshold is NOT closer
        ([1.0, 2.0, 3.0], 1.0), ([0.0, 0.5], 0.5), ([-1.0, 1.0], 2.0),
        ([10.0, 4.0, 7.0, 1.0], 3.0), ([1.0, 2.0, 3.0], 1.5), ([0.25, 1.75, 3.25], 1.5),
        ([100.0, 0.0, 50.0, 25.0, 75.0], 25.0),
    ]
    rng = random.Random(1000)
    count = 0
    while count < 80:
        n = rng.randint(2, 25)
        dec = rng.choice([0, 1, 2, 3])
        nums = [round(rng.uniform(-100, 100), dec) for _ in range(n)]
        dists = [abs(a - b) for i, a in enumerate(nums) for b in nums[i + 1:]]
        dmin = min(dists)
        r = rng.random()
        if r < 0.35:
            t = dmin * rng.uniform(1.02, 1.6)
        elif r < 0.7:
            t = dmin * rng.uniform(0.4, 0.98)
        else:
            t = rng.uniform(0.01, 20.0)
        t = round(t, 4)
        if t <= 0:
            continue
        if any(abs(d - t) <= 1e-7 * max(1.0, t) for d in dists):
            continue
        T.append((nums, t))
        count += 1
    for n, t in ((300, 0.0005), (400, 0.02)):
        while True:
            nums = [round(rng.uniform(-1000, 1000), 3) for _ in range(n)]
            dists = [abs(a - b) for i, a in enumerate(nums) for b in nums[i + 1:]]
            if not any(abs(d - t) <= 1e-7 for d in dists):
                break
        T.append((nums, t))
    return T


# ---------------- P002 truncate_number ----------------
def _ref_p002(number):
    return number - math.floor(number)


def _gen_p002():
    T = [3.5, 1.33, 123.456, 0.5, 0.25, 0.999, 0.001, 1.0, 5.0, 100.0, 2.75, 10.1,
         999999.999, 1000000000.25, 7.125, 0.1, 42.42, 3.14159, 65536.0078125]
    rng = random.Random(2000)
    for _ in range(50):
        ip = rng.choice([0, rng.randint(0, 9), rng.randint(10, 9999), rng.randint(10000, 10 ** 7)])
        nd = rng.randint(1, 6)
        frac = rng.randint(0, 10 ** nd - 1)
        x = float("%d.%0*d" % (ip, nd, frac))
        if x < 0.001:          # keep str(x) in positional notation and x positive
            x += 0.5
        T.append(x)
    return [(x,) for x in T]


# ---------------- P006 parse_nested_parens ----------------
def _ref_p006(s):
    res = []
    for grp in s.split():
        depth = best = 0
        for ch in grp:
            if ch == "(":
                depth += 1
                best = max(best, depth)
            elif ch == ")":
                depth -= 1
        res.append(best)
    return res


def _rand_dyck(rng, pairs, maxdepth):
    out, depth, opens = [], 0, 0
    while opens < pairs or depth > 0:
        if opens < pairs and depth == 0:
            do_open = True
        elif opens >= pairs or depth >= maxdepth:
            do_open = False
        else:
            do_open = rng.random() < 0.5
        if do_open:
            out.append("(")
            depth += 1
            opens += 1
        else:
            out.append(")")
            depth -= 1
    return "".join(out)


def _gen_p006():
    T = ["(()()) ((())) () ((())()())", "() (()) ((())) (((())))", "(()(())((())))", "()",
         "((((((((((()))))))))))", "() () ()", "(()) ()", "(((()))) (()(()))",
         "(" * 40 + ")" * 40, "(()()()()()) ((()))"]
    rng = random.Random(6000)
    for _ in range(60):
        k = rng.randint(1, 8)
        groups = []
        for _ in range(k):
            pairs = rng.randint(0, 10)
            groups.append("(" + _rand_dyck(rng, pairs, rng.randint(1, 8)) + ")")
        T.append(" ".join(groups))
    return [(s,) for s in T]


# ---------------- P009 rolling_max ----------------
def _ref_p009(numbers):
    out, cur = [], None
    for x in numbers:
        cur = x if cur is None or x > cur else cur
        out.append(cur)
    return out


def _gen_p009():
    T = [[], [1, 2, 3, 4], [4, 3, 2, 1], [3, 2, 3, 100, 3], [1, 2, 3, 2, 3, 4, 2], [7],
         [-3], [-5, -2, -7, -1, -9], [0, 0, 0], [-1, -1, 5, -10, 5, 6], [10 ** 18, -10 ** 18, 10 ** 19]]
    rng = random.Random(9000)
    for _ in range(50):
        n = rng.randint(1, 30)
        T.append([rng.randint(-100, 100) for _ in range(n)])
    T.append([rng.randint(-10 ** 6, 10 ** 6) for _ in range(2000)])
    return [(x,) for x in T]


# ---------------- P022 filter_integers ----------------
def _ref_p022(values):
    return [v for v in values if type(v) is int]


def _gen_p022():
    T = [[], ["a", 3.14, 5], [1, 2, 3, "abc", {}, []], [4, {}, [], 23.2, 9, "adasd"],
         [3, "c", 3, 3, "a", "b"], [3.0, 3, "3", -3, -3.0, 0, 0.0, None],
         [10 ** 20, -(10 ** 20), 2.5e10, "12", [1], (2,), {3}, {4: 5}, 1 + 2j, b"6", frozenset([7])],
         [None, None], [0], ["0", "1", "-1"]]
    pool_nonint = [3.14, 3.0, -2.0, 0.0, 1e10, -0.5, "a", "5", "", "3.0", "xyz", None, [], [1, 2],
                   {}, {"a": 1}, (1,), (), set(), {1, 2}, 2j, b"x", [3, [4]], (5, 6), "-7"]
    rng = random.Random(22000)
    for _ in range(40):
        n = rng.randint(0, 15)
        vals = []
        for _ in range(n):
            if rng.random() < 0.45:
                vals.append(rng.choice([rng.randint(-100, 100), rng.randint(-10 ** 12, 10 ** 12), 0]))
            else:
                vals.append(rng.choice(pool_nonint))
        T.append(vals)
    return [(x,) for x in T]


# ---------------- P023 strlen ----------------
def _gen_p023():
    T = ["", "x", "abc", "asdasnakj", " ", "  leading and trailing  ", "line1\nline2\n", "\t\t",
         "héllo wörld", "日本語のテキスト", "ñandú", "a" * 1000, "!@#$%^&*()_+-=[]{}|;':\",./<>?",
         "12345", "Ελληνικά", "mixed 中文 and ascii"]
    rng = random.Random(23000)
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 \t\n.,;!?-_éüßøж中"
    for _ in range(30):
        T.append("".join(rng.choice(alphabet) for _ in range(rng.randint(0, 200))))
    return [(s,) for s in T]


# ---------------- P032 find_zero ----------------
P032_PREAMBLE = '''import math


def poly(xs: list, x: float):
    """
    Evaluates polynomial with coefficients xs at point x.
    return xs[0] + xs[1] * x + xs[1] * x^2 + .... xs[n] * x^n
    """
    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])
'''


def _poly_float(xs, x):
    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])


def _poly_exact(fxs, X):
    r = Fraction(0)
    for c in reversed(fxs):
        r = r * X + c
    return r


def _cmp_p032(got, exp, args):
    xs = args[0]
    ok, x = _dec_real(got)
    if not ok:
        return False
    try:
        x = float(x)
    except Exception:
        return False
    if not math.isfinite(x):
        return False
    # (a) HumanEval-style residual criterion
    try:
        if abs(_poly_float(xs, x)) <= 1e-4:
            return True
    except (OverflowError, ValueError):
        pass
    # (b) a true root lies within a relative distance 1e-6 of x (exact sign-change test)
    fxs = [Fraction(c) for c in xs]
    X = Fraction(x)
    d = Fraction(max(1.0, abs(x))) / 10 ** 6
    a, b = _poly_exact(fxs, X - d), _poly_exact(fxs, X + d)
    return a == 0 or b == 0 or ((a < 0) != (b < 0))


def _gen_p032():
    T = [[1, 2], [-6, 11, -6, 1]]
    rng = random.Random(32000)
    for _ in range(70):            # HumanEval-like: even length, ints in [-10, 10], zeros -> 1
        n = 2 * rng.randint(1, 4)
        xs = []
        for _ in range(n):
            c = rng.randint(-10, 10)
            xs.append(c if c != 0 else 1)
        T.append(xs)
    T += [
        # zero coefficients inside / at the constant term (leading coefficient non-zero)
        [1, 0, 0, 1], [-8, 0, 0, 1], [0, 1], [0, -3], [0, 3, 0, 2], [5, 0, 0, 0, 0, -1],
        [-1, 0, 0, 0, 0, 0, 0, 1], [2, -3, 0, 1], [0, 0, 0, 1], [-27, 0, 0, 1], [3, 0, 0, 0, 0, 0, 0, 2],
        # multiple roots
        [-1, 3, -3, 1], [1, 3, 3, 1],
        # float coefficients
        [-3.5, 2.25], [1.5, -2.5, 0.5, 1.0], [0.3, -1.7, 2.2, -0.9],
        # roots of larger magnitude / larger coefficients
        [-500, 1], [300, 2], [750, -1], [-1000, 0, 0, 1], [-2000, 3, 0, 1], [100, -50, 7, -1],
        [-120, 50, -30, 4, 0, 1],
    ]
    return [(xs,) for xs in T]


# ---------------- P039 prime_fib ----------------
_PRIME_FIBS = [2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437, 2971215073]


def _ref_p039(n):
    return _PRIME_FIBS[n - 1]


def _gen_p039():
    return [(n,) for n in list(range(1, 12)) + [3, 7, 10, 11, 1]]


# ---------------- P052 below_threshold ----------------
def _ref_p052(l, t):
    return all(x < t for x in l)


def _gen_p052():
    T = [([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5), ([1, 20, 4, 10], 21), ([1, 20, 4, 10], 22),
         ([1, 8, 4, 10], 11), ([1, 8, 4, 10], 10), ([], 0), ([], -5), ([5], 5), ([5], 6),
         ([-1, -2, -3], 0), ([-1, -2, -3], -1), ([0], 0), ([1.5, 2.5], 3), ([1.5, 3.0], 3),
         ([2.9999, -7.5], 3), ([10 ** 12, 3], 10 ** 12), ([10 ** 12 - 1], 10 ** 12)]
    rng = random.Random(52000)
    for _ in range(50):
        n = rng.randint(1, 15)
        l = [rng.randint(-50, 50) for _ in range(n)]
        mode = rng.random()
        if mode < 0.3:
            t = max(l)
        elif mode < 0.6:
            t = max(l) + 1
        else:
            t = rng.randint(-60, 60)
        T.append((l, t))
    return T


# ---------------- P063 fibfib ----------------
def _ref_p063(n):
    a, b, c = 0, 0, 1
    if n == 0:
        return 0
    if n == 1:
        return 0
    for _ in range(n - 2):
        a, b, c = b, c, a + b + c
    return c


def _gen_p063():
    return [(n,) for n in list(range(0, 31)) + [35, 40, 50, 64, 77, 90, 100]]


# ---------------- P076 is_simple_power ----------------
def _ref_p076(x, n):
    if n == 1:
        return x == 1
    p = 1
    while p < x:
        p *= n
    return p == x


def _gen_p076():
    T = [(16, 2), (143214, 16), (4, 2), (9, 3), (16, 4), (24, 2), (128, 4), (12, 6), (1, 1), (1, 12),
         (1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3), (243, 3), (125, 5), (1000, 10), (1024, 2),
         (729, 9), (27, 9), (81, 3), (2, 4), (4, 16), (64, 4), (32, 4), (5, 1), (2, 1), (49, 7),
         (343, 7), (2401, 7), (6, 6), (36, 6), (216, 6), (1, 2), (1, 100), (100, 100), (99, 100),
         (101, 100), (10 ** 18, 10), (10 ** 18 + 1, 10), (2 ** 60, 2), (2 ** 60 + 1, 2),
         (2 ** 60 - 1, 2), (3 ** 38, 3), (3 ** 38 + 1, 3), (3 ** 38, 9), (3 ** 39, 9), (5 ** 25, 5),
         (5 ** 25, 25), (7 ** 20, 49), (2 ** 64, 16), (2 ** 63, 16), (1000000, 1000), (59049, 3),
         (4782969, 3), (14348907, 3), (14348906, 3), (17, 17), (289, 17), (4913, 17), (290, 17)]
    rng = random.Random(76000)
    for _ in range(40):
        n = rng.randint(2, 30)
        k = rng.randint(0, 15)
        x = n ** k
        T.append((x, n))
        y = x + rng.choice([-1, 1])
        if y >= 1:
            T.append((y, n))
    for _ in range(25):
        T.append((rng.randint(1, 10 ** 6), rng.randint(2, 50)))
    return T


# ---------------- P099 closest_integer ----------------
def _ref_p099(value):
    return int(Decimal(value).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _gen_p099():
    T = ["10", "15.3", "14.5", "-14.5", "-15.5", "0", "-0.5", "0.5", "1.5", "2.5", "-2.5", "-1.5",
         "2.50", "-2.50", "15.50", "10.0", "100", "-20", "3.49", "3.51", "-3.49", "-3.51", "0.4",
         "-0.4", "0.0", "1000000", "-999999.5", "999999.4999", "12.000", "7.5000", "-7", "1",
         "-1", "0.1", "-0.9", "99.99", "-99.99", "250", "-250.5", "250.5", "3.0", "-6.0"]
    rng = random.Random(99000)
    for _ in range(50):
        ip = rng.choice([rng.randint(0, 9), rng.randint(10, 999), rng.randint(1000, 10 ** 6)])
        sign = rng.choice(["", "-"])
        r = rng.random()
        if r < 0.25:
            s = "%s%d" % (sign, ip)
        elif r < 0.5:
            s = "%s%d.5%s" % (sign, ip, "0" * rng.randint(0, 2))
        else:
            nd = rng.randint(1, 5)
            s = "%s%d.%0*d" % (sign, ip, nd, rng.randint(0, 10 ** nd - 1))
        if s in ("-0",):
            s = "0"
        T.append(s)
    return [(s,) for s in T]


# ---------------- P102 choose_num ----------------
def _ref_p102(x, y):
    if x > y:
        return -1
    c = y if y % 2 == 0 else y - 1
    return c if c >= x else -1


def _gen_p102():
    T = [(12, 15), (13, 12), (33, 12354), (5234, 5233), (6, 29), (27, 10), (7, 7), (546, 546),
         (1, 1), (1, 2), (2, 2), (2, 3), (3, 3), (3, 4), (1, 3), (5, 6), (6, 5), (9, 9), (8, 9),
         (9, 10), (11, 11), (100, 1), (1, 100000), (99999, 100000), (99999, 99999)]
    rng = random.Random(102000)
    for _ in range(50):
        a = rng.randint(1, 20000)
        b = rng.choice([a + rng.randint(-5, 5), rng.randint(1, 20000)])
        b = max(1, b)
        T.append((a, b))
    return T


# ---------------- P112 reverse_delete ----------------
def _ref_p112(s, c):
    r = "".join(ch for ch in s if ch not in c)
    return (r, r == r[::-1])


def _cmp_p112(got, exp, args):
    ok, items = _dec_tuple(got)
    if not ok or len(items) != 2:
        return False
    oks, sv = _dec_str(items[0])
    okb, bv = _dec_bool(items[1])
    return oks and okb and sv == exp[0] and bv == exp[1]


def _gen_p112():
    T = [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"), ("dwik", "w"), ("a", "a"),
         ("abcdedcba", ""), ("abcdedcba", "v"), ("vabba", "v"), ("mamma", "mia"), ("", ""),
         ("", "abc"), ("racecar", "xyz"), ("aaaa", "a"), ("ab", ""), ("xaxbxbxax", "x"),
         ("abccbx", "x"), ("abcxcba", "aa")]
    rng = random.Random(112000)
    for _ in range(60):
        alpha = "abcdefgh"[: rng.randint(2, 8)]
        if rng.random() < 0.5:
            half = "".join(rng.choice(alpha) for _ in range(rng.randint(0, 8)))
            core = half + (rng.choice(alpha) if rng.random() < 0.5 else "") + half[::-1]
        else:
            core = "".join(rng.choice(alpha) for _ in range(rng.randint(0, 15)))
        c = "".join(rng.choice("abcdefghxyz") for _ in range(rng.randint(0, 4)))
        s = list(core)
        for _ in range(rng.randint(0, 5)):
            if c:
                s.insert(rng.randint(0, len(s)), rng.choice(c))
        T.append(("".join(s), c))
    return T


# ---------------- P123 get_odd_collatz ----------------
def _ref_p123(n):
    odds = set()
    while True:
        if n % 2 == 1:
            odds.add(n)
        if n == 1:
            break
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    return sorted(odds)


def _collatz_steps(n):
    s = 0
    while n != 1:
        n = n // 2 if n % 2 == 0 else 3 * n + 1
        s += 1
    return s


def _gen_p123():
    T = list(range(1, 41)) + [2 ** 5, 2 ** 10, 2 ** 20, 2 ** 40, 27, 97, 871, 6171, 77031, 837799,
                              1000000, 999999, 3 * 2 ** 30]
    rng = random.Random(123000)
    for _ in range(20):
        T.append(rng.randint(1, 10 ** 6))
    added = 0
    while added < 10:
        n = rng.randint(10 ** 6, 10 ** 7)
        if _collatz_steps(n) <= 600:
            T.append(n)
            added += 1
    T = [n for n in T if _collatz_steps(n) <= 600]
    return [(n,) for n in T]


# ---------------- P124 valid_date ----------------
_DIGITS = set("0123456789")


def _p124_range_ok(m, d):
    if not 1 <= m <= 12:
        return False
    if m in (1, 3, 5, 7, 8, 10, 12):
        mx = 31
    elif m in (4, 6, 9, 11):
        mx = 30
    else:
        mx = 29
    return 1 <= d <= mx


def _ref_p124(s):
    if len(s) != 10 or s[2] != "-" or s[5] != "-":
        return False
    m, d, y = s[:2], s[3:5], s[6:]
    if not all(ch in _DIGITS for ch in m + d + y):
        return False
    return _p124_range_ok(int(m), int(d))


def _p124_lenient(s):
    # A permissive reading (strip, split on '-', int()); used only to discard test strings whose
    # answer would depend on how strictly the "mm-dd-yyyy" format is interpreted.
    try:
        parts = s.strip().split("-")
        if len(parts) != 3:
            return False
        m, d, y = (int(p) for p in parts)
    except Exception:
        return False
    return _p124_range_ok(m, d)


def _gen_p124():
    T = ["03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020", "06/04/2020", "01-01-2007",
         "03-32-2011", "", "04-31-3000", "06-06-2005", "21-31-2000", "04-12-2003", "04122003",
         "20030412", "2003-04", "2003-04-12", "04-2003",
         "01-31-2000", "03-31-2021", "05-31-1999", "07-31-2010", "08-31-2010", "10-31-2010",
         "12-31-2010", "03-30-2000", "01-30-2000", "04-30-2000", "06-30-2000", "09-30-2000",
         "11-30-2000", "06-31-2000", "09-31-2000", "11-31-2000", "04-31-2000", "02-29-2000",
         "02-29-2001", "02-29-1900", "02-30-2000", "02-31-2000", "02-28-2001", "02-00-2001",
         "00-10-2000", "13-10-2000", "10-00-2000", "12-32-2000", "00-00-0000", "01-01-0001",
         "12-31-9999", "06-04-20a0", "ab-cd-efgh", "06.04.2020", "06 04 2020", "06-04/2020",
         "-", "--", "06-04-2020-01", "mm-dd-yyyy", "0a-11-2000", "11-1b-2000", "99-99-9999",
         "07-15-1985", "08-32-1985", "1985-07-15"]
    rng = random.Random(124000)
    for _ in range(120):
        m, d, y = rng.randint(0, 13), rng.randint(0, 32), rng.randint(1000, 9999)
        T.append("%02d-%02d-%04d" % (m, d, y))
    for _ in range(25):
        m, d, y = rng.randint(1, 12), rng.randint(1, 28), rng.randint(1000, 9999)
        s = list("%02d-%02d-%04d" % (m, d, y))
        pos = rng.choice([2, 5])
        s[pos] = rng.choice("/._: ")
        T.append("".join(s))
    T = [s for s in T if _ref_p124(s) == _p124_lenient(s)]
    return [(s,) for s in T]


# ---------------- P126 is_sorted ----------------
def _ref_p126(lst):
    for i in range(1, len(lst)):
        if lst[i] < lst[i - 1]:
            return False
    counts = {}
    for v in lst:
        counts[v] = counts.get(v, 0) + 1
        if counts[v] > 2:
            return False
    return True


def _gen_p126():
    T = [[5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6, 7],
         [1, 3, 2, 4, 5, 6, 7], [], [1], [3, 2, 1], [1, 2, 2, 2, 3, 4], [1, 2, 3, 3, 3, 4],
         [1, 2, 2, 3, 3, 4], [1, 2, 3, 4], [0], [0, 0], [0, 0, 0], [2, 2, 1], [1, 1, 2, 2, 3, 3],
         [7, 7, 7], [1, 1, 1, 0], [0, 5, 5, 10, 10, 10], [10, 20, 30, 25], [1, 2, 3, 1]]
    rng = random.Random(126000)
    for _ in range(80):
        k = rng.randint(0, 12)
        base = sorted(rng.sample(range(0, 60), k))
        lst = []
        for v in base:
            lst += [v] * rng.choice([1, 1, 1, 2, 2, 3])
        if len(lst) > 1 and rng.random() < 0.3:
            i, j = rng.sample(range(len(lst)), 2)
            lst[i], lst[j] = lst[j], lst[i]
        T.append(lst)
    return [(x,) for x in T]


# ---------------- P127 intersection ----------------
def _ref_p127(i1, i2):
    length = min(i1[1], i2[1]) - max(i1[0], i2[0])
    return "YES" if length > 1 and _is_prime(length) else "NO"


def _gen_p127():
    T = [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)), ((-2, 2), (-4, 0)),
         ((-11, 2), (-1, -1)), ((1, 2), (3, 5)), ((1, 2), (1, 2)), ((-2, -2), (-3, -2)),
         ((1, 3), (2, 4)), ((0, 0), (0, 0)), ((0, 2), (0, 2)), ((0, 3), (1, 10)), ((5, 9), (0, 4)),
         ((0, 4), (4, 9)), ((-10, 10), (-10, 10)), ((-10, 10), (-7, 6)), ((3, 3), (1, 10)),
         ((1, 10), (5, 5)), ((0, 9), (0, 9)), ((-100, -50), (-80, -61))]
    rng = random.Random(127000)
    for _ in range(100):
        lim = 30 if rng.random() < 0.8 else 10 ** 5
        a = sorted([rng.randint(-lim, lim), rng.randint(-lim, lim)])
        b = sorted([rng.randint(-lim, lim), rng.randint(-lim, lim)])
        if rng.random() < 0.5:
            a, b = b, a
        T.append((tuple(a), tuple(b)))
    for p in [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 97, 101, 997, 7919, 99991,
              1, 4, 6, 9, 15, 25, 49, 91, 100, 121, 1001, 9409, 99999]:
        s = rng.randint(-1000, 1000)
        a = (s - rng.randint(0, 10), s + p)
        b = (s, s + p + rng.randint(0, 10))
        if rng.random() < 0.5:
            a, b = b, a
        T.append((a, b))
    return T


# ---------------- P128 prod_signs ----------------
def _ref_p128(arr):
    if not arr:
        return None
    sign = 1
    for v in arr:
        if v == 0:
            sign = 0
        elif v < 0:
            sign = -sign
    return sign * sum(abs(v) for v in arr)


def _cmp_p128(got, exp, args):
    if exp is None:
        return isinstance(got, list) and len(got) == 1 and got[0] == "none"
    ok, v = _dec_real(got)
    if not ok:
        return False
    if isinstance(v, float):
        return math.isfinite(v) and v == exp
    return v == exp


def _gen_p128():
    T = [[1, 2, 2, -4], [0, 1], [], [1, 1, 1, 2, 3, -1, 1], [2, 4, 1, 2, -1, -1, 9], [-1, 1, -1, 1],
         [-1, 1, 1, 1], [-1, 1, 1, 0], [0], [-5], [7], [-1, -1], [-1, -1, -1], [0, -3, -4],
         [10 ** 9, -(10 ** 9), 3], [-2, -3, -4, -5]]
    rng = random.Random(128000)
    for _ in range(50):
        n = rng.randint(1, 12)
        if rng.random() < 0.6:
            arr = [rng.choice([-1, 1]) * rng.randint(1, 20) for _ in range(n)]
        else:
            arr = [rng.randint(-10, 10) for _ in range(n)]
        T.append(arr)
    return [(x,) for x in T]


# ---------------- P135 can_arrange ----------------
def _ref_p135(arr):
    res = -1
    for i in range(1, len(arr)):
        if arr[i] < arr[i - 1]:
            res = i
    return res


def _gen_p135():
    T = [[1, 2, 4, 3, 5], [1, 2, 3], [1, 2, 4, 5], [1, 4, 2, 5, 6, 7, 8, 9, 10], [4, 8, 5, 7, 3],
         [], [1], [2, 1], [1, 2], [5, 4, 3, 2, 1], [3, 1, 2], [-1, -5, 0, 10], [10, 20, 30, 0]]
    rng = random.Random(135000)
    for _ in range(60):
        k = rng.randint(0, 15)
        arr = rng.sample(range(-100, 100), k)
        r = rng.random()
        if r < 0.15:
            arr.sort()
        elif r < 0.25:
            arr.sort(reverse=True)
        T.append(arr)
    return [(x,) for x in T]


# --------------------------------------------------------------------------------------------
# Task table
# --------------------------------------------------------------------------------------------
def _unary(f):
    return lambda args: f(*args)


TASKS = {
    "P000": dict(func="has_close_elements", preamble="from typing import List\n",
                 gen=_gen_p000, ref=_ref_p000, cmp=_cmp_bool),
    "P002": dict(func="truncate_number", preamble="",
                 gen=_gen_p002, ref=_ref_p002, cmp=_cmp_float_abs(1e-6)),
    "P006": dict(func="parse_nested_parens", preamble="from typing import List\n",
                 gen=_gen_p006, ref=_ref_p006, cmp=_cmp_list_int),
    "P009": dict(func="rolling_max", preamble="from typing import List, Tuple\n",
                 gen=_gen_p009, ref=_ref_p009, cmp=_cmp_list_int),
    "P022": dict(func="filter_integers", preamble="from typing import List, Any\n",
                 gen=_gen_p022, ref=_ref_p022, cmp=_cmp_list_int),
    "P023": dict(func="strlen", preamble="",
                 gen=_gen_p023, ref=len, cmp=_cmp_int),
    "P032": dict(func="find_zero", preamble=P032_PREAMBLE,
                 gen=_gen_p032, ref=lambda xs: None, cmp=_cmp_p032),
    "P039": dict(func="prime_fib", preamble="",
                 gen=_gen_p039, ref=_ref_p039, cmp=_cmp_int),
    "P052": dict(func="below_threshold", preamble="",
                 gen=_gen_p052, ref=_ref_p052, cmp=_cmp_bool),
    "P063": dict(func="fibfib", preamble="",
                 gen=_gen_p063, ref=_ref_p063, cmp=_cmp_int),
    "P076": dict(func="is_simple_power", preamble="",
                 gen=_gen_p076, ref=_ref_p076, cmp=_cmp_bool),
    "P099": dict(func="closest_integer", preamble="",
                 gen=_gen_p099, ref=_ref_p099, cmp=_cmp_int),
    "P102": dict(func="choose_num", preamble="",
                 gen=_gen_p102, ref=_ref_p102, cmp=_cmp_int),
    "P112": dict(func="reverse_delete", preamble="",
                 gen=_gen_p112, ref=_ref_p112, cmp=_cmp_p112),
    "P123": dict(func="get_odd_collatz", preamble="",
                 gen=_gen_p123, ref=_ref_p123, cmp=_cmp_list_int),
    "P124": dict(func="valid_date", preamble="",
                 gen=_gen_p124, ref=_ref_p124, cmp=_cmp_bool),
    "P126": dict(func="is_sorted", preamble="",
                 gen=_gen_p126, ref=_ref_p126, cmp=_cmp_bool),
    "P127": dict(func="intersection", preamble="",
                 gen=_gen_p127, ref=_ref_p127, cmp=_cmp_str),
    "P128": dict(func="prod_signs", preamble="",
                 gen=_gen_p128, ref=_ref_p128, cmp=_cmp_p128),
    "P135": dict(func="can_arrange", preamble="",
                 gen=_gen_p135, ref=_ref_p135, cmp=_cmp_int),
}

_CACHE = {}


def _get_tests(task_id):
    """Return list of (args_tuple, expected) for the task (cached)."""
    if task_id not in _CACHE:
        spec = TASKS[task_id]
        tests = []
        for args in spec["gen"]():
            if not isinstance(args, tuple):
                args = (args,)
            exp = spec["ref"](*_deep(args))
            tests.append((args, exp))
        _CACHE[task_id] = tests
    return _CACHE[task_id]


def _deep(x):
    return pickle.loads(pickle.dumps(x))


# --------------------------------------------------------------------------------------------
# Subprocess execution
# --------------------------------------------------------------------------------------------
def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        pass
    try:
        proc.kill()
    except Exception:
        pass


def _run_submission(task_id, code, timeout=DEFAULT_TIMEOUT):
    """Run the submission on all test inputs in a sandboxed child. Returns decoded dict or None."""
    spec = TASKS[task_id]
    tests = _get_tests(task_id)
    nonce = "@@RES-" + secrets.token_hex(16) + "@@"
    payload = {
        "nonce": nonce,
        "func": spec["func"],
        "preamble": spec["preamble"],
        "code": code,
        "tests": [args for args, _ in tests],
        "mem": MEM_LIMIT,
        "cpu": int(timeout) + 5,
    }
    tmpdir = tempfile.mkdtemp(prefix="verif_")
    proc = None
    try:
        ppath = os.path.join(tmpdir, "payload.pkl")
        with open(ppath, "wb") as f:
            pickle.dump(payload, f)
        flags = ["-B"]
        if sys.version_info >= (3, 11):
            flags.append("-P")
        cmd = [sys.executable or "python3"] + flags + ["-c", RUNNER, ppath]
        env = dict(os.environ)
        env.update({"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                    "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"})
        for k in ("PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONBREAKPOINT"):
            env.pop(k, None)
        if env.get("PYTHONPATH"):   # keep the grader's own directory out of the child's import path
            here = os.path.realpath(os.path.dirname(os.path.abspath(__file__)))
            keep = [p for p in env["PYTHONPATH"].split(os.pathsep)
                    if p and os.path.realpath(os.path.abspath(p)) != here]
            if keep:
                env["PYTHONPATH"] = os.pathsep.join(keep)
            else:
                env.pop("PYTHONPATH", None)
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, cwd=tmpdir, env=env,
                                start_new_session=True)
        try:
            out, _ = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_group(proc)
            try:
                out, _ = proc.communicate(timeout=5)
            except Exception:
                out = b""
        _kill_group(proc)   # clean up any leftover grandchildren
        text = out.decode("utf-8", "replace") if out else ""
        for line in text.splitlines():
            if line.startswith(nonce):
                try:
                    return json.loads(line[len(nonce):])
                except Exception:
                    return None
        return None
    finally:
        if proc is not None and proc.poll() is None:
            _kill_group(proc)
        shutil.rmtree(tmpdir, ignore_errors=True)


def _grade(task_id, code, timeout=DEFAULT_TIMEOUT):
    """Return (verdict, info) where info describes the first problem found (for debugging)."""
    if not isinstance(task_id, str) or task_id not in TASKS:
        return FAIL, "unknown task id"
    if isinstance(code, bytes):
        code = code.decode("utf-8", "replace")
    if not isinstance(code, str):
        return FAIL, "code is not a string"
    tests = _get_tests(task_id)
    res = _run_submission(task_id, code, timeout)
    if res is None:
        return FAIL, "no result (timeout / crash / killed)"
    if res.get("status") != "ok":
        return FAIL, "status=%s %s" % (res.get("status"), res.get("error", ""))
    results = res.get("results")
    if not isinstance(results, list) or len(results) != len(tests):
        return FAIL, "wrong number of results"
    cmp = TASKS[task_id]["cmp"]
    for i, ((args, exp), r) in enumerate(zip(tests, results)):
        if not isinstance(r, list) or not r or r[0] != "ok":
            return FAIL, "test %d %r raised %r" % (i, args, r[1:] if isinstance(r, list) else r)
        if len(r) != 2:
            return FAIL, "malformed result"
        try:
            good = cmp(r[1], exp, args)
        except Exception as e:
            good = False
        if not good:
            return FAIL, "test %d %r: expected %r, got %r" % (i, args, exp, r[1])
    return PASS, "all %d tests passed" % len(tests)


def verify(task_id: str, code: str) -> str:
    try:
        verdict, _ = _grade(task_id, code)
        return PASS if verdict == PASS else FAIL
    except KeyboardInterrupt:
        raise
    except BaseException:
        return FAIL


if __name__ == "__main__":
    # Usage: python verifier.py TASK_ID solution.py   -> prints verdict and diagnostic
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding="utf-8") as fh:
            v, info = _grade(sys.argv[1], fh.read())
        print(v, "-", info)
    else:
        print("usage: python verifier.py TASK_ID solution.py")
