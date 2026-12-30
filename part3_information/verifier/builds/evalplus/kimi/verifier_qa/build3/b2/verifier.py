import copy
import functools
import json
import numbers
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


def _sort_numbers(numbers_text):
    values = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
              "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}
    return " ".join(sorted(numbers_text.split(), key=values.get))


def _concatenate(strings):
    return "".join(strings)


def _max_element(items):
    return max(items)


def _pairs_sum_to_zero(items):
    seen = set()
    for item in items:
        if -item in seen:
            return True
        seen.add(item)
    return False


def _median(items):
    ordered = sorted(items)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def _add(x, y):
    return x + y


def _fib(n):
    if n <= 1:
        return int(n)
    previous, current = 0, 1
    for _ in range(2, n + 1):
        previous, current = current, previous + current
    return current


def _vowels_count(text):
    count = sum(character.lower() in "aeiou" for character in text)
    return count + bool(text and text[-1].lower() == "y")


def _is_multiply_prime(a):
    if a < 2:
        return False
    remaining = a
    factors = 0
    divisor = 2
    while divisor * divisor <= remaining:
        while remaining % divisor == 0:
            factors += 1
            remaining //= divisor
        divisor += 1
    if remaining > 1:
        factors += 1
    return factors == 3


def _iscube(a):
    target = abs(a)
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


def _check_dict_case(dictionary):
    if not dictionary:
        return False
    return (all(key.islower() for key in dictionary)
            or all(key.isupper() for key in dictionary))


def _even_odd_palindrome(n):
    even = odd = 0
    for value in range(1, n + 1):
        if str(value) == str(value)[::-1]:
            if value % 2:
                odd += 1
            else:
                even += 1
    return even, odd


def _histogram(test):
    counts = {}
    for letter in test.split():
        counts[letter] = counts.get(letter, 0) + 1
    if not counts:
        return {}
    maximum = max(counts.values())
    return {letter: count for letter, count in counts.items() if count == maximum}


def _sort_array(arr):
    return sorted(arr, key=lambda value: (abs(value).bit_count(), value))


def _solution(lst):
    return sum(value for value in lst[::2] if value % 2)


def _split_words(txt):
    if any(character.isspace() for character in txt):
        return txt.split()
    if "," in txt:
        return txt.split(",")
    return sum("a" <= character <= "z" and (ord(character) - ord("a")) % 2
               for character in txt)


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
    for start, opening in enumerate(string):
        if opening != "[":
            continue
        depth = maximum_depth = 0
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


def _inputs_p015():
    return [[n] for n in (0, 1, 2, 5, 9, 10, 11, 25, 100, 999, 10000, 100000, 1000000)]


def _inputs_p019():
    fixed = ["", "zero", "nine eight seven six five four three two one zero",
             "three one five", "two two three three four five six",
             "one one one", "nine zero nine zero"]
    words = list("zero one two three four five six seven eight nine".split())
    rng = random.Random(19)
    generated = [" ".join(rng.choice(words) for _ in range(rng.randrange(31)))
                 for _ in range(70)]
    return [[text] for text in fixed + generated]


def _inputs_p028():
    fixed = [[], ["a", "b", "c"], [""], ["", "a", "", "b", ""],
             ["hello", " ", "world", "\n"], ["α", "β", "🙂"], ["x" * 10000]]
    rng = random.Random(28)
    alphabet = "abc XYZ019\n\tαβ🙂"
    generated = [["".join(rng.choice(alphabet) for _ in range(rng.randrange(15)))
                  for _ in range(rng.randrange(31))] for _ in range(60)]
    generated.append(["word"] * 10000)
    return [[strings] for strings in fixed + generated]


def _inputs_p035():
    fixed = [[1], [-4.5], [1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
             [0.0, -0.0], [2, 2.0, 1], [10**30, 10**30 - 1],
             [float("-1e300"), float("1e300")]]
    rng = random.Random(35)
    generated = [[rng.uniform(-1e8, 1e8) for _ in range(rng.randint(1, 35))]
                 for _ in range(230)]
    generated += [[rng.randint(-1000, 1000) for _ in range(rng.randint(1, 60))]
                  for _ in range(40)]
    generated += [[rng.choice([rng.randint(-100, 100), rng.uniform(-100, 100)])
                   for _ in range(rng.randint(2, 30))] for _ in range(12)]
    generated.append([rng.uniform(-1e6, 1e6) for _ in range(5000)])
    return [[items] for items in fixed + generated]


def _inputs_p043():
    fixed = [[], [1], [0], [0, 0], [0, 0, 0], [1, 3, 5, 0], [1, 3, -2, 1],
             [1, 2, 3, 7], [2, 4, -5, 3, 5, 7], [-1, 1], [1, 1], [2, -2, 2],
             [10**30, -(10**30)], [10**30, 0, -(10**30)]]
    rng = random.Random(43)
    generated = [[rng.randint(-20, 20) for _ in range(rng.randrange(35))]
                 for _ in range(130)]
    generated += [[0] * rng.randrange(8) for _ in range(8)]
    generated.append(list(range(5000)) + [-4999])
    return [[items] for items in fixed + generated]


def _inputs_p047():
    fixed = [[1], [3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1, 2, 3, 4],
             [1.0, 2.0, 3.0, 4.0], [0, 0, 0, 0], [-9.5, -2.25],
             [2, 3.0, 8, -1], [5.5, 5.5, 5.5]]
    rng = random.Random(47)
    generated = [[rng.uniform(-10000, 10000) for _ in range(rng.randint(1, 35))]
                 for _ in range(150)]
    generated += [[rng.randint(-1000, 1000) for _ in range(rng.randint(1, 50))]
                  for _ in range(60)]
    generated += [[rng.choice([rng.randint(-100, 100), rng.uniform(-100, 100)])
                   for _ in range(rng.randint(2, 30))] for _ in range(20)]
    return [[items] for items in fixed + generated]


def _inputs_p053():
    fixed = [(2, 3), (5, 7), (0, 0), (-5, 5), (True, True), (True, False),
             (False, -7), (2**63, 2**63), (10**29, -(10**29) + 1),
             (123456789012345678901234567890, 987654321098765432109876543210)]
    rng = random.Random(53)
    generated = [(rng.randint(-(10**29), 10**29), rng.randint(-(10**29), 10**29))
                 for _ in range(80)]
    return [[x, y] for x, y in fixed + generated]


def _inputs_p055():
    return [[86]] + [[n] for n in range(86)] + [[False], [True]]


def _inputs_p064():
    fixed = ["", "abcde", "ACEDY", "y", "Y", "a", "b", "yellow", "rhythm",
             "aeiou", "AEIOU", "bcdfg", "happy", "HAPPY", "yoYo", "YYyy"]
    rng = random.Random(64)
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    generated = []
    for _ in range(150):
        text = "".join(rng.choice(alphabet) for _ in range(rng.randrange(51)))
        if rng.random() < 0.5:
            text += rng.choice("yY")
        generated.append(text)
    return [[text] for text in fixed + generated]


def _inputs_p075():
    return [[a] for a in range(99, -103, -1)]


def _inputs_p077():
    fixed = [10**26, -(10**26), 0, 1, -1, 2, 64, -64, 180, -8, 27, -27,
             99999999999999999999999999]
    rng = random.Random(77)
    generated = []
    for index in range(70):
        root = rng.randint(0, 46415888)
        value = root ** 3
        if index % 2:
            value += rng.choice((-2, -1, 1, 2))
        generated.append(-value)
    for _ in range(70):
        root = rng.randint(0, 46415888)
        value = root ** 3
        if rng.random() < 0.5:
            value += rng.choice((-2, -1, 1, 2))
        generated.append(value)
    return [[a] for a in fixed + generated]


def _inputs_p095():
    fixed = [{}, {"a": "apple", "b": "banana"},
             {"a": "apple", "A": "banana", "B": "banana"},
             {"Name": "John", "Age": "36", "City": "Houston"},
             {"STATE": "NC", "ZIP": "12345"}, {"1": 1}, {"": 1},
             {"2019": 1, "8": 2}, {"p": 1, "5": 2, "a": 3},
             {"a1": 1, "b": 2}, {"first_name": 1, "or$50,00ange": 2},
             {"FIRST_NAME": 1, "OR$50,00ANGE": 2}, {"A": 1, "1": 2},
             {"lower": 1, "UPPER": 2}]
    rng = random.Random(95)
    lower = ["a", "b1", "first_name", "or$50,00ange", "x-y", "lower!"]
    upper = ["A", "B1", "FIRST_NAME", "OR$50,00ANGE", "X-Y", "UPPER!"]
    neither = ["", "1", "2019", "8", "_", "$50"]
    generated = []
    for _ in range(100):
        source = rng.choice((lower, upper, lower + upper, lower + neither, upper + neither))
        keys = rng.sample(source, rng.randint(1, min(5, len(source))))
        generated.append({key: rng.randrange(10) for key in keys})
    return [[dictionary] for dictionary in fixed + generated]


def _inputs_p107():
    return [[n] for n in range(1, 1001)]


def _inputs_p111():
    fixed = ["", "a b c", "a b b a", "a b c a b", "b b b b a", "a  b ",
             " a", " p r", "h  i j j   k l  m  o o  ", "z z z z", "a a b b c"]
    rng = random.Random(111)
    generated = []
    for _ in range(150):
        tokens = [rng.choice("abcdefghijklmnopqrstuvwxyz")
                  for _ in range(rng.randint(1, 80))]
        text = " " * rng.randrange(4)
        text += (" " * rng.randint(1, 4)).join(tokens)
        text += " " * rng.randrange(4)
        generated.append(text)
    return [[text] for text in fixed + generated]


def _inputs_p116():
    fixed = [[], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4], [-2, -3, -4, -5, -6],
             [0], [0, 0, 1, 1], [7, 3, 5, 6], [2**63, 2**63 - 1, 2**62]]
    rng = random.Random(116)
    generated = [[rng.randrange(0, 2**32) for _ in range(rng.randrange(60))]
                 for _ in range(100)]
    generated += [[rng.randrange(0, 16) for _ in range(rng.randrange(40))]
                  for _ in range(40)]
    return [[arr] for arr in fixed + generated]


def _inputs_p121():
    fixed = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [1], [2],
             [-3, 0, -5, 2], [0, 1, 0, 1], [7, 7, 7], [2, 3, 4, 5]]
    rng = random.Random(121)
    generated = [[rng.randint(-1000, 1000) for _ in range(rng.randint(1, 80))]
                 for _ in range(130)]
    return [[items] for items in fixed + generated]


def _inputs_p125():
    fixed = ["Hello world!", "Hello,world!", "abcdef", "", "a", "b", "bdf",
             "a,x,b", "  Hello   world!  ",
             "one\ntwo\n\nthree", " leading", "trailing ", "a,b,c",
             "ABC abc XYZ", "no_spaces,commas,here"]
    rng = random.Random(125)
    generated = []
    for _ in range(70):
        words = ["".join(rng.choice("abcXYZ019!") for _ in range(rng.randint(1, 12)))
                 for _ in range(rng.randint(1, 12))]
        separators = [rng.choice((" ", "  ", "\n", " \n ")) for _ in words[1:]]
        text = rng.choice(("", " ", "  "))
        for index, word in enumerate(words):
            if index:
                text += separators[index - 1]
            text += word
        generated.append(text + rng.choice(("", " ", "\n")))
    for _ in range(50):
        generated.append(",".join("word" + str(rng.randrange(100))
                                  for _ in range(rng.randint(1, 10))))
    for _ in range(50):
        generated.append("".join(rng.choice("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ!?")
                                 for _ in range(rng.randrange(60))))
    return [[text] for text in fixed + generated]


def _inputs_p131():
    fixed = [1, 4, 235, 2, 2468, 13579, 1010101, 90, 1000000001,
             999999999999999999999999999999]
    rng = random.Random(131)
    generated = list(range(1, 301))
    generated += [rng.randint(1, 10**60) for _ in range(70)]
    return [[n] for n in fixed + generated]


def _inputs_p132():
    fixed = ["", "[", "]", "[]", "[[]]", "[][]", "[][][]", "[[][][",
             "[[][]]", "[[]][[", "[]]]]]]][[[[[]", "[[[]]]]", "][[]][]",
             "[" * 235 + "]" * 234, "[]" * 234 + "[", "[][][]" * 78]
    exhaustive = []
    for length in range(9):
        for mask in range(1 << length):
            exhaustive.append("".join("[" if mask & (1 << index) else "]"
                                      for index in range(length)))
    rng = random.Random(132)
    generated = ["".join(rng.choice("[]") for _ in range(rng.randint(250, 469)))
                 for _ in range(60)]
    generated += ["[" * rng.randint(100, 230) + "]" * rng.randint(100, 230)
                  for _ in range(20)]
    generated += [("[" * rng.randint(2, 8) + "]" * rng.randint(2, 8)
                   + "[]" * rng.randint(20, 100)) for _ in range(20)]
    long_first = ["[]" * 234 + "["]
    return [[text] for text in long_first + fixed + exhaustive + generated]


class _UnsafeExpression(Exception):
    pass


def _safe_expression_value(operator, operand):
    import ast
    pieces = [str(operand[0])]
    for operation, value in zip(operator, operand[1:]):
        pieces.extend((operation, str(value)))
    tree = ast.parse(" ".join(pieces), mode="eval")

    def evaluate(node):
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if isinstance(node, ast.Constant):
            return node.value
        if not isinstance(node, ast.BinOp):
            raise _UnsafeExpression
        left, right = evaluate(node.left), evaluate(node.right)
        if isinstance(node.op, ast.Pow):
            if right < 0 or right > 5 or (abs(left) > 100 and right > 3):
                raise _UnsafeExpression
            if left and right * max(1, abs(left).bit_length()) > 1000:
                raise _UnsafeExpression
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and right == 0:
            raise _UnsafeExpression
        operations = {ast.Add: lambda: left + right, ast.Sub: lambda: left - right,
                      ast.Mult: lambda: left * right, ast.FloorDiv: lambda: left // right,
                      ast.Pow: lambda: left ** right}
        for operation_type, operation in operations.items():
            if isinstance(node.op, operation_type):
                value = operation()
                if abs(value).bit_length() > 1100:
                    raise _UnsafeExpression
                return value
        raise _UnsafeExpression

    return evaluate(tree)


def _inputs_p160():
    fixed = [(["+", "*", "-"], [2, 3, 4, 5]),
             (["**", "**"], [2, 3, 2]), (["//"], [7, 2]),
             (["-", "//"], [2, 7, 2]), (["+", "//", "*"], [8, 3, 2, 4]),
             (["*", "+"], [0, 100, 5]), (["**"], [0, 0]),
             (["-", "**"], [1, 5, 2]), (["//", "+"], [20, 3, 2])]
    rng = random.Random(160)
    generated = []
    while len(generated) < 140:
        size = rng.randint(2, 9)
        operand = [rng.randint(0, 15) for _ in range(size)]
        operator = [rng.choice(("+", "-", "*", "//", "**")) for _ in range(size - 1)]
        for index, operation in enumerate(operator):
            if operation == "**":
                operand[index + 1] = rng.randint(0, 4)
        try:
            _safe_expression_value(operator, operand)
        except (_UnsafeExpression, ZeroDivisionError, OverflowError):
            continue
        generated.append((operator, operand))
    return [[operator, operand] for operator, operand in fixed + generated]


_INPUT_BUILDERS = {
    task_id: globals()["_inputs_" + task_id.lower()] for task_id in _FUNCTIONS
}


@functools.lru_cache(maxsize=None)
def _prepare_cases(task_id):
    reference = _REFERENCES[task_id]
    cases = []
    for args in _INPUT_BUILDERS[task_id]():
        reference_args = copy.deepcopy(args)
        started = time.perf_counter()
        expected = reference(*reference_args)
        elapsed = time.perf_counter() - started
        cases.append((args, expected, max(4.0, elapsed * 4.0)))
    return tuple(cases)


_WORKER = r'''
import json
import numbers
import os
import signal
import sys

class CaseTimeout(Exception):
    pass

def alarm_handler(signum, frame):
    raise CaseTimeout()

def encode(value):
    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, numbers.Integral):
        return int(value)
    if isinstance(value, numbers.Real):
        return float(value)
    if type(value).__module__.split(".")[0] == "numpy" and hasattr(value, "item"):
        converted = value.item()
        if converted is not value:
            return encode(converted)
    if isinstance(value, list):
        return {"kind": "list", "value": [encode(item) for item in value]}
    if isinstance(value, tuple):
        return {"kind": "tuple", "value": [encode(item) for item in value]}
    if isinstance(value, dict):
        return {"kind": "dict", "value": [[encode(key), encode(item)]
                                           for key, item in value.items()]}
    raise TypeError("unsupported result type")

protocol = os.fdopen(os.dup(1), "w", encoding="utf-8")
sys.stdout = open(os.devnull, "w", encoding="utf-8")
sys.stderr = open(os.devnull, "w", encoding="utf-8")
try:
    payload = json.load(sys.stdin)
    namespace = {"__name__": "__submission__"}
    exec(compile(payload["code"], "<submission>", "exec"), namespace, namespace)
    function = namespace.get(payload["function"])
    if not callable(function):
        raise TypeError("required function is missing")
    signal.signal(signal.SIGALRM, alarm_handler)
    results = []
    for args, limit in payload["cases"]:
        signal.setitimer(signal.ITIMER_REAL, limit)
        try:
            result = function(*args)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
        results.append(encode(result))
    response = {"results": results}
except BaseException as error:
    response = {"error": type(error).__name__}
try:
    json.dump(response, protocol, ensure_ascii=False, separators=(",", ":"))
    protocol.flush()
except BaseException:
    pass
'''


def _decode_result(value):
    if not isinstance(value, dict) or "kind" not in value:
        return value
    kind = value["kind"]
    if kind == "list":
        return [_decode_result(item) for item in value["value"]]
    if kind == "tuple":
        return tuple(_decode_result(item) for item in value["value"])
    if kind == "dict":
        return {_decode_result(key): _decode_result(item)
                for key, item in value["value"]}
    raise ValueError("invalid worker result")


def _matches(actual, expected):
    try:
        if actual == expected:
            return True
    except Exception:
        return False
    if isinstance(expected, float) and isinstance(actual, (int, float)):
        try:
            return abs(actual - expected) <= 1e-6
        except (ArithmeticError, OverflowError):
            return False
    return False


def _kill_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        try:
            process.kill()
        except ProcessLookupError:
            pass


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in _FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        cases = _prepare_cases(task_id)
        payload = {"code": code, "function": _FUNCTIONS[task_id],
                   "cases": [[args, limit] for args, _, limit in cases]}
        with tempfile.TemporaryDirectory() as directory:
            process = subprocess.Popen(
                [sys.executable, "-I", "-c", _WORKER],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                cwd=directory, text=True, encoding="utf-8", start_new_session=True,
            )
            try:
                output, _ = process.communicate(json.dumps(payload, ensure_ascii=False), timeout=27)
            except subprocess.TimeoutExpired:
                _kill_process_group(process)
                process.communicate()
                return "FAIL"
            if process.returncode != 0:
                return "FAIL"
        response = json.loads(output)
        results = response.get("results")
        if not isinstance(results, list) or len(results) != len(cases):
            return "FAIL"
        for result, (_, expected, _) in zip(results, cases):
            if not _matches(_decode_result(result), expected):
                return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
