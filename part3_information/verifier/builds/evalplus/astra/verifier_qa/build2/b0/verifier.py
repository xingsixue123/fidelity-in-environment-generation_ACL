"""Deterministic, subprocess-based graders for the twenty supplied tasks.

Only ``verify(task_id, code)`` is public. No submission runs in this process.
See DECISIONS.md for the input domains and execution policy.
"""

import decimal
import fractions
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
import time


_FUNCTIONS = {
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
_VOWELS = frozenset("aeiouAEIOU")
_INPUT_SECONDS = 4.0
_MAX_RESULT_BYTES = 65536


def _reference(task_id, args):
    """Small independent oracles, interpreted from the supplied statements."""
    if task_id == "P001":
        groups, start, depth = [], 0, 0
        s = args[0].replace(" ", "")
        for i, c in enumerate(s):
            depth += 1 if c == "(" else -1
            if depth == 0:
                groups.append(s[start:i + 1])
                start = i + 1
        return groups
    if task_id == "P003":
        return any(balance < 0 for balance in itertools.accumulate(args[0]))
    if task_id == "P021":
        lo, hi = min(args[0]), max(args[0])
        return [(x - lo) / (hi - lo) for x in args[0]]
    if task_id == "P044":
        x, base = args
        if x == 0:
            return "0"
        digits = []
        while x:
            x, digit = divmod(x, base)
            digits.append(str(digit))
        return "".join(reversed(digits))
    if task_id == "P045":
        return args[0] * args[1] / 2
    if task_id == "P049":
        return pow(2, args[0], args[1])
    if task_id == "P051":
        return "".join(c for c in args[0] if c not in _VOWELS)
    if task_id == "P068":
        choices = [(value, i) for i, value in enumerate(args[0]) if value % 2 == 0]
        return list(min(choices)) if choices else []
    if task_id == "P079":
        return "db" + format(args[0], "b") + "db"
    if task_id == "P087":
        grid, x = args
        return [(r, c) for r, row in enumerate(grid)
                for c in range(len(row) - 1, -1, -1) if row[c] == x]
    if task_id == "P091":
        return sum(s.strip().startswith("I ") for s in re.split(r"[.?!]", args[0]))
    if task_id == "P097":
        return (abs(args[0]) % 10) * (abs(args[1]) % 10)
    if task_id == "P108":
        count = 0
        for value in args[0]:
            digits = [int(c) for c in str(abs(value))]
            if value < 0:
                digits[0] = -digits[0]
            count += sum(digits) > 0
        return count
    if task_id == "P117":
        return [word for word in args[0].split()
                if sum(c not in _VOWELS for c in word) == args[1]]
    if task_id == "P122":
        return sum(x for x in args[0][:args[1]] if abs(x) < 100)
    if task_id == "P129":
        # Dynamic programming over all starts; revisits are allowed. This
        # independently checks the simpler alternating-1 greedy solution.
        grid, k = args
        n = len(grid)
        paths = {(r, c): (grid[r][c],) for r in range(n) for c in range(n)}
        for _ in range(k - 1):
            paths = {
                (r, c): (grid[r][c],) + min(
                    paths[nr, nc] for nr, nc in
                    ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1))
                    if 0 <= nr < n and 0 <= nc < n)
                for r in range(n) for c in range(n)
            }
        return list(min(paths.values()))
    if task_id == "P140":
        return re.sub(r" +", lambda m: "_" * len(m[0]) if len(m[0]) <= 2 else "-", args[0])
    if task_id == "P142":
        return sum(x ** 2 if i % 3 == 0 else x ** 3 if i % 4 == 0 else x
                   for i, x in enumerate(args[0]))
    if task_id == "P148":
        if any(p not in _PLANETS for p in args):
            return ()
        a, b = sorted(_PLANETS.index(p) for p in args)
        return _PLANETS[a + 1:b]
    if task_id == "P150":
        n, x, y = args
        prime = n >= 2 and all(n % d for d in range(2, math.isqrt(max(n, 0)) + 1))
        return x if prime else y
    raise ValueError("unknown task")


def _inputs(task_id):
    """Reconstructed from the same private seed every time, never fresh fuzzing."""
    rng = random.Random(0xC0DE + int(task_id[1:]))
    cases = []

    def add(*args):
        cases.append(args)

    if task_id == "P001":
        for s in ("", "()", "( ) (( )) (( )( ))", "()()", " (()()) (()) ",
                  "(" * 18 + ")" * 18, "()" * 70,
                  "((()())(()(())))()((()))", " ( ( ) )   ( ) "):
            add(s)
        for _ in range(48):
            groups = []
            for _ in range(rng.randint(1, 8)):
                depth = rng.randint(1, 18)
                groups.append("(" * depth + "()" * rng.randint(0, 3) + ")" * depth
                              if depth < 18 else "(" * depth + ")" * depth)
            s = "".join(groups)
            add("".join(c + (" " if rng.randrange(4) == 0 else "") for c in s))
    elif task_id == "P003":
        for arr in ([], [0], [1, 2, 3], [1, 2, -4, 5], [-1, 2], [1, -1],
                    [0, -1, 100], [5, -2, -3], [5, -2, -4, 100],
                    [10**9, -10**9, -1, 10**9], [1] * 69 + [-70],
                    [0] * 70, [-10**9], [10**9] * 35 + [-10**9] * 35):
            add(arr)
        for _ in range(48):
            arr = [rng.randint(-100, 100) for _ in range(rng.randint(0, 70))]
            add(arr)
        for _ in range(12):
            arr = [rng.randint(0, 100) for _ in range(20)]
            add(arr + [-sum(arr) - rng.randrange(2), 1000])
    elif task_id == "P021":
        for arr in ([1., 2., 3., 4., 5.], [2., 1.], [-5., -4., -3.],
                    [-1., 0., 1.], [7., 7., 2., 7., 2.], [0., 1.],
                    [0.1, 0.2, 0.3], [1e-12, 2e-12, 4e-12],
                    [1e5, 1e5 + 1e-6, 1e5 + 2e-6],
                    [-1000., -999.5, 0., 1000.], [3., 3., 3., 4.]):
            add(arr)
        for _ in range(50):
            arr = [rng.randint(-100000, 100000) / 16 for _ in range(rng.randint(2, 70))]
            if min(arr) != max(arr):
                add(arr)
    elif task_id == "P044":
        for base in range(2, 10):
            for x in (0, 1, base - 1, base, base + 1, base**5 - 1,
                      base**5, base**5 + 1):
                add(x, base)
        for args in ((8, 3), (8, 2), (7, 2), (10**12 + 79, 7)):
            add(*args)
        for _ in range(24):
            add(rng.randrange(10**12), rng.randint(2, 9))
    elif task_id == "P045":
        for args in ((5, 3), (1, 1), (2, 3), (3, 2), (2.5, 3.5),
                     (0.1, 0.2), (0.001, 9), (7, 0.125), (0.0001, 0.0003),
                     (10000, 20000), (99.5, 1), (1, 99.5)):
            add(*args)
        for _ in range(40):
            add(rng.randint(1, 100000) / 32, rng.randint(1, 100000) / 16)
    elif task_id == "P049":
        for p in (1, 2, 4, 6, 8, 9, 10, 12, 25, 97, 101, 1024):
            for n in (0, 1, 2, 17):
                add(n, p)
        for args in ((3, 5), (1101, 101), (3, 11), (100, 101),
                     (1048576, 1048576), (1048575, 1048573), (1000000, 1000000),
                     (1048576, 1), (999983, 2), (999999, 1048576),
                     (1048576, 999983), (65536, 65535)):
            add(*args)
        for _ in range(30):
            add(rng.randint(0, 20000), rng.randint(1, 1048576))
    elif task_id == "P051":
        for s in ("", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd",
                  "ybcd", "Yy", "AEIOUaeiou", "HELLO world!", " \t\n\r",
                  "a\te\ni\ro u", "0123456789-_!?", "A" * 650):
            add(s)
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 !?.\t\n\r"
        for _ in range(45):
            add("".join(rng.choice(alphabet) for _ in range(rng.randint(0, 650))))
    elif task_id == "P068":
        for arr in ([], [4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2],
                    [1, 3, 5], [0], [7], [4, 2, 2], [8, 6, 4, 2],
                    [2, 1, 2, 0, 0], [11, 9, 7, 5, 3, 1], [1] * 69 + [0]):
            add(arr)
        for _ in range(50):
            add([rng.randint(0, 300) for _ in range(rng.randint(0, 70))])
    elif task_id == "P079":
        for x in (0, 1, 2, 3, 15, 32, 127, 128, 129, 255, 256,
                  2**53 - 1, 2**53 + 1, 10**31 - 1, 10**31):
            add(x)
        for power in (4, 9, 16, 31, 63, 100):
            for delta in (-1, 0, 1):
                add(2**power + delta)
        for _ in range(40):
            add(rng.randrange(10**31))
    elif task_id == "P087":
        for args in (([], 1), ([[], [], []], 0), ([[1]], 1), ([[1]], 2),
                     ([[], [1], [1, 2, 3]], 3),
                     ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
                     ([[2, 2, 2], [], [2, 2], [0, 2]], 2),
                     ([[-1, 0, -1], [0, -1]], -1), ([[0] * 14 for _ in range(8)], 0)):
            add(*args)
        for _ in range(50):
            add([[rng.randint(-3, 3) for _ in range(rng.randint(0, 14))]
                 for _ in range(rng.randint(0, 8))], rng.randint(-4, 4))
    elif task_id == "P091":
        for s in ("", "I", " I ", "i am here", " I am here", "Hi.I am here",
                  "Hello world", "The sky is blue. The sun is shining. I love this weather",
                  "I am here!I am there?I am everywhere.", "I. I! I?", "I  am bored",
                  "I am. i am. You and I are.", "!?! I am here...I am too!!",
                  "Inside is a word. Ice is cold. III am here.", "  ",
                  "I I I am here", "You say I am bored", "I ?I am here", "I!I am"):
            add(s)
        fragments = ("I am here", " I was there ", "i am bored", "I", " I ",
                     "You and I", "Inside", "", "  ", "We are here", "I  agree")
        for _ in range(45):
            s = rng.choice(fragments)
            for _ in range(rng.randint(1, 25)):
                s += rng.choice((".", "?", "!", "...", "?!", ". ", "!  ")) + rng.choice(fragments)
            add(s)
    elif task_id == "P097":
        for args in ((148, 412), (19, 28), (2020, 1851), (14, -15),
                     (-13, 4), (13, -4), (-13, -4), (0, -999), (-10, 17)):
            add(*args)
        for digit in range(10):
            for a, b in ((-120 - digit, 31 + digit), (120 + digit, -31 - digit),
                         (-120 - digit, -31 - digit), (120 + digit, 31 + digit)):
                add(a, b)
        for _ in range(50):
            add(rng.randint(-10**10, 10**10), rng.randint(-10**10, 10**10))
    elif task_id == "P108":
        for arr in ([], [-1, 11, -11], [1, 1, 2], [0], [-1, -2, -9],
                    [-10, -11, -12, -19, -20, -21, -22, -23],
                    [-100, -101, -102, -123, -900, -909, -999],
                    [0, 1, 10, 100, 1000], [-10**85, 10**85, -(10**85 - 1)],
                    [-int("9" + "0" * 80 + "8"), -int("9" + "0" * 80 + "9"),
                     -int("9" + "0" * 79 + "19")]):
            add(arr)
        for _ in range(45):
            arr = []
            for _ in range(rng.randint(0, 70)):
                width = rng.choice((1, 2, 3, 10, 40, 85))
                value = rng.randrange(10**width)
                arr.append(value * rng.choice((-1, -1, 1)))
            add(arr)
    elif task_id == "P117":
        for args in (("", 0), ("", 3), ("Mary had a little lamb", 4),
                     ("Mary had a little lamb", 3), ("simple white space", 2),
                     ("Hello world", 4), ("Uncle sam", 3), ("a", 0),
                     ("a e I O u AEIOU y Y", 0), ("y Y yy rhythm", 1),
                     ("  abc   AbC abc  ", 2), ("aeiou AEIOU", 1),
                     ("same same same", 2), ("   ", 0), ("b" * 60, 60)):
            add(*args)
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        for _ in range(50):
            words = ["".join(rng.choice(alphabet) for _ in range(rng.randint(1, 15)))
                     for _ in range(rng.randint(1, 30))]
            add(" " * rng.randrange(3) + (" " * rng.randint(1, 3)).join(words), rng.randint(0, 16))
    elif task_id == "P122":
        for args in (([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), ([0], 1),
                     ([-45], 1), ([-99, -10, -9, 0, 9, 10, 99, 100, -100], 9),
                     ([100, 99, -99, -100], 1), ([100, 99, -99, -100], 2),
                     ([10, 20, 30], 2), ([1234, -1234], 2),
                     ([-10, -99, -45, 1000, 99], 3)):
            add(*args)
        pool = [-1000, -101, -100, -99, -98, -45, -11, -10, -9, 0, 9, 10, 45, 98, 99, 100, 101, 1000]
        for _ in range(55):
            arr = [rng.choice(pool) for _ in range(rng.randint(1, 70))]
            add(arr, rng.randint(1, len(arr)))
    elif task_id == "P129":
        add([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3)
        add([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1)
        # Exhaust all 2x2 arrangements, varying length; include nonadjacent 1/2.
        for i, perm in enumerate(itertools.permutations(range(1, 5))):
            add([list(perm[:2]), list(perm[2:])], (1, 2, 3, 4, 24, 25)[i % 6])
        for n in (3, 4, 5):
            for pos in range(n * n):
                values = list(range(2, n * n + 1))
                rng.shuffle(values)
                values.insert(pos, 1)
                add([values[i:i + n] for i in range(0, n * n, n)],
                    (1, 2, 5, 24, 25)[pos % 5])
        add([[1, 9, 8], [7, 2, 6], [5, 4, 3]], 25)
    elif task_id == "P140":
        for s in ("", "Example", "Example 1", " Example 2", " Example   3",
                  " ", "  ", "   ", " " * 650, "a  b", "a   b", "a    b",
                  "  a b  c   d    ", "a\tb\nc", "a \t  b\n   c", "中文  空格   好",
                  "___ ---", "  \n  ", "x" * 650):
            add(s)
        for count in range(1, 21):
            add(" " * count + "a" + " " * count + "b" + " " * count)
        for _ in range(40):
            add("".join(rng.choice(("a", "Z", "中", "_", "-", "\t", "\n", " " * rng.randint(1, 8)))
                        for _ in range(rng.randint(1, 70))))
    elif task_id == "P142":
        for arr in ([], [1, 2, 3], [-1, -5, 2, -1, -5], [2], [-2],
                    list(range(1, 26)), [-2] * 25, [0] * 70,
                    [3_000_000_000, 1], [0, 0, 0, 0, 2_999_999_999],
                    [0] * 12 + [3], [0] * 4 + [-3],
                    [2_999_999_999, 1, 0, 0, -2_999_999_999]):
            add(arr)
        for _ in range(45):
            magnitude = rng.choice((5, 1000, 3_000_000_000))
            add([rng.randint(-magnitude, magnitude) for _ in range(rng.randint(0, 70))])
    elif task_id == "P148":
        for a in _PLANETS:
            for b in _PLANETS:
                add(a, b)
        for bad in ("Pluto", "", "Sun", "Moon", "Mercry", "Jupitr"):
            add(bad, "Earth")
            add("Mars", bad)
            add(bad, bad)
    elif task_id == "P150":
        numbers = list(range(-12, 61)) + [-101, -100, -97, -49, -25,
                  97, 121, 143, 169, 221, 289, 341, 561, 997,
                  1024, 1369, 1681, 2401, 2809, 3481, 3721, 5041,
                  6241, 6889, 7744, 7883, 7901, 7907, 7919, 7921]
        for i, n in enumerate(numbers):
            add(n, i * 7 - 100, -i * 11 - 101)
        add(7, 34, 12)
        add(15, 8, 5)
        add(2, 0, 1)
        add(1, 0, 1)
    else:
        raise ValueError("unknown task")
    # Remove duplicate inputs without changing their deterministic order.
    unique = {}
    for args in cases:
        unique.setdefault(json.dumps(args, ensure_ascii=True), args)
    return list(unique.values())


# This source contains transport and resource controls only: neither the test
# suite nor its expected answers is sent into a submission process.
_RUNNER = r'''
import decimal
import fractions
import json
import numbers
import os
import resource
import sys
import types

sys.path = [p for p in sys.path if p and os.path.abspath(p) != os.getcwd()]

def encode(value, depth=0):
    if depth > 40:
        raise ValueError("return value too deeply nested")
    if value is None:
        return ["none"]
    if isinstance(value, bool):
        return ["bool", value]
    numpy = sys.modules.get("numpy")
    if numpy is not None and isinstance(value, getattr(numpy, "bool_", ())):
        return ["bool", bool(value)]
    if isinstance(value, numbers.Integral):
        return ["int", str(int(value))]
    if isinstance(value, decimal.Decimal):
        return ["decimal", str(value)]
    if isinstance(value, numbers.Rational):
        return ["ratio", str(value.numerator), str(value.denominator)]
    if isinstance(value, numbers.Real):
        return ["float", float(value).hex()]
    if isinstance(value, numbers.Complex):
        return ["complex", float(value.real).hex(), float(value.imag).hex()]
    if isinstance(value, str):
        if len(value) > 16000:
            raise ValueError("return string too long")
        return ["str", value]
    if isinstance(value, (list, tuple)):
        if len(value) > 2000:
            raise ValueError("return sequence too long")
        return ["list" if isinstance(value, list) else "tuple",
                [encode(item, depth + 1) for item in value]]
    # In particular, never convert an ndarray into a list.
    raise TypeError("unsupported return type")

def main():
    result_fd = int(sys.argv[1])
    for kind, limit in ((resource.RLIMIT_AS, 1024 * 1024 * 1024),
                        (resource.RLIMIT_FSIZE, 1024 * 1024),
                        (resource.RLIMIT_CORE, 0),
                        (resource.RLIMIT_NOFILE, 64),
                        (resource.RLIMIT_CPU, 5)):
        soft, hard = resource.getrlimit(kind)
        effective = limit if hard == resource.RLIM_INFINITY else min(limit, hard)
        resource.setrlimit(kind, (effective, effective))
    request = json.load(sys.stdin)
    module = types.ModuleType("submission")
    module.__file__ = os.path.join(os.getcwd(), "submission.py")
    sys.modules["submission"] = module
    # No imports or source rewriting in the submitted namespace.
    exec(compile(request["code"], module.__file__, "exec"), module.__dict__)
    fn = module.__dict__.get(request["function"])
    if not callable(fn):
        raise TypeError("missing callable")
    result = fn(*request["args"])
    payload = json.dumps(encode(result), ensure_ascii=True, allow_nan=False).encode("ascii")
    if len(payload) > 65536:
        raise ValueError("return value too large")
    view = memoryview(payload)
    while view:
        written = os.write(result_fd, view)
        if written <= 0:
            raise OSError("result channel closed")
        view = view[written:]

try:
    main()
except BaseException:
    os._exit(1)
'''


def _decode(value, depth=0):
    if depth > 40 or not isinstance(value, list) or not value:
        raise ValueError("invalid result")
    tag = value[0]
    if tag == "none" and len(value) == 1:
        return None
    if tag == "bool" and len(value) == 2 and type(value[1]) is bool:
        return value[1]
    if tag == "int" and len(value) == 2:
        return int(value[1])
    if tag == "float" and len(value) == 2:
        return float.fromhex(value[1])
    if tag == "decimal" and len(value) == 2:
        return decimal.Decimal(value[1])
    if tag == "ratio" and len(value) == 3:
        return fractions.Fraction(int(value[1]), int(value[2]))
    if tag == "complex" and len(value) == 3:
        return complex(float.fromhex(value[1]), float.fromhex(value[2]))
    if tag == "str" and len(value) == 2 and isinstance(value[1], str):
        return value[1]
    if tag in ("list", "tuple") and len(value) == 2 and isinstance(value[1], list):
        seq = [_decode(item, depth + 1) for item in value[1]]
        return seq if tag == "list" else tuple(seq)
    raise ValueError("invalid result")


def _near(actual, expected):
    # No numeric-string coercion; NaN and infinity cannot pass.
    if isinstance(actual, (str, bytes, list, tuple, type(None), complex)):
        return False
    if isinstance(actual, decimal.Decimal):
        return actual.is_finite() and abs(actual - decimal.Decimal.from_float(expected)) <= decimal.Decimal("0.000001")
    return math.isfinite(actual) and abs(actual - expected) <= 1e-6


def _matches(task_id, actual, expected):
    if task_id == "P021":
        return (isinstance(actual, list) and len(actual) == len(expected)
                and all(_near(a, e) for a, e in zip(actual, expected)))
    if task_id == "P045":
        return _near(actual, expected)
    return actual == expected


def _dispose(job):
    """Kill the entire process group, including any leftover child processes."""
    process = job["process"]
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except OSError:
        pass
    try:
        process.wait(timeout=0.2)
    except (OSError, subprocess.TimeoutExpired):
        pass
    job["output"].close()


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL, including FAIL for malformed programs or API inputs."""
    running = []
    workspace = None
    try:
        if not isinstance(task_id, str) or task_id not in _FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        cases = [(args, _reference(task_id, args)) for args in _inputs(task_id)]
        # At most six waves of inputs. Per-input clocks include interpreter
        # startup, module execution, the function call and result transport.
        workers = max(1, math.ceil(len(cases) / 6))
        workspace = tempfile.TemporaryDirectory(prefix="function-grader-")
        environment = {
            "PATH": os.defpath, "LANG": "C.UTF-8", "PYTHONHASHSEED": "0",
            "PYTHONIOENCODING": "utf-8", "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1",
            "TMPDIR": workspace.name,
        }
        next_case = 0
        while next_case < len(cases) or running:
            while next_case < len(cases) and len(running) < workers:
                args, expected = cases[next_case]
                directory = os.path.join(workspace.name, str(next_case))
                os.mkdir(directory)
                output = tempfile.TemporaryFile(dir=directory)
                try:
                    with tempfile.TemporaryFile(dir=directory) as request:
                        request.write(json.dumps({"code": code, "function": _FUNCTIONS[task_id],
                                                  "args": args}, ensure_ascii=True).encode("ascii"))
                        request.seek(0)
                        started = time.monotonic()
                        process = subprocess.Popen(
                            [sys.executable, "-s", "-c", _RUNNER, str(output.fileno())],
                            stdin=request, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            pass_fds=(output.fileno(),), cwd=directory, env=environment,
                            start_new_session=True,
                        )
                    running.append({"process": process, "output": output,
                                    "expected": expected, "started": started})
                except BaseException:
                    output.close()
                    raise
                next_case += 1
            completed = []
            for job in running:
                status = job["process"].poll()
                elapsed = time.monotonic() - job["started"]
                if status is None:
                    if elapsed >= _INPUT_SECONDS:
                        return "FAIL"
                    continue
                if status != 0 or elapsed > _INPUT_SECONDS:
                    return "FAIL"
                job["output"].seek(0)
                data = job["output"].read(_MAX_RESULT_BYTES + 1)
                if len(data) > _MAX_RESULT_BYTES:
                    return "FAIL"
                actual = _decode(json.loads(data))
                if not _matches(task_id, actual, job["expected"]):
                    return "FAIL"
                completed.append(job)
            for job in completed:
                _dispose(job)
                running.remove(job)
            if running:
                time.sleep(0.005)
        return "PASS"
    except BaseException:
        return "FAIL"
    finally:
        for job in running:
            try:
                _dispose(job)
            except BaseException:
                pass
        if workspace is not None:
            try:
                workspace.cleanup()
            except BaseException:
                pass
