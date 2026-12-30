import ast
import json
import math
import os
import subprocess
import sys

TASK_IDS = frozenset({
    "P000", "P002", "P006", "P009", "P022", "P023", "P032", "P039",
    "P052", "P063", "P076", "P099", "P102", "P112", "P123", "P124",
    "P126", "P127", "P128", "P135",
})

TIMEOUT_SECONDS = 25.0


def _compile_and_signature(code, function_name):
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError:
        return None
    function_node = None
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == function_name:
            function_node = node
            break
    if function_node is None or isinstance(function_node, ast.AsyncFunctionDef):
        return None
    try:
        compile(tree, "<submission>", "exec")
    except (SyntaxError, ValueError):
        return None
    return (code, function_name)


def _json_revisions(value):
    if isinstance(value, tuple):
        return ["tuple"] + [_json_revisions(item) for item in value]
    if isinstance(value, list):
        return ["list"] + [_json_revisions(item) for item in value]
    if isinstance(value, dict):
        return {"__dict__": [[key, _json_revisions(item)] for key, item in value.items()]}
    if isinstance(value, (set, frozenset)):
        return ["set", [_json_revisions(item) for item in sorted(value, key=repr)]]
    return value


def _equal_values(actual, expected):
    actual_revisions = _json_revisions(actual)
    expected_revisions = _json_revisions(expected)
    try:
        if json.dumps(actual_revisions, sort_keys=True) == json.dumps(expected_revisions, sort_keys=True):
            return True
    except (TypeError, ValueError):
        pass
    return repr(actual) == repr(expected)


def _close_floats(actual, expected):
    return (
        isinstance(actual, (int, float)) and isinstance(expected, (int, float))
        and math.isfinite(float(actual)) and math.isfinite(float(expected))
        and abs(float(actual) - float(expected)) <= 1e-6 * max(1.0, abs(float(expected)))
    )


def _execute_subprocess(payload):
    runner_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runner.py")
    completed = subprocess.run(
        [sys.executable, runner_path],
        input=payload.encode("utf-8"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=TIMEOUT_SECONDS,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )
    try:
        result = json.loads(completed.stdout.decode("utf-8", errors="replace"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError("runner did not return valid JSON")
    if not isinstance(result, dict) or result.get("ok") is not True:
        message = result.get("error") if isinstance(result, dict) else None
        if not message:
            message = completed.stderr.decode("utf-8", errors="replace").strip() or "submission crashed"
        raise RuntimeError(message)
    return result


def _grade_calls(task_id, code, function_name, test_cases, float_tolerance=False):
    payload = json.dumps({
        "task_id": task_id,
        "source": code,
        "function_name": function_name,
        "calls": [list(arguments) for arguments, _ in test_cases],
    }, separators=(",", ":"))
    results = _execute_subprocess(payload)["results"]
    for (arguments, expected), actual in zip(test_cases, results):
        if not _equal_values(actual, expected):
            if not (float_tolerance and _close_floats(actual, expected)):
                raise AssertionError(
                    f"result mismatch for {function_name}{arguments!r}: expected {expected!r}, got {actual!r}"
                )


def _grade_p032(code):
    payload = json.dumps({
        "task_id": "P032",
        "source": code,
        "source_mode": True,
        "calls": [
            "round(find_zero([-2.0, -3.0, 0.0, 1.0]), 6)",
            "round(find_zero([-2.0, -5.0, -1.0, 2.0]), 6)",
            "round(find_zero([-4.0, -20.0, -15.0, -3.0]), 6)",
        ],
    }, separators=(",", ":"))
    result = _execute_subprocess(payload)
    values = [ast.literal_eval(line) for line in result["stdout"].splitlines()]
    if len(values) != 3:
        raise AssertionError("submission printed unexpected output")
    for actual in values:
        if not isinstance(actual, (int, float)) or not math.isfinite(float(actual)):
            raise AssertionError("find_zero must return a finite number")
    expected_roots = [(2.0,), (2.0,), (-2.0,)]
    for actual, roots in zip(values, expected_roots):
        if not any(abs(actual - root) <= 2e-3 for root in roots):
            raise AssertionError("incorrect zero")


def _grade_task(task_id, code):
    if task_id == "P000":
        _grade_calls(task_id, code, "has_close_elements", [
            (([1.0, 2.0, 3.0], 0.5), False),
            (([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3), True),
            (([1.0, 2.0], 0.0), False),
            (([1.0, 2.0], 1.0), False),
            (([1.0, 1.0], 0.001), True),
            (([], 1.0), False),
        ])
    elif task_id == "P002":
        _grade_calls(task_id, code, "truncate_number", [
            ((3.5,), 0.5),
            ((0.25,), 0.25),
            ((1.0,), 0.0),
            ((123.456,), 0.45600000000000307),
            ((0.9999999999999999,), 0.9999999999999999),
        ], float_tolerance=True)
    elif task_id == "P006":
        _grade_calls(task_id, code, "parse_nested_parens", [
            (("(()()) ((())) () ((())()())",), [2, 3, 1, 3]),
            (("()",), [1]),
            (("",), []),
            (("   ",), []),
            (("(()(())) (())",), [3, 2]),
        ])
    elif task_id == "P009":
        _grade_calls(task_id, code, "rolling_max", [
            (([1, 2, 3, 2, 3, 4, 2],), [1, 2, 3, 3, 3, 4, 4]),
            (([],), []),
            (([3, 1, 4, 1, 5],), [3, 3, 4, 4, 5]),
            (([-2, -3, -1],), [-2, -2, -1]),
        ])
    elif task_id == "P022":
        _grade_calls(task_id, code, "filter_integers", [
            ((['a', 3.14, 5],), [5]),
            (([1, 2, 3, 'abc', {}, []],), [1, 2, 3]),
            (([True, False, 0, 1],), [0, 1]),
            (([3.0, '3', (3,)],), []),
        ])
    elif task_id == "P023":
        _grade_calls(task_id, code, "strlen", [
            (("",), 0),
            (("abc",), 3),
            (("a b",), 3),
            (("é",), 1),
        ])
    elif task_id == "P032":
        _grade_p032(code)
    elif task_id == "P039":
        _grade_calls(task_id, code, "prime_fib", [
            ((1,), 2),
            ((2,), 3),
            ((3,), 5),
            ((4,), 13),
            ((5,), 89),
            ((6,), 233),
        ])
    elif task_id == "P052":
        _grade_calls(task_id, code, "below_threshold", [
            (([1, 2, 4, 10], 100), True),
            (([1, 20, 4, 10], 5), False),
            (([], 0), True),
            (([4], 4), False),
            (([-1], 0), True),
        ])
    elif task_id == "P063":
        _grade_calls(task_id, code, "fibfib", [
            ((0,), 0),
            ((1,), 0),
            ((2,), 1),
            ((5,), 4),
            ((8,), 24),
            ((12,), 274),
        ])
    elif task_id == "P076":
        _grade_calls(task_id, code, "is_simple_power", [
            ((1, 4), True),
            ((2, 2), True),
            ((8, 2), True),
            ((3, 2), False),
            ((3, 1), False),
            ((5, 3), False),
            ((27, 3), True),
            ((0, 2), False),
            ((1, 1), True),
            ((2, 1), False),
        ])
    elif task_id == "P099":
        _grade_calls(task_id, code, "closest_integer", [
            (("10",), 10),
            (("15.3",), 15),
            (("14.5",), 15),
            (("-14.5",), -15),
            (("0",), 0),
            (("0.5",), 1),
            (("-0.5",), -1),
            (("2.5",), 3),
            (("-2.5",), -3),
        ])
    elif task_id == "P102":
        _grade_calls(task_id, code, "choose_num", [
            ((12, 15), 14),
            ((13, 12), -1),
            ((13, 13), -1),
            ((13, 14), 14),
            ((2, 2), 2),
            ((1, 2), 2),
        ])
    elif task_id == "P112":
        _grade_calls(task_id, code, "reverse_delete", [
            (["abcde", "ae"], ["bcd", False]),
            (["abcdef", "b"], ["acdef", False]),
            (["abcdedcba", "ab"], ["cdedc", True]),
            (["", "abc"], ["", True]),
            (["aaaa", "a"], ["", True]),
            (["ab", "c"], ["ab", False]),
        ])
    elif task_id == "P123":
        _grade_calls(task_id, code, "get_odd_collatz", [
            ((5,), [1, 5]),
            ((1,), [1]),
            ((2,), [1]),
            ((6,), [1, 3, 5]),
            ((7,), [1, 5, 7, 11, 13, 17]),
            ((27,), [1, 5, 23, 27, 31, 35, 41, 47, 53, 61, 71, 91, 103, 107, 121, 137, 155, 161, 167, 175, 233, 251, 263, 283, 319, 325, 377, 395, 425, 433, 445, 479, 577, 593, 719, 911, 1079, 1367, 1619, 2051, 2429, 3077]),
        ])
    elif task_id == "P124":
        _grade_calls(task_id, code, "valid_date", [
            (("03-11-2000",), True),
            (("15-01-2012",), False),
            (("04-0-2040",), False),
            (("06-04-2020",), True),
            (("06/04/2020",), False),
            (("",), False),
            (("2-3-2000",), False),
            (("02-29-2000",), True),
            (("02-29-2001",), True),
            (("02-30-2000",), False),
            (("04-31-2000",), False),
            (("00-10-2000",), False),
            (("13-10-2000",), False),
            (("01-1-2000",), False),
            (("01-01-20",), False),
        ])
    elif task_id == "P126":
        _grade_calls(task_id, code, "is_sorted", [
            (([5],), True),
            (([1, 2, 3, 4, 5],), True),
            (([1, 3, 2, 4, 5],), False),
            (([1, 2, 3, 4, 5, 6],), True),
            (([1, 2, 3, 4, 5, 6, 7],), True),
            (([1, 3, 2, 4, 5, 6, 7],), False),
            (([1, 2, 2, 3, 3, 4],), True),
            (([1, 2, 2, 2, 3, 4],), False),
            (([],), True),
        ])
    elif task_id == "P127":
        _grade_calls(task_id, code, "intersection", [
            (((1, 2), (2, 3)), "NO"),
            (((-1, 1), (0, 4)), "NO"),
            (((-3, -1), (-5, 5)), "YES"),
            (((1, 10), (11, 20)), "NO"),
            (((1, 4), (3, 8)), "NO"),
            (((1, 3), (1, 3)), "YES"),
        ])
    elif task_id == "P128":
        _grade_calls(task_id, code, "prod_signs", [
            (([1, 2, 2, -4],), -9),
            (([0, 1],), 0),
            (([],), None),
            (([-1, -2, -3],), -6),
            (([0, -2, 3],), 0),
        ])
    elif task_id == "P135":
        _grade_calls(task_id, code, "can_arrange", [
            (([1, 2, 4, 3, 5],), 3),
            (([1, 2, 3],), -1),
            (([2, 1],), 1),
            (([3, 2, 1],), 2),
            (([],), -1),
        ])
    else:
        raise ValueError(f"unknown task id: {task_id}")


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in TASK_IDS:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"
        if len(code) > 500_000:
            return "FAIL"
        function_name = {
            "P000": "has_close_elements", "P002": "truncate_number", "P006": "parse_nested_parens",
            "P009": "rolling_max", "P022": "filter_integers", "P023": "strlen", "P032": "find_zero",
            "P039": "prime_fib", "P052": "below_threshold", "P063": "fibfib",
            "P076": "is_simple_power", "P099": "closest_integer", "P102": "choose_num",
            "P112": "reverse_delete", "P123": "get_odd_collatz", "P124": "valid_date",
            "P126": "is_sorted", "P127": "intersection", "P128": "prod_signs",
            "P135": "can_arrange",
        }[task_id]
        signature = _compile_and_signature(code, function_name)
        if signature is None:
            return "FAIL"
        if task_id == "P032":
            _grade_p032(code)
        else:
            _grade_task(task_id, code)
        return "PASS"
    except (subprocess.TimeoutExpired, AssertionError, RuntimeError, OSError, ValueError):
        return "FAIL"
    except Exception:
        return "FAIL"
