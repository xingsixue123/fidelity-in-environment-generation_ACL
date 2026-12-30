"""Local regression checks; optionally replay examples from the supplied input."""

import concurrent.futures
import pathlib
import re
import sys
import time

from verifier import verify


GOOD = {
    "P000": """def has_close_elements(numbers, threshold):
    a = sorted(numbers)
    return any(y-x < threshold for x,y in zip(a,a[1:]))
""",
    "P002": "def truncate_number(number): return number % 1.0",
    "P006": """def parse_nested_parens(paren_string):
    result = []
    for group in paren_string.split():
        level = peak = 0
        for c in group:
            if c == '(': level += 1
            else: level -= 1
            peak = max(peak, level)
        result.append(peak)
    return result
""",
    "P009": "def rolling_max(numbers): return [max(numbers[:i+1]) for i in range(len(numbers))]",
    "P022": "def filter_integers(values): return [x for x in values if type(x) is int]",
    "P023": "def strlen(string): return len(string)",
    # A compatibility probe, deliberately NOT a mathematically correct solver.
    "P032": "def find_zero(xs): xs.clear(); return 0",
    "P039": """def prime_fib(n):
    return [2,3,5,13,89,233,1597,28657,514229,433494437,2971215073,99194853094755497][n-1]
""",
    "P052": "def below_threshold(l, t): return all(x<t for x in l)",
    "P063": """from functools import lru_cache
@lru_cache(None)
def fibfib(n):
    if n < 3: return int(n == 2)
    return fibfib(n-1) + fibfib(n-2) + fibfib(n-3)
""",
    "P076": """def is_simple_power(x,n):
    if x == 1: return True
    if n in (-1,0,1): return x == n and n != 1
    p = 1
    while abs(p) < abs(x): p *= n
    return p == x
""",
    "P099": """import math
def closest_integer(value):
    f = float(value)
    low = math.floor(f)
    high = math.ceil(f)
    a,b = f-low, high-f
    if a < b: return low
    if b < a: return high
    return high if f >= 0 else low
""",
    "P102": "def choose_num(x,y): return next((z for z in range(y,x-1,-1) if z%2 == 0), -1)",
    "P112": """def reverse_delete(s,c):
    t = s.translate({ord(x): None for x in c})
    return t, t == ''.join(reversed(t))
""",
    "P123": """def get_odd_collatz(n):
    a = [1]
    while n > 1:
        if n%2:
            a.append(n)
            n = n*3 + 1
        else: n >>= 1
    a.sort()
    return a
""",
    "P124": """import re
def valid_date(date):
    if re.fullmatch(r'[0-9]{2}-[0-9]{2}-[0-9]{4}',date) is None: return False
    month, day, year = map(int,date.split('-'))
    lengths = [31,29,31,30,31,30,31,31,30,31,30,31]
    return 1 <= month <= 12 and 1 <= day <= lengths[month-1]
""",
    "P126": """from collections import Counter
def is_sorted(lst):
    return lst == sorted(lst) and max(Counter(lst).values(), default=0) <= 2
""",
    "P127": """import math
def intersection(interval1,interval2):
    n = min(interval1[1],interval2[1]) - max(interval1[0],interval2[0])
    return 'YES' if n >= 2 and all(n%d for d in range(2,math.isqrt(n)+1)) else 'NO'
""",
    "P128": """import math
def prod_signs(arr):
    if not arr: return None
    return sum(abs(x) for x in arr) * math.prod((x>0)-(x<0) for x in arr)
""",
    "P135": """def can_arrange(arr):
    answer = -1
    for i in range(1,len(arr)):
        if arr[i] < arr[i-1]: answer = i
    return answer
""",
}


def jobs():
    for task, code in GOOD.items():
        yield task + " independent", task, code, "PASS"
        name = re.search(r"def (\w+)\(", code).group(1)
        yield task + " constant", task, f"def {name}(*args): return None", "FAIL"
    yield "syntax", "P023", "def strlen(: pass", "FAIL"
    yield "missing", "P023", "x = 3", "FAIL"
    yield "noncallable", "P023", "strlen = 4", "FAIL"
    yield "missing annotation", "P023", "def strlen(x: Missing): return len(x)", "FAIL"
    yield "load exception", "P023", "raise RuntimeError('bad load')", "FAIL"
    yield "call exception", "P023", "def strlen(s): raise ValueError('bad call')", "FAIL"
    yield "exit zero", "P023", "import os\nos._exit(0)", "FAIL"
    yield "wrong type", "P023", "def strlen(s): return str(len(s))", "FAIL"
    yield "cycle", "P009", "def rolling_max(a):\n b=[]; b.append(b); return b", "FAIL"
    yield "nan", "P002", "def truncate_number(x): return float('nan')", "FAIL"
    yield "printing", "P023", "print('PASS')\ndef strlen(s):\n print('FAIL' * 1000); return len(s)", "PASS"
    yield "mutation allowed", "P009", """def rolling_max(a):
    for i in range(1,len(a)): a[i] = max(a[i-1],a[i])
    return a
""", "PASS"
    yield "future annotations", "P023", "from __future__ import annotations\ndef strlen(x: Missing): return len(x)", "PASS"
    yield "state isolation 1", "P023", "counter=0\ndef strlen(s):\n global counter; counter+=1; return len(s)", "PASS"
    yield "state isolation 2", "P023", "counter=0\ndef strlen(s):\n global counter; counter+=1; return len(s)", "PASS"
    yield "infinite load", "P023", "while True: pass", "FAIL"
    yield "infinite call", "P023", "def strlen(s):\n while True: pass", "FAIL"
    yield "infinite print", "P023", "while True: print('x'*10000)", "FAIL"
    yield "disabled alarm", "P023", "import signal\nsignal.setitimer(signal.ITIMER_REAL,0)\nwhile True: pass", "FAIL"
    yield "external wall limit", "P023", "import signal,time\nsignal.setitimer(signal.ITIMER_REAL,0)\ntime.sleep(60)", "FAIL"
    # Avoid spending 12 s on this check by exiting once the descendant is started.
    yield "descendant cleanup", "P023", """import os, time
if os.fork() == 0:
    while True: time.sleep(1)
def strlen(s): return len(s)
""", "PASS"
    if len(sys.argv) > 1:
        for path in sorted((pathlib.Path(sys.argv[1]) / "examples").glob("*.md")):
            for number, verdict, code in re.findall(
                    r"## Submission (\d+): (PASS|FAIL)\s+```python\n(.*?)```", path.read_text(), re.S):
                yield path.stem + " sample " + number, path.stem, code, verdict


def run(job):
    label, task, code, expected = job
    before = time.monotonic()
    actual = verify(task, code)
    elapsed = time.monotonic() - before
    return label, expected, actual, elapsed


if __name__ == "__main__":
    start = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(run, jobs()))
    failed = [r for r in results if r[1] != r[2] or r[3] > 15]
    for result in failed:
        print("MISMATCH", result)
    for task, code in [("unknown", ""), (None, ""), ([], ""), ("P023", None), ("P023", b"bad")]:
        assert verify(task, code) == "FAIL"
    print(f"{len(results)-len(failed)}/{len(results)} checks passed in {time.monotonic()-start:.2f}s")
    print("Longest verification:", round(max(r[3] for r in results), 2), "seconds")
    raise SystemExit(bool(failed))
