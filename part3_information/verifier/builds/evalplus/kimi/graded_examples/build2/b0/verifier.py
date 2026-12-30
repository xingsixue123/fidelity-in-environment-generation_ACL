"""Hidden verifier for the function-level tasks in this batch.

The submitted program is never executed in this process.  Test data is made in
this process and interpreted by a small, self-contained worker subprocess.
"""

import ast
import contextlib
import math
import os
import random
import re
import select
import signal
import subprocess
import sys


_FUNCTION_NAMES = {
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

_TIMEOUT_SECONDS = 15
_MAX_SOURCE_LENGTH = 300_000


def _case(cases, args, expected, floating=False):
    cases.append((args, expected, floating))


def _min_path(grid, k):
    size = len(grid)
    positions = {
        grid[row][column]: (row, column)
        for row in range(size)
        for column in range(size)
    }
    row, column = positions[1]
    result = []
    for step in range(k):
        result.append(grid[row][column])
        if step + 1 == k:
            break
        neighbors = []
        for row_delta, column_delta in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            next_row = row + row_delta
            next_column = column + column_delta
            if 0 <= next_row < size and 0 <= next_column < size:
                neighbors.append(
                    (grid[next_row][next_column], next_row, next_column)
                )
        _, row, column = min(neighbors)
    return result


def _prime(number):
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


def _cases(task_id):
    """Return (positional arguments, expected result, float-comparison flag)."""
    cases = []
    rng = random.Random(9300 + int(task_id[1:]))

    if task_id == "P001":
        fixed = [
            ("( ) (( )) (( )( ))", ["()", "(())", "(()())"]),
            ("( ) (( )) (( )( ))       ()()()",
             ["()", "(())", "(()())", "()", "()", "()"]),
            ("(()()) ((())) () ((())()())",
             ["(()())", "((()))", "()", "((())()())"]),
            ("", []),
            ("     ", []),
            ("()", ["()"]),
            ("()()()", ["()", "()", "()"]),
            ("(((()))) (()(()))", ["(((())))", "(()(()))"]),
        ]
        for text, expected in fixed:
            _case(cases, (text,), expected)

        def group(depth):
            if depth == 0:
                return "()"
            return "(" + "".join(
                group(depth - 1) for _ in range(rng.randint(0, 3))
            ) + ")"

        for _ in range(15):
            groups = [group(rng.randint(0, 5)) for _ in range(rng.randint(1, 6))]
            text = ""
            for item in groups:
                for char in item:
                    text += " " * rng.randint(0, 2) + char
                text += " " * rng.randint(0, 3)
            _case(cases, (text,), groups)

    elif task_id == "P003":
        fixed = [
            [], [1, 2, 3], [1, 2, -4, 5], [-1], [0, 0, 0],
            [5, -5, -1, 100], [-5, 100], [10, -3, -3, -3, -1],
            [10**30, -(10**30), -1],
        ]
        for operations in fixed:
            balance = 0
            expected = False
            for operation in operations:
                balance += operation
                if balance < 0:
                    expected = True
                    break
            _case(cases, (operations,), expected)
        for _ in range(20):
            operations = [rng.randint(-30, 30) for _ in range(rng.randint(0, 35))]
            balance = 0
            expected = False
            for operation in operations:
                balance += operation
                if balance < 0:
                    expected = True
                    break
            _case(cases, (operations,), expected)

    elif task_id == "P021":
        fixed = [
            [1.0, 2.0, 3.0, 4.0, 5.0],
            [10.0, 5.0, 2.5, 0.0, -2.5, -5.0, -10.0],
            [2.0, 49.9], [0.0, 1.0], [-5.0, -1.0],
            [3.0, 3.0, 4.0, 3.0], [7, -2, 7, 0],
            [1e-9, 2e-9, 4e-9], [-1e100, 0.0, 1e100],
        ]
        for numbers in fixed:
            low, high = min(numbers), max(numbers)
            _case(cases, (numbers,), [(x - low) / (high - low) for x in numbers], True)
        for _ in range(15):
            numbers = [rng.uniform(-1000, 1000) for _ in range(rng.randint(2, 15))]
            if rng.random() < 0.5:
                numbers.append(numbers[0])
            low, high = min(numbers), max(numbers)
            _case(cases, (numbers,), [(x - low) / (high - low) for x in numbers], True)

    elif task_id == "P044":
        for x in [0, 1, 2, 7, 8, 9, 10, 31, 100, 255, 10**40 + 12345]:
            for base in [2, 3, 4, 5, 8, 9]:
                value = x
                digits = "0123456789"
                converted = "0" if value == 0 else ""
                while value:
                    converted = digits[value % base] + converted
                    value //= base
                _case(cases, (x, base), converted)

    elif task_id == "P045":
        fixed = [(5, 3), (10.5, 3.5), (0, 5), (5, 0), (1.25, 8.4),
                 (2.5, 2.5), (1000000, 0.000003), (1e50, 2e50)]
        for base, height in fixed:
            _case(cases, (base, height), base * height * 0.5, True)
        for _ in range(12):
            base = rng.uniform(0, 1000)
            height = rng.uniform(0, 1000)
            _case(cases, (base, height), base * height * 0.5, True)

    elif task_id == "P049":
        fixed = [(3, 5), (1101, 101), (0, 101), (3, 11), (100, 101),
                 (0, 1), (19, 2), (1, 1), (1000, 1), (17, 3), (10000, 97)]
        for exponent, modulus in fixed:
            _case(cases, (exponent, modulus), pow(2, exponent, modulus))
        for _ in range(18):
            exponent = rng.choice([0, 1, 2, 5, 31, 100, 1000, 100000])
            modulus = rng.choice([1, 2, 3, 4, 5, 7, 10, 11, 101, 1009, 2**31 - 1])
            _case(cases, (exponent, modulus), pow(2, exponent, modulus))

    elif task_id == "P051":
        fixed = ["", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd",
                 "ybcd", "AEIOUaeiou", "Yy yY", "Hello, World!", "12345",
                 "aEiOuA\nYoy", "rhythm", " \t\n"]
        for text in fixed:
            _case(cases, (text,), "".join(c for c in text if c not in "aeiouAEIOU"))
        alphabet = "aeiouAEIOUyYbcdfXYZ0123 \n!?"
        for _ in range(12):
            text = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 100)))
            _case(cases, (text,), "".join(c for c in text if c not in "aeiouAEIOU"))

    elif task_id == "P068":
        fixed = [[], [4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2],
                 [10000, 1, 1, 7, 1, 1], [1, 3, 5], [2, 2, 0, 0],
                 [1001, 1003, 10000, 9999], [8], [7]]
        for arr in fixed:
            even = [(value, index) for index, value in enumerate(arr) if value % 2 == 0]
            _case(cases, (arr,), list(min(even)) if even else [])
        for _ in range(15):
            arr = [rng.choice([0, 1, 2, 3, 4, 7, 1000, 1001, 10000])
                   for _ in range(rng.randint(0, 40))]
            even = [(value, index) for index, value in enumerate(arr) if value % 2 == 0]
            _case(cases, (arr,), list(min(even)) if even else [])

    elif task_id == "P079":
        values = [0, 1, 2, 3, 7, 8, 15, 16, 31, 32, 33, 63, 64, 255,
                  1023, 2**80 + 12345]
        values += [rng.randint(0, 2**40) for _ in range(15)]
        for decimal in values:
            _case(cases, (decimal,), "db" + bin(decimal)[2:] + "db")

    elif task_id == "P087":
        fixed = [
            ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
            ([], 1), ([[], [1], [1, 2, 3]], 3),
            ([[1, 1, 1], [], [1, 0, 1]], 1),
            ([[0, -1, 0], [0]], 0), ([[2], [3], []], 4),
        ]
        for lst, x in fixed:
            expected = [(row, column) for row, values in enumerate(lst)
                        for column in range(len(values) - 1, -1, -1)
                        if values[column] == x]
            _case(cases, (lst, x), expected)
        for _ in range(15):
            lst = [[rng.randint(-3, 4) for _ in range(rng.randint(0, 9))]
                   for _ in range(rng.randint(0, 8))]
            x = rng.randint(-3, 4)
            expected = [(row, column) for row, values in enumerate(lst)
                        for column in range(len(values) - 1, -1, -1)
                        if values[column] == x]
            _case(cases, (lst, x), expected)

    elif task_id == "P091":
        fixed = [
            "Hello world", "The sky is blue. The sun is shining. I love this weather",
            "I", "I am bored.", "Have you ever gone skydiving before? I did it once and it was amazing.",
            "I think so! You? I do.", "I am.I think", "  I am here", "i am not",
            "This is I am.", "I'm not sure. I am.", "I? I!", "", "...?!",
            "One. two? three! I am four. I am five?",
        ]
        for text in fixed:
            expected = sum(1 for sentence in re.split(r"[.?!]", text)
                           if sentence.strip().startswith("I "))
            _case(cases, (text,), expected)
        sentence_texts = ["I am here", "I like this", "hello there", "I", "I'm here",
                          "this is fine", "  I think so", "i am here"]
        for _ in range(15):
            text = " ".join(rng.choice(sentence_texts) + rng.choice([".", "?", "!"])
                            for _ in range(rng.randint(0, 8)))
            expected = sum(1 for sentence in re.split(r"[.?!]", text)
                           if sentence.strip().startswith("I "))
            _case(cases, (text,), expected)

    elif task_id == "P097":
        fixed = [(148, 412), (19, 28), (2020, 1851), (14, -15), (-6, -9),
                 (-14, -15), (0, 123), (-10, -20), (-101, 99),
                 (10**50 + 7, -(10**40 + 9))]
        for a, b in fixed:
            _case(cases, (a, b), (abs(a) % 10) * (abs(b) % 10))
        for _ in range(20):
            a, b = rng.randint(-10**8, 10**8), rng.randint(-10**8, 10**8)
            _case(cases, (a, b), (abs(a) % 10) * (abs(b) % 10))

    elif task_id == "P108":
        fixed = [[], [-1, 11, -11], [1, 1, 2], [-1, -2, 0],
                 [12, 23, 34, -45, -56, 0], [-19, -91, -109, -100, 0],
                 [10**50, -(10**50), 999999, -999999]]
        for arr in fixed:
            expected = 0
            for number in arr:
                text = str(number)
                if text.startswith("-"):
                    digit_sum = -int(text[1]) + sum(int(c) for c in text[2:])
                else:
                    digit_sum = sum(int(c) for c in text)
                expected += digit_sum > 0
            _case(cases, (arr,), expected)
        for _ in range(18):
            arr = [rng.randint(-100000, 100000) for _ in range(rng.randint(0, 30))]
            expected = 0
            for number in arr:
                text = str(number)
                digit_sum = (-int(text[1]) + sum(int(c) for c in text[2:])) \
                    if text.startswith("-") else sum(int(c) for c in text)
                expected += digit_sum > 0
            _case(cases, (arr,), expected)

    elif task_id == "P117":
        fixed = [
            ("Mary had a little lamb", 4), ("Mary had a little lamb", 3),
            ("simple white space", 2), ("Hello world", 4), ("Uncle sam", 3),
            ("", 0), ("     ", 0), ("a e i o u", 0), ("y Y", 1),
            ("a  b   a c", 0), ("a  b   a c", 1),
            ("BCD fgH Yyy", 3), ("A  a   E", 0),
        ]
        for text, number in fixed:
            expected = [word for word in text.split()
                        if sum(c.lower() in "bcdfghjklmnpqrstvwxyz" for c in word) == number]
            _case(cases, (text, number), expected)
        words = ["a", "e", "I", "Mary", "little", "lamb", "Python", "programming",
                 "y", "rhythm", "b", "white", "space", "Uncle", "sam"]
        for _ in range(15):
            selected = [rng.choice(words) for _ in range(rng.randint(0, 35))]
            text = " ".join(selected)
            if selected:
                text = "  " + text.replace(" ", "  ") + " "
            number = rng.randint(0, 8)
            expected = [word for word in text.split()
                        if sum(c.lower() in "bcdfghjklmnpqrstvwxyz" for c in word) == number]
            _case(cases, (text, number), expected)

    elif task_id == "P122":
        fixed = [([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
                 ([-100, -89, -77, -55, 900, -44, -22, -11], 7),
                 ([-99, -88, -77, -66, -55, -44, -33, -22, -11], 5),
                 ([100, -100, 99, -99, 0, 10], 6), ([1], 1), ([1000], 1)]
        for arr, k in fixed:
            _case(cases, (arr, k), sum(value for value in arr[:k] if abs(value) < 100))
        for _ in range(18):
            arr = [rng.randint(-1000, 1000) for _ in range(rng.randint(1, 40))]
            k = rng.randint(1, len(arr))
            _case(cases, (arr, k), sum(value for value in arr[:k] if abs(value) < 100))

    elif task_id == "P129":
        fixed = [
            ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3),
            ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
            ([[1, 2], [3, 4]], 5), ([[4, 3], [2, 1]], 4),
            ([[9, 2, 7], [8, 1, 3], [6, 5, 4]], 8),
            ([[4, 1, 2], [5, 6, 3], [9, 8, 7]], 12),
        ]
        for grid, k in fixed:
            _case(cases, (grid, k), _min_path(grid, k))
        for size, k in [(2, 2), (2, 20), (3, 2), (3, 7), (3, 30),
                        (4, 1), (4, 10), (4, 25), (5, 15), (6, 40)]:
            values = list(range(1, size * size + 1))
            rng.shuffle(values)
            grid = [values[row * size:(row + 1) * size] for row in range(size)]
            _case(cases, (grid, k), _min_path(grid, k))

    elif task_id == "P140":
        fixed = ["Example", "Example 1", " Example 2", " Example   3",
                 "Hey    there!", "Mudasir Hanif ", "", " ", "  ", "   ",
                 "a  b   c    d", " leading and trailing   ", "a\tb\n c",
                 "one     two  three   four", "no-spaces_here"]
        for text in fixed:
            _case(cases, (text,), re.sub(r" {3,}", "-", text).replace(" ", "_"))
        for _ in range(15):
            text = "".join(rng.choice(["a", "b", "!", " ", "  ", "   ", "    "])
                           for _ in range(rng.randint(0, 35)))
            _case(cases, (text,), re.sub(r" {3,}", "-", text).replace(" ", "_"))

    elif task_id == "P142":
        fixed = [[1, 2, 3], [], [-1, -5, 2, -1, -5],
                 [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
                 [2, -3, 4, -5, 6, -7, 8, -9, 10]]
        for lst in fixed:
            expected = sum(value ** 2 if index % 3 == 0 else
                           value ** 3 if index % 4 == 0 else value
                           for index, value in enumerate(lst))
            _case(cases, (lst,), expected)
        for _ in range(18):
            lst = [rng.randint(-20, 20) for _ in range(rng.randint(0, 35))]
            expected = sum(value ** 2 if index % 3 == 0 else
                           value ** 3 if index % 4 == 0 else value
                           for index, value in enumerate(lst))
            _case(cases, (lst,), expected)

    elif task_id == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
        for first in planets:
            for second in planets:
                left, right = sorted((planets.index(first), planets.index(second)))
                _case(cases, (first, second), tuple(planets[left + 1:right]))
        for first, second in [("Pluto", "Mars"), ("Earth", "pluto"), ("earth", "Mars"),
                              ("", "Mars"), ("Jupiter", "Neptune"), ("Earth", "Mercury")]:
            if first in planets and second in planets:
                left, right = sorted((planets.index(first), planets.index(second)))
                expected = tuple(planets[left + 1:right])
            else:
                expected = ()
            _case(cases, (first, second), expected)

    elif task_id == "P150":
        numbers = [-100, -2, -1, 0, 1, 2, 3, 4, 5, 7, 9, 15, 25, 49, 97,
                   101, 121, 127, 256, 104729, 104730]
        for number in numbers:
            _case(cases, (number, "prime-value", "other-value"),
                  "prime-value" if _prime(number) else "other-value")
        for _ in range(15):
            number = rng.randint(-1000, 10000)
            _case(cases, (number, number + 1000, number - 1000),
                  number + 1000 if _prime(number) else number - 1000)

    return cases


def _matches(actual, expected, floating):
    if not floating:
        try:
            return bool(actual == expected)
        except BaseException:
            return False
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False
        return all(_matches(a, e, True) for a, e in zip(actual, expected))
    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        try:
            return math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9)
        except (TypeError, ValueError, OverflowError):
            return False
    try:
        return bool(actual == expected)
    except BaseException:
        return False


_WORKER = r'''
import ast
import contextlib
import math
import os
import sys


def matches(actual, expected, floating):
    if not floating:
        try:
            return bool(actual == expected)
        except BaseException:
            return False
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False
        return all(matches(a, e, True) for a, e in zip(actual, expected))
    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        try:
            return math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9)
        except (TypeError, ValueError, OverflowError):
            return False
    try:
        return bool(actual == expected)
    except BaseException:
        return False


def main():
    task_id = sys.argv[1]
    source = sys.argv[2]
    cases = ast.literal_eval(sys.argv[3])
    function_name = sys.argv[4]
    status_fd = int(sys.argv[5])
    ok = False
    try:
        with open(os.devnull, "w") as sink:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                namespace = {"__name__": "submission"}
                exec(compile(source, "<submission>", "exec"), namespace, namespace)
                function = namespace.get(function_name)
                if not callable(function):
                    raise TypeError("required function is missing")
                for args, expected, floating in cases:
                    actual = function(*args)
                    if not matches(actual, expected, floating):
                        raise AssertionError("wrong result")
        ok = True
    except BaseException:
        ok = False
    if ok:
        try:
            os.write(status_fd, b"P")
        except BaseException:
            pass


main()
'''


def verify(task_id: str, code: str) -> str:
    """Return PASS only when the submitted function passes this task's tests."""
    read_fd = None
    write_fd = None
    process = None
    try:
        if task_id not in _FUNCTION_NAMES or not isinstance(code, str):
            return "FAIL"
        if len(code) > _MAX_SOURCE_LENGTH or "\x00" in code:
            return "FAIL"
        cases = _cases(task_id)
        payload = repr(cases)
        read_fd, write_fd = os.pipe()
        process = subprocess.Popen(
            [sys.executable, "-c", _WORKER, task_id, code, payload,
             _FUNCTION_NAMES[task_id], str(write_fd)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            pass_fds=(write_fd,),
            start_new_session=True,
        )
        os.close(write_fd)
        write_fd = None
        try:
            process.wait(timeout=_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                try:
                    process.kill()
                except BaseException:
                    pass
            process.wait()
            return "FAIL"
        status = b""
        if process.returncode == 0:
            readable, _, _ = select.select([read_fd], [], [], 0.1)
            if readable:
                status = os.read(read_fd, 1)
        return "PASS" if status == b"P" else "FAIL"
    except BaseException:
        return "FAIL"
    finally:
        for fd in (read_fd, write_fd):
            if fd is not None:
                try:
                    os.close(fd)
                except BaseException:
                    pass
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                try:
                    process.kill()
                except BaseException:
                    pass
            try:
                process.wait()
            except BaseException:
                pass
