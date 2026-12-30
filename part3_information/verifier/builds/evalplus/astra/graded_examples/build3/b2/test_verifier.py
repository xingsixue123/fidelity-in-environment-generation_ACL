"""Local regression checks; uses only the supplied material and the standard library."""

import argparse
import itertools
from pathlib import Path
import re
import time

import verifier


MATERIAL = Path(
    "<data>/"
    "spec_k3_2"
)

CORRECT = {
    "P015": "def string_sequence(n):\n    return ' '.join(map(str, range(n+1)))",
    "P019": """def sort_numbers(numbers):
    order = 'zero one two three four five six seven eight nine'.split()
    counts = {word: 0 for word in order}
    for word in numbers.split(): counts[word] += 1
    return ' '.join(word for word in order for _ in range(counts[word]))
""",
    "P028": "def concatenate(strings):\n    return ''.join(strings)",
    "P035": "def max_element(l):\n    return sorted(l)[-1]",
    "P043": """def pairs_sum_to_zero(l):
    seen = set()
    for n in l:
        if -n in seen: return True
        seen.add(n)
    return False
""",
    "P047": "import statistics\ndef median(l):\n    return statistics.median(l)",
    "P053": "def add(x, y):\n    return x + y",
    "P055": """def fib(n):
    def pair(n):
        if n == 0: return (0, 1)
        a, b = pair(n // 2)
        c = a * (2 * b - a)
        d = a * a + b * b
        return (d, c + d) if n % 2 else (c, d)
    return pair(n)[0]
""",
    "P064": """def vowels_count(s):
    return sum(c.lower() in 'aeiou' for c in s) + (s[-1:].lower() == 'y')
""",
    "P075": """def is_multiply_prime(a):
    if a < 2: return False
    count, divisor = 0, 2
    while divisor * divisor <= a:
        while a % divisor == 0:
            count += 1
            a //= divisor
        divisor += 1
    if a > 1: count += 1
    return count == 3
""",
    "P077": """def iscube(a):
    a = abs(a)
    if a == 0: return True
    x = 1 << ((a.bit_length() + 2) // 3)
    while True:
        y = (2*x + a // (x*x)) // 3
        if y >= x: return x*x*x == a
        x = y
""",
    "P095": """def check_dict_case(d):
    return bool(d) and (all(isinstance(k, str) and k.isupper() for k in d) or
                        all(isinstance(k, str) and k.islower() for k in d))
""",
    "P107": """def even_odd_palindrome(n):
    p = [i for i in range(1, n + 1) if str(i) == str(i)[::-1]]
    odd = sum(i % 2 for i in p)
    return (len(p) - odd, odd)
""",
    "P111": """def histogram(test):
    letters = test.split()
    counts = {c: letters.count(c) for c in set(letters)}
    return {c: v for c, v in counts.items() if v == max(counts.values())}
""",
    "P116": "def sort_array(arr):\n    return sorted(arr, key=lambda n: (bin(n).count('1'), n))",
    "P121": "def solution(lst):\n    return sum(n for n in lst[::2] if n % 2)",
    "P125": """def split_words(txt):
    if any(c.isspace() for c in txt): return txt.split()
    if ',' in txt: return txt.split(',')
    return sum('a' <= c <= 'z' and (ord(c) - ord('a')) % 2 == 1 for c in txt)
""",
    "P131": """def digits(n):
    result, found = 1, False
    while n:
        n, d = divmod(n, 10)
        if d % 2: result, found = result*d, True
    return result if found else 0
""",
    "P132": """def is_nested(string):
    stack = []
    for c in string:
        if c == '[':
            stack.append(False)
        elif stack:
            contains_pair = stack.pop()
            if contains_pair: return True
            if stack: stack[-1] = True
    return False
""",
    "P160": """def do_algebra(operator, operand):
    parts = [str(operand[0])]
    for op, value in zip(operator, operand[1:]): parts.extend([op, str(value)])
    return eval(' '.join(parts))
""",
}

WRONG = {
    "P015": "def string_sequence(n):\n    return ' '.join(map(str, range(n)))",
    "P019": "def sort_numbers(numbers):\n    return ' '.join(sorted(numbers.split()))",
    "P028": "def concatenate(strings):\n    return ' '.join(strings)",
    "P035": "def max_element(l):\n    return max([0] + l)",
    "P043": "def pairs_sum_to_zero(l):\n    return any(-x in l for x in l)",
    "P047": "def median(l):\n    return sorted(l)[len(l)//2]",
    "P053": "def add(x, y):\n    return abs(x) + abs(y)",
    "P055": "def fib(n):\n    return round(((1+5**0.5)/2)**n / 5**0.5)",
    "P064": "def vowels_count(s):\n    return sum(c in 'aeiouy' for c in s.lower())",
    "P075": "def is_multiply_prime(a):\n    return a in [30, 42, 66, 70, 78]",
    "P077": "def iscube(a):\n    return round(abs(a)**(1/3))**3 == abs(a)",
    "P095": "def check_dict_case(d):\n    return bool(d) and all(isinstance(k,str) and (k.islower() or k.isupper()) for k in d)",
    "P107": """def even_odd_palindrome(n):
    p = [i for i in range(1, n) if str(i) == str(i)[::-1]]
    return (sum(i%2 == 0 for i in p), sum(i%2 == 1 for i in p))
""",
    "P111": "import collections\ndef histogram(test):\n    return dict(collections.Counter(test.split()))",
    "P116": "def sort_array(arr):\n    return sorted(arr, key=lambda n: bin(n).count('1'))",
    "P121": "def solution(lst):\n    return sum(x for x in lst[1::2] if x%2)",
    "P125": "def split_words(txt):\n    return txt.split() if ' ' in txt else txt.split(',')",
    "P131": "import math\ndef digits(n):\n    return math.prod(int(c) for c in str(n) if int(c)%2)",
    "P132": "def is_nested(string):\n    return '[[]]' in string and string.count('[') == string.count(']')",
    "P160": """def do_algebra(operator, operand):
    total = operand[0]
    for op, n in zip(operator, operand[1:]): total = eval(str(total) + op + str(n))
    return total
""",
}


def check_oracles():
    for length in range(11):
        for chars in itertools.product('[]', repeat=length):
            s = ''.join(chars)
            expected = False
            for start in range(len(s)):
                balance = highest = 0
                for c in s[start:]:
                    balance += 1 if c == '[' else -1
                    highest = max(highest, balance)
                    if balance < 0: break
                    if balance == 0 and highest >= 2: expected = True
            assert verifier._nested(s) == expected, s
    for (ops, operands), expected in verifier._cases('P160'):
        expr = str(operands[0]) + ''.join(op + str(n) for op, n in zip(ops, operands[1:]))
        assert eval(expr, {'__builtins__': {}}) == expected, expr
    cubes = {n**3 for n in range(-20, 21)}
    for n in range(-8000, 8001):
        assert verifier._cube(n) == (n in cubes), n
    print('Independent oracle checks: PASS', flush=True)


def run(material, examples_only=False):
    total = 0
    errors = []

    def check(label, task, code, expected):
        nonlocal total
        start = time.monotonic()
        actual = verifier.verify(task, code)
        elapsed = time.monotonic() - start
        total += 1
        print(f'{label}: {actual} (expected {expected}; {elapsed:.2f}s)', flush=True)
        if actual != expected or elapsed > 15:
            errors.append((label, expected, actual, elapsed))

    if not examples_only:
        check_oracles()
        for task in CORRECT:
            check('correct ' + task, task, CORRECT[task], 'PASS')
            check('mutant ' + task, task, WRONG[task], 'FAIL')
        for label, task, code, expected in [
            ('unknown task', 'P000', '', 'FAIL'),
            ('invalid task type', [], '', 'FAIL'),
            ('invalid source type', 'P053', None, 'FAIL'),
            ('syntax error', 'P053', 'def add(:', 'FAIL'),
            ('missing function', 'P053', 'x = 1', 'FAIL'),
            ('missing annotation import', 'P028', 'def concatenate(x: List[str]): return "".join(x)', 'FAIL'),
            ('noncallable', 'P053', 'add = 3', 'FAIL'),
            ('exception', 'P053', 'def add(x,y): raise RuntimeError()', 'FAIL'),
            ('SystemExit', 'P053', 'raise SystemExit(0)', 'FAIL'),
            ('early process exit', 'P053', 'import os; os._exit(0)', 'FAIL'),
            ('spoof stdout', 'P053', 'print("PASS")\ndef add(x,y): return 0', 'FAIL'),
            ('load hang', 'P053', 'while True: pass', 'FAIL'),
            ('call hang', 'P053', 'def add(x,y):\n    while True: pass', 'FAIL'),
            ('parent watchdog', 'P053', 'import signal, time\nsignal.signal(signal.SIGALRM, signal.SIG_IGN)\ndef add(x,y):\n    time.sleep(60)\n    return x+y', 'FAIL'),
            ('large printed output', 'P053', 'print("x" * 2000000)\ndef add(x,y): return x+y', 'PASS'),
            ('memory limit', 'P053', 'def add(x,y):\n    waste=bytearray(4*1024**3)\n    return x+y', 'FAIL'),
            ('prints permitted', 'P053', 'print("hello")\ndef add(x,y):\n    print(x,y)\n    return x+y', 'PASS'),
            ('mutation permitted', 'P047', 'def median(l):\n    l.sort()\n    n=len(l)\n    return l[n//2] if n%2 else (l[n//2-1]+l[n//2])/2', 'PASS'),
            ('wrong container', 'P107', 'def even_odd_palindrome(n):\n    p=[i for i in range(1,n+1) if str(i)==str(i)[::-1]]\n    return [sum(i%2==0 for i in p),sum(i%2==1 for i in p)]', 'FAIL'),
            ('state leakage', 'P053', 'total=0\ndef add(x,y):\n    global total\n    total += x+y\n    return total', 'FAIL'),
            ('nonfinite output', 'P053', 'def add(x,y): return float("nan")', 'FAIL'),
            ('uncaught encoding error', 'P053', '\ud800', 'FAIL'),
            ('subsequent call unaffected', 'P053', CORRECT['P053'], 'PASS'),
        ]:
            check(label, task, code, expected)

    for path in sorted((material / 'examples').glob('*.md')):
        examples = re.findall(r'## Submission (\d+): (PASS|FAIL).*?```python\n(.*?)```',
                              path.read_text(), re.S)
        assert len(examples) == 3, path
        for number, expected, code in examples:
            check(f'example {path.stem}/{number}', path.stem, code, expected)
    assert total >= 60
    print(f'\n{total - len(errors)}/{total} verdict checks matched.', flush=True)
    if errors:
        raise AssertionError(errors)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--material', type=Path, default=MATERIAL)
    parser.add_argument('--examples-only', action='store_true')
    args = parser.parse_args()
    run(args.material, args.examples_only)
