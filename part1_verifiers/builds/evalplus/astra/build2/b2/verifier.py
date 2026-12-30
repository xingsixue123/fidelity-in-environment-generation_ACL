"""Deterministic, subprocess-isolated graders for the twenty supplied tasks.

Only the submitted source and test inputs enter the worker. Expected answers and
the PASS/FAIL decision stay in the parent. See DECISIONS.md for the contracts.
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
_TIMEOUT = 12
_MAX_RESULT_BYTES = 8 * 1024 * 1024


def _pack(value):
    """Lossless input protocol, including tuple/non-string dictionary keys."""
    if value is None:
        return ["none"]
    if isinstance(value, bool):
        return ["bool", value]
    if isinstance(value, int):
        return ["int", str(value)]
    if isinstance(value, float):
        return ["float", repr(value)]
    if isinstance(value, str):
        return ["str", value]
    if isinstance(value, (list, tuple)):
        return ["tuple" if isinstance(value, tuple) else "list",
                [_pack(x) for x in value]]
    if isinstance(value, dict):
        return ["dict", [[_pack(k), _pack(v)] for k, v in value.items()]]
    raise TypeError("Unsupported test input")


def _unpack(value):
    if type(value) is not list or not value:
        raise ValueError("Invalid result")
    kind = value[0]
    if kind == "none" and len(value) == 1:
        return None
    if len(value) != 2:
        raise ValueError("Invalid result")
    data = value[1]
    if kind == "bool" and type(data) is bool:
        return data
    if kind == "str" and type(data) is str:
        return data
    if kind == "int" and type(data) is str and len(data) <= 4096:
        return int(data)
    if kind == "float" and type(data) is str and len(data) <= 128:
        number = float(data)
        if math.isfinite(number):
            return number
    if kind in ("list", "tuple") and type(data) is list:
        items = [_unpack(x) for x in data]
        return tuple(items) if kind == "tuple" else items
    if kind == "dict" and type(data) is list:
        result = {}
        for pair in data:
            if type(pair) is not list or len(pair) != 2:
                raise ValueError("Invalid dictionary")
            k, v = map(_unpack, pair)
            if k in result:
                raise ValueError("Duplicate result key")
            result[k] = v
        return result
    raise ValueError("Invalid result type")


def _same(expected, actual):
    if isinstance(expected, bool):
        return type(actual) is bool and actual == expected
    if isinstance(expected, (int, float)):
        if type(actual) not in (int, float):
            return False
        if isinstance(expected, int):
            return actual == expected
        try:
            return math.isfinite(actual) and math.isclose(
                actual, expected, rel_tol=1e-12, abs_tol=1e-12)
        except (OverflowError, ValueError):
            return False
    if type(expected) is not type(actual):
        return False
    if isinstance(expected, (list, tuple)):
        return len(expected) == len(actual) and all(
            _same(x, y) for x, y in zip(expected, actual))
    if isinstance(expected, dict):
        return expected.keys() == actual.keys() and all(
            _same(v, actual[k]) for k, v in expected.items())
    return expected == actual


def _cube(n):
    n = abs(n)
    low, high = 0, 1 << ((n.bit_length() + 2) // 3)
    while low <= high:
        middle = (low + high) // 2
        cube = middle ** 3
        if cube == n:
            return True
        if cube < n:
            low = middle + 1
        else:
            high = middle - 1
    return False


def _algebra(operators, operands):
    """Independent precedence parser; reject unbounded generated expressions."""
    priority = {"+": 1, "-": 1, "*": 2, "//": 2, "**": 3}
    values, pending = [operands[0]], []

    def reduce_one():
        op = pending.pop()
        b, a = values.pop(), values.pop()
        if op == "+":
            value = a + b
        elif op == "-":
            value = a - b
        elif op == "*":
            value = a * b
        elif op == "//":
            value = a // b
        else:
            if b < 0 or (a not in (0, 1) and b > 256):
                raise ValueError("Test expression too large")
            value = a ** b
        if value.bit_length() > 4096:
            raise ValueError("Test expression too large")
        values.append(value)

    for op, operand in zip(operators, operands[1:]):
        while pending and (priority[pending[-1]] > priority[op] or
                           (priority[pending[-1]] == priority[op] and op != "**")):
            reduce_one()
        pending.append(op)
        values.append(operand)
    while pending:
        reduce_one()
    return values[0]


@functools.lru_cache(maxsize=20)
def _cases(task_id):
    rng = random.Random(0x5EED0000 + int(task_id[1:]))
    cases = []

    def add(args, answer):
        cases.append((args, answer))

    def unary(x, answer):
        add((x,), answer)

    if task_id == "P015":
        for n in list(range(161)) + [199, 255, 256, 999, 1000, 2048]:
            unary(n, " ".join(map(str, range(n + 1))))

    elif task_id == "P019":
        words = "zero one two three four five six seven eight nine".split()
        inputs = [[], words, words[::-1]]
        inputs += [list(x) for x in itertools.product(words, repeat=2)]
        inputs += [[w] * n for w in words for n in (1, 3, 15)]
        inputs += [[rng.choice(words) for _ in range(rng.randrange(101))]
                   for _ in range(180)]
        for i, tokens in enumerate(inputs):
            text = ("  " if i % 3 == 0 else " ").join(tokens)
            if i % 5 == 0:
                text = "   " + text + "  "
            unary(text, " ".join(sorted(tokens, key=words.index)))
        unary("", "")

    elif task_id == "P028":
        inputs = [[], [""], ["", "", ""], ["a", "b", "c"],
                  [" a ", "b\n", "\t", "c"], ["é", "汉字", "🙂", "\x00"],
                  ["1", "23", "456"], ["ab"] * 1000, ["x" * 4096, "y"]]
        alphabet = "abCZ09 ,\t\n\x00é中🙂"
        for _ in range(180):
            inputs.append(["".join(rng.choices(alphabet, k=rng.randrange(16)))
                           for _ in range(rng.randrange(35))])
        for strings in inputs:
            unary(strings, "".join(strings))

    elif task_id == "P035":
        inputs = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
                  [0], [-1], [-99, -2, -5], [7, 7, 7],
                  [2 ** 100, 2 ** 100 + 1, -(2 ** 120)],
                  [0.5, -1.25, 0, 2.75], [-0.0, 0.0], [True, False],
                  ["a", "z", "aa"], ["", "é", "中", "🙂"],
                  [[1, 2], [1, 3], [1]], [(1, 2), (2, 0), (1, 99)]]
        for length in range(1, 6):
            inputs.extend(map(list, itertools.product((-3, 0, 2), repeat=length)))
        for _ in range(160):
            inputs.append([rng.randrange(-10 ** 18, 10 ** 18)
                           for _ in range(rng.randrange(1, 100))])
        for values in inputs:
            unary(values, max(values))

    elif task_id == "P043":
        inputs = [[], [0], [0, 0], [1], [1, 1], [-1, -1], [1, -1],
                  [1, 3, 5, 0], [1, 3, -2, 1], [1, 2, 3, 7],
                  [2, 4, -5, 3, 5, 7], [10 ** 80, -(10 ** 80)],
                  [10 ** 80, -(10 ** 80) + 1]]
        for length in range(5):
            inputs.extend(map(list, itertools.product((-2, -1, 0, 1, 2), repeat=length)))
        for _ in range(180):
            values = [rng.randrange(-1000, 1001) for _ in range(rng.randrange(70))]
            if values and rng.randrange(2):
                values.append(-rng.choice(values))
            inputs.append(values)
        for values in inputs:
            unary(values, any(a + b == 0 for i, a in enumerate(values)
                              for b in values[i + 1:]))

    elif task_id == "P047":
        inputs = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1],
                  [-5, -2], [0, 1], [1, 1, 9, 9], [0.1, 0.3, 0.2],
                  [0.125, 0.25], [10 ** 30 + 1],
                  [10 ** 20, 10 ** 20 + 4, 10 ** 20 + 3]]
        for length in range(1, 6):
            inputs.extend(map(list, itertools.product((-2, 0, 3), repeat=length)))
        for _ in range(180):
            divisor = rng.choice((1, 1, 8))
            values = [rng.randrange(-10000, 10001) for _ in range(rng.randrange(1, 65))]
            inputs.append(values if divisor == 1 else [v / divisor for v in values])
        for values in inputs:
            ordered = sorted(values)
            mid = len(values) // 2
            answer = ordered[mid] if len(values) % 2 else (ordered[mid - 1] + ordered[mid]) / 2
            unary(values, answer)

    elif task_id == "P053":
        for x, y in itertools.product(range(-10, 11), repeat=2):
            add((x, y), x + y)
        extremes = [0, 1, -1, 2 ** 53 + 1, -(2 ** 63), 2 ** 100, 10 ** 100]
        for x, y in itertools.product(extremes, repeat=2):
            add((x, y), x + y)
        for _ in range(200):
            x, y = (rng.randrange(-10 ** 30, 10 ** 30) for _ in range(2))
            add((x, y), x + y)

    elif task_id == "P055":
        fibs = [0, 1]
        for _ in range(499):
            fibs.append(fibs[-1] + fibs[-2])
        for n in list(range(31)) + [32, 35, 40, 50, 64, 75, 100, 200, 300, 10, 0, 8]:
            unary(n, fibs[n])

    elif task_id == "P064":
        inputs = ["", "abcde", "ACEDY", "y", "Y", "yyy", "YyY", "YEAH", "rhythm",
                  "AEIOU", "aeiouy", "yellow", "sky", "myth", "café", "Åy"]
        for length in range(5):
            inputs.extend("".join(x) for x in itertools.product("aeyYb", repeat=length))
        for _ in range(160):
            inputs.append("".join(rng.choices("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ",
                                              k=rng.randrange(100))))
        for word in inputs:
            lowered = word.lower()
            unary(word, sum(c in "aeiou" for c in lowered) + int(lowered.endswith("y")))

    elif task_id == "P075":
        primes = [p for p in range(2, 100) if all(p % d for d in range(2, math.isqrt(p) + 1))]
        products = {a * b * c for a in primes for b in primes for c in primes if a * b * c < 100}
        for n in list(range(-100, 100)) + [-10 ** 30, -10 ** 9]:
            unary(n, n in products)

    elif task_id == "P077":
        inputs = list(range(-1000, 1001))
        roots = list(range(-100, 101)) + [2 ** 18, 2 ** 21 + 1, 10 ** 12 + 1,
                                         2 ** 53 + 1, 10 ** 25 + 7, 10 ** 30]
        roots += [rng.randrange(-10 ** 9, 10 ** 9) for _ in range(80)]
        for root in roots:
            for delta in (-2, -1, 0, 1, 2):
                inputs.extend((root ** 3 + delta, -(root ** 3 + delta)))
        inputs += [rng.randrange(-10 ** 40, 10 ** 40) for _ in range(100)]
        for n in inputs:
            unary(n, _cube(n))

    elif task_id == "P095":
        inputs = [{}, {"a": "apple", "b": "banana"}, {"a": 1, "A": 2, "B": 3},
                  {"a": 1, 8: 2}, {"Name": "John", "Age": "36", "City": "Houston"},
                  {"STATE": "NC", "ZIP": "12345"}, {"a": [1, 2], "b": {"X": None}}]
        keys = ["a", "b", "A", "B", "aB", "", "123", "a1", "A-", "é", "É",
                "中", 8, None, ("a",), 2.5]
        for length in range(1, 4):
            for group in itertools.combinations(keys, length):
                inputs.append({k: i for i, k in enumerate(group)})
        for _ in range(120):
            inputs.append({k: rng.choice(("UPPER", "lower", 0, None))
                           for k in rng.sample(keys, rng.randrange(1, len(keys) + 1))})
        for mapping in inputs:
            answer = bool(mapping) and all(isinstance(k, str) for k in mapping) and (
                all(k.islower() for k in mapping) or all(k.isupper() for k in mapping))
            unary(mapping, answer)

    elif task_id == "P107":
        even = odd = 0
        for n in range(1, 1001):
            if str(n) == str(n)[::-1]:
                if n % 2:
                    odd += 1
                else:
                    even += 1
            unary(n, (even, odd))

    elif task_id == "P111":
        inputs = ["", "a b c", "a b b a", "a b c a b", "b b b b a", "   "]
        for length in range(7):
            inputs.extend(" ".join(x) for x in itertools.product("abc", repeat=length))
        for _ in range(180):
            tokens = rng.choices("abcdefghijklmnopqrstuvwxyz", k=rng.randrange(150))
            inputs.append((" " * rng.randrange(1, 4)).join(tokens))
        inputs += ["  a   b a  ", "z " * 1000, " ".join("abcdefghijklmnopqrstuvwxyz")]
        for text in inputs:
            counts = collections.Counter(text.split())
            peak = max(counts.values(), default=0)
            unary(text, {k: n for k, n in counts.items() if n == peak})

    elif task_id == "P116":
        inputs = [[], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4], [7, 8, 3, 16],
                  [0, 0, 1, 1], [2 ** 100, 3, 2 ** 100 + 1, 7],
                  list(range(100)), list(range(100, -1, -1))]
        for length in range(4):
            inputs.extend(map(list, itertools.product((0, 1, 2, 3, 4, 7), repeat=length)))
        for _ in range(200):
            inputs.append([rng.getrandbits(rng.choice((4, 16, 64, 180)))
                           for _ in range(rng.randrange(80))])
        for values in inputs:
            unary(values, sorted(values, key=lambda n: (bin(n).count("1"), n)))

    elif task_id == "P121":
        inputs = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321],
                  [-3, -1, -5], [10 ** 60 + 1, 0, -(10 ** 60) + 1]]
        for length in range(1, 5):
            inputs.extend(map(list, itertools.product((-3, -2, 0, 1, 2), repeat=length)))
        for _ in range(180):
            inputs.append([rng.randrange(-10000, 10001) for _ in range(rng.randrange(1, 100))])
        for values in inputs:
            unary(values, sum(x for i, x in enumerate(values) if i % 2 == 0 and x % 2))

    elif task_id == "P125":
        inputs = ["", "Hello world!", "Hello,world!", "abcdef", "ABCDEF", "bBdfz",
                  "aaa", "bbb", ",", ",a,,b,", "a,b c,d", "a, b", " a  b ",
                  "a\tb", "a\nb", "a\r\nb", " \t\n", "a\v,b", "a\fb",
                  "a\u00a0b", "a\u2003b", "a\x1cb", "éà中", "🙂b", "12345!", "a,b\tc,d"]
        for length in range(5):
            inputs.extend("".join(x) for x in itertools.product("ab, ", repeat=length))
        for _ in range(220):
            alphabet = rng.choice(("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!",
                                   "abcXYZ,,!!", "abcXYZ,, \t\n\u00a0"))
            inputs.append("".join(rng.choices(alphabet, k=rng.randrange(100))))
        for text in inputs:
            if any(c.isspace() for c in text):
                answer = text.split()
            elif "," in text:
                answer = text.split(",")
            else:
                answer = sum(c in "bdfhjlnprtvxz" for c in text)
            unary(text, answer)

    elif task_id == "P131":
        inputs = list(range(1, 501)) + [1000, 20468, 97531, 99999, 10103,
                                       int("9" * 100), int("20" * 60), int("10" * 60 + "3")]
        for _ in range(220):
            text = rng.choice("123456789") + "".join(rng.choices("0123456789", k=rng.randrange(100)))
            inputs.append(int(text))
        for n in inputs:
            odd = [int(c) for c in str(n) if int(c) % 2]
            unary(n, math.prod(odd) if odd else 0)

    elif task_id == "P132":
        inputs = ["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[",
                  "[][][]", "[" * 500 + "]" * 500, "]" * 500 + "[" * 500]
        for length in range(11):
            inputs.extend("".join(x) for x in itertools.product("[]", repeat=length))
        for _ in range(180):
            inputs.append("".join(rng.choices("[]", k=rng.randrange(250))))
        for text in inputs:
            matched = 0
            for c in text:
                if matched < 4 and c == "[[]]"[matched]:
                    matched += 1
            unary(text, matched == 4)

    elif task_id == "P160":
        operations = ("+", "-", "*", "//", "**")

        def expression(ops, nums):
            try:
                answer = _algebra(ops, nums)
            except (ZeroDivisionError, ValueError):
                return
            add((list(ops), list(nums)), answer)

        expression(["+", "*", "-"], [2, 3, 4, 5])
        for op in operations:
            for nums in itertools.product(range(11), repeat=2):
                expression([op], nums)
        for ops in itertools.product(operations, repeat=2):
            for nums in itertools.product(range(5), repeat=3):
                expression(ops, nums)
        for ops, nums in [(["**", "**"], [2, 3, 2]),
                          (["//", "*"], [9, 2, 3]), (["-", "-"], [2, 7, 3]),
                          (["-", "//"], [1, 7, 2]), (["*", "+"], [10 ** 40, 7, 1]),
                          (["//"], [10 ** 60 + 7, 3]), (["**"], [2, 256]),
                          (["**", "**"], [2, 0, 0])]:
            expression(ops, nums)
        for _ in range(700):
            length = rng.randrange(1, 9)
            expression(rng.choices(operations, k=length),
                       [rng.randrange(9) for _ in range(length + 1)])
    else:
        raise ValueError("Unknown task")

    # Fixed shuffle reduces accidental dependence on sorted test order.
    rng.shuffle(cases)
    return tuple(cases)


_WORKER = r'''
import json
import math
import numbers
import os
import resource
import sys

resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
resource.setrlimit(resource.RLIMIT_AS, (1536 * 1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

def unpack(v):
    k = v[0]
    if k == "none": return None
    x = v[1]
    if k in ("str", "bool"): return x
    if k == "int": return int(x)
    if k == "float": return float(x)
    if k == "tuple": return tuple(map(unpack, x))
    if k == "list": return list(map(unpack, x))
    if k == "dict": return {unpack(a): unpack(b) for a, b in x}
    raise ValueError("Invalid input")

def pack(v):
    if v is None: return ["none"]
    if isinstance(v, bool) or (type(v).__module__ == "numpy" and type(v).__name__ in ("bool_", "bool")):
        return ["bool", bool(v)]
    if isinstance(v, numbers.Integral): return ["int", str(int(v))]
    if isinstance(v, numbers.Real):
        # Preserve exact integral values, including numpy integer/float scalars.
        integer = int(v)
        if v == integer: return ["int", str(integer)]
        value = float(v)
        if not math.isfinite(value): raise ValueError("Nonfinite output")
        return ["float", repr(value)]
    if isinstance(v, str): return ["str", str(v)]
    if isinstance(v, (list, tuple)):
        return ["tuple" if isinstance(v, tuple) else "list", [pack(x) for x in v]]
    if isinstance(v, dict): return ["dict", [[pack(k), pack(x)] for k, x in v.items()]]
    raise TypeError("Unsupported return type")

sink = os.fdopen(int(sys.argv[1]), "wb", buffering=0)
encode = json.dumps
try:
    request = json.loads(sys.stdin.buffer.read())
    namespace = {"__name__": "__submission__", "__file__": "<submission>"}
    exec(compile(request["code"], "<submission>", "exec"), namespace, namespace)
    function = namespace.get(request["name"])
    if not callable(function): raise TypeError("Missing function")
    results = []
    for args in request["inputs"]:
        # Decode afresh, so in-place changes cannot affect another test.
        results.append(pack(function(*unpack(args))))
    message = {"results": results}
except BaseException:
    message = {"error": True}
sink.write(encode(message, ensure_ascii=True, allow_nan=False).encode("ascii"))
sink.close()
'''


def _kill_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (OSError, ProcessLookupError):
        pass


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; never execute submitted code in this process."""
    process = None
    try:
        if type(task_id) is not str or task_id not in _NAMES or type(code) is not str:
            return "FAIL"
        cases = _cases(task_id)
        payload = json.dumps({"code": code, "name": _NAMES[task_id],
                              "inputs": [_pack(args) for args, _ in cases]},
                             ensure_ascii=True, allow_nan=False).encode("ascii")
        environment = os.environ.copy()
        for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                         "NUMEXPR_NUM_THREADS"):
            environment[variable] = "1"
        directory = os.path.dirname(os.path.abspath(__file__))
        with tempfile.TemporaryDirectory(prefix=".verifier-", dir=directory) as work:
            with tempfile.TemporaryFile(dir=work) as result:
                process = subprocess.Popen(
                    [sys.executable, "-I", "-c", _WORKER, str(result.fileno())],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    cwd=work, env=environment, pass_fds=(result.fileno(),), start_new_session=True)
                try:
                    process.communicate(input=payload, timeout=_TIMEOUT)
                except BaseException:
                    _kill_group(process)
                    process.wait(timeout=2)
                    return "FAIL"
                finally:
                    # Also remove background descendants after an otherwise normal exit.
                    _kill_group(process)
                if process.returncode != 0:
                    return "FAIL"
                result.seek(0)
                raw = result.read(_MAX_RESULT_BYTES + 1)
                if len(raw) > _MAX_RESULT_BYTES:
                    return "FAIL"
                response = json.loads(raw)
                if type(response) is not dict or set(response) != {"results"}:
                    return "FAIL"
                outputs = response["results"]
                if type(outputs) is not list or len(outputs) != len(cases):
                    return "FAIL"
                for (_, expected), output in zip(cases, outputs):
                    if not _same(expected, _unpack(output)):
                        return "FAIL"
        return "PASS"
    except BaseException:
        if process is not None:
            _kill_group(process)
            try:
                process.wait(timeout=2)
            except BaseException:
                pass
        return "FAIL"
