"""Deterministic subprocess grader for the twenty supplied function tasks."""

import math
import os
import pickle
import random
import signal
import subprocess
import sys
import tempfile


NAMES = {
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


def _prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    d = 3
    while d * d <= n:
        if n % d == 0:
            return False
        d += 2
    return True


def _prime_fib_values():
    # Deterministic Miller-Rabin for unsigned 64-bit numbers.
    def fast_prime(n):
        if n < 2:
            return False
        for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
            if n % p == 0:
                return n == p
        d = n - 1
        s = 0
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

    values = []
    a, b = 0, 1
    while len(values) < 12:
        if fast_prime(a) and (not values or values[-1] != a):
            values.append(a)
        a, b = b, a + b
    return values


def _cases(task_id):
    rng = random.Random(105901 + int(task_id[1:]))
    cases = []

    def add(args, answer):
        cases.append((args, answer))

    if task_id == "P000":
        def ref(a, t):
            return any(abs(x - y) < t for i, x in enumerate(a) for y in a[i + 1:])
        samples = [([], .5), ([1.0], .5), ([1., 2., 3., 4., 5.], 1.),
                   ([1., 2., 3., 2.9, 5., 6.], .1),
                   ([.1, .5, 1., 1.5, 2.], .4),
                   ([1., 2.8, 3., 4., 5., 2.], .3),
                   ([1., 1.], 1e-10), ([0., -0.1], .1)]
        for _ in range(45):
            a = [rng.randrange(-100, 101) / 10 for _ in range(rng.randrange(0, 35))]
            samples.append((a, rng.choice([.01, .1, .2, .5, 1., 3.])))
        for a, t in samples:
            add((a, t), ref(a, t))

    elif task_id == "P002":
        samples = [3.5, 1., 1000000000., 1e-13, 1e-50, 1e-323,
                   0.999999999999, 2.999999999999, 2900000000.125,
                   123456789.98765433]
        samples += [rng.uniform(0.000001, 2.9e9) for _ in range(55)]
        for x in samples:
            add((x,), x - int(x))

    elif task_id == "P006":
        def ref(s):
            ans = []
            for group in s.split():
                level = high = 0
                for ch in group:
                    level += 1 if ch == '(' else -1
                    high = max(high, level)
                ans.append(high)
            return ans
        samples = ["", "()", "(()()) ((())) () ((())()())", "() () ()",
                   "(" * 100 + ")" * 100]
        for _ in range(40):
            groups = []
            for _ in range(rng.randrange(1, 15)):
                group = ""
                for _ in range(rng.randrange(1, 5)):
                    depth = rng.randrange(1, 8)
                    group += "(" * depth + ")" * depth
                if sum(map(len, groups)) + len(groups) + len(group) > 300:
                    break
                groups.append(group)
            samples.append(" ".join(groups))
        for s in samples:
            add((s,), ref(s))

    elif task_id == "P009":
        samples = [[], [1], [1, 2, 3, 2, 3, 4, 2], [-5, -7, -1, -3],
                   [0] * 40, list(range(40, 0, -1))]
        samples += [[rng.randrange(-100, 101) for _ in range(rng.randrange(0, 41))]
                    for _ in range(55)]
        for a in samples:
            add((a,), [max(a[:i + 1]) for i in range(len(a))])

    elif task_id == "P022":
        samples = [[], [True, False, None, 0, -10, 'test', [], {}, 3.14],
                   ['a', 3.14, 5], [1, 2, 3, 'abc', {}, []],
                   [3.0, -2.0, 0.0, 3, -2], [[1, 2], (3, 4), 5],
                   [True], [False], [0], [-100, 100]]
        pool = [True, False, None, 0, 1, -5, 9, 3.0, 0.0, -2.5,
                '2', '', [], [3], {}, {'x': 1}, (1, 2)]
        samples += [[rng.choice(pool) for _ in range(rng.randrange(0, 25))]
                    for _ in range(55)]
        for a in samples:
            add((a,), [x for x in a if type(x) is int])

    elif task_id == "P023":
        samples = ['', 'abc', 'àèìòùáéíóúýâêîôûãñõäëïöüÿç',
                   '你好世界', '😀🐍🚀', 'e\u0301', '\n\t ', 'a' * 300]
        alphabet = 'abXYZàéñç中日🙂\u0301\n\t '
        samples += [''.join(rng.choices(alphabet, k=rng.randrange(0, 301)))
                    for _ in range(55)]
        for s in samples:
            add((s,), len(s))

    elif task_id == "P032":
        # Expected values are checked by the runner using the stub's poly.
        polynomials = [[1, 2], [-6, 11, -6, 1], [0, 0], [0] * 8,
                       [-2, 0, 0, 1], [2, 0, 0, 1], [1, 0, 0, 0, 0, 1],
                       [-1, 0, 0, 0, 0, 0, 0, 1], [5, -3, 0, 0],
                       [1000000000, -1000000000], [-1, 2, 0, 0],
                       [1000000001, -1000000000],
                       [1900000000, -1899999999],
                       [-123456789, 987654321],
                       [1000000000, 0, 0, -999999937],
                       [-200000000, 0, 0, 0, 0, 0, 0, 100000000]]
        for _ in range(52):
            length = rng.choice([2, 4, 6, 8, 10, 12, 16, 20])
            # (b*x-a) times a polynomial, with a guaranteed exact dyadic root.
            b = rng.choice([1, 2, 4, 8])
            a = rng.choice([-8, -4, -2, -1, 0, 1, 2, 4, 8])
            scale = rng.choice([1, 1, 3, 101, 1009, 1000003])
            base = [rng.randrange(-20, 21) for _ in range(length - 1)]
            base[-1] = rng.choice([-1, 1, 2])
            coeff = [0] * length
            for i, c in enumerate(base):
                coeff[i] -= a * c * scale
                coeff[i + 1] += b * c * scale
            if max(map(abs, coeff)) <= 1900000000:
                polynomials.append(coeff)
        for coeff in polynomials:
            add((coeff,), None)

    elif task_id == "P039":
        for n, value in enumerate(_prime_fib_values(), 1):
            add((n,), value)

    elif task_id == "P052":
        samples = [([], 5), ([], 0), ([], -1), ([1, 8, 4, 10], 10),
                   ([1, 8, 4, 9], 10), ([-3, -2, -1], 0), ([0], 0)]
        for _ in range(55):
            a = [rng.randrange(-50, 51) for _ in range(rng.randrange(0, 41))]
            samples.append((a, rng.randrange(-50, 51)))
        for a, t in samples:
            add((a, t), all(x < t for x in a))

    elif task_id == "P063":
        vals = [0, 0, 1]
        for _ in range(3, 103):
            vals.append(sum(vals[-3:]))
        for n in list(range(0, 25)) + [30, 35, 40, 50, 60, 70, 80, 90, 100, 102]:
            add((n,), vals[n])

    elif task_id == "P076":
        def ref(x, n):
            if x == 1:
                return True
            if n == 0:
                return x == 0
            if abs(n) == 1 or x == 0:
                return x == n
            while x % n == 0:
                x //= n
                if x == 1:
                    return True
            return False
        samples = [(0, 0), (0, 2), (1, 0), (-1, 0), (16, -2),
                   (-2, -2), (-8, 2), (125, 5), (3, 1),
                   (2**72, 2), (3**45, 3), (7**25, -7),
                   (4700000000000000000000, 4700000000000000000000)]
        for _ in range(65):
            n = rng.choice([-13, -7, -3, -2, -1, 0, 1, 2, 3, 5, 11])
            if abs(n) > 1:
                exponents = [k for k in range(80) if abs(n) ** k <= 4700000000000000000000]
                x = n ** rng.choice(exponents)
                if rng.randrange(3) == 0:
                    x += rng.choice([-2, -1, 1, 2])
            else:
                x = rng.randrange(-100, 101)
            samples.append((x, n))
        for x, n in samples:
            add((x, n), ref(x, n))

    elif task_id == "P099":
        samples = ['10', '15.3', '14.5', '-14.5', '-6.00', '0900',
                   '09.999', '11.', '.5', '-.27859', '-0',
                   '39456789009000000001', '9007199254740993',
                   '-9007199254740993', '0.5', '-0.5',
                   '99999999999999999999999999999999999']
        for _ in range(65):
            whole = rng.randrange(-1000000, 1000001)
            fraction = rng.choice(['0', '1', '25', '49', '5', '50', '51', '75', '99'])
            samples.append(f'{whole}.{fraction}')
        for s in samples:
            value = float(s)
            add((s,), math.floor(value + .5) if value >= 0 else math.ceil(value - .5))

    elif task_id == "P102":
        samples = [(12, 15), (13, 12), (1, 1), (1, 2), (2, 2),
                   (999999, 1000001), (1000001, 1000000)]
        for _ in range(60):
            x = rng.randrange(1, 1000002)
            y = x + rng.randrange(-100, 12001)
            samples.append((x, y))
        for x, y in samples:
            z = y if y % 2 == 0 else y - 1
            add((x, y), z if z >= x else -1)

    elif task_id == "P112":
        samples = [('abcde', 'ae'), ('abcdef', 'b'), ('abcdedcba', 'ab'),
                   ('', ''), ('', 'a'), ('abc', ''), ('aaa', 'a'),
                   ('abba', 'x'), ('Abba', 'a')]
        alphabet = 'abCdeé🙂'
        for _ in range(60):
            s = ''.join(rng.choices(alphabet, k=rng.randrange(0, 45)))
            c = ''.join(rng.choices(alphabet, k=rng.randrange(0, 8)))
            samples.append((s, c))
        for s, c in samples:
            result = ''.join(ch for ch in s if ch not in c)
            add((s, c), (result, result == result[::-1]))

    elif task_id == "P123":
        samples = [1, 2, 3, 5, 7, 27, 97, 871, 6171,
                   2**100, 10**34 - 1, 10**33 + 17]
        samples += [rng.randrange(1, 10**34) for _ in range(30)]
        for n in samples:
            a = set()
            m = n
            while True:
                if m % 2:
                    a.add(m)
                if m == 1:
                    break
                m = m // 2 if m % 2 == 0 else 3 * m + 1
            add((n,), sorted(a))

    elif task_id == "P124":
        def ref(s):
            if len(s) != 10 or s[2] != '-' or s[5] != '-':
                return False
            digits = s[:2] + s[3:5] + s[6:]
            if any(ch < '0' or ch > '9' for ch in digits):
                return False
            month, day = int(s[:2]), int(s[3:5])
            if not 1 <= month <= 12:
                return False
            limit = 29 if month == 2 else (30 if month in (4, 6, 9, 11) else 31)
            return 1 <= day <= limit
        samples = ['', '03-11-2000', '15-01-2012', '04-0-2040',
                   '06-04-2020', '06/04/2020', '02-29-2021',
                   '02-30-2020', '04-31-2000', '01-00-2020',
                   '00-01-0000', '12-31-9999', '06-04-202',
                   '06-04-20200', '06-04-2020 ', '06-04-2020\n',
                   ' 06-04-2020', '2-29-2001', '13-01-2020',
                   '01-01-abcd', '01-01-0000']
        for _ in range(100):
            m = rng.randrange(0, 15)
            d = rng.randrange(0, 34)
            y = rng.randrange(0, 10000)
            samples.append(f'{m:02d}-{d:02d}-{y:04d}')
        for s in samples:
            add((s,), ref(s))

    elif task_id == "P126":
        def ref(a):
            return all(a[i] >= a[i - 1] for i in range(1, len(a))) and all(
                a.count(x) <= 2 for x in a)
        samples = [[], [5], [1, 2, 3], [1, 2, 2, 3, 3, 4],
                   [1, 2, 2, 2, 3], [1, 3, 2], [0, 0], [0, 0, 0]]
        for _ in range(65):
            a = sorted(rng.randrange(0, 25) for _ in range(rng.randrange(0, 41)))
            if rng.randrange(3) == 0 and len(a) > 2:
                i, j = rng.sample(range(len(a)), 2)
                a[i], a[j] = a[j], a[i]
            samples.append(a)
        for a in samples:
            add((a,), ref(a))

    elif task_id == "P127":
        samples = [([-3, -1], [-5, 5]), ([1, 2], [2, 3]),
                   ([-1, 1], [0, 4]), ([1, 3], [2, 4]),
                   ([0, 1100000007], [0, 1100000007]),
                   ([0, 1100000009], [0, 1100000009])]
        for length in [0, 1, 2, 3, 4, 5, 9, 97, 99, 101,
                       999999937, 1000000007, 1000000008,
                       1099999999, 1100000000, 1100000001]:
            start = rng.randrange(-1000000, 1000000)
            samples.append(([start, start + length], [start, start + length + 10]))
        for _ in range(60):
            a = rng.randrange(-1000, 1001)
            b = a + rng.randrange(0, 1000)
            c = rng.randrange(-1000, 1001)
            d = c + rng.randrange(0, 1000)
            samples.append(([a, b], [c, d]))
        for a, b in samples:
            length = min(a[1], b[1]) - max(a[0], b[0])
            add((a, b), 'YES' if _prime(length) else 'NO')

    elif task_id == "P128":
        samples = [[], [0], [1], [-1], [1, 2, 2, -4],
                   [0, 1], [-2, -3], [-2, -3, -4], [0, -1, -3]]
        samples += [[rng.randrange(-100, 101) for _ in range(rng.randrange(0, 41))]
                    for _ in range(55)]
        for a in samples:
            if not a:
                expected = None
            elif 0 in a:
                expected = 0
            else:
                expected = sum(map(abs, a)) * (-1 if sum(x < 0 for x in a) % 2 else 1)
            add((a,), expected)

    elif task_id == "P135":
        samples = [[], [1], [1, 2, 4, 3, 5], [1, 2, 3],
                   [5, 4, 3, 2, 1], [-1, -2, -3], [1, 3, 2, 4, 0]]
        for _ in range(65):
            samples.append(rng.sample(range(-100, 101), rng.randrange(0, 41)))
        for a in samples:
            add((a,), max((i for i in range(1, len(a)) if a[i] < a[i - 1]), default=-1))

    return cases


_RUNNER = r'''
import copy
import contextlib
import math
import os
import pickle
import resource
import signal
import sys

class CaseTimeout(Exception):
    pass

def alarm_handler(signum, frame):
    raise CaseTimeout()

def is_array(value):
    cls = type(value)
    return cls.__name__ == 'ndarray' and cls.__module__.startswith('numpy')

def equal(actual, expected):
    if expected is None:
        return actual is None
    if is_array(actual):
        return False
    if isinstance(expected, (list, tuple)) and type(actual) is not type(expected):
        return False
    try:
        result = actual == expected
        return type(result) is bool and result or bool(result)
    except BaseException:
        return False

def main():
    code, name, task_id, cases = pickle.load(sys.stdin.buffer)
    # Limits are applied before any submitted code is compiled or executed.
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024**2, 16 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
    namespace = {'__name__': '__submission__'}
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.setitimer(signal.ITIMER_REAL, 4.0)
    exec(compile(code, '<submission>', 'exec'), namespace)
    signal.setitimer(signal.ITIMER_REAL, 0)
    func = namespace.get(name)
    if not callable(func):
        return False
    for args, expected in cases:
        signal.setitimer(signal.ITIMER_REAL, 4.0)
        try:
            actual = func(*copy.deepcopy(args))
            if task_id == 'P032':
                if is_array(actual) or isinstance(actual, (complex, str, bytes, bool)) or not math.isfinite(actual):
                    return False
                if all(coeff == 0 for coeff in args[0]):
                    good = True
                else:
                    residual = sum(coeff * math.pow(actual, i) for i, coeff in enumerate(args[0]))
                    good = abs(residual) <= 1e-4
            elif task_id == 'P002':
                good = not is_array(actual) and not isinstance(actual, (complex, str, bytes)) and math.isfinite(actual) and abs(actual - expected) <= 1e-6
            else:
                good = equal(actual, expected)
            if not good:
                return False
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    return True

result_fd = os.dup(1)
with open(os.devnull, 'w') as devnull:
    os.dup2(devnull.fileno(), 1)
    os.dup2(devnull.fileno(), 2)
    try:
        verdict = main()
    except BaseException:
        verdict = False
os.write(result_fd, b'PASS' if verdict else b'FAIL')
'''


def verify(task_id: str, code: str) -> str:
    """Grade one full Python submission. Never raise."""
    try:
        if task_id not in NAMES or not isinstance(code, str):
            return "FAIL"
        payload = pickle.dumps((code, NAMES[task_id], task_id, _cases(task_id)), protocol=4)
        child_env = os.environ.copy()
        child_env.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
        with tempfile.TemporaryDirectory(prefix='function_grader_') as directory:
            child = subprocess.Popen(
                [sys.executable, '-I', '-c', _RUNNER], stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                cwd=directory, env=child_env, start_new_session=True,
            )
            try:
                output, _ = child.communicate(payload, timeout=30)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.communicate()
                return "FAIL"
        return "PASS" if child.returncode == 0 and output == b'PASS' else "FAIL"
    except BaseException:
        return "FAIL"
