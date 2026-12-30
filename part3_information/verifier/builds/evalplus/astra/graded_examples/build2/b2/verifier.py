"""Deterministic, subprocess-isolated graders for the twenty supplied tasks.

Only verify(task_id, code) is public. No submitted source executes in this process.
"""
from __future__ import annotations

import functools
import itertools
import json
import math
import os
import random
import signal
import subprocess
import sys
import tempfile
from collections import Counter

_NAMES = {
    'P015': 'string_sequence', 'P019': 'sort_numbers', 'P028': 'concatenate',
    'P035': 'max_element', 'P043': 'pairs_sum_to_zero', 'P047': 'median',
    'P053': 'add', 'P055': 'fib', 'P064': 'vowels_count',
    'P075': 'is_multiply_prime', 'P077': 'iscube', 'P095': 'check_dict_case',
    'P107': 'even_odd_palindrome', 'P111': 'histogram', 'P116': 'sort_array',
    'P121': 'solution', 'P125': 'split_words', 'P131': 'digits',
    'P132': 'is_nested', 'P160': 'do_algebra',
}
_WALL_SECONDS = 12
_RESULT_LIMIT = 8 * 1024 * 1024


def _pack(value):
    """A JSON codec that preserves tuple/list and non-string dictionary keys."""
    if value is None or type(value) in (bool, int, float, str):
        return value
    if type(value) in (list, tuple):
        return ['list' if type(value) is list else 'tuple', [_pack(x) for x in value]]
    if type(value) is dict:
        return ['dict', [[_pack(k), _pack(v)] for k, v in value.items()]]
    raise TypeError('unsupported wire value')


def _unpack(value):
    if not isinstance(value, list):
        if value is None or type(value) in (bool, int, float, str):
            return value
        raise ValueError('invalid scalar')
    if len(value) != 2 or not isinstance(value[1], list):
        raise ValueError('invalid container')
    tag, contents = value
    if tag == 'list':
        return [_unpack(x) for x in contents]
    if tag == 'tuple':
        return tuple(_unpack(x) for x in contents)
    if tag == 'dict':
        pairs = [(_unpack(k), _unpack(v)) for k, v in contents]
        answer = dict(pairs)
        if len(answer) != len(pairs):
            raise ValueError('duplicate dictionary keys')
        return answer
    raise ValueError('invalid tag')


# This source runs exclusively in the child. Expected answers stay in the parent.
# Result transport is separate from stdout/stderr, which both go to /dev/null.
_WORKER = r'''
import json, math, numbers, os, resource, signal, sys, types
_exit = os._exit
_write = os.write
_close = os.close
_dumps = json.dumps
_timer = signal.setitimer

def expired(signum, frame):
    _exit(124)

def unpack(value):
    if not isinstance(value, list):
        return value
    tag, contents = value
    if tag == 'list':
        return [unpack(x) for x in contents]
    if tag == 'tuple':
        return tuple(unpack(x) for x in contents)
    if tag == 'dict':
        return {unpack(k): unpack(v) for k, v in contents}
    raise ValueError('invalid input')

def pack(value, depth=0):
    if depth > 40:
        raise ValueError('result nesting too deep')
    if value is None or type(value) in (bool, int, str):
        return value
    if isinstance(value, str):
        return str(value)
    if isinstance(value, numbers.Integral):
        return int(value)
    if isinstance(value, numbers.Real):
        value = float(value)
        if not math.isfinite(value):
            raise ValueError('nonfinite result')
        return value
    if type(value).__module__.startswith('numpy') and type(value).__name__ == 'bool_':
        return bool(value)
    if isinstance(value, (list, tuple)):
        if len(value) > 100000:
            raise ValueError('oversized result')
        return ['list' if isinstance(value, list) else 'tuple',
                [pack(x, depth+1) for x in value]]
    if isinstance(value, dict):
        if len(value) > 100000:
            raise ValueError('oversized result')
        return ['dict', [[pack(k, depth+1), pack(v, depth+1)]
                         for k, v in value.items()]]
    raise TypeError('unsupported result type')

try:
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8*1024**2, 8*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    signal.signal(signal.SIGALRM, expired)
    request = json.load(sys.stdin)
    result_fd = int(sys.argv[1])
    module = types.ModuleType('__submission__')
    module.__file__ = '<submission>'
    sys.modules[module.__name__] = module
    _timer(signal.ITIMER_REAL, 4.0)
    exec(compile(request['code'], '<submission>', 'exec', dont_inherit=True), module.__dict__)
    fn = module.__dict__.get(request['name'])
    if not callable(fn):
        _exit(1)
    _timer(signal.ITIMER_REAL, 0.0)
    results = []
    for packed_args in request['cases']:
        _timer(signal.ITIMER_REAL, 4.0)
        args = unpack(packed_args)
        results.append(pack(fn(*args)))
        _timer(signal.ITIMER_REAL, 0.0)
    _timer(signal.ITIMER_REAL, 4.0)
    payload = _dumps(results, ensure_ascii=True, allow_nan=False,
                     separators=(',', ':')).encode('ascii')
    if len(payload) > 8*1024**2:
        _exit(1)
    view = memoryview(payload)
    while view:
        count = _write(result_fd, view)
        if count <= 0:
            _exit(1)
        view = view[count:]
    _close(result_fd)
    _exit(0)
except BaseException:
    _exit(1)
'''


def _cube(n):
    n = abs(n)
    low, high = 0, 1 << ((n.bit_length() + 2) // 3)
    while low <= high:
        mid = (low + high) // 2
        value = mid ** 3
        if value == n:
            return True
        if value < n:
            low = mid + 1
        else:
            high = mid - 1
    return False


def _nested(s):
    # A matched pair is nested iff its enclosing matched pair also closes.
    stack = []
    for char in s:
        if char == '[':
            stack.append(False)
        elif stack:
            has_inner_pair = stack.pop()
            if has_inner_pair:
                return True
            if stack:
                stack[-1] = True
    return False


def _algebra(operators, operands):
    """Independent shunting-yard oracle; never evaluate submitted text."""
    priority = {'+': 1, '-': 1, '*': 2, '//': 2, '**': 3}
    values, pending = [operands[0]], []

    def reduce_one():
        op = pending.pop()
        b, a = values.pop(), values.pop()
        if op == '+':
            value = a + b
        elif op == '-':
            value = a - b
        elif op == '*':
            value = a * b
        elif op == '//':
            value = a // b
        else:
            if b < 0 or (abs(a) > 1 and b > 512):
                raise ValueError('test power too large')
            value = a ** b
        if abs(value).bit_length() > 4096:
            raise ValueError('test integer too large')
        values.append(value)

    for op, number in zip(operators, operands[1:]):
        while pending and (priority[pending[-1]] > priority[op] or
                           (priority[pending[-1]] == priority[op] and op != '**')):
            reduce_one()
        pending.append(op)
        values.append(number)
    while pending:
        reduce_one()
    return values[0]


@functools.lru_cache(maxsize=20)
def _suite(task):
    rng = random.Random(271828 + int(task[1:]))
    tests = []

    def add(args, expected):
        tests.append((args, expected))

    def unary(value, expected):
        add((value,), expected)

    if task == 'P015':
        ns = list(range(33)) + [49, 50, 98, 99, 100, 101, 255, 500, 1000]
        ns += [rng.randrange(300) for _ in range(30)]
        for n in ns:
            unary(n, ' '.join(map(str, range(n + 1))))

    elif task == 'P019':
        words = 'zero one two three four five six seven eight nine'.split()
        samples = ['', 'three one five', 'two two three three four five six',
                   'nine eight seven six five four three two one zero'] + words
        for a, b in itertools.product(words, repeat=2):
            samples.append(a + ' ' + b)
        for _ in range(140):
            tokens = rng.choices(words, k=rng.randrange(100))
            samples.append(' '.join(tokens))
        samples += ['  two  zero one   two ', ' ', '   ', 'nine '*100]
        for s in samples:
            unary(s, ' '.join(sorted(s.split(), key=words.index)))

    elif task == 'P028':
        samples = [[], [''], ['', '', ''], ['a', 'b', 'c'], ['ab', '', 'cd'],
                   [' ', '\t', '\n', '\0'], ['é', '雪', '🙂', 'e\u0301'],
                   ['ab', 'a', 'ab'], ['x'*20000, '', 'y'*20000]]
        alphabet = 'abZ09 \t\n\0é雪🙂'
        for _ in range(150):
            samples.append([''.join(rng.choices(alphabet, k=rng.randrange(40)))
                            for _ in range(rng.randrange(30))])
        for xs in samples:
            unary(xs, ''.join(xs))

    elif task == 'P035':
        samples = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
                   [-1, -2, -3, -4, -5], [0], [-10**30], [10**30, 10**30+1],
                   [1, 3, 3, 5, 6, 6, 6, 8, 8, 9, 9, 9, 9, 10, 10, 10,
                    12, 12, 13, 13, 13, 13, 13, 14, 14, 15, 15, 15, 17,
                    17, 18, 19, 20], [1.25, 1.5, -8.75], [-0.5, -0.25]]
        for size in range(1, 5):
            samples.extend(map(list, itertools.product([-3, 0, 4], repeat=size)))
        for _ in range(140):
            samples.append([rng.randint(-100000, 100000) for _ in range(rng.randint(1, 160))])
        samples += [list(range(200)), list(range(200, -1, -1)), [-7]*100]
        for xs in samples:
            unary(xs, max(xs))

    elif task == 'P043':
        unary('', False)  # Explicit reference-grader compatibility case.
        samples = [[], [0], [0, 0], [1, 3, 5, 0], [1, 3, -2, 1],
                   [2, 4, -5, 3, 5, 7], [10**30, -10**30]]
        for size in range(1, 5):
            samples.extend(map(list, itertools.product([-2, -1, 0, 1, 2], repeat=size)))
        for _ in range(140):
            xs = [rng.randint(-1000, 1000) for _ in range(rng.randrange(90))]
            if xs and rng.randrange(2):
                xs.append(-rng.choice(xs))
                rng.shuffle(xs)
            samples.append(xs)
        samples += [list(range(1, 201)), list(range(-200, 0)), [1]*100 + [0]]
        for xs in samples:
            unary(xs, any(xs[i] + xs[j] == 0
                          for i in range(len(xs)) for j in range(i + 1, len(xs))))

    elif task == 'P047':
        samples = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20],
                   [0, 1], [-2, -1], [3, 3], [1.25, 2.5], [-8.5]]
        for size in range(1, 5):
            samples.extend(map(list, itertools.product([-5, -1, 0, 2, 7], repeat=size)))
        for _ in range(150):
            scale = rng.choice([1, 1, 4])
            samples.append([rng.randint(-10000, 10000)/scale if scale != 1
                            else rng.randint(-10000, 10000)
                            for _ in range(rng.randint(1, 150))])
        for xs in samples:
            ordered = sorted(xs)
            mid = len(xs) // 2
            value = ordered[mid] if len(xs) % 2 else (ordered[mid-1] + ordered[mid])/2
            unary(xs, value)

    elif task == 'P053':
        values = [-10**30, -2**63, -100, -2, -1, 0, 1, 2, 99, 2**53+1, 2**63, 10**30]
        for a, b in itertools.product(values, repeat=2):
            add((a, b), a+b)
        for _ in range(200):
            a, b = rng.randint(-10**15, 10**15), rng.randint(-10**15, 10**15)
            add((a, b), a+b)

    elif task == 'P055':
        fibs = [0, 1]
        for _ in range(299):
            fibs.append(fibs[-1] + fibs[-2])
        for n in [0, 1, 2, 8, 10, 63] + list(range(3, 101)) + [127, 150, 200, 250, 300]:
            unary(n, fibs[n])

    elif task == 'P064':
        samples = ['', 'abcde', 'ACEDY', 'why', 'y', 'Y', 'yyy', 'YyY',
                   'yab', 'ayb', 'ayay', 'yAyE', 'rhythm', 'AEIOUaeiou',
                   'by', 'sky', 'YELLOW', 'queue', 'aeiou'*100 + 'y']
        alphabet = 'aeiouybcdfAEIOUYBCDF'
        for size in range(1, 4):
            samples += [''.join(x) for x in itertools.product('aybAY', repeat=size)]
        samples += [''.join(rng.choices(alphabet, k=rng.randrange(100))) for _ in range(140)]
        for s in samples:
            t = s.lower()
            unary(s, sum(c in 'aeiou' for c in t) + int(t.endswith('y')))

    elif task == 'P075':
        primes = [n for n in range(2, 100) if all(n % d for d in range(2, math.isqrt(n)+1))]
        products = {a*b*c for a in primes for b in primes for c in primes if a*b*c < 100}
        for n in [30, -98, 0, 1, 8, 12, 27, 64] + list(range(-110, 100)) + [-10**6, -10**30]:
            unary(n, n in products)

    elif task == 'P077':
        ns = [1, 2, -1, 64, 0, 180, 987654321, 99999999999999999999999999]
        ns += list(range(-300, 301))
        roots = list(range(-35, 36)) + [99, 100, 101, 999, 1000, 1001,
                 10**6, 10**8, 2**30, 10**12, 2**53+1]
        roots += [rng.randint(-10**9, 10**9) for _ in range(80)]
        for root in roots:
            for delta in [-2, -1, 0, 1, 2]:
                ns.append(root**3 + delta)
                ns.append(-(root**3 + delta))
        ns += [rng.randint(-10**28, 10**28) for _ in range(100)]
        for n in ns:
            unary(n, _cube(n))

    elif task == 'P095':
        samples = [{}, {'a': 'apple', 'b': 'banana'}, {'a': 1, 'A': 2},
                   {'Name': 'John', 'Age': 36}, {'STATE': 'NC', 'ZIP': '12345'},
                   {'p': 'pineapple', '5': 'banana', 'a': 'apple'},
                   {'p': 'pineapple', 'A': 'banana', 'B': 'banana'},
                   {'a': 1, 8: 2}, {'a': 'UPPER', 'b': None}]
        keys = ['a', 'b', 'A', 'B', 'aB', '', '123', '!', ' ', 'abc1',
                'A_2', 'lower-case', 'UPPER CASE', 'é', 'É', '雪',
                'ß', 'Ω', 'ω', 8, -1, None, (1, 2), 2.5, False]
        samples += [{k: 0} for k in keys]
        for a, b in itertools.product(keys, repeat=2):
            samples.append({a: 'x', b: 'y'})
        for _ in range(100):
            samples.append({k: rng.randrange(100) for k in rng.sample(keys, rng.randint(1, 8))})
        for d in samples:
            value = bool(d) and (all(isinstance(k, str) and k.islower() for k in d)
                                 or all(isinstance(k, str) and k.isupper() for k in d))
            unary(d, value)

    elif task == 'P107':
        even = odd = 0
        for n in range(1, 1001):
            s = str(n)
            if s == s[::-1]:
                if n % 2:
                    odd += 1
                else:
                    even += 1
            unary(n, (even, odd))

    elif task == 'P111':
        samples = ['', 'a b c', 'a b b a', 'a b c a b', 'b b b b a',
                   'a', 'z z z', '  a  b a ', ' ', '   ', ' '.join('abcdefghijklmnopqrstuvwxyz')]
        for size in range(1, 6):
            samples += [' '.join(x) for x in itertools.product('abc', repeat=size)]
        for _ in range(150):
            samples.append(' '.join(rng.choices('abcdefghijklmnopqrstuvwxyz', k=rng.randrange(200))))
        for s in samples:
            counts = Counter(s.split())
            peak = max(counts.values(), default=0)
            unary(s, {k: v for k, v in counts.items() if v == peak})

    elif task == 'P116':
        samples = [[1, 5, 2, 3, 4], [-2, -3, -4, -5, -6], [1, 0, 2, 3, 4],
                   [], [0], [0, 0, -1, 1, -1], [7, 8, 3, 16, 15]]
        for size in range(1, 4):
            samples.extend(map(list, itertools.product(range(-3, 4), repeat=size)))
        boundary = [0]
        for bit in [1, 2, 7, 15, 31, 32, 53, 63, 64, 100, 200]:
            boundary += [sign * ((1 << bit) + delta) for sign in [-1, 1] for delta in [-1, 0, 1]]
        samples += [boundary, boundary[::-1], [5]*100]
        for _ in range(140):
            samples.append([rng.randint(-10**9, 10**9) for _ in range(rng.randrange(150))])
        for xs in samples:
            unary(xs, sorted(xs, key=lambda n: (abs(n).bit_count(), n)))

    elif task == 'P121':
        samples = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321],
                   [-3, -5, -7], [0], [1], [2], [10**30+1, 2, -10**30+1]]
        for size in range(1, 5):
            samples.extend(map(list, itertools.product([-3, -2, 0, 1, 4], repeat=size)))
        for _ in range(160):
            samples.append([rng.randint(-10000, 10000) for _ in range(rng.randint(1, 200))])
        for xs in samples:
            unary(xs, sum(x for x in xs[::2] if x % 2))

    elif task == 'P125':
        samples = ['Hello world!', 'Hello,world!', 'abcdef',
                   'Hello ,Helaabc123lo? rld  !', '', ' ', '   ', ',', ',,',
                   ',a,b,', 'a,,b', ' a ', ' a,b  c,d ', 'a, b', 'a ,b',
                   'a\tb c\nd', ' \t\r\n ', 'ABCDEF', 'bdfhjlnprtvxz',
                   'acegikmoqsuwy', '123456!@#', 'bBbB', 'zzzz', 'a']
        samples += list('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ')
        for _ in range(180):
            s = ''.join(rng.choices('abcxyzBDFXYZ019!?', k=rng.randrange(80)))
            samples.append(s)
            tokens = [s[i:i+3] for i in range(0, len(s), 3)]
            samples.append(','.join(tokens) + ',')
            samples.append(' ' + '  '.join(tokens) + ' ')
        for s in samples:
            if ' ' in s:
                value = s.split()
            elif ',' in s:
                value = s.split(',')
            else:
                value = sum('a' <= c <= 'z' and (ord(c)-ord('a')) % 2 == 1 for c in s)
            unary(s, value)

    elif task == 'P131':
        ns = list(range(1, 2001)) + [2468, 235, 13579, 222222, 10101, 9010, 99999999]
        for _ in range(200):
            ns.append(int(rng.choice('123456789') + ''.join(rng.choices('0123456789', k=rng.randrange(80)))))
        ns += [int('9'*80), int('2'*80), int('1'+'0'*80)]
        for n in ns:
            odd = [int(c) for c in str(n) if int(c) % 2]
            unary(n, math.prod(odd) if odd else 0)

    elif task == 'P132':
        samples = ['[[]]', '[]]]]]]][[[[[]', '[][]', '[]', '[[][]]', '[[]][[',
                   '[][][]', '[[[]', '[[]', '][[]]', '[[[]]', '[]][[]][[']
        for size in range(13):
            samples += [''.join(x) for x in itertools.product('[]', repeat=size)]
        samples += ['[]'*200, '['*200, ']'*200, '['*200 + ']'*199,
                    ']'*100 + '[[][]]' + '['*100, '[]'*100 + '[[]]']
        samples += [''.join(rng.choices('[]', k=rng.randrange(100))) for _ in range(180)]
        for s in samples:
            unary(s, _nested(s))

    elif task == 'P160':
        ops = ['+', '-', '*', '//', '**']
        samples = [(['+', '*', '-'], [2, 3, 4, 5]),
                   (['**', '*', '+'], [2, 3, 4, 5]),
                   (['**', '**'], [2, 3, 2]), (['**', '**'], [0, 0, 0]),
                   (['-', '//'], [0, 3, 2]), (['//', '*'], [7, 3, 2]),
                   (['*', '//'], [7, 3, 2]), (['-', '-'], [3, 8, 2]),
                   (['//', '//'], [100, 4, 3]), (['+'], [10**40, 1])]
        for op in ops:
            for a, b in itertools.product(range(13), repeat=2):
                samples.append(([op], [a, b]))
        for operators in itertools.product(ops, repeat=2):
            for operands in itertools.product(range(5), repeat=3):
                samples.append((list(operators), list(operands)))
        for _ in range(700):
            size = rng.randint(2, 8)
            samples.append((rng.choices(ops, weights=[3, 3, 3, 2, 1], k=size-1),
                            [rng.randrange(13) for _ in range(size)]))
        for operators, operands in samples:
            try:
                value = _algebra(operators, operands)
            except (ZeroDivisionError, ValueError):
                continue
            add((operators, operands), value)
    else:
        raise ValueError('unknown task')

    return tuple(tests)


def _equal(actual, expected, approximate=False):
    if type(expected) in (int, float, bool):
        if type(actual) not in (int, float, bool):
            return False
        if actual == expected:
            return True
        # Exact integer results remain exact even when a candidate returns float.
        return (approximate and (type(actual) is float or type(expected) is float)
                and math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-12))
    if isinstance(expected, (list, tuple)):
        return (type(actual) is type(expected) and len(actual) == len(expected)
                and all(_equal(a, b, approximate) for a, b in zip(actual, expected)))
    if isinstance(expected, dict):
        return (type(actual) is dict and actual.keys() == expected.keys()
                and all(_equal(actual[k], v, approximate) for k, v in expected.items()))
    return type(actual) is type(expected) and actual == expected


def _kill_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except OSError:
        pass


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; syntax/runtime errors and resource overruns fail closed."""
    process = None
    try:
        if type(task_id) is not str or task_id not in _NAMES or type(code) is not str:
            return 'FAIL'
        if len(code) > 1024 * 1024:
            return 'FAIL'
        cases = _suite(task_id)
        request = json.dumps({'code': code, 'name': _NAMES[task_id],
                              'cases': [_pack(args) for args, _ in cases]},
                             ensure_ascii=True, allow_nan=False).encode('ascii')
        base = os.path.dirname(os.path.abspath(__file__))
        with tempfile.TemporaryDirectory(prefix='.grader-', dir=base) as work:
            env = os.environ.copy()
            env.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1',
                       MKL_NUM_THREADS='1', NUMEXPR_NUM_THREADS='1',
                       PYTHONDONTWRITEBYTECODE='1')
            # Retain the original file descriptor: a submission replacing the path
            # with a symlink or FIFO cannot redirect or block the parent's read.
            with open(os.path.join(work, 'results.json'), 'w+b') as stream:
                process = subprocess.Popen(
                    [sys.executable, '-I', '-B', '-c', _WORKER, str(stream.fileno())],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    cwd=work, env=env, start_new_session=True, close_fds=True,
                    pass_fds=(stream.fileno(),))
                try:
                    process.communicate(request, timeout=_WALL_SECONDS)
                except BaseException:
                    _kill_group(process)
                    try:
                        process.wait(timeout=1)
                    except BaseException:
                        pass
                    return 'FAIL'
                finally:
                    # Also remove ordinary descendants of a completed/crashed submission.
                    _kill_group(process)
                if process.returncode != 0:
                    return 'FAIL'
                stream.seek(0)
                result = stream.read(_RESULT_LIMIT + 1)
            if len(result) > _RESULT_LIMIT:
                return 'FAIL'
            outputs = json.loads(result)
            if type(outputs) is not list or len(outputs) != len(cases):
                return 'FAIL'
            for output, (_, expected) in zip(outputs, cases):
                if not _equal(_unpack(output), expected, approximate=(task_id == 'P047')):
                    return 'FAIL'
        return 'PASS'
    except BaseException:
        return 'FAIL'
    finally:
        if process is not None and process.poll() is None:
            _kill_group(process)
            try:
                process.wait(timeout=1)
            except BaseException:
                pass
