"""Deterministic, subprocess-isolated checks for the twenty supplied tasks.

Only verify() is the public interface.  No submission is executed or unpickled
in this process.  See DECISIONS.md for the input and comparison contracts.
"""

import collections
import itertools
import json
import math
import os
import pickle
import random
import signal
import subprocess
import sys
import tempfile


_TIMEOUT = 8.0
_MAX_OUTPUT = 8 * 1024 * 1024
_NAMES = {
    "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
    "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
    "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
    "P121": "solution", "P125": "split_words", "P131": "digits",
    "P132": "is_nested", "P160": "do_algebra",
}


def _cube(n):
    n = abs(n)
    low, high = 0, 1 << ((n.bit_length() + 2) // 3)
    while low <= high:
        mid = (low + high) // 2
        value = mid * mid * mid
        if value == n:
            return True
        if value < n:
            low = mid + 1
        else:
            high = mid - 1
    return False


def _three_primes(n):
    if n < 2:
        return False
    count, divisor = 0, 2
    while divisor * divisor <= n:
        while n % divisor == 0:
            count += 1
            n //= divisor
        divisor += 1
    return count + (n > 1) == 3


def _nested(s):
    # A balanced nested subsequence exists exactly when '[[]]' is a subsequence.
    matched = 0
    for char in s:
        if char == "[[]]"[matched]:
            matched += 1
            if matched == 4:
                return True
    return False


def _algebra(operators, operands):
    """Independent precedence parser; never evals submitted source or expressions."""
    position = 0

    def power():
        nonlocal position
        value = operands[position]
        position += 1
        if position <= len(operators) and operators[position - 1] == "**":
            value = value ** power()
        return value

    def product():
        value = power()
        while position <= len(operators) and operators[position - 1] in ("*", "//"):
            op = operators[position - 1]
            rhs = power()
            value = value * rhs if op == "*" else value // rhs
        return value

    value = product()
    while position <= len(operators):
        op = operators[position - 1]
        rhs = product()
        value = value + rhs if op == "+" else value - rhs
    return value


def _cases(task_id):
    rng = random.Random(70219 + int(task_id[1:]))
    cases = []

    def add(args, result):
        cases.append((args, result))

    if task_id == "P015":
        for n in list(range(-8, 101)) + [127, 255, 999, 2048]:
            add((n,), " ".join(map(str, range(n + 1))))

    elif task_id == "P019":
        words = "zero one two three four five six seven eight nine".split()
        rank = {word: i for i, word in enumerate(words)}
        samples = ["", " ", "   ", "three one five", " ".join(words[::-1])]
        samples += [" ".join(pair) for pair in itertools.product(words, repeat=2)]
        samples += ["five five zero zero nine", "  two   one  zero "]
        for _ in range(120):
            parts = rng.choices(words, k=rng.randrange(1, 101))
            samples.append(" " * rng.randrange(4) +
                           (" " * rng.randrange(1, 5)).join(parts) + " " * rng.randrange(4))
        for s in samples:
            add((s,), " ".join(sorted(s.split(), key=rank.__getitem__)))

    elif task_id == "P028":
        samples = [[], [""], ["", "", ""], ["a", "b", "c"],
                   ["a b", "\t", "\n", "\0", "é", "中文", "🙂"],
                   ["same"] * 200, ["a" * 5000, "", "b" * 5000]]
        alphabet = "ab Z\t\n\0é中🙂"
        for _ in range(140):
            samples.append(["".join(rng.choices(alphabet, k=rng.randrange(25)))
                            for _ in range(rng.randrange(40))])
        for items in samples:
            add((items,), "".join(items))

    elif task_id == "P035":
        samples = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
                   [-9], [-10, -3, -8], [0, 0], [10**100, 10**100 - 1],
                   [-10**100, -10**101], [0.25, 0.125, -0.5],
                   [""], ["9", "10", "2"], ["a", "Z", "é", "中"],
                   [[1], [1, 0], []], [(2, 1), (2, 0), (1, 9)]]
        for _ in range(160):
            samples.append([rng.randrange(-100000, 100001) for _ in range(rng.randrange(1, 90))])
        for _ in range(35):
            samples.append([rng.randrange(-1000, 1001) / 8 for _ in range(rng.randrange(1, 30))])
        for items in samples:
            add((items,), max(items))

    elif task_id == "P043":
        samples = [[], [0], [0, 0], [0, 1], [1, 1], [1, -1],
                   [1, 3, 5, 0], [1, 3, -2, 1], [1, 2, 3, 7],
                   [2, 4, -5, 3, 5, 7], [1], [10**100, -10**100]]
        for size in range(5):
            samples.extend(map(list, itertools.product(range(-2, 3), repeat=size)))
        for _ in range(100):
            samples.append([rng.randrange(-40, 41) for _ in range(rng.randrange(50))])
        for items in samples:
            expected = any(items[i] + items[j] == 0
                           for i in range(len(items)) for j in range(i + 1, len(items)))
            add((items,), expected)

    elif task_id == "P047":
        samples = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [0],
                   [2, 1], [-4, -1], [7, 7, 7, 7], [1, 1, 2, 100],
                   [10**30 + 1], [0.1, 0.2], [-2.5, 0.25, 4.125, 8.5]]
        for size in range(1, 6):
            samples.extend(map(list, itertools.product([-3, 0, 2], repeat=size)))
        for _ in range(130):
            samples.append([rng.randrange(-10000, 10001) / rng.choice([1, 2, 4, 10])
                            for _ in range(rng.randrange(1, 81))])
        for items in samples:
            ordered = sorted(items)
            middle = len(items) // 2
            expected = ordered[middle] if len(items) % 2 else (ordered[middle - 1] + ordered[middle]) / 2
            add((items,), expected)

    elif task_id == "P053":
        for x, y in itertools.product(range(-12, 13), repeat=2):
            add((x, y), x + y)
        for x, y in [(2, 3), (5, 7), (2**63 - 1, 1), (10**100, -10**100),
                     (10**100 + 1, 10**100 + 3), (-10**100, -1)]:
            add((x, y), x + y)
        for _ in range(80):
            x, y = rng.randrange(-10**18, 10**18), rng.randrange(-10**18, 10**18)
            add((x, y), x + y)

    elif task_id == "P055":
        values = [0, 1]
        for _ in range(2, 301):
            values.append(values[-1] + values[-2])
        for n in list(range(31)) + [32, 40, 50, 70, 100, 150, 200, 300]:
            add((n,), values[n])

    elif task_id == "P064":
        samples = ["abcde", "ACEDY", "y", "Y", "yy", "yYy", "rhythm", "sky",
                   "Yarrow", "YELLOW", "AEIOU", "aeiouy", "bcdfg", "syzygy"]
        for size in range(1, 5):
            samples += ["".join(chars) for chars in itertools.product("aByY", repeat=size)]
        for _ in range(140):
            samples.append("".join(rng.choices("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ",
                                               k=rng.randrange(1, 101))))
        for s in samples:
            expected = sum(c in "aeiouAEIOU" for c in s) + (s[-1] in "yY")
            add((s,), expected)

    elif task_id == "P075":
        for n in list(range(-20, 100)) + [-10000]:
            add((n,), _three_primes(n))

    elif task_id == "P077":
        samples = list(range(-1000, 1001))
        roots = list(range(-25, 26)) + [100, 999, 10000, 10**6, 2**20 + 1,
                                      2**53 - 1, 10**20, 10**40]
        for root in roots:
            for sign in (-1, 1):
                samples.extend(sign * root**3 + delta for delta in (-2, -1, 0, 1, 2))
        samples.extend(rng.randrange(-10**24, 10**24) for _ in range(150))
        for n in dict.fromkeys(samples):
            add((n,), _cube(n))

    elif task_id == "P095":
        keys = ["a", "A", "abc", "ABC", "aB", "", "123", "_", "a1", "A_",
                "é", "É", "ß", "中文", 0, 8, None, ("a",)]
        samples = [{}, {"a": "apple", "b": "banana"},
                   {"a": "apple", "A": "banana", "B": "banana"},
                   {"a": "apple", 8: "banana"},
                   {"Name": "John", "Age": "36", "City": "Houston"},
                   {"STATE": "NC", "ZIP": "12345"}]
        for size in (1, 2, 3):
            for group in itertools.combinations(keys, size):
                samples.append({key: i for i, key in enumerate(group)})
        samples += [{"lower": [1, None], "more": {"UPPER": 2}},
                    {"a b": 0, "c!": False}, {"A B": 0, "C!": []}]
        for mapping in samples:
            expected = bool(mapping) and (
                all(isinstance(k, str) and k.islower() for k in mapping) or
                all(isinstance(k, str) and k.isupper() for k in mapping))
            add((mapping,), expected)

    elif task_id == "P107":
        even = odd = 0
        for n in range(1, 1001):
            if str(n) == str(n)[::-1]:
                even += n % 2 == 0
                odd += n % 2 == 1
            add((n,), (even, odd))

    elif task_id == "P111":
        samples = ["", " ", "   ", "a b c", "a b b a", "a b c a b", "b b b b a",
                   "  a   b  a ", " ".join("abcdefghijklmnopqrstuvwxyz")]
        for size in range(6):
            samples += [" ".join(chars) for chars in itertools.product("abc", repeat=size)]
        for _ in range(120):
            samples.append((" " * rng.randrange(1, 4)).join(rng.choices(
                "abcdefghijklmnopqrstuvwxyz", k=rng.randrange(1, 201))))
        for s in samples:
            counts = collections.Counter(s.split())
            maximum = max(counts.values(), default=0)
            add((s,), {key: count for key, count in counts.items() if count == maximum})

    elif task_id == "P116":
        samples = [[], [0], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4],
                   [7, 8, 3, 16, 0, 1, 7, 8], list(range(128, -1, -1)),
                   [2**100, 2**100 - 1, 3, 0, 2**99, 2**100 + 1]]
        for size in range(5):
            samples.extend(map(list, itertools.product([0, 1, 2, 3, 7, 8], repeat=size)))
        for _ in range(130):
            samples.append([rng.randrange(2**rng.randrange(1, 80)) for _ in range(rng.randrange(70))])
        for items in samples:
            add((items,), sorted(items, key=lambda n: (n.bit_count(), n)))

    elif task_id == "P121":
        samples = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321],
                   [-3, -5, -7], [10**100 + 1, 0, -(10**90 + 1)]]
        for size in range(1, 6):
            samples.extend(map(list, itertools.product([-3, -2, 0, 1], repeat=size)))
        for _ in range(100):
            samples.append([rng.randrange(-1000, 1001) for _ in range(rng.randrange(1, 100))])
        for items in samples:
            add((items,), sum(n for i, n in enumerate(items) if i % 2 == 0 and n % 2 != 0))

    elif task_id == "P125":
        samples = ["Hello world!", "Hello,world!", "abcdef", "", " ", "\t", "\n",
                   "abc", "bdfhjlnprtvxz", "acegikmoqsuwy", "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
                   "abc123!", ",", ",a,,b,", "a, b", "a,b c,d", "a\tb", "a\nb",
                   " a ", "a\r\nb", "a\u00a0b", "a\u2003b", "éß中🙂b", "zZbB"]
        for size in range(4):
            samples += ["".join(chars) for chars in itertools.product("abZ, \t", repeat=size)]
        for _ in range(130):
            samples.append("".join(rng.choices("abcxyzABCXYZ012, !\t\n", k=rng.randrange(100))))
        for s in samples:
            if any(c.isspace() for c in s):
                expected = s.split()
            elif "," in s:
                expected = s.split(",")
            else:
                expected = sum(c in "bdfhjlnprtvxz" for c in s)
            add((s,), expected)

    elif task_id == "P131":
        samples = list(range(1, 2001)) + [10**100, 10**100 + 1, int("13579" * 30),
                                       int("24680" * 30), 101010, 909090, 333333, 235]
        for _ in range(120):
            samples.append(rng.randrange(1, 10**rng.randrange(1, 100)))
        for n in samples:
            odd = [int(c) for c in str(n) if int(c) % 2]
            add((n,), math.prod(odd) if odd else 0)

    elif task_id == "P132":
        samples = ["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[",
                   "[]" * 100, "]" * 100 + "[[" + "]" * 100, "[" * 500, "]" * 500]
        for size in range(11):
            samples += ["".join(chars) for chars in itertools.product("[]", repeat=size)]
        for _ in range(100):
            samples.append("".join(rng.choices("[]", k=rng.randrange(1, 201))))
        for s in samples:
            add((s,), _nested(s))

    elif task_id == "P160":
        operations = ["+", "-", "*", "//", "**"]
        for op in operations:
            for x, y in itertools.product(range(7), repeat=2):
                if op == "//" and y == 0:
                    continue
                add(([op], [x, y]), _algebra([op], [x, y]))
        for ops in itertools.product(operations, repeat=2):
            for args in itertools.product(range(4), repeat=3):
                try:
                    result = _algebra(ops, args)
                except ZeroDivisionError:
                    continue
                add((list(ops), list(args)), result)
        explicit = [(["+", "*", "-"], [2, 3, 4, 5]),
                    (["**", "**"], [2, 3, 2]),
                    (["//", "*"], [7, 3, 2]),
                    (["*", "//"], [7, 3, 2]),
                    (["-", "-"], [2, 4, 8]),
                    (["**"], [2, 200]),
                    (["//"], [10**80 + 17, 7]),
                    (["-", "//"], [1, 9, 2]),
                    (["+", "*", "**", "-", "//"], [3, 2, 4, 3, 11, 2])]
        for ops, args in explicit:
            add((ops, args), _algebra(ops, args))
        for _ in range(170):
            ops = rng.choices(["+", "-", "*", "//"], k=rng.randrange(1, 12))
            args = [rng.randrange(1, 21) for _ in range(len(ops) + 1)]
            add((ops, args), _algebra(ops, args))

    return cases


# The protocol uses trusted pickle only in the parent-to-child direction.
# Child-to-parent messages are bounded JSON, never pickle or Python source.
_WORKER = r'''
import copy
import json
import math
import numbers
import os
import pickle
import resource
import sys
import types

resource.setrlimit(resource.RLIMIT_CPU, (7, 8))
resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

protocol = os.dup(1)
null = os.open(os.devnull, os.O_RDWR)
for fd in (1, 2):
    os.dup2(null, fd)
os.close(null)

def encode(value, depth=0):
    if depth > 12:
        raise ValueError('result too deeply nested')
    if isinstance(value, bool):
        return ['bool', bool(value)]
    if isinstance(value, numbers.Integral):
        value = int(value)
        if value.bit_length() > 13000:
            raise ValueError('result too large')
        return ['int', str(value)]
    if isinstance(value, numbers.Real):
        value = float(value)
        if not math.isfinite(value):
            raise ValueError('nonfinite result')
        return ['float', value]
    if isinstance(value, str):
        if len(value) > 500000:
            raise ValueError('string too large')
        return ['str', str(value)]
    if isinstance(value, (list, tuple)):
        if len(value) > 10000:
            raise ValueError('sequence too large')
        return ['list' if isinstance(value, list) else 'tuple',
                [encode(item, depth + 1) for item in value]]
    if isinstance(value, dict):
        if len(value) > 10000:
            raise ValueError('dictionary too large')
        return ['dict', [[encode(k, depth + 1), encode(v, depth + 1)]
                         for k, v in value.items()]]
    raise TypeError('unsupported return type')

def run():
    code, name, cases = pickle.load(sys.stdin.buffer)
    module = types.ModuleType('__submission__')
    module.__file__ = '<submission>'
    sys.modules[module.__name__] = module
    exec(compile(code, '<submission>', 'exec'), module.__dict__)
    function = getattr(module, name, None)
    if not callable(function):
        raise TypeError('missing function')
    answers = []
    for args in cases:
        answers.append(encode(function(*copy.deepcopy(args))))
    return ['ok', answers]

try:
    message = run()
except BaseException:
    message = ['error']
try:
    data = json.dumps(message, ensure_ascii=True, allow_nan=False,
                      separators=(',', ':')).encode('ascii')
    if len(data) > 8 * 1024 * 1024:
        data = b'["error"]'
    with os.fdopen(protocol, 'wb', closefd=True) as channel:
        channel.write(data)
except BaseException:
    os._exit(1)
'''


def _decode(node, depth=0):
    if depth > 12 or type(node) is not list or len(node) != 2:
        raise ValueError("bad result")
    kind, value = node
    if kind == "bool" and type(value) is bool:
        return value
    if kind == "int" and type(value) is str and len(value) < 4000:
        return int(value)
    if kind == "float" and type(value) in (float, int) and math.isfinite(value):
        return float(value)
    if kind == "str" and type(value) is str:
        return value
    if kind in ("list", "tuple") and type(value) is list:
        values = [_decode(item, depth + 1) for item in value]
        return values if kind == "list" else tuple(values)
    if kind == "dict" and type(value) is list:
        result = {}
        for pair in value:
            if type(pair) is not list or len(pair) != 2:
                raise ValueError("bad dictionary")
            key, item = (_decode(part, depth + 1) for part in pair)
            if key in result:
                raise ValueError("duplicate dictionary key")
            result[key] = item
        return result
    raise ValueError("bad result type")


def _equal(actual, expected, median=False):
    if type(expected) is bool:
        return type(actual) is bool and actual == expected
    if type(expected) in (int, float):
        if type(actual) not in (int, float):
            return False
        if actual == expected:
            return True
        if median and type(expected) is float:
            return abs(actual - expected) <= max(1e-12, 4 * math.ulp(expected))
        return False
    if type(expected) in (list, tuple):
        return (type(actual) is type(expected) and len(actual) == len(expected) and
                all(_equal(a, b, median) for a, b in zip(actual, expected)))
    if type(expected) is dict:
        return (type(actual) is dict and actual.keys() == expected.keys() and
                all(_equal(actual[k], v, median) for k, v in expected.items()))
    return type(actual) is type(expected) and actual == expected


def _kill_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL, including FAIL for runner errors and timeouts."""
    process = None
    try:
        if type(task_id) is not str or task_id not in _NAMES or type(code) is not str:
            return "FAIL"
        if len(code) > 2 * 1024 * 1024:
            return "FAIL"
        cases = _cases(task_id)
        request = pickle.dumps((code, _NAMES[task_id], [args for args, _ in cases]), protocol=4)
        environment = os.environ.copy()
        environment.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                           NUMEXPR_NUM_THREADS="1")
        # The temporary cwd also prevents accidental candidate files from
        # cluttering the delivery directory. It is removed on every normal exit.
        with tempfile.TemporaryDirectory(prefix=".verifier-", dir=os.path.dirname(os.path.abspath(__file__))) as cwd:
            with tempfile.TemporaryFile(dir=cwd) as output:
                process = subprocess.Popen(
                    [sys.executable, "-I", "-c", _WORKER], stdin=subprocess.PIPE,
                    stdout=output, stderr=subprocess.DEVNULL, cwd=cwd,
                    start_new_session=True, env=environment,
                )
                try:
                    process.communicate(request, timeout=_TIMEOUT)
                finally:
                    _kill_group(process)
                    process.wait(timeout=1)
                if process.returncode != 0:
                    return "FAIL"
                output.seek(0)
                raw = output.read(_MAX_OUTPUT + 1)
                if len(raw) > _MAX_OUTPUT:
                    return "FAIL"
        message = json.loads(raw)
        if (type(message) is not list or len(message) != 2 or message[0] != "ok" or
                type(message[1]) is not list or len(message[1]) != len(cases)):
            return "FAIL"
        for encoded, (_, expected) in zip(message[1], cases):
            if not _equal(_decode(encoded), expected, median=task_id == "P047"):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
    finally:
        if process is not None:
            try:
                _kill_group(process)
                if process.poll() is None:
                    process.wait(timeout=1)
            except BaseException:
                pass
