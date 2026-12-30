"""Subprocess-based hidden grader for the twenty supplied function tasks."""

import json
import math
import os
import random
import re
import subprocess
import sys


TASKS = {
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


def _reference(task, a):
    if task == "P001":
        result, group, depth = [], "", 0
        for c in a[0].replace(" ", ""):
            if c == "(":
                depth += 1
            else:
                depth -= 1
            group += c
            if depth == 0:
                result.append(group)
                group = ""
        return result
    if task == "P003":
        balance = 0
        for x in a[0]:
            balance += x
            if balance < 0:
                return True
        return False
    if task == "P021":
        lo, hi = min(a[0]), max(a[0])
        return [(x - lo) / (hi - lo) for x in a[0]]
    if task == "P044":
        x, base = a
        if x == 0:
            return "0"
        digits = ""
        while x:
            digits = str(x % base) + digits
            x //= base
        return digits
    if task == "P045":
        return a[0] * a[1] / 2
    if task == "P049":
        return pow(2, a[0], a[1])
    if task == "P051":
        return "".join(c for c in a[0] if c not in "aeiouAEIOU")
    if task == "P068":
        choices = [(v, i) for i, v in enumerate(a[0]) if v % 2 == 0]
        return list(min(choices)) if choices else []
    if task == "P079":
        return "db" + format(a[0], "b") + "db"
    if task == "P087":
        return [[r, c] for r, row in enumerate(a[0])
                for c in range(len(row) - 1, -1, -1) if row[c] == a[1]]
    if task == "P091":
        return sum(bool(re.match(r"^\s*I(?:\s|$)", sentence))
                   for sentence in re.split(r"[.!?]", a[0]))
    if task == "P097":
        return abs(a[0]) % 10 * (abs(a[1]) % 10)
    if task == "P108":
        def signed_sum(x):
            digits = str(abs(x))
            return (int(digits[0]) * (-1 if x < 0 else 1)
                    + sum(map(int, digits[1:])))
        return sum(signed_sum(x) > 0 for x in a[0])
    if task == "P117":
        return [w for w in a[0].split()
                if sum(c not in "aeiouAEIOU" for c in w) == a[1]]
    if task == "P122":
        return sum(x for x in a[0][:a[1]] if abs(x) < 100)
    if task == "P129":
        grid, k = a
        n = len(grid)
        r, c = next((r, c) for r in range(n) for c in range(n)
                    if grid[r][c] == 1)
        path = [1]
        for _ in range(k - 1):
            r, c = min(((rr, cc) for rr, cc in
                        ((r-1, c), (r+1, c), (r, c-1), (r, c+1))
                        if 0 <= rr < n and 0 <= cc < n),
                       key=lambda pos: grid[pos[0]][pos[1]])
            path.append(grid[r][c])
        return path
    if task == "P140":
        return re.sub(r" {3,}", "-", a[0]).replace(" ", "_")
    if task == "P142":
        return sum(x*x if i % 3 == 0 else x*x*x if i % 4 == 0 else x
                   for i, x in enumerate(a[0]))
    if task == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter",
                   "Saturn", "Uranus", "Neptune")
        if a[0] not in planets or a[1] not in planets:
            return []
        i, j = planets.index(a[0]), planets.index(a[1])
        return list(planets[min(i, j)+1:max(i, j)])
    if task == "P150":
        n = a[0]
        prime = n >= 2 and all(n % d for d in range(2, math.isqrt(n) + 1))
        return a[1] if prime else a[2]
    raise ValueError(task)


def _balanced(rng, depth=0):
    if depth >= 3 or rng.random() < 0.35:
        return "()"
    return "(" + "".join(_balanced(rng, depth+1)
                         for _ in range(rng.randrange(1, 4))) + ")"


def _inputs(task):
    rng = random.Random(int(task[1:]) * 9011 + 33)
    if task == "P001":
        yield [""]
        yield ["( ) (( )) (( )( ))"]
        yield ["(())()(()())"]
        for _ in range(35):
            s = "".join(_balanced(rng) for _ in range(rng.randrange(1, 7)))
            yield ["".join((" " * rng.randrange(3)) + c for c in s)
                   + " " * rng.randrange(3)]
    elif task == "P003":
        for x in ([], [0], [-1], [1, -1], [1, -2, 100], [3, -2, -1]):
            yield [x]
        for _ in range(55):
            yield [[rng.randrange(-20, 21) for _ in range(rng.randrange(0, 30))]]
    elif task == "P021":
        for x in ([1., 2., 3., 4., 5.], [2., 1.], [-5., 0., 5.],
                  [1., 1., 3., 3.], [100., 100.01, 100.02]):
            yield [x]
        for _ in range(40):
            x = [rng.randrange(-1000, 1001) / 8
                 for _ in range(rng.randrange(2, 25))]
            if min(x) != max(x):
                yield [x]
    elif task == "P044":
        for x in (0, 1, 8, 9, 64, 100, 729, 1234567):
            for base in range(2, 10):
                yield [x, base]
        for _ in range(45):
            yield [rng.randrange(0, 10**12), rng.randrange(2, 10)]
    elif task == "P045":
        for a in ((5, 3), (0, 10), (1, 1), (2.5, 0.8), (1000, 0.001)):
            yield list(a)
        for _ in range(30):
            yield [rng.randrange(0, 10000) / 8,
                   rng.randrange(0, 10000) / 16]
    elif task == "P049":
        for x in ((3, 5), (1101, 101), (0, 101), (3, 11),
                  (100, 101), (0, 1), (10**9, 1000000007),
                  (987654321, 97)):
            yield list(x)
        for _ in range(45):
            yield [rng.randrange(0, 1000000), rng.randrange(1, 10000)]
    elif task == "P051":
        for s in ("", "abcdef\nghijklm", "aaaaa", "aaBAA", "AEIOUaeiou",
                  "The QUICK brown fox!", "yY\t\n123"):
            yield [s]
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ  \t\n,.!?0123"
        for _ in range(40):
            yield ["".join(rng.choices(alphabet, k=rng.randrange(0, 90)))]
    elif task == "P068":
        for x in ([], [1], [2], [4, 2, 3], [5, 0, 3, 0, 4, 2],
                  [7, 9, 3], [8, 2, 2, 4], [999, 998]):
            yield [x]
        for _ in range(45):
            yield [[rng.randrange(0, 1000) for _ in range(rng.randrange(0, 70))]]
        yield [[2 * i + 1 for i in range(9999)] + [0]]
    elif task == "P079":
        for x in (0, 1, 2, 3, 15, 32, 255, 1024, 65535, 10**18):
            yield [x]
        for _ in range(45):
            yield [rng.randrange(0, 10**14)]
    elif task == "P087":
        for x in (([], 1), ([[], [1], [1, 2, 3]], 3),
                  ([[1, 2, 1], [1], [], [2, 1, 1]], 1),
                  ([[0, 0, 0]], 0)):
            yield [x[0], x[1]]
        for _ in range(40):
            rows = [[rng.randrange(-3, 4) for _ in range(rng.randrange(0, 20))]
                    for _ in range(rng.randrange(0, 15))]
            yield [rows, rng.randrange(-3, 4)]
    elif task == "P091":
        for s in ("", "Hello world", "The sky is blue. The sun is shining. I love this weather",
                  "I am here. You are there! I agree? They don't.",
                  "I. I? I!", "Inside out. I think so", "  I go!I stay."):
            yield [s]
        starts = ("I am ready", "I", "You are ready", "It is time", "We go", "Inside")
        for _ in range(40):
            pieces = [rng.choice(starts) for _ in range(rng.randrange(0, 10))]
            yield ["".join((" " * rng.randrange(3)) + p + rng.choice(".?!")
                           for p in pieces)]
    elif task == "P097":
        for x in ((148, 412), (19, 28), (2020, 1851), (14, -15),
                  (-19, -28), (0, 123), (-10, -9)):
            yield list(x)
        for _ in range(50):
            yield [rng.randrange(-10**12, 10**12), rng.randrange(-10**12, 10**12)]
    elif task == "P108":
        for x in ([], [-1, 11, -11], [1, 1, 2], [0],
                  [-12, -19, -99, -101, -123, -999], [10, 100, 1000]):
            yield [x]
        for _ in range(50):
            yield [[rng.randrange(-100000, 100001)
                    for _ in range(rng.randrange(0, 25))]]
    elif task == "P117":
        for x in (("", 3), ("Mary had a little lamb", 4),
                  ("Mary had a little lamb", 3), ("Hello world", 4),
                  ("Uncle sam", 3), ("sky by rhythm", 3),
                  ("a e I ou", 1)):
            yield list(x)
        letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        for _ in range(45):
            words = ["".join(rng.choices(letters, k=rng.randrange(1, 12)))
                     for _ in range(rng.randrange(0, 20))]
            yield [" ".join(words), rng.randrange(1, 9)]
    elif task == "P122":
        for x in (([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
                  ([-100, -99, 0, 99, 100], 5), ([1], 1),
                  ([100, 200, 300], 2)):
            yield [x[0], x[1]]
        for _ in range(50):
            arr = [rng.randrange(-500, 501) for _ in range(rng.randrange(1, 101))]
            yield [arr, rng.randrange(1, len(arr) + 1)]
    elif task == "P129":
        yield [[[1, 2], [3, 4]], 1]
        yield [[[1, 2], [3, 4]], 8]
        yield [[[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3]
        yield [[[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1]
        for _ in range(45):
            n = rng.randrange(2, 7)
            vals = list(range(1, n*n + 1))
            rng.shuffle(vals)
            yield [[vals[i*n:(i+1)*n] for i in range(n)], rng.randrange(1, 35)]
    elif task == "P140":
        for s in ("", "Example", "Example 1", " Example 2", " Example   3",
                  " ", "  ", "   ", "    ", "a  b   c    d", "a\tb c"):
            yield [s]
        for _ in range(40):
            yield ["".join(rng.choice("abc123\t" + " " * 6)
                           for _ in range(rng.randrange(0, 80)))]
    elif task == "P142":
        for x in ([], [1, 2, 3], [-1, -5, 2, -1, -5],
                  [2], [2, 0, 0, 2, 3, 0, 2, 0, 4],
                  [2] * 13):
            yield [x]
        for _ in range(45):
            yield [[rng.randrange(-12, 13) for _ in range(rng.randrange(0, 35))]]
    elif task == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter",
                   "Saturn", "Uranus", "Neptune")
        for a in planets:
            for b in planets:
                yield [a, b]
        for x in (("Pluto", "Earth"), ("earth", "Mars"),
                  ("Neptune", "invalid"), ("", "")):
            yield list(x)
    elif task == "P150":
        for n in (-5, 0, 1, 2, 3, 4, 7, 15, 25, 49, 97, 101, 121,
                  997, 1009, 1024, 10007, 10009):
            yield [n, 34, 12]
        yield [2, "prime", "composite"]
        yield [9, "prime", "composite"]
        for _ in range(50):
            yield [rng.randrange(0, 100000), rng.randrange(-100, 101),
                   rng.randrange(-100, 101)]


def _worker():
    import contextlib
    import operator
    import resource

    try:
        resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024,) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
        payload = json.load(sys.stdin)
        task = payload["task"]
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            namespace = {"__name__": "submission"}
            exec(compile(payload["code"], "<submission>", "exec"), namespace)
            func = namespace.get(TASKS[task])
            if not callable(func):
                raise ValueError("missing function")
            for args, expected in payload["cases"]:
                actual = func(*args)
                if not _matches(task, actual, expected, operator):
                    raise ValueError("incorrect result")
        sys.stdout.write("PASS")
    except BaseException:
        sys.stdout.write("FAIL")


def _matches(task, actual, expected, operator):
    def integer(x, y):
        if isinstance(x, bool):
            return False
        try:
            return operator.index(x) == y
        except (TypeError, ValueError):
            return False

    if task == "P003":
        return type(actual) is bool and actual == expected
    if task in ("P044", "P051", "P079", "P140"):
        return type(actual) is str and actual == expected
    if task in ("P045", "P021"):
        def close(x, y):
            if isinstance(x, (bool, str, bytes, complex)):
                return False
            try:
                return math.isclose(float(x), y, rel_tol=1e-9, abs_tol=1e-9)
            except (TypeError, ValueError, OverflowError):
                return False
        if task == "P045":
            return close(actual, expected)
        return (type(actual) is list and len(actual) == len(expected)
                and all(close(x, y) for x, y in zip(actual, expected)))
    if task == "P150":
        return (integer(actual, expected) if type(expected) is int
                else type(actual) is type(expected) and actual == expected)
    if task in ("P049", "P091", "P097", "P108", "P122", "P142"):
        return integer(actual, expected)
    if task == "P148":
        return type(actual) is tuple and list(actual) == expected
    if task == "P087":
        return (type(actual) is list and len(actual) == len(expected)
                and all(type(x) is tuple and len(x) == 2
                        and integer(x[0], y[0]) and integer(x[1], y[1])
                        for x, y in zip(actual, expected)))
    if task in ("P001", "P117"):
        return (type(actual) is list and len(actual) == len(expected)
                and all(type(x) is str and x == y
                        for x, y in zip(actual, expected)))
    if task in ("P068", "P129"):
        return (type(actual) is list and len(actual) == len(expected)
                and all(integer(x, y) for x, y in zip(actual, expected)))
    return False


def verify(task_id: str, code: str) -> str:
    """Return PASS exactly when the submission passes the selected task's cases."""
    try:
        if task_id not in TASKS or not isinstance(code, str):
            return "FAIL"
        cases = [(args, _reference(task_id, args)) for args in _inputs(task_id)]
        payload = json.dumps({"task": task_id, "code": code, "cases": cases})
        result = subprocess.run(
            [sys.executable, "-I", os.path.abspath(__file__), "--worker"],
            input=payload, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, timeout=10, check=False)
        return "PASS" if result.returncode == 0 and result.stdout == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"


if __name__ == "__main__" and sys.argv[1:] == ["--worker"]:
    _worker()
