import json
import os
import signal
import subprocess
import sys
import tempfile


_WORKER = r'''
import json
import os
import sys

try:
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
except BaseException:
    pass

_json_dump = json.dump
_open = open
_type = type
_str = str
_len = len
_isinstance = isinstance
_bool = bool
_int = int
_float = float
_str_type = str
_list_type = list
_tuple_type = tuple
_dict_type = dict


class _Bad:
    pass


def _encode(value):
    if value is None:
        return ["none"]
    if _isinstance(value, _bool):
        return ["bool", bool(value)]
    if _isinstance(value, _int):
        return ["int", _str(value)]
    if _isinstance(value, _float):
        return ["float", repr(_float(value))]
    if _isinstance(value, _str_type):
        return ["str", value]
    if _isinstance(value, _list_type):
        return ["list", [_encode(item) for item in value]]
    if _isinstance(value, _tuple_type):
        return ["tuple", [_encode(item) for item in value]]
    if _isinstance(value, _dict_type):
        return ["dict", [[_encode(key), _encode(item)] for key, item in value.items()]]
    module = _type(value).__module__
    if module == "numpy" or module.startswith("numpy."):
        try:
            item = value.item()
        except BaseException:
            item = value
        if item is not value:
            return _encode(item)
    return ["bad", _type(value).__name__]


def _write(path, payload):
    try:
        with _open(path, "w", encoding="utf-8") as handle:
            _json_dump(payload, handle, ensure_ascii=True, separators=(",", ":"))
    except BaseException:
        pass


def _unpack(node):
    tag = node[0]
    if tag == "none":
        return None
    if tag == "bool":
        return _bool(node[1])
    if tag == "int":
        return _int(node[1])
    if tag == "float":
        return _float(node[1])
    if tag == "str":
        return node[1]
    if tag == "list":
        return [_unpack(item) for item in node[1]]
    if tag == "tuple":
        return _tuple_type(_unpack(item) for item in node[1])
    if tag == "dict":
        return {_unpack(key): _unpack(value) for key, value in node[1]}
    raise ValueError("bad test argument")


def main():
    try:
        job = json.loads(sys.stdin.read())
        result_path = job["result_path"]
        function_name = job["function"]
        tests = job["tests"]
        code = job["code"]
    except BaseException:
        return 1

    import builtins
    namespace = {"__name__": "__submission__", "__builtins__": dict(builtins.__dict__)}
    try:
        compiled = compile(code, "<submission>", "exec")
        exec(compiled, namespace, namespace)
    except BaseException as exc:
        _write(result_path, {"status": "error", "phase": "execution", "error": _type(exc).__name__})
        return 0

    function = namespace.get(function_name)
    if not callable(function):
        _write(result_path, {"status": "error", "phase": "lookup", "error": "missing function"})
        return 0

    results = []
    for index, packed_args in enumerate(tests):
        args = [_unpack(item) for item in packed_args]
        try:
            value = function(*args)
        except BaseException as exc:
            _write(result_path, {"status": "error", "phase": "call", "index": index, "error": _type(exc).__name__})
            return 0
        try:
            results.append(_encode(value))
        except BaseException:
            results.append(["bad", "unserializable"])

    _write(result_path, {"status": "ok", "results": results})
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''


_BAD = object()
_len = len


def _pack(value):
    if value is None:
        return ["none"]
    if type(value) is bool:
        return ["bool", value]
    if type(value) is int:
        return ["int", str(value)]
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
    raise TypeError("unsupported test argument")


def _kill_group(pid):
    try:
        os.killpg(pid, signal.SIGKILL)
    except BaseException:
        try:
            os.kill(pid, signal.SIGKILL)
        except BaseException:
            pass


def _decode(node):
    if not isinstance(node, list) or not node:
        return _BAD
    tag = node[0]
    try:
        if tag == "none":
            return None
        if tag == "bool":
            return bool(node[1]) if type(node[1]) is bool else _BAD
        if tag == "int":
            return int(node[1])
        if tag == "float":
            return float(node[1])
        if tag == "str":
            return node[1] if isinstance(node[1], str) else _BAD
        if tag == "list":
            return [_decode(item) for item in node[1]]
        if tag == "tuple":
            return tuple(_decode(item) for item in node[1])
        if tag == "dict":
            result = {}
            for key, value in node[1]:
                decoded_key = _decode(key)
                decoded_value = _decode(value)
                if decoded_key is _BAD or decoded_value is _BAD:
                    return _BAD
                result[decoded_key] = decoded_value
            return result
    except BaseException:
        return _BAD
    return _BAD


def _same(expected, actual):
    if actual is _BAD:
        return False
    if isinstance(expected, bool):
        return type(actual) is bool and actual is expected
    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        return (
            isinstance(actual, (int, float))
            and not isinstance(actual, bool)
            and actual == expected
        )
    if expected is None:
        return actual is None
    if isinstance(expected, str):
        return isinstance(actual, str) and actual == expected
    if isinstance(expected, list):
        return (
            type(actual) is list
            and _len(actual) == _len(expected)
            and all(_same(left, right) for left, right in zip(expected, actual))
        )
    if isinstance(expected, tuple):
        return (
            type(actual) is tuple
            and _len(actual) == _len(expected)
            and all(_same(left, right) for left, right in zip(expected, actual))
        )
    if isinstance(expected, dict):
        if type(actual) is not dict or _len(actual) != _len(expected):
            return False
        remaining = list(actual.items())
        for key, value in expected.items():
            for index, (actual_key, actual_value) in enumerate(remaining):
                if _same(key, actual_key) and _same(value, actual_value):
                    remaining.pop(index)
                    break
            else:
                return False
        return True
    return False


def _sorted_median(values):
    ordered = sorted(values)
    size = len(ordered)
    if size % 2:
        return ordered[size // 2]
    return (ordered[size // 2 - 1] + ordered[size // 2]) / 2


def _factor_count(value):
    count = 0
    divisor = 2
    while divisor * divisor <= value:
        while value % divisor == 0:
            count += 1
            value //= divisor
        divisor += 1
    if value > 1:
        count += 1
    return count


def _integer_cuberoot(value):
    low = 0
    high = value
    while low <= high:
        middle = (low + high) // 2
        cube = middle * middle * middle
        if cube == value:
            return middle
        if cube < value:
            low = middle + 1
        else:
            high = middle - 1
    return None


def _is_cube(value):
    if value < 0:
        return _integer_cuberoot(-value) is not None
    return _integer_cuberoot(value) is not None


def _is_nested_sequence(text):
    opens = 0
    closes_after_two_opens = 0
    for char in text:
        if char == "[":
            opens += 1
        elif opens >= 2:
            closes_after_two_opens += 1
            if closes_after_two_opens >= 2:
                return True
    return False


def _algebra_value(operators, operands):
    expression = str(operands[0])
    for operator, operand in zip(operators, operands[1:]):
        expression += operator + str(operand)
    return eval(expression, {"__builtins__": {}}, {})


def _cases():
    cases = {}

    tests = [(0,), (1,), (2,), (5,), (10,), (25,), (100,)]
    cases["P015"] = ("string_sequence", tests, [" ".join(map(str, range(n + 1))) for (n,) in tests])

    tests = [
        ("three one five",),
        ("zero nine one eight two seven three six four five",),
        ("nine nine zero one three",),
        ("four",),
        ("two zero two",),
        ("eight five four nine one seven six three two zero",),
    ]
    numeral = {
        "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
        "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    }
    expected = [
        " ".join(sorted(text.split(), key=numeral.__getitem__)) for (text,) in tests
    ]
    cases["P019"] = ("sort_numbers", tests, expected)

    tests = [
        ([],),
        (["a"],),
        (["a", "b", "c"],),
        (["", "x", "", "y"],),
        (["hello ", "world"],),
        (["one", "two", "three", "four"],),
    ]
    cases["P028"] = ("concatenate", tests, ["".join(item) for (item,) in tests])

    tests = [
        ([1, 2, 3],),
        ([5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],),
        ([-5],),
        ([-9, -1, -3],),
        ([2, 2, 2],),
        ([1.5, 2.5, 0.5],),
        ([-1.25, -0.5, -2.0],),
        ([10**18, 5, -10**18],),
    ]
    cases["P035"] = ("max_element", tests, [max(item) for (item,) in tests])

    tests = [
        ([],),
        ([1],),
        ([1, 3, 5, 0],),
        ([1, 3, -2, 1],),
        ([1, 2, 3, 7],),
        ([2, 4, -5, 3, 5, 7],),
        ([0, 0],),
        ([1, -1],),
        ([-1, -1],),
        ([5, 5, -5],),
        ([-4, 1, 3, 4],),
        ([2, 2, 4],),
        ([0, 1, -1],),
        ([8, 2, 9, -2, -8, 0, 4],),
    ]

    def has_zero_pair(values):
        seen = set()
        for value in values:
            if -value in seen:
                return True
            seen.add(value)
        return False

    expected = [has_zero_pair(item) for (item,) in tests]
    cases["P043"] = ("pairs_sum_to_zero", tests, expected)

    tests = [
        ([3, 1, 2, 4, 5],),
        ([-10, 4, 6, 1000, 10, 20],),
        ([1],),
        ([2, 1],),
        ([1, 2, 3, 4],),
        ([-5, -1, -3],),
        ([-4, -2, 0, 2],),
        ([5, 5, 5],),
        ([1.5, 2.5, 3.5],),
        ([1.0, 2.0],),
        ([1, 2, 2, 2, 3],),
        ([7, 3, 1, 9],),
    ]
    cases["P047"] = ("median", tests, [_sorted_median(item) for (item,) in tests])

    tests = [
        (2, 3), (5, 7), (0, 0), (-2, 3), (-5, -7),
        (10**12, 10**12), (1, -1), (123456, 654321),
    ]
    cases["P053"] = ("add", tests, [left + right for left, right in tests])

    tests = [(n,) for n in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 15, 20, 25, 30)]
    expected = []
    for (n,) in tests:
        left, right = 0, 1
        for _ in range(n):
            left, right = right, left + right
        expected.append(left)
    cases["P055"] = ("fib", tests, expected)

    tests = [
        ("abcde",), ("ACEDY",), ("",), ("y",), ("Y",), ("yy",),
        ("aeiou",), ("AEIOU",), ("happy",), ("rhythm",), ("my",),
        ("yellow",), ("sky",), ("xyz",), ("bcd",), ("Yay",), ("AEIOUy",),
    ]

    def vowels_count(text):
        count = sum(1 for char in text.lower() if char in "aeiou")
        if text and text[-1].lower() == "y":
            count += 1
        return count

    cases["P064"] = ("vowels_count", tests, [vowels_count(item) for (item,) in tests])

    tests = [(value,) for value in range(1, 100)]
    cases["P075"] = ("is_multiply_prime", tests, [_factor_count(value) == 3 for (value,) in tests])

    tests = [
        (0,), (1,), (2,), (3,), (7,), (8,), (9,), (26,), (27,), (28,),
        (63,), (64,), (65,), (124,), (125,), (126,), (215,), (216,),
        (217,), (729,), (1000,), (1001,), (10**6,), (999**3,), (1001**3,),
        (-1,), (-2,), (-8,), (-9,), (-27,), (-64,), (-125,), (-1000,),
        (-(999**3),), (-(1000**3),), (10**15,),
    ]
    cases["P077"] = ("iscube", tests, [_is_cube(value) for (value,) in tests])

    tests = [
        ({},),
        ({"a": "apple", "b": "banana"},),
        ({"A": "APPLE", "B": "BANANA"},),
        ({"a": 1, "b": 2},),
        ({"a": "apple", "A": "banana", "B": "banana"},),
        ({"a": "apple", 8: "banana"},),
        ({"Name": "John", "Age": "36", "City": "Houston"},),
        ({"STATE": "NC", "ZIP": "12345"},),
        ({"a": 1, "b": 2, "C": 3},),
        ({"a": 1},),
        ({"A": 1},),
        ({"": 1},),
        ({"123": 1},),
        ({"aB": 1},),
    ]

    def check_dict_case(value):
        if not value:
            return False
        keys = list(value)
        lower = all(isinstance(key, str) and key.islower() for key in keys)
        upper = all(isinstance(key, str) and key.isupper() for key in keys)
        return lower or upper

    cases["P095"] = ("check_dict_case", tests, [check_dict_case(item) for (item,) in tests])

    tests = [(value,) for value in range(1, 1001)]

    def palindrome_counts(limit):
        even = 0
        odd = 0
        for value in range(1, limit + 1):
            text = str(value)
            if text == text[::-1]:
                if value % 2 == 0:
                    even += 1
                else:
                    odd += 1
        return even, odd

    cases["P107"] = ("even_odd_palindrome", tests, [palindrome_counts(value) for (value,) in tests])

    tests = [
        ("a b c",), ("a b b a",), ("a b c a b",), ("b b b b a",),
        ("",), ("a",), ("z y z",), ("a b c d e",), ("a a b c c c",),
        ("q q q q q",), ("a a a b b c",),
    ]

    def histogram(text):
        counts = {}
        for letter in text.split():
            counts[letter] = counts.get(letter, 0) + 1
        if not counts:
            return {}
        best = max(counts.values())
        return {key: value for key, value in counts.items() if value == best}

    cases["P111"] = ("histogram", tests, [histogram(item) for (item,) in tests])

    tests = [
        ([1, 5, 2, 3, 4],),
        ([-2, -3, -4, -5, -6],),
        ([1, 0, 2, 3, 4],),
        ([],),
        ([0],),
        ([1],),
        ([2, 1],),
        ([3, 5, 7, 9, 11],),
        ([7, 7, 7, 7],),
        ([8, 4, 2, 1],),
        ([15, 14, 13, 12, 11, 10],),
    ]
    cases["P116"] = ("sort_array", tests, [sorted(item) for (item,) in tests])

    tests = [
        ([5, 8, 7, 1],),
        ([3, 3, 3, 3, 3],),
        ([30, 13, 24, 321],),
        ([1],),
        ([2],),
        ([-1, -2, -3, -4],),
        ([0, 1, 2, 3, 4, 5],),
        ([7, 8, 9],),
        ([2, 3, 4, 5, 6],),
        ([9, 10, 11, 12, 13, 14, 15],),
    ]

    def solution(values):
        return sum(value for index, value in enumerate(values) if index % 2 == 0 and value % 2 != 0)

    cases["P121"] = ("solution", tests, [solution(item) for (item,) in tests])

    tests = [
        ("Hello world!",),
        ("Hello,world!",),
        ("abcdef",),
        ("",),
        ("abc def,ghi",),
        ("abc,def ghi",),
        ("a,b,c",),
        ("ABC",),
        ("bdf",),
        ("ace",),
        ("BDF",),
        ("a.",),
        ("b.",),
        ("abcdefghijklmnopqrstuvwxyz",),
        ("aBcDeFg",),
        ("a1b!",),
        ("a\tb",),
    ]

    def split_words(text):
        if any(char.isspace() for char in text):
            return text.split()
        if "," in text:
            return text.split(",")
        return sum(
            1 for char in text
            if char.islower() and (ord(char) - ord("a")) % 2 == 1
        )

    cases["P125"] = ("split_words", tests, [split_words(item) for (item,) in tests])

    tests = [
        (1,), (4,), (235,), (2,), (3,), (8,), (9,), (10,), (11,),
        (105,), (2468,), (13579,), (123456789,), (555,), (1010,),
        (12,), (21,), (909,), (987654321,),
    ]

    def digits(value):
        product = 1
        found = False
        for char in str(value):
            digit = int(char)
            if digit % 2 == 1:
                product *= digit
                found = True
        return product if found else 0

    cases["P131"] = ("digits", tests, [digits(value) for (value,) in tests])

    texts = []
    for length in range(0, 9):
        for mask in range(1 << length):
            texts.append("".join("[" if (mask >> index) & 1 else "]" for index in range(length)))
    texts.extend(["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[", "[[[[[]", "[[[]]]]]", "[]][[]"])
    tests = [(text,) for text in texts]
    cases["P132"] = ("is_nested", tests, [_is_nested_sequence(text) for (text,) in tests])

    tests = [
        (["+", "*", "-"], [2, 3, 4, 5]),
        (["+"], [2, 3]),
        (["*"], [4, 5]),
        (["-"], [0, 5]),
        (["//"], [7, 2]),
        (["**"], [2, 3]),
        (["+", "*"], [2, 3, 4]),
        (["*", "+"], [2, 3, 4]),
        (["+", "+", "+"], [1, 2, 3, 4]),
        (["-", "-"], [10, 3, 2]),
        (["//", "//"], [20, 3, 2]),
        (["**", "**"], [2, 3, 2]),
        (["*", "**"], [2, 3, 2]),
        (["**", "*"], [2, 3, 2]),
        (["+", "//"], [5, 9, 2]),
        (["-", "//"], [5, 9, 2]),
        (["//", "+"], [9, 2, 5]),
        (["+", "*", "//"], [5, 8, 3, 2]),
        (["*", "//"], [8, 3, 2]),
        (["//", "*"], [8, 3, 2]),
        (["//", "**"], [20, 3, 2]),
        (["**", "//"], [2, 3, 2]),
        (["+", "**", "**"], [1, 2, 3, 2]),
        (["+", "**", "*", "-"], [2, 3, 2, 4, 5]),
        (["**", "+"], [2, 0, 5]),
        (["//"], [0, 5]),
        (["*"], [0, 123]),
        (["**"], [10, 3]),
        (["-", "*"], [0, 5, 2]),
        (["-", "-"], [0, 1, 2]),
        (["+"], [10**12, 10**12]),
    ]
    cases["P160"] = ("do_algebra", tests, [_algebra_value(ops, vals) for ops, vals in tests])

    return cases


_CASES = _cases()


def _run_submission(code, function_name, tests, timeout=10.0):
    with tempfile.TemporaryDirectory(prefix="function_grader_") as directory:
        result_path = os.path.join(directory, "result.json")
        job = {
            "code": code,
            "function": function_name,
            "tests": [[_pack(argument) for argument in args] for args in tests],
            "result_path": result_path,
        }
        payload = json.dumps(job, ensure_ascii=True, separators=(",", ":"))
        process = subprocess.Popen(
            [sys.executable, "-I", "-c", _WORKER],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
            start_new_session=True,
        )
        timed_out = False
        try:
            process.communicate(payload, timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill_group(process.pid)
            try:
                process.wait(timeout=1.0)
            except BaseException:
                pass
        finally:
            _kill_group(process.pid)
        if timed_out or process.returncode != 0:
            return None
        try:
            with open(result_path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except BaseException:
            return None


def verify(task_id: str, code: str) -> str:
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL"
        entry = _CASES.get(task_id)
        if entry is None:
            return "FAIL"
        function_name, tests, expected = entry
        result = _run_submission(code, function_name, tests)
        if not isinstance(result, dict) or result.get("status") != "ok":
            return "FAIL"
        encoded = result.get("results")
        if not isinstance(encoded, list) or len(encoded) != len(expected):
            return "FAIL"
        for wanted, raw in zip(expected, encoded):
            if not _same(wanted, _decode(raw)):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
