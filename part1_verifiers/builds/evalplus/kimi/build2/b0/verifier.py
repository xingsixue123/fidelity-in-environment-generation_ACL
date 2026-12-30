"""Subprocess-based verifier for the function-level tasks in this batch."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
from typing import Any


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


def verify(task_id: str, code: str) -> str:
    """Return PASS only when the submission completes all tests for task_id."""
    try:
        if task_id not in _FUNCTIONS or not isinstance(code, str) or not code.strip():
            return "FAIL"
        if len(code.encode("utf-8")) > 200_000:
            return "FAIL"
        worker = os.path.join(os.path.dirname(os.path.abspath(__file__)), "verifier.py")
        with tempfile.TemporaryFile(mode="w+t", encoding="utf-8") as output:
            process = subprocess.Popen(
                [sys.executable, "-I", worker, "--worker", task_id],
                stdin=subprocess.PIPE,
                stdout=output,
                stderr=subprocess.DEVNULL,
                text=True,
                start_new_session=os.name == "posix",
            )
            try:
                process.communicate(code, timeout=24)
            except subprocess.TimeoutExpired:
                if os.name == "posix":
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                else:
                    process.kill()
                process.communicate()
                return "FAIL"
            output.seek(0)
            stdout = output.read()
        if process.returncode != 0:
            return "FAIL"
        marker = "__VERIFIER_RESULT_7F3A91__:"
        for line in reversed(stdout.splitlines()):
            if line.startswith(marker):
                return "PASS" if line[len(marker):].strip() == "PASS" else "FAIL"
        return "FAIL"
    except BaseException:
        return "FAIL"


def _reference(task_id: str, *args: Any) -> Any:
    if task_id == "P001":
        groups = []
        current = []
        depth = 0
        for char in args[0]:
            if char == " ":
                continue
            current.append(char)
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if depth == 0:
                    groups.append("".join(current))
                    current = []
        return groups
    if task_id == "P003":
        balance = 0
        for operation in args[0]:
            balance += operation
            if balance < 0:
                return True
        return False
    if task_id == "P021":
        low, high = min(args[0]), max(args[0])
        return [(value - low) / (high - low) for value in args[0]]
    if task_id == "P044":
        value, base = args
        if value == 0:
            return "0"
        digits = []
        while value:
            digits.append(str(value % base))
            value //= base
        return "".join(reversed(digits))
    if task_id == "P045":
        return args[0] * args[1] / 2
    if task_id == "P049":
        exponent, modulus = args
        return pow(2, exponent, modulus)
    if task_id == "P051":
        return "".join(char for char in args[0] if char not in "aeiouAEIOU")
    if task_id == "P068":
        candidates = [(value, index) for index, value in enumerate(args[0]) if value % 2 == 0]
        return list(min(candidates)) if candidates else []
    if task_id == "P079":
        return "db" + format(args[0], "b") + "db"
    if task_id == "P087":
        matrix, target = args
        return [
            (row, column)
            for row, values in enumerate(matrix)
            for column in range(len(values) - 1, -1, -1)
            if values[column] == target
        ]
    if task_id == "P091":
        import re

        count = 0
        for sentence in re.split(r"[.?!]", args[0]):
            words = sentence.strip().split()
            if words and words[0] == "I":
                count += 1
        return count
    if task_id == "P097":
        return abs(args[0]) % 10 * (abs(args[1]) % 10)
    if task_id == "P108":
        def digit_sum(number: int) -> int:
            digits = [int(char) for char in str(abs(number))]
            if number < 0:
                digits[0] = -digits[0]
            return sum(digits)

        return sum(digit_sum(number) > 0 for number in args[0])
    if task_id == "P117":
        text, wanted = args
        return [
            word
            for word in text.split()
            if sum(char.lower() not in "aeiou" for char in word) == wanted
        ]
    if task_id == "P122":
        values, count = args
        return sum(value for value in values[:count] if abs(value) < 100)
    if task_id == "P129":
        grid, length = args
        size = len(grid)
        positions = [(row, column) for row in range(size) for column in range(size)]
        paths = {(row, column): (grid[row][column],) for row, column in positions}
        for _ in range(1, length):
            following = {}
            for row, column in positions:
                choices = []
                for next_row, next_column in (
                    (row - 1, column),
                    (row + 1, column),
                    (row, column - 1),
                    (row, column + 1),
                ):
                    if 0 <= next_row < size and 0 <= next_column < size:
                        choices.append((grid[row][column],) + paths[(next_row, next_column)])
                following[(row, column)] = min(choices)
            paths = following
        return list(min(paths.values()))
    if task_id == "P140":
        import re

        return re.sub(r" +", lambda match: "-" if len(match.group()) > 2 else "_" * len(match.group()), args[0])
    if task_id == "P142":
        total = 0
        for index, value in enumerate(args[0]):
            if index % 3 == 0:
                total += value * value
            elif index % 4 == 0:
                total += value ** 3
            else:
                total += value
        return total
    if task_id == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
        first, second = args
        if first not in planets or second not in planets:
            return ()
        left, right = sorted((planets.index(first), planets.index(second)))
        return planets[left + 1:right]
    if task_id == "P150":
        number, prime_value, other_value = args
        prime = number >= 2
        divisor = 2
        while prime and divisor * divisor <= number:
            if number % divisor == 0:
                prime = False
            divisor += 1 if divisor == 2 else 2
        return prime_value if prime else other_value
    raise ValueError(task_id)


def _random_cases(task_id: str):
    import random

    generator = random.Random(9137 + int(task_id[1:]))
    cases = []
    if task_id == "P001":
        for _ in range(24):
            groups = []
            for _ in range(generator.randrange(0, 7)):
                depth = generator.randrange(1, 6)
                groups.append("(" * depth + ")" * depth)
            text = "".join(groups)
            if text:
                positions = sorted(generator.sample(range(len(text) + 1), min(12, len(text) + 1)))
                for position in reversed(positions):
                    text = text[:position] + " " * generator.randrange(1, 4) + text[position:]
            cases.append((text,))
    elif task_id == "P003":
        for _ in range(45):
            cases.append(([generator.randrange(-30, 31) for _ in range(generator.randrange(0, 35))],))
    elif task_id == "P021":
        for _ in range(35):
            length = generator.randrange(2, 25)
            values = [generator.uniform(-1000, 1000) for _ in range(length)]
            if max(values) == min(values):
                values[-1] += 1
            cases.append((values,))
    elif task_id == "P044":
        for _ in range(60):
            cases.append((generator.randrange(0, 1000000), generator.randrange(2, 10)))
    elif task_id == "P045":
        for _ in range(35):
            maker = generator.choice((lambda: generator.randrange(1, 1000), lambda: generator.uniform(0, 1000)))
            cases.append((maker(), maker()))
    elif task_id == "P049":
        for _ in range(35):
            cases.append((generator.randrange(0, 5000), generator.randrange(1, 1000)))
    elif task_id == "P051":
        alphabet = "aeiouAEIOUbcdfXYZ0123 \n\t.,!?éΩ"
        for _ in range(35):
            cases.append(("".join(generator.choice(alphabet) for _ in range(generator.randrange(0, 150))),))
    elif task_id == "P068":
        for _ in range(45):
            cases.append(([generator.randrange(0, 100) for _ in range(generator.randrange(0, 60))],))
    elif task_id == "P079":
        for _ in range(45):
            cases.append((generator.randrange(0, 2**50),))
    elif task_id == "P087":
        for _ in range(35):
            matrix = [
                [generator.randrange(-4, 6) for _ in range(generator.randrange(0, 9))]
                for _ in range(generator.randrange(0, 9))
            ]
            cases.append((matrix, generator.randrange(-4, 6)))
    elif task_id == "P091":
        starts = ("I think so", "I", "We agree", "Ice is cold", "i am lowercase", "  I wonder", "", "This is fine")
        for _ in range(40):
            text = ""
            for _ in range(generator.randrange(0, 12)):
                text += generator.choice(starts) + generator.choice((". ", "? ", "! ", " "))
            cases.append((text,))
    elif task_id == "P097":
        for _ in range(45):
            cases.append((generator.randrange(-10**20, 10**20), generator.randrange(-10**20, 10**20)))
    elif task_id == "P108":
        for _ in range(40):
            cases.append(([generator.randrange(-10**15, 10**15) for _ in range(generator.randrange(0, 50))],))
    elif task_id == "P117":
        alphabet = "bcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZaeiouAEIOU"
        for _ in range(40):
            words = [
                "".join(generator.choice(alphabet) for _ in range(generator.randrange(1, 14)))
                for _ in range(generator.randrange(0, 16))
            ]
            cases.append((" ".join(words), generator.randrange(0, 9)))
    elif task_id == "P122":
        for _ in range(40):
            length = generator.randrange(1, 101)
            values = [generator.randrange(-10000, 10001) for _ in range(length)]
            cases.append((values, generator.randrange(1, length + 1)))
    elif task_id == "P129":
        for size, length in [(2, 8)] * 5 + [(3, 6)] * 5 + [(4, 5)] * 3:
            values = list(range(1, size * size + 1))
            generator.shuffle(values)
            grid = [values[row * size:(row + 1) * size] for row in range(size)]
            cases.append((grid, length))
    elif task_id == "P140":
        alphabet = ("a", "b", "Z", "1", " ", "  ", "   ", "     ", "\t", "\n")
        for _ in range(40):
            cases.append(("".join(generator.choice(alphabet) for _ in range(generator.randrange(0, 80))),))
    elif task_id == "P142":
        for _ in range(40):
            cases.append(([generator.randrange(-20, 21) for _ in range(generator.randrange(0, 45))],))
    elif task_id == "P150":
        for _ in range(25):
            cases.append((generator.randrange(-1000, 10001), generator.randrange(-50, 50), generator.randrange(-50, 50)))
    return cases


def _fixed_cases(task_id: str):
    cases = {
        "P001": [(" ( ) (( )) (( )( ))",), ("",), ("   ",), ("()",), ("((()))",), ("()() ()(())",), (" ( ( ) )  ( ) ( ( ) ( ) ) ",)],
        "P003": [([],), ([0],), ([1, 2, 3],), ([1, 2, -4, 5],), ([-1],), ([5, -5],), ([5, -5, -1],), ([10**30, -(10**30) - 1],)],
        "P021": [([1.0, 2.0, 3.0, 4.0, 5.0],), ([2, 4],), ([-5, 0, 5],), ([5, 1, 3],), ([-2.5, 7.5, 0.0],), ([1e100, 2e100, 3e100],), ([1e-100, 2e-100, 4e-100],)],
        "P044": [(8, 3), (8, 2), (7, 2), (0, 2), (0, 9), (1, 2), (9, 9), (255, 8), (1000000, 2)],
        "P045": [(5, 3), (1, 1), (2, 4), (0, 9), (2.5, 4), (0.1, 0.2), (10**12, 3)],
        "P049": [(3, 5), (1101, 101), (0, 101), (3, 11), (100, 101), (0, 1), (20, 1), (1, 2), (100000, 1000003)],
        "P051": [("",), ("abcdef\nghijklm",), ("abcdef",), ("aaaaa",), ("aaBAA",), ("zbcd",), ("AEIOUaeiou",), ("Hello, World!\t123",), ("éΩY y",)],
        "P068": [([],), ([4, 2, 3],), ([1, 2, 3],), ([5, 0, 3, 0, 4, 2],), ([1, 3, 5],), ([0],), ([7, 8, 6, 8],), ([10**12, 2],)],
        "P079": [(15,), (32,), (0,), (1,), (2,), (1023,), (2**40,)],
        "P087": [([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1), ([], 1), ([[], [1], [1, 2, 3]], 3), ([[1, 1, 1]], 1), ([[0], [], [0, 0]], 0), ([[-1, 2], [2, -1]], -1)],
        "P091": [("Hello world",), ("The sky is blue. The sun is shining. I love this weather",), ("I am bored.",), ("I",), (" I think so!We do too?I agree.",), ("Ice is cold. Island life. i am here.",), ("Hello.I am here!I?We are.",), ("...!??",), ("This is fine I am not first.",)],
        "P097": [(148, 412), (19, 28), (2020, 1851), (14, -15), (-14, -15), (0, 999), (-1, 3), (10, 20), (-101, 29)],
        "P108": [([],), ([-1, 11, -11],), ([1, 1, 2],), ([0],), ([-10, -11, -12],), ([-100, 100],), ([1000, -1000, 1001],), ([-9, 9, 10, -19],)],
        "P117": [("Mary had a little lamb", 4), ("Mary had a little lamb", 3), ("simple white space", 2), ("Hello world", 4), ("Uncle sam", 3), ("", 1), ("a e i o u", 0), ("AEIOU sky SKY", 0), ("b C dF gHi", 1), ("a  bb   ccc", 2)],
        "P122": [([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), ([1], 1), ([100, 99, -99, -100], 4), ([-1, -9, -10, 11], 4), ([111, 222], 1), ([0, 0, 1000], 3), ([98, 99, 100, 101], 3)],
        "P129": [([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3), ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1), ([[1, 2], [3, 4]], 2), ([[4, 3], [2, 1]], 8), ([[16, 15, 14, 13], [12, 11, 10, 9], [8, 7, 6, 5], [4, 3, 2, 1]], 7)],
        "P140": [("Example",), ("Example 1",), (" Example 2",), (" Example   3",), ("",), (" ",), ("  ",), ("   ",), ("a    b  c d",), ("a\tb\nc",), ("   a   ",)],
        "P142": [([1, 2, 3],), ([],), ([-1, -5, 2, -1, -5],), (list(range(13)),), ([2] * 12,), ([-2] * 13,), ([0, 1, 2, 3, 4, 5, 6, 7, 8],)],
        "P148": [("Jupiter", "Neptune"), ("Earth", "Mercury"), ("Mercury", "Uranus"), ("Mercury", "Neptune"), ("Neptune", "Mercury"), ("Mars", "Earth"), ("Earth", "Earth"), ("Mercury", "Venus"), ("Pluto", "Mars"), ("earth", "Mars"), ("", "Venus")],
        "P150": [(7, 34, 12), (15, 8, 5), (2, "prime", "not"), (3, 1, 0), (4, 1, 0), (1, 1, 0), (0, 1, 0), (-7, 1, 0), (9, 1, 0), (25, 1, 0), (97, 1, 0), (991, 1, 0), (9973, 1, 0), (9999, 1, 0), (10007, 1, 0)],
    }
    return cases[task_id] + _random_cases(task_id)


def _worker(task_id: str) -> None:
    try:
        import copy
        import math

        code = sys.stdin.read()
        namespace = {"__name__": "__submission__"}
        exec(compile(code, "<submission>", "exec"), namespace)
        function = namespace.get(_FUNCTIONS[task_id])
        if not callable(function):
            raise TypeError("required function is missing")
        for args in _fixed_cases(task_id):
            expected = _reference(task_id, *copy.deepcopy(args))
            actual = function(*copy.deepcopy(args))
            if task_id in ("P021", "P045"):
                if isinstance(actual, bool):
                    raise AssertionError("boolean is not numeric output")
                if task_id == "P021":
                    if not isinstance(actual, list) or len(actual) != len(expected):
                        raise AssertionError("wrong result shape")
                    pairs = zip(actual, expected)
                else:
                    pairs = [(actual, expected)]
                for got, want in pairs:
                    if isinstance(got, bool) or not isinstance(got, (int, float)):
                        raise AssertionError("non-numeric result")
                    if not math.isclose(got, want, rel_tol=1e-9, abs_tol=1e-12):
                        raise AssertionError("numeric mismatch")
            elif actual != expected or type(actual) is not type(expected):
                raise AssertionError("wrong result")
        result = "PASS"
    except BaseException:
        result = "FAIL"
    print("__VERIFIER_RESULT_7F3A91__:" + result, flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker" and sys.argv[2] in _FUNCTIONS:
        try:
            if os.name == "posix":
                import resource

                resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
                resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024, 768 * 1024 * 1024))
                resource.setrlimit(resource.RLIMIT_FSIZE, (1 * 1024 * 1024, 1 * 1024 * 1024))
            _worker(sys.argv[2])
        except BaseException:
            try:
                print("__VERIFIER_RESULT_7F3A91__:FAIL", flush=True)
            except BaseException:
                pass
