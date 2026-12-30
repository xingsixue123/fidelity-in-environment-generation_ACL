"""Hidden grader for the function-level tasks in spec_k3_2.

The submitted source is only ever compiled and executed in a short-lived child
process.  The parent process contains the reference cases and never executes
untrusted code.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile


def _seq_expected(n: int) -> str:
    return " ".join(str(i) for i in range(n + 1))


def _fib_expected(n: int) -> int:
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


_OUTER_TIMEOUT = 20.0


_TESTS = {
    "P015": (
        "string_sequence",
        [
            ((0,), "0"),
            ((1,), "0 1"),
            ((3,), "0 1 2 3"),
            ((5,), "0 1 2 3 4 5"),
            ((10,), _seq_expected(10)),
            ((50,), _seq_expected(50)),
        ],
    ),
    "P019": (
        "sort_numbers",
        [
            (("three one five",), "one three five"),
            (
                ("nine eight seven six five four three two one zero",),
                "zero one two three four five six seven eight nine",
            ),
            (("two two three three four five six",), "two two three three four five six"),
            (("one one zero nine zero",), "zero zero one one nine"),
            (("zero",), "zero"),
            (("four nine one zero seven three two eight six five",), "zero one two three four five six seven eight nine"),
            (("",), ""),
        ],
    ),
    "P028": (
        "concatenate",
        [
            (([],), ""),
            ((["a", "b", "c"],), "abc"),
            ((["hello"],), "hello"),
            ((["", "x", ""],), "x"),
            ((["ab", "cd", "ef"],), "abcdef"),
        ],
    ),
    "P035": (
        "max_element",
        [
            (([1, 2, 3],), 3),
            (([5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],), 123),
            (([-1, -2, -3, -4, -5],), -1),
            (([7, 7, 7],), 7),
            (([0],), 0),
            (
                ([1, 3, 3, 5, 6, 6, 6, 8, 8, 9, 9, 9, 9, 10, 10, 10, 12, 12, 13, 13, 13, 13, 13, 14, 14, 15, 15, 15, 17, 17, 18, 19, 20],),
                20,
            ),
            (([1.5, -2.5, 0.0],), 1.5),
        ],
    ),
    "P043": (
        "pairs_sum_to_zero",
        [
            (([],), False),
            (("",), False),
            (([0],), False),
            (([1],), False),
            (([1, 3, 5, 0],), False),
            (([1, 3, -2, 1],), False),
            (([1, 2, 3, 7],), False),
            (([2, 4, -5, 3, 5, 7],), True),
            (([0, 0],), True),
            (([1, -1],), True),
            (([1, 1, -1],), True),
            (([-2, 2, -2, 2],), True),
            (([3, -3],), True),
        ],
    ),
    "P047": (
        "median",
        [
            (([3, 1, 2, 4, 5],), 3),
            (([-10, 4, 6, 1000, 10, 20],), 8.0),
            (([1],), 1),
            (([1, 2],), 1.5),
            (([2, 2],), 2.0),
            (([1, 2, 3, 4],), 2.5),
            (([-5, -1, -3],), -3),
            (([0, 0, 0],), 0),
            (([1.5, 2.5],), 2.0),
        ],
    ),
    "P053": (
        "add",
        [
            ((2, 3), 5),
            ((5, 7), 12),
            ((0, 1), 1),
            ((-2, 5), 3),
            ((-5, -7), -12),
            ((0, 0), 0),
            ((10**30, 10**30), 2 * 10**30),
        ],
    ),
    "P055": (
        "fib",
        [
            ((0,), _fib_expected(0)),
            ((1,), _fib_expected(1)),
            ((2,), _fib_expected(2)),
            ((3,), _fib_expected(3)),
            ((10,), _fib_expected(10)),
            ((20,), _fib_expected(20)),
            ((30,), _fib_expected(30)),
            ((63,), _fib_expected(63)),
            ((100,), _fib_expected(100)),
        ],
    ),
    "P064": (
        "vowels_count",
        [
            (("abcde",), 2),
            (("ACEDY",), 3),
            (("",), 0),
            (("why",), 1),
            (("y",), 1),
            (("Y",), 1),
            (("yellow",), 2),
            (("sky",), 1),
            (("aeiou",), 5),
            (("AEIOUY",), 6),
            (("rhythm",), 0),
            (("Python",), 1),
            (("bY",), 1),
        ],
    ),
    "P075": (
        "is_multiply_prime",
        [
            ((30,), True),
            ((2,), False),
            ((8,), True),
            ((10,), False),
            ((12,), True),
            ((27,), True),
            ((42,), True),
            ((98,), True),
            ((-98,), False),
            ((0,), False),
            ((1,), False),
            ((99,), True),
            ((97,), False),
            ((64,), False),
            ((72,), False),
            ((75,), True),
            ((92,), True),
        ],
    ),
    "P077": (
        "iscube",
        [
            ((0,), True),
            ((1,), True),
            ((-1,), True),
            ((64,), True),
            ((-64,), True),
            ((8,), True),
            ((27,), True),
            ((-1000,), True),
            ((2,), False),
            ((-2,), False),
            ((180,), False),
            ((987654321,), False),
            ((99999999999999999999999999,), False),
            ((10**90,), True),
            ((10**90 + 1,), False),
        ],
    ),
    "P095": (
        "check_dict_case",
        [
            (({},), False),
            (({"a": "apple", "b": "banana"},), True),
            (({"a": "apple", "A": "banana", "B": "banana"},), False),
            (({"a": "apple", 8: "banana"},), False),
            (({"Name": "John", "Age": "36", "City": "Houston"},), False),
            (({"STATE": "NC", "ZIP": "12345"},), True),
            (({"p": "pineapple", "5": "banana", "a": "apple"},), False),
            (({"A": 1},), True),
            (({"a": 1},), True),
            (({"a": 1, "b": 2},), True),
            (({"A": 1, "B": 2},), True),
            (({"abc": 1, "def": 2},), True),
            (({"ABC": 1, "DEF": 2},), True),
            (({"a": 1, "B": 2},), False),
            (({1: "x", "A": 2},), False),
        ],
    ),
    "P107": (
        "even_odd_palindrome",
        [
            ((1,), (0, 1)),
            ((2,), (1, 1)),
            ((3,), (1, 2)),
            ((9,), (4, 5)),
            ((10,), (4, 5)),
            ((11,), (4, 6)),
            ((12,), (4, 6)),
            ((99,), (8, 10)),
            ((100,), (8, 10)),
            ((101,), (8, 11)),
            ((123,), (8, 13)),
            ((999,), (48, 60)),
            ((1000,), (48, 60)),
        ],
    ),
    "P111": (
        "histogram",
        [
            (("",), {}),
            (("a b c",), {"a": 1, "b": 1, "c": 1}),
            (("a b b a",), {"a": 2, "b": 2}),
            (("a b c a b",), {"a": 2, "b": 2}),
            (("b b b b a",), {"b": 4}),
            (("c c a c b b",), {"c": 3}),
            (("a a b b c c",), {"a": 2, "b": 2, "c": 2}),
            (("m",), {"m": 1}),
        ],
    ),
    "P116": (
        "sort_array",
        [
            (([1, 5, 2, 3, 4],), [1, 2, 4, 3, 5]),
            (([1, 0, 2, 3, 4],), [0, 1, 2, 4, 3]),
            (([-2, -3, -4, -5, -6],), [-4, -2, -6, -5, -3]),
            (([5, -1, 2, -3, 0],), [0, -1, 2, -3, 5]),
            (([],), []),
            (([7, 7, 8, 8],), [8, 8, 7, 7]),
            (([15, 7, 3, 1],), [1, 3, 7, 15]),
            (([10, 3],), [3, 10]),
        ],
    ),
    "P121": (
        "solution",
        [
            (([5, 8, 7, 1],), 12),
            (([3, 3, 3, 3, 3],), 9),
            (([30, 13, 24, 321],), 0),
            (([1],), 1),
            (([2],), 0),
            (([1, 2, 3],), 4),
            (([-7, 100, 9],), 2),
            (([2, -3, 4, -5],), 0),
            (([0, -1, 0, -1, 5],), 5),
        ],
    ),
    "P125": (
        "split_words",
        [
            (("Hello world!",), ["Hello", "world!"]),
            (("Hello,world!",), ["Hello", "world!"]),
            (("abcdef",), 3),
            (("Hello ,Helaabc123lo? rld  !",), ["Hello", ",Helaabc123lo?", "rld", "!"]),
            (("a,b,c",), ["a", "b", "c"]),
            (("a,,b",), ["a", "", "b"]),
            (("",), 0),
            (("abc",), 1),
            (("ace",), 0),
            (("bdf",), 3),
            (("ABCDEF",), 0),
            (("Hello",), 2),
            (("Hello, world",), ["Hello,", "world"]),
        ],
    ),
    "P131": (
        "digits",
        [
            ((1,), 1),
            ((4,), 0),
            ((235,), 15),
            ((2468,), 0),
            ((1357,), 105),
            ((101,), 1),
            ((909,), 81),
            ((999,), 729),
            ((10,), 1),
            ((20,), 0),
            ((111,), 1),
            ((777,), 343),
            ((123456789,), 945),
        ],
    ),
    "P132": (
        "is_nested",
        [
            (("[[]]",), True),
            (("[]]]]]]][[[[[]",), False),
            (("[][]",), False),
            (("[]",), False),
            (("[[][]]",), True),
            (("[[]][[",), True),
            (("[][][]",), False),
            (("[[[]]]",), True),
            (("[[[]]",), True),
            (("[[[[]",), False),
            (("[][[]",), False),
            (("][[]]",), True),
            (("]][[]]",), True),
            (("[[[][]]]",), True),
            (("]",), False),
            (("[",), False),
            (("",), False),
            (("[[",), False),
            (("]]",), False),
            (("[[]",), False),
        ],
    ),
    "P160": (
        "do_algebra",
        [
            ((['+', '*', '-'], [2, 3, 4, 5]), 9),
            ((['**', '*', '+'], [2, 3, 4, 5]), 37),
            ((['**', '**'], [2, 3, 2]), 512),
            ((['//', '+'], [10, 2, 3]), 8),
            ((['*', '-'], [2, 3, 4]), 2),
            ((['-', '//'], [10, 2, 3]), 10),
            ((['//', '**'], [8, 2, 3]), 1),
            ((['+', '-', '*', '//'], [8, 4, 2, 5, 3]), 9),
            ((['+', '*'], [1, 2, 3]), 7),
            ((['-', '-'], [10, 3, 2]), 5),
            ((['//', '//'], [100, 5, 3]), 6),
            ((['*', '*'], [2, 3, 4]), 24),
            ((['+', '**'], [2, 3, 2]), 11),
            ((['**', '+'], [2, 3, 4]), 12),
            ((['//', '+'], [0, 5, 3]), 3),
            ((['+', '//'], [5, 8, 3]), 7),
        ],
    ),
}


_RUNNER = r'''
import ast
import builtins
import os
import signal
import sys


class _CallTimeout(BaseException):
    pass


def _on_alarm(signum, frame):
    raise _CallTimeout()


signal.signal(signal.SIGALRM, _on_alarm)

payload_path, code_path, result_path = sys.argv[1:4]

try:
    with open(payload_path, "r", encoding="utf-8") as f:
        function_name, calls = ast.literal_eval(f.read())
except BaseException:
    os._exit(2)


def _fail():
    os._exit(1)


try:
    with open(code_path, "rb") as f:
        source = f.read()
    namespace = {
        "__name__": "__submission__",
        "__file__": code_path,
        "__builtins__": builtins,
    }
    signal.setitimer(signal.ITIMER_REAL, 4.0)
    exec(compile(source, code_path, "exec"), namespace)
    signal.setitimer(signal.ITIMER_REAL, 0.0)
except BaseException:
    signal.setitimer(signal.ITIMER_REAL, 0.0)
    _fail()

function = namespace.get(function_name)
if not callable(function):
    _fail()

for args, expected in calls:
    try:
        signal.setitimer(signal.ITIMER_REAL, 4.0)
        result = function(*args)
        equal = bool(result == expected)
        signal.setitimer(signal.ITIMER_REAL, 0.0)
    except BaseException:
        signal.setitimer(signal.ITIMER_REAL, 0.0)
        _fail()
    if not equal:
        _fail()

try:
    with open(result_path, "w", encoding="ascii") as f:
        f.write("PASS")
except BaseException:
    _fail()

os._exit(0)
'''


def verify(task_id: str, code: str) -> str:
    """Return ``PASS`` exactly when *code* passes the task's reference cases."""
    try:
        if not isinstance(task_id, str) or task_id not in _TESTS:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"

        function_name, calls = _TESTS[task_id]
        payload = repr((function_name, calls))

        with tempfile.TemporaryDirectory(prefix="grader_") as temp_dir:
            code_path = os.path.join(temp_dir, "submission.py")
            payload_path = os.path.join(temp_dir, "payload.txt")
            result_path = os.path.join(temp_dir, "result.txt")

            with open(code_path, "w", encoding="utf-8", newline="") as f:
                f.write(code)
            with open(payload_path, "w", encoding="utf-8", newline="") as f:
                f.write(payload)

            env = os.environ.copy()
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            env["PYTHONHASHSEED"] = "0"

            process = subprocess.Popen(
                [sys.executable, "-B", "-c", _RUNNER, payload_path, code_path, result_path],
                cwd=temp_dir,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=env,
                start_new_session=True,
            )

            timed_out = False
            try:
                process.wait(timeout=_OUTER_TIMEOUT)
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except OSError:
                    pass
                try:
                    process.kill()
                except OSError:
                    pass
                try:
                    process.wait(timeout=2.0)
                except Exception:
                    pass

            if timed_out or process.returncode != 0:
                return "FAIL"

            try:
                with open(result_path, "r", encoding="ascii") as f:
                    marker = f.read()
            except OSError:
                return "FAIL"
            return "PASS" if marker == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"
