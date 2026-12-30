"""Run with python3 -m unittest -v test_verifier (stdlib only)."""

import concurrent.futures
import time
import unittest

from verifier import _NAMES, _cases, verify


CORRECT = {
    "P015": '''
def string_sequence(n):
    out = []
    i = 0
    while i <= n:
        out.append(str(i))
        i += 1
    return ' '.join(out)
''',
    "P019": '''
def sort_numbers(numbers):
    from collections import Counter
    counts = Counter(numbers.split())
    return ' '.join(w for w in 'zero one two three four five six seven eight nine'.split()
                    for _ in range(counts[w]))
''',
    "P028": '''
def concatenate(strings):
    result = ''
    for s in strings:
        result += s
    return result
''',
    "P035": '''
def max_element(l):
    return sorted(l)[-1]
''',
    "P043": '''
def pairs_sum_to_zero(l):
    seen = set()
    for n in l:
        if -n in seen:
            return True
        seen.add(n)
    return False
''',
    "P047": '''
from statistics import median
''',
    "P053": '''
def add(x, y):
    return x - (-y)
''',
    "P055": '''
def fib(n):
    def pair(k):
        if k == 0:
            return 0, 1
        a, b = pair(k // 2)
        c, d = a * (2 * b - a), a*a + b*b
        return (d, c+d) if k % 2 else (c, d)
    return pair(n)[0]
''',
    "P064": '''
def vowels_count(s):
    return sum(s.count(c) for c in 'aeiouAEIOU') + int(bool(s) and s[-1] in 'yY')
''',
    "P075": '''
def is_multiply_prime(a):
    if a < 2:
        return False
    count, d = 0, 2
    while d*d <= a:
        while a % d == 0:
            count += 1
            a //= d
        d += 1
    return count + int(a > 1) == 3
''',
    "P077": '''
def iscube(a):
    a = abs(a)
    if a < 2:
        return True
    x = 1 << ((a.bit_length() + 2) // 3)
    while True:
        y = (2*x + a // (x*x)) // 3
        if y >= x:
            return x*x*x == a
        x = y
''',
    "P095": '''
def check_dict_case(dict):
    if not dict:
        return False
    lower = upper = True
    for key in dict:
        if not isinstance(key, str):
            return False
        lower = lower and key.islower()
        upper = upper and key.isupper()
    return lower or upper
''',
    "P107": '''
def even_odd_palindrome(n):
    numbers = [i for i in range(1, n+1) if str(i)[::-1] == str(i)]
    return sum(i % 2 == 0 for i in numbers), sum(i % 2 == 1 for i in numbers)
''',
    "P111": '''
def histogram(test):
    letters = test.split()
    if not letters:
        return {}
    counts = {c: letters.count(c) for c in set(letters)}
    peak = max(counts.values())
    return {c: n for c, n in counts.items() if n == peak}
''',
    "P116": '''
def sort_array(arr):
    return sorted(arr, key=lambda n: (n.bit_count(), n))
''',
    "P121": '''
def solution(lst):
    return sum(n for n in lst[::2] if n % 2 != 0)
''',
    "P125": r'''
import re
def split_words(txt):
    if re.search(r'\s', txt):
        return txt.split()
    if ',' in txt:
        return txt.split(',')
    return sum('a' <= c <= 'z' and (ord(c)-ord('a')) % 2 == 1 for c in txt)
''',
    "P131": '''
def digits(n):
    product, found = 1, False
    while n:
        n, d = divmod(n, 10)
        if d % 2:
            found = True
            product *= d
    return product if found else 0
''',
    "P132": '''
def is_nested(string):
    first = string.find('[')
    second = string.find('[', first + 1)
    return first >= 0 and second >= 0 and string[second + 1:].count(']') >= 2
''',
    "P160": '''
def do_algebra(operator, operand):
    text = str(operand[0])
    for op, n in zip(operator, operand[1:]):
        text += op + str(n)
    return eval(text, {'__builtins__': {}})
''',
}


MUTANTS = {
    "P015": ["return ' '.join(map(str, range(n)))", "return ''.join(map(str, range(n+1)))",
             "return ' '.join(map(str, range(1, n+1)))"],
    "P019": ["return ' '.join(sorted(numbers.split()))",
             "return ' '.join(sorted(set(numbers.split()), key='zero one two three four five six seven eight nine'.split().index))",
             "return numbers"],
    "P028": ["return ' '.join(strings)", "return ''.join(sorted(strings))", "return str(strings)"],
    "P035": ["return max([0] + l)", "return min(l)", "return l[-1]"],
    "P043": ["return any(-x in l for x in l)", "return sum(l) == 0",
             "return any(-x in l for x in l if x != 0)",
             "return len(set(map(abs, l))) != len(l)"],
    "P047": ["return sorted(l)[len(l)//2]", "return l[len(l)//2]", "return sum(l)/len(l)"],
    "P053": ["return x*y", "return abs(x+y)", "return float(x+y)"],
    "P055": ["return n", "return round(((1+5**0.5)/2)**n / 5**0.5)",
             "a, b = 0, 1\nfor _ in range(n+1): a, b = b, a+b\nreturn a"],
    "P064": ["return sum(c in 'aeiou' for c in s) + int(s.endswith('y'))",
             "return sum(c in 'aeiouy' for c in s.lower())",
             "return sum(c in 'aeiou' for c in s.lower())"],
    "P075": ["return a in (30, 42, 66, 70, 78)", "return a > 1 and a % 2 == 0",
             "return a in (8, 12, 18, 20, 27, 28, 30, 42)"],
    "P077": ["return a >= 0 and round(a**(1/3))**3 == a",
             "return round(abs(a)**(1/3))**3 == abs(a)",
             "return abs(abs(a)**(1/3) - round(abs(a)**(1/3))) < 1e-4"],
    "P095": ["return all(isinstance(k, str) and k.islower() for k in dict) or all(isinstance(k, str) and k.isupper() for k in dict)",
             "return bool(dict) and all(isinstance(k, str) and k.islower() for k in dict)",
             "return bool(dict) and (all(isinstance(k,str) and k == k.lower() for k in dict) or all(isinstance(k,str) and k == k.upper() for k in dict))"],
    "P107": ["return tuple(sum(str(i)==str(i)[::-1] and i%2==r for i in range(1,n)) for r in (0,1))",
             "return tuple(sum(str(i)==str(i)[::-1] and i%2==r for i in range(n+1)) for r in (0,1))",
             "return [sum(str(i)==str(i)[::-1] and i%2==r for i in range(1,n+1)) for r in (0,1)]"],
    "P111": ["return {c:test.split().count(c) for c in set(test.split())}",
             "xs = test.split()\nreturn {max(xs, key=xs.count): max(map(xs.count, xs))} if xs else {}",
             "return {c:1 for c in test.split()}"],
    "P116": ["return sorted(arr)", "return sorted(arr, key=int.bit_count)",
             "return sorted(arr, key=lambda n:(-n.bit_count(),n))"],
    "P121": ["return sum(x for x in lst[1::2] if x%2)", "return sum(x for x in lst if x%2)",
             "return sum(x for x in lst[::2] if x%2 and x>0)"],
    "P125": ["return txt.split() if ' ' in txt else txt.split(',') if ',' in txt else sum(c in 'bdfhjlnprtvxz' for c in txt)",
             "return txt.split(',') if ',' in txt else txt.split() if any(c.isspace() for c in txt) else sum(c in 'bdfhjlnprtvxz' for c in txt)",
             "return txt.split() if any(c.isspace() for c in txt) else txt.split(',') if ',' in txt else len(set(txt) & set('bdfhjlnprtvxz'))"],
    "P131": ["import math\nreturn math.prod(int(c) for c in str(n))",
             "return sum(int(c) for c in str(n) if int(c)%2)",
             "import math\nreturn math.prod(int(c) for c in str(n) if int(c)%2)"],
    "P132": ["return '[[]]' in string",
             "return string.count('[') >= 2 and string.count(']') >= 2",
             "depth = 0\nfor c in string:\n    depth = max(0, depth + (1 if c == '[' else -1))\n    if depth >= 2: return True\nreturn False"],
    "P160": ["result = operand[0]\nfor op,n in zip(operator,operand[1:]): result=eval(str(result)+op+str(n))\nreturn result",
             "s = str(operand[0])\nfor op,n in zip(operator,operand[1:]): s+=op.replace('//','/')+str(n)\nreturn eval(s)",
             "s = str(operand[0])\nfor op,n in zip(operator,operand[1:]): s+=op.replace('**','^')+str(n)\nreturn eval(s)"],
}

PARAMETERS = {
    "P015": "n", "P019": "numbers", "P028": "strings", "P035": "l",
    "P043": "l", "P047": "l", "P053": "x,y", "P055": "n", "P064": "s",
    "P075": "a", "P077": "a", "P095": "dict", "P107": "n", "P111": "test",
    "P116": "arr", "P121": "lst", "P125": "txt", "P131": "n", "P132": "string",
    "P160": "operator,operand",
}


class VerifierTests(unittest.TestCase):
    def test_correct_implementations(self):
        self.assertEqual(set(CORRECT), set(_NAMES))
        for task, source in CORRECT.items():
            with self.subTest(task=task):
                self.assertTrue(_cases(task))
                self.assertEqual(verify(task, source), "PASS")

    def test_mutants(self):
        for task, bodies in MUTANTS.items():
            for index, body in enumerate(bodies):
                source = 'def ' + _NAMES[task] + '(' + PARAMETERS[task] + '):\n'
                source += '\n'.join('    ' + line for line in body.splitlines())
                with self.subTest(task=task, mutant=index):
                    self.assertEqual(verify(task, source), "FAIL")

    def test_bad_programs_and_arguments(self):
        programs = ["", "def add(:", "add = 3", "raise RuntimeError()",
                    "def add(x,y): raise RuntimeError()", "def add(x,y): return True",
                    "def add(x,y): return str(x+y)", "import os; os._exit(0)",
                    "def add(x,y): return float('nan')",
                    "def add(x,y): return float('inf')",
                    "def add(x,y): return 'x' * (2**31)",
                    "def add(x,y):\n    a=[]\n    a.append(a)\n    return a"]
        for source in programs:
            with self.subTest(source=source):
                self.assertEqual(verify("P053", source), "FAIL")
        for task, source in [("P999", CORRECT["P053"]), (None, ""), ([], ""), ("P053", None)]:
            self.assertEqual(verify(task, source), "FAIL")

    def test_noise_is_not_a_result(self):
        source = r'''
import os, sys
print('PASS')
print('{"results": []}', file=sys.stderr)
os.write(1, b'FAIL\n' * 10000)
def add(x,y):
    print(x,y)
    return x+y
'''
        self.assertEqual(verify("P053", source), "PASS")
        self.assertEqual(verify("P053", "print('PASS')\ndef add(x,y): return 0"), "FAIL")

    def test_in_place_mutation_and_repeated_calls(self):
        self.assertEqual(verify("P035", "def max_element(l):\n    l.sort()\n    return l.pop()"), "PASS")
        self.assertEqual(verify("P116", "def sort_array(arr):\n    arr.sort(key=lambda n:(n.bit_count(),n))\n    return arr"), "PASS")
        self.assertEqual(verify("P035", CORRECT["P035"]), "PASS")

    def test_timeouts(self):
        programs = ["while True: pass", "def add(x,y):\n    while True: pass",
                    "import time\ndef add(x,y): time.sleep(60); return x+y"]
        start = time.monotonic()
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(lambda source: verify("P053", source), programs))
        self.assertEqual(results, ["FAIL"] * 3)
        self.assertLess(time.monotonic() - start, 30)


if __name__ == "__main__":
    unittest.main(verbosity=2)
