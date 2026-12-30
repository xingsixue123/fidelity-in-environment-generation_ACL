"""Deterministic, subprocess-based grading for the twenty supplied tasks.

Only verify() is public. No submission is executed or imported in this process.
The module has no third-party dependencies and needs no external data files.
"""

import collections
import decimal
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


_FUNCTIONS = {
    "P000": "has_close_elements",
    "P002": "truncate_number",
    "P006": "parse_nested_parens",
    "P009": "rolling_max",
    "P022": "filter_integers",
    "P023": "strlen",
    "P032": "find_zero",
    "P039": "prime_fib",
    "P052": "below_threshold",
    "P063": "fibfib",
    "P076": "is_simple_power",
    "P099": "closest_integer",
    "P102": "choose_num",
    "P112": "reverse_delete",
    "P123": "get_odd_collatz",
    "P124": "valid_date",
    "P126": "is_sorted",
    "P127": "intersection",
    "P128": "prod_signs",
    "P135": "can_arrange",
}

_WALL_SECONDS = 10
_MAX_CODE_BYTES = 1_000_000
_MAX_RESULT_BYTES = 8_000_000

# The child receives inputs, but never expected answers or comparison logic.
# Output has its own file descriptor, so candidate printing cannot corrupt it.
_WORKER = r'''
import decimal
import json
import math
import numbers
import os
import resource
import sys
import types

resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
resource.setrlimit(resource.RLIMIT_AS, (1536 * 1024**2, 1536 * 1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024**2, 16 * 1024**2))
resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

def unpack(obj):
    kind = obj[0]
    if kind == 'none':
        return None
    value = obj[1]
    if kind in ('bool', 'int', 'float', 'str'):
        return value
    if kind == 'list':
        return [unpack(x) for x in value]
    if kind == 'tuple':
        return tuple(unpack(x) for x in value)
    if kind == 'set':
        return set(unpack(x) for x in value)
    if kind == 'frozenset':
        return frozenset(unpack(x) for x in value)
    if kind == 'dict':
        return {unpack(k): unpack(v) for k, v in value}
    if kind == 'bytes':
        return bytes.fromhex(value)
    if kind == 'complex':
        return complex(*value)
    raise ValueError('unsupported input')

def pack(value, budget, depth=0):
    budget[0] -= 1
    if budget[0] < 0 or depth > 32:
        raise ValueError('oversized result')
    if value is None:
        return ['none']
    if isinstance(value, bool):
        return ['bool', bool(value)]
    if isinstance(value, numbers.Integral):
        return ['int', int(value)]
    if isinstance(value, (numbers.Real, decimal.Decimal)):
        value = float(value)
        if not math.isfinite(value):
            raise ValueError('nonfinite result')
        return ['float', value]
    # numpy.bool_ is not registered as a numbers.Integral.
    if type(value).__module__.split('.')[0] == 'numpy' and getattr(value, 'shape', None) == ():
        return pack(value.item(), budget, depth + 1)
    if isinstance(value, str):
        if len(value) > 1_000_000:
            raise ValueError('oversized string')
        return ['str', str(value)]
    if isinstance(value, (list, tuple)):
        if len(value) > 100_000:
            raise ValueError('oversized sequence')
        kind = 'list' if isinstance(value, list) else 'tuple'
        return [kind, [pack(x, budget, depth + 1) for x in value]]
    raise ValueError('unsupported result type')

try:
    # Open before executing the submission; stdout and stderr are /dev/null.
    result_file = os.fdopen(int(sys.argv[1]), 'wb', buffering=0)
    request = json.load(sys.stdin)
    cases = [unpack(case) for case in request['cases']]
    source = request['code']
    function_name = request['function']
    del request
    module = types.ModuleType('__submission__')
    module.__file__ = '<submission>'
    sys.modules[module.__name__] = module
    namespace = module.__dict__
    exec(compile(source, '<submission>', 'exec'), namespace, namespace)
    function = namespace.get(function_name)
    if not callable(function):
        raise ValueError('missing function')
    results = []
    for args in cases:
        results.append(pack(function(*args), [100_000]))
    payload = json.dumps(results, ensure_ascii=True, allow_nan=False,
                         separators=(',', ':')).encode('ascii')
    if len(payload) > 8_000_000:
        raise ValueError('oversized response')
    result_file.write(payload)
    result_file.close()
except BaseException:
    os._exit(1)
'''


def _encode(value):
    """JSON transport with types preserved, including heterogeneous inputs."""
    if value is None:
        return ["none"]
    kind = type(value)
    if kind in (bool, int, float, str):
        return [kind.__name__, value]
    if kind in (list, tuple, set, frozenset):
        # Sets occur only as filter_integers inputs, where iteration order is immaterial.
        return [kind.__name__, [_encode(x) for x in value]]
    if kind is dict:
        return ["dict", [[_encode(k), _encode(v)] for k, v in value.items()]]
    if kind is bytes:
        return ["bytes", value.hex()]
    if kind is complex:
        return ["complex", [value.real, value.imag]]
    raise TypeError("unsupported trusted test data")


def _prime(n):
    return n >= 2 and all(n % d for d in range(2, math.isqrt(n) + 1))


def _expected(task, args):
    if task == "P000":
        numbers, threshold = args
        ordered = sorted(numbers)
        return any(b - a < threshold for a, b in zip(ordered, ordered[1:]))
    if task == "P002":
        return args[0] - math.floor(args[0])
    if task == "P006":
        return [max(itertools.accumulate(1 if c == "(" else -1 for c in group))
                for group in args[0].split()]
    if task == "P009":
        return list(itertools.accumulate(args[0], max))
    if task == "P022":
        return [x for x in args[0] if type(x) is int]
    if task == "P023":
        return len(args[0])
    if task == "P032":
        return None  # Property checked against the original coefficients.
    if task == "P039":
        a, b, found = 0, 1, []
        while len(found) < args[0]:
            a, b = b, a + b
            if _prime(a):
                found.append(a)
        return found[-1]
    if task == "P052":
        return not any(x >= args[1] for x in args[0])
    if task == "P063":
        sequence = [0, 0, 1]
        for _ in range(3, args[0] + 1):
            sequence.append(sum(sequence[-3:]))
        return sequence[args[0]]
    if task == "P076":
        x, n = args
        if n == 1:
            return x == 1
        while x > 1 and x % n == 0:
            x //= n
        return x == 1
    if task == "P099":
        return int(decimal.Decimal(args[0]).to_integral_value(rounding=decimal.ROUND_HALF_UP))
    if task == "P102":
        x, y = args
        candidate = y - y % 2
        return candidate if candidate >= x else -1
    if task == "P112":
        s, c = args
        remaining = s.translate(dict.fromkeys(map(ord, c)))
        return remaining, remaining == remaining[::-1]
    if task == "P123":
        n, = args
        odds = []
        for _ in range(10_000):
            if n % 2:
                odds.append(n)
            if n == 1:
                return sorted(odds)
            n = 3 * n + 1 if n % 2 else n // 2
        raise ValueError("test trajectory failed to terminate")
    if task == "P124":
        date, = args
        if re.fullmatch(r"[0-9]{2}-[0-9]{2}-[0-9]{4}", date) is None:
            return False
        month, day, _ = map(int, date.split("-"))
        limits = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
        return 1 <= month <= 12 and 1 <= day <= limits[month - 1]
    if task == "P126":
        values, = args
        return values == sorted(values) and max(collections.Counter(values).values(), default=0) <= 2
    if task == "P127":
        first, second = args
        length = min(first[1], second[1]) - max(first[0], second[0])
        return "YES" if _prime(length) else "NO"
    if task == "P128":
        values, = args
        if not values:
            return None
        return sum(map(abs, values)) * math.prod((x > 0) - (x < 0) for x in values)
    if task == "P135":
        values, = args
        return max((i for i in range(1, len(values)) if values[i] < values[i - 1]), default=-1)
    raise ValueError("unknown task")


def _balanced_words(pairs):
    def visit(prefix, opened, closed):
        if closed == pairs:
            yield prefix
        if opened < pairs:
            yield from visit(prefix + "(", opened + 1, closed)
        if closed < opened:
            yield from visit(prefix + ")", opened, closed + 1)
    return list(visit("", 0, 0))


def _multiply(a, b):
    result = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            result[i + j] += x * y
    return result


def _inputs(task):
    rng = random.Random(0xC0D3_2026 + int(task[1:]))
    cases = []

    def add(*args):
        cases.append(args)

    if task == "P000":
        add([1.0, 2.0, 3.0], 0.5)
        add([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3)
        for size in range(5):
            for values in itertools.product((-1.0, 0.0, 1.0), repeat=size):
                for threshold in (-1.0, 0.0, 1.0, 1.5):
                    add(list(values), threshold)
        for distance in (2.0**-30, 0.125, 1.0, 1024.0):
            for threshold in (math.nextafter(distance, 0), distance,
                              math.nextafter(distance, math.inf)):
                add([distance, -9.0 * distance, 0.0], threshold)
        add([-0.0, 0.0], 0.0)
        add([-0.0, 0.0], 1e-200)
        for _ in range(180):
            values = [rng.randint(-10_000, 10_000) / 32 for _ in range(rng.randrange(65))]
            threshold = rng.choice([0.0, 0.03125, 1.0, 8.0, 50.0])
            add(values, threshold)
        add([float(i * 4) for i in range(600)][::-1], 0.5)
    elif task == "P002":
        for number in (3.5, 1.0, 2.0, 10.125, 999.999, 0.25, 0.999999999,
                       1e-12, 1e-100, 1e-300, 2.0**-1074, float(2**52),
                       math.nextafter(float(2**52), 0), 123456789.0625):
            add(number)
        for integer in (1, 2, 3, 10, 1024, 2**30):
            for number in (math.nextafter(float(integer), 0), float(integer),
                           math.nextafter(float(integer), math.inf)):
                add(number)
        for _ in range(240):
            number = rng.randrange(1, 2**30) / 2**rng.randrange(0, 35)
            add(number)
    elif task == "P006":
        for text in ("", " ", "    ", "()", "(()()) ((())) () ((())()())",
                     "()()()", " (())   ()  (()(())) ", "(" * 200 + ")" * 200):
            add(text)
        words = []
        for pairs in range(1, 6):
            words.extend(_balanced_words(pairs))
        for word in words:
            add(word)
        for _ in range(200):
            groups = rng.choices(words, k=rng.randint(1, 12))
            add(" " * rng.randrange(3) + (" " * rng.randint(1, 4)).join(groups)
                + " " * rng.randrange(3))
    elif task == "P009":
        for size in range(6):
            for values in itertools.product((-2, 0, 3), repeat=size):
                add(list(values))
        for values in ([1, 2, 3, 2, 3, 4, 2], [-10**50, -10**40, -10**60],
                       [10**50, 10**50 - 1, 10**50 + 1], list(range(800, -1, -1)),
                       list(range(-400, 401))):
            add(values)
        for _ in range(150):
            add([rng.randint(-10000, 10000) for _ in range(rng.randrange(100))])
    elif task == "P022":
        pool = [None, True, False, 0, 1, -1, 42, -2**80, 2**100, 0.0, 1.0, -2.5,
                3.14, "", "12", "-7", "abc", b"12", complex(3, 0), complex(0, 2),
                [], [1], [1, [2]], {}, {1: 2}, {"a": 5}, (), (1, 2), set(),
                {1, 2}, frozenset((3, 4))]
        add([])
        add(["a", 3.14, 5])
        add([1, 2, 3, "abc", {}, []])
        add(pool)
        add(pool[::-1])
        add([4, 4, -3, -3, 0, 0])
        add([True, False])
        for value in pool:
            add([value])
        for _ in range(180):
            add(rng.choices(pool, k=rng.randrange(100)))
    elif task == "P023":
        for value in ("", "abc", " ", " a ", "\n\t\r", "\x00a\x00", "é", "e\u0301",
                      "你好世界", "😀", "👩\u200d💻", "🇺🇸", "\ud800x\udfff",
                      "a" * 20_000, "🙂\n" * 5000):
            add(value)
        alphabet = "abc XYZ0123\n\t\x00éß中🙂\u0301\u200d"
        for _ in range(160):
            add("".join(rng.choices(alphabet, k=rng.randrange(500))))
    elif task == "P032":
        for coefficients in ([1, 2], [-6, 11, -6, 1], [0, 1], [7, -1],
                             [-1000, 1], [1000, 1], [1, 1024], [1, -1024],
                             [0, 0, 0, 1], [8, 0, 0, 1], [-8, 0, 0, 1],
                             [1, 1, 0, 1], [-1, 1, 0, 1], [1, 0, 0, 0, 0, 1],
                             [0, 2, -3, 1], [-1, 3, -3, 1], [1, 3, 3, 1]):
            add(list(coefficients))
        for root in (-20, -3.5, -0.25, 0, 0.125, 2, 17):
            for degree in (3, 5, 7):
                polynomial = [-root, 1]
                for _ in range((degree - 1) // 2):
                    # Quadratics with no real zeros leave the chosen real root unique.
                    polynomial = _multiply(polynomial, [rng.randint(1, 4), 0, 1])
                add(polynomial)
        for roots in ((-4, -1, 3), (2, 2, 2), (-2, -2, 3), (-5, -1, 0, 2, 7)):
            polynomial = [1]
            for root in roots:
                polynomial = _multiply(polynomial, [-root, 1])
            add(polynomial)
        for degree in (1, 3, 5, 7, 9):
            for _ in range(10):
                coefficients = [rng.randint(-8, 8) for _ in range(degree + 1)]
                coefficients[-1] = rng.choice((-5, -2, -1, 1, 2, 5))
                add(coefficients)
        for scale in (1e-7, 1e7, -0.125):
            for coefficients in ([3, 2], [-6, 11, -6, 1], [5, 1, 0, 1]):
                add([scale * x for x in coefficients])
    elif task == "P039":
        for n in (1, 2, 3, 4, 5, 6, 7, 8, 9, 5, 1, 8, 2):
            add(n)
    elif task == "P052":
        for size in range(5):
            for values in itertools.product((-1, 0, 2), repeat=size):
                for threshold in (-1, 0, 2, 3):
                    add(list(values), threshold)
        add([1, 2, 4, 10], 100)
        add([1, 20, 4, 10], 5)
        add([1, 5, 2], 5)
        add([-2.5, -0.125], 0)
        add([10**50 - 1], 10**50)
        add([10**50], 10**50)
        for _ in range(180):
            add([rng.randint(-1000, 1000) / 8 for _ in range(rng.randrange(70))],
                rng.randint(-130, 130))
    elif task == "P063":
        for n in list(range(61)) + [75, 100, 150, 200, 0, 2, 5, 1, 30, 8]:
            add(n)
    elif task == "P076":
        for n in range(1, 13):
            for x in range(1, 91):
                add(x, n)
        for n in (2, 3, 4, 5, 7, 10, 13, 16, 31, 10**12):
            for exponent in (0, 1, 2, 3, 5, 8, 12, 20):
                value = n**exponent
                for x in (value - 1, value, value + 1):
                    if x > 0:
                        add(x, n)
        for x in (2**53 - 1, 2**53, 2**53 + 1, 2**70 - 1, 2**70, 2**70 + 1):
            add(x, 2)
        add(10**80, 1)
    elif task == "P099":
        for value in ("10", "15.3", "14.5", "-14.5", "0", "-0", "+0.0", "0.5",
                      "-0.5", "2.5", "-2.5", ".5", "-.5", "1.", "0014.5000",
                      "-0014.5000", "  +15.5  ", "15e-1", "-25E-1", "1e3",
                      "-1e-6", "999999.499999", "999999.500001", "-999999.499999",
                      "-999999.500001", "123456789.5", "-123456789.5"):
            add(value)
        for integer in range(-40, 41):
            for fractional in ("000", "001", "100", "490", "499", "500", "501", "510", "999"):
                add(f"{integer}.{fractional}")
        for _ in range(180):
            sign = rng.choice(("", "-", "+"))
            add(f"{sign}{rng.randrange(1_000_000)}.{rng.randrange(10000):04d}")
    elif task == "P102":
        for x in range(1, 26):
            for y in range(1, 26):
                add(x, y)
        add(12, 15)
        add(13, 12)
        for _ in range(160):
            x = rng.randint(1, 100_000)
            add(x, max(1, x + rng.randint(-100, 2000)))
        for x in (10**15, 10**15 + 1):
            for delta in (-2, -1, 0, 1, 2, 19):
                add(x, x + delta)
    elif task == "P112":
        for size in range(5):
            for chars in itertools.product("ab", repeat=size):
                for deletion in ("", "a", "b", "ab", "aa", "ba", "z"):
                    add("".join(chars), deletion)
        for s, c in (("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
                     ("aAa", "A"), ("a.b[c]*a", ".[*"), ("abba", "ab"),
                     ("🙂a🙂", "a"), ("e\u0301e", "\u0301"), ("a\x00b\x00a", "b"),
                     ("a b a", " "), ("ab" * 1500, "b")):
            add(s, c)
        alphabet = "abcABC 01.*[]é🙂\u0301\x00"
        for _ in range(180):
            add("".join(rng.choices(alphabet, k=rng.randrange(200))),
                "".join(rng.choices(alphabet, k=rng.randrange(12))))
    elif task == "P123":
        for n in list(range(1, 151)) + [871, 6171, 837799, 2**54 + 1, 2**60 - 1]:
            add(n)
        for exponent in range(1, 41):
            add(2**exponent)
        for _ in range(120):
            add(rng.randint(1, 1_000_000))
    elif task == "P124":
        for year in (1900, 2000, 2021):
            for month in range(14):
                for day in range(33):
                    add(f"{month:02d}-{day:02d}-{year:04d}")
        for value in ("", " ", "03-11-2000", "15-01-2012", "04-0-2040",
                      "06-04-2020", "06/04/2020", "04-30-2020", "02-29-1900",
                      "01-01-0000", "12-31-9999", "1-01-2020", "01-1-2020",
                      "1-1-2020", "001-01-2020", "01-001-2020", "01-01-20",
                      "01-01-020", "01-01-02020", "2020-01-01", "01.01.2020",
                      "01_01_2020", "01--01-2020", "-01-01-2020", "01-01--2020",
                      "aa-01-2020", "01-aa-2020", "01-01-abcd", "01-01-20a0",
                      "01-01-+020", "+1-01-2020", "01-+1-2020", "01-01-2020\n",
                      " 01-01-2020", "01-01-2020 ", "01-01-2020-extra", "\x00",
                      "01-01-2020\x00", "日期", "--", "01-01-", "02-29-0000"):
            add(value)
    elif task == "P126":
        for size in range(6):
            for values in itertools.product((0, 1, 2, 3), repeat=size):
                add(list(values))
        for values in ([5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5],
                       [1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6, 7],
                       [1, 3, 2, 4, 5, 6, 7],
                       [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4],
                       [10**30, 10**30, 10**30 + 1], [0, 0, 0],
                       [i // 2 for i in range(1000)]):
            add(values)
        for _ in range(150):
            values = [rng.randrange(30) for _ in range(rng.randrange(70))]
            if rng.random() < 0.65:
                values.sort()
            add(values)
        for _ in range(80):
            unique = sorted(rng.sample(range(10000), rng.randrange(1, 35)))
            add([x for x in unique for _ in range(rng.choice((1, 2)))])
    elif task == "P127":
        add((1, 2), (2, 3))
        add((-1, 1), (0, 4))
        add((-3, -1), (-5, 5))
        intervals = [(a, b) for a in range(-3, 4) for b in range(a, 4)]
        for first in intervals:
            for second in intervals:
                add(first, second)
        for length in (0, 1, 2, 3, 4, 5, 9, 25, 49, 121, 169, 289, 997, 1024, 104729):
            for start in (-10000, 0, 10**20):
                add((start, start + length), (start - 10, start + length + 10))
                add((start - 10, start + length + 10), (start, start + length))
        for _ in range(200):
            a, b = sorted(rng.sample(range(-10000, 10001), 2))
            c, d = sorted(rng.sample(range(-10000, 10001), 2))
            add((a, b), (c, d))
    elif task == "P128":
        for size in range(5):
            for values in itertools.product((-2, -1, 0, 1, 2), repeat=size):
                add(list(values))
        for values in ([1, 2, 2, -4], [0, 1], [], [-10**100, 10**100 + 1],
                       [-1] * 101, [-1] * 100, [2**100, 0, -2**100]):
            add(values)
        for _ in range(180):
            add([rng.randint(-100000, 100000) for _ in range(rng.randrange(100))])
    elif task == "P135":
        for size in range(6):
            for values in itertools.permutations((-2, 0, 3, 7, 11), size):
                add(list(values))
        for values in ([1, 2, 4, 3, 5], [1, 2, 3], [5, 1, 2, 3, 4],
                       [10, 1, 3, 2, 5], [-0.25, -0.5, 0.125],
                       [10**30, 10**30 + 2, 10**30 + 1],
                       list(range(1000)), list(range(1000, 0, -1))):
            add(values)
        for _ in range(200):
            values = rng.sample(range(-10000, 10000), rng.randrange(100))
            if rng.random() < 0.25:
                values.sort()
            add(values)
    else:
        raise ValueError("unknown task")
    # Repeat early cases after the varied cases to expose accidental retained state.
    cases.extend(cases[:3])
    return tuple(cases)


@functools.lru_cache(maxsize=20)
def _suite(task):
    cases = _inputs(task)
    return cases, tuple(_expected(task, args) for args in cases)


def _root_matches(actual, coefficients):
    if not isinstance(actual, list) or len(actual) != 2 or actual[0] not in ("int", "float"):
        return False
    x = float(actual[1])
    if not math.isfinite(x):
        return False
    # Normalize the coefficients so changing polynomial units cannot change its verdict.
    scale = max(abs(c) for c in coefficients)
    polynomial, magnitude = 0.0, 0.0
    for coefficient in reversed(coefficients):
        c = coefficient / scale
        polynomial = polynomial * x + c
        magnitude = magnitude * abs(x) + abs(c)
    if not math.isfinite(polynomial) or not math.isfinite(magnitude):
        return False
    return abs(polynomial) <= 1e-6 * max(1.0, magnitude)


def _grade(task, results, cases, expected):
    if not isinstance(results, list) or len(results) != len(cases):
        return False
    if task == "P022":
        exact = all(actual == _encode(wanted) for actual, wanted in zip(results, expected))
        subclasses = all(actual == _encode([v for v in args[0] if isinstance(v, int)])
                         for actual, args in zip(results, cases))
        return exact or subclasses
    for actual, args, wanted in zip(results, cases, expected):
        if task == "P032":
            if not _root_matches(actual, args[0]):
                return False
        elif task == "P002":
            if not isinstance(actual, list) or len(actual) != 2 or actual[0] not in ("int", "float"):
                return False
            value = float(actual[1])
            if not (0 <= value < 1 and math.isfinite(value)
                    and math.isclose(value, wanted, rel_tol=1e-10, abs_tol=1e-12)):
                return False
        elif actual != _encode(wanted):
            return False
    return True


def _kill_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL. Candidate code always runs in a fresh subprocess."""
    process = None
    try:
        if type(task_id) is not str or task_id not in _FUNCTIONS or type(code) is not str:
            return "FAIL"
        if len(code) > _MAX_CODE_BYTES or len(code.encode("utf-8")) > _MAX_CODE_BYTES:
            return "FAIL"
        cases, expected = _suite(task_id)
        request = json.dumps({"code": code, "function": _FUNCTIONS[task_id],
                              "cases": [_encode(args) for args in cases]},
                             ensure_ascii=True, allow_nan=False,
                             separators=(",", ":")).encode("ascii")
        environment = os.environ.copy()
        environment.update({"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                            "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"})
        with tempfile.TemporaryDirectory(prefix="function-grader-") as directory, \
                tempfile.TemporaryFile(dir=directory) as response:
            process = subprocess.Popen(
                [sys.executable, "-I", "-c", _WORKER, str(response.fileno())],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                cwd=directory, env=environment, start_new_session=True,
                pass_fds=(response.fileno(),),
            )
            try:
                process.communicate(input=request, timeout=_WALL_SECONDS)
            except subprocess.TimeoutExpired:
                _kill_group(process)
                process.communicate(timeout=1)
                return "FAIL"
            finally:
                # Also clean up any descendants retaining the child's process group.
                _kill_group(process)
            if process.returncode != 0:
                return "FAIL"
            response.seek(0)
            payload = response.read(_MAX_RESULT_BYTES + 1)
            if len(payload) > _MAX_RESULT_BYTES:
                return "FAIL"
            results = json.loads(payload)
            return "PASS" if _grade(task_id, results, cases, expected) else "FAIL"
    except BaseException:
        # Syntax/runtime errors, malformed results, resource failures, and invalid
        # API arguments all become verdicts; none escape to the caller.
        return "FAIL"
    finally:
        if process is not None:
            try:
                _kill_group(process)
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=1)
            except BaseException:
                pass
