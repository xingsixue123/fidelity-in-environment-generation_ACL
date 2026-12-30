"""Subprocess-based verifier for the twenty function tasks in this batch."""

import json
import math
import os
import random
import secrets
import signal
import subprocess
import sys
import tempfile
from decimal import Decimal, ROUND_HALF_UP


FUNCTIONS = {
    "P000": "has_close_elements", "P002": "truncate_number",
    "P006": "parse_nested_parens", "P009": "rolling_max",
    "P022": "filter_integers", "P023": "strlen", "P032": "find_zero",
    "P039": "prime_fib", "P052": "below_threshold", "P063": "fibfib",
    "P076": "is_simple_power", "P099": "closest_integer",
    "P102": "choose_num", "P112": "reverse_delete",
    "P123": "get_odd_collatz", "P124": "valid_date",
    "P126": "is_sorted", "P127": "intersection",
    "P128": "prod_signs", "P135": "can_arrange",
}

# The child never compares against expected answers. Its only output is tagged
# return values; all judgments, including the polynomial residual, occur here.
CHILD = r'''
import json, os, sys, math, numbers, resource

resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
resource.setrlimit(resource.RLIMIT_FSIZE, (2_000_000, 2_000_000))

def pack(x):
    if x is None:
        return ["none", None]
    if type(x).__module__.startswith("numpy") and getattr(x, "shape", None) == ():
        return pack(x.item())
    if isinstance(x, bool):
        return ["bool", x]
    if isinstance(x, numbers.Integral):
        return ["int", int(x)]
    if isinstance(x, numbers.Real):
        y = float(x)
        if not math.isfinite(y):
            raise ValueError("nonfinite result")
        return ["float", y]
    if isinstance(x, str):
        return ["str", x]
    if isinstance(x, list):
        return ["list", [pack(y) for y in x]]
    if isinstance(x, tuple):
        return ["tuple", [pack(y) for y in x]]
    raise TypeError("unsupported result type")

try:
    data = json.load(sys.stdin)
    saved = os.dup(1)
    null = os.open(os.devnull, os.O_WRONLY)
    os.dup2(null, 1)
    os.dup2(null, 2)
    os.close(null)
    original_stdout = sys.stdout
    sys.stdout = open(os.devnull, "w")
    try:
        namespace = {"__name__": "submission"}
        exec(compile(data["code"], "<submission>", "exec"), namespace)
        fn = namespace[data["function"]]
        if not callable(fn):
            raise TypeError("function missing")
        answers = []
        for args in data["cases"]:
            answers.append(pack(fn(*args)))
        outcome = {"ok": True, "answers": answers}
    finally:
        try:
            sys.stdout.flush()
            original_stdout.flush()
        except BaseException:
            pass
        sys.stdout = original_stdout
        os.dup2(saved, 1)
        os.close(saved)
    sys.stdout.write(json.dumps(outcome, allow_nan=False))
except BaseException:
    sys.exit(1)
'''


def _prime(n):
    if n < 2:
        return False
    for d in range(2, math.isqrt(n) + 1):
        if n % d == 0:
            return False
    return True


def _reference(task, args):
    if task == "P000":
        xs, t = args
        return any(abs(xs[i] - xs[j]) < t for i in range(len(xs)) for j in range(i))
    if task == "P002":
        return args[0] - math.floor(args[0])
    if task == "P006":
        result = []
        for group in args[0].split():
            depth = peak = 0
            for ch in group:
                depth += 1 if ch == "(" else -1
                peak = max(peak, depth)
            result.append(peak)
        return result
    if task == "P009":
        result = []
        for n in args[0]:
            result.append(n if not result else max(n, result[-1]))
        return result
    if task == "P022":
        return [x for x in args[0] if type(x) is int]
    if task == "P023":
        return len(args[0])
    if task == "P039":
        wanted = args[0]
        a, b, found = 0, 1, []
        while len(found) < wanted:
            a, b = b, a + b
            if _prime(a):
                found.append(a)
        return found[-1]
    if task == "P052":
        return all(x < args[1] for x in args[0])
    if task == "P063":
        n = args[0]
        seq = [0, 0, 1]
        for _ in range(3, n + 1):
            seq.append(sum(seq[-3:]))
        return seq[n]
    if task == "P076":
        x, n = args
        if x == 1:
            return True
        if n == 1:
            return False
        while x > 1 and x % n == 0:
            x //= n
        return x == 1
    if task == "P099":
        return int(Decimal(args[0]).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if task == "P102":
        x, y = args
        candidate = math.floor(y)
        candidate -= candidate % 2
        return candidate if candidate >= x else -1
    if task == "P112":
        s, c = args
        result = "".join(ch for ch in s if ch not in c)
        return result, result == result[::-1]
    if task == "P123":
        n = args[0]
        odd = set()
        while True:
            if n % 2:
                odd.add(n)
            if n == 1:
                return sorted(odd)
            n = n // 2 if n % 2 == 0 else 3 * n + 1
    if task == "P124":
        s = args[0]
        if len(s) != 10 or s[2] != "-" or s[5] != "-":
            return False
        digits = s[:2] + s[3:5] + s[6:]
        if not all("0" <= c <= "9" for c in digits):
            return False
        month, day = int(s[:2]), int(s[3:5])
        if not 1 <= month <= 12:
            return False
        limit = 29 if month == 2 else 30 if month in (4, 6, 9, 11) else 31
        return 1 <= day <= limit
    if task == "P126":
        xs = args[0]
        return all(xs[i] >= xs[i - 1] for i in range(1, len(xs))) and all(xs.count(x) <= 2 for x in xs)
    if task == "P127":
        (a, b), (c, d) = args
        return "YES" if _prime(min(b, d) - max(a, c)) else "NO"
    if task == "P128":
        xs = args[0]
        if not xs:
            return None
        sign = 1
        for x in xs:
            sign *= (x > 0) - (x < 0)
        return sign * sum(abs(x) for x in xs)
    if task == "P135":
        xs = args[0]
        return max((i for i in range(1, len(xs)) if xs[i] < xs[i - 1]), default=-1)
    raise ValueError(task)


def _cases(task, rng):
    if task == "P000":
        cases = [[[], .5], [[1.0], 1.0], [[1.0, 2.0], 1.0], [[2.0, 2.0], .001],
                 [[-2.0, -1.5, 4.0], .5], [[1.0, 2.8, 3.0, 4.0, 5.0, 2.0], .3],
                 [[0.0, 0.25], 0.0]]
        for _ in range(25):
            xs = [rng.randint(-30, 30) / 4 for _ in range(rng.randrange(0, 11))]
            cases.append([xs, rng.randint(0, 16) / 4])
        return cases
    if task == "P002":
        return [[x] for x in [0.25, 0.5, 1.0, 3.5, 10.75, 100.125, 0.001] +
                [rng.randint(1, 200) + rng.randint(0, 999) / 1000 for _ in range(20)]]
    if task == "P006":
        groups = ["()", "(())", "((()))", "(()())", "()()", "((())()())", "(()(()))"]
        cases = [[""], ["()"], ["(()()) ((())) () ((())()())"], ["  ()   (())  "]]
        for _ in range(20):
            cases.append([" ".join(rng.choice(groups) for _ in range(rng.randrange(1, 7)))])
        return cases
    if task == "P009":
        cases = [[[]], [[1]], [[1, 2, 3, 2, 3, 4, 2]], [[-5, -6, -1, -3]], [[4, 4, 4]]]
        cases += [[[rng.randint(-50, 50) for _ in range(rng.randrange(0, 25))]] for _ in range(20)]
        return cases
    if task == "P022":
        pool = [None, True, False, "5", "", 0.0, 1.5, {}, [], [1], 0, 1, -3, 99]
        cases = [[["a", 3.14, 5]], [[True, False, 0, 1]], [[None, [], {}, -1]], [[]]]
        cases += [[[rng.choice(pool) for _ in range(rng.randrange(0, 14))]] for _ in range(20)]
        return cases
    if task == "P023":
        cases = [[s] for s in ["", "abc", "a\x00b", "café", "🙂", "e\u0301", "中文"]]
        alphabet = ["a", "Z", " ", "é", "🙂", "\n"]
        cases += [["".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 35)))] for _ in range(20)]
        return cases
    if task == "P032":
        cases = [[[1, 2]], [[-6, 11, -6, 1]], [[0, 1]], [[1, 0, 0, 1]], [[5, -1, 0, 0, 0, 1]]]
        for _ in range(12):
            root, a, scale = rng.randint(-5, 5), rng.randint(1, 7), rng.choice([-2, -1, 1, 2])
            cases.append([[scale * -root * a, scale * a, scale * -root, scale]])
        return cases
    if task == "P039":
        return [[n] for n in [1, 2, 3, 4, 5, 6, 7, 8]]
    if task == "P052":
        cases = [[[], 0], [[1, 2, 4, 10], 100], [[1, 20, 4, 10], 5], [[3], 3], [[-5, -1], 0]]
        cases += [[[rng.randint(-20, 20) for _ in range(rng.randrange(0, 18))], rng.randint(-20, 20)] for _ in range(25)]
        return cases
    if task == "P063":
        return [[n] for n in [0, 1, 2, 3, 4, 5, 8, 10, 15, 20, 30, 40, 50]]
    if task == "P076":
        cases = [[1, 1], [1, 4], [2, 2], [8, 2], [3, 2], [3, 1], [5, 3], [81, 3], [64, 4], [10, 10]]
        for _ in range(30):
            n = rng.randint(1, 12)
            x = rng.choice([rng.randint(1, 10000), n ** rng.randint(0, 5)])
            cases.append([x, n])
        return cases
    if task == "P099":
        samples = ["10", "15.3", "14.5", "-14.5", "0.5", "-0.5", "2.49", "-2.49", "2.500", "-2.500", "0", "-0.001", "9.999"]
        cases = [[s] for s in samples]
        for _ in range(25):
            whole = rng.randint(-1000, 1000)
            fraction = rng.choice([0, 1, 49, 50, 51, 99])
            cases.append([f"{whole}.{fraction:02d}"])
        return cases
    if task == "P102":
        cases = [[12, 15], [13, 12], [1, 1], [2, 2], [1, 2], [3, 3], [3, 4], [4, 3],
                 [2.1, 4.9], [2.1, 3.9], [4.5, 4.9], [1.2, 2.0]]
        for _ in range(25):
            a, b = rng.randint(1, 200), rng.randint(1, 200)
            cases.append([a, b])
        return cases
    if task == "P112":
        cases = [["abcde", "ae"], ["abcdef", "b"], ["abcdedcba", "ab"], ["", ""],
                 ["aaaa", "a"], ["abba", ""], ["AaA", "a"], ["🙂a🙂", "a"]]
        alphabet = "abAB1 "
        cases += [["".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 22))),
                   "".join(rng.sample(alphabet, rng.randrange(0, 5)))] for _ in range(25)]
        return cases
    if task == "P123":
        return [[n] for n in [1, 2, 3, 5, 6, 7, 9, 13, 27, 97] + [rng.randint(1, 1000) for _ in range(15)]]
    if task == "P124":
        samples = ["", "03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020", "06/04/2020",
                   "02-29-1900", "02-30-2020", "04-31-2020", "12-31-0000", "00-01-2020",
                   "01-00-2020", "01-32-2020", "11-31-2020", "1-01-2020", "01-01-20",
                   "01-01-20200", " 01-01-2020", "01-01-202a", "01--1-2020"]
        cases = [[s] for s in samples]
        for _ in range(35):
            m, d, y = rng.randint(0, 14), rng.randint(0, 33), rng.randint(0, 9999)
            cases.append([f"{m:02d}-{d:02d}-{y:04d}"])
        return cases
    if task == "P126":
        cases = [[[]], [[5]], [[1, 2, 2, 3, 3, 4]], [[1, 2, 2, 2, 3]], [[1, 3, 2]], [[0, 0]], [[0, 0, 0]]]
        cases += [[sorted(rng.randint(0, 12) for _ in range(rng.randrange(0, 20)))] for _ in range(15)]
        cases += [[[rng.randint(0, 12) for _ in range(rng.randrange(0, 15))]] for _ in range(15)]
        return cases
    if task == "P127":
        cases = [[[-3, -1], [-5, 5]], [[1, 3], [2, 4]], [[1, 2], [2, 3]],
                 [[0, 2], [0, 2]], [[0, 3], [0, 3]], [[0, 4], [2, 5]], [[0, 1], [3, 4]]]
        for _ in range(35):
            a, c = rng.randint(-30, 30), rng.randint(-30, 30)
            cases.append([[a, a + rng.randint(0, 25)], [c, c + rng.randint(0, 25)]])
        return cases
    if task == "P128":
        cases = [[[]], [[1, 2, 2, -4]], [[0, 1]], [[0]], [[-1]], [[-1, -2]], [[1, -2, -3]], [[1, 2, 3]]]
        cases += [[[rng.randint(-20, 20) for _ in range(rng.randrange(0, 15))]] for _ in range(25)]
        return cases
    if task == "P135":
        cases = [[[]], [[1]], [[1, 2, 4, 3, 5]], [[1, 2, 3]], [[5, 4, 3, 2, 1]], [[3, 1, 4, 2]]]
        cases += [[rng.sample(range(-50, 51), rng.randrange(0, 25))] for _ in range(25)]
        return cases
    raise ValueError(task)


def _pack_expected(x):
    if x is None:
        return ["none", None]
    if type(x) is bool:
        return ["bool", x]
    if type(x) is int:
        return ["int", x]
    if type(x) is float:
        return ["float", x]
    if type(x) is str:
        return ["str", x]
    if type(x) is list:
        return ["list", [_pack_expected(y) for y in x]]
    if type(x) is tuple:
        return ["tuple", [_pack_expected(y) for y in x]]
    raise TypeError("unsupported expected type")


def _matches(actual, expected):
    if not isinstance(actual, list) or len(actual) != 2:
        return False
    kind, val = expected
    actual_kind, actual_val = actual
    if kind in ("int", "float"):
        if actual_kind not in ("int", "float") or type(actual_val) not in (int, float):
            return False
        if kind == "float":
            return math.isclose(actual_val, val, rel_tol=1e-9, abs_tol=1e-9)
        return actual_val == val
    if actual_kind != kind:
        return False
    if kind in ("list", "tuple"):
        return isinstance(actual_val, list) and len(actual_val) == len(val) and all(
            _matches(a, e) for a, e in zip(actual_val, val))
    return type(actual_val) is type(val) and actual_val == val


def _root_ok(actual, coefficients):
    if not isinstance(actual, list) or len(actual) != 2 or actual[0] not in ("int", "float"):
        return False
    x = actual[1]
    if type(x) not in (int, float) or not math.isfinite(x):
        return False
    # Horner evaluation and a scale-aware residual accept any real root.
    value, scale = 0.0, 0.0
    for c in reversed(coefficients):
        value = value * x + c
        scale = scale * abs(x) + abs(c)
    return math.isfinite(value) and abs(value) <= 1e-5 * max(1.0, scale)


def verify(task_id: str, code: str) -> str:
    """Return PASS when the submission satisfies the selected specification."""
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str) or len(code) > 1_000_000:
            return "FAIL"
        rng = random.Random(secrets.randbits(64))
        cases = _cases(task_id, rng)
        expected = None if task_id == "P032" else [_pack_expected(_reference(task_id, a)) for a in cases]
        payload = json.dumps({"code": code, "function": FUNCTIONS[task_id], "cases": cases}).encode()
        with tempfile.TemporaryFile() as output:
            proc = subprocess.Popen([sys.executable, "-I", "-c", CHILD], stdin=subprocess.PIPE,
                                    stdout=output, stderr=subprocess.DEVNULL, start_new_session=True,
                                    cwd=os.path.dirname(os.path.abspath(__file__)))
            try:
                proc.communicate(payload, timeout=6)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.communicate(timeout=1)
                return "FAIL"
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            if proc.returncode != 0:
                return "FAIL"
            output.seek(0)
            raw = output.read(2_000_001)
        if len(raw) > 2_000_000:
            return "FAIL"
        result = json.loads(raw)
        answers = result.get("answers")
        if result.get("ok") is not True or not isinstance(answers, list) or len(answers) != len(cases):
            return "FAIL"
        if task_id == "P032":
            good = all(_root_ok(answer, args[0]) for answer, args in zip(answers, cases))
        else:
            good = all(_matches(answer, wanted) for answer, wanted in zip(answers, expected))
        return "PASS" if good else "FAIL"
    except BaseException:
        return "FAIL"
