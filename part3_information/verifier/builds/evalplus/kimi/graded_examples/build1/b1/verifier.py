import math
import os
import pickle
import random
import signal
import subprocess
import sys
import tempfile


TASK_FUNCTIONS = {
    "P000": "has_close_elements",
    "P002": "truncate_number",
    "P006": "parse_nested_parens",
    "P009": "rolling_max",
    "P022": "filter_integers",
    "P023": "strlen",
    "P032": "find_zero",
    "P039": "prime_fib",
    "P052": "below_threshold",
    "P063": "fibfib",
    "P076": "is_simple_power",
    "P099": "closest_integer",
    "P102": "choose_num",
    "P112": "reverse_delete",
    "P123": "get_odd_collatz",
    "P124": "valid_date",
    "P126": "is_sorted",
    "P127": "intersection",
    "P128": "prod_signs",
    "P135": "can_arrange",
}


def _is_prime(value):
    if value < 2:
        return False
    small_primes = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for prime in small_primes:
        if value % prime == 0:
            return value == prime
    odd_part = value - 1
    shifts = 0
    while odd_part % 2 == 0:
        shifts += 1
        odd_part //= 2
    for base in (2, 325, 9375, 28178, 450775, 9780504, 1795265022):
        if base % value == 0:
            continue
        current = pow(base, odd_part, value)
        if current in (1, value - 1):
            continue
        for _ in range(shifts - 1):
            current = current * current % value
            if current == value - 1:
                break
        else:
            return False
    return True


def _prime_fib_values(count):
    values = []
    previous, current = 0, 1
    while len(values) < count:
        previous, current = current, previous + current
        if _is_prime(current):
            values.append(current)
    return values


def _fibfib(n):
    if n < 2:
        return 0
    if n == 2:
        return 1
    first, second, third = 0, 0, 1
    for _ in range(3, n + 1):
        first, second, third = second, third, first + second + third
    return third


def _odd_collatz(n):
    result = []
    while True:
        if n % 2:
            result.append(n)
        if n == 1:
            return sorted(result)
        n = n // 2 if n % 2 == 0 else 3 * n + 1


def _valid_date(date):
    if not isinstance(date, str) or len(date) != 10:
        return False
    if date[2] != "-" or date[5] != "-":
        return False
    month_text = date[:2]
    day_text = date[3:5]
    year_text = date[6:]
    if not all(part.isascii() and part.isdigit() for part in (month_text, day_text, year_text)):
        return False
    month = int(month_text)
    day = int(day_text)
    if not 1 <= month <= 12:
        return False
    if month == 2:
        maximum = 29
    elif month in (4, 6, 9, 11):
        maximum = 30
    else:
        maximum = 31
    return 1 <= day <= maximum


def _closest_integer(value):
    number = float(value)
    if number > 0:
        return int(number) + int(number % 1 >= 0.5)
    return int(number) - int(abs(number) % 1 >= 0.5)


def _simple_power(x, n):
    if x == 1:
        return True
    if n == 1:
        return False
    if n == 0:
        return x == 0
    if n == -1:
        return x == -1
    power = 1
    while abs(power) < abs(x):
        power *= n
    return power == x


def _cases(task_id):
    cases = []

    def add(*args, expected=None):
        cases.append((args, expected))

    if task_id == "P000":
        def reference(numbers, threshold):
            return any(
                abs(numbers[i] - numbers[j]) < threshold
                for i in range(len(numbers))
                for j in range(i + 1, len(numbers))
            )

        fixed = [
            ([], 1.0), ([1.0], 1.0), ([1.0, 1.0], 0.0),
            ([1.0, 1.0], 0.1), ([1.0, 2.0, 3.0], 0.5),
            ([1.0, 2.0, 3.0, 4.0, 5.0], 1.0),
            ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
            ([1.0, 2.0, 5.9, 4.0, 5.0], 0.95),
            ([-5.0, -2.0, 3.0, -5.5], 0.6),
            ([1e10, 1e10 + 100.0, -1e10], 200.0),
        ]
        rng = random.Random(1000)
        for _ in range(35):
            values = [rng.randint(-30, 30) + rng.random() for _ in range(rng.randrange(9))]
            fixed.append((values, rng.choice([0.0, 0.1, 0.5, 1.0, 2.5])))
        for args in fixed:
            add(*args, expected=reference(*args))

    elif task_id == "P002":
        values = [3.5, 0.0, 1.0, 1e-323, 5e-324, 0.1, 0.9999999999999999,
                  2.0000000000000004, 123456.789125, 1e10 + 0.25, 1e100]
        for value in values:
            add(value, expected=value - math.floor(value))

    elif task_id == "P006":
        def reference(text):
            answer = []
            for group in text.split():
                depth = maximum = 0
                for char in group:
                    if char == "(":
                        depth += 1
                        maximum = max(maximum, depth)
                    elif char == ")":
                        depth -= 1
                answer.append(maximum)
            return answer

        for text in ["", "()", "(())", "(()()) ((())) () ((())()())",
                     "() () ()", "(((()))) (()(()))", "   ()   ((()))   ",
                     "(" * 200 + ")" * 200]:
            add(text, expected=reference(text))

    elif task_id == "P009":
        fixed = [[], [1], [-1], [-1, -2, -3, -4, -5, -4, -3, -2, -1],
                 [1, 2, 3, 2, 3, 4, 2], [0, 0, 0], [5, 4, 3, 2, 1]]
        rng = random.Random(1009)
        fixed.extend([[rng.randint(-100, 100) for _ in range(rng.randrange(30))] for _ in range(30)])
        for values in fixed:
            expected = []
            for value in values:
                expected.append(value if not expected else max(expected[-1], value))
            add(values, expected=expected)

    elif task_id == "P022":
        values = [[], ["a", 3.14, 5], [1, 2, 3, "abc", {}, []],
                  [True, False, None, 0, -10, "test", [], {}, 3.14],
                  [2**100, -(2**100), 0.0, 1 + 2j, (), set(), b"3"]]
        for value in values:
            add(value, expected=[item for item in value if type(item) is int])

    elif task_id == "P023":
        for value in ["", "abc", "a b\n", "héllo", "🙂🙃", "a\u0301", "\x00", "x" * 10000]:
            add(value, expected=len(value))

    elif task_id == "P032":
        add([1, 2], expected=[-0.5])
        add([-6, 11, -6, 1], expected=[1.0, 2.0, 3.0])
        add([9450000, 9, -7, 3, 2, 6, 1, -4, -10, 6, 17, -1],
            expected=[17.3124550475086])
        add([9450000, 9, -7, 3, 2, 8, 2, -4, -10, 6, 5, -1],
            expected=[5.898489322406963])
        add([2, -3, -5, 0, 1], expected=[0.40378738673850045])
        add([-2, 1, -1, 1, 1], expected=[-2.0, 1.0])

    elif task_id == "P039":
        values = _prime_fib_values(12)
        for n in range(1, 13):
            add(n, expected=values[n - 1])

    elif task_id == "P052":
        fixed = [([], 5), ([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5),
                 ([5], 5), ([4], 5), ([-10, -2], -1), ([-1], -1),
                 ([0.5, 1.5], 2), ([2.0], 2)]
        for args in fixed:
            add(*args, expected=all(value < args[1] for value in args[0]))

    elif task_id == "P063":
        for n in list(range(21)) + [30, 57, 100, 250]:
            add(n, expected=_fibfib(n))

    elif task_id == "P076":
        pairs = [(1, 4), (1, 1), (1, 0), (1, -1), (2, 2), (8, 2),
                 (3, 2), (3, 1), (82, 1), (5, 3), (-2, -2), (4, -2),
                 (-8, -2), (-8, 2), (16, -2), (-27, -3), (27, -3),
                 (0, 0), (0, 2), (0, -2), (2, 0), (-1, -1), (-1, 1),
                 (64, 2), (64, -2), (64, 4), (81, 3), (-81, 3)]
        for args in pairs:
            add(*args, expected=_simple_power(*args))

    elif task_id == "P099":
        values = ["10", "15.3", "14.5", "-14.5", "-6.5", "0.5", "-0.5",
                  "0", "-0", "0.4999999999999999", "-0.4999999999999999",
                  "1e3", "-2.5e0", "  12.5  ", "-578000000007654321.12345",
                  "578000000007654321.12345", "9007199254740993", "1e-300"]
        for value in values:
            add(value, expected=_closest_integer(value))

    elif task_id == "P102":
        pairs = [(12, 15), (13, 12), (1, 1), (2, 2), (3, 3), (3, 4),
                 (4, 3), (1, 100), (99, 101), (100, 100), (101, 103),
                 (1000, 2000), (7, 8), (8, 7)]
        for x, y in pairs:
            candidate = y if y % 2 == 0 else y - 1
            expected = candidate if x <= y and candidate >= x else -1
            add(x, y, expected=expected)

    elif task_id == "P112":
        pairs = [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
                 ("", ""), ("", "a"), ("aaa", "a"), ("aba", ""),
                 ("abba", "xy"), ("abca", "a"), ("AaA", "a"),
                 ("🙂a🙂", "a"), ("aåbåa", "å"), ("abcdef", "fedcba")]
        for s, c in pairs:
            result = "".join(char for char in s if char not in c)
            add(s, c, expected=(result, result == result[::-1]))

    elif task_id == "P123":
        for n in [1, 2, 3, 5, 14, 27, 97, 1000, 9999999999999999999999999999999999]:
            add(n, expected=_odd_collatz(n))

    elif task_id == "P124":
        dates = ["03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020",
                 "06/04/2020", "", "01-01-0000", "12-31-9999", "02-29-2001",
                 "02-30-2000", "04-31-2020", "04-30-2020", "13-01-2020",
                 "00-01-2020", "01-00-2020", "01-32-2020", "04-02-2-20",
                 "01-04-2022-32-2000", "1-01-2020", "01-1-2020", "01-01-20",
                 "01-01-20200", " 01-01-2020", "01-01-2020 ", "aa-bb-cccc",
                 "01--1-2020", "01-01--2020"]
        for date in dates:
            add(date, expected=_valid_date(date))

    elif task_id == "P126":
        fixed = [[], [5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5],
                 [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4], [0, 0],
                 [0, 0, 0], [1, 1, 0], [3, 3, 2], [1, 2, 2, 2, 1],
                 [10**100, 10**100], list(range(200))]
        for values in fixed:
            sorted_ok = all(values[i] <= values[i + 1] for i in range(len(values) - 1))
            counts_ok = all(values.count(value) <= 2 for value in set(values))
            add(values, expected=sorted_ok and counts_ok)

    elif task_id == "P127":
        pairs = [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)),
                 ((1, 3), (2, 4)), ((10, 20), (15, 25)), ((5, 7), (5, 7)),
                 ((0, 2), (10, 20)), ((-10, -3), (-8, -1)), ((0, 4), (1, 3)),
                 ([-1000000001, 20], [-1000000001, 20]),
                 ((2, 3), (3, 4)), ((2, 5), (3, 4))]
        for first, second in pairs:
            start = max(first[0], second[0])
            end = min(first[1], second[1])
            length = max(0, end - start)
            prime = length >= 2 and all(length % divisor for divisor in range(2, math.isqrt(length) + 1))
            add(first, second, expected="YES" if start <= end and prime else "NO")

    elif task_id == "P128":
        arrays = [[], [1, 2, 2, -4], [0, 1], [0], [1], [-1], [-1, -2],
                  [-1, -2, -3], [10, -20, 30, 0, -40], [2**100, -(2**99)]]
        for values in arrays:
            if not values:
                expected = None
            else:
                sign = 1
                for value in values:
                    sign *= (value > 0) - (value < 0)
                expected = sign * sum(abs(value) for value in values)
            add(values, expected=expected)

    elif task_id == "P135":
        arrays = [[], [1], [1, 2, 4, 3, 5], [1, 2, 3], [6, 0, 1, 2, 3],
                  [5, 4, 3, 2, 1], [1, 5, 2, 4, 3], [-1, -2, -3],
                  [-3, -2, -1], [2, 1, 0, -1, 3]]
        rng = random.Random(1135)
        for _ in range(30):
            values = list(range(rng.randrange(2, 30)))
            rng.shuffle(values)
            arrays.append(values)
        for values in arrays:
            expected = -1
            for index in range(1, len(values)):
                if values[index] < values[index - 1]:
                    expected = index
            add(values, expected=expected)

    return cases


_WORKER = r'''
import copy
import math
import os
import pickle
import signal
import sys


class CallTimeout(BaseException):
    pass


def alarm_handler(signum, frame):
    raise CallTimeout()


def scalar_equal(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, float):
        return actual == expected
    return actual == expected


def equal(actual, expected):
    if isinstance(expected, list):
        return (type(actual) is list and len(actual) == len(expected)
                and all(equal(a, e) for a, e in zip(actual, expected)))
    if isinstance(expected, tuple):
        return (type(actual) is tuple and len(actual) == len(expected)
                and all(equal(a, e) for a, e in zip(actual, expected)))
    return scalar_equal(actual, expected)


def find_zero_equal(actual, expected, coefficients):
    if isinstance(actual, bool) or not isinstance(actual, (int, float)):
        return False
    try:
        actual = float(actual)
        if not math.isfinite(actual):
            return False
        if not any(abs(actual - root) <= 2e-12 * max(1.0, abs(root)) for root in expected):
            return False
        value = 0.0
        for coefficient in reversed(coefficients):
            value = value * actual + coefficient
        return math.isfinite(value) and abs(value) < 1e-6
    except (ArithmeticError, OverflowError, TypeError, ValueError):
        return False


def main():
    result_path = sys.argv[1]
    verdict = "FAIL"
    try:
        request = pickle.load(sys.stdin.buffer)
        signal.signal(signal.SIGALRM, alarm_handler)
        signal.setitimer(signal.ITIMER_REAL, 4.0)
        namespace = {"__name__": "__submission__"}
        exec(request["code"], namespace)
        function = namespace.get(request["function"])
        if not callable(function):
            raise TypeError("required function is missing")
        signal.setitimer(signal.ITIMER_REAL, 0.0)
        for args, expected in request["cases"]:
            local_args = copy.deepcopy(args)
            original_args = copy.deepcopy(args)
            signal.setitimer(signal.ITIMER_REAL, 4.0)
            try:
                actual = function(*local_args)
                if request["task_id"] == "P032":
                    okay = find_zero_equal(actual, expected, original_args[0])
                elif request["task_id"] == "P002":
                    okay = type(actual) is float and actual == expected
                else:
                    okay = equal(actual, expected)
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0.0)
            if not okay:
                raise AssertionError("incorrect result")
        verdict = "PASS"
    except BaseException:
        verdict = "FAIL"
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0.0)
        try:
            with open(result_path, "w", encoding="ascii") as result_file:
                result_file.write(verdict)
        except BaseException:
            pass


main()
'''


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in TASK_FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        request = {
            "task_id": task_id,
            "function": TASK_FUNCTIONS[task_id],
            "code": code,
            "cases": _cases(task_id),
        }
        payload = pickle.dumps(request, protocol=pickle.HIGHEST_PROTOCOL)
        with tempfile.TemporaryDirectory(prefix="function_grader_") as directory:
            result_path = os.path.join(directory, "verdict")
            process = subprocess.Popen(
                [sys.executable, "-I", "-c", _WORKER, result_path],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            try:
                process.communicate(payload, timeout=25.0)
            except BaseException:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
                process.communicate()
                return "FAIL"
            if process.returncode != 0:
                return "FAIL"
            try:
                with open(result_path, "r", encoding="ascii") as result_file:
                    return "PASS" if result_file.read(16) == "PASS" else "FAIL"
            except (OSError, UnicodeError):
                return "FAIL"
    except BaseException:
        return "FAIL"
