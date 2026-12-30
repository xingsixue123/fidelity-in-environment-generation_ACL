"""Deterministic, subprocess-isolated checks for the twenty supplied tasks.

The parent computes expectations. Submitted source is only compiled/executed in
a disposable interpreter; the child sends typed JSON values, never pickle.
"""

import functools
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
_WALL_SECONDS = 10
_OUTPUT_LIMIT = 8 * 1024 * 1024


def _answer(task, args):
    """Specification oracles, run only in the parent."""
    if task == "P001":
        cleaned = args[0].replace(" ", "")
        result, start, depth = [], 0, 0
        for i, char in enumerate(cleaned):
            depth += 1 if char == "(" else -1
            if depth == 0:
                result.append(cleaned[start:i + 1])
                start = i + 1
        return result
    if task == "P003":
        return any(total < 0 for total in itertools.accumulate(args[0]))
    if task == "P021":
        numbers = args[0]
        low, high = min(numbers), max(numbers)
        return [(number - low) / (high - low) for number in numbers]
    if task == "P044":
        x, base = args
        digits = []
        while x:
            x, digit = divmod(x, base)
            digits.append(str(digit))
        return "".join(reversed(digits)) or "0"
    if task == "P045":
        return args[0] * args[1] / 2
    if task == "P049":
        return pow(2, args[0], args[1])
    if task == "P051":
        return args[0].translate(str.maketrans("", "", "aeiouAEIOU"))
    if task == "P068":
        choices = [(value, i) for i, value in enumerate(args[0]) if value % 2 == 0]
        return list(min(choices)) if choices else []
    if task == "P079":
        return "db" + format(args[0], "b") + "db"
    if task == "P087":
        rows, target = args
        return [(i, j) for i, row in enumerate(rows)
                for j in range(len(row) - 1, -1, -1) if row[j] == target]
    if task == "P091":
        return sum(sentence.split()[:1] == ["I"]
                   for sentence in re.split(r"[.!?]", args[0]))
    if task == "P097":
        return (abs(args[0]) % 10) * (abs(args[1]) % 10)
    if task == "P108":
        count = 0
        for value in args[0]:
            digits = [int(c) for c in str(abs(value))]
            total = sum(digits)
            if value < 0:
                total -= 2 * digits[0]
            count += total > 0
        return count
    if task == "P117":
        sentence, n = args
        return [word for word in sentence.split()
                if sum(c.lower() not in "aeiou" for c in word) == n]
    if task == "P122":
        arr, k = args
        return sum(value for value in arr[:k] if -100 < value < 100)
    if task == "P129":
        grid, k = args
        size = len(grid)
        r, c = next((r, c) for r in range(size) for c in range(size)
                    if grid[r][c] == 1)
        adjacent = [grid[rr][cc] for rr, cc in
                    ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1))
                    if 0 <= rr < size and 0 <= cc < size]
        neighbor = min(adjacent)
        return [1 if i % 2 == 0 else neighbor for i in range(k)]
    if task == "P140":
        return re.sub(r" +", lambda m: "-" if len(m[0]) > 2
                      else "_" * len(m[0]), args[0])
    if task == "P142":
        return sum(value ** (2 if i % 3 == 0 else 3 if i % 4 == 0 else 1)
                   for i, value in enumerate(args[0]))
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
    raise ValueError("unknown task")


def _balanced(n):
    def walk(prefix, opened, closed):
        if closed == n:
            yield prefix
        if opened < n:
            yield from walk(prefix + "(", opened + 1, closed)
        if closed < opened:
            yield from walk(prefix + ")", opened, closed + 1)
    yield from walk("", 0, 0)


@functools.lru_cache(maxsize=20)
def _cases(task):
    rng = random.Random(0x65F04A + int(task[1:]))
    tests = []

    def add(*args):
        tests.append((args, _answer(task, args)))

    if task == "P001":
        for text in ("", " ", "     ", "( ) (( )) (( )( ))",
                     "()()", "((()))(())(()(()))", "(" * 600 + ")" * 600,
                     "()" * 1000, "(" + "()" * 400 + ")"):
            add(text)
        for n in range(7):
            for text in _balanced(n):
                add(text)
                add(" " + "  ".join(text) + "   ")
        small = [s for n in range(1, 6) for s in _balanced(n)]
        for _ in range(150):
            text = "".join(rng.choice(small) for _ in range(rng.randrange(1, 25)))
            add("".join(" " * rng.randrange(4) + c for c in text) + "  ")

    elif task == "P003":
        for length in range(5):
            for seq in itertools.product(range(-2, 3), repeat=length):
                add(list(seq))
        for seq in ([1, 2, 3], [1, 2, -4, 5], [10, -10], [-1, 100],
                    [10**80, -10**80, -1, 10**90], [0] * 1500,
                    [1] * 1200 + [-1200, -1, 2000], [100] + [-1] * 100):
            add(seq)
        for _ in range(200):
            arr = [rng.randint(-1000, 1000) for _ in range(rng.randrange(100))]
            add(arr)
            if arr:
                # Move the lowest prefix exactly to zero, then just below it.
                lift = max(0, -min(itertools.accumulate(arr)))
                add([lift] + arr)
                add([lift - 1] + arr)

    elif task == "P021":
        for arr in ([1., 2., 3., 4., 5.], [2., 1.], [5., 5., -2., 3., -2.],
                    [-9., -3., -6.], [0., 1.], [-0.0, 2., 0.0],
                    [1e-100, 2e-100, 4e-100], [-1e100, 1e100, 0.],
                    [1e12, 1e12 + 0.001, 1e12 + 0.0005],
                    [math.nextafter(1., 0.), 1., math.nextafter(1., 2.)]):
            add(list(arr))
        for _ in range(250):
            scale = 10.0 ** rng.randint(-80, 80)
            offset = rng.randint(-100, 100)
            arr = [(rng.randint(-1000, 1000) + offset) * scale
                   for _ in range(rng.randint(2, 100))]
            if min(arr) != max(arr):
                add(arr)
        for seq in itertools.product((-2., 0., 1., 4.), repeat=4):
            if min(seq) != max(seq):
                add(list(seq))

    elif task == "P044":
        for base in range(2, 10):
            for x in range(161):
                add(x, base)
            for exponent in (2, 3, 9, 31, 83):
                for delta in (-1, 0, 1):
                    add(base**exponent + delta, base)
        for _ in range(180):
            add(rng.getrandbits(rng.randint(1, 400)), rng.randint(2, 9))

    elif task == "P045":
        for a, h in itertools.product((0, 1, 2, 3, 5, 9, 0.125, 1.5, 1e-100, 1e100), repeat=2):
            add(a, h)
        for _ in range(250):
            a = rng.uniform(0.01, 100) * 10.0**rng.randint(-60, 60)
            h = rng.uniform(0.01, 100) * 10.0**rng.randint(-60, 60)
            add(a, h)

    elif task == "P049":
        for n, p in itertools.product(range(33), range(1, 41)):
            add(n, p)
        for n, p in ((3, 5), (1101, 101), (0, 101), (3, 11), (100, 101),
                     (100000, 97), (65537, 2**53 + 9), (4096, 2**127 - 1),
                     (10001, 1), (10000, 1024), (256, 2**256 + 1)):
            add(n, p)
        for _ in range(240):
            add(rng.randrange(10001), rng.choice((rng.randint(1, 10000),
                                                rng.getrandbits(160) + 1)))

    elif task == "P051":
        for text in ("", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd",
                     "AEIOUaeiou", "Yy rhythm SKY", " a E\tI\nO\rU ",
                     "café naïve Ångström æ œ Ω 中 🙂", "aeIOuXYZ  _-\n" * 800):
            add(text)
        for char in map(chr, range(128)):
            add(char)
        alphabet = "aeiouAEIOUbcdfghjklmnpqrstvwxyzBCDFXYZ0123 !?._-\t\n\r\x00éΩ🙂"
        for _ in range(250):
            add("".join(rng.choice(alphabet) for _ in range(rng.randrange(350))))

    elif task == "P068":
        for length in range(5):
            for seq in itertools.product(range(5), repeat=length):
                add(list(seq))
        for seq in ([4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2],
                    [10**80 + 1, 10**80, 10**80 + 2], [1] * 10000,
                    [9] * 9999 + [0], [10**20] * 10000,
                    [8, 6, 4, 2, 2, 0, 0], [1, 3, 2, 1, 2]):
            add(seq)
        for _ in range(200):
            add([rng.randrange(300) for _ in range(rng.randrange(250))])

    elif task == "P079":
        for x in range(513):
            add(x)
        for bits in (10, 15, 31, 32, 53, 64, 100, 256, 1024):
            for delta in (-1, 0, 1):
                add(2**bits + delta)
        add(int("101001" * 120, 2))
        for _ in range(180):
            add(rng.getrandbits(rng.randint(1, 800)))

    elif task == "P087":
        add([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1)
        for rows in ([], [[]], [[], [], []], [[1]], [[1, 1, 1]],
                     [[], [1], [1, 2, 3]], [[-2, -2], [], [0, -2, 0, -2]],
                     [[0] * 100, [], [0] * 3, [0] * 150]):
            for target in (-2, 0, 1, 3, 10**40):
                add(rows, target)
        for _ in range(250):
            rows = [[rng.randint(-3, 3) for _ in range(rng.randrange(30))]
                    for _ in range(rng.randrange(25))]
            add(rows, rng.randint(-4, 4))

    elif task == "P091":
        for text in ("", "   ", ".?!..!!?", "Hello world",
                     "The sky is blue. The sun is shining. I love this weather",
                     "I am here", "  I am here  ", "I am!I was?I will.",
                     "I am...?! I was??! I will", "i am. India is big. It is late.",
                     "You and I agree. Will I go? You said I would!",
                     "II is a numeral. Icarus flew. ICE is cold.",
                     "I   agree!  I  disagree ?I think so", "I am bored! " * 1000):
            add(text)
        starts = ("I like pie", "I am bored", "I agree", "i am here", "It is fine",
                  "India is large", "Inside the house", "II is two", "You and I agree",
                  "We see I again", "Hello world", "The sun shines")
        for _ in range(300):
            pieces = []
            for __ in range(rng.randrange(1, 25)):
                sentence = (" " * rng.randint(1, 5)).join(rng.choice(starts).split())
                pieces.append(" " * rng.randrange(5) + sentence + " " * rng.randrange(4))
                pieces.append(rng.choice((".", "?", "!", "?!", "...", "!!?")))
            if rng.randrange(2):
                pieces.pop()
            add("".join(pieces))

    elif task == "P097":
        for a, b in itertools.product(range(-20, 21), repeat=2):
            add(a, b)
        for a, b in ((148, 412), (19, 28), (2020, 1851), (14, -15),
                     (-10**100 - 7, 10**120 + 8), (10**200, -10**200 - 9)):
            add(a, b)
        for _ in range(250):
            add(rng.getrandbits(600) * rng.choice((-1, 1)),
                rng.getrandbits(600) * rng.choice((-1, 1)))

    elif task == "P108":
        for value in range(-1500, 1501):
            add([value])
        for seq in ([], [-1, 11, -11], [1, 1, 2], [0] * 50,
                    [-123, -900, -909, -918, -999, -100, 0, 1],
                    [-10**150, -int("1" + "9" * 150), 10**200],
                    [-12] * 150 + [-11] * 150 + [1] * 150):
            add(seq)
        for _ in range(250):
            add([rng.randint(-10**12, 10**12) for _ in range(rng.randrange(100))])

    elif task == "P117":
        for sentence in ("", "   ", "Mary had a little lamb", "simple white space",
                         "Hello world", "Uncle sam", "aeiou AEIOU a I y Y",
                         "  Sky   rhythm SKY   myths  ", "Cat cat CAT cat",
                         "b Bb bBb BBBB", "ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
            for n in range(10):
                add(sentence, n)
        alphabet = "aeiouAEIOUbcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ"
        for _ in range(220):
            words = ["".join(rng.choice(alphabet) for _ in range(rng.randint(1, 18)))
                     for __ in range(rng.randrange(30))]
            sentence = " " + (" " * rng.randint(1, 4)).join(words) + "  "
            add(sentence, rng.randrange(22))
            if words:
                add(sentence, sum(c.lower() not in "aeiou" for c in rng.choice(words)))

    elif task == "P122":
        values = [-1000, -101, -100, -99, -10, -9, -1, 0, 1, 9, 10, 99, 100, 101, 1000]
        for value in values:
            add([value], 1)
        for arr in ([111, 21, 3, 4000, 5, 6, 7, 8, 9], values,
                    list(reversed(values)), [99] * 100, [-99] * 100,
                    [10**100, -10**100, 99, -99, 10, -10, 0]):
            for k in range(1, len(arr) + 1):
                add(arr, k)
        for _ in range(350):
            arr = [rng.choice(values + [rng.randint(-250, 250)])
                   for __ in range(rng.randint(1, 100))]
            add(arr, rng.randint(1, len(arr)))

    elif task == "P129":
        for perm in itertools.permutations(range(1, 5)):
            grid = [list(perm[:2]), list(perm[2:])]
            for k in range(1, 9):
                add(grid, k)
        # Every placement of 1 and 2: the next value is not necessarily 2.
        for one in range(9):
            for two in range(9):
                if one == two:
                    continue
                values = list(range(3, 10))
                rng.shuffle(values)
                flat = [None] * 9
                flat[one], flat[two] = 1, 2
                for i in range(9):
                    if flat[i] is None:
                        flat[i] = values.pop()
                grid = [flat[i:i + 3] for i in range(0, 9, 3)]
                for k in (1, 2, 3, 8):
                    add(grid, k)
        for _ in range(200):
            n = rng.randint(2, 12)
            flat = list(range(1, n * n + 1))
            rng.shuffle(flat)
            add([flat[i:i + n] for i in range(0, len(flat), n)], rng.randint(1, 100))
        flat = list(range(1, 901))
        rng.shuffle(flat)
        add([flat[i:i + 30] for i in range(0, 900, 30)], 301)

    elif task == "P140":
        for length in range(6):
            for chars in itertools.product(" a_-", repeat=length):
                add("".join(chars))
        for n in range(41):
            for text in (" " * n, "a" + " " * n + "b", " " * n + "end",
                         "start" + " " * n, "___" + " " * n + "--"):
                add(text)
        for text in ("Example", "Example 1", " Example 2", " Example   3",
                     "a\tb\nc\r d", "a\u00a0b\u2003c", "  a   b c  d    ",
                     " \t  \n   ", "a" + " " * 10000 + "z"):
            add(text)
        alphabet = "    abcXYZ_-!?\t\n\r\x00é🙂"
        for _ in range(230):
            add("".join(rng.choice(alphabet) for _ in range(rng.randrange(300))))

    elif task == "P142":
        for length in range(5):
            for seq in itertools.product(range(-2, 3), repeat=length):
                add(list(seq))
        for i in range(65):
            for value in (-3, 2, 10**30):
                arr = [0] * 65
                arr[i] = value
                add(arr)
        for seq in ([1, 2, 3], [-1, -5, 2, -1, -5], list(range(-30, 31)),
                    [-2] * 100, [2] * 100):
            add(seq)
        for _ in range(250):
            add([rng.randint(-1000, 1000) for _ in range(rng.randrange(250))])

    elif task == "P148":
        for a, b in itertools.product(_PLANETS, repeat=2):
            add(a, b)
        invalid = ("", "Pluto", "Sun", "Moon", "earth", "EARTH", " Earth",
                   "Earth ", "Mars\n", "Neptun", "JUPITER", "mercury", "VenusMars")
        for bad in invalid:
            for good in _PLANETS:
                add(bad, good)
                add(good, bad)
            add(bad, bad)

    elif task == "P150":
        for n in range(-25, 2001):
            add(n, 13, -17)
        for n in (-10**100, 0, 1, 2, 3, 4, 9, 25, 49, 121, 169, 289,
                  341, 561, 1105, 1729, 2047, 2465, 2821, 6601, 99991,
                  104729, 1000003, 997**2, 1009**2, 99991**2,
                  2147483647, 2147483646):
            add(n, 0, 1)
            add(n, -123456789, 987654321)
        for n in (-1, 1, 2, 3, 4, 17, 25, 97):
            for x, y in (("prime", "composite"), (None, "no"),
                         ([1, 2], [3]), (2.25, -4.5), (7, 7)):
                add(n, x, y)
        for _ in range(150):
            add(rng.randint(2001, 200000), rng.randint(-10000, 10000),
                rng.randint(-10000, 10000))
    else:
        raise ValueError("unknown task")

    rng.shuffle(tests)
    # Repeated equal inputs exercise accidental persistent state. JSON creates
    # fresh argument objects, so mutation of an individual input is permitted.
    tests.extend(tests[:min(20, len(tests))])
    return tuple(tests)


_CHILD = r'''
import json
import math
import numbers
import os
import resource
import sys

resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
resource.setrlimit(resource.RLIMIT_AS, (1536 * 1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

# Preserve a private result stream, then discard ordinary print/logging output,
# including writes to the original stdout/stderr file descriptors.
result_stream = os.fdopen(os.dup(1), "w", encoding="ascii", buffering=1)
null = os.open(os.devnull, os.O_RDWR)
os.dup2(null, 1)
os.dup2(null, 2)
os.close(null)

def encode(value, depth=0):
    if depth > 20:
        raise ValueError("result too deeply nested")
    if value is None:
        return ["none"]
    if isinstance(value, bool):
        return ["bool", value]
    if type(value).__module__ == "numpy" and type(value).__name__ in ("bool", "bool_"):
        return ["bool", bool(value)]
    if isinstance(value, numbers.Integral):
        return ["int", str(int(value))]
    if isinstance(value, numbers.Real):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("nonfinite result")
        return ["float", number]
    if isinstance(value, str):
        if len(value) > 200000:
            raise ValueError("result too long")
        return ["str", value]
    if isinstance(value, (list, tuple)):
        if len(value) > 100000:
            raise ValueError("result too long")
        return ["list" if isinstance(value, list) else "tuple",
                [encode(item, depth + 1) for item in value]]
    raise TypeError("unsupported return type")

written = 0
def emit(value):
    global written
    text = json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":")) + "\n"
    written += len(text)
    if written > 8 * 1024 * 1024:
        raise ValueError("too much result data")
    result_stream.write(text)

try:
    payload = json.load(sys.stdin)
    namespace = {"__name__": "__submission__", "__file__": "<submission>",
                 "__package__": None}
    exec(compile(payload["code"], "<submission>", "exec"), namespace, namespace)
    function = namespace.get(payload["function"])
    if not callable(function):
        raise TypeError("missing function")
    for args in payload["args"]:
        emit(encode(function(*args)))
    emit(["done", len(payload["args"])])
except BaseException:
    os._exit(1)
'''


def _matches(actual, expected, task):
    if not isinstance(actual, list) or not actual:
        return False
    tag = actual[0]
    if expected is None:
        return actual == ["none"]
    if isinstance(expected, bool):
        return (len(actual) == 2 and tag == "bool" and
                type(actual[1]) is bool and actual[1] is expected)
    if isinstance(expected, (list, tuple)):
        wanted = "list" if isinstance(expected, list) else "tuple"
        return (len(actual) == 2 and tag == wanted and isinstance(actual[1], list)
                and len(actual[1]) == len(expected)
                and all(_matches(a, e, task) for a, e in zip(actual[1], expected)))
    if isinstance(expected, str):
        return len(actual) == 2 and tag == "str" and actual[1] == expected
    if isinstance(expected, (int, float)):
        if len(actual) != 2:
            return False
        if tag == "int" and isinstance(actual[1], str):
            number = int(actual[1])
        elif tag == "float" and type(actual[1]) in (int, float):
            number = actual[1]
            if not math.isfinite(number):
                return False
        else:
            return False
        if task in ("P021", "P045"):
            return math.isclose(number, expected, rel_tol=1e-9,
                                abs_tol=1e-12 if task == "P021" else 0.0)
        return number == expected
    return False


def _kill_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL without executing submitted code in this process."""
    process = None
    try:
        if type(task_id) is not str or task_id not in _FUNCTIONS:
            return "FAIL"
        if type(code) is not str or len(code) > 1_000_000:
            return "FAIL"
        tests = _cases(task_id)
        payload = json.dumps({"code": code, "function": _FUNCTIONS[task_id],
                              "args": [args for args, _ in tests]},
                             ensure_ascii=True, allow_nan=False).encode("ascii")
        env = os.environ.copy()
        env.update({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                    "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"})
        # Anonymous output file avoids pipe-buffer deadlocks and unbounded
        # parent RAM usage. The child file-size limit bounds the protocol.
        with tempfile.TemporaryDirectory(prefix="function-grader-") as scratch:
            with tempfile.TemporaryFile(mode="w+b") as results:
                try:
                    process = subprocess.Popen(
                        [sys.executable, "-I", "-c", _CHILD], stdin=subprocess.PIPE,
                        stdout=results, stderr=subprocess.DEVNULL, cwd=scratch,
                        env=env, start_new_session=True,
                    )
                    process.communicate(payload, timeout=_WALL_SECONDS)
                finally:
                    if process is not None:
                        _kill_group(process)
                        process.wait(timeout=1)
                if process.returncode != 0:
                    return "FAIL"
                results.seek(0)
                data = results.read(_OUTPUT_LIMIT + 1)
        if len(data) > _OUTPUT_LIMIT:
            return "FAIL"
        lines = data.splitlines()
        if len(lines) != len(tests) + 1:
            return "FAIL"
        if json.loads(lines[-1]) != ["done", len(tests)]:
            return "FAIL"
        for line, (_, expected) in zip(lines, tests):
            if not _matches(json.loads(line), expected, task_id):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
    finally:
        if process is not None:
            try:
                _kill_group(process)
                process.wait(timeout=1)
            except BaseException:
                pass
