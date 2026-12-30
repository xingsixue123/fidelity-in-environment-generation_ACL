"""Offline regression checks: python3 -m unittest -v test_verifier.

These programs are authored from the statements; no external files are needed.
"""

import time
import unittest

from verifier import verify


CORRECT = {
    "P000": """
def has_close_elements(numbers, threshold):
    ordered = sorted(numbers)
    return any(b - a < threshold for a, b in zip(ordered, ordered[1:]))
""",
    "P002": """
import math
def truncate_number(number):
    return math.modf(number)[0]
""",
    "P006": """
def parse_nested_parens(paren_string):
    result = []
    for group in paren_string.split():
        depth = maximum = 0
        for c in group:
            depth += {'(': 1, ')': -1}[c]
            maximum = max(maximum, depth)
        result.append(maximum)
    return result
""",
    "P009": """
from itertools import accumulate
def rolling_max(numbers):
    return list(accumulate(numbers, max))
""",
    "P022": """
def filter_integers(values):
    return [v for v in values if type(v) is int]
""",
    "P023": """
def strlen(string):
    return len(string)
""",
    "P032": """
def find_zero(xs):
    def f(x):
        value = 0
        for c in reversed(xs):
            value = value * x + c
        return value
    if f(0) == 0:
        return 0
    radius = 1.
    while (f(-radius) > 0) == (f(radius) > 0):
        radius *= 2
    left, right = -radius, radius
    sign = f(left) > 0
    for _ in range(180):
        middle = (left + right) / 2
        value = f(middle)
        if value == 0:
            return middle
        if (value > 0) == sign:
            left = middle
        else:
            right = middle
    return (left + right) / 2
""",
    "P039": """
from math import isqrt
def prime_fib(n):
    a, b = 0, 1
    while n:
        a, b = b, a + b
        if a >= 2 and all(a % k for k in range(2, isqrt(a) + 1)):
            n -= 1
    return a
""",
    "P052": """
def below_threshold(l, t):
    return all(x < t for x in l)
""",
    "P063": """
def fibfib(n):
    a, b, c = 0, 0, 1
    for _ in range(n):
        a, b, c = b, c, a + b + c
    return a
""",
    "P076": """
def is_simple_power(x, n):
    if n == 1:
        return x == 1
    while x > 1 and x % n == 0:
        x //= n
    return x == 1
""",
    "P099": """
import math
def closest_integer(value):
    x = float(value)
    return math.floor(x + .5) if x >= 0 else math.ceil(x - .5)
""",
    "P102": """
def choose_num(x, y):
    candidate = y - y % 2
    return candidate if candidate >= x else -1
""",
    "P112": """
def reverse_delete(s, c):
    for char in c:
        s = s.replace(char, '')
    return s, s == s[::-1]
""",
    "P123": """
def get_odd_collatz(n):
    result = {1}
    while n != 1:
        if n & 1:
            result.add(n)
            n = 3*n + 1
        else:
            n //= 2
    return sorted(result)
""",
    "P124": """
import re
def valid_date(date):
    if re.fullmatch(r'[0-9]{2}-[0-9]{2}-[0-9]{4}', date) is None:
        return False
    month, day, year = map(int, date.split('-'))
    days = {1:31, 2:29, 3:31, 4:30, 5:31, 6:30,
            7:31, 8:31, 9:30, 10:31, 11:30, 12:31}
    return month in days and 1 <= day <= days[month]
""",
    "P126": """
from collections import Counter
def is_sorted(lst):
    return all(a <= b for a, b in zip(lst, lst[1:])) and all(n <= 2 for n in Counter(lst).values())
""",
    "P127": """
from math import isqrt
def intersection(interval1, interval2):
    start = max(interval1[0], interval2[0])
    end = min(interval1[1], interval2[1])
    n = end - start
    return 'YES' if n >= 2 and all(n % d for d in range(2, isqrt(n) + 1)) else 'NO'
""",
    "P128": """
def prod_signs(arr):
    if not arr:
        return None
    sign = 1
    for x in arr:
        sign *= (x > 0) - (x < 0)
    return sign * sum(abs(x) for x in arr)
""",
    "P135": """
def can_arrange(arr):
    for i in range(len(arr) - 1, 0, -1):
        if arr[i] < arr[i-1]:
            return i
    return -1
""",
}


# Each mutant represents a distinct boundary, interpretation, or algorithm bug.
WRONG = [
    ("P000", "def has_close_elements(a,t): return any(abs(x-y)<=t for i,x in enumerate(a) for y in a[i+1:])"),
    ("P000", "def has_close_elements(a,t): return any(abs(x-y)<t for x,y in zip(a,a[1:]))"),
    ("P000", "def has_close_elements(a,t): return any(abs(x-y)<t for x in a for y in a)"),
    ("P002", "def truncate_number(x): return round(x % 1, 2)"),
    ("P002", "def truncate_number(x): return x - round(x)"),
    ("P006", "def parse_nested_parens(s): return [g.count('(') for g in s.split()]"),
    ("P006", "def parse_nested_parens(s): return [g.find(')') for g in s.split()]"),
    ("P009", "def rolling_max(a): return sorted(a)"),
    ("P009", "def rolling_max(a): return [max([0]+a[:i+1]) for i in range(len(a))]"),
    ("P022", "def filter_integers(a): return [x for x in a if isinstance(x,int)]"),
    ("P022", "def filter_integers(a): return [x for x in a if type(x) in (int,float)]"),
    ("P023", "def strlen(s): return len(s.strip())"),
    ("P023", "def strlen(s): return len(s.encode('utf8'))"),
    ("P032", "def find_zero(xs): return 0"),
    ("P032", "def find_zero(xs): return -xs[0]/xs[-1]"),
    ("P032", "def find_zero(xs): return float('nan')"),
    ("P032", "def find_zero(xs): return float('inf')"),
    ("P039", "def prime_fib(n): return [2,3,5,13,89][n-1]"),
    ("P039", "def prime_fib(n):\n a,b=1,1\n for _ in range(n): a,b=b,a+b\n return b"),
    ("P052", "def below_threshold(l,t): return all(x<=t for x in l)"),
    ("P052", "def below_threshold(l,t): return any(x<t for x in l)"),
    ("P063", "def fibfib(n):\n a,b=0,1\n for _ in range(n): a,b=b,a+b\n return a"),
    ("P063", "def fibfib(n):\n a,b,c=0,1,1\n for _ in range(n): a,b,c=b,c,a+b+c\n return a"),
    ("P076", "def is_simple_power(x,n): return x==1 or x%n==0"),
    ("P076", "import math\ndef is_simple_power(x,n): return x==1 if n==1 else abs(math.log(x,n)-round(math.log(x,n)))<1e-8"),
    ("P099", "def closest_integer(s): return round(float(s))"),
    ("P099", "import math\ndef closest_integer(s): return math.floor(float(s)+.5)"),
    ("P102", "def choose_num(x,y): return y-y%2 if x<y else -1"),
    ("P102", "def choose_num(x,y): return y-y%2"),
    ("P112", "def reverse_delete(s,c):\n r=s.replace(c,'')\n return r,r==r[::-1]"),
    ("P112", "def reverse_delete(s,c):\n r=''.join(x for x in s if x not in c)\n return r,s==s[::-1]"),
    ("P123", CORRECT["P123"].replace("result = {1}", "result = set()")),
    ("P123", CORRECT["P123"].replace("return sorted(result)", "return sorted(result, reverse=True)")),
    ("P124", "from datetime import datetime\ndef valid_date(d):\n try: datetime.strptime(d,'%m-%d-%Y'); return True\n except ValueError: return False"),
    ("P124", CORRECT["P124"].replace("4:30", "4:29")),
    ("P124", "def valid_date(d):\n try:\n  m,day,y=map(int,d.split('-'))\n  return 1<=m<=12 and 1<=day<=31\n except: return False"),
    ("P126", "def is_sorted(a): return a==sorted(a)"),
    ("P126", "def is_sorted(a): return all(x<y for x,y in zip(a,a[1:]))"),
    ("P127", CORRECT["P127"].replace("n = end - start", "n = end - start + 1")),
    ("P127", "def intersection(a,b):\n n=min(a[1],b[1])-max(a[0],b[0])\n return 'YES' if n>1 and (n==2 or n%2) else 'NO'"),
    ("P128", "def prod_signs(a): return sum(a) if a else None"),
    ("P128", "def prod_signs(a): return None if not a else sum(map(abs,a))*(-1 if any(x<0 for x in a) else 1)"),
    ("P135", "def can_arrange(a): return next((i for i in range(1,len(a)) if a[i]<a[i-1]),-1)"),
    ("P135", "def can_arrange(a): return max((i-1 for i in range(1,len(a)) if a[i]<a[i-1]),default=-1)"),
]


class VerifierTests(unittest.TestCase):
    def test_correct_programs(self):
        for task, code in CORRECT.items():
            with self.subTest(task=task):
                self.assertEqual(verify(task, code), "PASS")

    def test_targeted_mutants(self):
        for i, (task, code) in enumerate(WRONG):
            with self.subTest(task=task, mutant=i):
                self.assertEqual(verify(task, code), "FAIL")

    def test_alternative_root_and_input_mutation(self):
        code = CORRECT["P032"].replace("def find_zero(xs):", "def find_zero(xs):\n    if xs == [-6, 11, -6, 1]: return 3.0")
        self.assertEqual(verify("P032", code), "PASS")
        code = CORRECT["P009"].replace("return list(accumulate(numbers, max))", "numbers[:] = accumulate(numbers, max)\n    return numbers")
        self.assertEqual(verify("P009", code), "PASS")

    def test_contract_failures(self):
        for code in ("", "this is invalid python", "def wrong(s): return len(s)",
                     "def strlen(s): raise ValueError('bad')", "raise SystemExit(0)",
                     "import os; os._exit(0)", "def strlen(s): return True",
                     "def strlen(s): return '3'", "strlen = 5",
                     "def strlen(s): return [1] * 10001"):
            with self.subTest(code=code):
                self.assertEqual(verify("P023", code), "FAIL")
        self.assertEqual(verify("unknown", CORRECT["P023"]), "FAIL")
        self.assertEqual(verify([], ""), "FAIL")
        self.assertEqual(verify("P023", None), "FAIL")
        self.assertEqual(verify("P112", CORRECT["P112"].replace("return s, s == s[::-1]", "return [s, s == s[::-1]]")), "FAIL")

    def test_output_isolation_and_repeated_calls(self):
        code = "import os, sys\nprint('PASS')\nos.write(1,b'COMPLETE\\n')\n" + CORRECT["P023"].replace("return len(string)", "print('x' * 10000)\n    print('noise', file=sys.stderr)\n    return len(string)")
        for _ in range(2):
            self.assertEqual(verify("P023", code), "PASS")
        self.assertEqual(verify("P023", "print('PASS'); raise SystemExit(0)"), "FAIL")

    def test_timeouts(self):
        for code in ("while True: pass", "import time\ndef strlen(s): time.sleep(100)"):
            start = time.monotonic()
            self.assertEqual(verify("P023", code), "FAIL")
            self.assertLess(time.monotonic() - start, 15)
        self.assertEqual(verify("P023", CORRECT["P023"]), "PASS")


if __name__ == "__main__":
    unittest.main()
