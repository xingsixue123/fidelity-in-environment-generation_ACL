"""Local regression checks; run with python3 test_verifier.py [--slow].

Optionally supply --examples PATH to check all sixty supplied submissions.
This file is not needed by verifier.py at grading time.
"""

import argparse
import ast
import itertools
from pathlib import Path
import random
import re
import subprocess
import sys
import time

import verifier


CORRECT = {
    "P001": """
def separate_paren_groups(s):
    result, current, depth = [], '', 0
    for c in s.replace(' ', ''):
        current += c
        depth += 1 if c == '(' else -1
        if not depth:
            result.append(current)
            current = ''
    return result
""",
    "P003": """
def below_zero(operations):
    balance = 0
    for value in operations:
        balance += value
        if balance < 0:
            return True
    return False
""",
    "P021": """
def rescale_to_unit(numbers):
    low, high = min(numbers), max(numbers)
    return [(v-low)/(high-low) for v in numbers]
""",
    "P044": """
def change_base(x, base):
    if x < base:
        return str(x)
    return change_base(x//base, base) + str(x%base)
""",
    "P045": "def triangle_area(a, h): return (a / 2) * h\n",
    "P049": """
def modp(n, p):
    result = 1 % p
    for i in range(n):
        result = result * 2 % p
    return result
""",
    "P051": """
def remove_vowels(text):
    for v in 'aeiouAEIOU':
        text = text.replace(v, '')
    return text
""",
    "P068": """
def pluck(arr):
    evens = [x for x in arr if x % 2 == 0]
    if not evens: return []
    v = min(evens)
    return [v, arr.index(v)]
""",
    "P079": "def decimal_to_binary(decimal): return 'db' + bin(decimal)[2:] + 'db'\n",
    "P087": """
def get_row(lst, x):
    return [(i,j) for i,row in enumerate(lst)
            for j in range(len(row)-1,-1,-1) if row[j] == x]
""",
    "P091": """
def is_bored(S):
    for delimiter in '?!': S = S.replace(delimiter, '.')
    return sum(s.strip().startswith('I ') for s in S.split('.'))
""",
    "P097": "def multiply(a,b): return int(str(a)[-1]) * int(str(b)[-1])\n",
    "P108": """
def count_nums(arr):
    count = 0
    for value in arr:
        digits = str(abs(value))
        score = (-1 if value < 0 else 1) * int(digits[0])
        score += sum(map(int, digits[1:]))
        count += score > 0
    return count
""",
    "P117": """
def select_words(s,n):
    return [w for w in s.split() if sum(c.lower() not in 'aeiou' for c in w) == n]
""",
    "P122": "def add_elements(arr,k): return sum(v for v in arr[:k] if len(str(abs(v)))<=2)\n",
    "P129": """
def minPath(grid,k):
    n = len(grid)
    r,c = next((r,c) for r in range(n) for c in range(n) if grid[r][c]==1)
    out = []
    for step in range(k):
        out.append(grid[r][c])
        _,r,c = min((grid[i][j],i,j) for i,j in
                    ((r-1,c),(r+1,c),(r,c-1),(r,c+1)) if 0<=i<n and 0<=j<n)
    return out
""",
    "P140": """
import re
def fix_spaces(text):
    return re.sub(r' {3,}', '-', text).replace(' ', '_')
""",
    "P142": """
def sum_squares(lst):
    for i in range(len(lst)):
        if i % 3 == 0: lst[i] **= 2
        elif i % 4 == 0: lst[i] **= 3
    return sum(lst)
""",
    "P148": """
def bf(planet1,planet2):
    planets = 'Mercury Venus Earth Mars Jupiter Saturn Uranus Neptune'.split()
    try: a,b = sorted([planets.index(planet1),planets.index(planet2)])
    except ValueError: return ()
    return tuple(planets[a+1:b])
""",
    "P150": """
def x_or_y(n,x,y):
    if n < 2: return y
    d = 2
    while d*d <= n:
        if n%d == 0: return y
        d += 1
    return x
""",
}


# These are independent mistakes beyond merely returning a fixed answer.
WRONG = {
    "P001": "def separate_paren_groups(s): return s.split()\n",
    "P003": "def below_zero(xs): return sum(xs)<0\n",
    "P021": "def rescale_to_unit(xs): return [(x-min(xs))/max(xs) for x in xs]\n",
    "P044": "def change_base(x,base): return str(x)\n",
    "P045": "def triangle_area(a,h): return a*h//2\n",
    "P049": "def modp(n,p): return (2*n)%p\n",
    "P051": "def remove_vowels(s): return ''.join(c for c in s if c not in 'aeiou')\n",
    "P068": """
def pluck(arr):
    evens = [(v,-i) for i,v in enumerate(arr) if v%2==0]
    if not evens: return []
    v,i = min(evens)
    return [v,-i]
""",
    "P079": "def decimal_to_binary(n): return 'db' + format(n, '08b') + 'db'\n",
    "P087": "def get_row(rows,x): return [(i,j) for i,row in enumerate(rows) for j,v in enumerate(row) if v==x]\n",
    "P091": "import re\ndef is_bored(s): return sum(x.strip().startswith('I') for x in re.split('[.!?]',s))\n",
    "P097": "def multiply(a,b): return abs(a*b)%10\n",
    "P108": "def count_nums(arr): return sum(x>0 for x in arr)\n",
    "P117": "def select_words(s,n): return [w for w in s.split(' ') if sum(c.lower() not in 'aeiou' for c in w)==n]\n",
    "P122": "def add_elements(arr,k): return sum(x for x in arr[:k] if len(str(x))<=2)\n",
    "P129": "def minPath(grid,k): return [1 if i%2==0 else 2 for i in range(k)]\n",
    "P140": "def fix_spaces(s): return s.replace('   ','-').replace(' ','_')\n",
    "P142": "def sum_squares(xs): return sum(x**3 if i%4==0 else x**2 if i%3==0 else x for i,x in enumerate(xs))\n",
    "P148": "def bf(a,b): return ()\n",
    "P150": "def x_or_y(n,x,y): return x if n>1 and all(n%d for d in range(2,int(n**0.5))) else y\n",
}


def check_verdict(task, code, expected):
    start = time.monotonic()
    actual = verifier.verify(task, code)
    elapsed = time.monotonic() - start
    assert actual == expected, (task, expected, actual, code)
    assert elapsed < 15, (task, 'exceeded timing budget', elapsed)


def check_oracles():
    # Enumerate actual paths, without using the alternating-path shortcut.
    def brute_path(grid, k):
        n = len(grid)

        def walk(r, c, prefix):
            prefix = prefix + [grid[r][c]]
            if len(prefix) == k:
                yield prefix
                return
            for i, j in ((r-1, c), (r+1, c), (r, c-1), (r, c+1)):
                if 0 <= i < n and 0 <= j < n:
                    yield from walk(i, j, prefix)

        return min(p for r in range(n) for c in range(n) for p in walk(r, c, []))

    for perm in itertools.permutations(range(1, 5)):
        grid = [list(perm[:2]), list(perm[2:])]
        for k in range(1, 7):
            assert verifier._oracle('P129', grid, k) == brute_path(grid, k)
    rng = random.Random(100)
    for _ in range(30):
        values = list(range(1, 10))
        rng.shuffle(values)
        grid = [values[i:i+3] for i in range(0, 9, 3)]
        assert verifier._oracle('P129', grid, 6) == brute_path(grid, 6)

    # A sieve supplies an independent primality oracle for every tested n.
    maximum = max(args[0] for args, _ in verifier._cases('P150'))
    sieve = bytearray(b'\x01') * (maximum + 1)
    sieve[:2] = b'\x00\x00'
    for d in range(2, int(maximum**0.5) + 1):
        if sieve[d]:
            sieve[d*d::d] = b'\x00' * ((maximum-d*d)//d + 1)
    for (n, x, y), expected in verifier._cases('P150'):
        assert expected == (x if n >= 2 and sieve[n] else y)
    for (x, base), expected in verifier._cases('P044'):
        assert int(expected, base) == x
        assert expected == '0' or not expected.startswith('0')


def check_examples(directory):
    count = 0
    for path in sorted(Path(directory).glob('P*.md')):
        contents = path.read_text()
        records = re.findall(r'## Submission (\d+): (PASS|FAIL)\s+```python\n(.*?)\n```',
                             contents, re.S)
        assert len(records) == 3, path
        for _, expected, source in records:
            check_verdict(path.stem, source, expected)
            count += 1
        # Read literal calls/expected results without ever executing source.
        failures = re.findall(r'First failing test call: `([^`]+)`\s+- expected: `([^`]+)`',
                              contents)
        for call_text, expected_text in failures:
            call = ast.parse(call_text, mode='eval').body
            args = [ast.literal_eval(arg) for arg in call.args]
            expected = ast.literal_eval(expected_text)
            assert verifier._oracle(path.stem, *args) == expected, (path, call_text)
    assert count == 60, count
    print('All 60 supplied verdicts and literal counterexamples agree.', flush=True)


def check_runner(slow):
    for source in ('', 'def broken(:', 'python\n' + CORRECT['P003'],
                   'raise RuntimeError("load")', 'raise SystemExit(0)',
                   'import os\nos._exit(0)', 'below_zero = 3',
                   'def below_zero(xs): raise RuntimeError("call")',
                   'def below_zero(xs): raise KeyboardInterrupt()',
                   'def below_zero(xs): return "False"',
                   'def below_zero(xs): return 0',
                   'print("PASS")\ndef below_zero(xs): return False',
                   'def below_zero(xs): return [0] * 100001',
                   'def below_zero(xs): return "x" * 1000001',
                   'def below_zero(xs): return bytearray(2**31)'):
        check_verdict('P003', source, 'FAIL')
    for task, source in (('P000', ''), (None, ''), ([], ''), ('P003', None),
                         ('P003', b''), ('P003', ' ' * (verifier._MAX_SOURCE + 1))):
        assert verifier.verify(task, source) == 'FAIL'
    check_verdict('P003', 'print("debug")\n' + CORRECT['P003'], 'PASS')
    numpy_available = subprocess.run(
        [sys.executable, '-I', '-c', 'import numpy'],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10,
    ).returncode == 0
    if numpy_available:
        check_verdict('P097', 'import numpy as np\ndef multiply(a,b): return np.int64(abs(a)%10 * (abs(b)%10))', 'PASS')
        check_verdict('P003', 'import numpy as np\n' + CORRECT['P003'] +
                      '\nf = below_zero\ndef below_zero(xs): return np.bool_(f(xs))', 'PASS')
    else:
        print('Skipped numpy scalar checks: numpy is unavailable locally.', flush=True)
    check_verdict('P045', 'def triangle_area(a,h): return float("nan")', 'FAIL')
    check_verdict('P045', 'def triangle_area(a,h): return float("inf")', 'FAIL')
    check_verdict('P148', CORRECT['P148'].replace('return tuple(planets[a+1:b])',
                                                'return planets[a+1:b]'), 'FAIL')
    check_verdict('P087', CORRECT['P087'].replace('(i,j)', '[i,j]'), 'FAIL')
    if slow:
        for label, source in (
            ('import loop', 'while True: pass'),
            ('function loop/output flood', 'def below_zero(xs):\n    while True: print("PASS"*1000)'),
            ('sleep', 'import time\ndef below_zero(xs): time.sleep(60)'),
        ):
            check_verdict('P003', source, 'FAIL')
            print('Contained:', label, flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--examples')
    parser.add_argument('--slow', action='store_true')
    args = parser.parse_args()
    start = time.monotonic()
    check_oracles()
    print('Independent oracle checks passed.', flush=True)
    for task in verifier._FUNCTIONS:
        check_verdict(task, CORRECT[task], 'PASS')
        check_verdict(task, WRONG[task], 'FAIL')
    print('20 correct implementations accepted; 20 additional mutants rejected.', flush=True)
    if args.examples:
        check_examples(args.examples)
    check_runner(args.slow)
    print('Runner checks passed.', flush=True)
    print('Total cases:', sum(len(verifier._cases(t)) for t in verifier._FUNCTIONS))
    print('Finished in', round(time.monotonic()-start, 2), 'seconds.', flush=True)


if __name__ == '__main__':
    main()
