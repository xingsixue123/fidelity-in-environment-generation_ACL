import copy
import json
import math
import os
import re
import resource
import signal
import subprocess
import sys
import time


_INPUT_LIMIT = 4.0
_TOTAL_LIMIT = 28.0


def _ref_p001(text):
    text = text.replace(" ", "")
    groups = []
    start = 0
    depth = 0
    for index, char in enumerate(text):
        depth += 1 if char == "(" else -1
        if depth == 0:
            groups.append(text[start:index + 1])
            start = index + 1
    return groups


def _ref_p003(operations):
    balance = 0
    for operation in operations:
        balance += operation
        if balance < 0:
            return True
    return False


def _ref_p021(numbers):
    low = min(numbers)
    high = max(numbers)
    return [(number - low) / (high - low) for number in numbers]


def _ref_p044(number, base):
    if number == 0:
        return "0"
    digits = []
    while number:
        digits.append(str(number % base))
        number //= base
    return "".join(reversed(digits))


def _ref_p045(side, height):
    return side * height / 2


def _ref_p049(n, p):
    return pow(2, n, p)


def _ref_p051(text):
    return "".join(char for char in text if char not in "aeiouAEIOU")


def _ref_p068(arr):
    candidates = [(value, index) for index, value in enumerate(arr) if value % 2 == 0]
    return list(min(candidates)) if candidates else []


def _ref_p079(decimal):
    return "db" + bin(decimal)[2:] + "db"


def _ref_p087(lst, x):
    return [
        (row, column)
        for row, values in enumerate(lst)
        for column in range(len(values) - 1, -1, -1)
        if values[column] == x
    ]


def _ref_p091(text):
    return sum(sentence.strip().startswith("I ") for sentence in re.split(r"[.?!]", text))


def _ref_p097(a, b):
    return abs(a) % 10 * (abs(b) % 10)


def _ref_p108(arr):
    def digit_sum(number):
        digits = str(abs(number))
        total = sum(int(digit) for digit in digits)
        return total - 2 * int(digits[0]) if number < 0 else total

    return sum(digit_sum(number) > 0 for number in arr)


def _ref_p117(text, n):
    vowels = set("aeiouAEIOU")
    return [
        word
        for word in text.split()
        if sum(char not in vowels for char in word) == n
    ]


def _ref_p122(arr, k):
    return sum(value for value in arr[:k] if abs(value) < 100)


def _ref_p129(grid, k):
    size = len(grid)
    position = next(
        (row, column)
        for row in range(size)
        for column in range(size)
        if grid[row][column] == 1
    )
    path = []
    for _ in range(k):
        row, column = position
        path.append(grid[row][column])
        neighbors = []
        if row:
            neighbors.append((grid[row - 1][column], row - 1, column))
        if row + 1 < size:
            neighbors.append((grid[row + 1][column], row + 1, column))
        if column:
            neighbors.append((grid[row][column - 1], row, column - 1))
        if column + 1 < size:
            neighbors.append((grid[row][column + 1], row, column + 1))
        _, row, column = min(neighbors)
        position = (row, column)
    return path


def _ref_p140(text):
    return re.sub(r" +", lambda match: "-" if len(match.group()) > 2 else "_" * len(match.group()), text)


def _ref_p142(lst):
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


def _ref_p148(planet1, planet2):
    if planet1 not in _PLANETS or planet2 not in _PLANETS:
        return ()
    first = _PLANETS.index(planet1)
    second = _PLANETS.index(planet2)
    low, high = sorted((first, second))
    return _PLANETS[low + 1:high]


def _ref_p150(n, x, y):
    if n < 2:
        return y
    for divisor in range(2, math.isqrt(n) + 1):
        if n % divisor == 0:
            return y
    return x


def _cases(task_id):
    if task_id == "P001":
        strings = [
            "", "()", "( ) (( )) (( )( ))", "((()))(())()()",
            "(()) (()()) (())", "(" * 18 + ")" * 18 + " () (())",
            " ".join(["()", "(())", "(()())"] * 12),
            "((()(())))(()(()))", "( ( ( ) ) ) ( ) ( ( ) ( ) )",
        ]
        return [(text,) for text in strings]
    if task_id == "P003":
        arrays = [
            [], [0], [1, 2, 3], [1, 2, -4, 5], [-1], [5, -5],
            [5, -5, 0, -1], [10, -3, -7, 20], [10, -3, -8, 20],
            [10**9, -(10**9), 0], [0, 0, 0, -1, 10],
            [10**9] * 35 + [-(10**9)] * 34 + [-1],
            [(-1) ** index * (index + 1) * 1000000 for index in range(70)],
        ]
        return [(array,) for array in arrays]
    if task_id == "P021":
        arrays = [
            [1.0, 2.0, 3.0, 4.0, 5.0], [2.0, 1.0], [-5.0, 0.0, 5.0],
            [0.0, 10.0, 5.0, 10.0, 0.0], [-100.0, -99.0],
            [0.1, 0.2, 0.3, 0.15], [1000.0, 1000.001, 1000.002],
            [3.5, -2.25, 17.0, 3.5, 0.0], [1e-8, 2e-8, 4e-8],
            [float(((index * 37) % 71) - 35) / 7 for index in range(70)],
        ]
        return [(array,) for array in arrays]
    if task_id == "P044":
        pairs = [(0, base) for base in range(2, 10)]
        pairs += [(8, 3), (8, 2), (7, 2), (1, 2), (1, 9), (9, 2),
                  (10, 9), (63, 8), (64, 8), (100, 7), (255, 9),
                  (1024, 2), (999999, 6), (2**31 - 1, 3), (10**9, 9)]
        return pairs
    if task_id == "P045":
        return [(5, 3), (0, 3), (5, 0), (2, 4), (2.5, 4), (0.1, 0.2),
                (1e-8, 3e-8), (10**9, 10**9), (7.25, 11.5), (1, 0.3333333)]
    if task_id == "P049":
        return [(0, 1), (1, 1), (1050000, 1), (0, 2), (0, 101),
                (3, 5), (1101, 101), (3, 11), (100, 101), (1, 2),
                (2, 2), (3, 2), (10, 2), (10, 4), (10, 6), (17, 12),
                (1000, 1000), (12345, 99991), (100000, 1048576),
                (1048576, 1048575), (1050000, 1049999), (1050000, 1050000),
                (999999, 2), (999999, 999998), (500000, 17), (42, 49)]
    if task_id == "P051":
        strings = ["", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd",
                   "ybcdY", "aeiouAEIOU", "A\tE\nI\rO UyY", "áéíóúÀÉ", "中文AEIOU",
                   "YyYyYy", "A" * 325 + "b" * 325, "AaYy\t\n\ré中" * 65]
        return [(text,) for text in strings]
    if task_id == "P068":
        arrays = [[], [1, 3, 5], [4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2],
                  [0], [2, 0, 2, 0], [7, 9, 11, 8], [8, 7, 6, 8],
                  [10**12, 3, 10**12], [2] * 70,
                  [index * 2 + 1 for index in range(35)] + [100, 4, 4, 6] + [1] * 31]
        return [(array,) for array in arrays]
    if task_id == "P079":
        values = [0, 1, 2, 3, 4, 15, 16, 31, 32, 33, 255, 256, 1023,
                  1024, 123456789, 2**63 - 1, 2**100, 10**31, 10**31 + 12345]
        return [(value,) for value in values]
    if task_id == "P087":
        grids = [
            ([], 1), ([[], [1], [1, 2, 3]], 3),
            ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
            ([[1, 1, 1]], 1), ([[1, 2], [3, 4]], 9),
            ([[-1, 0, -1], [], [0, -1]], -1),
            ([[5] * 14, [], list(range(14)), [5, 3, 5, 3], [1], [2, 5], [3, 4], [5, 5, 1]], 5),
            ([[0] * length for length in [0, 1, 2, 3, 4, 5, 6, 7]], 0),
        ]
        return grids
    if task_id == "P091":
        strings = ["Hello world", "The sky is blue. The sun is shining. I love this weather",
                   "I", "i am bored", " I am here", "Hi.I am here",
                   "I am. I think?Yes!I win", "This is I am. not", "I  am here",
                   "  I am here  . You? i no!I", "III am", ".!?", "   ",
                   "One.Two?Three!Four", "I like this?i do not.I do!we I do"]
        return [(text,) for text in strings]
    if task_id == "P097":
        pairs = [(148, 412), (19, 28), (2020, 1851), (14, -15), (-13, 4),
                 (-13, -15), (-19, 28), (19, -28), (-1, -1), (-10, -20),
                 (0, -987), (-10000000000, -9999999999),
                 (10000000000, 9999999999), (-9999999999, 12345678901)]
        pairs += [(-value, factor) for value in range(10, 100) for factor in (3, -7)]
        return pairs
    if task_id == "P108":
        arrays = [[], [-1, 11, -11], [1, 1, 2], [0, -0], [10, -10, 101, -101],
                  [-102, -1002, -10002, -22, -23], [-9, -10, -19, -20, -29],
                  [10**85 - 1, -(10**85 - 123), 10**85, -(10**85)],
                  list(range(-35, 35)), [999999999999999999, -999999999999999999]]
        return [(array,) for array in arrays]
    if task_id == "P117":
        pairs = [("", 0), ("Mary had a little lamb", 4), ("Mary had a little lamb", 3),
                 ("simple white space", 2), ("Hello world", 4), ("Uncle sam", 3),
                 ("a e i o u A E y Y", 0), ("a e i o u A E y Y", 1),
                 ("rhythm", 6), ("rhythm", 0), ("a bb ccc y", 0),
                 ("a bb ccc y", 1), ("a bb ccc y", 2), ("a bb ccc y", 3),
                 ("AEIOU yYy bCdF sky fly", 0), ("AEIOU yYy bCdF sky fly", 2),
                 ("AEIOU yYy bCdF sky fly", 3), ("one  two   three", 2),
                 ("one  two   three", 3), ("a", 20)]
        return pairs
    if task_id == "P122":
        pairs = [([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
                 ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 9),
                 ([100], 1), ([99], 1), ([-10], 1), ([-99], 1),
                 ([-100], 1), ([-45, -10, -99, -100, 45, 100], 6),
                 ([-45, -10, -99, -100, 45, 100], 3),
                 ([-1, -9, 0, 9, 10, 99, 100, -100, 101, -101], 10),
                 ([111, 222, -45, 333, -67], 1), ([111, 222, -45, 333, -67], 5),
                 ([(-1) ** index * (index % 120) for index in range(70)], 70),
                 ([10**30, -(10**30), 88, -88], 4)]
        return pairs
    if task_id == "P129":
        grids = [
            [[1, 2], [3, 4]], [[4, 3], [2, 1]], [[2, 1], [4, 3]],
            [[1, 2, 3], [4, 5, 6], [7, 8, 9]],
            [[5, 9, 3], [4, 1, 6], [7, 8, 2]],
            [[9, 8, 7], [6, 5, 4], [3, 2, 1]],
            [[16, 2, 3, 13], [5, 11, 10, 8], [9, 7, 6, 12], [4, 14, 15, 1]],
            [[1, 16, 15, 14], [2, 13, 12, 11], [3, 10, 9, 8], [4, 5, 6, 7]],
            [[25, 2, 3, 4, 5], [24, 1, 6, 7, 8], [23, 15, 14, 13, 9],
             [22, 16, 17, 18, 10], [21, 20, 19, 12, 11]],
            [[1, 2, 25, 24, 23], [3, 4, 22, 21, 20], [5, 6, 19, 18, 17],
             [7, 8, 16, 15, 14], [9, 10, 11, 12, 13]],
        ]
        cases = []
        for index, grid in enumerate(grids):
            for k in ((1, 2, 3, 25) if index % 2 == 0 else (1, 4, 17, 25)):
                cases.append((grid, k))
        return cases
    if task_id == "P140":
        strings = ["", "Example", "Example 1", " Example 2", " Example   3",
                   "a  b", "a   b", "a    b", "   ", "  ", " ", "a          b",
                   " a  b   c    d ", "a\t b\n c\r", "中文  字符   保留", "no-break\tor\nnewline",
                   ("a " + "b  " + "c   " + "d    ") * 30]
        return [(text,) for text in strings]
    if task_id == "P142":
        arrays = [[], [1], [1, 2, 3], [-1, -5, 2, -1, -5],
                  [2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2],
                  [-3, -2, -1, -4, -5, -6, -7, -8, -9],
                  [3000000001, 0, 0, 3000000001, 3000000001],
                  [3000000001 if index % 3 == 0 else index for index in range(13)],
                  [3000000001 if index in (3, 4, 12) else (-1) ** index * index for index in range(70)],
                  [0] * 70, list(range(-35, 35))]
        return [(array,) for array in arrays]
    if task_id == "P148":
        cases = [(first, second) for first in _PLANETS for second in _PLANETS]
        cases += [("Pluto", "Earth"), ("Earth", "Pluto"), ("", "Mars"),
                  ("Mars", ""), ("Marse", "Earth"), ("Jupiter", "Satrun"),
                  ("Pluto", "")]
        return cases
    if task_id == "P150":
        values = list(range(-101, -90)) + [-1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9,
                  15, 25, 49, 77, 97, 101, 121, 169, 221, 509, 511, 7919,
                  7920, 7921, 4099, 4096, 2047, 2048]
        return [(n, "prime value", "other value") for n in values] + [
            (7, 34, 12), (15, 8, 5), (2, -10**20, 10**20), (1, None, [1, 2])]
    return []


_REFERENCES = {
    "P001": (_ref_p001, "separate_paren_groups"),
    "P003": (_ref_p003, "below_zero"),
    "P021": (_ref_p021, "rescale_to_unit"),
    "P044": (_ref_p044, "change_base"),
    "P045": (_ref_p045, "triangle_area"),
    "P049": (_ref_p049, "modp"),
    "P051": (_ref_p051, "remove_vowels"),
    "P068": (_ref_p068, "pluck"),
    "P079": (_ref_p079, "decimal_to_binary"),
    "P087": (_ref_p087, "get_row"),
    "P091": (_ref_p091, "is_bored"),
    "P097": (_ref_p097, "multiply"),
    "P108": (_ref_p108, "count_nums"),
    "P117": (_ref_p117, "select_words"),
    "P122": (_ref_p122, "add_elements"),
    "P129": (_ref_p129, "minPath"),
    "P140": (_ref_p140, "fix_spaces"),
    "P142": (_ref_p142, "sum_squares"),
    "P148": (_ref_p148, "bf"),
    "P150": (_ref_p150, "x_or_y"),
}


class _InputTimeout(BaseException):
    pass


def _alarm_handler(signum, frame):
    raise _InputTimeout()


def _matches(task_id, actual, expected):
    if task_id == "P021":
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False
        for value, target in zip(actual, expected):
            try:
                if not bool(abs(value - target) <= 1e-6):
                    return False
            except BaseException:
                return False
        return True
    if task_id == "P045":
        try:
            return bool(abs(actual - expected) <= 1e-6)
        except BaseException:
            return False
    try:
        return bool(actual == expected)
    except BaseException:
        return False


def _worker():
    channel = os.dup(1)
    try:
        with open(os.devnull, "wb") as null:
            os.dup2(null.fileno(), 1)
            os.dup2(null.fileno(), 2)
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_CPU, (25, 26))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
        payload = json.load(sys.stdin)
        task_id = payload["task_id"]
        code = payload["code"]
        reference, function_name = _REFERENCES[task_id]
        cases = _cases(task_id)
        prepared = [(args, reference(*copy.deepcopy(args))) for args in cases]
        namespace = {"__name__": "__submission__", "__file__": "<submission>"}
        exec(compile(code, "<submission>", "exec"), namespace)
        function = namespace.get(function_name)
        if not callable(function):
            raise ValueError("required function is missing")
        signal.signal(signal.SIGALRM, _alarm_handler)
        for index, (args, expected) in enumerate(prepared):
            signal.setitimer(signal.ITIMER_REAL, _INPUT_LIMIT)
            started = time.monotonic()
            try:
                actual = function(*copy.deepcopy(args))
                elapsed = time.monotonic() - started
                if elapsed > _INPUT_LIMIT or not _matches(task_id, actual, expected):
                    raise ValueError("wrong answer or input timeout at case %d" % index)
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
        result = {"verdict": "PASS"}
    except _InputTimeout:
        result = {"verdict": "FAIL"}
    except BaseException:
        result = {"verdict": "FAIL"}
    try:
        os.write(channel, json.dumps(result).encode("ascii"))
    except BaseException:
        pass


def verify(task_id: str, code: str) -> str:
    if task_id not in _REFERENCES or not isinstance(code, str):
        return "FAIL"
    process = None
    try:
        process = subprocess.Popen(
            [sys.executable, "-I", "-B", os.path.abspath(__file__), "--worker"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        payload = json.dumps({"task_id": task_id, "code": code}).encode("utf-8")
        try:
            output, _ = process.communicate(input=payload, timeout=_TOTAL_LIMIT)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                process.kill()
            process.communicate()
            return "FAIL"
        if process.returncode != 0:
            return "FAIL"
        try:
            return "PASS" if json.loads(output.decode("ascii")).get("verdict") == "PASS" else "FAIL"
        except BaseException:
            return "FAIL"
    except BaseException:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                try:
                    process.kill()
                except BaseException:
                    pass
        return "FAIL"
    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                pass


if __name__ == "__main__" and len(sys.argv) == 2 and sys.argv[1] == "--worker":
    _worker()
