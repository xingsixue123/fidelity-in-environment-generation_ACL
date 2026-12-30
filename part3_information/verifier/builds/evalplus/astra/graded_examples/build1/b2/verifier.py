"""Deterministic, subprocess-based graders for the twenty supplied tasks.

Only the standard library is needed. Import this file and call verify(id, source).
The submission never executes in this process; expected answers stay here too.
See DECISIONS.md for input domains and resolution of statement ambiguities.
"""

import collections
import functools
import itertools
import json
import math
import os
import random
import signal
import subprocess
import sys
import tempfile


_NAMES = {
    "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
    "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
    "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
    "P121": "solution", "P125": "split_words", "P131": "digits",
    "P132": "is_nested", "P160": "do_algebra",
}
_WALL_SECONDS = 12
_MAX_RESULT_BYTES = 4 * 1024 * 1024
_MAX_SOURCE_BYTES = 1024 * 1024


def _pack(value):
    """JSON with explicit containers, including dictionaries with non-string keys."""
    if value is None or type(value) in (bool, int, float, str):
        return value
    if type(value) is dict:
        return {"dict": [[_pack(k), _pack(v)] for k, v in value.items()]}
    if type(value) is list:
        return {"list": [_pack(v) for v in value]}
    if type(value) is tuple:
        return {"tuple": [_pack(v) for v in value]}
    raise TypeError("unsupported test data")


def _unpack(value, depth=0):
    if depth > 64:
        raise ValueError("excessive nesting")
    if value is None or type(value) in (bool, int, float, str):
        return value
    if type(value) is not dict or len(value) != 1:
        raise ValueError("invalid result encoding")
    kind, items = next(iter(value.items()))
    if type(items) is not list:
        raise ValueError("invalid container")
    if kind == "dict":
        return {_unpack(k, depth + 1): _unpack(v, depth + 1) for k, v in items}
    if kind == "list":
        return [_unpack(v, depth + 1) for v in items]
    if kind == "tuple":
        return tuple(_unpack(v, depth + 1) for v in items)
    raise ValueError("invalid container kind")


# This is a standalone child program, not an import of the grader. In particular,
# it has neither the answer functions nor the expected answers in its namespace.
_RUNNER = r'''
import json
import math
import numbers
import os
import resource
import signal
import sys
import types

die = os._exit
write = os.write
out_fd = int(sys.argv[1])
resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2, 4 * 1024**2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))

def expired(signum, frame):
    die(124)

def arm():
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, 4.0)

def unpack(value):
    if type(value) is not dict:
        return value
    if 'dict' in value:
        return {unpack(k): unpack(v) for k, v in value['dict']}
    if 'list' in value:
        return [unpack(v) for v in value['list']]
    return tuple(unpack(v) for v in value['tuple'])

def pack(value, budget, depth=0):
    budget[0] -= 1
    if budget[0] < 0 or depth > 48:
        raise ValueError('result too large')
    if value is None or type(value) is bool:
        return value
    if isinstance(value, str):
        if len(value) > 250000:
            raise ValueError('string too large')
        return str(value)
    if isinstance(value, numbers.Integral):
        if int(value).bit_length() > 12000:
            raise ValueError('integer too large')
        return int(value)
    if isinstance(value, numbers.Real):
        value = float(value)
        if not math.isfinite(value):
            raise ValueError('non-finite result')
        return value
    if isinstance(value, (list, tuple)):
        key = 'list' if isinstance(value, list) else 'tuple'
        return {key: [pack(v, budget, depth + 1) for v in value]}
    if isinstance(value, dict):
        return {'dict': [[pack(k, budget, depth + 1), pack(v, budget, depth + 1)]
                         for k, v in value.items()]}
    # NumPy scalar bools are not numbers.Integral. Scalar .item() also supports
    # other NumPy number types; arrays are not accepted as list/tuple results.
    if type(value).__module__.split('.')[0] == 'numpy' and getattr(value, 'ndim', -1) == 0:
        return pack(value.item(), budget, depth + 1)
    raise TypeError('unsupported return type')

try:
    arm()
    payload = json.load(sys.stdin)
    module = types.ModuleType('__submission__')
    module.__file__ = os.path.abspath('submission.py')
    sys.modules[module.__name__] = module
    # Do not inherit future annotations or inject typing.List, numpy, etc.
    program = compile(payload['code'], module.__file__, 'exec', dont_inherit=True)
    exec(program, module.__dict__)
    function = module.__dict__[payload['name']]
    if not callable(function):
        die(1)
    answers = []
    for case in payload['cases']:
        arm()
        args = unpack(case)
        result = function(*args)
        answers.append(pack(result, [100000]))
    arm()
    encoded = json.dumps(answers, ensure_ascii=True, allow_nan=False,
                         separators=(',', ':')).encode('ascii')
    if len(encoded) > 4 * 1024**2:
        die(1)
    offset = 0
    while offset < len(encoded):
        offset += write(out_fd, encoded[offset:])
    die(0)
except BaseException:
    die(1)
'''


def _cube(n):
    n = abs(n)
    lo, hi = 0, 1 << ((n.bit_length() + 2) // 3)
    while lo <= hi:
        mid = (lo + hi) // 2
        value = mid * mid * mid
        if value == n:
            return True
        if value < n:
            lo = mid + 1
        else:
            hi = mid - 1
    return False


def _nested(s):
    # A frame records whether its opening bracket already contains a closed pair.
    # An unmatched outer prefix/suffix must not invalidate a nested inner region.
    frames = []
    for char in s:
        if char == "[":
            frames.append(False)
        elif frames:
            contains_pair = frames.pop()
            if contains_pair:
                return True
            if frames:
                frames[-1] = True
    return False


def _algebra(operators, operands):
    """Precedence parser independent of submitted eval-based implementations.

    The bounds only filter generated cases; tests never contain infeasible powers
    or undefined division. Exponentiation is right associative.
    """
    precedence = {"+": 1, "-": 1, "*": 2, "//": 2, "**": 3}
    position = 0

    def expression(minimum):
        nonlocal position
        value = operands[position]
        position += 1
        while position <= len(operators):
            op = operators[position - 1]
            priority = precedence[op]
            if priority < minimum:
                break
            rhs = expression(priority if op == "**" else priority + 1)
            if op == "+":
                value += rhs
            elif op == "-":
                value -= rhs
            elif op == "*":
                value *= rhs
            elif op == "//":
                value //= rhs
            else:
                if rhs < 0 or rhs > 256:
                    raise ValueError("power outside test budget")
                value **= rhs
            if value.bit_length() > 1024:
                raise ValueError("expression outside test budget")
        return value

    return expression(1)


@functools.lru_cache(maxsize=20)
def _suite(task_id):
    """Return (argument tuples, answers), deterministically and without user code."""
    rng = random.Random(914773 + int(task_id[1:]))
    cases, answers = [], []

    def put(args, expected):
        cases.append(args)
        answers.append(expected)

    def unary(values, oracle):
        for value in values:
            put((value,), oracle(value))

    if task_id == "P015":
        values = [0, 3, 5, 1, 2, 9, 10, 11, 99, 100, 101, 255, 500]
        values += list(range(65)) + [rng.randrange(501) for _ in range(45)]
        unary(values, lambda n: " ".join(map(str, range(n + 1))))

    elif task_id == "P019":
        words = "zero one two three four five six seven eight nine".split()
        rank = {word: i for i, word in enumerate(words)}
        values = ["", "three one five", "two two three three four five six",
                  " ".join(reversed(words)), "eight seven eight seven"] + words
        values += [a + " " + b for a in words for b in words]
        for _ in range(100):
            tokens = rng.choices(words, k=rng.randrange(1, 90))
            sep = rng.choice([" ", "  ", "   "])
            values.append(rng.choice(["", " "]) + sep.join(tokens) + rng.choice(["", "  "]))
        unary(values, lambda s: " ".join(sorted(s.split(), key=rank.__getitem__)))

    elif task_id == "P028":
        values = [[], [""], ["", "", ""], ["a", "b", "c"], ["ab", "c", "de"],
                  [" a ", "\n", "\t", "\x00"], ["é", "中", "🙂", "e\u0301"],
                  ["b", "a", "b"], ["a" * 2000, "", "z" * 1000], ["xy"] * 500]
        alphabet = "abCD09 \t\n\x00é中🙂"
        for _ in range(100):
            values.append(["".join(rng.choices(alphabet, k=rng.randrange(25)))
                           for _ in range(rng.randrange(25))])
        unary(values, "".join)

    elif task_id == "P035":
        values = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
                  [-1, -2, -3, -4, -5], [-99], [0], [7, 7],
                  [1, 3, 3, 5, 6, 6, 6, 8, 8, 9, 9, 9, 9, 10, 10, 10,
                   12, 12, 13, 13, 13, 13, 13, 14, 14, 15, 15, 15, 17, 17, 18, 19, 20],
                  [-10**60, -10**50], [10**60, 2, 10**60 - 1],
                  [0.125, -0.25, 0.0625], [-5.5, -5.25, -5.75],
                  list(range(128)), list(range(128, -1, -1)), [3] * 80]
        for _ in range(120):
            values.append([rng.randrange(-10000, 10001) for _ in range(rng.randrange(1, 100))])
        unary(values, max)

    elif task_id == "P043":
        values = ["", [], [0], [0, 0], [1], [1, 3, 5, 0], [1, 3, -2, 1],
                  [1, 2, 3, 7], [2, 4, -5, 3, 5, 7], [2, 2], [1, -1],
                  [10**50, -(10**50)], list(range(1, 201))]
        for length in range(5):
            values.extend(list(v) for v in itertools.product([-2, -1, 0, 1, 2], repeat=length))
        for _ in range(100):
            value = [rng.randrange(-100, 101) for _ in range(rng.randrange(50))]
            values.append(value)
        unary(values, lambda v: any(v[i] + v[j] == 0 for i in range(len(v))
                                   for j in range(i + 1, len(v))))

    elif task_id == "P047":
        def median(v):
            ordered = sorted(v)
            mid = len(v) // 2
            return ordered[mid] if len(v) % 2 else (ordered[mid - 1] + ordered[mid]) / 2
        values = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [9], [-7],
                  [1, 2], [-2, -1], [0, 0], [100, 1, 2, 3], [2, 2, 8, 8],
                  [1.25, 2.75], [-1.5, -0.25, 0.5], [0.1, 0.2, 0.3, 0.4]]
        for length in range(1, 6):
            values.extend(list(v) for v in itertools.product([-2, 0, 3], repeat=length))
        for length in range(1, 101):
            values.append([rng.randrange(-10000, 10001) for _ in range(length)])
        unary(values, median)

    elif task_id == "P053":
        for x in range(-12, 13):
            for y in range(-12, 13):
                put((x, y), x + y)
        numbers = [0, 1, -1, 2**31, -(2**31), 2**63, -(2**63), 10**60, -(10**60)]
        for x in numbers:
            for y in numbers:
                put((x, y), x + y)
        for _ in range(100):
            x, y = rng.randrange(-10**20, 10**20), rng.randrange(-10**20, 10**20)
            put((x, y), x + y)

    elif task_id == "P055":
        lookup = [0, 1]
        for _ in range(499):
            lookup.append(lookup[-1] + lookup[-2])
        values = [0, 1, 2, 10, 8, 63] + list(range(31))
        values += [32, 40, 50, 64, 70, 71, 78, 79, 92, 93, 100, 128, 200, 300, 500]
        values += [rng.randrange(200) for _ in range(30)]
        unary(values, lookup.__getitem__)

    elif task_id == "P064":
        values = ["", "abcde", "ACEDY", "why", "WHY", "y", "Y", "yy", "YYY",
                  "yellow", "YELLOW", "yoyo", "rhythm", "sky", "syzygy", "boy",
                  "aeiou", "AEIOU", "aeyea", "yabY", "bcdfg", "a" * 1000]
        values += list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")
        for _ in range(160):
            values.append("".join(rng.choices("aeiouyAEIOUYbcdfghjklmn", k=rng.randrange(100))))
        unary(values, lambda s: sum(c in "aeiou" for c in s.lower()) + int(s.lower().endswith("y")))

    elif task_id == "P075":
        primes = [n for n in range(2, 100) if all(n % d for d in range(2, math.isqrt(n) + 1))]
        products = {a * b * c for a in primes for b in primes for c in primes if a * b * c < 100}
        unary([30, -98, 8, 12, 27, 0, 1] + list(range(-100, 100)) + [-10**6, -10**9],
              lambda n: n in products)

    elif task_id == "P077":
        values = [1, 2, -1, 64, 0, 180, 987654321, 99999999999999999999999999]
        values += list(range(-150, 151))
        roots = [2, 3, 4, 5, 9, 10, 17, 99, 100, 101, 999, 1000, 10000,
                 10**6, 10**8, 464158883, 10**9]
        roots += [rng.randrange(2, 10**9) for _ in range(40)]
        for root in roots:
            for delta in [-2, -1, 0, 1, 2]:
                values += [root**3 + delta, -(root**3 + delta)]
        unary(values, _cube)

    elif task_id == "P095":
        key_groups = [[], ["a", "b"], ["STATE", "ZIP"], ["Name", "Age"],
                      ["p", "5", "a"], ["p", "A", "B"], ["a", 8],
                      ["a", ""], [""], ["123"], ["!?"], ["中文"],
                      ["a1", "b_"], ["A1", "B_"], ["é", "à"], ["É", "À"],
                      ["ß", "ω"], ["Ω", "É"], ["a", None], ["A", (1, 2)],
                      [False], [3.5], ["UPPER", "lower"]]
        pool = ["a", "abc", "b2", "A", "ABC", "B2", "Mixed", "", "2", "!", 3, None]
        for a in pool:
            for b in pool:
                key_groups.append([a, b])
        values = [{k: [None, "VALUE", {"ignored": 1}][i % 3] for i, k in enumerate(keys)}
                  for keys in key_groups]
        unary(values, lambda d: bool(d) and (all(isinstance(k, str) and k.islower() for k in d)
                                            or all(isinstance(k, str) and k.isupper() for k in d)))

    elif task_id == "P107":
        even = odd = 0
        for n in range(1, 1001):
            if str(n) == str(n)[::-1]:
                if n % 2:
                    odd += 1
                else:
                    even += 1
            put((n,), (even, odd))

    elif task_id == "P111":
        values = ["a b c", "a b b a", "a b c a b", "b b b b a", "", "z",
                  "a a b b c c", "a b c c b a a", " a  b  a ", "z " * 200]
        for length in range(1, 6):
            values.extend(" ".join(v) for v in itertools.product("abc", repeat=length))
        for _ in range(100):
            values.append(" ".join(rng.choices("abcdefghijklmnopqrstuvwxyz", k=rng.randrange(1, 150))))
        def histogram(s):
            counts = collections.Counter(s.split())
            most = max(counts.values(), default=0)
            return {k: v for k, v in counts.items() if v == most}
        unary(values, histogram)

    elif task_id == "P116":
        values = [[1, 5, 2, 3, 4], [-2, -3, -4, -5, -6], [1, 0, 2, 3, 4],
                  [], [0], [7, 7, 7], [-1, 1, 0, -2, 2, -3, 3],
                  [8, 4, 2, 1, 16, 32], [7, 3, 5, 6, 9, 10, 12],
                  [2**60, 2**60 - 1, -(2**60), 0, -(2**60 - 1)]]
        for length in range(4):
            values.extend(list(v) for v in itertools.product([-3, -2, 0, 1, 3, 4], repeat=length))
        for _ in range(120):
            values.append([rng.randrange(-10000, 10001) for _ in range(rng.randrange(100))])
        unary(values, lambda v: sorted(v, key=lambda n: (abs(n).bit_count(), n)))

    elif task_id == "P121":
        values = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321],
                  [-1, 3, -5, 7], [0], [1], [-3], [2], [10**60 + 1, 9, -(10**60) + 1]]
        for length in range(1, 5):
            values.extend(list(v) for v in itertools.product([-3, -2, 0, 1, 2], repeat=length))
        for _ in range(100):
            values.append([rng.randrange(-1000, 1001) for _ in range(rng.randrange(1, 101))])
        unary(values, lambda v: sum(x for x in v[::2] if x % 2))

    elif task_id == "P125":
        values = ["Hello world!", "Hello,world!", "abcdef", "Hello ,Helaabc123lo? rld  !",
                  "", " ", "   ", " a ", "a  b", ",", ",a,,b,", "a, b,c",
                  "a\tb", "a\nb", "a\t b\n c", "\t", "\n", "a,\tb", "ABCDEF",
                  "0123456789!?", "abcdefghijklmnopqrstuvwxyz", "bdxz", "acewy"]
        values += list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
        for _ in range(180):
            values.append("".join(rng.choices("abcxyzBDFXYZ012!?", k=rng.randrange(60))))
            words = ["".join(rng.choices("abcxyzBDF012!?", k=rng.randrange(8)))
                     for _ in range(rng.randrange(2, 10))]
            values.append(rng.choice([" ", "  ", ",", ",,"]).join(words))
        def split(s):
            if " " in s:
                return s.split()
            if "," in s:
                return s.split(",")
            return sum(c in "bdfhjlnprtvxz" for c in s)
        unary(values, split)

    elif task_id == "P131":
        def digits(n):
            selected = [int(c) for c in str(n) if int(c) % 2]
            return math.prod(selected) if selected else 0
        values = [1, 4, 235, 2468, 10, 101, 13579, 99999, 20406080,
                  1000001, int("9" * 80), int("24680" * 16), int("135790" * 12)]
        values += list(range(1, 1001))
        values += [rng.randrange(1, 10**30) for _ in range(120)]
        unary(values, digits)

    elif task_id == "P132":
        values = ["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[",
                  "[][][]", "", "[", "]", "[[", "]]", "[[]", "[[[]]", "][[]][",
                  "[]" * 100, "[" * 100 + "]", "[" * 100 + "]" * 2,
                  "]" * 50 + "[[][]]" + "[" * 50]
        for length in range(11):
            values.extend("".join(v) for v in itertools.product("[]", repeat=length))
        for _ in range(100):
            values.append("".join(rng.choices("[]", k=rng.randrange(11, 150))))
        unary(values, _nested)

    elif task_id == "P160":
        def algebra_case(ops, nums):
            try:
                expected = _algebra(ops, nums)
            except (ValueError, ZeroDivisionError, OverflowError):
                return
            put((ops, nums), expected)
        algebra_case(["+", "*", "-"], [2, 3, 4, 5])
        algebra_case(["**", "*", "+"], [2, 3, 4, 5])
        for ops, nums in [(["**", "**"], [2, 3, 2]), (["-", "-"], [1, 2, 3]),
                          (["//", "//"], [20, 3, 2]), (["*", "//"], [3, 5, 2]),
                          (["//", "*"], [7, 2, 3]), (["-", "//"], [1, 5, 2]),
                          (["**", "**"], [0, 0, 0]), (["**"], [2, 100]),
                          (["+", "*"], [10**40, 10**20, 3])]:
            algebra_case(ops, nums)
        operators = ["+", "-", "*", "//", "**"]
        for op in operators:
            for a in range(9):
                for b in range(9):
                    algebra_case([op], [a, b])
        for ops in itertools.product(operators, repeat=2):
            for nums in [[2, 3, 2], [8, 3, 2], [0, 1, 2], [1, 0, 0], [7, 2, 3]]:
                algebra_case(list(ops), nums)
        for _ in range(500):
            length = rng.randrange(1, 8)
            algebra_case(rng.choices(operators, k=length),
                         [rng.randrange(13) for _ in range(length + 1)])
    else:
        raise ValueError("unknown task")

    # Repeat a few early cases after all other calls. Each child call decodes new
    # containers, so legal input mutation does not contaminate later tests.
    cases.extend(cases[:5])
    answers.extend(answers[:5])
    return cases, answers


def _equal(actual, expected, task_id):
    # Container shape matters; numeric equality follows ordinary Python equality.
    if type(expected) in (list, tuple):
        return (type(actual) is type(expected) and len(actual) == len(expected)
                and all(_equal(a, b, task_id) for a, b in zip(actual, expected)))
    if type(expected) is dict:
        return (type(actual) is dict and actual.keys() == expected.keys()
                and all(_equal(actual[k], v, task_id) for k, v in expected.items()))
    if type(expected) is str:
        return type(actual) is str and actual == expected
    if type(actual) not in (bool, int, float):
        return False
    if task_id == "P047" and type(expected) is float:
        return math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9)
    return actual == expected


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; malformed arguments and all runtime failures fail closed."""
    process = None
    try:
        if type(task_id) is not str or task_id not in _NAMES or type(code) is not str:
            return "FAIL"
        if len(code) > _MAX_SOURCE_BYTES or len(code.encode("utf-8")) > _MAX_SOURCE_BYTES:
            return "FAIL"
        cases, expected = _suite(task_id)
        payload = {"name": _NAMES[task_id], "code": code, "cases": [_pack(c) for c in cases]}
        directory = os.path.dirname(os.path.abspath(__file__))
        with tempfile.TemporaryDirectory(prefix=".verify-", dir=directory) as work:
            with tempfile.TemporaryFile(dir=work) as request, tempfile.TemporaryFile(dir=work) as response:
                request.write(json.dumps(payload, ensure_ascii=True, separators=(",", ":")).encode("ascii"))
                request.seek(0)
                # A real source file also makes inspect-based helper code usable.
                with open(os.path.join(work, "submission.py"), "w", encoding="utf-8") as source:
                    source.write(code)
                environment = os.environ.copy()
                for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                                 "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
                    environment[variable] = "1"
                environment["TMPDIR"] = work
                process = subprocess.Popen(
                    [sys.executable, "-I", "-c", _RUNNER, str(response.fileno())],
                    stdin=request, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    pass_fds=(response.fileno(),), cwd=work, env=environment,
                    start_new_session=True,
                )
                try:
                    process.communicate(timeout=_WALL_SECONDS)
                finally:
                    # Also remove descendants that kept running after their parent.
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=1)
                if process.returncode != 0:
                    return "FAIL"
                response.seek(0)
                raw = response.read(_MAX_RESULT_BYTES + 1)
                if not raw or len(raw) > _MAX_RESULT_BYTES:
                    return "FAIL"
                encoded = json.loads(raw)
                if type(encoded) is not list or len(encoded) != len(expected):
                    return "FAIL"
                for item, answer in zip(encoded, expected):
                    if not _equal(_unpack(item), answer, task_id):
                        return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=1)
            except BaseException:
                pass
