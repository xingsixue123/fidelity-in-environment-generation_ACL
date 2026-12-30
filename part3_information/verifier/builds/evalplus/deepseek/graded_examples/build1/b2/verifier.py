"""Hidden grader for the function-level tasks in spec_k3_2.

The submitted program is only ever compiled and executed in a fresh Python
subprocess.  This module itself only builds trusted test cases and inspects the
fixed result marker written by the worker.
"""

from __future__ import annotations

import os
import pickle
import signal
import subprocess
import sys
import tempfile
from typing import Any


PASS = "PASS"
FAIL = "FAIL"

_TIMEOUT_SECONDS = 6.0

_TASK_FUNCTIONS = {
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


# The worker is deliberately self-contained.  Pickle is used only for the
# trusted cases file; the only value returned from the untrusted process is the
# fixed ASCII marker "PASS" or "FAIL".
_WORKER_SOURCE = r'''
import pickle
import sys


def _main():
    sub_path, cases_path, result_path = sys.argv[1:4]
    _open = open
    _compile = compile

    try:
        with _open(cases_path, "rb") as case_file:
            spec = pickle.load(case_file)
        with _open(sub_path, "rb") as source_file:
            source = source_file.read()
    except BaseException:
        try:
            with _open(result_path, "wb") as result_file:
                result_file.write(b"FAIL")
        except BaseException:
            pass
        return

    # From this point on, hide the other paths from ordinary argument probing.
    sys.argv = [sub_path]
    namespace = {
        "__name__": "__submission__",
        "__file__": sub_path,
        "__package__": None,
    }

    passed = False
    try:
        exec(_compile(source, sub_path, "exec"), namespace)
        function = namespace.get(spec["function"])
        if not callable(function):
            raise TypeError("submitted function is missing or not callable")

        for args, expected in spec["cases"]:
            actual = function(*args)
            try:
                comparison = actual == expected
                same = comparison if isinstance(comparison, bool) else bool(comparison)
            except BaseException:
                same = False
            if not same:
                break
        else:
            passed = True
    except BaseException:
        passed = False

    try:
        with _open(result_path, "wb") as result_file:
            result_file.write(b"PASS" if passed else b"FAIL")
            result_file.flush()
    except BaseException:
        pass


_main()
'''


def _omega(n: int) -> int:
    """Number of prime factors of n counted with multiplicity."""
    if not isinstance(n, int) or n < 2:
        return 0
    count = 0
    divisor = 2
    while divisor * divisor <= n:
        while n % divisor == 0:
            count += 1
            n //= divisor
        divisor += 1 if divisor == 2 else 2
    if n > 1:
        count += 1
    return count


def _median(values: list[Any]) -> Any:
    ordered = sorted(values)
    size = len(ordered)
    middle = size // 2
    if size % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def _pairs_sum_to_zero(values: Any) -> bool:
    if not isinstance(values, (list, tuple)):
        return False
    for i in range(len(values)):
        for j in range(i + 1, len(values)):
            if values[i] + values[j] == 0:
                return True
    return False


def _is_integer_cube(value: int) -> bool:
    target = abs(value)
    if target in (0, 1):
        return True
    low, high = 0, 1
    while high * high * high < target:
        high *= 2
    while low <= high:
        middle = (low + high) // 2
        cube = middle * middle * middle
        if cube == target:
            return True
        if cube < target:
            low = middle + 1
        else:
            high = middle - 1
    return False


def _check_dict_case(mapping: dict[Any, Any]) -> bool:
    if not mapping:
        return False
    lower = all(isinstance(key, str) and key.islower() for key in mapping)
    upper = all(isinstance(key, str) and key.isupper() for key in mapping)
    return lower or upper


def _palindrome_counts(n: int) -> tuple[int, int]:
    even = 0
    odd = 0
    for value in range(1, n + 1):
        text = str(value)
        if text == text[::-1]:
            if value % 2 == 0:
                even += 1
            else:
                odd += 1
    return (even, odd)


def _histogram(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for letter in text.split():
        counts[letter] = counts.get(letter, 0) + 1
    if not counts:
        return {}
    maximum = max(counts.values())
    return {letter: count for letter, count in counts.items() if count == maximum}


def _sort_array(values: list[int]) -> list[int]:
    return sorted(values, key=lambda value: (bin(abs(value)).count("1"), value))


def _split_words(text: str) -> Any:
    if " " in text:
        return text.split()
    if "," in text:
        return text.split(",")
    return sum(
        1
        for character in text
        if "a" <= character <= "z" and (ord(character) - ord("a")) % 2 == 1
    )


def _digits(n: int) -> int:
    product = 1
    found_odd = False
    for character in str(n):
        digit = int(character)
        if digit % 2 == 1:
            product *= digit
            found_odd = True
    return product if found_odd else 0


def _is_nested_balanced_substring(text: str) -> bool:
    """Whether some contiguous balanced bracket substring has depth at least 2.

    This is the interpretation forced by the supplied examples, notably
    ``is_nested('[][][]') == False``: separators between otherwise independent
    pairs cannot be skipped to manufacture a nesting.
    """
    length = len(text)
    for start in range(length):
        depth = 0
        nested = False
        for end in range(start, length):
            if text[end] == "[":
                depth += 1
                if depth >= 2:
                    nested = True
            else:
                depth -= 1
                if depth < 0:
                    break
                if depth == 0 and nested:
                    return True
    return False


def _do_algebra(operator: list[str], operand: list[int]) -> Any:
    expression = str(operand[0])
    for symbol, number in zip(operator, operand[1:]):
        expression += symbol + str(number)
    return eval(expression, {"__builtins__": {}}, {})


_NUMBER_WORDS = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
]
_NUMBER_VALUES = {word: value for value, word in enumerate(_NUMBER_WORDS)}


def _sort_number_words(text: str) -> str:
    values = sorted(_NUMBER_VALUES[word] for word in text.split())
    return " ".join(_NUMBER_WORDS[value] for value in values)


def _fib(n: int) -> int:
    if n == 0:
        return 0
    previous, current = 0, 1
    for _ in range(n - 1):
        previous, current = current, previous + current
    return current


def _vowels_count(text: str) -> int:
    lowered = text.lower()
    count = sum(1 for character in lowered if character in "aeiou")
    if lowered.endswith("y"):
        count += 1
    return count


def _build_cases(task_id: str) -> list[tuple[tuple[Any, ...], Any]]:
    cases: list[tuple[tuple[Any, ...], Any]] = []

    if task_id == "P015":
        for n in (0, 1, 2, 3, 5, 10, 20):
            cases.append(((n,), " ".join(str(value) for value in range(n + 1))))

    elif task_id == "P019":
        inputs = [
            "",
            "zero",
            "nine",
            "three one five",
            "two two three three four five six",
            "nine eight seven six five four three two one zero",
            "one one zero nine",
            "four four four",
        ]
        for text in inputs:
            cases.append(((text,), _sort_number_words(text)))

    elif task_id == "P028":
        inputs = [
            [],
            [""],
            ["a"],
            ["a", "b", "c"],
            ["foo", "", "bar"],
            ["hello", " ", "world"],
            ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9"],
        ]
        for values in inputs:
            cases.append(((values,), "".join(values)))

    elif task_id == "P035":
        inputs = [
            [1, 2, 3],
            [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
            [-1, -2, -3, -4, -5],
            [0],
            [5, 5, 5],
            [2, -1],
            [
                1,
                3,
                3,
                5,
                6,
                6,
                6,
                8,
                8,
                9,
                9,
                9,
                9,
                10,
                10,
                10,
                12,
                12,
                13,
                13,
                13,
                13,
                13,
                14,
                14,
                15,
                15,
                15,
                17,
                17,
                18,
                19,
                20,
            ],
        ]
        for values in inputs:
            cases.append(((values,), max(values)))

    elif task_id == "P043":
        inputs = [
            "",
            [],
            [1],
            [1, 3, 5, 0],
            [1, 3, -2, 1],
            [1, 2, 3, 7],
            [2, 4, -5, 3, 5, 7],
            [0, 0],
            [-1, 1],
            [1, -1],
            [0, 1, -1],
            [1, 1, -1],
            [2, -2, 2],
            [0, 0, 0],
        ]
        for values in inputs:
            cases.append(((values,), _pairs_sum_to_zero(values)))

    elif task_id == "P047":
        inputs = [
            [3, 1, 2, 4, 5],
            [-10, 4, 6, 1000, 10, 20],
            [1],
            [1, 2],
            [2, 3, 4, 5],
            [-5, -1, -3],
            [0, 0, 0, 0],
            [1, 2, 3, 100],
        ]
        for values in inputs:
            cases.append(((values,), _median(values)))

    elif task_id == "P053":
        inputs = [
            (0, 1),
            (2, 3),
            (5, 7),
            (-3, 3),
            (-4, -5),
            (100, -50),
            (123456789, 987654321),
        ]
        for x, y in inputs:
            cases.append(((x, y), x + y))

    elif task_id == "P055":
        for n in (0, 1, 2, 3, 8, 10, 20, 50, 63, 92, 100):
            cases.append(((n,), _fib(n)))

    elif task_id == "P064":
        inputs = [
            "",
            "abcde",
            "ACEDY",
            "why",
            "y",
            "Y",
            "yellow",
            "sky",
            "AEIOU",
            "xyz",
            "b",
            "yay",
            "rhythm",
            "cry",
            "BY",
            "yes",
        ]
        for text in inputs:
            cases.append(((text,), _vowels_count(text)))

    elif task_id == "P075":
        cases.append(((-98,), False))
        for value in range(-20, 100):
            cases.append(((value,), _omega(value) == 3))

    elif task_id == "P077":
        inputs = [
            0,
            1,
            -1,
            2,
            8,
            -8,
            27,
            -27,
            64,
            125,
            180,
            987654321,
            99999999999999999999999999,
            10**30,
            19683,
            19684,
            -(10**30),
        ]
        for value in inputs:
            cases.append(((value,), _is_integer_cube(value)))

    elif task_id == "P095":
        inputs = [
            {},
            {"a": "apple", "b": "banana"},
            {"a": "apple", "A": "banana", "B": "banana"},
            {"a": "apple", 8: "banana"},
            {"Name": "John", "Age": "36", "City": "Houston"},
            {"STATE": "NC", "ZIP": "12345"},
            {"p": "pineapple", "5": "banana", "a": "apple"},
            {"p": "pineapple", "A": "banana", "B": "banana"},
            {"a": 1},
            {"A": 1},
            {"a1": 1},
            {"A1": 1},
            {"5": 1},
            {"": 1},
        ]
        for mapping in inputs:
            cases.append(((mapping,), _check_dict_case(mapping)))

    elif task_id == "P107":
        for n in (1, 2, 3, 9, 10, 11, 12, 99, 100, 101, 123, 999, 1000):
            cases.append(((n,), _palindrome_counts(n)))

    elif task_id == "P111":
        inputs = [
            "",
            "a",
            "a b c",
            "a b b a",
            "a b c a b",
            "b b b b a",
            "a a b b c c",
            "a b c d",
            "z z z",
            "a a a b b c",
        ]
        for text in inputs:
            cases.append(((text,), _histogram(text)))

    elif task_id == "P116":
        inputs = [
            [],
            [1, 5, 2, 3, 4],
            [-2, -3, -4, -5, -6],
            [1, 0, 2, 3, 4],
            [0],
            [7, 1, 2, 3],
            [8, 4, 2, 1],
            [10, 9, 7, 6],
            [3, 1, 3, 2],
        ]
        for values in inputs:
            cases.append(((values,), _sort_array(values)))

    elif task_id == "P121":
        inputs = [
            [5, 8, 7, 1],
            [3, 3, 3, 3, 3],
            [30, 13, 24, 321],
            [1],
            [2],
            [1, 2],
            [-1, -2, -3],
            [0, -1, 0, -3, 5],
            [7, 8, 9, 10, 11],
        ]
        for values in inputs:
            expected = sum(values[index] for index in range(0, len(values), 2) if values[index] % 2 == 1)
            cases.append(((values,), expected))

    elif task_id == "P125":
        inputs = [
            "Hello world!",
            "Hello,world!",
            "abcdef",
            "Hello ,Helaabc123lo? rld  !",
            "",
            "a,b,c",
            "a b,c",
            "ABCXYZ",
            "az",
            "bdf",
            "aceg",
            "Hello, world!",
            ",a,",
        ]
        for text in inputs:
            cases.append(((text,), _split_words(text)))

    elif task_id == "P131":
        inputs = [1, 4, 235, 2468, 13579, 111, 101, 222, 90210, 333, 7, 10, 2000, 999]
        for value in inputs:
            cases.append(((value,), _digits(value)))

    elif task_id == "P132":
        inputs = [
            "",
            "[",
            "]",
            "[]",
            "[[]]",
            "[]]]]]]][[[[[]",
            "[][]",
            "[][][]",
            "[[][]]",
            "[[]][[",
            "[[[]]]",
            "[][[]]",
            "[[[]",
            "[]]]",
            "[[[[]",
            "][[]]",
            "[][[]",
            "[][[][]]",
        ]
        for text in inputs:
            cases.append(((text,), _is_nested_balanced_substring(text)))

    elif task_id == "P160":
        inputs = [
            (["+", "*", "-"], [2, 3, 4, 5]),
            (["**", "*", "+"], [2, 3, 4, 5]),
            (["+", "-"], [10, 3, 2]),
            (["-", "-"], [10, 3, 2]),
            (["//", "*"], [20, 3, 4]),
            (["*", "//"], [7, 3, 2]),
            (["+", "//"], [7, 3, 2]),
            (["**", "**"], [2, 3, 2]),
            (["*", "**"], [2, 3, 2]),
            (["**", "*"], [2, 3, 2]),
            (["+", "**", "*"], [1, 2, 3, 2]),
            (["//", "+", "//"], [20, 3, 4, 2]),
            (["-", "*", "+"], [10, 2, 3, 4]),
            (["+", "+", "+"], [1, 2, 3, 4]),
        ]
        for operator, operand in inputs:
            cases.append(((operator, operand), _do_algebra(operator, operand)))

    return cases


def _make_spec(task_id: str) -> dict[str, Any]:
    return {
        "function": _TASK_FUNCTIONS[task_id],
        "cases": _build_cases(task_id),
    }


def _temp_file(contents: bytes | None = None) -> str:
    descriptor, path = tempfile.mkstemp(prefix="hidden_grader_")
    try:
        if contents is None:
            os.close(descriptor)
        else:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(contents)
    except BaseException:
        try:
            os.close(descriptor)
        except BaseException:
            pass
        raise
    return path


def _run_submission(code: str, spec: dict[str, Any]) -> bool:
    code_path = cases_path = result_path = None
    process: subprocess.Popen[bytes] | None = None
    try:
        code_path = _temp_file(code.encode("utf-8"))
        cases_path = _temp_file(pickle.dumps(spec, protocol=pickle.HIGHEST_PROTOCOL))
        result_path = _temp_file()

        process = subprocess.Popen(
            [sys.executable, "-I", "-c", _WORKER_SOURCE, code_path, cases_path, result_path],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )
        try:
            process.wait(timeout=_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                try:
                    process.kill()
                except BaseException:
                    pass
            try:
                process.wait(timeout=2.0)
            except BaseException:
                pass
            return False

        if process.returncode != 0:
            return False
        try:
            with open(result_path, "rb") as result_file:
                marker = result_file.read(16)
        except BaseException:
            return False
        return marker == b"PASS"
    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                try:
                    process.kill()
                except BaseException:
                    pass
            try:
                process.wait(timeout=2.0)
            except BaseException:
                pass
        for path in (code_path, cases_path, result_path):
            if path is not None:
                try:
                    os.unlink(path)
                except BaseException:
                    pass


def verify(task_id: str, code: str) -> str:
    """Return PASS only when ``code`` implements the requested task correctly."""
    try:
        if not isinstance(task_id, str) or task_id not in _TASK_FUNCTIONS:
            return FAIL
        if not isinstance(code, str):
            return FAIL
        spec = _make_spec(task_id)
        return PASS if _run_submission(code, spec) else FAIL
    except BaseException:
        return FAIL
