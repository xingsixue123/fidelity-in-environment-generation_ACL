"""Subprocess grader for the twenty function-level tasks in this batch."""

import contextlib
import json
import math
import os
import random
import signal
import subprocess
import sys


FUNCTIONS = {
    "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
    "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
    "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
    "P121": "solution", "P125": "split_words", "P131": "digits",
    "P132": "is_nested", "P160": "do_algebra",
}


def _cases(task_id):
    rng = random.Random(7919 + int(task_id[1:]))
    cases = []

    def add(args, answer):
        cases.append([args, answer])

    if task_id == "P015":
        for n in [0, 1, 2, 5, 9, 10, 11, 99, 100, 125]:
            add([n], " ".join(map(str, range(n + 1))))
    elif task_id == "P019":
        names = "zero one two three four five six seven eight nine".split()
        samples = [[0], [9], [3, 1, 5], list(range(10)), [9, 9, 1, 0, 1], [5] * 8]
        samples += [[rng.randrange(10) for _ in range(rng.randrange(1, 22))] for _ in range(25)]
        for a in samples:
            add([" ".join(names[x] for x in a)], " ".join(names[x] for x in sorted(a)))
    elif task_id == "P028":
        samples = [[], [""], ["a"], ["a", "b", "c"], ["", "ab", "", "cd"],
                   ["hello", " ", "world"], ["α", "β", "🙂"]]
        samples += [[rng.choice(["", "x", "abc", " ", "Q!"]) for _ in range(rng.randrange(15))] for _ in range(25)]
        for a in samples:
            add([a], "".join(a))
    elif task_id == "P035":
        samples = [[0], [-1], [1, 2, 3], [5, 3, -5, 2, 9, 123, -10],
                   [-4, -8, -2], [7, 7, 7], [1.5, -2.25, 1.75]]
        samples += [[rng.randrange(-1000, 1000) for _ in range(rng.randrange(1, 20))] for _ in range(30)]
        for a in samples:
            add([a], max(a))
    elif task_id == "P043":
        samples = [[], [0], [0, 0], [1], [1, -1], [1, 2, 3],
                   [2, 4, -5, 3, 5, 7], [-9, -1, -2], [1, 1, 1, -2]]
        samples += [[rng.randrange(-15, 16) for _ in range(rng.randrange(0, 18))] for _ in range(55)]
        for a in samples:
            add([a], any(a[i] + a[j] == 0 for i in range(len(a)) for j in range(i + 1, len(a))))
    elif task_id == "P047":
        samples = [[1], [3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20],
                   [-4, -2], [-3, -1, -2], [2, 2, 2, 2], [1, 2],
                   [0.5, 1.5, -1.5], [-1.25, 2.75]]
        samples += [[rng.randrange(-100, 101) for _ in range(rng.randrange(1, 16))] for _ in range(45)]
        for a in samples:
            b = sorted(a)
            n = len(b)
            add([a], b[n // 2] if n % 2 else (b[n // 2 - 1] + b[n // 2]) / 2)
    elif task_id == "P053":
        samples = [(2, 3), (5, 7), (0, 0), (-1, 1), (-100, -50), (10**12, -10**12 + 1)]
        samples += [(rng.randrange(-10**6, 10**6), rng.randrange(-10**6, 10**6)) for _ in range(40)]
        for x, y in samples:
            add([x, y], x + y)
    elif task_id == "P055":
        for n in [0, 1, 2, 3, 4, 5, 8, 10, 20, 30, 40, 50, 70]:
            a, b = 0, 1
            for _ in range(n):
                a, b = b, a + b
            add([n], a)
    elif task_id == "P064":
        words = ["a", "E", "y", "Y", "boy", "BOY", "rhythm", "sky", "yellow",
                 "abcde", "ACEDY", "AaEeIiOoUu", "myth", "Yay", "why"]
        words += ["".join(rng.choice("aeiouybcdfgAEIOUY") for _ in range(rng.randrange(1, 15))) for _ in range(45)]
        for s in words:
            add([s], sum(c.lower() in "aeiou" for c in s) + (bool(s) and s[-1].lower() == "y"))
    elif task_id == "P075":
        for a in range(1, 100):
            x, factors, d = a, 0, 2
            while d * d <= x:
                while x % d == 0:
                    x //= d
                    factors += 1
                d += 1
            if x > 1:
                factors += 1
            add([a], factors == 3)
    elif task_id == "P077":
        cubes = {x**3 for x in range(-220, 221)}
        values = set(range(-15, 16))
        for x in [-200, -101, -40, -12, -3, -1, 0, 1, 2, 9, 17, 64, 200]:
            values.update([x**3 - 1, x**3, x**3 + 1])
        values.update(rng.randrange(-100000, 100000) for _ in range(50))
        for a in sorted(values):
            add([a], a in cubes)
    elif task_id == "P095":
        samples = [{}, {"a": 1}, {"A": 2}, {"a": 1, "b": 2},
                   {"a": 1, "A": 2}, {"Name": 1, "Age": 2},
                   {"STATE": "NC", "ZIP": 123}, {"a": 1, 8: 2},
                   {"abc123": 1}, {"ABC123": 1}, {"123": 1},
                   {"é": 1, "ñ": 2}, {"É": 1, "Ñ": 2}]
        for a in samples:
            add([list(a.items())], bool(a) and all(isinstance(k, str) for k in a) and
                (all(k.islower() for k in a) or all(k.isupper() for k in a)))
    elif task_id == "P107":
        nums = [1, 2, 3, 8, 9, 10, 11, 12, 20, 21, 22, 99, 100, 101, 111, 121, 200, 999, 1000]
        nums += [rng.randrange(1, 1001) for _ in range(26)]
        for n in nums:
            pals = [k for k in range(1, n + 1) if str(k) == str(k)[::-1]]
            add([n], [sum(k % 2 == 0 for k in pals), sum(k % 2 == 1 for k in pals)])
    elif task_id == "P111":
        samples = ["", "a", "a b c", "a b b a", "a b c a b", "b b b b a",
                   "z y x z y", "c c c a a b b"]
        samples += [" ".join(rng.choice("abcdef") for _ in range(rng.randrange(1, 35))) for _ in range(35)]
        for s in samples:
            a = s.split()
            counts = {c: a.count(c) for c in set(a)}
            m = max(counts.values(), default=0)
            add([s], {c: v for c, v in counts.items() if v == m})
    elif task_id == "P116":
        samples = [[], [0], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4],
                   [7, 3, 5, 6, 1, 2, 4, 8], [15, 7, 3, 1, 0],
                   [5, 5, 3, 3, 1], [-2, -3, -4, -5, -6], [-1], [-4, -2, -8]]
        samples += [[rng.randrange(0, 1025) for _ in range(rng.randrange(0, 16))] for _ in range(40)]
        for a in samples:
            expected = sorted(a) if a and all(x < 0 for x in a) else sorted(a, key=lambda x: (x.bit_count(), x))
            add([a], expected)
    elif task_id == "P121":
        samples = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321],
                   [1], [2], [-3, 0, -5, 0, 7], [0, 1, 0, 3]]
        samples += [[rng.randrange(-25, 26) for _ in range(rng.randrange(1, 20))] for _ in range(35)]
        for a in samples:
            add([a], sum(x for i, x in enumerate(a) if i % 2 == 0 and x % 2 != 0))
    elif task_id == "P125":
        samples = ["", "Hello world!", "Hello,world!", "abcdef", "bdf", "aBzY",
                   "one,two,three", "one two,three", "a\tb", "a\nb", " a  b ",
                   "a,,b", ",a,", "123!", "XYZ", "a,b c"]
        samples += ["".join(rng.choice("abcdeXYZ,!  ") for _ in range(rng.randrange(1, 18))) for _ in range(45)]
        for s in samples:
            if any(c.isspace() for c in s):
                expected = s.split()
            elif "," in s:
                expected = s.split(",")
            else:
                expected = sum(c in "bdfhjlnprtvxz" for c in s)
            add([s], expected)
    elif task_id == "P131":
        nums = [1, 2, 4, 8, 10, 11, 101, 235, 2468, 13579, 90705, 22222]
        nums += [rng.randrange(1, 10**10) for _ in range(60)]
        for n in nums:
            odd = [int(c) for c in str(n) if int(c) % 2]
            add([n], math.prod(odd) if odd else 0)
    elif task_id == "P132":
        samples = ["", "[]", "[][]", "[[]]", "[[][]]", "[[]][[",
                   "[]]]]]]][[[[[]", "[[", "]]", "[[[]", "[[]", "[]]", "[[[]]]"]
        samples += ["".join(rng.choice("[]") for _ in range(rng.randrange(0, 25))) for _ in range(85)]
        for s in samples:
            states = {0}
            for c in s:
                old = states.copy()
                if c == "[":
                    if 0 in old: states.add(1)
                    if 1 in old: states.add(2)
                else:
                    if 2 in old: states.add(3)
                    if 3 in old: states.add(4)
            add([s], 4 in states)
    elif task_id == "P160":
        samples = [(["+", "*", "-"], [2, 3, 4, 5]),
                   (["-", "-"], [10, 3, 2]), (["//"], [7, 3]),
                   (["//"], [0, 3]), (["**", "**"], [2, 3, 2]),
                   (["*", "+", "//"], [2, 3, 10, 4]),
                   (["-", "//"], [1, 7, 3]), (["-", "*"], [2, 4, 3]),
                   (["**"], [0, 0]), (["//", "*"], [20, 3, 2])]
        opset = ["+", "-", "*", "//", "**"]
        for _ in range(600):
            length = rng.randrange(2, 6)
            nums = [rng.randrange(0, 7) for _ in range(length)]
            ops = [rng.choice(opset) for _ in range(length - 1)]
            if any(ops[i] == ops[i + 1] == "**" for i in range(len(ops) - 1)):
                continue
            expr = "".join(str(n) + (" " + ops[i] + " " if i < len(ops) else "") for i, n in enumerate(nums))
            try:
                value = eval(expr, {"__builtins__": {}}, {})
            except (ZeroDivisionError, OverflowError, ValueError):
                continue
            if isinstance(value, int) and abs(value) <= 10**12:
                samples.append((ops, nums))
            if len(samples) >= 90:
                break
        for ops, nums in samples:
            expr = "".join(str(n) + (" " + ops[i] + " " if i < len(ops) else "") for i, n in enumerate(nums))
            add([ops, nums], eval(expr, {"__builtins__": {}}, {}))
    return cases


def _worker():
    status = "FAIL"
    saved_fd = None
    null_fd = None
    try:
        payload = json.loads(sys.stdin.read())
        task_id, code, cases = payload["task_id"], payload["code"], payload["cases"]
        namespace = {"__name__": "__submission__"}
        saved_fd = os.dup(1)
        null_fd = os.open(os.devnull, os.O_WRONLY)
        os.dup2(null_fd, 1)
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            exec(compile(code, "<submission>", "exec"), namespace)
            function = namespace.get(FUNCTIONS[task_id])
            if not callable(function):
                raise AssertionError("missing function")
            for args, expected in cases:
                if task_id == "P095":
                    args = [dict(args[0])]
                actual = function(*args)
                if task_id == "P107":
                    ok = type(actual) is tuple and len(actual) == 2 and list(actual) == expected and all(type(x) is int for x in actual)
                elif task_id in {"P043", "P075", "P077", "P095", "P132"}:
                    ok = type(actual) is bool and actual == expected
                elif task_id in {"P035", "P047"}:
                    ok = type(actual) in (int, float) and actual == expected
                elif task_id in {"P015", "P019", "P028"}:
                    ok = type(actual) is str and actual == expected
                elif task_id in {"P116"}:
                    ok = type(actual) is list and actual == expected
                elif task_id == "P111":
                    ok = type(actual) is dict and actual == expected
                elif task_id == "P125":
                    ok = (type(actual) is list if isinstance(expected, list) else type(actual) is int) and actual == expected
                else:
                    ok = type(actual) is int and actual == expected
                if not ok:
                    raise AssertionError("wrong result")
        status = "PASS"
    except BaseException:
        pass
    finally:
        try:
            if saved_fd is not None:
                os.write(saved_fd, (status + "\n").encode())
                os.close(saved_fd)
            if null_fd is not None:
                os.close(null_fd)
        except BaseException:
            pass


def verify(task_id: str, code: str) -> str:
    """Grade one submission; all candidate code runs in a separate Python process."""
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        payload = json.dumps({"task_id": task_id, "code": code, "cases": _cases(task_id)})
        process = subprocess.Popen(
            [sys.executable, "-I", "-B", os.path.abspath(__file__), "--worker"],
            stdin=subprocess.PIPE, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, start_new_session=True,
        )
        try:
            output, _ = process.communicate(input=payload, timeout=8)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate(timeout=1)
            return "FAIL"
        return "PASS" if process.returncode == 0 and output == "PASS\n" else "FAIL"
    except BaseException:
        return "FAIL"


if __name__ == "__main__" and sys.argv[1:] == ["--worker"]:
    _worker()
