import copy
import json
import math
import os
import random
import resource
import signal
import subprocess
import sys


TASK_IDS = {
    "P001", "P003", "P021", "P044", "P045", "P049", "P051",
    "P068", "P079", "P087", "P091", "P097", "P108", "P117",
    "P122", "P129", "P140", "P142", "P148", "P150",
}


_WORKER = r'''
import copy
import json
import os
import sys


def encode(value):
    if value is None:
        return {"t": "NoneType"}
    if isinstance(value, bool):
        return {"t": "bool", "v": value}
    if isinstance(value, int):
        return {"t": "int", "v": value}
    if isinstance(value, float):
        return {"t": "float", "v": repr(value)}
    if isinstance(value, str):
        return {"t": "str", "v": value}
    if isinstance(value, list):
        return {"t": "list", "v": [encode(item) for item in value]}
    if isinstance(value, tuple):
        return {"t": "tuple", "v": [encode(item) for item in value]}
    return {"t": type(value).__name__, "v": repr(value)}


def emit(value):
    sys.__stdout__.write(json.dumps(value, allow_nan=False))
    sys.__stdout__.flush()


try:
    request = json.load(sys.stdin)
    namespace = {"__name__": "__submission__"}
    with open(os.devnull, "w") as null:
        saved_stdout = sys.stdout
        saved_stderr = sys.stderr
        sys.stdout = null
        sys.stderr = null
        try:
            exec(request["code"], namespace)
            function = namespace.get(request["function"])
            if not callable(function):
                emit({"fatal": "missing function"})
                raise SystemExit(0)
            answers = []
            for arguments in request["cases"]:
                try:
                    result = function(*copy.deepcopy(arguments))
                    answers.append({"ok": True, "v": encode(result)})
                except BaseException:
                    answers.append({"ok": False})
        finally:
            sys.stdout = saved_stdout
            sys.stderr = saved_stderr
    emit({"answers": answers})
except BaseException:
    try:
        emit({"fatal": "submission failed"})
    except BaseException:
        pass
'''


def _encode(value):
    if value is None:
        return {"t": "NoneType"}
    if isinstance(value, bool):
        return {"t": "bool", "v": value}
    if isinstance(value, int):
        return {"t": "int", "v": value}
    if isinstance(value, float):
        return {"t": "float", "v": repr(value)}
    if isinstance(value, str):
        return {"t": "str", "v": value}
    if isinstance(value, list):
        return {"t": "list", "v": [_encode(item) for item in value]}
    if isinstance(value, tuple):
        return {"t": "tuple", "v": [_encode(item) for item in value]}
    return {"t": type(value).__name__, "v": repr(value)}


def _close(actual, expected):
    if not isinstance(actual, dict) or actual.get("t") not in {"int", "float"}:
        return False
    try:
        value = actual["v"] if actual["t"] == "int" else float(actual["v"])
        return math.isfinite(float(value)) and math.isclose(
            float(value), float(expected), rel_tol=1e-9, abs_tol=1e-9
        )
    except (TypeError, ValueError, OverflowError):
        return False


def _matches(task_id, expected, answer):
    if not isinstance(answer, dict) or not answer.get("ok"):
        return False
    actual = answer.get("v")
    if task_id == "P045":
        return _close(actual, expected)
    if task_id == "P021":
        if not isinstance(actual, dict) or actual.get("t") != "list":
            return False
        values = actual.get("v")
        return (
            isinstance(values, list)
            and len(values) == len(expected)
            and all(_close(item, target) for item, target in zip(values, expected))
        )
    return actual == _encode(expected)


def _reference_separate(groups):
    compact = groups.replace(" ", "")
    result = []
    start = 0
    depth = 0
    for index, character in enumerate(compact):
        depth += 1 if character == "(" else -1
        if depth == 0:
            result.append(compact[start:index + 1])
            start = index + 1
    return result


def _reference_base(number, base):
    if number == 0:
        return "0"
    digits = []
    while number:
        number, digit = divmod(number, base)
        digits.append(str(digit))
    return "".join(reversed(digits))


def _reference_modp(exponent, modulus):
    result = 1 % modulus
    factor = 2 % modulus
    while exponent:
        if exponent & 1:
            result = result * factor % modulus
        factor = factor * factor % modulus
        exponent >>= 1
    return result


def _reference_bored(text):
    count = 0
    start = 0
    for index in range(len(text) + 1):
        if index == len(text) or text[index] in ".?!":
            sentence = text[start:index].lstrip()
            if sentence == "I" or (sentence.startswith("I") and not (sentence[1].isalnum() or sentence[1] in "_'")):
                count += 1
            start = index + 1
    return count


def _reference_signed_digit_sum(number):
    digits = [int(character) for character in str(abs(number))]
    if number < 0:
        digits[0] = -digits[0]
    return sum(digits)


def _reference_min_path(grid, length):
    size = len(grid)
    paths = {
        (row, column): [grid[row][column]]
        for row in range(size)
        for column in range(size)
    }
    for _ in range(1, length):
        following = {}
        for row in range(size):
            for column in range(size):
                candidates = []
                for next_row, next_column in (
                    (row - 1, column), (row + 1, column),
                    (row, column - 1), (row, column + 1),
                ):
                    if 0 <= next_row < size and 0 <= next_column < size:
                        candidates.append(paths[(next_row, next_column)] + [grid[row][column]])
                following[(row, column)] = min(candidates)
        paths = following
    return min(paths.values())


def _reference_spaces(text):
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
        run_length = end - index
        result.append("-" if run_length >= 3 else "_" * run_length)
        index = end
    return "".join(result)


def _reference_prime(number):
    if number < 2:
        return False
    if number % 2 == 0:
        return number == 2
    if number % 3 == 0:
        return number == 3
    divisor = 5
    while divisor * divisor <= number:
        if number % divisor == 0 or number % (divisor + 2) == 0:
            return False
        divisor += 6
    return True


def _build_cases(task_id):
    rng = random.Random(0x5EED + int(task_id[1:]))
    cases = []

    def add(arguments, expected):
        cases.append((arguments, expected))

    if task_id == "P001":
        literals = [
            "( ) (( )) (( )( ))", "", "()", "(())", "()()(())",
            "  (  ( ) ( ) )  ", "(((()))) (()())", " ( ) ( ( ) ) ",
        ]
        for text in literals:
            add([text], _reference_separate(text))

        def make_group(depth):
            pieces = []
            for _ in range(rng.randrange(1, 5)):
                if depth and rng.random() < 0.55:
                    pieces.append("(" + make_group(depth - 1) + ")")
                else:
                    pieces.append("()")
            rng.shuffle(pieces)
            return "".join(pieces)

        for _ in range(140):
            groups = [make_group(rng.randrange(1, 5)) for _ in range(rng.randrange(1, 7))]
            text = " ".join(groups)
            if rng.random() < 0.5:
                text = " " + text.replace("(", "( ").replace(")", " )") + " "
            add([text], _reference_separate(text))

    elif task_id == "P003":
        for operations in (
            [], [0], [1, 2, 3], [1, 2, -4, 5], [-1], [0, 0, 0],
            [5, -5], [5, -6], [5, -6, 100], [-1, 100], [10, -3, -7],
        ):
            running = 0
            expected = False
            for operation in operations:
                running += operation
                if running < 0:
                    expected = True
                    break
            add([operations], expected)
        for _ in range(220):
            operations = [rng.randrange(-25, 26) for _ in range(rng.randrange(0, 35))]
            running = 0
            expected = False
            for operation in operations:
                running += operation
                if running < 0:
                    expected = True
                    break
            add([operations], expected)

    elif task_id == "P021":
        literals = [
            [1.0, 2.0, 3.0, 4.0, 5.0], [2, 1], [-2.0, 0.0, 2.0],
            [3.0, 3.0, 4.0], [4.0, 3.0, 3.0], [-10.0, -3.0, -10.0, 2.0],
            [0.0, 1e-9, 2e-9], [1e6, 1e6 + 1.0, 1e6 + 2.0],
        ]
        for numbers in literals:
            low, high = min(numbers), max(numbers)
            add([numbers], [(number - low) / (high - low) for number in numbers])
        for _ in range(180):
            size = rng.randrange(2, 15)
            numbers = [rng.uniform(-1000.0, 1000.0) for _ in range(size)]
            if rng.random() < 0.35:
                numbers[rng.randrange(size)] = numbers[rng.randrange(size)]
            low, high = min(numbers), max(numbers)
            if low == high:
                numbers[-1] += 1.0
                low, high = min(numbers), max(numbers)
            add([numbers], [(number - low) / (high - low) for number in numbers])

    elif task_id == "P044":
        for number, base in ((8, 3), (8, 2), (7, 2), (0, 2), (0, 9), (1, 2), (9, 9), (10, 2)):
            add([number, base], _reference_base(number, base))
        for _ in range(180):
            number = rng.randrange(0, 10 ** rng.randrange(1, 16))
            base = rng.randrange(2, 10)
            add([number, base], _reference_base(number, base))

    elif task_id == "P045":
        for side, height in ((5, 3), (0, 0), (0, 4), (4, 0), (1, 1), (2.5, 4), (0.1, 0.2), (10**6, 3.5)):
            add([side, height], side * height / 2)
        for _ in range(180):
            side = rng.uniform(0.0, 10000.0)
            height = rng.uniform(0.0, 10000.0)
            add([side, height], side * height / 2)

    elif task_id == "P049":
        literals = [(3, 5), (1101, 101), (0, 101), (3, 11), (100, 101), (0, 1), (1, 1), (0, 2), (1, 2), (2, 1), (100000, 1000003)]
        for exponent, modulus in literals:
            add([exponent, modulus], _reference_modp(exponent, modulus))
        for _ in range(140):
            exponent = rng.randrange(0, 5001)
            modulus = rng.randrange(1, 10001)
            add([exponent, modulus], _reference_modp(exponent, modulus))
        for exponent, modulus in ((99991, 17), (100000, 2), (99999, 99991)):
            add([exponent, modulus], _reference_modp(exponent, modulus))

    elif task_id == "P051":
        literals = ["", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd", "AEIOUaeiou", "Yy", "123!? \t\n", "éàü Yy"]
        for text in literals:
            add([text], "".join(character for character in text if character not in "aeiouAEIOU"))
        alphabet = "abcdeijouAEIOUxyzXYZ0123 \n\t!?é"
        for _ in range(180):
            text = "".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 100)))
            add([text], "".join(character for character in text if character not in "aeiouAEIOU"))

    elif task_id == "P068":
        literals = [[], [1], [2], [4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2], [1, 3, 5], [8, 6, 6, 2], [0], [10**20, 2, 10**20]]
        for values in literals:
            evens = [(value, index) for index, value in enumerate(values) if value % 2 == 0]
            add([values], list(min(evens)) if evens else [])
        for _ in range(180):
            values = [rng.randrange(0, 1000) for _ in range(rng.randrange(0, 60))]
            evens = [(value, index) for index, value in enumerate(values) if value % 2 == 0]
            add([values], list(min(evens)) if evens else [])
        values = [2 * rng.randrange(0, 5000) + 1 for _ in range(9999)] + [0]
        add([values], [0, 9999])

    elif task_id == "P079":
        for number in (0, 1, 2, 3, 15, 32, 63, 64, 255, 256, 2**100, 2**100 - 1):
            add([number], "db" + _reference_base(number, 2) + "db")
        for _ in range(160):
            number = rng.randrange(0, 2**160)
            add([number], "db" + _reference_base(number, 2) + "db")

    elif task_id == "P087":
        literals = [
            ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
            ([], 1), ([[], [1], [1, 2, 3]], 3), ([[]], 0),
            ([[1, 1, 1]], 1), ([[-1, 0], [0, -1]], -1),
        ]
        for matrix, target in literals:
            expected = [(row, column) for row, values in enumerate(matrix) for column in range(len(values) - 1, -1, -1) if values[column] == target]
            add([matrix, target], expected)
        for _ in range(180):
            matrix = [[rng.randrange(-5, 6) for _ in range(rng.randrange(0, 9))] for _ in range(rng.randrange(0, 9))]
            target = rng.randrange(-5, 6)
            expected = [(row, column) for row, values in enumerate(matrix) for column in range(len(values) - 1, -1, -1) if values[column] == target]
            add([matrix, target], expected)

    elif task_id == "P091":
        literals = [
            "Hello world", "The sky is blue. The sun is shining. I love this weather",
            "", "I", "I am bored.", " I am bored!", "I?You are not.",
            "I'm not. Ill neither. I am!", "hello I am. we are?I think!",
            "i am. I\tam. I\nam!", "Wait... I am.?!I", "III. I, am. I am",
        ]
        for text in literals:
            add([text], _reference_bored(text))
        beginnings = ["I am", "I", " I'm", " Ill", "we are", " i am", " hello", "  I think", "I\tam", "I, perhaps"]
        for _ in range(180):
            sentences = [rng.choice(beginnings) + rng.choice(["", " today", " here"]) for _ in range(rng.randrange(0, 12))]
            text = ""
            for sentence in sentences:
                text += sentence + rng.choice([".", "?", "!", ""])
            add([text], _reference_bored(text))

    elif task_id == "P097":
        for left, right in ((148, 412), (19, 28), (2020, 1851), (14, -15), (0, 9), (-1, -2), (-10, 25), (10**50 + 7, -10**40 - 9)):
            add([left, right], abs(left) % 10 * (abs(right) % 10))
        for _ in range(220):
            left = rng.randrange(-10**30, 10**30)
            right = rng.randrange(-10**30, 10**30)
            add([left, right], abs(left) % 10 * (abs(right) % 10))

    elif task_id == "P108":
        literals = [[], [-1, 11, -11], [1, 1, 2], [0], [-12], [-100, -101, -102], [10, 100, 101], [-999, 999]]
        for values in literals:
            add([values], sum(_reference_signed_digit_sum(value) > 0 for value in values))
        for _ in range(200):
            values = [rng.randrange(-10**12, 10**12) for _ in range(rng.randrange(0, 70))]
            add([values], sum(_reference_signed_digit_sum(value) > 0 for value in values))

    elif task_id == "P117":
        literals = [
            ("Mary had a little lamb", 4), ("Mary had a little lamb", 3),
            ("simple white space", 2), ("Hello world", 4), ("Uncle sam", 3),
            ("", 1), ("a e I O U y", 0), ("a e I O U y", 1),
            ("  Mary   had  ", 3), ("bBb ccc dddd", 2),
        ]
        vowels = set("aeiouAEIOU")
        for text, count in literals:
            add([text, count], [word for word in text.split() if sum(character not in vowels for character in word) == count])
        alphabet = "aeioubcdfghYZ"
        for _ in range(200):
            words = ["".join(rng.choice(alphabet) for _ in range(rng.randrange(1, 15))) for _ in range(rng.randrange(0, 18))]
            text = " ".join(words)
            count = rng.randrange(0, 10)
            add([text, count], [word for word in text.split() if sum(character not in vowels for character in word) == count])

    elif task_id == "P122":
        literals = [([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), ([0], 1), ([99, 100, -99, -100, 5], 5), ([-1, -20, 300], 2), ([100, 200], 1), ([1, 2, 3], 3)]
        for values, length in literals:
            add([values, length], sum(value for value in values[:length] if -99 <= value <= 99))
        for _ in range(200):
            size = rng.randrange(1, 101)
            values = [rng.randrange(-10000, 10001) for _ in range(size)]
            if size >= 5:
                values[:5] = [0, 99, 100, -99, -100]
            length = rng.randrange(1, size + 1)
            add([values, length], sum(value for value in values[:length] if -99 <= value <= 99))

    elif task_id == "P129":
        literals = [([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3), ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1), ([[1, 2], [3, 4]], 12)]
        for grid, length in literals:
            add([grid, length], _reference_min_path(grid, length))
        for size, length in ((2, 2), (2, 7), (3, 2), (3, 8), (4, 6), (4, 9)):
            for _ in range(9):
                values = list(range(1, size * size + 1))
                rng.shuffle(values)
                grid = [values[row * size:(row + 1) * size] for row in range(size)]
                add([grid, length], _reference_min_path(grid, length))

    elif task_id == "P140":
        literals = ["Example", "Example 1", " Example 2", " Example   3", "", " ", "  ", "   ", "    ", "a  b   c    d", "a\tb\n c", "a     b"]
        for text in literals:
            add([text], _reference_spaces(text))
        for _ in range(180):
            pieces = []
            for _ in range(rng.randrange(0, 20)):
                pieces.append(rng.choice(["a", "Z", "9", "\t", " " * rng.randrange(1, 8)]))
            text = "".join(pieces)
            add([text], _reference_spaces(text))

    elif task_id == "P142":
        literals = [[1, 2, 3], [], [-1, -5, 2, -1, -5], [0], list(range(13)), [-2] * 13]
        for values in literals:
            add([values], sum(value ** 2 if index % 3 == 0 else value ** 3 if index % 4 == 0 else value for index, value in enumerate(values)))
        for _ in range(200):
            values = [rng.randrange(-30, 31) for _ in range(rng.randrange(0, 80))]
            add([values], sum(value ** 2 if index % 3 == 0 else value ** 3 if index % 4 == 0 else value for index, value in enumerate(values)))

    elif task_id == "P148":
        planets = ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"]
        for first in planets:
            for second in planets:
                left, right = sorted((planets.index(first), planets.index(second)))
                add([first, second], tuple(planets[left + 1:right]))
        for first, second in (("earth", "Mars"), ("Pluto", "Mars"), ("Earth", "Vulcan"), ("", "Earth"), ("Mercury", "mercury"), ("Sun", "Moon")):
            add([first, second], ())

    elif task_id == "P150":
        values = [-100, -7, -2, -1, 0, 1, 2, 3, 4, 5, 7, 9, 15, 21, 25, 49, 97, 121, 341, 561, 1105, 7919, 7920, 99991, 99991**2, 1000003]
        for number in values:
            add([number, "prime", "not prime"], "prime" if _reference_prime(number) else "not prime")
        for number in (2, 4, 17, 100, 101):
            add([number, number + 1000, number + 2000], number + 1000 if _reference_prime(number) else number + 2000)
        for _ in range(130):
            number = rng.randrange(-1000, 1000000)
            add([number, number, -number], number if _reference_prime(number) else -number)

    return cases


def _set_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (12, 12))
    resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024, 1024 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in TASK_IDS or not isinstance(code, str):
            return "FAIL"
        cases = _build_cases(task_id)
        request = {
            "code": code,
            "function": {
                "P001": "separate_paren_groups", "P003": "below_zero",
                "P021": "rescale_to_unit", "P044": "change_base",
                "P045": "triangle_area", "P049": "modp",
                "P051": "remove_vowels", "P068": "pluck",
                "P079": "decimal_to_binary", "P087": "get_row",
                "P091": "is_bored", "P097": "multiply",
                "P108": "count_nums", "P117": "select_words",
                "P122": "add_elements", "P129": "minPath",
                "P140": "fix_spaces", "P142": "sum_squares",
                "P148": "bf", "P150": "x_or_y",
            }[task_id],
            "cases": [arguments for arguments, _ in cases],
        }
        process = subprocess.Popen(
            [sys.executable, "-I", "-c", _WORKER],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
            preexec_fn=_set_limits,
        )
        try:
            stdout, _ = process.communicate(json.dumps(request, allow_nan=False), timeout=18)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                process.kill()
            process.communicate(timeout=2)
            return "FAIL"
        if process.returncode != 0:
            return "FAIL"
        response = json.loads(stdout)
        answers = response.get("answers")
        if not isinstance(answers, list) or len(answers) != len(cases):
            return "FAIL"
        for (_, expected), answer in zip(cases, answers):
            if not _matches(task_id, expected, answer):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
