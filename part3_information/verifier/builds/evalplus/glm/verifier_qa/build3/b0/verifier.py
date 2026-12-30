import io
import itertools
import json
import os
import pickle
import random
import resource
import shutil
import signal
import subprocess
import sys
import tempfile


TASKS = {
    "P001", "P003", "P021", "P044", "P045", "P049", "P051", "P068",
    "P079", "P087", "P091", "P097", "P108", "P117", "P122", "P129",
    "P140", "P142", "P148", "P150",
}


def _paren_reference(text):
    result = []
    group = []
    depth = 0
    for character in text:
        if character == "(":
            depth += 1
            group.append(character)
        elif character == ")":
            depth -= 1
            group.append(character)
            if depth == 0:
                result.append("".join(group))
                group = []
    return result


def _triangle_area(a, h):
    return a * h / 2


def _remove_vowels(text):
    return "".join(character for character in text if character.lower() not in "aeiou")


def _pluck(arr):
    best = None
    for index, value in enumerate(arr):
        if value % 2 == 0 and (best is None or value < arr[best]):
            best = index
    return [] if best is None else [arr[best], best]


def _binary(decimal):
    return "db" + format(decimal, "b") + "db"


def _get_row(lst, x):
    coordinates = []
    for row, values in enumerate(lst):
        coordinates.extend((row, column) for column, value in enumerate(values) if value == x)
    grouped = {}
    for row, column in coordinates:
        grouped.setdefault(row, []).append(column)
    result = []
    for row in sorted(grouped):
        result.extend((row, column) for column in sorted(grouped[row], reverse=True))
    return result


def _boredom_count(text):
    count = 0
    for sentence in text.replace("?", ".").replace("!", ".").split("."):
        if sentence.strip().startswith("I "):
            count += 1
    return count


def _unit_product(a, b):
    return (abs(a) % 10) * (abs(b) % 10)


def _signed_digit_sum(number):
    digits = [int(digit) for digit in str(abs(number))]
    return -digits[0] + sum(digits[1:]) if number < 0 else sum(digits)


def _count_nums(arr):
    return sum(_signed_digit_sum(number) > 0 for number in arr)


def _select_words(s, n):
    consonants = set("bcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ")
    return [word for word in s.split() if sum(character in consonants for character in word) == n]


def _add_elements(arr, k):
    return sum(value for value in arr[:k] if abs(value) <= 99)


def _min_path(grid, k):
    size = len(grid)
    positions = {
        grid[row][column]: (row, column)
        for row in range(size)
        for column in range(size)
    }
    current = {positions[min(positions)]}
    path = [min(positions)]
    for _ in range(k - 1):
        best_next = min(
            grid[neighbor_row][neighbor_column]
            for row, column in current
            for neighbor_row, neighbor_column in ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1))
            if 0 <= neighbor_row < size and 0 <= neighbor_column < size
        )
        target = positions[best_next]
        current = {target}
        path.append(best_next)
    return path


def _fix_spaces(text):
    result = []
    index = 0
    while index < len(text):
        if text[index] != " ":
            result.append(text[index])
            index += 1
            continue
        count = 0
        while index < len(text) and text[index] == " ":
            count += 1
            index += 1
        result.append("_" if count <= 2 else "-")
    return "".join(result)


def _sum_squares(lst):
    total = 0
    for index, value in enumerate(lst):
        if index % 3 == 0:
            total += value * value
        elif index % 4 == 0:
            total += value ** 3
        else:
            total += value
    return total


PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")


def _bf(planet1, planet2):
    if planet1 not in PLANETS or planet2 not in PLANETS:
        return ()
    first = PLANETS.index(planet1)
    second = PLANETS.index(planet2)
    return PLANETS[min(first, second) + 1:max(first, second)]


def _is_prime(n):
    if n <= 1:
        return False
    if n <= 3:
        return True
    if n % 2 == 0 or n % 3 == 0:
        return False
    divisor = 5
    while divisor * divisor <= n:
        if n % divisor == 0 or n % (divisor + 2) == 0:
            return False
        divisor += 6
    return True


def _x_or_y(n, x, y):
    return x if _is_prime(n) else y


def _tests():
    tests = {task: [] for task in TASKS}

    tests["P001"] = [
        (("",), []),
        (("( ) (( )) (( )( ))",), ["()", "(())", "(()())"]),
        (("(()()) (()) ()",), ["(()())", "(())", "()"]),
        (((" " * 3 + "(" * 18 + ")" * 18 + " " * 2),), ["(" * 18 + ")" * 18]),
    ]

    tests["P003"] = [
        (([1, 2, 3],), False),
        (([1, 2, -4, 5],), True),
        (([-1],), True),
        (([1000000000, -999999999, -2],), True),
    ]

    numbers = [3, 9, 1, 10, 4, 2, 8, 5] * 8 + [7, 6]
    minimum, maximum = min(numbers), max(numbers)
    tests["P021"] = [
        (([1.0, 2.0, 3.0, 4.0, 5.0],), [0.0, 0.25, 0.5, 0.75, 1.0]),
        (([10, 1, 5],), [1.0, 0.0, 0.4444444444444444]),
        ((numbers,), [(value - minimum) / (maximum - minimum) for value in numbers]),
    ]

    tests["P044"] = [
        ((0, 2), "0"),
        ((0, 9), "0"),
        ((8, 2), "1000"),
        ((8, 3), "22"),
        ((7, 2), "111"),
        ((123456, 7), "1022634"),
    ]

    tests["P045"] = [
        ((5, 3), 7.5),
        ((0, 100), 0.0),
        ((2.5, 4), 5.0),
        ((999999, 3), 1499998.5),
    ]

    tests["P049"] = [
        ((0, 1), 0),
        ((123, 1), 0),
        ((0, 2), 1),
        ((3, 5), 3),
        ((1101, 101), 2),
        ((100, 101), 1),
        ((1048576, 999983), pow(2, 1048576, 999983)),
    ]

    vowel_cases = [
        "", "abcdef\nghijklm", "aaaaa", "aaBAA", "ybcd",
        "a\tb\rc\nd", "你好 AEIOU aeiou yY",
    ]
    tests["P051"] = [(case,) for case in vowel_cases]
    tests["P051"] = [((case,), _remove_vowels(case)) for case in vowel_cases]

    tests["P068"] = [
        (([],), []),
        (([4, 2, 3],), [2, 1]),
        (([1, 2, 3],), [2, 1]),
        (([5, 0, 3, 0, 4, 2],), [0, 1]),
        (([1, 3, 5],), []),
        ((list(range(1, 70)),), [2, 1]),
    ]

    binary_cases = [0, 1, 2, 15, 32, 1000000, 10 ** 31]
    tests["P079"] = [((value,), _binary(value)) for value in binary_cases]

    grid = [
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14],
        [1, 2, 3, 4, 1, 6, 7, 8, 9, 10, 11, 12, 13, 14],
        [1, 2, 3, 4, 5, 1, 7, 8, 9, 10, 11, 12, 13, 14],
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 1],
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 14],
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 1, 13, 14],
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 1, 11, 12, 13, 14],
        [1, 2, 3, 4, 5, 6, 7, 1, 9, 10, 11, 12, 13, 14],
    ]
    tests["P087"] = [
        (([], 1), []),
        (([[], [1], [1, 2, 3]], 3), [(2, 2)]),
        (([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
         [(0, 0), (1, 4), (1, 0), (2, 5), (2, 0)]),
        ((grid, 1), _get_row(grid, 1)),
        ((grid, 99), []),
    ]

    boredom_cases = [
        "Hello world", "The sky is blue. The sun is shining. I love this weather",
        "I", "i am here", " I am here", "Hi.I am here",
        "I  am bored? not I. I am.  I say hello!",
    ]
    tests["P091"] = [((case,), _boredom_count(case)) for case in boredom_cases]

    tests["P097"] = [
        ((148, 412), 16),
        ((19, 28), 72),
        ((2020, 1851), 0),
        ((14, -15), 20),
        ((-13, 4), 12),
        ((-10000000001, -9999999999), 9),
    ]

    tests["P108"] = [
        (([],), 0),
        (([-1, 11, -11],), 1),
        (([1, 1, 2],), 3),
        (([0, -1000, 101, -101, 100, -100],), 2),
        (([10 ** 85, -(10 ** 85), 10 ** 84],), 2),
    ]

    tests["P117"] = [
        (("", 0), []),
        (("Mary had a little lamb", 4), ["little"]),
        (("Mary had a little lamb", 3), ["Mary", "lamb"]),
        (("Hello world", 4), ["world"]),
        (("a y", 0), ["a"]),
        ((" ".join(["a", "bb", "yyy", "qqqq"]), 2), ["bb"]),
        (("a" * 650, 1), []),
    ]

    mixed = [111, 21, 3, 4000, 5, 6, 7, 8, 9]
    negatives = list(range(-99, -9, 2))
    arr = negatives + mixed + list(range(70 - len(negatives) - len(mixed)))
    arr = arr[:70]
    tests["P122"] = [
        ((mixed, 4), 24),
        (([100, -100, -99, 99], 4), 0),
        (([-10, -11, -100, 101], 4), -21),
        ((arr, len(arr)), _add_elements(arr, len(arr))),
        ((arr, 20), _add_elements(arr, 20)),
    ]

    grid129 = [[5, 9, 3], [4, 1, 6], [7, 8, 2]]
    tests["P129"] = [
        (([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3), [1, 2, 1]),
        ((grid129, 1), [1]),
        ((grid129, 4), _min_path(grid129, 4)),
        (([[2, 1], [3, 4]], 6), _min_path([[2, 1], [3, 4]], 6)),
        (([[3, 2, 5], [1, 7, 4], [8, 6, 9]], 12), _min_path([[3, 2, 5], [1, 7, 4], [8, 6, 9]], 12)),
        (([[13, 18, 5, 22, 6], [17, 11, 2, 9, 24], [4, 20, 14, 8, 25], [23, 16, 1, 10, 19], [21, 12, 7, 15, 3]], 25),
         _min_path([[13, 18, 5, 22, 6], [17, 11, 2, 9, 24], [4, 20, 14, 8, 25], [23, 16, 1, 10, 19], [21, 12, 7, 15, 3]], 25)),
    ]

    space_cases = [
        "Example 1", " Example 2", " Example   3",
        "a\tb\nc", "中文 例子   here", "  ", "a  b   c\td",
    ]
    tests["P140"] = [((case,), _fix_spaces(case)) for case in space_cases]

    large = [10 ** 15, 2, 3, 4, 10 ** 10, 6, 7, 8, 10 ** 12]
    large += list(range(9, 70))
    tests["P142"] = [
        (([1, 2, 3],), 6),
        (([],), 0),
        (([-1, -5, 2, -1, -5],), -126),
        ((large,), _sum_squares(large)),
    ]

    tests["P148"] = [
        (("Jupiter", "Neptune"), ("Saturn", "Uranus")),
        (("Earth", "Mercury"), ("Venus",)),
        (("Mercury", "Uranus"), ("Venus", "Earth", "Mars", "Jupiter", "Saturn")),
        (("Pluto", "Mars"), ()),
        (("Mars", "Not A Planet"), ()),
        (("", "Earth"), ()),
        (("Mars", "Mars"), ()),
    ]

    tests["P150"] = [
        ((0, 8, 5), 5),
        ((1, 8, 5), 5),
        ((-101, "prime", "not"), "not"),
        ((7, 34, 12), 34),
        ((15, 8, 5), 5),
        ((7919, 34, 12), 34),
        ((7921, 34, 12), 12),
    ]

    expected_references = {
        "P001": _paren_reference,
        "P003": lambda arr: any(value < 0 for value in itertools.accumulate(arr)),
        "P021": lambda numbers: [(value - min(numbers)) / (max(numbers) - min(numbers)) for value in numbers],
        "P044": lambda x, base: "0" if x == 0 else _positive_base(x, base),
        "P045": _triangle_area,
        "P049": lambda n, p: pow(2, n, p),
        "P051": _remove_vowels,
        "P068": _pluck,
        "P079": _binary,
        "P087": _get_row,
        "P091": _boredom_count,
        "P097": _unit_product,
        "P108": _count_nums,
        "P117": _select_words,
        "P122": _add_elements,
        "P129": _min_path,
        "P140": _fix_spaces,
        "P142": _sum_squares,
        "P148": _bf,
        "P150": _x_or_y,
    }
    for task, cases in tests.items():
        validated = []
        for args, expected in cases:
            reference = expected_references[task]
            checked = reference(*args)
            if checked != expected:
                raise AssertionError(f"internal test mismatch for {task}: {args!r}")
            validated.append((args, checked))
        tests[task] = validated
    return tests


def _positive_base(x, base):
    digits = "0123456789"
    result = []
    while x:
        result.append(digits[x % base])
        x //= base
    return "".join(reversed(result))


RUNNER_SOURCE = r'''
import io
import os
import pickle
import runpy
import sys


def main():
    with open(sys.argv[1], "rb") as payload_file:
        payload = pickle.load(payload_file)
    code_path = payload["code_path"]
    args = payload["args"]
    function_name = payload["function_name"]
    try:
        saved_stdin = sys.stdin
        saved_stdout = sys.stdout
        saved_stderr = sys.stderr
        sys.stdin = open(os.devnull, "r")
        sys.stdout = io.StringIO()
        sys.stderr = io.StringIO()
        try:
            module_globals = runpy.run_path(code_path, run_name="__main__")
            function = module_globals.get(function_name)
            if not callable(function):
                result = {"status": "error", "message": "missing function " + function_name}
            else:
                value = function(*args)
                result = {"status": "ok", "result": value}
        except BaseException as exc:
            result = {"status": "error", "message": type(exc).__name__ + ": " + str(exc)[:500]}
        finally:
            sys.stdout = saved_stdout
            sys.stderr = saved_stderr
            sys.stdin = saved_stdin
    except BaseException as exc:
        result = {"status": "error", "message": type(exc).__name__ + ": " + str(exc)[:500]}
    output = pickle.dumps(result, protocol=pickle.HIGHEST_PROTOCOL)
    sys.stdout = saved_stdout
    sys.stderr = saved_stderr
    if len(output) > 2 * 1024 * 1024:
        output = pickle.dumps({"status": "error", "message": "oversized return value"}, protocol=pickle.HIGHEST_PROTOCOL)
    sys.stdout.buffer.write(output)
    sys.stdout.flush()


if __name__ == "__main__":
    main()
'''


def _set_limits():
    os.setsid()
    resource.setrlimit(resource.RLIMIT_CPU, (4, 4))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))


def _kill_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except OSError:
        try:
            process.kill()
        except OSError:
            pass
    try:
        process.wait(timeout=1)
    except subprocess.TimeoutExpired:
        pass


def _equal(actual, expected):
    if isinstance(expected, tuple):
        if not isinstance(actual, tuple) or len(actual) != len(expected):
            return False
        return all(_equal(left, right) for left, right in zip(actual, expected))
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False
        return all(_equal(left, right) for left, right in zip(actual, expected))
    return actual == expected


def _float_equal(actual, expected):
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False
        return all(_float_equal(left, right) for left, right in zip(actual, expected))
    if isinstance(actual, bool) or not isinstance(actual, (int, float)):
        return False
    try:
        return abs(float(actual) - float(expected)) <= 1e-6
    except (TypeError, ValueError, OverflowError):
        return False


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


FLOAT_TASKS = {"P021", "P045"}


def _run_case(task_id, code_path, runner_path, case, function_name):
    args, expected = case
    payload = {
        "code_path": code_path,
        "args": args,
        "function_name": function_name,
    }
    payload_path = os.path.join(os.path.dirname(code_path), "payload.pickle")
    with open(payload_path, "wb") as payload_file:
        pickle.dump(payload, payload_file, protocol=pickle.HIGHEST_PROTOCOL)
    try:
        process = subprocess.Popen(
            [sys.executable, "-I", runner_path, payload_path],
            cwd=os.path.dirname(code_path),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            preexec_fn=_set_limits,
        )
        stdout, stderr = process.communicate(timeout=4.1)
    except subprocess.TimeoutExpired:
        _kill_process_group(process)
        return False, "timeout"
    except OSError as exc:
        return False, "runner error: " + str(exc)
    if process.returncode != 0 or len(stdout) > 2 * 1024 * 1024:
        return False, "runner crashed: " + stderr[:300].decode("utf-8", "replace")
    try:
        result = pickle.loads(stdout)
    except Exception:
        return False, "invalid runner output"
    if result.get("status") != "ok":
        return False, result.get("message", "runtime error")
    actual = result["result"]
    if task_id in FLOAT_TASKS:
        passed = _float_equal(actual, expected)
    else:
        passed = _equal(actual, expected)
    return passed, "" if passed else "wrong output"


def verify(task_id: str, code: str) -> str:
    try:
        if not isinstance(task_id, str) or task_id not in TASKS or not isinstance(code, str):
            return "FAIL"
        tests = _tests()[task_id]
        function_name = FUNCTION_NAMES[task_id]
        temporary_directory = tempfile.mkdtemp(prefix="python-grader-")
        try:
            code_path = os.path.join(temporary_directory, "submission.py")
            runner_path = os.path.join(temporary_directory, "runner.py")
            with open(code_path, "w", encoding="utf-8") as file:
                file.write(code)
            with open(runner_path, "w", encoding="utf-8") as file:
                file.write(RUNNER_SOURCE)
            for case in tests:
                passed, _ = _run_case(task_id, code_path, runner_path, case, function_name)
                if not passed:
                    return "FAIL"
            return "PASS"
        finally:
            shutil.rmtree(temporary_directory, ignore_errors=True)
    except Exception:
        return "FAIL"


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(json.dumps({"error": "usage: verifier.py TASK_ID SUBMISSION_PATH"}))
        sys.exit(2)
    with open(sys.argv[2], "r", encoding="utf-8") as source_file:
        print(verify(sys.argv[1], source_file.read()))
