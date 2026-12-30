"""Hidden verifier for the twenty function-level tasks in this batch."""

from __future__ import annotations

import ast
import json
import math
import os
import random
import subprocess
import sys
import tempfile
from typing import Any, Callable


_TASK_IDS = {
    "P015", "P019", "P028", "P035", "P043", "P047", "P053", "P055",
    "P064", "P075", "P077", "P095", "P107", "P111", "P116", "P121",
    "P125", "P131", "P132", "P160",
}

_FUNCTION_NAMES = {
    "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
    "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
    "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
    "P121": "solution", "P125": "split_words", "P131": "digits",
    "P132": "is_nested", "P160": "do_algebra",
}

_RUNNER = r'''
import importlib.util
import json
import signal
import sys


def json_default(value):
    item = getattr(value, "item", None)
    if callable(item):
        try:
            return item()
        except Exception:
            pass
    return repr(value)


def timeout_handler(signum, frame):
    raise TimeoutError("function call exceeded 4 seconds")


signal.signal(signal.SIGALRM, timeout_handler)

spec = importlib.util.spec_from_file_location("submission", sys.argv[1])
module = importlib.util.module_from_spec(spec)
if spec.loader is None:
    sys.exit(3)
spec.loader.exec_module(module)

case = json.loads(sys.stdin.readline())
try:
    function = getattr(module, sys.argv[2])
except AttributeError:
    sys.exit(4)

signal.setitimer(signal.ITIMER_REAL, 4.0)
try:
    result = function(*case["args"])
except BaseException:
    sys.exit(5)
finally:
    signal.setitimer(signal.ITIMER_REAL, 0.0)

try:
    encoded = json.dumps(result, default=json_default, sort_keys=True,
                         separators=(",", ":"), allow_nan=True)
except Exception:
    sys.exit(6)

print("__VERIFIER_RESULT__" + encoded)
print("__VERIFIER_TYPE__" + type(result).__name__)
'''


def _r(random_source: random.Random, low: int, high: int) -> int:
    return random_source.randint(low, high)


def _float_list(random_source: random.Random, length: int | None = None) -> list[float]:
    length = length or _r(random_source, 1, 80)
    return [_r(random_source, -10_000_000, 10_000_000) / random_source.choice((1, 2, 4, 8, 10))
            for _ in range(length)]


def _sort_numbers_expected(text: str) -> str:
    values = {
        "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
        "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    }
    return " ".join(sorted(text.split(" "), key=values.get))


def _pairs_expected(values: list[int]) -> bool:
    seen = set()
    for value in values:
        if -value in seen:
            return True
        seen.add(value)
    return False


def _fib_expected(n: int) -> int:
    if n is False:
        return 0
    if n is True:
        return 1
    current, following = 0, 1
    for _ in range(n):
        current, following = following, current + following
    return current


def _vowels_expected(text: str) -> int:
    return sum(ch in "aeiouAEIOU" for ch in text) + (
        text.endswith(("y", "Y")) and bool(text)
    )


def _multiply_prime_expected(value: int) -> bool:
    if value < 4:
        return False
    remaining = value
    factors = 0
    divisor = 2
    while divisor * divisor <= remaining:
        while remaining % divisor == 0:
            factors += 1
            remaining //= divisor
        divisor += 1 if divisor == 2 else 2
    factors += remaining > 1
    return factors == 3


def _cube_expected(value: int) -> bool:
    if value < 0:
        return _cube_expected(-value)
    root = round(value ** (1.0 / 3.0))
    for candidate in (root - 2, root - 1, root, root + 1, root + 2):
        if candidate >= 0 and candidate ** 3 == value:
            return True
    return False


def _dict_case_expected(mapping: dict[Any, Any]) -> bool:
    if not mapping or not all(isinstance(key, str) for key in mapping):
        return False
    return (all(key.islower() for key in mapping) and
            any(key.islower() for key in mapping)) or \
           (all(key.isupper() for key in mapping) and
            any(key.isupper() for key in mapping))


def _palindrome_expected(n: int) -> tuple[int, int]:
    even = sum(1 for value in range(1, n + 1) if str(value) == str(value)[::-1] and value % 2 == 0)
    odd = sum(1 for value in range(1, n + 1) if str(value) == str(value)[::-1] and value % 2 == 1)
    return even, odd


def _histogram_expected(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for token in text.split():
        counts[token] = counts.get(token, 0) + 1
    if not counts:
        return {}
    largest = max(counts.values())
    return {key: value for key, value in counts.items() if value == largest}


def _sort_array_expected(values: list[int]) -> list[int]:
    return sorted(values, key=lambda value: (bin(abs(value)).count("1"), value))


def _solution_expected(values: list[int]) -> int:
    return sum(value for index, value in enumerate(values) if index % 2 == 0 and value % 2 != 0)


def _split_words_expected(text: str):
    if text.split():
        return text.split()
    if "," in text:
        return text.split(",")
    return sum(ch in "bdfhjlnprtvxz" for ch in text)


def _digits_expected(n: int) -> int:
    product = 1
    saw_odd = False
    for character in str(n):
        digit = int(character)
        if digit % 2:
            saw_odd = True
            product *= digit
    return product if saw_odd else 0


def _is_nested_expected(text: str) -> bool:
    stack: list[bool] = []
    for bracket in text:
        if bracket == "[":
            stack.append(False)
        elif stack:
            completed_inner_pair = stack.pop()
            if stack:
                stack[-1] = True
            if completed_inner_pair:
                return True
    return False


def _integer_root(value: int) -> int:
    if value < 2:
        return value
    low, high = 1, 1
    while high ** 3 < value:
        high *= 2
    low = high // 2
    while low <= high:
        middle = (low + high) // 2
        cube = middle ** 3
        if cube == value:
            return middle
        if cube < value:
            low = middle + 1
        else:
            high = middle - 1
    return low


def _make_tests() -> dict[str, list[tuple[list[Any], Any]]]:
    rng = random.Random(8675309)
    tests: dict[str, list[tuple[list[Any], Any]]] = {}

    p015 = [([0], "0"), ([1], "0 1"), ([10], " ".join(map(str, range(11))))]
    p015.extend(([n], " ".join(map(str, range(n + 1)))) for n in (100, 999, 1000, 12345, 100000, 1000000))
    p015.extend(([n], " ".join(map(str, range(n + 1)))) for n in (rng.randint(0, 100000) for _ in range(8)))
    tests["P015"] = p015

    words = list("zero one two three four five six seven eight nine".split())
    p019 = [([""], ""), (["one"], "one")]
    for _ in range(58):
        count = rng.randint(1, 80)
        chosen = [rng.choice(words) for _ in range(count)]
        p019.append(([" ".join(chosen)], _sort_numbers_expected(" ".join(chosen))))
    tests["P019"] = p019

    p028 = [([[]], ""), ([[""]], ""), ([["a", "b", "c"]], "abc")]
    for _ in range(22):
        strings = ["".join(rng.choice("abxyzé ") for _ in range(rng.randint(0, 50))) for _ in range(rng.randint(0, 20))]
        p028.append(([strings], "".join(strings)))
    tests["P028"] = p028

    p035 = [([[1, 2, 3]], 3), ([[5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10]], 123)]
    for _ in range(230):
        if rng.random() < 0.25:
            values = [rng.randint(-1000000, 1000000), rng.uniform(-1000000, 1000000)]
            values.extend(rng.uniform(-1000000, 1000000) for _ in range(rng.randint(0, 50)))
        else:
            values = _float_list(rng)
        p035.append(([values], max(values)))
    tests["P035"] = p035

    p043 = [([[1, 3, 5, 0]], False), ([[1]], False), ([[0, 0]], True),
            ([[2, 4, -5, 3, 5, 7]], True)]
    for _ in range(80):
        length = rng.randint(0, 100)
        values = [rng.randint(-30, 30) for _ in range(length)]
        if rng.random() < 0.4:
            pair_value = rng.randint(0, 20)
            values.extend([pair_value, -pair_value])
        rng.shuffle(values)
        p043.append(([values], _pairs_expected(values)))
    tests["P043"] = p043

    p047 = [([[3, 1, 2, 4, 5]], 3), ([[-10, 4, 6, 1000, 10, 20]], 8.0), ([[2, 3]], 2.5)]
    for _ in range(170):
        length = rng.randint(1, 80)
        if rng.random() < 0.45:
            values = _float_list(rng, length)
        else:
            values = [rng.randint(-1000000, 1000000) for _ in range(length)]
        ordered = sorted(values)
        middle = len(ordered) // 2
        expected = ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2
        p047.append(([values], expected))
    tests["P047"] = p047

    p053 = [([2, 3], 5), ([5, 7], 12), ([True, True], 2), ([10 ** 29, 10 ** 29 - 1], 2 * 10 ** 29 - 1)]
    for _ in range(100):
        if rng.random() < 0.1:
            x, y = rng.choice((True, False)), rng.choice((True, False))
        else:
            x = rng.randint(-10 ** 29, 10 ** 29)
            y = rng.randint(-10 ** 29, 10 ** 29)
        p053.append(([x, y], x + y))
    tests["P053"] = p053

    p055 = [([0], 0), ([1], 1), ([10], 55), ([False], 0), ([True], 1)]
    p055.extend(([n], _fib_expected(n)) for n in range(2, 87))
    extra_fib_values = [rng.randint(0, 86) for _ in range(20)]
    p055.extend(([n], _fib_expected(n)) for n in extra_fib_values)
    tests["P055"] = p055

    p064 = [([""], 0), (["y"], 1), (["Y"], 1), (["abcde"], 2), (["ACEDY"], 3)]
    for _ in range(80):
        length = rng.randint(1, 120)
        text = "".join(rng.choice("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(length))
        if rng.random() < 0.35:
            text += rng.choice("yY")
        p064.append(([text], _vowels_expected(text)))
    tests["P064"] = p064

    p075 = [([a], _multiply_prime_expected(a)) for a in range(-102, 100)]
    tests["P075"] = p075

    p077 = [([0], True), ([1], True), ([2], False), ([-1], True), ([64], True), ([180], False)]
    negative_count = 0
    while len(p077) < 310:
        root = rng.randint(0, 10 ** 8)
        value = root ** 3
        if rng.random() < 0.35 and negative_count < 70:
            value = -value
            negative_count += 1
        elif rng.random() < 0.75:
            value += rng.choice((-2, -1, 1, 2))
            if value < 0:
                value = -value
                negative_count += 1
        expected = _cube_expected(value)
        p077.append(([value], expected))
    tests["P077"] = p077

    p095 = [({"a": 1, "b": 2}, True), ({}, False), ({"a": 1, "A": 2}, False),
            ({"a": 1, 8: 2}, False), ({"STATE": 1, "ZIP": 2}, True),
            ({"1": 1}, False), ({"": 1}, False), ({"a1": 1, "b": 2}, True),
            ({"a": 1, "b": 2, "c": 3}, True)]
    key_pool = ["a", "b", "ab", "a1", "first_name", "or$50,00ange", "A", "B", "STATE", "ZIP", "aB", "", "1", "2019"]
    for _ in range(70):
        size = rng.randint(0, 8)
        all_lower = rng.random() < 0.45
        keys: list[Any] = []
        for _ in range(size):
            if all_lower:
                keys.append(rng.choice(["a", "b", "ab", "a1", "first_name", "or$50,00ange"]))
            elif rng.random() < 0.8:
                keys.append(rng.choice(["A", "B", "STATE", "ZIP", "AB1"]))
            else:
                keys.append(rng.choice(key_pool + [8, True, None, ("a",)]))
        mapping = {key: rng.randint(0, 10) for key in keys}
        p095.append(([mapping], _dict_case_expected(mapping)))
    tests["P095"] = p095

    p107 = [([1], (0, 1)), ([3], (1, 2)), ([12], (4, 6))]
    p107.extend(([n], _palindrome_expected(n)) for n in rng.sample(range(1, 1001), 110))
    tests["P107"] = p107

    p111 = [([""], {}), (["a b c"], {"a": 1, "b": 1, "c": 1}), (["a b b a"], {"a": 2, "b": 2}),
            (["b b b b a"], {"b": 4}), ([" p r"], {"p": 1, "r": 1})]
    for _ in range(78):
        size = rng.randint(0, 100)
        letters = [rng.choice("abcdefghijklmno") for _ in range(size)]
        text = " ".join(letters)
        if text and rng.random() < 0.6:
            prefix = " " * rng.randint(1, 3)
            suffix = " " * rng.randint(1, 3)
            text = prefix + " ".join(letters) + suffix
        p111.append(([text], _histogram_expected(text)))
    tests["P111"] = p111

    p116 = [([[1, 5, 2, 3, 4]], [1, 2, 4, 3, 5]), ([[1, 0, 2, 3, 4]], [0, 1, 2, 4, 3]),
            ([[-2, -3, -4, -5, -6]], [-4, -2, -6, -5, -3])]
    for _ in range(100):
        length = rng.randint(1, 80)
        values = [rng.randint(-30, 100) for _ in range(length)]
        p116.append(([values], _sort_array_expected(values)))
    tests["P116"] = p116

    p121 = [([[5, 8, 7, 1]], 12), ([[3, 3, 3, 3, 3]], 9), ([[30, 13, 24, 321]], 0)]
    for _ in range(80):
        values = [rng.randint(-50, 50) for _ in range(rng.randint(1, 100))]
        p121.append(([values], _solution_expected(values)))
    tests["P121"] = p121

    p125 = [(["Hello world!"], ["Hello", "world!"]), (["Hello,world!"], ["Hello,world!"]),
            (["abcdef"], 3), (["a b,c"], ["a", "b,c"]), (["  a   b "], ["a", "b"])]
    for _ in range(80):
        mode = rng.random()
        if mode < 0.5:
            count = rng.randint(1, 60)
            text = " ".join("".join(rng.choice("abcdefghijklmnopqrstuvwxyzABCXYZ!?") for _ in range(rng.randint(1, 10))) for _ in range(count))
            if rng.random() < 0.3:
                text = "  " + text + " "
            expected = text.split()
        elif mode < 0.75:
            count = rng.randint(2, 20)
            text = ",".join("".join(rng.choice("abcdefghijklmnopqrstuvwxyzABCXYZ!?") for _ in range(rng.randint(1, 10))) for _ in range(count))
            expected = text.split(",")
        else:
            count = rng.randint(1, 80)
            text = "".join(rng.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(count))
            expected = sum(ch in "bdfhjlnprtvxz" for ch in text)
        p125.append(([text], expected))
    tests["P125"] = p125

    p131 = [([1], 1), ([4], 0), ([235], 15), ([2468], 0), ([10 ** 30], 1)]
    for _ in range(100):
        n = rng.randint(1, 10 ** 30)
        p131.append(([n], _digits_expected(n)))
    tests["P131"] = p131

    p132 = [(["[[]]"], True), (["[]]]]]]][[[[[]"], False), (["[][]"], False), (["[]"], False),
            (["[[][]]"], True), (["[[]][["], True), (["[][][]"], False)]
    for _ in range(95):
        length = rng.choice((rng.randint(1, 100), rng.randint(250, 350), rng.randint(400, 469)))
        text = "".join("[" if rng.random() < 0.52 else "]" for _ in range(length))
        p132.append(([text], _is_nested_expected(text)))
    tests["P132"] = p132

    p160 = [([["+", "*", "-"], [2, 3, 4, 5]], 9)]
    operators = ["+", "-", "*", "//", "**"]
    for _ in range(100):
        length = rng.randint(2, 9)
        ops = [rng.choice(operators) for _ in range(length - 1)]
        values: list[int] = []
        for index in range(length):
            if index and (ops[index - 1] == "//" or ops[index - 1] == "**"):
                values.append(rng.randint(1, 4 if ops[index - 1] == "**" else 50))
            else:
                values.append(rng.randint(0, 50))
        expression = "".join(f"{value}{operator}" for value, operator in zip(values, ops)) + str(values[-1])
        p160.append(([ops, values], eval(expression, {"__builtins__": {}}, {})))
    tests["P160"] = p160

    return tests


_TESTS = _make_tests()


def _numeric_equal(expected: Any, actual: Any) -> bool:
    if isinstance(actual, bool) or isinstance(actual, (int, float)):
        try:
            return math.isclose(float(expected), float(actual), rel_tol=0.0, abs_tol=1e-6)
        except (OverflowError, TypeError, ValueError):
            return False
    return False


def _result_equal(expected: Any, actual: Any, actual_type: str) -> bool:
    if isinstance(expected, tuple):
        return isinstance(actual, list) and actual_type == "tuple" and len(expected) == len(actual) and all(
            _result_equal(subexpected, subactual, "any") for subexpected, subactual in zip(expected, actual)
        )
    if isinstance(expected, dict):
        return isinstance(actual, dict) and actual == expected
    if isinstance(expected, list):
        return isinstance(actual, list) and actual_type == "list" and actual == expected
    if isinstance(expected, bool) or isinstance(expected, int) or isinstance(expected, float):
        return _numeric_equal(expected, actual)
    return actual == expected


def _run_submission(task_id: str, code: str) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(prefix="function-verifier-") as directory:
        source_path = os.path.join(directory, "submission.py")
        runner_path = os.path.join(directory, "runner.py")
        try:
            with open(source_path, "w", encoding="utf-8", newline="") as source_file:
                source_file.write(code)
            with open(runner_path, "w", encoding="utf-8") as runner_file:
                runner_file.write(_RUNNER)
        except OSError as error:
            return False, f"internal file error: {error}"

        for expected_args, expected_result in _TESTS[task_id]:
            case = json.dumps({"args": expected_args}, separators=(",", ":"), ensure_ascii=False)
            try:
                completed = subprocess.run(
                    [sys.executable, "-I", runner_path, source_path, _FUNCTION_NAMES[task_id]],
                    input=case.encode("utf-8"),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    cwd=directory,
                    timeout=30,
                    env={"PATH": os.environ.get("PATH", ""), "HOME": directory, "PYTHONHASHSEED": "0"},
                )
            except subprocess.TimeoutExpired:
                return False, "submission exceeded the overall 30 second limit"
            except OSError as error:
                return False, f"could not start submission: {error}"

            if completed.returncode != 0:
                return False, f"submission failed with exit code {completed.returncode}"

            try:
                output = completed.stdout.decode("utf-8", errors="replace")
                result_line = next(line for line in output.splitlines() if line.startswith("__VERIFIER_RESULT__"))
                type_line = next(line for line in output.splitlines() if line.startswith("__VERIFIER_TYPE__"))
                actual = json.loads(result_line.removeprefix("__VERIFIER_RESULT__"))
                actual_type = type_line.removeprefix("__VERIFIER_TYPE__")
            except (StopIteration, UnicodeDecodeError, json.JSONDecodeError):
                return False, "submission returned an unusable result"

            if not _result_equal(expected_result, actual, actual_type):
                return False, f"wrong result for arguments {expected_args!r}"

    return True, "all hidden tests passed"


def verify(task_id: str, code: str) -> str:
    """Return ``PASS`` when the submitted function passes the hidden suite."""
    try:
        if task_id not in _TASK_IDS:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"
        ast.parse(code)
    except (SyntaxError, ValueError):
        return "FAIL"
    except Exception:
        return "FAIL"

    try:
        passed, _reason = _run_submission(task_id, code)
    except Exception:
        return "FAIL"
    return "PASS" if passed else "FAIL"
