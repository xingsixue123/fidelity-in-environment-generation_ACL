import math
import os
import pickle
import re
import signal
import subprocess
import sys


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
        x, digit = divmod(x, base)
        digits.append(str(digit))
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


def _is_bored(S):
    return sum(
        sentence.strip().startswith("I ")
        for sentence in re.split(r"[.?!]", S)
    )


def _multiply(a, b):
    return abs(a) % 10 * (abs(b) % 10)


def _count_nums(arr):
    def digit_sum(number):
        digits = str(abs(number))
        total = sum(int(digit) for digit in digits)
        if number < 0:
            total -= 2 * int(digits[0])
        return total

    return sum(digit_sum(number) > 0 for number in arr)


def _select_words(s, n):
    vowels = set("aeiouAEIOU")
    return [
        word for word in s.split()
        if sum(char not in vowels for char in word) == n
    ]


def _add_elements(arr, k):
    return sum(value for value in arr[:k] if -99 <= value <= 99)


def _min_path(grid, k):
    size = len(grid)
    start = next(
        (row, column)
        for row in range(size)
        for column in range(size)
        if grid[row][column] == 1
    )
    if k == 1:
        return [1]
    row, column = start
    neighbors = []
    for row_delta, column_delta in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        next_row = row + row_delta
        next_column = column + column_delta
        if 0 <= next_row < size and 0 <= next_column < size:
            neighbors.append(grid[next_row][next_column])
    other = min(neighbors)
    return [1 if index % 2 == 0 else other for index in range(k)]


def _fix_spaces(text):
    def replace(match):
        length = len(match.group())
        return "-" if length > 2 else "_" * length

    return re.sub(r" +", replace, text)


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


def _bf(planet1, planet2):
    planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
    if planet1 not in planets or planet2 not in planets:
        return ()
    first = planets.index(planet1)
    second = planets.index(planet2)
    if first > second:
        first, second = second, first
    return planets[first + 1:second]


def _x_or_y(n, x, y):
    if n < 2:
        return y
    for divisor in range(2, math.isqrt(n) + 1):
        if n % divisor == 0:
            return y
    return x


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


def _inputs(task_id):
    if task_id == "P001":
        deep = "(" * 18 + ")" * 18
        return [
            ("( ) (( )) (( )( ))",), ("",), ("()",), ("()()",),
            ("(()())",), ("(()) () (()(()))",), ("( ( ) )",),
            (deep,), (deep + " " + deep,), ("() (()) ((())) (((())))",),
            ("(" * 9 + ")" * 9 + " () " + "(())",),
        ]
    if task_id == "P003":
        return [
            ([],), ([1, 2, 3],), ([1, 2, -4, 5],), ([0, 0, 0],),
            ([-1],), ([1, -1],), ([1, -2, 100],), ([10, -5, -5],),
            ([10, -5, -6],), ([1000000000, -999999999, -2],),
            ([1000000000] * 35 + [-1000000000] * 35,),
            ([5, -8, 2, -1],), ([1, 1, -1, -1, -1],),
        ]
    if task_id == "P021":
        return [
            ([1.0, 2.0, 3.0, 4.0, 5.0],), ([0.0, 1.0],),
            ([-5.0, 0.0, 5.0],), ([2.0, 2.0, 8.0, 5.0],),
            ([10.0, -10.0, 0.0, 5.0, -5.0],),
            ([0.1, 0.2, 0.3, 0.4],), ([-1e12, 1e12, 0.0],),
            ([1e-12, 2e-12, 3e-12],), ([7, 3, 11, 5],),
            ([float((index * 37) % 71) for index in range(70)],),
            ([-1000.0, -999.0, -998.0, -997.0],),
        ]
    if task_id == "P044":
        values = [0, 1, 2, 7, 8, 9, 10, 63, 64, 255, 1000, 1000000000]
        return [(value, base) for base, value in zip(range(2, 10), values)] + [
            (0, 2), (0, 9), (8, 3), (8, 2), (7, 2), (123456789, 7),
            (999999937, 9), (42, 5), (42, 6),
        ]
    if task_id == "P045":
        return [
            (5, 3), (2, 2), (0, 9), (9, 0), (0.5, 0.5),
            (1.25, 8), (1000000000, 3), (0.000001, 0.000003),
            (17.5, 22.25), (6, 7),
        ]
    if task_id == "P049":
        return [
            (0, 1), (1, 1), (1000000, 1), (0, 2), (0, 101),
            (1, 2), (3, 5), (1101, 101), (3, 11), (100, 101),
            (10, 2), (11, 2), (20, 100), (999983, 99991),
            (1048576, 1048573), (1048575, 1048576), (765432, 999999),
            (1000000, 2), (123456, 1048576),
        ]
    if task_id == "P051":
        return [
            ("",), ("abcdef\nghijklm",), ("abcdef",), ("aaaaa",),
            ("aaBAA",), ("zbcd",), ("ybcd",), ("YyyyY",),
            ("AEIOUaeiou",), ("Rhythm\tand\nreason\r",),
            ("中文 AEIOU 中文",), ("a\tb\nc\rd",),
            ("q" * 300 + "AeIoU" + "y" * 300,),
            ("This is a long sentence.",), ("UUrYyaA",),
        ]
    if task_id == "P068":
        return [
            ([],), ([4, 2, 3],), ([1, 2, 3],), ([5, 0, 3, 0, 4, 2],),
            ([1, 3, 5, 7],), ([0],), ([2],), ([3],),
            ([8, 6, 6, 4, 4],), ([10, 2, 8, 2],),
            ([1000000000, 999999999, 0],), ([2] * 70,),
            ([1] * 69 + [0],), ([7, 11, 13, 17, 19, 22],),
        ]
    if task_id == "P079":
        return [
            (0,), (1,), (2,), (15,), (32,), (33,), (255,), (256,),
            (1023,), (123456789,), (10 ** 31,), (10 ** 31 - 1,),
            (987654321987654321987654321,), (2 ** 100,),
        ]
    if task_id == "P087":
        return [
            ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
            ([], 1), ([[], [1], [1, 2, 3]], 3), ([[]], 0),
            ([[1, 1, 1]], 1), ([[1, 2], [3, 4]], 5),
            ([[-1, 0, -1], [], [0, -1]], -1),
            ([[0] * 14 for _ in range(8)], 0),
            ([list(range(14)), list(range(13, -1, -1)), [], [7, 7], [8, 7]], 7),
            ([[2], [3], [4], [5], [6], [7], [8], [2]], 2),
        ]
    if task_id == "P091":
        return [
            ("Hello world",),
            ("The sky is blue. The sun is shining. I love this weather",),
            ("",), ("I",), (" I am here",), ("i am here",),
            ("Hi.I am here",), ("I am here",), ("I am here.",),
            ("I think. You do! I see?",), ("Wait!I know.I agree",),
            ("He said I am here.",), ("I  am here",),
            ("i start. I finish. in between! I again?",),
            ("...   I am surrounded ...",), ("No boredom? Really! Fine.",),
            ("I" + " am" * 150 + ". " + "Not I am. I count",),
            ("   i am lowercase.   I am uppercase",),
        ]
    if task_id == "P097":
        return [
            (148, 412), (19, 28), (2020, 1851), (14, -15),
            (-13, 4), (-13, -4), (13, -4), (-19, 28), (19, -28),
            (-2020, -1851), (0, -99), (-100, 0), (-1, -1),
            (-9999999999, 9999999999), (10000000000, -12345678901),
            (-10000000000, -10000000000), (-27, 38), (-27, -38),
            (7, -10000000003), (-9876543210, 17),
        ]
    if task_id == "P108":
        return [
            ([],), ([-1, 11, -11],), ([1, 1, 2],), ([0],),
            ([0, -1, -10, -100, -1000],), ([-102, -103, -110, -111],),
            ([-123, -321, -900, -901],), ([-999, 999],),
            ([10 ** 85, -(10 ** 85), -(10 ** 85) + 2],),
            ([123456789012345678901234567890, -123456789012345678901234567890],),
            ([-2, -20, -21, -22, -23, -29],),
            ([number for number in range(-35, 35)],),
            ([0] * 70,), ([1, -1] * 35,),
        ]
    if task_id == "P117":
        return [
            ("Mary had a little lamb", 4), ("Mary had a little lamb", 3),
            ("simple white space", 2), ("Hello world", 4),
            ("Uncle sam", 3), ("", 0), ("", 3), ("a", 0),
            ("a e I O U", 0), ("a b c d", 0), ("a b c d", 1),
            ("y Y yy Ae", 1), ("Rhythm", 6), ("Rhythm", 5),
            ("  Mary   had a   little lamb  ", 3),
            ("AEIOU y yyy sky fly why", 0), ("AEIOU y yyy sky fly why", 1),
            ("bcdfghjklmnpqrstvwxyz", 20),
            (("ae " * 20 + "word " * 20 + "xyz " * 20).strip(), 0),
            (("ae " * 20 + "word " * 20 + "xyz " * 20).strip(), 1),
            (("ae " * 20 + "word " * 20 + "xyz " * 20).strip(), 2),
        ]
    if task_id == "P122":
        return [
            ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
            ([1], 1), ([100], 1), ([-100], 1), ([-99], 1),
            ([-10, -45, -99, -100, 10, 99, 100], 7),
            ([111, -45, 1000, -10, 3], 2),
            ([111, -45, 1000, -10, 3], 5),
            ([0, -0, 99, -99, 100, -100], 6),
            ([1000, 2000, 3000], 3), ([-98] * 20 + [100] * 20, 40),
            ([-100, -99, -10, -9, 9, 10, 99, 100], 8),
            ([1000000000, -1000000000, 42, -42], 4),
            ([value for value in range(-35, 35)], 70),
            ([99, 98, 97, -97, -98, -99, 1000], 1),
        ]
    if task_id == "P129":
        grids = [
            [[1, 2], [3, 4]],
            [[4, 3], [2, 1]],
            [[2, 1], [4, 3]],
            [[1, 2, 3], [4, 5, 6], [7, 8, 9]],
            [[5, 9, 3], [4, 1, 6], [7, 8, 2]],
            [[9, 8, 7], [6, 1, 2], [5, 4, 3]],
            [[1, 16, 15, 14], [2, 13, 12, 11], [3, 10, 9, 8], [4, 5, 6, 7]],
            [[16, 15, 14, 13], [12, 1, 2, 11], [10, 3, 4, 9], [8, 7, 6, 5]],
            [[25, 24, 23, 22, 21], [20, 19, 18, 17, 16], [15, 14, 1, 2, 13], [12, 11, 10, 3, 4], [9, 8, 7, 6, 5]],
            [[1, 2, 3, 4, 5], [10, 9, 8, 7, 6], [11, 12, 13, 14, 15], [20, 19, 18, 17, 16], [21, 22, 23, 24, 25]],
            [[6, 7, 8, 9, 10], [5, 4, 3, 2, 11], [24, 25, 1, 12, 13], [23, 22, 21, 20, 14], [19, 18, 17, 16, 15]],
        ]
        path_lengths = [1, 2, 3, 4, 5, 8, 13, 24, 25]
        return [(grid, k) for grid, k in zip(grids, path_lengths)] + [
            (grids[3], 25), (grids[6], 25), (grids[8], 2), (grids[8], 25),
        ]
    if task_id == "P140":
        return [
            ("Example",), ("Example 1",), (" Example 2",), (" Example   3",),
            ("",), (" ",), ("  ",), ("   ",), ("    ",),
            ("a  b   c    d     e",), ("a\tb\nc\rd",),
            ("中文  测试   文本",), ("\t  \n   \r",),
            ("a" + " " * 300 + "b" + " " * 299 + "c",),
            ("one_two  three   four",), ("end  ",), ("start   middle end",),
        ]
    if task_id == "P142":
        return [
            ([1, 2, 3],), ([],), ([-1, -5, 2, -1, -5],),
            ([0],), ([1] * 13,), ([-1] * 13,),
            ([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13],),
            ([0, 0, 0, 0, 3000000000],),
            ([3000000000, -3000000000, 7, 11, -3000000000, 13, 17, 19, 3000000000],),
            ([3000000000] * 12,), ([-3000000000] * 13,),
            ([(index % 7 - 3) * 1000000000 for index in range(70)],),
            ([2, -3, 5, -7, 11, -13, 17, -19, 23, 29, -31, 37, -41],),
        ]
    if task_id == "P148":
        return [
            ("Jupiter", "Neptune"), ("Earth", "Mercury"),
            ("Mercury", "Uranus"), ("Mercury", "Neptune"),
            ("Neptune", "Mercury"), ("Venus", "Mars"),
            ("Mars", "Venus"), ("Mercury", "Venus"),
            ("Venus", "Mercury"), ("Earth", "Earth"),
            ("Pluto", "Mars"), ("Mars", "Pluto"), ("", "Earth"),
            ("Earth", ""), ("Mrcury", "Venus"), ("Jupiterr", "Neptune"),
            ("Saturn", "Jupiter"), ("Uranus", "Saturn"),
        ]
    if task_id == "P150":
        return [
            (7, 34, 12), (15, 8, 5), (-101, 11, 22), (-100, 11, 22),
            (-13, 11, 22), (-2, 11, 22), (-1, 11, 22), (0, 11, 22),
            (1, 11, 22), (2, -5, 9), (3, "prime", "not"),
            (4, "prime", "not"), (5, 0, 1), (9, 10, 20),
            (25, 10, 20), (49, 10, 20), (97, 10, 20),
            (7919, 123456789, -123456789), (7920, 123456789, -123456789),
            (7921, 123456789, -123456789), (7883, 1, 0),
            (1, 0, 0), (-101, "x", "y"),
        ]
    return None


_RUNNER = r'''
import os
import pickle
import resource
import select
import signal
import sys
import time


def matches(task_id, actual, expected):
    try:
        if task_id == "P021":
            if not isinstance(actual, list) or len(actual) != len(expected):
                return False
            return all(bool(abs(value - target) <= 1e-6) for value, target in zip(actual, expected))
        if task_id == "P045":
            return bool(abs(actual - expected) <= 1e-6)
        return bool(actual == expected)
    except BaseException:
        return False


def alarm_handler(signum, frame):
    raise TimeoutError()


def finish(result):
    try:
        os.write(int(sys.argv[1]), result)
    except BaseException:
        pass
    os._exit(0)


try:
    memory_limit = 512 * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (memory_limit, memory_limit))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CPU, (28, 28))
    job = pickle.load(sys.stdin.buffer)
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.alarm(4)
    namespace = {"__name__": "__main__"}
    try:
        exec(compile(job["code"], "<submission>", "exec"), namespace)
    finally:
        signal.alarm(0)
    function = namespace.get(job["function"])
    if not callable(function):
        finish(b"FAIL")
    for args, expected in job["cases"]:
        read_fd, write_fd = os.pipe()
        child_pid = os.fork()
        if child_pid == 0:
            status = b"0"
            try:
                os.close(read_fd)
                os.setsid()
                resource.setrlimit(resource.RLIMIT_CPU, (4, 4))
                actual = function(*args)
                if matches(job["task_id"], actual, expected):
                    status = b"1"
            except BaseException:
                status = b"0"
            try:
                os.write(write_fd, status)
            except BaseException:
                pass
            os._exit(0)
        os.close(write_fd)
        ready = select.select([read_fd], [], [], 4.0)[0]
        if not ready:
            try:
                os.killpg(child_pid, signal.SIGKILL)
            except BaseException:
                try:
                    os.kill(child_pid, signal.SIGKILL)
                except BaseException:
                    pass
            os.close(read_fd)
            os.waitpid(child_pid, 0)
            finish(b"FAIL")
        try:
            status = os.read(read_fd, 1)
        except BaseException:
            status = b""
        os.close(read_fd)
        try:
            os.waitpid(child_pid, 0)
        except BaseException:
            pass
        if status != b"1":
            finish(b"FAIL")
    finish(b"PASS")
except BaseException:
    finish(b"FAIL")
'''


def verify(task_id: str, code: str) -> str:
    read_fd = None
    process = None
    try:
        if task_id not in _REFERENCES or not isinstance(code, str):
            return "FAIL"
        inputs = _inputs(task_id)
        reference = _REFERENCES[task_id]
        cases = [(args, reference(*args)) for args in inputs]
        function_name = reference.__name__[1:]
        if task_id == "P129":
            function_name = "minPath"
        job = pickle.dumps({
            "task_id": task_id,
            "function": function_name,
            "code": code,
            "cases": cases,
        }, protocol=5)
        read_fd, write_fd = os.pipe()
        environment = os.environ.copy()
        environment["PYTHONHASHSEED"] = "0"
        process = subprocess.Popen(
            [sys.executable, "-c", _RUNNER, str(write_fd)],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            pass_fds=(write_fd,),
            start_new_session=True,
            env=environment,
        )
        os.close(write_fd)
        try:
            process.communicate(input=job, timeout=28)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                process.kill()
            process.communicate()
            return "FAIL"
        if process.returncode != 0:
            return "FAIL"
        result = os.read(read_fd, 4)
        return "PASS" if result == b"PASS" else "FAIL"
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
        if read_fd is not None:
            try:
                os.close(read_fd)
            except OSError:
                pass
