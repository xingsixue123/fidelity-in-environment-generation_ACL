"""Local regression checks. Run with: python3 -m unittest -v test_verifier"""

import itertools
import math
import textwrap
import time
import unittest
from unittest.mock import patch

import verifier


# Implementations written independently of the grader's case-generation code.
CORRECT = {
    "P001": '''
        def separate_paren_groups(s):
            s = s.replace(' ', '')
            out, start, depth = [], 0, 0
            for i, c in enumerate(s):
                depth += 1 if c == '(' else -1
                if depth == 0:
                    out.append(s[start:i+1])
                    start = i+1
            return out
    ''',
    "P003": '''
        def below_zero(operations):
            balance = 0
            for operation in operations:
                balance += operation
                if balance < 0:
                    return True
            return False
    ''',
    "P021": '''
        def rescale_to_unit(numbers):
            a, b = sorted(numbers)[0], sorted(numbers)[-1]
            return [(x-a)/(b-a) for x in numbers]
    ''',
    "P044": '''
        def change_base(x, base):
            if x == 0: return '0'
            result = ''
            while x:
                result = str(x % base) + result
                x //= base
            return result
    ''',
    "P045": '''
        def triangle_area(a, h):
            return a * (h / 2)
    ''',
    "P049": '''
        def modp(n, p):
            answer = 1 % p
            for i in range(n):
                answer = (answer * 2) % p
            return answer
    ''',
    "P051": '''
        import re
        def remove_vowels(text):
            return re.sub('[aeiouAEIOU]', '', text)
    ''',
    "P068": '''
        def pluck(arr):
            best = None
            for i, n in enumerate(arr):
                if n % 2 == 0 and (best is None or n < best[0]):
                    best = [n, i]
            return [] if best is None else best
    ''',
    "P079": '''
        def decimal_to_binary(decimal):
            return 'db' + bin(decimal)[2:] + 'db'
    ''',
    "P087": '''
        def get_row(lst, x):
            coordinates = [(i, j) for i, row in enumerate(lst)
                           for j, value in enumerate(row) if value == x]
            return sorted(coordinates, key=lambda p: (p[0], -p[1]))
    ''',
    "P091": '''
        def is_bored(S):
            parts = S.replace('?', '.').replace('!', '.').split('.')
            total = 0
            for part in parts:
                tokens = part.split()
                total += bool(tokens) and tokens[0] == 'I'
            return total
    ''',
    "P097": '''
        def multiply(a, b):
            return int(str(a)[-1]) * int(str(b)[-1])
    ''',
    "P108": '''
        def count_nums(arr):
            count = 0
            for x in arr:
                negative = x < 0
                x = abs(x)
                digit_sum = 0
                while x >= 10:
                    digit_sum += x % 10
                    x //= 10
                digit_sum += -x if negative else x
                if digit_sum > 0:
                    count += 1
            return count
    ''',
    "P117": '''
        def select_words(s, n):
            consonants = set('bcdfghjklmnpqrstvwxyz')
            return [w for w in s.split() if sum(c in consonants for c in w.lower()) == n]
    ''',
    "P122": '''
        def add_elements(arr, k):
            total = 0
            for index in range(k):
                if -99 <= arr[index] <= 99:
                    total += arr[index]
            return total
    ''',
    "P129": '''
        def minPath(grid, k):
            n = len(grid)
            for r in range(n):
                for c in range(n):
                    if grid[r][c] == 1:
                        adjacent = []
                        if r: adjacent.append(grid[r-1][c])
                        if c: adjacent.append(grid[r][c-1])
                        if r+1 < n: adjacent.append(grid[r+1][c])
                        if c+1 < n: adjacent.append(grid[r][c+1])
                        neighbor = min(adjacent)
            return [1 if i % 2 == 0 else neighbor for i in range(k)]
    ''',
    "P140": '''
        import itertools
        def fix_spaces(text):
            parts = []
            for is_space, group in itertools.groupby(text, key=lambda c: c == ' '):
                run = ''.join(group)
                parts.append(('-' if len(run) >= 3 else '_' * len(run)) if is_space else run)
            return ''.join(parts)
    ''',
    "P142": '''
        def sum_squares(lst):
            values = list(lst)
            for i in range(len(values)):
                if i % 3 == 0:
                    values[i] = values[i] ** 2
                elif i % 4 == 0:
                    values[i] = values[i] ** 3
            return sum(values)
    ''',
    "P148": '''
        def bf(planet1, planet2):
            planets = ('Mercury', 'Venus', 'Earth', 'Mars', 'Jupiter', 'Saturn', 'Uranus', 'Neptune')
            try:
                i, j = planets.index(planet1), planets.index(planet2)
            except ValueError:
                return ()
            return tuple(p for index, p in enumerate(planets) if min(i,j) < index < max(i,j))
    ''',
    "P150": '''
        def x_or_y(n, x, y):
            if n < 2: return y
            d = 2
            while d*d <= n:
                if n % d == 0: return y
                d += 1
            return x
    ''',
}
CORRECT = {task: textwrap.dedent(source) for task, source in CORRECT.items()}


def mutations():
    replacements = {
        "P001": [("s.replace(' ', '')", "s"), ("depth == 0", "c == ')'")],
        "P003": [("balance < 0", "balance <= 0"), ("balance = 0", "balance = 1")],
        "P021": [("for x in numbers", "for x in sorted(numbers)"),
                 ("(x-a)/(b-a)", "x/(b-a)")],
        "P044": [("return '0'", "return ''"), ("str(x % base) + result", "result + str(x % base)")],
        "P045": [("a * (h / 2)", "a * h"), ("a * (h / 2)", "a * h // 2")],
        "P049": [("answer = 1 % p", "answer = 1"), ("range(n)", "range(n+1)")],
        "P051": [("[aeiouAEIOU]", "[aeiou]"), ("[aeiouAEIOU]", "[aeiouyAEIOUY]"),
                 ("'', text)", "'', text.strip())")],
        "P068": [("n < best[0]", "n <= best[0]"), ("n % 2 == 0", "n % 2 == 0 and n > 0")],
        "P079": [("bin(decimal)[2:]", "bin(decimal)"),
                 ("bin(decimal)[2:]", "bin(decimal)[2:] if decimal else ''")],
        "P087": [("(p[0], -p[1])", "(p[0], p[1])"), ("[(i, j)", "[[i, j]")],
        "P091": [("tokens[0] == 'I'", "tokens[0].startswith('I')"),
                 ("tokens[0] == 'I'", "'I' in tokens")],
        "P097": [("int(str(a)[-1]) * int(str(b)[-1])", "(a % 10) * (b % 10)"),
                 ("int(str(a)[-1]) * int(str(b)[-1])", "a * b")],
        "P108": [("digit_sum > 0", "digit_sum >= 0"),
                 ("-x if negative else x", "x"), ("for x in arr", "for x in set(arr)")],
        "P117": [("w.lower()", "w"), ("bcdfghjklmnpqrstvwxyz", "bcdfghjklmnpqrstvwxz"),
                 ("s.split()", "s.split(' ')")],
        "P122": [("-99 <= arr[index] <= 99", "len(str(arr[index])) <= 2"),
                 ("-99 <= arr[index] <= 99", "-100 <= arr[index] <= 100"),
                 ("range(k)", "range(len(arr))")],
        "P129": [("neighbor = min(adjacent)", "neighbor = 2"),
                 ("range(k)", "range(k+1)"), ("min(adjacent)", "max(adjacent)")],
        "P140": [("len(run) >= 3", "len(run) >= 2"),
                 ("c == ' '", "c.isspace()"), ("'_' * len(run)", "'_'")],
        "P142": [("elif i % 4", "if i % 4"), ("i % 3", "(i+1) % 3"),
                 ("values[i] ** 3", "values[i] ** 2")],
        "P148": [("return tuple(p", "return list(p"),
                 ("min(i,j) < index < max(i,j)", "min(i,j) <= index <= max(i,j)"),
                 ("planets.index(planet1), planets.index(planet2)",
                  "planets.index(planet1.title()), planets.index(planet2.title())")],
        "P150": [("n < 2", "n < 1"), ("d*d <= n", "d*d < n"),
                 ("if n < 2: return y", "n = abs(n)\n    if n < 2: return y")],
    }
    for task, changes in replacements.items():
        for old, new in changes:
            assert old in CORRECT[task], (task, old)
            yield task, old + " -> " + new, CORRECT[task].replace(old, new)
    extras = {
        "P001": "def separate_paren_groups(s): return s.split()",
        "P003": "def below_zero(operations): return sum(operations) < 0",
        "P021": "def rescale_to_unit(numbers): return [round((x-min(numbers))/(max(numbers)-min(numbers)), 4) for x in numbers]",
        "P044": "def change_base(x, base): return str(x)",
        "P049": "def modp(n,p): return pow(2, n % (p-1), p) if p > 1 else 0",
        "P068": "def pluck(arr): return [min(arr), arr.index(min(arr))] if arr else []",
        "P091": "import re\ndef is_bored(S): return sum(s.strip().startswith('I ') for s in re.split('[.?!]', S))",
        "P108": "def count_nums(arr): return sum(n > 0 for n in arr)",
        "P129": "def minPath(grid,k): return sorted(x for row in grid for x in row)[:k]",
        "P140": "def fix_spaces(text): return text.replace(' ', '_')",
        "P142": "def sum_squares(lst): return sum(x*x for x in lst)",
        "P148": "def bf(a,b): return ()",
        "P150": "def x_or_y(n,x,y): return x if n == 2 or n > 2 and n % 2 else y",
    }
    for task, source in extras.items():
        yield task, "extra mutant", source


class GraderTests(unittest.TestCase):
    def test_correct_all_tasks(self):
        for task, source in CORRECT.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, source), "PASS")

    def test_mutants(self):
        for task, label, source in mutations():
            with self.subTest(task=task, mutation=label):
                # Ensure rejection really tests an algorithmic mistake, not bad syntax.
                compile(source, "mutant", "exec")
                self.assertEqual(verifier.verify(task, source), "FAIL")

    def test_constant_answers(self):
        for task, name in verifier.FUNCTIONS.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, f"def {name}(*args): return None"), "FAIL")

    def test_process_failures(self):
        bad_programs = [
            "invalid Python !", "pass", "triangle_area = 7",
            "raise RuntimeError('import failure')",
            "def triangle_area(a,h): raise ValueError('call failure')",
            "def triangle_area(a,h): raise SystemExit(0)",
            "import os; os._exit(0)",
            "print('PASS')\ndef triangle_area(a,h): return 0",
            "def triangle_area(a,h): return float('nan')",
            "def triangle_area(a,h): return float('inf')",
            "def triangle_area(a,h): return True",
            "class Pretend:\n def __eq__(self,other): return True\ndef triangle_area(a,h): return Pretend()",
            "def triangle_area(a,h): return 'x' * 1100000",
            "def triangle_area(a,h): return [0] * 100001",
            "data = bytearray(2 * 1024**3)\ndef triangle_area(a,h): return a*h/2",
        ]
        for code in bad_programs:
            with self.subTest(code=code[:70]):
                self.assertEqual(verifier.verify("P045", code), "FAIL")
        self.assertEqual(verifier.verify("P003", "def below_zero(xs): return int(any(sum(xs[:i])<0 for i in range(1,len(xs)+1)))"), "FAIL")

    def test_timeout_and_recovery(self):
        programs = [
            "while True: pass",
            "import time\ndef triangle_area(a,h): time.sleep(60)",
            "while True: print('x' * 10000)",
        ]
        with patch.object(verifier, "_WALL_SECONDS", 0.4):
            for code in programs:
                start = time.monotonic()
                self.assertEqual(verifier.verify("P045", code), "FAIL")
                self.assertLess(time.monotonic() - start, 3)
        self.assertEqual(verifier.verify("P045", CORRECT["P045"]), "PASS")

    def test_permitted_program_features(self):
        code = r'''
import os
from dataclasses import dataclass
@dataclass
class Pair:
    a: float
    b: float
if __name__ == '__main__':
    def triangle_area(a,h):
        print('normal output')
        os.write(2, b'native stderr\n')
        p = Pair(a,h)
        return p.a*p.b/2
'''
        self.assertEqual(verifier.verify("P045", code), "PASS")
        mutating = '''
def rescale_to_unit(numbers):
    lo, hi = min(numbers), max(numbers)
    for i, x in enumerate(numbers): numbers[i] = (x-lo)/(hi-lo)
    return numbers
'''
        self.assertEqual(verifier.verify("P021", mutating), "PASS")
        self.assertEqual(verifier.verify("P049", "def modp(n,p): return (2**n) % p"), "PASS")

    def test_invalid_api_arguments(self):
        for task, code in (("P000", ""), (None, ""), ([], ""), ("P045", None), ("P045", b"pass")):
            self.assertEqual(verifier.verify(task, code), "FAIL")
        self.assertEqual(verifier.verify("P045", " " * (verifier._MAX_SOURCE_CHARS + 1)), "FAIL")

    def test_path_oracle_against_enumeration(self):
        def paths(grid, row, col, k):
            if k == 1:
                yield (grid[row][col],)
                return
            for r, c in ((row-1,col), (row+1,col), (row,col-1), (row,col+1)):
                if 0 <= r < len(grid) and 0 <= c < len(grid):
                    for suffix in paths(grid, r, c, k-1):
                        yield (grid[row][col],) + suffix
        grids = [[list(p[:2]), list(p[2:])] for p in itertools.permutations(range(1,5))]
        grids += [[[5,9,3], [4,1,6], [7,8,2]], [[2,4,7], [3,9,8], [6,5,1]]]
        for grid in grids:
            for k in range(1, 7):
                expected = min(path for r in range(len(grid)) for c in range(len(grid))
                               for path in paths(grid,r,c,k))
                self.assertEqual(verifier._answer("P129", [grid,k]), list(expected))

    def test_suite_domains_and_oracle_invariants(self):
        for task in verifier.FUNCTIONS:
            cases, answers = verifier._suite(task)
            self.assertGreater(len(cases), 100)
            self.assertEqual(len(cases), len(answers))
            for args, answer in zip(cases, answers):
                if task == "P001":
                    self.assertEqual(''.join(answer), args[0].replace(' ', ''))
                    for group in answer:
                        sums = list(itertools.accumulate(1 if c == '(' else -1 for c in group))
                        self.assertEqual(sums[-1], 0)
                        self.assertTrue(all(x > 0 for x in sums[:-1]))
                elif task == "P021":
                    self.assertGreaterEqual(len(args[0]), 2)
                    self.assertLess(min(args[0]), max(args[0]))
                    self.assertTrue(all(math.isfinite(x) for x in args[0]))
                    self.assertEqual(min(answer), 0)
                    self.assertEqual(max(answer), 1)
                elif task == "P044":
                    self.assertEqual(int(answer, args[1]), args[0])
                elif task == "P068":
                    self.assertLessEqual(len(args[0]), 10000)
                    self.assertTrue(all(type(x) is int and x >= 0 for x in args[0]))
                elif task == "P117":
                    self.assertTrue(all(c.isascii() and (c.isalpha() or c == ' ') for c in args[0]))
                    self.assertGreaterEqual(args[1], 0)
                elif task == "P122":
                    self.assertTrue(1 <= len(args[0]) <= 100)
                    self.assertTrue(1 <= args[1] <= len(args[0]))
                elif task == "P129":
                    grid, k = args
                    n = len(grid)
                    self.assertGreaterEqual(n, 2)
                    self.assertTrue(all(len(row) == n for row in grid))
                    self.assertEqual(sorted(x for row in grid for x in row), list(range(1,n*n+1)))
                    self.assertEqual(len(answer), k)


if __name__ == "__main__":
    unittest.main(verbosity=2)
