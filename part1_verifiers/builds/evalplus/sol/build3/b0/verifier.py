"""Deterministic, subprocess-isolated graders for the supplied function tasks."""

import json
import math
import os
import random
import re
import subprocess
import sys
import tempfile


NAMES = {
    "P001": "separate_paren_groups", "P003": "below_zero",
    "P021": "rescale_to_unit", "P044": "change_base",
    "P045": "triangle_area", "P049": "modp", "P051": "remove_vowels",
    "P068": "pluck", "P079": "decimal_to_binary", "P087": "get_row",
    "P091": "is_bored", "P097": "multiply", "P108": "count_nums",
    "P117": "select_words", "P122": "add_elements", "P129": "minPath",
    "P140": "fix_spaces", "P142": "sum_squares", "P148": "bf",
    "P150": "x_or_y",
}

PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")


def _expected(task, args):
    if task == "P001":
        groups, depth, start = [], 0, 0
        s = args[0].replace(" ", "")
        for i, ch in enumerate(s):
            if ch == "(":
                if depth == 0:
                    start = i
                depth += 1
            else:
                depth -= 1
                if depth == 0:
                    groups.append(s[start:i + 1])
        return groups
    if task == "P003":
        total = 0
        for op in args[0]:
            total += op
            if total < 0:
                return True
        return False
    if task == "P021":
        a = args[0]
        lo, hi = min(a), max(a)
        return [(v - lo) / (hi - lo) for v in a]
    if task == "P044":
        x, base = args
        if x == 0:
            return "0"
        digits = []
        while x:
            x, rem = divmod(x, base)
            digits.append(str(rem))
        return "".join(reversed(digits))
    if task == "P045":
        return args[0] * args[1] / 2
    if task == "P049":
        return pow(2, args[0], args[1])
    if task == "P051":
        return "".join(ch for ch in args[0] if ch not in "aeiouAEIOU")
    if task == "P068":
        evens = [(v, i) for i, v in enumerate(args[0]) if v % 2 == 0]
        return list(min(evens)) if evens else []
    if task == "P079":
        return "db" + format(args[0], "b") + "db"
    if task == "P087":
        grid, x = args
        return [[i, j] for i, row in enumerate(grid) for j in range(len(row) - 1, -1, -1) if row[j] == x]
    if task == "P091":
        return sum(bool(re.match(r"\s*I\b", sentence)) for sentence in re.split(r"[.?!]", args[0]))
    if task == "P097":
        return (abs(args[0]) % 10) * (abs(args[1]) % 10)
    if task == "P108":
        def digit_sum(n):
            digits = [int(c) for c in str(abs(n))]
            return sum(digits) - (2 * digits[0] if n < 0 else 0)
        return sum(digit_sum(n) > 0 for n in args[0])
    if task == "P117":
        s, n = args
        return [w for w in s.split() if sum(ch.lower() not in "aeiou" for ch in w) == n]
    if task == "P122":
        arr, k = args
        return sum(v for v in arr[:k] if abs(v) < 100)
    if task == "P129":
        grid, k = args
        n = len(grid)
        r, c = next((r, c) for r in range(n) for c in range(n) if grid[r][c] == 1)
        result = [1]
        for _ in range(k - 1):
            r, c = min(((rr, cc) for rr, cc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1))
                        if 0 <= rr < n and 0 <= cc < n), key=lambda pos: grid[pos[0]][pos[1]])
            result.append(grid[r][c])
        return result
    if task == "P140":
        return re.sub(r" {3,}", "-", args[0]).replace(" ", "_")
    if task == "P142":
        return sum(v * v if i % 3 == 0 else v ** 3 if i % 4 == 0 else v
                   for i, v in enumerate(args[0]))
    if task == "P148":
        a, b = args
        if a not in PLANETS or b not in PLANETS:
            return []
        i, j = sorted((PLANETS.index(a), PLANETS.index(b)))
        return list(PLANETS[i + 1:j])
    if task == "P150":
        n, x, y = args
        prime = n >= 2 and all(n % d for d in range(2, math.isqrt(n) + 1))
        return x if prime else y
    raise ValueError(task)


def _groups(rng):
    def group(depth=0):
        if depth >= 4 or rng.randrange(3) == 0:
            return "()"
        return "(" + "".join(group(depth + 1) for _ in range(rng.randint(1, 3))) + ")"
    return "".join((" " * rng.randint(0, 2)).join(ch for ch in group()) + " " * rng.randint(0, 3)
                   for _ in range(rng.randint(0, 5)))


def _cases(task):
    rng = random.Random(41577 + int(task[1:]))
    cases = []
    def add(*args):
        cases.append(list(args))

    if task == "P001":
        for s in ("", "()", "( ) (( )) (( )( ))", "((()))()(()())", "  ( ( ) )  ()"):
            add(s)
        for _ in range(35): add(_groups(rng))
    elif task == "P003":
        for a in ([], [0], [-1], [1, 2, -4, 5], [1, 2, -3], [3, -3, 1, -2], [10, -5, -5]): add(a)
        for _ in range(45): add([rng.randint(-15, 15) for _ in range(rng.randint(0, 30))])
    elif task == "P021":
        for a in ([1., 2., 3., 4., 5.], [5., 1.], [-5., 0., 5.], [3., 3., 4.], [0.1, 0.3, 0.2]): add(a)
        for _ in range(35):
            a = [rng.randint(-1000, 1000) / 10 for _ in range(rng.randint(2, 20))]
            if min(a) != max(a): add(a)
    elif task == "P044":
        for base in range(2, 10):
            for x in (0, 1, base - 1, base, base + 1, base ** 3 - 1, 1234567): add(x, base)
        for _ in range(20): add(rng.randrange(10 ** 12), rng.randint(2, 9))
    elif task == "P045":
        for a, h in ((5, 3), (0, 5), (3, 0), (0.5, 0.25), (100000, 0.001)): add(a, h)
        for _ in range(30): add(rng.randint(0, 10000) / 8, rng.randint(0, 10000) / 16)
    elif task == "P049":
        for n, p in ((3, 5), (1101, 101), (0, 101), (3, 11), (100, 101), (0, 1), (100000000, 97), (10 ** 12, 1009)):
            add(n, p)
        for _ in range(35): add(rng.randint(0, 100000), rng.randint(1, 10000))
    elif task == "P051":
        for s in ("", "abcdef\nghijklm", "aaaaa", "aaBAA", "zbcd", "AEIOUaeiou", "Yy", " a\tE!O? "):
            add(s)
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ  \n!?0123"
        for _ in range(30): add("".join(rng.choice(alphabet) for _ in range(rng.randint(0, 80))))
    elif task == "P068":
        for a in ([], [4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2], [1, 3, 5], [2, 2, 0], [9, 7, 6, 4, 6]): add(a)
        for _ in range(35): add([rng.randint(0, 1000) for _ in range(rng.randint(0, 80))])
        add([999] * 4999 + [0] + [2] * 5000)
    elif task == "P079":
        for n in (0, 1, 2, 15, 32, 1023, 1024, 2 ** 100 + 7): add(n)
        for _ in range(30): add(rng.randrange(2 ** 100))
    elif task == "P087":
        for grid, x in (([], 1), ([[], [1], [1, 2, 3]], 3), ([[1, 2, 1], [1, 1]], 1), ([[], []], 0)):
            add(grid, x)
        for _ in range(40):
            grid = [[rng.randint(-3, 3) for _ in range(rng.randint(0, 10))] for _ in range(rng.randint(0, 8))]
            add(grid, rng.randint(-3, 3))
    elif task == "P091":
        for s in ("", "Hello world", "I", "I love it", "The sky is blue. The sun is shining. I love this weather",
                  "I am here! I am there? They go. I stay", "Hi.  I run", "Ice cream. I eat", " i speak. I speak",
                  "We go!\nI return.\tI wait", "I!I?I."):
            add(s)
        words = ("I", "You", "We", "They", "It", "Hi", "Ice", "if", "love", "go")
        for _ in range(30):
            s = "".join(rng.choice(("", " ", "\t")) + rng.choice(words) + " " + rng.choice(words) + rng.choice((".", "?", "!")) for _ in range(rng.randint(0, 10)))
            add(s)
    elif task == "P097":
        for a, b in ((148, 412), (19, 28), (2020, 1851), (14, -15), (-19, -28), (0, 9), (-10, 7)):
            add(a, b)
        for _ in range(40): add(rng.randint(-10 ** 9, 10 ** 9), rng.randint(-10 ** 9, 10 ** 9))
    elif task == "P108":
        for a in ([], [-1, 11, -11], [1, 1, 2], [0, 10, -10], [-123, -912, -19], [100, -100, -909], [9, -9]): add(a)
        for _ in range(40): add([rng.randint(-100000, 100000) for _ in range(rng.randint(0, 35))])
    elif task == "P117":
        for s, n in (("", 3), ("Mary had a little lamb", 4), ("Mary had a little lamb", 3),
                     ("simple white space", 2), ("Hello world", 4), ("Uncle sam", 3),
                     ("AEIOU xyz Yy", 0), ("AEIOU xyz Yy", 2), ("  a  bee  see ", 1)):
            add(s, n)
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        for _ in range(40):
            s = " ".join("".join(rng.choice(alphabet) for _ in range(rng.randint(1, 12))) for _ in range(rng.randint(0, 12)))
            add(s, rng.randint(0, 10))
    elif task == "P122":
        for a, k in (([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), ([100, 99, -99, -100], 4),
                     ([0], 1), ([-9, -10, -99], 2), ([1000, 2000, 1], 2)):
            add(a, k)
        for _ in range(40):
            a = [rng.randint(-200, 200) for _ in range(rng.randint(1, 100))]
            add(a, rng.randint(1, len(a)))
    elif task == "P129":
        add([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3)
        add([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1)
        add([[4, 3], [2, 1]], 20)
        for _ in range(35):
            n = rng.randint(2, 6)
            values = list(range(1, n * n + 1))
            rng.shuffle(values)
            add([values[i:i + n] for i in range(0, n * n, n)], rng.randint(1, 30))
    elif task == "P140":
        for s in ("", "Example", "Example 1", " Example 2", " Example   3", " ", "  ", "   ",
                  "a  b", "a   b", "a    b", "  a   b  c    ", "\ta \tb"):
            add(s)
        alphabet = "abcXYZ012   \t\n"
        for _ in range(40): add("".join(rng.choice(alphabet) for _ in range(rng.randint(0, 100))))
    elif task == "P142":
        for a in ([1, 2, 3], [], [-1, -5, 2, -1, -5], [2], [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]): add(a)
        for _ in range(40): add([rng.randint(-10, 10) for _ in range(rng.randint(0, 30))])
    elif task == "P148":
        for a in (*PLANETS, "Pluto", "earth", ""):
            for b in (*PLANETS, "Pluto", "earth", ""):
                add(a, b)
    elif task == "P150":
        for n in (0, 1, 2, 3, 4, 7, 9, 15, 17, 49, 97, 101, 121, -7, 9973, 10007): add(n, 34, 12)
        add(2, "prime", "composite")
        add(9, "prime", "composite")
        for _ in range(35): add(rng.randint(-100, 50000), rng.randint(-1000, 1000), rng.randint(-1000, 1000))
    return [{"args": a, "want": _expected(task, a)} for a in cases]


_CHILD = r'''
import contextlib, json, math, operator, os, sys

def integer_equal(got, want):
    if isinstance(got, bool):
        return False
    try:
        return operator.index(got) == want
    except (TypeError, ValueError, OverflowError):
        return False

def real_equal(got, want):
    if isinstance(got, bool) or not hasattr(got, "__float__"):
        return False
    try:
        return math.isclose(float(got), want, rel_tol=1e-9, abs_tol=1e-9)
    except (TypeError, ValueError, OverflowError):
        return False

def equal(task, got, want):
    if task == "P087":
        return type(got) is list and len(got) == len(want) and all(
            type(item) is tuple and len(item) == 2 and
            all(integer_equal(x, y) for x, y in zip(item, expected))
            for item, expected in zip(got, want))
    if task == "P148":
        return type(got) is tuple and list(got) == want and all(type(x) is str for x in got)
    if task in ("P001", "P021", "P068", "P117", "P129"):
        if type(got) is not list or len(got) != len(want):
            return False
        if task == "P021":
            return all(real_equal(x, y) for x, y in zip(got, want))
        if task in ("P068", "P129"):
            return all(integer_equal(x, y) for x, y in zip(got, want))
        return all(type(x) is type(y) and x == y for x, y in zip(got, want))
    if task == "P003":
        return type(got) is bool and got == want
    if task in ("P044", "P051", "P079", "P140"):
        return type(got) is str and got == want
    if task == "P045":
        return real_equal(got, want)
    if task == "P150" and type(want) is str:
        return type(got) is str and got == want
    return integer_equal(got, want)

payload = json.load(sys.stdin)
result = "FAIL"
try:
    with open(os.devnull, "w") as null, contextlib.redirect_stdout(null), contextlib.redirect_stderr(null):
        namespace = {"__name__": "__submission__"}
        exec(compile(payload["code"], "<submission>", "exec"), namespace)
        fn = namespace.get(payload["name"])
        if callable(fn):
            result = "PASS"
            for case in payload["cases"]:
                try:
                    got = fn(*case["args"])
                    if not equal(payload["task"], got, case["want"]):
                        result = "FAIL"
                        break
                except BaseException:
                    result = "FAIL"
                    break
except BaseException:
    result = "FAIL"
with open(sys.argv[1], "w", encoding="utf-8") as out:
    out.write(result)
'''


def verify(task_id: str, code: str) -> str:
    """Return PASS iff the submitted function passes this task's test suite."""
    try:
        if task_id not in NAMES or not isinstance(code, str):
            return "FAIL"
        payload = {"task": task_id, "name": NAMES[task_id], "code": code, "cases": _cases(task_id)}
        with tempfile.TemporaryDirectory(prefix="function_grader_") as directory:
            result_path = os.path.join(directory, "result")
            run = subprocess.run(
                [sys.executable, "-I", "-c", _CHILD, result_path],
                input=json.dumps(payload), text=True, cwd=directory,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=10, check=False,
            )
            if run.returncode != 0:
                return "FAIL"
            with open(result_path, encoding="utf-8") as result:
                return "PASS" if result.read() == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"
