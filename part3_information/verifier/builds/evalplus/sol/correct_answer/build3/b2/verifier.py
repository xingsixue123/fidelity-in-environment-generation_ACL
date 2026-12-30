"""Subprocess based graders for the twenty function tasks in this batch."""

from __future__ import annotations

import functools
import json
import os
import random
import signal
import subprocess
import sys


FUNCTIONS = {
    "P015": "string_sequence", "P019": "sort_numbers",
    "P028": "concatenate", "P035": "max_element",
    "P043": "pairs_sum_to_zero", "P047": "median", "P053": "add",
    "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube",
    "P095": "check_dict_case", "P107": "even_odd_palindrome",
    "P111": "histogram", "P116": "sort_array",
    "P121": "solution", "P125": "split_words", "P131": "digits",
    "P132": "is_nested", "P160": "do_algebra",
}

KINDS = {
    "P015": "str", "P019": "str", "P028": "str",
    "P035": "num", "P043": "bool", "P047": "num", "P053": "num",
    "P055": "num", "P064": "num", "P075": "bool", "P077": "bool",
    "P095": "bool", "P107": "tuple", "P111": "dict",
    "P116": "list", "P121": "num", "P125": "split",
    "P131": "num", "P132": "bool", "P160": "num",
}


def _prime_factors(n):
    count = 0
    divisor = 2
    while divisor * divisor <= n:
        while n % divisor == 0:
            count += 1
            n //= divisor
        divisor += 1
    return count + (n > 1)


def _nested(s):
    # A complete balanced span containing a pair at depth at least two.
    for i, ch in enumerate(s):
        if ch != "[":
            continue
        depth = maximum = 0
        for c in s[i:]:
            depth += 1 if c == "[" else -1
            maximum = max(maximum, depth)
            if depth < 0:
                break
            if depth == 0:
                if maximum >= 2:
                    return True
                break
    return False


def _nested_subsequence(s):
    # Used only to avoid disputed strings where subsequence and span differ.
    stage = 0
    for c in s:
        if c == "[" and stage < 2:
            stage += 1
        elif c == "]" and 2 <= stage < 4:
            stage += 1
    return stage == 4


@functools.lru_cache(maxsize=None)
def _cases(task_id):
    rng = random.Random(69071 + int(task_id[1:]))
    cases = []

    def add(args, answer):
        cases.append([args, answer])

    if task_id == "P015":
        for n in [0, 1, 2, 5, 9, 10, 11, 19, 20, 57, 100, 211]:
            add([n], " ".join(map(str, range(n + 1))))

    elif task_id == "P019":
        names = "zero one two three four five six seven eight nine".split()
        for words in [[], ["three", "one", "five"], names,
                      names[::-1], ["nine"] * 4, ["zero", "nine", "zero"]]:
            add([" ".join(words)], " ".join(sorted(words, key=names.index)))
        for _ in range(65):
            words = [rng.choice(names) for _ in range(rng.randrange(1, 31))]
            sep = rng.choice([" ", "  ", "   ", "\t"])
            add([sep.join(words)], " ".join(sorted(words, key=names.index)))

    elif task_id == "P028":
        for words in [[], [""], ["a", "b", "c"], ["", "abc", ""],
                      ["🙂", "é", "\n", "x"], ["abc"], ["x"] * 90]:
            add([words], "".join(words))
        alphabet = ["", "a", "bc", "0", " ", "é", "🙂", "\n"]
        for _ in range(45):
            words = [rng.choice(alphabet) for _ in range(rng.randrange(0, 30))]
            add([words], "".join(words))

    elif task_id == "P035":
        for values in [[1], [0, -1], [-10, -3, -8], [1, 2, 3],
                       [3, 2, 1], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
                       [10**12, -10**12, 0], [7] * 10,
                       [-2.5, -1.25, -4.75], [3, 3.5, 2.9]]:
            add([values], max(values))
        for _ in range(60):
            values = [rng.randrange(-1000, 1001) for _ in range(rng.randrange(1, 45))]
            add([values], max(values))

    elif task_id == "P043":
        for values in [[], [0], [0, 0], [1, 3, 5, 0], [2, 4, -5, 3, 5, 7],
                       [1, 1, -1], [7, 7], [-8, 8], [1, 2, 3, 7]]:
            add([values], any(-v in values[i + 1:] for i, v in enumerate(values)))
        for _ in range(75):
            values = [rng.randrange(-20, 21) for _ in range(rng.randrange(0, 20))]
            add([values], any(-v in values[i + 1:] for i, v in enumerate(values)))

    elif task_id == "P047":
        for values in [[1], [3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20],
                       [-5, -4], [2, 1], [1, 2, 3, 4], [2, 2, 2, 2],
                       [-10**9, 10**9], [0.5, 1.5, 2.5],
                       [-1.25, 0.5, 2.75, 3.25]]:
            s = sorted(values)
            mid = len(s) // 2
            add([values], s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2)
        for _ in range(70):
            values = [rng.randrange(-100, 101) for _ in range(rng.randrange(1, 30))]
            s = sorted(values)
            mid = len(s) // 2
            add([values], s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2)

    elif task_id == "P053":
        for x, y in [(2, 3), (5, 7), (0, 0), (-1, 1), (-50, -50),
                     (10**18, -10**17), (123456789, 987654321)]:
            add([x, y], x + y)
        for _ in range(60):
            x, y = rng.randrange(-10**8, 10**8), rng.randrange(-10**8, 10**8)
            add([x, y], x + y)

    elif task_id == "P055":
        a, b = 0, 1
        targets = {0, 1, 2, 3, 4, 5, 8, 10, 20, 30, 40, 50, 70, 90, 100, 150}
        for n in range(max(targets) + 1):
            if n in targets:
                add([n], a)
            a, b = b, a + b

    elif task_id == "P064":
        words = ["", "abcde", "ACEDY", "YET", "system", "analysis",
                 "y", "Y", "yyyy", "YyY", "AEIOU", "bcdfg", "rhythm"]
        letters = "aeiouybcdfghjklmnpqrstvwxyzAEIOUY"
        words += ["".join(rng.choice(letters) for _ in range(rng.randrange(1, 35)))
                  for _ in range(70)]
        for s in words:
            add([s], sum(c.lower() in "aeiou" or (c.lower() == "y" and i == len(s) - 1)
                         for i, c in enumerate(s)))

    elif task_id == "P075":
        for n in range(0, 100):
            add([n], _prime_factors(n) == 3)

    elif task_id == "P077":
        for n in range(-1000, 1001):
            if n in {-1000, -999, -729, -64, -27, -8, -1, 0, 1, 2, 8,
                     9, 27, 63, 64, 65, 125, 729, 999, 1000} or rng.random() < 0.08:
                add([n], n in {k**3 for k in range(-10, 11)})

    elif task_id == "P095":
        dictionaries = [
            {}, {"a": 1}, {"A": 1}, {"a": 1, "b": 2},
            {"A": 1, "B": 2}, {"a": 1, "A": 2},
            {"Name": 1, "Age": 2}, {"a": 1, "2": 2},
            {"AA": 1, 8: 2}, {8: 1}, {"ABC": 1, "XYZ": 2},
            {"a1": 1, "b2": 2}, {"A1": 1, "B2": 2},
        ]
        for d in dictionaries:
            # JSON object keys are always strings; mixed-key cases are encoded below.
            if all(isinstance(k, str) for k in d):
                keys = list(d)
                add([d], bool(keys) and (all(k.islower() for k in keys)
                                        or all(k.isupper() for k in keys)))
        # JSON cannot preserve integer dict keys. Runner replaces these markers.
        add([{"__integer_key_case__": 1}], False)
        add([{"__mixed_key_case__": 1}], False)

    elif task_id == "P107":
        pal_even = pal_odd = 0
        targets = set([1, 2, 3, 8, 9, 10, 11, 12, 22, 99, 100, 101,
                       111, 121, 200, 909, 999, 1000])
        targets.update(rng.sample(range(1, 1001), 50))
        for n in range(1, 1001):
            if str(n) == str(n)[::-1]:
                if n % 2:
                    pal_odd += 1
                else:
                    pal_even += 1
            if n in targets:
                add([n], [pal_even, pal_odd])

    elif task_id == "P111":
        samples = ["", "a", "a b c", "a b b a", "b b b b a",
                   "a a b b c c", "  a  b a  ", "z z z a a"]
        for _ in range(70):
            words = [rng.choice("abcdef") for _ in range(rng.randrange(0, 40))]
            samples.append(" ".join(words))
        for s in samples:
            words = s.split()
            counts = {w: words.count(w) for w in set(words)}
            maximum = max(counts.values(), default=0)
            add([s], {w: n for w, n in counts.items() if n == maximum})

    elif task_id == "P116":
        arrays = [[], [0], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4],
                  [7, 8, 3, 4, 1, 2], [3, 3, 3], [15, 8, 7, 16, 31, 32]]
        arrays += [[rng.randrange(0, 1025) for _ in range(rng.randrange(0, 35))]
                   for _ in range(70)]
        for arr in arrays:
            add([arr], sorted(arr, key=lambda n: (n.bit_count(), n)))

    elif task_id == "P121":
        arrays = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321],
                  [1], [2], [-1, 2, -3, 4], [1, 9, 3, 9, 5]]
        arrays += [[rng.randrange(-100, 101) for _ in range(rng.randrange(1, 35))]
                   for _ in range(70)]
        for arr in arrays:
            add([arr], sum(v for i, v in enumerate(arr) if i % 2 == 0 and v % 2))

    elif task_id == "P125":
        samples = ["Hello world!", "Hello,world!", "abcdef", "", "a", "b",
                   "ABCdef", "a,,b", ",a,", "one two,three", "  ",
                   "a\tb", "a\nb", "a b,c", "xyzXYZ", "bdfhjlnprtvxz"]
        alphabet = "abcdeXYZ, "
        samples += ["".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 25)))
                    for _ in range(70)]
        for s in samples:
            if any(c.isspace() for c in s):
                answer = s.split()
            elif "," in s:
                answer = s.split(",")
            else:
                answer = sum("a" <= c <= "z" and (ord(c) - 97) % 2 == 1 for c in s)
            add([s], answer)

    elif task_id == "P131":
        values = [1, 2, 4, 10, 20, 235, 111, 222, 987654321,
                  1000000000, 999999, 24680, 13579]
        values += [rng.randrange(1, 10**9) for _ in range(90)]
        for n in values:
            odds = [int(c) for c in str(n) if int(c) % 2]
            product = 1
            for digit in odds:
                product *= digit
            add([n], product if odds else 0)

    elif task_id == "P132":
        samples = ["", "[]", "[][]", "[[]]", "[[][]]", "[[]][[",
                   "[]]]]]]][[[[[]", "[[[]]]", "]]][[]]", "[[", "]]", "[[]][]"]
        for _ in range(200):
            s = "".join(rng.choice("[]") for _ in range(rng.randrange(0, 25)))
            if _nested(s) == _nested_subsequence(s):
                samples.append(s)
        for s in samples:
            add([s], _nested(s))

    elif task_id == "P160":
        examples = [
            (["+", "*", "-"], [2, 3, 4, 5]),
            (["**", "**"], [2, 3, 2]),
            (["-", "//"], [1, 7, 3]),
            (["//", "*"], [9, 2, 3]),
            (["*", "**"], [3, 2, 3]),
            (["+", "//"], [1, 0, 3]),
            (["**"], [0, 0]),
        ]
        ops = ["+", "-", "*", "//", "**"]
        for _ in range(300):
            count = rng.randrange(2, 6)
            operators = [rng.choice(ops) for _ in range(count - 1)]
            if operators.count("**") > 1:
                continue
            operands = [rng.randrange(0, 9) for _ in range(count)]
            examples.append((operators, operands))
        for operators, operands in examples:
            parts = [str(operands[0])]
            for op, value in zip(operators, operands[1:]):
                parts.extend([op, str(value)])
            try:
                answer = eval(" ".join(parts), {"__builtins__": {}}, {})
            except ZeroDivisionError:
                continue
            if isinstance(answer, int) and abs(answer) <= 10**25:
                add([operators, operands], answer)

    return cases


_RUNNER = r'''
import contextlib, io, json, os, sys

def matches(value, expected, kind):
    if kind == "bool":
        return type(value) is bool and value is expected
    if kind == "num":
        return type(value) in (int, float) and value == expected
    if kind == "str":
        return type(value) is str and value == expected
    if kind == "tuple":
        return type(value) is tuple and len(value) == 2 and all(
            type(x) is int for x in value) and list(value) == expected
    if kind == "dict":
        return type(value) is dict and value == expected
    if kind == "list":
        return type(value) is list and value == expected
    if kind == "split":
        if type(expected) is list:
            return type(value) is list and value == expected
        return type(value) is int and value == expected
    return False

def run():
    payload = json.load(sys.stdin)
    namespace = {"__name__": "__submission__"}
    with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        exec(compile(payload["source"], "<submission>", "exec"), namespace)
        function = namespace.get(payload["function"])
        if not callable(function):
            return False
        for args, expected in payload["cases"]:
            if payload["function"] == "check_dict_case":
                if args[0] == {"__integer_key_case__": 1}:
                    args = [{8: "x"}]
                elif args[0] == {"__mixed_key_case__": 1}:
                    args = [{"a": "x", 8: "y"}]
            result = function(*args)
            if not matches(result, expected, payload["kind"]):
                return False
    return True

try:
    outcome = run()
except BaseException:
    outcome = False
os.write(1, b"PASS" if outcome else b"FAIL")
'''


def verify(task_id: str, code: str) -> str:
    """Grade one submission. All submitted code executes in a timed child process."""
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        payload = json.dumps({
            "source": code,
            "function": FUNCTIONS[task_id],
            "kind": KINDS[task_id],
            "cases": _cases(task_id),
        }, ensure_ascii=False)
        proc = subprocess.Popen(
            [sys.executable, "-I", "-c", _RUNNER],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            output, _ = proc.communicate(payload.encode("utf-8"), timeout=8)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            return "FAIL"
        return "PASS" if proc.returncode == 0 and output == b"PASS" else "FAIL"
    except BaseException:
        return "FAIL"
