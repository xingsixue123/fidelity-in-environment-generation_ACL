import json
import math
import os
import random
import signal
import subprocess
import sys
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP


_TIMEOUT_SECONDS = 10.0


def _pack(value):
    if value is None:
        return ["none"]
    if type(value) is bool:
        return ["bool", value]
    if type(value) is int:
        return ["int", str(value)]
    if type(value) is float:
        return ["float", value.hex()]
    if type(value) is str:
        return ["str", value]
    if type(value) is list:
        return ["list", [_pack(item) for item in value]]
    if type(value) is tuple:
        return ["tuple", [_pack(item) for item in value]]
    if type(value) is dict:
        return ["dict", [[_pack(key), _pack(item)] for key, item in value.items()]]
    return ["unsupported", type(value).__module__, type(value).__qualname__]


def _cases_p000():
    def reference(numbers, threshold):
        return any(
            abs(numbers[i] - numbers[j]) < threshold
            for i in range(len(numbers))
            for j in range(i)
        )

    inputs = [
        ([1.0, 2.0, 3.0], 0.5),
        ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
        ([], 1.0),
        ([2.0], 0.1),
        ([1.0, 1.0], 0.1),
        ([0.0, 1.0], 1.0),
        ([0.0, 1.0], 1.0001),
        ([-3.0, -2.5, 4.0], 0.5),
        ([-3.0, -2.5, 4.0], 0.5001),
        ([1.0, 5.0, 9.0], 0.0),
        ([1.0, 5.0, 9.0], -1.0),
    ]
    rng = random.Random(1000)
    for _ in range(60):
        numbers = [rng.uniform(-20.0, 20.0) for _ in range(rng.randrange(9))]
        threshold = rng.choice([0.0, 0.1, 0.5, 1.0, 3.0, 10.0])
        inputs.append((numbers, threshold))
    return [(args, reference(*args)) for args in inputs]


def _cases_p002():
    values = [
        0.0, 1.0, 3.5, 0.125, 2.75, 10.0, 10.75, 0.000000001,
        123.456, 1000000.375, 999999.999, 42.625,
    ]
    return [((value,), value - math.floor(value)) for value in values]


def _cases_p006():
    def reference(text):
        depths = []
        for group in text.split():
            depth = maximum = 0
            for character in group:
                if character == "(":
                    depth += 1
                    maximum = max(maximum, depth)
                else:
                    depth -= 1
            depths.append(maximum)
        return depths

    inputs = [
        "", " ", "()", "((()))", "() () ()", "(()()) ((())) () ((())()())",
        "(()) (()()) ((())()())", "(()(()))", "(((()))) (()) ((()()))",
        "()    ((()))   (())", "(())() ()(())", "((()())(())) ()",
        "(" * 80 + ")" * 80,
    ]
    return [((text,), reference(text)) for text in inputs]


def _cases_p009():
    def reference(numbers):
        result = []
        current = None
        for number in numbers:
            current = number if current is None else max(current, number)
            result.append(current)
        return result

    inputs = [[], [1], [1, 2, 3, 2, 3, 4, 2], [-3, -2, -5, -1], [2, 2, 2]]
    rng = random.Random(1009)
    inputs.extend(
        [rng.randrange(-30, 31) for _ in range(rng.randrange(30))]
        for _ in range(50)
    )
    return [((numbers,), reference(numbers)) for numbers in inputs]


def _cases_p022():
    inputs = [
        [], ["a", 3.14, 5], [1, 2, 3, "abc", {}, []],
        [None, True, False, 0, -1, 2.0, "4", (), {}, [3]],
        [1, [2], 3, {"four": 4}, "5", -100],
    ]
    return [((values,), [value for value in values if isinstance(value, int)]) for values in inputs]


def _cases_p023():
    values = ["", "abc", " ", "a b\tc\n", "hello world", "é", "e\u0301", "😀", "a😀b", "\x00", "x" * 1000]
    return [((value,), len(value)) for value in values]


def _cases_p032():
    inputs = [
        [1, 2], [-6, 11, -6, 1], [-2, 1], [2, -1, -2, 1],
        [1, 0, 0, 1], [-1, 3, -3, 1], [0.0001, 0.0002],
        [12, -7, -3, 2], [-4, 0, 0, 0, 0, 3],
    ]
    rng = random.Random(1032)
    for degree in (1, 3, 5):
        for _ in range(4):
            coefficients = [rng.randrange(-4, 5) for _ in range(degree + 1)]
            if coefficients[-1] == 0:
                coefficients[-1] = 1
            inputs.append(coefficients)
    return [((coefficients,), None) for coefficients in inputs]


def _cases_p039():
    values = [2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437, 2971215073]
    return [((index,), value) for index, value in enumerate(values, 1)]


def _cases_p052():
    inputs = [([], 0), ([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5), ([1], 1), ([-2, -1], 0)]
    rng = random.Random(1052)
    for _ in range(50):
        numbers = [rng.randrange(-20, 21) for _ in range(rng.randrange(12))]
        threshold = rng.randrange(-20, 21)
        inputs.append((numbers, threshold))
    return [(args, all(number < args[1] for number in args[0])) for args in inputs]


def _cases_p063():
    values = [0, 0, 1]
    for index in range(3, 101):
        values.append(values[-1] + values[-2] + values[-3])
    indices = list(range(31)) + [40, 60, 100]
    return [((index,), values[index]) for index in indices]


def _cases_p076():
    def reference(x, n):
        if x == 1:
            return True
        if n == 1:
            return False
        power = 1
        while power < x:
            power *= n
        return power == x

    inputs = [(1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3), (1, 1)]
    for n in range(1, 11):
        for x in range(1, 35):
            inputs.append((x, n))
    inputs.extend([(2 ** 40, 2), (2 ** 40 + 1, 2), (10 ** 15, 10), (3 ** 20, 3)])
    return [(args, reference(*args)) for args in inputs]


def _cases_p099():
    values = [
        "10", "15.3", "14.5", "-14.5", "0", "-0", "0.49", "-0.49",
        "0.5", "-0.5", "1.4999", "-1.4999", "1.5001", "-1.5001",
        "99.5", "-99.5", "100.49999", "-100.49999", ".5", "-.5",
        "+2.5", "1e2", "2.5e0", "-2.5e0", "  12.5  ", "00014.500",
    ]
    for integer in range(-20, 21):
        values.extend([f"{integer}.5", f"{integer}.49", f"{integer}.51"])
    return [
        ((value,), int(Decimal(value).to_integral_value(rounding=ROUND_HALF_UP)))
        for value in values
    ]


def _cases_p102():
    def reference(x, y):
        if x > y:
            return -1
        candidate = y if y % 2 == 0 else y - 1
        return candidate if candidate >= x else -1

    inputs = [(12, 15), (13, 12), (1, 1), (1, 2), (2, 2), (3, 3), (7, 8), (8, 7)]
    rng = random.Random(1102)
    inputs.extend((rng.randrange(1, 101), rng.randrange(1, 101)) for _ in range(80))
    return [(args, reference(*args)) for args in inputs]


def _cases_p112():
    def reference(s, c):
        result = "".join(character for character in s if character not in c)
        return result, result == result[::-1]

    inputs = [
        ("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
        ("", ""), ("", "a"), ("abc", ""), ("abc", "abc"),
        ("aaaa", "aa"), ("Abba", ""), ("Abba", "b"), ("😀a😀", "a"),
        ("é🙂é", "x"), ("a b a", " "),
    ]
    rng = random.Random(1112)
    for _ in range(50):
        s = "".join(rng.choice("abcde") for _ in range(rng.randrange(20)))
        c = "".join(rng.choice("abcdef") for _ in range(rng.randrange(7)))
        inputs.append((s, c))
    return [(args, reference(*args)) for args in inputs]


def _cases_p123():
    def reference(n):
        odd = set()
        while n != 1:
            if n % 2:
                odd.add(n)
                n = 3 * n + 1
            else:
                n //= 2
        odd.add(1)
        return sorted(odd)

    inputs = list(range(1, 65)) + [97, 127, 128, 255, 256, 6171, 100000]
    rng = random.Random(1123)
    inputs.extend(rng.randrange(1, 5001) for _ in range(20))
    return [((n,), reference(n)) for n in inputs]


def _cases_p124():
    def reference(date):
        if len(date) != 10 or date[2:3] != "-" or date[5:6] != "-":
            return False
        pieces = date.split("-")
        if [len(piece) for piece in pieces] != [2, 2, 4]:
            return False
        if not all(piece and all("0" <= char <= "9" for char in piece) for piece in pieces):
            return False
        month, day = int(pieces[0]), int(pieces[1])
        if not 1 <= month <= 12 or day < 1:
            return False
        limits = {1: 31, 2: 29, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}
        return day <= limits[month]

    inputs = [
        "", "03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020", "06/04/2020",
        "01-01-0000", "12-31-9999", "02-29-1900", "02-29-2000", "02-30-2000",
        "04-31-2020", "04-30-2020", "00-10-2020", "13-10-2020", "10-00-2020",
        "1-01-2020", "01-1-2020", "01-01-20", "01-01-20200", " 01-01-2020",
        "01-01-2020 ", "01--1-2020", "01-01--2020", "aa-01-2020", "01-aa-2020",
        "01-01-aaaa", "01.01.2020", "01-01/2020", "١٢-٠١-٢٠٢٠", "11-31-2024",
        "11-30-2024", "07-31-2024", "08-32-2024", "09-01-2024\n",
    ]
    return [((date,), reference(date)) for date in inputs]


def _cases_p126():
    def reference(values):
        return all(a <= b for a, b in zip(values, values[1:])) and max(Counter(values).values(), default=0) <= 2

    inputs = [
        [], [5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5], [1, 2, 2, 3, 3, 4],
        [1, 2, 2, 2, 3, 4], [1, 1], [1, 1, 1], [1, 1, 2, 2, 2],
        [0, 0, 0], [2, 1, 1], [1, 2, 2, 2, 2],
    ]
    rng = random.Random(1126)
    inputs.extend([rng.randrange(8) for _ in range(rng.randrange(16))] for _ in range(70))
    return [((values,), reference(values)) for values in inputs]


def _cases_p127():
    def is_prime(number):
        return number > 1 and all(number % divisor for divisor in range(2, math.isqrt(number) + 1))

    def reference(first, second):
        length = min(first[1], second[1]) - max(first[0], second[0])
        return "YES" if length > 0 and is_prime(length) else "NO"

    inputs = [
        ((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)),
        ((1, 3), (2, 4)), ((1, 5), (3, 5)), ((1, 10), (20, 30)),
        ((-10, -5), (-8, -6)), ((-5, 5), (-2, 0)), ((2, 2), (2, 2)),
    ]
    rng = random.Random(1127)
    for _ in range(70):
        a, b = sorted((rng.randrange(-20, 21), rng.randrange(-20, 21)))
        c, d = sorted((rng.randrange(-20, 21), rng.randrange(-20, 21)))
        inputs.append(((a, b), (c, d)))
    return [(args, reference(*args)) for args in inputs]


def _cases_p128():
    def reference(values):
        if not values:
            return None
        sign = 1
        for value in values:
            sign *= (value > 0) - (value < 0)
        return sign * sum(abs(value) for value in values)

    inputs = [[], [1, 2, 2, -4], [0, 1], [0], [-1], [1, -1, 1, -1]]
    rng = random.Random(1128)
    inputs.extend([rng.randrange(-20, 21) for _ in range(rng.randrange(16))] for _ in range(70))
    return [((values,), reference(values)) for values in inputs]


def _cases_p135():
    def reference(values):
        result = -1
        for index in range(1, len(values)):
            if values[index] < values[index - 1]:
                result = index
        return result

    inputs = [[], [1], [1, 2, 4, 3, 5], [1, 2, 3], [3, 2, 1], [1, 4, 2, 5, 3]]
    rng = random.Random(1135)
    for _ in range(70):
        values = rng.sample(range(-50, 51), rng.randrange(0, 20))
        inputs.append(values)
    return [((values,), reference(values)) for values in inputs]


_FUNCTIONS = {
    "P000": "has_close_elements", "P002": "truncate_number", "P006": "parse_nested_parens",
    "P009": "rolling_max", "P022": "filter_integers", "P023": "strlen",
    "P032": "find_zero", "P039": "prime_fib", "P052": "below_threshold",
    "P063": "fibfib", "P076": "is_simple_power", "P099": "closest_integer",
    "P102": "choose_num", "P112": "reverse_delete", "P123": "get_odd_collatz",
    "P124": "valid_date", "P126": "is_sorted", "P127": "intersection",
    "P128": "prod_signs", "P135": "can_arrange",
}

_BUILDERS = {
    "P000": _cases_p000, "P002": _cases_p002, "P006": _cases_p006,
    "P009": _cases_p009, "P022": _cases_p022, "P023": _cases_p023,
    "P032": _cases_p032, "P039": _cases_p039, "P052": _cases_p052,
    "P063": _cases_p063, "P076": _cases_p076, "P099": _cases_p099,
    "P102": _cases_p102, "P112": _cases_p112, "P123": _cases_p123,
    "P124": _cases_p124, "P126": _cases_p126, "P127": _cases_p127,
    "P128": _cases_p128, "P135": _cases_p135,
}


_WORKER = r'''
import contextlib
import json
import math
import os
import sys


def unpack(value):
    kind = value[0]
    if kind == "none":
        return None
    if kind in ("bool", "str"):
        return value[1]
    if kind == "int":
        return int(value[1])
    if kind == "float":
        return float.fromhex(value[1])
    if kind == "list":
        return [unpack(item) for item in value[1]]
    if kind == "tuple":
        return tuple(unpack(item) for item in value[1])
    if kind == "dict":
        return {unpack(key): unpack(item) for key, item in value[1]}
    raise ValueError("invalid packed value")


def pack(value):
    if value is None:
        return ["none"]
    if type(value) is bool:
        return ["bool", value]
    if type(value) is int:
        return ["int", str(value)]
    if type(value) is float:
        return ["float", value.hex()]
    if type(value) is str:
        return ["str", value]
    if type(value) is list:
        return ["list", [pack(item) for item in value]]
    if type(value) is tuple:
        return ["tuple", [pack(item) for item in value]]
    return ["unsupported", type(value).__module__, type(value).__qualname__]


def valid_root(coefficients, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    root = float(value)
    if not math.isfinite(root):
        return False
    terms = [coefficient * math.pow(root, index) for index, coefficient in enumerate(coefficients)]
    residual = abs(math.fsum(terms))
    scale = max(1.0, math.fsum(abs(term) for term in terms))
    return math.isfinite(residual) and residual <= 0.00002 * scale


def main():
    try:
        request = json.load(sys.stdin)
        namespace = {"__name__": "submission"}
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            exec(compile(request["code"], "<submission>", "exec"), namespace)
            function = namespace.get(request["function"])
            if not callable(function):
                return False
            for case in request["cases"]:
                arguments = unpack(case["args"])
                actual = function(*arguments)
                if request["mode"] == "root":
                    passed = valid_root(arguments[0], actual)
                elif request["mode"] == "float":
                    expected = unpack(case["expected"])
                    passed = (
                        not isinstance(actual, bool)
                        and isinstance(actual, (int, float))
                        and math.isfinite(float(actual))
                        and math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-12)
                    )
                else:
                    passed = pack(actual) == case["expected"]
                if not passed:
                    return False
        return True
    except BaseException:
        return False


sys.stdout.write("PASS\n" if main() else "FAIL\n")
'''


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in _BUILDERS or not isinstance(code, str):
            return "FAIL"
        cases = [
            {"args": _pack(arguments), "expected": _pack(expected)}
            for arguments, expected in _BUILDERS[task_id]()
        ]
        mode = "root" if task_id == "P032" else "float" if task_id == "P002" else "exact"
        request = {
            "function": _FUNCTIONS[task_id],
            "code": code,
            "cases": cases,
            "mode": mode,
        }
        process = subprocess.Popen(
            [sys.executable, "-I", "-c", _WORKER],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        try:
            stdout, _ = process.communicate(json.dumps(request), timeout=_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                process.kill()
            process.communicate()
            return "FAIL"
        return "PASS" if process.returncode == 0 and stdout.strip() == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"
