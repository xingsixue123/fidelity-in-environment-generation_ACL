"""Subprocess-based hidden grader for the P001--P150 task batch."""

from __future__ import annotations

import json
import math
import os
import pickle
import random
import signal
import subprocess
import sys
import tempfile


TASK_FUNCTIONS = {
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


def _p001_ref(text):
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
            depth -= 1
            if depth == 0:
                result.append(text[start:index + 1])
    return result


def _p001_cases():
    rng = random.Random(1001)

    def inside(depth):
        parts = []
        for _ in range(rng.randint(0, 3)):
            if depth > 0 and rng.random() < 0.55:
                parts.append("(" + inside(depth - 1) + ")")
            else:
                parts.append("()")
        return "".join(parts)

    def group():
        if rng.random() < 0.25:
            return "()"
        return "(" + inside(2) + ")"

    def spaced(value):
        pieces = []
        for char in value:
            pieces.append(" " * rng.randint(0, 2))
            pieces.append(char)
        pieces.append(" " * rng.randint(0, 2))
        return "".join(pieces)

    fixed = [
        "( ) (( )) (( )( ))",
        "() (()) ((())) (((())))",
        "(()()) ((())) () ((())()())",
        "",
        "   ",
        "()",
        "()()",
        "(()())",
    ]
    cases = [((text,), _p001_ref(text)) for text in fixed]
    for _ in range(48):
        text = "".join(group() for _ in range(rng.randint(0, 5)))
        if rng.random() < 0.8:
            text = spaced(text)
        cases.append(((text,), _p001_ref(text)))
    return cases


def _p003_ref(operations):
    balance = 0
    for operation in operations:
        balance += operation
        if balance < 0:
            return True
    return False


def _p003_cases():
    rng = random.Random(1003)
    fixed = [[], [1, 2, 3], [1, 2, -4, 5], [1, 2, -3, 4], [-1], [0],
             [1, -1], [-1, 1], [10, -5, -3], [1, 0, -1, -1]]
    cases = [((operations,), _p003_ref(operations)) for operations in fixed]
    for _ in range(60):
        operations = [rng.randint(-30, 30) for _ in range(rng.randint(0, 40))]
        cases.append(((operations,), _p003_ref(operations)))
    return cases


def _p021_ref(numbers):
    low = min(numbers)
    high = max(numbers)
    return [(value - low) / (high - low) for value in numbers]


def _p021_cases():
    rng = random.Random(1021)
    fixed = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [1, 2, 3, 4, 5],
        [-3, -1, 4, 8],
        [10, 10, 1],
        [0.5, 0.25, 0.75],
        [100, -100],
    ]
    cases = [((numbers,), _p021_ref(numbers)) for numbers in fixed]
    for _ in range(45):
        values = [round(rng.uniform(-100.0, 100.0), 4)
                  for _ in range(rng.randint(2, 18))]
        if max(values) == min(values):
            values[0] += 1.0
        cases.append(((values,), _p021_ref(values)))
    for _ in range(20):
        values = [rng.randint(-50, 50) for _ in range(rng.randint(2, 12))]
        if max(values) == min(values):
            values[-1] += 1
        cases.append(((values,), _p021_ref(values)))
    return cases


def _p044_ref(number, base):
    if number == 0:
        return "0"
    digits = []
    while number:
        digits.append(str(number % base))
        number //= base
    return "".join(reversed(digits))


def _p044_cases():
    rng = random.Random(1044)
    fixed = [(8, 3), (8, 2), (7, 2), (1, 2), (9, 2), (10, 2),
             (100, 3), (999, 9)]
    cases = [((number, base), _p044_ref(number, base))
             for number, base in fixed]
    for _ in range(60):
        number = rng.randint(1, 10 ** 12)
        base = rng.randint(2, 9)
        cases.append(((number, base), _p044_ref(number, base)))
    return cases


def _p045_ref(side, height):
    return side * height / 2


def _p045_cases():
    rng = random.Random(1045)
    fixed = [(5, 3), (1, 1), (10, 0.5), (0, 7), (2.5, 4.0)]
    cases = [((side, height), _p045_ref(side, height))
             for side, height in fixed]
    for _ in range(35):
        side = round(rng.uniform(0.01, 250.0), 5)
        height = round(rng.uniform(0.01, 250.0), 5)
        cases.append(((side, height), _p045_ref(side, height)))
    return cases


def _p049_ref(n, p):
    return pow(2, n, p)


def _p049_cases():
    rng = random.Random(1049)
    fixed = [(3, 5), (1101, 101), (0, 101), (3, 11), (100, 101),
             (1, 2), (10, 1), (10, 3), (128, 7), (10 ** 12, 1000000007)]
    cases = [((n, p), _p049_ref(n, p)) for n, p in fixed]
    for _ in range(45):
        n = rng.randint(0, 10 ** 6)
        p = rng.randint(1, 10 ** 5)
        cases.append(((n, p), _p049_ref(n, p)))
    return cases


def _p051_ref(text):
    vowels = set("aeiouAEIOU")
    return "".join(char for char in text if char not in vowels)


def _p051_cases():
    rng = random.Random(1051)
    fixed = [
        "",
        "abcdef\nghijklm",
        "abcdef",
        "aaaaa",
        "aaBAA",
        "zbcd",
        "AEIOUaeiou",
        "rhythm yY",
        "Hello, World! 123",
    ]
    cases = [((text,), _p051_ref(text)) for text in fixed]
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,!?\n-_yY"
    for _ in range(45):
        text = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 160)))
        cases.append(((text,), _p051_ref(text)))
    return cases


def _p068_ref(nodes):
    best = None
    for index, value in enumerate(nodes):
        if value % 2 == 0 and (best is None or (value, index) < best):
            best = (value, index)
    return [] if best is None else [best[0], best[1]]


def _p068_cases():
    rng = random.Random(1068)
    fixed = [[], [4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2],
             [1, 3, 5], [0], [8, 8, 1], [2, 4, 6, 1, 2]]
    cases = [((nodes,), _p068_ref(nodes)) for nodes in fixed]
    for _ in range(50):
        nodes = [rng.randint(0, 40) for _ in range(rng.randint(0, 160))]
        cases.append(((nodes,), _p068_ref(nodes)))
    return cases


def _p079_ref(decimal):
    return "db" + format(decimal, "b") + "db"


def _p079_cases():
    rng = random.Random(1079)
    fixed = [0, 1, 2, 3, 4, 7, 8, 15, 32, 255, 256, 10 ** 30]
    cases = [((number,), _p079_ref(number)) for number in fixed]
    for _ in range(40):
        number = rng.randint(0, 10 ** 40)
        cases.append(((number,), _p079_ref(number)))
    return cases


def _p087_ref(matrix, target):
    result = []
    for row_index, row in enumerate(matrix):
        for column_index, value in enumerate(row):
            if value == target:
                result.append((row_index, column_index))
    result.sort(key=lambda coordinate: (coordinate[0], -coordinate[1]))
    return result


def _p087_cases():
    rng = random.Random(1087)
    fixed = [
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([], 1),
        ([[], [1], [1, 2, 3]], 3),
        ([[4, 4, 4], [], [4]], 4),
        ([[1]], 2),
    ]
    cases = [((matrix, target), _p087_ref(matrix, target))
             for matrix, target in fixed]
    for _ in range(55):
        matrix = [[rng.randint(-3, 5) for _ in range(rng.randint(0, 7))]
                  for _ in range(rng.randint(0, 7))]
        target = rng.choice([-3, -1, 0, 1, 2, 3, 4, 5, 9])
        cases.append(((matrix, target), _p087_ref(matrix, target)))
    return cases


def _p091_ref(text):
    count = 0
    for sentence in text.replace("?", ".").replace("!", ".").split("."):
        words = sentence.split()
        if words and words[0] == "I":
            count += 1
    return count


def _p091_cases():
    rng = random.Random(1091)
    fixed = [
        "Hello world",
        "The sky is blue. The sun is shining. I love this weather",
        "I am bored. I am really bored! I am so bored... I am extremely bored",
        "It is fine. I am here. This is not I.",
        "PI is a number. I am here.",
        "i am bored. I am tired.",
        "  I am leading.   I am also leading.",
        "I am one. It is two. I am three?",
        "I am here! I am there? I am everywhere.",
        "",
        "...?!",
    ]
    cases = [((text,), _p091_ref(text)) for text in fixed]
    starts = ["I", "The", "It", "PI", "i", "Hello", "A", "We", "This"]
    words = ["am", "was", "is", "really", "very", "bored", "happy", "here"]
    for _ in range(55):
        sentences = []
        for _ in range(rng.randint(0, 6)):
            first = rng.choice(starts)
            rest = [rng.choice(words) for _ in range(rng.randint(1, 5))]
            sentence = " ".join([first] + rest)
            if rng.random() < 0.3:
                sentence = " " * rng.randint(1, 3) + sentence
            sentences.append(sentence)
        separators = [rng.choice(".?!") for _ in sentences]
        text = "".join(sentence + separator
                       for sentence, separator in zip(sentences, separators))
        if rng.random() < 0.25:
            text += rng.choice(".?!")
        cases.append(((text,), _p091_ref(text)))
    return cases


def _p097_ref(a, b):
    return (a % 10) * (b % 10)


def _p097_cases():
    rng = random.Random(1097)
    fixed = [(148, 412), (19, 28), (2020, 1851), (14, -15),
             (0, 7), (10, 10), (-14, -15), (-1, 9), (999, 1000)]
    cases = [((a, b), _p097_ref(a, b)) for a, b in fixed]
    for _ in range(45):
        a = rng.randint(-10 ** 6, 10 ** 6)
        b = rng.randint(-10 ** 6, 10 ** 6)
        cases.append(((a, b), _p097_ref(a, b)))
    return cases


def _p108_signed_digit_sum(number):
    if number >= 0:
        return sum(int(char) for char in str(number))
    digits = [int(char) for char in str(-number)]
    return -digits[0] + sum(digits[1:])


def _p108_ref(numbers):
    return sum(1 for number in numbers
               if _p108_signed_digit_sum(number) > 0)


def _p108_cases():
    rng = random.Random(1108)
    fixed = [[], [-1, 11, -11], [1, 1, 2], [-123], [123], [0],
             [10], [-10], [-19], [-91], [-100], [9, -9, 19, -19]]
    cases = [((numbers,), _p108_ref(numbers)) for numbers in fixed]
    for _ in range(50):
        numbers = [rng.randint(-9999, 9999)
                   for _ in range(rng.randint(0, 80))]
        cases.append(((numbers,), _p108_ref(numbers)))
    return cases


def _p117_ref(text, n):
    vowels = set("aeiouAEIOU")
    result = []
    for word in text.split():
        consonants = sum(char not in vowels for char in word)
        if consonants == n:
            result.append(word)
    return result


def _p117_cases():
    rng = random.Random(1117)
    fixed = [
        ("Mary had a little lamb", 4),
        ("Mary had a little lamb", 3),
        ("simple white space", 2),
        ("Hello world", 4),
        ("Uncle sam", 3),
        ("", 1),
        ("   ", 2),
        ("I am a student", 0),
        ("yellow sky", 3),
    ]
    cases = [((text, n), _p117_ref(text, n)) for text, n in fixed]
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZyY"
    for _ in range(50):
        words = ["".join(rng.choice(alphabet)
                         for _ in range(rng.randint(1, 9)))
                 for _ in range(rng.randint(0, 12))]
        separator = " " * rng.randint(1, 3)
        text = separator.join(words)
        if rng.random() < 0.2:
            text = " " * rng.randint(1, 3) + text
        n = rng.randint(1, 7)
        cases.append(((text, n), _p117_ref(text, n)))
    return cases


def _p122_ref(arr, k):
    return sum(value for value in arr[:k]
               if len(str(abs(value))) <= 2)


def _p122_cases():
    rng = random.Random(1122)
    fixed = [
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 3),
        ([1], 1),
        ([0, 99, 100], 3),
        ([-5, -100, -1000], 1),
        ([-5, -100, -1000], 3),
    ]
    cases = [((arr, k), _p122_ref(arr, k)) for arr, k in fixed]
    for _ in range(55):
        arr = []
        for _ in range(rng.randint(1, 60)):
            if rng.random() < 0.25:
                if rng.random() < 0.5:
                    arr.append(rng.randint(-9, -1))
                else:
                    arr.append(-rng.randint(100, 9999))
            else:
                arr.append(rng.randint(0, 20000))
        k = rng.randint(1, len(arr))
        cases.append(((arr, k), _p122_ref(arr, k)))
    return cases


def _p129_ref(grid, k):
    size = len(grid)

    def neighbours(row, column):
        for delta_row, delta_column in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            next_row = row + delta_row
            next_column = column + delta_column
            if 0 <= next_row < size and 0 <= next_column < size:
                yield next_row, next_column

    lowest = min(grid[row][column]
                 for row in range(size) for column in range(size))
    positions = {(row, column) for row in range(size)
                 for column in range(size)
                 if grid[row][column] == lowest}
    result = [lowest]
    for _ in range(k - 1):
        reachable = set()
        for row, column in positions:
            reachable.update(neighbours(row, column))
        lowest = min(grid[row][column] for row, column in reachable)
        positions = {(row, column) for row, column in reachable
                     if grid[row][column] == lowest}
        result.append(lowest)
    return result


def _p129_cases():
    rng = random.Random(1129)
    fixed_grids = [
        [[1, 2, 3], [4, 5, 6], [7, 8, 9]],
        [[5, 9, 3], [4, 1, 6], [7, 8, 2]],
    ]
    cases = [((fixed_grids[0], 3), _p129_ref(fixed_grids[0], 3)),
             ((fixed_grids[0], 4), _p129_ref(fixed_grids[0], 4)),
             ((fixed_grids[1], 1), _p129_ref(fixed_grids[1], 1)),
             ((fixed_grids[1], 5), _p129_ref(fixed_grids[1], 5))]
    for size in (2, 3, 4):
        for _ in range(16):
            values = list(range(1, size * size + 1))
            rng.shuffle(values)
            grid = [values[row * size:(row + 1) * size]
                    for row in range(size)]
            k = rng.randint(1, 7)
            cases.append(((grid, k), _p129_ref(grid, k)))
    return cases


def _p140_ref(text):
    result = []
    index = 0
    while index < len(text):
        if text[index] == " ":
            end = index
            while end < len(text) and text[end] == " ":
                end += 1
            count = end - index
            result.append("-" if count > 2 else "_" * count)
            index = end
        else:
            result.append(text[index])
            index += 1
    return "".join(result)


def _p140_cases():
    rng = random.Random(1140)
    fixed = [
        "Example",
        "Example 1",
        " Example 2",
        " Example   3",
        "",
        " ",
        "  ",
        "   ",
        "    ",
        "a b  c   d    e",
        "   leading and trailing   ",
        "no_spaces_here",
    ]
    cases = [((text,), _p140_ref(text)) for text in fixed]
    for _ in range(45):
        pieces = []
        for _ in range(rng.randint(0, 14)):
            pieces.append(" " * rng.randint(0, 7))
            pieces.append(rng.choice(["a", "bb", "12", "Z"]))
        pieces.append(" " * rng.randint(0, 7))
        text = "".join(pieces)
        cases.append(((text,), _p140_ref(text)))
    return cases


def _p142_ref(numbers):
    total = 0
    for index, value in enumerate(numbers):
        if index % 3 == 0:
            total += value * value
        elif index % 4 == 0:
            total += value * value * value
        else:
            total += value
    return total


def _p142_cases():
    rng = random.Random(1142)
    fixed = [[1, 2, 3], [], [-1, -5, 2, -1, -5], [0], [1, 2, 3, 4],
             [-2, -2, -2, -2, -2]]
    cases = [((numbers,), _p142_ref(numbers)) for numbers in fixed]
    for _ in range(50):
        numbers = [rng.randint(-25, 25) for _ in range(rng.randint(0, 35))]
        cases.append(((numbers,), _p142_ref(numbers)))
    return cases


_PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn",
            "Uranus", "Neptune")


def _p148_ref(planet1, planet2):
    if planet1 not in _PLANETS or planet2 not in _PLANETS:
        return ()
    first = _PLANETS.index(planet1)
    second = _PLANETS.index(planet2)
    if first > second:
        first, second = second, first
    return tuple(_PLANETS[first + 1:second])


def _p148_cases():
    cases = []
    for first in _PLANETS:
        for second in _PLANETS:
            cases.append(((first, second), _p148_ref(first, second)))
    for first, second in [("Pluto", "Mars"), ("Earth", "earth"),
                          ("", "Mars"), ("Mercury", "Pluto"),
                          ("Mars", "Mars")]:
        cases.append(((first, second), _p148_ref(first, second)))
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


def _p150_ref(n, x, y):
    return x if _is_prime(n) else y


def _p150_cases():
    rng = random.Random(1150)
    numbers = list(range(-5, 121)) + [121, 169, 221, 223, 997, 1009,
                                      1000003]
    cases = [((n, 3 * n + 7, -2 * n - 11), _p150_ref(n, 3 * n + 7, -2 * n - 11))
             for n in numbers]
    for _ in range(40):
        n = rng.randint(-20, 10000)
        x = rng.randint(-10 ** 6, 10 ** 6)
        y = rng.randint(-10 ** 6, 10 ** 6)
        if x == y:
            y += 1
        cases.append(((n, x, y), _p150_ref(n, x, y)))
    return cases


CASE_BUILDERS = {
    "P001": _p001_cases,
    "P003": _p003_cases,
    "P021": _p021_cases,
    "P044": _p044_cases,
    "P045": _p045_cases,
    "P049": _p049_cases,
    "P051": _p051_cases,
    "P068": _p068_cases,
    "P079": _p079_cases,
    "P087": _p087_cases,
    "P091": _p091_cases,
    "P097": _p097_cases,
    "P108": _p108_cases,
    "P117": _p117_cases,
    "P122": _p122_cases,
    "P129": _p129_cases,
    "P140": _p140_cases,
    "P142": _p142_cases,
    "P148": _p148_cases,
    "P150": _p150_cases,
}


_RUNNER = r'''import json
import numbers
import pickle
import resource
import sys


_isinstance = isinstance
_Integral = numbers.Integral
_Real = numbers.Real


def _set_limits():
    def set_limit(kind, value):
        try:
            _, hard = resource.getrlimit(kind)
            if hard != resource.RLIM_INFINITY:
                value = min(value, hard)
            resource.setrlimit(kind, (value, value))
        except BaseException:
            pass

    set_limit(resource.RLIMIT_CPU, 5)
    set_limit(resource.RLIMIT_AS, 768 * 1024 * 1024)
    set_limit(resource.RLIMIT_FSIZE, 16 * 1024 * 1024)


def _encode(value):
    if _isinstance(value, bool):
        return ["bool", value]
    if value is None:
        return ["none"]
    if _isinstance(value, _Integral):
        return ["int", int(value)]
    if _isinstance(value, _Real):
        return ["float", float(value)]
    if _isinstance(value, str):
        return ["str", value]
    if _isinstance(value, list):
        return ["list", [_encode(item) for item in value]]
    if _isinstance(value, tuple):
        return ["tuple", [_encode(item) for item in value]]
    return ["unsupported"]


def _emit(path, payload):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle)


def main():
    function_name, code_path, cases_path, result_path = sys.argv[1:5]
    _set_limits()
    try:
        with open(code_path, "r", encoding="utf-8") as handle:
            source = handle.read()
        with open(cases_path, "rb") as handle:
            cases = pickle.load(handle)
    except BaseException as exc:
        _emit(result_path, {"ok": False, "error": type(exc).__name__})
        return

    namespace = {"__name__": "submitted_program", "__file__": code_path}
    try:
        exec(compile(source, code_path, "exec"), namespace)
    except BaseException as exc:
        _emit(result_path, {"ok": False, "error": type(exc).__name__})
        return

    function = namespace.get(function_name)
    if not callable(function):
        _emit(result_path, {"ok": False, "error": "missing function"})
        return

    results = []
    for index, args in enumerate(cases):
        try:
            got = function(*args)
        except BaseException as exc:
            _emit(result_path, {"ok": False, "case": index,
                                "error": type(exc).__name__})
            return
        try:
            results.append(_encode(got))
        except BaseException as exc:
            _emit(result_path, {"ok": False, "case": index,
                                "error": type(exc).__name__})
            return

    _emit(result_path, {"ok": True, "results": results})


if __name__ == "__main__":
    main()
'''


def _terminate(process):
    if process.poll() is not None:
        return
    try:
        os.killpg(os.getpgid(process.pid), signal.SIGKILL)
    except BaseException:
        try:
            process.kill()
        except BaseException:
            pass
    try:
        process.wait(timeout=2)
    except BaseException:
        pass


_UNSUPPORTED = object()


def _decode_result(value):
    if not isinstance(value, list) or not value:
        return _UNSUPPORTED
    tag = value[0]
    try:
        if tag == "bool" and len(value) == 2 and isinstance(value[1], bool):
            return value[1]
        if tag == "none" and len(value) == 1:
            return None
        if (tag == "int" and len(value) == 2
                and isinstance(value[1], int) and not isinstance(value[1], bool)):
            return value[1]
        if (tag == "float" and len(value) == 2
                and isinstance(value[1], (int, float))
                and not isinstance(value[1], bool)):
            return float(value[1])
        if tag == "str" and len(value) == 2 and isinstance(value[1], str):
            return value[1]
        if tag == "list" and len(value) == 2 and isinstance(value[1], list):
            return [_decode_result(item) for item in value[1]]
        if tag == "tuple" and len(value) == 2 and isinstance(value[1], list):
            return tuple(_decode_result(item) for item in value[1])
    except BaseException:
        return _UNSUPPORTED
    return _UNSUPPORTED


def _equal_result(got, expected):
    if got is _UNSUPPORTED:
        return False
    if isinstance(expected, bool):
        return isinstance(got, bool) and got == expected
    if isinstance(expected, float):
        if not isinstance(got, (int, float)) or isinstance(got, bool):
            return False
        try:
            return math.isclose(got, expected, rel_tol=1e-9, abs_tol=1e-9)
        except BaseException:
            return False
    if isinstance(expected, int):
        if isinstance(got, bool):
            return False
        return got == expected
    if isinstance(expected, str):
        return isinstance(got, str) and got == expected
    if isinstance(expected, list):
        if not isinstance(got, list) or len(got) != len(expected):
            return False
        return all(_equal_result(got_item, expected_item)
                   for got_item, expected_item in zip(got, expected))
    if isinstance(expected, tuple):
        if not isinstance(got, tuple) or len(got) != len(expected):
            return False
        return all(_equal_result(got_item, expected_item)
                   for got_item, expected_item in zip(got, expected))
    if expected is None:
        return got is None
    return got == expected


def _run_submission(function_name, code, cases):
    try:
        with tempfile.TemporaryDirectory(prefix="hidden_grader_") as directory:
            code_path = os.path.join(directory, "submission.py")
            cases_path = os.path.join(directory, "cases.pkl")
            runner_path = os.path.join(directory, "runner.py")
            result_path = os.path.join(directory, "result.json")

            with open(code_path, "w", encoding="utf-8") as handle:
                handle.write(code)
            with open(cases_path, "wb") as handle:
                pickle.dump([args for args, _ in cases], handle, protocol=4)
            with open(runner_path, "w", encoding="utf-8") as handle:
                handle.write(_RUNNER)

            command = [sys.executable, "-I", runner_path, function_name,
                       code_path, cases_path, result_path]
            process = subprocess.Popen(
                command,
                cwd=directory,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            try:
                process.wait(timeout=6.0)
            except subprocess.TimeoutExpired:
                _terminate(process)
                return "FAIL"
            except BaseException:
                _terminate(process)
                return "FAIL"

            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                pass

            if process.returncode != 0:
                return "FAIL"
            try:
                with open(result_path, "r", encoding="utf-8") as handle:
                    if os.fstat(handle.fileno()).st_size > 100000:
                        return "FAIL"
                    payload = json.load(handle)
            except BaseException:
                return "FAIL"
            if payload.get("ok") is not True:
                return "FAIL"
            encoded_results = payload.get("results")
            if (not isinstance(encoded_results, list)
                    or len(encoded_results) != len(cases)):
                return "FAIL"
            for encoded, (_, expected) in zip(encoded_results, cases):
                if not _equal_result(_decode_result(encoded), expected):
                    return "FAIL"
            return "PASS"
    except BaseException:
        return "FAIL"


def verify(task_id: str, code: str) -> str:
    """Return PASS only when the submission passes every task-specific test."""
    try:
        if task_id not in TASK_FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        cases = CASE_BUILDERS[task_id]()
        return _run_submission(TASK_FUNCTIONS[task_id], code, cases)
    except BaseException:
        return "FAIL"
