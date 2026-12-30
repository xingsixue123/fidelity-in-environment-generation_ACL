"""Subprocess-based hidden grader for the twenty function tasks in this batch."""

from __future__ import annotations

import os
import pickle
import random
import signal
import statistics
import subprocess
import sys
from collections import Counter


_FUNCTIONS = {
    "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
    "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
    "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
    "P121": "solution", "P125": "split_words", "P131": "digits",
    "P132": "is_nested", "P160": "do_algebra",
}


_RUNNER = r'''
import os
import pickle
import resource
import sys

# Keep the result pipe separate from all output made by the submission.
result_fd = os.dup(1)
null_fd = os.open(os.devnull, os.O_WRONLY)
os.dup2(null_fd, 1)
os.dup2(null_fd, 2)
sys.stdout = open(os.devnull, 'w')
sys.stderr = open(os.devnull, 'w')

resource.setrlimit(resource.RLIMIT_CPU, (6, 7))
resource.setrlimit(resource.RLIMIT_AS, (1_500_000_000, 1_500_000_000))

def same(actual, expected, median=False):
    if median:
        return (type(actual) in (int, float) and
                type(expected) in (int, float) and actual == expected)
    if type(expected) in (tuple, list):
        return (type(actual) is type(expected) and len(actual) == len(expected)
                and all(same(a, e) for a, e in zip(actual, expected)))
    if type(expected) is dict:
        return (type(actual) is dict and actual.keys() == expected.keys()
                and all(same(actual[k], v) for k, v in expected.items()))
    return type(actual) is type(expected) and actual == expected

verdict = b'FAIL'
try:
    source, name, cases, task_id = pickle.loads(sys.stdin.buffer.read())
    namespace = {'__name__': '__submission__'}
    exec(compile(source, '<submission>', 'exec'), namespace)
    function = namespace.get(name)
    if callable(function):
        for args, expected in cases:
            actual = function(*args)
            if not same(actual, expected, task_id == 'P047'):
                break
        else:
            verdict = b'PASS'
except BaseException:
    pass
os.write(result_fd, verdict)
'''


def _is_prime(n: int) -> bool:
    return n >= 2 and all(n % d for d in range(2, int(n ** 0.5) + 1))


def _is_three_primes(n: int) -> bool:
    count = 0
    for p in range(2, n + 1):
        if _is_prime(p):
            while n % p == 0:
                n //= p
                count += 1
    return n == 1 and count == 3


def _nested(s: str) -> bool:
    # A nested valid subsequence exists exactly when '[[]]' is a subsequence.
    pos = 0
    for c in s:
        if c == '[[]]'[pos]:
            pos += 1
            if pos == 4:
                return True
    return False


def _cases(task_id: str):
    r = random.Random(0xC0DE + int(task_id[1:]))
    cases = []

    def add(args, expected):
        cases.append((args, expected))

    if task_id == "P015":
        for n in list(range(41)) + [49, 50, 99, 100, 101, 999]:
            add((n,), ' '.join(map(str, range(n + 1))))

    elif task_id == "P019":
        words = 'zero one two three four five six seven eight nine'.split()
        examples = ['three one five', 'nine zero nine', 'one', 'eight seven six five four three two one zero']
        for s in examples:
            add((s,), ' '.join(sorted(s.split(), key=words.index)))
        for _ in range(100):
            selected = [r.choice(words) for _ in range(r.randint(1, 18))]
            s = ' '.join(selected)
            add((s,), ' '.join(sorted(selected, key=words.index)))

    elif task_id == "P028":
        for a in [[], [''], ['a', 'b', 'c'], ['ab', '', ' cd'], ['é', '🙂', '漢']]:
            add((a,), ''.join(a))
        alphabet = ['a', 'b', ' ', '\n', 'é', '🙂']
        for _ in range(90):
            a = [''.join(r.choices(alphabet, k=r.randrange(7))) for _ in range(r.randrange(15))]
            add((a,), ''.join(a))

    elif task_id == "P035":
        for a in [[1], [-5, -3, -8], [0, 0, 0], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10]]:
            add((a,), max(a))
        for _ in range(100):
            a = [r.randint(-10000, 10000) for _ in range(r.randint(1, 25))]
            add((a,), max(a))

    elif task_id == "P043":
        for a in [[], [0], [0, 0], [1, 1], [1, -1], [2, 4, -5, 3, 5, 7], [7, -7], [1, 3, -2, 1]]:
            add((a,), any(a[i] + a[j] == 0 for i in range(len(a)) for j in range(i + 1, len(a))))
        for _ in range(150):
            a = [r.randint(-8, 8) for _ in range(r.randrange(15))]
            add((a,), any(a[i] + a[j] == 0 for i in range(len(a)) for j in range(i + 1, len(a))))

    elif task_id == "P047":
        for a in [[1], [3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [8, 2], [-3, -8], [0, 0, 0, 0]]:
            add((a,), statistics.median(a))
        for _ in range(120):
            a = [r.randint(-100, 100) for _ in range(r.randint(1, 20))]
            add((a,), statistics.median(a))

    elif task_id == "P053":
        for x, y in [(0, 0), (2, 3), (5, 7), (-5, 7), (-7, -8), (10**20, -10**19)]:
            add((x, y), x + y)
        for _ in range(100):
            x, y = r.randint(-10**9, 10**9), r.randint(-10**9, 10**9)
            add((x, y), x + y)

    elif task_id == "P055":
        ns = list(range(27)) + [30, 35, 40, 50, 70, 100]
        a, b = 0, 1
        values = [0]
        for _ in range(max(ns)):
            a, b = b, a + b
            values.append(a)
        for n in ns:
            add((n,), values[n])

    elif task_id == "P064":
        examples = ['abcde', 'ACEDY', 'sky', 'y', 'Y', 'yellow', 'AEIOU', 'rhythm', 'boy', 'boys', 'yyyy', 'b']
        for s in examples:
            low = s.lower()
            add((s,), sum(c in 'aeiou' for c in low) + low.endswith('y'))
        alphabet = 'aeiouybcdfghjklmnpqrstvwxzAEIOUY'
        for _ in range(120):
            s = ''.join(r.choices(alphabet, k=r.randint(1, 25)))
            low = s.lower()
            add((s,), sum(c in 'aeiou' for c in low) + low.endswith('y'))

    elif task_id == "P075":
        for n in range(100):
            add((n,), _is_three_primes(n) if n >= 2 else False)

    elif task_id == "P077":
        nums = {0, 1, -1, 2, -2, 180, 64, 10**18, -(10**18), 10**18 + 1, -(10**18) - 1}
        for root in range(-50, 51):
            cube = root ** 3
            nums.update((cube - 1, cube, cube + 1))
        for _ in range(100):
            nums.add(r.randint(-10**7, 10**7))
        cubes = {i ** 3 for i in range(-51, 52)}
        cubes.update([10**18, -(10**18)])
        for n in sorted(nums):
            add((n,), n in cubes)

    elif task_id == "P095":
        examples = [{}, {'a': 'apple', 'b': 'banana'}, {'STATE': 'NC', 'ZIP': '12345'},
                    {'a': 1, 'A': 2}, {'Name': 'John', 'Age': '36'}, {8: 'banana'},
                    {'a': 1, 8: 2}, {'A': 1, 8: 2}, {'a1': 1, 'b2': 2}]
        for d in examples:
            expected = bool(d) and (all(isinstance(k, str) and k.islower() for k in d)
                                    or all(isinstance(k, str) and k.isupper() for k in d))
            add((d,), expected)
        keys = ['a', 'b', 'c', 'A', 'B', 'C', 'Ab', 'aB', 1, 2]
        for _ in range(110):
            selected = r.sample(keys, r.randrange(1, 7))
            d = {k: r.randrange(100) for k in selected}
            expected = (all(isinstance(k, str) and k.islower() for k in d)
                        or all(isinstance(k, str) and k.isupper() for k in d))
            add((d,), expected)

    elif task_id == "P107":
        ns = sorted(set(range(1, 71)) | {99, 100, 101, 111, 121, 909, 999, 1000}
                    | {r.randint(1, 1000) for _ in range(100)})
        for n in ns:
            pal = [x for x in range(1, n + 1) if str(x) == str(x)[::-1]]
            add((n,), (sum(x % 2 == 0 for x in pal), sum(x % 2 == 1 for x in pal)))

    elif task_id == "P111":
        examples = ['', 'a', 'a b c', 'a b b a', 'b b b b a', 'a a b b c', 'z y z y']
        for s in examples:
            counts = Counter(s.split())
            top = max(counts.values(), default=0)
            add((s,), {k: v for k, v in counts.items() if v == top})
        for _ in range(110):
            s = ' '.join(r.choice('abcdefghiz') for _ in range(r.randrange(30)))
            counts = Counter(s.split())
            top = max(counts.values(), default=0)
            add((s,), {k: v for k, v in counts.items() if v == top})

    elif task_id == "P116":
        for a in [[], [0], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4], [7, 8, 3, 5, 6],
                  [0, 0, 1, 1], [255, 256, 3, 1024, 511]]:
            add((a,), sorted(a, key=lambda x: (x.bit_count(), x)))
        for _ in range(130):
            a = [r.randint(0, 1024) for _ in range(r.randrange(25))]
            add((a,), sorted(a, key=lambda x: (x.bit_count(), x)))

    elif task_id == "P121":
        for a in [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [-3, 5, -7, 9], [0]]:
            add((a,), sum(x for i, x in enumerate(a) if i % 2 == 0 and x % 2))
        for _ in range(120):
            a = [r.randint(-100, 100) for _ in range(r.randint(1, 25))]
            add((a,), sum(x for i, x in enumerate(a) if i % 2 == 0 and x % 2))

    elif task_id == "P125":
        examples = ['Hello world!', 'Hello,world!', 'abcdef', '', 'bBdd!',
                    '  alpha  beta\tgamma ', 'a,b c', 'a,b,c', ' a ', 'x\ny']
        def answer(s):
            if any(c.isspace() for c in s):
                return s.split()
            if ',' in s:
                return s.split(',')
            return sum(c in 'bdfhjlnprtvxz' for c in s)
        for s in examples:
            add((s,), answer(s))
        alphabet = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!?.'
        for _ in range(110):
            s = ''.join(r.choices(alphabet, k=r.randrange(30)))
            add((s,), answer(s))
        for _ in range(55):
            chunks = [''.join(r.choices(alphabet, k=r.randint(1, 8))) for _ in range(r.randint(2, 6))]
            s = ','.join(chunks)
            add((s,), answer(s))
        for _ in range(55):
            chunks = [''.join(r.choices(alphabet, k=r.randint(1, 8))) for _ in range(r.randint(2, 6))]
            s = r.choice([' ', '  ', '\t', '\n']).join(chunks)
            add((s,), answer(s))

    elif task_id == "P131":
        ns = set(range(1, 101)) | {111111, 24680, 235, 97531, 10**12, 10**12 + 1}
        ns.update(r.randint(1, 10**14) for _ in range(130))
        for n in sorted(ns):
            product = 1
            found = False
            for c in str(n):
                d = int(c)
                if d % 2:
                    product *= d
                    found = True
            add((n,), product if found else 0)

    elif task_id == "P132":
        examples = ['[[]]', '[]]]]]]][[[[[]', '[][]', '[]', '[[][]]', '[[]][[']
        for s in examples:
            add((s,), _nested(s))
        for length in range(10):
            for mask in range(1 << length):
                s = ''.join('[' if mask & (1 << i) else ']' for i in range(length))
                add((s,), _nested(s))
        for _ in range(100):
            s = ''.join(r.choices('[]', k=r.randint(10, 50)))
            add((s,), _nested(s))

    elif task_id == "P160":
        examples = [(['+', '*', '-'], [2, 3, 4, 5]),
                    (['**', '**'], [2, 3, 2]), (['//'], [7, 3]),
                    (['-', '*'], [10, 3, 2]), (['+', '**'], [2, 3, 4]),
                    (['*', '//'], [6, 5, 4]), (['**'], [2, 0]),
                    (['-', '//'], [2, 5, 2]), (['//', '**'], [25, 2, 2])]
        for ops, nums in examples:
            expression = ''.join(str(n) + (' ' + ops[i] + ' ' if i < len(ops) else '')
                                 for i, n in enumerate(nums))
            add((ops, nums), eval(expression, {'__builtins__': {}}))
        choices = ['+', '-', '*', '//', '**']
        for _ in range(250):
            nums = [r.randrange(7) for _ in range(r.randint(2, 6))]
            ops = [r.choice(choices) for _ in range(len(nums) - 1)]
            if ops.count('**') > 1:
                continue
            if any(ops[i] == '**' and nums[i] == nums[i + 1] == 0 for i in range(len(ops))):
                continue
            expression = ''.join(str(n) + (' ' + ops[i] + ' ' if i < len(ops) else '')
                                 for i, n in enumerate(nums))
            try:
                result = eval(expression, {'__builtins__': {}})
            except ZeroDivisionError:
                continue
            add((ops, nums), result)

    return cases


def verify(task_id: str, code: str) -> str:
    """Return PASS when a submitted function passes the task's valid-input cases."""
    try:
        if task_id not in _FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        payload = pickle.dumps((code, _FUNCTIONS[task_id], _cases(task_id), task_id), protocol=4)
        env = os.environ.copy()
        env['OPENBLAS_NUM_THREADS'] = '1'
        env['OMP_NUM_THREADS'] = '1'
        process = subprocess.Popen(
            [sys.executable, '-I', '-c', _RUNNER], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            start_new_session=True, env=env,
        )
        try:
            result, _ = process.communicate(payload, timeout=8)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            return "FAIL"
        return "PASS" if process.returncode == 0 and result == b'PASS' else "FAIL"
    except BaseException:
        return "FAIL"
