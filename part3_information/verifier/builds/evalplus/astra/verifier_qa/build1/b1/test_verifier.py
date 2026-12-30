"""Run with python3 -m unittest -v test_verifier (standard library only)."""

import importlib.util
import math
import time
import unittest

import verifier


ROOT_SOURCE = '''
import math

def poly(xs, x):
    return sum([c * math.pow(x, i) for i, c in enumerate(xs)])

def roots(xs):
    xs = list(xs)
    while xs and xs[-1] == 0:
        xs.pop()
    if len(xs) < 2:
        return []
    if len(xs) == 2:
        return [-xs[0] / xs[1]]
    critical = roots([i * xs[i] for i in range(1, len(xs))])
    bound = 1 + max(abs(c / xs[-1]) for c in xs[:-1])
    points = [-bound] + sorted(x for x in critical if -bound < x < bound) + [bound]
    found = [x for x in points if abs(poly(xs, x)) <= 1e-7]
    for left, right in zip(points, points[1:]):
        fleft, fright = poly(xs, left), poly(xs, right)
        if not ((fleft < 0 < fright) or (fright < 0 < fleft)):
            continue
        best = min((left, right), key=lambda x: abs(poly(xs, x)))
        for _ in range(110):
            middle = (left + right) / 2
            fmiddle = poly(xs, middle)
            if abs(fmiddle) < abs(poly(xs, best)):
                best = middle
            if fmiddle == 0 or middle == left or middle == right:
                break
            if (fmiddle < 0) == (fleft < 0):
                left, fleft = middle, fmiddle
            else:
                right = middle
        found.append(best)
    return found

def find_zero(xs):
    if not any(xs):
        return 0.125
    candidates = roots(xs)
    candidates = [y for x in candidates
                  for y in (x, math.nextafter(x, -math.inf), math.nextafter(x, math.inf))]
    return min(candidates, key=lambda x: abs(poly(xs, x)))
'''


GOOD = {
    "P000": '''
def has_close_elements(numbers, threshold):
    ordered = sorted(numbers)
    return any(abs(a-b) < threshold for a,b in zip(ordered, ordered[1:]))
''',
    "P002": '''
import math
def truncate_number(number):
    return math.modf(number)[0]
''',
    "P006": '''
def parse_nested_parens(paren_string):
    result = []
    for group in paren_string.split():
        balance = 0
        peaks = []
        for character in group:
            balance += {'(': 1, ')': -1}[character]
            peaks.append(balance)
        result.append(max(peaks))
    return result
''',
    "P009": '''
def rolling_max(numbers):
    result = []
    while numbers:
        value = numbers.pop(0)
        result.append(max(result[-1], value) if result else value)
    return result
''',
    "P022": '''
def filter_integers(values):
    return [x for x in values if type(x) == int]
''',
    "P023": 'strlen = len',
    "P032": ROOT_SOURCE,
    "P039": '''
def prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    power, odd = 0, n - 1
    while odd % 2 == 0:
        power += 1
        odd //= 2
    for base in [2, 325, 9375, 28178, 450775, 9780504, 1795265022]:
        if base % n == 0:
            continue
        test = pow(base, odd, n)
        if test == 1:
            continue
        for _ in range(power):
            if test == n - 1:
                break
            test = test ** 2 % n
        else:
            return False
    return True

def prime_fib(n):
    a, b = 1, 1
    while n:
        a, b = b, a+b
        if prime(a):
            n -= 1
    return a
''',
    "P052": '''
def below_threshold(l, t):
    return not any(x >= t for x in l)
''',
    "P063": '''
from functools import lru_cache
@lru_cache(None)
def fibfib(n):
    if n < 3:
        return int(n == 2)
    return fibfib(n-1) + fibfib(n-2) + fibfib(n-3)
''',
    "P076": '''
def is_simple_power(x, n):
    if x == 1:
        return True
    if n == 0:
        return x == 0
    if n == 1:
        return False
    if n == -1:
        return x == -1
    if x == 0:
        return False
    while x != 1:
        if x % n:
            return False
        x //= n
    return True
''',
    "P099": '''
import math
def closest_integer(value):
    number = float(value)
    low, high = math.floor(number), math.ceil(number)
    if number - low < high - number:
        return low
    if number - low > high - number:
        return high
    return low if number < 0 else high
''',
    "P102": '''
def choose_num(x, y):
    for n in range(y, x-1, -1):
        if n % 2 == 0:
            return n
    return -1
''',
    "P112": '''
def reverse_delete(s, c):
    for character in c:
        s = s.replace(character, '')
    return (s, s == s[::-1])
''',
    "P123": '''
def get_odd_collatz(n):
    if n == 1:
        return [1]
    tail = get_odd_collatz(n // 2 if n % 2 == 0 else 3*n+1)
    if n % 2:
        tail.append(n)
    return sorted(tail)
''',
    "P124": '''
import re
def valid_date(date):
    if re.fullmatch(r'[0-9]{2}-[0-9]{2}-[0-9]{4}', date) is None:
        return False
    month, day, year = map(int, date.split('-'))
    if not 1 <= month <= 12:
        return False
    maximum = 29 if month == 2 else (30 if month in [4, 6, 9, 11] else 31)
    return 1 <= day <= maximum
''',
    "P126": '''
from collections import Counter
def is_sorted(lst):
    return lst == sorted(lst) and all(count <= 2 for count in Counter(lst).values())
''',
    "P127": '''
import math
def intersection(interval1, interval2):
    start, end = max(interval1[0], interval2[0]), min(interval1[1], interval2[1])
    length = end - start
    if length < 2:
        return 'NO'
    for divisor in range(2, math.isqrt(length)+1):
        if length % divisor == 0:
            return 'NO'
    return 'YES'
''',
    "P128": '''
def prod_signs(arr):
    if not arr:
        return None
    sign = 1
    magnitude = 0
    for value in arr:
        sign *= (value > 0) - (value < 0)
        magnitude += abs(value)
    return magnitude * sign
''',
    "P135": '''
def can_arrange(arr):
    for index in range(len(arr)-1, 0, -1):
        if arr[index] < arr[index-1]:
            return index
    return -1
''',
}


BAD = {
    "P000": [GOOD["P000"].replace('< threshold', '<= threshold'),
             'def has_close_elements(numbers, threshold):\n return bool(numbers)'],
    "P002": ['def truncate_number(number):\n return int(number)',
             'def truncate_number(number):\n return round(number % 1, 2)'],
    "P006": ['def parse_nested_parens(paren_string):\n return [s.count("(") for s in paren_string.split()]',
             GOOD["P006"].replace('return result', 'return result or [0]')],
    "P009": ['def rolling_max(numbers):\n return sorted(numbers)',
             'def rolling_max(numbers):\n return [max([0]+numbers[:i+1]) for i in range(len(numbers))]'],
    "P022": [GOOD["P022"].replace('type(x) == int', 'isinstance(x, int)'),
             GOOD["P022"].replace('type(x) == int', 'type(x) in (int, float)')],
    "P023": ['def strlen(string):\n return len(string.encode())',
             'def strlen(string):\n return len(string.strip())'],
    "P032": ['def find_zero(xs):\n return -xs[0]/xs[-1]',
             'def find_zero(xs):\n return float("nan")',
             'def find_zero(xs):\n return complex(0, 0)',
             ROOT_SOURCE.replace('return min(candidates, key=lambda x: abs(poly(xs, x)))',
                                 'return round(min(candidates, key=lambda x: abs(poly(xs, x))), 5)')],
    "P039": [GOOD["P039"].replace('n -= 1', 'n -= 2'),
             'def prime_fib(n):\n return [2,3,5,13,89,233,1597,28657,514229,433494437,2971215073,99194853094755496][n-1]'],
    "P052": [GOOD["P052"].replace('x >= t', 'x > t'),
             'def below_threshold(l, t):\n return bool(l) and all(x<t for x in l)'],
    "P063": [GOOD["P063"].replace('n == 2', 'n == 1'),
             GOOD["P063"].replace(' + fibfib(n-3)', '')],
    "P076": [GOOD["P076"].replace('if x == 1:', 'if x <= 1:'),
             'import math\ndef is_simple_power(x,n):\n return x==1 or (x>0 and n>1 and math.log(x,n).is_integer())'],
    "P099": ['def closest_integer(value):\n return round(float(value))',
             'from decimal import Decimal, ROUND_HALF_UP\ndef closest_integer(value):\n return int(Decimal(value).to_integral_value(rounding=ROUND_HALF_UP))'],
    "P102": ['def choose_num(x,y):\n return y-y%2',
             'def choose_num(x,y):\n return next((n for n in range(x,y+1) if n%2==0), -1)'],
    "P112": [GOOD["P112"].replace("s.replace(character, '')", "s.replace(character, '', 1)"),
             GOOD["P112"].replace('return (s, s == s[::-1])', 'return [s, s == s[::-1]]')],
    "P123": [GOOD["P123"].replace('return sorted(tail)', 'return tail'),
             GOOD["P123"].replace('return [1]', 'return []')],
    "P124": [GOOD["P124"].replace("re.fullmatch(r'[0-9]{2}-[0-9]{2}-[0-9]{4}', date)",
                                 "re.fullmatch(r'[0-9]+-[0-9]+-[0-9]+', date.strip())"),
             GOOD["P124"].replace('maximum = 29', 'maximum = 28')],
    "P126": [GOOD["P126"].replace('count <= 2', 'count <= 1'),
             'def is_sorted(lst):\n return lst == sorted(lst)'],
    "P127": [GOOD["P127"].replace('length = end - start', 'length = end - start + 1'),
             GOOD["P127"].replace('return \'YES\'', 'return True')],
    "P128": [GOOD["P128"].replace('return None', 'return 0'),
             GOOD["P128"].replace('return magnitude * sign', 'return sum(arr)')],
    "P135": [GOOD["P135"].replace('range(len(arr)-1, 0, -1)', 'range(1, len(arr))'),
             GOOD["P135"].replace('return index', 'return index - 1')],
}


class GraderTests(unittest.TestCase):
    def test_correct_programs(self):
        for task, code in GOOD.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, code), "PASS")

    def test_wrong_programs(self):
        for task, programs in BAD.items():
            for i, code in enumerate(programs):
                with self.subTest(task=task, variant=i):
                    self.assertEqual(verifier.verify(task, code), "FAIL")

    def test_program_contract(self):
        failures = [
            '', 'return len(string)', '```python\nstrlen = len\n```',
            'Here is the solution:\nstrlen = len',
            'def strlen(string: List[str]):\n return len(string)',
            'strlen = 4', 'strlen = len\nstrlen = None',
            'def strlen(string):\n raise RuntimeError()',
            'raise SystemExit(0)\nstrlen = len',
            'import os\nos._exit(0)\nstrlen = len',
            'def strlen(string):\n raise KeyboardInterrupt()',
            'def strlen(string):\n return input()',
            'print("PASS")\nstrlen = lambda s: 1234',
        ]
        for code in failures:
            with self.subTest(code=code):
                self.assertEqual(verifier.verify('P023', code), 'FAIL')
        successes = [
            'strlen = None\nstrlen = len',
            'strlen = len\nif __name__ == "__main__":\n raise RuntimeError()',
            'def strlen(string):\n print("x"*10000)\n return float(len(string))',
            'def strlen(string):\n return len(string)\ndef unused():\n return math.pow(2,3)',
        ]
        for code in successes:
            with self.subTest(code=code):
                self.assertEqual(verifier.verify('P023', code), 'PASS')
        self.assertEqual(verifier.verify('P032', 'def find_zero(xs):\n return poly(xs, 0)'), 'FAIL')
        for task, code in [(None, ''), ('P001', ''), ([], ''), ('P023', None)]:
            self.assertEqual(verifier.verify(task, code), 'FAIL')

    def test_comparison_contract(self):
        source = GOOD['P009'].replace('return result', 'return tuple(result)')
        self.assertEqual(verifier.verify('P009', source), 'FAIL')
        source = GOOD['P006'].replace('return result', 'return iter(result)')
        self.assertEqual(verifier.verify('P006', source), 'FAIL')
        source = 'class SubList(list):\n pass\n' + GOOD['P009'].replace('return result', 'return SubList(result)')
        self.assertEqual(verifier.verify('P009', source), 'FAIL')
        source = GOOD['P022'].replace('return [x for x in values if type(x) == int]',
                                     'return tuple(x for x in values if type(x) == int)')
        self.assertEqual(verifier.verify('P022', source), 'FAIL')
        source = GOOD['P112'].replace('s == s[::-1]', 'int(s == s[::-1])')
        self.assertEqual(verifier.verify('P112', source), 'PASS')
        source = GOOD['P002'].replace('math.modf(number)[0]', 'math.modf(number)[0] + 0.0000009')
        self.assertEqual(verifier.verify('P002', source), 'PASS')
        source = GOOD['P002'].replace('math.modf(number)[0]', 'math.modf(number)[0] + 0.0000011')
        self.assertEqual(verifier.verify('P002', source), 'FAIL')
        # Mutating polynomial coefficients must not mutate the residual oracle.
        source = 'def find_zero(xs):\n xs[:] = [0, 0]\n return 0'
        self.assertEqual(verifier.verify('P032', source), 'FAIL')
        self.assertTrue(verifier._check(1., [-6, 11, -6, 1], 'residual'))
        self.assertTrue(verifier._check(2., [-6, 11, -6, 1], 'residual'))
        self.assertTrue(verifier._check(3., [-6, 11, -6, 1], 'residual'))
        self.assertFalse(verifier._check(math.inf, [0, 0], 'residual'))
        self.assertFalse(verifier._check(math.nan, [0, 0], 'residual'))
        self.assertTrue(verifier._check(123., [0] * 8, 'residual'))
        self.assertTrue(verifier._check(1e300, [0] * 8, 'residual'))
        self.assertTrue(verifier._check(10 ** 1000, [0] * 8, 'residual'))
        source = ROOT_SOURCE.replace('return 0.125', 'return 1e300')
        self.assertEqual(verifier.verify('P032', source), 'PASS')

    def test_timeouts(self):
        programs = [
            'while True:\n pass',
            'def strlen(string):\n while True:\n  pass',
            'class Stuck:\n def __eq__(self, other):\n  while True:\n   pass\ndef strlen(s):\n return Stuck()',
        ]
        for code in programs:
            with self.subTest(code=code):
                started = time.monotonic()
                self.assertEqual(verifier.verify('P023', code), 'FAIL')
                elapsed = time.monotonic() - started
                self.assertGreaterEqual(elapsed, 3.8)
                self.assertLess(elapsed, 8)

    def test_reproducible_and_isolated(self):
        for _ in range(2):
            self.assertEqual(verifier.verify('P009', GOOD['P009']), 'PASS')
            self.assertEqual(verifier.verify('P023', 'strlen = lambda s: 0'), 'FAIL')
        # A local file and Python globals from one worker do not reach another.
        self.assertEqual(verifier.verify('P023', 'open("marker", "w").write("x")\nstrlen = len'), 'PASS')
        self.assertEqual(verifier.verify('P023', 'import os\nassert not os.path.exists("marker")\nstrlen = len'), 'PASS')

    def test_fixture_invariants(self):
        for task in verifier._FUNCTIONS:
            self.assertGreater(len(verifier._cases(task)), 0)
        for (xs,), _, _ in verifier._cases('P032'):
            self.assertEqual(len(xs) % 2, 0)
            self.assertLessEqual(len(xs), 20)
            self.assertTrue(all(type(c) is int for c in xs))
            self.assertNotEqual(xs, [-6, 11, -6, 1])
        for (s,), _, _ in verifier._cases('P006'):
            self.assertTrue(s == '' or (not s.startswith(' ') and not s.endswith(' ') and '  ' not in s))
        for (n,), _, _ in verifier._cases('P123'):
            self.assertLessEqual(verifier._collatz(n)[1], 961)
            self.assertLessEqual(n, 10 ** 34)
        for (arr,), _, _ in verifier._cases('P135'):
            self.assertEqual(len(arr), len(set(arr)))

    def test_efficiency_requirements(self):
        programs = {
            'P063': GOOD['P063'].replace('@lru_cache(None)\n', ''),
            'P039': GOOD['P039'].replace('if prime(a):',
                                        'if a >= 2 and all(a % d for d in range(2, a)):'),
            'P127': GOOD['P127'].replace('math.isqrt(length)+1', 'length'),
        }
        for task, source in programs.items():
            with self.subTest(task=task):
                started = time.monotonic()
                self.assertEqual(verifier.verify(task, source), 'FAIL')
                self.assertLess(time.monotonic() - started, 12)

    @unittest.skipUnless(importlib.util.find_spec('numpy'), 'numpy is not installed locally')
    def test_numpy_outputs(self):
        source = 'import numpy as np\ndef strlen(s):\n return np.int64(len(s))'
        self.assertEqual(verifier.verify('P023', source), 'PASS')
        source = 'import numpy as np\n' + GOOD['P009'].replace('return result', 'return np.array(result)')
        self.assertEqual(verifier.verify('P009', source), 'FAIL')


if __name__ == '__main__':
    unittest.main()
