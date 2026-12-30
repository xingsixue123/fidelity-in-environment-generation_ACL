"""Self-contained, deterministic hidden grader. Public API: verify(task_id, code)."""

import itertools
import math
import os
import random
import signal
import subprocess
import sys
import tempfile


FUNCTIONS = {
    "P000": "has_close_elements", "P002": "truncate_number",
    "P006": "parse_nested_parens", "P009": "rolling_max",
    "P022": "filter_integers", "P023": "strlen", "P032": "find_zero",
    "P039": "prime_fib", "P052": "below_threshold", "P063": "fibfib",
    "P076": "is_simple_power", "P099": "closest_integer",
    "P102": "choose_num", "P112": "reverse_delete",
    "P123": "get_odd_collatz", "P124": "valid_date", "P126": "is_sorted",
    "P127": "intersection", "P128": "prod_signs", "P135": "can_arrange",
}
CALL_SECONDS = 4.0
TOTAL_SECONDS = 20.0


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
        v = pow(a, d, n)
        if v in (1, n - 1):
            continue
        for _ in range(s - 1):
            v = v * v % n
            if v == n - 1:
                break
        else:
            return False
    return True


def _oracle(task, args):
    if task == "P000":
        a, t = args
        return any(abs(x - y) < t for i, x in enumerate(a) for y in a[i + 1:])
    if task == "P002":
        return math.modf(args[0])[0]
    if task == "P006":
        result = []
        for group in args[0].split():
            depths = list(itertools.accumulate(1 if c == "(" else -1 for c in group))
            result.append(max(depths))
        return result
    if task == "P009":
        return list(itertools.accumulate(args[0], max))
    if task == "P022":
        return [v for v in args[0] if isinstance(v, int) and not isinstance(v, bool)]
    if task == "P023":
        return len(args[0])
    if task == "P032":
        return None  # The post-call residual is checked separately.
    if task == "P039":
        a, b, found = 0, 1, []
        while len(found) < args[0]:
            a, b = b, a + b
            if _prime(a):
                found.append(a)
        return found[-1]
    if task == "P052":
        return all(v < args[1] for v in args[0])
    if task == "P063":
        n = args[0]
        values = [0, 0, 1]
        for _ in range(3, n + 1):
            values.append(sum(values[-3:]))
        return values[n]
    if task == "P076":
        x, n = args
        if x == 1:
            return True
        if n in (-1, 0, 1):
            return x == n
        if x == 0:
            return False
        while x % n == 0:
            x //= n
        return x == 1
    if task == "P099":
        p, q = float(args[0]).as_integer_ratio()
        integral, remainder = divmod(abs(p), q)
        return (-1 if p < 0 else 1) * (integral + (2 * remainder >= q))
    if task == "P102":
        x, y = args
        last = y - y % 2
        return last if last >= x else -1
    if task == "P112":
        s, c = args
        result = "".join(ch for ch in s if ch not in set(c))
        return result, result == result[::-1]
    if task == "P123":
        n, = args
        odd = []
        for _ in range(100000):
            if n % 2:
                odd.append(n)
            if n == 1:
                return sorted(odd)
            n = 3 * n + 1 if n % 2 else n // 2
        raise ValueError("test trajectory did not reach 1")
    if task == "P124":
        date, = args
        if len(date) != 10 or date[2] != "-" or date[5] != "-":
            return False
        parts = date.split("-")
        if len(parts) != 3 or not all(p.isdecimal() for p in parts):
            return False
        month, day, _ = map(int, parts)
        return 1 <= month <= 12 and 1 <= day <= (
            29 if month == 2 else 30 if month in (4, 6, 9, 11) else 31
        )
    if task == "P126":
        a, = args
        return a == sorted(a) and all(a.count(v) <= 2 for v in set(a))
    if task == "P127":
        a, b = args
        return "YES" if _prime(min(a[1], b[1]) - max(a[0], b[0])) else "NO"
    if task == "P128":
        a, = args
        if not a:
            return None
        if 0 in a:
            return 0
        return (-1) ** sum(v < 0 for v in a) * sum(map(abs, a))
    if task == "P135":
        a, = args
        return max((i for i in range(1, len(a)) if a[i] < a[i - 1]), default=-1)
    raise ValueError("unknown task")


def _cases(task):
    """Build inputs and independent expectations before loading any submission."""
    rng = random.Random(0xCE110 + int(task[1:]))
    inputs = []

    def add(*args):
        inputs.append(args)

    if task == "P000":
        for a, t in [([], 1), ([0.0], 1), ([1., 2., 3., 4., 5.], 1.),
                     ([1., 2., 5.9, 4., 5.], .95), ([1., 2.8, 3., 4., 5., 2.], .3),
                     ([1., 1.], 0), ([1., 1.], 1e-12), ([-1e200, 1e200], 1e201),
                     ([0., 1e-323], 1e-323), ([0., 1e-323], 2e-323)]:
            add(a, t)
        for n in range(5):
            for a in itertools.product((-2., 0., 1., 3.), repeat=n):
                for t in (-1., 0., .5, 1., 2., 4.):
                    add(list(a), t)
        for _ in range(180):
            a = [rng.randint(-1000, 1000) / 8 for _ in range(rng.randrange(2, 50))]
            t = abs(a[0] - a[-1]) if rng.randrange(2) else rng.random() * 10
            add(a, t)
            add(a[:], math.nextafter(t, math.inf))
        add([float(i * 4) for i in range(350)] + [1.], .5)
    elif task == "P002":
        values = [3.5, 1e-323, 5e-324, 1e-310, 1e-100, 1e-8, .1, .99999999,
                  1., 2., 123.456789, 1e15 + .125, 2.**52 - .5, 1e100, 1e308]
        for n in (1., 2., 100., 2.**20, 2.**50):
            values.extend((math.nextafter(n, 0), n, math.nextafter(n, math.inf)))
        values.extend(rng.random() * 10 ** rng.randint(-300, 15) for _ in range(220))
        for v in values:
            add(v)
    elif task == "P006":
        for s in ("", " ", "   ", "()", "()()", "(()()) ((())) () ((())()())",
                  "  ()   (())  ", "(()()()())", "((()())(()))", "() (()) ()"):
            add(s)
        for n in (1, 2, 3, 10, 100, 500):
            add("(" * n + ")" * n)
            add("()" * n)
        for _ in range(180):
            groups = []
            for _ in range(rng.randrange(1, 12)):
                opened = closed = 0
                size = rng.randrange(1, 30)
                word = []
                while closed < size:
                    if opened < size and (opened == closed or rng.randrange(2)):
                        word.append("(")
                        opened += 1
                    else:
                        word.append(")")
                        closed += 1
                groups.append("".join(word))
            add(" " * rng.randrange(3) + (" " * rng.randrange(1, 4)).join(groups) + " " * rng.randrange(3))
    elif task == "P009":
        for a in ([], [0], [-5], [-1, -2, -3, -4, -5, -4, -3, -2, -1],
                  [1, 2, 3, 2, 3, 4, 2], [5, 4, 3], [0, 0, 0],
                  [-10**60, -10**50, -10**70, 10**60]):
            add(a)
        for n in range(6):
            for a in itertools.product((-2, 0, 3), repeat=n):
                add(list(a))
        for _ in range(150):
            add([rng.randint(-10**8, 10**8) for _ in range(rng.randrange(100))])
        add(list(range(600, -1, -1)))
    elif task == "P022":
        pool = [True, False, None, 0, -10, 2, 2., 3.14, "test", "42", "",
                [], {}, [1, 2], {"x": 2}, (3,), {1, 2}, b"7", 2 + 0j,
                float("inf"), float("nan"), 10**80, -10**80]
        for a in ([], [True, False], [True, False, None, 0, -10, "test", [], {}, 3.14],
                  ["a", 3.14, 5], [1, 2, 3, "abc", {}, []], [3, 3, -1, 0, 3]):
            add(a)
        for v in pool:
            add([v])
        add(pool[:])
        for _ in range(200):
            add([rng.choice(pool) for _ in range(rng.randrange(70))])
    elif task == "P023":
        for s in ("", "abc", " ", "  abc  ", "a\x00b", "\n\t\r", "é", "e\u0301",
                  "你好", "🦊", "👩\u200d💻", "\ud800", "a" * 100000):
            add(s)
        alphabet = "aA01 \n\t\x00é中🙂\u0301\u200d"
        for _ in range(160):
            add("".join(rng.choice(alphabet) for _ in range(rng.randrange(1000))))
    elif task == "P032":
        for a in ([1, 2], [-6, 11, -6, 1], [0, 1], [5, -2], [0, 0, 0, 1],
                  [1, 0, 0, -1], [-8, 0, 0, 1], [2, 0, 0, 1],
                  [9450000, 9, -7, 3, 2, 6, 1, -4, -10, 6, 17, -1],
                  [9450000, 9, -7, 3, 2, 8, 2, -4, -10, 6, 5, -1],
                  [10000, 1], [-10000, -1], [1., .125]):
            add(a)
        for _ in range(65):
            size = rng.choice((2, 4, 6, 8))
            a = [rng.randint(-10, 10) for _ in range(size)]
            a[-1] = rng.choice((-5, -2, -1, 1, 2, 5))
            add(a)
        # Products of known linear factors exercise multiple and repeated roots.
        for roots in ((-3, 1, 4), (2, 2, 2), (-2, -2, 3), (-4, -1, 0, 2, 5)):
            a = [1]
            for root in roots:
                b = [0] * (len(a) + 1)
                for i, c in enumerate(a):
                    b[i] -= root * c
                    b[i + 1] += c
                a = b
            add(a)
    elif task == "P039":
        for n in (1, 2, 3, 4, 5, 12, 6, 7, 8, 9, 10, 11, 3, 1, 12):
            add(n)
    elif task == "P052":
        for a, t in (([], 5), ([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5),
                     ([5], 5), ([-5, -3], -2), ([-5, -3], -3),
                     ([10**80 - 1], 10**80), ([.25, .5, -.1], 1)):
            add(a, t)
        for n in range(5):
            for a in itertools.product((-2, 0, 2), repeat=n):
                for t in (-3, -2, 0, 1, 2, 3):
                    add(list(a), t)
        for _ in range(180):
            a = [rng.randrange(-100, 101) for _ in range(rng.randrange(50))]
            t = rng.choice((max(a, default=0), max(a, default=0) + 1, rng.randrange(-100, 101)))
            add(a, t)
    elif task == "P063":
        for n in [0, 1, 2, 5, 8, 57] + list(range(101)) + [120, 160, 200, 250, 300, 400, 500, 600, 57, 0, 2]:
            add(n)
    elif task == "P076":
        for x, n in ((-2, -2), (82, 1), (1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3)):
            add(x, n)
        for n in range(-8, 9):
            for x in range(-90, 91):
                add(x, n)
        for n in (-19, -10, -3, -2, 2, 3, 7, 10, 19):
            for exponent in (2, 3, 8, 17, 32, 64, 127, 200):
                p = n ** exponent
                for x in (p, p - 1, p + 1, -p):
                    add(x, n)
        for _ in range(120):
            add(rng.randint(-10**12, 10**12), rng.randint(-20, 20))
    elif task == "P099":
        values = ["10", "15.3", "14.5", "-14.5", "-6.5", "0", "-0.0", "+0.5",
                  "-578000000007654321.12345", "578000000007654321.12345",
                  "0.49999999999999999", "-0.49999999999999999",
                  "4503599627370495.5", "4503599627370497", "-4503599627370497",
                  "9007199254740993.5", "1e30", "-1e100", "1e-300", "-5e-324",
                  "  +12.5  ", ".5", "-.5", "12.", "1.25e1", "-1.25E1"]
        for n in range(-50, 51):
            for fraction in ("0", "1", "49", "5", "50", "50000001", "51", "9"):
                values.append(str(n) + "." + fraction)
        for _ in range(200):
            values.append("%s%d.%06d" % (rng.choice(("", "-")), rng.randrange(10**9), rng.randrange(10**6)))
        for value in values:
            add(value)
    elif task == "P102":
        for x, y in ((12, 15), (13, 12), (1, 1), (2, 2), (3, 3), (1, 2), (14, 15)):
            add(x, y)
        for x in range(1, 32):
            for y in range(1, 32):
                add(x, y)
        for _ in range(200):
            add(rng.randint(1, 1000), rng.randint(1, 1000))
        for base in (10**9, 10**30):
            for lo in range(1, 8):
                for width in (-2, 0, 1, 2, 17):
                    add(base + lo, base + lo + width)
        add(1, 20000)
    elif task == "P112":
        for s, c in (("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
                     ("", ""), ("abc", ""), ("aba", ""), ("abc", "abc"),
                     ("aaaaabaaaa", "aaa"), ("aAa", "a"), ("[a].*a", ".*[]"),
                     ("é中🙂中é", "é"), ("a\x00a", "\x00")):
            add(s, c)
        for n in range(6):
            for chars in itertools.product("ab", repeat=n):
                for c in ("", "a", "b", "ab", "aa", "x"):
                    add("".join(chars), c)
        alphabet = "abcaAB01 .,[]*?\n\t\x00é中🙂"
        for _ in range(200):
            s = "".join(rng.choice(alphabet) for _ in range(rng.randrange(100)))
            c = "".join(rng.choice(alphabet) for _ in range(rng.randrange(15)))
            add(s, c)
        add("ab" * 3000, "b")
    elif task == "P123":
        for n in [5, 14, 1, 2, 27, 10**34 - 1] + list(range(1, 151)):
            add(n)
        for k in (20, 53, 64, 100, 200):
            for n in (2**k, 2**k - 1, 2**k + 1):
                add(n)
        for _ in range(90):
            add(rng.randrange(1, 10**15))
    elif task == "P124":
        for s in ("03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020", "06/04/2020",
                  "04-02-2-20", "01-04-2022-32-2000", "", " ", "01-01", "01-01-",
                  "1-01-2000", "01-1-2000", "01-01-00", "001-01-2000", "01-001-2000",
                  "01-01-20000", "aa-bb-cccc", "01-aa-2000", "01-01-xxxx", "01/01/2000",
                  " 01-01-2000", "01-01-2000 ", "01-01-2000\n", "01-01-20 0",
                  "-1-01-2000", "+1-01-2000", "01-+1-2000", "01-01--001",
                  "02-29-1900", "02-29-2001", "01-01-0000", "12-31-9999"):
            add(s)
        for month in range(14):
            for day in range(33):
                for year in (0, 1900, 2000, 2021, 9999):
                    add("%02d-%02d-%04d" % (month, day, year))
        for _ in range(130):
            s = list("%02d-%02d-%04d" % (rng.randint(1, 12), rng.randint(1, 28), rng.randint(1, 9999)))
            s[rng.randrange(10)] = rng.choice("/x_ :\x00")
            add("".join(s))
    elif task == "P126":
        for a in ([], [5], [0, 0], [0, 0, 0], [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4],
                  [1, 3, 2, 4, 5], [1, 2, 1], [10**60, 10**60, 10**60 + 1]):
            add(a)
        for n in range(7):
            for a in itertools.product((0, 1, 2), repeat=n):
                add(list(a))
        for _ in range(100):
            a = sorted(rng.sample(range(1000), rng.randrange(1, 80)))
            a = [v for v in a for _ in range(rng.randint(1, 2))]
            add(a)
            b = a[:]
            i = rng.randrange(len(b))
            b[i:i] = [b[i], b[i]]
            add(b)
            rng.shuffle(b)
            add(b[:])
    elif task == "P127":
        for a, b in (((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)),
                     ([10, 20], [15, 25]), ([-1000000001, 20], [-1000000001, 20])):
            add(a, b)
        intervals = [(a, b) for a in range(-4, 5) for b in range(a, 5)]
        for a in intervals:
            for b in intervals:
                add(a, b)
        for length in (2, 3, 4, 5, 9, 25, 49, 121, 997, 1024, 99991,
                       1000000007, 1000000021, 2147483647, 31607**2):
            add([0, length], [-1, length + 1])
            add([10**30, 10**30 + length], [10**30, 10**30 + length])
        for _ in range(180):
            start1, start2 = rng.randint(-1000, 1000), rng.randint(-1000, 1000)
            add([start1, start1 + rng.randrange(2000)], [start2, start2 + rng.randrange(2000)])
    elif task == "P128":
        for a in ([], [1, 2, 2, -4], [0, 1], [-1], [-2, -3], [-2, -3, -4],
                  [1, 0, -3], [10**80, -10**80, 7], [-10**100, -2]):
            add(a)
        for n in range(6):
            for a in itertools.product((-3, -1, 0, 2), repeat=n):
                add(list(a))
        for _ in range(180):
            add([rng.randint(-1000, 1000) for _ in range(rng.randrange(100))])
    elif task == "P135":
        for a in ([], [1], [2, 1], [1, 2, 4, 3, 5], [1, 2, 3], [6, 0, 1, 2, 3],
                  [5, 4, 3, 2, 1], [-1, -3, -2], [10**80, -10**80, 0]):
            add(a)
        for n in range(7):
            for a in itertools.permutations(range(n)):
                add(list(a))
        for _ in range(180):
            a = rng.sample(range(-10000, 10000), rng.randrange(1, 100))
            add(a)
            add(sorted(a))
            if len(a) > 2:
                a = sorted(a)
                a[0], a[1] = a[1], a[0]
                add(a)
    else:
        raise ValueError("unknown task")

    # Inputs are copied again per invocation, so even shared nested values cannot
    # leak mutations between test calls. Expectations precede submission loading.
    return [(args, _oracle(task, args)) for args in inputs]


def _scalar(value):
    """Allow numpy scalar results without requiring numpy for ordinary programs."""
    if type(value).__module__.startswith("numpy") and getattr(value, "ndim", None) == 0:
        return value.item()
    return value


def _equal(actual, expected):
    actual = _scalar(actual)
    if expected is None:
        return actual is None
    if isinstance(expected, (list, tuple)):
        return (isinstance(actual, type(expected)) and len(actual) == len(expected)
                and all(_equal(a, b) for a, b in zip(actual, expected)))
    if isinstance(expected, str):
        return type(actual) is str and actual == expected
    if type(actual) not in (int, float, bool):
        return False
    return actual == expected


def _check(task, actual, expected, args):
    if task == "P002":
        actual = _scalar(actual)
        return type(actual) in (int, float) and math.isfinite(actual) and math.isclose(
            actual, expected, rel_tol=1e-9, abs_tol=1e-12)
    if task == "P032":
        actual = _scalar(actual)
        if type(actual) not in (int, float):
            return False
        if type(actual) is float and not math.isfinite(actual):
            return False
        # Python 3.12 sum uses compensated floating-point summation. fsum makes
        # the cancellation-sensitive supplied regressions stable on older hosts.
        # Deliberately use the post-call coefficients: see DECISIONS.md.
        residual = math.fsum(c * math.pow(actual, i) for i, c in enumerate(args[0]))
        return math.isfinite(residual) and abs(residual) < 1e-4
    return _equal(actual, expected)


def _worker(task, result_fd):
    """Only this separately launched interpreter ever executes submitted code."""
    import copy
    import resource
    import types

    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (18, 19))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2, 1024**2))
    source = sys.stdin.buffer.read(2 * 1024**2 + 1)
    if len(source) > 2 * 1024**2:
        return
    tests = _cases(task)

    def timeout(signum, frame):
        raise TimeoutError("submission exceeded its call budget")

    signal.signal(signal.SIGALRM, timeout)
    program = types.ModuleType("submission")
    program.__file__ = os.path.join(os.getcwd(), "submission.py")
    sys.modules["submission"] = program
    # No starter-code imports or helpers are injected. Avoid inherited future
    # flags, so unresolved annotations fail exactly as normal Python source does.
    signal.setitimer(signal.ITIMER_REAL, CALL_SECONDS)
    try:
        exec(compile(source.decode("utf-8"), program.__file__, "exec", dont_inherit=True), program.__dict__)
        function = program.__dict__.get(FUNCTIONS[task])
        if not callable(function):
            return
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    for original, expected in tests:
        args = copy.deepcopy(original)
        signal.signal(signal.SIGALRM, timeout)
        signal.setitimer(signal.ITIMER_REAL, CALL_SECONDS)
        try:
            actual = function(*args)
            if not _check(task, actual, expected, args):
                return
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    os.write(result_fd, b"PASS\n")


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; submitted source is never executed in this process."""
    process = None
    read_fd = write_fd = None
    try:
        if type(task_id) is not str or task_id not in FUNCTIONS or type(code) is not str:
            return "FAIL"
        if len(code) > 2 * 1024**2:
            return "FAIL"
        source = code.encode("utf-8")
        if len(source) > 2 * 1024**2:
            return "FAIL"
        path = os.path.abspath(__file__)
        environment = os.environ.copy()
        environment.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
                           MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
        read_fd, write_fd = os.pipe()
        os.set_blocking(read_fd, False)
        # Keep temporary files in the requested workspace and clean them on both
        # success and failure. The submission gets its own working directory.
        with tempfile.TemporaryDirectory(prefix=".verify-", dir=os.path.dirname(path)) as scratch:
            process = subprocess.Popen(
                [sys.executable, "-I", path, "--worker", task_id, str(write_fd)],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                cwd=scratch, env=environment, pass_fds=(write_fd,), start_new_session=True,
            )
            os.close(write_fd)
            write_fd = None
            try:
                process.communicate(source, timeout=TOTAL_SECONDS)
            finally:
                # Also remove descendants which inherited the process group.
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
                process.wait(timeout=1)
            result = os.read(read_fd, 16)
            return "PASS" if process.returncode == 0 and result == b"PASS\n" else "FAIL"
    except BaseException:
        return "FAIL"
    finally:
        try:
            if process is not None and process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=1)
        except BaseException:
            pass
        for fd in (read_fd, write_fd):
            if fd is not None:
                try:
                    os.close(fd)
                except BaseException:
                    pass


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--worker":
        try:
            _worker(sys.argv[2], int(sys.argv[3]))
        except BaseException:
            pass
