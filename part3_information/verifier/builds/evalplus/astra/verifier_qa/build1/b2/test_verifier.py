"""Self-contained acceptance, mutation, domain, and isolation regression tests.

Run: python3 -m unittest -v test_verifier
No task solutions or test corpora outside the supplied statements are used.
"""

import importlib.util
from decimal import Decimal
import itertools
import math
import time
import unittest

import verifier as v


CORRECT = {
    "P015": "def string_sequence(n):\n return ' '.join(str(i) for i in range(n+1))",
    "P019": "def sort_numbers(numbers):\n names='zero one two three four five six seven eight nine'.split()\n counts={s:numbers.split().count(s) for s in names}\n return ' '.join(s for s in names for _ in range(counts[s]))",
    "P028": "from typing import List\ndef concatenate(strings: List[str]):\n result=''\n for s in strings: result+=s\n return result",
    "P035": "def max_element(l):\n best=l[0]\n for x in l[1:]:\n  if x>best: best=x\n return best",
    "P043": "def pairs_sum_to_zero(l):\n seen=set()\n for n in l:\n  if -n in seen: return True\n  seen.add(n)\n return False",
    "P047": "import statistics\ndef median(l):\n return statistics.median(l)",
    "P053": "def add(x,y):\n return x+y",
    "P055": "def fib(n):\n def pair(k):\n  if not k: return 0,1\n  a,b=pair(k//2)\n  c=a*(2*b-a); d=a*a+b*b\n  return (d,c+d) if k%2 else (c,d)\n return pair(n)[0]",
    "P064": "def vowels_count(s):\n return sum(s.lower().count(c) for c in 'aeiou') + (bool(s) and s[-1].lower()=='y')",
    "P075": "def is_multiply_prime(a):\n primes=[2,3,5,7,11,13,17,19,23,29,31]\n return any(x*y*z==a for x in primes for y in primes for z in primes)",
    "P077": "def iscube(a):\n x=abs(a)\n r=round(x**(1/3))\n return r**3==x",
    "P095": "def check_dict_case(dict):\n if not dict: return False\n cases={('lower' if k.islower() else 'upper' if k.isupper() else 'other') for k in dict}\n return cases in ({'lower'}, {'upper'})",
    "P107": "def even_odd_palindrome(n):\n counts=[0,0]\n for i in range(1,n+1):\n  if str(i)==''.join(reversed(str(i))): counts[i%2]+=1\n return tuple(counts)",
    "P111": "from collections import Counter\ndef histogram(test):\n c=Counter(test.split())\n return {k:c[k] for k in c if c[k]==max(c.values())}",
    "P116": "def sort_array(arr):\n arr.sort(key=lambda n:(bin(n).count('1'),n))\n return arr",
    "P121": "def solution(lst):\n return sum(filter(lambda n:n%2, lst[::2]))",
    "P125": "def split_words(txt):\n if any(c.isspace() for c in txt): return txt.split()\n if ',' in txt: return txt.split(',')\n return sum('a'<=c<='z' and (ord(c)-ord('a'))%2==1 for c in txt)",
    "P131": "def digits(n):\n result=1; found=False\n while n:\n  n,d=divmod(n,10)\n  if d%2: result*=d; found=True\n return result if found else 0",
    "P132": "def is_nested(string):\n stack=[]\n for i,c in enumerate(string):\n  if c=='[': stack.append(i)\n  elif stack:\n   start=stack.pop()\n   if i-start>=3: return True\n return False",
    "P160": "def do_algebra(operator,operand):\n pieces=[str(operand[0])]\n for op,n in zip(operator,operand[1:]): pieces.extend([op,str(n)])\n return eval(' '.join(pieces))",
}


MUTANTS = [
    ("P015", "def string_sequence(n): return ' '.join(map(str,range(n)))"),
    ("P015", "def string_sequence(n): return ' '.join(map(str,range(n+1)))+' '"),
    ("P019", "def sort_numbers(numbers): return ' '.join(sorted(numbers.split()))"),
    ("P019", CORRECT["P019"].replace("numbers.split().count(s)", "int(s in numbers.split())")),
    ("P019", "def sort_numbers(numbers):\n names='zero one two three four five six seven eight nine'.split()\n return ' '.join(sorted(numbers.split(' '),key=names.index))"),
    ("P028", "def concatenate(strings): return ' '.join(strings)"),
    ("P028", "def concatenate(strings): return ''.join(sorted(strings))"),
    ("P035", "def max_element(l): return max([0]+l)"),
    ("P035", "def max_element(l): return int(max(l))"),
    ("P043", "def pairs_sum_to_zero(l): return any(-n in l for n in l)"),
    ("P043", "def pairs_sum_to_zero(l): return any(n and -n in l for n in l)"),
    ("P047", "def median(l): return sorted(l)[len(l)//2]"),
    ("P047", "def median(l):\n s=sorted(l); m=len(s)//2\n return s[m] if len(s)%2 else (s[m-1]+s[m])//2"),
    ("P053", "def add(x,y): return float(x+y)"),
    ("P053", "def add(x,y): return (x+y) & (2**64-1)"),
    ("P055", "def fib(n): return round(((1+5**.5)/2)**n/5**.5)"),
    ("P055", "def fib(n):\n a,b=1,1\n for _ in range(n-1): a,b=b,a+b\n return a"),
    ("P064", "def vowels_count(s): return sum(c.lower() in 'aeiouy' for c in s)"),
    ("P064", "def vowels_count(s): return sum(c in 'aeiou' for c in s)+(s[-1]=='y')"),
    ("P075", "def is_multiply_prime(a):\n p=[2,3,5,7,11,13,17,19,23,29,31]\n return any(x*y*z==a for x in p for y in p for z in p if x<y<z)"),
    ("P075", CORRECT["P075"].replace("x*y*z==a", "x*y*z==abs(a)")),
    ("P077", "def iscube(a): return a>=0 and round(a**(1/3))**3==a"),
    ("P077", "def iscube(a): return int(abs(a)**(1/3))**3==abs(a)"),
    ("P095", "def check_dict_case(dict): return bool(dict) and (all(k==k.lower() for k in dict) or all(k==k.upper() for k in dict))"),
    ("P095", "def check_dict_case(dict): return all(k.islower() or k.isupper() for k in dict)"),
    ("P107", CORRECT["P107"].replace("return tuple(counts)", "return counts")),
    ("P107", CORRECT["P107"].replace("range(1,n+1)", "range(0,n)")),
    ("P111", "from collections import Counter\ndef histogram(test): return dict(Counter(test.split()))"),
    ("P111", CORRECT["P111"].replace("test.split()", "test.split(' ')")),
    ("P116", "def sort_array(arr): return sorted(arr)"),
    ("P116", "def sort_array(arr): return sorted(arr,key=lambda n:(bin(n & 0xffffffff).count('1'),n))"),
    ("P116", "def sort_array(arr): return sorted(arr,key=lambda n:bin(n).count('1'))"),
    ("P121", "def solution(lst): return sum(v for v in lst[1::2] if v%2)"),
    ("P121", "def solution(lst): return sum(v for v in lst[::2] if v>0 and v%2)"),
    ("P125", CORRECT["P125"].replace("txt.split()", "txt.split(' ')")),
    ("P125", CORRECT["P125"].replace("(ord(c)-ord('a'))%2==1", "(ord(c)-ord('a'))%2==0")),
    ("P125", CORRECT["P125"].replace("any(c.isspace() for c in txt)", "' ' in txt")),
    ("P131", "def digits(n):\n import math\n return math.prod(int(c) for c in str(n) if int(c)%2)"),
    ("P131", "def digits(n): return sum(int(c) for c in str(n) if int(c)%2)"),
    ("P132", "def is_nested(string):\n depth=0\n for c in string:\n  depth+=1 if c=='[' else -1\n  if depth>=2: return True\n return False"),
    ("P132", "def is_nested(string):\n target=iter('[[]]')\n needed=next(target)\n for c in string:\n  if c==needed:\n   needed=next(target,None)\n   if needed is None: return True\n return False"),
    ("P160", "def do_algebra(operator,operand):\n n=operand[0]\n for op,x in zip(operator,operand[1:]): n=eval(str(n)+op+str(x))\n return n"),
    ("P160", CORRECT["P160"].replace("pieces.extend([op,str(n)])", "pieces.extend([op.replace('//','/'),str(n)])")),
]


class VerifierTests(unittest.TestCase):
    def test_correct_implementations(self):
        for task, code in CORRECT.items():
            with self.subTest(task=task):
                self.assertEqual(v.verify(task, code), "PASS")

    def test_wrong_implementations(self):
        for index, (task, code) in enumerate(MUTANTS):
            with self.subTest(task=task, mutant=index):
                self.assertEqual(v.verify(task, code), "FAIL")

    def test_equality_policy(self):
        examples = [
            ("P043", CORRECT["P043"].replace("return True", "return 1").replace("return False", "return 0")),
            ("P055", CORRECT["P055"].replace("return pair(n)[0]", "return float(pair(n)[0]) if n<30 else pair(n)[0]")),
            ("P111", CORRECT["P111"] + "\n_original=histogram\ndef histogram(test): return Counter(_original(test))"),
            ("P053", "from decimal import Decimal\ndef add(x,y):\n return Decimal(x)+Decimal(y)".replace("from decimal import Decimal", "from decimal import Decimal, getcontext\ngetcontext().prec=80")),
            ("P047", CORRECT["P047"] + "\n_original=median\ndef median(l):\n n=_original(l)\n return n+0.0000009 if type(n) is float else float(n)"),
        ]
        for task, code in examples:
            with self.subTest(task=task):
                self.assertEqual(v.verify(task, code), "PASS")
        self.assertTrue(v._equal(1e-6, 0.0))
        self.assertFalse(v._equal(math.nextafter(1e-6, math.inf), 0.0))
        self.assertFalse(v._equal(float('nan'), 0.0))
        self.assertFalse(v._equal(float('inf'), 0.0))
        self.assertTrue(v._equal(Decimal('0.000001'), 0.0))
        self.assertFalse(v._equal(Decimal('0.00000100001'), 0.0))
        self.assertFalse(v._equal([1, 2], (1, 2)))
        self.assertEqual(v.verify("P047", CORRECT["P047"] +
                         "\n_original=median\ndef median(l): return _original(l)+0.000002"), "FAIL")

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "numpy is not installed locally")
    def test_numpy_scalars(self):
        self.assertEqual(v.verify("P055", CORRECT["P055"] +
                         "\nimport numpy as np\n_original=fib\ndef fib(n): return np.int64(_original(n))"), "PASS")
        self.assertEqual(v.verify("P043", CORRECT["P043"] +
                         "\nimport numpy as np\n_original=pairs_sum_to_zero\ndef pairs_sum_to_zero(l): return np.bool_(_original(l))"), "PASS")

    def test_raw_source_and_bad_requests(self):
        for task, code in [
            ("unknown", ""), (None, ""), ([], ""), ("P053", None),
            ("P053", ""), ("P053", "add=3"), ("P053", "def add(:"),
            ("P053", "```python\ndef add(x,y): return x+y\n```"),
            ("P028", "def concatenate(strings: List[str]): return ''.join(strings)"),
            ("P053", "def add(x,y): raise RuntimeError('bad')"),
            ("P053", "raise SystemExit(0)"),
            ("P053", "import os\ndef add(x,y): os._exit(0)"),
        ]:
            with self.subTest(task=task, code=code):
                self.assertEqual(v.verify(task, code), "FAIL")

    def test_output_and_untrusted_objects(self):
        noisy = "print('FAIL')\n" + CORRECT["P053"].replace("return x+y", "print('PASS'); return x+y")
        self.assertEqual(v.verify("P053", noisy), "PASS")
        self.assertEqual(v.verify("P053", "def add(x,y):\n print('PASS'); return 0"), "FAIL")
        evil_eq = "class Anything:\n def __eq__(self,other): return True\ndef add(x,y): return Anything()"
        self.assertEqual(v.verify("P053", evil_eq), "FAIL")
        cyclic = "def sort_array(arr):\n x=[]; x.append(x); return x"
        self.assertEqual(v.verify("P116", cyclic), "FAIL")
        huge = "def add(x,y): return 'x'*(17*1024*1024)"
        self.assertEqual(v.verify("P053", huge), "FAIL")

    def test_timeouts(self):
        programs = [
            ("P053", "while True: pass"),
            ("P053", "def add(x,y):\n while True: pass"),
            ("P055", "def fib(n): return n if n<2 else fib(n-1)+fib(n-2)"),
            ("P077", "def iscube(a):\n n=0\n while n**3<abs(a): n+=1\n return n**3==abs(a)"),
            ("P132", "import itertools\ndef is_nested(string):\n subs=[''.join(c for c,take in zip(string,mask) if take) for mask in itertools.product((0,1),repeat=len(string))]\n return '[[]]' in subs"),
        ]
        for task, code in programs:
            start = time.monotonic()
            with self.subTest(task=task, code=code):
                self.assertEqual(v.verify(task, code), "FAIL")
                self.assertLess(time.monotonic() - start, 6)
        # Exercise the overall cap without spending 28 seconds on this test.
        old_total = v._TOTAL
        try:
            v._TOTAL = 0.25
            self.assertEqual(v.verify("P053", "import time\ndef add(x,y):\n time.sleep(.1)\n return x+y"), "FAIL")
        finally:
            v._TOTAL = old_total

    def test_owner_domains(self):
        cases = {task: v._cases(task) for task in v._NAMES}
        values = lambda task: [args[0] for args, expected in cases[task]]
        self.assertEqual(max(values("P055")), 86)
        self.assertEqual(v._reference("P055", 86), 420196140727489673)
        self.assertTrue(all(abs(x) < 10**26 for x in values("P077")))
        self.assertTrue(all(-102 <= x < 100 for x in values("P075")))
        self.assertEqual([x for x in values("P116") if any(n < 0 for n in x)], [[-2, -3, -4, -5, -6]])
        self.assertEqual(v._reference("P116", [-2, -3, -4, -5, -6]), [-4, -2, -6, -5, -3])
        self.assertTrue(all(1 <= x <= 1000 for x in values("P107")))
        self.assertEqual(max(map(len, values("P132"))), 469)
        self.assertNotIn("[][]]", values("P132"))
        self.assertFalse(v._nested("[[][]["))
        self.assertFalse(v._nested("[][][]"))
        self.assertTrue(all(not x or (x.isascii() and x.isalpha()) for x in values("P064")))
        self.assertTrue(all(all(type(k) is str for k in d) for d in values("P095")))
        self.assertTrue(all(x == " ".join(x.split()) for x in values("P019")))
        self.assertTrue(all(x == "" or x.strip() for x in values("P111")))
        self.assertTrue(all("\t" not in x and "\r" not in x for x in values("P125")))
        self.assertTrue(all(all(x.split(',')) for x in values("P125")
                            if ',' in x and not any(c.isspace() for c in x)))
        for task in ("P035", "P047", "P121"):
            self.assertTrue(all(values(task)))
        for args, expected in cases["P160"]:
            ops, nums = args
            text = str(nums[0]) + ''.join(op+str(n) for op, n in zip(ops, nums[1:]))
            self.assertEqual(expected, eval(text, {"__builtins__": {}}, {}))

    def test_independent_reference_checks(self):
        scope = {}
        exec(CORRECT["P132"], scope)
        for size in range(11):
            for chars in itertools.product('[]', repeat=size):
                s = ''.join(chars)
                self.assertEqual(v._nested(s), scope['is_nested'](s))
        cubes = {i**3 for i in range(-30, 31)}
        for x in range(-10000, 10001):
            self.assertEqual(v._cube(x), x in cubes)


if __name__ == "__main__":
    unittest.main(verbosity=2)
