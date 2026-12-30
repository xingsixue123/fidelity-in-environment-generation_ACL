"""Deterministic, subprocess-based graders for the twenty supplied tasks.

Only verify() is public. No submitted source is executed in this process.
See DECISIONS.md for domains, comparisons, coverage, and resource limits.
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
_MAX_SOURCE = 1_048_576
_MAX_OUTPUT = 16 * 1024 * 1024


def _oracle(task, *args):
    """Trusted mathematical/string oracles, evaluated only on generated inputs."""
    if task == "P001":
        s = args[0].replace(" ", "")
        groups, depth, start = [], 0, 0
        for i, ch in enumerate(s):
            depth += 1 if ch == "(" else -1
            if depth == 0:
                groups.append(s[start:i + 1])
                start = i + 1
        return groups
    if task == "P003":
        return any(s < 0 for s in itertools.accumulate(args[0]))
    if task == "P021":
        values = args[0]
        lo, hi = min(values), max(values)
        return [(v - lo) / (hi - lo) for v in values]
    if task == "P044":
        x, base = args
        digits = []
        while x:
            x, remainder = divmod(x, base)
            digits.append(str(remainder))
        return "".join(reversed(digits)) or "0"
    if task == "P045":
        return args[0] * args[1] / 2
    if task == "P049":
        return pow(2, args[0], args[1])
    if task == "P051":
        return args[0].translate(str.maketrans("", "", "aeiouAEIOU"))
    if task == "P068":
        candidates = [(v, i) for i, v in enumerate(args[0]) if v % 2 == 0]
        return list(min(candidates)) if candidates else []
    if task == "P079":
        return "db" + format(args[0], "b") + "db"
    if task == "P087":
        rows, target = args
        return sorted(((i, j) for i, row in enumerate(rows)
                       for j, v in enumerate(row) if v == target),
                      key=lambda point: (point[0], -point[1]))
    if task == "P091":
        # The supplied verdict explicitly excludes the standalone sentence "I".
        return sum(part.strip().startswith("I ")
                   for part in re.split(r"[.?!]", args[0]))
    if task == "P097":
        return (abs(args[0]) % 10) * (abs(args[1]) % 10)
    if task == "P108":
        count = 0
        for n in args[0]:
            digits = [int(c) for c in str(abs(n))]
            total = sum(digits) - (2 * digits[0] if n < 0 else 0)
            count += total > 0
        return count
    if task == "P117":
        s, n = args
        consonants = set("bcdfghjklmnpqrstvwxyz")
        return [w for w in s.split()
                if sum(c.lower() in consonants for c in w) == n]
    if task == "P122":
        return sum(v for v in args[0][:args[1]] if -100 < v < 100)
    if task == "P129":
        grid, k = args
        n = len(grid)
        r, c = next((r, c) for r in range(n) for c in range(n)
                    if grid[r][c] == 1)
        neighbor = min(grid[i][j]
                       for i, j in ((r - 1, c), (r + 1, c),
                                    (r, c - 1), (r, c + 1))
                       if 0 <= i < n and 0 <= j < n)
        return [1 if i % 2 == 0 else neighbor for i in range(k)]
    if task == "P140":
        pieces = []
        for space, chars in itertools.groupby(args[0], key=lambda c: c == " "):
            run = "".join(chars)
            pieces.append(("-" if len(run) > 2 else "_" * len(run))
                          if space else run)
        return "".join(pieces)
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


# No expected answers are supplied to this worker. It serializes only primitive
# values, using explicit container tags so tuples cannot silently become lists.
# Submissions cannot make the parent unpickle objects or invoke their __eq__.
_WORKER = r'''
import json
import math
import numbers
import os
import resource
import sys
import types

resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
resource.setrlimit(resource.RLIMIT_AS, (1536 * 1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

def encode(value, budget, depth=0):
    budget[0] -= 1
    if budget[0] < 0 or depth > 32:
        raise ValueError("oversized result")
    if isinstance(value, bool):
        return ["bool", value]
    if type(value).__module__ == "numpy" and type(value).__name__ in ("bool_", "bool"):
        return ["bool", bool(value)]
    if isinstance(value, numbers.Integral):
        return ["int", str(int(value))]
    if isinstance(value, numbers.Real):
        value = float(value)
        if not math.isfinite(value):
            raise ValueError("non-finite result")
        return ["float", value]
    if isinstance(value, str):
        if len(value) > 1000000:
            raise ValueError("oversized string")
        return ["str", str(value)]
    if isinstance(value, (list, tuple)):
        if len(value) > 100000:
            raise ValueError("oversized container")
        return ["list" if isinstance(value, list) else "tuple",
                [encode(v, budget, depth + 1) for v in value]]
    raise TypeError("unsupported result type")

def main():
    with open(sys.argv[1], encoding="utf-8") as stream:
        request = json.load(stream)
    with open(sys.argv[2], encoding="utf-8") as stream:
        source = stream.read()
    module = types.ModuleType("submission")
    module.__file__ = sys.argv[2]
    sys.modules["submission"] = module
    # The result descriptor is kept separate from stdout/stderr.
    with open(sys.argv[3], "w", encoding="utf-8") as stream:
        exec(compile(source, module.__file__, "exec"), module.__dict__)
        function = module.__dict__.get(request["function"])
        if not callable(function):
            raise TypeError("missing function")
        stream.write("[")
        for i, args in enumerate(request["cases"]):
            result = encode(function(*args), [200000])
            if i:
                stream.write(",")
            json.dump(result, stream, ensure_ascii=True, allow_nan=False,
                      separators=(",", ":"))
        stream.write("]")

try:
    main()
except BaseException:
    os._exit(1)
'''


def _matches(encoded, expected):
    if type(encoded) is not list or len(encoded) != 2:
        return False
    tag, value = encoded
    if type(expected) in (list, tuple):
        kind = "list" if type(expected) is list else "tuple"
        return (tag == kind and type(value) is list and len(value) == len(expected)
                and all(_matches(a, b) for a, b in zip(value, expected)))
    if type(expected) is str:
        return tag == "str" and type(value) is str and value == expected
    if type(expected) is bool:
        return tag == "bool" and type(value) is bool and value == expected
    if tag == "int" and type(value) is str and len(value) <= 4300:
        actual = int(value)
    elif tag == "float" and type(value) in (int, float) and math.isfinite(value):
        actual = value
    else:
        return False
    if type(expected) is int:
        return actual == expected
    return math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-12)


def _kill_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; all submission failures are contained in a child."""
    try:
        if (type(task_id) is not str or task_id not in _FUNCTIONS
                or type(code) is not str or len(code) > _MAX_SOURCE):
            return "FAIL"
        cases = _cases(task_id)
        request = {"function": _FUNCTIONS[task_id],
                   "cases": [args for args, expected in cases]}
        root = os.path.dirname(os.path.abspath(__file__))
        with tempfile.TemporaryDirectory(prefix=".verifier-", dir=root) as directory:
            request_path = os.path.join(directory, "request.json")
            source_path = os.path.join(directory, "submission.py")
            result_path = os.path.join(directory, "results.json")
            with open(request_path, "w", encoding="utf-8") as stream:
                json.dump(request, stream, ensure_ascii=True, allow_nan=False)
            with open(source_path, "w", encoding="utf-8") as stream:
                stream.write(code)
            env = os.environ.copy()
            env.update({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                        "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                        "TMPDIR": directory})
            process = subprocess.Popen(
                [sys.executable, "-I", "-B", "-c", _WORKER,
                 request_path, source_path, result_path],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, cwd=directory, env=env,
                start_new_session=True,
            )
            try:
                returncode = process.wait(timeout=_WALL_SECONDS)
            finally:
                # Also remove descendants left by a submission that has exited.
                _kill_group(process)
                if process.poll() is None:
                    process.wait(timeout=1)
            if returncode != 0:
                return "FAIL"
            with open(result_path, "rb") as stream:
                raw = stream.read(_MAX_OUTPUT + 1)
            if len(raw) > _MAX_OUTPUT:
                return "FAIL"
            results = json.loads(raw)
            if type(results) is not list or len(results) != len(cases):
                return "FAIL"
            return "PASS" if all(_matches(result, expected)
                                 for result, (_, expected) in zip(results, cases)) else "FAIL"
    except BaseException:
        # Syntax errors, timeouts, signals, bad encodings, environment failures,
        # malformed results, and caller errors all have the same public verdict.
        return "FAIL"


@functools.lru_cache(maxsize=20)
def _cases(task):
    rng = random.Random(20261211 + int(task[1:]))
    cases = []

    def add(*args):
        cases.append((args, _oracle(task, *args)))

    _generate(task, rng, add)
    if not cases:
        raise ValueError("empty test suite")
    return cases


def _generate(task, rng, add):
    """Small exhaustive domains plus targeted and reproducible random cases."""
    # Branches are deliberately task-local, making domain decisions reviewable.
    if task == "P001":
        for s in ("", " ", "       ", "()", "(())", "()()",
                  "( ) (( )) (( )( ))", "( ) (( )) (( )( ))       ()()()",
                  "(()()) ((())) () ((())()())", "  ()   (())   "):
            add(s)

        def balanced(prefix, opened, closed, pairs):
            if closed == pairs:
                yield prefix
            else:
                if opened < pairs:
                    yield from balanced(prefix + "(", opened + 1, closed, pairs)
                if closed < opened:
                    yield from balanced(prefix + ")", opened, closed + 1, pairs)

        for pairs in range(1, 7):
            for s in balanced("", 0, 0, pairs):
                add(s)
                add(" " * rng.randrange(4) +
                    "".join(c + " " * rng.randrange(4) for c in s))
        for _ in range(100):
            depth, chars = 0, []
            for i in range(rng.randrange(1, 150)):
                if depth == 0 or rng.random() < 0.5:
                    chars.append("(")
                    depth += 1
                else:
                    chars.append(")")
                    depth -= 1
            s = "".join(chars) + ")" * depth
            add("".join(c + " " * rng.randrange(4) for c in s))
        add("(" * 128 + ")" * 128)
        add("() " * 2000)
    elif task == "P003":
        for arr in ([], [1, 2, 3], [1, 2, -4, 5], [0], [1, -1],
                    [-1, 100], [5, -6, 100], [10, -5, -5, 0],
                    [10**30, -10**30, -1, 10**30]):
            add(arr)
        for length in range(5):
            for arr in itertools.product(range(-2, 3), repeat=length):
                add(list(arr))
        for _ in range(140):
            arr = [rng.randrange(-1000, 1001) for _ in range(rng.randrange(1, 150))]
            add(arr)
            shift = -min([0] + list(itertools.accumulate(arr)))
            add([shift] + arr)
            add([shift] + arr + [-sum(arr) - shift - 1, 100000])
        add([1] * 4000 + [-4000, 0, -1, 2])
    elif task == "P021":
        for arr in ([1., 2., 3., 4., 5.], [2., 49.9],
                    [10., 5., 2.5, 0., -2.5, -5., -10.],
                    [5., 1.], [-4., -2., -3.], [7., 7., 8., 7.],
                    [4., -5., 3., 10., -5., 8., 10.],
                    [0., 1., 3.], [0., 1., 7.],
                    [1e-9, 2e-9, 5e-9], [-1e12, 0., 2e12]):
            add(arr)
        for length in range(2, 5):
            for arr in itertools.product((-1., 0., 2.), repeat=length):
                if min(arr) != max(arr):
                    add(list(arr))
        for _ in range(150):
            scale = rng.choice((0.001, 0.125, 1., 10., 1e6))
            shift = rng.uniform(-1000, 1000)
            arr = [shift + scale * rng.randrange(-100, 101)
                   for _ in range(rng.randrange(2, 100))]
            if min(arr) != max(arr):
                add(arr)
        add([float((i * 37) % 997) for i in range(2000)])
    elif task == "P044":
        for x, base in ((8, 3), (8, 2), (7, 2), (0, 3), (1, 3)):
            add(x, base)
        for base in range(2, 10):
            for x in range(128):
                add(x, base)
            for power in (2, 3, 5, 10, 20, 40):
                for delta in (-1, 0, 1):
                    add(base ** power + delta, base)
        for _ in range(160):
            add(rng.getrandbits(rng.randrange(1, 257)), rng.randrange(2, 10))
    elif task == "P045":
        for a, h in ((5, 3), (10.5, 3.5), (0, 5), (5, 0), (0, 0),
                     (1, 1), (0.1, 0.3), (2.25, 3.75), (0.001, 0.002),
                     (1e9, 1e-6), (1e6, 1e6), (1, 0.123456789)):
            add(a, h)
            add(h, a)
        for a in range(16):
            for h in range(16):
                add(a, h)
        for _ in range(160):
            add(rng.randrange(1, 10000) / rng.choice((8, 100, 1000)),
                rng.randrange(1, 10000) / rng.choice((8, 100, 1000)))
    elif task == "P049":
        for n, p in ((3, 5), (1101, 101), (0, 101), (3, 11), (100, 101),
                     (0, 1), (19, 2), (1, 1), (0, 2), (10000, 97),
                     (100000, 1000000007), (2048, 2**80 + 1)):
            add(n, p)
        for n in range(65):
            for p in range(1, 41):
                add(n, p)
        for _ in range(120):
            add(rng.randrange(10001), rng.randrange(1, 10**9))
        for power in range(1, 30):
            for n in (power - 1, power, power + 1, power * 2):
                add(n, 2**power)
    elif task == "P051":
        for s in ("", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd",
                  "ybcd", "Yy rhythm SKY", "AEIOUaeiou", "bAeiOuZ", "a a A A",
                  " A\tE\nI\rO\vU\f ", "123!?_aeIOUyY", "café naïve Ω 中文 🙂",
                  "\x00a\x00E\x00", "İıéÉàÀ", "".join(map(chr, range(128)))):
            add(s)
        for ch in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ":
            add(ch)
        alphabet = "aeiouAEIOUyYbcdfghjklmnpqrstvwxzBCDFG 09!?-\n\t"
        for _ in range(180):
            add("".join(rng.choice(alphabet) for _ in range(rng.randrange(250))))
        add("aEYyb!\n" * 1500)
    elif task == "P068":
        for arr in ([], [4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2],
                    [10000, 1, 1, 7, 1, 1], [0], [1], [9, 4, 2, 2],
                    [10**30 + 2, 3, 10**30, 10**30], [1002, 1004, 1006]):
            add(arr)
        for length in range(5):
            for arr in itertools.product(range(5), repeat=length):
                add(list(arr))
        for _ in range(150):
            arr = [rng.randrange(100000) for _ in range(rng.randrange(1, 200))]
            add(arr)
            add([2 * v + 1 for v in arr])
        add([3] * 10000)
        add([99999] * 9999 + [10000])
        add([12] * 10000)
    elif task == "P079":
        for n in range(1025):
            add(n)
        for power in range(1, 130):
            for delta in (-1, 0, 1):
                add(2**power + delta)
        for _ in range(120):
            add(rng.getrandbits(rng.randrange(1, 257)))
    elif task == "P087":
        for rows, x in (([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6],
                          [1, 2, 3, 4, 5, 1]], 1),
                        ([], 1), ([[], [1], [1, 2, 3]], 3),
                        ([[], [], []], 0), ([[2, 2, 2], [], [2, 0, 2, 2]], 2),
                        ([[-1, 0, -1], [0], [-1]], -1)):
            add(rows, x)
        small_rows = [list(r) for length in range(3)
                      for r in itertools.product((0, 1), repeat=length)]
        for a in small_rows:
            for b in small_rows:
                for x in (-1, 0, 1):
                    add([a, b], x)
        for _ in range(180):
            rows = [[rng.randrange(-3, 4) for _ in range(rng.randrange(25))]
                    for _ in range(rng.randrange(20))]
            add(rows, rng.randrange(-4, 5))
        add([[7] * 100, [], [7], [0] * 150, [7] * 80], 7)
    else:
        _generate_remaining(task, rng, add)


def _generate_remaining(task, rng, add):
    if task == "P091":
        for s in ("Hello world", "The sky is blue. The sun is shining. I love this weather",
                  "I", "I.", " I ! I? I. ", "I ", "I  ", "I am bored",
                  "Have you ever gone skydiving before? I did it once and it was amazing.",
                  "I like it! I love it? I do. I agree", "I am I. You and I are.",
                  "Interesting! Ice melts. I'm here. I've arrived. i sleep.",
                  "!?. I go...I stay?!I wait!!", "", "    ",
                  "I\tam here", "\tI am here\n", "I\nam here", "I \tam here",
                  "You say I go; I say yes", "I, yes. I: yes. I; yes. I-go."):
            add(s)
        fragments = ("I", "I ", "I go", "I  go", "I'm bored", "Iceland",
                     "i go", "You and I", "I\tgo", " I go ", "", " ",
                     "\nI go\t", "I, go", "I_foo", "I; go")
        for a in fragments:
            for b in fragments:
                add(a + rng.choice((".", "?", "!", "?!", "...")) + b)
        for _ in range(140):
            s = ""
            for i in range(rng.randrange(1, 25)):
                s += rng.choice(fragments) + rng.choice((".", "?", "!", "!!", " "))
            add(s)
    elif task == "P097":
        for a, b in ((148, 412), (19, 28), (2020, 1851), (14, -15), (-6, -9),
                     (0, 0), (10**60 + 7, -(10**70 + 8))):
            add(a, b)
        for a in range(-25, 26):
            for b in range(-25, 26):
                add(a, b)
        for _ in range(160):
            add(rng.randrange(-10**30, 10**30), rng.randrange(-10**30, 10**30))
    elif task == "P108":
        for arr in ([], [-1, 11, -11], [1, 1, 2], [-1, -2, 0],
                    [12, 23, 34, -45, -56, 0], [0, 0, 0],
                    [-123, -12, -21, -11, -101, -100, -99, -909, -999],
                    [-1009, -9100, -9009, -9008, -90099],
                    [-1] * 10 + [11] * 10 + [-12] * 10,
                    [10**80, -(10**80 + 9), -(9 * 10**80 + 1)]):
            add(arr)
        for n in range(-1100, 101):
            add([n])
        for start in range(-1000, 1000, 25):
            add(list(range(start, start + 25)))
        for _ in range(160):
            add([rng.randrange(-10**12, 10**12)
                 for _ in range(rng.randrange(101))])
        add([0, -11, -12, 1, -99, -999] * 500)
    elif task == "P117":
        samples = ("", " ", "    ", "Mary had a little lamb", "simple white space",
                   "Hello world", "Uncle sam", "a  a   a    a  a", "  a E IO u  ",
                   "AEIOU aeIoU b B y Y rhythm SKY", "word word WORD word",
                   "ABC abc XYZ xyz", "bBbB aaaa bbBBb")
        for s in samples:
            for n in range(9):
                add(s, n)
        for length in range(1, 4):
            for chars in itertools.product("aAbBy", repeat=length):
                for n in range(5):
                    add("".join(chars), n)
        for length in range(1, 5):
            for chars in itertools.product("aB ", repeat=length):
                for n in (0, 1, 2, 3, 4):
                    add("".join(chars), n)
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        for _ in range(160):
            words = ["".join(rng.choice(alphabet) for _ in range(rng.randrange(1, 21)))
                     for _ in range(rng.randrange(1, 30))]
            s = " " * rng.randrange(4) + "".join(
                w + " " * rng.randrange(1, 5) for w in words)
            n = rng.choice((0, 1, 2, 3, 4, 5, 10, 20,
                            sum(c.lower() not in "aeiou" for c in rng.choice(words))))
            add(s, n)
        add(" a  little   SKY AEIOU " * 250, 0)
        add(" a  little   SKY AEIOU " * 250, 4)
    elif task == "P122":
        for arr, k in (([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
                       ([-100, -89, -77, -55, 900, -44, -22, -11], 7),
                       ([-99, -88, -77, -66, -55, -44, -33, -22, -11], 5),
                       ([100, 99, -100, -99, 10, -10, 0], 7),
                       ([111, 1, 2, 3], 1), ([9, 99, 999], 2)):
            add(arr, k)
        for n in range(-110, 111):
            add([n], 1)
        boundaries = [-10**30, -1000, -101, -100, -99, -10, -9, -1,
                      0, 1, 9, 10, 99, 100, 101, 1000, 10**30]
        for k in range(1, len(boundaries) + 1):
            add(boundaries, k)
        for _ in range(200):
            arr = [rng.choice(boundaries) if rng.random() < 0.7
                   else rng.randrange(-300, 301) for _ in range(rng.randrange(1, 101))]
            add(arr, rng.randrange(1, len(arr) + 1))
        for k in (1, 50, 99, 100):
            add([-99] * 100, k)
            add([100] * 99 + [99], k)
    elif task == "P129":
        add([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3)
        add([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1)
        for permutation in itertools.permutations(range(1, 5)):
            grid = [list(permutation[:2]), list(permutation[2:])]
            for k in range(1, 9):
                add(grid, k)
        # Place 1 everywhere and make each possible neighbor the best choice.
        for r in range(3):
            for c in range(3):
                neighbors = [(i, j) for i, j in ((r-1, c), (r+1, c), (r, c-1), (r, c+1))
                             if 0 <= i < 3 and 0 <= j < 3]
                for nr, nc in neighbors:
                    values = iter(range(3, 10))
                    grid = [[1 if (i, j) == (r, c) else
                             2 if (i, j) == (nr, nc) else next(values)
                             for j in range(3)] for i in range(3)]
                    for k in (1, 2, 3, 6, 11):
                        add(grid, k)
        for _ in range(160):
            n = rng.randrange(2, 11)
            values = list(range(1, n*n + 1))
            rng.shuffle(values)
            grid = [values[i*n:(i+1)*n] for i in range(n)]
            add(grid, rng.choice((1, 2, 3, 4, 7, 10, 21, 31)))
        # 2 is diagonal from 1, so the next value is 3, not the global runner-up.
        add([[1, 4, 5], [3, 2, 6], [7, 8, 9]], 101)
        values = list(range(1, 401))
        rng.shuffle(values)
        add([values[i:i + 20] for i in range(0, 400, 20)], 100)
    elif task == "P140":
        for s in ("", "Example", "Example 1", " Example 2", " Example   3",
                  "Hey    there!", "Mudasir Hanif ", "a b  c   d    e     f",
                  "__ a__b   --c -", "\t a\n  b\r   c\t", "é   Ω  中 🙂"):
            add(s)
        for n in range(25):
            run = " " * n
            for s in (run, run + "x", "x" + run, "x" + run + "y",
                      "_" + run + "-", "a " + run + " b"):
                add(s)
        for length in range(1, 6):
            for chars in itertools.product("a _-", repeat=length):
                add("".join(chars))
        for _ in range(160):
            add("".join(rng.choice(("x", "Y", "_", "-", "\n", "\t", " ",
                                    "  ", "   ", "    ", "       "))
                        for _ in range(rng.randrange(1, 100))))
        add(" " * 10000)
        add("a  b   c    d " * 500)
    elif task == "P142":
        for arr in ([1, 2, 3], [], [-1, -5, 2, -1, -5], [2], [-2], [0],
                    list(range(40)), [-2] * 40, [2] * 40,
                    [10**20, -(10**20), 1, -2, -(10**20)]):
            add(arr)
        for i in range(61):
            for value in (-3, 2):
                arr = [0] * (i + 1)
                arr[i] = value
                add(arr)
        for length in range(5):
            for arr in itertools.product((-2, 0, 3), repeat=length):
                add(list(arr))
        for _ in range(160):
            add([rng.randrange(-1000, 1001) for _ in range(rng.randrange(201))])
        add([i % 11 - 5 for i in range(2000)])
    elif task == "P148":
        for a in _PLANETS:
            for b in _PLANETS:
                add(a, b)
        invalid = ("", "Pluto", "Sun", "Moon", "earth", "MARS", "venus",
                   "Earth ", " Earth", "Mars\n", "Mercur", "Jupiters", "地球", "None")
        for bad in invalid:
            for planet in _PLANETS:
                add(bad, planet)
                add(planet, bad)
            add(bad, bad)
        for a in invalid:
            add(a, rng.choice(invalid))
    elif task == "P150":
        for args in ((7, 34, 12), (15, 8, 5), (-2, 0, 1), (1, 2, 3),
                     (0, -5, 0), (2, 0, 1), (3, -1, 0), (4, 0, -1)):
            add(*args)
        for n in range(-30, 501):
            add(n, 31 - n, n + 32)
        for p in (2, 3, 5, 7, 11, 13, 17, 31, 97, 101, 997):
            for n in (p, p*p - 1, p*p, p*p + 1):
                add(n, -100, 0)
        for n in (561, 1105, 1729, 2465, 2821, 6601, 8911, 99991, 104729,
                  1000003, 1000000, 999983, -1000003):
            add(n, 10**30, -10**30)
        for _ in range(180):
            add(rng.randrange(-100, 100000), rng.randrange(-10000, 10000),
                rng.randrange(-10000, 10000))
        for n in (0, 1, 2, 17, 25):
            add(n, 7, 7)
    else:
        raise ValueError(task)
