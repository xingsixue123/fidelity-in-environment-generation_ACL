"""Hidden grader for the function-level coding tasks in this batch."""

from __future__ import annotations

import json
import math
import os
import random
import subprocess
import sys
import tempfile
import textwrap
import ast
from pathlib import Path
from typing import Any


TASK_IDS = (
    "P001", "P003", "P021", "P044", "P045", "P049", "P051", "P068",
    "P079", "P087", "P091", "P097", "P108", "P117", "P122", "P129",
    "P140", "P142", "P148", "P150",
)

MAX_CODE_BYTES = 200_000
SUBPROCESS_TIMEOUT_SECONDS = 8.0


def _digit_sum(n: int) -> int:
    digits = str(abs(n))
    return (-int(digits[0]) if n < 0 else int(digits[0])) + sum(
        int(digit) for digit in digits[1:]
    )


def _minimum_path(grid: list[list[int]], k: int) -> list[int]:
    positions = {value: (row, column) for row, values in enumerate(grid) for column, value in enumerate(values)}
    current = 1
    result = [current]
    for _ in range(k - 1):
        row, column = positions[current]
        candidates = []
        for delta_row, delta_column in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            next_row, next_column = row + delta_row, column + delta_column
            if 0 <= next_row < len(grid) and 0 <= next_column < len(grid):
                candidates.append(grid[next_row][next_column])
        current = min(candidates)
        result.append(current)
    return result


def _grid_test_cases() -> list[tuple[list[list[int]], int, list[int]]]:
    cases: list[tuple[list[list[int]], int, list[int]]] = [
        ([[1, 2], [3, 4]], 1, [1]),
        ([[1, 2], [3, 4]], 3, [1, 2, 1]),
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3, [1, 2, 1]),
        ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1, [1]),
    ]
    random_generator = random.Random(8128)
    for n, k in ((4, 5), (5, 7), (6, 4)):
        values = list(range(1, n * n + 1))
        random_generator.shuffle(values)
        grid = [values[start:start + n] for start in range(0, n * n, n)]
        cases.append((grid, k, _minimum_path(grid, k)))
    return cases


TEST_CASES: dict[str, tuple[tuple[tuple[Any, ...], Any], ...]] = {
    "P001": (
        (("( ) (( )) (( )( ))",), ["()", "(())", "(()())"]),
        (("",), []),
        (("()",), ["()"]),
        (("  (())  () ",), ["(())", "()"]),
        (("((())) (()()) (()) ()",), ["((()))", "(()())", "(())", "()"]),
    ),
    "P003": (
        (([1, 2, 3],), False),
        (([1, 2, -4, 5],), True),
        (([],), False),
        (([-1],), True),
        (([1, -1, -1],), True),
        (([10, -9, 1, -2],), False),
    ),
    "P021": (
        (([1.0, 2.0, 3.0, 4.0, 5.0],), [0.0, 0.25, 0.5, 0.75, 1.0]),
        (([2.0, 1.0],), [1.0, 0.0]),
        (([5.0, 5.0, 5.0],), [0.0, 0.0, 0.0]),
        (([-3.0, 0.0, 3.0],), [0.0, 0.5, 1.0]),
        (([10.0, -2.0, 4.0],), [1.0, 0.0, 0.5]),
    ),
    "P044": (
        ((8, 3), "22"),
        ((8, 2), "1000"),
        ((7, 2), "111"),
        ((0, 5), "0"),
        ((29, 7), "41"),
        ((100, 9), "121"),
    ),
    "P045": (
        ((5, 3), 7.5),
        ((2, 4), 4.0),
        ((0, 100), 0.0),
        ((3.5, 2), 3.5),
    ),
    "P049": (
        ((3, 5), 3),
        ((1101, 101), 2),
        ((0, 101), 1),
        ((3, 11), 8),
        ((100, 101), 1),
        ((1, 3), 2),
        ((999_999_999_999, 1_000_000_007), pow(2, 999_999_999_999, 1_000_000_007)),
    ),
    "P051": (
        (("",), ""),
        (("abcdef\nghijklm",), "bcdf\nghjklm"),
        (("abcdef",), "bcdf"),
        (("aaaaa",), ""),
        (("aaBAA",), "B"),
        (("zbcd",), "zbcd"),
        (("AEIOUaeiou",), ""),
    ),
    "P068": (
        (([4, 2, 3],), [2, 1]),
        (([1, 2, 3],), [2, 1]),
        (([],), []),
        (([5, 0, 3, 0, 4, 2],), [0, 1]),
        (([1, 3, 5],), []),
        (([6, 4, 4, 5],), [4, 1]),
        (([1000, 999, 1000],), [1000, 0]),
    ),
    "P079": (
        ((0,), "db0db"),
        ((15,), "db1111db"),
        ((32,), "db100000db"),
        ((1,), "db1db"),
        ((255,), "db11111111db"),
    ),
    "P087": (
        (([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
         [(0, 0), (1, 4), (1, 0), (2, 5), (2, 0)]),
        (([], 1), []),
        (([[], [1], [1, 2, 3]], 3), [(2, 2)]),
        (([[1, 1], [2, 1], [1, 0]], 1), [(0, 1), (0, 0), (1, 1), (2, 0)]),
        (([[7], [7, 7], []], 7), [(0, 0), (1, 1), (1, 0)]),
    ),
    "P091": (
        (("Hello world",), 0),
        (("The sky is blue. The sun is shining. I love this weather",), 1),
        (("",), 0),
        (("I am here! You are there? I like it.",), 2),
        (("  I slept. you ran. I ran!",), 2),
    ),
    "P097": (
        ((148, 412), 16),
        ((19, 28), 72),
        ((2020, 1851), 0),
        ((14, -15), 20),
        ((-27, -39), 63),
        ((0, 12345), 0),
    ),
    "P108": (
        (([],), 0),
        (([-1, 11, -11],), 1),
        (([1, 1, 2],), 3),
        (([0],), 0),
        (([-123, -12, -20],), 2),
        (([101, -101, 20],), 2),
    ),
    "P117": (
        (("Mary had a little lamb", 4), ["little"]),
        (("Mary had a little lamb", 3), ["Mary", "lamb"]),
        (("simple white space", 2), []),
        (("Hello world", 4), ["world"]),
        (("Uncle sam", 3), ["Uncle"]),
        (("", 2), []),
        (("a e i o u", 0), ["a", "e", "i", "o", "u"]),
    ),
    "P122": (
        (([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), 24),
        (([1, -2, 100, -100, 99], 5), 98),
        (([-99, 100, 101], 3), -99),
        (([1, 2, 3], 1), 1),
    ),
    "P129": tuple(((grid, k), expected) for grid, k, expected in _grid_test_cases()),
    "P140": (
        (("Example",), "Example"),
        (("Example 1",), "Example_1"),
        ((" Example 2",), "_Example_2"),
        ((" Example   3",), "_Example-3"),
        (("  two",), "__two"),
        (("   three",), "-three"),
        (("no_spaces",), "no_spaces"),
    ),
    "P142": (
        (([1, 2, 3],), 6),
        (([],), 0),
        (([-1, -5, 2, -1, -5],), -126),
        (([2, 2, 2, 2, 2, 2, 2, 2],), 28),
        (([-2, 3, 4, -5, 6, 7, 8, 9],), 332),
    ),
    "P148": (
        (("Jupiter", "Neptune"), ("Saturn", "Uranus")),
        (("Earth", "Mercury"), ("Venus",)),
        (("Mercury", "Uranus"), ("Venus", "Earth", "Mars", "Jupiter", "Saturn")),
        (("Neptune", "Venus"), ("Earth", "Mars", "Jupiter", "Saturn", "Uranus")),
        (("Earth", "Earth"), ()),
        (("Pluto", "Mars"), ()),
        (("Mars", "Pluto"), ()),
    ),
    "P150": (
        ((7, 34, 12), 34),
        ((15, 8, 5), 5),
        ((0, "even", "odd"), "odd"),
        ((1, "prime", "not"), "not"),
        ((2, "prime", "not"), "prime"),
        ((97, 1, 0), 1),
    ),
}


HARNESS_TEMPLATE = r'''
import ast
import contextlib
import importlib.util
import inspect
import io
import json
import sys


def main():
    metadata = json.loads(sys.argv[1])
    target = metadata["function_name"]
    arguments = metadata["arguments"]
    spec = importlib.util.spec_from_file_location("submission", metadata["submission_path"])
    module = importlib.util.module_from_spec(spec)
    sys.modules["submission"] = module
    try:
        with open(metadata["submission_path"], encoding="utf-8") as source_file:
            source = source_file.read()
        tree = ast.parse(source, mode="exec")
    except (OSError, SyntaxError, ValueError):
        print(json.dumps({"status": "error"}))
        return

    try:
        spec.loader.exec_module(module)
    except BaseException:
        print(json.dumps({"status": "error"}))
        return

    function = getattr(module, target, None)
    if not inspect.isfunction(function) or function.__module__ != "submission":
        print(json.dumps({"status": "missing"}))
        return

    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            result = function(*arguments)
    except BaseException:
        print(json.dumps({"status": "exception"}))
        return

    try:
        encoded = json.dumps({"status": "ok", "result_repr": repr(result)})
    except BaseException:
        encoded = json.dumps({"status": "unserializable"})
    print(encoded)


if __name__ == "__main__":
    main()
'''


def _deep_equal(actual: Any, expected: Any) -> bool:
    if type(actual) is not type(expected):
        return False
    if isinstance(actual, tuple):
        return len(actual) == len(expected) and all(
            _deep_equal(actual_item, expected_item)
            for actual_item, expected_item in zip(actual, expected)
        )
    if isinstance(actual, list):
        return len(actual) == len(expected) and all(
            _deep_equal(actual_item, expected_item)
            for actual_item, expected_item in zip(actual, expected)
        )
    if isinstance(actual, float):
        return math.isfinite(actual) and actual == expected
    return actual == expected


def _create_worker(directory: str, source: str) -> str:
    worker_path = os.path.join(directory, "worker.py")
    with open(worker_path, "w", encoding="utf-8") as worker_file:
        worker_file.write(source)
    return worker_path


def verify(task_id: str, code: str) -> str:
    """Return "PASS" if the submitted function passes every hidden test."""
    try:
        if task_id not in TEST_CASES:
            return "FAIL"
        if not isinstance(code, str) or not code or len(code.encode("utf-8")) > MAX_CODE_BYTES:
            return "FAIL"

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

        with tempfile.TemporaryDirectory(prefix="hidden-grader-") as directory:
            worker_path = _create_worker(directory, HARNESS_TEMPLATE)
            submission_path = os.path.join(directory, "submission.py")
            with open(submission_path, "w", encoding="utf-8") as submission_file:
                submission_file.write(code)

            for arguments, expected in TEST_CASES[task_id]:
                metadata = {
                    "function_name": function_name,
                    "arguments": arguments,
                    "submission_path": submission_path,
                }
                completed = subprocess.run(
                    [sys.executable, worker_path, json.dumps(metadata, default=tuple)],
                    cwd=directory,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    env={"PATH": os.environ.get("PATH", ""), "PYTHONIOENCODING": "utf-8"},
                    timeout=SUBPROCESS_TIMEOUT_SECONDS,
                    check=False,
                )
                if completed.returncode != 0:
                    return "FAIL"
                try:
                    payload = json.loads(completed.stdout.decode("utf-8", errors="replace"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    return "FAIL"
                try:
                    actual = ast.literal_eval(payload["result_repr"])
                except (KeyError, TypeError, ValueError, MemoryError, RecursionError):
                    return "FAIL"
                if payload.get("status") != "ok" or not _deep_equal(actual, expected):
                    return "FAIL"
        return "PASS"
    except subprocess.TimeoutExpired:
        return "FAIL"
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
        return "FAIL"
    except Exception:
        return "FAIL"
