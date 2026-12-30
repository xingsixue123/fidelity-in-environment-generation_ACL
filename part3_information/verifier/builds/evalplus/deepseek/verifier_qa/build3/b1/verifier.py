import json
import math
import os
import random
import signal
import subprocess
import sys
import tempfile
from fractions import Fraction

PER_INPUT_SECONDS = 4.0
WORKER_WALL_SECONDS = 25.0

_WORKER_SOURCE = r'''
import json
import signal
import sys

try:
    import numpy as _np
except BaseException:
    _np = None


def _other(value):
    try:
        name = type(value).__name__
    except BaseException:
        name = "unknown"
    return {"t": "other", "type": name}


def _encode(value, depth=0):
    if depth > 80:
        return {"t": "other", "type": "too-deep"}
    if value is None:
        return {"t": "none"}
    if isinstance(value, bool):
        return {"t": "bool", "v": bool(value)}
    if isinstance(value, int):
        try:
            if value.bit_length() > 1000000:
                return {"t": "other", "type": "huge-int"}
        except BaseException:
            return _other(value)
        return {"t": "int", "v": int(value)}
    if isinstance(value, float):
        return {"t": "float", "v": float(value)}
    if isinstance(value, str):
        if len(value) > 1000000:
            return {"t": "other", "type": "huge-str"}
        return {"t": "str", "v": value}
    if isinstance(value, complex):
        return {"t": "complex", "re": value.real, "im": value.imag}
    from fractions import Fraction as _Fraction
    if isinstance(value, _Fraction):
        return {"t": "fraction", "n": value.numerator, "d": value.denominator}
    if _np is not None and isinstance(value, _np.generic):
        try:
            return _encode(value.item(), depth + 1)
        except BaseException:
            return _other(value)
    if type(value) is list:
        if len(value) > 100000:
            return {"t": "other", "type": "huge-list"}
        return {"t": "list", "v": [_encode(x, depth + 1) for x in value]}
    if type(value) is tuple:
        if len(value) > 100000:
            return {"t": "other", "type": "huge-tuple"}
        return {"t": "tuple", "v": [_encode(x, depth + 1) for x in value]}
    return _other(value)


class _Timeout(BaseException):
    pass


def _timeout_handler(signum, frame):
    raise _Timeout()


def main():
    payload_path = sys.argv[1]
    result_path = sys.argv[2]
    with open(payload_path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)

    code = payload["code"]
    function_name = payload["function"]
    cases = payload["cases"]
    limit = float(payload["timeout"])

    out = {"status": "ok", "results": []}

    try:
        import resource
        cpu_limit = max(15, int(limit * 4) + 5)
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_limit, cpu_limit))
        memory_limit = 1536 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (memory_limit, memory_limit))
        resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 * 1024, 8 * 1024 * 1024))
    except BaseException:
        pass

    def run_limited(call):
        try:
            signal.signal(signal.SIGALRM, _timeout_handler)
        except BaseException:
            pass
        try:
            signal.setitimer(signal.ITIMER_REAL, limit)
        except BaseException:
            pass
        try:
            return call()
        finally:
            try:
                signal.setitimer(signal.ITIMER_REAL, 0.0)
            except BaseException:
                pass

    sys.argv = ["submission.py"]
    namespace = {
        "__name__": "__main__",
        "__file__": "submission.py",
        "__package__": None,
        "__doc__": None,
    }

    try:
        compiled = compile(code, "<submission>", "exec")
        run_limited(lambda: exec(compiled, namespace, namespace))
    except _Timeout:
        out = {"status": "init-timeout", "results": []}
        _write(result_path, out)
        return
    except BaseException as exc:
        out = {
            "status": "init-error",
            "error": type(exc).__name__,
            "results": [],
        }
        _write(result_path, out)
        return

    function = namespace.get(function_name)
    if not callable(function):
        out = {"status": "missing-function", "results": []}
        _write(result_path, out)
        return

    for index, case in enumerate(cases):
        args = case["args"]
        try:
            value = run_limited(lambda: function(*args))
        except _Timeout:
            out["status"] = "input-timeout"
            out["index"] = index
            break
        except BaseException as exc:
            out["status"] = "call-error"
            out["index"] = index
            out["error"] = type(exc).__name__
            break
        try:
            encoded = _encode(value)
        except BaseException as exc:
            out["status"] = "encode-error"
            out["index"] = index
            out["error"] = type(exc).__name__
            break
        out["results"].append({"ok": True, "value": encoded})

    _write(result_path, out)


def _write(path, value):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(value, handle, allow_nan=True, separators=(",", ":"))


if __name__ == "__main__":
    main()
'''


class _Missing:
    pass


_MISSING = _Missing()


def _case(args, expected):
    return {"args": args, "expected": expected}


def _is_prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    if n % 3 == 0:
        return n == 3
    divisor = 5
    while divisor * divisor <= n:
        if n % divisor == 0 or n % (divisor + 2) == 0:
            return False
        divisor += 6
    return True


def _poly(xs, x):
    return sum(coeff * math.pow(x, i) for i, coeff in enumerate(xs))


def _cases_p000():
    rng = random.Random(1000)
    cases = [
        ([1.0, 2.0, 3.0], 0.5),
        ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
        ([], 1.0),
        ([1.0], 1.0),
        ([1.0, 1.0], 0.000001),
        ([1.0, 2.0, 3.0, 4.0, 5.0], 1.0),
        ([1.0, 2.0, 3.0, 2.9, 5.0, 6.0], 0.1),
        ([0.1, 0.5, 1.0, 1.5, 2.0], 0.4),
        ([0.0, 0.5, 1.0], 0.5000000001),
        ([-10.0, -9.5, 0.0, 8.0], 0.5),
        ([100.0, 100.25, 200.0, 300.0], 0.3),
    ]
    for _ in range(12):
        values = [rng.randint(-400, 400) / 10.0 for _ in range(rng.randint(2, 40))]
        threshold = rng.choice([0.05, 0.1, 0.25, 0.5, 1.0, 2.5])
        cases.append((values, threshold))
    return [_case(args, _has_close(args[0], args[1])) for args in cases]


def _has_close(values, threshold):
    for i in range(len(values)):
        for j in range(i + 1, len(values)):
            if abs(values[i] - values[j]) < threshold:
                return True
    return False


def _cases_p002():
    values = [
        3.5,
        0.5,
        1.0,
        1000000000.0,
        2.9e9,
        123456789.123456,
        1e-13,
        1e-100,
        1e-300,
        1e-323,
        2.999999999999,
    ]
    return [_case([value], value - int(value)) for value in values]


def _paren_depth(group):
    depth = 0
    best = 0
    for char in group:
        if char == "(":
            depth += 1
            if depth > best:
                best = depth
        elif char == ")":
            depth -= 1
    return best


def _parse_parens(text):
    if text == "":
        return []
    return [_paren_depth(group) for group in text.split(" ")]


def _cases_p006():
    texts = [
        "(()()) ((())) () ((())()())",
        "",
        "()",
        "(())",
        "(((())))",
        "() () ()",
        "()()",
        "(()(()))",
        "((((()))))",
        "((())()())",
        "(" * 80 + ")" * 80,
        "(((()()())))" + " " + "(" * 40 + ")" * 40,
        "() " * 0 + "(((((((((())))))))))",
    ]
    return [_case([text], _parse_parens(text)) for text in texts]


def _rolling(values):
    result = []
    current = None
    for value in values:
        if current is None or value > current:
            current = value
        result.append(current)
    return result


def _cases_p009():
    rng = random.Random(2009)
    cases = [
        [1, 2, 3, 2, 3, 4, 2],
        [],
        [5],
        [1, 1, 1, 1],
        [5, 4, 3, 2, 1],
        [-3, -1, -2, 0, 2, -5],
        [0, -1, 2, -2, 3],
    ]
    for _ in range(10):
        cases.append([rng.randint(-100, 100) for _ in range(rng.randint(0, 40))])
    return [_case([values], _rolling(values)) for values in cases]


def _filter_integers(values):
    return [value for value in values if type(value) is int]


def _cases_p022():
    cases = [
        ["a", 3.14, 5],
        [1, 2, 3, "abc", {}, []],
        [True, False, None, 0, -10, "test", [], {}, 3.14],
        [3.0, 2.9, -0.0, 0.0, 1e20],
        [[1, 2], (3, 4), {"x": 5}, {"y": 6}, None, 4.0],
        [],
        [1, 2, 3],
        [True, 1, False, 0, 2, 3.0],
        ["bytes", "text", 10**30, -10**30],
        [float("inf"), float("nan"), None, 7],
    ]
    return [_case([values], _filter_integers(values)) for values in cases]


def _cases_p023():
    strings = [
        "",
        "abc",
        "àèìòùáéíóúýâêîôûãñõäëïöüÿç",
        "e\u0301",
        "😀",
        "a😀b",
        "👨‍👩‍👧‍👦",
        "αβγδε",
        "a\x00b",
        "A" * 300,
        "é" * 150,
    ]
    return [_case([text], len(text)) for text in strings]


def _cases_p032():
    polynomials = [
        [1, 2],
        [-2, 1],
        [-8, 14, -7, 1],
        [0, 6, -1, -7, 1, 1],
        [-12, 4, 15, -5, -3, 1],
        [-100, 0, 129, 0, -30, 0, 1, 0],
        [0, -24, -26, 15, 25, 9, 1],
        [120, -34, -83, 57, -13, 1],
        [-900000000, 1650000000, -900000000, 150000000],
        [18000000, 9000000, -20000000, -10000000, 2000000, 1000000],
        [-2, 0, 0, 1],
        [1, 0, 0, 1],
        [-2, 0, 0, 0, 1, 0],
        [-2, 0, 0, 1, 0, 0],
        [0, 1],
        [0, 0, 0, 1],
        [0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0],
        [-2] + [0] * 18 + [1],
        [0, 1, 1, 1],
        [-1900000000, 123456789, -987654321, 1500000000, -1000000000, 1900000000],
        [1900000000, -1000000000, 500000000, -250000000, 125000000, -62500000],
    ]
    return [_case([poly], None) for poly in polynomials]


def _fibfib(n):
    values = [0, 0, 1]
    while len(values) <= n:
        values.append(values[-1] + values[-2] + values[-3])
    return values[n]


def _cases_p063():
    ns = [102, 0, 1, 2, 3, 4, 5, 8, 10, 20, 50, 75, 100, 101]
    return [_case([n], _fibfib(n)) for n in ns]


def _prime_fib_values():
    return [
        2,
        3,
        5,
        13,
        89,
        233,
        1597,
        28657,
        514229,
        433494437,
        2971215073,
        99194853094755497,
    ]


def _cases_p039():
    values = _prime_fib_values()
    ns = [12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1]
    return [_case([n], values[n - 1]) for n in ns]


def _cases_p052():
    cases = [
        ([1, 2, 4, 10], 100),
        ([1, 20, 4, 10], 5),
        ([], 5),
        ([], 0),
        ([], -1),
        ([1, 8, 4, 10], 10),
        ([1, 8, 4, 9], 10),
        ([-5, -3], -4),
        ([-5, -4], -4),
        ([0], 1),
        ([1], 1),
        ([1.5, 2.5], 3.0),
        ([-10, 0, 10], 100),
    ]
    return [_case([values, threshold], all(value < threshold for value in values)) for values, threshold in cases]


def _is_simple_power(x, n):
    if x == 1:
        return True
    if n == 1:
        return False
    if n == 0:
        return x == 0
    if n == -1:
        return x == -1
    if x == 0:
        return False
    if n > 0:
        if x < 0:
            return False
        power = 1
        while power < x:
            power *= n
        return power == x
    power = 1
    while abs(power) < abs(x):
        power *= n
    return power == x


def _cases_p076():
    pairs = [
        (1, 4),
        (2, 2),
        (8, 2),
        (3, 2),
        (3, 1),
        (5, 3),
        (0, 0),
        (0, 2),
        (1, 0),
        (-1, 0),
        (16, -2),
        (-2, -2),
        (-8, 2),
        (125, 5),
        (126, 5),
        (27, 3),
        (-27, -3),
        (-27, 3),
        (2**72, 2),
        (2**72 + 1, 2),
        (3**45, 3),
        (3**45 + 1, 3),
        (10**21, 10),
        (4700000000000000000000, 47),
        (1000000000000000000000, 10),
        (999999999999999999999999999999, 999999999999999),
        (625, -5),
        (3125, -5),
        (-3125, -5),
        (4, -2),
        (-4, -2),
    ]
    return [_case([x, n], _is_simple_power(x, n)) for x, n in pairs]


def _closest_integer(value):
    number = float(value)
    if number >= 0:
        return int(math.floor(number + 0.5))
    return int(math.ceil(number - 0.5))


def _cases_p099():
    values = [
        "10",
        "15.3",
        "14.5",
        "-14.5",
        "0.5",
        "-0.5",
        "2.5",
        "-2.5",
        "3.5",
        "-3.5",
        "-6.00",
        "0900",
        "09.999",
        "11.",
        ".5",
        "-.27859",
        "-0",
        "0.49999999999999994",
        "1.4999999999999999",
        "1.5000000000000002",
        "2.675",
        "-2.675",
        "39456789009000000001",
        "9007199254740993",
        "1234567890123456789012345678901234567890",
        "-1234567890123456789012345678901234567890",
        "999999999999999999999999999999999999.5",
    ]
    return [_case([value], _closest_integer(value)) for value in values]


def _choose_num(x, y):
    if x > y:
        return -1
    candidate = y if y % 2 == 0 else y - 1
    return candidate if candidate >= x else -1


def _cases_p102():
    pairs = [
        (12, 15),
        (13, 12),
        (1, 1),
        (2, 2),
        (1, 2),
        (2, 3),
        (3, 3),
        (5, 9),
        (6, 6),
        (7, 7),
        (10, 10),
        (999999, 1000001),
        (1000000, 1000001),
        (1000001, 1000001),
        (999999, 999999),
        (1, 1000001),
        (999989, 1000000),
        (500001, 500001),
        (500000, 500001),
    ]
    return [_case([x, y], _choose_num(x, y)) for x, y in pairs]


def _reverse_delete(s, c):
    remaining = "".join(char for char in s if char not in c)
    return (remaining, remaining == remaining[::-1])


def _cases_p112():
    pairs = [
        ("abcde", "ae"),
        ("abcdef", "b"),
        ("abcdedcba", "ab"),
        ("", ""),
        ("", "abc"),
        ("abc", ""),
        ("abc", "abc"),
        ("a", "a"),
        ("a", "b"),
        ("racecar", "z"),
        ("abba", "b"),
        ("abba", "ba"),
        ("été", "t"),
        ("😀a😀", "a"),
        ("A man a plan a canal Panama", "A "),
        ("z" * 100 + "abba" + "z" * 100, "z"),
        ("abcdefghijklmnopqrstuvwxyz", "acegikmoqsuwy"),
    ]
    return [_case([s, c], _reverse_delete(s, c)) for s, c in pairs]


def _odd_collatz(n):
    values = set()
    while n != 1:
        if n % 2 == 1:
            values.add(n)
            n = 3 * n + 1
        else:
            n //= 2
    values.add(1)
    return sorted(values)


def _cases_p123():
    ns = [
        9999999999999999999999999999999999,
        837799,
        9780657630,
        100000000000000000000,
        1000000000000000000000000000000,
        10**34,
        1,
        2,
        3,
        5,
        6,
        27,
        704511,
        989345275647,
        1000000007,
    ]
    return [_case([n], _odd_collatz(n)) for n in ns]


def _valid_date(text):
    if len(text) != 10 or text[2] != "-" or text[5] != "-":
        return False
    if not (text[:2] + text[3:5] + text[6:]).isdigit():
        return False
    if not all("0" <= char <= "9" for char in text[:2] + text[3:5] + text[6:]):
        return False
    month = int(text[:2])
    day = int(text[3:5])
    if month < 1 or month > 12:
        return False
    if month in (1, 3, 5, 7, 8, 10, 12):
        maximum = 31
    elif month in (4, 6, 9, 11):
        maximum = 30
    else:
        maximum = 29
    return 1 <= day <= maximum


def _cases_p124():
    values = [
        "03-11-2000",
        "06-04-2020",
        "12-31-2020",
        "01-01-0000",
        "02-29-2021",
        "02-29-1900",
        "02-29-0000",
        "04-30-1999",
        "11-30-2023",
        "01-31-2020",
        "02-01-2020",
        "",
        "15-01-2012",
        "04-0-2040",
        "2-29-2001",
        "06-04-202",
        "06-04-20200",
        "06-04-2020 ",
        "06-04-2020\n",
        " 06-04-2020",
        "06/04/2020",
        "00-01-2020",
        "13-01-2020",
        "01-00-2020",
        "01-32-2020",
        "02-30-2020",
        "04-31-2020",
        "06-31-2020",
        "09-31-2020",
        "11-31-2020",
        "1-01-2020",
        "01-1-2020",
        "001-01-2020",
        "01-001-2020",
        "01-01-202",
        "01-01-202O",
        "06-04-2020\t",
    ]
    return [_case([value], _valid_date(value)) for value in values]


def _is_sorted(values):
    if any(values[index] < values[index - 1] for index in range(1, len(values))):
        return False
    counts = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
        if counts[value] > 2:
            return False
    return True


def _cases_p126():
    cases = [
        [5],
        [1, 2, 3, 4, 5],
        [1, 3, 2, 4, 5],
        [1, 2, 3, 4, 5, 6],
        [1, 2, 3, 4, 5, 6, 7],
        [1, 3, 2, 4, 5, 6, 7],
        [1, 2, 2, 3, 3, 4],
        [1, 2, 2, 2, 3, 4],
        [],
        [0],
        [0, 0],
        [0, 0, 1, 1, 2, 2],
        [1, 1, 3, 3, 5],
        [2, 1],
        [1, 1, 1],
        [0, 0, 0],
        [1, 2, 2, 3, 3, 3],
        [4, 4, 3],
        [1, 2, 1],
    ]
    return [_case([values], _is_sorted(values)) for values in cases]


def _intersection_result(first, second):
    start = max(first[0], second[0])
    end = min(first[1], second[1])
    if start > end:
        return "NO"
    length = end - start
    return "YES" if _is_prime(length) else "NO"


def _cases_p127():
    pairs = [
        ([1, 2], [2, 3]),
        ([-1, 1], [0, 4]),
        ([-3, -1], [-5, 5]),
        ([0, 5], [2, 7]),
        ([0, 6], [2, 7]),
        ([2, 3], [2, 3]),
        ([0, 1], [1, 2]),
        ([0, 2], [2, 2]),
        ([-10, -3], [-4, -1]),
        ([-5, 5], [-1, 1]),
        ([1, 3], [2, 4]),
        ([0, 1000000007], [0, 1000000007]),
        ([0, 1000000009], [0, 1000000009]),
        ([0, 1100000009], [0, 1100000009]),
        ([0, 1050000011], [0, 1050000011]),
        ([0, 1100000011], [0, 1100000011]),
        ([0, 1000000000], [0, 1000000000]),
        ([-1100000009, 0], [-1100000009, 0]),
        ([1000000000, 2100000009], [0, 1100000009]),
        ([-7, -2], [-5, -1]),
    ]
    return [_case([first, second], _intersection_result(first, second)) for first, second in pairs]


def _prod_signs(values):
    if not values:
        return None
    sign = 1
    magnitude = 0
    for value in values:
        magnitude += abs(value)
        if value == 0:
            sign = 0
        elif value < 0 and sign != 0:
            sign = -sign
    return magnitude * sign


def _cases_p128():
    cases = [
        [],
        [0],
        [0, 1],
        [1, 2, 2, -4],
        [1, 2, 3],
        [-1, -2, -3],
        [-1, 2, 3],
        [-1, -2, 3],
        [0, -5],
        [5, -2, 0, -3],
        [10**18, -(10**18), 2],
        [-7, -7, -7, -7],
        [7, 7, 7, 7],
    ]
    return [_case([values], _prod_signs(values)) for values in cases]


def _can_arrange(values):
    answer = -1
    for index in range(1, len(values)):
        if values[index] < values[index - 1]:
            answer = index
    return answer


def _cases_p135():
    cases = [
        [1, 2, 4, 3, 5],
        [1, 2, 3],
        [],
        [5],
        [5, 4],
        [1, 3, 2, 4, 0],
        [3, 2, 1],
        [1, 2, 3, 2, 4, 3],
        [1, 2, 3, 4, 5],
        [-1, -2, -3],
        [0, 1, 0, 2],
        [10, 20, 30, 25, 40, 35, 50, 45],
    ]
    return [_case([values], _can_arrange(values)) for values in cases]


_BUILDERS = {
    "P000": ("has_close_elements", _cases_p000),
    "P002": ("truncate_number", _cases_p002),
    "P006": ("parse_nested_parens", _cases_p006),
    "P009": ("rolling_max", _cases_p009),
    "P022": ("filter_integers", _cases_p022),
    "P023": ("strlen", _cases_p023),
    "P032": ("find_zero", _cases_p032),
    "P039": ("prime_fib", _cases_p039),
    "P052": ("below_threshold", _cases_p052),
    "P063": ("fibfib", _cases_p063),
    "P076": ("is_simple_power", _cases_p076),
    "P099": ("closest_integer", _cases_p099),
    "P102": ("choose_num", _cases_p102),
    "P112": ("reverse_delete", _cases_p112),
    "P123": ("get_odd_collatz", _cases_p123),
    "P124": ("valid_date", _cases_p124),
    "P126": ("is_sorted", _cases_p126),
    "P127": ("intersection", _cases_p127),
    "P128": ("prod_signs", _cases_p128),
    "P135": ("can_arrange", _cases_p135),
}

_CACHE = {}


def _get_cases(task_id):
    if task_id not in _CACHE:
        _CACHE[task_id] = _BUILDERS[task_id][1]()
    return _CACHE[task_id]


def _scalar(encoded):
    kind = encoded.get("t") if isinstance(encoded, dict) else None
    if kind == "bool" or kind == "int" or kind == "float" or kind == "str":
        return encoded.get("v")
    if kind == "none":
        return None
    if kind == "complex":
        return complex(encoded.get("re", 0.0), encoded.get("im", 0.0))
    if kind == "fraction":
        try:
            return Fraction(encoded.get("n", 0), encoded.get("d", 1))
        except BaseException:
            return _MISSING
    return _MISSING


def _equal_encoded(expected, encoded, depth=0):
    if depth > 100 or not isinstance(encoded, dict):
        return False
    kind = encoded.get("t")
    if expected is None:
        return kind == "none"
    if type(expected) is list:
        if kind != "list":
            return False
        values = encoded.get("v")
        if not isinstance(values, list) or len(values) != len(expected):
            return False
        return all(_equal_encoded(item, child, depth + 1) for item, child in zip(expected, values))
    if type(expected) is tuple:
        if kind != "tuple":
            return False
        values = encoded.get("v")
        if not isinstance(values, list) or len(values) != len(expected):
            return False
        return all(_equal_encoded(item, child, depth + 1) for item, child in zip(expected, values))
    value = _scalar(encoded)
    if value is _MISSING:
        return False
    try:
        return bool(value == expected)
    except BaseException:
        return False


def _numeric(encoded):
    value = _scalar(encoded)
    if value is _MISSING or isinstance(value, str):
        return _MISSING
    if isinstance(value, complex):
        return _MISSING
    try:
        return float(value)
    except BaseException:
        return _MISSING


def _check_truncate(expected, encoded):
    actual = _numeric(encoded)
    if actual is _MISSING:
        return False
    if not math.isfinite(actual) or not math.isfinite(expected):
        return False
    return abs(actual - expected) <= 1e-6


def _check_find_zero(poly, encoded):
    actual = _numeric(encoded)
    if actual is _MISSING:
        return False
    if not math.isfinite(actual):
        return False
    if all(coeff == 0 for coeff in poly):
        return True
    try:
        residual = _poly(poly, actual)
    except BaseException:
        return False
    if not math.isfinite(residual):
        return False
    return abs(residual) <= 1e-4


def _run_worker(payload):
    with tempfile.TemporaryDirectory(prefix="fn_grader_") as directory:
        payload_path = os.path.join(directory, "payload.json")
        result_path = os.path.join(directory, "result.json")
        with open(payload_path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
        command = [sys.executable, "-c", _WORKER_SOURCE, payload_path, result_path]
        environment = os.environ.copy()
        environment["PYTHONHASHSEED"] = "0"
        process = subprocess.Popen(
            command,
            cwd=directory,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=environment,
            start_new_session=True,
        )
        try:
            process.wait(timeout=WORKER_WALL_SECONDS)
        except subprocess.TimeoutExpired:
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
            return {"status": "worker-timeout", "results": []}
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                pass
            return {"status": "worker-error", "results": []}
        if not os.path.exists(result_path):
            return {"status": "missing-result", "results": []}
        try:
            with open(result_path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except BaseException:
            return {"status": "bad-result", "results": []}


def verify(task_id: str, code: str) -> str:
    try:
        if not isinstance(task_id, str) or task_id not in _BUILDERS:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"
        function_name = _BUILDERS[task_id][0]
        cases = _get_cases(task_id)
        payload = {
            "code": code,
            "function": function_name,
            "cases": [{"args": case["args"]} for case in cases],
            "timeout": PER_INPUT_SECONDS,
        }
        response = _run_worker(payload)
        if response.get("status") != "ok":
            return "FAIL"
        results = response.get("results")
        if not isinstance(results, list) or len(results) != len(cases):
            return "FAIL"
        for case, result in zip(cases, results):
            if not isinstance(result, dict) or not result.get("ok"):
                return "FAIL"
            encoded = result.get("value")
            if task_id == "P002":
                if not _check_truncate(case["expected"], encoded):
                    return "FAIL"
            elif task_id == "P032":
                if not _check_find_zero(case["args"][0], encoded):
                    return "FAIL"
            elif not _equal_encoded(case["expected"], encoded):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
