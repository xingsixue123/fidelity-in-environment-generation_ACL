import json
import math
import os
import signal
import subprocess
import sys
import tempfile
from typing import Any


_TASK_IDS = {
    "P001", "P003", "P021", "P044", "P045", "P049", "P051",
    "P068", "P079", "P087", "P091", "P097", "P108", "P117",
    "P122", "P129", "P140", "P142", "P148", "P150",
}


_PLANETS = (
    "Mercury", "Venus", "Earth", "Mars", "Jupiter",
    "Saturn", "Uranus", "Neptune",
)

_VOWELS = frozenset("aeiouAEIOU")


def _separate_paren_groups(paren_string: str):
    result = []
    current = []
    depth = 0
    for char in paren_string:
        if char.isspace():
            continue
        current.append(char)
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                result.append("".join(current))
                current = []
    return result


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
    if low == high:
        return [0.0 for _ in numbers]
    return [(value - low) / (high - low) for value in numbers]


def _change_base(number: int, base: int):
    if number == 0:
        return "0"
    digits = []
    while number > 0:
        digits.append(str(number % base))
        number //= base
    return "".join(reversed(digits))


def _triangle_area(base, height):
    return base * height / 2.0


def _remove_vowels(text: str):
    return "".join(char for char in text if char not in _VOWELS)


def _pluck(arr):
    best = None
    for index, value in enumerate(arr):
        if value % 2 == 0 and (best is None or value < best[0]):
            best = [value, index]
    return [] if best is None else best


def _decimal_to_binary(number: int):
    return f"db{bin(number)[2:]}db"


def _get_row(lst, target):
    return sorted(
        ((row, column) for row, values in enumerate(lst)
         for column, value in enumerate(values) if value == target),
        key=lambda coordinate: (coordinate[0], -coordinate[1]),
    )


def _is_bored(sentence_text: str):
    count = 0
    part_start = 0
    length = len(sentence_text)
    for index, char in enumerate(sentence_text):
        if char in ".?!":
            part = sentence_text[part_start:index].strip()
            if part.split(maxsplit=1)[:1] == ["I"]:
                count += 1
            part_start = index + 1
    part = sentence_text[part_start:length].strip()
    if part.split(maxsplit=1)[:1] == ["I"]:
        count += 1
    return count


def _multiply(left: int, right: int):
    return (abs(left) % 10) * (abs(right) % 10)


def _signed_digit_sum(number: int):
    text = str(abs(number))
    digit_sum = sum(int(char) for char in text)
    return -digit_sum if number < 0 else digit_sum


def _count_nums(arr):
    return sum(_signed_digit_sum(number) > 0 for number in arr)


def _select_words(text: str, count: int):
    selected = []
    for word in text.split():
        word_count = sum(char.isalpha() and char not in _VOWELS for char in word)
        if word_count == count:
            selected.append(word)
    return selected


def _add_elements(arr, count: int):
    return sum(value for value in arr[:count] if abs(value) < 100)


def _min_path(grid, length: int):
    minimum = min(value for row in grid for value in row)
    if length == 1:
        return [minimum]
    row_count = len(grid)
    for row_index, row in enumerate(grid):
        for column_index, value in enumerate(row):
            if value == minimum:
                neighbors = []
                if row_index:
                    neighbors.append(grid[row_index - 1][column_index])
                if row_index + 1 < row_count:
                    neighbors.append(grid[row_index + 1][column_index])
                if column_index:
                    neighbors.append(grid[row_index][column_index - 1])
                if column_index + 1 < row_count:
                    neighbors.append(grid[row_index][column_index + 1])
                second = min(neighbors)
                return [minimum if index % 2 == 0 else second
                        for index in range(length)]
    return []


def _fix_spaces(text: str):
    result = []
    run = 0
    for char in text + "\0":
        if char == " ":
            run += 1
            continue
        if run:
            result.append("-" if run > 2 else "_" * run)
            run = 0
        if char != "\0":
            result.append(char)
    return "".join(result)


def _sum_squares(values):
    total = 0
    for index, value in enumerate(values):
        if index % 3 == 0:
            total += value * value
        elif index % 4 == 0:
            total += value * value * value
        else:
            total += value
    return total


def _bf(planet1, planet2):
    if planet1 not in _PLANETS or planet2 not in _PLANETS:
        return ()
    left = _PLANETS.index(planet1)
    right = _PLANETS.index(planet2)
    if left > right:
        left, right = right, left
    return _PLANETS[left + 1:right]


def _is_prime(number: int):
    if number < 2:
        return False
    if number < 4:
        return True
    if number % 2 == 0:
        return False
    divisor = 3
    while divisor * divisor <= number:
        if number % divisor == 0:
            return False
        divisor += 2
    return True


def _tests_for(task_id: str):
    if task_id == "P001":
        cases = [
            ("( ) (( )) (( )( ))", ["()", "(())", "(()())"]),
            ("(())", ["(())"]),
            ("  (())  ()  ", ["(())", "()"]),
            ("(()())(())", ["(()())", "(())"]),
            ("", []),
        ]
    elif task_id == "P003":
        cases = [
            ([1, 2, 3], False),
            ([1, 2, -4, 5], True),
            ([], False),
            ([1, -1], False),
            ([-2], True),
            ([5, 4, 3, 2, 1, -20], True),
        ]
    elif task_id == "P021":
        cases = [
            ([1.0, 2.0, 3.0, 4.0, 5.0], [0.0, 0.25, 0.5, 0.75, 1.0]),
            ([2, 4], [0.0, 1.0]),
            ([-1, 0, 1], [0.0, 0.5, 1.0]),
            ([3, 3, 3], [0.0, 0.0, 0.0]),
            ([10, 0, 5], [1.0, 0.0, 0.5]),
        ]
    elif task_id == "P044":
        cases = [
            (8, 3, "22"), (8, 2, "1000"), (7, 2, "111"),
            (0, 2, "0"), (1, 8, "1"), (255, 8, "377"),
            (9, 9, "10"), (100, 2, "1100100"),
        ]
    elif task_id == "P045":
        cases = [
            (5, 3, 7.5), (2, 3, 3.0), (0, 4, 0.0),
            (1.5, 4, 3.0), (10, 2.5, 12.5),
        ]
    elif task_id == "P049":
        cases = [
            (3, 5, 3), (1101, 101, 2), (0, 101, 1), (3, 11, 8),
            (100, 101, 1), (5, 1, 0), (1000000, 1000003, 250001),
            (13, 2, 0), (12, 2, 0),
        ]
    elif task_id == "P051":
        cases = [
            ("", ""), ("abcdef\nghijklm", "bcdf\nghjklm"), ("abcdef", "bcdf"),
            ("aaaaa", ""), ("aaBAA", "B"), ("zbcd", "zbcd"),
            ("AEIOUaeiou", ""), ("xyzXYZ", "xyzXYZ"),
        ]
    elif task_id == "P068":
        cases = [
            ([4, 2, 3], [2, 1]), ([1, 2, 3], [2, 1]), ([], []),
            ([5, 0, 3, 0, 4, 2], [0, 1]), ([1, 3, 5], []),
            ([7, 9, 2, 4], [2, 2]), ([0], [0, 0]),
        ]
    elif task_id == "P079":
        cases = [
            (15, "db1111db"), (32, "db100000db"), (0, "db0db"),
            (1, "db1db"), (255, "db11111111db"), (1023, "db1111111111db"),
        ]
    elif task_id == "P087":
        cases = [
            ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1,
             [(0, 0), (1, 4), (1, 0), (2, 5), (2, 0)]),
            ([], 1, []), ([[], [1], [1, 2, 3]], 3, [(2, 2)]),
            ([[2, 2], [2]], 2, [(0, 1), (0, 0), (1, 0)]),
            ([[1], [2]], 3, []),
        ]
    elif task_id == "P091":
        cases = [
            ("Hello world", 0),
            ("The sky is blue. The sun is shining. I love this weather", 1),
            ("I am here", 1), ("I.", 1), (". I am awake?", 1),
            ("I am here. I was there.", 2),
            ("You and I are friends", 0), ("I'm ready", 0), ("", 0),
        ]
    elif task_id == "P097":
        cases = [
            (148, 412, 16), (19, 28, 72), (2020, 1851, 0), (14, -15, 20),
            (-14, -15, 20), (0, 12345, 0), (9, 9, 81),
        ]
    elif task_id == "P108":
        cases = [
            ([], 0), ([-1, 11, -11], 1), ([1, 1, 2], 3), ([0], 0),
            ([-111], 0), ([101], 1), ([-101], 0), ([-1, -10, -1000], 0),
            ([10, 1, -1], 2),
        ]
    elif task_id == "P117":
        cases = [
            ("Mary had a little lamb", 4, ["little"]),
            ("Mary had a little lamb", 3, ["Mary", "lamb"]),
            ("simple white space", 2, []),
            ("Hello world", 4, ["world"]),
            ("Uncle sam", 3, ["Uncle"]), ("", 0, []),
            ("   a   to   the   ", 1, ["to"]),
            ("AEIOU bcdf", 4, ["bcdf"]),
        ]
    elif task_id == "P122":
        cases = [
            ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4, 24),
            ([111, 121, 3, 4000, 5, 6], 4, 3),
            ([-99, 100, 99], 3, 0),
            ([1, 2, 3], 3, 6), ([-100, 99], 2, 99),
        ]
    elif task_id == "P129":
        cases = [
            ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3, [1, 2, 1]),
            ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1, [1]),
            ([[1, 2], [3, 4]], 2, [1, 2]),
            ([[4, 1], [3, 2]], 3, [1, 2, 1]),
            ([[6, 4, 2], [1, 8, 3], [5, 7, 9]], 5, [1, 5, 1, 5, 1]),
            ([[16, 2, 3, 13], [5, 11, 10, 8], [9, 7, 6, 12], [4, 14, 15, 1]], 4,
             [1, 12, 1, 12]),
        ]
    elif task_id == "P140":
        cases = [
            ("Example", "Example"), ("Example 1", "Example_1"),
            (" Example 2", "_Example_2"), (" Example   3", "_Example-3"),
            ("a  b", "a__b"), ("a    b", "a-b"),
            ("a     b", "a-b"), (" ", "_"), ("   ", "-"),
        ]
    elif task_id == "P142":
        cases = [
            ([1, 2, 3], 6), ([], 0), ([-1, -5, 2, -1, -5], -126),
            ([2, 1, 1, 2, 1], 11), ([2] + [0] * 12, 4),
            ([0] * 13, 0), ([-1] * 13, -3),
        ]
    elif task_id == "P148":
        cases = [
            ("Jupiter", "Neptune", ("Saturn", "Uranus")),
            ("Earth", "Mercury", ("Venus",)),
            ("Mercury", "Uranus", ("Venus", "Earth", "Mars", "Jupiter", "Saturn")),
            ("Mercury", "Neptune", ("Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus")),
            ("Pluto", "Mars", ()), ("Mars", "Pluto", ()), ("Mars", "Mars", ()),
        ]
    elif task_id == "P150":
        cases = [
            (7, 34, 12, 34), (15, 8, 5, 5), (2, "prime", "not", "prime"),
            (1, "prime", "not", "not"), (0, "prime", "not", "not"),
            (-7, "prime", "not", "not"), (7919, 1, 2, 1), (7917, 1, 2, 2),
        ]
    else:
        cases = []
    return [{"input": case[:-1], "expected": case[-1]} for case in cases]


def _encode_expected(value: Any):
    if isinstance(value, tuple):
        return {"__tuple__": [_encode_expected(item) for item in value]}
    if isinstance(value, list):
        return [_encode_expected(item) for item in value]
    return value


def _decode_actual(value: Any):
    if isinstance(value, dict) and "__tuple__" in value:
        return tuple(_decode_actual(item) for item in value["__tuple__"])
    if isinstance(value, dict) and "__repr__" in value:
        return value["__repr__"]
    if isinstance(value, list):
        return [_decode_actual(item) for item in value]
    return value


_RUNNER_SOURCE = r'''import json
import sys


def serialize(value):
    if isinstance(value, tuple):
        return {"__tuple__": [serialize(item) for item in value]}
    if isinstance(value, list):
        return [serialize(item) for item in value]
    if isinstance(value, bool) or value is None or isinstance(value, (str, int, float)):
        return value
    try:
        return [serialize(item) for item in value]
    except TypeError:
        return {"__repr__": repr(value)}


def main():
    code_path, output_path = sys.argv[1], sys.argv[2]
    cases = json.load(sys.stdin)
    response = {"ok": False, "results": [], "error": "unknown"}
    try:
        with open(code_path, "r", encoding="utf-8") as source_file:
            source = source_file.read()
        namespace = {"__name__": "__submitted__", "__file__": code_path}
        try:
            compiled = compile(source, code_path, "exec")
        except BaseException as error:
            response["error"] = f"compile: {type(error).__name__}: {error}"
        else:
            try:
                exec(compiled, namespace)
                function = namespace.get(sys.argv[3])
                if not callable(function):
                    response["error"] = "missing function"
                else:
                    results = []
                    for case in cases:
                        try:
                            result = function(*case["input"])
                            results.append({"value": serialize(result), "error": None})
                        except BaseException as error:
                            results.append({"value": None, "error": f"{type(error).__name__}: {error}"})
                    response = {"ok": True, "results": results, "error": None}
            except BaseException as error:
                response["error"] = f"import: {type(error).__name__}: {error}"
    except BaseException as error:
        response["error"] = f"driver: {type(error).__name__}: {error}"
    with open(output_path, "w", encoding="utf-8") as output_file:
        json.dump(response, output_file, separators=(",", ":"))


if __name__ == "__main__":
    main()
'''


def _limit_resources():
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
        resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024, 1024 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
    except Exception:
        pass


def _values_equal(actual: Any, expected: Any):
    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            return False
        return math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-12)
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(
            _values_equal(left, right) for left, right in zip(actual, expected)
        )
    return actual == expected


def _run_submission(task_id: str, code: str):
    function_name = {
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
    }[task_id]
    cases = _tests_for(task_id)
    output_path = None
    process = None
    try:
        with tempfile.TemporaryDirectory(prefix="function_grader_") as directory:
            runner_path = os.path.join(directory, "runner.py")
            code_path = os.path.join(directory, "submission.py")
            output_path = os.path.join(directory, "result.json")
            with open(runner_path, "w", encoding="utf-8") as file_handle:
                file_handle.write(_RUNNER_SOURCE)
            with open(code_path, "w", encoding="utf-8") as file_handle:
                file_handle.write(code)
            try:
                process = subprocess.Popen(
                    [sys.executable, "-I", runner_path, code_path, output_path, function_name],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                    preexec_fn=_limit_resources,
                )
                payload = json.dumps(cases, separators=(",", ":")).encode("utf-8")
                process.communicate(payload, timeout=6.0)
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
                return False, "timeout"
            except Exception as error:
                if process is not None and process.poll() is None:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except Exception:
                        try:
                            process.kill()
                        except Exception:
                            pass
                return False, f"runner: {type(error).__name__}"
            try:
                with open(output_path, "r", encoding="utf-8") as file_handle:
                    response = json.load(file_handle)
            except Exception:
                return False, "no result"
            if not response.get("ok"):
                return False, response.get("error") or "submission error"
            results = response.get("results")
            if not isinstance(results, list) or len(results) != len(cases):
                return False, "bad result count"
            for index, (case, result) in enumerate(zip(cases, results)):
                if result.get("error") is not None:
                    return False, f"case {index}: {result['error']}"
                actual = _decode_actual(result.get("value"))
                expected = _decode_actual(_encode_expected(case["expected"]))
                if not _values_equal(actual, expected):
                    return False, f"case {index}: wrong answer"
            return True, "ok"
    except Exception as error:
        return False, f"grader: {type(error).__name__}"


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in _TASK_IDS or not isinstance(code, str):
            return "FAIL"
        passed, _ = _run_submission(task_id, code)
        return "PASS" if passed else "FAIL"
    except Exception:
        return "FAIL"
