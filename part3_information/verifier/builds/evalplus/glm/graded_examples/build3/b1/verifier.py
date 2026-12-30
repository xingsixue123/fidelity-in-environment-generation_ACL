from __future__ import annotations

import ast
import json
import math
import os
import secrets
import select
import signal
import subprocess
import sys
import tempfile
import time
from typing import Any


CASE_TIMEOUT_SECONDS = 1.5
RESULT_TIMEOUT_SECONDS = CASE_TIMEOUT_SECONDS + 0.5


def _fibfib(n: int) -> int:
    values = [0, 0, 1]
    if n < len(values):
        return values[n]
    for _ in range(3, n + 1):
        values[0], values[1], values[2] = values[1], values[2], sum(values)
    return values[2]


def _collatz_odds(n: int) -> list[int]:
    result: list[int] = []
    while True:
        if n % 2:
            result.append(n)
        if n == 1:
            return sorted(result)
        n = n // 2 if n % 2 == 0 else 3 * n + 1


def _closest_integer(value: str) -> int:
    number = float(value)
    magnitude = abs(number)
    integer_part = math.floor(magnitude)
    rounded_up = int(integer_part + (magnitude - integer_part >= 0.5))
    return rounded_up if number >= 0 else -rounded_up


def _is_simple_power(x: int, n: int) -> bool:
    if x == 1:
        return True
    if n == 0:
        return x == 0
    if n == 1:
        return False
    if n == -1:
        return x == -1
    if x < 0 and n > 0:
        return False

    power = 1
    while abs(power) < abs(x):
        power *= n
    return power == x


def _below_threshold(values: list[Any], threshold: float) -> bool:
    return all(value < threshold for value in values)


def _paren_depths(text: str) -> list[int]:
    result: list[int] = []
    for group in text.split():
        depth = 0
        maximum = 0
        for character in group:
            if character == "(":
                depth += 1
                maximum = max(maximum, depth)
            elif character == ")":
                depth -= 1
        result.append(maximum)
    return result


def _has_close_elements(values: list[float], threshold: float) -> bool:
    return any(
        abs(values[left] - values[right]) < threshold
        for left in range(len(values))
        for right in range(left + 1, len(values))
    )


def _rolling_max(values: list[int]) -> list[int]:
    result: list[int] = []
    current: int | None = None
    for value in values:
        if current is None or value > current:
            current = value
        result.append(current)
    return result


def _valid_date(value: str) -> bool:
    if len(value) != 10 or value[2] != "-" or value[5] != "-":
        return False
    month_text, day_text, year_text = value.split("-")
    if not (
        len(month_text) == 2
        and len(day_text) == 2
        and len(year_text) == 4
        and month_text.isdigit()
        and day_text.isdigit()
        and year_text.isdigit()
    ):
        return False
    month, day = int(month_text), int(day_text)
    if not 1 <= month <= 12 or day < 1:
        return False
    limits = {
        1: 31,
        2: 29,
        3: 31,
        4: 30,
        5: 31,
        6: 30,
        7: 31,
        8: 31,
        9: 30,
        10: 31,
        11: 30,
        12: 31,
    }
    return day <= limits[month]


def _choose_even(x: int, y: int) -> int:
    if x > y:
        return -1
    return y if y % 2 == 0 else (y - 1 if y - 1 >= x else -1)


def _is_prime(value: int) -> bool:
    if value < 2:
        return False
    if value % 2 == 0:
        return value == 2
    divisor = 3
    while divisor * divisor <= value:
        if value % divisor == 0:
            return False
        divisor += 2
    return True


def _prod_signs(values: list[int]) -> int | None:
    if not values:
        return None
    sign = 1
    magnitude_sum = 0
    for value in values:
        if value == 0:
            sign = 0
        elif value < 0:
            sign = -sign
        magnitude_sum += abs(value)
    return sign * magnitude_sum


def _can_arrange(values: list[int]) -> int:
    for index in range(len(values) - 1, 0, -1):
        if values[index] < values[index - 1]:
            return index
    return -1


def _is_sorted(values: list[int]) -> bool:
    if any(values[index] > values[index + 1] for index in range(len(values) - 1)):
        return False
    return all(values.count(value) <= 2 for value in set(values))


def _reverse_delete(s: str, c: str) -> tuple[str, bool]:
    for character in c:
        s = s.replace(character, "")
    return s, s == s[::-1]


POLY_COEFFICIENTS = (
    [1, 2],
    [-6, 11, -6, 1],
    [10, -7, -4, 1],
    [-24, 10, 27, -11, -3, 1],
    [-7560, 7842, 1589, -2171, 230, 88, -19, 1],
)


TASKS: dict[str, dict[str, Any]] = {
    "P000": {
        "function": "has_close_elements",
        "cases": [
            {"args": ([1.0, 2.0, 3.0], 0.5), "expected": False},
            {"args": ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3), "expected": True},
            {"args": ([1.0, 2.0, 3.0, 4.0, 5.0], 1.0), "expected": False},
            {"args": ([1.0, 2.0, 5.9, 4.0, 5.0], 0.95), "expected": True},
            {"args": ([1.0, 1.0], 0.0), "expected": False},
            {"args": ([], 0.5), "expected": False},
            {"args": ([7.0], 0.1), "expected": False},
            {"args": ([0.0, 0.29, 10.0], 0.3), "expected": True},
        ],
    },
    "P002": {
        "function": "truncate_number",
        "cases": [
            {"args": (3.5,), "expected": 0.5},
            {"args": (1e-323,), "expected": 1e-323},
            {"args": (0.1,), "expected": 0.1},
            {"args": (123.0000001,), "expected": 1e-07},
            {"args": (1e16,), "expected": 0.0},
            {"args": (1.9999999999999998,), "expected": 0.9999999999999998},
        ],
    },
    "P006": {
        "function": "parse_nested_parens",
        "cases": [
            {"args": ("",), "expected": []},
            {"args": ("(()()) ((())) () ((())()())",), "expected": [2, 3, 1, 3]},
            {"args": ("  ((()))  (()())  ",), "expected": [3, 2]},
            {"args": ("() ()",), "expected": [1, 1]},
            {"args": ("(((())))",), "expected": [4]},
            {"args": ("(()) ()",), "expected": [2, 1]},
        ],
    },
    "P009": {
        "function": "rolling_max",
        "cases": [
            {"args": ([],), "expected": []},
            {"args": ([1, 2, 3, 2, 3, 4, 2],), "expected": [1, 2, 3, 3, 3, 4, 4]},
            {
                "args": ([-1, -2, -3, -4, -5, -4, -3, -2, -1],),
                "expected": [-1, -1, -1, -1, -1, -1, -1, -1, -1],
            },
            {"args": ([5, 4, 3],), "expected": [5, 5, 5]},
            {"args": ([0, -1, 0],), "expected": [0, 0, 0]},
        ],
    },
    "P022": {
        "function": "filter_integers",
        "cases": [
            {"args": (["a", 3.14, 5],), "expected": [5]},
            {"args": ([1, 2, 3, "abc", {}, []],), "expected": [1, 2, 3]},
            {
                "args": ([True, False, None, 0, -10, "test", [], {}, 3.14],),
                "expected": [0, -10],
            },
            {"args": ([],), "expected": []},
            {"args": ([2, True, 3.0, False, 4],), "expected": [2, 4]},
        ],
    },
    "P023": {
        "function": "strlen",
        "cases": [
            {"args": ("",), "expected": 0},
            {"args": ("abc",), "expected": 3},
            {"args": ("héllo",), "expected": 5},
            {"args": (" " * 10,), "expected": 10},
            {"args": ("a" * 10000,), "expected": 10000},
        ],
    },
    "P032": {
        "function": "find_zero",
        "cases": [{"args": (coefficients,), "coefficients": coefficients} for coefficients in POLY_COEFFICIENTS],
    },
    "P039": {
        "function": "prime_fib",
        "cases": [
            {
                "args": (n,),
                "expected": value,
            }
            for n, value in [
                (1, 2),
                (2, 3),
                (3, 5),
                (4, 13),
                (5, 89),
                (6, 233),
                (7, 1597),
                (8, 28657),
                (9, 514229),
                (10, 433494437),
                (11, 2971215073),
                (12, 99194853094755497),
            ]
        ],
    },
    "P052": {
        "function": "below_threshold",
        "cases": [
            {"args": ([], 5), "expected": True},
            {"args": ([1, 2, 4, 10], 100), "expected": True},
            {"args": ([1, 20, 4, 10], 5), "expected": False},
            {"args": ([1, 4.999], 5), "expected": True},
            {"args": ([5], 5), "expected": False},
            {"args": ([-3, -1], 0), "expected": True},
        ],
    },
    "P063": {
        "function": "fibfib",
        "cases": [
            {"args": (0,), "expected": 0},
            {"args": (1,), "expected": 0},
            {"args": (2,), "expected": 1},
            {"args": (5,), "expected": 4},
            {"args": (8,), "expected": 24},
            {"args": (57,), "expected": _fibfib(57)},
            {"args": (100,), "expected": _fibfib(100)},
        ],
    },
    "P076": {
        "function": "is_simple_power",
        "cases": [
            {"args": (1, 4), "expected": True},
            {"args": (2, 2), "expected": True},
            {"args": (8, 2), "expected": True},
            {"args": (3, 2), "expected": False},
            {"args": (3, 1), "expected": False},
            {"args": (5, 3), "expected": False},
            {"args": (-2, -2), "expected": True},
            {"args": (-8, -2), "expected": True},
            {"args": (4, -2), "expected": True},
            {"args": (0, 2), "expected": True},
            {"args": (27, 3), "expected": True},
            {"args": (81, 3), "expected": False},
        ],
    },
    "P099": {
        "function": "closest_integer",
        "cases": [
            {"args": ("10",), "expected": 10},
            {"args": ("15.3",), "expected": 15},
            {"args": ("-14.5",), "expected": -15},
            {"args": ("14.5",), "expected": 15},
            {"args": ("-6.5",), "expected": -7},
            {"args": ("0.4",), "expected": 0},
            {"args": ("-0.4",), "expected": 0},
            {"args": ("0.5",), "expected": 1},
            {"args": ("-0.5",), "expected": -1},
            {"args": ("1e-323",), "expected": 0},
            {"args": ("-578000000007654321.12345",), "expected": _closest_integer("-578000000007654321.12345")},
        ],
    },
    "P102": {
        "function": "choose_num",
        "cases": [
            {"args": (12, 15), "expected": 14},
            {"args": (13, 12), "expected": -1},
            {"args": (13, 13), "expected": -1},
            {"args": (12, 12), "expected": 12},
            {"args": (13, 14), "expected": 14},
            {"args": (1, 1), "expected": -1},
            {"args": (1, 2), "expected": 2},
        ],
    },
    "P112": {
        "function": "reverse_delete",
        "cases": [
            {"args": ("abcde", "ae"), "expected": ("bcd", False)},
            {"args": ("abcdef", "b"), "expected": ("acdef", False)},
            {"args": ("abcdedcba", "ab"), "expected": ("cdedc", True)},
            {"args": ("abab", ""), "expected": ("abab", False)},
            {"args": ("racecar", ""), "expected": ("racecar", True)},
            {"args": ("mississippi", "mps"), "expected": ("iiii", True)},
        ],
    },
    "P123": {
        "function": "get_odd_collatz",
        "cases": [
            {"args": (1,), "expected": [1]},
            {"args": (5,), "expected": [1, 5]},
            {"args": (14,), "expected": [1, 5, 7, 11, 13, 17]},
            {"args": (2,), "expected": [1]},
            {"args": (27,), "expected": _collatz_odds(27)},
            {
                "args": (9999999999999999999999999999999999,),
                "expected": _collatz_odds(9999999999999999999999999999999999),
            },
        ],
    },
    "P124": {
        "function": "valid_date",
        "cases": [
            {"args": ("03-11-2000",), "expected": True},
            {"args": ("15-01-2012",), "expected": False},
            {"args": ("04-0-2040",), "expected": False},
            {"args": ("06-04-2020",), "expected": True},
            {"args": ("06/04/2020",), "expected": False},
            {"args": ("",), "expected": False},
            {"args": ("1-04-2022",), "expected": False},
            {"args": ("01-04-2022-32-2000",), "expected": False},
            {"args": ("02-29-2001",), "expected": True},
            {"args": ("04-31-2020",), "expected": False},
            {"args": ("13-01-2020",), "expected": False},
            {"args": ("00-10-2020",), "expected": False},
            {"args": ("01-00-2020",), "expected": False},
            {"args": ("aa-01-2020",), "expected": False},
            {"args": ("01-01-abcd",), "expected": False},
        ],
    },
    "P126": {
        "function": "is_sorted",
        "cases": [
            {"args": ([],), "expected": True},
            {"args": ([5],), "expected": True},
            {"args": ([1, 2, 3, 4, 5],), "expected": True},
            {"args": ([1, 3, 2, 4, 5],), "expected": False},
            {"args": ([1, 2, 2, 3, 3, 4],), "expected": True},
            {"args": ([1, 2, 2, 2, 3, 4],), "expected": False},
            {"args": ([2, 1],), "expected": False},
            {"args": ([1, 1],), "expected": True},
            {"args": ([1, 1, 1],), "expected": False},
        ],
    },
    "P127": {
        "function": "intersection",
        "cases": [
            {"args": ((1, 2), (2, 3)), "expected": "NO"},
            {"args": ((-1, 1), (0, 4)), "expected": "NO"},
            {"args": ((-3, -1), (-4, 5)), "expected": "YES"},
            {"args": ((10, 20), (15, 25)), "expected": "YES"},
            {"args": ((0, 1000000007), (0, 1000000007)), "expected": "YES"},
            {"args": ((0, 1000000000), (0, 1000000000)), "expected": "NO"},
        ],
    },
    "P128": {
        "function": "prod_signs",
        "cases": [
            {"args": ([1, 2, 2, -4],), "expected": -9},
            {"args": ([0, 1],), "expected": 0},
            {"args": ([],), "expected": None},
            {"args": ([1, -2, -3, 4],), "expected": 10},
            {"args": ([-1, -2, -3],), "expected": -6},
            {"args": ([2, 3],), "expected": 5},
        ],
    },
    "P135": {
        "function": "can_arrange",
        "cases": [
            {"args": ([1, 2, 4, 3, 5],), "expected": 3},
            {"args": ([1, 2, 3],), "expected": -1},
            {"args": ([6, 0, 1, 2, 3],), "expected": 1},
            {"args": ([],), "expected": -1},
            {"args": ([1],), "expected": -1},
            {"args": ([5, 4, 3, 2],), "expected": 3},
            {"args": ([1, 2, 3, 4],), "expected": -1},
        ],
    },
}


_RUNNER_TEMPLATE = r'''import json
import os
import traceback

TOKEN = @@TOKEN@@
SOURCE = @@SOURCE@@
TARGET = @@TARGET@@
ARGS = @@ARGS@@
RESULT_FD = @@RESULT_FD@@


def _emit(payload):
    os.write(RESULT_FD, (TOKEN + json.dumps(payload, separators=(",", ":")) + "\n").encode())


try:
    namespace = {"__name__": "__main__", "__file__": __file__}
    exec(compile(SOURCE, "<submission>", "exec"), namespace)
    function = namespace[TARGET]
    value = function(*ARGS)
    _emit({"ok": True, "value": repr(value)})
except BaseException as exc:
    _emit({"ok": False, "error": type(exc).__name__, "message": str(exc)})
'''


def _child_preexec() -> None:
    import resource

    address_space = 1024 * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (address_space, address_space))
    cpu_limit = 3
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_limit, cpu_limit))
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)


def _temporary_directory() -> tempfile.TemporaryDirectory:
    return tempfile.TemporaryDirectory(prefix="hidden-verifier-")


def _kill_process_group(process: subprocess.Popen[bytes]) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        try:
            process.kill()
        except ProcessLookupError:
            pass


def _run_case(task_id: str, code: str, case: dict[str, Any]) -> dict[str, Any] | None:
    read_fd, write_fd = os.pipe()
    os.set_inheritable(write_fd, True)
    token = secrets.token_hex(16)
    process: subprocess.Popen[bytes] | None = None
    directory_handle = _temporary_directory()
    directory = directory_handle.name
    try:
        runner_path = os.path.join(directory, "runner.py")
        with open(runner_path, "w", encoding="utf-8") as runner_file:
                runner_file.write(
                    _RUNNER_TEMPLATE.replace("@@TOKEN@@", repr(token))
                    .replace("@@SOURCE@@", repr(code))
                    .replace("@@TARGET@@", repr(TASKS[task_id]["function"]))
                    .replace("@@ARGS@@", repr(case["args"]))
                    .replace("@@RESULT_FD@@", str(write_fd))
            )

        environment = {
            "PATH": "/usr/bin:/bin",
            "HOME": directory,
            "TMPDIR": directory,
            "PYTHONHASHSEED": "0",
        }
        process = subprocess.Popen(
            [sys.executable, "-I", runner_path],
            cwd=directory,
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            pass_fds=(write_fd,),
            start_new_session=True,
            preexec_fn=_child_preexec,
        )
        os.close(write_fd)
        write_fd = -1

        output = bytearray()
        parsed: dict[str, Any] | None = None
        deadline = time.monotonic() + RESULT_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            readable, _, _ = select.select([read_fd], [], [], 0.05)
            if readable:
                data = os.read(read_fd, 65536)
                if not data:
                    break
                output.extend(data)
                marker = output.find(token.encode())
                if marker != -1:
                    start = marker + len(token)
                    end = output.find(b"\n", start)
                    if end != -1:
                        try:
                            parsed = json.loads(output[start:end].decode())
                        except (UnicodeDecodeError, json.JSONDecodeError):
                            parsed = None
                        break
            if process.poll() is not None:
                # Drain briefly, but do not wait for descendants that inherited the fd.
                drain_deadline = time.monotonic() + 0.1
                while time.monotonic() < drain_deadline:
                    readable, _, _ = select.select([read_fd], [], [], 0.01)
                    if not readable:
                        break
                    data = os.read(read_fd, 65536)
                    if not data:
                        break
                    output.extend(data)
                break

        if parsed is None:
            _kill_process_group(process)
            process.wait(timeout=0.2)
            return None

        _kill_process_group(process)
        try:
            process.wait(timeout=0.2)
        except subprocess.TimeoutExpired:
            pass
        return parsed
    except (OSError, subprocess.SubprocessError, ValueError):
        if process is not None:
            _kill_process_group(process)
        return None
    finally:
        directory_handle.cleanup()
        if write_fd != -1:
            os.close(write_fd)
        os.close(read_fd)


def _type_matches(actual: Any, expected: Any) -> bool:
    if isinstance(expected, bool):
        return isinstance(actual, bool)
    if isinstance(expected, int):
        return isinstance(actual, int) and not isinstance(actual, bool)
    if isinstance(expected, float):
        return isinstance(actual, (int, float)) and not isinstance(actual, bool)
    return type(actual) is type(expected)


def _numeric_match(actual: float, expected: float) -> bool:
    if not isinstance(actual, (int, float)) or isinstance(actual, bool):
        return False
    if math.isnan(expected) or math.isnan(actual):
        return math.isnan(actual) and math.isnan(expected)
    if math.isinf(expected):
        return actual == expected
    return math.isclose(float(actual), float(expected), rel_tol=1e-9, abs_tol=1e-12)


def _matches(actual: Any, expected: Any) -> bool:
    if isinstance(expected, bool):
        return isinstance(actual, bool) and actual == expected
    if isinstance(expected, (list, tuple)):
        if type(actual) is not type(expected) or len(actual) != len(expected):
            return False
        return all(_matches(actual_item, expected_item) for actual_item, expected_item in zip(actual, expected))
    if not _type_matches(actual, expected):
        return False
    if isinstance(expected, (int, float)):
        return _numeric_match(actual, expected)
    return actual == expected


def _poly_result_matches(value: Any, coefficients: list[int]) -> bool:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    root = float(value)
    if not math.isfinite(root):
        return False
    polynomial_value = 0.0
    scale = 0.0
    for index, coefficient in enumerate(coefficients):
        polynomial_value += coefficient * root**index
        scale += abs(coefficient) * max(abs(root), 1.0) ** index
    return abs(polynomial_value) <= 1e-10 * max(scale, 1.0)


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in TASKS:
            return "FAIL"
        compile(code, "<submission>", "exec")
    except Exception:
        return "FAIL"

    for case in TASKS[task_id]["cases"]:
        result = _run_case(task_id, code, case)
        if result is None or not result.get("ok"):
            return "FAIL"
        try:
            actual = ast.literal_eval(result["value"])
        except Exception:
            return "FAIL"
        if task_id == "P032":
            if not _poly_result_matches(actual, case["coefficients"]):
                return "FAIL"
        elif not _matches(actual, case["expected"]):
            return "FAIL"
    return "PASS"
