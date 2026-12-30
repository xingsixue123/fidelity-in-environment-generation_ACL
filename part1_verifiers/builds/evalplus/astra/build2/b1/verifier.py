"""Self-contained, deterministic hidden grader for the supplied twenty tasks.

Only the isolated worker executes submitted source. Expected answers stay in the
parent, and the worker returns a bounded, typed JSON representation of results.
See DECISIONS.md for domains, ambiguity resolutions, and numerical tolerances.
"""

import decimal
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


_WALL_SECONDS = 10
_MAX_RESULT_BYTES = 8 * 1024 * 1024
_FUNCTIONS = {
    "P000": "has_close_elements", "P002": "truncate_number",
    "P006": "parse_nested_parens", "P009": "rolling_max",
    "P022": "filter_integers", "P023": "strlen", "P032": "find_zero",
    "P039": "prime_fib", "P052": "below_threshold", "P063": "fibfib",
    "P076": "is_simple_power", "P099": "closest_integer",
    "P102": "choose_num", "P112": "reverse_delete",
    "P123": "get_odd_collatz", "P124": "valid_date",
    "P126": "is_sorted", "P127": "intersection",
    "P128": "prod_signs", "P135": "can_arrange",
}


def _pack(value):
    """Encode trusted inputs without pickle, preserving Python container types."""
    if value is None:
        return ["none"]
    if isinstance(value, bool):
        return ["bool", value]
    if isinstance(value, int):
        return ["int", str(value)]
    if isinstance(value, float):
        return ["float", value.hex()]
    if isinstance(value, str):
        return ["str", value]
    if isinstance(value, bytes):
        return ["bytes", value.hex()]
    if isinstance(value, complex):
        return ["complex", value.real.hex(), value.imag.hex()]
    if isinstance(value, (list, tuple, set, frozenset)):
        return [type(value).__name__, [_pack(x) for x in value]]
    if isinstance(value, dict):
        return ["dict", [[_pack(k), _pack(v)] for k, v in value.items()]]
    if isinstance(value, range):
        return ["range", value.start, value.stop, value.step]
    if isinstance(value, decimal.Decimal):
        return ["decimal", str(value)]
    if type(value) is object:
        return ["object"]
    raise TypeError("Unsupported test input")


_WORKER = r'''
import decimal
import json
import math
import numbers
import os
import resource
import sys
import types

# Apply limits before even compiling the submission. No stdout/stderr is kept.
resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
resource.setrlimit(resource.RLIMIT_AS, (1024 ** 3, 1024 ** 3))
resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 ** 2, 8 * 1024 ** 2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

def unpack(v):
    tag = v[0]
    if tag == 'none': return None
    if tag == 'bool': return v[1]
    if tag == 'int': return int(v[1])
    if tag == 'float': return float.fromhex(v[1])
    if tag == 'str': return v[1]
    if tag == 'bytes': return bytes.fromhex(v[1])
    if tag == 'complex': return complex(float.fromhex(v[1]), float.fromhex(v[2]))
    if tag == 'list': return [unpack(x) for x in v[1]]
    if tag == 'tuple': return tuple(unpack(x) for x in v[1])
    if tag == 'set': return set(unpack(x) for x in v[1])
    if tag == 'frozenset': return frozenset(unpack(x) for x in v[1])
    if tag == 'dict': return {unpack(k): unpack(w) for k, w in v[1]}
    if tag == 'range': return range(*v[1:])
    if tag == 'decimal': return decimal.Decimal(v[1])
    if tag == 'object': return object()
    raise ValueError('input tag')

def pack_result(v, budget, depth=0):
    # Reject arbitrary objects; no candidate objects are deserialized by parent.
    budget[0] -= 1
    if budget[0] < 0 or depth > 24:
        raise ValueError('result too large')
    if v is None: return ['none']
    if isinstance(v, bool): return ['bool', bool(v)]
    if type(v).__module__ == 'numpy' and type(v).__name__ in ('bool', 'bool_'):
        return ['bool', bool(v)]
    if isinstance(v, numbers.Integral): return ['int', str(int(v))]
    if isinstance(v, (numbers.Real, decimal.Decimal)):
        v = float(v)
        if not math.isfinite(v): raise ValueError('nonfinite result')
        return ['float', v.hex()]
    if isinstance(v, str):
        if len(v) > 200000: raise ValueError('result too large')
        return ['str', str(v)]
    if isinstance(v, (list, tuple)):
        if len(v) > 200000: raise ValueError('result too large')
        return ['list' if isinstance(v, list) else 'tuple',
                [pack_result(x, budget, depth + 1) for x in v]]
    raise TypeError('unsupported result type')

output_fd = int(sys.argv[1])
request = json.loads(sys.stdin.buffer.read())
sys.stdin = open(os.devnull, 'r')
# Register a real module so dataclasses, postponed annotations, and helper
# classes see their own globals through sys.modules, as in a normal program.
submission = types.ModuleType('__main__')
submission.__file__ = os.path.join(os.getcwd(), 'submission.py')
sys.modules['__main__'] = submission
scope = submission.__dict__
try:
    exec(compile(request['code'], scope['__file__'], 'exec'), scope, scope)
    function = scope.get(request['function'])
    if not callable(function): raise TypeError('missing function')
    # Decode every case afresh so input mutation cannot affect later cases.
    for arguments in request['cases']:
        result = function(*unpack(arguments))
        encoded = pack_result(result, [200000])
        line = (json.dumps(encoded, ensure_ascii=True, allow_nan=False,
                           separators=(',', ':')) + '\n').encode('ascii')
        if len(line) > 8 * 1024 ** 2: raise ValueError('result too large')
        view = memoryview(line)
        while view:
            written = os.write(output_fd, view)
            view = view[written:]
except BaseException:
    os._exit(1)
'''


def _prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    return all(n % d for d in range(3, math.isqrt(n) + 1, 2))


def _power(x, base):
    if x == 1:
        return True  # exponent zero, including Python's 0**0
    if base == 0:
        return x == 0
    if base == 1:
        return False
    if base == -1:
        return x == -1
    value = 1
    while abs(value) <= abs(x):
        if value == x:
            return True
        value *= base
    return False


def _multiply(a, b):
    result = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            result[i + j] += x * y
    return result


@functools.lru_cache(maxsize=20)
def _cases(task_id):
    """Independent exact oracles and fixed-seed test construction."""
    rng = random.Random(9173 + int(task_id[1:]))
    cases = []

    def add(args, expected):
        cases.append((args, expected))

    if task_id == "P000":
        def put(a, t):
            add((a, t), any(abs(x - y) < t for i, x in enumerate(a) for y in a[i + 1:]))
        for a in ([], [0.0], [1., 2., 3.], [1., 2.8, 3., 4., 5., 2.],
                  [-3., -1., -2.], [4., 4.], [1., 100., 1.125],
                  [1e308, -1e308], [0., -0.], [1., math.nextafter(1., 2.)]):
            for t in (-2., 0., 1e-16, 0.125, 0.3, 0.5, 1., 2., 1e308):
                put(a, t)
        for a in itertools.product((-1., 0., 1.), repeat=3):
            for t in (0., 1., math.nextafter(1., 2.)):
                put(list(a), t)
        for _ in range(160):
            a = [rng.randrange(-100, 101) / 8 for _ in range(rng.randrange(0, 45))]
            rng.shuffle(a)
            put(a, rng.choice([-1., 0., 0.125, 0.25, 1., 5., rng.random()]))

    elif task_id == "P002":
        values = [3.5, 1., 2., 0.125, 0.5, 0.999, 1e-12, 1e-7, 12.34567,
                  123456789.125, float(2 ** 52), math.nextafter(1., 0.),
                  math.nextafter(1., 2.), math.nextafter(2., 0.), 1e100, 1e308]
        values += [rng.uniform(0.0001, 100000) for _ in range(160)]
        values += [k + m / 16 for k in (0, 1, 2, 31, 1024) for m in range(1, 16)]
        for x in values:
            add((x,), x - math.floor(x))

    elif task_id == "P006":
        def put(s):
            depths = []
            for group in s.split():
                level = peak = 0
                for c in group:
                    level += 1 if c == '(' else -1
                    peak = max(peak, level)
                depths.append(peak)
            add((s,), depths)
        for s in ('', ' ', '   ', '()', '(())', '()()', '()(())',
                  '(()()) ((())) () ((())()())', '  ()   (())  ',
                  '(' * 180 + ')' * 180, '()' * 250):
            put(s)
        def balanced(n):
            if n == 0:
                return ['']
            return ['(' + a + ')' + b for i in range(n)
                    for a in balanced(i) for b in balanced(n - 1 - i)]
        groups = [s for n in range(1, 6) for s in balanced(n)]
        for group in groups:
            put(group)
        for _ in range(100):
            put((' ' * rng.randint(1, 3)).join(rng.choices(groups, k=rng.randint(1, 8))))

    elif task_id == "P009":
        arrays = [[], [1], [-8], [1, 2, 3, 2, 3, 4, 2], [-9, -8, -15, -1],
                  [4, 4, 4], [5, 4, 3, 2, 1], [-10 ** 100, -10 ** 90, 0, 10 ** 100]]
        arrays += [list(a) for n in range(5) for a in itertools.product((-2, 0, 3), repeat=n)]
        arrays += [[rng.randrange(-10000, 10001) for _ in range(rng.randrange(80))] for _ in range(100)]
        for a in arrays:
            add((a,), [max(a[:i + 1]) for i in range(len(a))])

    elif task_id == "P022":
        pool = [None, True, False, 0, 1, -1, 42, -10 ** 60, 10 ** 60,
                0., 1., -2.5, float('nan'), float('inf'), '3', '', 'hello',
                [], [1], {}, {'x': 2}, (), (1,), {1, 2}, frozenset([3]),
                b'5', 2 + 0j, range(3), decimal.Decimal('2'), object()]
        arrays = [[], ['a', 3.14, 5], [1, 2, 3, 'abc', {}, []], pool,
                  [True, 1, False, 0], [2.0, '2', b'2', 2 + 0j]]
        arrays += [[v] for v in pool]
        arrays += [rng.choices(pool, k=rng.randrange(60)) for _ in range(100)]
        for a in arrays:
            add((a,), [v for v in a if isinstance(v, int)])

    elif task_id == "P023":
        strings = ['', 'abc', ' ', '  a  ', '\x00', '\n\r\t', 'é', 'e\u0301',
                   '你好', '🙂', '👩\u200d💻', 'a\x00b', '\ud800', 'x' * 20000]
        alphabet = 'abc XYZ09\x00\n\t你好é\u0301🙂'
        strings += [''.join(rng.choices(alphabet, k=rng.randrange(500))) for _ in range(150)]
        for s in strings:
            add((s,), len(s))

    elif task_id == "P032":
        polynomials = [[1, 2], [-6, 11, -6, 1], [0, 1], [0, -3], [17, -2],
                       [-1000000, 1], [1000000, 1], [1, 1e-8], [-1, -1e-8],
                       [1e-8, 1], [0, 0, 0, 1], [7, 0, 0, -2], [1, -2, 0, 0, 0, 1]]
        for roots in ((1, 1, 1), (-2, -2, -2), (-5, 2, 8),
                      (-3, -1, 0, 2, 5), (2, 2, 2, 2, 2)):
            c = [1]
            for root in roots:
                c = _multiply(c, [-root, 1])
            polynomials.append(c)
        for root in (-13, -3, -0.5, 0, 0.25, 2, 19):
            for degree in (1, 3, 5, 7):
                c = [-root, 1]
                for _ in range((degree - 1) // 2):
                    c = _multiply(c, [1, 0, 1])
                polynomials.append(c)
        for _ in range(70):
            n = rng.choice((2, 4, 6, 8))
            c = [rng.randint(-20, 20) for _ in range(n - 1)]
            c.append(rng.choice((-5, -2, -1, 1, 2, 5)))
            polynomials.append(c)
        for c in polynomials:
            add((c,), None)  # Validated as a root, never against one preferred root.
        for c in ([1, 2], [-6, 11, -6, 1], [-2, 0, 0, 1]):
            for scale in (1e-9, -1e-9, 1e9, -1e9):
                add(([x * scale for x in c],), None)

    elif task_id == "P039":
        values = []
        a, b = 0, 1
        while len(values) < 10:
            a, b = b, a + b
            if _prime(a):
                values.append(a)
        for n in list(range(1, 11)) + [3, 1, 7, 10]:
            add((n,), values[n - 1])

    elif task_id == "P052":
        arrays = [[], [1, 2, 4, 10], [1, 20, 4, 10], [-4, -3, -1], [0],
                  [2, 2], [-1.5, 2.5], [10 ** 60, -10 ** 60]]
        arrays += [[rng.randint(-50, 50) for _ in range(rng.randrange(30))] for _ in range(100)]
        for a in arrays:
            for t in (-3, 0, 2, 5, 10, 100):
                add((a, t), all(x < t for x in a))

    elif task_id == "P063":
        sequence = [0, 0, 1]
        for _ in range(248):
            sequence.append(sum(sequence[-3:]))
        for n in list(range(81)) + [100, 125, 150, 200, 250, 0, 2, 40]:
            add((n,), sequence[n])

    elif task_id == "P076":
        pairs = [(x, n) for n in range(-8, 9) for x in range(-32, 65)]
        for base in (-11, -3, -2, 2, 3, 5, 10, 17, 97):
            for exponent in (0, 1, 2, 3, 4, 7, 13, 31, 63):
                power = base ** exponent
                pairs.extend((power + offset, base) for offset in (-1, 0, 1))
        pairs += [(1, 10 ** 80), (10 ** 80, 10 ** 80), (0, 10 ** 80)]
        for x, n in pairs:
            add((x, n), _power(x, n))

    elif task_id == "P099":
        values = ['10', '15.3', '14.5', '-14.5', '0', '-0', '+0', '.5', '-.5',
                  '0.49999999999999999', '-0.49999999999999999',
                  '2.50000000000000001', '-2.50000000000000001',
                  '999999999999999999999999.5', '-999999999999999999999999.5',
                  '  +00012.5000  ', '1e3', '-2.5e1', '5e-1', '-5e-1', '17.']
        values += [str(k) + suffix for k in range(-30, 31)
                   for suffix in ('', '.0', '.1', '.49', '.5', '.50', '.51', '.9')]
        for _ in range(150):
            values.append(f'{rng.randrange(-1000000, 1000001)}.{rng.randrange(100000):05d}')
        for s in values:
            expected = int(decimal.Decimal(s).to_integral_value(rounding=decimal.ROUND_HALF_UP))
            add((s,), expected)

    elif task_id == "P102":
        pairs = [(x, y) for x in range(1, 25) for y in range(1, 25)]
        pairs += [(0.1, 0.9), (0.1, 2.), (1.1, 2.9), (2.1, 3.9), (3.9, 4.1),
                  (2.01, 2.99), (2.5, 2.4), (12, 15), (13, 12),
                  (10 ** 60, 10 ** 60 + 5), (10 ** 60 + 1, 10 ** 60 + 1)]
        pairs += [(rng.randint(1, 500) / 4, rng.randint(1, 500) / 4) for _ in range(120)]
        for x, y in pairs:
            candidate = (math.floor(y) // 2) * 2
            add((x, y), candidate if candidate >= x else -1)

    elif task_id == "P112":
        pairs = [('abcde', 'ae'), ('abcdef', 'b'), ('abcdedcba', 'ab'), ('', ''),
                 ('abc', ''), ('abc', 'abc'), ('a', ''), ('aaa', 'a'),
                 ('Aa', 'a'), ('a\x00a', '\x00'), ('🙂a🙂', 'a'), ('éxe\u0301', 'é')]
        for n in range(5):
            for s in itertools.product('ab', repeat=n):
                for c in ('', 'a', 'b', 'ab', 'aa', 'z'):
                    pairs.append((''.join(s), c))
        alphabet = 'aAbB09 !\n\x00é你🙂'
        pairs += [(''.join(rng.choices(alphabet, k=rng.randrange(70))),
                   ''.join(rng.choices(alphabet, k=rng.randrange(12)))) for _ in range(120)]
        for s, c in pairs:
            result = ''.join(ch for ch in s if ch not in c)
            add((s, c), (result, result == result[::-1]))

    elif task_id == "P123":
        starts = list(range(1, 151)) + [27, 97, 871, 6171, 77031, 837799,
                 2 ** 60, 2 ** 60 + 1, 2 ** 55 - 1]
        starts += [rng.randrange(1, 1000000) for _ in range(80)]
        for n in starts:
            odds = []
            current = n
            for _ in range(10000):
                if current % 2:
                    odds.append(current)
                if current == 1:
                    break
                current = 3 * current + 1 if current % 2 else current // 2
            else:
                raise ValueError('unverified Collatz case')
            add((n,), sorted(odds))

    elif task_id == "P124":
        days = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
        for month in range(0, 14):
            for day in range(0, 33):
                for year in ('1900', '2000', '2023'):
                    add((f'{month:02d}-{day:02d}-{year}',),
                        1 <= month <= 12 and 1 <= day <= days[month - 1])
        for year in ('0000', '0001', '0099', '9999'):
            add((f'02-29-{year}',), True)
        for bad in ('', ' ', '03-11-2000 ', ' 03-11-2000', '03-11-2000\n',
                    '3-11-2000', '03-1-2000', '3-1-2000', '03-11-20',
                    '03-11-02000', '03-11-', '-03-11-2000', '03--11-2000',
                    '03-11--2000', '03-11-abcd', 'aa-11-2000', '03-aa-2000',
                    '06/04/2020', '2020-06-04', '03.11.2000', '03 11 2000',
                    '03-11-2000-extra', '03-11-2000\x00', '０３-１１-２０００',
                    '03-11-٢٠٠٠', '+3-11-2000', '03-+1-2000', '03-11-+200'):
            add((bad,), False)

    elif task_id == "P126":
        arrays = [list(a) for n in range(7) for a in itertools.product(range(3), repeat=n)]
        arrays += [[5], [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4],
                   [10 ** 70, 10 ** 70], [0, 10 ** 70, 10 ** 70 + 1], list(range(400))]
        for _ in range(100):
            a = [rng.randrange(20) for _ in range(rng.randrange(40))]
            arrays.append(a)
            arrays.append(sorted(a))
        for a in arrays:
            add((a,), all(a[i] <= a[i + 1] for i in range(len(a) - 1))
                and all(a.count(x) <= 2 for x in set(a)))

    elif task_id == "P127":
        intervals = [(a, b) for a in range(-4, 5) for b in range(a, 5)]
        pairs = list(itertools.product(intervals, repeat=2))
        for length in (0, 1, 2, 3, 4, 5, 9, 25, 49, 97, 121, 997, 1024, 99991):
            pairs.extend([((0, length), (-10, length + 10)),
                          ((-length, 0), (-length, 0)),
                          ((10 ** 60, 10 ** 60 + length), (10 ** 60 - 1, 10 ** 60 + length + 1))])
        for _ in range(120):
            a, b = sorted(rng.sample(range(-10000, 10001), 2))
            c, d = sorted(rng.sample(range(-10000, 10001), 2))
            pairs.append(((a, b), (c, d)))
        for first, second in pairs:
            length = min(first[1], second[1]) - max(first[0], second[0])
            add((first, second), 'YES' if _prime(length) else 'NO')

    elif task_id == "P128":
        arrays = [list(a) for n in range(5) for a in itertools.product((-2, -1, 0, 1, 2), repeat=n)]
        arrays += [[1, 2, 2, -4], [0, 1], [10 ** 100, -10 ** 100],
                   [-10 ** 100, -10 ** 99, 3], [0, -10 ** 100], [-1] * 101]
        arrays += [[rng.randint(-1000, 1000) for _ in range(rng.randrange(60))] for _ in range(100)]
        for a in arrays:
            if not a:
                expected = None
            elif 0 in a:
                expected = 0
            else:
                expected = sum(abs(x) for x in a) * (-1 if sum(x < 0 for x in a) % 2 else 1)
            add((a,), expected)

    elif task_id == "P135":
        arrays = [list(a) for n in range(7) for a in itertools.permutations(range(n))]
        arrays += [[1, 2, 4, 3, 5], [1, 2, 3], [-3, -1, -2],
                   [10 ** 100, 0, -10 ** 100], list(range(400, 0, -1))]
        arrays += [rng.sample(range(-100000, 100001), rng.randrange(100)) for _ in range(100)]
        for a in arrays:
            add((a,), max((i for i in range(1, len(a)) if a[i] < a[i - 1]), default=-1))

    rng.shuffle(cases)
    return tuple(cases)


def _real(encoded):
    if not isinstance(encoded, list) or len(encoded) != 2 or not isinstance(encoded[1], str):
        raise ValueError('not a real result')
    if encoded[0] == 'int':
        result = float(int(encoded[1]))
    elif encoded[0] == 'float':
        result = float.fromhex(encoded[1])
    else:
        raise ValueError('not a real result')
    if not math.isfinite(result):
        raise ValueError('nonfinite result')
    return result


def _root_ok(coefficients, encoded):
    x = _real(encoded)
    # Decimal arithmetic avoids overflow and cancellation in the checking code.
    # The coefficient norm makes the test invariant under nonzero rescaling.
    with decimal.localcontext() as ctx:
        ctx.prec = 80
        dx = decimal.Decimal.from_float(x)
        ds = [decimal.Decimal(c) for c in coefficients]
        value = bound = decimal.Decimal(0)
        for coefficient in reversed(ds):
            value = value * dx + coefficient
            bound = bound * abs(dx) + abs(coefficient)
        scale = max(bound, sum(abs(c) for c in ds))
        return abs(value) <= decimal.Decimal('0.000001') * scale


def _matches(task_id, args, expected, encoded):
    if task_id == 'P032':
        return _root_ok(args[0], encoded)
    if task_id == 'P002':
        result = _real(encoded)
        return 0 <= result < 1 and math.isclose(result, expected, rel_tol=1e-10, abs_tol=1e-12)
    # JSON bool equals int in Python: validate tags and bool payloads explicitly.
    # Normal results come from pack_result; this also rejects forged primitives.
    return json.dumps(encoded, ensure_ascii=True, separators=(',', ':')) == json.dumps(
        _pack(expected), ensure_ascii=True, separators=(',', ':'))


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; source is always executed in a bounded subprocess."""
    process = None
    try:
        if type(task_id) is not str or task_id not in _FUNCTIONS or type(code) is not str:
            return 'FAIL'
        if len(code) > 1024 * 1024:
            return 'FAIL'
        cases = _cases(task_id)
        request = json.dumps({'code': code, 'function': _FUNCTIONS[task_id],
                              'cases': [_pack(args) for args, _ in cases]},
                             ensure_ascii=True, separators=(',', ':')).encode('ascii')
        environment = os.environ.copy()
        for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                     'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
            environment[name] = '1'
        environment['PYTHONHASHSEED'] = '0'
        with tempfile.TemporaryDirectory(prefix='function-grader-') as directory:
            with tempfile.TemporaryFile(dir=directory) as output:
                try:
                    process = subprocess.Popen(
                        [sys.executable, '-I', '-c', _WORKER, str(output.fileno())],
                        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        cwd=directory, env=environment, pass_fds=(output.fileno(),), start_new_session=True)
                    process.communicate(request, timeout=_WALL_SECONDS)
                finally:
                    if process is not None:
                        # Kill descendants as well, including after a normal worker exit.
                        try:
                            os.killpg(process.pid, signal.SIGKILL)
                        except OSError:
                            pass
                        process.wait(timeout=1)
                if process.returncode != 0:
                    return 'FAIL'
                output.seek(0)
                raw = output.read(_MAX_RESULT_BYTES + 1)
        if len(raw) > _MAX_RESULT_BYTES:
            return 'FAIL'
        lines = raw.splitlines()
        if len(lines) != len(cases):
            return 'FAIL'
        for ((args, expected), line) in zip(cases, lines):
            if not _matches(task_id, args, expected, json.loads(line)):
                return 'FAIL'
        return 'PASS'
    except BaseException:
        # Includes syntax/runtime errors, resource exhaustion, malformed output,
        # timeout, unknown ids, subprocess failures, and API misuse.
        return 'FAIL'
