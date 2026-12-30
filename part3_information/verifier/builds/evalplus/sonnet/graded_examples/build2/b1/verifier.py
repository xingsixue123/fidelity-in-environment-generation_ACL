"""Hidden grader for the function-level tasks P000 ... P135.

    verify(task_id, code) -> "PASS" | "FAIL"

The submission is executed in a separate Python process (this very file, run in
``--child`` mode) with resource limits, a per-call time limit and an overall
wall-clock limit enforced by the parent.  Nothing from the submission is ever
executed in the process that imports this module.  See DECISIONS.md for the
per-task decisions (valid inputs, comparison rules, time limits).
"""
import os
import sys

# --------------------------------------------------------------------------
# Parent side
# --------------------------------------------------------------------------

PER_CALL_LIMIT = 4.0     # seconds for a single call of the submitted function
LOAD_LIMIT = 5.0         # seconds for executing the submission's top-level code
TOTAL_LIMIT = 20.0       # wall-clock limit for the whole child process

TASK_IDS = ("P000", "P002", "P006", "P009", "P022", "P023", "P032", "P039",
            "P052", "P063", "P076", "P099", "P102", "P112", "P123", "P124",
            "P126", "P127", "P128", "P135")


def verify_detail(task_id, code):
    """Returns (verdict, reason).  Never raises."""
    try:
        return _verify_detail(task_id, code)
    except BaseException as e:  # the grader must never raise
        return "FAIL", "grader error: %r" % (e,)


def verify(task_id, code):
    return verify_detail(task_id, code)[0]


def _verify_detail(task_id, code):
    import json
    import shutil
    import signal
    import subprocess
    import tempfile

    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        return "FAIL", "unknown task id"
    if not isinstance(code, str):
        return "FAIL", "code is not a string"
    tmp = tempfile.mkdtemp(prefix="verif_")
    proc = None
    try:
        code_path = os.path.join(tmp, "submission_code.txt")
        res_path = os.path.join(tmp, "result.json")
        with open(code_path, "w", encoding="utf-8", errors="surrogatepass") as f:
            f.write(code)
        token = os.urandom(8).hex()
        env = dict(os.environ)
        for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
            env[k] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        cmd = [sys.executable or "python3", os.path.abspath(__file__), "--child", task_id,
               code_path, res_path, token]
        proc = subprocess.Popen(cmd, cwd=tmp, env=env,
                                stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL,
                                start_new_session=True)
        try:
            proc.wait(timeout=TOTAL_LIMIT)
        except subprocess.TimeoutExpired:
            return "FAIL", "overall time limit exceeded"
        if not os.path.exists(res_path):
            return "FAIL", "child died without a verdict (exit code %r)" % (proc.returncode,)
        try:
            with open(res_path, "r", encoding="utf-8") as f:
                res = json.load(f)
        except Exception:
            return "FAIL", "unreadable result"
        if res.get("token") != token:
            return "FAIL", "bad token"
        if res.get("verdict") == "PASS":
            return "PASS", "ok"
        return "FAIL", str(res.get("reason", ""))
    finally:
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
            try:
                proc.wait(timeout=2)
            except Exception:
                pass
        shutil.rmtree(tmp, ignore_errors=True)


# --------------------------------------------------------------------------
# Child side: everything below is only used inside the child process
# (and by the self tests).
# --------------------------------------------------------------------------

import math
import random
import re
from fractions import Fraction

ENTRY = {
    "P000": "has_close_elements", "P002": "truncate_number",
    "P006": "parse_nested_parens", "P009": "rolling_max",
    "P022": "filter_integers", "P023": "strlen", "P032": "find_zero",
    "P039": "prime_fib", "P052": "below_threshold", "P063": "fibfib",
    "P076": "is_simple_power", "P099": "closest_integer",
    "P102": "choose_num", "P112": "reverse_delete",
    "P123": "get_odd_collatz", "P124": "valid_date", "P126": "is_sorted",
    "P127": "intersection", "P128": "prod_signs", "P135": "can_arrange",
}

# ---- small helpers -------------------------------------------------------


def _is_prime(n):
    """Deterministic for n < 3.3e24, overwhelmingly reliable above."""
    if n < 2:
        return False
    small = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for p in small:
        if n % p == 0:
            return n == p
    d, r = n - 1, 0
    while d % 2 == 0:
        d //= 2
        r += 1
    for a in small:
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(r - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def _next_prime(n):
    n += 1
    while not _is_prime(n):
        n += 1
    return n


# A test is (args_tuple, expected, mode).  mode in:
#   "eq"     exact comparison (== plus container / type sanity)
#   "float"  numeric comparison with tolerance
#   "zero"   find_zero oracle (expected is None)
# ---------------------------------------------------------------------------

# ---- P000 ------------------------------------------------------------------


def ref_has_close(numbers, threshold):
    n = len(numbers)
    for i in range(n):
        for j in range(i + 1, n):
            if abs(numbers[i] - numbers[j]) < threshold:
                return True
    return False


def tests_P000():
    rng = random.Random(1000)
    T = []

    def add(nums, thr):
        T.append(((list(nums), thr), ref_has_close(nums, thr), "eq"))

    add([1.0, 2.0, 3.0], 0.5)
    add([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3)
    add([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.3)
    add([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.05)
    add([1.0, 2.0, 5.9, 4.0, 5.0], 0.95)
    add([1.0, 2.0, 5.9, 4.0, 5.0], 0.8)
    add([1.0, 2.0, 3.0, 4.0, 5.0, 2.0], 0.1)
    add([1.1, 2.2, 3.1, 4.1, 5.1], 1.0)
    add([1.1, 2.2, 3.1, 4.1, 5.1], 0.5)
    add([1.0, 2.0, 3.0, 4.0, 5.0], 1.0)      # boundary: strict "<"
    add([1.0, 2.0, 3.0], 1.0)
    add([1.0, 2.0], 1.5)
    add([1.0, 2.0], 1.0)
    add([], 1.0)
    add([5.0], 10.0)
    add([1.0, 1.0], 0.0)
    add([1.0, 1.0], 0.1)
    add([1.0, 1.0], 1e-9)
    add([-1.0, -2.5, 4.0], 1.0)
    add([-1.0, -1.5, 4.0], 1.0)
    add([0.0, 100.0, 50.0], 49.0)
    add([0.0, 100.0, 50.0], 51.0)
    add([3.0, 1.0, 2.0], 1.0)
    add([3.0, 1.0, 2.0], 1.5)
    add([10.0, 0.0, 20.0, 30.0, 40.0], 10.0)
    add([10.0, 0.0, 20.0, 30.0, 40.0], 10.5)
    add([1, 2, 3], 2)
    add([1, 4, 8], 3)
    add([1, 4, 8], 3.5)
    add([1.0, 2.0], -1.0)
    add([1e6, 1e6 + 0.5], 0.75)
    add([1e6, 1e6 + 0.5], 0.5)
    add([0.001, 0.002, 0.004], 0.0015)
    add([0.001, 0.003, 0.007], 0.0015)
    # random lists on a binary grid (all arithmetic exact)
    for _ in range(80):
        n = rng.randint(0, 30)
        span = rng.choice([8, 50, 400])
        nums = [rng.randint(-span * 4, span * 4) * 0.25 for _ in range(n)]
        thr = rng.randint(0, 24) * 0.125
        add(nums, thr)
    # lists that are well separated / have a known minimum gap
    for _ in range(40):
        n = rng.randint(2, 40)
        base = rng.sample(range(-500, 500), n)
        nums = [b * 0.5 for b in base]
        gap = min(abs(a - b) for i, a in enumerate(nums) for b in nums[i + 1:])
        add(nums, gap)               # exactly the min gap -> False (strict)
        add(nums, gap + 0.25)        # -> True
        add(nums, gap - 0.25)        # -> False
    # a few larger inputs
    nums = [float(i * 3) for i in range(1000)]
    rng.shuffle(nums)
    add(nums, 3.0)
    add(nums, 3.5)
    nums = [float(i * 2) for i in range(1000)] + [1999.0 + 0.5]
    rng.shuffle(nums)
    add(nums, 1.0)
    add(nums, 0.25)
    return T


# ---- P002 ------------------------------------------------------------------


def tests_P002():
    rng = random.Random(1002)
    vals = [3.5, 1.33, 123.456, 0.5, 0.1, 5.5, 2.75, 1e-323, 5e-324, 1e-10,
            1e-300, 1.0, 2.0, 7.0, 100.0, 0.999999, 99999.99, 3.14159265358979,
            1234.5678, 0.3, 10.1, 1e15 + 0.3, 4503599627370496.5, 1e22, 1e300,
            12345678901.0, 6.02e23, 0.25, 8.125, 2.0 ** -20, 2.0 ** 30 + 2.0 ** -10,
            1.7976931348623157e308, 2.2250738585072014e-308, 123456.789,
            0.000123, 42.42, 1e5 + 0.1, 19.99, 0.9999999999999999,
            1.0000000000000002, 9.999999999999998]
    for _ in range(40):
        vals.append(rng.uniform(0, 1e5))
    for _ in range(15):
        vals.append(rng.uniform(0, 10))
    for _ in range(10):
        vals.append(rng.random() * 10 ** rng.randint(-8, 3))
    T = []
    for v in vals:
        T.append(((v,), math.fmod(v, 1.0), "float"))
    return T


# ---- P006 ------------------------------------------------------------------


def ref_parse_nested(s):
    res = []
    for g in s.split():
        d = m = 0
        for ch in g:
            if ch == "(":
                d += 1
                m = max(m, d)
            elif ch == ")":
                d -= 1
        res.append(m)
    return res


def _rand_group(rng, pairs):
    out = []
    opens, depth = pairs, 0
    closes = pairs
    while opens or closes:
        if opens and (depth == 0 or rng.random() < 0.55):
            out.append("(")
            opens -= 1
            depth += 1
        else:
            out.append(")")
            closes -= 1
            depth -= 1
    return "".join(out)


def tests_P006():
    rng = random.Random(1006)
    T = []

    def add(s):
        T.append(((s,), ref_parse_nested(s), "eq"))

    for s in ["(()()) ((())) () ((())()())", "() (()) ((())) (((())))", "(()(())((())))",
              "()", "(())", "((()))", "()()()", "(()()) ()", "", "() () ()",
              "((((((((()))))))))", "()(())", "(()) () ((()))  (())",
              "  ()  (())  ", " ()", "() ", "((())) (()) ()", "(((()()))) ()"]:
        add(s)
    for _ in range(60):
        k = rng.randint(1, 8)
        groups = [_rand_group(rng, rng.randint(1, 9)) for _ in range(k)]
        add(" ".join(groups))
    for _ in range(15):
        k = rng.randint(1, 5)
        groups = [_rand_group(rng, rng.randint(1, 6)) for _ in range(k)]
        s = ""
        for g in groups:
            s += " " * rng.randint(0, 3) + g
        s += " " * rng.randint(0, 3)
        add(s)
    add(_rand_group(rng, 400))
    add("(" * 200 + ")" * 200 + " " + "()" * 300)
    return T


# ---- P009 ------------------------------------------------------------------


def ref_rolling_max(nums):
    out, cur = [], None
    for x in nums:
        cur = x if cur is None or x > cur else cur
        out.append(cur)
    return out


def tests_P009():
    rng = random.Random(1009)
    T = []

    def add(l):
        T.append(((list(l),), ref_rolling_max(l), "eq"))

    for l in [[1, 2, 3, 2, 3, 4, 2], [], [5], [-5], [0], [1, 2, 3, 4], [4, 3, 2, 1],
              [3, 2, 3, 100, 3], [-1, -2, -3, -4, -5, -4, -3, -2, -1],
              [-3, -3, -3], [0, 0, 0], [7, 7, 8, 8, 7], [-10, -1, -20, 5, -7],
              [10 ** 20, 5, 10 ** 21, -10 ** 30], [-10 ** 9, -10 ** 9 - 1]]:
        add(l)
    for _ in range(60):
        n = rng.randint(0, 40)
        lo, hi = rng.choice([(-10, 10), (-1000, 1000), (-50, -1), (0, 5), (-10 ** 9, 10 ** 9)])
        add([rng.randint(lo, hi) for _ in range(n)])
    add([rng.randint(-10 ** 6, 10 ** 6) for _ in range(2000)])
    add(list(range(1500)))
    add(list(range(1500, 0, -1)))
    return T


# ---- P022 ------------------------------------------------------------------


def ref_filter_integers(vals):
    return [v for v in vals if type(v) is int]


def tests_P022():
    rng = random.Random(1022)
    T = []

    def add(l):
        T.append(((list(l),), ref_filter_integers(l), "eq"))

    add(["a", 3.14, 5])
    add([1, 2, 3, "abc", {}, []])
    add([])
    add([True, False, None, 0, -10, "test", [], {}, 3.14])
    add([True, False])
    add([1, True, 2, False, 3])
    add([0, 1, -1, 10 ** 30, -10 ** 30])
    add([1.0, 2.0, 3.5, float("inf"), -0.0])
    add(["1", "2", "", "x"])
    add([None, None])
    add([[1, 2], (3, 4), {5, 6}, {"a": 7}, 8])
    add([1j, 2 + 3j, 4])
    add([b"a", bytearray(b"b"), 9])
    add([[], [[]], [1], 2, [[3]]])
    add([7, 7, 7, "7", 7.0])
    add([3, 2, 1, 0, -1])
    add(["a", "b", "c"])
    add([1.5, 2.5])
    pool = [0, 1, -1, 2, 42, -42, 10 ** 12, True, False, None, 1.5, 2.0, -3.25,
            "s", "7", "", [], [1], (1,), {}, {"k": 1}, {1}, 1j, b"x"]
    for _ in range(40):
        n = rng.randint(0, 25)
        add([rng.choice(pool) for _ in range(n)])
    add([rng.choice([1, "a", 2.5, True, None, [3], 9]) for _ in range(1000)])
    return T


# ---- P023 ------------------------------------------------------------------


def tests_P023():
    rng = random.Random(1023)
    strs = ["", "a", "abc", "hello world", " ", "   ", "\n", "a\nb\tc", "\x00", "a\x00b",
            "12345", "x" * 1000, "ab" * 50000, "é", "é", "\U0001F600",
            "\U0001F600\U0001F600 x", "中文字", "a" * 100000,
            "   leading", "trailing   ", "tab\tsep", "quote'\"s", "back\\slash",
            "ünïcödé", "​", "\r\n"]
    for _ in range(25):
        n = rng.randint(0, 200)
        strs.append("".join(chr(rng.choice([rng.randint(32, 126), rng.randint(161, 600),
                                            rng.randint(0x4e00, 0x4e50)])) for _ in range(n)))
    return [((s,), len(s), "eq") for s in strs]


# ---- P032 ------------------------------------------------------------------


def tests_P032():
    rng = random.Random(1032)
    polys = [[1, 2], [-6, 11, -6, 1], [0, 1], [3, -1], [-5, 1], [1, 1], [-1, 1], [2, -4],
             [5, 3, 0, 1], [0, 2, 3, 4], [-8, 0, 0, 1], [8, 0, 0, 1], [1, 0, 0, 1],
             [-1, 0, 0, 0, 0, 1], [6, -5, 1, 1], [-30, 1, 1, 0, 0, 1],
             [100, -1], [-1000, 3], [1, -1000], [1, 0, 0, 0, 0, 1000], [1, 5]]
    # HumanEval-style random polynomials (small non-zero coefficients)
    for _ in range(60):
        n = 2 * rng.randint(1, 4)
        polys.append([rng.choice([c for c in range(-10, 11) if c != 0]) for _ in range(n)])
    # larger degree, still modest
    for _ in range(25):
        n = 2 * rng.randint(3, 6)
        polys.append([rng.choice([c for c in range(-10, 11) if c != 0]) for _ in range(n)])
    # badly conditioned ones (huge constant term, degree 11).  The first is
    # passable by an exact solver (residual of the best double ~3e-8); the
    # second one is NOT passable by any double (see check_zero / DECISIONS.md).
    polys.append([9450000, 9, -7, 3, 2, 8, 2, -4, -10, 6, 5, -1])
    polys.append([9450000, 9, -7, 3, 2, 6, 1, -4, -10, 6, 17, -1])
    kept = 0
    for _ in range(60):
        n = 2 * rng.randint(4, 6)
        mid = [rng.randint(-10, 10) for _ in range(n - 2)]
        cand = [rng.randint(10 ** 5, 10 ** 7) * rng.choice([-1, 1])] + mid + [rng.choice([-3, -2, -1, 1, 2, 3])]
        if _well_posed(cand):
            polys.append(cand)
            kept += 1
            if kept >= 8:
                break
    return [((p,), None, "zero") for p in polys]


def _exact_poly(coeffs, X):
    p = Fraction(0)
    for c in reversed(coeffs):
        p = p * X + c
    return p


def _well_posed(coeffs):
    """True if the double nearest to the real root (and its two neighbours)
    have an exact residual below 8e-7, i.e. a precise solver can pass."""
    cs = [Fraction(c) for c in coeffs]
    lo, hi = Fraction(-1), Fraction(1)
    for _ in range(200):
        if _exact_poly(cs, lo) * _exact_poly(cs, hi) <= 0:
            break
        lo, hi = lo * 2, hi * 2
    else:
        return False
    for _ in range(200):
        mid = (lo + hi) / 2
        if _exact_poly(cs, lo) * _exact_poly(cs, mid) > 0:
            lo = mid
        else:
            hi = mid
    x = float((lo + hi) / 2)
    for cand in (x, math.nextafter(x, math.inf), math.nextafter(x, -math.inf)):
        if abs(_exact_poly(cs, Fraction(cand))) > Fraction(8, 10 ** 7):
            return False
    return True


def check_zero(out, xs_post):
    """|poly(xs, out)| <= 1e-6 with poly evaluated exactly (no float noise).

    xs_post is the very list object that was passed to the submission, looked at
    *after* the call: a submission that destroys its argument is therefore judged
    against the destroyed list (this reproduces the reference grader, which
    accepts such a submission)."""
    try:
        if isinstance(out, bool) or isinstance(out, (str, bytes, list, tuple, dict, set)) or out is None:
            return False
        if isinstance(out, int):
            X = Fraction(out)
        else:
            x = float(out)
            if not math.isfinite(x):
                return False
            X = Fraction(x)
        coeffs = [Fraction(c) for c in xs_post]
        return abs(_exact_poly(coeffs, X)) <= Fraction(1, 10 ** 6)
    except Exception:
        return False


# ---- P039 ------------------------------------------------------------------


def prime_fibs(count):
    res = []
    a, b = 1, 2
    while len(res) < count:
        if _is_prime(a):
            res.append(a)
        a, b = b, a + b
    return res


def tests_P039():
    pf = prime_fibs(13)
    known = [2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437, 2971215073,
             99194853094755497]
    assert pf[:12] == known
    return [((i + 1,), v, "eq") for i, v in enumerate(pf)]


# ---- P052 ------------------------------------------------------------------


def tests_P052():
    rng = random.Random(1052)
    T = []

    def add(l, t):
        T.append(((list(l), t), all(x < t for x in l), "eq"))

    add([1, 2, 4, 10], 100)
    add([1, 20, 4, 10], 5)
    add([], 5)
    add([], -5)
    add([5], 5)
    add([4], 5)
    add([6], 5)
    add([1, 2, 3], 3)
    add([1, 2, 3], 4)
    add([-1, -2, -3], 0)
    add([-1, -2, -3], -1)
    add([-1, -2, -3], -3)
    add([0], 0)
    add([0], 1)
    add([1, 1, 1, 1], 1)
    add([1, 1, 1, 1], 2)
    add([100, 200, 300], 301)
    add([100, 200, 300], 300)
    add([1, 2, 4, 10], 11)
    add([1, 2, 4, 10], 10)
    add([10, 4, 2, 1], 10)
    add([1.5, 2.5], 3)
    add([1.5, 3.5], 3)
    add([2.5, 2.5], 2)
    add([10 ** 12, -10 ** 12], 10 ** 12 + 1)
    add([10 ** 12, -10 ** 12], 10 ** 12)
    for _ in range(80):
        n = rng.randint(0, 20)
        l = [rng.randint(-50, 50) for _ in range(n)]
        t = rng.randint(-50, 60)
        add(l, t)
        if l:
            add(l, max(l))
            add(l, max(l) + 1)
    add(list(range(100000)), 100000)
    add(list(range(100000)), 99999)
    return T


# ---- P063 ------------------------------------------------------------------


def ref_fibfib(n):
    a, b, c = 0, 0, 1
    if n == 0:
        return 0
    if n == 1:
        return 0
    for _ in range(n - 2):
        a, b, c = b, c, a + b + c
    return c


def tests_P063():
    ns = list(range(0, 41)) + [45, 50, 57, 64, 80, 100, 128, 150]
    return [((n,), ref_fibfib(n), "eq") for n in ns]


# ---- P076 ------------------------------------------------------------------


def ref_simple_power(x, n):
    # exists integer k >= 0 with n**k == x   (callers avoid n in {0, -1})
    if x == 1:
        return True
    if n == 1:
        return False
    p = 1
    while abs(p) < abs(x):
        p *= n
    return p == x


def tests_P076():
    rng = random.Random(1076)
    T = []

    def add(x, n):
        T.append(((x, n), ref_simple_power(x, n), "eq"))

    for x, n in [(1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3), (16, 2), (143214, 16),
                 (4, 2), (9, 3), (16, 4), (24, 2), (128, 4), (12, 6), (1, 1), (1, 2),
                 (82, 1), (2, 1), (10 ** 18, 1), (-2, -2), (-8, -2), (16, -2), (8, -2),
                 (4, -2), (-4, -2), (-27, -3), (9, -3), (-9, -3), (-8, 2), (-1, 2),
                 (-1, 1), (0, 2), (0, 5), (0, -3), (1, -3), (1, 10 ** 9), (5, 5), (25, 5),
                 (24, 5), (27, 3), (28, 3), (81, 3), (243, 3), (244, 3), (64, 8), (64, 4),
                 (64, 2), (64, 3), (100, 10), (1000, 10), (1001, 10), (999, 10),
                 (3 ** 50, 3), (3 ** 50 + 1, 3), (3 ** 50 - 1, 3), (2 ** 100, 2), (2 ** 100, 4),
                 (2 ** 101, 4), (2 ** 100 + 1, 2), (10 ** 18, 10), (10 ** 18, 1000),
                 (10 ** 18, 100), (10 ** 18 + 1, 10), (7 ** 20, 49), (7 ** 20, 7),
                 (-(2 ** 63), -2), ((-2) ** 64, -2), (2 ** 63, -2), (10 ** 9, 10 ** 9),
                 (10 ** 18, 10 ** 9), (10 ** 18 + 1, 10 ** 9), (10 ** 9 + 1, 10 ** 9),
                 (2, 10 ** 9), (6, 6), (36, 6), (35, 6), (37, 6), (2 ** 62, 2), (2 ** 62, 8),
                 (2 ** 61, 8), (123456789, 3), (59049, 3), (59050, 3), (-125, -5),
                 (625, -5), (-625, -5), (-3125, -5)]:
        add(x, n)
    ns = [-9, -8, -7, -6, -5, -4, -3, -2, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]
    for n in ns:
        for x in range(-70, 130):
            if rng.random() < 0.3:
                add(x, n)
        for k in range(0, 8):
            if abs(n) ** k < 10 ** 7:
                add(n ** k, n)
                add(n ** k + 1, n)
                add(n ** k - 1, n)
                add(-(n ** k), n)
    return T


# ---- P099 ------------------------------------------------------------------


def ref_closest_integer(value):
    f = Fraction(float(value))
    a = abs(f)
    r = (a + Fraction(1, 2)).__floor__()
    return -r if f < 0 else r


def tests_P099():
    vals = ["10", "15.3", "14.5", "-14.5", "-15.3", "0", "0.0", "0.5", "-0.5", "1.5", "-1.5",
            "2.5", "-2.5", "3.5", "99.9", "-99.9", "0.49", "-0.49", "0.51", "-0.51",
            "1000000.5", "-1000000.5", "1.0", "-1.0", "7", "-7", "14.50", "14.500000",
            "-14.500", "2.4999", "2.5001", "-2.4999", "-2.5001", "100.499", "100.5", "100.501",
            "123456789.5", "-123456789.5", "123456789.4", "99999999.99", "0.1", "-0.1",
            "0.9", "-0.9", "4.5", "5.5", "6.5", "7.5", "8.5", "-4.5", "-5.5", "-6.5",
            "-7.5", "-8.5", "13.4999", "13.50001", "19.99999",
            "-578000000007654321.12345", "578000000007654321.12345",
            "12345678901234567890.5", "-98765432109876543210.4", "1234567.3333333",
            "-1234567.6666666", "31.5", "32.5", "-31.5", "-32.5", "1024.25", "-1024.75"]
    rng = random.Random(1099)
    for _ in range(40):
        ip = rng.randint(0, 10 ** rng.randint(1, 9))
        fp = rng.randint(0, 99)
        vals.append("%s%d.%02d" % (rng.choice(["", "-"]), ip, fp))
    for _ in range(15):
        ip = rng.randint(0, 10 ** rng.randint(1, 9))
        vals.append("%s%d.5" % (rng.choice(["", "-"]), ip))
    return [((v,), ref_closest_integer(v), "eq") for v in vals]


# ---- P102 ------------------------------------------------------------------


def ref_choose_num(x, y):
    if x > y:
        return -1
    if y % 2 == 0:
        return y
    return y - 1 if y - 1 >= x else -1


def tests_P102():
    rng = random.Random(1102)
    T = []

    def add(x, y):
        T.append(((x, y), ref_choose_num(x, y), "eq"))

    for x, y in [(12, 15), (13, 12), (33, 12354), (5234, 5233), (6, 29), (27, 10), (7, 7),
                 (546, 546), (1, 1), (2, 2), (1, 2), (1, 3), (3, 4), (3, 3), (2, 3), (1, 4),
                 (4, 4), (5, 6), (5, 5), (6, 6), (100, 101), (101, 101), (101, 102),
                 (1, 10 ** 6), (1, 10 ** 6 + 1), (10 ** 9, 10 ** 9 + 10), (10 ** 9 + 1, 10 ** 9 + 1),
                 (10 ** 9 + 1, 10 ** 9 + 2), (10 ** 12 + 1, 10 ** 12 + 1),
                 (10 ** 15, 10 ** 15 + 3), (10 ** 15 + 1, 10 ** 15 + 3),
                 (2 ** 60, 2 ** 60 + 1), (2 ** 60 + 1, 2 ** 60 + 1), (50, 49), (10, 1), (99, 1),
                 (1000, 999), (8, 9), (9, 9), (9, 10), (9, 11), (11, 11), (11, 12)]:
        add(x, y)
    for _ in range(150):
        x = rng.randint(1, 60)
        y = rng.randint(1, 60)
        add(x, y)
    for _ in range(40):
        x = rng.randint(1, 10 ** 12)
        add(x, x + rng.randint(0, 5))
        add(x, x - rng.randint(0, 3) if x > 3 else x)
    for _ in range(10):
        x = rng.randint(1, 10 ** 5)
        add(x, x + rng.randint(0, 10 ** 5))
    return T


# ---- P112 ------------------------------------------------------------------


def ref_reverse_delete(s, c):
    r = "".join(ch for ch in s if ch not in set(c))
    return (r, r == r[::-1])


def tests_P112():
    rng = random.Random(1112)
    T = []

    def add(s, c):
        T.append(((s, c), ref_reverse_delete(s, c), "eq"))

    for s, c in [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"), ("dwik", "w"),
                 ("a", "a"), ("abcdedcba", ""), ("abcdedcba", "v"), ("vabba", "v"),
                 ("mamma", "mia"), ("", ""), ("", "abc"), ("a", ""), ("ab", ""), ("aba", ""),
                 ("aaa", "a"), ("Aa", "a"), ("AbBa", "b"), ("AbBa", "B"), ("abba", "a"),
                 ("racecar", "x"), ("racecar", "r"), ("racecar", "e"), ("hello", "l"),
                 ("hello", "xyz"), ("hello world", " "), ("abc", "abc"), ("abc", "cba"),
                 ("aabbcc", "bb"), ("aabbcc", "b"), ("12321", "3"), ("12321", "1"),
                 ("a b c b a", " "), ("level", "e"), ("level", "l"), ("xyzzyx", "y"),
                 ("xyzzy", "x"), ("zzz", "zz"), ("noon", "n"), ("noon", "o"), ("abcba", "c"),
                 ("abccba", "c"), ("abcdcba", "d"), ("abcdcba", "a"), ("ab", "b"),
                 ("ba", "a"), ("The quick brown fox", "o"), ("race car", " ")]:
        add(s, c)
    alpha = "abc"
    for _ in range(80):
        s = "".join(rng.choice(alpha + "d") for _ in range(rng.randint(0, 14)))
        c = "".join(rng.choice(alpha + "de") for _ in range(rng.randint(0, 4)))
        add(s, c)
    for _ in range(20):
        half = "".join(rng.choice("abcdefgh") for _ in range(rng.randint(0, 30)))
        mid = rng.choice(["", "x", "yy"])
        s = half + mid + half[::-1]
        c = "".join(rng.choice("abcdefghz") for _ in range(rng.randint(0, 3)))
        add(s, c)
    add("ab" * 20000 + "a", "")
    add("ab" * 20000 + "a", "b")
    return T


# ---- P123 ------------------------------------------------------------------


def ref_odd_collatz(n):
    res = set()
    while True:
        if n % 2 == 1:
            res.add(n)
        if n == 1:
            break
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    return sorted(res)


def tests_P123():
    ns = list(range(1, 60)) + [97, 100, 127, 128, 231, 255, 256, 871, 1000, 6171, 10 ** 4,
                               77031, 837799, 10 ** 6, 10 ** 9 + 7, 2 ** 40, 2 ** 40 + 1,
                               10 ** 12, 2 ** 100 + 1, 10 ** 20 + 3,
                               9999999999999999999999999999999999, 3 ** 60, 12345678901234567890]
    return [((n,), ref_odd_collatz(n), "eq") for n in ns]


# ---- P124 ------------------------------------------------------------------

_DATE_RE = re.compile(r"[0-9]{2}-[0-9]{2}-[0-9]{4}")


def ref_valid_date(s):
    if not _DATE_RE.fullmatch(s):
        return False
    m, d = int(s[:2]), int(s[3:5])
    if m < 1 or m > 12:
        return False
    mx = 31 if m in (1, 3, 5, 7, 8, 10, 12) else (30 if m in (4, 6, 9, 11) else 29)
    return 1 <= d <= mx


def tests_P124():
    rng = random.Random(1124)
    strs = ["03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020", "06/04/2020",
            "01-01-2007", "03-32-2011", "", "04-31-3000", "06-06-2005", "21-31-2000",
            "04-12-2003", "04122003", "20030412", "2003-04", "2003-04-12", "04-2003",
            "04-02-2-20", "01-04-2022-32-2000", "12-31-1999", "12-32-1999", "02-29-2000",
            "02-29-2001", "02-30-2000", "02-28-2001", "02-29-1900", "04-30-2020", "04-31-2020",
            "06-30-2020", "06-31-2020", "09-30-1999", "09-31-1999", "11-30-1999", "11-31-1999",
            "01-31-1999", "03-31-1999", "05-31-1999", "07-31-1999", "08-31-1999",
            "10-31-1999", "12-31-1999", "00-10-2000", "13-10-2000", "99-10-2000",
            "10-00-2000", "10-01-2000", "10-99-2000", "3-11-2000", "03-1-2000", "03-11-200",
            "03-11-20000", "03-11-20", "03-11-2", "03-11-", "03-11", "03-", "03", "-",
            "--", "---", "03-11-2000-", "-03-11-2000", "03--11-2000", "03-11--2000",
            "03-11-2000-5", "03-11-2000-2000", "0311-2000", "03-112000", "030-11-2000",
            "03-011-2000", "ab-cd-efgh", "1a-01-2000", "01-1b-2000", "01-01-20a0",
            "03.11.2000", "03_11_2000", "03 11 2000", "03:11:2000", "03/11/2000",
            "03-11/2000", "03/11-2000", "March 11, 2000", "date", "mm-dd-yyyy",
            "2000-03-11", "11-03-2000", "12-12-2012", "01-01-1000", "12-31-9999",
            "02-28-9999", "02-29-9999", "10-10-2010", "07-04-1776"]
    for _ in range(150):
        m = rng.randint(1, 12)
        d = rng.choice([0, 1, 2, 15, 27, 28, 29, 30, 31, 32, rng.randint(0, 40)])
        y = rng.randint(1000, 9999)
        strs.append("%02d-%02d-%04d" % (m, d, y))
    # mutations of valid dates
    for _ in range(120):
        m = rng.randint(1, 12)
        d = rng.randint(1, 28)
        y = rng.randint(1000, 9999)
        s = "%02d-%02d-%04d" % (m, d, y)
        kind = rng.randint(0, 3)
        i = rng.randint(0, len(s) - 1)
        if kind == 0:
            s = s[:i] + s[i + 1:]
        elif kind == 1:
            s = s[:i] + s[i] + s[i:]
        elif kind == 2:
            s = s[:i] + rng.choice("-/x 0129.") + s[i + 1:]
        else:
            j = rng.randint(0, len(s))
            s = s[:j] + rng.choice(["-", "0", "00", "-1", "1-"]) + s[j:]
        if " " in s:
            continue          # whitespace handling is deliberately not tested
        strs.append(s)
    # '+', '-' signs and unicode digits are deliberately not tested
    seen, T = set(), []
    for s in strs:
        if s in seen:
            continue
        seen.add(s)
        T.append(((s,), ref_valid_date(s), "eq"))
    return T


# ---- P126 ------------------------------------------------------------------


def ref_is_sorted(lst):
    cnt = {}
    for v in lst:
        cnt[v] = cnt.get(v, 0) + 1
        if cnt[v] > 2:
            return False
    return all(lst[i] <= lst[i + 1] for i in range(len(lst) - 1))


def tests_P126():
    rng = random.Random(1126)
    T = []

    def add(l):
        T.append(((list(l),), ref_is_sorted(l), "eq"))

    for l in [[5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5], [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6, 7],
              [1, 3, 2, 4, 5, 6, 7], [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4], [], [1],
              [3, 2, 1], [1, 2, 2, 2, 3, 4], [1, 2, 3, 3, 3, 4], [1, 2, 3, 4], [1, 1],
              [1, 1, 1], [2, 2], [0], [0, 0], [0, 0, 0], [0, 1], [1, 0], [1, 1, 2, 2],
              [1, 1, 2, 2, 3, 3], [1, 1, 1, 2], [1, 2, 2, 3, 3, 3], [3, 3, 2, 2],
              [1, 2, 1], [2, 1, 2], [1, 2, 3, 2], [5, 5, 5, 5], [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
              [9, 8, 7, 6, 5], [1, 2, 4, 3], [1, 3, 3, 2], [100, 200, 300], [100, 200, 200],
              [100, 100, 200, 200], [10 ** 9, 10 ** 9 + 1], [10 ** 9 + 1, 10 ** 9],
              [1, 2, 3, 3], [3, 3, 4, 5], [1, 2, 2, 3, 2], [2, 2, 1]]:
        add(l)
    for _ in range(120):
        k = rng.randint(1, 8)
        vals = sorted(rng.sample(range(0, 30), k))
        l = []
        for v in vals:
            l += [v] * rng.choice([1, 1, 2, 2, 3])
        if rng.random() < 0.4 and len(l) > 1:
            i = rng.randrange(len(l) - 1)
            l[i], l[i + 1] = l[i + 1], l[i]
        elif rng.random() < 0.2:
            rng.shuffle(l)
        add(l)
    add(list(range(900)))
    add(list(range(900)) + [899])
    add(list(range(900)) + [899, 899])
    add(sorted(list(range(450)) * 2))
    add(sorted(list(range(450)) * 2)[:-1] + [0])
    return T


# ---- P127 ------------------------------------------------------------------


def ref_intersection(i1, i2):
    s = max(i1[0], i2[0])
    e = min(i1[1], i2[1])
    if s > e:
        return "NO"
    return "YES" if _is_prime(e - s) else "NO"


def tests_P127():
    rng = random.Random(1127)
    T = []

    def add(a, b, kind=0):
        if kind == 1:
            a, b = list(a), list(b)
        T.append(((a, b), ref_intersection(a, b), "eq"))

    for a, b in [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)), ((1, 3), (2, 4)),
                 ((-2, 2), (-4, 0)), ((-11, 2), (-1, -1)), ((1, 2), (3, 5)), ((1, 2), (1, 2)),
                 ((-2, -2), (-3, -2)), ((10, 20), (15, 25)), ((0, 0), (0, 0)), ((0, 2), (0, 2)),
                 ((0, 3), (0, 3)), ((0, 4), (0, 4)), ((0, 5), (0, 5)), ((0, 9), (0, 9)),
                 ((0, 7), (0, 100)), ((5, 5), (5, 5)), ((1, 10), (3, 6)), ((3, 6), (1, 10)),
                 ((1, 10), (8, 20)), ((8, 20), (1, 10)), ((-5, 5), (-5, 5)), ((-5, 6), (-5, 6)),
                 ((-100, 100), (-100, 100)), ((-100, 97), (-100, 97)), ((0, 97), (-3, 200)),
                 ((0, 91), (-3, 200)), ((0, 1), (1, 2)), ((0, 10), (10, 20)), ((0, 10), (11, 20)),
                 ((-1000000001, 20), (-1000000001, 20)), ((0, 1000000007), (0, 1000000007)),
                 ((0, 1000000007), (-5, 2000000000)), ((0, 10 ** 9), (0, 10 ** 9)),
                 ((0, 2147483647), (0, 2147483647)), ((-10 ** 9, 10 ** 9), (-10 ** 9, 10 ** 9)),
                 ((-10 ** 9, 10 ** 9 + 1), (-10 ** 9, 10 ** 9 + 1)),
                 ((1, 10 ** 9 + 1), (1, 10 ** 9 + 1)), ((1, 10 ** 9 + 8), (1, 10 ** 9 + 8))]:
        add(a, b)
        add(a, b, 1)
    # large lengths around a prime / composite
    p = _next_prime(10 ** 10)
    add((0, p), (0, p))
    add((0, p + 1), (1, p + 1))
    add((-7, p - 7), (-7, p - 7))
    add((5, 5 + p), (0, 10 ** 11))
    add((0, 10 ** 10), (0, 10 ** 10))
    for _ in range(120):
        r = rng.choice([10, 50, 1000, 10 ** 5])
        a0 = rng.randint(-r, r)
        a1 = a0 + rng.randint(0, 2 * r)
        b0 = rng.randint(-r, r)
        b1 = b0 + rng.randint(0, 2 * r)
        add((a0, a1), (b0, b1), rng.randint(0, 1))
    for _ in range(40):
        s = rng.randint(-10 ** 9, 10 ** 9)
        ln = rng.choice([_next_prime(rng.randint(10 ** 6, 10 ** 9)), rng.randint(2, 10 ** 9)])
        add((s, s + ln), (s - rng.randint(0, 5), s + ln + rng.randint(0, 5)), rng.randint(0, 1))
    return T


# ---- P128 ------------------------------------------------------------------


def ref_prod_signs(arr):
    if not arr:
        return None
    sign = 1
    for v in arr:
        if v == 0:
            return 0
        if v < 0:
            sign = -sign
    return sign * sum(abs(v) for v in arr)


def tests_P128():
    rng = random.Random(1128)
    T = []

    def add(l):
        T.append(((list(l),), ref_prod_signs(l), "eq"))

    for l in [[1, 2, 2, -4], [0, 1], [], [-1], [1], [0], [0, 0], [-1, -1], [-1, 1], [-1, -1, -1],
              [-5, 5], [10, 20, 30], [-10, -20, -30], [1, 1, 1, 1, 1], [0, 1, 2, 3], [-1, 0],
              [2, 3, -4, 0, 5], [100, -100], [-3], [3], [5, -3, 2, -1], [-5, -3, -2, -1],
              [-5, 3, -2, 1], [1, -1, 1, -1], [-1, -2, -3, -4], [7, 0, -7], [10 ** 15, -10 ** 15, 1],
              [-10 ** 30, 2], [10 ** 30, -3, -4], [123456789, -987654321],
              [-9, 8, 7, -6, 5, -4, 3, -2, 1], [0, -1, -2, -3]]:
        add(l)
    for _ in range(100):
        n = rng.randint(0, 12)
        lo, hi = rng.choice([(-10, 10), (-100, 100), (-5, 5), (-10 ** 6, 10 ** 6), (-3, 0), (-1, 4)])
        add([rng.randint(lo, hi) for _ in range(n)])
    for _ in range(40):
        n = rng.randint(1, 12)
        add([rng.choice([-1, 1]) * rng.randint(1, 50) for _ in range(n)])
    add([rng.choice([-1, 1]) * rng.randint(1, 1000) for _ in range(1000)])
    return T


# ---- P135 ------------------------------------------------------------------


def ref_can_arrange(arr):
    ans = -1
    for i in range(1, len(arr)):
        if arr[i] < arr[i - 1]:
            ans = i
    return ans


def tests_P135():
    rng = random.Random(1135)
    T = []

    def add(l):
        T.append(((list(l),), ref_can_arrange(l), "eq"))

    for l in [[1, 2, 4, 3, 5], [1, 2, 3], [], [1], [6, 0, 1, 2, 3], [2, 1], [1, 2], [3, 2, 1],
              [1, 3, 2], [2, 1, 3], [1, 2, 3, 4, 5], [5, 4, 3, 2, 1], [1, 2, 4, 5, 3],
              [4, 3, 1, 2], [2, 3, 1], [3, 1, 2], [10, 20, 30, 15], [10, 5, 20, 30],
              [-1, -2, -3], [-3, -2, -1], [-5, 0, -4, 7], [0, -1], [-1, 0], [10 ** 12, 1],
              [1, 10 ** 12], [1, 2, 3, 0], [0, 3, 2, 1], [1, 5, 2, 6, 3, 7, 4], [8, 1],
              [1, 8], [100, 99, 101, 98, 102]]:
        add(l)
    for _ in range(100):
        n = rng.randint(0, 12)
        add(rng.sample(range(-30, 60), n))
    for _ in range(20):
        n = rng.randint(2, 15)
        l = sorted(rng.sample(range(0, 1000), n))
        if rng.random() < 0.5:
            i = rng.randrange(n - 1)
            l[i], l[i + 1] = l[i + 1], l[i]
        add(l)
    l = list(range(2000))
    add(l)
    l[1], l[0] = l[0], l[1]
    add(l)
    l = list(range(2000))
    l[1000], l[1001] = l[1001], l[1000]
    add(l)
    add(rng.sample(range(10 ** 6), 2000))
    return T


BUILDERS = {
    "P000": tests_P000, "P002": tests_P002, "P006": tests_P006, "P009": tests_P009,
    "P022": tests_P022, "P023": tests_P023, "P032": tests_P032, "P039": tests_P039,
    "P052": tests_P052, "P063": tests_P063, "P076": tests_P076, "P099": tests_P099,
    "P102": tests_P102, "P112": tests_P112, "P123": tests_P123, "P124": tests_P124,
    "P126": tests_P126, "P127": tests_P127, "P128": tests_P128, "P135": tests_P135,
}

# ---- comparison ------------------------------------------------------------

_SEQ = (list, tuple, str, bytes, dict, set, frozenset)


def values_match(out, exp, mode):
    try:
        if mode == "float":
            if isinstance(out, bool) or isinstance(out, _SEQ) or out is None:
                return False
            o = float(out)
            if math.isnan(o):
                return False
            return abs(o - exp) <= 1e-9 + 1e-9 * abs(exp)
        # mode == "eq"
        if exp is None:
            return out is None
        if isinstance(exp, bool):
            return (out is True or out is False or
                    type(out).__name__ in ("bool_", "bool")) and bool(out) == exp
        if isinstance(exp, str):
            return isinstance(out, str) and out == exp
        if isinstance(exp, list):
            return isinstance(out, list) and out == exp
        if isinstance(exp, tuple):
            return isinstance(out, tuple) and out == exp
        if isinstance(exp, int):
            if isinstance(out, bool) or isinstance(out, _SEQ) or out is None:
                return False
            return bool(out == exp)
        return bool(out == exp)
    except Exception:
        return False


# ---- child main -------------------------------------------------------------

class _Timeout(BaseException):
    pass


def _short(v, n=160):
    try:
        s = repr(v)
    except Exception:
        s = "<unrepr>"
    return s if len(s) <= n else s[:n] + "..."


def _write_result(path, token, verdict, reason=""):
    import json
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"token": token, "verdict": verdict, "reason": reason}, f)
    os.replace(tmp, path)


def run_tests(task_id, code, per_call=PER_CALL_LIMIT, load_limit=LOAD_LIMIT):
    """Runs the submission in *this* process.  Returns (verdict, reason).
    Only called inside the child process (or by the grader's own self tests)."""
    import copy
    import signal

    tests = BUILDERS[task_id]()          # expected values are computed first
    entry = ENTRY[task_id]
    deepcopy = copy.deepcopy
    sys_path0 = list(sys.path)

    def on_alarm(signum, frame):
        raise _Timeout()

    signal.signal(signal.SIGALRM, on_alarm)

    def arm(t):
        signal.setitimer(signal.ITIMER_REAL, t, 0.25)

    def disarm():
        signal.setitimer(signal.ITIMER_REAL, 0)

    try:
        compiled = compile(code, "<submission>", "exec")
    except BaseException as e:
        return "FAIL", "does not compile: %s" % (_short(e),)
    ns = {"__name__": "submission", "__builtins__": __builtins__}
    try:
        arm(load_limit)
        try:
            exec(compiled, ns)
        finally:
            disarm()
    except _Timeout:
        return "FAIL", "timeout while loading the program"
    except BaseException as e:
        return "FAIL", "program could not be loaded: %s" % (_short(e),)
    fn = ns.get(entry)
    if not callable(fn):
        return "FAIL", "function %s is not defined" % entry

    for idx, (args, exp, mode) in enumerate(tests):
        if mode == "zero":
            call_args = (list(args[0]),)          # the very list the oracle will see
        else:
            call_args = deepcopy(args)
        try:
            arm(per_call)
            try:
                out = fn(*call_args)
            finally:
                disarm()
        except _Timeout:
            return "FAIL", "test %d %s: time limit exceeded" % (idx, _short(args))
        except BaseException as e:
            return "FAIL", "test %d %s: raised %s" % (idx, _short(args), _short(e))
        if mode == "zero":
            ok = check_zero(out, call_args[0])
        else:
            ok = values_match(out, exp, mode)
        if not ok:
            return "FAIL", "test %d %s: expected %s got %s" % (idx, _short(args), _short(exp), _short(out))
    return "PASS", "ok"


def _child_main(argv):
    task_id, code_path, res_path, token = argv[0], argv[1], argv[2], argv[3]
    try:
        import resource
        try:
            resource.setrlimit(resource.RLIMIT_AS, (4 << 30, 4 << 30))
        except Exception:
            pass
        try:
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        except Exception:
            pass
    except Exception:
        pass
    try:
        with open(code_path, "r", encoding="utf-8", errors="surrogatepass") as f:
            code = f.read()
    except Exception as e:
        _write_result(res_path, token, "FAIL", "cannot read code: %r" % (e,))
        return
    # the submission must not be able to import grader files by accident
    try:
        if sys.path and os.path.abspath(sys.path[0]) == os.path.dirname(os.path.abspath(__file__)):
            sys.path.pop(0)
    except Exception:
        pass
    sys.setrecursionlimit(1000)
    try:
        verdict, reason = run_tests(task_id, code)
    except BaseException as e:
        verdict, reason = "FAIL", "runner error: %r" % (e,)
    try:
        _write_result(res_path, token, verdict, reason)
    except Exception:
        pass
    try:
        sys.stdout.flush()
    except Exception:
        pass
    os._exit(0)


if __name__ == "__main__" and len(sys.argv) >= 6 and sys.argv[1] == "--child":
    _child_main(sys.argv[2:6])
