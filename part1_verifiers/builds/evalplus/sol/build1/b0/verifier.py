"""Isolated, deterministic verifier for the supplied function tasks."""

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
        s = args[0].replace(" ", "")
        result, depth, start = [], 0, 0
        for i, c in enumerate(s):
            if c == "(":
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
        for n in args[0]:
            balance += n
            if balance < 0:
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
        evens = [(v, i) for i, v in enumerate(args[0]) if v % 2 == 0]
        return list(min(evens)) if evens else []
    if task == "P079":
        return "db" + bin(args[0])[2:] + "db"
    if task == "P087":
        grid, x = args
        return [[r, c] for r, row in enumerate(grid)
                for c in range(len(row) - 1, -1, -1) if row[c] == x]
    if task == "P091":
        return sum(bool(re.match(r"\s*I(?:\s|$)", sentence))
                   for sentence in re.split(r"[.?!]", args[0]))
    if task == "P097":
        return (abs(args[0]) % 10) * (abs(args[1]) % 10)
    if task == "P108":
        def signed_sum(n):
            digits = [int(c) for c in str(abs(n))]
            return (sum(digits[1:]) - digits[0]) if n < 0 else sum(digits)
        return sum(signed_sum(n) > 0 for n in args[0])
    if task == "P117":
        s, n = args
        return [word for word in s.split()
                if sum(c.lower() not in "aeiou" for c in word) == n]
    if task == "P122":
        a, k = args
        return sum(v for v in a[:k] if abs(v) < 100)
    if task == "P129":
        grid, k = args
        n = len(grid)
        r, c = next((r, c) for r in range(n) for c in range(n) if grid[r][c] == 1)
        result = [1]
        for _ in range(k - 1):
            r, c = min(((rr, cc) for rr, cc in
                        ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1))
                        if 0 <= rr < n and 0 <= cc < n),
                       key=lambda pos: grid[pos[0]][pos[1]])
            result.append(grid[r][c])
        return result
    if task == "P140":
        return re.sub(r" +", lambda m: "-" if len(m.group()) > 2
                      else "_" * len(m.group()), args[0])
    if task == "P142":
        return sum(v * v if i % 3 == 0 else v ** 3 if i % 4 == 0 else v
                   for i, v in enumerate(args[0]))
    if task == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter",
                   "Saturn", "Uranus", "Neptune")
        a, b = args
        if a not in planets or b not in planets:
            return []
        i, j = planets.index(a), planets.index(b)
        return list(planets[min(i, j) + 1:max(i, j)])
    if task == "P150":
        n, x, y = args
        return x if n >= 2 and all(n % d for d in range(2, math.isqrt(n) + 1)) else y
    raise ValueError(task)


def _cases(task):
    rng = random.Random(14091 + int(task[1:]))
    cases = []
    def add(*args):
        cases.append([list(args), _oracle(task, *args)])

    if task == "P001":
        for s in ("", "()", "( ) (( )) (( )( ))", "((()))()(()())", " () () "):
            add(s)
        for _ in range(40):
            groups = []
            for _ in range(rng.randrange(1, 9)):
                depth, out = 0, ""
                for _ in range(rng.randrange(1, 16)):
                    if depth == 0 or rng.randrange(2):
                        out += "("; depth += 1
                    else:
                        out += ")"; depth -= 1
                out += ")" * depth
                groups.append(out)
            s = " ".join(groups)
            add("".join(c + (" " * rng.randrange(3)) for c in s))
    elif task == "P003":
        for a in ([], [0], [-1], [1, 2, -4, 5], [1, -1], [10, -10, -1], [1, 2, 3]): add(a)
        for _ in range(65): add([rng.randint(-20, 20) for _ in range(rng.randrange(0, 40))])
    elif task == "P021":
        for a in ([1., 2., 3., 4., 5.], [5., 1.], [-5., 0., 5.], [2., 2., 1., 2.], [0.1, 0.4, 0.3]): add(a)
        for _ in range(55):
            a = [rng.randint(-1000, 1000) / 10 for _ in range(rng.randrange(2, 18))]
            if min(a) != max(a): add(a)
    elif task == "P044":
        for x, b in ((0, 2), (8, 3), (8, 2), (7, 2), (81, 9), (100000, 7), (1, 8)): add(x, b)
        for _ in range(60): add(rng.randrange(0, 10**10), rng.randrange(2, 10))
    elif task == "P045":
        for a, h in ((5, 3), (0, 5), (2, 7), (0.5, 3.25), (100000, 30000)): add(a, h)
        for _ in range(45): add(rng.randrange(0, 10000) / 4, rng.randrange(0, 10000) / 4)
    elif task == "P049":
        for n, p in ((3, 5), (1101, 101), (0, 101), (3, 11), (100, 101), (0, 1), (10**7, 97), (123456789, 2)): add(n, p)
        for _ in range(55): add(rng.randrange(0, 100000), rng.randrange(1, 10000))
    elif task == "P051":
        for s in ("", "abcdef\nghijklm", "aaBAA", "AEIOUaeiou", "Why?", "a A e E\tO\nU", "café"):
            add(s)
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ 123!?\n\t"
        for _ in range(50): add("".join(rng.choices(alphabet, k=rng.randrange(0, 100))))
    elif task == "P068":
        for a in ([], [4, 2, 3], [1, 3, 5], [5, 0, 3, 0, 4, 2], [2, 2, 2], [11]): add(a)
        for _ in range(60): add([rng.randrange(0, 1000) for _ in range(rng.randrange(0, 60))])
    elif task == "P079":
        for n in (0, 1, 2, 15, 32, 255, 1024, 2**63 - 1): add(n)
        for _ in range(55): add(rng.randrange(0, 10**15))
    elif task == "P087":
        for a, x in (([], 1), ([[], [1], [1, 2, 3]], 3), ([[1, 2, 1], [1], [], [2, 1]], 1), ([[]], 0)): add(a, x)
        for _ in range(60):
            a = [[rng.randrange(-3, 5) for _ in range(rng.randrange(0, 12))]
                 for _ in range(rng.randrange(0, 12))]
            add(a, rng.randrange(-3, 5))
    elif task == "P091":
        for s in ("", "Hello world", "The sky is blue. The sun is shining. I love this weather",
                  "I am here. You are there. I agree!", "I", "I? I! I.", " It is nice. I too", "I I I", "Hi. Is this? I yes!"):
            add(s)
        words = ("I", "You", "we", "hello", "the", "this", "I", "am", "okay")
        for _ in range(50):
            sentences = [" ".join(rng.choices(words, k=rng.randrange(1, 8)))
                         for _ in range(rng.randrange(1, 9))]
            add(" ".join(s + rng.choice(".?!") for s in sentences))
    elif task == "P097":
        for a, b in ((148, 412), (19, 28), (2020, 1851), (14, -15), (-19, -28), (0, 7)): add(a, b)
        for _ in range(55): add(rng.randrange(-10**8, 10**8), rng.randrange(-10**8, 10**8))
    elif task == "P108":
        for a in ([], [-1, 11, -11], [1, 1, 2], [0], [-123], [-19], [-900], [-101, 100, 0]): add(a)
        for _ in range(65): add([rng.randrange(-10**8, 10**8) for _ in range(rng.randrange(0, 40))])
    elif task == "P117":
        for s, n in (("Mary had a little lamb", 4), ("Mary had a little lamb", 3),
                     ("simple white space", 2), ("Hello world", 4), ("Uncle sam", 3),
                     ("", 2), ("a e I oo", 0), ("by why sky", 2)):
            add(s, n)
        words = ("Mary", "little", "world", "Uncle", "sam", "a", "AEIOU", "by", "why", "space")
        for _ in range(55):
            s = (" " * rng.randrange(0, 3)).join(rng.choices(words, k=rng.randrange(0, 15)))
            add(s, rng.randrange(0, 8))
    elif task == "P122":
        for a, k in (([111, 21, 3, 4000, 5], 4), ([100], 1), ([-99, -100, 0, 99, 100], 5), ([1, 2, 3], 1)):
            add(a, k)
        for _ in range(55):
            a = [rng.randrange(-10000, 10001) for _ in range(rng.randrange(1, 80))]
            add(a, rng.randrange(1, len(a) + 1))
    elif task == "P129":
        add([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3)
        add([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1)
        add([[4, 3], [2, 1]], 12)
        for _ in range(60):
            n = rng.randrange(2, 7)
            values = list(range(1, n*n + 1)); rng.shuffle(values)
            grid = [values[i*n:(i+1)*n] for i in range(n)]
            add(grid, rng.randrange(1, 22))
    elif task == "P140":
        for s in ("", "Example", "Example 1", " Example 2", " Example   3", "  a  b   c    d  ", "   ", "a b  c"):
            add(s)
        chunks = ("a", "B", "xyz", "1", " ", "  ", "   ", "     ")
        for _ in range(60): add("".join(rng.choices(chunks, k=rng.randrange(0, 20))))
    elif task == "P142":
        for a in ([], [1, 2, 3], [-1, -5, 2, -1, -5], [2] * 13, [-2] * 13, [0, 1, 2, 3, 4]): add(a)
        for _ in range(60): add([rng.randrange(-20, 21) for _ in range(rng.randrange(0, 40))])
    elif task == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
        for a in planets:
            for b in planets: add(a, b)
        for a, b in (("Earth", "Pluto"), ("Pluto", "Venus"), ("earth", "Mars"), ("", "")):
            add(a, b)
    elif task == "P150":
        for n in (-5, -1, 0, 1, 2, 3, 4, 7, 15, 97, 121, 7919, 10007, 10009):
            add(n, "prime", "other")
        for _ in range(55): add(rng.randrange(0, 100000), rng.randrange(-100, 100), rng.randrange(-100, 100))
    return cases


_RUNNER = r'''
import copy, json, math, os, sys
payload = json.load(sys.stdin)
task, name, source, cases = payload
try:
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (7, 8))
    resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024, 1024 * 1024 * 1024))
except Exception:
    pass

def same(got, expected):
    if task in ("P045",):
        return (isinstance(got, (int, float)) and not isinstance(got, bool)
                and math.isclose(got, expected, rel_tol=1e-9, abs_tol=1e-9))
    if task == "P021":
        return (isinstance(got, list) and len(got) == len(expected)
                and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                        and math.isclose(v, e, rel_tol=1e-8, abs_tol=1e-9)
                        for v, e in zip(got, expected)))
    if task == "P087":
        return (isinstance(got, list) and len(got) == len(expected)
                and all(isinstance(v, tuple) and len(v) == 2
                        and all(type(z) is int for z in v) and list(v) == e
                        for v, e in zip(got, expected)))
    if task == "P148":
        return isinstance(got, tuple) and list(got) == expected
    if task in ("P001", "P068", "P117", "P129"):
        return isinstance(got, list) and got == expected
    if task == "P003":
        return type(got) is bool and got == expected
    if task in ("P044", "P051", "P079", "P140"):
        return type(got) is str and got == expected
    if task == "P150":
        return type(got) is type(expected) and got == expected
    return type(got) is int and got == expected

try:
    with open(os.devnull, "w") as null:
        old_out, old_err = sys.stdout, sys.stderr
        saved_out, saved_err = os.dup(1), os.dup(2)
        os.dup2(null.fileno(), 1)
        os.dup2(null.fileno(), 2)
        sys.stdout = sys.stderr = null
        try:
            namespace = {"__name__": "__submission__"}
            exec(compile(source, "<submission>", "exec"), namespace)
            fn = namespace[name]
            if not callable(fn): raise TypeError("missing function")
            for args, expected in cases:
                got = fn(*copy.deepcopy(args))
                if not same(got, expected): raise AssertionError("wrong answer")
        finally:
            sys.stdout, sys.stderr = old_out, old_err
            os.dup2(saved_out, 1)
            os.dup2(saved_err, 2)
            os.close(saved_out)
            os.close(saved_err)
except BaseException:
    sys.exit(1)
sys.stdout.write("PASS\n")
'''


def verify(task_id: str, code: str) -> str:
    """Return PASS only after every isolated test succeeds; never raise."""
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        payload = json.dumps([task_id, FUNCTIONS[task_id], code, _cases(task_id)])
        proc = subprocess.Popen(
            [sys.executable, "-I", "-c", _RUNNER],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, start_new_session=True,
        )
        try:
            stdout, _ = proc.communicate(payload, timeout=9)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                proc.kill()
            if proc.stdout:
                proc.stdout.close()
            if proc.stdin:
                proc.stdin.close()
            return "FAIL"
        return "PASS" if proc.returncode == 0 and stdout == "PASS\n" else "FAIL"
    except BaseException:
        return "FAIL"
