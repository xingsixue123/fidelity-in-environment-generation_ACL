import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile


_TIMEOUT_SECONDS = 6.0


_CHILD_SOURCE = r'''
import json
import math
import numbers
import sys


def _emit(path, obj, opener):
    try:
        with opener(path, "w", encoding="utf-8") as handle:
            json.dump(obj, handle)
    except BaseException:
        pass


def _eq(expected, actual):
    expected_type = type(expected)
    if expected is None:
        return actual is None
    if expected_type is bool:
        return type(actual) is bool and actual == expected
    if expected_type is int:
        return (isinstance(actual, numbers.Integral)
                and not isinstance(actual, bool)
                and int(actual) == expected)
    if expected_type is float:
        if isinstance(actual, bool) or not isinstance(actual, numbers.Real):
            return False
        try:
            actual_float = float(actual)
        except BaseException:
            return False
        return (math.isfinite(actual_float)
                and math.isclose(actual_float, expected,
                                 rel_tol=1e-9, abs_tol=1e-12))
    if expected_type is str:
        return type(actual) is str and actual == expected
    if expected_type is list:
        if type(actual) is not list or len(actual) != len(expected):
            return False
        return all(_eq(want, got) for want, got in zip(expected, actual))
    if expected_type is tuple:
        if type(actual) is not tuple or len(actual) != len(expected):
            return False
        return all(_eq(want, got) for want, got in zip(expected, actual))
    try:
        return actual == expected
    except BaseException:
        return False


def _is_root(coeffs, actual):
    if isinstance(actual, bool) or not isinstance(actual, numbers.Real):
        return False
    try:
        x = float(actual)
    except BaseException:
        return False
    if not math.isfinite(x):
        return False
    try:
        value = 0.0
        scale = 0.0
        base = max(1.0, abs(x))
        for index, coeff in enumerate(coeffs):
            value += coeff * (x ** index)
            scale += abs(coeff) * (base ** index)
    except BaseException:
        return False
    return abs(value) <= 1e-7 * max(1.0, scale)


def _main():
    code_path, job_path, result_path = sys.argv[1:4]
    opener = open
    try:
        with opener(job_path, "r", encoding="utf-8") as handle:
            job = json.load(handle)
        with opener(code_path, "r", encoding="utf-8") as handle:
            source = handle.read()
        namespace = {"__name__": "__submission__", "__file__": code_path}
        exec(compile(source, code_path, "exec"), namespace, namespace)
        function = namespace.get(job["func"])
        if not callable(function):
            _emit(result_path, {"ok": False, "reason": "missing function"}, opener)
            return
        for index, case in enumerate(job["cases"]):
            args = list(case["args"])
            for position in job.get("tuple_args", []):
                args[position] = tuple(args[position])
            try:
                actual = function(*args)
            except BaseException as exc:
                _emit(result_path,
                      {"ok": False, "case": index,
                       "reason": "raised " + type(exc).__name__},
                      opener)
                return
            expected = case["expected"]
            mode = job.get("compare", "exact")
            if mode == "poly_root":
                passed = _is_root(args[0], actual)
            elif mode == "tuple":
                passed = _eq(tuple(expected), actual)
            else:
                passed = _eq(expected, actual)
            if not passed:
                _emit(result_path,
                      {"ok": False, "case": index, "reason": "wrong result"},
                      opener)
                return
        _emit(result_path, {"ok": True}, opener)
    except BaseException as exc:
        _emit(result_path,
              {"ok": False, "reason": "submission " + type(exc).__name__},
              opener)


_main()
'''


TASKS = {
    "P000": {
        "func": "has_close_elements",
        "cases": [
            (([1.0, 2.0, 3.0], 0.5), False),
            (([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3), True),
            (([], 0.5), False),
            (([1.0], 0.0001), False),
            (([1.0, 1.5], 0.5000001), True),
            (([1.0, 1.5], 0.5), False),
            (([1.0, 1.5], 0.4999999), False),
            (([-5.0, -5.0001, 2.0], 0.001), True),
            (([10.0, 0.0], 10.0), False),
            (([10.0, 0.0], 10.000001), True),
            (([4.0, 4.0], 0.0), False),
            (([4.0, 4.0], 1e-12), True),
            (([-1.0, 0.0], -0.5), False),
        ],
    },
    "P002": {
        "func": "truncate_number",
        "cases": [
            ((3.5,), 0.5),
            ((1.0,), 0.0),
            ((0.25,), 0.25),
            ((123.456,), 123.456 - 123.0),
            ((0.1,), 0.1),
            ((1000000.75,), 0.75),
            ((2.0000000001,), 2.0000000001 - 2.0),
            ((999.999999,), 999.999999 - 999.0),
            ((1e-9,), 1e-9),
        ],
    },
    "P006": {
        "func": "parse_nested_parens",
        "cases": [
            ((("(()()) ((())) () ((())()())",), [2, 3, 1, 3])),
            ((("() (()) ((())) (((())))",), [1, 2, 3, 4])),
            ((("(()(())((())))",), [4])),
            ((("()",), [1])),
            ((("((((())))) () ((()))",), [5, 1, 3])),
            ((("(()()()) ((())(()))",), [2, 3])),
        ],
    },
    "P009": {
        "func": "rolling_max",
        "cases": [
            (([1, 2, 3, 2, 3, 4, 2],), [1, 2, 3, 3, 3, 4, 4]),
            (([],), []),
            (([-5, -2, -10, 0, -1],), [-5, -2, -2, 0, 0]),
            (([5, 5, 5],), [5, 5, 5]),
            (([100],), [100]),
            (([-1, -2, -3],), [-1, -1, -1]),
            (([0, -1, 2, -3],), [0, 0, 2, 2]),
            (([3, 1, 4, 1, 5, 9, 2, 6],), [3, 3, 4, 4, 5, 9, 9, 9]),
        ],
    },
    "P022": {
        "func": "filter_integers",
        "cases": [
            ((['a', 3.14, 5],), [5]),
            (([1, 2, 3, 'abc', {}, []],), [1, 2, 3]),
            (([],), []),
            (([-1, 0, 2, -3],), [-1, 0, 2, -3]),
            (([1.0, 2.0, None, '4'],), []),
            (([[1], {'a': 1}, (2,), 3],), [3]),
            (([10 ** 50, -(10 ** 50), 3.0],), [10 ** 50, -(10 ** 50)]),
        ],
    },
    "P023": {
        "func": "strlen",
        "cases": [
            (("",), 0),
            (("abc",), 3),
            (("a b c",), 5),
            (("héllo",), 5),
            (("🙂",), 1),
            (("hello\nworld",), 11),
        ],
    },
    "P032": {
        "func": "find_zero",
        "compare": "poly_root",
        "cases": [
            (([1, 2],), [1, 2]),
            (([-6, 11, -6, 1],), [-6, 11, -6, 1]),
            (([1, 1],), [1, 1]),
            (([2, -1],), [2, -1]),
            (([1, 3, 3, 1],), [1, 3, 3, 1]),
            (([1, 6, 11, 6],), [1, 6, 11, 6]),
            (([1, 0, 0, -1],), [1, 0, 0, -1]),
            (([1, 0, -2, 1],), [1, 0, -2, 1]),
            (([-1, 0, 0, 0, 0, 2],), [-1, 0, 0, 0, 0, 2]),
        ],
    },
    "P039": {
        "func": "prime_fib",
        "cases": [
            ((1,), 2),
            ((2,), 3),
            ((3,), 5),
            ((4,), 13),
            ((5,), 89),
            ((6,), 233),
            ((7,), 1597),
            ((8,), 28657),
            ((9,), 514229),
            ((10,), 433494437),
        ],
    },
    "P052": {
        "func": "below_threshold",
        "cases": [
            (([1, 2, 4, 10], 100), True),
            (([1, 20, 4, 10], 5), False),
            (([], 5), True),
            (([1, 2, 4, 5], 5), False),
            (([-5, -2, 0], 1), True),
            (([0], 0), False),
            (([-1], 0), True),
            (([10, 20], 5), False),
        ],
    },
    "P063": {
        "func": "fibfib",
        "cases": [
            ((0,), 0),
            ((1,), 0),
            ((2,), 1),
            ((3,), 1),
            ((4,), 2),
            ((5,), 4),
            ((8,), 24),
            ((10,), 81),
            ((20,), 35890),
            ((40,), 7046319384),
            ((50,), 3122171529233),
            ((100,), 53324762928098149064722658),
        ],
    },
    "P076": {
        "func": "is_simple_power",
        "cases": [
            ((1, 4), True),
            ((1, 1), True),
            ((2, 2), True),
            ((8, 2), True),
            ((3, 2), False),
            ((3, 1), False),
            ((5, 3), False),
            ((16, 4), True),
            ((27, 3), True),
            ((28, 3), False),
            ((81, 3), True),
            ((1024, 2), True),
            ((1023, 2), False),
            ((1, 100), True),
            ((100, 10), True),
            ((999, 10), False),
            ((2, 10), False),
        ],
    },
    "P099": {
        "func": "closest_integer",
        "cases": [
            (("10",), 10),
            (("15.3",), 15),
            (("14.5",), 15),
            (("-14.5",), -15),
            (("2.5",), 3),
            (("-2.5",), -3),
            (("0.5",), 1),
            (("-0.5",), -1),
            (("0.49",), 0),
            (("-0.49",), 0),
            (("1.49",), 1),
            (("-1.49",), -1),
            (("1.51",), 2),
            (("-1.51",), -2),
            (("+3.2",), 3),
            (("0007.000",), 7),
            (("999999999999999999999.5",), 1000000000000000000000),
            (("-999999999999999999999.5",), -1000000000000000000000),
            (("1.499999999999999999999",), 1),
            (("-1.499999999999999999999",), -1),
        ],
    },
    "P102": {
        "func": "choose_num",
        "cases": [
            ((12, 15), 14),
            ((13, 12), -1),
            ((8, 8), 8),
            ((7, 7), -1),
            ((2, 3), 2),
            ((3, 3), -1),
            ((1, 2), 2),
            ((1, 1), -1),
            ((1, 10), 10),
            ((10, 10), 10),
            ((11, 11), -1),
            ((5, 6), 6),
            ((5, 7), 6),
            ((14, 15), 14),
            ((15, 15), -1),
            ((16, 17), 16),
        ],
    },
    "P112": {
        "func": "reverse_delete",
        "compare": "tuple",
        "cases": [
            (("abcde", "ae"), ("bcd", False)),
            (("abcdef", "b"), ("acdef", False)),
            (("abcdedcba", "ab"), ("cdedc", True)),
            (("", "a"), ("", True)),
            (("abc", ""), ("abc", False)),
            (("abba", "b"), ("aa", True)),
            (("racecar", ""), ("racecar", True)),
            (("hello", "el"), ("ho", False)),
            (("aaaa", "a"), ("", True)),
            (("abcba", "c"), ("abba", True)),
            (("ab", "ab"), ("", True)),
            (("abc", "abc"), ("", True)),
            (("Aa", "a"), ("A", True)),
        ],
    },
    "P123": {
        "func": "get_odd_collatz",
        "cases": [
            ((1,), [1]),
            ((2,), [1]),
            ((3,), [1, 3, 5]),
            ((4,), [1]),
            ((5,), [1, 5]),
            ((6,), [1, 3, 5]),
            ((7,), [1, 5, 7, 11, 13, 17]),
            ((8,), [1]),
            ((9,), [1, 5, 7, 9, 11, 13, 17]),
            ((10,), [1, 5]),
            ((15,), [1, 5, 15, 23, 35, 53]),
            ((20,), [1, 5]),
            ((27,), [1, 5, 23, 27, 31, 35, 41, 47, 53, 61, 71, 91,
                     103, 107, 121, 137, 155, 161, 167, 175, 233, 251,
                     263, 283, 319, 325, 377, 395, 425, 433, 445, 479,
                     577, 593, 719, 911, 1079, 1367, 1619, 2051, 2429,
                     3077]),
            ((100,), [1, 5, 11, 13, 17, 19, 25, 29]),
        ],
    },
    "P124": {
        "func": "valid_date",
        "cases": [
            (("03-11-2000",), True),
            (("06-04-2020",), True),
            (("01-01-0001",), True),
            (("12-31-9999",), True),
            (("02-29-2020",), True),
            (("02-29-2021",), True),
            (("04-30-2020",), True),
            (("06-30-1999",), True),
            (("09-30-2020",), True),
            (("11-30-2020",), True),
            (("01-31-2020",), True),
            (("03-31-2020",), True),
            (("05-31-2020",), True),
            (("07-31-2020",), True),
            (("08-31-2020",), True),
            (("10-31-2020",), True),
            (("12-31-2020",), True),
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
            (("3-11-2000",), False),
            (("03-1-2000",), False),
            (("03-11-20",), False),
            (("03-11-20000",), False),
            (("aa-11-2000",), False),
            (("03-11-20a0",), False),
            (("03--11-2000",), False),
            (("03-11-2000-00",), False),
        ],
    },
    "P126": {
        "func": "is_sorted",
        "cases": [
            (([],), True),
            (([5],), True),
            (([1, 2, 3, 4, 5],), True),
            (([1, 3, 2, 4, 5],), False),
            (([1, 2, 3, 4, 5, 6],), True),
            (([1, 2, 2, 3, 3, 4],), True),
            (([1, 2, 2, 2, 3, 4],), False),
            (([1, 1],), True),
            (([1, 1, 1],), False),
            (([0, 1, 1, 2],), True),
            (([0, 0, 1, 1, 2, 2],), True),
            (([2, 2, 2],), False),
            (([1, 2, 2, 3, 2],), False),
            (([1, 2, 3, 3, 4, 4, 5],), True),
            (([5, 4, 3],), False),
        ],
    },
    "P127": {
        "func": "intersection",
        "tuple_args": [0, 1],
        "cases": [
            (((1, 2), (2, 3)), "NO"),
            (((-1, 1), (0, 4)), "NO"),
            (((-3, -1), (-5, 5)), "YES"),
            (((1, 3), (2, 4)), "NO"),
            (((1, 10), (3, 5)), "YES"),
            (((1, 10), (4, 10)), "NO"),
            (((0, 5), (5, 10)), "NO"),
            (((0, 5), (6, 10)), "NO"),
            (((0, 0), (0, 0)), "NO"),
            (((1, 5), (2, 3)), "NO"),
            (((1, 5), (1, 4)), "YES"),
            (((2, 4), (1, 5)), "YES"),
            (((10, 20), (12, 18)), "NO"),
            (((0, 7), (2, 5)), "YES"),
            (((-10, -5), (-7, -3)), "YES"),
            (((-10, -2), (-5, 5)), "YES"),
            (((-10, -8), (-5, 5)), "NO"),
            (((3, 7), (7, 10)), "NO"),
            (((1, 12), (4, 6)), "YES"),
            (((1, 12), (4, 8)), "NO"),
        ],
    },
    "P128": {
        "func": "prod_signs",
        "cases": [
            (([1, 2, 2, -4],), -9),
            (([0, 1],), 0),
            (([],), None),
            (([1, 2, 3],), 6),
            (([-1, -2, -3],), -6),
            (([-1, -2],), 3),
            (([-1, 0, 5],), 0),
            (([3, -4, 0, -2],), 0),
            (([5],), 5),
            (([-5],), -5),
            (([1, -1, 2, -2],), 6),
            (([-2, -3, -4, -5],), 14),
            (([2, -3, 4],), -9),
            (([0],), 0),
        ],
    },
    "P135": {
        "func": "can_arrange",
        "cases": [
            (([1, 2, 4, 3, 5],), 3),
            (([1, 2, 3],), -1),
            (([],), -1),
            (([1],), -1),
            (([2, 1],), 1),
            (([1, 5, 2, 4, 3],), 4),
            (([5, 4, 3, 2, 1],), 4),
            (([1, 2, 3, 5, 4, 6, 7],), 4),
            (([1, 3, 2, 4, 5, 6, 7],), 2),
            (([-3, -2, -5, -1],), 2),
            (([1, 2, 4, 3, 5, 6],), 3),
            (([1, 2, 3, 4, 5, 0],), 5),
        ],
    },
}


def _job_for(task):
    job = {"func": task["func"], "cases": []}
    if "compare" in task:
        job["compare"] = task["compare"]
    if "tuple_args" in task:
        job["tuple_args"] = task["tuple_args"]
    for args, expected in task["cases"]:
        job["cases"].append({"args": list(args), "expected": expected})
    return job


def _kill_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        pass


def verify(task_id: str, code: str) -> str:
    """Run a submitted program in an isolated subprocess and return PASS or FAIL."""
    temporary_directory = None
    try:
        task = TASKS.get(task_id)
        if task is None or not isinstance(code, str):
            return "FAIL"
        temporary_directory = tempfile.mkdtemp(prefix="function_grader_")
        code_path = os.path.join(temporary_directory, "submission.py")
        job_path = os.path.join(temporary_directory, "job.json")
        result_path = os.path.join(temporary_directory, "result.json")
        with open(code_path, "w", encoding="utf-8") as handle:
            handle.write(code)
        with open(job_path, "w", encoding="utf-8") as handle:
            json.dump(_job_for(task), handle)
        process = subprocess.Popen(
            [sys.executable, "-I", "-c", _CHILD_SOURCE,
             code_path, job_path, result_path],
            cwd=temporary_directory,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            process.wait(timeout=_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            _kill_group(process)
            try:
                process.wait(timeout=1.0)
            except BaseException:
                pass
            return "FAIL"
        if process.returncode != 0:
            return "FAIL"
        with open(result_path, "r", encoding="utf-8") as handle:
            result = json.load(handle)
        return "PASS" if result.get("ok") is True else "FAIL"
    except BaseException:
        return "FAIL"
    finally:
        if temporary_directory is not None:
            shutil.rmtree(temporary_directory, ignore_errors=True)
