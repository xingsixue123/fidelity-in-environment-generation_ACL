"""Deterministic, subprocess-based hidden tests for the twenty supplied tasks.

Only verify() is public.  No submission is imported or executed by this process.
"""

from decimal import Decimal, ROUND_HALF_UP
import itertools
import json
import math
import os
import random
import signal
import subprocess
import sys
import tempfile


_NAMES = {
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

_TIMEOUT = 10.0
_MAX_OUTPUT = 8 * 1024 * 1024


def _wire(value):
    """Encode the few non-JSON input types without pickle or executable data."""
    if isinstance(value, list):
        return [_wire(x) for x in value]
    if isinstance(value, dict):
        return {"kind": "dict", "items": [[_wire(k), _wire(v)] for k, v in value.items()]}
    if isinstance(value, (tuple, set, frozenset)):
        return {"kind": type(value).__name__, "items": [_wire(x) for x in value]}
    if isinstance(value, bytes):
        return {"kind": "bytes", "items": list(value)}
    if isinstance(value, complex):
        return {"kind": "complex", "items": [value.real, value.imag]}
    return value


def _prime(n):
    if n < 2:
        return False
    return all(n % divisor for divisor in range(2, math.isqrt(n) + 1))


def _multiply(a, b):
    result = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            result[i + j] += x * y
    return result


def _cases(task_id):
    rng = random.Random(20261211 + int(task_id[1:]))
    cases = []

    def add(args, expected):
        cases.append((args, expected))

    if task_id == "P000":
        samples = [
            ([], 1.0), ([1.0], 1.0), ([1, 2, 3], .5),
            ([1, 2.8, 3, 4, 5, 2], .3), ([1, 100, 1], .01),
            ([1, 1], 0), ([1, 1], -1), ([0, 1], 1),
            ([0, 1], math.nextafter(1., math.inf)),
            ([0, 1], math.nextafter(1., 0.)),
            ([-10, -1, -9.875], .125), ([-10, -1, -9.875], .126),
            ([1e200, -1e200, 1e200], 1e-200),
            ([-1e308, 1e308], 1e308), ([0, 1e-100], 2e-100),
        ]
        for size in range(5):
            for seq in itertools.product((-1., 0., 1.), repeat=size):
                for threshold in (0., .5, 1., 1.01):
                    samples.append((list(seq), threshold))
        for _ in range(180):
            seq = [rng.randrange(-1000, 1001) / 16 for _ in range(rng.randrange(45))]
            if len(seq) > 2 and rng.random() < .3:
                seq[-1] = seq[0]
            samples.append((seq, rng.choice([-.1, 0, .001, .0625, .5, 2, 30])))
        for seq, threshold in samples:
            add((seq, threshold), any(abs(x - y) < threshold
                for i, x in enumerate(seq) for y in seq[i + 1:]))

    elif task_id == "P002":
        values = [3.5, 1., 2., .25, .99999999, 123456.123456789,
                  1e-20, 5e-324, 1e200, float(2**52), 2**40 + .125]
        for k in (1., 2., 10., 1024., 1e10):
            values.extend([math.nextafter(k, 0), k, math.nextafter(k, math.inf)])
        values += [rng.uniform(.000001, 100000) for _ in range(200)]
        values += [10 ** rng.uniform(-12, 12) for _ in range(100)]
        for value in values:
            add((value,), value - math.floor(value))

    elif task_id == "P006":
        def dyck(left, right, prefix=""):
            if left == right == 0:
                yield prefix
            if left:
                yield from dyck(left - 1, right, prefix + "(")
            if right > left:
                yield from dyck(left, right - 1, prefix + ")")

        words = [w for n in range(1, 6) for w in dyck(n, n)]
        strings = ["", " ", "    ", "()", "()()", "(()()) ((())) () ((())()())",
                   "  ()   (())  ()()  ", "(" * 250 + ")" * 250]
        strings += words
        for _ in range(150):
            groups = rng.choices(words, k=rng.randrange(1, 12))
            strings.append(" " * rng.randrange(3) + (" " * rng.randrange(1, 5)).join(groups))
        for string in strings:
            depths = []
            for word in string.split():
                level = peak = 0
                for char in word:
                    level += 1 if char == "(" else -1
                    peak = max(peak, level)
                depths.append(peak)
            add((string,), depths)

    elif task_id == "P009":
        arrays = [[], [1, 2, 3, 2, 3, 4, 2], [-5, -7, -6],
                  [-10**80, -10**81, 10**90, 0], list(range(250, -251, -1))]
        arrays += [list(a) for n in range(6) for a in itertools.product((-3, 0, 2), repeat=n)]
        arrays += [[rng.randrange(-1000, 1001) for _ in range(rng.randrange(1, 120))]
                   for _ in range(120)]
        for arr in arrays:
            add((arr,), [max(arr[:i + 1]) for i in range(len(arr))])

    elif task_id == "P022":
        pool = [0, -5, 10**90, True, False, None, 3., -2.5, "3", "abc", "",
                [], [1], {}, {"x": 2}, (3,), {2}, frozenset([3]), b"4", 3 + 0j]
        arrays = [[], ["a", 3.14, 5], [1, 2, 3, "abc", {}, []], pool,
                  [True, False], [False, 0, True, 1], [7, 7, -7, 7]]
        arrays += [list(a) for n in range(4)
                   for a in itertools.product((1, True, 2., "2", None), repeat=n)]
        arrays += [rng.choices(pool, k=rng.randrange(1, 80)) for _ in range(150)]
        for arr in arrays:
            add((arr,), [x for x in arr if type(x) is int])

    elif task_id == "P023":
        strings = ["", "abc", " ", "  a  ", "\n\r\t", "a\x00b", "é", "e\u0301",
                   "你好", "😀", "👩\u200d💻", "🇺🇸", "\ud800", "abc" * 10000]
        alphabet = "abc XYZ012\x00\n\t\rø界😀\u0301\u200d"
        strings += ["".join(rng.choices(alphabet, k=rng.randrange(500))) for _ in range(150)]
        for string in strings:
            add((string,), len(string))

    elif task_id == "P032":
        polynomials = [
            [1, 2], [-6, 11, -6, 1], [0, 1], [0, -2], [7, -3],
            [-1200, 1], [2048, 1], [-1, 1024], [1e-9, -2e-9],
            [8, 0, 0, 1], [-8, 0, 0, -1], [0, 0, 0, 1],
            [-8, 12, -6, 1], [1, 3, 3, 1], [1, -1, 1, -1],
            [1, 0, 0, 0, 0, 1], [-1, 0, 0, 0, 0, 0, 0, 1],
        ]
        for degree in (1, 3, 5, 7, 9):
            for _ in range(14):
                coeffs = [rng.randint(-10, 10) for _ in range(degree + 1)]
                coeffs[-1] = rng.choice([-7, -3, -1, 1, 2, 8])
                polynomials.append(coeffs)
        for root in (-20, -3, -.125, 0, .25, 2, 15):
            for count in range(1, 4):
                coeffs = [-root, 1]
                for _ in range(count):
                    # Positive quadratic factors: the only real root is `root`.
                    center = rng.randint(-3, 3)
                    coeffs = _multiply(coeffs, [center**2 + 1, -2 * center, 1])
                polynomials.append(coeffs)
                polynomials.append([-x * .125 for x in coeffs])
        for roots in ((-3, 1, 4), (-2, -2, 3), (-1, 0, 1, 2, 3)):
            coeffs = [1]
            for root in roots:
                coeffs = _multiply(coeffs, [-root, 1])
            polynomials.append(coeffs)
        for coeffs in polynomials:
            add((coeffs,), None)  # A relation, not one preselected root.

    elif task_id == "P039":
        primes = []
        a, b = 0, 1
        while len(primes) < 10:
            a, b = b, a + b
            if _prime(a):
                primes.append(a)
        for n in [1, 2, 3, 4, 5, 8, 6, 10, 7, 9, 1, 5, 3]:
            add((n,), primes[n - 1])

    elif task_id == "P052":
        pairs = [([], 0), ([], -100), ([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5),
                 ([-10**90, 10**90 - 1], 10**90), ([0.5, 1.75], 2)]
        for n in range(5):
            for a in itertools.product((-2, 0, 2), repeat=n):
                for t in (-2, 0, 2, 3):
                    pairs.append((list(a), t))
        for _ in range(150):
            arr = [rng.randrange(-100, 101) / 4 for _ in range(rng.randrange(80))]
            pairs.append((arr, rng.randrange(-25, 26)))
        for arr, threshold in pairs:
            add((arr, threshold), all(x < threshold for x in arr))

    elif task_id == "P063":
        sequence = [0, 0, 1]
        while len(sequence) <= 300:
            sequence.append(sum(sequence[-3:]))
        for n in list(range(36)) + [50, 75, 100, 150, 200, 300, 8, 0, 2]:
            add((n,), sequence[n])

    elif task_id == "P076":
        pairs = [(x, n) for x in range(1, 71) for n in range(1, 15)]
        for n in (2, 3, 4, 5, 7, 10, 16, 97):
            for exponent in (2, 3, 5, 10, 25, 40):
                power = n**exponent
                pairs.extend([(power, n), (power - 1, n), (power + 1, n)])
        pairs += [(1, 1), (2**100, 2), (2**100 + 1, 2), (10**80, 1), (1, 10**80)]
        for x, base in pairs:
            if base == 1:
                expected = x == 1
            else:
                reduced = x
                while reduced > 1 and reduced % base == 0:
                    reduced //= base
                expected = reduced == 1
            add((x, base), expected)

    elif task_id == "P099":
        strings = ["10", "15.3", "14.5", "-14.5", "0", "-0", "0.0", "-0.0",
                   "0.5", "-0.5", ".5", "-.5", "+2.5", "  -2.5  ", "00012.50",
                   "25e-1", "-25E-1", "1.25e2", "-9.99e-3", "7.", "9000000000.5"]
        for n in range(-30, 31):
            for fraction in ("0", "1", "49", "49999999", "5", "50000001", "51", "9"):
                strings.append(f"{n}.{fraction}")
        for _ in range(200):
            strings.append(f"{rng.randint(-10000, 10000)}.{rng.randrange(1000000):06d}")
        for string in strings:
            add((string,), int(Decimal(string.strip()).to_integral_value(rounding=ROUND_HALF_UP)))

    elif task_id == "P102":
        pairs = [(x, y) for x in range(1, 36) for y in range(1, 36)]
        pairs += [(12, 15), (13, 12), (10**60 + 1, 10**60 + 19),
                  (10**60 + 1, 10**60 + 1), (10**60, 10**60)]
        pairs += [(rng.randint(1, 2000), rng.randint(1, 2000)) for _ in range(160)]
        for low, high in pairs:
            even = high - high % 2
            add((low, high), even if even >= low else -1)

    elif task_id == "P112":
        pairs = [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
                 ("", ""), ("", "abc"), ("abc", ""), ("aaaa", "aa"),
                 ("AbBa", "b"), ("abXba", "ab"), ("a😀界😀a", "界"),
                 ("a\x00b\x00a", "b"), ("a.b[a]", ".[]")]
        for length in range(6):
            for seq in itertools.product("ab", repeat=length):
                for chars in ("", "a", "b", "ab", "aa", "x"):
                    pairs.append(("".join(seq), chars))
        alphabet = "abcABC012 !\n\x00é界😀"
        for _ in range(180):
            string = "".join(rng.choices(alphabet, k=rng.randrange(100)))
            if rng.random() < .3:
                string += string[::-1]
            chars = "".join(rng.choices(alphabet, k=rng.randrange(12)))
            pairs.append((string, chars))
        for string, chars in pairs:
            result = "".join(char for char in string if char not in set(chars))
            add((string, chars), (result, result == result[::-1]))

    elif task_id == "P123":
        values = list(range(1, 181)) + [2**k for k in (8, 16, 32, 60)]
        values += [6171, 77031, 837799, 2**53 + 1, 2**55 + 1]
        values += [rng.randint(1, 100000) for _ in range(100)]
        for n in values:
            odds = []
            current = n
            while True:
                if current % 2:
                    odds.append(current)
                if current == 1:
                    break
                current = current // 2 if current % 2 == 0 else 3 * current + 1
            add((n,), sorted(odds))

    elif task_id == "P124":
        strings = ["", "03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020",
                   "06/04/2020", "04-30-2021", "02-29-1900", "02-29-2021",
                   "01-01-0000", "12-31-9999", "1-01-2000", "01-1-2000",
                   "01-01-20", "01-01-20000", "01-01-abcd", "01--01-2000",
                   "2000-01-01", "01.01.2000", " 01-01-2000", "01-01-2000 ",
                   "01-01-2000\n", "aa-bb-cccc", "+1-01-2000", "01-+1-2000",
                   "٠١-٠١-٢٠٠٠", "01-01-20\x000", "--", "None"]
        for year in (1900, 2000):
            for month in range(14):
                for day in range(33):
                    strings.append(f"{month:02d}-{day:02d}-{year:04d}")
        days = (0, 31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
        for string in strings:
            valid = (len(string) == 10 and string[2] == "-" and string[5] == "-"
                     and all("0" <= c <= "9" for c in string[:2] + string[3:5] + string[6:]))
            if valid:
                month, day = int(string[:2]), int(string[3:5])
                valid = 1 <= month <= 12 and 1 <= day <= days[month]
            add((string,), bool(valid))

    elif task_id == "P126":
        arrays = [list(a) for n in range(7) for a in itertools.product((0, 1, 2), repeat=n)]
        arrays += [[1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4],
                   [10**90, 10**90], [10**90, 10**90, 10**90], list(range(250))]
        for _ in range(180):
            arr = [rng.randint(0, 30) for _ in range(rng.randrange(100))]
            if rng.random() < .65:
                arr.sort()
            arrays.append(arr)
        for arr in arrays:
            add((arr,), arr == sorted(arr) and all(arr.count(x) <= 2 for x in set(arr)))

    elif task_id == "P127":
        intervals = [(a, b) for a in range(-3, 4) for b in range(a, 4)]
        pairs = list(itertools.product(intervals, repeat=2))
        for length in list(range(101)) + [121, 169, 289, 361, 529, 961, 10201, 10403, 100003]:
            start = rng.randint(-1000, 1000)
            pairs.extend([((start, start + length), (start - 5, start + length + 5)),
                          ((start - 20, start + length), (start, start + length + 10))])
        pairs += [((10**80, 10**80 + 17), (10**80 - 1, 10**80 + 20))]
        for _ in range(180):
            a, b = sorted(rng.sample(range(-10000, 10001), 2))
            c, d = sorted(rng.sample(range(-10000, 10001), 2))
            pairs.append(((a, b), (c, d)))
        for left, right in pairs:
            length = min(left[1], right[1]) - max(left[0], right[0])
            add((left, right), "YES" if _prime(length) else "NO")

    elif task_id == "P128":
        arrays = [list(a) for n in range(5) for a in itertools.product((-2, -1, 0, 1, 3), repeat=n)]
        arrays += [[1, 2, 2, -4], [0, 1], [-10**90, 2], [-10**90, -10**90],
                   [-1] * 101, [-1] * 100, [10**90, 0, -10**90]]
        arrays += [[rng.randint(-1000, 1000) for _ in range(rng.randrange(100))] for _ in range(180)]
        for arr in arrays:
            if not arr:
                expected = None
            elif 0 in arr:
                expected = 0
            else:
                expected = sum(map(abs, arr)) * (-1 if sum(x < 0 for x in arr) % 2 else 1)
            add((arr,), expected)

    elif task_id == "P135":
        arrays = [list(p) for n in range(7) for p in itertools.permutations(range(n))]
        arrays += [[1, 2, 4, 3, 5], [1, 2, 3], [-1, -3, -2],
                   [10**90, 0, -10**90], [.25, -.5, 1.5], list(range(200, -1, -1))]
        for _ in range(200):
            arr = rng.sample(range(-10000, 10001), rng.randrange(100))
            if rng.random() < .2:
                arr.sort()
            arrays.append(arr)
        for arr in arrays:
            add((arr,), max((i for i in range(1, len(arr)) if arr[i] < arr[i - 1]), default=-1))

    return cases


# The child receives arguments only; expected answers and acceptance rules stay
# in the parent. Stdout/stderr are silenced at the descriptor level, including
# output from extension modules and descendants. The saved fd is for results.
_WORKER = r'''
import json, math, numbers, os, resource, sys, types

resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
resource.setrlimit(resource.RLIMIT_AS, (1536 * 1024**2, 1536 * 1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024**2, 8 * 1024**2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

result_fd = os.dup(1)
null_fd = os.open(os.devnull, os.O_RDWR)
os.dup2(null_fd, 1)
os.dup2(null_fd, 2)
os.close(null_fd)

def unpack(value):
    if isinstance(value, list):
        return [unpack(x) for x in value]
    if isinstance(value, dict):
        kind, items = value['kind'], value['items']
        if kind == 'dict':
            return {unpack(k): unpack(v) for k, v in items}
        if kind == 'complex':
            return complex(*items)
        constructor = {'tuple': tuple, 'set': set, 'frozenset': frozenset, 'bytes': bytes}[kind]
        return constructor(unpack(x) for x in items)
    return value

def pack(value, depth=0):
    if depth > 8:
        raise ValueError('nested output')
    if value is None:
        return ['none']
    if isinstance(value, bool) or (type(value).__module__ == 'numpy' and type(value).__name__ == 'bool_'):
        return ['bool', bool(value)]
    if isinstance(value, numbers.Integral):
        value = int(value)
        if value.bit_length() > 16000:
            raise ValueError('oversized integer')
        return ['int', str(value)]
    if isinstance(value, numbers.Real):
        value = float(value)
        if not math.isfinite(value):
            raise ValueError('nonfinite output')
        return ['float', value]
    if isinstance(value, str):
        if len(value) > 100000:
            raise ValueError('oversized string')
        return ['str', value]
    if isinstance(value, (list, tuple)):
        if len(value) > 10000:
            raise ValueError('oversized sequence')
        return ['list' if isinstance(value, list) else 'tuple', [pack(x, depth + 1) for x in value]]
    raise TypeError('unsupported output type')

try:
    request = json.loads(sys.stdin.buffer.read())
    module = types.ModuleType('__main__')
    module.__file__ = '<submission>'
    sys.modules['__main__'] = module
    exec(compile(request['code'], '<submission>', 'exec'), module.__dict__)
    function = module.__dict__.get(request['name'])
    if not callable(function):
        raise TypeError('missing function')
    for encoded_args in request['cases']:
        value = function(*unpack(encoded_args))
        data = (json.dumps(pack(value), ensure_ascii=True, allow_nan=False, separators=(',', ':')) + '\n').encode('ascii')
        while data:
            count = os.write(result_fd, data)
            data = data[count:]
    os.write(result_fd, b'COMPLETE\n')
except BaseException:
    os._exit(1)
os._exit(0)
'''


def _number(packed):
    if not isinstance(packed, list) or len(packed) != 2:
        raise ValueError("not a number")
    tag, value = packed
    if tag == "int" and isinstance(value, str) and len(value) <= 5000:
        return int(value)
    if tag == "float" and type(value) in (int, float) and math.isfinite(value):
        return float(value)
    raise ValueError("not a real number")


def _equal(packed, expected):
    if not isinstance(packed, list) or not packed:
        return False
    if expected is None:
        return packed == ["none"]
    if isinstance(expected, bool):
        return len(packed) == 2 and packed[0] == "bool" and type(packed[1]) is bool and packed[1] == expected
    if isinstance(expected, (int, float)):
        return _number(packed) == expected
    if isinstance(expected, str):
        return packed == ["str", expected]
    if isinstance(expected, (list, tuple)):
        tag = "list" if isinstance(expected, list) else "tuple"
        return (len(packed) == 2 and packed[0] == tag and isinstance(packed[1], list)
                and len(packed[1]) == len(expected)
                and all(_equal(x, y) for x, y in zip(packed[1], expected)))
    return False


def _root_ok(packed, coeffs):
    root = float(_number(packed))
    if not math.isfinite(root):
        return False
    scale = max(abs(x) for x in coeffs)
    residual = bound = 0.0
    for coeff in reversed(coeffs):
        normalized = coeff / scale
        residual = residual * root + normalized
        bound = bound * abs(root) + abs(normalized)
    return (math.isfinite(residual) and math.isfinite(bound)
            and abs(residual) <= 1e-7 * max(1.0, bound))


def _kill_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL without executing submitted code in this process."""
    process = None
    try:
        if type(task_id) is not str or task_id not in _NAMES or type(code) is not str:
            return "FAIL"
        if len(code) > 1024 * 1024:
            return "FAIL"
        cases = _cases(task_id)
        request = json.dumps({"code": code, "name": _NAMES[task_id],
                              "cases": [_wire(args) for args, _ in cases]},
                             ensure_ascii=True, allow_nan=False).encode("ascii")
        env = os.environ.copy()
        env.update({"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                    "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"})
        # All temporary artifacts are created beside this self-contained file.
        with tempfile.TemporaryDirectory(prefix=".verifier-", dir=os.path.dirname(os.path.abspath(__file__))) as directory:
            with tempfile.TemporaryFile(dir=directory) as output:
                process = subprocess.Popen(
                    [sys.executable, "-I", "-c", _WORKER], stdin=subprocess.PIPE,
                    stdout=output, stderr=subprocess.DEVNULL, cwd=directory,
                    env=env, start_new_session=True,
                )
                try:
                    process.communicate(request, timeout=_TIMEOUT)
                finally:
                    _kill_group(process)
                    process.wait(timeout=2)
                if process.returncode != 0:
                    return "FAIL"
                output.seek(0)
                raw = output.read(_MAX_OUTPUT + 1)
        if len(raw) > _MAX_OUTPUT:
            return "FAIL"
        lines = raw.splitlines()
        if len(lines) != len(cases) + 1 or lines[-1] != b"COMPLETE":
            return "FAIL"
        for line, (args, expected) in zip(lines, cases):
            packed = json.loads(line)
            if task_id == "P032":
                valid = _root_ok(packed, args[0])
            elif task_id == "P002":
                actual = _number(packed)
                valid = 0 <= actual < 1 and math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-12)
            else:
                valid = _equal(packed, expected)
            if not valid:
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
    finally:
        if process is not None:
            try:
                _kill_group(process)
                process.wait(timeout=2)
            except BaseException:
                pass
