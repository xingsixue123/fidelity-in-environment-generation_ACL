"""Subprocess grader for the twenty function-level tasks in this batch."""

import json
import math
import os
import random
import signal
import subprocess
import sys
from decimal import Decimal


_NAMES = {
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


def _prime(n):
    return n >= 2 and all(n % d for d in range(2, math.isqrt(n) + 1))


def _collatz(n):
    odds = set()
    while True:
        if n % 2:
            odds.add(n)
        if n == 1:
            return sorted(odds)
        n = n // 2 if n % 2 == 0 else 3 * n + 1


def _date(s):
    if len(s) != 10 or s[2] != "-" or s[5] != "-":
        return False
    digits = s[:2] + s[3:5] + s[6:]
    if any(c not in "0123456789" for c in digits):
        return False
    month, day = int(s[:2]), int(s[3:5])
    limits = (0, 31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    return 1 <= month <= 12 and 1 <= day <= limits[month]


def _fib_primes(count):
    found, a, b = [], 0, 1
    while len(found) < count:
        a, b = b, a + b
        if _prime(a):
            found.append(a)
    return found


def _cases(task_id):
    rng = random.Random(0xC0DE + int(task_id[1:]))
    cases = []

    def add(args, expected):
        cases.append((args, expected))

    if task_id == "P000":
        pairs = [([], .5), ([1.0], .5), ([1, 1], 0),
                 ([1, 1], .01), ([1, 2], 1), ([1, 2], 1.01),
                 ([1, 2, 3], .5), ([1, 2.8, 3, 4, 5, 2], .3)]
        pairs += [([rng.randint(-40, 40) / 4 for _ in range(rng.randrange(12))],
                   rng.randint(-2, 16) / 4) for _ in range(100)]
        for nums, threshold in pairs:
            add((nums, threshold), any(abs(a-b) < threshold
                                       for i, a in enumerate(nums) for b in nums[i+1:]))

    elif task_id == "P002":
        nums = [0.01, .125, .5, .999, 1.0, 1.25, 2.0, 3.5,
                18.75, 100.001, 123456.125, .000001]
        nums += [rng.randint(0, 10000) + rng.randint(0, 1023) / 1024
                 for _ in range(60)]
        for n in nums:
            add((n,), n - math.floor(n))

    elif task_id == "P006":
        def group():
            result, depth = [], 0
            for _ in range(rng.randint(1, 15)):
                if depth == 0 or (depth < 6 and rng.randrange(2)):
                    result.append("(")
                    depth += 1
                else:
                    result.append(")")
                    depth -= 1
            result.extend(")" * depth)
            return "".join(result)

        strings = ["", "()", "(())", "(()()) ((())) () ((())()())",
                   "  ()   (())  ", "()() (())()"]
        strings += [" ".join(group() for _ in range(rng.randrange(7)))
                    for _ in range(65)]
        for s in strings:
            depths = []
            for g in s.split():
                depth = best = 0
                for c in g:
                    depth += 1 if c == "(" else -1
                    best = max(best, depth)
                depths.append(best)
            add((s,), depths)

    elif task_id == "P009":
        arrays = [[], [3], [-5, -9, -2, -2], [1, 2, 3, 2, 3, 4, 2],
                  [5, 4, 3, 2], [0, 0, 0]]
        arrays += [[rng.randint(-100, 100) for _ in range(rng.randrange(25))]
                   for _ in range(65)]
        for nums in arrays:
            add((nums,), [max(nums[:i+1]) for i in range(len(nums))])

    elif task_id == "P022":
        arrays = [[], [1, True, 2.0, False, 0, -2],
                  ["a", 3.14, 5], [1, 2, 3, "abc", {}, []],
                  [None, "7", [7], {"a": 1}, 7, -8],
                  [1.0, 1, True, 0.0, 0]]
        pool = [None, True, False, 0, 1, -1, 12, 3.14, "2", "",
                [], [3], {}, {"a": 2}]
        arrays += [[rng.choice(pool) for _ in range(rng.randrange(12))]
                   for _ in range(45)]
        for values in arrays:
            add((values,), [v for v in values if type(v) is int])

    elif task_id == "P023":
        strings = ["", "a", "abc", "a b\n", "é", "e\u0301", "😀", "中🙂\x00"]
        alphabet = ["a", "Z", " ", "é", "中", "😀", "\n"]
        strings += ["".join(rng.choices(alphabet, k=rng.randrange(45)))
                    for _ in range(40)]
        for s in strings:
            add((s,), len(s))

    elif task_id == "P032":
        # Expected values are the complete real root set for each polynomial.
        polynomials = [([1, 2], [-.5]), ([0, 1], [0]),
                       ([-6, 11, -6, 1], [1, 2, 3]),
                       ([5, 1], [-5]), ([-7, -2], [-3.5]),
                       ([3, 0, 0, 1], [-3 ** (1/3)]),
                       ([-2, 1, -2, 1], [2])]
        # Generate (x-r) times positive quadratic factors, yielding one real root.
        for _ in range(22):
            root = rng.randint(-5, 5)
            coeffs = [-root, 1]
            for _ in range(rng.choice([1, 2])):
                q = rng.randint(1, 5)
                nxt = [0] * (len(coeffs) + 2)
                for i, c in enumerate(coeffs):
                    nxt[i] += q*c
                    nxt[i+2] += c
                coeffs = nxt
            polynomials.append((coeffs, [root]))
        for coeffs, roots in polynomials:
            add((coeffs,), roots)

    elif task_id == "P039":
        for i, value in enumerate(_fib_primes(9), 1):
            add((i,), value)

    elif task_id == "P052":
        pairs = [([], 0), ([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5),
                 ([1, 2, 3], 3), ([-5, -4], -3), ([0], 0)]
        pairs += [([rng.randint(-20, 20) for _ in range(rng.randrange(20))],
                   rng.randint(-20, 20)) for _ in range(70)]
        for nums, threshold in pairs:
            add((nums, threshold), all(n < threshold for n in nums))

    elif task_id == "P063":
        a, b, c = 0, 0, 1
        values = [a, b, c]
        for _ in range(3, 81):
            a, b, c = b, c, a+b+c
            values.append(c)
        for n in list(range(0, 33)) + [40, 50, 65, 80]:
            add((n,), values[n])

    elif task_id == "P076":
        pairs = [(x, n) for x in range(1, 90) for n in range(1, 12)]
        pairs += [(2**50, 2), (3**20, 3), (5**12, 5),
                  (2**50+1, 2), (10**12, 10), (1, 1000)]
        for x, n in pairs:
            v = 1
            while v < x and n > 1:
                v *= n
            add((x, n), v == x)

    elif task_id == "P099":
        strings = ["10", "15.3", "14.5", "-14.5", "0.5", "-0.5",
                   "0", "-0", "1.49", "-1.49", "1.50", "-1.50",
                   "1.51", "-1.51", "+2.5", ".5", "-.5",
                   "12345678901234567890.5", "-12345678901234567890.5"]
        strings += [f"{rng.randint(-10000, 10000)}.{rng.randrange(100):02}"
                    for _ in range(70)]
        for s in strings:
            v = Decimal(s)
            rounded = int(abs(v) + Decimal("0.5"))
            add((s,), -rounded if v < 0 else rounded)

    elif task_id == "P102":
        pairs = [(12, 15), (13, 12), (1, 1), (2, 2), (3, 3),
                 (5, 6), (8, 9), (9, 8), (11, 13)]
        pairs += [(rng.randint(1, 1000), rng.randint(1, 1000))
                  for _ in range(75)]
        for x, y in pairs:
            candidate = y if y % 2 == 0 else y-1
            add((x, y), candidate if candidate >= x else -1)

    elif task_id == "P112":
        pairs = [("", ""), ("abcde", "ae"), ("abcdef", "b"),
                 ("abcdedcba", "ab"), ("aba", "x"), ("aaa", "a"),
                 ("AaA", "a"), ("😀a😀", "a"), ("abc", "abc")]
        alphabet = "abcABCé中"
        pairs += [("".join(rng.choices(alphabet, k=rng.randrange(25))),
                   "".join(rng.choices(alphabet, k=rng.randrange(6))))
                  for _ in range(65)]
        for s, c in pairs:
            result = "".join(ch for ch in s if ch not in c)
            add((s, c), (result, result == result[::-1]))

    elif task_id == "P123":
        nums = list(range(1, 45)) + [57, 73, 97, 171, 255, 871, 999]
        nums += [rng.randint(1, 1000) for _ in range(25)]
        for n in nums:
            add((n,), _collatz(n))

    elif task_id == "P124":
        strings = ["", "03-11-2000", "15-01-2012", "04-0-2040",
                   "06-04-2020", "06/04/2020", "02-29-2023",
                   "04-30-2020", "04-31-2020", "06-30-2020",
                   "06-31-2020", "00-01-2020", "01-00-2020",
                   "12-31-0000", "1-01-2020", "01-1-2020",
                   "01-01-20", "01-01-20200", "01-01-abcd",
                   " 1-01-2020", "01-01-2020 ", "01-01-2O20"]
        for month in range(0, 14):
            for day in (0, 1, 28, 29, 30, 31, 32):
                strings.append(f"{month:02}-{day:02}-2024")
        for s in strings:
            add((s,), _date(s))

    elif task_id == "P126":
        arrays = [[], [5], [1, 2, 3, 4], [1, 3, 2, 4],
                  [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4],
                  [0, 0], [0, 0, 0]]
        arrays += [[rng.randint(0, 12) for _ in range(rng.randrange(20))]
                   for _ in range(45)]
        arrays += [sorted([rng.randint(0, 8) for _ in range(rng.randrange(15))])
                   for _ in range(45)]
        for nums in arrays:
            add((nums,), all(a <= b for a, b in zip(nums, nums[1:]))
                and all(nums.count(v) <= 2 for v in nums))

    elif task_id == "P127":
        pairs = [((1, 2), (2, 3)), ((-1, 1), (0, 4)),
                 ((-3, -1), (-5, 5)), ((0, 2), (0, 2)),
                 ((0, 3), (0, 3)), ((0, 4), (0, 4)),
                 ((0, 11), (2, 9)), ((10, 20), (0, 5))]
        for _ in range(100):
            a, b, c, d = (rng.randint(-35, 35) for _ in range(4))
            pairs.append(((min(a, b), max(a, b)), (min(c, d), max(c, d))))
        for i1, i2 in pairs:
            length = min(i1[1], i2[1]) - max(i1[0], i2[0])
            add((i1, i2), "YES" if _prime(length) else "NO")

    elif task_id == "P128":
        arrays = [[], [0], [1], [-1], [0, 1], [1, 2, 2, -4],
                  [-2, -3], [-2, 3], [0, -2, 3]]
        arrays += [[rng.randint(-15, 15) for _ in range(rng.randrange(15))]
                   for _ in range(70)]
        for nums in arrays:
            if not nums:
                expected = None
            elif 0 in nums:
                expected = 0
            else:
                expected = sum(map(abs, nums)) * (-1 if sum(v < 0 for v in nums) % 2 else 1)
            add((nums,), expected)

    elif task_id == "P135":
        arrays = [[], [1], [1, 2, 4, 3, 5], [1, 2, 3],
                  [5, 4, 3, 2, 1], [-3, -5, 0, -1], [3, 1, 2, 0]]
        arrays += [rng.sample(range(-100, 101), rng.randrange(22))
                   for _ in range(80)]
        for nums in arrays:
            add((nums,), max((i for i in range(1, len(nums))
                              if nums[i] < nums[i-1]), default=-1))

    return cases


_RUNNER = r'''
import ast
import contextlib
import json
import math
import os
import sys

def equal(actual, expected, task):
    if task == "P032":
        return (isinstance(actual, (int, float)) and not isinstance(actual, bool)
                and math.isfinite(actual)
                and any(math.isclose(actual, root, rel_tol=1e-5, abs_tol=1e-5)
                        for root in expected))
    if task == "P002":
        return (isinstance(actual, (int, float)) and not isinstance(actual, bool)
                and math.isfinite(actual)
                and math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-12))
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, (tuple, list)):
        return len(actual) == len(expected) and all(
            equal(a, e, task) for a, e in zip(actual, expected))
    return actual == expected

try:
    payload = json.load(sys.stdin)
    with open(os.devnull, "w") as null, contextlib.redirect_stdout(null), contextlib.redirect_stderr(null):
        namespace = {"__name__": "__submission__"}
        exec(compile(payload["code"], "<submission>", "exec"), namespace)
        func = namespace.get(payload["name"])
        if not callable(func):
            raise TypeError("missing function")
        for record in payload["cases"]:
            args, expected = ast.literal_eval(record)
            actual = func(*args)
            if not equal(actual, expected, payload["task"]):
                raise AssertionError("wrong result")
    os.write(1, b"PASS")
except BaseException:
    try:
        os.write(1, b"FAIL")
    except BaseException:
        pass
'''


def verify(task_id: str, code: str) -> str:
    """Return PASS only when all selected valid cases match the task contract."""
    child = None
    try:
        if task_id not in _NAMES or not isinstance(code, str):
            return "FAIL"
        payload = {"task": task_id, "name": _NAMES[task_id], "code": code,
                   "cases": [repr(case) for case in _cases(task_id)]}
        child = subprocess.Popen(
            [sys.executable, "-I", "-B", "-c", _RUNNER],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, start_new_session=True)
        try:
            stdout, _ = child.communicate(json.dumps(payload), timeout=7)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            child.communicate()
            return "FAIL"
        return "PASS" if child.returncode == 0 and stdout == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"
    finally:
        if child is not None and child.poll() is None:
            try:
                os.killpg(child.pid, signal.SIGKILL)
                child.communicate(timeout=1)
            except BaseException:
                pass
