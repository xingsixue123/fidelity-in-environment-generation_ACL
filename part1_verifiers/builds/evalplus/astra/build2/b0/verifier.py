"""Deterministic, subprocess-isolated graders for the supplied twenty tasks."""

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
from functools import lru_cache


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

_WALL_SECONDS = 10
_MAX_RESULT_BYTES = 8 * 1024 * 1024
_MAX_SOURCE_CHARS = 2_000_000
_PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn",
            "Uranus", "Neptune")

# Only this interpreter executes a submission. Expected answers stay in the
# parent. A separate inherited descriptor carries results; stdout/stderr are
# /dev/null, including writes from native code and import-time prints.
_WORKER = r'''
import json
import math
import numbers
import os
import resource
import sys
import types

def limit(which, maximum):
    _, hard = resource.getrlimit(which)
    if hard != resource.RLIM_INFINITY:
        maximum = min(maximum, hard)
    resource.setrlimit(which, (maximum, maximum))

limit(resource.RLIMIT_CPU, 8)
limit(resource.RLIMIT_AS, 1536 * 1024 * 1024)
limit(resource.RLIMIT_FSIZE, 8 * 1024 * 1024)
limit(resource.RLIMIT_CORE, 0)
limit(resource.RLIMIT_NOFILE, 64)
result_fd = int(sys.argv[1])

def pack(value, depth=0):
    if depth > 30:
        raise ValueError("result nesting")
    if value is None:
        return ["none", None]
    if isinstance(value, bool) or (
        type(value).__module__ == "numpy" and type(value).__name__ == "bool_"
    ):
        return ["bool", bool(value)]
    if isinstance(value, numbers.Integral):
        return ["int", int(value)]
    if isinstance(value, numbers.Real):
        result = float(value)
        if not math.isfinite(result):
            raise ValueError("nonfinite result")
        return ["float", result]
    if isinstance(value, str):
        if len(value) > 1000000:
            raise ValueError("result string too long")
        return ["str", str(value)]
    if isinstance(value, (list, tuple)):
        if len(value) > 100000:
            raise ValueError("result sequence too long")
        return ["list" if isinstance(value, list) else "tuple",
                [pack(item, depth + 1) for item in value]]
    if isinstance(value, dict) and all(isinstance(key, str) for key in value):
        if len(value) > 100000:
            raise ValueError("result mapping too long")
        return ["dict", {key: pack(item, depth + 1)
                         for key, item in value.items()}]
    raise TypeError("unsupported result type")

try:
    request = json.load(sys.stdin)
    module = types.ModuleType("__main__")
    module.__file__ = os.path.join(os.getcwd(), "submission.py")
    sys.modules["__main__"] = module
    source = compile(request["code"], module.__file__, "exec")
    exec(source, module.__dict__)
    function = module.__dict__.get(request["name"])
    if not callable(function):
        raise TypeError("missing function")
    results = []
    for arguments in request["cases"]:
        results.append(pack(function(*arguments)))
    encoded = json.dumps(results, ensure_ascii=True, allow_nan=False,
                         separators=(",", ":")).encode("utf-8")
    if len(encoded) > 8 * 1024 * 1024:
        raise ValueError("result payload too long")
    with os.fdopen(result_fd, "wb", closefd=True) as destination:
        destination.write(encoded)
except BaseException:
    sys.exit(1)
'''


def _answer(task, args):
    """Statement-based oracles; these never call submitted code."""
    if task == "P001":
        result, group, balance = [], [], 0
        for char in args[0]:
            if char == " ":
                continue
            group.append(char)
            balance += 1 if char == "(" else -1
            if balance == 0:
                result.append("".join(group))
                group = []
        return result
    if task == "P003":
        return any(total < 0 for total in itertools.accumulate(args[0]))
    if task == "P021":
        lo, hi = min(args[0]), max(args[0])
        return [(number - lo) / (hi - lo) for number in args[0]]
    if task == "P044":
        value, base = args
        if value == 0:
            return "0"
        digits = []
        while value:
            value, digit = divmod(value, base)
            digits.append(str(digit))
        return "".join(reversed(digits))
    if task == "P045":
        return args[0] * args[1] / 2
    if task == "P049":
        return pow(2, args[0], args[1])
    if task == "P051":
        return "".join(char for char in args[0] if char not in "aeiouAEIOU")
    if task == "P068":
        choices = [(value, index) for index, value in enumerate(args[0])
                   if value % 2 == 0]
        return list(min(choices)) if choices else []
    if task == "P079":
        return "db" + format(args[0], "b") + "db"
    if task == "P087":
        rows, target = args
        return [(i, j) for i, row in enumerate(rows)
                for j in range(len(row) - 1, -1, -1) if row[j] == target]
    if task == "P091":
        return sum(bool(words) and words[0] == "I"
                   for words in (part.split() for part in re.split(r"[.?!]", args[0])))
    if task == "P097":
        return (abs(args[0]) % 10) * (abs(args[1]) % 10)
    if task == "P108":
        count = 0
        for value in args[0]:
            digits = [int(char) for char in str(abs(value))]
            total = sum(digits) - (2 * digits[0] if value < 0 else 0)
            count += total > 0
        return count
    if task == "P117":
        return [word for word in args[0].split()
                if sum(char.lower() not in "aeiou" for char in word) == args[1]]
    if task == "P122":
        return sum(value for value in args[0][:args[1]] if abs(value) < 100)
    if task == "P129":
        grid, length = args
        size = len(grid)
        row, col = next((i, j) for i in range(size) for j in range(size)
                        if grid[i][j] == 1)
        path = []
        for step in range(length):
            path.append(grid[row][col])
            if step + 1 < length:
                _, row, col = min(
                    (grid[i][j], i, j)
                    for i, j in ((row - 1, col), (row + 1, col),
                                 (row, col - 1), (row, col + 1))
                    if 0 <= i < size and 0 <= j < size)
        return path
    if task == "P140":
        return re.sub(r" +", lambda match: "-" if len(match[0]) > 2
                      else "_" * len(match[0]), args[0])
    if task == "P142":
        return sum(value ** (2 if i % 3 == 0 else 3 if i % 4 == 0 else 1)
                   for i, value in enumerate(args[0]))
    if task == "P148":
        if any(name not in _PLANETS for name in args):
            return ()
        start, end = sorted(_PLANETS.index(name) for name in args)
        return _PLANETS[start + 1:end]
    if task == "P150":
        n, x, y = args
        prime = n >= 2 and all(n % divisor for divisor in range(2, math.isqrt(n) + 1))
        return x if prime else y
    raise ValueError("unknown task")


def _inputs(task):
    """Yield fresh positional argument lists, in a stable reproducible order."""
    rng = random.Random(20261210 + int(task[1:]))
    if task == "P001":
        for value in ("", " ", "     ", "()", "( ) (( )) (( )( ))",
                      "()()", "((()))(()(()))()", "(())", "(()())"):
            yield [value]
        # Exhaust every balanced word with up to six pairs, both compact and spaced.
        def balanced(prefix, opened, closed, pairs):
            if closed == pairs:
                yield prefix
            if opened < pairs:
                yield from balanced(prefix + "(", opened + 1, closed, pairs)
            if closed < opened:
                yield from balanced(prefix + ")", opened, closed + 1, pairs)
        for size in range(1, 7):
            for value in balanced("", 0, 0, size):
                yield [value]
                yield ["  " + " ".join(value) + " "]
        for _ in range(70):
            parts = []
            for _ in range(rng.randrange(1, 16)):
                inner = "()" * rng.randrange(1, 8)
                depth = rng.randrange(1, 15)
                parts.append("(" * depth + inner + ")" * depth)
            yield ["".join(char + " " * rng.randrange(3) for char in "".join(parts))]
        yield ["(" * 1500 + ")" * 1500 + "()" * 1500]
    elif task == "P003":
        for size in range(6):
            for values in itertools.product((-2, 0, 3), repeat=size):
                yield [list(values)]
        for values in ([1, 2, 3], [1, 2, -4, 5], [5, -5, 0],
                       [5, -6, 100], [-1, 100], [10**60, -10**60, -1],
                       [0] * 4000 + [-1], [1] * 4000 + [-4000]):
            yield [values]
        for _ in range(140):
            yield [[rng.randint(-100, 100) for _ in range(rng.randrange(70))]]
    elif task == "P021":
        for values in ([1., 2., 3., 4., 5.], [3., 1., 2.], [9., -7.],
                       [4., 4., 8., 4., 8.], [-5., -3., -4.],
                       [0., -0., 1.], [1e12, 1e12 + 1, 1e12 + 4],
                       [-1e150, 0., 1e150], [1e-150, 2e-150, 4e-150],
                       [7., 7.25, 8., 7.5], [-1., 1e-12, 2.]):
            yield [values]
        for size in range(2, 5):
            for values in itertools.product((-3., 0., 2.), repeat=size):
                if min(values) != max(values):
                    yield [list(values)]
        for _ in range(140):
            scale = rng.choice((1., 1e-9, 1e9))
            values = [rng.randint(-1000, 1000) * scale
                      for _ in range(rng.randrange(2, 90))]
            if min(values) != max(values):
                yield [values]
    elif task == "P044":
        for base in range(2, 10):
            for value in range(65):
                yield [value, base]
            for exponent in (2, 3, 7, 20, 60):
                for offset in (-1, 0, 1):
                    yield [base**exponent + offset, base]
            for _ in range(15):
                yield [rng.getrandbits(rng.randrange(1, 180)), base]
    elif task == "P045":
        for a, h in itertools.product((0, 1, 2, 3, 5, 0.25, 2.5, 13.75), repeat=2):
            yield [a, h]
        for values in ((5, 3), (1e-100, 1e-100), (1e100, 1e100),
                       (1e-90, 1e90), (1, 7), (7, 1)):
            yield list(values)
        for _ in range(130):
            yield [rng.uniform(0.001, 1000), rng.uniform(0.001, 1000)]
    elif task == "P049":
        for n in range(20):
            for p in range(1, 26):
                yield [n, p]
        for values in ((1101, 101), (100, 101), (3, 11), (100000, 97),
                       (99999, 1000), (1024, 2**40), (0, 10**50 + 151),
                       (257, 10**40 + 87)):
            yield list(values)
        for _ in range(130):
            yield [rng.randrange(2001), rng.randrange(1, 100000)]
    elif task == "P051":
        for value in ("", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd",
                      "aeiouAEIOU", "yY Rhythm WHY", "Hello, WORLD! 0123",
                      "\tA\nE\rI\vO\fU\x00", "A_a-E.e:I!o?U", "中文🙂aB"):
            yield [value]
        for char in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 _-!?\t\n":
            yield [char]
        alphabet = "aeiouAEIOUbcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ 0!?\n\t"
        for _ in range(150):
            yield ["".join(rng.choices(alphabet, k=rng.randrange(180)))]
        yield ["aEiyY\n" * 1500]
    elif task == "P068":
        for size in range(6):
            for values in itertools.product((0, 1, 2), repeat=size):
                yield [list(values)]
        for values in ([4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2],
                       [8, 2, 4, 2], [2**100 + 1, 2**100, 2**100],
                       [3] * 9999 + [2], [1] * 10000):
            yield [values]
        for _ in range(140):
            yield [[rng.randrange(100) for _ in range(rng.randrange(120))]]
    elif task == "P079":
        for value in range(260):
            yield [value]
        for exponent in (10, 31, 32, 53, 63, 64, 127, 256):
            for offset in (-1, 0, 1):
                yield [2**exponent + offset]
        for _ in range(100):
            yield [rng.getrandbits(rng.randrange(1, 220))]
    elif task == "P087":
        for rows, x in (([], 1), ([[]], 0), ([[], [], []], 1),
                        ([[], [1], [1, 2, 3]], 3),
                        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6],
                          [1, 2, 3, 4, 5, 1]], 1),
                        ([[7, 7, 7], [], [7], [7, 7]], 7),
                        ([[0, -1, 0], [-1, -1]], -1)):
            yield [rows, x]
        small_rows = [[], [0], [1], [0, 0], [0, 1], [1, 0], [1, 1]]
        for rows in itertools.product(small_rows, repeat=3):
            yield [[list(row) for row in rows], 1]
        for _ in range(120):
            rows = [[rng.randrange(-3, 4) for _ in range(rng.randrange(25))]
                    for _ in range(rng.randrange(15))]
            yield [rows, rng.randrange(-4, 5)]
    elif task == "P091":
        for value in ("", " ", ".?!", "Hello world", "I", "I.", "I?I!I.",
                      "The sky is blue. The sun is shining. I love this weather",
                      "I am here", " I am here", "  I  am here  ",
                      "It is nice. Ice melts! I agree? i disagree", "HI I", "II am",
                      "I I I", "I! I?I.I", "... I ... ?! I!", "\tI am\nready.\nI know",
                      "You and I. They and I? I", "I\tknow. I\nknow"):
            yield [value]
        starts = ("I", "I am", "I  can", "It is", "Ice melts", "II", "i am", "You and I", "")
        for left, right in itertools.product(starts, repeat=2):
            for delimiter in (".", "?", "!"):
                yield [" " + left + delimiter + "  " + right]
        for _ in range(100):
            yield ["".join(rng.choice(("", " ", "  ", "\n")) + rng.choice(starts)
                           + rng.choice((".", "?", "!", "?!"))
                           for _ in range(rng.randrange(1, 30)))]
    elif task == "P097":
        for a, b in itertools.product(range(-15, 16), repeat=2):
            yield [a, b]
        for values in ((148, 412), (19, 28), (2020, 1851), (14, -15),
                       (10**120 + 9, -10**100 - 7)):
            yield list(values)
        for _ in range(120):
            yield [rng.randrange(-10**30, 10**30), rng.randrange(-10**30, 10**30)]
    elif task == "P108":
        for value in range(-350, 351):
            yield [[value]]
        for values in ([], [-1, 11, -11], [1, 1, 2], [-123, -901, -909, -990],
                       [-101, -102, -100, -10, -11, -12, 0],
                       [10**90, -10**90, -10**90 - 2], [-99] * 40):
            yield [values]
        for _ in range(140):
            yield [[rng.randrange(-1000000, 1000001) for _ in range(rng.randrange(80))]]
    elif task == "P117":
        for text, n in (("Mary had a little lamb", 4), ("Mary had a little lamb", 3),
                        ("simple white space", 2), ("Hello world", 4), ("Uncle sam", 3),
                        ("", 0), ("", 2), ("    ", 0), (" a A EIOU y Y ", 0),
                        ("a A EIOU y Y", 1), ("  Cat   Cat DOG  ", 2),
                        ("AEIOU BCDFG MixedCase", 5)):
            yield [text, n]
        words = ("a", "I", "aeiou", "AEIOU", "y", "Y", "rhythm", "Mary", "little",
                 "lamb", "HELLO", "World", "bcdf", "queue", "x", "Sky")
        for word in words:
            for n in range(9):
                yield [word, n]
        for _ in range(160):
            chosen = rng.choices(words, k=rng.randrange(30))
            yield [" " * rng.randrange(3) + (" " * rng.randrange(1, 4)).join(chosen)
                   + " " * rng.randrange(3), rng.randrange(12)]
    elif task == "P122":
        for value in (-1000, -101, -100, -99, -98, -10, -9, -1, 0, 1, 9, 10, 98, 99, 100, 101, 1000):
            yield [[value], 1]
        for values in ([111, 21, 3, 4000, 5, 6, 7, 8, 9],
                       [-100, -99, -10, -9, 0, 9, 10, 99, 100],
                       [100, 1000, -1000], [99] * 100, [-99] * 100):
            for k in range(1, len(values) + 1):
                yield [values, k]
        for _ in range(170):
            values = [rng.choice((rng.randint(-120, 120), rng.randint(-10000, 10000)))
                      for _ in range(rng.randrange(1, 101))]
            yield [values, rng.randrange(1, len(values) + 1)]
    elif task == "P129":
        for permutation in itertools.permutations(range(1, 5)):
            grid = [list(permutation[:2]), list(permutation[2:])]
            for k in (1, 2, 3, 4, 5, 8):
                yield [grid, k]
        yield [[[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3]
        yield [[[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1]
        # Put 1 and 2 in every pair of positions to expose diagonal/global-min errors.
        for one, two in itertools.permutations(range(9), 2):
            values = [None] * 9
            values[one], values[two] = 1, 2
            others = iter(range(3, 10))
            values = [next(others) if value is None else value for value in values]
            yield [[values[i:i + 3] for i in range(0, 9, 3)], 7]
        for _ in range(150):
            size = rng.randrange(2, 11)
            values = list(range(1, size * size + 1))
            rng.shuffle(values)
            yield [[values[i:i + size] for i in range(0, len(values), size)], rng.randrange(1, 40)]
        yield [[[4, 3], [2, 1]], 1000]
    elif task == "P140":
        for value in ("", "Example", "Example 1", " Example 2", " Example   3",
                      "a  b", " a  b   c    d ", "\t \n  \r   \v", "_-  -_", "中文   🙂"):
            yield [value]
        for count in range(1, 25):
            for value in (" " * count, " " * count + "a", "a" + " " * count,
                          "a" + " " * count + "b"):
                yield [value]
        for size in range(6):
            for chars in itertools.product((" ", "a", "_"), repeat=size):
                yield ["".join(chars)]
        for _ in range(120):
            yield ["".join(rng.choice(("word", "-", "_", "\t", "\n"))
                           + " " * rng.randrange(9) for _ in range(rng.randrange(30)))]
        yield [" " * 10000]
    elif task == "P142":
        for values in ([], [1, 2, 3], [-1, -5, 2, -1, -5], [0], [-3],
                       list(range(-15, 16)), [2] * 49, [-2] * 49,
                       [10**30, -10**30] * 10):
            yield [values]
        for position in range(49):
            for value in (-3, 2):
                values = [0] * 49
                values[position] = value
                yield [values]
        for _ in range(180):
            yield [[rng.randrange(-50, 51) for _ in range(rng.randrange(180))]]
    elif task == "P148":
        for a, b in itertools.product(_PLANETS, repeat=2):
            yield [a, b]
        invalid = ("", "Pluto", "Sun", "Moon", "earth", "EARTH", " Earth", "Earth ",
                   "Mercury\n", "mars", "JUPITER", "Neptun", "1", "地球")
        for bad in invalid:
            for good in _PLANETS:
                yield [bad, good]
                yield [good, bad]
            yield [bad, bad]
    elif task == "P150":
        for n in range(-20, 601):
            yield [n, 37, -91]
        for n in (997, 1009, 1021, 1024, 1681, 3481, 9409, 10201, 561, 1105, 1729,
                  2465, 2821, 6601, 104729, 999983, 999981, 1000000, 1009 * 1013):
            yield [n, -12, 8]
        for n in (0, 1, 2, 3, 4, -7, 97, 121):
            for x, y in ((0, 1), (False, True), ("prime", "composite"),
                         (None, "no"), ([1, 2], [3]),
                         ({"a": [1, True]}, {"b": None}), (1.25, -2.5)):
                yield [n, x, y]
        for _ in range(100):
            yield [rng.randrange(-100, 150000), rng.randrange(-1000, 1000),
                   rng.randrange(-1000, 1000)]


@lru_cache(maxsize=20)
def _suite(task):
    cases = list(_inputs(task))
    answers = [_answer(task, case) for case in cases]
    return cases, answers


def _matches(actual, expected, task):
    """Compare only plain decoded data, never a submission's equality method."""
    if not isinstance(actual, list) or len(actual) != 2:
        return False
    tag, value = actual
    if expected is None:
        return tag == "none" and value is None
    if isinstance(expected, bool):
        return tag == "bool" and type(value) is bool and value == expected
    if isinstance(expected, (int, float)):
        if tag not in ("int", "float") or type(value) not in (int, float):
            return False
        if isinstance(value, float) and not math.isfinite(value):
            return False
        if task == "P021":
            return math.isclose(value, expected, rel_tol=1e-9, abs_tol=1e-10)
        if task == "P045":
            return math.isclose(value, expected, rel_tol=1e-9, abs_tol=0.0)
        return value == expected
    if isinstance(expected, str):
        return tag == "str" and isinstance(value, str) and value == expected
    if isinstance(expected, (list, tuple)):
        wanted = "list" if isinstance(expected, list) else "tuple"
        return (tag == wanted and isinstance(value, list) and len(value) == len(expected)
                and all(_matches(item, answer, task)
                        for item, answer in zip(value, expected)))
    if isinstance(expected, dict):
        return (tag == "dict" and isinstance(value, dict) and value.keys() == expected.keys()
                and all(_matches(value[key], expected[key], task) for key in expected))
    return False


def _kill_group(process):
    if process is not None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except BaseException:
            pass
        try:
            process.wait(timeout=1)
        except BaseException:
            pass


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL, containing submission errors and timeouts."""
    process = None
    try:
        if not isinstance(task_id, str) or task_id not in FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        if len(code) > _MAX_SOURCE_CHARS:
            return "FAIL"
        cases, answers = _suite(task_id)
        request = json.dumps({"code": code, "name": FUNCTIONS[task_id], "cases": cases},
                             ensure_ascii=True, allow_nan=False).encode("utf-8")
        environment = os.environ.copy()
        for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                    "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
            environment[key] = "1"
        with tempfile.TemporaryDirectory(prefix="function-grader-") as directory:
            with tempfile.TemporaryFile(mode="w+b") as results:
                process = subprocess.Popen(
                    [sys.executable, "-I", "-B", "-c", _WORKER, str(results.fileno())],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    pass_fds=(results.fileno(),), cwd=directory, env=environment,
                    start_new_session=True,
                )
                try:
                    process.communicate(input=request, timeout=_WALL_SECONDS)
                finally:
                    # Also terminate descendants that outlive a normally exiting worker.
                    _kill_group(process)
                    status = process.returncode
                    process = None
                if status != 0 or os.fstat(results.fileno()).st_size > _MAX_RESULT_BYTES:
                    return "FAIL"
                results.seek(0)
                received = json.loads(results.read(_MAX_RESULT_BYTES + 1))
                if not isinstance(received, list) or len(received) != len(answers):
                    return "FAIL"
                return "PASS" if all(_matches(value, answer, task_id)
                                     for value, answer in zip(received, answers)) else "FAIL"
    except BaseException:
        return "FAIL"
    finally:
        _kill_group(process)


__all__ = ["verify"]
