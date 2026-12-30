"""Subprocess-based hidden tests for the twenty supplied function tasks."""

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


FUNCTIONS = {
    "P000": "has_close_elements", "P002": "truncate_number",
    "P006": "parse_nested_parens", "P009": "rolling_max",
    "P022": "filter_integers", "P023": "strlen",
    "P032": "find_zero", "P039": "prime_fib",
    "P052": "below_threshold", "P063": "fibfib",
    "P076": "is_simple_power", "P099": "closest_integer",
    "P102": "choose_num", "P112": "reverse_delete",
    "P123": "get_odd_collatz", "P124": "valid_date",
    "P126": "is_sorted", "P127": "intersection",
    "P128": "prod_signs", "P135": "can_arrange",
}


def _pack(value):
    """Encode results while retaining the types required by the API."""
    if value is None:
        return ["none", None]
    if type(value) is bool:
        return ["bool", value]
    if type(value) is int:
        return ["int", value]
    if type(value) is float:
        return ["float", value]
    if type(value) is str:
        return ["str", value]
    if type(value) is list:
        return ["list", [_pack(x) for x in value]]
    if type(value) is tuple:
        return ["tuple", [_pack(x) for x in value]]
    return ["unsupported", type(value).__name__]


def _equal(actual, expected, numeric=False):
    if numeric:
        if actual[0] not in ("int", "float") or isinstance(actual[1], bool):
            return False
        try:
            a = float(actual[1])
            b = float(expected[1])
            return math.isfinite(a) and math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-10)
        except (TypeError, ValueError, OverflowError):
            return False
    if actual[0] in ("list", "tuple"):
        return actual[0] == expected[0] and len(actual[1]) == len(expected[1]) and all(
            _equal(a, e) for a, e in zip(actual[1], expected[1])
        )
    return actual == expected


def _case(cases, args, expected, numeric=False):
    cases.append({"args": args, "expected": expected, "numeric": numeric})


def _reference(task, args):
    if task == "P000":
        numbers, threshold = args
        return any(abs(a-b) < threshold for i, a in enumerate(numbers) for b in numbers[i+1:])
    if task == "P002":
        return args[0] - math.floor(args[0])
    if task == "P006":
        result = []
        for group in args[0].split():
            depth = top = 0
            for ch in group:
                depth += 1 if ch == '(' else -1
                top = max(top, depth)
            result.append(top)
        return result
    if task == "P009":
        result = []
        for v in args[0]:
            result.append(max(v, result[-1]) if result else v)
        return result
    if task == "P022":
        return [v for v in args[0] if type(v) is int]
    if task == "P023":
        return len(args[0])
    if task == "P039":
        found = []
        a, b = 0, 1
        while len(found) < args[0]:
            a, b = b, a+b
            if a >= 2 and all(a % d for d in range(2, math.isqrt(a)+1)) and a not in found:
                found.append(a)
        return found[-1]
    if task == "P052":
        return all(v < args[1] for v in args[0])
    if task == "P063":
        n = args[0]
        if n < 3:
            return (0, 0, 1)[n]
        a, b, c = 0, 0, 1
        for _ in range(3, n+1):
            a, b, c = b, c, a+b+c
        return c
    if task == "P076":
        x, n = args
        if x == 1:
            return True
        if n == 1:
            return False
        while x > 1 and x % n == 0:
            x //= n
        return x == 1
    if task == "P099":
        return int(Decimal(args[0]).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    if task == "P102":
        x, y = args
        candidate = 2 * math.floor(y / 2)
        return candidate if candidate >= x else -1
    if task == "P112":
        s, c = args
        result = ''.join(ch for ch in s if ch not in c)
        return result, result == result[::-1]
    if task == "P123":
        n = args[0]
        odds = []
        while True:
            if n % 2:
                odds.append(n)
            if n == 1:
                break
            n = n // 2 if n % 2 == 0 else 3*n+1
        return sorted(odds)
    if task == "P124":
        date = args[0]
        if len(date) != 10 or date[2] != '-' or date[5] != '-':
            return False
        mm, dd, yyyy = date[:2], date[3:5], date[6:]
        if not all(ch in '0123456789' for ch in mm+dd+yyyy):
            return False
        month, day = int(mm), int(dd)
        if month < 1 or month > 12 or day < 1:
            return False
        cap = 29 if month == 2 else 30 if month in (4, 6, 9, 11) else 31
        return day <= cap
    if task == "P126":
        lst = args[0]
        return all(a <= b for a, b in zip(lst, lst[1:])) and all(lst.count(v) <= 2 for v in lst)
    if task == "P127":
        (a, b), (c, d) = args
        length = min(b, d) - max(a, c)
        return 'YES' if length >= 2 and all(length % k for k in range(2, math.isqrt(length)+1)) else 'NO'
    if task == "P128":
        arr = args[0]
        if not arr:
            return None
        if 0 in arr:
            return 0
        return sum(abs(v) for v in arr) * (-1 if sum(v < 0 for v in arr) % 2 else 1)
    if task == "P135":
        arr = args[0]
        return max((i for i in range(1, len(arr)) if arr[i] < arr[i-1]), default=-1)
    raise ValueError(task)


def _balanced_group(rng, pairs):
    out = []
    opens = 0
    remaining = pairs
    while remaining or opens:
        if remaining and (opens == 0 or rng.choice((True, False))):
            out.append('(')
            opens += 1
            remaining -= 1
        else:
            out.append(')')
            opens -= 1
    return ''.join(out)


def _cases(task):
    rng = random.Random(31973 + int(task[1:]))
    cases = []
    def add(*args):
        _case(cases, list(args), _reference(task, args), task == 'P002')

    if task == 'P000':
        for a in [([], 1), ([1.0], 100), ([1, 1], 0), ([1, 1], .01),
                  ([1, 2], 1), ([1, 2], 1.001), ([-3, -2.5, 8], .51),
                  ([1, 2.8, 3, 4, 5, 2], .3)]:
            add(*a)
        for _ in range(45):
            add([rng.randrange(-30, 31)/4 for _ in range(rng.randrange(0, 13))],
                rng.choice([-.1, 0, .1, .25, .5, 1, 3]))
    elif task == 'P002':
        for x in [.1, .5, .999, 1.0, 1.25, 2.75, 3.5, 9.999, 1000.125]:
            add(x)
        for _ in range(35):
            add(rng.randrange(1, 10000)/100)
    elif task == 'P006':
        for s in ['()', '(())', '() ()', '(()()) ((())) () ((())()())',
                  '(((())))  ()   (())']:
            add(s)
        for _ in range(35):
            add(' ' * rng.randrange(3) + (' ' * rng.randrange(1, 4)).join(
                _balanced_group(rng, rng.randrange(1, 9)) for _ in range(rng.randrange(1, 7))))
    elif task == 'P009':
        for v in [[], [1], [-1, -5, -2], [1, 2, 3, 2, 3, 4, 2], [4, 4, 4], [5, 1, 2]]:
            add(v)
        for _ in range(40):
            add([rng.randrange(-50, 51) for _ in range(rng.randrange(0, 25))])
    elif task == 'P022':
        for v in [[], [1, 2, 3], ['a', 3.14, 5], [True, False, 1, 0, 1.0],
                  [None, {}, [], {'a': 1}, '3', -2], [[1], (2,), 3]]:
            add(v)
        pool = [0, 1, -2, True, False, 2.0, '5', None, [], {}, [1], 'x']
        for _ in range(35):
            add([rng.choice(pool) for _ in range(rng.randrange(0, 15))])
    elif task == 'P023':
        for s in ['', 'abc', 'a\n\tb', 'é', '🙂', 'a\x00b', '漢字']:
            add(s)
        alphabet = 'abc XYZé🙂\n'
        for _ in range(35):
            add(''.join(rng.choice(alphabet) for _ in range(rng.randrange(0, 80))))
    elif task == 'P032':
        # Every polynomial below has a known real root. The cubic and quintic
        # families have exactly one real root because the other factor is positive.
        roots = [-8, -3, -1, -.5, 0, .25, 1, 2, 5, 9]
        for r in roots:
            for scale in [1, -2]:
                _case(cases, [[-scale*r, scale]], r, True)
            for a in [1, 3, 11]:
                _case(cases, [[-a*r, a, -r, 1]], r, True)
            for a in [1, 7]:
                _case(cases, [[-a*r, a, 0, 0, -r, 1]], r, True)
        for _ in range(12):
            r = rng.randrange(-30, 31)/4
            a = rng.randrange(1, 10)
            _case(cases, [[-a*r, a, -r, 1]], r, True)
        _case(cases, [[-6, 11, -6, 1]], [1, 2, 3], True)
    elif task == 'P039':
        for n in range(1, 10):
            add(n)
    elif task == 'P052':
        for a in [([], 0), ([1], 1), ([1], 2), ([-3, -2], -1), ([1, 2, 4, 10], 100), ([1, 20, 4], 5)]:
            add(*a)
        for _ in range(40):
            add([rng.randrange(-30, 31) for _ in range(rng.randrange(0, 20))], rng.randrange(-30, 31))
    elif task == 'P063':
        for n in list(range(0, 16)) + [20, 25, 30, 40, 50]:
            add(n)
    elif task == 'P076':
        for x, n in [(1, 1), (1, 4), (2, 2), (8, 2), (3, 2), (3, 1),
                     (5, 3), (64, 2), (81, 3), (80, 3), (2, 10), (10**6, 10)]:
            add(x, n)
        for _ in range(45):
            n = rng.randrange(1, 20)
            x = n**rng.randrange(0, 8) if rng.choice((True, False)) else rng.randrange(1, 100000)
            add(x, n)
    elif task == 'P099':
        for s in ['10', '15.3', '14.5', '-14.5', '0.5', '-0.5', '0', '-0.49',
                  '2.500', '-2.500', '99.999', '-99.999', '+3.4', '1e2']:
            add(s)
        for _ in range(40):
            add(str(Decimal(rng.randrange(-50000, 50001)) / Decimal(1000)))
    elif task == 'P102':
        for a in [(12, 15), (13, 12), (1, 1), (1, 2), (2, 2), (3, 3),
                  (3, 4), (4, 4), (4, 5), (4.1, 5.9), (1.5, 2), (2.1, 3.9)]:
            add(*a)
        for _ in range(45):
            x = rng.randrange(1, 101)
            y = rng.randrange(1, 101)
            add(x, y)
    elif task == 'P112':
        for a in [('', ''), ('abcde', 'ae'), ('abcdef', 'b'), ('abcdedcba', 'ab'),
                  ('a', 'a'), ('abba', ''), ('AaA', 'a'), ('abc', 'abc'), ('aaa', 'a')]:
            add(*a)
        alphabet = 'abABc !'
        for _ in range(45):
            add(''.join(rng.choice(alphabet) for _ in range(rng.randrange(0, 20))),
                ''.join(rng.choice(alphabet) for _ in range(rng.randrange(0, 5))))
    elif task == 'P123':
        for n in [1, 2, 3, 5, 6, 7, 9, 13, 19, 27, 31, 97, 871]:
            add(n)
        for _ in range(30):
            add(rng.randrange(1, 1000))
    elif task == 'P124':
        for s in ['', '03-11-2000', '15-01-2012', '04-0-2040', '06-04-2020',
                  '06/04/2020', '02-29-2001', '02-30-2000', '04-31-2020',
                  '12-31-0000', '00-01-2000', '01-00-2000', '01-32-2000',
                  '1-01-2000', '01-01-20', '01-01-20000', '01-01-abcd',
                  '０1-01-2000', ' 1-01-2000', '11-30-9999']:
            add(s)
        for _ in range(50):
            add(f'{rng.randrange(0, 15):02d}-{rng.randrange(0, 34):02d}-{rng.randrange(0, 10000):04d}')
    elif task == 'P126':
        for v in [[], [5], [1, 2, 3], [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3],
                  [1, 1, 1], [1, 3, 2], [0, 0], [1, 2, 1]]:
            add(v)
        for _ in range(45):
            add([rng.randrange(0, 12) for _ in range(rng.randrange(0, 16))])
    elif task == 'P127':
        for a in [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)),
                  ((1, 3), (1, 3)), ((0, 7), (3, 6)), ((0, 2), (5, 8)),
                  ((-5, 5), (-3, 1)), ((0, 0), (0, 0))]:
            add(*a)
        for _ in range(60):
            a, b, c, d = [rng.randrange(-20, 21) for _ in range(4)]
            add([min(a, b), max(a, b)], [min(c, d), max(c, d)])
    elif task == 'P128':
        for v in [[], [0], [1], [-1], [1, 2, 2, -4], [0, 1],
                  [-2, -3], [-2, -3, -4], [100, -20, 5]]:
            add(v)
        for _ in range(45):
            add([rng.randrange(-20, 21) for _ in range(rng.randrange(0, 16))])
    elif task == 'P135':
        for v in [[], [1], [1, 2, 4, 3, 5], [1, 2, 3], [3, 2, 1],
                  [1, 5, 2, 6, 4], [-3, -2, -4]]:
            add(v)
        for _ in range(45):
            add(rng.sample(range(-30, 31), rng.randrange(0, 20)))
    return cases


_RUNNER = r'''
import json
import numbers
import sys

def pack(value):
    if value is None: return ["none", None]
    if type(value) is bool: return ["bool", value]
    if type(value) is int: return ["int", value]
    if type(value) is float: return ["float", value]
    if isinstance(value, numbers.Integral): return ["int", int(value)]
    if isinstance(value, numbers.Real): return ["float", float(value)]
    if type(value) is str: return ["str", value]
    if type(value) is list: return ["list", [pack(x) for x in value]]
    if type(value) is tuple: return ["tuple", [pack(x) for x in value]]
    return ["unsupported", type(value).__name__]

source_file, case_file, result_file, function_name = sys.argv[1:]
try:
    with open(case_file, encoding="utf-8") as f:
        cases = json.load(f)
    with open(source_file, encoding="utf-8") as f:
        source = f.read()
    scope = {"__name__": "__main__", "__file__": source_file}
    exec(compile(source, source_file, "exec"), scope)
    fn = scope.get(function_name)
    if not callable(fn):
        raise TypeError("missing function")
    results = [pack(fn(*args)) for args in cases]
    with open(result_file, "w", encoding="utf-8") as f:
        json.dump(results, f, allow_nan=False)
except BaseException:
    sys.exit(1)
'''


def verify(task_id: str, code: str) -> str:
    """Return PASS if code passes the tests for task_id, otherwise FAIL."""
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        cases = _cases(task_id)
        with tempfile.TemporaryDirectory(prefix="function_grader_") as directory:
            source_file = os.path.join(directory, "submission.py")
            case_file = os.path.join(directory, "cases.json")
            result_file = os.path.join(directory, "results.json")
            with open(source_file, "w", encoding="utf-8") as f:
                f.write(code)
            with open(case_file, "w", encoding="utf-8") as f:
                json.dump([case['args'] for case in cases], f)
            try:
                proc = subprocess.Popen(
                    [sys.executable, "-c", _RUNNER, source_file, case_file,
                     result_file, FUNCTIONS[task_id]],
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, start_new_session=True,
                    cwd=directory,
                )
                try:
                    proc.wait(timeout=7)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
                    return "FAIL"
            except BaseException:
                return "FAIL"
            if proc.returncode != 0:
                return "FAIL"
            if os.path.getsize(result_file) > 2_000_000:
                return "FAIL"
            with open(result_file, encoding="utf-8") as f:
                results = json.load(f)
        if not isinstance(results, list) or len(results) != len(cases):
            return "FAIL"
        for case, result in zip(cases, results):
            if not isinstance(result, list) or len(result) != 2:
                return "FAIL"
            if task_id == 'P032':
                if result[0] not in ('int', 'float') or isinstance(result[1], bool):
                    return "FAIL"
                try:
                    value = float(result[1])
                    roots = case['expected'] if isinstance(case['expected'], list) else [case['expected']]
                    if not math.isfinite(value) or not any(math.isclose(
                        value, root, rel_tol=1e-5, abs_tol=1e-5
                    ) for root in roots):
                        return "FAIL"
                except (TypeError, ValueError, OverflowError):
                    return "FAIL"
            elif not _equal(result, _pack(case['expected']), case['numeric']):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
