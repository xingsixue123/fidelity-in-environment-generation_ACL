import json
import os
import random
import signal
import subprocess
import sys
import tempfile
import time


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


def _string_sequence(n):
    return " ".join(str(i) for i in range(n + 1))


def _sort_numbers(numbers):
    words = "zero one two three four five six seven eight nine".split()
    values = {word: value for value, word in enumerate(words)}
    return " ".join(sorted(numbers.split(" "), key=values.__getitem__)) if numbers else ""


def _concatenate(strings):
    return "".join(strings)


def _max_element(values):
    return max(values)


def _pairs_sum_to_zero(values):
    seen = set()
    for value in values:
        if -value in seen:
            return True
        seen.add(value)
    return False


def _median(values):
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def _add(x, y):
    return x + y


def _fib(n):
    previous, current = 0, 1
    for _ in range(n):
        previous, current = current, previous + current
    return previous


def _vowels_count(text):
    count = sum(character.lower() in "aeiou" for character in text)
    return count + bool(text and text[-1] in "yY")


def _is_multiply_prime(value):
    if value <= 0:
        return False
    factors = 0
    divisor = 2
    while divisor * divisor <= value:
        while value % divisor == 0:
            factors += 1
            value //= divisor
        divisor += 1
    if value > 1:
        factors += 1
    return factors == 3


def _integer_cube_root(value):
    low, high = 0, 1
    while high ** 3 <= value:
        high *= 2
    while low + 1 < high:
        middle = (low + high) // 2
        if middle ** 3 <= value:
            low = middle
        else:
            high = middle
    return low


def _iscube(value):
    root = _integer_cube_root(abs(value))
    return root ** 3 == abs(value)


def _check_dict_case(dictionary):
    if not dictionary:
        return False
    return all(key.islower() for key in dictionary) or all(key.isupper() for key in dictionary)


def _even_odd_palindrome(n):
    even = odd = 0
    for value in range(1, n + 1):
        text = str(value)
        if text == text[::-1]:
            if value % 2:
                odd += 1
            else:
                even += 1
    return even, odd


def _histogram(test):
    counts = {}
    for token in test.split():
        counts[token] = counts.get(token, 0) + 1
    if not counts:
        return {}
    highest = max(counts.values())
    return {key: value for key, value in counts.items() if value == highest}


def _sort_array(arr):
    return sorted(arr, key=lambda value: (abs(value).bit_count(), value))


def _solution(lst):
    return sum(value for value in lst[::2] if value % 2)


def _split_words(txt):
    if any(character.isspace() for character in txt):
        return txt.split()
    if "," in txt:
        return txt.split(",")
    return sum("a" <= character <= "z" and (ord(character) - ord("a")) % 2 for character in txt)


def _digits(n):
    product = 1
    found_odd = False
    for character in str(n):
        digit = int(character)
        if digit % 2:
            product *= digit
            found_odd = True
    return product if found_odd else 0


def _is_nested(string):
    for start in range(len(string)):
        depth = 0
        maximum_depth = 0
        for character in string[start:]:
            depth += 1 if character == "[" else -1
            if depth < 0:
                break
            maximum_depth = max(maximum_depth, depth)
            if depth == 0 and maximum_depth >= 2:
                return True
    return False


def _do_algebra(operator, operand):
    pieces = [str(operand[0])]
    for operation, value in zip(operator, operand[1:]):
        pieces.extend((operation, str(value)))
    return eval(" ".join(pieces), {"__builtins__": {}}, {})


_REFERENCES = {
    "P015": _string_sequence,
    "P019": _sort_numbers,
    "P028": _concatenate,
    "P035": _max_element,
    "P043": _pairs_sum_to_zero,
    "P047": _median,
    "P053": _add,
    "P055": _fib,
    "P064": _vowels_count,
    "P075": _is_multiply_prime,
    "P077": _iscube,
    "P095": _check_dict_case,
    "P107": _even_odd_palindrome,
    "P111": _histogram,
    "P116": _sort_array,
    "P121": _solution,
    "P125": _split_words,
    "P131": _digits,
    "P132": _is_nested,
    "P160": _do_algebra,
}


def _inputs(task_id):
    if task_id == "P015":
        return [(1000000,), (0,), (1,), (5,), (9,), (10,), (127,)]

    if task_id == "P019":
        return [
            ("",),
            ("three one five",),
            ("nine eight seven six five four three two one zero",),
            ("two two three three four five six",),
            ("zero",),
            ("nine zero nine zero eight eight",),
            ("one two one two one",),
            ("four five six seven eight nine",),
            ("zero one zero one zero",),
        ]

    if task_id == "P028":
        return [
            ([],),
            (["a", "b", "c"],),
            ([""],),
            (["", "", ""],),
            (["hello", " ", "world", "!"],),
            (["single"],),
            (["λ", "雪", "🙂"],),
            ([str(i) for i in range(500)],),
        ]

    if task_id == "P035":
        fixed = [
            [1, 2, 3],
            [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
            [-7],
            [-10, -20, -3, -100],
            [0, 0, 0],
            [10**40, -(10**40), 10**39],
            [1, 2.5, 2],
            [-10, -2.5, -3],
            [0.0, -0.0],
            [float("-inf"), -1.0, 0.0],
            [float("inf"), 100.0, -100.0],
        ]
        rng = random.Random(35035)
        generated = []
        for index in range(230):
            length = 1 + index % 35
            values = [rng.uniform(-1e7, 1e7) for _ in range(length)]
            if index % 9 == 0:
                values.extend(values[: length // 2])
            generated.append(values)
        return [(values,) for values in fixed + generated]

    if task_id == "P043":
        fixed = [
            [],
            [0],
            [0, 0],
            [1, 3, 5, 0],
            [1, 3, -2, 1],
            [1, 2, 3, 7],
            [2, 4, -5, 3, 5, 7],
            [1],
            [1, -1],
            [-1, 1],
            [2, 2, -2],
            [10**30, -(10**30)],
            [10**30, 0, 10**30],
            [0, 1, 2, 0, 3],
            [-5, -4, -3, -2],
        ]
        rng = random.Random(43043)
        generated = [[rng.randint(-50, 50) for _ in range(rng.randrange(31))] for _ in range(60)]
        return [(values,) for values in fixed + generated]

    if task_id == "P047":
        fixed = [
            [3, 1, 2, 4, 5],
            [-10, 4, 6, 1000, 10, 20],
            [1],
            [1, 2],
            [2, 1, 3, 4],
            [5, 5, 5, 5],
            [-9, -1, -4, -2],
            [10**30, -(10**30)],
            [0.1, 0.2, 0.3],
            [1.5],
        ]
        rng = random.Random(47047)
        generated = []
        for index in range(150):
            length = 1 + index % 24
            generated.append([rng.uniform(-10000, 10000) for _ in range(length)])
        return [(values,) for values in fixed + generated]

    if task_id == "P053":
        pairs = [
            (2, 3),
            (5, 7),
            (0, 0),
            (0, 99),
            (-1, 1),
            (-50, -70),
            (True, True),
            (True, False),
            (False, False),
            (True, 8),
            (10**29, 10**29),
            (10**29 - 1, 1),
            (-(10**29), 10**29 - 1),
            (123456789012345678901234567890, -12345678901234567890123456789),
        ]
        rng = random.Random(53053)
        for _ in range(20):
            pairs.append((rng.randint(-(10**29), 10**29), rng.randint(-(10**29), 10**29)))
        return pairs

    if task_id == "P055":
        return [(86,)] + [(n,) for n in range(87)] + [(False,), (True,)]

    if task_id == "P064":
        fixed = [
            "",
            "abcde",
            "ACEDY",
            "y",
            "Y",
            "ay",
            "ya",
            "rhythm",
            "yellow",
            "AEIOU",
            "bcdfg",
            "aEiOuY",
            "happy",
            "HAPPY",
            "yyYY",
            "queue",
        ]
        rng = random.Random(64064)
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        generated = ["".join(rng.choice(alphabet) for _ in range(rng.randrange(41))) for _ in range(100)]
        return [(text,) for text in fixed + generated]

    if task_id == "P075":
        return [(value,) for value in list(range(1, 100)) + list(range(0, -28, -1)) + [-102, -50]]

    if task_id == "P077":
        root = 464158883
        cube = root ** 3
        values = [cube, cube + 1, cube - 1, -cube, -cube - 1, 0, 1, -1, 2, -2, 64, -64, 180, -180]
        rng = random.Random(77077)
        for _ in range(35):
            root = rng.randint(0, 500000000)
            cube = root ** 3
            values.extend((cube, -cube, cube + 1, -(cube + 1)))
        for _ in range(20):
            values.append(rng.randint(-(10**26), 10**26))
        return [(value,) for value in values]

    if task_id == "P095":
        dictionaries = [
            {},
            {"a": "apple", "b": "banana"},
            {"a": "apple", "A": "banana", "B": "banana"},
            {"Name": "John", "Age": "36", "City": "Houston"},
            {"STATE": "NC", "ZIP": "12345"},
            {"1": "x"},
            {"2019": "x"},
            {"8": "x"},
            {"": "x"},
            {"p": 1, "5": 2, "a": 3},
            {"a1": 1, "b": 2},
            {"first_name": 1, "or$50,00ange": 2},
            {"A1": 1, "B_": 2},
            {"A$1": 1, "B_C": 2},
            {"a": 1, "B": 2},
            {"lower_case": 1},
            {"UPPER_CASE": 1},
            {"_": 1},
            {"$50,00": 1},
            {"a": 1, "": 2},
            {"A": 1, "1": 2},
        ]
        return [(dictionary,) for dictionary in dictionaries]

    if task_id == "P107":
        return [(n,) for n in list(range(1, 151)) + [200, 500, 999, 1000]]

    if task_id == "P111":
        fixed = [
            "",
            "a b c",
            "a b b a",
            "a b c a b",
            "b b b b a",
            "a  b ",
            " a",
            " p r",
            "h  i j j   k l  m  o o  ",
            "z",
            "z z z z a a",
            "  a   b  a   b  ",
            "q  q q   r r r  s s",
        ]
        rng = random.Random(111111)
        generated = []
        for _ in range(100):
            tokens = [rng.choice("abcdefghijklm") for _ in range(rng.randint(1, 35))]
            separator_count = len(tokens) - 1
            text = rng.choice(["", " ", "  "])
            for index, token in enumerate(tokens):
                text += token
                if index < separator_count:
                    text += rng.choice([" ", "  ", "   ", "    "])
            text += rng.choice(["", " ", "   "])
            generated.append(text)
        return [(text,) for text in fixed + generated]

    if task_id == "P116":
        fixed = [
            [1, 5, 2, 3, 4],
            [-2, -3, -4, -5, -6],
            [1, 0, 2, 3, 4],
            [],
            [0],
            [0, 0, 1, 1],
            [7, 8, 15, 16, 31, 32],
            [3, 5, 6, 9, 10, 12],
            [2**100, 2**100 - 1, 0, 2**99],
        ]
        rng = random.Random(116116)
        generated = [[rng.randint(0, 10**12) for _ in range(rng.randrange(45))] for _ in range(50)]
        return [(values,) for values in fixed + generated]

    if task_id == "P121":
        fixed = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [1], [2], [-3, 4, -5], [0, 0, 0], [10**30, 1, 3]]
        rng = random.Random(121121)
        generated = [[rng.randint(-1000, 1000) for _ in range(rng.randint(1, 40))] for _ in range(100)]
        return [(values,) for values in fixed + generated]

    if task_id == "P125":
        texts = [
            "",
            "Hello world!",
            "Hello,world!",
            "abcdef",
            "a",
            "b",
            "abc",
            "ABC",
            "  Hello   world  ",
            "\nHello\nworld!\n",
            "one,two,three",
            "one, two",
            "a,b\nc,d",
            "ab!cd",
            "xyz",
            "zzz",
            "a,b,c",
            "  one\n two   three ",
            "leading,comma",
            "lowerUPPER",
        ]
        rng = random.Random(125125)
        for _ in range(30):
            words = ["".join(rng.choice("abcXYZ") for _ in range(rng.randint(1, 12))) for _ in range(rng.randint(1, 8))]
            if rng.randrange(2):
                texts.append(rng.choice([" ", "  ", "\n", " \n "]).join(words))
            else:
                texts.append(",".join(words))
        return [(text,) for text in texts]

    if task_id == "P131":
        values = [1, 4, 235, 999, 2468, 101, 1002, 10, 20, 111111, 222222, 13057, 10**100 + 13579]
        rng = random.Random(131131)
        values.extend(rng.randint(1, 10**50) for _ in range(50))
        return [(value,) for value in values]

    if task_id == "P132":
        strings = [
            "[]" * 234 + "[",
            "[[]" * 156,
            "[" * 469,
            "]" * 469,
            "[]" * 200 + "[[]]" + "[]" * 32,
            "[" * 234 + "]" * 234,
            "[[]]",
            "[]]]]]]][[[[[]",
            "[]",
            "[][]",
            "[][][]",
            "[[][]]",
            "[[]][[",
            "[[][][",
            "",
            "[",
            "]",
            "[[",
            "]]",
            "[[]",
            "[[[]",
            "[[[]]]",
            "[][[[]]][]",
            "[[[]]",
            "][[[]]]",
            "[[][]][]",
            "[][][[[]]]",
        ]
        rng = random.Random(132132)
        for _ in range(35):
            length = rng.randint(1, 469)
            strings.append("".join(rng.choice("[]") for _ in range(length)))
        return [(text,) for text in strings]

    if task_id == "P160":
        cases = [
            (["+", "*", "-"], [2, 3, 4, 5]),
            (["+"], [2, 3]),
            (["-"], [10, 4]),
            (["//"], [7, 2]),
            (["**"], [2, 10]),
            (["*", "+"], [2, 3, 4]),
            (["-", "//"], [10, 7, 2]),
            (["//", "-"], [10, 7, 2]),
            (["**", "**"], [2, 3, 2]),
            (["*", "**", "+"], [2, 3, 2, 5]),
            (["+", "//", "*"], [20, 3, 2, 4]),
            (["**", "*"], [2, 3, 2]),
            (["//", "**"], [20, 2, 2]),
            (["-", "+"], [10, 3, 2]),
            (["//", "//"], [100, 3, 3]),
            (["+", "**"], [0, 0, 0]),
            (["*", "-", "//"], [8, 3, 20, 3]),
        ]
        rng = random.Random(160160)
        operations = ["+", "-", "*", "//", "**"]
        attempts = 0
        while len(cases) < 50 and attempts < 1000:
            attempts += 1
            count = rng.randint(1, 5)
            operators = [rng.choice(operations) for _ in range(count)]
            operands = [rng.randint(0, 12) for _ in range(count + 1)]
            valid = True
            for index, operation in enumerate(operators):
                if operation == "**":
                    operands[index] = min(operands[index], 8)
                    operands[index + 1] = min(operands[index + 1], 4)
                if operation == "//" and operands[index + 1] == 0:
                    valid = False
            if not valid:
                continue
            try:
                result = _do_algebra(operators, operands)
            except (ArithmeticError, ValueError, OverflowError):
                continue
            if result.bit_length() > 10000:
                continue
            cases.append((operators, operands))
        return cases

    raise KeyError(task_id)


_WORKER = r'''
import contextlib
import json
import os
import signal
import sys


class TestTimeout(Exception):
    pass


def timed_out(signum, frame):
    raise TestTimeout()


def equal(actual, expected):
    if isinstance(expected, dict) and set(expected) == {"__verifier_tuple__"}:
        expected = tuple(expected["__verifier_tuple__"])
    if isinstance(expected, float):
        try:
            if bool(actual == expected):
                return True
            return bool(abs(actual - expected) <= 1e-6)
        except BaseException:
            return False
    try:
        return bool(actual == expected)
    except BaseException:
        return False


def record(path, ok, case=None):
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as stream:
        json.dump({"ok": ok, "case": case}, stream)
    os.replace(temporary, path)


def main():
    input_path, result_path = sys.argv[1], sys.argv[2]
    try:
        with open(input_path, "r", encoding="utf-8") as stream:
            payload = json.load(stream)
        namespace = {"__name__": "__submission__"}
        with open(os.devnull, "w") as null, contextlib.redirect_stdout(null), contextlib.redirect_stderr(null):
            exec(compile(payload["code"], "<submission>", "exec"), namespace)
            function = namespace.get(payload["function"])
            if not callable(function):
                record(result_path, False)
                return
            signal.signal(signal.SIGALRM, timed_out)
            for index, case in enumerate(payload["cases"]):
                signal.setitimer(signal.ITIMER_REAL, case["timeout"])
                try:
                    actual = function(*case["args"])
                    matches = equal(actual, case["expected"])
                except BaseException:
                    signal.setitimer(signal.ITIMER_REAL, 0)
                    record(result_path, False, index)
                    return
                signal.setitimer(signal.ITIMER_REAL, 0)
                if not matches:
                    record(result_path, False, index)
                    return
        record(result_path, True)
    except BaseException:
        try:
            record(result_path, False)
        except BaseException:
            pass


if __name__ == "__main__":
    main()
'''


def _prepare_cases(task_id):
    reference = _REFERENCES[task_id]
    cases = []
    for args in _inputs(task_id):
        started = time.perf_counter()
        expected = reference(*args)
        elapsed = time.perf_counter() - started
        if isinstance(expected, tuple):
            expected = {"__verifier_tuple__": list(expected)}
        cases.append({"args": args, "expected": expected, "timeout": max(4.0, 4.0 * elapsed)})
    return cases


def _terminate(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        try:
            process.kill()
        except ProcessLookupError:
            pass
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        pass


def verify(task_id: str, code: str) -> str:
    try:
        function = _FUNCTIONS[task_id]
        if not isinstance(code, str):
            return "FAIL"
        payload = {"code": code, "function": function, "cases": _prepare_cases(task_id)}
        with tempfile.TemporaryDirectory(prefix="function_verifier_") as directory:
            input_path = os.path.join(directory, "input.json")
            result_path = os.path.join(directory, "result.json")
            with open(input_path, "w", encoding="utf-8") as stream:
                json.dump(payload, stream, ensure_ascii=False)
            process = subprocess.Popen(
                [sys.executable, "-I", "-c", _WORKER, input_path, result_path],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                cwd=directory,
                start_new_session=True,
            )
            try:
                process.wait(timeout=28)
            except subprocess.TimeoutExpired:
                _terminate(process)
                return "FAIL"
            if process.returncode != 0:
                return "FAIL"
            try:
                with open(result_path, "r", encoding="utf-8") as stream:
                    result = json.load(stream)
            except (OSError, ValueError):
                return "FAIL"
            return "PASS" if result == {"ok": True, "case": None} else "FAIL"
    except BaseException:
        return "FAIL"
