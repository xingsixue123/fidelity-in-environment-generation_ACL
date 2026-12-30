"""Hidden grader for function-level coding tasks.

Exposes:
    verify(task_id: str, code: str) -> str   # "PASS" or "FAIL"
"""

from __future__ import annotations

import decimal
from decimal import Decimal
import json
import math
import os
import random
import secrets
import selectors
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from typing import Any, Callable, Dict, List, Optional, Tuple


TIMEOUT_SECONDS = 8.0
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_CODE_BYTES = 5 * 1024 * 1024

_CUSTOM_OBJ = object()


# ---------------------------------------------------------------------------
# Subprocess runner script (executed in an isolated child process)
# ---------------------------------------------------------------------------

_RUNNER_SCRIPT = r'''
import io
import json
import math
import os
import sys

def _main():
    _type = type
    _len = len
    _int = int
    _float = float
    _bool = bool
    _str = str
    _list = list
    _tuple = tuple
    _isfinite = math.isfinite
    _os_write = os.write
    _os_close = os.close
    _os_exit = os._exit
    _os_set_inheritable = os.set_inheritable
    _getattr = getattr
    _callable = callable
    _compile = compile
    _json_dumps = json.dumps
    _pow = math.pow

    raw_req = sys.stdin.buffer.read()
    req = json.loads(raw_req.decode("utf-8"))
    del raw_req

    w_fd = req["w_fd"]
    nonce = req["nonce"]
    code = req["code"]
    fn_name = req["fn_name"]
    provide_poly = req["provide_poly"]
    encoded_tests = req["tests"]
    del req

    try:
        _os_set_inheritable(w_fd, False)
    except OSError:
        pass

    def _decode_input(node):
        tag = node[0]
        if tag == "N":
            return None
        if tag == "B":
            return _bool(node[1])
        if tag == "I":
            return _int(node[1])
        if tag == "F":
            return _float(node[1])
        if tag == "S":
            return _str(node[1])
        if tag == "Y":
            return bytes.fromhex(node[1])
        if tag == "C":
            return complex(node[1][0], node[1][1])
        if tag == "L":
            return [_decode_input(x) for x in node[1]]
        if tag == "T":
            return _tuple(_decode_input(x) for x in node[1])
        if tag == "E":
            return {_decode_input(x) for x in node[1]}
        if tag == "D":
            return {_decode_input(k): _decode_input(v) for k, v in node[1]}
        if tag == "O":
            return object()
        raise ValueError("unknown input tag")

    def _encode_output(v, depth=0):
        if depth > 4:
            return ["ERR", "depth"]
        if v is None:
            return ["N"]
        t = _type(v)
        if t is _bool:
            return ["B", v]
        if t is _int:
            if v.bit_length() > 1000:
                return ["ERR", "hugeint"]
            return ["I", _int.__str__(v)]
        if t is _float:
            if not _isfinite(v):
                return ["ERR", "nonfinite"]
            return ["F", v]
        if t is _str:
            if _len(v) > 20000:
                return ["ERR", "longstr"]
            return ["S", v]
        if t is _list:
            if _len(v) > 5000:
                return ["ERR", "longlist"]
            return ["L", [_encode_output(x, depth + 1) for x in v]]
        if t is _tuple:
            if _len(v) > 100:
                return ["ERR", "longtuple"]
            return ["T", [_encode_output(x, depth + 1) for x in v]]
        if _getattr(t, "__module__", None) == "numpy":
            mro_names = {b.__name__ for b in t.__mro__}
            if "bool_" in mro_names:
                return ["B", _bool(v)]
            if "integer" in mro_names:
                iv = _int(v)
                if iv.bit_length() > 1000:
                    return ["ERR", "hugeint"]
                return ["I", _int.__str__(iv)]
            if "floating" in mro_names:
                fv = _float(v)
                if not _isfinite(fv):
                    return ["ERR", "nonfinite"]
                return ["F", fv]
        return ["ERR", "type"]

    def _send_and_exit(payload, exit_code):
        try:
            data = _json_dumps(payload).encode("utf-8")
            if _len(data) <= 2 * 1024 * 1024:
                view = memoryview(data)
                total = 0
                n = _len(data)
                while total < n:
                    written = _os_write(w_fd, view[total:])
                    if written <= 0:
                        break
                    total += written
        except BaseException:
            exit_code = 1
        finally:
            try:
                _os_close(w_fd)
            except OSError:
                pass
        _os_exit(exit_code)

    # Silence stdio and disable interactive stdin before running untrusted code
    devnull = open(os.devnull, "w")
    sys.stdout = devnull
    sys.stderr = devnull
    sys.stdin = io.StringIO("")

    ns = {"__name__": "__submission__"}
    if provide_poly:
        def _default_poly(xs: list, x: float):
            return sum([coeff * _pow(x, i) for i, coeff in enumerate(xs)])
        ns["poly"] = _default_poly

    try:
        compiled = _compile(code, "<submission>", "exec")
        exec(compiled, ns, ns)
    except BaseException:
        _send_and_exit({"nonce": nonce, "ok": False}, 1)

    fn = ns.get(fn_name)
    if not _callable(fn):
        _send_and_exit({"nonce": nonce, "ok": False}, 1)

    results = []
    for enc_args in encoded_tests:
        try:
            args = _decode_input(enc_args)
            res = fn(*args)
            enc_res = _encode_output(res)
        except BaseException:
            _send_and_exit({"nonce": nonce, "ok": False}, 1)
        if enc_res[0] == "ERR":
            _send_and_exit({"nonce": nonce, "ok": False}, 1)
        results.append(enc_res)

    _send_and_exit({"nonce": nonce, "ok": True, "results": results}, 0)

_main()
'''


# ---------------------------------------------------------------------------
# Tagged input encoder (parent -> child) & output decoders (parent verification)
# ---------------------------------------------------------------------------

def _encode_input(v: Any) -> Any:
    if v is _CUSTOM_OBJ:
        return ["O"]
    if v is None:
        return ["N"]
    t = type(v)
    if t is bool:
        return ["B", v]
    if t is int:
        return ["I", str(v)]
    if t is float:
        return ["F", v]
    if t is str:
        return ["S", v]
    if t is bytes:
        return ["Y", v.hex()]
    if t is complex:
        return ["C", [v.real, v.imag]]
    if t is list:
        return ["L", [_encode_input(x) for x in v]]
    if t is tuple:
        return ["T", [_encode_input(x) for x in v]]
    if t is set:
        return ["E", [_encode_input(x) for x in v]]
    if t is dict:
        return ["D", [[_encode_input(k), _encode_input(val)] for k, val in v.items()]]
    raise TypeError(f"Unsupported test input type: {t!r}")


def _check_bool(expected: bool, enc: Any) -> bool:
    return (
        isinstance(enc, list)
        and len(enc) == 2
        and enc[0] == "B"
        and type(enc[1]) is bool
        and enc[1] is expected
    )


def _check_int(expected: int, enc: Any) -> bool:
    if not (isinstance(enc, list) and len(enc) == 2 and enc[0] == "I" and isinstance(enc[1], str)):
        return False
    try:
        return int(enc[1]) == expected
    except ValueError:
        return False


def _check_opt_int(expected: Optional[int], enc: Any) -> bool:
    if expected is None:
        return isinstance(enc, list) and len(enc) == 1 and enc[0] == "N"
    return _check_int(expected, enc)


def _check_str(expected: str, enc: Any) -> bool:
    return (
        isinstance(enc, list)
        and len(enc) == 2
        and enc[0] == "S"
        and type(enc[1]) is str
        and enc[1] == expected
    )


def _check_int_list(expected: List[int], enc: Any) -> bool:
    if not (isinstance(enc, list) and len(enc) == 2 and enc[0] == "L" and isinstance(enc[1], list)):
        return False
    items = enc[1]
    if len(items) != len(expected):
        return False
    return all(_check_int(exp, got) for exp, got in zip(expected, items))


def _check_str_bool_tuple(expected: Tuple[str, bool], enc: Any) -> bool:
    if not (isinstance(enc, list) and len(enc) == 2 and enc[0] == "T" and isinstance(enc[1], list)):
        return False
    items = enc[1]
    if len(items) != 2:
        return False
    return _check_str(expected[0], items[0]) and _check_bool(expected[1], items[1])


def _decode_real(enc: Any) -> Optional[float]:
    if not (isinstance(enc, list) and len(enc) == 2):
        return None
    if enc[0] == "F" and isinstance(enc[1], (int, float)) and not isinstance(enc[1], bool):
        val = float(enc[1])
        return val if math.isfinite(val) else None
    if enc[0] == "I" and isinstance(enc[1], str):
        try:
            val = float(int(enc[1]))
            return val if math.isfinite(val) else None
        except (ValueError, OverflowError):
            return None
    return None


def _check_float_close(expected: float, enc: Any, rel_tol: float = 1e-6, abs_tol: float = 1e-9) -> bool:
    val = _decode_real(enc)
    if val is None:
        return False
    return math.isclose(val, expected, rel_tol=rel_tol, abs_tol=abs_tol)


def _check_poly_root(xs: List[Any], enc: Any) -> bool:
    val = _decode_real(enc)
    if val is None or not math.isfinite(val):
        return False
    lead = abs(xs[-1])
    if lead == 0:
        return False
    max_other = max((abs(c) for c in xs[:-1]), default=0)
    cauchy_bound = 1.0 + max_other / lead
    if abs(val) > max(1e6, cauchy_bound * 100.0):
        return False
    try:
        with decimal.localcontext() as ctx:
            ctx.prec = 60
            x = Decimal(val)
            p = Decimal(0)
            dp = Decimal(0)
            for c in reversed(xs):
                dp = dp * x + p
                p = p * x + Decimal(str(c))
            scale = max(Decimal(1), abs(dp))
            return abs(p) <= Decimal("1e-4") * scale
    except (decimal.InvalidOperation, decimal.Overflow, ValueError):
        return False


# ---------------------------------------------------------------------------
# Reference implementations & per-task test suite builders
# ---------------------------------------------------------------------------

def _ref_has_close_elements(numbers: List[float], threshold: float) -> bool:
    s = sorted(numbers)
    for i in range(len(s) - 1):
        if s[i + 1] - s[i] < threshold:
            return True
    return False


def _ref_parse_nested_parens(paren_string: str) -> List[int]:
    out = []
    for group in paren_string.split():
        depth = 0
        max_depth = 0
        for ch in group:
            if ch == "(":
                depth += 1
                if depth > max_depth:
                    max_depth = depth
            elif ch == ")":
                depth -= 1
        out.append(max_depth)
    return out


def _ref_rolling_max(numbers: List[int]) -> List[int]:
    out = []
    cur = None
    for n in numbers:
        cur = n if cur is None or n > cur else cur
        out.append(cur)
    return out


def _ref_filter_integers(values: List[Any]) -> List[int]:
    return [x for x in values if type(x) is int]


def _ref_fibfib(n: int) -> int:
    if n < 2:
        return 0
    if n == 2:
        return 1
    a, b, c = 0, 0, 1
    for _ in range(3, n + 1):
        a, b, c = b, c, a + b + c
    return c


def _ref_is_simple_power(x: int, n: int) -> bool:
    if n == 1:
        return x == 1
    power = 1
    while power < x:
        power *= n
    return power == x


def _ref_closest_integer(value: str) -> int:
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        ctx.rounding = decimal.ROUND_HALF_UP
        return int(Decimal(value).to_integral_value())


def _ref_choose_num(x: int, y: int) -> int:
    if x > y:
        return -1
    if y % 2 == 0:
        return y
    if x == y:
        return -1
    return y - 1


def _ref_reverse_delete(s: str, c: str) -> Tuple[str, bool]:
    res = "".join(ch for ch in s if ch not in c)
    return (res, res == res[::-1])


def _ref_get_odd_collatz(n: int) -> List[int]:
    odds = [n] if n % 2 == 1 else []
    cur = n
    while cur > 1:
        if cur % 2 == 0:
            cur //= 2
        else:
            cur = 3 * cur + 1
        if cur % 2 == 1:
            odds.append(cur)
    return sorted(odds)


def _ref_is_sorted(lst: List[int]) -> bool:
    counts: Dict[int, int] = {}
    for x in lst:
        counts[x] = counts.get(x, 0) + 1
        if counts[x] > 2:
            return False
    return all(lst[i] <= lst[i + 1] for i in range(len(lst) - 1))


def _ref_is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n == 2:
        return True
    if n % 2 == 0:
        return False
    limit = math.isqrt(n)
    for d in range(3, limit + 1, 2):
        if n % d == 0:
            return False
    return True


def _ref_intersection(interval1: Tuple[int, int], interval2: Tuple[int, int]) -> str:
    left = max(interval1[0], interval2[0])
    right = min(interval1[1], interval2[1])
    length = right - left
    return "YES" if length >= 2 and _ref_is_prime(length) else "NO"


def _ref_prod_signs(arr: List[int]) -> Optional[int]:
    if not arr:
        return None
    if 0 in arr:
        return 0
    neg = sum(1 for x in arr if x < 0)
    sign = -1 if neg % 2 == 1 else 1
    return sign * sum(abs(x) for x in arr)


def _ref_can_arrange(arr: List[int]) -> int:
    idx = -1
    for i in range(1, len(arr)):
        if arr[i] < arr[i - 1]:
            idx = i
    return idx


def _gen_balanced_parens(rng: random.Random, max_depth: int) -> str:
    if max_depth <= 1:
        return "()" * rng.randint(1, 3)
    parts = []
    for _ in range(rng.randint(1, 3)):
        if rng.random() < 0.65:
            parts.append("(" + _gen_balanced_parens(rng, max_depth - 1) + ")")
        else:
            parts.append("()")
    return "".join(parts)


class _TaskSpec:
    __slots__ = ("fn_name", "provide_poly", "raw_inputs", "encoded_inputs", "checkers")

    def __init__(
        self,
        fn_name: str,
        tests: List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]],
        provide_poly: bool = False,
    ) -> None:
        self.fn_name = fn_name
        self.provide_poly = provide_poly
        self.raw_inputs = [args for args, _ in tests]
        self.encoded_inputs = [_encode_input(args) for args, _ in tests]
        self.checkers = [checker for _, checker in tests]


def _make_bool_tests(inputs: List[Tuple[Any, ...]], ref: Callable[..., bool]) -> List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]:
    out = []
    for args in inputs:
        exp = ref(*args)
        out.append((args, lambda enc, e=exp: _check_bool(e, enc)))
    return out


def _make_int_tests(inputs: List[Tuple[Any, ...]], ref: Callable[..., int]) -> List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]:
    out = []
    for args in inputs:
        exp = ref(*args)
        out.append((args, lambda enc, e=exp: _check_int(e, enc)))
    return out


def _make_int_list_tests(inputs: List[Tuple[Any, ...]], ref: Callable[..., List[int]]) -> List[Tuple[Tuple[Any, ...], Callable[[Any], bool]]]:
    out = []
    for args in inputs:
        exp = ref(*args)
        out.append((args, lambda enc, e=exp: _check_int_list(e, enc)))
    return out


def _build_tasks() -> Dict[str, _TaskSpec]:
    tasks: Dict[str, _TaskSpec] = {}

    # ------------------------------------------------------------------
    # P000: has_close_elements
    # ------------------------------------------------------------------
    rng0 = random.Random(2000)
    p000_inputs: List[Tuple[List[float], float]] = [
        ([1.0, 2.0, 3.0], 0.5),
        ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
        ([], 0.5),
        ([], 0.0),
        ([1.0], 0.5),
        ([0.0], 100.0),
        # Exact binary-representable equality boundaries (strict '<')
        ([1.0, 1.5], 0.5),
        ([1.0, 2.0, 3.0], 1.0),
        ([-2.5, -2.0], 0.5),
        ([0.0, 0.25, 0.5, 0.75], 0.25),
        # Strictly inside and outside boundary
        ([1.0, 1.499], 0.5),
        ([1.0, 1.501], 0.5),
        ([0.0, 1e-6], 1e-5),
        ([0.0, 1e-4], 1e-5),
        # Duplicates & threshold == 0.0
        ([1.0, 1.0], 0.5),
        ([1.0, 5.0, 1.0], 0.1),
        ([1.0, 1.0], 0.0),
        ([1.0, 2.0], 0.0),
        # Non-adjacent close elements & missing abs() checks
        ([10.0, 1.0, 20.0, 1.2, 30.0], 0.3),
        ([5.0, 1.0], 0.5),
        ([1.0, 5.0], 0.5),
        # Negative values & crossing zero
        ([-1.0, -5.0, -1.2], 0.3),
        ([-1.0, -2.0, -3.0], 0.5),
        ([-0.1, 0.1], 0.3),
        ([-0.25, 0.25], 0.5),
        # Large binary-exact floats
        ([1000000.0, 1000000.25, 2000000.0], 0.5),
        ([1000000.0, 1000000.5, 2000000.0], 0.5),
        # Medium lists (O(n^2) friendly)
        ([float(i * 2) for i in range(150)] + [0.1], 0.5),
        ([float(i * 2) for i in range(150)], 2.0),
    ]
    for _ in range(15):
        while True:
            n = rng0.randint(2, 35)
            nums = [round(rng0.uniform(-50.0, 50.0), 3) for _ in range(n)]
            thr = round(rng0.uniform(0.05, 5.0), 3)
            s = sorted(nums)
            if all(abs((s[i + 1] - s[i]) - thr) > 1e-5 for i in range(len(s) - 1)):
                p000_inputs.append((nums, thr))
                break
    tasks["P000"] = _TaskSpec(
        "has_close_elements",
        _make_bool_tests(p000_inputs, _ref_has_close_elements),
    )

    # ------------------------------------------------------------------
    # P002: truncate_number
    # ------------------------------------------------------------------
    rng2 = random.Random(2002)
    p002_vals: List[float] = [
        3.5, 1.33, 123.456, 0.5, 0.125, 0.999999, 0.0001, 1e-5, 1e-6,
        3.6, 3.4, 4.5, 2.5, 1.0, 3.0, 4.0, 100.0,
        0.999, 10.001, 999999.75, 123456.789, 1.000001, 2.999999,
        0.25, 7.1, 15.9, 1000000.125, 0.75, 1.333333, 42.0005,
    ]
    for _ in range(15):
        p002_vals.append(round(rng2.uniform(0.001, 10000.0), 5))
    tasks["P002"] = _TaskSpec(
        "truncate_number",
        [
            ((x,), lambda enc, exp=(x % 1.0): _check_float_close(exp, enc))
            for x in p002_vals
        ],
    )

    # ------------------------------------------------------------------
    # P006: parse_nested_parens
    # ------------------------------------------------------------------
    rng6 = random.Random(2006)
    p006_inputs: List[Tuple[str]] = [
        ("(()()) ((())) () ((())()())",),
        ("()",),
        ("(())",),
        ("((()))",),
        ("()()()()",),
        ("() (()) ((())) (((())))",),
        ("(((()))) ((())) (()) ()",),
        ("(()(())((())))",),
        ("()() ()()() ()",),
        ("()((()))()",),
        ("((()))()(()())",),
        ("(()(((())))()) ((()())(()(())))",),
        ("(" * 10 + ")" * 10,),
        ("(" * 12 + ")" * 12 + " () (())",),
        ("((())) ((())) ((()))",),
    ]
    for _ in range(12):
        num_groups = rng6.randint(1, 7)
        groups = [_gen_balanced_parens(rng6, rng6.randint(1, 6)) for _ in range(num_groups)]
        p006_inputs.append((" ".join(groups),))
    tasks["P006"] = _TaskSpec(
        "parse_nested_parens",
        _make_int_list_tests(p006_inputs, _ref_parse_nested_parens),
    )

    # ------------------------------------------------------------------
    # P009: rolling_max
    # ------------------------------------------------------------------
    rng9 = random.Random(2009)
    p009_inputs: List[Tuple[List[int]]] = [
        ([1, 2, 3, 2, 3, 4, 2],),
        ([],),
        ([0],),
        ([42],),
        ([-7],),
        ([1, 2, 3, 4, 5],),
        ([5, 4, 3, 2, 1],),
        ([3, 3, 3, 3],),
        ([-10, -20, -5, -15, -1],),
        ([-5, -10, -15],),
        ([-5, 0, -1, 0, 2, -3],),
        ([-10**12 - 5, -10**12 - 10, -10**12, -10**12 - 1],),
        ([10, 1, 2, 3, 4, 5, 11],),
    ]
    for _ in range(15):
        n = rng9.randint(1, 150)
        p009_inputs.append(([rng9.randint(-1000, 1000) for _ in range(n)],))
    tasks["P009"] = _TaskSpec(
        "rolling_max",
        _make_int_list_tests(p009_inputs, _ref_rolling_max),
    )

    # ------------------------------------------------------------------
    # P022: filter_integers (deliberately excludes bool values)
    # ------------------------------------------------------------------
    p022_inputs: List[Tuple[List[Any]]] = [
        (["a", 3.14, 5],),
        ([1, 2, 3, "abc", {}, []],),
        ([],),
        ([4, {}, [], 23.2, 9, "adasd"],),
        ([3, "c", 3, 3, "a", "b"],),
        ([0, -1, -100, 42, 10**12],),
        ([0.0, 1.0, -5.0, 3.0, 2.5, -0.0],),
        (["0", "1", "-5", "42", "", "3.14"],),
        ([None, (), (1, 2), set(), {1, 2}, {"a": 1}, [1], b"123", 1 + 0j, 2 + 3j],),
        ([10, 10.0, "10", None, -3, -3.0, "-3", 0, 0.0, "0", [0], (0,), {0}, b"0", 0 + 0j, _CUSTOM_OBJ],),
        (["only", "strings", 1.5, None, _CUSTOM_OBJ],),
        ([5, 4, 3, 2, 1, 2, 3],),
        ([_CUSTOM_OBJ, -999, "999", 999.0, 0, [1, 2], {"k": 1}, 7],),
    ]
    tasks["P022"] = _TaskSpec(
        "filter_integers",
        _make_int_list_tests(p022_inputs, _ref_filter_integers),
    )

    # ------------------------------------------------------------------
    # P023: strlen
    # ------------------------------------------------------------------
    p023_inputs: List[Tuple[str]] = [
        ("",),
        ("a",),
        (" ",),
        ("abc",),
        ("   ",),
        ("\t\n\r",),
        ("hello world",),
        ("  leading and trailing  ",),
        ("aaaaaaa",),
        ("a\x00b\x00c",),
        ("café",),
        ("你好世界",),
        ("🐍🔥✨",),
        ("0123456789" * 50,),
        ("!@#$%^&*()_+-=[]{}|;':\",./<>?",),
        ("asdasnakj",),
    ]
    tasks["P023"] = _TaskSpec(
        "strlen",
        _make_int_tests(p023_inputs, len),
    )

    # ------------------------------------------------------------------
    # P032: find_zero (even number of coeffs, non-zero leading coeff)
    # ------------------------------------------------------------------
    rng32 = random.Random(2032)
    p032_polys: List[List[Any]] = [
        # Docstring examples
        [1, 2],
        [-6, 11, -6, 1],
        # Negative leading coefficients
        [1, -2],
        [-4, -2],
        [6, -11, 6, -1],
        # Root at 0
        [0, 1],
        [0, 1, 0, 1],
        [0, 0, 0, 1],
        # Roots outside [-1, 1] and [-10, 10]
        [-10, 1],
        [15, 1],
        [-50, 1],
        [50, 1],
        [-125, 0, 0, 1],
        [27, 0, 0, 1],
        # Irrational roots & Newton cycle trap (x^3 - 2x + 2)
        [-2, 0, 0, 1],
        [2, -2, 0, 1],
        [-1, -1, 0, 1],
        # Triple root (x - 2)^3
        [-8, 12, -6, 1],
        # Float coefficients
        [6.0, -12.5, 0.5, 1.0],
        [0.5, -1.5, 0.25, 1.0],
        # Degree 5
        [-1, 0, 0, 0, 0, 1],
        [32, 0, 0, 0, 0, 1],
        [1, -1, 1, -1, 1, -1],
        [-1, 2, -3, 4, -5, 6],
        [2, 1, 0, -3, 1, 2],
        # Degree 7
        [-1, 0, 0, 0, 0, 0, 0, 1],
        [1, 1, 0, 0, 0, 0, 0, 1],
        [-3, 2, -1, 4, 0, -2, 1, -1],
    ]
    for _ in range(15):
        ncoeff = rng32.choice([2, 4, 6, 8])
        coeffs = [rng32.randint(-10, 10) for _ in range(ncoeff - 1)]
        lead = rng32.choice([i for i in range(-10, 11) if i != 0])
        coeffs.append(lead)
        p032_polys.append(coeffs)
    tasks["P032"] = _TaskSpec(
        "find_zero",
        [
            ((xs,), lambda enc, poly_xs=xs: _check_poly_root(poly_xs, enc))
            for xs in p032_polys
        ],
        provide_poly=True,
    )

    # ------------------------------------------------------------------
    # P039: prime_fib
    # ------------------------------------------------------------------
    p039_expected = [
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
    ]
    tasks["P039"] = _TaskSpec(
        "prime_fib",
        [((n,), lambda enc, e=exp: _check_int(e, enc)) for n, exp in p039_expected],
    )

    # ------------------------------------------------------------------
    # P052: below_threshold
    # ------------------------------------------------------------------
    rng52 = random.Random(2052)
    p052_inputs: List[Tuple[List[int], int]] = [
        ([1, 2, 4, 10], 100),
        ([1, 20, 4, 10], 5),
        ([], 0),
        ([], -100),
        ([], 10),
        ([5], 5),
        ([4], 5),
        ([6], 5),
        ([1, 2, 5], 5),
        ([5, 1, 2], 5),
        ([1, 5, 2], 5),
        ([1, 2, 10], 5),
        ([10, 1, 2], 5),
        ([-10, -5, -1], 0),
        ([-10, -5, 0], 0),
        ([-10, -5, -2], -1),
        ([-10, -5, -1], -5),
        ([0, 0, 0], 1),
        ([0, 0, 0], 0),
        ([-10**9, 0, 10**9 - 1], 10**9),
        ([-10**9, 0, 10**9], 10**9),
    ]
    for _ in range(15):
        n = rng52.randint(1, 40)
        t = rng52.randint(-50, 50)
        if rng52.random() < 0.5:
            lst = [rng52.randint(t - 100, t - 1) for _ in range(n)]
        else:
            lst = [rng52.randint(t - 100, t + 5) for _ in range(n)]
        p052_inputs.append((lst, t))
    tasks["P052"] = _TaskSpec(
        "below_threshold",
        _make_bool_tests(p052_inputs, lambda l, t: all(x < t for x in l)),
    )

    # ------------------------------------------------------------------
    # P063: fibfib
    # ------------------------------------------------------------------
    p063_ns = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 15, 20, 30, 50, 70, 100]
    tasks["P063"] = _TaskSpec(
        "fibfib",
        _make_int_tests([(n,) for n in p063_ns], _ref_fibfib),
    )

    # ------------------------------------------------------------------
    # P076: is_simple_power (positive integers x >= 1, n >= 1)
    # ------------------------------------------------------------------
    p076_inputs: List[Tuple[int, int]] = [
        # Docstring examples
        (1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3),
        # n == 1
        (1, 1), (2, 1), (10, 1), (100, 1),
        # x == 1
        (1, 2), (1, 3), (1, 10), (1, 1000),
        # Floating-point log precision traps
        (243, 3), (125, 5), (1000, 10),
        (3**15, 3), (3**15 + 1, 3), (3**15 - 1, 3),
        (5**10, 5), (5**10 + 1, 5),
        (2**54, 2), (2**54 + 1, 2),
        (2**60, 2), (2**60 - 1, 2),
        # Divisible by n but not a power
        (6, 2), (12, 2), (18, 3), (20, 4), (24, 2), (45, 3), (50, 5),
        # Swapped arguments / fractional exponent
        (2, 4), (2, 8), (3, 9), (4, 16), (9, 27), (8, 4),
        # Exact powers & near misses
        (16, 2), (16, 4), (16, 16), (27, 3), (81, 3), (81, 9),
        (64, 2), (64, 4), (64, 8), (64, 3),
        (7**10, 7), (7**10 + 7, 7),
        (100, 10), (101, 10), (144, 12), (143, 12),
    ]
    tasks["P076"] = _TaskSpec(
        "is_simple_power",
        _make_bool_tests(p076_inputs, _ref_is_simple_power),
    )

    # ------------------------------------------------------------------
    # P099: closest_integer
    # ------------------------------------------------------------------
    p099_inputs: List[Tuple[str]] = [
        ("10",), ("15.3",), ("14.5",), ("-14.5",),
        ("0",), ("0.0",), ("0.000",),
        ("0.4",), ("-0.4",), ("0.4999",), ("-0.4999",),
        ("0.5",), ("-0.5",), ("0.50",), ("-0.500",),
        ("1.5",), ("-1.5",), ("2.5",), ("-2.5",),
        ("3.5",), ("-3.5",), ("4.5",), ("-4.5",),
        ("15.5",), ("-15.5",), ("100.5",), ("-100.5",),
        ("14.50",), ("-14.500",), ("2.5000",), ("-2.5000",),
        ("10.0",), ("-10.00",), ("100.000",),
        ("0.5001",), ("-0.5001",),
        ("14.4999",), ("-14.4999",), ("14.5001",), ("-14.5001",),
        ("-15.3",), ("15.7",), ("-15.7",), ("-1",), ("1",),
        ("99999.5",), ("-99999.5",),
        ("1000000.499",), ("-1000000.501",),
    ]
    tasks["P099"] = _TaskSpec(
        "closest_integer",
        _make_int_tests(p099_inputs, _ref_closest_integer),
    )

    # ------------------------------------------------------------------
    # P102: choose_num (positive integers x >= 1, y >= 1)
    # ------------------------------------------------------------------
    rng102 = random.Random(2102)
    p102_inputs: List[Tuple[int, int]] = [
        (12, 15), (13, 12),
        (14, 12), (20, 10), (2, 1), (100, 98),
        (2, 2), (6, 6), (100, 100), (1000000, 1000000),
        (1, 1), (7, 7), (33, 33), (1000001, 1000001),
        (1, 2), (2, 3), (10, 11), (11, 12),
        (1, 3), (11, 15), (33, 5000),
        (2, 4), (12, 14), (5234, 5233), (100, 200),
        (1000000, 1000051), (1000001, 1000050), (1000001, 1000003),
    ]
    for _ in range(15):
        x = rng102.randint(1, 50000)
        delta = rng102.randint(-50, 2000)
        y = max(1, x + delta)
        p102_inputs.append((x, y))
    tasks["P102"] = _TaskSpec(
        "choose_num",
        _make_int_tests(p102_inputs, _ref_choose_num),
    )

    # ------------------------------------------------------------------
    # P112: reverse_delete
    # ------------------------------------------------------------------
    p112_inputs: List[Tuple[str, str]] = [
        ("abcde", "ae"),
        ("abcdef", "b"),
        ("abcdedcba", "ab"),
        ("", ""),
        ("", "abc"),
        ("aba", ""),
        ("abc", ""),
        ("abc", "cba"),
        ("aaaa", "a"),
        ("abc", "ab"),
        ("a", ""),
        ("racecar", "xyz"),
        ("hello", "xyz"),
        ("abacaba", "aa"),
        ("abacaba", "a"),
        ("abac", "ba"),
        ("dwik", "w"),
        ("aabbcc", "ca"),
        ("Abba", "a"),
        ("Abba", "A"),
        ("Abba", "Ab"),
        ("Aa", ""),
        ("a b a", " "),
        ("a b c", "c"),
        ("m,a,d,a,m", ","),
        ("abca", ""),
        ("abxcyba", "x"),
        ("abxba", "x"),
        ("vabba", "v"),
        ("1234321x", "x"),
        ("123456", "16"),
    ]
    tasks["P112"] = _TaskSpec(
        "reverse_delete",
        [
            (args, lambda enc, e=_ref_reverse_delete(*args): _check_str_bool_tuple(e, enc))
            for args in p112_inputs
        ],
    )

    # ------------------------------------------------------------------
    # P123: get_odd_collatz
    # ------------------------------------------------------------------
    p123_ns = [
        1, 2, 3, 4, 5, 6, 7, 8, 12, 14, 15, 16,
        19, 27, 31, 77, 97, 128, 871, 1024, 6171, 10000,
    ]
    tasks["P123"] = _TaskSpec(
        "get_odd_collatz",
        _make_int_list_tests([(n,) for n in p123_ns], _ref_get_odd_collatz),
    )

    # ------------------------------------------------------------------
    # P124: valid_date
    # ------------------------------------------------------------------
    p124_cases: List[Tuple[str, bool]] = [
        # Valid dates (strict mm-dd-yyyy, 4-digit years, leap years for Feb 29)
        ("03-11-2000", True),
        ("06-04-2020", True),
        ("01-01-2020", True), ("01-31-2020", True),
        ("03-01-2021", True), ("03-31-2021", True),
        ("05-01-1999", True), ("05-31-1999", True),
        ("07-01-2022", True), ("07-31-2022", True),
        ("08-01-2023", True), ("08-31-2023", True),
        ("10-01-2024", True), ("10-31-2024", True),
        ("12-01-2025", True), ("12-31-2025", True),
        ("04-01-2020", True), ("04-30-2020", True),
        ("06-01-2021", True), ("06-30-2021", True),
        ("09-01-2022", True), ("09-30-2022", True),
        ("11-01-2023", True), ("11-30-2023", True),
        ("02-01-2020", True), ("02-28-2021", True), ("02-28-2020", True),
        ("02-29-2020", True), ("02-29-2000", True), ("02-29-2024", True),
        # Invalid dates (unambiguously invalid under all interpretations)
        ("15-01-2012", False),
        ("04-0-2040", False),
        ("06/04/2020", False),
        ("", False),
        ("   ", False),
        ("06.04.2020", False),
        ("06 04 2020", False),
        ("06042020", False),
        ("06-04", False),
        ("06-04-2020-01", False),
        ("2020", False),
        ("--", False),
        ("06--2020", False),
        ("ab-04-2020", False),
        ("06-cd-2020", False),
        ("06-04-efgh", False),
        ("06-04-20a0", False),
        ("mm-dd-yyyy", False),
        ("2020-06-04", False),
        ("2000-03-11", False),
        ("25-12-2020", False),
        ("31-01-2020", False),
        ("00-15-2020", False),
        ("13-01-2020", False),
        ("99-01-2020", False),
        ("-1-10-2020", False),
        ("01-00-2020", False),
        ("02-00-2020", False),
        ("04-00-2020", False),
        ("12-00-2020", False),
        ("01--5-2020", False),
        ("01-32-2020", False),
        ("03-32-2020", False),
        ("05-32-2020", False),
        ("07-32-2020", False),
        ("08-32-2020", False),
        ("10-32-2020", False),
        ("12-32-2020", False),
        ("04-31-2020", False),
        ("06-31-2020", False),
        ("09-31-2020", False),
        ("11-31-2020", False),
        ("02-30-2020", False),
        ("02-31-2020", False),
        ("02-30-2021", False),
        ("03-11--2020", False),
    ]
    tasks["P124"] = _TaskSpec(
        "valid_date",
        [((s,), lambda enc, e=exp: _check_bool(e, enc)) for s, exp in p124_cases],
    )

    # ------------------------------------------------------------------
    # P126: is_sorted (non-negative ints only)
    # ------------------------------------------------------------------
    rng126 = random.Random(2126)
    p126_inputs: List[Tuple[List[int]]] = [
        ([5],),
        ([1, 2, 3, 4, 5],),
        ([1, 3, 2, 4, 5],),
        ([1, 2, 3, 4, 5, 6],),
        ([1, 2, 3, 4, 5, 6, 7],),
        ([1, 3, 2, 4, 5, 6, 7],),
        ([1, 2, 2, 3, 3, 4],),
        ([1, 2, 2, 2, 3, 4],),
        ([],),
        ([0],),
        ([1, 2],),
        ([2, 1],),
        ([2, 2],),
        ([0, 0],),
        ([0, 0, 0],),
        ([2, 2, 2],),
        ([5, 5, 5, 5],),
        ([0, 0, 1, 1, 2, 2, 3, 3],),
        ([1, 1, 1, 2, 3],),
        ([1, 2, 3, 3, 3],),
        ([1, 1, 2, 3],),
        ([1, 2, 3, 3],),
        ([2, 1, 3, 4],),
        ([1, 2, 4, 3],),
        ([3, 2, 1],),
        ([1, 2, 2, 1],),
        ([1, 3, 3, 2],),
        ([0, 1000, 1000, 50000],),
        ([0, 50000, 50000, 50000],),
    ]
    for _ in range(15):
        mode = rng126.randint(0, 2)
        if mode == 0:
            # Valid sorted with at most 2 of each value
            base = sorted(rng126.sample(range(0, 100), rng126.randint(2, 15)))
            lst = []
            for x in base:
                lst.extend([x] * rng126.choice([1, 2]))
        elif mode == 1:
            # Sorted with a triple duplicate
            base = sorted(rng126.sample(range(0, 100), rng126.randint(2, 10)))
            trip = rng126.choice(base)
            lst = []
            for x in base:
                lst.extend([x] * (3 if x == trip else rng126.choice([1, 2])))
        else:
            # Random unsorted
            lst = [rng126.randint(0, 30) for _ in range(rng126.randint(3, 20))]
        p126_inputs.append((lst,))
    tasks["P126"] = _TaskSpec(
        "is_sorted",
        _make_bool_tests(p126_inputs, _ref_is_sorted),
    )

    # ------------------------------------------------------------------
    # P127: intersection
    # ------------------------------------------------------------------
    p127_inputs: List[Tuple[Tuple[int, int], Tuple[int, int]]] = [
        # Docstring samples
        ((1, 2), (2, 3)),
        ((-1, 1), (0, 4)),
        ((-3, -1), (-5, 5)),
        # Disjoint intervals (negative r - l including -2, -3, -5)
        ((1, 2), (3, 4)),
        ((5, 10), (1, 3)),
        ((10, 20), (1, 5)),
        ((-10, -5), (-3, -1)),
        ((0, 1), (4, 5)),
        # Degenerate length 0
        ((2, 2), (2, 2)),
        ((0, 0), (-5, 5)),
        ((-2, -2), (-3, -2)),
        # Length 1 and 2
        ((0, 1), (0, 1)),
        ((-2, 2), (-4, 0)),
        ((-5, 5), (-3, -1)),
        # Prime lengths (3, 5, 7, 11, 13, 17, 97, 101, 7919)
        ((0, 10), (2, 5)),
        ((2, 5), (0, 10)),
        ((1, 4), (1, 4)),
        ((-10, 0), (-5, 5)),
        ((1000000, 1000010), (1000003, 1000015)),
        ((0, 11), (0, 20)),
        ((-20, 13), (0, 30)),
        ((0, 17), (-5, 17)),
        ((0, 97), (0, 100)),
        ((10, 111), (10, 200)),
        ((0, 7919), (0, 8000)),
        # Composite lengths (4, 6, 9, 15, 21, 25, 49, 91, 121, 169, 7921)
        ((0, 10), (2, 6)),
        ((0, 6), (0, 10)),
        ((0, 9), (0, 15)),
        ((0, 15), (0, 20)),
        ((0, 21), (0, 30)),
        ((0, 25), (0, 30)),
        ((0, 49), (0, 50)),
        ((0, 91), (0, 100)),
        ((0, 121), (0, 130)),
        ((0, 169), (0, 200)),
        ((0, 7921), (0, 8000)),
    ]
    tasks["P127"] = _TaskSpec(
        "intersection",
        [
            (args, lambda enc, e=_ref_intersection(*args): _check_str(e, enc))
            for args in p127_inputs
        ],
    )

    # ------------------------------------------------------------------
    # P128: prod_signs
    # ------------------------------------------------------------------
    rng128 = random.Random(2128)
    p128_inputs: List[Tuple[List[int]]] = [
        ([1, 2, 2, -4],),
        ([0, 1],),
        ([],),
        ([0],),
        ([5],),
        ([-5],),
        ([1],),
        ([-1],),
        ([1, 2, 3, 4],),
        ([-1, -2],),
        ([1, -2, 3, -4],),
        ([-1, -1, -1, -1],),
        ([1, 1, 1, 2, 3, -1, 1],),
        ([-1, 1, -1, 1],),
        ([-1, -2, -3],),
        ([-1, 1, 1, 1],),
        ([0, -5, 3],),
        ([-1, 0, -2],),
        ([0, 0, 0],),
        ([2, 4, 1, 2, -1, -1, 9],),
        ([-1, 1, -1, 1, 0],),
        ([-1] * 99,),
        ([-1] * 100,),
        ([1000, -2000, 3000],),
    ]
    for _ in range(15):
        n = rng128.randint(1, 30)
        if rng128.random() < 0.7:
            arr = [rng128.choice([i for i in range(-20, 21) if i != 0]) for _ in range(n)]
        else:
            arr = [rng128.randint(-20, 20) for _ in range(n)]
        p128_inputs.append((arr,))
    tasks["P128"] = _TaskSpec(
        "prod_signs",
        [
            (args, lambda enc, e=_ref_prod_signs(*args): _check_opt_int(e, enc))
            for args in p128_inputs
        ],
    )

    # ------------------------------------------------------------------
    # P135: can_arrange (no duplicates)
    # ------------------------------------------------------------------
    rng135 = random.Random(2135)
    p135_inputs: List[Tuple[List[int]]] = [
        ([1, 2, 4, 3, 5],),
        ([1, 2, 3],),
        ([],),
        ([5],),
        ([0],),
        ([-3],),
        ([10, 20, 40, 30, 50],),
        ([10, 5],),
        ([1, 4, 2, 5, 6, 7, 8, 9, 10],),
        ([5, 4, 3, 2, 1],),
        ([1, 5, 2, 6, 3, 7],),
        ([4, 8, 5, 7, 3],),
        ([1, 2, 4, 5],),
        ([5, 1, 2, 3, 4],),
        ([1, 2, 3, 5, 4],),
        ([-1, -2, -3],),
        ([-10, -5, -7, -2],),
        ([0, -1],),
        ([-5, -2, 0, 10],),
    ]
    for _ in range(15):
        n = rng135.randint(2, 60)
        arr = rng135.sample(range(-200, 201), n)
        if rng135.random() < 0.3:
            arr.sort()
        p135_inputs.append((arr,))
    tasks["P135"] = _TaskSpec(
        "can_arrange",
        _make_int_tests(p135_inputs, _ref_can_arrange),
    )

    return tasks


_TASKS: Dict[str, _TaskSpec] = _build_tasks()


# ---------------------------------------------------------------------------
# Isolated subprocess execution
# ---------------------------------------------------------------------------

def _run_submission(spec: _TaskSpec, code: str, timeout: float = TIMEOUT_SECONDS) -> Optional[List[Any]]:
    nonce = secrets.token_hex(16)
    tmpdir: Optional[str] = None
    r_fd: Optional[int] = None
    w_fd: Optional[int] = None
    proc: Optional[subprocess.Popen] = None
    sel: Optional[selectors.BaseSelector] = None

    try:
        tmpdir = tempfile.mkdtemp(prefix="grader_")
        r_fd, w_fd = os.pipe()

        payload = json.dumps(
            {
                "w_fd": w_fd,
                "nonce": nonce,
                "code": code,
                "fn_name": spec.fn_name,
                "provide_poly": spec.provide_poly,
                "tests": spec.encoded_inputs,
            }
        ).encode("utf-8")

        env = os.environ.copy()
        env["OPENBLAS_NUM_THREADS"] = "1"
        env["OMP_NUM_THREADS"] = "1"
        env["MKL_NUM_THREADS"] = "1"
        env["NUMEXPR_NUM_THREADS"] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"

        proc = subprocess.Popen(
            [sys.executable, "-c", _RUNNER_SCRIPT],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            pass_fds=(w_fd,),
            start_new_session=True,
            cwd=tmpdir,
            env=env,
        )

        # Parent must close write end immediately so EOF works cleanly
        os.close(w_fd)
        w_fd = None

        assert proc.stdin is not None
        stdin_fd = proc.stdin.fileno()
        os.set_blocking(stdin_fd, False)
        os.set_blocking(r_fd, False)

        sel = selectors.DefaultSelector()
        sel.register(stdin_fd, selectors.EVENT_WRITE, data="stdin")
        sel.register(r_fd, selectors.EVENT_READ, data="result")

        view = memoryview(payload)
        written = 0
        total_in = len(payload)
        stdin_open = True
        result_open = True
        chunks: List[bytes] = []
        total_out = 0
        deadline = time.monotonic() + timeout
        timed_out = False
        overflowed = False

        while result_open or stdin_open:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                timed_out = True
                break
            events = sel.select(timeout=remaining)
            if not events:
                timed_out = True
                break
            for key, _ in events:
                if key.data == "stdin":
                    try:
                        n = os.write(stdin_fd, view[written : written + 65536])
                        if n <= 0:
                            raise BrokenPipeError()
                        written += n
                        if written >= total_in:
                            sel.unregister(stdin_fd)
                            proc.stdin.close()
                            stdin_open = False
                    except BlockingIOError:
                        pass
                    except OSError:
                        try:
                            sel.unregister(stdin_fd)
                        except (KeyError, ValueError):
                            pass
                        try:
                            proc.stdin.close()
                        except OSError:
                            pass
                        stdin_open = False
                elif key.data == "result":
                    try:
                        chunk = os.read(r_fd, 65536)
                        if not chunk:
                            sel.unregister(r_fd)
                            result_open = False
                        else:
                            total_out += len(chunk)
                            if total_out > MAX_RESPONSE_BYTES:
                                overflowed = True
                                sel.unregister(r_fd)
                                result_open = False
                                break
                            chunks.append(chunk)
                    except BlockingIOError:
                        pass
                    except OSError:
                        try:
                            sel.unregister(r_fd)
                        except (KeyError, ValueError):
                            pass
                        result_open = False
            if overflowed:
                break

        if timed_out or overflowed:
            return None

        remaining = max(0.1, deadline - time.monotonic())
        try:
            rc = proc.wait(timeout=min(1.0, remaining))
        except subprocess.TimeoutExpired:
            return None

        if rc != 0:
            return None

        raw_out = b"".join(chunks)
        if not raw_out:
            return None

        resp = json.loads(raw_out.decode("utf-8"))
        if not isinstance(resp, dict):
            return None
        if resp.get("nonce") != nonce or resp.get("ok") is not True:
            return None
        results = resp.get("results")
        if not isinstance(results, list) or len(results) != len(spec.checkers):
            return None
        return results
    except Exception:
        return None
    finally:
        if sel is not None:
            try:
                sel.close()
            except Exception:
                pass
        if proc is not None:
            if proc.stdin is not None:
                try:
                    proc.stdin.close()
                except Exception:
                    pass
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
            try:
                proc.wait(timeout=1.0)
            except Exception:
                pass
        if r_fd is not None:
            try:
                os.close(r_fd)
            except OSError:
                pass
        if w_fd is not None:
            try:
                os.close(w_fd)
            except OSError:
                pass
        if tmpdir is not None:
            shutil.rmtree(tmpdir, ignore_errors=True)


def verify(task_id: str, code: str) -> str:
    """Verify submitted Python `code` against the hidden tests for `task_id`.

    Returns "PASS" if the submission passes all tests within the time limit,
    and "FAIL" otherwise. Never raises.
    """
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL"
        spec = _TASKS.get(task_id)
        if spec is None:
            return "FAIL"
        if len(code.encode("utf-8", errors="replace")) > MAX_CODE_BYTES:
            return "FAIL"

        results = _run_submission(spec, code)
        if results is None:
            return "FAIL"

        for checker, enc_res in zip(spec.checkers, results):
            if not checker(enc_res):
                return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
