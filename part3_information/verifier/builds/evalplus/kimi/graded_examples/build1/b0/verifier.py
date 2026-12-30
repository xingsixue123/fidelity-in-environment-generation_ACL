"""Hidden verifier for the function-level tasks in this directory."""

import json
import math
import os
import random
import signal
import subprocess
import sys


_WORKER = r'''
import json
import math
import os
import sys


def encode(value):
    if value is None or type(value) in (bool, int, float, str):
        return value
    if type(value) is list:
        return {"kind": "list", "items": [encode(item) for item in value]}
    if type(value) is tuple:
        return {"kind": "tuple", "items": [encode(item) for item in value]}
    raise TypeError("unsupported result type: " + type(value).__name__)


def decode(value):
    if isinstance(value, list):
        return [decode(item) for item in value]
    if isinstance(value, dict) and value.get("kind") == "tuple":
        return tuple(decode(item) for item in value["items"])
    if isinstance(value, dict) and value.get("kind") == "list":
        return [decode(item) for item in value["items"]]
    return value


saved_output = os.dup(1)
saved_error = os.dup(2)
try:
    null_fd = os.open(os.devnull, os.O_WRONLY)
    os.dup2(null_fd, 1)
    os.dup2(null_fd, 2)
    os.close(null_fd)
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024,) * 2)
    except Exception:
        pass
    request = json.loads(sys.stdin.read())
    namespace = {"__name__": "__submission__"}
    try:
        exec(compile(request["code"], "<submission>", "exec"), namespace)
        function = namespace.get(request["function"])
        if not callable(function):
            raise TypeError("required function is missing or not callable")
        answers = [encode(function(*decode(args))) for args in request["cases"]]
        response = {"ok": True, "answers": answers}
    except BaseException as error:
        response = {"ok": False, "error": type(error).__name__}
    os.write(saved_output, json.dumps(response, allow_nan=False).encode("utf-8"))
finally:
    os.close(saved_output)
    os.close(saved_error)
'''


def _encode(value):
    if value is None or type(value) in (bool, int, float, str):
        return value
    if type(value) is list:
        return {"kind": "list", "items": [_encode(item) for item in value]}
    if type(value) is tuple:
        return {"kind": "tuple", "items": [_encode(item) for item in value]}
    raise TypeError("unsupported expected result")


def _same(actual, expected, approximate=False):
    if isinstance(expected, dict) and expected.get("kind") in ("list", "tuple"):
        return (
            isinstance(actual, dict)
            and actual.get("kind") == expected["kind"]
            and len(actual.get("items", ())) == len(expected["items"])
            and all(
                _same(got, want, approximate)
                for got, want in zip(actual["items"], expected["items"])
            )
        )
    if approximate and isinstance(expected, (int, float)) and not isinstance(expected, bool):
        return (
            isinstance(actual, (int, float))
            and not isinstance(actual, bool)
            and math.isfinite(actual)
            and math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-10)
        )
    return type(actual) is type(expected) and actual == expected


def _make_cases(arguments, reference):
    return [(list(args), _encode(reference(*args))) for args in arguments]


def _separate_paren_groups(text):
    groups, current = [], []
    depth = 0
    for char in text:
        if char.isspace():
            continue
        current.append(char)
        depth += 1 if char == "(" else -1
        if depth == 0:
            groups.append("".join(current))
            current = []
    return groups


def _p001():
    rng = random.Random(1001)
    arguments = [
        ("( ) (( )) (( )( ))",),
        ("( ) (( )) (( )( ))       ()()()",),
        ("",), ("   ",), ("()",), ("((()))",),
        ("(()()) ((())) () ((())()())",),
        ("()((())(()))()(())",),
        ("\n (\t()) \r () ",),
    ]

    def balanced(depth):
        pieces = ["("]
        for _ in range(rng.randrange(4)):
            if depth < 4 and rng.random() < 0.55:
                pieces.append(balanced(depth + 1))
            else:
                pieces.append("()")
        pieces.append(")")
        return "".join(pieces)

    for _ in range(30):
        groups = [balanced(0) for _ in range(rng.randrange(1, 6))]
        text = " " * rng.randrange(4) + (" " * rng.randrange(1, 5)).join(groups)
        arguments.append((text,))
    return _make_cases(arguments, _separate_paren_groups)


def _p003():
    def reference(operations):
        balance = 0
        for operation in operations:
            balance += operation
            if balance < 0:
                return True
        return False

    rng = random.Random(1003)
    arguments = [([],), ([1, 2, 3],), ([1, 2, -4, 5],), ([0, 0, 0],),
                 ([-1],), ([5, -5, -1, 100],), ([10, -9, -1],),
                 ([10**12, -(10**12), -1],)]
    arguments.extend(([rng.randint(-30, 30) for _ in range(rng.randrange(50))],)
                     for _ in range(100))
    return _make_cases(arguments, reference)


def _p021():
    def reference(numbers):
        low, high = min(numbers), max(numbers)
        return [(number - low) / (high - low) for number in numbers]

    rng = random.Random(1021)
    arguments = [([1.0, 2.0, 3.0, 4.0, 5.0],),
                 ([10.0, 5.0, 2.5, 0.0, -2.5, -5.0, -10.0],),
                 ([2.0, 49.9],), ([0, 1],), ([-4, -4, 2, -4, 1],),
                 ([1e-8, 2e-8, 4e-8],), ([-1e6, 0.5, 1e6],)]
    for _ in range(60):
        numbers = [rng.uniform(-1000, 1000) for _ in range(rng.randrange(2, 20))]
        if numbers[0] == numbers[1]:
            numbers[1] += 1.0
        arguments.append((numbers,))
    return _make_cases(arguments, reference)


def _p044():
    def reference(number, base):
        if number == 0:
            return "0"
        digits = []
        while number:
            digits.append(str(number % base))
            number //= base
        return "".join(reversed(digits))

    rng = random.Random(1044)
    arguments = [(number, base) for base in range(2, 10)
                 for number in (0, 1, base - 1, base, base + 1, 8, 81, 1000)]
    arguments.extend((rng.randrange(1000000), rng.randrange(2, 10)) for _ in range(80))
    return _make_cases(arguments, reference)


def _p045():
    rng = random.Random(1045)
    arguments = [(5, 3), (10.5, 3.5), (0, 4), (2, 4), (0.1, 0.2),
                 (1e-6, 3e-6), (123456, 0.125)]
    arguments.extend((rng.choice([rng.randrange(100), rng.uniform(0, 100)]),
                      rng.choice([rng.randrange(100), rng.uniform(0, 100)]))
                     for _ in range(80))
    return _make_cases(arguments, lambda a, h: a * h * 0.5)


def _p049():
    rng = random.Random(1049)
    arguments = [(3, 5), (1101, 101), (0, 101), (3, 11), (100, 101),
                 (0, 1), (19, 2), (1, 1), (12345, 1), (100000, 97),
                 (99999, 2147483647)]
    arguments.extend((rng.randrange(10000), rng.randrange(1, 2000)) for _ in range(80))
    return _make_cases(arguments, lambda n, p: pow(2, n, p))


def _p051():
    rng = random.Random(1051)
    arguments = [("",), ("abcdef\nghijklm",), ("abcdef",), ("aaaaa",),
                 ("aaBAA",), ("zbcd",), ("ybcdY",), ("AEIOUaeiou",),
                 ("Hello, World! 123",), ("rhythm",), ("ÅÉÜ æø",)]
    alphabet = "abcdeAEIOUaeiouyYxyzXYZ012 !?\n\t"
    arguments.extend(("".join(rng.choice(alphabet) for _ in range(rng.randrange(100))),)
                     for _ in range(70))
    return _make_cases(arguments, lambda text: "".join(c for c in text if c not in "aeiouAEIOU"))


def _p068():
    def reference(values):
        answer = []
        for index, value in enumerate(values):
            if value % 2 == 0 and (not answer or value < answer[0]):
                answer = [value, index]
        return answer

    rng = random.Random(1068)
    arguments = [([4, 2, 3],), ([1, 2, 3],), ([],), ([5, 0, 3, 0, 4, 2],),
                 ([10000, 1, 1, 7, 1, 1],), ([1, 3, 5],), ([2, 2, 0, 2],),
                 ([10**20 + 2, 10**20],)]
    arguments.extend(([rng.randrange(20001) for _ in range(rng.randrange(100))],)
                     for _ in range(80))
    return _make_cases(arguments, reference)


def _p079():
    rng = random.Random(1079)
    arguments = [(number,) for number in (0, 1, 2, 3, 4, 7, 8, 15, 16, 31, 32, 33, 255, 256)]
    arguments.extend((rng.randrange(10000000),) for _ in range(80))
    return _make_cases(arguments, lambda decimal: "db" + bin(decimal)[2:] + "db")


def _p087():
    def reference(rows, target):
        return [(row, column) for row, values in enumerate(rows)
                for column in range(len(values) - 1, -1, -1) if values[column] == target]

    rng = random.Random(1087)
    arguments = [([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
                 ([], 1), ([[], [1], [1, 2, 3]], 3), ([[1, 1, 1]], 1),
                 ([[-1, 0, -1], [], [0, -1]], -1), ([[1], [2]], 9)]
    for _ in range(80):
        rows = [[rng.randint(-4, 5) for _ in range(rng.randrange(12))]
                for _ in range(rng.randrange(12))]
        arguments.append((rows, rng.randint(-5, 6)))
    return _make_cases(arguments, reference)


def _p091():
    def reference(text):
        import re
        return sum(sentence.strip().startswith("I ") for sentence in re.split(r"[.?!]", text))

    rng = random.Random(1091)
    arguments = [("Hello world",), ("The sky is blue. The sun is shining. I love this weather",),
                 ("I",), ("I ",), ("I love it!",), ("I'm bored. I am too!",),
                 ("Have you ever gone skydiving before? I did it once and it was amazing.",),
                 ("I think so?Yes!I do.",), ("i am not. I, perhaps. I am.",),
                 ("...   I like this!!!",), ("",), ("Hello? I! I am here.",)]
    starts = ["I am", "I", "I'm", "i am", "We are", "I, perhaps", "  I like", "You are"]
    endings = ["", ".", "?", "!", ". ", "! ", "? "]
    for _ in range(70):
        text = "".join(rng.choice(starts) + " " + rng.choice(["here", "fine", "bored"])
                       + rng.choice(endings) for _ in range(rng.randrange(8)))
        arguments.append((text,))
    return _make_cases(arguments, reference)


def _p097():
    rng = random.Random(1097)
    arguments = [(148, 412), (19, 28), (2020, 1851), (14, -15), (-6, -9),
                 (-6, 9), (6, -9), (0, -99), (-100, -100), (-1, 1)]
    arguments.extend((rng.randint(-10**12, 10**12), rng.randint(-10**12, 10**12))
                     for _ in range(100))
    return _make_cases(arguments, lambda a, b: abs(a) % 10 * (abs(b) % 10))


def _p108():
    def reference(values):
        def digit_sum(number):
            digits = str(abs(number))
            total = sum(int(digit) for digit in digits)
            if number < 0:
                total -= 2 * int(digits[0])
            return total
        return sum(digit_sum(number) > 0 for number in values)

    rng = random.Random(1108)
    arguments = [([],), ([-1, 11, -11],), ([1, 1, 2],), ([-1, -2, 0],),
                 ([12, 23, 34, -45, -56, 0],), ([-100, -101, -102, -109],),
                 ([10, -10, 100, -100, 11, -11],)]
    arguments.extend(([rng.randint(-100000, 100000) for _ in range(rng.randrange(80))],)
                     for _ in range(90))
    return _make_cases(arguments, reference)


def _p117():
    def reference(text, count):
        consonants = set("bcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ")
        return [word for word in text.split()
                if sum(char in consonants for char in word) == count]

    rng = random.Random(1117)
    arguments = [("Mary had a little lamb", 4), ("Mary had a little lamb", 3),
                 ("simple white space", 2), ("Hello world", 4), ("Uncle sam", 3),
                 ("", 0), ("a e i o u", 0), ("a  e   i", 0), ("y Y yy", 1),
                 ("bcdf aeiou", 4), ("a b  ccc   dddd", 0), ("a b  ccc   dddd", 3)]
    words = ["a", "Mary", "little", "lamb", "rhythm", "Sky", "YELLOW", "b", "ccc", "Programming"]
    for _ in range(80):
        text = (" " * rng.randrange(3)).join(rng.choice(words) for _ in range(rng.randrange(15)))
        arguments.append((text, rng.randrange(9)))
    return _make_cases(arguments, reference)


def _p122():
    rng = random.Random(1122)
    arguments = [([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
                 ([-100, -89, -77, -55, 900, -44, -22, -11], 7),
                 ([-99, -88, -77, -66, -55, -44, -33, -22, -11], 5),
                 ([100, -100, 99, -99, 0], 5), ([1, 2, 3], 1), ([1000], 1)]
    for _ in range(100):
        values = [rng.randint(-2000, 2000) for _ in range(rng.randrange(1, 60))]
        arguments.append((values, rng.randrange(1, len(values) + 1)))
    return _make_cases(arguments, lambda values, k: sum(value for value in values[:k] if abs(value) < 100))


def _p129():
    def reference(grid, k):
        size = len(grid)
        position = next((row, column) for row in range(size) for column in range(size)
                        if grid[row][column] == 1)
        path = []
        for _ in range(k):
            row, column = position
            path.append(grid[row][column])
            neighbors = [(grid[next_row][next_column], next_row, next_column)
                         for next_row, next_column in ((row - 1, column), (row + 1, column),
                                                      (row, column - 1), (row, column + 1))
                         if 0 <= next_row < size and 0 <= next_column < size]
            position = min(neighbors)[1:]
        return path

    rng = random.Random(1129)
    arguments = [([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3),
                 ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
                 ([[2, 1], [3, 4]], 20), ([[4, 1], [2, 3]], 9)]
    for _ in range(60):
        size = rng.randrange(2, 8)
        values = list(range(1, size * size + 1))
        rng.shuffle(values)
        grid = [values[row * size:(row + 1) * size] for row in range(size)]
        arguments.append((grid, rng.randrange(1, 31)))
    return _make_cases(arguments, reference)


def _p140():
    def reference(text):
        import re
        return re.sub(r" {3,}", "-", text).replace(" ", "_")

    rng = random.Random(1140)
    arguments = [("Example",), ("Example 1",), (" Example 2",), (" Example   3",),
                 ("Hey    there!",), ("Mudasir Hanif ",), ("",), (" ",), ("  ",),
                 ("   ",), ("a  b   c    d",), ("   leading and trailing   ",),
                 ("a\tb\nc",), ("one  two three",)]
    for _ in range(80):
        pieces = []
        for _ in range(rng.randrange(15)):
            pieces.append(rng.choice(["a", "word", "!", "", "\t"]))
            pieces.append(" " * rng.randrange(7))
        arguments.append(("".join(pieces),))
    return _make_cases(arguments, reference)


def _p142():
    def reference(values):
        total = 0
        for index, value in enumerate(values):
            if index % 3 == 0:
                total += value ** 2
            elif index % 4 == 0:
                total += value ** 3
            else:
                total += value
        return total

    rng = random.Random(1142)
    arguments = [([1, 2, 3],), ([],), ([-1, -5, 2, -1, -5],),
                 ([1] * 13,), (list(range(13)),), ([-2] * 17,)]
    arguments.extend(([rng.randint(-20, 20) for _ in range(rng.randrange(40))],)
                     for _ in range(100))
    return _make_cases(arguments, reference)


def _p148():
    planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")

    def reference(first, second):
        if first not in planets or second not in planets:
            return ()
        low, high = sorted((planets.index(first), planets.index(second)))
        return planets[low + 1:high]

    arguments = [(first, second) for first in planets for second in planets]
    arguments.extend([("Jupiter", "Pluto"), ("pluto", "Mars"), ("earth", "Mars"),
                      ("", "Venus"), ("Mars", ""), ("Pluto", "Vulcan")])
    return _make_cases(arguments, reference)


def _p150():
    def prime(number):
        if number < 2:
            return False
        if number % 2 == 0:
            return number == 2
        for divisor in range(3, math.isqrt(number) + 1, 2):
            if number % divisor == 0:
                return False
        return True

    rng = random.Random(1150)
    numbers = [-100, -7, -2, -1, 0, 1, 2, 3, 4, 5, 7, 9, 15, 25, 49,
               97, 121, 561, 1105, 7919, 99991, 104729, 104730, 2147483647]
    numbers.extend(rng.randint(-100, 5000) for _ in range(80))
    arguments = [(number, "prime-" + str(number), "other-" + str(number)) for number in numbers]
    arguments.extend([(7, [1, 2], (3, 4)), (8, [1, 2], (3, 4)),
                      (2, None, False), (1, None, False)])
    return _make_cases(arguments, lambda n, x, y: x if prime(n) else y)


_BUILDERS = {
    "P001": (_p001, "separate_paren_groups"),
    "P003": (_p003, "below_zero"),
    "P021": (_p021, "rescale_to_unit"),
    "P044": (_p044, "change_base"),
    "P045": (_p045, "triangle_area"),
    "P049": (_p049, "modp"),
    "P051": (_p051, "remove_vowels"),
    "P068": (_p068, "pluck"),
    "P079": (_p079, "decimal_to_binary"),
    "P087": (_p087, "get_row"),
    "P091": (_p091, "is_bored"),
    "P097": (_p097, "multiply"),
    "P108": (_p108, "count_nums"),
    "P117": (_p117, "select_words"),
    "P122": (_p122, "add_elements"),
    "P129": (_p129, "minPath"),
    "P140": (_p140, "fix_spaces"),
    "P142": (_p142, "sum_squares"),
    "P148": (_p148, "bf"),
    "P150": (_p150, "x_or_y"),
}


def verify(task_id: str, code: str) -> str:
    """Return PASS when code satisfies all deterministic tests for task_id."""
    try:
        if task_id not in _BUILDERS or not isinstance(code, str) or len(code) > 2_000_000:
            return "FAIL"
        builder, function_name = _BUILDERS[task_id]
        cases = builder()
        request = {
            "code": code,
            "function": function_name,
            "cases": [_encode(args) for args, _ in cases],
        }
        process = subprocess.Popen(
            [sys.executable, "-I", "-c", _WORKER],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
        try:
            output, _ = process.communicate(
                json.dumps(request, allow_nan=False).encode("utf-8"), timeout=7
            )
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                process.kill()
            process.communicate()
            return "FAIL"
        if process.returncode != 0 or len(output) > 2_000_000:
            return "FAIL"
        response = json.loads(output.decode("utf-8"))
        if not response.get("ok") or len(response.get("answers", ())) != len(cases):
            return "FAIL"
        approximate = task_id in ("P021", "P045")
        for actual, (_, expected) in zip(response["answers"], cases):
            if not _same(actual, expected, approximate):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
