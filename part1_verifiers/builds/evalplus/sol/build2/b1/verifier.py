"""Subprocess-based hidden tests for the twenty supplied function tasks."""

import json
import math
import os
import random
import signal
import subprocess
import sys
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


def _cases():
    cases = {task: [] for task in FUNCTIONS}
    rng = random.Random(20261210)

    def add(task, args, expected=None):
        cases[task].append((args, expected))

    # P000: the inequality is strict, including at zero and at the boundary.
    for nums, threshold in [([], 1), ([1.0], 1), ([1, 1], 0),
                            ([1, 1], .01), ([0, .5], .5),
                            ([0, .5], .5001), ([-3, 1, -2.75], .3),
                            ([1, 2, 3], -1), ([10, -10, 0], 2)]:
        add("P000", [nums, threshold], any(abs(a-b) < threshold
            for i, a in enumerate(nums) for b in nums[i+1:]))
    for _ in range(38):
        nums = [rng.randrange(-24, 25) / 4 for _ in range(rng.randrange(0, 12))]
        threshold = rng.randrange(0, 13) / 4
        add("P000", [nums, threshold], any(abs(a-b) < threshold
            for i, a in enumerate(nums) for b in nums[i+1:]))

    for x in [0.0001, .125, .5, .9, 1.0, 1.25, 3.5, 10.0,
              123.875, 999.999, 1000000.25]:
        add("P002", [x], x - math.floor(x))
    for _ in range(32):
        x = rng.randrange(0, 20000) / 8 + .125
        add("P002", [x], x - math.floor(x))

    def depth(group):
        current = maximum = 0
        for ch in group:
            current += 1 if ch == "(" else -1
            maximum = max(maximum, current)
        return maximum

    def parens(pairs):
        opened = closed = 0
        out = []
        while closed < pairs:
            if opened == pairs or (opened > closed and rng.randrange(2)):
                out.append(")")
                closed += 1
            else:
                out.append("(")
                opened += 1
        return "".join(out)

    for s in ["", "()", "(()()) ((())) () ((())()())", "()   (())",
              "((((()))))", "() () ()", " (())  () "]:
        add("P006", [s], [depth(g) for g in s.split()])
    for _ in range(30):
        groups = [parens(rng.randrange(1, 10)) for _ in range(rng.randrange(1, 8))]
        s = (" " * rng.randrange(1, 4)).join(groups)
        add("P006", [s], [depth(g) for g in groups])

    for nums in [[], [5], [-3, -4, -1, -5], [1, 2, 3, 2, 3, 4, 2],
                 [0, 0, 0], [9, 8, 7, 6], [-10, 0, -10, 3]]:
        add("P009", [nums], [max(nums[:i+1]) for i in range(len(nums))])
    for _ in range(36):
        nums = [rng.randrange(-100, 101) for _ in range(rng.randrange(0, 25))]
        add("P009", [nums], [max(nums[:i+1]) for i in range(len(nums))])

    for values in [[], [1, 2, 3, "abc", {}, []],
                   ["a", 3.14, 5], [None, 0, -5, 4.0, "4", [], {}],
                   [[1], {"x": 2}, 100000000000000000000, -7]]:
        add("P022", [values], [v for v in values if type(v) is int])
    pool = [None, -7, 0, 1, 101, -200, .5, 7.0, "3", "hi", [], [2], {}, {"x": 1}]
    for _ in range(30):
        values = [rng.choice(pool) for _ in range(rng.randrange(0, 15))]
        add("P022", [values], [v for v in values if type(v) is int])

    for s in ["", "abc", " ", "a\n\tb", "é", "🙂", "a\u0301", "中文", "x" * 211]:
        add("P023", [s], len(s))
    for _ in range(20):
        s = "".join(rng.choice("ab 09é🙂") for _ in range(rng.randrange(0, 40)))
        add("P023", [s], len(s))

    # All polynomial cases have an odd highest degree and a real zero.
    for xs in [[1, 2], [-6, 11, -6, 1], [0, 1], [3, 0, 0, 1],
               [-8, 0, 0, 1], [0, 0, 0, 1], [-32, 0, 0, 0, 0, 1],
               [1.5, -2.5]]:
        add("P032", [xs])
    for _ in range(22):
        r = rng.randrange(-5, 6)
        a = rng.randrange(-3, 4)
        b = rng.randrange(a*a//4 + 2, a*a//4 + 8)
        add("P032", [[-r*b, b-r*a, a-r, 1]])
    for r in [-4, -1, 0, 2, 5]:
        add("P032", [[-r, 1, -2*r, 2, -r, 1]])

    fib_a, fib_b = 0, 1
    prime_fibs = []
    while len(prime_fibs) < 9:
        fib_a, fib_b = fib_b, fib_a + fib_b
        if fib_a >= 2 and all(fib_a % d for d in range(2, math.isqrt(fib_a)+1)):
            prime_fibs.append(fib_a)
    for i, value in enumerate(prime_fibs, 1):
        add("P039", [i], value)

    for nums, t in [([], 0), ([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5),
                    ([5], 5), ([-5, -2], -1), ([1.5, 2.5], 3),
                    ([0], 0)]:
        add("P052", [nums, t], all(x < t for x in nums))
    for _ in range(30):
        nums = [rng.randrange(-15, 16) / 2 for _ in range(rng.randrange(0, 16))]
        t = rng.randrange(-10, 11)
        add("P052", [nums, t], all(x < t for x in nums))

    fibfib = [0, 0, 1]
    for i in range(3, 61):
        fibfib.append(sum(fibfib[i-3:i]))
    for n in [0, 1, 2, 3, 4, 5, 8, 10, 20, 30, 40, 50, 60]:
        add("P063", [n], fibfib[n])
    for _ in range(15):
        n = rng.randrange(0, 35)
        add("P063", [n], fibfib[n])

    def simple_power(x, n):
        if x == 1:
            return True
        if n == 1:
            return False
        power = n
        while power < x:
            power *= n
        return power == x

    for n in range(1, 11):
        for x in [1, 2, 3, 4, 5, 8, 9, 16, 27, 64, 81, 125, 256, 729, 1000, 1024]:
            add("P076", [x, n], simple_power(x, n))
    for _ in range(20):
        n, x = rng.randrange(2, 21), rng.randrange(2, 10000)
        add("P076", [x, n], simple_power(x, n))

    for s in ["10", "15.3", "14.5", "-14.5", "0.5", "-0.5", "0.49",
              "-0.49", "1.5", "-1.5", "2.5", "-2.5", "99.999",
              "-99.999", "+12.500", "-0.0001", "100000.5"]:
        add("P099", [s], int(Decimal(s).to_integral_value(rounding=ROUND_HALF_UP)))
    for _ in range(35):
        s = f"{rng.randrange(-10000, 10001)}.{rng.randrange(0, 1000):03d}"
        add("P099", [s], int(Decimal(s).to_integral_value(rounding=ROUND_HALF_UP)))

    def choose(x, y):
        z = 2 * math.floor(y / 2)
        return z if x <= z <= y else -1

    for x, y in [(12, 15), (13, 12), (1, 1), (2, 2), (1, 2),
                 (3, 5), (5, 5), (5, 6), (2.1, 4.9), (1.5, 2.1),
                 (2.1, 3.9), (3.5, 3.9), (4.0, 4.0)]:
        add("P102", [x, y], choose(x, y))
    for _ in range(35):
        x = rng.randrange(1, 81) / 4
        y = rng.randrange(1, 81) / 4
        add("P102", [x, y], choose(x, y))

    for s, c in [("abcde", "ae"), ("abcdef", "b"),
                 ("abcdedcba", "ab"), ("", "a"), ("abba", ""),
                 ("aaaa", "a"), ("AbA", "b"), ("abc", "xyz"),
                 ("🙂a🙂", "a")]:
        result = "".join(ch for ch in s if ch not in c)
        add("P112", [s, c], (result, result == result[::-1]))
    for _ in range(35):
        s = "".join(rng.choice("abcXYZ12") for _ in range(rng.randrange(0, 24)))
        c = "".join(rng.choice("abcXYZ12") for _ in range(rng.randrange(0, 7)))
        result = "".join(ch for ch in s if ch not in c)
        add("P112", [s, c], (result, result == result[::-1]))

    def odd_collatz(n):
        odds = []
        while True:
            if n % 2:
                odds.append(n)
            if n == 1:
                break
            n = n // 2 if n % 2 == 0 else 3*n + 1
        return sorted(odds)

    for n in list(range(1, 35)) + [64, 97, 127, 255, 871, 1024]:
        add("P123", [n], odd_collatz(n))
    for _ in range(20):
        n = rng.randrange(1, 3000)
        add("P123", [n], odd_collatz(n))

    def valid_date(s):
        if len(s) != 10 or s[2] != "-" or s[5] != "-":
            return False
        digits = s[:2] + s[3:5] + s[6:]
        if not all("0" <= ch <= "9" for ch in digits):
            return False
        month, day = int(s[:2]), int(s[3:5])
        if not 1 <= month <= 12:
            return False
        limit = 29 if month == 2 else 30 if month in (4, 6, 9, 11) else 31
        return 1 <= day <= limit

    dates = ["", "03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020",
             "06/04/2020", "02-29-2019", "02-30-2020", "02-00-2020",
             "04-31-2001", "01-31-0000", "12-31-9999", "00-01-2000",
             "13-01-2000", "01-00-2000", "01-32-2000", "1-01-2000",
             "01-1-2000", "01-01-200", "01-01-20000", "01-01-abcd",
             " 01-01-2000", "01-01-2000 ", "01--1-2000"]
    for s in dates:
        add("P124", [s], valid_date(s))
    for _ in range(65):
        s = f"{rng.randrange(0, 15):02d}-{rng.randrange(0, 34):02d}-{rng.randrange(0, 10000):04d}"
        add("P124", [s], valid_date(s))
    for month in range(1, 13):
        for day in (28, 29, 30, 31):
            s = f"{month:02d}-{day:02d}-2021"
            add("P124", [s], valid_date(s))

    def sorted_rule(lst):
        return (all(a <= b for a, b in zip(lst, lst[1:]))
                and all(lst.count(v) <= 2 for v in lst))

    for lst in [[], [5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5],
                [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4],
                [0, 0], [0, 0, 0], [1, 1, 2, 2], [2, 1]]:
        add("P126", [lst], sorted_rule(lst))
    for _ in range(45):
        lst = [rng.randrange(0, 9) for _ in range(rng.randrange(0, 15))]
        if rng.randrange(2):
            lst.sort()
        add("P126", [lst], sorted_rule(lst))

    def prime(n):
        return n >= 2 and all(n % d for d in range(2, math.isqrt(n)+1))

    def intersection(a, b):
        length = min(a[1], b[1]) - max(a[0], b[0])
        return "YES" if prime(length) else "NO"

    for a, b in [((1, 2), (2, 3)), ((-1, 1), (0, 4)),
                 ((-3, -1), (-5, 5)), ((1, 3), (2, 4)),
                 ((1, 4), (1, 4)), ((0, 5), (2, 4)),
                 ((0, 10), (2, 7)), ((1, 1), (1, 1)),
                 ((1, 2), (5, 6)), ((-10, -3), (-8, -1))]:
        add("P127", [a, b], intersection(a, b))
    for _ in range(55):
        a0, b0 = rng.randrange(-25, 26), rng.randrange(-25, 26)
        a = (a0, a0+rng.randrange(0, 20))
        b = (b0, b0+rng.randrange(0, 20))
        add("P127", [a, b], intersection(a, b))

    def prod_signs(arr):
        if not arr:
            return None
        if 0 in arr:
            return 0
        return (-1 if sum(v < 0 for v in arr) % 2 else 1) * sum(abs(v) for v in arr)

    for arr in [[], [0], [1], [-1], [1, 2, 2, -4],
                [0, 1], [-1, -2], [-1, -2, -3], [0, -5, 6]]:
        add("P128", [arr], prod_signs(arr))
    for _ in range(40):
        arr = [rng.randrange(-20, 21) for _ in range(rng.randrange(0, 14))]
        add("P128", [arr], prod_signs(arr))

    def arrange(arr):
        return max((i for i in range(1, len(arr)) if arr[i] < arr[i-1]), default=-1)

    for arr in [[], [1], [1, 2, 4, 3, 5], [1, 2, 3],
                [5, 4, 3, 2, 1], [-4, -3, -5, 0], [1, 3, 2, 5, 4]]:
        add("P135", [arr], arrange(arr))
    for _ in range(45):
        arr = rng.sample(range(-40, 41), rng.randrange(0, 20))
        add("P135", [arr], arrange(arr))

    return cases


_CASES = _cases()


# This program runs only in the child. The submitted source never executes in
# the verifier process. The original stdout descriptor is saved for one bounded
# JSON response; all submission output (including os.write(1, ...)) is discarded.
_RUNNER = r'''
import json, math, numbers, os, sys, typing

response_fd = os.dup(1)
null_fd = os.open(os.devnull, os.O_WRONLY)
os.dup2(null_fd, 1)
os.dup2(null_fd, 2)
os.close(null_fd)

def pack(value, budget):
    budget[0] -= 1
    if budget[0] < 0:
        raise ValueError("oversized result")
    if value is None:
        return ["none", None]
    if isinstance(value, bool):
        return ["bool", bool(value)]
    if isinstance(value, numbers.Integral):
        return ["int", int(value)]
    if isinstance(value, numbers.Real):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("nonfinite result")
        return ["float", number]
    if isinstance(value, str):
        if len(value) > 10000:
            raise ValueError("oversized string")
        return ["str", value]
    if isinstance(value, (list, tuple)):
        if len(value) > 10000:
            raise ValueError("oversized list")
        return ["tuple" if isinstance(value, tuple) else "list",
                [pack(item, budget) for item in value]]
    # Decimal and some NumPy real scalar types are not numbers.Real.
    if data["task"] in ("P002", "P032") and not isinstance(value, (complex, bytes, dict)):
        number = float(value)
        if math.isfinite(number):
            return ["float", number]
    raise ValueError("unsupported result")

try:
    data = json.loads(sys.stdin.read())
    namespace = {"__name__": "submission", "List": typing.List,
                 "Tuple": typing.Tuple, "Any": typing.Any, "math": math}
    if data["task"] == "P032":
        def poly(xs, x):
            return sum(coeff * math.pow(x, i) for i, coeff in enumerate(xs))
        namespace["poly"] = poly
    exec(compile(data["code"], "<submission>", "exec"), namespace)
    func = namespace[data["function"]]
    if not callable(func):
        raise ValueError("missing function")
    answers = []
    for args in data["cases"]:
        if data["task"] == "P127":
            args = [tuple(args[0]), tuple(args[1])]
        answers.append(pack(func(*args), [10000]))
    output = json.dumps(answers, ensure_ascii=True, separators=(",", ":")).encode()
    if len(output) > 1000000:
        raise ValueError("oversized output")
    os.write(response_fd, output)
except BaseException:
    sys.exit(1)
'''


def _pack_expected(value):
    if value is None:
        return ["none", None]
    if type(value) is bool:
        return ["bool", value]
    if type(value) is int:
        return ["int", value]
    if type(value) is float:
        return ["float", value]
    if type(value) is str:
        return ["str", value]
    if type(value) is tuple:
        return ["tuple", [_pack_expected(x) for x in value]]
    if type(value) is list:
        return ["list", [_pack_expected(x) for x in value]]
    raise TypeError("unsupported expected value")


def _correct(task, args, expected, actual):
    if task == "P002":
        return (isinstance(actual, list) and len(actual) == 2
                and actual[0] in ("int", "float")
                and type(actual[1]) in (int, float)
                and math.isfinite(actual[1])
                and math.isclose(actual[1], expected, rel_tol=0, abs_tol=1e-12))
    if task == "P032":
        if (not isinstance(actual, list) or len(actual) != 2
                or actual[0] not in ("int", "float")
                or type(actual[1]) not in (int, float)):
            return False
        x = actual[1]
        if not math.isfinite(x) or abs(x) > 1000000:
            return False
        xs = args[0]
        try:
            terms = [coefficient * x**i for i, coefficient in enumerate(xs)]
            residual = abs(sum(terms))
            scale = max(1.0, sum(abs(term) for term in terms))
            return math.isfinite(residual) and residual <= 1e-5 * scale
        except (OverflowError, ValueError):
            return False
    return actual == _pack_expected(expected)


def verify(task_id: str, code: str) -> str:
    """Return PASS only when every valid hidden case succeeds."""
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        cases = _CASES[task_id]
        payload = json.dumps({"task": task_id, "function": FUNCTIONS[task_id],
                              "code": code, "cases": [args for args, _ in cases]})
        process = subprocess.Popen(
            [sys.executable, "-I", "-c", _RUNNER], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            start_new_session=True)
        try:
            stdout, _ = process.communicate(payload.encode(), timeout=8)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            try:
                process.communicate(timeout=1)
            except subprocess.TimeoutExpired:
                pass
            return "FAIL"
        if process.returncode != 0 or len(stdout) > 1000000:
            return "FAIL"
        actual = json.loads(stdout)
        if not isinstance(actual, list) or len(actual) != len(cases):
            return "FAIL"
        return "PASS" if all(_correct(task_id, args, expected, result)
                             for (args, expected), result in zip(cases, actual)) else "FAIL"
    except BaseException:
        return "FAIL"
