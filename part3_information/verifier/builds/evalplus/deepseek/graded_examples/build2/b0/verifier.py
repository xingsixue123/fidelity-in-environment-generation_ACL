import math
import os
import pickle
import random
import re
import signal
import subprocess
import sys
import tempfile
import time


FUNCTIONS = {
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


_OUTER_TIMEOUT = 8.0


_RUNNER_SOURCE = r'''
import math
import pickle
import signal
import sys
import time


class _CaseTimeout(BaseException):
    pass


def _on_alarm(signum, frame):
    raise _CaseTimeout()


def _write_result(path, status, index=None, reason=""):
    try:
        with open(path, "w", encoding="utf-8") as stream:
            stream.write(status)
            if index is not None:
                stream.write("\n%d\n%s" % (index, reason))
    except BaseException:
        pass


def _equal(actual, expected):
    if isinstance(expected, bool):
        return type(actual) is bool and actual == expected

    if isinstance(expected, int):
        return type(actual) is int and actual == expected

    if isinstance(expected, float):
        if type(actual) not in (int, float):
            return False
        try:
            return math.isclose(float(actual), expected, rel_tol=1e-12, abs_tol=1e-12)
        except (OverflowError, ValueError):
            return False

    if isinstance(expected, str):
        return type(actual) is str and actual == expected

    if isinstance(expected, list):
        if type(actual) is not list or len(actual) != len(expected):
            return False
        return all(_equal(a, e) for a, e in zip(actual, expected))

    if isinstance(expected, tuple):
        if type(actual) is not tuple or len(actual) != len(expected):
            return False
        return all(_equal(a, e) for a, e in zip(actual, expected))

    if expected is None:
        return actual is None

    return actual == expected


def main():
    code_path, cases_path, result_path, function_name = sys.argv[1:5]

    try:
        with open(cases_path, "rb") as stream:
            cases = pickle.load(stream)
    except BaseException:
        _write_result(result_path, "FAIL", -1, "case-load")
        return

    namespace = {"__name__": "__submission__", "__file__": code_path}
    signal.signal(signal.SIGALRM, _on_alarm)
    signal.setitimer(signal.ITIMER_REAL, 2.0)
    try:
        with open(code_path, "r", encoding="utf-8") as stream:
            source = stream.read()
        exec(compile(source, code_path, "exec"), namespace, namespace)
    except BaseException as exc:
        _write_result(result_path, "FAIL", -1, "load:" + type(exc).__name__)
        return
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)

    function = namespace.get(function_name)
    if not callable(function):
        _write_result(result_path, "FAIL", -1, "missing-function")
        return

    deadline = time.monotonic() + 5.2

    for index, (args, expected) in enumerate(cases):
        if time.monotonic() >= deadline:
            _write_result(result_path, "FAIL", index, "total-timeout")
            return

        failure = ""
        matched = False
        signal.setitimer(signal.ITIMER_REAL, 0.75)
        try:
            actual = function(*args)
            matched = bool(_equal(actual, expected))
            if not matched:
                failure = "wrong-value"
        except _CaseTimeout:
            failure = "call-timeout"
        except BaseException as exc:
            failure = "exception:" + type(exc).__name__
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)

        if failure or not matched:
            _write_result(result_path, "FAIL", index, failure)
            return

    _write_result(result_path, "PASS")


if __name__ == "__main__":
    main()
'''


def _paren_groups(text):
    text = text.replace(" ", "")
    groups = []
    current = []
    depth = 0
    for char in text:
        if char in "()":
            current.append(char)
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                groups.append("".join(current))
                current = []
    return groups


def _random_paren_group(rng):
    parts = []
    for _ in range(rng.randrange(4)):
        if rng.random() < 0.5:
            parts.append(_random_paren_group(rng))
        else:
            parts.append("()")
    return "(" + "".join(parts) + ")"


def _base_string(x, base):
    if x == 0:
        return "0"
    digits = "0123456789"
    out = []
    while x:
        out.append(digits[x % base])
        x //= base
    return "".join(reversed(out))


def _signed_digit_sum(n):
    text = str(n)
    if text.startswith("-"):
        return -int(text[1]) + sum(int(ch) for ch in text[2:])
    return sum(int(ch) for ch in text)


def _is_prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    divisor = 3
    while divisor * divisor <= n:
        if n % divisor == 0:
            return False
        divisor += 2
    return True


def _minimum_path(grid, k):
    size = len(grid)
    row = col = None
    for r in range(size):
        for c in range(size):
            if grid[r][c] == 1:
                row, col = r, c
                break
        if row is not None:
            break

    directions = ((-1, 0), (1, 0), (0, -1), (0, 1))
    path = []
    for step in range(k):
        path.append(grid[row][col])
        if step + 1 == k:
            break
        choices = []
        for dr, dc in directions:
            nr, nc = row + dr, col + dc
            if 0 <= nr < size and 0 <= nc < size:
                choices.append((grid[nr][nc], nr, nc))
        _, row, col = min(choices)
    return path


def _planets_between(first, second):
    planets = (
        "Mercury", "Venus", "Earth", "Mars",
        "Jupiter", "Saturn", "Uranus", "Neptune",
    )
    if first not in planets or second not in planets:
        return ()
    left = planets.index(first)
    right = planets.index(second)
    if left > right:
        left, right = right, left
    return planets[left + 1:right]


def _build_cases(task_id):
    rng = random.Random(1000 + int(task_id[1:]))
    cases = []

    def add(args, expected):
        cases.append((tuple(args), expected))

    if task_id == "P001":
        samples = [
            "",
            "()",
            "(())",
            "()()()",
            "( ) (( )) (( )( ))",
            "( ) (( )) (( )( ))       ()()()",
            "(()()) ((())) () ((())()())",
            "(   ( )   )",
            "((()))(())(()())",
        ]
        for text in samples:
            add([text], _paren_groups(text))
        for _ in range(18):
            text = "".join(
                _random_paren_group(rng) for _ in range(rng.randrange(6))
            )
            spaced = []
            for char in text:
                spaced.append(char)
                if char in "()" and rng.random() < 0.35:
                    spaced.append(" " * rng.randrange(1, 4))
            if rng.random() < 0.4:
                spaced.insert(0, " " * rng.randrange(0, 3))
            if rng.random() < 0.4:
                spaced.append(" " * rng.randrange(0, 3))
            spaced = "".join(spaced)
            add([spaced], _paren_groups(spaced))

    elif task_id == "P003":
        samples = [[], [0], [1], [-1], [1, -1], [-1, 1], [1, 2, 3],
                   [1, 2, -4, 5], [1, -2, 1], [5, -3, -3, 7], [0, 0, -1]]
        for values in samples:
            add([values], _below_zero(values))
        for _ in range(16):
            values = [rng.randint(-12, 12) for _ in range(rng.randrange(21))]
            add([values], _below_zero(values))

    elif task_id == "P021":
        samples = [
            [1.0, 2.0, 3.0, 4.0, 5.0],
            [0.0, 1.0],
            [-1.0, 1.0],
            [10.0, 5.0, 2.5, 0.0, -2.5, -5.0, -10.0],
            [2.0, 49.9],
            [1.5, 1.5, 2.5, -3.25],
        ]
        for values in samples:
            add([values], _rescale(values))
        for _ in range(18):
            values = [round(rng.uniform(-100.0, 100.0), 3)
                      for _ in range(rng.randrange(2, 11))]
            while max(values) == min(values):
                values[0] = round(rng.uniform(-100.0, 100.0), 3)
            add([values], _rescale(values))

    elif task_id == "P044":
        samples = [(0, 2), (0, 3), (1, 3), (8, 3), (8, 2), (7, 2),
                   (10, 5), (8, 8), (100, 9), (2, 9)]
        for x, base in samples:
            add([x, base], _base_string(x, base))
        for _ in range(18):
            x = rng.randrange(0, 10001)
            base = rng.randrange(2, 10)
            add([x, base], _base_string(x, base))

    elif task_id == "P045":
        samples = [(5, 3), (10.5, 3.5), (1, 1), (2, 4),
                   (0.5, 0.25), (100, 0.01), (7.25, 8.5)]
        for a, h in samples:
            add([a, h], 0.5 * a * h)
        for _ in range(15):
            a = rng.choice([rng.randrange(1, 200), round(rng.uniform(0.01, 200.0), 3)])
            h = rng.choice([rng.randrange(1, 200), round(rng.uniform(0.01, 200.0), 3)])
            add([a, h], 0.5 * a * h)

    elif task_id == "P049":
        samples = [(3, 5), (1101, 101), (0, 101), (3, 11), (100, 101),
                   (0, 1), (19, 2), (0, 2), (1, 2), (10, 1), (1000, 97)]
        for n, p in samples:
            add([n, p], pow(2, n, p))
        for _ in range(18):
            n = rng.randrange(0, 3001)
            p = rng.randrange(1, 1001)
            add([n, p], pow(2, n, p))

    elif task_id == "P051":
        samples = [
            "", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd",
            "ybcd", "AEIOUaeiou", "The quick brown fox jumps over the lazy dog!",
            "123 !?\n", "rhythms", "Yy", "  a  ",
        ]
        for text in samples:
            add([text], _remove_vowels(text))
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 \n\t.,!?"
        for _ in range(20):
            text = "".join(rng.choice(alphabet) for _ in range(rng.randrange(81)))
            add([text], _remove_vowels(text))

    elif task_id == "P068":
        samples = [[], [1, 3, 5], [2, 1, 3], [4, 2, 3],
                   [5, 0, 3, 0, 4, 2], [10000, 1, 1, 7, 1, 1],
                   [1, 10000], [0], [2, 2, 2], [100000], [7, 6, 4, 8, 2]]
        for values in samples:
            add([values], _pluck(values))
        for _ in range(20):
            values = [rng.randrange(0, 100001) for _ in range(rng.randrange(31))]
            add([values], _pluck(values))

    elif task_id == "P079":
        samples = [0, 1, 2, 3, 7, 8, 15, 32, 100, 255, 256, 1000, 10**20]
        for value in samples:
            add([value], "db" + format(value, "b") + "db")
        for _ in range(15):
            value = rng.randrange(0, 10**9)
            add([value], "db" + format(value, "b") + "db")

    elif task_id == "P087":
        samples = [
            ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
            ([], 1),
            ([[], [1], [1, 2, 3]], 3),
            ([[1, 1, 1], [1], [1, 1]], 1),
            ([[-1, 2, -1], [3, -1], []], -1),
            ([[5, 4, 3], [2, 1]], 9),
        ]
        for nested, x in samples:
            add([nested, x], _get_row(nested, x))
        for _ in range(20):
            nested = [[rng.randrange(7) for _ in range(rng.randrange(7))]
                      for _ in range(rng.randrange(6))]
            x = rng.randrange(7)
            add([nested, x], _get_row(nested, x))

    elif task_id == "P091":
        samples = [
            "", "Hello world", "I am bored", "I", "I ", "I am bored.",
            "Hello. I am here.", "Hello? I am here! I am there.",
            "I am. I am. I am?", " i am", "This is I. I am.",
            "I am, I think", "Hello. I", "I am.I am", "  I  am...",
            "The sky is blue. The sun is shining. I love this weather",
            "Have you ever gone skydiving before? I did it once and it was amazing.",
            "Important things. I think.", "I am. Important",
        ]
        for text in samples:
            add([text], _is_bored(text))
        phrases = ["Hello", "I am here", "The sky is blue", "I",
                   "this is I", "I  think", "i am", "Weather? I am", "I am."]
        for _ in range(20):
            pieces = []
            for _ in range(rng.randrange(7)):
                pieces.append(rng.choice(phrases))
                pieces.append(rng.choice([" ", ".", "?", "!", ""]))
            text = "".join(pieces)
            add([text], _is_bored(text))

    elif task_id == "P097":
        samples = [(148, 412), (19, 28), (2020, 1851), (14, -15),
                   (-6, -9), (0, 5), (-10, 3), (-19, -28), (9, 9),
                   (1000001, 909)]
        for a, b in samples:
            add([a, b], (abs(a) % 10) * (abs(b) % 10))
        for _ in range(20):
            a = rng.randrange(-100000, 100001)
            b = rng.randrange(-100000, 100001)
            add([a, b], (abs(a) % 10) * (abs(b) % 10))

    elif task_id == "P108":
        samples = [[], [-1, 11, -11], [1, 1, 2], [-1, -2, 0],
                   [12, 23, 34, -45, -56, 0], [-123], [123], [-10], [10],
                   [0], [-99], [-19], [1000, -1001]]
        for values in samples:
            add([values], sum(1 for value in values if _signed_digit_sum(value) > 0))
        for _ in range(20):
            values = [rng.randrange(-100000, 100001) for _ in range(rng.randrange(31))]
            add([values], sum(1 for value in values if _signed_digit_sum(value) > 0))

    elif task_id == "P117":
        samples = [
            ("Mary had a little lamb", 4), ("Mary had a little lamb", 3),
            ("simple white space", 2), ("Hello world", 4), ("Uncle sam", 3),
            ("", 0), ("", 3), ("  Mary   had a little lamb  ", 4),
            ("A E I O U", 0), ("a  A   e", 0), ("rhythm", 6),
            ("XYZ", 3), ("a", 0),
            ("Python is a popular programming language", 4),
        ]
        for text, n in samples:
            add([text, n], _select_words(text, n))
        vocabulary = ["Mary", "had", "a", "little", "lamb", "Hello", "world",
                      "Uncle", "sam", "simple", "white", "space", "A", "I",
                      "rhythm", "xyz", "Python", "aeiou", "BB", "cat"]
        for _ in range(20):
            words = [rng.choice(vocabulary) for _ in range(rng.randrange(10))]
            text = (" " * rng.randrange(3)).join(words)
            if rng.random() < 0.3:
                text = " " * rng.randrange(1, 4) + text + " " * rng.randrange(1, 4)
            n = rng.randrange(8)
            add([text, n], _select_words(text, n))

    elif task_id == "P122":
        samples = [
            ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
            ([-100, -89, -77, -55, 900, -44, -22, -11], 7),
            ([-99, -88, -77, -66, -55, -44, -33, -22, -11], 5),
            ([99, 100, -99, -100, 0], 5), ([100], 1), ([-100], 1),
            ([0], 1), ([1, 2, 3], 2),
        ]
        for values, k in samples:
            add([values, k], _add_elements(values, k))
        for _ in range(20):
            values = [rng.randrange(-200, 201) for _ in range(rng.randrange(1, 31))]
            k = rng.randrange(1, len(values) + 1)
            add([values, k], _add_elements(values, k))

    elif task_id == "P129":
        samples = [
            ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 1),
            ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 2),
            ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3),
            ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
            ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 2),
            ([[1, 2], [3, 4]], 4),
            ([[4, 3], [2, 1]], 5),
        ]
        for grid, k in samples:
            add([grid, k], _minimum_path(grid, k))
        for _ in range(22):
            size = rng.randrange(2, 6)
            values = list(range(1, size * size + 1))
            rng.shuffle(values)
            grid = [values[r * size:(r + 1) * size] for r in range(size)]
            k = rng.choice([1, 2, 3, 4, size * size, size * size + 2,
                            rng.randrange(1, 21)])
            add([grid, k], _minimum_path(grid, k))

    elif task_id == "P140":
        samples = [
            "", " ", "  ", "   ", "    ", "a b", "a  b", "a   b", "a    b",
            "  a    b   ", "Hey    there!", "Mudasir Hanif ", "     ",
            "a     b c      d", " Example 2", " Example   3",
            "Example", "Example 1",
        ]
        for text in samples:
            add([text], _fix_spaces(text))
        alphabet = "abcXYZ012  "
        for _ in range(20):
            text = "".join(rng.choice(alphabet) for _ in range(rng.randrange(51)))
            add([text], _fix_spaces(text))

    elif task_id == "P142":
        samples = [[], [1, 2, 3], [-1, -5, 2, -1, -5], [0], [1] * 13,
                   [2, -3, 4, 5, -6, 7, 8, 9, -10, 11, 12, 13, 14]]
        for values in samples:
            add([values], _sum_squares(values))
        for _ in range(20):
            values = [rng.randrange(-10, 11) for _ in range(rng.randrange(21))]
            add([values], _sum_squares(values))

    elif task_id == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars",
                   "Jupiter", "Saturn", "Uranus", "Neptune")
        for first in planets:
            for second in planets:
                add([first, second], _planets_between(first, second))
        for first, second in [("Pluto", "Mars"), ("Earth", "earth"),
                              ("", "Mars"), ("Venus", "Vulcan")]:
            add([first, second], ())

    elif task_id == "P150":
        samples = [(7, 34, 12), (15, 8, 5), (-2, 0, 1), (2, 10, 20),
                   (1, 10, 20), (0, 10, 20), (97, 11, 22), (100, 11, 22),
                   (49, 33, 44), (121, 33, 44), (169, 33, 44),
                   (104729, 33, 44), (104730, 33, 44)]
        for n, x, y in samples:
            add([n, x, y], x if _is_prime(n) else y)
        for _ in range(22):
            n = rng.randrange(-50, 501)
            x = rng.randrange(-1000, 1001)
            y = rng.randrange(-1000, 1001)
            add([n, x, y], x if _is_prime(n) else y)

    else:
        raise ValueError("unknown task")

    return cases


def _below_zero(operations):
    total = 0
    for operation in operations:
        total += operation
        if total < 0:
            return True
    return False


def _rescale(numbers):
    low = min(numbers)
    high = max(numbers)
    span = high - low
    return [(value - low) / span for value in numbers]


def _remove_vowels(text):
    return "".join(char for char in text if char not in "aeiouAEIOU")


def _pluck(values):
    best_value = None
    best_index = None
    for index, value in enumerate(values):
        if value % 2 == 0 and (best_value is None or value < best_value):
            best_value = value
            best_index = index
    return [] if best_value is None else [best_value, best_index]


def _get_row(nested, x):
    result = []
    for row, values in enumerate(nested):
        for column in range(len(values) - 1, -1, -1):
            if values[column] == x:
                result.append((row, column))
    return result


def _is_bored(text):
    return sum(1 for sentence in re.split(r"[.?!]", text)
               if sentence.strip().startswith("I "))


def _select_words(text, n):
    vowels = set("aeiouAEIOU")
    result = []
    for word in text.split():
        consonants = sum(1 for char in word if char not in vowels)
        if consonants == n:
            result.append(word)
    return result


def _add_elements(values, k):
    return sum(value for value in values[:k] if abs(value) < 100)


def _fix_spaces(text):
    return re.sub(r" {3,}", "-", text).replace(" ", "_")


def _sum_squares(values):
    total = 0
    for index, value in enumerate(values):
        if index % 3 == 0:
            total += value ** 2
        elif index % 4 == 0:
            total += value ** 3
        else:
            total += value
    return total


def _run_submission(task_id, code):
    cases = _build_cases(task_id)
    function_name = FUNCTIONS[task_id]

    with tempfile.TemporaryDirectory(prefix="code_grader_") as directory:
        code_path = os.path.join(directory, "submission.py")
        cases_path = os.path.join(directory, "cases.pkl")
        result_path = os.path.join(directory, "result.txt")
        runner_path = os.path.join(directory, "runner.py")

        with open(code_path, "w", encoding="utf-8") as stream:
            stream.write(code)
        with open(cases_path, "wb") as stream:
            pickle.dump(cases, stream, protocol=4)
        with open(runner_path, "w", encoding="utf-8") as stream:
            stream.write(_RUNNER_SOURCE)

        process = subprocess.Popen(
            [sys.executable, runner_path, code_path, cases_path,
             result_path, function_name],
            cwd=directory,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            process.wait(timeout=_OUTER_TIMEOUT)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                pass
            try:
                process.wait(timeout=2.0)
            except BaseException:
                pass
            return False

        try:
            with open(result_path, "r", encoding="utf-8") as stream:
                result = stream.read()
        except BaseException:
            return False
        return result.splitlines()[0].strip() == "PASS"


def verify(task_id, code):
    try:
        if not isinstance(task_id, str) or task_id not in FUNCTIONS:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"
        return "PASS" if _run_submission(task_id, code) else "FAIL"
    except BaseException:
        return "FAIL"
