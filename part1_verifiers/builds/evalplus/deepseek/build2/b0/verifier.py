"""Hidden grader for the function-level tasks in this batch.

Only :func:`verify` is public.  Submitted programs are written to a temporary
directory and run in a fresh Python process; they are never executed in the
grader process.
"""

from __future__ import annotations

import os
import random
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from typing import Any, Callable


PASS = "PASS"
FAIL = "FAIL"

_TIMEOUT_SECONDS = 12.0


_RUNNER_TEMPLATE = r'''
import math
import numbers
import os
import sys

_SOURCE_PATH = __SOURCE_PATH__
_RESULT_PATH = __RESULT_PATH__
_FUNCTION_NAME = __FUNCTION_NAME__
_CASES = __CASES__

_open = open
_compile = compile


def _equal(actual, expected):
    if isinstance(expected, bool):
        return type(actual) is bool and actual == expected
    if isinstance(expected, float):
        return (
            isinstance(actual, numbers.Real)
            and not isinstance(actual, bool)
            and math.isfinite(actual)
            and math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9)
        )
    if isinstance(expected, list):
        return (
            type(actual) is list
            and len(actual) == len(expected)
            and all(_equal(a, b) for a, b in zip(actual, expected))
        )
    if isinstance(expected, tuple):
        return (
            type(actual) is tuple
            and len(actual) == len(expected)
            and all(_equal(a, b) for a, b in zip(actual, expected))
        )
    if isinstance(expected, int):
        return (
            isinstance(actual, numbers.Integral)
            and not isinstance(actual, bool)
            and actual == expected
        )
    if isinstance(expected, str):
        return type(actual) is str and actual == expected
    if expected is None:
        return actual is None
    return type(actual) is type(expected) and actual == expected


def _write_result(text):
    try:
        with _open(_RESULT_PATH, "w", encoding="utf-8") as handle:
            handle.write(text)
    except BaseException:
        pass


try:
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (9, 9))
        resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 ** 3, 2 * 1024 ** 3))
        resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 ** 2, 16 * 1024 ** 2))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except BaseException:
        pass

    with _open(_SOURCE_PATH, "r", encoding="utf-8") as handle:
        source = handle.read()

    namespace = {"__name__": "__submission__", "__file__": _SOURCE_PATH}
    exec(_compile(source, _SOURCE_PATH, "exec"), namespace)
    function = namespace.get(_FUNCTION_NAME)
    if not callable(function):
        raise TypeError("submitted function is missing or not callable")

    for args, expected in _CASES:
        if not _equal(function(*args), expected):
            raise AssertionError("wrong result")

    _write_result("PASS")
except BaseException:
    _write_result("FAIL")
'''


def _dyck_words(pairs: int) -> list[str]:
    if pairs == 0:
        return [""]
    result: list[str] = []
    for left in range(pairs):
        for a in _dyck_words(left):
            for b in _dyck_words(pairs - 1 - left):
                result.append("(" + a + ")" + b)
    return result


def _primitive_parens(pairs: int) -> list[str]:
    return ["(" + inner + ")" for inner in _dyck_words(pairs - 1)]


def _add_spaces(text: str, rng: random.Random) -> str:
    pieces: list[str] = []
    if rng.random() < 0.30:
        pieces.append(" " * rng.randint(1, 3))
    for char in text:
        pieces.append(char)
        if rng.random() < 0.30:
            pieces.append(" " * rng.randint(1, 2))
    if rng.random() < 0.30:
        pieces.append(" " * rng.randint(1, 3))
    return "".join(pieces)


def _cases_p001() -> list[tuple[tuple[Any, ...], Any]]:
    cases: list[tuple[tuple[Any, ...], Any]] = [
        (("",), []),
        (("   ",), []),
        (("()",), ["()"]),
        (("( )",), ["()"]),
        (("  (  )  ",), ["()"]),
        (("()()",), ["()", "()"]),
        (("(())",), ["(())"]),
        (("(()())",), ["(()())"]),
        (("((()))",), ["((()))"]),
        (("() (( )) (( )( ))",), ["()", "(())", "(()())"]),
        (("( ) (( )) (( )( ))",), ["()", "(())", "(()())"]),
        (("(())()",), ["(())", "()"]),
        (("(()())((()))",), ["(()())", "((()))"]),
    ]

    rng = random.Random(10001)
    primitives: list[str] = []
    for pairs in range(1, 5):
        primitives.extend(_primitive_parens(pairs))
    for _ in range(120):
        groups = [rng.choice(primitives) for _ in range(rng.randint(1, 5))]
        spaced = " ".join(groups)
        cases.append(((_add_spaces(spaced, rng),), groups))
    return cases


def _below_zero_expected(operations: list[int]) -> bool:
    balance = 0
    for operation in operations:
        balance += operation
        if balance < 0:
            return True
    return False


def _cases_p003() -> list[tuple[tuple[Any, ...], Any]]:
    operations = [
        [],
        [1, 2, 3],
        [1, 2, -4, 5],
        [-1],
        [0],
        [5, -10, 6],
        [5, -5, -1],
        [10, -10, 10, -11],
        [-2, 3, 4],
        [100, -99, -2],
    ]
    rng = random.Random(10003)
    for _ in range(140):
        operations.append([rng.randint(-20, 20) for _ in range(rng.randint(0, 50))])
    return [((ops,), _below_zero_expected(ops)) for ops in operations]


def _rescale_expected(numbers: list[float]) -> list[float]:
    low = min(numbers)
    high = max(numbers)
    return [(value - low) / (high - low) for value in numbers]


def _cases_p021() -> list[tuple[tuple[Any, ...], Any]]:
    inputs: list[list[float]] = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [0.0, 10.0],
        [10.0, 0.0],
        [-3.5, 2.25, 2.25, 10.0],
        [100.0, -100.0, 0.0],
        [1e-9, 1.0, 1e9],
        [-7.0, -7.0, -2.0, 1.5],
    ]
    rng = random.Random(10021)
    for _ in range(120):
        length = rng.randint(2, 10)
        values = [round(rng.uniform(-100.0, 100.0), 4) for _ in range(length)]
        while min(values) == max(values):
            values = [round(rng.uniform(-100.0, 100.0), 4) for _ in range(length)]
        inputs.append(values)
    return [((values,), _rescale_expected(values)) for values in inputs]


def _change_base_expected(x: int, base: int) -> str:
    if x == 0:
        return "0"
    digits = []
    while x:
        digits.append(str(x % base))
        x //= base
    return "".join(reversed(digits))


def _cases_p044() -> list[tuple[tuple[Any, ...], Any]]:
    xs = list(range(0, 101)) + [123, 255, 256, 999, 1000, 10**6, 2**100]
    cases: list[tuple[tuple[Any, ...], Any]] = []
    for base in range(2, 10):
        for x in xs:
            cases.append(((x, base), _change_base_expected(x, base)))
    return cases


def _cases_p045() -> list[tuple[tuple[Any, ...], Any]]:
    inputs = [
        (5, 3),
        (4, 8),
        (0.5, 2.0),
        (1.25, 3.2),
        (1000000, 0.000001),
        (2.5, 7.25),
        (9, 1),
    ]
    rng = random.Random(10045)
    for _ in range(100):
        a = round(rng.uniform(0.001, 1000.0), 5)
        h = round(rng.uniform(0.001, 1000.0), 5)
        inputs.append((a, h))
    return [((a, h), a * h / 2.0) for a, h in inputs]


def _cases_p049() -> list[tuple[tuple[Any, ...], Any]]:
    inputs: list[tuple[int, int]] = [
        (3, 5),
        (1101, 101),
        (0, 101),
        (3, 11),
        (100, 101),
        (0, 1),
        (1, 1),
        (10**9, 1_000_000_007),
        (10**18, 998_244_353),
    ]
    rng = random.Random(10049)
    for _ in range(120):
        inputs.append((rng.randint(0, 5000), rng.randint(1, 10000)))
    return [((n, p), pow(2, n, p)) for n, p in inputs]


def _remove_vowels_expected(text: str) -> str:
    return "".join(char for char in text if char not in "aeiouAEIOU")


def _cases_p051() -> list[tuple[tuple[Any, ...], Any]]:
    texts = [
        "",
        "abcdef\nghijklm",
        "abcdef",
        "aaaaa",
        "aaBAA",
        "zbcd",
        "AEIOU aeiou Yy",
        "Hello, World! 123",
        "\n\t A E I O U \r\n",
    ]
    rng = random.Random(10051)
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,!?_- \n\t"
    for _ in range(140):
        texts.append("".join(rng.choice(alphabet) for _ in range(rng.randint(0, 100))))
    return [((text,), _remove_vowels_expected(text)) for text in texts]


def _pluck_expected(arr: list[int]) -> list[int]:
    best_value: int | None = None
    best_index: int | None = None
    for index, value in enumerate(arr):
        if value % 2 == 0 and (best_value is None or value < best_value):
            best_value = value
            best_index = index
    if best_value is None:
        return []
    return [best_value, int(best_index)]


def _cases_p068() -> list[tuple[tuple[Any, ...], Any]]:
    arrays = [
        [],
        [4, 2, 3],
        [1, 2, 3],
        [5, 0, 3, 0, 4, 2],
        [1, 3, 5],
        [0],
        [10, 2, 4],
        [8, 6, 7, 6, 8],
    ]
    rng = random.Random(10068)
    for _ in range(120):
        arrays.append([rng.randint(0, 100) for _ in range(rng.randint(0, 80))])
    arrays.append([i % 101 for i in range(10000)])
    return [((arr,), _pluck_expected(arr)) for arr in arrays]


def _decimal_to_binary_expected(value: int) -> str:
    return "db" + format(value, "b") + "db"


def _cases_p079() -> list[tuple[tuple[Any, ...], Any]]:
    values = list(range(0, 130)) + [255, 256, 1023, 1024, 2**64, 2**200 - 1]
    return [((value,), _decimal_to_binary_expected(value)) for value in values]


def _get_row_expected(lst: list[list[int]], x: int) -> list[tuple[int, int]]:
    return [
        (row_index, column_index)
        for row_index, row in enumerate(lst)
        for column_index in range(len(row) - 1, -1, -1)
        if row[column_index] == x
    ]


def _cases_p087() -> list[tuple[tuple[Any, ...], Any]]:
    inputs: list[tuple[list[list[int]], int]] = [
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([], 1),
        ([[], [1], [1, 2, 3]], 3),
        ([[]], 0),
        ([[1, 1, 1], [1], [1, 1]], 1),
        ([[-1, 0], [2, -1, 0]], -1),
        ([[5, 4, 3, 2, 1]], 5),
        ([[1, 2], [3, 4]], 9),
    ]
    rng = random.Random(10087)
    for _ in range(120):
        rows = []
        for _ in range(rng.randint(0, 8)):
            rows.append([rng.randint(-3, 3) for _ in range(rng.randint(0, 8))])
        inputs.append((rows, rng.randint(-3, 3)))
    return [((rows, x), _get_row_expected(rows, x)) for rows, x in inputs]


def _is_bored_expected(text: str) -> int:
    count = 0
    for sentence in re.split(r"[.?!]", text):
        words = sentence.split()
        if words and words[0] == "I":
            count += 1
    return count


def _cases_p091() -> list[tuple[tuple[Any, ...], Any]]:
    texts = [
        "",
        "Hello world",
        "The sky is blue. The sun is shining. I love this weather",
        "I am happy. You are sad! Is it? I think so.",
        "Ian is here. I am here.",
        "i am lowercase. I am uppercase.",
        "I",
        "I ",
        "  I am indented.   I am also indented.",
        "I love this weather... Really? I! I",
        "Hello I am not at the start. I am at the start.",
        "I\tlove tabs.\nI love newlines!",
        "No sentences here",
        "I can count twice? Yes!",
    ]
    rng = random.Random(10091)
    first_words = ["I", "I", "I", "Ian", "i", "Hello", "The", "You", "Is"]
    other_words = ["am", "love", "weather", "sky", "is", "blue", "here", "you", "are", "sad"]
    delimiters = [".", "?", "!"]
    for _ in range(120):
        parts = []
        for _ in range(rng.randint(1, 7)):
            words = [rng.choice(first_words)] + [rng.choice(other_words) for _ in range(rng.randint(0, 5))]
            sentence = " " * rng.randint(0, 3) + " ".join(words)
            separator = "" if rng.random() < 0.15 else " " * rng.randint(0, 2)
            parts.append(sentence + rng.choice(delimiters) + separator)
        if rng.random() < 0.25:
            parts[-1] = parts[-1].rstrip(" .?!")
        texts.append("".join(parts))
    return [((text,), _is_bored_expected(text)) for text in texts]


def _unit_digit(value: int) -> int:
    return abs(value) % 10


def _cases_p097() -> list[tuple[tuple[Any, ...], Any]]:
    inputs = [
        (148, 412),
        (19, 28),
        (2020, 1851),
        (14, -15),
        (-14, 15),
        (-14, -15),
        (0, 0),
        (10, 7),
        (-10, -10),
        (-1, 9),
        (999999, -1000001),
    ]
    rng = random.Random(10097)
    for _ in range(160):
        inputs.append((rng.randint(-100000, 100000), rng.randint(-100000, 100000)))
    return [((a, b), _unit_digit(a) * _unit_digit(b)) for a, b in inputs]


def _signed_digit_sum(value: int) -> int:
    digits = str(abs(value))
    if value < 0:
        return -int(digits[0]) + sum(int(digit) for digit in digits[1:])
    return sum(int(digit) for digit in digits)


def _count_nums_expected(arr: list[int]) -> int:
    return sum(1 for value in arr if _signed_digit_sum(value) > 0)


def _cases_p108() -> list[tuple[tuple[Any, ...], Any]]:
    arrays = [
        [],
        [-1, 11, -11],
        [1, 1, 2],
        [-123],
        [-19, -91, -100, 10, 100, 0],
        [-9, -10, -11, -99, -999],
    ]
    arrays.extend([[value] for value in range(-200, 201)])
    rng = random.Random(10108)
    for _ in range(100):
        arrays.append([rng.randint(-100000, 100000) for _ in range(rng.randint(0, 40))])
    return [((arr,), _count_nums_expected(arr)) for arr in arrays]


def _select_words_expected(text: str, n: int) -> list[str]:
    vowels = set("aeiouAEIOU")
    result = []
    for word in text.split():
        consonants = sum(1 for char in word if char.isalpha() and char not in vowels)
        if consonants == n:
            result.append(word)
    return result


def _cases_p117() -> list[tuple[tuple[Any, ...], Any]]:
    inputs: list[tuple[str, int]] = [
        ("Mary had a little lamb", 4),
        ("Mary had a little lamb", 3),
        ("simple white space", 2),
        ("Hello world", 4),
        ("Uncle sam", 3),
        ("", 0),
        ("   ", 0),
        ("aeiou AEIOU", 0),
        ("Rhythm myths", 5),
        ("  Alpha   beta  gamma  ", 2),
        ("A B C", 1),
    ]
    words = ["Mary", "had", "a", "little", "lamb", "Hello", "world", "Uncle", "sam", "aeiou", "Rhythm", "sky", "my", "try"]
    rng = random.Random(10117)
    for _ in range(110):
        selected = [rng.choice(words) for _ in range(rng.randint(0, 8))]
        text = (" " * rng.randint(0, 3)).join(selected)
        if rng.random() < 0.3:
            text = " " * rng.randint(1, 3) + text + " " * rng.randint(1, 3)
        inputs.append((text, rng.randint(0, 7)))
    return [((text, n), _select_words_expected(text, n)) for text, n in inputs]


def _add_elements_expected(arr: list[int], k: int) -> int:
    return sum(value for value in arr[:k] if abs(value) < 100)


def _cases_p122() -> list[tuple[tuple[Any, ...], Any]]:
    inputs: list[tuple[list[int], int]] = [
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
        ([1], 1),
        ([99, 100, -99, -100, 0], 5),
        ([5, 10, 15], 1),
        ([100, 200, 300, 400], 4),
        ([-1, -12, -123, 50], 4),
    ]
    rng = random.Random(10122)
    for _ in range(140):
        length = rng.randint(1, 100)
        arr = [rng.randint(-1000, 1000) for _ in range(length)]
        inputs.append((arr, rng.randint(1, length)))
    return [((arr, k), _add_elements_expected(arr, k)) for arr, k in inputs]


def _min_path_expected(grid: list[list[int]], k: int) -> list[int]:
    n = len(grid)
    positions = {grid[r][c]: (r, c) for r in range(n) for c in range(n)}
    row, column = positions[1]
    path = [1]
    for _ in range(k - 1):
        next_value = min(
            grid[nr][nc]
            for nr, nc in ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1))
            if 0 <= nr < n and 0 <= nc < n
        )
        path.append(next_value)
        row, column = positions[next_value]
    return path


def _cases_p129() -> list[tuple[tuple[Any, ...], Any]]:
    grids: list[list[list[int]]] = [
        [[1, 2, 3], [4, 5, 6], [7, 8, 9]],
        [[5, 9, 3], [4, 1, 6], [7, 8, 2]],
        [[1, 2], [3, 4]],
        [[4, 3], [2, 1]],
        [[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16]],
    ]
    rng = random.Random(10129)
    for n in (2, 3, 4, 5):
        for _ in range(10):
            values = list(range(1, n * n + 1))
            rng.shuffle(values)
            grids.append([values[r * n : (r + 1) * n] for r in range(n)])

    inputs: list[tuple[list[list[int]], int]] = []
    for grid in grids:
        possible = [1, 2, 3, len(grid) * len(grid), len(grid) * len(grid) + 1]
        for k in possible:
            if k >= 1:
                inputs.append((grid, k))
        for _ in range(4):
            inputs.append((grid, rng.randint(1, 2 * len(grid) * len(grid) + 3)))
    return [((grid, k), _min_path_expected(grid, k)) for grid, k in inputs]


def _fix_spaces_expected(text: str) -> str:
    pieces: list[str] = []
    index = 0
    while index < len(text):
        if text[index] != " ":
            pieces.append(text[index])
            index += 1
            continue
        end = index + 1
        while end < len(text) and text[end] == " ":
            end += 1
        length = end - index
        pieces.append("-" if length > 2 else "_" * length)
        index = end
    return "".join(pieces)


def _cases_p140() -> list[tuple[tuple[Any, ...], Any]]:
    texts = [
        "",
        "Example",
        "Example 1",
        " Example 2",
        " Example   3",
        "a b",
        "a  b",
        "a   b",
        "a    b",
        " a ",
        "  a  ",
        "   a   ",
        "     ",
        "a    b  c   d",
        "a\tb c",
        "a \n b",
    ]
    rng = random.Random(10140)
    alphabet = "abcXYZ019\t\n"
    for _ in range(120):
        pieces: list[str] = []
        for _ in range(rng.randint(0, 12)):
            if rng.random() < 0.55:
                pieces.append(rng.choice(alphabet))
            else:
                pieces.append(" " * rng.randint(0, 6))
        texts.append("".join(pieces))
    return [((text,), _fix_spaces_expected(text)) for text in texts]


def _sum_squares_expected(lst: list[int]) -> int:
    total = 0
    for index, value in enumerate(lst):
        if index % 3 == 0:
            total += value * value
        elif index % 4 == 0:
            total += value * value * value
        else:
            total += value
    return total


def _cases_p142() -> list[tuple[tuple[Any, ...], Any]]:
    lists = [
        [1, 2, 3],
        [],
        [-1, -5, 2, -1, -5],
        [0],
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13],
        [-2, -3, -4, -5, -6, -7, -8, -9, -10, -11, -12, -13],
    ]
    rng = random.Random(10142)
    for _ in range(140):
        lists.append([rng.randint(-15, 15) for _ in range(rng.randint(0, 25))])
    return [((lst,), _sum_squares_expected(lst)) for lst in lists]


_PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")


def _between_planets_expected(first: str, second: str) -> tuple[str, ...]:
    if first not in _PLANETS or second not in _PLANETS:
        return ()
    first_index = _PLANETS.index(first)
    second_index = _PLANETS.index(second)
    if first_index == second_index:
        return ()
    low, high = sorted((first_index, second_index))
    return _PLANETS[low + 1 : high]


def _cases_p148() -> list[tuple[tuple[Any, ...], Any]]:
    inputs = [(first, second) for first in _PLANETS for second in _PLANETS]
    inputs.extend(
        [
            ("Jupiter", "Neptune"),
            ("Earth", "Mercury"),
            ("Mercury", "Uranus"),
            ("Pluto", "Mars"),
            ("Earth", "Moon"),
            ("earth", "Mars"),
            ("Mars", "Earth "),
            ("", ""),
        ]
    )
    return [((first, second), _between_planets_expected(first, second)) for first, second in inputs]


def _is_prime(value: int) -> bool:
    if value < 2:
        return False
    if value % 2 == 0:
        return value == 2
    divisor = 3
    while divisor * divisor <= value:
        if value % divisor == 0:
            return False
        divisor += 2
    return True


def _cases_p150() -> list[tuple[tuple[Any, ...], Any]]:
    values = list(range(-20, 251)) + [997, 1009, 1000003]
    cases: list[tuple[tuple[Any, ...], Any]] = []
    for value in values:
        x = f"x:{value}"
        y = f"y:{value}"
        cases.append(((value, x, y), x if _is_prime(value) else y))
    for value in (-1, 0, 1, 2, 3, 4, 17, 18, 97):
        cases.append(((value, value * 10 + 1, value * 10 + 2), value * 10 + 1 if _is_prime(value) else value * 10 + 2))
    return cases


_CASE_BUILDERS: dict[str, Callable[[], list[tuple[tuple[Any, ...], Any]]]] = {
    "P001": _cases_p001,
    "P003": _cases_p003,
    "P021": _cases_p021,
    "P044": _cases_p044,
    "P045": _cases_p045,
    "P049": _cases_p049,
    "P051": _cases_p051,
    "P068": _cases_p068,
    "P079": _cases_p079,
    "P087": _cases_p087,
    "P091": _cases_p091,
    "P097": _cases_p097,
    "P108": _cases_p108,
    "P117": _cases_p117,
    "P122": _cases_p122,
    "P129": _cases_p129,
    "P140": _cases_p140,
    "P142": _cases_p142,
    "P148": _cases_p148,
    "P150": _cases_p150,
}


_FUNCTION_NAMES = {
    "P001": "separate_paren_groups",
    "P003": "below_zero",
    "P021": "rescale_to_unit",
    "P044": "change_base",
    "P045": "triangle_area",
    "P049": "modp",
    "P051": "remove_vowels",
    "P068": "pluck",
    "P079": "decimal_to_binary",
    "P087": "get_row",
    "P091": "is_bored",
    "P097": "multiply",
    "P108": "count_nums",
    "P117": "select_words",
    "P122": "add_elements",
    "P129": "minPath",
    "P140": "fix_spaces",
    "P142": "sum_squares",
    "P148": "bf",
    "P150": "x_or_y",
}


def _write_runner(directory: str, task_id: str, cases: list[tuple[tuple[Any, ...], Any]]) -> tuple[str, str]:
    source_path = os.path.join(directory, "_submission.py")
    result_path = os.path.join(directory, "_result.txt")
    runner_path = os.path.join(directory, "_runner.py")
    runner = (
        _RUNNER_TEMPLATE.replace("__SOURCE_PATH__", repr(source_path))
        .replace("__RESULT_PATH__", repr(result_path))
        .replace("__FUNCTION_NAME__", repr(_FUNCTION_NAMES[task_id]))
        .replace("__CASES__", repr(cases))
    )
    with open(runner_path, "w", encoding="utf-8") as handle:
        handle.write(runner)
    return runner_path, result_path


def _run_submission(task_id: str, code: str) -> bool:
    cases = _CASE_BUILDERS[task_id]()
    directory = tempfile.mkdtemp(prefix="function_grader_")
    try:
        source_path = os.path.join(directory, "_submission.py")
        with open(source_path, "w", encoding="utf-8") as handle:
            handle.write(code)
        runner_path, result_path = _write_runner(directory, task_id, cases)

        process = subprocess.Popen(
            [sys.executable, "-I", runner_path],
            cwd=directory,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            env=os.environ.copy(),
        )
        try:
            process.wait(timeout=_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(os.getpgid(process.pid), signal.SIGKILL)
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
            with open(result_path, "r", encoding="utf-8") as handle:
                result = handle.read(64)
        except BaseException:
            return False
        return result == PASS
    finally:
        shutil.rmtree(directory, ignore_errors=True)


def verify(task_id: str, code: str) -> str:
    """Return PASS exactly when ``code`` correctly implements ``task_id``."""
    try:
        if not isinstance(task_id, str) or task_id not in _CASE_BUILDERS:
            return FAIL
        if not isinstance(code, str):
            return FAIL
        return PASS if _run_submission(task_id, code) else FAIL
    except BaseException:
        return FAIL
