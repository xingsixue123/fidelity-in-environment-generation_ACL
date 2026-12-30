"""Deterministic hidden tests with isolated, per-input execution deadlines.

Only verify(task_id, code) is the public API. No submission is executed in
this process. See DECISIONS.md for the domains and execution policy.
"""

import functools
import json
import math
import os
import random
import select
import signal
import subprocess
import sys
import tempfile
import time


_NAMES = {
    "P000": "has_close_elements", "P002": "truncate_number",
    "P006": "parse_nested_parens", "P009": "rolling_max",
    "P022": "filter_integers", "P023": "strlen", "P032": "find_zero",
    "P039": "prime_fib", "P052": "below_threshold", "P063": "fibfib",
    "P076": "is_simple_power", "P099": "closest_integer",
    "P102": "choose_num", "P112": "reverse_delete",
    "P123": "get_odd_collatz", "P124": "valid_date", "P126": "is_sorted",
    "P127": "intersection", "P128": "prod_signs", "P135": "can_arrange",
}
_SECONDS = 4.0


def _prime(n):
    """Deterministic Miller-Rabin for the (less than 2**64) test domain."""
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


@functools.lru_cache(maxsize=1)
def _prime_fibs():
    out = []
    a, b = 0, 1
    while len(out) < 12:
        if _prime(a):
            out.append(a)
        a, b = b, a + b
    return out


def _collatz(n):
    odds = []
    for steps in range(10000):
        if n % 2:
            odds.append(n)
        if n == 1:
            return sorted(odds), steps
        n = 3 * n + 1 if n % 2 else n // 2
    raise ValueError("test trajectory did not terminate")


def _reference(task, args):
    if task == "P000":
        a, t = args
        return any(abs(x - y) < t for i, x in enumerate(a) for y in a[i + 1:])
    if task == "P002":
        return args[0] - int(args[0])
    if task == "P006":
        result = []
        for group in args[0].split():
            depth = peak = 0
            for c in group:
                depth += 1 if c == "(" else -1
                peak = max(peak, depth)
            result.append(peak)
        return result
    if task == "P009":
        return [max(args[0][:i + 1]) for i in range(len(args[0]))]
    if task == "P022":
        return [v for v in args[0] if type(v) is int]
    if task == "P023":
        return len(args[0])
    if task == "P032":
        return None  # The immutable input is the residual oracle.
    if task == "P039":
        return _prime_fibs()[args[0] - 1]
    if task == "P052":
        return all(v < args[1] for v in args[0])
    if task == "P063":
        seq = [0, 0, 1]
        for _ in range(3, args[0] + 1):
            seq.append(sum(seq[-3:]))
        return seq[args[0]]
    if task == "P076":
        x, n = args
        if x == 1:
            return True
        if n in (0, 1, -1):
            return x in ({0, 1} if n == 0 else {1} if n == 1 else {-1, 1})
        value = 1
        while abs(value) <= abs(x):
            if value == x:
                return True
            value *= n
        return False
    if task == "P099":
        value = float(args[0])
        whole = int(value)
        return whole + (1 if value > 0 else -1) if abs(value - whole) >= .5 else whole
    if task == "P102":
        x, y = args
        even = y - y % 2
        return even if even >= x else -1
    if task == "P112":
        s, c = args
        s = "".join(v for v in s if v not in c)
        return s, s == s[::-1]
    if task == "P123":
        return _collatz(args[0])[0]
    if task == "P124":
        date = args[0]
        if len(date) != 10 or date[2] != "-" or date[5] != "-":
            return False
        digits = date[:2] + date[3:5] + date[6:]
        if any(c not in "0123456789" for c in digits):
            return False
        month, day = int(date[:2]), int(date[3:5])
        return 1 <= month <= 12 and 1 <= day <= (29 if month == 2 else 30 if month in (4, 6, 9, 11) else 31)
    if task == "P126":
        a = args[0]
        return a == sorted(a) and all(a.count(v) <= 2 for v in a)
    if task == "P127":
        a, b = args
        return "YES" if _prime(min(a[1], b[1]) - max(a[0], b[0])) else "NO"
    if task == "P128":
        a = args[0]
        if not a:
            return None
        sign = 1
        for v in a:
            sign *= (v > 0) - (v < 0)
        return sign * sum(abs(v) for v in a)
    if task == "P135":
        return max((i for i in range(1, len(args[0])) if args[0][i] < args[0][i - 1]), default=-1)
    raise ValueError(task)


def _multiply(a, b):
    c = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            c[i + j] += x * y
    return c


@functools.lru_cache(maxsize=20)
def _suite(task):
    """Construct fixed cases and compute expectations before candidate execution."""
    rng = random.Random(731991 + int(task[1:]))
    inputs = []

    def add(*args):
        inputs.append(args)

    if task == "P000":
        for a, t in [([], 1.), ([1.], .5), ([1., 2., 3.], .5),
                     ([1., 2.8, 3., 4., 5., 2.], .3),
                     ([1., 2., 3., 4., 5.], 1.),
                     ([1., 2., 3., 2.9, 5., 6.], .1),
                     ([.1, .5, 1., 1.5, 2.], .4),
                     ([0., 0.], 1e-15), ([-10., -9.], 1.),
                     ([100., -100., 100.0001], .001)]:
            add(a, t)
        for gap in (.125, .5, 1., 8.):
            for t in (math.nextafter(gap, 0.), gap, math.nextafter(gap, math.inf)):
                add([0., gap], t)
        for _ in range(80):
            add([rng.randint(-100, 100) / 8 for _ in range(rng.randrange(41))], rng.choice([.01, .125, .5, 1., 5.]))
    elif task == "P002":
        for x in [3.5, 1., 1e9, .1, .9999999, 12.999, 123456789.625,
                  2900000000.75, 1e-7, 1e-13, 1e-100, 1e-300, 1e-323,
                  math.nextafter(1., 0.), math.nextafter(2., math.inf)]:
            add(x)
        for _ in range(70):
            add(rng.uniform(.0001, 2.9e9))
    elif task == "P006":
        for s in ["", "()", "()()()", "(())", "(()()) ((())) () ((())()())",
                  "()(()) (()(())) (()())", "(" * 100 + ")" * 100]:
            add(s)
        def group(pairs):
            s, depth, opened = "", 0, 0
            while len(s) < 2 * pairs:
                if opened < pairs and (depth == 0 or rng.random() < .55):
                    s += "("
                    depth += 1
                    opened += 1
                else:
                    s += ")"
                    depth -= 1
            return s
        for _ in range(70):
            add(" ".join(group(rng.randint(1, 20)) for _ in range(rng.randint(1, 6))))
    elif task == "P009":
        for a in [[], [1], [-5], [-5, -9, -1, -3], [1, 2, 3, 2, 3, 4, 2],
                  [8, 7, 6, 5], [2, 2, 2], [0, -1, 1, 0], [10**18, -10**18, 10**18 + 1]]:
            add(a)
        for _ in range(80):
            add([rng.randint(-100, 100) for _ in range(rng.randrange(41))])
    elif task == "P022":
        for a in [[], [True, False, None, 0, -10, "test", [], {}, 3.14],
                  [1., 3., -2., False, True], [1, [2, 3], {"a": 4}, "5", 6],
                  ["a", 3.14, 5], [1, 2, 3, "abc", {}, []], [2**70, -2**70]]:
            add(a)
        pool = [True, False, None, 3., -1., .5, "", "123", [], [1], {}, {"x": 2}, 0, 1, -9, 45]
        for _ in range(80):
            add([rng.choice(pool) for _ in range(rng.randrange(41))])
    elif task == "P023":
        for s in ["", "abc", "àèìòùáéíóúýâêîôûãñõäëïöüÿç", "e\u0301", "👩\u200d💻", "\0\n\t", " a ", "汉字🙂"]:
            add(s)
        alphabet = "abcXYZ 012\n\t\0àéñö漢字🙂\u0301"
        for _ in range(70):
            add("".join(rng.choice(alphabet) for _ in range(rng.randrange(301))))
    elif task == "P032":
        for a in [[1, 2], [0, 0], [0] * 8, [0, 1], [2, -1], [-9, 0, 1, 0],
                  [4, -4, 1, 0], [0, 0, 0, 2], [6, -5, -2, 1],
                  [17, 1900000000], [-1900000000, 1900000000],
                  [-1, 1, 0, 0, 0, 0]]:
            add(a)
        # Integer factors supply known representable roots even with large,
        # repeated, or leading-zero coefficients. Every list has even length.
        for _ in range(35):
            degree = rng.choice([3, 5, 7, 9, 11, 15, 19])
            q = [rng.randint(-1000, 1000) for _ in range(degree)]
            q[-1] = rng.choice([-1, 1]) * rng.randint(1, 1000)
            p = _multiply([rng.choice([-1, 0, 1]), 1], q)
            scale = rng.choice([1, 101, 100003, 500009])
            add([v * scale for v in p])
        for roots in [(-2, 0, 2), (-1, 1, 1), (-2, -1, 1), (0, 1, 2), (-1, -1, 1, 1, 1)]:
            p = [1]
            for r in roots:
                p = _multiply(p, [-r, 1])
            for scale in (1, 100000003):
                add([v * scale for v in p])
        for _ in range(25):
            count = rng.choice([2, 4, 6, 8, 10])
            a = [rng.randint(-8, 8) for _ in range(count)]
            a[-1] = rng.choice([-3, -1, 1, 3])
            add(a)
    elif task == "P039":
        for n in [1, 2, 3, 4, 5, 12, 10, 11, 6, 7, 8, 9, 3, 1]:
            add(n)
    elif task == "P052":
        for a, t in [([], 5), ([], 0), ([], -1), ([1, 8, 4, 10], 10),
                     ([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5),
                     ([-9, -3], -2), ([-9, -3], -3), ([0], 0)]:
            add(a, t)
        for _ in range(80):
            a = [rng.randint(-50, 50) for _ in range(rng.randrange(41))]
            add(a, rng.choice([rng.randint(-60, 60), max(a, default=0), max(a, default=0) + 1]))
    elif task == "P063":
        for n in [0, 1, 2, 5, 8, 102, 100, 99] + list(range(3, 40)) + [50, 75, 101]:
            add(n)
    elif task == "P076":
        for x in range(-12, 17):
            for n in range(-4, 5):
                add(x, n)
        for base in [-17, -5, -3, -2, 2, 3, 5, 10, 17, 99991, 2**53 + 1]:
            for power in range(1, 73):
                value = base**power
                if abs(value) > 2**72:
                    break
                for delta in (-1, 0, 1):
                    add(value + delta, base)
        for n in [2**72, -(2**72), 10**20 + 3]:
            add(n, n)
            add(1, n)
            add(n - 1, n)
    elif task == "P099":
        for s in ["10", "15.3", "14.5", "-14.5", "2.5", "-2.5", "0", "-0",
                  ".5", "-.5", "-.27859", "11.", "-6.00", "0900", "09.999",
                  "39456789009000000001", "-39456789009000000001", "9007199254740993",
                  "0." + "0" * 200 + "1", "-7." + "9" * 200,
                  ".49999999999999994", ".5000000000000001"]:
            add(s)
        for n in range(-25, 26):
            for frac in ("00", "1", "49", "5", "50", "51", "99"):
                add(str(n) + "." + frac)
    elif task == "P102":
        for x in range(1, 22):
            for y in range(1, 22):
                add(x, y)
        for _ in range(70):
            x = rng.randint(12001, 988001)
            add(x, x + rng.randint(-12000, 12000))
        add(999999, 1000001)
        add(1000001, 1000001)
    elif task == "P112":
        for s, c in [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
                     ("", ""), ("", "abc"), ("abc", ""), ("a", "a"),
                     ("ababa", "aa"), ("Aa", "a"), ("àéà", "é"),
                     ("abcabc", "ab"), ("a b a", " "), ("a.b[a", ".["), ("🙂x🙂", "x")]:
            add(s, c)
        alphabet = "abcdeAB 012àé🙂.[]"
        for _ in range(90):
            s = "".join(rng.choice(alphabet) for _ in range(rng.randrange(151)))
            if rng.random() < .3:
                s += s[::-1]
            add(s, "".join(rng.choice(alphabet) for _ in range(rng.randrange(12))))
    elif task == "P123":
        for n in [1, 2, 3, 5, 6, 7, 27, 97, 871, 6171, 77031, 837799,
                  2**100, 2**100 + 1, 10**30, 10**34, 9515975031295354085126368629832887]:
            if _collatz(n)[1] <= 961:
                add(n)
        for n in range(1, 81):
            add(n)
        for _ in range(40):
            n = rng.randrange(2**53, 10**34)
            if _collatz(n)[1] <= 961:
                add(n)
    elif task == "P124":
        for s in ["", "03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020", "06/04/2020",
                  "02-29-2021", "2-29-2001", "06-04-202", "06-04-20200", "06-04-2020 ",
                  " 06-04-2020", "06-04-2020\n", "06-04-20a0", "06--4-2020", "06-04--020",
                  "06-04-+020", "aa-bb-cccc", "01-01-0000", "12-31-9999", "2020-06-04",
                  "06_04_2020", "06-04-2020\0"]:
            add(s)
        for month in range(14):
            for day in (0, 1, 28, 29, 30, 31, 32):
                for year in (0, 1900, 2000, 2021):
                    add(f"{month:02d}-{day:02d}-{year:04d}")
    elif task == "P126":
        for a in [[], [5], [0, 0], [0, 0, 0], [1, 2, 2, 3, 3, 4],
                  [1, 2, 2, 2, 3, 4], [1, 3, 2, 4, 5], [3, 2, 1], [1, 2, 1],
                  [1, 1, 2, 2, 3, 3], [10**18, 10**18 + 1]]:
            add(a)
        for _ in range(100):
            a = [rng.randrange(21) for _ in range(rng.randrange(41))]
            if rng.random() < .65:
                a.sort()
            add(a)
    elif task == "P127":
        for a, b in [([1, 2], [2, 3]), ([-1, 1], [0, 4]), ([-3, -1], [-5, 5]),
                     ([0, 2], [0, 2]), ([0, 1], [0, 1]), ([0, 0], [0, 0]),
                     ([0, 10], [11, 20]), ([10, 20], [-4, 2])]:
            add(a, b)
        for length in [2, 3, 4, 9, 25, 49, 97, 121, 561, 1105, 1729,
                       999983, 1000000007, 1000000009, 1100000000, 32749**2]:
            add([-100, length + 100], [0, length])
            add([0, length], [-100, length + 100])
        for _ in range(100):
            a, b = sorted(rng.sample(range(-100, 101), 2)), sorted(rng.sample(range(-100, 101), 2))
            add(a, b)
    elif task == "P128":
        for a in [[], [0], [1, 2, 2, -4], [0, 1], [-1], [-1, -2], [-1, -2, -3],
                  [-1, 0, -2], [2, 3, 4], [10**20, -10**20, -1]]:
            add(a)
        for _ in range(100):
            add([rng.randint(-20, 20) for _ in range(rng.randrange(41))])
    elif task == "P135":
        for a in [[], [7], [1, 2, 4, 3, 5], [1, 2, 3], [4, 3, 2, 1],
                  [3, 1, 4, 2, 5], [-1, -3, -2], [0, -1], [2, 1]]:
            add(a)
        for _ in range(100):
            a = rng.sample(range(-100, 101), rng.randrange(41))
            if rng.random() < .25:
                a.sort()
            add(a)
    else:
        raise ValueError(task)
    # JSON transports tuples as arrays; the worker explicitly reconstructs
    # the sole tuple expectation (P112). Inputs are all JSON-native values.
    return [(args, _reference(task, args)) for args in inputs]


_WORKER = r'''
import decimal
import json
import math
import numbers
import os
import resource
import signal
import sys
import types

def run():
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024**2, 8 * 1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    payload = json.loads(sys.stdin.buffer.read())
    # Keep protocol output separate from Python prints and raw fd writes.
    channel = os.fdopen(os.dup(1), 'wb', buffering=0)
    null = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(null, fd)
    if null > 2:
        os.close(null)
    sys.stdin = open(os.devnull, 'r')
    sys.stdout = open(os.devnull, 'w')
    sys.stderr = open(os.devnull, 'w')
    sys.argv = ['submission.py']

    def timeout(signum, frame):
        os._exit(124)

    def arm():
        signal.signal(signal.SIGALRM, timeout)
        signal.setitimer(signal.ITIMER_REAL, 4.0)

    def same(got, expected):
        if expected is None:
            return got is None
        if type(expected) in (list, tuple):
            return type(got) is type(expected) and len(got) == len(expected) and all(same(x, y) for x, y in zip(got, expected))
        return bool(got == expected)

    module = types.ModuleType('__main__')
    module.__file__ = os.path.join(os.getcwd(), 'submission.py')
    module.__package__ = None
    sys.modules['__main__'] = module
    arm()
    exec(compile(payload['code'], module.__file__, 'exec', dont_inherit=True), module.__dict__)
    fn = module.__dict__.get(payload['name'])
    if not callable(fn):
        return
    signal.setitimer(signal.ITIMER_REAL, 0)
    channel.write(b'READY\n')
    for args, expected in payload['tests']:
        # A separate copy survives submissions that change coefficient lists.
        coefficients = list(args[0]) if payload['task'] == 'P032' else None
        if payload['task'] == 'P112':
            expected = tuple(expected)
        arm()
        got = fn(*args)
        if payload['task'] == 'P032':
            ok = isinstance(got, (numbers.Real, decimal.Decimal)) and math.isfinite(got)
            if ok:
                residual = sum([c * math.pow(got, i) for i, c in enumerate(coefficients)])
                ok = abs(residual) <= 1e-4
        elif payload['task'] == 'P002':
            ok = bool(abs(got - expected) <= 1e-6)
        else:
            ok = same(got, expected)
        signal.setitimer(signal.ITIMER_REAL, 0)
        if not ok:
            channel.write(b'FAIL\n')
            return
        channel.write(b'OK\n')
    channel.write(b'DONE\n')
    # Candidate atexit hooks and lingering threads cannot delay shutdown.
    os._exit(0)

try:
    run()
except BaseException:
    pass
os._exit(1)
'''


def _line(proc, buffered, seconds):
    deadline = time.monotonic() + seconds
    while b"\n" not in buffered:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        ready, _, _ = select.select([proc.stdout], [], [], remaining)
        if not ready:
            raise TimeoutError
        chunk = os.read(proc.stdout.fileno(), 4096)
        if not chunk:
            raise EOFError
        buffered += chunk
        if len(buffered) > 65536:
            raise ValueError("invalid worker response")
    line, buffered = buffered.split(b"\n", 1)
    return line, buffered


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; syntax errors, exceptions and timeouts are FAIL."""
    proc = None
    directory = None
    try:
        if not isinstance(task_id, str) or task_id not in _NAMES or not isinstance(code, str):
            return "FAIL"
        tests = _suite(task_id)
        payload = json.dumps({"task": task_id, "name": _NAMES[task_id], "code": code, "tests": tests}, ensure_ascii=True).encode()
        directory = tempfile.TemporaryDirectory(prefix="grader-", dir=os.path.dirname(os.path.abspath(__file__)))
        env = os.environ.copy()
        for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            env[key] = "1"
        proc = subprocess.Popen([sys.executable, "-I", "-u", "-c", _WORKER],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, cwd=directory.name,
                                env=env, start_new_session=True)
        proc.stdin.write(payload)
        proc.stdin.close()
        buffered = b""
        line, buffered = _line(proc, buffered, _SECONDS)
        if line != b"READY":
            return "FAIL"
        for _ in tests:
            line, buffered = _line(proc, buffered, _SECONDS)
            if line != b"OK":
                return "FAIL"
        line, buffered = _line(proc, buffered, _SECONDS)
        if line != b"DONE" or buffered:
            return "FAIL"
        return "PASS" if proc.wait(timeout=_SECONDS) == 0 else "FAIL"
    except BaseException:
        return "FAIL"
    finally:
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except BaseException:
                pass
            try:
                proc.wait(timeout=1)
            except BaseException:
                pass
            for pipe in (proc.stdin, proc.stdout):
                try:
                    pipe.close()
                except BaseException:
                    pass
        if directory is not None:
            try:
                directory.cleanup()
            except BaseException:
                pass
