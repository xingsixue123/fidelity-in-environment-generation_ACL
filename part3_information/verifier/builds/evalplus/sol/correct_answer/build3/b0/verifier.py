"""Hidden, deterministic function tests for the twenty supplied tasks."""

import json
import os
import random
import re
import signal
import subprocess
import sys
import tempfile


NAMES = {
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

PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")


def expected(task, *args):
    if task == "P001":
        groups, group, depth = [], "", 0
        for ch in args[0].replace(" ", ""):
            if ch == "(":
                depth += 1
            else:
                depth -= 1
            group += ch
            if depth == 0:
                groups.append(group)
                group = ""
        return groups
    if task == "P003":
        balance = 0
        for change in args[0]:
            balance += change
            if balance < 0:
                return True
        return False
    if task == "P021":
        lo, hi = min(args[0]), max(args[0])
        return [(x - lo) / (hi - lo) for x in args[0]]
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
        return "".join(ch for ch in args[0] if ch not in "aeiouAEIOU")
    if task == "P068":
        choices = [(v, i) for i, v in enumerate(args[0]) if v % 2 == 0]
        return list(min(choices)) if choices else []
    if task == "P079":
        return "db" + format(args[0], "b") + "db"
    if task == "P087":
        rows, x = args
        return [[i, j] for i, row in enumerate(rows) for j in range(len(row) - 1, -1, -1) if row[j] == x]
    if task == "P091":
        return sum(bool(re.match(r"^\s*I\s+\S", sentence)) for sentence in re.split(r"[.?!]", args[0]))
    if task == "P097":
        return (abs(args[0]) % 10) * (abs(args[1]) % 10)
    if task == "P108":
        def digit_sum(n):
            ds = [int(c) for c in str(abs(n))]
            return sum(ds) - 2 * ds[0] if n < 0 else sum(ds)
        return sum(digit_sum(n) > 0 for n in args[0])
    if task == "P117":
        s, n = args
        return [w for w in s.split() if sum(c.lower() not in "aeiou" for c in w) == n]
    if task == "P122":
        arr, k = args
        return sum(x for x in arr[:k] if abs(x) < 100)
    if task == "P129":
        grid, k = args
        n = len(grid)
        pos = {grid[r][c]: (r, c) for r in range(n) for c in range(n)}
        out = [1]
        for _ in range(k - 1):
            r, c = pos[out[-1]]
            out.append(min(grid[nr][nc] for nr, nc in ((r-1,c), (r+1,c), (r,c-1), (r,c+1)) if 0 <= nr < n and 0 <= nc < n))
        return out
    if task == "P140":
        return re.sub(r" +", lambda m: "-" if len(m.group()) > 2 else "_" * len(m.group()), args[0])
    if task == "P142":
        return sum(v*v if i % 3 == 0 else v*v*v if i % 4 == 0 else v for i, v in enumerate(args[0]))
    if task == "P148":
        a, b = args
        if a not in PLANETS or b not in PLANETS:
            return []
        i, j = sorted((PLANETS.index(a), PLANETS.index(b)))
        return list(PLANETS[i+1:j])
    if task == "P150":
        n, x, y = args
        prime = n >= 2 and all(n % d for d in range(2, __import__("math").isqrt(n) + 1))
        return x if prime else y
    raise ValueError(task)


def cases(task):
    rng = random.Random(int(task[1:]) * 1031 + 19)
    c = []
    if task == "P001":
        c = [[""], ["()"], ["( ) (( )) (( )( ))"], ["((()))()(()())"]]
        def group(depth):
            if depth == 0 or rng.randrange(4) == 0:
                return "()"
            return "(" + "".join(group(depth-1) for _ in range(rng.randint(1, 3))) + ")"
        for _ in range(35):
            s = "".join(group(3) for _ in range(rng.randint(1, 5)))
            c.append(["".join(ch + (" " * rng.randrange(3)) for ch in s)])
    elif task == "P003":
        c = [[[]], [[-1]], [[0, 0]], [[1, 2, -4, 5]], [[10, -10, -1, 100]]]
        c += [[[rng.randint(-25, 25) for _ in range(rng.randrange(1, 50))]] for _ in range(50)]
    elif task == "P021":
        c = [[[1.0, 2.0, 3.0, 4.0, 5.0]], [[-10.0, 0.0]], [[4.5, 4.0, 5.0, 4.25]]]
        for _ in range(35):
            xs = [rng.randint(-500, 500) / 8 for _ in range(rng.randint(2, 15))]
            if min(xs) != max(xs):
                c.append([xs])
    elif task == "P044":
        c = [[0, b] for b in range(2, 10)] + [[8, 3], [8, 2], [7, 2]]
        c += [[rng.randrange(1, 10**16), rng.randrange(2, 10)] for _ in range(50)]
    elif task == "P045":
        c = [[5, 3], [0, 9], [7, 0], [0.5, 0.25]]
        c += [[rng.randrange(0, 10000) / 8, rng.randrange(0, 10000) / 7] for _ in range(35)]
    elif task == "P049":
        c = [[3, 5], [1101, 101], [0, 101], [3, 11], [100, 101], [0, 1], [1000, 1]]
        c += [[rng.randrange(0, 2500), rng.randrange(1, 2000)] for _ in range(45)]
    elif task == "P051":
        c = [[s] for s in ["", "abcdef\nghijklm", "aaaaa", "aaBAA", "AEIOUaeiou", "xyz 123!?", "Café Ω", "A\tE\nI"]]
        alphabet = "aeiouAEIOUbcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ 0123!?\n"
        c += [["".join(rng.choices(alphabet, k=rng.randrange(0, 90)))] for _ in range(40)]
    elif task == "P068":
        c = [[[]], [[1, 3, 5]], [[4, 2, 3]], [[5, 0, 3, 0, 4, 2]], [[2, 2, 2]], [[1, 0]]]
        c += [[[rng.randrange(0, 1000) for _ in range(rng.randrange(0, 120))]] for _ in range(40)]
        c.append([[rng.randrange(0, 100000) for _ in range(10000)]])
    elif task == "P079":
        c = [[0], [1], [2], [15], [32], [1023], [1024]]
        c += [[rng.getrandbits(rng.randrange(1, 150))] for _ in range(45)]
    elif task == "P087":
        c = [[[], 1], [[[], [1], [1, 2, 3]], 3], [[[1, 1, 1], [], [1]], 1]]
        c += [[[ [rng.randint(-4, 4) for _ in range(rng.randrange(0, 12))] for _ in range(rng.randrange(0, 12))], rng.randint(-4, 4)] for _ in range(45)]
    elif task == "P091":
        c = [[s] for s in ["Hello world", "The sky is blue. The sun is shining. I love this weather", "I go. I stay! You leave? I return", "Ivy is here. I am here!", "I am!I will?I can.", "  I write. They read.  I draw"]]
        beginnings = ["I like", "I see", "I think", "You see", "It is", "Ivy likes", "We know"]
        for _ in range(40):
            s = "".join(rng.choice(["", " "]) + rng.choice(beginnings) + " things" + rng.choice(".?!") for _ in range(rng.randint(1, 12)))
            c.append([s])
    elif task == "P097":
        c = [[148, 412], [19, 28], [2020, 1851], [14, -15], [-19, -28], [0, -100]]
        c += [[rng.randint(-100000, 100000), rng.randint(-100000, 100000)] for _ in range(50)]
    elif task == "P108":
        c = [[[]], [[-1, 11, -11]], [[1, 1, 2]], [[0, -10, -19, -109, 99]], [[-123, -901, 100]]]
        c += [[[rng.randint(-1000000, 1000000) for _ in range(rng.randrange(0, 35))]] for _ in range(40)]
    elif task == "P117":
        c = [["", 2], ["Mary had a little lamb", 4], ["Mary had a little lamb", 3], ["simple white space", 2], ["Hello world", 4], ["Uncle sam", 3], ["a e I OU", 0]]
        words = ["Mary", "little", "lamb", "sky", "rhythm", "AEIOU", "book", "TEST", "Uncle", "a", "xyz", "world"]
        for _ in range(45):
            c.append([" ".join(rng.choices(words, k=rng.randrange(0, 18))), rng.randrange(0, 9)])
    elif task == "P122":
        c = [[[111, 21, 3, 4000, 5, 6, 7, 8, 9], 4], [[-100, -99, 0, 99, 100], 5], [[42], 1]]
        for _ in range(50):
            arr = [rng.randint(-500, 500) for _ in range(rng.randint(1, 50))]
            c.append([arr, rng.randint(1, len(arr))])
    elif task == "P129":
        c = [[[[1, 2], [3, 4]], 1], [[[1, 2], [3, 4]], 8], [[[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3]]
        for _ in range(35):
            n = rng.randint(2, 5)
            vals = list(range(1, n*n+1))
            rng.shuffle(vals)
            c.append([[vals[i*n:(i+1)*n] for i in range(n)], rng.randint(1, 35)])
    elif task == "P140":
        c = [[s] for s in ["", "Example", "Example 1", " Example 2", " Example   3", "a  b", "   ", "a    b   c  d e", "\t  x\n"]]
        c += [["".join(rng.choices("abcXYZ  \t\n", k=rng.randrange(0, 90)))] for _ in range(40)]
    elif task == "P142":
        c = [[[]], [[1, 2, 3]], [[-1, -5, 2, -1, -5]], [[2]*13], [[-2]*9]]
        c += [[[rng.randint(-20, 20) for _ in range(rng.randrange(0, 35))]] for _ in range(45)]
    elif task == "P148":
        c = [[a, b] for a in PLANETS for b in PLANETS]
        c += [["Pluto", "Earth"], ["Earth", "pluto"], ["earth", "Mars"], ["", "Neptune"]]
    elif task == "P150":
        c = [[n, 34, 12] for n in range(-5, 101)]
        c += [[rng.randrange(100, 100000), rng.randint(-100, 100), rng.randint(-100, 100)] for _ in range(40)]
    return [[args, expected(task, *args)] for args in c]


DRIVER = r'''
import contextlib, importlib.util, json, math, numbers, sys

task, function_name, source_path, cases_path, result_path = sys.argv[1:]
with open(cases_path, encoding="utf-8") as f:
    cases = json.load(f)

def exact(got, want):
    if type(want) is list:
        return type(got) is list and len(got) == len(want) and all(exact(x, y) for x, y in zip(got, want))
    if type(want) is int:
        return isinstance(got, numbers.Integral) and not isinstance(got, bool) and got == want
    return type(got) is type(want) and got == want

def compare(got, want):
    if task == "P021":
        return type(got) is list and len(got) == len(want) and all(
            isinstance(x, numbers.Real) and not isinstance(x, bool) and math.isfinite(x) and math.isclose(x, y, rel_tol=1e-9, abs_tol=1e-9)
            for x, y in zip(got, want))
    if task == "P045":
        return isinstance(got, numbers.Real) and not isinstance(got, bool) and math.isfinite(got) and math.isclose(got, want, rel_tol=1e-9, abs_tol=1e-9)
    if task == "P087":
        return type(got) is list and len(got) == len(want) and all(
            type(pair) is tuple and len(pair) == 2 and exact(pair[0], expected_pair[0]) and exact(pair[1], expected_pair[1])
            for pair, expected_pair in zip(got, want))
    if task == "P148":
        return type(got) is tuple and len(got) == len(want) and all(exact(x, y) for x, y in zip(got, want))
    return exact(got, want)

with open('/dev/null', 'w') as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
    spec = importlib.util.spec_from_file_location('submission', source_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fn = getattr(module, function_name)
    if not callable(fn):
        sys.exit(1)
    for args, want in cases:
        try:
            got = fn(*args)
            if not compare(got, want):
                sys.exit(1)
        except BaseException:
            sys.exit(1)
with open(result_path, 'w', encoding='ascii') as f:
    f.write('PASS')
'''


def verify(task_id: str, code: str) -> str:
    """Return PASS only when all tests complete correctly in a child process."""
    if task_id not in NAMES or not isinstance(code, str):
        return "FAIL"
    try:
        test_cases = cases(task_id)
        with tempfile.TemporaryDirectory(prefix="grader_") as directory:
            source = os.path.join(directory, "submission.py")
            driver = os.path.join(directory, "driver.py")
            data = os.path.join(directory, "cases.json")
            result = os.path.join(directory, "result.txt")
            with open(source, "w", encoding="utf-8") as f:
                f.write(code)
            with open(driver, "w", encoding="utf-8") as f:
                f.write(DRIVER)
            with open(data, "w", encoding="utf-8") as f:
                json.dump(test_cases, f)
            proc = subprocess.Popen(
                [sys.executable, "-I", "-B", driver, task_id, NAMES[task_id], source, data, result],
                cwd=directory, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, start_new_session=True,
            )
            try:
                status = proc.wait(timeout=7)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait(timeout=1)
                return "FAIL"
            if status != 0:
                return "FAIL"
            with open(result, encoding="ascii") as f:
                return "PASS" if f.read() == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"
