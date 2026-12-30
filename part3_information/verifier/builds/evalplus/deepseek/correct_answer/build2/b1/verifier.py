"""Hidden grader for the function-level tasks in this batch.

The submitted source is only ever executed by a fresh Python interpreter in a
separate process.  The process returns a small JSON document containing the
values produced by the function; this module performs the comparisons.
"""

import json
import math
import os
import pickle
import signal
import subprocess
import sys
import tempfile


TIMEOUT_SECONDS = 6.0
MAX_RESULT_BYTES = 4 * 1024 * 1024


RUNNER_SOURCE = r'''import json
import math
import numbers
import os
import pickle
import sys


def encode(value, depth=0, budget=None):
    if budget is None:
        budget = [200000]
    budget[0] -= 1
    if budget[0] < 0:
        raise ValueError("output too large")
    if depth > 60:
        raise ValueError("output nested too deeply")

    if value is None:
        return ["n"]
    if isinstance(value, bool):
        return ["b", value]
    if isinstance(value, numbers.Integral):
        return ["i", str(int(value))]
    if isinstance(value, numbers.Real):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("non-finite float")
        return ["f", repr(number)]
    if isinstance(value, str):
        if len(value) > 1000000:
            raise ValueError("string output too large")
        return ["s", value]
    if isinstance(value, list):
        return ["l", [encode(item, depth + 1, budget) for item in value]]
    if isinstance(value, tuple):
        return ["t", [encode(item, depth + 1, budget) for item in value]]
    raise TypeError("unsupported output type: " + type(value).__name__)


def write_results(path, results):
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(results, handle, ensure_ascii=True, separators=(",", ":"))
    os.replace(temporary, path)


def main():
    source_path, cases_path, result_path, function_name = sys.argv[1:5]
    results = []

    try:
        with open(cases_path, "rb") as handle:
            cases = pickle.load(handle)
        with open(source_path, "r", encoding="utf-8") as handle:
            source = handle.read()

        namespace = {"__name__": "submission", "__file__": source_path}
        compiled = compile(source, source_path, "exec")
        exec(compiled, namespace)

        function = namespace.get(function_name)
        if not callable(function):
            raise TypeError("missing or non-callable function " + function_name)

        for args in cases:
            try:
                value = function(*args)
                results.append(["ok", encode(value)])
            except BaseException as exc:
                results.append(["call_error", type(exc).__name__])
                break
    except BaseException as exc:
        results.append(["fatal_error", type(exc).__name__])

    try:
        write_results(result_path, results)
    except BaseException:
        pass


if __name__ == "__main__":
    main()
'''


FUNCTION_NAMES = {
    "P000": "has_close_elements",
    "P002": "truncate_number",
    "P006": "parse_nested_parens",
    "P009": "rolling_max",
    "P022": "filter_integers",
    "P023": "strlen",
    "P032": "find_zero",
    "P039": "prime_fib",
    "P052": "below_threshold",
    "P063": "fibfib",
    "P076": "is_simple_power",
    "P099": "closest_integer",
    "P102": "choose_num",
    "P112": "reverse_delete",
    "P123": "get_odd_collatz",
    "P124": "valid_date",
    "P126": "is_sorted",
    "P127": "intersection",
    "P128": "prod_signs",
    "P135": "can_arrange",
}


def _fibfib(n):
    if n == 0:
        return 0
    if n in (1, 2):
        return n - 1
    a, b, c = 0, 0, 1
    for _ in range(3, n + 1):
        a, b, c = b, c, a + b + c
    return c


def _odd_collatz_values(n):
    found = set()
    while True:
        if n % 2 == 1:
            found.add(n)
        if n == 1:
            return sorted(found)
        n = n // 2 if n % 2 == 0 else 3 * n + 1


def _prime_fib_values():
    return [2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437]


def _build_tests():
    tests = {}

    tests["P000"] = [
        (([], 0.5), False),
        (([1.0], 0.5), False),
        (([1.0, 2.0], 1.0), False),
        (([1.0, 2.0], 1.0000001), True),
        (([1.0, 1.0], 0.0), False),
        (([1.0, 1.0], 0.1), True),
        (([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3), True),
        (([1.0, 2.0, 3.0], 0.5), False),
        (([-5.0, -1.0, 2.0], 3.5), True),
        (([-5.0, 0.0, 5.0], 5.0), False),
        (([10.0, -10.0, -9.999], 10.0), True),
        (([100.0, 1.0, 50.0, 49.999], 0.01), True),
    ]

    truncate_inputs = [3.5, 0.5, 1.0, 123.456, 0.001, 999999.25, 2.0000000001]
    tests["P002"] = [((value,), value - int(value)) for value in truncate_inputs]

    tests["P006"] = [
        (("(()()) ((())) () ((())()())",), [2, 3, 1, 3]),
        (("",), []),
        (("()",), [1]),
        (("((())) (((())))",), [3, 4]),
        (("() () ()",), [1, 1, 1]),
        (("(()) ((())(())) (((())))",), [2, 3, 4]),
        (("  ()   (())  ",), [1, 2]),
        (("(((())))",), [4]),
        (("((((()())))) () (()(()))",), [5, 1, 3]),
    ]

    tests["P009"] = [
        (([],), []),
        (([5],), [5]),
        (([1, 2, 3, 2, 3, 4, 2],), [1, 2, 3, 3, 3, 4, 4]),
        (([-5, -2, -9, -1],), [-5, -2, -2, -1]),
        (([0, -1, 0],), [0, 0, 0]),
        (([3, 3, 2, 4, 2, 5],), [3, 3, 3, 4, 4, 5]),
        (([10, -10, 5],), [10, 10, 10]),
        (([-3, -3, -4, -4, 0],), [-3, -3, -3, -3, 0]),
    ]

    tests["P022"] = [
        ((["a", 3.14, 5],), [5]),
        (([1, 2, 3, "abc", {}, []],), [1, 2, 3]),
        (([],), []),
        (([3.0, 5, "7", None, [8], {"x": 1}, 9],), [5, 9]),
        (([0, -2, 2.0],), [0, -2]),
        ((["5", 5, 5.0, 6.0, -3],), [5, -3]),
        (([1.0, 2.5, 4, 6.0],), [4]),
    ]

    tests["P023"] = [
        (("",), 0),
        (("abc",), 3),
        (("a b\n",), 4),
        (("é",), 1),
        (("🙂x",), 2),
        (("a" * 1000,), 1000),
    ]

    polynomial_inputs = [
        [1, 2],
        [-6, 11, -6, 1],
        [0, 1],
        [6, -5, -2, 1],
        [0, 2, -3, 1],
        [-1, 1, -1, 1],
        [-1, 0, 0, 1],
        [1, 0, 0, 0, 0, 1],
        [8, -12, 6, -1],
        [-120, 274, -225, 85, -15, 1],
    ]
    tests["P032"] = [((xs,), None, "polyroot") for xs in polynomial_inputs]

    tests["P039"] = [((index,), value) for index, value in enumerate(_prime_fib_values(), 1)]

    tests["P052"] = [
        (([1, 2, 4, 10], 100), True),
        (([1, 20, 4, 10], 5), False),
        (([], 0), True),
        (([], -5), True),
        (([1, 2, 3], 4), True),
        (([1, 2, 4], 4), False),
        (([-10, -5], 0), True),
        (([0], 1), True),
        (([5], 5), False),
    ]

    tests["P063"] = [((n,), _fibfib(n)) for n in (0, 1, 2, 3, 4, 5, 8, 10, 20, 40, 100)]

    tests["P076"] = [
        ((1, 4), True),
        ((2, 2), True),
        ((8, 2), True),
        ((3, 2), False),
        ((3, 1), False),
        ((5, 3), False),
        ((1, 1), True),
        ((4, 1), False),
        ((16, 4), True),
        ((15, 4), False),
        ((27, 3), True),
        ((28, 3), False),
        ((2, 4), False),
        ((1024, 2), True),
        ((1000, 10), True),
        ((999, 10), False),
        ((1, 100), True),
    ]

    tests["P099"] = [
        (("10",), 10),
        (("15.3",), 15),
        (("14.5",), 15),
        (("-14.5",), -15),
        (("0",), 0),
        (("0.5",), 1),
        (("-0.5",), -1),
        (("2.4",), 2),
        (("2.5",), 3),
        (("-2.5",), -3),
        (("2.6",), 3),
        (("-2.6",), -3),
        (("15.499",), 15),
        (("15.501",), 16),
        (("-15.499",), -15),
        (("-15.501",), -16),
        (("123456789.5",), 123456790),
        (("+3.5",), 4),
        (("0007.25",), 7),
        (("1.5e1",), 15),
        (("1.25e1",), 13),
        (("-0.0",), 0),
    ]

    tests["P102"] = [
        ((12, 15), 14),
        ((13, 12), -1),
        ((1, 1), -1),
        ((2, 2), 2),
        ((2, 3), 2),
        ((3, 3), -1),
        ((1, 10), 10),
        ((4, 5), 4),
        ((5, 6), 6),
        ((10, 10), 10),
        ((11, 20), 20),
        ((20, 11), -1),
    ]

    tests["P112"] = [
        (("abcde", "ae"), ("bcd", False)),
        (("abcdef", "b"), ("acdef", False)),
        (("abcdedcba", "ab"), ("cdedc", True)),
        (("", ""), ("", True)),
        (("abc", ""), ("abc", False)),
        (("aaa", "a"), ("", True)),
        (("abba", "c"), ("abba", True)),
        (("abcba", "b"), ("aca", True)),
        (("aabb", "ab"), ("", True)),
        (("racecar", "rce"), ("aa", True)),
        (("AbBa", ""), ("AbBa", False)),
        (("xyz", "xyz"), ("", True)),
        (("", "abc"), ("", True)),
    ]

    tests["P123"] = [((n,), _odd_collatz_values(n)) for n in (1, 2, 3, 4, 5, 6, 7, 8, 9, 27)]

    tests["P124"] = [
        (("03-11-2000",), True),
        (("06-04-2020",), True),
        (("01-01-0001",), True),
        (("12-31-9999",), True),
        (("01-31-2020",), True),
        (("02-29-2019",), True),
        (("02-29-2020",), True),
        (("04-30-2020",), True),
        (("06-30-2020",), True),
        (("09-30-2021",), True),
        (("11-30-2021",), True),
        (("10-31-2021",), True),
        (("",), False),
        (("15-01-2012",), False),
        (("04-0-2040",), False),
        (("06/04/2020",), False),
        (("00-01-2020",), False),
        (("13-01-2020",), False),
        (("01-00-2020",), False),
        (("01-32-2020",), False),
        (("02-30-2020",), False),
        (("04-31-2020",), False),
        (("06-31-2020",), False),
        (("09-31-2020",), False),
        (("11-31-2020",), False),
        (("01-01-202",), False),
        (("01-01-20200",), False),
        (("1-01-2020",), False),
        (("01-1-2020",), False),
        (("01-01-202A",), False),
        ((" 01-01-2020",), False),
        (("-1-01-2020",), False),
        (("01--2020",), False),
    ]

    tests["P126"] = [
        (([],), True),
        (([5],), True),
        (([1, 2, 3, 4, 5],), True),
        (([1, 3, 2, 4, 5],), False),
        (([1, 2, 3, 4, 5, 6],), True),
        (([1, 3, 2, 4, 5, 6, 7],), False),
        (([1, 2, 2, 3, 3, 4],), True),
        (([1, 2, 2, 2, 3, 4],), False),
        (([1, 1],), True),
        (([1, 1, 1],), False),
        (([1, 2, 2, 3, 4, 4],), True),
        (([2, 1, 1],), False),
        (([1, 3, 3, 2],), False),
        (([0, 0, 1],), True),
        (([0, 0, 0],), False),
    ]

    tests["P127"] = [
        (((1, 2), (2, 3)), "NO"),
        (((-1, 1), (0, 4)), "NO"),
        (((-3, -1), (-5, 5)), "YES"),
        (((1, 2), (3, 4)), "NO"),
        (((1, 5), (2, 3)), "NO"),
        (((1, 5), (1, 4)), "YES"),
        (((0, 0), (0, 0)), "NO"),
        (((-5, 5), (-3, -1)), "YES"),
        (((10, 20), (12, 14)), "YES"),
        (((0, 6), (2, 5)), "YES"),
        (((0, 6), (2, 4)), "YES"),
        (((0, 6), (1, 5)), "NO"),
        (((1, 1), (1, 1)), "NO"),
        (((-10, -9), (-9, 0)), "NO"),
        (((0, 4), (-2, 6)), "NO"),
        (((0, 5), (-2, 6)), "YES"),
    ]

    tests["P128"] = [
        (([],), None),
        (([1, 2, 2, -4],), -9),
        (([0, 1],), 0),
        (([0],), 0),
        (([5],), 5),
        (([-5],), -5),
        (([2, 3],), 5),
        (([-2, 3],), -5),
        (([-2, -3],), 5),
        (([-2, -3, -4],), -9),
        (([1, 0, -2],), 0),
        (([0, 0, 0],), 0),
        (([0, -3],), 0),
        (([1, -2, 3, -4],), 10),
        (([-1, -2, 3, -4, 5],), -15),
    ]

    tests["P135"] = [
        (([1, 2, 4, 3, 5],), 3),
        (([1, 2, 3],), -1),
        (([],), -1),
        (([5],), -1),
        (([2, 1],), 1),
        (([1, 3, 2, 5, 4],), 4),
        (([3, 2, 1],), 2),
        (([1, 2, 3, 2, 1],), 4),
        (([1, 4, 3, 2, 5],), 3),
        (([-3, -2, -4, -1],), 2),
        (([0, -1],), 1),
    ]

    return tests


TESTS = _build_tests()


def _decode(value):
    if not isinstance(value, list) or not value:
        raise ValueError("bad encoded value")
    tag = value[0]
    if tag == "n":
        if len(value) != 1:
            raise ValueError("bad null")
        return None
    if tag == "b":
        if len(value) != 2 or not isinstance(value[1], bool):
            raise ValueError("bad bool")
        return value[1]
    if tag == "i":
        if len(value) != 2 or not isinstance(value[1], str):
            raise ValueError("bad int")
        return int(value[1])
    if tag == "f":
        if len(value) != 2 or not isinstance(value[1], str):
            raise ValueError("bad float")
        return float(value[1])
    if tag == "s":
        if len(value) != 2 or not isinstance(value[1], str):
            raise ValueError("bad string")
        return value[1]
    if tag == "l":
        if len(value) != 2 or not isinstance(value[1], list):
            raise ValueError("bad list")
        return [_decode(item) for item in value[1]]
    if tag == "t":
        if len(value) != 2 or not isinstance(value[1], list):
            raise ValueError("bad tuple")
        return tuple(_decode(item) for item in value[1])
    raise ValueError("unknown encoded tag")


def _compare(actual, expected):
    if isinstance(expected, bool):
        return isinstance(actual, bool) and actual == expected
    if expected is None:
        return actual is None
    if isinstance(expected, int):
        return isinstance(actual, int) and not isinstance(actual, bool) and actual == expected
    if isinstance(expected, float):
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            return False
        try:
            number = float(actual)
        except (OverflowError, ValueError):
            return False
        return math.isfinite(number) and math.isclose(
            number, expected, rel_tol=1e-9, abs_tol=1e-9
        )
    if isinstance(expected, str):
        return isinstance(actual, str) and actual == expected
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(_compare(a, e) for a, e in zip(actual, expected))
        )
    if isinstance(expected, tuple):
        return (
            isinstance(actual, tuple)
            and len(actual) == len(expected)
            and all(_compare(a, e) for a, e in zip(actual, expected))
        )
    return actual == expected


def _polynomial_root_ok(coefficients, actual):
    if isinstance(actual, bool) or not isinstance(actual, (int, float)):
        return False
    try:
        x = float(actual)
    except (OverflowError, ValueError):
        return False
    if not math.isfinite(x):
        return False

    value = 0.0
    scale = 0.0
    for coefficient in reversed(coefficients):
        value = value * x + float(coefficient)
        scale = scale * abs(x) + abs(float(coefficient))
    if not (math.isfinite(value) and math.isfinite(scale)):
        return False
    return abs(value) <= 1e-6 * max(1.0, scale)


def _kill_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        try:
            process.kill()
        except OSError:
            pass


def _execute(task_id, code, args_list):
    with tempfile.TemporaryDirectory(prefix="grader_") as directory:
        source_path = os.path.join(directory, "submission.py")
        cases_path = os.path.join(directory, "cases.pkl")
        result_path = os.path.join(directory, "results.json")
        runner_path = os.path.join(directory, "runner.py")

        with open(source_path, "w", encoding="utf-8") as handle:
            handle.write(code)
        with open(cases_path, "wb") as handle:
            pickle.dump(args_list, handle, protocol=4)
        with open(runner_path, "w", encoding="utf-8") as handle:
            handle.write(RUNNER_SOURCE)

        process = subprocess.Popen(
            [
                sys.executable,
                "-I",
                runner_path,
                source_path,
                cases_path,
                result_path,
                FUNCTION_NAMES[task_id],
            ],
            cwd=directory,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )

        timed_out = False
        try:
            process.wait(timeout=TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            _kill_process_group(process)
            try:
                process.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                pass

        if timed_out:
            return None

        try:
            if os.path.getsize(result_path) > MAX_RESULT_BYTES:
                return None
            with open(result_path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, ValueError, json.JSONDecodeError):
            return None


def verify(task_id: str, code: str) -> str:
    """Return PASS only when the submitted function satisfies the task tests."""
    try:
        if task_id not in FUNCTION_NAMES or not isinstance(code, str):
            return "FAIL"

        cases = TESTS[task_id]
        args_list = [case[0] for case in cases]
        results = _execute(task_id, code, args_list)
        if not isinstance(results, list) or len(results) != len(cases):
            return "FAIL"

        for case, raw_result in zip(cases, results):
            if not (isinstance(raw_result, list) and len(raw_result) == 2):
                return "FAIL"
            status, payload = raw_result
            if status != "ok":
                return "FAIL"

            try:
                actual = _decode(payload)
            except (TypeError, ValueError, OverflowError):
                return "FAIL"

            args, expected = case[0], case[1]
            kind = case[2] if len(case) > 2 else "value"
            if kind == "polyroot":
                if not _polynomial_root_ok(args[0], actual):
                    return "FAIL"
            elif not _compare(actual, expected):
                return "FAIL"

        return "PASS"
    except BaseException:
        return "FAIL"
