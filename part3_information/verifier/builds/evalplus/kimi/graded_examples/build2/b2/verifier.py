import ast
import json
import os
import random
import signal
import subprocess
import sys


_CALL_TIMEOUT = 4.0
_PROCESS_TIMEOUT = 12.0
_PROTOCOL = "VERIFIER_RESULT_7F3A:"


_CHILD_RUNNER = r'''
import ast
import contextlib
import json
import math
import os
import signal
import sys


class CallTimeout(BaseException):
    pass


def alarm_handler(signum, frame):
    raise CallTimeout()


def pack(value):
    if value is None:
        return ["none"]
    if type(value) is bool:
        return ["bool", value]
    if type(value) is int:
        return ["int", value]
    if type(value) is float:
        return ["float", repr(value)]
    if type(value) is str:
        return ["str", value]
    if type(value) is list:
        return ["list", [pack(item) for item in value]]
    if type(value) is tuple:
        return ["tuple", [pack(item) for item in value]]
    if type(value) is dict:
        return ["dict", [[pack(key), pack(item)] for key, item in value.items()]]
    return ["object", type(value).__name__, repr(value)]


payload = json.loads(sys.stdin.read())
outcomes = []
load_error = None
signal.signal(signal.SIGALRM, alarm_handler)
sink = open(os.devnull, "w")
with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
    try:
        namespace = {"__name__": "__submission__"}
        signal.setitimer(signal.ITIMER_REAL, 4.0)
        exec(compile(payload["source"], "<submission>", "exec"), namespace)
        signal.setitimer(signal.ITIMER_REAL, 0.0)
        function = namespace.get(payload["function"])
        if not callable(function):
            raise KeyError(payload["function"])
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0.0)
        load_error = type(error).__name__ + ": " + str(error)
    if load_error is None:
        for arguments_text in payload["cases"]:
            try:
                arguments = ast.literal_eval(arguments_text)
                signal.setitimer(signal.ITIMER_REAL, 4.0)
                result = function(*arguments)
                signal.setitimer(signal.ITIMER_REAL, 0.0)
                outcomes.append(pack(result))
            except CallTimeout:
                signal.setitimer(signal.ITIMER_REAL, 0.0)
                outcomes.append(["timeout"])
                break
            except BaseException as error:
                signal.setitimer(signal.ITIMER_REAL, 0.0)
                outcomes.append(["error", type(error).__name__, str(error)])
                break
response = {"load_error": load_error, "outcomes": outcomes}
print("VERIFIER_RESULT_7F3A:" + json.dumps(response))
'''


def _pack(value):
    if value is None:
        return ["none"]
    if type(value) is bool:
        return ["bool", value]
    if type(value) is int:
        return ["int", value]
    if type(value) is float:
        return ["float", repr(value)]
    if type(value) is str:
        return ["str", value]
    if type(value) is list:
        return ["list", [_pack(item) for item in value]]
    if type(value) is tuple:
        return ["tuple", [_pack(item) for item in value]]
    if type(value) is dict:
        return ["dict", [[_pack(key), _pack(item)] for key, item in value.items()]]
    return ["object", type(value).__name__, repr(value)]


def _fib(n):
    previous, current = 0, 1
    for _ in range(n):
        previous, current = current, previous + current
    return previous


def _is_cube(value):
    magnitude = abs(value)
    low, high = 0, 1
    while high ** 3 < magnitude:
        high *= 2
    while low <= high:
        middle = (low + high) // 2
        cube = middle ** 3
        if cube == magnitude:
            return True
        if cube < magnitude:
            low = middle + 1
        else:
            high = middle - 1
    return False


def _is_multiply_prime(value):
    if value < 2:
        return False
    remaining = value
    factor_count = 0
    divisor = 2
    while divisor * divisor <= remaining:
        while remaining % divisor == 0:
            factor_count += 1
            remaining //= divisor
        divisor += 1
    if remaining > 1:
        factor_count += 1
    return factor_count == 3


def _has_nested_balanced_run(text):
    depth = 0
    nested = False
    for character in text:
        if character == "[":
            depth += 1
            if depth >= 2:
                nested = True
        else:
            if depth == 0:
                nested = False
            else:
                depth -= 1
                if depth == 0:
                    if nested:
                        return True
                    nested = False
    return False


def _algebra_value(operators, operands):
    expression = str(operands[0])
    for operator, operand in zip(operators, operands[1:]):
        expression += operator + str(operand)
    tree = ast.parse(expression, mode="eval").body

    def evaluate(node):
        if isinstance(node, ast.Constant):
            return node.value
        left = evaluate(node.left)
        right = evaluate(node.right)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.FloorDiv):
            return left // right
        if isinstance(node.op, ast.Pow):
            return left ** right
        raise ValueError("unsupported operator")

    return evaluate(tree)


def _build_cases(task_id):
    if task_id == "P015":
        values = list(range(31)) + [50, 100]
        return "string_sequence", [((n,), " ".join(map(str, range(n + 1)))) for n in values]

    if task_id == "P019":
        words = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
        inputs = ["", "three one five", "two two three three four five six", "nine eight seven six five four three two one zero"]
        rng = random.Random(19019)
        for _ in range(60):
            inputs.append(" ".join(rng.choices(words, k=rng.randrange(1, 45))))
        expected = lambda text: " ".join(sorted(text.split(), key=words.index))
        return "sort_numbers", [((text,), expected(text)) for text in inputs]

    if task_id == "P028":
        inputs = [[], ["a", "b", "c"], [""], ["", "x", "", "yz"], ["hello world"], ["α", "β", "🙂"]]
        rng = random.Random(28028)
        alphabet = ["a", "b", "", "xyz", " ", "\n", "é"]
        for _ in range(50):
            inputs.append([rng.choice(alphabet) for _ in range(rng.randrange(20))])
        return "concatenate", [((strings,), "".join(strings)) for strings in inputs]

    if task_id == "P035":
        performance = [1, 3, 3, 5, 6, 6, 6, 8, 8, 9, 9, 9, 9, 10, 10, 10, 12, 12, 13, 13, 13, 13, 13, 14, 14, 15, 15, 15, 17, 17, 18, 19, 20]
        inputs = [performance, [1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10], [-1, -2, -3, -4, -5], [7], [2, 2, 2], [10 ** 100, 10 ** 99, -10 ** 100]]
        rng = random.Random(35035)
        for _ in range(50):
            inputs.append([rng.randrange(-10 ** 12, 10 ** 12) for _ in range(rng.randrange(1, 60))])
        return "max_element", [((values,), max(values)) for values in inputs]

    if task_id == "P043":
        inputs = ["", [], [1], [0], [0, 0], [0, 0, 0], [1, -1], [1, 3, 5, 0], [1, 3, -2, 1], [2, 4, -5, 3, 5, 7], [-2, -2, 2], [5, 5, 0]]
        rng = random.Random(43043)
        for _ in range(100):
            inputs.append([rng.randrange(-30, 31) for _ in range(rng.randrange(35))])

        def reference(values):
            return any(values[left] + values[right] == 0 for left in range(len(values)) for right in range(left + 1, len(values)))

        return "pairs_sum_to_zero", [((values,), reference(values)) for values in inputs]

    if task_id == "P047":
        inputs = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1], [2, 1], [-5, -1, -9], [1.5, 2.5], [9.0, 1.0, 2.0], [4, 4, 4, 4]]
        rng = random.Random(47047)
        for _ in range(60):
            inputs.append([rng.randrange(-1000, 1001) for _ in range(rng.randrange(1, 30))])

        def reference(values):
            ordered = sorted(values)
            middle = len(ordered) // 2
            if len(ordered) % 2:
                return ordered[middle]
            return (ordered[middle - 1] + ordered[middle]) / 2

        return "median", [((values,), reference(values)) for values in inputs]

    if task_id == "P053":
        pairs = [(2, 3), (5, 7), (0, 1), (0, 0), (-4, 9), (-10, -20), (10 ** 100, -10 ** 100)]
        rng = random.Random(53053)
        pairs.extend((rng.randrange(-10 ** 30, 10 ** 30), rng.randrange(-10 ** 30, 10 ** 30)) for _ in range(100))
        return "add", [((x, y), x + y) for x, y in pairs]

    if task_id == "P055":
        values = [0, 1, 2, 8, 10, 63] + list(range(3, 81)) + [100, 200, 500]
        return "fib", [((n,), _fib(n)) for n in values]

    if task_id == "P064":
        inputs = ["", "abcde", "ACEDY", "why", "y", "Y", "yellow", "rhythm", "bcdfg", "aeiouy", "AEIOUY", "yya", "y!"]
        alphabet = ["a", "e", "i", "o", "u", "y", "Y", "b", "A"]
        for length in range(1, 4):
            for indices in range(len(alphabet) ** length):
                remaining = indices
                characters = []
                for _ in range(length):
                    characters.append(alphabet[remaining % len(alphabet)])
                    remaining //= len(alphabet)
                inputs.append("".join(characters))

        def reference(text):
            lowered = text.lower()
            return sum(character in "aeiou" for character in lowered) + int(lowered.endswith("y"))

        return "vowels_count", [((text,), reference(text)) for text in inputs]

    if task_id == "P075":
        return "is_multiply_prime", [((value,), _is_multiply_prime(value)) for value in range(-150, 100)]

    if task_id == "P077":
        values = [0, 1, -1, 2, -2, 8, -8, 9, 27, -27, 64, -64, 180, 987654321, 99999999999999999999999999]
        for root in range(-30, 31):
            cube = root ** 3
            values.extend([cube, cube - 1, cube + 1])
        for root in [10 ** 10, -(10 ** 10), 10 ** 50, -(10 ** 50), 12345678901234567890]:
            values.extend([root ** 3, root ** 3 - 1, root ** 3 + 1])
        return "iscube", [((value,), _is_cube(value)) for value in values]

    if task_id == "P095":
        inputs = [
            {}, {"a": "apple", "b": "banana"}, {"a": "apple", "A": "banana", "B": "banana"},
            {"a": "apple", 8: "banana"}, {"Name": "John", "Age": "36", "City": "Houston"},
            {"STATE": "NC", "ZIP": "12345"}, {"p": 1, "5": 2, "a": 3},
            {"p": 1, "A": 2, "B": 3}, {"123": 1}, {"": 1}, {"a1": 1, "b2": 2},
            {"A1": 1, "B2": 2}, {"a": 1, None: 2}, {(1, 2): 3}, {"ß": 1}, {"Ä": 1},
        ]

        def reference(dictionary):
            return bool(dictionary) and (all(isinstance(key, str) and key.islower() for key in dictionary) or all(isinstance(key, str) and key.isupper() for key in dictionary))

        return "check_dict_case", [((dictionary,), reference(dictionary)) for dictionary in inputs]

    if task_id == "P107":
        def reference(n):
            palindromes = [value for value in range(1, n + 1) if str(value) == str(value)[::-1]]
            return sum(value % 2 == 0 for value in palindromes), sum(value % 2 == 1 for value in palindromes)

        return "even_odd_palindrome", [((n,), reference(n)) for n in range(1, 1001)]

    if task_id == "P111":
        inputs = ["", "   ", "a b c", "a b b a", "a b c a b", "b b b b a", "z", "a  a   b b c"]
        rng = random.Random(111111)
        for _ in range(60):
            inputs.append(" ".join(rng.choices("abcde", k=rng.randrange(1, 80))))

        def reference(text):
            counts = {}
            for letter in text.split():
                counts[letter] = counts.get(letter, 0) + 1
            if not counts:
                return {}
            maximum = max(counts.values())
            return {key: value for key, value in counts.items() if value == maximum}

        return "histogram", [((text,), reference(text)) for text in inputs]

    if task_id == "P116":
        inputs = [[1, 5, 2, 3, 4], [-2, -3, -4, -5, -6], [1, 0, 2, 3, 4], [], [0], [7, 7, 3, 0, -1]]
        rng = random.Random(116116)
        for _ in range(80):
            inputs.append([rng.randrange(-100, 101) for _ in range(rng.randrange(35))])
        inputs.append([0, 2 ** 100 - 1, 2 ** 100, -(2 ** 100), 2 ** 99 + 1])
        return "sort_array", [((values,), sorted(values, key=lambda value: (bin(value).count("1"), value))) for values in inputs]

    if task_id == "P121":
        inputs = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [1], [-3, 2, -5, 7], [2, 4, 6], [0, 0, 0]]
        rng = random.Random(121121)
        for _ in range(100):
            inputs.append([rng.randrange(-1000, 1001) for _ in range(rng.randrange(1, 60))])
        return "solution", [((values,), sum(value for index, value in enumerate(values) if index % 2 == 0 and value % 2 != 0)) for values in inputs]

    if task_id == "P125":
        inputs = [
            "", "Hello world!", "Hello,world!", "abcdef", "Hello ,Helaabc123lo? rld  !",
            "  leading and trailing  ", "a,b,,c,", ",leading", "a,b c,d", "ABCDEF", "bdfhj",
            "acegik", "a1b2c3", "!", "one,two three,four", "x  y   z",
        ]
        rng = random.Random(125125)
        characters = "abcdfghijABCDZ019!?"
        for _ in range(50):
            inputs.append("".join(rng.choices(characters, k=rng.randrange(30))))

        def reference(text):
            if " " in text:
                return text.split()
            if "," in text:
                return text.split(",")
            return sum(character.islower() and (ord(character) - ord("a")) % 2 == 1 for character in text)

        return "split_words", [((text,), reference(text)) for text in inputs]

    if task_id == "P131":
        values = list(range(1, 501)) + [2468, 13579, 1010101, 2222220, 10 ** 100 + 13579, 987654321098765432109]

        def reference(n):
            product = 1
            found = False
            for character in str(n):
                digit = int(character)
                if digit % 2:
                    product *= digit
                    found = True
            return product if found else 0

        return "digits", [((n,), reference(n)) for n in values]

    if task_id == "P132":
        inputs = [
            "", "[", "]", "[]", "[][]", "[][][]", "[[", "[[[", "[[]", "[[[]", "]]]", "][",
            "[[]]", "[]]]]]]][[[[[]", "[[][]]", "[[]][[", "[[[]]]", "[][[]]", "[[[]]][]",
            "[[[][]]]", "[][][[]]", "[[[]]", "[[]]]", "][[]]", "[]][[]",
        ]
        return "is_nested", [((text,), _has_nested_balanced_run(text)) for text in inputs]

    if task_id == "P160":
        inputs = [
            (["+", "*", "-"], [2, 3, 4, 5]),
            (["**", "*", "+"], [2, 3, 4, 5]),
            (["-", "-"], [20, 8, 3]),
            (["//", "//"], [100, 7, 2]),
            (["+", "//", "*"], [20, 3, 2, 4]),
            (["**", "**"], [2, 3, 2]),
            (["*", "**"], [2, 3, 2]),
            (["**", "*"], [2, 3, 2]),
            (["**"], [0, 0]),
            (["+", "//"], [5, 7, 2]),
            (["*", "+"], [0, 5, 9]),
        ]
        rng = random.Random(160160)
        for _ in range(50):
            size = rng.randrange(2, 8)
            operands = [rng.randrange(0, 21) for _ in range(size)]
            operators = [rng.choice(["+", "-", "*", "//"]) for _ in range(size - 1)]
            for index, operator in enumerate(operators):
                if operator == "//" and operands[index + 1] == 0:
                    operands[index + 1] = 1
            inputs.append((operators, operands))
        return "do_algebra", [((operators, operands), _algebra_value(operators, operands)) for operators, operands in inputs]

    raise KeyError(task_id)


def _stop_process(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except BaseException:
        try:
            process.kill()
        except BaseException:
            pass
    try:
        process.communicate(timeout=1.0)
    except BaseException:
        pass


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in {"P015", "P019", "P028", "P035", "P043", "P047", "P053", "P055", "P064", "P075", "P077", "P095", "P107", "P111", "P116", "P121", "P125", "P131", "P132", "P160"}:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"
        function_name, cases = _build_cases(task_id)
        payload = {
            "source": code,
            "function": function_name,
            "cases": [repr(arguments) for arguments, expected in cases],
        }
        process = subprocess.Popen(
            [sys.executable, "-I", "-B", "-c", _CHILD_RUNNER],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        try:
            stdout, stderr = process.communicate(json.dumps(payload), timeout=_PROCESS_TIMEOUT)
        except subprocess.TimeoutExpired:
            _stop_process(process)
            return "FAIL"
        if process.returncode != 0:
            return "FAIL"
        response = None
        for line in reversed(stdout.splitlines()):
            if line.startswith(_PROTOCOL):
                response = json.loads(line[len(_PROTOCOL):])
                break
        if response is None or response.get("load_error") is not None:
            return "FAIL"
        outcomes = response.get("outcomes")
        if not isinstance(outcomes, list) or len(outcomes) != len(cases):
            return "FAIL"
        for outcome, case in zip(outcomes, cases):
            if outcome != _pack(case[1]):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
