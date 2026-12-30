"""Hidden grader for function-level coding tasks.

Exposes:
    verify(task_id: str, code: str) -> str   # returns "PASS" or "FAIL"
"""

from __future__ import annotations

import decimal
import json
import math
import os
import random
import secrets
import select
import signal
import subprocess
import sys
import tempfile
import time
from typing import Any, Callable, Dict, List, Tuple


# ---------------------------------------------------------------------------
# Subprocess runner script (executed in an isolated child Python process)
# ---------------------------------------------------------------------------

_RUNNER_SCRIPT = r'''
import builtins as _builtins
import io as _io
import json as _json
import math as _math
import numbers as _numbers
import os as _os
import resource as _resource
import sys as _sys


def _main():
    _w_fd = int(_sys.argv[1])
    _os_write = _os.write
    _os_close = _os.close
    _json_dumps = _json.dumps
    _json_loads = _json.loads
    _isinstance = _builtins.isinstance
    _type = _builtins.type
    _bool = _builtins.bool
    _int = _builtins.int
    _float = _builtins.float
    _str = _builtins.str
    _list = _builtins.list
    _tuple = _builtins.tuple
    _dict = _builtins.dict
    _set = _builtins.set
    _complex = _builtins.complex
    _object = _builtins.object
    _len = _builtins.len
    _getattr = _builtins.getattr
    _callable = _builtins.callable
    _compile = _builtins.compile
    _exec = _builtins.exec
    _isfinite = _math.isfinite
    _Integral = _numbers.Integral
    _Real = _numbers.Real

    def _send(obj):
        data = (_json_dumps(obj, separators=(",", ":")) + "\n").encode("utf-8")
        mv = memoryview(data)
        total = 0
        n = _len(data)
        while total < n:
            written = _os_write(_w_fd, mv[total:])
            if written <= 0:
                raise OSError("short write")
            total += written

    try:
        raw_payload = _sys.stdin.buffer.read()
        # Close stdin fd and replace with /dev/null so user code cannot read payload or hang on input()
        try:
            _devnull = _os.open(_os.devnull, _os.O_RDONLY)
            _os.dup2(_devnull, 0)
            _os_close(_devnull)
        except OSError:
            pass
        _sys.stdin = _io.StringIO("")

        payload = _json_loads(raw_payload.decode("utf-8"))
        del raw_payload

        code = payload["code"]
        func_name = payload["func_name"]
        cases = payload["cases"]
        token = payload["token"]
        cpu_limit = payload["cpu_limit"]
        inject_poly = payload.get("inject_poly", False)
        del payload

        # Set conservative OS resource limits that do not break numpy
        try:
            soft, hard = _resource.getrlimit(_resource.RLIMIT_CPU)
            new_soft = cpu_limit if soft == _resource.RLIM_INFINITY else min(soft, cpu_limit)
            new_hard = hard
            _resource.setrlimit(_resource.RLIMIT_CPU, (new_soft, new_hard))
        except Exception:
            pass
        try:
            _resource.setrlimit(_resource.RLIMIT_CORE, (0, 0))
        except Exception:
            pass
        try:
            fsize = 16 * 1024 * 1024
            soft, hard = _resource.getrlimit(_resource.RLIMIT_FSIZE)
            new_soft = fsize if soft == _resource.RLIM_INFINITY else min(soft, fsize)
            _resource.setrlimit(_resource.RLIMIT_FSIZE, (new_soft, hard))
        except Exception:
            pass

        def _decode_arg(v):
            if _type(v) is _list:
                return [_decode_arg(x) for x in v]
            if _type(v) is _dict and "__tag__" in v:
                tag = v["__tag__"]
                if tag == "tuple":
                    return _tuple(_decode_arg(x) for x in v["v"])
                if tag == "set":
                    return _set(_decode_arg(x) for x in v["v"])
                if tag == "bytes":
                    return v["v"].encode("utf-8")
                if tag == "complex":
                    return _complex(v["r"], v["i"])
                if tag == "object":
                    return _object()
                if tag == "dict":
                    return {_decode_arg(k): _decode_arg(val) for k, val in v["v"]}
            return v

        def _encode_val(val, depth=0):
            if depth > 4:
                return {"t": "err", "v": "depth"}
            if val is None:
                return {"t": "none", "v": None}
            typ = _type(val)
            mod = _getattr(typ, "__module__", "")
            if mod == "numpy" and _getattr(val, "ndim", None) == 0:
                item_fn = _getattr(val, "item", None)
                if _callable(item_fn):
                    val = item_fn()
                    typ = _type(val)
            if typ is _bool or _isinstance(val, _bool):
                return {"t": "bool", "v": _bool(val)}
            if typ is _int or _isinstance(val, _Integral):
                iv = _int(val)
                if iv.bit_length() > 4096:
                    return {"t": "err", "v": "huge_int"}
                return {"t": "int", "v": iv}
            if typ is _float or _isinstance(val, _Real):
                fv = _float(val)
                if not _isfinite(fv):
                    return {"t": "err", "v": "nonfinite"}
                return {"t": "float", "v": fv}
            if typ is _str or _isinstance(val, _str):
                sv = _str(val)
                if _len(sv) > 20000:
                    return {"t": "err", "v": "huge_str"}
                return {"t": "str", "v": sv}
            if typ is _list:
                if _len(val) > 20000:
                    return {"t": "err", "v": "huge_list"}
                return {"t": "list", "v": [_encode_val(x, depth + 1) for x in val]}
            if typ is _tuple:
                if _len(val) > 20000:
                    return {"t": "err", "v": "huge_tuple"}
                return {"t": "tuple", "v": [_encode_val(x, depth + 1) for x in val]}
            return {"t": "other", "v": _getattr(typ, "__name__", "unknown")}

        user_ns = {
            "__name__": "__submission__",
            "__builtins__": _builtins,
        }
        if inject_poly:
            _pow = _math.pow
            _sum = _builtins.sum
            _enumerate = _builtins.enumerate

            def poly(xs: list, x: float):
                return _sum([coeff * _pow(x, i) for i, coeff in _enumerate(xs)])

            user_ns["poly"] = poly

        compiled = _compile(code, "<submission>", "exec")
        _exec(compiled, user_ns)

        fn = user_ns.get(func_name)
        if not _callable(fn):
            _send({"err": "missing_function"})
            return

        for idx, raw_args in _builtins.enumerate(cases):
            args = [_decode_arg(a) for a in raw_args]
            res = fn(*args)
            _send({"i": idx, "r": _encode_val(res)})

        _send({"done": token})
    except BaseException as exc:
        try:
            _send({"err": _type(exc).__name__})
        except Exception:
            pass
    finally:
        try:
            _os_close(_w_fd)
        except OSError:
            pass


_main()
'''


# ---------------------------------------------------------------------------
# Tagged-value validators (run in parent process on JSON from child)
# ---------------------------------------------------------------------------

def _is_bool_val(enc: Dict[str, Any], expected: bool) -> bool:
    return enc.get("t") == "bool" and enc.get("v") is expected


def _is_int_val(enc: Dict[str, Any], expected: int) -> bool:
    return enc.get("t") == "int" and type(enc.get("v")) is int and enc.get("v") == expected


def _is_str_val(enc: Dict[str, Any], expected: str) -> bool:
    return enc.get("t") == "str" and enc.get("v") == expected


def _is_opt_int_val(enc: Dict[str, Any], expected: Any) -> bool:
    if expected is None:
        return enc.get("t") == "none" and enc.get("v") is None
    return _is_int_val(enc, expected)


def _is_int_list_val(enc: Dict[str, Any], expected: List[int]) -> bool:
    if enc.get("t") != "list":
        return False
    items = enc.get("v")
    if not isinstance(items, list) or len(items) != len(expected):
        return False
    for elem, exp in zip(items, expected):
        if not isinstance(elem, dict) or not _is_int_val(elem, exp):
            return False
    return True


def _is_str_bool_tuple_val(enc: Dict[str, Any], expected: Tuple[str, bool]) -> bool:
    if enc.get("t") != "tuple":
        return False
    items = enc.get("v")
    if not isinstance(items, list) or len(items) != 2:
        return False
    return (
        isinstance(items[0], dict)
        and isinstance(items[1], dict)
        and _is_str_val(items[0], expected[0])
        and _is_bool_val(items[1], expected[1])
    )


def _is_real_close(
    enc: Dict[str, Any],
    expected: float,
    rel_tol: float = 1e-6,
    abs_tol: float = 1e-9,
) -> bool:
    if enc.get("t") not in ("float", "int"):
        return False
    val = enc.get("v")
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return False
    fval = float(val)
    if not math.isfinite(fval):
        return False
    return math.isclose(fval, expected, rel_tol=rel_tol, abs_tol=abs_tol)


def _eval_poly_decimal(xs: List[float], x_dec: decimal.Decimal) -> decimal.Decimal:
    res = decimal.Decimal(0)
    for c in reversed(xs):
        res = res * x_dec + decimal.Decimal.from_float(float(c))
    return res


def _check_poly_zero(xs: List[float], enc: Dict[str, Any]) -> bool:
    if enc.get("t") not in ("float", "int"):
        return False
    raw = enc.get("v")
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return False
    x = float(raw)
    if not math.isfinite(x):
        return False

    # Cauchy's root bound rejects wildly out-of-range answers immediately
    lead = abs(float(xs[-1]))
    if lead == 0.0:
        return False
    cauchy_bound = 1.0 + max(abs(float(c)) / lead for c in xs[:-1])
    if abs(x) > 2.0 * cauchy_bound + 1.0:
        return False

    with decimal.localcontext() as ctx:
        ctx.prec = 80
        xd = decimal.Decimal.from_float(x)
        fx = _eval_poly_decimal(xs, xd)
        if fx == 0:
            return True

        # IVT sign-change check within eps = 1e-4 * max(1, |x|)
        eps = decimal.Decimal("1e-4") * max(decimal.Decimal(1), abs(xd))
        fl = _eval_poly_decimal(xs, xd - eps)
        fr = _eval_poly_decimal(xs, xd + eps)
        if fl == 0 or fr == 0 or (fl < 0 < fr) or (fr < 0 < fl):
            return True

        # Fallback for even-multiplicity roots or loose residual stopping tolerances
        ax = max(decimal.Decimal(1), abs(xd))
        scale = decimal.Decimal(0)
        p = decimal.Decimal(1)
        for c in xs:
            scale += abs(decimal.Decimal.from_float(float(c))) * p
            p *= ax
        return abs(fx) <= decimal.Decimal("1e-6") * scale


# ---------------------------------------------------------------------------
# Reference oracles for test suite generation
# ---------------------------------------------------------------------------

def _ref_has_close_elements(numbers: List[float], threshold: float) -> bool:
    s = sorted(numbers)
    for i in range(len(s) - 1):
        if s[i + 1] - s[i] < threshold:
            return True
    return False


def _ref_parse_nested_parens(paren_string: str) -> List[int]:
    out = []
    for group in paren_string.split(" "):
        if not group:
            continue
        depth = 0
        best = 0
        for ch in group:
            if ch == "(":
                depth += 1
                if depth > best:
                    best = depth
            else:
                depth -= 1
        out.append(best)
    return out


def _ref_rolling_max(numbers: List[int]) -> List[int]:
    res: List[int] = []
    cur = None
    for x in numbers:
        if cur is None or x > cur:
            cur = x
        res.append(cur)
    return res


def _ref_fibfib_table(max_n: int) -> List[int]:
    tbl = [0, 0, 1]
    while len(tbl) <= max_n:
        tbl.append(tbl[-1] + tbl[-2] + tbl[-3])
    return tbl


def _ref_is_simple_power(x: int, n: int) -> bool:
    if x == 1:
        return True
    if n <= 1:
        return False
    p = 1
    while p < x:
        p *= n
    return p == x


def _ref_closest_integer(value: str) -> int:
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        ctx.rounding = decimal.ROUND_HALF_UP
        return int(decimal.Decimal(value).to_integral_value())


def _ref_choose_num(x: int, y: int) -> int:
    if x > y:
        return -1
    if y % 2 == 0:
        return y
    if x == y:
        return -1
    return y - 1


def _ref_reverse_delete(s: str, c: str) -> Tuple[str, bool]:
    cs = set(c)
    res = "".join(ch for ch in s if ch not in cs)
    return (res, res == res[::-1])


def _ref_get_odd_collatz(n: int) -> List[int]:
    odds = []
    cur = n
    while True:
        if cur % 2 == 1:
            odds.append(cur)
        if cur == 1:
            break
        if cur % 2 == 0:
            cur //= 2
        else:
            cur = 3 * cur + 1
    odds.sort()
    return odds


def _ref_is_sorted(lst: List[int]) -> bool:
    counts: Dict[int, int] = {}
    for i, x in enumerate(lst):
        counts[x] = counts.get(x, 0) + 1
        if counts[x] > 2:
            return False
        if i > 0 and lst[i - 1] > x:
            return False
    return True


def _ref_is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    d = 3
    while d * d <= n:
        if n % d == 0:
            return False
        d += 2
    return True


def _ref_intersection(i1: Tuple[int, int], i2: Tuple[int, int]) -> str:
    l = max(i1[0], i2[0])
    r = min(i1[1], i2[1])
    length = r - l
    return "YES" if length >= 2 and _ref_is_prime(length) else "NO"


def _ref_prod_signs(arr: List[int]) -> Any:
    if not arr:
        return None
    sign = 1
    total = 0
    for x in arr:
        if x == 0:
            sign = 0
        elif x < 0:
            sign = -sign
        total += abs(x)
    return sign * total


def _ref_can_arrange(arr: List[int]) -> int:
    ans = -1
    for i in range(1, len(arr)):
        if arr[i] < arr[i - 1]:
            ans = i
    return ans


# ---------------------------------------------------------------------------
# Tagged argument helpers for JSON serialization to child
# ---------------------------------------------------------------------------

def _tag_tuple(items: List[Any]) -> Dict[str, Any]:
    return {"__tag__": "tuple", "v": items}


def _tag_set(items: List[Any]) -> Dict[str, Any]:
    return {"__tag__": "set", "v": items}


def _tag_bytes(s: str) -> Dict[str, Any]:
    return {"__tag__": "bytes", "v": s}


def _tag_complex(r: float, i: float) -> Dict[str, Any]:
    return {"__tag__": "complex", "r": r, "i": i}


def _tag_object() -> Dict[str, Any]:
    return {"__tag__": "object"}


def _tag_dict(pairs: List[List[Any]]) -> Dict[str, Any]:
    return {"__tag__": "dict", "v": pairs}


# ---------------------------------------------------------------------------
# Per-task test suite builders
# ---------------------------------------------------------------------------

def _build_p000() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    rng = random.Random(2026000)
    raw_cases: List[Tuple[List[float], float]] = [
        # Docstring examples
        ([1.0, 2.0, 3.0], 0.5),
        ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
        # Empty and single-element
        ([], 0.5),
        ([], 0.0),
        ([1.0], 10.0),
        ([0.0], 1.0),
        # Exact boundary equality (strict < using exact binary floats)
        ([1.0, 1.5], 0.5),
        ([1.0, 2.0, 3.0], 1.0),
        ([0.0, 0.25, 0.5], 0.25),
        ([-1.0, -0.5, 0.0], 0.5),
        ([1.0, 1.125, 1.25], 0.125),
        # Strictly closer than threshold
        ([1.0, 1.4999], 0.5),
        ([1.0, 1.0 + 1e-7], 1e-6),
        ([1.0, 1.0 + 1e-5], 1e-6),
        # Duplicates (distance == 0)
        ([1.0, 1.0], 0.5),
        ([1.0, 2.0, 3.0, 1.0], 0.001),
        ([0.0, 0.0], 1e-9),
        # Zero threshold (never strictly closer than 0)
        ([1.0, 2.0, 3.0], 0.0),
        ([1.0, 1.0], 0.0),
        # Non-adjacent close elements & descending order (catches missing abs / adjacent-only checks)
        ([1.0, 10.0, 1.1], 0.2),
        ([100.0, 50.0, 0.0, 50.05], 0.1),
        ([10.0, 5.0, 1.0], 0.5),
        ([1.0, 5.0, 10.0], 0.5),
        # Negative values
        ([-5.0, -2.0, -1.8], 0.3),
        ([-5.0, -2.0, 0.0], 1.5),
        ([-1.0, -1.5, -2.0], 0.5),
        ([-100.0, 100.0, -99.75], 0.5),
        # Moderate-sized lists (still fast for O(n^2))
        ([float(i) for i in range(150)], 0.5),
        ([float(i) for i in range(150)], 1.0),
        ([float(i) for i in range(150)], 1.0625),
        ([float(i) for i in range(150)] + [0.125], 0.25),
    ]
    for _ in range(15):
        n = rng.randint(2, 40)
        # Use dyadic multiples of 1/16 to avoid float boundary ambiguity
        nums = [rng.randint(-400, 400) / 16.0 for _ in range(n)]
        thr = rng.choice([0.125, 0.25, 0.5, 1.0, 2.0, 5.0])
        raw_cases.append((nums, thr))

    args_list = [[nums, thr] for nums, thr in raw_cases]
    checks = [
        (lambda exp: (lambda enc: _is_bool_val(enc, exp)))(_ref_has_close_elements(nums, thr))
        for nums, thr in raw_cases
    ]
    return args_list, checks


def _build_p002() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    rng = random.Random(2026002)
    nums = [
        3.5,
        1.33,
        123.456,
        0.5,
        0.1,
        0.9,
        0.999999,
        0.0001,
        5e-5,
        1.0,
        5.0,
        100.0,
        3.05,
        10.005,
        7.00025,
        3.6,
        3.75,
        3.99,
        12.5,
        99999.125,
        123456.789,
        1000000.0005,
        0.125,
        42.875,
        2.00001,
    ]
    for _ in range(20):
        base = rng.choice([0, 1, 10, 500, 10000])
        frac = rng.randint(1, 99999) / 100000.0
        nums.append(float(base) + frac)

    args_list = [[x] for x in nums]
    checks = [
        (lambda exp: (lambda enc: _is_real_close(enc, exp, rel_tol=1e-6, abs_tol=1e-9)))(x % 1.0)
        for x in nums
    ]
    return args_list, checks


def _build_p006() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    rng = random.Random(2026006)

    def _gen_balanced(max_depth: int, cur_depth: int = 0) -> str:
        if cur_depth >= max_depth:
            return ""
        parts = []
        count = rng.randint(1, 3) if cur_depth == 0 else rng.randint(0, 2)
        for _ in range(count):
            inner = _gen_balanced(max_depth, cur_depth + 1) if rng.random() < 0.7 else ""
            parts.append("(" + inner + ")")
        return "".join(parts)

    strings = [
        "(()()) ((())) () ((())()())",
        "()",
        "(())",
        "((()))",
        "()()()",
        "(()())",
        "((()())(()))",
        "(((()))) ((())) (()) ()",
        "() (()) ((())) (((())))",
        "((()))(())(((())))",
        "()((()))()(((())))()",
        "(()(()(())))",
        "((()())) (()(())) (((()))()) (()()(()))",
        "()() ()()() ()()()()",
        "(" * 20 + ")" * 20,
        "(" * 50 + ")" * 50,
        "() " + "(" * 30 + ")" * 30 + " ()()()",
        "((())) () (()()) (((()))) ()",
    ]
    for _ in range(20):
        k = rng.randint(1, 8)
        groups = [_gen_balanced(rng.randint(1, 7)) for _ in range(k)]
        strings.append(" ".join(groups))

    args_list = [[s] for s in strings]
    checks = [
        (lambda exp: (lambda enc: _is_int_list_val(enc, exp)))(_ref_parse_nested_parens(s))
        for s in strings
    ]
    return args_list, checks


def _build_p009() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    rng = random.Random(2026009)
    lists: List[List[int]] = [
        [1, 2, 3, 2, 3, 4, 2],
        [],
        [0],
        [5],
        [-5],
        [0, -1, -2],
        [-5, 0, -3, -1],
        [-5, -3, -4, -1, -2],
        [-1, -2, -3, -4],
        [-10**12, -10**12 - 5, -10**11],
        [1, 2, 3, 4, 5],
        [5, 4, 3, 2, 1],
        [3, 3, 3, 3],
        [0, 0, 0],
        [10, 1, 2, 3, 4, 5],
        [1, 2, 3, 4, 5, 100],
        [-10, 10, -20, 20, -30, 30],
        [10**15, -10**15, 10**15 + 1],
        [rng.randint(-1000, 1000) for _ in range(500)],
        [rng.randint(-10000, 10000) for _ in range(1000)],
    ]
    for _ in range(15):
        n = rng.randint(1, 40)
        lists.append([rng.randint(-50, 50) for _ in range(n)])

    args_list = [[arr] for arr in lists]
    checks = [
        (lambda exp: (lambda enc: _is_int_list_val(enc, exp)))(_ref_rolling_max(arr))
        for arr in lists
    ]
    return args_list, checks


def _build_p022() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    rng = random.Random(2026022)
    # Note: deliberately exclude bool values (True/False) and int subclasses so both
    # isinstance(x, int) and type(x) is int are accepted.
    raw_cases: List[Tuple[List[Any], List[int]]] = [
        (["a", 3.14, 5], [5]),
        ([1, 2, 3, "abc", _tag_dict([]), []], [1, 2, 3]),
        ([], []),
        (
            [
                "1",
                "2",
                "-3",
                "0",
                "",
                1.0,
                2.0,
                0.0,
                -5.0,
                3.14,
                None,
                _tag_dict([[1, 2]]),
                [1, 2],
                _tag_tuple([3]),
                _tag_set([4, 5]),
                _tag_complex(5.0, 0.0),
                _tag_complex(1.0, 2.0),
                _tag_bytes("123"),
                _tag_object(),
            ],
            [],
        ),
        ([0, -1, 5, -1, 0, 100, -999, 10**15], [0, -1, 5, -1, 0, 100, -999, 10**15]),
        (
            [
                0,
                0.0,
                "0",
                -5,
                -5.0,
                "-5",
                3,
                3.0,
                "3",
                _tag_complex(3.0, 0.0),
                [3],
                _tag_tuple([3]),
                _tag_dict([[3, 3]]),
                _tag_set([3]),
            ],
            [0, -5, 3],
        ),
        ([9, 3, 3, 1, 9, "9", 9.0, -2, -2], [9, 3, 3, 1, 9, -2, -2]),
        ([None, 0, None], [0]),
        ([_tag_object(), -10**18, _tag_bytes("0"), 10**18], [-10**18, 10**18]),
    ]

    for _ in range(15):
        n = rng.randint(5, 60)
        vals: List[Any] = []
        exp: List[int] = []
        for _ in range(n):
            kind = rng.randint(0, 9)
            if kind <= 2:
                iv = rng.randint(-1000, 1000)
                vals.append(iv)
                exp.append(iv)
            elif kind == 3:
                vals.append(float(rng.randint(-20, 20)))
            elif kind == 4:
                vals.append(rng.randint(-100, 100) / 4.0 + 0.125)
            elif kind == 5:
                vals.append(str(rng.randint(-50, 50)))
            elif kind == 6:
                vals.append(None)
            elif kind == 7:
                vals.append([rng.randint(0, 5)])
            elif kind == 8:
                vals.append(_tag_tuple([rng.randint(0, 5)]))
            else:
                vals.append(_tag_dict([["k", rng.randint(0, 5)]]))
        raw_cases.append((vals, exp))

    args_list = [[vals] for vals, _ in raw_cases]
    checks = [
        (lambda exp: (lambda enc: _is_int_list_val(enc, exp)))(exp)
        for _, exp in raw_cases
    ]
    return args_list, checks


def _build_p023() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    strings = [
        "",
        "abc",
        "x",
        " ",
        "   ",
        "\t\n\r ",
        "  abc  ",
        "hello world",
        "aaaaaa",
        "\x00",
        "abc\x00def",
        "caf\u00e9",
        "\u65e5\u672c\u8a9e",
        "\U0001f600\U0001f680\U0001f389",
        "\u03b1\u03b2\u03b3\u03b4\u03b5",
        "a\u00e9b\u65e5\u672c\U0001f600",
        "hello, world! 123\n",
        "0123456789" * 10,
        "a" * 1000,
        "ab" * 2500,
        "x" * 10000,
    ]
    args_list = [[s] for s in strings]
    checks = [
        (lambda exp: (lambda enc: _is_int_val(enc, exp)))(len(s))
        for s in strings
    ]
    return args_list, checks


def _build_p032() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    rng = random.Random(2026032)
    polys: List[List[float]] = [
        # Docstring examples
        [1, 2],
        [-6, 11, -6, 1],
        # Linear (positive/negative leading, zero root, large roots, fractional)
        [0, 1],
        [0, -5],
        [-10, 2],
        [10, -2],
        [100, -1],
        [-100, -1],
        [7, 3],
        [-2.5, 0.5],
        [1000, 3],
        # Cubic (zero derivative at 0, negative leading, complex pairs, multiple roots, floats)
        [1, 0, 0, 1],
        [-8, 0, 0, 1],
        [27, 0, 0, -1],
        [0, 1, 0, 1],
        [1, 1, 1, 1],
        [-1, 0, 1, -1],
        [5, -1, 0, -2],
        [2, 1, 2, 1],
        [-1, 1, -1, 1],
        [4, -8, 5, -1],
        [-8, 12, -6, 1],
        [1.5, -2.5, 0.5, 1.25],
        [-24, 26, -9, 1],
        # Degree 5, 7, 9
        [-1, 0, 0, 0, 0, 1],
        [32, 0, 0, 0, 0, 1],
        [-120, 274, -225, 85, -15, 1],
        [1, -2, 3, -4, 5, -6],
        [1, -2, 3, -4, 5, -6, 7, -8],
        [-3, 1, 0, -2, 0, 1, 0, -1, 2, 1],
        [10, -5, 3, -2, 1, -1, 2, -1, 1, -2],
    ]
    for _ in range(15):
        deg = rng.choice([1, 3, 5, 7])
        coeffs = [rng.randint(-10, 10) for _ in range(deg)]
        lead = rng.choice([-5, -3, -2, -1, 1, 2, 3, 5])
        coeffs.append(lead)
        polys.append(coeffs)

    args_list = [[xs] for xs in polys]
    checks = [
        (lambda coeff_list: (lambda enc: _check_poly_zero(coeff_list, enc)))(xs)
        for xs in polys
    ]
    return args_list, checks


def _build_p039() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    expected = [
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
    args_list = [[n] for n, _ in expected]
    checks = [
        (lambda exp: (lambda enc: _is_int_val(enc, exp)))(val)
        for _, val in expected
    ]
    return args_list, checks


def _build_p052() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    rng = random.Random(2026052)
    raw_cases: List[Tuple[List[int], int]] = [
        ([1, 2, 4, 10], 100),
        ([1, 20, 4, 10], 5),
        ([], 0),
        ([], -10),
        ([], 100),
        ([1, 2, 5], 5),
        ([1, 2, 4], 5),
        ([5], 5),
        ([4], 5),
        ([6], 5),
        ([0], 0),
        ([-1], 0),
        ([-5], -5),
        ([-6], -5),
        ([10, 1, 2, 3], 5),
        ([1, 2, 10, 3], 5),
        ([1, 2, 3, 10], 5),
        ([4, 4, 4, 4], 5),
        ([-100, -50, -1], 5),
        ([-10, -5, -2], -1),
        ([-10, -5, -1], -1),
        ([-1, 0, 1], -5),
        ([0, 0, 0], 1),
        ([0, 0, 0], 0),
        ([10**12 - 1, -10**12, 0], 10**12),
        ([10**12, -10**12, 0], 10**12),
        (list(range(-250, 250)), 250),
        (list(range(-250, 251)), 250),
    ]
    for _ in range(15):
        n = rng.randint(1, 50)
        t = rng.randint(-50, 50)
        if rng.random() < 0.5:
            arr = [rng.randint(t - 50, t - 1) for _ in range(n)]
        else:
            arr = [rng.randint(t - 50, t + 5) for _ in range(n)]
        raw_cases.append((arr, t))

    args_list = [[arr, t] for arr, t in raw_cases]
    checks = [
        (lambda exp: (lambda enc: _is_bool_val(enc, exp)))(all(x < t for x in arr))
        for arr, t in raw_cases
    ]
    return args_list, checks


def _build_p063() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    ns = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 15, 20, 25, 35, 45, 50, 65, 75, 100, 150, 200]
    tbl = _ref_fibfib_table(max(ns))
    args_list = [[n] for n in ns]
    checks = [
        (lambda exp: (lambda enc: _is_int_val(enc, exp)))(tbl[n])
        for n in ns
    ]
    return args_list, checks


def _build_p076() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    pairs: List[Tuple[int, int]] = [
        # Docstring examples
        (1, 4),
        (2, 2),
        (8, 2),
        (3, 2),
        (3, 1),
        (5, 3),
        # n == 1 and x == 1 boundary cases
        (1, 1),
        (2, 1),
        (100, 1),
        (1, 2),
        (1, 3),
        (1, 10),
        (1, 999),
        # x == n
        (3, 3),
        (7, 7),
        (100, 100),
        # 1 < x < n (reversed argument traps)
        (2, 4),
        (2, 8),
        (3, 9),
        (4, 16),
        # Multiples that are not powers
        (6, 2),
        (10, 2),
        (12, 2),
        (12, 3),
        (18, 3),
        (24, 2),
        (50, 5),
        (200, 10),
        # Powers of different bases
        (8, 4),
        (16, 8),
        (27, 9),
        (32, 4),
        (64, 2),
        (64, 4),
        (64, 8),
        (64, 16),
        (64, 32),
        (128, 2),
        (128, 4),
        (144, 12),
        (1728, 12),
        (2401, 7),
        (14641, 11),
        # Float-log inaccuracy traps (log(x, n) == k - 1e-16)
        (243, 3),
        (1000, 10),
        (125, 5),
        (343, 7),
        (729, 9),
        (2187, 3),
        (1000000, 10),
        (3**15, 3),
        (5**10, 5),
        (7**10, 7),
        # Near-power traps (catches loose float epsilon on log)
        (2**20, 2),
        (2**20 + 1, 2),
        (2**20 - 1, 2),
        (2**30, 2),
        (2**30 + 1, 2),
        (2**40, 2),
        (2**40 + 1, 2),
        (3**20, 3),
        (3**20 + 1, 3),
        (10**12, 10),
        (10**12 + 1, 10),
        # Off-by-one around small powers
        (7, 2),
        (9, 2),
        (15, 2),
        (17, 2),
        (26, 3),
        (28, 3),
        (80, 3),
        (82, 3),
    ]
    args_list = [[x, n] for x, n in pairs]
    checks = [
        (lambda exp: (lambda enc: _is_bool_val(enc, exp)))(_ref_is_simple_power(x, n))
        for x, n in pairs
    ]
    return args_list, checks


def _build_p099() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    values = [
        # Docstring examples
        "10",
        "15.3",
        "14.5",
        "-14.5",
        # Zero representations
        "0",
        "0.0",
        "-0",
        "-0.0",
        "0.00",
        # Halfway (even and odd, positive and negative)
        "0.5",
        "-0.5",
        "1.5",
        "-1.5",
        "2.5",
        "-2.5",
        "3.5",
        "-3.5",
        "4.5",
        "-4.5",
        "15.5",
        "-15.5",
        "100.5",
        "-100.5",
        "999998.5",
        "-999998.5",
        # Trailing zeros
        "14.50",
        "-14.50",
        "0.500",
        "-0.500",
        "2.5000",
        "-2.5000",
        "10.0",
        "-10.0",
        "10.000",
        # Near halfway (safely away from sub-ULP float64 limits)
        "0.4",
        "-0.4",
        "0.6",
        "-0.6",
        "0.4999",
        "-0.4999",
        "0.5001",
        "-0.5001",
        "14.4999",
        "-14.4999",
        "14.5001",
        "-14.5001",
        "-15.3",
        "-15.7",
        "15.7",
        "1.999",
        "-1.999",
        "1.001",
        "-1.001",
        # Pure integers
        "-10",
        "1",
        "-1",
        "123456",
        "-123456",
    ]
    args_list = [[v] for v in values]
    checks = [
        (lambda exp: (lambda enc: _is_int_val(enc, exp)))(_ref_closest_integer(v))
        for v in values
    ]
    return args_list, checks


def _build_p102() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    rng = random.Random(2026102)
    pairs: List[Tuple[int, int]] = [
        # Docstring examples
        (12, 15),
        (13, 12),
        # x > y
        (2, 1),
        (10, 8),
        (100, 2),
        (15, 14),
        (27, 10),
        # x == y (even and odd)
        (2, 2),
        (12, 12),
        (100, 100),
        (1000000, 1000000),
        (1, 1),
        (13, 13),
        (99, 99),
        (1000001, 1000001),
        # Adjacent inclusive boundary tests
        (2, 3),
        (12, 13),
        (100, 101),
        (1, 2),
        (13, 14),
        (99, 100),
        # Both odd, both even, mixed
        (1, 3),
        (13, 15),
        (5, 9),
        (2, 4),
        (12, 14),
        (6, 29),
        (28, 29),
        (33, 12354),
        (33, 12355),
        (5234, 5233),
        # Larger coordinates with modest span (<= 5000 so O(y-x) passes fast)
        (10**6, 10**6 + 500),
        (10**6 + 1, 10**6 + 501),
        (1, 5000),
        (1, 5001),
    ]
    for _ in range(15):
        x = rng.randint(1, 5000)
        y = x + rng.randint(-50, 200)
        if y < 1:
            y = 1
        pairs.append((x, y))

    args_list = [[x, y] for x, y in pairs]
    checks = [
        (lambda exp: (lambda enc: _is_int_val(enc, exp)))(_ref_choose_num(x, y))
        for x, y in pairs
    ]
    return args_list, checks


def _build_p112() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    rng = random.Random(2026112)
    pairs: List[Tuple[str, str]] = [
        # Docstring examples
        ("abcde", "ae"),
        ("abcdef", "b"),
        ("abcdedcba", "ab"),
        # Empty strings
        ("", ""),
        ("", "abc"),
        ("abc", ""),
        ("aba", ""),
        # Delete everything
        ("aaa", "a"),
        ("abcba", "abc"),
        # Single remaining character
        ("aba", "a"),
        ("ab", "a"),
        # Even and odd palindromes
        ("abba", ""),
        ("axbxbxa", "x"),
        ("abccba", "z"),
        ("racecar", "x"),
        ("mXadXam", "X"),
        # Repeated occurrences & substring trap
        ("aaabaaa", "a"),
        ("ababa", "a"),
        ("aabbcc", "b"),
        ("abxba", "ba"),
        ("cba", "abc"),
        ("hello world", "lo"),
        ("abcba", "aa"),
        # Near-palindromes
        ("abca", ""),
        ("abcdba", ""),
        ("abccda", ""),
        ("abxba", "a"),
        # Case sensitivity
        ("Aa", "a"),
        ("Aa", ""),
        ("Abba", ""),
        ("AaA", "b"),
        # Digits, spaces, punctuation
        ("12321", "2"),
        ("a b a", " "),
        ("a!b?a", "!?"),
        # Larger strings
        ("a" * 200 + "b" + "a" * 200, "x"),
        ("xy" * 200 + "z" + "yx" * 200, "y"),
        ("abc" * 150, "a"),
    ]
    alphabet = "abcdef"
    for _ in range(15):
        half = "".join(rng.choice(alphabet) for _ in range(rng.randint(2, 12)))
        if rng.random() < 0.5:
            s = half + half[::-1]
            # inject noise chars to be deleted
            noise = rng.choice(["x", "xy", "z"])
            s = noise[0] + s[: len(s) // 2] + noise[-1] + s[len(s) // 2 :]
            c = noise
        else:
            s = "".join(rng.choice(alphabet) for _ in range(rng.randint(3, 20)))
            c = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 4)))
        pairs.append((s, c))

    args_list = [[s, c] for s, c in pairs]
    checks = [
        (lambda exp: (lambda enc: _is_str_bool_tuple_val(enc, exp)))(_ref_reverse_delete(s, c))
        for s, c in pairs
    ]
    return args_list, checks


def _build_p123() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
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
        11,
        12,
        14,
        15,
        16,
        21,
        27,
        31,
        64,
        97,
        100,
        255,
        871,
        1024,
        6171,
        77031,
        837799,
        1000000,
    ]
    args_list = [[n] for n in ns]
    checks = [
        (lambda exp: (lambda enc: _is_int_list_val(enc, exp)))(_ref_get_odd_collatz(n))
        for n in ns
    ]
    return args_list, checks


def _build_p124() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    # Unambiguous valid and invalid dates where literal Rule 2, strict mm-dd-yyyy regex,
    # and datetime.strptime all agree.
    cases: List[Tuple[str, bool]] = [
        # Docstring examples
        ("03-11-2000", True),
        ("15-01-2012", False),
        ("04-0-2040", False),
        ("06-04-2020", True),
        ("06/04/2020", False),
        # All 31-day months (1, 3, 5, 7, 8, 10, 12) valid boundaries
        ("01-01-2020", True),
        ("01-31-2020", True),
        ("03-01-2021", True),
        ("03-31-2021", True),
        ("05-31-1999", True),
        ("07-31-2022", True),
        ("08-31-2022", True),
        ("10-31-2023", True),
        ("12-01-2024", True),
        ("12-31-2024", True),
        # All 30-day months (4, 6, 9, 11) valid boundaries
        ("04-01-2020", True),
        ("04-30-2020", True),
        ("06-30-2021", True),
        ("09-30-2022", True),
        ("11-30-2023", True),
        # February valid dates (leap years used for day 29)
        ("02-01-2021", True),
        ("02-28-2019", True),
        ("02-28-2021", True),
        ("02-29-2000", True),
        ("02-29-2020", True),
        ("02-29-2024", True),
        # General valid dates
        ("07-04-1976", True),
        ("11-15-2099", True),
        ("09-19-1900", True),
        # Empty string
        ("", False),
        # Month out of range
        ("00-10-2020", False),
        ("13-10-2020", False),
        ("99-01-2020", False),
        ("-1-10-2020", False),
        # Day < 1
        ("01-00-2020", False),
        ("02-00-2020", False),
        ("04-00-2020", False),
        ("12-00-2020", False),
        ("05--1-2020", False),
        # Day 32 for every 31-day month
        ("01-32-2020", False),
        ("03-32-2020", False),
        ("05-32-2020", False),
        ("07-32-2020", False),
        ("08-32-2020", False),
        ("10-32-2020", False),
        ("12-32-2020", False),
        # Day 31 for every 30-day month
        ("04-31-2020", False),
        ("06-31-2020", False),
        ("09-31-2020", False),
        ("11-31-2020", False),
        # Day 30 and 31 for February
        ("02-30-2020", False),
        ("02-31-2020", False),
        ("02-30-2021", False),
        # Wrong separators / missing separators
        ("03/11/2000", False),
        ("03.11.2000", False),
        ("03 11 2000", False),
        ("03112000", False),
        ("03-11/2000", False),
        ("03/11-2000", False),
        # Wrong ordering (dd-mm-yyyy with dd > 12, yyyy-mm-dd)
        ("25-03-2020", False),
        ("31-12-2020", False),
        ("2020-03-11", False),
        ("2020-12-31", False),
        # Wrong number of parts
        ("03-11", False),
        ("03-11-2000-01", False),
        ("03--11-2000", False),
        ("-03-11-2000", False),
        ("03-11-2000-", False),
        ("2020", False),
        # Non-numeric parts
        ("ab-cd-efgh", False),
        ("0a-11-2000", False),
        ("03-1b-2000", False),
        ("03-11-200c", False),
        ("Jan-01-2020", False),
        ("---", False),
    ]
    args_list = [[s] for s, _ in cases]
    checks = [
        (lambda exp: (lambda enc: _is_bool_val(enc, exp)))(exp)
        for _, exp in cases
    ]
    return args_list, checks


def _build_p126() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    rng = random.Random(2026126)
    lists: List[List[int]] = [
        # All docstring examples
        [5],
        [1, 2, 3, 4, 5],
        [1, 3, 2, 4, 5],
        [1, 2, 3, 4, 5, 6],
        [1, 2, 3, 4, 5, 6, 7],
        [1, 3, 2, 4, 5, 6, 7],
        [1, 2, 2, 3, 3, 4],
        [1, 2, 2, 2, 3, 4],
        # Empty, zero, single, pairs
        [],
        [0],
        [0, 0],
        [0, 0, 0],
        [0, 1],
        [1, 0],
        [1, 1],
        [1, 1, 1],
        [5, 5, 5],
        # Triple/quadruple at start, middle, end
        [1, 1, 1, 2, 3],
        [1, 2, 2, 2, 3],
        [1, 2, 3, 3, 3],
        [1, 2, 2, 2, 2, 3],
        # Multiple distinct pairs (must be True)
        [0, 0, 1, 1, 2, 2, 3, 3],
        [1, 1, 2, 2, 3, 3, 4, 4, 5, 5],
        # Unsorted at start, middle, end, with duplicates
        [2, 1, 3, 4, 5],
        [1, 2, 3, 4, 6, 5],
        [5, 4, 3, 2, 1],
        [1, 2, 1],
        [2, 1, 2],
        [1, 2, 2, 1],
        [3, 3, 2, 2],
        # Large non-negative values
        [0, 10**6, 10**6, 10**9],
        [0, 10**6, 10**6, 10**6],
        [0, 10**9, 10**6],
    ]
    for _ in range(18):
        mode = rng.randint(0, 2)
        if mode == 0:
            # Valid sorted with <= 2 occurrences
            arr = []
            for v in sorted(rng.sample(range(0, 100), rng.randint(2, 15))):
                arr.extend([v] * rng.choice([1, 1, 2]))
            lists.append(arr)
        elif mode == 1:
            # Sorted with a triple
            vals = sorted(rng.sample(range(0, 100), rng.randint(2, 12)))
            bad = rng.choice(vals)
            arr = []
            for v in vals:
                arr.extend([v] * (3 if v == bad else rng.choice([1, 2])))
            lists.append(arr)
        else:
            # Unsorted
            arr = [rng.randint(0, 50) for _ in range(rng.randint(3, 20))]
            lists.append(arr)

    args_list = [[arr] for arr in lists]
    checks = [
        (lambda exp: (lambda enc: _is_bool_val(enc, exp)))(_ref_is_sorted(arr))
        for arr in lists
    ]
    return args_list, checks


def _build_p127() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    pairs: List[Tuple[Tuple[int, int], Tuple[int, int]]] = [
        # Docstring samples & example
        ((1, 2), (2, 3)),
        ((-1, 1), (0, 4)),
        ((-3, -1), (-5, 5)),
        ((1, 3), (2, 4)),
        # Disjoint intervals (including negative diffs with prime magnitudes)
        ((1, 2), (4, 5)),
        ((4, 5), (1, 2)),
        ((1, 2), (5, 8)),
        ((-10, -8), (-3, -1)),
        ((10, 20), (-20, -10)),
        # Touching intervals (length 0)
        ((0, 5), (5, 10)),
        ((5, 10), (0, 5)),
        # Degenerate point intervals (start == end)
        ((3, 3), (3, 3)),
        ((3, 3), (0, 10)),
        ((0, 10), (3, 3)),
        # Length 1
        ((0, 1), (0, 1)),
        ((-5, -4), (-10, 0)),
        # Prime lengths (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 97, 997, 7919)
        ((0, 2), (0, 2)),
        ((-5, 5), (-3, -1)),
        ((0, 3), (0, 3)),
        ((-10, -2), (-7, -1)),
        ((-5, 5), (-2, 10)),
        ((0, 20), (5, 16)),
        ((5, 16), (0, 20)),
        ((-20, 0), (-15, -2)),
        ((10, 40), (20, 37)),
        ((0, 50), (10, 29)),
        ((0, 100), (10, 33)),
        ((0, 100), (10, 39)),
        ((0, 100), (10, 41)),
        ((0, 200), (50, 147)),
        ((-500, 1000), (0, 997)),
        ((0, 10000), (1000, 8919)),
        # Even composites
        ((0, 4), (0, 4)),
        ((-10, -2), (-8, -1)),
        ((0, 10), (2, 10)),
        ((0, 200), (50, 150)),
        # Squares of primes (catches int(sqrt(n)) missing +1)
        ((0, 10), (1, 10)),       # 9 = 3^2
        ((0, 30), (5, 30)),       # 25 = 5^2
        ((0, 60), (10, 59)),      # 49 = 7^2
        ((0, 200), (10, 131)),    # 121 = 11^2
        ((0, 200), (10, 179)),    # 169 = 13^2
        ((0, 400), (10, 299)),    # 289 = 17^2
        ((0, 1000), (10, 851)),   # 841 = 29^2
        # Odd composites with larger prime factors
        ((0, 20), (5, 20)),       # 15
        ((0, 30), (5, 26)),       # 21
        ((0, 50), (10, 45)),      # 35
        ((0, 100), (10, 87)),     # 77 = 7*11
        ((0, 200), (10, 153)),    # 143 = 11*13
        ((0, 300), (10, 231)),    # 221 = 13*17
        ((0, 400), (10, 333)),    # 323 = 17*19
        ((0, 2000), (10, 1011)),  # 1001 = 7*11*13
        ((0, 5000), (10, 4191)),  # 4181 = 37*113
        # Large coordinates with small overlap
        ((10**9, 10**9 + 100), (10**9 + 3, 10**9 + 200)),
        ((10**9, 10**9 + 100), (10**9 + 51, 10**9 + 200)),
        ((-10**9 - 100, -10**9), (-10**9 - 50, -10**9 + 10)),
    ]
    args_list = [[_tag_tuple([a[0], a[1]]), _tag_tuple([b[0], b[1]])] for a, b in pairs]
    checks = [
        (lambda exp: (lambda enc: _is_str_val(enc, exp)))(_ref_intersection(a, b))
        for a, b in pairs
    ]
    return args_list, checks


def _build_p128() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    rng = random.Random(2026128)
    arrays: List[List[int]] = [
        # Docstring examples
        [1, 2, 2, -4],
        [0, 1],
        [],
        # Single elements
        [0],
        [1],
        [-1],
        [42],
        [-42],
        # Zeros in various positions
        [0, 0],
        [0, -5],
        [-5, 0],
        [1, -2, 0, -3],
        [-1, -2, -3, 0],
        # All positive / all negative
        [1, 2, 3, 4],
        [1, 1, 1, 1],
        [-1, -2],
        [-1, -2, -3],
        [-1, -2, -3, -4],
        [-5, -5, -5],
        # Mixed signs
        [1, -2, 3, -4],
        [1, -2, 3, -4, -5],
        [100, -1],
        [-100, 1],
        [-1, 1, -1, 1],
        [-1, 1, 1, 1],
        [-1, 1, 1, 0],
        [10**9, -10**9, 5],
        [10**9, -10**9, -5],
    ]
    for _ in range(18):
        n = rng.randint(1, 50)
        if rng.random() < 0.25:
            arr = [rng.randint(-20, 20) for _ in range(n)]
        else:
            arr = [rng.choice([-1, 1]) * rng.randint(1, 20) for _ in range(n)]
        arrays.append(arr)

    args_list = [[arr] for arr in arrays]
    checks = [
        (lambda exp: (lambda enc: _is_opt_int_val(enc, exp)))(_ref_prod_signs(arr))
        for arr in arrays
    ]
    return args_list, checks


def _build_p135() -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    rng = random.Random(2026135)
    # Precondition: no duplicate values in any input array
    arrays: List[List[int]] = [
        # Docstring examples
        [1, 2, 4, 3, 5],
        [1, 2, 3],
        # Empty and single
        [],
        [5],
        [0],
        [-7],
        # Length 2
        [1, 2],
        [2, 1],
        [-5, -10],
        [-10, -5],
        # Multiple inversions (must return largest index)
        [5, 4, 3, 2, 1],
        [1, 4, 2, 5, 3, 6],
        [4, 8, 5, 7, 3],
        [10, 1, 9, 2, 8, 3],
        # Inversion only at index 1 (catches sorted(arr) and max_so_far bugs)
        [3, 1, 2, 4],
        [5, 1, 2, 3, 4],
        [100, -5, 0, 10, 20],
        # Inversion only at last index
        [1, 2, 3, 4, 0],
        [-10, -5, 0, 5, 3],
        # Value != index
        [10, 20, 40, 30, 50],
        [100, 200, 150, 300],
        # Negatives
        [-1, -2, -3],
        [-5, -3, -1, 0, 2],
        [0, -1, 2, 1],
        [-10, 5, -2, 8],
        # Larger unique arrays
        list(range(200)),
        list(range(200, 0, -1)),
        list(range(100)) + [-1] + list(range(101, 200)),
    ]
    for _ in range(18):
        n = rng.randint(2, 60)
        vals = rng.sample(range(-500, 500), n)
        if rng.random() < 0.25:
            vals.sort()
        arrays.append(vals)

    args_list = [[arr] for arr in arrays]
    checks = [
        (lambda exp: (lambda enc: _is_int_val(enc, exp)))(_ref_can_arrange(arr))
        for arr in arrays
    ]
    return args_list, checks


# ---------------------------------------------------------------------------
# Task registry
# ---------------------------------------------------------------------------

_TASK_CONFIG: Dict[str, Dict[str, Any]] = {
    "P000": {"func": "has_close_elements", "builder": _build_p000, "timeout": 5.0},
    "P002": {"func": "truncate_number", "builder": _build_p002, "timeout": 5.0},
    "P006": {"func": "parse_nested_parens", "builder": _build_p006, "timeout": 5.0},
    "P009": {"func": "rolling_max", "builder": _build_p009, "timeout": 5.0},
    "P022": {"func": "filter_integers", "builder": _build_p022, "timeout": 5.0},
    "P023": {"func": "strlen", "builder": _build_p023, "timeout": 5.0},
    "P032": {"func": "find_zero", "builder": _build_p032, "timeout": 8.0, "inject_poly": True},
    "P039": {"func": "prime_fib", "builder": _build_p039, "timeout": 8.0},
    "P052": {"func": "below_threshold", "builder": _build_p052, "timeout": 5.0},
    "P063": {"func": "fibfib", "builder": _build_p063, "timeout": 8.0},
    "P076": {"func": "is_simple_power", "builder": _build_p076, "timeout": 5.0},
    "P099": {"func": "closest_integer", "builder": _build_p099, "timeout": 5.0},
    "P102": {"func": "choose_num", "builder": _build_p102, "timeout": 5.0},
    "P112": {"func": "reverse_delete", "builder": _build_p112, "timeout": 5.0},
    "P123": {"func": "get_odd_collatz", "builder": _build_p123, "timeout": 5.0},
    "P124": {"func": "valid_date", "builder": _build_p124, "timeout": 5.0},
    "P126": {"func": "is_sorted", "builder": _build_p126, "timeout": 5.0},
    "P127": {"func": "intersection", "builder": _build_p127, "timeout": 5.0},
    "P128": {"func": "prod_signs", "builder": _build_p128, "timeout": 5.0},
    "P135": {"func": "can_arrange", "builder": _build_p135, "timeout": 5.0},
}

_SUITE_CACHE: Dict[str, Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]] = {}


def _get_suite(task_id: str) -> Tuple[List[List[Any]], List[Callable[[Dict[str, Any]], bool]]]:
    suite = _SUITE_CACHE.get(task_id)
    if suite is None:
        suite = _TASK_CONFIG[task_id]["builder"]()
        _SUITE_CACHE[task_id] = suite
    return suite


# ---------------------------------------------------------------------------
# Subprocess execution and verification
# ---------------------------------------------------------------------------

def _kill_proc_group(proc: subprocess.Popen) -> None:
    if proc.returncode is not None:
        return
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        try:
            proc.kill()
        except Exception:
            pass
    try:
        proc.wait(timeout=2.0)
    except Exception:
        pass


def verify(task_id: str, code: str) -> str:
    """Verify submitted Python source `code` against the hidden test suite for `task_id`.

    Returns "PASS" if and only if the submission passes every test case within the time
    limit without raising or producing invalid output; returns "FAIL" otherwise.
    Never raises.
    """
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL"
        cfg = _TASK_CONFIG.get(task_id)
        if cfg is None:
            return "FAIL"
        if "\x00" in code or not code.strip():
            return "FAIL"

        cases, checks = _get_suite(task_id)
        num_cases = len(cases)
        timeout = float(cfg["timeout"])
        token = secrets.token_hex(16)

        payload_bytes = json.dumps(
            {
                "code": code,
                "func_name": cfg["func"],
                "cases": cases,
                "token": token,
                "cpu_limit": int(math.ceil(timeout)) + 2,
                "inject_poly": bool(cfg.get("inject_poly", False)),
            },
            separators=(",", ":"),
        ).encode("utf-8")

        child_env = os.environ.copy()
        child_env["PYTHONDONTWRITEBYTECODE"] = "1"
        child_env["PYTHONUNBUFFERED"] = "1"
        child_env["OMP_NUM_THREADS"] = "1"
        child_env["OPENBLAS_NUM_THREADS"] = "1"
        child_env["MKL_NUM_THREADS"] = "1"
        child_env["NUMEXPR_NUM_THREADS"] = "1"

        r_fd = -1
        w_fd = -1
        proc = None
        payload_file = None

        with tempfile.TemporaryDirectory(prefix="grader_") as workdir:
            try:
                r_fd, w_fd = os.pipe()
                payload_file = tempfile.TemporaryFile()
                payload_file.write(payload_bytes)
                payload_file.seek(0)

                proc = subprocess.Popen(
                    [sys.executable, "-c", _RUNNER_SCRIPT, str(w_fd)],
                    stdin=payload_file,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    cwd=workdir,
                    env=child_env,
                    start_new_session=True,
                    pass_fds=(w_fd,),
                    close_fds=True,
                )
            finally:
                if w_fd >= 0:
                    try:
                        os.close(w_fd)
                    except OSError:
                        pass
                    w_fd = -1
                if payload_file is not None:
                    try:
                        payload_file.close()
                    except Exception:
                        pass
                    payload_file = None

            try:
                deadline = time.monotonic() + timeout
                buf = bytearray()
                max_buf = 4 * 1024 * 1024
                max_total = 16 * 1024 * 1024
                total_read = 0
                expected_idx = 0
                done_ok = False

                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return "FAIL"

                    ready, _, _ = select.select([r_fd], [], [], remaining)
                    if not ready:
                        return "FAIL"

                    chunk = os.read(r_fd, 65536)
                    if not chunk:
                        break
                    total_read += len(chunk)
                    if total_read > max_total:
                        return "FAIL"
                    buf.extend(chunk)
                    if len(buf) > max_buf:
                        return "FAIL"

                    while True:
                        nl = buf.find(b"\n")
                        if nl < 0:
                            break
                        line = bytes(buf[:nl])
                        del buf[: nl + 1]
                        if not line:
                            continue

                        msg = json.loads(line.decode("utf-8"))
                        if not isinstance(msg, dict):
                            return "FAIL"
                        if "err" in msg:
                            return "FAIL"
                        if "done" in msg:
                            if msg["done"] == token and expected_idx == num_cases:
                                done_ok = True
                                break
                            return "FAIL"
                        if msg.get("i") != expected_idx:
                            return "FAIL"
                        res_enc = msg.get("r")
                        if not isinstance(res_enc, dict):
                            return "FAIL"
                        if not checks[expected_idx](res_enc):
                            return "FAIL"
                        expected_idx += 1

                    if done_ok:
                        break

                if not done_ok or expected_idx != num_cases:
                    return "FAIL"

                # Wait briefly for normal process exit
                remaining = max(0.05, deadline - time.monotonic())
                try:
                    proc.wait(timeout=min(remaining, 1.0))
                except subprocess.TimeoutExpired:
                    return "FAIL"
                return "PASS"
            finally:
                if r_fd >= 0:
                    try:
                        os.close(r_fd)
                    except OSError:
                        pass
                if proc is not None:
                    _kill_proc_group(proc)
    except BaseException:
        return "FAIL"
