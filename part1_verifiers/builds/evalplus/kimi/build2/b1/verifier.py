import itertools
import math
import numbers
import os
import random
import re
import signal
import subprocess
import sys
from decimal import Decimal, ROUND_HALF_UP


TASK_IDS = {
    "P000", "P002", "P006", "P009", "P022", "P023", "P032",
    "P039", "P052", "P063", "P076", "P099", "P102", "P112",
    "P123", "P124", "P126", "P127", "P128", "P135",
}


def _is_prime(value):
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


def _polynomial(roots):
    coefficients = [1.0]
    for root in roots:
        product = [0.0] * (len(coefficients) + 1)
        for index, coefficient in enumerate(coefficients):
            product[index] -= root * coefficient
            product[index + 1] += coefficient
        coefficients = product
    if all(int(value) == value for value in coefficients):
        coefficients = [int(value) for value in coefficients]
    return coefficients


def _build_cases(task_id):
    cases = []

    if task_id == "P000":
        inputs = [
            ([], 0.5), ([1.0], 0.5), ([1.0, 1.0], 0.0),
            ([1.0, 1.0], 0.1), ([0.0, 1.0], 1.0),
            ([0.0, 1.0], 1.0000001), ([1.0, 2.0, 3.0], 0.5),
            ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3),
            ([-5.0, -4.9, 10.0], 0.05),
            ([3.0, -2.0, 8.0, -2.5], 0.6),
            ([1.0, math.nextafter(2.0, 1.0)], 1.0),
            ([1.0, 2.0], -1.0),
        ]
        rng = random.Random(1000)
        for _ in range(300):
            values = [rng.uniform(-30.0, 30.0) for _ in range(rng.randrange(9))]
            if values and rng.random() < 0.2:
                values.append(values[0] + rng.choice([0.0, 0.001, 0.5]))
            threshold = rng.choice([0.0, 0.001, 0.1, 0.5, 1.0, 5.0])
            inputs.append((values, threshold))
        for values, threshold in inputs:
            expected = any(
                abs(values[left] - values[right]) < threshold
                for left in range(len(values))
                for right in range(left + 1, len(values))
            )
            cases.append(((values, threshold), expected))

    elif task_id == "P002":
        values = [
            1e-12, 0.1, 0.5, 0.999999999999, 1.0, 1.25, 3.5,
            10.0001, 999.999, 123456.789, float(2**53),
            math.nextafter(4.0, 5.0), math.nextafter(4.0, 0.0), 1e20,
        ]
        rng = random.Random(1002)
        values.extend(rng.uniform(0.0, 10000.0) for _ in range(200))
        cases = [((value,), value - math.floor(value)) for value in values]

    elif task_id == "P006":
        def depth(group):
            current = deepest = 0
            for character in group:
                current += 1 if character == "(" else -1
                deepest = max(deepest, current)
            return deepest

        groups = [
            "()", "(())", "((()))", "(()())", "((())()())", "()()",
            "((()())(()))", "(()(()))",
        ]
        inputs = [
            "", "()", "(()()) ((())) () ((())()())", "  ()  ((()))  ",
            "()  (())   ((()))", " ".join(groups),
        ]
        inputs.extend(groups)
        for text in inputs:
            split_groups = text.split()
            cases.append(((text,), [depth(group) for group in split_groups]))

    elif task_id == "P009":
        inputs = [[], [1], [-1], [1, 2, 3, 2, 3, 4, 2],
                  [3, 2, 1, -10], [-5, -2, -2, -9, 0], [0] * 8]
        rng = random.Random(1009)
        inputs.extend(
            [rng.randrange(-100, 101) for _ in range(rng.randrange(30))]
            for _ in range(300)
        )
        for values in inputs:
            expected = []
            for value in values:
                expected.append(value if not expected else max(expected[-1], value))
            cases.append(((values,), expected))

    elif task_id == "P022":
        inputs = [
            [], ["a", 3.14, 5], [1, 2, 3, "abc", {}, []],
            [True, False, 0, 1, -4], [1.0, 2.0, 2 + 0j, "3", None],
            [[1], (2,), {"three": 3}, b"4", -99999999999999999999],
        ]
        rng = random.Random(1022)
        pool = [None, True, False, 0, 1, -3, 2.0, -4.5, "7", "", [], {}, (1,)]
        inputs.extend([[rng.choice(pool) for _ in range(20)] for _ in range(100)])
        for values in inputs:
            cases.append(((values,), [value for value in values if type(value) is int]))

    elif task_id == "P023":
        inputs = ["", "abc", " ", "\x00\n", "héllo", "你好世界", "🙂🙃", "e\u0301", "a" * 10000]
        cases = [((value,), len(value)) for value in inputs]

    elif task_id == "P032":
        roots_list = [
            [-0.5], [1.0, 2.0, 3.0], [-1.0], [0.0],
            [-4.0, -0.5, 2.0], [-3.0, -1.0, 1.0, 3.0, 5.0],
            [-2.0, -2.0, 1.0], [-10.0, 0.25, 3.0], [0.125],
            [-6.0, -1.0, 0.5, 2.0, 7.0],
        ]
        cases = [((_polynomial(roots),), tuple(roots)) for roots in roots_list]

    elif task_id == "P039":
        expected_values = [
            2, 3, 5, 13, 89, 233, 1597, 28657, 514229,
            433494437, 2971215073,
        ]
        cases = [((index,), value) for index, value in enumerate(expected_values, 1)]

    elif task_id == "P052":
        inputs = [([], 0), ([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5),
                  ([1, 2, 3], 3), ([-5, -4], -4), ([0], 1), ([0], 0)]
        rng = random.Random(1052)
        inputs.extend(
            ([rng.randrange(-50, 51) for _ in range(rng.randrange(20))],
             rng.randrange(-50, 51))
            for _ in range(300)
        )
        cases = [((values, threshold), all(value < threshold for value in values))
                 for values, threshold in inputs]

    elif task_id == "P063":
        sequence = [0, 0, 1]
        for index in range(3, 101):
            sequence.append(sequence[-1] + sequence[-2] + sequence[-3])
        inputs = list(range(31)) + [40, 50, 75, 100]
        cases = [((index,), sequence[index]) for index in inputs]

    elif task_id == "P076":
        inputs = [(1, 1), (1, 2), (1, 10), (2, 1), (3, 1), (2, 2),
                  (8, 2), (3, 2), (5, 3), (16, 2), (16, 4), (27, 3),
                  (64, 2), (64, 4), (64, 8)]
        inputs.extend((value, base) for base in range(1, 11) for value in range(1, 301))
        inputs.extend([
            (2**63, 2), (2**63 + 1, 2), (3**40, 3),
            (3**40 - 1, 3), (10**30, 10), (10**30, 100),
        ])

        def reference(value, base):
            if value == 1:
                return True
            if base == 1 or value < 1:
                return False
            power = 1
            while power < value:
                power *= base
            return power == value

        cases = [((value, base), reference(value, base)) for value, base in inputs]

    elif task_id == "P099":
        inputs = [
            "10", "15.3", "14.5", "-14.5", "0", "-0", "0.5", "-0.5",
            "1.5", "-1.5", "2.5", "-2.5", "1.4999", "1.5001",
            "-1.4999", "-1.5001", "0.4999999999999999999999",
            "0.5000000000000000000001", "-0.4999999999999999999999",
            "-0.5000000000000000000001", "+3.5", "00015.50", ".5",
            "-.5", "5.", "1e2", "1.25e1", "-1.25e1", "2.5e-1",
            "  12.5  ", "999999999999999999999.5",
        ]
        rng = random.Random(1099)
        for _ in range(300):
            numerator = rng.randrange(-100000, 100001)
            denominator = rng.choice([2, 4, 5, 10, 20, 100, 1000])
            inputs.append(str(Decimal(numerator) / Decimal(denominator)))
        for value in inputs:
            expected = int(Decimal(value).to_integral_value(rounding=ROUND_HALF_UP))
            cases.append(((value,), expected))

    elif task_id == "P102":
        inputs = [(12, 15), (13, 12), (1, 1), (1, 2), (2, 2),
                  (3, 3), (3, 4), (99, 101), (10**12, 10**12 + 3)]
        inputs.extend((left, right) for left in range(1, 31) for right in range(1, 31))
        for left, right in inputs:
            candidate = right if right % 2 == 0 else right - 1
            expected = candidate if left <= candidate <= right and candidate > 0 else -1
            cases.append(((left, right), expected))

    elif task_id == "P112":
        inputs = [
            ("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
            ("", ""), ("", "a"), ("abc", ""), ("abc", "abc"),
            ("racecar", "xyz"), ("racecar", "r"), ("abba", "cd"),
            ("🙂ab🙂", "ab"), ("aAba", "A"), ("hello", "l"),
        ]
        rng = random.Random(1112)
        alphabet = "ab cd🙂"
        for _ in range(400):
            source = "".join(rng.choice(alphabet) for _ in range(rng.randrange(16)))
            removed = "".join(rng.choice(alphabet) for _ in range(rng.randrange(6)))
            inputs.append((source, removed))
        for source, removed in inputs:
            result = "".join(character for character in source if character not in set(removed))
            cases.append(((source, removed), (result, result == result[::-1])))

    elif task_id == "P123":
        inputs = list(range(1, 151)) + [256, 999, 1024, 12345, 65536, 99991]
        for value in inputs:
            current = value
            odd_values = set()
            while current != 1:
                if current % 2:
                    odd_values.add(current)
                    current = 3 * current + 1
                else:
                    current //= 2
            odd_values.add(1)
            cases.append(((value,), sorted(odd_values)))

    elif task_id == "P124":
        inputs = [
            "", "03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020",
            "06/04/2020", "01-01-0000", "12-31-9999", "02-29-1900",
            "02-29-2001", "02-30-2000", "04-31-2020", "04-30-2020",
            "00-10-2020", "13-10-2020", "10-00-2020", "10-32-2020",
            "1-01-2020", "01-1-2020", "01-01-20", "01-01-20200",
            "01-01-2020x", " 01-01-2020", "01-01-2020 ", "01--01-2020",
            "01-01--2020", "aa-bb-cccc", "０１-０１-２０２０", "+1-01-2020",
            "01-01-2020-01", "01-01", "01-01-2020\n",
        ]
        for month in range(0, 14):
            for day in [0, 1, 28, 29, 30, 31, 32]:
                inputs.append(f"{month:02d}-{day:02d}-2024")

        def reference(value):
            if not isinstance(value, str) or re.fullmatch(r"[0-9]{2}-[0-9]{2}-[0-9]{4}", value) is None:
                return False
            month = int(value[0:2])
            day = int(value[3:5])
            if not 1 <= month <= 12:
                return False
            maximum = 29 if month == 2 else 30 if month in {4, 6, 9, 11} else 31
            return 1 <= day <= maximum

        cases = [((value,), reference(value)) for value in inputs]

    elif task_id == "P126":
        inputs = [[], [5], [1, 2, 3, 4, 5], [1, 3, 2, 4, 5],
                  [1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4],
                  [1, 1], [1, 1, 1], [2, 1], [0, 0, 1, 1, 2]]
        for length in range(7):
            inputs.extend(list(values) for values in itertools.product(range(4), repeat=length))
        rng = random.Random(1126)
        inputs.extend([rng.randrange(20) for _ in range(rng.randrange(30))] for _ in range(200))
        inputs.extend([[10**30, 10**30, 10**30 + 1], [0, 10**30, 10**30]])
        for values in inputs:
            nondecreasing = all(values[index] <= values[index + 1] for index in range(len(values) - 1))
            at_most_twice = all(values.count(value) <= 2 for value in set(values))
            cases.append(((values,), nondecreasing and at_most_twice))

    elif task_id == "P127":
        intervals = [(start, end) for start in range(-4, 5) for end in range(start, 5)]
        inputs = list(itertools.product(intervals, repeat=2))
        inputs.extend([
            ((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)),
            ((0, 2), (-2, 0)), ((0, 3), (1, 4)), ((-10**9, 10**9), (0, 2)),
            ((0, 97), (0, 97)), ((0, 96), (0, 96)),
        ])
        for first, second in inputs:
            start = max(first[0], second[0])
            end = min(first[1], second[1])
            length = max(0, end - start)
            cases.append(((first, second), "YES" if start <= end and _is_prime(length) else "NO"))

    elif task_id == "P128":
        inputs = [[], [1, 2, 2, -4], [0, 1], [1], [-1], [0], [0, 0],
                  [-1, -2, -3], [5, -2, 0, -100], [10**30, -10**30]]
        rng = random.Random(1128)
        inputs.extend([rng.randrange(-30, 31) for _ in range(rng.randrange(25))] for _ in range(400))
        for values in inputs:
            if not values:
                expected = None
            else:
                sign = 1
                for value in values:
                    sign *= (value > 0) - (value < 0)
                expected = sign * sum(abs(value) for value in values)
            cases.append(((values,), expected))

    elif task_id == "P135":
        inputs = [[], [1], [1, 2, 4, 3, 5], [1, 2, 3], [3, 2, 1], [2, 1, 3]]
        for length in range(7):
            inputs.extend(list(values) for values in itertools.permutations(range(length)))
        rng = random.Random(1135)
        for _ in range(200):
            values = rng.sample(range(-1000, 1001), rng.randrange(1, 25))
            inputs.append(values)
        for values in inputs:
            expected = -1
            for index in range(1, len(values)):
                if values[index] < values[index - 1]:
                    expected = index
            cases.append(((values,), expected))

    return cases


def _matches(actual, expected):
    if expected is None:
        return actual is None
    if isinstance(expected, bool):
        return isinstance(actual, bool) and actual == expected
    if isinstance(expected, int):
        return isinstance(actual, numbers.Integral) and not isinstance(actual, bool) and actual == expected
    if isinstance(expected, float):
        return (
            isinstance(actual, numbers.Real)
            and not isinstance(actual, bool)
            and math.isfinite(float(actual))
            and math.isclose(float(actual), expected, rel_tol=1e-12, abs_tol=1e-12)
        )
    if isinstance(expected, str):
        return isinstance(actual, str) and actual == expected
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(_matches(got, wanted) for got, wanted in zip(actual, expected))
        )
    if isinstance(expected, tuple):
        return (
            isinstance(actual, tuple)
            and len(actual) == len(expected)
            and all(_matches(got, wanted) for got, wanted in zip(actual, expected))
        )
    return actual == expected


def _valid_root(value, coefficients, known_roots):
    if not isinstance(value, numbers.Real) or isinstance(value, bool):
        return False
    root = float(value)
    if not math.isfinite(root):
        return False
    if not any(math.isclose(root, known, rel_tol=1e-6, abs_tol=1e-7) for known in known_roots):
        return False
    try:
        result = 0.0
        scale = 0.0
        power = 1.0
        for coefficient in coefficients:
            scale += abs(coefficient * power)
            power *= root
        for coefficient in reversed(coefficients):
            result = result * root + coefficient
        return math.isfinite(result) and abs(result) <= 1e-6 * max(1.0, scale)
    except (ArithmeticError, OverflowError, ValueError):
        return False


def _run_worker(task_id):
    try:
        cases = _build_cases(task_id)
        source = sys.stdin.buffer.read().decode("utf-8")
        namespace = {"__name__": "__submission__"}
        exec(compile(source, "<submission>", "exec"), namespace)
        function = namespace.get(task_function_names[task_id])
        if not callable(function):
            os._exit(1)
        for arguments, expected in cases:
            try:
                actual = function(*arguments)
                if task_id == "P032":
                    valid = _valid_root(actual, arguments[0], expected)
                else:
                    valid = _matches(actual, expected)
                if not valid:
                    os._exit(1)
            except BaseException:
                os._exit(1)
        os._exit(73)
    except BaseException:
        os._exit(1)


task_function_names = {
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


def _resource_limits():
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
        resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024, 1024 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
    except BaseException:
        pass


def verify(task_id: str, code: str) -> str:
    if not isinstance(task_id, str) or task_id not in TASK_IDS or not isinstance(code, str):
        return "FAIL"
    process = None
    try:
        process = subprocess.Popen(
            [sys.executable, "-I", os.path.abspath(__file__), "--worker", task_id],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            preexec_fn=_resource_limits,
        )
        process.communicate(input=code.encode("utf-8"), timeout=12)
        return "PASS" if process.returncode == 73 else "FAIL"
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except BaseException:
            try:
                process.kill()
            except BaseException:
                pass
        try:
            process.wait(timeout=2)
        except BaseException:
            pass
        return "FAIL"
    except BaseException:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                pass
            try:
                process.wait(timeout=2)
            except BaseException:
                pass
        return "FAIL"


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--worker":
    _run_worker(sys.argv[2])
