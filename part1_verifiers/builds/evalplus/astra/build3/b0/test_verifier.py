"""Regression checks written only from the supplied statements.

Run with: python3 -m unittest -v test_verifier
The two timeout tests intentionally take about eighteen seconds together.
"""

import importlib.util
import itertools
import time
import unittest

import verifier


CORRECT = {
    "P001": '''
def separate_paren_groups(paren_string):
    answer, current, depth = [], [], 0
    for char in paren_string:
        if char == ' ':
            continue
        current.append(char)
        depth += 1 if char == '(' else -1
        if depth == 0:
            answer.append(''.join(current))
            current = []
    return answer
''',
    "P003": '''
def below_zero(operations):
    balance = 0
    for change in operations:
        balance += change
        if balance < 0:
            return True
    return False
''',
    "P021": '''
def rescale_to_unit(numbers):
    lo, hi = min(numbers), max(numbers)
    return [(number - lo) / (hi - lo) for number in numbers]
''',
    "P044": '''
def change_base(x, base):
    if x < base:
        return str(x)
    return change_base(x // base, base) + str(x % base)
''',
    "P045": '''
def triangle_area(a, h):
    return a * h * 0.5
''',
    "P049": '''
def modp(n, p):
    result = 1 % p
    for _ in range(n):
        result = (result * 2) % p
    return result
''',
    "P051": '''
def remove_vowels(text):
    return text.translate(str.maketrans('', '', 'AEIOUaeiou'))
''',
    "P068": '''
def pluck(arr):
    answer = []
    for i, value in enumerate(arr):
        if value % 2 == 0 and (not answer or value < answer[0]):
            answer = [value, i]
    return answer
''',
    "P079": '''
def decimal_to_binary(decimal):
    digits = ''
    while decimal:
        digits = str(decimal % 2) + digits
        decimal //= 2
    return 'db' + (digits or '0') + 'db'
''',
    "P087": '''
def get_row(lst, x):
    found = [(r, c) for r, row in enumerate(lst)
             for c, value in enumerate(row) if value == x]
    return sorted(found, key=lambda pair: (pair[0], -pair[1]))
''',
    "P091": '''
def is_bored(S):
    for delimiter in '?!':
        S = S.replace(delimiter, '.')
    count = 0
    for sentence in S.split('.'):
        words = sentence.split()
        if words and words[0] == 'I':
            count += 1
    return count
''',
    "P097": '''
def multiply(a, b):
    return int(str(a)[-1]) * int(str(b)[-1])
''',
    "P108": '''
def count_nums(arr):
    count = 0
    for number in arr:
        sign = -1 if number < 0 else 1
        number = abs(number)
        total = 0
        while number >= 10:
            total += number % 10
            number //= 10
        total += sign * number
        count += total > 0
    return count
''',
    "P117": '''
def select_words(s, n):
    vowels = set('aeiou')
    return [word for word in s.split()
            if len(word) - sum(c.lower() in vowels for c in word) == n]
''',
    "P122": '''
def add_elements(arr, k):
    return sum(value for value in arr[:k] if len(str(abs(value))) <= 2)
''',
    "P129": '''
def minPath(grid, k):
    n = len(grid)
    for r in range(n):
        for c in range(n):
            if grid[r][c] == 1:
                neighbors = [grid[a][b] for a, b in
                             [(r-1, c), (r+1, c), (r, c-1), (r, c+1)]
                             if 0 <= a < n and 0 <= b < n]
                low = min(neighbors)
                return [1 if i % 2 == 0 else low for i in range(k)]
''',
    "P140": '''
def fix_spaces(text):
    answer, i = [], 0
    while i < len(text):
        if text[i] != ' ':
            answer.append(text[i])
            i += 1
            continue
        j = i
        while j < len(text) and text[j] == ' ':
            j += 1
        answer.append('_' * (j-i) if j-i <= 2 else '-')
        i = j
    return ''.join(answer)
''',
    "P142": '''
def sum_squares(lst):
    result = list(lst)
    for i in range(0, len(lst), 4):
        result[i] = lst[i] ** 3
    for i in range(0, len(lst), 3):
        result[i] = lst[i] ** 2
    return sum(result)
''',
    "P148": '''
def bf(planet1, planet2):
    order = 'Mercury Venus Earth Mars Jupiter Saturn Uranus Neptune'.split()
    if planet1 not in order or planet2 not in order:
        return ()
    a, b = order.index(planet1), order.index(planet2)
    return tuple(name for i, name in enumerate(order) if min(a,b) < i < max(a,b))
''',
    "P150": '''
def x_or_y(n, x, y):
    if n < 2:
        return y
    divisor = 2
    while divisor * divisor <= n:
        if n % divisor == 0:
            return y
        divisor += 1
    return x
''',
}


# Each mutation is intended to violate one particular statement requirement.
MUTATIONS = {
    "P001": [("if depth == 0:", "if char == ')':"),
             ("return answer", "return sorted(answer)")],
    "P003": [("if balance < 0:", "if balance <= 0:"),
             ("balance += change", "balance = change")],
    "P021": [("(number - lo) / (hi - lo)", "number / hi"),
             ("for number in numbers", "for number in sorted(numbers)")],
    "P044": [("return str(x)", "return str(x) if x else ''"),
             ("str(x % base)", "str(x % 2)")],
    "P045": [("a * h * 0.5", "a * h // 2"), ("a * h * 0.5", "a * h")],
    "P049": [("1 % p", "1"), ("range(n)", "range(n + 1)")],
    "P051": [("AEIOUaeiou", "aeiou"), ("AEIOUaeiou", "AEIOUaeiouYy")],
    "P068": [("value < answer[0]", "value <= answer[0]"),
             ("value % 2 == 0", "value % 2 == 0 and value != 0")],
    "P079": [("(digits or '0')", "digits"),
             ("'db' + (digits or '0') + 'db'", "'db' + (digits or '0')")],
    "P087": [("(pair[0], -pair[1])", "(pair[0], pair[1])"),
             ("(r, c)", "(c, r)")],
    "P091": [("words[0] == 'I'", "words[0].startswith('I')"),
             ("words[0] == 'I'", "words[0] == 'I' and len(words) > 1")],
    "P097": [("int(str(a)[-1]) * int(str(b)[-1])", "(a % 10) * (b % 10)"),
             ("int(str(a)[-1]) * int(str(b)[-1])", "a * b")],
    "P108": [("sign = -1 if number < 0 else 1", "sign = 1"),
             ("total > 0", "total >= 0")],
    "P117": [("c.lower() in vowels", "c in vowels"),
             ("'aeiou'", "'aeiouy'")],
    "P122": [("str(abs(value))", "str(value)"), ("arr[:k]", "arr[:k-1]")],
    "P129": [("min(neighbors)", "2"), ("range(k)", "range(k + 1)")],
    "P140": [("j-i <= 2", "j-i < 2"), ("else '-'", "else '_' * (j-i)")],
    "P142": [("range(0, len(lst), 3)", "range(3, len(lst), 3)"),
             ("result[i] = lst[i] ** 2", "result[i] = lst[i] ** 2 if i % 4 else lst[i] ** 3")],
    "P148": [("min(a,b) < i < max(a,b)", "a < i < b"),
             ("min(a,b) < i < max(a,b)", "min(a,b) <= i <= max(a,b)")],
    "P150": [("n < 2", "n < 1"), ("divisor * divisor <= n", "divisor * divisor < n")],
}


class VerifierTests(unittest.TestCase):
    def test_correct_implementations(self):
        for task, code in CORRECT.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, code), "PASS")

    def test_targeted_mutations(self):
        for task, replacements in MUTATIONS.items():
            for old, new in replacements:
                with self.subTest(task=task, mutation=new):
                    self.assertIn(old, CORRECT[task])
                    self.assertEqual(verifier.verify(task, CORRECT[task].replace(old, new)), "FAIL")

    def test_empty_outputs_rejected(self):
        for task, function in verifier._FUNCTIONS.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, f'def {function}(*args): return []'), "FAIL")

    def test_failure_protocol(self):
        sources = ["", "def nope(): pass", "def multiply(:", "raise RuntimeError('oops')",
                   "def multiply(a,b): raise SystemExit(0)", "import os; os._exit(0)",
                   "multiply = 3", "def multiply(a,b): return object()",
                   "def multiply(a,b): return float('nan')", "print('PASS')",
                   "def multiply(a,b): return True"]
        for source in sources:
            with self.subTest(source=source):
                self.assertEqual(verifier.verify("P097", source), "FAIL")
        for task, source in [(None, ""), ([], ""), ("P999", ""), ("P097", None),
                             ("P097", "#" * (1024**2 + 1)), ("P097", "\ud800")]:
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, source), "FAIL")

    def test_structure_and_float_comparison(self):
        wrong_tuple = CORRECT["P068"].replace("return answer", "return tuple(answer)")
        wrong_list = CORRECT["P148"].replace("return ()", "return []").replace("return tuple(", "return list(")
        wrong_coordinates = CORRECT["P087"].replace("(r, c)", "[r, c]")
        for task, code in [("P068", wrong_tuple), ("P148", wrong_list), ("P087", wrong_coordinates)]:
            self.assertEqual(verifier.verify(task, code), "FAIL")
        self.assertEqual(verifier.verify("P045", "def triangle_area(a,h): return a*h/2*(1+1e-12)"), "PASS")
        self.assertEqual(verifier.verify("P045", "def triangle_area(a,h): return a*h/2*(1+1e-5)"), "FAIL")

    def test_printing_and_mutation_allowed(self):
        source = CORRECT["P097"].replace("return int", "print('noise' * 100)\n    return int")
        self.assertEqual(verifier.verify("P097", source), "PASS")
        source = '''
def add_elements(arr, k):
    total = 0
    for _ in range(k):
        x = arr.pop(0)
        if abs(x) < 100:
            total += x
    return total
'''
        self.assertEqual(verifier.verify("P122", source), "PASS")
        # A new child is used on every call.
        self.assertEqual(verifier.verify("P097", "raise Exception()"), "FAIL")
        self.assertEqual(verifier.verify("P097", CORRECT["P097"]), "PASS")

    def test_annotations_helpers_and_main_module(self):
        source = '''
from __future__ import annotations
from dataclasses import dataclass
@dataclass
class Pair:
    a: int
    b: int
def multiply(a: int, b: int) -> int:
    pair = Pair(a, b)
    return (abs(pair.a) % 10) * (abs(pair.b) % 10)
'''
        self.assertEqual(verifier.verify("P097", source), "PASS")

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "numpy unavailable in local interpreter")
    def test_numpy_allowed(self):
        source = "import numpy as np\ndef triangle_area(a,h): return np.float64(a*h/2)"
        self.assertEqual(verifier.verify("P045", source), "PASS")

    def test_path_oracle_by_enumeration(self):
        # Independently enumerate all walks for the smallest allowed grids.
        for values in itertools.permutations(range(1, 5)):
            grid = [list(values[:2]), list(values[2:])]
            walks = [(r, c, [grid[r][c]]) for r in range(2) for c in range(2)]
            for k in range(1, 8):
                self.assertEqual(verifier._path(grid, k), min(path for _, _, path in walks))
                walks = [(a, b, path + [grid[a][b]]) for r, c, path in walks
                         for a, b in [(1-r, c), (r, 1-c)]]

    def test_cpu_timeout(self):
        start = time.monotonic()
        self.assertEqual(verifier.verify("P097", "def multiply(a,b):\n while True: pass"), "FAIL")
        self.assertLess(time.monotonic() - start, 15)

    def test_wall_timeout(self):
        start = time.monotonic()
        self.assertEqual(verifier.verify("P097", "import time\ntime.sleep(60)"), "FAIL")
        self.assertLess(time.monotonic() - start, 15)


if __name__ == "__main__":
    unittest.main()
