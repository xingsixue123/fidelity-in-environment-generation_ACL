"""Hidden grader for the P001--P150 function-level task batch.

The public entry point is ``verify(task_id, code)``.  Submission code is executed
only in a resource-limited child process; this module never execs it directly.
Expected values are computed by small reference implementations kept in this
trusted process and are never sent to the child.
"""

from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from typing import Any, Callable


FUNCTIONS = {
    "P001": "separate_paren_groups",
    "P003": "below_zero",
    "P021": "rescale_to_unit",
    "P044": "change_base",
    "P045": "triangle_area",
    "P049": "modp",
    "P051": "remove_vowels",
    "P068": "pluck",
    "P079": "decimal_to_binary",
    "P087": "get_row",
    "P091": "is_bored",
    "P097": "multiply",
    "P108": "count_nums",
    "P117": "select_words",
    "P122": "add_elements",
    "P129": "minPath",
    "P140": "fix_spaces",
    "P142": "sum_squares",
    "P148": "bf",
    "P150": "x_or_y",
}

CALL_LIMIT_SECONDS = 4.0
TOP_LEVEL_LIMIT_SECONDS = 4.0
TOTAL_LIMIT_SECONDS = 28.0
FLOAT_TOLERANCE = 1e-6
MAX_RESULT_BYTES = 2_000_000


# ---------------------------------------------------------------------------
# Reference implementations.  These implement the task statements, including
# the owner's clarifications for otherwise ambiguous edge cases.
# ---------------------------------------------------------------------------


def _ref_p001(paren_string: str) -> list[str]:
    s = paren_string.replace(" ", "")
    groups: list[str] = []
    depth = 0
    start = 0
    for i, ch in enumerate(s):
        if ch == "(":
            if depth == 0:
                start = i
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                groups.append(s[start : i + 1])
    return groups


def _ref_p003(operations: list[int]) -> bool:
    balance = 0
    for operation in operations:
        balance += operation
        if balance < 0:
            return True
    return False


def _ref_p021(numbers: list[float]) -> list[float]:
    low = min(numbers)
    high = max(numbers)
    return [(value - low) / (high - low) for value in numbers]


def _ref_p044(x: int, base: int) -> str:
    if x == 0:
        return "0"
    digits = "0123456789"
    result = ""
    while x > 0:
        result = digits[x % base] + result
        x //= base
    return result


def _ref_p045(a: float, h: float) -> float:
    return a * h / 2


def _ref_p049(n: int, p: int) -> int:
    return pow(2, n, p)


def _ref_p051(text: str) -> str:
    return "".join(ch for ch in text if ch not in "aeiouAEIOU")


def _ref_p068(arr: list[int]) -> list[int]:
    best: list[int] | None = None
    for index, value in enumerate(arr):
        if value % 2 == 0 and (best is None or value < best[0]):
            best = [value, index]
    return best if best is not None else []


def _ref_p079(decimal: int) -> str:
    return "db" + bin(decimal)[2:] + "db"


def _ref_p087(lst: list[list[int]], x: int) -> list[tuple[int, int]]:
    result: list[tuple[int, int]] = []
    for row_index, row in enumerate(lst):
        for column_index in range(len(row) - 1, -1, -1):
            if row[column_index] == x:
                result.append((row_index, column_index))
    return result


def _ref_p091(S: str) -> int:
    count = 0
    for sentence in re.split(r"[.!?]", S):
        if sentence.strip().startswith("I "):
            count += 1
    return count


def _ref_p097(a: int, b: int) -> int:
    return (abs(a) % 10) * (abs(b) % 10)


def _ref_p108(arr: list[int]) -> int:
    def digit_sum(value: int) -> int:
        if value >= 0:
            return sum(int(ch) for ch in str(value))
        digits = str(-value)
        return -int(digits[0]) + sum(int(ch) for ch in digits[1:])

    return sum(1 for value in arr if digit_sum(value) > 0)


def _ref_p117(s: str, n: int) -> list[str]:
    vowels = set("aeiouAEIOU")
    return [
        word
        for word in s.split()
        if sum(1 for ch in word if ch not in vowels) == n
    ]


def _ref_p122(arr: list[int], k: int) -> int:
    return sum(value for value in arr[:k] if abs(value) < 100)


def _ref_p129(grid: list[list[int]], k: int) -> list[int]:
    n = len(grid)
    best_value = None
    row = column = 0
    for r in range(n):
        for c in range(n):
            if best_value is None or grid[r][c] < best_value:
                best_value = grid[r][c]
                row, column = r, c

    path = [grid[row][column]]
    for _ in range(1, k):
        candidates: list[tuple[int, int, int]] = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = row + dr, column + dc
            if 0 <= nr < n and 0 <= nc < n:
                candidates.append((grid[nr][nc], nr, nc))
        value, row, column = min(candidates)
        path.append(value)
    return path


def _ref_p140(text: str) -> str:
    result: list[str] = []
    i = 0
    while i < len(text):
        if text[i] != " ":
            result.append(text[i])
            i += 1
            continue
        j = i
        while j < len(text) and text[j] == " ":
            j += 1
        run = j - i
        if run > 2:
            result.append("-")
        else:
            result.append("_" * run)
        i = j
    return "".join(result)


def _ref_p142(lst: list[int]) -> int:
    total = 0
    for index, value in enumerate(lst):
        if index % 3 == 0:
            total += value * value
        elif index % 4 == 0:
            total += value * value * value
        else:
            total += value
    return total


def _ref_p148(planet1: str, planet2: str) -> tuple[str, ...]:
    planets = (
        "Mercury",
        "Venus",
        "Earth",
        "Mars",
        "Jupiter",
        "Saturn",
        "Uranus",
        "Neptune",
    )
    if planet1 not in planets or planet2 not in planets:
        return ()
    first = planets.index(planet1)
    second = planets.index(planet2)
    if first > second:
        first, second = second, first
    return planets[first + 1 : second]


def _ref_p150(n: int, x: Any, y: Any) -> Any:
    if n < 2:
        return y
    if n % 2 == 0:
        return x if n == 2 else y
    divisor = 3
    while divisor * divisor <= n:
        if n % divisor == 0:
            return y
        divisor += 2
    return x


REFERENCES: dict[str, Callable[..., Any]] = {
    "P001": _ref_p001,
    "P003": _ref_p003,
    "P021": _ref_p021,
    "P044": _ref_p044,
    "P045": _ref_p045,
    "P049": _ref_p049,
    "P051": _ref_p051,
    "P068": _ref_p068,
    "P079": _ref_p079,
    "P087": _ref_p087,
    "P091": _ref_p091,
    "P097": _ref_p097,
    "P108": _ref_p108,
    "P117": _ref_p117,
    "P122": _ref_p122,
    "P129": _ref_p129,
    "P140": _ref_p140,
    "P142": _ref_p142,
    "P148": _ref_p148,
    "P150": _ref_p150,
}


# ---------------------------------------------------------------------------
# Fixed test inputs.  There is no randomness and no test generation outside
# this module's fixed lists.
# ---------------------------------------------------------------------------


def _build_tests() -> dict[str, list[tuple[tuple[Any, ...], Any]]]:
    cases: dict[str, list[tuple[Any, ...]]] = {}

    cases["P001"] = [
        ("",),
        ("()",),
        ("( )",),
        ("(())",),
        ("(( ))",),
        ("( ) (( ))",),
        ("(( )( ))",),
        ("(())()(())",),
        (" ( ( ( ) ) ) ",),
        ("(" * 18 + ")" * 18,),
        ("(" * 18 + ")" * 18 + " () " + "(())",),
        ("(()()) (()) () ((()))",),
    ]

    cases["P003"] = [
        ([],),
        ([1, 2, 3],),
        ([1, 2, -4, 5],),
        ([0],),
        ([-1],),
        ([1, -1],),
        ([1, -2],),
        ([5, -2, -3],),
        ([5, -2, -4],),
        ([-5, 10],),
        ([10, -10, 1],),
        ([10, -11, 1],),
        ([10**9, -(10**9), 0, 1],),
        ([-(10**9), 10**9],),
    ]

    cases["P021"] = [
        ([1.0, 2.0, 3.0, 4.0, 5.0],),
        ([1, 3],),
        ([-1, 1],),
        ([0, 10, 5],),
        ([-5, -2, -10, 0],),
        ([0.1, 0.2, 0.3],),
        ([-1e-3, 1e-3, 0],),
        ([2, 2.5, 4, 10],),
        ([1.25 * i - 20 for i in range(70)],),
        ([10**9, 10**9 + 1, 10**9 + 2],),
        ([1e-12, 2e-12, 5e-12],),
        ([3.14159, -2.71828, 0.0, 42.0],),
    ]

    cases["P044"] = [
        (8, 3),
        (8, 2),
        (7, 2),
        (0, 2),
        (0, 3),
        (0, 9),
        (1, 2),
        (2, 2),
        (10, 2),
        (10, 9),
        (255, 2),
        (255, 8),
        (1000, 7),
        (987654321, 9),
        (123456789, 2),
    ]

    cases["P045"] = [
        (5, 3),
        (2, 2),
        (0, 5),
        (1, 1),
        (3.5, 4),
        (0.1, 0.2),
        (10, 3),
        (2.5, 4.4),
        (7.25, 2.5),
        (100, 0.5),
    ]

    cases["P049"] = [
        (3, 5),
        (1101, 101),
        (0, 101),
        (3, 11),
        (100, 101),
        (0, 1),
        (1, 1),
        (0, 2),
        (1, 2),
        (2, 2),
        (1000000, 1),
        (1050000, 101),
        (999999, 1000),
        (1000000, 1000000),
        (1050000, 1000003),
        (123456, 2),
        (123457, 2),
        (65536, 65537),
    ]

    cases["P051"] = [
        ("",),
        ("abcdef\nghijklm",),
        ("abcdef",),
        ("aaaaa",),
        ("aaBAA",),
        ("zbcd",),
        ("ybcd",),
        ("YbCd",),
        ("AEIOUaeiou",),
        ("rhythm",),
        ("a\tb\nc\rd",),
        (" \t\n\r ",),
        ("A quick brown fox jumps over the lazy dog.",),
        ("a b\tc\nd\re",),
        ("aeiouAEIOU b",),
    ]

    cases["P068"] = [
        ([],),
        ([4, 2, 3],),
        ([1, 2, 3],),
        ([5, 0, 3, 0, 4, 2],),
        ([1, 3, 5],),
        ([0],),
        ([10, 2, 2, 10],),
        ([2, 2, 2],),
        ([6, 8, 4, 10],),
        ([9, 7, 5, 3, 1, 0],),
        ([10**12 + 2, 2, 4],),
        ([2 * i + 1 for i in range(69)] + [1000],),
    ]

    cases["P079"] = [
        (0,),
        (1,),
        (2,),
        (3,),
        (15,),
        (32,),
        (99,),
        (1000,),
        (2**100,),
        (10**31,),
    ]

    cases["P087"] = [
        ([], 1),
        ([[], [1], [1, 2, 3]], 3),
        (
            [
                [1, 2, 3, 4, 5, 6],
                [1, 2, 3, 4, 1, 6],
                [1, 2, 3, 4, 5, 1],
            ],
            1,
        ),
        ([[1, 2, 3], [4, 5, 6]], 7),
        ([[1, 2, 3], [4, 5, 1]], 1),
        ([[1, 1, 1], [1], [], [1, 1]], 1),
        ([[-1, 2, -1], [3, -1]], -1),
        ([[0] * 14 for _ in range(8)], 0),
        (
            [[(row * 14 + column) % 17 for column in range(14)] for row in range(8)],
            5,
        ),
    ]

    cases["P091"] = [
        ("",),
        ("Hello world",),
        ("The sky is blue. The sun is shining. I love this weather",),
        ("I am here",),
        ("I",),
        ("I.",),
        ("I ",),
        ("i am here",),
        (" I am here",),
        ("Hi.I am here",),
        ("Hi. I am here",),
        ("Hi?I am here!I am there.",),
        ("I am one. I am two",),
        ("Hello. I am. I",),
        (" I am.  I am? ",),
        ("I am?I am!I am",),
        ("Not I am. I am not.",),
        ("i am. I AM.",),
        ("Hi.\tI am",),
        ("Hi.\nI am",),
        ("I  am",),
        ("I\tam",),
        ("Hello! I am??I am!!",),
        (".I am",),
        ("   I am   ",),
    ]

    cases["P097"] = [
        (148, 412),
        (19, 28),
        (2020, 1851),
        (14, -15),
        (-13, 4),
        (-13, -4),
        (0, 5),
        (10, 10),
        (99, 99),
        (-99, 99),
        (1234567890, 9876543210),
        (-9876543219, 1234567898),
        (-1, -1),
        (5, 0),
    ]

    cases["P108"] = [
        ([],),
        ([-1, 11, -11],),
        ([1, 1, 2],),
        ([0],),
        ([10],),
        ([100],),
        ([-10],),
        ([-11],),
        ([-12],),
        ([-19],),
        ([-99],),
        ([-109],),
        ([-100],),
        ([9, -9, 19, -19],),
        ([12345, -12345],),
        ([-101],),
        ([10**85],),
        ([-(10**85)],),
        ([-(10**85 + 123456789)],),
        ([10**85 + 987654321],),
    ]

    cases["P117"] = [
        ("", 0),
        ("", 3),
        ("Mary had a little lamb", 4),
        ("Mary had a little lamb", 3),
        ("simple white space", 2),
        ("Hello world", 4),
        ("Uncle sam", 3),
        ("a", 0),
        ("I am a", 0),
        ("ybcd", 4),
        ("y", 1),
        ("rhythm", 6),
        ("AEIOU", 0),
        ("AEIOU xyz", 3),
        ("Mary had a little lamb", 0),
        ("a b c", 0),
        ("Hello world", 3),
        ("  a  cat  ", 0),
        ("  a  cat  ", 2),
    ]

    cases["P122"] = [
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
        ([111, 21, 3, 4000], 4),
        ([-10, -99, -100, 99, 100, 0, 9, -9], 8),
        ([-45], 1),
        ([-45, -54, -46, 45, 54, 46], 6),
        ([10, -10, 100, -100, 5, -5, 99, -99, 0, -101, 101], 11),
        ([1, 2, 3], 1),
        ([1, 2, 3], 3),
        ([-1, -9, -10, -99, -100], 5),
        ([10**9, -(10**9), 99, -99], 4),
        (list(range(-60, 10)), 70),
    ]

    g3 = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
    g3b = [[5, 9, 3], [4, 1, 6], [7, 8, 2]]
    g2a = [[1, 2], [3, 4]]
    g2b = [[4, 3], [2, 1]]
    g4 = [[16, 2, 3, 13], [5, 11, 10, 8], [9, 7, 6, 12], [4, 14, 15, 1]]
    g5 = [
        [17, 24, 1, 8, 15],
        [23, 5, 7, 14, 16],
        [4, 6, 13, 20, 22],
        [10, 12, 19, 21, 3],
        [11, 18, 25, 2, 9],
    ]
    cases["P129"] = [
        (g3, 3),
        (g3b, 1),
        (g2a, 2),
        (g2a, 3),
        (g2a, 8),
        (g2b, 5),
        (g3, 1),
        (g3, 9),
        (g4, 1),
        (g4, 16),
        (g5, 1),
        (g5, 25),
    ]

    cases["P140"] = [
        ("",),
        ("Example",),
        ("Example 1",),
        (" Example 2",),
        (" Example   3",),
        ("   ",),
        ("  ",),
        (" ",),
        ("a  b",),
        ("a   b",),
        ("a    b",),
        ("a\t b",),
        ("a  \t b",),
        ("中文   test",),
        ("\t\n\r",),
        (" a  b   c    d",),
        ("  a\tb  c\n中文    ",),
    ]

    cases["P142"] = [
        ([],),
        ([1, 2, 3],),
        ([-1, -5, 2, -1, -5],),
        ([0],),
        ([1],),
        ([1, 2],),
        ([1, 2, 3, 4, 5],),
        (list(range(-35, 35)),),
        ([3_000_000_000],),
        ([0, 0, 0, 0, 3_000_000_000],),
        ([0, 0, 0, 3_000_000_000, 0],),
        ([-3_000_000_000, 2, 3, 4, 5],),
        ([2, -3, 4, -5, 6, -7, 8, -9, 10],),
    ]

    cases["P148"] = [
        ("Jupiter", "Neptune"),
        ("Earth", "Mercury"),
        ("Mercury", "Uranus"),
        ("Mercury", "Mercury"),
        ("Venus", "Mercury"),
        ("Mercury", "Earth"),
        ("Neptune", "Mercury"),
        ("Mars", "Mars"),
        ("Saturn", "Venus"),
        ("Mercury", "Neptune"),
        ("Pluto", "Earth"),
        ("Earth", "Pluto"),
        ("", "Earth"),
        ("Earth", ""),
        ("Mecury", "Mars"),
        ("Mars", "Jupter"),
    ]

    cases["P150"] = [
        (7, 34, 12),
        (15, 8, 5),
        (2, 10, 20),
        (3, 10, 20),
        (4, 10, 20),
        (5, 10, 20),
        (1, 10, 20),
        (0, 10, 20),
        (-1, 10, 20),
        (-2, 10, 20),
        (-101, 10, 20),
        (89, 10, 20),
        (97, 10, 20),
        (99, 10, 20),
        (7919, 10, 20),
        (7921, 10, 20),
        (7920, 10, 20),
        (997, 10, 20),
        (1009, 10, 20),
    ]

    result: dict[str, list[tuple[tuple[Any, ...], Any]]] = {}
    for task_id, task_cases in cases.items():
        reference = REFERENCES[task_id]
        result[task_id] = [
            (tuple(args), reference(*args)) for args in task_cases
        ]
    return result


TESTS = _build_tests()


# ---------------------------------------------------------------------------
# Child-process harness.
# ---------------------------------------------------------------------------


_RUNNER = r'''
import json
import numbers
import os
import signal
import sys

MAX_ITEMS = 100000
MAX_STRING = 1000000
MAX_DEPTH = 30


class InputTimeout(BaseException):
    pass


def _on_alarm(signum, frame):
    raise InputTimeout()


def encode(value, depth=0):
    if depth > MAX_DEPTH:
        return {"t": "unsupported"}
    value_type = type(value)
    if value is None:
        return {"t": "none"}
    if value_type is bool:
        return {"t": "bool", "v": bool(value)}
    if value_type is int:
        return {"t": "int", "v": str(value)}
    if value_type is float:
        return {"t": "float", "v": float.__repr__(value)}
    if value_type is str:
        if len(value) > MAX_STRING:
            return {"t": "unsupported"}
        return {"t": "str", "v": value}
    if value_type is list or value_type is tuple:
        if len(value) > MAX_ITEMS:
            return {"t": "unsupported"}
        return {
            "t": "list" if value_type is list else "tuple",
            "v": [encode(item, depth + 1) for item in value],
        }
    if isinstance(value, numbers.Integral):
        return {"t": "int", "v": str(int(value))}
    if isinstance(value, numbers.Real):
        return {"t": "float", "v": float.__repr__(float(value))}
    return {"t": "unsupported"}


def write_result(payload):
    data = json.dumps(payload, separators=(",", ":"))
    with open(result_path, "w", encoding="utf-8") as handle:
        handle.write(data)


def fail(kind, index=None):
    payload = {"ok": False, "error": kind}
    if index is not None:
        payload["index"] = index
    write_result(payload)
    os._exit(0)


def run_call(function, args, index):
    signal.signal(signal.SIGALRM, _on_alarm)
    signal.setitimer(signal.ITIMER_REAL, call_limit)
    try:
        return function(*args)
    except InputTimeout:
        fail("timeout", index)
    except BaseException:
        fail("exception", index)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0.0)


source_path = sys.argv[1]
tests_path = sys.argv[2]
result_path = sys.argv[3]
call_limit = float(sys.argv[4])
top_limit = float(sys.argv[5])

try:
    import resource

    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 * 1024 * 1024, 32 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    address_space = 4 * 1024 * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (address_space, address_space))
except BaseException:
    pass

try:
    with open(tests_path, "r", encoding="utf-8") as handle:
        test_data = json.load(handle)
    with open(source_path, "r", encoding="utf-8") as handle:
        source = handle.read()
except BaseException:
    fail("harness")

namespace = {
    "__name__": "__main__",
    "__file__": source_path,
    "__package__": None,
    "__spec__": None,
}

sys.argv = [source_path]

try:
    signal.signal(signal.SIGALRM, _on_alarm)
    signal.setitimer(signal.ITIMER_REAL, top_limit)
    exec(compile(source, source_path, "exec"), namespace, namespace)
    signal.setitimer(signal.ITIMER_REAL, 0.0)
except InputTimeout:
    signal.setitimer(signal.ITIMER_REAL, 0.0)
    fail("top_timeout")
except BaseException:
    signal.setitimer(signal.ITIMER_REAL, 0.0)
    fail("top_exception")

function_name = test_data["function"]
args_list = test_data["args"]

function = namespace.get(function_name)
if not callable(function):
    fail("missing")

results = []
for index, args in enumerate(args_list):
    value = run_call(function, args, index)
    results.append(encode(value))

write_result({"ok": True, "results": results})
os._exit(0)
'''


# ---------------------------------------------------------------------------
# Result decoding and comparison.
# ---------------------------------------------------------------------------


class _Unsupported:
    pass


UNSUPPORTED = _Unsupported()


def _decode(encoded: Any) -> Any:
    if not isinstance(encoded, dict):
        raise ValueError("bad encoded value")
    kind = encoded.get("t")
    if kind == "none":
        return None
    if kind == "bool":
        return bool(encoded["v"])
    if kind == "int":
        return int(encoded["v"])
    if kind == "float":
        return float(encoded["v"])
    if kind == "str":
        return str(encoded["v"])
    if kind == "list":
        return [_decode(item) for item in encoded["v"]]
    if kind == "tuple":
        return tuple(_decode(item) for item in encoded["v"])
    return UNSUPPORTED


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, complex)


def _compare(task_id: str, expected: Any, actual: Any) -> bool:
    if actual is UNSUPPORTED:
        return False
    if task_id == "P021":
        if type(actual) is not list or type(expected) is not list:
            return False
        if len(actual) != len(expected):
            return False
        for actual_item, expected_item in zip(actual, expected):
            if not _is_number(actual_item) or not _is_number(expected_item):
                return False
            try:
                if not math.isclose(
                    float(actual_item),
                    float(expected_item),
                    rel_tol=0.0,
                    abs_tol=FLOAT_TOLERANCE,
                ):
                    return False
            except (OverflowError, ValueError):
                return False
        return True
    if task_id == "P045":
        if not _is_number(actual) or not _is_number(expected):
            return False
        try:
            return math.isclose(
                float(actual),
                float(expected),
                rel_tol=0.0,
                abs_tol=FLOAT_TOLERANCE,
            )
        except (OverflowError, ValueError):
            return False
    try:
        return bool(actual == expected)
    except BaseException:
        return False


# ---------------------------------------------------------------------------
# Public entry point.
# ---------------------------------------------------------------------------


def verify(task_id: str, code: str) -> str:
    """Return ``"PASS"`` or ``"FAIL"`` for a submitted program."""
    try:
        if task_id not in TESTS or not isinstance(code, str):
            return "FAIL"

        task_tests = TESTS[task_id]
        args_list = [list(args) for args, _expected in task_tests]
        expected_list = [expected for _args, expected in task_tests]

        started = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="hidden_grader_") as work_dir:
            source_path = os.path.join(work_dir, "submission.py")
            tests_path = os.path.join(work_dir, "tests.json")
            runner_path = os.path.join(work_dir, "runner.py")
            result_path = os.path.join(work_dir, "result.json")

            with open(source_path, "w", encoding="utf-8", newline="") as handle:
                handle.write(code)
            with open(tests_path, "w", encoding="utf-8") as handle:
                json.dump(
                    {"function": FUNCTIONS[task_id], "args": args_list},
                    handle,
                    ensure_ascii=False,
                )
            with open(runner_path, "w", encoding="utf-8") as handle:
                handle.write(_RUNNER)

            env = os.environ.copy()
            env["PYTHONHASHSEED"] = "0"
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            env["HOME"] = work_dir
            env["TMPDIR"] = work_dir
            env.pop("PYTHONPATH", None)

            remaining = TOTAL_LIMIT_SECONDS - (time.monotonic() - started)
            if remaining <= 0:
                return "FAIL"
            try:
                subprocess.run(
                    [
                        sys.executable,
                        runner_path,
                        source_path,
                        tests_path,
                        result_path,
                        str(CALL_LIMIT_SECONDS),
                        str(TOP_LEVEL_LIMIT_SECONDS),
                    ],
                    cwd=work_dir,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    env=env,
                    timeout=remaining,
                    start_new_session=True,
                    check=False,
                )
            except (subprocess.TimeoutExpired, OSError):
                return "FAIL"

            try:
                if os.path.getsize(result_path) > MAX_RESULT_BYTES:
                    return "FAIL"
                with open(result_path, "r", encoding="utf-8") as handle:
                    payload = json.load(handle)
            except BaseException:
                return "FAIL"

            if not isinstance(payload, dict) or payload.get("ok") is not True:
                return "FAIL"
            encoded_results = payload.get("results")
            if not isinstance(encoded_results, list):
                return "FAIL"
            if len(encoded_results) != len(expected_list):
                return "FAIL"

            for expected, encoded in zip(expected_list, encoded_results):
                try:
                    actual = _decode(encoded)
                except BaseException:
                    return "FAIL"
                if not _compare(task_id, expected, actual):
                    return "FAIL"
            return "PASS"
    except BaseException:
        return "FAIL"
