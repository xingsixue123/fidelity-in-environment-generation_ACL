"""Subprocess grader for the twenty function tasks in this package."""

import json
import math
import os
import random
import subprocess
import sys
import tempfile
from decimal import Decimal
from fractions import Fraction


NAMES = {
    "P000": "has_close_elements", "P002": "truncate_number",
    "P006": "parse_nested_parens", "P009": "rolling_max",
    "P022": "filter_integers", "P023": "strlen", "P032": "find_zero",
    "P039": "prime_fib", "P052": "below_threshold", "P063": "fibfib",
    "P076": "is_simple_power", "P099": "closest_integer",
    "P102": "choose_num", "P112": "reverse_delete",
    "P123": "get_odd_collatz", "P124": "valid_date",
    "P126": "is_sorted", "P127": "intersection",
    "P128": "prod_signs", "P135": "can_arrange",
}


WORKER = r'''
import decimal
import fractions
import json
import numbers
import os
import signal
import sys

def timed_out(signum, frame):
    raise TimeoutError("per-input time limit")

def arm():
    signal.signal(signal.SIGALRM, timed_out)
    signal.setitimer(signal.ITIMER_REAL, 4.0)

def disarm():
    signal.setitimer(signal.ITIMER_REAL, 0.0)

def encode(x):
    if x is None:
        return ["none"]
    if type(x) is list:
        return ["list", [encode(y) for y in x]]
    if type(x) is tuple:
        return ["tuple", [encode(y) for y in x]]
    if isinstance(x, str):
        return ["str", x]
    if isinstance(x, bool):
        return ["bool", bool(x)]
    if isinstance(x, decimal.Decimal):
        return ["decimal", str(x)]
    if isinstance(x, fractions.Fraction):
        return ["fraction", x.numerator, x.denominator]
    if isinstance(x, numbers.Integral):
        return ["int", int(x)]
    if isinstance(x, numbers.Real):
        return ["float", float(x)]
    if isinstance(x, numbers.Complex):
        return ["complex", float(x.real), float(x.imag)]
    # numpy scalar types do not all register with numbers' ABCs.
    if type(x).__module__.startswith("numpy") and hasattr(x, "item"):
        y = x.item()
        if y is not x:
            return encode(y)
    return ["unsupported"]

def main():
    source_path, cases_path, result_path, name = sys.argv[1:]
    with open(source_path, encoding="utf-8") as f:
        source = f.read()
    with open(cases_path, encoding="utf-8") as f:
        cases = json.load(f)
    env = {"__name__": "submission", "__file__": source_path}
    arm()
    try:
        exec(compile(source, source_path, "exec"), env)
    finally:
        disarm()
    fn = env.get(name)
    if not callable(fn):
        raise TypeError("required function is missing")
    answers = []
    for args in cases:
        arm()
        try:
            answer = fn(*args)
            encoded = encode(answer)
        finally:
            disarm()
        answers.append(encoded)
    with open(result_path, "w", encoding="utf-8") as f:
        json.dump(answers, f, allow_nan=False)

if __name__ == "__main__":
    main()
'''


def _prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    for d in range(3, math.isqrt(n) + 1, 2):
        if n % d == 0:
            return False
    return True


def _poly(xs, x):
    # This deliberately matches the helper shipped with P032.
    return sum(coeff * math.pow(x, i) for i, coeff in enumerate(xs))


def _reference(task, args):
    if task == "P000":
        numbers, threshold = args
        return any(abs(a - b) < threshold for i, a in enumerate(numbers)
                   for b in numbers[i + 1:])
    if task == "P002":
        return args[0] - int(args[0])
    if task == "P006":
        s = args[0]
        if not s:
            return []
        result = []
        for group in s.split(" "):
            depth = maximum = 0
            for ch in group:
                depth += 1 if ch == "(" else -1
                maximum = max(maximum, depth)
            result.append(maximum)
        return result
    if task == "P009":
        out = []
        maximum = None
        for n in args[0]:
            maximum = n if maximum is None else max(maximum, n)
            out.append(maximum)
        return out
    if task == "P022":
        return [x for x in args[0] if type(x) is int]
    if task == "P023":
        return len(args[0])
    if task == "P039":
        return (2, 3, 5, 13, 89, 233, 1597, 28657, 514229,
                433494437, 2971215073, 99194853094755497)[args[0] - 1]
    if task == "P052":
        return all(x < args[1] for x in args[0])
    if task == "P063":
        n = args[0]
        if n < 3:
            return (0, 0, 1)[n]
        a, b, c = 0, 0, 1
        for _ in range(3, n + 1):
            a, b, c = b, c, a + b + c
        return c
    if task == "P076":
        x, n = args
        if x == 1:
            return True
        if n in (0, 1):
            return x == n
        value = n
        while abs(value) < abs(x):
            value *= n
        return value == x
    if task == "P099":
        x = float(args[0])
        return int(math.copysign(math.floor(abs(x) + 0.5), x))
    if task == "P102":
        x, y = args
        candidate = y if y % 2 == 0 else y - 1
        return candidate if candidate >= x else -1
    if task == "P112":
        s, c = args
        result = "".join(ch for ch in s if ch not in c)
        return result, result == result[::-1]
    if task == "P123":
        n = args[0]
        odds = []
        while True:
            if n % 2:
                odds.append(n)
            if n == 1:
                return sorted(odds)
            n = n // 2 if n % 2 == 0 else 3 * n + 1
    if task == "P124":
        s = args[0]
        if (len(s) != 10 or s[2] != "-" or s[5] != "-" or
                any(ch not in "0123456789" for ch in s[:2] + s[3:5] + s[6:])):
            return False
        month, day = int(s[:2]), int(s[3:5])
        if month < 1 or month > 12 or day < 1:
            return False
        limit = 29 if month == 2 else 30 if month in (4, 6, 9, 11) else 31
        return day <= limit
    if task == "P126":
        lst = args[0]
        return (all(a <= b for a, b in zip(lst, lst[1:])) and
                all(not (lst[i] == lst[i + 1] == lst[i + 2])
                    for i in range(len(lst) - 2)))
    if task == "P127":
        (a, b), (c, d) = args
        return "YES" if _prime(min(b, d) - max(a, c)) else "NO"
    if task == "P128":
        arr = args[0]
        if not arr:
            return None
        if 0 in arr:
            return 0
        sign = -1 if sum(n < 0 for n in arr) % 2 else 1
        return sign * sum(abs(n) for n in arr)
    if task == "P135":
        arr = args[0]
        return max((i for i in range(1, len(arr)) if arr[i] < arr[i - 1]),
                   default=-1)
    raise ValueError("P032 uses a residual check")


def _polynomial_cases():
    out = [
        [1, 2], [-6, 11, -6, 1], [0, 0], [0] * 8,
        [2, -3], [1, 0, 0, 1], [-1, 1, 0, 0],
        [1, -2, 1, 0], [-1, 1, 1, 1],
        [-1, 2, 0, 0], [1, 2, 0, 0],
        [-1, 1, 1, 1, 1, 1], [1, 1, 0, 1],
        [-2, 0, 0, 1], [7, -11, 0, 3],
        [-1900000000, 1900000000, 0, 0],
        [-1900000000, 950000000, 0, 0],
        [-1900000000, 0, 0, 1000000000],
    ]
    rng = random.Random(32032)
    # A root at +1 or -1 with large, dense coefficients.
    for length in (4, 6, 8, 12, 16, 20):
        for root in (1, -1):
            coeffs = [0] + [rng.randint(-60_000_000, 60_000_000)
                            for _ in range(length - 1)]
            coeffs[0] = -sum(c * root ** i for i, c in enumerate(coeffs) if i)
            out.append(coeffs)
    # Fractional roots with integer coefficients and zeros in the listed top slot.
    for q in ([3, -5, 2, 0], [-9, 15, -6, 0],
              [-7, 14, 0, 0, 0, 0], [123456789, -246913578, 0, 0]):
        out.append(q)
    return [[coeffs] for coeffs in out]


def _cases(task):
    rng = random.Random(91007 + int(task[1:]))
    if task == "P000":
        cases = [([], .5), ([1.0], .5), ([1.0, 2.0, 3.0, 4.0, 5.0], 1.0),
                 ([1.0, 2.0, 3.0, 2.9, 5.0, 6.0], .1),
                 ([.1, .5, 1.0, 1.5, 2.0], .4),
                 ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], .3),
                 ([0.0, 0.0], .00001), ([-.1, .1], .2)]
        for _ in range(30):
            cases.append(([rng.randint(-100, 100) / 10 for _ in range(rng.randrange(2, 41))],
                          rng.choice([.01, .1, .2, .5, 1.0, 3.0])))
        return cases
    if task == "P002":
        return [(x,) for x in (.5, 3.5, 1.0, 1_000_000_000.0, 2.9e9,
                              .0000000000001, 1e-30, 1e-100, 1e-323,
                              123.456789, 99.999999, .999999999,
                              1000000.125, 2900000000.75)]
    if task == "P006":
        cases = [("",), ("()",), ("(()()) ((())) () ((())()())",)]
        for _ in range(25):
            groups = []
            for _ in range(rng.randrange(1, 12)):
                depth = rng.randrange(1, 14)
                groups.append("(" * depth + ")" * depth)
            cases.append((" ".join(groups),))
        cases += [("()(()) (()())",), ("(()(())) (()())() (())",)]
        return cases
    if task == "P009":
        cases = [([],), ([1],), ([1, 2, 3, 2, 3, 4, 2],),
                 ([-4, -8, -2, -10],), ([0, 0, 0],)]
        for _ in range(25):
            cases.append(([rng.randrange(-100, 101) for _ in range(rng.randrange(1, 41))],))
        return cases
    if task == "P022":
        cases = [([],), ([1, 2, 3, "abc", {}, []],),
                 ([True, False, None, 0, -10, "test", [], {}, 3.14],),
                 ([3.0, -2.0, 3, -2, [4], {"a": 5}],),
                 ([True, 1, False, 0, 0.0],)]
        pool = [True, False, None, 0, 1, -4, 123, 3.0, 2.5, "5", "", [], [2], {}]
        for _ in range(20):
            cases.append(([rng.choice(pool) for _ in range(rng.randrange(0, 30))],))
        return cases
    if task == "P023":
        words = ["", "abc", "é", "汉字", "🙂", "a\u0301",
                 "àèìòùáéíóúýâêîôûãñõäëïöüÿç", "\n\t\0", "a" * 300]
        words += ["".join(rng.choice("abcéñΩ中🙂") for _ in range(rng.randrange(0, 301)))
                  for _ in range(20)]
        return [(w,) for w in words]
    if task == "P032":
        return _polynomial_cases()
    if task == "P039":
        return [(n,) for n in range(1, 13)]
    if task == "P052":
        cases = [([], 5), ([], 0), ([], -1), ([1, 8, 4, 10], 10),
                 ([1, 2, 4, 10], 100), ([-5, -4], -3), ([0], 0)]
        for _ in range(30):
            cases.append(([rng.randrange(-20, 21) for _ in range(rng.randrange(0, 41))],
                          rng.randrange(-20, 21)))
        return cases
    if task == "P063":
        return [(n,) for n in [0, 1, 2, 3, 4, 5, 8, 10, 20, 30, 50, 75, 100, 101, 102]]
    if task == "P076":
        cases = [(x, n) for x, n in [(0, 0), (0, 2), (1, 0), (-1, 0),
                 (16, -2), (-2, -2), (-8, 2), (125, 5), (64, 4),
                 (2**72, 2), (2**72 - 1, 2), (3**45, 3),
                 (3**45 + 1, 3), (-3**37, -3), (1, -1), (-1, -1),
                 (3, 1), (0, -1), (-27, -3), (27, -3)]]
        for _ in range(30):
            n = rng.choice([-10, -7, -3, -2, 2, 3, 5, 10, 1000003])
            k = rng.randrange(1, 20 if abs(n) < 10 else 5)
            value = n ** k
            cases.append((value + rng.choice([0, 0, 0, 1, -1]), n))
        return cases
    if task == "P099":
        values = ["10", "15.3", "14.5", "-14.5", "-6.00", "0900", "09.999",
                  "11.", ".5", "-.27859", "-0", "0.5", "-0.5", "1.4999999",
                  "-1.5000001", "39456789009000000001", "99999999999999999999",
                  "00000000000000000000000015.5", "-0000000000000003.5"]
        for _ in range(30):
            whole = rng.randrange(-100000, 100000)
            frac = rng.choice(["0", "1", "49", "5", "50", "51", "99"])
            values.append(f"{whole}.{frac}")
        return [(v,) for v in values]
    if task == "P102":
        cases = [(12, 15), (13, 12), (1, 1), (1, 2), (2, 2),
                 (1000001, 1000001), (1, 1000001)]
        for _ in range(35):
            x = rng.randrange(1, 1_000_002)
            y = max(1, min(1_000_001, x + rng.randrange(-100, 12001)))
            cases.append((x, y))
        return cases
    if task == "P112":
        cases = [("", ""), ("abcde", "ae"), ("abcdef", "b"),
                 ("abcdedcba", "ab"), ("aaaa", "a"), ("aba", ""),
                 ("AaA", "a"), ("éaé", "a"), ("abc", "abc")]
        for _ in range(30):
            s = "".join(rng.choice("abcdeA! ") for _ in range(rng.randrange(0, 41)))
            c = "".join(rng.choice("abcdeA! ") for _ in range(rng.randrange(0, 7)))
            cases.append((s, c))
        return cases
    if task == "P123":
        numbers = [1, 2, 3, 5, 7, 27, 97, 871, 6171, 999999,
                   10**12 + 39, 10**20 + 9, 10**34 + 17, 2**112]
        numbers += [rng.randrange(1, 10**7) for _ in range(15)]
        return [(n,) for n in numbers]
    if task == "P124":
        values = ["", "03-11-2000", "15-01-2012", "04-0-2040", "2-29-2001",
                  "06-04-202", "06-04-2020 ", "06-04-2020\n", "06/04/2020",
                  "02-29-2021", "02-30-2020", "04-31-2020", "12-31-0000",
                  "00-10-2020", "13-01-2020", "01-00-2020", "01-32-2020",
                  "09-31-9999", "11-30-0001", "01-01-9999", "1a-01-2020",
                  "01-01-12345", "01-01-001", " 01-01-2020"]
        for _ in range(40):
            values.append(f"{rng.randrange(0, 15):02d}-{rng.randrange(0, 35):02d}-{rng.randrange(0, 10000):04d}")
        return [(v,) for v in values]
    if task == "P126":
        cases = [([],), ([5],), ([1, 2, 2, 3, 3, 4],),
                 ([1, 2, 2, 2, 3, 4],), ([1, 3, 2, 4],),
                 ([0, 0],), ([0, 0, 0],)]
        for _ in range(35):
            values = [rng.randrange(0, 20) for _ in range(rng.randrange(0, 41))]
            if rng.randrange(2):
                values.sort()
            cases.append((values,))
        return cases
    if task == "P127":
        lengths = [0, 1, 2, 3, 4, 5, 17, 19, 21, 97, 99, 101,
                   99991, 1000000007, 1000000008, 1000000009,
                   1100000000, 1100000001, 1100000007, 1100000009]
        cases = [([0, length], [0, length + 5]) for length in lengths]
        cases += [([1, 2], [2, 3]), ([-3, -1], [-5, 5]),
                  ([0, 1], [5, 8]), ([-10, 10], [-8, -3])]
        for _ in range(25):
            a = rng.randrange(-10000, 10000)
            b = a + rng.randrange(0, 30000)
            c = rng.randrange(-10000, 10000)
            d = c + rng.randrange(0, 30000)
            cases.append(([a, b], [c, d]))
        return cases
    if task == "P128":
        cases = [([],), ([1, 2, 2, -4],), ([0, 1],),
                 ([-1, -2],), ([-1, -2, -3],), ([0],), ([1],)]
        for _ in range(30):
            cases.append(([rng.randrange(-100, 101) for _ in range(rng.randrange(0, 41))],))
        return cases
    if task == "P135":
        cases = [([],), ([1],), ([1, 2, 4, 3, 5],), ([1, 2, 3],),
                 ([3, 2, 1],), ([1, 5, 2, 6, 3],)]
        for _ in range(35):
            cases.append((rng.sample(range(-100, 101), rng.randrange(0, 41)),))
        return cases
    raise ValueError("unknown task")


def _decode(value):
    if not isinstance(value, list) or not value:
        raise ValueError("malformed worker result")
    tag = value[0]
    if tag == "none" and len(value) == 1:
        return None
    if tag in ("bool", "int", "float", "str") and len(value) == 2:
        return value[1]
    if tag == "complex" and len(value) == 3:
        return complex(value[1], value[2])
    if tag == "decimal" and len(value) == 2:
        return Decimal(value[1])
    if tag == "fraction" and len(value) == 3:
        return Fraction(value[1], value[2])
    if tag == "list" and len(value) == 2:
        return [_decode(x) for x in value[1]]
    if tag == "tuple" and len(value) == 2:
        return tuple(_decode(x) for x in value[1])
    raise ValueError("unsupported worker result")


def _equal(actual, expected):
    if isinstance(expected, (list, tuple)):
        return (type(actual) is type(expected) and len(actual) == len(expected)
                and all(_equal(a, e) for a, e in zip(actual, expected)))
    if expected is None:
        return actual is None
    try:
        return bool(actual == expected)
    except Exception:
        return False


def verify(task_id: str, code: str) -> str:
    """Return PASS only when every hidden case returns the required answer."""
    try:
        if task_id not in NAMES or not isinstance(code, str):
            return "FAIL"
        cases = _cases(task_id)
        expected = None if task_id == "P032" else [_reference(task_id, a) for a in cases]
        with tempfile.TemporaryDirectory(prefix="function_grader_") as directory:
            source = os.path.join(directory, "submission.py")
            worker = os.path.join(directory, "worker.py")
            inputs = os.path.join(directory, "inputs.json")
            output = os.path.join(directory, "results.json")
            with open(source, "w", encoding="utf-8") as f:
                f.write(code)
            with open(worker, "w", encoding="utf-8") as f:
                f.write(WORKER)
            with open(inputs, "w", encoding="utf-8") as f:
                json.dump(cases, f)
            result = subprocess.run(
                [sys.executable, "-I", "-B", worker, source, inputs, output,
                 NAMES[task_id]],
                cwd=directory, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=30,
            )
            if result.returncode != 0:
                return "FAIL"
            with open(output, encoding="utf-8") as f:
                raw_answers = json.load(f)
        if not isinstance(raw_answers, list) or len(raw_answers) != len(cases):
            return "FAIL"
        answers = [_decode(x) for x in raw_answers]
        for i, answer in enumerate(answers):
            if task_id == "P032":
                if not isinstance(answer, (int, float, Decimal, Fraction)):
                    return "FAIL"
                if not math.isfinite(answer) or abs(_poly(cases[i][0], answer)) > 1e-4:
                    return "FAIL"
            elif task_id == "P002":
                if not isinstance(answer, (int, float, Decimal, Fraction)):
                    return "FAIL"
                if not math.isfinite(answer) or abs(float(answer) - expected[i]) > 1e-6:
                    return "FAIL"
            elif not _equal(answer, expected[i]):
                return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
