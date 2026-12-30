"""Deterministic, subprocess-based hidden tests for the twenty supplied tasks.

Only ``verify`` is public. No submitted source is executed in this process.
The implementation needs only the Python standard library.
"""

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


_FUNCTIONS = {
    "P001": "separate_paren_groups", "P003": "below_zero",
    "P021": "rescale_to_unit", "P044": "change_base",
    "P045": "triangle_area", "P049": "modp",
    "P051": "remove_vowels", "P068": "pluck",
    "P079": "decimal_to_binary", "P087": "get_row",
    "P091": "is_bored", "P097": "multiply",
    "P108": "count_nums", "P117": "select_words",
    "P122": "add_elements", "P129": "minPath",
    "P140": "fix_spaces", "P142": "sum_squares",
    "P148": "bf", "P150": "x_or_y",
}
_PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn",
            "Uranus", "Neptune")
_WALL_SECONDS = 8.0
_MAX_RESULT_BYTES = 8 * 1024 * 1024


def _oracle(task, args):
    """Trusted specification-based expected values; never sent to the worker."""
    if task == "P001":
        clean = args[0].replace(" ", "")
        depth, start, groups = 0, 0, []
        for i, ch in enumerate(clean):
            depth += 1 if ch == "(" else -1
            if depth == 0:
                groups.append(clean[start:i + 1])
                start = i + 1
        return groups
    if task == "P003":
        return any(x < 0 for x in itertools.accumulate(args[0]))
    if task == "P021":
        values = args[0]
        low, high = min(values), max(values)
        return [(x - low) / (high - low) for x in values]
    if task == "P044":
        x, base = args
        place = 1
        while place * base <= x:
            place *= base
        digits = []
        while place:
            digits.append(str(x // place))
            x %= place
            place //= base
        return "".join(digits)
    if task == "P045":
        return args[0] * args[1] / 2
    if task == "P049":
        return pow(2, args[0], args[1])
    if task == "P051":
        return args[0].translate(str.maketrans("", "", "aeiouAEIOU"))
    if task == "P068":
        choices = [(v, i) for i, v in enumerate(args[0]) if v % 2 == 0]
        return list(min(choices)) if choices else []
    if task == "P079":
        return "db" + format(args[0], "b") + "db"
    if task == "P087":
        rows, x = args
        return sorted(((i, j) for i, row in enumerate(rows)
                       for j, v in enumerate(row) if v == x),
                      key=lambda pair: (pair[0], -pair[1]))
    if task == "P091":
        return sum(bool(words) and words[0] == "I"
                   for words in (part.split() for part in re.split(r"[.!?]", args[0])))
    if task == "P097":
        return (abs(args[0]) % 10) * (abs(args[1]) % 10)
    if task == "P108":
        count = 0
        for value in args[0]:
            digits = [int(ch) for ch in str(abs(value))]
            signed_sum = sum(digits) - (2 * digits[0] if value < 0 else 0)
            count += signed_sum > 0
        return count
    if task == "P117":
        s, n = args
        return [word for word in s.split()
                if sum(ch.lower() in "bcdfghjklmnpqrstvwxyz" for ch in word) == n]
    if task == "P122":
        arr, k = args
        return sum(x for x in arr[:k] if -100 < x < 100)
    if task == "P129":
        # Dynamic programming over all starting cells, independently of the
        # shortcut that alternates 1 with its smallest adjacent value.
        grid, k = args
        n = len(grid)
        cells = [(r, c) for r in range(n) for c in range(n)]
        neighbors = {
            (r, c): [(rr, cc) for rr, cc in
                     ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1))
                     if 0 <= rr < n and 0 <= cc < n]
            for r, c in cells
        }
        paths = {(r, c): (grid[r][c],) for r, c in cells}
        for _ in range(k - 1):
            paths = {cell: (grid[cell[0]][cell[1]],) +
                     min(paths[other] for other in neighbors[cell]) for cell in cells}
        return list(min(paths.values()))
    if task == "P140":
        return re.sub(r" +", lambda m: "-" if len(m[0]) > 2 else "_" * len(m[0]), args[0])
    if task == "P142":
        powers = (2, 1, 1, 2, 3, 1, 2, 1, 3, 2, 1, 1)
        return sum(x ** powers[i % 12] for i, x in enumerate(args[0]))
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


def _inputs(task):
    """Small exhaustive domains, targeted boundaries, and fixed-seed examples."""
    rng = random.Random(0xC0DE0000 + int(task[1:]))
    cases = []

    def add(*args):
        cases.append(args)

    if task == "P001":
        for s in ("", " ", "      ", "()", "( ) (( )) (( )( ))", "()()",
                  "((())())(()(()))", "(()) () (())", "(" * 160 + ")" * 160,
                  "()" * 400):
            add(s)
        # All balanced strings through six pairs, with deterministic spaces.
        def balanced(prefix, opened, closed, n):
            if closed == n:
                add(prefix)
                add(" " + " ".join(prefix) + "  ")
            if opened < n:
                balanced(prefix + "(", opened + 1, closed, n)
            if closed < opened:
                balanced(prefix + ")", opened, closed + 1, n)
        for n in range(1, 7):
            balanced("", 0, 0, n)
        for _ in range(80):
            s, depth = [], 0
            for _ in range(rng.randrange(1, 100)):
                if depth == 0 or rng.random() < .55:
                    s.append("(")
                    depth += 1
                else:
                    s.append(")")
                    depth -= 1
            s.extend(")" * depth)
            add("".join(" " * rng.randrange(4) + ch for ch in s))
    elif task == "P003":
        for n in range(5):
            for values in itertools.product((-2, 0, 3), repeat=n):
                add(list(values))
        for values in ([1, 2, 3], [1, 2, -4, 5], [0], [-1, 100], [5, -5],
                       [5, -6, 10], [10**80, -10**80, -1, 2],
                       [1] * 700 + [-700], [1] * 700 + [-701, 2]):
            add(values)
        for _ in range(90):
            values = [rng.randrange(-20, 21) for _ in range(rng.randrange(1, 100))]
            add(values)
            add([1 - min(itertools.accumulate(values), default=0)] + values)
    elif task == "P021":
        for values in ([1., 2., 3., 4., 5.], [2., 1.], [5., 5., 10., 5., 10.],
                       [-9., -5., -1.], [10., 11., 12.], [-3., 0., 1., 5.],
                       [0., -0., 1.], [1., 1. + 2**-40, 1. + 2**-39],
                       [0., 1e-9, 1.], [-1e150, 0., 1e150],
                       [-1e-150, 0., 1e-150], [10., 1., 8., 3., 10., 1.]):
            add(values)
        for _ in range(120):
            values = [rng.uniform(-500, 500) for _ in range(rng.randrange(2, 70))]
            scale = rng.choice((1e-90, 1e-6, 1., 1e6, 1e90))
            add([x * scale for x in values])
    elif task == "P044":
        for base in range(2, 10):
            for x in range(41):
                add(x, base)
            for power in (2, 3, 7, 19, 50):
                for delta in (-1, 0, 1):
                    add(base**power + delta, base)
            for _ in range(12):
                add(rng.getrandbits(rng.randrange(8, 257)), base)
    elif task == "P045":
        for a, h in itertools.product((0, 1, 2, 3, 5, .125, .5, 2.75, 100), repeat=2):
            add(a, h)
        for a, h in ((1e-100, 1e-100), (1e100, 1e100), (1e-50, 1e50),
                     (2**54, 3), (1e-8, 3e-8)):
            add(a, h)
        for _ in range(80):
            add(rng.uniform(.01, 10000), rng.uniform(.01, 10000))
    elif task == "P049":
        for n, p in itertools.product(range(17), range(1, 26)):
            add(n, p)
        for n, p in ((1101, 101), (100, 101), (1024, 7), (2048, 1000),
                     (9999, 97), (100000, 1000000007), (0, 10**40),
                     (4097, 2**128), (1023, 10**45 + 17)):
            add(n, p)
        for _ in range(100):
            add(rng.randrange(20, 3000), rng.randrange(1, 100000))
    elif task == "P051":
        for s in ("", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd",
                  "aeiouAEIOU", "yYrhythms", "HELLO World!", " a E i O u ",
                  "0_1-2\tA\rE\nI\x00O", "café naïve Æ Ø é ñ Ω 🙂",
                  "aAaA" * 1000):
            add(s)
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ 0123!?_-\n\t\x00é🙂"
        for _ in range(100):
            add("".join(rng.choices(alphabet, k=rng.randrange(0, 600))))
    elif task == "P068":
        for n in range(5):
            for arr in itertools.product((0, 1, 2, 4), repeat=n):
                add(list(arr))
        for arr in ([4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2],
                    [8, 2, 4, 2], [10**70 + 1, 10**70, 10**70],
                    [3] * 9999 + [2], [2] + [3] * 9999, [1] * 10000):
            add(arr)
        for _ in range(100):
            add([rng.randrange(100) for _ in range(rng.randrange(0, 200))])
    elif task == "P079":
        for n in range(130):
            add(n)
        for bits in (8, 16, 31, 32, 53, 64, 127, 255, 512):
            for delta in (-1, 0, 1):
                add(2**bits + delta)
        for _ in range(70):
            add(rng.getrandbits(rng.randrange(1, 513)))
    elif task == "P087":
        for rows, x in (([], 1), ([[], [], []], 0), ([[], [1], [1, 2, 3]], 3),
                        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6],
                          [1, 2, 3, 4, 5, 1]], 1),
                        ([[7, 7, 7], [], [7], [7, 0, 7, 7]], 7),
                        ([[0, -1, 0], [-1], [], [2, -1]], -1),
                        ([[1, 2], [3]], 99), ([[10**70]], 10**70)):
            add(rows, x)
        for _ in range(130):
            add([[rng.randrange(-3, 4) for _ in range(rng.randrange(0, 18))]
                 for _ in range(rng.randrange(0, 18))], rng.randrange(-4, 5))
    elif task == "P091":
        for s in ("", " ", "...?!", "Hello world", "I am here", " I am here  ",
                  "The sky is blue. The sun is shining. I love this weather",
                  "I am here?I am there!I am elsewhere.I am done",
                  "I am. I am? I am!", "I am...?!  I was!? I will",
                  "It is fine. Ice is cold! India is large? Interesting things",
                  "You and I agree. He says I am fine", "i am here. I am here",
                  "I  am here.  I   am there", "HI there. III people. I know",
                  "I am\nwell.\nI am too", "\tI am here!\tI am there",
                  "I, too am here. I'm here. I've arrived. I am now"):
            add(s)
        phrases = ("I am happy", "I know", "I  disagree", "It is fine", "Ice melts",
                   "i am here", "You and I know", "He said I agree", "Interesting work")
        for _ in range(140):
            text = " " * rng.randrange(4)
            for _ in range(rng.randrange(1, 25)):
                text += rng.choice(phrases) + rng.choice((".", "?", "!", "?!", "..."))
                text += " " * rng.randrange(4)
            if rng.randrange(2):
                text += rng.choice(phrases)
            add(text)
    elif task == "P097":
        for a, b in itertools.product(range(-12, 13), repeat=2):
            add(a, b)
        for a, b in ((148, 412), (19, 28), (2020, 1851), (14, -15),
                     (10**100 + 7, -(10**120 + 9)), (-(10**90 + 4), 10**80 + 6)):
            add(a, b)
        for _ in range(100):
            add(rng.randrange(-10**20, 10**20), rng.randrange(-10**20, 10**20))
    elif task == "P108":
        for arr in ([], [-1, 11, -11], [1, 1, 2], [0], [-123], [-100],
                    [-91, -19, -90, -99, -1000, -101, -109, -111],
                    [11] * 20 + [-11] * 20, [-(10**80 + 99), 10**100]):
            add(arr)
        for n in range(-350, 101):
            add([n])
        for _ in range(100):
            add([rng.randrange(-10**12, 10**10) for _ in range(rng.randrange(0, 80))])
    elif task == "P117":
        for s in ("", "   ", "Mary had a little lamb", "simple white space",
                  "Hello world", "Uncle sam", "aeiou AEIOU a I", "y Y yy rhythm",
                  "  Mary   had a  little lamb ", "b B b BB bb b", "AbCdEfGhI JkLmNoPqR"):
            for n in range(0, 10):
                add(s, n)
        letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        for _ in range(100):
            words = ["".join(rng.choices(letters, k=rng.randrange(1, 20)))
                     for _ in range(rng.randrange(1, 30))]
            s = " " * rng.randrange(4) + (" " * rng.randrange(1, 5)).join(words) + "  "
            add(s, rng.randrange(0, 20))
    elif task == "P122":
        for arr in ([111, 21, 3, 4000, 5, 6, 7, 8, 9],
                    [-100, -99, -10, -9, 0, 9, 10, 99, 100],
                    [99], [-99], [100], [-100], [0],
                    [1, 2, 9999, 3], [-999, -10, -11, -90, -99, -1000]):
            for k in range(1, len(arr) + 1):
                add(arr, k)
        for _ in range(120):
            arr = [rng.choice((rng.randrange(-150, 151), rng.randrange(-10**10, 10**10)))
                   for _ in range(rng.randrange(1, 101))]
            add(arr, rng.randrange(1, len(arr) + 1))
            add(arr, len(arr))
    elif task == "P129":
        for perm in itertools.permutations(range(1, 5)):
            for k in range(1, 8):
                add([list(perm[:2]), list(perm[2:])], k)
        for grid in ([[1, 2, 3], [4, 5, 6], [7, 8, 9]],
                     [[5, 9, 3], [4, 1, 6], [7, 8, 2]],
                     [[2, 8, 9], [7, 1, 6], [5, 4, 3]],
                     [[9, 8, 7], [6, 5, 4], [3, 2, 1]]):
            for k in (1, 2, 3, 6, 13, 40):
                add(grid, k)
        for _ in range(85):
            n = rng.randrange(2, 9)
            values = list(range(1, n * n + 1))
            rng.shuffle(values)
            add([values[i:i + n] for i in range(0, n * n, n)], rng.randrange(1, 30))
        values = list(range(1, 401))
        rng.shuffle(values)
        add([values[i:i + 20] for i in range(0, 400, 20)], 101)
    elif task == "P140":
        for s in ("", "Example", "Example 1", " Example 2", " Example   3",
                  "a b  c   d    e", "a_b-c", "\ta\tb\n\rc\x00d",
                  "a \t b   \n  c", "é  🙂   Z"):
            add(s)
        for n in range(1, 30):
            for s in (" " * n, " " * n + "x", "x" + " " * n, "x" + " " * n + "y"):
                add(s)
        for _ in range(110):
            add("".join(rng.choice(("abc", "_", "-", "\n", "\t", " ", "  ",
                                    "   ", "    ", "     ")) for _ in range(rng.randrange(1, 80))))
        add(" " * 10000)
    elif task == "P142":
        for arr in ([], [1, 2, 3], [-1, -5, 2, -1, -5], [2], [-2],
                    list(range(30)), [-2] * 50, [3] * 50, [10**40] * 25):
            add(arr)
        for index in range(49):
            for value in (-3, 2):
                arr = [0] * 49
                arr[index] = value
                add(arr)
        for _ in range(110):
            add([rng.randrange(-30, 31) for _ in range(rng.randrange(0, 250))])
    elif task == "P148":
        for a, b in itertools.product(_PLANETS, repeat=2):
            add(a, b)
        invalid = ("", "Pluto", "Sun", "Moon", "earth", "EARTH", " Earth", "Earth ",
                   "Merc", "Neptun", "Mars\n", "123", "é", "None")
        for wrong in invalid:
            for planet in _PLANETS:
                add(wrong, planet)
                add(planet, wrong)
            add(wrong, wrong)
    elif task == "P150":
        for n in range(-30, 501):
            add(n, 1701, -2903)
        # Prime squares and pseudoprimes catch truncated trial division and
        # shortcuts based on parity, a short divisor table, or Fermat's test.
        for n in (561, 1105, 1729, 2465, 2821, 6601, 2047, 3215031751,
                  997**2, 1009**2, 99991, 104729, 999983, 1000003,
                  97 * 101, 1009 * 1013, 2**31 - 1):
            add(n, -17, 92)
            add(n, 0, 1)
        for _ in range(90):
            add(rng.randrange(-1000, 1000000), rng.randrange(-10**12, 10**12),
                rng.randrange(-10**12, 10**12))

    # Repeated calls detect leaked accumulators/counters. Fresh JSON objects
    # preserve permission to mutate an individual call's arguments.
    cases.extend(cases[:5])
    rng.shuffle(cases)
    return cases


@lru_cache(maxsize=20)
def _suite(task):
    cases = _inputs(task)
    return json.dumps({"name": _FUNCTIONS[task], "cases": cases},
                      ensure_ascii=True, allow_nan=False), tuple(_oracle(task, args) for args in cases)


# The worker receives inputs only. Explicit tagged values preserve list/tuple
# distinctions without ever unpickling data from the submission in the parent.
_WORKER = r'''
import json
import math
import numbers
import os
import resource
import sys
import types

resource.setrlimit(resource.RLIMIT_CPU, (6, 7))
resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024, 1024 * 1024 * 1024))
resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 * 1024, 8 * 1024 * 1024))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

def encode(value, depth=0):
    if depth > 8:
        raise ValueError("result too deeply nested")
    if isinstance(value, bool):
        return ["bool", value]
    if isinstance(value, numbers.Integral):
        return ["int", int(value)]
    if isinstance(value, numbers.Real):
        value = float(value)
        if not math.isfinite(value):
            raise ValueError("nonfinite result")
        return ["float", value]
    # numpy.bool_ is not a numbers.Integral, and its standard scalar
    # conversion is safe here (the conversion runs in the child).
    if type(value).__module__ == "numpy" and type(value).__name__ == "bool_":
        return ["bool", bool(value)]
    if isinstance(value, str):
        if len(value) > 200000:
            raise ValueError("result too long")
        return ["str", str(value)]
    if isinstance(value, (list, tuple)):
        if len(value) > 20000:
            raise ValueError("result too long")
        return ["list" if isinstance(value, list) else "tuple",
                [encode(item, depth + 1) for item in value]]
    raise TypeError("unsupported result type")

def run():
    with open("inputs.json", encoding="utf-8") as stream:
        data = json.load(stream)
    with open("submission.py", encoding="utf-8") as stream:
        source = stream.read()
    # Save the output descriptor before running arbitrary top-level code.
    output = open("results.json", "w", encoding="utf-8")
    dump = json.dump
    module = types.ModuleType("submission")
    module.__file__ = os.path.abspath("submission.py")
    sys.modules["submission"] = module
    exec(compile(source, module.__file__, "exec"), module.__dict__)
    function = module.__dict__.get(data["name"])
    if not callable(function):
        raise TypeError("missing function")
    results = []
    for args in data["cases"]:
        # Encode immediately so a reused mutable return object cannot change
        # the recorded value of an earlier call.
        results.append(encode(function(*args)))
    dump(results, output, ensure_ascii=True, allow_nan=False)
    output.close()

try:
    run()
except BaseException:
    os._exit(1)
'''


def _matches(actual, expected, task):
    if type(actual) is not list or len(actual) != 2:
        return False
    tag, value = actual
    if type(expected) in (list, tuple):
        wanted = "list" if type(expected) is list else "tuple"
        return (tag == wanted and type(value) is list and len(value) == len(expected)
                and all(_matches(a, e, task) for a, e in zip(value, expected)))
    if type(expected) is bool:
        return tag == "bool" and type(value) is bool and value == expected
    if type(expected) is str:
        return tag == "str" and type(value) is str and value == expected
    if tag not in ("int", "float") or type(value) not in (int, float):
        return False
    if type(value) is float and not math.isfinite(value):
        return False
    if task == "P021":
        return math.isclose(value, expected, rel_tol=1e-9, abs_tol=1e-12)
    if task == "P045":
        # Tiny positive areas must not be accepted as zero.
        return math.isclose(value, expected, rel_tol=1e-9, abs_tol=0.0)
    return value == expected


def _stop_process_group(process):
    # Also remove descendants that retained descriptors after the worker exits.
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; syntax errors, exceptions, and timeouts fail closed."""
    process = None
    try:
        if type(task_id) is not str or task_id not in _FUNCTIONS or type(code) is not str:
            return "FAIL"
        if len(code) > 2 * 1024 * 1024:
            return "FAIL"
        payload, expected = _suite(task_id)
        with tempfile.TemporaryDirectory(prefix="function-grader-") as directory:
            for filename, content in (("worker.py", _WORKER), ("submission.py", code),
                                      ("inputs.json", payload)):
                with open(os.path.join(directory, filename), "w", encoding="utf-8") as stream:
                    stream.write(content)
            environment = dict(os.environ)
            environment.update({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                                "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"})
            try:
                process = subprocess.Popen(
                    [sys.executable, "-I", "-B", os.path.join(directory, "worker.py")],
                    cwd=directory, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, env=environment, start_new_session=True,
                    close_fds=True,
                )
                process.wait(timeout=_WALL_SECONDS)
            finally:
                if process is not None:
                    _stop_process_group(process)
                    process.wait(timeout=1)
            if process.returncode != 0:
                return "FAIL"
            result_path = os.path.join(directory, "results.json")
            # Refuse special files/symlinks before a bounded read.
            import stat
            info = os.lstat(result_path)
            if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_RESULT_BYTES:
                return "FAIL"
            with open(result_path, "rb") as stream:
                raw = stream.read(_MAX_RESULT_BYTES + 1)
            if len(raw) > _MAX_RESULT_BYTES:
                return "FAIL"
            actual = json.loads(raw)
            if type(actual) is not list or len(actual) != len(expected):
                return "FAIL"
            return "PASS" if all(_matches(a, e, task_id) for a, e in zip(actual, expected)) else "FAIL"
    except BaseException:
        # This interface is deliberately total, including malformed API inputs,
        # decoding errors, unexpected worker exits, and local resource failures.
        return "FAIL"
