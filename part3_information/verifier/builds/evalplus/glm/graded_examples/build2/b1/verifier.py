import importlib.util
import json
import math
import os
import pickle
import signal
import subprocess
import sys
import tempfile


_TASK_IDS = frozenset(
    {
        "P000", "P002", "P006", "P009", "P022", "P023", "P032", "P039",
        "P052", "P063", "P076", "P099", "P102", "P112", "P123", "P124",
        "P126", "P127", "P128", "P135",
    }
)

_FUNCTION_NAMES = {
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

_TIMEOUT_SECONDS = 3.0


def _fibfib(n):
    if n < 0:
        raise ValueError
    if n < 2:
        return 0
    if n == 2:
        return 1
    a, b, c = 0, 0, 1
    for _ in range(3, n + 1):
        a, b, c = b, c, a + b + c
    return c


def _odd_collatz(n):
    result = []
    while True:
        if n % 2:
            result.append(n)
        if n == 1:
            return result
        n = n // 2 if n % 2 == 0 else 3 * n + 1


def _is_prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    for divisor in range(3, math.isqrt(n) + 1, 2):
        if n % divisor == 0:
            return False
    return True


_TEST_CASES = {
    "P000": [
        (([1.0, 2.0, 3.0], 0.5), False),
        (([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3), True),
        (([1.0, 2.0, 3.0, 4.0, 5.0], 1.0), False),
        (([1.0, 2.0, 5.9, 4.0, 5.0], 0.95), True),
        (([], 0.5), False),
    ],
    "P002": [
        ((3.5,), 0.5),
        ((12.345,), 0.345),
        ((123.456789,), 0.456789),
        ((1e-323,), 1e-323),
        ((3.0,), 0.0),
    ],
    "P006": [
        (("(()()) ((())) () ((())()())",), [2, 3, 1, 3]),
        (("",), []),
        (("  (()())   ((()))  ",), [2, 3]),
        (("() ()",), [1, 1]),
    ],
    "P009": [
        (([1, 2, 3, 2, 3, 4, 2],), [1, 2, 3, 3, 3, 4, 4]),
        (([],), []),
        (([-1, -2, -3, -4, -5, -4, -3, -2, -1],), [-1] * 9),
        (([0, 0, 0],), [0, 0, 0]),
    ],
    "P022": [
        ((["a", 3.14, 5],), [5]),
        (([1, 2, 3, "abc", {}, []],), [1, 2, 3]),
        (([True, False, None, 0, -10, "test", [], {}, 3.14],), [0, -10]),
        (([],), []),
    ],
    "P023": [
        (("",), 0),
        (("abc",), 3),
        (("ünïcødé",), 7),
        (("a\U0001F600b",), 3),
    ],
    "P032": [
        (([1, 2],), -0.5),
        (([-1, 1, -1, 1],), 1.0),
        (([-2, 1, -4, 2, -2, 1],), 2.0),
        (([3, 1, 9, 3, 9, 3, 3, 1],), -3.0),
        (([-5, 1, -20, 4, -30, 6, -20, 4, -5, 1],), 5.0),
    ],
    "P039": [
        ((1,), 2),
        ((2,), 3),
        ((3,), 5),
        ((4,), 13),
        ((5,), 89),
        ((20,), 36684474316080978061473613646275630451100586901195229815270242868417768061193560857904335017879540515228143777781065869),
    ],
    "P052": [
        (([1, 2, 4, 10], 100), True),
        (([1, 20, 4, 10], 5), False),
        (([], 5), True),
        (([5], 5), False),
        (([4], 5), True),
        (([-1], 0), True),
    ],
    "P063": [
        ((0,), 0),
        ((1,), 0),
        ((2,), 1),
        ((5,), 4),
        ((8,), 24),
        ((57,), 222332455004452),
        ((2000,), _fibfib(2000)),
    ],
    "P076": [
        ((1, 4), True),
        ((2, 2), True),
        ((8, 2), True),
        ((3, 2), False),
        ((3, 1), False),
        ((5, 3), False),
        ((-2, -2), True),
        ((-8, -2), True),
        ((4, -2), True),
        ((27, -3), False),
        ((-8, 2), False),
        ((0, 0), True),
        ((1, 0), True),
    ],
    "P099": [
        (("10",), 10),
        (("15.3",), 15),
        (("14.5",), 15),
        (("-14.5",), -15),
        (("-6.5",), -7),
        (("0.5",), 1),
        (("-0.5",), -1),
        (("2.49",), 2),
        (("-2.49",), -2),
        (("-578000000007654321.12345",), -578000000007654272),
    ],
    "P102": [
        ((12, 15), 14),
        ((13, 12), -1),
        ((12, 12), 12),
        ((13, 13), -1),
        ((13, 14), 14),
        ((1, 2), 2),
        ((999999999999, 1000000000000), 1000000000000),
    ],
    "P112": [
        (("abcde", "ae"), ("bcd", False)),
        (("abcdef", "b"), ("acdef", False)),
        (("abcdedcba", "ab"), ("cdedc", True)),
        (("", "ae"), ("", True)),
        (("ae", "ae"), ("", True)),
    ],
    "P123": [
        ((1,), [1]),
        ((5,), [1, 5]),
        ((6,), [1, 3, 5]),
        ((7,), [1, 5, 7, 11, 13, 17]),
        ((9999999999999999999999999999999999,), sorted(_odd_collatz(9999999999999999999999999999999999))),
    ],
    "P124": [
        (("03-11-2000",), True),
        (("15-01-2012",), False),
        (("04-0-2040",), False),
        (("06-04-2020",), True),
        (("06/04/2020",), False),
        (("04-02-2-20",), False),
        (("02-29-2021",), True),
        (("02-30-2020",), False),
        (("13-01-2020",), False),
        (("00-10-2020",), False),
        (("1-1-2000",), False),
        (("01-01-20000",), False),
    ],
    "P126": [
        (([5],), True),
        (([],), True),
        (([1, 2, 3, 4, 5],), True),
        (([1, 3, 2, 4, 5],), False),
        (([1, 2, 2, 3, 3, 4],), True),
        (([1, 2, 2, 2, 3, 4],), False),
        (([0, 0, 0],), False),
    ],
    "P127": [
        (((1, 2), (2, 3)), "NO"),
        (((-1, 1), (0, 4)), "NO"),
        (((-3, -1), (-5, 5)), "YES"),
        (((10, 20), (15, 25)), "YES"),
        (((-1000000001, 20), (-1000000001, 20)), "YES"),
        (((1, 10), (20, 30)), "NO"),
        (((0, 17), (0, 17)), "YES"),
        (((1, 100), (1, 100)), "NO"),
    ],
    "P128": [
        (([1, 2, 2, -4],), -9),
        (([0, 1],), 0),
        (([],), None),
        (([-1, -2, -3],), -6),
        (([2, 3],), 5),
        (([0, -1],), 0),
    ],
    "P135": [
        (([1, 2, 4, 3, 5],), 3),
        (([1, 2, 3],), -1),
        (([6, 0, 1, 2, 3],), 1),
        (([2, 1, 3, 2],), 3),
        (([],), -1),
        (([1],), -1),
    ],
}


_RUNNER_SOURCE = r'''import importlib.util
import io
import json
import math
import os
import pickle
import sys


def _is_integer(value):
    try:
        import numbers
    except Exception:
        return False
    return isinstance(value, numbers.Integral) and not isinstance(value, bool)


def _equal(actual, expected):
    if expected is None:
        return actual is None
    if type(expected) is bool:
        return type(actual) is bool and actual is expected
    if type(expected) is str:
        return type(actual) is str and actual == expected
    if type(expected) is int:
        return _is_integer(actual) and actual == expected
    if type(expected) is float:
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            return False
        try:
            return math.isclose(float(actual), expected, rel_tol=1e-12, abs_tol=1e-12)
        except Exception:
            return False
    if type(expected) is list:
        return type(actual) is list and len(actual) == len(expected) and all(
            _equal(a, e) for a, e in zip(actual, expected)
        )
    if type(expected) is tuple:
        return isinstance(actual, tuple) and len(actual) == len(expected) and all(
            _equal(a, e) for a, e in zip(actual, expected)
        )
    return False


def main():
    manifest_path = sys.argv[1]
    with open(manifest_path, "rb") as manifest_file:
        manifest = pickle.load(manifest_file)
    function_name = manifest["function_name"]
    module_path = manifest["module_path"]

    spec = importlib.util.spec_from_file_location("submission", module_path)
    if spec is None or spec.loader is None:
        return {"ok": False}
    module = importlib.util.module_from_spec(spec)
    sys.modules["submission"] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        return {"ok": False}

    function = getattr(module, function_name, None)
    if not callable(function):
        return {"ok": False}

    devnull_fd = os.open(os.devnull, os.O_WRONLY)
    saved_stdout = os.dup(1)
    saved_stderr = os.dup(2)
    try:
        os.dup2(devnull_fd, 1)
        os.dup2(devnull_fd, 2)
        for args, expected in manifest["cases"]:
            try:
                actual = function(*args)
            except BaseException:
                return {"ok": False}
            if not _equal(actual, expected):
                return {"ok": False}
        return {"ok": True}
    finally:
        try:
            os.dup2(saved_stdout, 1)
            os.dup2(saved_stderr, 2)
            os.close(saved_stdout)
            os.close(saved_stderr)
            os.close(devnull_fd)
        except OSError:
            pass


result = None
try:
    result = main()
except BaseException:
    result = {"ok": False}
print(json.dumps(result, separators=(",", ":"), allow_nan=False))
'''


def _run_isolated(task_id, code):
    with tempfile.TemporaryDirectory(prefix="hidden-grader-") as directory:
        module_path = os.path.join(directory, "submission.py")
        runner_path = os.path.join(directory, "runner.py")
        manifest_path = os.path.join(directory, "manifest.pkl")
        with open(module_path, "w", encoding="utf-8") as module_file:
            module_file.write(code)
        with open(runner_path, "w", encoding="utf-8") as runner_file:
            runner_file.write(_RUNNER_SOURCE)
        with open(manifest_path, "wb") as manifest_file:
            pickle.dump(
                {
                    "function_name": _FUNCTION_NAMES[task_id],
                    "module_path": module_path,
                    "cases": _TEST_CASES[task_id],
                },
                manifest_file,
            )

        command = [sys.executable, "-I", runner_path, manifest_path]
        environment = os.environ.copy()
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=directory,
            env=environment,
            start_new_session=True,
        )
        try:
            stdout, _stderr = process.communicate(timeout=_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(os.getpgid(process.pid), signal.SIGKILL)
            except OSError:
                process.kill()
            process.communicate()
            return False

        if process.returncode != 0:
            return False
        try:
            result = json.loads(stdout)
        except (json.JSONDecodeError, TypeError):
            return False
        return result is True or result == {"ok": True}


def verify(task_id: str, code: str) -> str:
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL"
        if task_id not in _TASK_IDS or not code:
            return "FAIL"
        return "PASS" if _run_isolated(task_id, code) else "FAIL"
    except Exception:
        return "FAIL"
