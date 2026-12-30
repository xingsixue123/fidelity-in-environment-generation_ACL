"""Local regression checks, authored from the supplied statements and answers.

Run with: python3 test_verifier.py
This file is not imported or needed by verifier.py.
"""

import time
import unittest

import verifier


CORRECT = {
    "P015": 'def string_sequence(n):\n return " ".join(str(i) for i in range(n+1))',
    "P019": '''
def sort_numbers(numbers):
    names = 'zero one two three four five six seven eight nine'.split()
    counts = [numbers.split().count(name) for name in names]
    return ' '.join(name for name, count in zip(names, counts) for _ in range(count))
''',
    "P028": 'def concatenate(strings):\n return "".join(strings)',
    "P035": '''
def max_element(l):
    answer = l[0]
    for value in l[1:]:
        if value > answer:
            answer = value
    return answer
''',
    "P043": '''
def pairs_sum_to_zero(l):
    return any(l[i] + l[j] == 0 for i in range(len(l)) for j in range(i+1, len(l)))
''',
    "P047": 'from statistics import median',
    "P053": 'def add(x, y):\n return x+y',
    "P055": '''
def fib(n):
    def pair(n):
        if not n: return (0, 1)
        a, b = pair(n // 2)
        c, d = a * (2 * b - a), a*a + b*b
        return (d, c+d) if n % 2 else (c, d)
    return pair(n)[0]
''',
    "P064": '''
def vowels_count(s):
    return sum(c in 'aAeEiIoOuU' for c in s) + int(bool(s) and s[-1] in 'yY')
''',
    "P075": '''
def is_multiply_prime(a):
    primes = [x for x in range(2, 100) if all(x % y for y in range(2, x))]
    return a in {x*y*z for x in primes for y in primes for z in primes if x*y*z < 100}
''',
    "P077": '''
def iscube(a):
    root = round(abs(a) ** (1/3))
    return root**3 == abs(a)
''',
    "P095": '''
def check_dict_case(dict):
    if not dict: return False
    states = {('l' if k.islower() else 'u' if k.isupper() else 'x') for k in dict}
    return states == {'l'} or states == {'u'}
''',
    "P107": '''
def even_odd_palindrome(n):
    values = [i for i in range(1, n+1) if str(i) == str(i)[::-1]]
    odds = sum(i % 2 for i in values)
    return len(values)-odds, odds
''',
    "P111": '''
from collections import Counter
def histogram(test):
    counts = Counter(test.split())
    maximum = max(counts.values(), default=0)
    return Counter({c: n for c, n in counts.items() if n == maximum})
''',
    "P116": '''
def sort_array(arr):
    arr.sort(key=lambda n: (abs(n).bit_count(), n))
    return arr
''',
    "P121": '''
def solution(lst):
    return sum(v for i, v in enumerate(lst) if i % 2 == 0 and v % 2 != 0)
''',
    "P125": '''
import re
def split_words(txt):
    if re.search(r'\s', txt): return txt.split()
    if ',' in txt: return txt.split(',')
    return sum('a' <= c <= 'z' and (ord(c)-97) % 2 for c in txt)
''',
    "P131": '''
def digits(n):
    result = None
    while n:
        n, digit = divmod(n, 10)
        if digit % 2:
            result = digit if result is None else result * digit
    return 0 if result is None else result
''',
    "P132": '''
def is_nested(string):
    frames = []
    for c in string:
        if c == '[':
            frames.append(False)
        elif frames:
            if frames.pop():
                return True
            if frames:
                frames[-1] = True
    return False
''',
    "P160": '''
def do_algebra(operator, operand):
    expression = str(operand[0])
    for op, n in zip(operator, operand[1:]):
        expression += op + str(n)
    return eval(expression)
''',
}


MUTANTS = [
    ("P015", 'def string_sequence(n):\n return " ".join(map(str, range(n)))'),
    ("P019", 'def sort_numbers(numbers):\n return " ".join(sorted(numbers.split()))'),
    ("P019", CORRECT["P019"].replace("numbers.split().count(name)", "int(name in numbers.split())")),
    ("P028", 'def concatenate(strings):\n return " ".join(strings)'),
    ("P035", 'def max_element(l):\n return max([0]+l)'),
    ("P035", 'def max_element(l):\n return int(max(l))'),
    ("P043", 'def pairs_sum_to_zero(l):\n return any(-x in l for x in l)'),
    ("P043", 'def pairs_sum_to_zero(l):\n return any(-x in l and x != 0 for x in l)'),
    ("P047", 'def median(l):\n return sorted(l)[len(l)//2]'),
    ("P047", 'def median(l):\n l=sorted(l); n=len(l); return l[n//2] if n%2 else (l[n//2-1]+l[n//2])//2'),
    ("P053", 'def add(x,y):\n return float(x)+float(y)'),
    ("P053", 'def add(x,y):\n return x-y'),
    ("P055", 'def fib(n):\n return round(((1+5**.5)/2)**n / 5**.5)'),
    ("P055", 'def fib(n):\n return 1 if n<2 else fib(n-1)+fib(n-2)'),
    ("P064", 'def vowels_count(s):\n return sum(c in "aeiouy" for c in s.lower())'),
    ("P064", 'def vowels_count(s):\n return sum(c in "aeiou" for c in s.lower()) + (s[-1].lower()=="y")'),
    ("P075", CORRECT["P075"].replace("if x*y*z < 100", "if x*y*z < 100 and len({x,y,z}) == 3")),
    ("P077", 'def iscube(a):\n return a>=0 and round(a**(1/3))**3 == a'),
    ("P077", 'def iscube(a):\n return abs(a)**(1/3) % 1 == 0'),
    ("P095", 'def check_dict_case(dict):\n return bool(dict) and (all(k==k.lower() for k in dict) or all(k==k.upper() for k in dict))'),
    ("P095", 'def check_dict_case(dict):\n return all(k.islower() for k in dict) or all(k.isupper() for k in dict)'),
    ("P107", CORRECT["P107"].replace("range(1, n+1)", "range(1, n)")),
    ("P107", CORRECT["P107"].replace("return len(values)-odds, odds", "return [len(values)-odds, odds]")),
    ("P111", 'from collections import Counter\ndef histogram(test):\n return Counter(test.split())'),
    ("P111", CORRECT["P111"].replace("test.split()", "test.split(' ')")),
    ("P116", 'def sort_array(arr):\n return sorted(arr)'),
    ("P116", 'def sort_array(arr):\n return sorted(arr, key=lambda n: bin(abs(n)).count("1"))'),
    ("P121", 'def solution(lst):\n return sum(v for v in lst[1::2] if v%2)'),
    ("P121", 'def solution(lst):\n return sum(v for v in lst[::2] if v%2 and v>0)'),
    ("P125", CORRECT["P125"].replace("return txt.split()", "return txt.split(' ')")),
    ("P125", CORRECT["P125"].replace("(ord(c)-97) % 2", "(ord(c)-96) % 2")),
    ("P131", 'def digits(n):\n return sum(int(c) for c in str(n) if int(c)%2)'),
    ("P131", CORRECT["P131"].replace("return 0 if result is None else result", "return 1 if result is None else result")),
    ("P132", 'def is_nested(string):\n return "[[" in string and "]]" in string'),
    ("P132", '''
def is_nested(string):
    # Recognize a non-contiguous [ [ ] ] subsequence.
    pattern = iter('[[]]')
    need = next(pattern)
    for c in string:
        if c == need:
            need = next(pattern, None)
            if need is None: return True
    return False
'''),
    ("P160", '''
def do_algebra(operator, operand):
    result = operand[0]
    for op, value in zip(operator, operand[1:]):
        result = eval(str(result) + op + str(value))
    return result
'''),
]


class GraderTests(unittest.TestCase):
    def test_correct_programs(self):
        for task, code in CORRECT.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, code), "PASS")

    def test_wrong_programs(self):
        for index, (task, code) in enumerate(MUTANTS):
            with self.subTest(task=task, mutant=index):
                self.assertEqual(verifier.verify(task, code), "FAIL")

    def test_value_equality_and_tolerance(self):
        self.assertEqual(verifier.verify("P043", CORRECT["P043"].replace("return any(", "return 1 * any(")), "PASS")
        self.assertEqual(verifier.verify("P047", "from statistics import median as m\ndef median(l):\n r=m(l); return r + (0.0000005 if isinstance(r,float) else 0)"), "PASS")
        self.assertEqual(verifier.verify("P047", "from statistics import median as m\ndef median(l):\n r=m(l); return r + (0.000002 if isinstance(r,float) else 0)"), "FAIL")
        self.assertEqual(verifier.verify("P047", "from statistics import median as m\ndef median(l):\n return float(m(l))"), "PASS")
        self.assertEqual(verifier.verify("P053", "from fractions import Fraction\ndef add(x,y):\n return Fraction(x+y)"), "PASS")

    def test_invalid_and_no_preprocessing(self):
        cases = ["", "not Python!", "def other(x,y): return x+y", "add=1",
                 "raise RuntimeError('bad')", "raise SystemExit(0)",
                 "def add(x: List[int],y): return x+y", "```python\n"+CORRECT["P053"]+"\n```",
                 "def add(x,y): raise KeyboardInterrupt", "def add(x,y): return float('nan')"]
        for code in cases:
            with self.subTest(code=code):
                self.assertEqual(verifier.verify("P053", code), "FAIL")
        for task, code in [("P999", ""), ([], ""), (None, ""), ("P053", None)]:
            self.assertEqual(verifier.verify(task, code), "FAIL")

    def test_prints_and_process_isolation(self):
        self.assertEqual(verifier.verify("P053", 'print("PASS\\nFAIL")\n'+CORRECT["P053"]), "PASS")
        self.assertEqual(verifier.verify("P053", 'print("PASS")\ndef add(x,y): return 0'), "FAIL")
        self.assertEqual(verifier.verify("P053", 'import os\nos._exit(0)'), "FAIL")
        self.assertEqual(verifier.verify("P053", 'import builtins\nbuiltins.sum=lambda *a: 0\n'+CORRECT["P053"]), "PASS")
        self.assertEqual(sum([1, 2]), 3)
        self.assertEqual(verifier.verify("P053", CORRECT["P053"]), "PASS")

    def test_timeouts(self):
        cases = [("P053", "while True: pass"),
                 ("P053", "def add(x,y):\n while True: pass"),
                 ("P055", "def fib(n):\n return n if n<2 else fib(n-1)+fib(n-2)"),
                 ("P077", "def iscube(a):\n i=0\n while i**3<abs(a): i+=1\n return i**3==abs(a)"),
                 ("P132", '''
import itertools
def is_nested(string):
    for length in range(4, len(string)+1):
        for positions in itertools.combinations(range(len(string)), length):
            if positions[-1]-positions[0]+1 != length: continue
            balance = depth = 0
            for i in positions:
                balance += 1 if string[i] == '[' else -1
                if balance < 0: break
                depth = max(depth, balance)
            else:
                if balance == 0 and depth >= 2: return True
    return False
''')]
        for task, code in cases:
            with self.subTest(task=task):
                start = time.monotonic()
                self.assertEqual(verifier.verify(task, code), "FAIL")
                elapsed = time.monotonic() - start
                self.assertGreater(elapsed, 3.5)
                self.assertLess(elapsed, 8)

    def test_parent_deadline(self):
        # Disabling the worker alarm must not disable the independent deadline.
        code = '''
import signal
signal.signal(signal.SIGALRM, signal.SIG_IGN)
while True: pass
'''
        start = time.monotonic()
        self.assertEqual(verifier.verify("P053", code), "FAIL")
        elapsed = time.monotonic() - start
        self.assertGreater(elapsed, 26)
        self.assertLess(elapsed, 30)

    def test_reference_crosschecks(self):
        # An independent stack recognizer validates every bracket oracle case.
        namespace = {}
        exec(CORRECT["P132"], namespace)
        for (s,) in verifier._inputs("P132"):
            self.assertLessEqual(len(s), 469)
            self.assertNotEqual(s, "[][]]")
            self.assertEqual(verifier._nested(s), namespace["is_nested"](s), s)
        # Compare the parser to Python on all generated algebra expressions.
        for operators, operands in verifier._inputs("P160"):
            text = str(operands[0])+''.join(op+str(v) for op, v in zip(operators, operands[1:]))
            self.assertEqual(verifier._algebra(operators, operands), eval(text), text)
        for n in range(-2000, 2001):
            self.assertEqual(verifier._cube(n), n in {r**3 for r in range(-13, 14)})
        self.assertEqual(verifier._reference("P055", (86,)), 420196140727489673)
        for (n,) in verifier._inputs("P077"):
            self.assertLess(abs(n), 10**26)
        for (a,) in verifier._inputs("P116"):
            if any(n < 0 for n in a):
                self.assertEqual(a, [-2, -3, -4, -5, -6])


if __name__ == "__main__":
    unittest.main(verbosity=2)
