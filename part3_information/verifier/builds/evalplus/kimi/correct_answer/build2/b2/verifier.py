"""Subprocess-based verifier for the function-level tasks in this directory."""

import json
import os
import pickle
import random
import signal
import subprocess
import sys
import tempfile


_TASK_IDS = {
    "P015", "P019", "P028", "P035", "P043", "P047", "P053",
    "P055", "P064", "P075", "P077", "P095", "P107", "P111",
    "P116", "P121", "P125", "P131", "P132", "P160",
}
_TIMEOUT_SECONDS = 10


def _median(values):
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def _fibonacci(n):
    previous, current = 0, 1
    for _ in range(n):
        previous, current = current, previous + current
    return previous


def _is_multiply_prime(value):
    factors = 0
    divisor = 2
    remaining = value
    while divisor * divisor <= remaining:
        while remaining % divisor == 0:
            factors += 1
            remaining //= divisor
        divisor += 1
    if remaining > 1:
        factors += 1
    return value >= 2 and factors == 3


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


def _check_dict_case(value):
    if not value:
        return False
    return (
        all(isinstance(key, str) and key.islower() for key in value)
        or all(isinstance(key, str) and key.isupper() for key in value)
    )


def _histogram(text):
    counts = {}
    for letter in text.split():
        counts[letter] = counts.get(letter, 0) + 1
    if not counts:
        return {}
    largest = max(counts.values())
    return {letter: count for letter, count in counts.items() if count == largest}


def _split_words(text):
    if any(character in " \n\r\t" for character in text):
        return text.split()
    if "," in text:
        return text.split(",")
    return sum(
        1 for character in text
        if "a" <= character <= "z" and (ord(character) - ord("a")) % 2 == 1
    )


def _is_nested(brackets):
    for start in range(len(brackets)):
        if brackets[start] == "]":
            continue
        depth = 0
        maximum_depth = 0
        for position in range(start, len(brackets)):
            depth += 1 if brackets[position] == "[" else -1
            maximum_depth = max(maximum_depth, depth)
            if depth == 0:
                if maximum_depth >= 2:
                    return True
                break
    return False


def _algebra(operators, operands):
    pieces = [str(operands[0])]
    for operator, operand in zip(operators, operands[1:]):
        pieces.extend((operator, str(operand)))
    return eval(" ".join(pieces), {"__builtins__": {}}, {})


def _build_cases(task_id):
    rng = random.Random(20261211)

    if task_id == "P015":
        values = [0, 1, 2, 5, 6, 10, 25, 100, 1000]
        return [((n,), " ".join(map(str, range(n + 1)))) for n in values]

    if task_id == "P019":
        words = "zero one two three four five six seven eight nine".split()
        order = {word: index for index, word in enumerate(words)}
        texts = [
            "", "three one five", "nine eight seven six five four three two one zero",
            "zero nine", "one one zero", "zero  nine    four", "five",
            "two zero two zero", "eight seven eight seven",
        ]
        texts.extend(words)
        for _ in range(40):
            texts.append(" ".join(rng.choice(words) for _ in range(rng.randrange(31))))
        return [
            ((text,), " ".join(sorted(text.split(), key=order.__getitem__)))
            for text in texts
        ]

    if task_id == "P028":
        inputs = [
            [], ["a"], ["a", "b", "c"], ["", "a", "", "bc", ""],
            ["hello", " ", "world", "!"], ["α", "β", "🙂"], ["xyz"] * 500,
        ]
        for _ in range(20):
            inputs.append([
                rng.choice(["", "a", "bc", "123", " ", "é"])
                for _ in range(rng.randrange(30))
            ])
        return [((strings,), "".join(strings)) for strings in inputs]

    if task_id == "P035":
        inputs = [
            [1], [-7], [1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
            [0, 0, 0], [-100, -20, -3, -50], [1.5, 1.25, 9.75, -2.0],
            [3, 2.5, 3.5, -10], list(range(1000)), list(range(999, -1, -1)),
        ]
        for _ in range(50):
            inputs.append([rng.randrange(-10000, 10001) for _ in range(rng.randrange(1, 60))])
        return [((values,), max(values)) for values in inputs]

    if task_id == "P043":
        def expected(values):
            return any(
                values[left] + values[right] == 0
                for left in range(len(values))
                for right in range(left + 1, len(values))
            )

        inputs = [
            [], [0], [0, 0], [0, 0, 1], [1, -1], [1, 1], [1, 3, 5, 0],
            [1, 3, -2, 1], [2, 4, -5, 3, 5, 7], [-1, -1, 1],
            [10, -10, 0], [5, 6, 7], [0, 1, 2, 0],
        ]
        for _ in range(100):
            inputs.append([rng.randrange(-10, 11) for _ in range(rng.randrange(35))])
        return [((values,), expected(values)) for values in inputs]

    if task_id == "P047":
        inputs = [
            [1], [3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1, 2],
            [2, 1, 2, 1], [-5, -1, -9], [0.5, 2.5, -10.0, 8],
            [1.5, 2.5], [7, 7, 7, 7], list(range(100, 0, -1)),
        ]
        for _ in range(50):
            inputs.append([rng.randrange(-1000, 1001) for _ in range(rng.randrange(1, 50))])
        return [((values,), _median(values)) for values in inputs]

    if task_id == "P053":
        pairs = [(2, 3), (5, 7), (0, 0), (-1, 1), (-10, -20), (10**100, -(10**100))]
        pairs.extend((rng.randrange(-10**30, 10**30), rng.randrange(-10**30, 10**30)) for _ in range(50))
        return [((x, y), x + y) for x, y in pairs]

    if task_id == "P055":
        values = list(range(36)) + [50, 75, 100, 250]
        return [((n,), _fibonacci(n)) for n in values]

    if task_id == "P064":
        words = [
            "", "abcde", "ACEDY", "hello", "world", "amazing", "YET", "system",
            "analysis", "y", "Y", "yellow", "rhythm", "happy", "sky", "SYzy",
            "aeiou", "AEIOU", "bcdfg", "yay", "eY", "eyy", "YyYy",
        ]
        def expected(word):
            return sum(
                character.lower() in "aeiou"
                or (index == len(word) - 1 and character.lower() == "y")
                for index, character in enumerate(word)
            )
        return [((word,), expected(word)) for word in words]

    if task_id == "P075":
        return [((value,), _is_multiply_prime(value)) for value in range(-20, 100)]

    if task_id == "P077":
        values = list(range(-300, 301)) + [180, 10**30, -(10**30)]
        for root in [10, 20, 100, 1000, 10000, 1000000]:
            cube = root ** 3
            values.extend([cube, -cube, cube - 1, cube + 1, -cube - 1, -cube + 1])
        return [((value,), _is_cube(value)) for value in values]

    if task_id == "P095":
        inputs = [
            {}, {"a": "apple", "b": "banana"},
            {"a": "apple", "A": "banana", "B": "banana"},
            {"a": "apple", 8: "banana"}, {"Name": "John", "Age": "36"},
            {"STATE": "NC", "ZIP": "12345"}, {"A": 1}, {"a": 1},
            {"ABC": 1, "D": 2}, {"abc": 1, "d": 2}, {"Ab": 1},
            {1: "x"}, {None: "x"}, {"a": 1, None: 2}, {"1": 1},
            {"a": 1, "1": 2}, {"A": 1, "1": 2}, {"": 1},
            {"é": 1, "ß": 2}, {"É": 1, "Ä": 2}, {"é": 1, "É": 2},
        ]
        keys = ["a", "b", "A", "B", "abc", "XYZ", "Name", "1", "", "é", "É", 1, None]
        for _ in range(80):
            chosen = rng.sample(keys, rng.randrange(9))
            inputs.append({key: index for index, key in enumerate(chosen)})
        return [((value,), _check_dict_case(value)) for value in inputs]

    if task_id == "P107":
        def expected(n):
            palindromes = [value for value in range(1, n + 1) if str(value) == str(value)[::-1]]
            return (sum(value % 2 == 0 for value in palindromes), sum(value % 2 == 1 for value in palindromes))
        return [((n,), expected(n)) for n in range(1, 1001)]

    if task_id == "P111":
        texts = [
            "", " ", "a b c", "a b b a", "a b c a b", "b b b b a",
            "z", "a a a", "a b a b c", "c c a a b b", "a  b\tc  a",
            "q q q w w e", "a b c d e f",
        ]
        for _ in range(80):
            texts.append(" ".join(rng.choice("abcdef") for _ in range(rng.randrange(41))))
        return [((text,), _histogram(text)) for text in texts]

    if task_id == "P116":
        def expected(values):
            return sorted(values, key=lambda value: (bin(value).count("1"), value))

        inputs = [
            [], [0], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4], [-2, -3, -4, -5, -6],
            [7, 8, 15, 16], [3, 3, 5, 6, 9, 10, 12], [0, 0, 1, 1],
            [-1, 0, 1, -2, 2], [31, 15, 7, 3, 1],
        ]
        for _ in range(60):
            inputs.append([rng.randrange(-100, 1001) for _ in range(rng.randrange(40))])
        return [((values,), expected(values)) for values in inputs]

    if task_id == "P121":
        def expected(values):
            return sum(value for index, value in enumerate(values) if index % 2 == 0 and value % 2 != 0)

        inputs = [
            [5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [1],
            [2], [-1, 4, -3, 8], [0, 1, 0, 1], [2, 3, 4, 5],
            [-5, -4, -6, -7, -9], [11] * 20,
        ]
        for _ in range(100):
            inputs.append([rng.randrange(-50, 51) for _ in range(rng.randrange(1, 45))])
        return [((values,), expected(values)) for values in inputs]

    if task_id == "P125":
        texts = [
            "Hello world!", "Hello,world!", "abcdef", "", "a", "b", "bdf",
            "AbCdEf", "ABCDEF", "hello world", "hello,world,again", "a,b,c,",
            "a,b c", "Hello world,again", "one\ttwo three", "one\ntwo",
            "  spaced   words  ", "no_spaces_here", "xyz", "!", "a!b?c",
            "comma,,double", "comma, space", "ZzYyXxWw",
        ]
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ!?"
        for _ in range(60):
            texts.append("".join(rng.choice(alphabet) for _ in range(rng.randrange(50))))
        return [((text,), _split_words(text)) for text in texts]

    if task_id == "P131":
        def expected(n):
            odd_digits = [int(character) for character in str(n) if int(character) % 2]
            product = 1
            for digit in odd_digits:
                product *= digit
            return product if odd_digits else 0

        values = list(range(1, 1001)) + [
            1024, 2048, 24680, 13579, 999999, 1000000, 1010101,
            int("9" * 100), int("2" * 100), int("13579" * 20),
        ]
        return [((value,), expected(value)) for value in values]

    if task_id == "P132":
        strings = [
            "[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[",
            "", "[", "]", "[[[[", "]]]]", "[[]", "[]]", "][[]]",
            "[" * 80, "]" * 80, "[" * 40 + "]" * 40,
            ("[]" * 40), ("[[]]" * 20), "[][]][[[[]",
        ]
        for length in range(13):
            for bits in range(1 << length):
                strings.append("".join("[" if bits & (1 << index) else "]" for index in range(length)))
        for _ in range(30):
            strings.append("".join(rng.choice("[]") for _ in range(rng.randrange(20, 81))))
        return [((brackets,), _is_nested(brackets)) for brackets in strings]

    if task_id == "P160":
        expressions = [
            (["+", "*", "-"], [2, 3, 4, 5]),
            (["+", "*"], [2, 3, 4]), (["*", "+"], [2, 3, 4]),
            (["-", "*"], [2, 3, 4]), (["*", "-"], [2, 3, 4]),
            (["+", "//"], [20, 3, 2]), (["//", "+"], [20, 3, 2]),
            (["-", "//"], [2, 10, 3]), (["//", "-"], [20, 3, 5]),
            (["**", "*"], [2, 3, 2]), (["*", "**"], [2, 3, 2]),
            (["**", "**"], [2, 3, 2]), (["**", "+"], [2, 3, 2]),
            (["+", "**"], [2, 3, 2]), (["//"], [20, 3]),
            (["*"], [0, 123]), (["-"], [0, 9]), (["+"], [0, 0]),
            (["**"], [0, 0]), (["**"], [5, 0]),
            (["+", "-", "*", "//"], [100, 20, 3, 4, 5]),
        ]
        for _ in range(100):
            size = rng.randrange(2, 8)
            operators = [rng.choice(["+", "-", "*", "//", "**"]) for _ in range(size - 1)]
            if operators.count("**") > 1:
                operators = [operator if operator != "**" else rng.choice(["+", "-", "*", "//"]) for operator in operators]
                operators[rng.randrange(size - 1)] = "**"
            operands = [rng.randrange(21) for _ in range(size)]
            for index, operator in enumerate(operators):
                if operator == "**":
                    operands[index] = rng.randrange(6)
                    operands[index + 1] = rng.randrange(4)
            try:
                result = _algebra(operators, operands)
            except (ZeroDivisionError, OverflowError):
                continue
            if isinstance(result, int) and result.bit_length() <= 512:
                expressions.append((operators, operands))
        cases = []
        for operators, operands in expressions:
            cases.append(((operators, operands), _algebra(operators, operands)))
        return cases

    raise ValueError("unknown task")


_CHILD_SOURCE = r'''
import json
import os
import pickle
import resource
import sys


def set_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (7, 7))
    resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024, 1024 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 * 1024, 16 * 1024 * 1024))


def save(result):
    with open(sys.argv[1], "w", encoding="utf-8") as result_file:
        json.dump(result, result_file)


def brief(value):
    try:
        text = repr(value)
    except BaseException:
        text = "<unrepresentable>"
    return text[:300]


set_limits()
try:
    task_id, source, cases = pickle.load(sys.stdin.buffer)
    namespace = {"__name__": "__main__"}
    exec(compile(source, "<submission>", "exec"), namespace)
    function_name = {
        "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
        "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
        "P053": "add", "P055": "fib", "P064": "vowels_count",
        "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
        "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
        "P121": "solution", "P125": "split_words", "P131": "digits",
        "P132": "is_nested", "P160": "do_algebra",
    }[task_id]
    function = namespace.get(function_name)
    if not callable(function):
        save({"ok": False, "reason": "missing function"})
    else:
        for index, (arguments, expected) in enumerate(cases):
            try:
                actual = function(*arguments)
                if type(actual) is not type(expected) or actual != expected:
                    save({"ok": False, "reason": "case %d: expected %s, got %s" % (index, brief(expected), brief(actual))})
                    break
            except BaseException as error:
                save({"ok": False, "reason": "case %d: %s: %s" % (index, type(error).__name__, brief(error))})
                break
        else:
            save({"ok": True})
except BaseException as error:
    try:
        save({"ok": False, "reason": "%s: %s" % (type(error).__name__, brief(error))})
    except BaseException:
        pass
'''


def verify(task_id: str, code: str) -> str:
    """Return PASS only when the submission passes every test for task_id."""
    try:
        if task_id not in _TASK_IDS or not isinstance(code, str):
            return "FAIL"
        cases = _build_cases(task_id)
        payload = pickle.dumps((task_id, code, cases), protocol=pickle.HIGHEST_PROTOCOL)
        with tempfile.TemporaryDirectory(prefix="function-verifier-") as directory:
            result_path = os.path.join(directory, "result.json")
            environment = os.environ.copy()
            environment.update({
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONHASHSEED": "0",
                "OMP_NUM_THREADS": "1",
                "OPENBLAS_NUM_THREADS": "1",
            })
            process = subprocess.Popen(
                [sys.executable, "-I", "-c", _CHILD_SOURCE, result_path],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                cwd=directory,
                env=environment,
                start_new_session=True,
            )
            try:
                process.communicate(payload, timeout=_TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except BaseException:
                    pass
                try:
                    process.communicate(timeout=2)
                except BaseException:
                    pass
                return "FAIL"
            if process.returncode != 0:
                return "FAIL"
            with open(result_path, "r", encoding="utf-8") as result_file:
                result = json.load(result_file)
            return "PASS" if isinstance(result, dict) and result.get("ok") is True else "FAIL"
    except BaseException:
        return "FAIL"
