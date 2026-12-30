"""Deterministic, subprocess-based hidden tests for the supplied twenty tasks."""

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
_MAX_RESULT_BYTES = 8 * 1024 * 1024


def _oracle(task, args):
    """Specification-derived answers; this code never runs in the submission."""
    if task == "P001":
        result, group, depth = [], "", 0
        for char in args[0].replace(" ", ""):
            group += char
            depth += 1 if char == "(" else -1
            if depth == 0:
                result.append(group)
                group = ""
        return result
    if task == "P003":
        return any(balance < 0 for balance in itertools.accumulate(args[0]))
    if task == "P021":
        lo, hi = min(args[0]), max(args[0])
        return [(value - lo) / (hi - lo) for value in args[0]]
    if task == "P044":
        number, base = args
        result = ""
        while number:
            number, remainder = divmod(number, base)
            result = str(remainder) + result
        return result or "0"
    if task == "P045":
        return args[0] * args[1] / 2
    if task == "P049":
        return pow(2, args[0], args[1])
    if task == "P051":
        return re.sub("[aeiouAEIOU]", "", args[0])
    if task == "P068":
        choices = [(value, index) for index, value in enumerate(args[0])
                   if value % 2 == 0]
        return list(min(choices)) if choices else []
    if task == "P079":
        return "db" + format(args[0], "b") + "db"
    if task == "P087":
        rows, target = args
        return sorted([(r, c) for r, row in enumerate(rows)
                       for c, value in enumerate(row) if value == target],
                      key=lambda pair: (pair[0], -pair[1]))
    if task == "P091":
        return sum(bool(words) and words[0] == "I"
                   for words in (part.split() for part in re.split(r"[.?!]", args[0])))
    if task == "P097":
        return (abs(args[0]) % 10) * (abs(args[1]) % 10)
    if task == "P108":
        result = 0
        for number in args[0]:
            digits = [int(digit) for digit in str(abs(number))]
            total = sum(digits) - (2 * digits[0] if number < 0 else 0)
            result += total > 0
        return result
    if task == "P117":
        return [word for word in args[0].split()
                if sum(c.lower() not in "aeiou" for c in word) == args[1]]
    if task == "P122":
        return sum(value for value in args[0][:args[1]] if abs(value) < 100)
    if task == "P129":
        grid, length = args
        n = len(grid)
        row, col = min(itertools.product(range(n), repeat=2),
                       key=lambda cell: grid[cell[0]][cell[1]])
        result = [grid[row][col]]
        for _ in range(length - 1):
            neighbors = [(r, c) for r, c in
                         ((row - 1, col), (row + 1, col),
                          (row, col - 1), (row, col + 1))
                         if 0 <= r < n and 0 <= c < n]
            row, col = min(neighbors, key=lambda cell: grid[cell[0]][cell[1]])
            result.append(grid[row][col])
        return result
    if task == "P140":
        return re.sub(r" +", lambda match: "_" * len(match[0])
                      if len(match[0]) <= 2 else "-", args[0])
    if task == "P142":
        return sum(value ** (2 if index % 3 == 0 else 3 if index % 4 == 0 else 1)
                   for index, value in enumerate(args[0]))
    if task == "P148":
        if any(planet not in _PLANETS for planet in args):
            return ()
        lo, hi = sorted(_PLANETS.index(planet) for planet in args)
        return _PLANETS[lo + 1:hi]
    if task == "P150":
        n, x, y = args
        prime = n >= 2 and all(n % divisor for divisor in range(2, math.isqrt(n) + 1))
        return x if prime else y
    raise ValueError("unknown task")


def _cases(task):
    """Examples, exhaustive small domains, boundaries, and fixed-seed cases."""
    rng = random.Random(736291 + int(task[1:]))
    cases = []

    def add(*args):
        cases.append((args, _oracle(task, args)))

    if task == "P001":
        for text in ("", " ", "   ", "()", "( ) (( )) (( )( ))", "()()",
                     "(()())(())()", "  (  ( ) ( ( ) ) )   ()  "):
            add(text)
        # All Dyck words through six pairs, including adjacent top-level groups.
        def balanced(prefix, opened, closed, size):
            if closed == size:
                add(prefix)
            else:
                if opened < size:
                    balanced(prefix + "(", opened + 1, closed, size)
                if closed < opened:
                    balanced(prefix + ")", opened, closed + 1, size)
        for size in range(1, 7):
            balanced("", 0, 0, size)
        for _ in range(65):
            parts = []
            for _ in range(rng.randrange(1, 20)):
                group = "()"
                for _ in range(rng.randrange(12)):
                    group = "(" + group + ")" if rng.randrange(2) else group + "()"
                parts.append(group)
            add(" " * rng.randrange(4) + "".join(
                char + " " * rng.randrange(4) for char in "".join(parts)))
        add("(" * 400 + ")" * 400 + "()" * 200)
    elif task == "P003":
        for values in ([], [1, 2, 3], [1, 2, -4, 5], [0], [-1, 2],
                       [2, -2], [5, -6, 100], [10**30, -10**30, -1, 2]):
            add(values)
        for size in range(6):
            for values in itertools.product((-2, 0, 2), repeat=size):
                add(list(values))
        for _ in range(80):
            add([rng.randrange(-50, 60) for _ in range(rng.randrange(1, 101))])
        add([1, -1] * 2000)
        add([1, -1] * 2000 + [-1, 100])
    elif task == "P021":
        for values in ([1., 2., 3., 4., 5.], [2., 1.], [0., 1.],
                       [-9., -6., -3.], [8., 4., 6., 8., 4.],
                       [-100., 0., 100.], [1.25, 1.75, 1.5],
                       [1e-100, 2e-100, 4e-100], [-1e100, 0., 1e100],
                       [1e12, 1e12 + .25, 1e12 + 1.]):
            add(values)
        for size in range(2, 5):
            for values in itertools.product((-2., 0., 3.), repeat=size):
                if min(values) != max(values):
                    add(list(values))
        for _ in range(90):
            values = [rng.randrange(-10000, 10001) / 8
                      for _ in range(rng.randrange(2, 81))]
            if min(values) != max(values):
                add(values)
        add([float(i % 37 - 18) for i in range(2000)])
    elif task == "P044":
        for base in range(2, 10):
            for value in range(65):
                add(value, base)
            for exponent in (3, 6, 12, 30):
                for delta in (-1, 0, 1):
                    add(base ** exponent + delta, base)
            for _ in range(15):
                add(rng.getrandbits(rng.randrange(1, 257)), base)
    elif task == "P045":
        for a, h in ((5, 3), (1, 1), (2, 3), (7, 5), (1.5, 2.5),
                     (0.125, 0.25), (0.001, 1234.5), (1e100, 1e100),
                     (1e-8, 1e8), (10**12 + 1, 3)):
            add(a, h)
        for a in range(1, 15):
            for h in range(1, 15):
                add(a, h)
        for _ in range(80):
            add(rng.randrange(1, 100001) / 16, rng.randrange(1, 100001) / 32)
    elif task == "P049":
        for n in range(21):
            for p in range(1, 26):
                add(n, p)
        for n, p in ((1101, 101), (0, 101), (100, 101), (1024, 97), (9999, 2),
                     (4096, 2**63 - 1), (12345, 10**30 + 7),
                     (100000, 1009), (123456, 2**32), (1000000, 65537)):
            add(n, p)
        for _ in range(80):
            add(rng.randrange(0, 6000), rng.randrange(1, 10000))
    elif task == "P051":
        for text in ("", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd",
                     "aeiouAEIOU", "yY", "The QUICK Brown Fox!", " A E I O U ",
                     "a\tE\ni\rO u", "0123456789_!?", "naïve café ÅÉ 漢字🙂"):
            add(text)
        for char in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ":
            add(char)
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ 01234\n\t!?_-é🙂"
        for _ in range(100):
            add("".join(rng.choice(alphabet) for _ in range(rng.randrange(200))))
        add("aeIOuY bcd\n" * 500)
    elif task == "P068":
        for values in ([], [4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2],
                       [1, 3, 5], [10, 4, 4, 2, 2], [10**40 + 2, 10**40]):
            add(values)
        for size in range(5):
            for values in itertools.product((0, 1, 2, 4), repeat=size):
                add(list(values))
        for _ in range(90):
            add([rng.randrange(1000) for _ in range(rng.randrange(100))])
        add([7] * 9999 + [2])
        add([8] + [3] * 9998 + [8])
        add([3] * 10000)
    elif task == "P079":
        for value in range(257):
            add(value)
        for exponent in (9, 16, 31, 32, 53, 63, 64, 100, 255):
            for delta in (-1, 0, 1):
                add(2**exponent + delta)
        for _ in range(65):
            add(rng.getrandbits(rng.randrange(1, 257)))
    elif task == "P087":
        add([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1)
        add([], 1)
        add([[], [1], [1, 2, 3]], 3)
        add([[], [], []], 0)
        add([[2, 2, 2], [], [2], [2, 2]], 2)
        rows = [[], [0], [1], [0, 0], [0, 1], [1, 0], [1, 1]]
        for row1, row2 in itertools.product(rows, repeat=2):
            for target in (0, 1, 2):
                add([row1, row2], target)
        for _ in range(100):
            add([[rng.randrange(-3, 4) for _ in range(rng.randrange(25))]
                 for _ in range(rng.randrange(20))], rng.randrange(-4, 5))
        add([[9] * 300, [], [9], [9] * 200], 9)
    elif task == "P091":
        for text in ("Hello world", "The sky is blue. The sun is shining. I love this weather",
                     "", " ", ".?!", "I", "I.", "I?I!I.", " I am here ",
                     "Ice is cold. India is large! I agree", "i am here. You and I", "I I I",
                     "I am.  I was?\nI will!\tI can", "... I ...?! I!!", "It is I. Is it I?",
                     "I\tlike tabs!\n\nI\nlike newlines", "I’m ready. I'm ready. I am ready"):
            add(text)
        starts = ("I", "I am ready", "I think I can", "Ice melts", "Inside is warm",
                  "i am ready", "You and I", "We think I can", "", "They listen")
        for sentence in starts:
            for delimiter in (".", "?", "!"):
                add("  " + sentence + delimiter + " I")
        for _ in range(120):
            add("".join(rng.choice(("", " ", "   ", "\n", "\t"))
                        + rng.choice(starts) + rng.choice((".", "?", "!", "?!", "..."))
                        for _ in range(rng.randrange(1, 30))))
    elif task == "P097":
        for a in range(-15, 16):
            for b in range(-15, 16):
                add(a, b)
        for a, b in ((148, 412), (19, 28), (2020, 1851), (14, -15),
                     (-999, -102), (10**80 + 7, -(10**79 + 8))):
            add(a, b)
        for _ in range(70):
            add(rng.randrange(-10**15, 10**15), rng.randrange(-10**15, 10**15))
    elif task == "P108":
        for values in ([], [-1, 11, -11], [1, 1, 2], [0], [-123], [-111],
                       [-10, -11, -12, -19, -20, -21, -22, -23, -99, -90],
                       [-1000009, -9000001, -1000001, -(10**80 + 9), 10**80]):
            add(values)
        for number in range(-250, 101):
            add([number])
        for _ in range(100):
            add([rng.randrange(-999999, 100000) for _ in range(rng.randrange(80))])
        add([-11, -12, 0, 1, -9001, -1999] * 200)
    elif task == "P117":
        for text, count in (("Mary had a little lamb", 4), ("Mary had a little lamb", 3),
                            ("simple white space", 2), ("Hello world", 4), ("Uncle sam", 3),
                            ("", 0), ("", 5), ("   ", 1), ("aeiou AEIOU a I", 0),
                            ("y Y rhythm RHYTHM", 6), ("  cat   cat A bcd  ", 2),
                            ("BCDFgh XYZ aeioU", 3), ("a bb ccc dddd", 10)):
            add(text, count)
        words = ("a", "I", "AEIOU", "y", "Mary", "bcd", "little", "World", "rhythm", "YELLOW")
        for word in words:
            for count in range(8):
                add(word, count)
        for _ in range(100):
            text = " " * rng.randrange(3) + "".join(
                rng.choice(words) + " " * rng.randrange(1, 5)
                for _ in range(rng.randrange(30)))
            add(text, rng.randrange(9))
    elif task == "P122":
        add([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4)
        for value in (-1001, -101, -100, -99, -98, -10, -9, -1, 0, 1, 9, 10, 98, 99, 100, 101, 1001):
            add([value], 1)
        for values in ([100, 99, -99, -100, 5], [-10, -99, 99, 10], [5, 90, -80, 1000],
                       [0, 0, 100], [10**60, -(10**60), 12]):
            for count in range(1, len(values) + 1):
                add(values, count)
        choices = (-1000, -101, -100, -99, -10, -9, 0, 9, 10, 99, 100, 101, 1000)
        for _ in range(150):
            values = [rng.choice(choices) if rng.randrange(2) else rng.randrange(-500, 501)
                      for _ in range(rng.randrange(1, 101))]
            add(values, rng.randrange(1, len(values) + 1))
        add([99] * 100, 100)
        add([-99] * 100, 100)
    elif task == "P129":
        add([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3)
        add([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1)
        for cells in itertools.permutations(range(1, 5)):
            grid = [list(cells[:2]), list(cells[2:])]
            for length in (1, 2, 3, 4, 7, 12):
                add(grid, length)
        # Put 1 at every possible edge/interior position with many arrangements.
        for n in (3, 4, 5):
            for position in range(n * n):
                cells = list(range(2, n * n + 1))
                rng.shuffle(cells)
                cells.insert(position, 1)
                grid = [cells[row * n:(row + 1) * n] for row in range(n)]
                add(grid, rng.choice((2, 3, 6, 11, 24)))
        for _ in range(70):
            n = rng.randrange(2, 9)
            cells = list(range(1, n * n + 1))
            rng.shuffle(cells)
            add([cells[row * n:(row + 1) * n] for row in range(n)], rng.randrange(1, 51))
        add([[2, 9, 3], [8, 1, 7], [4, 6, 5]], 1001)
    elif task == "P140":
        for text in ("Example", "Example 1", " Example 2", " Example   3", "", "a_b-c",
                     "\t \n  \t   \r", " a  b   c    d     e ", "é  漢字   🙂"):
            add(text)
        for size in range(31):
            spaces = " " * size
            for text in (spaces, spaces + "a", "a" + spaces, "a" + spaces + "b"):
                add(text)
        for _ in range(100):
            add("".join(rng.choice(("a", "B", "_", "-", "\n", "\t", "12"))
                        + " " * rng.randrange(9) for _ in range(rng.randrange(30))))
        add("x" + " " * 10000 + "y")
    elif task == "P142":
        for values in ([1, 2, 3], [], [-1, -5, 2, -1, -5], [-2], [0],
                       list(range(-15, 16)), [2] * 49, [-2] * 49):
            add(values)
        # A single nonzero isolates each index, especially 0, 12, 24 and 36.
        for index in range(49):
            for value in (-3, 2):
                values = [0] * 49
                values[index] = value
                add(values)
        for _ in range(100):
            add([rng.randrange(-20, 21) for _ in range(rng.randrange(101))])
        add([10**20, -10**20, 2, -3, -10**20] * 20)
    elif task == "P148":
        for first, second in itertools.product(_PLANETS, repeat=2):
            add(first, second)
        invalid = ("", "mercury", "earth", "EARTH", " Earth", "Earth ", "Pluto",
                   "Sun", "Moon", "Mars\n", "MARS", "JupitER", "earth Mars", "Venusx")
        for wrong in invalid:
            for planet in _PLANETS:
                add(wrong, planet)
                add(planet, wrong)
            add(wrong, wrong)
    elif task == "P150":
        add(7, 34, 12)
        add(15, 8, 5)
        for n in range(-20, 501):
            add(n, 17, -31)
        for n in (561, 1105, 1729, 2047, 2465, 2821, 6601, 9999, 10001,
                  99991, 104729, 997**2, 101**2, 211**2, -10**30):
            add(n, -987654321, 123456789)
        for _ in range(80):
            add(rng.randrange(-100, 20000), rng.randrange(-10000, 10000),
                rng.randrange(-10000, 10000))
        for n in (0, 1, 2, 4, 17, 25):
            add(n, 0, 10**40)
            add(n, -10**40, 0)
    else:
        raise ValueError("unknown task")

    # Identical inputs after unrelated calls expose accidental persistent state.
    cases.extend(cases[:3])
    return cases


# Only inputs and the submitted source enter this process. No expected answers
# or task-specific oracles are imported there. stdout and stderr go to /dev/null.
_RUNNER = r'''
import json
import math
import numbers
import os
import resource
import sys
import types

def main():
    result_fd = int(sys.argv[1])
    resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
    resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    source, name, cases = json.loads(sys.stdin.buffer.read())
    module = types.ModuleType("__submission__")
    module.__file__ = "<submission>"
    sys.modules[module.__name__] = module
    exec(compile(source, "<submission>", "exec", dont_inherit=True), module.__dict__)
    function = module.__dict__.get(name)
    if not callable(function):
        raise TypeError("required function missing")

    def normalize(value, budget, depth=0):
        budget[0] -= 1
        if budget[0] < 0 or depth > 16:
            raise ValueError("oversized or recursive return value")
        if isinstance(value, bool):
            return ["bool", value]
        if isinstance(value, str):
            if len(value) > 1000000:
                raise ValueError("oversized string")
            return ["str", value]
        if isinstance(value, numbers.Integral):
            return ["num", int(value)]
        if isinstance(value, numbers.Real):
            converted = float(value)
            if not math.isfinite(converted):
                raise ValueError("nonfinite result")
            return ["num", converted]
        # numpy.bool_ is neither bool nor numbers.Real, but is a boolean scalar.
        if (type(value).__module__ == "numpy" and type(value).__name__ == "bool_"):
            return ["bool", bool(value)]
        if isinstance(value, (list, tuple)):
            if len(value) > 100000:
                raise ValueError("oversized sequence")
            return ["list" if isinstance(value, list) else "tuple",
                    [normalize(item, budget, depth + 1) for item in value]]
        raise TypeError("unsupported return type")

    results = [normalize(function(*args), [200000]) for args in cases]
    encoded = json.dumps(results, ensure_ascii=True, allow_nan=False,
                         separators=(",", ":")).encode("ascii")
    if len(encoded) > 8 * 1024 * 1024:
        raise ValueError("oversized result set")
    offset = 0
    while offset < len(encoded):
        offset += os.write(result_fd, encoded[offset:])

try:
    main()
except BaseException:
    os._exit(1)
os._exit(0)
'''


def _matches(actual, expected, approximate=False):
    if not isinstance(actual, list) or len(actual) != 2:
        return False
    kind, value = actual
    if isinstance(expected, bool):
        return kind == "bool" and type(value) is bool and value == expected
    if isinstance(expected, str):
        return kind == "str" and type(value) is str and value == expected
    if isinstance(expected, (list, tuple)):
        return (kind == ("list" if isinstance(expected, list) else "tuple")
                and isinstance(value, list) and len(value) == len(expected)
                and all(_matches(got, want, approximate)
                        for got, want in zip(value, expected)))
    if kind != "num" or type(value) not in (int, float):
        return False
    if approximate:
        return math.isfinite(value) and math.isclose(value, expected, rel_tol=1e-9, abs_tol=1e-12)
    return value == expected


def _kill_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; submitted Python executes only in a timed child."""
    process = None
    try:
        if not isinstance(task_id, str) or task_id not in _FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        cases = _cases(task_id)
        payload = json.dumps([code, _FUNCTIONS[task_id], [args for args, _ in cases]],
                             ensure_ascii=True, allow_nan=False).encode("ascii")
        # Keep scratch files with the deliverable, and give each call a private cwd.
        with tempfile.TemporaryDirectory(prefix=".verify-", dir=os.path.dirname(os.path.abspath(__file__))) as scratch:
            with tempfile.TemporaryFile(dir=scratch) as result:
                environment = dict(os.environ)
                environment.update({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                                    "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                                    "PYTHONDONTWRITEBYTECODE": "1"})
                process = subprocess.Popen(
                    [sys.executable, "-I", "-B", "-c", _RUNNER, str(result.fileno())],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    cwd=scratch, env=environment, pass_fds=(result.fileno(),), start_new_session=True,
                )
                try:
                    process.communicate(input=payload, timeout=_WALL_SECONDS)
                finally:
                    # Also stop any ordinary descendants left by the submission.
                    _kill_group(process)
                    process.wait(timeout=1)
                if process.returncode != 0:
                    return "FAIL"
                result.seek(0)
                raw = result.read(_MAX_RESULT_BYTES + 1)
                if len(raw) > _MAX_RESULT_BYTES:
                    return "FAIL"
                actual = json.loads(raw)
        if not isinstance(actual, list) or len(actual) != len(cases):
            return "FAIL"
        approximate = task_id in ("P021", "P045")
        return "PASS" if all(_matches(got, expected, approximate)
                             for got, (_, expected) in zip(actual, cases)) else "FAIL"
    except BaseException:
        return "FAIL"
    finally:
        if process is not None:
            try:
                _kill_group(process)
                process.wait(timeout=1)
                if process.stdin is not None:
                    process.stdin.close()
            except BaseException:
                pass
