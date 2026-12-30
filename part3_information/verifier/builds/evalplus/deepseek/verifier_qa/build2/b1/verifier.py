"""Hidden grader for the function-level tasks in spec_1.

Public API:
    verify(task_id: str, code: str) -> "PASS" | "FAIL"

The submitted program is written, verbatim, to a fresh temporary file and
executed in a separate ``sys.executable`` process.  Only the value returned by
the requested function is compared with the expected value; the submission is
never executed in this process.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile


# ---------------------------------------------------------------------------
# Child-process harness
# ---------------------------------------------------------------------------

_HARNESS = r'''import sys, json, signal, os

_MAX_BITS = 8192
_MAX_LEN = 100000
_MAX_DEPTH = 40

try:
    import numpy as _np
except BaseException:
    _np = None

try:
    import numbers as _numbers
except BaseException:
    _numbers = None

try:
    import fractions as _fractions
except BaseException:
    _fractions = None

try:
    import decimal as _decimal
except BaseException:
    _decimal = None


class _GraderTimeout(BaseException):
    pass


def _sanitize(x, depth=0):
    if depth > _MAX_DEPTH:
        return {"t": "invalid"}
    t = type(x)
    if x is None:
        return {"t": "none"}
    if t is bool:
        return {"t": "bool", "v": bool(x)}
    if t is int:
        if x.bit_length() > _MAX_BITS:
            return {"t": "invalid"}
        return {"t": "int", "v": x}
    if t is float:
        return {"t": "float", "v": repr(x)}
    if t is str:
        if len(x) > _MAX_LEN:
            return {"t": "invalid"}
        return {"t": "str", "v": x}
    if t is list:
        if len(x) > _MAX_LEN:
            return {"t": "invalid"}
        return {"t": "list", "v": [_sanitize(e, depth + 1) for e in x]}
    if t is tuple:
        if len(x) > _MAX_LEN:
            return {"t": "invalid"}
        return {"t": "tuple", "v": [_sanitize(e, depth + 1) for e in x]}
    if _np is not None:
        try:
            if isinstance(x, _np.bool_):
                return {"t": "bool", "v": bool(x)}
            if isinstance(x, _np.integer):
                v = int(x)
                if v.bit_length() > _MAX_BITS:
                    return {"t": "invalid"}
                return {"t": "int", "v": v}
            if isinstance(x, _np.floating):
                return {"t": "float", "v": repr(float(x))}
            if isinstance(x, _np.str_):
                return {"t": "str", "v": str(x)}
        except BaseException:
            return {"t": "invalid"}
    if _decimal is not None:
        try:
            if isinstance(x, _decimal.Decimal):
                text = str(x)
                if len(text) <= 1000:
                    return {"t": "decimal", "v": text}
                return {"t": "invalid"}
        except BaseException:
            return {"t": "invalid"}
    if _fractions is not None:
        try:
            if isinstance(x, _fractions.Fraction):
                numerator = x.numerator
                denominator = x.denominator
                if numerator.bit_length() <= _MAX_BITS and denominator.bit_length() <= _MAX_BITS:
                    return {"t": "fraction", "n": numerator, "d": denominator}
                return {"t": "invalid"}
        except BaseException:
            return {"t": "invalid"}
    if _numbers is not None:
        try:
            if isinstance(x, _numbers.Integral):
                v = int(x)
                if v.bit_length() > _MAX_BITS:
                    return {"t": "invalid"}
                return {"t": "int", "v": v}
            if isinstance(x, _numbers.Real):
                return {"t": "float", "v": repr(float(x))}
        except BaseException:
            return {"t": "invalid"}
    return {"t": "invalid"}


def _main():
    sub_path, data_path, out_path, fn_name = sys.argv[1:5]
    _open = open
    _dumps = json.dumps
    _read = json.loads
    _setitimer = signal.setitimer
    _signal = signal.signal
    _exit = os._exit
    _exec = exec
    _compile = compile
    _module_type = None

    def emit(obj):
        try:
            with _open(out_path, "w", encoding="utf-8") as f:
                f.write(_dumps(obj, ensure_ascii=True, allow_nan=False))
        except BaseException:
            pass

    state = {"timed_out": False, "alarms": 0}

    def on_alarm(signum, frame):
        state["timed_out"] = True
        state["alarms"] = state.get("alarms", 0) + 1
        if state["alarms"] >= 2:
            _exit(9)
        raise _GraderTimeout()

    # Read the inputs before running submitted code, so the submission cannot
    # alter the cases it will be tested on.
    try:
        with _open(data_path, "r", encoding="utf-8") as f:
            cases = _read(f.read())
    except BaseException as exc:
        emit({"ok": False, "stage": "bad_input", "error": type(exc).__name__})
        _exit(0)

    # Load and run the submission as a module (not as __main__), so code
    # guarded by ``if __name__ == "__main__":`` is not executed.
    try:
        import types as _types
        _module_type = _types.ModuleType
        with _open(sub_path, "r", encoding="utf-8", errors="surrogatepass") as f:
            source = f.read()
        if source.startswith("\ufeff"):
            source = source[1:]
        code_obj = _compile(source, sub_path, "exec")
        module = _module_type("__submitted__")
        module.__file__ = sub_path
        sys.modules["__submitted__"] = module
        try:
            state["alarms"] = 0
            _signal(signal.SIGALRM, on_alarm)
            _setitimer(signal.ITIMER_REAL, 5.0, 0.5)
            _exec(code_obj, module.__dict__)
        finally:
            try:
                _setitimer(signal.ITIMER_REAL, 0.0, 0.0)
            except BaseException:
                pass
    except _GraderTimeout:
        emit({"ok": False, "stage": "setup_timeout"})
        _exit(0)
    except BaseException as exc:
        emit({"ok": False, "stage": "exec", "error": type(exc).__name__})
        _exit(0)

    try:
        fn = getattr(module, fn_name, None)
    except BaseException:
        fn = None
    if not callable(fn):
        emit({"ok": False, "stage": "missing_function"})
        _exit(0)

    try:
        _signal(signal.SIGALRM, on_alarm)
        alarms_ok = True
    except BaseException:
        alarms_ok = False

    results = []
    for args in cases:
        state["timed_out"] = False
        state["alarms"] = 0
        if alarms_ok:
            try:
                _setitimer(signal.ITIMER_REAL, 4.0, 0.5)
            except BaseException:
                alarms_ok = False
        try:
            value = fn(*args)
        except _GraderTimeout:
            results.append({"t": "timeout"})
            break
        except BaseException as exc:
            results.append({"t": "error", "error": type(exc).__name__})
            break
        finally:
            if alarms_ok:
                try:
                    _setitimer(signal.ITIMER_REAL, 0.0, 0.0)
                except BaseException:
                    pass
        if state["timed_out"]:
            results.append({"t": "timeout"})
            break
        results.append(_sanitize(value))

    emit({"ok": True, "results": results})
    _exit(0)


_main()
'''


# ---------------------------------------------------------------------------
# Reference implementations and test inputs
# ---------------------------------------------------------------------------

_PRIME_FIBS = [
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
]


def _ref_p000(numbers, threshold):
    n = len(numbers)
    for i in range(n):
        for j in range(i + 1, n):
            if abs(numbers[i] - numbers[j]) < threshold:
                return True
    return False


def _ref_p002(number):
    return number - int(number)


def _ref_p006(paren_string):
    if paren_string == "":
        return []
    result = []
    for group in paren_string.split(" "):
        depth = 0
        best = 0
        for ch in group:
            if ch == "(":
                depth += 1
                if depth > best:
                    best = depth
            else:
                depth -= 1
        result.append(best)
    return result


def _ref_p009(numbers):
    result = []
    current = None
    for value in numbers:
        if current is None or value > current:
            current = value
        result.append(current)
    return result


def _ref_p022(values):
    return [value for value in values if type(value) is int]


def _ref_p023(string):
    return len(string)


def _ref_p039(n):
    return _PRIME_FIBS[n - 1]


def _ref_p052(l, t):
    return all(value < t for value in l)


def _ref_p063(n):
    if n == 0 or n == 1:
        return 0
    if n == 2:
        return 1
    a, b, c = 0, 0, 1
    for _ in range(3, n + 1):
        a, b, c = b, c, a + b + c
    return c


def _ref_p076(x, n):
    if x == 1:
        return True
    if n == 0:
        return x == 0
    if x == 0:
        return False
    if n == 1:
        return False
    if n == -1:
        return x == -1
    if x > 0 and n < 0:
        base = -n
        power = 1
        exponent = 0
        while power < x:
            power *= base
            exponent += 1
        return power == x and exponent >= 1 and exponent % 2 == 0
    if x < 0 and n > 0:
        return False
    if x < 0 and n < 0:
        base = -n
        target = -x
        power = 1
        exponent = 0
        while power < target:
            power *= base
            exponent += 1
        return power == target and exponent >= 1 and exponent % 2 == 1
    power = 1
    exponent = 0
    while power < x:
        power *= n
        exponent += 1
    return power == x and exponent >= 1


def _ref_p099(value):
    number = float(value)
    if number >= 0:
        return int(math.floor(number + 0.5))
    return int(math.ceil(number - 0.5))


def _ref_p102(x, y):
    if x > y:
        return -1
    if y % 2 == 0:
        return y
    if y - 1 >= x:
        return y - 1
    return -1


def _ref_p112(s, c):
    result = "".join(ch for ch in s if ch not in c)
    return (result, result == result[::-1])


def _ref_p123(n):
    odds = set()
    value = n
    while value != 1:
        if value % 2 == 1:
            odds.add(value)
        if value % 2 == 0:
            value //= 2
        else:
            value = 3 * value + 1
    odds.add(1)
    return sorted(odds)


_DATE_RE = re.compile(r"[0-9]{2}-[0-9]{2}-[0-9]{4}")


def _ref_p124(date):
    if not isinstance(date, str):
        return False
    if _DATE_RE.fullmatch(date) is None:
        return False
    month = int(date[0:2])
    day = int(date[3:5])
    if month < 1 or month > 12:
        return False
    days_in_month = {
        1: 31,
        2: 29,
        3: 31,
        4: 30,
        5: 31,
        6: 30,
        7: 31,
        8: 31,
        9: 30,
        10: 31,
        11: 30,
        12: 31,
    }[month]
    return 1 <= day <= days_in_month


def _ref_p126(lst):
    counts = {}
    previous = None
    for index, value in enumerate(lst):
        if index > 0 and value < previous:
            return False
        counts[value] = counts.get(value, 0) + 1
        previous = value
    return all(count <= 2 for count in counts.values())


def _is_prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    divisor = 3
    while divisor * divisor <= n:
        if n % divisor == 0:
            return False
        divisor += 2
    return True


def _ref_p127(interval1, interval2):
    low = max(interval1[0], interval2[0])
    high = min(interval1[1], interval2[1])
    if low > high:
        return "NO"
    return "YES" if _is_prime(high - low) else "NO"


def _ref_p128(arr):
    if len(arr) == 0:
        return None
    sign = 1
    total = 0
    for value in arr:
        if value < 0:
            sign = -sign
            total += -value
        elif value > 0:
            total += value
        else:
            sign = 0
    return sign * total


def _ref_p135(arr):
    answer = -1
    for index in range(1, len(arr)):
        if arr[index] < arr[index - 1]:
            answer = index
    return answer


# ---------------------------------------------------------------------------
# Test cases
# ---------------------------------------------------------------------------

_CASES_P000 = [
    ([], 0.5),
    ([1.0], 0.5),
    ([1.0, 2.0, 3.0], 0.5),
    ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
    ([1.0, 2.0, 3.0, 4.0, 5.0], 1.0),
    ([1.0, 2.0, 3.0, 2.9, 5.0, 6.0], 0.1),
    ([0.1, 0.5, 1.0, 1.5, 2.0], 0.4),
    ([2.0, 2.0], 0.5),
    ([-5.0, -2.0, 0.0, 3.0, 10.0], 2.5),
    ([10.0, -10.0, 0.0], 20.0),
    ([1.0, 2.0], 1.0),
    ([0.0, 0.1, 0.2], 0.1),
    ([1, 2, 3], 1.5),
    ([-1.0, -1.5, -3.0], 0.49),
    ([1.0, 1.75, 3.0, 4.0], 0.75),
    ([0.0, 100.0, 0.5], 1.0),
    ([5.0, -100.0, 5.4, 200.0], 0.5),
]

_CASES_P002 = [
    (3.5,),
    (0.5,),
    (1.0,),
    (1000000000.0,),
    (2900000000.0,),
    (2900000000.75,),
    (123456789.123456,),
    (1e-13,),
    (1e-300,),
    (1e-323,),
    (5e-324,),
    (0.1,),
    (0.999999999,),
    (1.25,),
    (42.000001,),
    (7.999999999,),
    (2.5,),
    (1e9 + 0.5,),
    (8.25,),
    (1e-10,),
]

_CASES_P006 = [
    ("",),
    ("(()()) ((())) () ((())()())",),
    ("()",),
    ("(())",),
    ("((()))",),
    ("(((())))",),
    ("() () ()",),
    ("(()) (()()) ((()()))",),
    ("(" * 25 + ")" * 25,),
    ("()((()))((((()))))",),
    ("((())(())) (()()) ()",),
    ("() (()) ((())) (((()))) ((((()))))",),
    ("(((((((((((())))))))))))",),
]

_CASES_P009 = [
    ([],),
    ([1],),
    ([1, 2, 3, 2, 3, 4, 2],),
    ([5, 4, 3, 2, 1],),
    ([1, 1, 1, 1],),
    ([-3, -1, -2, 5, -10, 5],),
    ([0, -5, 10, -5],),
    ([100, 20, 30, 40, 50],),
    ([-1, -2, -3, -4],),
    ([3, 3, 2, 2, 1, 1],),
    ([7],),
]

_CASES_P022 = [
    (["a", 3.14, 5],),
    ([1, 2, 3, "abc", {}, []],),
    ([True, False, None, 0, -10, "test", [], {}, 3.14],),
    ([1.0, 2.0, 3],),
    ([[1, 2], [3]],),
    ([],),
    ([True, False],),
    ([0, -0, 10 ** 30, -(10 ** 30)],),
    ([3.0, 3, 3.5, -0.0, 0],),
    ([{"a": 1}, [1], ("x",), None],),
    ([-1, -2, 0, 1, 2],),
]

_CASES_P023 = [
    ("",),
    ("abc",),
    ("àèìòùáéíóúýâêîôûãñõäëïöüÿç",),
    ("hello world",),
    ("\n\t ",),
    ("😀😃😄",),
    ("𝕳𝖊𝖑𝖑𝖔",),
    ("a" * 500,),
    ("e\u0301",),
    ("Привет",),
    ("日本語",),
]

_CASES_P032 = [
    ([1, 2],),
    ([2, -1],),
    ([-8, 14, -7, 1],),
    ([-2, 1, -2, 1],),
    ([0, 6, -5, 1],),
    ([6, -5, 1, 0],),
    ([0, 4, 0, -5, 0, 1],),
    ([1000000000, 2000000000],),
    ([-800000000, 1400000000, -700000000, 100000000],),
    ([-1040000000, 1820000000, -910000000, 130000000],),
    ([999999000, -497999500, -1001000000, 500000000],),
    ([0, 576000000, 0, -820000000, 0, 273000000, 0, -30000000, 0, 1000000],),
    ([1, 0, 0, 1],),
    ([-3, 1, -3, 1],),
    ([4, 0, 0, -1],),
    ([1, 0, 0, 0, 0, 1],),
    ([-2] + [0] * 18 + [1],),
    ([-1, -1] + [0] * 17 + [1],),
    ([0, 0],),
    ([0, 0, 0, 0],),
    ([0] * 8,),
    ([0] * 20,),
]

_CASES_P039 = [(n,) for n in range(1, 13)]

_CASES_P052 = [
    ([1, 2, 4, 10], 100),
    ([1, 20, 4, 10], 5),
    ([1, 8, 4, 10], 10),
    ([], 5),
    ([], 0),
    ([], -1),
    ([-5, -2, 0], 0),
    ([-5, -2, 0], -2),
    ([1, 2, 3], 4),
    ([1, 2, 3], 3),
    ([1, 2, 3], 2),
    ([-10, -20, -30], -15),
]

_CASES_P063 = [(n,) for n in [0, 1, 2, 3, 4, 5, 8, 10, 20, 50, 100, 102]]

_CASES_P076 = [
    (1, 4),
    (2, 2),
    (8, 2),
    (3, 2),
    (3, 1),
    (5, 3),
    (0, 0),
    (0, 2),
    (1, 0),
    (-1, 0),
    (16, -2),
    (-2, -2),
    (-8, 2),
    (125, 5),
    (2 ** 70, 2),
    (2 ** 70 + 1, 2),
    (10 ** 21, 10),
    (10 ** 21 + 1, 10),
    (3 ** 44, 3),
    (47 ** 12, 47),
    (47 ** 12 + 1, 47),
    (4, 2),
    (64, 2),
    (64, -2),
    (1, -1),
    (0, 1),
    (0, -1),
    (-4, -2),
    (4, -2),
    (-4, 2),
    (8, -2),
    (16, 2),
    (-1, -1),
    (-1, 1),
    (32, -2),
    (-32, -2),
    (2 ** 100, 2),
    (100, 10),
    (1000, 10),
    (1024, 2),
    (1025, 2),
    (2, 2 ** 70),
]

_CASES_P099 = [
    ("10",),
    ("15.3",),
    ("14.5",),
    ("-14.5",),
    ("-6.00",),
    ("0900",),
    ("09.999",),
    ("11.",),
    (".5",),
    ("-.27859",),
    ("-0",),
    ("0",),
    ("0.0",),
    ("0.5",),
    ("-0.5",),
    ("2.5",),
    ("-2.5",),
    ("1.49",),
    ("-1.49",),
    ("0.499",),
    ("-0.499",),
    ("9.999",),
    ("-9.999",),
    ("2.0000001",),
    ("-2.0000001",),
    ("999999999999999999999",),
    ("39456789009000000001",),
    ("-39456789009000000001",),
    ("3.5",),
    ("-3.5",),
    ("123456789012345678901234567890",),
    ("1" * 100,),
]

_CASES_P102 = [
    (12, 15),
    (13, 12),
    (1, 1),
    (2, 2),
    (3, 3),
    (4, 4),
    (5, 5),
    (1, 2),
    (2, 3),
    (3, 4),
    (5, 6),
    (1000000, 1000001),
    (1000001, 1000001),
    (999999, 1000001),
    (1000001, 999999),
    (1, 1000000),
    (999999, 999999),
    (7, 14),
    (8, 9),
    (10, 20),
    (11, 12),
    (11, 11),
]

_CASES_P112 = [
    ("abcde", "ae"),
    ("abcdef", "b"),
    ("abcdedcba", "ab"),
    ("", ""),
    ("", "abc"),
    ("abc", ""),
    ("aaa", "a"),
    ("abba", ""),
    ("abba", "ab"),
    ("racecar", "x"),
    ("racecar", "e"),
    ("aabbcc", "abc"),
    ("éé", "é"),
    ("Hello", "l"),
    ("Hello", "lo"),
    ("Aa", "a"),
]

_CASES_P123 = [
    (1,),
    (2,),
    (3,),
    (4,),
    (5,),
    (6,),
    (7,),
    (27,),
    (10 ** 34,),
    (2 ** 100,),
    (3 ** 40,),
    (999999999999999999999,),
    (9999999999999999999999999999999999,),
]

_CASES_P124 = [
    ("03-11-2000",),
    ("15-01-2012",),
    ("04-0-2040",),
    ("06-04-2020",),
    ("06/04/2020",),
    ("06-04-202",),
    ("06-04-20200",),
    ("06-04-2020 ",),
    ("06-04-2020\n",),
    ("02-29-2021",),
    ("02-30-2021",),
    ("02-29-2020",),
    ("01-31-2020",),
    ("01-32-2020",),
    ("04-31-2020",),
    ("04-30-2020",),
    ("12-31-0000",),
    ("00-01-2020",),
    ("13-01-2020",),
    ("1-01-2020",),
    ("01-1-2020",),
    ("01-01-20",),
    ("",),
    ("abcd-ef-ghij",),
    ("06-04-2020\t",),
    ("06-04-2020\r\n",),
    ("31-01-2020",),
    ("09-31-2020",),
    ("05-31-2020",),
    ("11-30-2020",),
    ("02-28-2021",),
    ("02-29-1999",),
    ("01-00-2020",),
]

_CASES_P126 = [
    ([],),
    ([5],),
    ([0],),
    ([1, 2, 3, 4, 5],),
    ([1, 3, 2, 4, 5],),
    ([1, 2, 3, 4, 5, 6],),
    ([1, 2, 3, 4, 5, 6, 7],),
    ([1, 3, 2, 4, 5, 6, 7],),
    ([1, 2, 2, 3, 3, 4],),
    ([1, 2, 2, 2, 3, 4],),
    ([0, 0],),
    ([0, 0, 0],),
    ([1, 1, 2, 2],),
    ([2, 2, 1],),
    ([1, 2, 3, 3, 3],),
    ([0, 1, 1, 2],),
    ([4, 4, 5, 6, 6],),
    ([10, 10, 10],),
    ([1, 2, 3, 4, 5, 6, 7, 8, 8],),
]

_CASES_P127 = [
    ([1, 2], [2, 3]),
    ([-1, 1], [0, 4]),
    ([-3, -1], [-5, 5]),
    ([1, 2], [3, 4]),
    ([1, 5], [1, 5]),
    ([0, 10], [2, 5]),
    ([0, 10], [2, 8]),
    ([-10, -1], [-5, 5]),
    ([-10, -2], [-5, 5]),
    ([0, 0], [0, 0]),
    ([0, 1], [1, 2]),
    ([0, 3], [3, 10]),
    ([0, 4], [0, 4]),
    ([0, 5], [0, 10]),
    ([0, 7], [0, 10]),
    ([-5, 5], [-5, 5]),
    ([1, 4], [0, 10]),
    ([0, 1000000007], [-5, 1000000007]),
    ([0, 999999937], [0, 999999937]),
    ([0, 1000000009], [0, 1000000009]),
    ([0, 1000000000], [0, 1000000000]),
    ([0, 999999999], [0, 999999999]),
    ([0, 1100000007], [0, 1100000007]),
    ([0, 1100000009], [0, 1100000009]),
    ([5, 1100000005], [0, 1100000010]),
]

_CASES_P128 = [
    ([],),
    ([1],),
    ([-1],),
    ([0],),
    ([2, -3],),
    ([1, 2, 2, -4],),
    ([0, 1],),
    ([-1, -2, -3],),
    ([5],),
    ([-5],),
    ([1, -1, 0, 2],),
    ([1000000000, -1000000000],),
    ([2, 3, 4],),
    ([-2, -3, -4],),
    ([0, 0, 0],),
    ([1, -2, 3, -4, 5],),
]

_CASES_P135 = [
    ([],),
    ([1],),
    ([1, 2, 3],),
    ([1, 2, 4, 3, 5],),
    ([2, 1],),
    ([5, 4, 3, 2, 1],),
    ([1, 3, 2, 4],),
    ([10, 20, 30, 25, 40],),
    ([1, 2, 3, 0],),
    ([100, 99, 101, 100],),
    ([3, 1, 2],),
    ([3, 2, 1, 4],),
    ([1, 2, 3, 4, 5, 0],),
    ([0, 10, 9, 8, 20],),
]


_TASKS = {
    "P000": ("has_close_elements", _CASES_P000, _ref_p000, None),
    "P002": ("truncate_number", _CASES_P002, _ref_p002, "tolerance"),
    "P006": ("parse_nested_parens", _CASES_P006, _ref_p006, None),
    "P009": ("rolling_max", _CASES_P009, _ref_p009, None),
    "P022": ("filter_integers", _CASES_P022, _ref_p022, None),
    "P023": ("strlen", _CASES_P023, _ref_p023, None),
    "P032": ("find_zero", _CASES_P032, None, "find_zero"),
    "P039": ("prime_fib", _CASES_P039, _ref_p039, None),
    "P052": ("below_threshold", _CASES_P052, _ref_p052, None),
    "P063": ("fibfib", _CASES_P063, _ref_p063, None),
    "P076": ("is_simple_power", _CASES_P076, _ref_p076, None),
    "P099": ("closest_integer", _CASES_P099, _ref_p099, None),
    "P102": ("choose_num", _CASES_P102, _ref_p102, None),
    "P112": ("reverse_delete", _CASES_P112, _ref_p112, None),
    "P123": ("get_odd_collatz", _CASES_P123, _ref_p123, None),
    "P124": ("valid_date", _CASES_P124, _ref_p124, None),
    "P126": ("is_sorted", _CASES_P126, _ref_p126, None),
    "P127": ("intersection", _CASES_P127, _ref_p127, None),
    "P128": ("prod_signs", _CASES_P128, _ref_p128, None),
    "P135": ("can_arrange", _CASES_P135, _ref_p135, None),
}


# ---------------------------------------------------------------------------
# Result transport and comparison
# ---------------------------------------------------------------------------

_INVALID = object()


def _decode(node):
    try:
        if not isinstance(node, dict):
            return _INVALID
        tag = node.get("t")
        if tag == "none":
            return None
        if tag == "bool":
            value = node.get("v")
            return value if type(value) is bool else _INVALID
        if tag == "int":
            value = node.get("v")
            return value if type(value) is int else _INVALID
        if tag == "float":
            value = node.get("v")
            if type(value) is not str:
                return _INVALID
            try:
                return float(value)
            except BaseException:
                return _INVALID
        if tag == "str":
            value = node.get("v")
            return value if type(value) is str else _INVALID
        if tag == "decimal":
            value = node.get("v")
            if type(value) is not str:
                return _INVALID
            try:
                import decimal
                return decimal.Decimal(value)
            except BaseException:
                return _INVALID
        if tag == "fraction":
            numerator = node.get("n")
            denominator = node.get("d")
            if type(numerator) is not int or type(denominator) is not int:
                return _INVALID
            try:
                import fractions
                return fractions.Fraction(numerator, denominator)
            except BaseException:
                return _INVALID
        if tag == "list" or tag == "tuple":
            value = node.get("v")
            if type(value) is not list:
                return _INVALID
            decoded = [_decode(item) for item in value]
            return decoded if tag == "list" else tuple(decoded)
    except BaseException:
        return _INVALID
    return _INVALID


def _compare(expected, got):
    """Compare with scalar == but exact top-level container types."""
    if got is _INVALID:
        return False
    if expected is None:
        return got is None
    if type(expected) is list:
        if type(got) is not list or len(got) != len(expected):
            return False
        return all(_compare(a, b) for a, b in zip(expected, got))
    if type(expected) is tuple:
        if type(got) is not tuple or len(got) != len(expected):
            return False
        return all(_compare(a, b) for a, b in zip(expected, got))
    try:
        return got == expected
    except BaseException:
        return False


def _compare_tolerance(expected, got):
    if got is _INVALID or got is None or type(got) in (str, list, tuple, dict):
        return False
    try:
        return abs(float(got) - expected) <= 1e-6
    except BaseException:
        return False


def _poly(xs, x):
    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])


def _compare_find_zero(xs, got):
    if got is _INVALID or got is None or type(got) in (str, list, tuple, dict):
        return False
    try:
        x = float(got)
    except BaseException:
        return False
    if not math.isfinite(x):
        return False
    if all(coeff == 0 for coeff in xs):
        return True
    try:
        residual = _poly(xs, x)
    except BaseException:
        return False
    if not math.isfinite(residual):
        return False
    return abs(residual) <= 1e-4


# ---------------------------------------------------------------------------
# Subprocess runner
# ---------------------------------------------------------------------------

def _run_submission(fn_name, code, cases):
    tmpdir = None
    try:
        tmpdir = tempfile.mkdtemp(prefix="hidden_grader_")
        submission_path = os.path.join(tmpdir, "submission.py")
        harness_path = os.path.join(tmpdir, "harness.py")
        input_path = os.path.join(tmpdir, "inputs.json")
        output_path = os.path.join(tmpdir, "output.json")

        with open(submission_path, "w", encoding="utf-8", errors="surrogatepass") as handle:
            handle.write(code)
        with open(input_path, "w", encoding="utf-8") as handle:
            json.dump(cases, handle, ensure_ascii=True)
        with open(harness_path, "w", encoding="utf-8") as handle:
            handle.write(_HARNESS)

        # Per-input limits are enforced by the alarm inside the child.  This
        # is only a safety valve for code that disables the alarm or blocks in
        # C code; it is deliberately generous but keeps one verify call bounded.
        timeout = min(5.5 + 4.5 * len(cases) + 4.0, 30.0)
        env = dict(os.environ)
        env["HOME"] = tmpdir
        env["TMPDIR"] = tmpdir
        env.pop("PYTHONPATH", None)
        try:
            subprocess.run(
                [
                    sys.executable,
                    "-I",
                    harness_path,
                    submission_path,
                    input_path,
                    output_path,
                    fn_name,
                ],
                cwd=tmpdir,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=timeout,
                env=env,
            )
        except BaseException:
            return None

        try:
            with open(output_path, "r", encoding="utf-8") as handle:
                text = handle.read(2_000_001)
            if len(text) > 2_000_000:
                return None
            payload = json.loads(text)
        except BaseException:
            return None
        return payload
    except BaseException:
        return None
    finally:
        if tmpdir is not None:
            shutil.rmtree(tmpdir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def verify(task_id: str, code: str) -> str:
    try:
        entry = _TASKS.get(task_id)
        if entry is None:
            return "FAIL"
        if not isinstance(code, str) or len(code) > 2_000_000:
            return "FAIL"
        fn_name, cases, reference, special = entry

        try:
            json.dumps(cases, ensure_ascii=True)
        except BaseException:
            return "FAIL"

        payload = _run_submission(fn_name, code, cases)
        if not isinstance(payload, dict) or payload.get("ok") is not True:
            return "FAIL"
        raw_results = payload.get("results")
        if not isinstance(raw_results, list) or len(raw_results) != len(cases):
            return "FAIL"

        results = [_decode(item) for item in raw_results]

        for args, got in zip(cases, results):
            if special == "find_zero":
                if not _compare_find_zero(args[0], got):
                    return "FAIL"
            else:
                expected = reference(*args)
                if special == "tolerance":
                    if not _compare_tolerance(expected, got):
                        return "FAIL"
                else:
                    if not _compare(expected, got):
                        return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
