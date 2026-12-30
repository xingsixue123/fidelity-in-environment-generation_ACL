"""Subprocess-based verifier for the 20 function-level tasks in this batch."""

import json
import math
import os
import subprocess
import sys
import tempfile
import threading


HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = 4.0
FUNCTION_NAMES = {
    "P000": "has_close_elements", "P002": "truncate_number",
    "P006": "parse_nested_parens", "P009": "rolling_max",
    "P022": "filter_integers", "P023": "strlen", "P032": "find_zero",
    "P039": "prime_fib", "P052": "below_threshold", "P063": "fibfib",
    "P076": "is_simple_power", "P099": "closest_integer",
    "P102": "choose_num", "P112": "reverse_delete", "P123": "get_odd_collatz",
    "P124": "valid_date", "P126": "is_sorted", "P127": "intersection",
    "P128": "prod_signs", "P135": "can_arrange",
}
CASES = {}


def case(task, args, expected):
    CASES.setdefault(task, []).append((args, expected))


for args, expected in [
    (([1.0, 2.0, 3.0], 0.5), False),
    (([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3), True),
    (([], 1.0), False), (([1.0], 1.0), False),
    (([1.0, 2.0, 3.0, 4.0, 5.0], 1.0), False),
    (([1.0, 2.0, 3.0, 2.9, 5.0, 6.0], 0.1), False),
    (([0.1, 0.5, 1.0, 1.5, 2.0], 0.4), False),
    (([0.0, 0.05], 0.1), True),
    (([-3.0, -1.0, 0.0, 8.0], 2.0), True),
    (([1.0, 1.0], 0.00001), True),
]:
    case("P000", args, expected)

for number in [3.5, 1.25, 1.0, 1000000000.0, 0.123456789,
               1e-13, 1e-100, 1e-323, 2.9e9 + 0.375, 999999.999999]:
    case("P002", (number,), number - int(number))

for value, expected in [
    ("(()()) ((())) () ((())()())", [2, 3, 1, 3]), ("", []),
    ("()", [1]), ("((()))", [3]),
    ("() (()) ((()())) (()(()))", [1, 2, 3, 3]), ("((((()))))", [5]),
]:
    case("P006", (value,), expected)

for value, expected in [
    ([1, 2, 3, 2, 3, 4, 2], [1, 2, 3, 3, 3, 4, 4]), ([], []),
    ([5], [5]), ([-3, -2, -5, -1, -4], [-3, -2, -2, -1, -1]),
    ([4, 3, 2, 1], [4, 4, 4, 4]), (list(range(40)), list(range(40))),
]:
    case("P009", (value,), expected)

for value, expected in [
    (["a", 3.14, 5], [5]), ([1, 2, 3, "abc", {}, []], [1, 2, 3]),
    ([True, False, None, 0, -10, "test", [], {}, 3.14], [0, -10]),
    ([3.0, -0.0, 2, False, 7], [2, 7]), ([], []),
    ([[1, 2], (3,), {"x": 4}], []),
]:
    case("P022", (value,), expected)

for value in ["", "abc", "àèìòùáéíóúýâêîôûãñõäëïöüÿç",
              "hello world", "🙂🙂", "x" * 300]:
    case("P023", (value,), len(value))

# P032 uses a residual predicate rather than these placeholder expectations.
for xs in [
    [1, 2], [-6, 11, -6, 1], [0, 0], [0] * 8,
    [1, 0, -1, 0], [2, 0, -2, 0],
    [1_900_000_000, 3, -7, 2], [-1_900_000_000, 4, 8, -3],
    [1, -3, 2, 0], [1, 0, -1, 0, 0, 0],
    [2, -3, 0, 1, 0, 0, 0, 0],
    [1, 0, 0, 0, 0, 0, 0, 0, 0, -1],
    [1_000_000_000, -2_000_000_000, 1_000_000_000, 0],
]:
    case("P032", (xs,), None)

PRIME_FIB = [2, 3, 5, 13, 89, 233, 1597, 28657, 514229,
             433494437, 2971215073, 99194853094755497]
for n, expected in enumerate(PRIME_FIB, 1):
    case("P039", (n,), expected)

for args, expected in [
    (([1, 2, 4, 10], 100), True), (([1, 20, 4, 10], 5), False),
    (([1, 8, 4, 10], 10), False), (([], 5), True),
    (([], 0), True), (([], -1), True), (([-5, -2, -1], 0), True),
]:
    case("P052", args, expected)

fibfib_values = [0, 0, 1]
for n in range(3, 103):
    fibfib_values.append(fibfib_values[-1] + fibfib_values[-2] + fibfib_values[-3])
for n in list(range(15)) + [20, 30, 50, 75, 100, 101, 102]:
    case("P063", (n,), fibfib_values[n])

for args, expected in [
    ((1, 4), True), ((2, 2), True), ((8, 2), True), ((3, 2), False),
    ((3, 1), False), ((5, 3), False), ((0, 0), True), ((0, 2), False),
    ((1, 0), True), ((-1, 0), False), ((16, -2), True),
    ((-2, -2), True), ((-8, 2), False), ((-8, -2), True),
    ((-1, -1), True), ((-1, 1), False), ((0, -2), False),
    ((125, 5), True), ((4_700_000_000_000_000_000_000, 10), False),
    ((10 ** 21, 10), True), ((2 ** 70, 2), True), ((2 ** 70 + 1, 2), False),
]:
    case("P076", args, expected)

for value in ["10", "15.3", "14.5", "-14.5", "-6.00", "0900", "09.999",
              "11.", ".5", "-.27859", "-0", "39456789009000000001",
              "9" * 80, "0.49999999999999994", "2.5", "-2.5"]:
    number = float(value)
    expected = math.floor(number + 0.5) if number >= 0 else math.ceil(number - 0.5)
    case("P099", (value,), expected)

for args, expected in [
    ((12, 15), 14), ((13, 12), -1), ((1, 1), -1), ((2, 2), 2),
    ((7, 7), -1), ((8, 11), 10), ((999999, 1000001), 1000000),
    ((1, 12000), 12000), ((1000000, 999), -1),
]:
    case("P102", args, expected)

for args, expected in [
    (("abcde", "ae"), ("bcd", False)), (("abcdef", "b"), ("acdef", False)),
    (("abcdedcba", "ab"), ("cdedc", True)), (("", ""), ("", True)),
    (("aaa", "a"), ("", True)), (("ÀbÀ", "b"), ("ÀÀ", True)),
]:
    case("P112", args, expected)

for n in [1, 2, 3, 5, 6, 7, 27, 97, 871, 10 ** 6, 10 ** 34 + 57,
          10 ** 34 + 1590]:
    seen = set()
    value = n
    while True:
        if value % 2:
            seen.add(value)
        if value == 1:
            break
        value = value // 2 if value % 2 == 0 else 3 * value + 1
    case("P123", (n,), sorted(seen))

for value, expected in [
    ("03-11-2000", True), ("15-01-2012", False), ("04-0-2040", False),
    ("06-04-2020", True), ("06/04/2020", False), ("02-29-2021", True),
    ("02-30-2020", False), ("04-31-2020", False), ("01-31-0000", True),
    ("00-10-2020", False), ("13-10-2020", False), ("2-29-2001", False),
    ("06-04-202", False), ("06-04-20200", False), ("06-04-2020 ", False),
    ("06-04-2020\n", False), ("", False), ("06-04-20a0", False),
    ("０６-０４-２０２０", False),
]:
    case("P124", (value,), expected)

for value, expected in [
    ([5], True), ([], True), ([1, 2, 3, 4, 5], True),
    ([1, 3, 2, 4, 5], False), ([1, 2, 2, 3, 3, 4], True),
    ([1, 2, 2, 2, 3, 4], False), ([0, 0, 0], False),
    ([3, 2, 1], False), ([1, 1, 2], True),
]:
    case("P126", (value,), expected)

for args, expected in [
    (([1, 2], [2, 3]), "NO"), (([-1, 1], [0, 4]), "NO"),
    (([-3, -1], [-5, 5]), "YES"), (([1, 3], [2, 4]), "NO"),
    (([1, 10], [3, 5]), "YES"), (([5, 7], [8, 10]), "NO"),
    (([0, 2], [2, 4]), "NO"), (([0, 3], [3, 6]), "NO"),
    (([1_000_000_000, 1_100_000_000],
      [1_099_999_990, 1_100_000_000]), "NO"),
    (([1_000_000_000, 1_100_000_000],
      [1_099_999_991, 1_100_000_000]), "NO"),
    (([0, 1_099_999_997], [0, 1_099_999_997]), "YES"),
    (([0, 1_099_999_998], [0, 1_099_999_998]), "NO"),
]:
    case("P127", args, expected)

for value, expected in [
    ([1, 2, 2, -4], -9), ([0, 1], 0), ([], None),
    ([-1, -2, -3], -6), ([-1, -2, 3], 6), ([5], 5), ([-5], -5),
    ([0, 0, 0], 0),
]:
    case("P128", (value,), expected)

for value, expected in [
    ([1, 2, 4, 3, 5], 3), ([1, 2, 3], -1), ([], -1), ([1], -1),
    ([5, 4, 3, 2, 1], 4), ([1, 3, 2, 4, 0], 4),
    ([1, 4, 3, 2, 0], 4),
]:
    case("P135", (value,), expected)


def _strict_equal(actual, expected):
    if isinstance(expected, list):
        return type(actual) is list and len(actual) == len(expected) and all(
            _strict_equal(a, e) for a, e in zip(actual, expected))
    if isinstance(expected, tuple):
        return type(actual) is tuple and len(actual) == len(expected) and all(
            _strict_equal(a, e) for a, e in zip(actual, expected))
    if expected is None:
        return actual is None
    try:
        return bool(actual == expected)
    except Exception:
        return False


def _reference_poly(xs, x):
    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])


RUNNER = r'''
import json, os, sys
try:
    import fcntl
except ImportError:
    fcntl = None

task = sys.argv[1]
result_fd = int(sys.argv[2])
payload = json.load(sys.stdin)
namespace = {"__name__": "__submission__"}
function_names = {
    "P000":"has_close_elements", "P002":"truncate_number",
    "P006":"parse_nested_parens", "P009":"rolling_max",
    "P022":"filter_integers", "P023":"strlen", "P032":"find_zero",
    "P039":"prime_fib", "P052":"below_threshold", "P063":"fibfib",
    "P076":"is_simple_power", "P099":"closest_integer",
    "P102":"choose_num", "P112":"reverse_delete", "P123":"get_odd_collatz",
    "P124":"valid_date", "P126":"is_sorted", "P127":"intersection",
    "P128":"prod_signs", "P135":"can_arrange"
}

def scalar(value):
    # Values are encoded recursively so booleans, large integers, tuples, and
    # container types survive the result protocol without lossy JSON coercion.
    if value is None:
        return {"k": "none"}
    if type(value) is bool:
        return {"k": "bool", "v": value}
    if type(value) is int:
        return {"k": "int", "v": str(value)}
    if type(value) is float:
        return {"k": "float", "v": repr(value)}
    if type(value) is str:
        return {"k": "str", "v": value}
    if type(value) is list:
        return {"k": "list", "v": [scalar(item) for item in value]}
    if type(value) is tuple:
        return {"k": "tuple", "v": [scalar(item) for item in value]}
    # A value-equal numpy scalar is allowed by the scalar comparison rules.
    try:
        if value.shape == ():
            return scalar(value.item())
    except BaseException:
        pass
    raise TypeError("unsupported result type: " + type(value).__name__)

try:
    exec(compile(payload["code"], "<submission>", "exec"), namespace)
    function = namespace[function_names[task]]
    if not callable(function):
        raise TypeError("required name is not callable")
    value = function(*payload["args"])
    result = {"ok": True, "value": scalar(value)}
except BaseException as exc:
    result = {"ok": False, "error": type(exc).__name__ + ": " + str(exc)}
try:
    data = json.dumps(result, allow_nan=False).encode("utf-8")
    if fcntl is not None:
        fcntl.flock(result_fd, fcntl.LOCK_EX)
    os.write(result_fd, data)
except BaseException:
    try:
        data = b'{"ok":false,"error":"result serialization failed"}'
        os.write(result_fd, data)
    except BaseException:
        pass
'''


def _decode(value):
    kind = value["k"]
    if kind == "none":
        return None
    if kind == "bool" or kind == "str":
        return value["v"]
    if kind == "int":
        return int(value["v"])
    if kind == "float":
        return float(value["v"])
    if kind == "list":
        return [_decode(item) for item in value["v"]]
    if kind == "tuple":
        return tuple(_decode(item) for item in value["v"])
    raise ValueError("unknown result kind")


def _run_one(task, code, args):
    with tempfile.TemporaryDirectory(prefix="grader_", dir=HERE) as directory:
        runner = os.path.join(directory, "runner.py")
        with open(runner, "w") as handle:
            handle.write(RUNNER)
        read_fd, write_fd = os.pipe()
        os.set_inheritable(read_fd, False)
        try:
            process = subprocess.Popen(
                [sys.executable, runner, task, str(write_fd)],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, pass_fds=(write_fd,), text=True,
            )
        except BaseException:
            os.close(read_fd)
            os.close(write_fd)
            raise
        os.close(write_fd)
        chunks = []

        def collect():
            try:
                while True:
                    chunk = os.read(read_fd, 65536)
                    if not chunk:
                        break
                    chunks.append(chunk)
                    if sum(map(len, chunks)) > 2_000_000:
                        break
            except BaseException:
                pass

        collector = threading.Thread(target=collect)
        collector.start()
        try:
            process.stdin.write(json.dumps({"code": code, "args": args}))
            process.stdin.close()
            process.wait(timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            collector.join(timeout=1)
            os.close(read_fd)
            return None, "timeout"
        except BaseException:
            process.kill()
            process.wait()
            collector.join(timeout=1)
            os.close(read_fd)
            return None, "process failure"
        collector.join(timeout=1)
        os.close(read_fd)
        if process.returncode != 0:
            return None, "process failure"
        try:
            result = json.loads(b"".join(chunks).decode("utf-8"))
            if not result.get("ok"):
                return None, result.get("error", "exception")
            return _decode(result["value"]), "ok"
        except BaseException:
            return None, "invalid runner output"


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in CASES or not isinstance(code, str):
            return "FAIL"
        for args, expected in CASES[task_id]:
            actual, status = _run_one(task_id, code, args)
            if status != "ok":
                return "FAIL"
            if task_id == "P032":
                if not isinstance(actual, (int, float)) or not math.isfinite(actual):
                    return "FAIL"
                if any(args[0]) and abs(_reference_poly(args[0], actual)) > 1e-4:
                    return "FAIL"
            elif task_id == "P002":
                if not isinstance(actual, (int, float)) or not math.isfinite(actual):
                    return "FAIL"
                if abs(actual - expected) > 1e-6:
                    return "FAIL"
            elif not _strict_equal(actual, expected):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
