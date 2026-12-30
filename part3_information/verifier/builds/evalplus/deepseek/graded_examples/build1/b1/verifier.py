import json
import math
import os
import signal
import subprocess
import sys
import tempfile


_DRIVER = r'''
import importlib.util
import json
import math
import os
import signal
import sys


class _CaseTimeout(BaseException):
    pass


def _alarm_handler(signum, frame):
    raise _CaseTimeout()


def _write_result(path, ok, detail=""):
    try:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"ok": bool(ok), "detail": str(detail)[:500]}, handle)
    except BaseException:
        pass


def _matches(mode, actual, expected, args):
    if mode == "tuple":
        return (
            isinstance(actual, tuple)
            and len(actual) == len(expected)
            and tuple(actual) == tuple(expected)
        )
    if mode == "float":
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            return False
        if not math.isfinite(float(actual)):
            return False
        return math.isclose(float(actual), float(expected), rel_tol=1e-12, abs_tol=0.0)
    if mode == "find_zero":
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            return False
        x = float(actual)
        if not math.isfinite(x):
            return False
        xs = args[0]
        terms = []
        for index, coefficient in enumerate(xs):
            terms.append(float(coefficient) * (x ** index))
        residual = abs(math.fsum(terms))
        scale = max(1.0, math.fsum(abs(term) for term in terms))
        return residual <= 1e-13 * scale
    return actual == expected


def _invoke(function, args, seconds):
    old_handler = signal.signal(signal.SIGALRM, _alarm_handler)
    signal.setitimer(signal.ITIMER_REAL, float(seconds))
    try:
        return function(*args)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0.0)
        signal.signal(signal.SIGALRM, old_handler)


def main():
    spec_path, source_path, result_path = sys.argv[1:4]
    try:
        with open(spec_path, "r", encoding="utf-8") as handle:
            spec = json.load(handle)

        module_spec = importlib.util.spec_from_file_location(
            "_submission_under_test", source_path
        )
        if module_spec is None or module_spec.loader is None:
            _write_result(result_path, False, "could not create module")
            return 0
        module = importlib.util.module_from_spec(module_spec)
        sys.modules[module_spec.name] = module
        module_spec.loader.exec_module(module)

        function = getattr(module, spec["function"])
        if not callable(function):
            _write_result(result_path, False, "function is not callable")
            return 0

        for index, case in enumerate(spec["cases"]):
            try:
                actual = _invoke(function, case["args"], spec["case_timeout"])
            except _CaseTimeout:
                _write_result(result_path, False, "timeout at case %d" % index)
                return 0
            except BaseException as exc:
                _write_result(
                    result_path,
                    False,
                    "exception at case %d: %s" % (index, type(exc).__name__),
                )
                return 0

            try:
                matched = _matches(
                    spec["mode"], actual, case.get("expected"), case["args"]
                )
            except BaseException as exc:
                _write_result(
                    result_path,
                    False,
                    "comparison failed at case %d: %s" % (index, type(exc).__name__),
                )
                return 0
            if not matched:
                _write_result(result_path, False, "wrong result at case %d" % index)
                return 0

        _write_result(result_path, True)
        return 0
    except BaseException as exc:
        _write_result(result_path, False, "load failure: %s" % type(exc).__name__)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''


def _closest_integer_expected(text):
    number = float(text)
    if number >= 0.0:
        lower = math.floor(number)
        return lower + (1 if number - lower >= 0.5 else 0)
    upper = math.ceil(number)
    return upper - (1 if upper - number >= 0.5 else 0)


def _odd_collatz(n):
    values = []
    while True:
        if n % 2 == 1:
            values.append(n)
        if n == 1:
            break
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    return sorted(values)


def _case(*args, expected=None):
    return {"args": list(args), "expected": expected}


def _build_tasks():
    return {
        "P000": {
            "function": "has_close_elements",
            "mode": "eq",
            "cases": [
                _case([1.0, 2.0, 3.0], 0.5, expected=False),
                _case([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3, expected=True),
                _case([], 1.0, expected=False),
                _case([7.0], 1.0, expected=False),
                _case([1.0, 2.0, 3.0, 4.0, 5.0], 1.0, expected=False),
                _case([1.0, 2.0, 5.9, 4.0, 5.0], 0.95, expected=True),
                _case([-4.0, -3.2, 0.0, 3.0], 1.0, expected=True),
                _case([-4.0, -2.0, 0.0, 3.0], 1.0, expected=False),
                _case([1.0, 1.0], 0.0, expected=False),
            ],
        },
        "P002": {
            "function": "truncate_number",
            "mode": "float",
            "cases": [
                _case(3.5, expected=0.5),
                _case(5.0, expected=0.0),
                _case(0.5, expected=0.5),
                _case(0.25, expected=0.25),
                _case(1e-323, expected=1e-323),
                _case(123456789.75, expected=0.75),
                _case(1.9999999999999998, expected=0.9999999999999998),
            ],
        },
        "P006": {
            "function": "parse_nested_parens",
            "mode": "eq",
            "cases": [
                _case("(()()) ((())) () ((())()())", expected=[2, 3, 1, 3]),
                _case("", expected=[]),
                _case("   ", expected=[]),
                _case("()", expected=[1]),
                _case("((()))", expected=[3]),
                _case("() ((()))", expected=[1, 3]),
                _case("  (())   (()())  ", expected=[2, 2]),
            ],
        },
        "P009": {
            "function": "rolling_max",
            "mode": "eq",
            "cases": [
                _case([1, 2, 3, 2, 3, 4, 2], expected=[1, 2, 3, 3, 3, 4, 4]),
                _case([], expected=[]),
                _case([5], expected=[5]),
                _case([-1, -2, -3, -4, -5, -4, -3, -2, -1], expected=[-1] * 9),
                _case([3, 3, 2, 2], expected=[3, 3, 3, 3]),
                _case([10, 1, 9, 2, 8, 3], expected=[10, 10, 10, 10, 10, 10]),
            ],
        },
        "P022": {
            "function": "filter_integers",
            "mode": "eq",
            "cases": [
                _case(["a", 3.14, 5], expected=[5]),
                _case([1, 2, 3, "abc", {}, []], expected=[1, 2, 3]),
                _case([True, False, None, 0, -10, "test", [], {}, 3.14], expected=[0, -10]),
                _case([], expected=[]),
                _case([1.0, -2.0, 3, 0.0, -4], expected=[3, -4]),
            ],
        },
        "P023": {
            "function": "strlen",
            "mode": "eq",
            "cases": [
                _case("", expected=0),
                _case("abc", expected=3),
                _case("a b c", expected=5),
                _case("café", expected=4),
                _case("🙂x", expected=2),
            ],
        },
        "P032": {
            "function": "find_zero",
            "mode": "find_zero",
            "cases": [
                _case([1, 2]),
                _case([-6, 11, -6, 1]),
                _case([9450000, 9, -7, 3, 2, 6, 1, -4, -10, 6, 17, -1]),
                _case([9450000, 9, -7, 3, 2, 8, 2, -4, -10, 6, 5, -1]),
                _case([-1, 0, 0, 1]),
            ],
        },
        "P039": {
            "function": "prime_fib",
            "mode": "eq",
            "cases": [ _case(index, expected=value) for index, value in enumerate([
                2,
                3,
                5,
                13,
                89,
                233,
                1597,
                28657,
                514229,
                433494437,
                2971215073,
                99194853094755497,
            ], start=1) ],
        },
        "P052": {
            "function": "below_threshold",
            "mode": "eq",
            "cases": [
                _case([1, 2, 4, 10], 100, expected=True),
                _case([1, 20, 4, 10], 5, expected=False),
                _case([], 5, expected=True),
                _case([1, 2, 3], 4, expected=True),
                _case([1, 2, 3], 3, expected=False),
                _case([-5, -1, 0], 0, expected=False),
                _case([-5, -1], 0, expected=True),
            ],
        },
        "P063": {
            "function": "fibfib",
            "mode": "eq",
            "cases": [ _case(index, expected=value) for index, value in enumerate([
                0,
                0,
                1,
                1,
                2,
                4,
                7,
                13,
                24,
                44,
                81,
                149,
                274,
                504,
                927,
                1705,
                3136,
                5768,
                10609,
                19513,
                35890,
            ]) ] + [_case(57, expected=222332455004452)],
        },
        "P076": {
            "function": "is_simple_power",
            "mode": "eq",
            "cases": [
                _case(1, 4, expected=True),
                _case(2, 2, expected=True),
                _case(8, 2, expected=True),
                _case(3, 2, expected=False),
                _case(3, 1, expected=False),
                _case(5, 3, expected=False),
                _case(82, 1, expected=False),
                _case(-2, -2, expected=True),
                _case(-8, -2, expected=True),
                _case(4, -2, expected=True),
                _case(-4, -2, expected=False),
                _case(16, -2, expected=True),
                _case(-2, 2, expected=False),
                _case(1, -1, expected=True),
                _case(-1, -1, expected=True),
                _case(2, -1, expected=False),
                _case(0, 2, expected=False),
                _case(0, 0, expected=True),
            ],
        },
        "P099": {
            "function": "closest_integer",
            "mode": "eq",
            "cases": [ _case(text, expected=_closest_integer_expected(text)) for text in [
                "10",
                "15.3",
                "14.5",
                "-14.5",
                "-6.5",
                "0.5",
                "-0.5",
                "0",
                "-0.0",
                " 3.5 ",
                "+7.5",
                "-578000000007654321.12345",
                "999999999999999999999",
            ] ],
        },
        "P102": {
            "function": "choose_num",
            "mode": "eq",
            "cases": [
                _case(12, 15, expected=14),
                _case(13, 12, expected=-1),
                _case(33, 1233, expected=1232),
                _case(21, 143, expected=142),
                _case(5, 5, expected=-1),
                _case(6, 6, expected=6),
                _case(1, 2, expected=2),
                _case(2, 1, expected=-1),
                _case(1, 1, expected=-1),
                _case(11, 19, expected=18),
                _case(11, 20, expected=20),
            ],
        },
        "P112": {
            "function": "reverse_delete",
            "mode": "tuple",
            "cases": [
                _case("abcde", "ae", expected=["bcd", False]),
                _case("abcdef", "b", expected=["acdef", False]),
                _case("abcdedcba", "ab", expected=["cdedc", True]),
                _case("", "", expected=["", True]),
                _case("aaa", "a", expected=["", True]),
                _case("abba", "x", expected=["abba", True]),
                _case("abca", "b", expected=["aca", True]),
                _case("aabbcc", "abc", expected=["", True]),
            ],
        },
        "P123": {
            "function": "get_odd_collatz",
            "mode": "eq",
            "cases": [ _case(n, expected=_odd_collatz(n)) for n in [
                1,
                2,
                3,
                4,
                5,
                14,
                27,
                9999999999999999999999999999999999,
            ] ],
        },
        "P124": {
            "function": "valid_date",
            "mode": "eq",
            "cases": [
                _case("03-11-2000", expected=True),
                _case("15-01-2012", expected=False),
                _case("04-0-2040", expected=False),
                _case("06-04-2020", expected=True),
                _case("06/04/2020", expected=False),
                _case("", expected=False),
                _case("04-02-2-20", expected=False),
                _case("01-04-2022-32-2000", expected=False),
                _case("02-29-2021", expected=True),
                _case("02-30-2020", expected=False),
                _case("04-31-2020", expected=False),
                _case("12-31-9999", expected=True),
                _case("01-01-0000", expected=True),
                _case("00-01-2000", expected=False),
                _case("13-01-2000", expected=False),
                _case("01-00-2000", expected=False),
                _case("01-01-200", expected=False),
            ],
        },
        "P126": {
            "function": "is_sorted",
            "mode": "eq",
            "cases": [
                _case([5], expected=True),
                _case([1, 2, 3, 4, 5], expected=True),
                _case([1, 3, 2, 4, 5], expected=False),
                _case([1, 2, 2, 3, 3, 4], expected=True),
                _case([1, 2, 2, 2, 3, 4], expected=False),
                _case([], expected=True),
                _case([1, 1, 2, 2, 3], expected=True),
                _case([2, 1, 1], expected=False),
                _case([5, 5, 5], expected=False),
                _case([0, 0, 1], expected=True),
            ],
        },
        "P127": {
            "function": "intersection",
            "mode": "eq",
            "cases": [
                _case((1, 2), (2, 3), expected="NO"),
                _case((-1, 1), (0, 4), expected="NO"),
                _case((-3, -1), (-5, 5), expected="YES"),
                _case((10, 20), (15, 25), expected="YES"),
                _case([-1000000001, 20], [-1000000001, 20], expected="YES"),
                _case((0, 10), (2, 5), expected="YES"),
                _case((0, 10), (2, 3), expected="NO"),
                _case((0, 5), (6, 10), expected="NO"),
                _case((-10, -5), (-7, -2), expected="YES"),
                _case((0, 100), (0, 100), expected="NO"),
            ],
        },
        "P128": {
            "function": "prod_signs",
            "mode": "eq",
            "cases": [
                _case([1, 2, 2, -4], expected=-9),
                _case([0, 1], expected=0),
                _case([], expected=None),
                _case([2, 3, 4], expected=9),
                _case([-2, 3, -4], expected=9),
                _case([-2, -3, -4], expected=-9),
                _case([0, -1, -2, 3], expected=0),
                _case([-7], expected=-7),
                _case([7], expected=7),
            ],
        },
        "P135": {
            "function": "can_arrange",
            "mode": "eq",
            "cases": [
                _case([1, 2, 4, 3, 5], expected=3),
                _case([1, 2, 3], expected=-1),
                _case([6, 0, 1, 2, 3], expected=1),
                _case([], expected=-1),
                _case([4], expected=-1),
                _case([5, 4, 3, 2, 1], expected=4),
                _case([1, 3, 2, 5, 4, 6], expected=4),
                _case([-3, -1, -2, 0], expected=2),
                _case([1, 2, 4, 3], expected=3),
            ],
        },
    }


_TASKS = _build_tasks()


def _kill_process_group(process):
    try:
        os.killpg(os.getpgid(process.pid), signal.SIGKILL)
    except BaseException:
        try:
            process.kill()
        except BaseException:
            pass


def verify(task_id: str, code: str) -> str:
    try:
        if not isinstance(task_id, str) or task_id not in _TASKS:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"

        task = _TASKS[task_id]
        submission_spec = {
            "function": task["function"],
            "mode": task["mode"],
            "cases": task["cases"],
            "case_timeout": 4.0,
        }

        with tempfile.TemporaryDirectory(prefix="grader_") as directory:
            source_path = os.path.join(directory, "submission.py")
            spec_path = os.path.join(directory, "spec.json")
            driver_path = os.path.join(directory, "driver.py")
            result_path = os.path.join(directory, "result.json")

            with open(source_path, "w", encoding="utf-8") as handle:
                handle.write(code)
            with open(spec_path, "w", encoding="utf-8") as handle:
                json.dump(submission_spec, handle, ensure_ascii=False)
            with open(driver_path, "w", encoding="utf-8") as handle:
                handle.write(_DRIVER)

            process = subprocess.Popen(
                [sys.executable, "-I", driver_path, spec_path, source_path, result_path],
                cwd=directory,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                close_fds=True,
            )
            try:
                process.wait(timeout=8.0)
            except subprocess.TimeoutExpired:
                _kill_process_group(process)
                try:
                    process.wait(timeout=1.0)
                except BaseException:
                    pass
                return "FAIL"

            if process.returncode != 0:
                return "FAIL"
            try:
                with open(result_path, "r", encoding="utf-8") as handle:
                    result = json.load(handle)
            except BaseException:
                return "FAIL"
            return "PASS" if result.get("ok") is True else "FAIL"
    except BaseException:
        return "FAIL"
