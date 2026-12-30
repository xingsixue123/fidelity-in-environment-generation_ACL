import json
import math
import os
import random
import re
import signal
import subprocess
import sys
import tempfile
import textwrap

RUNNER_SOURCE = r"""
import json
import math
import os
import sys

payload_path, source_path, result_path = sys.argv[1:4]


def decode_expected(value):
    if isinstance(value, dict) and "__tuple__" in value:
        return tuple(decode_expected(item) for item in value["__tuple__"])
    if isinstance(value, list):
        return [decode_expected(item) for item in value]
    return value


def normalize(value):
    try:
        import numpy as np
        if isinstance(value, np.generic):
            value = value.item()
        elif isinstance(value, np.ndarray):
            value = value.tolist()
    except Exception:
        pass
    if isinstance(value, tuple):
        return tuple(normalize(item) for item in value)
    if isinstance(value, list):
        return [normalize(item) for item in value]
    return value


def matches(actual, expected, rel_tol, abs_tol):
    actual = normalize(actual)
    if isinstance(expected, dict) and "__tuple__" in expected:
        if not isinstance(actual, tuple):
            return False
        expected_items = expected["__tuple__"]
        return len(actual) == len(expected_items) and all(
            matches(actual_item, decode_expected(expected_item), rel_tol, abs_tol)
            for actual_item, expected_item in zip(actual, expected_items)
        )
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False
        return all(
            matches(actual_item, expected_item, rel_tol, abs_tol)
            for actual_item, expected_item in zip(actual, expected)
        )
    if isinstance(expected, float):
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            return False
        try:
            return math.isclose(float(actual), expected, rel_tol=rel_tol, abs_tol=abs_tol)
        except Exception:
            return False
    try:
        return actual == expected
    except Exception:
        return False


result = {"ok": False, "detail": "runner did not complete"}
try:
    with open(payload_path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    with open(source_path, "r", encoding="utf-8") as handle:
        source = handle.read()

    old_stdout, old_stderr = sys.stdout, sys.stderr
    try:
        with open(os.devnull, "w", encoding="utf-8") as sink:
            sys.stdout = sink
            sys.stderr = sink
            namespace = {"__name__": "__submission__", "__file__": source_path}
            try:
                exec(compile(source, source_path, "exec"), namespace, namespace)
                candidate = namespace.get(payload["function"])
                if not callable(candidate):
                    result = {"ok": False, "detail": "missing or non-callable function"}
                else:
                    result = {"ok": True, "detail": "ok"}
                    rel_tol = payload.get("rel_tol", 1e-9)
                    abs_tol = payload.get("abs_tol", 1e-12)
                    for index, test in enumerate(payload["tests"]):
                        try:
                            actual = candidate(*test["args"])
                        except BaseException as exc:
                            result = {
                                "ok": False,
                                "detail": "call %d raised %s" % (index, type(exc).__name__),
                            }
                            break
                        if not matches(actual, test["expected"], rel_tol, abs_tol):
                            result = {"ok": False, "detail": "call %d returned a wrong value" % index}
                            break
            except BaseException as exc:
                result = {"ok": False, "detail": "program load failed with %s" % type(exc).__name__}
    finally:
        sys.stdout, sys.stderr = old_stdout, old_stderr
except BaseException:
    pass

try:
    with open(result_path, "w", encoding="utf-8") as handle:
        json.dump(result, handle)
except BaseException:
    pass
"""


def _encode_expected(value):
    if isinstance(value, tuple):
        return {"__tuple__": [_encode_expected(item) for item in value]}
    if isinstance(value, list):
        return [_encode_expected(item) for item in value]
    return value


def _separate_paren_groups(text):
    groups = []
    current = []
    depth = 0
    for char in text:
        if char.isspace():
            continue
        current.append(char)
        if char == "(":
            depth += 1
        elif char == ")":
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


def _rescale_to_unit(numbers):
    low = min(numbers)
    high = max(numbers)
    return [(float(value) - low) / (high - low) for value in numbers]


def _change_base(value, base):
    if value == 0:
        return "0"
    digits = []
    while value:
        digits.append(str(value % base))
        value //= base
    return "".join(reversed(digits))


def _pluck(values):
    best = None
    for index, value in enumerate(values):
        if value % 2 == 0 and (best is None or value < best[0]):
            best = [value, index]
    return best if best is not None else []


def _decimal_to_binary(value):
    return "db" + bin(value)[2:] + "db"


def _get_row(values, target):
    result = []
    for row_index, row in enumerate(values):
        for column_index, value in enumerate(row):
            if value == target:
                result.append((row_index, column_index))
    return sorted(result, key=lambda item: (item[0], -item[1]))


def _is_bored(text):
    sentences = re.split(r"[.?!]", text)
    return sum(1 for sentence in sentences if sentence.strip().startswith("I "))


def _multiply_units(left, right):
    return (abs(left) % 10) * (abs(right) % 10)


def _signed_digit_sum(value):
    if value >= 0:
        return sum(int(char) for char in str(value))
    digits = str(value)
    return -int(digits[1]) + sum(int(char) for char in digits[2:])


def _count_nums(values):
    return sum(1 for value in values if _signed_digit_sum(value) > 0)


def _select_words(text, count):
    result = []
    for word in text.split():
        consonants = sum(1 for char in word.lower() if char in "bcdfghjklmnpqrstvwxyz")
        if consonants == count:
            result.append(word)
    return result


def _add_elements(values, k):
    return sum(value for value in values[:k] if abs(value) < 100)


def _min_path(grid, k):
    n = len(grid)
    positions = {grid[row][column]: (row, column) for row in range(n) for column in range(n)}
    row, column = positions[1]
    result = []
    for _ in range(k):
        result.append(grid[row][column])
        best = None
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = row + dr, column + dc
            if 0 <= nr < n and 0 <= nc < n:
                candidate = (grid[nr][nc], nr, nc)
                if best is None or candidate[0] < best[0]:
                    best = candidate
        if best is not None:
            _, row, column = best
    return result


def _fix_spaces(text):
    result = []
    index = 0
    while index < len(text):
        if text[index] != " ":
            result.append(text[index])
            index += 1
            continue
        end = index
        while end < len(text) and text[end] == " ":
            end += 1
        length = end - index
        result.append("-" if length >= 3 else "_" * length)
        index = end
    return "".join(result)


def _sum_squares(values):
    total = 0
    for index, value in enumerate(values):
        if index % 3 == 0:
            total += value ** 2
        elif index % 4 == 0:
            total += value ** 3
        else:
            total += value
    return total


def _between_planets(first, second):
    planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
    if first not in planets or second not in planets:
        return ()
    left = planets.index(first)
    right = planets.index(second)
    if left > right:
        left, right = right, left
    return tuple(planets[left + 1:right])


def _is_prime(value):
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


rng = random.Random(731904)


def _tests(*cases):
    return [(tuple(args), expected) for args, expected in cases]


p001_texts = [
    "",
    "( )",
    "( ) (( )) (( )( ))",
    "(()()) ((())) () ((())()())",
    "() (()) ((())) (((())))",
    "(()(())((())))",
    "()()()",
    "((()))(())()",
    " ( ( ) )   ( ) ",
    "(()())   ((()))   ()",
]
tasks = {}

tasks["P001"] = (
    "separate_paren_groups",
    _tests(*[((text,), _separate_paren_groups(text)) for text in p001_texts]),
    1e-9,
    1e-12,
)

operations_cases = [
    [],
    [0],
    [1, 2, 3],
    [1, 2, -4, 5],
    [-1],
    [5, -5],
    [2, -3, 1],
    [-1, 2],
    [10, -5, -5],
    [1, -1, -1],
    [100, -200, 150],
    [0, 0, 0, -1],
]
operations_cases += [
    [rng.randint(-12, 12) for _ in range(25)] for _ in range(8)
]
tasks["P003"] = (
    "below_zero",
    _tests(*[((case,), _below_zero(case)) for case in operations_cases]),
    1e-9,
    1e-12,
)

rescale_cases = [
    [2.0, 49.9],
    [1.0, 2.0, 3.0, 4.0, 5.0],
    [10.0, 5.0, 2.5, 0.0, -2.5, -5.0, -10.0],
    [2.0, 3.0],
    [-5.0, -2.0],
    [100.0, 100.5, 101.0],
    [1.1, 2.2, 3.3, 4.4],
]
rescale_cases += [
    [rng.uniform(-50.0, 50.0) for _ in range(8)] for _ in range(8)
]
tasks["P021"] = (
    "rescale_to_unit",
    _tests(*[((case,), _rescale_to_unit(case)) for case in rescale_cases]),
    1e-9,
    1e-9,
)

base_cases = [
    (0, 3),
    (1, 3),
    (8, 3),
    (8, 2),
    (7, 2),
    (10, 2),
    (123, 9),
    (255, 9),
    (1000, 7),
    (10 ** 20, 6),
]
base_cases += [(rng.randint(0, 10 ** 12), rng.randint(2, 9)) for _ in range(10)]
tasks["P044"] = (
    "change_base",
    _tests(*[(case, _change_base(*case)) for case in base_cases]),
    1e-9,
    1e-12,
)

triangle_cases = [
    (5, 3),
    (10.5, 3.5),
    (1, 1),
    (0, 10),
    (2.25, 4),
    (100, 0.5),
    (7, 3),
    (0.1, 0.2),
]
tasks["P045"] = (
    "triangle_area",
    _tests(*[(case, 0.5 * case[0] * case[1]) for case in triangle_cases]),
    1e-9,
    1e-9,
)

modp_cases = [
    (3, 5),
    (1101, 101),
    (0, 101),
    (3, 11),
    (100, 101),
    (0, 1),
    (19, 2),
    (1, 2),
    (10, 1000000007),
    (10 ** 18, 1),
    (10 ** 100, 101),
    (123456789, 97),
]
tasks["P049"] = (
    "modp",
    _tests(*[(case, pow(2, case[0], case[1])) for case in modp_cases]),
    1e-9,
    1e-12,
)

vowel_cases = [
    "",
    "abcdef\nghijklm",
    "abcdef",
    "aaaaa",
    "aaBAA",
    "zbcd",
    "ybcd",
    "AEIOU",
    "bcdfghjklmnpqrstvwxyz",
    "Hello, World! 123\n",
    "Yy Aa Ee Ii Oo Uu",
    "a\nb\tc",
]
vowel_cases += [
    "".join(rng.choice("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ \n\t,.-") for _ in range(30))
    for _ in range(8)
]
vowel_expected = [
    "".join(char for char in text if char not in "aeiouAEIOU") for text in vowel_cases
]
tasks["P051"] = (
    "remove_vowels",
    _tests(*[((case,), expected) for case, expected in zip(vowel_cases, vowel_expected)]),
    1e-9,
    1e-12,
)

pluck_cases = [
    [],
    [4, 2, 3],
    [1, 2, 3],
    [5, 0, 3, 0, 4, 2],
    [10000, 1, 1, 7, 1, 1],
    [1, 3, 5],
    [2, 2, 2],
    [6, 4, 2],
    [10, 8, 10000],
    [0, 0, 0],
]
pluck_cases += [[rng.randint(0, 10000) for _ in range(20)] for _ in range(8)]
tasks["P068"] = (
    "pluck",
    _tests(*[((case,), _pluck(case)) for case in pluck_cases]),
    1e-9,
    1e-12,
)

binary_cases = [0, 1, 2, 15, 32, 255, 1024, 10 ** 20]
binary_cases += [rng.randint(0, 10 ** 9) for _ in range(8)]
tasks["P079"] = (
    "decimal_to_binary",
    _tests(*[((case,), _decimal_to_binary(case)) for case in binary_cases]),
    1e-9,
    1e-12,
)

row_cases = [
    ([], 1),
    ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
    ([[], [1], [1, 2, 3]], 3),
    ([[], [1], [1, 2, 3]], 1),
    ([[1, 2, 1, 3, 1], [], [1], [4, 1, 5, 1], [2, 2, 2]], 1),
    ([[1, 2, 1, 3, 1], [], [1], [4, 1, 5, 1], [2, 2, 2]], 2),
    ([[7, 8], [9, 7, 0], [7]], 7),
    ([[1, 2], [3, 4]], 9),
]
row_cases += [
    ([[rng.randint(0, 4) for _ in range(rng.randint(0, 6))] for _ in range(rng.randint(0, 5))], rng.randint(0, 4))
    for _ in range(8)
]
tasks["P087"] = (
    "get_row",
    _tests(*[(case, _get_row(*case)) for case in row_cases]),
    1e-9,
    1e-12,
)

bored_cases = [
    "",
    "I",
    "Hello world",
    "The sky is blue. The sun is shining. I love this weather",
    "Have you ever gone skydiving before? I did it once and it was amazing.",
    "I am bored. I am tired! I am hungry? I love this.",
    "  I start after spaces.   Not I. I also start",
    "...!!??",
    "I.",
    "I like it.I do not.",
    "Not I. I am. This is I.",
]
tasks["P091"] = (
    "is_bored",
    _tests(*[((case,), _is_bored(case)) for case in bored_cases]),
    1e-9,
    1e-12,
)

multiply_cases = [
    (148, 412),
    (19, 28),
    (2020, 1851),
    (14, -15),
    (-6, -9),
    (0, 123),
    (-10, -10),
    (999, 1001),
    (123456789, 987654321),
]
multiply_cases += [(rng.randint(-10 ** 9, 10 ** 9), rng.randint(-10 ** 9, 10 ** 9)) for _ in range(10)]
tasks["P097"] = (
    "multiply",
    _tests(*[(case, _multiply_units(*case)) for case in multiply_cases]),
    1e-9,
    1e-12,
)

count_cases = [
    [],
    [-1, 11, -11],
    [1, 1, 2],
    [-1, -2, 0],
    [12, 23, 34, -45, -56, 0],
    [9, -9, 19, -19, 91],
    [-123, 123, 10, -10, 100],
    [0, 10, -10, 100, -100],
]
count_cases += [[rng.randint(-9999, 9999) for _ in range(20)] for _ in range(8)]
tasks["P108"] = (
    "count_nums",
    _tests(*[((case,), _count_nums(case)) for case in count_cases]),
    1e-9,
    1e-12,
)

word_cases = [
    ("Mary had a little lamb", 4),
    ("Mary had a little lamb", 3),
    ("simple white space", 2),
    ("Hello world", 4),
    ("Uncle sam", 3),
    ("", 0),
    ("   ", 0),
    ("aeiou bcdfgh", 0),
    ("  multiple   spaces  here ", 2),
    ("a  bb   ccc", 0),
    ("a  bb   ccc", 1),
    ("Yy zz BcD", 1),
    ("Yy zz BcD", 2),
]
tasks["P117"] = (
    "select_words",
    _tests(*[(case, _select_words(*case)) for case in word_cases]),
    1e-9,
    1e-12,
)

add_cases = [
    ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
    ([-100, -89, -77, -55, 900, -44, -22, -11], 7),
    ([-99, -88, -77, -66, -55, -44, -33, -22, -11], 5),
    ([0], 1),
    ([99, 100, -99, -100, 5], 5),
    ([1, 22, 333, -4, -55], 3),
    ([1000], 1),
    ([1, 2, 3, 4], 2),
]
add_cases += [
    ([rng.randint(-9999, 9999) for _ in range(rng.randint(1, 20))], 0)
    for _ in range(8)
]
add_cases = [
    (values, k if k else rng.randint(1, len(values))) for values, k in add_cases
]
tasks["P122"] = (
    "add_elements",
    _tests(*[(case, _add_elements(*case)) for case in add_cases]),
    1e-9,
    1e-12,
)

path_cases = [
    ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3),
    ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
    ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 2),
    ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 5),
    ([[4, 3], [1, 2]], 1),
    ([[4, 3], [1, 2]], 2),
    ([[4, 3], [1, 2]], 6),
    ([[2, 4, 9], [7, 1, 3], [5, 8, 6]], 8),
]
for size in (3, 4, 5):
    for _ in range(3):
        values = list(range(1, size * size + 1))
        rng.shuffle(values)
        grid = [values[row * size:(row + 1) * size] for row in range(size)]
        path_cases.append((grid, rng.choice((1, 2, 3, 5, 9, 15))))
tasks["P129"] = (
    "minPath",
    _tests(*[(case, _min_path(*case)) for case in path_cases]),
    1e-9,
    1e-12,
)

space_cases = [
    "Example",
    "Example 1",
    " Example 2",
    " Example   3",
    "Hey    there!",
    "Mudasir Hanif ",
    "    ",
    "  ",
    " ",
    "",
    "a  b   c    d     e",
    "  a  b  ",
]
tasks["P140"] = (
    "fix_spaces",
    _tests(*[((case,), _fix_spaces(case)) for case in space_cases]),
    1e-9,
    1e-12,
)

square_cases = [
    [1, 2, 3],
    [],
    [-1, -5, 2, -1, -5],
    [2, 4, 6],
    [0] * 12,
    [1, -2, 3, -4, 5, -6, 7, -8, 9, -10],
    [10, -3, 2, 5, -7, 4, 8, -1, 6, 12, -9, 11, -6, 13],
]
square_cases += [[rng.randint(-20, 20) for _ in range(rng.randint(0, 25))] for _ in range(8)]
tasks["P142"] = (
    "sum_squares",
    _tests(*[((case,), _sum_squares(case)) for case in square_cases]),
    1e-9,
    1e-12,
)

planet_cases = [
    ("Jupiter", "Neptune"),
    ("Earth", "Mercury"),
    ("Mercury", "Uranus"),
    ("Neptune", "Mercury"),
    ("Earth", "Earth"),
    ("Venus", "Mars"),
    ("Mars", "Venus"),
    ("Mercury", "Mercury"),
    ("Pluto", "Earth"),
    ("earth", "Mercury"),
]
planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
planet_cases += [(first, second) for first in planets for second in planets]
tasks["P148"] = (
    "bf",
    _tests(*[(case, _between_planets(*case)) for case in planet_cases]),
    1e-9,
    1e-12,
)

prime_cases = [
    (7, 34, 12),
    (15, 8, 5),
    (2, 10, 20),
    (1, 10, 20),
    (0, 10, 20),
    (-2, 0, 1),
    (3, 100, 200),
    (4, 100, 200),
    (9, 100, 200),
    (11, 100, 200),
    (25, 100, 200),
    (97, 100, 200),
]
prime_cases += [(rng.randint(-20, 300), rng.randint(-1000, 1000), rng.randint(-1000, 1000)) for _ in range(12)]
tasks["P150"] = (
    "x_or_y",
    _tests(*[(case, case[1] if _is_prime(case[0]) else case[2]) for case in prime_cases]),
    1e-9,
    1e-12,
)


def _run_submission(task_id, code):
    function_name, cases, rel_tol, abs_tol = tasks[task_id]
    payload = {
        "function": function_name,
        "rel_tol": rel_tol,
        "abs_tol": abs_tol,
        "tests": [
            {"args": list(args), "expected": _encode_expected(expected)}
            for args, expected in cases
        ],
    }
    with tempfile.TemporaryDirectory(prefix="grader_") as directory:
        payload_path = os.path.join(directory, "payload.json")
        source_path = os.path.join(directory, "submission.py")
        runner_path = os.path.join(directory, "runner.py")
        result_path = os.path.join(directory, "result.json")
        with open(payload_path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle)
        with open(source_path, "w", encoding="utf-8") as handle:
            handle.write(code)
        with open(runner_path, "w", encoding="utf-8") as handle:
            handle.write(textwrap.dedent(RUNNER_SOURCE))
        process = subprocess.Popen(
            [sys.executable, runner_path, payload_path, source_path, result_path],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            cwd=directory,
        )
        try:
            process.communicate(timeout=6.0)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except Exception:
                try:
                    process.kill()
                except Exception:
                    pass
            try:
                process.communicate(timeout=1.0)
            except Exception:
                pass
            return "FAIL"
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except Exception:
            pass
        if process.returncode != 0:
            return "FAIL"
        try:
            with open(result_path, "r", encoding="utf-8") as handle:
                result = json.load(handle)
        except Exception:
            return "FAIL"
        return "PASS" if result.get("ok") is True else "FAIL"


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in tasks or not isinstance(code, str):
            return "FAIL"
        return _run_submission(task_id, code)
    except BaseException:
        return "FAIL"
