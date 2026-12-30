"""Deterministic function grader. Only the child process executes submissions."""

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


FUNCTIONS = {
    "P001": "separate_paren_groups", "P003": "below_zero",
    "P021": "rescale_to_unit", "P044": "change_base",
    "P045": "triangle_area", "P049": "modp", "P051": "remove_vowels",
    "P068": "pluck", "P079": "decimal_to_binary", "P087": "get_row",
    "P091": "is_bored", "P097": "multiply", "P108": "count_nums",
    "P117": "select_words", "P122": "add_elements", "P129": "minPath",
    "P140": "fix_spaces", "P142": "sum_squares", "P148": "bf",
    "P150": "x_or_y",
}
WALL_SECONDS = 12
MAX_RESULT_BYTES = 8 * 1024 * 1024
PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn",
           "Uranus", "Neptune")


def _oracle(task, args):
    """Trusted expectations, never sent to the submission process."""
    if task == "P001":
        text = args[0].replace(" ", "")
        depth, start, result = 0, 0, []
        for i, char in enumerate(text):
            depth += 1 if char == "(" else -1
            if depth == 0:
                result.append(text[start:i + 1])
                start = i + 1
        return result
    if task == "P003":
        return any(n < 0 for n in itertools.accumulate(args[0]))
    if task == "P021":
        a = args[0]
        lo, hi = min(a), max(a)
        return [(v - lo) / (hi - lo) for v in a]
    if task == "P044":
        x, base = args
        if x == 0:
            return "0"
        digits = []
        while x:
            x, digit = divmod(x, base)
            digits.append(str(digit))
        return "".join(reversed(digits))
    if task == "P045":
        return args[0] * args[1] / 2
    if task == "P049":
        return pow(2, args[0], args[1])
    if task == "P051":
        return "".join(c for c in args[0] if c not in "aeiouAEIOU")
    if task == "P068":
        candidates = [(v, i) for i, v in enumerate(args[0]) if v % 2 == 0]
        return list(min(candidates)) if candidates else []
    if task == "P079":
        return "db" + format(args[0], "b") + "db"
    if task == "P087":
        rows, x = args
        return sorted(((i, j) for i, row in enumerate(rows)
                       for j, v in enumerate(row) if v == x),
                      key=lambda pair: (pair[0], -pair[1]))
    if task == "P091":
        parts = [p.strip() for p in re.split(r"[.?!]", args[0])]
        return sum(bool(p.split()) and p.split()[0] == "I" for p in parts)
    if task == "P097":
        return (abs(args[0]) % 10) * (abs(args[1]) % 10)
    if task == "P108":
        count = 0
        for value in args[0]:
            digits = [int(c) for c in str(abs(value))]
            signed_sum = sum(digits) - (2 * digits[0] if value < 0 else 0)
            count += signed_sum > 0
        return count
    if task == "P117":
        return [word for word in args[0].split()
                if sum(c.lower() not in "aeiou" for c in word) == args[1]]
    if task == "P122":
        return sum(v for v in args[0][:args[1]] if -100 < v < 100)
    if task == "P129":
        grid, k = args
        n = len(grid)
        r, c = next((r, c) for r in range(n) for c in range(n)
                    if grid[r][c] == 1)
        neighbors = [grid[a][b] for a, b in
                     ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1))
                     if 0 <= a < n and 0 <= b < n]
        smallest = min(neighbors)
        return [1 if i % 2 == 0 else smallest for i in range(k)]
    if task == "P140":
        return re.sub(r" +", lambda m: "-" if len(m[0]) > 2
                      else "_" * len(m[0]), args[0])
    if task == "P142":
        return sum(v ** (2 if i % 3 == 0 else 3 if i % 4 == 0 else 1)
                   for i, v in enumerate(args[0]))
    if task == "P148":
        a, b = args
        if a not in PLANETS or b not in PLANETS:
            return ()
        lo, hi = sorted((PLANETS.index(a), PLANETS.index(b)))
        return PLANETS[lo + 1:hi]
    if task == "P150":
        n, x, y = args
        prime = n >= 2 and all(n % d for d in range(2, math.isqrt(max(n, 0)) + 1))
        return x if prime else y
    raise ValueError("unknown task")


def _inputs(task):
    """Fixed boundary cases plus reproducible, independently seeded generation."""
    rng = random.Random(0xA57A000 + int(task[1:]))
    cases = []

    def add(*args):
        cases.append(args)

    if task == "P001":
        for s in ("", " ", "   ", "()", "( ) (( )) (( )( ))", "()()",
                  "(()(()))(()())()", "(" * 256 + ")" * 256, "()" * 500):
            add(s)
        for pairs in range(1, 6):
            for seq in itertools.product("()", repeat=2 * pairs):
                depth = 0
                for c in seq:
                    depth += 1 if c == "(" else -1
                    if depth < 0:
                        break
                else:
                    if depth == 0:
                        add("".join(seq))
        for _ in range(120):
            depth, chars = 0, []
            for _ in range(rng.randrange(1, 100)):
                c = "(" if depth == 0 or rng.random() < .5 else ")"
                depth += 1 if c == "(" else -1
                chars.append(c)
            chars.extend(")" * depth)
            add(" " * rng.randrange(4) + "".join(c + " " * rng.randrange(4) for c in chars))
    elif task == "P003":
        for n in range(7):
            for a in itertools.product((-2, 0, 3), repeat=n):
                add(list(a))
        for a in ([1, 2, 3], [1, 2, -4, 5], [5, -5], [-1, 100],
                  [10**100, -10**100, -1, 2], [1] * 1000 + [-1001, 5]):
            add(a)
        for _ in range(130):
            a = [rng.randint(-100, 100) for _ in range(rng.randrange(1, 180))]
            add(a)
            minimum = min(itertools.accumulate(a))
            add([max(0, -minimum)] + a)
    elif task == "P021":
        for a in ([1., 2., 3., 4., 5.], [2., 1.], [-5., -3., -1.],
                  [7., 2., 7., 4., 2.], [-10., 0., 10.], [0., 1.],
                  [1e-120, 2e-120, 5e-120], [-1e120, 0., 2e120],
                  [2**40 + .25, 2**40 + .5, 2**40 + 1.]):
            add(a)
        for _ in range(180):
            n = rng.randint(2, 120)
            a = [rng.randint(-1000, 1000) / 8 for _ in range(n)]
            a[0], a[1] = -150., 150.
            rng.shuffle(a)
            add(a)
    elif task == "P044":
        for base in range(2, 10):
            for x in list(range(101)) + [base**k + d for k in (3, 7, 20, 60)
                                         for d in (-1, 0, 1)]:
                add(x, base)
        for _ in range(100):
            add(rng.getrandbits(rng.randint(1, 256)), rng.randint(2, 9))
    elif task == "P045":
        for a, h in itertools.product((0, 1, 2, 3, 5, .125, 2.75, 1e-4, 1e8), repeat=2):
            add(a, h)
        for _ in range(100):
            add(rng.randint(1, 10000) / 16, rng.randint(1, 10000) / 8)
    elif task == "P049":
        for n in (0, 1, 2, 3, 7, 10, 31, 32, 63, 64, 100, 1101):
            for p in (1, 2, 3, 4, 5, 7, 8, 11, 16, 31, 64, 100, 101, 1024):
                add(n, p)
        for _ in range(100):
            add(rng.randrange(20001), rng.randint(1, 10**10))
        for n, p in ((100000, 97), (1000000, 1000000007), (99991, 2**127 - 1),
                     (127, 2**128 + 1), (300, 10**100 + 39)):
            add(n, p)
    elif task == "P051":
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 \t\n.,!?_-éΩ中🙂"
        for s in ("", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd",
                  "AEIOUaeiou", "Yy", alphabet, "a" * 5000, "éàüΩ中🙂"):
            add(s)
        for c in alphabet:
            add(c)
        for _ in range(150):
            add("".join(rng.choices(alphabet, k=rng.randrange(400))))
    elif task == "P068":
        for n in range(5):
            for a in itertools.product((0, 1, 2, 3, 4), repeat=n):
                add(list(a))
        for a in ([4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2],
                  [10**100 + 2, 3, 10**100, 10**100],
                  [3] * 9999 + [2], [4] * 10000):
            add(a)
        for _ in range(130):
            add([rng.randrange(100) for _ in range(rng.randrange(200))])
    elif task == "P079":
        for x in range(256):
            add(x)
        for bit in (8, 15, 16, 31, 32, 53, 63, 64, 100, 256, 1024):
            for d in (-1, 0, 1):
                add(2**bit + d)
        for _ in range(100):
            add(rng.getrandbits(rng.randint(1, 400)))
    elif task == "P087":
        for rows, x in (([], 1), ([[], []], 0), ([[], [1], [1, 2, 3]], 3),
                        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
                        ([[7, 7, 7], [], [7], [7, 8, 7, 7]], 7),
                        ([[0, -1, 0], [-1], [], [-1, -1]], -1)):
            add(rows, x)
        for _ in range(180):
            rows = [[rng.randrange(-3, 4) for _ in range(rng.randrange(25))]
                    for _ in range(rng.randrange(25))]
            add(rows, rng.randrange(-4, 5))
        add([[1] * 150 for _ in range(25)], 1)
    elif task == "P091":
        for s in ("", " ", ".?!", "Hello world",
                  "The sky is blue. The sun is shining. I love this weather",
                  "I am here?I am there!I am everywhere.",
                  "  I am here  .  You and I wait ! I  agree ?",
                  "Iceland is cold. Ice is nice! I'm here? i am here.",
                  "You say I am bored. We go! I do too", "I! I?I.",
                  "I", "I. I agree! You know? I!", "I I I. I, said he."):
            add(s)
        phrases = ["I am ready", "I  wait", "I like it", "We see I now",
                   "Ice is cold", "Iceland exists", "I'm ready", "i am ready",
                   "You and I", "Nobody knows", "Inside is dark", "I"]
        for phrase in phrases:
            for sep in (".", "?", "!", "?!", "...", "!!??."):
                add("  " + phrase + sep + " I agree" + sep + " They wait ")
        for _ in range(180):
            add("".join(" " * rng.randrange(4) + rng.choice(phrases)
                        + rng.choice((".", "?", "!", "?!", "..."))
                        for _ in range(rng.randrange(1, 20))))
    elif task == "P097":
        for a, b in itertools.product(range(-19, 20), repeat=2):
            add(a, b)
        for a, b in ((148, 412), (19, 28), (2020, 1851), (14, -15),
                     (10**200 + 7, -(10**100 + 8))):
            add(a, b)
        for _ in range(180):
            add(rng.randrange(-10**40, 10**40), rng.randrange(-10**40, 10**40))
    elif task == "P108":
        add([])
        add([-1, 11, -11])
        add([1, 1, 2])
        for n in range(-1100, 201):
            add([n])
        add([-10**100, -(10**100 + 1), -(10**100 + 2), -(10**100 + 99), 0, 10**100])
        for _ in range(180):
            add([rng.randrange(-10**12, 10**12) for _ in range(rng.randrange(100))])
    elif task == "P117":
        for s in ("", " ", "   ", "Mary had a little lamb", "simple white space",
                  "Hello world", "Uncle sam", "a E I o U AEIOU",
                  "Y y YYY rhythm", "  Hello   WORLD  Hello ",
                  "BCDFGHJKLMNPQRSTVWXYZ abcdefghijklmnopqrstuvwxyz"):
            for n in range(0, 8):
                add(s, n)
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        for _ in range(150):
            words = ["".join(rng.choices(alphabet, k=rng.randrange(1, 20)))
                     for _ in range(rng.randrange(25))]
            s = " " * rng.randrange(4) + (" " * rng.randrange(1, 4)).join(words)
            add(s + " " * rng.randrange(4), rng.randrange(0, 23))
    elif task == "P122":
        add([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4)
        for n in range(-110, 111):
            add([n], 1)
        boundaries = [-1000, -101, -100, -99, -10, -9, -1, 0, 1, 9, 10, 99, 100, 101, 1000]
        for k in range(1, len(boundaries) + 1):
            add(boundaries[:], k)
        for _ in range(180):
            a = [rng.choice(boundaries) if rng.random() < .5 else rng.randrange(-250, 251)
                 for _ in range(rng.randrange(1, 101))]
            add(a, rng.randrange(1, len(a) + 1))
        add([10**100, -10**100, -99, 99, 7], 5)
    elif task == "P129":
        for permutation in itertools.permutations(range(1, 5)):
            grid = [list(permutation[:2]), list(permutation[2:])]
            for k in (1, 2, 3, 4, 7, 8):
                add(grid, k)
        add([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3)
        add([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1)
        for n in (3, 4, 5, 8, 12):
            for _ in range(40):
                values = list(range(1, n * n + 1))
                rng.shuffle(values)
                grid = [values[i:i + n] for i in range(0, len(values), n)]
                add(grid, rng.choice((1, 2, 3, 4, 9, 20, 51, 128)))
        # The smallest global value after 1 need not be adjacent to 1.
        add([[1, 9, 2], [8, 7, 3], [6, 5, 4]], 1001)
    elif task == "P140":
        for n in range(6):
            for chars in itertools.product(" a_-", repeat=n):
                add("".join(chars))
        for s in ("Example", "Example 1", " Example 2", " Example   3",
                  "a\tb\nc\rd", "a \t  b   \n c", "é   中  🙂", "a\u00a0b\u2003c"):
            add(s)
        for n in (1, 2, 3, 4, 10, 100, 10000):
            add(" " * n)
            add(" " * n + "a" + " " * n)
        for _ in range(130):
            add("".join(rng.choice(("a", "b", "_", "-", "\t", "\n"))
                        + " " * rng.randrange(8) for _ in range(rng.randrange(80))))
    elif task == "P142":
        for a in ([], [1, 2, 3], [-1, -5, 2, -1, -5], [-2], [2] * 50,
                  [-2] * 50, list(range(-30, 31)), [10**50] * 13):
            add(a)
        for i in range(61):
            for v in (-3, 2):
                a = [0] * 61
                a[i] = v
                add(a)
        for _ in range(160):
            add([rng.randint(-100, 100) for _ in range(rng.randrange(201))])
    elif task == "P148":
        for a, b in itertools.product(PLANETS, repeat=2):
            add(a, b)
        invalid = ("", "Pluto", "earth", "EARTH", "Sun", "Moon", " Mercury",
                   "Neptune ", "Mars\n", "EarthMars", "venus", "Venüs")
        for bad in invalid:
            for good in PLANETS:
                add(bad, good)
                add(good, bad)
            add(bad, bad)
    elif task == "P150":
        for n in range(-30, 1001):
            add(n, 123, -456)
        for n in (1024, 10201, 10403, 104729, 999983, 1000003, 1000005,
                  341, 561, 1105, 1729, 2465, 2821, 6601, 1009**2):
            for x, y in ((0, 9), (-7, 0), (10**60, -10**60), (7, 7)):
                add(n, x, y)
        for _ in range(130):
            add(rng.randrange(-1000, 200000), rng.randrange(-10**9, 10**9),
                rng.randrange(-10**9, 10**9))
    else:
        raise ValueError("unknown task")
    # Repeated calls detect leaked result buffers and state without forbidding mutation.
    cases.extend(cases[:5])
    return cases


def _expected(task, args):
    result = _oracle(task, args)
    if task == "P091":
        # Supplied reference requires a word after I; the statement also permits I alone.
        other = sum(p.strip().startswith("I ") for p in re.split(r"[.?!]", args[0]))
        return (result, other)
    return (result,)


# A tagged JSON protocol preserves tuple/list distinctions and never unpickles code.
# Child stdout/stderr are /dev/null; the dedicated descriptor carries only results.
_WORKER = r'''
import json, math, numbers, os, resource, sys, types

def run():
    fd = int(sys.argv[1])
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024**2, 8 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    request = json.loads(sys.stdin.read())
    sys.stdin = open(os.devnull)
    budget = [400000]

    def pack(value, depth=0):
        budget[0] -= 1
        if budget[0] < 0 or depth > 12:
            raise ValueError('output too large')
        if isinstance(value, bool):
            return ['bool', value]
        if isinstance(value, numbers.Integral):
            return ['number', int(value)]
        if isinstance(value, numbers.Real):
            value = float(value)
            if not math.isfinite(value):
                raise ValueError('non-finite result')
            return ['number', value]
        if isinstance(value, str):
            if len(value) > 200000:
                raise ValueError('string too large')
            return ['str', value]
        if isinstance(value, (list, tuple)):
            if len(value) > 100000:
                raise ValueError('container too large')
            return ['list' if isinstance(value, list) else 'tuple',
                    [pack(item, depth + 1) for item in value]]
        raise TypeError('unsupported result')

    module = types.ModuleType('submission')
    module.__file__ = '<submission>'
    sys.modules['submission'] = module
    exec(compile(request['code'], '<submission>', 'exec'), module.__dict__)
    function = getattr(module, request['name'])
    if not callable(function):
        raise TypeError('missing function')
    results = []
    for args in request['cases']:
        results.append(pack(function(*args)))
    encoded = json.dumps(results, ensure_ascii=True, allow_nan=False,
                         separators=(',', ':')).encode('utf-8')
    if len(encoded) > 8 * 1024**2:
        raise ValueError('result too large')
    with os.fdopen(fd, 'wb') as output:
        output.write(encoded)

try:
    run()
except BaseException:
    os._exit(1)
os._exit(0)
'''


def _matches(actual, expected, approximate=False):
    if type(actual) is not list or len(actual) != 2:
        return False
    tag, value = actual
    if type(expected) is bool:
        return tag == "bool" and type(value) is bool and value is expected
    if type(expected) in (int, float):
        if tag != "number" or type(value) not in (int, float):
            return False
        if type(value) is float and not math.isfinite(value):
            return False
        if approximate:
            return math.isclose(value, expected, rel_tol=1e-9, abs_tol=1e-12)
        return value == expected
    if type(expected) is str:
        return tag == "str" and type(value) is str and value == expected
    if type(expected) in (list, tuple):
        return (tag == ("list" if type(expected) is list else "tuple")
                and type(value) is list and len(value) == len(expected)
                and all(_matches(a, b, approximate) for a, b in zip(value, expected)))
    return False


def _kill_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (OSError, ProcessLookupError):
        pass


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; contain compilation, execution and protocol failures."""
    process = None
    try:
        if type(task_id) is not str or task_id not in FUNCTIONS:
            return "FAIL"
        if type(code) is not str or len(code) > 1024 * 1024:
            return "FAIL"
        cases = _inputs(task_id)
        expected = [_expected(task_id, args) for args in cases]
        request = json.dumps({"code": code, "name": FUNCTIONS[task_id],
                              "cases": cases}, ensure_ascii=True).encode("utf-8")
        env = os.environ.copy()
        env.update({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                    "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"})
        # All temporary artifacts live beside this standalone grader and are removed.
        root = os.path.dirname(os.path.abspath(__file__))
        with tempfile.TemporaryDirectory(prefix=".grader-", dir=root) as work:
            with tempfile.TemporaryFile(dir=work) as output:
                process = subprocess.Popen(
                    [sys.executable, "-I", "-B", "-c", _WORKER, str(output.fileno())],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, pass_fds=(output.fileno(),),
                    cwd=work, env=env, start_new_session=True,
                )
                try:
                    process.communicate(request, timeout=WALL_SECONDS)
                except BaseException:
                    _kill_group(process)
                    process.wait(timeout=2)
                    return "FAIL"
                finally:
                    _kill_group(process)
                if process.returncode != 0:
                    return "FAIL"
                output.seek(0)
                payload = output.read(MAX_RESULT_BYTES + 1)
                if len(payload) > MAX_RESULT_BYTES:
                    return "FAIL"
                actual = json.loads(payload)
        if type(actual) is not list or len(actual) != len(cases):
            return "FAIL"
        approximate = task_id in ("P021", "P045")
        return "PASS" if all(
            any(_matches(a, e, approximate) for e in alternatives)
            for a, alternatives in zip(actual, expected)
        ) else "FAIL"
    except BaseException:
        return "FAIL"
    finally:
        if process is not None:
            _kill_group(process)
            try:
                process.wait(timeout=2)
            except BaseException:
                pass
