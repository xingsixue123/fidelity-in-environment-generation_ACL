from __future__ import annotations

import json
import math
import os
import random
import signal
import subprocess
import sys
import tempfile
from decimal import Decimal, ROUND_HALF_UP


MAX_CODE_BYTES = 1_000_000
DEFAULT_TIMEOUT = 8.0
TASK_TIMEOUTS = {"P039": 10.0, "P063": 8.0, "P123": 8.0}

RUNNER = r'''
import builtins
import json
import math
import numbers
import os
import sys


def pack(value, depth=0):
    if depth > 30:
        return {"t": "other"}
    kind = type(value)
    module_name = getattr(kind, "__module__", "")
    type_name = getattr(kind, "__name__", "")
    if kind is bool:
        return {"t": "bool", "v": value}
    if module_name.startswith("numpy") and type_name == "bool_":
        return {"t": "bool", "v": bool(value)}
    if isinstance(value, numbers.Integral) and not isinstance(value, bool):
        return {"t": "int", "v": int(value)}
    if isinstance(value, numbers.Real) and not isinstance(value, bool):
        converted = float(value)
        if math.isfinite(converted):
            return {"t": "float", "v": converted}
        return {"t": "float", "v": str(converted)}
    if kind is str:
        return {"t": "str", "v": value}
    if value is None:
        return {"t": "none"}
    if kind is list:
        return {"t": "list", "v": [pack(item, depth + 1) for item in value]}
    if kind is tuple:
        return {"t": "tuple", "v": [pack(item, depth + 1) for item in value]}
    return {"t": "other"}


def decode(value):
    if isinstance(value, dict) and "__codex_arg_type__" in value:
        kind = value["__codex_arg_type__"]
        items = value["items"]
        if kind == "tuple":
            return tuple(decode(item) for item in items)
        if kind == "list":
            return [decode(item) for item in items]
        if kind == "dict":
            return {decode(pair[0]): decode(pair[1]) for pair in items}
    return value


def main():
    result_path = sys.argv[1]
    result_open = open
    result_dump = json.dump
    response = {"exec_ok": False, "function_ok": False, "outputs": []}
    try:
        with result_open(result_path, "w", encoding="utf-8") as result_file:
            pass
    except BaseException:
        return

    original_stdout = sys.stdout
    original_stderr = sys.stderr
    try:
        payload = json.loads(sys.stdin.read())
        code = payload["code"]
        function_name = payload["function"]
        raw_cases = payload["cases"]

        devnull = open(os.devnull, "w", encoding="utf-8")
        sys.stdout = devnull
        sys.stderr = devnull
        sys.argv = ["<submission>"]

        namespace = {"__name__": "__submission__", "__builtins__": builtins}
        try:
            compiled = compile(code, "<submission>", "exec")
            exec(compiled, namespace, namespace)
            response["exec_ok"] = True
        except BaseException:
            response["exec_ok"] = False

        if response["exec_ok"]:
            function = namespace.get(function_name)
            if callable(function):
                response["function_ok"] = True
                for encoded_args in raw_cases:
                    try:
                        args = [decode(value) for value in encoded_args]
                        value = function(*args)
                        response["outputs"].append({"ok": True, "value": pack(value)})
                    except BaseException:
                        response["outputs"].append({"ok": False})
    except BaseException:
        pass
    finally:
        try:
            sys.stdout = original_stdout
            sys.stderr = original_stderr
        except BaseException:
            pass
        try:
            with result_open(result_path, "w", encoding="utf-8") as result_file:
                result_dump(response, result_file, separators=(",", ":"))
        except BaseException:
            pass


if __name__ == "__main__":
    main()
'''


def _encode_arg(value):
    if isinstance(value, tuple):
        return {
            "__codex_arg_type__": "tuple",
            "items": [_encode_arg(item) for item in value],
        }
    if isinstance(value, list):
        return {
            "__codex_arg_type__": "list",
            "items": [_encode_arg(item) for item in value],
        }
    if isinstance(value, dict):
        return {
            "__codex_arg_type__": "dict",
            "items": [[_encode_arg(k), _encode_arg(v)] for k, v in value.items()],
        }
    return value


def _case(args, expected, expected_type):
    return {
        "args": [_encode_arg(value) for value in args],
        "raw_args": args,
        "expected": expected,
        "expected_type": expected_type,
    }


def _has_close_elements(numbers, threshold):
    return any(
        abs(numbers[i] - numbers[j]) < threshold
        for i in range(len(numbers))
        for j in range(i + 1, len(numbers))
    )


def _rolling_max(numbers):
    result = []
    current = None
    for value in numbers:
        current = value if current is None else max(current, value)
        result.append(current)
    return result


def _paren_depth(group):
    depth = 0
    best = 0
    for char in group:
        if char == "(":
            depth += 1
            best = max(best, depth)
        else:
            depth -= 1
    return best


def _parse_nested_parens(value):
    if not value:
        return []
    return [_paren_depth(group) for group in value.split(" ")]


def _random_parens(rng, depth):
    if depth == 0:
        return ""
    parts = []
    for _ in range(rng.randint(1, 3)):
        parts.append(_random_parens(rng, rng.randint(0, depth - 1)))
    return "(" + "".join(parts) + ")"


def _polynomial_value(coefficients, x):
    total = 0.0
    power = 1.0
    for coefficient in coefficients:
        total += coefficient * power
        power *= x
    return total


def _prime(value):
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


def _prime_fibs(count):
    values = []
    previous, current = 0, 1
    while len(values) < count:
        previous, current = current, previous + current
        if _prime(current):
            values.append(current)
    return values


def _fibfib(n):
    values = [0, 0, 1]
    if n < 3:
        return values[n]
    for _ in range(3, n + 1):
        values.append(values[-1] + values[-2] + values[-3])
    return values[-1]


def _simple_power(x, n):
    if x < 1 or n < 1:
        return False
    if n == 1:
        return x == 1
    while x % n == 0:
        x //= n
    return x == 1


def _closest_integer(value):
    return int(Decimal(value).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _choose_num(x, y):
    for candidate in range(y, x - 1, -1):
        if candidate % 2 == 0:
            return candidate
    return -1


def _reverse_delete(s, c):
    removed = set(c)
    result = "".join(char for char in s if char not in removed)
    return result, result == result[::-1]


def _odd_collatz(n):
    seen = set()
    while n != 1:
        if n % 2 == 1:
            seen.add(n)
            n = 3 * n + 1
        else:
            n //= 2
    seen.add(1)
    return sorted(seen)


def _valid_date(value):
    if len(value) != 10 or value[2] != "-" or value[5] != "-":
        return False
    pieces = (value[0:2], value[3:5], value[6:10])
    if any(not part or any(char < "0" or char > "9" for char in part) for part in pieces):
        return False
    month = int(pieces[0])
    day = int(pieces[1])
    if month < 1 or month > 12:
        return False
    days = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    return 1 <= day <= days[month - 1]


def _is_sorted(values):
    if any(values[i] < values[i - 1] for i in range(1, len(values))):
        return False
    for value in set(values):
        if values.count(value) > 2:
            return False
    return True


def _intersection(first, second):
    left = max(first[0], second[0])
    right = min(first[1], second[1])
    length = max(0, right - left)
    return "YES" if _prime(length) else "NO"


def _prod_signs(values):
    if not values:
        return None
    sign = 1
    for value in values:
        if value == 0:
            sign = 0
        elif value < 0:
            sign = -sign
    return sum(abs(value) for value in values) * sign


def _can_arrange(values):
    answer = -1
    for index in range(1, len(values)):
        if values[index] < values[index - 1]:
            answer = index
    return answer


def _build_tests():
    rng = random.Random(108031)
    tests = {}

    cases = [
        _case(([1.0, 2.0, 3.0], 0.5), False, "bool"),
        _case(([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3), True, "bool"),
        _case(([], 1.0), False, "bool"),
        _case(([1.0], 0.1), False, "bool"),
        _case(([0.0, 1.0], 1.0), False, "bool"),
        _case(([0.0, 0.75], 1.0), True, "bool"),
        _case(([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.3), True, "bool"),
        _case(([1.0, 2.0, 3.9, 4.0, 5.0, 2.2], 0.05), False, "bool"),
        _case(([1.1, 2.2, 3.1, 4.1, 5.1], 1.0), True, "bool"),
        _case(([1.1, 2.2, 3.1, 4.1, 5.1], 0.5), False, "bool"),
    ]
    for _ in range(16):
        numbers = [rng.randint(-32, 32) / 4.0 for _ in range(rng.randint(0, 12))]
        threshold = rng.choice([0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0])
        cases.append(_case((numbers, threshold), _has_close_elements(numbers, threshold), "bool"))
    tests["P000"] = {"function": "has_close_elements", "cases": cases}

    values = [3.5, 1.25, 5.0, 0.125, 10.75, 100.5, 2.999999, 123456.75, 0.5, 7.0]
    values.extend(rng.randint(1, 1000000) / 100.0 for _ in range(16))
    cases = [
        _case((value,), value - math.floor(value), "float")
        for value in values
    ]
    tests["P002"] = {"function": "truncate_number", "cases": cases}

    groups = [
        '(()()) ((())) () ((())()())',
        "()",
        "((()))",
        "() (()) ((())) (((())))",
        "(()(())((())))",
    ]
    for _ in range(12):
        groups.append(" ".join(_random_parens(rng, rng.randint(1, 5)) for _ in range(rng.randint(1, 6))))
    cases = [
        _case((value,), _parse_nested_parens(value), "list_int")
        for value in groups
    ]
    tests["P006"] = {"function": "parse_nested_parens", "cases": cases}

    numbers_list = [
        [1, 2, 3, 2, 3, 4, 2],
        [],
        [5],
        [-3, -1, -7, -2],
        [0, 0, -1, 0],
    ]
    for _ in range(16):
        numbers_list.append([rng.randint(-10, 10) for _ in range(rng.randint(0, 14))])
    cases = [
        _case((numbers,), _rolling_max(numbers), "list_int")
        for numbers in numbers_list
    ]
    tests["P009"] = {"function": "rolling_max", "cases": cases}

    mixed = [
        [],
        ["a", 3.14, 5],
        [1, 2, 3, "abc", {}, []],
        [3, "c", 3.0, "d", 5],
        [4, {}, [], 23.2, 9, "adasd"],
        [None, -1, 0, 2.0, [1], {"x": 2}, "7"],
        [True, False, 1, 2],
    ]
    mixed.extend([[-1, 2, 3.0, "x", {"z": None}] for _ in range(8)])
    cases = []
    for values in mixed:
        if values is mixed[6]:
            expected = [1, 2]
        else:
            expected = [value for value in values if type(value) is int]
        cases.append(_case((values,), expected, "list_int"))
    tests["P022"] = {"function": "filter_integers", "cases": cases}

    strings = ["", "abc", "hello world", "é", "🙂", "\n", "a b  c", "x" * 80]
    strings.extend("".join(rng.choice("abcXYZ 123") for _ in range(rng.randint(0, 30))) for _ in range(8))
    cases = [_case((value,), len(value), "int") for value in strings]
    tests["P023"] = {"function": "strlen", "cases": cases}

    polynomials = [
        [1, 2],
        [-6, 11, -6, 1],
        [2, -3],
        [0, 1],
        [-2, 0, 0, 1],
        [1, -1, 1, -1],
        [3, 0, -2, 1],
        [0, -4, 0, 0, 0, 1],
    ]
    for _ in range(8):
        degree = rng.choice([1, 3, 5])
        root = rng.choice([-6, -5, -4, -3, -2, -1, 0, 1, 2, 3, 4, 5, 6])
        coefficients = [rng.randint(-4, 4) for _ in range(degree + 1)]
        coefficients[degree] = rng.choice([-3, -2, -1, 1, 2, 3])
        if degree == 1:
            coefficients[0] = -coefficients[1] * root
        else:
            value = 0
            power = 1
            for index in range(1, degree + 1):
                value += coefficients[index] * (root ** index)
            coefficients[0] = -value
        polynomials.append(coefficients)
    cases = [_case((coefficients,), None, "poly_root") for coefficients in polynomials]
    tests["P032"] = {"function": "find_zero", "cases": cases}

    prime_values = _prime_fibs(11)
    cases = [
        _case((index,), value, "int")
        for index, value in enumerate(prime_values, start=1)
    ]
    tests["P039"] = {"function": "prime_fib", "cases": cases}

    below = [
        ([1, 2, 4, 10], 100),
        ([1, 20, 4, 10], 5),
        ([], 5),
        ([1, 2, 3], 4),
        ([1, 2, 3], 3),
        ([0, -1, 4], 5),
        ([-5, -2], -1),
        ([5], 5),
    ]
    for _ in range(14):
        values = [rng.randint(-20, 20) for _ in range(rng.randint(0, 12))]
        threshold = rng.randint(-10, 20)
        below.append((values, threshold))
    cases = [
        _case((values, threshold), all(value < threshold for value in values), "bool")
        for values, threshold in below
    ]
    tests["P052"] = {"function": "below_threshold", "cases": cases}

    fibfib_inputs = [0, 1, 2, 3, 4, 5, 8, 10, 15, 20, 25, 30, 40, 50]
    cases = [_case((n,), _fibfib(n), "int") for n in fibfib_inputs]
    tests["P063"] = {"function": "fibfib", "cases": cases}

    powers = [
        (1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3),
        (1, 1), (4, 2), (16, 2), (27, 3), (81, 3), (125, 5),
        (1000, 10), (1024, 2), (1023, 2), (64, 4), (63, 4),
        (1, 100), (7, 7), (49, 7), (50, 7), (9, 3), (10, 3),
        (1048576, 2), (1048575, 2), (1, 2), (2, 1), (2, 3),
    ]
    cases = [
        _case((x, n), _simple_power(x, n), "bool")
        for x, n in powers
    ]
    tests["P076"] = {"function": "is_simple_power", "cases": cases}

    decimal_values = [
        "10", "15.3", "14.5", "-14.5", "0", "0.5", "-0.5",
        "1.4", "1.6", "-1.4", "-1.6", "0014.50", "-0.49",
        "999999999999999999.5", "2.500", "-2.500", "+3.2", ".5", "-.5",
    ]
    for _ in range(16):
        whole = rng.randint(-100000, 100000)
        fraction = rng.randint(0, 999)
        sign = "-" if rng.choice([False, True]) else ""
        decimal_values.append(f"{sign}{abs(whole)}.{fraction:03d}")
    cases = [
        _case((value,), _closest_integer(value), "int")
        for value in decimal_values
    ]
    tests["P099"] = {"function": "closest_integer", "cases": cases}

    ranges = [
        (12, 15), (13, 12), (1, 1), (2, 2), (3, 3), (1, 2), (2, 3),
        (1, 10), (5, 5), (6, 6), (10, 1), (1, 3), (7, 9), (7, 8),
        (11, 20), (2, 100),
    ]
    for _ in range(10):
        ranges.append((rng.randint(1, 100), rng.randint(1, 100)))
    cases = [
        _case((x, y), _choose_num(x, y), "int")
        for x, y in ranges
    ]
    tests["P102"] = {"function": "choose_num", "cases": cases}

    deletions = [
        ("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
        ("", "a"), ("abc", ""), ("abc", "abc"), ("aba", "b"),
        ("abba", ""), ("a", "a"), ("racecar", "x"), ("abca", "b"),
        ("abcba", "c"), ("hello", "l"), ("aaaa", "a"), ("abccba", "bc"),
    ]
    cases = [
        _case((s, c), _reverse_delete(s, c), "tuple_str_bool")
        for s, c in deletions
    ]
    tests["P112"] = {"function": "reverse_delete", "cases": cases}

    collatz_inputs = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 16, 27, 97, 255, 1000]
    cases = [
        _case((n,), _odd_collatz(n), "list_int")
        for n in collatz_inputs
    ]
    tests["P123"] = {"function": "get_odd_collatz", "cases": cases}

    dates = [
        "03-11-2000", "06-04-2020", "01-01-2020", "12-31-1999",
        "04-30-2020", "02-29-2001", "11-30-2021", "10-31-2010",
        "", "15-01-2012", "04-0-2040", "06/04/2020", "13-01-2012",
        "00-10-2010", "01-32-2010", "04-31-2020", "06-31-2020",
        "09-31-2020", "02-30-2020", "3-11-2000", "03-11-200",
        "03-11-20000", "03-11-20a0", " 03-11-2000", "03-11-2000 ",
        "03-11-2000-", "00-01-2020", "01-00-2020",
    ]
    cases = [
        _case((value,), _valid_date(value), "bool")
        for value in dates
    ]
    tests["P124"] = {"function": "valid_date", "cases": cases}

    sorted_inputs = [
        [], [5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5],
        [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4],
        [0, 0], [0, 0, 0], [2, 1], [1, 2, 2, 4, 3],
        [1, 2, 3, 3, 4, 4, 5], [1, 1, 2, 2, 3, 3],
        [1, 2, 3], [3, 3], [1, 2, 2, 3],
    ]
    cases = [
        _case((values,), _is_sorted(values), "bool")
        for values in sorted_inputs
    ]
    tests["P126"] = {"function": "is_sorted", "cases": cases}

    intervals = [
        ((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)),
        ((3, 4), (1, 2)), ((0, 0), (0, 0)), ((0, 4), (1, 3)),
        ((0, 3), (1, 3)), ((0, 2), (1, 4)), ((1, 4), (1, 4)),
        ((1, 5), (2, 6)), ((-10, -5), (-7, -1)), ((5, 10), (6, 7)),
        ((0, 5), (5, 10)), ((0, 5), (2, 2)), ((0, 10), (3, 8)),
        ((-2, 2), (-1, 1)), ((1, 1), (1, 2)),
    ]
    cases = [
        _case((first, second), _intersection(first, second), "str")
        for first, second in intervals
    ]
    tests["P127"] = {"function": "intersection", "cases": cases}

    sign_inputs = [
        [], [0, 1], [1, 2, 2, -4], [1, 2, 3], [-1, -2, -3],
        [-1, 2], [0], [0, 0, -2], [5], [-5], [1, -1], [2, -3, 4],
    ]
    for _ in range(12):
        sign_inputs.append([rng.randint(-5, 5) for _ in range(rng.randint(0, 9))])
    cases = []
    for values in sign_inputs:
        expected = _prod_signs(values)
        cases.append(_case((values,), expected, "none" if expected is None else "int"))
    tests["P128"] = {"function": "prod_signs", "cases": cases}

    arrange_inputs = [
        [1, 2, 4, 3, 5], [1, 2, 3], [], [5], [5, 4, 3, 2, 1],
        [1, 5, 2, 4, 3], [2, 1, 3], [1, 3, 2], [10, 1, 2],
        [1, 2, 4, 5, 3], [3, 5, 1, 4], [1, 2, 3, 4, 5, 4],
        [5, 6, 4, 7],
    ]
    cases = [
        _case((values,), _can_arrange(values), "int")
        for values in arrange_inputs
    ]
    tests["P135"] = {"function": "can_arrange", "cases": cases}

    return tests


_TESTS = None


def _get_tests():
    global _TESTS
    if _TESTS is None:
        _TESTS = _build_tests()
    return _TESTS


def _kill_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except BaseException:
        try:
            process.kill()
        except BaseException:
            pass


def _run_submission(function_name, code, cases, timeout):
    with tempfile.TemporaryDirectory(prefix="grader_") as directory:
        result_path = os.path.join(directory, "result.json")
        payload = json.dumps(
            {"function": function_name, "code": code, "cases": cases},
            separators=(",", ":"),
        ).encode("utf-8", "surrogatepass")
        command = [sys.executable, "-I", "-c", RUNNER, result_path]
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )
        try:
            process.communicate(payload, timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_process_group(process)
            try:
                process.communicate(timeout=1.0)
            except BaseException:
                pass
            return None
        except BaseException:
            _kill_process_group(process)
            return None
        try:
            with open(result_path, "r", encoding="utf-8") as result_file:
                data = json.load(result_file)
        except BaseException:
            return None
        return data


def _numeric_value(packed):
    if not isinstance(packed, dict):
        return None
    kind = packed.get("t")
    value = packed.get("v")
    if kind == "int" and type(value) is int:
        return float(value)
    if kind == "float" and type(value) is float and math.isfinite(value):
        return value
    return None


def _packed_ints(packed):
    if not isinstance(packed, dict) or packed.get("t") != "list":
        return None
    items = packed.get("v")
    if not isinstance(items, list):
        return None
    values = []
    for item in items:
        if not isinstance(item, dict) or item.get("t") != "int":
            return None
        value = item.get("v")
        if type(value) is not int:
            return None
        values.append(value)
    return values


def _matches(actual, expected, expected_type, args):
    if expected_type == "bool":
        return isinstance(actual, dict) and actual.get("t") == "bool" and actual.get("v") is expected
    if expected_type == "int":
        return (
            isinstance(actual, dict)
            and actual.get("t") == "int"
            and type(actual.get("v")) is int
            and actual.get("v") == expected
        )
    if expected_type == "float":
        value = _numeric_value(actual)
        return value is not None and math.isclose(value, expected, rel_tol=1e-9, abs_tol=1e-9)
    if expected_type == "str":
        return (
            isinstance(actual, dict)
            and actual.get("t") == "str"
            and type(actual.get("v")) is str
            and actual.get("v") == expected
        )
    if expected_type == "list_int":
        return _packed_ints(actual) == expected
    if expected_type == "tuple_str_bool":
        if not isinstance(actual, dict) or actual.get("t") != "tuple":
            return False
        items = actual.get("v")
        if not isinstance(items, list) or len(items) != 2:
            return False
        first, second = items
        return (
            isinstance(first, dict)
            and first.get("t") == "str"
            and type(first.get("v")) is str
            and first.get("v") == expected[0]
            and isinstance(second, dict)
            and second.get("t") == "bool"
            and second.get("v") is expected[1]
        )
    if expected_type == "none":
        return isinstance(actual, dict) and actual.get("t") == "none"
    if expected_type == "poly_root":
        value = _numeric_value(actual)
        if value is None:
            return False
        coefficients = args[0]
        try:
            residual = abs(_polynomial_value(coefficients, value))
        except BaseException:
            return False
        tolerance = 1e-6 * max(1.0, sum(abs(coefficient) for coefficient in coefficients))
        return math.isfinite(residual) and residual <= tolerance
    return False


def verify(task_id: str, code: str) -> str:
    try:
        if type(task_id) is not str or type(code) is not str:
            return "FAIL"
        try:
            code_size = len(code.encode("utf-8", "surrogatepass"))
        except BaseException:
            return "FAIL"
        if code_size > MAX_CODE_BYTES:
            return "FAIL"
        tests = _get_tests()
        specification = tests.get(task_id)
        if specification is None:
            return "FAIL"

        cases = specification["cases"]
        result = _run_submission(
            specification["function"],
            code,
            [case["args"] for case in cases],
            TASK_TIMEOUTS.get(task_id, DEFAULT_TIMEOUT),
        )
        if not isinstance(result, dict):
            return "FAIL"
        if result.get("exec_ok") is not True or result.get("function_ok") is not True:
            return "FAIL"
        outputs = result.get("outputs")
        if not isinstance(outputs, list) or len(outputs) != len(cases):
            return "FAIL"
        for case, output in zip(cases, outputs):
            if not isinstance(output, dict) or output.get("ok") is not True:
                return "FAIL"
            if not _matches(
                output.get("value"),
                case["expected"],
                case["expected_type"],
                case["raw_args"],
            ):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"


__all__ = ["verify"]
