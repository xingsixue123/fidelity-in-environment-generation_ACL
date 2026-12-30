"""Local validation: python3 test_verifier.py (standard library only)."""

import math
import time
import unittest

import verifier as v


GOOD = {
    "P000": """def has_close_elements(numbers, threshold):
    a = sorted(numbers)
    return any(a[i + 1] - a[i] < threshold for i in range(len(a) - 1))
""",
    "P002": "def truncate_number(number): return number % 1",
    "P006": """def parse_nested_parens(paren_string):
    result = []
    for group in paren_string.split():
        stack = []
        best = 0
        for char in group:
            if char == '(':
                stack.append(char)
                best = max(best, len(stack))
            else:
                stack.pop()
        result.append(best)
    return result
""",
    "P009": """def rolling_max(numbers):
    result = []
    for x in numbers:
        result.append(max(result[-1], x) if result else x)
    return result
""",
    "P022": "def filter_integers(values): return [x for x in values if type(x) == int]",
    "P023": "strlen = len",
    "P032": """import math
def poly(xs, x):
    return sum([c * math.pow(x, i) for i, c in enumerate(xs)])
def roots(xs):
    xs = list(xs)
    while xs and xs[-1] == 0:
        xs.pop()
    if not xs:
        return [0.0]
    if len(xs) == 1:
        return []
    if len(xs) == 2:
        return [-xs[0] / xs[1]]
    bound = 1 + max(abs(c / xs[-1]) for c in xs[:-1])
    critical = roots([i * xs[i] for i in range(1, len(xs))])
    points = [-bound] + sorted(x for x in critical if -bound < x < bound) + [bound]
    found = [x for x in points if abs(poly(xs, x)) <= 1e-7]
    for lo, hi in zip(points, points[1:]):
        a, b = poly(xs, lo), poly(xs, hi)
        if (a > 0) == (b > 0) or a == 0 or b == 0:
            continue
        best = lo
        for _ in range(160):
            mid = (lo + hi) / 2
            f = poly(xs, mid)
            if abs(f) < abs(poly(xs, best)):
                best = mid
            if f == 0 or mid == lo or mid == hi:
                break
            if (a > 0) == (f > 0):
                lo, a = mid, f
            else:
                hi = mid
        found.append(best)
    return found
def find_zero(xs):
    candidates = roots(xs)
    return min(candidates, key=lambda x: abs(poly(xs, x)))
""",
    "P039": """def prime(n):
    if n < 2: return False
    for p in (2, 3, 5, 7, 11, 13):
        if n % p == 0: return n == p
    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in (2, 325, 9375, 28178, 450775, 9780504, 1795265022):
        if a % n == 0: continue
        x = pow(a, d, n)
        if x == 1 or x == n - 1: continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1: break
        else: return False
    return True
def prime_fib(n):
    a, b = 0, 1
    while n:
        a, b = b, a + b
        if prime(a): n -= 1
    return a
""",
    "P052": "def below_threshold(l, t): return not any(x >= t for x in l)",
    "P063": """from functools import lru_cache
@lru_cache(None)
def fibfib(n):
    if n < 2: return 0
    if n == 2: return 1
    return fibfib(n-1) + fibfib(n-2) + fibfib(n-3)
""",
    "P076": """def is_simple_power(x, n):
    if x == 1: return True
    if n == 0: return x == 0
    if n == 1: return False
    if n == -1: return x == -1
    if x == 0: return False
    while x % n == 0:
        x //= n
    return x == 1
""",
    "P099": """import math
def closest_integer(value):
    f = float(value)
    lower, upper = math.floor(f), math.ceil(f)
    if f - lower == upper - f:
        return upper if f >= 0 else lower
    return lower if f - lower < upper - f else upper
""",
    "P102": """def choose_num(x, y):
    for n in range(y, x - 1, -1):
        if n % 2 == 0: return n
    return -1
""",
    "P112": """def reverse_delete(s, c):
    for char in c:
        s = s.replace(char, '')
    return s, s == ''.join(reversed(s))
""",
    "P123": """def get_odd_collatz(n):
    found = {1}
    while n != 1:
        if n % 2:
            found.add(n)
            n = 3*n + 1
        else: n //= 2
    return sorted(found)
""",
    "P124": """import re
def valid_date(date):
    if re.fullmatch(r'[0-9]{2}-[0-9]{2}-[0-9]{4}', date) is None: return False
    m, d, y = map(int, date.split('-'))
    days = [31,29,31,30,31,30,31,31,30,31,30,31]
    return 1 <= m <= 12 and 1 <= d <= days[m - 1]
""",
    "P126": """from collections import Counter
def is_sorted(lst):
    return lst == sorted(lst) and all(v <= 2 for v in Counter(lst).values())
""",
    "P127": """import math
def intersection(interval1, interval2):
    n = min(interval1[1], interval2[1]) - max(interval1[0], interval2[0])
    if n < 2: return 'NO'
    return 'NO' if any(n % i == 0 for i in range(2, math.isqrt(n) + 1)) else 'YES'
""",
    "P128": """def prod_signs(arr):
    if not arr: return None
    sign = 1
    for x in arr:
        sign *= 1 if x > 0 else -1 if x < 0 else 0
    return sign * sum(map(abs, arr))
""",
    "P135": """def can_arrange(arr):
    for i in range(len(arr) - 1, 0, -1):
        if arr[i] < arr[i-1]: return i
    return -1
""",
}


BAD = {
    "P000": GOOD["P000"].replace(" < threshold", " <= threshold"),
    "P002": "def truncate_number(number): return round(number % 1, 2)",
    "P006": "def parse_nested_parens(s): return [g.count('(') for g in s.split()]",
    "P009": "def rolling_max(numbers): return sorted(numbers)",
    "P022": "def filter_integers(values): return [x for x in values if isinstance(x, int)]",
    "P023": "def strlen(string): return len(string.encode('utf-8'))",
    "P032": "def find_zero(xs): return 0.0",
    "P039": "def prime_fib(n): return [2,3,5,13,89,233,1597,28657,514229,433494437,2971215073,99194853094755499][n-1]",
    "P052": "def below_threshold(l,t): return all(x <= t for x in l)",
    "P063": GOOD["P063"].replace("fibfib(n-2) + fibfib(n-3)", "fibfib(n-2)"),
    "P076": """import math
def is_simple_power(x,n):
    if x == 1: return True
    if n == 0: return x == 0
    if n == 1: return False
    if n == -1: return x in (-1,1)
    if x == 0: return False
    e = math.log(abs(x)) / math.log(abs(n))
    return e.is_integer() and n ** int(e) == x
""",
    "P099": "def closest_integer(value): return round(float(value))",
    "P102": "def choose_num(x,y): return y - y%2 if x <= y else -1",
    "P112": GOOD["P112"].replace("return s, s == ''.join(reversed(s))", "return [s, s == ''.join(reversed(s))]"),
    "P123": GOOD["P123"].replace("n //= 2", "n = int(n / 2)"),
    "P124": """def valid_date(s):
    try:
        m,d,y = map(int,s.split('-'))
        return 1 <= m <= 12 and 1 <= d <= (29 if m == 2 else 30 if m in [4,6,9,11] else 31)
    except: return False
""",
    "P126": "def is_sorted(lst): return lst == sorted(lst)",
    "P127": GOOD["P127"].replace("- max(interval1[0], interval2[0])", "- max(interval1[0], interval2[0]) + 1"),
    "P128": "def prod_signs(arr): return sum(arr) if arr else None",
    "P135": """def can_arrange(arr):
    for i in range(1, len(arr)):
        if arr[i] < arr[i-1]: return i
    return -1
""",
}


class GraderTests(unittest.TestCase):
    def test_correct_programs(self):
        for task, code in GOOD.items():
            with self.subTest(task=task):
                self.assertEqual(v.verify(task, code), "PASS")

    def test_wrong_programs(self):
        for task, code in BAD.items():
            with self.subTest(task=task):
                self.assertEqual(v.verify(task, code), "FAIL")

    def test_execution_contract(self):
        programs = [
            ("strlen = len", "PASS"),
            ("strlen = len\nstrlen = lambda x: 0", "FAIL"),
            ("def strlen(x): return float(len(x))", "PASS"),
            ("from fractions import Fraction\ndef strlen(x): return Fraction(len(x))", "PASS"),
            ("from decimal import Decimal\ndef strlen(x): return Decimal(len(x))", "PASS"),
            ("def strlen(x):\n print(x * 10000)\n return len(x)", "PASS"),
            ("def strlen(x): return len(x)\nif __name__ == '__main__':\n raise RuntimeError()", "FAIL"),
            ("def strlen(x: List[str]): return len(x)", "FAIL"),
            ("from __future__ import annotations\ndef strlen(x: List[str]): return len(x)", "PASS"),
            ("def strlen(x): return len(x)\nimport __main__\nassert __main__.strlen is strlen", "PASS"),
            ("```python\nstrlen = len\n```", "FAIL"),
            ("    return len(string)", "FAIL"),
            ("strlen = 3", "FAIL"), ("def other(x): return len(x)", "FAIL"),
            ("def strlen(x): raise SystemExit(0)", "FAIL"),
            ("import os\nos._exit(0)", "FAIL"),
            ("input()\nstrlen = len", "FAIL"),
            ("def strlen(x): return strlen(x)", "FAIL"),
            ("def strlen(x): return math.floor(len(x))", "FAIL"),
            ("def strlen(x): return len(bytearray(2 * 1024**3))", "FAIL"),
        ]
        for code, expected in programs:
            with self.subTest(code=code):
                self.assertEqual(v.verify("P023", code), expected)
        self.assertEqual(v.verify("bad", ""), "FAIL")
        self.assertEqual(v.verify([], ""), "FAIL")
        self.assertEqual(v.verify("P023", None), "FAIL")
        self.assertEqual(v.verify("P023", "\x00"), "FAIL")

    def test_comparison_and_mutation(self):
        self.assertEqual(v.verify("P009", GOOD["P009"].replace("return result", "numbers.clear()\n    return result")), "PASS")
        for task in ["P006", "P009", "P022", "P123"]:
            name = v._NAMES[task]
            code = GOOD[task] + f"\n_original = {name}\ndef {name}(*args): return tuple(_original(*args))"
            self.assertEqual(v.verify(task, code), "FAIL")
        self.assertEqual(v.verify("P009", GOOD["P009"] + "\nclass L(list): pass\nf = rolling_max\ndef rolling_max(a): return L(f(a))"), "FAIL")
        self.assertEqual(v.verify("P009", GOOD["P009"] + "\nf = rolling_max\ndef rolling_max(a): return (x for x in f(a))"), "FAIL")
        self.assertEqual(v.verify("P128", GOOD["P128"].replace("return None", "return 0")), "FAIL")
        self.assertEqual(v.verify("P052", GOOD["P052"].replace("return not any(x >= t for x in l)", "return int(not any(x >= t for x in l))")), "PASS")
        self.assertEqual(v.verify("P002", "def truncate_number(n): return n-int(n)+0.0000005"), "PASS")
        self.assertEqual(v.verify("P002", "def truncate_number(n): return n-int(n)+0.000002"), "FAIL")
        for value in ["float('nan')", "float('inf')", "1j", "'0'"]:
            self.assertEqual(v.verify("P032", f"def find_zero(xs): return {value}"), "FAIL")
        mutating = GOOD["P032"] + "\noriginal = find_zero\ndef find_zero(xs):\n x=original(xs)\n xs.clear()\n return x"
        self.assertEqual(v.verify("P032", mutating), "PASS")
        self.assertEqual(v.verify("P032", "def find_zero(xs):\n xs[:] = [0,0]\n return 0"), "FAIL")
        self.assertEqual(v.verify("P032", "def find_zero(xs): return poly(xs, 0)"), "FAIL")
        any_root = GOOD["P032"] + "\ndef find_zero(xs):\n if not any(xs): return 123.456\n return max(x for x in roots(xs) if abs(poly(xs,x)) <= 1e-4)"
        self.assertEqual(v.verify("P032", any_root), "PASS")
        recursive_collatz = "def walk(n):\n if n == 1: return [1]\n tail = walk(n//2 if n%2 == 0 else 3*n+1)\n if n%2: tail.append(n)\n return tail\ndef get_odd_collatz(n): return sorted(walk(n))"
        self.assertEqual(v.verify("P123", recursive_collatz), "PASS")
        exact_decimal = "from decimal import Decimal, ROUND_HALF_UP\ndef closest_integer(v): return int(Decimal(v).to_integral_value(rounding=ROUND_HALF_UP))"
        self.assertEqual(v.verify("P099", exact_decimal), "FAIL")

    def test_timeouts(self):
        for code in ["while True: pass", "def strlen(x):\n while True: pass", "def strlen(x):\n while True: print('x'*1000)"]:
            start = time.monotonic()
            self.assertEqual(v.verify("P023", code), "FAIL")
            self.assertLess(time.monotonic() - start, 7)
        slow = "def fibfib(n):\n if n<2: return 0\n if n==2: return 1\n return fibfib(n-1)+fibfib(n-2)+fibfib(n-3)"
        self.assertEqual(v.verify("P063", slow), "FAIL")

    def test_oracle_invariants(self):
        for n in range(5000):
            trial = n >= 2 and all(n % d for d in range(2, math.isqrt(n) + 1))
            self.assertEqual(v._prime(n), trial)
        for n in range(-10, 11):
            possibilities = {n**e for e in range(16)}
            for x in range(-200, 201):
                self.assertEqual(v._power(x, n), x in possibilities)
        for task in v._NAMES:
            cases = v._cases(task)
            self.assertTrue(cases)
            for case in cases:
                if task == "P123":
                    self.assertIsNotNone(case["expected"])
                    self.assertLessEqual(v._collatz(case["args"][0])[1], 961)
                elif task == "P032":
                    self.assertIn(len(case["args"][0]), range(2, 21, 2))
                    self.assertTrue(all(type(x) is int and abs(x) <= 1900000000 for x in case["args"][0]))
                elif task == "P135":
                    self.assertEqual(len(case["args"][0]), len(set(case["args"][0])))
        self.assertEqual(max(v._collatz(c["args"][0])[1] for c in v._cases("P123")), 961)

    def test_numpy_when_available(self):
        import importlib.util
        if importlib.util.find_spec("numpy") is None:
            self.skipTest("numpy is not installed in the local environment")
        self.assertEqual(v.verify("P023", "import numpy as np\ndef strlen(x): return np.int64(len(x))"), "PASS")
        self.assertEqual(v.verify("P023", "import numpy as np\ndef strlen(x): return np.float64(len(x))"), "PASS")
        self.assertEqual(v.verify("P032", "import numpy as np\ndef find_zero(xs): return np.complex64(-0.5+1j)"), "FAIL")


if __name__ == "__main__":
    unittest.main(verbosity=2)
