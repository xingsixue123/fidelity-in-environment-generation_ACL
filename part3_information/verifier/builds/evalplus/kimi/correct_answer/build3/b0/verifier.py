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


def _paren_groups(text):
    groups = []
    current = []
    depth = 0
    for character in text:
        if character == " ":
            continue
        current.append(character)
        depth += 1 if character == "(" else -1
        if depth == 0:
            groups.append("".join(current))
            current = []
    return groups


def _rescale(values):
    low = min(values)
    high = max(values)
    if low == high:
        return [0.0] * len(values)
    return [(value - low) / (high - low) for value in values]


def _change_base(value, base):
    if value == 0:
        return "0"
    digits = []
    while value:
        digits.append(str(value % base))
        value //= base
    return "".join(reversed(digits))


def _signed_digit_sum(value):
    digits = [int(character) for character in str(abs(value))]
    if value < 0:
        digits[0] = -digits[0]
    return sum(digits)


def _minimum_path(grid, length):
    size = len(grid)
    positions = [(row, column) for row in range(size) for column in range(size)]
    previous = {position: (grid[position[0]][position[1]],) for position in positions}
    for step in range(2, length + 1):
        current = {}
        for row, column in positions:
            suffixes = []
            for row_delta, column_delta in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                next_row = row + row_delta
                next_column = column + column_delta
                if 0 <= next_row < size and 0 <= next_column < size:
                    suffixes.append(previous[(next_row, next_column)])
            current[(row, column)] = (grid[row][column],) + min(suffixes)
        previous = current
    return list(min(previous.values()))


def _is_prime(value):
    if value < 2:
        return False
    if value % 2 == 0:
        return value == 2
    divisor = 3
    while divisor <= math.isqrt(value):
        if value % divisor == 0:
            return False
        divisor += 2
    return True


def _encode_expected(value):
    if isinstance(value, tuple):
        return {"__tuple__": [_encode_expected(item) for item in value]}
    if isinstance(value, list):
        return [_encode_expected(item) for item in value]
    return value


def _make_cases(task_id):
    if task_id == "P001":
        inputs = [
            "", "()", "( )", "()()", "(())", "((()))", "( ) (( )) (( )( ))",
            " ( ( ) ( ) ) ( ) ", "(()(()))", "((((())))) ((())) ()",
            "() (()) ((())) (((())))", " ( ) ( ( ) ) ( ( ( ) ) ) ",
        ]
        return [([text], _paren_groups(text)) for text in inputs]

    if task_id == "P003":
        inputs = [
            [], [0], [1, 2, 3], [1, 2, -4, 5], [-1], [1, -1], [1, -2, 100],
            [5, -10, 20, -1], [0, 0, 0], [10, -3, -7, -1],
            [100, -50, -50, 1], [-5, 100], [2, 2, -5, 1, -10],
        ]
        return [([operations], any(sum(operations[:end]) < 0 for end in range(1, len(operations) + 1))) for operations in inputs]

    if task_id == "P021":
        inputs = [
            [1.0, 2.0, 3.0, 4.0, 5.0], [0.0, 1.0], [2, 2], [2.5, 2.5, 2.5],
            [-5.0, 0.0, 5.0], [3.0, 1.0, 2.0, 1.0], [-2.5, -1.5],
            [1000000000000.0, 1000000000001.0, 1000000000002.0],
            [0.1, 0.2, 0.3], [-0.000000001, 0.0, 0.000000001],
            [7.0, -3.0, 11.0, 0.0, 11.0], [-10.0, -20.0, -15.0, -30.0],
        ]
        return [([values], _rescale(values)) for values in inputs]

    if task_id == "P044":
        values = [0, 1, 2, 7, 8, 9, 10, 31, 32, 255, 1000]
        return [([value, base], _change_base(value, base)) for base in range(2, 10) for value in values]

    if task_id == "P045":
        pairs = [(5, 3), (4, 2), (0, 10), (2.5, 4), (0.1, 0.2), (7, 0), (3.3, 6.6), (1000000, 1000000)]
        return [([side, height], side * height / 2) for side, height in pairs]

    if task_id == "P049":
        pairs = [
            (3, 5), (1101, 101), (0, 101), (3, 11), (100, 101), (0, 1),
            (1, 2), (10, 1), (17, 7), (64, 97), (1000, 1009),
            (100000, 1000000007), (12345, 2305843009213693951),
        ]
        return [([exponent, modulus], pow(2, exponent, modulus)) for exponent, modulus in pairs]

    if task_id == "P051":
        inputs = [
            "", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd",
            "AEIOUaeiou", "yY", "The quick brown fox!", "line 1\nLINE 2\tend",
            "éàü ñ 123", " rhythm ", "AaEeIiOoUuXx",
        ]
        return [([text], re.sub("[aeiouAEIOU]", "", text)) for text in inputs]

    if task_id == "P068":
        inputs = [
            [], [4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2], [1, 3, 5],
            [0], [2, 0, 2], [8, 6, 6, 4], [10000000000, 2, 10000000000],
            [1] * 10000, [10001] * 9999 + [0], list(range(9999, -1, -1)),
        ]
        expected = []
        for values in inputs:
            candidates = [(value, index) for index, value in enumerate(values) if value % 2 == 0]
            expected.append(list(min(candidates)) if candidates else [])
        return [([values], result) for values, result in zip(inputs, expected)]

    if task_id == "P079":
        values = [0, 1, 2, 3, 4, 15, 16, 31, 32, 255, 256, 1023, 1024, 2 ** 80 + 2 ** 37 + 1]
        return [([value], "db" + format(value, "b") + "db") for value in values]

    if task_id == "P087":
        inputs = [
            ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
            ([], 1), ([[], [1], [1, 2, 3]], 3),
            ([[0, -1, 0], [], [-1, -1], [2]], -1),
            ([[1, 1, 1], [1], [1, 1]], 1),
            ([[2, 4], [6, 8]], 3), ([[], [], []], 0),
            ([[5], [4, 5], [3, 4, 5], [2, 3, 4, 5]], 5),
        ]
        cases = []
        for matrix, target in inputs:
            coordinates = [(row, column) for row, values in enumerate(matrix) for column, value in enumerate(values) if value == target]
            coordinates.sort(key=lambda coordinate: (coordinate[0], -coordinate[1]))
            cases.append(([matrix, target], coordinates))
        return cases

    if task_id == "P091":
        inputs = [
            "Hello world", "The sky is blue. The sun is shining. I love this weather",
            "I am bored.", "I am bored! I am bored? You are not.",
            "Ice cream is nice. I'm happy. Island life is calm.",
            "This is I am talking about.", "  I think so.  I do too",
            "What?!I know!Really? I see.", "I  am unusual.",
            "No delimiters but I am not first", "", ".?!...!",
            "you are. i am. I AM.", "Hello.\nI wonder...\tI stop?",
        ]
        cases = []
        for text in inputs:
            count = sum(sentence.strip().startswith("I ") for sentence in re.split(r"[.?!]", text))
            cases.append(([text], count))
        return cases

    if task_id == "P097":
        pairs = [
            (148, 412), (19, 28), (2020, 1851), (14, -15), (-14, -15),
            (0, 999), (-10, 25), (7, 3), (-7, 3), (123456789, 987654321),
            (-10000000001, 20000000008), (11, 11), (100, -100),
        ]
        return [([first, second], abs(first) % 10 * (abs(second) % 10)) for first, second in pairs]

    if task_id == "P108":
        inputs = [
            [], [-1, 11, -11], [1, 1, 2], [0], [10, -10, 100, -100],
            [-12, -21, -101, -102], [12345, -12345], [9, -9, 19, -19],
            [-10000000002, 10000000000, -1000000000000000000000002],
            [2, -2, 20, -20, 22, -22], list(range(-20, 21)),
        ]
        return [([values], sum(_signed_digit_sum(value) > 0 for value in values)) for values in inputs]

    if task_id == "P117":
        inputs = [
            ("Mary had a little lamb", 4), ("Mary had a little lamb", 3),
            ("simple white space", 2), ("Hello world", 4), ("Uncle sam", 3),
            ("", 1), ("a e i o u", 0), ("AEIOU", 0), ("AEiou y Y", 1),
            ("AEiou y Y", 0), ("b C d F", 1), ("  one   two THREE  ", 1),
            ("rhythm MYTH sky", 5), ("Education Algorithm", 4),
        ]
        consonants = "bcdfghjklmnpqrstvwxyz"
        return [([text, count], [word for word in text.split() if sum(character.lower() in consonants for character in word) == count]) for text, count in inputs]

    if task_id == "P122":
        inputs = [
            ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
            ([1, 2, 3], 1), ([99, 100, -99, -100, 0], 5),
            ([100, 200], 1), ([-100, 5, 100, 6], 4),
            ([10, 20, 30, 40], 3), ([-1, -2, -3, -4], 4),
            ([1000, 2000, 7], 2), ([1000, 2000, 7], 3),
            ([0, 0, 0], 3), ([98, 99, 100, 101, -98, -99, -100, -101], 8),
        ]
        return [([values, count], sum(value for value in values[:count] if -100 < value < 100)) for values, count in inputs]

    if task_id == "P129":
        generator = random.Random(129)
        grids = [
            ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3),
            ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
            ([[4, 3], [2, 1]], 1), ([[4, 3], [2, 1]], 2),
            ([[4, 3], [2, 1]], 3), ([[4, 3], [2, 1]], 8),
            ([[1, 4], [3, 2]], 4), ([[1, 4], [3, 2]], 9),
            ([[9, 2, 7], [8, 1, 3], [6, 5, 4]], 2),
            ([[9, 2, 7], [8, 1, 3], [6, 5, 4]], 6),
        ]
        for size, length in ((3, 3), (3, 9), (4, 2), (4, 5), (4, 8), (6, 30)):
            values = list(range(1, size * size + 1))
            generator.shuffle(values)
            grid = [values[row * size:(row + 1) * size] for row in range(size)]
            grids.append((grid, length))
        return [([grid, length], _minimum_path(grid, length)) for grid, length in grids]

    if task_id == "P140":
        inputs = [
            "", "Example", "Example 1", " Example 2", " Example   3", " ",
            "  ", "   ", "    ", "a  b   c    d", "a     b", "leading   ",
            "   trailing", "a\t b\n c", "no-break space", "one_two-three",
        ]
        return [([text], re.sub(r" {3,}", "-", text).replace(" ", "_")) for text in inputs]

    if task_id == "P142":
        inputs = [
            [], [1, 2, 3], [-1, -5, 2, -1, -5], [0], [1], [2, 3, 4, 5],
            list(range(13)), [-2] * 13, [3, -4, 5, -6, 7, -8, 9, -10],
            [10, -10, 20, -20, 30, -30, 40, -40, 50, -50, 60, -60, 70],
        ]
        cases = []
        for values in inputs:
            total = sum(value ** 2 if index % 3 == 0 else value ** 3 if index % 4 == 0 else value for index, value in enumerate(values))
            cases.append(([values], total))
        return cases

    if task_id == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
        cases = []
        for first in planets:
            for second in planets:
                low = min(planets.index(first), planets.index(second))
                high = max(planets.index(first), planets.index(second))
                cases.append(([first, second], planets[low + 1:high]))
        invalid_pairs = [
            ("Pluto", "Mars"), ("Earth", "pluto"), ("earth", "Mars"),
            ("", "Venus"), ("Mercury", ""), ("Sun", "Moon"),
        ]
        cases.extend(([first, second], ()) for first, second in invalid_pairs)
        return cases

    if task_id == "P150":
        inputs = [
            (7, 34, 12), (15, 8, 5), (-7, "prime", "not"), (0, 1, 2),
            (1, 1, 2), (2, "yes", "no"), (3, "yes", "no"), (4, "yes", "no"),
            (9, 10, 20), (25, 10, 20), (49, 10, 20), (561, 10, 20),
            (97, [1], [2]), (91, [1], [2]), (99991, None, "composite"),
            (999983, "prime", "composite"), (1000003, "prime", "composite"),
            (1000005, "prime", "composite"), (2147483647, "prime", "composite"),
            (2147483645, "prime", "composite"),
        ]
        return [([number, prime_value, other_value], prime_value if _is_prime(number) else other_value) for number, prime_value, other_value in inputs]

    raise ValueError("unknown task")


_WORKER = r'''
import json
import math
import numbers
import resource
import sys


def matches(actual, expected):
    if isinstance(expected, dict) and set(expected) == {"__tuple__"}:
        wanted = expected["__tuple__"]
        return isinstance(actual, tuple) and len(actual) == len(wanted) and all(matches(a, e) for a, e in zip(actual, wanted))
    if isinstance(expected, list):
        return isinstance(actual, list) and len(actual) == len(expected) and all(matches(a, e) for a, e in zip(actual, expected))
    if isinstance(expected, bool):
        return isinstance(actual, bool) and actual == expected
    if isinstance(expected, int):
        return isinstance(actual, numbers.Integral) and not isinstance(actual, bool) and actual == expected
    if isinstance(expected, float):
        return isinstance(actual, numbers.Real) and not isinstance(actual, bool) and math.isfinite(actual) and math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9)
    if expected is None:
        return actual is None
    if isinstance(expected, str):
        return isinstance(actual, str) and actual == expected
    return type(actual) is type(expected) and actual == expected


result_path = sys.argv[1]
outcome = {"ok": False}
try:
    resource.setrlimit(resource.RLIMIT_CPU, (6, 6))
    resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024, 1024 * 1024 * 1024))
    payload = json.load(sys.stdin)
    namespace = {"__name__": "__submission__"}
    exec(compile(payload["code"], "<submission>", "exec"), namespace)
    function = namespace.get(payload["function"])
    if not callable(function):
        raise TypeError("required function is missing")
    for index, case in enumerate(payload["cases"]):
        actual = function(*case["args"])
        if not matches(actual, case["expected"]):
            outcome = {"ok": False, "case": index}
            break
    else:
        outcome = {"ok": True}
except BaseException as error:
    outcome = {"ok": False, "error": type(error).__name__}
try:
    with open(result_path, "w", encoding="utf-8") as result_file:
        json.dump(outcome, result_file)
except BaseException:
    pass
'''


def _kill_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        try:
            process.kill()
        except BaseException:
            pass


def _run_submission(task_id, code, cases):
    payload = {
        "code": code,
        "function": TASK_FUNCTIONS[task_id],
        "cases": [{"args": args, "expected": _encode_expected(expected)} for args, expected in cases],
    }
    process = None
    try:
        with tempfile.TemporaryDirectory(prefix="function_grader_") as directory:
            result_path = os.path.join(directory, "result.json")
            process = subprocess.Popen(
                [sys.executable, "-I", "-c", _WORKER, result_path],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                text=True,
                cwd=directory,
                start_new_session=True,
            )
            try:
                process.communicate(json.dumps(payload, allow_nan=False), timeout=8)
            except subprocess.TimeoutExpired:
                _kill_process_group(process)
                try:
                    process.communicate(timeout=1)
                except BaseException:
                    pass
                return {"ok": False, "error": "timeout"}
            if process.returncode != 0 or not os.path.isfile(result_path):
                return {"ok": False, "error": "worker"}
            with open(result_path, "r", encoding="utf-8") as result_file:
                raw_result = result_file.read(4097)
            if len(raw_result) > 4096:
                return {"ok": False, "error": "worker"}
            return json.loads(raw_result)
    except BaseException as error:
        if process is not None and process.poll() is None:
            _kill_process_group(process)
            try:
                process.communicate(timeout=1)
            except BaseException:
                pass
        return {"ok": False, "error": type(error).__name__}


def verify(task_id: str, code: str) -> str:
    try:
        if not isinstance(task_id, str) or task_id not in TASK_FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        result = _run_submission(task_id, code, _make_cases(task_id))
        return "PASS" if result.get("ok") is True else "FAIL"
    except BaseException:
        return "FAIL"
