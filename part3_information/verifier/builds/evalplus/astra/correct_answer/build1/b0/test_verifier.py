"""Offline regression tests. Run: python3 test_verifier.py

The correct implementations below are independent of verifier._oracle.
Use --references PATH to additionally check supplied per-task source files.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time
import unittest

import verifier


CORRECT = {
    "P001": '''
def separate_paren_groups(s):
    out, group, balance = [], '', 0
    for c in s:
        if c == ' ':
            continue
        group += c
        balance += (1 if c == '(' else -1)
        if balance == 0:
            out.append(group)
            group = ''
    return out
''',
    "P003": '''
def below_zero(operations):
    balance = 0
    for delta in operations:
        balance += delta
        if balance < 0:
            return True
    return False
''',
    "P021": '''
def rescale_to_unit(numbers):
    lo, hi = min(numbers), max(numbers)
    for i, x in enumerate(numbers):
        numbers[i] = (x - lo) / (hi - lo)
    return numbers
''',
    "P044": '''
def change_base(x, base):
    if x == 0:
        return '0'
    digits = []
    while x:
        x, digit = divmod(x, base)
        digits.append(str(digit))
    return ''.join(reversed(digits))
''',
    "P045": '''
def triangle_area(a, h):
    return a * (h / 2)
''',
    "P049": '''
def modp(n, p):
    value = 1 % p
    for _ in range(n):
        value = 2 * value % p
    return value
''',
    "P051": '''
def remove_vowels(text):
    return ''.join(c for c in text if c.lower() not in 'aeiou')
''',
    "P068": '''
def pluck(arr):
    best = []
    for i, x in enumerate(arr):
        if x % 2 == 0 and (not best or x < best[0]):
            best = [x, i]
    return best
''',
    "P079": '''
def decimal_to_binary(decimal):
    return 'db' + bin(decimal)[2:] + 'db'
''',
    "P087": '''
def get_row(lst, x):
    return [(r, c) for r in range(len(lst))
            for c in range(len(lst[r]) - 1, -1, -1) if lst[r][c] == x]
''',
    "P091": '''
def is_bored(S):
    result = 0
    for sentence in S.replace('!', '.').replace('?', '.').split('.'):
        words = sentence.split()
        if words and words[0] == 'I':
            result += 1
    return result
''',
    "P097": '''
def multiply(a, b):
    return int(str(a)[-1]) * int(str(b)[-1])
''',
    "P108": '''
def count_nums(arr):
    total = 0
    for number in arr:
        digits = str(number)
        if digits[0] == '-':
            score = -int(digits[1]) + sum(map(int, digits[2:]))
        else:
            score = sum(map(int, digits))
        total += score > 0
    return total
''',
    "P117": '''
def select_words(s, n):
    return [word for word in s.split()
            if len(word) - sum(c.lower() in 'aeiou' for c in word) == n]
''',
    "P122": '''
def add_elements(arr, k):
    return sum(x for x in arr[:k] if len(str(abs(x))) <= 2)
''',
    "P129": '''
def minPath(grid, k):
    n = len(grid)
    r, c = next((r, c) for r in range(n) for c in range(n) if grid[r][c] == 1)
    other = min(grid[rr][cc] for rr, cc in
                [(r-1,c), (r+1,c), (r,c-1), (r,c+1)]
                if 0 <= rr < n and 0 <= cc < n)
    return [1 if i % 2 == 0 else other for i in range(k)]
''',
    "P140": '''
from itertools import groupby
def fix_spaces(text):
    result = []
    for c, group in groupby(text):
        run = ''.join(group)
        result.append(('-' if len(run) > 2 else '_' * len(run)) if c == ' ' else run)
    return ''.join(result)
''',
    "P142": '''
def sum_squares(lst):
    for i in range(len(lst)):
        if i % 3 == 0:
            lst[i] **= 2
        elif i % 4 == 0:
            lst[i] **= 3
    return sum(lst)
''',
    "P148": '''
def bf(planet1, planet2):
    planets = 'Mercury Venus Earth Mars Jupiter Saturn Uranus Neptune'.split()
    if planet1 not in planets or planet2 not in planets:
        return ()
    a, b = planets.index(planet1), planets.index(planet2)
    return tuple(p for i, p in enumerate(planets) if min(a,b) < i < max(a,b))
''',
    "P150": '''
def x_or_y(n, x, y):
    if n < 2:
        return y
    d = 2
    while d*d <= n:
        if n % d == 0:
            return y
        d += 1
    return x
''',
}


# Each entry expresses a distinct plausible semantic mistake.
WRONG = [
    ("P001", "def separate_paren_groups(s): return s.split()"),
    ("P001", "def separate_paren_groups(s): return [s.replace(' ', '')]"),
    ("P003", "def below_zero(operations): return sum(operations) < 0"),
    ("P003", "def below_zero(operations): return any(x < 0 for x in operations)"),
    ("P003", CORRECT["P003"].replace("balance < 0", "balance <= 0")),
    ("P021", "def rescale_to_unit(numbers): return [x / max(numbers) for x in numbers]"),
    ("P021", CORRECT["P021"].replace("return numbers", "return sorted(numbers)")),
    ("P044", "def change_base(x, base): return str(x)"),
    ("P044", CORRECT["P044"].replace("return '0'", "return ''")),
    ("P044", CORRECT["P044"].replace("reversed(digits)", "digits")),
    ("P045", "def triangle_area(a, h): return a * h // 2"),
    ("P045", "def triangle_area(a, h): return a * h"),
    ("P045", "def triangle_area(a, h): return max(a * h / 2, 1e-100)"),
    ("P049", "def modp(n, p): return (2 ^ n) % p"),
    ("P049", "def modp(n, p): return int(2.0 ** n) % p"),
    ("P049", CORRECT["P049"].replace("value = 1 % p", "value = 1")),
    ("P051", "def remove_vowels(text): return ''.join(c for c in text if c not in 'aeiou')"),
    ("P051", CORRECT["P051"].replace("'aeiou'", "'aeiouy'")),
    ("P068", CORRECT["P068"].replace("x < best[0]", "x <= best[0]")),
    ("P068", CORRECT["P068"].replace("x % 2 == 0", "x > 0 and x % 2 == 0")),
    ("P079", "def decimal_to_binary(decimal): return bin(decimal)[2:]"),
    ("P079", "def decimal_to_binary(decimal): return 'db' + bin(decimal) + 'db'"),
    ("P087", CORRECT["P087"].replace("range(len(lst[r]) - 1, -1, -1)", "range(len(lst[r]))")),
    ("P087", "def get_row(lst, x): return [(r, row.index(x)) for r,row in enumerate(lst) if x in row]"),
    ("P091", "def is_bored(S): return S.count('I ')"),
    ("P091", CORRECT["P091"].replace(".replace('!', '.').replace('?', '.')", "")),
    ("P091", CORRECT["P091"].replace("words[0] == 'I'", "words[0].startswith('I')")),
    ("P097", "def multiply(a,b): return (a % 10) * (b % 10)"),
    ("P097", "def multiply(a,b): return abs(a*b) % 10"),
    ("P108", "def count_nums(arr): return sum(x > 0 for x in arr)"),
    ("P108", "def count_nums(arr): return sum(sum(map(int,str(abs(x)))) > 0 for x in arr)"),
    ("P108", CORRECT["P108"].replace("score > 0", "score >= 0")),
    ("P117", CORRECT["P117"].replace("c.lower()", "c")),
    ("P117", CORRECT["P117"].replace("'aeiou'", "'aeiouy'")),
    ("P117", CORRECT["P117"].replace("== n", ">= n")),
    ("P122", "def add_elements(arr,k): return sum(x for x in arr[:k] if len(str(x)) <= 2)"),
    ("P122", CORRECT["P122"].replace("arr[:k]", "arr")),
    ("P122", "def add_elements(arr,k): return sum(x for x in arr[:k] if abs(x) <= 100)"),
    ("P129", "def minPath(grid,k): return [1 if i%2 == 0 else 2 for i in range(k)]"),
    ("P129", CORRECT["P129"].replace("range(k)", "range(k + 1)")),
    ("P129", "def minPath(grid,k): return sorted(sum(grid, []))[:k]"),
    ("P140", "def fix_spaces(text): return text.replace(' ', '_')"),
    ("P140", CORRECT["P140"].replace("len(run) > 2", "len(run) >= 2")),
    ("P140", "import re\ndef fix_spaces(text): return re.sub(r'\\s+', '_', text)"),
    ("P142", "def sum_squares(lst): return sum(x*x for x in lst)"),
    ("P142", CORRECT["P142"].replace("if i % 3", "if (i + 1) % 3").replace("elif i % 4", "elif (i + 1) % 4")),
    ("P142", CORRECT["P142"].replace("if i % 3 == 0:", "if i % 4 == 0:").replace("elif i % 4 == 0:", "elif i % 3 == 0:")),
    ("P148", CORRECT["P148"].replace("min(a,b) < i < max(a,b)", "a < i < b")),
    ("P148", CORRECT["P148"].replace("min(a,b) < i < max(a,b)", "min(a,b) <= i <= max(a,b)")),
    ("P148", CORRECT["P148"].replace("planets.index(planet1), planets.index(planet2)", "planets.index(planet1), planets.index(planet2)").replace("return tuple(p for", "return list(p for")),
    ("P150", "def x_or_y(n,x,y): return x if n % 2 else y"),
    ("P150", CORRECT["P150"].replace("n < 2", "n < 1")),
    ("P150", CORRECT["P150"].replace("d*d <= n", "d*d < n")),
]


class VerifierTests(unittest.TestCase):
    def test_correct_programs(self):
        for task, source in CORRECT.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, source), "PASS")

    def test_semantic_mutations(self):
        for i, (task, source) in enumerate(WRONG):
            with self.subTest(task=task, mutation=i):
                self.assertEqual(verifier.verify(task, source), "FAIL")

    def test_incorrect_constants_for_every_task(self):
        for task, name in verifier._FUNCTIONS.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, f"def {name}(*args): return None"), "FAIL")

    def test_interface_errors(self):
        for task, source in (("P999", ""), (None, ""), ([], ""), ("P001", None),
                             ("P045", "def triangle_area(:"), ("P045", ""),
                             ("P045", "triangle_area = 3"),
                             ("P045", "raise RuntimeError('oops')"),
                             ("P045", "def triangle_area(a,h): raise ValueError()"),
                             ("P045", "def triangle_area(a,h): raise SystemExit(0)"),
                             ("P045", "import os; os._exit(0)")):
            with self.subTest(task=task, source=source):
                self.assertEqual(verifier.verify(task, source), "FAIL")

    def test_printing_and_helpers(self):
        source = '''
import sys
print('x' * 1000000)
print('y' * 1000000, file=sys.stderr)
def helper(x):
    return x / 2
def triangle_area(a,h):
    print('ignored')
    return helper(a*h)
'''
        self.assertEqual(verifier.verify("P045", source), "PASS")

    def test_wrong_types_nonfinite_and_size(self):
        for source in ("def triangle_area(a,h): return float('nan')",
                       "def triangle_area(a,h): return float('inf')",
                       "def triangle_area(a,h): return str(a*h/2)",
                       "def triangle_area(a,h): return True",
                       "def triangle_area(a,h): return 'x' * 200001",
                       "def triangle_area(a,h): return [0] * 20001"):
            self.assertEqual(verifier.verify("P045", source), "FAIL")
        self.assertEqual(verifier.verify("P003", CORRECT["P003"].replace("return True", "return 1").replace("return False", "return 0")), "FAIL")

    def test_timeouts(self):
        for source in ("while True: pass", "def triangle_area(a,h):\n    while True: pass",
                       "import time\ndef triangle_area(a,h): time.sleep(60)"):
            start = time.monotonic()
            self.assertEqual(verifier.verify("P045", source), "FAIL")
            self.assertLess(time.monotonic() - start, 12)

    def test_process_isolation(self):
        source = "import builtins\nbuiltins._grader_test_pollution = 1\n" + CORRECT["P045"]
        self.assertEqual(verifier.verify("P045", source), "PASS")
        import builtins
        self.assertFalse(hasattr(builtins, "_grader_test_pollution"))
        jobs = [("P045", CORRECT["P045"]), ("P148", CORRECT["P148"])] * 4
        with ThreadPoolExecutor(max_workers=4) as executor:
            self.assertEqual(list(executor.map(lambda job: verifier.verify(*job), jobs)), ["PASS"] * 8)

    def test_oracle_spot_checks(self):
        examples = [
            ("P001", ("( ) (( )) (( )( ))",), ["()", "(())", "(()())"]),
            ("P021", ([1., 2., 3., 4., 5.],), [0., .25, .5, .75, 1.]),
            ("P049", (1101, 101), 2),
            ("P068", ([5, 0, 3, 0, 4, 2],), [0, 1]),
            ("P087", ([[1, 1], [], [1, 0, 1]], 1), [(0, 1), (0, 0), (2, 2), (2, 0)]),
            ("P108", ([-19, -91, -11, -123, 0],), 2),
            ("P122", ([-99, -100, 99, 100, 3], 4), 0),
            ("P129", ([[2, 8, 9], [7, 1, 6], [5, 4, 3]], 5), [1, 4, 1, 4, 1]),
            ("P140", (" a  b   c    ",), "_a__b-c-"),
            ("P142", ([-1, -5, 2, -1, -5],), -126),
            ("P148", ("Earth", "Mercury"), ("Venus",)),
            ("P150", (1, 12, 34), 34),
        ]
        for task, args, result in examples:
            self.assertEqual(verifier._oracle(task, args), result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--references", type=Path)
    options = parser.parse_args()
    if options.references:
        for task in verifier._FUNCTIONS:
            result = verifier.verify(task, (options.references / (task + ".py")).read_text())
            print(task, result, flush=True)
            if result != "PASS":
                raise SystemExit(1)
    print(f"Checking {len(CORRECT)} independent correct programs and {len(WRONG)} semantic mutations.", flush=True)
    unittest.main(argv=[__file__], verbosity=2)
