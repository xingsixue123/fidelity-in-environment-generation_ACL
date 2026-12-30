"""Hidden verifier for the function-level coding tasks in this batch.

Every submission is executed in an isolated Python subprocess.  The child
process loads the submission once and then applies the task's selected test
calls, so a submission cannot run in this process or make ``verify`` raise.
"""

from __future__ import annotations

import ast
import json
import os
import signal
import subprocess
import sys
import tempfile
from typing import Any


SUBMISSION_TIMEOUT_SECONDS = 10.0

_WORKER_SOURCE = r'''
import ast
import json
import os
import sys


_RESULT_PATH = sys.argv[1]


def same_value(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(
            same_value(left, right) for left, right in zip(actual, expected)
        )
    if isinstance(expected, tuple):
        return len(actual) == len(expected) and all(
            same_value(left, right) for left, right in zip(actual, expected)
        )
    return actual == expected


def write_result(result):
    with open(_RESULT_PATH, "w", encoding="utf-8") as stream:
        json.dump(result, stream, separators=(",", ":"), default=repr)
        stream.flush()
        os.fsync(stream.fileno())


def evaluate(payload):
    try:
        compiled = compile(payload["code"], "<submission>", "exec")
    except BaseException:
        return {"status": "load_error"}

    namespace = {"__name__": "__submission__", "__file__": "<submission>"}
    try:
        exec(compiled, namespace, namespace)
    except BaseException:
        return {"status": "load_error"}

    function = namespace.get(payload["function"])
    if not callable(function):
        return {"status": "missing_function"}

    outcomes = []
    for test in payload["tests"]:
        try:
            args = ast.literal_eval(test["args"])
            expected = ast.literal_eval(test["expected"])
        except BaseException:
            return {"status": "worker_error"}
        try:
            actual = function(*args)
        except BaseException:
            outcomes.append(False)
            continue
        try:
            outcomes.append(same_value(actual, expected))
        except BaseException:
            outcomes.append(False)
    return {"status": "ok", "outcomes": outcomes}


def main():
    try:
        payload = json.load(sys.stdin)
        result = evaluate(payload)
    except BaseException:
        result = {"status": "worker_error"}
    write_result(result)


main()
os._exit(0)
'''

_TEST_CASES: dict[str, tuple[str, list[tuple[tuple[Any, ...], Any]]]] = {
    "P001": (
        "separate_paren_groups",
        [
            (("( ) (( )) (( )( ))",), ["()", "(())", "(()())"]),
            (("(()()) ((())) () ((())()())",), ["(()())", "((()))", "()", "((())()())"]),
            (("",), []),
            (("   ",), []),
            (("(())",), ["(())"]),
            (("() ()",), ["()", "()"]),
            (("  (  )  (  (  )  )  ",), ["()", "(())"]),
            (("(()) (())",), ["(())", "(())"]),
        ],
    ),
    "P003": (
        "below_zero",
        [
            (([],), False),
            (([1, 2, 3],), False),
            (([1, 2, -4, 5],), True),
            (([-1],), True),
            (([0],), False),
            (([1, -1],), False),
            (([1, 0, -2],), True),
        ],
    ),
    "P021": (
        "rescale_to_unit",
        [
            (([1.0, 2.0],), [0.0, 1.0]),
            (([1.0, 2.0, 3.0, 4.0, 5.0],), [0.0, 0.25, 0.5, 0.75, 1.0]),
            (
                ([10.0, 5.0, 2.5, 0.0, -2.5, -5.0, -10.0],),
                [1.0, 0.75, 0.625, 0.5, 0.375, 0.25, 0.0],
            ),
            (([2.0, 49.9],), [0.0, 1.0]),
            (([0.0, 0.5],), [0.0, 1.0]),
            (([-1.0, 0.0, 1.0],), [0.0, 0.5, 1.0]),
        ],
    ),
    "P044": (
        "change_base",
        [
            ((0, 2), "0"),
            ((1, 2), "1"),
            ((8, 3), "22"),
            ((8, 2), "1000"),
            ((7, 2), "111"),
            ((10, 2), "1010"),
            ((255, 2), "11111111"),
            ((9, 9), "10"),
            ((0, 9), "0"),
        ],
    ),
    "P045": (
        "triangle_area",
        [
            ((5, 3), 7.5),
            ((10.5, 3.5), 18.375),
            ((0, 3), 0.0),
            ((-2, 4), -4.0),
            ((1.25, 4.0), 2.5),
        ],
    ),
    "P049": (
        "modp",
        [
            ((0, 1), 0),
            ((1, 2), 0),
            ((0, 101), 1),
            ((3, 5), 3),
            ((1101, 101), 2),
            ((3, 11), 8),
            ((100, 101), 1),
            ((19, 2), 0),
            ((10, 7), 2),
            ((10_000, 1_000_000_007), pow(2, 10_000, 1_000_000_007)),
        ],
    ),
    "P051": (
        "remove_vowels",
        [
            (("",), ""),
            (("abcdef\nghijklm",), "bcdf\nghjklm"),
            (("abcdef",), "bcdf"),
            (("aaaaa",), ""),
            (("aaBAA",), "B"),
            (("zbcd",), "zbcd"),
            (("ybcd",), "ybcd"),
            (("AEIOUaeiou",), ""),
        ],
    ),
    "P068": (
        "pluck",
        [
            (([4, 2, 3],), [2, 1]),
            (([1, 2, 3],), [2, 1]),
            (([],), []),
            (([5, 0, 3, 0, 4, 2],), [0, 1]),
            (([10000, 1, 1, 7, 1, 1],), [10000, 0]),
            (([1, 3, 5],), []),
            (([2, 2],), [2, 0]),
            (([1, 0, 3],), [0, 1]),
            (([1] * 10_000 + [0],), [0, 10_000]),
        ],
    ),
    "P079": (
        "decimal_to_binary",
        [
            ((0,), "db0db"),
            ((1,), "db1db"),
            ((15,), "db1111db"),
            ((32,), "db100000db"),
            ((63,), "db111111db"),
            ((255,), "db11111111db"),
            ((10**18,), f"db{bin(10**18)[2:]}db"),
        ],
    ),
    "P087": (
        "get_row",
        [
            (
                (
                    [
                        [1, 2, 3, 4, 5, 6],
                        [1, 2, 3, 4, 1, 6],
                        [1, 2, 3, 4, 5, 1],
                    ],
                    1,
                ),
                [(0, 0), (1, 4), (1, 0), (2, 5), (2, 0)],
            ),
            (([], 1), []),
            (([[], [1], [1, 2, 3]], 3), [(2, 2)]),
            (([[1, 2, 3], [4, 5, 6]], 7), []),
            (([[1, 1], [1]], 1), [(0, 1), (0, 0), (1, 0)]),
            (([[2, 1, 2]], 2), [(0, 2), (0, 0)]),
            (([[0], [0, 0]], 0), [(0, 0), (1, 1), (1, 0)]),
        ],
    ),
    "P091": (
        "is_bored",
        [
            (("Hello world",), 0),
            (("The sky is blue. The sun is shining. I love this weather",), 1),
            (("I",), 0),
            (("I love this weather",), 1),
            (("It is sunny. I am here.",), 1),
            (("You and I are friends.",), 0),
            (("I. I",), 0),
            (("I am here! Is it raining? I like it.",), 2),
            (("",), 0),
        ],
    ),
    "P097": (
        "multiply",
        [
            ((148, 412), 16),
            ((19, 28), 72),
            ((2020, 1851), 0),
            ((14, -15), 20),
            ((-6, -9), 54),
            ((0, 5), 0),
            ((-1, -1), 1),
            ((10, -20), 0),
        ],
    ),
    "P108": (
        "count_nums",
        [
            (([],), 0),
            (([-1, 11, -11],), 1),
            (([1, 1, 2],), 3),
            (([-1, -2, 0],), 0),
            (([12, 23, 34, -45, -56, 0],), 5),
            (([-123, 123],), 2),
            (([-111],), 1),
            (([-24],), 1),
            (([-21],), 0),
        ],
    ),
    "P117": (
        "select_words",
        [
            (("Mary had a little lamb", 4), ["little"]),
            (("Mary had a little lamb", 3), ["Mary", "lamb"]),
            (("simple white space", 2), []),
            (("Hello world", 4), ["world"]),
            (("Uncle sam", 3), ["Uncle"]),
            (("", 3), []),
            (("a e i o u", 0), ["a", "e", "i", "o", "u"]),
            (("Mary had a little lamb", 0), ["a"]),
            (("Mary  had  a  little  lamb", 0), ["a"]),
            (("rhythm", 6), ["rhythm"]),
        ],
    ),
    "P122": (
        "add_elements",
        [
            (([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), 24),
            (([-100, -89, -77, -55, 900, -44, -22, -11], 7), -287),
            (([-99, -88, -77, -66, -55, -44, -33, -22, -11], 5), -385),
            (([111, 21, 3, 4000, 5, 6, 7, 8, 9], 9), 59),
            (([100, 99, 10, 1], 4), 110),
            (([1], 1), 1),
            (([-1, -100, 2], 3), 1),
            (([0] * 99 + [1], 100), 1),
        ],
    ),
    "P129": (
        "minPath",
        [
            (([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3), [1, 2, 1]),
            (([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1), [1]),
            (([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 5), [1, 4, 1, 4, 1]),
            (([[1, 3], [4, 2]], 3), [1, 3, 1]),
            (([[2, 1], [4, 3]], 3), [1, 2, 1]),
            (([[6, 1, 5], [7, 3, 8], [2, 4, 9]], 4), [1, 3, 1, 3]),
            (([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 7), [1, 2, 1, 2, 1, 2, 1]),
            (([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 8), [1, 4, 1, 4, 1, 4, 1, 4]),
            (
                (
                    [
                        [1, 6, 11, 16],
                        [7, 2, 12, 15],
                        [8, 13, 3, 14],
                        [9, 10, 4, 5],
                    ],
                    4,
                ),
                [1, 6, 1, 6],
            ),
        ],
    ),
    "P140": (
        "fix_spaces",
        [
            (("Example",), "Example"),
            (("Example 1",), "Example_1"),
            ((" Example 2",), "_Example_2"),
            ((" Example   3",), "_Example-3"),
            (("Hey    there!",), "Hey-there!"),
            (("Mudasir Hanif ",), "Mudasir_Hanif_"),
            (("  ",), "__"),
            (("a  b   c",), "a__b-c"),
        ],
    ),
    "P142": (
        "sum_squares",
        [
            (([1, 2, 3],), 6),
            (([],), 0),
            (([-1, -5, 2, -1, -5],), -126),
            (([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],), 1062),
            (([-1, 1, -1, 1, -1, 1, -1, 1, -1, 1, -1, 1],), 4),
        ],
    ),
    "P148": (
        "bf",
        [
            (("Jupiter", "Neptune"), ("Saturn", "Uranus")),
            (("Earth", "Mercury"), ("Venus",)),
            (("Mercury", "Uranus"), ("Venus", "Earth", "Mars", "Jupiter", "Saturn")),
            (("Neptune", "Earth"), ("Mars", "Jupiter", "Saturn", "Uranus")),
            (("Neptune", "Mercury"), ("Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus")),
            (("Earth", "Earth"), ()),
            (("Pluto", "Earth"), ()),
            (("Earth", "Pluto"), ()),
        ],
    ),
    "P150": (
        "x_or_y",
        [
            ((7, 34, 12), 34),
            ((15, 8, 5), 5),
            ((-2, 0, 1), 1),
            ((0, 10, 20), 20),
            ((1, 10, 20), 20),
            ((2, 3, 4), 3),
            ((97, 1, 2), 1),
            ((100, 1, 2), 2),
            ((7919, 5, 6), 5),
            ((7920, 5, 6), 6),
        ],
    ),
}


def _make_payload(task_id: str, code: str) -> str:
    function_name, cases = _TEST_CASES[task_id]
    serialized_cases = [
        {"args": repr(args), "expected": repr(expected)} for args, expected in cases
    ]
    return json.dumps(
        {"code": code, "function": function_name, "tests": serialized_cases}
    )


def _stop_process_group(process: subprocess.Popen[str]) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        process.kill()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        pass


def verify(task_id: str, code: str) -> str:
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL"
        if task_id not in _TEST_CASES:
            return "FAIL"

        with tempfile.TemporaryDirectory(prefix="function_task_verifier_") as temp_dir:
            worker_path = os.path.join(temp_dir, "submission_worker.py")
            result_path = os.path.join(temp_dir, "result.json")
            with open(worker_path, "w", encoding="utf-8") as worker_file:
                worker_file.write(_WORKER_SOURCE)

            environment = os.environ.copy()
            environment.pop("PYTHONPATH", None)
            environment["PYTHONDONTWRITEBYTECODE"] = "1"

            process = subprocess.Popen(
                [sys.executable, "-I", "-B", worker_path, result_path],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                cwd=temp_dir,
                env=environment,
                text=True,
                start_new_session=True,
            )
            try:
                process.communicate(
                    input=_make_payload(task_id, code),
                    timeout=SUBMISSION_TIMEOUT_SECONDS,
                )
            except subprocess.TimeoutExpired:
                _stop_process_group(process)
                return "FAIL"

            if process.returncode != 0:
                return "FAIL"

            try:
                with open(result_path, encoding="utf-8") as result_file:
                    result = json.load(result_file)
            except (OSError, json.JSONDecodeError):
                return "FAIL"

            if result.get("status") != "ok":
                return "FAIL"
            outcomes = result.get("outcomes")
            case_count = len(_TEST_CASES[task_id][1])
            if not isinstance(outcomes, list) or len(outcomes) != case_count:
                return "FAIL"
            if any(outcome is not True for outcome in outcomes):
                return "FAIL"
            return "PASS"
    except BaseException:
        return "FAIL"
