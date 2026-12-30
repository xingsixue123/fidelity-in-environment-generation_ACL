"""Hidden function-level grader for the tasks described by the supplied README."""

from __future__ import annotations

import base64
import os
import signal
import subprocess
import sys
import tempfile


CPU_LIMIT_SECONDS = 8
MEMORY_LIMIT_BYTES = 512 * 1024 * 1024
FILE_SIZE_LIMIT_BYTES = 1024 * 1024
RESULT_TIMEOUT_SECONDS = 12

_BOOL_TASKS = {"P043", "P075", "P077", "P095", "P132"}

_CASES: dict[str, list[tuple[tuple[object, ...], object]]] = {
    "P015": [
        ((0,), "0"),
        ((1,), "0 1"),
        ((5,), "0 1 2 3 4 5"),
        ((20,), " ".join(str(i) for i in range(21))),
    ],
    "P019": [
        (("three one five",), "one three five"),
        (("nine",), "nine"),
        (("zero zero",), "zero zero"),
    ],
    "P028": [
        (([],), ""),
        ((["a", "b", "c"],), "abc"),
        ((["", "x", "", "abc"],), "xabc"),
    ],
    "P035": [
        (([1, 2, 3],), 3),
        (([5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],), 123),
        (([-7],), -7),
        (([4, 4, -1],), 4),
    ],
    "P043": [
        (([],), False),
        (([1],), False),
        (([0],), False),
        (([0, 0],), True),
        (([1, -1],), True),
        (([1, 3, -2, 1],), False),
        (([1, 2, 3],), False),
        (([2, 4, -5, 3, 5, 7],), True),
        (([-1, -1, 1],), True),
    ],
    "P047": [
        (([3, 1, 2, 4, 5],), 3),
        (([1, 2, 3, 4],), 2.5),
        (([-10, 4, 6, 1000, 10, 20],), 8.0),
        (([-5, -1, -3],), -3),
    ],
    "P053": [
        ((2, 3), 5),
        ((5, 7), 12),
        ((-5, 7), 2),
        ((0, 0), 0),
        ((123456789, 987654321), 1111111110),
    ],
    "P055": [
        ((1,), 1),
        ((2,), 1),
        ((3,), 2),
        ((10,), 55),
        ((30,), 832040),
        ((90,), 2880067194370816120),
    ],
    "P064": [
        (("abcde",), 2),
        (("ACEDY",), 3),
        (("y",), 1),
        (("Y",), 1),
        (("yy",), 1),
        (("byte",), 1),
        (("rhythm",), 0),
    ],
    "P075": [
        ((30,), True),
        ((8,), True),
        ((12,), True),
        ((18,), True),
        ((20,), True),
        ((27,), True),
        ((75,), True),
        ((1,), False),
        ((2,), False),
        ((4,), False),
        ((6,), False),
        ((9,), False),
        ((24,), False),
        ((64,), False),
        ((81,), False),
        ((97,), False),
        ((100,), False),
    ],
    "P077": [
        ((0,), True),
        ((1,), True),
        ((-1,), True),
        ((2,), False),
        ((-2,), False),
        ((8,), True),
        ((-8,), True),
        ((9,), False),
        ((64,), True),
        ((-64,), True),
        ((125,), True),
        ((126,), False),
        ((1000000,), True),
        ((1000001,), False),
    ],
    "P095": [
        (({"a": "apple", "b": "banana"},), True),
        (({"STATE": "NC", "ZIP": "12345"},), True),
        (({},), False),
        (({"a": "apple", "A": "banana", "B": "banana"},), False),
        (({"a": "apple", 8: "banana"},), False),
        (({"Name": "John", "Age": "36", "City": "Houston"},), False),
        (({"a": "1", "B": "2"},), False),
        (({"a1": "x", "b2": "y"},), True),
    ],
    "P107": [
        ((1,), (0, 1)),
        ((3,), (1, 2)),
        ((10,), (4, 5)),
        ((12,), (4, 6)),
        ((999,), (48, 60)),
    ],
    "P111": [
        (("a b c",), {"a": 1, "b": 1, "c": 1}),
        (("a b b a",), {"a": 2, "b": 2}),
        (("a b c a b",), {"a": 2, "b": 2}),
        (("b b b b a",), {"b": 4}),
        (("",), {}),
        (("a b c a b d d d e",), {"d": 3}),
        (("a  b",), {"a": 1, "b": 1}),
    ],
    "P116": [
        (([5, 4],), [4, 5]),
        (([1, 5, 2, 3, 4],), [1, 2, 4, 3, 5]),
        (([0, 1, 2, 3, 4, 5, 6, 7, 8],), [0, 1, 2, 4, 8, 3, 5, 6, 7]),
        (([3, 3, 5],), [3, 3, 5]),
    ],
    "P121": [
        (([5, 8, 7, 1],), 12),
        (([3, 3, 3, 3, 3],), 9),
        (([30, 13, 24, 321],), 0),
        (([-1, -2, -3, -4],), -4),
        (([0, 1, 0, 3],), 0),
    ],
    "P125": [
        (("Hello world!",), ["Hello", "world!"]),
        (("Hello,world!",), ["Hello", "world!"]),
        (("abcdef",), 3),
        (("a,c,e",), ["a", "c", "e"]),
        (("",), 0),
        (("one two,three four",), ["one", "two,three", "four"]),
        (("z y x",), ["z", "y", "x"]),
        (("Abc",), 1),
    ],
    "P131": [
        ((1,), 1),
        ((4,), 0),
        ((235,), 15),
        ((2468,), 0),
        ((1000,), 1),
        ((1234567890,), 945),
    ],
    "P132": [
        (("",), False),
        (("[]",), False),
        (("[[]]",), True),
        (("[][]",), False),
        (("[[][]]",), True),
        (("[[]][[",), True),
        (("[]]]]]]][[[[[]",), False),
        (("[[][[]]]",), True),
        (("[[[]]",), True),
        (("[[[]",), False),
    ],
    "P160": [
        ((["+"], [2, 3]), 5),
        ((["-"], [2, 3]), -1),
        ((["*"], [2, 3]), 6),
        ((["//"], [7, 2]), 3),
        ((["**"], [2, 3]), 8),
        ((["+", "*", "-"], [2, 3, 4, 5]), 15),
        ((["**", "*", "+", "-", "//"], [2, 3, 4, 10, 7, 2]), 17),
        ((["+", "//", "*"], [10, 3, 2, 5]), 30),
        ((["**", "**"], [2, 2, 3]), 64),
        ((["+", "-", "*", "//", "**"], [5, 2, 3, 4, 2, 3]), 512),
        ((["**", "+", "*", "-", "//"], [2, 3, 4, 10, 2, 6]), 19),
        ((["+", "**", "*", "-", "//"], [2, 3, 2, 10, 2, 5]), 49),
    ],
}

_FUNCTION_NAMES = {
    "P015": "string_sequence",
    "P019": "sort_numbers",
    "P028": "concatenate",
    "P035": "max_element",
    "P043": "pairs_sum_to_zero",
    "P047": "median",
    "P053": "add",
    "P055": "fib",
    "P064": "vowels_count",
    "P075": "is_multiply_prime",
    "P077": "iscube",
    "P095": "check_dict_case",
    "P107": "even_odd_palindrome",
    "P111": "histogram",
    "P116": "sort_array",
    "P121": "solution",
    "P125": "split_words",
    "P131": "digits",
    "P132": "is_nested",
    "P160": "do_algebra",
}

_RUNNER_TEMPLATE = r'''
import base64
import os
import resource
import sys

RESULT_PATH = {result_path!r}
FUNCTION_NAME = {function_name!r}
REQUIRE_BOOL = {require_bool!r}
TESTS = {tests!r}


def report(ok):
    with open(RESULT_PATH, "w", encoding="ascii") as result_file:
        result_file.write("PASS" if ok else "FAIL")
    os._exit(0)


for resource_name, limit in (
    (resource.RLIMIT_CPU, {cpu_limit!r}),
    (resource.RLIMIT_AS, {memory_limit!r}),
    (resource.RLIMIT_FSIZE, {file_size_limit!r}),
):
    try:
        resource.setrlimit(resource_name, (limit, limit))
    except (OSError, ValueError):
        pass

try:
    sys.setrecursionlimit(10000)
    submission_source = base64.b64decode({submission_b64!r}).decode("utf-8")
    namespace = {{"__name__": "__submission__", "__file__": "<submission>"}}
    try:
        exec(compile(submission_source, "<submission>", "exec"), namespace)
    except BaseException as exception:
        with open("/tmp/verifier-debug.log", "a", encoding="utf-8") as debug_file:
            debug_file.write(repr(exception) + "\n")
        report(False)

    function = namespace.get(FUNCTION_NAME)
    if not callable(function):
        report(False)

    for arguments, expected in TESTS:
        try:
            actual = function(*arguments)
        except BaseException as exception:
            with open("/tmp/verifier-debug.log", "a", encoding="utf-8") as debug_file:
                debug_file.write("call " + repr(exception) + "\n")
            report(False)

        if REQUIRE_BOOL and not isinstance(actual, bool):
            report(False)
        try:
            matches = bool(actual == expected)
        except BaseException as exception:
            with open("/tmp/verifier-debug.log", "a", encoding="utf-8") as debug_file:
                debug_file.write("compare " + repr(exception) + "\n")
            report(False)
        if not matches:
            report(False)

    report(True)
except BaseException:
    report(False)
'''


def _debug_runner(function_name: str, code: str, require_bool: bool) -> str:
    return _RUNNER_TEMPLATE.format(
        result_path="/tmp/verifier-result-debug",
        function_name=function_name,
        require_bool=require_bool,
        tests=_CASES[function_name],
        cpu_limit=CPU_LIMIT_SECONDS,
        memory_limit=MEMORY_LIMIT_BYTES,
        file_size_limit=FILE_SIZE_LIMIT_BYTES,
        submission_b64=base64.b64encode(code.encode("utf-8")).decode("ascii"),
    )


def _build_runner(function_name: str, code: str, require_bool: bool, result_path: str) -> str:
    submission_b64 = base64.b64encode(code.encode("utf-8")).decode("ascii")
    return _RUNNER_TEMPLATE.format(
        result_path=result_path,
        function_name=_FUNCTION_NAMES[function_name],
        require_bool=require_bool,
        tests=_CASES[function_name],
        cpu_limit=CPU_LIMIT_SECONDS,
        memory_limit=MEMORY_LIMIT_BYTES,
        file_size_limit=FILE_SIZE_LIMIT_BYTES,
        submission_b64=submission_b64,
    )


def _run_submission(function_name: str, code: str, require_bool: bool) -> bool:
    result_fd, result_path = tempfile.mkstemp(prefix="verifier-result-", suffix=".txt")
    os.close(result_fd)
    try:
        runner = _build_runner(function_name, code, require_bool, result_path)
        process = subprocess.Popen(
            [sys.executable, "-I", "-B", "-"],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            process.communicate(runner.encode("utf-8"), timeout=RESULT_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            process.communicate()
            return False

        try:
            with open(result_path, "rb") as result_file:
                return result_file.read(4) == b"PASS"
        except OSError:
            return False
    except Exception:
        return False
    finally:
        try:
            os.unlink(result_path)
        except OSError:
            pass


def verify(task_id: str, code: str) -> str:
    """Return "PASS" only when `code` implements `task_id` on the grader tests."""
    try:
        cases = _CASES.get(task_id)
        if cases is None or not isinstance(code, str):
            return "FAIL"
        return "PASS" if _run_submission(task_id, code, task_id in _BOOL_TASKS) else "FAIL"
    except Exception:
        return "FAIL"
