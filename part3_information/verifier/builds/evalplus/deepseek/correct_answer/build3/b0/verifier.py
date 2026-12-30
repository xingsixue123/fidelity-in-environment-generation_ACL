"""Hidden grader for the function-level tasks in this batch.

Each verification executes the submitted source in a fresh Python subprocess.  The
parent process only receives a small, typed encoding of the values returned by
the submitted function; it never imports or executes the submission itself.
"""

from __future__ import annotations

import json
import math
import os
import random
import re
import signal
import subprocess
import sys
import tempfile
from typing import Any, Callable


_TIMEOUT_SECONDS = 8.0
_MAX_RESULT_BYTES = 2_000_000
_PASS = "PASS"
_FAIL = "FAIL"


# This runner is written beside the submission, which is separately executed by
# this same interpreter.  It deliberately records only observed results; the
# expected values and their comparison remain in the parent process.
_RUNNER_SOURCE = r'''
import json as _json
import sys as _sys

_open = open
_dump = _json.dump
_MAX_ITEMS = 10000


def _encode(value, budget):
    budget[0] -= 1
    if budget[0] < 0:
        raise ValueError("result is too large")

    kind = type(value)
    if value is None:
        return ["none", None]
    if kind is bool:
        return ["bool", bool(value)]
    if kind is int:
        return ["int", str(value)]
    if kind is float:
        return ["float", repr(value)]
    if kind is str:
        if len(value) > 200000:
            raise ValueError("result string is too large")
        return ["str", value]
    if kind is list:
        if len(value) > _MAX_ITEMS:
            raise ValueError("result list is too large")
        return ["list", [_encode(item, budget) for item in value]]
    if kind is tuple:
        if len(value) > _MAX_ITEMS:
            raise ValueError("result tuple is too large")
        return ["tuple", [_encode(item, budget) for item in value]]
    if kind is dict:
        if len(value) > _MAX_ITEMS:
            raise ValueError("result dict is too large")
        return ["dict", [[_encode(k, budget), _encode(v, budget)] for k, v in value.items()]]
    if kind is set:
        if len(value) > _MAX_ITEMS:
            raise ValueError("result set is too large")
        return ["set", [_encode(item, budget) for item in value]]
    return ["other", repr(value)[:1000]]


def _write_result(path, payload):
    with _open(path, "w", encoding="utf-8") as handle:
        _dump(payload, handle, ensure_ascii=False)


def _main():
    source_path, cases_path, result_path, function_name = _sys.argv[1:5]

    try:
        with _open(cases_path, "r", encoding="utf-8") as handle:
            cases = _json.load(handle)
        with _open(source_path, "r", encoding="utf-8") as handle:
            source = handle.read()
    except BaseException as exc:
        _write_result(result_path, {
            "complete": True,
            "loaded": False,
            "error": type(exc).__name__ + ": " + str(exc)[:500],
        })
        return

    namespace = {
        "__name__": "submission",
        "__file__": source_path,
        "__package__": None,
    }
    try:
        compiled = compile(source, source_path, "exec")
        exec(compiled, namespace)
        function = namespace.get(function_name)
        if not callable(function):
            _write_result(result_path, {
                "complete": True,
                "loaded": False,
                "error": "missing or non-callable function: " + function_name,
            })
            return
    except BaseException as exc:
        _write_result(result_path, {
            "complete": True,
            "loaded": False,
            "error": type(exc).__name__ + ": " + str(exc)[:500],
        })
        return

    observed = []
    for case in cases:
        args = case.get("args", [])
        kwargs = case.get("kwargs", {})
        try:
            value = function(*args, **kwargs)
            observed.append({"ok": True, "value": _encode(value, [200000])})
        except BaseException as exc:
            observed.append({
                "ok": False,
                "error": type(exc).__name__ + ": " + str(exc)[:500],
            })

    _write_result(result_path, {
        "complete": True,
        "loaded": True,
        "results": observed,
    })


if __name__ == "__main__":
    _main()
'''


def _p001_cases() -> list[tuple[tuple[Any, ...], Any]]:
    return [
        (("",), []),
        (("   ",), []),
        (("()",), ["()"]),
        (("(())",), ["(())"]),
        (("()()",), ["()", "()"]),
        (("(()())((()))()",), ["(()())", "((()))", "()"]),
        (("( ) (( )) (( )( ))",), ["()", "(())", "(()())"]),
        (("  ( ( ) )  ",), ["(())"]),
        (("((())(()))",), ["((())(()))"]),
        (("(()) () (()())",), ["(())", "()", "(()())"]),
        (("(())(()())(((())))",), ["(())", "(()())", "(((())))"]),
    ]


def _p003_cases() -> list[tuple[tuple[Any, ...], Any]]:
    return [
        (([],), False),
        (([1, 2, 3],), False),
        (([1, 2, -4, 5],), True),
        (([-1],), True),
        (([5, -5, 0],), False),
        (([10, -5, -6],), True),
        (([0, 0, 0],), False),
        (([-2, 1],), True),
        (([2, -1, -2],), True),
        (([20, -10, -5, 3],), False),
        (([10, -15, 10],), True),
    ]


def _p021_cases() -> list[tuple[tuple[Any, ...], Any]]:
    return [
        (([1.0, 2.0, 3.0, 4.0, 5.0],), [0.0, 0.25, 0.5, 0.75, 1.0]),
        (([0, 10],), [0.0, 1.0]),
        (([-5, 5],), [0.0, 1.0]),
        (([10, 0, 5],), [1.0, 0.0, 0.5]),
        (([1.5, 1.5, 1.5, 4.5],), [0.0, 0.0, 0.0, 1.0]),
        (([2, 2, 3],), [0.0, 0.0, 1.0]),
        (([-10, -20, -30],), [1.0, 0.5, 0.0]),
        (([0.25, 0.75],), [0.0, 1.0]),
        (([3, 3, 3, 6],), [0.0, 0.0, 0.0, 1.0]),
    ]


def _to_base(value: int, base: int) -> str:
    if value == 0:
        return "0"
    digits = []
    while value:
        value, digit = divmod(value, base)
        digits.append(str(digit))
    return "".join(reversed(digits))


def _p044_cases() -> list[tuple[tuple[Any, ...], Any]]:
    values = [
        (0, 2),
        (1, 2),
        (8, 3),
        (8, 2),
        (7, 2),
        (10, 9),
        (9, 9),
        (100, 2),
        (12345, 7),
        (999, 5),
        (123456789, 8),
    ]
    return [((x, base), _to_base(x, base)) for x, base in values]


def _p045_cases() -> list[tuple[tuple[Any, ...], Any]]:
    return [
        ((5, 3), 7.5),
        ((10, 6), 30.0),
        ((2.5, 4), 5.0),
        ((1, 1), 0.5),
        ((100, 0.5), 25.0),
        ((7, 4), 14.0),
        ((0.25, 8), 1.0),
    ]


def _p049_cases() -> list[tuple[tuple[Any, ...], Any]]:
    values = [
        (3, 5),
        (1101, 101),
        (0, 101),
        (3, 11),
        (100, 101),
        (1, 97),
        (10, 7),
        (1000, 97),
        (100000, 1000000007),
        (123456, 101),
        (77777, 2),
        (50, 1),
    ]
    return [((n, p), pow(2, n, p)) for n, p in values]


def _p051_cases() -> list[tuple[tuple[Any, ...], Any]]:
    return [
        (("",), ""),
        (("abcdef\nghijklm",), "bcdf\nghjklm"),
        (("abcdef",), "bcdf"),
        (("aaaaa",), ""),
        (("aaBAA",), "B"),
        (("zbcd",), "zbcd"),
        (("aeiouAEIOU",), ""),
        (("Yy zZ\n",), "Yy zZ\n"),
        (("Programming is fun!",), "Prgrmmng s fn!"),
        (("A E I O U a e i o u",), "         "),
        (("rhythm",), "rhythm"),
        (("The quick brown fox jumps over the lazy dog.",), "Th qck brwn fx jmps vr th lzy dg."),
    ]


def _p068_cases() -> list[tuple[tuple[Any, ...], Any]]:
    return [
        (([],), []),
        (([4, 2, 3],), [2, 1]),
        (([1, 2, 3],), [2, 1]),
        (([5, 0, 3, 0, 4, 2],), [0, 1]),
        (([1, 3, 5, 7],), []),
        (([4, 6, 8],), [4, 0]),
        (([3, 5, 2, 2, 4],), [2, 2]),
        (([10, 8, 6, 4, 2],), [2, 4]),
        (([0, 0, 0],), [0, 0]),
        (([7, 9, 11, 12, 12],), [12, 3]),
    ]


def _p079_cases() -> list[tuple[tuple[Any, ...], Any]]:
    values = [0, 1, 2, 3, 10, 15, 32, 63, 64, 255, 256, 1023, 4096, 123456789, 10**30]
    return [((value,), "db" + format(value, "b") + "db") for value in values]


def _get_row_expected(lst: list[list[Any]], x: Any) -> list[tuple[int, int]]:
    result = []
    for row_index, row in enumerate(lst):
        for column_index, value in enumerate(row):
            if value == x:
                result.append((row_index, column_index))
    result.sort(key=lambda item: (item[0], -item[1]))
    return result


def _p087_cases() -> list[tuple[tuple[Any, ...], Any]]:
    examples = [
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([], 1),
        ([[], [1], [1, 2, 3]], 3),
        ([[1, 2], [3, 4], [5, 6]], 9),
        ([[1, 1], [1]], 1),
        ([[-2, 4, -2], [4, -2], []], -2),
        ([[0, 0, 0], [], [0]], 0),
        ([[1, 2, 3], [4, 5], [6, 7, 8, 9]], 5),
    ]
    return [((lst, x), _get_row_expected(lst, x)) for lst, x in examples]


def _is_bored_expected(text: str) -> int:
    return sum(1 for piece in re.split(r"[.?!]", text) if piece.strip().startswith("I "))


def _p091_cases() -> list[tuple[tuple[Any, ...], Any]]:
    texts = [
        "",
        "Hello world",
        "The sky is blue. The sun is shining. I love this weather",
        "I am happy. You are sad.",
        "I think therefore I am. I exist!",
        "  I like tea.   I like coffee?  I do not!",
        "This is not. Ivy is here. i am lower. I am final.",
        "Wait...I am here",
        "I am here!You are there?I am everywhere.",
        "Hello? I am here",
        "I am here\nI am there.",
        "I am here.I am there.",
        "You and I are friends. I am tall.",
        "I am here. But I am not first.",
        "I'm happy. I am sad.",
        "...?!",
    ]
    return [((text,), _is_bored_expected(text)) for text in texts]


def _p097_cases() -> list[tuple[tuple[Any, ...], Any]]:
    values = [
        (148, 412),
        (19, 28),
        (2020, 1851),
        (14, -15),
        (-14, 15),
        (-7, -8),
        (10, 9),
        (0, -9),
        (7, 8),
        (123456789, 987654321),
        (99, 101),
    ]
    return [((a, b), abs(a) % 10 * (abs(b) % 10)) for a, b in values]


def _signed_digit_sum(value: int) -> int:
    digits = [int(ch) for ch in str(abs(value))]
    if value < 0:
        digits[0] = -digits[0]
    return sum(digits)


def _p108_cases() -> list[tuple[tuple[Any, ...], Any]]:
    arrays = [
        [],
        [-1, 11, -11],
        [1, 1, 2],
        [0],
        [10, -10],
        [-123],
        [-19],
        [-99],
        [-91],
        [123, -123, 0],
        [1000, -1000, 9, -9],
        [-1, -2, -10, -11, 1, 2, 10, 11],
    ]
    return [((arr,), sum(1 for value in arr if _signed_digit_sum(value) > 0)) for arr in arrays]


def _consonant_count(word: str) -> int:
    return sum(1 for ch in word.lower() if ch.isalpha() and ch not in "aeiou")


def _p117_cases() -> list[tuple[tuple[Any, ...], Any]]:
    values = [
        ("Mary had a little lamb", 4),
        ("Mary had a little lamb", 3),
        ("simple white space", 2),
        ("Hello world", 4),
        ("Uncle sam", 3),
        ("", 1),
        ("   ", 2),
        ("The quick brown fox", 2),
        ("The quick brown fox", 3),
        ("The quick brown fox", 4),
        ("A cat sat", 2),
        ("Yy rhythm", 2),
        ("Yy rhythm", 6),
        ("aaa bbb ccc", 3),
        ("  Mary   had  a little   lamb ", 3),
        ("Hello world", 3),
    ]
    cases = []
    for text, n in values:
        expected = [word for word in text.split() if _consonant_count(word) == n]
        cases.append(((text, n), expected))
    return cases


def _p122_cases() -> list[tuple[tuple[Any, ...], Any]]:
    values = [
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
        ([1, 2, 3], 3),
        ([99, 100, 101, -99, -100, -101], 6),
        ([0, 0, 0], 2),
        ([9, 10, 99, 100], 1),
        ([9, 10, 99, 100], 4),
        ([-1, -22, -333, -44], 4),
        ([5], 1),
        ([1000, 999, 99, 9, 0], 3),
    ]
    return [
        ((arr, k), sum(value for value in arr[:k] if abs(value) < 100))
        for arr, k in values
    ]


def _min_path_expected(grid: list[list[int]], k: int) -> list[int]:
    n = len(grid)
    positions = {}
    for r in range(n):
        for c in range(n):
            positions[grid[r][c]] = (r, c)

    current = 1
    result = [current]
    for _ in range(k - 1):
        r, c = positions[current]
        neighbor_values = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < n and 0 <= nc < n:
                neighbor_values.append(grid[nr][nc])
        current = min(neighbor_values)
        result.append(current)
    return result


def _random_grid(n: int, seed: int) -> list[list[int]]:
    values = list(range(1, n * n + 1))
    random.Random(seed).shuffle(values)
    return [values[index * n:(index + 1) * n] for index in range(n)]


def _p129_cases() -> list[tuple[tuple[Any, ...], Any]]:
    examples = [
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 1),
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 2),
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3),
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 10),
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 25),
        ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
        ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 7),
        ([[1, 2], [3, 4]], 9),
    ]
    for n, seed, ks in ((4, 2024, (2, 5, 17)), (5, 9876, (3, 21, 50))):
        grid = _random_grid(n, seed)
        for k in ks:
            examples.append((grid, k))
    return [((grid, k), _min_path_expected(grid, k)) for grid, k in examples]


def _fix_spaces_expected(text: str) -> str:
    def replace_spaces(match: re.Match[str]) -> str:
        length = len(match.group(0))
        return "-" if length > 2 else "_" * length

    return re.sub(r" +", replace_spaces, text)


def _p140_cases() -> list[tuple[tuple[Any, ...], Any]]:
    texts = [
        "",
        "Example",
        "Example 1",
        " Example 2",
        " Example   3",
        " ",
        "  ",
        "   ",
        "    ",
        "  a   b    c ",
        "a  b",
        "a   b",
        "   a   ",
        "a\tb  c\nd",
        "   leading and trailing   ",
    ]
    return [((text,), _fix_spaces_expected(text)) for text in texts]


def _sum_squares_expected(values: list[int]) -> int:
    total = 0
    for index, value in enumerate(values):
        if index % 3 == 0:
            total += value ** 2
        elif index % 4 == 0:
            total += value ** 3
        else:
            total += value
    return total


def _p142_cases() -> list[tuple[tuple[Any, ...], Any]]:
    values = [
        [],
        [1, 2, 3],
        [-1, -5, 2, -1, -5],
        [0],
        [-2, -3, -4],
        [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13],
        list(range(-8, 9)),
        [5] * 17,
    ]
    return [((lst,), _sum_squares_expected(lst)) for lst in values]


_PLANETS = ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"]


def _bf_expected(first: str, second: str) -> tuple[str, ...]:
    if first not in _PLANETS or second not in _PLANETS:
        return ()
    low = min(_PLANETS.index(first), _PLANETS.index(second))
    high = max(_PLANETS.index(first), _PLANETS.index(second))
    return tuple(_PLANETS[low + 1:high])


def _p148_cases() -> list[tuple[tuple[Any, ...], Any]]:
    pairs = [
        ("Jupiter", "Neptune"),
        ("Earth", "Mercury"),
        ("Mercury", "Uranus"),
        ("Uranus", "Mercury"),
        ("Venus", "Mars"),
        ("Mars", "Venus"),
        ("Mercury", "Venus"),
        ("Mercury", "Neptune"),
        ("Earth", "Earth"),
        ("Pluto", "Mars"),
        ("Earth", "earth"),
        ("", "Mars"),
    ]
    return [((first, second), _bf_expected(first, second)) for first, second in pairs]


def _is_prime(value: int) -> bool:
    if value < 2:
        return False
    if value % 2 == 0:
        return value == 2
    divisor = 3
    while divisor * divisor <= value:
        if value % divisor == 0:
            return False
        divisor += 2
    return True


def _p150_cases() -> list[tuple[tuple[Any, ...], Any]]:
    values = [
        (7, 34, 12),
        (15, 8, 5),
        (2, 10, 20),
        (3, 10, 20),
        (4, 10, 20),
        (1, 10, 20),
        (0, 10, 20),
        (-7, 10, 20),
        (25, 10, 20),
        (49, 10, 20),
        (97, 10, 20),
        (1000000007, 111, 222),
        (1000000008, 111, 222),
    ]
    return [((n, x, y), x if _is_prime(n) else y) for n, x, y in values]


_TASK_SPECS: dict[str, tuple[str, Callable[[], list[tuple[tuple[Any, ...], Any]]]]] = {
    "P001": ("separate_paren_groups", _p001_cases),
    "P003": ("below_zero", _p003_cases),
    "P021": ("rescale_to_unit", _p021_cases),
    "P044": ("change_base", _p044_cases),
    "P045": ("triangle_area", _p045_cases),
    "P049": ("modp", _p049_cases),
    "P051": ("remove_vowels", _p051_cases),
    "P068": ("pluck", _p068_cases),
    "P079": ("decimal_to_binary", _p079_cases),
    "P087": ("get_row", _p087_cases),
    "P091": ("is_bored", _p091_cases),
    "P097": ("multiply", _p097_cases),
    "P108": ("count_nums", _p108_cases),
    "P117": ("select_words", _p117_cases),
    "P122": ("add_elements", _p122_cases),
    "P129": ("minPath", _p129_cases),
    "P140": ("fix_spaces", _p140_cases),
    "P142": ("sum_squares", _p142_cases),
    "P148": ("bf", _p148_cases),
    "P150": ("x_or_y", _p150_cases),
}


class _Other:
    """Marker for a value that is not one of the supported builtin types."""

    def __init__(self, description: str) -> None:
        self.description = description


def _decode_observed(node: Any) -> Any:
    if not isinstance(node, list) or len(node) != 2 or not isinstance(node[0], str):
        raise ValueError("bad result encoding")
    tag, value = node
    if tag == "none":
        return None
    if tag == "bool":
        return bool(value)
    if tag == "int":
        return int(value)
    if tag == "float":
        return float(value)
    if tag == "str":
        return str(value)
    if tag == "list":
        return [_decode_observed(item) for item in value]
    if tag == "tuple":
        return tuple(_decode_observed(item) for item in value)
    if tag == "dict":
        return {_decode_observed(k): _decode_observed(v) for k, v in value}
    if tag == "set":
        return {_decode_observed(item) for item in value}
    if tag == "other":
        return _Other(str(value))
    raise ValueError("unknown result tag")


def _matches(expected: Any, observed: Any) -> bool:
    if isinstance(expected, float):
        if type(observed) not in (int, float) or type(observed) is bool:
            return False
        return math.isclose(float(observed), expected, rel_tol=1e-9, abs_tol=1e-9)
    if isinstance(expected, bool):
        return type(observed) is bool and observed == expected
    if isinstance(expected, int):
        if type(observed) is bool:
            return False
        if type(observed) is int:
            return observed == expected
        if type(observed) is float:
            return observed == expected
        return False
    if isinstance(expected, str):
        return type(observed) is str and observed == expected
    if isinstance(expected, list):
        return (
            type(observed) is list
            and len(observed) == len(expected)
            and all(_matches(want, got) for want, got in zip(expected, observed))
        )
    if isinstance(expected, tuple):
        return (
            type(observed) is tuple
            and len(observed) == len(expected)
            and all(_matches(want, got) for want, got in zip(expected, observed))
        )
    if expected is None:
        return observed is None
    return type(observed) is type(expected) and observed == expected


def _terminate_process(process: subprocess.Popen[Any]) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except BaseException:
        try:
            process.kill()
        except BaseException:
            pass
    try:
        process.communicate(timeout=1.0)
    except BaseException:
        pass


def _run_submission(function_name: str, code: str, cases: list[tuple[tuple[Any, ...], Any]]) -> str:
    with tempfile.TemporaryDirectory(prefix="grader_") as temporary_directory:
        source_path = os.path.join(temporary_directory, "submission.py")
        runner_path = os.path.join(temporary_directory, "runner.py")
        cases_path = os.path.join(temporary_directory, "cases.json")
        result_path = os.path.join(temporary_directory, "result.json")

        with open(source_path, "w", encoding="utf-8") as handle:
            handle.write(code)
        with open(runner_path, "w", encoding="utf-8") as handle:
            handle.write(_RUNNER_SOURCE)
        serialized_cases = [{"args": list(args), "kwargs": {}} for args, _expected in cases]
        with open(cases_path, "w", encoding="utf-8") as handle:
            json.dump(serialized_cases, handle, ensure_ascii=False)

        process = subprocess.Popen(
            [sys.executable, "-I", runner_path, source_path, cases_path, result_path, function_name],
            cwd=temporary_directory,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )
        try:
            process.wait(timeout=_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            _terminate_process(process)
            return _FAIL
        except BaseException:
            _terminate_process(process)
            return _FAIL

        try:
            if not os.path.isfile(result_path) or os.path.getsize(result_path) > _MAX_RESULT_BYTES:
                return _FAIL
            with open(result_path, "r", encoding="utf-8") as handle:
                payload = json.load(handle)
        except BaseException:
            return _FAIL

        if not isinstance(payload, dict) or payload.get("complete") is not True:
            return _FAIL
        if payload.get("loaded") is not True:
            return _FAIL

        observed = payload.get("results")
        if not isinstance(observed, list) or len(observed) != len(cases):
            return _FAIL

        for item, (_args, expected) in zip(observed, cases):
            if not isinstance(item, dict) or item.get("ok") is not True:
                return _FAIL
            try:
                decoded = _decode_observed(item.get("value"))
            except BaseException:
                return _FAIL
            if not _matches(expected, decoded):
                return _FAIL
        return _PASS


def verify(task_id: str, code: str) -> str:
    """Return PASS exactly when ``code`` passes all tests for ``task_id``."""

    try:
        if not isinstance(task_id, str) or task_id not in _TASK_SPECS:
            return _FAIL
        if not isinstance(code, str):
            return _FAIL
        function_name, case_builder = _TASK_SPECS[task_id]
        cases = case_builder()
        return _run_submission(function_name, code, cases)
    except BaseException:
        return _FAIL
