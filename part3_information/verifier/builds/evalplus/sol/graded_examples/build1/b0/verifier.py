"""Subprocess-based behavioral grader for the supplied function tasks."""

import json
import math
import os
import random
import re
import signal
import subprocess
import sys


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


def _oracle(task, args):
    if task == "P001":
        answer, group, depth = [], "", 0
        for c in args[0]:
            if c.isspace():
                continue
            group += c
            depth += (c == "(") - (c == ")")
            if depth == 0:
                answer.append(group)
                group = ""
        return answer
    if task == "P003":
        balance = 0
        for op in args[0]:
            balance += op
            if balance < 0:
                return True
        return False
    if task == "P021":
        nums = args[0]
        low, width = min(nums), max(nums) - min(nums)
        return [(x - low) / width for x in nums]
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
        return pow(2, *args)
    if task == "P051":
        return "".join(c for c in args[0] if c not in "aeiouAEIOU")
    if task == "P068":
        evens = [(v, i) for i, v in enumerate(args[0]) if v % 2 == 0]
        return list(min(evens)) if evens else []
    if task == "P079":
        return "db" + bin(args[0])[2:] + "db"
    if task == "P087":
        rows, x = args
        return [(i, j) for i, row in enumerate(rows)
                for j in range(len(row) - 1, -1, -1) if row[j] == x]
    if task == "P091":
        return sum(s.strip().startswith("I ") for s in re.split(r"[.?!]", args[0]))
    if task == "P097":
        return (abs(args[0]) % 10) * (abs(args[1]) % 10)
    if task == "P108":
        def signed_sum(n):
            digits = str(abs(n))
            return sum(map(int, digits)) if n >= 0 else -int(digits[0]) + sum(map(int, digits[1:]))
        return sum(signed_sum(n) > 0 for n in args[0])
    if task == "P117":
        s, n = args
        return [w for w in s.split() if sum(c.lower() not in "aeiou" for c in w) == n]
    if task == "P122":
        arr, k = args
        return sum(x for x in arr[:k] if abs(x) < 100)
    if task == "P129":
        grid, k = args
        n = len(grid)
        r, c = next((r, c) for r in range(n) for c in range(n) if grid[r][c] == 1)
        path = []
        for _ in range(k):
            path.append(grid[r][c])
            neighbors = [(r + dr, c + dc) for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
                         if 0 <= r + dr < n and 0 <= c + dc < n]
            r, c = min(neighbors, key=lambda p: grid[p[0]][p[1]])
        return path
    if task == "P140":
        return re.sub(r" {3,}", "-", args[0]).replace(" ", "_")
    if task == "P142":
        return sum(v * v if i % 3 == 0 else v ** 3 if i % 4 == 0 else v
                   for i, v in enumerate(args[0]))
    if task == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
        if any(p not in planets for p in args):
            return ()
        a, b = sorted((planets.index(args[0]), planets.index(args[1])))
        return planets[a + 1:b]
    if task == "P150":
        n, x, y = args
        prime = n >= 2 and all(n % d for d in range(2, math.isqrt(n) + 1))
        return x if prime else y
    raise ValueError("unknown task")


def _cases(task):
    rng = random.Random(12000 + int(task[1:]))
    cases = []

    def add(*args):
        cases.append([list(args), _oracle(task, args)])

    if task == "P001":
        for s in ("", "     ", "()", "( ) (( )) (( )( ))", " ( ) (( )) (( )( ))       ()()()",
                  "(()()) ((())) () ((())()())", " ((()))   ", "()()()"):
            add(s)
        def group(depth):
            if depth == 0 or rng.randrange(3) == 0:
                return "()"
            return "(" + "".join(group(depth - 1) for _ in range(rng.randint(1, 3))) + ")"
        for _ in range(24):
            raw = "".join(group(3) for _ in range(rng.randint(1, 8)))
            add("".join(" " * rng.randrange(4) + c for c in raw) + " " * rng.randrange(8))
    elif task == "P003":
        for a in ([], [0], [-1], [1, 2, 3], [1, 2, -4, 5],
                  [10, -10, 0], [3, -4, 100], [5, -5]):
            add(a)
        for _ in range(30):
            add([rng.randint(-30, 30) for _ in range(rng.randrange(1, 45))])
    elif task == "P021":
        for a in ([1., 2., 3., 4., 5.], [10., 5., 2.5, 0., -2.5, -5., -10.],
                  [2., 49.9], [-4., -3., -1.], [0.1, 0.2, 0.3]):
            add(a)
        for _ in range(30):
            a = [rng.randint(-1000, 1000) / 10 for _ in range(rng.randint(2, 20))]
            if min(a) != max(a):
                add(a)
    elif task == "P044":
        for x, b in ((0, 3), (1, 3), (8, 3), (8, 2), (7, 2), (9, 9), (1024, 2)):
            add(x, b)
        for _ in range(36):
            add(rng.randrange(0, 10**8), rng.randrange(2, 10))
    elif task == "P045":
        for a, h in ((5, 3), (10.5, 3.5), (0, 8), (1, 1), (0.1, 0.3), (123.45, 67.89)):
            add(a, h)
        for _ in range(24):
            add(rng.randrange(0, 2000) / 10, rng.randrange(0, 2000) / 10)
    elif task == "P049":
        for n, p in ((0, 1), (0, 101), (19, 2), (3, 5), (3, 11), (1101, 101),
                     (100, 101), (100000, 97)):
            add(n, p)
        for _ in range(35):
            add(rng.randrange(0, 5000), rng.randrange(1, 1000))
    elif task == "P051":
        for s in ("", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA",
                  "zbcd", "ybcd", "AEIOUYaeiouy",
                  "Hello, World! 123", "a e i o u", "ÁéüaA"):
            add(s)
        alphabet = "aeiouAEIOUbcdfghjklmnpqrstvwxyzY ,.!?0123\n"
        for _ in range(25):
            add("".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 80))))
    elif task == "P068":
        for a in ([], [1, 3, 5], [4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2],
                  [10000, 1, 1, 7, 1, 1], [1001, 1002], [2, 2, 0, 0]):
            add(a)
        for _ in range(27):
            add([rng.randrange(0, 20001) for _ in range(rng.randrange(0, 101))])
        add([1] * 9999 + [20000])
    elif task == "P079":
        for n in (0, 1, 2, 15, 32, 64, 255, 256, 1025, 2**80 + 9):
            add(n)
        for _ in range(30):
            add(rng.getrandbits(rng.randrange(1, 100)))
    elif task == "P087":
        for a, x in (([], 1), ([[], [1], [1, 2, 3]], 3),
                     ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
                     ([[4, 4, 4], [], [4]], 4), ([[0]], 1)):
            add(a, x)
        for _ in range(28):
            add([[rng.randrange(-3, 4) for _ in range(rng.randrange(0, 12))]
                 for _ in range(rng.randrange(0, 12))], rng.randrange(-3, 4))
    elif task == "P091":
        for s in ("", "I", "I!", "I am here.", "Hello world",
                  "The sky is blue. The sun is shining. I love this weather",
                  "Have you ever gone skydiving before? I did it once and it was amazing.",
                  "I am here! I like it? I agree.", "Inside we go. I do.",
                  "i am here. I am there"):
            add(s)
        starts = ("I am ready", "I can go", "I see", "You see", "Inside here", "We go", "I")
        for _ in range(25):
            add(" ".join(rng.choice(starts) + rng.choice(".?!") for _ in range(rng.randrange(1, 10))))
    elif task == "P097":
        for a, b in ((148, 412), (19, 28), (2020, 1851), (14, -15), (-6, -9),
                     (-10, 12), (0, -4), (-1, -1)):
            add(a, b)
        for _ in range(32):
            add(rng.randrange(-100000, 100001), rng.randrange(-100000, 100001))
    elif task == "P108":
        for a in ([], [-1, -2, 0], [-1, 11, -11], [1, 1, 2],
                  [12, 23, 34, -45, -56, 0], [-123, -900, -101, -19, 100],
                  [-99, -91, -19, -909]):
            add(a)
        for _ in range(30):
            add([rng.randrange(-10000, 10001) for _ in range(rng.randrange(0, 30))])
    elif task == "P117":
        for s, n in (("", 0), ("Mary had a little lamb", 4),
                     ("Mary had a little lamb", 3), ("simple white space", 2),
                     ("Hello world", 4), ("Uncle sam", 3),
                     ("a  a   a ", 0), ("    ", 0), ("Y y A e", 1)):
            add(s, n)
        words = ("a", "I", "y", "Mary", "world", "little", "Hello", "Python", "be", "sky")
        for _ in range(30):
            add(" " * rng.randrange(3) + (" " * rng.randrange(1, 5)).join(
                rng.choice(words) for _ in range(rng.randrange(0, 15))) + " " * rng.randrange(3),
                rng.randrange(0, 7))
    elif task == "P122":
        for a, k in (([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
                     ([-100, -89, -77, -55, 900, -44, -22, -11], 7),
                     ([-99, -88, -77, -66, -55, -44, -33, -22, -11], 5),
                     ([0, 99, 100, -99, -100], 5), ([1000], 1)):
            add(a, k)
        for _ in range(30):
            a = [rng.randrange(-1000, 1001) for _ in range(rng.randrange(1, 101))]
            add(a, rng.randrange(1, len(a) + 1))
    elif task == "P129":
        add([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3)
        add([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1)
        add([[4, 1], [2, 3]], 12)
        for _ in range(30):
            n = rng.randrange(2, 6)
            vals = list(range(1, n * n + 1))
            rng.shuffle(vals)
            add([vals[i:i + n] for i in range(0, n * n, n)], rng.randrange(1, 35))
    elif task == "P140":
        for s in ("", "Example", "Example 1", " Example 2", " Example   3",
                  "Hey    there!", "Mudasir Hanif ", "  ", "   ", "    ",
                  " a  b   c    d ", " x     y "):
            add(s)
        for _ in range(25):
            add("".join(rng.choice("abcXYZ!?  ") for _ in range(rng.randrange(0, 75))))
    elif task == "P142":
        for a in ([], [1, 2, 3], [-1, -5, 2, -1, -5], [2],
                  [1] * 13, [-2] * 13, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]):
            add(a)
        for _ in range(30):
            add([rng.randrange(-10, 11) for _ in range(rng.randrange(0, 25))])
    elif task == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
        for p in planets:
            for q in planets:
                add(p, q)
        for a, b in (("Pluto", "Earth"), ("earth", "Mars"),
                     ("Mars", "Mars!"), ("", "")):
            add(a, b)
    elif task == "P150":
        add(7, 34, 12)
        add(15, 8, 5)
        for n in (-100, -2, -1, 0, 1, 2, 3, 4, 7, 15, 25, 97, 9973, 10000):
            add(n, 34, 12)
        for _ in range(30):
            add(rng.randrange(-100, 20000), rng.randrange(-1000, 1001), rng.randrange(-1000, 1001))
    return cases


_RUNNER = r'''
import json, os, sys

def encode(value):
    kind = type(value)
    if kind is bool:
        return ["bool", value]
    if kind is int:
        return ["int", value]
    if kind is float:
        if not __import__("math").isfinite(value):
            raise ValueError("nonfinite output")
        return ["float", value]
    if kind is str:
        return ["str", value]
    if kind is list or kind is tuple:
        return ["list" if kind is list else "tuple", [encode(x) for x in value]]
    # Numpy scalar numbers are acceptable for numeric results.
    if kind.__module__.startswith("numpy") and hasattr(value, "item"):
        return encode(value.item())
    raise TypeError("unsupported output type")

payload = json.load(sys.stdin)
protocol = os.dup(1)
null = os.open(os.devnull, os.O_WRONLY)
os.dup2(null, 1)
os.dup2(null, 2)
os.close(null)
try:
    namespace = {"__name__": "__submission__"}
    exec(compile(payload["code"], "<submission>", "exec"), namespace)
    func = namespace[payload["function"]]
    if not callable(func):
        raise TypeError("missing function")
    results = []
    for args, unused_expected in payload["cases"]:
        results.append(encode(func(*args)))
    reply = {"ok": True, "results": results}
except BaseException:
    reply = {"ok": False}
os.write(protocol, json.dumps(reply, allow_nan=False).encode())
os.close(protocol)
'''


def _matches(actual, expected, numeric=False):
    kind, value = actual
    if isinstance(expected, bool):
        return kind == "bool" and value is expected
    if isinstance(expected, int):
        return kind == "int" and value == expected
    if isinstance(expected, float):
        return kind in ("int", "float") and math.isclose(value, expected, rel_tol=1e-10, abs_tol=1e-12)
    if isinstance(expected, str):
        return kind == "str" and value == expected
    if isinstance(expected, (list, tuple)):
        required = "list" if isinstance(expected, list) else "tuple"
        return (kind == required and len(value) == len(expected) and
                all(_matches(a, b, numeric) for a, b in zip(value, expected)))
    return False


def verify(task_id: str, code: str) -> str:
    """Return PASS iff the submission passes the behavioral test suite."""
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        cases = _cases(task_id)
        payload = {"code": code, "function": FUNCTIONS[task_id], "cases": cases}
        process = subprocess.Popen(
            [sys.executable, "-I", "-B", "-c", _RUNNER],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, start_new_session=True,
            cwd=os.path.dirname(os.path.abspath(__file__)),
        )
        try:
            output, _ = process.communicate(input=json.dumps(payload), timeout=8)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate(timeout=1)
            return "FAIL"
        if process.returncode != 0:
            return "FAIL"
        result = json.loads(output)
        if not result.get("ok") or len(result["results"]) != len(cases):
            return "FAIL"
        return "PASS" if all(_matches(actual, expected) for actual, (_, expected)
                             in zip(result["results"], cases)) else "FAIL"
    except BaseException:
        return "FAIL"
