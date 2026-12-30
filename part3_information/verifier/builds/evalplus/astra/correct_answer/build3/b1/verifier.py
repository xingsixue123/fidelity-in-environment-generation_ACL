"""Deterministic, subprocess-based grader for the supplied function tasks.

Only verify(task_id, code) is public.  No submitted code runs in this process.
See DECISIONS.md for domains, comparisons, coverage, and resource limits.
"""

import decimal
import itertools
import json
import math
import os
import random
import signal
import stat
import subprocess
import sys
import tempfile


_NAMES = {
    "P000": "has_close_elements", "P002": "truncate_number",
    "P006": "parse_nested_parens", "P009": "rolling_max",
    "P022": "filter_integers", "P023": "strlen", "P032": "find_zero",
    "P039": "prime_fib", "P052": "below_threshold", "P063": "fibfib",
    "P076": "is_simple_power", "P099": "closest_integer",
    "P102": "choose_num", "P112": "reverse_delete", "P123": "get_odd_collatz",
    "P124": "valid_date", "P126": "is_sorted", "P127": "intersection",
    "P128": "prod_signs", "P135": "can_arrange",
}
_TIMEOUT = 12.0
_MAX_RESULT = 16 * 1024 * 1024


def _pack(value):
    """Encode input values without pickle, preserving Python container types."""
    t = type(value)
    if value is None:
        return ["none"]
    if t is bool:
        return ["bool", value]
    if t is int:
        return ["int", str(value)]
    if t is float:
        return ["float", repr(value)]
    if t is str:
        return ["str", value]
    if t is complex:
        return ["complex", repr(value.real), repr(value.imag)]
    if t is bytes:
        return ["bytes", value.hex()]
    if t in (list, tuple, set, frozenset):
        return [t.__name__, [_pack(x) for x in value]]
    if t is dict:
        return ["dict", [[_pack(k), _pack(v)] for k, v in value.items()]]
    raise TypeError("Unsupported test data")


def _prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    return all(n % d for d in range(3, math.isqrt(n) + 1, 2))


def _expected(task, args):
    if task == "P000":
        xs, threshold = args
        return any(abs(a - b) < threshold for a, b in itertools.combinations(xs, 2))
    if task == "P002":
        return args[0] - math.floor(args[0])
    if task == "P006":
        result = []
        for group in args[0].split():
            levels = list(itertools.accumulate(1 if c == "(" else -1 for c in group))
            result.append(max(levels))
        return result
    if task == "P009":
        return [max(args[0][:i]) for i in range(1, len(args[0]) + 1)]
    if task == "P022":
        return [x for x in args[0] if type(x) is int]
    if task == "P023":
        return len(args[0])
    if task == "P032":
        return None  # A property check, not a particular selected root.
    if task == "P039":
        remaining, a, b = args[0], 0, 1
        while remaining:
            a, b = b, a + b
            if _prime(a):
                remaining -= 1
        return a
    if task == "P052":
        xs, threshold = args
        return not any(x >= threshold for x in xs)
    if task == "P063":
        seq = [0, 0, 1]
        for _ in range(3, args[0] + 1):
            seq.append(sum(seq[-3:]))
        return seq[args[0]]
    if task == "P076":
        x, base = args
        if base == 1:
            return x == 1
        while x > 1 and x % base == 0:
            x //= base
        return x == 1
    if task == "P099":
        return int(decimal.Decimal(args[0]).to_integral_value(rounding=decimal.ROUND_HALF_UP))
    if task == "P102":
        x, y = args
        even = y - y % 2
        return even if even >= x else -1
    if task == "P112":
        s, chars = args
        result = "".join(ch for ch in s if ch not in set(chars))
        return result, all(result[i] == result[-1-i] for i in range(len(result) // 2))
    if task == "P123":
        n = args[0]
        odds = []
        while True:
            if n % 2:
                odds.append(n)
            if n == 1:
                return sorted(odds)
            n = n // 2 if n % 2 == 0 else 3 * n + 1
    if task == "P124":
        date = args[0]
        if (len(date) != 10 or date[2] != "-" or date[5] != "-"
                or any(c not in "0123456789" for c in date[:2] + date[3:5] + date[6:])):
            return False
        month, day = int(date[:2]), int(date[3:5])
        days = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
        return 1 <= month <= 12 and 1 <= day <= days[month - 1]
    if task == "P126":
        xs = args[0]
        return xs == sorted(xs) and all(len(list(g)) <= 2 for _, g in itertools.groupby(xs))
    if task == "P127":
        (a, b), (c, d) = args
        return "YES" if _prime(min(b, d) - max(a, c)) else "NO"
    if task == "P128":
        xs = args[0]
        if not xs:
            return None
        if 0 in xs:
            return 0
        return (-1) ** sum(x < 0 for x in xs) * sum(map(abs, xs))
    if task == "P135":
        xs = args[0]
        return max((i for i in range(1, len(xs)) if xs[i] < xs[i - 1]), default=-1)
    raise ValueError("Unknown task")


def _multiply(a, b):
    result = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            result[i + j] += x * y
    return result


def _suite(task):
    """Fresh independent argument objects are decoded for every child call."""
    rng = random.Random(0x5EED_2026 + int(task[1:]))
    inputs = []

    def add(*args):
        inputs.append(args)

    if task == "P000":
        add([1.0, 2.0, 3.0], 0.5)
        add([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3)
        for n in range(5):
            for xs in itertools.product((-2.0, 0.0, 2.0), repeat=n):
                for t in (-1.0, 0.0, 0.5, 2.0, math.nextafter(2.0, math.inf), 5.0):
                    add(list(xs), t)
        for gap in (2.0**-30, 0.1, 0.5, 1.0, 10.0, 2.0**30):
            for t in (math.nextafter(gap, 0.0), gap, math.nextafter(gap, math.inf)):
                add([0.0, gap], t)
        for _ in range(160):
            xs = [rng.randint(-4000, 4000) / 16 for _ in range(rng.randrange(35))]
            add(xs, rng.choice([0.0, 0.125, 1.0, 25.0, 200.0]))
        add([100.0, -10.0, 42.0, 100.25], 0.3)
    elif task == "P002":
        for x in (3.5, 1.0, 5.0, 0.125, 0.9, 0.001, 1234.56789,
                  2.0**-30, 2.0**-1022, 2.0**40 + 0.375, 2.0**52):
            add(x)
        for i in (1.0, 2.0, 3.0, 10.0, 1024.0, 1e6):
            add(math.nextafter(i, 0.0))
            add(math.nextafter(i, math.inf))
        for _ in range(220):
            add(rng.randint(0, 10**6) + rng.randrange(1, 100000) / 100000)
    elif task == "P006":
        for s in ("", " ", "   ", "()", "()()", "(())", "(()()) ((())) () ((())()())",
                  "  ()   ((()))  ", "(" * 80 + ")" * 80, "()" * 300):
            add(s)
        balanced = [""]
        by_size = [[""]]
        for n in range(1, 7):
            row = ["(" + left + ")" + right for k in range(n)
                   for left in by_size[k] for right in by_size[n - 1 - k]]
            by_size.append(row)
            balanced.extend(row)
        for s in balanced[1:]:
            add(s)
        for _ in range(140):
            groups = [rng.choice(balanced[1:]) for _ in range(rng.randint(1, 15))]
            add(" " * rng.randrange(3) + (" " * rng.randint(1, 4)).join(groups) + " " * rng.randrange(3))
    elif task == "P009":
        for xs in ([], [0], [-5], [-4, -8, -1, -9], [1, 2, 3, 2, 3, 4, 2],
                   [9, 8, 7, 6], [0, 0, 0], [2**100, -2**120, 2**130]):
            add(xs)
        for n in range(5):
            for xs in itertools.product((-3, 0, 4), repeat=n):
                add(list(xs))
        for _ in range(170):
            add([rng.randint(-10000, 10000) for _ in range(rng.randrange(70))])
        add(list(range(-150, 150)))
    elif task == "P022":
        pool = [None, True, False, 0, 1, -1, 2**100, -2**90, 3.0, -2.5,
                float("inf"), float("nan"), "1", "", "abc", [], [1], {}, {"x": 2},
                (1,), {1, 2}, frozenset({3}), 2+0j, b"123"]
        add([])
        add(["a", 3.14, 5])
        add([1, 2, 3, "abc", {}, []])
        add([True, False, 1, 0, 1.0, 0.0])
        for x in pool:
            add([x])
        add(pool)
        for _ in range(180):
            add([rng.choice(pool) for _ in range(rng.randrange(60))])
    elif task == "P023":
        for s in ("", "abc", " ", "\x00", "a\x00b", "a\nb\t\r", "é", "e\u0301",
                  "你好", "🐍🚀", "👨\u200d👩\u200d👧", "\ud800", "\udfff", "x" * 20000):
            add(s)
        alphabet = "abc XYZ09\t\n\x00é中🐍\u0301\u200d"
        for _ in range(160):
            add("".join(rng.choices(alphabet, k=rng.randrange(300))))
    elif task == "P032":
        for xs in ([1, 2], [-6, 11, -6, 1], [0, 1], [7, 1], [-7, 1], [5, -2],
                   [1024, 1], [-1024, 1], [1, 0, 0, 1], [1, 0, 0, -1],
                   [-2, 0, 0, 1], [0, -4, 0, 1], [1, 1, 1, 1], [-1, 3, -3, 1],
                   [8, 12, 6, 1], [-1, 0, 0, 0, 0, 1], [0.125, 0.5]):
            add(list(xs))
        for degree in (1, 3, 5, 7):
            for _ in range(20):
                xs = [rng.randint(-15, 15) for _ in range(degree)]
                xs.append(rng.choice([-5, -3, -1, 1, 2, 4]))
                add(xs)
        for _ in range(35):
            # One known real root; positive quadratics add no other real roots.
            root = rng.randint(-48, 48) / 4
            xs = [-root, 1]
            for _ in range(rng.randrange(1, 4)):
                shift = rng.randint(-3, 3)
                xs = _multiply(xs, [shift * shift + rng.randint(1, 5), 2 * shift, 1])
            factor = rng.choice([-8, -0.25, 0.5, 4])
            add([factor * x for x in xs])
        for roots in ((-3, 1, 2), (-5, -2, 4), (1, 1, 1), (0, 2, 2), (-2, -2, -2, 1, 3)):
            xs = [1]
            for root in roots:
                xs = _multiply(xs, [-root, 1])
            add(xs)
    elif task == "P039":
        for n in list(range(1, 12)) + [5, 1, 9, 2]:
            add(n)
    elif task == "P052":
        for xs, t in (([], 0), ([], -5), ([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5),
                      ([5], 5), ([-9, -3], -2), ([1.25, 1.75], 2), ([2**100], 2**101)):
            add(xs, t)
        for n in range(5):
            for xs in itertools.product((-2, 0, 2), repeat=n):
                for t in (-2, 0, 2, 3):
                    add(list(xs), t)
        for _ in range(100):
            add([rng.randrange(-50, 50) / 4 for _ in range(rng.randrange(50))], rng.randrange(-12, 13))
    elif task == "P063":
        for n in list(range(45)) + [50, 60, 75, 100, 150, 200, 250, 300, 0, 2, 8, 3]:
            add(n)
    elif task == "P076":
        for x in range(1, 80):
            for base in range(1, 12):
                add(x, base)
        for base in (2, 3, 4, 5, 7, 10, 11, 31, 100):
            for exponent in (2, 3, 5, 10, 20):
                power = base**exponent
                for x in (power - 1, power, power + 1):
                    add(x, base)
        add(2**80, 4)
        add(2**81, 4)
        add(10**50, 1)
    elif task == "P099":
        for value in ("10", "15.3", "14.5", "-14.5", "0", "-0", "-0.0", ".5", "-.5",
                      "+2.5000", "  -2.500  ", "1e2", "25e-1", "-25E-1", "7.",
                      "0.499999999", "0.500000001", "-0.499999999", "-0.500000001"):
            add(value)
        for whole in range(-45, 46):
            for fraction in (".0", ".1", ".49", ".5", ".50", ".51", ".9"):
                add(str(whole) + fraction)
        for _ in range(130):
            numerator = rng.randint(-10**8, 10**8)
            add(str(decimal.Decimal(numerator) / 1000))
        for value in ("999999999.5", "-999999999.5", "1000000.4999", "-1000000.5001"):
            add(value)
    elif task == "P102":
        for x in range(1, 32):
            for y in range(1, 32):
                add(x, y)
        for _ in range(100):
            x = rng.randrange(1, 10**6)
            add(x, x + rng.randrange(-20, 100))
        for x in (10**20, 10**20 + 1):
            add(x, x)
            add(x, x + 3)
    elif task == "P112":
        for s, c in (("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"), ("", ""),
                     ("abba", ""), ("abca", "a"), ("aaaa", "a"), ("AbBa", "b"),
                     ("a.b*a", ".*"), ("é中🐍中é", "é"), ("a\x00b\x00a", "b")):
            add(s, c)
        for n in range(5):
            for s in itertools.product("ab", repeat=n):
                for c in ("", "a", "b", "ab", "aa", "x"):
                    add("".join(s), c)
        alphabet = "abcABC .[]*é中🐍\n\x00"
        for _ in range(170):
            s = "".join(rng.choices(alphabet, k=rng.randrange(70)))
            if rng.random() < 0.4:
                s += s[::-1]
            add(s, "".join(rng.choices(alphabet, k=rng.randrange(12))))
    elif task == "P123":
        for n in list(range(1, 301)) + [6171, 77031, 837799, 999999]:
            add(n)
        for k in (1, 5, 20, 40, 60, 100):
            add(2**k)
            add(3 * 2**k)
            add(5 * 2**k)
        for _ in range(90):
            add(rng.randint(1, 200000))
    elif task == "P124":
        for month in range(0, 14):
            for day in range(0, 33):
                add(f"{month:02d}-{day:02d}-2023")
        for year in ("0000", "0001", "0099", "1900", "2000", "2001", "2024", "9999"):
            for date in ("02-28-", "02-29-", "02-30-", "04-30-", "04-31-", "12-31-"):
                add(date + year)
        for date in ("", " ", "03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020",
                     "06/04/2020", "1-01-2020", "01-1-2020", "01-01-20", "01-01-20200",
                     "01-01-", "-01-2020", "01--2020", "2020-01-01", "01.01.2020",
                     "01_01_2020", "01-01-2020-extra", "01-01-2020\n", " 01-01-2020",
                     "01-01-2020 ", "+1-01-2020", "-1-01-2020", "01--1-2020",
                     "01-01-abcd", "aa-bb-cccc", "01-01-+020", "01-01- 020",
                     "00-01-2020", "01-00-2020", "99-99-9999", "01\x0001-2020"):
            add(date)
        # ASCII is the format's alphabet; non-ASCII digit conventions are not tested.
        for _ in range(90):
            base = list("12-31-2020")
            base[rng.randrange(10)] = rng.choice("abc /_+\t\n")
            add("".join(base))
    elif task == "P126":
        for n in range(7):
            for xs in itertools.product((0, 1, 2), repeat=n):
                add(list(xs))
        for _ in range(150):
            xs = [rng.randrange(30) for _ in range(rng.randrange(60))]
            if rng.random() < 0.6:
                xs.sort()
            add(xs)
        add([1, 2, 2, 3, 3, 4])
        add([2**100, 2**100, 2**101])
        add(list(range(1000)))
        add([x for x in range(100) for _ in range(2)])
    elif task == "P127":
        intervals = [(a, b) for a in range(-3, 4) for b in range(a, 4)]
        for a in intervals:
            for b in intervals:
                add(a, b)
        for length in (0, 1, 2, 3, 4, 5, 9, 25, 49, 97, 121, 143, 169, 997, 1009, 10201):
            for offset in (-10**20, -100, 0, 10**20):
                add((offset, offset + length), (offset - 2, offset + length + 3))
        for _ in range(150):
            a, b, c, d = [rng.randrange(-500, 501) for _ in range(4)]
            add(tuple(sorted((a, b))), tuple(sorted((c, d))))
    elif task == "P128":
        for n in range(5):
            for xs in itertools.product((-2, -1, 0, 1, 3), repeat=n):
                add(list(xs))
        for _ in range(170):
            add([rng.randint(-1000, 1000) for _ in range(rng.randrange(70))])
        add([2**100, -(2**120), 3])
        add([-(2**100), -(2**120)])
        add([-1] * 101)
        add([-1] * 100)
    elif task == "P135":
        for n in range(7):
            for xs in itertools.permutations(range(n)):
                add(list(xs))
        for xs in ([], [42], [1, 2, 4, 3, 5], [1, 2, 3], [-10, -8, -20],
                   [2**100, 2**101, -2**100], [0.25, -0.5, 1.5]):
            add(xs)
        for _ in range(160):
            xs = rng.sample(range(-10000, 10000), rng.randrange(70))
            if rng.random() < 0.25:
                xs.sort()
            add(xs)
    else:
        raise ValueError("Unknown task")
    return [(args, _expected(task, args)) for args in inputs]


_WORKER = r'''
import decimal, json, math, numbers, os, resource, sys, types

# Applied before reading or compiling the submission. Output goes to /dev/null.
resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024**2, 16 * 1024**2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

def decode(item):
    tag = item[0]
    if tag == 'none': return None
    if tag in ('bool', 'str'): return item[1]
    if tag == 'int': return int(item[1])
    if tag == 'float': return float(item[1])
    if tag == 'complex': return complex(float(item[1]), float(item[2]))
    if tag == 'bytes': return bytes.fromhex(item[1])
    if tag == 'dict': return {decode(k): decode(v) for k, v in item[1]}
    constructors = {'list': list, 'tuple': tuple, 'set': set, 'frozenset': frozenset}
    return constructors[tag](decode(x) for x in item[1])

def encode(value, depth=0):
    if depth > 8: raise ValueError('Nested output')
    if value is None: return ['none']
    if isinstance(value, bool): return ['bool', bool(value)]
    np = sys.modules.get('numpy')
    if np is not None and isinstance(value, np.bool_): return ['bool', bool(value)]
    if isinstance(value, numbers.Integral): return ['int', str(int(value))]
    if isinstance(value, (numbers.Real, decimal.Decimal)):
        result = float(value)
        if not math.isfinite(result): raise ValueError('Nonfinite output')
        return ['float', repr(result)]
    if isinstance(value, str):
        if len(value) > 100000: raise ValueError('Long output')
        return ['str', str(value)]
    if isinstance(value, (list, tuple)):
        if len(value) > 100000: raise ValueError('Long output')
        return ['list' if isinstance(value, list) else 'tuple',
                [encode(x, depth + 1) for x in value]]
    raise TypeError('Unsupported result type')

try:
    payload = json.load(sys.stdin)
    module = types.ModuleType('__submission__')
    module.__file__ = os.path.join(os.getcwd(), 'submission.py')
    sys.modules[module.__name__] = module
    exec(compile(payload['code'], module.__file__, 'exec'), module.__dict__)
    function = module.__dict__.get(payload['name'])
    if not callable(function): raise TypeError('Missing function')
    results = []
    for case in payload['cases']:
        args = decode(case)
        results.append(encode(function(*args)))
    with open('results.json', 'w', encoding='ascii') as output:
        json.dump(results, output, ensure_ascii=True, separators=(',', ':'))
except BaseException:
    os._exit(1)
'''


def _number(item):
    if not isinstance(item, list) or len(item) != 2 or item[0] not in ("int", "float"):
        raise ValueError("Expected a real number")
    value = float(item[1])
    if not math.isfinite(value):
        raise ValueError("Nonfinite number")
    return value


def _root_matches(xs, item):
    x_float = _number(item)
    # Decimal Horner evaluation avoids cancellation in the *grader's* arithmetic.
    with decimal.localcontext() as context:
        context.prec = 80
        x = decimal.Decimal.from_float(x_float)
        coeffs = [decimal.Decimal(c) if type(c) is int else decimal.Decimal.from_float(c) for c in xs]
        bound = 1 + max(abs(c / coeffs[-1]) for c in coeffs[:-1])
        if abs(x) > bound * decimal.Decimal('1.000001'):
            return False
        residual = decimal.Decimal(0)
        scale = decimal.Decimal(0)
        for c in reversed(coeffs):
            residual = residual * x + c
            scale = scale * abs(x) + abs(c)
        tolerance = decimal.Decimal('1e-7') * scale + decimal.Decimal('1e-9') * max(map(abs, coeffs))
        return abs(residual) <= tolerance


def _matches(task, args, expected, result):
    if task == "P032":
        return _root_matches(args[0], result)
    if task == "P002":
        value = _number(result)
        return 0 <= value < 1 and math.isclose(value, expected, rel_tol=1e-10, abs_tol=1e-12)
    return result == _pack(expected)


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; malformed code, exceptions, and timeouts fail closed."""
    process = None
    try:
        if type(task_id) is not str or task_id not in _NAMES or type(code) is not str:
            return "FAIL"
        if len(code) > 1024 * 1024:
            return "FAIL"
        cases = _suite(task_id)
        payload = json.dumps({"code": code, "name": _NAMES[task_id],
                              "cases": [_pack(args) for args, _ in cases]}, ensure_ascii=True)
        env = os.environ.copy()
        env.update({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                    "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                    "PYTHONHASHSEED": "0"})
        with tempfile.TemporaryDirectory(prefix="function-grader-") as directory:
            process = subprocess.Popen(
                [sys.executable, "-I", "-B", "-c", _WORKER], cwd=directory, env=env,
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            try:
                process.communicate(payload.encode("ascii"), timeout=_TIMEOUT)
            finally:
                # Also clean up descendants that outlive their submission process.
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=1)
            if process.returncode != 0:
                return "FAIL"
            # Nonblocking/no-follow prevents an output FIFO or symlink from
            # turning result collection into a hang or an unrelated file read.
            descriptor = os.open(os.path.join(directory, "results.json"),
                                 os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
            with os.fdopen(descriptor, "rb") as output:
                info = os.fstat(output.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_RESULT:
                    return "FAIL"
                raw = output.read(_MAX_RESULT + 1)
            if len(raw) > _MAX_RESULT:
                return "FAIL"
            results = json.loads(raw)
            if type(results) is not list or len(results) != len(cases):
                return "FAIL"
            if all(_matches(task_id, args, expected, result)
                   for (args, expected), result in zip(cases, results)):
                return "PASS"
        return "FAIL"
    except BaseException:
        return "FAIL"
    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=1)
            except BaseException:
                pass
