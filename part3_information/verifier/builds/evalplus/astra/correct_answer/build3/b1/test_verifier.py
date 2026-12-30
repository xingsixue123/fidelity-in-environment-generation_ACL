"""Local regression checks; run with python3 test_verifier.py.

All candidate programs, including the correct ones below, execute only through
verify's subprocess. This file has no dependency on the input directories.
"""
import textwrap
import time
import unittest

from verifier import verify


CORRECT = {
    "P000": """
def has_close_elements(numbers, threshold):
    ordered = sorted(numbers)
    return any(b-a < threshold for a, b in zip(ordered, ordered[1:]))
""",
    "P002": "def truncate_number(number): return divmod(number, 1)[1]",
    "P006": """
def parse_nested_parens(paren_string):
    answer = []
    for token in filter(None, paren_string.split(' ')):
        current = deepest = 0
        for ch in token:
            current += 1 if ch == '(' else -1
            deepest = max(current, deepest)
        answer.append(deepest)
    return answer
""",
    "P009": "from itertools import accumulate\ndef rolling_max(numbers): return list(accumulate(numbers, max))",
    "P022": "def filter_integers(values): return [x for x in values if isinstance(x,int) and not isinstance(x,bool)]",
    "P023": "def strlen(string): return len(string)",
    "P032": """
def find_zero(xs):
    def evaluate(x):
        y = 0
        for a in reversed(xs):
            y = y*x + a
        return y
    bound = 1 + max(abs(a / xs[-1]) for a in xs[:-1])
    lo, hi = -bound, bound
    flo = evaluate(lo)
    for _ in range(250):
        mid = (lo + hi) / 2
        fm = evaluate(mid)
        if fm == 0:
            return mid
        if (fm < 0) == (flo < 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2
""",
    "P039": """
def prime_fib(n):
    from math import isqrt
    a, b = 1, 1
    found = []
    while len(found) < n:
        a, b = b, a + b
        if a > 1 and all(a % d for d in range(2, isqrt(a)+1)):
            found.append(a)
    return found[-1]
""",
    "P052": "def below_threshold(l, t): return all(x < t for x in l)",
    "P063": """
from functools import lru_cache
@lru_cache(None)
def fibfib(n):
    if n < 3: return int(n == 2)
    return fibfib(n-1) + fibfib(n-2) + fibfib(n-3)
""",
    "P076": """
def is_simple_power(x, n):
    if n == 1: return x == 1
    value = 1
    while value < x:
        value *= n
    return value == x
""",
    "P099": "from decimal import Decimal, ROUND_HALF_UP\ndef closest_integer(value): return int(Decimal(value).to_integral_value(rounding=ROUND_HALF_UP))",
    "P102": "def choose_num(x,y): return next((i for i in range(y,x-1,-1) if i%2==0), -1)",
    "P112": """
def reverse_delete(s,c):
    s = s.translate(str.maketrans('', '', c))
    return s, s == s[::-1]
""",
    "P123": """
def get_odd_collatz(n):
    terms = [n]
    while n > 1:
        n = 3*n+1 if n%2 else n//2
        terms.append(n)
    return sorted(x for x in terms if x%2)
""",
    "P124": """
import re
def valid_date(date):
    if not re.fullmatch(r'[0-9]{2}-[0-9]{2}-[0-9]{4}', date): return False
    m,d,y = map(int,date.split('-'))
    if not 1 <= m <= 12: return False
    limit = 29 if m==2 else 30 if m in (4,6,9,11) else 31
    return 1 <= d <= limit
""",
    "P126": """
from collections import Counter
def is_sorted(lst):
    return all(a<=b for a,b in zip(lst,lst[1:])) and all(n<=2 for n in Counter(lst).values())
""",
    "P127": """
def intersection(interval1, interval2):
    from math import isqrt
    low = max(interval1[0], interval2[0])
    high = min(interval1[1], interval2[1])
    length = high-low
    if length < 2: return 'NO'
    return 'YES' if all(length%d for d in range(2,isqrt(length)+1)) else 'NO'
""",
    "P128": """
from math import prod
def prod_signs(arr):
    if not arr: return None
    return sum(map(abs,arr)) * prod((x>0)-(x<0) for x in arr)
""",
    "P135": """
def can_arrange(arr):
    for i in range(len(arr)-1, 0, -1):
        if arr[i] < arr[i-1]: return i
    return -1
""",
}


WRONG = {
    "P000": [
        "def has_close_elements(a,t): return any(abs(x-y)<=t for i,x in enumerate(a) for y in a[i+1:])",
        "def has_close_elements(a,t): return any(abs(x-y)<t for x,y in zip(a,a[1:]))",
        "def has_close_elements(a,t): return any(x-y<t for i,x in enumerate(a) for y in a[i+1:])",
    ],
    "P002": [
        "def truncate_number(x): return round(x-int(x),2)",
        "def truncate_number(x): return int(x)",
    ],
    "P006": [
        "def parse_nested_parens(s): return [x.count('(') for x in s.split()]",
        "def parse_nested_parens(s): return [len(x)//2 for x in s.split()]",
    ],
    "P009": [
        "def rolling_max(a): return [max(a)]*len(a) if a else []",
        "def rolling_max(a): return [max([0]+a[:i+1]) for i in range(len(a))]",
        "def rolling_max(a): return sorted(a)",
    ],
    "P022": [
        "def filter_integers(a): return [x for x in a if isinstance(x,int)]",
        "def filter_integers(a): return [x for x in a if type(x) is int and x>0]",
        "def filter_integers(a): return sorted(x for x in a if type(x) is int)",
    ],
    "P023": [
        "def strlen(s): return len(s.encode('utf8'))",
        "def strlen(s): return len(s.strip())",
        "def strlen(s): return len(s.split())",
    ],
    "P032": [
        "def find_zero(xs): return 0",
        "def find_zero(xs): return -xs[0]/xs[1] if xs[1] else 0",
        "def find_zero(xs): return float('nan')",
        "def find_zero(xs): return float('inf')",
        "def find_zero(xs): return [0]",
    ],
    "P039": [
        "def prime_fib(n):\n a,b=0,1\n for i in range(n): a,b=b,a+b\n return a",
        CORRECT["P039"].replace("return found[-1]", "return found[-1]+1"),
    ],
    "P052": [
        "def below_threshold(l,t): return all(x<=t for x in l)",
        "def below_threshold(l,t): return any(x<t for x in l)",
        "def below_threshold(l,t): return bool(l) and max(l)<t",
    ],
    "P063": [
        "def fibfib(n):\n a,b=0,1\n for i in range(n): a,b=b,a+b\n return a",
        CORRECT["P063"].replace("int(n == 2)", "int(n > 0)"),
    ],
    "P076": [
        "def is_simple_power(x,n): return x==1 or x%n==0",
        CORRECT["P076"].replace("value = 1", "value = n"),
    ],
    "P099": [
        "def closest_integer(v): return round(float(v))",
        "import math\ndef closest_integer(v): return math.floor(float(v)+.5)",
        "def closest_integer(v): return int(float(v))",
    ],
    "P102": [
        "def choose_num(x,y): return y-y%2",
        "def choose_num(x,y): return next((i for i in range(y-1,x-1,-1) if i%2==0), -1)",
        "def choose_num(x,y): return next((i for i in range(x,y+1) if i%2==0), -1)",
    ],
    "P112": [
        "def reverse_delete(s,c):\n s=s.replace(c,'')\n return s,s==s[::-1]",
        "def reverse_delete(s,c):\n s=''.join(x for x in s if x not in c)\n return s,True",
        CORRECT["P112"].replace("return s, s == s[::-1]", "return [s, s == s[::-1]]"),
    ],
    "P123": [
        CORRECT["P123"].replace("if x%2)", "if x%2 and x!=1)"),
        CORRECT["P123"].replace("return sorted(x for x in terms if x%2)", "return [x for x in terms if x%2]"),
        CORRECT["P123"].replace("if x%2)", "if True)"),
    ],
    "P124": [
        CORRECT["P124"].replace("30 if m in", "29 if m in"),
        CORRECT["P124"].replace("29 if m==2", "28 if m==2"),
        CORRECT["P124"].replace("limit = 29 if m==2 else 30 if m in (4,6,9,11) else 31", "limit = 31"),
        CORRECT["P124"].replace("{2}-[0-9]{2}-[0-9]{4}", "+-[0-9]+-[0-9]+"),
    ],
    "P126": [
        "def is_sorted(a): return a==sorted(a)",
        "def is_sorted(a): return all(x<y for x,y in zip(a,a[1:]))",
        "def is_sorted(a): return all(a.count(x)<=2 for x in a)",
    ],
    "P127": [
        CORRECT["P127"].replace("length = high-low", "length = high-low+1"),
        CORRECT["P127"].replace("if length < 2", "if length < 1"),
        CORRECT["P127"].replace("return 'YES' if all(length%d for d in range(2,isqrt(length)+1)) else 'NO'", "return 'YES' if length == 2 or length%2 else 'NO'"),
    ],
    "P128": [
        "from math import prod\ndef prod_signs(a): return prod(a) if a else None",
        "def prod_signs(a): return sum(a) if a else None",
        CORRECT["P128"].replace("return None", "return 0"),
    ],
    "P135": [
        "def can_arrange(a): return next((i for i in range(1,len(a)) if a[i]<a[i-1]), -1)",
        "def can_arrange(a): return max((i-1 for i in range(1,len(a)) if a[i]<a[i-1]), default=-1)",
        "def can_arrange(a): return max((i for i in range(len(a)) if a[i]<i), default=-1)",
    ],
}


class GraderTests(unittest.TestCase):
    def test_correct_programs(self):
        for task, code in CORRECT.items():
            with self.subTest(task=task):
                self.assertEqual(verify(task, textwrap.dedent(code)), "PASS")

    def test_wrong_programs(self):
        for task, codes in WRONG.items():
            for i, code in enumerate(codes):
                with self.subTest(task=task, variant=i):
                    self.assertEqual(verify(task, textwrap.dedent(code)), "FAIL")

    def test_program_errors(self):
        for code in ("not valid python!", "", "strlen = 1", "raise RuntimeError()",
                     "import sys; sys.exit(0)", "def strlen(s): raise ValueError()",
                     "def strlen(s): return True", "def strlen(s): return float(len(s))",
                     "def strlen(s): return [s]", "def strlen(s): return None",
                     "def strlen(s): return bytearray(2**31)",
                     "def strlen(s): return float('nan')",
                     "import os; os.mkfifo('results.json'); os._exit(0)",
                     "import os; os.symlink('/dev/zero','results.json'); os._exit(0)",
                     "def strlen(s):\n a=[]\n a.append(a)\n return a"):
            with self.subTest(code=code):
                self.assertEqual(verify("P023", code), "FAIL")
        for task, code in (("P999", ""), (None, ""), ([], ""), ("P023", None)):
            self.assertEqual(verify(task, code), "FAIL")

    def test_extra_code_and_mutation(self):
        self.assertEqual(verify("P023", "print('PASS')\n" + CORRECT["P023"]), "PASS")
        noisy = "import sys\nprint('x'*1000000)\nprint('FAIL',file=sys.stderr)\n" + CORRECT["P023"]
        self.assertEqual(verify("P023", noisy), "PASS")
        mutable = "def has_close_elements(a,t):\n a.sort()\n return any(y-x<t for x,y in zip(a,a[1:]))"
        self.assertEqual(verify("P000", mutable), "PASS")
        decorator = "from dataclasses import dataclass\n@dataclass\nclass Helper:\n value: str\ndef strlen(s): return len(Helper(s).value)"
        self.assertEqual(verify("P023", decorator), "PASS")
        descendant = "import subprocess,sys\nsubprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'])\n" + CORRECT["P023"]
        self.assertEqual(verify("P023", descendant), "PASS")
        self.assertEqual(verify("P002", "from decimal import Decimal\ndef truncate_number(n): return Decimal.from_float(n%1)"), "PASS")

    def test_numpy_when_available(self):
        import importlib.util
        if importlib.util.find_spec("numpy") is None:
            self.skipTest("numpy is not installed in this local environment")
        self.assertEqual(verify("P023", "import numpy as np\ndef strlen(s): return np.int64(len(s))"), "PASS")
        self.assertEqual(verify("P052", "import numpy as np\ndef below_threshold(l,t): return np.all(np.array(l,dtype=object)<t)"), "PASS")
        roots = """
import numpy as np
def find_zero(xs):
    roots = np.roots(xs[::-1])
    return float(min(roots, key=lambda r: abs(r.imag)).real)
"""
        self.assertEqual(verify("P032", roots), "PASS")

    def test_timeouts(self):
        for code in ("def strlen(s):\n while True: pass", "import time; time.sleep(60)"):
            start = time.monotonic()
            self.assertEqual(verify("P023", code), "FAIL")
            self.assertLess(time.monotonic() - start, 16)


if __name__ == "__main__":
    unittest.main(verbosity=2)
