"""Hidden grader for the function-level tasks in this batch.

The submitted source is never executed in this process.  A small child
program executes the source, calls the requested function, and writes the
encoded return values to a temporary file.  This process only generates the
test cases and compares the encoded results with the expected values.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import tempfile
from collections import Counter


_CHILD_SOURCE = r'''
import json
import math
import numbers
import os
import signal
import sys


class _TimeLimit(BaseException):
    pass


def _on_alarm(signum, frame):
    raise _TimeLimit()


def _decode(value):
    tag = value["t"]
    if tag == "none":
        return None
    if tag == "bool":
        return bool(value["v"])
    if tag == "int":
        return int(value["v"])
    if tag == "float":
        return float(value["v"])
    if tag == "str":
        return str(value["v"])
    if tag == "list":
        return [_decode(item) for item in value["v"]]
    if tag == "tuple":
        return tuple(_decode(item) for item in value["v"])
    if tag == "dict":
        return {_decode(key): _decode(val) for key, val in value["v"]}
    raise TypeError("unsupported encoded value")


def _encode(value, depth=0):
    if depth > 80:
        return {"t": "unsupported", "v": "too-deep"}
    if value is None:
        return {"t": "none"}
    if isinstance(value, bool):
        return {"t": "bool", "v": value}
    if isinstance(value, numbers.Integral):
        return {"t": "int", "v": int(value)}
    if isinstance(value, numbers.Real):
        return {"t": "float", "v": float(value)}
    if isinstance(value, str):
        return {"t": "str", "v": value}
    if isinstance(value, list):
        return {"t": "list", "v": [_encode(item, depth + 1) for item in value]}
    if isinstance(value, tuple):
        return {"t": "tuple", "v": [_encode(item, depth + 1) for item in value]}
    if isinstance(value, dict):
        return {
            "t": "dict",
            "v": [
                [_encode(key, depth + 1), _encode(val, depth + 1)]
                for key, val in value.items()
            ],
        }
    return {
        "t": "unsupported",
        "v": type(value).__module__ + "." + type(value).__qualname__,
    }


def _write_result(path, result):
    try:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(result, handle, allow_nan=True)
    except BaseException:
        pass


def _main():
    payload = json.load(sys.stdin)
    result_path = payload["result"]

    try:
        null_fd = os.open(os.devnull, os.O_WRONLY)
        os.dup2(null_fd, 1)
        os.dup2(null_fd, 2)
    except BaseException:
        pass

    signal.signal(signal.SIGALRM, _on_alarm)
    namespace = {"__name__": "submission", "__builtins__": __builtins__}

    try:
        signal.setitimer(signal.ITIMER_REAL, payload["limit"])
        exec(compile(payload["code"], "<submission>", "exec"), namespace, namespace)
        signal.setitimer(signal.ITIMER_REAL, 0)
    except _TimeLimit:
        signal.setitimer(signal.ITIMER_REAL, 0)
        _write_result(result_path, {"status": "load_timeout"})
        return
    except BaseException as exc:
        signal.setitimer(signal.ITIMER_REAL, 0)
        _write_result(
            result_path,
            {"status": "load_error", "error": type(exc).__name__},
        )
        return

    function = namespace.get(payload["function"])
    if not callable(function):
        _write_result(result_path, {"status": "missing_function"})
        return

    encoded_results = []
    try:
        for encoded_args in payload["calls"]:
            args = _decode(encoded_args)
            signal.setitimer(signal.ITIMER_REAL, payload["limit"])
            try:
                value = function(*args)
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
            encoded_results.append(_encode(value))
    except _TimeLimit:
        signal.setitimer(signal.ITIMER_REAL, 0)
        _write_result(result_path, {"status": "call_timeout"})
        return
    except BaseException as exc:
        signal.setitimer(signal.ITIMER_REAL, 0)
        _write_result(
            result_path,
            {"status": "call_error", "error": type(exc).__name__},
        )
        return

    _write_result(result_path, {"status": "ok", "results": encoded_results})


if __name__ == "__main__":
    _main()
'''


def _encode_value(value, depth=0):
    if depth > 80:
        raise ValueError("test value is too deeply nested")
    if value is None:
        return {"t": "none"}
    if isinstance(value, bool):
        return {"t": "bool", "v": value}
    if isinstance(value, int):
        return {"t": "int", "v": value}
    if isinstance(value, float):
        return {"t": "float", "v": value}
    if isinstance(value, str):
        return {"t": "str", "v": value}
    if isinstance(value, list):
        return {"t": "list", "v": [_encode_value(item, depth + 1) for item in value]}
    if isinstance(value, tuple):
        return {"t": "tuple", "v": [_encode_value(item, depth + 1) for item in value]}
    if isinstance(value, dict):
        return {
            "t": "dict",
            "v": [
                [_encode_value(key, depth + 1), _encode_value(val, depth + 1)]
                for key, val in value.items()
            ],
        }
    raise TypeError("unsupported test value")


def _decode_value(value):
    tag = value["t"]
    if tag == "none":
        return None
    if tag == "bool":
        return bool(value["v"])
    if tag == "int":
        return int(value["v"])
    if tag == "float":
        return float(value["v"])
    if tag == "str":
        return str(value["v"])
    if tag == "list":
        return [_decode_value(item) for item in value["v"]]
    if tag == "tuple":
        return tuple(_decode_value(item) for item in value["v"])
    if tag == "dict":
        return {_decode_value(key): _decode_value(val) for key, val in value["v"]}
    raise ValueError("unsupported encoded value")


def _same(actual, expected):
    try:
        comparison = actual == expected
        return bool(comparison)
    except BaseException:
        return False


def _run_submission(function_name, code, cases):
    encoded_calls = [_encode_value(list(args)) for args, _ in cases]
    with tempfile.TemporaryDirectory(prefix="function_grader_") as temp_dir:
        result_path = os.path.join(temp_dir, "result.json")
        payload = {
            "code": code,
            "function": function_name,
            "calls": encoded_calls,
            "limit": 3.0,
            "result": result_path,
        }
        try:
            process = subprocess.Popen(
                [sys.executable, "-I", "-c", _CHILD_SOURCE],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                cwd=temp_dir,
                start_new_session=True,
            )
        except BaseException:
            return False

        try:
            process.communicate(
                input=json.dumps(payload).encode("utf-8"),
                timeout=12.0,
            )
        except subprocess.TimeoutExpired:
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
            return False
        except BaseException:
            try:
                process.kill()
            except BaseException:
                pass
            return False

        try:
            with open(result_path, "r", encoding="utf-8") as handle:
                result = json.load(handle)
        except BaseException:
            return False

    if not isinstance(result, dict) or result.get("status") != "ok":
        return False
    encoded_results = result.get("results")
    if not isinstance(encoded_results, list) or len(encoded_results) != len(cases):
        return False

    for encoded_actual, (_, expected) in zip(encoded_results, cases):
        try:
            actual = _decode_value(encoded_actual)
        except BaseException:
            return False
        if not _same(actual, expected):
            return False
    return True


def _p015_cases():
    return [
        ((n,), " ".join(str(i) for i in range(n + 1)))
        for n in [0, 1, 2, 3, 5, 8, 10, 17, 50, 200]
    ]


def _p019_cases():
    values = {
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
    inputs = [
        "",
        "zero",
        "nine",
        "three one five",
        "two two three three four five six",
        "nine eight seven six five four three two one zero",
        "zero zero nine nine one",
        "four two eight six zero seven",
        "seven seven seven one one",
        "five four three two one zero nine eight seven six",
    ]
    return [
        ((text,), " ".join(sorted(text.split(), key=values.__getitem__)))
        for text in inputs
    ]


def _p028_cases():
    inputs = [
        [],
        [""],
        ["", ""],
        ["a"],
        ["a", "b", "c"],
        ["hello", " ", "world"],
        ["a", "b", "a", "b"],
        ["The", "quick", "brown", "fox"],
        ["x" * 50, "y" * 50],
    ]
    return [((items,), "".join(items)) for items in inputs]


def _p035_cases():
    inputs = [
        [1, 2, 3],
        [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
        [-1, -2, -3, -4, -5],
        [0],
        [-9],
        [2, 2, 2],
        [10, -10, 0],
        [1, 3, 3, 5, 6, 6, 6, 8, 8, 9, 9, 9, 9, 10, 10, 10,
         12, 12, 13, 13, 13, 13, 13, 14, 14, 15, 15, 15, 17, 17,
         18, 19, 20],
        list(range(-50, 51)),
    ]
    return [((items,), max(items)) for items in inputs]


def _p043_cases():
    def reference(items):
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                if items[i] + items[j] == 0:
                    return True
        return False

    inputs = [
        "",
        [],
        [1],
        [0],
        [0, 0],
        [0, 0, 1],
        [1, -1],
        [1, 3, -2, 1],
        [1, 3, 5, 0],
        [1, 2, 3, 7],
        [2, 4, -5, 3, 5, 7],
        [4, -4, 4, -4],
        [-1, 2, -3, 3, 0, 9],
        list(range(-20, 21)),
    ]
    return [((items,), reference(items)) for items in inputs]


def _p047_cases():
    def reference(items):
        ordered = sorted(items)
        middle = len(ordered) // 2
        if len(ordered) % 2:
            return ordered[middle]
        return (ordered[middle - 1] + ordered[middle]) / 2

    inputs = [
        [3, 1, 2, 4, 5],
        [-10, 4, 6, 1000, 10, 20],
        [1],
        [5, 2],
        [2, 5],
        [1, 2, 3, 4],
        [4, 4, 4],
        [-5, -1, -3],
        [0, -2, 2],
        [9, 1, 8, 2, 7, 3, 6, 4, 5, 0],
        [-100, 0, 100, 50],
    ]
    return [((items,), reference(items)) for items in inputs]


def _p053_cases():
    inputs = [
        (0, 1),
        (2, 3),
        (5, 7),
        (0, 0),
        (-1, 1),
        (-5, -7),
        (1000000, 2345678),
        (-3, 10),
        (123456789, 987654321),
    ]
    return [((x, y), x + y) for x, y in inputs]


def _p055_cases():
    def reference(n):
        if n == 0:
            return 0
        a, b = 0, 1
        for _ in range(n):
            a, b = b, a + b
        return a

    return [((n,), reference(n)) for n in [0, 1, 2, 3, 4, 5, 8, 10, 15, 20, 30, 50, 63, 100]]


def _p064_cases():
    def reference(text):
        lowered = text.lower()
        count = sum(1 for char in lowered if char in "aeiou")
        if lowered.endswith("y"):
            count += 1
        return count

    inputs = [
        "",
        "abcde",
        "ACEDY",
        "why",
        "y",
        "Y",
        "yy",
        "yay",
        "yes",
        "rhythm",
        "happy",
        "aeiouy",
        "AEIOUY",
        "bcdfgh",
        "A",
        "Programming",
    ]
    return [((text,), reference(text)) for text in inputs]


def _p075_cases():
    def reference(a):
        if a < 2:
            return False
        remaining = a
        factors = 0
        divisor = 2
        while divisor * divisor <= remaining:
            while remaining % divisor == 0:
                factors += 1
                remaining //= divisor
            divisor += 1
        if remaining > 1:
            factors += 1
        return factors == 3

    inputs = [30, 8, 12, 18, 27, 42, 66, 75, 92, 98, 99,
              2, 4, 6, 9, 1, 0, 16, 36, 72, 97,
              -1, -8, -30, -98]
    return [((a,), reference(a)) for a in inputs]


def _p077_cases():
    def reference(a):
        n = abs(a)
        low, high = 0, 1
        while high ** 3 < n:
            high *= 2
        while low <= high:
            middle = (low + high) // 2
            cube = middle ** 3
            if cube == n:
                return True
            if cube < n:
                low = middle + 1
            else:
                high = middle - 1
        return False

    inputs = [
        0, 1, -1, 8, -8, 27, -27, 64, -64, 1000, -1000,
        2, 9, 26, 28, 180, 987654321,
        99999999999999999999999999,
        (10 ** 9) ** 3,
        -((10 ** 9) ** 3),
        (123456789) ** 3,
    ]
    return [((a,), reference(a)) for a in inputs]


def _p095_cases():
    def reference(value):
        if not value:
            return False
        keys = list(value.keys())
        all_lower = all(isinstance(key, str) and key.islower() for key in keys)
        all_upper = all(isinstance(key, str) and key.isupper() for key in keys)
        return all_lower or all_upper

    inputs = [
        {},
        {"a": "apple", "b": "banana"},
        {"a": "apple", "A": "banana", "B": "banana"},
        {"a": "apple", 8: "banana"},
        {"Name": "John", "Age": "36", "City": "Houston"},
        {"STATE": "NC", "ZIP": "12345"},
        {"p": "pineapple", "5": "banana", "a": "apple"},
        {"A": 1, "B": 2},
        {"a": None},
        {"Z": 0},
        {"A1": 1, "B2": 2},
        {"a1": 1, "b2": 2},
        {"123": 1},
        {"": 1},
        {"A_B": 1},
        {"a_b": 1},
        {"A": 1, "b": 2},
        {"A": 1, "1": 2},
        {"lower": 1, "UPPER": 2},
    ]
    return [((value,), reference(value)) for value in inputs]


def _p107_cases():
    def reference(n):
        even = 0
        odd = 0
        for value in range(1, n + 1):
            text = str(value)
            if text == text[::-1]:
                if value % 2 == 0:
                    even += 1
                else:
                    odd += 1
        return (even, odd)

    return [
        ((n,), reference(n))
        for n in [1, 2, 3, 5, 9, 10, 11, 12, 21, 22, 99, 100, 101, 111, 123, 999, 1000]
    ]


def _p111_cases():
    def reference(text):
        counts = Counter(text.split())
        if not counts:
            return {}
        maximum = max(counts.values())
        return {letter: count for letter, count in counts.items() if count == maximum}

    inputs = [
        "",
        "a",
        "a a",
        "a b c",
        "a b b a",
        "a b c a b",
        "b b b b a",
        "a a a b b c",
        "a c b c a b",
        "z z y y x",
        "a  b a",
        " a b ",
        "q w e r t y",
    ]
    return [((text,), reference(text)) for text in inputs]


def _p116_cases():
    def reference(items):
        return sorted(items, key=lambda value: (bin(value).count("1"), value))

    inputs = [
        [],
        [0],
        [1],
        [1, 0, 2, 3, 4],
        [1, 5, 2, 3, 4],
        [-2, -3, -4, -5, -6],
        [7, 8, 15, 16, 23, 42],
        [3, 3, 3],
        [5, -5, 0],
        [10, 9, 8, 7, 6, 5, 4, 3, 2, 1],
        [17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32],
        [-1, 1, -2, 2, -3, 3, -4, 4, -8, 8],
    ]
    return [((items,), reference(items)) for items in inputs]


def _p121_cases():
    def reference(items):
        return sum(value for index, value in enumerate(items) if index % 2 == 0 and value % 2)

    inputs = [
        [5, 8, 7, 1],
        [3, 3, 3, 3, 3],
        [30, 13, 24, 321],
        [1],
        [2],
        [-1, 2, 3, 4],
        [-1, -3],
        [10, 11, 12, 13],
        [7, 6, 5, 4, 3, 2, 1],
        [0, 0, 0],
        [2, 3, 4, 5, 6],
        [-5, 8, -7, 1, 9],
    ]
    return [((items,), reference(items)) for items in inputs]


def _p125_cases():
    def reference(text):
        if " " in text:
            return text.split()
        if "," in text:
            return text.split(",")
        return sum(
            1 for char in text if char.islower() and (ord(char) - ord("a")) % 2 == 1
        )

    inputs = [
        "Hello world!",
        "Hello,world!",
        "abcdef",
        "",
        "a",
        "ab",
        "ba",
        "ace",
        "bdf",
        "Hello ,Helaabc123lo? rld  !",
        "a,b c",
        "a,b",
        "a,,b",
        "word1,word2,word3",
        " lead and trail ",
        "A B",
        "ABC",
        "Hello",
        "x,y,z",
        "no_commas",
    ]
    return [((text,), reference(text)) for text in inputs]


def _p131_cases():
    def reference(n):
        product = 1
        found_odd = False
        for char in str(n):
            digit = int(char)
            if digit % 2 == 1:
                product *= digit
                found_odd = True
        return product if found_odd else 0

    return [
        ((n,), reference(n))
        for n in [1, 2, 3, 4, 9, 10, 235, 2468, 13579, 102, 20002,
                  999, 1010, 123456789, 8675309, 9876543210]
    ]


def _p132_cases():
    def reference(text):
        # The reference behavior treats "subsequence" as a contiguous
        # balanced substring.  In particular, "[][][]" is not nested.
        for start in range(len(text)):
            balance = 0
            maximum_depth = 0
            for char in text[start:]:
                if char == "[":
                    balance += 1
                    maximum_depth = max(maximum_depth, balance)
                else:
                    balance -= 1
                if balance < 0:
                    break
                if balance == 0 and maximum_depth >= 2:
                    return True
        return False

    inputs = [
        "",
        "[",
        "]",
        "[]",
        "[]]",
        "[[]]",
        "[]]]]]]][[[[[]",
        "[][]",
        "[[][]]",
        "[[]][[",
        "[][][]",
        "[[[]]]",
        "[][[]]",
        "[[][][]]",
        "[[][[]]]",
        "[[[[[]]]]]",
    ]
    return [((text,), reference(text)) for text in inputs]


def _p160_cases():
    def reference(operators, operands):
        expression = str(operands[0])
        for operator, operand in zip(operators, operands[1:]):
            expression += operator + str(operand)
        return eval(expression, {"__builtins__": {}}, {})

    inputs = [
        (["+", "*", "-"], [2, 3, 4, 5]),
        (["**", "*", "+"], [2, 3, 4, 5]),
        (["+", "*"], [2, 3, 4]),
        (["*", "+"], [2, 3, 4]),
        (["-", "-"], [10, 3, 2]),
        (["//", "//"], [20, 3, 2]),
        (["**", "**"], [2, 3, 2]),
        (["//", "*"], [100, 5, 2]),
        (["+", "+"], [0, 0, 0]),
        (["**", "+"], [0, 0, 5]),
        (["*", "**"], [2, 3, 2]),
        (["+", "**"], [2, 3, 2]),
        (["-", "*"], [10, 2, 3]),
        (["//", "+"], [9, 2, 5]),
        (["+", "//"], [5, 9, 2]),
        (["**", "-"], [2, 3, 1]),
        (["*", "//"], [12, 2, 5]),
        (["//", "**"], [100, 2, 3]),
        (["**", "//"], [2, 3, 2]),
        (["-", "//"], [2, 5, 2]),
    ]
    return [
        ((operators, operands), reference(operators, operands))
        for operators, operands in inputs
    ]


_TASKS = {
    "P015": ("string_sequence", _p015_cases),
    "P019": ("sort_numbers", _p019_cases),
    "P028": ("concatenate", _p028_cases),
    "P035": ("max_element", _p035_cases),
    "P043": ("pairs_sum_to_zero", _p043_cases),
    "P047": ("median", _p047_cases),
    "P053": ("add", _p053_cases),
    "P055": ("fib", _p055_cases),
    "P064": ("vowels_count", _p064_cases),
    "P075": ("is_multiply_prime", _p075_cases),
    "P077": ("iscube", _p077_cases),
    "P095": ("check_dict_case", _p095_cases),
    "P107": ("even_odd_palindrome", _p107_cases),
    "P111": ("histogram", _p111_cases),
    "P116": ("sort_array", _p116_cases),
    "P121": ("solution", _p121_cases),
    "P125": ("split_words", _p125_cases),
    "P131": ("digits", _p131_cases),
    "P132": ("is_nested", _p132_cases),
    "P160": ("do_algebra", _p160_cases),
}


def verify(task_id: str, code: str) -> str:
    """Return ``"PASS"`` iff ``code`` correctly implements ``task_id``."""
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL"
        entry = _TASKS.get(task_id)
        if entry is None:
            return "FAIL"
        function_name, make_cases = entry
        cases = make_cases()
        if _run_submission(function_name, code, cases):
            return "PASS"
        return "FAIL"
    except BaseException:
        return "FAIL"
