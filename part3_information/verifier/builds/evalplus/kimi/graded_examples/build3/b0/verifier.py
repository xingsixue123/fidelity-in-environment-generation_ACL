import json
import math
import os
import random
import signal
import subprocess
import sys


TASK_FUNCTIONS = {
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


def _signed_digit_sum(number):
    digits = str(abs(number))
    total = sum(int(digit) for digit in digits)
    if number < 0:
        total -= 2 * int(digits[0])
    return total


def _min_path(grid, k):
    size = len(grid)
    positions = {grid[row][column]: (row, column)
                 for row in range(size) for column in range(size)}
    row, column = positions[1]
    answer = []
    for step in range(k):
        answer.append(grid[row][column])
        if step + 1 == k:
            break
        neighbors = []
        for row_delta, column_delta in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            next_row, next_column = row + row_delta, column + column_delta
            if 0 <= next_row < size and 0 <= next_column < size:
                neighbors.append((grid[next_row][next_column], next_row, next_column))
        _, row, column = min(neighbors)
    return answer


def _is_prime(number):
    if number < 2:
        return False
    if number % 2 == 0:
        return number == 2
    divisor = 3
    while divisor * divisor <= number:
        if number % divisor == 0:
            return False
        divisor += 2
    return True


def _expected(task_id, args):
    if task_id == "P001":
        text = args[0].replace(" ", "")
        groups, start, depth = [], 0, 0
        for index, char in enumerate(text):
            depth += 1 if char == "(" else -1
            if depth == 0:
                groups.append(text[start:index + 1])
                start = index + 1
        return groups
    if task_id == "P003":
        balance = 0
        for operation in args[0]:
            balance += operation
            if balance < 0:
                return True
        return False
    if task_id == "P021":
        numbers = args[0]
        low, high = min(numbers), max(numbers)
        return [(number - low) / (high - low) for number in numbers]
    if task_id == "P044":
        number, base = args
        if number == 0:
            return "0"
        digits = ""
        while number:
            digits = str(number % base) + digits
            number //= base
        return digits
    if task_id == "P045":
        return args[0] * args[1] * 0.5
    if task_id == "P049":
        return pow(2, args[0], args[1])
    if task_id == "P051":
        return "".join(char for char in args[0] if char not in "aeiouAEIOU")
    if task_id == "P068":
        evens = [(value, index) for index, value in enumerate(args[0]) if value % 2 == 0]
        return list(min(evens, key=lambda item: (item[0], item[1]))) if evens else []
    if task_id == "P079":
        return "db" + bin(args[0])[2:] + "db"
    if task_id == "P087":
        matrix, target = args
        return [(row, column) for row, values in enumerate(matrix)
                for column in range(len(values) - 1, -1, -1)
                if values[column] == target]
    if task_id == "P091":
        import re
        return sum(sentence.strip().startswith("I ")
                   for sentence in re.split(r"[.?!]", args[0]))
    if task_id == "P097":
        return (abs(args[0]) % 10) * (abs(args[1]) % 10)
    if task_id == "P108":
        return sum(_signed_digit_sum(number) > 0 for number in args[0])
    if task_id == "P117":
        consonants = set("bcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ")
        return [word for word in args[0].split()
                if sum(char in consonants for char in word) == args[1]]
    if task_id == "P122":
        return sum(value for value in args[0][:args[1]] if abs(value) < 100)
    if task_id == "P129":
        return _min_path(args[0], args[1])
    if task_id == "P140":
        import re
        return re.sub(r" {3,}", "-", args[0]).replace(" ", "_")
    if task_id == "P142":
        total = 0
        for index, value in enumerate(args[0]):
            if index % 3 == 0:
                total += value ** 2
            elif index % 4 == 0:
                total += value ** 3
            else:
                total += value
        return total
    if task_id == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
        first, second = args
        if first not in planets or second not in planets:
            return ()
        low, high = sorted((planets.index(first), planets.index(second)))
        return planets[low + 1:high]
    if task_id == "P150":
        number, prime_value, other_value = args
        return prime_value if _is_prime(number) else other_value
    raise ValueError("unknown task")


def _cases(task_id):
    rng = random.Random(83017 + int(task_id[1:]))

    def make(argument_lists):
        return [(list(args), _expected(task_id, args)) for args in argument_lists]

    if task_id == "P001":
        inputs = [
            "", "()", "( ) (( )) (( )( ))", "( ) (( )) (( )( ))       ()()()",
            "(()()) ((())) () ((())()())", "((()))(())()",
            "  (  ( ) ( ) )   ( ) ", "()" * 20,
            "(" * 30 + ")" * 30, "(()) (()()) () (()(())) ((()))",
        ]
        return make([[text] for text in inputs])
    if task_id == "P003":
        inputs = [[], [1, 2, 3], [1, 2, -4, 5], [0, 0, 0], [-1], [1, -1],
                  [5, -5, -1, 100], [10**9, -(10**9 + 1)], [2, -1, -1, -1]]
        inputs += [[rng.randint(-20, 20) for _ in range(rng.randint(0, 35))]
                   for _ in range(35)]
        return make([[values] for values in inputs])
    if task_id == "P021":
        inputs = [[1.0, 2.0, 3.0, 4.0, 5.0], [2.0, 49.9],
                  [10.0, 5.0, 2.5, 0.0, -2.5, -5.0, -10.0],
                  [3, 1, 2, 1], [-8.5, -8.5, 2.25, 9.75],
                  [0.1, 0.2, 0.3], [1e-9, 2e-9, 3e-9],
                  [1e12, 1e12 + 1, 1e12 + 2], [7.5, -2.5]]
        for _ in range(25):
            values = [rng.uniform(-1000, 1000) for _ in range(rng.randint(2, 20))]
            if max(values) != min(values):
                inputs.append(values)
        return make([[values] for values in inputs])
    if task_id == "P044":
        inputs = [(number, base) for base in range(2, 10)
                  for number in (0, 1, base - 1, base, base + 1, 8, 31, 100)]
        inputs += [(rng.randrange(0, 10**12), rng.randrange(2, 10)) for _ in range(30)]
        return make(inputs)
    if task_id == "P045":
        inputs = [(5, 3), (10.5, 3.5), (0, 9), (1, 1), (0.1, 0.2),
                  (123456.75, 0.125), (7.2, 11.9)]
        inputs += [(rng.uniform(0, 1000), rng.uniform(0, 1000)) for _ in range(25)]
        return make(inputs)
    if task_id == "P049":
        inputs = [(0, 1), (0, 101), (1, 1), (1, 2), (3, 5), (19, 2),
                  (1101, 101), (3, 11), (100, 101), (10, 7), (50, 9),
                  (10000, 1000003), (12345, 97)]
        inputs += [(rng.randrange(0, 2000), rng.randrange(1, 5000)) for _ in range(30)]
        return make(inputs)
    if task_id == "P051":
        inputs = ["", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd",
                  "ybcd", "YyyY", "AEIOUaeiou", "Hello, World!", "\tUtopia\n",
                  "123 xyz XYZ", "rhythm", "áéíóú ÁÉÍÓÚ"]
        alphabet = "abcdeiouyAEIOUYbcdfghXYZ0123 !?\n\t"
        inputs += ["".join(rng.choice(alphabet) for _ in range(rng.randrange(100)))
                   for _ in range(35)]
        return make([[text] for text in inputs])
    if task_id == "P068":
        inputs = [[], [4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2],
                  [1, 3, 5, 7], [10000, 1, 1, 7, 1, 1], [1002, 1000],
                  [8, 6, 6, 4, 4], [0], [10**12 + 2, 10**12]]
        inputs += [[rng.randrange(0, 20000) for _ in range(rng.randrange(0, 60))]
                   for _ in range(30)]
        return make([[values] for values in inputs])
    if task_id == "P079":
        inputs = [0, 1, 2, 3, 15, 32, 63, 64, 255, 256, 1023, 2**100]
        inputs += [rng.randrange(0, 10**9) for _ in range(30)]
        return make([[number] for number in inputs])
    if task_id == "P087":
        inputs = [([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
                  ([], 1), ([[], [1], [1, 2, 3]], 3), ([[1, 1, 1]], 1),
                  ([[-1, 0, -1], [], [0, -1]], -1), ([[2], [3], [4]], 9)]
        for _ in range(25):
            matrix = [[rng.randrange(-4, 6) for _ in range(rng.randrange(0, 12))]
                      for _ in range(rng.randrange(0, 12))]
            inputs.append((matrix, rng.randrange(-4, 6)))
        return make(inputs)
    if task_id == "P091":
        inputs = ["Hello world", "The sky is blue. The sun is shining. I love this weather",
                  "", "I", "I.", "I am bored.", "I am bored!", "I am bored?",
                  "I am bored.I like this", "I am bored. I am bored?",
                  "i am bored. I am not.", "I'm bored. I think so!",
                  "I  am here.  I  am there.", "Have you ever gone skydiving before? I did it once and it was amazing.",
                  "I\tam here. I\nam there.", "Hello\nI am here.",
                  "Wait... I think so?! You do?I know!", "   I like this.   I", "I am here..."]
        sentences = ["I like this", "I think so", "I", "I'm unsure", "This is fine",
                     "You know it", "i am lower case", "I  double space"]
        for _ in range(20):
            inputs.append(" ".join(rng.choice(sentences) + rng.choice(".?!")
                                   for _ in range(rng.randrange(0, 10))))
        return make([[text] for text in inputs])
    if task_id == "P097":
        inputs = [(148, 412), (19, 28), (2020, 1851), (14, -15), (-6, -9),
                  (0, 99), (-10, -20), (-101, 23), (10**30 + 7, -(10**20 + 9))]
        inputs += [(rng.randrange(-10**9, 10**9), rng.randrange(-10**9, 10**9))
                   for _ in range(40)]
        return make(inputs)
    if task_id == "P108":
        inputs = [[], [-1, 11, -11], [1, 1, 2], [-1, -2, 0],
                  [12, 23, 34, -45, -56, 0], [-100, -101, -102, -109, -110],
                  [10, 100, 1000, -91, -19], [0, 0, 0]]
        inputs += [[rng.randrange(-100000, 100000) for _ in range(rng.randrange(0, 60))]
                   for _ in range(30)]
        return make([[values] for values in inputs])
    if task_id == "P117":
        inputs = [("Mary had a little lamb", 4), ("Mary had a little lamb", 3),
                  ("simple white space", 2), ("Hello world", 4), ("Uncle sam", 3),
                  ("", 0), ("   ", 0), ("a e i o u", 0), ("a  a   a", 0),
                  ("  Mary   had  a   little lamb  ", 3), ("rhythm yYy", 5),
                  ("BB ccc DdDd aEi", 2)]
        words = ["a", "I", "Mary", "little", "lamb", "Python", "programming",
                 "this", "is", "test", "string", "with", "multiple", "words",
                 "y", "rhythm", "AEIOU", "bcd", "Uncle", "sam"]
        for _ in range(25):
            text = (" " * rng.randrange(0, 4)).join(rng.choice(words)
                    for _ in range(rng.randrange(0, 45)))
            inputs.append((text, rng.randrange(0, 12)))
        return make(inputs)
    if task_id == "P122":
        inputs = [([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
                  ([-100, -89, -77, -55, 900, -44, -22, -11], 7),
                  ([-99, -88, -77, -66, -55, -44, -33, -22, -11], 5),
                  ([100, -100, 99, -99, 0, 1], 6), ([7], 1),
                  ([10**20, -(10**20), 50], 3)]
        for _ in range(30):
            values = [rng.randrange(-10000, 10000) for _ in range(rng.randrange(1, 100))]
            inputs.append((values, rng.randrange(1, len(values) + 1)))
        return make(inputs)
    if task_id == "P129":
        inputs = [([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3),
                  ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
                  ([[1, 2], [3, 4]], 8), ([[4, 3], [2, 1]], 7),
                  ([[2, 1], [4, 3]], 2)]
        for size, path_length in ((2, 15), (3, 2), (3, 12), (4, 1), (4, 17),
                                  (5, 9), (6, 20), (7, 13)):
            values = list(range(1, size * size + 1))
            rng.shuffle(values)
            grid = [values[row * size:(row + 1) * size] for row in range(size)]
            inputs.append((grid, path_length))
        return make(inputs)
    if task_id == "P140":
        inputs = ["Example", "Example 1", " Example 2", " Example   3",
                  "Hey    there!", "Mudasir Hanif ", "", " ", "  ", "   ", "    ",
                  "a  b   c    d     e", "   leading", "trailing   ",
                  "a\tb\nc", "a  b", "a   b", "a        b" , " " * 50]
        return make([[text] for text in inputs])
    if task_id == "P142":
        inputs = [[], [1, 2, 3], [-1, -5, 2, -1, -5], list(range(25)),
                  [0] * 20, [-3, 7, -2, 9, 4, -8, 1, 0, -5, 2, 6, -7, 3]]
        inputs += [[rng.randrange(-30, 31) for _ in range(rng.randrange(0, 60))]
                   for _ in range(30)]
        return make([[values] for values in inputs])
    if task_id == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
        inputs = [(first, second) for first in planets for second in planets]
        inputs += [("Pluto", "Mars"), ("Earth", "pluto"), ("earth", "Mars"),
                   ("", ""), ("Jupiter", "Neptune ")]
        return make(inputs)
    if task_id == "P150":
        numbers = list(range(-10, 151)) + [169, 171, 221, 223, 227, 229, 997, 1009,
                                           7919, 104729, 104730, 2147483646, 2147483647]
        return make([(number, ("prime", number), ["not prime", number]) for number in numbers])
    raise ValueError("unknown task")


def _pack(value):
    if isinstance(value, tuple):
        return {"__tuple__": [_pack(item) for item in value]}
    if isinstance(value, list):
        return [_pack(item) for item in value]
    return value


_WORKER = r'''
import copy
import json
import math
import os
import resource
import sys

resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def unpack(value):
    if isinstance(value, list):
        return [unpack(item) for item in value]
    if isinstance(value, dict) and set(value) == {"__tuple__"}:
        return tuple(unpack(item) for item in value["__tuple__"])
    return value


def same(actual, expected):
    if isinstance(expected, float):
        return (isinstance(actual, (int, float)) and not isinstance(actual, bool)
                and math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-12))
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, (list, tuple)):
        return len(actual) == len(expected) and all(
            same(left, right) for left, right in zip(actual, expected))
    try:
        return actual == expected
    except BaseException:
        return False


def report(ok, detail=""):
    sys.stdout.write(json.dumps({"ok": ok, "detail": detail}) + "\n")
    sys.stdout.flush()


try:
    request = json.load(sys.stdin)
    namespace = {"__name__": "__submission__"}
    with open(os.devnull, "w") as devnull:
        old_stdout, old_stderr = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = devnull, devnull
        try:
            exec(compile(request["code"], "<submission>", "exec"), namespace)
        finally:
            sys.stdout, sys.stderr = old_stdout, old_stderr
    function = namespace.get(request["function"])
    if not callable(function):
        report(False, "missing function")
        raise SystemExit(0)
    for index, (args, expected) in enumerate(request["cases"]):
        args = unpack(args)
        expected = unpack(expected)
        with open(os.devnull, "w") as devnull:
            old_stdout, old_stderr = sys.stdout, sys.stderr
            sys.stdout, sys.stderr = devnull, devnull
            try:
                actual = function(*copy.deepcopy(args))
            finally:
                sys.stdout, sys.stderr = old_stdout, old_stderr
        if not same(actual, expected):
            report(False, "case " + str(index))
            raise SystemExit(0)
    report(True)
except BaseException as error:
    try:
        report(False, type(error).__name__)
    except BaseException:
        pass
'''


def verify(task_id: str, code: str) -> str:
    try:
        if task_id not in TASK_FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        cases = _cases(task_id)
        request = {
            "code": code,
            "function": TASK_FUNCTIONS[task_id],
            "cases": [[_pack(args), _pack(expected)] for args, expected in cases],
        }
        process = subprocess.Popen(
            [sys.executable, "-I", "-c", _WORKER],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        try:
            stdout, _ = process.communicate(json.dumps(request), timeout=12)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                process.kill()
            process.communicate()
            return "FAIL"
        if process.returncode != 0:
            return "FAIL"
        try:
            result = json.loads(stdout)
        except (ValueError, TypeError):
            return "FAIL"
        return "PASS" if isinstance(result, dict) and result.get("ok") is True else "FAIL"
    except BaseException:
        return "FAIL"
