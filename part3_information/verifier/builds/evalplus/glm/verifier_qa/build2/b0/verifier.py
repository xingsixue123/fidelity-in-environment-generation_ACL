"""Hidden grader for the twenty function-level tasks in this batch."""

from __future__ import annotations

import ast
import json
import os
import signal
import subprocess
import sys
from typing import Any


TIME_LIMIT_SECONDS = 4.0


RUNNER_SOURCE = r'''
import json
import os
import resource
import sys


def apply_limits():
    limits = {
        resource.RLIMIT_CORE: (0, 0),
        resource.RLIMIT_FSIZE: (2 * 1024 * 1024, 2 * 1024 * 1024),
        resource.RLIMIT_NOFILE: (128, 128),
        resource.RLIMIT_NPROC: (64, 64),
        resource.RLIMIT_STACK: (8 * 1024 * 1024, 8 * 1024 * 1024),
        resource.RLIMIT_AS: (512 * 1024 * 1024, 512 * 1024 * 1024),
    }
    for limit, value in limits.items():
        try:
            resource.setrlimit(limit, value)
        except (OSError, ValueError):
            pass


def main():
    apply_limits()
    payload = json.loads(sys.stdin.buffer.read())
    result_fd = int(payload["result_fd"])
    namespace = {"__name__": "__main__", "__file__": "<submission>"}
    try:
        exec(compile(payload["code"], "<submission>", "exec"), namespace)
        function = namespace[payload["function"]]
        result = function(*payload["input"])
        message = {"ok": True, "repr": repr(result)}
    except BaseException as exc:
        message = {
            "ok": False,
            "error": type(exc).__name__,
        }
    try:
        os.write(result_fd, json.dumps(message).encode("utf-8"))
    except OSError:
        pass


if __name__ == "__main__":
    main()
'''


SUPERVISOR_SOURCE = r'''
import json
import os
import signal
import subprocess
import sys
import tempfile


def main():
    payload = json.loads(sys.stdin.buffer.read())
    runner_payload = {
        "code": payload["code"],
        "function": payload["function"],
        "input": payload["input"],
        "runner_source": payload["runner_source"],
    }
    scratch = tempfile.mkdtemp(prefix="submission-run-")
    output_path = os.path.join(scratch, "output")
    result_read, result_write = os.pipe()
    os.set_inheritable(result_write, True)
    runner_payload["result_fd"] = result_write
    runner_payload = json.dumps(runner_payload).encode("utf-8")
    try:
        with open(output_path, "wb") as output_file:
            process = subprocess.Popen(
                [sys.executable, "-I", "-c", payload["runner_source"]],
                stdin=subprocess.PIPE,
                stdout=output_file,
                stderr=output_file,
                cwd=scratch,
                start_new_session=True,
                close_fds=True,
                pass_fds=(result_write,),
            )
        os.close(result_write)
        try:
            process.communicate(runner_payload, timeout=payload["time_limit"])
            return_code = process.returncode
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except OSError:
                process.kill()
            process.communicate()
            return_code = "timeout"
        output = os.read(result_read, 2 * 1024 * 1024)
        print(json.dumps({
            "return_code": return_code,
            "result": output.decode("utf-8", "replace"),
        }))
    finally:
        os.close(result_read)
        import shutil
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    main()
'''


TESTS = {
    "P001": {
        "function": "separate_paren_groups",
        "cases": [
            {"input": "", "expected": []},
            {"input": "( ) (( )) (( )( ))", "expected": ["()", "(())", "(()())"]},
            {"input": " " + "(" * 18 + ")" * 18 + " ", "expected": ["(" * 18 + ")" * 18]},
            {"input": "(()())((()))", "expected": ["(()())", "((()))"]},
        ],
    },
    "P003": {
        "function": "below_zero",
        "cases": [
            {"input": [1, 2, 3], "expected": False},
            {"input": [1, 2, -4, 5], "expected": True},
            {"input": [1, -2], "expected": True},
            {"input": [100] + [-1] * 69, "expected": False},
            {"input": [0] * 70, "expected": False},
        ],
    },
    "P021": {
        "function": "rescale_to_unit",
        "cases": [
            {"input": [1.0, 2.0, 3.0, 4.0, 5.0], "expected": [0.0, 0.25, 0.5, 0.75, 1.0]},
            {"input": [5.0, 1.0], "expected": [1.0, 0.0]},
            {"input": [2.0, 2.0], "expected": [0.0, 0.0]},
            {"input": [-2.5, 0.0, 2.5], "expected": [0.0, 0.5, 1.0]},
        ],
    },
    "P044": {
        "function": "change_base",
        "cases": [
            {"input": (8, 3), "expected": "22"},
            {"input": (8, 2), "expected": "1000"},
            {"input": (7, 2), "expected": "111"},
            {"input": (0, 9), "expected": "0"},
            {"input": (10**31, 9), "expected": "281806736186488601336302274622041"},
        ],
    },
    "P045": {
        "function": "triangle_area",
        "cases": [
            {"input": (5, 3), "expected": 7.5},
            {"input": (10, 2), "expected": 10.0},
            {"input": (0.25, 8), "expected": 1.0},
            {"input": (10**8, 3), "expected": 1.5 * 10**8},
        ],
    },
    "P049": {
        "function": "modp",
        "cases": [
            {"input": (3, 5), "expected": 3},
            {"input": (0, 1), "expected": 0},
            {"input": (17, 2), "expected": 0},
            {"input": (1101, 101), "expected": 2},
            {"input": (1050000, 1000003), "expected": pow(2, 1050000, 1000003)},
        ],
    },
    "P051": {
        "function": "remove_vowels",
        "cases": [
            {"input": "", "expected": ""},
            {"input": "abcdef\nghijklm", "expected": "bcdf\nghjklm"},
            {"input": "aaBAA", "expected": "B"},
            {"input": "ybcd", "expected": "ybcd"},
            {"input": "rythm", "expected": "rythm"},
            {"input": "aEiOu" + "xyz" * 200, "expected": "xyz" * 200},
        ],
    },
    "P068": {
        "function": "pluck",
        "cases": [
            {"input": [4, 2, 3], "expected": [2, 1]},
            {"input": [5, 0, 3, 0, 4, 2], "expected": [0, 1]},
            {"input": [], "expected": []},
            {"input": [1, 3, 5], "expected": []},
            {"input": [7, 6, 5, 4], "expected": [4, 3]},
        ],
    },
    "P079": {
        "function": "decimal_to_binary",
        "cases": [
            {"input": 0, "expected": "db0db"},
            {"input": 15, "expected": "db1111db"},
            {"input": 32, "expected": "db100000db"},
            {"input": 10**31, "expected": "db" + bin(10**31)[2:] + "db"},
        ],
    },
    "P087": {
        "function": "get_row",
        "cases": [
            {"input": ([[], [1], [1, 2, 3]], 3), "expected": [(2, 2)]},
            {"input": ([], 1), "expected": []},
            {
                "input": (
                    [[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]],
                    1,
                ),
                "expected": [(0, 0), (1, 4), (1, 0), (2, 5), (2, 0)],
            },
            {"input": ([[7, 7], [7, 7]], 7), "expected": [(0, 1), (0, 0), (1, 1), (1, 0)]},
            {"input": ([[2, 4], [], [2, 6]], 5), "expected": []},
        ],
    },
    "P091": {
        "function": "is_bored",
        "cases": [
            {"input": "Hello world", "expected": 0},
            {"input": "I", "expected": 0},
            {"input": " i am here", "expected": 0},
            {"input": " I am here", "expected": 1},
            {"input": "Hi.I am here", "expected": 1},
            {"input": "I am here? I think so. You go", "expected": 2},
        ],
    },
    "P097": {
        "function": "multiply",
        "cases": [
            {"input": (148, 412), "expected": 16},
            {"input": (19, 28), "expected": 72},
            {"input": (2020, 1851), "expected": 0},
            {"input": (-13, 4), "expected": 12},
            {"input": (14, -15), "expected": 20},
            {"input": (-10**10, -10**10 + 3), "expected": 0},
        ],
    },
    "P108": {
        "function": "count_nums",
        "cases": [
            {"input": [], "expected": 0},
            {"input": [-1, 11, -11], "expected": 1},
            {"input": [1, 1, 2], "expected": 3},
            {"input": [0, -100, 100, -123], "expected": 2},
            {"input": [10**85, -(10**85), -(10**85 - 1)], "expected": 2},
        ],
    },
    "P117": {
        "function": "select_words",
        "cases": [
            {"input": ("", 0), "expected": []},
            {"input": ("Mary had a little lamb", 4), "expected": ["little"]},
            {"input": ("Mary had a little lamb", 3), "expected": ["Mary", "lamb"]},
            {"input": ("simple white space", 2), "expected": []},
            {"input": ("a y", 0), "expected": ["a"]},
            {"input": ("a y", 1), "expected": ["y"]},
        ],
    },
    "P122": {
        "function": "add_elements",
        "cases": [
            {"input": ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), "expected": 24},
            {"input": ([-10, -99, -100, 5], 3), "expected": -109},
            {"input": ([100, -100, 99], 3), "expected": 99},
            {"input": (list(range(1, 101)), 70), "expected": sum(range(1, 71))},
        ],
    },
    "P129": {
        "function": "minPath",
        "cases": [
            {
                "input": ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3),
                "expected": None,
            },
            {
                "input": ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
                "expected": [1],
            },
            {
                "input": ([[1, 2], [3, 4]], 25),
                "expected": None,
            },
            {
                "input": ([[9, 2, 5], [4, 8, 1], [7, 3, 6]], 25),
                "expected": None,
            },
        ],
    },
    "P140": {
        "function": "fix_spaces",
        "cases": [
            {"input": "Example", "expected": "Example"},
            {"input": "Example 1", "expected": "Example_1"},
            {"input": " Example 2", "expected": "_Example_2"},
            {"input": " Example   3", "expected": "_Example-3"},
            {"input": "a\t b  c   d", "expected": "a\t_b__c-d"},
            {"input": "例 词    组", "expected": "例_词-组"},
        ],
    },
    "P142": {
        "function": "sum_squares",
        "cases": [
            {"input": [], "expected": 0},
            {"input": [1, 2, 3], "expected": 6},
            {"input": [-1, -5, 2, -1, -5], "expected": -126},
            {
                "input": [3 * 10**9] * 6,
                "expected": 2 * (3 * 10**9) ** 2 + (3 * 10**9) ** 3 + 3 * (3 * 10**9),
            },
            {"input": list(range(-35, 36)), "expected": None},
        ],
    },
    "P148": {
        "function": "bf",
        "cases": [
            {"input": ("Jupiter", "Neptune"), "expected": ("Saturn", "Uranus")},
            {"input": ("Earth", "Mercury"), "expected": ("Venus",)},
            {
                "input": ("Mercury", "Uranus"),
                "expected": ("Venus", "Earth", "Mars", "Jupiter", "Saturn"),
            },
            {"input": ("Pluto", "Mars"), "expected": ()},
            {"input": ("", "Mars"), "expected": ()},
        ],
    },
    "P150": {
        "function": "x_or_y",
        "cases": [
            {"input": (7, 34, 12), "expected": 34},
            {"input": (15, 8, 5), "expected": 5},
            {"input": (-101, "prime", "not-prime"), "expected": "not-prime"},
            {"input": (0, 1, 2), "expected": 2},
            {"input": (1, 1, 2), "expected": 2},
            {"input": (7921, "prime", "composite"), "expected": "composite"},
        ],
    },
}


def _min_path_reference(grid: list[list[int]], k: int) -> list[int]:
    size = len(grid)
    row, column = next(
        (r, c)
        for r, values in enumerate(grid)
        for c, value in enumerate(values)
        if value == 1
    )
    path = [1]
    for _ in range(k - 1):
        row, column = min(
            (
                (next_row, next_column)
                for next_row, next_column in (
                    (row - 1, column),
                    (row + 1, column),
                    (row, column - 1),
                    (row, column + 1),
                )
                if 0 <= next_row < size and 0 <= next_column < size
            ),
            key=lambda position: grid[position[0]][position[1]],
        )
        path.append(grid[row][column])
    return path


def _expected_value(task_id: str, input_value: Any, listed_expected: Any) -> Any:
    if task_id == "P129":
        grid, k = input_value
        return _min_path_reference(grid, k)
    if task_id == "P142" and input_value == list(range(-35, 36)):
        total = 0
        for index, value in enumerate(input_value):
            if index % 3 == 0:
                total += value**2
            elif index % 4 == 0:
                total += value**3
            else:
                total += value
        return total
    return listed_expected


def _submission_input(task_id: str, raw_input: Any) -> tuple[Any, ...]:
    if task_id in {
        "P044",
        "P045",
        "P049",
        "P087",
        "P117",
        "P122",
        "P129",
        "P148",
        "P150",
    }:
        return tuple(raw_input)
    return (raw_input,)


class _InvalidResult:
    def __eq__(self, other: object) -> bool:
        return False


def _compare(task_id: str, expected: Any, actual: Any) -> bool:
    if task_id == "P021":
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False
        return all(
            isinstance(value, (int, float)) and abs(value - target) <= 1e-6
            for value, target in zip(actual, expected)
        )
    if task_id == "P045":
        return isinstance(actual, (int, float)) and abs(actual - expected) <= 1e-6
    return actual == expected


def _run_one(code: str, function_name: str, input_value: Any) -> Any:
    payload = json.dumps({
        "code": code,
        "function": function_name,
        "input": input_value,
        "runner_source": RUNNER_SOURCE,
        "time_limit": TIME_LIMIT_SECONDS,
    }).encode("utf-8")
    try:
        completed = subprocess.run(
            [sys.executable, "-I", "-c", SUPERVISOR_SOURCE],
            input=payload,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=TIME_LIMIT_SECONDS + 0.25,
            start_new_session=True,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return _InvalidResult()
    if completed.returncode != 0:
        return _InvalidResult()
    try:
        envelope = json.loads(completed.stdout)
        if envelope.get("return_code") != 0:
            return _InvalidResult()
        result_message = json.loads(envelope["result"])
        if not result_message.get("ok"):
            return _InvalidResult()
        return ast.literal_eval(result_message["repr"])
    except (KeyError, TypeError, ValueError, SyntaxError, MemoryError, RecursionError):
        return _InvalidResult()


def verify(task_id: str, code: str) -> str:
    try:
        task = TESTS[task_id]
        for case in task["cases"]:
            expected = _expected_value(task_id, case["input"], case["expected"])
            actual = _run_one(code, task["function"], _submission_input(task_id, case["input"]))
            if not _compare(task_id, expected, actual):
                return "FAIL"
        return "PASS"
    except (KeyError, OSError, ValueError, TypeError):
        return "FAIL"
