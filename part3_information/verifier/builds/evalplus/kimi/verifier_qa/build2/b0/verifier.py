"""Fixed-test grader for the function-level tasks described in DECISIONS.md."""

import copy
import json
import os
import signal
import subprocess
import sys
import tempfile


_FUNCTIONS = {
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

_PER_INPUT_SECONDS = 4.0
_OVERALL_SECONDS = 28.0


def _pack_expected(value):
    if isinstance(value, tuple):
        return {"__grader_tuple__": [_pack_expected(item) for item in value]}
    if isinstance(value, list):
        return [_pack_expected(item) for item in value]
    return value


def _separate_paren_groups(paren_string):
    text = paren_string.replace(" ", "")
    groups = []
    start = 0
    depth = 0
    for index, char in enumerate(text):
        if char == "(":
            if depth == 0:
                start = index
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                groups.append(text[start:index + 1])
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
    return [(number - low) / (high - low) for number in numbers]


def _change_base(x, base):
    if x == 0:
        return "0"
    digits = []
    while x:
        digits.append(str(x % base))
        x //= base
    return "".join(reversed(digits))


def _triangle_area(a, h):
    return a * h / 2


def _modp(n, p):
    return pow(2, n, p)


def _remove_vowels(text):
    return "".join(char for char in text if char not in "aeiouAEIOU")


def _pluck(arr):
    candidates = [(value, index) for index, value in enumerate(arr) if value % 2 == 0]
    return list(min(candidates)) if candidates else []


def _decimal_to_binary(decimal):
    return "db" + bin(decimal)[2:] + "db"


def _get_row(lst, x):
    return [
        (row_index, column_index)
        for row_index, row in enumerate(lst)
        for column_index in range(len(row) - 1, -1, -1)
        if row[column_index] == x
    ]


def _is_bored(text):
    sentences = []
    start = 0
    for index, char in enumerate(text):
        if char in ".?!":
            sentences.append(text[start:index])
            start = index + 1
    sentences.append(text[start:])
    return sum(sentence.strip().startswith("I ") for sentence in sentences)


def _multiply(a, b):
    return (abs(a) % 10) * (abs(b) % 10)


def _signed_digit_sum(number):
    digits = str(abs(number))
    total = sum(int(digit) for digit in digits)
    if number < 0:
        total -= 2 * int(digits[0])
    return total


def _count_nums(arr):
    return sum(_signed_digit_sum(number) > 0 for number in arr)


def _select_words(s, n):
    consonants = "bcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ"
    return [word for word in s.split() if sum(char in consonants for char in word) == n]


def _add_elements(arr, k):
    return sum(value for value in arr[:k] if -99 <= value <= 99)


def _min_path(grid, k):
    size = len(grid)
    row, column = next(
        (row, column)
        for row in range(size)
        for column in range(size)
        if grid[row][column] == 1
    )
    path = [1]
    for _ in range(k - 1):
        neighbors = []
        if row:
            neighbors.append((grid[row - 1][column], row - 1, column))
        if row + 1 < size:
            neighbors.append((grid[row + 1][column], row + 1, column))
        if column:
            neighbors.append((grid[row][column - 1], row, column - 1))
        if column + 1 < size:
            neighbors.append((grid[row][column + 1], row, column + 1))
        value, row, column = min(neighbors)
        path.append(value)
    return path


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
        count = end - index
        result.append("-" if count > 2 else "_" * count)
        index = end
    return "".join(result)


def _sum_squares(lst):
    total = 0
    for index, value in enumerate(lst):
        if index % 3 == 0:
            total += value ** 2
        elif index % 4 == 0:
            total += value ** 3
        else:
            total += value
    return total


_PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")


def _bf(planet1, planet2):
    if planet1 not in _PLANETS or planet2 not in _PLANETS:
        return ()
    first = _PLANETS.index(planet1)
    second = _PLANETS.index(planet2)
    low, high = sorted((first, second))
    return _PLANETS[low + 1:high]


def _is_prime(n):
    if n < 2:
        return False
    divisor = 2
    while divisor * divisor <= n:
        if n % divisor == 0:
            return False
        divisor += 1
    return True


def _x_or_y(n, x, y):
    return x if _is_prime(n) else y


_REFERENCES = {
    "P001": _separate_paren_groups,
    "P003": _below_zero,
    "P021": _rescale_to_unit,
    "P044": _change_base,
    "P045": _triangle_area,
    "P049": _modp,
    "P051": _remove_vowels,
    "P068": _pluck,
    "P079": _decimal_to_binary,
    "P087": _get_row,
    "P091": _is_bored,
    "P097": _multiply,
    "P108": _count_nums,
    "P117": _select_words,
    "P122": _add_elements,
    "P129": _min_path,
    "P140": _fix_spaces,
    "P142": _sum_squares,
    "P148": _bf,
    "P150": _x_or_y,
}


def _cases_p001():
    deep = "(" * 18 + ")" * 18
    return [
        [""], ["()"], ["(())"], ["()()"], ["( ) (( )) (( )( ))"],
        ["( ( ) )"], ["(()())(()(()))"], ["(((()))) (()) ()"],
        [deep], ["()" * 35], [" ()(()) ((()())) "],
        ["(()(())) (()) ((())(())) ()"],
    ]


def _cases_p003():
    return [
        [[]], [[1, 2, 3]], [[1, 2, -4, 5]], [[-1]], [[0]], [[0, 0, 0]],
        [[1, -1]], [[1, -1, -1]], [[5, -2, -3]], [[5, -2, -4]],
        [[10] * 35 + [-349]], [[10] * 35 + [-350]], [[10] * 35 + [-351]],
        [[1000000000, -999999999, -2]], [[1000000000, -999999999, -1]],
        [[-1000000000, 1000000000]], [[3, -2, 4, -8, 20]],
    ]


def _cases_p021():
    return [
        [[1.0, 2.0]], [[2.0, 1.0]], [[1.0, 2.0, 3.0, 4.0, 5.0]],
        [[-5.0, 0.0, 5.0]], [[3.0, 3.0, 7.0, 5.0]],
        [[1e-9, 2e-9, 3e-9]], [[1e12, 1e12 + 1, 1e12 + 2]],
        [[-1e9, 1e9]], [[0.1, 0.2, 0.3]], [[8.0, -2.0, 4.0, 8.0, 0.0]],
        [[-10.0, -11.0, -20.0, -15.0]],
        [[float((index * 37) % 71) for index in range(70)]],
        [[-0.0, 0.0, 1.0]], [[7.5, 7.25, 7.75]],
    ]


def _cases_p044():
    cases = [[0, base] for base in range(2, 10)]
    cases += [[1, base] for base in range(2, 10)]
    cases += [
        [8, 3], [8, 2], [7, 2], [2, 2], [3, 2], [8, 9], [9, 9],
        [10, 9], [63, 8], [64, 8], [80, 9], [81, 9], [255, 7],
        [987654321, 2], [987654321, 6], [10 ** 30, 9], [10 ** 30 + 17, 7],
    ]
    return cases


def _cases_p045():
    return [
        [5, 3], [2, 4], [0, 7], [7, 0], [2.5, 4], [0.1, 0.2],
        [1000000000, 3], [3.3, 7.2], [1.25, 0.75], [19, 21], [1e-8, 3e-8],
    ]


def _cases_p049():
    return [
        [3, 5], [1101, 101], [0, 101], [3, 11], [100, 101],
        [0, 1], [1, 1], [2, 1], [1050000, 1], [0, 2], [1, 2], [2, 2],
        [17, 2], [5, 10], [100, 1000], [12345, 999999], [1048576, 1048576],
        [1050000, 1048573], [1000000, 999983], [999999, 1000000],
        [765432, 876543], [20, 97], [19, 95],
    ]


def _cases_p051():
    return [
        [""], ["abcdef\nghijklm"], ["abcdef"], ["aaaaa"], ["aaBAA"],
        ["zbcd"], ["ybcd"], ["YyyyyY"], ["AEIOUaeiou"], ["BcdfG"],
        ["a\tb\nc\rd"], ["\t\n\r"], ["Hello, World!"], ["12345"],
        ["café naïve ÅÆ"], ["汉语aei汉语"], ["uY_u"],
        ["aEi" * 200 + "yY"], ["pqrst" * 130], ["O" + "o" * 649],
    ]


def _cases_p068():
    return [
        [[]], [[4, 2, 3]], [[1, 2, 3]], [[5, 0, 3, 0, 4, 2]],
        [[1, 3, 5]], [[0]], [[2]], [[8, 6, 6, 4]], [[9, 8, 7, 2, 2]],
        [[10, 100, 4, 6, 2]], [[1000000000, 999999999, 0]],
        [[1] * 69 + [0]], [[2] * 70], [[1] * 70],
        [[42, 40, 40, 41, 0, 0]],
    ]


def _cases_p079():
    return [
        [0], [1], [2], [3], [15], [16], [32], [63], [64], [255], [256],
        [1023], [1024], [123456789], [10 ** 9], [10 ** 30],
        [10 ** 30 + 12345], [2 ** 100], [2 ** 100 - 1],
    ]


def _cases_p087():
    full_grid = [[(row * 14 + column * 5) % 17 - 8 for column in range(14)] for row in range(8)]
    return [
        [[], 1],
        [[[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1],
        [[[], [1], [1, 2, 3]], 3], [[], 1], [[[1, 2], [3, 4]], 9],
        [[[1, 1, 1]], 1], [[[-1, 0, -1], [0, -1]], -1],
        [[[0, 0], [], [0]], 0], [[[10 ** 9, 2], [10 ** 9]], 10 ** 9],
        [[[1], [2], [], [1], [1, 1]], 1], [full_grid, -8],
        [full_grid, 8], [full_grid, 100],
    ]


def _cases_p091():
    return [
        [""], ["Hello world"], ["The sky is blue. The sun is shining. I love this weather"],
        ["I"], ["I "], ["I am here"], [" I am here"], ["i am here"],
        ["Hi.I am here"], ["Hi!I am here?"], ["Hi? I am here! I think so."],
        ["I am. i am. I think"], ["This is I am here."], ["III am here."],
        ["I  am here."], ["I am here. You are there! I am bored?"],
        ["...I am here!!!i am no. I yes"], ["  I lead.   I follow.  "],
        ["One. Two? Three!"], ["I am. He is. I was. i will. I can"],
        ["I like periods... I still count"], [" I start. And I do not."],
    ]


def _cases_p097():
    return [
        [148, 412], [19, 28], [2020, 1851], [14, -15], [-13, 4],
        [13, -4], [-13, -4], [-19, -28], [-1, 9], [1, -9],
        [0, -123], [-0, 987], [-10, 20], [-11, 11], [-99, 101],
        [10000000000, -12345678901], [-10000000000, 9999999999],
        [9999999999, 8888888888], [-9999999999, -8888888888],
        [7, 0], [-7, 0], [123456789, 987654321], [-123456789, 987654321],
        [101, -102], [-10000000001, 10000000006],
    ]


def _cases_p108():
    huge = 10 ** 85 + 123456789
    return [
        [[]], [[-1, 11, -11]], [[1, 1, 2]], [[0]], [[0, 1, -1]],
        [[-12]], [[-21]], [[-100]], [[-101]], [[-110]], [[-111]],
        [[-123, 123, -1000, 1000]], [[-900, -901, -910, -911]],
        [[10, 20, 30, -10, -20, -30]], [[-2, -3, -9, -10]],
        [[huge, -huge]], [[10 ** 85, -10 ** 85]],
        [[99999999999999999999, -99999999999999999999]],
        [[index * (-1 if index % 2 else 1) for index in range(70)]],
    ]


def _cases_p117():
    return [
        ["", 0], ["", 2], ["Mary had a little lamb", 4],
        ["Mary had a little lamb", 3], ["simple white space", 2],
        ["Hello world", 4], ["Uncle sam", 3], ["a", 0], ["a e I oo", 0],
        ["y", 0], ["y", 1], ["Y ay oy", 1], ["Y ay oy", 0],
        ["rhythm sky cry", 3], ["rhythm sky cry", 0],
        ["a bb ccc dddd eeee", 2], ["a  bb   ccc    dddd", 3],
        ["AEIOU bcdF Ghjkl", 0], ["AEIOU bcdF Ghjkl", 3],
        ["one two three four five", 2], ["one two three four five", 3],
        ["a " * 100 + "bb", 0], ["a " * 100 + "bb", 2],
    ]


def _cases_p122():
    negatives = [[-10, -11, -45, -99, -100, 22], 5]
    return [
        [[111, 21, 3, 4000, 5, 6, 7, 8, 9], 4],
        [[111, 21, 3, 4000], 1], [[111, 21, 3, 4000], 4],
        [[99], 1], [[100], 1], [[-99], 1], [[-100], 1],
        [[-10, -11, -45, -99, -100, 22], 1], negatives,
        [[-98, 98, -100, 100, 0, -1, 1], 7],
        [[-45, 111, -55, 1000, -66], 5],
        [[-99, -100, 99, 100, -9, 9], 6],
        [[1000, 2000, 3000], 3], [[1, 2, 3], 3],
        [[-10, -20, -30, -40, -50, -60, -70, -80, -90], 9],
        [[100, -100] * 35, 70], [[-99] * 35 + [100] * 35, 70],
        [[10 ** 9, -(10 ** 9), 10, -10], 4],
    ]


def _cases_p129():
    grid_a = [[5, 9, 3], [4, 1, 6], [7, 8, 2]]
    grid_b = [[4, 3, 8], [1, 2, 7], [6, 9, 5]]
    grid_c = [[2, 4], [1, 3]]
    grid_d = [[25, 24, 23, 22, 21], [16, 17, 18, 19, 20], [15, 14, 1, 2, 3], [13, 12, 11, 10, 4], [8, 7, 6, 5, 9]]
    grid_e = [[11, 2, 9, 16], [12, 1, 4, 7], [3, 14, 5, 15], [10, 8, 13, 6]]
    return [
        [[[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3], [grid_a, 1],
        [grid_a, 2], [grid_a, 3], [grid_a, 8], [grid_a, 25],
        [grid_b, 2], [grid_b, 7], [grid_b, 18], [grid_c, 2],
        [grid_c, 5], [grid_c, 25], [grid_d, 1], [grid_d, 6],
        [grid_d, 25], [grid_e, 4], [grid_e, 17],
    ]


def _cases_p140():
    return [
        [""], ["Example"], ["Example 1"], [" Example 2"], [" Example   3"],
        [" "], ["  "], ["   "], ["    "], ["a  b"], ["a   b"],
        ["a    b"], ["a b  c   d    e"], ["  leading"], ["trailing   "],
        ["a\tb"], ["a \t b"], ["a\nb"], ["a \n  b"], ["a\rb"],
        ["汉语 测试"], ["汉语   测试"], ["\t  \n   \r"], ["a_b-c"],
        ["a" + " " * 600 + "b"], ["a  b\tc\nd   汉语"],
    ]


def _cases_p142():
    large = [3000000000, 1, -2, 3000000000, 3000000000, 5, 6, 7, 3000000000, 9, 10, 11, 3000000000]
    return [
        [[]], [[1, 2, 3]], [[-1, -5, 2, -1, -5]], [[0]], [[5]],
        [[1, 1, 1, 1]], [[1, 1, 1, 1, 1]], [[1, 2, 3, 4, 5, 6, 7, 8, 9]],
        [[-2, -3, -4, -5, -6, -7, -8, -9, -10, -11, -12, -13, -14]],
        [[1] * 70], [[index - 35 for index in range(70)]],
        [large], [[3000000000, 3000000000, -3000000000, 1, 2, 3, 4, 5, 6]],
        [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]],
    ]


def _cases_p148():
    cases = [[first, second] for first in _PLANETS for second in _PLANETS]
    cases += [
        ["Pluto", "Earth"], ["Earth", "Pluto"], ["", "Earth"], ["Earth", ""],
        ["Pluto", ""], ["Marss", "Venus"], ["Mercur", "Neptune"],
        ["Jupiter", "planet"], ["Sun", "Moon"], ["Earths", "Venus"],
    ]
    return cases


def _cases_p150():
    values = [
        -101, -100, -17, -3, -2, -1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9,
        10, 11, 15, 17, 19, 21, 23, 25, 29, 49, 51, 53, 77, 79, 89,
        91, 97, 99, 101, 121, 127, 128, 129, 7919, 7920, 7921,
    ]
    return [[n, 34, 12] for n in values] + [
        [7, -8, 99], [8, -8, 99], [2, 0, 1], [1, 0, 1], [-101, 0, 1],
        [7919, 1000000000, -1000000000], [7921, 1000000000, -1000000000],
    ]


_CASE_BUILDERS = {
    "P001": _cases_p001,
    "P003": _cases_p003,
    "P021": _cases_p021,
    "P044": _cases_p044,
    "P045": _cases_p045,
    "P049": _cases_p049,
    "P051": _cases_p051,
    "P068": _cases_p068,
    "P079": _cases_p079,
    "P087": _cases_p087,
    "P091": _cases_p091,
    "P097": _cases_p097,
    "P108": _cases_p108,
    "P117": _cases_p117,
    "P122": _cases_p122,
    "P129": _cases_p129,
    "P140": _cases_p140,
    "P142": _cases_p142,
    "P148": _cases_p148,
    "P150": _cases_p150,
}


_WORKER = r'''
import json
import os
import resource
import signal
import sys


class InputTimeout(BaseException):
    pass


def alarm_handler(signum, frame):
    raise InputTimeout()


def matches(actual, expected, comparison):
    if comparison == "float":
        return bool(abs(actual - expected) <= 1e-6)
    if comparison == "float_list":
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False
        return all(bool(abs(value - target) <= 1e-6) for value, target in zip(actual, expected))
    return bool(actual == expected)


def unpack_expected(value):
    if isinstance(value, list):
        return [unpack_expected(item) for item in value]
    if isinstance(value, dict) and set(value) == {"__grader_tuple__"}:
        return tuple(unpack_expected(item) for item in value["__grader_tuple__"])
    return value


request_path, result_path = sys.argv[1:3]
payload = {"ok": False, "results": []}
try:
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CPU, (28, 28))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    with open(request_path, "r", encoding="utf-8") as handle:
        request = json.load(handle)
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.setitimer(signal.ITIMER_REAL, 4.0)
    try:
        namespace = {
            "__name__": "__submission__",
            "__file__": request["source_path"],
            "__package__": None,
        }
        with open(request["source_path"], "r", encoding="utf-8") as handle:
            source = handle.read()
        exec(compile(source, request["source_path"], "exec"), namespace)
        function = namespace.get(request["function"])
        if not callable(function):
            raise TypeError("required function is missing")
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)

    results = []
    for arguments, expected in request["tests"]:
        signal.setitimer(signal.ITIMER_REAL, 4.0)
        try:
            actual = function(*arguments)
            expected = unpack_expected(expected)
            result = matches(actual, expected, request["comparison"])
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
        results.append(result)
        if not result:
            break
    payload = {"ok": True, "results": results}
except BaseException:
    payload = {"ok": False, "results": []}

try:
    with open(result_path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle)
except BaseException:
    pass
'''


def _kill_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        try:
            process.kill()
        except ProcessLookupError:
            pass


def verify(task_id: str, code: str) -> str:
    """Return PASS exactly when the submitted program passes all fixed tests."""
    try:
        if task_id not in _FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        cases = _CASE_BUILDERS[task_id]()
        reference = _REFERENCES[task_id]
        tests = [
            [copy.deepcopy(arguments), _pack_expected(reference(*copy.deepcopy(arguments)))]
            for arguments in cases
        ]
        comparison = "exact"
        if task_id == "P021":
            comparison = "float_list"
        elif task_id == "P045":
            comparison = "float"

        with tempfile.TemporaryDirectory(prefix="function_grader_") as directory:
            source_path = os.path.join(directory, "submission.py")
            request_path = os.path.join(directory, "request.json")
            result_path = os.path.join(directory, "result.json")
            with open(source_path, "w", encoding="utf-8") as handle:
                handle.write(code)
            with open(request_path, "w", encoding="utf-8") as handle:
                json.dump({
                    "source_path": source_path,
                    "function": _FUNCTIONS[task_id],
                    "comparison": comparison,
                    "tests": tests,
                }, handle)

            environment = os.environ.copy()
            environment["PYTHONHASHSEED"] = "0"
            environment["OMP_NUM_THREADS"] = "1"
            environment["OPENBLAS_NUM_THREADS"] = "1"
            process = subprocess.Popen(
                [sys.executable, "-I", "-c", _WORKER, request_path, result_path],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                cwd=directory,
                env=environment,
                start_new_session=True,
            )
            try:
                process.wait(timeout=_OVERALL_SECONDS)
            except subprocess.TimeoutExpired:
                _kill_process_group(process)
                process.wait()
                return "FAIL"
            if process.returncode != 0 or not os.path.isfile(result_path):
                return "FAIL"
            if os.path.getsize(result_path) > 1024 * 1024:
                return "FAIL"
            with open(result_path, "r", encoding="utf-8") as handle:
                payload = json.load(handle)

        results = payload.get("results")
        if not payload.get("ok") or not isinstance(results, list):
            return "FAIL"
        if len(results) != len(tests) or not all(result is True for result in results):
            return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
