"""Hidden grader for the function-level tasks in this batch.

Each call to :func:`verify` executes the submitted source in a fresh Python
subprocess, calls the requested function on a fixed battery of inputs, and
compares the returned values with trusted reference values.  Submitted code is
never executed in this process.
"""

from __future__ import annotations

import json
import math
import os
import re
import signal
import subprocess
import sys
import tempfile
from typing import Any, Dict, Iterable, List, Sequence, Tuple


_TASK_FUNCTIONS = {
    "P015": "string_sequence",
    "P019": "sort_numbers",
    "P028": "concatenate",
    "P035": "max_element",
    "P043": "pairs_sum_to_zero",
    "P047": "median",
    "P053": "add",
    "P055": "fib",
    "P064": "vowels_count",
    "P075": "is_multiply_prime",
    "P077": "iscube",
    "P095": "check_dict_case",
    "P107": "even_odd_palindrome",
    "P111": "histogram",
    "P116": "sort_array",
    "P121": "solution",
    "P125": "split_words",
    "P131": "digits",
    "P132": "is_nested",
    "P160": "do_algebra",
}

_TIMEOUT_SECONDS = 5.0
_MAX_CODE_BYTES = 2_000_000
_MAX_RESULT_BYTES = 2_000_000
_MAX_NORMALIZED_NODES = 200_000
_MAX_NESTING = 100


def _join_numbers(n: int) -> str:
    return " ".join(str(i) for i in range(n + 1))


_NUMBER_WORDS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
}


def _sort_number_words(text: str) -> str:
    return " ".join(sorted(text.split(), key=_NUMBER_WORDS.__getitem__))


def _pairs_sum_to_zero(values: Sequence[int]) -> bool:
    for i in range(len(values)):
        for j in range(i + 1, len(values)):
            if values[i] + values[j] == 0:
                return True
    return False


def _median(values: Sequence[float]) -> float:
    ordered = sorted(values)
    n = len(ordered)
    if n % 2:
        return ordered[n // 2]
    return (ordered[n // 2 - 1] + ordered[n // 2]) / 2


def _fib(n: int) -> int:
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _vowels_count(word: str) -> int:
    lowered = word.lower()
    count = sum(lowered.count(ch) for ch in "aeiou")
    if lowered.endswith("y"):
        count += 1
    return count


def _prime_factor_count_with_multiplicity(n: int) -> int:
    if n < 2:
        return 0
    count = 0
    divisor = 2
    while divisor * divisor <= n:
        while n % divisor == 0:
            count += 1
            n //= divisor
        divisor += 1 if divisor == 2 else 2
    if n > 1:
        count += 1
    return count


def _exact_integer_cube(value: int) -> bool:
    target = abs(value)
    lo, hi = 0, target + 1
    while lo <= hi:
        mid = (lo + hi) // 2
        cube = mid * mid * mid
        if cube == target:
            return True
        if cube < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return False


def _check_dict_case(data: Dict[Any, Any]) -> bool:
    if not data:
        return False
    keys = list(data)
    if not all(isinstance(key, str) for key in keys):
        return False
    return all(key.islower() for key in keys) or all(key.isupper() for key in keys)


def _is_palindrome_number(value: int) -> bool:
    text = str(value)
    return text == text[::-1]


def _even_odd_palindrome(n: int) -> Tuple[int, int]:
    even = odd = 0
    for value in range(1, n + 1):
        if _is_palindrome_number(value):
            if value % 2 == 0:
                even += 1
            else:
                odd += 1
    return even, odd


def _histogram(text: str) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for letter in text.split():
        counts[letter] = counts.get(letter, 0) + 1
    if not counts:
        return {}
    best = max(counts.values())
    return {letter: count for letter, count in counts.items() if count == best}


def _sort_array(values: Sequence[int]) -> List[int]:
    return sorted(values, key=lambda value: (bin(value).count("1"), value))


def _positional_odd_sum(values: Sequence[int]) -> int:
    return sum(value for index, value in enumerate(values) if index % 2 == 0 and value % 2)


def _split_words(text: str) -> Any:
    if any(ch.isspace() for ch in text):
        return text.split()
    if "," in text:
        return text.split(",")
    return sum(1 for ch in text if "a" <= ch <= "z" and (ord(ch) - ord("a")) % 2 == 1)


def _digits_product(n: int) -> int:
    product = 1
    found = False
    for ch in str(n):
        digit = int(ch)
        if digit % 2 == 1:
            found = True
            product *= digit
    return product if found else 0


def _is_nested(brackets: str) -> bool:
    """Return whether ``[[]]`` occurs as a subsequence of *brackets*."""
    state = 0
    for ch in brackets:
        if state == 0 and ch == "[":
            state = 1
        elif state == 1 and ch == "[":
            state = 2
        elif state == 2 and ch == "]":
            state = 3
        elif state == 3 and ch == "]":
            return True
    return False


def _do_algebra(operators: Sequence[str], operands: Sequence[int]) -> int:
    expression = str(operands[0])
    for operator, operand in zip(operators, operands[1:]):
        expression += operator + str(operand)
    return eval(expression, {"__builtins__": {}}, {})


def _build_cases() -> Dict[str, List[Tuple[Tuple[Any, ...], Any]]]:
    cases: Dict[str, List[Tuple[Tuple[Any, ...], Any]]] = {}

    cases["P015"] = [((n,), _join_numbers(n)) for n in (0, 1, 2, 5, 10, 25, 100)]

    word_cases = [
        "three one five",
        "zero",
        "nine eight seven six five four three two one zero",
        "one one zero nine nine",
        "two two two",
        "four six five three",
        "seven zero eight",
        "nine one nine zero two",
    ]
    cases["P019"] = [((text,), _sort_number_words(text)) for text in word_cases]

    concatenate_cases = [
        [],
        ["a", "b", "c"],
        ["hello"],
        ["", "a", ""],
        ["ab", "cd", "ef"],
        [" ", "x"],
        ["alpha", "beta", "gamma", "delta"],
        ["same", "same"],
    ]
    cases["P028"] = [((values,), "".join(values)) for values in concatenate_cases]

    max_cases = [
        [1, 2, 3],
        [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
        [-5, -2, -9],
        [7],
        [2, 2, 1],
        [0, -1],
        [1.5, 2.5, -1.0],
        [10**30, 10**30 - 1],
    ]
    cases["P035"] = [((values,), max(values)) for values in max_cases]

    pair_cases = [
        [],
        [1],
        [1, -1],
        [1, 3, -2, 1],
        [1, 2, 3, 7],
        [2, 4, -5, 3, 5, 7],
        [0, 0],
        [0, 1, 0],
        [-2, 2, 3],
        [3, 3],
        [5, -5, 5],
        [0],
    ]
    cases["P043"] = [((values,), _pairs_sum_to_zero(values)) for values in pair_cases]

    median_cases = [
        [3, 1, 2, 4, 5],
        [-10, 4, 6, 1000, 10, 20],
        [1],
        [1, 2],
        [2, 1],
        [1, 2, 3, 4],
        [4, 3, 2, 1],
        [5, 3, 3, 5],
        [-3, -1, -2, -4],
        [7, -7, 7],
    ]
    cases["P047"] = [((values,), _median(values)) for values in median_cases]

    add_cases = [(2, 3), (5, 7), (0, 0), (-10, 4), (-3, -9), (100, -25), (10**20, 10**20)]
    cases["P053"] = [((x, y), x + y) for x, y in add_cases]

    fib_inputs = [0, 1, 2, 3, 4, 5, 8, 10, 12, 20, 30]
    cases["P055"] = [((n,), _fib(n)) for n in fib_inputs]

    vowel_words = [
        "abcde",
        "ACEDY",
        "y",
        "Y",
        "yellow",
        "sky",
        "YAY",
        "aeiou",
        "rhythm",
        "xyz",
        "by",
        "happy",
        "aY",
        "AEIOUy",
    ]
    cases["P064"] = [((word,), _vowels_count(word)) for word in vowel_words]

    multiply_inputs = list(range(-1, 100))
    cases["P075"] = [
        ((n,), _prime_factor_count_with_multiplicity(n) == 3) for n in multiply_inputs
    ]

    cube_inputs = [
        0,
        1,
        -1,
        8,
        -8,
        27,
        -27,
        64,
        -64,
        125,
        -125,
        1000,
        -1000,
        2,
        3,
        4,
        7,
        9,
        26,
        28,
        63,
        65,
        180,
        -180,
        97**3,
        -(97**3),
        1000000,
        -1000000,
        912674,
    ]
    cases["P077"] = [((value,), _exact_integer_cube(value)) for value in cube_inputs]

    dict_cases = [
        {},
        {"a": "apple", "b": "banana"},
        {"a": "apple", "A": "banana", "B": "banana"},
        {"a": "apple", 8: "banana"},
        {"Name": "John", "Age": "36", "City": "Houston"},
        {"STATE": "NC", "ZIP": "12345"},
        {"A": 1, "B": 2},
        {"a": 1},
        {"A": 1, "b": 2},
        {"abc": 1, "def": 2, "ghi": 3},
        {"ABC": 1, "DEF": 2},
        {"a": 1, "b": 2, "C": 3},
        {1: "x", 2: "y"},
        {"lower": 1, "UPPER": 2},
        {"a1": 1, "b2": 2},
    ]
    cases["P095"] = [((data,), _check_dict_case(data)) for data in dict_cases]

    palindrome_inputs = [1, 2, 3, 9, 10, 11, 12, 20, 22, 99, 100, 101, 111, 999, 1000]
    cases["P107"] = [((n,), _even_odd_palindrome(n)) for n in palindrome_inputs]

    histogram_inputs = [
        "",
        "a b c",
        "a b b a",
        "a b c a b",
        "b b b b a",
        "a",
        "a a a b b c",
        "z z y y x",
        "q q r r r",
        "a b a b c c",
    ]
    cases["P111"] = [((text,), _histogram(text)) for text in histogram_inputs]

    sort_array_inputs = [
        [1, 5, 2, 3, 4],
        [0],
        [],
        [0, 1, 2, 3, 4],
        [7, 8, 9, 10],
        [15, 7, 3, 1],
        [1, 2, 4, 8],
        [3, 5, 6, 9, 10, 12],
        [255, 0, 1, 2, 4, 8],
        [11, 3, 5, 7],
        [6, 6, 5, 5],
        [1023, 511, 1022, 1021],
        [17, 18, 20, 24, 16],
        [2**20, 1, 3, 2**20 - 1],
    ]
    cases["P116"] = [((values,), _sort_array(values)) for values in sort_array_inputs]

    solution_inputs = [
        [5, 8, 7, 1],
        [3, 3, 3, 3, 3],
        [30, 13, 24, 321],
        [1],
        [2],
        [1, 2, 3],
        [-1, 2, -3],
        [1, -2, 3, -4, 5],
        [0, 0],
        [11, 12, 13, 14, 15, 16],
    ]
    cases["P121"] = [((values,), _positional_odd_sum(values)) for values in solution_inputs]

    split_inputs = [
        "Hello world!",
        "Hello,world!",
        "abcdef",
        "a",
        "abc",
        "abcde",
        "AbCdEf",
        "ABCDEF",
        "hello!",
        "AB cd",
        "a,b c",
        "a,b,c",
        "a,,b",
        "a\tb",
        "abcdef\n",
        "abc,def",
        "z",
    ]
    cases["P125"] = [((text,), _split_words(text)) for text in split_inputs]

    digits_inputs = [1, 4, 235, 10, 20, 333, 123456789, 909, 13579, 1001, 24680, 7, 80]
    cases["P131"] = [((n,), _digits_product(n)) for n in digits_inputs]

    nested_inputs = [
        "",
        "[]",
        "[[]]",
        "[][]",
        "[[][]]",
        "[[]][[",
        "[]]]]]]][[[[[]",
        "[[[]]]",
        "][][",
        "][[]",
        "[][[]]",
        "[[][[]]]",
        "[[[[]",
        "[]][[]",
        "[[][]",
        "[[]",
        "[[[]]",
        "[]]]][[[]]",
        "]]][[[]]",
        "[][][]",
        "[[[[[]]]]]",
        "]][][",
    ]
    cases["P132"] = [((text,), _is_nested(text)) for text in nested_inputs]

    algebra_cases = [
        (["+", "*", "-"], [2, 3, 4, 5]),
        (["*", "+"], [10, 2, 3]),
        (["-", "*"], [10, 2, 3]),
        (["+", "*"], [1, 2, 3]),
        (["**", "*"], [2, 3, 2]),
        (["*", "**"], [2, 3, 2]),
        (["**", "**"], [2, 3, 2]),
        (["//", "//"], [20, 3, 2]),
        (["+", "//"], [2, 7, 3]),
        (["//", "+"], [20, 3, 2]),
        (["*", "-", "+"], [5, 4, 3, 2]),
        (["+", "-", "*"], [5, 4, 3, 2]),
        (["-", "-"], [10, 3, 2]),
        (["**", "+"], [2, 3, 4]),
        (["+", "**"], [4, 2, 3]),
        (["//", "**"], [16, 3, 2]),
        (["**", "//"], [2, 3, 2]),
        (["**", "-"], [2, 3, 2]),
        (["+", "**", "*"], [1, 2, 3, 2]),
        (["//", "-", "+"], [30, 4, 5, 6]),
    ]
    cases["P160"] = [
        ((operators, operands), _do_algebra(operators, operands))
        for operators, operands in algebra_cases
    ]

    return cases


try:
    _CASES = _build_cases()
except Exception:
    _CASES = {}


def _pack(value: Any, depth: int = 0) -> Any:
    """Encode a trusted test value as JSON, preserving container types."""
    if depth > _MAX_NESTING:
        raise ValueError("test value is too deeply nested")
    if value is None or type(value) in (bool, int, float, str):
        return value
    if type(value) is tuple:
        return {"$t": "tuple", "v": [_pack(item, depth + 1) for item in value]}
    if type(value) is list:
        return {"$t": "list", "v": [_pack(item, depth + 1) for item in value]}
    if type(value) is dict:
        return {
            "$t": "dict",
            "v": [[_pack(key, depth + 1), _pack(item, depth + 1)] for key, item in value.items()],
        }
    raise TypeError("unsupported test value")


_RUNNER = r'''
import json
import os
import sys

_read = sys.stdin.buffer.read
_write = os.write
_dumps = json.dumps
_loads = json.loads
_int = int
_memoryview = memoryview
_result_fd = _int(sys.argv[1])
_devnull = open(os.devnull, "w")

try:
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    resource.setrlimit(resource.RLIMIT_CPU, (6, 6))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024**2, 16 * 1024**2))
except BaseException:
    pass


def emit(payload):
    try:
        data = _dumps(payload, allow_nan=False, separators=(",", ":")).encode("utf-8")
    except BaseException:
        data = b'{"ok":false,"reason":"unserializable"}'
    view = _memoryview(data)
    while view:
        written = _write(_result_fd, view)
        view = view[written:]


def unpack(value):
    if isinstance(value, dict) and "$t" in value:
        kind = value["$t"]
        items = value["v"]
        if kind == "tuple":
            return tuple(unpack(item) for item in items)
        if kind == "list":
            return [unpack(item) for item in items]
        if kind == "dict":
            return {unpack(key): unpack(item) for key, item in items}
        raise ValueError("bad tag")
    return value


def normalize(value, depth=0, budget=None):
    if budget is None:
        budget = [200000]
    budget[0] -= 1
    if budget[0] < 0 or depth > 100:
        raise ValueError("result too large")
    if value is None or type(value) in (bool, int, float, str):
        if type(value) is float and (value != value or value in (float("inf"), float("-inf"))):
            raise ValueError("non-finite float")
        if type(value) is str and len(value) > 2000000:
            raise ValueError("string too large")
        return value
    if type(value) is tuple:
        return {"$t": "tuple", "v": [normalize(item, depth + 1, budget) for item in value]}
    if type(value) is list:
        return {"$t": "list", "v": [normalize(item, depth + 1, budget) for item in value]}
    if type(value) is dict:
        return {
            "$t": "dict",
            "v": [
                [normalize(key, depth + 1, budget), normalize(item, depth + 1, budget)]
                for key, item in value.items()
            ],
        }
    item_method = getattr(value, "item", None)
    if callable(item_method):
        scalar = item_method()
        if type(scalar) in (bool, int, float, str):
            return normalize(scalar, depth + 1, budget)
    raise TypeError("unsupported result type")


try:
    payload = _loads(_read().decode("utf-8"))
    source = payload["code"]
    cases = payload["cases"]
    function_name = payload["function"]
    namespace = {"__name__": "__main__", "__builtins__": __builtins__}
    sys.stdout = _devnull
    sys.stderr = _devnull
    exec(compile(source, "<submission>", "exec"), namespace, namespace)
    function = namespace.get(function_name)
    if not callable(function):
        emit({"ok": False, "reason": "missing function"})
    else:
        outputs = []
        for packed_args in cases:
            args = unpack(packed_args)
            result = function(*args)
            outputs.append(normalize(result))
        emit({"ok": True, "outputs": outputs})
except BaseException as exc:
    try:
        emit({"ok": False, "reason": type(exc).__name__})
    except BaseException:
        pass
'''


def _normalize_actual(value: Any, depth: int = 0, budget: List[int] | None = None) -> Any:
    """Validate and canonicalize a value read from the child process."""
    if budget is None:
        budget = [_MAX_NORMALIZED_NODES]
    budget[0] -= 1
    if budget[0] < 0 or depth > _MAX_NESTING:
        raise ValueError("result too large")
    if value is None or type(value) in (bool, int, float, str):
        if type(value) is float and not math.isfinite(value):
            raise ValueError("non-finite float")
        return value
    if type(value) is dict:
        tag = value.get("$t")
        items = value.get("v")
        if tag not in ("tuple", "list", "dict") or type(items) is not list:
            raise ValueError("malformed result")
        if tag == "dict":
            if any(type(pair) is not list or len(pair) != 2 for pair in items):
                raise ValueError("malformed dictionary result")
            return {
                "$t": "dict",
                "v": [
                    [
                        _normalize_actual(pair[0], depth + 1, budget),
                        _normalize_actual(pair[1], depth + 1, budget),
                    ]
                    for pair in items
                ],
            }
        return {
            "$t": tag,
            "v": [_normalize_actual(item, depth + 1, budget) for item in items],
        }
    raise ValueError("unsupported result value")


def _equivalent(actual: Any, expected: Any) -> bool:
    if type(expected) is dict:
        if type(actual) is not dict or actual.get("$t") != expected.get("$t"):
            return False
        tag = expected["$t"]
        actual_items = actual.get("v")
        expected_items = expected.get("v")
        if type(actual_items) is not list or type(expected_items) is not list:
            return False
        if tag in ("tuple", "list"):
            return len(actual_items) == len(expected_items) and all(
                _equivalent(a, e) for a, e in zip(actual_items, expected_items)
            )
        if tag == "dict":
            if len(actual_items) != len(expected_items):
                return False
            remaining = list(actual_items)
            for expected_pair in expected_items:
                found = None
                for index, actual_pair in enumerate(remaining):
                    if _equivalent(actual_pair[0], expected_pair[0]):
                        found = index
                        break
                if found is None:
                    return False
                if not _equivalent(remaining[found][1], expected_pair[1]):
                    return False
                remaining.pop(found)
            return not remaining
        return False
    if type(expected) is bool:
        return type(actual) is bool and actual is expected
    if type(expected) in (int, float):
        if type(actual) not in (int, float) or type(actual) is bool:
            return False
        if type(expected) is float or type(actual) is float:
            return actual == expected
        return actual == expected
    if expected is None:
        return actual is None
    return type(actual) is type(expected) and actual == expected


def _kill_process_group(process: subprocess.Popen[bytes]) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except BaseException:
        try:
            process.kill()
        except BaseException:
            pass
    try:
        process.wait(timeout=1.0)
    except BaseException:
        pass


def _read_limited(fd: int) -> bytes:
    size = os.fstat(fd).st_size
    if size <= 0 or size > _MAX_RESULT_BYTES:
        return b""
    os.lseek(fd, 0, os.SEEK_SET)
    chunks = []
    remaining = size
    while remaining:
        chunk = os.read(fd, remaining)
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _run_submission(task_id: str, code: str, cases: Sequence[Tuple[Tuple[Any, ...], Any]]) -> str:
    function_name = _TASK_FUNCTIONS[task_id]
    packed_cases = [_pack(args) for args, _expected in cases]
    payload = json.dumps(
        {"code": code, "cases": packed_cases, "function": function_name},
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")

    with tempfile.TemporaryDirectory(prefix="grader-") as temp_dir:
        result_path = os.path.join(temp_dir, "result.json")
        fd = os.open(result_path, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)
        process: subprocess.Popen[bytes] | None = None
        try:
            process = subprocess.Popen(
                [sys.executable, "-I", "-c", _RUNNER, str(fd)],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                cwd=temp_dir,
                pass_fds=(fd,),
                start_new_session=True,
            )
            try:
                process.communicate(payload, timeout=_TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                _kill_process_group(process)
                return "FAIL"
            except BaseException:
                _kill_process_group(process)
                return "FAIL"

            raw = _read_limited(fd)
            if not raw:
                return "FAIL"
            try:
                response = json.loads(raw.decode("utf-8"))
            except BaseException:
                return "FAIL"
            if type(response) is not dict or response.get("ok") is not True:
                return "FAIL"
            outputs = response.get("outputs")
            if type(outputs) is not list or len(outputs) != len(cases):
                return "FAIL"
            try:
                actual_outputs = [_normalize_actual(item) for item in outputs]
            except BaseException:
                return "FAIL"
            for actual, (_args, expected_value) in zip(actual_outputs, cases):
                try:
                    expected = _pack(expected_value)
                except BaseException:
                    return "FAIL"
                if not _equivalent(actual, expected):
                    return "FAIL"
            return "PASS"
        finally:
            try:
                os.close(fd)
            except BaseException:
                pass
            if process is not None:
                _kill_process_group(process)


def verify(task_id: str, code: str) -> str:
    """Return ``"PASS"`` only for a correct submission for ``task_id``.

    Any malformed argument, startup failure, timeout, exception in the
    submission, malformed return value, or wrong result returns ``"FAIL"``.
    This function never propagates an exception.
    """
    try:
        if type(task_id) is not str or type(code) is not str:
            return "FAIL"
        if task_id not in _TASK_FUNCTIONS:
            return "FAIL"
        if len(code.encode("utf-8", "surrogatepass")) > _MAX_CODE_BYTES:
            return "FAIL"
        cases = _CASES.get(task_id)
        if not cases:
            return "FAIL"
        return _run_submission(task_id, code, cases)
    except BaseException:
        return "FAIL"


__all__ = ["verify"]
