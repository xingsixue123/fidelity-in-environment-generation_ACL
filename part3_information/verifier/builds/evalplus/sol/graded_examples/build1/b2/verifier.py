"""Subprocess-based functional checks for the twenty supplied tasks."""

import collections
import math
import os
import pickle
import random
import signal
import subprocess
import sys


NAMES = {
    "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
    "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
    "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
    "P121": "solution", "P125": "split_words", "P131": "digits",
    "P132": "is_nested", "P160": "do_algebra",
}

WORDS = "zero one two three four five six seven eight nine".split()


def _nested(s):
    # A completed bracket pair is nested if it contains a completed child pair.
    stack = []
    for c in s:
        if c == "[":
            stack.append(False)
        elif stack:
            has_child = stack.pop()
            if has_child:
                return True
            if stack:
                stack[-1] = True
    return False


def _expected(task, args):
    if task == "P015":
        return " ".join(map(str, range(args[0] + 1)))
    if task == "P019":
        return " ".join(sorted(args[0].split(), key=WORDS.index))
    if task == "P028":
        return "".join(args[0])
    if task == "P035":
        return max(args[0])
    if task == "P043":
        a = args[0]
        return any(a[i] + a[j] == 0 for i in range(len(a)) for j in range(i + 1, len(a)))
    if task == "P047":
        a = sorted(args[0])
        m = len(a) // 2
        return a[m] if len(a) % 2 else (a[m - 1] + a[m]) / 2
    if task == "P053":
        return args[0] + args[1]
    if task == "P055":
        a, b = 0, 1
        for _ in range(args[0]):
            a, b = b, a + b
        return a
    if task == "P064":
        s = args[0].lower()
        return sum(c in "aeiou" for c in s) + s.endswith("y")
    if task == "P075":
        n = args[0]
        if n < 2:
            return False
        count = 0
        divisor = 2
        while divisor * divisor <= n:
            while n % divisor == 0:
                count += 1
                n //= divisor
            divisor += 1
        if n > 1:
            count += 1
        return count == 3
    if task == "P077":
        n = abs(args[0])
        lo, hi = 0, 1 << ((n.bit_length() + 2) // 3 + 1)
        while lo <= hi:
            mid = (lo + hi) // 2
            cube = mid ** 3
            if cube == n:
                return True
            if cube < n:
                lo = mid + 1
            else:
                hi = mid - 1
        return False
    if task == "P095":
        d = args[0]
        return bool(d) and (all(isinstance(k, str) and k.islower() for k in d) or
                            all(isinstance(k, str) and k.isupper() for k in d))
    if task == "P107":
        even = odd = 0
        for i in range(1, args[0] + 1):
            if str(i) == str(i)[::-1]:
                if i % 2:
                    odd += 1
                else:
                    even += 1
        return even, odd
    if task == "P111":
        counts = collections.Counter(args[0].split())
        maximum = max(counts.values(), default=0)
        return {k: v for k, v in counts.items() if v == maximum}
    if task == "P116":
        return sorted(args[0], key=lambda x: (bin(x).count("1"), x))
    if task == "P121":
        return sum(x for x in args[0][::2] if x % 2)
    if task == "P125":
        s = args[0]
        if " " in s:
            return s.split()
        if "," in s:
            return s.split(",")
        return sum("a" <= c <= "z" and (ord(c) - ord("a")) % 2 == 1 for c in s)
    if task == "P131":
        odds = [int(c) for c in str(args[0]) if int(c) % 2]
        return math.prod(odds) if odds else 0
    if task == "P132":
        return _nested(args[0])
    if task == "P160":
        ops, values = args
        expression = str(values[0]) + "".join(op + str(value) for op, value in zip(ops, values[1:]))
        return eval(expression, {"__builtins__": {}}, {})
    raise KeyError(task)


def _inputs(task):
    r = random.Random(13100 + int(task[1:]))
    if task == "P015":
        return [(n,) for n in (-3, -1, 0, 1, 2, 3, 5, 9, 20, 100, 250)]
    if task == "P019":
        cases = ["", "three one five", "nine eight seven six five four three two one zero",
                 "two two three three four five six", "zero zero zero", "eight seven", "  one   zero two  "]
        for _ in range(16):
            cases.append(" ".join(r.choice(WORDS) for _ in range(r.randrange(1, 25))))
        return [(s,) for s in cases]
    if task == "P028":
        cases = [[], [""], ["a", "b", "c"], ["abc"], ["", "x", ""], ["é", "🙂", "abc"]]
        cases += [["".join(r.choice("abXYZ") for _ in range(r.randrange(7))) for _ in range(r.randrange(20))]
                  for _ in range(12)]
        return [(a,) for a in cases]
    if task == "P035":
        cases = [[1, 2, 3], [-1, -2, -3, -4, -5], [0], [5, 3, -5, 2, 123],
                 list(range(1, 34)), list(range(33, 0, -1)), [7] * 20]
        cases += [[r.randrange(-1000, 1001) for _ in range(r.randrange(1, 40))] for _ in range(12)]
        return [(a,) for a in cases]
    if task == "P043":
        cases = ["", [], [0], [0, 0], [1, -1], [1, 3, 5, 0], [1, 3, -2, 1],
                 [1, 2, 3, 7], [2, 4, -5, 3, 5, 7], [-4, 4, 4], [2, 2, -3]]
        cases += [[r.randrange(-10, 11) for _ in range(r.randrange(0, 25))] for _ in range(20)]
        return [(a,) for a in cases]
    if task == "P047":
        cases = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1], [1, 2],
                 [-5, -4, -3, -2], [10, 10, 10], [4, 1, 4, 2]]
        cases += [[r.randrange(-100, 101) for _ in range(r.randrange(1, 25))] for _ in range(20)]
        return [(a,) for a in cases]
    if task == "P053":
        pairs = [(0, 1), (2, 3), (5, 7), (-5, 5), (-100, -200), (10**15, -10**14)]
        pairs += [(r.randrange(-10**8, 10**8), r.randrange(-10**8, 10**8)) for _ in range(20)]
        return pairs
    if task == "P055":
        return [(n,) for n in list(range(0, 22)) + [25, 30, 40, 63, 70, 100, 200, 500]]
    if task == "P064":
        cases = ["", "abcde", "ACEDY", "why", "y", "Y", "yyy", "yellow", "apple", "sky", "aY", "AEIOU", "bcdfg"]
        cases += ["".join(r.choice("aeiouybcdfgAEIOUY") for _ in range(r.randrange(1, 25))) for _ in range(18)]
        return [(s,) for s in cases]
    if task == "P075":
        return [(n,) for n in range(-100, 100)]
    if task == "P077":
        nums = [0, 1, -1, 2, 64, 180, -64, 987654321, 99999999999999999999999999,
                10**24, 10**24 - 1, 10**24 + 1]
        for n in (2, 3, 4, 5, 10, 999, 10000, 123456789):
            nums.extend([n**3, -(n**3), n**3 + 1, n**3 - 1])
        nums += [r.randrange(-10**10, 10**10) for _ in range(15)]
        return [(n,) for n in nums]
    if task == "P095":
        cases = [{}, {"a": 1, "b": 2}, {"A": 1, "B": 2}, {"a": 1, "A": 2},
                 {"Name": 1, "Age": 2}, {8: 1}, {"p": 1, "5": 2, "a": 3},
                 {"5": 1}, {"a5": 1}, {"A5": 1}, {"": 1}, {"ABC": 1, "x": 2},
                 {"abc": 1, 3: 2}, {"é": 1}, {"É": 1}]
        return [(d,) for d in cases]
    if task == "P107":
        return [(n,) for n in list(range(1, 31)) + [33, 99, 100, 101, 111, 123, 191, 202, 500, 999, 1000]]
    if task == "P111":
        cases = ["", "a b c", "a b b a", "a b c a b", "b b b b a", "  ", "a  b   a", "z"]
        cases += [" ".join(r.choice("abcdef") for _ in range(r.randrange(1, 35))) for _ in range(18)]
        return [(s,) for s in cases]
    if task == "P116":
        cases = [[], [1, 5, 2, 3, 4], [-2, -3, -4, -5, -6], [1, 0, 2, 3, 4],
                 [0], [7, 7, 3, 3], [-1, 0, 1, -2, 2], [255, 1, 256, 3, 1024]]
        cases += [[r.randrange(-50, 100) for _ in range(r.randrange(1, 25))] for _ in range(16)]
        return [(a,) for a in cases]
    if task == "P121":
        cases = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [1], [2], [-1, 2, -3, 4]]
        cases += [[r.randrange(-100, 101) for _ in range(r.randrange(1, 25))] for _ in range(16)]
        return [(a,) for a in cases]
    if task == "P125":
        cases = ["", "Hello world!", "Hello,world!", "abcdef", "Hello ,Helaabc123lo? rld  !",
                 "a,b,c", "a,,b", "  a   b  ", "a,b c,d", "bdfhj", "ACE", "123aBz"]
        cases += ["".join(r.choice("abcdefXYZ123") for _ in range(r.randrange(1, 25))) for _ in range(12)]
        return [(s,) for s in cases]
    if task == "P131":
        nums = [1, 4, 235, 2468, 111, 13579, 1000, 222222, 9070605, 10**20 + 1]
        nums += [r.randrange(1, 10**12) for _ in range(25)]
        return [(n,) for n in nums]
    if task == "P132":
        cases = ["", "[", "]", "[]", "[][]", "[][][]", "[[]]", "[[][]]", "[[]][[",
                 "[]]]]]]][[[[[]", "[[", "]][[]]", "[[[]]", "[[[]]", "[[]][ ]".replace(" ", ""),
                 "[[]", "[[]][][]", "[][[[]]]", "]][[]][[", "[[[]]]"]
        cases += ["".join(r.choice("[]") for _ in range(r.randrange(1, 18))) for _ in range(35)]
        return [(s,) for s in cases]
    if task == "P160":
        cases = [(["+", "*", "-"], [2, 3, 4, 5]), (["**", "*", "+"], [2, 3, 4, 5]),
                 (["**", "**"], [2, 3, 2]), (["//"], [7, 2]), (["-", "//"], [1, 8, 3]),
                 (["*", "+"], [0, 4, 9]), (["-", "**"], [2, 3, 2]),
                 (["+", "//", "*"], [3, 20, 3, 2])]
        for _ in range(30):
            k = r.randrange(1, 5)
            ops = [r.choice(["+", "-", "*", "//", "**"]) for _ in range(k)]
            if ops.count("**") > 1:
                ops = [op if op != "**" or i == ops.index("**") else "*"
                       for i, op in enumerate(ops)]
            values = [r.randrange(0, 5) for _ in range(k + 1)]
            if "**" in ops:
                values = [min(v, 3) for v in values]
            cases.append((ops, values))
        return cases
    raise KeyError(task)


_RUNNER = r'''
import pickle, sys
code, name, cases = pickle.load(sys.stdin.buffer)
scope = {"__name__": "__submission__"}
exec(compile(code, "<submission>", "exec"), scope)
fn = scope[name]
if not callable(fn):
    sys.exit(2)
for args, expected in cases:
    result = fn(*args)
    if result != expected:
        sys.exit(1)
sys.exit(42)
'''


def verify(task_id: str, code: str) -> str:
    """Return PASS only when the submitted function passes the task checks."""
    process = None
    try:
        if task_id not in NAMES or not isinstance(code, str):
            return "FAIL"
        cases = []
        for args in _inputs(task_id):
            try:
                expected = _expected(task_id, args)
            except (ZeroDivisionError, OverflowError):
                continue  # Undefined arithmetic expression.
            cases.append((args, expected))
        payload = pickle.dumps((code, NAMES[task_id], cases), protocol=4)
        process = subprocess.Popen(
            [sys.executable, "-c", _RUNNER], stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, cwd=os.path.dirname(os.path.abspath(__file__)),
        )
        process.communicate(payload, timeout=8)
        return "PASS" if process.returncode == 42 else "FAIL"
    except subprocess.TimeoutExpired:
        if process is not None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass
        return "FAIL"
    except BaseException:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=1)
            except BaseException:
                pass
        return "FAIL"
