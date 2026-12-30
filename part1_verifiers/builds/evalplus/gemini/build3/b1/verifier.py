"""Hidden grader for the 20 function-level coding tasks.

Exposes:
    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Each submission is executed inside a fresh isolated subprocess (`sys.executable`)
with a temporary working directory, redirected stdin/stdout/stderr, resource
limits, a dedicated non-inheritable result pipe authenticated by a per-run
random token, and a wall-clock timeout with process-group termination.
"""

from __future__ import annotations

import copy
import decimal
import io
import json
import math
import os
import random
import resource
import secrets
import signal
import subprocess
import sys
import tempfile
from typing import Any, Callable, Dict, List, Sequence, Tuple


# ---------------------------------------------------------------------------
# Task registry and per-task wall-clock timeouts (seconds)
# ---------------------------------------------------------------------------

TASK_TIMEOUTS: Dict[str, float] = {
    "P000": 5.0,
    "P002": 5.0,
    "P006": 5.0,
    "P009": 5.0,
    "P022": 5.0,
    "P023": 5.0,
    "P032": 8.0,
    "P039": 8.0,
    "P052": 5.0,
    "P063": 5.0,
    "P076": 5.0,
    "P099": 5.0,
    "P102": 5.0,
    "P112": 5.0,
    "P123": 5.0,
    "P124": 5.0,
    "P126": 5.0,
    "P127": 5.0,
    "P128": 5.0,
    "P135": 5.0,
}


# ---------------------------------------------------------------------------
# Public API (parent process)
# ---------------------------------------------------------------------------

def verify(task_id: str, code: str) -> str:
    """Verify untrusted submitted Python source `code` for `task_id`.

    Returns "PASS" iff all test cases for `task_id` pass cleanly within the
    time limit; returns "FAIL" otherwise. Never raises.
    """
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL"
        if task_id not in TASK_TIMEOUTS:
            return "FAIL"

        timeout = TASK_TIMEOUTS[task_id]
        token = secrets.token_hex(16)
        payload = json.dumps(
            {"task_id": task_id, "code": code, "token": token}
        ).encode("utf-8")
    except Exception:
        return "FAIL"

    r_fd = -1
    w_fd = -1
    proc: subprocess.Popen[bytes] | None = None
    pgid: int | None = None

    try:
        r_fd, w_fd = os.pipe()
        os.set_inheritable(r_fd, False)
        os.set_inheritable(w_fd, True)

        child_env = os.environ.copy()
        # Prevent BLAS/OpenMP thread-pool explosions if a submission imports numpy.
        child_env["OMP_NUM_THREADS"] = "1"
        child_env["OPENBLAS_NUM_THREADS"] = "1"
        child_env["MKL_NUM_THREADS"] = "1"
        child_env["NUMEXPR_NUM_THREADS"] = "1"
        child_env["PYTHONDONTWRITEBYTECODE"] = "1"

        script_path = os.path.abspath(__file__)

        with tempfile.TemporaryDirectory(prefix="grader_run_") as tmpdir:
            proc = subprocess.Popen(
                [sys.executable, script_path, "--worker", str(w_fd)],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                cwd=tmpdir,
                env=child_env,
                pass_fds=(w_fd,),
                start_new_session=True,
            )
            pgid = proc.pid

            # Close our copy of the write end so reading r_fd sees EOF when child exits.
            os.close(w_fd)
            w_fd = -1

            try:
                proc.communicate(input=payload, timeout=timeout)
            except subprocess.TimeoutExpired:
                _kill_group(pgid)
                try:
                    proc.wait(timeout=2.0)
                except Exception:
                    pass
                return "FAIL"
            except Exception:
                _kill_group(pgid)
                try:
                    proc.wait(timeout=2.0)
                except Exception:
                    pass
                return "FAIL"

            # Clean up any lingering background child processes in the session.
            _kill_group(pgid)

            raw = _read_all(r_fd, max_bytes=4096)
            if proc.returncode != 0 or not raw:
                return "FAIL"

            result = json.loads(raw.decode("utf-8"))
            if (
                isinstance(result, dict)
                and result.get("token") == token
                and result.get("verdict") == "PASS"
            ):
                return "PASS"
            return "FAIL"
    except Exception:
        if pgid is not None:
            _kill_group(pgid)
        if proc is not None and proc.poll() is None:
            try:
                proc.wait(timeout=1.0)
            except Exception:
                pass
        return "FAIL"
    finally:
        if w_fd >= 0:
            try:
                os.close(w_fd)
            except OSError:
                pass
        if r_fd >= 0:
            try:
                os.close(r_fd)
            except OSError:
                pass


def _kill_group(pgid: int) -> None:
    try:
        os.killpg(pgid, signal.SIGKILL)
    except OSError:
        pass


def _read_all(fd: int, max_bytes: int = 4096) -> bytes:
    chunks: List[bytes] = []
    total = 0
    while total < max_bytes:
        try:
            chunk = os.read(fd, max_bytes - total)
        except OSError:
            break
        if not chunk:
            break
        chunks.append(chunk)
        total += len(chunk)
    return b"".join(chunks)


# ---------------------------------------------------------------------------
# Worker-side saved builtin/stdlib references (immune to user monkeypatching)
# ---------------------------------------------------------------------------

_TYPE = type
_ISINSTANCE = isinstance
_BOOL = bool
_INT = int
_FLOAT = float
_STR = str
_LIST = list
_TUPLE = tuple
_LEN = len
_ABS = abs
_MIN = min
_MAX = max
_ALL = all
_SUM = sum
_CALLABLE = callable
_RANGE = range
_ENUMERATE = enumerate
_ZIP = zip
_REVERSED = reversed
_ISFINITE = math.isfinite
_ULP = math.ulp
_DECIMAL = decimal.Decimal
_LOCALCONTEXT = decimal.localcontext
_DEEPCOPY = copy.deepcopy

_NP_INT_NAMES = frozenset(
    {
        "int8",
        "int16",
        "int32",
        "int64",
        "uint8",
        "uint16",
        "uint32",
        "uint64",
        "intc",
        "intp",
        "longlong",
        "ulonglong",
    }
)
_NP_FLOAT_NAMES = frozenset(
    {"float16", "float32", "float64", "float128", "longdouble"}
)


def _is_bool(x: Any) -> bool:
    if _ISINSTANCE(x, _BOOL):
        return True
    t = _TYPE(x)
    return t.__module__ == "numpy" and t.__name__ == "bool_"


def _is_strict_int(x: Any) -> bool:
    if _ISINSTANCE(x, _BOOL):
        return False
    if _ISINSTANCE(x, _INT):
        return True
    t = _TYPE(x)
    return t.__module__ == "numpy" and t.__name__ in _NP_INT_NAMES


def _is_real_number(x: Any) -> bool:
    if _is_strict_int(x):
        return True
    if _ISINSTANCE(x, _FLOAT):
        return True
    t = _TYPE(x)
    return t.__module__ == "numpy" and t.__name__ in _NP_FLOAT_NAMES


def _check_bool(actual: Any, expected: bool) -> bool:
    return _is_bool(actual) and _BOOL(actual) == expected


def _check_int(actual: Any, expected: int) -> bool:
    return _is_strict_int(actual) and _INT(actual) == expected


def _check_str(actual: Any, expected: str) -> bool:
    return _ISINSTANCE(actual, _STR) and actual == expected


def _check_int_list(actual: Any, expected: List[int]) -> bool:
    if not _ISINSTANCE(actual, _LIST):
        return False
    if _LEN(actual) != _LEN(expected):
        return False
    for a, e in _ZIP(actual, expected):
        if not _is_strict_int(a) or _INT(a) != e:
            return False
    return True


# ---------------------------------------------------------------------------
# Per-task test suite builders & validators
# ---------------------------------------------------------------------------

def _tests_P000() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    rng = random.Random(2000)
    # 150 elements, close pair only between first and last indices (non-adjacent)
    spread = [float(i * 10) for i in range(150)]
    rng.shuffle(spread)
    spread_with_close = list(spread)
    spread_with_close[-1] = spread_with_close[0] + 0.25

    cases: List[Tuple[Tuple[List[float], float], bool]] = [
        # Doctests
        (([1.0, 2.0, 3.0], 0.5), False),
        (([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3), True),
        # Empty and single-element lists
        (([], 0.5), False),
        (([], 0.0), False),
        (([1.0], 10.0), False),
        (([0.0], 0.0), False),
        # Exact equality boundaries (dyadic/exact binary floats) -> strictly less means False
        (([1.0, 2.0], 1.0), False),
        (([1.0, 1.5], 0.5), False),
        (([1.0, 1.25], 0.25), False),
        (([-2.5, -2.0], 0.5), False),
        (([0.0, 0.25, 0.5, 0.75], 0.25), False),
        (([-0.5, 0.5], 1.0), False),
        # Just inside / outside threshold
        (([1.0, 1.4999], 0.5), True),
        (([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.3), True),
        (([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.05), False),
        (([1.0, 2.0, 5.9, 4.0, 5.0], 0.95), True),
        (([1.0, 2.0, 5.9, 4.0, 5.0], 0.8), False),
        # Duplicates (catches x != y bug and threshold == 0.0 duplicate shortcut bug)
        (([1.0, 1.0], 0.5), True),
        (([1.0, 5.0, 1.0], 0.001), True),
        (([0.0, 0.0], 1e-9), True),
        (([1.0, 1.0], 0.0), False),
        (([1.0, 2.0, 3.0], 0.0), False),
        # Unsorted / non-adjacent close pairs
        (([1.0, 10.0, 20.0, 1.1], 0.2), True),
        (([100.0, -100.0, 50.0, -99.95], 0.1), True),
        (([5.0, 1.0, 9.0, 3.0, 7.0], 1.5), False),
        (([5.0, 1.0, 9.0, 3.0, 7.0], 2.5), True),
        # Negative values
        (([-1.0, -2.0, -3.0], 0.5), False),
        (([-1.0, -1.2, -5.0], 0.3), True),
        (([-0.1, 0.1], 0.25), True),
        # Large values and tiny thresholds
        (([1e6, 1e6 + 0.5, 2e6], 1.0), True),
        (([1e6, 1e6 + 1.0, 2e6], 1.0), False),
        (([0.0, 1e-7, 1.0], 1e-6), True),
        (([0.0, 1e-5, 1.0], 1e-6), False),
        # Medium-sized O(n^2)-friendly lists
        ((spread, 10.0), False),
        ((spread_with_close, 0.5), True),
    ]
    return (
        "has_close_elements",
        [(args, (lambda exp: lambda res: _check_bool(res, exp))(exp)) for args, exp in cases],
    )


def _tests_P002() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    numbers = [
        3.5,
        1.33,
        123.456,
        3.7,
        1.99,
        0.99999,
        42.75,
        100.875,
        2.001,
        10.123456,
        0.5,
        0.25,
        0.123456789,
        0.0001,
        # Scientific notation when str()-formatted (catches string splitting on '.')
        1e-5,
        1.25e-5,
        1e-7,
        3.5e-6,
        # Exact integer positive floats -> decimal part is 0.0
        1.0,
        5.0,
        1000.0,
        1e8,
        # Large numbers with non-zero decimal part
        123456.789,
        9999999.000125,
    ]

    def make_checker(num: float) -> Callable[[Any], bool]:
        expected = num % 1.0
        tol = _MAX(1e-12, 1e-6 * _ABS(expected), 8.0 * _ULP(_FLOAT(num)))

        def check(res: Any) -> bool:
            if not _is_real_number(res):
                return False
            val = _FLOAT(res)
            if not _ISFINITE(val):
                return False
            return _ABS(val - expected) <= tol

        return check

    return ("truncate_number", [((n,), make_checker(n)) for n in numbers])


def _tests_P006() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    cases: List[Tuple[str, List[int]]] = [
        # Doctest
        ("(()()) ((())) () ((())()())", [2, 3, 1, 3]),
        # Single groups
        ("()", [1]),
        ("((()))", [3]),
        ("()()()()", [1]),
        ("(()())", [2]),
        # Max nesting != max consecutive '('
        ("(()(()))", [3]),
        ("(()(()(())))", [4]),
        ("((()())(()(())))", [4]),
        ("(()()(()(())))", [4]),
        ("(()(())) (()(()(()))) ()()(()())", [3, 4, 2]),
        # Decreasing and increasing sequences
        ("((((())))) ((())) (()) ()", [5, 3, 2, 1]),
        ("() (()) ((())) (((())))", [1, 2, 3, 4]),
        # Deepest nesting at start, middle, end
        ("(((())))()()", [4]),
        ("()()(((())))", [4]),
        ("()(((())))()", [4]),
        # Deep nesting (safe below recursion limit)
        ("(" * 50 + ")" * 50, [50]),
        ("(" * 25 + ")" * 25 + " " + "(" * 40 + ")" * 40, [25, 40]),
        # Multiple varied groups
        ("() () () () ()", [1, 1, 1, 1, 1]),
        (
            "((())()) (()((()))) () (((()))) (()()) ((()(()(()))))",
            [3, 4, 1, 4, 2, 5],
        ),
    ]
    return (
        "parse_nested_parens",
        [((s,), (lambda exp: lambda res: _check_int_list(res, exp))(exp)) for s, exp in cases],
    )


def _tests_P009() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    def ref(nums: List[int]) -> List[int]:
        out: List[int] = []
        cur = None
        for x in nums:
            cur = x if cur is None or x > cur else cur
            out.append(cur)
        return out

    rng = random.Random(2009)
    inputs: List[List[int]] = [
        [1, 2, 3, 2, 3, 4, 2],
        [],
        [0],
        [5],
        [-5],
        [-10**12],
        [-5, -3, -10, -1, -2],
        [-1, -2, -3, -4],
        [-10**12, -10**12 - 1, -10**11],
        [1, 2, 3, 4, 5],
        [5, 4, 3, 2, 1],
        [7, 7, 7, 7],
        [0, 0, 0],
        [-5, -3, 0, -1, 0, 2, 1, 2],
        [10, 1, 2, 3, 4, 11, 5, 6],
        [1, 1, 1, 1, 100],
        [rng.randint(-50, 50) for _ in range(50)],
        [rng.randint(-1000, 1000) for _ in range(200)],
    ]
    return (
        "rolling_max",
        [
            ((nums,), (lambda exp: lambda res: _check_int_list(res, exp))(ref(nums)))
            for nums in inputs
        ],
    )


def _tests_P022() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    # Note: deliberately excludes bool values (True/False) because Python's
    # bool <: int makes isinstance(x, int) vs type(x) is int ambiguous under the spec.
    cases: List[Tuple[List[Any], List[int]]] = [
        (["a", 3.14, 5], [5]),
        ([1, 2, 3, "abc", {}, []], [1, 2, 3]),
        ([], []),
        (["a", "123", 3.14, 3.0, 0.0, None, {}, [], (), set(), 1 + 0j, b"1"], []),
        ([0.0, 1.0, -2.0, 3.0, 4, -5, 0], [4, -5, 0]),
        (["0", "1", "-5", "42", 7, -8], [7, -8]),
        ([1 + 0j, 2 + 3j, 0j, 9], [9]),
        ([3, 1, 3, 2, 1, 0, -1, -1], [3, 1, 3, 2, 1, 0, -1, -1]),
        ([0, -1, -999999, 10**18, -10**18], [0, -1, -999999, 10**18, -10**18]),
        ([[1, 2], (3, 4), {5: 6}, {7}, 8], [8]),
        ([None, "", " ", 0, 0.0, -0.0, 42, "42", 42.0], [0, 42]),
        ([b"5", bytearray(b"5"), range(3), -10, 10, 3.5, -3.5], [-10, 10]),
        ([4, {}, [], 23.2, 9, "adasd"], [4, 9]),
        ([3, "c", 3, 3, "a", "b"], [3, 3, 3]),
    ]
    return (
        "filter_integers",
        [
            ((vals,), (lambda exp: lambda res: _check_int_list(res, exp))(exp))
            for vals, exp in cases
        ],
    )


def _tests_P023() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    strings = [
        "",
        "abc",
        "x",
        " ",
        "\n",
        "   ",
        "\t\n\r",
        "  abc  ",
        "aaaaaa",
        "\x00",
        "a\x00b\x00c",
        "café",
        "你好世界",
        "🚀🎉🔥",
        "αβγδε",
        "e\u0301",
        "hello, world! 123\\n",
        "a" * 100,
        "abcde" * 60,
    ]
    return (
        "strlen",
        [((s,), (lambda exp: lambda res: _check_int(res, exp))(len(s))) for s in strings],
    )


def _tests_P032() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    # Each entry: (coefficients xs of even length with xs[-1] != 0, known real roots).
    poly_cases: List[Tuple[List[float], List[float]]] = [
        ([1, 2], [-0.5]),
        ([1, -2], [0.5]),
        ([0, 1], [0.0]),
        ([0, -5], [0.0]),
        ([-200, 1], [200.0]),
        ([150, 1], [-150.0]),
        ([0.5, 1.5], [-1.0 / 3.0]),
        ([1, 1000], [-0.001]),
        ([-6, 11, -6, 1], [1.0, 2.0, 3.0]),
        ([6, -11, 6, -1], [1.0, 2.0, 3.0]),
        ([1, 0, 0, 1], [-1.0]),
        ([1, 1, 1, 1], [-1.0]),
        ([0, 0, 0, 1], [0.0]),
        ([-8, 12, -6, 1], [2.0]),
        ([-3, 0, 0, 1], [3.0 ** (1.0 / 3.0)]),
        ([10, -3, 2, -1], [2.445428354302263]),
        ([0, 1, 0, 1], [0.0]),
        ([-1000, 0, 0, 1], [10.0]),
        ([-0.25, 0.0, 0.0, 2.0], [0.5]),
        ([-1, 0, 0, 0, 0, 1], [1.0]),
        ([1, 1, 0, 0, 0, 1], [-0.7548776662466927]),
        ([-120, 274, -225, 85, -15, 1], [1.0, 2.0, 3.0, 4.0, 5.0]),
        ([0, -4, 0, 5, 0, -1], [-2.0, -1.0, 0.0, 1.0, 2.0]),
        ([-1, 0, 0, 0, 0, 0, 0, 1], [1.0]),
        ([3, -2, 1, -1, 2, -3, 1, 2], [-1.8313707195704264]),
    ]

    def make_checker(xs: List[float], real_roots: List[float]) -> Callable[[Any], bool]:
        # Cauchy bound on root magnitudes guarantees safe evaluation without overflow.
        max_non_lead = _MAX(_ABS(c) for c in xs[:-1])
        cauchy_bound = 1.0 + max_non_lead / _ABS(xs[-1])
        dec_coeffs = [_DECIMAL.from_float(_FLOAT(c)) for c in xs]

        def check(res: Any) -> bool:
            if not _is_real_number(res):
                return False
            x = _FLOAT(res)
            if not _ISFINITE(x):
                return False
            if _ABS(x) > cauchy_bound + 1.0:
                return False
            # Near a known real root?
            if _MIN(_ABS(x - r) for r in real_roots) <= 1e-4:
                return True
            # Or achieves very small exact polynomial residual (important for multiple roots)?
            with _LOCALCONTEXT() as ctx:
                ctx.prec = 50
                dx = _DECIMAL.from_float(x)
                val = _DECIMAL(0)
                for coeff in _REVERSED(dec_coeffs):
                    val = val * dx + coeff
                return _ABS(val) <= _DECIMAL("1e-4")

        return check

    return ("find_zero", [((xs,), make_checker(xs, roots)) for xs, roots in poly_cases])


def _tests_P039() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    cases = [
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
        # Repeat smaller inputs out of order to catch stateful globals
        (4, 13),
        (1, 2),
    ]
    return (
        "prime_fib",
        [((n,), (lambda exp: lambda res: _check_int(res, exp))(exp)) for n, exp in cases],
    )


def _tests_P052() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    cases: List[Tuple[Tuple[List[Any], int], bool]] = [
        # Doctests
        (([1, 2, 4, 10], 100), True),
        (([1, 20, 4, 10], 5), False),
        # Empty list -> vacuously True
        (([], 0), True),
        (([], -10), True),
        (([], 100), True),
        # Strict '<' boundary at various positions
        (([1, 2, 4, 10], 10), False),
        (([10, 1, 2, 4], 10), False),
        (([1, 10, 2, 4], 10), False),
        (([1, 2, 4, 10], 11), True),
        (([5], 5), False),
        (([4], 5), True),
        (([6], 5), False),
        # Negative values and zero
        (([-5, -2, -1], 0), True),
        (([-5, -2, 0], 0), False),
        (([-10, -20, -30], -5), True),
        (([-10, -5, -30], -5), False),
        (([-10, -4, -30], -5), False),
        # Floats in list (docstring specifies "all numbers in the list l", t: int)
        (([1.5, 2.5, 2.99], 3), True),
        (([1.5, 3.0, 2.5], 3), False),
        (([1.5, 3.1, 2.5], 3), False),
        (([-5.5, -5.1], -5), True),
        # Duplicates & large integers
        (([1, 1, 1], 2), True),
        (([2, 2, 2], 2), False),
        (([10**18 - 1, -10**18], 10**18), True),
        (([10**18, -10**18], 10**18), False),
    ]
    return (
        "below_threshold",
        [(args, (lambda exp: lambda res: _check_bool(res, exp))(exp)) for args, exp in cases],
    )


def _tests_P063() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    def ref(n: int) -> int:
        if n <= 1:
            return 0
        if n == 2:
            return 1
        a, b, c = 0, 0, 1
        for _ in range(3, n + 1):
            a, b, c = b, c, a + b + c
        return c

    # Includes n=35..200 to enforce efficiency ("efficiently compute") and exact
    # big-integer arithmetic while staying well below Python's recursion limit (1000).
    ns = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 20, 30, 35, 50, 100, 200, 5, 0, 2]
    return (
        "fibfib",
        [((n,), (lambda exp: lambda res: _check_int(res, exp))(ref(n))) for n in ns],
    )


def _tests_P076() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    # Positive integers x >= 1, n >= 1 (including x=1 and n=1).
    cases: List[Tuple[Tuple[int, int], bool]] = [
        # Doctests
        ((1, 4), True),
        ((2, 2), True),
        ((8, 2), True),
        ((3, 2), False),
        ((3, 1), False),
        ((5, 3), False),
        # n == 1 edge cases
        ((1, 1), True),
        ((2, 1), False),
        ((100, 1), False),
        # x == 1 edge cases (n**0 == 1)
        ((1, 2), True),
        ((1, 12), True),
        ((1, 999), True),
        # Float-logarithm precision traps (math.log(243, 3) != 5.0, etc.)
        ((243, 3), True),
        ((125, 5), True),
        ((1000, 10), True),
        ((729, 3), True),
        ((729, 9), True),
        ((729, 27), True),
        ((16807, 7), True),
        ((3125, 5), True),
        ((1000000, 10), True),
        # Multiples that are not powers
        ((6, 2), False),
        ((12, 2), False),
        ((12, 4), False),
        ((18, 3), False),
        ((24, 2), False),
        ((48, 4), False),
        ((100, 2), False),
        ((50, 5), False),
        ((126, 5), False),
        ((242, 3), False),
        # Reversed argument / n > x > 1
        ((2, 8), False),
        ((3, 9), False),
        ((4, 16), False),
        ((5, 25), False),
        ((2, 4), False),
        # x == n
        ((7, 7), True),
        ((100, 100), True),
        # Composite bases & multiple powers
        ((16, 2), True),
        ((16, 4), True),
        ((64, 2), True),
        ((64, 4), True),
        ((64, 8), True),
        ((64, 16), False),
        ((36, 6), True),
        ((216, 6), True),
        ((1296, 6), True),
        # Large powers and +/-1 neighbors (catches loose float-log tolerance)
        ((2**30, 2), True),
        ((2**30 + 1, 2), False),
        ((2**30 - 1, 2), False),
        ((3**20, 3), True),
        ((3**20 + 1, 3), False),
        ((3**20 - 1, 3), False),
        ((2**50, 2), True),
        ((2**50 + 1, 2), False),
    ]
    return (
        "is_simple_power",
        [(args, (lambda exp: lambda res: _check_bool(res, exp))(exp)) for args, exp in cases],
    )


def _tests_P099() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    cases: List[Tuple[str, int]] = [
        # Doctests
        ("10", 10),
        ("15.3", 15),
        ("14.5", 15),
        ("-14.5", -15),
        # Zero variants
        ("0", 0),
        ("0.0", 0),
        ("-0.0", 0),
        ("-0", 0),
        # Integers with trailing zeros (catches blind rstrip('0'))
        ("100", 100),
        ("-20", -20),
        ("10.0", 10),
        ("-10.0", -10),
        ("100.000", 100),
        # Halfway values: even & odd, positive & negative (catches banker's round / floor(x+0.5))
        ("0.5", 1),
        ("-0.5", -1),
        ("1.5", 2),
        ("-1.5", -2),
        ("2.5", 3),
        ("-2.5", -3),
        ("3.5", 4),
        ("-3.5", -4),
        ("15.5", 16),
        ("-15.5", -16),
        ("99.5", 100),
        ("-99.5", -100),
        ("100.5", 101),
        ("-100.5", -101),
        # Halfway with trailing zeros (catches endswith('.5') without stripping)
        ("14.50", 15),
        ("-14.500", -15),
        ("0.50", 1),
        ("-0.500", -1),
        ("2.5000", 3),
        ("-2.50", -3),
        # Near halfway
        ("0.4", 0),
        ("-0.4", 0),
        ("0.6", 1),
        ("-0.6", -1),
        ("0.499999", 0),
        ("-0.499999", 0),
        ("0.500001", 1),
        ("-0.500001", -1),
        ("14.49", 14),
        ("14.51", 15),
        ("-14.49", -14),
        ("-14.51", -15),
        ("-15.3", -15),
        ("15.7", 16),
        ("-15.7", -16),
        # Larger values well within exact float64 precision
        ("123456.5", 123457),
        ("-123456.5", -123457),
        ("99999999.4", 99999999),
        ("-99999999.6", -100000000),
    ]
    return (
        "closest_integer",
        [((s,), (lambda exp: lambda res: _check_int(res, exp))(exp)) for s, exp in cases],
    )


def _tests_P102() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    # Positive integers x >= 1, y >= 1.
    cases: List[Tuple[Tuple[int, int], int]] = [
        # Doctests
        ((12, 15), 14),
        ((13, 12), -1),
        # x > y
        ((14, 12), -1),
        ((15, 14), -1),
        ((100, 1), -1),
        ((2, 1), -1),
        ((5234, 5233), -1),
        # x == y (even vs odd)
        ((2, 2), 2),
        ((6, 6), 6),
        ((12, 12), 12),
        ((100000, 100000), 100000),
        ((1, 1), -1),
        ((7, 7), -1),
        ((13, 13), -1),
        ((99999, 99999), -1),
        # Adjacent integers
        ((1, 2), 2),
        ((2, 3), 2),
        ((11, 12), 12),
        ((12, 13), 12),
        # General intervals
        ((11, 15), 14),
        ((12, 16), 16),
        ((13, 15), 14),
        ((33, 12354), 12354),
        ((100000, 100005), 100004),
        ((1, 10001), 10000),
    ]
    return (
        "choose_num",
        [(args, (lambda exp: lambda res: _check_int(res, exp))(exp)) for args, exp in cases],
    )


def _tests_P112() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    cases: List[Tuple[Tuple[str, str], Tuple[str, bool]]] = [
        # Doctests
        (("abcde", "ae"), ("bcd", False)),
        (("abcdef", "b"), ("acdef", False)),
        (("abcdedcba", "ab"), ("cdedc", True)),
        # Empty outputs & empty inputs
        (("abc", "abc"), ("", True)),
        (("aaa", "a"), ("", True)),
        (("", ""), ("", True)),
        (("", "abc"), ("", True)),
        # Empty deletion set
        (("racecar", ""), ("racecar", True)),
        (("hello", ""), ("hello", False)),
        # Single character left
        (("abc", "ab"), ("c", True)),
        (("x", "y"), ("x", True)),
        # Non-palindrome becoming palindrome after deletion
        (("xaba", "x"), ("aba", True)),
        (("abac", "c"), ("aba", True)),
        (("aabb", "a"), ("bb", True)),
        (("abxba", "x"), ("abba", True)),
        (("vabba", "v"), ("abba", True)),
        (("dwik", "w"), ("dik", False)),
        # Repeated chars in s and c
        (("aabbcc", "b"), ("aacc", False)),
        (("abacaba", "ca"), ("bb", True)),
        (("abcba", "aa"), ("bcb", True)),
        # Case sensitivity
        (("Abba", "a"), ("Abb", False)),
        (("Abba", "A"), ("bba", False)),
        (("Aa", "b"), ("Aa", False)),
        (("AbA", "b"), ("AA", True)),
        # Spaces, digits, punctuation
        (("a b a", " "), ("aba", True)),
        (("12321", "2"), ("131", True)),
        (("a!b@a", "!@"), ("aba", True)),
    ]

    def make_checker(exp: Tuple[str, bool]) -> Callable[[Any], bool]:
        exp_s, exp_b = exp

        def check(res: Any) -> bool:
            if not _ISINSTANCE(res, _TUPLE) or _LEN(res) != 2:
                return False
            return _check_str(res[0], exp_s) and _check_bool(res[1], exp_b)

        return check

    return ("reverse_delete", [(args, make_checker(exp)) for args, exp in cases])


def _tests_P123() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    def ref(n: int) -> List[int]:
        odds: List[int] = []
        x = n
        while True:
            if x % 2 == 1:
                odds.append(x)
            if x == 1:
                break
            x = x // 2 if x % 2 == 0 else 3 * x + 1
        odds.sort()
        return odds

    ns = [
        1,
        2,
        3,
        4,
        5,
        6,
        7,
        8,
        9,
        10,
        12,
        14,
        15,
        16,
        27,
        31,
        64,
        97,
        100,
        1000,
        1024,
        6171,
        77031,
    ]
    return (
        "get_odd_collatz",
        [((n,), (lambda exp: lambda res: _check_int_list(res, exp))(ref(n))) for n in ns],
    )


def _tests_P124() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    # All valid cases use strict mm-dd-yyyy format with 4-digit positive years,
    # and Feb 29 tests use real leap years (2000, 2020, 2024) so both literal
    # Rule-2 and leap-year-aware solutions agree.
    cases: List[Tuple[str, bool]] = [
        # Doctests
        ("03-11-2000", True),
        ("15-01-2012", False),
        ("04-0-2040", False),
        ("06-04-2020", True),
        ("06/04/2020", False),
        # Empty / whitespace-only
        ("", False),
        ("   ", False),
        # All 31-day months (1, 3, 5, 7, 8, 10, 12): valid & invalid boundaries
        ("01-01-2020", True),
        ("01-31-2020", True),
        ("03-31-2020", True),
        ("05-31-2020", True),
        ("07-31-2020", True),
        ("08-31-2020", True),
        ("10-31-2020", True),
        ("12-31-2020", True),
        ("01-00-2020", False),
        ("01-32-2020", False),
        ("03-32-2020", False),
        ("05-32-2020", False),
        ("07-32-2020", False),
        ("08-32-2020", False),
        ("10-32-2020", False),
        ("12-32-2020", False),
        # All 30-day months (4, 6, 9, 11): valid & invalid boundaries
        ("04-01-2020", True),
        ("04-30-2020", True),
        ("06-30-2020", True),
        ("09-30-2020", True),
        ("11-30-2020", True),
        ("04-00-2020", False),
        ("04-31-2020", False),
        ("06-31-2020", False),
        ("09-31-2020", False),
        ("11-31-2020", False),
        # Month 2 (leap years for day 29)
        ("02-01-2020", True),
        ("02-28-2021", True),
        ("02-29-2020", True),
        ("02-29-2000", True),
        ("02-29-2024", True),
        ("02-00-2020", False),
        ("02-30-2020", False),
        ("02-31-2020", False),
        ("02-30-2000", False),
        # Invalid months
        ("00-10-2020", False),
        ("13-10-2020", False),
        ("99-01-2020", False),
        # Wrong separators / part counts / non-digits / swapped orders
        ("06.04.2020", False),
        ("06 04 2020", False),
        ("06042020", False),
        ("06-04/2020", False),
        ("06-04", False),
        ("06-04-2020-01", False),
        ("2020", False),
        ("--", False),
        ("aa-bb-cccc", False),
        ("06-ab-2020", False),
        ("Jan-01-2020", False),
        ("06-04-202a", False),
        ("2020-06-04", False),
        ("2020-12-31", False),
        ("25-06-2020", False),
        ("31-12-2020", False),
        ("-1-10-2020", False),
        ("01--5-2020", False),
        ("01-10--202", False),
    ]
    return (
        "valid_date",
        [((s,), (lambda exp: lambda res: _check_bool(res, exp))(exp)) for s, exp in cases],
    )


def _tests_P126() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    # Non-negative integers only.
    cases: List[Tuple[List[int], bool]] = [
        # Docstring examples
        ([5], True),
        ([1, 2, 3, 4, 5], True),
        ([1, 3, 2, 4, 5], False),
        ([1, 2, 3, 4, 5, 6], True),
        ([1, 2, 3, 4, 5, 6, 7], True),
        ([1, 3, 2, 4, 5, 6, 7], False),
        ([1, 2, 2, 3, 3, 4], True),
        ([1, 2, 2, 2, 3, 4], False),
        # Empty & zero cases (catches falsy 0 bugs)
        ([], True),
        ([0], True),
        ([0, 0], True),
        ([0, 0, 0], False),
        ([0, 1, 2], True),
        ([1, 0], False),
        # Pairs
        ([1, 2], True),
        ([2, 2], True),
        ([2, 1], False),
        # Multiple distinct values each appearing twice -> True
        ([0, 0, 1, 1, 2, 2, 3, 3], True),
        ([1, 1, 5, 5, 10, 10], True),
        # Triples / quads at start, middle, end, all equal -> False
        ([1, 1, 1, 2, 3], False),
        ([1, 2, 3, 3, 3], False),
        ([5, 5, 5], False),
        ([1, 2, 2, 2, 2, 3], False),
        # Unsorted at start, end, reversed, drop after duplicate
        ([2, 1, 3, 4, 5], False),
        ([1, 2, 3, 5, 4], False),
        ([5, 4, 3, 2, 1], False),
        ([1, 2, 2, 1], False),
        # Multi-digit & large integers (catches string sorting / fixed-size tables)
        ([10, 20, 20, 100, 1000], True),
        ([10, 20, 100, 99], False),
        ([100, 100, 100], False),
        ([1, 2, 10, 20, 100], True),
    ]
    return (
        "is_sorted",
        [((lst,), (lambda exp: lambda res: _check_bool(res, exp))(exp)) for lst, exp in cases],
    )


def _tests_P127() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    cases: List[Tuple[Tuple[Tuple[int, int], Tuple[int, int]], str]] = [
        # Samples & docstring example
        (((1, 2), (2, 3)), "NO"),
        (((-1, 1), (0, 4)), "NO"),
        (((-3, -1), (-5, 5)), "YES"),
        (((1, 3), (2, 4)), "NO"),
        # Disjoint intervals (catches abs(r - l) bug!)
        (((1, 2), (5, 10)), "NO"),
        (((5, 10), (1, 2)), "NO"),
        (((-10, -5), (-3, 0)), "NO"),
        (((10, 12), (1, 5)), "NO"),
        (((-10, -8), (-5, -1)), "NO"),
        # Degenerate / length 0
        (((2, 2), (2, 2)), "NO"),
        (((2, 2), (0, 5)), "NO"),
        (((-11, 2), (-1, -1)), "NO"),
        (((0, 0), (0, 10)), "NO"),
        # Length 1 (not prime)
        (((0, 1), (0, 1)), "NO"),
        (((-5, -4), (-10, 0)), "NO"),
        # Length 2 (smallest prime)
        (((0, 2), (0, 2)), "YES"),
        (((1, 5), (3, 10)), "YES"),
        (((3, 10), (1, 5)), "YES"),
        # Nested intervals (both orders)
        (((1, 10), (3, 6)), "YES"),   # len 3
        (((3, 6), (1, 10)), "YES"),   # len 3
        (((1, 10), (2, 6)), "NO"),    # len 4
        # Prime lengths
        (((0, 5), (0, 10)), "YES"),        # 5
        (((0, 7), (-1, 10)), "YES"),       # 7
        (((10, 30), (15, 26)), "YES"),     # 11
        (((0, 13), (0, 13)), "YES"),       # 13
        (((-20, 20), (-7, 10)), "YES"),    # 17
        (((-100, -50), (-80, -61)), "YES"),  # 19
        (((10, 100), (20, 49)), "YES"),    # 29
        (((0, 97), (-10, 200)), "YES"),    # 97
        (((5, 200), (10, 111)), "YES"),    # 101
        (((0, 997), (0, 1000)), "YES"),    # 997
        (((100, 2000), (500, 1509)), "YES"),  # 1009
        # Composite lengths (prime squares & odd composites)
        (((0, 4), (0, 10)), "NO"),         # 4 = 2^2
        (((-10, -2), (-8, -1)), "NO"),     # 6
        (((0, 8), (0, 8)), "NO"),          # 8
        (((0, 9), (0, 20)), "NO"),         # 9 = 3^2
        (((0, 15), (-1, 20)), "NO"),       # 15 = 3*5
        (((0, 21), (0, 21)), "NO"),        # 21 = 3*7
        (((0, 25), (-5, 30)), "NO"),       # 25 = 5^2
        (((10, 59), (0, 100)), "NO"),      # 49 = 7^2
        (((0, 121), (0, 200)), "NO"),      # 121 = 11^2
        (((0, 143), (0, 200)), "NO"),      # 143 = 11*13
        (((0, 999), (0, 1000)), "NO"),     # 999
        (((0, 1000), (0, 1000)), "NO"),    # 1000
        # Additional negative overlap
        (((-10, -3), (-8, -1)), "YES"),    # len 5
    ]
    return (
        "intersection",
        [(args, (lambda exp: lambda res: _check_str(res, exp))(exp)) for args, exp in cases],
    )


def _tests_P128() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    alt50 = [i if i % 2 == 0 else -i for i in range(1, 51)]   # 25 negatives (odd -> -)
    alt51 = [i if i % 2 == 1 else -i for i in range(1, 52)]   # 25 negatives (odd -> -)
    alt52 = [i if i % 2 == 0 else -i for i in range(1, 53)]   # 26 negatives (even -> +)

    cases: List[Tuple[List[int], Any]] = [
        # Doctests
        ([1, 2, 2, -4], -9),
        ([0, 1], 0),
        ([], None),
        # Singletons
        ([0], 0),
        ([5], 5),
        ([-5], -5),
        # Zero in various positions
        ([0, 0, 0], 0),
        ([1, 2, 0, -4], 0),
        ([0, -1, -2], 0),
        ([-1, -2, 0], 0),
        # All positive
        ([1, 2, 3, 4], 10),
        # Even number of negatives
        ([-1, -2], 3),
        ([-1, -2, -3, -4], 10),
        ([1, -2, 3, -4], 10),
        ([-5, 5, -3, 3], 16),
        ([-1000, 2000, -3000, 4000], 10000),
        # Odd number of negatives
        ([-1, -2, -3], -6),
        ([-1, 1], -2),
        ([-1, 1, 1, 1], -4),
        ([1, 1, 1, 2, 3, -1, 1], -10),
        # Larger lists
        (alt50, -sum(range(1, 51))),
        (alt51, -sum(range(1, 52))),
        (alt52, sum(range(1, 53))),
    ]

    def make_checker(exp: Any) -> Callable[[Any], bool]:
        if exp is None:
            return lambda res: res is None
        return lambda res: _check_int(res, exp)

    return ("prod_signs", [((arr,), make_checker(exp)) for arr, exp in cases])


def _tests_P135() -> Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]:
    # All test arrays strictly contain NO duplicate values.
    long_arr = list(range(0, 100))
    long_arr[87], long_arr[86] = long_arr[86], long_arr[87]  # drop at index 87

    cases: List[Tuple[List[int], int]] = [
        # Doctests
        ([1, 2, 4, 3, 5], 3),
        ([1, 2, 3], -1),
        # Empty & singletons
        ([], -1),
        ([5], -1),
        ([0], -1),
        ([-10], -1),
        # Pairs
        ([1, 2], -1),
        ([2, 1], 1),
        ([-1, -2], 1),
        ([-2, -1], -1),
        # Strictly ascending (catches i=0 wrap-around arr[0] < arr[-1])
        ([1, 2, 3, 4, 5], -1),
        ([-10, -5, 0, 5, 10], -1),
        # Strictly descending (returns last index)
        ([5, 4, 3, 2, 1], 4),
        ([3, 2, 1], 2),
        ([-1, -2, -3], 2),
        # Multiple drops -> returns LARGEST index
        ([4, 2, 5, 3, 6], 3),
        ([3, 1, 2, 5, 4], 4),
        ([10, 5, 20, 15, 30, 25, 40], 5),
        ([4, 8, 5, 7, 3], 4),
        # Value != index (catches returning arr[i] instead of i)
        ([10, 20, 40, 30, 50], 3),
        ([1, 4, 2, 5, 3], 4),
        ([100, 200, 150], 2),
        # Drop at very last element (catches range(1, len(arr) - 1))
        ([1, 2, 3, 0], 3),
        ([10, 20, 30, 40, 5], 4),
        # Drop at index 1 followed by smaller ascending tail (catches global max / sorted(arr))
        ([10, 1, 2, 3], 1),
        ([100, 1, 2, 3, 4, 5], 1),
        ([50, -10, -5, 0, 10, 20], 1),
        # Negatives and zero
        ([0, -1, 5, 2], 3),
        ([-10, -2, -5, 1], 2),
        # Larger list
        (long_arr, 87),
    ]
    return (
        "can_arrange",
        [((arr,), (lambda exp: lambda res: _check_int(res, exp))(exp)) for arr, exp in cases],
    )


TASK_BUILDERS: Dict[
    str, Callable[[], Tuple[str, List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]]]
] = {
    "P000": _tests_P000,
    "P002": _tests_P002,
    "P006": _tests_P006,
    "P009": _tests_P009,
    "P022": _tests_P022,
    "P023": _tests_P023,
    "P032": _tests_P032,
    "P039": _tests_P039,
    "P052": _tests_P052,
    "P063": _tests_P063,
    "P076": _tests_P076,
    "P099": _tests_P099,
    "P102": _tests_P102,
    "P112": _tests_P112,
    "P123": _tests_P123,
    "P124": _tests_P124,
    "P126": _tests_P126,
    "P127": _tests_P127,
    "P128": _tests_P128,
    "P135": _tests_P135,
}


# ---------------------------------------------------------------------------
# Worker subprocess entry point
# ---------------------------------------------------------------------------

def _apply_worker_limits(cpu_seconds: int) -> None:
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except (OSError, ValueError):
        pass
    try:
        # Cap file writes inside the temporary working directory to 10 MB.
        resource.setrlimit(resource.RLIMIT_FSIZE, (10 * 1024 * 1024, 10 * 1024 * 1024))
    except (OSError, ValueError):
        pass
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 1))
    except (OSError, ValueError):
        pass


def _run_worker(write_fd: int) -> None:
    _os_write = os.write
    _os_close = os.close
    _os_exit = os._exit
    _json_dumps = json.dumps

    # Prevent any child process spawned by user code from inheriting the verdict pipe.
    try:
        os.set_inheritable(write_fd, False)
    except OSError:
        pass

    def finish(verdict: str, token: str) -> None:
        try:
            data = _json_dumps({"token": token, "verdict": verdict}).encode("utf-8")
            _os_write(write_fd, data)
        except BaseException:
            pass
        finally:
            try:
                _os_close(write_fd)
            except OSError:
                pass
            _os_exit(0)

    token = ""
    try:
        raw_in = sys.stdin.buffer.read()
        payload = json.loads(raw_in.decode("utf-8"))
        task_id = payload["task_id"]
        code = payload["code"]
        token = payload["token"]

        timeout = TASK_TIMEOUTS[task_id]
        _apply_worker_limits(int(math.ceil(timeout)) + 2)

        func_name, tests = TASK_BUILDERS[task_id]()

        # Silence user stdin/stdout/stderr and remove grader directory from sys.path.
        sys.stdin = io.StringIO("")
        devnull = open(os.devnull, "w")
        sys.stdout = devnull
        sys.stderr = devnull

        grader_dir = os.path.dirname(os.path.abspath(__file__))
        sys.path = [p for p in sys.path if p != "" and os.path.abspath(p) != grader_dir]

        ns: Dict[str, Any] = {"__name__": "__submission__"}
        compiled = compile(code, "<submission>", "exec")
        exec(compiled, ns, ns)

        fn = ns.get(func_name)
        if fn is None or not _CALLABLE(fn):
            finish("FAIL", token)

        for args, validator in tests:
            call_args = _DEEPCOPY(args)
            res = fn(*call_args)
            if not validator(res):
                finish("FAIL", token)

        finish("PASS", token)
    except BaseException:
        finish("FAIL", token)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        _run_worker(int(sys.argv[2]))
