"""Fixed, statement-based tests for the twenty tasks in spec_0.

Only submitted source is executed in the child interpreter.  See DECISIONS.md
for domains, comparison rules, isolation limits, and the timing decision.
"""

import functools
import itertools
import json
import math
import os
import random
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time


_INPUT_SECONDS = 4.0
_STARTUP_SECONDS = 4.0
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
_VOWELS = "aeiouAEIOU"


def _paren_reference(s):
    groups, group, level = [], [], 0
    for c in s:
        if c == " ":
            continue
        group.append(c)
        level += 1 if c == "(" else -1
        if level == 0:
            groups.append("".join(group))
            group = []
    return groups


def _base_reference(x, base):
    if x == 0:
        return "0"
    digits = []
    while x:
        x, digit = divmod(x, base)
        digits.append(str(digit))
    return "".join(reversed(digits))


def _path_reference(grid, k):
    # Dynamic programming over every starting cell, independently of the
    # convenient greedy/alternating implementation a submission may use.
    n = len(grid)
    neighbors = {}
    for r in range(n):
        for c in range(n):
            neighbors[r, c] = [(a, b) for a, b in
                                ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1))
                                if 0 <= a < n and 0 <= b < n]
    paths = {(r, c): (grid[r][c],) for r, c in neighbors}
    for _ in range(k - 1):
        paths = {cell: (grid[cell[0]][cell[1]],) +
                 min(paths[neighbor] for neighbor in adjacent)
                 for cell, adjacent in neighbors.items()}
    return list(min(paths.values()))


def _reference(task, args):
    if task == "P001":
        return _paren_reference(*args)
    if task == "P003":
        return any(x < 0 for x in itertools.accumulate(args[0]))
    if task == "P021":
        lo, hi = min(args[0]), max(args[0])
        return [(x - lo) / (hi - lo) for x in args[0]]
    if task == "P044":
        return _base_reference(*args)
    if task == "P045":
        return args[0] * args[1] / 2
    if task == "P049":
        return pow(2, args[0], args[1])
    if task == "P051":
        return "".join(c for c in args[0] if c not in _VOWELS)
    if task == "P068":
        choices = [(x, i) for i, x in enumerate(args[0]) if x % 2 == 0]
        return list(min(choices)) if choices else []
    if task == "P079":
        return "db" + format(args[0], "b") + "db"
    if task == "P087":
        return [(r, c) for r, row in enumerate(args[0])
                for c in range(len(row) - 1, -1, -1) if row[c] == args[1]]
    if task == "P091":
        return sum(s.strip().startswith("I ") for s in re.split(r"[.?!]", args[0]))
    if task == "P097":
        return int(str(abs(args[0]))[-1]) * int(str(abs(args[1]))[-1])
    if task == "P108":
        def signed_digit_sum(x):
            digits = list(map(int, str(abs(x))))
            return sum(digits[1:]) + (-digits[0] if x < 0 else digits[0])
        return sum(signed_digit_sum(x) > 0 for x in args[0])
    if task == "P117":
        return [word for word in args[0].split(" ")
                if word and sum(c not in _VOWELS for c in word) == args[1]]
    if task == "P122":
        return sum(x for x in args[0][:args[1]] if -99 <= x <= 99)
    if task == "P129":
        return _path_reference(*args)
    if task == "P140":
        return re.sub(r" +", lambda m: "-" if len(m[0]) > 2 else "_" * len(m[0]), args[0])
    if task == "P142":
        return sum(x ** (2 if i % 3 == 0 else 3 if i % 4 == 0 else 1)
                   for i, x in enumerate(args[0]))
    if task == "P148":
        if any(p not in _PLANETS for p in args):
            return ()
        a, b = sorted(_PLANETS.index(p) for p in args)
        return _PLANETS[a + 1:b]
    if task == "P150":
        n, x, y = args
        prime = n >= 2 and all(n % d for d in range(2, math.isqrt(max(0, n)) + 1))
        return x if prime else y
    raise ValueError("unknown task")


@functools.lru_cache(maxsize=20)
def _cases(task):
    """Generate once from a private fixed seed; no candidate-dependent tests."""
    rng = random.Random(20261210 + int(task[1:]))
    inputs = []

    def add(*args):
        inputs.append(args)

    if task == "P001":
        for s in ("", "()", "( ) (( )) (( )( ))", " ( ( ) )  () ",
                  "(" * 18 + ")" * 18, "()" * 70,
                  ("(" * 18 + ")" * 18 + " ") * 10):
            add(s)
        for size in range(1, 6):
            for chars in itertools.product("()", repeat=2 * size):
                depth = 0
                valid = True
                for c in chars:
                    depth += 1 if c == "(" else -1
                    if depth < 0:
                        valid = False
                        break
                if valid and depth == 0:
                    s = "".join(chars)
                    add(s)
                    add(" " + " ".join(chars) + " ")
        for _ in range(100):
            left = rng.randint(1, 100)
            level, chars = 0, []
            while left or level:
                if left and (level == 0 or (level < 18 and rng.random() < .55)):
                    chars.append("(")
                    left -= 1
                    level += 1
                else:
                    chars.append(")")
                    level -= 1
            add("".join(c + " " * rng.randrange(3) for c in chars))
    elif task == "P003":
        for arr in ([], [1, 2, 3], [1, 2, -4, 5], [0], [5, -5],
                    [-1, 100], [10**9, -10**9, -1, 10**9],
                    [10**9] * 35 + [-10**9] * 35):
            add(arr)
        for size in range(1, 6):
            for values in itertools.product((-1, 0, 1), repeat=size):
                add(list(values))
        for _ in range(100):
            add([rng.randint(-10**9, 10**9) for _ in range(rng.randrange(71))])
    elif task == "P021":
        for arr in ([1., 2., 3., 4., 5.], [5., 1.], [3., 1., 3., 2., 1.],
                    [-7., -3., -5.], [-4., 0., 4.], [0.1, 0.2, 0.3],
                    [1e-9, 2e-9, 4e-9], [1.000001, 1.000003, 1.000002],
                    [0., 0., 10., 10.], [1000000., 1000000.125, 999999.875]):
            add(arr)
        for _ in range(120):
            arr = [rng.randint(-100000, 100000) / 8
                   for _ in range(rng.randint(2, 70))]
            if min(arr) != max(arr):
                add(arr)
    elif task == "P044":
        for base in range(2, 10):
            for x in range(128):
                add(x, base)
            for exponent in range(1, 10):
                for x in (base**exponent - 1, base**exponent, base**exponent + 1):
                    if x <= 10**9:
                        add(x, base)
        for _ in range(100):
            add(rng.randint(0, 10**9), rng.randint(2, 9))
    elif task == "P045":
        for a, h in itertools.product((0, .001, .1, .5, 1, 1.25, 3, 5, 19, 10000), repeat=2):
            add(a, h)
        for _ in range(80):
            add(rng.randint(1, 100000) / 16, rng.randint(1, 100000) / 32)
    elif task == "P049":
        for n in range(33):
            for p in range(1, 41):
                add(n, p)
        for args in ((1101, 101), (100, 101), (1000, 1000), (1024, 1024),
                     (1048576, 1), (1048576, 2), (1048576, 1048576),
                     (1048575, 1048573), (1048576, 1000000), (999983, 999984),
                     (0, 1048576), (1, 1048576), (65537, 65536)):
            add(*args)
        for _ in range(40):
            add(rng.randrange(20001), rng.randint(1, 1048576))
    elif task == "P051":
        for s in ("", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd",
                  "ybcd", "Yy", "AEIOUaeiou", "a\tE\nI\rO u", "  a  b  ",
                  "áéíóúÁÉÍÓÚ АЕО 中文", "abcdefghijklmnopqrstuvwxyz",
                  "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "a" * 650):
            add(s)
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ 012345!?,.\n\t\r"
        for _ in range(100):
            add("".join(rng.choice(alphabet) for _ in range(rng.randrange(651))))
    elif task == "P068":
        for arr in ([], [4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2],
                    [7, 3, 9], [8, 6, 4, 2], [4, 4, 2, 2], [0] * 70):
            add(arr)
        for size in range(1, 5):
            for values in itertools.product(range(4), repeat=size):
                add(list(values))
        for _ in range(100):
            add([rng.randrange(1001) for _ in range(rng.randrange(71))])
    elif task == "P079":
        for x in range(256):
            add(x)
        for exponent in range(1, 103):
            for delta in (-1, 0, 1):
                add(2**exponent + delta)
        add(10**31)
        for _ in range(100):
            add(rng.randrange(10**31 + 1))
    elif task == "P087":
        for grid, x in (([], 1), ([[]], 0), ([[], [1], [1, 2, 3]], 3),
                        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6],
                          [1, 2, 3, 4, 5, 1]], 1),
                        ([[2, 2, 2], [], [2], [1, 2, 1, 2]], 2),
                        ([[7] * 14 for _ in range(8)], 7),
                        ([[1, 2], [3], []], 9)):
            add(grid, x)
        for _ in range(180):
            grid = [[rng.randint(-3, 3) for _ in range(rng.randrange(15))]
                    for _ in range(rng.randrange(9))]
            add(grid, rng.randint(-4, 4))
    elif task == "P091":
        for s in ("", "I", "I ", " I ", "i am here", " I am here", "Hi.I am here",
                  "Hello world", "The sky is blue. The sun is shining. I love this weather",
                  "I am here", "I am here!I agree?I know.I leave", "I. I. I",
                  "I agree...?! I do!", "I  agree", "It is nice. Ice melts. I agree",
                  "We say I agree", "i agree. I agree", "   I am here   ",
                  "I agree; I also agree", "...I agree...", " " * 20):
            add(s)
        sentences = ("I", "I ", "i am here", " I am here ", "I agree", "I  know",
                     "We are here", "Ice melts", "It works", "", "   ", "Hello I agree")
        for _ in range(160):
            parts = []
            for _ in range(rng.randint(1, 24)):
                parts.append(rng.choice(sentences))
                parts.append(rng.choice((".", "?", "!", "...", "!?", ". ")))
            if rng.randrange(2):
                parts.pop()
            add("".join(parts))
    elif task == "P097":
        for a, b in itertools.product(range(-19, 20), repeat=2):
            add(a, b)
        for a, b in ((148, 412), (19, 28), (2020, 1851), (14, -15),
                     (-13, 4), (-13, -17), (-10**10, 10**10 - 1)):
            add(a, b)
        for _ in range(200):
            add(rng.randint(-10**10, 10**10), rng.randint(-10**10, 10**10))
    elif task == "P108":
        for arr in ([], [-1, 11, -11], [1, 1, 2], [0], [-123],
                    [-10, -11, -12, -19, -20, -29, -90, -99],
                    [-100, -101, -109, -190, -900, -909, -999],
                    [10**85, -10**85, -10**85 + 2, -int("9" * 85)],
                    [-int("9" + "0" * 82 + "9"), -int("9" + "0" * 82 + "8")]):
            add(arr)
        for x in range(-250, 251):
            add([x])
        for _ in range(100):
            arr = []
            for _ in range(rng.randrange(71)):
                bound = 10 ** rng.randint(1, 85)
                arr.append(rng.randint(-bound, bound))
            add(arr)
    elif task == "P117":
        for s, n in (("Mary had a little lamb", 4), ("Mary had a little lamb", 3),
                     ("simple white space", 2), ("Hello world", 4), ("Uncle sam", 3),
                     ("", 0), ("", 3), ("   ", 0), ("a", 0),
                     ("a E IOU y Y sky rhythm", 0), ("y Y sky rhythm", 1),
                     ("  Cat   Cat  AEIOU bCd ", 3), ("abc ABC abc", 2)):
            add(s, n)
        vocabulary = ("a", "I", "AEIOU", "y", "Y", "sky", "rhythm", "Hello",
                      "world", "little", "Mary", "bcd", "Uncle", "sam", "X", "ae")
        for _ in range(130):
            words = [rng.choice(vocabulary) for _ in range(rng.randrange(45))]
            s = " " * rng.randrange(3) + (" " * rng.randint(1, 3)).join(words)
            s += " " * rng.randrange(3)
            add(s, rng.randrange(10))
    elif task == "P122":
        add([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4)
        for x in range(-110, 111):
            add([x], 1)
        arr = [-100, -99, -10, -9, 0, 9, 10, 99, 100, 999, -999]
        for k in range(1, len(arr) + 1):
            add(arr, k)
        for _ in range(160):
            arr = [rng.choice((rng.randint(-99, -10), rng.randint(-9, 99),
                               rng.randint(-10000, 10000)))
                   for _ in range(rng.randint(1, 70))]
            add(arr, rng.randint(1, len(arr)))
            add(arr, len(arr))
    elif task == "P129":
        add([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3)
        add([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1)
        for values in itertools.permutations(range(1, 5)):
            for k in (1, 2, 3, 4, 7, 24, 25):
                add([list(values[:2]), list(values[2:])], k)
        for grid in ([[1, 9, 2], [8, 7, 6], [5, 4, 3]],
                     [[9, 8, 7], [6, 1, 5], [4, 3, 2]]):
            for k in (2, 3, 24, 25):
                add(grid, k)
        for n in (3, 4, 5):
            for position in range(n * n):
                values = list(range(2, n * n + 1))
                rng.shuffle(values)
                values.insert(position, 1)
                grid = [values[i:i + n] for i in range(0, n * n, n)]
                add(grid, 25)
                add(grid, rng.randint(1, 24))
    elif task == "P140":
        for s in ("", "Example", "Example 1", " Example 2", " Example   3",
                  "a  b", "a   b", "a    b", "a b  c   d    e ",
                  "\t \n  \t   \n", "中文  文本   字", "x\ty\nz", " " * 650):
            add(s)
        for size in range(1, 30):
            for s in (" " * size, "x" + " " * size, " " * size + "x",
                      "x" + " " * size + "y"):
                add(s)
        alphabet = "   abXYZ09\t\n中文"
        for _ in range(120):
            add("".join(rng.choice(alphabet) for _ in range(rng.randrange(651))))
    elif task == "P142":
        for arr in ([], [1, 2, 3], [-1, -5, 2, -1, -5], [2], [-3],
                    list(range(70)), [-2] * 70, [0] * 70,
                    [2999999999, 0, 0, 0, -2999999999]):
            add(arr)
        for index in range(70):
            for value in (-3, 2, 2999999999):
                arr = [0] * (index + 1)
                arr[index] = value
                add(arr)
        for _ in range(120):
            add([rng.randint(-3000000000, 3000000000)
                 for _ in range(rng.randrange(71))])
    elif task == "P148":
        for a, b in itertools.product(_PLANETS, repeat=2):
            add(a, b)
        invalid = ("", "Pluto", "Sun", "Moon", "Mercurry", "Jupitar", "Neptun")
        for a, b in itertools.product(invalid, _PLANETS + invalid):
            add(a, b)
            add(b, a)
    elif task == "P150":
        for n in range(-101, 201):
            add(n, 37, -82)
        for n in (7, 15, 341, 561, 1105, 1729, 2465, 2821, 6601, 7907, 7919, 7920, 7921):
            add(n, -999, 123456)
        for n in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47,
                  53, 59, 61, 67, 71, 73, 79, 83, 89):
            add(n * n, 0, 1)
            add(n, 0, 1)
        for _ in range(180):
            add(rng.randint(-101, 7921), rng.randint(-10**9, 10**9),
                rng.randint(-10**9, 10**9))
        add(2, 5, 5)
        add(1, 5, 5)
    else:
        raise ValueError("unknown task")

    # Remove duplicate inputs without changing order.  Every argument travels
    # as JSON, giving each invocation fresh mutable containers.
    seen, cases = set(), []
    for args in inputs:
        key = json.dumps(args, ensure_ascii=True, separators=(",", ":"))
        if key not in seen:
            seen.add(key)
            cases.append((args, _reference(task, args)))
    return tuple(cases)


def _pack(value):
    if isinstance(value, tuple):
        return {"tuple": [_pack(x) for x in value]}
    if isinstance(value, list):
        return [_pack(x) for x in value]
    return value


# No test generator or reference implementation is loaded into the worker.
# Its private socket is independent of submitted stdout/stderr.
_WORKER = r'''
import json
import os
import resource
import socket
import sys
import types

resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2, 1024**2))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
channel = socket.socket(fileno=int(sys.argv[1]))
reader = channel.makefile("rb")
loads, dumps = json.loads, json.dumps
BaseError = BaseException
List = list
is_instance = isinstance
absolute = abs
truth = bool
all_items = all
zip_items = zip
length = len
finite_tolerance = 1e-6

def send(status):
    channel.sendall((dumps(status) + "\n").encode("ascii"))

def unpack(x):
    if isinstance(x, dict):
        return tuple(unpack(v) for v in x["tuple"])
    if isinstance(x, list):
        return [unpack(v) for v in x]
    return x

def equal(actual, expected, mode):
    if mode == "list_float":
        return (is_instance(actual, List) and length(actual) == length(expected)
                and all_items(truth(absolute(a - e) <= finite_tolerance)
                              for a, e in zip_items(actual, expected)))
    if mode == "float":
        return truth(absolute(actual - expected) <= finite_tolerance)
    return truth(actual == expected)

try:
    initial = loads(reader.readline())
    module = types.ModuleType("__submission__")
    module.__file__ = os.path.join(os.getcwd(), "submission.py")
    sys.modules[module.__name__] = module
    program = compile(initial["code"], module.__file__, "exec")
    exec(program, module.__dict__)
    function = getattr(module, initial["name"])
    if not callable(function):
        raise TypeError("entry point is not callable")
    send("READY")
    while True:
        line = reader.readline()
        if not line:
            break
        request = loads(line)
        if request is None:
            send("DONE")
            break
        # Send only the input first.  A return value must exist before its
        # expected value is sent to the comparison harness.
        actual = function(*request["args"])
        send("RETURNED")
        comparison = loads(reader.readline())
        expected = unpack(comparison["expected"])
        if not equal(actual, expected, comparison["mode"]):
            send("FAIL")
            break
        send("OK")
except BaseError:
    try:
        send("FAIL")
    except BaseError:
        pass
'''


def _exchange(channel, message, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError
    channel.settimeout(remaining)
    channel.sendall((json.dumps(message, ensure_ascii=True, allow_nan=False,
                               separators=(",", ":")) + "\n").encode("ascii"))
    response = bytearray()
    while not response.endswith(b"\n"):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        channel.settimeout(remaining)
        part = channel.recv(64)
        if not part:
            raise EOFError
        response.extend(part)
        if len(response) > 64:
            raise ValueError("invalid worker response")
    return json.loads(response)


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; never execute submitted source in this process."""
    process = channel = child_channel = None
    directory = None
    try:
        if not isinstance(task_id, str) or task_id not in _NAMES or not isinstance(code, str):
            return "FAIL"
        cases = _cases(task_id)
        directory = tempfile.mkdtemp(prefix=".verifier-", dir=os.path.dirname(os.path.abspath(__file__)))
        channel, child_channel = socket.socketpair()
        # A small environment avoids inheriting user startup paths or secrets.
        env = {"PATH": os.defpath, "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
               "HOME": directory, "TMPDIR": directory,
               "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
               "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"}
        process = subprocess.Popen(
            [sys.executable, "-I", "-B", "-u", "-c", _WORKER, str(child_channel.fileno())],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            cwd=directory, env=env, pass_fds=(child_channel.fileno(),), start_new_session=True,
        )
        child_channel.close()
        child_channel = None
        if _exchange(channel, {"code": code, "name": _NAMES[task_id]},
                     time.monotonic() + _STARTUP_SECONDS) != "READY":
            return "FAIL"
        mode = "list_float" if task_id == "P021" else "float" if task_id == "P045" else "exact"
        for args, expected in cases:
            deadline = time.monotonic() + _INPUT_SECONDS
            if _exchange(channel, {"args": args}, deadline) != "RETURNED":
                return "FAIL"
            if _exchange(channel, {"expected": _pack(expected), "mode": mode}, deadline) != "OK":
                return "FAIL"
        if _exchange(channel, None, time.monotonic() + _STARTUP_SECONDS) != "DONE":
            return "FAIL"
        # Include nonzero interpreter exits and shutdown hangs in the verdict.
        return "PASS" if process.wait(timeout=_STARTUP_SECONDS) == 0 else "FAIL"
    except BaseException:
        return "FAIL"
    finally:
        # Always kill the process group, including descendants of an exited
        # worker, and reap the worker.  Cleanup errors cannot escape verify.
        if process is not None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                pass
            try:
                process.wait(timeout=1)
            except BaseException:
                pass
        for endpoint in (channel, child_channel):
            if endpoint is not None:
                try:
                    endpoint.close()
                except BaseException:
                    pass
        if directory is not None:
            try:
                shutil.rmtree(directory)
            except BaseException:
                pass
