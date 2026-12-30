"""Local smoke/regression checks; run with python3 -m unittest -v."""

import concurrent.futures
import importlib.util
import math
import os
from pathlib import Path
import tempfile
import time
import unittest

import verifier


CORRECT = {
    "P000": """
def has_close_elements(numbers, threshold):
    a = sorted(numbers)
    return any(abs(a[i] - a[i-1]) < threshold for i in range(1, len(a)))
""",
    "P002": "def truncate_number(number): return number % 1.0",
    "P006": """
def parse_nested_parens(s):
    result = []
    for group in s.split():
        level, high = 0, 0
        for char in group:
            level += {'(': 1, ')': -1}[char]
            if level > high: high = level
        result.append(high)
    return result
""",
    "P009": """
from itertools import accumulate
def rolling_max(numbers): return list(accumulate(numbers, max))
""",
    "P022": "def filter_integers(values): return [x for x in values if type(x) == int]",
    "P023": "strlen = len",
    "P032": """
import math
def poly(xs, x):
    return sum([v * math.pow(x, i) for i, v in enumerate(xs)])
def find_zero(xs):
    # Handle exact/repeated roots before bracketing a sign change.
    for x in range(-16, 17):
        if abs(poly(xs, x)) <= 1e-6:
            return float(x)
    lo, hi = -1., 1.
    while poly(xs, lo) * poly(xs, hi) > 0:
        lo *= 2
        hi *= 2
    flo = poly(xs, lo)
    for _ in range(1100):
        mid = (lo + hi) / 2
        value = poly(xs, mid)
        if abs(value) <= 1e-7:
            return mid
        if mid == lo or mid == hi:
            return min([lo, hi], key=lambda x: abs(poly(xs, x)))
        if (value < 0) == (flo < 0):
            lo, flo = mid, value
        else:
            hi = mid
    return mid
""",
    "P039": """
def prime_fib(n):
    return [2,3,5,13,89,233,1597,28657,514229,433494437,2971215073,99194853094755497][n-1]
""",
    "P052": "def below_threshold(l, t): return not any(x >= t for x in l)",
    "P063": """
from functools import lru_cache
@lru_cache(None)
def fibfib(n):
    return [0,0,1][n] if n < 3 else fibfib(n-1)+fibfib(n-2)+fibfib(n-3)
""",
    "P076": """
def is_simple_power(x, n):
    if x == 1: return True
    if n == 0: return x == 0
    if n == 1: return False
    if n == -1: return x == -1
    if x == 0: return False
    while x != 1:
        if x % n: return False
        x //= n
    return True
""",
    "P099": """
import math
def closest_integer(value):
    v = float(value)
    lo, hi = math.floor(v), math.ceil(v)
    if v - lo == hi - v:
        return lo if v < 0 else hi
    return lo if v - lo < hi - v else hi
""",
    "P102": """
def choose_num(x, y):
    for v in range(y, x-1, -1):
        if v % 2 == 0: return v
    return -1
""",
    "P112": """
def reverse_delete(s, c):
    for char in c: s = s.replace(char, '')
    return s, s == s[::-1]
""",
    "P123": """
def get_odd_collatz(n):
    result = []
    while True:
        if n & 1: result.append(n)
        if n == 1: return sorted(result)
        n = 3*n+1 if n & 1 else n//2
""",
    "P124": """
import re
def valid_date(date):
    if re.fullmatch(r'[0-9]{2}-[0-9]{2}-[0-9]{4}', date) is None: return False
    m, d, y = map(int, date.split('-'))
    return 1 <= m <= 12 and 1 <= d <= [31,29,31,30,31,30,31,31,30,31,30,31][m-1]
""",
    "P126": """
def is_sorted(lst):
    for i in range(1, len(lst)):
        if lst[i] < lst[i-1]: return False
        if i >= 2 and lst[i] == lst[i-2]: return False
    return True
""",
    "P127": """
import math
def intersection(a, b):
    n = min(a[1],b[1])-max(a[0],b[0])
    return 'YES' if n >= 2 and all(n % k for k in range(2, math.isqrt(n)+1)) else 'NO'
""",
    "P128": """
def prod_signs(arr):
    if not arr: return None
    if 0 in arr: return 0
    return sum(map(abs, arr)) * (-1)**sum(x < 0 for x in arr)
""",
    "P135": """
def can_arrange(arr):
    for i in range(len(arr)-1, 0, -1):
        if arr[i] < arr[i-1]: return i
    return -1
""",
}


class GraderTests(unittest.TestCase):
    def test_correct_all_tasks(self):
        for task, code in CORRECT.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, code), "PASS")

    def test_wrong_all_tasks(self):
        wrong = {
            "P000": "def has_close_elements(a,t): return any(abs(x-y)<=t for i,x in enumerate(a) for y in a[i+1:])",
            "P002": "def truncate_number(x): return round(x % 1, 2)",
            "P006": "def parse_nested_parens(s): return [g.count('(') for g in s.split()]",
            "P009": "def rolling_max(a): return sorted(a)",
            "P022": "def filter_integers(a): return [v for v in a if isinstance(v,int)]",
            "P023": "def strlen(s): return len(s.encode())",
            "P032": "def find_zero(xs): return -xs[0]/xs[-1]",
            "P039": "def prime_fib(n): return [2,3,5,13,89][(n-1)%5]",
            "P052": "def below_threshold(a,t): return all(x<=t for x in a)",
            "P063": "def fibfib(n): return n",
            "P076": "def is_simple_power(x,n): return x==1 or x==n or (n>1 and x>0 and x%n==0)",
            "P099": "def closest_integer(v): return round(float(v))",
            "P102": "def choose_num(x,y): return y-y%2",
            "P112": "def reverse_delete(s,c): return (s.replace(c,''),False)",
            "P123": "def get_odd_collatz(n): return [1,n] if n%2 else [1]",
            "P124": """
def valid_date(date):
    try:
        m,d,y=map(int,date.split('-'))
        return 1<=m<=12 and 1<=d<=[31,29,31,30,31,30,31,31,30,31,30,31][m-1]
    except: return False
""",
            "P126": "def is_sorted(a): return a==sorted(a)",
            "P127": "def intersection(a,b): return 'YES' if min(a[1],b[1])-max(a[0],b[0])+1 in (2,3,5,7) else 'NO'",
            "P128": "def prod_signs(a): return sum(a) if a else None",
            "P135": "def can_arrange(a): return next((i for i in range(1,len(a)) if a[i]<a[i-1]),-1)",
        }
        for task, code in wrong.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, code), "FAIL")

    def test_execution_rules(self):
        cases = [
            ("strlen = len", "PASS"),
            ("def strlen(x): return 999\nstrlen = len", "PASS"),
            ("strlen = len\nstrlen = None", "FAIL"),
            ("```python\nstrlen = len\n```", "FAIL"),
            ("return len(string)", "FAIL"),
            ("def strlen(s: List[str]): return len(s)", "FAIL"),
            ("from __future__ import annotations\ndef strlen(s: List[str]): return len(s)", "PASS"),
            ("strlen = len\nif __name__ == '__main__': raise RuntimeError()", "FAIL"),
            ("strlen = len\ninput()", "FAIL"),
            ("def strlen(s): raise SystemExit(0)", "FAIL"),
            ("import os\ndef strlen(s): os._exit(0)", "FAIL"),
            ("def strlen(s): raise ValueError('bad')", "FAIL"),
            ("def strlen(s): return strlen(s)", "FAIL"),
            ("def strlen(s):\n print('DONE'*100000)\n return len(s)", "PASS"),
            ("import os\ndef strlen(s):\n os.write(1,b'OK\\n')\n os.write(2,b'DONE\\n')\n return len(s)", "PASS"),
        ]
        for code, verdict in cases:
            with self.subTest(code=code):
                self.assertEqual(verifier.verify("P023", code), verdict)
        for task, code in [("P999", ""), (None, ""), ([], ""), ("P023", None)]:
            self.assertEqual(verifier.verify(task, code), "FAIL")

    def test_comparisons(self):
        cases = [
            ("P023", "def strlen(s): return float(len(s))", "PASS"),
            ("P052", "def below_threshold(a,t): return int(all(x<t for x in a))", "PASS"),
            ("P009", "def rolling_max(a): return tuple(max(a[:i+1]) for i in range(len(a)))", "FAIL"),
            ("P009", "def rolling_max(a): return (max(a[:i+1]) for i in range(len(a)))", "FAIL"),
            ("P006", CORRECT["P006"] + "\nf = parse_nested_parens\ndef parse_nested_parens(s): return tuple(f(s))", "FAIL"),
            ("P022", CORRECT["P022"] + "\nf = filter_integers\ndef filter_integers(a): return tuple(f(a))", "FAIL"),
            ("P123", CORRECT["P123"] + "\nf = get_odd_collatz\ndef get_odd_collatz(n): return tuple(f(n))", "FAIL"),
            ("P112", CORRECT["P112"] + "\nf = reverse_delete\ndef reverse_delete(s,c): return list(f(s,c))", "FAIL"),
            ("P128", CORRECT["P128"] + "\nf = prod_signs\ndef prod_signs(a): return 0 if not a else f(a)", "FAIL"),
            ("P002", "def truncate_number(x): return (x-int(x))+5e-7", "PASS"),
            ("P002", "def truncate_number(x): return (x-int(x))+2e-6", "FAIL"),
            ("P002", "def truncate_number(x): return float('nan')", "FAIL"),
            ("P032", "def find_zero(xs): return float('nan')", "FAIL"),
            ("P032", "def find_zero(xs): return float('inf')", "FAIL"),
            ("P032", "def find_zero(xs): return complex(0,0)", "FAIL"),
            ("P032", "def find_zero(xs): return poly(xs, 0)", "FAIL"),
            ("P032", "def find_zero(xs): xs[:]=[0,0]; return 0", "FAIL"),
        ]
        for task, code, verdict in cases:
            with self.subTest(task=task, code=code):
                self.assertEqual(verifier.verify(task, code), verdict)

    def test_mutation_allowed(self):
        code = """
def rolling_max(a):
    for i in range(1,len(a)): a[i] = max(a[i],a[i-1])
    return a
"""
        self.assertEqual(verifier.verify("P009", code), "PASS")
        code = CORRECT["P032"] + "\nf = find_zero\ndef find_zero(xs):\n r=f(xs)\n xs.clear()\n return r\n"
        self.assertEqual(verifier.verify("P032", code), "PASS")
        code = CORRECT["P127"] + "\nf=intersection\ndef intersection(a,b):\n assert type(a) is list and type(b) is list\n return f(a,b)"
        self.assertEqual(verifier.verify("P127", code), "PASS")

    def test_reproducible_and_concurrent(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: verifier.verify("P023", CORRECT["P023"]), range(8)))
        self.assertEqual(results, ["PASS"] * 8)

    def test_timeouts(self):
        cases = ["while True: pass", "def strlen(s):\n while True: pass",
                 "import signal\ndef strlen(s):\n signal.setitimer(signal.ITIMER_REAL,0)\n while True: pass"]
        for code in cases:
            start = time.monotonic()
            with self.subTest(code=code):
                self.assertEqual(verifier.verify("P023", code), "FAIL")
                self.assertLess(time.monotonic() - start, 8)

    def test_exponential_recursion(self):
        code = "def fibfib(n): return [0,0,1][n] if n<3 else fibfib(n-1)+fibfib(n-2)+fibfib(n-3)"
        self.assertEqual(verifier.verify("P063", code), "FAIL")

    def test_fresh_per_input_deadlines(self):
        code = """
import time
time.sleep(2.1)
calls = 0
def strlen(s):
    global calls
    calls += 1
    if calls <= 2: time.sleep(2.1)
    return len(s)
"""
        self.assertEqual(verifier.verify("P023", code), "PASS")

    def test_memory_limit(self):
        code = "def strlen(s):\n a=bytearray(2**31)\n return len(s)"
        self.assertEqual(verifier.verify("P023", code), "FAIL")

    def test_descendant_cleanup(self):
        with tempfile.TemporaryDirectory(dir=os.path.dirname(__file__)) as directory:
            marker = Path(directory) / "survived.txt"
            child = "import time; from pathlib import Path; time.sleep(.5); Path(" + repr(str(marker)) + ").write_text('alive')"
            code = "import subprocess,sys\nsubprocess.Popen([sys.executable,'-c'," + repr(child) + "])\nstrlen=len"
            self.assertEqual(verifier.verify("P023", code), "PASS")
            time.sleep(.7)
            self.assertFalse(marker.exists())

    def test_collatz_recursion_default_depth(self):
        code = """
def walk(n):
    if n == 1: return [1]
    rest = walk(3*n+1 if n%2 else n//2)
    if n%2: rest.append(n)
    return rest
def get_odd_collatz(n): return sorted(walk(n))
"""
        self.assertEqual(verifier.verify("P123", code), "PASS")

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy unavailable locally")
    def test_numpy_scalars(self):
        self.assertEqual(verifier.verify("P023", "import numpy as np\ndef strlen(s): return np.int64(len(s))"), "PASS")
        self.assertEqual(verifier.verify("P052", "import numpy as np\ndef below_threshold(a,t): return np.bool_(all(x<t for x in a))"), "PASS")

    def test_oracles_and_domains(self):
        for n in range(10000):
            expected = n >= 2 and all(n % d for d in range(2, math.isqrt(n) + 1))
            self.assertEqual(verifier._prime(n), expected)
        self.assertEqual(verifier._prime_fibs()[-1], 99194853094755497)
        for args, _ in verifier._suite("P032"):
            self.assertIn(len(args[0]), range(2, 21, 2))
            self.assertTrue(all(type(x) is int and abs(x) <= 1900000000 for x in args[0]))
        self.assertEqual(max(verifier._collatz(args[0])[1] for args, _ in verifier._suite("P123")), 961)
        self.assertEqual(verifier._reference("P099", ["39456789009000000001"]), 39456789008999997440)


if __name__ == "__main__":
    unittest.main()
