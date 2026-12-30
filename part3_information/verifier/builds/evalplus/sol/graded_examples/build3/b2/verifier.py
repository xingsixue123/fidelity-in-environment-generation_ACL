"""Subprocess grader for the twenty supplied function tasks."""

import contextlib
import copy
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


def _is_nested(s):
    # Each open bracket records whether a complete child pair has closed.
    # This finds a nested balanced substring even inside unmatched brackets.
    stack = []
    for ch in s:
        if ch == "[":
            stack.append(False)
        elif stack:
            has_child = stack.pop()
            if has_child:
                return True
            if stack:
                stack[-1] = True
    return False


def _prime_product_of_three(n):
    if n < 2:
        return False
    factors = 0
    d = 2
    while d * d <= n:
        while n % d == 0:
            n //= d
            factors += 1
        d += 1
    if n > 1:
        factors += 1
    return factors == 3


def _is_cube(n):
    n = abs(n)
    lo, hi = 0, 1
    while hi ** 3 < n:
        hi *= 2
    while lo <= hi:
        mid = (lo + hi) // 2
        v = mid ** 3
        if v == n:
            return True
        if v < n:
            lo = mid + 1
        else:
            hi = mid - 1
    return False


def _cases(task_id):
    cases = []

    def add(args, expected):
        cases.append((args, expected))

    rng = random.Random(72631)

    if task_id == "P015":
        for n in [0, 1, 2, 3, 5, 9, 10, 11, 20, 50, 100]:
            add((n,), " ".join(map(str, range(n + 1))))

    elif task_id == "P019":
        words = "zero one two three four five six seven eight nine".split()
        samples = ["", "one", "three one five", "nine eight seven six five four three two one zero",
                   "two two three three four five six", "zero zero", "eight seven eight seven"]
        for _ in range(16):
            samples.append(" ".join(rng.choice(words) for _ in range(rng.randrange(1, 16))))
        rank = {w: i for i, w in enumerate(words)}
        for s in samples:
            add((s,), " ".join(sorted(s.split(), key=rank.get)))

    elif task_id == "P028":
        samples = [[], [""], ["a", "b", "c"], ["", "x", ""],
                   ["hello", " ", "world"], ["é", "中", "🙂"],
                   [str(i) for i in range(40)]]
        for a in samples:
            add((a,), "".join(a))

    elif task_id == "P035":
        samples = [[1], [-1, -2, -3, -4, -5], [0], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
                   list(range(1, 34)), list(range(33, 0, -1)), [7] * 33,
                   [rng.randrange(-1000, 1001) for _ in range(50)]]
        for a in samples:
            add((a,), max(a))

    elif task_id == "P043":
        samples = [[], "", [0], [0, 0], [1, -1], [1, 2, -3],
                   [2, 4, -5, 3, 5, 7], [1, 3, 5, 0], [5, 5], [-2, -2],
                   [100, 1, -100], [0, 1, 0], [1, 3, -2, 1]]
        for _ in range(15):
            samples.append([rng.randrange(-12, 13) for _ in range(rng.randrange(0, 15))])
        for a in samples:
            add((a,), any(a[i] + a[j] == 0 for i in range(len(a)) for j in range(i + 1, len(a))))

    elif task_id == "P047":
        samples = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1],
                   [2, 1], [-5, -1, -3, -4], [7] * 9,
                   [rng.randrange(-100, 101) for _ in range(15)],
                   [rng.randrange(-100, 101) for _ in range(16)]]
        for a in samples:
            s = sorted(a)
            m = len(s) // 2
            add((a,), s[m] if len(s) % 2 else (s[m - 1] + s[m]) / 2)

    elif task_id == "P053":
        for x, y in [(0, 1), (2, 3), (5, 7), (-5, 2), (0, 0),
                     (-19, -31), (10**12, -10**12 + 1), (999, 1)]:
            add((x, y), x + y)

    elif task_id == "P055":
        for n in [0, 1, 2, 3, 8, 10, 20, 30, 45, 63, 100, 200]:
            a, b = 0, 1
            for _ in range(n):
                a, b = b, a + b
            add((n,), a)

    elif task_id == "P064":
        samples = ["", "abcde", "ACEDY", "why", "y", "Y", "yellow", "rhythm",
                   "banana", "toy", "toys", "AEIOU", "aeiouy", "sky", "MYTH"]
        for s in samples:
            lower = s.lower()
            add((s,), sum(c in "aeiou" for c in lower) + lower.endswith("y"))

    elif task_id == "P075":
        for n in range(-100, 100):
            add((n,), _prime_product_of_three(n))

    elif task_id == "P077":
        values = [-10**30, -(10**10)**3, -65, -64, -27, -8, -2, -1,
                  0, 1, 2, 7, 8, 26, 27, 63, 64, 125, 180, 987654321,
                  99999999999999999999999999, (10**10)**3, (10**10)**3 + 1]
        for n in values:
            add((n,), _is_cube(n))

    elif task_id == "P095":
        samples = [{}, {"a": "apple", "b": "banana"}, {"STATE": "NC", "ZIP": "12345"},
                   {"a": 1, "A": 2}, {"p": "pineapple", "5": "banana", "a": "apple"},
                   {"p": 1, "A": 2, "B": 3}, {8: "banana", "a": "apple"},
                   {"Name": "John", "Age": "36"}, {"5": 1}, {"a1": 1, "b2": 2},
                   {"A1": 1, "B2": 2}, {"a": 1, "B": 2}, {"": 1}]
        for d in samples:
            add((d,), bool(d) and (all(isinstance(k, str) and k.islower() for k in d)
                                    or all(isinstance(k, str) and k.isupper() for k in d)))

    elif task_id == "P107":
        for n in [1, 2, 3, 9, 10, 11, 12, 20, 99, 100, 101, 123, 999, 1000]:
            pal = [i for i in range(1, n + 1) if str(i) == str(i)[::-1]]
            add((n,), (sum(i % 2 == 0 for i in pal), sum(i % 2 != 0 for i in pal)))

    elif task_id == "P111":
        from collections import Counter
        samples = ["", "a", "a b c", "a b b a", "a b c a b", "b b b b a",
                   "z z y x x", "a a b b c c", "a  b  b a", "   "]
        for _ in range(12):
            samples.append(" ".join(rng.choice("abcd") for _ in range(rng.randrange(1, 16))))
        for s in samples:
            counts = Counter(s.split())
            peak = max(counts.values(), default=0)
            add((s,), {k: v for k, v in counts.items() if v == peak})

    elif task_id == "P116":
        samples = [[], [1, 5, 2, 3, 4], [-2, -3, -4, -5, -6],
                   [1, 0, 2, 3, 4], [0], [7, 7, 3, 3, 1],
                   [-8, -7, -1, 0, 1, 8], list(range(30)),
                   [rng.randrange(-100, 101) for _ in range(35)]]
        for a in samples:
            add((a,), sorted(a, key=lambda x: (bin(x).count("1"), x)))

    elif task_id == "P121":
        samples = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321],
                   [1], [2], [-5, 2, -7, -3], [0, 1, 0, 3, 5],
                   [rng.randrange(-100, 101) for _ in range(25)]]
        for a in samples:
            add((a,), sum(x for i, x in enumerate(a) if i % 2 == 0 and x % 2))

    elif task_id == "P125":
        samples = ["Hello world!", "Hello,world!", "abcdef", "", "a", "b", "B",
                   "Hello ,Helaabc123lo? rld  !", "  a   b  ", "a,b,c",
                   "a,,b", "abc123", "a b,c", "ABCdef", "bdfhj"]
        for s in samples:
            if " " in s:
                expected = s.split()
            elif "," in s:
                expected = s.split(",")
            else:
                expected = sum("a" <= c <= "z" and (ord(c) - ord("a")) % 2 == 1 for c in s)
            add((s,), expected)

    elif task_id == "P131":
        for n in [1, 2, 4, 235, 2468, 13579, 222222, 1001, 90909,
                  1234567890, 777, 8080808, 987654321]:
            odds = [int(d) for d in str(n) if int(d) % 2]
            product = 1
            for d in odds:
                product *= d
            add((n,), product if odds else 0)

    elif task_id == "P132":
        for length in range(9):
            for bits in range(1 << length):
                s = "".join("[" if bits >> i & 1 else "]" for i in range(length))
                add((s,), _is_nested(s))
        for s in ["[]]]]]]][[[[[]", "[[]][[", "[[][]]", "[][][]", "[[[]]]", "]][[]]"]:
            add((s,), _is_nested(s))

    elif task_id == "P160":
        samples = [(["+", "*", "-"], [2, 3, 4, 5]),
                   (["**", "*", "+"], [2, 3, 4, 5]),
                   (["-", "//"], [2, 7, 3]),
                   (["//", "+"], [17, 3, 4]),
                   (["**", "**"], [2, 3, 2]),
                   (["+", "**", "*"], [1, 2, 3, 4])]
        ops = ["+", "-", "*", "//", "**"]
        for _ in range(70):
            count = rng.randrange(1, 5)
            chosen = [rng.choice(ops) for _ in range(count)]
            if chosen.count("**") > 1:
                continue
            nums = [rng.randrange(0, 7) for _ in range(count + 1)]
            for i, op in enumerate(chosen):
                if op == "//" and nums[i + 1] == 0:
                    nums[i + 1] = 1
            samples.append((chosen, nums))
        for ops1, nums in samples:
            expr = str(nums[0]) + "".join(op + str(n) for op, n in zip(ops1, nums[1:]))
            try:
                expected = eval(expr, {"__builtins__": {}}, {})
            except ZeroDivisionError:
                continue
            add((ops1, nums), expected)

    return cases


def _equal(actual, expected):
    if isinstance(expected, bool):
        return type(actual) is bool and actual is expected
    if isinstance(expected, (str, list, tuple, dict)):
        return type(actual) is type(expected) and actual == expected
    return type(actual) is not bool and actual == expected


def _worker(task_id):
    try:
        source = sys.stdin.read()
        cases = _cases(task_id)
        with open(os.devnull, "w") as sink:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                scope = {"__name__": "__submission__"}
                exec(compile(source, "<submission>", "exec"), scope)
                fn = scope.get(FUNCTIONS[task_id])
                if not callable(fn):
                    raise ValueError("missing function")
                for args, expected in cases:
                    actual = fn(*copy.deepcopy(args))
                    if not _equal(actual, expected):
                        raise ValueError("wrong answer")
        sys.stdout.write("PASS\n")
    except BaseException:
        try:
            sys.stdout.write("FAIL\n")
        except BaseException:
            pass


def verify(task_id: str, code: str) -> str:
    """Return PASS only when a submission passes every test for its task."""
    if not isinstance(task_id, str) or task_id not in FUNCTIONS or not isinstance(code, str):
        return "FAIL"
    proc = None
    try:
        proc = subprocess.Popen(
            [sys.executable, "-I", os.path.abspath(__file__), "--worker", task_id],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        output, _ = proc.communicate(code.encode("utf-8"), timeout=7)
        return "PASS" if proc.returncode == 0 and output == b"PASS\n" else "FAIL"
    except BaseException:
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except BaseException:
                pass
            try:
                proc.communicate(timeout=1)
            except BaseException:
                pass
        return "FAIL"


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--worker":
    _worker(sys.argv[2])
