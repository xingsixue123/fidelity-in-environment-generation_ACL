"""Hidden, subprocess-isolated functional checks for the tasks in spec_0."""

import json
import math
import os
import random
import select
import signal
import subprocess
import sys


FUNCTIONS = {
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


def _oracle(task, *args):
    if task == "P001":
        groups, group, depth = [], "", 0
        for ch in args[0]:
            if ch == " ":
                continue
            group += ch
            depth += 1 if ch == "(" else -1
            if depth == 0:
                groups.append(group)
                group = ""
        return groups
    if task == "P003":
        total = 0
        for x in args[0]:
            total += x
            if total < 0:
                return True
        return False
    if task == "P021":
        xs = args[0]
        lo, hi = min(xs), max(xs)
        return [(x - lo) / (hi - lo) for x in xs]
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
        evens = ((v, i) for i, v in enumerate(args[0]) if v % 2 == 0)
        best = min(evens, default=None)
        return list(best) if best is not None else []
    if task == "P079":
        return "db" + format(args[0], "b") + "db"
    if task == "P087":
        matrix, x = args
        return [(i, j) for i, row in enumerate(matrix)
                for j in range(len(row) - 1, -1, -1) if row[j] == x]
    if task == "P091":
        import re
        return sum(1 for sentence in re.split(r"[.?!]", args[0])
                   if sentence.strip().startswith("I "))
    if task == "P097":
        return abs(args[0]) % 10 * (abs(args[1]) % 10)
    if task == "P108":
        def signed_digit_sum(x):
            digits = str(abs(x))
            return (int(digits[0]) * (-1 if x < 0 else 1)
                    + sum(map(int, digits[1:])))
        return sum(signed_digit_sum(x) > 0 for x in args[0])
    if task == "P117":
        s, n = args
        return [word for word in s.split()
                if sum(ch.lower() not in "aeiou" for ch in word) == n]
    if task == "P122":
        arr, k = args
        return sum(x for x in arr[:k] if abs(x) < 100)
    if task == "P129":
        grid, k = args
        n = len(grid)
        positions = {grid[i][j]: (i, j) for i in range(n) for j in range(n)}
        value = 1
        path = [value]
        for _ in range(k - 1):
            i, j = positions[value]
            neighbors = []
            for di, dj in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                ni, nj = i + di, j + dj
                if 0 <= ni < n and 0 <= nj < n:
                    neighbors.append(grid[ni][nj])
            value = min(neighbors)
            path.append(value)
        return path
    if task == "P140":
        import re
        return re.sub(r" +", lambda m: "-" if len(m.group()) > 2
                      else "_" * len(m.group()), args[0])
    if task == "P142":
        return sum(x * x if i % 3 == 0 else x ** 3 if i % 4 == 0 else x
                   for i, x in enumerate(args[0]))
    if task == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter",
                   "Saturn", "Uranus", "Neptune")
        a, b = args
        if a not in planets or b not in planets:
            return ()
        ia, ib = planets.index(a), planets.index(b)
        return planets[min(ia, ib) + 1:max(ia, ib)]
    if task == "P150":
        n, x, y = args
        prime = n >= 2 and all(n % d for d in range(2, math.isqrt(n) + 1))
        return x if prime else y
    raise ValueError("unknown task")


def _cases(task):
    rng = random.Random(71103 + int(task[1:]))
    cases = []

    def add(*args):
        cases.append([list(args), _oracle(task, *args)])

    if task == "P001":
        for s in ("", "   ", "()", "( ) (( )) (( )( ))", "()()()",
                  "(((())))", "(()) () (()())", "( () ( () ) )"):
            add(s)

        def primitive(depth):
            if depth == 0:
                return "()"
            return "(" + "".join(primitive(depth - 1)
                                 for _ in range(rng.randrange(0, 4))) + ")"

        for _ in range(28):
            raw = "".join(primitive(rng.randrange(0, 4))
                          for _ in range(rng.randrange(1, 7)))
            spaced = " " * rng.randrange(4)
            for ch in raw:
                spaced += ch + " " * rng.randrange(4)
            add(spaced)

    elif task == "P003":
        for xs in ([], [0], [-1], [1, 2, 3], [1, 2, -4, 5],
                   [10, -10, -1, 200], [-1, 100], [5, -3, -2]):
            add(xs)
        for _ in range(42):
            add([rng.randrange(-20, 21) for _ in range(rng.randrange(0, 30))])

    elif task == "P021":
        for xs in ([1.0, 2.0, 3.0, 4.0, 5.0], [3.0, -1.0],
                   [-4.5, -2.0, -3.0], [10.0, 10.0, 15.0, 5.0],
                   [0.01, 0.02, 0.04]):
            add(xs)
        for _ in range(38):
            xs = [rng.randrange(-1000, 1001) / 4 for _ in range(rng.randrange(2, 15))]
            if min(xs) != max(xs):
                add(xs)

    elif task == "P044":
        for base in range(2, 10):
            for x in (0, 1, base - 1, base, base + 1, base ** 3 - 1,
                      base ** 5, 98765):
                add(x, base)
        for _ in range(30):
            add(rng.randrange(0, 10 ** 9), rng.randrange(2, 10))

    elif task == "P045":
        for a, h in ((5, 3), (0, 17), (12, 0), (1, 1), (2.5, 3.2)):
            add(a, h)
        for _ in range(30):
            add(rng.randrange(0, 1000) / 4, rng.randrange(0, 1000) / 5)

    elif task == "P049":
        for n, p in ((3, 5), (1101, 101), (0, 101), (3, 11),
                     (100, 101), (0, 1), (1, 1), (100000, 997)):
            add(n, p)
        for _ in range(38):
            add(rng.randrange(0, 6000), rng.randrange(1, 2000))

    elif task == "P051":
        for s in ("", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA",
                  "zbcd", "AEIOUaeiou", "Why? YOU and I!", "123 _.-\t\n"):
            add(s)
        alphabet = "abcdefghiJKLMNoPQRSTuvwxyzAEIOU 123!?\n"
        for _ in range(35):
            add("".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 90))))

    elif task == "P068":
        for arr in ([], [1], [2], [4, 2, 3], [5, 0, 3, 0, 4, 2],
                    [7, 9, 11], [8, 6, 4, 2, 0], [3, 2, 2, 4]):
            add(arr)
        add([2 * i + 1 for i in range(9999)] + [0])
        add([2 * i + 1 for i in range(10000)])
        for _ in range(35):
            add([rng.randrange(0, 51) for _ in range(rng.randrange(0, 70))])

    elif task == "P079":
        for x in (0, 1, 2, 3, 7, 15, 32, 64, 255, 256, 1023, 1024):
            add(x)
        for _ in range(40):
            add(rng.randrange(0, 2 ** 40))

    elif task == "P087":
        for matrix, x in (([], 1), ([[]], 1), ([[], [1], [1, 2, 3]], 3),
                          ([[1, 2, 1], [1, 1]], 1),
                          ([[1, 2, 3], [], [3, 3, 3]], 3),
                          ([[0] * 20], 0)):
            add(matrix, x)
        for _ in range(36):
            matrix = [[rng.randrange(-3, 5) for _ in range(rng.randrange(0, 15))]
                      for _ in range(rng.randrange(0, 12))]
            add(matrix, rng.randrange(-4, 6))

    elif task == "P091":
        for s in ("", "Hello world", "The sky is blue. The sun is shining. I love this weather",
                  "I like cake", "I like this. You do too. I agree",
                  "You ask? I answer? I continue", "No! I see! I hear",
                  "Iceland is cold. I think so", "  I agree  .  They agree",
                  "I am here. I am there. I am everywhere."):
            add(s)
        starts = ("I wonder", "I am ready", "They know", "We go", "It rains")
        for sep in (". ", "? ", "! "):
            for _ in range(12):
                s = sep.join(rng.choice(starts) for _ in range(rng.randrange(1, 9)))
                add(s)

    elif task == "P097":
        for a, b in ((148, 412), (19, 28), (2020, 1851), (14, -15),
                     (-19, -28), (0, 9), (-10, 3), (100, 101)):
            add(a, b)
        for _ in range(35):
            add(rng.randrange(-100000, 100001), rng.randrange(-100000, 100001))

    elif task == "P108":
        for arr in ([], [-1, 11, -11], [1, 1, 2], [0],
                    [-19, -91, -100, -999, 100], [10, -10, 0, 1],
                    [-123, -129, 999]):
            add(arr)
        for _ in range(38):
            add([rng.randrange(-100000, 100001)
                 for _ in range(rng.randrange(0, 30))])

    elif task == "P117":
        for s, n in (("", 2), ("Mary had a little lamb", 4),
                     ("Mary had a little lamb", 3), ("simple white space", 2),
                     ("Hello world", 4), ("Uncle sam", 3),
                     ("a I e oo", 0), ("  BBC  apple  SKY  ", 3)):
            add(s, n)
        words = ("Mary", "had", "a", "little", "lamb", "Uncle", "sam",
                 "world", "I", "rhythm", "AEIOU", "Sky", "book")
        for _ in range(38):
            s = "  ".join(rng.choice(words) for _ in range(rng.randrange(0, 13)))
            add(s, rng.randrange(0, 8))

    elif task == "P122":
        for arr, k in (([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
                       ([99, 100, -99, -100, 0], 5), ([1], 1),
                       ([1000, 200, 300, 4], 3), ([-1, -2, -3], 2)):
            add(arr, k)
        for _ in range(38):
            arr = [rng.randrange(-200, 201) for _ in range(rng.randrange(1, 101))]
            add(arr, rng.randrange(1, len(arr) + 1))

    elif task == "P129":
        add([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3)
        add([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1)
        add([[4, 3], [2, 1]], 10)
        add([[2, 4], [1, 3]], 250)
        for _ in range(38):
            n = rng.randrange(2, 7)
            values = list(range(1, n * n + 1))
            rng.shuffle(values)
            grid = [values[i * n:(i + 1) * n] for i in range(n)]
            add(grid, rng.randrange(1, 65))

    elif task == "P140":
        for s in ("", "Example", "Example 1", " Example 2", " Example   3",
                  " ", "  ", "   ", "    ", "a  b", "a   b", "   a    b  ",
                  "a\tb\n c"):
            add(s)
        alphabet = "abcXYZ012!? \t\n"
        for _ in range(38):
            add("".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 90))))

    elif task == "P142":
        for xs in ([], [1], [1, 2, 3], [-1, -5, 2, -1, -5],
                   [2] * 13, [-2] * 13, [0] * 20):
            add(xs)
        for _ in range(40):
            add([rng.randrange(-10, 11) for _ in range(rng.randrange(0, 45))])

    elif task == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter",
                   "Saturn", "Uranus", "Neptune")
        for a in planets:
            for b in planets:
                add(a, b)
        for a, b in (("earth", "Mars"), ("Pluto", "Earth"),
                     ("Venus", ""), ("", ""), ("Neptun", "Jupiter")):
            add(a, b)

    elif task == "P150":
        for n in (-7, -1, 0, 1, 2, 3, 4, 7, 9, 15, 25, 49,
                  97, 101, 121, 169, 9973, 10000):
            add(n, 34, 12)
        for _ in range(42):
            x, y = rng.randrange(-1000, 1001), rng.randrange(-1000, 1001)
            if x == y:
                y += 1
            add(rng.randrange(0, 20000), x, y)

    return cases


_WORKER = r'''
import json
import math
import numbers
import os
import resource
import sys

fd = int(sys.argv[1])
try:
    resource.setrlimit(resource.RLIMIT_CPU, (7, 7))
except Exception:
    pass

def integral(x, expected):
    return not isinstance(x, bool) and isinstance(x, numbers.Integral) and x == expected

def numeric(x, expected):
    return (not isinstance(x, bool) and isinstance(x, numbers.Real)
            and math.isfinite(x)
            and math.isclose(x, expected, rel_tol=1e-9, abs_tol=1e-9))

def matches(task, actual, expected):
    if task == "P003":
        return type(actual) is bool and actual == expected
    if task in ("P021", "P045"):
        if task == "P045":
            return numeric(actual, expected)
        return (type(actual) is list and len(actual) == len(expected)
                and all(numeric(a, b) for a, b in zip(actual, expected)))
    if task == "P087":
        return (type(actual) is list and len(actual) == len(expected)
                and all(type(a) is tuple and len(a) == 2
                        and integral(a[0], b[0]) and integral(a[1], b[1])
                        for a, b in zip(actual, expected)))
    if task == "P148":
        return type(actual) is tuple and list(actual) == expected
    if task in ("P001", "P117"):
        return type(actual) is list and actual == expected
    if task in ("P068", "P129"):
        return (type(actual) is list and len(actual) == len(expected)
                and all(integral(a, b) for a, b in zip(actual, expected)))
    if task in ("P044", "P051", "P079", "P140"):
        return type(actual) is str and actual == expected
    if task == "P150":
        return actual == expected and type(actual) is type(expected)
    return integral(actual, expected)

try:
    payload = json.load(sys.stdin)
    namespace = {"__name__": "__submission__"}
    exec(compile(payload["code"], "<submission>", "exec"), namespace)
    fn = namespace.get(payload["function"])
    if not callable(fn):
        raise ValueError("missing function")
    for args, expected in payload["cases"]:
        result = fn(*args)
        if not matches(payload["task"], result, expected):
            raise ValueError("wrong result")
    os.write(fd, b"PASS")
except BaseException:
    try:
        os.write(fd, b"FAIL")
    except BaseException:
        pass
'''


def verify(task_id: str, code: str) -> str:
    """Return PASS iff the submission passes the valid-input test suite."""
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        payload = json.dumps({"task": task_id, "function": FUNCTIONS[task_id],
                              "code": code, "cases": _cases(task_id)})
        read_fd, write_fd = os.pipe()
        process = None
        try:
            process = subprocess.Popen(
                [sys.executable, "-c", _WORKER, str(write_fd)],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, pass_fds=(write_fd,),
                start_new_session=True)
            os.close(write_fd)
            write_fd = -1
            try:
                process.communicate(payload.encode("utf-8"), timeout=8)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.communicate()
                return "FAIL"
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            ready, _, _ = select.select([read_fd], [], [], 0.05)
            return "PASS" if ready and os.read(read_fd, 32) == b"PASS" and process.returncode == 0 else "FAIL"
        finally:
            if process is not None and process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
            if write_fd >= 0:
                os.close(write_fd)
            os.close(read_fd)
    except BaseException:
        return "FAIL"
