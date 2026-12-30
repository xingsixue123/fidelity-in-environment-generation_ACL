"""Subprocess-based verifier for the function-level tasks in this batch."""

from __future__ import annotations

import ast
import json
import math
import os
import resource
import signal
import subprocess
import sys
from typing import Any


TASK_IDS = {
    "P001", "P003", "P021", "P044", "P045", "P049", "P051", "P068",
    "P079", "P087", "P091", "P097", "P108", "P117", "P122", "P129",
    "P140", "P142", "P148", "P150",
}

TIMEOUT_SECONDS = 10.0

# Each test is (arguments, expected value, comparison mode).
TESTS: dict[str, list[tuple[tuple[Any, ...], Any, str]]] = {
    "P001": [
        (("( ) (( )) (( )( ))",), ["()", "(())", "(()())"], "exact"),
        (("() (()) ((())) (((())))",), ["()", "(())", "((()))", "(((())))"], "exact"),
        (("  ( ( ) )   (( )) ",), ["(())", "(())"], "exact"),
        (("",), [], "exact"),
        (("(()) ((()))",), ["(())", "((()))"], "exact"),
    ],
    "P003": [
        (([],), False, "exact"),
        (([1, 2],), False, "exact"),
        (([1, -1, 1],), False, "exact"),
        (([2, -3, 1],), True, "exact"),
        (([-1],), True, "exact"),
        (([1, 2, 3, -6],), False, "exact"),
        (([1, -1, -1],), True, "exact"),
    ],
    "P021": [
        (([1.0, 2.0, 3.0, 4.0, 5.0],), [0.0, 0.25, 0.5, 0.75, 1.0], "float_close"),
        (([2, 2, 2, 5],), [0.0, 0.0, 0.0, 1.0], "float_close"),
        (([5, 1],), [1.0, 0.0], "float_close"),
        (([-2, 0, 2],), [0.0, 0.5, 1.0], "float_close"),
        (([10, -10, 0],), [1.0, 0.0, 0.5], "float_close"),
        (([1, 1, 2],), [0.0, 0.0, 1.0], "float_close"),
    ],
    "P044": [
        ((8, 3), "22", "exact"),
        ((8, 2), "1000", "exact"),
        ((7, 2), "111", "exact"),
        ((10, 2), "1010", "exact"),
        ((1, 2), "1", "exact"),
        ((255, 9), "313", "exact"),
        ((100, 9), "121", "exact"),
    ],
    "P045": [
        ((5, 3), 7.5, "float_close"),
        ((0, 10), 0.0, "float_close"),
        ((2.5, 4), 5.0, "float_close"),
        ((100, 0.1), 5.0, "float_close"),
        ((7, 9), 31.5, "float_close"),
    ],
    "P049": [
        ((3, 5), 3, "exact"),
        ((1101, 101), 2, "exact"),
        ((0, 101), 1, "exact"),
        ((3, 11), 8, "exact"),
        ((100, 101), 1, "exact"),
        ((1, 1), 0, "exact"),
        ((10, 2), 0, "exact"),
        ((100_000_000, 97), pow(2, 100_000_000, 97), "exact"),
        ((123_456_789, 1_000_000_007), pow(2, 123_456_789, 1_000_000_007), "exact"),
    ],
    "P051": [
        (("",), "", "exact"),
        (("abcdef\nghijklm",), "bcdf\nghjklm", "exact"),
        (("aaaaa",), "", "exact"),
        (("aaBAA",), "B", "exact"),
        (("zbcd",), "zbcd", "exact"),
        (("AEIOUaeiou",), "", "exact"),
        (("rhythm",), "rhythm", "exact"),
        (("Hello, World!",), "Hll, Wrld!", "exact"),
    ],
    "P068": [
        (([],), [], "exact"),
        (([4, 2, 3],), [2, 1], "exact"),
        (([1, 2, 3],), [2, 1], "exact"),
        (([5, 0, 3, 0, 4, 2],), [0, 1], "exact"),
        (([1, 3, 5],), [], "exact"),
        (([2],), [2, 0], "exact"),
        (([3, 6, 2, 8, 4, 2],), [2, 2], "exact"),
        (([9, 7, 4, 8, 6],), [4, 2], "exact"),
        (([1] * 5000 + [0] + [1] * 4999,), [0, 5000], "exact"),
    ],
    "P079": [
        ((0,), "db0db", "exact"),
        ((1,), "db1db", "exact"),
        ((15,), "db1111db", "exact"),
        ((32,), "db100000db", "exact"),
        ((255,), "db11111111db", "exact"),
        ((1023,), "db1111111111db", "exact"),
        ((2**20,), "db1" + "0" * 20 + "db", "exact"),
        ((10**30,), "db" + bin(10**30)[2:] + "db", "exact"),
    ],
    "P087": [
        (
            ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
            [(0, 0), (1, 4), (1, 0), (2, 5), (2, 0)],
            "exact",
        ),
        (([], 1), [], "exact"),
        (([[], [1], [1, 2, 3]], 3), [(2, 2)], "exact"),
        (([[1, 2], [2, 1], [2, 2]], 2), [(0, 1), (1, 0), (2, 1), (2, 0)], "exact"),
        (([[1], [1, 1]], 1), [(0, 0), (1, 1), (1, 0)], "exact"),
        (([[4, 5, 6], [7, 8, 9]], 1), [], "exact"),
    ],
    "P091": [
        (("Hello world",), 0, "exact"),
        (("The sky is blue. The sun is shining. I love this weather",), 1, "exact"),
        (("I am here. You are there. I like it!",), 2, "exact"),
        (("I. I? I! We go.",), 3, "exact"),
        (("i am here.",), 0, "exact"),
        (("Nobody? I do. Yes! I can.",), 2, "exact"),
        ((".",), 0, "exact"),
        (("Only I",), 0, "exact"),
        (("X. I.",), 1, "exact"),
    ],
    "P097": [
        ((148, 412), 16, "exact"),
        ((19, 28), 72, "exact"),
        ((2020, 1851), 0, "exact"),
        ((14, -15), 20, "exact"),
        ((-14, 15), 20, "exact"),
        ((-14, -15), 20, "exact"),
        ((0, 123), 0, "exact"),
        ((10, 23), 0, "exact"),
        ((999, 999), 81, "exact"),
    ],
    "P108": [
        (([],), 0, "exact"),
        (([-1, 11, -11],), 1, "exact"),
        (([1, 1, 2],), 3, "exact"),
        (([0],), 0, "exact"),
        (([-111],), 1, "exact"),
        (([-12],), 1, "exact"),
        (([10, 1],), 2, "exact"),
        (([-101],), 0, "exact"),
        (([-1011],), 1, "exact"),
        (([-100],), 0, "exact"),
    ],
    "P117": [
        (("Mary had a little lamb", 4), ["little"], "exact"),
        (("Mary had a little lamb", 3), ["Mary", "lamb"], "exact"),
        (("simple white space", 2), [], "exact"),
        (("Hello world", 4), ["world"], "exact"),
        (("Uncle sam", 3), ["Uncle"], "exact"),
        (("a e i o u", 0), ["a", "e", "i", "o", "u"], "exact"),
        (("", 0), [], "exact"),
        (("a  dog", 0), ["a"], "exact"),
        (("a  dog", 2), ["dog"], "exact"),
        (("EA by", 0), ["EA"], "exact"),
        (("EA by", 2), ["by"], "exact"),
    ],
    "P122": [
        (([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), 24, "exact"),
        (([12, -13, 100, 7], 2), -1, "exact"),
        (([99, 100, 1], 2), 99, "exact"),
        (([100, -100, 1], 3), 1, "exact"),
        (([-99, -100, 100], 2), -99, "exact"),
        (([0, 0], 1), 0, "exact"),
        (([123, 45, 67], 3), 112, "exact"),
    ],
    "P129": [
        (([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3), [1, 2, 1], "exact"),
        (([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1), [1], "exact"),
        (([[1, 2], [3, 4]], 4), [1, 2, 1, 2], "exact"),
        (([[2, 1], [3, 4]], 2), [1, 2], "exact"),
        (([[4, 1, 3], [2, 5, 6], [7, 8, 9]], 3), [1, 3, 1], "exact"),
        (([[4, 1, 3], [2, 5, 6], [7, 8, 9]], 5), [1, 3, 1, 3, 1], "exact"),
    ],
    "P140": [
        (("Example",), "Example", "exact"),
        (("Example 1",), "Example_1", "exact"),
        ((" Example 2",), "_Example_2", "exact"),
        ((" Example   3",), "_Example-3", "exact"),
        ((" Example  3",), "_Example__3", "exact"),
        (("a  b   c    d",), "a__b-c-d", "exact"),
        ((" ",), "_", "exact"),
        (("   ",), "-", "exact"),
        (("no_spaces",), "no_spaces", "exact"),
    ],
    "P142": [
        (([],), 0, "exact"),
        (([1, 2, 3],), 6, "exact"),
        (([-1, -5, 2, -1, -5],), -126, "exact"),
        (([3],), 3, "exact"),
        (([4],), 4, "exact"),
        (([12],), 12, "exact"),
        (([-3],), 3, "exact"),
        (([-4],), -4, "exact"),
        (([-12],), -12, "exact"),
        (([3, 0],), 9, "exact"),
        (([4, 0],), 64, "exact"),
        (([-4, 0],), -64, "exact"),
        (([3, 4, 12],), 25, "exact"),
    ],
    "P148": [
        (("Jupiter", "Neptune"), ("Saturn", "Uranus"), "exact"),
        (("Earth", "Mercury"), ("Venus",), "exact"),
        (
            ("Mercury", "Uranus"),
            ("Venus", "Earth", "Mars", "Jupiter", "Saturn"),
            "exact",
        ),
        (
            ("Neptune", "Mercury"),
            ("Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus"),
            "exact",
        ),
        (("Mercury", "Mercury"), (), "exact"),
        (("Pluto", "Mars"), (), "exact"),
        (("Mars", "Pluto"), (), "exact"),
        (("Foo", "Neptune"), (), "exact"),
    ],
    "P150": [
        ((7, 34, 12), 34, "exact"),
        ((15, 8, 5), 5, "exact"),
        ((2, 1, 2), 1, "exact"),
        ((1, 1, 2), 2, "exact"),
        ((0, 3, 4), 4, "exact"),
        ((13, 100, 200), 100, "exact"),
        ((25, 1, 2), 2, "exact"),
        ((97, 1000, 2000), 1000, "exact"),
    ],
}

_HARNESS = r'''
import ast
import json
import math
import sys


def values_match(actual, expected, mode):
    if mode == "float_close":
        if isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
            if isinstance(actual, complex) or isinstance(expected, complex):
                return actual == expected
            return math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9)
        if isinstance(actual, (list, tuple)) and isinstance(expected, (list, tuple)):
            return len(actual) == len(expected) and all(
                values_match(a, b, mode) for a, b in zip(actual, expected)
            )
        return actual == expected
    return actual == expected


payload = json.load(sys.stdin)
namespace = {"__name__": "__submission__", "__file__": "<submission>"}
try:
    exec(compile(payload["code"], "<submission>", "exec"), namespace, namespace)
    results = []
    for case in payload["cases"]:
        arguments = ast.literal_eval(case["args"])
        expected = ast.literal_eval(case["expected"])
        function = namespace.get(payload["function"])
        if not callable(function):
            raise TypeError("missing callable function")
        actual = function(*arguments)
        results.append(values_match(actual, expected, case["compare"]))
    print(json.dumps({"ok": all(results), "results": results}))
except BaseException:
    print(json.dumps({"ok": False, "results": []}))
'''


def _set_limits() -> None:
    limits = [
        (resource.RLIMIT_CPU, (8, 9)),
        (resource.RLIMIT_AS, (768 * 1024 * 1024, 768 * 1024 * 1024)),
        (resource.RLIMIT_NPROC, (64, 64)),
        (resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024)),
        (resource.RLIMIT_CORE, (0, 0)),
    ]
    for resource_id, (soft, hard) in limits:
        try:
            current_hard = resource.getrlimit(resource_id)[1]
            if current_hard != resource.RLIM_INFINITY:
                hard = min(hard, current_hard)
                soft = min(soft, hard)
            resource.setrlimit(resource_id, (soft, hard))
        except (OSError, ValueError):
            pass


def _values_match(actual: Any, expected: Any, mode: str) -> bool:
    try:
        if mode == "float_close":
            if isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
                return math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9)
            if isinstance(actual, (list, tuple)) and isinstance(expected, (list, tuple)):
                return len(actual) == len(expected) and all(
                    _values_match(a, b, mode)
                    for a, b in zip(actual, expected)
                )
            return actual == expected
        return actual == expected
    except Exception:
        return False


def _run_submission(task_id: str, code: str) -> bool:
    cases = TESTS[task_id]
    payload = {
        "function": {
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
        }[task_id],
        "code": code,
        "cases": [
            {
                "args": repr(arguments),
                "expected": repr(expected),
                "compare": comparison,
            }
            for arguments, expected, comparison in cases
        ],
    }

    process = subprocess.Popen(
        [sys.executable, "-I", "-c", _HARNESS],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        start_new_session=True,
        preexec_fn=_set_limits,
    )
    try:
        stdout, _ = process.communicate(json.dumps(payload), timeout=TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            try:
                process.kill()
            except ProcessLookupError:
                pass
        try:
            process.communicate(timeout=1.0)
        except Exception:
            pass
        return False
    except Exception:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except Exception:
            try:
                process.kill()
            except Exception:
                pass
        return False

    if process.returncode != 0:
        return False
    try:
        outcome = json.loads(stdout)
        return outcome.get("ok") is True
    except (json.JSONDecodeError, TypeError, AttributeError, ValueError):
        return False


def verify(task_id: str, code: str) -> str:
    """Return `"PASS"` when every hidden test for `task_id` passes."""
    try:
        if task_id not in TASK_IDS or task_id not in TESTS or not isinstance(code, str):
            return "FAIL"
        return "PASS" if _run_submission(task_id, code) else "FAIL"
    except Exception:
        return "FAIL"


if __name__ == "__main__":
    print(verify(sys.argv[1], sys.stdin.read()))
