"""Local validation: python3 -m unittest -v test_verifier.

These implementations and mutations were written solely from the supplied tasks.
They are not imported or used by the grader.
"""

import itertools
import textwrap
import time
import unittest

import verifier


CORRECT = {
    "P015": "def string_sequence(n): return ' '.join(str(i) for i in range(n + 1))",
    "P019": '''
        def sort_numbers(numbers):
            names = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine']
            return ' '.join(sorted(numbers.split(), key=names.index))
    ''',
    "P028": "def concatenate(strings): return ''.join(strings)",
    "P035": "def max_element(l): return max(l)",
    "P043": '''
        def pairs_sum_to_zero(l):
            for i, x in enumerate(l):
                for y in l[i + 1:]:
                    if x + y == 0:
                        return True
            return False
    ''',
    "P047": "from statistics import median",
    "P053": "def add(x, y): return x + y",
    "P055": '''
        def fib(n):
            a, b = 0, 1
            for _ in range(n):
                a, b = b, a + b
            return a
    ''',
    "P064": '''
        def vowels_count(s):
            count = 0
            for i, c in enumerate(s.lower()):
                if c in 'aeiou' or c == 'y' and i == len(s) - 1:
                    count += 1
            return count
    ''',
    "P075": '''
        def is_multiply_prime(a):
            if a < 2: return False
            factors, divisor = 0, 2
            while divisor * divisor <= a:
                while a % divisor == 0:
                    factors += 1
                    a //= divisor
                divisor += 1
            factors += a > 1
            return factors == 3
    ''',
    "P077": '''
        def iscube(a):
            a = abs(a)
            if a < 2: return True
            root = 1 << ((a.bit_length() + 2) // 3)
            while True:
                next_root = (2 * root + a // (root * root)) // 3
                if next_root >= root:
                    return root ** 3 == a
                root = next_root
    ''',
    "P095": '''
        def check_dict_case(dict):
            if not dict: return False
            if any(not isinstance(k, str) for k in dict): return False
            return all(k.isupper() for k in dict) or all(k.islower() for k in dict)
    ''',
    "P107": '''
        def even_odd_palindrome(n):
            palindromes = [v for v in range(1, n + 1) if str(v) == str(v)[::-1]]
            return (sum(v % 2 == 0 for v in palindromes), sum(v % 2 == 1 for v in palindromes))
    ''',
    "P111": '''
        def histogram(test):
            words = test.split()
            if not words: return {}
            counts = {word: words.count(word) for word in words}
            highest = max(counts.values())
            return {word: count for word, count in counts.items() if count == highest}
    ''',
    "P116": "def sort_array(arr): return sorted(arr, key=lambda n: (n.bit_count(), n))",
    "P121": "def solution(lst): return sum(x for x in lst[::2] if x % 2)",
    "P125": '''
        def split_words(txt):
            if any(c.isspace() for c in txt): return txt.split()
            if ',' in txt: return txt.split(',')
            return sum('a' <= c <= 'z' and (ord(c) - ord('a')) % 2 == 1 for c in txt)
    ''',
    "P131": '''
        def digits(n):
            product, found = 1, False
            while n:
                n, digit = divmod(n, 10)
                if digit % 2:
                    product *= digit
                    found = True
            return product if found else 0
    ''',
    "P132": '''
        def is_nested(string):
            opened, remaining = 0, string.count(']')
            for c in string:
                if c == '[': opened += 1
                else: remaining -= 1
                if opened >= 2 and remaining >= 2: return True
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
CORRECT = {task: textwrap.dedent(source) for task, source in CORRECT.items()}


WRONG = {
    "P015": [
        "def string_sequence(n): return ' '.join(map(str, range(n)))",
        "def string_sequence(n): return ' '.join(map(str, range(n + 1))) + ' '",
    ],
    "P019": [
        "def sort_numbers(numbers): return ' '.join(sorted(numbers.split()))",
        CORRECT["P019"].replace("numbers.split()", "set(numbers.split())"),
    ],
    "P028": [
        "def concatenate(strings): return ' '.join(strings)",
        "def concatenate(strings): return ''.join(strings).strip()",
    ],
    "P035": [
        "def max_element(l): return l[-1]",
        "def max_element(l): return max([0] + l)",
    ],
    "P043": [
        "def pairs_sum_to_zero(l): return any(-x in l for x in l)",
        "def pairs_sum_to_zero(l): return any(x != 0 and -x in l for x in l)",
        "def pairs_sum_to_zero(l): return len(l) >= 2 and sum(l) == 0",
    ],
    "P047": [
        "def median(l): return sorted(l)[len(l) // 2]",
        "def median(l): return sum(l) / len(l)",
        "def median(l): return (sorted(l)[(len(l)-1)//2] + sorted(l)[len(l)//2]) // 2",
    ],
    "P053": [
        "def add(x, y): return x - y",
        "def add(x, y): return int(float(x) + float(y))",
    ],
    "P055": [
        CORRECT["P055"].replace("return a", "return b"),
        CORRECT["P055"].replace("range(n)", "range(max(1, n))"),
    ],
    "P064": [
        "def vowels_count(s): return sum(c in 'aeiouy' for c in s.lower())",
        "def vowels_count(s): return sum(c in 'aeiou' for c in s.lower())",
        "def vowels_count(s): return sum(c in 'aeiou' for c in s) + (s[-1] == 'y')",
    ],
    "P075": [
        "def is_multiply_prime(a): return a in {30, 42, 66, 70, 78}",
        CORRECT["P075"].replace("factors == 3", "factors >= 3"),
    ],
    "P077": [
        "def iscube(a): return a >= 0 and round(a ** (1/3)) ** 3 == a",
        "def iscube(a): return round(abs(a) ** (1/3)) ** 3 == abs(a)",
        "def iscube(a): return abs(abs(a) ** (1/3) - round(abs(a) ** (1/3))) < 0.001",
    ],
    "P095": [
        "def check_dict_case(dict): return all(isinstance(k, str) and (k.islower() or k.isupper()) for k in dict)",
        "def check_dict_case(dict): return bool(dict) and (all(isinstance(k, str) and k == k.lower() for k in dict) or all(isinstance(k, str) and k == k.upper() for k in dict))",
    ],
    "P107": [
        CORRECT["P107"].replace("range(1, n + 1)", "range(1, n)"),
        CORRECT["P107"].replace("range(1, n + 1)", "range(0, n + 1)"),
        CORRECT["P107"].replace("v % 2 == 0", "len(str(v)) % 2 == 0").replace("v % 2 == 1", "len(str(v)) % 2 == 1"),
    ],
    "P111": [
        "from collections import Counter\ndef histogram(test): return dict(Counter(test.split()))",
        "from collections import Counter\ndef histogram(test): return dict(Counter(test.split()).most_common(1))",
    ],
    "P116": [
        "def sort_array(arr): return sorted(arr)",
        "def sort_array(arr): return sorted(arr, key=int.bit_count)",
        "def sort_array(arr): return sorted(set(arr), key=lambda n: (n.bit_count(), n))",
    ],
    "P121": [
        "def solution(lst): return sum(x for x in lst[1::2] if x % 2)",
        "def solution(lst): return sum(x for x in lst if x % 2)",
        "def solution(lst): return sum(x for x in lst[::2] if x > 0 and x % 2)",
    ],
    "P125": [
        CORRECT["P125"].replace("any(c.isspace() for c in txt)", "' ' in txt"),
        CORRECT["P125"].replace("% 2 == 1", "% 2 == 0"),
        CORRECT["P125"].replace("return txt.split(',')", "return [word for word in txt.split(',') if word]"),
    ],
    "P131": [
        CORRECT["P131"].replace("return product if found else 0", "return product"),
        CORRECT["P131"].replace("product *= digit", "product += digit"),
    ],
    "P132": [
        "def is_nested(string): return '[[]]' in string",
        "def is_nested(string): return string.count('[') >= 2 and string.count(']') >= 2",
        "def is_nested(string): return '[[' in string",
    ],
    "P160": [
        '''
        def do_algebra(operator, operand):
            result = operand[0]
            for op, value in zip(operator, operand[1:]):
                result = eval(str(result) + op + str(value))
            return result
        ''',
        CORRECT["P160"].replace("expression += op", "expression += op.replace('//', '/')"),
        CORRECT["P160"].replace("expression += op", "expression += op.replace('**', '^')"),
    ],
}


class GraderTests(unittest.TestCase):
    def test_correct_implementations(self):
        for task, code in CORRECT.items():
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, code), "PASS")

    def test_mutations(self):
        for task, sources in WRONG.items():
            for i, code in enumerate(sources):
                with self.subTest(task=task, mutation=i):
                    self.assertEqual(verifier.verify(task, textwrap.dedent(code)), "FAIL")

    def test_return_types(self):
        variants = [
            ("P043", CORRECT["P043"].replace("return True", "return 1").replace("return False", "return 0")),
            ("P107", CORRECT["P107"].replace("return (", "return [").replace("palindromes))", "palindromes)]")),
            ("P116", "def sort_array(arr): return tuple(sorted(arr, key=lambda n: (n.bit_count(), n)))"),
            ("P053", "def add(x, y): return str(x+y)"),
        ]
        for task, code in variants:
            with self.subTest(task=task):
                self.assertEqual(verifier.verify(task, code), "FAIL")

    def test_mutation_and_helpers_allowed(self):
        self.assertEqual(verifier.verify("P116", '''
def sort_array(arr):
    arr.sort(key=lambda n: (n.bit_count(), n))
    return arr
'''), "PASS")
        self.assertEqual(verifier.verify("P053", '''
from dataclasses import dataclass
@dataclass
class Answer:
    value: int
def add(x, y):
    return Answer(x+y).value
'''), "PASS")

    def test_naive_fibonacci_allowed(self):
        self.assertEqual(verifier.verify("P055", '''
def fib(n):
    if n < 2: return n
    return fib(n-1) + fib(n-2)
'''), "PASS")

    def test_noise_and_failures(self):
        self.assertEqual(verifier.verify("P053", "print('PASS\\nFAIL')\n" + CORRECT["P053"]), "PASS")
        self.assertEqual(verifier.verify("P053", "import os\nos.write(1, b'x' * 1000000)\n" + CORRECT["P053"]), "PASS")
        # The parent must read the original regular file, not open this FIFO.
        replacement = "import os, sys\nos.unlink(sys.argv[2])\nos.mkfifo(sys.argv[2])\n"
        self.assertEqual(verifier.verify("P053", replacement + CORRECT["P053"]), "PASS")
        failures = ["", "def add(:", "x = 1", "raise RuntimeError('boom')",
                    "import sys\nsys.exit(0)", "import os\nos._exit(0)",
                    "def add(x,y): raise SystemExit(0)",
                    "def add(x,y): raise KeyboardInterrupt()",
                    "def add(x,y): return object()",
                    "def add(x,y): return float('nan')",
                    "def add(x,y): return 'x' * 2000000"]
        for code in failures:
            with self.subTest(code=code):
                self.assertEqual(verifier.verify("P053", code), "FAIL")
        for task, code in [("UNKNOWN", ""), (None, ""), ([], ""), ("P053", None), ("P053", b"def add(x,y): return x+y")]:
            self.assertEqual(verifier.verify(task, code), "FAIL")

    def test_timeouts_and_parent_survival(self):
        for code in ["while True: pass", "import time\ndef add(x,y): time.sleep(60)"]:
            started = time.monotonic()
            self.assertEqual(verifier.verify("P053", code), "FAIL")
            self.assertLess(time.monotonic() - started, 15)
        self.assertEqual(verifier.verify("P053", CORRECT["P053"]), "PASS")

    def test_subsequence_oracle(self):
        for args, expected in verifier._cases("P132"):
            text = args[0]
            if len(text) <= 10:
                brute = any("".join(text[i] for i in indices) == "[[]]"
                            for indices in itertools.combinations(range(len(text)), 4))
                self.assertEqual(brute, expected, text)

    def test_arithmetic_oracle(self):
        for (operators, operands), expected in verifier._cases("P160"):
            expression = str(operands[0]) + ''.join(op + str(n) for op, n in zip(operators, operands[1:]))
            self.assertEqual(eval(expression, {"__builtins__": {}}), expected, expression)

    def test_cube_oracle(self):
        cubes = {n**3 for n in range(-100, 101)}
        for value in range(-10000, 10001):
            self.assertEqual(verifier._cube(value), value in cubes)

    def test_comparison_contract(self):
        self.assertFalse(verifier._equal(True, 1))
        self.assertFalse(verifier._equal(1, True))
        self.assertFalse(verifier._equal([1, 2], (1, 2)))
        self.assertFalse(verifier._equal(0, 1e-200, approximate=True))
        self.assertFalse(verifier._equal(float("nan"), 1, approximate=True))
        self.assertTrue(verifier._equal(1.0, 1))
        self.assertTrue(verifier._equal(0.1 + 0.2, 0.3, approximate=True))


if __name__ == "__main__":
    unittest.main()
