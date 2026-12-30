"""Deterministic, subprocess-isolated grading for the twenty supplied tasks.

Only verify(task_id, code) is public. No third-party package is required by the
grader; submissions can import packages installed in the grading environment.
"""

import ast
from collections import Counter
from decimal import Decimal
from fractions import Fraction
import itertools
import json
import math
import os
import random
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import time


_NAMES = {
    "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
    "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
    "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
    "P121": "solution", "P125": "split_words", "P131": "digits",
    "P132": "is_nested", "P160": "do_algebra",
}
_WORDS = "zero one two three four five six seven eight nine".split()
_PER_CALL = 4.0
_TOTAL = 28.0
_MAX_FRAME = 16 * 1024 * 1024


def _cube(a):
    a = abs(a)
    lo, hi = 0, 1 << ((a.bit_length() + 2) // 3)
    while lo <= hi:
        mid = (lo + hi) // 2
        v = mid ** 3
        if v == a:
            return True
        if v < a:
            lo = mid + 1
        else:
            hi = mid - 1
    return False


def _nested(s):
    # Scan contiguous substrings; unmatched surrounding brackets are permitted.
    for start, char in enumerate(s):
        if char != "[":
            continue
        depth = peak = 0
        for end in range(start, len(s)):
            depth += 1 if s[end] == "[" else -1
            if depth < 0:
                break
            peak = max(peak, depth)
            if depth == 0 and peak >= 2:
                return True
    return False


def _algebra(operators, operands):
    # A bounded AST interpreter gives Python's precedence/associativity without
    # evaluating source supplied by a submission. Bounds only filter generated
    # tests; they are not a runtime restriction on candidate intermediate values.
    expression = str(operands[0]) + "".join(
        op + str(v) for op, v in zip(operators, operands[1:])
    )

    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return node.value
        if not isinstance(node, ast.BinOp):
            raise ValueError("invalid test expression")
        a, b = visit(node.left), visit(node.right)
        if isinstance(node.op, ast.Add):
            result = a + b
        elif isinstance(node.op, ast.Sub):
            result = a - b
        elif isinstance(node.op, ast.Mult):
            result = a * b
        elif isinstance(node.op, ast.FloorDiv):
            result = a // b
        elif isinstance(node.op, ast.Pow) and 0 <= b <= 32:
            result = a ** b
        else:
            raise ValueError("oversized generated exponent")
        if abs(result) > 10 ** 18:
            raise ValueError("oversized generated result")
        return result

    return visit(ast.parse(expression, mode="eval").body)


def _reference(task, *args):
    x = args[0]
    if task == "P015":
        return " ".join(map(str, range(x + 1)))
    if task == "P019":
        return " ".join(sorted(x.split(), key=_WORDS.index))
    if task == "P028":
        return "".join(x)
    if task == "P035":
        return max(x)
    if task == "P043":
        counts = Counter(x)
        return counts[0] >= 2 or any(v != 0 and -v in counts for v in counts)
    if task == "P047":
        values = sorted(x)
        m = len(values) // 2
        return values[m] if len(values) % 2 else (values[m - 1] + values[m]) / 2
    if task == "P053":
        return x + args[1]
    if task == "P055":
        a, b = 0, 1
        for _ in range(x):
            a, b = b, a + b
        return a
    if task == "P064":
        s = x.lower()
        return sum(c in "aeiou" for c in s) + int(s.endswith("y"))
    if task == "P075":
        if x < 2:
            return False
        factors, divisor = 0, 2
        while divisor * divisor <= x:
            while x % divisor == 0:
                factors += 1
                x //= divisor
            divisor += 1
        return factors + (x > 1) == 3
    if task == "P077":
        return _cube(x)
    if task == "P095":
        return bool(x) and (all(k.islower() for k in x) or all(k.isupper() for k in x))
    if task == "P107":
        palindromes = [v for v in range(1, x + 1) if str(v) == str(v)[::-1]]
        even = sum(v % 2 == 0 for v in palindromes)
        return even, len(palindromes) - even
    if task == "P111":
        counts = Counter(x.split())
        largest = max(counts.values(), default=0)
        return {k: v for k, v in counts.items() if v == largest}
    if task == "P116":
        return sorted(x, key=lambda v: (abs(v).bit_count(), v))
    if task == "P121":
        return sum(v for i, v in enumerate(x) if i % 2 == 0 and v % 2 != 0)
    if task == "P125":
        if any(c.isspace() for c in x):
            return x.split()
        if "," in x:
            return x.split(",")
        return sum(c in "bdfhjlnprtvxz" for c in x)
    if task == "P131":
        odd = [int(c) for c in str(x) if int(c) % 2]
        return math.prod(odd) if odd else 0
    if task == "P132":
        return _nested(x)
    if task == "P160":
        return _algebra(*args)
    raise ValueError("unknown task")


def _cases(task):
    """Fresh deterministic inputs. Parent-owned expected results never cross IPC."""
    rng = random.Random(0x51A7 + int(task[1:]))
    arguments = []

    def one(value):
        arguments.append((value,))

    def many(values):
        for value in values:
            one(value)

    if task == "P015":
        many([0, 5, 1, 1_000_000, 9, 10, 11, 99, 100, 101, 999, 1000, 9999])
        many(rng.randrange(0, 4000) for _ in range(25))
    elif task == "P019":
        many(["", "three one five", "two two three three four five six",
              " ".join(_WORDS[::-1]), "zero", "nine nine zero zero"])
        many(_WORDS)
        for _ in range(100):
            one(" ".join(rng.choices(_WORDS, k=rng.randrange(0, 150))))
    elif task == "P028":
        many([[], [""], ["", "", ""], ["a", "b", "c"], [" a ", "\n", "\t"],
              ["é", "漢字", "🙂", "e\u0301", "\x00"], ["abc", "", "def"],
              ["x" * 10000, "y" * 10000], ["abc"] * 2000])
        alphabet = "ab XYZ09\n\t\x00é漢🙂"
        for _ in range(100):
            one(["".join(rng.choices(alphabet, k=rng.randrange(25)))
                 for _ in range(rng.randrange(40))])
    elif task in ("P035", "P047"):
        many([[1], [0], [-4], [-9, -1, -7], [1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
              [3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1, 4], [-4, -1],
              [0, 0, 0, 0], [8, 2, 8, 2, 8], [3.0], [1.25, 3.75],
              [-2.9, -2.1, -3.4], [1, 1.5, 2, 2.5], [1e-5, -1e-5, 3e-5]])
        many([list(range(501)), list(range(500, -1, -1))])
        for _ in range(120):
            one([rng.randrange(-100000, 100001) for _ in range(rng.randrange(1, 180))])
        for _ in range(230 if task == "P035" else 150):
            one([rng.randrange(-1000000, 1000001) / 128
                 for _ in range(rng.randrange(1, 130))])
    elif task == "P043":
        many([[], [1], [0], [0, 0], [1, 3, 5, 0], [1, 3, -2, 1],
              [1, 2, 3, 7], [2, 4, -5, 3, 5, 7], [1, 1], [-1, -1],
              [-10 ** 20, 7, 10 ** 20], [0, 1, 2, 0], list(range(1, 401))])
        for size in range(5):
            many(list(v) for v in itertools.product([-2, -1, 0, 1, 2], repeat=size))
        for _ in range(100):
            values = rng.sample(range(1, 10000), rng.randrange(1, 100))
            if rng.randrange(2):
                values.append(-rng.choice(values))
            rng.shuffle(values)
            one(values)
    elif task == "P053":
        arguments.extend([(2, 3), (5, 7), (0, 0), (-1, 1), (True, True),
                          (False, True), (True, -1), (10 ** 29, 10 ** 29 - 1),
                          (-10 ** 29, 10 ** 29), (2 ** 64, 1)])
        arguments.extend(itertools.product(range(-5, 6), repeat=2))
        for _ in range(160):
            arguments.append((rng.randrange(-10 ** 29, 10 ** 29 + 1),
                              rng.randrange(-10 ** 29, 10 ** 29 + 1)))
    elif task == "P055":
        many([0, False, True, 1, 10, 86, 71, 78])
        many(range(87))
        many([86, 0, 2, 85, 1])
    elif task == "P064":
        many(["", "abcde", "ACEDY", "y", "Y", "yy", "YY", "YyY", "Yba",
              "AEIOU", "aeiou", "bcdfg", "rhythm", "syzygy", "May", "yellow"])
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        many(alphabet)
        for _ in range(180):
            s = "".join(rng.choices(alphabet, k=rng.randrange(1, 400)))
            one(s + rng.choice(["", "y", "Y"]))
    elif task == "P075":
        many([30, 8, 12, 18, 20, 45, 98, 99, 0, -8, 1, 2, 4, 16, 64])
        many(range(-102, 100))
    elif task == "P077":
        many([0, 1, -1, 2, 64, 180, 464158883 ** 3, 464158883 ** 3 - 1,
              464158883 ** 3 + 1, 10 ** 26 - 1])
        many(range(3, 251))
        roots = [3, 4, 9, 10, 99, 100, 999, 10000, 1000000, 100000000]
        roots += [rng.randrange(2, 464158884) for _ in range(45)]
        for root in roots:
            many([root ** 3 - 1, root ** 3, root ** 3 + 1])
        many([-8, -27, -64, -2, -7, -9, -26, -28, -10 ** 26 + 1])
        for _ in range(60):
            root = rng.randrange(2, 464158884)
            one(-(root ** 3 + rng.choice([-1, 0, 0, 1])))
    elif task == "P095":
        many([{}, {"a": "apple", "b": "banana"}, {"a": 0, "A": 1, "B": 2},
              {"Name": "John", "Age": "36", "City": "Houston"},
              {"STATE": "NC", "ZIP": "12345"}, {"1": 0}, {"2019": 0},
              {"8": 1}, {"": None}, {"p": 1, "5": 2, "a": 3},
              {"a1": 0, "b": 9}, {"first_name": 0, "or$50,00ange": False},
              {"A_1": None, "B!": 2}, {"Ab": 1}, {"_": 1}])
        keys = ["a", "b", "A", "B", "aB", "a1", "B_2", "", "5", "_", "name", "NAME"]
        for size in (1, 2, 3):
            for group in itertools.combinations(keys, size):
                one({k: i for i, k in enumerate(group)})
    elif task == "P107":
        many([3, 12, 1, 9, 10, 11, 22, 99, 100, 101, 999, 1000])
        many(range(1, 1001))
    elif task == "P111":
        many(["", "a b c", "a b b a", "a b c a b", "b b b b a", "a  b ",
              " a", " p r", "h  i j j   k l  m  o o  ", "a a b b c", "z"])
        for _ in range(180):
            letters = rng.choices("abcdefghijklmnopqrstuvwxyz", k=rng.randrange(1, 250))
            one(" " * rng.randrange(4) + "".join(c + " " * rng.randrange(1, 5)
                for c in letters[:-1]) + letters[-1] + " " * rng.randrange(4))
    elif task == "P116":
        many([[1, 5, 2, 3, 4], [1, 0, 2, 3, 4], [-2, -3, -4, -5, -6],
              [], [0], [7, 8, 3, 4, 1, 2], [3, 3, 0, 1, 0, 1],
              [1023, 1024, 1025, 511, 512], list(range(255, -1, -1))])
        for _ in range(160):
            one([rng.randrange(0, 100001) for _ in range(rng.randrange(180))])
    elif task == "P121":
        many([[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321],
              [1], [2], [0], [-1], [-3, 9, -5, 2, 7], [2, 3, 4, 5]])
        for size in range(1, 5):
            many(list(v) for v in itertools.product([-3, -2, 0, 1, 2], repeat=size))
        for _ in range(100):
            one([rng.randrange(-10000, 10001) for _ in range(rng.randrange(1, 200))])
    elif task == "P125":
        many(["Hello world!", "Hello,world!", "abcdef", "", "a", "b", "z", "Z",
              "abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
              "bBddff", "123!?", " a  b ", "\na\nb\n", "a,b c,d", "a,b\nc,d",
              "hello,world,again", "word ", " word", "a\n\nb"])
        for _ in range(60):
            words = ["".join(rng.choices("abcdeXYZ09!", k=rng.randrange(1, 16)))
                     for _ in range(rng.randrange(2, 15))]
            one(",".join(words))
            one(" " * rng.randrange(3) + rng.choice([" ", "  ", "\n", " \n "]).join(words)
                + " " * rng.randrange(3))
            one("".join(rng.choices("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ09!?",
                                   k=rng.randrange(100))))
    elif task == "P131":
        many([1, 4, 235, 2, 10, 111, 13579, 909, 24680, 1002, 97531, 999,
              10 ** 24 + 9, int("9" * 24), int("24680" * 5)])
        many(range(1, 301))
        for _ in range(150):
            one(rng.randrange(1, 10 ** rng.randrange(1, 26)))
    elif task == "P132":
        many(["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[",
              "[][][]", "[[][][", "", "[" * 234 + "]" * 235,
              "]" * 100 + "[]" * 134 + "[" * 101])
        for size in range(9):
            many("".join(v) for v in itertools.product("[]", repeat=size)
                 if "".join(v) != "[][]]")  # explicitly excluded by owner
        for _ in range(70):
            size = rng.randrange(301, 470)
            one("".join(rng.choices("[]", k=size)))
            left = rng.randrange(size // 3)
            pairs = rng.randrange((size - left) // 2)
            one("]" * left + "[]" * pairs + "[" * (size - left - 2 * pairs))
        many(["[" * 469, "]" * 469, "[]" * 234, "[" + "[]" * 233 + "["])
    elif task == "P160":
        arguments.extend([
            (["+", "*", "-"], [2, 3, 4, 5]), (["**", "**"], [2, 3, 2]),
            (["-", "-"], [20, 3, 2]), (["//", "*"], [8, 3, 3]),
            (["*", "//"], [8, 3, 5]), (["//", "//"], [20, 3, 2]),
            (["+", "**", "*"], [2, 3, 2, 4]), (["**"], [0, 0]),
            (["**", "**"], [0, 0, 0]), (["-", "*"], [1, 3, 4]),
            (["//", "**"], [30, 2, 3]), (["**", "//"], [3, 4, 5]),
            (["+"], [12345, 67890]), (["*"], [123, 456]),
        ])
        ops = ["+", "-", "*", "//", "**"]
        for op in ops:
            for a in range(7):
                for b in range(7):
                    if op != "//" or b != 0:
                        arguments.append(([op], [a, b]))
        count = 0
        while count < 300:
            operators = rng.choices(ops, k=rng.randrange(2, 7))
            operands = [rng.randrange(0, 10) for _ in range(len(operators) + 1)]
            try:
                _algebra(operators, operands)
            except (ZeroDivisionError, ValueError, OverflowError):
                continue
            arguments.append((operators, operands))
            count += 1
    else:
        raise ValueError("unknown task")
    return [(args, _reference(task, *args)) for args in arguments]


# The child receives code and one input at a time, never expected answers.
# A private socket carries typed JSON values; stdout/stderr go to /dev/null.
_RUNNER = r'''
import collections
import decimal
import fractions
import json
import os
import resource
import socket
import struct
import sys

LIMIT = 16 * 1024 * 1024
resource.setrlimit(resource.RLIMIT_AS, (1024 ** 3, 1024 ** 3))
resource.setrlimit(resource.RLIMIT_CPU, (26, 26))
resource.setrlimit(resource.RLIMIT_FSIZE, (1024 ** 2, 1024 ** 2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
channel = socket.socket(fileno=int(sys.argv[1]))

def exact(n):
    parts = []
    while n:
        data = channel.recv(min(n, 65536))
        if not data:
            raise EOFError()
        parts.append(data)
        n -= len(data)
    return b''.join(parts)

def receive():
    size = struct.unpack('!I', exact(4))[0]
    if size > LIMIT:
        raise ValueError('oversized request')
    return json.loads(exact(size))

def send(value):
    raw = json.dumps(value, ensure_ascii=True, allow_nan=False,
                     separators=(',', ':')).encode('utf-8')
    if len(raw) > LIMIT:
        raise ValueError('oversized response')
    channel.sendall(struct.pack('!I', len(raw)) + raw)

def encode(value, depth=0, budget=None):
    if budget is None:
        budget = [200000]
    budget[0] -= 1
    if depth > 100 or budget[0] < 0:
        raise ValueError('oversized result')
    t = type(value)
    if value is None or t in (str, bool, int, float):
        return ['atom', value]
    if t is complex:
        return ['complex', value.real, value.imag]
    if t is decimal.Decimal:
        return ['decimal', str(value)]
    if t is fractions.Fraction:
        return ['fraction', value.numerator, value.denominator]
    # Numpy is optional. Import only when the submission has already used it.
    np = sys.modules.get('numpy')
    if np is not None and isinstance(value, np.generic):
        if isinstance(value, np.bool_):
            return ['atom', bool(value)]
        if isinstance(value, np.integer):
            return ['atom', int(value)]
        if isinstance(value, np.floating):
            return ['atom', float(value)]
        if isinstance(value, np.complexfloating):
            return ['complex', float(value.real), float(value.imag)]
        if isinstance(value, np.str_):
            return ['atom', str(value)]
    # Normalize ordinary containers, including Counter/defaultdict/namedtuple.
    # Their user-defined equality methods are never run by the trusted parent.
    if isinstance(value, (list, tuple)):
        kind = 'list' if isinstance(value, list) else 'tuple'
        return [kind, [encode(v, depth + 1, budget) for v in value]]
    if isinstance(value, dict):
        return ['dict', [[encode(k, depth + 1, budget), encode(v, depth + 1, budget)]
                         for k, v in value.items()]]
    if isinstance(value, (bool, int, float, str)):
        # Builtin scalar subclasses are compared using their underlying value.
        for base in (bool, int, float, str):
            if isinstance(value, base):
                return ['atom', base(value)]
    raise TypeError('unsupported result object')

try:
    request = receive()
    namespace = {'__name__': '__main__'}
    exec(compile(request['code'], '<submission>', 'exec'), namespace)
    function = namespace.get(request['name'])
    if not callable(function):
        raise TypeError('missing function')
    send(['ready'])
    while True:
        arguments = receive()
        result = function(*arguments)
        send(['result', encode(result)])
except BaseException:
    # EOF, SystemExit, syntax/import/runtime errors all terminate the worker.
    os._exit(1)
'''


def _decode(node, depth=0):
    """Decode data only; never unpickle objects or execute candidate equality."""
    if depth > 100 or type(node) is not list or not node or type(node[0]) is not str:
        raise ValueError("malformed result")
    kind = node[0]
    if kind == "atom" and len(node) == 2 and type(node[1]) in (type(None), str, bool, int, float):
        return node[1]
    if kind in ("tuple", "list") and len(node) == 2 and type(node[1]) is list:
        values = [_decode(v, depth + 1) for v in node[1]]
        return tuple(values) if kind == "tuple" else values
    if kind == "dict" and len(node) == 2 and type(node[1]) is list:
        result = {}
        for pair in node[1]:
            if type(pair) is not list or len(pair) != 2:
                raise ValueError("malformed dictionary")
            result[_decode(pair[0], depth + 1)] = _decode(pair[1], depth + 1)
        return result
    if kind == "complex" and len(node) == 3 and all(type(v) in (int, float) for v in node[1:]):
        return complex(node[1], node[2])
    if kind == "decimal" and len(node) == 2 and type(node[1]) is str and len(node[1]) < 10000:
        return Decimal(node[1])
    if kind == "fraction" and len(node) == 3 and all(type(v) is int for v in node[1:]):
        return Fraction(node[1], node[2])
    raise ValueError("unsupported result")


def _equal(actual, expected):
    if actual == expected:
        return True
    if type(expected) is float:
        try:
            if type(actual) is Decimal:
                return abs(actual - Decimal.from_float(expected)) <= Decimal("0.000001")
            return abs(actual - expected) <= 1e-6
        except (TypeError, ValueError, ArithmeticError):
            return False
    return False


def _exchange(channel, request, deadline):
    raw = json.dumps(request, ensure_ascii=True, allow_nan=False,
                     separators=(",", ":")).encode("utf-8")
    if len(raw) > _MAX_FRAME:
        raise ValueError("oversized submission/request")

    def remaining():
        seconds = deadline - time.monotonic()
        if seconds <= 0:
            raise TimeoutError()
        channel.settimeout(seconds)

    def exact(n):
        parts = []
        while n:
            remaining()
            part = channel.recv(min(n, 65536))
            if not part:
                raise EOFError()
            parts.append(part)
            n -= len(part)
        return b"".join(parts)

    remaining()
    channel.sendall(struct.pack("!I", len(raw)) + raw)
    size = struct.unpack("!I", exact(4))[0]
    if size > _MAX_FRAME:
        raise ValueError("oversized result")
    response = json.loads(exact(size))
    remaining()
    return response


def verify(task_id: str, code: str) -> str:
    """Return PASS iff the raw submitted program passes this task's test suite.

    Invalid requests, exceptions, hangs, protocol errors and resource exhaustion
    return FAIL. Each invocation uses a fresh interpreter and private workspace.
    """
    worker = parent = child = temporary = None
    deadline = time.monotonic() + _TOTAL
    try:
        if (type(task_id) is not str or task_id not in _NAMES
                or type(code) is not str or len(code) > _MAX_FRAME):
            return "FAIL"
        cases = _cases(task_id)
        base = os.path.dirname(os.path.abspath(__file__))
        temporary = tempfile.TemporaryDirectory(prefix=".verifier-", dir=base)
        parent, child = socket.socketpair()
        environment = os.environ.copy()
        for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            environment[name] = "1"
        worker = subprocess.Popen(
            [sys.executable, "-I", "-B", "-c", _RUNNER, str(child.fileno())],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            pass_fds=(child.fileno(),), start_new_session=True,
            cwd=temporary.name, env=environment,
        )
        child.close()
        child = None
        ready = _exchange(parent, {"code": code, "name": _NAMES[task_id]},
                          min(deadline, time.monotonic() + _PER_CALL))
        if ready != ["ready"]:
            return "FAIL"
        for arguments, expected in cases:
            response = _exchange(parent, arguments, min(deadline, time.monotonic() + _PER_CALL))
            if type(response) is not list or len(response) != 2 or response[0] != "result":
                return "FAIL"
            if not _equal(_decode(response[1]), expected):
                return "FAIL"
            if time.monotonic() >= deadline:
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
    finally:
        # Always kill the entire original process group, even after early failure.
        if worker is not None:
            try:
                os.killpg(worker.pid, signal.SIGKILL)
            except BaseException:
                pass
            try:
                worker.wait(timeout=0.5)
            except BaseException:
                pass
        for channel in (parent, child):
            if channel is not None:
                try:
                    channel.close()
                except BaseException:
                    pass
        if temporary is not None:
            try:
                temporary.cleanup()
            except BaseException:
                pass
