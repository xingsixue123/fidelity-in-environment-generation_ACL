"""Hidden grader for the function-level tasks in this batch.

Public API
----------
verify(task_id: str, code: str) -> "PASS" | "FAIL"

Every submission is written to a temporary file and executed by a fresh
Python subprocess; this module never executes submitted source itself.
"""

from __future__ import annotations

import json
import math
import os
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile


# ---------------------------------------------------------------------------
# Runner executed in the child process.
# ---------------------------------------------------------------------------
# The runner receives a JSON payload on stdin (solution path, function name,
# test cases, result path, and a secret token), then redirects stdin/stdout/
# stderr away from the submission.  It imports the submission from its file,
# evaluates all cases, and writes {"token": ..., "pass": bool} to the result
# file.  Referencing a distinct result file means ordinary printing by the
# submission cannot corrupt the answer channel.
_RUNNER_SOURCE = r'''
import sys
import os
import json
import math
import operator
import importlib.util

# Capture these before importing untrusted code.
_os_open = os.open
_os_write = os.write
_os_close = os.close
_json_dumps = json.dumps


def _decode(obj):
    """Turn JSON markers back into tuples where needed."""
    if isinstance(obj, dict):
        if set(obj.keys()) == {"__tuple__"}:
            return tuple(_decode(x) for x in obj["__tuple__"])
        return {k: _decode(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_decode(x) for x in obj]
    return obj


def _is_bool(x):
    return isinstance(x, bool)


def _to_int(value):
    if isinstance(value, bool):
        return None
    try:
        return operator.index(value)
    except BaseException:
        return None


def _to_float(value):
    if isinstance(value, bool) or isinstance(value, (str, bytes)):
        return None
    try:
        return float(value)
    except BaseException:
        return None


def _exact_eq(got, exp):
    if isinstance(exp, bool):
        return isinstance(got, bool) and got == exp
    if isinstance(exp, int):
        value = _to_int(got)
        return value is not None and value == exp
    if exp is None:
        return got is None
    if isinstance(exp, str):
        return isinstance(got, str) and got == exp
    if isinstance(exp, float):
        value = _to_float(got)
        return value is not None and value == exp
    if isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            return False
        return all(_exact_eq(g, e) for g, e in zip(got, exp))
    return got == exp


def _check(got, case):
    mode = case.get("cmp", "exact")

    if mode == "exact":
        return _exact_eq(got, case.get("expected"))

    if mode == "tuple_exact":
        exp = case.get("expected", [])
        if not isinstance(got, tuple) or len(got) != len(exp):
            return False
        return all(_exact_eq(g, e) for g, e in zip(got, exp))

    if mode == "float":
        g = _to_float(got)
        if g is None:
            return False
        try:
            e = float(case["expected"])
        except Exception:
            return False
        if not math.isfinite(g):
            return False
        tol = float(case.get("tol", 1e-9))
        return abs(g - e) <= tol * max(1.0, abs(e))

    if mode == "poly_root":
        coeffs = case.get("coeffs", [])
        x = _to_float(got)
        if x is None or not math.isfinite(x):
            return False
        value = 0.0
        scale = 0.0
        for i, c in enumerate(coeffs):
            p = x ** i
            value += c * p
            scale += abs(c) * (max(1.0, abs(x)) ** i)
        tol = float(case.get("tol", 1e-4))
        if (
            math.isfinite(value)
            and math.isfinite(scale)
            and abs(value) <= tol * max(1.0, scale)
        ):
            return True
        # Doctest-style tolerance: a value that rounds (to 2 places) to a
        # known real root is also acceptable.
        roots = case.get("roots")
        if roots is not None:
            root_tol = float(case.get("root_tol", 0.0050001))
            return any(abs(x - float(r)) <= root_tol for r in roots)
        return False

    return False


def main():
    try:
        payload = json.load(sys.stdin)
    except BaseException:
        payload = {}

    result_path = payload.get("result_path")
    token = payload.get("token")

    # Keep the submission from reading the remaining payload / test data.
    try:
        devnull_in = open(os.devnull, "r")
        os.dup2(devnull_in.fileno(), 0)
    except BaseException:
        pass

    saved_fds = []
    devnull_out = None
    try:
        devnull_out = open(os.devnull, "w")
        sys.stdout.flush()
        sys.stderr.flush()
        saved_fds = [os.dup(1), os.dup(2)]
        os.dup2(devnull_out.fileno(), 1)
        os.dup2(devnull_out.fileno(), 2)
    except BaseException:
        saved_fds = []

    ok = False
    try:
        if payload:
            solution_path = payload["path"]
            func_name = payload["func"]
            spec = importlib.util.spec_from_file_location(
                "submitted_solution", solution_path
            )
            module = importlib.util.module_from_spec(spec)
            sys.modules["submitted_solution"] = module
            spec.loader.exec_module(module)

            fn = getattr(module, func_name)
            if not callable(fn):
                raise TypeError("submitted attribute is not callable")

            ok = True
            for case in payload.get("cases", []):
                args = _decode(case.get("args", []))
                kwargs = _decode(case.get("kwargs", {}))
                got = fn(*args, **kwargs)
                if not _check(got, case):
                    ok = False
                    break
    except BaseException:
        ok = False
    finally:
        try:
            if len(saved_fds) >= 2:
                os.dup2(saved_fds[0], 1)
                os.dup2(saved_fds[1], 2)
        except BaseException:
            pass

        out = _json_dumps({"token": token, "pass": bool(ok)}).encode("utf-8")
        if isinstance(result_path, str):
            try:
                fd = _os_open(
                    result_path,
                    os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
                    0o600,
                )
                try:
                    _os_write(fd, out)
                finally:
                    _os_close(fd)
            except BaseException:
                pass

        try:
            if devnull_out is not None:
                devnull_out.close()
        except BaseException:
            pass


if __name__ == "__main__":
    main()
'''


def _approx_decimal(number):
    """Decimal part used as the expected value for P002."""
    return number - int(number)


def _prime_fib_expected(n):
    """Reliable trusted implementation used only to build P039 expectations."""
    def is_prime(value):
        if value < 2:
            return False
        if value % 2 == 0:
            return value == 2
        d = 3
        while d * d <= value:
            if value % d == 0:
                return False
            d += 2
        return True

    count = 0
    a, b = 0, 1
    while True:
        a, b = b, a + b
        if is_prime(a):
            count += 1
            if count == n:
                return a


def _fibfib_expected(n):
    if n == 0:
        return 0
    if n in (1, 2):
        return n - 1
    a, b, c = 0, 0, 1
    for _ in range(3, n + 1):
        a, b, c = b, c, a + b + c
    return c


# ---------------------------------------------------------------------------
# Test specifications
# ---------------------------------------------------------------------------
# Every case has "args" (plus optional "kwargs") and a comparison mode.
# "exact"          -> same value and type (lists must be lists, bools bools)
# "tuple_exact"    -> result must be a tuple matching the expected list
# "float"          -> numeric result within a relative tolerance
# "poly_root"      -> result is a real x with |poly(xs, x)| close to 0
# ---------------------------------------------------------------------------

TASK_SPECS = {
    "P000": {
        "func": "has_close_elements",
        "cases": [
            {"args": [[1.0, 2.0, 3.0], 0.5], "expected": False},
            {"args": [[1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3], "expected": True},
            {"args": [[], 1.0], "expected": False},
            {"args": [[7.0], 5.0], "expected": False},
            # Strict comparison: exactly threshold apart is NOT close.
            {"args": [[1.0, 2.0], 1.0], "expected": False},
            {"args": [[1.0, 2.0], 1.000001], "expected": True},
            {"args": [[1.0, 1.0], 0.0], "expected": False},
            {"args": [[1.0, 1.0], 0.0001], "expected": True},
            {"args": [[-5.0, -3.5, 10.0], 1.6], "expected": True},
            {"args": [[-5.0, -3.0, 10.0], 1.5], "expected": False},
            {"args": [[0.0, 100.0, 200.0], -1.0], "expected": False},
        ],
    },
    "P002": {
        "func": "truncate_number",
        "cases": [
            {"args": [3.5], "expected": _approx_decimal(3.5), "cmp": "float"},
            {"args": [1.0], "expected": _approx_decimal(1.0), "cmp": "float"},
            {"args": [0.25], "expected": _approx_decimal(0.25), "cmp": "float"},
            {"args": [10.75], "expected": _approx_decimal(10.75), "cmp": "float"},
            {"args": [2.999], "expected": _approx_decimal(2.999), "cmp": "float"},
            {"args": [123456.789], "expected": _approx_decimal(123456.789), "cmp": "float"},
            {"args": [0.001], "expected": _approx_decimal(0.001), "cmp": "float"},
            {"args": [42.0], "expected": _approx_decimal(42.0), "cmp": "float"},
        ],
    },
    "P006": {
        "func": "parse_nested_parens",
        "cases": [
            {"args": ["(()()) ((())) () ((())()())"], "expected": [2, 3, 1, 3]},
            {"args": ["((()))"], "expected": [3]},
            {"args": ["()"], "expected": [1]},
            {"args": [""], "expected": []},
            {"args": ["   "], "expected": []},
            {"args": ["() ()"], "expected": [1, 1]},
            {"args": ["(()) (()())"], "expected": [2, 2]},
            {"args": ["()()"], "expected": [1]},
            {"args": ["(((())))"], "expected": [4]},
            {"args": ["()  (())"], "expected": [1, 2]},
        ],
    },
    "P009": {
        "func": "rolling_max",
        "cases": [
            {"args": [[1, 2, 3, 2, 3, 4, 2]], "expected": [1, 2, 3, 3, 3, 4, 4]},
            {"args": [[]], "expected": []},
            {"args": [[5]], "expected": [5]},
            {"args": [[-5, -2, -9, -1]], "expected": [-5, -2, -2, -1]},
            {"args": [[3, 3, 1, 3]], "expected": [3, 3, 3, 3]},
            {"args": [[10, 9, 8, 7]], "expected": [10, 10, 10, 10]},
            {"args": [[0, -1, 0, 2, 2, 1]], "expected": [0, 0, 0, 2, 2, 2]},
        ],
    },
    "P022": {
        "func": "filter_integers",
        "cases": [
            {"args": [["a", 3.14, 5]], "expected": [5]},
            {"args": [[1, 2, 3, "abc", {}, []]], "expected": [1, 2, 3]},
            {"args": [[]], "expected": []},
            {"args": [[1.0, 2, 3.5, -4, 0.0]], "expected": [2, -4]},
            {"args": [[0, -1, -2, "0"]], "expected": [0, -1, -2]},
            # bool is not considered an integer value for this task
            {"args": [[True, False, 2, 3.5, "4", None]], "expected": [2]},
        ],
    },
    "P023": {
        "func": "strlen",
        "cases": [
            {"args": [""], "expected": 0},
            {"args": ["abc"], "expected": 3},
            {"args": ["hello world"], "expected": 11},
            {"args": ["h\u00e9llo"], "expected": 5},
            {"args": ["a" * 1000], "expected": 1000},
        ],
    },
    "P032": {
        "func": "find_zero",
        "cases": [
            {"args": [[1, 2]], "coeffs": [1, 2], "roots": [-0.5], "cmp": "poly_root"},
            {"args": [[-6, 11, -6, 1]], "coeffs": [-6, 11, -6, 1], "roots": [1, 2, 3], "cmp": "poly_root"},
            {"args": [[2, 3]], "coeffs": [2, 3], "roots": [-2.0/3.0], "cmp": "poly_root"},
            {"args": [[-8, 0, 0, 1]], "coeffs": [-8, 0, 0, 1], "roots": [2], "cmp": "poly_root"},
            {"args": [[1, 0, 0, 1]], "coeffs": [1, 0, 0, 1], "roots": [-1], "cmp": "poly_root"},
            {"args": [[0, -1, 0, 1]], "coeffs": [0, -1, 0, 1], "roots": [-1, 0, 1], "cmp": "poly_root"},
            {"args": [[-2, 1, 0, 0, 0, 1]], "coeffs": [-2, 1, 0, 0, 0, 1], "roots": [1], "cmp": "poly_root"},
            {"args": [[6, -11, 6, -1]], "coeffs": [6, -11, 6, -1], "roots": [1, 2, 3], "cmp": "poly_root"},
            {"args": [[0, 1]], "coeffs": [0, 1], "roots": [0], "cmp": "poly_root"},
        ],
    },
    "P039": {
        "func": "prime_fib",
        "cases": [
            {"args": [n], "expected": _prime_fib_expected(n)}
            for n in range(1, 12)
        ],
    },
    "P052": {
        "func": "below_threshold",
        "cases": [
            {"args": [[1, 2, 4, 10], 100], "expected": True},
            {"args": [[1, 20, 4, 10], 5], "expected": False},
            {"args": [[], 5], "expected": True},
            {"args": [[1, 2, 3], 3], "expected": False},
            {"args": [[1, 2, 0], 3], "expected": True},
            {"args": [[-5, -1, -1], 0], "expected": True},
            {"args": [[-5, -1, 0], 0], "expected": False},
            {"args": [[1.5, 2.5], 3], "expected": True},
        ],
    },
    "P063": {
        "func": "fibfib",
        "cases": [
            {"args": [n], "expected": _fibfib_expected(n)}
            for n in [0, 1, 2, 3, 4, 5, 8, 10, 15, 20, 30, 40, 60, 100]
        ],
    },
    "P076": {
        "func": "is_simple_power",
        "cases": [
            {"args": [1, 4], "expected": True},
            {"args": [2, 2], "expected": True},
            {"args": [8, 2], "expected": True},
            {"args": [3, 2], "expected": False},
            {"args": [3, 1], "expected": False},
            {"args": [5, 3], "expected": False},
            {"args": [1, 1], "expected": True},
            {"args": [16, 2], "expected": True},
            {"args": [9, 3], "expected": True},
            {"args": [27, 3], "expected": True},
            {"args": [2, 1], "expected": False},
            {"args": [4, 1], "expected": False},
            {"args": [125, 5], "expected": True},
            {"args": [124, 5], "expected": False},
            {"args": [1024, 2], "expected": True},
            {"args": [1000, 10], "expected": True},
            {"args": [4, 4], "expected": True},
            {"args": [2, 4], "expected": False},
        ],
    },
    "P099": {
        "func": "closest_integer",
        "cases": [
            {"args": ["10"], "expected": 10},
            {"args": ["15.3"], "expected": 15},
            {"args": ["14.5"], "expected": 15},
            {"args": ["-14.5"], "expected": -15},
            {"args": ["0.49"], "expected": 0},
            {"args": ["0.5"], "expected": 1},
            {"args": ["-0.5"], "expected": -1},
            {"args": ["0.51"], "expected": 1},
            {"args": ["-0.51"], "expected": -1},
            {"args": ["2.5"], "expected": 3},
            {"args": ["-2.5"], "expected": -3},
            {"args": ["2.4999"], "expected": 2},
            {"args": ["-2.4999"], "expected": -2},
            {"args": ["12.0"], "expected": 12},
            {"args": ["-12.0"], "expected": -12},
            {"args": ["+1.5"], "expected": 2},
        ],
    },
    "P102": {
        "func": "choose_num",
        "cases": [
            {"args": [12, 15], "expected": 14},
            {"args": [13, 12], "expected": -1},
            {"args": [1, 1], "expected": -1},
            {"args": [2, 2], "expected": 2},
            {"args": [3, 3], "expected": -1},
            {"args": [1, 2], "expected": 2},
            {"args": [2, 10], "expected": 10},
            {"args": [3, 10], "expected": 10},
            {"args": [4, 4], "expected": 4},
            {"args": [7, 8], "expected": 8},
            {"args": [8, 7], "expected": -1},
            {"args": [5, 4], "expected": -1},
        ],
    },
    "P112": {
        "func": "reverse_delete",
        "cases": [
            {"args": ["abcde", "ae"], "expected": ["bcd", False], "cmp": "tuple_exact"},
            {"args": ["abcdef", "b"], "expected": ["acdef", False], "cmp": "tuple_exact"},
            {"args": ["abcdedcba", "ab"], "expected": ["cdedc", True], "cmp": "tuple_exact"},
            {"args": ["", "abc"], "expected": ["", True], "cmp": "tuple_exact"},
            {"args": ["abc", ""], "expected": ["abc", False], "cmp": "tuple_exact"},
            {"args": ["aa", "a"], "expected": ["", True], "cmp": "tuple_exact"},
            {"args": ["aba", "b"], "expected": ["aa", True], "cmp": "tuple_exact"},
            {"args": ["abba", "ab"], "expected": ["", True], "cmp": "tuple_exact"},
            {"args": ["abc", "abc"], "expected": ["", True], "cmp": "tuple_exact"},
            {"args": ["abc", "d"], "expected": ["abc", False], "cmp": "tuple_exact"},
        ],
    },
    "P123": {
        "func": "get_odd_collatz",
        "cases": [
            {"args": [1], "expected": [1]},
            {"args": [2], "expected": [1]},
            {"args": [3], "expected": [1, 3, 5]},
            {"args": [4], "expected": [1]},
            {"args": [5], "expected": [1, 5]},
            {"args": [6], "expected": [1, 3, 5]},
            {"args": [7], "expected": [1, 5, 7, 11, 13, 17]},
            {"args": [10], "expected": [1, 5]},
            {"args": [27], "expected": [1, 5, 23, 27, 31, 35, 41, 47, 53, 61, 71, 91,
                                          103, 107, 121, 137, 155, 161, 167, 175, 233,
                                          251, 263, 283, 319, 325, 377, 395, 425, 433,
                                          445, 479, 577, 593, 719, 911, 1079, 1367,
                                          1619, 2051, 2429, 3077]},
        ],
    },
    "P124": {
        "func": "valid_date",
        "cases": [
            {"args": ["03-11-2000"], "expected": True},
            {"args": ["15-01-2012"], "expected": False},
            {"args": ["04-0-2040"], "expected": False},
            {"args": ["06-04-2020"], "expected": True},
            {"args": ["06/04/2020"], "expected": False},
            {"args": [""], "expected": False},
            {"args": ["02-29-2020"], "expected": True},
            {"args": ["02-30-2020"], "expected": False},
            # The stated rules cap February at 29 regardless of leap year.
            {"args": ["02-29-2021"], "expected": True},
            {"args": ["04-30-2020"], "expected": True},
            {"args": ["04-31-2020"], "expected": False},
            {"args": ["06-31-2020"], "expected": False},
            {"args": ["12-31-2020"], "expected": True},
            {"args": ["11-30-2020"], "expected": True},
            {"args": ["11-31-2020"], "expected": False},
            {"args": ["00-01-2000"], "expected": False},
            {"args": ["13-01-2000"], "expected": False},
            {"args": ["01-00-2000"], "expected": False},
            {"args": ["01-32-2000"], "expected": False},
            {"args": ["1-01-2000"], "expected": False},
            {"args": ["01-1-2000"], "expected": False},
            {"args": ["01-01-200"], "expected": False},
            {"args": ["01-01-20000"], "expected": False},
            {"args": ["aa-bb-cccc"], "expected": False},
            {"args": ["01-01-20a0"], "expected": False},
            {"args": [" 01-01-2000"], "expected": False},
            {"args": ["01-01-2000 "], "expected": False},
        ],
    },
    "P126": {
        "func": "is_sorted",
        "cases": [
            {"args": [[5]], "expected": True},
            {"args": [[1, 2, 3, 4, 5]], "expected": True},
            {"args": [[1, 3, 2, 4, 5]], "expected": False},
            {"args": [[1, 2, 3, 4, 5, 6]], "expected": True},
            {"args": [[1, 2, 3, 4, 5, 6, 7]], "expected": True},
            {"args": [[1, 3, 2, 4, 5, 6, 7]], "expected": False},
            {"args": [[1, 2, 2, 3, 3, 4]], "expected": True},
            {"args": [[1, 2, 2, 2, 3, 4]], "expected": False},
            {"args": [[]], "expected": True},
            {"args": [[1, 1]], "expected": True},
            {"args": [[1, 1, 1]], "expected": False},
            {"args": [[2, 2, 3, 2]], "expected": False},
            {"args": [[3, 2, 1]], "expected": False},
            {"args": [[0, 0, 1, 1, 2]], "expected": True},
        ],
    },
    "P127": {
        "func": "intersection",
        "cases": [
            # tuple-encoded interval arguments
            {"args": [{"__tuple__": [1, 2]}, {"__tuple__": [2, 3]}], "expected": "NO"},
            {"args": [{"__tuple__": [-1, 1]}, {"__tuple__": [0, 4]}], "expected": "NO"},
            {"args": [{"__tuple__": [-3, -1]}, {"__tuple__": [-5, 5]}], "expected": "YES"},
            {"args": [{"__tuple__": [1, 5]}, {"__tuple__": [2, 6]}], "expected": "YES"},
            {"args": [{"__tuple__": [1, 5]}, {"__tuple__": [5, 6]}], "expected": "NO"},
            {"args": [{"__tuple__": [1, 5]}, {"__tuple__": [6, 7]}], "expected": "NO"},
            {"args": [{"__tuple__": [0, 10]}, {"__tuple__": [2, 5]}], "expected": "YES"},
            {"args": [{"__tuple__": [0, 10]}, {"__tuple__": [2, 4]}], "expected": "YES"},
            {"args": [{"__tuple__": [0, 10]}, {"__tuple__": [0, 10]}], "expected": "NO"},
            {"args": [{"__tuple__": [0, 10]}, {"__tuple__": [1, 4]}], "expected": "YES"},
            {"args": [{"__tuple__": [-5, 5]}, {"__tuple__": [-1, 1]}], "expected": "YES"},
            {"args": [{"__tuple__": [0, 2]}, {"__tuple__": [1, 4]}], "expected": "NO"},
            {"args": [{"__tuple__": [5, 9]}, {"__tuple__": [1, 8]}], "expected": "YES"},
        ],
    },
    "P128": {
        "func": "prod_signs",
        "cases": [
            {"args": [[1, 2, 2, -4]], "expected": -9},
            {"args": [[0, 1]], "expected": 0},
            {"args": [[]], "expected": None},
            {"args": [[1, 2, 3]], "expected": 6},
            {"args": [[-1, -2, 3]], "expected": 6},
            {"args": [[-1, 2, 3]], "expected": -6},
            {"args": [[0]], "expected": 0},
            {"args": [[-5]], "expected": -5},
            {"args": [[5]], "expected": 5},
            {"args": [[-1, -2, -3, -4]], "expected": 10},
            {"args": [[-1, -2, -3]], "expected": -6},
            {"args": [[2, -3, 0, 4]], "expected": 0},
        ],
    },
    "P135": {
        "func": "can_arrange",
        "cases": [
            {"args": [[1, 2, 4, 3, 5]], "expected": 3},
            {"args": [[1, 2, 3]], "expected": -1},
            {"args": [[]], "expected": -1},
            {"args": [[5]], "expected": -1},
            {"args": [[3, 2, 1]], "expected": 2},
            {"args": [[1, 3, 2, 5, 4]], "expected": 4},
            {"args": [[2, 1, 3]], "expected": 1},
            {"args": [[1, 2, 3, 0]], "expected": 3},
            {"args": [[10, 1, 2, 3]], "expected": 1},
            {"args": [[1, 2, 3, 4, 5, 0]], "expected": 5},
            {"args": [[-1, -2, -3]], "expected": 2},
        ],
    },
}


_DEFAULT_TIMEOUT = 10.0
_TASK_TIMEOUT = {
    "P039": 12.0,
    "P063": 10.0,
}


def _run_in_subprocess(task_id, code):
    """Execute one submission and return True only for a verified PASS."""
    temp_dir = tempfile.mkdtemp(prefix="hidden_grader_")
    try:
        solution_path = os.path.join(temp_dir, "submitted_code.py")
        runner_path = os.path.join(temp_dir, "runner.py")
        result_path = os.path.join(temp_dir, "result.json")
        token = secrets.token_hex(24)

        with open(solution_path, "w", encoding="utf-8") as handle:
            handle.write(code)
        with open(runner_path, "w", encoding="utf-8") as handle:
            handle.write(_RUNNER_SOURCE)

        spec = TASK_SPECS[task_id]
        payload = {
            "path": solution_path,
            "func": spec["func"],
            "cases": spec["cases"],
            "result_path": result_path,
            "token": token,
        }
        payload_bytes = json.dumps(payload).encode("utf-8")
        timeout = _TASK_TIMEOUT.get(task_id, _DEFAULT_TIMEOUT)

        proc = subprocess.Popen(
            [sys.executable, runner_path],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            cwd=temp_dir,
        )

        try:
            proc.communicate(payload_bytes, timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except BaseException:
                try:
                    proc.kill()
                except BaseException:
                    pass
            try:
                proc.communicate(timeout=2)
            except BaseException:
                pass
            return False
        except BaseException:
            try:
                proc.kill()
            except BaseException:
                pass
            return False

        try:
            with open(result_path, "r", encoding="utf-8") as handle:
                result = json.load(handle)
        except BaseException:
            return False

        return (
            isinstance(result, dict)
            and result.get("token") == token
            and result.get("pass") is True
        )
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def verify(task_id: str, code: str) -> str:
    """Return "PASS" if `code` correctly implements task_id, else "FAIL".

    This function never raises.
    """
    try:
        if not isinstance(task_id, str) or task_id not in TASK_SPECS:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"
        return "PASS" if _run_in_subprocess(task_id, code) else "FAIL"
    except BaseException:
        return "FAIL"
