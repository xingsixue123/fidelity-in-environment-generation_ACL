"""Hidden grader for the function-level tasks in this batch.

Public API:

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

The submitted source is compiled and executed in a separate, resource-limited
subprocess.  Tests are generated deterministically in the parent process and
results are compared with strict type checking plus per-task value checks.
"""

from __future__ import annotations

import json
import math
import os
import random
import signal
import subprocess
import sys
import tempfile

# ---------------------------------------------------------------------------
# Child-process runner.  This string is executed by ``python -c`` in a fresh
# process.  It reads a JSON payload on stdin, execs the submission, calls the
# requested function on every encoded argument tuple and writes the encoded
# results as JSON to a private duplicate of stdout.
# ---------------------------------------------------------------------------

_RUNNER = r'''
import json
import math
import os
import resource
import signal
import sys

try:
    import numpy as _np
except BaseException:
    _np = None


class _CaseTimeout(BaseException):
    pass


def _alarm_handler(signum, frame):
    raise _CaseTimeout()


def _encode(v):
    t = type(v)
    if v is None:
        return ["none"]
    if t is bool:
        return ["bool", bool(v)]
    if t is int:
        return ["int", str(v)]
    if t is float:
        if math.isnan(v):
            return ["float", "nan"]
        if math.isinf(v):
            return ["float", "inf" if v > 0 else "-inf"]
        return ["float", repr(v)]
    if t is str:
        return ["str", v]
    if t is list:
        return ["list", [_encode(x) for x in v]]
    if t is tuple:
        return ["tuple", [_encode(x) for x in v]]
    if t is dict:
        return ["dict", [[_encode(k), _encode(val)] for k, val in v.items()]]
    if t is set:
        return ["set", [_encode(x) for x in v]]
    if _np is not None:
        if isinstance(v, _np.bool_):
            return ["bool", bool(v)]
        if isinstance(v, _np.integer):
            return ["int", str(int(v))]
        if isinstance(v, _np.floating):
            f = float(v)
            if math.isnan(f):
                return ["float", "nan"]
            if math.isinf(f):
                return ["float", "inf" if f > 0 else "-inf"]
            return ["float", repr(f)]
        if isinstance(v, _np.ndarray):
            return _encode(v.tolist())
    return ["other", repr(v)[:200]]


def _decode(e):
    tag = e[0]
    if tag == "none":
        return None
    if tag == "bool":
        return bool(e[1])
    if tag == "int":
        return int(e[1])
    if tag == "float":
        return float(e[1])
    if tag == "str":
        return e[1]
    if tag == "list":
        return [_decode(x) for x in e[1]]
    if tag == "tuple":
        return tuple(_decode(x) for x in e[1])
    if tag == "dict":
        return {_decode(k): _decode(v) for k, v in e[1]}
    if tag == "set":
        return {_decode(x) for x in e[1]}
    raise ValueError("unsupported encoded value")


def _describe(exc):
    try:
        text = type(exc).__name__ + ": " + str(exc)
    except BaseException:
        text = type(exc).__name__
    return text[:300]


def _write_result(result_fd, obj):
    try:
        data = json.dumps(obj, allow_nan=False).encode("utf-8")
    except BaseException as exc:
        data = json.dumps(
            {"status": "encode_error", "error": _describe(exc), "results": []}
        ).encode("utf-8")
    try:
        view = memoryview(data)
        while view:
            written = os.write(result_fd, view)
            if written <= 0:
                break
            view = view[written:]
    except BaseException:
        pass


def _main():
    payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))

    cpu_seconds = int(payload.get("cpu_seconds", 10))
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 1))
    except BaseException:
        pass
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except BaseException:
        pass
    try:
        limit = 64 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
    except BaseException:
        pass

    code = payload["code"]
    fn_name = payload["function"]
    cases = payload["cases"]
    per_case = float(payload.get("case_seconds", 3.0))

    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except BaseException:
        pass
    result_fd = os.dup(1)
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, 1)
        os.dup2(devnull, 2)
        os.close(devnull)
    except BaseException:
        pass

    out = {"status": "ok", "results": []}
    namespace = {"__name__": "__submission__", "__builtins__": __builtins__}

    try:
        exec(compile(code, "<submission>", "exec"), namespace)
    except BaseException as exc:
        out = {"status": "exec_error", "error": _describe(exc), "results": []}
    else:
        fn = namespace.get(fn_name)
        if not callable(fn):
            out = {
                "status": "missing",
                "error": "missing or non-callable function: " + str(fn_name),
                "results": [],
            }
        else:
            old_handler = None
            try:
                old_handler = signal.getsignal(signal.SIGALRM)
                signal.signal(signal.SIGALRM, _alarm_handler)
            except BaseException:
                old_handler = None

            for encoded_args in cases:
                item = {"ok": False, "error": "not run"}
                try:
                    if per_case > 0 and old_handler is not None:
                        signal.signal(signal.SIGALRM, _alarm_handler)
                    args = _decode(encoded_args)
                    if per_case > 0 and old_handler is not None:
                        signal.setitimer(signal.ITIMER_REAL, per_case, 0)
                    try:
                        value = fn(*args)
                    finally:
                        if old_handler is not None:
                            signal.setitimer(signal.ITIMER_REAL, 0)
                    item = {"ok": True, "value": _encode(value)}
                except _CaseTimeout:
                    item = {"ok": False, "error": "timeout"}
                    out["results"].append(item)
                    break
                except BaseException as exc:
                    item = {"ok": False, "error": _describe(exc)}
                out["results"].append(item)

            if old_handler is not None:
                try:
                    signal.signal(signal.SIGALRM, old_handler)
                except BaseException:
                    pass

    _write_result(result_fd, out)
    try:
        os.close(result_fd)
    except BaseException:
        pass
    os._exit(0)


_main()
'''

# ---------------------------------------------------------------------------
# Encoding shared by the parent.
# ---------------------------------------------------------------------------


def _encode(v):
    t = type(v)
    if v is None:
        return ["none"]
    if t is bool:
        return ["bool", bool(v)]
    if t is int:
        return ["int", str(v)]
    if t is float:
        if math.isnan(v):
            return ["float", "nan"]
        if math.isinf(v):
            return ["float", "inf" if v > 0 else "-inf"]
        return ["float", repr(v)]
    if t is str:
        return ["str", v]
    if t is list:
        return ["list", [_encode(x) for x in v]]
    if t is tuple:
        return ["tuple", [_encode(x) for x in v]]
    if t is dict:
        return ["dict", [[_encode(k), _encode(val)] for k, val in v.items()]]
    if t is set:
        return ["set", [_encode(x) for x in v]]
    raise TypeError("cannot encode value of type %r" % (t,))


class _Other:
    __slots__ = ("text",)

    def __init__(self, text):
        self.text = text

    def __repr__(self):
        return "<other %s>" % (self.text,)


def _decode(e):
    tag = e[0]
    if tag == "none":
        return None
    if tag == "bool":
        return bool(e[1])
    if tag == "int":
        return int(e[1])
    if tag == "float":
        return float(e[1])
    if tag == "str":
        return e[1]
    if tag == "list":
        return [_decode(x) for x in e[1]]
    if tag == "tuple":
        return tuple(_decode(x) for x in e[1])
    if tag == "dict":
        return {_decode(k): _decode(v) for k, v in e[1]}
    if tag == "set":
        return {_decode(x) for x in e[1]}
    if tag == "other":
        return _Other(e[1])
    raise ValueError("bad encoding")


# ---------------------------------------------------------------------------
# Reference implementations used only to compute expected outputs.
# ---------------------------------------------------------------------------


def _is_prime(n):
    if n < 2:
        return False
    if n < 4:
        return True
    if n % 2 == 0:
        return False
    d = 3
    while d * d <= n:
        if n % d == 0:
            return False
        d += 2
    return True


def _ref_has_close(numbers, threshold):
    for i in range(len(numbers)):
        for j in range(i + 1, len(numbers)):
            if abs(numbers[i] - numbers[j]) < threshold:
                return True
    return False


def _ref_truncate(number):
    return number - int(number)


def _ref_parse_nested(paren_string):
    result = []
    for group in paren_string.split(" "):
        depth = 0
        best = 0
        for ch in group:
            if ch == "(":
                depth += 1
                if depth > best:
                    best = depth
            elif ch == ")":
                depth -= 1
        result.append(best)
    return result


def _ref_rolling_max(numbers):
    out = []
    current = None
    for x in numbers:
        if current is None or x > current:
            current = x
        out.append(current)
    return out


def _ref_filter_integers(values):
    return [v for v in values if type(v) is int]


def _ref_below_threshold(values, threshold):
    return all(x < threshold for x in values)


def _ref_fibfib(n):
    if n == 0:
        return 0
    if n == 1:
        return 0
    if n == 2:
        return 1
    a, b, c = 0, 0, 1
    for _ in range(3, n + 1):
        a, b, c = b, c, a + b + c
    return c


def _ref_is_simple_power(x, n):
    if x == 1:
        return True
    if n == 1:
        return False
    p = n
    while p < x:
        p *= n
    return p == x


def _ref_closest_integer(value):
    from decimal import Decimal, ROUND_HALF_UP

    return int(Decimal(value).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _ref_choose_num(x, y):
    if x > y:
        return -1
    best = y if y % 2 == 0 else y - 1
    return best if best >= x else -1


def _ref_reverse_delete(s, c):
    remove = set(c)
    result = "".join(ch for ch in s if ch not in remove)
    return (result, result == result[::-1])


def _ref_odd_collatz(n):
    odds = set()
    while n != 1:
        if n % 2 == 1:
            odds.add(n)
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    odds.add(1)
    return sorted(odds)


def _ref_valid_date(date):
    import re

    if type(date) is not str:
        return False
    if re.fullmatch(r"[0-9]{2}-[0-9]{2}-[0-9]{4}", date) is None:
        return False
    month, day, _year = (int(part) for part in date.split("-"))
    if month < 1 or month > 12:
        return False
    if month in (1, 3, 5, 7, 8, 10, 12):
        days = 31
    elif month in (4, 6, 9, 11):
        days = 30
    else:
        days = 29
    return 1 <= day <= days


def _ref_is_sorted(values):
    for i in range(len(values) - 1):
        if values[i] > values[i + 1]:
            return False
    for i in range(len(values) - 2):
        if values[i] == values[i + 1] == values[i + 2]:
            return False
    return True


def _ref_intersection(interval1, interval2):
    left = max(interval1[0], interval2[0])
    right = min(interval1[1], interval2[1])
    if right < left:
        return "NO"
    return "YES" if _is_prime(right - left) else "NO"


def _ref_prod_signs(values):
    if not values:
        return None
    sign = 1
    total = 0
    for v in values:
        total += abs(v)
        if v == 0:
            sign = 0
        elif v < 0:
            sign = -sign
    return sign * total


def _ref_can_arrange(values):
    for i in range(len(values) - 1, 0, -1):
        if values[i] < values[i - 1]:
            return i
    return -1


def _ref_prime_fib(n):
    a, b = 1, 1
    count = 0
    while True:
        a, b = b, a + b
        if _is_prime(a):
            count += 1
            if count == n:
                return a


def _poly(xs, x):
    return sum(coeff * math.pow(x, i) for i, coeff in enumerate(xs))


# ---------------------------------------------------------------------------
# Random input generators (all seeded deterministically).
# ---------------------------------------------------------------------------


def _rand_paren_group(rng, pairs):
    chars = []
    depth = 0
    remaining_opens = pairs
    for _ in range(2 * pairs):
        if depth == 0:
            chars.append("(")
            depth += 1
            remaining_opens -= 1
        elif remaining_opens == 0:
            chars.append(")")
            depth -= 1
        elif rng.random() < 0.5:
            chars.append("(")
            depth += 1
            remaining_opens -= 1
        else:
            chars.append(")")
            depth -= 1
    return "".join(chars)


# ---------------------------------------------------------------------------
# Task definitions: (function name, comparator kind, list of (args, expected)).
# ---------------------------------------------------------------------------


def _build_tasks():
    rng = random.Random(20240607)
    tasks = {}

    # P000 -- has_close_elements
    cases = [
        ([[1.0, 2.0, 3.0], 0.5], False),
        ([[1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3], True),
        ([[1.0, 2.0], 1.0], False),
        ([[1.0, 1.0], 0.0], False),
        ([[1.0, 1.0], 0.001], True),
        ([[5.0], 0.5], False),
        ([[], 0.5], False),
        ([[-1.0, 0.0, 1.0], 1.1], True),
        ([[10.0, 10.5, 11.0], 0.6], True),
        ([[1.0, 3.0, 2.5], 0.6], True),
    ]
    for _ in range(20):
        nums = [rng.randint(-20, 20) / 2.0 for _ in range(rng.randint(0, 8))]
        threshold = rng.choice([0.0, 0.5, 1.0, 1.5, 2.0])
        cases.append(([nums, threshold], _ref_has_close(nums, threshold)))
    tasks["P000"] = ("has_close_elements", "bool", cases)

    # P002 -- truncate_number
    cases = [
        ([3.5], 0.5),
        ([0.5], 0.5),
        ([1.0], 0.0),
        ([2.25], 0.25),
        ([0.75], 0.75),
        ([10.5], 0.5),
        ([1.999], 0.999),
    ]
    for _ in range(15):
        integer = rng.randint(1, 50)
        frac = rng.choice([0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 0.125, 0.33])
        number = integer + frac
        cases.append(([number], _ref_truncate(number)))
    tasks["P002"] = ("truncate_number", "float", cases)

    # P006 -- parse_nested_parens
    cases = [
        (["(()()) ((())) () ((())()())"], [2, 3, 1, 3]),
        (["()"], [1]),
        (["(())"], [2]),
        (["() ()"], [1, 1]),
        (["((()))"], [3]),
        (["(()()())"], [2]),
    ]
    for _ in range(20):
        groups = [
            _rand_paren_group(rng, rng.randint(1, 4))
            for _ in range(rng.randint(1, 5))
        ]
        text = " ".join(groups)
        cases.append(([text], _ref_parse_nested(text)))
    tasks["P006"] = ("parse_nested_parens", "int_list", cases)

    # P009 -- rolling_max
    cases = [
        ([[1, 2, 3, 2, 3, 4, 2]], [1, 2, 3, 3, 3, 4, 4]),
        ([[]], []),
        ([[5]], [5]),
        ([[3, 2, 1]], [3, 3, 3]),
        ([[1, 1, 1]], [1, 1, 1]),
        ([[-1, -2, -3]], [-1, -1, -1]),
    ]
    for _ in range(20):
        nums = [rng.randint(-20, 20) for _ in range(rng.randint(0, 10))]
        cases.append(([nums], _ref_rolling_max(nums)))
    tasks["P009"] = ("rolling_max", "int_list", cases)

    # P022 -- filter_integers
    cases = [
        ([["a", 3.14, 5]], [5]),
        ([[1, 2, 3, "abc", {}, []]], [1, 2, 3]),
        ([[]], []),
        ([[None, "x", 2, 3.0]], [2]),
        ([[(-1, 2), {1, 2}, [3]]], []),
        ([[-5, 0, 7]], [-5, 0, 7]),
        ([[1.0, 2, 3.5, 4]], [2, 4]),
    ]
    small_values = [
        0, 1, -1, 2, -3, 7,
        1.0, 3.14, -2.5, 0.0,
        "a", "", "abc",
        None,
        [1, 2], [], {"k": 1},
        (1, 2), {1, 2},
    ]
    for _ in range(20):
        values = [rng.choice(small_values) for _ in range(rng.randint(0, 8))]
        cases.append(([values], _ref_filter_integers(values)))
    tasks["P022"] = ("filter_integers", "int_list", cases)

    # P023 -- strlen
    cases = [
        ([""], 0),
        (["abc"], 3),
        (["a b c"], 5),
        (["h\u00e9llo"], 5),
        (["\U0001f642"], 1),
        (["line\nbreak"], 10),
    ]
    alphabet = list("abcXYZ0123 _-") + ["\u00e9", "\U0001f642"]
    for _ in range(20):
        text = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 15)))
        cases.append(([text], len(text)))
    tasks["P023"] = ("strlen", "int", cases)

    # P032 -- find_zero (any real root accepted, checked by distance)
    # (coefficients, all real roots).  Roots were checked against _poly below.
    zero_cases = [
        ([1, 2], (-0.5,)),
        ([-6, 11, -6, 1], (1.0, 2.0, 3.0)),
        ([-8, 12, -6, 1], (2.0,)),
        ([1, 0, 0, 1], (-1.0,)),
        ([0, 1, 0, -1], (-1.0, 0.0, 1.0)),
        ([1, 1, -3, 1],
         (1.0, 1.0 + math.sqrt(2.0), 1.0 - math.sqrt(2.0))),
        ([2, -3, 0, 1], (-2.0, 1.0)),
        ([-2, 1, 0, 0, 0, 1], (1.0,)),
        ([1, 0, 0, 0, 0, 1], (-1.0,)),
        ([1, 1], (-1.0,)),
        ([2, -1], (2.0,)),
        ([3, 2], (-1.5,)),
    ]
    for xs, roots in zero_cases:
        for root in roots:
            assert abs(_poly(xs, root)) <= 1e-9 * max(
                1.0, sum(abs(c) * max(1.0, abs(root)) ** i
                         for i, c in enumerate(xs))
            ), (xs, root)
    tasks["P032"] = (
        "find_zero",
        "find_zero",
        [([xs], roots) for xs, roots in zero_cases],
    )

    # P039 -- prime_fib
    cases = [([n], _ref_prime_fib(n)) for n in range(1, 10)]
    tasks["P039"] = ("prime_fib", "int", cases)

    # P052 -- below_threshold
    cases = [
        ([[1, 2, 4, 10], 100], True),
        ([[1, 20, 4, 10], 5], False),
        ([[1, 2, 3], 3], False),
        ([[], 5], True),
        ([[-5, -1, 0], 1], True),
        ([[5], 5], False),
        ([[1, 2, 3], 4], True),
    ]
    for _ in range(20):
        nums = [rng.randint(-10, 10) for _ in range(rng.randint(0, 8))]
        threshold = rng.randint(-5, 10)
        cases.append(([nums, threshold], _ref_below_threshold(nums, threshold)))
    tasks["P052"] = ("below_threshold", "bool", cases)

    # P063 -- fibfib
    ns = sorted(set([0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 20, 40, 75, 100]
                    + [rng.randint(0, 60) for _ in range(15)]))
    tasks["P063"] = ("fibfib", "int", [([n], _ref_fibfib(n)) for n in ns])

    # P076 -- is_simple_power
    cases = [
        ([1, 4], True),
        ([2, 2], True),
        ([8, 2], True),
        ([3, 2], False),
        ([3, 1], False),
        ([5, 3], False),
        ([1, 1], True),
        ([16, 4], True),
        ([16, 2], True),
        ([27, 3], True),
        ([2, 1], False),
        ([81, 3], True),
        ([80, 3], False),
        ([64, 8], True),
        ([64, 2], True),
        ([243, 3], True),
        ([125, 5], True),
        ([216, 6], True),
        ([1000, 10], True),
        ([15625, 5], True),
    ]
    for _ in range(20):
        n = rng.randint(1, 8)
        if rng.random() < 0.5:
            x = n ** rng.randint(0, 6)
        else:
            x = rng.randint(1, 5000)
        cases.append(([x, n], _ref_is_simple_power(x, n)))
    tasks["P076"] = ("is_simple_power", "bool", cases)

    # P099 -- closest_integer
    strings = [
        "10", "15.3", "14.5", "-14.5", "0", "0.5", "-0.5",
        "1.5", "-1.5", "2.5", "-2.5", "10.4", "10.6", "-10.6",
        "3.14159", "-3.14159", "1.49", "1.50", "-0.0",
        "1000000.5", "-1000000.5", "7.500", "-7.500",
    ]
    cases = [([s], _ref_closest_integer(s)) for s in strings]
    for _ in range(20):
        sign = "-" if rng.random() < 0.5 else ""
        ip = rng.randint(0, 1000)
        frac = rng.choice(["5", "0", "25", "75", "49", "51", "9", "1", "99", "01"])
        s = "%s%d.%s" % (sign, ip, frac)
        cases.append(([s], _ref_closest_integer(s)))
    tasks["P099"] = ("closest_integer", "int", cases)

    # P102 -- choose_num
    cases = [
        ([12, 15], 14),
        ([13, 12], -1),
        ([2, 2], 2),
        ([3, 3], -1),
        ([1, 2], 2),
        ([1, 1], -1),
        ([5, 10], 10),
        ([7, 8], 8),
        ([7, 7], -1),
        ([15, 12], -1),
        ([10, 10], 10),
        ([11, 12], 12),
        ([11, 11], -1),
        ([100, 101], 100),
    ]
    for _ in range(20):
        x = rng.randint(1, 40)
        y = rng.randint(1, 40)
        cases.append(([x, y], _ref_choose_num(x, y)))
    tasks["P102"] = ("choose_num", "int", cases)

    # P112 -- reverse_delete
    cases = [
        (["abcde", "ae"], ("bcd", False)),
        (["abcdef", "b"], ("acdef", False)),
        (["abcdedcba", "ab"], ("cdedc", True)),
        (["", ""], ("", True)),
        (["abc", ""], ("abc", False)),
        (["aba", ""], ("aba", True)),
        (["a", "a"], ("", True)),
        (["ab", "ab"], ("", True)),
        (["abba", "c"], ("abba", True)),
        (["hello", "l"], ("heo", False)),
        (["racecar", ""], ("racecar", True)),
        (["abcba", "abc"], ("", True)),
    ]
    for _ in range(25):
        s = "".join(rng.choice("abcd") for _ in range(rng.randint(0, 12)))
        c = "".join(rng.choice("abcd") for _ in range(rng.randint(0, 4)))
        cases.append(([s, c], _ref_reverse_delete(s, c)))
    tasks["P112"] = ("reverse_delete", "tuple_str_bool", cases)

    # P123 -- get_odd_collatz
    ns = sorted(set([1, 2, 3, 4, 5, 6, 7, 10, 17, 27, 100, 1000]
                    + [rng.randint(1, 500) for _ in range(15)]))
    tasks["P123"] = ("get_odd_collatz", "int_list",
                     [([n], _ref_odd_collatz(n)) for n in ns])

    # P124 -- valid_date
    # Only unambiguous dates are used.  In particular, non-zero-padded
    # components are not tested because the statement's examples do not settle
    # whether padding is required.
    date_strings = [
        "03-11-2000", "06-04-2020", "01-01-2000", "12-31-1999",
        "02-29-2020", "11-30-2020", "04-30-2021", "01-31-2022",
        "02-28-2022",
        "15-01-2012", "04-0-2040", "06/04/2020", "", "00-01-2020",
        "13-01-2020", "01-00-2020", "01-32-2020", "02-30-2020",
        "04-31-2020", "11-31-2020", "06-04-abcd", "ab-04-2020",
        "06-04-2020x", "06-04", "06-04-2020-01", "06--2020",
        "000-01-2020",
    ]
    cases = [([s], _ref_valid_date(s)) for s in date_strings]
    for _ in range(20):
        month = rng.randint(1, 12)
        day = rng.randint(1, 31)
        year = rng.randint(1000, 9999)
        s = "%02d-%02d-%04d" % (month, day, year)
        cases.append(([s], _ref_valid_date(s)))
    tasks["P124"] = ("valid_date", "bool", cases)

    # P126 -- is_sorted
    cases = [
        ([[5]], True),
        ([[1, 2, 3, 4, 5]], True),
        ([[1, 3, 2, 4, 5]], False),
        ([[1, 2, 3, 4, 5, 6]], True),
        ([[1, 2, 2, 3, 3, 4]], True),
        ([[1, 2, 2, 2, 3, 4]], False),
        ([[1, 2, 3, 3, 3]], False),
        ([[]], True),
        ([[2, 2]], True),
        ([[2, 2, 2]], False),
        ([[3, 1, 2]], False),
        ([[1, 1, 0]], False),
    ]
    for _ in range(25):
        values = [rng.randint(0, 5) for _ in range(rng.randint(0, 8))]
        cases.append(([values], _ref_is_sorted(values)))
    tasks["P126"] = ("is_sorted", "bool", cases)

    # P127 -- intersection
    cases = [
        ([(1, 2), (2, 3)], "NO"),
        ([(-1, 1), (0, 4)], "NO"),
        ([(-3, -1), (-5, 5)], "YES"),
        ([(1, 3), (2, 4)], "NO"),
        ([(0, 5), (6, 10)], "NO"),
        ([(0, 5), (5, 10)], "NO"),
        ([(0, 5), (4, 10)], "NO"),
        ([(0, 5), (3, 10)], "YES"),
        ([(0, 10), (2, 5)], "YES"),
        ([(-2, 2), (-2, 2)], "NO"),
        ([(0, 2), (0, 3)], "YES"),
    ]
    for _ in range(20):
        def random_interval():
            start = rng.randint(-10, 10)
            return (start, start + rng.randint(0, 10))

        a = random_interval()
        b = random_interval()
        cases.append(([a, b], _ref_intersection(a, b)))
    tasks["P127"] = ("intersection", "yesno", cases)

    # P128 -- prod_signs
    cases = [
        ([[1, 2, 2, -4]], -9),
        ([[0, 1]], 0),
        ([[]], None),
        ([[2, 3]], 5),
        ([[-1]], -1),
        ([[0]], 0),
        ([[1, -1]], -2),
        ([[-2, -3]], 5),
        ([[-2, 0, 3]], 0),
    ]
    for _ in range(20):
        values = [rng.randint(-5, 5) for _ in range(rng.randint(0, 8))]
        cases.append(([values], _ref_prod_signs(values)))
    tasks["P128"] = ("prod_signs", "none_or_int", cases)

    # P135 -- can_arrange
    cases = [
        ([[1, 2, 4, 3, 5]], 3),
        ([[1, 2, 3]], -1),
        ([[]], -1),
        ([[5]], -1),
        ([[2, 1]], 1),
        ([[3, 2, 1]], 2),
        ([[1, 3, 2]], 2),
        ([[5, 4, 3, 2, 1]], 4),
        ([[1, 2, 3, 5, 4]], 4),
    ]
    for _ in range(20):
        size = rng.randint(0, 8)
        values = rng.sample(list(range(-10, 11)), size)
        cases.append(([values], _ref_can_arrange(values)))
    tasks["P135"] = ("can_arrange", "int", cases)

    return tasks


_TASKS = _build_tasks()

# ---------------------------------------------------------------------------
# Comparators.  Expected values for "find_zero" are not fixed: any real root
# with a small relative polynomial residual is accepted.
# ---------------------------------------------------------------------------


def _cmp_bool(value, expected, args):
    return type(value) is bool and value == expected


def _cmp_int(value, expected, args):
    return type(value) is int and value == expected


def _cmp_float(value, expected, args):
    if type(value) not in (int, float):
        return False
    if not math.isfinite(value):
        return False
    return math.isclose(
        float(value), float(expected), rel_tol=1e-9, abs_tol=1e-9
    )


def _cmp_int_list(value, expected, args):
    if type(value) is not list or len(value) != len(expected):
        return False
    for got, want in zip(value, expected):
        if type(got) is not int or got != want:
            return False
    return True


def _cmp_tuple_str_bool(value, expected, args):
    return (
        type(value) is tuple
        and len(value) == 2
        and type(value[0]) is str
        and type(value[1]) is bool
        and value == expected
    )


def _cmp_yesno(value, expected, args):
    return type(value) is str and value == expected


def _cmp_none_or_int(value, expected, args):
    if expected is None:
        return value is None
    return type(value) is int and value == expected


def _cmp_find_zero(value, expected, args):
    if type(value) not in (int, float):
        return False
    x = float(value)
    if not math.isfinite(x) or abs(x) > 1e6:
        return False

    # Accept any value within half of the last digit of the examples' 2-decimal
    # rounding of a known real root.  The extra residual fallback is defensive:
    # it only accepts values that are numerically exact roots.
    roots = expected
    if not isinstance(roots, tuple):
        return False
    if any(abs(x - root) <= 5e-3 for root in roots):
        return True

    xs = args[0]
    try:
        p = _poly(xs, x)
        scale = sum(
            abs(coeff) * max(1.0, abs(x)) ** i
            for i, coeff in enumerate(xs)
        )
    except (OverflowError, ValueError, ZeroDivisionError):
        return False
    if not math.isfinite(p) or not math.isfinite(scale):
        return False
    return abs(p) <= 1e-8 * max(1.0, scale)


_COMPARATORS = {
    "bool": _cmp_bool,
    "int": _cmp_int,
    "float": _cmp_float,
    "int_list": _cmp_int_list,
    "tuple_str_bool": _cmp_tuple_str_bool,
    "yesno": _cmp_yesno,
    "none_or_int": _cmp_none_or_int,
    "find_zero": _cmp_find_zero,
}

_TOTAL_TIMEOUT = 12.0
_CASE_TIMEOUT = 2.5
_CPU_SECONDS = 10


# ---------------------------------------------------------------------------
# Subprocess execution.
# ---------------------------------------------------------------------------


def _kill_process_group(proc):
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except BaseException:
        try:
            proc.kill()
        except BaseException:
            pass


def _run_submission(task, code):
    fn_name, kind, cases = task
    comparator = _COMPARATORS[kind]

    payload = {
        "code": code,
        "function": fn_name,
        "cases": [_encode(args) for args, _expected in cases],
        "case_seconds": _CASE_TIMEOUT,
        "cpu_seconds": _CPU_SECONDS,
    }
    try:
        payload_text = json.dumps(payload, allow_nan=False)
    except BaseException:
        return "FAIL"

    with tempfile.TemporaryDirectory(prefix="grader_") as workdir:
        try:
            proc = subprocess.Popen(
                [sys.executable, "-I", "-c", _RUNNER],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=workdir,
                start_new_session=True,
            )
        except BaseException:
            return "FAIL"

        try:
            stdout, _stderr = proc.communicate(
                payload_text.encode("utf-8"), timeout=_TOTAL_TIMEOUT
            )
        except subprocess.TimeoutExpired:
            _kill_process_group(proc)
            try:
                proc.communicate(timeout=2.0)
            except BaseException:
                pass
            return "FAIL"
        except BaseException:
            _kill_process_group(proc)
            return "FAIL"

    if proc.returncode != 0:
        return "FAIL"
    if not stdout:
        return "FAIL"

    try:
        report = json.loads(stdout.decode("utf-8", "replace"))
    except BaseException:
        return "FAIL"

    if not isinstance(report, dict) or report.get("status") != "ok":
        return "FAIL"
    results = report.get("results")
    if not isinstance(results, list) or len(results) != len(cases):
        return "FAIL"

    for item, (args, expected) in zip(results, cases):
        if not isinstance(item, dict) or not item.get("ok"):
            return "FAIL"
        try:
            value = _decode(item.get("value"))
        except BaseException:
            return "FAIL"
        try:
            if not comparator(value, expected, args):
                return "FAIL"
        except BaseException:
            return "FAIL"

    return "PASS"


def verify(task_id: str, code: str) -> str:
    """Return "PASS" only if ``code`` correctly implements task ``task_id``."""
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL"
        task = _TASKS.get(task_id)
        if task is None:
            return "FAIL"
        return _run_submission(task, code)
    except BaseException:
        return "FAIL"
