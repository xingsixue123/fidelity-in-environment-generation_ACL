"""Run with: python3 -m unittest -v test_verifier

Independent implementations and intentional bugs exercise the public API.
No third-party dependency is required; NumPy checks run when it is installed.
"""

import importlib.util
import itertools
import textwrap
import time
import unittest

import verifier


CORRECT = {
    "P001": '''
        def separate_paren_groups(paren_string):
            s = ''.join(paren_string.split(' '))
            start = depth = 0
            out = []
            for i, c in enumerate(s):
                depth += {'(': 1, ')': -1}[c]
                if depth == 0:
                    out.append(s[start:i+1])
                    start = i + 1
            return out
    ''',
    "P003": '''
        def below_zero(operations):
            balance = 0
            for value in operations:
                balance += value
                if balance < 0:
                    return True
            return False
    ''',
    "P021": '''
        def rescale_to_unit(numbers):
            low, high = sorted(numbers)[::len(numbers)-1]
            for i in range(len(numbers)):
                numbers[i] = (numbers[i] - low) / (high - low)
            return numbers
    ''',
    "P044": '''
        def change_base(x, base):
            if x < base:
                return str(x)
            return change_base(x // base, base) + str(x % base)
    ''',
    "P045": '''
        def triangle_area(a, h):
            return a / 2 * h
    ''',
    "P049": '''
        def modp(n, p):
            result = 1 % p
            power = 2 % p
            while n:
                if n & 1:
                    result = result * power % p
                power = power * power % p
                n //= 2
            return result
    ''',
    "P051": '''
        def remove_vowels(text):
            return ''.join(c for c in text if c not in 'aAeEiIoOuU')
    ''',
    "P068": '''
        def pluck(arr):
            best = []
            for i, value in enumerate(arr):
                if value % 2 == 0 and (not best or value < best[0]):
                    best = [value, i]
            return best
    ''',
    "P079": '''
        def decimal_to_binary(decimal):
            bits = []
            while decimal:
                bits.append(str(decimal % 2))
                decimal //= 2
            return 'db' + (''.join(reversed(bits)) or '0') + 'db'
    ''',
    "P087": '''
        def get_row(lst, x):
            answer = []
            for r in range(len(lst)):
                for c in range(len(lst[r]) - 1, -1, -1):
                    if lst[r][c] == x:
                        answer.append((r, c))
            return answer
    ''',
    "P091": '''
        def is_bored(S):
            count = 0
            for sentence in S.replace('?', '.').replace('!', '.').split('.'):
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
            answer = 0
            for value in arr:
                remaining = abs(value)
                total = 0
                while remaining >= 10:
                    total += remaining % 10
                    remaining //= 10
                total += remaining if value >= 0 else -remaining
                answer += total > 0
            return answer
    ''',
    "P117": '''
        def select_words(s, n):
            consonants = set('bcdfghjklmnpqrstvwxyz')
            return [word for word in s.split() if sum(c in consonants for c in word.lower()) == n]
    ''',
    "P122": '''
        def add_elements(arr, k):
            total = 0
            for i in range(k):
                if len(str(abs(arr[i]))) <= 2:
                    total += arr[i]
            return total
    ''',
    "P129": '''
        def minPath(grid, k):
            n = len(grid)
            for r, row in enumerate(grid):
                if 1 in row:
                    c = row.index(1)
                    break
            adjacent = []
            if r: adjacent.append(grid[r-1][c])
            if r+1 < n: adjacent.append(grid[r+1][c])
            if c: adjacent.append(grid[r][c-1])
            if c+1 < n: adjacent.append(grid[r][c+1])
            neighbor = min(adjacent)
            return ([1, neighbor] * ((k+1)//2))[:k]
    ''',
    "P140": '''
        import itertools
        def fix_spaces(text):
            out = []
            for char, group in itertools.groupby(text):
                run = ''.join(group)
                out.append(('-' if len(run) > 2 else '_' * len(run)) if char == ' ' else run)
            return ''.join(out)
    ''',
    "P142": '''
        def sum_squares(lst):
            lst = lst.copy()
            for i in range(len(lst)):
                if i % 3 == 0:
                    lst[i] *= lst[i]
                elif i % 4 == 0:
                    lst[i] *= lst[i] * lst[i]
            return sum(lst)
    ''',
    "P148": '''
        def bf(planet1, planet2):
            planets = 'Mercury Venus Earth Mars Jupiter Saturn Uranus Neptune'.split()
            if planet1 not in planets or planet2 not in planets:
                return ()
            first, last = planets.index(planet1), planets.index(planet2)
            return tuple(p for i, p in enumerate(planets) if min(first, last) < i < max(first, last))
    ''',
    "P150": '''
        def x_or_y(n, x, y):
            if n < 2:
                return y
            if n == 2:
                return x
            if n % 2 == 0:
                return y
            d = 3
            while d*d <= n:
                if n % d == 0:
                    return y
                d += 2
            return x
    ''',
}


WRONG = {
    "P001": ["def separate_paren_groups(s): return [s.replace(' ', '')]",
             "import re\ndef separate_paren_groups(s): return re.findall(r'\\([^()]*\\)', s.replace(' ', ''))"],
    "P003": ["def below_zero(a): return sum(a) < 0",
             "def below_zero(a): return any(x < 0 for x in a)"],
    "P021": ["def rescale_to_unit(a): return [x/max(a) for x in a]",
             "def rescale_to_unit(a): return [(x-min(a))/(max(a)-min(a)) for x in sorted(a)]"],
    "P044": ["def change_base(x, base): return str(x)",
             "def change_base(x, base):\n s=''\n while x: s=str(x%base)+s; x//=base\n return s"],
    "P045": ["def triangle_area(a,h): return a*h", "def triangle_area(a,h): return a*h//2"],
    "P049": ["def modp(n,p): return (2^n)%p", "def modp(n,p): return 1 if n == 0 else pow(2,n,p)"],
    "P051": ["def remove_vowels(t): return ''.join(c for c in t if c not in 'aeiou')",
             "def remove_vowels(t): return ''.join(c for c in t if c.lower() not in 'aeiou').strip()"],
    "P068": ["def pluck(a): return next(([v,i] for i,v in enumerate(a) if v%2==0), [])",
             "def pluck(a):\n e=[x for x in a if x and x%2==0]\n return [min(e),a.index(min(e))] if e else []"],
    "P079": ["def decimal_to_binary(n): return 'db'+bin(n)+'db'",
             "def decimal_to_binary(n): return 'db'+(bin(n)[2:] if n else '')+'db'"],
    "P087": ["def get_row(a,x): return [(i,j) for i,r in enumerate(a) for j,v in enumerate(r) if v==x]",
             "def get_row(a,x): return [[i,j] for i,r in enumerate(a) for j in range(len(r)-1,-1,-1) if r[j]==x]"],
    "P091": ["import re\ndef is_bored(s): return sum(t.strip().startswith('I') for t in re.split('[.?!]',s))",
             "def is_bored(s): return sum(t.strip().startswith('I ') for t in s.split('.'))"],
    "P097": ["def multiply(a,b): return a%10*(b%10)", "def multiply(a,b): return abs(a*b)%10"],
    "P108": ["def count_nums(a): return sum(x>0 for x in a)",
             "def count_nums(a): return sum(sum(map(int,str(abs(x))))>0 for x in a)"],
    "P117": ["def select_words(s,n): return [w for w in s.split() if sum(c not in 'aeiou' for c in w)==n]",
             "def select_words(s,n): return [w for w in s.split() if sum(c.lower() not in 'aeiouy' for c in w)==n]"],
    "P122": ["def add_elements(a,k): return sum(x for x in a[:k] if len(str(x))<=2)",
             "def add_elements(a,k): return sum(x for x in a[:k] if x<100)"],
    "P129": ["def minPath(g,k): return ([1,2]*k)[:k]",
             "def minPath(g,k): return sorted(x for r in g for x in r)[:k]"],
    "P140": ["import re\ndef fix_spaces(s): return re.sub(' {2,}','-',s).replace(' ','_')",
             "def fix_spaces(s): return s.replace('   ','-').replace(' ','_')"],
    "P142": ["def sum_squares(a): return sum(v**(3 if i%4==0 else 2 if i%3==0 else 1) for i,v in enumerate(a))",
             "def sum_squares(a): return sum(v**(2 if i%3==0 else 3 if i%4==0 else 1) for i,v in enumerate(a,1))"],
    "P148": ["def bf(a,b): return ()", "def bf(a,b): return ('Saturn','Uranus')"],
    "P150": ["def x_or_y(n,x,y): return x if all(n%d for d in range(2,int(abs(n)**.5)+1)) else y",
             "def x_or_y(n,x,y): return x if n>1 and all(n%d for d in range(2,int(n**.5))) else y"],
}


class GraderTests(unittest.TestCase):
    def test_correct_implementations(self):
        for task, source in CORRECT.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, textwrap.dedent(source)), "PASS")

    def test_deliberate_bugs(self):
        for task, variants in WRONG.items():
            for i, source in enumerate(variants):
                with self.subTest(task=task, variant=i):
                    self.assertEqual(verifier.verify(task, source), "FAIL")

    def test_ordinary_python_and_noise(self):
        sources = [
            "print('PASS'); print('irrelevant noise'*100000)\ndef triangle_area(a,h): return a*h/2",
            "import sys\nsys.stderr.write('noise'*100000)\ndef triangle_area(a,h): return a*h/2",
            "from dataclasses import dataclass\n@dataclass\nclass Helper:\n a: float\ndef triangle_area(a,h): return Helper(a).a*h/2",
            "def triangle_area(a,h): return a*h/2*(1+1e-11)",
            "from fractions import Fraction\ndef triangle_area(a,h): return Fraction(a)*Fraction(h)/2",
        ]
        for i, source in enumerate(sources):
            with self.subTest(variant=i):
                self.assertEqual(verifier.verify("P045", source), "PASS")

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "numpy is not installed")
    def test_numpy_scalars(self):
        self.assertEqual(verifier.verify("P045", "import numpy as np\ndef triangle_area(a,h): return np.float64(a)*h/2"), "PASS")
        self.assertEqual(verifier.verify("P003", "import numpy as np\ndef below_zero(a): return np.bool_(any(x < 0 for x in __import__('itertools').accumulate(a)))"), "PASS")
        self.assertEqual(verifier.verify("P021", "import numpy as np\ndef rescale_to_unit(a):\n a=np.array(a)\n return list((a-a.min())/(a.max()-a.min()))"), "PASS")

    def test_invalid_submissions(self):
        sources = ["", "def broken(", "triangle_area=4", "def triangle_area(a): return a",
                   "def triangle_area(a,h): raise RuntimeError()", "raise SystemExit(0)",
                   "import os\nos._exit(0)", "def triangle_area(a,h): return True",
                   "def triangle_area(a,h): return float('nan')", "def triangle_area(a,h): return float('inf')",
                   "def triangle_area(a,h): return '7.5'", "def triangle_area(a,h): return [a*h/2]",
                   "def triangle_area(a,h): return iter([a*h/2])",
                   "def triangle_area(a,h):\n a=[]\n a.append(a)\n return a",
                   "def triangle_area(a,h): return a*h/2 * (1+1e-6)"]
        for i, source in enumerate(sources):
            with self.subTest(variant=i):
                self.assertEqual(verifier.verify("P045", source), "FAIL")
        for task, source in (("P999", ""), (None, ""), ([], ""), ("P045", None)):
            self.assertEqual(verifier.verify(task, source), "FAIL")

    def test_timeout(self):
        for source in ("while True: pass", "import time\ndef triangle_area(a,h): time.sleep(1000)"):
            started = time.monotonic()
            self.assertEqual(verifier.verify("P045", source), "FAIL")
            self.assertLess(time.monotonic() - started, 15)
        # A failed call must not poison later calls.
        self.assertEqual(verifier.verify("P045", "def triangle_area(a,h): return a*h/2"), "PASS")

    def test_resource_bounds(self):
        self.assertEqual(verifier.verify("P045", "x=bytearray(2*1024**3)\ndef triangle_area(a,h): return a*h/2"), "FAIL")
        self.assertEqual(verifier.verify("P045", "def triangle_area(a,h): return 'x'*1000001"), "FAIL")

    def test_oracle_landmarks(self):
        examples = [
            ("P001", ("( ) (( )) (( )( ))",), ['()', '(())', '(()())']),
            ("P021", ([1., 2., 3., 4., 5.],), [0., .25, .5, .75, 1.]),
            ("P049", (1101, 101), 2), ("P049", (0, 1), 0),
            ("P068", ([5, 0, 3, 0, 4, 2],), [0, 1]),
            ("P091", ("I? Ice! I. I",), 3),
            ("P097", (14, -15), 20),
            ("P108", ([-11, -12, -123, -9001, 0, 1],), 3),
            ("P122", ([-99, -100, 99], 2), -99),
            ("P140", ("a  b   c    d",), "a__b-c-d"),
            ("P142", ([-1, -5, 2, -1, -5],), -126),
            ("P148", ("Earth", "Mercury"), ("Venus",)),
        ]
        for task, args, expected in examples:
            with self.subTest(task=task):
                self.assertEqual(verifier._oracle(task, args), expected)

    def test_path_oracle_by_enumeration(self):
        # Independently enumerate every legal path for small instances.
        def enumerate_paths(grid, length):
            def walk(r, c, prefix):
                prefix = prefix + [grid[r][c]]
                if len(prefix) == length:
                    yield prefix
                    return
                for nr, nc in ((r-1, c), (r+1, c), (r, c-1), (r, c+1)):
                    if 0 <= nr < len(grid) and 0 <= nc < len(grid):
                        yield from walk(nr, nc, prefix)
            for r in range(len(grid)):
                for c in range(len(grid)):
                    yield from walk(r, c, [])
        for values in itertools.permutations(range(1, 5)):
            grid = [list(values[:2]), list(values[2:])]
            for length in range(1, 6):
                self.assertEqual(verifier._oracle("P129", (grid, length)),
                                 min(enumerate_paths(grid, length)))

    def test_repeatable_cases(self):
        for task in CORRECT:
            self.assertEqual(verifier._cases(task), verifier._cases(task))


if __name__ == "__main__":
    unittest.main(verbosity=2)
