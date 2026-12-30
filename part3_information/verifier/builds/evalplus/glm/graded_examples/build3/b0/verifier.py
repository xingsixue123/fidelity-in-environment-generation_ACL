"""Hidden verifier for the supplied function-level Python tasks."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path


PROCESS_TIMEOUT_SECONDS = 13
SUBMISSION_TIMEOUT_SECONDS = 10

_HARNESS = r'''
import ast
import json
import math
import numbers
import os
import signal
import sys
import types


SUBMISSION_TIMEOUT_SECONDS = int(sys.argv[2])
RESULT_PATH = sys.argv[3]


class SubmissionTimeout(Exception):
    pass


def timed_out(signum, frame):
    raise SubmissionTimeout


def matches(expected, output):
    if isinstance(expected, bool):
        return isinstance(output, bool) and expected == output

    if isinstance(expected, float):
        if not isinstance(output, numbers.Real) or isinstance(output, bool):
            return False
        return math.isclose(output, expected, rel_tol=1e-12, abs_tol=1e-12)

    if isinstance(expected, int):
        return isinstance(output, numbers.Integral) and not isinstance(output, bool) and output == expected

    if isinstance(expected, tuple):
        return (
            isinstance(output, tuple)
            and len(expected) == len(output)
            and all(matches(item, output_item) for item, output_item in zip(expected, output))
        )

    if isinstance(expected, list):
        return (
            isinstance(output, list)
            and len(expected) == len(output)
            and all(matches(item, output_item) for item, output_item in zip(expected, output))
        )

    return type(expected) is type(output) and expected == output


signal.signal(signal.SIGALRM, timed_out)
signal.alarm(SUBMISSION_TIMEOUT_SECONDS)

result = {
    "status": "FAIL",
    "detail": "submission did not produce a result",
}

try:
    payload = json.load(sys.stdin)
    submission_code = payload["code"]
    test_cases = ast.literal_eval(payload["cases_source"])

    with open(os.devnull, "w", encoding="utf-8") as devnull:
        sys.stdout = devnull
        sys.stderr = devnull
        try:
            module = types.ModuleType("__submitted_code__")
            module.__dict__["__name__"] = "__submitted_code__"
            module.__dict__["__file__"] = "<submitted code>"
            compiled = compile(submission_code, "<submitted code>", "exec")
            exec(compiled, module.__dict__)

            function_name = sys.argv[1]
            function = getattr(module, function_name)
            if not callable(function):
                raise TypeError(f"{function_name!r} is not callable")

            for arguments, expected in test_cases:
                output = function(*arguments)
                if not matches(expected, output):
                    raise AssertionError(
                        f"{function_name}{tuple(arguments)!r} returned {output!r}, expected {expected!r}"
                    )

            result = {"status": "PASS", "detail": "all tests passed"}
        except BaseException as error:
            result = {"status": "FAIL", "detail": f"{type(error).__name__}: {error}"}
        finally:
            signal.alarm(0)
except BaseException as error:
    result = {"status": "FAIL", "detail": f"{type(error).__name__}: {error}"}

with open(RESULT_PATH, "w", encoding="utf-8") as result_file:
    json.dump(result, result_file)
'''


def _minimum_path(grid: list[list[int]], length: int) -> list[int]:
    size = len(grid)
    position = {
        value: (row, column)
        for row, grid_row in enumerate(grid)
        for column, value in enumerate(grid_row)
    }
    row, column = position[1]
    path = []
    for step in range(length):
        path.append(grid[row][column])
        if step == length - 1:
            break
        row, column = min(
            (
                (neighbor_row, neighbor_column)
                for neighbor_row, neighbor_column in ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1))
                if 0 <= neighbor_row < size and 0 <= neighbor_column < size
            ),
            key=lambda coordinates: grid[coordinates[0]][coordinates[1]],
        )
    return path


def _test_cases() -> dict[str, list[tuple[tuple[object, ...], object]]]:
    rescale_tests = [
        (([1.0, 2.0, 3.0, 4.0, 5.0],), [0.0, 0.25, 0.5, 0.75, 1.0]),
        (([10.0, 5.0, 2.5, 0.0, -2.5, -5.0, -10.0],), [1.0, 0.75, 0.625, 0.5, 0.375, 0.25, 0.0]),
        (([2.0, 49.9],), [0.0, 1.0]),
        (([1.0, 1.0, 2.0],), [0.0, 0.0, 1.0]),
        (([5.0, 3.0, 1.0],), [1.0, 0.5, 0.0]),
        (([-1.0, 0.0, 1.0],), [0.0, 0.5, 1.0]),
    ]
    modp_tests = [
        ((3, 5), 3),
        ((1101, 101), 2),
        ((0, 101), 1),
        ((3, 11), 8),
        ((100, 101), 1),
        ((0, 1), 0),
        ((19, 2), 0),
        ((10, 7), 2),
        ((1000, 101), pow(2, 1000, 101)),
    ]
    pluck_tests = [
        (([],), []),
        (([4, 2, 3],), [2, 1]),
        (([1, 2, 3],), [2, 1]),
        (([5, 0, 3, 0, 4, 2],), [0, 1]),
        (([10000, 1, 1, 7, 1, 1],), [10000, 0]),
        (([1, 3, 5],), []),
        (([1, 4, 2],), [2, 2]),
        (([0],), [0, 0]),
        (([1, 2, 0, 2],), [0, 2]),
    ]
    grid_1 = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
    grid_2 = [[5, 9, 3], [4, 1, 6], [7, 8, 2]]
    grid_3 = [[2, 1], [3, 4]]
    grid_4 = [[4, 1, 2], [3, 5, 6], [7, 8, 9]]
    grid_5 = [[13, 7, 10, 16], [12, 1, 9, 5], [8, 4, 6, 15], [14, 3, 11, 2]]
    min_path_tests = [
        ((grid_1, 3), _minimum_path(grid_1, 3)),
        ((grid_2, 1), _minimum_path(grid_2, 1)),
        ((grid_3, 1), _minimum_path(grid_3, 1)),
        ((grid_3, 2), _minimum_path(grid_3, 2)),
        ((grid_3, 3), _minimum_path(grid_3, 3)),
        ((grid_4, 4), _minimum_path(grid_4, 4)),
        ((grid_4, 7), _minimum_path(grid_4, 7)),
        ((grid_5, 6), _minimum_path(grid_5, 6)),
        ((grid_5, 11), _minimum_path(grid_5, 11)),
    ]

    return {
        "P001": [
            ((" ( ) (( )) (( )( )) ",), ["()", "(())", "(()())"]),
            (("(()()) ((())) () ((())()())",), ["(()())", "((()))", "()", "((())()())"]),
            (("",), []),
            (("   ",), []),
            ((" ( ) ( ) ",), ["()", "()"]),
            (("((())()) (()())",), ["((())())", "(()())"]),
        ],
        "P003": [
            (([1, 2, 3],), False),
            (([1, 2, -4, 5],), True),
            (([-1],), True),
            (([0, 0],), False),
            (([1, -1],), False),
            (([3, -4, 1, 2],), True),
        ],
        "P021": rescale_tests,
        "P044": [
            ((0, 2), "0"),
            ((0, 9), "0"),
            ((1, 3), "1"),
            ((8, 3), "22"),
            ((8, 2), "1000"),
            ((7, 2), "111"),
            ((10, 3), "101"),
            ((100, 7), "202"),
            ((255, 5), "2010"),
            ((9, 9), "10"),
        ],
        "P045": [
            ((5, 3), 7.5),
            ((10.5, 3.5), 18.375),
            ((0, 0), 0.0),
            ((10, 2), 10.0),
            ((2.5, 4), 5.0),
        ],
        "P049": modp_tests,
        "P051": [
            (("",), ""),
            (("abcdef\nghijklm",), "bcdf\nghjklm"),
            (("abcdef",), "bcdf"),
            (("aaaaa",), ""),
            (("aaBAA",), "B"),
            (("zbcd",), "zbcd"),
            (("ybcd",), "ybcd"),
            (("AEIOU",), ""),
            (("xYz",), "xYz"),
        ],
        "P068": pluck_tests,
        "P079": [
            ((0,), "db0db"),
            ((1,), "db1db"),
            ((15,), "db1111db"),
            ((32,), "db100000db"),
            ((1023,), "db1111111111db"),
            ((6,), "db110db"),
        ],
        "P087": [
            (([], 1), []),
            (([[], [1], [1, 2, 3]], 3), [(2, 2)]),
            (
                ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
                [(0, 0), (1, 4), (1, 0), (2, 5), (2, 0)],
            ),
            (([[1, 2, 3], []], 2), [(0, 1)]),
            (([[1, 2, 1], [1]], 1), [(0, 2), (0, 0), (1, 0)]),
        ],
        "P091": [
            (("Hello world",), 0),
            (("The sky is blue. The sun is shining. I love this weather",), 1),
            (("I",), 0),
            (("Have you ever gone skydiving before? I did it once and it was amazing.",), 1),
            ((" I love this. It doesn't matter",), 1),
            (("?.I love you!",), 1),
            (("I love. I. I!",), 1),
        ],
        "P097": [
            ((148, 412), 16),
            ((19, 28), 72),
            ((2020, 1851), 0),
            ((14, -15), 20),
            ((-6, -9), 54),
            ((-1, 2), 2),
            ((-10, 4), 0),
        ],
        "P108": [
            (([],), 0),
            (([-1, 11, -11],), 1),
            (([1, 1, 2],), 3),
            (([-1, -2, 0],), 0),
            (([12, 23, 34, -45, -56, 0],), 5),
            (([-10, 10, -101],), 1),
            (([-90, 90, 99],), 2),
        ],
        "P117": [
            (("Mary had a little lamb", 4), ["little"]),
            (("Mary had a little lamb", 3), ["Mary", "lamb"]),
            (("simple white space", 2), []),
            (("Hello world", 4), ["world"]),
            (("Uncle sam", 3), ["Uncle"]),
            (("", 1), []),
            (("a a a", 0), ["a", "a", "a"]),
            (("a  a", 0), ["a", "a"]),
            (("b  b", 1), ["b", "b"]),
            (("python", 5), ["python"]),
        ],
        "P122": [
            (([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), 24),
            (([-100, -89, -77, -55, 900, -44, -22, -11], 7), -287),
            (([-99, -88, -77, -66, -55, -44, -33, -22, -11], 5), -385),
            (([1, 100, 99, -100, 0], 3), 100),
            (([1, 100, 99, -100, 0], 5), 100),
            (([100, 1], 1), 0),
        ],
        "P129": min_path_tests,
        "P140": [
            (("Example",), "Example"),
            (("Example 1",), "Example_1"),
            ((" Example 2",), "_Example_2"),
            ((" Example   3",), "_Example-3"),
            (("Hey    there!",), "Hey-there!"),
            (("Mudasir Hanif ",), "Mudasir_Hanif_"),
            (("  ",), "__"),
            (("    ",), "-"),
            ((" a  b   c",), "_a__b-c"),
        ],
        "P142": [
            (([1, 2, 3],), 6),
            (([],), 0),
            (([-1, -5, 2, -1, -5],), -126),
            (([0, 0, 0, 0],), 0),
            (([1, 2, 3, 4, 5, 6, 7, 8],), 210),
            (([-1] * 12,), sum(value ** 2 if index % 3 == 0 else value ** 3 if index % 4 == 0 and index % 3 else value for index, value in enumerate([-1] * 12))),
        ],
        "P148": [
            (("Jupiter", "Neptune"), ("Saturn", "Uranus")),
            (("Earth", "Mercury"), ("Venus",)),
            (("Mercury", "Uranus"), ("Venus", "Earth", "Mars", "Jupiter", "Saturn")),
            (("Neptune", "Jupiter"), ("Saturn", "Uranus")),
            (("Uranus", "Mercury"), ("Venus", "Earth", "Mars", "Jupiter", "Saturn")),
            (("Earth", "Earth"), ()),
            (("Pluto", "Earth"), ()),
            (("Earth", "Pluto"), ()),
        ],
        "P150": [
            ((7, 34, 12), 34),
            ((15, 8, 5), 5),
            ((-2, 0, 1), 1),
            ((2, 34, 12), 34),
            ((1, 34, 12), 12),
            ((0, 34, 12), 12),
            ((97, "prime", "not"), "prime"),
            ((997, "prime", "not"), "prime"),
            ((-7, "prime", "not"), "not"),
        ],
    }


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


def _parse_harness_result(raw_result: str) -> str:
    parsed = json.loads(raw_result)
    status = parsed.get("status")
    return "PASS" if status == "PASS" else "FAIL"


def verify(task_id: str, code: str) -> str:
    """Grade one submission, returning either ``"PASS"`` or ``"FAIL"``."""
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL"

        function_name = _FUNCTION_NAMES.get(task_id)
        test_cases = _test_cases().get(task_id)
        if function_name is None or test_cases is None:
            return "FAIL"

        with tempfile.TemporaryDirectory(prefix="function_task_verify_") as temp_directory:
            result_path = Path(temp_directory) / "result.json"
            payload = json.dumps({"code": code, "cases_source": repr(test_cases)}).encode("utf-8")
            command = [
                sys.executable,
                "-E",
                "-B",
                "-c",
                _HARNESS,
                function_name,
                str(SUBMISSION_TIMEOUT_SECONDS),
                str(result_path),
            ]
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"

            try:
                subprocess.run(
                    command,
                    input=payload,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=PROCESS_TIMEOUT_SECONDS,
                    check=False,
                    cwd=temp_directory,
                    env=environment,
                )
                raw_result = result_path.read_text(encoding="utf-8")
                return _parse_harness_result(raw_result)
            except (OSError, subprocess.TimeoutExpired, ValueError, json.JSONDecodeError):
                return "FAIL"
    except Exception:
        return "FAIL"
