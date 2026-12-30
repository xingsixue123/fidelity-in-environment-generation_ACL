"""Isolated, deterministic grader for the twenty function tasks in this batch."""

import json
import math
import os
import random
import signal
import subprocess
import sys
import tempfile
from collections import Counter


TASKS = {
    "P015": "string_sequence", "P019": "sort_numbers",
    "P028": "concatenate", "P035": "max_element",
    "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube",
    "P095": "check_dict_case", "P107": "even_odd_palindrome",
    "P111": "histogram", "P116": "sort_array", "P121": "solution",
    "P125": "split_words", "P131": "digits", "P132": "is_nested",
    "P160": "do_algebra",
}


# This program runs only in the child. It receives arguments, never expected values.
# Returning tagged built-in values prevents a submitted __eq__ method from deciding a test.
_WORKER = r'''
import contextlib
import json
import os
import resource
import signal
import sys

def timeout(signum, frame):
    raise TimeoutError('time limit')

def pack(value):
    if type(value).__module__.startswith('numpy') and hasattr(value, 'item'):
        value = value.item()
    if value is None:
        return [0, None]
    if isinstance(value, bool):
        return [1, bool(value)]
    if isinstance(value, int):
        return [2, int(value)]
    if isinstance(value, float):
        return [3, float(value)]
    if isinstance(value, str):
        return [4, str(value)]
    if isinstance(value, list):
        return [5, [pack(x) for x in value]]
    if isinstance(value, tuple):
        return [6, [pack(x) for x in value]]
    if isinstance(value, dict):
        return [7, [[pack(k), pack(v)] for k, v in value.items()]]
    raise TypeError('unsupported output')

try:
    resource.setrlimit(resource.RLIMIT_FSIZE, (32_000_000, 32_000_000))
    resource.setrlimit(resource.RLIMIT_CPU, (26, 26))
    source_path, result_path, function_name = sys.argv[1:4]
    cases = json.load(sys.stdin)
    with open(source_path, encoding='utf-8') as f:
        source = f.read()
    with open(os.devnull, 'w') as null:
        with contextlib.redirect_stdout(null), contextlib.redirect_stderr(null):
            signal.signal(signal.SIGALRM, timeout)
            signal.setitimer(signal.ITIMER_REAL, 4.0)
            namespace = {'__name__': '__submission__', '__file__': source_path}
            exec(compile(source, source_path, 'exec'), namespace)
            signal.setitimer(signal.ITIMER_REAL, 0)
            fn = namespace[function_name]
            if not callable(fn):
                raise TypeError('missing function')
            results = []
            for args in cases:
                signal.signal(signal.SIGALRM, timeout)
                signal.setitimer(signal.ITIMER_REAL, 4.0)
                try:
                    results.append(pack(fn(*args)))
                finally:
                    signal.setitimer(signal.ITIMER_REAL, 0)
    with open(result_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, allow_nan=True)
except BaseException:
    sys.exit(1)
'''


def _unpack(value):
    tag, data = value
    if tag in (0, 1, 2, 3, 4):
        return data
    if tag == 5:
        return [_unpack(x) for x in data]
    if tag == 6:
        return tuple(_unpack(x) for x in data)
    if tag == 7:
        return {_unpack(k): _unpack(v) for k, v in data}
    raise ValueError("invalid output tag")


def _equal(actual, expected):
    if isinstance(expected, float):
        if isinstance(actual, (int, float)) and not math.isnan(actual):
            return actual == expected or abs(actual - expected) <= 1e-6
        return False
    return actual == expected


def _reference_is_nested(s):
    for i, char in enumerate(s):
        if char != '[':
            continue
        depth = 0
        nested = False
        for char in s[i:]:
            depth += 1 if char == '[' else -1
            if depth >= 2:
                nested = True
            if depth == 0 and nested:
                return True
            if depth < 0:
                break
    return False


def _prime_factor_count(n):
    if n < 2:
        return 0
    count = 0
    divisor = 2
    while divisor * divisor <= n:
        while n % divisor == 0:
            count += 1
            n //= divisor
        divisor += 1
    return count + (n > 1)


def _is_cube(n):
    target = abs(n)
    low, high = 0, 1 << ((target.bit_length() + 2) // 3 + 1)
    while low <= high:
        middle = (low + high) // 2
        cube = middle ** 3
        if cube == target:
            return True
        if cube < target:
            low = middle + 1
        else:
            high = middle - 1
    return False


def _tests(task_id):
    rng = random.Random(73000 + int(task_id[1:]))
    cases = []

    def add(args, expected):
        cases.append((args, expected))

    if task_id == "P015":
        for n in (0, 1, 2, 5, 9, 10, 11, 19, 99, 100, 1001, 12345, 100000, 1000000):
            add([n], ' '.join(map(str, range(n + 1))))

    elif task_id == "P019":
        words = 'zero one two three four five six seven eight nine'.split()
        samples = ['', 'zero', 'nine zero', 'two two three three four five six',
                   'nine eight seven six five four three two one zero',
                   'zero zero zero', 'three one five']
        for _ in range(55):
            samples.append(' '.join(rng.choices(words, k=rng.randrange(1, 28))))
        for s in samples:
            add([s], ' '.join(sorted(s.split(), key=words.index)))

    elif task_id == "P028":
        samples = [[], [''], ['a', 'b', 'c'], ['', 'a', ''],
                   ['hello', ' ', 'world'], ['é', '中', '🙂'],
                   ['ab'] * 3000]
        alphabet = ['a', 'B', ' ', '\n', 'é', '0', '']
        for _ in range(45):
            samples.append([''.join(rng.choices(alphabet, k=rng.randrange(8)))
                            for _ in range(rng.randrange(35))])
        for items in samples:
            add([items], ''.join(items))

    elif task_id == "P035":
        samples = [[0], [-5], [1, 2, 3], [3, 2, 1], [-10, -2, -9],
                   [3.25, 3.5, -0.5], [1, 2.5, 2]]
        for _ in range(90):
            size = rng.randrange(1, 65)
            samples.append([rng.randrange(-10**9, 10**9) for _ in range(size)])
        for _ in range(230):
            size = rng.randrange(1, 65)
            samples.append([rng.randrange(-10000, 10001) / 8 for _ in range(size)])
        for _ in range(8):
            size = rng.randrange(2, 65)
            items = [rng.randrange(-10000, 10001) / 8 for _ in range(size)]
            items[rng.randrange(size)] = rng.randrange(-10000, 10001)
            samples.append(items)
        for items in samples:
            add([items], max(items))

    elif task_id == "P043":
        samples = [[], [0], [0, 0], [1, 0, 0], [1, -1],
                   [1, 3, 5, 0], [2, 4, -5, 3, 5, 7],
                   [1, 2, 3, 7], [10**20, -10**20]]
        for _ in range(100):
            samples.append([rng.randrange(-100, 101) for _ in range(rng.randrange(0, 80))])
        for items in samples:
            add([items], any(a + b == 0 for i, a in enumerate(items)
                             for b in items[i + 1:]))

    elif task_id == "P047":
        samples = [[1], [1, 2], [1, 2, 3], [3, 1, 2, 4, 5],
                   [-10, 4, 6, 1000, 10, 20], [0.1, 0.2],
                   [1.5, 2.5, 3.5, 4.5]]
        for _ in range(65):
            samples.append([rng.randrange(-10000, 10001)
                            for _ in range(rng.randrange(1, 35))])
        for _ in range(150):
            samples.append([rng.randrange(-20000, 20001) / 100
                            for _ in range(rng.randrange(1, 35))])
        for items in samples:
            sorted_items = sorted(items)
            m = len(items) // 2
            expected = (sorted_items[m] if len(items) % 2 else
                        (sorted_items[m - 1] + sorted_items[m]) / 2)
            add([items], expected)

    elif task_id == "P053":
        samples = [(2, 3), (0, 0), (-5, 3), (True, True), (False, True),
                   (10**29, 10**29), (-10**29, 1), (10**29, -10**29)]
        for _ in range(60):
            samples.append((rng.randrange(-10**29, 10**29),
                            rng.randrange(-10**29, 10**29)))
        for x, y in samples:
            add([x, y], x + y)

    elif task_id == "P055":
        a, b = 0, 1
        for n in range(87):
            add([n], a)
            a, b = b, a + b
        add([False], 0)
        add([True], 1)

    elif task_id == "P064":
        samples = ['', 'a', 'y', 'Y', 'b', 'by', 'BY', 'abcde',
                   'ACEDY', 'rhythm', 'yellow', 'AEIOU', 'YYYY']
        alphabet = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'
        for _ in range(90):
            samples.append(''.join(rng.choices(alphabet, k=rng.randrange(1, 100))))
        for s in samples:
            expected = sum(c.lower() in 'aeiou' for c in s)
            expected += bool(s) and s[-1].lower() == 'y'
            add([s], expected)

    elif task_id == "P075":
        for n in range(-102, 100):
            add([n], n > 0 and _prime_factor_count(n) == 3)

    elif task_id == "P077":
        values = set(range(-100, 101))
        for root in (-464158883, -10**8, -10**7, -100003, -1000, -99, -1, 0, 1,
                     99, 1000, 100003, 10**7, 10**8, 464158883):
            cube = root ** 3
            values.update((cube - 1, cube, cube + 1))
        for _ in range(50):
            root = rng.randrange(1, 464158884)
            values.add(-root**3)
            values.add(-(root**3 + 1))
            values.add(root**3)
            values.add(root**3 - 1)
        for n in sorted(values):
            add([n], _is_cube(n))

    elif task_id == "P095":
        samples = [{}, {'a': 1}, {'A': 1}, {'a': 1, 'B': 2},
                   {'Name': 1}, {'first_name': 1, 'or$50,00ange': 2},
                   {'STATE': 1, 'ZIP': 2}, {'1': 1}, {'': 1},
                   {'p': 1, '5': 2, 'a': 3}, {'a1': 1, 'b': 2},
                   {'ABC_1': 1, 'ZZ!': 2}]
        alphabet = 'abcXYZ_19$'
        for _ in range(80):
            samples.append({''.join(rng.choices(alphabet, k=rng.randrange(0, 8))): i
                            for i in range(rng.randrange(1, 12))})
        for mapping in samples:
            keys = list(mapping)
            add([mapping], bool(keys) and
                (all(k.islower() for k in keys) or all(k.isupper() for k in keys)))

    elif task_id == "P107":
        values = set(range(1, 31)) | {99, 100, 101, 110, 111, 121,
                                     199, 200, 999, 1000}
        values.update(rng.randrange(1, 1001) for _ in range(75))
        for n in sorted(values):
            palindromes = [k for k in range(1, n + 1) if str(k) == str(k)[::-1]]
            add([n], (sum(k % 2 == 0 for k in palindromes),
                      sum(k % 2 == 1 for k in palindromes)))

    elif task_id == "P111":
        samples = ['', 'a', 'a b c', 'a b b a', ' p r',
                   'h  i j j   k l  m  o o  ', 'a  b ', 'z z z a']
        for _ in range(95):
            words = rng.choices('abcdefgh', k=rng.randrange(1, 80))
            s = rng.choice(['', ' ', '  '])
            s += rng.choice([' ', '  ', '   ']).join(words)
            s += rng.choice(['', ' ', '  '])
            samples.append(s)
        for s in samples:
            counts = Counter(s.split())
            highest = max(counts.values(), default=0)
            add([s], {k: v for k, v in counts.items() if v == highest})

    elif task_id == "P116":
        samples = [[], [0], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4],
                   [-2, -3, -4, -5, -6], [7, 3, 7, 1, 0],
                   [2**30, 2**29 - 1, 2**28]]
        for _ in range(95):
            samples.append([rng.randrange(0, 1 << 24)
                            for _ in range(rng.randrange(0, 65))])
        for items in samples:
            add([items], sorted(items, key=lambda x: (abs(x).bit_count(), x)))

    elif task_id == "P121":
        samples = [[5], [2], [5, 8, 7, 1], [3, 3, 3, 3, 3],
                   [30, 13, 24, 321], [-3, 2, -5, 4]]
        for _ in range(90):
            samples.append([rng.randrange(-1000, 1001)
                            for _ in range(rng.randrange(1, 101))])
        for items in samples:
            add([items], sum(x for i, x in enumerate(items) if i % 2 == 0 and x % 2))

    elif task_id == "P125":
        samples = ['', 'Hello world!', 'Hello,world!', 'abcdef',
                   'a b,c', '  a   b  ', 'a\nb', 'a \n b',
                   'bdf', 'BDF', 'xyz', 'one,two,three']
        for _ in range(75):
            kind = rng.randrange(3)
            words = [''.join(rng.choices('abcdeXYZ!', k=rng.randrange(1, 9)))
                     for _ in range(rng.randrange(1, 12))]
            if kind == 0:
                samples.append(rng.choice([' ', '  ', '\n']).join(words))
            elif kind == 1:
                samples.append(','.join(words))
            else:
                samples.append(''.join(words))
        for s in samples:
            if any(c.isspace() for c in s):
                result = s.split()
            elif ',' in s:
                result = s.split(',')
            else:
                result = sum('a' <= c <= 'z' and (ord(c) - 97) % 2 == 1 for c in s)
            add([s], result)

    elif task_id == "P131":
        values = {1, 2, 4, 7, 10, 11, 20, 235, 2468,
                  13579, 99999, 10**30, int('9' * 30)}
        values.update(rng.randrange(1, 10**30) for _ in range(100))
        for n in sorted(values):
            odds = [int(c) for c in str(n) if int(c) % 2]
            add([n], math.prod(odds) if odds else 0)

    elif task_id == "P132":
        samples = ['', '[]', '[][]', '[][][]', '[][]]', '[[][][',
                   '[[]]', '[[][]]', '[[]][[', '[]]]]]]][[[[[]',
                   '[' * 230 + ']' * 230, '[]' * 234,
                   ']' * 180 + '[]' * 110 + '[' * 69,
                   '[' * 469, ']' * 469]
        for _ in range(60):
            samples.append(''.join(rng.choices('[]', k=rng.randrange(1, 470))))
        for s in samples:
            add([s], _reference_is_nested(s))

    elif task_id == "P160":
        samples = [(['+', '*', '-'], [2, 3, 4, 5]),
                   (['//'], [8, 3]), (['**'], [2, 3]),
                   (['**', '**'], [2, 3, 2]),
                   (['+', '//', '*'], [4, 9, 2, 3]),
                   (['**', '+'], [0, 0, 1])]
        ops = ['+', '-', '*', '//', '**']
        while len(samples) < 110:
            size = rng.randrange(2, 7)
            operators = rng.choices(ops, k=size - 1)
            operands = [rng.randrange(0, 11) for _ in range(size)]
            if any(op == '**' and operands[i + 1] > 5
                   for i, op in enumerate(operators)):
                continue
            if any(a == b == '**' for a, b in zip(operators, operators[1:])):
                continue
            expression = str(operands[0]) + ''.join(
                op + str(value) for op, value in zip(operators, operands[1:]))
            try:
                result = eval(expression, {"__builtins__": {}})
                if isinstance(result, int) and result.bit_length() < 160:
                    samples.append((operators, operands))
            except (ZeroDivisionError, OverflowError):
                pass
        for operators, operands in samples:
            expression = str(operands[0]) + ''.join(
                op + str(value) for op, value in zip(operators, operands[1:]))
            add([operators, operands], eval(expression, {"__builtins__": {}}))

    return cases


def verify(task_id: str, code: str) -> str:
    """Return PASS iff all hidden cases complete correctly within their time limits."""
    try:
        if task_id not in TASKS or not isinstance(code, str):
            return "FAIL"
        cases = _tests(task_id)
        with tempfile.TemporaryDirectory(prefix="function_grader_") as temp:
            source_path = os.path.join(temp, "submission.py")
            result_path = os.path.join(temp, "result.json")
            with open(source_path, "w", encoding="utf-8") as f:
                f.write(code)
            input_data = json.dumps([args for args, _ in cases], ensure_ascii=False)
            proc = subprocess.Popen(
                [sys.executable, "-I", "-B", "-c", _WORKER,
                 source_path, result_path, TASKS[task_id]],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, cwd=temp, start_new_session=True)
            try:
                proc.communicate(input=input_data.encode('utf-8'), timeout=27)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.communicate()
                return "FAIL"
            if proc.returncode != 0 or not os.path.isfile(result_path):
                return "FAIL"
            if os.path.getsize(result_path) > 32_000_000:
                return "FAIL"
            with open(result_path, encoding="utf-8") as f:
                results = json.load(f)
            if not isinstance(results, list) or len(results) != len(cases):
                return "FAIL"
            for encoded, (_, expected) in zip(results, cases):
                if not _equal(_unpack(encoded), expected):
                    return "FAIL"
            return "PASS"
    except BaseException:
        return "FAIL"
