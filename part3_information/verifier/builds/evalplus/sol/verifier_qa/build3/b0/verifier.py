"""Fixed, subprocess-isolated graders for the twenty supplied function tasks."""

import json
import math
import os
import random
import resource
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


def reference(task, *args):
    if task == "P001":
        result, depth, start, cleaned = [], 0, 0, args[0].replace(" ", "")
        for i, char in enumerate(cleaned):
            if char == "(":
                if depth == 0:
                    start = i
                depth += 1
            else:
                depth -= 1
                if depth == 0:
                    result.append(cleaned[start:i + 1])
        return result
    if task == "P003":
        balance = 0
        for amount in args[0]:
            balance += amount
            if balance < 0:
                return True
        return False
    if task == "P021":
        a, b = min(args[0]), max(args[0])
        return [(x - a) / (b - a) for x in args[0]]
    if task == "P044":
        x, base = args
        if x == 0:
            return "0"
        digits = []
        while x:
            digits.append(str(x % base))
            x //= base
        return "".join(reversed(digits))
    if task == "P045":
        return args[0] * args[1] / 2
    if task == "P049":
        return pow(2, args[0], args[1])
    if task == "P051":
        return "".join(c for c in args[0] if c not in "aeiouAEIOU")
    if task == "P068":
        choices = [(x, i) for i, x in enumerate(args[0]) if x % 2 == 0]
        return list(min(choices)) if choices else []
    if task == "P079":
        return "db" + bin(args[0])[2:] + "db"
    if task == "P087":
        grid, x = args
        return [(i, j) for i, row in enumerate(grid)
                for j in range(len(row) - 1, -1, -1) if row[j] == x]
    if task == "P091":
        import re
        return sum(part.strip().startswith("I ") for part in re.split(r"[.?!]", args[0]))
    if task == "P097":
        return (abs(args[0]) % 10) * (abs(args[1]) % 10)
    if task == "P108":
        def digit_sum(x):
            s = str(abs(x))
            return -int(s[0]) + sum(map(int, s[1:])) if x < 0 else sum(map(int, s))
        return sum(digit_sum(x) > 0 for x in args[0])
    if task == "P117":
        s, n = args
        return [w for w in s.split(" ") if w and
                sum(c not in "aeiouAEIOU" for c in w) == n]
    if task == "P122":
        arr, k = args
        return sum(x for x in arr[:k] if abs(x) <= 99)
    if task == "P129":
        grid, k = args
        n = len(grid)
        pos = next((i, j) for i in range(n) for j in range(n) if grid[i][j] == 1)
        result = [1]
        for _ in range(k - 1):
            i, j = pos
            pos = min(((a, b) for a, b in ((i-1, j), (i+1, j), (i, j-1), (i, j+1))
                       if 0 <= a < n and 0 <= b < n), key=lambda p: grid[p[0]][p[1]])
            result.append(grid[pos[0]][pos[1]])
        return result
    if task == "P140":
        import re
        return re.sub(r" +", lambda m: "-" if len(m[0]) > 2 else "_" * len(m[0]), args[0])
    if task == "P142":
        return sum(x*x if i % 3 == 0 else x*x*x if i % 4 == 0 else x
                   for i, x in enumerate(args[0]))
    if task == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
        a, b = args
        if a not in planets or b not in planets:
            return ()
        i, j = sorted((planets.index(a), planets.index(b)))
        return planets[i+1:j]
    if task == "P150":
        n, x, y = args
        if n < 2:
            return y
        for d in range(2, math.isqrt(n) + 1):
            if n % d == 0:
                return y
        return x
    raise ValueError(task)


def cases():
    c = {k: [] for k in FUNCTIONS}
    def add(t, *a):
        c[t].append(list(a))
    for s in ("", "()", "( ) (( )) (( )( ))", "(())()", "(((()))) (())", " ( ( ) )  () ",
              "(" * 18 + ")" * 18, "()" * 30):
        add("P001", s)
    for a in ([], [0], [1, 2, 3], [1, 2, -4, 5], [-1, 10], [5, -5, 1],
              [10**9, -10**9, -1], [0, 0, -1], [5, -2, -2, -1]):
        add("P003", a)
    for a in ([1., 2., 3., 4., 5.], [5., 1.], [-10., 0., 10.],
              [3., 3., 8., 3.], [0.1, 0.2, 0.3], [-3.2, 1.7, 8.1],
              [1e-8, 2e-8, 5e-8], [1000001., 1000002., 1000003.]):
        add("P021", a)
    for x, b in ((0, 2), (0, 9), (1, 2), (8, 3), (8, 2), (7, 2),
                 (9, 9), (80, 9), (10000, 7), (123456789, 5), (10**18, 8)):
        add("P044", x, b)
    for a, h in ((5, 3), (0, 5), (1, 1), (7, 4), (0.1, 0.3), (1e6, 3.5), (123.75, 0.8)):
        add("P045", a, h)
    for n, p in ((3, 5), (1101, 101), (0, 101), (3, 11), (100, 101),
                 (0, 1), (1, 1), (1049999, 1), (12, 2), (20, 4),
                 (23, 100), (1050000, 1000000), (1048576, 999983)):
        add("P049", n, p)
    for s in ("", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd", "ybcd", "YELLOW",
              "\tA\rE\nI", "A e I o U", "rhythm", "áéíóú", "a" * 650):
        add("P051", s)
    for a in ([], [4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2], [1, 3, 5],
              [0], [8, 6, 4, 2], [5, 4, 2, 2], [99, 100, 0], [1] * 68 + [2, 0]):
        add("P068", a)
    for n in (0, 1, 2, 15, 32, 255, 256, 1023, 10**31):
        add("P079", n)
    for grid, x in (([], 1), ([[], [1], [1, 2, 3]], 3), ([[1, 2, 1], [1, 1], [2, 1]], 1),
                    ([[0]], 1), ([[0, 0]], 0), ([[]] * 4, 1),
                    ([[i % 3 for i in range(14)] for _ in range(8)], 1)):
        add("P087", grid, x)
    for s in ("", "I", "i am here", "I am here", " I am here", "Hi.I am here",
              "Hello world", "The sky is blue. The sun is shining. I love this weather",
              "I go! I stay? I win.", "I. I am here", "Hello!I run?i walk.I swim",
              "  I now.  i then! I again", "I am." * 40):
        add("P091", s)
    for a, b in ((148, 412), (19, 28), (2020, 1851), (14, -15), (-13, 4),
                 (-13, -14), (13, -14), (-1, 9), (-10, -11), (0, -5),
                 (10**10 - 3, -10**10 + 4)):
        add("P097", a, b)
    for a in ([], [-1, 11, -11], [1, 1, 2], [0, 10, -10], [-123],
              [-19, -91, -100, -999], [10**85, -(10**85 + 99)],
              [9, -9, 90, -90, 909, -909]):
        add("P108", a)
    for s, n in (("Mary had a little lamb", 4), ("Mary had a little lamb", 3),
                 ("simple white space", 2), ("Hello world", 4), ("Uncle sam", 3),
                 ("", 0), ("a I y Y by", 0), ("a I y Y by", 1),
                 ("  aaa   bbb  aaa ", 0), ("Rhythm Yoyo", 6),
                 ("hi hi HI", 1)):
        add("P117", s, n)
    for a, k in (([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), ([-45, -100, 99, 100], 4),
                 ([-10, -99, -9, 0, 10], 5), ([100, -99, 5], 2),
                 ([9, 8, 7], 1), ([1000], 1), ([-999, -98, 98, 999], 3)):
        add("P122", a, k)
    for grid, k in (([[1, 2], [3, 4]], 1), ([[1, 2], [3, 4]], 2),
                    ([[1, 2], [3, 4]], 25),
                    ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3),
                    ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
                    ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 19)):
        add("P129", grid, k)
    r = random.Random(129)
    for n, k in ((4, 12), (5, 25), (5, 21)):
        values = list(range(1, n*n + 1))
        r.shuffle(values)
        add("P129", [values[i*n:(i+1)*n] for i in range(n)], k)
    for s in ("", "Example", "Example 1", " Example 2", " Example   3",
              " ", "  ", "   ", "    ", "a  b   c    d", "a\tb\nc", "中 文  字", " a \t  b\n   c "):
        add("P140", s)
    for a in ([], [1, 2, 3], [-1, -5, 2, -1, -5], [2], [1, 2, 3, 4, 5],
              list(range(-10, 11)), [3 * 10**9] * 17):
        add("P142", a)
    for a, b in (("Jupiter", "Neptune"), ("Earth", "Mercury"),
                 ("Mercury", "Uranus"), ("Neptune", "Jupiter"),
                 ("Mercury", "Venus"), ("Earth", "Earth"),
                 ("Pluto", "Mars"), ("", "Mars"), ("Mars", "Satturn"),
                 ("Neptune", "Mercury")):
        add("P148", a, b)
    planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
    for a in planets:
        for b in planets:
            add("P148", a, b)
    for n in (-101, -97, -30, -2, -1, 0, 1, 2, 3, 4, 7, 9, 15, 25,
              49, 97, 561, 7919, 7920, 7921):
        add("P150", n, 34, 12)
    for n, x, y in ((-7, 0, -1), (0, 101, 202), (1, -3, 17),
                    (2, -8, 0), (5, 999, -999), (11, 3, 4),
                    (21, 7, 13), (97, 0, 1), (100, 1, 0),
                    (7919, -12, 314), (7921, 85, -85)):
        add("P150", n, x, y)
    # More fixed, varied small cases. The seed and count never change.
    r = random.Random(72451)
    for _ in range(12):
        a = [r.randrange(-120, 121) for _ in range(r.randrange(1, 50))]
        add("P003", a)
        add("P122", a, r.randrange(1, len(a) + 1))
        add("P108", a)
        add("P142", a)
        add("P068", [abs(x) for x in a])
        add("P021", [float(x) for x in r.sample(range(-100, 101), 7)])
        add("P097", r.randrange(-10**10, 10**10), r.randrange(-10**10, 10**10))
        add("P049", r.randrange(0, 1050001), r.randrange(1, 1050001))
        add("P044", r.randrange(0, 10**8), r.randrange(2, 10))
    return c


CASES = cases()


RUNNER = r'''
import json, os, signal, sys

class Limit(BaseException):
    pass

def alarm(signum, frame):
    raise Limit()

def encode(value):
    t = type(value)
    if t.__module__.startswith("numpy") and t.__name__ != "ndarray" and hasattr(value, "item"):
        scalar = value.item()
        if type(scalar) in (bool, int, float):
            return encode(scalar)
    if t is list:
        return ["list", [encode(x) for x in value]]
    if t is tuple:
        return ["tuple", [encode(x) for x in value]]
    if t is bool:
        return ["bool", value]
    if t is int:
        return ["int", str(value)]
    if t is float:
        return ["float", value]
    if t is str:
        return ["str", value]
    return ["unsupported", None]

try:
    payload = json.load(sys.stdin)
    signal.signal(signal.SIGALRM, alarm)
    result_fd = os.dup(1)
    null_fd = os.open(os.devnull, os.O_WRONLY)
    os.dup2(null_fd, 1)
    os.dup2(null_fd, 2)
    os.close(null_fd)
    signal.setitimer(signal.ITIMER_REAL, 4)
    scope = {"__name__": "__main__", "__file__": "<submission>"}
    exec(compile(payload["code"], "<submission>", "exec"), scope)
    signal.setitimer(signal.ITIMER_REAL, 0)
    func = scope[payload["name"]]
    if not callable(func):
        raise TypeError("missing function")
    results = []
    for args in payload["cases"]:
        signal.setitimer(signal.ITIMER_REAL, 4)
        value = func(*args)
        signal.setitimer(signal.ITIMER_REAL, 0)
        results.append(encode(value))
    os.write(result_fd, json.dumps(results, allow_nan=False).encode())
except BaseException:
    try:
        os.write(result_fd, b"FAIL")
    except BaseException:
        pass
    sys.exit(1)
'''


def decode(item):
    if not isinstance(item, list) or len(item) != 2:
        raise ValueError("malformed result")
    tag, value = item
    if tag == "list":
        return [decode(v) for v in value]
    if tag == "tuple":
        return tuple(decode(v) for v in value)
    if tag == "bool" and type(value) is bool:
        return value
    if tag == "int" and isinstance(value, str):
        return int(value)
    if tag == "float" and type(value) is float and math.isfinite(value):
        return value
    if tag == "str" and type(value) is str:
        return value
    raise ValueError("unsupported result")


def equal(task, actual, expected):
    if task == "P045":
        return isinstance(actual, (int, float)) and abs(actual - expected) <= 1e-6
    if task == "P021":
        return (type(actual) is list and len(actual) == len(expected) and
                all(isinstance(x, (int, float)) and abs(x - y) <= 1e-6
                    for x, y in zip(actual, expected)))
    return actual == expected


def child_limits():
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024**2, 8 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CPU, (28, 29))


def verify(task_id: str, code: str) -> str:
    """Return PASS if all fixed inputs match the task's statement; never raise."""
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str) or len(code) > 2_000_000:
            return "FAIL"
        inputs = CASES[task_id]
        expected = [reference(task_id, *a) for a in inputs]
        payload = json.dumps({"code": code, "name": FUNCTIONS[task_id], "cases": inputs})
        with tempfile.TemporaryDirectory(prefix="function_verifier_") as tmp, tempfile.TemporaryFile() as result_file:
            proc = subprocess.Popen(
                [sys.executable, "-I", "-c", RUNNER],
                stdin=subprocess.PIPE, stdout=result_file, stderr=subprocess.DEVNULL,
                cwd=tmp, start_new_session=True, preexec_fn=child_limits,
            )
            try:
                proc.communicate(payload.encode(), timeout=29)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.communicate()
                return "FAIL"
            if result_file.tell() > 8_000_000:
                return "FAIL"
            result_file.seek(0)
            out = result_file.read()
        if proc.returncode != 0 or len(out) > 8_000_000:
            return "FAIL"
        actual = json.loads(out)
        if type(actual) is not list or len(actual) != len(expected):
            return "FAIL"
        return "PASS" if all(equal(task_id, decode(a), e) for a, e in zip(actual, expected)) else "FAIL"
    except BaseException:
        return "FAIL"
