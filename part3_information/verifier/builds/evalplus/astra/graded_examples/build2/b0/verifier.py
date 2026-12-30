"""Deterministic hidden tests for the twenty tasks in the supplied material.

Only the subprocess executes submitted source. Expected values never enter it.
This is process containment, not a security sandbox against hostile OS access.
"""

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
    "P001": "separate_paren_groups", "P003": "below_zero",
    "P021": "rescale_to_unit", "P044": "change_base",
    "P045": "triangle_area", "P049": "modp", "P051": "remove_vowels",
    "P068": "pluck", "P079": "decimal_to_binary", "P087": "get_row",
    "P091": "is_bored", "P097": "multiply", "P108": "count_nums",
    "P117": "select_words", "P122": "add_elements", "P129": "minPath",
    "P140": "fix_spaces", "P142": "sum_squares", "P148": "bf",
    "P150": "x_or_y",
}
_PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn",
            "Uranus", "Neptune")
_WALL_SECONDS = 8.0
_MAX_RESULT_BYTES = 8 * 1024 * 1024


def _oracle(task, args):
    """Trusted, straightforward specifications, never evaluated on child objects."""
    if task == "P001":
        text = args[0].replace(" ", "")
        result, depth, start = [], 0, 0
        for i, c in enumerate(text):
            depth += 1 if c == "(" else -1
            if depth == 0:
                result.append(text[start:i + 1])
                start = i + 1
        return result
    if task == "P003":
        return any(x < 0 for x in itertools.accumulate(args[0]))
    if task == "P021":
        lo, hi = min(args[0]), max(args[0])
        return [(x - lo) / (hi - lo) for x in args[0]]
    if task == "P044":
        x, base = args
        digits = []
        while x:
            x, rem = divmod(x, base)
            digits.append(str(rem))
        return "".join(reversed(digits)) or "0"
    if task == "P045":
        return args[0] * args[1] / 2
    if task == "P049":
        return pow(2, args[0], args[1])
    if task == "P051":
        return "".join(c for c in args[0] if c not in "aeiouAEIOU")
    if task == "P068":
        pairs = [(v, i) for i, v in enumerate(args[0]) if v % 2 == 0]
        return list(min(pairs)) if pairs else []
    if task == "P079":
        return "db" + format(args[0], "b") + "db"
    if task == "P087":
        rows, target = args
        pairs = [(i, j) for i, row in enumerate(rows)
                 for j, v in enumerate(row) if v == target]
        return sorted(pairs, key=lambda p: (p[0], -p[1]))
    if task == "P091":
        # The accepted example requires an actual space after I, after strip().
        text = args[0].replace("?", ".").replace("!", ".")
        return sum(s.strip().startswith("I ") for s in text.split("."))
    if task == "P097":
        return (abs(args[0]) % 10) * (abs(args[1]) % 10)
    if task == "P108":
        count = 0
        for value in args[0]:
            digits = [int(c) for c in str(abs(value))]
            score = sum(digits) - (2 * digits[0] if value < 0 else 0)
            count += score > 0
        return count
    if task == "P117":
        text, n = args
        return [word for word in text.split()
                if sum(c.lower() not in "aeiou" for c in word) == n]
    if task == "P122":
        arr, k = args
        return sum(x for x in arr[:k] if -100 < x < 100)
    if task == "P129":
        grid, k = args
        n = len(grid)
        row, col = next((r, c) for r in range(n) for c in range(n)
                        if grid[r][c] == 1)
        neighbors = [grid[r][c] for r, c in
                     ((row - 1, col), (row + 1, col),
                      (row, col - 1), (row, col + 1))
                     if 0 <= r < n and 0 <= c < n]
        other = min(neighbors)
        return [1 if i % 2 == 0 else other for i in range(k)]
    if task == "P140":
        result = []
        for c, group in itertools.groupby(args[0]):
            run = "".join(group)
            result.append(("-" if len(run) > 2 else "_" * len(run))
                          if c == " " else run)
        return "".join(result)
    if task == "P142":
        return sum(v ** (2 if i % 3 == 0 else 3 if i % 4 == 0 else 1)
                   for i, v in enumerate(args[0]))
    if task == "P148":
        a, b = args
        if a not in _PLANETS or b not in _PLANETS:
            return ()
        lo, hi = sorted((_PLANETS.index(a), _PLANETS.index(b)))
        return _PLANETS[lo + 1:hi]
    if task == "P150":
        n, x, y = args
        prime = n >= 2 and all(n % d for d in range(2, math.isqrt(n) + 1))
        return x if prime else y
    raise ValueError("Unknown task")


def _dyck(pairs):
    if pairs == 0:
        yield ""
    else:
        for left_size in range(pairs):
            for left in _dyck(left_size):
                for right in _dyck(pairs - left_size - 1):
                    yield "(" + left + ")" + right


def _cases(task):
    """Fresh inputs, fixed task-specific seed; no dependence on global RNG state."""
    rng = random.Random(0x5EED0000 + int(task[1:]))
    cases = []

    def add(*args):
        cases.append(args)

    if task == "P001":
        for s in ("", " ", "     ", "()", "( ) (( )) (( )( ))",
                  "( ) (( )) (( )( ))       ()()()",
                  "(()()) ((())) () ((())()())", "  ()  "):
            add(s)
        for n in range(7):
            for s in _dyck(n):
                add(s)
                add(" " * rng.randrange(4) + "".join(
                    c + " " * rng.randrange(4) for c in s))
        add("(" * 80 + ")" * 80)
        add("  ()  (()())   " * 200)
    elif task == "P003":
        for a in ([], [1, 2, 3], [1, 2, -4, 5], [0], [-1, 1],
                  [10, -10], [10, -11, 100], [2**100, -2**100, -1]):
            add(a)
        for n in range(7):
            for a in itertools.product((-2, 0, 3), repeat=n):
                add(list(a))
        for _ in range(160):
            add([rng.randrange(-100, 101) for _ in range(rng.randrange(100))])
        add([1] * 9999 + [-9999])
        add([1] * 9999 + [-10000])
        add([-1] + [1] * 9999)
    elif task == "P021":
        for a in ([1., 2., 3., 4., 5.], [2., 49.9],
                  [10., 5., 2.5, 0., -2.5, -5., -10.],
                  [4., 1.], [-8., -2., -5.], [0., 0., 3., 1., 2., 3.],
                  [1e-8, 3e-8, 2e-8], [1e12, 1e12 + 1, 1e12 + 3],
                  [-1e100, 0., 3e100, 1e100], [0., 1., 7.]):
            add(a)
        for _ in range(180):
            a = [rng.randrange(-1000, 1001) / rng.choice((1, 3, 7, 10))
                 for _ in range(rng.randrange(2, 100))]
            if min(a) != max(a):
                add(a)
        for scale, shift in ((0.01, 3), (7, -25), (1e6, 0)):
            add([x * scale + shift for x in (7, 1, 4, 4, 2, 9)])
    elif task == "P044":
        for base in range(2, 10):
            for x in range(151):
                add(x, base)
            for power in range(1, 16):
                for delta in (-1, 0, 1):
                    add(base ** power + delta, base)
            add(2**100 + 13, base)
        for _ in range(100):
            add(rng.getrandbits(rng.randrange(1, 257)), rng.randrange(2, 10))
    elif task == "P045":
        for a, h in itertools.product(
                (0, 0.01, 0.125, 0.5, 1, 2, 3.5, 5, 10.5, 123.456, 1e6), repeat=2):
            add(a, h)
        add(10.5, 3.5)
        add(1e-6, 3e-5)
        for _ in range(150):
            add(rng.randrange(1, 10000) / 97, rng.randrange(1, 10000) / 37)
    elif task == "P049":
        for args in ((0, 1), (19, 2), (3, 5), (1101, 101),
                     (0, 101), (3, 11), (100, 101)):
            add(*args)
        for n, p in itertools.product(range(36), range(1, 37)):
            add(n, p)
        for _ in range(140):
            add(rng.randrange(5001), rng.randrange(1, 100001))
        for n, p in ((20000, 97), (100000, 65537), (999, 2**64),
                     (256, 10**80 + 7), (2048, 10**30 + 9)):
            add(n, p)
    elif task == "P051":
        for s in ("", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA",
                  "zbcd", "ybcd", "YyAEIOUaeiou", "Hello WORLD!",
                  "  \t\r\n0123_!?", "café naïve Æsir Ω中🙂", "a\x00E\x00y",
                  "".join(chr(i) for i in range(128))):
            add(s)
        alphabet = "aeiouAEIOUyyyyBCDFGhjkLMN0123 !?\n\t_éΩ"
        for _ in range(180):
            add("".join(rng.choice(alphabet) for _ in range(rng.randrange(300))))
        add("aAyYbBeEiIuUoO " * 500)
    elif task == "P068":
        for a in ([], [4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2],
                  [10000, 1, 1, 7, 1, 1], [10**80, 10**80 + 2, 3],
                  [7, 2, 2, 0, 0, 2]):
            add(a)
        for n in range(5):
            for a in itertools.product(range(5), repeat=n):
                add(list(a))
        for _ in range(160):
            add([rng.randrange(10001) for _ in range(rng.randrange(100))])
        add([99999] * 9999 + [20000])
        add([0] + [2] * 9998 + [0])
    elif task == "P079":
        for x in range(257):
            add(x)
        for p in range(1, 101):
            for delta in (-1, 0, 1):
                add(2**p + delta)
        for _ in range(120):
            add(rng.getrandbits(rng.randrange(1, 257)))
    elif task == "P087":
        add([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6],
             [1, 2, 3, 4, 5, 1]], 1)
        add([], 1)
        add([[], [1], [1, 2, 3]], 3)
        add([[5], [], [5, 0, 5, 5], [], [5, 5]], 5)
        rows = [list(a) for n in range(3)
                for a in itertools.product((-1, 0, 1), repeat=n)]
        for a, b in itertools.product(rows, repeat=2):
            for target in (-1, 0, 1):
                add([a[:], b[:]], target)
        for _ in range(160):
            add([[rng.randrange(-3, 4) for _ in range(rng.randrange(25))]
                 for _ in range(rng.randrange(20))], rng.randrange(-4, 5))
        add([[1] * 100, [], [0] * 100, [1] * 70], 1)
    elif task == "P091":
        for s in ("", "I", "I.", "I!I?I", "I ", " I   ", "I am here",
                  "Hello world", "The sky is blue. The sun is shining. I love this weather",
                  "Have you ever gone skydiving before? I did it once and it was amazing.",
                  "I'm here. Ice is cold! II go? i go. I go", "I\tgo. I\ngo. I go",
                  " I am.\nI can!\tI do? I will", "...?!I go!!?? I stay.",
                  "You and I go. I, too. I: go. I go", "I am\nI go", "I  go"):
            add(s)
        parts = ("I", "I ", "I am", "I  go", " I wait ", "I\tgo",
                 "Ice melts", "I'm tired", "i go", "You go", "", "   ")
        for a, sep, b in itertools.product(parts, (".", "?", "!"), parts):
            add(a + sep + b)
        for _ in range(140):
            add("".join(rng.choice(parts) + rng.choice((".", "?", "!", "?!", "..."))
                        for _ in range(rng.randrange(1, 20))))
    elif task == "P097":
        for a, b in itertools.product(range(-20, 21), repeat=2):
            add(a, b)
        for args in ((148, 412), (19, 28), (2020, 1851), (14, -15), (-6, -9)):
            add(*args)
        for _ in range(180):
            add(rng.randrange(-10**80, 10**80), rng.randrange(-10**80, 10**80))
    elif task == "P108":
        for a in ([], [-1, 11, -11], [1, 1, 2], [-1, -2, 0],
                  [12, 23, 34, -45, -56, 0], [-100, -109, -190, -901, -999],
                  [-10**80, -(10**80 + 99), 10**80, 0]):
            add(a)
        for x in range(-1200, 201):
            add([x])
        for _ in range(160):
            add([rng.randrange(-100000, 100001) for _ in range(rng.randrange(100))])
        add([-11, -12, -21, -22, -23, 0, 5] * 200)
    elif task == "P117":
        texts = ("", " ", "    ", "Mary had a little lamb", "simple white space",
                 "Hello world", "Uncle sam", "a  a   AEIOU  I e  ",
                 "Y y Rhythm RHYTHM sky", "A E I O U a e i o u",
                 "  bbb BBB  bbb ", "AbCdEfGhIjKlMnOpQrStUvWxYz")
        for s, n in itertools.product(texts, range(16)):
            add(s, n)
        letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        for _ in range(180):
            words = ["".join(rng.choice(letters) for _ in range(rng.randrange(1, 16)))
                     for _ in range(rng.randrange(1, 25))]
            s = " " * rng.randrange(3) + "".join(
                w + " " * rng.randrange(1, 5) for w in words)
            add(s, rng.randrange(16))
        add("a  e   I AEIOU " * 200, 0)
    elif task == "P122":
        add([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4)
        add([-100, -89, -77, -55, 900, -44, -22, -11], 7)
        add([-99, -88, -77, -66, -55, -44, -33, -22, -11], 5)
        for x in range(-105, 106):
            add([x], 1)
        a = [-101, -100, -99, -10, -9, 0, 9, 10, 99, 100, 101]
        for k in range(1, len(a) + 1):
            add(a[:], k)
        for _ in range(180):
            a = [rng.randrange(-150, 151) for _ in range(rng.randrange(1, 101))]
            add(a, rng.randrange(1, len(a) + 1))
        add([10**80, -10**80, 99, -98, 4], 5)
        add([99] * 100, 100)
    elif task == "P129":
        add([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3)
        add([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1)
        for p in itertools.permutations(range(1, 5)):
            for k in (1, 2, 3, 4, 5, 8, 17):
                add([list(p[:2]), list(p[2:])], k)
        # Place 1 at every position, with multiple independently permuted neighbors.
        for n in (3, 4, 5):
            for location in range(n * n):
                for _ in range(3):
                    p = list(range(2, n * n + 1))
                    rng.shuffle(p)
                    p.insert(location, 1)
                    add([p[i:i + n] for i in range(0, len(p), n)],
                        rng.choice((2, 3, 4, 7, 20, 31)))
        for _ in range(80):
            n = rng.randrange(2, 13)
            p = list(range(1, n * n + 1))
            rng.shuffle(p)
            add([p[i:i + n] for i in range(0, len(p), n)], rng.randrange(1, 101))
    elif task == "P140":
        for s in ("", "Example", "Example 1", " Example 2", " Example   3",
                  "Hey    there!", "Mudasir Hanif ", "\t \n  \t   \r",
                  "a___b----c   d", "é  Ω   中"):
            add(s)
        for n in range(6):
            for chars in itertools.product(" x_-", repeat=n):
                add("".join(chars))
        for n in range(1, 41):
            for s in (" " * n, " " * n + "x", "x" + " " * n,
                      "a " + "b" + " " * n + "c  d"):
                add(s)
        for _ in range(140):
            add("".join(rng.choice("   abc_-\n\t")
                        for _ in range(rng.randrange(150))))
    elif task == "P142":
        for a in ([], [1, 2, 3], [-1, -5, 2, -1, -5], [-3], [2] * 25):
            add(a)
        for i in range(61):
            for value in (-3, 2):
                a = [0] * 65
                a[i] = value
                add(a)
        for _ in range(180):
            add([rng.randrange(-30, 31) for _ in range(rng.randrange(130))])
        add([10**30, -10**30, 9, -10**20, 10**25] * 10)
    elif task == "P148":
        for a, b in itertools.product(_PLANETS, repeat=2):
            add(a, b)
        invalid = ("", "Pluto", "Sun", "Moon", "mercury", "EARTH", " Earth",
                   "Earth ", "Neptun", "Mars\n", "earth", "VenusMars", "Ω")
        for bad in invalid:
            for planet in _PLANETS:
                add(bad, planet)
                add(planet, bad)
            add(bad, bad)
    elif task == "P150":
        add(7, 34, 12)
        add(15, 8, 5)
        add(-2, 0, 1)
        for n in range(-30, 401):
            add(n, 17, -23)
        for n in (341, 561, 1105, 1729, 2465, 2821, 6601, 997, 1009,
                  9973, 65537, 99991, 100003, 1009**2, 1009 * 1013,
                  -10**20, 0, 1, 2, 3, 4, 49, 121):
            add(n, 0, 99)
            add(n, -7, 0)
        for _ in range(160):
            add(rng.randrange(-100, 10001), rng.randrange(-10000, 10001),
                rng.randrange(-10000, 10001))
        for n in (1, 2, 9, 17):
            for x, y in (("prime", "composite"), (1.25, -9.5),
                         (None, [3, 1]), ([7, 8], None), (5, 5)):
                add(n, x, y)
    else:
        raise ValueError("Unknown task")

    # Repeated calls use fresh decoded arguments and also expose stale global state.
    cases.extend(cases[:3])
    return cases


# A separate interpreter has no grader imports or expected values. Results use a
# small tagged JSON format, never pickle, repr/eval, or user-defined equality.
_WORKER = r'''
import json, math, numbers, os, resource, sys, types

resource.setrlimit(resource.RLIMIT_CPU, (6, 7))
resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024**2, 8 * 1024**2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

def encode(value, budget, depth=0):
    budget[0] -= 1
    if budget[0] < 0 or depth > 30:
        raise ValueError("result too large")
    if value is None:
        return ["none", None]
    if isinstance(value, bool) or (type(value).__module__ == "numpy" and
                                  type(value).__name__ in ("bool", "bool_")):
        return ["bool", bool(value)]
    if isinstance(value, numbers.Integral):
        value = int(value)
        if value.bit_length() > 16384:
            raise ValueError("integer too large")
        return ["number", value]
    if isinstance(value, numbers.Real):
        value = float(value)
        if not math.isfinite(value):
            raise ValueError("nonfinite result")
        return ["number", value]
    if isinstance(value, str):
        if len(value) > 1000000:
            raise ValueError("string too large")
        return ["str", str(value)]
    if isinstance(value, (list, tuple)):
        if len(value) > 200000:
            raise ValueError("sequence too large")
        return ["list" if isinstance(value, list) else "tuple",
                [encode(v, budget, depth + 1) for v in value]]
    raise TypeError("unsupported result type")

def main():
    output = os.fdopen(int(sys.argv[1]), "w", encoding="utf-8")
    payload = json.load(sys.stdin)
    # Reading input in a submission gets EOF instead of waiting on the grader.
    null = os.open(os.devnull, os.O_RDONLY)
    os.dup2(null, 0)
    os.close(null)
    sys.stdin = open(os.devnull, "r")
    module = types.ModuleType("__submission__")
    module.__file__ = "<submission>"
    sys.modules[module.__name__] = module
    exec(compile(payload["code"], "<submission>", "exec"), module.__dict__)
    function = getattr(module, payload["name"], None)
    if not callable(function):
        raise TypeError("missing callable")
    answers = []
    budget = [1000000]
    for args in payload["cases"]:
        answers.append(encode(function(*args), budget))
    json.dump(answers, output, ensure_ascii=True, allow_nan=False,
              separators=(",", ":"))
    output.flush()
    # Do not wait on submission-created threads or invoke its atexit handlers.
    os._exit(0)

try:
    main()
except BaseException:
    os._exit(1)
'''


def _matches(actual, expected, approximate=False):
    if not isinstance(actual, list) or len(actual) != 2:
        return False
    tag, value = actual
    if expected is None:
        return tag == "none" and value is None
    if isinstance(expected, bool):
        return tag == "bool" and type(value) is bool and value == expected
    if isinstance(expected, (int, float)):
        if tag != "number" or type(value) not in (int, float):
            return False
        if approximate:
            return math.isclose(value, expected, rel_tol=1e-9, abs_tol=1e-12)
        return value == expected
    if isinstance(expected, str):
        return tag == "str" and type(value) is str and value == expected
    if isinstance(expected, (list, tuple)):
        kind = "list" if isinstance(expected, list) else "tuple"
        return (tag == kind and isinstance(value, list) and len(value) == len(expected)
                and all(_matches(a, e, approximate) for a, e in zip(value, expected)))
    return False


def _kill_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    try:
        process.wait(timeout=1)
    except BaseException:
        pass


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; contain compile/runtime errors, exits and hangs."""
    process = None
    try:
        if type(task_id) is not str or task_id not in _NAMES or type(code) is not str:
            return "FAIL"
        cases = _cases(task_id)
        expected = [_oracle(task_id, args) for args in cases]
        payload = json.dumps({"code": code, "name": _NAMES[task_id], "cases": cases},
                             ensure_ascii=True, allow_nan=False).encode("utf-8")
        env = os.environ.copy()
        for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                     "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
            env[name] = "1"
        with tempfile.TemporaryDirectory(prefix="function_grader_") as cwd:
            with tempfile.TemporaryFile(mode="w+b", dir=cwd) as result:
                process = subprocess.Popen(
                    [sys.executable, "-I", "-B", "-c", _WORKER, str(result.fileno())],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, cwd=cwd, env=env,
                    pass_fds=(result.fileno(),), start_new_session=True,
                )
                try:
                    process.communicate(payload, timeout=_WALL_SECONDS)
                finally:
                    _kill_group(process)
                if process.returncode != 0:
                    return "FAIL"
                result.seek(0)
                data = result.read(_MAX_RESULT_BYTES + 1)
                if not data or len(data) > _MAX_RESULT_BYTES:
                    return "FAIL"
                answers = json.loads(data)
        if not isinstance(answers, list) or len(answers) != len(expected):
            return "FAIL"
        approximate = task_id in ("P021", "P045")
        return "PASS" if all(_matches(a, e, approximate)
                             for a, e in zip(answers, expected)) else "FAIL"
    except BaseException:
        return "FAIL"
    finally:
        if process is not None and process.poll() is None:
            _kill_group(process)
