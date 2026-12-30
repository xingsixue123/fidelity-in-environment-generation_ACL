"""Local regression tests; run with `python3 test_verifier.py`.

All candidate programs, including these fixtures, go through verify's subprocess.
This file does not require the supplied references or any third-party package.
"""

import concurrent.futures
import time

import verifier


CORRECT = {
    "P000": """
def has_close_elements(numbers, threshold):
    return any(abs(a-b) < threshold for i,a in enumerate(numbers) for b in numbers[i+1:])
""",
    "P002": """
def truncate_number(number):
    return number % 1
""",
    "P006": """
def parse_nested_parens(paren_string):
    result = []
    for group in paren_string.split():
        depth = peak = 0
        for char in group:
            depth += 1 if char == '(' else -1
            peak = max(peak, depth)
        result.append(peak)
    return result
""",
    "P009": """
def rolling_max(numbers):
    return [max(numbers[:i+1]) for i in range(len(numbers))]
""",
    "P022": """
def filter_integers(values):
    return [v for v in values if type(v) is int]
""",
    "P023": """
def strlen(string):
    return sum(1 for _ in string)
""",
    "P032": """
def find_zero(xs):
    def evaluate(x):
        result = 0.0
        for coefficient in reversed(xs):
            result = result*x + coefficient
        return result
    low, high = -1.0, 1.0
    while evaluate(low) * evaluate(high) > 0:
        low *= 2
        high *= 2
    if evaluate(low) == 0:
        return low
    if evaluate(high) == 0:
        return high
    for _ in range(160):
        mid = (low+high)/2
        value = evaluate(mid)
        if value == 0:
            return mid
        if (evaluate(low) < 0) == (value < 0):
            low = mid
        else:
            high = mid
    return (low+high)/2
""",
    "P039": """
from math import isqrt
def prime_fib(n):
    a,b = 0,1
    while True:
        a,b = b,a+b
        if a > 1 and all(a%d for d in range(2,isqrt(a)+1)):
            n -= 1
            if not n:
                return a
""",
    "P052": """
def below_threshold(l, t):
    return all(x<t for x in l)
""",
    "P063": """
from functools import lru_cache
@lru_cache(None)
def fibfib(n):
    if n < 3:
        return [0,0,1][n]
    return fibfib(n-1) + fibfib(n-2) + fibfib(n-3)
""",
    "P076": """
def is_simple_power(x,n):
    if n == 1:
        return x == 1
    power = 1
    while power < x:
        power *= n
    return power == x
""",
    "P099": """
from decimal import Decimal, ROUND_HALF_UP
def closest_integer(value):
    return int(Decimal(value).to_integral_value(rounding=ROUND_HALF_UP))
""",
    "P102": """
def choose_num(x,y):
    for number in range(y, x-1, -1):
        if number % 2 == 0:
            return number
    return -1
""",
    "P112": """
def reverse_delete(s,c):
    kept = ''.join(char for char in s if char not in c)
    return kept, kept == kept[::-1]
""",
    "P123": """
def get_odd_collatz(n):
    odds = [1]
    while n != 1:
        if n % 2:
            odds.append(n)
            n = 3*n+1
        else:
            n //= 2
    return sorted(odds)
""",
    "P124": """
def valid_date(date):
    if len(date) != 10 or date[2] != '-' or date[5] != '-':
        return False
    if any(c not in '0123456789' for c in date[:2]+date[3:5]+date[6:]):
        return False
    month,day = int(date[:2]),int(date[3:5])
    if not 1 <= month <= 12:
        return False
    limit = 29 if month == 2 else 30 if month in (4,6,9,11) else 31
    return 1 <= day <= limit
""",
    "P126": """
def is_sorted(lst):
    if any(a>b for a,b in zip(lst,lst[1:])):
        return False
    return all(lst.count(x) <= 2 for x in set(lst))
""",
    "P127": """
def intersection(interval1,interval2):
    n = min(interval1[1],interval2[1])-max(interval1[0],interval2[0])
    if n < 2:
        return 'NO'
    divisor = 2
    while divisor*divisor <= n:
        if n % divisor == 0:
            return 'NO'
        divisor += 1
    return 'YES'
""",
    "P128": """
def prod_signs(arr):
    if not arr:
        return None
    if 0 in arr:
        return 0
    total = sum(abs(x) for x in arr)
    return -total if sum(x<0 for x in arr)%2 else total
""",
    "P135": """
def can_arrange(arr):
    for i in range(len(arr)-1,0,-1):
        if arr[i] < arr[i-1]:
            return i
    return -1
""",
}


WRONG = {
    "P000": [
        "def has_close_elements(numbers,t): return any(abs(a-b)<=t for i,a in enumerate(numbers) for b in numbers[i+1:])",
        "def has_close_elements(numbers,t): return any(abs(a-b)<t for a,b in zip(numbers,numbers[1:]))",
    ],
    "P002": [
        "def truncate_number(number): return round(number-int(number), 3)",
        "def truncate_number(number): return number-round(number)",
    ],
    "P006": [
        "def parse_nested_parens(s): return [g.count('(') for g in s.split()]",
        "def parse_nested_parens(s): return [len(g)//2 for g in s.split()]",
    ],
    "P009": [
        "def rolling_max(numbers): return sorted(numbers)",
        "def rolling_max(numbers): return [max([0]+numbers[:i+1]) for i in range(len(numbers))]",
    ],
    "P022": [
        "def filter_integers(values): return [v for v in values if type(v) in (int,float)]",
        "def filter_integers(values): return sorted(set(v for v in values if type(v) is int))",
    ],
    "P023": [
        "def strlen(string): return len(string.encode('utf-8'))",
        "def strlen(string): return len(string.strip())",
    ],
    "P032": [
        "def find_zero(xs): return 0",
        "def find_zero(xs): return -xs[0]/xs[-1]",
        "def find_zero(xs): return float('nan')",
        "def find_zero(xs): return float('inf')",
    ],
    "P039": [
        "def prime_fib(n):\n a,b=1,1\n for _ in range(n): a,b=b,a+b\n return a",
        "def prime_fib(n): return [2,3,5,13,89][(n-1)%5]",
    ],
    "P052": [
        "def below_threshold(l,t): return all(x<=t for x in l)",
        "def below_threshold(l,t): return any(x<t for x in l)",
    ],
    "P063": [
        "def fibfib(n):\n a,b=0,1\n for _ in range(n): a,b=b,a+b\n return a",
        "def fibfib(n):\n a,b,c=0,1,1\n for _ in range(n): a,b,c=b,c,a+b+c\n return a",
    ],
    "P076": [
        "def is_simple_power(x,n): return x==1 or x%n==0",
        "import math\ndef is_simple_power(x,n): return x==1 if n==1 else abs(math.log(x,n)-round(math.log(x,n)))<1e-8",
    ],
    "P099": [
        "def closest_integer(value): return round(float(value))",
        "import math\ndef closest_integer(value): return math.floor(float(value)+0.5)",
    ],
    "P102": [
        "def choose_num(x,y): return y-y%2",
        "def choose_num(x,y): return max((n for n in range(x,y) if n%2==0),default=-1)",
    ],
    "P112": [
        "def reverse_delete(s,c):\n s=s.replace(c,'')\n return s,s==s[::-1]",
        "def reverse_delete(s,c):\n for ch in c: s=s.replace(ch,'',1)\n return s,s==s[::-1]",
    ],
    "P123": [
        CORRECT["P123"].replace("return sorted(odds)", "return odds"),
        CORRECT["P123"].replace("odds = [1]", "odds = []"),
    ],
    "P124": [
        "from datetime import datetime\ndef valid_date(date):\n try: datetime.strptime(date,'%m-%d-%Y'); return True\n except ValueError: return False",
        CORRECT["P124"].replace("30 if month in (4,6,9,11)", "29 if month in (4,6,9,11)"),
        CORRECT["P124"].replace("29 if month == 2", "28 if month == 2"),
    ],
    "P126": [
        "def is_sorted(lst): return lst==sorted(lst)",
        "def is_sorted(lst): return all(a<b for a,b in zip(lst,lst[1:]))",
    ],
    "P127": [
        CORRECT["P127"].replace("-max(interval1[0],interval2[0])", "-max(interval1[0],interval2[0])+1"),
        CORRECT["P127"].replace("divisor*divisor <= n", "divisor*divisor < n"),
    ],
    "P128": [
        "def prod_signs(arr): return sum(arr) if arr else None",
        "import math\ndef prod_signs(arr): return math.prod(arr) if arr else None",
    ],
    "P135": [
        "def can_arrange(arr): return next((i for i in range(1,len(arr)) if arr[i]<arr[i-1]),-1)",
        "def can_arrange(arr): return max((i-1 for i in range(1,len(arr)) if arr[i]<arr[i-1]),default=-1)",
    ],
}


def main():
    count = 0

    def check(task, source, expected, label):
        nonlocal count
        actual = verifier.verify(task, source)
        assert actual == expected, (task, label, expected, actual)
        count += 1

    for task, source in CORRECT.items():
        check(task, source, "PASS", "independent correct implementation")
        for i, mutant in enumerate(WRONG[task]):
            check(task, mutant, "FAIL", f"mutant {i}")

    check("P022", CORRECT["P022"].replace("type(v) is int", "isinstance(v,int)"),
          "PASS", "alternate boolean interpretation")
    check("P000", CORRECT["P000"].replace(
        "    return any", "    numbers.sort()\n    return any"), "PASS", "input mutation")
    check("P032", CORRECT["P032"].replace(
        "def find_zero(xs):", "def find_zero(xs):\n    coefficients=xs[:]\n    xs.clear()\n    xs=coefficients"),
          "PASS", "root finder may mutate its input")
    check("P032", CORRECT["P032"].replace(
        "def find_zero(xs):", "def find_zero(xs):\n    if xs == [-6,11,-6,1]: return 3.0"),
          "PASS", "a different valid root")
    check("P023", "import sys\nprint('PASS'*10000)\nprint('noise',file=sys.stderr)\n" + CORRECT["P023"],
          "PASS", "printing does not affect protocol")
    check("P023", """
from __future__ import annotations
from dataclasses import dataclass
@dataclass
class Text:
    value: str
def strlen(string):
    return len(Text(string).value)
""", "PASS", "helper classes and module registration")
    check("P032", "from decimal import Decimal\n" + CORRECT["P032"].replace(
        "return (low+high)/2", "return Decimal((low+high)/2)"),
          "PASS", "finite real numeric scalar")

    for source in ("", "this is not valid python!", "def unrelated(): return 1",
                   "strlen = 2", "raise RuntimeError('failure')", "raise SystemExit(0)",
                   "import os\nos._exit(0)", "def strlen(s): raise ValueError()",
                   "def strlen(s): return True", "def strlen(s): return str(len(s))",
                   "def strlen(s): return [0]*100001", "def strlen(s): return iter(s)",
                   "def strlen(s):\n a=[]\n a.append(a)\n return a"):
        check("P023", source, "FAIL", "invalid program or result")
    for task, source in (("P999", CORRECT["P023"]), ([], ""), (None, ""),
                         ("P023", None), ("P023", "#" * 1_000_001), ("P023", "\ud800")):
        check(task, source, "FAIL", "invalid API arguments")
    check("P009", "def rolling_max(xs): return tuple(max(xs[:i+1]) for i in range(len(xs)))",
          "FAIL", "list result required")
    check("P112", CORRECT["P112"].replace("return kept, kept == kept[::-1]", "return [kept, kept == kept[::-1]]"),
          "FAIL", "tuple result required")

    # Both timeout paths use the actual production limits, and run concurrently.
    started = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(verifier.verify, "P023", source) for source in (
            "import time\ntime.sleep(60)\ndef strlen(s): return len(s)",
            "def strlen(s):\n while True: pass",
        )]
        for future in futures:
            assert future.result(timeout=15) == "FAIL"
            count += 1
    assert time.monotonic() - started < 15, "timeouts exceeded documented budget"
    check("P023", CORRECT["P023"], "PASS", "recovery after failures and timeouts")
    total_cases = sum(len(verifier._suite(task)[0]) for task in verifier._FUNCTIONS)
    print(f"Passed {count} verifier regression checks across {total_cases} grading cases.")


if __name__ == "__main__":
    main()
