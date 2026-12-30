"""Hidden grader for function-level coding tasks.

Exposes:
    verify(task_id: str, code: str) -> str   # "PASS" or "FAIL"
"""

from __future__ import annotations

import itertools
import math
import os
import pickle
import random
import secrets
import select
import signal
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Tuple

# ---------------------------------------------------------------------------
# Subprocess runner script (executed in an isolated child Python process)
# ---------------------------------------------------------------------------

_RUNNER_SCRIPT = r'''
import copy
import io
import math
import numbers
import os
import pickle
import resource
import sys
import types


def _main():
    # Capture real builtins and stdlib helpers before running untrusted code.
    _type = type
    _isinstance = isinstance
    _callable = callable
    _len = len
    _bool = bool
    _int = int
    _float = float
    _str = str
    _list = list
    _tuple = tuple
    _dict = dict
    _zip = zip
    _all = all
    _getattr = getattr
    _compile = compile
    _exec = exec
    _open = open
    _deepcopy = copy.deepcopy
    _isfinite = math.isfinite
    _isclose = math.isclose
    _Integral = numbers.Integral
    _Real = numbers.Real
    _os_write = os.write
    _os_close = os.close
    _os_exit = os._exit
    _os_open = os.open
    _os_dup2 = os.dup2
    _os_devnull = os.devnull
    _O_RDONLY = os.O_RDONLY
    _ModuleType = types.ModuleType
    _dict_items = dict.items

    def _is_numpy_bool(x):
        t = _type(x)
        return t.__module__ == "numpy" and t.__name__ in ("bool_", "bool")

    def _check_exact_str(actual, expected):
        return _type(actual) is _str and actual == expected

    def _check_exact_bool(actual, expected):
        if _type(actual) is _bool:
            return actual is expected
        if _is_numpy_bool(actual):
            return _bool(actual) is expected
        return False

    def _check_exact_int(actual, expected):
        if _type(actual) is _int:
            return actual == expected
        if _type(actual) is _bool or _is_numpy_bool(actual):
            return False
        if _isinstance(actual, _Integral):
            return _int(actual) == expected
        return False

    def _check_number_exact_or_float(actual, expected):
        if _type(actual) is _bool or _is_numpy_bool(actual):
            return False
        if not _isinstance(actual, _Real):
            return False
        if _isinstance(actual, _Integral):
            iv = _int(actual)
            if _type(expected) is _int:
                return iv == expected
            return _isclose(_float(iv), expected, rel_tol=1e-12, abs_tol=1e-9)
        fv = _float(actual)
        if not _isfinite(fv):
            return False
        if _type(expected) is _int:
            return fv == expected
        return _isclose(fv, expected, rel_tol=1e-12, abs_tol=1e-9)

    def _check_median_number(actual, expected):
        if _type(actual) is _bool or _is_numpy_bool(actual):
            return False
        if not _isinstance(actual, _Real):
            return False
        if _isinstance(actual, _Integral):
            iv = _int(actual)
            if _type(expected) is _int:
                return iv == expected
            return _isclose(_float(iv), _float(expected), rel_tol=1e-12, abs_tol=1e-9)
        fv = _float(actual)
        if not _isfinite(fv):
            return False
        return _isclose(fv, _float(expected), rel_tol=1e-12, abs_tol=1e-9)

    def _check_tuple_of_2_ints(actual, expected):
        return (
            _isinstance(actual, _tuple)
            and _len(actual) == 2
            and _check_exact_int(actual[0], expected[0])
            and _check_exact_int(actual[1], expected[1])
        )

    def _check_dict_str_to_int(actual, expected):
        if not _isinstance(actual, _dict) or _len(actual) != _len(expected):
            return False
        for k, v in _dict_items(actual):
            if _type(k) is not _str or k not in expected:
                return False
            if not _check_exact_int(v, expected[k]):
                return False
        return True

    def _check_list_of_ints(actual, expected):
        if not _isinstance(actual, _list) or _len(actual) != _len(expected):
            return False
        return _all(_check_exact_int(a, e) for a, e in _zip(actual, expected))

    def _check_list_of_strs_or_int(actual, expected):
        if _type(expected) is _list:
            if not _isinstance(actual, _list) or _len(actual) != _len(expected):
                return False
            return _all(_type(a) is _str and a == e for a, e in _zip(actual, expected))
        return _check_exact_int(actual, expected)

    _comparators = {
        "exact_str": _check_exact_str,
        "exact_bool": _check_exact_bool,
        "exact_int": _check_exact_int,
        "number_exact_or_float": _check_number_exact_or_float,
        "median_number": _check_median_number,
        "tuple_of_2_ints": _check_tuple_of_2_ints,
        "dict_str_to_int": _check_dict_str_to_int,
        "list_of_ints": _check_list_of_ints,
        "list_of_strs_or_int": _check_list_of_strs_or_int,
    }

    try:
        raw = sys.stdin.buffer.read()
        payload = pickle.loads(raw)
        func_name = payload["func_name"]
        comparator_name = payload["comparator"]
        cases = payload["cases"]
        token = payload["token"]
        result_fd = payload["result_fd"]
        submission_path = payload["submission_path"]
        cpu_limit = payload["cpu_limit"]
        del raw, payload
    except BaseException:
        _os_exit(2)

    # Detach stdin completely so submitted code cannot block on input().
    try:
        os.set_inheritable(result_fd, False)
    except BaseException:
        pass
    try:
        sys.stdin = io.StringIO("")
        dn_fd = _os_open(_os_devnull, _O_RDONLY)
        _os_dup2(dn_fd, 0)
        _os_close(dn_fd)
    except BaseException:
        pass

    # Apply conservative resource limits safely.
    def _set_limit(res_id, soft_val):
        try:
            cur_soft, cur_hard = resource.getrlimit(res_id)
            if cur_hard != resource.RLIM_INFINITY:
                soft_val = min(soft_val, cur_hard)
            if cur_soft != resource.RLIM_INFINITY:
                soft_val = min(soft_val, cur_soft)
            resource.setrlimit(res_id, (soft_val, cur_hard))
        except (ValueError, OSError):
            pass

    _set_limit(resource.RLIMIT_CPU, cpu_limit)
    _set_limit(resource.RLIMIT_FSIZE, 16 * 1024 * 1024)
    _set_limit(resource.RLIMIT_AS, 4 * 1024 * 1024 * 1024)

    _check = _comparators[comparator_name]

    try:
        with _open(submission_path, "r", encoding="utf-8") as f:
            source = f.read()
        mod = _ModuleType("_submission_code")
        mod.__file__ = submission_path
        mod.__package__ = None
        sys.modules["_submission_code"] = mod
        code_obj = _compile(source, submission_path, "exec")
        _exec(code_obj, mod.__dict__)
    except BaseException:
        _os_exit(1)

    func = _getattr(mod, func_name, None)
    if not _callable(func):
        _os_exit(1)

    for args, expected in cases:
        try:
            call_args = _deepcopy(args)
            actual = func(*call_args)
            ok = _check(actual, expected)
        except BaseException:
            _os_exit(1)
        if not ok:
            _os_exit(1)

    msg = (token + ":PASS\n").encode("ascii")
    try:
        view = memoryview(msg)
        written = 0
        while written < _len(msg):
            n = _os_write(result_fd, view[written:])
            if n <= 0:
                _os_exit(1)
            written += n
        _os_close(result_fd)
    except BaseException:
        _os_exit(1)
    _os_exit(0)


_main()
'''


# ---------------------------------------------------------------------------
# Reference helpers for generating verified test suites
# ---------------------------------------------------------------------------

def _ref_p015(n: int) -> str:
    return " ".join(str(i) for i in range(n + 1))


_NUM_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
}
_WORD_LIST = list(_NUM_WORDS.keys())


def _ref_p019(numbers: str) -> str:
    if not numbers:
        return ""
    return " ".join(sorted(numbers.split(), key=lambda w: _NUM_WORDS[w]))


def _ref_p028(strings: List[str]) -> str:
    return "".join(strings)


def _ref_p035(lst: List[Any]) -> Any:
    return max(lst)


def _ref_p043(lst: List[int]) -> bool:
    seen = set()
    for x in lst:
        if -x in seen:
            return True
        seen.add(x)
    return False


def _ref_p047(lst: List[Any]) -> Any:
    s = sorted(lst)
    n = len(s)
    mid = n // 2
    if n % 2 == 1:
        return s[mid]
    return (s[mid - 1] + s[mid]) / 2.0


def _ref_p053(x: int, y: int) -> int:
    return x + y


def _ref_p055(n: int) -> int:
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _ref_p064(s: str) -> int:
    cnt = sum(1 for c in s if c in "aeiouAEIOU")
    if s and s[-1] in "yY":
        cnt += 1
    return cnt


def _ref_p075(a: int) -> bool:
    if a < 2:
        return False
    rem = a
    factors = 0
    d = 2
    while d * d <= rem:
        while rem % d == 0:
            rem //= d
            factors += 1
        d += 1
    if rem > 1:
        factors += 1
    return factors == 3


def _ref_p077(a: int) -> bool:
    n = abs(a)
    lo, hi = 0, n
    while lo <= hi:
        mid = (lo + hi) // 2
        c = mid * mid * mid
        if c == n:
            return True
        if c < n:
            lo = mid + 1
        else:
            hi = mid - 1
    return False


def _ref_p095(d: Dict[Any, Any]) -> bool:
    if not d:
        return False
    if not all(isinstance(k, str) for k in d):
        return False
    return all(k.islower() for k in d) or all(k.isupper() for k in d)


def _ref_p107(n: int) -> Tuple[int, int]:
    evens = 0
    odds = 0
    for i in range(1, n + 1):
        s = str(i)
        if s == s[::-1]:
            if i % 2 == 0:
                evens += 1
            else:
                odds += 1
    return (evens, odds)


def _ref_p111(test: str) -> Dict[str, int]:
    if not test:
        return {}
    counts: Dict[str, int] = {}
    for ch in test.split():
        counts[ch] = counts.get(ch, 0) + 1
    mx = max(counts.values())
    return {k: v for k, v in counts.items() if v == mx}


def _ref_p116(arr: List[int]) -> List[int]:
    return sorted(arr, key=lambda x: (bin(x).count("1"), x))


def _ref_p121(lst: List[int]) -> int:
    return sum(x for i, x in enumerate(lst) if i % 2 == 0 and x % 2 != 0)


def _ref_p125(txt: str) -> Any:
    if " " in txt:
        return txt.split()
    if "," in txt:
        return txt.split(",")
    return sum(1 for c in txt if c.islower() and (ord(c) - ord("a")) % 2 == 1)


def _ref_p131(n: int) -> int:
    prod = 1
    has_odd = False
    for ch in str(n):
        d = int(ch)
        if d % 2 == 1:
            prod *= d
            has_odd = True
    return prod if has_odd else 0


def _ref_p132(string: str) -> bool:
    # Equivalent to checking whether "[[]]" is a subsequence of string.
    target = "[[]]"
    idx = 0
    for ch in string:
        if ch == target[idx]:
            idx += 1
            if idx == 4:
                return True
    return False


def _ref_p160(operator: List[str], operand: List[int]) -> int:
    assert len(operator) >= 1
    assert len(operand) == len(operator) + 1
    assert all(op in {"+", "-", "*", "//", "**"} for op in operator)
    assert all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in operand)
    expr_parts = [str(operand[0])]
    for op, val in zip(operator, operand[1:]):
        expr_parts.append(op)
        expr_parts.append(str(val))
    res = eval(" ".join(expr_parts))
    assert type(res) is int
    return res


# ---------------------------------------------------------------------------
# Test suite builders (deterministic, fail-fast ordered)
# ---------------------------------------------------------------------------

def _build_p015() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs = [0, 5, 1, 2, 3, 9, 10, 11, 15, 20, 42, 99, 100, 101, 250]
    return [((n,), _ref_p015(n)) for n in inputs]


def _build_p019() -> List[Tuple[Tuple[Any, ...], Any]]:
    rng = random.Random(190019)
    inputs = [
        "three one five",
        "",
        "zero",
        "one",
        "two",
        "three",
        "four",
        "five",
        "six",
        "seven",
        "eight",
        "nine",
        "nine eight seven six five four three two one zero",
        "zero one two three four five six seven eight nine",
        "eight five four nine one seven six three two zero",
        "five zero four seven nine eight",
        "three three one one zero zero",
        "nine nine nine",
        "zero zero zero",
        "two five two zero five nine two",
        "four five",
        "five four",
        "nine zero",
        "one two",
        "six seven",
        "eight nine",
        "six five four three two one zero",
    ]
    for length in (20, 50, 150):
        words = [rng.choice(_WORD_LIST) for _ in range(length)]
        inputs.append(" ".join(words))
    return [((s,), _ref_p019(s)) for s in inputs]


def _build_p028() -> List[Tuple[Tuple[Any, ...], Any]]:
    rng = random.Random(280028)
    inputs: List[List[str]] = [
        [],
        ["a", "b", "c"],
        [""],
        ["", "", ""],
        ["a"],
        ["x", "y", "z", "w", "k"],
        ["", "a", "", "b", ""],
        ["hello", " ", "world", "!"],
        ["  ", "a ", " b", "\t", "\n"],
        ["z", "a", "m", "a", "z"],
        ["10", "2", "1"],
        ["foo", "bar", "baz"],
        ["α", "β", "γ", "🚀"],
        ["a" * 20, "b" * 20, "c" * 20],
    ]
    alphabet = "abcdefghijklmnopqrstuvwxyz0123456789 _-!"
    for count in (50, 300):
        arr = [
            "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 6)))
            for _ in range(count)
        ]
        inputs.append(arr)
    return [((arr,), _ref_p028(arr)) for arr in inputs]


def _build_p035() -> List[Tuple[Tuple[Any, ...], Any]]:
    rng = random.Random(350035)
    inputs: List[List[Any]] = [
        [1, 2, 3],
        [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
        [0],
        [1],
        [-1],
        [42],
        [-999999],
        [3.14],
        [-1, -2, -3],
        [-100, -50, -200],
        [-10**12, -10**12 - 5, -10**12 + 1],
        [99, 1, 2, 3],
        [1, 2, 99, 3, 4],
        [1, 2, 3, 99],
        [5, 5, 5],
        [0, 0],
        [-7, -7, -7],
        [1, 9, 3, 9, 2],
        list(range(-50, 51)),
        list(range(50, -51, -1)),
        [1.5, 2.7, -0.5, 2.6999],
        [-1.5, -0.1, -2.3],
        [0.0, -0.001, -10.5],
        [-10**15, 0, 10**15],
        [-10**15, -10**15 + 1],
    ]
    inputs.append([rng.randint(-1000, 1000) for _ in range(50)])
    inputs.append([rng.randint(-10**9, -1) for _ in range(200)])
    inputs.append([rng.randint(-10**6, 10**6) for _ in range(300)])
    return [((lst,), _ref_p035(lst)) for lst in inputs]


def _build_p043() -> List[Tuple[Tuple[Any, ...], Any]]:
    rng = random.Random(430043)
    inputs: List[List[int]] = [
        [1, 3, 5, 0],
        [1, 3, -2, 1],
        [1, 2, 3, 7],
        [2, 4, -5, 3, 5, 7],
        [1],
        [],
        [0],
        [-1],
        [100],
        [0, 0],
        [1, 0, 2, 0],
        [0, 0, 0],
        [0, 1, 2, 3],
        [-1, 0, 2, 3],
        [5, -5, 1, 2],
        [1, 2, 5, -5],
        [-7, 1, 2, 3, 7],
        [-3, 3],
        [3, 3],
        [-3, -3],
        [1, 2, -3],
        [-1, -2, 3],
        [1, 2, 3, -6, 4],
        [2, 2, 2, 2],
        [-5, -5, 1, 2, 3],
        [-5, -5, 5],
        [-3, 9, -1, 3, 2, 30],
        [-3, 9, -1, 3, 2, 31],
        [-3, 9, -1, 4, 2, 30],
        [-3, 9, -1, 4, 2, 31],
        [-10**12, 10**12],
        [-10**12, 10**12 - 1],
    ]
    # Larger False case: all distinct positive + non-matching negative numbers
    false_big = list(range(1, 151)) + [-x for x in range(200, 350)]
    rng.shuffle(false_big)
    inputs.append(false_big)
    # Larger True case: pair placed at the very end
    true_big = list(range(1, 299)) + [-298, 500]
    inputs.append(true_big)
    # Larger False case with a single zero
    false_zero = list(range(1, 120)) + [0] + [-x for x in range(150, 270)]
    rng.shuffle(false_zero)
    inputs.append(false_zero)
    return [((lst,), _ref_p043(lst)) for lst in inputs]


def _build_p047() -> List[Tuple[Tuple[Any, ...], Any]]:
    rng = random.Random(470047)
    inputs: List[List[Any]] = [
        [3, 1, 2, 4, 5],
        [-10, 4, 6, 1000, 10, 20],
        [5],
        [-3],
        [0],
        [2.5],
        [1, 2],
        [2, 4],
        [4, 2],
        [-5, 5],
        [-3, -2],
        [6, 5],
        [1, 2, 3, 4],
        [4, 1, 3, 2],
        [-1, 0, 1, 2],
        [-4, -3, -2, -1],
        [1, 3, 5, 7],
        [0, 0, 0, 0],
        [8, 1, 3, 9, 9, 2, 7],
        [-10, -20, -30],
        [7, 7, 7, 7, 7],
        [1, 1, 1, 100, 100],
        [1.5, 2.5, 3.5],
        [1.25, 2.75, 0.5, 4.5],
        [-2.5, -1.5],
        [10**9, 10**9 + 1],
        [-10**9, -10**9 - 1],
    ]
    for length in (51, 50, 251, 250, 301, 300):
        inputs.append([rng.randint(-10000, 10000) for _ in range(length)])
    return [((lst,), _ref_p047(lst)) for lst in inputs]


def _build_p053() -> List[Tuple[Tuple[Any, ...], Any]]:
    rng = random.Random(530053)
    pairs = [
        (2, 3),
        (5, 7),
        (0, 0),
        (0, 1),
        (1, 0),
        (0, -5),
        (-5, 0),
        (-1, 1),
        (1, -1),
        (-5, -7),
        (-10, 3),
        (10, -3),
        (-100, 100),
        (17, 29),
        (29, 17),
        (-42, 13),
        (13, -42),
        (10**12, 10**12),
        (-10**12, 10**12),
        (10**15, -10**15 + 1),
        (2**31 - 1, 1),
        (-2**31, -1),
    ]
    for _ in range(20):
        pairs.append((rng.randint(-100, 100), rng.randint(-100, 100)))
    for _ in range(20):
        pairs.append((rng.randint(-10**6, 10**6), rng.randint(-10**6, 10**6)))
    return [((x, y), _ref_p053(x, y)) for x, y in pairs]


def _build_p055() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs = [1, 8, 10, 2, 3, 4, 5, 6, 7, 9, 11, 12, 13, 14, 15, 16, 18, 20, 22, 25, 28, 30]
    return [((n,), _ref_p055(n)) for n in inputs]


def _build_p064() -> List[Tuple[Tuple[Any, ...], Any]]:
    rng = random.Random(640064)
    inputs = [
        "abcde",
        "ACEDY",
        "a", "e", "i", "o", "u",
        "A", "E", "I", "O", "U",
        "y", "Y", "b", "z", "B", "Z",
        "yy", "YY", "yY", "Yy", "yyyyy",
        "yes", "YES", "yellow", "YELLOW",
        "bye", "bYe", "BYE",
        "key", "keY", "KEY",
        "sky", "SKY", "fly", "cry", "crying",
        "yay", "YAY", "yayay",
        "rhythm", "RHYTHM", "myth", "myths",
        "syzygy", "SYZYGY", "byy", "aYa", "yAy",
        "aeiou", "AEIOU", "aeiouy", "AEIOUY", "yaeiou", "yAEIOU",
        "bcdfghjklmnpqrstvwxz",
        "BCDFGHJKLMNPQRSTVWXZ",
        "abcdefghijklmnopqrstuvwxyz",
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        "aAaEeEiIoOuU",
        "queueing",
        "strengths",
        "twyndyllyngs",
        "beautify",
        "Alone",
    ]
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for suffix in ("y", "Y", "a", "k"):
        body = "".join(rng.choice(letters) for _ in range(150))
        inputs.append(body + suffix)
    return [((s,), _ref_p064(s)) for s in inputs]


def _build_p075() -> List[Tuple[Tuple[Any, ...], Any]]:
    # Exhaustive over all valid positive integers 1 <= a <= 99, fail-fast ordered.
    priority = [
        30, 8, 12, 18, 27, 1, 2, 4, 6, 9, 16, 24, 36, 60, 84, 90,
        42, 45, 50, 66, 70, 75, 78, 92, 97, 98, 99,
    ]
    seen = set(priority)
    rest = [a for a in range(1, 100) if a not in seen]
    ordered = priority + rest
    return [((a,), _ref_p075(a)) for a in ordered]


def _build_p077() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs = [
        1, 2, -1, 64, 0, 180,
        -8, 8, -27, 27, -64, -125, 125,
        -216, 216, -343, 343, -512, 512, -729, 729, -1000, 1000, -1728, 1728,
        -2, -7, 7, -9, 9, -26, 26, -28, 28, -63, 63, -65, 65,
        -124, 124, -126, 126, -999, 999, -1001, 1001,
        4, 9, 16, 25, 36, 49, 81, 100, -4, -9, -16,
        32, 128, 256, 4096, -4096,
        1000**3, 1000**3 + 1, 1000**3 - 1,
        -(1000**3), -(1000**3) - 1, -(1000**3) + 1,
        12345**3, 12345**3 + 1, -(12345**3), -(12345**3) - 1,
        100000**3, 100000**3 + 1, 100000**3 - 1,
        -(100000**3), -(100000**3) - 1, -(100000**3) + 1,
    ]
    return [((a,), _ref_p077(a)) for a in inputs]


def _build_p095() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Dict[Any, Any]] = [
        {"a": "apple", "b": "banana"},
        {"a": "apple", "A": "banana", "B": "banana"},
        {"a": "apple", 8: "banana"},
        {"a": "apple", 8: "banana", "c": "cherry"},
        {"Name": "John", "Age": "36", "City": "Houston"},
        {"STATE": "NC", "ZIP": "12345"},
        {},
        {"a": 1},
        {"A": 1},
        {"hello": "WORLD"},
        {"HELLO": "world"},
        {"Hello": "world"},
        {"aB": 1},
        {"Ab": 1},
        {"a": 1, "B": 2},
        {"A": 1, "b": 2},
        {"a": 1, "b": 2, "C": 3},
        {"A": 1, "B": 2, "c": 3},
        {"a": 1, "bC": 2},
        {"A": 1, "Bc": 2},
        {"abc": 1, "def": 2, "Ghi": 3},
        {8: "a"},
        {8: "a", "b": "c"},
        {"A": "x", 8: "y"},
        {("a",): "x"},
        {("A",): "x"},
        {"a": 1, ("b",): 2},
        {None: "a"},
        {True: "a"},
        {1.5: "a"},
        {"a": "UPPER", "b": 123, "c": None, "d": ["Mixed"]},
        {"ALPHA": "lower", "BETA": 0, "GAMMA": {"x": 1}},
        {"fruit": "Orange", "taste": "Sweet"},
    ]
    lower_big = {f"key{chr(97 + i // 26)}{chr(97 + i % 26)}": i for i in range(50)}
    upper_big = {k.upper(): v for k, v in lower_big.items()}
    mixed_end = dict(lower_big)
    mixed_end["LAST"] = 99
    non_str_end = dict(upper_big)
    non_str_end[99] = "oops"
    inputs.extend([lower_big, upper_big, mixed_end, non_str_end])
    return [((d,), _ref_p095(d)) for d in inputs]


def _build_p107() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs = [
        3, 12, 1, 2, 4, 8, 9, 10, 11, 19, 21, 22, 23, 33, 44, 63,
        98, 99, 100, 101, 102, 111, 121, 123, 191, 201, 202,
        252, 484, 500, 777, 888, 998, 999, 1000,
    ]
    return [((n,), _ref_p107(n)) for n in inputs]


def _build_p111() -> List[Tuple[Tuple[Any, ...], Any]]:
    rng = random.Random(1110111)
    inputs = [
        "a b c",
        "a b b a",
        "a b c a b",
        "b b b b a",
        "",
        "a",
        "z",
        "m m m m m",
        "a b c d g",
        "r t g",
        "r t g r t",
        "a b c a b c d e",
        "a b a c a d a",
        "x y z y x z z",
        "a b c d e z z",
        " ".join(chr(ord("a") + i) for i in range(26)),
    ]
    alphabet = "abcdefghijklmnopqrstuvwxyz"
    for length in (100, 200):
        inputs.append(" ".join(rng.choice(alphabet) for _ in range(length)))
    # Explicit 3-way tie in a longer string
    tied = ["a"] * 15 + ["m"] * 15 + ["z"] * 15 + ["b"] * 14 + ["c"] * 10 + ["q"] * 5
    rng.shuffle(tied)
    inputs.append(" ".join(tied))
    return [((s,), _ref_p111(s)) for s in inputs]


def _build_p116() -> List[Tuple[Tuple[Any, ...], Any]]:
    rng = random.Random(1160116)
    inputs: List[List[int]] = [
        [1, 5, 2, 3, 4],
        [1, 0, 2, 3, 4],
        [],
        [0],
        [1],
        [7],
        [1024],
        [8, 4, 2, 1],
        [32, 16, 8, 4, 2, 1],
        [12, 10, 9, 6, 5, 3],
        [7, 8],
        [15, 16, 31, 32, 63, 64],
        [1024, 15, 3, 512, 7, 0],
        [0, 0, 1, 1, 3, 3, 2, 2],
        [2, 5, 77, 4, 5, 3, 5, 7, 2, 3, 4],
        [3, 6, 44, 12, 32, 5],
        [2, 4, 8, 16, 32],
        [2, 4, 8, 16, 32, 0],
        [2**20, 2**10 - 1, 0, 1, 2**15 + 1, 2**15],
    ]
    inputs.append([rng.randint(0, 100) for _ in range(50)])
    inputs.append([rng.randint(0, 10**6) for _ in range(200)])
    return [((arr,), _ref_p116(arr)) for arr in inputs]


def _build_p121() -> List[Tuple[Tuple[Any, ...], Any]]:
    rng = random.Random(1210121)
    inputs: List[List[int]] = [
        [5, 8, 7, 1],
        [3, 3, 3, 3, 3],
        [30, 13, 24, 321],
        [5],
        [4],
        [0],
        [-3],
        [-4],
        [2, 3, 4, 5, 6, 7],
        [0, 1, 0, 3, 0, 5],
        [2, 1, 3, 4, 5, 6, 8, 9],
        [-5, 2, -7, 1],
        [-1, -3, -5, -7],
        [-3, 1, 5, 2],
        [-2, -3, -4, -5],
        [5, 2, -5, 4],
        [5, 9],
        [2, 4, 8],
        [30, 13, 23, 32],
        [3, 13, 2, 9],
    ]
    inputs.append([rng.randint(-1000, 1000) for _ in range(100)])
    inputs.append([rng.randint(-10**6, 10**6) for _ in range(300)])
    return [((lst,), _ref_p121(lst)) for lst in inputs]


def _build_p125() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs = [
        "Hello world!",
        "Hello,world!",
        "abcdef",
        "a b c",
        "Hello world,foo",
        "a,b c,d",
        "1 2 3 4",
        "a,b,c",
        "Hello,world,!",
        "one,two,three,four",
        "1,2,3",
        "",
        "a",
        "b",
        "c",
        "y",
        "z",
        "abcde",
        "acegikmoqsuwy",
        "bdfhjlnprtvxz",
        "abcdefghijklmnopqrstuvwxyz",
        "ABCDEF",
        "BDFHJLNPRTVXZ",
        "aAbBcCdDeEfF",
        "aaabbb",
        "bbbbb",
        "1234567890!@#$%^&*()_+-=",
        "aa123bB!dZ",
        "Hello!",
        "abbcd",
        "aaaabb",
        "aaabb",
        "aAaBbB",
        "alpha beta gamma delta epsilon",
        "alpha,beta,gamma,delta,epsilon",
    ]
    return [((s,), _ref_p125(s)) for s in inputs]


def _build_p131() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs = [
        1, 4, 235,
        2, 3, 5, 6, 7, 8, 9,
        12, 21, 214, 111, 1024, 80102,
        20, 2468, 24680, 8000, 666666,
        10, 103, 5014, 54, 120, 5576543,
        33, 333, 999, 5555, 13579,
        98765,
        9999999999,
        246802468024680,
        135792468013579,
    ]
    return [((n,), _ref_p131(n)) for n in inputs]


def _build_p132() -> List[Tuple[Tuple[Any, ...], Any]]:
    rng = random.Random(1320132)
    inputs = [
        "[[]]",
        "[]]]]]]][[[[[]",
        "[][]",
        "[]",
        "[[][]]",
        "[[]][[",
        "",
        "[",
        "]",
        "][",
        "[[",
        "]]",
        "[[]",
        "[]]",
        "[[[",
        "]]]",
        "[][]]",
        "[[][]",
        "[[[]]",
        "[[]]]",
        "[[[]",
        "]]][[[",
        "][][[",
        "][[]][]",
        "][][[]",
        "][[][[]",
        "[[[[[[[[[]",
        "[]]]]]]]]]",
        "[]" * 25,
        "[]" * 25 + "]",
        "[" + "[]" * 25,
        "]" * 50 + "[[]]" + "[" * 50,
        "]" * 50 + "[]" + "[" * 50,
        "]" * 50 + "[[]" + "[" * 50,
        "]" * 50 + "[]]" + "[" * 50,
    ]
    # All 32 strings of length 5 (catches subtle state-machine / greedy bugs)
    seen = set(inputs)
    for bits in itertools.product("[]", repeat=5):
        s = "".join(bits)
        if s not in seen:
            inputs.append(s)
            seen.add(s)
    # Deterministic random strings of varied lengths up to 150
    for length in (6, 8, 12, 20, 40, 150):
        for _ in range(4):
            s = "".join(rng.choice("[]") for _ in range(length))
            if s not in seen:
                inputs.append(s)
                seen.add(s)
    return [((s,), _ref_p132(s)) for s in inputs]


def _build_p160() -> List[Tuple[Tuple[Any, ...], Any]]:
    pairs: List[Tuple[List[str], List[int]]] = [
        (["+", "*", "-"], [2, 3, 4, 5]),
        (["+"], [0, 0]),
        (["+"], [15, 27]),
        (["-"], [5, 12]),
        (["-"], [10, 10]),
        (["*"], [0, 99]),
        (["*"], [6, 7]),
        (["//"], [7, 2]),
        (["//"], [8, 2]),
        (["//"], [0, 5]),
        (["//"], [3, 5]),
        (["**"], [2, 10]),
        (["**"], [5, 0]),
        (["**"], [0, 5]),
        (["**", "*", "+"], [2, 3, 4, 5]),
        (["+", "*", "**"], [1, 2, 3, 2]),
        (["*", "**"], [2, 3, 2]),
        (["//", "**"], [100, 2, 3]),
        (["-", "**"], [2, 3, 2]),
        (["+", "//", "*"], [7, 3, 4, 5]),
        (["//", "*"], [12, 3, 2]),
        (["*", "//"], [5, 3, 2]),
        (["-", "+"], [10, 3, 2]),
        (["-", "-"], [10, 3, 2]),
        (["//", "//"], [20, 3, 2]),
        (["**", "**"], [2, 3, 2]),
        (["**", "**"], [2, 2, 3]),
        (["+", "*", "-", "//"], [10, 2, 3, 7, 2]),
        (["-", "*", "+", "//", "**"], [100, 3, 4, 200, 2, 3]),
        (["+", "*", "**", "//", "-"], [1, 2, 3, 2, 4, 5]),
        (["//", "*", "//", "*", "+"], [100, 7, 3, 5, 4, 1]),
        (["+", "-", "+", "-", "*"], [0, 5, 10, 3, 2, 4]),
        (
            ["+", "*", "-", "//", "+", "**", "-", "*", "+", "//"],
            [3, 4, 5, 20, 3, 2, 4, 7, 2, 15, 4],
        ),
        (
            ["**", "+", "*", "//", "-", "**", "*", "+", "-", "//", "+", "*"],
            [3, 3, 10, 6, 4, 2, 2, 3, 5, 1, 9, 2, 7],
        ),
    ]
    return [((ops, vals), _ref_p160(ops, vals)) for ops, vals in pairs]


# ---------------------------------------------------------------------------
# Task registry
# ---------------------------------------------------------------------------

_TASK_CONFIG: Dict[str, Tuple[str, str, float, Any]] = {
    "P015": ("string_sequence", "exact_str", 5.0, _build_p015),
    "P019": ("sort_numbers", "exact_str", 5.0, _build_p019),
    "P028": ("concatenate", "exact_str", 5.0, _build_p028),
    "P035": ("max_element", "number_exact_or_float", 5.0, _build_p035),
    "P043": ("pairs_sum_to_zero", "exact_bool", 5.0, _build_p043),
    "P047": ("median", "median_number", 5.0, _build_p047),
    "P053": ("add", "exact_int", 5.0, _build_p053),
    "P055": ("fib", "exact_int", 8.0, _build_p055),
    "P064": ("vowels_count", "exact_int", 5.0, _build_p064),
    "P075": ("is_multiply_prime", "exact_bool", 10.0, _build_p075),
    "P077": ("iscube", "exact_bool", 5.0, _build_p077),
    "P095": ("check_dict_case", "exact_bool", 5.0, _build_p095),
    "P107": ("even_odd_palindrome", "tuple_of_2_ints", 5.0, _build_p107),
    "P111": ("histogram", "dict_str_to_int", 5.0, _build_p111),
    "P116": ("sort_array", "list_of_ints", 5.0, _build_p116),
    "P121": ("solution", "exact_int", 5.0, _build_p121),
    "P125": ("split_words", "list_of_strs_or_int", 5.0, _build_p125),
    "P131": ("digits", "exact_int", 5.0, _build_p131),
    "P132": ("is_nested", "exact_bool", 5.0, _build_p132),
    "P160": ("do_algebra", "exact_int", 5.0, _build_p160),
}

_CASES_CACHE: Dict[str, List[Tuple[Tuple[Any, ...], Any]]] = {}


def _get_cases(task_id: str) -> List[Tuple[Tuple[Any, ...], Any]]:
    cases = _CASES_CACHE.get(task_id)
    if cases is None:
        cases = _TASK_CONFIG[task_id][3]()
        _CASES_CACHE[task_id] = cases
    return cases


def _kill_process_group(pid: int) -> None:
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        pass


def verify(task_id: str, code: str) -> str:
    """Verify submitted Python source `code` against task `task_id`.

    Returns "PASS" if all tests succeed within the time limit, else "FAIL".
    Never raises.
    """
    try:
        if not isinstance(task_id, str) or task_id not in _TASK_CONFIG:
            return "FAIL"
        if not isinstance(code, str) or not code.strip():
            return "FAIL"
        try:
            code_bytes = code.encode("utf-8")
        except UnicodeEncodeError:
            return "FAIL"
        if b"\x00" in code_bytes:
            return "FAIL"

        func_name, comparator, timeout, _ = _TASK_CONFIG[task_id]
        cases = _get_cases(task_id)
        token = secrets.token_hex(16)
        expected_msg = f"{token}:PASS\n".encode("ascii")

        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["OPENBLAS_NUM_THREADS"] = "1"
        env["OMP_NUM_THREADS"] = "1"
        env["MKL_NUM_THREADS"] = "1"
        env["NUMEXPR_NUM_THREADS"] = "1"

        with tempfile.TemporaryDirectory(prefix="grader_") as tmpdir:
            submission_path = os.path.join(tmpdir, "_submission_code.py")
            with open(submission_path, "wb") as f:
                f.write(code_bytes)

            read_fd, write_fd = os.pipe()
            write_closed = False
            proc = None
            try:
                payload = pickle.dumps(
                    {
                        "func_name": func_name,
                        "comparator": comparator,
                        "cases": cases,
                        "token": token,
                        "result_fd": write_fd,
                        "submission_path": submission_path,
                        "cpu_limit": int(math.ceil(timeout)) + 2,
                    },
                    protocol=pickle.HIGHEST_PROTOCOL,
                )

                proc = subprocess.Popen(
                    [sys.executable, "-c", _RUNNER_SCRIPT],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    cwd=tmpdir,
                    env=env,
                    pass_fds=(write_fd,),
                    start_new_session=True,
                )

                # Close the write end in the parent immediately so reading won't block.
                os.close(write_fd)
                write_closed = True

                try:
                    proc.communicate(input=payload, timeout=timeout)
                except subprocess.TimeoutExpired:
                    _kill_process_group(proc.pid)
                    try:
                        proc.wait(timeout=2.0)
                    except subprocess.TimeoutExpired:
                        pass
                    return "FAIL"
                finally:
                    # Clean up any orphaned child processes spawned by the submission.
                    _kill_process_group(proc.pid)

                # Read verdict from the dedicated pipe (bounded + non-blocking).
                chunks = []
                total = 0
                max_read = len(expected_msg) + 64
                while total < max_read:
                    ready, _, _ = select.select([read_fd], [], [], 1.0)
                    if not ready:
                        break
                    chunk = os.read(read_fd, max_read - total)
                    if not chunk:
                        break
                    chunks.append(chunk)
                    total += len(chunk)
                result = b"".join(chunks)

                if proc.returncode == 0 and result == expected_msg:
                    return "PASS"
                return "FAIL"
            finally:
                if not write_closed:
                    try:
                        os.close(write_fd)
                    except OSError:
                        pass
                try:
                    os.close(read_fd)
                except OSError:
                    pass
                if proc is not None and proc.poll() is None:
                    _kill_process_group(proc.pid)
                    try:
                        proc.wait(timeout=2.0)
                    except subprocess.TimeoutExpired:
                        pass
    except BaseException:
        return "FAIL"
