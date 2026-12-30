import json
import os
import math
import signal
import subprocess
import sys
import tempfile
import threading


RUNNER_SOURCE = r'''
import os
import json
import signal
import sys


def canonical(value):
    if value is None:
        return {"kind": "none"}
    if isinstance(value, bool):
        return {"kind": "number", "value": int(value)}
    if isinstance(value, int):
        return {"kind": "number", "value": value}
    if isinstance(value, float):
        return {"kind": "number", "value": value}
    if isinstance(value, str):
        return {"kind": "string", "value": value}
    if isinstance(value, list):
        return {"kind": "list", "value": [canonical(item) for item in value]}
    if isinstance(value, tuple):
        return {"kind": "tuple", "value": [canonical(item) for item in value]}
    if isinstance(value, dict):
        items = []
        for key, item in value.items():
            key_value = canonical(key)
            if key_value["kind"] not in ("number", "string"):
                raise TypeError("unhashable or unsupported dictionary key")
            items.append((key_value, canonical(item)))
        items.sort(key=lambda pair: json.dumps(pair[0], sort_keys=True, default=str))
        return {"kind": "dict", "value": items}
    module = type(value).__module__.split(".", 1)[0]
    if module == "numpy" and hasattr(value, "item"):
        return canonical(value.item())
    raise TypeError("unsupported return type")


class Timeout(Exception):
    pass


def timeout_handler(signum, frame):
    raise Timeout()


def main():
    result_fd = int(os.environ["RESULT_FD"])
    try:
        request = json.load(sys.stdin)
    except Exception:
        response = {"status": "crash", "detail": "invalid runner request", "results": []}
        os.write(result_fd, json.dumps(response).encode("utf-8"))
        return

    namespace = {"__name__": "__submission__", "__file__": "<submission>"}
    status = "ok"
    detail = ""
    results = []
    try:
        try:
            exec(compile(request["code"], "<submission>", "exec"), namespace)
        except BaseException as exc:
            status = "crash"
            detail = f"{type(exc).__name__}: {exc}"
            results = []
        else:
            target = namespace.get(request["function"])
            if target is None:
                status = "crash"
                detail = "missing function"
                results = []
            else:
                for arguments in request["cases"]:
                    case_status = "ok"
                    case_detail = ""
                    try:
                        signal.signal(signal.SIGALRM, timeout_handler)
                        signal.setitimer(signal.ITIMER_REAL, request["seconds_per_case"])
                        value = target(*arguments)
                        signal.setitimer(signal.ITIMER_REAL, 0)
                        results.append({"status": "ok", "value": canonical(value)})
                    except Timeout:
                        case_status = "timeout"
                        case_detail = "time limit exceeded"
                        results.append({"status": case_status, "detail": case_detail})
                    except BaseException as exc:
                        case_status = "error"
                        case_detail = f"{type(exc).__name__}: {exc}"
                        results.append({"status": case_status, "detail": case_detail})
                    finally:
                        try:
                            signal.setitimer(signal.ITIMER_REAL, 0)
                        except Exception:
                            pass
    except BaseException as exc:
        status = "crash"
        detail = f"harness error: {type(exc).__name__}: {exc}"
        results = []

    encoded = json.dumps({"status": status, "detail": detail, "results": results},
                         ensure_ascii=True, allow_nan=True).encode("utf-8")
    os.write(result_fd, encoded)
    os.close(result_fd)


main()
'''


SECONDS_PER_CASE = 4.0
TOTAL_SECONDS = 29.0
TOLERANCE = 1e-6
FUNCTION_NAMES = {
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


def _ramp(limit):
    return list(range(limit + 1))


def _fib(n):
    if n is False:
        return 0
    if n is True:
        return 1
    previous, current = 0, 1
    for _ in range(n):
        previous, current = current, previous + current
    return previous


def _vowels(s):
    return sum(letter in "aeiouAEIOU" for letter in s) + (
        1 if s and s[-1].lower() == "y" else 0
    )


def _is_multiply_prime(a):
    if a < 1:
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


def _palindrome_counts(n):
    even = 0
    odd = 0
    for number in range(1, n + 1):
        if str(number) == str(number)[::-1]:
            if number % 2:
                odd += 1
            else:
                even += 1
    return (even, odd)


def _pairs_sum_to_zero(numbers):
    seen = set()
    for number in numbers:
        if -number in seen:
            return True
        seen.add(number)
    return False


def _check_dict_case(mapping):
    if not mapping:
        return False
    keys = list(mapping)
    if not all(isinstance(key, str) for key in keys):
        return False
    return all(key.islower() for key in keys) or all(key.isupper() for key in keys)


def _histogram(text):
    counts = {}
    for token in text.split():
        counts[token] = counts.get(token, 0) + 1
    if not counts:
        return {}
    highest = max(counts.values())
    return {token: count for token, count in counts.items() if count == highest}


def _solution(numbers):
    return sum(number for index, number in enumerate(numbers)
               if index % 2 == 0 and number % 2)


def _split_words(text):
    if any(character.isspace() for character in text):
        return text.split()
    if "," in text:
        return text.split(",")
    return sum(character.islower() and (ord(character) - ord("a")) % 2 == 1
               for character in text)


def _digits(n):
    product = 1
    for character in str(n):
        digit = int(character)
        if digit % 2:
            product *= digit
    return 0 if product == 1 and all(int(character) % 2 == 0 for character in str(n)) else product


def _integer_cube_root(n):
    if n < 2:
        return n
    root = int(round(n ** (1.0 / 3.0)))
    while root ** 3 > n:
        root -= 1
    while (root + 1) ** 3 <= n:
        root += 1
    return root


def _is_cube(a):
    magnitude = abs(a)
    root = _integer_cube_root(magnitude)
    return root ** 3 == magnitude


def _sort_array(arr):
    return sorted(arr, key=lambda number: (bin(abs(number)).count("1"), number))


def _is_nested(text):
    depth = 0
    for bracket in text:
        if bracket == "[":
            depth += 1
        elif bracket == "]":
            if depth >= 2:
                return True
            depth = max(0, depth - 1)
    return False


def _median(items):
    ordered = sorted(items)
    size = len(ordered)
    middle = size // 2
    if size % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def _algebra(operators, operands):
    values = list(operands)
    pending = list(operators)
    for index in range(len(pending) - 1, -1, -1):
        if pending[index] == "**":
            values[index] = values[index] ** values[index + 1]
            del values[index + 1]
            del pending[index]
    for index in range(len(pending) - 1, -1, -1):
        if pending[index] in ("*", "//"):
            if pending[index] == "*":
                values[index] = values[index] * values[index + 1]
            else:
                values[index] = values[index] // values[index + 1]
            del values[index + 1]
            del pending[index]
    result = values[0]
    for operator, value in zip(pending, values[1:]):
        result = result + value if operator == "+" else result - value
    return result


def _test_data():
    data = {}
    expected = {}

    cases = [(n,) for n in [0, 1, 2, 5, 9, 20, 43, 137, 999_999, 1_000_000]]
    expected["P015"] = [(" ".join(str(index) for index in range(arguments[0] + 1)))
                        for arguments in cases]
    data["P015"] = cases

    words = [
        "", "one", "nine zero", "three one five", "two two three three four five six",
        "nine eight seven six five four three two one zero",
    ]
    for _ in range(14):
        size = 60
        words.append(" ".join(["zero", "one", "two", "three", "four", "five",
                               "six", "seven", "eight", "nine"][index % 10]
                              for index in range(size, 0, -1)))
    cases = [(word,) for word in words]
    expected["P019"] = [(" ".join(sorted(arguments[0].split(),
                                           key="zero one two three four five six seven eight nine".index)))
                        for arguments in cases]
    data["P019"] = cases

    cases = [([],), (["a"],), (["a", "b", "c"],),
             (["", "x", "", "yz"],), (["abc"] * 5000,)]
    expected["P028"] = ["".join(arguments[0]) for arguments in cases]
    data["P028"] = cases

    maximum_cases = [
        [1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10], [0], [-4],
        [1.0, 1.1, -2.5], [-1.5, -1.25, -3.75], [2, 2.5, 2.25],
    ]
    for _ in range(30):
        size = 250
        maximum_cases.append([(index * 7 % 101 - 50) / 3.0 for index in range(size)])
    cases = [(case,) for case in maximum_cases]
    expected["P035"] = [max(arguments[0]) for arguments in cases]
    data["P035"] = cases

    cases = [
        ([1, 3, 5, 0],), ([1, 3, -2, 1],), ([1, 2, 3, 7],),
        ([2, 4, -5, 3, 5, 7],), ([1],), ([],), ([0, 0],), ([0],),
        ([-5, 5],), ([-5, 0, 5],), ([0, 1, 0],), ([3, -3, 3, -3],),
    ]
    expected["P043"] = [_pairs_sum_to_zero(arguments[0]) for arguments in cases]
    data["P043"] = cases

    median_cases = [
        [3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1], [2, 1],
        [1, 2, 3, 4], [1.0, 2.0, 3.5], [-2.5, -1.0, 3.25, 7.5],
    ]
    for _ in range(30):
        median_cases.append([(index * 13 % 1000 - 500) / 7.0 for index in range(251)])
    cases = [(case,) for case in median_cases]
    expected["P047"] = [_median(arguments[0]) for arguments in cases]
    data["P047"] = cases

    cases = [
        (2, 3), (5, 7), (0, 0), (False, False), (True, True),
        (10**29, -(10**29 - 1)), (999999999999999999999999999999, 1),
    ]
    expected["P053"] = [arguments[0] + arguments[1] for arguments in cases]
    data["P053"] = cases

    fib_cases = [(n,) for n in range(0, 87)]
    fib_cases.extend([(False,), (True,)])
    expected["P055"] = [_fib(arguments[0]) for arguments in fib_cases]
    data["P055"] = fib_cases

    vowel_cases = [
        "", "a", "y", "Y", "abcde", "ACEDY", "bcdfg", "aaaaY", "aeiou",
        "AEIOUY", "xy", "python", "RHYTHM",
    ]
    for _ in range(30):
        size = 500
        vowel_cases.append("".join("aeiouy"[index % 6].upper() if index % 4 == 0
                                   else "aeiouy"[index % 6] for index in range(size)))
    cases = [(case,) for case in vowel_cases]
    expected["P064"] = [_vowels(arguments[0]) for arguments in cases]
    data["P064"] = cases

    cases = [(a,) for a in range(-32, 100)]
    expected["P075"] = [_is_multiply_prime(arguments[0]) for arguments in cases]
    data["P075"] = cases

    cube_cases = []
    for root in range(-35, 36):
        cube_cases.append((root ** 3,))
    for root in range(1, 20):
        cube_cases.append((root ** 3 + 1,))
        cube_cases.append((-(root ** 3) - 1,))
    large_roots = [10, 12345, 1000000, 99999999, 100000000, 215443469, 215443470]
    for root in large_roots:
        cube_cases.append((root ** 3,))
        cube_cases.append((-root ** 3,))
        cube_cases.append((root ** 3 + 1,))
        cube_cases.append((-root ** 3 - 1,))
    expected["P077"] = [_is_cube(arguments[0]) for arguments in cube_cases]
    data["P077"] = cube_cases

    cases = [
        ({"a": 1, "b": 2},), ({"A": 1, "B": 2},), ({},),
        ({"a": 1, "A": 2},), ({"a": 1, "b": 2, "C": 3},),
        ({"Name": 1},), ({"STATE": "NC", "ZIP": "12345"},),
        ({"1": 1},), ({"": 1},), ({"a1": 1, "b": 2},), ({"first_name": 1, "x": 2},),
        ({"or$50,00ange": 1},), ({"a": 1, 8: 2},), ({"a": 1, None: 2},),
        ({"2019": 1, "8": 2},), ({"_a": 1, "_b": 2},),
    ]
    expected["P095"] = [_check_dict_case(arguments[0]) for arguments in cases]
    data["P095"] = cases

    cases = [(n,) for n in [1, 2, 3, 4, 9, 10, 11, 12, 20, 99, 100, 101, 500, 999, 1000]]
    expected["P107"] = [_palindrome_counts(arguments[0]) for arguments in cases]
    data["P107"] = cases

    cases = [
        ("",), ("a b c",), ("a b b a",), ("a b c a b",), ("b b b b a",),
        ("a",), ("a  b",), (" a",), ("a  b ",), (" p r",), ("h  i j j   k l  m  o o  ",),
        ("  ",), ("z z y y x x w w",), ("a a a b b c c c",),
    ]
    expected["P111"] = [_histogram(arguments[0]) for arguments in cases]
    data["P111"] = cases

    cases = [
        ([1, 5, 2, 3, 4],), ([1, 0, 2, 3, 4],), ([],), ([0],), ([1],),
        ([-2, -3, -4, -5, -6],), ([0, 1, 2, 3, 4, 5, 6, 7, 8],),
        ([31, 15, 7, 3, 1],), ([1000, 999, 1023],),
    ]
    expected["P116"] = [_sort_array(arguments[0]) for arguments in cases]
    data["P116"] = cases

    solution_cases = [([5, 8, 7, 1],), ([3, 3, 3, 3, 3],), ([30, 13, 24, 321],), ([1],)]
    for _ in range(30):
        solution_cases.append(([index * 11 % 101 - 50 for index in range(501)],))
    expected["P121"] = [_solution(arguments[0]) for arguments in solution_cases]
    data["P121"] = solution_cases

    split_cases = [
        ("",), ("Hello world!",), ("Hello,world!",), ("abcdef",), ("abcde",),
        ("a b  c   d",), ("  leading",), ("trailing  ",), ("many\nnewlines\nhere",),
        ("comma,separated",), ("one,two,three",), ("no whitespace",),
        ("abcdefg",), ("zzz",), ("hello,  world",),
    ]
    expected["P125"] = [_split_words(arguments[0]) for arguments in split_cases]
    data["P125"] = split_cases

    cases = [(n,) for n in [1, 2, 3, 4, 5, 10, 12, 235, 246, 999, 123456]]
    expected["P131"] = [_digits(arguments[0]) for arguments in cases]
    data["P131"] = cases

    nested_cases = ["", "[]", "][", "[[]]", "[][]", "[][][]", "[[][][", "[[]][["]
    nested_cases.extend("[]" * 234 + "[")
    nested_cases.extend("[" + "[]" * 234)
    nested_cases.extend("[][]" * 117)
    nested_cases.extend("[[]" + "[]" * 233 + "]")
    cases = [(case,) for case in nested_cases]
    expected["P132"] = [_is_nested(arguments[0]) for arguments in cases]
    data["P132"] = cases

    algebra_cases = [
        (["+", "*", "-"], [2, 3, 4, 5]),
        (["+", "+"], [0, 0, 0]),
        (["//"], [10, 3]),
        (["//", "//"], [100, 7, 3]),
        (["**"], [2, 10]),
        (["**", "**"], [2, 3, 2]),
        (["-", "*", "+"], [20, 3, 4, 5]),
        (["+", "//", "*"], [5, 17, 3, 4]),
        (["*", "**"], [2, 3, 2]),
        (["+", "*", "//"], [1, 2, 3, 2]),
    ]
    expected["P160"] = [_algebra(arguments[0], arguments[1]) for arguments in algebra_cases]
    data["P160"] = algebra_cases
    return data


def _decode_canonical(value):
    if not isinstance(value, dict) or "kind" not in value:
        raise ValueError("invalid result")
    kind = value["kind"]
    if kind == "none":
        return None
    if kind == "number":
        number = value["value"]
        if isinstance(number, int):
            return number
        return float(number)
    if kind == "string":
        return value["value"]
    if kind in ("list", "tuple"):
        decoded = [_decode_canonical(item) for item in value["value"]]
        return decoded if kind == "list" else tuple(decoded)
    if kind == "dict":
        return {_decode_canonical(key): _decode_canonical(item)
                for key, item in value["value"]}
    raise ValueError("invalid result")


def _numeric_equal(expected, actual):
    if isinstance(expected, float) or isinstance(actual, float):
        try:
            difference = abs(float(expected) - float(actual))
        except (TypeError, ValueError, OverflowError):
            return False
        return math.isfinite(difference) and difference <= TOLERANCE
    return expected == actual


def _canonical_equal(expected, actual):
    if expected is None or actual is None:
        return expected is actual
    if isinstance(expected, (bool, int, float)) and isinstance(actual, (bool, int, float)):
        return _numeric_equal(expected, actual)
    if isinstance(expected, (bool, int, float)) or isinstance(actual, (bool, int, float)):
        return False
    if isinstance(expected, str) or isinstance(actual, str):
        return type(expected) is str and type(actual) is str and expected == actual
    if isinstance(expected, dict) or isinstance(actual, dict):
        return (isinstance(expected, dict) and isinstance(actual, dict)
                and expected.keys() == actual.keys()
                and all(_canonical_equal(expected[key], actual[key]) for key in expected))
    if isinstance(expected, tuple) or isinstance(actual, tuple):
        return (isinstance(expected, tuple) and isinstance(actual, tuple)
                and len(expected) == len(actual)
                and all(_canonical_equal(left, right) for left, right in zip(expected, actual)))
    if isinstance(expected, list) or isinstance(actual, list):
        return (isinstance(expected, list) and isinstance(actual, list)
                and len(expected) == len(actual)
                and all(_canonical_equal(left, right) for left, right in zip(expected, actual)))
    return expected == actual


def _read_results(stream):
    chunks = []
    while True:
        chunk = stream.read(65536)
        if not chunk:
            break
        chunks.append(chunk)
    return b"".join(chunks)


def verify(task_id: str, code: str) -> str:
    try:
        test_cases = _test_data()[task_id]
    except (KeyError, TypeError):
        return "FAIL"
    if not isinstance(code, str):
        return "FAIL"

    cases = [arguments for arguments, _ in test_cases]
    request = {"code": code, "function": FUNCTION_NAMES[task_id], "cases": cases,
               "seconds_per_case": SECONDS_PER_CASE}
    with tempfile.TemporaryDirectory(prefix="function-verifier-") as directory:
        runner_path = os.path.join(directory, "runner.py")
        with open(runner_path, "w", encoding="utf-8") as runner_file:
            runner_file.write(RUNNER_SOURCE)
        result_read, result_write = os.pipe()
        process = None
        reader = None
        payload = None
        timed_out = False
        try:
            process = subprocess.Popen(
                [sys.executable, "-I", runner_path],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=directory,
                env={**os.environ, "RESULT_FD": str(result_write),
                     "PYTHONHASHSEED": "0"},
                pass_fds=(result_write,),
            )
            os.close(result_write)
            result_write = None
            payload_box = []
            def read_thread():
                stream = os.fdopen(result_read, "rb")
                try:
                    payload_box.append(_read_results(stream))
                finally:
                    stream.close()
            reader = threading.Thread(target=read_thread)
            reader.start()
            try:
                process.communicate(json.dumps(request).encode("utf-8"), timeout=TOTAL_SECONDS)
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.communicate()
            reader.join(timeout=1.0)
            payload = payload_box[0] if payload_box else None
            if payload is None:
                return "FAIL"
            try:
                response = json.loads(payload)
            except (UnicodeDecodeError, json.JSONDecodeError):
                return "FAIL"
            if timed_out:
                return "FAIL"
            if response.get("status") != "ok":
                return "FAIL"
            results = response.get("results")
            if not isinstance(results, list) or len(results) != len(cases):
                return "FAIL"
            for (_, expected), result in zip(test_cases, results):
                if result.get("status") != "ok" or "value" not in result:
                    return "FAIL"
                if not _canonical_equal(expected, _decode_canonical(result["value"])):
                    return "FAIL"
            return "PASS"
        except Exception:
            return "FAIL"
        finally:
            if result_write is not None:
                try:
                    os.close(result_write)
                except OSError:
                    pass
            if process is not None and process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            if reader is not None:
                reader.join(timeout=0.2)


def main():
    if len(sys.argv) == 3:
        print(verify(sys.argv[1], sys.argv[2]))


if __name__ == "__main__":
    main()
