"""Subprocess-based verifier for the function-level tasks in this batch."""

import itertools
import json
import math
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


def _case(arguments, *expected):
    return arguments, expected


def _fib(number):
    previous, current = 0, 1
    for _ in range(number):
        previous, current = current, previous + current
    return previous


def _median(values):
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def _three_prime_factors(number):
    if number < 2:
        return False
    count = 0
    divisor = 2
    while divisor * divisor <= number:
        while number % divisor == 0:
            number //= divisor
            count += 1
        divisor += 1
    if number > 1:
        count += 1
    return count == 3


def _is_cube(number):
    target = abs(number)
    low, high = 0, target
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


def _nested_expected(string):
    # A balanced subsequence has nesting iff it contains [ [ ... ] ... ].
    state = 0
    pattern = "[[]]"
    for character in string:
        if state < 4 and character == pattern[state]:
            state += 1
    return state == 4


def _nested_span_expected(string):
    for start in range(len(string)):
        depth = 0
        maximum = 0
        for character in string[start:]:
            depth += 1 if character == "[" else -1
            maximum = max(maximum, depth)
            if depth < 0:
                break
            if depth == 0 and maximum >= 2:
                return True
    return False


def _split_expected(text):
    if any(character.isspace() for character in text):
        return text.split()
    if "," in text:
        return text.split(",")
    return sum(
        1
        for character in text
        if "a" <= character <= "z" and (ord(character) - ord("a")) % 2 == 1
    )


def _digit_product(number):
    product = 1
    found = False
    for character in str(number):
        digit = int(character)
        if digit % 2:
            product *= digit
            found = True
    return product if found else 0


def _algebra_expected(operators, operands):
    pieces = [str(operands[0])]
    for operator, operand in zip(operators, operands[1:]):
        pieces.extend((operator, str(operand)))
    return eval(" ".join(pieces), {"__builtins__": {}}, {})


def _build_cases(task_id):
    if task_id == "P015":
        values = list(range(65)) + [100, 255]
        return [_case((number,), " ".join(map(str, range(number + 1)))) for number in values]

    if task_id == "P019":
        words = "zero one two three four five six seven eight nine".split()
        rank = {word: index for index, word in enumerate(words)}
        texts = ["", "  ", *words, " ".join(words), " ".join(reversed(words)),
                 "three one five", "nine nine zero", "one  two\tthree\nfour"]
        texts.extend(" ".join(pair) for pair in itertools.product(words, repeat=2))
        generator = random.Random(19019)
        for _ in range(70):
            texts.append(" ".join(generator.choice(words) for _ in range(generator.randrange(31))))
        return [
            _case((text,), " ".join(sorted(text.split(), key=rank.__getitem__)))
            for text in texts
        ]

    if task_id == "P028":
        lists = [[], [""], ["a"], ["a", "b", "c"], ["", "a", "", "b", ""],
                 ["hello", " ", "world"], ["α", "β", "🙂"], ["ab"] * 40]
        generator = random.Random(28028)
        alphabet = "ab XYZ09,.-_"
        for _ in range(70):
            lists.append([
                "".join(generator.choice(alphabet) for _ in range(generator.randrange(12)))
                for _ in range(generator.randrange(15))
            ])
        return [_case((values,), "".join(values)) for values in lists]

    if task_id == "P035":
        lists = [[1], [1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
                 [-9, -2, -7], [0, 0, 0], [1.5, -2.0, 1.25],
                 [3, 3.5, -2, 2.75], ["pear", "apple", "plum"]]
        generator = random.Random(35035)
        for _ in range(80):
            lists.append([generator.randrange(-1000, 1001) for _ in range(generator.randrange(1, 25))])
        return [_case((values,), max(values)) for values in lists]

    if task_id == "P043":
        lists = [list(values) for length in range(5)
                 for values in itertools.product((-2, -1, 0, 1, 2), repeat=length)]
        lists.extend([[10**12, -(10**12)], [0], [0, 0], [0, 0, 1],
                      [7, -6, 8], [-4, 2, 4, -2]])
        return [
            _case((values,), any(values[i] + values[j] == 0
                                 for i in range(len(values)) for j in range(i + 1, len(values))))
            for values in lists
        ]

    if task_id == "P047":
        lists = [[3], [3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20],
                 [1, 2], [2, 1, 2], [-3.5, 2.0, 4.5, -1.0],
                 [0, 0, 0, 0], [10**12, -(10**12)]]
        generator = random.Random(47047)
        for _ in range(90):
            lists.append([generator.randrange(-100, 101) for _ in range(generator.randrange(1, 16))])
        return [_case((values,), _median(values)) for values in lists]

    if task_id == "P053":
        pairs = list(itertools.product(range(-8, 9), repeat=2))
        pairs.extend([(0, 0), (10**30, -(10**30)), (10**30, 10**30)])
        return [_case((left, right), left + right) for left, right in pairs]

    if task_id == "P055":
        values = list(range(51)) + [75, 100]
        return [_case((number,), _fib(number)) for number in values]

    if task_id == "P064":
        words = ["", "abcde", "ACEDY", "hello", "world", "amazing", "YET",
                 "system", "analysis", "y", "Y", "yyyy", "rhythm", "happy",
                 "flyY", "AEIOU", "bcdfg", "aYyAe", "two words"]
        generator = random.Random(64064)
        alphabet = "aeiouyYbcdAEIOU"
        for _ in range(140):
            words.append("".join(generator.choice(alphabet) for _ in range(generator.randrange(21))))
        return [
            _case((word,), sum(character.lower() in "aeiou" for character in word)
                  + bool(word and word[-1].lower() == "y"))
            for word in words
        ]

    if task_id == "P075":
        return [_case((number,), _three_prime_factors(number)) for number in range(-100, 100)]

    if task_id == "P077":
        values = set(range(-300, 301))
        for root in list(range(101)) + [1000, 10000]:
            cube = root ** 3
            values.update((cube, -cube, cube - 1, cube + 1, -cube - 1, -cube + 1))
        return [_case((number,), _is_cube(number)) for number in sorted(values)]

    if task_id == "P095":
        dictionaries = [{}, {"a": "apple", "b": "banana"},
                        {"a": "apple", "A": "banana", "B": "banana"},
                        {"a": "apple", 8: "banana"},
                        {"Name": "John", "Age": "36", "City": "Houston"},
                        {"STATE": "NC", "ZIP": "12345"}, {"a": 1}, {"A": 1},
                        {"abc": 1, "a1": 2}, {"ABC": 1, "A1": 2},
                        {"123": 1}, {"_": 1}, {"": 1}, {"a": 1, "1": 2},
                        {1: "a", 2: "b"}, {"é": 1}, {"É": 1}, {"é": 1, "É": 2},
                        {"aB": 1}, {"Ab": 1}, {"a": 1, None: 2}]
        return [
            _case((dictionary,), bool(dictionary) and (
                all(isinstance(key, str) and key.islower() for key in dictionary)
                or all(isinstance(key, str) and key.isupper() for key in dictionary)))
            for dictionary in dictionaries
        ]

    if task_id == "P107":
        cases = []
        for number in range(1, 1001):
            palindromes = [value for value in range(1, number + 1)
                           if str(value) == str(value)[::-1]]
            expected = (sum(value % 2 == 0 for value in palindromes),
                        sum(value % 2 == 1 for value in palindromes))
            cases.append(_case((number,), expected))
        return cases

    if task_id == "P111":
        texts = ["", "a b c", "a b b a", "a b c a b", "b b b b a", "z",
                 "a a a b b c", "  a   b b  ", "a\tb\nb", "q q q q"]
        generator = random.Random(111111)
        for _ in range(100):
            texts.append(" ".join(generator.choice("abcde") for _ in range(generator.randrange(41))))
        cases = []
        for text in texts:
            counts = {letter: text.split().count(letter) for letter in set(text.split())}
            maximum = max(counts.values(), default=0)
            expected = {letter: count for letter, count in counts.items() if count == maximum}
            cases.append(_case((text,), expected))
        return cases

    if task_id == "P116":
        def prose(values):
            return sorted(values, key=lambda value: (bin(value).count("1"), value))

        cases = [
            _case(([1, 5, 2, 3, 4],), [1, 2, 3, 4, 5], prose([1, 5, 2, 3, 4])),
            _case(([-2, -3, -4, -5, -6],), [-6, -5, -4, -3, -2], prose([-2, -3, -4, -5, -6])),
            _case(([1, 0, 2, 3, 4],), [0, 1, 2, 3, 4], prose([1, 0, 2, 3, 4])),
        ]
        arrays = [[], [0], [1], [7], [0, 0, 1, 1], list(range(32)),
                  [8, 7, 6, 5, 4, 3, 2, 1, 0], [15, 3, 5, 9, 10, 12]]
        generator = random.Random(116116)
        for _ in range(100):
            arrays.append([generator.randrange(0, 1000) for _ in range(generator.randrange(31))])
        cases.extend(_case((values,), prose(values)) for values in arrays)
        return cases

    if task_id == "P121":
        lists = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [], [1],
                 [-3, 4, -5], [0, 2, 0], [2, 3, 4, 5]]
        generator = random.Random(121121)
        for _ in range(100):
            lists.append([generator.randrange(-100, 101) for _ in range(generator.randrange(20))])
        return [_case((values,), sum(value for index, value in enumerate(values)
                                     if index % 2 == 0 and value % 2 != 0)) for values in lists]

    if task_id == "P125":
        texts = ["Hello world!", "Hello,world!", "abcdef", "", "a", "b",
                 "aBcDeF", "a,b,,c", "one  two\tthree\nfour", "a,b c,d",
                 "ABCDEF", "bdfhj", "acegik", "hello-world", "!?,", ",",
                 " leading and trailing "]
        generator = random.Random(125125)
        alphabet = "abcdefXYZ019!?"
        for _ in range(80):
            texts.append("".join(generator.choice(alphabet) for _ in range(generator.randrange(30))))
        return [_case((text,), _split_expected(text)) for text in texts]

    if task_id == "P131":
        values = list(range(1001)) + [1234567890, 111111111111, 222222222222,
                                     908070, 1000000001, 975318642]
        return [_case((number,), _digit_product(number)) for number in values]

    if task_id == "P132":
        strings = ["", "[", "]", "[]", "[][]", "[[]", "[[[]", "[]]]]]]][[[[[]",
                   "[[]]", "[[][]]", "[[]][[", "[[[]]]", "[[[][]]]", "[[[]]]]",
                   "[[[]]][]", "[[[]]][[", "[[[[]]]]", "[[[[[]]]]]", "[]][[",
                   "][", "]]][[[", "[[[", "]]]", "[][][]", "[[[[]]"]
        # Add exhaustive strings that cannot possibly contain two opens and two closes.
        for length in range(9):
            for characters in itertools.product("[]", repeat=length):
                string = "".join(characters)
                if string.count("[") < 2 or string.count("]") < 2:
                    strings.append(string)
        return [
            _case((string,), _nested_expected(string), _nested_span_expected(string))
            for string in dict.fromkeys(strings)
        ]

    if task_id == "P160":
        expressions = [
            (["+", "*", "-"], [2, 3, 4, 5]),
            (["-"], [7, 9]), (["+"], [0, 0]), (["*"], [0, 123]),
            (["-"], [0, 1]), (["+", "+", "+"], [1, 2, 3, 4]),
            (["*", "*"], [2, 3, 4]), (["+", "*"], [2, 3, 4]),
            (["*", "+"], [2, 3, 4]), (["-", "+"], [2, 3, 4]),
            (["+", "-"], [2, 3, 4]), (["-", "-"], [20, 5, 3]),
            (["**", "**"], [2, 3, 2]), (["**", "*"], [2, 3, 2]),
            (["*", "**"], [2, 3, 2]), (["+", "**"], [2, 3, 2]),
            (["**", "+"], [2, 3, 2]), (["**"], [0, 0]),
            (["//", "//"], [100, 7, 3]), (["+", "//"], [5, 7, 2]),
            (["//", "+"], [5, 7, 2]), (["-"], [1, 2]),
            (["-", "//"], [1, 2, 3]), (["//", "-"], [1, 2, 3]),
            (["*", "//"], [7, 3, 2]), (["//", "*"], [7, 3, 2]),
            (["**", "//"], [2, 5, 3]), (["//", "**"], [9, 2, 2]),
            (["+", "-", "*", "//"], [20, 3, 8, 2, 5]),
        ]
        generator = random.Random(160160)
        for _ in range(60):
            operators = [generator.choice(["+", "-", "*", "//"])
                         for _ in range(generator.randrange(1, 6))]
            operands = [generator.randrange(1, 21) for _ in range(len(operators) + 1)]
            expressions.append((operators, operands))
        return [_case((operators, operands), _algebra_expected(operators, operands))
                for operators, operands in expressions]

    raise KeyError(task_id)


def _snapshot(value):
    if value is None:
        return ["none"]
    if isinstance(value, bool):
        return ["bool", value]
    if isinstance(value, int):
        return ["int", str(value)]
    if isinstance(value, float):
        if not math.isfinite(value):
            return ["nonfinite"]
        if value.is_integer():
            return ["int", str(int(value))]
        return ["float", value.hex()]
    if isinstance(value, str):
        return ["str", value]
    if isinstance(value, list):
        return ["list", [_snapshot(item) for item in value]]
    if isinstance(value, tuple):
        return ["tuple", [_snapshot(item) for item in value]]
    if isinstance(value, dict):
        items = [[_snapshot(key), _snapshot(item)] for key, item in value.items()]
        items.sort(key=lambda pair: json.dumps(pair[0], sort_keys=True, ensure_ascii=False))
        return ["dict", items]
    return ["unsupported", type(value).__module__, type(value).__qualname__]


_RUNNER = r'''
import json
import math
import os
import signal
import sys

payload = json.load(sys.stdin)
result_file = os.fdopen(os.dup(1), "w", encoding="ascii")
null_fd = os.open(os.devnull, os.O_WRONLY)
os.dup2(null_fd, 1)
os.dup2(null_fd, 2)
os.close(null_fd)

def snapshot(value):
    if value is None:
        return ["none"]
    if isinstance(value, bool):
        return ["bool", value]
    if isinstance(value, int):
        return ["int", str(value)]
    if isinstance(value, float):
        if not math.isfinite(value):
            return ["nonfinite"]
        if value.is_integer():
            return ["int", str(int(value))]
        return ["float", value.hex()]
    if isinstance(value, str):
        return ["str", value]
    if isinstance(value, list):
        return ["list", [snapshot(item) for item in value]]
    if isinstance(value, tuple):
        return ["tuple", [snapshot(item) for item in value]]
    if isinstance(value, dict):
        items = [[snapshot(key), snapshot(item)] for key, item in value.items()]
        items.sort(key=lambda pair: json.dumps(pair[0], sort_keys=True, ensure_ascii=False))
        return ["dict", items]
    return ["unsupported", type(value).__module__, type(value).__qualname__]

def restore(value):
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
        return [restore(item) for item in value[1]]
    if kind == "tuple":
        return tuple(restore(item) for item in value[1])
    if kind == "dict":
        return {restore(key): restore(item) for key, item in value[1]}
    raise TypeError()

def expired(signum, frame):
    raise TimeoutError()

try:
    namespace = {"__name__": "__submission__"}
    exec(compile(payload["code"], "<submission>", "exec"), namespace)
    function = namespace.get(payload["function"])
    if not callable(function):
        raise TypeError()
    signal.signal(signal.SIGALRM, expired)
    for encoded_arguments, alternatives in payload["cases"]:
        arguments = restore(encoded_arguments)
        signal.setitimer(signal.ITIMER_REAL, 2.0)
        try:
            actual = snapshot(function(*arguments))
            if not any(actual == expected for expected in alternatives):
                raise AssertionError()
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0.0)
    answer = "PASS"
except BaseException:
    answer = "FAIL"
result_file.write(answer)
result_file.flush()
'''


def verify(task_id: str, code: str) -> str:
    """Return PASS only when the submitted function passes the task's tests."""
    process = None
    try:
        if task_id not in _FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        cases = [
            (_snapshot(list(arguments)), [_snapshot(expected) for expected in alternatives])
            for arguments, alternatives in _build_cases(task_id)
        ]
        payload = json.dumps({
            "code": code,
            "function": _FUNCTIONS[task_id],
            "cases": cases,
        }, ensure_ascii=False)
        environment = {
            "PATH": os.environ.get("PATH", ""),
            "PYTHONHASHSEED": "0",
            "PYTHONDONTWRITEBYTECODE": "1",
            "LC_ALL": "C",
        }
        with tempfile.TemporaryFile() as output:
            process = subprocess.Popen(
                [sys.executable, "-I", "-c", _RUNNER],
                stdin=subprocess.PIPE,
                stdout=output,
                stderr=subprocess.STDOUT,
                env=environment,
                start_new_session=True,
            )
            try:
                process.communicate(payload.encode("utf-8"), timeout=25)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    process.kill()
                process.communicate()
                return "FAIL"
            if process.returncode != 0:
                return "FAIL"
            output.seek(0)
            answer = output.read(32)
            return "PASS" if answer == b"PASS" else "FAIL"
    except BaseException:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                pass
        return "FAIL"
