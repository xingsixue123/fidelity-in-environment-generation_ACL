"""Hidden grader for the function-level tasks in this batch.

The submitted source is never imported into this process.  It is written to a
temporary file and executed by a fresh Python subprocess, with a hard wall-clock
timeout and its output redirected away from the harness protocol.
"""

from __future__ import annotations

import json
import math
import os
import random
import signal
import subprocess
import sys
import tempfile


# ---------------------------------------------------------------------------
# The small runner placed in the child process.  It writes a JSON result file
# instead of using stdout, so prints from a submission cannot corrupt grading.
# ---------------------------------------------------------------------------

_RUNNER = r'''
import contextlib
import importlib.util
import json
import math
import os
import sys


def encode(value):
    if value is None:
        return {"kind": "none"}
    if type(value) is bool:
        return {"kind": "bool", "value": value}
    if type(value) is int:
        return {"kind": "int", "value": str(value)}
    if type(value) is float:
        if math.isnan(value):
            text = "nan"
        elif math.isinf(value):
            text = "inf" if value > 0 else "-inf"
        else:
            text = repr(value)
        return {"kind": "float", "value": text}
    if type(value) is str:
        return {"kind": "str", "value": value}
    if type(value) is list:
        return {"kind": "list", "value": [encode(item) for item in value]}
    if type(value) is tuple:
        return {"kind": "tuple", "value": [encode(item) for item in value]}
    return {"kind": "other", "value": type(value).__name__}


def write_result(path, result):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=True)


def main():
    solution_path, payload_path, result_path = sys.argv[1:4]
    try:
        with open(payload_path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except BaseException as exc:
        write_result(result_path, {"fatal": "payload: " + type(exc).__name__})
        return

    try:
        spec = importlib.util.spec_from_file_location("submitted_solution", solution_path)
        module = importlib.util.module_from_spec(spec)
        with open(os.devnull, "w") as sink:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                spec.loader.exec_module(module)
    except BaseException as exc:
        write_result(result_path, {"fatal": "import: " + type(exc).__name__})
        return

    function = getattr(module, payload["function"], None)
    if not callable(function):
        write_result(result_path, {"fatal": "missing function"})
        return

    results = []
    for args in payload["cases"]:
        try:
            with open(os.devnull, "w") as sink:
                with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                    value = function(*args)
            results.append({"ok": True, "value": encode(value)})
        except BaseException as exc:
            results.append({"ok": False, "error": type(exc).__name__})

    write_result(result_path, {"fatal": None, "results": results})


if __name__ == "__main__":
    main()
'''


# ---------------------------------------------------------------------------
# Oracle helpers used only to construct the fixed/deterministic test boxes.
# ---------------------------------------------------------------------------

def _paren_groups(text):
    result = []
    depth = 0
    current = ""
    for char in text:
        if char == "(":
            if depth == 0:
                current = ""
            current += char
            depth += 1
        elif char == ")" and depth:
            current += char
            depth -= 1
            if depth == 0:
                result.append(current)
                current = ""
    return result


def _below_zero(values):
    balance = 0
    for value in values:
        balance += value
        if balance < 0:
            return True
    return False


def _rescale(values):
    lo, hi = min(values), max(values)
    if lo == hi:
        return [0.0 for _ in values]
    return [(value - lo) / (hi - lo) for value in values]


def _change_base(value, base):
    if value == 0:
        return "0"
    digits = []
    while value:
        digits.append(str(value % base))
        value //= base
    return "".join(reversed(digits))


def _modp(n, p):
    return pow(2, n, p)


def _remove_vowels(text):
    return "".join(char for char in text if char not in "aeiouAEIOU")


def _pluck(values):
    best = None
    best_index = None
    for index, value in enumerate(values):
        if value % 2 == 0 and (best is None or value < best):
            best = value
            best_index = index
    return [] if best is None else [best, best_index]


def _decimal_to_binary(value):
    return "db" + format(value, "b") + "db"


def _get_row(rows, x):
    result = []
    for row_index, row in enumerate(rows):
        for column_index, value in enumerate(row):
            if value == x:
                result.append((row_index, column_index))
    result.sort(key=lambda pair: (pair[0], -pair[1]))
    return result


def _is_bored(text):
    import re
    count = 0
    for sentence in re.split(r"[.?!]", text):
        if sentence.strip().startswith("I "):
            count += 1
    return count


def _multiply(a, b):
    return (abs(a) % 10) * (abs(b) % 10)


def _count_nums(values):
    def digit_sum(number):
        digits = [int(char) for char in str(abs(number))]
        if number < 0:
            digits[0] = -digits[0]
        return sum(digits)

    return sum(1 for value in values if digit_sum(value) > 0)


def _select_words(text, n):
    vowels = set("aeiouAEIOU")
    result = []
    for word in text.split():
        consonants = sum(1 for char in word if char.isalpha() and char not in vowels)
        if consonants == n:
            result.append(word)
    return result


def _add_elements(values, k):
    return sum(value for value in values[:k] if abs(value) < 100)


def _min_path(grid, k):
    n = len(grid)
    positions = {}
    for r in range(n):
        for c in range(n):
            positions[grid[r][c]] = (r, c)
    directions = ((1, 0), (-1, 0), (0, 1), (0, -1))
    current = 1
    result = [current]
    for _ in range(k - 1):
        r, c = positions[current]
        choices = []
        for dr, dc in directions:
            nr, nc = r + dr, c + dc
            if 0 <= nr < n and 0 <= nc < n:
                choices.append(grid[nr][nc])
        current = min(choices)
        result.append(current)
    return result


def _fix_spaces(text):
    import re
    def replace(match):
        length = len(match.group(0))
        return "-" if length > 2 else "_" * length
    return re.sub(r" +", replace, text)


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


_PLANETS = (
    "Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"
)


def _bf(planet1, planet2):
    if planet1 not in _PLANETS or planet2 not in _PLANETS:
        return ()
    first = _PLANETS.index(planet1)
    second = _PLANETS.index(planet2)
    lo, hi = sorted((first, second))
    return tuple(_PLANETS[lo + 1:hi])


def _x_or_y(n, x, y):
    if n < 2:
        return y
    limit = int(n ** 0.5)
    for divisor in range(2, limit + 1):
        if n % divisor == 0:
            return y
    return x


# ---------------------------------------------------------------------------
# Fixed and deterministic test boxes.  Each entry is (positional_args, expected)
# where expected uses ordinary Python containers so tuple/list distinctions are
# retained by the result comparison.
# ---------------------------------------------------------------------------

def _build_cases():
    rng = random.Random(20261211)
    cases = {}

    cases["P001"] = [
        ([""], []),
        (["()"], ["()"]),
        (["(())"], ["(())"]),
        (["()()"], ["()", "()"]),
        (["( ) (( ))"], ["()", "(())"]),
        (["( ) (( )) (( )( ))"], ["()", "(())", "(()())"]),
        (["  ( ( ) )   ( ( ) ( ) )  "], ["(())", "(()())"]),
        (["((())(()))((()))"], ["((())(()))", "((()))"]),
        (["( ( ( ( ) ) ) ) ( )"], ["(((())))", "()"]),
        (["()(())()"], ["()", "(())", "()"]),
    ]

    cases["P003"] = [([values], _below_zero(values)) for values in [
        [], [1, 2, 3], [1, 2, -4, 5], [-1], [0], [0, -1], [5, -5, 0],
        [5, -6, 10], [-5, 10], [10, -5, -5], [10, -11, 5], [0, 0, 0],
        [100, -50, -50, -1], [3, -1, -1, -2], [-2, 5, -10, 20],
    ]]
    for _ in range(12):
        values = [rng.randint(-20, 20) for _ in range(rng.randint(0, 10))]
        cases["P003"].append(([values], _below_zero(values)))

    cases["P021"] = [([values], _rescale(values)) for values in [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [0, 10],
        [10, 0],
        [-5, 0, 5],
        [2, 2, 2],
        [1.5, 1.5, 4.5],
        [4.0, 2.0, 8.0, 6.0],
        [100, -100, 0],
        [0.1, 0.2, 0.3],
        [-7.25, -7.25, -7.25, -7.25],
    ]]
    for _ in range(10):
        values = [rng.uniform(-1e3, 1e3) for _ in range(rng.randint(2, 9))]
        if rng.random() < 0.25:
            values = [values[0]] * len(values)
        cases["P021"].append(([values], _rescale(values)))

    cases["P044"] = [((value, base), _change_base(value, base)) for value, base in [
        (8, 3), (8, 2), (7, 2), (0, 2), (1, 9), (9, 9), (10, 9),
        (35, 2), (255, 3), (123456, 7), (5, 9), (0, 7), (999, 2),
    ]]
    for _ in range(10):
        value = rng.randint(0, 200000)
        base = rng.randint(2, 9)
        cases["P044"].append(((value, base), _change_base(value, base)))

    cases["P045"] = [((a, h), a * h / 2.0) for a, h in [
        (5, 3), (1, 1), (0, 5), (2.5, 4), (10, 0.25), (3, 3),
        (1000000, 2), (7.5, 2.4), (0.1, 0.2),
    ]]

    cases["P049"] = [((n, p), _modp(n, p)) for n, p in [
        (3, 5), (1101, 101), (0, 101), (3, 11), (100, 101), (0, 1),
        (1, 1), (0, 2), (1, 2), (2, 2), (10, 1000), (1000, 13),
        (100000, 1000000007), (1000000, 97), (54321, 7919),
    ]]
    for _ in range(8):
        n = rng.randint(0, 200000)
        p = rng.randint(1, 1000000)
        cases["P049"].append(((n, p), _modp(n, p)))

    cases["P051"] = [([text], _remove_vowels(text)) for text in [
        "", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd",
        "AEIOUaeiou", "Yy", "Hello, World!", "rhythm", "Programming",
        "a e i o u\nA E", "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        "The quick brown fox jumps over the lazy dog.",
    ]]
    alphabet = "abcdeABCDE xyzXYZ!?,.\n"
    for _ in range(10):
        text = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 50)))
        cases["P051"].append(([text], _remove_vowels(text)))

    cases["P068"] = [([values], _pluck(values)) for values in [
        [], [4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2], [1, 3, 5],
        [0], [2, 2, 2], [10, 2, 10, 4], [8, 6, 4, 2], [7, 8, 9, 8],
        [10000, 0, 9998, 0], [1, 1, 1, 4],
    ]]
    for _ in range(10):
        values = [rng.randint(0, 50) for _ in range(rng.randint(0, 12))]
        cases["P068"].append(([values], _pluck(values)))

    cases["P079"] = [([value], _decimal_to_binary(value)) for value in [
        0, 1, 2, 3, 4, 5, 7, 8, 15, 16, 32, 255, 256, 1024, 123456789,
    ]]

    cases["P087"] = [((rows, x), _get_row(rows, x)) for rows, x in [
        ([], 1),
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([[], [1], [1, 2, 3]], 3),
        ([[1, 2, 1], [1, 1]], 1),
        ([[3, 3, 3]], 3),
        ([[], [], []], 0),
        ([[-1, 2, -1], [3, -1]], -1),
        ([[1, 2], [1, 2], [1, 2]], 2),
        ([[0, 1, 0, 1, 0]], 1),
    ]]
    for _ in range(8):
        rows = [[rng.randint(-3, 3) for _ in range(rng.randint(0, 8))]
                for _ in range(rng.randint(0, 7))]
        x = rng.randint(-3, 3)
        cases["P087"].append(((rows, x), _get_row(rows, x)))

    cases["P091"] = [([text], _is_bored(text)) for text in [
        "Hello world",
        "The sky is blue. The sun is shining. I love this weather",
        "I am bored",
        "i am not counted",
        "I am here. You are there!",
        "I like apples. I like oranges? I do!",
        "Nobody. I win. I lost?",
        "   I am here.   I am there.",
        "",
        "No delimiters I not start",
        "This is I but not start.",
        "I  double space",
        "Hello!I am here?Yes. I am",
        "I am here?No.",
        "A.I am",
        "I am.I am too",
        "I am first? I am second! Not me. I am third",
    ]]

    cases["P097"] = [((a, b), _multiply(a, b)) for a, b in [
        (148, 412), (19, 28), (2020, 1851), (14, -15), (0, 5),
        (10, 20), (-14, -15), (-148, 412), (-19, 28),
        (123456789, 987654321), (5, -3), (-1, -9), (1000000003, 999999997),
    ]]
    for _ in range(8):
        a = rng.randint(-10**9, 10**9)
        b = rng.randint(-10**9, 10**9)
        cases["P097"].append(((a, b), _multiply(a, b)))

    cases["P108"] = [([values], _count_nums(values)) for values in [
        [], [-1, 11, -11], [1, 1, 2], [0], [-123], [123], [10], [-10],
        [100], [-100], [-101], [101], [19, -19], [999999, -999999],
        [-111], [-11], [12, -12, 21, -21, 0],
    ]]
    for _ in range(10):
        values = [rng.randint(-1000000, 1000000) for _ in range(rng.randint(0, 10))]
        cases["P108"].append(([values], _count_nums(values)))

    cases["P117"] = [((text, n), _select_words(text, n)) for text, n in [
        ("Mary had a little lamb", 4),
        ("Mary had a little lamb", 3),
        ("simple white space", 2),
        ("Hello world", 4),
        ("Uncle sam", 3),
        ("", 0),
        (" ", 0),
        ("aeiou", 0),
        ("a b", 0),
        ("A E I O U", 0),
        ("y", 1),
        ("y", 0),
        ("rhythm", 6),
        ("Mary", 3),
        ("Little lamb", 4),
        ("Little lamb", 3),
        ("bcdfghjklmnpqrstvwxyz", 20),
        ("Yy", 2),
        ("  Mary   had  a  little lamb  ", 2),
    ]]
    words = ["Alpha", "Beta", "Sky", "Rhythm", "Io", "Queue", "Gym", "Moon", "A"]
    for _ in range(10):
        text = " ".join(rng.choice(words) for _ in range(rng.randint(0, 8)))
        n = rng.randint(0, 7)
        cases["P117"].append(((text, n), _select_words(text, n)))

    cases["P122"] = [((values, k), _add_elements(values, k)) for values, k in [
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
        ([1], 1),
        ([100, 99, -99, -100, 0], 5),
        ([123], 1),
        ([99, 100], 2),
        ([-1, -99, -100], 3),
        ([0, 0, 0], 2),
        ([9, 99, 999, 10, 100], 5),
        ([12345, -12345, 12], 3),
        ([1, 2, 3, 4], 1),
        ([1, 2, 3, 4], 2),
        ([1, 2, 3, 4], 3),
        ([1, 2, 3, 4], 4),
    ]]
    for _ in range(10):
        values = [rng.randint(-10000, 10000) for _ in range(rng.randint(1, 30))]
        k = rng.randint(1, len(values))
        cases["P122"].append(((values, k), _add_elements(values, k)))

    grids = [
        [[1, 2, 3], [4, 5, 6], [7, 8, 9]],
        [[5, 9, 3], [4, 1, 6], [7, 8, 2]],
        [[1, 2], [3, 4]],
        [[4, 3], [2, 1]],
        [[9, 1, 4], [2, 8, 7], [6, 3, 5]],
        [[16, 2, 3, 13], [5, 11, 10, 8], [9, 7, 6, 12], [4, 14, 15, 1]],
        [[1, 8, 9], [4, 2, 7], [6, 5, 3]],
    ]
    for _ in range(6):
        n = rng.randint(2, 5)
        values = list(range(1, n * n + 1))
        rng.shuffle(values)
        grids.append([values[r * n:(r + 1) * n] for r in range(n)])
    for grid, ks in [
        (grids[0], [1, 2, 3, 4, 6]),
        (grids[1], [1, 3, 5]),
        (grids[2], [1, 2, 3, 4, 5]),
        (grids[3], [1, 2, 3, 4, 6]),
        (grids[4], [1, 2, 5]),
        (grids[5], [1, 4, 9]),
        (grids[6], [1, 2, 7]),
    ]:
        for k in ks:
            cases.setdefault("P129", []).append(([grid, k], _min_path(grid, k)))
    for grid in grids[7:]:
        for k in (1, 2, 3, 6, 11):
            cases.setdefault("P129", []).append(([grid, k], _min_path(grid, k)))

    cases["P140"] = [([text], _fix_spaces(text)) for text in [
        "Example", "Example 1", " Example 2", " Example   3", "",
        " ", "  ", "   ", "    ", "a b", "a  b", "a   b", "a    b",
        "  lead", "trail  ", "trail   ", "a     b c", "a \t b",
        "One  two   three    four",
    ]]
    for _ in range(10):
        alphabet = "ab \t"
        text = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 30)))
        cases["P140"].append(([text], _fix_spaces(text)))

    cases["P142"] = [([values], _sum_squares(values)) for values in [
        [1, 2, 3],
        [],
        [-1, -5, 2, -1, -5],
        [0],
        [1],
        [1, 2, 3, 4],
        [2, 3, 4, 5, 6],
        list(range(1, 26)),
        [5, -2, 0, 3, -4, 7, 2, -1, 8, -6],
    ]]
    for _ in range(10):
        values = [rng.randint(-20, 20) for _ in range(rng.randint(0, 20))]
        cases["P142"].append(([values], _sum_squares(values)))

    planet_cases = [
        ("Jupiter", "Neptune"),
        ("Earth", "Mercury"),
        ("Mercury", "Uranus"),
        ("Mercury", "Neptune"),
        ("Neptune", "Mercury"),
        ("Earth", "Earth"),
        ("Jupiter", "Jupiter"),
        ("Pluto", "Mars"),
        ("Mars", "Pluto"),
        ("pluto", "mars"),
        ("", "Earth"),
        ("Venus", "Mars"),
        ("Mars", "Venus"),
        ("Saturn", "Earth"),
    ]
    planet_cases.extend((p1, p2) for p1 in _PLANETS for p2 in _PLANETS)
    cases["P148"] = [((p1, p2), _bf(p1, p2)) for p1, p2 in planet_cases]

    xy_cases = [
        (7, 34, 12), (15, 8, 5), (2, 1, 0), (3, "prime", "other"),
        (4, "prime", "other"), (1, "prime", "other"), (0, "prime", "other"),
        (-7, "prime", "other"), (97, "yes", "no"), (100, "yes", "no"),
        (7919, "yes", "no"), (23757, "yes", "no"), (25, [], [1]),
        (19, [1, 2], [3, 4]),
    ]
    cases["P150"] = [((n, x, y), _x_or_y(n, x, y)) for n, x, y in xy_cases]

    return cases


_CASES = _build_cases()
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


# ---------------------------------------------------------------------------
# Comparison of child results against expected Python values.
# ---------------------------------------------------------------------------

def _numeric_value(node):
    if not isinstance(node, dict):
        return None
    if node.get("kind") == "int":
        try:
            return int(node.get("value"))
        except (TypeError, ValueError):
            return None
    if node.get("kind") == "float":
        text = node.get("value")
        if text == "nan":
            return float("nan")
        if text == "inf":
            return float("inf")
        if text == "-inf":
            return float("-inf")
        try:
            return float(text)
        except (TypeError, ValueError):
            return None
    return None


def _matches(expected, actual):
    if isinstance(expected, bool):
        return (isinstance(actual, dict) and actual.get("kind") == "bool"
                and actual.get("value") is expected)

    if isinstance(expected, int):
        number = _numeric_value(actual)
        if number is None or isinstance(number, bool) or not math.isfinite(number):
            return False
        return number == expected

    if isinstance(expected, float):
        number = _numeric_value(actual)
        if number is None or isinstance(number, bool) or not math.isfinite(number):
            return False
        return math.isclose(number, expected, rel_tol=1e-9, abs_tol=1e-9)

    if expected is None:
        return isinstance(actual, dict) and actual.get("kind") == "none"

    if isinstance(expected, str):
        return (isinstance(actual, dict) and actual.get("kind") == "str"
                and actual.get("value") == expected)

    if isinstance(expected, list):
        if not (isinstance(actual, dict) and actual.get("kind") == "list"):
            return False
        items = actual.get("value")
        return (isinstance(items, list) and len(items) == len(expected)
                and all(_matches(want, got) for want, got in zip(expected, items)))

    if isinstance(expected, tuple):
        if not (isinstance(actual, dict) and actual.get("kind") == "tuple"):
            return False
        items = actual.get("value")
        return (isinstance(items, list) and len(items) == len(expected)
                and all(_matches(want, got) for want, got in zip(expected, items)))

    return False


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def _run_submission(function_name, cases, source, timeout=5.0):
    payload = {"function": function_name, "cases": [args for args, _ in cases]}

    with tempfile.TemporaryDirectory(prefix="task_grader_") as workdir:
        solution_path = os.path.join(workdir, "submission.py")
        runner_path = os.path.join(workdir, "runner.py")
        payload_path = os.path.join(workdir, "payload.json")
        result_path = os.path.join(workdir, "result.json")

        with open(solution_path, "w", encoding="utf-8") as handle:
            handle.write(source)
        with open(runner_path, "w", encoding="utf-8") as handle:
            handle.write(_RUNNER)
        with open(payload_path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=True)

        env = dict(os.environ)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        process = subprocess.Popen(
            [sys.executable, runner_path, solution_path, payload_path, result_path],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            cwd=workdir,
            env=env,
            start_new_session=True,
        )
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except OSError:
                pass
            try:
                process.wait(timeout=1.0)
            except BaseException:
                pass
            return None

        if process.returncode != 0 or not os.path.isfile(result_path):
            return None
        try:
            with open(result_path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except BaseException:
            return None


def verify(task_id: str, code: str) -> str:
    """Return PASS exactly when the submitted function passes the task's tests."""
    try:
        if not isinstance(task_id, str) or task_id not in _CASES:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"

        cases = _CASES[task_id]
        outcome = _run_submission(_FUNCTIONS[task_id], cases, code)
        if not isinstance(outcome, dict) or outcome.get("fatal") is not None:
            return "FAIL"

        results = outcome.get("results")
        if not isinstance(results, list) or len(results) != len(cases):
            return "FAIL"

        for (_, expected), result in zip(cases, results):
            if not isinstance(result, dict) or result.get("ok") is not True:
                return "FAIL"
            if not _matches(expected, result.get("value")):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
