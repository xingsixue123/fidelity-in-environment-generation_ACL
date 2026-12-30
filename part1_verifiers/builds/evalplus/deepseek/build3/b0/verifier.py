"""Hidden grader for the function-level tasks in this batch.

The public API is ``verify(task_id, code) -> "PASS" | "FAIL"``.  Every
submission is executed in a fresh, disposable subprocess; this module only
ever compares the values that subprocess reports back.
"""

import json
import math
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import tempfile


TIMEOUT_SECONDS = 10.0

FUNCTION_NAMES = {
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


# This source is written to a temporary file and executed.  It must be
# self-contained because it runs in a different process from the grader.
_RUNNER_SOURCE = r'''
import importlib.util
import json
import math
import os
import sys


FUNCTION_NAMES = {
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


def encode(value):
    if value is None:
        return {"t": "none"}
    if isinstance(value, bool):
        return {"t": "bool", "v": value}
    if isinstance(value, int):
        return {"t": "int", "v": str(value)}
    if isinstance(value, float):
        if math.isnan(value):
            return {"t": "float", "v": "nan"}
        if math.isinf(value):
            return {"t": "float", "v": "inf" if value > 0 else "-inf"}
        return {"t": "float", "v": repr(value)}
    if isinstance(value, str):
        return {"t": "str", "v": value}
    if isinstance(value, list):
        return {"t": "list", "v": [encode(item) for item in value]}
    if isinstance(value, tuple):
        return {"t": "tuple", "v": [encode(item) for item in value]}
    if isinstance(value, dict):
        return {"t": "dict", "v": [[encode(k), encode(v)] for k, v in value.items()]}

    # Permit numpy scalars / arrays without importing numpy unnecessarily.
    module = getattr(type(value), "__module__", "")
    if isinstance(module, str) and module.startswith("numpy"):
        try:
            if hasattr(value, "tolist"):
                return encode(value.tolist())
            return encode(value.item())
        except BaseException:
            pass

    try:
        return {"t": "other", "v": repr(value)[:1000]}
    except BaseException:
        return {"t": "other", "v": "<unrepresentable>"}


def main():
    task_id = sys.argv[1]
    code_path = sys.argv[2]
    tests_path = sys.argv[3]
    result_path = sys.argv[4]

    def finish(payload):
        tmp_path = result_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, allow_nan=False)
        os.replace(tmp_path, result_path)
        os._exit(0)

    function_name = FUNCTION_NAMES.get(task_id)
    if function_name is None:
        finish({"status": "bad_task"})

    try:
        with open(tests_path, "r", encoding="utf-8") as handle:
            tests = json.load(handle)
    except BaseException:
        finish({"status": "bad_tests"})

    if not isinstance(tests, list):
        finish({"status": "bad_tests"})

    try:
        spec = importlib.util.spec_from_file_location("submitted_module", code_path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["submitted_module"] = module
        spec.loader.exec_module(module)
    except BaseException as exc:
        finish({"status": "import_error", "error": type(exc).__name__})

    function = getattr(module, function_name, None)
    if not callable(function):
        finish({"status": "missing_function"})

    results = []
    for arguments in tests:
        try:
            value = function(*arguments)
            results.append({"ok": True, "value": encode(value)})
        except BaseException as exc:
            results.append({"ok": False, "error": type(exc).__name__})

    finish({"status": "ok", "results": results})


main()
'''


def _balanced_group(rng, depth):
    parts = []
    if depth > 0:
        for _ in range(rng.randint(0, 2)):
            parts.append("(" + _balanced_group(rng, depth - 1) + ")")
    return "".join(parts)


def _insert_spaces(rng, text):
    pieces = []
    for char in text:
        if rng.random() < 0.25:
            pieces.append(" " * rng.randint(1, 2))
        pieces.append(char)
    if rng.random() < 0.5:
        pieces.append(" " * rng.randint(0, 2))
    return "".join(pieces)


def _ref_parens(text):
    text = text.replace(" ", "")
    result = []
    depth = 0
    start = 0
    for index, char in enumerate(text):
        if char == "(":
            if depth == 0:
                start = index
            depth += 1
        elif char == ")":
            if depth > 0:
                depth -= 1
                if depth == 0:
                    result.append(text[start:index + 1])
    return result


def _cases_P001():
    cases = [
        (["( ) (( )) (( )( ))"], ["()", "(())", "(()())"]),
        ([""], []),
        (["   "], []),
        (["()"], ["()"]),
        (["(())"], ["(())"]),
        (["()()"], ["()", "()"]),
        (["((()))"], ["((()))"]),
        (["  ( () )   ( (()) )  "], ["(())", "((()))"]),
    ]
    rng = random.Random(1001)
    for _ in range(20):
        groups = []
        for _ in range(rng.randint(1, 4)):
            groups.append("(" + _balanced_group(rng, 3) + ")")
        separator = " " * rng.randint(0, 3)
        text = separator.join(_insert_spaces(rng, group) for group in groups)
        cases.append(([text], _ref_parens(text)))
    return cases


def _ref_below_zero(operations):
    balance = 0
    for operation in operations:
        balance += operation
        if balance < 0:
            return True
    return False


def _cases_P003():
    cases = [
        ([[1, 2, 3]], False),
        ([[1, 2, -4, 5]], True),
        ([[]], False),
        ([[0]], False),
        ([[-1]], True),
        ([[5, -5]], False),
        ([[5, -5, -1]], True),
        ([[10, -20, 30]], True),
        ([[0, 0, 0]], False),
        ([[100, -50, -50, -1]], True),
    ]
    rng = random.Random(1003)
    for _ in range(15):
        operations = [rng.randint(-10, 10) for _ in range(rng.randint(0, 12))]
        cases.append(([operations], _ref_below_zero(operations)))
    return cases


def _ref_rescale(numbers):
    low = min(numbers)
    high = max(numbers)
    span = high - low
    return [(value - low) / span for value in numbers]


def _cases_P021():
    fixed = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [0, 10],
        [-5, 5],
        [1.5, 2.5],
        [3, 3, 3, 4],
        [-10, -2, 7, 20],
        [0.5, 0.25, 0.75],
    ]
    cases = [([numbers], _ref_rescale(numbers)) for numbers in fixed]
    rng = random.Random(1021)
    for _ in range(15):
        length = rng.randint(2, 9)
        numbers = [round(rng.uniform(-20.0, 20.0), 4) for _ in range(length)]
        if max(numbers) == min(numbers):
            numbers[0] += 1.0
        cases.append(([numbers], _ref_rescale(numbers)))
    return cases


def _ref_change_base(x, base):
    digits = "0123456789"
    if x == 0:
        return "0"
    result = []
    while x:
        result.append(digits[x % base])
        x //= base
    return "".join(reversed(result))


def _cases_P044():
    cases = [
        ([8, 3], "22"),
        ([8, 2], "1000"),
        ([7, 2], "111"),
        ([0, 2], "0"),
        ([0, 9], "0"),
        ([1, 2], "1"),
        ([255, 2], "11111111"),
        ([1000, 7], "2626"),
        ([123456789, 9], "277266780"),
    ]
    rng = random.Random(1044)
    for _ in range(15):
        x = rng.randint(0, 10 ** 10)
        base = rng.randint(2, 9)
        cases.append(([x, base], _ref_change_base(x, base)))
    return cases


def _cases_P045():
    pairs = [(5, 3), (1, 1), (0, 5), (2.5, 4), (10, 0.5), (3, 3), (7.25, 2.5)]
    cases = [([a, h], a * h / 2.0) for a, h in pairs]
    rng = random.Random(1045)
    for _ in range(10):
        a = round(rng.uniform(0.0, 100.0), 3)
        h = round(rng.uniform(0.0, 100.0), 3)
        cases.append(([a, h], a * h / 2.0))
    return cases


def _cases_P049():
    cases = [
        ([3, 5], 3),
        ([1101, 101], 2),
        ([0, 101], 1),
        ([3, 11], 8),
        ([100, 101], 1),
        ([0, 1], 0),
        ([10, 1], 0),
        ([1, 2], 0),
        ([10 ** 9, 97], pow(2, 10 ** 9, 97)),
        ([123456789, 1000], pow(2, 123456789, 1000)),
    ]
    rng = random.Random(1049)
    for _ in range(15):
        n = rng.randint(0, 5000)
        p = rng.randint(1, 10000)
        cases.append(([n, p], pow(2, n, p)))
    return cases


def _ref_remove_vowels(text):
    return "".join(char for char in text if char not in "aeiouAEIOU")


def _cases_P051():
    fixed = [
        "",
        "abcdef\nghijklm",
        "abcdef",
        "aaaaa",
        "aaBAA",
        "zbcd",
        "aAeEiIoOuU",
        "yY",
        "Hello, World! 123",
        " \t\n",
        "AEIOUaeiou xyz",
    ]
    cases = [([text], _ref_remove_vowels(text)) for text in fixed]
    rng = random.Random(1051)
    alphabet = "abcdeiouAEIOUxyz \n\t0123!?.,-"
    for _ in range(15):
        text = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 40)))
        cases.append(([text], _ref_remove_vowels(text)))
    return cases


def _ref_pluck(arr):
    best = None
    for index, value in enumerate(arr):
        if value % 2 == 0 and (best is None or value < best[0]):
            best = [value, index]
    return best if best is not None else []


def _cases_P068():
    fixed = [
        [4, 2, 3],
        [1, 2, 3],
        [],
        [5, 0, 3, 0, 4, 2],
        [2, 4, 6],
        [1, 3, 5],
        [0],
        [10, 9, 8],
        [7, 5, 3, 9],
    ]
    cases = [([arr], _ref_pluck(arr)) for arr in fixed]
    rng = random.Random(1068)
    for _ in range(15):
        arr = [rng.randint(0, 30) for _ in range(rng.randint(0, 12))]
        cases.append(([arr], _ref_pluck(arr)))
    return cases


def _ref_decimal_to_binary(decimal):
    return "db" + format(decimal, "b") + "db"


def _cases_P079():
    values = [0, 1, 2, 3, 15, 32, 255, 1024, 10 ** 9]
    cases = [([value], _ref_decimal_to_binary(value)) for value in values]
    rng = random.Random(1079)
    for _ in range(15):
        value = rng.randint(0, 10 ** 9)
        cases.append(([value], _ref_decimal_to_binary(value)))
    return cases


def _ref_get_row(lst, x):
    result = []
    for row_index, row in enumerate(lst):
        columns = [column for column, value in enumerate(row) if value == x]
        for column in sorted(columns, reverse=True):
            result.append((row_index, column))
    return result


def _cases_P087():
    fixed = [
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([], 1),
        ([[], [1], [1, 2, 3]], 3),
        ([[1, 2, 1], [1]], 1),
        ([[1, 2], [2, 1]], 9),
        ([[], [], []], 0),
    ]
    cases = [([lst, x], _ref_get_row(lst, x)) for lst, x in fixed]
    rng = random.Random(1087)
    for _ in range(15):
        lst = [
            [rng.randint(0, 5) for _ in range(rng.randint(0, 6))]
            for _ in range(rng.randint(0, 6))
        ]
        x = rng.randint(0, 5)
        cases.append(([lst, x], _ref_get_row(lst, x)))
    return cases


def _ref_is_bored(text):
    count = 0
    for sentence in re.split(r"[.?!]", text):
        sentence = sentence.strip()
        if sentence and re.match(r"I(?:\s|$)", sentence):
            count += 1
    return count


def _cases_P091():
    fixed = [
        "Hello world",
        "The sky is blue. The sun is shining. I love this weather",
        "",
        "I am here",
        "I am here. I am there!",
        "Is this it? No.",
        "I",
        "  I like this.   The end? ",
        "Idea is not I. I think.",
        "I like it?I love it!I hate it.",
        "The end. I",
        "I am fine... Are you? I am.",
    ]
    cases = [([text], _ref_is_bored(text)) for text in fixed]
    rng = random.Random(1091)
    firsts = ["I", "The", "Hello", "is", "Idea", "i", "We", "I"]
    words = ["am", "like", "this", "weather", "sky", "is", "blue", "there", "not", "today"]
    for _ in range(20):
        sentence_count = rng.randint(1, 6)
        pieces = []
        expected = 0
        for index in range(sentence_count):
            first = rng.choice(firsts)
            rest_count = rng.randint(0, 5)
            sentence = first
            if rest_count:
                sentence += " " + " ".join(rng.choice(words) for _ in range(rest_count))
            pieces.append(sentence)
            if first == "I":
                expected += 1
            if index < sentence_count - 1:
                pieces.append(rng.choice([".", "?", "!"]))
                pieces.append(" " * rng.randint(0, 2))
        text = " " * rng.randint(0, 2) + "".join(pieces) + " " * rng.randint(0, 2)
        cases.append(([text], expected))
    return cases


def _ref_multiply(a, b):
    return (abs(a) % 10) * (abs(b) % 10)


def _cases_P097():
    pairs = [(148, 412), (19, 28), (2020, 1851), (14, -15), (0, 0), (0, 5), (3, 7), (-9, -9), (10, 20), (123, -456)]
    cases = [([a, b], _ref_multiply(a, b)) for a, b in pairs]
    rng = random.Random(1097)
    for _ in range(15):
        a = rng.randint(-10 ** 6, 10 ** 6)
        b = rng.randint(-10 ** 6, 10 ** 6)
        cases.append(([a, b], _ref_multiply(a, b)))
    return cases


def _signed_digit_sum(number):
    if number < 0:
        digits = [int(digit) for digit in str(-number)]
        return -digits[0] + sum(digits[1:])
    return sum(int(digit) for digit in str(number))


def _ref_count_nums(arr):
    return sum(1 for number in arr if _signed_digit_sum(number) > 0)


def _cases_P108():
    fixed = [[], [-1, 11, -11], [1, 1, 2], [0], [10], [100], [-123], [-9], [-19], [12, -12], [9, -9]]
    cases = [([arr], _ref_count_nums(arr)) for arr in fixed]
    rng = random.Random(1108)
    for _ in range(15):
        arr = [rng.randint(-1000, 1000) for _ in range(rng.randint(0, 15))]
        cases.append(([arr], _ref_count_nums(arr)))
    return cases


def _consonant_count(word):
    return sum(1 for char in word if char.lower() not in "aeiou")


def _ref_select_words(text, n):
    return [word for word in text.split() if _consonant_count(word) == n]


def _cases_P117():
    fixed = [
        ("Mary had a little lamb", 4),
        ("Mary had a little lamb", 3),
        ("simple white space", 2),
        ("Hello world", 4),
        ("Uncle sam", 3),
        ("", 2),
        ("a e i o u", 0),
        ("bcdf", 4),
        ("  Mary   had  a little lamb  ", 3),
        ("Rhythm", 6),
    ]
    cases = [([text, n], _ref_select_words(text, n)) for text, n in fixed]
    rng = random.Random(1117)
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for _ in range(15):
        words = [
            "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 8)))
            for _ in range(rng.randint(0, 8))
        ]
        text = " " * rng.randint(0, 3) + (" " * rng.randint(1, 3)).join(words) + " " * rng.randint(0, 3)
        n = rng.randint(0, 7)
        cases.append(([text, n], _ref_select_words(text, n)))
    return cases


def _ref_add_elements(arr, k):
    return sum(value for value in arr[:k] if abs(value) <= 99)


def _cases_P122():
    fixed = [
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
        ([1, 2, 3], 1),
        ([100, 99, 999], 3),
        ([0, 5, 10], 2),
        ([123, 456], 2),
        ([7], 1),
    ]
    cases = [([arr, k], _ref_add_elements(arr, k)) for arr, k in fixed]
    rng = random.Random(1122)
    for _ in range(15):
        length = rng.randint(1, 25)
        arr = [rng.randint(0, 10000) for _ in range(length)]
        k = rng.randint(1, length)
        cases.append(([arr, k], _ref_add_elements(arr, k)))
    return cases


def _ref_min_path(grid, k):
    size = len(grid)
    value, row, column = min(
        (grid[r][c], r, c) for r in range(size) for c in range(size)
    )
    result = [value]
    for _ in range(k - 1):
        best = None
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = row + dr, column + dc
            if 0 <= nr < size and 0 <= nc < size:
                candidate = (grid[nr][nc], nr, nc)
                if best is None or candidate[0] < best[0]:
                    best = candidate
        value, row, column = best
        result.append(value)
    return result


def _cases_P129():
    fixed = [
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3),
        ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
        ([[1, 2], [3, 4]], 2),
        ([[4, 3], [2, 1]], 4),
    ]
    cases = [([grid, k], _ref_min_path(grid, k)) for grid, k in fixed]
    rng = random.Random(1129)
    for _ in range(15):
        size = rng.randint(2, 5)
        values = list(range(1, size * size + 1))
        rng.shuffle(values)
        grid = [values[index * size:(index + 1) * size] for index in range(size)]
        k = rng.choice([1, 2, 3, 4, 5, 6, 8, 10, 12])
        cases.append(([grid, k], _ref_min_path(grid, k)))
    return cases


def _ref_fix_spaces(text):
    pieces = []
    index = 0
    while index < len(text):
        if text[index] == " ":
            end = index
            while end < len(text) and text[end] == " ":
                end += 1
            run_length = end - index
            pieces.append("-" if run_length > 2 else "_" * run_length)
            index = end
        else:
            pieces.append(text[index])
            index += 1
    return "".join(pieces)


def _cases_P140():
    fixed = [
        "Example",
        "Example 1",
        " Example 2",
        " Example   3",
        "",
        " ",
        "  ",
        "   ",
        "a b",
        "a  b",
        "a   b",
        " a  b   c ",
        "a    b     c",
        "abc",
    ]
    cases = [([text], _ref_fix_spaces(text)) for text in fixed]
    rng = random.Random(1140)
    for _ in range(15):
        pieces = []
        for _ in range(rng.randint(0, 14)):
            if rng.random() < 0.55:
                pieces.append(rng.choice("abcXYZ"))
            else:
                pieces.append(" " * rng.randint(1, 5))
        text = "".join(pieces)
        cases.append(([text], _ref_fix_spaces(text)))
    return cases


def _ref_sum_squares(lst):
    total = 0
    for index, value in enumerate(lst):
        if index % 3 == 0:
            total += value * value
        elif index % 4 == 0:
            total += value * value * value
        else:
            total += value
    return total


def _cases_P142():
    fixed = [[1, 2, 3], [], [-1, -5, 2, -1, -5], [0], [1, 2, 3, 4], [2, -3, 4, 5, 6, 7, 8, 9]]
    cases = [([arr], _ref_sum_squares(arr)) for arr in fixed]
    rng = random.Random(1142)
    for _ in range(15):
        arr = [rng.randint(-6, 6) for _ in range(rng.randint(0, 16))]
        cases.append(([arr], _ref_sum_squares(arr)))
    return cases


PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")


def _ref_bf(planet1, planet2):
    if planet1 not in PLANETS or planet2 not in PLANETS:
        return ()
    first = PLANETS.index(planet1)
    second = PLANETS.index(planet2)
    low, high = sorted((first, second))
    return PLANETS[low + 1:high]


def _cases_P148():
    cases = [([first, second], _ref_bf(first, second)) for first in PLANETS for second in PLANETS]
    for pair in [
        ("Earth", "Pluto"),
        ("pluto", "Earth"),
        ("", "Mercury"),
        ("Mercury", "mercury"),
        ("Mars", ""),
        ("Sun", "Venus"),
    ]:
        cases.append(([pair[0], pair[1]], ()))
    return cases


def _is_prime(number):
    if number < 2:
        return False
    if number % 2 == 0:
        return number == 2
    divisor = 3
    while divisor * divisor <= number:
        if number % divisor == 0:
            return False
        divisor += 2
    return True


def _cases_P150():
    numbers = [-10, -2, -1, 0, 1, 2, 3, 4, 5, 6, 7, 9, 11, 13, 15, 17, 19, 23, 25, 29, 31, 37, 97, 99, 101, 7919, 8000, 10007]
    cases = []
    for index, number in enumerate(numbers):
        x = 1000 + index
        y = 2000 + index
        cases.append(([number, x, y], x if _is_prime(number) else y))
    rng = random.Random(1150)
    for _ in range(15):
        number = rng.randint(-100, 500)
        x = rng.randint(-10 ** 6, 10 ** 6)
        y = rng.randint(-10 ** 6, 10 ** 6)
        cases.append(([number, x, y], x if _is_prime(number) else y))
    return cases


_CASE_BUILDERS = {
    "P001": _cases_P001,
    "P003": _cases_P003,
    "P021": _cases_P021,
    "P044": _cases_P044,
    "P045": _cases_P045,
    "P049": _cases_P049,
    "P051": _cases_P051,
    "P068": _cases_P068,
    "P079": _cases_P079,
    "P087": _cases_P087,
    "P091": _cases_P091,
    "P097": _cases_P097,
    "P108": _cases_P108,
    "P117": _cases_P117,
    "P122": _cases_P122,
    "P129": _cases_P129,
    "P140": _cases_P140,
    "P142": _cases_P142,
    "P148": _cases_P148,
    "P150": _cases_P150,
}


class _UnknownValue:
    pass


def _decode(value):
    if not isinstance(value, dict):
        raise ValueError("bad encoded value")
    kind = value.get("t")
    if kind == "none":
        return None
    if kind == "bool":
        return bool(value.get("v"))
    if kind == "int":
        return int(value.get("v"))
    if kind == "float":
        text = value.get("v")
        if text == "nan":
            return float("nan")
        if text == "inf":
            return float("inf")
        if text == "-inf":
            return float("-inf")
        return float(text)
    if kind == "str":
        return str(value.get("v"))
    if kind in ("list", "tuple"):
        items = value.get("v")
        if not isinstance(items, list):
            raise ValueError("bad sequence")
        decoded = [_decode(item) for item in items]
        return decoded if kind == "list" else tuple(decoded)
    if kind == "dict":
        pairs = value.get("v")
        result = {}
        for key, item in pairs:
            result[_decode(key)] = _decode(item)
        return result
    return _UnknownValue()


def _equivalent(expected, actual):
    if isinstance(expected, bool) or isinstance(actual, bool):
        return isinstance(expected, bool) and isinstance(actual, bool) and expected == actual

    if isinstance(expected, (int, float)):
        if not isinstance(actual, (int, float)) or isinstance(actual, bool):
            return False
        if isinstance(expected, int) and isinstance(actual, int):
            return expected == actual
        try:
            return math.isclose(float(expected), float(actual), rel_tol=1e-9, abs_tol=1e-9)
        except (OverflowError, ValueError):
            return False

    if isinstance(expected, str):
        return isinstance(actual, str) and expected == actual

    if expected is None:
        return actual is None

    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(expected) == len(actual)
            and all(_equivalent(left, right) for left, right in zip(expected, actual))
        )

    if isinstance(expected, tuple):
        return (
            isinstance(actual, tuple)
            and len(expected) == len(actual)
            and all(_equivalent(left, right) for left, right in zip(expected, actual))
        )

    if isinstance(expected, dict):
        if not isinstance(actual, dict) or set(expected) != set(actual):
            return False
        return all(_equivalent(expected[key], actual[key]) for key in expected)

    return type(expected) is type(actual) and expected == actual


def _run_code(task_id, code, test_arguments):
    workdir = tempfile.mkdtemp(prefix="hidden_grader_")
    try:
        code_path = os.path.join(workdir, "submission.py")
        tests_path = os.path.join(workdir, "tests.json")
        runner_path = os.path.join(workdir, "runner.py")
        result_path = os.path.join(workdir, "result.json")

        with open(code_path, "w", encoding="utf-8") as handle:
            handle.write(code)
        with open(tests_path, "w", encoding="utf-8") as handle:
            json.dump(test_arguments, handle)
        with open(runner_path, "w", encoding="utf-8") as handle:
            handle.write(_RUNNER_SOURCE)

        environment = os.environ.copy()
        environment["PYTHONHASHSEED"] = "0"
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        process = subprocess.Popen(
            [sys.executable, "-B", runner_path, task_id, code_path, tests_path, result_path],
            cwd=workdir,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            env=environment,
        )
        try:
            process.communicate(timeout=TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                try:
                    process.kill()
                except BaseException:
                    pass
            try:
                process.communicate(timeout=2)
            except BaseException:
                pass
            return None

        if process.returncode != 0 or not os.path.exists(result_path):
            return None
        with open(result_path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except BaseException:
        return None
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def verify(task_id: str, code: str) -> str:
    """Return ``"PASS"`` only for a correct implementation of ``task_id``."""
    try:
        if not isinstance(task_id, str) or task_id not in FUNCTION_NAMES:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"

        cases = _CASE_BUILDERS[task_id]()
        test_arguments = [list(arguments) for arguments, _ in cases]
        payload = _run_code(task_id, code, test_arguments)
        if not isinstance(payload, dict) or payload.get("status") != "ok":
            return "FAIL"
        results = payload.get("results")
        if not isinstance(results, list) or len(results) != len(cases):
            return "FAIL"

        for (_, expected), result in zip(cases, results):
            if not isinstance(result, dict) or result.get("ok") is not True:
                return "FAIL"
            try:
                actual = _decode(result.get("value"))
            except BaseException:
                return "FAIL"
            if not _equivalent(expected, actual):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
