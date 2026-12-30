"""Hidden grader for the P015--P160 function-level tasks.

The submitted source is written to a temporary directory and imported by a
separate Python process.  The grader process only receives a tiny PASS/FAIL
result file from that child process.
"""

from __future__ import annotations

import itertools
import os
import signal
import subprocess
import sys
import tempfile
from functools import lru_cache
from typing import Any


TASK_IDS = {
    "P015",
    "P019",
    "P028",
    "P035",
    "P043",
    "P047",
    "P053",
    "P055",
    "P064",
    "P075",
    "P077",
    "P095",
    "P107",
    "P111",
    "P116",
    "P121",
    "P125",
    "P131",
    "P132",
    "P160",
}

TIMEOUT_SECONDS = 6.0


def _case(func: str, args: tuple[Any, ...], expected: Any, kind: str) -> dict[str, Any]:
    return {"f": func, "a": args, "e": expected, "k": kind}


def _string_sequence(n: int) -> str:
    return " ".join(str(i) for i in range(n + 1))


def _sort_words(numbers: str) -> str:
    order = {word: i for i, word in enumerate(
        "zero one two three four five six seven eight nine".split()
    )}
    return " ".join(sorted(numbers.split(), key=order.__getitem__))


def _factor_three(a: int) -> bool:
    if a < 2:
        return False
    count = 0
    n = a
    divisor = 2
    while divisor * divisor <= n:
        while n % divisor == 0:
            n //= divisor
            count += 1
            if count > 3:
                return False
        divisor += 1
    if n > 1:
        count += 1
    return count == 3


def _is_cube(a: int) -> bool:
    value = abs(a)
    root = round(value ** (1.0 / 3.0))
    for candidate in range(max(0, root - 2), root + 3):
        if candidate * candidate * candidate == value:
            return True
    return False


def _dict_case(value: dict[Any, Any]) -> bool:
    if not value:
        return False
    keys = list(value)
    lower = all(isinstance(key, str) and key.islower() for key in keys)
    upper = all(isinstance(key, str) and key.isupper() for key in keys)
    return lower or upper


def _is_palindrome(value: int) -> bool:
    text = str(value)
    return text == text[::-1]


def _even_odd_palindrome(n: int) -> tuple[int, int]:
    even = 0
    odd = 0
    for value in range(1, n + 1):
        if _is_palindrome(value):
            if value % 2 == 0:
                even += 1
            else:
                odd += 1
    return even, odd


def _histogram(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in text.split():
        counts[item] = counts.get(item, 0) + 1
    if not counts:
        return {}
    best = max(counts.values())
    return {item: count for item, count in counts.items() if count == best}


def _sort_by_ones(values: list[int]) -> list[int]:
    return sorted(values, key=lambda value: (bin(value).count("1"), value))


def _solution(values: list[int]) -> int:
    return sum(values[i] for i in range(0, len(values), 2) if values[i] % 2 != 0)


def _split_words(text: str) -> list[str] | int:
    if any(char.isspace() for char in text):
        return text.split()
    if "," in text:
        return text.split(",")
    return sum(
        1
        for char in text
        if "a" <= char <= "z" and (ord(char) - ord("a")) % 2 == 1
    )


def _digits(n: int) -> int:
    product = 1
    found_odd = False
    for char in str(n):
        digit = int(char)
        if digit % 2 == 1:
            product *= digit
            found_odd = True
    return product if found_odd else 0


def _nested(value: str) -> bool:
    # This is the contiguous balanced-bracket interpretation used by the
    # supplied examples.  A segment must return to depth zero and reach depth 2.
    for start, char in enumerate(value):
        if char != "[":
            continue
        depth = 0
        maximum = 0
        for index in range(start, len(value)):
            if value[index] == "[":
                depth += 1
            else:
                depth -= 1
            maximum = max(maximum, depth)
            if depth == 0:
                if maximum >= 2:
                    return True
                break
    return False


def _algebra(operators: list[str], operands: list[int]) -> int:
    expression = str(operands[0])
    for operator, operand in zip(operators, operands[1:]):
        expression += f" {operator} {operand}"
    return eval(expression, {"__builtins__": {}}, {})


@lru_cache(maxsize=None)
def _build_cases(task_id: str) -> tuple[dict[str, Any], ...]:
    cases: list[dict[str, Any]] = []

    if task_id == "P015":
        for n in (0, 1, 2, 3, 5, 10, 25, 100):
            cases.append(_case("string_sequence", (n,), _string_sequence(n), "str"))

    elif task_id == "P019":
        inputs = [
            "",
            "zero",
            "one",
            "three one five",
            "nine eight seven six five four three two one zero",
            "two two zero nine",
            "four four one zero",
            "  three   one  five ",
        ]
        for text in inputs:
            cases.append(_case("sort_numbers", (text,), _sort_words(text), "str"))

    elif task_id == "P028":
        inputs = [
            [],
            ["a"],
            ["a", "b", "c"],
            [""],
            ["foo", "", "bar"],
            ["ab", "cd", "ef"],
            [str(i) for i in range(20)],
        ]
        for values in inputs:
            cases.append(_case("concatenate", (values,), "".join(values), "str"))

    elif task_id == "P035":
        inputs = [
            [1, 2, 3],
            [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
            [-5, -2, -10],
            [7],
            [4, 4, 2],
            [0],
        ]
        for values in inputs:
            cases.append(_case("max_element", (values,), max(values), "int"))

    elif task_id == "P043":
        def pairs_sum_to_zero(values: list[int]) -> bool:
            seen: set[int] = set()
            for value in values:
                if -value in seen:
                    return True
                seen.add(value)
            return False

        inputs = [
            [],
            [1],
            [0],
            [0, 0],
            [1, 3, 5, 0],
            [1, 3, -2, 1],
            [1, 2, 3, 7],
            [2, 4, -5, 3, 5, 7],
            [-2, 2],
            [1, -1, 1],
            [5, 5, 5],
            [3, -3, 0],
            [-1, -2, -3, 0, 1],
        ]
        for values in inputs:
            cases.append(_case("pairs_sum_to_zero", (values,), pairs_sum_to_zero(values), "bool"))

    elif task_id == "P047":
        def median(values: list[int]) -> int | float:
            ordered = sorted(values)
            middle = len(ordered) // 2
            if len(ordered) % 2 == 1:
                return ordered[middle]
            return (ordered[middle - 1] + ordered[middle]) / 2

        inputs = [
            [3, 1, 2, 4, 5],
            [-10, 4, 6, 1000, 10, 20],
            [1],
            [2, 1],
            [1, 2],
            [1, 2, 3, 4],
            [1, 2, 3, 4, 5, 6],
            [-5, -1],
            [0],
            [0, 0],
            [1, 2, 100],
        ]
        for values in inputs:
            cases.append(_case("median", (values,), median(values), "number"))

    elif task_id == "P053":
        inputs = [(2, 3), (5, 7), (0, 0), (-1, 1), (-5, -7),
                  (1_000_000, 2_345_678), (10, -20)]
        for x, y in inputs:
            cases.append(_case("add", (x, y), x + y, "int"))

    elif task_id == "P055":
        def fib(n: int) -> int:
            a, b = 0, 1
            for _ in range(n):
                a, b = b, a + b
            return a

        for n in (0, 1, 2, 3, 4, 5, 8, 10, 15, 20, 25):
            cases.append(_case("fib", (n,), fib(n), "int"))

    elif task_id == "P064":
        def vowels_count(text: str) -> int:
            count = 0
            for index, char in enumerate(text):
                lowered = char.lower()
                if lowered in "aeiou":
                    count += 1
                elif lowered == "y" and index == len(text) - 1:
                    count += 1
            return count

        inputs = [
            "",
            "abcde",
            "ACEDY",
            "a",
            "e",
            "y",
            "Y",
            "yes",
            "system",
            "analysis",
            "AEIOUY",
            "AEIOU",
            "rhythm",
            "try",
            "fly",
            "yellow",
            "by",
            "yay",
        ]
        for text in inputs:
            cases.append(_case("vowels_count", (text,), vowels_count(text), "int"))

    elif task_id == "P075":
        for value in range(100):
            cases.append(_case("is_multiply_prime", (value,), _factor_three(value), "bool"))

    elif task_id == "P077":
        inputs = list(range(-30, 31)) + [
            -1000, -729, -512, -343, -216, -125, -64, -27, -8, -1,
            1, 8, 27, 64, 125, 216, 343, 512, 729, 1000,
            -9261, 9261, 999_999, 1_000_000, 1_000_001,
        ]
        for value in inputs:
            cases.append(_case("iscube", (value,), _is_cube(value), "bool"))

    elif task_id == "P095":
        inputs = [
            {},
            {"a": "apple", "b": "banana"},
            {"a": "apple", "A": "banana", "B": "banana"},
            {"a": "apple", 8: "banana"},
            {"Name": "John", "Age": "36", "City": "Houston"},
            {"STATE": "NC", "ZIP": "12345"},
            {"a": 1},
            {"A": 1},
            {"a1": 1, "b2": 2},
            {"A1": 1, "B2": 2},
            {"123": 1},
            {"": 1},
            {"a": 1, "B": 2},
        ]
        for value in inputs:
            cases.append(_case("check_dict_case", (value,), _dict_case(value), "bool"))

    elif task_id == "P107":
        for n in (1, 2, 3, 4, 5, 9, 10, 11, 12, 21, 99, 100, 101,
                  111, 121, 999, 1000):
            cases.append(_case("even_odd_palindrome", (n,), _even_odd_palindrome(n), "tuple"))

    elif task_id == "P111":
        inputs = [
            "",
            "a",
            "a b c",
            "a b b a",
            "a b c a b",
            "b b b b a",
            "a a b b c c",
            "z z y y y x",
            "  a   b b  ",
            "a b c d e f g h i j k l m n o p q r s t u v w x y z",
        ]
        for text in inputs:
            cases.append(_case("histogram", (text,), _histogram(text), "dict"))

    elif task_id == "P116":
        # The prose explicitly restricts this task to non-negative integers.
        # The negative doctest contradicts that domain and the stated ordering.
        inputs = [
            [],
            [0],
            [1],
            [1, 5, 2, 3, 4],
            [1, 0, 2, 3, 4],
            [7, 8, 9, 10],
            [3, 5, 6, 9, 10, 12],
            [15, 7, 3, 11],
            [1023, 511, 255, 127, 1],
            [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15],
        ]
        for values in inputs:
            cases.append(_case("sort_array", (values,), _sort_by_ones(values), "list"))

    elif task_id == "P121":
        inputs = [
            [5, 8, 7, 1],
            [3, 3, 3, 3, 3],
            [30, 13, 24, 321],
            [1],
            [2],
            [-1, -2, -3, -4],
            [1, 2, 3],
            [0, 1, 0, 3],
        ]
        for values in inputs:
            cases.append(_case("solution", (values,), _solution(values), "int"))

    elif task_id == "P125":
        inputs = [
            "Hello world!",
            "Hello,world!",
            "abcdef",
            "",
            "a,b,c",
            "a,,b",
            "  ",
            "Hello\tworld",
            "Hello\nworld",
            "ace",
            "bdf",
            "aBcD",
            "zz",
            "abc,def",
            "abc def,ghi",
            "Hello, world",
            "123",
            "ABC",
        ]
        for text in inputs:
            cases.append(_case("split_words", (text,), _split_words(text), "list_or_int"))

    elif task_id == "P131":
        inputs = [1, 4, 235, 10, 20, 100, 111, 909, 1234, 13579,
                  24680, 101, 110, 7] + list(range(1, 101))
        for value in inputs:
            cases.append(_case("digits", (value,), _digits(value), "int"))

    elif task_id == "P132":
        inputs = ["".join(bits) for length in range(5)
                  for bits in itertools.product("[]", repeat=length)]
        inputs += [
            "[[]]",
            "[[][]]",
            "[[]][[",
            "[]]]]]]][[[[[]",
            "[[[[]",
            "[[]]]",
            "[[[]]]",
            "[][[]]",
            "[][][]",
            "[[[]]][]",
            "]]][[[]]",
            "[[][[",
            "[[[]]",
            "[]][[]]",
        ]
        for text in inputs:
            cases.append(_case("is_nested", (text,), _nested(text), "bool"))

    elif task_id == "P160":
        algebra_inputs = [
            (["+", "*", "-"], [2, 3, 4, 5]),
            (["+"], [2, 3]),
            (["-"], [2, 3]),
            (["*"], [2, 3]),
            (["//"], [7, 2]),
            (["**"], [2, 5]),
            (["+", "+", "+"], [1, 2, 3, 4]),
            (["-", "-"], [10, 3, 2]),
            (["//", "//"], [100, 5, 2]),
            (["**", "**"], [2, 3, 2]),
            (["*", "**"], [2, 3, 2]),
            (["**", "*"], [2, 3, 4]),
            (["+", "*"], [1, 2, 3]),
            (["*", "+"], [1, 2, 3]),
            (["//", "*"], [10, 3, 2]),
            (["*", "//"], [10, 3, 2]),
            (["-", "+"], [10, 3, 2]),
            (["+", "-"], [10, 3, 2]),
            (["//", "+", "*"], [20, 3, 4, 2]),
            (["**", "+"], [2, 3, 1]),
            (["+", "*"], [0, 5, 6]),
            (["-", "*"], [10, 2, 3]),
            (["//", "+"], [0, 3, 4]),
            (["**"], [0, 0]),
            (["**"], [2, 0]),
            (["**"], [0, 3]),
            (["-", "//"], [7, 2, 3]),
            (["-", "//"], [2, 5, 2]),
            (["+", "//", "-"], [1, 9, 2, 3]),
            (["*", "**", "+"], [2, 3, 2, 1]),
            (["-", "-", "-"], [10, 1, 2, 3]),
            (["//", "-", "+"], [20, 3, 2, 1]),
            (["**", "//", "*"], [2, 3, 2, 2]),
        ]
        for operators in itertools.product(["+", "-", "*", "//", "**"], repeat=2):
            algebra_inputs.append((list(operators), [2, 3, 4]))
        for operators, operands in algebra_inputs:
            try:
                expected = _algebra(operators, operands)
            except (ArithmeticError, ValueError):
                continue
            cases.append(_case("do_algebra", (operators, operands), expected, "int"))

    else:  # pragma: no cover - guarded by TASK_IDS
        raise KeyError(task_id)

    return tuple(cases)


_RUNNER_TEMPLATE = r'''
import copy
import importlib.util
import numbers
import os
import sys

CASES = __CASES__


def matches(actual, expected, kind):
    try:
        if kind == "bool":
            return type(actual) is bool and actual == expected
        if kind == "str":
            return isinstance(actual, str) and actual == expected
        if kind == "int":
            return (isinstance(actual, numbers.Integral)
                    and not isinstance(actual, bool) and actual == expected)
        if kind == "number":
            return (isinstance(actual, numbers.Real)
                    and not isinstance(actual, bool) and actual == expected)
        if kind == "list":
            return isinstance(actual, list) and actual == expected
        if kind == "tuple":
            return isinstance(actual, tuple) and actual == expected
        if kind == "dict":
            return isinstance(actual, dict) and actual == expected
        if kind == "list_or_int":
            if isinstance(expected, int):
                return (isinstance(actual, numbers.Integral)
                        and not isinstance(actual, bool) and actual == expected)
            return isinstance(actual, list) and actual == expected
        return actual == expected
    except BaseException:
        return False


def main():
    try:
        result_fd = os.open(sys.argv[1], os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    except BaseException:
        return 1

    ok = False
    try:
        # Silence top-level and function output from the submission.
        try:
            sink = open(os.devnull, "w")
            sys.stdout = sink
            sys.stderr = sink
        except BaseException:
            pass

        spec = importlib.util.spec_from_file_location("submission_under_test", sys.argv[2])
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        for item in CASES:
            function = getattr(module, item["f"])
            if not callable(function):
                ok = False
                break
            arguments = copy.deepcopy(item["a"])
            try:
                actual = function(*arguments)
            except BaseException:
                ok = False
                break
            if not matches(actual, item["e"], item["k"]):
                ok = False
                break
        else:
            ok = True
    except BaseException:
        ok = False

    try:
        os.write(result_fd, b"PASS" if ok else b"FAIL")
    except BaseException:
        pass
    try:
        os.close(result_fd)
    except BaseException:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''


def verify(task_id: str, code: str) -> str:
    """Return ``"PASS"`` only when *code* passes this task's test battery."""

    try:
        if not isinstance(task_id, str) or task_id not in TASK_IDS:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"

        cases = _build_cases(task_id)
        runner_source = _RUNNER_TEMPLATE.replace("__CASES__", repr(cases))

        with tempfile.TemporaryDirectory(prefix="grader_") as directory:
            solution_path = os.path.join(directory, "submission.py")
            runner_path = os.path.join(directory, "runner.py")
            result_path = os.path.join(directory, "result.txt")

            with open(solution_path, "w", encoding="utf-8") as handle:
                handle.write(code)
            with open(runner_path, "w", encoding="utf-8") as handle:
                handle.write(runner_source)

            process = subprocess.Popen(
                [sys.executable, runner_path, result_path, solution_path],
                cwd=directory,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            try:
                process.wait(timeout=TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except BaseException:
                    try:
                        process.kill()
                    except BaseException:
                        pass
                try:
                    process.wait(timeout=1.0)
                except BaseException:
                    pass
                return "FAIL"

            try:
                with open(result_path, "r", encoding="ascii") as handle:
                    result = handle.read(16)
            except BaseException:
                return "FAIL"
            return "PASS" if result == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"

