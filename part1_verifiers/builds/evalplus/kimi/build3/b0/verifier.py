"""Isolated functional verifier for the function-level tasks in this batch."""

import itertools
import json
import math
import numbers
import os
import random
import re
import resource
import signal
import subprocess
import sys
import tempfile


TASK_IDS = {
    "P001", "P003", "P021", "P044", "P045", "P049", "P051",
    "P068", "P079", "P087", "P091", "P097", "P108", "P117",
    "P122", "P129", "P140", "P142", "P148", "P150",
}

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


def _case(args, expected):
    return {"args": args, "expected": expected}


def _separate_paren_groups(text):
    groups = []
    current = []
    depth = 0
    for char in text:
        if char == " ":
            continue
        current.append(char)
        if char == "(":
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                groups.append("".join(current))
                current = []
    return groups


def _below_zero(operations):
    balance = 0
    for operation in operations:
        balance += operation
        if balance < 0:
            return True
    return False


def _rescale(numbers):
    low = min(numbers)
    high = max(numbers)
    return [(number - low) / (high - low) for number in numbers]


def _change_base(number, base):
    digits = []
    while number:
        digits.append(str(number % base))
        number //= base
    return "".join(reversed(digits))


def _signed_digit_sum(number):
    digits = str(abs(number))
    total = sum(int(digit) for digit in digits)
    if number < 0:
        total -= 2 * int(digits[0])
    return total


def _is_bored(text):
    count = 0
    for sentence in re.split(r"[.?!]", text):
        words = sentence.strip().split(maxsplit=1)
        if words and words[0] == "I":
            count += 1
    return count


def _min_path(grid, length):
    size = len(grid)
    memo = {}

    def best(row, column, remaining):
        key = (row, column, remaining)
        if key not in memo:
            value = grid[row][column]
            if remaining == 1:
                memo[key] = [value]
            else:
                neighbors = []
                for next_row, next_column in (
                    (row - 1, column), (row + 1, column),
                    (row, column - 1), (row, column + 1),
                ):
                    if 0 <= next_row < size and 0 <= next_column < size:
                        neighbors.append(best(next_row, next_column, remaining - 1))
                memo[key] = [value] + min(neighbors)
        return memo[key]

    answer = None
    for row in range(size):
        for column in range(size):
            path = best(row, column, length)
            if answer is None or path < answer:
                answer = path
    return answer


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


def _make_cases(task_id):
    rng = random.Random(20261210 + int(task_id[1:]))

    if task_id == "P001":
        inputs = [
            "", " ", "()", "(())", "()()", "( ) (( )) (( )( ))",
            "((())) ()(())", " ( ( ) )  ( ) ( ) ", "(()())(()())",
        ]
        pieces = ["()", "(())", "()()", "((()))", "(()())", "((()()))"]
        for _ in range(100):
            text = " ".join(rng.choice(pieces) for _ in range(rng.randrange(7)))
            if rng.random() < 0.5:
                text = text.replace("(", "( ").replace(")", " )")
            inputs.append(text)
        return [_case([text], _separate_paren_groups(text)) for text in inputs]

    if task_id == "P003":
        inputs = [list(values) for length in range(5)
                  for values in itertools.product([-2, -1, 0, 1, 2], repeat=length)]
        inputs.extend([
            [1] * 5000 + [-5001], [-1] + [1] * 5000,
            [0] * 5000, [100, -50, -50], [100, -50, -50, -1],
        ])
        for _ in range(100):
            inputs.append([rng.randrange(-100, 101) for _ in range(rng.randrange(100))])
        return [_case([values], _below_zero(values)) for values in inputs]

    if task_id == "P021":
        number_inputs = [
            [1.0, 2.0, 3.0, 4.0, 5.0], [1, 1, 2], [-5, 0, 5],
            [7, -2], [3.5, 3.5, 9.5, -2.5], [10**12, 10**12 + 1, 10**12 + 3],
            [-0.001, 0.0, 0.001], [5, 4, 3, 2, 1],
        ]
        for _ in range(80):
            values = [rng.randrange(-100, 101) for _ in range(rng.randrange(2, 20))]
            if min(values) == max(values):
                values[-1] += 1
            number_inputs.append(values)
        return [_case([values], _rescale(values)) for values in number_inputs]

    if task_id == "P044":
        base_numbers = [1, 2, 3, 7, 8, 9, 10, 15, 16, 31, 32, 63, 64,
                        100, 255, 256, 999, 10000, 123456789]
        pairs = [(number, base) for base in range(2, 10) for number in base_numbers]
        pairs.extend((rng.randrange(1, 10**12), rng.randrange(2, 10)) for _ in range(100))
        return [_case([number, base], _change_base(number, base)) for number, base in pairs]

    if task_id == "P045":
        pairs = [(5, 3), (0, 5), (5, 0), (0, 0), (2.5, 4), (0.1, 0.2),
                 (10**6, 10**6), (7.25, 0), (3, 2.5)]
        pairs.extend((rng.random() * 1000, rng.random() * 1000) for _ in range(80))
        pairs.append((10**100, 10**100))
        cases = []
        for side, height in pairs:
            expected = side * height / 2
            if isinstance(expected, numbers.Integral):
                expected = float(expected)
            cases.append(_case([side, height], expected))
        return cases

    if task_id == "P049":
        pairs = [(n, p) for p in [2, 3, 5, 7, 11, 100, 101, 997]
                 for n in [0, 1, 2, 3, 10, 100, 1101, 10000]]
        pairs.extend([(10**6, 101), (10**6 + 1, 997), (123456789, 1000),
                      (9876543210, 65537)])
        pairs.extend((rng.randrange(10000), rng.randrange(2, 2000)) for _ in range(80))
        return [_case([n, p], pow(2, n, p)) for n, p in pairs]

    if task_id == "P051":
        inputs = ["", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd",
                  "AEIOUaeiou", "yY", "Hello, World!", "\t\n ", "A quick brown fox"]
        alphabet = "abcdeFGHIJklmnoPQRSTuvwxYZ AEIOUaeiou\n\t,.!?0123"
        inputs.extend("".join(rng.choice(alphabet) for _ in range(rng.randrange(100)))
                      for _ in range(100))
        vowels = set("aeiouAEIOU")
        return [_case([text], "".join(c for c in text if c not in vowels)) for text in inputs]

    if task_id == "P068":
        inputs = [list(values) for length in range(5)
                  for values in itertools.product(range(5), repeat=length)]
        inputs.extend([[], [4, 2, 3], [5, 0, 3, 0, 4, 2], [1, 3, 5],
                       [2] * 10000, list(range(9999, -1, -1))])
        for _ in range(100):
            inputs.append([rng.randrange(1000) for _ in range(rng.randrange(60))])

        def reference(values):
            candidates = [(value, index) for index, value in enumerate(values) if value % 2 == 0]
            return list(min(candidates)) if candidates else []

        return [_case([values], reference(values)) for values in inputs]

    if task_id == "P079":
        inputs = list(range(257)) + [2**100, 2**100 - 1, 10**30]
        inputs.extend(rng.randrange(2**64) for _ in range(100))
        return [_case([number], "db" + format(number, "b") + "db") for number in inputs]

    if task_id == "P087":
        inputs = [
            ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
            ([], 1), ([[], [1], [1, 2, 3]], 3), ([[0, 0], [0]], 0),
            ([[-1, 2, -1], [], [2, -1]], -1), ([[1, 2], [3, 4]], 9),
        ]
        for _ in range(120):
            matrix = [[rng.randrange(-3, 5) for _ in range(rng.randrange(9))]
                      for _ in range(rng.randrange(9))]
            inputs.append((matrix, rng.randrange(-3, 5)))

        def reference(matrix, target):
            return [(row, column) for row, values in enumerate(matrix)
                    for column in range(len(values) - 1, -1, -1)
                    if values[column] == target]

        return [_case([matrix, target], reference(matrix, target)) for matrix, target in inputs]

    if task_id == "P091":
        inputs = [
            "", "Hello world", "The sky is blue. The sun is shining. I love this weather",
            "I am bored.", "I", "I!", "I am. I am?", "I am.You are!I think",
            "igloo. I'm not. Iris is here!", "  Hello.\n\tI like this.",
            ".?!I am", "You. i am", "I  am", "I\tam", "Hello I am. You are",
            "I am... You are?!I am", "   ", ".!?",
        ]
        starts = ["I am", "You are", "I think", "We are", "I", "It is", "I code"]
        for _ in range(100):
            pieces = [rng.choice(starts) for _ in range(rng.randrange(8))]
            text = ""
            for piece in pieces:
                text += rng.choice(["", " ", "\n", "\t"]) + piece + rng.choice([".", "?", "!"])
            inputs.append(text)
        return [_case([text], _is_bored(text)) for text in inputs]

    if task_id == "P097":
        values = [-1001, -101, -100, -99, -20, -19, -15, -14, -10, -9, -1,
                  0, 1, 2, 8, 9, 10, 14, 19, 28, 148, 412, 1851, 2020]
        pairs = list(itertools.product(values, repeat=2))
        pairs.extend((rng.randrange(-10**12, 10**12), rng.randrange(-10**12, 10**12))
                     for _ in range(100))
        return [_case([a, b], (abs(a) % 10) * (abs(b) % 10)) for a, b in pairs]

    if task_id == "P108":
        inputs = [[], [-1, 11, -11], [1, 1, 2], list(range(-200, 201)),
                  [0, -10, -101, -109, 100, 101, -123456789]]
        inputs.extend([rng.randrange(-10**12, 10**12) for _ in range(rng.randrange(100))]
                      for _ in range(100))
        return [_case([values], sum(_signed_digit_sum(value) > 0 for value in values))
                for values in inputs]

    if task_id == "P117":
        inputs = [
            ("Mary had a little lamb", 4), ("Mary had a little lamb", 3),
            ("simple white space", 2), ("Hello world", 4), ("Uncle sam", 3),
            ("", 1), ("a e i o u", 0), ("rhythm gypsy", 5),
            ("  Mary   had  a   little lamb ", 3), ("AeIOU x y Y", 0),
            ("a bb ccc dddd", 2), ("UPPER lower", 3),
        ]
        words = ["a", "I", "Mary", "little", "lamb", "bcd", "AeIoU", "xyz",
                 "hello", "WORLD", "sky", " rhythm ", "Uncle", "sam"]
        words = [word.strip() for word in words]
        for _ in range(120):
            text = " ".join(rng.choice(words) for _ in range(rng.randrange(12)))
            inputs.append((text, rng.randrange(9)))

        def reference(text, target):
            return [word for word in text.split()
                    if sum(char.lower() not in "aeiou" for char in word) == target]

        return [_case([text, target], reference(text, target)) for text, target in inputs]

    if task_id == "P122":
        inputs = [([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
                  ([-99, -100, 99, 100, 0, 5], 6), ([-21, 30, -100, 1000], 2),
                  ([100], 1), ([99], 1), ([-1, 1], 1)]
        for _ in range(150):
            values = [rng.randrange(-2000, 2001) for _ in range(rng.randrange(1, 40))]
            inputs.append((values, rng.randrange(1, len(values) + 1)))
        return [_case([values, k], sum(value for value in values[:k] if -100 < value < 100))
                for values, k in inputs]

    if task_id == "P129":
        inputs = [([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3),
                  ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
                  ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 8)]
        for permutation in itertools.permutations(range(1, 5)):
            grid = [list(permutation[:2]), list(permutation[2:])]
            for length in range(1, 8):
                inputs.append((grid, length))
        for size, count in [(3, 70), (4, 25), (5, 8), (6, 4)]:
            for _ in range(count):
                values = list(range(1, size * size + 1))
                rng.shuffle(values)
                grid = [values[row * size:(row + 1) * size] for row in range(size)]
                inputs.append((grid, rng.randrange(1, 13)))
        return [_case([grid, length], _min_path(grid, length)) for grid, length in inputs]

    if task_id == "P140":
        inputs = ["Example", "Example 1", " Example 2", " Example   3", "", " ",
                  "  ", "   ", "a    b", "a  b c   d    e", "\t \n", "a\tb"]
        inputs.extend("a" + " " * count + "b" for count in range(1, 12))
        alphabet = "ab CD01_\t\n"
        for _ in range(100):
            chars = []
            for _ in range(rng.randrange(60)):
                if rng.random() < 0.3:
                    chars.append(" " * rng.randrange(1, 7))
                else:
                    chars.append(rng.choice(alphabet))
            inputs.append("".join(chars))

        def reference(text):
            return re.sub(r" +", lambda match: "-" if len(match.group()) >= 3
                          else "_" * len(match.group()), text)

        return [_case([text], reference(text)) for text in inputs]

    if task_id == "P142":
        inputs = [[], [1, 2, 3], [-1, -5, 2, -1, -5], [0] * 20,
                  list(range(-20, 21)), [2] * 13]
        inputs.extend([rng.randrange(-100, 101) for _ in range(rng.randrange(60))]
                      for _ in range(120))

        def reference(values):
            total = 0
            for index, value in enumerate(values):
                if index % 3 == 0:
                    total += value * value
                elif index % 4 == 0:
                    total += value ** 3
                else:
                    total += value
            return total

        return [_case([values], reference(values)) for values in inputs]

    if task_id == "P148":
        planets = ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"]
        pairs = list(itertools.product(planets, repeat=2))
        invalid = ["Pluto", "", "earth", "Earth ", " mercury", "Sun", "Venusss"]
        pairs.extend((name, other) for name in invalid for other in planets[:3])
        pairs.extend((other, name) for name in invalid for other in planets[-3:])

        def reference(first, second):
            if first not in planets or second not in planets:
                return ()
            low, high = sorted((planets.index(first), planets.index(second)))
            return tuple(planets[low + 1:high])

        return [_case([first, second], reference(first, second)) for first, second in pairs]

    if task_id == "P150":
        inputs = list(range(-20, 301)) + [997, 991, 1009, 1024, 65537, 65536,
                                          1000003, 1000003**2, 2147483647, 4294967291]

        def reference(n, x, y):
            return x if _is_prime(n) else y

        return [_case([n, "prime-value", "other-value"],
                      reference(n, "prime-value", "other-value")) for n in inputs]

    raise ValueError("unknown task")


_RUNNER = r'''
import json
import math
import numbers
import sys


def same(actual, expected, kind):
    if kind == "float":
        return (isinstance(actual, numbers.Real) and not isinstance(actual, bool)
                and math.isfinite(float(actual))
                and math.isclose(float(actual), float(expected), rel_tol=1e-9, abs_tol=1e-9))
    if kind == "float_list":
        return (isinstance(actual, list) and len(actual) == len(expected)
                and all(same(value, wanted, "float") for value, wanted in zip(actual, expected)))
    if isinstance(expected, bool):
        return isinstance(actual, bool) and actual == expected
    if isinstance(expected, int):
        return isinstance(actual, numbers.Integral) and not isinstance(actual, bool) and actual == expected
    if isinstance(expected, float):
        return same(actual, expected, "float")
    if isinstance(expected, str):
        return isinstance(actual, str) and actual == expected
    if isinstance(expected, list):
        return (isinstance(actual, list) and len(actual) == len(expected)
                and all(same(value, wanted, "value") for value, wanted in zip(actual, expected)))
    if isinstance(expected, tuple):
        return (isinstance(actual, tuple) and len(actual) == len(expected)
                and all(same(value, wanted, "value") for value, wanted in zip(actual, expected)))
    return type(actual) is type(expected) and actual == expected


result = "FAIL"
try:
    payload = json.load(sys.stdin)
    namespace = {"__name__": "__submission__"}
    exec(compile(payload["code"], "<submission>", "exec"), namespace)
    function = namespace.get(payload["function"])
    if not callable(function):
        raise TypeError("required function is missing")
    kind = payload["kind"]
    for case in payload["cases"]:
        actual = function(*case["args"])
        expected = case["expected"]
        if kind == "coordinate_list":
            expected = [tuple(coordinate) for coordinate in expected]
        elif kind == "string_tuple":
            expected = tuple(expected)
        if not same(actual, expected, "value"):
            raise AssertionError("wrong result")
    result = "PASS"
except BaseException:
    pass
try:
    with open(sys.argv[1], "w", encoding="ascii") as output:
        output.write(result)
except BaseException:
    pass
'''


def _child_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))


def verify(task_id: str, code: str) -> str:
    """Return PASS only when the submitted function passes all task tests."""
    try:
        if task_id not in TASK_IDS or not isinstance(code, str):
            return "FAIL"
        kind = {
            "P021": "float_list", "P045": "float",
            "P087": "coordinate_list", "P148": "string_tuple",
        }.get(task_id, "value")
        payload = {
            "code": code,
            "function": FUNCTION_NAMES[task_id],
            "kind": kind,
            "cases": _make_cases(task_id),
        }
        with tempfile.TemporaryDirectory(prefix="function_verifier_") as directory:
            result_path = os.path.join(directory, "result")
            process = subprocess.Popen(
                [sys.executable, "-I", "-c", _RUNNER, result_path],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                text=True,
                start_new_session=True,
                preexec_fn=_child_limits,
            )
            try:
                process.communicate(json.dumps(payload, allow_nan=False), timeout=12)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except BaseException:
                    process.kill()
                process.communicate()
            if process.returncode != 0:
                return "FAIL"
            try:
                with open(result_path, "r", encoding="ascii") as result_file:
                    return "PASS" if result_file.read(8) == "PASS" else "FAIL"
            except BaseException:
                return "FAIL"
    except BaseException:
        return "FAIL"
