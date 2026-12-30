"""Subprocess-based hidden tests for the function tasks in spec_2."""

from __future__ import annotations

import base64
import json
import os
import pickle
import signal
import subprocess
import sys
import tempfile


_TIMEOUT = 8.0


def _cases(task_id: str) -> list:
    """Return (function name, [(args, expected), ...]) for a task."""
    if task_id == "P015":
        return "string_sequence", [
            ((n,), " ".join(map(str, range(n + 1))))
            for n in [0, 1, 2, 5, 9, 10, 17, 31, 100]
        ]
    if task_id == "P019":
        words = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
        inputs = ["", "zero", "nine", "three one five", "nine eight seven six five four three two one zero",
                  "zero one two three four five six seven eight nine", "one one one", "two zero two zero",
                  "seven three seven one three", "eight four six four zero", "nine zero eight one seven two"]
        return "sort_numbers", [((s,), " ".join(sorted(s.split(), key=words.index))) for s in inputs]
    if task_id == "P028":
        inputs = [[], [""], ["a"], ["a", "b", "c"], ["", "", ""], ["hello", " ", "world"],
                  ["\n", "\t", "x"], ["ab", "", "cd"], ["0", "1", "2"], list("concatenate"),
                  ["multi word", " and more"], ["\u00e9", "\u96ea", "!"]]
        return "concatenate", [((value,), "".join(value)) for value in inputs]
    if task_id == "P035":
        inputs = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10], [0], [-7], [-1, -2, -3],
                  [3, 3, 3], [2.5, -1.25, 2.5], [1, 2.75, 2], [10**30, 10**30 - 1],
                  [-0.0, 0.0], list(range(50)), list(range(49, -1, -1))]
        return "max_element", [((value,), max(value)) for value in inputs]
    if task_id == "P043":
        inputs = [[], [0], [1], [0, 0], [0, 0, 0], [1, -1], [1, 2, 3, 7], [1, 3, 5, 0],
                  [1, 3, -2, 1], [2, 4, -5, 3, 5, 7], [5, -5, 0], [2, -2, 2], [4, 4, -4],
                  [10, 20, 30], [-10, -20, 10, 20], [0, 1, -2], [7, -6, 6, -7],
                  [1000000, -1000000], [3, 3, -3, -3], [8, 0, -8, 0], [-1, -1, 1, 1]]
        expected = [any(i < j and value[i] + value[j] == 0 for i in range(len(value)) for j in range(len(value)))
                    for value in inputs]
        return "pairs_sum_to_zero", list(zip(((value,) for value in inputs), expected))
    if task_id == "P047":
        inputs = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1], [2, 1], [1, 2], [4, 4, 4, 4],
                  [-5, -1, -3], [1.5, 2.5, 10.0], [0, -1, 1, 0], [9, 1, 8, 2, 7, 3, 6],
                  [10**20, -10**20], [0.1, 0.2, 0.3, 0.4]]
        expected = []
        for value in inputs:
            ordered = sorted(value)
            middle = len(value) // 2
            expected.append(ordered[middle] if len(value) % 2 else (ordered[middle - 1] + ordered[middle]) / 2)
        return "median", list(zip(((value,) for value in inputs), expected))
    if task_id == "P053":
        inputs = [(2, 3), (5, 7), (0, 0), (0, 9), (-4, 9), (-4, -9), (100, -100),
                  (10**30, 10**30), (2**63, -2**63), (123456789, 987654321)]
        return "add", [((x, y), x + y) for x, y in inputs]
    if task_id == "P055":
        def fibonacci(n):
            a, b = 0, 1
            for _ in range(n):
                a, b = b, a + b
            return a
        return "fib", [((n,), fibonacci(n)) for n in [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 15, 20, 30, 50, 75, 100]]
    if task_id == "P064":
        inputs = ["", "a", "y", "Y", "abcde", "ACEDY", "bcdfg", "rhythm", "happy", "yellow", "sky!",
                  "aeiou", "AEIOU", "aeiouy", "yaeiou", "Python", "fly by", "XYZ", "yy", "aY", "Yyy",
                  "supercalifragilisticexpialidocious", "123", "u\u0308", "\u00e9"]
        expected = [sum(ch.lower() in "aeiou" for ch in s) + bool(s and s[-1].lower() == "y") for s in inputs]
        return "vowels_count", list(zip(((s,) for s in inputs), expected))
    if task_id == "P075":
        def prime(n):
            return n >= 2 and all(n % d for d in range(2, int(n ** 0.5) + 1))
        def expected(n):
            return any(prime(p) and prime(q) and prime(r)
                       for p in range(2, n + 1) for q in range(p, n + 1) for r in range(q, n + 1)
                       if p * q * r == n)
        return "is_multiply_prime", [((n,), expected(n)) for n in range(0, 100)]
    if task_id == "P077":
        def cube(n):
            root = round(abs(n) ** (1 / 3))
            return any(candidate ** 3 == abs(n) for candidate in range(max(0, root - 2), root + 3))
        inputs = [0, 1, -1, 2, -2, 8, -8, 27, -27, 64, -64, 125, -125, 180, 1000, -1000,
                  999, 1001, 3375, 4913, 8000, 9261, 10648, 15625, 32768, 46656, 999999,
                  1000000, -1000000, 100000001, 10**12, -(10**12), 10**12 + 1,
                  10**30, -(10**30), 10**30 + 1, 10**30 - 1]
        return "iscube", [((n,), cube(n)) for n in inputs]
    if task_id == "P095":
        inputs = [{}, {"a": 1, "b": 2}, {"A": 1, "B": 2}, {"a": 1, "A": 2, "B": 3},
                  {"a": 1, 8: 2}, {"Name": "John", "Age": "36", "City": "Houston"},
                  {"STATE": "NC", "ZIP": "12345"}, {"abc": 0}, {"ABC": 0}, {"": 1},
                  {"": 1, "a": 2}, {"": 1, "A": 2}, {"123": 1}, {"123": 1, "ABC": 2},
                  {"a1": 1, "b2": 2}, {"A1": 1, "B2": 2}, {"a_": 1, "b-": 2},
                  {"a1": 1, "B2": 2}, {"a_": 1, "B-": 2},
                  {"a": 1, "b": 2, 3.5: 3}, {None: 1}, {("a",): 1}, {"\u00e9": 1, "\u00e0": 2},
                  {"\u00c9": 1, "\u00c0": 2}, {"aB": 1}, {"Ab": 1}]
        expected = []
        for value in inputs:
            keys = list(value)
            expected.append(bool(keys) and all(isinstance(k, str) for k in keys)
                            and (all(k.islower() for k in keys) or all(k.isupper() for k in keys)))
        return "check_dict_case", list(zip(((value,) for value in inputs), expected))
    if task_id == "P107":
        def expected(n):
            palindromes = [x for x in range(1, n + 1) if str(x) == str(x)[::-1]]
            return sum(x % 2 == 0 for x in palindromes), sum(x % 2 for x in palindromes)
        values = [1, 2, 3, 4, 9, 10, 11, 12, 21, 22, 33, 55, 99, 100, 101, 111, 121, 202,
                  303, 500, 989, 999, 1000]
        return "even_odd_palindrome", [((n,), expected(n)) for n in values]
    if task_id == "P111":
        inputs = ["", " ", "   ", "a", "a b c", "a b b a", "a b c a b", "b b b b a",
                  "z z z y y x", "a a b b c c", "q w e r t y", "m m n n n o", "a  b   c a",
                  "a a a a a", "a b a b c d c", "z a z a z a", "l l k j k j"]
        expected = []
        for text in inputs:
            counts = {letter: text.split().count(letter) for letter in set(text.split())}
            maximum = max(counts.values(), default=0)
            expected.append({key: value for key, value in counts.items() if value == maximum})
        return "histogram", list(zip(((text,) for text in inputs), expected))
    if task_id == "P116":
        inputs = [[], [0], [1], [1, 5, 2, 3, 4], [-2, -3, -4, -5, -6], [1, 0, 2, 3, 4],
                  [7, 3, 5, 6, 1, 2, 4, 0], [15, 7, 11, 13, 14], [8, 4, 2, 1, 16, 32],
                  [1, 1, 3, 3, 2, 2], [-1, 0, 1, -2, 2], [10**12, 10**12 - 1, 2**40],
                  list(range(32)), list(range(31, -1, -1)), [-8, -7, -6, -5, -4, -3, -2, -1]]
        return "sort_array", [((value,), sorted(value, key=lambda x: (x.bit_count(), x))) for value in inputs]
    if task_id == "P121":
        inputs = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [1], [2], [1, 2], [2, 1],
                  [-1, -3, -5], [-2, 0, 2, 4], [0, 0, 0, 0], [7, 9, 11, 13, 15],
                  [1, 3, 5, 7, 9, 11], [10, 11, 12, 13, 14, 15], [999999, -999999, 3]]
        return "solution", [((value,), sum(x for x in value[::2] if x % 2)) for value in inputs]
    if task_id == "P125":
        inputs = ["Hello world!", "Hello,world!", "abcdef", "", " ", "   ", "a", "b", "z",
                  "a,b,c", "one two three", "one\ttwo\nthree", "hello world,again", "hello,world again",
                  "ABC", "AbCdEf", "xyz", "acegikmoqsuwy", "bdfhjlnprtvxz", "hello-world",
                  "123456", "a b", ",,,", "word,", "a  b", "\t", "\n", "a\u00a0b", "mixedCase123"]
        def expected(text):
            if any(ch.isspace() for ch in text):
                return text.split()
            if "," in text:
                return text.split(",")
            return sum("a" <= ch <= "z" and (ord(ch) - ord("a")) % 2 for ch in text)
        return "split_words", [((text,), expected(text)) for text in inputs]
    if task_id == "P131":
        def expected(n):
            odd = [int(ch) for ch in str(n) if int(ch) % 2]
            product = 1
            for digit in odd:
                product *= digit
            return product if odd else 0
        values = [1, 2, 3, 4, 5, 9, 10, 11, 20, 21, 42, 235, 2468, 13579, 101, 103, 507,
                  909, 111111, 222222, 314159, 987654321, 1000000001, 777000777]
        return "digits", [((n,), expected(n)) for n in values]
    if task_id == "P132":
        def expected(text):
            return any(text[a] == "[" and text[b] == "[" and text[c] == "]" and text[d] == "]"
                       for a in range(len(text)) for b in range(a + 1, len(text))
                       for c in range(b + 1, len(text)) for d in range(c + 1, len(text)))
        inputs = ["", "[", "]", "[]", "[[", "]]", "[[]]", "[]]]]]]][[[[[]", "[][]", "[[][]]",
                  "[[]][[", "[[[]]]", "][", "][[]", "][]]", "[[[]", "[]]]", "[[[]][]", "]][[",
                  "[[[][]]]", "[][][]", "[[[", "]]]", "[]][[]", "[]]][[", "][[]][",
                  "[[[[[]]]]]", "[[[[", "]]]]", "[][][][][[]]", "][[[]]]["]
        return "is_nested", [((text,), expected(text)) for text in inputs]
    if task_id == "P160":
        inputs = [(["+", "*", "-"], [2, 3, 4, 5]), (["+"], [2, 3]), (["-"], [10, 4]),
                  (["*"], [7, 8]), (["//"], [17, 3]), (["**"], [2, 5]),
                  (["+", "+"], [1, 2, 3]), (["*", "+"], [2, 3, 4]), (["+", "*"], [2, 3, 4]),
                  (["-", "-"], [20, 5, 3]),
                  (["**", "*"], [2, 3, 2]), (["*", "**"], [2, 3, 2]),
                  (["//", "+"], [20, 3, 2]), (["+", "//"], [20, 3, 2]),
                  (["*", "//"], [20, 3, 2]), (["-", "*", "+"], [10, 2, 3, 4]),
                  (["+", "-", "*"], [1, 2, 3, 4]), (["**", "+"], [0, 0, 5]),
                  (["//"], [0, 1]), (["*"], [0, 999]), (["**"], [1, 0]),
                  (["+", "*", "//", "-"], [8, 2, 3, 2, 1])]
        expected = []
        for operators, operands in inputs:
            expression = str(operands[0]) + "".join(op + str(n) for op, n in zip(operators, operands[1:]))
            expected.append(eval(expression))
        return "do_algebra", list(zip(((ops, vals) for ops, vals in inputs), expected))
    raise KeyError(task_id)


_RUNNER = r'''
import builtins
import base64
import json
import math
import pickle
import resource
import sys


def alarm(signum, frame):
    raise TimeoutError("submission timed out")


def compare(actual, expected):
    if isinstance(actual, float):
        if math.isnan(actual) and math.isnan(expected):
            return True
        return actual == expected or math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-12)
    if isinstance(actual, list) and isinstance(expected, list):
        return len(actual) == len(expected) and all(compare(a, e) for a, e in zip(actual, expected))
    if isinstance(actual, tuple) and isinstance(expected, tuple):
        return len(actual) == len(expected) and all(compare(a, e) for a, e in zip(actual, expected))
    if type(actual) is not type(expected):
        return False
    if isinstance(actual, dict):
        return (len(actual) == len(expected) and actual.keys() == expected.keys()
                and all(compare(actual[k], expected[k]) for k in expected))
    return actual == expected


try:
    resource.setrlimit(resource.RLIMIT_CPU, (3, 4))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
except Exception:
    pass

namespace = {}
source = sys.stdin.buffer.read().decode("utf-8")
try:
    exec(compile(source, "<submission>", "exec"), namespace)
except BaseException as exc:
    json.dump({"error": type(exc).__name__}, sys.stdout)
    sys.exit(0)

function_name = sys.argv[1]
cases = pickle.loads(base64.b64decode(sys.argv[2]))
function = namespace.get(function_name)
if not callable(function):
    json.dump({"error": "missing function"}, sys.stdout)
    sys.exit(0)

for index, (args, expected) in enumerate(cases):
    try:
        actual = function(*args)
    except BaseException as exc:
        actual = exc
    if not compare(actual, expected):
        json.dump({"failed": index}, sys.stdout)
        sys.exit(0)
json.dump({"ok": True}, sys.stdout)
'''


def verify(task_id: str, code: str) -> str:
    """Return PASS only when code defines the requested function and passes all tests."""
    try:
        function_name, cases = _cases(task_id)
        if not isinstance(code, str) or len(code.encode("utf-8")) > 1_000_000:
            return "FAIL"
        payload = base64.b64encode(pickle.dumps(cases)).decode("ascii")
        with tempfile.TemporaryDirectory(prefix="function_grader_") as directory:
            process = subprocess.Popen(
                [sys.executable, "-I", "-c", _RUNNER, function_name, payload],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                cwd=directory, env={"PATH": "", "PYTHONHASHSEED": "0"},
                start_new_session=True,
            )
            try:
                stdout, _ = process.communicate(code.encode("utf-8"), timeout=_TIMEOUT)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    process.kill()
                process.communicate()
                return "FAIL"
        if process.returncode != 0 or len(stdout) > 100_000:
            return "FAIL"
        answer = json.loads(stdout.decode("utf-8"))
        return "PASS" if isinstance(answer, dict) and answer.get("ok") is True else "FAIL"
    except BaseException:
        return "FAIL"
