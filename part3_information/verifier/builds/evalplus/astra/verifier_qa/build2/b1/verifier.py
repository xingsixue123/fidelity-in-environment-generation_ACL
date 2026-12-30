"""Deterministic hidden tests; candidate code runs only in a child interpreter."""

import functools
import itertools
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
_LIMIT = 4.0
_HERE = os.path.dirname(os.path.abspath(__file__))


def _prime(n):
    if n < 2:
        return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        s += 1
        d //= 2
    # Deterministic Miller--Rabin witnesses for unsigned 64-bit integers.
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


def _collatz(n):
    odd = []
    steps = 0
    while True:
        if n % 2:
            odd.append(n)
        if n == 1:
            return sorted(odd), steps
        n = 3 * n + 1 if n % 2 else n // 2
        steps += 1
        if steps > 961:
            return None, steps


def _power(x, n):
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


def _date(s):
    if len(s) != 10 or s[2] != "-" or s[5] != "-":
        return False
    digits = s[:2] + s[3:5] + s[6:]
    if not all("0" <= c <= "9" for c in digits):
        return False
    m, d = int(s[:2]), int(s[3:5])
    return 1 <= m <= 12 and 1 <= d <= (
        29 if m == 2 else 30 if m in (4, 6, 9, 11) else 31
    )


def _expected(task, args):
    a = args[0]
    if task == "P000":
        return any(abs(x - y) < args[1] for x, y in itertools.combinations(a, 2))
    if task == "P002":
        return a - int(a)
    if task == "P006":
        out = []
        for group in a.split():
            depth = peak = 0
            for c in group:
                depth += 1 if c == "(" else -1
                peak = max(peak, depth)
            out.append(peak)
        return out
    if task == "P009":
        return [max(a[:i]) for i in range(1, len(a) + 1)]
    if task == "P022":
        return [x for x in a if type(x) is int]
    if task == "P023":
        return len(a)
    if task == "P032":
        return None  # Checked by the residual, never by a stored root.
    if task == "P039":
        return (2, 3, 5, 13, 89, 233, 1597, 28657, 514229,
                433494437, 2971215073, 99194853094755497)[a - 1]
    if task == "P052":
        return all(x < args[1] for x in a)
    if task == "P063":
        seq = [0, 0, 1]
        for _ in range(3, a + 1):
            seq.append(sum(seq[-3:]))
        return seq[a]
    if task == "P076":
        return _power(*args)
    if task == "P099":
        f = float(a)
        i = int(f)
        return i + (1 if f > 0 else -1) if abs(f - i) >= 0.5 else i
    if task == "P102":
        y = args[1] - args[1] % 2
        return y if y >= a else -1
    if task == "P112":
        s = "".join(c for c in a if c not in args[1])
        return (s, s == s[::-1])
    if task == "P123":
        return _collatz(a)[0]
    if task == "P124":
        return _date(a)
    if task == "P126":
        return all(x <= y for x, y in zip(a, a[1:])) and all(a.count(x) <= 2 for x in a)
    if task == "P127":
        length = min(a[1], args[1][1]) - max(a[0], args[1][0])
        return "YES" if _prime(length) else "NO"
    if task == "P128":
        if not a:
            return None
        if 0 in a:
            return 0
        return sum(abs(x) for x in a) * (-1 if sum(x < 0 for x in a) % 2 else 1)
    if task == "P135":
        return max((i for i in range(1, len(a)) if a[i] < a[i - 1]), default=-1)
    raise ValueError("unknown task")


@functools.lru_cache(maxsize=20)
def _cases(task):
    """Use local, fixed randomness; compute expectations before candidate execution."""
    rng = random.Random(73021 + int(task[1:]))
    args = []

    def add(*a):
        args.append(a)

    if task == "P000":
        for a, t in [([], 1.0), ([1.0], 0.1), ([1.0, 2.0, 3.0], 0.5),
                     ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
                     ([1., 2., 3., 4., 5.], 1.),
                     ([1., 2., 3., 2.9, 5., 6.], 0.1),
                     ([0.1, 0.5, 1., 1.5, 2.], 0.4),
                     ([7., 7.], 1e-12), ([-2., -1.], 1.),
                     ([1., 1.5], math.nextafter(0.5, math.inf)),
                     ([1., 1.5], math.nextafter(0.5, 0.))]:
            add(a, t)
        for _ in range(90):
            a = [rng.randint(-100, 100) / 8 for _ in range(rng.randrange(41))]
            add(a, rng.choice([0.01, 0.125, 0.25, 0.5, 1.0, 2.0]))
        for _ in range(30):
            x, y = rng.uniform(-20, 20), rng.uniform(-20, 20)
            distance = abs(x - y)
            add([x, y], distance)
            add([x, y], math.nextafter(distance, math.inf))
    elif task == "P002":
        for x in [3.5, 1.0, 1e9, 0.1, 0.999999, 1.0000001, 1e-13,
                  1e-100, 1e-323, 5e-324, 2900000000.875,
                  math.nextafter(2.0, 0.0), math.nextafter(2.0, math.inf)]:
            add(x)
        for _ in range(90):
            add(rng.randint(0, 2900000000) + rng.random())
    elif task == "P006":
        for s in ["", "()", "()()()", "(()()) ((())) () ((())()())",
                  "((()()))", "() (()) (()()) (((())))", "(" * 150 + ")" * 150]:
            add(s)
        for _ in range(80):
            groups = []
            for _ in range(rng.randint(1, 6)):
                s = ""
                for _ in range(rng.randint(1, 10)):
                    if rng.randrange(2):
                        s = "(" + s + ")"
                    else:
                        s += "()"
                groups.append(s)
            add(" ".join(groups))
    elif task == "P009":
        for a in [[], [1], [-9], [-5, -2, -3], [1, 2, 3, 2, 3, 4, 2],
                  [9, 8, 7, 6], [0, 0, 0], [-10, -10, 2, -1, 3],
                  [10**30, -10**30, 10**30 + 1]]:
            add(a)
        for _ in range(90):
            add([rng.randint(-100, 100) for _ in range(rng.randrange(41))])
    elif task == "P022":
        for a in [[], ['a', 3.14, 5], [1, 2, 3, 'abc', {}, []],
                  [True, False, None, 0, -10, 'test', [], {}, 3.14],
                  [3.0, -2.0, 0.0, '3', [1, 2], {'x': 4}, 3, -2],
                  [False, True], [2, 2, 1, -3, 2], [10**30, -10**30]]:
            add(a)
        pool = [True, False, None, 0, 1, -7, 32, 1.0, -7.0, 3.14,
                "123", "", [], [1], {"a": 2}, {}]
        for _ in range(75):
            add([rng.choice(pool) for _ in range(rng.randrange(41))])
    elif task == "P023":
        for s in ["", "abc", " ", "\n\t\x00", "àèìòùáéíóúýâêîôûãñõäëïöüÿç",
                  "é", "e\u0301", "你好世界", "🙂🚀", "a" * 300]:
            add(s)
        for _ in range(65):
            add("".join(rng.choice("abc XYZ\n\tçñà界🙂\u0301") for _ in range(rng.randrange(301))))
    elif task == "P032":
        for a in [[1, 2], [-5, 1], [7, -3], [0, 1], [0, 0], [0] * 8,
                  [0, 0, 0, 1], [1, 0, 0, 1], [-2, 0, 0, 1],
                  [10, 1], [-37, 1], [1, -2, 0, 0],
                  [2, -3, 1, 0], [1, -2, 1, 0],
                  [1900000000, -1900000000], [-1, 1900000000]]:
            add(a)
        # Integer and dyadic roots provide achievable residuals despite large coefficients.
        for length in range(2, 21, 2):
            for scale in (7, 10000, 100000000):
                q = [rng.randint(-scale, scale) for _ in range(length - 1)]
                q[-1] = max(1, abs(q[-1]))
                numerator, denominator = rng.choice([(-1, 2), (1, 2), (1, 4), (-1, 1)])
                a = [0] * length
                for i, v in enumerate(q):
                    a[i] -= numerator * v
                    a[i + 1] += denominator * v
                add(a)
        # Products of three distinct linear factors have several real roots.
        for roots in [(-3, -1, 2), (-2, 0, 1), (-1, 1, 4), (-4, 2, 5),
                      (-2, -1, 3), (0, 2, 4), (-5, -3, 1), (-1, 2, 6)]:
            a = [1]
            for root in roots:
                b = [0] * (len(a) + 1)
                for i, v in enumerate(a):
                    b[i] -= root * v
                    b[i + 1] += v
                a = b
            add(a)
            add([v * 1000000 for v in a])
        for a in [[-4, 0, 1, 0], [-1, 1, 0, 0, 0, 0],
                  [0, 3, 2, 0], [-8, 0, 0, 1, 0, 0]]:
            add(a)
    elif task == "P039":
        for n in range(1, 13):
            add(n)
    elif task == "P052":
        for a, t in [([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5),
                     ([1, 8, 4, 10], 10), ([], 5), ([], 0), ([], -1),
                     ([0], 0), ([-3, -2], -1), ([-3, -2], -2)]:
            add(a, t)
        for _ in range(100):
            a = [rng.randint(-50, 50) for _ in range(rng.randrange(41))]
            t = rng.choice([max(a, default=0), max(a, default=0) + 1, rng.randint(-50, 50)])
            add(a, t)
    elif task == "P063":
        for n in list(range(25)) + [30, 40, 50, 75, 100, 101, 102]:
            add(n)
    elif task == "P076":
        for x in range(-12, 18):
            for n in range(-4, 5):
                add(x, n)
        for n in [-101, -17, -5, -3, -2, 2, 3, 5, 7, 10, 31, 101]:
            p = n
            while abs(p) <= 4700000000000000000000:
                add(p, n)
                add(p - 1, n)
                add(p + 1, n)
                p *= n
        for x, n in [(125, 5), (0, 0), (0, 2), (1, 0), (-1, 0),
                     (16, -2), (-2, -2), (-8, 2),
                     (4700000000000000000000, 4700000000000000000000)]:
            add(x, n)
    elif task == "P099":
        for s in ["10", "15.3", "14.5", "-14.5", "-6.00", "0900", "09.999",
                  "11.", ".5", "-.27859", "-0", "0", "-0.5", "0.49", "-0.49",
                  "39456789009000000001", "-39456789009000000001",
                  "123.123456789012345678901234567890123456789", "-123.5000000000000000000000"]:
            add(s)
        add("17." + "1234567890" * 28)
        add("-17.5" + "0" * 280)
        for i in range(-20, 21):
            for suffix in (".0", ".49", ".5", ".51", ".5000", ".999"):
                add(str(i) + suffix)
        for _ in range(60):
            add(f"{rng.randint(-1000000, 1000000)}.{rng.randrange(100000):05d}")
    elif task == "P102":
        for x in range(1, 16):
            for y in range(1, 16):
                add(x, y)
        for _ in range(65):
            x = rng.randint(1, 988000)
            add(x, x + rng.randint(-100, 12000))
        for x, y in [(1000000, 1000001), (1000001, 1000001), (999999, 1000000)]:
            add(x, y)
    elif task == "P112":
        for s, c in [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
                     ("", ""), ("", "abc"), ("abba", ""), ("abc", "abc"),
                     ("aaaa", "aa"), ("Aba", "a"), ("a b a", " "),
                     ("àbà", "b"), ("abccba", "bc"), ("a.b*a", ".*")]:
            add(s, c)
        alphabet = "abcABC xyàé01"
        for _ in range(90):
            s = "".join(rng.choice(alphabet) for _ in range(rng.randrange(151)))
            if rng.randrange(2):
                s += s[::-1]
            c = "".join(rng.choice(alphabet) for _ in range(rng.randrange(12)))
            add(s, c)
    elif task == "P123":
        values = list(range(1, 65)) + [97, 871, 6171, 2**100, 2**112, 3**70]
        values += [10**k for k in range(16, 35)]
        values += [10**k + d for k in (16, 20, 25, 30, 34) for d in (-1, -3, -17)]
        for _ in range(80):
            values.append(rng.randint(2**54, 10**34))
        for n in values:
            result, steps = _collatz(n)
            if result is not None:
                add(n)
        # Include a sequence close to the owner's natural recursion depth limit.
        for _ in range(20000):
            n = rng.randint(10**30, 10**34)
            if _collatz(n)[1] == 961:
                add(n)
                break
    elif task == "P124":
        for s in ["", "03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020",
                  "06/04/2020", "2-29-2001", "06-04-202", "06-04-20200",
                  "06-04-2020 ", " 06-04-2020", "06-04-2020\n", "02-29-2021",
                  "01-01-0000", "12-31-9999", "00-10-2020", "01-00-2020",
                  "-1-01-2020", "01--1-2020", "01-01-abcd", "aa-01-2020",
                  "01-aa-2020", "01-01-+123", "01001-2020", "01_01_2020"]:
            add(s)
        for month in range(0, 14):
            for day in (0, 1, 27, 28, 29, 30, 31, 32):
                for year in ("0000", "2021"):
                    add(f"{month:02d}-{day:02d}-{year}")
    elif task == "P126":
        for a in [[], [5], [0], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5],
                  [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4], [0, 0],
                  [0, 0, 0], [1, 1, 2, 2, 3, 3], [2, 1]]:
            add(a)
        for _ in range(60):
            a = [rng.randrange(15) for _ in range(rng.randrange(41))]
            add(a)
            add(sorted(a))
            add(sorted(a)[:2] + sorted(set(a))[2:])
        for _ in range(30):
            a = sorted(rng.sample(range(100), rng.randrange(21)))
            add([x for x in a for _ in range(rng.randint(1, 2))])
    elif task == "P127":
        intervals = [[a, b] for a in range(-3, 4) for b in range(a, 4)]
        for a in intervals:
            for b in intervals:
                add(a, b)
        for length in [2, 3, 4, 5, 9, 25, 49, 121, 997, 1009**2,
                       1000000007, 1000000009, 1100000000, 32749**2]:
            a, b = [-100, length], [0, length + 100]
            add(a, b)
            add(b, a)
        for _ in range(60):
            a, b = sorted(rng.sample(range(-1000, 1001), 2))
            c, d = sorted(rng.sample(range(-1000, 1001), 2))
            add([a, b], [c, d])
    elif task == "P128":
        for a in [[], [1, 2, 2, -4], [0, 1], [0], [-4], [4], [-2, -3],
                  [-2, -3, -4], [0, -4, -5], [10**30, -10**30]]:
            add(a)
        for _ in range(100):
            add([rng.randint(-10, 10) for _ in range(rng.randrange(41))])
    elif task == "P135":
        for a in [[], [3], [1, 2, 4, 3, 5], [1, 2, 3], [3, 2, 1],
                  [5, 1, 4, 2, 3], [1, 5, 3, 4, 2], [-1, -5, -3], [2, 1]]:
            add(a)
        for _ in range(90):
            a = rng.sample(range(-100, 101), rng.randrange(41))
            add(a)
            add(sorted(a))
    else:
        raise ValueError("unknown task")

    # JSON carries arguments; the separate tag restores the one tuple-valued output.
    return tuple({"args": a, "expected": _expected(task, a), "task": task}
                 for a in args)


_WORKER = r'''
import builtins
import copy
import json
import math
import numbers
import os
import random
import resource
import sys
import types

# Keep a private protocol channel, disconnect candidate stdin, discard all prints.
control_in = os.fdopen(os.dup(0), "r", encoding="utf-8")
control_out = os.fdopen(os.dup(1), "wb", buffering=0)
null = os.open(os.devnull, os.O_RDWR)
for fd in (0, 1, 2):
    os.dup2(null, fd)
os.close(null)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024**2, 16 * 1024**2))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
random.seed(391701)

def same(actual, expected):
    if expected is None:
        return actual is None
    if type(expected) in (list, tuple):
        return (type(actual) is type(expected) and len(actual) == len(expected)
                and all(same(x, y) for x, y in zip(actual, expected)))
    return bool(actual == expected)

def check(fn, case):
    args = case["args"]
    original = copy.deepcopy(args)
    expected = case["expected"]
    if case["task"] == "P112":
        expected = tuple(expected)
    actual = fn(*args)
    if case["task"] == "P002":
        return bool(abs(actual - expected) <= 1e-6)
    if case["task"] == "P032":
        # math.isfinite alone also accepts numeric strings; those are not real numbers.
        if (not isinstance(actual, numbers.Number)
                or isinstance(actual, numbers.Complex) and not isinstance(actual, numbers.Real)):
            return False
        if not math.isfinite(actual):
            return False
        residual = sum([c * math.pow(actual, i) for i, c in enumerate(original[0])])
        return abs(residual) <= 1e-4
    return same(actual, expected)

try:
    init = json.loads(control_in.readline())
    sys.argv = ["submission.py"]
    module = types.ModuleType("__main__")
    ns = module.__dict__
    ns.update(__file__="submission.py", __builtins__=builtins.__dict__)
    sys.modules["__main__"] = module
    program = compile(init["code"], "submission.py", "exec", dont_inherit=True)
    exec(program, ns, ns)
    fn = ns.get(init["name"])
    if not callable(fn):
        raise TypeError("missing callable")
    control_out.write(b"R")
    for line in control_in:
        case = json.loads(line)
        if not check(fn, case):
            control_out.write(b"F")
            break
        control_out.write(b"P")
except BaseException:
    try:
        control_out.write(b"F")
    except BaseException:
        pass
'''


def _exchange(proc, payload, token):
    """Bound both pipe writes and reads, including startup and result comparison."""
    data = memoryview((json.dumps(payload, ensure_ascii=True) + "\n").encode("utf-8"))
    deadline = time.monotonic() + _LIMIT
    while data:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        readable, writable, _ = select.select([proc.stdout], [proc.stdin], [], remaining)
        if readable:
            return False  # Early failure, exit, or an unsolicited protocol response.
        if writable:
            try:
                size = os.write(proc.stdin.fileno(), data[:65536])
            except BlockingIOError:
                continue
            if size <= 0:
                return False
            data = data[size:]
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return False
    readable, _, _ = select.select([proc.stdout], [], [], remaining)
    return bool(readable) and os.read(proc.stdout.fileno(), 1) == token


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL. Never execute a submission in this interpreter."""
    proc = None
    directory = None
    verdict = "FAIL"
    try:
        if type(task_id) is not str or task_id not in _NAMES or type(code) is not str:
            return "FAIL"
        cases = _cases(task_id)
        directory = tempfile.TemporaryDirectory(prefix=".verifier-", dir=_HERE)
        env = os.environ.copy()
        env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
                   MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
        proc = subprocess.Popen(
            [sys.executable, "-I", "-u", "-c", _WORKER], cwd=directory.name,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env=env, start_new_session=True, bufsize=0,
        )
        os.set_blocking(proc.stdin.fileno(), False)
        os.set_blocking(proc.stdout.fileno(), False)
        if not _exchange(proc, {"code": code, "name": _NAMES[task_id]}, b"R"):
            return "FAIL"
        for case in cases:
            if not _exchange(proc, case, b"P"):
                return "FAIL"
        verdict = "PASS"
    except BaseException:
        verdict = "FAIL"
    finally:
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except BaseException:
                pass
            for stream in (proc.stdin, proc.stdout):
                try:
                    stream.close()
                except BaseException:
                    pass
            try:
                proc.wait(timeout=1)
            except BaseException:
                pass
        if directory is not None:
            try:
                directory.cleanup()
            except BaseException:
                pass
    return verdict
