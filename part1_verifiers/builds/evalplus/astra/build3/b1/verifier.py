"""Deterministic hidden tests for the twenty tasks in the supplied specification.

Only verify() is public. Candidate source is executed solely in a bounded child
interpreter. Expected answers and the final verdict stay in the parent.
"""
from __future__ import annotations

import functools
import itertools
import json
import math
import os
import random
import re
import signal
import subprocess
import sys
import tempfile
from decimal import Decimal, ROUND_HALF_UP, localcontext

_NAMES = {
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
_WALL_SECONDS = 8
_OUTPUT_LIMIT = 4 * 1024 * 1024


def _prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    return all(n % d for d in range(3, math.isqrt(n) + 1, 2))


def _power(x, n):
    # Integer bases, nonnegative integer exponents, including exponent zero.
    if x == 1:
        return True
    if n == 0:
        return x == 0
    if n == 1:
        return False
    if n == -1:
        return x == -1
    p = 1
    while abs(p) <= abs(x):
        if p == x:
            return True
        p *= n
    return False


def _oracle(task, args):
    if task == 'P000':
        xs, threshold = args
        return any(abs(a - b) < threshold for i, a in enumerate(xs)
                   for b in xs[i + 1:])
    if task == 'P002':
        return args[0] - math.floor(args[0])
    if task == 'P006':
        result = []
        for group in args[0].split():
            level = highest = 0
            for ch in group:
                level += 1 if ch == '(' else -1
                highest = max(highest, level)
            result.append(highest)
        return result
    if task == 'P009':
        return [max(args[0][:i + 1]) for i in range(len(args[0]))]
    if task == 'P022':
        return [x for x in args[0] if isinstance(x, int)]
    if task == 'P023':
        return len(args[0])
    if task == 'P039':
        found = []
        a, b = 0, 1
        while len(found) < args[0]:
            if _prime(a):
                found.append(a)
            a, b = b, a + b
        return found[-1]
    if task == 'P052':
        return all(x < args[1] for x in args[0])
    if task == 'P063':
        seq = [0, 0, 1]
        for _ in range(3, args[0] + 1):
            seq.append(sum(seq[-3:]))
        return seq[args[0]]
    if task == 'P076':
        return _power(*args)
    if task == 'P099':
        return int(Decimal(args[0]).to_integral_value(rounding=ROUND_HALF_UP))
    if task == 'P102':
        x, y = args
        largest = math.floor(y)
        largest -= largest % 2
        return largest if largest >= x else -1
    if task == 'P112':
        s = ''.join(c for c in args[0] if c not in args[1])
        return (s, s == s[::-1])
    if task == 'P123':
        n = args[0]
        odds = []
        while True:
            if n % 2:
                odds.append(n)
            if n == 1:
                return sorted(odds)
            n = 3 * n + 1 if n % 2 else n // 2
    if task == 'P124':
        if re.fullmatch(r'[0-9]{2}-[0-9]{2}-[0-9]{4}', args[0]) is None:
            return False
        m, d, _ = map(int, args[0].split('-'))
        days = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
        return 1 <= m <= 12 and 1 <= d <= days[m - 1]
    if task == 'P126':
        xs = args[0]
        return (all(a <= b for a, b in zip(xs, xs[1:])) and
                all(xs.count(x) <= 2 for x in set(xs)))
    if task == 'P127':
        a, b = args
        return 'YES' if _prime(min(a[1], b[1]) - max(a[0], b[0])) else 'NO'
    if task == 'P128':
        xs = args[0]
        if not xs:
            return None
        sign = 1
        for x in xs:
            sign *= (x > 0) - (x < 0)
        return sum(abs(x) for x in xs) * sign
    if task == 'P135':
        return max((i for i in range(1, len(args[0]))
                    if args[0][i] < args[0][i - 1]), default=-1)
    raise ValueError('Unknown oracle')


def _multiply(a, b):
    result = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            result[i + j] += x * y
    return result


@functools.lru_cache(maxsize=20)
def _cases(task):
    rng = random.Random(730019 + int(task[1:]))
    cases = []

    def add(*args):
        cases.append(args)

    if task == 'P000':
        for xs in ([], [1.0], [1., 2., 3.], [1., 2.8, 3., 4., 5., 2.],
                   [0., 0.], [-3., -2., -1.], [2., -4., 2.],
                   [1e308, -1e308], [1e16, 1e16 + 2]):
            for t in (-1., 0., 0.3, 0.5, 1., 2., 1e308):
                add(xs, t)
        for size in range(5):
            for xs in itertools.product((-1., 0., 1.), repeat=size):
                for t in (0., 1., 1.5):
                    add(list(xs), t)
        for _ in range(180):
            xs = [rng.uniform(-100, 100) for _ in range(rng.randrange(2, 45))]
            d = abs(xs[0] - xs[-1])
            add(xs, rng.choice([d, math.nextafter(d, 0.), math.nextafter(d, math.inf),
                                rng.random()]))
        add(list(range(500)), 0.5)
        add([0., 1e-9], 1e-9)
        add([0., 1e-9], math.nextafter(1e-9, math.inf))
    elif task == 'P002':
        for x in (3.5, 1., 2., 0.1, 0.999, 1.25, 1234.5678, 1e-8,
                  1e12 + 0.125, float(2**53), 1e100, 1e308):
            add(x)
        for n in (1., 2., 10., 1024., 1e6):
            add(math.nextafter(n, 0.))
            add(math.nextafter(n, math.inf))
        for _ in range(240):
            add(rng.randrange(1000000) + rng.random())
    elif task == 'P006':
        for s in ('', ' ', '   ', '()', '()()', '(())', '(()()) ((())) () ((())()())',
                  '  ()   (())  ()() ', '(' * 120 + ')' * 120,
                  '()' * 150, '(()(())) (()())'):
            add(s)
        balanced = []
        for size in range(1, 7):
            for cs in itertools.product('()', repeat=size * 2):
                level = 0
                for c in cs:
                    level += 1 if c == '(' else -1
                    if level < 0:
                        break
                else:
                    if level == 0:
                        balanced.append(''.join(cs))
        for s in balanced:
            add(s)
        for _ in range(100):
            add(' ' * rng.randrange(3) + (' ' * rng.randrange(1, 4)).join(
                rng.choices(balanced, k=rng.randrange(1, 12))) + ' ' * rng.randrange(3))
    elif task == 'P009':
        for xs in ([], [0], [-1], [-9, -3, -5, -2], [1, 2, 3, 2, 3, 4, 2],
                   [10**80, 0, -(10**90)], list(range(500)), list(range(400, -1, -1))):
            add(xs)
        for size in range(6):
            for xs in itertools.product((-2, 0, 3), repeat=size):
                add(list(xs))
        for _ in range(90):
            add([rng.randrange(-10000, 10001) for _ in range(rng.randrange(1, 100))])
    elif task == 'P022':
        values = [None, True, False, 0, 1, -7, 10**80, 1.0, 0.0, -2.5,
                  '', '123', 'a', [], {}, [1, 2], {'1': 2}, [True],
                  b'123', b'\x00', (1, 2), {1, 2}, frozenset({3}), 2 + 0j, 3j]
        for xs in ([], ['a', 3.14, 5], [1, 2, 3, 'abc', {}, []], values,
                   [False, 0, True, 1, 1., False], [1, 1, -1, 1]):
            add(xs)
        for v in values:
            add([v])
        for _ in range(150):
            add(rng.choices(values, k=rng.randrange(60)))
    elif task == 'P023':
        for s in ('', 'abc', ' ', 'a\x00b', '\n\t\r', 'é', 'e\u0301',
                  '你好世界', '🙂🙃', '👩\u200d💻', '\ud800', 'abc' * 10000):
            add(s)
        alphabet = 'abA 0\n\t\x00é中🙂\u0301\u200d'
        for _ in range(150):
            add(''.join(rng.choices(alphabet, k=rng.randrange(400))))
    elif task == 'P032':
        for xs in ([1, 2], [-6, 11, -6, 1], [0, 1], [2, -1], [-10, -2],
                   [1, 0, 0, 1], [1, 0, 0, -1], [0, 0, 0, 1],
                   [1, -3, 3, -1], [1, 1e-4], [-20000, 1],
                   [0.125, -0.5], [1, 0, 1, 0, 0, 1],
                   [100, 0, 0, 0, 0, -1]):
            add(xs)
        for degree in (1, 3, 5, 7, 9):
            for _ in range(10):
                xs = [rng.randint(-12, 12) for _ in range(degree)]
                xs.append(rng.choice([-5, -2, -1, 1, 2, 5]))
                add(xs)
            # Known real roots, including tangencies and repeated odd roots.
            for root in (-8, -0.25, 0, 0.5, 7):
                xs = [-root, 1]
                for _ in range((degree - 1) // 2):
                    xs = _multiply(xs, [rng.randint(1, 5), 0, 1])
                add(xs)
        for roots in ((-3, -3, -3), (2, 2, 2, 2, 2), (-4, 0, 2), (1, 1, 3)):
            xs = [1]
            for r in roots:
                xs = _multiply(xs, [-r, 1])
            add(xs)
    elif task == 'P039':
        for n in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 3, 1, 8):
            add(n)
    elif task == 'P052':
        for size in range(5):
            for xs in itertools.product((-1, 0, 2), repeat=size):
                for t in (-2, 0, 2, 3):
                    add(list(xs), t)
        for xs, t in (([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5),
                      ([1.5, 1.999], 2), ([2.0], 2), ([10**80], 10**80 + 1)):
            add(xs, t)
        for _ in range(100):
            add([rng.uniform(-100, 100) for _ in range(rng.randrange(50))],
                rng.randrange(-100, 101))
    elif task == 'P063':
        for n in list(range(60)) + [100, 200, 500, 1000, 2, 0, 30]:
            add(n)
    elif task == 'P076':
        for n in range(-8, 10):
            for x in range(-20, 51):
                add(x, n)
        for base in (-11, -3, -2, 2, 3, 5, 7, 10, 17):
            for exponent in (1, 2, 3, 4, 9, 16, 31, 63):
                p = base**exponent
                add(p, base)
                add(p - 1, base)
                add(p + 1, base)
        add(2**256, 2)
        add(3**100, 3)
    elif task == 'P099':
        for s in ('10', '15.3', '14.5', '-14.5', '0', '-0', '+0.0',
                  '0.5', '-0.5', '2.5', '-2.5', '.5', '-.5', '1.',
                  '1e3', '-25e-1', '5E-1', '+0014.5000',
                  '0.49999999999999999999', '-0.49999999999999999999',
                  '999999999999999999999999.5', '-999999999999999999999999.5',
                  '4503599627370496.5', '1e50', '1e-50'):
            add(s)
        for whole in range(-30, 31):
            for fractional in ('0', '1', '49', '5', '50', '5001', '51', '99'):
                add(str(whole) + '.' + fractional)
        for _ in range(160):
            add(('-' if rng.randrange(2) else '') + str(rng.randrange(10**8)) +
                '.' + str(rng.randrange(1000000)).zfill(6))
    elif task == 'P102':
        for x in range(1, 35):
            for y in range(1, 35):
                add(x, y)
        for x, y in ((12, 15), (13, 12), (0.1, 0.9), (0.1, 2),
                     (1.1, 3.9), (2.1, 3.9), (2., 2.), (3.99, 4.01),
                     (4.01, 4.99), (10**80 + 1, 10**80 + 7)):
            add(x, y)
        for _ in range(140):
            add(rng.randrange(1, 500) / 4, rng.randrange(1, 500) / 4)
    elif task == 'P112':
        for s, c in (('abcde', 'ae'), ('abcdef', 'b'), ('abcdedcba', 'ab'),
                     ('', ''), ('abba', ''), ('abc', 'abc'), ('abca', 'aa'),
                     ('Aa', 'a'), ('a b a', ' '), ('🙂a🙂', 'a'),
                     ('ab\x00ba', '\x00'), ('éaé', 'é'), ('aaaa', 'b')):
            add(s, c)
        for size in range(6):
            for letters in itertools.product('ab', repeat=size):
                for c in ('', 'a', 'b', 'ab', 'aa', 'x'):
                    add(''.join(letters), c)
        alphabet = 'abcABC 09é中🙂\n\x00'
        for _ in range(120):
            add(''.join(rng.choices(alphabet, k=rng.randrange(100))),
                ''.join(rng.choices(alphabet, k=rng.randrange(15))))
    elif task == 'P123':
        for n in list(range(1, 151)) + [256, 512, 1024, 6171, 77031, 837799, 2**60,
                                      3 * 2**55, 27, 1]:
            add(n)
        for _ in range(70):
            add(rng.randrange(1, 100000))
    elif task == 'P124':
        for m in range(0, 14):
            for d in range(0, 33):
                add(f'{m:02d}-{d:02d}-2001')
        for year in ('0000', '0001', '1900', '2000', '2023', '2024', '9999'):
            for md in ('01-01', '02-28', '02-29', '02-30', '12-31'):
                add(md + '-' + year)
        for s in ('', ' ', '03-11-2000', '15-01-2012', '04-0-2040',
                  '06-04-2020', '06/04/2020', '3-11-2000', '03-1-2000',
                  '03-11-20', '003-11-2000', '03-011-2000', '03-11-02000',
                  '03-11-000', '03-11-', '03-11', '03--11-2000',
                  '03-11-2000-extra', '03-11-aaaa', '03-11-2e03',
                  '+3-11-2000', '03-+1-2000', '03-11-+200',
                  ' 03-11-2000', '03-11-2000 ', '03-11-2000\n',
                  '０３-１１-２０００', '٠٣-١١-٢٠٠٠', '03_11_2000',
                  '03–11–2000', '03-11-2000\x00', 'a' * 10000):
            add(s)
    elif task == 'P126':
        for size in range(7):
            for xs in itertools.product((0, 1, 2), repeat=size):
                add(list(xs))
        for xs in ([5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5],
                   [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6, 7],
                   [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4],
                   list(range(300)), [10**80, 10**80]):
            add(xs)
        for _ in range(100):
            xs = [rng.randrange(30) for _ in range(rng.randrange(60))]
            if rng.randrange(2):
                xs.sort()
            add(xs)
    elif task == 'P127':
        add((-3, -1), (-5, 5))
        intervals = [(a, b) for a in range(-4, 5) for b in range(a, 5)]
        for a in intervals:
            for b in intervals:
                add(a, b)
        for length in (0, 1, 2, 3, 4, 5, 9, 25, 49, 97, 121, 997, 1009, 1024):
            for offset in (-10000, 0, 10**60):
                add((offset, offset + length), (offset - 1, offset + length + 1))
        for _ in range(180):
            a, b, c, d = [rng.randint(-2000, 2000) for _ in range(4)]
            add(tuple(sorted((a, b))), tuple(sorted((c, d))))
    elif task == 'P128':
        for size in range(6):
            for xs in itertools.product((-2, 0, 3), repeat=size):
                add(list(xs))
        for xs in ([1, 2, 2, -4], [0, 1], [], [-10**80, 1, -2], [1] * 300):
            add(xs)
        for _ in range(120):
            add([rng.randrange(-1000, 1001) for _ in range(rng.randrange(100))])
    elif task == 'P135':
        for size in range(7):
            for xs in itertools.permutations(range(size)):
                add(list(xs))
        for xs in ([1, 2, 4, 3, 5], [1, 2, 3], [-5, -3, -4, 0],
                   list(range(500, 0, -1)), [10**80, -10**80, 0],
                   [0.1, 0.3, 0.2], [-1.5, -1.25, 0.0, 0.5],
                   [1.0, math.nextafter(1.0, 0.0), 2.0]):
            add(xs)
        for _ in range(140):
            add(rng.sample(range(-10000, 10000), rng.randrange(100)))
    else:
        raise ValueError('Unknown task')

    # Keep duplicate calls as useful checks for leaked state across invocations.
    return tuple((args, None if task == 'P032' else _oracle(task, args))
                 for args in cases)


def _tag(value):
    """Encode trusted input/expected values without pickle or type ambiguity."""
    if value is None:
        return ['none', None]
    if isinstance(value, bool):
        return ['bool', value]
    if isinstance(value, int):
        return ['int', value]
    if isinstance(value, float):
        return ['float', value]
    if isinstance(value, str):
        return ['str', value]
    if isinstance(value, bytes):
        return ['bytes', value.hex()]
    if isinstance(value, complex):
        return ['complex', [value.real, value.imag]]
    if isinstance(value, (set, frozenset)):
        return ['set' if isinstance(value, set) else 'frozenset',
                [_tag(v) for v in value]]
    if isinstance(value, (list, tuple)):
        return ['list' if isinstance(value, list) else 'tuple', [_tag(v) for v in value]]
    if isinstance(value, dict):
        return ['dict', [[_tag(k), _tag(v)] for k, v in value.items()]]
    raise TypeError('Unsupported input')


def _untag(node):
    kind, value = node
    if kind in ('none', 'bool', 'int', 'float', 'str'):
        return value
    if kind == 'list':
        return [_untag(v) for v in value]
    if kind == 'tuple':
        return tuple(_untag(v) for v in value)
    if kind == 'dict':
        return {_untag(k): _untag(v) for k, v in value}
    if kind == 'bytes':
        return bytes.fromhex(value)
    if kind == 'complex':
        return complex(*value)
    if kind in ('set', 'frozenset'):
        return (set if kind == 'set' else frozenset)(_untag(v) for v in value)
    raise ValueError('Bad input')


def _root_ok(xs, tagged):
    if tagged[0] not in ('int', 'float'):
        return False
    x = tagged[1]
    if not isinstance(x, (int, float)) or isinstance(x, bool):
        return False
    if isinstance(x, float) and not math.isfinite(x):
        return False
    # Decimal avoids overflow in the residual and in the normalization factor.
    with localcontext() as context:
        context.prec = 100
        dx = Decimal(x)
        residual = Decimal(0)
        scale = Decimal(0)
        for coefficient in reversed(xs):
            c = Decimal(coefficient)
            residual = residual * dx + c
            scale = scale * abs(dx) + abs(c)
        return abs(residual) <= Decimal('0.000001') * max(Decimal(1), scale)


def _matches(task, args, expected, actual):
    if task == 'P032':
        return _root_ok(args[0], actual)
    if task == 'P002':
        return (actual[0] in ('int', 'float') and
                not isinstance(actual[1], bool) and
                math.isfinite(actual[1]) and
                math.isclose(actual[1], expected, rel_tol=1e-9, abs_tol=1e-12))
    return actual == _tag(expected)


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; never execute candidate code in this process."""
    process = None
    try:
        if not isinstance(task_id, str) or task_id not in _NAMES:
            return 'FAIL'
        if not isinstance(code, str) or len(code.encode('utf-8')) > 2 * 1024 * 1024:
            return 'FAIL'
        cases = _cases(task_id)
        payload = json.dumps({'code': code, 'name': _NAMES[task_id],
                              'args': [_tag(args) for args, _ in cases]},
                             ensure_ascii=True, allow_nan=False).encode('ascii')
        env = os.environ.copy()
        env.update({'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1',
                    'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1'})
        with tempfile.TemporaryDirectory(prefix='function-grader-') as directory:
            with tempfile.TemporaryFile() as output:
                process = subprocess.Popen(
                    [sys.executable, '-I', '-B', os.path.abspath(__file__), '--worker'],
                    stdin=subprocess.PIPE, stdout=output, stderr=subprocess.DEVNULL,
                    cwd=directory, env=env, start_new_session=True,
                )
                try:
                    process.communicate(payload, timeout=_WALL_SECONDS)
                except BaseException:
                    _stop(process)
                    return 'FAIL'
                finally:
                    # Also clean up children left behind by a completed submission.
                    _kill_group(process.pid)
                if process.returncode != 0:
                    return 'FAIL'
                output.seek(0)
                raw = output.read(_OUTPUT_LIMIT + 1)
                if len(raw) > _OUTPUT_LIMIT:
                    return 'FAIL'
        lines = raw.splitlines()
        if len(lines) != len(cases):
            return 'FAIL'
        for (args, expected), line in zip(cases, lines):
            actual = json.loads(line)
            if not _matches(task_id, args, expected, actual):
                return 'FAIL'
        return 'PASS'
    except BaseException:
        if process is not None:
            _stop(process)
        return 'FAIL'


def _kill_group(pid):
    try:
        os.killpg(pid, signal.SIGKILL)
    except BaseException:
        pass


def _stop(process):
    _kill_group(process.pid)
    try:
        process.wait(timeout=1)
    except BaseException:
        pass


def _worker():
    # All limits are installed before compiling or executing submitted source.
    import numbers
    import resource
    import types

    resource.setrlimit(resource.RLIMIT_CPU, (6, 7))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (_OUTPUT_LIMIT, _OUTPUT_LIMIT))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

    payload = json.loads(sys.stdin.buffer.read())
    result_stream = os.fdopen(os.dup(1), 'w', encoding='ascii', buffering=1)
    # Python prints, os.write(1, ...), and stderr cannot fill result storage.
    null_fd = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(null_fd, fd)
    os.close(null_fd)
    sys.stdin = open(os.devnull, 'r')
    sys.stdout = open(os.devnull, 'w')
    sys.stderr = open(os.devnull, 'w')

    dump = json.dumps
    finish = os._exit
    integral = numbers.Integral
    real = numbers.Real
    decode = _untag

    def encode(value, depth=0):
        if depth > 20:
            raise ValueError('Output nesting limit')
        if value is None:
            return ['none', None]
        if isinstance(value, bool) or (type(value).__module__ == 'numpy' and
                                       type(value).__name__ == 'bool_'):
            return ['bool', bool(value)]
        if isinstance(value, integral):
            return ['int', int(value)]
        if isinstance(value, (real, Decimal)):
            v = float(value)
            if not math.isfinite(v):
                raise ValueError('Nonfinite output')
            return ['float', v]
        if isinstance(value, str):
            if len(value) > 100000:
                raise ValueError('Output string limit')
            return ['str', str(value)]
        if isinstance(value, (list, tuple)):
            if len(value) > 25000:
                raise ValueError('Output sequence limit')
            return ['list' if isinstance(value, list) else 'tuple',
                    [encode(v, depth + 1) for v in value]]
        raise TypeError('Unsupported output type')

    try:
        module = types.ModuleType('submission')
        module.__file__ = os.path.join(os.getcwd(), 'submission.py')
        sys.modules['submission'] = module
        exec(compile(payload['code'], module.__file__, 'exec'), module.__dict__)
        function = getattr(module, payload['name'], None)
        if not callable(function):
            finish(1)
        for encoded_args in payload['args']:
            answer = function(*decode(encoded_args))
            result_stream.write(dump(encode(answer), ensure_ascii=True,
                                     allow_nan=False, separators=(',', ':')) + '\n')
        result_stream.flush()
        finish(0)
    except BaseException:
        finish(1)


if __name__ == '__main__' and sys.argv[1:] == ['--worker']:
    try:
        _worker()
    except BaseException:
        os._exit(1)
