"""Local regression checks; run with python3 -m unittest -v test_verifier."""

import importlib.util
import itertools
import textwrap
import time
import unittest

import verifier


def source(s):
    return textwrap.dedent(s).strip() + "\n"


CORRECT = {
    "P001": source('''
        from typing import List
        def separate_paren_groups(paren_string: str) -> List[str]:
            s = paren_string.replace(' ', '')
            answer, start, depth = [], 0, 0
            for i, char in enumerate(s):
                depth += 1 if char == '(' else -1
                if depth == 0:
                    answer.append(s[start:i+1])
                    start = i+1
            return answer
    '''),
    "P003": source('''
        def below_zero(operations):
            balance = 0
            for value in operations:
                balance += value
                if balance < 0:
                    return True
            return False
    '''),
    "P021": source('''
        def rescale_to_unit(numbers):
            a, b = sorted(numbers)[::len(numbers)-1]
            return [(x-a)/(b-a) for x in numbers]
    '''),
    "P044": source('''
        def change_base(x, base):
            if x < base:
                return str(x)
            return change_base(x // base, base) + str(x % base)
    '''),
    "P045": "def triangle_area(a, h): return a * h / 2\n",
    "P049": source('''
        def modp(n, p):
            answer = 1 % p
            for _ in range(n):
                answer = answer * 2 % p
            return answer
    '''),
    "P051": source('''
        import re
        def remove_vowels(text):
            return re.sub('[aeiouAEIOU]', '', text)
    '''),
    "P068": source('''
        def pluck(arr):
            evens = [v for v in arr if v % 2 == 0]
            if not evens:
                return []
            v = min(evens)
            return [v, arr.index(v)]
    '''),
    "P079": "def decimal_to_binary(decimal): return 'db' + bin(decimal)[2:] + 'db'\n",
    "P087": source('''
        def get_row(lst, x):
            coordinates = []
            for i, row in enumerate(lst):
                for j, value in enumerate(row):
                    if value == x:
                        coordinates.append((i,j))
            return sorted(coordinates, key=lambda point: (point[0], -point[1]))
    '''),
    "P091": source('''
        def is_bored(S):
            return sum(part.strip().startswith('I ')
                       for part in S.replace('?', '.').replace('!', '.').split('.'))
    '''),
    "P097": "def multiply(a,b): return (abs(a)%10)*(abs(b)%10)\n",
    "P108": source('''
        def count_nums(arr):
            answer = 0
            for x in arr:
                n, total = abs(x), 0
                while n >= 10:
                    total += n % 10
                    n //= 10
                total += -n if x < 0 else n
                answer += total > 0
            return answer
    '''),
    "P117": source('''
        def select_words(s,n):
            return [word for word in s.split()
                    if len([c for c in word.lower() if c not in 'aeiou']) == n]
    '''),
    "P122": "def add_elements(arr,k): return sum(x for x in arr[:k] if abs(x)<100)\n",
    "P129": source('''
        def minPath(grid,k):
            n = len(grid)
            row, col = next((r,c) for r in range(n) for c in range(n) if grid[r][c] == 1)
            answer = []
            for _ in range(k):
                answer.append(grid[row][col])
                _, row, col = min((grid[r][c],r,c) for r,c in
                                 ((row-1,col),(row+1,col),(row,col-1),(row,col+1))
                                 if 0 <= r < n and 0 <= c < n)
            return answer
    '''),
    "P140": source('''
        def fix_spaces(text):
            answer, i = '', 0
            while i < len(text):
                if text[i] != ' ':
                    answer += text[i]
                    i += 1
                    continue
                j = i
                while j < len(text) and text[j] == ' ':
                    j += 1
                answer += '-' if j-i >= 3 else '_' * (j-i)
                i = j
            return answer
    '''),
    "P142": source('''
        def sum_squares(lst):
            answer = 0
            for i, x in enumerate(lst):
                if i % 3 == 0:
                    answer += x*x
                elif i % 4 == 0:
                    answer += x*x*x
                else:
                    answer += x
            return answer
    '''),
    "P148": source('''
        def bf(planet1,planet2):
            planets = ['Mercury','Venus','Earth','Mars','Jupiter','Saturn','Uranus','Neptune']
            try:
                a, b = planets.index(planet1), planets.index(planet2)
            except ValueError:
                return ()
            return tuple(planets[min(a,b)+1:max(a,b)])
    '''),
    "P150": source('''
        def x_or_y(n,x,y):
            if n < 2:
                return y
            for d in range(2,n):
                if n % d == 0:
                    return y
            return x
    '''),
}


class VerifierTests(unittest.TestCase):
    def test_correct_every_task(self):
        for task, code in CORRECT.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, code), "PASS")

    def test_wrong_every_task(self):
        wrong = {
            "P001": "def separate_paren_groups(s): return s.split()",
            "P003": "def below_zero(a): return sum(a)<0",
            "P021": "def rescale_to_unit(a): return sorted((x-min(a))/(max(a)-min(a)) for x in a)",
            "P044": CORRECT["P044"].replace("if x < base:", "if x == 0: return ''\n    if x < base:"),
            "P045": "def triangle_area(a,h): return a*h//2",
            "P049": "def modp(n,p): return 1 if n==0 else pow(2,n,p)",
            "P051": "def remove_vowels(s): return ''.join(c for c in s if c.lower() not in 'aeiouy')",
            "P068": "def pluck(a): return [min(a), a.index(min(a))] if a else []",
            "P079": "def decimal_to_binary(n): return 'db'+(bin(n)[2:] if n else '')+'db'",
            "P087": CORRECT["P087"].replace("-point[1]", "point[1]"),
            "P091": CORRECT["P091"].replace(".startswith('I ')", ".startswith('I')"),
            "P097": "def multiply(a,b): return (a%10)*(b%10)",
            "P108": "def count_nums(a): return sum(x>0 for x in a)",
            "P117": CORRECT["P117"].replace("'aeiou'", "'aeiouy'"),
            "P122": "def add_elements(a,k): return sum(x for x in a[:k] if len(str(x))<=2)",
            "P129": "def minPath(g,k): return [1 if i%2==0 else 2 for i in range(k)]",
            "P140": "def fix_spaces(s): return s.replace(' ', '_')",
            "P142": CORRECT["P142"].replace("answer = 0", "answer = 0.0"),
            "P148": CORRECT["P148"].replace("min(a,b)+1", "min(a,b)"),
            "P150": CORRECT["P150"].replace("if n < 2:", "if n == 1:"),
        }
        for task, code in wrong.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, code), "FAIL")

    def test_more_semantic_mutants(self):
        wrong = [
            ("P003", CORRECT["P003"].replace("balance < 0", "balance <= 0")),
            ("P021", "def rescale_to_unit(a): return [(x-min(a))/max(a) for x in a]"),
            ("P049", "def modp(n,p): return pow(2,n%(p-1),p) if p>1 else 0"),
            ("P051", "def remove_vowels(s): return ''.join(c for c in s if c not in 'aeiou')"),
            ("P051", CORRECT["P051"].replace("'', text)", "'', text).strip()")),
            ("P068", CORRECT["P068"].replace("arr.index(v)", "len(arr)-1-arr[::-1].index(v)")),
            ("P087", CORRECT["P087"].replace("coordinates.append((i,j))", "coordinates.append([i,j])")),
            ("P091", CORRECT["P091"].replace("part.strip()", "part")),
            ("P091", CORRECT["P091"].replace("part.strip()", "part.strip().lower()").replace("'I '", "'i '")),
            ("P091", CORRECT["P091"].replace(".split('.')", ".split('. ')")),
            ("P097", "def multiply(a,b): return abs(a*b)%10"),
            ("P108", "def count_nums(a): return sum(sum(map(int,str(abs(x))))>0 for x in a)"),
            ("P117", CORRECT["P117"].replace("word.lower()", "word")),
            ("P122", "def add_elements(a,k): return sum(x for x in a if abs(x)<100)"),
            ("P122", "def add_elements(a,k): return sum(x for x in a[:k-1] if abs(x)<100)"),
            ("P129", CORRECT["P129"].replace("range(k):", "range(k+1):")),
            ("P140", CORRECT["P140"].replace("j-i >= 3", "j-i >= 2")),
            ("P140", "import re\ndef fix_spaces(s): return re.sub(r'\\s+',lambda m:'-' if len(m[0])>2 else '_'*len(m[0]),s)"),
            ("P142", "def sum_squares(a): return sum(x**(3 if i%4==0 else 2 if i%3==0 else 1) for i,x in enumerate(a))"),
            ("P148", CORRECT["P148"].replace("return tuple(", "return list(")),
            ("P150", "def x_or_y(n,x,y): return x if n>=2 and (n==2 or n%2) else y"),
        ]
        for i, (task, code) in enumerate(wrong):
            with self.subTest(index=i, task=task):
                self.assertEqual(verifier.verify(task, code), "FAIL")

    def test_tolerance_and_equality(self):
        cases = [
            ("P003", CORRECT["P003"].replace("return True", "return 1").replace("return False", "return 0"), "PASS"),
            ("P097", "def multiply(a,b): return float((abs(a)%10)*(abs(b)%10))", "PASS"),
            ("P045", "def triangle_area(a,h): return a*h/2+0.0000005", "PASS"),
            ("P045", "def triangle_area(a,h): return a*h/2+0.000002", "FAIL"),
            ("P045", "def triangle_area(a,h): return float('nan')", "FAIL"),
            ("P045", "def triangle_area(a,h): return float('inf')", "FAIL"),
            ("P021", CORRECT["P021"].replace("(x-a)/(b-a)", "(x-a)/(b-a)+0.0000005"), "PASS"),
            ("P021", CORRECT["P021"].replace("(x-a)/(b-a)", "(x-a)/(b-a)+0.000002"), "FAIL"),
            ("P021", "def rescale_to_unit(a): return tuple((x-min(a))/(max(a)-min(a)) for x in a)", "FAIL"),
            ("P021", "def rescale_to_unit(a): return [float('nan')]*len(a)", "FAIL"),
        ]
        for task, code, expected in cases:
            with self.subTest(task=task, code=code):
                self.assertEqual(verifier.verify(task, code), expected)

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "numpy unavailable locally")
    def test_numpy(self):
        self.assertEqual(verifier.verify("P021", source('''
            import numpy as np
            def rescale_to_unit(a):
                x = np.array(a)
                return (x-x.min())/(x.max()-x.min())
        ''')), "FAIL")
        self.assertEqual(verifier.verify("P021", source('''
            import numpy as np
            def rescale_to_unit(a):
                x = np.array(a)
                return ((x-x.min())/(x.max()-x.min())).tolist()
        ''')), "PASS")
        self.assertEqual(verifier.verify("P097", source('''
            import numpy as np
            def multiply(a,b): return np.int64((abs(a)%10)*(abs(b)%10))
        ''')), "PASS")

    def test_execution_contract(self):
        correct = CORRECT["P097"]
        wrong = ["", "def other(a,b): return 0", "multiply = 12", "def multiply(: pass",
                 "```python\n" + correct + "```", "Here is the answer:\n" + correct,
                 correct + "raise ValueError('top level')", correct + "raise SystemExit(0)",
                 "import os\nos._exit(0)", "def multiply(a,b): raise RuntimeError()",
                 "def multiply(a,b): raise KeyboardInterrupt()",
                 "def multiply(a: List[int],b): return (abs(a)%10)*(abs(b)%10)"]
        for code in wrong:
            with self.subTest(code=code):
                self.assertEqual(verifier.verify("P097", code), "FAIL")
        self.assertEqual(verifier.verify("P097", correct + "\nif __name__ == '__main__': raise Exception()"), "PASS")
        self.assertEqual(verifier.verify("P097", "print('noise'*100000)\n" + correct), "PASS")
        self.assertEqual(verifier.verify("P097", "from typing import List\n" + correct.replace("(a,b)", "(a: List[int],b)")), "PASS")
        self.assertEqual(verifier.verify("P003", source('''
            def below_zero(operations):
                balance = 0
                while operations:
                    balance += operations.pop(0)
                    if balance < 0:
                        return True
                return False
        ''')), "PASS")
        self.assertEqual(verifier.verify("P097", source('''
            calls = 0
            def multiply(a,b):
                global calls
                calls += 1
                return (abs(a)%10)*(abs(b)%10) if calls==1 else -1
        ''')), "FAIL")
        for task, code in ((None, correct), ([], correct), ("P999", correct), ("P097", None)):
            self.assertEqual(verifier.verify(task, code), "FAIL")

    def test_hangs_are_bounded(self):
        for code in ("while True: pass", "def multiply(a,b):\n    while True: pass",
                     source('''
                         class Result:
                             def __eq__(self, other):
                                 while True: pass
                         def multiply(a,b): return Result()
                     ''')):
            start = time.monotonic()
            self.assertEqual(verifier.verify("P097", code), "FAIL")
            self.assertLess(time.monotonic() - start, 6)

    def test_frozen_domains(self):
        for task in verifier._NAMES:
            cases = verifier._cases(task)
            verifier._cases.cache_clear()
            self.assertEqual(cases, verifier._cases(task))
            for args, expected in cases:
                for value in args:
                    if isinstance(value, str):
                        self.assertLessEqual(len(value), 650)
                        self.assertNotIn('\N{NO-BREAK SPACE}', value)
                        if task not in ("P051", "P140"):
                            self.assertTrue(value.isascii())
                            self.assertFalse(any(c in value for c in '\t\n\r'))
                    if isinstance(value, list) and task not in ("P087", "P129"):
                        self.assertLessEqual(len(value), 70)
                if task == "P001":
                    self.assertNotEqual(args[0], ' ' * len(args[0]) if args[0] else None)
                    depth = 0
                    for c in args[0]:
                        depth += (c == '(') - (c == ')')
                        self.assertTrue(0 <= depth <= 18)
                    self.assertEqual(depth, 0)
                elif task == "P021":
                    self.assertGreaterEqual(len(args[0]), 2)
                    self.assertLess(min(args[0]), max(args[0]))
                elif task == "P044":
                    self.assertTrue(args[0] >= 0 and 2 <= args[1] <= 9)
                    self.assertEqual(int(expected, args[1]), args[0])
                elif task == "P049":
                    self.assertTrue(0 <= args[0] <= 1048576 and 1 <= args[1] <= 1048576)
                elif task == "P068":
                    self.assertTrue(all(x >= 0 for x in args[0]))
                elif task == "P087":
                    self.assertLessEqual(len(args[0]), 8)
                    self.assertTrue(all(len(row) <= 14 for row in args[0]))
                elif task == "P091":
                    for sentence in verifier.re.split(r'[.?!]', args[0]):
                        self.assertFalse(sentence.strip().startswith(('I,', "I'm")))
                elif task == "P117":
                    self.assertTrue(all(c.isalpha() or c == ' ' for c in args[0]))
                    self.assertGreaterEqual(args[1], 0)
                elif task == "P122":
                    self.assertTrue(1 <= args[1] <= len(args[0]) <= 70)
                elif task == "P129":
                    grid, k = args
                    self.assertTrue(2 <= len(grid) <= 5 and 1 <= k <= 25)
                    self.assertTrue(all(len(row) == len(grid) for row in grid))
                    self.assertEqual(sorted(sum(grid, [])), list(range(1, len(grid)**2 + 1)))
                elif task == "P150":
                    self.assertTrue(-101 <= args[0] <= 7921)

    def test_path_oracle_with_exhaustive_walks(self):
        def walks(grid, r, c, k):
            if k == 1:
                return [(grid[r][c],)]
            result = []
            for a, b in ((r-1,c),(r+1,c),(r,c-1),(r,c+1)):
                if 0 <= a < len(grid) and 0 <= b < len(grid):
                    result.extend((grid[r][c],) + tail for tail in walks(grid,a,b,k-1))
            return result
        for values in itertools.permutations(range(1, 5)):
            grid = [list(values[:2]), list(values[2:])]
            for k in range(1, 7):
                expected = min(walk for r in range(2) for c in range(2)
                               for walk in walks(grid,r,c,k))
                self.assertEqual(verifier._path_reference(grid,k), list(expected))


if __name__ == "__main__":
    unittest.main()
