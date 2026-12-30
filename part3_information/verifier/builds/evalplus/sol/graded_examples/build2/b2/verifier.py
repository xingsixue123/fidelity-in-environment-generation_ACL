"""Subprocess based verifier for the twenty supplied function tasks."""

import ast
import json
import os
import random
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


def _cases(task):
    rng = random.Random(34091)
    cases = []

    def add(args, expected):
        cases.append((repr(tuple(args)), repr(expected)))

    if task == "P015":
        for n in [0, 1, 2, 3, 5, 9, 10, 11, 20, 42, 100]:
            add((n,), " ".join(map(str, range(n + 1))))

    elif task == "P019":
        words = "zero one two three four five six seven eight nine".split()
        inputs = ["", "three one five", "nine eight seven six five four three two one zero",
                  "two two three three four five six", "zero zero zero",
                  "nine one nine zero two", "four"]
        for _ in range(15):
            inputs.append(" ".join(rng.choices(words, k=rng.randrange(1, 20))))
        for s in inputs:
            add((s,), " ".join(sorted(s.split(), key=words.index)))

    elif task == "P028":
        inputs = [[], [""], ["a", "b", "c"], ["ab", "", "cd"],
                  ["hello", " ", "world"], ["0", "1", "2"], ["a"] * 30]
        inputs += [rng.choices(["", "a", "abc", "X", " ", "12"], k=rng.randrange(1, 15))
                   for _ in range(10)]
        for xs in inputs:
            add((xs,), "".join(xs))

    elif task == "P035":
        inputs = [[1], [-1, -2, -3, -4, -5], [1, 2, 3], [5, 3, -5, 9, 0, 123, -10],
                  [1, 3, 3, 5, 6, 6, 8, 9, 10, 12, 13, 15, 20], [0, 0, 0],
                  [10, 1, 10, 2]]
        inputs += [[rng.randint(-1000, 1000) for _ in range(rng.randrange(1, 41))]
                   for _ in range(18)]
        for xs in inputs:
            add((xs,), max(xs))

    elif task == "P043":
        inputs = ["", [], [0], [0, 0], [1], [1, -1], [-1, -1], [1, 3, 5, 0],
                  [1, 3, -2, 1], [2, 4, -5, 3, 5, 7], [5, 5, 5], [10, -10, 0],
                  [-3, 3, -3], [100, -99]]
        inputs += [[rng.randint(-12, 12) for _ in range(rng.randrange(0, 15))]
                   for _ in range(24)]
        for xs in inputs:
            add((xs,), any(xs[i] + xs[j] == 0 for i in range(len(xs)) for j in range(i + 1, len(xs))))

    elif task == "P047":
        inputs = [[1], [3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20],
                  [2, 1], [-1, -3, -2], [0, 0, 0, 0], [100, -100],
                  [1, 1, 2, 2], [9, 7, 5, 3, 1]]
        inputs += [[rng.randint(-50, 50) for _ in range(rng.randrange(1, 21))]
                   for _ in range(20)]
        for xs in inputs:
            s = sorted(xs)
            mid = len(s) // 2
            add((xs,), s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2)

    elif task == "P053":
        pairs = [(2, 3), (5, 7), (0, 1), (0, 0), (-1, 1), (-5, -7),
                 (100, -99), (10**10, 10**10), (-10**8, 3)]
        pairs += [(rng.randint(-1000, 1000), rng.randint(-1000, 1000)) for _ in range(25)]
        for x, y in pairs:
            add((x, y), x + y)

    elif task == "P055":
        for n in [0, 1, 2, 3, 4, 5, 8, 10, 20, 30, 40, 50, 63, 70, 90]:
            a, b = 0, 1
            for _ in range(n):
                a, b = b, a + b
            add((n,), a)

    elif task == "P064":
        for s in ["", "a", "y", "Y", "why", "rhythm", "yellow", "toy",
                  "yoyo", "abcde", "ACEDY", "AEIOU", "queue", "sky", "yes",
                  "bY", "xyz", "try", "AY", "byyy", "HELLO"]:
            t = s.lower()
            add((s,), sum(c in "aeiou" for c in t) + t.endswith("y"))

    elif task == "P075":
        for n in range(-99, 100):
            x, count = n, 0
            if x > 1:
                for p in range(2, x + 1):
                    while x % p == 0:
                        count += 1
                        x //= p
                    if x == 1:
                        break
            add((n,), n > 1 and count == 3)

    elif task == "P077":
        values = list(range(-40, 41)) + [i**3 + d for i in [-1000, -100, -17, -2, 2, 17, 100, 1000]
                                               for d in [-1, 0, 1]]
        values += [987654321, 99999999999999999999999999, 10**24, -(10**24)]
        for n in values:
            target = abs(n)
            lo, hi = 0, 1
            while hi**3 < target:
                hi *= 2
            while lo < hi:
                mid = (lo + hi) // 2
                if mid**3 < target:
                    lo = mid + 1
                else:
                    hi = mid
            add((n,), lo**3 == target)

    elif task == "P095":
        inputs = [{}, {"a": 1}, {"A": 1}, {"a": 1, "b": 2},
                  {"a": 1, "B": 2}, {8: 1}, {"a": 1, 8: 2},
                  {"5": 1}, {"a": 1, "5": 2}, {"A1": 1, "B2": 2},
                  {"a1": 1, "b2": 2}, {"Name": 1, "Age": 2},
                  {"STATE": 1, "ZIP": 2}, {"p": 1, "5": 2, "a": 3}]
        for d in inputs:
            keys = list(d)
            add((d,), bool(d) and (all(isinstance(k, str) and k.islower() for k in keys)
                                    or all(isinstance(k, str) and k.isupper() for k in keys)))

    elif task == "P107":
        for n in [1, 2, 3, 9, 10, 11, 12, 22, 99, 100, 101, 123, 200, 500, 999, 1000]:
            p = [x for x in range(1, n + 1) if str(x) == str(x)[::-1]]
            add((n,), (sum(x % 2 == 0 for x in p), sum(x % 2 == 1 for x in p)))

    elif task == "P111":
        inputs = ["", "a", "a b c", "a b b a", "a b c a b", "b b b b a",
                  "z a z b a b", "a a a b b c", "x y x y z z"]
        inputs += [" ".join(rng.choices("abcdef", k=rng.randrange(1, 40))) for _ in range(20)]
        for s in inputs:
            tokens = s.split()
            counts = {c: tokens.count(c) for c in set(tokens)}
            maximum = max(counts.values(), default=0)
            add((s,), {c: n for c, n in counts.items() if n == maximum})

    elif task == "P116":
        inputs = [[], [1, 5, 2, 3, 4], [-2, -3, -4, -5, -6],
                  [1, 0, 2, 3, 4], [0], [7, 3, 5, 6], [1, 1, 2, 2],
                  [16, 8, 4, 2, 1, 0], [15, -15, 14, -14]]
        inputs += [[rng.randint(-50, 80) for _ in range(rng.randrange(0, 20))]
                   for _ in range(16)]
        for xs in inputs:
            add((xs,), sorted(xs, key=lambda x: (bin(x).count("1"), x)))

    elif task == "P121":
        inputs = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321],
                  [1], [2], [-1, -3, -5, -7], [0, 1, 3], [9, 5, 7, 11, 13]]
        inputs += [[rng.randint(-20, 20) for _ in range(rng.randrange(1, 20))]
                   for _ in range(18)]
        for xs in inputs:
            add((xs,), sum(x for x in xs[::2] if x % 2))

    elif task == "P125":
        inputs = ["", "Hello world!", "Hello,world!", "abcdef",
                  "Hello ,Helaabc123lo? rld  !", "a,b,c", "a,,b", ",a,",
                  "hello world,again", "  a  b  ", "bdfh", "ABCdef", "xyz",
                  "123", "a", "b", "a b,c", "one two three"]
        for s in inputs:
            if " " in s:
                expected = s.split()
            elif "," in s:
                expected = s.split(",")
            else:
                expected = sum(c in "bdfhjlnprtvxz" for c in s)
            add((s,), expected)

    elif task == "P131":
        inputs = [1, 4, 235, 2468, 222, 13579, 111, 1000, 909,
                  123456789, 9999, 2000001, 8080808]
        inputs += [rng.randint(1, 10**12) for _ in range(22)]
        for n in inputs:
            odds = [int(c) for c in str(n) if int(c) % 2]
            product = 1
            for d in odds:
                product *= d
            add((n,), product if odds else 0)

    elif task == "P132":
        inputs = ["", "[]", "[][]", "[][][]", "[[]]", "[[][]]", "[[]][[",
                  "[]]]]]]][[[[[]", "[[", "]]", "[[]", "[]]", "[[[]]]",
                  "[[[]", "[][[[]", "]][[]]", "[[][]", "[[[][]]]"]
        inputs += ["".join(rng.choices("[]", k=rng.randrange(0, 26))) for _ in range(45)]
        for s in inputs:
            depth = 0
            nested = False
            expected = False
            for ch in s:
                if ch == "[":
                    depth += 1
                    if depth >= 2:
                        nested = True
                elif depth:
                    depth -= 1
                    if depth == 0:
                        expected |= nested
                        nested = False
            add((s,), expected)

    elif task == "P160":
        inputs = [(["+", "*", "-"], [2, 3, 4, 5]),
                  (["**", "*", "+"], [2, 3, 4, 5]),
                  (["+"], [0, 0]), (["-"], [0, 7]),
                  (["//"], [9, 2]), (["**"], [2, 5]),
                  (["**", "**"], [2, 3, 2]),
                  (["*", "+", "//"], [3, 2, 8, 3]),
                  (["-", "//"], [2, 7, 3]),
                  (["//", "*"], [8, 3, 2]),
                  (["+", "**"], [1, 2, 3])]
        ops = ["+", "-", "*", "//", "**"]
        for _ in range(25):
            k = rng.randrange(1, 5)
            operators = rng.choices(ops, k=k)
            if any(a == b == "**" for a, b in zip(operators, operators[1:])):
                continue
            operands = [rng.randrange(1, 6) for _ in range(k + 1)]
            expression = "".join(str(operands[i]) + operators[i] for i in range(k)) + str(operands[-1])
            try:
                value = eval(expression, {"__builtins__": {}}, {})
            except (ZeroDivisionError, OverflowError):
                continue
            if isinstance(value, int) and value.bit_length() < 256:
                inputs.append((operators, operands))
        for operators, operands in inputs:
            expression = "".join(str(operands[i]) + operators[i]
                                 for i in range(len(operators))) + str(operands[-1])
            add((operators, operands), eval(expression, {"__builtins__": {}}, {}))

    return cases


_RUNNER = r'''
import ast, json, os, sys
message = json.load(sys.stdin)
original_stdout = os.dup(1)
null = os.open(os.devnull, os.O_WRONLY)
os.dup2(null, 1)
os.dup2(null, 2)
os.close(null)
passed = False
try:
    namespace = {"__name__": "__submission__"}
    exec(compile(message[0], "<submission>", "exec"), namespace)
    function = namespace[message[1]]
    if not callable(function):
        raise TypeError("missing function")
    for arguments, expected in message[2]:
        args = ast.literal_eval(arguments)
        want = ast.literal_eval(expected)
        got = function(*args)
        if not (got == want):
            break
    else:
        passed = True
except BaseException:
    pass
os.write(original_stdout, b"PASS" if passed else b"FAIL")
'''


def verify(task_id: str, code: str) -> str:
    """Return PASS iff the submitted function passes the selected valid calls."""
    try:
        if task_id not in NAMES or not isinstance(code, str):
            return "FAIL"
        payload = json.dumps([code, NAMES[task_id], _cases(task_id)])
        result = subprocess.run([sys.executable, "-c", _RUNNER], input=payload,
                                text=True, capture_output=True, timeout=8,
                                cwd=os.path.dirname(os.path.abspath(__file__)))
        return "PASS" if result.returncode == 0 and result.stdout == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"
