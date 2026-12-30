from __future__ import annotations

import importlib.util
import io
import json
import os
import random
import resource
import signal
import subprocess
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout


_TASK_IDS = {
    "P015", "P019", "P028", "P035", "P043", "P047", "P053", "P055",
    "P064", "P075", "P077", "P095", "P107", "P111", "P116", "P121",
    "P125", "P131", "P132", "P160",
}

_RUNNER_SOURCE = r'''
import importlib.util
import io
import json
import sys
from contextlib import redirect_stderr, redirect_stdout


def _values_equal(expected, actual, allow_tuple=False):
    if isinstance(expected, bool) or isinstance(actual, bool):
        return isinstance(expected, bool) and isinstance(actual, bool) and expected == actual
    if isinstance(expected, tuple) or (allow_tuple and isinstance(actual, tuple)):
        if not isinstance(actual, tuple):
            return False
        expected = list(expected)
        actual = list(actual)
    elif isinstance(expected, list):
        if not isinstance(actual, list):
            return False
    if isinstance(expected, list) and isinstance(actual, list):
        return len(expected) == len(actual) and all(
            _values_equal(a, b, allow_tuple) for a, b in zip(expected, actual)
        )
    if isinstance(expected, dict) and isinstance(actual, dict):
        return expected.keys() == actual.keys() and all(
            _values_equal(value, actual[key], allow_tuple) for key, value in expected.items()
        )
    try:
        return expected == actual
    except Exception:
        return False


def _run(submission_path, tests_path, result_path):
    tests = json.load(open(tests_path, encoding="utf-8"))
    task_id = tests["task_id"]
    module = None
    function = None
    ok = False
    reason = ""

    try:
        sys.setrecursionlimit(10000)
        spec = importlib.util.spec_from_file_location("submission", submission_path)
        if spec is None or spec.loader is None:
            raise ImportError("could not load submission")
        module = importlib.util.module_from_spec(spec)
        sys.modules["submission"] = module
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            spec.loader.exec_module(module)
        function = getattr(module, tests["function"], None)
        if not callable(function):
            raise AttributeError("missing callable function")

        extra_cases = []
        if task_id == "P095":
            extra_cases = [
                (({"a": 1, 8: 2},), False),
                (({"a": 1, None: 2},), False),
                (({8: 2},), False),
                (({None: 2},), False),
            ]
        for arguments, expected in tests["cases"] + extra_cases:
            try:
                actual = function(*arguments)
            except BaseException as exc:
                raise type(exc)(f"{arguments!r}: {exc}") from exc
            if task_id in {"P043", "P095", "P132"} and not isinstance(actual, bool):
                raise TypeError("function did not return a bool")
            if task_id == "P107" and not isinstance(actual, tuple):
                raise TypeError("function did not return a tuple")
            if not _values_equal(expected, actual, task_id == "P107"):
                raise ValueError(f"incorrect result for {arguments!r}: {actual!r} != {expected!r}")
        ok = True
    except BaseException as exc:
        ok = False
        reason = f"{type(exc).__name__}: {exc}"

    with open(result_path, "w", encoding="utf-8") as result_file:
        json.dump({"ok": ok, "reason": reason}, result_file)


if __name__ == "__main__":
    _run(sys.argv[1], sys.argv[2], sys.argv[3])
'''


def _reference_bracket_result(text: str) -> bool:
    for index, character in enumerate(text):
        if character == "]":
            continue
        depth = maximum_depth = 0
        for closing in text[index:]:
            if closing == "[":
                depth += 1
            else:
                depth -= 1
            maximum_depth = max(maximum_depth, depth)
            if depth == 0:
                if maximum_depth >= 2:
                    return True
                break
    return False


def _fibonacci(n: int) -> int:
    values = [0, 1]
    for _ in range(2, n + 1):
        values.append(values[-1] + values[-2])
    return values[n]


def _evaluate_algebra(operators: list[str], operands: list[int]) -> int:
    def parse_operand(position):
        return operands[position], position

    def parse_power(position):
        left, position = parse_operand(position)
        if position < len(operators) and operators[position] == "**":
            right, position = parse_power(position + 1)
            return left ** right, position
        return left, position

    def parse_term(position):
        left, position = parse_power(position)
        while position < len(operators) and operators[position] in {"*", "//"}:
            right, next_position = parse_power(position + 1)
            if operators[position] == "*":
                left *= right
            else:
                if right == 0:
                    raise ZeroDivisionError
                quotient = left // right
                remainder = left - quotient * right
                if remainder != 0 and (remainder < 0) != (right < 0):
                    quotient += 1
                left = quotient
            position = next_position
        return left, position

    def parse_expression(position):
        left, position = parse_term(position)
        while position < len(operators) and operators[position] in {"+", "-"}:
            right, next_position = parse_term(position + 1)
            left = left + right if operators[position] == "+" else left - right
            position = next_position
        return left, position

    result, final_position = parse_expression(0)
    if final_position != len(operands) - 1:
        raise ValueError("invalid algebra expression")
    return result


def _build_tests(task_id: str) -> dict:
    if task_id == "P015":
        cases = [((n,), " ".join(str(i) for i in range(n + 1))) for n in range(41)]
    elif task_id == "P019":
        words = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
        cases = []
        cases.append((("",), ""))
        for word in words:
            cases.append(((word,), word))
        cases.extend([
            (("three one five",), "one three five"),
            (("nine eight seven six five four three two one zero",), " ".join(words)),
            (("one three one",), "one one three"),
            (("  four   two ",), "two four"),
        ])
        rng = random.Random(19)
        for _ in range(100):
            selected = [rng.choice(words) for _ in range(rng.randrange(12))]
            cases.append(((" ".join(selected),), " ".join(sorted(selected, key=words.index))))
    elif task_id == "P028":
        cases = [((items,), "".join(items)) for items in
                 ([], ["a"], ["a", "b"], ["x", "", "y"], ["abc", "def", "ghi"])]
        cases.append((([""],), ""))
        cases.append(((["a", "b"] * 80,), "ab" * 80))
    elif task_id == "P035":
        cases = [(([item],), item) for item in [-10, 0, 7]]
        samples = [
            [1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
            [-3, -2, -1], [0, -1, 1], [10, 10, 10],
        ]
        cases.extend(((sample,), max(sample)) for sample in samples)
        rng = random.Random(35)
        for _ in range(100):
            sample = [rng.randrange(-1000, 1001) for _ in range(rng.randrange(1, 20))]
            cases.append(((sample,), max(sample)))
    elif task_id == "P043":
        cases = [
            (([1, 3, 5, 0],), False), (([1, 3, -2, 1],), False),
            (([1, 2, 3, 7],), False), (([2, 4, -5, 3, 5, 7],), True),
            (([1],), False), (([0],), False), (([0, 0],), True),
            (([2, 2, -2],), True), (([1, -1, 2],), True),
        ]
        rng = random.Random(43)
        for _ in range(100):
            sample = [rng.randrange(-10, 11) for _ in range(rng.randrange(1, 12))]
            seen = set()
            expected = False
            for value in sample:
                if -value in seen:
                    expected = True
                    break
                seen.add(value)
            cases.append(((sample,), expected))
    elif task_id == "P047":
        cases = [
            (([3],), 3), (([3, 1, 2, 4, 5],), 3),
            (([-10, 4, 6, 1000, 10, 20],), 8.0), (([1, 2],), 1.5),
            (([-2, -1],), -1.5), (([0, 0],), 0.0),
        ]
        rng = random.Random(47)
        for size in range(1, 31):
            sample = [rng.randrange(-100, 101) for _ in range(size)]
            ordered = sorted(sample)
            expected = ordered[size // 2] if size % 2 else (ordered[size // 2 - 1] + ordered[size // 2]) / 2
            cases.append(((sample,), expected))
        cases.extend(((([1.0, 2.0, 4.5],), 2.0), (([1, 2.5],), 1.75)))
    elif task_id == "P053":
        cases = [((2, 3), 5), ((5, 7), 12), ((0, 0), 0), ((-3, 4), 1), ((-3, -4), -7)]
        rng = random.Random(53)
        for _ in range(50):
            x, y = rng.randrange(-10**12, 10**12), rng.randrange(-10**12, 10**12)
            cases.append(((x, y), x + y))
    elif task_id == "P055":
        cases = [((n,), _fibonacci(n)) for n in range(81)]
        cases.extend([((90,), _fibonacci(90)), ((200,), _fibonacci(200))])
    elif task_id == "P064":
        cases = [
            (("abcde",), 2), (("ACEDY",), 3), (("hello",), 2), (("world",), 1),
            (("amazing",), 3), (("YET",), 1), (("system",), 1), (("analysis",), 3),
            (("",), 0), (("bcdfg",), 0), (("aeiouy",), 6), (("AEIOUY",), 6),
            (("aeiouYz",), 5), (("y",), 1), (("Y",), 1), (("aye",), 2),
            (("bYb",), 0), (("a!e?",), 2), (("ZzY",), 1),
        ]
    elif task_id == "P075":
        expected = []
        for value in range(1, 100):
            remaining = value
            factors = 0
            divisor = 2
            while divisor * divisor <= remaining:
                while remaining % divisor == 0:
                    remaining //= divisor
                    factors += 1
                divisor += 1
            if remaining > 1:
                factors += 1
            expected.append(((value,), factors == 3))
        cases = expected
    elif task_id == "P077":
        cases = []
        for value in range(-101, 101):
            root = round(abs(value) ** (1 / 3))
            cube = False
            for candidate in (root - 2, root - 1, root, root + 1, root + 2):
                if candidate ** 3 == abs(value):
                    cube = True
            cases.append(((value,), cube))
        for root in [500, 1000, 12345]:
            cube = root ** 3
            cases.extend([((cube,), True), ((-cube,), True), ((cube + 1,), False), ((cube - 1,), False)])
    elif task_id == "P095":
        cases = [
            (({},), False), (({"a": 1},), True), (({"A": 1},), True),
            (({"a": 1, "b": 2},), True), (({"A": 1, "B": 2},), True),
            (({"a": 1, "A": 2},), False),
            (({"Name": "John"},), False), (({"a1": 1},), True),
            (({"A1": 1},), True), (({"": 1},), False), (({"_": 1},), False),
        ]
    elif task_id == "P107":
        palindromes = [value for value in range(1, 1001) if str(value) == str(value)[::-1]]

        def counts(n):
            selected = [value for value in palindromes if value <= n]
            return (sum(value % 2 == 0 for value in selected), sum(value % 2 == 1 for value in selected))

        cases = [((n,), counts(n)) for n in [1, 2, 3, 9, 10, 11, 12, 21, 22, 100, 101, 110, 111, 123, 987, 999, 1000]]
    elif task_id == "P111":
        cases = [
            (("",), {}), (("a",), {"a": 1}), (("a b c",), {"a": 1, "b": 1, "c": 1}),
            (("a b b a",), {"a": 2, "b": 2}), (("a b c a b",), {"a": 2, "b": 2}),
            (("b b b b a",), {"b": 4}), (("   ",), {}), (("z z a",), {"z": 2}),
        ]
    elif task_id == "P116":
        cases = [
            (([1, 5, 2, 3, 4],), [1, 2, 4, 3, 5]),
            (([1, 0, 2, 3, 4],), [0, 1, 2, 4, 3]),
            (([],), []), (([7],), [7]), (([0, 1, 2, 3],), [0, 1, 2, 3]),
        ]
        rng = random.Random(116)
        for _ in range(80):
            sample = [rng.randrange(0, 65) for _ in range(rng.randrange(1, 15))]
            cases.append(((sample,), sorted(sample, key=lambda value: (bin(value).count("1"), value))))
        for sample in [[-6, -5, -4, -3, -2], [-1, -2, -3], [3, -3, 5, -5]]:
            cases.append(((sample,), sorted(sample, key=lambda value: (str(bin(value)).count("1"), value))))
    elif task_id == "P121":
        cases = [
            (([5, 8, 7, 1],), 12), (([3, 3, 3, 3, 3],), 9), (([30, 13, 24, 321],), 0),
            (([1],), 1), (([2],), 0), (([-1, -2, -3, -4],), -4), (([0, 0, 0],), 0),
        ]
        rng = random.Random(121)
        for _ in range(80):
            sample = [rng.randrange(-50, 51) for _ in range(rng.randrange(1, 20))]
            cases.append(((sample,), sum(value for index, value in enumerate(sample) if index % 2 == 0 and value % 2 != 0)))
    elif task_id == "P125":
        cases = [
            (("Hello world!",), ["Hello", "world!"]), (("Hello,world!",), ["Hello", "world!"]),
            (("abcdef",), 3), (("",), 0), ((",",), ["", ""]),
            (("a,b,c",), ["a", "b", "c"]), (("a b,c",), ["a", "b,c"]),
            (("a\tb\nc",), ["a", "b", "c"]), (("b d f h",), ["b", "d", "f", "h"]),
            (("a c e",), ["a", "c", "e"]),
            (("A C E",), ["A", "C", "E"]), (("Hello, world",), ["Hello,", "world"]),
        ]
    elif task_id == "P131":
        cases = [
            ((1,), 1), ((4,), 0), ((235,), 15), ((2468,), 0), ((13579,), 945),
            ((10,), 1), ((20,), 0), ((9,), 9), ((100,), 1), ((123456789,), 945),
        ]
        rng = random.Random(131)
        for _ in range(50):
            value = rng.randrange(1, 10**9)
            product = 1
            found = False
            for character in str(value):
                digit = int(character)
                if digit % 2:
                    product *= digit
                    found = True
            cases.append(((value,), product if found else 0))
    elif task_id == "P132":
        cases = []
        for length in range(13):
            for mask in range(1 << length):
                text = "".join("[" if mask & (1 << bit) else "]" for bit in range(length))
                cases.append(((text,), _reference_bracket_result(text)))
    elif task_id == "P160":
        fixed = [
            ((["+"], [2, 3]), 5), ((["-"], [5, 3]), 2), ((["*"], [2, 3]), 6),
            ((["//"], [7, 2]), 3), ((["**"], [2, 5]), 32), ((["+"], [0, 0]), 0),
            ((["*", "//"], [3, 4, 2]), 6), ((["+", "-"], [1, 2, 3]), 0),
            ((["+", "*"], [2, 3, 4]), 14),
            ((["-", "*"], [10, 2, 3]), 4), ((["+", "**"], [2, 3, 2]), 11),
            ((["**", "+"], [2, 3, 2]), 10), ((["**", "**"], [2, 2, 2]), 16),
            ((["+", "*", "-", "//"], [2, 3, 4, 5, 2]), 12),
        ]
        cases = fixed
        rng = random.Random(160)
        for _ in range(80):
            size = rng.randrange(2, 6)
            operators = []
            for _ in range(size - 1):
                if "**" in operators:
                    choices = ["+", "-", "*", "//"]
                else:
                    choices = ["+", "-", "*", "//", "**"]
                operators.append(rng.choice(choices))
            operands = [rng.randrange(0, 8) for _ in range(size)]
            if "//" in operators:
                positions = [index for index, operator in enumerate(operators) if operator == "//"]
                for position in positions:
                    if operands[position + 1] == 0:
                        operands[position + 1] = rng.randrange(1, 8)
                    if position + 2 < len(operands) and operands[position + 2] == 0 and position + 1 in positions:
                        operands[position + 2] = rng.randrange(1, 8)
            try:
                expected = _evaluate_algebra(operators, operands)
            except ZeroDivisionError:
                continue
            cases.append(((operators, operands), expected))
    else:
        cases = []

    return {"task_id": task_id, "function": task_function_name(task_id), "cases": cases}


def task_function_name(task_id: str) -> str:
    names = {
        "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
        "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
        "P053": "add", "P055": "fib", "P064": "vowels_count",
        "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
        "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
        "P121": "solution", "P125": "split_words", "P131": "digits",
        "P132": "is_nested", "P160": "do_algebra",
    }
    return names.get(task_id, "")


def _set_limits() -> None:
    limit = 512 * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    resource.setrlimit(resource.RLIMIT_CPU, (6, 7))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 * 1024 * 1024, 2 * 1024 * 1024))


def _run_submission(submission_path: str, tests_path: str, result_path: str, directory: str) -> tuple[bool, str]:
    with tempfile.TemporaryFile(mode="w+b", dir=directory) as output_file:
        process = subprocess.Popen(
            [sys.executable, "-I", "-u", "-c", _RUNNER_SOURCE, submission_path, tests_path, result_path],
            cwd=directory,
            stdin=subprocess.DEVNULL,
            stdout=output_file,
            stderr=output_file,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"},
            preexec_fn=_set_limits,
            start_new_session=True,
            close_fds=True,
        )
        try:
            return_code = process.wait(timeout=8.0)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=2.0)
            return False, "timeout"
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        if return_code != 0:
            output_file.seek(0)
            return False, f"exit code {return_code}: {output_file.read(2000)!r}"
        try:
            with open(result_path, encoding="utf-8") as result_file:
                result = json.load(result_file)
        except (OSError, ValueError, TypeError):
            output_file.seek(0)
            return False, "runner did not produce a result"
        return bool(result.get("ok")), str(result.get("reason", ""))


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in _TASK_IDS or not isinstance(code, str) or not code.strip():
            return "FAIL"
        tests = _build_tests(task_id)
        if not tests["function"] or not tests["cases"]:
            return "FAIL"
        with tempfile.TemporaryDirectory(prefix="function-verifier-") as directory:
            submission_path = os.path.join(directory, "submission.py")
            tests_path = os.path.join(directory, "tests.json")
            result_path = os.path.join(directory, "result.json")
            with open(submission_path, "w", encoding="utf-8") as submission_file:
                submission_file.write(code)
            with open(tests_path, "w", encoding="utf-8") as tests_file:
                json.dump(tests, tests_file, separators=(",", ":"), ensure_ascii=True)
            passed, _ = _run_submission(submission_path, tests_path, result_path, directory)
            return "PASS" if passed else "FAIL"
    except Exception:
        return "FAIL"
