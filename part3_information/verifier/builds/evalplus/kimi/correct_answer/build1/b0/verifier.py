"""Subprocess-based verifier for the function-level tasks in this batch."""

from __future__ import annotations

import itertools
import math
import os
import signal
import subprocess
import sys
import tempfile


TASK_IDS = (
    "P001", "P003", "P021", "P044", "P045", "P049", "P051",
    "P068", "P079", "P087", "P091", "P097", "P108", "P117",
    "P122", "P129", "P140", "P142", "P148", "P150",
)


def _min_path(grid, k):
    size = len(grid)
    positions = {
        grid[row][column]: (row, column)
        for row in range(size)
        for column in range(size)
    }
    value = 1
    path = [value]
    for _ in range(k - 1):
        row, column = positions[value]
        neighbors = []
        for row_delta, column_delta in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            next_row, next_column = row + row_delta, column + column_delta
            if 0 <= next_row < size and 0 <= next_column < size:
                neighbors.append(grid[next_row][next_column])
        value = min(neighbors)
        path.append(value)
    return path


def _build_cases():
    cases = {task_id: [] for task_id in TASK_IDS}

    paren_cases = [
        "", " ", "()", "( )", "( ) (( )) (( )( ))", "()()",
        "(()) (()()) ((()))", "((()()))()(())", " ( ( ) )  ( ) ( ) ",
        "() (()) ((())) (((())))", "(()()) ((())()) ()(())",
    ]
    for text in paren_cases:
        expected = []
        current = []
        depth = 0
        for char in text:
            if char == " ":
                continue
            current.append(char)
            depth += 1 if char == "(" else -1
            if depth == 0:
                expected.append("".join(current))
                current = []
        cases["P001"].append(((text,), expected))

    for length in range(5):
        for operations in itertools.product((-3, -1, 0, 1, 2), repeat=length):
            balance = 0
            expected = False
            for operation in operations:
                balance += operation
                if balance < 0:
                    expected = True
                    break
            cases["P003"].append(((list(operations),), expected))
    cases["P003"].append(((list(range(-50, 51)),), True))
    cases["P003"].append((([1] * 10000,), False))

    rescale_inputs = [
        [1.0, 2.0, 3.0, 4.0, 5.0], [0.0, 1.0], [2.0, 1.0],
        [-5.0, 0.0, 5.0], [-10.0, -20.0, -15.0], [3.0, 3.0],
        [7.5, 7.5, 7.5, 7.5], [0.0, 0.25, 0.5, 1.0, 1.0],
        [-1.0, -1.0, 1.0], [1e-12, 2e-12, 4e-12],
        [1e12, 1e12 + 1.0, 1e12 + 3.0], [100.0, -50.0, 25.0, 0.0],
    ]
    for numbers in rescale_inputs:
        low, high = min(numbers), max(numbers)
        if low == high:
            expected = [0.0] * len(numbers)
        else:
            expected = [(number - low) / (high - low) for number in numbers]
        cases["P021"].append(((numbers,), expected))

    for base in range(2, 10):
        for value in list(range(130)) + [255, 256, 999, 1024, 10000]:
            if value == 0:
                expected = "0"
            else:
                remaining = value
                digits = []
                while remaining:
                    digits.append(str(remaining % base))
                    remaining //= base
                expected = "".join(reversed(digits))
            cases["P044"].append(((value, base), expected))

    for side, height in [
        (5, 3), (1, 1), (2, 4), (0, 8), (8, 0), (2.5, 4.0),
        (0.1, 0.2), (1e6, 3.5), (7, 2), (3.25, 9.75),
    ]:
        cases["P045"].append(((side, height), side * height / 2))

    small_exponents = list(range(41)) + [63, 64, 65, 100, 127, 128]
    moduli = [1, 2, 3, 5, 7, 10, 11, 97, 101, 1024, 1000000007]
    for exponent in small_exponents:
        for modulus in moduli:
            cases["P049"].append(((exponent, modulus), pow(2, exponent, modulus)))
    for exponent in [1000, 1101, 10000, 100000, 1000000]:
        for modulus in [101, 1000000007]:
            cases["P049"].append(((exponent, modulus), pow(2, exponent, modulus)))

    text_cases = [
        "", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd",
        "AEIOUaeiou", "bcdfghjklmnpqrstvwxyz", "Hello, World!",
        "A quick brown fox jumps over the lazy dog.", "\n\t",
        "Umbrella UNLESS", "xyz XYZ", "a1e2i3o4u5", "rhythm",
    ]
    for text in text_cases:
        expected = "".join(char for char in text if char not in "aeiouAEIOU")
        cases["P051"].append(((text,), expected))

    for length in range(5):
        for values in itertools.product((0, 1, 2, 3, 4), repeat=length):
            evens = [value for value in values if value % 2 == 0]
            if evens:
                smallest = min(evens)
                expected = [smallest, values.index(smallest)]
            else:
                expected = []
            cases["P068"].append(((list(values),), expected))
    cases["P068"].append((([999, 1001, 8, 8, 10, 0, 0],), [0, 5]))
    cases["P068"].append(((list(range(1, 20000, 2)),), []))

    for decimal in list(range(129)) + [255, 256, 257, 1023, 1024, 4096, 1000000]:
        cases["P079"].append(((decimal,), "db" + format(decimal, "b") + "db"))

    row_inputs = [
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([], 1), ([[], [1], [1, 2, 3]], 3),
        ([[0, 0, 0], [], [0], [1, 0, 1, 0]], 0),
        ([[5, 4], [3, 2, 5], [5]], 5),
        ([[-1, 2, -1], [2, 2], []], -1),
        ([[], [], []], 9), ([[1, 2, 3]], 4),
    ]
    for matrix, target in row_inputs:
        expected = [
            (row, column)
            for row, values in enumerate(matrix)
            for column in range(len(values) - 1, -1, -1)
            if values[column] == target
        ]
        cases["P087"].append(((matrix, target), expected))

    boredom_cases = {
        "": 0,
        "I": 1,
        "Hello world": 0,
        "The sky is blue. The sun is shining. I love this weather": 1,
        "I am bored.": 1,
        "I!": 1,
        "I? Yes.": 1,
        "I\nthink. I\tam!": 2,
        "I am. You are? I think!": 2,
        "I'm happy. Ironic? I_P?": 0,
        "My I am. I x": 1,
        "I  am": 1,
        "Hello!I think?Indeed.I agree": 2,
        "I am... I still": 2,
        "Hello\nworld. \n I yes!": 1,
        "you?i no! I uppercase.": 1,
        " I am .I am?I am!": 3,
        "This is fine? Really! Yes.": 0,
    }
    standalone_i_cases = {"I", "I!", "I? Yes.", "I\nthink. I\tam!"}
    for text, expected in boredom_cases.items():
        comparison = "standalone_i" if text in standalone_i_cases else None
        cases["P091"].append(((text,), expected, comparison))

    multiplication_pairs = list(itertools.product(range(-25, 26), repeat=2))
    multiplication_pairs += [(148, 412), (19, 28), (2020, 1851), (14, -15),
                             (0, -9), (-10, -20), (10**30 + 7, -10**20 - 9)]
    for left, right in multiplication_pairs:
        cases["P097"].append(((left, right), abs(left) % 10 * (abs(right) % 10)))

    count_arrays = [
        [], [-1, 11, -11], [1, 1, 2], [0], [0, 10, -10, 100, -100],
        [-12, -21, -123, -112, -1002], [123, -123, 9, -9, 91, -91],
        list(range(-50, 51)), [99999, -99999, 10000, -10001],
    ]
    def signed_digit_sum(value):
        digits = [int(char) for char in str(abs(value))]
        if value < 0:
            digits[0] = -digits[0]
        return sum(digits)
    for values in count_arrays:
        expected = sum(signed_digit_sum(value) > 0 for value in values)
        cases["P108"].append(((values,), expected))

    word_cases = [
        ("Mary had a little lamb", 4), ("Mary had a little lamb", 3),
        ("simple white space", 2), ("Hello world", 4), ("Uncle sam", 3),
        ("", 1), ("", 0), ("a e i o u", 0), ("a e i o u", 1),
        ("rhythm MYTHS gypsy", 0), ("Yellow yoyo Yttrium", 3),
        ("B b CD cde AEIOU xyz", 0), ("B b CD cde AEIOU xyz", 1),
        ("one  two   three four", 2), ("STRing STRIng string", 4),
    ]
    consonants = set("bcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ")
    for text, count in word_cases:
        expected = [word for word in text.split()
                    if sum(char in consonants for char in word) == count]
        cases["P117"].append(((text, count), expected))

    element_cases = [
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
        ([1, 2, 3], 1), ([99, 100, -99, -100, 0, 9], 6),
        ([-1, -9, -10, -99, -100, 100], 5), ([10, 20, 30], 3),
        ([1000, -1000, 111], 3), ([5] * 100, 100),
        ([-100, 99, 98, 100], 2), ([0, 0, 0], 3),
    ]
    for values, count in element_cases:
        expected = sum(value for value in values[:count] if abs(value) < 100)
        cases["P122"].append(((values, count), expected))

    for permutation in itertools.permutations((1, 2, 3, 4)):
        grid = [list(permutation[:2]), list(permutation[2:])]
        for path_length in (1, 2, 3, 4, 7, 12):
            cases["P129"].append(((grid, path_length), _min_path(grid, path_length)))
    grids = [
        [[1, 2, 3], [4, 5, 6], [7, 8, 9]],
        [[5, 9, 3], [4, 1, 6], [7, 8, 2]],
        [[9, 8, 7], [6, 5, 4], [3, 2, 1]],
        [[2, 3, 4], [5, 1, 6], [7, 8, 9]],
        [[4, 2, 8], [3, 1, 9], [5, 6, 7]],
        [[8, 1, 5], [7, 2, 3], [6, 9, 4]],
    ]
    for grid in grids:
        for path_length in (1, 2, 3, 4, 5, 8, 15):
            cases["P129"].append(((grid, path_length), _min_path(grid, path_length)))

    space_cases = [
        "", "Example", "Example 1", " Example 2", " Example   3",
        "  ", "   ", "a    b", "a  b  c", "a   b   c", " a b ",
        "a\tb  c\nd", "four    spaces", "one two  three   four    five",
    ]
    for run_length in range(1, 7):
        space_cases.append("left" + " " * run_length + "right")
    for text in space_cases:
        pieces = []
        index = 0
        while index < len(text):
            if text[index] != " ":
                pieces.append(text[index])
                index += 1
                continue
            end = index
            while end < len(text) and text[end] == " ":
                end += 1
            run_length = end - index
            pieces.append("-" if run_length > 2 else "_" * run_length)
            index = end
        cases["P140"].append(((text,), "".join(pieces)))

    for length in range(5):
        for values in itertools.product((-2, -1, 0, 1, 2), repeat=length):
            expected = sum(
                value ** 2 if index % 3 == 0
                else value ** 3 if index % 4 == 0
                else value
                for index, value in enumerate(values)
            )
            cases["P142"].append(((list(values),), expected))
    cases["P142"].append((([1, 2, 3],), 6))
    cases["P142"].append((([-1, -5, 2, -1, -5],), -126))
    cases["P142"].append(((list(range(-20, 20)),), sum(
        value ** 2 if index % 3 == 0 else value ** 3 if index % 4 == 0 else value
        for index, value in enumerate(range(-20, 20))
    )))

    planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
    for first in planets:
        for second in planets:
            first_index, second_index = planets.index(first), planets.index(second)
            low, high = sorted((first_index, second_index))
            expected = tuple(planets[index] for index in range(low + 1, high))
            cases["P148"].append(((first, second), expected))
    for first, second in [
        ("Pluto", "Mars"), ("Earth", "pluto"), ("earth", "Mars"),
        ("", "Venus"), ("Mercury", "Mercury "), ("Sun", "Moon"),
    ]:
        cases["P148"].append(((first, second), ()))

    def is_prime(value):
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

    prime_inputs = list(range(-5, 501)) + [9973, 99991, 104729, 104730,
                                           2147483647, 2147483649]
    for number in prime_inputs:
        selected, other = ("prime-" + str(number), "composite-" + str(number))
        cases["P150"].append(((number, selected, other), selected if is_prime(number) else other))
    cases["P150"].extend([
        ((7, [1, 2], [3]), [1, 2]), ((15, {"x": 1}, {"y": 2}), {"y": 2}),
        ((2, None, 0), None), ((1, None, 0), 0),
    ])

    return cases


_WORKER = r'''
import copy
import math
import sys

SOURCE = __SOURCE__
FUNCTION_NAME = __FUNCTION_NAME__
CASES = __CASES__
TOLERANT = __TOLERANT__
SUCCESS_MARKER = __SUCCESS_MARKER__

namespace = {"__name__": "submission", "__file__": "<submission>"}
try:
    exec(compile(SOURCE, "<submission>", "exec"), namespace)
    function = namespace.get(FUNCTION_NAME)
    if not callable(function):
        raise TypeError("required function is missing")
    for case in CASES:
        args, expected = case[:2]
        actual = function(*copy.deepcopy(args))
        if len(case) == 3 and case[2] == "standalone_i":
            valid = type(actual) is int and actual == expected
        elif TOLERANT:
            if isinstance(expected, list):
                valid = (
                    isinstance(actual, list) and len(actual) == len(expected)
                    and all(isinstance(value, (int, float)) and not isinstance(value, bool)
                            and math.isfinite(float(value)) for value in actual)
                    and all(math.isclose(float(value), float(target), rel_tol=1e-9, abs_tol=1e-12)
                            for value, target in zip(actual, expected))
                )
            else:
                valid = (isinstance(actual, (int, float)) and not isinstance(actual, bool)
                         and math.isfinite(float(actual))
                         and math.isclose(float(actual), float(expected), rel_tol=1e-9, abs_tol=1e-12))
        else:
            valid = actual == expected
            if isinstance(expected, bool):
                valid = valid and type(actual) is bool
        if not valid:
            raise AssertionError("incorrect result")
except BaseException:
    sys.exit(1)
print(SUCCESS_MARKER, flush=True)
'''

_SUCCESS_MARKER = "FUNCTION_TASK_VERIFIER_SUCCESS_7f3c91"


def _run_worker(task_id, code, cases):
    source = _WORKER
    replacements = {
        "__FUNCTION_NAME__": repr({
            "P001": "separate_paren_groups", "P003": "below_zero",
            "P021": "rescale_to_unit", "P044": "change_base",
            "P045": "triangle_area", "P049": "modp", "P051": "remove_vowels",
            "P068": "pluck", "P079": "decimal_to_binary", "P087": "get_row",
            "P091": "is_bored", "P097": "multiply", "P108": "count_nums",
            "P117": "select_words", "P122": "add_elements", "P129": "minPath",
            "P140": "fix_spaces", "P142": "sum_squares", "P148": "bf",
            "P150": "x_or_y",
        }[task_id]),
        "__CASES__": repr(cases),
        "__TOLERANT__": repr(task_id in {"P021", "P045"}),
        "__SUCCESS_MARKER__": repr(_SUCCESS_MARKER),
        "__SOURCE__": repr(code),
    }
    for placeholder, value in replacements.items():
        source = source.replace(placeholder, value)

    with tempfile.TemporaryFile() as output:
        process = subprocess.Popen(
            [sys.executable, "-I", "-"],
            stdin=subprocess.PIPE,
            stdout=output,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            process.communicate(source.encode("utf-8"), timeout=8)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                process.kill()
            process.communicate()
            return False
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                process.kill()
            process.communicate()
            return False
        if process.returncode != 0:
            return False
        try:
            output.seek(max(0, output.tell() - 200))
            trailer = output.read().decode("utf-8", errors="replace")
            return trailer.rstrip().endswith(_SUCCESS_MARKER)
        except BaseException:
            return False


def verify(task_id: str, code: str) -> str:
    """Return PASS only when the submitted function passes the task's full suite."""
    try:
        if task_id not in TASK_IDS or not isinstance(code, str):
            return "FAIL"
        cases = _build_cases()[task_id]
        return "PASS" if _run_worker(task_id, code, cases) else "FAIL"
    except BaseException:
        return "FAIL"
