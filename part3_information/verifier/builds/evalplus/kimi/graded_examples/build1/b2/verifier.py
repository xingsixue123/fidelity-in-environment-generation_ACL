"""Isolated functional grader for the twenty tasks in this batch."""

from __future__ import annotations

import collections
import json
import os
import signal
import subprocess
import sys
import tempfile


TASK_FUNCTIONS = {
    "P015": "string_sequence",
    "P019": "sort_numbers",
    "P028": "concatenate",
    "P035": "max_element",
    "P043": "pairs_sum_to_zero",
    "P047": "median",
    "P053": "add",
    "P055": "fib",
    "P064": "vowels_count",
    "P075": "is_multiply_prime",
    "P077": "iscube",
    "P095": "check_dict_case",
    "P107": "even_odd_palindrome",
    "P111": "histogram",
    "P116": "sort_array",
    "P121": "solution",
    "P125": "split_words",
    "P131": "digits",
    "P132": "is_nested",
    "P160": "do_algebra",
}


_RUNNER = r'''
import ast
import json
import os
import sys


result_path = sys.argv[1]
payload = json.load(sys.stdin)
devnull = open(os.devnull, "w")
sys.stdout = devnull
sys.stderr = devnull


def record(value):
    with open(result_path, "w", encoding="utf-8") as result_file:
        json.dump(value, result_file)


try:
    namespace = {"__name__": "__submission__"}
    exec(compile(payload["code"], "<submission>", "exec"), namespace)
    function = namespace.get(payload["function"])
    if not callable(function):
        raise TypeError("required function is missing or not callable")
    results = []
    for args, expected in ast.literal_eval(payload["tests"]):
        try:
            actual = function(*args)
            results.append(bool(actual == expected))
        except BaseException:
            results.append(False)
            break
    record({"ok": True, "results": results})
except BaseException:
    record({"ok": False, "results": []})
'''


def _fib(number: int) -> int:
    previous, current = 0, 1
    for _ in range(number):
        previous, current = current, previous + current
    return previous


def _median(values):
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def _pairs_sum_to_zero(values) -> bool:
    seen = set()
    for value in values:
        if -value in seen:
            return True
        seen.add(value)
    return False


def _is_multiply_prime(value: int) -> bool:
    if value <= 0:
        return False
    remaining = value
    factor_count = 0
    divisor = 2
    while divisor * divisor <= remaining:
        while remaining % divisor == 0:
            factor_count += 1
            remaining //= divisor
        divisor += 1
    if remaining > 1:
        factor_count += 1
    return factor_count == 3


def _is_cube(value: int) -> bool:
    target = abs(value)
    low, high = 0, 1
    while high ** 3 < target:
        high *= 2
    while low <= high:
        middle = (low + high) // 2
        cube = middle ** 3
        if cube == target:
            return True
        if cube < target:
            low = middle + 1
        else:
            high = middle - 1
    return False


def _even_odd_palindrome(limit: int):
    even = 0
    odd = 0
    for value in range(1, limit + 1):
        text = str(value)
        if text == text[::-1]:
            if value % 2:
                odd += 1
            else:
                even += 1
    return even, odd


def _histogram(text: str):
    counts = collections.Counter(text.split())
    if not counts:
        return {}
    maximum = max(counts.values())
    return {key: value for key, value in counts.items() if value == maximum}


def _split_words(text: str):
    if " " in text:
        return text.split()
    if "," in text:
        return text.split(",")
    return sum(
        1
        for character in text
        if character.islower() and (ord(character) - ord("a")) % 2 == 1
    )


def _digits(number: int) -> int:
    product = 1
    found_odd = False
    for character in str(number):
        digit = int(character)
        if digit % 2:
            product *= digit
            found_odd = True
    return product if found_odd else 0


def _is_nested(text: str) -> bool:
    depth = 0
    for character in text:
        if character == "[":
            depth += 1
        else:
            if depth == 0:
                return False
            depth -= 1
        if depth >= 2:
            return True
    return False


def _algebra_expected(operators, operands):
    expression = str(operands[0])
    for operator, operand in zip(operators, operands[1:]):
        expression += operator + str(operand)
    return eval(expression, {"__builtins__": {}}, {})


def _tests_for(task_id: str):
    if task_id == "P015":
        inputs = [0, 1, 2, 3, 5, 9, 10, 20, 50]
        return [([value], " ".join(map(str, range(value + 1)))) for value in inputs]

    if task_id == "P019":
        words = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
        order = {word: index for index, word in enumerate(words)}
        inputs = [
            "",
            "three one five",
            "nine eight seven six five four three two one zero",
            "two two three three four five six",
            "zero",
            "nine nine nine",
            "one zero one zero",
            "four five one four three five one",
            "eight two seven two eight",
            "six five four three two one zero",
        ]
        return [
            ([text], " ".join(sorted(text.split(), key=lambda word: order[word])))
            for text in inputs
        ]

    if task_id == "P028":
        inputs = [
            [],
            ["a", "b", "c"],
            ["hello"],
            ["", "", ""],
            ["a", "", "b", ""],
            ["hello ", "world", "!"],
            ["α", "β", "🙂"],
            [str(index) for index in range(100)],
        ]
        return [([strings], "".join(strings)) for strings in inputs]

    if task_id == "P035":
        inputs = [
            [1, 2, 3],
            [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
            [-1, -2, -3, -4, -5],
            [7],
            [0, 0, 0],
            [4, 4, 3, 4],
            [10**30, -(10**40), 10**35],
            [1.5, -2.0, 1.25],
            [1, 3, 3, 5, 6, 6, 6, 8, 8, 9, 9, 9, 9, 10, 10, 10, 12, 12, 13, 13, 13, 13, 13, 14, 14, 15, 15, 15, 17, 17, 18, 19, 20],
        ]
        return [([values], max(values)) for values in inputs]

    if task_id == "P043":
        inputs = [
            [],
            "",
            (),
            [1],
            [0],
            [0, 0],
            [0, 0, 0],
            [1, 3, 5, 0],
            [1, 3, -2, 1],
            [2, 4, -5, 3, 5, 7],
            [1, -1],
            [-2, 2, 0],
            [3, 3, -3, -3],
            [10, 20, 30, 40],
            list(range(-40, 40)),
        ]
        return [([values], _pairs_sum_to_zero(values)) for values in inputs]

    if task_id == "P047":
        inputs = [
            [3, 1, 2, 4, 5],
            [-10, 4, 6, 1000, 10, 20],
            [1, 2],
            [2, 1, 3, 4],
            [-5, -1, -3],
            [7],
            [5, 1, 5, 1],
            [1.5, 2.5],
            [-4.0, 2.0, 8.0],
        ]
        return [([values], _median(values)) for values in inputs]

    if task_id == "P053":
        inputs = [(2, 3), (5, 7), (0, 1), (0, 0), (-1, 1), (-8, -4), (100, -250), (10**30, 10**30)]
        return [([left, right], left + right) for left, right in inputs]

    if task_id == "P055":
        inputs = [0, 1, 2, 3, 4, 5, 8, 10, 20, 30, 40, 55, 63, 70, 100, 200]
        return [([value], _fib(value)) for value in inputs]

    if task_id == "P064":
        inputs = ["", "abcde", "ACEDY", "why", "y", "Y", "yellow", "rhythm", "happy", "aeiouy", "Yy", "skyY", "bcdfg", "AEIOU", "xyzY"]
        return [
            ([text], sum(character.lower() in "aeiou" for character in text) + text.lower().endswith("y"))
            for text in inputs
        ]

    if task_id == "P075":
        return [([value], _is_multiply_prime(value)) for value in range(-120, 100)]

    if task_id == "P077":
        large_cube = 10**20
        inputs = [
            0,
            1,
            -1,
            2,
            -2,
            8,
            -8,
            27,
            -27,
            64,
            -64,
            180,
            125,
            987654321,
            99999999999999999999999999,
            large_cube**3,
            large_cube**3 + 1,
            -(large_cube**3),
            -(large_cube**3 + 1),
            10**60,
            10**60 + 1,
        ]
        return [([value], _is_cube(value)) for value in inputs]

    if task_id == "P095":
        inputs = [
            {},
            {"a": "apple", "b": "banana"},
            {"a": "apple", "A": "banana", "B": "banana"},
            {"a": "apple", 8: "banana"},
            {"Name": "John", "Age": "36", "City": "Houston"},
            {"STATE": "NC", "ZIP": "12345"},
            {"p": "pineapple", "5": "banana", "a": "apple"},
            {"p": "pineapple", "A": "banana", "B": "banana"},
            {"abc1": 1, "def2": 2},
            {"ABC1": 1, "DEF2": 2},
            {"": 1},
            {"lower_case": 1, "another": 2},
            {"UPPER_CASE": 1, "ANOTHER": 2},
            {"é": 1, "ü": 2},
            {"a": 1, None: 2},
            {None: 1},
            {"5": 1},
        ]
        expected = [
            bool(values)
            and (
                all(isinstance(key, str) and key.islower() for key in values)
                or all(isinstance(key, str) and key.isupper() for key in values)
            )
            for values in inputs
        ]
        return [([values], result) for values, result in zip(inputs, expected)]

    if task_id == "P107":
        return [([value], _even_odd_palindrome(value)) for value in range(1, 1001)]

    if task_id == "P111":
        inputs = [
            "",
            "a b c",
            "a b b a",
            "a b c a b",
            "b b b b a",
            "z",
            "a a a b b c",
            "q r q r q r",
            "a b c d e f g h i j",
            "m m n o n o p",
        ]
        return [([text], _histogram(text)) for text in inputs]

    if task_id == "P116":
        inputs = [
            [],
            [1, 5, 2, 3, 4],
            [-2, -3, -4, -5, -6],
            [1, 0, 2, 3, 4],
            [0],
            [7, 8, 15, 16, 3],
            [-1, 0, 1, -2, 2, -3, 3],
            [2**80, 2**80 - 1, 2**40 + 1],
            [5, 5, 3, 3, 0, 0],
        ]
        return [
            ([values], sorted(values, key=lambda value: (bin(value).count("1"), value)))
            for values in inputs
        ]

    if task_id == "P121":
        inputs = [
            [5, 8, 7, 1],
            [3, 3, 3, 3, 3],
            [30, 13, 24, 321],
            [1],
            [2],
            [1, 2, 3, 4, 5],
            [0, 1, -3, 5, -5],
            [-2, -1, -4, -3],
            [11, 12, 13, 14, 15, 16],
        ]
        return [
            ([values], sum(value for index, value in enumerate(values) if index % 2 == 0 and value % 2 != 0))
            for values in inputs
        ]

    if task_id == "P125":
        inputs = [
            "Hello world!",
            "Hello,world!",
            "abcdef",
            "Hello ,Helaabc123lo? rld  !",
            "",
            "bdf",
            "ace",
            "abcDEF123",
            "one,two three",
            "a,b,,c",
            "  leading and trailing  ",
            "A,b,C",
        ]
        return [([text], _split_words(text)) for text in inputs]

    if task_id == "P131":
        inputs = [1, 4, 235, 2468, 10, 1000, 2220, 13579, 999999, 102030405, 780912345, 11111111111111111111]
        return [([value], _digits(value)) for value in inputs]

    if task_id == "P132":
        inputs = ["", "[", "]", "[]", "[[]]", "[]]]]]]][[[[[]", "[][]", "[[][]]", "[[]][[", "[][][]", "[]][[]]"]
        inputs.extend(
            "".join("[" if mask & (1 << index) else "]" for index in range(length))
            for length in range(1, 10)
            for mask in range(1 << length)
        )
        return [([text], _is_nested(text)) for text in dict.fromkeys(inputs)]

    if task_id == "P160":
        inputs = [
            (["+", "*", "-"], [2, 3, 4, 5]),
            (["**", "*", "+"], [2, 3, 4, 5]),
            (["+"], [2, 3]),
            (["-"], [2, 3]),
            (["*"], [2, 3]),
            (["//"], [7, 2]),
            (["**"], [2, 10]),
            (["**"], [0, 0]),
            (["*", "+"], [2, 3, 4]),
            (["+", "*"], [2, 3, 4]),
            (["//", "+"], [20, 3, 2]),
            (["+", "//"], [20, 3, 2]),
            (["**", "**"], [2, 3, 2]),
            (["*", "//"], [7, 5, 2]),
            (["//", "*"], [7, 2, 3]),
            (["-", "-"], [10, 3, 2]),
            (["**", "+"], [2, 0, 5]),
            (["+", "**", "*"], [1, 2, 3, 2]),
            (["*", "-", "//", "+"], [8, 3, 5, 2, 7]),
            (["**", "//", "+"], [3, 3, 5, 2]),
        ]
        return [([operators, operands], _algebra_expected(operators, operands)) for operators, operands in inputs]

    raise KeyError(task_id)


def _resource_limits():
    import resource

    resource.setrlimit(resource.RLIMIT_CPU, (4, 4))
    resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024, 1024 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))


def verify(task_id: str, code: str) -> str:
    """Return PASS only when every isolated functional test succeeds."""
    try:
        if task_id not in TASK_FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        tests = _tests_for(task_id)
        payload = {
            "code": code,
            "function": TASK_FUNCTIONS[task_id],
            "tests": repr(tests),
        }
        with tempfile.TemporaryDirectory(prefix="function_verifier_") as directory:
            result_path = os.path.join(directory, "result.json")
            environment = dict(os.environ)
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            process = subprocess.Popen(
                [sys.executable, "-I", "-c", _RUNNER, result_path],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                text=True,
                cwd=directory,
                env=environment,
                start_new_session=True,
                preexec_fn=_resource_limits,
            )
            try:
                process.communicate(json.dumps(payload), timeout=7)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    process.kill()
                process.communicate()
                return "FAIL"
            if process.returncode != 0 or not os.path.isfile(result_path):
                return "FAIL"
            with open(result_path, "r", encoding="utf-8") as result_file:
                result = json.load(result_file)
            results = result.get("results", [])
            if result.get("ok") is True and len(results) == len(tests) and all(results):
                return "PASS"
    except BaseException:
        return "FAIL"
    return "FAIL"
