"""Run with python3 test_verifier.py [--references /path/to/ref_A]."""

import argparse
import itertools
import math
from pathlib import Path
import time
import unittest

import verifier


# Independent implementations, including valid mutation and noisy output.
CORRECT = {
    "P001": '''
def separate_paren_groups(s):
    out, group, balance = [], [], 0
    for c in s:
        if c == ' ': continue
        group.append(c)
        balance += {'(': 1, ')': -1}[c]
        if not balance:
            out.append(''.join(group))
            group = []
    return out
''',
    "P003": '''
def below_zero(operations):
    balance = 0
    for value in operations:
        balance += value
        if balance < 0: return True
    return False
''',
    "P021": '''
def rescale_to_unit(numbers):
    a, b = min(numbers), max(numbers)
    for i in range(len(numbers)):
        numbers[i] = (numbers[i] - a) / (b - a)
    return numbers
''',
    "P044": '''
def change_base(x, base):
    if x < base: return str(x)
    return change_base(x // base, base) + str(x % base)
''',
    "P045": 'def triangle_area(a,h): return a * (h / 2)',
    "P049": '''
def modp(n,p):
    value = 1 % p
    for _ in range(n): value = value * 2 % p
    return value
''',
    "P051": '''
import re
def remove_vowels(text): return re.sub('[aeiouAEIOU]', '', text)
''',
    "P068": '''
def pluck(arr):
    result = []
    for i,v in enumerate(arr):
        if v % 2 == 0 and (not result or v < result[0]): result = [v,i]
    return result
''',
    "P079": "def decimal_to_binary(decimal): return 'db'+bin(decimal)[2:]+'db'",
    "P087": '''
def get_row(lst,x):
    return [(i,j) for i,row in enumerate(lst)
            for j in range(len(row)-1,-1,-1) if row[j] == x]
''',
    "P091": '''
import re
def is_bored(S):
    return sum(p.split()[:1] == ['I'] for p in re.split('[.?!]',S))
''',
    "P097": '''
def multiply(a,b):
    print('arbitrary debugging output')
    return int(str(a)[-1])*int(str(b)[-1])
''',
    "P108": '''
def count_nums(arr):
    result = 0
    for n in arr:
        remaining = abs(n)
        total = 0
        while remaining >= 10:
            remaining, digit = divmod(remaining,10)
            total += digit
        total += remaining if n >= 0 else -remaining
        result += total > 0
    return result
''',
    "P117": '''
def select_words(s,n):
    consonants = set('bcdfghjklmnpqrstvwxyz')
    return [w for w in s.split() if sum(c in consonants for c in w.lower()) == n]
''',
    "P122": '''
def add_elements(arr,k):
    return sum(v for v in arr[:k] if len(str(abs(v))) <= 2)
''',
    "P129": '''
def minPath(grid,k):
    n=len(grid)
    r,c=min(((r,c) for r in range(n) for c in range(n)),key=lambda p:grid[p[0]][p[1]])
    path=[]
    for _ in range(k):
        path.append(grid[r][c])
        r,c=min(((a,b) for a,b in [(r-1,c),(r+1,c),(r,c-1),(r,c+1)]
                 if 0 <= a < n and 0 <= b < n),key=lambda p:grid[p[0]][p[1]])
    return path
''',
    "P140": '''
from itertools import groupby
def fix_spaces(text):
    result=''
    for space,group in groupby(text,lambda c:c==' '):
        part=''.join(group)
        result += ('-' if len(part)>2 else '_'*len(part)) if space else part
    return result
''',
    "P142": '''
def sum_squares(lst):
    for i in range(len(lst)):
        if i%3 == 0: lst[i] *= lst[i]
        elif i%4 == 0: lst[i] = lst[i]**3
    return sum(lst)
''',
    "P148": '''
def bf(planet1,planet2):
    names='Mercury Venus Earth Mars Jupiter Saturn Uranus Neptune'.split()
    try: a,b=sorted([names.index(planet1),names.index(planet2)])
    except ValueError: return ()
    return tuple(names[a+1:b])
''',
    "P150": '''
def x_or_y(n,x,y):
    if n<2: return y
    d=2
    while d*d<=n:
        if n%d==0: return y
        d+=1
    return x
''',
}


WRONG = {
    "P001": [
        "def separate_paren_groups(s): return [s.replace(' ','')]",
        "import re\ndef separate_paren_groups(s): return re.findall(r'\\([^()]*\\)',s.replace(' ',''))",
    ],
    "P003": [
        "def below_zero(a): return sum(a)<0",
        "def below_zero(a): return any(v<0 for v in a)",
        "import itertools\ndef below_zero(a): return any(v<=0 for v in itertools.accumulate(a))",
    ],
    "P021": [
        "def rescale_to_unit(a): return [v/max(a) for v in a]",
        "def rescale_to_unit(a): return sorted((v-min(a))/(max(a)-min(a)) for v in a)",
        "def rescale_to_unit(a): return [round((v-min(a))/(max(a)-min(a)),3) for v in a]",
    ],
    "P044": [
        "def change_base(x,base): return str(x)",
        "def change_base(x,base):\n s=''\n while x:\n  s+=str(x%base); x//=base\n return s or '0'",
    ],
    "P045": ["def triangle_area(a,h): return a*h", "def triangle_area(a,h): return a*h//2"],
    "P049": [
        "def modp(n,p): return (2^n)%p",
        "def modp(n,p): return (2*n)%p",
        "def modp(n,p): return 1 if n==0 else pow(2,n,p)",
    ],
    "P051": [
        "def remove_vowels(s): return ''.join(c for c in s if c not in 'aeiou')",
        "def remove_vowels(s): return ''.join(c for c in s if c.lower() not in 'aeiouy')",
    ],
    "P068": [
        "def pluck(a): return next(([v,i] for i,v in enumerate(a) if v%2==0),[])",
        "def pluck(a):\n b=[(v,-i) for i,v in enumerate(a) if v%2==0]\n if not b:return []\n v,i=min(b)\n return [v,-i]",
    ],
    "P079": [
        "def decimal_to_binary(x): return bin(x)",
        "def decimal_to_binary(x): return 'db'+(bin(x)[2:] if x else '')+'db'",
    ],
    "P087": [
        "def get_row(a,x): return [(i,j) for i,r in enumerate(a) for j,v in enumerate(r) if v==x]",
        "def get_row(a,x): return [(i,r.index(x)) for i,r in enumerate(a) if x in r]",
    ],
    "P091": [
        "def is_bored(s): return s.count('I ')",
        "import re\ndef is_bored(s): return sum(p.strip().startswith('I') for p in re.split('[.?!]',s))",
        "def is_bored(s): return sum(p.strip().startswith('I ') for p in s.split('.'))",
    ],
    "P097": ["def multiply(a,b): return (a%10)*(b%10)", "def multiply(a,b): return a*b"],
    "P108": [
        "def count_nums(a): return sum(v>0 for v in a)",
        "def count_nums(a): return sum(sum(map(int,str(abs(v))))>0 for v in a)",
        "def count_nums(a): return sum(sum(map(int,str(abs(v))))-2*int(str(abs(v))[0])*(v<0)>=0 for v in a)",
    ],
    "P117": [
        "def select_words(s,n): return [w for w in s.split() if len(w)==n]",
        "def select_words(s,n): return [w for w in s.split() if sum(c not in 'aeiou' for c in w)==n]",
    ],
    "P122": [
        "def add_elements(a,k): return sum(v for v in a[:k] if len(str(v))<=2)",
        "def add_elements(a,k): return sum(v for v in a if abs(v)<100)",
        "def add_elements(a,k): return sum(v for v in a[:k] if abs(v)<=100)",
    ],
    "P129": [
        "def minPath(g,k): return [1,2]*(k//2)+[1]*(k%2)",
        "def minPath(g,k): return [1]*k",
    ],
    "P140": [
        "def fix_spaces(s): return s.replace(' ','_')",
        "import re\ndef fix_spaces(s): return re.sub(r' {2,}','-',s).replace(' ','_')",
        "import re\ndef fix_spaces(s): return re.sub(r'\\s+',lambda m:'-' if len(m[0])>2 else '_'*len(m[0]),s)",
    ],
    "P142": [
        "def sum_squares(a): return sum(v**3 if i%4==0 else v**2 if i%3==0 else v for i,v in enumerate(a))",
        "def sum_squares(a): return sum(v**2 if i%3==0 else v**3 if i%4==0 else v for i,v in enumerate(a,1))",
    ],
    "P148": [
        CORRECT["P148"].replace("return tuple(names[a+1:b])", "return tuple(names[a:b+1])"),
        CORRECT["P148"].replace("return tuple(names[a+1:b])", "return names[a+1:b]"),
    ],
    "P150": [
        "def x_or_y(n,x,y): return x if n%2 else y",
        "import math\ndef x_or_y(n,x,y): return x if n>=2 and all(n%d for d in range(2,math.isqrt(n))) else y",
    ],
}


class GraderTests(unittest.TestCase):
    def test_correct(self):
        for task, code in CORRECT.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, code), "PASS")

    def test_wrong(self):
        for task, codes in WRONG.items():
            for i, code in enumerate(codes):
                with self.subTest(task=task, variant=i):
                    self.assertEqual(verifier.verify(task, code), "FAIL")

    def test_failures_are_contained(self):
        for code in (
            "", "def broken(", "raise RuntimeError('import')", "import sys;sys.exit(0)",
            "import os;os._exit(0)", "triangle_area=3",
            "def triangle_area(a,h): raise RuntimeError('call')",
            "def triangle_area(a,h): return 'PASS'",
            "def triangle_area(a,h): return float('nan')",
            "def triangle_area(a,h): return float('inf')",
            "def triangle_area(a,h): return True",
            "class Fake:\n def __eq__(self,x): return True\ndef triangle_area(a,h): return Fake()",
            "def triangle_area(a,h): return 'x'*200001",
            "print('PASS')",
        ):
            with self.subTest(code=code):
                self.assertEqual(verifier.verify("P045", code), "FAIL")
        for task, code in (("P000", ""), ([], ""), (None, ""), ("P045", None),
                           ("P045", " " * (1024*1024+1))):
            self.assertEqual(verifier.verify(task, code), "FAIL")

    def test_timeouts(self):
        previous = verifier.WALL_SECONDS
        verifier.WALL_SECONDS = .3
        try:
            for code in ("while True: pass", "def triangle_area(a,h):\n while True: pass",
                         "import time\ndef triangle_area(a,h): time.sleep(100)",
                         "import os,time\nif os.fork()==0: time.sleep(100)\nwhile True: pass"):
                started = time.monotonic()
                self.assertEqual(verifier.verify("P045", code), "FAIL")
                self.assertLess(time.monotonic() - started, 3)
        finally:
            verifier.WALL_SECONDS = previous
        self.assertEqual(verifier.verify("P045", CORRECT["P045"]), "PASS")

    def test_comparison(self):
        self.assertTrue(verifier._matches(["number", 3.0], 3))
        self.assertFalse(verifier._matches(["bool", True], 1))
        self.assertFalse(verifier._matches(["number", 1], True))
        self.assertFalse(verifier._matches(["number", math.nan], 0, True))
        self.assertFalse(verifier._matches(["number", math.inf], 0, True))
        self.assertTrue(verifier._matches(["number", .5+1e-12], .5, True))
        self.assertFalse(verifier._matches(["number", .5001], .5, True))
        self.assertFalse(verifier._matches(["tuple", []], []))

    def test_small_grid_oracle_exhaustively(self):
        # Enumerate every walk, independently of the alternating-path proof.
        for values in itertools.permutations(range(1, 5)):
            grid = [list(values[:2]), list(values[2:])]
            paths = [(r, c, [grid[r][c]]) for r in range(2) for c in range(2)]
            for k in range(1, 8):
                self.assertEqual(verifier._oracle("P129", (grid, k)),
                                 min(path for _, _, path in paths))
                paths = [(a, b, path+[grid[a][b]]) for r, c, path in paths
                         for a, b in ((r-1,c),(r+1,c),(r,c-1),(r,c+1))
                         if 0<=a<2 and 0<=b<2]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--references", type=Path)
    args = parser.parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(GraderTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    good = result.wasSuccessful()
    if args.references:
        for task in verifier.FUNCTIONS:
            verdict = verifier.verify(task, (args.references / (task + ".py")).read_text())
            print(task, verdict)
            good = good and verdict == "PASS"
    print("Independent correct programs:", len(CORRECT))
    print("Deliberately wrong programs:", sum(map(len, WRONG.values())))
    raise SystemExit(0 if good else 1)
