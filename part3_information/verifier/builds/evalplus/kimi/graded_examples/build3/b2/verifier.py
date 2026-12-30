"""Hidden verifier for the function-level tasks in this directory."""

import json
import os
import random
import signal
import subprocess
import sys
import tempfile


_FUNCTIONS = {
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


def _pack(value):
    """JSON encoding which retains distinctions such as tuple/list and bool/int."""
    kind = type(value)
    if value is None:
        return ["none", None]
    if kind in (bool, int, float, str):
        return [kind.__name__, value]
    if kind is list:
        return ["list", [_pack(item) for item in value]]
    if kind is tuple:
        return ["tuple", [_pack(item) for item in value]]
    if kind is dict:
        items = [[_pack(key), _pack(item)] for key, item in value.items()]
        items.sort(key=lambda item: json.dumps(item[0], sort_keys=True, ensure_ascii=False))
        return ["dict", items]
    raise TypeError("unsupported test value")


def _case(args, expected):
    return [[_pack(arg) for arg in args], _pack(expected)]


def _fibonacci(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _median(values):
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def _multiply_prime(value):
    if value < 2:
        return False
    count = 0
    divisor = 2
    remaining = value
    while divisor * divisor <= remaining:
        while remaining % divisor == 0:
            remaining //= divisor
            count += 1
        divisor += 1
    if remaining > 1:
        count += 1
    return count == 3


def _is_cube(value):
    target = abs(value)
    low, high = 0, 1
    while high ** 3 < target:
        high *= 2
    while low <= high:
        middle = (low + high) // 2
        cube = middle ** 3
        if cube == target:
            return True
        if cube < target:
            low = middle + 1
        else:
            high = middle - 1
    return False


def _nested(string):
    # The reference treats nesting within a complete balanced component as
    # significant; unmatched closing brackets reset the current component.
    depth = 0
    maximum = 0
    for char in string:
        if char == "[":
            depth += 1
            maximum = max(maximum, depth)
        else:
            depth -= 1
            if depth < 0:
                depth = 0
                maximum = 0
            elif depth == 0:
                if maximum >= 2:
                    return True
                maximum = 0
    return False


def _algebra(operators, operands):
    # Python precedence: ** (right associative), then *, //, then +, -.
    values = [operands[0]]
    ops = []
    precedence = {"+": 1, "-": 1, "*": 2, "//": 2, "**": 3}

    def apply():
        right = values.pop()
        left = values.pop()
        op = ops.pop()
        if op == "+":
            values.append(left + right)
        elif op == "-":
            values.append(left - right)
        elif op == "*":
            values.append(left * right)
        elif op == "//":
            values.append(left // right)
        else:
            values.append(left ** right)

    for op, operand in zip(operators, operands[1:]):
        while ops and (
            precedence[ops[-1]] > precedence[op]
            or (precedence[ops[-1]] == precedence[op] and op != "**")
        ):
            apply()
        ops.append(op)
        values.append(operand)
    while ops:
        apply()
    return values[0]


def _cases(task_id):
    cases = []
    add = lambda args, expected: cases.append(_case(args, expected))

    if task_id == "P015":
        for n in list(range(31)) + [50, 99, 100, 250, 1000]:
            add((n,), " ".join(str(i) for i in range(n + 1)))

    elif task_id == "P019":
        words = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
        inputs = ["", "zero", "nine", "three one five", "two two three three four five six",
                  "nine eight seven six five four three two one zero", "one one one", "  two   one  "]
        rng = random.Random(19019)
        for _ in range(45):
            inputs.append(" ".join(rng.choice(words) for _ in range(rng.randrange(1, 35))))
        for text in inputs:
            ordered = sorted(text.split(), key=words.index)
            add((text,), " ".join(ordered))

    elif task_id == "P028":
        inputs = [[], [""], ["a"], ["a", "b", "c"], ["", "a", "", "b", ""],
                  ["hello", " ", "world", "!"], ["α", "β", "🙂"], ["\n", "\t", "x"],
                  [str(i) for i in range(1000)], ["xyz"] * 3000]
        for strings in inputs:
            add((strings,), "".join(strings))

    elif task_id == "P035":
        inputs = [[1], [0], [-7], [1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
                  [-1, -2, -3, -4, -5], [2, 2, 2], [float("-inf"), -1.5, 0.0],
                  [1, 3, 3, 5, 6, 6, 6, 8, 8, 9, 9, 9, 9, 10, 10, 10, 12, 12,
                   13, 13, 13, 13, 13, 14, 14, 15, 15, 15, 17, 17, 18, 19, 20]]
        rng = random.Random(35035)
        for size in [2, 3, 10, 31, 100, 300]:
            for _ in range(4):
                inputs.append([rng.randrange(-10**8, 10**8) for _ in range(size)])
        for values in inputs:
            add((values,), max(values))

    elif task_id == "P043":
        inputs = [[], "", [1], [0], [0, 0], [0, 0, 0], [1, -1], [1, 3, 5, 0],
                  [1, 3, -2, 1], [1, 2, 3, 7], [2, 4, -5, 3, 5, 7], [2, -2, -2],
                  [10**100, -(10**100)], [10**100, 0, 0]]
        rng = random.Random(43043)
        for _ in range(80):
            values = [rng.randrange(-30, 31) for _ in range(rng.randrange(0, 45))]
            inputs.append(values)
        for values in inputs:
            expected = any(values[i] + values[j] == 0 for i in range(len(values))
                           for j in range(i + 1, len(values)))
            add((values,), expected)

    elif task_id == "P047":
        inputs = [[1], [-3], [3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1, 2],
                  [2, 1], [5, 5, 5, 5], [0.5, -2.5, 7.0], [-4.0, 8.0],
                  [10**100, -(10**100)]]
        rng = random.Random(47047)
        for size in range(2, 30):
            inputs.append([rng.randrange(-1000, 1001) for _ in range(size)])
        for values in inputs:
            add((values,), _median(values))

    elif task_id == "P053":
        pairs = [(0, 1), (2, 3), (5, 7), (0, 0), (-1, 1), (-9, -4), (100, -250),
                 (10**200, -(10**199)), (10**500, 10**500)]
        rng = random.Random(53053)
        pairs.extend((rng.randrange(-10**30, 10**30), rng.randrange(-10**30, 10**30))
                     for _ in range(50))
        for x, y in pairs:
            add((x, y), x + y)

    elif task_id == "P055":
        for n in list(range(31)) + [40, 63, 64, 100, 127, 128, 250, 500, 1000]:
            add((n,), _fibonacci(n))

    elif task_id == "P064":
        inputs = ["", "a", "y", "Y", "why", "yy", "yay", "abcde", "ACEDY", "bcdfg", "rhythm",
                  "aeiou", "AEIOU", "aeiouy", "YAEIOU", "yellow", "happy", "HAPPY", "sky!",
                  "a e i o u y", "12345", "!@#$%", "Ÿ", "Äy", "aYb", "xyzXYZ"]
        rng = random.Random(64064)
        alphabet = "aeiouyAEIOUYbcdfghXYZ012 !"
        for _ in range(60):
            inputs.append("".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 70))))
        for text in inputs:
            expected = sum(char.lower() in "aeiou" for char in text) + text.lower().endswith("y")
            add((text,), expected)

    elif task_id == "P075":
        for value in range(-200, 100):
            add((value,), _multiply_prime(value))

    elif task_id == "P077":
        values = list(range(-250, 251)) + [987654321, 99999999999999999999999999]
        for root in [3, 10, 999, 1000, 10000, 10**6, 10**12, 10**30, -(10**30)]:
            cube = root ** 3
            values.extend([cube - 1, cube, cube + 1, -cube - 1, -cube, -cube + 1])
        for value in values:
            add((value,), _is_cube(value))

    elif task_id == "P095":
        dictionaries = [{}, {"a": "apple", "b": "banana"}, {"a": 1, "A": 2, "B": 3},
                        {"a": 1, 8: 2}, {"Name": 1, "Age": 2, "City": 3},
                        {"STATE": "NC", "ZIP": "12345"}, {"p": 1, "5": 2, "a": 3},
                        {"p": 1, "A": 2, "B": 3}, {"ABC": 1}, {"abc": 1}, {"": 1},
                        {"123": 1}, {"!!!": 1}, {"a1": 1, "b!": 2}, {"A1": 1, "B!": 2},
                        {"a": 1, "B": 2}, {None: 1}, {(1, 2): 3}, {True: 1},
                        {"ß": 1, "ä": 2}, {"Ä": 1, "Ö": 2}, {"a": 1, None: 2}]
        for dictionary in dictionaries:
            expected = bool(dictionary) and (
                all(isinstance(key, str) and key.islower() for key in dictionary)
                or all(isinstance(key, str) and key.isupper() for key in dictionary)
            )
            add((dictionary,), expected)

    elif task_id == "P107":
        for n in range(1, 1001):
            palindromes = [i for i in range(1, n + 1) if str(i) == str(i)[::-1]]
            add((n,), (sum(i % 2 == 0 for i in palindromes), sum(i % 2 == 1 for i in palindromes)))

    elif task_id == "P111":
        inputs = ["", "a", "a b c", "a b b a", "a b c a b", "b b b b a", "z z z", "a   b  a",
                  "a\tb\tb", "q w e r t y u i o p a s d f g h j k l z x c v b n m"]
        rng = random.Random(111111)
        for _ in range(70):
            inputs.append(" ".join(rng.choice("abcdefghij") for _ in range(rng.randrange(0, 100))))
        for text in inputs:
            counts = {}
            for letter in text.split():
                counts[letter] = counts.get(letter, 0) + 1
            maximum = max(counts.values(), default=0)
            add((text,), {key: value for key, value in counts.items() if value == maximum})

    elif task_id == "P116":
        inputs = [[], [0], [1, 5, 2, 3, 4], [-2, -3, -4, -5, -6], [1, 0, 2, 3, 4],
                  list(range(-30, 31)), [7, 7, 3, 3, 0, 0], [2**200, 2**200 - 1, -(2**200)]]
        rng = random.Random(116116)
        for _ in range(35):
            inputs.append([rng.randrange(-10**12, 10**12) for _ in range(rng.randrange(0, 150))])
        for values in inputs:
            add((values,), sorted(values, key=lambda value: (bin(value).count("1"), value)))

    elif task_id == "P121":
        inputs = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [1], [2], [-1],
                  [-3, 100, -5, 200], [1, 3, 5, 7], [2, 4, 6, 8], [0, 0, 0],
                  [-(10**100), 2, 10**100 + 1]]
        rng = random.Random(121121)
        for _ in range(60):
            inputs.append([rng.randrange(-1000, 1001) for _ in range(rng.randrange(1, 100))])
        for values in inputs:
            add((values,), sum(value for index, value in enumerate(values)
                               if index % 2 == 0 and value % 2 != 0))

    elif task_id == "P125":
        inputs = ["Hello world!", "Hello,world!", "abcdef", "", " ", "   ", "a", "b", "bdfhj",
                  "Hello ,Helaabc123lo? rld  !", "one,two,three", ",a,", "a, b", "a ,b",
                  "two\twords", "two\nwords", "two\r\nwords", "no whitespace!", "ABCdefXYZ",
                  "a1b2c3", "éèê", ",,", "a,b c,d", "x\ty,z"]
        for text in inputs:
            if " " in text:
                expected = text.split()
            elif "," in text:
                expected = text.split(",")
            else:
                expected = sum(char.islower() and (ord(char) - ord("a")) % 2 == 1
                               for char in text)
            add((text,), expected)

    elif task_id == "P131":
        values = list(range(1, 501)) + [2468, 1020304050, 111111, 9999999999, 1000000001,
                                       12345678901234567890, 22222222222222222220,
                                       10**200 + 13579]
        for value in values:
            product = 1
            found = False
            for char in str(value):
                digit = int(char)
                if digit % 2:
                    product *= digit
                    found = True
            add((value,), product if found else 0)

    elif task_id == "P132":
        inputs = ["", "[", "]", "[]", "[[", "]]", "[[]]", "[][]", "[][][]", "[[][]]", "[[]][[",
                  "[]]]]]]][[[[[]", "[[]", "[[]]]", "][[]]", "[[[]]]", "[[[]]", "[][[[]]",
                  "[[][][]", "][][[]]", "[[[]][]]", "[[[][]]]", "[[[]]]][", "][[][]]["]
        for length in range(1, 9):
            for mask in range(1 << length):
                inputs.append("".join("[" if mask & (1 << i) else "]" for i in range(length)))
        rng = random.Random(132132)
        for _ in range(100):
            inputs.append("".join(rng.choice("[]") for _ in range(rng.randrange(0, 70))))
        for string in inputs:
            add((string,), _nested(string))

    elif task_id == "P160":
        tests = [(["+", "*", "-"], [2, 3, 4, 5]), (["**", "*", "+"], [2, 3, 4, 5]),
                 (["+"], [0, 0]), (["-"], [10, 20]), (["*"], [0, 999]), (["//"], [99, 2]),
                 (["**"], [2, 10]), (["**", "**"], [2, 3, 2]),
                 (["+", "-", "+"], [10, 3, 2, 1]), (["*", "+", "*"], [2, 3, 4, 5]),
                 (["-", "//"], [1, 5, 2]), (["//", "+"], [1, 2, 3]),
                 (["**", "//", "+"], [2, 5, 3, 4]), (["+", "**", "*"], [1, 2, 3, 2]),
                 (["*", "*", "//", "+"], [9, 8, 7, 6, 5]),
                 (["-", "-", "-"], [100, 20, 3, 1]), (["**", "-", "**"], [2, 4, 3, 2])]
        rng = random.Random(160160)
        for _ in range(60):
            size = rng.randrange(2, 6)
            operands = [rng.randrange(0, 13) for _ in range(size)]
            operators = [rng.choice(["+", "-", "*", "//"]) for _ in range(size - 1)]
            # Keep exponentiation isolated and small: arbitrary chains such as
            # 5**5**5**5 are valid Python but unsuitable for a bounded test.
            if rng.randrange(2):
                index = rng.randrange(size - 1)
                operators[index] = "**"
                operands[index] = rng.randrange(0, 5)
                operands[index + 1] = rng.randrange(0, 6)
            for index, op in enumerate(operators):
                if op == "//" and operands[index + 1] == 0:
                    operands[index + 1] = 1
            try:
                expected = _algebra(operators, operands)
                if expected.bit_length() > 10000:
                    continue
            except (ZeroDivisionError, ValueError, OverflowError):
                continue
            tests.append((operators, operands))
        for operators, operands in tests:
            add((operators, operands), _algebra(operators, operands))

    return cases


_RUNNER = r'''
import copy
import builtins
import json
import os
import resource
import sys

_REAL_EXIT = os._exit


def unpack(value):
    kind, data = value
    if kind == "none":
        return None
    if kind in ("bool", "int", "float", "str"):
        return data
    if kind == "list":
        return [unpack(item) for item in data]
    if kind == "tuple":
        return tuple(unpack(item) for item in data)
    if kind == "dict":
        return {unpack(key): unpack(item) for key, item in data}
    raise TypeError("bad test encoding")


def pack(value):
    kind = type(value)
    if value is None:
        return ["none", None]
    if kind in (bool, int, float, str):
        return [kind.__name__, value]
    if kind is list:
        return ["list", [pack(item) for item in value]]
    if kind is tuple:
        return ["tuple", [pack(item) for item in value]]
    if kind is dict:
        items = [[pack(key), pack(item)] for key, item in value.items()]
        items.sort(key=lambda item: json.dumps(item[0], sort_keys=True, ensure_ascii=False))
        return ["dict", items]
    raise TypeError("wrong result type")


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (4, 5))
    resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024,) * 2)
    try:
        resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
    except (ValueError, OSError):
        pass
    payload = json.load(sys.stdin)
    devnull = os.open(os.devnull, os.O_WRONLY)
    os.dup2(devnull, 1)
    os.dup2(devnull, 2)
    namespace = {"__name__": "__submission__"}
    def guarded_exit(status=0):
        if status == 42:
            _REAL_EXIT(1)
        _REAL_EXIT(status)
    os._exit = guarded_exit
    submission_builtins = dict(vars(builtins))
    namespace["__builtins__"] = submission_builtins
    exec(compile(payload["code"], "<submission>", "exec"), namespace)
    function = namespace.get(payload["function"])
    if not callable(function):
        raise TypeError("required function is missing")
    for raw_args, raw_expected in payload["cases"]:
        args = [unpack(item) for item in raw_args]
        expected = unpack(raw_expected)
        actual = function(*copy.deepcopy(args))
        if pack(actual) != pack(expected):
            raise AssertionError("wrong result")

try:
    main()
except BaseException:
    _REAL_EXIT(1)
_REAL_EXIT(42)
'''


def verify(task_id: str, code: str) -> str:
    """Return PASS only when every test for task_id succeeds in a subprocess."""
    process = None
    try:
        if task_id not in _FUNCTIONS or not isinstance(code, str) or len(code) > 2_000_000:
            return "FAIL"
        cases = _cases(task_id)
        payload = {"code": code, "function": _FUNCTIONS[task_id], "cases": cases}
        with tempfile.TemporaryDirectory(prefix="function_verifier_") as directory:
            process = subprocess.Popen(
                [sys.executable, "-I", "-c", _RUNNER],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                cwd=directory,
                start_new_session=True,
            )
            try:
                process.communicate(json.dumps(payload).encode("utf-8"), timeout=6.0)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    process.kill()
                process.communicate()
                return "FAIL"
            return "PASS" if process.returncode == 42 else "FAIL"
    except BaseException:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                try:
                    process.kill()
                except BaseException:
                    pass
        return "FAIL"
