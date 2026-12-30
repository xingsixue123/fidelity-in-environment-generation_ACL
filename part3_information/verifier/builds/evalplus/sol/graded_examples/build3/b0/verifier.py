"""Isolated, deterministic functional checks for the twenty supplied tasks."""

import json
import os
import random
import re
import signal
import subprocess
import sys


IDS = {
    "P001": "separate_paren_groups", "P003": "below_zero",
    "P021": "rescale_to_unit", "P044": "change_base",
    "P045": "triangle_area", "P049": "modp", "P051": "remove_vowels",
    "P068": "pluck", "P079": "decimal_to_binary", "P087": "get_row",
    "P091": "is_bored", "P097": "multiply", "P108": "count_nums",
    "P117": "select_words", "P122": "add_elements", "P129": "minPath",
    "P140": "fix_spaces", "P142": "sum_squares", "P148": "bf",
    "P150": "x_or_y",
}


def _answer(task, args):
    if task == "P001":
        s = args[0].replace(" ", "")
        result, depth, start = [], 0, 0
        for i, char in enumerate(s):
            if char == "(":
                if depth == 0:
                    start = i
                depth += 1
            else:
                depth -= 1
                if depth == 0:
                    result.append(s[start:i + 1])
        return result
    if task == "P003":
        balance = 0
        for operation in args[0]:
            balance += operation
            if balance < 0:
                return True
        return False
    if task == "P021":
        numbers = args[0]
        lo, hi = min(numbers), max(numbers)
        return [(x - lo) / (hi - lo) for x in numbers]
    if task == "P044":
        x, base = args
        if x == 0:
            return "0"
        digits = ""
        while x:
            digits = str(x % base) + digits
            x //= base
        return digits
    if task == "P045":
        return args[0] * args[1] / 2
    if task == "P049":
        return pow(2, args[0], args[1])
    if task == "P051":
        return "".join(c for c in args[0] if c not in "aeiouAEIOU")
    if task == "P068":
        return min(([x, i] for i, x in enumerate(args[0]) if x % 2 == 0), default=[], key=lambda pair: (pair[0], pair[1]))
    if task == "P079":
        return "db" + bin(args[0])[2:] + "db"
    if task == "P087":
        return [(i, j) for i, row in enumerate(args[0]) for j in range(len(row) - 1, -1, -1) if row[j] == args[1]]
    if task == "P091":
        return sum(s.strip().startswith("I ") for s in re.split(r"[.?!]", args[0]))
    if task == "P097":
        return (abs(args[0]) % 10) * (abs(args[1]) % 10)
    if task == "P108":
        def digit_sum(x):
            digits = str(abs(x))
            return -int(digits[0]) + sum(map(int, digits[1:])) if x < 0 else sum(map(int, digits))
        return sum(digit_sum(x) > 0 for x in args[0])
    if task == "P117":
        s, n = args
        return [w for w in s.split() if sum(c.lower() in "bcdfghjklmnpqrstvwxyz" for c in w) == n]
    if task == "P122":
        arr, k = args
        return sum(x for x in arr[:k] if abs(x) < 100)
    if task == "P129":
        grid, k = args
        n = len(grid)
        r, c = next((r, c) for r in range(n) for c in range(n) if grid[r][c] == 1)
        path = [1]
        for _ in range(k - 1):
            r, c = min(((nr, nc) for nr, nc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1))
                        if 0 <= nr < n and 0 <= nc < n), key=lambda pos: grid[pos[0]][pos[1]])
            path.append(grid[r][c])
        return path
    if task == "P140":
        return re.sub(r" +", lambda m: "_" * len(m[0]) if len(m[0]) <= 2 else "-", args[0])
    if task == "P142":
        return sum(x * x if i % 3 == 0 else x ** 3 if i % 4 == 0 else x for i, x in enumerate(args[0]))
    if task == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
        if args[0] not in planets or args[1] not in planets:
            return ()
        i, j = sorted((planets.index(args[0]), planets.index(args[1])))
        return planets[i + 1:j]
    if task == "P150":
        n, x, y = args
        if n < 2:
            return y
        for divisor in range(2, int(n ** 0.5) + 1):
            if n % divisor == 0:
                return y
        return x
    raise ValueError(task)


def _cases(task):
    rng = random.Random(int(task[1:]) * 271828)
    cases = []

    def add(*args):
        cases.append([list(args), _answer(task, args)])

    if task == "P001":
        for s in ("", " ", "( ) (( )) (( )( ))       ()()()", "(()()) ((())) () ((())()())", "()", "(((())))", "()()()"):
            add(s)
        for _ in range(48):
            parts = []
            for _ in range(rng.randint(1, 10)):
                opens, closes, out = 0, 0, []
                target = rng.randint(1, 10)
                while closes < target:
                    if opens < target and (opens == closes or rng.random() < .55):
                        out.append("("); opens += 1
                    else:
                        out.append(")"); closes += 1
                    if rng.random() < .27:
                        out.append(" " * rng.randint(1, 4))
                parts.append("".join(out))
            add((" " * rng.randint(0, 4)).join(parts))
    elif task == "P003":
        for a in ([], [1, 2, 3], [1, 2, -4, 5], [-1], [0], [2, -2], [5, -6, 100], [0, 0, -1]): add(a)
        for _ in range(70): add([rng.randint(-100, 100) for _ in range(rng.randint(0, 80))])
    elif task == "P021":
        for a in ([1., 2., 3., 4., 5.], [10., 5., 2.5, 0., -2.5, -5., -10.], [2., 49.9], [3., -3.], [-7., -3., -5., -3.]): add(a)
        for _ in range(60):
            a = [rng.randint(-200, 200) / 4 for _ in range(rng.randint(2, 20))]
            if min(a) != max(a): add(a)
    elif task == "P044":
        for base in range(2, 10):
            for x in (0, 1, base - 1, base, base + 1, base ** 2 - 1, base ** 4, 12345, 987654321): add(x, base)
        for _ in range(35): add(rng.randrange(10 ** 12), rng.randrange(2, 10))
    elif task == "P045":
        for a, h in ((5, 3), (10.5, 3.5), (0, 5), (1, 1), (0.1, 0.3), (99.9, 42.25)): add(a, h)
        for _ in range(60): add(rng.randint(0, 1000) / 4, rng.randint(0, 1000) / 8)
    elif task == "P049":
        for n in (0, 1, 2, 3, 19, 100, 1101, 100000, 1000000):
            for p in (1, 2, 3, 5, 11, 101, 1009): add(n, p)
        for _ in range(30): add(rng.randint(0, 100000), rng.randint(1, 10000))
    elif task == "P051":
        for s in ("", "abcdef\nghijklm", "aaBAA", "ybcd", "AEIOUaeiou", "Yy", "Hello, World!", "a e i o u", "\tA\nE\rI") : add(s)
        alphabet = "aAeEiIoOuUbcdfgXYZ 123,.!?\n"
        for _ in range(40): add("".join(rng.choices(alphabet, k=rng.randint(0, 100))))
    elif task == "P068":
        for a in ([], [4, 2, 3], [5, 0, 3, 0, 4, 2], [1, 3, 5], [10000, 1, 1, 7, 1, 1], [2, 2, 2], [9999, 10002]): add(a)
        for _ in range(50): add([rng.randint(0, 30000) for _ in range(rng.randint(1, 100))])
        add([2 * i + 1 for i in range(9999)] + [100000])
    elif task == "P079":
        for n in (0, 1, 2, 15, 32, 255, 256, 1023, 1024, 10 ** 12): add(n)
        for _ in range(40): add(rng.randrange(10 ** 14))
    elif task == "P087":
        for a, x in (([], 1), ([[], [1], [1, 2, 3]], 3), ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1), ([[2, 2, 2], [], [2]], 2), ([[-1, 0], [0, -1]], -1)): add(a, x)
        for _ in range(60): add([[rng.randint(-4, 4) for _ in range(rng.randint(0, 12))] for _ in range(rng.randint(0, 10))], rng.randint(-4, 4))
    elif task == "P091":
        for s in ("", "I", "I.", "I love this weather", "The sky is blue. The sun is shining. I love this weather", "Have you ever gone skydiving before? I did it once and it was amazing.", "I am here! I went? I will.", "Inside. I do!", " I am.  I am!", "I! I? I."): add(s)
        words = ["I am happy", "You are here", "Inside a house", "I think so", "The end", "I", "I went out"]
        for _ in range(45): add("".join(rng.choice(words) + rng.choice([". ", "? ", "! "]) for _ in range(rng.randint(1, 8))))
    elif task == "P097":
        for a, b in ((148, 412), (19, 28), (2020, 1851), (14, -15), (-6, -9), (0, 0), (-10, 99), (-1, 21)): add(a, b)
        for _ in range(65): add(rng.randint(-100000, 100000), rng.randint(-100000, 100000))
    elif task == "P108":
        for a in ([], [-1, 11, -11], [-1, -2, 0], [12, 23, 34, -45, -56, 0], [1, 1, 2], [-12, -19, -99, -909], [0]): add(a)
        for _ in range(55): add([rng.randint(-99999, 99999) for _ in range(rng.randint(0, 35))])
    elif task == "P117":
        for s, n in (("Mary had a little lamb", 4), ("Mary had a little lamb", 3), ("simple white space", 2), ("Hello world", 4), ("Uncle sam", 3), ("", 0), ("  a  a ", 0), ("b bb bbb", 1), ("Yy Aa", 2)): add(s, n)
        words = ["a", "I", "Mary", "little", "world", "Uncle", "rhythm", "bcdf", "sky", "APPLE", "by", "zz"]
        for _ in range(65): add((" " * rng.randint(1, 4)).join(rng.choices(words, k=rng.randint(0, 15))), rng.randint(0, 6))
    elif task == "P122":
        for a, k in (([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), ([-100, -89, -77, -55, 900, -44, -22, -11], 7), ([-99, -88, -77, -66, -55, -44, -33, -22, -11], 5), ([0], 1), ([100, 99, -100, -99], 4)): add(a, k)
        for _ in range(65):
            a = [rng.randint(-1000, 1000) for _ in range(rng.randint(1, 60))]
            add(a, rng.randint(1, len(a)))
    elif task == "P129":
        for grid, k in (([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3), ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1), ([[1, 2], [3, 4]], 12), ([[4, 3], [2, 1]], 5)): add(grid, k)
        for _ in range(52):
            n = rng.randint(2, 6)
            values = list(range(1, n * n + 1)); rng.shuffle(values)
            add([values[i:i + n] for i in range(0, len(values), n)], rng.randint(1, 45))
    elif task == "P140":
        for s in ("", "Example", "Example 1", " Example 2", " Example   3", "Hey    there!", "Mudasir Hanif ", " ", "  ", "   ", "a  b", "a     b", "   a   "): add(s)
        for _ in range(50): add("".join(rng.choice(["a", "B", "_", "-", " "]) for _ in range(rng.randint(0, 65))))
    elif task == "P142":
        for a in ([1, 2, 3], [], [-1, -5, 2, -1, -5], [0] * 13, list(range(1, 14)), [-2] * 15): add(a)
        for _ in range(65): add([rng.randint(-12, 12) for _ in range(rng.randint(0, 35))])
    elif task == "P148":
        planets = ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", "earth", ""]
        for p in planets:
            for q in planets: add(p, q)
    elif task == "P150":
        for n in (-100, -2, -1, 0, 1, 2, 3, 4, 7, 15, 49, 97, 101, 121, 9973, 99991, 100000): add(n, 34, 12)
        for _ in range(65): add(rng.randint(-100, 200000), rng.randint(-1000, 1000), rng.randint(-1000, 1000))
    return cases


_RUNNER = r'''
import json, math, resource, sys

resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024, 768 * 1024 * 1024))

def same(got, expected, task):
    if task == "P003":
        return type(got) is bool and got == expected
    if task == "P021":
        return isinstance(got, list) and len(got) == len(expected) and all(
            isinstance(x, (int, float)) and not isinstance(x, bool) and math.isclose(x, y, rel_tol=1e-9, abs_tol=1e-9)
            for x, y in zip(got, expected))
    if task == "P045":
        return isinstance(got, (int, float)) and not isinstance(got, bool) and math.isclose(got, expected, rel_tol=1e-9, abs_tol=1e-9)
    if task == "P087":
        return isinstance(got, list) and all(type(x) is tuple for x in got) and got == [tuple(x) for x in expected]
    if task == "P148":
        return type(got) is tuple and got == tuple(expected)
    if task in ("P001", "P068", "P117", "P129"):
        return type(got) is list and got == expected
    if task in ("P044", "P051", "P079", "P140"):
        return type(got) is str and got == expected
    return type(got) is int and got == expected

try:
    payload = json.load(sys.stdin)
    namespace = {"__name__": "__submission__"}
    exec(compile(payload["code"], "<submission>", "exec"), namespace)
    fn = namespace.get(payload["name"])
    if not callable(fn):
        sys.exit(20)
    for args, expected in payload["cases"]:
        if not same(fn(*args), expected, payload["task"]):
            sys.exit(20)
except BaseException:
    sys.exit(20)
sys.exit(19)
'''


def verify(task_id: str, code: str) -> str:
    """Return PASS iff the submitted function passes the task's checks."""
    try:
        if task_id not in IDS or not isinstance(code, str):
            return "FAIL"
        payload = json.dumps({"task": task_id, "name": IDS[task_id], "code": code, "cases": _cases(task_id)})
        process = subprocess.Popen([sys.executable, "-I", "-c", _RUNNER], stdin=subprocess.PIPE,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            process.communicate(payload.encode(), timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            return "FAIL"
        return "PASS" if process.returncode == 19 else "FAIL"
    except BaseException:
        return "FAIL"
