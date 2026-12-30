"""Local acceptance and regression checks; run with python3 test_verifier.py."""

import itertools
import json
from pathlib import Path
import textwrap
import time
import unittest

from build_cases import make_cases, oracle
from verifier import _decode, _matches, verify


CORRECT = {
    'P001': '''
        from typing import List
        def separate_paren_groups(paren_string: str) -> List[str]:
            s = paren_string.replace(' ', '')
            result, start, depth = [], 0, 0
            for i, c in enumerate(s):
                depth += 1 if c == '(' else -1
                if depth == 0:
                    result.append(s[start:i+1]); start = i + 1
            return result
    ''',
    'P003': '''
        from typing import List
        def below_zero(operations: List[int]) -> bool:
            balance = 0
            for amount in operations:
                balance += amount
                if balance < 0: return True
            return False
    ''',
    'P021': '''
        from typing import List
        def rescale_to_unit(numbers: List[float]) -> List[float]:
            lo, hi = sorted(numbers)[::len(numbers)-1]
            return [(x-lo)/(hi-lo) for x in numbers]
    ''',
    'P044': '''
        def change_base(x, base):
            if x < base: return str(x)
            return change_base(x // base, base) + str(x % base)
    ''',
    'P045': '''
        def triangle_area(a, h): return a * h * 0.5
    ''',
    'P049': '''
        def modp(n, p): return pow(2, n, p)
    ''',
    'P051': '''
        def remove_vowels(text):
            return text.translate(str.maketrans('', '', 'aeiouAEIOU'))
    ''',
    'P068': '''
        def pluck(arr):
            evens = [v for v in arr if v % 2 == 0]
            if not evens: return []
            value = min(evens)
            return [value, arr.index(value)]
    ''',
    'P079': '''
        def decimal_to_binary(decimal): return 'db' + bin(decimal)[2:] + 'db'
    ''',
    'P087': '''
        def get_row(lst, x):
            found = [(i, j) for i, row in enumerate(lst) for j, v in enumerate(row) if v == x]
            return sorted(found, key=lambda pair: (pair[0], -pair[1]))
    ''',
    'P091': '''
        def is_bored(S):
            return sum(part.strip().startswith('I ') for part in S.replace('!', '.').replace('?', '.').split('.'))
    ''',
    'P097': '''
        def multiply(a, b): return int(str(a)[-1]) * int(str(b)[-1])
    ''',
    'P108': '''
        def count_nums(arr):
            count = 0
            for value in arr:
                if value >= 0:
                    count += value > 0
                    continue
                remaining, total = -value, 0
                while remaining >= 10:
                    remaining, digit = divmod(remaining, 10)
                    total += digit
                count += total > remaining
            return count
    ''',
    'P117': '''
        def select_words(s, n):
            consonants = set('bcdfghjklmnpqrstvwxyz')
            return [w for w in s.split() if sum(c.lower() in consonants for c in w) == n]
    ''',
    'P122': '''
        def add_elements(arr, k): return sum(x for x in arr[:k] if -99 <= x <= 99)
    ''',
    'P129': '''
        def minPath(grid, k):
            n = len(grid)
            row, col = next((r, c) for r in range(n) for c in range(n) if grid[r][c] == 1)
            neighbors = [grid[r][c] for r, c in [(row-1,col), (row+1,col), (row,col-1), (row,col+1)]
                         if 0 <= r < n and 0 <= c < n]
            small = min(neighbors)
            return [1 if i % 2 == 0 else small for i in range(k)]
    ''',
    'P140': '''
        import itertools
        def fix_spaces(text):
            result = ''
            for c, group in itertools.groupby(text):
                block = ''.join(group)
                result += ('_' * len(block) if len(block) <= 2 else '-') if c == ' ' else block
            return result
    ''',
    'P142': '''
        def sum_squares(lst):
            values = lst[:]
            for i in range(len(values)):
                if i % 3 == 0: values[i] *= values[i]
                elif i % 4 == 0: values[i] *= values[i] * values[i]
            return sum(values)
    ''',
    'P148': '''
        def bf(planet1, planet2):
            order = ('Mercury', 'Venus', 'Earth', 'Mars', 'Jupiter', 'Saturn', 'Uranus', 'Neptune')
            try: i, j = order.index(planet1), order.index(planet2)
            except ValueError: return ()
            return tuple(p for index, p in enumerate(order) if min(i,j) < index < max(i,j))
    ''',
    'P150': '''
        def x_or_y(n, x, y):
            if n < 2: return y
            for divisor in range(2, n):
                if n % divisor == 0: return y
            return x
    ''',
}
CORRECT = {task: textwrap.dedent(source) for task, source in CORRECT.items()}


class GraderTests(unittest.TestCase):
    def test_correct_programs(self):
        for task, code in CORRECT.items():
            with self.subTest(task=task):
                self.assertEqual(verify(task, code), 'PASS')

    def test_all_tasks_reject_constants(self):
        from verifier import _FUNCTIONS
        for task, function in _FUNCTIONS.items():
            with self.subTest(task=task):
                self.assertEqual(verify(task, f'def {function}(*args): return None'), 'FAIL')

    def test_semantic_mutations(self):
        mutants = [
            ('P001', "def separate_paren_groups(s): return s.split()"),
            ('P003', "def below_zero(operations): return sum(operations) < 0"),
            ('P003', CORRECT['P003'].replace('balance < 0', 'balance <= 0')),
            ('P021', "def rescale_to_unit(xs): return sorted((x-min(xs))/(max(xs)-min(xs)) for x in xs)"),
            ('P021', "def rescale_to_unit(xs): return [x/max(xs) for x in xs]"),
            ('P044', CORRECT['P044'].replace('if x < base:', "if x == 0: return ''\n    if x < base:")),
            ('P045', "def triangle_area(a, h): return a * h // 2"),
            ('P049', "def modp(n, p): return 1 if n == 0 else pow(2,n,p)"),
            ('P049', "def modp(n, p): return pow(2, n % (p-1), p) if p > 1 else 0"),
            ('P051', CORRECT['P051'].replace('aeiouAEIOU', 'aeiouAEIOUyY')),
            ('P051', CORRECT['P051'].replace('aeiouAEIOU', 'aeiou')),
            ('P051', CORRECT['P051'].replace("text.translate", "text.strip().translate")),
            ('P068', "def pluck(arr): return [min(arr), arr.index(min(arr))] if arr else []"),
            ('P068', CORRECT['P068'].replace('arr.index(value)', 'len(arr)-1-arr[::-1].index(value)')),
            ('P079', CORRECT['P079'].replace("bin(decimal)[2:]", "bin(decimal)[2:] if decimal else ''")),
            ('P087', CORRECT['P087'].replace('(pair[0], -pair[1])', '(pair[0], pair[1])')),
            ('P091', CORRECT['P091'].replace("startswith('I ')", "startswith('I')")),
            ('P091', CORRECT['P091'].replace("part.strip().startswith('I ')", "part.strip().lower().startswith('i ')")),
            ('P091', CORRECT['P091'].replace('part.strip()', 'part')),
            ('P097', 'def multiply(a, b): return (a % 10) * (b % 10)'),
            ('P108', 'def count_nums(arr): return sum(x > 0 for x in arr)'),
            ('P108', 'def count_nums(arr): return sum(sum(map(int, str(abs(x)))) > 0 for x in arr)'),
            ('P117', CORRECT['P117'].replace('bcdfghjklmnpqrstvwxyz', 'bcdfghjklmnpqrstvwxz')),
            ('P117', CORRECT['P117'].replace('c.lower()', 'c')),
            ('P122', "def add_elements(arr, k): return sum(x for x in arr[:k] if len(str(x)) <= 2)"),
            ('P122', CORRECT['P122'].replace('arr[:k]', 'arr')),
            ('P129', "def minPath(grid,k): return [1 if i%2==0 else 2 for i in range(k)]"),
            ('P129', CORRECT['P129'].replace('range(k)', 'range(k+1)')),
            ('P140', "def fix_spaces(text): return text.replace(' ', '_')"),
            ('P140', CORRECT['P140'].replace('len(block) <= 2', 'len(block) < 2')),
            ('P142', "def sum_squares(lst): return sum(float(x)**(2 if i%3==0 else 3 if i%4==0 else 1) for i,x in enumerate(lst))"),
            ('P142', CORRECT['P142'].replace('if i % 3 == 0', 'if (i+1) % 3 == 0').replace('elif i % 4 == 0', 'elif (i+1) % 4 == 0')),
            ('P148', CORRECT['P148'].replace('min(i,j) < index < max(i,j)', 'min(i,j) <= index <= max(i,j)')),
            ('P150', CORRECT['P150'].replace('if n < 2:', 'if n == 1:')),
            ('P150', 'def x_or_y(n,x,y): return x if n == 2 or n > 2 and n % 2 else y'),
        ]
        for index, (task, code) in enumerate(mutants):
            with self.subTest(task=task, mutant=index):
                self.assertEqual(verify(task, code), 'FAIL')

    def test_containers_and_tolerance(self):
        for task, function in [('P021', 'rescale_to_unit'), ('P087', 'get_row'), ('P148', 'bf')]:
            replacement = ('tuple' if task == 'P021' else 'list')
            wrapper = (f'\noriginal = {function}\ndef {function}(*args):\n'
                       + ('    return [list(p) for p in original(*args)]\n' if task == 'P087'
                          else f'    return {replacement}(original(*args))\n'))
            self.assertEqual(verify(task, CORRECT[task] + wrapper), 'FAIL')
        for delta, expected in [(5e-7, 'PASS'), (2e-6, 'FAIL')]:
            for task, function in [('P021', 'rescale_to_unit'), ('P045', 'triangle_area')]:
                expression = f'[x+{delta!r} for x in original(*args)]' if task == 'P021' else f'original(*args)+{delta!r}'
                code = CORRECT[task] + f'\noriginal={function}\ndef {function}(*args): return {expression}\n'
                self.assertEqual(verify(task, code), expected)
        for value in ["float('nan')", "float('inf')", "float('-inf')"]:
            self.assertEqual(verify('P045', f'def triangle_area(a,h): return {value}'), 'FAIL')
        self.assertEqual(verify('P003', CORRECT['P003'].replace('return True', 'return 1').replace('return False', 'return 0')), 'PASS')
        self.assertTrue(_matches('P142', 6.0, 6))
        self.assertFalse(_matches('P142', float(2999999999**3), 2999999999**3))

    def test_mutation_and_module_behavior(self):
        code = CORRECT['P021'] + '''
original = rescale_to_unit
def rescale_to_unit(numbers):
    result = original(numbers)
    numbers.clear()
    return result
'''
        self.assertEqual(verify('P021', code), 'PASS')
        self.assertEqual(verify('P097', CORRECT['P097'] + "\nif __name__ == '__main__': raise RuntimeError()"), 'PASS')
        self.assertEqual(verify('P097', CORRECT['P097'] + '\nraise RuntimeError()'), 'FAIL')
        self.assertEqual(verify('P097', 'print("PASS" * 100000)\n' + CORRECT['P097']), 'PASS')
        self.assertEqual(verify('P003', CORRECT['P003'].replace('from typing import List', '')), 'FAIL')
        self.assertEqual(verify('P003', 'from __future__ import annotations\n' + CORRECT['P003'].replace('from typing import List', '')), 'PASS')
        for task in ['P021', 'P097', 'P129']:
            self.assertEqual(verify(task, CORRECT[task]), 'PASS')
            self.assertEqual(verify(task, CORRECT[task]), 'PASS')

    def test_invalid_and_crashing_source(self):
        for source in ['', 'def multiply(:', 'multiply = 3', 'def wrong(a,b): return a*b',
                       '```python\ndef multiply(a,b): return a*b\n```',
                       'Here is the solution:\n' + CORRECT['P097'],
                       'import os\nos._exit(0)', 'raise SystemExit(0)',
                       'import os, signal\nos.kill(os.getpid(), signal.SIGSEGV)',
                       'def multiply(a,b): raise RuntimeError()',
                       'def multiply(a,b): return "x" * 2000000',
                       'def multiply(a,b):\n x=[]\n x.append(x)\n return x',
                       'def multiply(a,b): return bytearray(2**31)']:
            with self.subTest(source=source[:40]):
                self.assertEqual(verify('P097', source), 'FAIL')
        for task, code in [('P999', ''), ([], ''), ('P097', None), (None, ''),
                           ('P097', '\ud800'), ('P097', '#' * (2**20 + 1))]:
            self.assertEqual(verify(task, code), 'FAIL')

    def test_timeouts(self):
        sources = ['while True: pass', 'def multiply(a,b):\n while True: pass',
                   'import time\ntime.sleep(100)']
        for source in sources:
            started = time.monotonic()
            self.assertEqual(verify('P097', source), 'FAIL')
            self.assertLess(time.monotonic() - started, 6)
        # The budget resets per input: this correct program spends >4 seconds
        # across its inputs, with no individual call close to its own limit.
        started = time.monotonic()
        self.assertEqual(verify('P045', 'import time\ndef triangle_area(a,h):\n time.sleep(0.06)\n return a*h/2'), 'PASS')
        self.assertGreater(time.monotonic() - started, 4)

    def test_ordinary_slow_approaches(self):
        self.assertEqual(verify('P049', 'def modp(n,p):\n result=1%p\n for _ in range(n): result=result*2%p\n return result'), 'PASS')
        self.assertEqual(verify('P049', 'def modp(n,p): return 2**n % p'), 'PASS')

    def test_numeric_equality(self):
        for expression, imports in [('Fraction(original(*args), 1)', 'from fractions import Fraction'),
                                    ('Decimal(original(*args))', 'from decimal import Decimal')]:
            source = CORRECT['P142'] + f'\n{imports}\noriginal=sum_squares\ndef sum_squares(*args): return {expression}\n'
            self.assertEqual(verify('P142', source), 'PASS')

    def test_numpy_when_available(self):
        import importlib.util
        if importlib.util.find_spec('numpy') is None:
            self.skipTest('numpy is not installed in the local validation environment')
        for wrapper, expected in [('np.array(original(xs))', 'FAIL'),
                                  ('list(np.array(original(xs)))', 'PASS')]:
            source = CORRECT['P021'] + '\nimport numpy as np\noriginal=rescale_to_unit\ndef rescale_to_unit(xs): return ' + wrapper
            self.assertEqual(verify('P021', source), expected)
        source = CORRECT['P003'] + '\nimport numpy as np\noriginal=below_zero\ndef below_zero(xs): return np.bool_(original(xs))'
        self.assertEqual(verify('P003', source), 'PASS')

    def test_committed_cases_and_domains(self):
        committed = json.loads(Path(__file__).with_name('cases.json').read_text())
        self.assertEqual(committed, json.loads(json.dumps(make_cases())))
        self.assertEqual(len(committed), 20)
        for task, cases in committed.items():
            for case in cases:
                args = case['args']
                self.assertEqual(_decode(case['expected']), oracle(task, *args))
                if task not in ['P087', 'P129']:
                    for value in args:
                        if isinstance(value, list): self.assertLessEqual(len(value), 70)
                        if isinstance(value, str): self.assertLessEqual(len(value), 650)
                if task == 'P001':
                    depth = 0
                    for c in args[0].replace(' ', ''):
                        depth += 1 if c == '(' else -1
                        self.assertTrue(0 <= depth <= 18)
                    self.assertEqual(depth, 0)
                    self.assertFalse(args[0] and not args[0].strip())
                if task == 'P021': self.assertLess(min(args[0]), max(args[0]))
                if task == 'P044': self.assertTrue(args[0] >= 0 and 2 <= args[1] <= 9)
                if task == 'P049': self.assertTrue(0 <= args[0] <= 1050000 and 1 <= args[1] <= 1050000)
                if task == 'P068': self.assertTrue(all(x >= 0 for x in args[0]))
                if task == 'P079': self.assertTrue(0 <= args[0] <= 10**31)
                if task == 'P087': self.assertTrue(len(args[0]) <= 8 and all(len(row) <= 14 for row in args[0]))
                if task == 'P091': self.assertFalse("I'm" in args[0] or 'I,' in args[0])
                if task == 'P117': self.assertTrue(all(c in ' '+__import__('string').ascii_letters for c in args[0]))
                if task == 'P122': self.assertTrue(1 <= args[1] <= len(args[0]))
                if task == 'P129':
                    grid, k = args
                    self.assertTrue(2 <= len(grid) <= 5 and 1 <= k <= 25)
                    self.assertTrue(all(len(row) == len(grid) for row in grid))
                    self.assertEqual(sorted(sum(grid, [])), list(range(1, len(grid)**2+1)))
                if task == 'P150': self.assertTrue(-101 <= args[0] <= 7921)

    def test_path_oracle_by_exhaustion(self):
        def paths(grid, r, c, k):
            if k == 1:
                yield [grid[r][c]]
                return
            for nr, nc in [(r-1,c), (r+1,c), (r,c-1), (r,c+1)]:
                if 0 <= nr < len(grid) and 0 <= nc < len(grid):
                    for rest in paths(grid, nr, nc, k-1):
                        yield [grid[r][c]] + rest
        for values in itertools.permutations(range(1,5)):
            grid = [list(values[:2]), list(values[2:])]
            for k in range(1,6):
                expected = min(path for r in range(2) for c in range(2) for path in paths(grid, r, c, k))
                self.assertEqual(oracle('P129', grid, k), expected)


if __name__ == '__main__':
    unittest.main(verbosity=2)
