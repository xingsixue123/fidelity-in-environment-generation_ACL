"""Self-contained regression checks; no external task/reference files needed."""

import itertools
import time
import unittest

import verifier


CORRECT = {
    "P015": 'def string_sequence(n):\n    return " ".join(map(str, range(n+1)))',
    "P019": '''
def sort_numbers(numbers):
    names = 'zero one two three four five six seven eight nine'.split()
    return ' '.join(sorted(numbers.split(), key=names.index))
''',
    "P028": 'def concatenate(strings):\n    return "".join(strings)',
    "P035": 'def max_element(l):\n    return max(l)',
    "P043": '''
def pairs_sum_to_zero(l):
    from collections import Counter
    counts = Counter(l)
    return counts[0] >= 2 or any(x != 0 and -x in counts for x in counts)
''',
    "P047": 'from statistics import median',
    "P053": 'def add(x, y):\n    return x + y',
    "P055": '''
def fib(n):
    a, b = 0, 1
    for i in range(n):
        a, b = b, a + b
    return a
''',
    "P064": '''
def vowels_count(s):
    s = s.lower()
    return sum(s.count(v) for v in 'aeiou') + s.endswith('y')
''',
    "P075": '''
def is_multiply_prime(a):
    if a <= 1:
        return False
    factors = 0
    p = 2
    while p * p <= a:
        while a % p == 0:
            factors += 1
            a //= p
        p += 1
    return factors + (a > 1) == 3
''',
    "P077": '''
def iscube(a):
    a = abs(a)
    if a < 2:
        return True
    x = 1 << ((a.bit_length() + 2) // 3)
    while True:
        y = (2*x + a//(x*x)) // 3
        if y >= x:
            return x*x*x == a
        x = y
''',
    "P095": '''
def check_dict_case(d):
    if not d or any(not isinstance(k, str) for k in d):
        return False
    return all(k.islower() for k in d) or all(k.isupper() for k in d)
''',
    "P107": '''
def even_odd_palindrome(n):
    p = [i for i in range(1, n+1) if str(i) == str(i)[::-1]]
    return (sum(i % 2 == 0 for i in p), sum(i % 2 == 1 for i in p))
''',
    "P111": '''
def histogram(test):
    from collections import Counter
    count = Counter(test.split())
    return {k:v for k,v in count.items() if v == max(count.values())}
''',
    "P116": '''
def sort_array(arr):
    arr.sort(key=lambda x: (bin(x).count('1'), x))
    return arr
''',
    "P121": 'def solution(lst):\n    return sum(x for x in lst[::2] if x % 2)',
    "P125": '''
def split_words(txt):
    if any(c.isspace() for c in txt):
        return txt.split()
    if ',' in txt:
        return txt.split(',')
    return sum('a' <= c <= 'z' and (ord(c)-ord('a')) % 2 == 1 for c in txt)
''',
    "P131": '''
def digits(n):
    result = 1
    found = False
    while n:
        n, digit = divmod(n, 10)
        if digit % 2:
            result *= digit
            found = True
    return result if found else 0
''',
    "P132": '''
def is_nested(string):
    for start in range(len(string)):
        level = 0
        deepest = 0
        for c in string[start:]:
            level += 1 if c == '[' else -1
            deepest = max(deepest, level)
            if level < 0:
                break
            if level == 0:
                if deepest >= 2:
                    return True
                break
    return False
''',
    "P160": '''
def do_algebra(operator, operand):
    expression = str(operand[0])
    for op, value in zip(operator, operand[1:]):
        expression += op + str(value)
    return eval(expression)
''',
}


# Each mutation has a concrete common error, rather than merely returning junk.
WRONG = {
    "P015": [
        'def string_sequence(n): return " ".join(map(str, range(n)))',
        'def string_sequence(n): return " ".join(map(str, range(n+1))) + " "',
    ],
    "P019": [
        'def sort_numbers(numbers): return " ".join(sorted(numbers.split()))',
        CORRECT['P019'].replace('numbers.split()', 'set(numbers.split())'),
    ],
    "P028": [
        'def concatenate(strings): return " ".join(strings)',
        'def concatenate(strings): return "".join(strings).strip()',
    ],
    "P035": [
        'def max_element(l): return min(l)',
        'def max_element(l): return max([0] + l)',
        'def max_element(l): return l[-1]',
    ],
    "P043": [
        'def pairs_sum_to_zero(l): return any(-x in l for x in l)',
        'def pairs_sum_to_zero(l): return any(x != 0 and -x in l for x in l)',
        'def pairs_sum_to_zero(l): return bool(l) and sum(l) == 0',
    ],
    "P047": [
        'def median(l): return sorted(l)[len(l)//2]',
        'def median(l): return sum(l)/len(l)',
        'def median(l):\n s=sorted(l); n=len(l); return s[n//2] if n%2 else (s[n//2-1]+s[n//2])//2',
    ],
    "P053": [
        'def add(x,y): return abs(x+y)',
        'def add(x,y): return float(x)+float(y)',
        'def add(x,y): return (x+y) % (2**32)',
    ],
    "P055": [
        CORRECT['P055'].replace('return a', 'return b'),
        'def fib(n): return round(((1+5**0.5)/2)**n / 5**0.5)',
    ],
    "P064": [
        'def vowels_count(s): return sum(c.lower() in "aeiouy" for c in s)',
        'def vowels_count(s): return sum(c in "aeiou" for c in s) + s.endswith("y")',
        'def vowels_count(s): return sum(c.lower() in "aeiou" for c in s)',
    ],
    "P075": [
        'def is_multiply_prime(a): return a in {30,42,66,70,78}',
        'def is_multiply_prime(a): return a > 0 and a % 6 == 0',
    ],
    "P077": [
        'def iscube(a): return a >= 0 and round(a**(1/3))**3 == a',
        'def iscube(a): return abs(round(abs(a)**(1/3))**3-abs(a)) <= 1',
        'def iscube(a): return int(abs(a)**(1/3))**3 == abs(a)',
    ],
    "P095": [
        'def check_dict_case(d): return all(isinstance(k,str) and (k.islower() or k.isupper()) for k in d)',
        'def check_dict_case(d): return bool(d) and (all(str(k)==str(k).lower() for k in d) or all(str(k)==str(k).upper() for k in d))',
    ],
    "P107": [
        CORRECT['P107'].replace('range(1, n+1)', 'range(1, n)'),
        CORRECT['P107'].replace('range(1, n+1)', 'range(0, n+1)'),
        CORRECT['P107'].replace('i % 2 == 0', 'len(str(i)) % 2 == 0').replace('i % 2 == 1', 'len(str(i)) % 2 == 1'),
    ],
    "P111": [
        'def histogram(test):\n from collections import Counter\n return dict(Counter(test.split()))',
        'def histogram(test):\n from collections import Counter\n return dict(Counter(test.split()).most_common(1))',
    ],
    "P116": [
        'def sort_array(arr): return sorted(arr)',
        'def sort_array(arr): return sorted(arr, key=int.bit_count)',
        'def sort_array(arr): return sorted(set(arr), key=lambda x:(x.bit_count(),x))',
    ],
    "P121": [
        'def solution(lst): return sum(x for x in lst[1::2] if x%2)',
        'def solution(lst): return sum(x for x in lst[::2] if x%2 and x>0)',
        'def solution(lst): return sum(x for x in lst if x%2)',
    ],
    "P125": [
        CORRECT['P125'].replace("if any(c.isspace() for c in txt):", "if ' ' in txt:"),
        CORRECT['P125'].replace("return txt.split(',')", "return [x for x in txt.split(',') if x]"),
        CORRECT['P125'].replace("% 2 == 1", "% 2 == 0"),
        CORRECT['P125'].replace("if any(c.isspace() for c in txt):", "if ',' in txt: return txt.split(',')\n    if any(c.isspace() for c in txt):"),
    ],
    "P131": [
        'def digits(n):\n import math\n return math.prod(int(c) for c in str(n) if int(c)%2)',
        'def digits(n):\n import math\n return math.prod(int(c) for c in str(n))',
        'def digits(n):\n import math\n odds={int(c) for c in str(n) if int(c)%2}\n return math.prod(odds) if odds else 0',
    ],
    "P132": [
        'def is_nested(string): return "[[" in string',
        'def is_nested(string): return "[[]]" in string',
        '''
def is_nested(string):
    pattern = iter('[[]]')
    target = next(pattern)
    for c in string:
        if c == target:
            target = next(pattern, None)
            if target is None:
                return True
    return False
''',
    ],
    "P160": [
        '''
def do_algebra(operator, operand):
    result = operand[0]
    for op, x in zip(operator, operand[1:]):
        result = eval(str(result) + op + str(x))
    return result
''',
        CORRECT['P160'].replace('expression += op', 'expression += ("/" if op=="//" else op)'),
        CORRECT['P160'].replace('expression += op', 'expression += ("^" if op=="**" else op)'),
    ],
}


class GraderTests(unittest.TestCase):
    def test_independent_correct_programs(self):
        for task, code in CORRECT.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, code), 'PASS')

    def test_plausible_wrong_programs(self):
        for task, mutations in WRONG.items():
            for index, code in enumerate(mutations):
                with self.subTest(task=task, mutation=index):
                    self.assertEqual(verifier.verify(task, code), 'FAIL')

    def test_bad_programs_and_api(self):
        for code in [
            '', 'def add(:', 'add = 7',
            'def add(x,y): raise ValueError("oops")',
            'raise SystemExit(0)', 'import os; os._exit(0)',
            'import module_that_does_not_exist_27364',
            'def add(x,y): return str(x+y)',
            'def add(x,y): return float("nan")',
            'def add(x,y): return float("inf")',
            'async def add(x,y): return x+y',
        ]:
            with self.subTest(code=code):
                self.assertEqual(verifier.verify('P053', code), 'FAIL')
        for task, code in [('unknown', ''), (None, ''), ([], ''), ('P053', None), ('P053', b'')]:
            self.assertEqual(verifier.verify(task, code), 'FAIL')

    def test_noisy_output_does_not_break_protocol(self):
        code = '''
import os
print('PASS\\nFAIL\\n["i","123"]')
def add(x,y):
    print('debug', x, y)
    os.write(1, b'not a result\\n')
    os.write(2, b'debug stderr\\n')
    return x+y
'''
        self.assertEqual(verifier.verify('P053', code), 'PASS')

    def test_return_types(self):
        self.assertEqual(verifier.verify('P077', CORRECT['P077'] + '''
cube_bool = iscube
def iscube(a): return int(cube_bool(a))
'''), 'FAIL')
        self.assertEqual(verifier.verify('P107', CORRECT['P107'] + '''
counts = even_odd_palindrome
def even_odd_palindrome(n): return list(counts(n))
'''), 'FAIL')
        self.assertEqual(verifier.verify('P116', CORRECT['P116'] + '''
sorted_list = sort_array
def sort_array(arr): return tuple(sorted_list(arr))
'''), 'FAIL')

    def test_stale_state(self):
        self.assertEqual(verifier.verify('P015', '''
cached = None
def string_sequence(n):
    global cached
    if cached is None:
        cached = ' '.join(map(str, range(n+1)))
    return cached
'''), 'FAIL')

    def test_timeout_and_recovery(self):
        for code in ['while True: pass', 'def add(x,y):\n    while True: pass',
                     'import time\ndef add(x,y): time.sleep(1000)']:
            with self.subTest(code=code):
                start = time.monotonic()
                self.assertEqual(verifier.verify('P053', code), 'FAIL')
                self.assertLess(time.monotonic() - start, 12)
        self.assertEqual(verifier.verify('P053', CORRECT['P053']), 'PASS')

    def test_nested_oracle_against_balanced_intervals(self):
        def independent(text):
            for start in range(len(text)):
                balance = high = 0
                for c in text[start:]:
                    balance += 1 if c == '[' else -1
                    high = max(high, balance)
                    if balance < 0:
                        break
                    if balance == 0 and high >= 2:
                        return True
            return False
        for length in range(12):
            for chars in itertools.product('[]', repeat=length):
                text = ''.join(chars)
                self.assertEqual(verifier._nested(text), independent(text), text)

    def test_cube_oracle_against_enumerated_cubes(self):
        cubes = {n**3 for n in range(-20, 21)}
        for n in range(-8000, 8001):
            self.assertEqual(verifier._is_cube(n), n in cubes)

    def test_algebra_oracle_against_trusted_expressions(self):
        for (operators, operands), expected in verifier._cases('P160'):
            expression = str(operands[0]) + ''.join(
                op + str(n) for op, n in zip(operators, operands[1:]))
            # This text comes only from our own bounded test generator, never
            # from a submitted program or from its return values.
            self.assertEqual(expected, eval(expression, {'__builtins__': {}}), expression)


if __name__ == '__main__':
    unittest.main()
