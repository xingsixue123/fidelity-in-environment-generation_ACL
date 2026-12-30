"""Local regression checks. Run with: python3 -m unittest -v test_verifier"""

import itertools
import os
import time
import unittest
from unittest import mock

import verifier


# These implementations are independent of the grader's result generators.
CORRECT = {
    "P015": '''def string_sequence(n):
    result = []
    i = 0
    while i <= n:
        result.append(str(i))
        i += 1
    return ' '.join(result)
''',
    "P019": '''def sort_numbers(numbers):
    names = 'zero one two three four five six seven eight nine'.split()
    tokens = numbers.split()
    return ' '.join(word for word in names for _ in range(tokens.count(word)))
''',
    "P028": '''def concatenate(strings):
    result = ''
    for s in strings:
        result += s
    return result
''',
    "P035": '''def max_element(l):
    answer = l[0]
    for item in l[1:]:
        if item > answer:
            answer = item
    return answer
''',
    "P043": '''def pairs_sum_to_zero(l):
    seen = set()
    for item in l:
        if -item in seen:
            return True
        seen.add(item)
    return False
''',
    "P047": '''import statistics
def median(l):
    return statistics.median(l)
''',
    "P053": '''def add(x, y):
    return x + y
''',
    "P055": '''def fib(n):
    def doubling(n):
        if n == 0:
            return 0, 1
        a, b = doubling(n // 2)
        c, d = a * (2 * b - a), a * a + b * b
        return (d, c + d) if n % 2 else (c, d)
    return doubling(n)[0]
''',
    "P064": '''def vowels_count(s):
    s = s.lower()
    return sum(s.count(c) for c in 'aeiou') + int(s.endswith('y'))
''',
    "P075": '''def is_multiply_prime(a):
    primes = [n for n in range(2, 100) if all(n % d for d in range(2, n))]
    return any(p * q * r == a for p in primes for q in primes for r in primes)
''',
    "P077": '''def iscube(a):
    n = abs(a)
    if n == 0:
        return True
    x = 1 << ((n.bit_length() + 2) // 3)
    while True:
        y = (2 * x + n // (x * x)) // 3
        if y >= x:
            return x * x * x == n
        x = y
''',
    "P095": '''def check_dict_case(dict):
    cases = set()
    for key in dict:
        if not isinstance(key, str):
            return False
        if key.islower():
            cases.add('lower')
        elif key.isupper():
            cases.add('upper')
        else:
            return False
    return len(cases) == 1
''',
    "P107": '''def even_odd_palindrome(n):
    counts = [0, 0]
    for value in range(1, n + 1):
        digits = list(str(value))
        if digits == list(reversed(digits)):
            counts[value % 2] += 1
    return tuple(counts)
''',
    "P111": '''def histogram(test):
    result = {}
    for letter in test.split():
        result[letter] = result.get(letter, 0) + 1
    if not result:
        return {}
    most = max(result.values())
    return {key: value for key, value in result.items() if value == most}
''',
    "P116": '''def sort_array(arr):
    return sorted(arr, key=lambda n: (bin(n).count('1'), n))
''',
    "P121": '''def solution(lst):
    return sum(filter(lambda n: n & 1, lst[::2]))
''',
    "P125": '''import re
def split_words(txt):
    if re.search(r'\s', txt):
        return txt.split()
    if ',' in txt:
        return txt.split(',')
    return sum('a' <= c <= 'z' and (ord(c) - ord('a')) % 2 == 1 for c in txt)
''',
    "P131": '''def digits(n):
    product = 1
    found = False
    while n:
        n, digit = divmod(n, 10)
        if digit & 1:
            product *= digit
            found = True
    return product if found else 0
''',
    "P132": '''def is_nested(string):
    return any(string[:i].count('[') >= 2 and string[i:].count(']') >= 2
               for i in range(len(string) + 1))
''',
    "P160": '''def do_algebra(operator, operand):
    expression = str(operand[0])
    for op, value in zip(operator, operand[1:]):
        expression += op + str(value)
    return eval(expression, {'__builtins__': {}})
''',
}


WRONG_BODIES = {
    "P015": ["return ' '.join(map(str, range(n)))", "return str(n)"],
    "P019": ["return ' '.join(sorted(numbers.split()))", "return numbers"],
    "P028": ["return ' '.join(strings)", "return ''.join(reversed(strings))"],
    "P035": ["return min(l)", "return max([0] + l)"],
    "P043": ["return any(-x in l for x in l)", "return len(set(l)) < len(l)"],
    "P047": ["return sorted(l)[len(l)//2]", "return sum(l) / len(l)"],
    "P053": ["return abs(x+y)", "return float(x+y)", "return x-y"],
    "P055": ["return n", "return round(((1+5**0.5)/2)**n / 5**0.5)"],
    "P064": ["return sum(c in 'aeiouy' for c in s.lower())",
             "return sum(c in 'aeiou' for c in s) + s.endswith('y')"],
    "P075": ["return a in (30, 42, 66, 70, 78)", "return a > 1 and all(a%d for d in range(2,a))"],
    "P077": ["return a >= 0 and round(abs(a)**(1/3))**3 == a",
             "return round(abs(a)**(1/3))**3 == abs(a)"],
    "P095": ["return bool(dict) and all(isinstance(k,str) for k in dict)",
             "return bool(dict) and all(isinstance(k,str) and k == k.lower() for k in dict)"],
    "P107": ["return tuple(sum(str(i)==str(i)[::-1] and i%2==p for i in range(n)) for p in (0,1))",
             "return [4, 6]"],
    "P111": ["return {c: test.split().count(c) for c in test.split()}",
             "return {} if not test.split() else {test.split()[0]:test.split().count(test.split()[0])}"],
    "P116": ["return sorted(arr)", "return sorted(arr,key=lambda n:bin(n).count('1'))"],
    "P121": ["return sum(n for n in lst[1::2] if n%2)", "return sum(n for n in lst if n%2)"],
    "P125": ["return txt.split() if ' ' in txt else txt.split(',') if ',' in txt else sum(c in 'bdfhjlnprtvxz' for c in txt)",
             "return txt.split(',') if ',' in txt else txt.split() if any(c.isspace() for c in txt) else sum(c in 'bdfhjlnprtvxz' for c in txt)"],
    "P131": ["return sum(int(c) for c in str(n) if int(c)%2)",
             "return __import__('math').prod(int(c) for c in str(n) if int(c)%2)"],
    "P132": ["return '[[]]' in string", "return string.count('[')>=2 and string.count(']')>=2"],
    "P160": ["return sum(operand)",
             "result = operand[0]\n    for op, n in zip(operator,operand[1:]):\n        result = eval(str(result)+op+str(n))\n    return result"],
}

SIGNATURES = {
    "P015": "n", "P019": "numbers", "P028": "strings", "P035": "l",
    "P043": "l", "P047": "l", "P053": "x, y", "P055": "n", "P064": "s",
    "P075": "a", "P077": "a", "P095": "dict", "P107": "n", "P111": "test",
    "P116": "arr", "P121": "lst", "P125": "txt", "P131": "n",
    "P132": "string", "P160": "operator, operand",
}


class GraderTests(unittest.TestCase):
    def test_correct_programs(self):
        for task, code in CORRECT.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, code), "PASS")

    def test_wrong_programs(self):
        for task, bodies in WRONG_BODIES.items():
            for index, body in enumerate(bodies):
                code = f"def {verifier._NAMES[task]}({SIGNATURES[task]}):\n    {body}\n"
                with self.subTest(task=task, mutation=index):
                    self.assertEqual(verifier.verify(task, code), "FAIL")

    def test_errors_and_invalid_api_inputs(self):
        for code in ["not valid Python!", "", "add = 5", "raise SystemExit(0)",
                     "def add(x,y): raise RuntimeError()", "def add(x,y): return None",
                     "def add(x,y): return '0'", "def add(x,y): return True",
                     "def add(x,y): return float('nan')", "def add(x,y): return float('inf')",
                     "import os; os._exit(0)"]:
            with self.subTest(code=code):
                self.assertEqual(verifier.verify("P053", code), "FAIL")
        for task, code in [("P999", ""), (None, ""), ([], ""), ("P053", None),
                           ("P053", "x" * (2 * 1024 * 1024 + 1))]:
            self.assertEqual(verifier.verify(task, code), "FAIL")

    def test_prints_imports_mutation_and_container_types(self):
        noisy = '''import os, sys, math
print('PASS', 'FAIL', file=sys.stderr)
os.write(1, b'["ok",[]]')
def add(x,y):
    print('noise' * 1000)
    return x+y
'''
        self.assertEqual(verifier.verify("P053", noisy), "PASS")
        mutate = '''def median(l):
    l.sort()
    n = len(l)
    answer = l[n//2] if n%2 else (l[n//2-1]+l[n//2])/2
    l.clear()
    return answer
'''
        self.assertEqual(verifier.verify("P047", mutate), "PASS")
        self.assertEqual(verifier.verify("P053", "def add(x,y): return x+y+0.0"), "FAIL")
        self.assertEqual(verifier.verify("P116", CORRECT["P116"].replace(
            "return sorted(arr, key=lambda n: (bin(n).count('1'), n))",
            "return tuple(sorted(arr, key=lambda n: (bin(n).count('1'), n)))")), "FAIL")
        self.assertEqual(verifier.verify("P107", CORRECT["P107"].replace(
            "return tuple(counts)", "return counts")), "FAIL")

    def test_hangs_and_isolation(self):
        # A shorter local timeout exercises the same production cleanup path.
        with mock.patch.object(verifier, "_TIMEOUT", 0.4):
            for code in ["while True: pass", "def add(x,y):\n    while True: pass",
                         "def add(x,y):\n    while True: print('x'*100000)"]:
                started = time.monotonic()
                self.assertEqual(verifier.verify("P053", code), "FAIL")
                self.assertLess(time.monotonic() - started, 3)
        self.assertEqual(verifier.verify("P053", CORRECT["P053"]), "PASS")
        marker = "_GRADER_CANDIDATE_MARKER"
        os.environ.pop(marker, None)
        code = f"import os\nos.environ[{marker!r}] = 'child'\n" + CORRECT["P053"]
        self.assertEqual(verifier.verify("P053", code), "PASS")
        self.assertNotIn(marker, os.environ)

    def test_oracles_against_small_independent_models(self):
        # Enumerate subsequences rather than using the grader's greedy matcher.
        for size in range(9):
            for chars in itertools.product("[]", repeat=size):
                text = "".join(chars)
                expected = any("".join(text[i] for i in indices) == "[[]]"
                               for indices in itertools.combinations(range(size), 4))
                self.assertEqual(verifier._nested(text), expected)
        for n in range(-2000, 2001):
            self.assertEqual(verifier._cube(n), n in {i**3 for i in range(-13, 14)})
        primes = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47]
        products = {a*b*c for a in primes for b in primes for c in primes}
        for n in range(-20, 100):
            self.assertEqual(verifier._three_primes(n), n in products)
        for args, expected in verifier._cases("P160"):
            ops, nums = args
            expression = str(nums[0]) + "".join(op + str(n) for op, n in zip(ops, nums[1:]))
            self.assertEqual(expected, eval(expression, {"__builtins__": {}}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
