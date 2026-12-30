import json
import math
import os
import re
import signal
import subprocess
import sys
import tempfile
import time


_FUNCTIONS = {
    "P001": "separate_paren_groups",
    "P003": "below_zero",
    "P021": "rescale_to_unit",
    "P044": "change_base",
    "P045": "triangle_area",
    "P049": "modp",
    "P051": "remove_vowels",
    "P068": "pluck",
    "P079": "decimal_to_binary",
    "P087": "get_row",
    "P091": "is_bored",
    "P097": "multiply",
    "P108": "count_nums",
    "P117": "select_words",
    "P122": "add_elements",
    "P129": "minPath",
    "P140": "fix_spaces",
    "P142": "sum_squares",
    "P148": "bf",
    "P150": "x_or_y",
}

_ARITIES = {
    "separate_paren_groups": 1,
    "below_zero": 1,
    "rescale_to_unit": 1,
    "change_base": 2,
    "triangle_area": 2,
    "modp": 2,
    "remove_vowels": 1,
    "pluck": 1,
    "decimal_to_binary": 1,
    "get_row": 2,
    "is_bored": 1,
    "multiply": 2,
    "count_nums": 1,
    "select_words": 2,
    "add_elements": 2,
    "minPath": 2,
    "fix_spaces": 1,
    "sum_squares": 1,
    "bf": 2,
    "x_or_y": 3,
}

_TIMEOUT_SECONDS = 8.0
_CPU_LIMIT_SECONDS = 10
_MAX_CHILD_OUTPUT = 8 * 1024 * 1024


_WORKER_SOURCE = r'''
import contextlib
import json
import os
import sys


class _Sink:
    def write(self, value):
        try:
            return len(value)
        except BaseException:
            return 0

    def flush(self):
        return None

    def isatty(self):
        return False

    @property
    def buffer(self):
        return self


def _encode(value, budget, seen, depth=0):
    if budget[0] <= 0 or depth > 100:
        return ["unsupported", "too_large"]
    budget[0] -= 1
    kind = type(value)
    if value is None:
        return ["none"]
    if kind is bool:
        return ["bool", value]
    if kind is int:
        try:
            if value.bit_length() > 100000:
                return ["unsupported", "large_int"]
            return ["int", str(value)]
        except BaseException:
            return ["unsupported", "int"]
    if kind is float:
        return ["float", repr(value)]
    if kind is str:
        if len(value) > 200000:
            return ["unsupported", "long_string"]
        return ["str", value]
    module_name = getattr(kind, "__module__", "")
    if isinstance(module_name, str) and module_name.startswith("numpy"):
        try:
            converted = value.item()
        except BaseException:
            return ["unsupported", kind.__name__]
        if converted is not value:
            return _encode(converted, budget, seen, depth + 1)
        return ["unsupported", kind.__name__]
    if kind is list or kind is tuple:
        marker = "list" if kind is list else "tuple"
        ident = id(value)
        if ident in seen:
            return ["unsupported", "cycle"]
        seen.add(ident)
        if len(value) > 50000:
            return ["unsupported", "long_sequence"]
        items = [_encode(item, budget, seen, depth + 1) for item in value]
        seen.discard(ident)
        return [marker, items]
    return ["unsupported", kind.__name__]


def _reply(status, **extra):
    payload = {"status": status}
    payload.update(extra)
    data = json.dumps(payload, ensure_ascii=True, separators=(",", ":"))
    sys.stdout.write(data)
    sys.stdout.flush()


def main():
    raw = sys.stdin.buffer.read()
    try:
        request = json.loads(raw.decode("utf-8"))
        source = request["source"]
        function_name = request["function"]
        cases = request["cases"]
        cpu_limit = int(request.get("cpu_limit", 10))
    except BaseException as exc:
        _reply("protocol_error", error=type(exc).__name__)
        return

    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_limit, cpu_limit + 1))
    except BaseException:
        pass

    namespace = {"__name__": "__submission__", "__file__": "<submission>"}
    sink = _Sink()
    try:
        compiled = compile(source, "<submission>", "exec")
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            exec(compiled, namespace)
    except BaseException as exc:
        _reply("load_error", error=type(exc).__name__)
        return

    function = namespace.get(function_name)
    if not callable(function):
        _reply("missing_function")
        return

    results = []
    for args in cases:
        try:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                value = function(*args)
        except BaseException as exc:
            _reply("call_error", error=type(exc).__name__, results=results)
            return
        encoded = _encode(value, [200000], set())
        if encoded[0] == "unsupported":
            _reply("bad_output", error=encoded[1], results=results)
            return
        results.append(encoded)

    _reply("ok", results=results)


main()
'''


def _base_repr(value, base):
    if value == 0:
        return "0"
    digits = "0123456789"
    out = []
    while value:
        out.append(digits[value % base])
        value //= base
    return "".join(reversed(out))


def _paren_groups(text):
    result = []
    current = []
    depth = 0
    for char in text:
        if char.isspace():
            continue
        current.append(char)
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                result.append("".join(current))
                current = []
    return result


def _signed_digit_sum(value):
    text = str(value)
    if text.startswith("-"):
        total = -int(text[1])
        for char in text[2:]:
            total += int(char)
        return total
    return sum(int(char) for char in text)


def _consonants(word):
    return sum(1 for char in word if char.lower() not in "aeiou")


def _is_prime(value):
    if value < 2:
        return False
    if value % 2 == 0:
        return value == 2
    divisor = 3
    while divisor * divisor <= value:
        if value % divisor == 0:
            return False
        divisor += 2
    return True


def _min_path(grid, length):
    size = len(grid)
    positions = {}
    for row in range(size):
        for column in range(size):
            positions[grid[row][column]] = (row, column)
    row, column = positions[1]
    path = []
    directions = ((1, 0), (-1, 0), (0, 1), (0, -1))
    for step in range(length):
        path.append(grid[row][column])
        if step + 1 == length:
            break
        best = None
        best_position = None
        for delta_row, delta_column in directions:
            next_row = row + delta_row
            next_column = column + delta_column
            if 0 <= next_row < size and 0 <= next_column < size:
                value = grid[next_row][next_column]
                if best is None or value < best:
                    best = value
                    best_position = (next_row, next_column)
        row, column = best_position
    return path


def _p001_cases():
    inputs = [
        "",
        " ",
        "()",
        "()()",
        "(())",
        "((()))",
        "(()())",
        "( ) (( )) (( )( ))",
        "(()()) ((())) () ((())()())",
        "( ) (( )) (( )( ))       ()()()",
        "() () ()",
        "( ( ) )",
        "( )( )",
        "((())(()))",
        "((()())())",
        " ( ) ",
        "((()))(())()",
        "(()) () ((())) (()())",
        "(())((()))(()()())",
        "((((()))))",
    ]
    return [(text, _paren_groups(text)) for text in inputs]


def _p003_cases():
    operations = [
        [],
        [0],
        [1],
        [-1],
        [1, 2, 3],
        [1, 2, -4, 5],
        [1, 2, -3, 4],
        [-1, 1],
        [1, -1],
        [-2, 1],
        [0, -1, 1],
        [5, -3, -3],
        [100, -100],
        [2, -1, -1],
        [3, -5, 10, -9],
    ]
    result = []
    for values in operations:
        balance = 0
        expected = False
        for value in values:
            balance += value
            if balance < 0:
                expected = True
                break
        result.append((values, expected))
    return result


def _p021_cases():
    inputs = [
        [2.0, 49.9],
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [10.0, 5.0, 2.5, 0.0, -2.5, -5.0, -10.0],
        [0.0, 1.0],
        [-1.0, 1.0],
        [3.5, 10.0],
        [100.0, -100.0, 0.0],
        [1.1, 2.2, 4.4],
        [5.0, 10.0, 15.0],
        [7.25, 7.75, 7.5],
        [0.0, 0.5],
    ]
    result = []
    for values in inputs:
        low = min(values)
        high = max(values)
        expected = [(value - low) / (high - low) for value in values]
        result.append((values, expected))
    return result


def _p044_cases():
    result = []
    for value in [0, 1, 2, 3, 7, 8, 9, 10, 15, 42, 100, 255, 1000, 123456789]:
        for base in [2, 3, 4, 5, 6, 7, 8, 9]:
            result.append(((value, base), _base_repr(value, base)))
    return result


def _p045_cases():
    inputs = [
        (5, 3),
        (10.5, 3.5),
        (1, 1),
        (2.5, 4),
        (100.25, 0.5),
        (3.3, 2.2),
        (1000000, 2),
        (0.125, 8),
        (0, 5),
        (7, 0),
        (0.0, 0.0),
    ]
    return [(pair, 0.5 * pair[0] * pair[1]) for pair in inputs]


def _p049_cases():
    inputs = [
        (3, 5),
        (1101, 101),
        (0, 101),
        (3, 11),
        (100, 101),
        (0, 1),
        (1, 1),
        (19, 2),
        (2, 3),
        (2, 4),
        (5, 2),
        (0, 2),
        (10, 17),
        (1000, 7),
        (123456, 97),
    ]
    return [(pair, pow(2, pair[0], pair[1])) for pair in inputs]


def _p051_cases():
    inputs = [
        "",
        "abcdef\nghijklm",
        "abcdef",
        "aaaaa",
        "aaBAA",
        "zbcd",
        "ybcd",
        "AEIOUaeiou",
        "Hello, World!",
        "rhythm",
        "Yy",
        "bcdfghjklmnpqrstvwxyz",
        "a e i o u A E I O U",
        "12345",
        "A\nE\tI O",
    ]
    vowels = set("aeiouAEIOU")
    return [(text, "".join(char for char in text if char not in vowels)) for text in inputs]


def _p068_cases():
    inputs = [
        [],
        [1],
        [2],
        [1, 2, 3],
        [4, 2, 3],
        [5, 0, 3, 0, 4, 2],
        [10000, 1, 1, 7, 1, 1],
        [1, 3, 5, 7],
        [0],
        [2, 4, 6],
        [6, 4, 2],
        [10, 2, 8, 2],
        [3, 3, 4, 4],
        [9999, 10000],
        list(range(9999, -1, -1)),
    ]
    result = []
    for values in inputs:
        expected = []
        for index, value in enumerate(values):
            if value % 2 == 0 and (not expected or value < expected[0]):
                expected = [value, index]
        result.append((values, expected))
    return result


def _p079_cases():
    inputs = [0, 1, 2, 3, 4, 5, 8, 15, 16, 32, 64, 255, 1024, 1 << 20]
    return [(value, "db" + bin(value)[2:] + "db") for value in inputs]


def _p087_cases():
    inputs = [
        ([], 1),
        ([[]], 1),
        ([[], [1], [1, 2, 3]], 3),
        (
            [[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]],
            1,
        ),
        ([[1, 2, 1], [1], [], [3, 1, 1, 2]], 1),
        ([[0, 1, 0], [1, 0], [1]], 0),
        ([[7, 7], [7, 7, 7]], 7),
        ([[1, 2], [3, 4]], 9),
        ([[5]], 5),
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 5),
        ([[1, 2], [1, 2], [1, 2]], 2),
    ]
    result = []
    for data, target in inputs:
        coords = []
        for row, values in enumerate(data):
            for column in range(len(values) - 1, -1, -1):
                if values[column] == target:
                    coords.append((row, column))
        coords.sort(key=lambda item: (item[0], -item[1]))
        result.append(((data, target), coords))
    return result


def _p091_cases():
    inputs = [
        "Hello world",
        "The sky is blue. The sun is shining. I love this weather",
        "I",
        "I am",
        "I am. I am",
        "I am? I am! I am.",
        "i am",
        "It is fine. I think.",
        " I like tea.  I like coffee",
        "I  like",
        "Hello.   I am here.   ",
        "...",
        "",
        "An I starts? I.",
        "I love this weather. I am. I?",
        "I am not. You are. I am.",
    ]
    return [
        (text, sum(1 for part in re.split(r"[.?!]", text) if part.strip().startswith("I ")))
        for text in inputs
    ]


def _p097_cases():
    inputs = [
        (148, 412),
        (19, 28),
        (2020, 1851),
        (14, -15),
        (-6, -9),
        (-10, 3),
        (0, 7),
        (7, 0),
        (123456789, 987654321),
        (1000000001, 2),
        (5, 5),
        (-1, 2),
        (1, -2),
        (-123, -456),
    ]
    return [(pair, (abs(pair[0]) % 10) * (abs(pair[1]) % 10)) for pair in inputs]


def _p108_cases():
    inputs = [
        [],
        [0],
        [1],
        [-1],
        [-2],
        [10],
        [-10],
        [-11],
        [-19],
        [12, 23, 34, -45, -56, 0],
        [-100, 100],
        [909, -909],
        [19, -19, 91, -91],
        [-1, -2, 0],
        [1, 11, -11],
        [999999, -999999],
    ]
    result = []
    for values in inputs:
        result.append((values, sum(1 for value in values if _signed_digit_sum(value) > 0)))
    return result


def _p117_cases():
    inputs = [
        ("", 0),
        ("   ", 0),
        ("a", 0),
        ("I", 0),
        ("AEIOU", 0),
        ("Mary had a little lamb", 3),
        ("Mary had a little lamb", 4),
        ("simple white space", 2),
        ("Hello world", 4),
        ("Uncle sam", 3),
        ("  Mary   had  a little lamb  ", 3),
        ("a e i o u", 0),
        ("rhythm", 6),
        ("Y", 1),
        ("bcdfg", 5),
        ("abcd", 3),
        ("programming language", 7),
        ("Mary had a little lamb", 0),
        ("  a   e  ", 0),
    ]
    result = []
    for text, count in inputs:
        expected = [word for word in text.split() if _consonants(word) == count]
        result.append(((text, count), expected))
    return result


def _p122_cases():
    inputs = [
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
        ([-100, -89, -77, -55, 900, -44, -22, -11], 7),
        ([-99, -88, -77, -66, -55, -44, -33, -22, -11], 5),
        ([1], 1),
        ([99], 1),
        ([100], 1),
        ([-99], 1),
        ([-100], 1),
        ([0], 1),
        ([10, -10, 100, -100, 9, -9], 6),
        ([123, 45, 6, -7, 890], 5),
        ([1, 2, 3, 4, 5, 6], 3),
        (list(range(-50, 50)), 50),
        (list(range(-50, 50)), 100),
    ]
    result = []
    for values, count in inputs:
        expected = sum(value for value in values[:count] if abs(value) < 100)
        result.append(((values, count), expected))
    return result


def _p129_cases():
    grids = [
        [[1, 2, 3], [4, 5, 6], [7, 8, 9]],
        [[5, 9, 3], [4, 1, 6], [7, 8, 2]],
        [[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16]],
        [[16, 15, 14, 13], [12, 11, 10, 9], [8, 7, 6, 5], [4, 3, 2, 1]],
        [[1, 4, 7], [2, 5, 8], [3, 6, 9]],
        [[9, 8, 7], [6, 5, 4], [3, 2, 1]],
        [[3, 1, 4], [2, 9, 8], [7, 6, 5]],
    ]
    result = []
    for grid in grids:
        result.append(((grid, 1), _min_path(grid, 1)))
    for grid in grids[:2]:
        for length in [2, 3, 4, 5, 6, 9, 10, 17]:
            result.append(((grid, length), _min_path(grid, length)))
    grid_four = grids[2]
    for length in [2, 3, 5, 8, 16, 20]:
        result.append(((grid_four, length), _min_path(grid_four, length)))

    import itertools

    for permutation in itertools.permutations([1, 2, 3, 4]):
        grid = [list(permutation[:2]), list(permutation[2:])]
        for length in [1, 2, 3, 5]:
            result.append(((grid, length), _min_path(grid, length)))
    return result


def _p140_cases():
    inputs = [
        "",
        "Example",
        " ",
        "  ",
        "   ",
        "    ",
        "Example 1",
        " Example 2",
        " Example   3",
        "Hey    there!",
        "Mudasir Hanif ",
        "a  b",
        "a   b",
        "  lead",
        "trail  ",
        "a b  c   d    e",
        " a  b   c    d     e ",
        "     ",
        "a      b",
    ]
    return [
        (text, re.sub(r" {3,}", "-", text).replace(" ", "_"))
        for text in inputs
    ]


def _p142_cases():
    inputs = [
        [],
        [1, 2, 3],
        [-1, -5, 2, -1, -5],
        [0],
        [0, 0, 0, 0, 0],
        [1, 2, 3, 4, 5, 6, 7, 8, 9],
        list(range(-5, 20)),
        [10, -10, 10, -10, 10, -10, 10, -10, 10, -10, 10, -10, 10],
        [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41],
    ]
    result = []
    for values in inputs:
        total = 0
        for index, value in enumerate(values):
            if index % 3 == 0:
                total += value ** 2
            elif index % 4 == 0:
                total += value ** 3
            else:
                total += value
        result.append((values, total))
    return result


def _p148_cases():
    planets = [
        "Mercury",
        "Venus",
        "Earth",
        "Mars",
        "Jupiter",
        "Saturn",
        "Uranus",
        "Neptune",
    ]
    inputs = []
    for first in planets:
        for second in planets:
            inputs.append((first, second))
    inputs.extend(
        [
            ("Pluto", "Neptune"),
            ("Mercury", "Pluto"),
            ("Pluto", "X"),
            ("", "Earth"),
            ("earth", "Mars"),
            ("MERCURY", "VENUS"),
        ]
    )
    result = []
    for first, second in inputs:
        if first not in planets or second not in planets:
            expected = ()
        else:
            first_index = planets.index(first)
            second_index = planets.index(second)
            low = min(first_index, second_index)
            high = max(first_index, second_index)
            expected = tuple(planets[low + 1 : high])
        result.append(((first, second), expected))
    return result


def _p150_cases():
    values = [-10, -2, -1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 13, 15, 17, 19, 23, 25, 29, 31, 37, 49, 97, 101, 121]
    return [((value, 34, 12), 34 if _is_prime(value) else 12) for value in values]


_CASE_BUILDERS = {
    "P001": _p001_cases,
    "P003": _p003_cases,
    "P021": _p021_cases,
    "P044": _p044_cases,
    "P045": _p045_cases,
    "P049": _p049_cases,
    "P051": _p051_cases,
    "P068": _p068_cases,
    "P079": _p079_cases,
    "P087": _p087_cases,
    "P091": _p091_cases,
    "P097": _p097_cases,
    "P108": _p108_cases,
    "P117": _p117_cases,
    "P122": _p122_cases,
    "P129": _p129_cases,
    "P140": _p140_cases,
    "P142": _p142_cases,
    "P148": _p148_cases,
    "P150": _p150_cases,
}

_CASE_CACHE = {}


def _get_cases(task_id):
    if task_id not in _CASE_CACHE:
        _CASE_CACHE[task_id] = _CASE_BUILDERS[task_id]()
    return _CASE_CACHE[task_id]


def _decode(value):
    if not isinstance(value, list) or not value:
        raise ValueError("bad encoded value")
    marker = value[0]
    if marker == "none":
        return None
    if marker == "bool":
        return bool(value[1])
    if marker == "int":
        return int(value[1])
    if marker == "float":
        return float(value[1])
    if marker == "str":
        return value[1]
    if marker == "list":
        return [_decode(item) for item in value[1]]
    if marker == "tuple":
        return tuple(_decode(item) for item in value[1])
    raise ValueError("unsupported encoded value")


def _same(expected, actual):
    if type(expected) is bool:
        return type(actual) is bool and actual == expected
    if type(expected) is int:
        if type(actual) not in (int, float):
            return False
        if isinstance(actual, float) and not math.isfinite(actual):
            return False
        return actual == expected
    if type(expected) is float:
        if type(actual) not in (int, float):
            return False
        return math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-12)
    if type(expected) is str:
        return type(actual) is str and actual == expected
    if expected is None:
        return actual is None
    if type(expected) is list:
        return (
            type(actual) is list
            and len(actual) == len(expected)
            and all(_same(left, right) for left, right in zip(expected, actual))
        )
    if type(expected) is tuple:
        return (
            type(actual) is tuple
            and len(actual) == len(expected)
            and all(_same(left, right) for left, right in zip(expected, actual))
        )
    return False


def _kill_process_group(process):
    try:
        os.killpg(os.getpgid(process.pid), signal.SIGKILL)
    except BaseException:
        try:
            process.kill()
        except BaseException:
            pass


def _run_submission(function_name, cases, source):
    arity = _ARITIES[function_name]
    if arity == 1:
        case_arguments = [[args] for args, _expected in cases]
    else:
        case_arguments = [list(args) for args, _expected in cases]
    payload = {
        "source": source,
        "function": function_name,
        "cases": case_arguments,
        "cpu_limit": _CPU_LIMIT_SECONDS,
    }
    try:
        request = json.dumps(payload, ensure_ascii=True).encode("utf-8")
    except BaseException:
        return None

    process = None
    try:
        with tempfile.TemporaryDirectory(prefix="function_grader_") as workdir:
            process = subprocess.Popen(
                [sys.executable, "-I", "-B", "-c", _WORKER_SOURCE],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=workdir,
                start_new_session=True,
                env=os.environ.copy(),
            )
            try:
                stdout, _stderr = process.communicate(request, timeout=_TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                _kill_process_group(process)
                try:
                    process.communicate(timeout=1)
                except BaseException:
                    pass
                return None
            if process.returncode != 0:
                return None
            if len(stdout) > _MAX_CHILD_OUTPUT:
                return None
            return json.loads(stdout.decode("utf-8", "replace"))
    except BaseException:
        if process is not None:
            _kill_process_group(process)
        return None


def verify(task_id: str, code: str) -> str:
    try:
        if not isinstance(task_id, str) or task_id not in _FUNCTIONS:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"
        cases = _get_cases(task_id)
        response = _run_submission(_FUNCTIONS[task_id], cases, code)
        if not isinstance(response, dict) or response.get("status") != "ok":
            return "FAIL"
        encoded_results = response.get("results")
        if not isinstance(encoded_results, list) or len(encoded_results) != len(cases):
            return "FAIL"
        for encoded, (_args, expected) in zip(encoded_results, cases):
            actual = _decode(encoded)
            if not _same(expected, actual):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
