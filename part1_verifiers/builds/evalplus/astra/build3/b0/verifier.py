"""Self-contained, deterministic grader for the twenty supplied function tasks.

The submitted source is executed only by an isolated Python subprocess.  Test
inputs and trusted expected answers are built here; only inputs reach the child.
See DECISIONS.md for the domain, comparison, and resource policies.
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
_WALL_SECONDS = 10
_MAX_SOURCE = 1024 * 1024
_MAX_RESULT = 16 * 1024 * 1024

# This runner deliberately contains neither expected answers nor grading logic.
# -I keeps the submission's working directory off the Python import path, while
# retaining installed packages (including numpy).
_RUNNER = r'''
import json
import math
import numbers
import os
import resource
import sys
import types

resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024**2, 16 * 1024**2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

def encode(value, depth=0):
    if depth > 8:
        raise ValueError("result nesting too deep")
    if isinstance(value, bool):
        return ["b", value]
    if isinstance(value, str):
        return ["s", str(value)]
    if isinstance(value, numbers.Integral):
        return ["n", int(value)]
    if isinstance(value, numbers.Real):
        value = float(value)
        if not math.isfinite(value):
            raise ValueError("nonfinite result")
        return ["n", value]
    if isinstance(value, (list, tuple)):
        if len(value) > 100000:
            raise ValueError("result too long")
        return ["l" if isinstance(value, list) else "t",
                [encode(item, depth + 1) for item in value]]
    raise TypeError("unsupported result type")

payload = json.loads(sys.stdin.read())
output_fd = int(sys.argv[1])
module = types.ModuleType("__main__")
module.__file__ = "<submission>"
sys.modules["__main__"] = module
sys.argv = ["<submission>"]
namespace = module.__dict__
exec(compile(payload["code"], "<submission>", "exec"), namespace, namespace)
function = namespace.get(payload["function"])
if not callable(function):
    raise TypeError("required function missing")
answers = []
for arguments in payload["cases"]:
    # Snapshot each result before later calls can mutate a shared return value.
    answers.append(encode(function(*arguments)))
data = json.dumps(answers, allow_nan=False, separators=(",", ":")).encode("utf-8")
if len(data) > 16 * 1024**2:
    raise ValueError("result file too large")
with os.fdopen(output_fd, "wb") as output:
    output.write(data)
'''


def _balanced(n, prefix="", opened=0, closed=0):
    if closed == n:
        yield prefix
    else:
        if opened < n:
            yield from _balanced(n, prefix + "(", opened + 1, closed)
        if closed < opened:
            yield from _balanced(n, prefix + ")", opened, closed + 1)


def _groups(text):
    text = text.replace(" ", "")
    result, start, depth = [], 0, 0
    for i, char in enumerate(text):
        depth += 1 if char == "(" else -1
        if depth == 0:
            result.append(text[start:i + 1])
            start = i + 1
    return result


def _base(x, base):
    if x == 0:
        return "0"
    digits = []
    while x:
        x, digit = divmod(x, base)
        digits.append(str(digit))
    return "".join(reversed(digits))


def _signed_digit_sum(x):
    digits = [int(c) for c in str(abs(x))]
    return sum(digits) - (2 * digits[0] if x < 0 else 0)


def _path(grid, k):
    # Lexicographic minimization chooses the smallest available next value.
    # There are no dead ends and revisits are allowed, so every choice extends.
    n = len(grid)
    row, col = min(itertools.product(range(n), repeat=2),
                   key=lambda pos: grid[pos[0]][pos[1]])
    result = []
    for _ in range(k):
        result.append(grid[row][col])
        adjacent = ((row - 1, col), (row + 1, col),
                    (row, col - 1), (row, col + 1))
        row, col = min(((r, c) for r, c in adjacent
                        if 0 <= r < n and 0 <= c < n),
                       key=lambda pos: grid[pos[0]][pos[1]])
    return result


def _prime(n):
    return n >= 2 and all(n % divisor for divisor in range(2, math.isqrt(n) + 1))


@functools.lru_cache(maxsize=20)
def _suite(task_id):
    rng = random.Random(739391 + int(task_id[1:]))
    cases = []

    def add(arguments, answer):
        cases.append((arguments, answer))

    if task_id == "P001":
        texts = ["", " ", "    ", "( ) (( )) (( )( ))"]
        for n in range(7):
            for word in _balanced(n):
                texts.extend((word, " " + " ".join(word) + "  "))
        for _ in range(150):
            groups = []
            for _ in range(rng.randrange(1, 12)):
                # A random Dyck word built by inserting balanced components.
                word = ""
                for _ in range(rng.randrange(1, 20)):
                    index = rng.randrange(len(word) + 1)
                    word = word[:index] + "()" + word[index:]
                groups.append(word)
            word = "".join(groups)
            texts.append("".join(" " * rng.randrange(4) + c for c in word) + " ")
        texts += ["(" * 200 + ")" * 200, "()" * 1000,
                  "((()())(())) () ((())) (())"]
        for text in texts:
            add([text], _groups(text))

    elif task_id == "P003":
        arrays = [list(xs) for n in range(7)
                  for xs in itertools.product((-3, 0, 2), repeat=n)]
        arrays += [[1, 2, 3], [1, 2, -4, 5], [0], [1, -1], [-1, 2],
                   [10**100, -10**100, -1, 2], [2**53, 1, -2**53, -1],
                   [0] * 1000 + [-1], [1] * 1000 + [-1000],
                   [1] * 1000 + [-1001, 1001]]
        arrays += [[rng.randrange(-1000, 1001) for _ in range(rng.randrange(100))]
                   for _ in range(150)]
        for xs in arrays:
            add([xs], any(total < 0 for total in itertools.accumulate(xs)))

    elif task_id == "P021":
        arrays = [[1., 2., 3., 4., 5.], [1., 2.], [2., 1.], [-5., -1.],
                  [0., 0., 1., 1.], [4., -2., 4., 1., -2.],
                  [0., 1e-100, 2e-100], [-1e100, 0., 1e100],
                  [1e12, 1e12 + .25, 1e12 + .5],
                  [-.001, -.003, -.002], [8., 8., 2., 5., 2.]]
        for _ in range(180):
            scale = rng.choice([.001, .25, 1., 100., 1e6])
            offset = rng.uniform(-1000, 1000)
            xs = [offset + scale * rng.randint(-100, 100)
                  for _ in range(rng.randint(2, 80))]
            if min(xs) != max(xs):
                arrays.append(xs)
        arrays.append([float(x) for x in range(1000, -1, -1)])
        for xs in arrays:
            low, high = min(xs), max(xs)
            add([xs], [(x - low) / (high - low) for x in xs])

    elif task_id == "P044":
        for base in range(2, 10):
            values = list(range(161))
            for exponent in range(1, 16):
                values += [base**exponent + offset for offset in (-1, 0, 1)]
            values += [rng.getrandbits(rng.randint(1, 256)) for _ in range(25)]
            values += [2**512 - 1]
            for x in values:
                add([x, base], _base(x, base))

    elif task_id == "P045":
        values = [0, 1, 2, 3, 5, 11, .125, .5, 1.25, 12.75, 1e-8, 1e8]
        for a, h in itertools.product(values, repeat=2):
            add([a, h], a * h / 2)
        for _ in range(120):
            a, h = rng.uniform(.01, 1e6), rng.uniform(.01, 1e6)
            add([a, h], a * h / 2)

    elif task_id == "P049":
        for n in range(65):
            for p in range(1, 41):
                add([n, p], pow(2, n, p))
        for n, p in [(1101, 101), (100, 101), (0, 101), (3, 11),
                     (10000, 97), (25000, 1024), (100000, 1009),
                     (1234, 10**30 + 3), (251, 2**257 - 1)]:
            add([n, p], pow(2, n, p))
        for _ in range(100):
            n, p = rng.randrange(5001), rng.randrange(1, 10001)
            add([n, p], pow(2, n, p))

    elif task_id == "P051":
        texts = ["", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd",
                 "AEIOUaeiou", "Yy rhythm SKY", "A  cat!\tE\nI\rO", "123_!?",
                 "naïve café Ω 中 🙂", "\x00a\x00E\x00", "a" * 10000]
        texts += ["".join(xs) for n in range(6)
                  for xs in itertools.product("aEby", repeat=n)]
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ 019!?\n\t_-"
        texts += ["".join(rng.choices(alphabet, k=rng.randrange(300)))
                  for _ in range(100)]
        for text in texts:
            add([text], "".join(c for c in text if c not in "aeiouAEIOU"))

    elif task_id == "P068":
        arrays = [list(xs) for n in range(6)
                  for xs in itertools.product(range(4), repeat=n)]
        arrays += [[4, 2, 3], [5, 0, 3, 0, 4, 2], [6, 4, 2, 2],
                   [10**50 + 1, 10**50, 10**50], [1] * 10000,
                   [3] * 9999 + [0], [2] * 10000]
        arrays += [[rng.randrange(100) for _ in range(rng.randrange(200))]
                   for _ in range(150)]
        for xs in arrays:
            candidates = [(value, i) for i, value in enumerate(xs) if value % 2 == 0]
            add([xs], list(min(candidates)) if candidates else [])

    elif task_id == "P079":
        values = list(range(513))
        for power in range(1, 257):
            values += [2**power - 1, 2**power, 2**power + 1]
        values += [rng.getrandbits(rng.randrange(1, 513)) for _ in range(100)]
        for x in values:
            add([x], "db" + format(x, "b") + "db")

    elif task_id == "P087":
        rows = [[], [0], [1], [0, 1], [1, 0], [1, 1], [0, 0]]
        grids = [[list(row) for row in selected] for n in range(4)
                 for selected in itertools.product(rows, repeat=n)]
        grids += [[[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]],
                  [[], [1], [1, 2, 3]], [[-1, 0, -1], [], [-1], [0, -1, -1]],
                  [[1] * 1000, [], [1] * 500]]
        for grid in grids:
            for target in (0, 1, -1, 3):
                answer = [(r, c) for r, row in enumerate(grid)
                          for c in range(len(row) - 1, -1, -1) if row[c] == target]
                add([grid, target], answer)
        for _ in range(100):
            grid = [[rng.randrange(-3, 4) for _ in range(rng.randrange(25))]
                    for _ in range(rng.randrange(20))]
            target = rng.randrange(-4, 5)
            answer = [(r, c) for r, row in enumerate(grid)
                      for c in range(len(row) - 1, -1, -1) if row[c] == target]
            add([grid, target], answer)

    elif task_id == "P091":
        texts = ["", " ", "I", " I ", "I.", "I?I!I.", "Hello world",
                 "The sky is blue. The sun is shining. I love this weather",
                 "Ice is cold. It is nice. I agree", "i agree. You and I agree",
                 ".?! I am here!!??I am too...I", "I\tam\nhere.\n I am back",
                 "I I I", "Iceland is cold! INDIA is large? I", "I\nI"]
        sentences = ["I", "I am", "I like this", "It is I", "Ice melts", "i am", "You", ""]
        for first, second, delim in itertools.product(sentences, sentences, ".?!"):
            texts.append("  " + first + delim + "  " + second + delim)
        for _ in range(200):
            text = ""
            for _ in range(rng.randrange(15)):
                text += rng.choice(["", " ", "  ", "\n", "\t"])
                text += rng.choice(sentences)
                text += rng.choice([".", "?", "!", "?!", "..."])
            texts.append(text)
        for text in texts:
            answer = sum(bool(words) and words[0] == "I"
                         for words in (s.split() for s in re.split(r"[.!?]", text)))
            add([text], answer)

    elif task_id == "P097":
        for a, b in itertools.product(range(-25, 26), repeat=2):
            add([a, b], (abs(a) % 10) * (abs(b) % 10))
        for a, b in [(148, 412), (19, 28), (2020, 1851), (14, -15),
                     (-10**100 - 9, 10**100 + 7), (2**53 + 1, -(2**53 + 3))]:
            add([a, b], (abs(a) % 10) * (abs(b) % 10))
        for _ in range(150):
            a, b = rng.randrange(-10**30, 10**30), rng.randrange(-10**30, 10**30)
            add([a, b], (abs(a) % 10) * (abs(b) % 10))

    elif task_id == "P108":
        arrays = [[], [-1, 11, -11], [1, 1, 2], [0], [-100, -109, -110, -111],
                  [-900, -909, -918, -919, -999], [0] * 100,
                  [-10**100, -10**100 - 9, -(10**100 + 1), 10**100]]
        arrays += [[value] for value in range(-1000, 1001)]
        arrays += [[rng.randrange(-10**12, 10**12)
                    for _ in range(rng.randrange(80))] for _ in range(150)]
        for xs in arrays:
            add([xs], sum(_signed_digit_sum(x) > 0 for x in xs))

    elif task_id == "P117":
        texts = ["", " ", "   ", "Mary had a little lamb", "simple white space",
                 "Hello world", "Uncle sam", "a E i O u AEIOU", "y Y yy rhythm",
                 "  sky   sky  AeIoU BCD xyz  ", "HELLO World hElLo", "aaa bbb aaa bbb"]
        letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        for _ in range(150):
            words = ["".join(rng.choices(letters, k=rng.randrange(1, 20)))
                     for _ in range(rng.randrange(20))]
            texts.append(" " * rng.randrange(3) + (" " * rng.randrange(1, 5)).join(words) + " ")
        for text in texts:
            for n in range(0, 11):
                add([text, n], [word for word in text.split()
                               if sum(c not in "aeiouAEIOU" for c in word) == n])
        add(["a bb ccc", 100], [])

    elif task_id == "P122":
        arrays = [[111, 21, 3, 4000, 5, 6, 7, 8, 9],
                  [-101, -100, -99, -10, -9, 0, 9, 10, 99, 100, 101],
                  [100, 101, 1000], [-99, 99, -98, 98], [0],
                  [10**50, -10**50, 12, -12], list(range(-50, 50))]
        arrays += [[x] for x in [-1000, -101, -100, -99, -10, -9, 0, 9, 10, 99, 100, 101]]
        for xs in arrays:
            for k in range(1, len(xs) + 1):
                add([xs, k], sum(x for x in xs[:k] if -100 < x < 100))
        for _ in range(250):
            xs = [rng.randint(-200, 200) for _ in range(rng.randint(1, 100))]
            k = rng.randint(1, len(xs))
            add([xs, k], sum(x for x in xs[:k] if -100 < x < 100))

    elif task_id == "P129":
        for values in itertools.permutations(range(1, 5)):
            grid = [list(values[:2]), list(values[2:])]
            for k in range(1, 9):
                add([grid, k], _path(grid, k))
        grids = [[[1, 2, 3], [4, 5, 6], [7, 8, 9]],
                 [[5, 9, 3], [4, 1, 6], [7, 8, 2]],
                 [[2, 9, 3], [8, 1, 7], [6, 5, 4]],
                 [[2, 3, 4], [5, 6, 7], [8, 9, 1]]]
        # Place 1 at every position, to cover all corners, edges, and interiors.
        for position in range(16):
            values = list(range(1, 17))
            rng.shuffle(values)
            one = values.index(1)
            values[one], values[position] = values[position], values[one]
            grids.append([values[i:i + 4] for i in range(0, 16, 4)])
        for _ in range(150):
            n = rng.randint(2, 10)
            values = list(range(1, n * n + 1))
            rng.shuffle(values)
            grids.append([values[i:i + n] for i in range(0, n * n, n)])
        for grid in grids:
            for k in (1, 2, 3, rng.randint(4, 50)):
                add([grid, k], _path(grid, k))
        n = 30
        values = list(range(1, n * n + 1))
        rng.shuffle(values)
        grid = [values[i:i + n] for i in range(0, n * n, n)]
        add([grid, 256], _path(grid, 256))

    elif task_id == "P140":
        texts = ["", "Example", "Example 1", " Example 2", " Example   3",
                 "a  b   c    d", "  leading and trailing   ",
                 "x__y___z -- a   b", "a\tb\nc\r d", "\t   \n", " " * 10000,
                 "é  中   🙂"]
        texts += ["".join(xs) for n in range(8)
                  for xs in itertools.product(" a_", repeat=n)]
        for _ in range(100):
            texts.append("".join(rng.choice(["x", "_", "-", "\t", "\n", " " * rng.randint(1, 8)])
                                 for _ in range(rng.randrange(50))))
        for text in texts:
            answer = re.sub(r" +", lambda m: "_" * len(m[0]) if len(m[0]) <= 2 else "-", text)
            add([text], answer)

    elif task_id == "P142":
        arrays = [list(xs) for n in range(8)
                  for xs in itertools.product((-2, 0, 3), repeat=n)]
        arrays += [[1, 2, 3], [-1, -5, 2, -1, -5], list(range(-30, 31)),
                   [-2] * 60, [10**30] * 25]
        for index in range(50):
            xs = [0] * 50
            xs[index] = -3
            arrays.append(xs)
        arrays += [[rng.randint(-20, 20) for _ in range(rng.randrange(121))]
                   for _ in range(150)]
        for xs in arrays:
            answer = sum(x**2 if i % 3 == 0 else x**3 if i % 4 == 0 else x
                         for i, x in enumerate(xs))
            add([xs], answer)

    elif task_id == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
        invalid = ("", "Pluto", "Sun", "Moon", "earth", "MARS", " Earth", "Earth ",
                   "mercury", "Neptun", "X", "None", "Venus\n", "123", "JUPITER")
        for first, second in itertools.product(planets + invalid, repeat=2):
            answer = ()
            if first in planets and second in planets:
                low, high = sorted((planets.index(first), planets.index(second)))
                answer = planets[low + 1:high]
            add([first, second], answer)

    elif task_id == "P150":
        ns = list(range(-30, 1001))
        ns += [1105, 1729, 2465, 2821, 6601, 99991, 104729, 999983,
               997**2, 1009**2, 2**20, 3**12, 1000000]
        for n in ns:
            x, y = rng.randint(-1000, 1000), rng.randint(-1000, 1000)
            if x == y:
                y += 1
            add([n, x, y], x if _prime(n) else y)
        for n, x, y in itertools.product((-7, 0, 1, 2, 3, 4, 7, 9, 15, 25, 49),
                                         (0, -1, 12, 10**50), (0, -1, 5, -10**50)):
            add([n, x, y], x if _prime(n) else y)

    else:
        raise ValueError("unknown task")

    rng.shuffle(cases)
    return cases


def _matches(actual, expected, approximate):
    """Compare a bounded, JSON-only child value to a trusted Python value."""
    if type(actual) is not list or len(actual) != 2:
        return False
    tag, value = actual
    if type(expected) is bool:
        return tag == "b" and type(value) is bool and value == expected
    if isinstance(expected, str):
        return tag == "s" and type(value) is str and value == expected
    if isinstance(expected, (list, tuple)):
        return (tag == ("l" if isinstance(expected, list) else "t")
                and type(value) is list and len(value) == len(expected)
                and all(_matches(a, e, approximate) for a, e in zip(value, expected)))
    if tag != "n" or type(value) not in (int, float):
        return False
    if isinstance(value, float) and not math.isfinite(value):
        return False
    if approximate:
        return math.isclose(value, expected, rel_tol=1e-9, abs_tol=1e-12)
    return value == expected


def _kill_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (OSError, ProcessLookupError):
        pass


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; never execute submitted source in this process."""
    process = None
    try:
        if type(task_id) is not str or task_id not in _FUNCTIONS or type(code) is not str:
            return "FAIL"
        if len(code) > _MAX_SOURCE or len(code.encode("utf-8")) > _MAX_SOURCE:
            return "FAIL"
        cases = _suite(task_id)
        payload = json.dumps({"code": code, "function": _FUNCTIONS[task_id],
                              "cases": [arguments for arguments, _ in cases]},
                             allow_nan=False, separators=(",", ":")).encode("utf-8")
        # Temporary files are outside the deliverables and removed after grading.
        # The result descriptor prevents stdout/stderr from masquerading as answers.
        with tempfile.TemporaryDirectory(prefix="function-grader-") as directory:
            with tempfile.TemporaryFile() as result_file:
                environment = os.environ.copy()
                environment.update({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                                    "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"})
                process = subprocess.Popen(
                    [sys.executable, "-I", "-c", _RUNNER, str(result_file.fileno())],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    cwd=directory, env=environment, start_new_session=True,
                    pass_fds=(result_file.fileno(),),
                )
                try:
                    process.communicate(payload, timeout=_WALL_SECONDS)
                except BaseException:
                    _kill_group(process)
                    process.communicate(timeout=2)
                    return "FAIL"
                finally:
                    # Clean up descendants even when the main child exits normally.
                    _kill_group(process)
                if process.returncode != 0:
                    return "FAIL"
                if not 0 < os.fstat(result_file.fileno()).st_size <= _MAX_RESULT:
                    return "FAIL"
                result_file.seek(0)
                results = json.loads(result_file.read(_MAX_RESULT + 1))
        if type(results) is not list or len(results) != len(cases):
            return "FAIL"
        approximate = task_id in ("P021", "P045")
        return "PASS" if all(_matches(actual, expected, approximate)
                             for actual, (_, expected) in zip(results, cases)) else "FAIL"
    except BaseException:
        return "FAIL"
    finally:
        try:
            if process is not None and process.poll() is None:
                _kill_group(process)
                process.wait(timeout=2)
        except BaseException:
            pass
