"""Hidden grader for the function-level tasks of batch_1.

    verify(task_id, code) -> "PASS" | "FAIL"

Design (see DECISIONS.md for the per-task decisions):
  * every submission runs in its own subprocess (sys.executable -I), never in this process;
  * the child only calls the submitted function on pre-generated argument tuples and writes a
    type-tagged encoding of the return values to a result file; the expected values come from
    trusted reference implementations in this file and are compared in the parent;
  * any crash / wrong value / wrong type / timeout / missing function => "FAIL";
  * verify() never raises.
"""
import copy
import json
import math
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from fractions import Fraction

# --------------------------------------------------------------------------------------
# Child process source: loads the submission, calls the function on the cases, encodes results.
# It is also exec'd in this process (without running main) to obtain the very same `enc`.
# --------------------------------------------------------------------------------------
_CHILD_SRC = r'''
import sys, os, json, ast, types


def enc(v, depth=0):
    """Type-tagged, JSON-able encoding of a return value (keeps bool/int/float/list/tuple apart)."""
    if depth > 8:
        return ["other", "too-deep"]
    if v is None:
        return ["none"]
    t = type(v)
    if getattr(t, "__module__", "") == "numpy":
        # numpy scalars are accepted as their python counterparts; arrays are not.
        if getattr(v, "ndim", None) == 0 and hasattr(v, "item"):
            return enc(v.item(), depth + 1)
        return ["other", t.__name__]
    if isinstance(v, bool):
        return ["bool", bool(v)]
    if isinstance(v, int):
        return ["int", hex(int(v))]
    if isinstance(v, float):
        return ["float", repr(float(v))]
    if isinstance(v, str):
        return ["str", str.__str__(v)]
    if isinstance(v, list):
        return ["list", [enc(x, depth + 1) for x in v]]
    if isinstance(v, tuple):
        return ["tuple", [enc(x, depth + 1) for x in v]]
    if isinstance(v, (bytes, bytearray)):
        return ["bytes", bytes(v).hex()]
    if isinstance(v, dict):
        return ["dict", [[enc(k, depth + 1), enc(x, depth + 1)] for k, x in v.items()]]
    return ["other", t.__name__]


def _limits(spec):
    try:
        import resource
        mem = int(spec.get("mem", 8 << 30))
        resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
    except Exception:
        pass
    try:
        import resource
        cpu = int(spec.get("cpu", 20))
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
    except Exception:
        pass
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_FSIZE, (50 << 20, 50 << 20))
    except Exception:
        pass


def main():
    code_path, spec_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    with open(spec_path, "r", encoding="utf-8") as fh:
        spec = json.load(fh)
    _limits(spec)
    if hasattr(sys, "set_int_max_str_digits"):
        try:
            sys.set_int_max_str_digits(0)
        except Exception:
            pass
    result = {"status": "load_error"}
    try:
        with open(code_path, "r", encoding="utf-8") as fh:
            code = fh.read()
        mod = types.ModuleType("submission")
        mod.__file__ = code_path
        sys.modules["submission"] = mod
        ns = mod.__dict__
        if spec.get("header"):
            exec(compile(spec["header"], "<statement-header>", "exec"), ns)
        exec(compile(code, "submission.py", "exec"), ns)
        f = ns.get(spec["func"])
        if not callable(f):
            result = {"status": "no_func"}
        else:
            outs = []
            for case in spec["cases"]:
                args = ast.literal_eval(case)
                try:
                    outs.append(enc(f(*args)))
                except BaseException as e:  # noqa
                    outs.append(["exc", type(e).__name__])
            result = {"status": "ok", "results": outs}
    except BaseException as e:  # noqa
        result = {"status": "load_error", "msg": type(e).__name__}
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh)
        fh.flush()
        os.fsync(fh.fileno())
    os._exit(0)


if __name__ == "__main__":
    main()
'''

_CH = {"__name__": "grader_child_helpers"}
exec(compile(_CHILD_SRC, "<child>", "exec"), _CH)
_enc = _CH["enc"]


def _norm(v):
    """Encode a reference value exactly the way child results look after the JSON round trip."""
    return json.loads(json.dumps(_enc(v)))


# --------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------
def _rng(tid):
    return random.Random("batch1-grader-v1-" + tid)


def _is_prime(n):
    if n < 2:
        return False
    if n < 4:
        return True
    if n % 2 == 0 or n % 3 == 0:
        return False
    i = 5
    while i * i <= n:
        if n % i == 0 or n % (i + 2) == 0:
            return False
        i += 6
    return True


def _decode_number(tagged):
    """Tagged int/float -> python number, else None (bool / other types are not numbers here)."""
    if not isinstance(tagged, list) or not tagged:
        return None
    if tagged[0] == "int":
        return int(tagged[1], 16)
    if tagged[0] == "float":
        return float(tagged[1])
    return None


# --------------------------------------------------------------------------------------
# P000 has_close_elements
# --------------------------------------------------------------------------------------
def ref_P000(numbers, threshold):
    n = len(numbers)
    for i in range(n):
        for j in range(i + 1, n):
            if abs(numbers[i] - numbers[j]) < threshold:
                return True
    return False


def gen_P000():
    r = _rng("P000")
    cases = [
        ([1.0, 2.0, 3.0], 0.5),
        ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
        ([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.3),
        ([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.05),
        ([1.0, 2.0, 5.9, 4.0, 5.0], 0.95),
        ([1.0, 2.0, 5.9, 4.0, 5.0], 0.8),
        ([1.0, 2.0, 3.0, 4.0, 5.0, 2.0], 0.1),
        ([], 1.0),
        ([2.5], 1.0),
        ([1.0, 1.0], 0.5),
        ([1.0, 1.0], 0.0),
        ([3.0, 3.0], 1e-9),
        ([1.0, 2.0], 1.0),            # difference == threshold -> not "closer than"
        ([0.0, 0.5, 1.0], 0.5),
        ([0.0, 0.5, 1.0], 0.625),
        ([5.0, 1.0, 3.0, 7.0], 2.0),
        ([5.0, 1.0, 3.0, 7.0], 2.5),
        ([-1.0, -1.5], 1.0),
        ([-1.0, 1.0], 2.0),
        ([-1.0, 1.0], 2.0000001),
        ([1e6, 1e6 + 0.5], 1.0),
        ([10.0, 0.0, 10.4, 20.0], 0.5),   # close pair is not adjacent in input order
        ([0.0, 100.0, 0.4], 0.5),
        ([0.0, 100.0, 50.0, 0.4], 0.3),
        ([9.0, 1.0, 5.0, 3.0, 7.0], 1.5),
        ([1.0, 2.0, 3.0], 100.0),
        ([1.0, 2.0, 3.0], 0.0),
        ([1.0, 2.0, 3.0], -1.0),
    ]
    for _ in range(150):
        n = r.randint(0, 9)
        vals = [r.randint(-64, 64) / 8 for _ in range(n)]
        thr = r.choice([r.randint(0, 40) / 16, r.randint(0, 20) / 8])
        cases.append((vals, float(thr)))
    for _ in range(150):
        n = r.randint(2, 10)
        vals = [r.uniform(-50, 50) for _ in range(n)]
        gap = min(abs(vals[i] - vals[j]) for i in range(n) for j in range(i + 1, n))
        thr = gap * r.choice([0.5, 0.9, 0.999, 1.001, 1.1, 1.5, 3.0])
        cases.append((vals, thr))
    for _ in range(40):
        n = r.randint(10, 40)
        vals = [r.uniform(0, 1000) for _ in range(n)]
        cases.append((vals, r.choice([0.05, 0.5, 1.0, 5.0])))
    return [(list(a), b) for a, b in cases]


# --------------------------------------------------------------------------------------
# P002 truncate_number
# --------------------------------------------------------------------------------------
def ref_P002(number):
    return number - math.floor(number)


def gen_P002():
    r = _rng("P002")
    fixed = [3.5, 0.5, 1.33, 123.456, 0.25, 7.75, 100.125, 0.001, 0.00001, 2.999, 999999.999,
             12345.6789, 0.999999, 0.1, 0.3, 5.1, 1.0000001, 2.5e-3, 65536.5]
    cases = [(x,) for x in fixed]
    for _ in range(80):
        cases.append((r.randint(0, 10 ** 6) + r.randint(1, 999999) / 1e6,))
    for _ in range(40):
        cases.append((r.uniform(0.0001, 1000.0),))
    return cases


def cmp_P002(args, exp, got):
    g = _decode_number(got)
    if g is None or isinstance(g, bool) or not math.isfinite(float(g)):
        return False
    return abs(float(g) - float(args[0] - math.floor(args[0]))) <= 1e-9


# --------------------------------------------------------------------------------------
# P006 parse_nested_parens
# --------------------------------------------------------------------------------------
def ref_P006(s):
    out = []
    for grp in s.split(" "):
        if not grp:
            continue
        d = m = 0
        for ch in grp:
            if ch == "(":
                d += 1
                m = max(m, d)
            else:
                d -= 1
        out.append(m)
    return out


def _rand_group(r, pairs):
    s = []
    depth = opens = 0
    while opens < pairs or depth > 0:
        if opens < pairs and (depth == 0 or r.random() < 0.55):
            s.append("(")
            depth += 1
            opens += 1
        else:
            s.append(")")
            depth -= 1
    return "".join(s)


def gen_P006():
    r = _rng("P006")
    cases = [
        "(()()) ((())) () ((())()())",
        "() (()) ((())) (((())))",
        "(()(())((())))",
        "()",
        "(())",
        "()()()",
        "() () ()",
        "((((((((((()))))))))))",
        "(()) ()",
        "() (())",
        "(()()()()) ()",
        "((()))(()) ()",
    ]
    cases = [(c,) for c in cases]
    for _ in range(150):
        k = r.randint(1, 6)
        cases.append((" ".join(_rand_group(r, r.randint(1, 12)) for _ in range(k)),))
    return cases


# --------------------------------------------------------------------------------------
# P009 rolling_max
# --------------------------------------------------------------------------------------
def ref_P009(numbers):
    out = []
    cur = None
    for x in numbers:
        cur = x if cur is None or x > cur else cur
        out.append(cur)
    return out


def gen_P009():
    r = _rng("P009")
    cases = [[], [1], [1, 2, 3, 2, 3, 4, 2], [4, 3, 2, 1], [3, 2, 3, 100, 3], [-5, -6, -3, -4],
             [0], [-1], [5, 5, 5], [1, 2, 3, 4], [10 ** 12, -10 ** 12, 10 ** 12 + 1, 0],
             [-3, -2, -1, -5, -10], [2, 1, 3, 1, 4, 1, 5, 1]]
    for _ in range(100):
        n = r.randint(0, 30)
        lo, hi = r.choice([(-100, 100), (-5, 5), (0, 10 ** 6), (-10 ** 9, 10 ** 9)])
        cases.append([r.randint(lo, hi) for _ in range(n)])
    return [(c,) for c in cases]


# --------------------------------------------------------------------------------------
# P022 filter_integers
# --------------------------------------------------------------------------------------
def ref_P022(values):
    return [v for v in values if type(v) is int]


_P022_POOL = [-5, 0, 1, 7, 42, 100, 10 ** 20, -10 ** 20,
              3.14, -2.5, 0.5, 1e-5, 2.75, 1234.5,
              "a", "", "5", "abc", " ", "3.14", "True",
              None, [], [1, 2], [[3]], {}, {"a": 1}, (), (1, 2), 1j, 2 + 3j, b"a", {1, 2}]


def gen_P022():
    r = _rng("P022")
    cases = [["a", 3.14, 5], [1, 2, 3, "abc", {}, []], [], [4, {}, [], 23.2, 9, "adasd"],
             [3, "c", 3, 3, "a", "b"], [1, [2, 3], (4, 5), 6], [None, None], ["1", "2"],
             [1.5, 2.5], [7], [7, 7, 7], [-1, -2, -3], [0], [[1], [2]], [{1: 2}, 9]]
    for _ in range(150):
        n = r.randint(0, 10)
        cases.append([copy.deepcopy(r.choice(_P022_POOL)) for _ in range(n)])
    return [(c,) for c in cases]


# --------------------------------------------------------------------------------------
# P023 strlen
# --------------------------------------------------------------------------------------
def ref_P023(string):
    return len(string)


def gen_P023():
    r = _rng("P023")
    cases = ["", "abc", " ", "a", "hello world", "\n", "\t\n ", "a b c", "héllo wörld",
             "日本語", "\U0001F600", "x" * 1000, "abc" * 3333, "0123456789", "a\x00b",
             "  leading and trailing  ", "tab\there"]
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 \t\n.,;:!?'\"()-_éü中"
    for _ in range(100):
        n = r.randint(0, 60)
        cases.append("".join(r.choice(alphabet) for _ in range(n)))
    return [(c,) for c in cases]


# --------------------------------------------------------------------------------------
# P032 find_zero
# --------------------------------------------------------------------------------------
_P032_HEADER = '''import math


def poly(xs: list, x: float):
    """
    Evaluates polynomial with coefficients xs at point x.
    return xs[0] + xs[1] * x + xs[1] * x^2 + .... xs[n] * x^n
    """
    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])
'''


def gen_P032():
    r = _rng("P032")
    cases = [[1, 2], [-6, 11, -6, 1], [0, 1], [0, -1], [5, 3], [-5, 3], [0, 0, 0, 1], [0, 0, 0, -3],
             [1, 0, 0, 0, 0, 1], [-1, 0, 0, 0, 0, 1], [2, 0, 0, 1], [1, 1, 1, 1],
             [-5000, 1], [-1000, 0, 0, 1], [-1000000, 0, 0, 1], [3, -2, 0, 0, 0, 7], [1, -1, 1, -1, 1, -1],
             [1, -3, 3, -1, 0, 0, 0, 1], [10, 10, 10, 10, 10, 10, 10, 1], [-10, 0, 0, 0, 0, 0, 0, 10],
             [100, -100, 1, 1], [-1, 100], [1, -100, 1, 1], [0.5, 0.25], [-0.5, 0.0, 0.0, 2.0],
             [7, -7, 7, -7, 7, -7, 7, -7], [-8, 1, 0, 0, 0, 0, 0, 1]]
    for _ in range(160):  # same family as the usual HumanEval check: even length, nonzero ints
        nc = 2 * r.randint(1, 4)
        cases.append([r.choice([c for c in range(-10, 11) if c != 0]) for _ in range(nc)])
    for _ in range(60):  # zeros allowed inside, nonzero leading coefficient
        nc = 2 * r.randint(1, 4)
        cs = [r.randint(-10, 10) for _ in range(nc)]
        while cs[-1] == 0:
            cs[-1] = r.randint(-10, 10)
        cases.append(cs)
    for _ in range(40):  # fractional coefficients
        nc = 2 * r.randint(1, 4)
        cs = [round(r.uniform(-10, 10), 2) for _ in range(nc)]
        while cs[-1] == 0:
            cs[-1] = round(r.uniform(-10, 10), 2)
        cases.append(cs)
    for _ in range(30):  # wider magnitudes
        nc = 2 * r.randint(1, 3)
        cs = [r.randint(-1000, 1000) for _ in range(nc)]
        while cs[-1] == 0:
            cs[-1] = r.randint(-1000, 1000)
        cases.append(cs)
    return [(c,) for c in cases]


def ref_P032(xs):
    # Not a reference solution: the grader checks the residual of the returned root instead.
    return None


def _exact_poly(xs, x):
    """(value, scale) of sum(xs[i]*x^i), exactly (rational arithmetic on the float's exact value)."""
    fx = Fraction(x)
    val = Fraction(0)
    scale = Fraction(0)
    p = Fraction(1)
    for c in xs:
        fc = Fraction(c)
        val += fc * p
        scale += abs(fc) * abs(p)
        p *= fx
    return val, scale


def cmp_P032(args, exp, got):
    x = _decode_number(got)
    if x is None:
        return False
    x = float(x)
    if not math.isfinite(x):
        return False
    xs = args[0]
    val, scale = _exact_poly(xs, x)
    a = abs(val)
    return a < Fraction(1, 10000) or a <= scale * Fraction(1, 10 ** 12)


def exp_P032(*a):
    return None


# --------------------------------------------------------------------------------------
# P039 prime_fib
# --------------------------------------------------------------------------------------
def ref_P039(n):
    count = 0
    a, b = 1, 2
    while True:
        if _is_prime(b):
            count += 1
            if count == n:
                return b
        a, b = b, a + b


def gen_P039():
    return [(n,) for n in range(1, 12)]


# --------------------------------------------------------------------------------------
# P052 below_threshold
# --------------------------------------------------------------------------------------
def ref_P052(l, t):
    for e in l:
        if e >= t:
            return False
    return True


def gen_P052():
    r = _rng("P052")
    cases = [([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5), ([], 5), ([], -5), ([], 0), ([5], 5), ([4], 5),
             ([-1, -2], -1), ([1, 2, 3], 4), ([1, 2, 3], 3), ([0], 0), ([-3, -2, -1], 0),
             ([1.5, 2.5], 3), ([1.5, 3.0], 3), ([1, 2, 3, 10 ** 12], 10 ** 12), ([1, 2, 3, 10 ** 12], 10 ** 12 + 1),
             ([1, 2, 3, 4, 5], 5), ([1, 2, 3, 4, 5], 6), ([5, 1, 2, 3, 4], 5), ([6, 1, 2, 3, 4], 5),
             ([1, 2, 3, 4, 100], 5), ([100, 1, 2], 5), ([-10, -20], -5), ([-10, -20], -10), ([0, 0, 0], 1),
             ([0, 0, 0], 0)]
    for _ in range(150):
        n = r.randint(0, 12)
        lo, hi = r.choice([(-50, 50), (0, 10), (-1000, 1000)])
        lst = [r.randint(lo, hi) for _ in range(n)]
        if lst and r.random() < 0.6:
            t = max(lst) + r.choice([-1, 0, 0, 1, 1, 2])
        else:
            t = r.randint(lo, hi)
        cases.append((lst, t))
    return [(list(a), b) for a, b in cases]


# --------------------------------------------------------------------------------------
# P063 fibfib
# --------------------------------------------------------------------------------------
def ref_P063(n):
    a, b, c = 0, 0, 1
    if n == 0:
        return 0
    if n == 1:
        return 0
    for _ in range(n - 2):
        a, b, c = b, c, a + b + c
    return c


def gen_P063():
    ns = list(range(0, 41)) + [45, 50, 60, 75, 100, 150]
    return [(n,) for n in ns]


# --------------------------------------------------------------------------------------
# P076 is_simple_power
# --------------------------------------------------------------------------------------
def ref_P076(x, n):
    if x == 1:
        return True
    if n == 1:
        return False
    p = n
    while p < x:
        p *= n
    return p == x


def gen_P076():
    r = _rng("P076")
    cases = [(1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3), (16, 2), (143214, 16), (4, 2), (9, 3), (16, 4),
             (24, 2), (128, 4), (12, 6), (1, 1), (1, 12), (2, 1), (7, 1), (1, 2), (5, 5), (2, 5), (4, 5),
             (243, 3), (125, 5), (1000, 10), (10 ** 15, 10), (10 ** 15 + 1, 10), (7 ** 20, 7),
             (7 ** 20 - 1, 7), (2 ** 62, 2), (2 ** 64, 2), (2 ** 64 + 1, 2), (3 ** 39, 3), (3 ** 39 + 1, 3),
             (3 ** 39 - 1, 3), (5 ** 25, 5), (6 ** 3, 6), (6 ** 3, 36), (36, 6), (35, 6), (37, 6),
             (64, 8), (64, 4), (64, 2), (64, 16), (64, 3), (81, 9), (81, 3), (81, 27), (1024, 32),
             (1024, 10), (100, 10), (1000000, 100), (999999, 100), (10 ** 18, 10), (10 ** 18, 1000),
             (10 ** 18, 100000), (2 ** 100, 2), (2 ** 100, 4), (2 ** 100, 8), (2 ** 100, 3),
             (2 ** 100 + 1, 2), (2 ** 100, 2 ** 50), (2 ** 100, 2 ** 99), (2 ** 100, 2 ** 101),
             (15, 2), (17, 2), (9, 2), (27, 3), (28, 3), (26, 3), (0 + 10, 10), (11, 10)]
    for _ in range(100):
        base = r.randint(2, 20)
        k = r.randint(0, 25)
        v = base ** k
        cases.append((v, base))
        cases.append((max(1, v + r.choice([-1, 1])), base))
    for _ in range(60):
        cases.append((r.randint(1, 5000), r.randint(1, 30)))
    return cases


# --------------------------------------------------------------------------------------
# P099 closest_integer
# --------------------------------------------------------------------------------------
def ref_P099(value):
    from decimal import Decimal, ROUND_HALF_UP
    return int(Decimal(value).to_integral_value(rounding=ROUND_HALF_UP))


def gen_P099():
    r = _rng("P099")
    cases = ["10", "15.3", "14.5", "-14.5", "0", "0.5", "-0.5", "1.5", "2.5", "-1.5", "-2.5", "3.49", "3.51",
             "-3.49", "-3.51", "0.4", "-0.4", "100.0", "-100", "99999999.5", "-99999999.5", "1234567.4999",
             "7.0000001", "0.99999", "10.50", "-10.50", "2.50000", "12.0", "-7", "3.5", "-3.5", "4.5", "-4.5",
             "5.5", "-5.5", "6.5", "0.6", "-0.6", "0.49", "-0.49", "1.4", "1.6", "-1.4", "-1.6", "123456789",
             "-123456789", "-0.5000", "0.0", "2.0", "21.5", "-21.5", "1000000.5", "-1000000.5"]
    for _ in range(150):
        sign = r.choice(["", "-"])
        ip = str(r.randint(0, 10 ** r.randint(1, 8)))
        nf = r.randint(0, 4)
        if nf == 0:
            s = sign + ip
        else:
            if r.random() < 0.35:
                frac = "5" + "0" * (nf - 1)
            else:
                frac = "".join(r.choice("0123456789") for _ in range(nf))
            s = sign + ip + "." + frac
        cases.append(s)
    return [(c,) for c in cases]


# --------------------------------------------------------------------------------------
# P102 choose_num
# --------------------------------------------------------------------------------------
def ref_P102(x, y):
    if x > y:
        return -1
    if y % 2 == 0:
        return y
    if y - 1 >= x:
        return y - 1
    return -1


def gen_P102():
    r = _rng("P102")
    cases = [(12, 15), (13, 12), (33, 12354), (5234, 5233), (6, 29), (27, 10), (7, 7), (546, 546), (1, 1),
             (1, 2), (2, 2), (1, 3), (3, 4), (3, 3), (2, 3), (10 ** 12 + 1, 10 ** 12 + 3), (1, 10 ** 18 + 1),
             (1, 10 ** 18), (10 ** 18, 10 ** 18), (10 ** 18 + 1, 10 ** 18 + 1), (8, 9), (9, 10), (9, 9), (10, 10),
             (4, 5), (5, 6), (5, 5), (100, 101), (101, 101), (101, 102), (2, 4), (3, 5), (3, 6)]
    for _ in range(150):
        a = r.randint(1, 60)
        b = r.randint(1, 60)
        cases.append((a, b))
    for _ in range(40):
        a = r.randint(1, 10 ** 9)
        cases.append((a, a + r.randint(0, 5)))
        cases.append((a, max(1, a - r.randint(1, 5))))
    return cases


# --------------------------------------------------------------------------------------
# P112 reverse_delete
# --------------------------------------------------------------------------------------
def ref_P112(s, c):
    res = "".join(ch for ch in s if ch not in c)
    return (res, res == res[::-1])


def gen_P112():
    r = _rng("P112")
    cases = [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"), ("dwik", "w"), ("a", "a"),
             ("abcdedcba", ""), ("abcdedcba", "v"), ("vabba", "v"), ("mamma", "mia"), ("", ""), ("", "abc"),
             ("a", ""), ("a", "b"), ("ab", "c"), ("aa", ""), ("aba", "b"), ("abba", "a"), ("Abba", "x"),
             ("AbBa", "x"), ("Aba", "x"), ("aBa", "B"), ("race car", ""), ("race car", " "), ("a man a plan", " "),
             ("abc", "abc"), ("abcabc", "bb"), ("xyzzyx", "q"), ("12321", "3"), ("1231", "1"), ("a,b,a", ","),
             ("hello", "l"), ("hello", "lh"), ("level", "e"), ("level", "l"), ("aabb", "ab"), ("ab", "ba")]
    alpha = "abcABC12 ,"
    for _ in range(200):
        mode = r.random()
        if mode < 0.4:
            half = "".join(r.choice(alpha[:5]) for _ in range(r.randint(0, 6)))
            mid = r.choice(["", "", r.choice(alpha)])
            core = half + mid + half[::-1]
            noise = "".join(r.choice("xyz") for _ in range(r.randint(0, 4)))
            s = list(core)
            for ch in noise:
                s.insert(r.randint(0, len(s)), ch)
            s = "".join(s)
            c = "".join(r.sample("xyz", r.randint(0, 3)))
            if r.random() < 0.3:
                c += r.choice("xyz")
        else:
            s = "".join(r.choice(alpha) for _ in range(r.randint(0, 12)))
            c = "".join(r.choice(alpha) for _ in range(r.randint(0, 4)))
        cases.append((s, c))
    return cases


# --------------------------------------------------------------------------------------
# P123 get_odd_collatz
# --------------------------------------------------------------------------------------
def ref_P123(n):
    out = set()
    while True:
        if n % 2 == 1:
            out.add(n)
        if n == 1:
            break
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    return sorted(out)


def gen_P123():
    ns = list(range(1, 201)) + [27, 97, 871, 6171, 10 ** 6, 837799, 2 ** 20, 2 ** 40, 10 ** 9 + 7, 7 ** 12]
    return [(n,) for n in ns]


# --------------------------------------------------------------------------------------
# P124 valid_date
# --------------------------------------------------------------------------------------
_DAYS = {1: 31, 2: 29, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}


def ref_P124(date):
    m = re.fullmatch(r"([0-9]{2})-([0-9]{2})-([0-9]{4})", date)
    if not m:
        return False
    mo, d = int(m.group(1)), int(m.group(2))
    if mo < 1 or mo > 12:
        return False
    return 1 <= d <= _DAYS[mo]


def gen_P124():
    r = _rng("P124")
    cases = ["03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020", "06/04/2020", "01-01-2007", "03-32-2011", "",
             "04-31-3000", "06-06-2005", "21-31-2000", "04-12-2003", "04122003", "20030412", "2003-04", "2003-04-12",
             "04-2003", "02-29-2000", "02-29-2001", "02-30-2000", "02-30-2001", "02-28-2001", "02-31-2001",
             "12-31-2000", "12-32-2000", "13-01-2000", "00-10-2000", "00-00-0001", "01-00-2000", "01-31-1999",
             "01-32-1999", "04-30-1999", "04-31-1999", "09-30-2020", "09-31-2020", "11-30-2020", "11-31-2020",
             "06-30-2020", "06-31-2020", "07-31-2020", "08-31-2020", "10-31-2020", "05-31-2020", "03-31-2020",
             "03-11/2000", "03/11-2000", "03.11.2000", "03 11 2000", "03_11_2000", "03:11:2000", "03-11", "03-11-",
             "-03-11", "03-11-2000-01", "03-11-2000-", "2000-03-11", "ab-cd-efgh", "03-11-abcd", "0x-11-2000",
             "mm-dd-yyyy", "03-ab-2000", "03-11-2o00", "0311-2000", "03112000", "-", "--", "---", "03--11-2000",
             "-3-11-2000", "03-11--2000", "03-11-20 0", "0a-11-2000", "03-1a-2000", "99-99-9999", "10-10-1010",
             "07-04-1776", "12-25-9999", "01-01-0001", "02-29-1900", "02-29-2100", "02-29-2024", "2-29-2024x"]
    cases = [(c,) for c in cases]
    for mo in range(0, 14):
        for d in list(range(0, 34)) + [99]:
            cases.append(("%02d-%02d-%04d" % (mo, d, 2001),))
    for _ in range(60):
        cases.append(("%02d-%02d-%04d" % (r.randint(0, 99), r.randint(0, 99), r.randint(1, 9999)),))
    return cases


# --------------------------------------------------------------------------------------
# P126 is_sorted
# --------------------------------------------------------------------------------------
def ref_P126(lst):
    cnt = {}
    for v in lst:
        cnt[v] = cnt.get(v, 0) + 1
    if any(c > 2 for c in cnt.values()):
        return False
    return all(lst[i - 1] <= lst[i] for i in range(1, len(lst)))


def gen_P126():
    r = _rng("P126")
    cases = [[5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6, 7], [1, 3, 2, 4, 5, 6, 7],
             [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4], [], [0], [0, 0], [0, 0, 0], [1, 1], [1, 1, 1], [2, 1], [1, 2],
             [3, 3, 3], [1, 1, 2, 2, 3, 3], [1, 1, 2, 2, 2], [1, 2, 2, 1], [2, 1, 1], [1, 1, 2, 1], [1, 2, 1],
             [1, 2, 3, 3], [1, 1, 1, 2, 3], [1, 2, 3, 3, 3], [5, 4, 3, 2, 1], [1, 2, 3, 4, 3], [10, 20, 30, 40],
             [1, 100, 10000, 10 ** 9], [10 ** 9, 1], [4, 4], [4, 5, 5, 6, 6, 7, 7], [2, 2, 1, 1], [3, 1, 2],
             [1, 3, 3, 3], [7, 7, 7, 7], [1, 2, 2, 3, 3, 3], [1, 1, 2, 3, 3, 4, 4, 5]]
    for _ in range(200):
        mode = r.random()
        if mode < 0.5:
            vals = sorted(r.sample(range(0, 30), r.randint(1, 8)))
            lst = []
            for v in vals:
                lst += [v] * r.choice([1, 1, 1, 2, 2, 3])
            if r.random() < 0.25 and len(lst) > 1:
                i = r.randrange(len(lst) - 1)
                lst[i], lst[i + 1] = lst[i + 1], lst[i]
        else:
            lst = [r.randint(0, 6) for _ in range(r.randint(0, 9))]
        cases.append(lst)
    return [(c,) for c in cases]


# --------------------------------------------------------------------------------------
# P127 intersection
# --------------------------------------------------------------------------------------
def ref_P127(interval1, interval2):
    lo = max(interval1[0], interval2[0])
    hi = min(interval1[1], interval2[1])
    length = hi - lo
    if length >= 2 and _is_prime(length):
        return "YES"
    return "NO"


def gen_P127():
    r = _rng("P127")
    cases = [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)), ((1, 3), (2, 4)), ((0, 5), (3, 8)),
             ((0, 5), (2, 8)), ((0, 10), (2, 8)), ((0, 4), (0, 4)), ((5, 7), (0, 3)), ((-4, -1), (-5, 0)),
             ((0, 0), (0, 0)), ((2, 2), (2, 2)), ((1, 100), (0, 98)), ((0, 2), (0, 2)), ((0, 3), (0, 3)),
             ((0, 1), (0, 1)), ((0, 7), (0, 100)), ((0, 9), (0, 100)), ((0, 11), (-5, 11)), ((-10, -3), (-8, 0)),
             ((1, 5), (6, 9)), ((1, 5), (5, 9)), ((1, 5), (7, 9)), ((3, 5), (1, 8)), ((3, 6), (1, 8)),
             ((0, 10 ** 6 + 3), (0, 10 ** 6 + 3)), ((0, 10 ** 6 + 4), (0, 10 ** 6 + 4)),
             ((-10 ** 6, 10 ** 6), (-10 ** 6, 10 ** 6)), ((-10 ** 6, 10 ** 6 - 1), (-10 ** 6, 10 ** 6)),
             ((-50, 50), (-47, 60)), ((0, 13), (0, 13)), ((-7, 6), (-7, 6)), ((-7, 6), (-6, 7)), ((2, 3), (2, 3)),
             ((-1, 0), (-1, 0)), ((-1, 1), (-1, 1)), ((-1, 2), (-1, 2)), ((-3, 3), (-3, 3)), ((-2, 3), (-2, 3))]
    for _ in range(300):
        a = r.randint(-30, 30)
        b = r.randint(a, a + r.randint(0, 40))
        c = r.randint(-30, 30)
        d = r.randint(c, c + r.randint(0, 40))
        cases.append(((a, b), (c, d)))
    for _ in range(40):
        a = r.randint(-1000, 1000)
        b = a + r.randint(0, 2000)
        c = r.randint(-1000, 1000)
        d = c + r.randint(0, 2000)
        cases.append(((a, b), (c, d)))
    return cases


# --------------------------------------------------------------------------------------
# P128 prod_signs
# --------------------------------------------------------------------------------------
def ref_P128(arr):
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


def gen_P128():
    r = _rng("P128")
    cases = [[1, 2, 2, -4], [0, 1], [], [-1], [1], [-1, -1], [0], [5, -3, 0, 2], [-1, -2, -3], [10 ** 15, -10 ** 15],
             [1, 1, 1], [-1, 1], [-5], [7], [0, 0], [-1, -1, -1, -1], [3, -3, 3, -3], [1, 2, 3, -4, 5], [2, 0, -2],
             [-10 ** 12], [1, -1, 0], [-2, -3], [-2, -3, -4], [100, -200, 300, -400, 500]]
    for _ in range(150):
        n = r.randint(0, 9)
        lo, hi = r.choice([(-10, 10), (-3, 3), (-100, 100), (-10 ** 9, 10 ** 9)])
        cases.append([r.randint(lo, hi) for _ in range(n)])
    return [(c,) for c in cases]


# --------------------------------------------------------------------------------------
# P135 can_arrange
# --------------------------------------------------------------------------------------
def ref_P135(arr):
    ans = -1
    for i in range(1, len(arr)):
        if arr[i] < arr[i - 1]:
            ans = i
    return ans


def gen_P135():
    r = _rng("P135")
    cases = [[1, 2, 4, 3, 5], [1, 2, 3], [], [5], [3, 2, 1], [1, 2, 4, 5, 3], [2, 1], [4, 1, 2, 3], [1, 3, 2, 4],
             [10, 1, 20, 5], [-1, -2, 3, -5], [1, 2], [5, 4], [1, 2, 3, 4, 5, 6, 7, 8], [8, 7, 6, 5, 4, 3, 2, 1],
             [1, 5, 2, 3, 4], [2, 3, 4, 5, 1], [1, 2, 3, 5, 4, 6, 7], [1, 2, 3, 5, 4, 6, 7, 3.5], [0, -1],
             [-3, -2, -1], [-1, -2, -3], [10 ** 9, 1, 10 ** 10], [1, 10 ** 9, 2, 3]]
    cases = [c for c in cases if len(set(c)) == len(c)]
    for _ in range(200):
        n = r.randint(0, 12)
        lo, hi = r.choice([(-20, 20), (0, 100), (-10 ** 6, 10 ** 6)])
        cases.append(r.sample(range(lo, hi + 1), min(n, hi - lo + 1)))
    for _ in range(30):  # mostly sorted with a single descent somewhere
        n = r.randint(2, 12)
        base = sorted(r.sample(range(-50, 50), n))
        i = r.randrange(n - 1)
        base[i], base[i + 1] = base[i + 1], base[i]
        cases.append(base)
    return [(c,) for c in cases]


# --------------------------------------------------------------------------------------
# Task table
# --------------------------------------------------------------------------------------
def _task(func, gen, ref, header="", cmp=None, timeout=10.0):
    return {"func": func, "gen": gen, "ref": ref, "header": header, "cmp": cmp, "timeout": timeout}


TASKS = {
    "P000": _task("has_close_elements", gen_P000, ref_P000, "from typing import List\n"),
    "P002": _task("truncate_number", gen_P002, ref_P002, "", cmp_P002),
    "P006": _task("parse_nested_parens", gen_P006, ref_P006, "from typing import List\n"),
    "P009": _task("rolling_max", gen_P009, ref_P009, "from typing import List, Tuple\n"),
    "P022": _task("filter_integers", gen_P022, ref_P022, "from typing import List, Any\n"),
    "P023": _task("strlen", gen_P023, ref_P023),
    "P032": _task("find_zero", gen_P032, exp_P032, _P032_HEADER, cmp_P032),
    "P039": _task("prime_fib", gen_P039, ref_P039),
    "P052": _task("below_threshold", gen_P052, ref_P052),
    "P063": _task("fibfib", gen_P063, ref_P063),
    "P076": _task("is_simple_power", gen_P076, ref_P076),
    "P099": _task("closest_integer", gen_P099, ref_P099),
    "P102": _task("choose_num", gen_P102, ref_P102),
    "P112": _task("reverse_delete", gen_P112, ref_P112),
    "P123": _task("get_odd_collatz", gen_P123, ref_P123),
    "P124": _task("valid_date", gen_P124, ref_P124),
    "P126": _task("is_sorted", gen_P126, ref_P126),
    "P127": _task("intersection", gen_P127, ref_P127),
    "P128": _task("prod_signs", gen_P128, ref_P128),
    "P135": _task("can_arrange", gen_P135, ref_P135),
}

_CACHE = {}


def _prepare(tid):
    """(case_args, expected_tagged) for a task; computed once per process."""
    if tid in _CACHE:
        return _CACHE[tid]
    t = TASKS[tid]
    cases = [tuple(copy.deepcopy(a)) for a in t["gen"]()]
    if t["cmp"] is cmp_P032:
        expected = [None] * len(cases)
    else:
        expected = [_norm(t["ref"](*copy.deepcopy(a))) for a in cases]
    _CACHE[tid] = (cases, expected)
    return _CACHE[tid]


# --------------------------------------------------------------------------------------
# Running a submission
# --------------------------------------------------------------------------------------
def _kill_group(pid):
    try:
        os.killpg(pid, signal.SIGKILL)
    except Exception:
        pass


def _run_child(code, func, header, case_reprs, timeout):
    tmp = tempfile.mkdtemp(prefix="b1grade_")
    try:
        runner = os.path.join(tmp, "runner.py")
        sub = os.path.join(tmp, "submission_code.txt")
        spec_p = os.path.join(tmp, "spec.json")
        out_p = os.path.join(tmp, "result.json")
        work = os.path.join(tmp, "cwd")
        os.mkdir(work)
        with open(runner, "w", encoding="utf-8") as fh:
            fh.write(_CHILD_SRC)
        with open(sub, "w", encoding="utf-8", errors="surrogatepass") as fh:
            fh.write(code)
        with open(spec_p, "w", encoding="utf-8") as fh:
            json.dump({"func": func, "header": header, "cases": case_reprs,
                       "cpu": int(timeout) + 3, "mem": 8 << 30}, fh)
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
        env.update({"PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                    "MKL_NUM_THREADS": "1", "PYTHONIOENCODING": "utf-8"})
        proc = subprocess.Popen([sys.executable or "python3", "-I", runner, sub, spec_p, out_p],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                cwd=work, env=env, start_new_session=True)
        try:
            try:
                proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                return None
        finally:
            _kill_group(proc.pid)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
        if not os.path.exists(out_p):
            return None
        with open(out_p, "r", encoding="utf-8") as fh:
            return json.load(fh)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _verify(task_id, code):
    tid = str(task_id).strip()
    if tid not in TASKS:
        return "FAIL"
    if isinstance(code, (bytes, bytearray)):
        code = bytes(code).decode("utf-8")
    if not isinstance(code, str) or not code.strip():
        return "FAIL"
    t = TASKS[tid]
    cases, expected = _prepare(tid)
    reprs = [ascii(c) for c in cases]
    res = _run_child(code, t["func"], t["header"], reprs, t["timeout"])
    if not isinstance(res, dict) or res.get("status") != "ok":
        return "FAIL"
    got = res.get("results")
    if not isinstance(got, list) or len(got) != len(cases):
        return "FAIL"
    cmp = t["cmp"]
    for args, exp, g in zip(cases, expected, got):
        if cmp is None:
            if g != exp:
                return "FAIL"
        else:
            if not cmp(args, exp, g):
                return "FAIL"
    return "PASS"


def verify(task_id: str, code: str) -> str:
    try:
        return "PASS" if _verify(task_id, code) == "PASS" else "FAIL"
    except BaseException:  # the grader must never raise
        return "FAIL"


if __name__ == "__main__":  # tiny CLI: python verifier.py P000 path/to/solution.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], "r", encoding="utf-8") as _fh:
            print(verify(sys.argv[1], _fh.read()))
