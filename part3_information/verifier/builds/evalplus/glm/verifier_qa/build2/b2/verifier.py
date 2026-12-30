import json
import os
import resource
import signal
import sys
import subprocess
import tempfile


_TIME_LIMIT_SECONDS = 4
_PROCESS_LIMIT_SECONDS = 12
_RUNNER = r'''
import json
import os
import numbers
import signal
import sys


class _Timeout(BaseException):
    pass


def _alarm_handler(signum, frame):
    raise _Timeout()


_setitimer = signal.setitimer
_signal = signal.signal


def _convert(value):
    if value is None or isinstance(value, str):
        return value
    if isinstance(value, bool):
        return value
    try:
        import numpy as np
    except ImportError:
        pass
    else:
        if isinstance(value, np.generic):
            value = value.item()
    if isinstance(value, tuple):
        return {"__type__": "tuple", "value": [_convert(item) for item in value]}
    if isinstance(value, list):
        return {"__type__": "list", "value": [_convert(item) for item in value]}
    if isinstance(value, dict):
        return {"__type__": "dict", "value": [[str(key), _convert(item)] for key, item in value.items()]}
    if isinstance(value, numbers.Integral):
        return int(value)
    if isinstance(value, numbers.Real):
        return float(value)
    raise TypeError("unsupported return type")


def _main():
    _signal(signal.SIGALRM, _alarm_handler)
    protocol = json.loads(sys.stdin.buffer.read())
    entry_name = protocol["entry"]
    namespace = {}
    outcome = {"results": [], "error": None}

    def emit():
        descriptor = int(os.environ["VERIFIER_RESULT_FD"])
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(outcome, stream, allow_nan=False)

    _setitimer(signal.ITIMER_REAL, 4.0)
    try:
        exec(compile(protocol["code"], "<submission>", "exec"), namespace)
    except _Timeout:
        outcome["error"] = "timeout while defining code"
        emit()
        return
    except BaseException as exc:
        outcome["error"] = "{}: {}".format(type(exc).__name__, exc)
        emit()
        return

    function = namespace.get(entry_name)
    if not callable(function):
        outcome["error"] = "missing function"
        emit()
        return

    _signal(signal.SIGALRM, _alarm_handler)

    for case in protocol["cases"]:
        _setitimer(signal.ITIMER_REAL, 4.0)
        try:
            result = function(*case["args"])
            _setitimer(signal.ITIMER_REAL, 0)
            converted = _convert(result)
            outcome["results"].append({"value": converted})
        except _Timeout:
            outcome["results"].append({"error": "timeout"})
            break
        except BaseException as exc:
            _setitimer(signal.ITIMER_REAL, 0)
            outcome["results"].append({"error": "{}: {}".format(type(exc).__name__, exc)})

    try:
        emit()
    except (TypeError, ValueError):
        with os.fdopen(int(os.environ["VERIFIER_RESULT_FD"]), "w", encoding="utf-8") as stream:
            json.dump({"results": [], "error": "unsupported return value"}, stream)


_main()
'''


def _limits():
    def limit(resource_id, requested):
        _, hard = resource.getrlimit(resource_id)
        soft = requested if hard == resource.RLIM_INFINITY else min(requested, hard)
        resource.setrlimit(resource_id, (soft, hard))

    limit(resource.RLIMIT_CORE, 0)
    limit(resource.RLIMIT_CPU, 11)
    limit(resource.RLIMIT_NOFILE, 64)
    limit(resource.RLIMIT_NPROC, 64)
    limit(resource.RLIMIT_FSIZE, 16 * 1024 * 1024)
    limit(resource.RLIMIT_AS, 768 * 1024 * 1024)


def _fib(n):
    n = int(n)
    if n < 2:
        return n
    previous, current = 0, 1
    for _ in range(2, n + 1):
        previous, current = current, previous + current
    return current


def _integer_cube_root(value):
    if value < 0:
        return -1
    low, high = 0, 1
    while high ** 3 <= value:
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
    return None


def _prime_factor_count(value):
    if value < 2:
        return 0
    count = 0
    divisor = 2
    while divisor * divisor <= value:
        while value % divisor == 0:
            count += 1
            value //= divisor
        divisor += 1 if divisor == 2 else 2
    if value > 1:
        count += 1
    return count


def _palindrome_counts(n):
    even = odd = 0
    for value in range(1, n + 1):
        text = str(value)
        if text == text[::-1]:
            if value % 2 == 0:
                even += 1
            else:
                odd += 1
    return even, odd


def _algebra(operators, operands):
    values = list(operands)
    ops = list(operators)
    while "**" in ops:
        index = len(ops) - 1 - ops[::-1].index("**")
        values[index:index + 2] = [values[index] ** values[index + 1]]
        del ops[index]
    while "*" in ops or "//" in ops:
        multiply = ops.index("*") if "*" in ops else len(ops) + 1
        divide = ops.index("//") if "//" in ops else len(ops) + 1
        index = min(multiply, divide)
        if ops[index] == "*":
            values[index:index + 2] = [values[index] * values[index + 1]]
        else:
            values[index:index + 2] = [values[index] // values[index + 1]]
        del ops[index]
    result = values[0]
    for index, operator in enumerate(ops):
        if operator == "+":
            result += values[index + 1]
        elif operator == "-":
            result -= values[index + 1]
    return result


def _next_random(state):
    return (state * 1103515245 + 12345) % 2147483648, state


def _cases(task_id):
    if task_id == "P015":
        return [{"args": [n], "expected": " ".join(str(i) for i in range(n + 1))}
                for n in [0, 1, 2, 5, 12, 123, 9999, 1000000]]

    if task_id == "P019":
        return [
            {"args": [""], "expected": ""},
            {"args": ["one"], "expected": "one"},
            {"args": ["three one five"], "expected": "one three five"},
            {"args": ["nine eight seven six five four three two one zero"], "expected": "zero one two three four five six seven eight nine"},
            {"args": ["two two three three four five six"], "expected": "two two three three four five six"},
            {"args": ["seven one seven one"], "expected": "one one seven seven"},
        ]

    if task_id == "P028":
        return [
            {"args": [[]], "expected": ""},
            {"args": [["a", "b", "c"]], "expected": "abc"},
            {"args": [[""]], "expected": ""},
            {"args": [["", "x", ""]], "expected": "x"},
            {"args": [["space", " ", "test"]], "expected": "space test"},
        ]

    if task_id == "P035":
        cases = [
            {"args": [[1, 2, 3]], "expected": 3},
            {"args": [[-1.5, 2.25, 0.0]], "expected": 2.25},
            {"args": [[5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10]], "expected": 123},
            {"args": [[1, 1, 1]], "expected": 1},
            {"args": [[2, 2.0, 1]], "expected": 2},
        ]
        state = 17
        for size in [10, 50, 100, 500, 1000]:
            values = []
            for _ in range(size):
                state, old = _next_random(state)
                values.append((old % 20001 - 10000) / (1 if old % 3 else 7.0))
            values.append(12345.625)
            cases.append({"args": [values], "expected": max(values)})
        return cases

    if task_id == "P043":
        cases = [
            {"args": [[1, 3, 5, 0]], "expected": False},
            {"args": [[0, 0]], "expected": True},
            {"args": [[0, 1, 0]], "expected": True},
            {"args": [[1, 3, -2, 1]], "expected": False},
            {"args": [[2, 4, -5, 3, 5, 7]], "expected": True},
            {"args": [[1]], "expected": False},
        ]
        cases.append({"args": [list(range(-20000, 20001))], "expected": True})
        cases.append({"args": [list(range(1, 40001))], "expected": False})
        return cases

    if task_id == "P047":
        cases = [
            {"args": [[3, 1, 2, 4, 5]], "expected": 3},
            {"args": [[-10, 4, 6, 1000, 10, 20]], "expected": 8.0},
            {"args": [[2.5, 1.25, 3.75]], "expected": 2.5},
            {"args": [[1.0, 2.0]], "expected": 1.5},
            {"args": [[7]], "expected": 7},
            {"args": [[-2, -1, 0, 1, 2]], "expected": 0},
        ]
        state = 31
        for size in [2, 3, 8, 21, 50, 101, 200]:
            values = []
            for _ in range(size):
                state, old = _next_random(state)
                values.append((old % 20001 - 10000) / (1 if old % 4 else 3.0))
            ordered = sorted(values)
            if size % 2:
                expected = ordered[size // 2]
            else:
                expected = (ordered[size // 2 - 1] + ordered[size // 2]) / 2
            cases.append({"args": [values], "expected": expected})
        return cases

    if task_id == "P053":
        return [
            {"args": [2, 3], "expected": 5},
            {"args": [True, True], "expected": 2},
            {"args": [False, True], "expected": 1},
            {"args": [0, 0], "expected": 0},
            {"args": [10**29, 1], "expected": 10**29 + 1},
            {"args": [-(10**29), 10**29], "expected": 0},
            {"args": [123456789123456789123456789123, 987654321987654321987654321879], "expected": 1111111111111111111111111111002},
        ]

    if task_id == "P055":
        return [{"args": [n], "expected": _fib(int(n))}
                for n in [False, 0, 1, 2, 3, 4, 5, 6, 10, 20, 30, 50, 60, 70, 71, 72, 75, 80, 85, 86, True]]

    if task_id == "P064":
        return [
            {"args": [""], "expected": 0},
            {"args": ["abcde"], "expected": 2},
            {"args": ["ACEDY"], "expected": 3},
            {"args": ["y"], "expected": 1},
            {"args": ["Y"], "expected": 1},
            {"args": ["xyz"], "expected": 0},
            {"args": ["BCDFG"], "expected": 0},
            {"args": ["aeiouyAEIOUY"], "expected": 11},
        ]

    if task_id == "P075":
        cases = [{"args": [value], "expected": _prime_factor_count(value) == 3}
                 for value in [-102, -31, -8, -1, 0, 1]]
        cases.extend({"args": [value], "expected": _prime_factor_count(value) == 3}
                     for value in range(2, 100))
        return cases

    if task_id == "P077":
        cases = [{"args": [value], "expected": _integer_cube_root(abs(value)) is not None}
                 for value in [0, 1, -1, 2, -2, 8, -8, 27, -27, 64, 180, -180, 10**26]]
        state = 71
        for _ in range(24):
            state, old = _next_random(state)
            root = old % 100000
            if old % 3 == 0:
                value = root ** 3
            elif old % 3 == 1:
                value = -(root ** 3)
            else:
                value = root ** 3 + (1 if old % 2 == 0 else -1)
            cases.append({"args": [value], "expected": _integer_cube_root(abs(value)) is not None})
        return cases

    if task_id == "P095":
        return [
            {"args": [{}], "expected": False},
            {"args": [{"a": 1, "b": 2}], "expected": True},
            {"args": [{"A": 1, "B": 2}], "expected": True},
            {"args": [{"a": 1, "A": 2}], "expected": False},
            {"args": [{"a": 1, 8: 2}], "expected": False},
            {"args": [{"Name": "x"}], "expected": False},
            {"args": [{"1": "x"}], "expected": False},
            {"args": [{"2019": "x"}], "expected": False},
            {"args": [{"": "x"}], "expected": False},
            {"args": [{"a1": 1, "b": 2}], "expected": True},
            {"args": [{"first_name": 1, "or$50,00ange": 2}], "expected": True},
            {"args": [{"STATE": "NC", "ZIP": "12345"}], "expected": True},
            {"args": [{"p": 1, "5": 2, "a": 3}], "expected": False},
        ]

    if task_id == "P107":
        return [{"args": [n], "expected": _palindrome_counts(n)}
                for n in [1, 2, 3, 9, 10, 11, 12, 19, 20, 100, 999, 1000]]

    if task_id == "P111":
        return [
            {"args": [""], "expected": {}},
            {"args": ["a b c"], "expected": {"a": 1, "b": 1, "c": 1}},
            {"args": ["a b b a"], "expected": {"a": 2, "b": 2}},
            {"args": ["a b c a b"], "expected": {"a": 2, "b": 2}},
            {"args": ["b b b b a"], "expected": {"b": 4}},
            {"args": [" p r"], "expected": {"p": 1, "r": 1}},
            {"args": ["h  i j j   k l  m  o o  "], "expected": {"j": 2, "o": 2}},
            {"args": ["  "], "expected": {}},
        ]

    if task_id == "P116":
        return [
            {"args": [[1, 5, 2, 3, 4]], "expected": [1, 2, 4, 3, 5]},
            {"args": [[1, 0, 2, 3, 4]], "expected": [0, 1, 2, 4, 3]},
            {"args": [[-2, -3, -4, -5, -6]], "expected": [-4, -2, -6, -5, -3]},
            {"args": [[]], "expected": []},
            {"args": [[0]], "expected": [0]},
            {"args": [[7, 7, 7]], "expected": [7, 7, 7]},
            {"args": [[15, 7, 1, 0, 2]], "expected": [0, 1, 2, 7, 15]},
        ]

    if task_id == "P121":
        cases = [
            {"args": [[5, 8, 7, 1]], "expected": 12},
            {"args": [[3, 3, 3, 3, 3]], "expected": 9},
            {"args": [[30, 13, 24, 321]], "expected": 0},
            {"args": [[1]], "expected": 1},
            {"args": [[2]], "expected": 0},
            {"args": [[-1, 2, -3, 4, -5]], "expected": -9},
        ]
        state = 97
        for size in [1, 2, 10, 100, 1000, 10000]:
            values = []
            for _ in range(size):
                state, old = _next_random(state)
                values.append(old % 201 - 100)
            cases.append({"args": [values], "expected": sum(value for index, value in enumerate(values) if index % 2 == 0 and value % 2 != 0)})
        return cases

    if task_id == "P125":
        return [
            {"args": ["Hello world!"], "expected": ["Hello", "world!"]},
            {"args": ["Hello,world!"], "expected": ["Hello", "world!"]},
            {"args": ["abcdef"], "expected": 3},
            {"args": ["a b  c   d\n\ne  "], "expected": ["a", "b", "c", "d", "e"]},
            {"args": ["  "], "expected": []},
            {"args": [""], "expected": 0},
            {"args": ["a,,b"], "expected": ["a", "", "b"]},
            {"args": ["Abd"], "expected": 2},
            {"args": ["a,b c"], "expected": ["a,b", "c"]},
        ]

    if task_id == "P131":
        cases = [
            {"args": [1], "expected": 1},
            {"args": [4], "expected": 0},
            {"args": [235], "expected": 15},
            {"args": [2357], "expected": 105},
            {"args": [2468], "expected": 0},
            {"args": [10**29 + 11], "expected": 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1},
        ]
        return cases

    if task_id == "P132":
        return [
            {"args": [""], "expected": False},
            {"args": ["[]"], "expected": False},
            {"args": ["[][]"], "expected": False},
            {"args": ["[][][]"], "expected": False},
            {"args": ["[[]]"], "expected": True},
            {"args": ["[[][]]"], "expected": True},
            {"args": ["[[]][["], "expected": True},
            {"args": ["[]]]]]]][[[[[]"], "expected": False},
            {"args": ["[[[]]]"], "expected": True},
            {"args": ["][[]"], "expected": False},
            {"args": ["[" + "[]" * 100 + "]"], "expected": True},
            {"args": ["[]" * 234 + "["], "expected": False},
        ]

    if task_id == "P160":
        cases = [
            {"args": [["+", "*", "-"], [2, 3, 4, 5]], "expected": 9},
            {"args": [["+"], [1, 2]], "expected": 3},
            {"args": [["//"], [7, 2]], "expected": 3},
            {"args": [["**"], [2, 10]], "expected": 1024},
            {"args": [["**", "**"], [2, 3, 2]], "expected": 512},
            {"args": [["+", "//"], [2, 9, 4]], "expected": 4},
            {"args": [["-", "//"], [2, 9, 4]], "expected": 0},
            {"args": [["*", "**"], [2, 3, 2]], "expected": 18},
            {"args": [["**", "*"], [2, 3, 2]], "expected": 16},
        ]
        state = 131
        for _ in range(30):
            length = 2 + state % 7
            state, old = _next_random(state)
            operands = []
            for _ in range(length):
                state, old = _next_random(state)
                operands.append(old % 50)
            operators = []
            for _ in range(length - 1):
                state, old = _next_random(state)
                operators.append(["+", "-", "*", "//"][old % 4])
            cases.append({"args": [operators, operands], "expected": _algebra(operators, operands)})
        return cases

    return []


def _entry_name(task_id):
    return {
        "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
        "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
        "P053": "add", "P055": "fib", "P064": "vowels_count",
        "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
        "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
        "P121": "solution", "P125": "split_words", "P131": "digits",
        "P132": "is_nested", "P160": "do_algebra",
    }.get(task_id)


def _equal(actual, expected):
    if isinstance(expected, float):
        if not isinstance(actual, (int, float)):
            return False
        try:
            return abs(actual - expected) <= 1e-6
        except (TypeError, ValueError, OverflowError):
            return False
    if isinstance(expected, tuple):
        if not isinstance(actual, tuple):
            return False
        return len(actual) == len(expected) and all(_equal(a, e) for a, e in zip(actual, expected))
    if isinstance(expected, list):
        if not isinstance(actual, list):
            return False
        return len(actual) == len(expected) and all(_equal(a, e) for a, e in zip(actual, expected))
    if isinstance(expected, dict):
        if not isinstance(actual, dict) or len(actual) != len(expected):
            return False
        return all(key in actual and _equal(actual[key], value) for key, value in expected.items())
    try:
        return bool(actual == expected)
    except Exception:
        return False


def _unwrap_actual(value):
    if isinstance(value, dict) and set(value) == {"__type__", "value"}:
        kind = value["__type__"]
        if kind == "tuple":
            return tuple(_unwrap_actual(item) for item in value["value"])
        if kind == "list":
            return [_unwrap_actual(item) for item in value["value"]]
        if kind == "dict":
            return {key: _unwrap_actual(item) for key, item in value["value"]}
    return value


def verify(task_id, code):
    try:
        entry_name = _entry_name(task_id)
        cases = _cases(task_id)
        if entry_name is None or not cases or not isinstance(code, str):
            return "FAIL"

        protocol = json.dumps({"entry": entry_name, "code": code, "cases": cases},
                              ensure_ascii=True, allow_nan=False).encode("ascii")
        with tempfile.TemporaryDirectory(prefix="verifier-submission-") as directory:
            with tempfile.TemporaryFile() as result_file:
                result_descriptor = result_file.fileno()
                process = subprocess.Popen(
                    [sys_executable(), "-I", "-c", _RUNNER],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    cwd=directory,
                    env={"PATH": "/usr/bin:/bin", "HOME": directory, "LC_ALL": "C.UTF-8",
                         "VERIFIER_RESULT_FD": str(result_descriptor)},
                    preexec_fn=_limits,
                    start_new_session=True,
                    pass_fds=(result_descriptor,),
                )
                try:
                    process.communicate(protocol, timeout=_PROCESS_LIMIT_SECONDS)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=5)
                    return "FAIL"
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

                result_file.seek(0)
                raw = result_file.read(16 * 1024 * 1024)

        try:
            outcome = json.loads(raw)
            results = outcome["results"]
            if outcome.get("error") is not None or len(results) != len(cases):
                return "FAIL"
        except Exception:
            return "FAIL"

        for case, result in zip(cases, results):
            if "error" in result or not _equal(_unwrap_actual(result["value"]), case["expected"]):
                return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"


def sys_executable():
    return sys.executable
