"""Deterministic, subprocess-based grading for the twenty supplied tasks.

Only verify() is public.  Expected answers are calculated in the parent; submitted
source is compiled and executed only by the isolated worker interpreter.
"""

import collections
import functools
import itertools
import json
import math
import numbers
import os
import random
import signal
import subprocess
import sys
import tempfile
import types


_FUNCTIONS = {
    "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
    "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
    "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
    "P121": "solution", "P125": "split_words", "P131": "digits",
    "P132": "is_nested", "P160": "do_algebra",
}
_WALL_SECONDS = 10
_RESULT_LIMIT = 4 * 1024 * 1024
_SOURCE_LIMIT = 1024 * 1024


def _pack(value, depth=0):
    """A data-only wire format; never unpickle a submission's return value."""
    if depth > 80:
        raise ValueError("excessive nesting")
    if value is None:
        return ["none"]
    if isinstance(value, bool):
        return ["bool", bool(value)]
    # numpy scalar answers have the same mathematical meaning as Python scalars.
    cls = type(value)
    if cls.__module__ == "numpy" and cls.__name__ in ("bool_", "bool"):
        return ["bool", bool(value)]
    if isinstance(value, numbers.Integral):
        return ["int", str(int(value))]
    if isinstance(value, numbers.Real):
        return ["float", repr(float(value))]
    if isinstance(value, str):
        if len(value) > 1_000_000:
            raise ValueError("excessive string")
        return ["str", value]
    if isinstance(value, (list, tuple)):
        if len(value) > 100_000:
            raise ValueError("excessive sequence")
        return ["list" if isinstance(value, list) else "tuple",
                [_pack(item, depth + 1) for item in value]]
    if isinstance(value, dict):
        if len(value) > 100_000:
            raise ValueError("excessive dictionary")
        return ["dict", [[_pack(k, depth + 1), _pack(v, depth + 1)]
                         for k, v in value.items()]]
    raise TypeError("unsupported result type")


def _unpack(record, depth=0):
    if depth > 80 or type(record) is not list or not record:
        raise ValueError("invalid record")
    tag = record[0]
    if tag == "none" and len(record) == 1:
        return None
    if len(record) != 2:
        raise ValueError("invalid record")
    value = record[1]
    if tag == "bool" and type(value) is bool:
        return value
    if tag == "int" and type(value) is str:
        return int(value)
    if tag == "float" and type(value) is str:
        return float(value)
    if tag == "str" and type(value) is str:
        return value
    if tag in ("list", "tuple") and type(value) is list:
        items = [_unpack(item, depth + 1) for item in value]
        return items if tag == "list" else tuple(items)
    if tag == "dict" and type(value) is list:
        result = {}
        for pair in value:
            if type(pair) is not list or len(pair) != 2:
                raise ValueError("invalid mapping entry")
            key = _unpack(pair[0], depth + 1)
            if key in result:
                raise ValueError("duplicate mapping key")
            result[key] = _unpack(pair[1], depth + 1)
        return result
    raise ValueError("invalid record")


def _equal(actual, expected, approximate=False):
    if type(expected) is bool:
        return type(actual) is bool and actual == expected
    if type(expected) in (int, float):
        if type(actual) not in (int, float):
            return False
        if actual == expected:
            return True
        if approximate and type(expected) is float:
            try:
                return math.isclose(actual, expected, rel_tol=1e-12, abs_tol=0.0)
            except (ValueError, OverflowError):
                return False
        return False
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, (list, tuple)):
        return len(actual) == len(expected) and all(
            _equal(a, e, approximate) for a, e in zip(actual, expected))
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            _equal(actual[k], v, approximate) for k, v in expected.items())
    return actual == expected


def _cube(value):
    value = abs(value)
    lo, hi = 0, 1 << ((value.bit_length() + 2) // 3)
    while lo <= hi:
        middle = (lo + hi) // 2
        power = middle * middle * middle
        if power == value:
            return True
        if power < value:
            lo = middle + 1
        else:
            hi = middle - 1
    return False


def _algebra(operators, operands):
    """Independent precedence evaluator, also bounding generated power sizes."""
    priority = {"+": 1, "-": 1, "*": 2, "//": 2, "**": 3}
    values, pending = [operands[0]], []

    def reduce_once():
        op = pending.pop()
        right, left = values.pop(), values.pop()
        if op == "+":
            result = left + right
        elif op == "-":
            result = left - right
        elif op == "*":
            result = left * right
        elif op == "//":
            result = left // right
        else:
            if right < 0 or (left > 1 and left.bit_length() * right > 4096):
                raise ValueError("power outside test budget")
            result = left ** right
        if result.bit_length() > 4096:
            raise ValueError("result outside test budget")
        values.append(result)

    for op, operand in zip(operators, operands[1:]):
        while pending and (priority[pending[-1]] > priority[op] or
                           (priority[pending[-1]] == priority[op] and op != "**")):
            reduce_once()
        pending.append(op)
        values.append(operand)
    while pending:
        reduce_once()
    return values[0]


@functools.lru_cache(maxsize=20)
def _cases(task_id):
    rng = random.Random(0x5EED_2026 + int(task_id[1:]))
    cases = []

    def add(args, expected):
        cases.append((args, expected))

    if task_id == "P015":
        for n in [0, 5, 1, 2, 9, 10, 11, 19, 20, 99, 100, 101, 255, 1000] + [
                rng.randrange(400) for _ in range(55)]:
            add((n,), " ".join(map(str, range(n + 1))))

    elif task_id == "P019":
        words = "zero one two three four five six seven eight nine".split()
        inputs = [[], [3, 1, 5], list(range(10)), list(range(9, -1, -1))]
        inputs += [[i] for i in range(10)]
        inputs += [[i, j, i] for i in range(10) for j in range(10)]
        inputs += [[rng.randrange(10) for _ in range(rng.randrange(120))]
                   for _ in range(100)]
        for seq in inputs:
            add((" ".join(words[i] for i in seq),),
                " ".join(words[i] for i in sorted(seq)))

    elif task_id == "P028":
        inputs = [[], ["a", "b", "c"], [""], ["", "", ""], ["ab", "c"],
                  [" a", " ", "b "], ["\n", "\t", "\0"],
                  ["é", "中", "🙂", "e\u0301"], ["x" * 10000, "y" * 10000]]
        alphabet = "ab XY09\n\t\0é中🙂"
        inputs += [["".join(rng.choices(alphabet, k=rng.randrange(25)))
                    for _ in range(rng.randrange(40))] for _ in range(100)]
        for seq in inputs:
            add((seq,), "".join(seq))

    elif task_id == "P035":
        inputs = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
                  [0], [-10], [-9, -3, -7], [4, 4, 4],
                  [10**80, 10**80 + 1, -(10**90)],
                  [-1e200, -1e100], [0.01, -0.01, 0.001],
                  [-1e-200, 0.0, 1e-200], [1, 1.25, 1.5, -4],
                  ["a", "z", "abc"], ["", "A", "a", "é", "中"],
                  [(1, 9), (2, 0), (1, 10)], [[1, 9], [1, 10], [0]]]
        inputs += [[rng.randint(-10**8, 10**8) for _ in range(rng.randint(1, 120))]
                   for _ in range(100)]
        inputs += [[rng.uniform(-1000, 1000) for _ in range(rng.randint(1, 40))]
                   for _ in range(30)]
        for seq in inputs:
            add((seq,), max(seq))

    elif task_id == "P043":
        inputs = [[], [1], [0], [0, 0], [1, 3, 5, 0], [1, 3, -2, 1],
                  [1, 2, 3, 7], [2, 4, -5, 3, 5, 7],
                  [10**80, -(10**80)], [5] * 500, [0] + [4] * 100 + [0]]
        inputs += [list(seq) for size in range(5)
                   for seq in itertools.product(range(-2, 3), repeat=size)]
        inputs += [[rng.randint(-500, 500) for _ in range(rng.randrange(80))]
                   for _ in range(100)]
        for seq in inputs:
            frequencies = collections.Counter(seq)
            expected = frequencies[0] >= 2 or any(
                x != 0 and -x in frequencies for x in frequencies)
            add((seq,), expected)

    elif task_id == "P047":
        inputs = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1],
                  [2, 1], [1, 2], [9, 0, 1], [-8, -3, -1, -2],
                  [2, 2, 2, 3], [1, 1, 20, 20], [1e-200, 3e-200],
                  [0.1, 0.2], [-0.5, 0.25, 0.75],
                  [10**60 + 1], [10**60, 10**60 + 2]]
        inputs += [list(seq) for size in range(1, 5)
                   for seq in itertools.product((-3, 0, 2), repeat=size)]
        inputs += [[rng.randint(-10000, 10000) / rng.choice((1, 2, 4))
                    for _ in range(rng.randint(1, 80))] for _ in range(100)]
        for seq in inputs:
            ordered = sorted(seq)
            mid = len(seq) // 2
            expected = ordered[mid] if len(seq) % 2 else (ordered[mid - 1] + ordered[mid]) / 2
            add((seq,), expected)

    elif task_id == "P053":
        values = [-10**100, -2**64, -2**31, -7, -1, 0, 1, 2, 3, 5, 7,
                  2**31 - 1, 2**53, 2**64, 10**100]
        for x, y in itertools.product(values, repeat=2):
            add((x, y), x + y)
        for _ in range(100):
            x, y = rng.randrange(-10**60, 10**60), rng.randrange(-10**60, 10**60)
            add((x, y), x + y)

    elif task_id == "P055":
        values = [0, 1]
        for _ in range(29):
            values.append(values[-1] + values[-2])
        for n in [10, 1, 8, 0, 2, 30, 28] + list(range(26)) + [3, 0, 1, 20]:
            add((n,), values[n])

    elif task_id == "P064":
        words = ["abcde", "ACEDY", "y", "Y", "yy", "YyY", "yab", "yay",
                 "rhythm", "sky", "myth", "AEIOUaeiou", "bcdfg", "a" * 2000,
                 "b" * 2000 + "Y", "yellow", "SYZYGY"]
        words += list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")
        words += ["".join(seq) for size in range(1, 4)
                  for seq in itertools.product("aEyYb", repeat=size)]
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        words += ["".join(rng.choices(alphabet, k=rng.randint(1, 100)))
                  for _ in range(100)]
        for word in words:
            add((word,), sum(c in "aeiouAEIOU" for c in word) + (word[-1] in "yY"))

    elif task_id == "P075":
        primes = [n for n in range(2, 100)
                  if all(n % d for d in range(2, math.isqrt(n) + 1))]
        products = {a * b * c for a in primes for b in primes for c in primes
                    if a * b * c < 100}
        for n in list(range(-100, 100)) + [-10000, -999, 30, 8, 27, 64]:
            add((n,), n in products)

    elif task_id == "P077":
        values = list(range(-300, 301))
        roots = list(range(1, 35)) + [99, 100, 101, 999, 1000, 10001, 10**6 + 1,
                 2**20, 2**32 + 1, 2**53 - 1, 2**53 + 1, 10**20 + 7]
        for root in roots:
            for sign in (-1, 1):
                values.extend(sign * root**3 + offset for offset in (-2, -1, 0, 1, 2))
        values += [rng.randrange(-10**30, 10**30) for _ in range(100)]
        for n in values:
            add((n,), _cube(n))

    elif task_id == "P095":
        key_sets = [[], ["a", "b"], ["a", "A", "B"], ["a", 8],
                    ["Name", "Age", "City"], ["STATE", "ZIP"],
                    [""], ["123"], ["_"], [" ", "a"], ["abc", ""],
                    ["a1", "b_"], ["A1", "B_"], ["foo-bar", "baz qux"],
                    ["FOO-BAR", "BAZ QUX"], ["a", None], ["A", (1, 2)],
                    [0], [False], [1.5], ["é", "ß"], ["É", "Ω"], ["中"],
                    ["é", "Ω"], ["aBc"], ["AbC"]]
        pool = ["a", "b", "A", "B", "abc", "ABC", "Abc", "", "42", "a1", "A1", 7, None]
        key_sets += [list(seq) for size in (1, 2, 3)
                     for seq in itertools.product(pool[:8], repeat=size)]
        key_sets += [rng.sample(pool, rng.randrange(len(pool) + 1)) for _ in range(100)]
        for keys in key_sets:
            mapping = {key: rng.choice([None, 0, "VALUE", "lower", [1, 2]]) for key in keys}
            expected = bool(mapping) and (
                all(isinstance(k, str) and k.islower() for k in mapping) or
                all(isinstance(k, str) and k.isupper() for k in mapping))
            add((mapping,), expected)

    elif task_id == "P107":
        even = odd = 0
        for n in range(1, 1001):
            if str(n) == str(n)[::-1]:
                if n % 2:
                    odd += 1
                else:
                    even += 1
            add((n,), (even, odd))

    elif task_id == "P111":
        texts = ["", "a b c", "a b b a", "a b c a b", "b b b b a",
                 " ".join("abcdefghijklmnopqrstuvwxyz"), " ".join(["z"] * 1000)]
        texts += [" ".join(seq) for size in range(7)
                  for seq in itertools.product("abc", repeat=size)]
        texts += [" ".join(rng.choices("abcdefghijklmnopqrstuvwxyz", k=rng.randrange(200)))
                  for _ in range(100)]
        for text in texts:
            counts = collections.Counter(text.split())
            high = max(counts.values(), default=0)
            add((text,), {k: v for k, v in counts.items() if v == high})

    elif task_id == "P116":
        inputs = [[], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4], [0, 0, 0],
                  [8, 4, 2, 1], [7, 3, 5, 6, 9, 10, 12],
                  list(reversed([2**i for i in range(128)])),
                  [2**100 - 1, 2**100, 2**100 + 1, 0, 1], [3, 3, 1, 1, 0]]
        inputs += [list(seq) for size in range(5)
                   for seq in itertools.product(range(4), repeat=size)]
        inputs += [[rng.getrandbits(rng.randint(0, 200))
                    for _ in range(rng.randrange(80))] for _ in range(100)]
        for seq in inputs:
            add((seq,), sorted(seq, key=lambda n: (bin(n).count("1"), n)))

    elif task_id == "P121":
        inputs = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321],
                  [-3, 7, -5, 9], [2, 3, 4, 5], [10**80 + 1, 0, -(10**80) + 1]]
        inputs += [list(seq) for size in range(1, 5)
                   for seq in itertools.product((-3, -2, 0, 1, 4), repeat=size)]
        inputs += [[rng.randint(-10**10, 10**10) for _ in range(rng.randint(1, 150))]
                   for _ in range(100)]
        for seq in inputs:
            add((seq,), sum(v for index, v in enumerate(seq) if index % 2 == 0 and v % 2))

    elif task_id == "P125":
        texts = ["Hello world!", "Hello,world!", "abcdef", "", "abc", "bdfhjlnprtvxz",
                 "acegikmoqsuwy", "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "aabbBBzz", ",", ",,",
                 ",a,", "a,,b", " a ", "   ", "a,b c,d", "a, b", "a,b\tc,d",
                 "a\tb", "a\nb", "\t\n", "a\rb", "a\vb", "a\fb", "a\u00a0b",
                 "a\u2003b", "a\u2028b", "1234!", "éß中", "bdéz"]
        texts += list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
        alphabet = "abcxyzABCXYZ012!,\t\n "
        texts += ["".join(rng.choices(alphabet, k=rng.randrange(100))) for _ in range(180)]
        for text in texts:
            if any(c.isspace() for c in text):
                expected = text.split()
            elif "," in text:
                expected = text.split(",")
            else:
                expected = sum(c in "bdfhjlnprtvxz" for c in text)
            add((text,), expected)

    elif task_id == "P131":
        values = list(range(1, 2001)) + [204680, 10101, 13579, 99999, 24682468,
                  int("9" * 150), int("20" * 100 + "7"), 10**200 + 1]
        values += [rng.randrange(1, 10**60) for _ in range(150)]
        for n in values:
            odd = [int(c) for c in str(n) if c in "13579"]
            add((n,), math.prod(odd) if odd else 0)

    elif task_id == "P132":
        texts = ["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[",
                 "[][][]", "[][]]", "][[]][", "[" * 100, "]" * 100,
                 "[" * 100 + "]" * 100, "]" * 100 + "[" * 100]
        texts += ["".join(seq) for size in range(11)
                  for seq in itertools.product("[]", repeat=size)]
        texts += ["".join(rng.choices("[]", k=rng.randrange(300))) for _ in range(100)]
        for text in texts:
            matched = 0
            for character in text:
                if character == "[[]]"[matched]:
                    matched += 1
                    if matched == 4:
                        break
            add((text,), matched == 4)

    elif task_id == "P160":
        ops = ["+", "-", "*", "//", "**"]
        inputs = [(["+", "*", "-"], [2, 3, 4, 5]),
                  (["**", "**"], [2, 3, 2]), (["**", "**"], [2, 0, 3]),
                  (["-", "-"], [2, 3, 4]), (["//", "*"], [7, 2, 3]),
                  (["*", "//"], [7, 2, 3]), (["-", "//"], [0, 5, 2]),
                  (["+", "//", "**"], [7, 33, 2, 3]),
                  (["**"], [2, 100]), (["+", "*"], [10**50, 10**30, 9])]
        inputs += [([op], [a, b]) for op in ops for a in range(11) for b in range(11)]
        inputs += [(list(pair), list(values)) for pair in itertools.product(ops, repeat=2)
                   for values in [(2, 3, 4), (0, 1, 2), (9, 2, 3), (3, 0, 0), (5, 2, 0)]]
        for _ in range(400):
            length = rng.randint(1, 7)
            inputs.append((rng.choices(ops, k=length),
                           [rng.randrange(10) for _ in range(length + 1)]))
        for operators, operands in inputs:
            try:
                expected = _algebra(operators, operands)
            except (ValueError, ZeroDivisionError, OverflowError):
                continue
            add((operators, operands), expected)

    else:
        raise ValueError("unknown task")

    # Exercise repeat calls and changing inputs in one module instance.  Each
    # input is independently decoded in the child, so in-place algorithms work.
    if cases:
        cases += [cases[0], cases[len(cases) // 2], cases[-1]]
    return tuple(cases)


def _worker(result_path):
    import resource

    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (_RESULT_LIMIT, _RESULT_LIMIT))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(0)
    payload = json.loads(sys.stdin.buffer.read())
    # The payload is already read; extra top-level input() must not hang.
    sys.stdin = open(os.devnull, "r")
    module = types.ModuleType("__submission__")
    module.__file__ = "<submission>"
    sys.modules[module.__name__] = module
    with open(result_path, "w", encoding="utf-8") as results:
        exec(compile(payload["code"], "<submission>", "exec"), module.__dict__)
        function = module.__dict__.get(payload["function"])
        if not callable(function):
            raise TypeError("missing function")
        for args in payload["cases"]:
            answer = function(*_unpack(args))
            results.write(json.dumps(_pack(answer), ensure_ascii=True, allow_nan=False) + "\n")
            results.flush()


def _stop(process):
    # Kill the entire process group, including children left after normal exit.
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except BaseException:
        pass
    try:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=1)
    except BaseException:
        pass


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL, including on malformed code, exceptions and timeout."""
    try:
        if type(task_id) is not str or task_id not in _FUNCTIONS or type(code) is not str:
            return "FAIL"
        if not code or len(code) > _SOURCE_LIMIT:
            return "FAIL"
        cases = _cases(task_id)
        payload = json.dumps({"code": code, "function": _FUNCTIONS[task_id],
                              "cases": [_pack(args) for args, _ in cases]},
                             ensure_ascii=True, allow_nan=False).encode("utf-8")
        environment = os.environ.copy()
        for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                     "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
            environment[name] = "1"
        with tempfile.TemporaryDirectory(prefix="function-grader-") as directory:
            result_path = os.path.join(directory, "results.jsonl")
            # Keep the original regular file open. Replacing its pathname with
            # a FIFO or symlink cannot make the parent's subsequent read block.
            with open(result_path, "w+b") as results:
                process = subprocess.Popen(
                    [sys.executable, "-I", "-B", os.path.abspath(__file__), "--worker", result_path],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    cwd=directory, env=environment, start_new_session=True)
                try:
                    process.communicate(input=payload, timeout=_WALL_SECONDS)
                    if process.returncode != 0:
                        return "FAIL"
                finally:
                    _stop(process)
                results.seek(0)
                data = results.read(_RESULT_LIMIT + 1)
            if len(data) > _RESULT_LIMIT:
                return "FAIL"
            lines = data.splitlines()
            if len(lines) != len(cases):
                return "FAIL"
            for line, (_, expected) in zip(lines, cases):
                actual = _unpack(json.loads(line))
                if not _equal(actual, expected, approximate=(task_id == "P047")):
                    return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--worker":
    try:
        _worker(sys.argv[2])
    except BaseException:
        os._exit(1)
