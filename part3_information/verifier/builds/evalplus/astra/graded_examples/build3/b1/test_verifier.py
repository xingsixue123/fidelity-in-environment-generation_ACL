"""Local regression checks; usage: python3 test_verifier.py MATERIAL_DIRECTORY."""

import concurrent.futures
import math
import pathlib
import re
import sys
import time

from verifier import FUNCTIONS, _cases, _prime, verify


CORRECT = {
    "P000": """
def has_close_elements(numbers, threshold):
    a = sorted(numbers)
    return any(y-x < threshold for x,y in zip(a,a[1:]))
""",
    "P002": "def truncate_number(number): return number % 1.0",
    "P006": """
def parse_nested_parens(paren_string):
    result = []
    for group in paren_string.split():
        depth = best = 0
        for c in group:
            depth += 1 if c == '(' else -1
            best = max(best, depth)
        result.append(best)
    return result
""",
    "P009": "def rolling_max(numbers): return [max(numbers[:i+1]) for i in range(len(numbers))]",
    "P022": "def filter_integers(values): return [x for x in values if type(x) is int]",
    "P023": "def strlen(string): return len(string)",
    # Scaling the coefficients in place preserves roots and makes the absolute
    # residual meaningful even for the badly conditioned supplied polynomials.
    "P032": """
def find_zero(xs):
    scale = max(map(abs, xs))
    xs[:] = [c / scale for c in xs]
    def p(x):
        y = 0.
        for c in reversed(xs): y = y*x + c
        return y
    lo, hi = -1., 1.
    while p(lo)*p(hi) > 0:
        lo *= 2
        hi *= 2
    for _ in range(180):
        mid = (lo+hi)/2
        if p(mid) == 0: return mid
        if p(lo)*p(mid) <= 0: hi = mid
        else: lo = mid
    return (lo+hi)/2
""",
    "P039": """
def prime_fib(n):
    def prime(x):
        if x < 2: return False
        if x in (2, 3): return True
        if x % 2 == 0: return False
        d, s = x-1, 0
        while d % 2 == 0: d //= 2; s += 1
        for base in (2, 325, 9375, 28178, 450775, 9780504, 1795265022):
            if base % x == 0: continue
            v = pow(base,d,x)
            if v in (1,x-1): continue
            for _ in range(s-1):
                v = v*v % x
                if v == x-1: break
            else: return False
        return True
    a,b = 0,1
    while n:
        a,b = b,a+b
        if prime(a): n -= 1
    return a
""",
    "P052": "def below_threshold(l,t): return not any(x>=t for x in l)",
    "P063": """
def fibfib(n):
    a,b,c = 0,0,1
    for _ in range(n): a,b,c = b,c,a+b+c
    return a
""",
    "P076": """
def is_simple_power(x,n):
    if n in (0,1,-1): return x in {1,n}
    p = 1
    while abs(p) < abs(x): p *= n
    return p == x
""",
    "P099": """
import math
def closest_integer(value):
    x = float(value)
    a,b = math.floor(x), math.ceil(x)
    if x-a < b-x: return a
    if x-a > b-x: return b
    return b if x>=0 else a
""",
    "P102": """
def choose_num(x,y):
    if y % 2: y -= 1
    return y if y>=x else -1
""",
    "P112": """
def reverse_delete(s,c):
    s = s.translate({ord(ch): None for ch in c})
    return s, s==s[::-1]
""",
    "P123": """
def get_odd_collatz(n):
    result = [1]
    while n>1:
        if n%2:
            result.append(n)
            n=3*n+1
        else: n//=2
    result.sort()
    return result
""",
    "P124": """
import re
def valid_date(date):
    if not re.fullmatch(r'[0-9]{2}-[0-9]{2}-[0-9]{4}',date): return False
    m,d,y=map(int,date.split('-'))
    if not 1<=m<=12: return False
    return 1<=d<=[31,29,31,30,31,30,31,31,30,31,30,31][m-1]
""",
    "P126": """
def is_sorted(lst):
    return all(a<=b for a,b in zip(lst,lst[1:])) and all(lst[i]!=lst[i+2] for i in range(len(lst)-2))
""",
    "P127": """
from math import isqrt
def intersection(a,b):
    n=min(a[1],b[1])-max(a[0],b[0])
    return 'YES' if n>=2 and all(n%d for d in range(2,isqrt(n)+1)) else 'NO'
""",
    "P128": """
from math import prod
def prod_signs(arr):
    if not arr: return None
    return sum(abs(x) for x in arr)*prod((x>0)-(x<0) for x in arr)
""",
    "P135": """
def can_arrange(arr):
    answer=-1
    for i,(x,y) in enumerate(zip(arr,arr[1:]),1):
        if x>y: answer=i
    return answer
""",
}


WRONG = {
    "P000": "def has_close_elements(a,t): return len(set(a)) != len(a)",
    "P002": "def truncate_number(x): return round(x-int(x),2)",
    "P006": "def parse_nested_parens(s): return [x.count('(') for x in s.split()]",
    "P009": "def rolling_max(a): return sorted(a)",
    "P022": "def filter_integers(a): return [int(x) for x in a if isinstance(x,(int,float))]",
    "P023": "def strlen(s): return len(s.encode('utf8'))",
    "P032": "def find_zero(xs): return 0.0",
    "P039": "def prime_fib(n): return [2,3,5,13,89][n-1]",
    "P052": "def below_threshold(a,t): return all(x<=t for x in a)",
    "P063": "def fibfib(n): return n",
    "P076": "def is_simple_power(x,n): return x==1 or (n!=0 and x%n==0)",
    "P099": "def closest_integer(value): return round(float(value))",
    "P102": "def choose_num(x,y): return x+x%2 if x+x%2<=y else -1",
    "P112": "def reverse_delete(s,c): return s.replace(c,''),False",
    "P123": "def get_odd_collatz(n): return [1]",
    "P124": """
from datetime import datetime
def valid_date(date):
    try: datetime.strptime(date,'%m-%d-%Y'); return True
    except ValueError: return False
""",
    "P126": "def is_sorted(lst): return lst==sorted(lst)",
    "P127": "def intersection(a,b): return 'YES' if min(a[1],b[1])-max(a[0],b[0])+1 in (2,3,5,7) else 'NO'",
    "P128": "def prod_signs(arr): return sum(arr) if arr else None",
    "P135": "def can_arrange(arr): return next((i for i in range(1,len(arr)) if arr[i]<arr[i-1]),-1)",
}


def main():
    checks = []
    if len(sys.argv) > 1:
        root = pathlib.Path(sys.argv[1])
        for task in FUNCTIONS:
            content = (root / "examples" / (task + ".md")).read_text()
            examples = re.findall(r"## Submission (\d+): (PASS|FAIL)\s+```python\n(.*?)\n```", content, re.S)
            assert len(examples) == 3, task
            for index, expected, code in examples:
                checks.append((task + " example " + index, task, code, expected))
    for task, code in CORRECT.items():
        checks.append((task + " independent correct", task, code, "PASS"))
    for task, code in WRONG.items():
        checks.append((task + " independent wrong", task, code, "FAIL"))
    checks += [
        ("syntax", "P023", "def strlen(:", "FAIL"),
        ("missing function", "P023", "x=3", "FAIL"),
        ("missing annotation import", "P006", "def parse_nested_parens(s)->List[int]: return []", "FAIL"),
        ("top-level exception", "P023", "raise RuntimeError('boom')", "FAIL"),
        ("call exception", "P023", "def strlen(s): raise ValueError('boom')", "FAIL"),
        ("SystemExit", "P023", "raise SystemExit(0)", "FAIL"),
        ("early exit", "P023", "import os\nos._exit(0)", "FAIL"),
        ("import hang", "P023", "while True: pass", "FAIL"),
        ("call hang", "P023", "def strlen(s):\n while True: pass", "FAIL"),
        ("output is ignored", "P023", "print('PASS'*100000)\ndef strlen(s):\n print('FAIL'*1000)\n return len(s)", "PASS"),
        ("stdout cannot forge result", "P023", "print('PASS')\ndef strlen(s): return 12", "FAIL"),
        ("dataclass module", "P023", "from dataclasses import dataclass\n@dataclass\nclass A: x:int\ndef strlen(s): return A(len(s)).x", "PASS"),
        ("future annotations", "P023", "from __future__ import annotations\ndef strlen(s: Missing): return len(s)", "PASS"),
        ("source encoding cookie", "P023", "# coding: latin-1\ndef strlen(s):\n assert len('é')==1\n return len(s)", "PASS"),
        ("mutation isolation", "P009", "def rolling_max(a):\n out=[]\n while a:\n  x=a.pop(0)\n  out.append(max(out[-1],x) if out else x)\n return out", "PASS"),
        ("memory limit", "P023", "x=bytearray(3*1024**3)\ndef strlen(s): return len(s)", "FAIL"),
        ("file size limit", "P023", "with open('large','wb') as f: f.write(b'x'*(2*1024**2))\ndef strlen(s): return len(s)", "FAIL"),
        ("parent deadline", "P023", "import signal,time\nsignal.signal(signal.SIGALRM,signal.SIG_IGN)\nwhile True: time.sleep(1)", "FAIL"),
    ]
    started = time.monotonic()

    def run(check):
        name, task, code, expected = check
        before = time.monotonic()
        result = verify(task, code)
        return name, result, expected, time.monotonic() - before

    failures = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for name, actual, expected, elapsed in pool.map(run, checks):
            ok = actual == expected
            print('%s %s: %s (%.2fs)' % ('OK' if ok else 'MISMATCH', name, actual, elapsed), flush=True)
            if not ok:
                failures.append(name)
            if name == "parent deadline":
                assert 19 <= elapsed < 25, elapsed
    for task, code in [("unknown", ""), (None, ""), ([], ""), ("P023", None), ("P023", "\ud800")]:
        assert verify(task, code) == "FAIL"
    # Cross-check the arithmetic oracle independently over an exhaustive range.
    for n in range(10000):
        simple = n >= 2 and all(n % d for d in range(2, math.isqrt(n) + 1))
        assert _prime(n) == simple, n
    for task in FUNCTIONS:
        print('%s: %d cases' % (task, len(_cases(task))))
    print('%d/%d submission checks matched in %.2fs' % (len(checks)-len(failures), len(checks), time.monotonic()-started))
    if failures:
        raise SystemExit('Mismatches: ' + ', '.join(failures))


if __name__ == "__main__":
    main()
