"""Hidden grader for function-level coding tasks.

Exposes:
    verify(task_id: str, code: str) -> str   # returns "PASS" or "FAIL"
"""

from __future__ import annotations

import math
import os
import pickle
import random
import secrets
import signal
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Tuple

# Subprocess bootstrap script. Receives:
#   argv[1]: writable pipe fd number for the pass nonce
#   argv[2]: soft CPU limit in seconds (integer)
# Reads pickled payload (fn_name, code, cases, comparator_name, nonce) from stdin.
_RUNNER_SCRIPT = r"""
import copy
import decimal
import math
import numbers
import os
import pickle
import sys
import types

def _main():
    _os_write = os.write
    _os_close = os.close
    _os_exit = os._exit
    _type = type
    _isinstance = isinstance
    _bool = bool
    _int = int
    _float = float
    _str = str
    _list = list
    _tuple = tuple
    _dict = dict
    _len = len
    _callable = callable
    _getattr = getattr
    _hasattr = hasattr
    _deepcopy = copy.deepcopy
    _isclose = math.isclose
    _isfinite = math.isfinite
    _Integral = numbers.Integral
    _Real = numbers.Real
    _Decimal = decimal.Decimal

    result_fd = _int(sys.argv[1])
    cpu_limit = _int(sys.argv[2])
    try:
        os.set_inheritable(result_fd, False)
    except Exception:
        pass

    try:
        payload_bytes = sys.stdin.buffer.read()
    except Exception:
        _os_exit(1)

    # Redirect stdin/stdout/stderr to /dev/null before running untrusted code.
    try:
        devnull_r = os.open(os.devnull, os.O_RDONLY)
        os.dup2(devnull_r, 0)
        os.close(devnull_r)
        sys.stdin = open(os.devnull, "r")
    except Exception:
        pass

    # Apply CPU time limit if supported.
    try:
        import resource
        soft, hard = resource.getrlimit(resource.RLIMIT_CPU)
        new_hard = cpu_limit + 5 if hard == resource.RLIM_INFINITY else min(hard, cpu_limit + 5)
        new_soft = min(cpu_limit, new_hard)
        resource.setrlimit(resource.RLIMIT_CPU, (new_soft, new_hard))
    except Exception:
        pass

    try:
        fn_name, code, cases, comparator, nonce = pickle.loads(payload_bytes)
        del payload_bytes
    except Exception:
        _os_exit(1)

    def _is_bool(val):
        t = _type(val)
        if t is _bool:
            return True
        return _getattr(t, "__module__", None) == "numpy" and t.__name__ in ("bool_", "bool")

    def _to_int(val):
        if _is_bool(val):
            return None
        t = _type(val)
        if t is _int:
            return val
        if _isinstance(val, _int):
            return _int(val)
        if _isinstance(val, _Integral):
            return _int(val)
        if _getattr(t, "__module__", None) == "numpy" and _hasattr(val, "item"):
            try:
                item = val.item()
                if _type(item) is _int:
                    return item
            except Exception:
                return None
        return None

    def _to_real(val):
        if _is_bool(val):
            return None
        t = _type(val)
        if t is _int or t is _float:
            try:
                f = _float(val)
            except Exception:
                return None
            return f if _isfinite(f) else None
        if _isinstance(val, (_int, _float, _Real, _Decimal)):
            try:
                f = _float(val)
            except Exception:
                return None
            return f if _isfinite(f) else None
        if _getattr(t, "__module__", None) == "numpy" and _hasattr(val, "item"):
            try:
                item = val.item()
                if _type(item) is _int or _type(item) is _float:
                    f = _float(item)
                    return f if _isfinite(f) else None
            except Exception:
                return None
        return None

    def _check(actual, expected):
        if comparator == "str":
            return _isinstance(actual, _str) and _str.__eq__(actual, expected) is True

        if comparator == "bool":
            return _is_bool(actual) and (_bool(actual) is expected)

        if comparator == "int":
            v = _to_int(actual)
            return v is not None and _int.__eq__(v, expected) is True

        if comparator == "real":
            f = _to_real(actual)
            return f is not None and _isclose(f, _float(expected), rel_tol=1e-9, abs_tol=1e-9)

        if comparator == "int_or_real_by_expected":
            if _type(expected) is _int:
                v = _to_int(actual)
                return v is not None and _int.__eq__(v, expected) is True
            f = _to_real(actual)
            return f is not None and _isclose(f, _float(expected), rel_tol=1e-9, abs_tol=1e-9)

        if comparator == "tuple_2_int":
            if not _isinstance(actual, _tuple) or _len(actual) != 2:
                return False
            v0 = _to_int(actual[0])
            v1 = _to_int(actual[1])
            return (
                v0 is not None
                and v1 is not None
                and _int.__eq__(v0, expected[0]) is True
                and _int.__eq__(v1, expected[1]) is True
            )

        if comparator == "dict_str_int":
            if not _isinstance(actual, _dict) or _len(actual) != _len(expected):
                return False
            for k, v in actual.items():
                if not _isinstance(k, _str) or k not in expected:
                    return False
                iv = _to_int(v)
                if iv is None or _int.__eq__(iv, expected[k]) is not True:
                    return False
            return True

        if comparator == "list_int":
            if not _isinstance(actual, _list) or _len(actual) != _len(expected):
                return False
            for a, e in zip(actual, expected):
                iv = _to_int(a)
                if iv is None or _int.__eq__(iv, e) is not True:
                    return False
            return True

        if comparator == "list_str_or_int":
            if _type(expected) is _list:
                if not _isinstance(actual, _list) or _len(actual) != _len(expected):
                    return False
                for a, e in zip(actual, expected):
                    if not _isinstance(a, _str) or _str.__eq__(a, e) is not True:
                        return False
                return True
            v = _to_int(actual)
            return v is not None and _int.__eq__(v, expected) is True

        return False

    try:
        try:
            compiled = compile(code, "<submission>", "exec")
        except SyntaxError:
            # Handle UTF-8 BOM or coding cookie in Unicode string.
            compiled = compile(code.encode("utf-8"), "<submission>", "exec")

        mod = types.ModuleType("submission")
        sys.modules["submission"] = mod
        exec(compiled, mod.__dict__)

        func = mod.__dict__.get(fn_name)
        if not _callable(func):
            _os_exit(1)

        for args, expected in cases:
            call_args = _deepcopy(args)
            actual = func(*call_args)
            if not _check(actual, expected):
                _os_exit(1)

        token_bytes = nonce.encode("ascii")
        written = 0
        while written < _len(token_bytes):
            n = _os_write(result_fd, token_bytes[written:])
            if n <= 0:
                _os_exit(1)
            written += n
        _os_close(result_fd)
        _os_exit(0)
    except BaseException:
        _os_exit(1)

_main()
"""


# ---------------------------------------------------------------------------
# Reference helpers & deterministic test builders for all 20 tasks
# ---------------------------------------------------------------------------


def _build_p015() -> List[Tuple[Tuple[Any, ...], Any]]:
    ns = [0, 1, 2, 3, 4, 5, 9, 10, 11, 15, 19, 20, 42, 99, 100, 101, 250, 500]
    return [((n,), " ".join(str(i) for i in range(n + 1))) for n in ns]


def _build_p019() -> List[Tuple[Tuple[Any, ...], Any]]:
    words = [
        "zero", "one", "two", "three", "four",
        "five", "six", "seven", "eight", "nine",
    ]
    val = {w: i for i, w in enumerate(words)}

    def ref(s: str) -> str:
        if not s:
            return ""
        return " ".join(sorted(s.split(" "), key=lambda w: val[w]))

    inputs = [
        "",
        *words,
        "three one five",
        "zero one two three four five six seven eight nine",
        "nine eight seven six five four three two one zero",
        "eight five four nine one seven six three two zero",
        "two one",
        "four five",
        "nine eight",
        "zero eight",
        "three three",
        "one one one",
        "five zero four seven nine eight",
        "six five four three two one zero",
        "nine zero nine zero five five",
        "seven two seven zero two nine one four six three eight five",
    ]
    rng = random.Random(19001)
    long_seq = [rng.choice(words) for _ in range(80)]
    # Ensure all 10 numerals appear
    long_seq[:10] = words[::-1]
    rng.shuffle(long_seq)
    inputs.append(" ".join(long_seq))

    return [((s,), ref(s)) for s in inputs]


def _build_p028() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[List[str]] = [
        [],
        [""],
        ["", "", ""],
        ["a"],
        ["a", "b", "c"],
        ["x", "y", "z", "w", "k"],
        ["c", "b", "a"],
        ["a", "a", "a"],
        ["", "a", "", "b", ""],
        ["hello", " ", "world"],
        [" a", "b ", " c "],
        ["ab", "cd", "ef"],
        ["\n", "\t", "123", "!@#"],
        ["α", "β", "γ", "δ"],
        [str(i) for i in range(500)],
    ]
    return [((xs,), "".join(xs)) for xs in inputs]


def _build_p035() -> List[Tuple[Tuple[Any, ...], Any]]:
    rng = random.Random(35001)
    big = [rng.randint(-10**9, 10**9) for _ in range(400)]
    inputs: List[List[Any]] = [
        [1, 2, 3],
        [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
        [0],
        [42],
        [-7],
        [-10**12],
        [10**12],
        [-1, -2, -3],
        [-100, -50, -200, -10],
        [-10**12, -10**11, -10**12 - 1],
        [100, 1, 2, 3],
        [1, 2, 3, 100],
        [1, 100, 2],
        [10, 5, 20],
        [0, 1, 2],
        [5, 5, 5],
        [-3, -3],
        [3, 7, 7, 2],
        [-1000, 5],
        [9, 10, 2],
        [99, 100],
        [1.5, 2.5, 2.49],
        [-5.5, -0.25, -10.3],
        [0.0, -0.1, 0.0001],
        [3.14],
        big,
    ]
    return [((xs,), max(xs)) for xs in inputs]


def _build_p043() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(xs: List[int]) -> bool:
        seen = set()
        for x in xs:
            if -x in seen:
                return True
            seen.add(x)
        return False

    inputs: List[List[int]] = [
        [1, 3, 5, 0],
        [1, 3, -2, 1],
        [1, 2, 3, 7],
        [2, 4, -5, 3, 5, 7],
        [1],
        [],
        [0],
        [-1],
        [0, 0],
        [1, 0, 2, 0, 3],
        [0, 0, 0],
        [0, -1, -2],
        [0, 1, 2, 3],
        [1, -1],
        [-1, 1],
        [-100, 100],
        [5, -5, 1, 2],
        [1, 2, 5, -5],
        [5, 1, 2, -5],
        [1, 5, 2, 3, -5],
        [2, 2, 2],
        [-3, -3, 2, 2],
        [1, 2, -3],
        [1, 2, -2],
        [-3, 9, -1, 3, 2, 30],
        [-3, 9, -1, 3, 2, 31],
        [-3, 9, -1, 4, 2, 30],
        [-3, 9, -1, 4, 2, 31],
        [10**9, -10**9],
        [10**9, 10**9],
        list(range(1, 201)),
        [-9999] + list(range(1, 199)) + [9999],
        [-2 * i - 1 for i in range(100)] + [2 * i for i in range(1, 101)],
    ]
    return [((xs,), ref(xs)) for xs in inputs]


def _build_p047() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(xs: List[Any]) -> float:
        s = sorted(xs)
        n = len(s)
        if n % 2 == 1:
            return s[n // 2]
        return (s[n // 2 - 1] + s[n // 2]) / 2.0

    rng = random.Random(47001)
    big_odd = [rng.randint(-10**6, 10**6) for _ in range(201)]
    big_even = [rng.randint(-10**6, 10**6) for _ in range(200)]

    inputs: List[List[Any]] = [
        [3, 1, 2, 4, 5],
        [-10, 4, 6, 1000, 10, 20],  # True median is 8.0 (docstring had typo 15.0)
        [5],
        [-7],
        [0],
        [2.5],
        [1, 2],
        [6, 5],
        [-1, 0],
        [-5, -2],
        [4, 4],
        [8, 1, 3, 9, 9, 2, 7],
        [1, 1, 1, 100],
        [100, 1, 2],
        [-3, -1, -2],
        [1, 2, 3, 4],
        [4, 1, 3, 2],
        [1, 1, 2, 2],
        [1, 2, 3, 1000],
        [-10, -20, -30, -40],
        [10, 1, 2, 3],
        [1, 2, 4, 5],
        [0, 0, 0, 0],
        [1.5, 2.5, 3.5],
        [0.1, 0.4, 0.2, 0.3],
        [-2.5, -0.5, -1.5, -3.5],
        big_odd,
        big_even,
    ]
    return [((xs,), ref(xs)) for xs in inputs]


def _build_p053() -> List[Tuple[Tuple[Any, ...], Any]]:
    pairs = [
        (0, 0), (0, 1), (1, 0), (2, 3), (5, 7), (7, 5),
        (-1, -1), (-5, 3), (5, -3), (-10, 10), (10, -10),
        (-100, -200), (0, -42), (-42, 0),
        (10**9, 10**9), (-10**9, 10**9),
        (10**12, -10**12 + 7), (123456789012, 987654321098),
        (-10**15, -10**15), (10**15, -10**15),
    ]
    rng = random.Random(53001)
    for _ in range(50):
        pairs.append((rng.randint(-10**6, 10**6), rng.randint(-10**6, 10**6)))
    return [((x, y), x + y) for x, y in pairs]


def _build_p055() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(n: int) -> int:
        a, b = 0, 1
        for _ in range(n):
            a, b = b, a + b
        return a

    ns = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 18, 20, 22, 25, 28, 30]
    return [((n,), ref(n)) for n in ns]


def _build_p064() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(s: str) -> int:
        cnt = sum(1 for c in s if c in "aeiouAEIOU")
        if s[-1] in "yY":
            cnt += 1
        return cnt

    words = [
        "abcde", "ACEDY",
        "a", "e", "i", "o", "u", "A", "E", "I", "O", "U", "y", "Y",
        "b", "z", "B", "Z",
        "yy", "yyy", "YY", "yY", "Yy",
        "yes", "YES", "bye", "bYe", "BYE",
        "key", "keY", "KEY", "sky", "SKY",
        "yey", "yEy", "yoyo", "yoyoy",
        "rhythm", "RHYTHM", "myth", "syzygy",
        "aey", "AEY",
        "aaa", "AAA", "aeiouAEIOU", "aeiouyAEIOUY",
        "bcdfghjklmnpqrstvwxz", "BCDFGHJKLMNPQRSTVWXZ",
        "Alone", "bacedy", "Queueing", "Programming", "yellow", "YELLOW",
    ]
    return [((w,), ref(w)) for w in words]


def _build_p075() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(a: int) -> bool:
        cnt = 0
        x = a
        d = 2
        while d * d <= x:
            while x % d == 0:
                x //= d
                cnt += 1
            d += 1
        if x > 1:
            cnt += 1
        return cnt == 3

    return [((a,), ref(a)) for a in range(1, 100)]


def _build_p077() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(a: int) -> bool:
        n = abs(a)
        r = round(n ** (1.0 / 3.0))
        return any((r + d) ** 3 == n for d in (-1, 0, 1))

    nums = [
        1, 2, -1, 64, 0, 180,
        -2, -3, -4, -7, -8, -9, -16, -25, -26, -27, -28,
        -63, -64, -65, -124, -125, -126, -216, -729, -1000, -1001, -1728, -1729,
        3, 4, 7, 8, 9, 16, 25, 26, 27, 28, 36, 49, 63, 65, 81, 100,
        124, 125, 126, 215, 216, 217, 343, 512, 729, 999, 1000, 1001,
        1728, 1729, 3375, 27000,
        100**3, 100**3 + 1, 100**3 - 1, -(100**3), -(100**3) - 1, -(100**3) + 1,
        1000**3, 1000**3 + 1, 1000**3 - 1, -(1000**3), -(1000**3) - 1, -(1000**3) + 1,
        1234**3, 1234**3 + 1, -(1234**3),
        10000**3, 10000**3 + 1, 10000**3 - 1, -(10000**3),
    ]
    return [((a,), ref(a)) for a in nums]


def _build_p095() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(d: Dict[Any, Any]) -> bool:
        if not d:
            return False
        if not all(isinstance(k, str) for k in d):
            return False
        return all(k.islower() for k in d) or all(k.isupper() for k in d)

    dicts: List[Dict[Any, Any]] = [
        {"a": "apple", "b": "banana"},
        {"a": "apple", "A": "banana", "B": "banana"},
        {"a": "apple", 8: "banana"},
        {"Name": "John", "Age": "36", "City": "Houston"},
        {"STATE": "NC", "ZIP": "12345"},
        {},
        {"a": 1},
        {"A": 1},
        {"abc": 1},
        {"ABC": 1},
        {"Abc": 1},
        {"aBc": 1},
        {"abC": 1},
        {"a": 1, "b": 2, "C": 3},
        {"A": 1, "B": 2, "c": 3},
        {"a": 1, "b": 2, "Cd": 3},
        {"a": 1, "b": 2, 8: 3},
        {"A": 1, "B": 2, 8: 3},
        {8: "apple", "a": "banana"},
        {"A": "apple", "b": "banana"},
        {"a": "apple", "B": "banana"},
        {1: "a", 2: "b"},
        {None: "a"},
        {True: "a"},
        {("a",): "a"},
        {3.14: "pi"},
        {"a": "APPLE", "b": "BANANA", "c": 123, "d": None},
        {"AA": "apple", "BB": "banana", "CC": 456},
        {"fruit": "Orange", "taste": "Sweet"},
        {"": "empty"},
        {"123": "num"},
        {"a": 1, "": 2},
        {"A": 1, "123": 2},
        {"---": "dash"},
        {chr(ord("a") + i): i for i in range(26)},
        {chr(ord("A") + i): i for i in range(26)},
        {**{chr(ord("a") + i): i for i in range(10)}, "Z": 99},
    ]
    return [((d,), ref(d)) for d in dicts]


def _build_p107() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(n: int) -> Tuple[int, int]:
        even = odd = 0
        for x in range(1, n + 1):
            s = str(x)
            if s == s[::-1]:
                if x % 2 == 0:
                    even += 1
                else:
                    odd += 1
        return (even, odd)

    ns = [
        1, 2, 3, 4, 5, 8, 9, 10, 11, 12, 19, 20, 22, 25, 33, 44, 63,
        98, 99, 100, 101, 111, 121, 123, 202, 222, 303, 444, 500, 777, 888, 998, 999, 1000,
    ]
    return [((n,), ref(n)) for n in ns]


def _build_p111() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(s: str) -> Dict[str, int]:
        if not s:
            return {}
        counts: Dict[str, int] = {}
        for ch in s.split(" "):
            if ch:
                counts[ch] = counts.get(ch, 0) + 1
        if not counts:
            return {}
        mx = max(counts.values())
        return {k: v for k, v in counts.items() if v == mx}

    all_26 = " ".join(chr(ord("a") + i) for i in range(26))
    inputs = [
        "a b c",
        "a b b a",
        "a b c a b",
        "b b b b a",
        "",
        "a",
        "z",
        "a b c d e",
        "a b c d g",
        "r t g",
        "a a a a a",
        "a a b b c c c",
        "a a a b b c c c",
        "z z y y x x w",
        "b b b a a a c",
        all_26,
        all_26 + " m z m z",
    ]
    return [((s,), ref(s)) for s in inputs]


def _build_p116() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(arr: List[int]) -> List[int]:
        return sorted(arr, key=lambda x: (bin(x).count("1"), x))

    rng = random.Random(11601)
    big = [rng.randint(0, 10000) for _ in range(100)]
    inputs: List[List[int]] = [
        [],
        [0],
        [1],
        [7],
        [1, 5, 2, 3, 4],
        [1, 0, 2, 3, 4],
        [0, 1, 2, 3, 4, 5, 6, 7, 8],
        [8, 4, 2, 1],
        [12, 10, 9, 6, 5, 3],
        [10, 3, 9],
        [2, 5, 77, 4, 5, 3, 5, 7, 2, 3, 4],
        [0, 0, 3, 3, 2, 2],
        [255, 256, 127, 128, 63, 64, 31, 32, 0],
        [3, 6, 44, 12, 32, 5],
        [2, 4, 8, 16, 32],
        [7, 3, 1, 0],
        [1023, 1024, 511, 512, 1000000, 999999],
        big,
    ]
    return [((arr,), ref(arr)) for arr in inputs]


def _build_p121() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(lst: List[int]) -> int:
        return sum(x for i, x in enumerate(lst) if i % 2 == 0 and x % 2 == 1)

    rng = random.Random(12101)
    big = [rng.randint(-1000, 1000) for _ in range(200)]
    inputs: List[List[int]] = [
        [5, 8, 7, 1],
        [3, 3, 3, 3, 3],
        [30, 13, 24, 321],
        [1],
        [2],
        [-3],
        [0],
        [-4],
        [2, 5, 4, 7],
        [2, 1, 2, 3, 2, 5],
        [1, 2, 3, 4],
        [4, 3, 6, 5],
        [5, 9],
        [2, 4, 8],
        [30, 13, 23, 32],
        [9, 2, 2],
        [2, 2, 9],
        [-5, 3, -7, 1],
        [-1, -2, 3, -4, -5],
        [-2, -3, -4, -5],
        [3, 13, 2, 9],
        [0, 1, 0, 3, 0],
        big,
    ]
    return [((xs,), ref(xs)) for xs in inputs]


def _build_p125() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(txt: str) -> Any:
        if " " in txt:
            return txt.split()
        if "," in txt:
            return txt.split(",")
        return sum(1 for c in txt if "a" <= c <= "z" and (ord(c) - ord("a")) % 2 == 1)

    inputs = [
        # Branch 1: single spaces (including commas to verify priority)
        "Hello world!",
        "Hello, world!",
        "a,b c,d",
        "one two three four",
        "Hello world,!",
        "a b",
        # Branch 2: commas without whitespace
        "Hello,world!",
        "a,b,c",
        "one,two,three,four",
        "Hello,Hello,world!",
        # Branch 3: neither whitespace nor commas
        "abcdef",
        "aaabb",
        "aaaBb",
        "",
        "a",
        "b",
        "y",
        "z",
        "ABCDEF",
        "BDFHJLNPRTVXZ",
        "aAbBcCdDeEfF",
        "acegikmoqsuwy",
        "bdfhjlnprtvxz",
        "abcdefghijklmnopqrstuvwxyz",
        "1234567890!@#$%^&*()",
        "b2d4f6!@#",
    ]
    return [((s,), ref(s)) for s in inputs]


def _build_p131() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(n: int) -> int:
        prod = 1
        has_odd = False
        for ch in str(n):
            d = int(ch)
            if d % 2 == 1:
                prod *= d
                has_odd = True
        return prod if has_odd else 0

    nums = [
        1, 2, 3, 4, 5, 6, 7, 8, 9,
        235, 20, 2468, 8000, 2040608,
        10, 12, 21, 214, 111, 20102, 12468,
        305, 5014, 90009,
        33, 555, 999,
        24689, 92468,
        5576543, 987654321, 1357913579, 2468024680,
    ]
    return [((n,), ref(n)) for n in nums]


def _build_p132() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(s: str) -> bool:
        target = "[[]]"
        pos = 0
        for ch in s:
            if ch == target[pos]:
                pos += 1
                if pos == 4:
                    return True
        return False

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
        "[][",
        "][]",
        "[][]]",
        "[][][]",
        "][][]][",
        "][][][][",
        "[]][[]",
        "[]][[]]",
        "][[]][",
        "[[[[",
        "]]]]",
        "[[[[[]",
        "[]]]]]",
        "]]]][[[[",
        "[[[]",
        "[[[]]",
        "[[]]]",
        "[[[[]]]]",
        "]" * 10 + "[" + "]" + "[" * 10 + "]",
        "]" * 10 + "[[" + "]]" + "[" * 10,
        "[]" * 10,
        "[" * 15 + "]",
        "[" + "]" * 15,
        "[" * 10 + "]" * 10,
    ]
    return [((s,), ref(s)) for s in inputs]


def _build_p160() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(ops: List[str], vals: List[int]) -> int:
        expr = str(vals[0])
        for op, v in zip(ops, vals[1:]):
            expr += f" {op} {v}"
        return int(eval(expr, {"__builtins__": {}}, {}))

    cases_raw: List[Tuple[List[str], List[int]]] = [
        (["+", "*", "-"], [2, 3, 4, 5]),
        (["+"], [3, 4]),
        (["-"], [10, 3]),
        (["-"], [3, 10]),
        (["*"], [6, 7]),
        (["//"], [7, 2]),
        (["//"], [8, 2]),
        (["**"], [2, 5]),
        (["+"], [0, 0]),
        (["-"], [0, 5]),
        (["*"], [5, 0]),
        (["//"], [0, 5]),
        (["**"], [5, 0]),
        (["**"], [0, 3]),
        (["+", "**"], [2, 3, 2]),
        (["-", "**"], [2, 3, 2]),
        (["*", "**"], [2, 3, 2]),
        (["//", "**"], [100, 2, 3]),
        (["**", "*"], [2, 3, 4]),
        (["+", "//"], [1, 7, 2]),
        (["-", "//"], [1, 7, 2]),
        (["**", "*", "+"], [2, 3, 4, 5]),
        (["//", "*"], [7, 3, 4]),
        (["-", "-"], [10, 3, 2]),
        (["-", "+"], [10, 3, 2]),
        (["//", "*"], [7, 2, 3]),
        (["*", "//"], [3, 7, 2]),
        (["//", "//"], [20, 4, 2]),
        (["**", "**"], [2, 3, 2]),
        (["+", "**", "**"], [1, 2, 3, 2]),
        (["+", "-", "*", "//", "**"], [10, 20, 3, 7, 2, 2]),
        (["**", "//", "+", "-", "*"], [3, 3, 4, 5, 2, 3]),
        (["*", "+", "-", "//", "*", "**"], [2, 3, 10, 15, 2, 3, 2]),
        (["+", "*", "-", "//", "+", "*"], [1, 2, 3, 9, 4, 5, 6]),
    ]
    return [((ops, vals), ref(ops, vals)) for ops, vals in cases_raw]


# task_id -> (function_name, comparator_name, timeout_seconds, test_cases)
_TASKS: Dict[str, Tuple[str, str, float, List[Tuple[Tuple[Any, ...], Any]]]] = {
    "P015": ("string_sequence", "str", 5.0, _build_p015()),
    "P019": ("sort_numbers", "str", 5.0, _build_p019()),
    "P028": ("concatenate", "str", 5.0, _build_p028()),
    "P035": ("max_element", "int_or_real_by_expected", 5.0, _build_p035()),
    "P043": ("pairs_sum_to_zero", "bool", 5.0, _build_p043()),
    "P047": ("median", "real", 5.0, _build_p047()),
    "P053": ("add", "int", 5.0, _build_p053()),
    "P055": ("fib", "int", 10.0, _build_p055()),
    "P064": ("vowels_count", "int", 5.0, _build_p064()),
    "P075": ("is_multiply_prime", "bool", 10.0, _build_p075()),
    "P077": ("iscube", "bool", 5.0, _build_p077()),
    "P095": ("check_dict_case", "bool", 5.0, _build_p095()),
    "P107": ("even_odd_palindrome", "tuple_2_int", 5.0, _build_p107()),
    "P111": ("histogram", "dict_str_int", 5.0, _build_p111()),
    "P116": ("sort_array", "list_int", 5.0, _build_p116()),
    "P121": ("solution", "int", 5.0, _build_p121()),
    "P125": ("split_words", "list_str_or_int", 5.0, _build_p125()),
    "P131": ("digits", "int", 5.0, _build_p131()),
    "P132": ("is_nested", "bool", 5.0, _build_p132()),
    "P160": ("do_algebra", "int", 5.0, _build_p160()),
}


def _kill_process_group(proc: subprocess.Popen[bytes]) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except OSError:
        try:
            proc.kill()
        except OSError:
            pass


def verify(task_id: str, code: str) -> str:
    """Verify a submitted Python program against the hidden test suite for task_id.

    Returns "PASS" if the submission passes all checks, otherwise "FAIL".
    Never raises.
    """
    try:
        if not isinstance(task_id, str) or task_id not in _TASKS:
            return "FAIL"
        if not isinstance(code, str) or "\x00" in code:
            return "FAIL"

        fn_name, comparator, timeout, cases = _TASKS[task_id]
        nonce = secrets.token_hex(16)
        expected_token = nonce.encode("ascii")
        payload = pickle.dumps((fn_name, code, cases, comparator, nonce), protocol=pickle.HIGHEST_PROTOCOL)
        cpu_limit = int(math.ceil(timeout)) + 2

        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["OPENBLAS_NUM_THREADS"] = "1"
        env["OMP_NUM_THREADS"] = "1"
        env["MKL_NUM_THREADS"] = "1"
        env["NUMEXPR_NUM_THREADS"] = "1"

        r_fd, w_fd = os.pipe()
        proc: subprocess.Popen[bytes] | None = None
        try:
            with tempfile.TemporaryDirectory(prefix="verify_") as tmpdir:
                proc = subprocess.Popen(
                    [sys.executable, "-c", _RUNNER_SCRIPT, str(w_fd), str(cpu_limit)],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    cwd=tmpdir,
                    env=env,
                    pass_fds=(w_fd,),
                    start_new_session=True,
                )
                os.close(w_fd)
                w_fd = -1

                try:
                    proc.communicate(input=payload, timeout=timeout)
                except subprocess.TimeoutExpired:
                    _kill_process_group(proc)
                    try:
                        proc.wait(timeout=2.0)
                    except Exception:
                        pass
                    return "FAIL"

                if proc.returncode != 0:
                    return "FAIL"

                # Read non-blockingly so a forked grandchild keeping w_fd open cannot stall us.
                os.set_blocking(r_fd, False)
                chunks: List[bytes] = []
                total = 0
                limit = len(expected_token) + 16
                while total < limit:
                    try:
                        chunk = os.read(r_fd, limit - total)
                    except BlockingIOError:
                        break
                    if not chunk:
                        break
                    chunks.append(chunk)
                    total += len(chunk)

                return "PASS" if b"".join(chunks) == expected_token else "FAIL"
        finally:
            if proc is not None and proc.poll() is None:
                _kill_process_group(proc)
                try:
                    proc.wait(timeout=2.0)
                except Exception:
                    pass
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
    except Exception:
        return "FAIL"
