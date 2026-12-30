"""Deterministic, subprocess-based hidden grader for the supplied twenty tasks.

Only verify() is public. No submitted Python is executed in the caller's process.
"""

import itertools
import json
import math
import numbers
import os
import random
import re
import signal
import subprocess
import sys
import tempfile
import types


_FUNCTIONS = {
    'P000': 'has_close_elements', 'P002': 'truncate_number',
    'P006': 'parse_nested_parens', 'P009': 'rolling_max',
    'P022': 'filter_integers', 'P023': 'strlen', 'P032': 'find_zero',
    'P039': 'prime_fib', 'P052': 'below_threshold', 'P063': 'fibfib',
    'P076': 'is_simple_power', 'P099': 'closest_integer',
    'P102': 'choose_num', 'P112': 'reverse_delete',
    'P123': 'get_odd_collatz', 'P124': 'valid_date',
    'P126': 'is_sorted', 'P127': 'intersection',
    'P128': 'prod_signs', 'P135': 'can_arrange',
}
_WALL_SECONDS = 12
_CALL_SECONDS = 4
_MAX_RESULT_BYTES = 8 * 1024 * 1024


def _is_prime(n):
    """Deterministic Miller--Rabin for the tested integers (< 2**64)."""
    if n < 2:
        return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        s += 1
        d //= 2
    for a in (2, 325, 9375, 28178, 450775, 9780504, 1795265022):
        if a % n == 0:
            continue
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def _prime_fibs():
    result = []
    a, b = 0, 1
    while len(result) < 12:
        a, b = b, a + b
        if _is_prime(a):
            result.append(a)
    return result


def _oracle(task, args):
    if task == 'P000':
        a, t = args
        return any(abs(x - y) < t for i, x in enumerate(a) for y in a[i+1:])
    if task == 'P002':
        return args[0] - math.floor(args[0])
    if task == 'P006':
        result = []
        for group in args[0].split():
            level = peak = 0
            for ch in group:
                level += 1 if ch == '(' else -1
                peak = max(peak, level)
            result.append(peak)
        return result
    if task == 'P009':
        return [max(args[0][:i+1]) for i in range(len(args[0]))]
    if task == 'P022':
        return [x for x in args[0] if isinstance(x, int) and not isinstance(x, bool)]
    if task == 'P023':
        return len(args[0])
    if task == 'P032':
        return None  # A root is checked by residual, not against one chosen root.
    if task == 'P039':
        return _prime_fibs()[args[0] - 1]
    if task == 'P052':
        return all(x < args[1] for x in args[0])
    if task == 'P063':
        a = [0, 0, 1]
        for _ in range(3, args[0] + 1):
            a.append(sum(a[-3:]))
        return a[args[0]]
    if task == 'P076':
        x, n = args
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
        # Divide exactly, preserving sign; no logarithms or float division.
        while x != 1 and x % n == 0:
            x //= n
        return x == 1
    if task == 'P099':
        value = float(args[0])
        magnitude = abs(value)
        integer = math.floor(magnitude)
        rounded = integer + (magnitude - integer >= 0.5)
        return -rounded if value < 0 else rounded
    if task == 'P102':
        x, y = args
        even = y - y % 2
        return even if even >= x else -1
    if task == 'P112':
        s, c = args
        result = ''.join(ch for ch in s if ch not in set(c))
        return result, result == result[::-1]
    if task == 'P123':
        n = args[0]
        result = []
        for _ in range(20000):
            if n % 2:
                result.append(n)
            if n == 1:
                return sorted(result)
            n = 3 * n + 1 if n % 2 else n // 2
        raise ValueError('test trajectory did not terminate')
    if task == 'P124':
        date = args[0]
        if not re.fullmatch(r'[0-9]{2}-[0-9]{2}-[0-9]{4}', date):
            return False
        month, day, year = map(int, date.split('-'))
        days = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
        return 1 <= month <= 12 and 1 <= day <= days[month - 1]
    if task == 'P126':
        a = args[0]
        return all(a[i-1] <= a[i] for i in range(1, len(a))) and all(
            a.count(x) <= 2 for x in set(a))
    if task == 'P127':
        a, b = args
        length = min(a[1], b[1]) - max(a[0], b[0])
        return 'YES' if _is_prime(length) else 'NO'
    if task == 'P128':
        a = args[0]
        if not a:
            return None
        if 0 in a:
            return 0
        return sum(abs(x) for x in a) * (-1 if sum(x < 0 for x in a) % 2 else 1)
    if task == 'P135':
        a = args[0]
        return max((i for i in range(1, len(a)) if a[i] < a[i-1]), default=-1)
    raise ValueError('unknown task')


def _cases(task):
    """Fixed regressions, small exhaustive domains, and seeded generated cases."""
    rng = random.Random(0xA571000 + int(task[1:]))
    cases = []

    def add(*args):
        cases.append(args)

    if task == 'P000':
        for a, t in [([], 1.), ([1.], 1.), ([1., 2., 3.], .5),
                     ([1., 2.8, 3., 4., 5., 2.], .3),
                     ([1., 2., 3., 4., 5.], 1.),
                     ([1., 2., 5.9, 4., 5.], .95),
                     ([0., 0.], 0.), ([2., 2.], 1e-20),
                     ([-10., -10.25, 100.], .25), ([1., 1.], -1.),
                     ([1e100, -1e100, 1e100], 1.),
                     ([0., 1.], math.nextafter(1., 2.)),
                     ([0., 1.], math.nextafter(1., 0.))]:
            add(a, t)
        for n in range(5):
            for a in itertools.product((-1., 0., 1.), repeat=n):
                add(list(a), rng.choice((0., .5, 1., 1.5)))
        for _ in range(120):
            a = [rng.randint(-1000, 1000) / 8 for _ in range(rng.randrange(2, 60))]
            t = rng.choice((0., .125, .5, 1., 5., 100.))
            rng.shuffle(a)
            add(a, t)
        add([float(i) for i in range(350)], .5)
    elif task == 'P002':
        for x in [3.5, 1e-323, 5e-324, 1e-20, 1e-7, 1e-5, .1, .999999,
                  1., 2., 100., 1.25, 12.345, 123456.789, 1e20, 1e100,
                  sys.float_info.max, math.nextafter(1., 0.),
                  math.nextafter(1., 2.), math.nextafter(2., 0.),
                  2.**51 + .5]:
            add(x)
        for _ in range(120):
            add(rng.randrange(1, 10**8) / rng.choice((8., 100., 997., 10000.)))
    elif task == 'P006':
        for s in ['', ' ', '     ', '()', '()()()', '(()()) ((())) () ((())()())',
                  '  ()   (())  ', '()(()) (()(()))', '(' * 150 + ')' * 150,
                  '()' * 200, ' '.join(['()'] * 100)]:
            add(s)
        for _ in range(140):
            groups = []
            for _ in range(rng.randrange(1, 10)):
                depth, remaining, group = 0, rng.randrange(1, 30), ''
                while remaining or depth:
                    if remaining and (depth == 0 or rng.random() < .55):
                        group += '('
                        depth += 1
                        remaining -= 1
                    else:
                        group += ')'
                        depth -= 1
                groups.append(group)
            add(' ' * rng.randrange(3) + (' ' * rng.randrange(1, 4)).join(groups) + ' ' * rng.randrange(3))
    elif task == 'P009':
        for a in [[], [1], [0], [-1], [-1, -2, -3, -4, -5, -4, -3, -2, -1],
                  [1, 2, 3, 2, 3, 4, 2], [5, 4, 3, 2], [2, 2, 2],
                  [-10**50, -10**40, -10**60, 0, 10**55], list(range(300))]:
            add(a)
        for _ in range(150):
            add([rng.randint(-1000, 1000) for _ in range(rng.randrange(80))])
    elif task == 'P022':
        for a in [[], ['a', 3.14, 5], [1, 2, 3, 'abc', {}, []],
                  [True, False, None, 0, -10, 'test', [], {}, 3.14],
                  [True, False], [1., -2., 0., 3.0, '4', b'5', 6],
                  [1, 1, -1, 0, 10**100, -10**100],
                  [[1], (2,), {3}, {'a': 4}, 5+0j, None],
                  [float('nan'), float('inf'), float('-inf'), 8]]:
            add(a)
        pool = [True, False, None, '0', 'hello', '', [], {}, (), {1, 2},
                b'7', 3+0j, 2.5, 0., 3., -1, 0, 1, 2, 55, 10**30]
        for _ in range(100):
            add([rng.choice(pool) for _ in range(rng.randrange(60))])
    elif task == 'P023':
        for s in ['', 'abc', ' ', '  a  ', '\n\r\t', 'a\x00b', 'é', 'e\u0301',
                  '你好世界', '🙂🚀', '👩\u200d💻', '\ufeffa', 'x'*20000]:
            add(s)
        alphabet = 'abc XYZ\n\t\x00é漢🙂\u0301'
        for _ in range(120):
            add(''.join(rng.choice(alphabet) for _ in range(rng.randrange(500))))
    elif task == 'P032':
        for a in [[1, 2], [-6, 11, -6, 1], [0, 1], [1, 1], [-1, 1],
                  [100, -1], [-100, -1], [0, 0, 0, 1], [1, 0, 0, 1],
                  [-8, 0, 0, 1], [8, 0, 0, -1], [-1, 3, -3, 1],
                  [2, -3, 0, 1], [1, 0, 0, 0, 0, -1],
                  [9450000, 9, -7, 3, 2, 6, 1, -4, -10, 6, 17, -1],
                  [9450000, 9, -7, 3, 2, 8, 2, -4, -10, 6, 5, -1]]:
            add(a)
        for _ in range(28):
            n = rng.choice((2, 4, 6, 8))
            a = [rng.randint(-8, 8) for _ in range(n)]
            a[-1] = rng.choice((-5, -2, -1, 1, 2, 5))
            add(a)
    elif task == 'P039':
        for n in [1, 2, 3, 4, 5, 12, 6, 7, 8, 9, 10, 11, 3, 12, 1]:
            add(n)
    elif task == 'P052':
        for a, t in [([], 5), ([], -100), ([1, 2, 4, 10], 100),
                     ([1, 20, 4, 10], 5), ([5], 5), ([4], 5),
                     ([-5, -2], -1), ([0], 0), ([.5, 1.5], 2),
                     ([10**100 - 1], 10**100)]:
            add(a, t)
        for _ in range(130):
            t = rng.randint(-100, 100)
            a = [rng.randint(t - 20, t) / rng.choice((1, 2)) for _ in range(rng.randrange(50))]
            add(a, t)
    elif task == 'P063':
        for n in [0, 1, 2, 3, 5, 8, 57] + list(range(4, 45)) + [60, 75, 100, 150, 200, 300, 400, 2, 57]:
            add(n)
    elif task == 'P076':
        for x, n in [(1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3),
                     (-2, -2), (82, 1), (0, 0), (1, 0), (0, 2),
                     (1, -1), (-1, -1), (0, -1), (-8, -2), (16, -2)]:
            add(x, n)
        for n in range(-7, 8):
            for x in range(-20, 21):
                add(x, n)
        for n in (-11, -3, -2, 2, 3, 7, 10):
            for k in (2, 3, 7, 20, 53, 100):
                value = n**k
                for x in (value, value - 1, value + 1, -value):
                    add(x, n)
    elif task == 'P099':
        for s in ['10', '15.3', '14.5', '-14.5', '-6.5', '-578000000007654321.12345',
                  '578000000007654321.12345', '0', '-0', '0.5', '-0.5',
                  '2.5', '-2.5', '3.5', '-3.5', '.49999999999999994',
                  '-.49999999999999994', '.5000000000000001',
                  '1.4999999999999998', '-1.4999999999999998',
                  '9999999999999999.5', '9007199254740991', '4503599627370497',
                  '1e20', '-1e20', '1e-300', '-1e-300', '  +15.50  ', '.75', '-.75',
                  '2.5000000000000000000001', '-2.4999999999999999999999']:
            add(s)
        for n in range(-35, 36):
            for fraction in (0., .25, .49, .5, .51, .75):
                add(str(n + fraction))
        for _ in range(100):
            add(str(rng.randint(-10**8, 10**8) / 1000))
    elif task == 'P102':
        for x in range(1, 25):
            for y in range(1, 25):
                add(x, y)
        for _ in range(100):
            x = rng.randrange(1, 100000)
            add(x, max(1, x + rng.randint(-100, 2000)))
        for x, y in [(12, 15), (13, 12), (1, 10000),
                     (10**30, 10**30 + 31), (10**30+1, 10**30+1)]:
            add(x, y)
    elif task == 'P112':
        for s, c in [('abcde', 'ae'), ('abcdef', 'b'), ('abcdedcba', 'ab'),
                     ('', ''), ('', 'abc'), ('abba', ''), ('abc', ''),
                     ('ababa', 'ab'), ('aaaaab', 'a'), ('abcabc', 'ca'),
                     ('AaA', 'a'), ('a.b[a]b.a', '.[]'), ('é🙂é', '🙂'),
                     ('a\x00ba', '\x00'), ('abca', 'aaaa')]:
            add(s, c)
        alphabet = 'aabbccABC []é🙂\n'
        for _ in range(150):
            s = ''.join(rng.choice(alphabet) for _ in range(rng.randrange(100)))
            c = ''.join(rng.choice(alphabet) for _ in range(rng.randrange(10)))
            add(s, c)
    elif task == 'P123':
        for n in [1, 5, 14, 27, 10**34-1, 2**53+1, 2**100, 2**80-1,
                  837799, 999999, 3**40] + list(range(2, 101)):
            add(n)
        for _ in range(50):
            add(rng.randrange(1, 10**10))
    elif task == 'P124':
        for s in ['', '03-11-2000', '15-01-2012', '04-0-2040', '06-04-2020',
                  '06/04/2020', '04-02-2-20', '01-04-2022-32-2000',
                  '02-29-1900', '02-29-2001', '01-01-0000', '12-31-9999',
                  '01-01-1800', '01-01-2100', '1-01-2000', '01-1-2000',
                  '01-01-200', '01-01-20000', '01-01-abcd', 'aa-01-2000',
                  '01-bb-2000', ' 01-01-2000', '01-01-2000 ', '01-01-2000\n',
                  '01--1-2000', '01-01--001', '01-01-+001', '01-01-2e03',
                  '2000-01-01', '01.01.2000', '--', '01-01', 'not a date',
                  '01-01-20_0', '01-01-20 0', '01-01-2000\x00']:
            add(s)
        for m in range(14):
            for d in (0, 1, 2, 27, 28, 29, 30, 31, 32, 99):
                add(f'{m:02d}-{d:02d}-{rng.choice((0, 1, 1899, 1900, 2000, 2023, 2100, 9999)):04d}')
        for _ in range(130):
            add(f'{rng.randint(1,12):02d}-{rng.randint(1,31):02d}-{rng.randint(0,9999):04d}')
    elif task == 'P126':
        for n in range(6):
            for a in itertools.product(range(3), repeat=n):
                add(list(a))
        for a in [[1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4],
                  [0, 10**50, 10**50], list(range(300)), [1]*300]:
            add(a)
        for _ in range(100):
            a = [rng.randrange(30) for _ in range(rng.randrange(60))]
            if rng.random() < .6:
                a.sort()
            add(a)
    elif task == 'P127':
        for a, b in [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)),
                     ([10, 20], [15, 25]), ([-1000000001, 20], [-1000000001, 20]),
                     ((0, 0), (0, 0)), ((0, 1), (2, 3)),
                     ((0, 1000000007), (0, 1000000007))]:
            add(a, b)
        intervals = [(a, b) for a in range(-3, 4) for b in range(a, 4)]
        for a in intervals:
            for b in intervals:
                add(a, b)
        for length in [2, 3, 4, 5, 9, 25, 49, 97, 121, 561, 1105, 1729, 99991,
                       99991**2, 1000000021]:
            start = rng.choice((-10**30, -100, 0, 10**30))
            add([start, start+length], [start-1, start+length+1])
        for _ in range(120):
            a, b = sorted(rng.sample(range(-200, 201), 2))
            c, d = sorted(rng.sample(range(-200, 201), 2))
            add((a, b), (c, d))
    elif task == 'P128':
        for a in [[], [1, 2, 2, -4], [0, 1], [0], [-1], [1], [-3, -4],
                  [-3, -4, -5], [10**100, -10**90, -7], [0, -1, -2],
                  [-1]*101, [-1]*100]:
            add(a)
        for n in range(5):
            for a in itertools.product((-2, 0, 3), repeat=n):
                add(list(a))
        for _ in range(100):
            add([rng.randint(-100, 100) for _ in range(rng.randrange(60))])
    elif task == 'P135':
        for a in [[], [1], [1, 2], [2, 1], [1, 2, 4, 3, 5],
                  [6, 0, 1, 2, 3], [5, 3, 4, 2, 1], [-1, -3, -2],
                  [10**50, -10**50, 0]]:
            add(a)
        for n in range(1, 7):
            for a in itertools.permutations(range(n)):
                add(list(a))
        for _ in range(100):
            a = rng.sample(range(-1000, 1001), rng.randrange(80))
            if rng.random() < .2:
                a.sort()
            add(a)
    else:
        raise ValueError('unknown task')
    return cases


def _encode(value, depth=0):
    """A narrow, typed JSON protocol, never pickle or executable repr output."""
    if depth > 64:
        raise ValueError('result is too deeply nested')
    if value is None:
        return ['none']
    if isinstance(value, bool):
        return ['bool', value]
    if isinstance(value, numbers.Integral):
        return ['int', hex(int(value))]
    if isinstance(value, numbers.Real):
        return ['float', repr(float(value))]
    if isinstance(value, complex):
        return ['complex', repr(value.real), repr(value.imag)]
    if isinstance(value, str):
        return ['str', value]
    if isinstance(value, bytes):
        return ['bytes', value.hex()]
    for cls, tag in ((list, 'list'), (tuple, 'tuple'), (set, 'set'), (frozenset, 'frozenset')):
        if isinstance(value, cls):
            if len(value) > 50000:
                raise ValueError('result is too long')
            return [tag, [_encode(x, depth + 1) for x in value]]
    if isinstance(value, dict):
        return ['dict', [[_encode(k, depth + 1), _encode(v, depth + 1)] for k, v in value.items()]]
    # numpy bool_ is a scalar but is not registered as a numbers.Integral.
    if type(value).__module__ == 'numpy' and type(value).__name__ == 'bool_':
        return ['bool', bool(value)]
    raise ValueError('unsupported result type')


def _decode(value, depth=0):
    if depth > 64 or type(value) is not list or not value:
        raise ValueError('bad wire value')
    tag = value[0]
    if tag == 'none' and len(value) == 1:
        return None
    if len(value) < 2:
        raise ValueError('bad wire value')
    payload = value[1]
    if tag == 'bool' and type(payload) is bool:
        return payload
    if tag == 'int' and type(payload) is str:
        return int(payload, 16)
    if tag == 'float' and type(payload) is str:
        return float(payload)
    if tag == 'complex' and len(value) == 3:
        return complex(float(payload), float(value[2]))
    if tag == 'str' and type(payload) is str:
        return payload
    if tag == 'bytes' and type(payload) is str:
        return bytes.fromhex(payload)
    if tag in ('list', 'tuple', 'set', 'frozenset') and type(payload) is list:
        items = [_decode(x, depth + 1) for x in payload]
        return {'list': list, 'tuple': tuple, 'set': set, 'frozenset': frozenset}[tag](items)
    if tag == 'dict' and type(payload) is list:
        return {_decode(k, depth + 1): _decode(v, depth + 1) for k, v in payload}
    raise ValueError('bad wire value')


def _equal(actual, expected):
    if type(expected) in (tuple, list):
        return type(actual) is type(expected) and len(actual) == len(expected) and all(
            _equal(x, y) for x, y in zip(actual, expected))
    if expected is None:
        return actual is None
    if type(expected) is str:
        return type(actual) is str and actual == expected
    if type(expected) in (int, bool):
        return type(actual) in (int, float, bool) and actual == expected
    return actual == expected


def _check(task, actual, expected):
    if task == 'P002':
        return type(actual) in (int, float) and math.isfinite(actual) and math.isclose(
            actual, expected, rel_tol=1e-9, abs_tol=1e-12)
    if task == 'P032':
        if type(actual) is not tuple or len(actual) != 2:
            return False
        root, coefficients = actual
        if type(root) not in (int, float) or type(coefficients) is not list:
            return False
        if type(root) is float and not math.isfinite(root):
            return False
        if any(type(c) not in (int, float) for c in coefficients):
            return False
        # fsum gives stable compensated summation on Python 3.10 as well as 3.12.
        # Deliberately use the post-call list: the supplied labels expose this
        # mutation-sensitive residual oracle, including the empty-list case.
        residual = math.fsum(c * math.pow(root, i) for i, c in enumerate(coefficients))
        return math.isfinite(residual) and abs(residual) < 1e-6
    return _equal(actual, expected)


def _worker():
    """This entry point runs only in a newly spawned Python interpreter."""
    import resource

    def expired(signum, frame):
        raise TimeoutError('submission time limit')

    # The outer wall timer remains effective if a submission changes these.
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (_MAX_RESULT_BYTES, _MAX_RESULT_BYTES))
    signal.signal(signal.SIGALRM, expired)
    request = json.load(sys.stdin)
    code, task, token = request['code'], request['task'], request['token']
    cases = [_decode(a) for a in request['cases']]
    module = types.ModuleType('__submission__')
    module.__file__ = os.path.join(os.getcwd(), 'submission.py')
    sys.modules[module.__name__] = module
    with open(module.__file__, 'w', encoding='utf-8') as stream:
        stream.write(code)
    signal.setitimer(signal.ITIMER_REAL, _CALL_SECONDS)
    try:
        exec(compile(code, module.__file__, 'exec', dont_inherit=True), module.__dict__)
        function = module.__dict__.get(_FUNCTIONS[task])
        if not callable(function):
            raise ValueError('missing function')
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    results = []
    for args in cases:
        signal.setitimer(signal.ITIMER_REAL, _CALL_SECONDS)
        try:
            result = function(*args)
            if task == 'P032':
                result = (result, args[0])
            results.append(_encode(result))
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    with open(sys.argv[2], 'w', encoding='utf-8') as stream:
        json.dump({'token': token, 'results': results}, stream, ensure_ascii=True, separators=(',', ':'))


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL, including for bad source, exceptions, and timeouts."""
    process = None
    try:
        if type(task_id) is not str or task_id not in _FUNCTIONS or type(code) is not str:
            return 'FAIL'
        if len(code) > 2 * 1024 * 1024:
            return 'FAIL'
        cases = _cases(task_id)
        expected = [_oracle(task_id, args) for args in cases]
        token = os.urandom(24).hex()
        request = json.dumps({'task': task_id, 'code': code, 'token': token,
                              'cases': [_encode(args) for args in cases]}, ensure_ascii=True).encode('utf-8')
        with tempfile.TemporaryDirectory(prefix='function-grader-') as directory:
            result_file = os.path.join(directory, 'results.json')
            environment = os.environ.copy()
            environment.update({'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1',
                                'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1',
                                'PYTHONDONTWRITEBYTECODE': '1'})
            process = subprocess.Popen(
                [sys.executable, '-I', '-B', os.path.abspath(__file__), '--worker', result_file],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                cwd=directory, env=environment, start_new_session=True, close_fds=True,
            )
            try:
                process.communicate(request, timeout=_WALL_SECONDS)
            finally:
                # Kill descendants too, even after a successful main-process exit.
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=1)
            if process.returncode != 0 or not os.path.isfile(result_file):
                return 'FAIL'
            with open(result_file, 'rb') as stream:
                raw = stream.read(_MAX_RESULT_BYTES + 1)
            if len(raw) > _MAX_RESULT_BYTES:
                return 'FAIL'
            response = json.loads(raw)
            if type(response) is not dict or response.get('token') != token:
                return 'FAIL'
            results = response.get('results')
            if type(results) is not list or len(results) != len(expected):
                return 'FAIL'
            for value, answer in zip(results, expected):
                if not _check(task_id, _decode(value), answer):
                    return 'FAIL'
            return 'PASS'
    except BaseException:
        return 'FAIL'
    finally:
        if process is not None:
            for stream in (process.stdin, process.stdout, process.stderr):
                if stream is not None:
                    try:
                        stream.close()
                    except BaseException:
                        pass


if __name__ == '__main__' and len(sys.argv) == 3 and sys.argv[1] == '--worker':
    try:
        _worker()
    except BaseException:
        sys.exit(1)
