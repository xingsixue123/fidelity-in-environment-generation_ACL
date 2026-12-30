import pickle
import random
import re
import statistics
import subprocess
import sys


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


def _case(args, expected):
    if not isinstance(args, tuple):
        args = (args,)
    return args, [expected]


def _fibonacci(n):
    previous, current = 0, 1
    for _ in range(n):
        previous, current = current, previous + current
    return previous


def _three_primes(n):
    if n < 2:
        return False
    count = 0
    divisor = 2
    remaining = n
    while divisor * divisor <= remaining:
        while remaining % divisor == 0:
            count += 1
            remaining //= divisor
        divisor += 1
    if remaining > 1:
        count += 1
    return count == 3


def _palindrome_counts(limit):
    even = 0
    odd = 0
    result = []
    for number in range(1, limit + 1):
        text = str(number)
        if text == text[::-1]:
            if number % 2 == 0:
                even += 1
            else:
                odd += 1
        result.append((even, odd))
    return result


def _algebra_result(operators, operands):
    expression = str(operands[0])
    for operator, operand in zip(operators, operands[1:]):
        expression += f" {operator} {operand}"
    return eval(expression, {"__builtins__": {}}, {})


def _cases(task_id):
    rng = random.Random(20261208)
    cases = []

    if task_id == "P015":
        for n in list(range(101)) + [127, 250]:
            cases.append(_case(n, " ".join(map(str, range(n + 1)))))

    elif task_id == "P019":
        names = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
        values = {name: index for index, name in enumerate(names)}
        inputs = ["", "three one five", "nine eight seven six five four three two one zero"]
        inputs += [" ".join(rng.choices(names, k=rng.randrange(1, 35))) for _ in range(150)]
        for text in inputs:
            words = text.split()
            expected = " ".join(sorted(words, key=values.__getitem__))
            cases.append(_case(text, expected))

    elif task_id == "P028":
        inputs = [[], ["a", "b", "c"], [""], ["", "a", "", "bc"], ["λ", "🙂", "\n", "x"]]
        inputs += [["".join(rng.choices("ab XYZ09λ", k=rng.randrange(8))) for _ in range(rng.randrange(30))] for _ in range(150)]
        for strings in inputs:
            cases.append(_case(strings, "".join(strings)))

    elif task_id == "P035":
        inputs = [[1], [1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10], [-9, -2, -9]]
        inputs += [[rng.randrange(-1000, 1001) for _ in range(rng.randrange(1, 60))] for _ in range(150)]
        inputs += [[rng.uniform(-100, 100) for _ in range(rng.randrange(1, 40))] for _ in range(30)]
        for values in inputs:
            cases.append(_case(values, max(values)))

    elif task_id == "P043":
        inputs = [[], [1], [0], [0, 0], [0, 1, 0], [1, -1], [1, 3, 5, 0], [2, 4, -5, 3, 5, 7], [2, -2, -2]]
        inputs += [[rng.randrange(-30, 31) for _ in range(rng.randrange(0, 50))] for _ in range(200)]
        inputs += [[2 * index + 1 for index in range(600)], list(range(1, 500)) + [-499]]
        for values in inputs:
            expected = any(values[i] + values[j] == 0 for i in range(len(values)) for j in range(i + 1, len(values)))
            cases.append(_case(values, expected))

    elif task_id == "P047":
        inputs = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1, 2], [4], [-5, -1, -3, -2]]
        inputs += [[rng.randrange(-100, 101) for _ in range(rng.randrange(1, 60))] for _ in range(180)]
        inputs += [[rng.randrange(-20, 21) / 2 for _ in range(rng.randrange(1, 30))] for _ in range(30)]
        for values in inputs:
            cases.append(_case(values, statistics.median(values)))

    elif task_id == "P053":
        pairs = [(2, 3), (5, 7), (0, 0), (-4, 9), (-8, -3), (10**100, -(10**100) + 7)]
        pairs += [(rng.randrange(-10**20, 10**20), rng.randrange(-10**20, 10**20)) for _ in range(150)]
        for x, y in pairs:
            cases.append(_case((x, y), x + y))

    elif task_id == "P055":
        for n in list(range(81)) + [100, 200]:
            cases.append(_case(n, _fibonacci(n)))

    elif task_id == "P064":
        inputs = ["", "abcde", "ACEDY", "rhythm", "yellow", "Y", "y", "b", "AeIoU", "ya", "eYe", "QUEUE", "sky"]
        alphabet = "aeiouyAEIOUYbcdfghjklmnpqrstvwxzBCDFG"
        inputs += ["".join(rng.choices(alphabet, k=rng.randrange(0, 40))) for _ in range(250)]
        for text in inputs:
            lowered = text.lower()
            expected = sum(lowered.count(vowel) for vowel in "aeiou") + int(lowered.endswith("y"))
            cases.append(_case(text, expected))

    elif task_id == "P075":
        for a in range(-20, 100):
            cases.append(_case(a, _three_primes(a)))

    elif task_id == "P077":
        roots = list(range(-35, 36)) + [-10**10, -10**6, -1000, 1000, 10**6, 10**10]
        inputs = {0, 1, -1, 2, -2, 64, -64, 180}
        for root in roots:
            cube = root**3
            inputs.update((cube, cube - 1, cube + 1))
        for a in sorted(inputs):
            root = round(abs(a) ** (1 / 3))
            expected = any(candidate**3 == a for candidate in (root - 1, root, root + 1, -root - 1, -root, -root + 1))
            cases.append(_case(a, expected))

    elif task_id == "P095":
        inputs = [
            {}, {"a": "apple", "b": "banana"}, {"a": 1, "A": 2, "B": 3},
            {"a": 1, 8: 2}, {"Name": 1, "Age": 2}, {"STATE": 1, "ZIP": 2},
            {"abc123": 1, "xyz!": 2}, {"ABC123": 1, "XYZ!": 2},
            {"123": 1}, {"": 1}, {"!": 2}, {"a": 1, "_": 2},
            {"A": 1, "b": 2}, {1: "a", 2: "b"}, {"a": 1, None: 2},
            {"é": 1, "ñ": 2}, {"É": 1, "Ñ": 2}, {"a": 1, "B": 2, 3: 4},
        ]
        for value in inputs:
            keys = list(value)
            lower = bool(keys) and all(isinstance(key, str) and key.islower() for key in keys)
            upper = bool(keys) and all(isinstance(key, str) and key.isupper() for key in keys)
            cases.append(_case(value, lower or upper))

    elif task_id == "P107":
        counts = _palindrome_counts(1000)
        for n, expected in enumerate(counts, 1):
            cases.append(_case(n, expected))

    elif task_id == "P111":
        inputs = ["", "a b c", "a b b a", "a b c a b", "b b b b a", "z", "z y x z y x"]
        inputs += [" ".join(rng.choices("abcdefghijklmnopqrstuvwxyz", k=rng.randrange(1, 100))) for _ in range(200)]
        for text in inputs:
            words = text.split()
            frequencies = {word: words.count(word) for word in set(words)}
            maximum = max(frequencies.values(), default=0)
            expected = {word: count for word, count in frequencies.items() if count == maximum and count}
            cases.append(_case(text, expected))

    elif task_id == "P116":
        inputs = [[], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4], [8, 3, 2, 4, 16], [0, 0, 1, 1]]
        inputs += [[rng.randrange(0, 1001) for _ in range(rng.randrange(0, 70))] for _ in range(200)]
        for values in inputs:
            expected = sorted(values, key=lambda value: (value.bit_count(), value))
            cases.append(_case(values, expected))
        negative_example = [-2, -3, -4, -5, -6]
        general_rule = sorted(negative_example, key=lambda value: (bin(value).count("1"), value))
        cases.append(((negative_example,), [[-6, -5, -4, -3, -2], general_rule]))

    elif task_id == "P121":
        inputs = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [-3], [-3, 4, -5, 8, 2], [2, 3, 4, 5]]
        inputs += [[rng.randrange(-100, 101) for _ in range(rng.randrange(1, 60))] for _ in range(220)]
        for values in inputs:
            expected = sum(value for index, value in enumerate(values) if index % 2 == 0 and value % 2 != 0)
            cases.append(_case(values, expected))

    elif task_id == "P125":
        inputs = ["Hello world!", "Hello,world!", "abcdef", "", "a b,c", "one two three", "a,bc,def", "bcdf", "ACEace", "xyz", "a1b2d3"]
        inputs += ["".join(rng.choices("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!?", k=rng.randrange(0, 100))) for _ in range(180)]
        for text in inputs:
            if any(character.isspace() for character in text):
                expected = text.split()
            elif "," in text:
                expected = text.split(",")
            else:
                expected = sum(character in "bdflhjlnprtvxz" for character in text)
            cases.append(_case(text, expected))

    elif task_id == "P131":
        inputs = list(range(1, 2001)) + [987654321987654321, 222222222222222222, 100000000000000001]
        for n in inputs:
            product = 1
            found_odd = False
            for character in str(n):
                digit = int(character)
                if digit % 2:
                    product *= digit
                    found_odd = True
            cases.append(_case(n, product if found_odd else 0))

    elif task_id == "P132":
        inputs = ["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[", "[[]", "[[", "]]"]
        inputs += ["".join("[]"[(mask >> index) & 1] for index in range(length)) for length in range(11) for mask in range(1 << length)]
        for text in set(inputs):
            expected = re.search(r"\[.*\[.*\].*\]", text) is not None
            cases.append(_case(text, expected))

    elif task_id == "P160":
        expressions = [
            (["+", "*", "-"], [2, 3, 4, 5]),
            (["**", "**"], [2, 3, 2]),
            (["*", "+"], [2, 3, 4]),
            (["+", "*"], [2, 3, 4]),
            (["//", "+"], [17, 5, 2]),
            (["+", "//"], [17, 5, 2]),
            (["-", "*", "//"], [0, 5, 2, 3]),
            (["**"], [0, 0]),
            (["//"], [0, 1]),
            (["+", "-", "*"], [9, 4, 8, 2]),
        ]
        operators = ["+", "-", "*", "//", "**"]
        while len(expressions) < 220:
            count = rng.randrange(1, 6)
            current_operators = [rng.choice(operators) for _ in range(count)]
            if current_operators.count("**") > 1:
                continue
            operands = [rng.randrange(0, 7) for _ in range(count + 1)]
            if "**" in current_operators:
                index = current_operators.index("**")
                operands[index] = rng.randrange(0, 4)
                operands[index + 1] = rng.randrange(0, 4)
            try:
                _algebra_result(current_operators, operands)
            except ZeroDivisionError:
                continue
            expressions.append((current_operators, operands))
        for current_operators, operands in expressions:
            cases.append(_case((current_operators, operands), _algebra_result(current_operators, operands)))

    return cases


_RUNNER = r'''
import copy
import os
import pickle
import resource
import sys

result_fd = os.dup(1)
status = b"0"
try:
    resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
    resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))
    code, function_name, cases = pickle.load(sys.stdin.buffer)
    devnull = os.open(os.devnull, os.O_WRONLY)
    os.dup2(devnull, 1)
    os.dup2(devnull, 2)
    namespace = {"__name__": "__submission__"}
    exec(compile(code, "<submission>", "exec"), namespace)
    function = namespace.get(function_name)
    if not callable(function):
        raise TypeError("required function is missing")
    for args, alternatives in cases:
        actual = function(*copy.deepcopy(args))
        matched = False
        for expected in alternatives:
            try:
                if actual == expected:
                    matched = True
                    break
            except BaseException:
                pass
        if not matched:
            raise AssertionError("wrong result")
    status = b"1"
except BaseException:
    status = b"0"
try:
    os.write(result_fd, status)
except BaseException:
    pass
'''


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in _FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        cases = _cases(task_id)
        payload = pickle.dumps((code, _FUNCTIONS[task_id], cases), protocol=5)
        completed = subprocess.run(
            [sys.executable, "-I", "-c", _RUNNER],
            input=payload,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=12,
            check=False,
        )
        if completed.returncode == 0 and completed.stdout == b"1":
            return "PASS"
        return "FAIL"
    except BaseException:
        return "FAIL"
