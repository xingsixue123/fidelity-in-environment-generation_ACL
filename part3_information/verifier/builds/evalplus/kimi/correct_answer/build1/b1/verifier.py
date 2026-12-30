import os
import signal
import subprocess
import sys


TASK_IDS = {
    "P000", "P002", "P006", "P009", "P022", "P023", "P032",
    "P039", "P052", "P063", "P076", "P099", "P102", "P112",
    "P123", "P124", "P126", "P127", "P128", "P135",
}

_BOOTSTRAP = r"""
import runpy
import sys
try:
    namespace = runpy.run_path(sys.argv[1])
    passed = namespace['_grade_in_child'](sys.argv[2])
except BaseException:
    passed = False
sys.exit(37 if passed else 1)
"""


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in TASK_IDS or not isinstance(code, str) or len(code) > 2_000_000:
            return "FAIL"
        process = subprocess.Popen(
            [sys.executable, "-I", "-c", _BOOTSTRAP, os.path.abspath(__file__), task_id],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            process.communicate(code.encode("utf-8", "surrogatepass"), timeout=12)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                process.kill()
            process.communicate()
            return "FAIL"
        return "PASS" if process.returncode == 37 else "FAIL"
    except BaseException:
        return "FAIL"


def _grade_in_child(task_id):
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024, 768 * 1024 * 1024))
    except BaseException:
        pass
    try:
        source = sys.stdin.buffer.read().decode("utf-8", "surrogatepass")
        namespace = {"__name__": "__submission__"}
        exec(compile(source, "<submission>", "exec"), namespace)
        function_name = {
            "P000": "has_close_elements", "P002": "truncate_number",
            "P006": "parse_nested_parens", "P009": "rolling_max",
            "P022": "filter_integers", "P023": "strlen", "P032": "find_zero",
            "P039": "prime_fib", "P052": "below_threshold", "P063": "fibfib",
            "P076": "is_simple_power", "P099": "closest_integer",
            "P102": "choose_num", "P112": "reverse_delete",
            "P123": "get_odd_collatz", "P124": "valid_date",
            "P126": "is_sorted", "P127": "intersection",
            "P128": "prod_signs", "P135": "can_arrange",
        }[task_id]
        function = namespace.get(function_name)
        if not callable(function):
            return False
        _TESTS[task_id](function)
        return True
    except BaseException:
        return False


def _check(condition):
    if not condition:
        raise AssertionError


def _bool_result(actual, expected):
    _check(type(actual) is bool and actual is expected)


def _int_result(actual, expected):
    _check(type(actual) is int and actual == expected)


def _list_result(actual, expected):
    _check(type(actual) is list and actual == expected)


def _test_p000(function):
    import random
    fixed = [
        ([], 0.5, False), ([1.0], 2.0, False),
        ([1.0, 2.0, 3.0], 0.5, False),
        ([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3, True),
        ([1.0, 1.0], 0.0, False), ([1.0, 1.0], -1.0, False),
        ([1.0, 1.0], 0.0001, True), ([-3.0, -2.0, 4.0], 1.0, False),
        ([-3.0, -2.0, 4.0], 1.00001, True),
        ([1.0, 3.0, 2.0], 1.0, False), ([1.0, 3.0, 2.0], 1.1, True),
    ]
    for numbers, threshold, expected in fixed:
        _bool_result(function(list(numbers), threshold), expected)
    rng = random.Random(1000)
    for _ in range(100):
        numbers = [rng.uniform(-30, 30) for _ in range(rng.randrange(13))]
        if numbers and rng.random() < 0.4:
            numbers.append(numbers[rng.randrange(len(numbers))])
        threshold = rng.choice([0.0, 0.01, 0.1, 0.5, 1.0, 3.0, 10.0])
        expected = any(
            abs(numbers[i] - numbers[j]) < threshold
            for i in range(len(numbers)) for j in range(i + 1, len(numbers))
        )
        _bool_result(function(list(numbers), threshold), expected)


def _test_p002(function):
    import math
    import random
    values = [3.5, 0.0, 1.0, 0.1, 0.999999, 123.456, 999999.75,
              1e-12, 5e-324, 1e12 + 0.25]
    rng = random.Random(1002)
    values.extend(rng.uniform(0, 1e7) for _ in range(50))
    for value in values:
        actual = function(value)
        expected = math.modf(value)[0]
        _check(isinstance(actual, (int, float)) and not isinstance(actual, bool))
        _check(actual == expected)


def _test_p006(function):
    cases = {
        "": [], "   ": [], "()": [1], "() ()": [1, 1],
        "(()()) ((())) () ((())()())": [2, 3, 1, 3],
        "(((())))": [4], "() () (())": [1, 1, 2],
        "(()) (()()) ((()()))": [2, 2, 3],
        "(()(())) (())() ((())(()))": [3, 2, 3],
        "((((())))) ((())()) (()()())": [5, 3, 2],
    }
    for text, expected in cases.items():
        _list_result(function(text), expected)


def _test_p009(function):
    import random
    fixed = [[], [4], [1, 2, 3, 2, 3, 4, 2], [-3, -2, -5, -1],
             [0, 0, -1, 0], [5, 4, 3, 2, 1]]
    rng = random.Random(1009)
    cases = fixed + [[rng.randrange(-50, 51) for _ in range(rng.randrange(30))]
                     for _ in range(100)]
    for numbers in cases:
        expected = []
        for number in numbers:
            expected.append(number if not expected else max(number, expected[-1]))
        _list_result(function(list(numbers)), expected)


def _test_p022(function):
    values = ["a", 3.14, 5, 1, 2, 3, "abc", {}, [], True, False, None,
              0, -9, 4.0, 10**100, (1, 2), b"4", "7"]
    expected = [5, 1, 2, 3, 0, -9, 10**100]
    _list_result(function(list(values)), expected)
    _list_result(function([]), [])
    _list_result(function([False, 1, True, 2]), [1, 2])


def _test_p023(function):
    cases = ["", "abc", "a", "hello world", "\x00", "é", "😀😀",
             "e\u0301", "line\nfeed", "𝄞abc", "  "]
    for text in cases:
        _int_result(function(text), len(text))


def _polynomial_coefficients(roots):
    from fractions import Fraction
    coefficients = [Fraction(1)]
    for root in roots:
        root = Fraction(root)
        updated = [Fraction(0)] * (len(coefficients) + 1)
        for index, coefficient in enumerate(coefficients):
            updated[index] -= root * coefficient
            updated[index + 1] += coefficient
        coefficients = updated
    denominator = 1
    for coefficient in coefficients:
        denominator = denominator * coefficient.denominator // __import__("math").gcd(
            denominator, coefficient.denominator)
    return [int(coefficient * denominator) for coefficient in coefficients]


def _test_p032(function):
    import math
    import numbers
    root_sets = [
        [-0.5], [2.0], [1.0, 2.0, 3.0], [-2.0, 1.0, 1.0],
        [0.5, -0.75, 2.0], [-3.0, -0.5, 0.25],
        [-2.0, -0.5, 1.0 / 3.0, 1.0, 3.0],
    ]
    cases = []
    for roots in root_sets:
        coefficients = _polynomial_coefficients(roots)
        cases.append((coefficients, roots))
        cases.append(([3 * value for value in coefficients], roots))
        cases.append(([-2 * value for value in coefficients], roots))
    cases.append(([1, 2], [-0.5]))
    cases.append(([-6, 11, -6, 1], [1.0, 2.0, 3.0]))
    for coefficients, roots in cases:
        actual = function(list(coefficients))
        _check(isinstance(actual, numbers.Real) and not isinstance(actual, bool))
        actual = float(actual)
        _check(math.isfinite(actual))
        _check(any(math.isclose(actual, root, rel_tol=2e-5, abs_tol=2e-6)
                   for root in roots))
        value = 0.0
        scale = 0.0
        for coefficient in reversed(coefficients):
            value = value * actual + coefficient
            scale = scale * abs(actual) + abs(coefficient)
        _check(abs(value) <= 2e-5 * max(1.0, scale))


def _test_p039(function):
    expected = [2, 3, 5, 13, 89, 233, 1597, 28657, 514229,
                433494437, 2971215073]
    for n, value in enumerate(expected, 1):
        _int_result(function(n), value)


def _test_p052(function):
    import random
    fixed = [([1, 2, 4, 10], 100, True), ([1, 20, 4, 10], 5, False),
             ([], 0, True), ([0], 0, False), ([-2, -1], -1, False),
             ([-3, -2], -1, True), ([1, 2], 3, True)]
    for values, threshold, expected in fixed:
        _bool_result(function(list(values), threshold), expected)
    rng = random.Random(1052)
    for _ in range(100):
        values = [rng.randrange(-100, 101) for _ in range(rng.randrange(20))]
        threshold = rng.randrange(-100, 101)
        _bool_result(function(list(values), threshold), all(x < threshold for x in values))


def _test_p063(function):
    values = [0, 0, 1]
    for _ in range(3, 161):
        values.append(values[-1] + values[-2] + values[-3])
    for n in list(range(51)) + [60, 80, 100, 160]:
        _int_result(function(n), values[n])


def _test_p076(function):
    cases = [(1, 1), (1, 4), (2, 2), (8, 2), (3, 2), (3, 1), (5, 3),
             (2, 1), (0 + 1, 100), (16, 2), (16, 4), (27, 3), (81, 3),
             (100, 10), (1000, 10), (1024, 2), (1023, 2)]
    for n in range(2, 13):
        for exponent in range(0, 13):
            power = n ** exponent
            cases.extend([(power, n), (power + 1, n)])
            if power > 1:
                cases.append((power - 1, n))
    cases.extend([(2**100, 2), (2**100 + 1, 2), (3**70, 3), (3**70 - 1, 3)])
    for x, n in cases:
        if x == 1:
            expected = True
        elif n == 1:
            expected = False
        else:
            power = 1
            while power < x:
                power *= n
            expected = power == x
        _bool_result(function(x, n), expected)


def _test_p099(function):
    from decimal import Decimal, ROUND_HALF_UP
    cases = ["10", "15.3", "14.5", "-14.5", "0.5", "-0.5", "0.49",
             "-0.49", "1.499999", "1.500001", "-1.499999", "-1.500001",
             "0", "-0", "+14.5", "00014.50", ".5", "-.5", "99.5",
             "-99.5", "1e3", "1.25e1", "-1.25e1", "2.5e-1", "  12.5  "]
    for text in cases:
        expected = int(Decimal(text.strip()).to_integral_value(rounding=ROUND_HALF_UP))
        _int_result(function(text), expected)


def _test_p102(function):
    import random
    fixed = [(12, 15), (13, 12), (1, 1), (1, 2), (2, 2), (3, 3),
             (3, 4), (4, 4), (8, 11), (9, 10), (10, 9),
             (10**30 + 1, 10**30 + 3), (10**30 + 2, 10**30 + 2)]
    rng = random.Random(1102)
    fixed.extend((rng.randrange(1, 1000), rng.randrange(1, 1000)) for _ in range(100))
    for x, y in fixed:
        candidate = y if y % 2 == 0 else y - 1
        expected = candidate if x <= candidate else -1
        _int_result(function(x, y), expected)


def _test_p112(function):
    import random
    fixed = [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
             ("", ""), ("", "a"), ("abc", ""), ("aaa", "a"),
             ("abba", "c"), ("abca", "a"), ("😀a😀", "a"),
             ("e\u0301e", "x"), ("aabbcc", "abc"), ("Abba", "b")]
    for text, remove in fixed:
        result = "".join(character for character in text if character not in remove)
        actual = function(text, remove)
        _check(type(actual) is tuple and len(actual) == 2)
        _check(actual[0] == result and type(actual[1]) is bool)
        _check(actual[1] is (result == result[::-1]))
    rng = random.Random(1112)
    alphabet = "abccbaXY"
    for _ in range(100):
        text = "".join(rng.choice(alphabet) for _ in range(rng.randrange(30)))
        remove = "".join(rng.choice(alphabet) for _ in range(rng.randrange(8)))
        result = "".join(character for character in text if character not in remove)
        _check(function(text, remove) == (result, result == result[::-1]))


def _test_p123(function):
    import random
    def expected_for(n):
        result = set()
        while True:
            if n % 2:
                result.add(n)
            if n == 1:
                return sorted(result)
            n = n // 2 if n % 2 == 0 else 3 * n + 1
    rng = random.Random(1123)
    cases = [1, 2, 3, 4, 5, 6, 7, 12, 27, 97, 871, 1024]
    cases.extend(rng.randrange(1, 1000) for _ in range(50))
    for n in cases:
        _list_result(function(n), expected_for(n))


def _test_p124(function):
    fixed = {
        "": False, "03-11-2000": True, "15-01-2012": False,
        "04-0-2040": False, "06-04-2020": True, "06/04/2020": False,
        "01-01-0000": True, "12-31-9999": True, "00-10-2000": False,
        "13-10-2000": False, "1-01-2000": False, "01-1-2000": False,
        "01-01-200": False, "01-01-20000": False, " 01-01-2000": False,
        "01-01-2000 ": False, "01--1-2000": False, "aa-01-2000": False,
        "01-aa-2000": False, "01-01-aaaa": False, "02-29-1900": True,
        "02-29-2000": True, "02-30-2000": False, "02-00-2000": False,
        "04-30-2000": True, "04-31-2000": False, "06-30-2000": True,
        "06-31-2000": False, "11-30-2000": True, "11-31-2000": False,
        "01-00-2000": False, "01-32-2000": False, "01-01-20a0": False,
        "０１-０１-２０００": False,
    }
    for text, expected in fixed.items():
        _bool_result(function(text), expected)
    month_days = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    for month, maximum in enumerate(month_days, 1):
        for day, expected in [(1, True), (maximum, True), (maximum + 1, False), (0, False)]:
            _bool_result(function(f"{month:02d}-{day:02d}-2024"), expected)


def _test_p126(function):
    import random
    fixed = [([], True), ([5], True), ([1, 2, 3, 4, 5], True),
             ([1, 3, 2, 4, 5], False), ([1, 2, 2, 3, 3, 4], True),
             ([1, 2, 2, 2, 3, 4], False), ([2, 2], True),
             ([2, 2, 2], False), ([0, 0, 1, 1, 2], True),
             ([3, 3, 2], False), ([1, 1, 1, 0], False)]
    for values, expected in fixed:
        _bool_result(function(list(values)), expected)
    rng = random.Random(1126)
    for _ in range(120):
        values = [rng.randrange(9) for _ in range(rng.randrange(30))]
        if rng.random() < 0.5:
            values.sort()
        counts = {value: values.count(value) for value in values}
        expected = all(values[i] <= values[i + 1] for i in range(len(values) - 1))
        expected = expected and all(count <= 2 for count in counts.values())
        _bool_result(function(list(values)), expected)


def _test_p127(function):
    import random
    def prime(value):
        if value < 2:
            return False
        divisor = 2
        while divisor * divisor <= value:
            if value % divisor == 0:
                return False
            divisor += 1
        return True
    def expected_for(first, second):
        length = min(first[1], second[1]) - max(first[0], second[0])
        return "YES" if prime(length) else "NO"
    fixed = [((1, 2), (2, 3)), ((-1, 1), (0, 4)), ((-3, -1), (-5, 5)),
             ((1, 3), (2, 4)), ((1, 5), (2, 4)), ((0, 2), (5, 9)),
             ((-10, -5), (-7, -3)), ((0, 100), (3, 100)),
             ((5, 5), (5, 10)), ((1, 10), (11, 20))]
    rng = random.Random(1127)
    for _ in range(100):
        a, b = sorted([rng.randrange(-30, 31), rng.randrange(-30, 31)])
        c, d = sorted([rng.randrange(-30, 31), rng.randrange(-30, 31)])
        fixed.append(((a, b), (c, d)))
    for first, second in fixed:
        _check(function(first, second) == expected_for(first, second))


def _test_p128(function):
    import random
    fixed = [[], [1, 2, 2, -4], [0, 1], [1], [-1], [-1, -2],
             [-1, -2, -3], [0, -100, 2], [10**50, -10**50, 2]]
    rng = random.Random(1128)
    fixed.extend([rng.randrange(-20, 21) for _ in range(rng.randrange(20))]
                 for _ in range(100))
    for values in fixed:
        if not values:
            _check(function(list(values)) is None)
            continue
        sign = 1
        for value in values:
            sign *= 0 if value == 0 else (-1 if value < 0 else 1)
        expected = sign * sum(abs(value) for value in values)
        _int_result(function(list(values)), expected)


def _test_p135(function):
    import random
    fixed = [[], [1], [1, 2, 4, 3, 5], [1, 2, 3], [3, 2, 1],
             [1, 3, 2, 4, 0, 5], [-2, -1, -3, 0], [2, 1, 3, 0, 4]]
    rng = random.Random(1135)
    fixed.extend(rng.sample(range(-100, 101), rng.randrange(31)) for _ in range(120))
    for values in fixed:
        expected = -1
        for index in range(1, len(values)):
            if values[index] < values[index - 1]:
                expected = index
        _int_result(function(list(values)), expected)


_TESTS = {
    "P000": _test_p000, "P002": _test_p002, "P006": _test_p006,
    "P009": _test_p009, "P022": _test_p022, "P023": _test_p023,
    "P032": _test_p032, "P039": _test_p039, "P052": _test_p052,
    "P063": _test_p063, "P076": _test_p076, "P099": _test_p099,
    "P102": _test_p102, "P112": _test_p112, "P123": _test_p123,
    "P124": _test_p124, "P126": _test_p126, "P127": _test_p127,
    "P128": _test_p128, "P135": _test_p135,
}
