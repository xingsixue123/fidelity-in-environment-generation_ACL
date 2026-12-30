"""Fixed, subprocess-based verifier for the twenty supplied function tasks."""

import json
import math
import os
import random
import re
import resource
import signal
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


def _reference(task, *a):
    if task == "P001":
        out, depth, start = [], 0, 0
        s = a[0].replace(" ", "")
        for i, ch in enumerate(s):
            if ch == "(":
                if depth == 0:
                    start = i
                depth += 1
            else:
                depth -= 1
                if depth == 0:
                    out.append(s[start:i + 1])
        return out
    if task == "P003":
        balance = 0
        for v in a[0]:
            balance += v
            if balance < 0:
                return True
        return False
    if task == "P021":
        lo, hi = min(a[0]), max(a[0])
        return [(v - lo) / (hi - lo) for v in a[0]]
    if task == "P044":
        x, base = a
        if x == 0:
            return "0"
        digits = []
        while x:
            x, digit = divmod(x, base)
            digits.append(str(digit))
        return "".join(reversed(digits))
    if task == "P045":
        return a[0] * a[1] / 2
    if task == "P049":
        return pow(2, a[0], a[1])
    if task == "P051":
        return "".join(c for c in a[0] if c not in "aeiouAEIOU")
    if task == "P068":
        return min(([v, i] for i, v in enumerate(a[0]) if v % 2 == 0), default=[], key=lambda p: (p[0], p[1]))
    if task == "P079":
        return "db" + bin(a[0])[2:] + "db"
    if task == "P087":
        return [(i, j) for i, row in enumerate(a[0]) for j in range(len(row) - 1, -1, -1) if row[j] == a[1]]
    if task == "P091":
        return sum(s.strip().startswith("I ") for s in re.split(r"[.?!]", a[0]))
    if task == "P097":
        return (abs(a[0]) % 10) * (abs(a[1]) % 10)
    if task == "P108":
        total = 0
        for v in a[0]:
            ds = [int(c) for c in str(abs(v))]
            if v < 0:
                ds[0] = -ds[0]
            total += sum(ds) > 0
        return total
    if task == "P117":
        return [w for w in a[0].split(" ") if w and sum(c not in "aeiouAEIOU" for c in w) == a[1]]
    if task == "P122":
        return sum(v for v in a[0][:a[1]] if abs(v) < 100)
    if task == "P129":
        grid, k = a
        n = len(grid)
        positions = {grid[i][j]: (i, j) for i in range(n) for j in range(n)}
        value = 1
        result = [value]
        for _ in range(k - 1):
            i, j = positions[value]
            value = min(grid[r][c] for r, c in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)) if 0 <= r < n and 0 <= c < n)
            result.append(value)
        return result
    if task == "P140":
        return re.sub(r" +", lambda m: "-" if len(m.group()) >= 3 else "_" * len(m.group()), a[0])
    if task == "P142":
        return sum(v * v if i % 3 == 0 else v ** 3 if i % 4 == 0 else v for i, v in enumerate(a[0]))
    if task == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
        if a[0] not in planets or a[1] not in planets:
            return ()
        x, y = sorted((planets.index(a[0]), planets.index(a[1])))
        return planets[x + 1:y]
    if task == "P150":
        n, x, y = a
        if n < 2:
            return y
        for d in range(2, math.isqrt(n) + 1):
            if n % d == 0:
                return y
        return x
    raise ValueError(task)


def _cases():
    rng = random.Random(4271905)
    cases = {task: [] for task in NAMES}

    def add(task, *args):
        cases[task].append(args)

    for s in ("", "()", "( ) (( )) (( )( ))", "((()))()", "((()())(())) (())", "(" * 18 + ")" * 18):
        add("P001", s)
    for _ in range(15):
        groups = []
        for _ in range(rng.randint(1, 8)):
            group = "()"
            for _ in range(rng.randint(0, 13)):
                group = "(" + group + ")" if rng.randrange(2) else group + "()"
            groups.append(group)
        s = " ".join(groups)
        add("P001", "".join((" " if rng.randrange(4) == 0 else "") + c for c in s))

    for arr in ([], [0], [1, 2, -4, 5], [1, 2, -3], [-1], [10**9, -10**9, -1], [10**9, -10**9], [5, -2, -3]):
        add("P003", arr)
    for _ in range(16):
        add("P003", [rng.randint(-10**9, 10**9) for _ in range(rng.randint(1, 70))])

    for arr in ([1., 2., 3., 4., 5.], [-5., 0., 5.], [2., 2., 10., 2.], [0.1, 0.2], [10**9, -10**9]):
        add("P021", arr)
    for _ in range(16):
        arr = [rng.randint(-10000, 10000) / 13 for _ in range(rng.randint(2, 40))]
        if min(arr) != max(arr):
            add("P021", arr)

    for base in range(2, 10):
        for x in (0, 1, base - 1, base, base**4 + base**2 + 1, 10**9 + 7):
            add("P044", x, base)
    for _ in range(10):
        add("P044", rng.randint(0, 10**9), rng.randint(2, 9))

    for pair in ((5, 3), (0, 4), (4, 0), (1, 1), (2.5, 3.2), (0.1, 0.3), (10**9, 10**9), (0.0001, 17.3)):
        add("P045", *pair)
    for _ in range(12):
        add("P045", rng.randint(0, 100000) / 10, rng.randint(0, 100000) / 7)

    for n, p in ((0, 1), (1, 1), (1050000, 1), (0, 2), (1, 2), (3, 5), (1101, 101), (100, 101), (100, 64), (1050000, 1048576), (1000003, 1000000), (1000000, 999983)):
        add("P049", n, p)
    for _ in range(15):
        add("P049", rng.randint(0, 3000), rng.randint(1, 10000))

    for s in ("", "abcdef\nghijklm", "aaaaa", "aaBAA", "ybcd", "YyAEIOU", "áéíóú аеиоу", "a\tb\nc\rd", "\t\n\r", "The quick brown fox jumps over the lazy dog"):
        add("P051", s)
    for _ in range(15):
        add("P051", "".join(rng.choice("aeiouAEIOUybcd XYZ\t\n\r") for _ in range(rng.randint(0, 150))))

    for arr in ([], [1], [2], [4, 2, 3], [5, 0, 3, 0, 4, 2], [1, 3, 5], [8, 6, 4, 2], [10**9, 0, 0]):
        add("P068", arr)
    for _ in range(18):
        add("P068", [rng.randint(0, 10**9) for _ in range(rng.randint(1, 70))])

    for n in (0, 1, 2, 3, 15, 16, 32, 1023, 1024, 10**9, 10**31 + 123456789):
        add("P079", n)
    for _ in range(12):
        add("P079", rng.randrange(0, 10**31))

    for grid, x in (([], 1), ([[]], 1), ([[], [1], [1, 2, 3]], 3), ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1), ([[0, 0], [], [0]], 0)):
        add("P087", grid, x)
    for _ in range(18):
        add("P087", [[rng.randint(-3, 3) for _ in range(rng.randint(0, 14))] for _ in range(rng.randint(0, 8))], rng.randint(-3, 3))

    for s in ("", "I", "i am here", " I am here", "Hi.I am here", "I am here", "I go!I return? I sleep.", "Hello world", "I am. i am. I will.", "! I see!!I leave?", " I ", "I? I go"):
        add("P091", s)
    for _ in range(16):
        sentences = [rng.choice(("I like tea", "You like tea", "i like tea", "I", "Another day", " I walk")) for _ in range(rng.randint(1, 25))]
        add("P091", "".join(s + rng.choice(('.', '?', '!')) for s in sentences))

    for pair in ((148, 412), (19, 28), (2020, 1851), (14, -15), (-13, 4), (-19, -28), (-1, 9), (0, -13), (-10**10 - 7, 10**10 + 8)):
        add("P097", *pair)
    for _ in range(24):
        add("P097", rng.randint(-10**10, 10**10), rng.randint(-10**10, 10**10))

    huge = 10**84 + 234567890123456789
    for arr in ([], [0], [-1, 11, -11], [1, 1, 2], [-123], [-12], [-19], [-10], [-99, -101], [huge, -huge], [10**85 - 1]):
        add("P108", arr)
    for _ in range(18):
        add("P108", [rng.randint(-10**20, 10**20) for _ in range(rng.randint(0, 70))])

    for s, n in (("", 0), ("a", 0), ("y", 1), ("Mary had a little lamb", 4), ("Mary had a little lamb", 3), ("simple white space", 2), ("Hello world", 4), ("Uncle sam", 3), ("AEIOU bcdf Yy", 0), ("a   I oo", 0)):
        add("P117", s, n)
    for _ in range(18):
        words = ["".join(rng.choice("abcdeiouyXYZMN") for _ in range(rng.randint(1, 12))) for _ in range(rng.randint(1, 35))]
        add("P117", " ".join(words), rng.randint(0, 10))

    for arr, k in (([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), ([-45], 1), ([-99, -100, 99, 100, 0], 5), ([-10, -9, -1, 0, 1, 10], 3), ([100, 1], 1), ([1, 100], 2)):
        add("P122", arr, k)
    for _ in range(22):
        arr = [rng.randint(-200, 200) for _ in range(rng.randint(1, 70))]
        add("P122", arr, rng.randint(1, len(arr)))

    for grid, k in (([[1, 2], [3, 4]], 1), ([[1, 2], [3, 4]], 25), ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1), ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3)):
        add("P129", grid, k)
    for _ in range(16):
        n = rng.randint(2, 5)
        values = list(range(1, n*n + 1))
        rng.shuffle(values)
        add("P129", [values[i*n:(i + 1)*n] for i in range(n)], rng.randint(1, 25))

    for s in ("", "Example", "Example 1", " Example 2", " Example   3", " ", "  ", "   ", "    ", "a  b   c    d", "a\tb\nc", "汉 字  汉   字", "  a  "):
        add("P140", s)
    for _ in range(16):
        add("P140", "".join(rng.choice("abcXYZ汉字 \t\n") for _ in range(rng.randint(0, 150))))

    for arr in ([], [1, 2, 3], [-1, -5, 2, -1, -5], [0], [2, 2, 2, 2, 2], [3*10**9] * 13, [-3*10**9] * 13, [1] * 70):
        add("P142", arr)
    for _ in range(18):
        add("P142", [rng.randint(-3*10**9, 3*10**9) for _ in range(rng.randint(0, 70))])

    planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
    for x in planets:
        for y in planets:
            add("P148", x, y)
    for x, y in (("Pluto", "Earth"), ("Earth", ""), ("", ""), ("Mercur", "Venus"), ("Neptune", "Pluto")):
        add("P148", x, y)

    for n in (-101, -17, -2, -1, 0, 1, 2, 3, 4, 5, 7, 9, 15, 97, 121, 997, 7919, 7920, 7921):
        add("P150", n, 34, 12)
    for _ in range(20):
        add("P150", rng.randint(-101, 7921), rng.randint(-10**9, 10**9), rng.randint(-10**9, 10**9))
    return cases


CASES = _cases()


_CHILD = r'''
import contextlib, json, math, os, signal, sys

def timed_out(signum, frame):
    raise TimeoutError("per-input limit")

def pack(value):
    if type(value).__module__.startswith("numpy") and type(value).__name__ != "ndarray" and hasattr(value, "item"):
        return pack(value.item())
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("nonfinite")
        return value
    if isinstance(value, list):
        return {"list": [pack(v) for v in value]}
    if isinstance(value, tuple):
        return {"tuple": [pack(v) for v in value]}
    raise TypeError("unsupported output")

try:
    payload = json.load(sys.stdin)
    signal.signal(signal.SIGALRM, timed_out)
    namespace = {"__name__": "__submission__", "__file__": "submission.py"}
    with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        signal.setitimer(signal.ITIMER_REAL, 4.0)
        exec(compile(payload["code"], "submission.py", "exec"), namespace)
        signal.setitimer(signal.ITIMER_REAL, 0)
        fn = namespace[payload["name"]]
        if not callable(fn):
            raise TypeError("missing callable")
        answers = []
        for args in payload["cases"]:
            signal.setitimer(signal.ITIMER_REAL, 4.0)
            result = fn(*args)
            signal.setitimer(signal.ITIMER_REAL, 0)
            answers.append(pack(result))
    print(json.dumps({"ok": True, "answers": answers}, allow_nan=False))
except BaseException:
    print(json.dumps({"ok": False}))
'''


def _unpack(value):
    if isinstance(value, dict):
        if list(value) == ["list"] and isinstance(value["list"], list):
            return [_unpack(v) for v in value["list"]]
        if list(value) == ["tuple"] and isinstance(value["tuple"], list):
            return tuple(_unpack(v) for v in value["tuple"])
        raise ValueError("invalid result")
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    raise ValueError("invalid result")


def _same(task, actual, expected):
    if task == "P021":
        return (isinstance(actual, list) and len(actual) == len(expected)
                and all(isinstance(x, (int, float)) and not isinstance(x, bool)
                        and math.isfinite(x) and abs(x - y) <= 1e-6
                        for x, y in zip(actual, expected)))
    if task == "P045":
        return (isinstance(actual, (int, float)) and not isinstance(actual, bool)
                and math.isfinite(actual) and abs(actual - expected) <= 1e-6)
    if task in ("P087", "P129", "P117", "P068", "P001"):
        if not isinstance(actual, list):
            return False
    if task == "P148" and not isinstance(actual, tuple):
        return False
    try:
        return actual == expected
    except Exception:
        return False


def _limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    resource.setrlimit(resource.RLIMIT_CPU, (29, 29))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2, 1024**2))


def verify(task_id: str, code: str) -> str:
    """Return PASS if code passes the task's fixed input set; FAIL otherwise."""
    try:
        if task_id not in NAMES or not isinstance(code, str):
            return "FAIL"
        cases = CASES[task_id]
        expected = [_reference(task_id, *args) for args in cases]
        payload = json.dumps({"code": code, "name": NAMES[task_id], "cases": cases})
        with tempfile.TemporaryDirectory(prefix="function_grader_") as tempdir:
            output_path = os.path.join(tempdir, "result.json")
            with open(output_path, "w+") as output:
                process = subprocess.Popen(
                    [sys.executable, "-I", "-c", _CHILD], stdin=subprocess.PIPE,
                    stdout=output, stderr=subprocess.DEVNULL,
                    cwd=tempdir, env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                                        "HOME": tempdir, "PYTHONNOUSERSITE": "1",
                                        "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"},
                    preexec_fn=_limits, start_new_session=True, text=True,
                )
                try:
                    process.communicate(payload, timeout=29.5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.communicate(timeout=1)
                    return "FAIL"
                if process.returncode != 0:
                    return "FAIL"
                output.seek(0)
                result_text = output.read(1024**2 + 1)
        if len(result_text) > 1024**2:
            return "FAIL"
        report = json.loads(result_text)
        if not isinstance(report, dict) or report.get("ok") is not True:
            return "FAIL"
        answers = report.get("answers")
        if not isinstance(answers, list) or len(answers) != len(expected):
            return "FAIL"
        return "PASS" if all(_same(task_id, _unpack(a), e) for a, e in zip(answers, expected)) else "FAIL"
    except BaseException:
        return "FAIL"
