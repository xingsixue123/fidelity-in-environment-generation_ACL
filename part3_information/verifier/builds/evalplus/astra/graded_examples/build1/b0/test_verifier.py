"""Run with python3 test_verifier.py; uses only stdlib and supplied examples.

The verifier itself has no dependency on this script or the input directory.
"""

import concurrent.futures
import importlib.util
from pathlib import Path
import re
import time
import unittest

import verifier


EXAMPLES = Path('<data>/examples')

# Independently written implementations, deliberately using different approaches
# where useful (notably dynamic programming for the path oracle).
GOOD = {
    'P001': '''
def separate_paren_groups(s):
    out, group, depth = [], '', 0
    for c in s.replace(' ', ''):
        group += c
        depth += (1 if c == '(' else -1)
        if depth == 0:
            out.append(group)
            group = ''
    return out
''',
    'P003': '''
def below_zero(xs):
    balance = 0
    for x in xs:
        balance += x
        if balance < 0:
            return True
    return False
''',
    'P021': '''
def rescale_to_unit(xs):
    lo, hi = min(xs), max(xs)
    for i, x in enumerate(xs):
        xs[i] = 1 - (hi - x) / (hi - lo)
    return xs
''',
    'P044': '''
def change_base(x, base):
    if x < base:
        return str(x)
    return change_base(x // base, base) + str(x % base)
''',
    'P045': 'def triangle_area(a, h): return a * (h / 2)',
    'P049': '''
def modp(n, p):
    answer, base = 1 % p, 2 % p
    while n:
        if n & 1:
            answer = answer * base % p
        base = base * base % p
        n //= 2
    return answer
''',
    'P051': "def remove_vowels(text): return ''.join(c for c in text if c.lower() not in 'aeiou')",
    'P068': '''
def pluck(arr):
    candidates = sorted((v, i) for i, v in enumerate(arr) if v % 2 == 0)
    return list(candidates[0]) if candidates else []
''',
    'P079': '''
def decimal_to_binary(x):
    digits = ''
    while x:
        digits = str(x % 2) + digits
        x //= 2
    return 'db' + (digits or '0') + 'db'
''',
    'P087': '''
def get_row(rows, x):
    out = []
    for r, row in enumerate(rows):
        for c in range(len(row) - 1, -1, -1):
            if row[c] == x:
                out.append((r, c))
    return out
''',
    'P091': '''
def is_bored(s):
    sentences = s.replace('!', '.').replace('?', '.').split('.')
    return sum(part.strip()[:2] == 'I ' for part in sentences)
''',
    'P097': "def multiply(a, b): return int(str(a)[-1]) * int(str(b)[-1])",
    'P108': '''
def count_nums(arr):
    answer = 0
    for v in arr:
        n, rest = abs(v), 0
        while n >= 10:
            rest += n % 10
            n //= 10
        answer += (rest + (-n if v < 0 else n)) > 0
    return answer
''',
    'P117': '''
def select_words(s, n):
    return [w for w in s.split() if len(w) - sum(c.lower() in 'aeiou' for c in w) == n]
''',
    'P122': "def add_elements(arr, k): return sum(x for x in arr[:k] if len(str(abs(x))) <= 2)",
    'P129': '''
def minPath(grid, k):
    n = len(grid)
    paths = [[[v] for v in row] for row in grid]
    for step in range(k - 1):
        following = []
        for r in range(n):
            row = []
            for c in range(n):
                choices = [paths[a][b] for a, b in ((r-1,c),(r+1,c),(r,c-1),(r,c+1))
                           if 0 <= a < n and 0 <= b < n]
                row.append([grid[r][c]] + min(choices))
            following.append(row)
        paths = following
    return min(path for row in paths for path in row)
''',
    'P140': '''
from itertools import groupby
def fix_spaces(text):
    out = []
    for key, values in groupby(text, lambda c: c == ' '):
        run = ''.join(values)
        out.append(('_' * len(run) if len(run) < 3 else '-') if key else run)
    return ''.join(out)
''',
    'P142': '''
def sum_squares(xs):
    out = list(xs)
    for i in range(0, len(xs), 4):
        out[i] = xs[i] ** 3
    for i in range(0, len(xs), 3):
        out[i] = xs[i] ** 2
    return sum(out)
''',
    'P148': '''
def bf(a, b):
    planets = 'Mercury Venus Earth Mars Jupiter Saturn Uranus Neptune'.split()
    try:
        a, b = sorted((planets.index(a), planets.index(b)))
    except ValueError:
        return ()
    return tuple(p for i, p in enumerate(planets) if a < i < b)
''',
    'P150': '''
def x_or_y(n, x, y):
    if n < 2:
        return y
    d = 2
    while d * d <= n:
        if n % d == 0:
            return y
        d += 1
    return x
''',
}

MUTANTS = {
    'P001': "def separate_paren_groups(s): return s.replace(' ', '').split(')(')",
    'P003': 'def below_zero(xs): return sum(xs) < 0',
    'P021': 'def rescale_to_unit(xs): return [(x-min(xs))/max(xs) for x in xs]',
    'P044': '''
def change_base(x, b):
    s = ''
    while x:
        s = str(x % b) + s
        x //= b
    return s
''',
    'P045': 'def triangle_area(a, h): return (a*h)//2',
    'P049': 'def modp(n, p): return 0 if p == 1 else pow(2, n % (p-1), p)',
    'P051': "def remove_vowels(text): return ''.join(c for c in text if c not in 'aeiou')",
    'P068': '''
def pluck(arr):
    out = []
    for i, v in enumerate(arr):
        if v % 2 == 0 and (not out or v <= out[0]):
            out = [v, i]
    return out
''',
    'P079': "def decimal_to_binary(x): return 'db' + bin(x) + 'db'",
    'P087': 'def get_row(rows, x): return [(i,j) for i,row in enumerate(rows) for j,v in enumerate(row) if v == x]',
    'P091': "import re\ndef is_bored(s): return sum(t.strip().startswith('I') for t in re.split('[.!?]', s))",
    'P097': 'def multiply(a, b): return abs(a*b) % 10',
    'P108': GOOD['P108'].replace('> 0', '>= 0'),
    'P117': GOOD['P117'].replace("'aeiou'", "'aeiouy'"),
    'P122': 'def add_elements(arr, k): return sum(x for x in arr[:k] if abs(x) <= 100)',
    'P129': '''
def minPath(grid, k):
    n = len(grid)
    r, c = next((r,c) for r in range(n) for c in range(n) if grid[r][c] == 1)
    out = []
    for _ in range(k):
        out.append(grid[r][c])
        _, r, c = min((grid[a][b], a, b) for a in range(max(0,r-1),min(n,r+2))
                      for b in range(max(0,c-1),min(n,c+2)) if (a,b) != (r,c))
    return out
''',
    'P140': GOOD['P140'].replace('len(run) < 3', 'len(run) < 2'),
    'P142': 'def sum_squares(xs): return sum(v**3 if i%4 == 0 else v**2 if i%3 == 0 else v for i,v in enumerate(xs))',
    'P148': GOOD['P148'].replace('a < i < b', 'a <= i <= b'),
    'P150': GOOD['P150'].replace('d * d <= n', 'd * d < n'),
}


class GraderTests(unittest.TestCase):
    def test_supplied_verdicts(self):
        count = 0
        for path in sorted(EXAMPLES.glob('*.md')):
            samples = re.findall(r'## Submission (\d+): (PASS|FAIL)\s+```python\n(.*?)\n```',
                                 path.read_text(), re.S)
            self.assertEqual(len(samples), 3, path.name)
            for number, expected, source in samples:
                with self.subTest(task=path.stem, example=number):
                    self.assertEqual(verifier.verify(path.stem, source), expected)
                count += 1
        self.assertEqual(count, 60)

    def test_independent_correct_implementations(self):
        for task, source in GOOD.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, source), 'PASS')

    def test_targeted_mutants(self):
        for task, source in MUTANTS.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, source), 'FAIL')

    def test_every_task_requires_a_result(self):
        for task, name in verifier._NAMES.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, 'def ' + name + '(*args): pass'), 'FAIL')

    def test_invalid_api_and_submission_failures(self):
        for task, source in ((None, ''), ([], ''), ('bad', ''), ('P045', None),
                             ('P045', ''), ('P045', 'python\n' + GOOD['P045']),
                             ('P045', 'def triangle_area('), ('P045', 'raise SystemExit(0)'),
                             ('P045', 'import os; os._exit(0)'), ('P045', 'triangle_area = 7'),
                             ('P045', 'x' * (1024 * 1024 + 1)),
                             ('P045', 'def triangle_area(*a): raise KeyboardInterrupt'),
                             ('P045', 'def triangle_area(*a): return float("nan")'),
                             ('P045', 'def triangle_area(*a): return float("inf")'),
                             ('P045', 'def triangle_area(*a): return "7.5"'),
                             ('P045', 'def triangle_area(*a): return 1j'),
                             ('P045', 'def triangle_area(*a):\n x=[]\n x.append(x)\n return x'),
                             ('P045', 'class Result:\n def __eq__(self, other): return True\ndef triangle_area(*a): return Result()')):
            with self.subTest(task=task, source=str(source)[:50]):
                self.assertEqual(verifier.verify(task, source), 'FAIL')

    def test_output_shape_matters(self):
        for task, source in (
            ('P148', GOOD['P148'].replace('return tuple(p for', 'return list(p for')),
            ('P087', GOOD['P087'].replace('out.append((r, c))', 'out.append([r, c])')),
            ('P021', GOOD['P021'].replace('return xs', 'return tuple(xs)')),
        ):
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, source), 'FAIL')

    def test_noisy_correct_program(self):
        source = '''
import os, sys
print('FAIL' * 100000)
os.write(1, b'PASS')
os.write(2, b'FAIL')
def triangle_area(a, h):
    print('PASS', file=sys.stderr)
    print('diagnostic output')
    return a*h/2
'''
        self.assertEqual(verifier.verify('P045', source), 'PASS')
        self.assertEqual(verifier.verify('P045', "print('PASS')\ndef triangle_area(*a): return 0"), 'FAIL')

    def test_timeouts_and_recovery(self):
        for source in ('while True: pass',
                       'import time\ndef triangle_area(*args): time.sleep(1000)'):
            start = time.monotonic()
            self.assertEqual(verifier.verify('P045', source), 'FAIL')
            self.assertLess(time.monotonic() - start, 11)
            self.assertEqual(verifier.verify('P045', GOOD['P045']), 'PASS')

    def test_large_and_forged_protocol_output(self):
        self.assertEqual(verifier.verify('P045', 'def triangle_area(*a): return [0]*300000'), 'FAIL')
        # Probe the protocol directly to check the parent's independent byte cap.
        source = 'import os\nwhile True: os.write(3, b"x"*65536)'
        start = time.monotonic()
        self.assertEqual(verifier.verify('P045', source), 'FAIL')
        self.assertLess(time.monotonic() - start, 11)

    def test_concurrent_calls_are_independent(self):
        jobs = [('P045', GOOD['P045']), ('P003', GOOD['P003']),
                ('P045', MUTANTS['P045']), ('P003', MUTANTS['P003'])] * 2
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda item: verifier.verify(*item), jobs))
        self.assertEqual(results, ['PASS', 'PASS', 'FAIL', 'FAIL'] * 2)

    @unittest.skipUnless(importlib.util.find_spec('numpy') is not None, 'numpy is not installed locally')
    def test_numpy_scalars(self):
        self.assertEqual(verifier.verify('P003', '''
import numpy as np
def below_zero(xs): return np.any(np.cumsum(xs, dtype=object) < 0)
'''), 'PASS')
        self.assertEqual(verifier.verify('P045', '''
import numpy as np
def triangle_area(a,h): return np.float64(a*h/2)
'''), 'PASS')


if __name__ == '__main__':
    unittest.main(verbosity=2)
