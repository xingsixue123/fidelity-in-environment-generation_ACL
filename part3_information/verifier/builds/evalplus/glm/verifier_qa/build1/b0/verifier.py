import json
import ast
import os
import re
import resource
import signal
import sys


CASE_TIME_LIMIT = 4.0
TOP_LEVEL_TIME_LIMIT = 4.0
RUNNER_TIME_LIMIT = 28.0
VERIFY_TIME_LIMIT = 30.0


def _below_zero_expected(operations):
    balance = 0
    for operation in operations:
        balance += operation
        if balance < 0:
            return True
    return False


def _base_conversion(number, base):
    if number == 0:
        return "0"
    digits = []
    while number:
        digits.append(str(number % base))
        number //= base
    return "".join(reversed(digits))


def _pluck_expected(values):
    even_indices = [index for index, value in enumerate(values) if value % 2 == 0]
    if not even_indices:
        return []
    best_index = min(even_indices, key=lambda index: (values[index], index))
    return [values[best_index], best_index]


def _get_row_expected(rows, target):
    result = []
    for row_index, row in enumerate(rows):
        columns = [column for column, value in enumerate(row) if value == target]
        result.extend((row_index, column) for column in reversed(columns))
    return result


def _digit_sum(value):
    if value == 0:
        return 0
    digits = [int(digit) for digit in str(abs(value))]
    if value < 0:
        digits[0] *= -1
    return sum(digits)


def _select_words_expected(text, count):
    vowels = set("aeiouAEIOU")
    return [
        word
        for word in text.split(" ")
        if sum(letter not in vowels for letter in word) == count
    ]


def _latin_grid(size, shift=0):
    return [
        [((row + column + shift) % size) * size + column + 1 for column in range(size)]
        for row in range(size)
    ]


def _min_path_expected(grid, length):
    size = len(grid)
    minimum = min(value for row in grid for value in row)
    if length == 1:
        return [minimum]
    row, column = next(
        (r, c)
        for r in range(size)
        for c in range(size)
        if grid[r][c] == minimum
    )
    path = [minimum]
    for _ in range(length - 1):
        neighbors = []
        for delta_row, delta_column in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            next_row, next_column = row + delta_row, column + delta_column
            if 0 <= next_row < size and 0 <= next_column < size:
                neighbors.append((grid[next_row][next_column], next_row, next_column))
        value, row, column = min(neighbors)
        path.append(value)
    return path


def _fix_spaces_expected(text):
    return re.sub(" {3,}", "-", text.replace(" ", "_"))


def _sum_squares_expected(values):
    return sum(
        value * value if index % 3 == 0
        else value * value * value if index % 4 == 0
        else value
        for index, value in enumerate(values)
    )


def _is_prime(value):
    if value <= 1:
        return False
    if value == 2:
        return True
    if value % 2 == 0:
        return False
    divisor = 3
    while divisor * divisor <= value:
        if value % divisor == 0:
            return False
        divisor += 2
    return True


def _build_tests():
    tests = {}

    tests["P001"] = [
        {"args": ["( ) (( )) (( )( ))"], "expected": ["()", "(())", "(()())"]},
        {"args": [""], "expected": []},
        {"args": ["(()())(())"], "expected": ["(()())", "(())"]},
        {
            "args": ["(" * 18 + ")" * 18],
            "expected": ["(" * 18 + ")" * 18],
        },
        {
            "args": [" ( ( ) ) ( ( )( ) ) "],
            "expected": ["(())", "(()())"],
        },
    ]

    tests["P003"] = [
        {"args": [[1, 2, 3]], "expected": False},
        {"args": [[1, 2, -4, 5]], "expected": True},
        {"args": [[1, -1]], "expected": False},
        {"args": [[10**9, -(10**9)]], "expected": False},
        {"args": [[10**9, -(10**9) - 1]], "expected": True},
        {
            "args": [[(1 if index % 2 == 0 else -2) for index in range(70)]],
            "expected": True,
        },
    ]

    rescale_cases = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [-2.0, 0.0, 2.0],
        [float(value) for value in range(-20, 50)],
        [1000000.0, 0.0],
    ]
    tests["P021"] = [
        {
            "args": [values],
            "expected": [
                (value - min(values)) / (max(values) - min(values))
                for value in values
            ],
            "comparator": "float_list",
        }
        for values in rescale_cases
    ]

    tests["P044"] = [
        {"args": [0, base], "expected": "0"} for base in range(2, 10)
    ] + [
        {"args": [8, 3], "expected": "22"},
        {"args": [8, 2], "expected": "1000"},
        {"args": [7, 2], "expected": "111"},
        {"args": [12345, 9], "expected": _base_conversion(12345, 9)},
        {"args": [10**18, 7], "expected": _base_conversion(10**18, 7)},
    ]

    tests["P045"] = [
        {"args": [5, 3], "expected": 7.5, "comparator": "float"},
        {"args": [0.1, 0.2], "expected": 0.01, "comparator": "float"},
        {"args": [3, 4], "expected": 6.0, "comparator": "float"},
        {
            "args": [1000000, 2000000],
            "expected": 1000000000000.0,
            "comparator": "float",
        },
    ]

    tests["P049"] = [
        {"args": [3, 5], "expected": 3},
        {"args": [1101, 101], "expected": 2},
        {"args": [0, 101], "expected": 1},
        {"args": [3, 11], "expected": 8},
        {"args": [100, 101], "expected": 1},
        {"args": [0, 1], "expected": 0},
        {"args": [123456, 1], "expected": 0},
        {"args": [123456, 2], "expected": 0},
        {"args": [1050000, 1000000], "expected": pow(2, 1050000, 1000000)},
        {"args": [1050000, 999983], "expected": pow(2, 1050000, 999983)},
    ]

    tests["P051"] = [
        {"args": [""], "expected": ""},
        {"args": ["abcdef\nghijklm"], "expected": "bcdf\nghjklm"},
        {"args": ["abcdef"], "expected": "bcdf"},
        {"args": ["aaaaa"], "expected": ""},
        {"args": ["aaBAA"], "expected": "B"},
        {"args": ["zbcd"], "expected": "zbcd"},
        {"args": ["ybcd"], "expected": "ybcd"},
        {"args": ["yY"], "expected": "yY"},
        {"args": ["a\r\nei ou\tAEIOU"], "expected": "\r\n \t"},
    ]

    tests["P068"] = [
        {"args": [[4, 2, 3]], "expected": [2, 1]},
        {"args": [[1, 2, 3]], "expected": [2, 1]},
        {"args": [[]], "expected": []},
        {"args": [[5, 0, 3, 0, 4, 2]], "expected": [0, 1]},
        {"args": [[1, 3, 5]], "expected": []},
        {
            "args": [[(index * 7) % 71 for index in range(70)]],
            "expected": _pluck_expected([(index * 7) % 71 for index in range(70)]),
        },
    ]

    tests["P079"] = [
        {"args": [15], "expected": "db1111db"},
        {"args": [32], "expected": "db100000db"},
        {"args": [0], "expected": "db0db"},
        {"args": [1], "expected": "db1db"},
        {"args": [10**31], "expected": "db" + bin(10**31)[2:] + "db"},
    ]

    tests["P087"] = [
        {
            "args": [[[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1],
            "expected": [(0, 0), (1, 4), (1, 0), (2, 5), (2, 0)],
        },
        {"args": [[], 1], "expected": []},
        {"args": [[[], [1], [1, 2, 3]], 3], "expected": [(2, 2)]},
        {"args": [[[1, 0, 1, 0], [0, 1, 0, 1]], 0], "expected": [(0, 3), (0, 1), (1, 2), (1, 0)]},
        {
            "args": [[[8 * [0] for _ in range(0)]], 0],
            "expected": [],
        },
        {
            "args": [[[5] * 14 for _ in range(8)], 5],
            "expected": [
                (row, column)
                for row in range(8)
                for column in range(13, -1, -1)
            ],
        },
    ]

    tests["P091"] = [
        {"args": ["Hello world"], "expected": 0},
        {"args": ["The sky is blue. The sun is shining. I love this weather"], "expected": 1},
        {"args": ["I"], "expected": 0},
        {"args": ["i am here"], "expected": 0},
        {"args": [" I am here"], "expected": 1},
        {"args": ["Hi.I am here"], "expected": 1},
        {"args": ["Hello. I am here? I am also"], "expected": 2},
        {"args": ["I am. You are. I  am."], "expected": 2},
        {"args": ["Hello. i am here. I am there"], "expected": 1},
        {"args": ["I am. I am? I am!"], "expected": 3},
        {"args": ["I   am here"], "expected": 1},
        {"args": ["Hello.   I am here"], "expected": 1},
    ]

    tests["P097"] = [
        {"args": [148, 412], "expected": 16},
        {"args": [19, 28], "expected": 72},
        {"args": [2020, 1851], "expected": 0},
        {"args": [14, -15], "expected": 20},
        {"args": [-13, 4], "expected": 12},
        {"args": [-13, -4], "expected": 12},
        {"args": [0, -123], "expected": 0},
        {"args": [9999999999, 12345678901], "expected": 9},
        {"args": [-9999999999, -12345678901], "expected": 9},
    ]

    count_num_values = [0, -123, -11, -1, 999, -999, 10**85, -(10**85)]
    tests["P108"] = [
        {"args": [[]], "expected": 0},
        {"args": [[-1, 11, -11]], "expected": 1},
        {"args": [[1, 1, 2]], "expected": 3},
        {"args": [count_num_values], "expected": sum(_digit_sum(value) > 0 for value in count_num_values)},
    ]

    tests["P117"] = [
        {"args": ["Mary had a little lamb", 4], "expected": ["little"]},
        {"args": ["Mary had a little lamb", 3], "expected": ["Mary", "lamb"]},
        {"args": ["simple white space", 2], "expected": []},
        {"args": ["Hello world", 4], "expected": ["world"]},
        {"args": ["Uncle sam", 3], "expected": ["Uncle"]},
        {"args": ["", 0], "expected": []},
        {"args": ["a e I o u y", 0], "expected": ["a", "e", "I", "o", "u"]},
        {"args": ["y by a", 1], "expected": ["y"]},
    ]

    tests["P122"] = [
        {"args": [[111, 21, 3, 4000, 5, 6, 7, 8, 9], 4], "expected": 24},
        {"args": [[-10, -99, -100, 100, 55], 5], "expected": -54},
        {"args": [[12, 345, 6, 7890, -12, -345], 6], "expected": 6},
        {
            "args": [[(index * 13) - 700 for index in range(70)], 70],
            "expected": 30,
        },
    ]

    tests["P129"] = [
        {
            "args": [[[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3],
            "expected": [1, 2, 1],
        },
        {
            "args": [[[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1],
            "expected": [1],
        },
        {"args": [_latin_grid(2), 3], "expected": _min_path_expected(_latin_grid(2), 3)},
        {"args": [_latin_grid(3, 1), 7], "expected": _min_path_expected(_latin_grid(3, 1), 7)},
        {"args": [_latin_grid(4, 2), 16], "expected": _min_path_expected(_latin_grid(4, 2), 16)},
        {"args": [_latin_grid(5, 3), 25], "expected": _min_path_expected(_latin_grid(5, 3), 25)},
    ]

    tests["P140"] = [
        {"args": ["Example"], "expected": "Example"},
        {"args": ["Example 1"], "expected": "Example_1"},
        {"args": [" Example 2"], "expected": "_Example_2"},
        {"args": [" Example   3"], "expected": "_Example-3"},
        {"args": ["a  b"], "expected": "a__b"},
        {"args": ["a\tb\nc 漢字"], "expected": "a\tb\nc_漢字"},
        {"args": ["a\t b"], "expected": "a\t_b"},
        {"args": ["   "], "expected": "-"},
        {"args": ["a    b"], "expected": "a-b"},
    ]

    large_sum_squares = [(index % 5) * 1500000000 - 3000000000 for index in range(70)]
    tests["P142"] = [
        {"args": [[1, 2, 3]], "expected": 6},
        {"args": [[]], "expected": 0},
        {"args": [[-1, -5, 2, -1, -5]], "expected": -126},
        {"args": [large_sum_squares], "expected": _sum_squares_expected(large_sum_squares)},
    ]

    planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
    tests["P148"] = [
        {"args": ["Jupiter", "Neptune"], "expected": ("Saturn", "Uranus")},
        {"args": ["Earth", "Mercury"], "expected": ("Venus",)},
        {"args": ["Mercury", "Uranus"], "expected": ("Venus", "Earth", "Mars", "Jupiter", "Saturn")},
        {"args": ["Neptune", "Earth"], "expected": ("Mars", "Jupiter", "Saturn", "Uranus")},
        {"args": ["Earth", "Earth"], "expected": ()},
        {"args": ["Pluto", "Earth"], "expected": ()},
        {"args": ["Earth", ""], "expected": ()},
        {"args": ["Earths", "Mars"], "expected": ()},
        {"args": ["Mercury", "Krypton"], "expected": ()},
    ]

    tests["P150"] = [
        {"args": [7, 34, 12], "expected": 34},
        {"args": [15, 8, 5], "expected": 5},
        {"args": [0, 10, 20], "expected": 20},
        {"args": [-101, 10, 20], "expected": 20},
        {"args": [1, 10, 20], "expected": 20},
        {"args": [2, 10, 20], "expected": 10},
        {"args": [4, 10, 20], "expected": 20},
        {"args": [7919, 10, 20], "expected": 10},
        {"args": [7921, 10, 20], "expected": 20},
    ]

    return tests


TESTS = _build_tests()
TESTS_FOR_RUNNER = TESTS


RUNNER_SOURCE = r'''import json
import ast
import os
import resource
import signal
import sys
import time
from pathlib import Path


TESTS_FOR_RUNNER = {}


CASE_TIME_LIMIT = 4.0
TOP_LEVEL_TIME_LIMIT = 4.0
TOTAL_TIME_LIMIT = 26.0


def _set_limits():
    _set_limit(resource.RLIMIT_CORE, 0)
    _set_limit(resource.RLIMIT_AS, 512 * 1024 * 1024)
    _set_limit(resource.RLIMIT_FSIZE, 8 * 1024 * 1024)
    _set_limit(resource.RLIMIT_NOFILE, 256)


def _set_limit(limit, value):
    try:
        _, hard_limit = resource.getrlimit(limit)
        if hard_limit != resource.RLIM_INFINITY:
            value = min(value, hard_limit)
        resource.setrlimit(limit, (value, hard_limit))
    except (ValueError, OSError):
        pass


def _kill_process_group(pid):
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        try:
            os.kill(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            pass


def _write_result(path, result):
    path = Path(path)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(result), encoding="utf-8")
    os.replace(temporary, path)


def _result_equal(result, expected, comparator):
    if comparator == "float_list":
        if type(result) is not list or len(result) != len(expected):
            return False
        for actual_value, expected_value in zip(result, expected):
            if not isinstance(actual_value, (int, float)) or isinstance(actual_value, bool):
                return False
            if abs(float(actual_value) - float(expected_value)) > 1e-6:
                return False
        return True
    if comparator == "float":
        if isinstance(result, bool) or not isinstance(result, (int, float)):
            return False
        return abs(float(result) - float(expected)) <= 1e-6
    try:
        outcome = result == expected
    except Exception:
        return False
    return outcome is True


def _stage1(task_id, code, tests_path, result_path, done_path):
    try:
        os.setsid()
    except OSError:
        pass
    _set_limits()
    namespace = {
        "__name__": "submission",
        "__file__": "submission.py",
        "__builtins__": __builtins__,
    }
    try:
        compiled = compile(code, "submission.py", "exec")
        exec(compiled, namespace, namespace)
    except BaseException:
        _write_result(result_path, {"status": "error", "message": "submission raised during top-level execution"})
        os._exit(0)
    done_path.write_text("done", encoding="utf-8")

    tests = ast.literal_eval(Path(tests_path).read_text(encoding="utf-8"))
    if task_id not in tests:
        _write_result(result_path, {"status": "error", "message": "unknown task"})
        os._exit(0)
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
    function = namespace.get(function_name)
    if not callable(function):
        _write_result(result_path, {"status": "error", "message": "missing function"})
        os._exit(0)

    all_ok = True
    for index, case in enumerate(tests[task_id]):
        case_result_path = result_path.with_name(f"case-{index}.json")
        child_pid = os.fork()
        if child_pid == 0:
            try:
                try:
                    os.setsid()
                except OSError:
                    pass
                _set_limits()
                signal.signal(signal.SIGXCPU, signal.SIG_DFL)
                _set_limit(resource.RLIMIT_CPU, 6)
                result = function(*case["args"])
                ok = _result_equal(result, case["expected"], case.get("comparator"))
                _write_result(case_result_path, {"status": "ok", "ok": ok})
            except BaseException:
                _write_result(case_result_path, {"status": "error", "ok": False})
            os._exit(0)
        deadline = time.time() + CASE_TIME_LIMIT
        case_status = None
        while time.time() < deadline:
            waited_pid, status = os.waitpid(child_pid, os.WNOHANG)
            if waited_pid == child_pid:
                case_status = status
                break
            if case_result_path.exists():
                time.sleep(0.01)
            else:
                time.sleep(0.02)
        if case_status is None:
            _kill_process_group(child_pid)
            try:
                os.waitpid(child_pid, 0)
            except ChildProcessError:
                pass
            _write_result(result_path, {"status": "ok", "ok": False, "timed_out": True})
            os._exit(0)
        if not case_result_path.exists() or json.loads(case_result_path.read_text(encoding="utf-8")).get("ok") is not True:
            all_ok = False
            break
    _write_result(result_path, {"status": "ok", "ok": all_ok})
    os._exit(0)


def main():
    task_id = sys.argv[1]
    code = sys.stdin.buffer.read()
    tests = {task_id: ast.literal_eval(repr(TESTS_FOR_RUNNER[task_id]))}
    tests_path = "tests.py"
    tests_path = Path(tests_path)
    with tests_path.open("w", encoding="utf-8") as tests_file:
        tests_file.write(repr(tests))
    result_path = Path("result.json")
    done_path = Path("top_level_done")
    top_level_deadline = time.time() + TOP_LEVEL_TIME_LIMIT
    child_pid = os.fork()
    if child_pid == 0:
        _stage1(task_id, code, tests_path, result_path, done_path)
        os._exit(1)
    stage_exited = False
    deadline = time.time() + TOTAL_TIME_LIMIT
    while time.time() < deadline:
        try:
            waited_pid, status = os.waitpid(child_pid, os.WNOHANG)
            if waited_pid == child_pid:
                stage_exited = True
                exit_status = status
                break
        except ChildProcessError:
            stage_exited = True
            break
        if not done_path.exists() and time.time() >= top_level_deadline:
            _kill_process_group(child_pid)
            break
        if result_path.exists() and not done_path.exists():
            break
        time.sleep(0.02)
    if not stage_exited or result_path.exists():
        _kill_process_group(child_pid)
    if not result_path.exists():
        _write_result(result_path, {"status": "error", "message": "submission or runner terminated unexpectedly"})
    sys.stdout.write(Path(result_path).read_text(encoding="utf-8"))
    os._exit(0)


if __name__ == "__main__":
    main()
'''


def _kill_process_group(pid):
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        try:
            os.kill(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            pass


def _run_submission(task_id, code):
    runner_parent_fd, runner_child_fd = os.pipe()
    result_fd, grader_result_fd = os.pipe()
    try:
        child_pid = os.fork()
        if child_pid == 0:
            os.close(runner_parent_fd)
            os.close(result_fd)
            try:
                os.dup2(runner_child_fd, 0)
                os.dup2(grader_result_fd, 1)
            finally:
                os.close(runner_child_fd)
                os.close(grader_result_fd)
            os.execv(
                sys.executable,
                [sys.executable, "-I", "-c", RUNNER_SOURCE, task_id],
            )
            os._exit(1)
        os.close(runner_child_fd)
        os.close(grader_result_fd)
        runner_child_fd = -1
        grader_result_fd = -1
        os.write(runner_parent_fd, code.encode("utf-8"))
        os.close(runner_parent_fd)
        runner_parent_fd = -1
        chunks = []
        while True:
            chunk = os.read(result_fd, 65536)
            if not chunk:
                break
            chunks.append(chunk)
        result_payload = b"".join(chunks)
    finally:
        for file_descriptor in (
            runner_parent_fd,
            runner_child_fd,
            result_fd,
            grader_result_fd,
        ):
            if file_descriptor != -1:
                try:
                    os.close(file_descriptor)
                except OSError:
                    pass
        if child_pid:
            _kill_process_group(child_pid)
            try:
                os.waitpid(child_pid, 0)
            except ChildProcessError:
                pass
    try:
        result = json.loads(result_payload.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        result = {"status": "error"}
    return result.get("status") == "ok" and result.get("ok") is True


def verify(task_id: str, code: str) -> str:
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL"
        if task_id not in TESTS:
            return "FAIL"
        return "PASS" if _run_submission(task_id, code) else "FAIL"
    except Exception:
        return "FAIL"
