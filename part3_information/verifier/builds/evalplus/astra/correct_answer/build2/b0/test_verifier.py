"""Run with python3 test_verifier.py [--references /path/to/ref_A]."""

import argparse
import itertools
import math
from pathlib import Path
import time
import unittest

import verifier


CORRECT = {
    "P001": '''def separate_paren_groups(s):
    out, group, depth = [], '', 0
    for ch in s:
        if ch == ' ': continue
        group += ch
        depth += 1 if ch == '(' else -1
        if depth == 0:
            out.append(group)
            group = ''
    return out
''',
    "P003": '''def below_zero(operations):
    balance = 0
    for value in operations:
        balance += value
        if balance < 0: return True
    return False
''',
    "P021": '''def rescale_to_unit(numbers):
    a, b = min(numbers), max(numbers)
    return [(v-a)/(b-a) for v in numbers]
''',
    "P044": '''def change_base(x, base):
    if x < base: return str(x)
    return change_base(x // base, base) + str(x % base)
''',
    "P045": 'def triangle_area(a, h): return a / 2 * h\n',
    "P049": '''def modp(n, p):
    result = 1 % p
    for _ in range(n): result = (result * 2) % p
    return result
''',
    "P051": '''def remove_vowels(text):
    return ''.join(c for c in text if c not in 'aeiouAEIOU')
''',
    "P068": '''def pluck(arr):
    best = None
    for i, v in enumerate(arr):
        if v % 2 == 0 and (best is None or v < best[0]): best = [v, i]
    return [] if best is None else best
''',
    "P079": '''def decimal_to_binary(decimal):
    return 'db' + bin(decimal)[2:] + 'db'
''',
    "P087": '''def get_row(lst, x):
    return sorted([(r,c) for r,row in enumerate(lst) for c,v in enumerate(row) if v == x],
                  key=lambda p: (p[0], -p[1]))
''',
    "P091": '''def is_bored(S):
    for ch in '?!': S = S.replace(ch, '.')
    return sum(s.strip().split(' ')[0] == 'I' for s in S.split('.'))
''',
    "P097": '''def multiply(a, b):
    return int(str(a)[-1]) * int(str(b)[-1])
''',
    "P108": '''def count_nums(arr):
    count = 0
    for number in arr:
        rest, total = abs(number), 0
        while rest >= 10:
            rest, digit = divmod(rest, 10)
            total += digit
        total += -rest if number < 0 else rest
        if total > 0: count += 1
    return count
''',
    "P117": '''def select_words(s, n):
    consonants = set('bcdfghjklmnpqrstvwxyz')
    return [w for w in s.split() if sum(c.lower() in consonants for c in w) == n]
''',
    "P122": '''def add_elements(arr, k):
    return sum(v for v in arr[:k] if len(str(abs(v))) <= 2)
''',
    "P129": '''def minPath(grid, k):
    n = len(grid)
    r,c = min(((r,c) for r in range(n) for c in range(n)), key=lambda p: grid[p[0]][p[1]])
    out = []
    for _ in range(k):
        out.append(grid[r][c])
        r,c = min(((rr,cc) for rr,cc in ((r-1,c),(r+1,c),(r,c-1),(r,c+1))
                   if 0 <= rr < n and 0 <= cc < n), key=lambda p: grid[p[0]][p[1]])
    return out
''',
    "P140": '''import itertools
def fix_spaces(text):
    result = ''
    for ch, run in itertools.groupby(text):
        n = len(list(run))
        result += ('-' if n > 2 else '_' * n) if ch == ' ' else ch * n
    return result
''',
    "P142": '''def sum_squares(lst):
    result = sum(lst)
    for i in range(0, len(lst), 3): result += lst[i]**2 - lst[i]
    for i in range(0, len(lst), 4):
        if i % 3: result += lst[i]**3 - lst[i]
    return result
''',
    "P148": '''def bf(planet1, planet2):
    planets = 'Mercury Venus Earth Mars Jupiter Saturn Uranus Neptune'.split()
    if planet1 not in planets or planet2 not in planets: return ()
    a, b = sorted([planets.index(planet1), planets.index(planet2)])
    return tuple(planets[i] for i in range(a+1, b))
''',
    "P150": '''def x_or_y(n, x, y):
    if n < 2: return y
    d = 2
    while d*d <= n:
        if n % d == 0: return y
        d += 1
    return x
''',
}


# These short, deliberately wrong implementations cover distinct mistakes.
WRONG = {
    "P001": [
        "def separate_paren_groups(s): return [s.replace(' ', '')]",
        "def separate_paren_groups(s): return s.split()",
        CORRECT["P001"].replace("return out", "return sorted(out)"),
        CORRECT["P001"].replace("return out", "return list(dict.fromkeys(out))"),
    ],
    "P003": [
        "def below_zero(operations): return sum(operations) < 0",
        "def below_zero(operations): return any(x < 0 for x in operations)",
        CORRECT["P003"].replace("balance < 0", "balance <= 0"),
        CORRECT["P003"].replace("in operations:", "in operations[1:]:"),
    ],
    "P021": [
        "def rescale_to_unit(numbers): return [x / max(numbers) for x in numbers]",
        CORRECT["P021"].replace("in numbers]", "in sorted(numbers)]"),
        CORRECT["P021"].replace("/(b-a)", "/(b-a+1)"),
        CORRECT["P021"].replace("return [(v-a)", "return [(b-v)"),
    ],
    "P044": [
        "def change_base(x, base): return bin(x)[2:]",
        CORRECT["P044"].replace("if x < base:", "if x == 0: return ''\n    if x < base:"),
        "def change_base(x, base): return str(x)",
        CORRECT["P044"].replace("return change_base(x // base, base) + str(x % base)",
                                "return str(x % base) + change_base(x // base, base)"),
    ],
    "P045": [
        "def triangle_area(a, h): return a * h",
        "def triangle_area(a, h): return a * h // 2",
        "def triangle_area(a, h): return (a+h) / 2",
        "def triangle_area(a, h): return 7.5",
    ],
    "P049": [
        "def modp(n, p): return (2 ^ n) % p",
        "def modp(n, p): return (2 * n) % p",
        "def modp(n, p): return pow(2, n+1, p)",
        "def modp(n, p): return 1 if n == 0 else pow(2,n,p)",
    ],
    "P051": [
        CORRECT["P051"].replace("aeiouAEIOU", "aeiou"),
        CORRECT["P051"].replace("aeiouAEIOU", "aeiouAEIOUyY"),
        CORRECT["P051"].replace("in text if", "in text.lower() if"),
        CORRECT["P051"].replace("in text if", "in text.strip() if"),
    ],
    "P068": [
        "def pluck(arr): return next(([v,i] for i,v in enumerate(arr) if v%2==0), [])",
        CORRECT["P068"].replace("v < best[0]", "v <= best[0]"),
        CORRECT["P068"].replace("v % 2 == 0", "v and v % 2 == 0"),
        "def pluck(arr):\n    v = min(arr) if arr else 1\n    return [v, arr.index(v)] if v%2==0 else []",
    ],
    "P079": [
        "def decimal_to_binary(decimal): return bin(decimal)[2:]",
        "def decimal_to_binary(decimal): return 'db'+bin(decimal)+'db'",
        "def decimal_to_binary(decimal): return 'db'+(bin(decimal)[2:] if decimal else '')+'db'",
        "def decimal_to_binary(decimal): return 'db'+format(decimal,'08b')+'db'",
    ],
    "P087": [
        CORRECT["P087"].replace("(p[0], -p[1])", "(p[0], p[1])"),
        CORRECT["P087"].replace("(p[0], -p[1])", "(-p[0], -p[1])"),
        CORRECT["P087"].replace("[(r,c)", "[[r,c]"),
        "def get_row(lst, x): return [(i,row.index(x)) for i,row in enumerate(lst) if x in row]",
    ],
    "P091": [
        "def is_bored(S): return S.count('I ')",
        "def is_bored(S): return sum(s.strip().startswith('I ') for s in S.split('.'))",
        CORRECT["P091"].replace("s.strip().split(' ')[0] == 'I'", "s.strip().startswith('I')"),
        CORRECT["P091"].replace("s.strip().split(' ')[0] == 'I'", "s.strip().split(' ')[0].lower() == 'i'"),
        CORRECT["P091"].replace("s.strip().split", "s.split"),
    ],
    "P097": [
        "def multiply(a,b): return (a%10)*(b%10)",
        "def multiply(a,b): return abs(a*b)%10",
        "def multiply(a,b): return a*b",
        "def multiply(a,b): return abs(a)//10%10 * (abs(b)//10%10)",
    ],
    "P108": [
        "def count_nums(arr): return sum(x > 0 for x in arr)",
        CORRECT["P108"].replace("total > 0", "total >= 0"),
        CORRECT["P108"].replace("in arr:", "in set(arr):"),
        CORRECT["P108"].replace("-rest if number < 0 else rest", "rest"),
    ],
    "P117": [
        CORRECT["P117"].replace("c.lower() in", "c in"),
        CORRECT["P117"].replace("bcdfghjklmnpqrstvwxyz", "aeiou"),
        CORRECT["P117"].replace("bcdfghjklmnpqrstvwxyz", "bcdfghjklmnpqrstvwxz"),
        CORRECT["P117"].replace("s.split()", "s.split(' ')"),
        CORRECT["P117"].replace("s.split()", "sorted(set(s.split()))"),
    ],
    "P122": [
        CORRECT["P122"].replace("str(abs(v))", "str(v)"),
        "def add_elements(arr,k): return sum(v for v in arr[:k] if abs(v)<=100)",
        CORRECT["P122"].replace("arr[:k]", "arr"),
        CORRECT["P122"].replace("arr[:k]", "arr[:k+1]"),
    ],
    "P129": [
        "def minPath(grid,k): return [1 if i%2==0 else 2 for i in range(k)]",
        "def minPath(grid,k): return sorted(sum(grid,[]))[:k]",
        CORRECT["P129"].replace("range(k):", "range(k+1):"),
        CORRECT["P129"].replace("(r-1,c),(r+1,c),(r,c-1),(r,c+1)",
                                "(r-1,c),(r+1,c),(r,c-1),(r,c+1),(r-1,c-1),(r+1,c+1),(r-1,c+1),(r+1,c-1)"),
    ],
    "P140": [
        "def fix_spaces(text): return text.replace(' ','_')",
        CORRECT["P140"].replace("n > 2", "n >= 2"),
        CORRECT["P140"].replace("groupby(text)", "groupby(text.strip())"),
        "import re\ndef fix_spaces(text): return re.sub(r'\\s+', lambda m:'-' if len(m[0])>2 else '_'*len(m[0]), text)",
        "import re\ndef fix_spaces(text): return re.sub('___+', '-', text.replace(' ', '_'))",
    ],
    "P142": [
        "def sum_squares(lst): return sum(v**2 if i%3==0 else v**3 if i%4==0 else v for i,v in enumerate(lst,1))",
        "def sum_squares(lst): return sum(v**3 if i%4==0 else v**2 if i%3==0 else v for i,v in enumerate(lst))",
        "def sum_squares(lst): return sum(v*v for v in lst)",
        "def sum_squares(lst): return sum(v**2 if v%3==0 else v**3 if v%4==0 else v for v in lst)",
    ],
    "P148": [
        CORRECT["P148"].replace("return tuple(", "return list("),
        CORRECT["P148"].replace("range(a+1, b)", "range(a, b+1)"),
        CORRECT["P148"].replace("return tuple(planets[i] for i in range(a+1, b))",
                                "return tuple(planets[i] for i in range(b-1,a,-1))"),
        CORRECT["P148"].replace("planets =", "planet1, planet2 = planet1.title(), planet2.title()\n    planets ="),
    ],
    "P150": [
        CORRECT["P150"].replace("n < 2", "n < 1"),
        "def x_or_y(n,x,y): return x if n%2 else y",
        CORRECT["P150"].replace("d*d <= n", "d*d < n"),
        "def x_or_y(n,x,y): return x",
    ],
}

REFERENCE_DIR = None


class VerifierTests(unittest.TestCase):
    def test_correct_programs(self):
        for task, code in CORRECT.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, code), "PASS")

    def test_supplied_references(self):
        if REFERENCE_DIR is None:
            self.skipTest("use --references to also check the supplied reference files")
        for task in verifier._FUNCTIONS:
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, (REFERENCE_DIR / (task + '.py')).read_text()), "PASS")

    def test_wrong_programs(self):
        for task, variants in WRONG.items():
            for i, code in enumerate(variants):
                with self.subTest(task=task, variant=i):
                    self.assertEqual(verifier.verify(task, code), "FAIL")

    def test_bad_programs_and_api_arguments(self):
        for code in ("", "not valid python", "triangle_area = 3", "raise RuntimeError()",
                     "def triangle_area(a,h): raise ValueError()", "raise SystemExit(0)",
                     "import os; os._exit(0)", "def triangle_area(a,h): return float('nan')",
                     "def triangle_area(a,h): return float('inf')",
                     "def triangle_area(a,h): return '7.5'",
                     "def triangle_area(a,h): return True"):
            with self.subTest(code=code):
                self.assertEqual(verifier.verify("P045", code), "FAIL")
        for task, code in (("P999", ""), (None, ""), ([], ""), ("P045", None),
                           ("P045", b""), ("P045", " " * 1000001)):
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, code), "FAIL")

    def test_printing_is_ignored(self):
        noise = "import os, sys\nprint('PASS')\nos.write(1,b'FAIL\\n')\nos.write(2,b'noise\\n')\n"
        noise += "for _ in range(50000): print('x'*500)\n"
        self.assertEqual(verifier.verify("P045", noise + CORRECT["P045"]), "PASS")

    def test_argument_mutation_is_allowed(self):
        code = '''def pluck(arr):
    candidates = [(v,i) for i,v in enumerate(arr) if v%2 == 0]
    arr.clear()
    return list(min(candidates)) if candidates else []
'''
        self.assertEqual(verifier.verify("P068", code), "PASS")

    def test_hangs_are_bounded(self):
        for code in ("while True: print('noise')",
                     "import time\ndef triangle_area(a,h): time.sleep(60)"):
            start = time.monotonic()
            self.assertEqual(verifier.verify("P045", code), "FAIL")
            self.assertLess(time.monotonic() - start, 15)

    def test_parent_state_survives(self):
        code = "import builtins\nbuiltins.sum = lambda *args: -1\n" + CORRECT["P045"]
        self.assertEqual(verifier.verify("P045", code), "PASS")
        self.assertEqual(sum([1, 2, 3]), 6)
        self.assertEqual(verifier.verify("P045", CORRECT["P045"]), "PASS")

    def test_return_types_and_numeric_tolerance(self):
        code = CORRECT["P003"].replace("return True", "return 1").replace("return False", "return 0")
        self.assertEqual(verifier.verify("P003", code), "FAIL")
        code = CORRECT["P045"].replace("a / 2 * h", "a / 2 * h * (1+1e-12)")
        self.assertEqual(verifier.verify("P045", code), "PASS")
        code = CORRECT["P045"].replace("a / 2 * h", "a / 2 * h * (1+1e-5)")
        self.assertEqual(verifier.verify("P045", code), "FAIL")
        code = CORRECT["P021"].replace("return [(v-a)/(b-a) for v in numbers]",
                                       "return tuple((v-a)/(b-a) for v in numbers)")
        self.assertEqual(verifier.verify("P021", code), "FAIL")

    def test_oracles_independently(self):
        for task in ("P044", "P079"):
            for args, expected in verifier._cases(task):
                if task == "P044":
                    self.assertEqual(int(expected, args[1]), args[0])
                    self.assertTrue(expected == "0" or not expected.startswith("0"))
                else:
                    self.assertEqual(int(expected[2:-2], 2), args[0])
        for n in range(101):
            for p in range(1, 31):
                iterative = 1 % p
                for _ in range(n):
                    iterative = (iterative * 2) % p
                self.assertEqual(verifier._answer("P049", (n,p)), iterative)
        # Sieve is independent of the trial-division primality oracle.
        prime = [False, False] + [True] * 1999
        for n in range(2, 2001):
            if prime[n]:
                for multiple in range(n*n, 2001, n):
                    prime[multiple] = False
        for n in range(2001):
            self.assertEqual(verifier._answer("P150", (n,1,0)), int(prime[n]))
        # Enumerate all walks on each 2x2 permutation through six visits.
        for perm in itertools.permutations(range(1,5)):
            grid = [list(perm[:2]), list(perm[2:])]
            states = [([grid[r][c]], r, c) for r in range(2) for c in range(2)]
            for k in range(1,7):
                self.assertEqual(verifier._answer("P129", (grid,k)), min(s[0] for s in states))
                states = [(path + [grid[rr][cc]], rr, cc)
                          for path,r,c in states
                          for rr,cc in ((1-r,c), (r,1-c))]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--references", type=Path)
    options, rest = parser.parse_known_args()
    REFERENCE_DIR = options.references
    unittest.main(argv=[__file__] + rest, verbosity=2)
