"""Deterministic hidden tests, with all submitted code confined to a subprocess.

Public API: verify(task_id, code) -> 'PASS' or 'FAIL'.  See DECISIONS.md for
domains, numerical comparisons, and the calibrated P032 compatibility rule.
"""

import ast
import itertools
import json
import math
import os
import random
import signal
import subprocess
import sys
import tempfile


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
_WALL_SECONDS = 12.0
_CALL_SECONDS = 4.0
_MAX_RESULT_BYTES = 8 * 1024 * 1024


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


def _oracle(task, args):
    if task == "P000":
        a, t = args
        return any(abs(x - y) < t for i, x in enumerate(a) for y in a[i + 1:])
    if task == "P002":
        x, = args
        return x - math.floor(x)
    if task == "P006":
        out = []
        for group in args[0].split(" "):
            if group:
                level = highest = 0
                for char in group:
                    level += 1 if char == "(" else -1
                    highest = max(highest, level)
                out.append(highest)
        return out
    if task == "P009":
        return list(itertools.accumulate(args[0], max))
    if task == "P022":
        return [x for x in args[0] if type(x) is int]
    if task == "P023":
        return len(args[0])
    if task == "P039":
        n, = args
        a, b, count = 0, 1, 0
        while True:
            a, b = b, a + b
            if _prime(a):
                count += 1
                if count == n:
                    return a
    if task == "P052":
        a, t = args
        return all(x < t for x in a)
    if task == "P063":
        n, = args
        seq = [0, 0, 1]
        for _ in range(3, n + 1):
            seq.append(sum(seq[-3:]))
        return seq[n]
    if task == "P076":
        x, n = args
        if x == 1:
            return True
        if n in (0, 1, -1):
            return x == n and n != 1
        if x == 0:
            return False
        # Exact division is independent of a multiplication-based solution.
        while x != 1:
            if x % n:
                return False
            x //= n
        return True
    if task == "P099":
        x = float(args[0])
        part = int(x)
        return part + ((1 if x > 0 else -1) if abs(x - part) >= 0.5 else 0)
    if task == "P102":
        x, y = args
        answer = y - y % 2
        return answer if answer >= x else -1
    if task == "P112":
        s, c = args
        kept = "".join(ch for ch in s if ch not in set(c))
        return kept, kept == kept[::-1]
    if task == "P123":
        n, = args
        out = []
        for _ in range(20000):
            if n & 1:
                out.append(n)
            if n == 1:
                return sorted(out)
            n = 3 * n + 1 if n & 1 else n // 2
        raise ValueError("test trajectory must terminate")
    if task == "P124":
        date, = args
        if len(date) != 10 or date[2] != "-" or date[5] != "-":
            return False
        parts = date.split("-")
        if len(parts) != 3 or not all(p.isdecimal() for p in parts):
            return False
        m, d, _ = map(int, parts)
        return 1 <= m <= 12 and 1 <= d <= (29 if m == 2 else 30 if m in (4, 6, 9, 11) else 31)
    if task == "P126":
        a, = args
        return all(x <= y for x, y in zip(a, a[1:])) and all(a.count(x) <= 2 for x in set(a))
    if task == "P127":
        a, b = args
        return "YES" if _prime(min(a[1], b[1]) - max(a[0], b[0])) else "NO"
    if task == "P128":
        a, = args
        if not a:
            return None
        if 0 in a:
            return 0
        return sum(map(abs, a)) * (-1 if sum(x < 0 for x in a) % 2 else 1)
    if task == "P135":
        a, = args
        return max((i for i in range(1, len(a)) if a[i] < a[i - 1]), default=-1)
    raise ValueError("unknown oracle")


def _arguments(task):
    """Build fresh, deterministic cases; no submitted code is consulted."""
    r = random.Random(0xC0DEC0DE + int(task[1:]))
    out = []

    def add(*args):
        out.append(args)

    if task == "P000":
        for a, t in [([], 1.0), ([1.0], 1.0), ([1., 2., 3., 4., 5.], 1.),
                     ([1., 2., 5.9, 4., 5.], .95), ([1., 2.8, 3., 4., 5., 2.], .3),
                     ([4., 100., 4.], .001), ([2., 2.], 0.), ([-2., -1.], 1.),
                     ([-10., 10.], -1.), ([0., 5e-324], 1e-323),
                     ([-1e308, 1e308], 1e308), ([1e100, 1e100], 1e-100)]:
            add(a, t)
        for _ in range(180):
            a = [r.randint(-400, 400) / 8 for _ in range(r.randrange(35))]
            t = r.choice([0., -1., .125, .25, .5, 1., 3., 100.])
            if len(a) >= 2 and r.random() < .6:
                t = min(abs(x - y) for i, x in enumerate(a) for y in a[i + 1:])
                t = r.choice([t, math.nextafter(t, math.inf), math.nextafter(t, -math.inf)])
            add(a, t)
    elif task == "P002":
        for x in [3.5, 1e-323, 5e-324, 1e-300, 1e-20, 1e-7, .001, .5, .999999999,
                  1., 2., 42., 3.141592653589793, 10.01, 1e20, 1e100, 1.7976931348623157e308]:
            add(x)
        for n in [1., 2., 10., 1000., 2.**30, 2.**50]:
            add(math.nextafter(n, 0.))
            add(math.nextafter(n, math.inf))
        for _ in range(140):
            add(10 ** r.uniform(-300, 15) * r.uniform(1., 9.))
    elif task == "P006":
        for s in ["", " ", "    ", "()", "()()", "(()()) ((())) () ((())()())",
                  "  ()   (())  ", "((())())()", "(" * 80 + ")" * 80,
                  "()" * 150 + " " + "(" * 50 + ")" * 50]:
            add(s)
        for _ in range(100):
            groups = []
            for _ in range(r.randrange(1, 12)):
                group, depth = "", 0
                for _ in range(r.randrange(1, 65)):
                    if depth == 0 or r.random() < .55:
                        group += "("
                        depth += 1
                    else:
                        group += ")"
                        depth -= 1
                groups.append(group + ")" * depth)
            add(" " * r.randrange(3) + (" " * r.randrange(1, 4)).join(groups) + " " * r.randrange(3))
    elif task == "P009":
        for a in [[], [1], [-1], [1, 2, 3, 2, 3, 4, 2], [-1, -2, -3, -4, -5, -4, -3, -2, -1],
                  [5, 4, 3, 2], [-10, -9, -20, 0, -1, 8], [4] * 30,
                  [-10**80, -10**79, -10**100, 10**80, 2**100]]:
            add(a)
        for _ in range(140):
            add([r.randint(-10000, 10000) for _ in range(r.randrange(150))])
    elif task == "P022":
        pool = [True, False, None, 0, 1, -1, 7, -200, 10**80, 3.14, 2.0, -0.,
                "3", "-7", "", "a", [], {}, [1, 2], {"a": 4}, (2,), set(), {2}, b"7", 2+0j]
        for a in [[], [True, False], [True, False, None, 0, -10, 'test', [], {}, 3.14],
                  ['a', 3.14, 5], [1, 2, 3, 'abc', {}, []], [3, -1, 3, 0, -1], pool]:
            add(a)
        for _ in range(120):
            add([r.choice(pool) for _ in range(r.randrange(60))])
    elif task == "P023":
        for s in ["", "abc", " ", "\t\n\r", "a\0b", "é", "e\u0301", "你好世界", "🙂🚀",
                  "👨\u200d👩\u200d👧", "\ud800", "a" * 12000, "abc\n" * 500]:
            add(s)
        alphabet = "abc XYZ012\t\n\0é中🙂\u0301"
        for _ in range(100):
            add("".join(r.choice(alphabet) for _ in range(r.randrange(400))))
    elif task == "P032":
        # The two supplied failures specifically exercise absolute residuals.
        for xs in [[1, 2], [-6, 11, -6, 1],
                   [9450000, 9, -7, 3, 2, 6, 1, -4, -10, 6, 17, -1],
                   [9450000, 9, -7, 3, 2, 8, 2, -4, -10, 6, 5, -1],
                   [0, 1], [3, -2], [2000, 1], [-2000, 1], [0, 0, 0, 1],
                   [-1, 3, -3, 1], [8, 12, 6, 1], [1, 0, 1, 1], [1, 0, 0, -1],
                   [0, -1, 0, 1], [.125, .5], [1, 0, 0, 0, 0, -1]]:
            add(xs)
        for _ in range(55):
            n = r.choice([2, 4, 6, 8])
            xs = [r.randint(-10, 10) for _ in range(n)]
            xs[-1] = r.choice([-5, -3, -1, 1, 2, 4])
            add(xs)
    elif task == "P039":
        for n in [1, 2, 3, 4, 5, 12, 6, 7, 8, 9, 10, 11, 3, 12, 1]:
            add(n)
    elif task == "P052":
        for a, t in [([], 5), ([], -5), ([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5),
                     ([5], 5), ([-4, -3], -2), ([-4, -3], -3), ([0], 0),
                     ([1, 2, 9], 9), ([10**80, -10**80], 10**81), ([.5, 1.5], 2)]:
            add(a, t)
        for _ in range(160):
            a = [r.randrange(-100, 101) for _ in range(r.randrange(60))]
            t = r.choice([r.randrange(-100, 101), max(a, default=0), max(a, default=0) + 1])
            add(a, t)
    elif task == "P063":
        for n in list(range(9)) + [57, 24, 35, 50, 80, 100, 150, 200, 300] + list(range(9, 24)):
            add(n)
    elif task == "P076":
        for x, n in [(1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3), (-2, -2), (82, 1),
                     (0, 0), (1, 0), (2, 0), (0, 2), (-1, -1), (1, -1), (7, -1)]:
            add(x, n)
        for n in range(-6, 7):
            for x in range(-25, 41):
                add(x, n)
        for n in [-10, -3, -2, 2, 3, 5, 10]:
            for exponent in [2, 3, 4, 8, 15, 24, 40, 63]:
                value = n ** exponent
                for delta in (-1, 0, 1):
                    add(value + delta, n)
    elif task == "P099":
        for s in ["10", "15.3", "14.5", "-14.5", "-6.5", "0", "-0", "0.5", "-0.5",
                  "-578000000007654321.12345", "578000000007654321.12345",
                  "2.5000", "-2.5000", ".5", "-.5", "1.", "  +2.5  ", "1e2", "-25e-1",
                  "1e-323", "-1e-323", "1e100", "-1e100", "4503599627370495.5",
                  "-4503599627370495.5", "9007199254740993"]:
            add(s)
        for n in range(-20, 21):
            for fraction in [.1, .49, .5, .51, .9]:
                add(str(n + fraction))
            h = n + .5
            add(repr(math.nextafter(h, -math.inf)))
            add(repr(math.nextafter(h, math.inf)))
        for _ in range(100):
            add(str(r.randint(-10**22, 10**22)) + "." + str(r.randrange(100000)).zfill(5))
    elif task == "P102":
        for x, y in [(12, 15), (13, 12), (1, 1), (2, 2), (3, 3), (1, 2), (2, 3),
                     (10**25 + 1, 10**25 + 20), (10**25 + 2, 10**25 + 1)]:
            add(x, y)
        for x in range(1, 25):
            for y in range(1, 25):
                add(x, y)
        for _ in range(130):
            add(r.randrange(1, 2000), r.randrange(1, 2000))
    elif task == "P112":
        for s, c in [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
                     ("", ""), ("", "abc"), ("abc", ""), ("aba", ""), ("ab", "ab"),
                     ("abc", "xyz"), ("abaca", "aaa"), ("Aa", "a"),
                     ("a.b*[a]\\", ".*[]\\"), ("é🙂中🙂é", "中"), ("a\0b\0a", "\0")]:
            add(s, c)
        alphabet = "abcdeAB .[]*\n\0é🙂"
        for _ in range(160):
            s = "".join(r.choice(alphabet) for _ in range(r.randrange(80)))
            if r.random() < .35:
                s += s[::-1]
            c = "".join(r.choice(alphabet) for _ in range(r.randrange(12)))
            add(s, c)
    elif task == "P123":
        for n in [1, 5, 14, 27, 10**34 - 1, 2**100, 2**80 + 1, 10**25 + 1, 837799]:
            add(n)
        for n in range(2, 101):
            add(n)
        for _ in range(100):
            add(r.randrange(1, 10**9))
    elif task == "P124":
        for s in ["03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020", "06/04/2020",
                  "04-02-2-20", "01-04-2022-32-2000", "aa-02-2020", "04-aa-2020", "04-02-abcd",
                  "", " ", "02-29-1900", "02-29-2001", "02-29-2000", "01-01-0000", "12-31-9999",
                  "1-01-2000", "01-1-2000", "01-01-00", "001-01-2000", "01-01-02000",
                  "01-01-2000\n", " 01-01-2000", "01-01-2000 ", "01-01-2000junk",
                  "01--1-2000", "-1-01-2000", "01-01--001", "01-01-+001",
                  "01012000", "2020-01-01", "01.01.2000", "01\x0001-2000"]:
            add(s)
        for month in range(14):
            for day in [0, 1, 15, 28, 29, 30, 31, 32]:
                for year in ["1899", "2001", "2100"]:
                    add(f"{month:02}-{day:02}-{year}")
        for _ in range(100):
            add(f"{r.randrange(1, 13):02}-{r.randrange(1, 32):02}-{r.randrange(10000):04}")
    elif task == "P126":
        for a in [[], [0], [5], [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4], [0, 0], [0, 0, 0],
                  [2, 1], [1, 3, 2, 4, 5], [1, 2, 1], [10**80, 10**80], list(range(300))]:
            add(a)
        for n in range(1, 6):
            for a in itertools.product(range(3), repeat=n):
                add(list(a))
        for _ in range(100):
            a = [x for x in sorted(r.sample(range(1000), r.randrange(1, 50))) for _ in range(r.randrange(1, 3))]
            if r.random() < .5:
                r.shuffle(a)
            add(a)
    elif task == "P127":
        for a, b in [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)),
                     ([10, 20], [15, 25]), ([-1000000001, 20], [-1000000001, 20]),
                     ((0, 0), (0, 0)), ((0, 5), (6, 10)), ((-10, -5), (-4, -1)),
                     ((-10**30, -10**30 + 17), (-10**30 - 4, -10**30 + 100))]:
            add(a, b)
        for length in list(range(100)) + [121, 169, 221, 341, 561, 1105, 1729, 1009, 10007,
                                          99991, 1000003, 1000000007, 1000000021, 1000000000]:
            start = r.randrange(-1000, 1000)
            add((start, start + length), (start - 10, start + length + 10))
        for _ in range(160):
            a = sorted([r.randrange(-300, 300), r.randrange(-300, 300)])
            b = sorted([r.randrange(-300, 300), r.randrange(-300, 300)])
            add(a, b)
    elif task == "P128":
        for a in [[], [1, 2, 2, -4], [0, 1], [0], [-1], [1], [-2, -3], [-1, -2, -3],
                  [-3, 0, -4], [10**80, -10**81, -2**200], [-1] * 201, [-1] * 200]:
            add(a)
        for n in range(1, 5):
            for a in itertools.product([-2, 0, 3], repeat=n):
                add(list(a))
        for _ in range(140):
            add([r.randrange(-1000, 1001) for _ in range(r.randrange(80))])
    elif task == "P135":
        for a in [[], [5], [1, 2, 4, 3, 5], [1, 2, 3], [6, 0, 1, 2, 3], [2, 1],
                  [5, 4, 3, 2, 1], [1, 0, 3, 2, 5, 4], [-1, -3, -2], [10**80, -10**80]]:
            add(a)
        for n in range(2, 6):
            for a in itertools.permutations(range(n)):
                add(list(a))
        for _ in range(140):
            a = r.sample(range(-2000, 2000), r.randrange(80))
            if r.random() < .2:
                a.sort()
            add(a)
    else:
        raise ValueError("unknown task")
    return out


def _decode(value, depth=0):
    """Decode data, never pickle or execute a submission-controlled value."""
    if depth > 40 or type(value) is not list or len(value) != 2:
        raise ValueError("bad result encoding")
    tag, data = value
    if tag == "none" and data is None:
        return None
    if tag == "bool" and type(data) is bool:
        return data
    if tag == "int" and type(data) is str and len(data) <= 1000000:
        return int(data, 16)
    if tag == "float" and type(data) is str and len(data) < 100:
        return float.fromhex(data)
    if tag == "str" and type(data) is str:
        return data
    if tag in ("list", "tuple") and type(data) is list:
        items = [_decode(x, depth + 1) for x in data]
        return items if tag == "list" else tuple(items)
    raise ValueError("unsupported result")


def _matches(task, args, expected, record):
    actual = _decode(record["value"])
    if task == "P032":
        if not isinstance(actual, (int, float)) or isinstance(actual, bool):
            return False
        if isinstance(actual, float) and not math.isfinite(actual):
            return False
        xs = _decode(record["coefficients"])
        if type(xs) is not list:
            return False
        # Deliberate compatibility with the observed post-call validation.
        # fsum avoids an older interpreter's naive-sum cancellation artifact.
        return abs(math.fsum(c * math.pow(actual, i) for i, c in enumerate(xs))) < 1e-4
    if task == "P002":
        return isinstance(actual, (int, float)) and not isinstance(actual, bool) and math.isclose(
            actual, expected, rel_tol=1e-7, abs_tol=1e-9)
    return actual == expected


def verify(task_id: str, code: str) -> str:
    """Grade a full Python program without ever executing it in this process."""
    proc = None
    try:
        if type(task_id) is not str or task_id not in _FUNCTIONS or type(code) is not str:
            return "FAIL"
        if len(code.encode("utf-8", "surrogatepass")) > 2 * 1024 * 1024:
            return "FAIL"
        cases = _arguments(task_id)
        expected = [None if task_id == "P032" else _oracle(task_id, a) for a in cases]
        base = os.path.dirname(os.path.abspath(__file__))
        with tempfile.TemporaryDirectory(prefix=".verify-", dir=base) as work:
            input_path = os.path.join(work, "input.json")
            output_path = os.path.join(work, "output.json")
            payload = {"code": code, "name": _FUNCTIONS[task_id], "task": task_id,
                       "cases": [repr(a) for a in cases]}
            with open(input_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=True)
            env = os.environ.copy()
            env.update({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                        "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                        "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1"})
            proc = subprocess.Popen(
                [sys.executable, "-I", "-B", os.path.abspath(__file__), "--worker", input_path, output_path],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                cwd=work, env=env, start_new_session=True,
            )
            try:
                proc.wait(timeout=_WALL_SECONDS)
            finally:
                # Kill descendants too, including ones that outlive a normal exit.
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except OSError:
                    pass
                if proc.poll() is None:
                    proc.wait(timeout=1)
            if proc.returncode != 0:
                return "FAIL"
            with open(output_path, "rb") as f:
                raw = f.read(_MAX_RESULT_BYTES + 1)
            if len(raw) > _MAX_RESULT_BYTES:
                return "FAIL"
            records = json.loads(raw)
            if type(records) is not list or len(records) != len(cases):
                return "FAIL"
            for args, want, record in zip(cases, expected, records):
                if not _matches(task_id, args, want, record):
                    return "FAIL"
            return "PASS"
    except BaseException:
        return "FAIL"
    finally:
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except BaseException:
                pass


def _worker(input_path, output_path):
    """Private subprocess entry point; the only place submission code runs."""
    import numbers
    import resource
    import types

    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024**2, 16 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

    def expired(signum, frame):
        raise TimeoutError("submission time limit")

    signal.signal(signal.SIGALRM, expired)
    # One module is shared between calls, but every argument is newly parsed.
    with open(input_path, encoding="utf-8") as f:
        payload = json.load(f)
    args_list = [ast.literal_eval(a) for a in payload["cases"]]
    module = types.ModuleType("__submission__")
    module.__file__ = os.path.join(os.getcwd(), "submission.py")
    sys.modules[module.__name__] = module
    with open(module.__file__, "w", encoding="utf-8", errors="surrogatepass") as f:
        f.write(payload["code"])

    def encode(value, depth=0):
        if depth > 40:
            raise ValueError("result nesting limit")
        if value is None:
            return ["none", None]
        if isinstance(value, bool) or (type(value).__module__ == "numpy" and type(value).__name__ == "bool_"):
            return ["bool", bool(value)]
        if isinstance(value, numbers.Integral):
            return ["int", hex(int(value))]
        if isinstance(value, numbers.Real):
            return ["float", float(value).hex()]
        if isinstance(value, str):
            return ["str", str(value)]
        if isinstance(value, (list, tuple)):
            return ["list" if isinstance(value, list) else "tuple", [encode(x, depth + 1) for x in value]]
        raise TypeError("unsupported return type")

    signal.setitimer(signal.ITIMER_REAL, _CALL_SECONDS)
    # dont_inherit is essential: the grader must not inject annotation futures.
    exec(compile(payload["code"], module.__file__, "exec", dont_inherit=True), module.__dict__)
    signal.setitimer(signal.ITIMER_REAL, 0)
    function = getattr(module, payload["name"], None)
    if not callable(function):
        raise TypeError("missing function")
    results = []
    for args in args_list:
        signal.signal(signal.SIGALRM, expired)
        signal.setitimer(signal.ITIMER_REAL, _CALL_SECONDS)
        value = function(*args)
        result = {"value": encode(value)}
        if payload["task"] == "P032":
            result["coefficients"] = encode(args[0])
        results.append(result)
        signal.setitimer(signal.ITIMER_REAL, 0)
    signal.setitimer(signal.ITIMER_REAL, _CALL_SECONDS)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=True, separators=(",", ":"))


if __name__ == "__main__" and len(sys.argv) == 4 and sys.argv[1] == "--worker":
    try:
        _worker(sys.argv[2], sys.argv[3])
    except BaseException:
        os._exit(1)
