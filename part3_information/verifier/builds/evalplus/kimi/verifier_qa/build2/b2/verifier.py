import json
import os
import random
import subprocess
import sys
import tempfile


TASKS = {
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

PER_INPUT_SECONDS = 4.0
PROCESS_SECONDS = 29.0


def _pack(value):
    if isinstance(value, tuple):
        return {"__verifier_tuple__": [_pack(item) for item in value]}
    if isinstance(value, list):
        return [_pack(item) for item in value]
    if isinstance(value, dict):
        return {key: _pack(item) for key, item in value.items()}
    return value


def _reference(task_id, args):
    if task_id == "P015":
        return " ".join(str(number) for number in range(args[0] + 1))
    if task_id == "P019":
        values = {word: index for index, word in enumerate(
            ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
        )}
        words = args[0].split(" ") if args[0] else []
        return " ".join(sorted(words, key=values.__getitem__))
    if task_id == "P028":
        return "".join(args[0])
    if task_id == "P035":
        return max(args[0])
    if task_id == "P043":
        seen = set()
        for value in args[0]:
            if -value in seen:
                return True
            seen.add(value)
        return False
    if task_id == "P047":
        ordered = sorted(args[0])
        middle = len(ordered) // 2
        if len(ordered) % 2:
            return ordered[middle]
        return (ordered[middle - 1] + ordered[middle]) / 2
    if task_id == "P053":
        return args[0] + args[1]
    if task_id == "P055":
        previous, current = 0, 1
        for _ in range(args[0]):
            previous, current = current, previous + current
        return previous
    if task_id == "P064":
        text = args[0]
        return sum(character.lower() in "aeiou" for character in text) + bool(
            text and text[-1] in "yY"
        )
    if task_id == "P075":
        number = args[0]
        if number < 2:
            return False
        factors = 0
        divisor = 2
        while divisor * divisor <= number:
            while number % divisor == 0:
                factors += 1
                number //= divisor
            divisor += 1
        if number > 1:
            factors += 1
        return factors == 3
    if task_id == "P077":
        number = args[0]
        magnitude = abs(number)
        low, high = 0, magnitude + 1
        while low < high:
            middle = (low + high) // 2
            cube = middle * middle * middle
            if cube < magnitude:
                low = middle + 1
            else:
                high = middle
        return low * low * low == magnitude
    if task_id == "P095":
        keys = list(args[0])
        return bool(keys) and (
            all(key.islower() for key in keys) or all(key.isupper() for key in keys)
        )
    if task_id == "P107":
        even = odd = 0
        for number in range(1, args[0] + 1):
            if str(number) == str(number)[::-1]:
                if number % 2:
                    odd += 1
                else:
                    even += 1
        return even, odd
    if task_id == "P111":
        counts = {}
        for token in args[0].split():
            counts[token] = counts.get(token, 0) + 1
        if not counts:
            return {}
        maximum = max(counts.values())
        return {key: count for key, count in counts.items() if count == maximum}
    if task_id == "P116":
        return sorted(args[0], key=lambda value: (bin(abs(value)).count("1"), value))
    if task_id == "P121":
        return sum(value for index, value in enumerate(args[0]) if index % 2 == 0 and value % 2)
    if task_id == "P125":
        text = args[0]
        if any(character.isspace() for character in text):
            return text.split()
        if "," in text:
            return text.split(",")
        return sum("a" <= character <= "z" and (ord(character) - ord("a")) % 2 for character in text)
    if task_id == "P131":
        product = 1
        found_odd = False
        for character in str(args[0]):
            digit = int(character)
            if digit % 2:
                product *= digit
                found_odd = True
        return product if found_odd else 0
    if task_id == "P132":
        text = args[0]
        for start in range(len(text)):
            depth = 0
            maximum = 0
            for end in range(start, len(text)):
                depth += 1 if text[end] == "[" else -1
                maximum = max(maximum, depth)
                if depth < 0:
                    break
                if depth == 0 and maximum >= 2:
                    return True
        return False
    if task_id == "P160":
        operators, operands = args
        tokens = [str(operands[0])]
        for operator, operand in zip(operators, operands[1:]):
            tokens.extend((operator, str(operand)))
        return eval(" ".join(tokens), {"__builtins__": {}}, {})
    raise ValueError(task_id)


def _build_tests(task_id):
    if task_id == "P015":
        return [([n], None) for n in [1000000, 0, 1, 2, 5, 10, 100, 1000, 10000, 100000]]
    if task_id == "P019":
        cases = [
            "", "zero", "nine", "three one five", "nine eight seven six five four three two one zero",
            "two two three three four five six", "one zero one zero", "five four five four",
            "zero one two three four five six seven eight nine",
        ]
        rng = random.Random(19)
        words = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
        cases.extend(" ".join(rng.choice(words) for _ in range(rng.randint(1, 60))) for _ in range(40))
        return [([case], None) for case in cases]
    if task_id == "P028":
        cases = [[], [""], ["a"], ["a", "b", "c"], ["", "a", "", "bc", ""], ["hello", " ", "world"],
                 ["α", "β", "🙂"], ["ab"] * 10000, [str(number) for number in range(10000)]]
        return [([case], None) for case in cases]
    if task_id == "P035":
        cases = [[1], [-7], [1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
                 [0, 0, 0], [-10.5, -2.25, -100.0], [1, 2.5, 2], [10**30, 10**30 - 1]]
        rng = random.Random(35)
        for _ in range(230):
            cases.append([rng.uniform(-1e8, 1e8) for _ in range(rng.randint(1, 40))])
        for _ in range(12):
            cases.append([rng.choice([rng.randint(-1000, 1000), rng.uniform(-1000, 1000)])
                          for _ in range(rng.randint(2, 30))])
        return [([case], None) for case in cases]
    if task_id == "P043":
        cases = [[1, 3, 5, 0], [1, 3, -2, 1], [1, 2, 3, 7], [2, 4, -5, 3, 5, 7], [1], [], [0],
                 [0, 0], [0, 0, 1], [1, 0, 0], [2, -2], [-2, 2, 0], [10**30, -(10**30)],
                 list(range(1, 20001)), list(range(-10000, 0)) + list(range(1, 10001))]
        rng = random.Random(43)
        for _ in range(60):
            cases.append([rng.randint(-1000, 1000) for _ in range(rng.randint(0, 80))])
        return [([case], None) for case in cases]
    if task_id == "P047":
        cases = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1], [2.5], [1, 2], [4, 1, 3, 2],
                 [-1, -2, -3, -4], [0, 0, 0], [1, 3, 2, 2], [10**20, -(10**20)]]
        rng = random.Random(47)
        for _ in range(150):
            cases.append([rng.uniform(-10000, 10000) for _ in range(rng.randint(1, 45))])
        for _ in range(30):
            cases.append([rng.randint(-100, 100) for _ in range(rng.randint(1, 45))])
        return [([case], None) for case in cases]
    if task_id == "P053":
        cases = [(2, 3), (5, 7), (0, 0), (-5, 5), (-10, -20), (True, True), (True, False),
                 (False, False), (10**29, 10**29 + 1), (-(10**29), 10**29 - 1),
                 (2**200, -(2**199)), (123456789012345678901234567890, -1)]
        rng = random.Random(53)
        cases.extend((rng.randint(-(10**29), 10**29), rng.randint(-(10**29), 10**29)) for _ in range(60))
        return [([x, y], None) for x, y in cases]
    if task_id == "P055":
        return [([n], None) for n in [86, False, True] + list(range(86))]
    if task_id == "P064":
        cases = ["", "abcde", "ACEDY", "y", "Y", "a", "e", "i", "o", "u", "bcd", "rhythm", "happy",
                 "HAPPY", "yellow", "AEIOU", "aeiouy", "YyyY", "qwrtyp", "XYZ", "U"]
        rng = random.Random(64)
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        for _ in range(140):
            text = "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 100)))
            if rng.random() < 0.5:
                text += rng.choice("yY")
            cases.append(text)
        return [([case], None) for case in cases]
    if task_id == "P075":
        return [([number], None) for number in [99, 98, 45, 30, 18, 20, 12, 8] + list(range(-102, 100))]
    if task_id == "P077":
        maximum_root = 464158883
        cases = [(maximum_root**3 + 1), -(maximum_root**3), 0, 1, -1, 2, -2, 8, -8, 64, -64,
                 180, -180, 10**26, -(10**26), maximum_root**3]
        rng = random.Random(77)
        for index in range(140):
            root = rng.randint(0, maximum_root)
            value = root**3 + rng.choice([0, 0, 0, 1, -1, 2])
            value = max(0, min(10**26, value))
            cases.append(-value if index < 70 or rng.random() < 0.25 else value)
        return [([case], None) for case in cases]
    if task_id == "P095":
        cases = [{}, {"a": 1, "b": 2}, {"STATE": "NC", "ZIP": "12345"},
                 {"a": 1, "A": 2, "B": 3}, {"Name": 1, "Age": 2, "City": 3},
                 {"p": 1, "5": 2, "a": 3}, {"1": 1}, {"": 1}, {"2019": 1}, {"8": 1},
                 {"a1": 1, "b": 2}, {"first_name": 1, "or$50,00ange": 2},
                 {"FIRST_NAME": 1, "OR$50,00ANGE": 2}, {"lower": 1, "UPPER": 2},
                 {"a": 1, "1": 2}, {"A": 1, "1": 2}, {"_": 1}, {"$a!": 1, "b_2": 3},
                 {"$A!": 1, "B_2": 3}, {"aB": 1}, {"Ab": 1}, {"ß": 1}, {"Ä": 1}]
        return [([case], None) for case in cases]
    if task_id == "P107":
        return [([number], None) for number in [1000, 3, 12, 1, 2, 999] + list(range(1, 1001))]
    if task_id == "P111":
        cases = ["", "a b c", "a b b a", "a b c a b", "b b b b a", "a  b ", " a",
                 " p r", "h  i j j   k l  m  o o  ", "z z z z  a a a a", "q", "q  q   q"]
        rng = random.Random(111)
        for _ in range(120):
            tokens = [rng.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(rng.randint(1, 120))]
            text = rng.choice(["", " ", "  "])
            for index, token in enumerate(tokens):
                if index:
                    text += rng.choice([" ", "  ", "   ", "    "])
                text += token
            text += rng.choice(["", " ", "  ", "   "])
            cases.append(text)
        return [([case], None) for case in cases]
    if task_id == "P116":
        cases = [[1, 5, 2, 3, 4], [1, 0, 2, 3, 4], [-2, -3, -4, -5, -6], [], [0], [0, 0, 0],
                 [1, 2, 4, 8, 16, 3, 5, 6], [7, 3, 5, 6, 1, 2, 4], [2**100, 2**100 - 1, 0, 1]]
        rng = random.Random(116)
        for _ in range(100):
            cases.append([rng.randint(0, 10**12) for _ in range(rng.randint(0, 100))])
        return [([case], None) for case in cases]
    if task_id == "P121":
        cases = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [1], [2], [-1, 4, -3, 8],
                 [0, 1, 0, 3], [2, 4, 6, 8], [1, 2, 3, 4, 5, 6], list(range(1, 10001))]
        rng = random.Random(121)
        for _ in range(100):
            cases.append([rng.randint(-1000, 1000) for _ in range(rng.randint(1, 150))])
        return [([case], None) for case in cases]
    if task_id == "P125":
        cases = ["Hello world!", "Hello,world!", "abcdef", "", "a", "b", "bdf", "ace", "ABCDEF",
                 "abcXYZ", "  Hello   world  ", "\nHello\nworld\n", "one two\nthree  four ",
                 "a,b,c", "one,two,three", "hello", "Hello", "a1b2c3", "z", "zzzz", "abc,def",
                 "abc,def ghi", "  spaced\nwords   here "]
        rng = random.Random(125)
        for _ in range(60):
            words = ["".join(rng.choice("abcXYZ") for _ in range(rng.randint(1, 12)))
                     for _ in range(rng.randint(1, 15))]
            separator = rng.choice([" ", "  ", "\n", " \n "])
            cases.append(rng.choice(["", " ", "\n"]) + separator.join(words) + rng.choice(["", " ", "\n"]))
        return [([case], None) for case in cases]
    if task_id == "P131":
        cases = [1, 4, 235, 0 + 2, 10, 20, 101, 2222, 24680, 13579, 205, 507, 1000000001,
                 98765432109876543210, 111111111111111111111111111111,
                 99999999999999999999999999999999999999999999999999]
        cases.extend(range(1, 501))
        return [([case], None) for case in cases]
    if task_id == "P132":
        cases = ["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[", "[][]]", "[][][]",
                 "[[][][", "", "[", "]", "[[", "]]", "[[]", "[]]", "[[[]]]", "[[]][]", "[][[]]",
                 "][[[]]]", "[[[][]]]", "[[[]]", "[[]]]", "[[[]][", "[" * 234 + "]" * 234,
                 "[]" * 234, "[" * 200 + "]" * 199]
        rng = random.Random(132)
        for _ in range(110):
            cases.append("".join(rng.choice("[]") for _ in range(rng.randint(0, 469))))
        for _ in range(20):
            depth = rng.randint(2, 230)
            cases.append("[" * depth + "]" * depth)
        return [([case], None) for case in cases]
    if task_id == "P160":
        cases = [(["+", "*", "-"], [2, 3, 4, 5]), (["+"], [2, 3]), (["-"], [10, 20]),
                 (["*"], [0, 123]), (["//"], [20, 3]), (["//"], [0, 1]), (["**"], [2, 10]),
                 (["**"], [0, 0]), (["+", "+", "+"], [1, 2, 3, 4]),
                 (["*", "+", "*"], [2, 3, 4, 5]), (["**", "*", "//"], [2, 5, 3, 7]),
                 (["-", "-", "-"], [100, 20, 3, 1]), (["//", "//"], [100, 3, 2]),
                 (["+", "//"], [1, 2, 1]), (["*", "+"], [0, 0, 0]),
                 (["**", "+"], [3, 4, 2]), (["//", "+"], [5, 2, 1]),
                 (["+", "*", "**"], [2, 3, 4, 2]), (["-", "**", "*"], [9, 2, 3, 4])]
        rng = random.Random(160)
        choices = ["+", "-", "*", "//"]
        for _ in range(80):
            size = rng.randint(2, 10)
            operands = [rng.randint(0, 100) for _ in range(size)]
            operators = []
            for index in range(size - 1):
                operator = rng.choice(choices)
                operators.append(operator)
                if operator == "//" and operands[index + 1] == 0:
                    operands[index + 1] = 1
            cases.append((operators, operands))
        return [([operators, operands], None) for operators, operands in cases]
    raise ValueError(task_id)


def _tests_with_expected(task_id):
    tests = []
    for args, _ in _build_tests(task_id):
        expected = _reference(task_id, args)
        tests.append([args, _pack(expected)])
    return tests


_WORKER = r'''
import contextlib
import json
import os
import signal
import sys


def unpack(value):
    if isinstance(value, list):
        return [unpack(item) for item in value]
    if isinstance(value, dict):
        if set(value) == {"__verifier_tuple__"}:
            return tuple(unpack(item) for item in value["__verifier_tuple__"])
        return {key: unpack(item) for key, item in value.items()}
    return value


def matches(actual, expected):
    try:
        equal = actual == expected
        if bool(equal):
            return True
        if isinstance(expected, float):
            return bool(abs(actual - expected) <= 1e-6)
        return False
    except BaseException:
        return False


def expired(signum, frame):
    raise TimeoutError()


report = {"ok": False}
try:
    with open(sys.argv[1], "r", encoding="utf-8") as source:
        payload = json.load(source)
    namespace = {"__name__": "__submission__"}
    signal.signal(signal.SIGALRM, expired)
    with open(os.devnull, "w") as null, contextlib.redirect_stdout(null), contextlib.redirect_stderr(null):
        signal.setitimer(signal.ITIMER_REAL, 4.0)
        exec(compile(payload["code"], "<submission>", "exec"), namespace, namespace)
        signal.setitimer(signal.ITIMER_REAL, 0)
        function = namespace.get(payload["function"])
        if not callable(function):
            raise TypeError("missing function")
        for args, packed_expected in payload["tests"]:
            expected = unpack(packed_expected)
            signal.setitimer(signal.ITIMER_REAL, 4.0)
            try:
                actual = function(*args)
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
            if not matches(actual, expected):
                raise AssertionError("wrong result")
    report = {"ok": True}
except BaseException:
    report = {"ok": False}

try:
    with open(sys.argv[2], "w", encoding="utf-8") as destination:
        json.dump(report, destination)
except BaseException:
    os._exit(1)
'''


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in TASKS:
            return "FAIL"
        tests = _tests_with_expected(task_id)
        payload = {"code": code, "function": TASKS[task_id], "tests": tests}
        with tempfile.TemporaryDirectory(prefix="function_verifier_") as directory:
            payload_path = os.path.join(directory, "payload.json")
            report_path = os.path.join(directory, "report.json")
            with open(payload_path, "w", encoding="utf-8") as destination:
                json.dump(payload, destination, ensure_ascii=False)
            completed = subprocess.run(
                [sys.executable, "-I", "-B", "-c", _WORKER, payload_path, report_path],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=PROCESS_SECONDS,
                check=False,
            )
            if completed.returncode != 0:
                return "FAIL"
            with open(report_path, "r", encoding="utf-8") as source:
                report = json.load(source)
            return "PASS" if report == {"ok": True} else "FAIL"
    except BaseException:
        return "FAIL"
