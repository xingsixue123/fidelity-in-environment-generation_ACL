"""Hidden, subprocess-isolated functional checks for the twenty supplied tasks."""

import json
import math
import os
import random
import select
import signal
import subprocess
import sys
import tempfile


FUNCTIONS = {
    "P000": "has_close_elements", "P002": "truncate_number",
    "P006": "parse_nested_parens", "P009": "rolling_max",
    "P022": "filter_integers", "P023": "strlen",
    "P032": "find_zero", "P039": "prime_fib",
    "P052": "below_threshold", "P063": "fibfib",
    "P076": "is_simple_power", "P099": "closest_integer",
    "P102": "choose_num", "P112": "reverse_delete",
    "P123": "get_odd_collatz", "P124": "valid_date",
    "P126": "is_sorted", "P127": "intersection",
    "P128": "prod_signs", "P135": "can_arrange",
}


def _prime(n):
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
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def _reference(task, args):
    if task == "P000":
        numbers, threshold = args
        return any(abs(a - b) < threshold for i, a in enumerate(numbers)
                   for b in numbers[i + 1:])
    if task == "P002":
        return args[0] - int(args[0])
    if task == "P006":
        return [max((sum(1 if c == '(' else -1 for c in group[:i + 1])
                     for i in range(len(group))), default=0)
                for group in args[0].split()]
    if task == "P009":
        result, current = [], None
        for x in args[0]:
            current = x if current is None else max(current, x)
            result.append(current)
        return result
    if task == "P022":
        return [x for x in args[0] if type(x) is int]
    if task == "P023":
        return len(args[0])
    if task == "P052":
        return all(x < args[1] for x in args[0])
    if task == "P063":
        a, b, c = 0, 0, 1
        if args[0] < 3:
            return (a, b, c)[args[0]]
        for _ in range(3, args[0] + 1):
            a, b, c = b, c, a + b + c
        return c
    if task == "P076":
        x, n = args
        return any(pow(n, k) == x for k in range(150))
    if task == "P099":
        x = float(args[0])
        magnitude = abs(x)
        whole = math.floor(magnitude)
        return (1 if x >= 0 else -1) * (whole + (magnitude - whole >= 0.5))
    if task == "P102":
        x, y = args
        z = y - y % 2
        return z if z >= x else -1
    if task == "P112":
        s, c = args
        t = ''.join(ch for ch in s if ch not in c)
        return (t, t == t[::-1])
    if task == "P123":
        n = args[0]
        odds = set()
        while True:
            if n % 2:
                odds.add(n)
            if n == 1:
                return sorted(odds)
            n = n // 2 if n % 2 == 0 else 3 * n + 1
    if task == "P124":
        d = args[0]
        if (len(d) != 10 or d[2] != '-' or d[5] != '-' or
                any(not ('0' <= d[i] <= '9') for i in (0, 1, 3, 4, 6, 7, 8, 9))):
            return False
        month, day = int(d[:2]), int(d[3:5])
        if month < 1 or month > 12:
            return False
        limit = (29 if month == 2 else 30 if month in (4, 6, 9, 11) else 31)
        return 1 <= day <= limit
    if task == "P126":
        xs = args[0]
        return (all(a <= b for a, b in zip(xs, xs[1:])) and
                all(xs.count(v) <= 2 for v in xs))
    if task == "P127":
        a, b = args
        length = min(a[1], b[1]) - max(a[0], b[0])
        return 'YES' if _prime(length) else 'NO'
    if task == "P128":
        xs = args[0]
        if not xs:
            return None
        if 0 in xs:
            return 0
        return sum(abs(x) for x in xs) * (-1 if sum(x < 0 for x in xs) % 2 else 1)
    if task == "P135":
        xs = args[0]
        return max((i for i in range(1, len(xs)) if xs[i] < xs[i - 1]), default=-1)
    raise ValueError(task)


def _fib_primes():
    a, b, found = 0, 1, []
    while len(found) < 12:
        a, b = b, a + b
        if _prime(a):
            found.append(a)
    return found


def _polynomials():
    out = [
        [1, 2], [-6, 11, -6, 1], [0, 0], [0] * 8,
        [0, 0, 0, 0], [1, 0, 0, 0, 0, 0, 0, 1],
        [-1, 0, 0, 0, 0, 0, 0, 1], [1000000000, 1000000000],
        [1, -2000000000], [1999999973, -1999999971],
        [0, 1900000000, -1900000000, 0],
        [17, -17, 0, 0], [1000000007, -1000000007, 0, 0],
    ]
    rng = random.Random(32032)
    for degree in (3, 5, 7, 9, 11, 15, 19):
        for root in (-1, 0, 1):
            q = [rng.randint(-2000, 2000) for _ in range(degree)]
            if q[-1] == 0:
                q[-1] = 17
            # (x-root) * q(x), in ascending coefficient order.
            xs = [0] * (degree + 1)
            for i, coeff in enumerate(q):
                xs[i] -= root * coeff
                xs[i + 1] += coeff
            out.append(xs)
    return out


def _cases(task):
    rng = random.Random(62000 + int(task[1:]))
    if task == "P000":
        cases = [([], .5), ([1.0], .5), ([1., 2., 3., 4., 5.], 1.),
                 ([1., 2., 3., 2.9, 5., 6.], .1),
                 ([.1, .5, 1., 1.5, 2.], .4),
                 ([1., 2.8, 3., 4., 5., 2.], .3),
                 ([9., -9., 9.], .0001), ([-.5, .4], .9)]
        cases += [([float(x) for x in rng.sample(range(-100, 101), 30)],
                   rng.choice((.5, 1., 2., 3.))) for _ in range(6)]
        return cases
    if task == "P002":
        return [(x,) for x in (.5, 3.5, 1., 1000000000., 1e-13, 1e-30,
                              1e-100, 1e-323, 2.9e9 + .125, 12.9999999,
                              100.0001, .0000007)]
    if task == "P006":
        groups = ['()', '(())', '((()))', '(()())', '()()()']
        cases = [('',), ('()',), ('(()()) ((())) () ((())()())',)]
        for _ in range(10):
            gs = []
            for _ in range(rng.randint(1, 12)):
                depth = rng.randint(1, 10)
                gs.append('(' * depth + ')' * depth if rng.random() < .6 else rng.choice(groups))
            cases.append((' '.join(gs),))
        return cases
    if task == "P009":
        cases = [([],), ([1, 2, 3, 2, 3, 4, 2],), ([-4, -3, -10, -1],),
                 ([7] * 20,), ([100, -1, 99, 101, 0],)]
        cases += [(rng.choices(range(-50, 51), k=40),) for _ in range(8)]
        return cases
    if task == "P022":
        return [([],), ([True, False, None, 0, -10, 'test', [], {}, 3.14],),
                ([1, 2, 3., 4, [5], {'a': 6}, 0],),
                ([[], {}, None, False],), ([10**30, -10**30, 0.0, True],),
                ([3.0, 3, '3', 3.14, False],)]
    if task == "P023":
        return [(s,) for s in ('', 'abc', 'àèìòùáéíóúýâêîôûãñõäëïöüÿç',
                              '🐍🐍🐍', 'a\n\tb', 'é' * 150, 'x' * 300,
                              'e\u0301', '🙂é中' * 50)]
    if task == "P032":
        return [(x,) for x in _polynomials()]
    if task == "P039":
        return [(i,) for i in range(1, 13)]
    if task == "P052":
        return [([], 5), ([], 0), ([], -1), ([1, 8, 4, 10], 10),
                ([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5),
                ([-10, -9, -8], -7), ([0], 0), ([999999], 1000000),
                ([rng.randint(-50, 50) for _ in range(40)], 25)]
    if task == "P063":
        return [(i,) for i in (0, 1, 2, 3, 4, 5, 8, 10, 20, 50, 70, 100, 102)]
    if task == "P076":
        return [(x, n) for x, n in ((0, 0), (0, 2), (1, 0), (-1, 0),
                (16, -2), (-2, -2), (-8, 2), (125, 5), (124, 5),
                (1, -123), (-1, -1), (0, -1), (2**72, 2),
                (2**72 + 1, 2), (3**45, 3), (3**45 - 1, 3),
                (10**21, 10), (10**21 + 1, 10), (-3**45, -3),
                (5, 1), (1, 1), (100, 0))]
    if task == "P099":
        return [(s,) for s in ('10', '15.3', '14.5', '-14.5', '-6.00',
                '0900', '09.999', '11.', '.5', '-.27859', '-0',
                '-0.5', '-1.5', '2.4999999', '2.5000001',
                '39456789009000000001', '-39456789009000000001',
                '123456789012345678901234567890', '999999.5')]
    if task == "P102":
        return [(x, y) for x, y in ((12, 15), (13, 12), (1, 1), (1, 2),
                (2, 2), (3, 3), (1000000, 1000001), (999999, 1000001),
                (10, 9), (1, 12000), (999001, 1000001))]
    if task == "P112":
        return [(s, c) for s, c in (('abcde', 'ae'), ('abcdef', 'b'),
                ('abcdedcba', 'ab'), ('', ''), ('', 'a'), ('abc', ''),
                ('aaaa', 'a'), ('abccba', 'z'), ('Aba', 'b'),
                ('éaé', 'a'), ('abacaba', 'abc'), ('xyzxyz', 'yx'))]
    if task == "P123":
        return [(n,) for n in (1, 2, 3, 5, 7, 27, 97, 871, 6171,
                              2**100, 2**113 - 1, 10**34, 999999937)]
    if task == "P124":
        return [(s,) for s in ('', '03-11-2000', '15-01-2012',
                '04-0-2040', '06-04-2020', '06/04/2020', '02-29-2021',
                '02-30-2024', '02-00-2024', '04-30-0000', '04-31-2020',
                '12-31-9999', '00-01-2000', '13-01-2000',
                '06-04-202', '06-04-20200', '06-04-2020 ',
                '06-04-2020\n', '2-29-2001', '01-01-0000',
                '11-31-2020', '09-30-2020', 'ab-cd-efgh')]
    if task == "P126":
        cases = [([],), ([5],), ([1, 2, 2, 3, 3, 4],),
                 ([1, 2, 2, 2, 3],), ([1, 3, 2, 4],),
                 ([0, 0],), ([0, 0, 0],), ([5, 4],),
                 ([1, 1, 2, 2, 3, 3],)]
        cases += [(sorted(rng.choices(range(30), k=30)),) for _ in range(5)]
        return cases
    if task == "P127":
        return [(a, b) for a, b in (
            ([1, 2], [2, 3]), ([-1, 1], [0, 4]),
            ([-3, -1], [-5, 5]), ([0, 2], [0, 2]),
            ([0, 3], [0, 3]), ([0, 4], [0, 4]),
            ([0, 5], [0, 5]), ([0, 0], [0, 0]),
            ([5, 10], [1, 4]), ([0, 1000000007], [0, 1000000007]),
            ([0, 1000000008], [0, 1000000008]),
            ([0, 1000000009], [0, 1000000009]),
            ([-1000000000, 1000000009], [0, 1000000009]),
            ([0, 1100000000], [0, 1100000000]),
            ([3, 20], [10, 17]))]
    if task == "P128":
        return [(xs,) for xs in ([], [0], [0, 1], [1, 2, 2, -4],
                [-1], [-1, -2], [-1, -2, -3], [1, 2, 3],
                [10**20, -10**20], [0, -5, 7], [1] * 40)]
    if task == "P135":
        cases = [([],), ([1],), ([1, 2, 4, 3, 5],), ([1, 2, 3],),
                 ([5, 4, 3, 2, 1],), ([1, 3, 2, 4, 0],),
                 ([0, -1, 1, -2, 2],)]
        cases += [(rng.sample(range(-100, 101), 40),) for _ in range(7)]
        return cases
    raise ValueError(task)


_WORKER = r'''
import json, math, os, resource, sys

resource.setrlimit(resource.RLIMIT_AS, (4 * 1024**3, 4 * 1024**3))
resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024**2, 16 * 1024**2))

source_path, function_name = sys.argv[1:3]
protocol_out = os.dup(1)
protocol_in = os.fdopen(os.dup(0), 'rb', buffering=0)
null_fd = os.open(os.devnull, os.O_RDWR)
os.dup2(null_fd, 0)
os.dup2(null_fd, 1)
os.dup2(null_fd, 2)
sys.stdin = open(os.devnull)
sys.stdout = open(os.devnull, 'w')
sys.stderr = open(os.devnull, 'w')

def send(s):
    os.write(protocol_out, (s + '\n').encode())

try:
    with open(source_path, 'r', encoding='utf-8') as f:
        code = f.read()
    namespace = {'__name__': '__main__', '__file__': source_path}
    exec(compile(code, source_path, 'exec'), namespace)
    function = namespace.get(function_name)
    if not callable(function):
        raise TypeError('missing function')
    send('R')
except BaseException:
    send('E')
    sys.exit(0)

while True:
    raw = protocol_in.readline()
    if not raw:
        break
    try:
        item = json.loads(raw)
        args = item['args']
        value = function(*args)
        mode = item['mode']
        if mode == 'root':
            ok = (not isinstance(value, bool) and math.isfinite(value) and
                  abs(sum(c * math.pow(value, i) for i, c in enumerate(args[0]))) <= 1e-4)
        elif mode == 'tolerance':
            ok = math.isfinite(value) and abs(value - item['expected']) <= 1e-6
        else:
            expected = item['expected']
            if mode == 'list':
                ok = type(value) is list and bool(value == expected)
            elif mode == 'tuple':
                ok = type(value) is tuple and bool(value == tuple(expected))
            elif mode == 'none':
                ok = value is None
            else:
                ok = bool(value == expected)
        send('P' if ok else 'F')
    except BaseException:
        send('F')
'''


def _read_line(proc, timeout):
    ready, _, _ = select.select([proc.stdout], [], [], timeout)
    if not ready:
        return None
    line = proc.stdout.readline()
    return line.decode('ascii', errors='replace').strip() if line else None


def verify(task_id: str, code: str) -> str:
    """Return PASS iff the submitted program passes this task's hidden inputs."""
    proc = None
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str):
            return 'FAIL'
        cases = _cases(task_id)
        primes = _fib_primes() if task_id == 'P039' else None
        with tempfile.TemporaryDirectory(prefix='function_grader_') as tmp:
            source_path = os.path.join(tmp, 'submission.py')
            with open(source_path, 'w', encoding='utf-8') as f:
                f.write(code)
            child_env = os.environ.copy()
            child_env.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1',
                             MKL_NUM_THREADS='1')
            proc = subprocess.Popen(
                [sys.executable, '-I', '-u', '-c', _WORKER,
                 source_path, FUNCTIONS[task_id]],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, cwd=tmp, start_new_session=True,
                env=child_env,
            )
            if _read_line(proc, 4.0) != 'R':
                return 'FAIL'
            for index, args in enumerate(cases):
                if task_id == 'P032':
                    mode, expected = 'root', None
                elif task_id == 'P002':
                    mode, expected = 'tolerance', _reference(task_id, args)
                else:
                    expected = primes[index] if primes is not None else _reference(task_id, args)
                    mode = ('none' if expected is None else
                            'list' if isinstance(expected, list) else
                            'tuple' if isinstance(expected, tuple) else 'scalar')
                message = json.dumps({'args': args, 'expected': expected, 'mode': mode},
                                     ensure_ascii=True, separators=(',', ':')) + '\n'
                proc.stdin.write(message.encode('ascii'))
                proc.stdin.flush()
                if _read_line(proc, 4.0) != 'P':
                    return 'FAIL'
            return 'PASS'
    except BaseException:
        return 'FAIL'
    finally:
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            except BaseException:
                pass
            try:
                proc.wait(timeout=0.5)
            except BaseException:
                pass
            for stream in (proc.stdin, proc.stdout):
                try:
                    stream.close()
                except BaseException:
                    pass
