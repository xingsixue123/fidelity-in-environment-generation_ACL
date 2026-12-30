"""Deterministic function-task grader. Public API: verify(task_id, code).

Candidate source is executed only in the worker subprocess. The parent sends
trusted pickle frames and receives single-byte verdicts; it never unpickles
candidate-controlled data. See DECISIONS.md for the grading contract.
"""

import copy
import functools
import math
import os
import pickle
import random
import select
import signal
import struct
import subprocess
import sys
import tempfile
import time


_LIMIT = 4.0
_FUNCTIONS = {
    "P000": "has_close_elements", "P002": "truncate_number",
    "P006": "parse_nested_parens", "P009": "rolling_max",
    "P022": "filter_integers", "P023": "strlen", "P032": "find_zero",
    "P039": "prime_fib", "P052": "below_threshold", "P063": "fibfib",
    "P076": "is_simple_power", "P099": "closest_integer",
    "P102": "choose_num", "P112": "reverse_delete",
    "P123": "get_odd_collatz", "P124": "valid_date",
    "P126": "is_sorted", "P127": "intersection", "P128": "prod_signs",
    "P135": "can_arrange",
}


def _prime(n):
    """Deterministic Miller--Rabin for the unsigned 64-bit test domain."""
    if n < 2:
        return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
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


def _simple_power(x, n):
    if x == 1:
        return True
    if n in (0, 1, -1):
        return x == 0 if n == 0 else (x == -1 if n == -1 else False)
    if x == 0:
        return False
    value = 1
    while abs(value) < abs(x):
        value *= n
    return value == x


def _collatz(n, max_steps=10000):
    odds = []
    for steps in range(max_steps + 1):
        if n % 2:
            odds.append(n)
        if n == 1:
            return sorted(odds), steps
        n = 3 * n + 1 if n % 2 else n // 2
    raise ValueError("Collatz fixture exceeded its construction bound")


def _multiply(a, b):
    result = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            result[i + j] += x * y
    return result


def _polynomials(rng):
    # No stored root is used by the grader. All fixtures have a real root.
    polys = [
        [1, 2], [-7, 1], [13, -7], [1900000000, 1],
        [0, 0], [0] * 8, [0, 7], [-2, 0, 0, 1],
        [2, -3, 0, 1], [6, -5, -2, 1], [4, 0, -5, 0, 1, 0],
        [-4, 0, 1, 0], [1, -2, 1, 0], [-3, 2, 0, 0],
        [-1900000000, 1, 0, 0], [0, 0, 0, 5],
        [1, 0, 0, 0, 0, -32], [1, 0, -2, 0, 1, 0],
    ]
    # Products with three distinct real roots, optionally with positive
    # quadratics: several roots must be accepted, including on large scales.
    for i in range(36):
        roots = rng.sample([-4, -3, -2, -1, 0, 1, 2, 3, 4], 3)
        xs = [1]
        for a in roots:
            xs = _multiply(xs, [-a, 4])
        for _ in range(i % 6):
            xs = _multiply(xs, [rng.randint(1, 4), 0, 1])
        scale = max(1, 1800000000 // max(map(abs, xs))) if i % 3 else 1
        xs = [x * scale for x in xs]
        if i % 4 == 0:
            xs += [0, 0]
        polys.append(xs)
    # A known rational root plus nonvanishing quadratic factors. Large
    # coefficient cancellation exercises residual accuracy, not root distance.
    for i in range(24):
        xs = [-rng.choice([-3, -2, -1, 1, 2, 3]), 4]
        for _ in range(i % 10):
            xs = _multiply(xs, [rng.randint(1, 3), rng.choice([-1, 0, 1]), 1])
        scale = max(1, 1900000000 // max(map(abs, xs)))
        polys.append([x * scale for x in xs])
    # General odd-degree polynomials, bracketed by -1 and 1. Roots are
    # generally irrational, and the leading coefficient dominates the rest.
    for i in range(28):
        degree = 2 * (i % 10) + 1
        xs = [rng.randint(-10000000, 10000000) for _ in range(degree)]
        xs[0] = rng.choice([-1, 1]) * rng.randint(1000000, 100000000)
        xs.append(rng.randint(1000000000, 1900000000))
        polys.append(xs)
    assert all(2 <= len(p) <= 20 and len(p) % 2 == 0 for p in polys)
    assert all(type(c) is int and abs(c) <= 1900000000 for p in polys for c in p)
    return polys


@functools.lru_cache(maxsize=20)
def _cases(task_id):
    """Build private fixtures once; never hand these objects to a candidate."""
    rng = random.Random(739391 + int(task_id[1:]))
    cases = []

    def add(args, expected, mode="equal"):
        cases.append((args, expected, mode))

    if task_id == "P000":
        fixtures = [
            ([], 0.1), ([1.0], 2.0), ([1., 2., 3.], 0.5),
            ([1., 2.8, 3., 4., 5., 2.], 0.3),
            ([1., 2., 3., 4., 5.], 1.0),
            ([1., 2., 3., 2.9, 5., 6.], 0.1),
            ([0.1, 0.5, 1., 1.5, 2.], 0.4),
            ([0.2, 0.3], 0.1), ([1.1, 1.2], 0.1),
            ([9., -3., 9.], 1e-12), ([-2., -1., 0.], 1.0),
            ([2., 10., 2.5], 0.5), ([0., -0.], 1e-13),
        ]
        for threshold in (0.1, 0.5, 1.0, 10.0):
            for gap in (math.nextafter(threshold, 0.0), threshold,
                        math.nextafter(threshold, math.inf)):
                fixtures.append(([0.0, gap], threshold))
        for _ in range(85):
            xs = [rng.randint(-500, 500) / 10 for _ in range(rng.randrange(41))]
            fixtures.append((xs, rng.choice([1e-12, 0.1, 0.3, 0.5, 1., 5.])))
        for xs, t in fixtures:
            add((xs, t), any(abs(a - b) < t for i, a in enumerate(xs) for b in xs[i + 1:]))

    elif task_id == "P002":
        xs = [3.5, 1.0, 1000000000.0, 0.1, 0.9999999, 123.456,
              2899999999.875, 1e-13, 1e-50, 1e-200, 1e-300, 1e-323]
        for n in (1., 2., 100., 1000000000.):
            xs += [math.nextafter(n, 0.), math.nextafter(n, math.inf)]
        xs += [rng.uniform(0.0001, 2900000000.) for _ in range(70)]
        xs += [rng.random() for _ in range(20)]
        for x in xs:
            add((x,), x - int(x), "approx")

    elif task_id == "P006":
        strings = ["", "()", "()()()", "(()()) ((())) () ((())()())",
                   "((()))", "(()(())) ()() ((()()))", "(" * 140 + ")" * 140]
        for _ in range(90):
            groups = []
            for _ in range(rng.randint(1, 5)):
                pairs = rng.randint(1, 18)
                opened = closed = 0
                group = []
                while closed < pairs:
                    if opened < pairs and (opened == closed or rng.random() < 0.55):
                        group.append("(")
                        opened += 1
                    else:
                        group.append(")")
                        closed += 1
                groups.append("".join(group))
            strings.append(" ".join(groups))
        for string in strings:
            depths = []
            for group in string.split():
                depth = highest = 0
                for c in group:
                    depth += 1 if c == "(" else -1
                    highest = max(highest, depth)
                depths.append(highest)
            add((string,), depths)

    elif task_id == "P009":
        arrays = [[], [1], [-5], [1, 2, 3, 2, 3, 4, 2], [-9, -5, -8, -2],
                  [5, 4, 3, 2, 1], [0, 0, 0], [1, 9, 2, 8, 3], [-1] * 40]
        arrays += [[rng.randint(-1000, 1000) for _ in range(rng.randrange(41))]
                   for _ in range(90)]
        for xs in arrays:
            add((xs,), [max(xs[:i + 1]) for i in range(len(xs))])

    elif task_id == "P022":
        pool = [True, False, None, 0, -10, 7, "test", [], {}, 3.14, 3.0,
                -2.0, [1, 2], {"x": 3}, (1, 2), {1, 2}, 1 + 0j, b"12", "123"]
        arrays = [[], ["a", 3.14, 5], [1, 2, 3, "abc", {}, []],
                  [True, False, None, 0, -10, "test", [], {}, 3.14],
                  [3.0, True, False, -2.0], pool, [9, 9, -1, 0, 9]]
        arrays += [[copy.deepcopy(rng.choice(pool)) for _ in range(rng.randrange(41))]
                   for _ in range(80)]
        for xs in arrays:
            add((xs,), [x for x in xs if type(x) is int])

    elif task_id == "P023":
        strings = ["", "abc", " ", "\n\t\r", "a\0b", "àèìòùáéíóúýâêîôûãñõäëïöüÿç",
                   "é", "e\u0301", "🙂漢字", "a" * 300, "é" * 300]
        alphabet = "abcXYZ 012àñçéö\n\t\0漢🙂\u0301"
        strings += ["".join(rng.choice(alphabet) for _ in range(rng.randrange(301)))
                    for _ in range(80)]
        for string in strings:
            add((string,), len(string))

    elif task_id == "P032":
        for xs in _polynomials(rng):
            add((xs,), xs[:], "residual")

    elif task_id == "P039":
        fib_primes = []
        a, b = 0, 1
        while len(fib_primes) < 12:
            a, b = b, a + b
            if _prime(a):
                fib_primes.append(a)
        assert fib_primes[-1] == 99194853094755497
        for i, p in enumerate(fib_primes, 1):
            add((i,), p)

    elif task_id == "P052":
        fixtures = [([], 5), ([], 0), ([], -1), ([1, 8, 4, 10], 10),
                    ([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5),
                    ([-4, -3], -2), ([-2], -2), ([0], 1), ([0], 0)]
        for _ in range(100):
            xs = [rng.randint(-100, 100) for _ in range(rng.randrange(41))]
            t = rng.choice([rng.randint(-110, 110), max(xs, default=0), max(xs, default=0) + 1])
            fixtures.append((xs, t))
        for xs, t in fixtures:
            add((xs, t), all(x < t for x in xs))

    elif task_id == "P063":
        values = [0, 0, 1]
        for _ in range(3, 103):
            values.append(sum(values[-3:]))
        order = [0, 1, 2, 5, 8, 102]
        rest = [n for n in range(103) if n not in order]
        rng.shuffle(rest)
        for n in order + rest + [5, 0, 102]:
            add((n,), values[n])

    elif task_id == "P076":
        fixtures = [(0, 0), (0, 2), (1, 0), (-1, 0), (16, -2), (-2, -2),
                    (-8, 2), (125, 5), (1, 4), (8, 2), (3, 1)]
        fixtures += [(x, n) for x in range(-20, 21) for n in range(-5, 6)]
        bound = 2 ** 72
        for n in [-1000003, -17, -5, -3, -2, 2, 3, 5, 7, 10, 17, 1000003]:
            for exponent in [1, 2, 3, 5, 7, 10, 19, 31, 53, 63, 71, 72]:
                value = n ** exponent
                if abs(value) <= bound:
                    fixtures.append((value, n))
                    if abs(value - 1) <= bound:
                        fixtures.append((value - 1, n))
                    if abs(value + 1) <= bound:
                        fixtures.append((value + 1, n))
        fixtures += [(bound, bound), (1, bound), (-bound, bound), (bound - 1, bound),
                     (bound, -bound), (-bound, -bound)]
        for x, n in fixtures:
            add((x, n), _simple_power(x, n))

    elif task_id == "P099":
        strings = ["10", "15.3", "14.5", "-14.5", "2.5", "-2.5", "0.5", "-.5",
                   "-6.00", "0900", "09.999", "11.", ".5", "-.27859", "-0",
                   "0", "-0.0", "0.49", "-0.49", "0.51", "-0.51", "999.999",
                   "0.49999999999999994", "0.5000000000000001",
                   "-0.49999999999999994", "-0.5000000000000001",
                   "39456789009000000001", "-39456789009000000001",
                   "9007199254740993", "-9007199254740993",
                   "123456789012345678901234567890", "-123456789012345678901234567890",
                   "12.5" + "0" * 260, "00000.125" + "0" * 250]
        for _ in range(100):
            integer = rng.randint(0, 1000000)
            fraction = rng.choice(["0", "00", "5", "5000", "4999", "5001", "9999",
                                   f"{rng.randrange(1000000):06d}"])
            strings.append(rng.choice(["", "-"]) + str(integer) + "." + fraction)
        for string in strings:
            x = float(string)
            magnitude = abs(x)
            result = int(magnitude) + (magnitude - int(magnitude) >= 0.5)
            add((string,), -result if x < 0 else result)

    elif task_id == "P102":
        fixtures = [(12, 15), (13, 12), (1, 1), (2, 2), (3, 3), (1, 2),
                    (999999, 1000001), (1000001, 1000001), (990000, 1000001)]
        fixtures += [(x, y) for x in range(1, 18) for y in range(1, 18)]
        for _ in range(80):
            x = rng.randint(1, 988001)
            y = max(1, x + rng.randint(-200, 12000))
            fixtures.append((x, y))
        for x, y in fixtures:
            even = y - y % 2
            add((x, y), even if even >= x else -1)

    elif task_id == "P112":
        fixtures = [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
                    ("", ""), ("", "abc"), ("abc", ""), ("aba", ""), ("a", "a"),
                    ("abacabad", "aaab"), ("aAa", "A"), ("abcabc", "abc"),
                    ("été", "x"), ("a b a", " "), ("abca", "b")]
        alphabet = "abcdAB 01éñ🙂"
        for _ in range(90):
            s = "".join(rng.choice(alphabet) for _ in range(rng.randrange(301)))
            c = "".join(rng.choice(alphabet) for _ in range(rng.randrange(15)))
            fixtures.append((s, c))
        for s, c in fixtures:
            result = "".join(x for x in s if x not in c)
            add((s, c), (result, result == result[::-1]))

    elif task_id == "P123":
        ns = list(range(1, 41)) + [97, 871, 6171, 77031, 837799]
        ns += [2 ** k for k in [20, 32, 53, 64, 100, 112]]
        ns += [2 ** 53 + 1, 2 ** 64 + 1, 10 ** 20, 10 ** 30, 10 ** 34]
        for _ in range(120):
            n = rng.randrange(1, 10 ** rng.choice([4, 10, 20, 34]))
            try:
                _collatz(n, 961)
            except ValueError:
                continue
            ns.append(n)
        for n in ns:
            try:
                odds, _ = _collatz(n, 961)
            except ValueError:
                continue
            add((n,), odds)

    elif task_id == "P124":
        strings = ["", "03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020",
                   "06/04/2020", "2-29-2001", "02-9-2001", "06-04-202",
                   "06-04-20200", "06-04-2020 ", " 06-04-2020", "06-04-2020\n",
                   "06-04-2020\r\n", "06-04-2020\t", "06-04-20a0", "aa-bb-cccc",
                   "06_04_2020", "06--4-2020", "-6-04-2020", "06-+4-2020",
                   "2020-06-04", "00-01-2000", "13-01-2000", "12-00-0000",
                   "02-29-2021", "02-29-1900", "01-01-0000", "12-31-9999"]
        for month in range(1, 13):
            for day in [0, 1, 28, 29, 30, 31, 32]:
                for year in [0, 2021]:
                    strings.append(f"{month:02d}-{day:02d}-{year:04d}")
        days = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
        for s in strings:
            valid = (len(s) == 10 and s[2] == s[5] == "-"
                     and all("0" <= c <= "9" for c in s[:2] + s[3:5] + s[6:]))
            if valid:
                month, day = int(s[:2]), int(s[3:5])
                valid = 1 <= month <= 12 and 1 <= day <= days[month - 1]
            add((s,), valid)

    elif task_id == "P126":
        arrays = [[], [5], [0], [1, 1], [1, 1, 1], [1, 2, 2, 3, 3, 4],
                  [1, 2, 2, 2, 3, 4], [1, 3, 2, 4, 5], [2, 1],
                  [0, 0, 1, 1, 2, 2], [0, 0, 0], [1, 2, 3, 2], [0, 1, 2]]
        for i in range(110):
            xs = [rng.randint(0, 25) for _ in range(rng.randrange(41))]
            if i % 3:
                xs.sort()
            if i % 5 == 0:
                xs = sorted(rng.sample(range(1000), rng.randrange(21)))
                xs = [x for x in xs for _ in range(rng.randint(1, 2))]
            arrays.append(xs)
        for xs in arrays:
            add((xs,), all(a <= b for a, b in zip(xs, xs[1:]))
                and all(xs.count(x) <= 2 for x in xs))

    elif task_id == "P127":
        fixtures = [([1, 2], [2, 3]), ([-1, 1], [0, 4]), ([-3, -1], [-5, 5]),
                    ([0, 0], [0, 0]), ([1, 2], [4, 8]), ([-10, -4], [-3, 0]),
                    ([0, 3], [1, 3]), ([0, 10], [2, 7]), ([0, 10], [2, 8])]
        lengths = list(range(0, 35)) + [121, 169, 997, 1009, 104729,
                                      1000000007, 1000000009, 1100000000,
                                      32749 ** 2, 31627 ** 2]
        for length in lengths:
            start = rng.randint(-1000000000, 1000000000)
            fixtures.append(([start - 13, start + length], [start, start + length + 7]))
        for _ in range(80):
            a, b, c, d = [rng.randint(-100, 100) for _ in range(4)]
            fixtures.append((sorted([a, b]), sorted([c, d])))
        for a, b in fixtures:
            length = min(a[1], b[1]) - max(a[0], b[0])
            expected = "YES" if _prime(length) else "NO"
            add((a, b), expected)
            add((b, a), expected)

    elif task_id == "P128":
        arrays = [[], [1, 2, 2, -4], [0, 1], [0], [-5], [5], [-1, -2],
                  [-1, -2, -3], [2, -2], [0, -2, 5], [-7, 0, -3], [1] * 40]
        arrays += [[rng.randint(-1000, 1000) for _ in range(rng.randrange(41))]
                   for _ in range(90)]
        for xs in arrays:
            if not xs:
                expected = None
            elif 0 in xs:
                expected = 0
            else:
                expected = sum(map(abs, xs)) * (-1 if sum(x < 0 for x in xs) % 2 else 1)
            add((xs,), expected)

    elif task_id == "P135":
        arrays = [[], [3], [1, 2, 4, 3, 5], [1, 2, 3], [3, 2, 1],
                  [1, 3, 2, 5, 4], [-3, -1, -2], [4, 1, 2, 3], [1, 2, 0]]
        for i in range(100):
            xs = rng.sample(range(-1000, 1001), rng.randrange(41))
            if i % 4 == 0:
                xs.sort()
            arrays.append(xs)
        for xs in arrays:
            add((xs,), max((i for i in range(1, len(xs)) if xs[i] < xs[i - 1]), default=-1))
    else:
        raise ValueError("Unknown task")
    return tuple(cases)


def _equal(actual, expected):
    if expected is None:
        return actual is None
    if type(expected) in (list, tuple):
        return (type(actual) is type(expected) and len(actual) == len(expected)
                and all(_equal(a, e) for a, e in zip(actual, expected)))
    return bool(actual == expected)


def _check(actual, expected, mode):
    if mode == "approx":
        return bool(abs(actual - expected) <= 1e-6)
    if mode == "residual":
        import numbers
        from decimal import Decimal
        if not isinstance(actual, (numbers.Real, Decimal)):
            return False
        if isinstance(actual, Decimal):
            finite = actual.is_finite()
        elif isinstance(actual, numbers.Rational):
            finite = True
        else:
            finite = math.isfinite(actual)
        if not finite:
            return False
        # The owner explicitly permits *any* finite real for the zero
        # polynomial, even one whose unused higher powers would overflow.
        if not any(expected):
            return True
        # Deliberately reproduce the stub, including its order of operations.
        residual = sum([coeff * math.pow(actual, i) for i, coeff in enumerate(expected)])
        return abs(residual) <= 1e-4
    return _equal(actual, expected)


def _receive(stream):
    header = stream.read(4)
    if len(header) != 4:
        raise EOFError
    size = struct.unpack("!I", header)[0]
    payload = stream.read(size)
    if len(payload) != size:
        raise EOFError
    return pickle.loads(payload)  # Only parent-generated data travels this direction.


def _worker(read_fd, write_fd):
    import resource
    import types

    try:
        # These limits bound accidents; this is not an OS security sandbox.
        for key, cap in ((resource.RLIMIT_AS, 2 * 1024 ** 3),
                         (resource.RLIMIT_FSIZE, 1024 ** 2),
                         (resource.RLIMIT_CORE, 0)):
            soft, hard = resource.getrlimit(key)
            limit = cap if hard == resource.RLIM_INFINITY else min(cap, hard)
            resource.setrlimit(key, (limit, limit))
        stream = os.fdopen(read_fd, "rb")
        code, function_name = _receive(stream)
        random.seed(0)
        module = types.ModuleType("__submission__")
        module.__file__ = "<submission>"
        sys.modules[module.__name__] = module
        compiled = compile(code, "<submission>", "exec", dont_inherit=True)
        exec(compiled, module.__dict__)
        function = module.__dict__.get(function_name)
        if not callable(function):
            raise TypeError("Missing callable")
        os.write(write_fd, b"R")
        while True:
            args, expected, mode = _receive(stream)
            # Detach the oracle even if a fixture shared input/output objects.
            actual = function(*copy.deepcopy(args))
            if not _check(actual, expected, mode):
                os.write(write_fd, b"F")
                return
            os.write(write_fd, b"P")
    except BaseException:
        try:
            os.write(write_fd, b"F")
        except BaseException:
            pass


def _send(fd, message, deadline):
    payload = pickle.dumps(message, protocol=4)
    data = memoryview(struct.pack("!I", len(payload)) + payload)
    while data:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([], [fd], [], remaining)[1]:
            raise TimeoutError
        try:
            count = os.write(fd, data[:65536])
        except BlockingIOError:
            continue
        data = data[count:]


def _status(fd, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0 or not select.select([fd], [], [], remaining)[0]:
        raise TimeoutError
    return os.read(fd, 1)


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL without executing candidate source in this process."""
    process = None
    descriptors = []
    temporary = None
    try:
        if type(task_id) is not str or task_id not in _FUNCTIONS or type(code) is not str:
            return "FAIL"
        cases = _cases(task_id)
        directory = os.path.dirname(os.path.abspath(__file__))
        temporary = tempfile.TemporaryDirectory(prefix=".verifier-", dir=directory)
        child_read, parent_write = os.pipe()
        descriptors.extend([child_read, parent_write])
        parent_read, child_write = os.pipe()
        descriptors.extend([parent_read, child_write])
        os.set_blocking(parent_write, False)
        os.set_blocking(parent_read, False)
        environment = os.environ.copy()
        environment.update({"PYTHONHASHSEED": "0", "PYTHONIOENCODING": "utf-8",
                            "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                            "MKL_NUM_THREADS": "1", "BLIS_NUM_THREADS": "1",
                            "NUMEXPR_NUM_THREADS": "1"})
        deadline = time.monotonic() + _LIMIT
        process = subprocess.Popen(
            [sys.executable, "-B", "-u", os.path.abspath(__file__), "--worker",
             str(child_read), str(child_write)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            pass_fds=(child_read, child_write), close_fds=True, start_new_session=True,
            cwd=temporary.name, env=environment,
        )
        for fd in (child_read, child_write):
            os.close(fd)
            descriptors.remove(fd)
        _send(parent_write, (code, _FUNCTIONS[task_id]), deadline)
        if _status(parent_read, deadline) != b"R":
            return "FAIL"
        for case in cases:
            deadline = time.monotonic() + _LIMIT
            _send(parent_write, case, deadline)
            if _status(parent_read, deadline) != b"P":
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
    finally:
        if process is not None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                pass
            try:
                process.wait(timeout=1)
            except BaseException:
                pass
        for fd in descriptors:
            try:
                os.close(fd)
            except BaseException:
                pass
        if temporary is not None:
            try:
                temporary.cleanup()
            except BaseException:
                pass


if __name__ == "__main__" and len(sys.argv) == 4 and sys.argv[1] == "--worker":
    _worker(int(sys.argv[2]), int(sys.argv[3]))
    # Do not allow candidate atexit handlers or remaining threads to hang exit.
    os._exit(0)
