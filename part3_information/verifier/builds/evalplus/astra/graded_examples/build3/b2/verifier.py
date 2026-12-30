"""Deterministic function-task grader. Public entry point: verify(task_id, code)."""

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


_NAMES = {
    "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
    "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
    "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
    "P121": "solution", "P125": "split_words", "P131": "digits",
    "P132": "is_nested", "P160": "do_algebra",
}
_PER_CALL_SECONDS = 4.0
_WALL_SECONDS = 12.0
_MAX_RESULT_BYTES = 8 * 1024 * 1024


def _pack(value, depth=0):
    """A typed JSON wire format; never deserialize candidate-controlled pickle."""
    if depth > 24:
        raise ValueError("result is too deeply nested")
    if value is None:
        return ["none", None]
    if isinstance(value, str):
        return ["str", str(value)]
    if isinstance(value, numbers.Integral):
        return ["num", int(value)]
    if isinstance(value, numbers.Real):
        value = float(value)
        if not math.isfinite(value):
            raise ValueError("non-finite result")
        return ["num", value]
    # numpy.bool_ is not registered as numbers.Integral.
    if type(value).__module__ == "numpy" and type(value).__name__ == "bool_":
        return ["num", int(bool(value))]
    if isinstance(value, (list, tuple)):
        tag = "list" if isinstance(value, list) else "tuple"
        return [tag, [_pack(item, depth + 1) for item in value]]
    if isinstance(value, dict):
        return ["dict", [[_pack(k, depth + 1), _pack(v, depth + 1)]
                         for k, v in value.items()]]
    raise TypeError("unsupported return type")


def _unpack(value, depth=0):
    if depth > 24 or type(value) is not list or len(value) != 2:
        raise ValueError("invalid wire value")
    tag, data = value
    if tag == "none" and data is None:
        return None
    if tag == "str" and type(data) is str:
        return data
    if tag == "num" and type(data) in (int, float):
        if type(data) is float and not math.isfinite(data):
            raise ValueError("non-finite number")
        return data
    if tag in ("list", "tuple") and type(data) is list:
        result = [_unpack(item, depth + 1) for item in data]
        return tuple(result) if tag == "tuple" else result
    if tag == "dict" and type(data) is list:
        result = {}
        for pair in data:
            if type(pair) is not list or len(pair) != 2:
                raise ValueError("invalid dictionary item")
            key, val = (_unpack(item, depth + 1) for item in pair)
            if key in result:
                raise ValueError("duplicate dictionary key")
            result[key] = val
        return result
    raise ValueError("invalid wire tag")


def _cube(n):
    n = abs(n)
    lo, hi = 0, 1 << ((n.bit_length() + 2) // 3)
    while lo <= hi:
        mid = (lo + hi) // 2
        v = mid * mid * mid
        if v == n:
            return True
        if v < n:
            lo = mid + 1
        else:
            hi = mid - 1
    return False


def _nested(s):
    # A completed matched interval must contain another completed interval.
    openings = []
    previous_left = -1
    for i, c in enumerate(s):
        if c == "[":
            openings.append(i)
        elif openings:
            left = openings.pop()
            if previous_left > left:
                return True
            previous_left = left
    return False


def _algebra(ops, operands):
    """Independent shunting-yard oracle, with bounded intermediate integers."""
    precedence = {"+": 1, "-": 1, "*": 2, "//": 2, "**": 3}
    values, pending = [operands[0]], []

    def reduce_one():
        op = pending.pop()
        b, a = values.pop(), values.pop()
        if op == "+":
            result = a + b
        elif op == "-":
            result = a - b
        elif op == "*":
            result = a * b
        elif op == "//":
            result = a // b
        else:
            if b < 0 or (abs(a) > 1 and b > 4096):
                raise ValueError("oversized power")
            result = a ** b
        if result.bit_length() > 4096:
            raise ValueError("oversized intermediate")
        values.append(result)

    for op, operand in zip(ops, operands[1:]):
        while pending and (precedence[pending[-1]] > precedence[op] or
                           (precedence[pending[-1]] == precedence[op] and op != "**")):
            reduce_one()
        pending.append(op)
        values.append(operand)
    while pending:
        reduce_one()
    return values[0]


@functools.lru_cache(maxsize=20)
def _cases(task_id):
    """Return (argument tuple, expected result) pairs, generated without submissions."""
    rng = random.Random(741903 + int(task_id[1:]))
    cases = []

    def add(args, expected):
        cases.append((args, expected))

    if task_id == "P015":
        ns = list(range(51)) + [63, 99, 100, 127, 200, 255, 256, 511, 999, 1024, 4096]
        ns += [rng.randrange(501) for _ in range(30)]
        for n in ns:
            add((n,), " ".join(map(str, range(n + 1))))

    elif task_id == "P019":
        words = "zero one two three four five six seven eight nine".split()
        inputs = ["", " ", "   ", "three one five", "two two three three four five six",
                  "nine eight seven six five four three two one zero", "eight seven",
                  "  two  one   two zero "] + words
        inputs += [a + " " + b for a in words for b in words]
        for _ in range(150):
            tokens = [rng.choice(words) for _ in range(rng.randrange(151))]
            inputs.append(rng.choice([" ", "  ", "   "]).join(tokens))
        for s in inputs:
            add((s,), " ".join(sorted(s.split(), key=words.index)))

    elif task_id == "P028":
        inputs = [[], [""], ["", "", ""], ["a", "b", "c"], ["ab", "c", "de"],
                  [" ", "\t", "\n", "\x00"], ["é", "中", "🙂", "e\u0301"],
                  ["foo", "", "bar", "foo"], ["x"] * 3000, ["a" * 5000, "b" * 5000]]
        alphabet = "abXYZ09 ,\n\t\x00é中🙂"
        for _ in range(160):
            inputs.append(["".join(rng.choices(alphabet, k=rng.randrange(30)))
                           for _ in range(rng.randrange(65))])
        for strings in inputs:
            add((strings,), "".join(strings))

    elif task_id == "P035":
        inputs = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
                  [-1, -2, -3, -4, -5], [-999], [0], [4, 4, 4],
                  [1, 3, 3, 5, 6, 6, 6, 8, 8, 9, 9, 9, 9, 10, 10, 10, 12, 12,
                   13, 13, 13, 13, 13, 14, 14, 15, 15, 15, 17, 17, 18, 19, 20],
                  [0.25, -0.5, 0.125], [-1.25, -1.5], [10**100, 10**100 - 1],
                  [-10**100, -10**99], list(range(512)), list(range(511, -1, -1))]
        for _ in range(180):
            a = [rng.randrange(-100000, 100001) for _ in range(rng.randrange(1, 100))]
            if rng.randrange(4) == 0:
                a = [x / 4 for x in a]
            inputs.append(a)
        for a in inputs:
            add((a,), max(a))

    elif task_id == "P043":
        inputs = [[], "", [0], [0, 0], [1, 3, 5, 0], [1, 3, -2, 1],
                  [1, 2, 3, 7], [2, 4, -5, 3, 5, 7], [1], [-1, 1],
                  [10**80, -(10**80)], list(range(1, 251)), [-2, -2, 2]]
        for length in range(5):
            inputs.extend(map(list, itertools.product(range(-2, 3), repeat=length)))
        for _ in range(160):
            inputs.append([rng.randrange(-100, 101) for _ in range(rng.randrange(61))])
        for a in inputs:
            add((a,), any(a[i] + a[j] == 0 for i in range(len(a))
                          for j in range(i + 1, len(a))))

    elif task_id == "P047":
        inputs = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1], [-7], [0],
                  [1, 2], [-2, -1], [1, 100, 2, 3], [3, 3, 3, 3],
                  [0.25, 1.5], [-1.25, -0.5, 0.75, 3.0], [10**20, 10**20 + 2]]
        for length in range(1, 101):
            for _ in range(2):
                a = [rng.randrange(-1000, 1001) for _ in range(length)]
                if length % 3 == 0:
                    a = [x / 4 for x in a]
                inputs.append(a)
        for a in inputs:
            s = sorted(a)
            n = len(s)
            result = s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2
            add((a,), result)

    elif task_id == "P053":
        for x, y in itertools.product(range(-10, 11), repeat=2):
            add((x, y), x + y)
        for x, y in [(2, 3), (5, 7), (10**100, 1), (-10**100, 10**100),
                     (2**53, 1), (2**63 - 1, 1), (2**64, 2**64)]:
            add((x, y), x + y)
        for _ in range(150):
            bits = rng.choice([8, 31, 32, 53, 63, 64, 128, 256])
            x, y = [rng.getrandbits(bits) * rng.choice([-1, 1]) for _ in range(2)]
            add((x, y), x + y)

    elif task_id == "P055":
        values = [0, 1]
        for _ in range(499):
            values.append(values[-1] + values[-2])
        for n in [0, 1, 2, 10, 8, 63] + list(range(101)) + [128, 150, 200, 256, 300, 500, 1, 63]:
            add((n,), values[n])

    elif task_id == "P064":
        inputs = ["", "abcde", "ACEDY", "why", "y", "Y", "yy", "YyY", "yab",
                  "ayb", "ayy", "YELLOW", "rhythm", "rhythmy", "aeiouAEIOU",
                  "bcd", "a" * 2048, "y" * 2048, "aeiouy" * 100]
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        inputs += list(alphabet)
        for _ in range(200):
            inputs.append("".join(rng.choices(alphabet, k=rng.randrange(257))))
        for s in inputs:
            lower = s.lower()
            add((s,), sum(c in "aeiou" for c in lower) + int(lower.endswith("y")))

    elif task_id == "P075":
        primes = [p for p in range(2, 100) if all(p % d for d in range(2, math.isqrt(p) + 1))]
        products = {a * b * c for a, b, c in itertools.combinations_with_replacement(primes, 3)
                    if a * b * c < 100}
        for n in [-98, 30, 8, 27, 0, 1, -10**12] + list(range(-200, 100)):
            add((n,), n in products)

    elif task_id == "P077":
        inputs = [1, 2, -1, 64, 0, 180, 987654321, 99999999999999999999999999]
        inputs += list(range(-512, 513))
        roots = [3, 4, 5, 10, 31, 99, 100, 127, 255, 999983, 10**6, 2**21 + 1,
                 10**8, 10**12 + 39, 2**53 + 1, 10**24, 2**80 + 123]
        roots += [rng.randrange(1, 10**10) for _ in range(40)]
        for root in roots:
            for delta in [-2, -1, 0, 1, 2]:
                inputs.extend([root**3 + delta, -(root**3 + delta)])
        for n in inputs:
            add((n,), _cube(n))

    elif task_id == "P095":
        inputs = [{}, {"a": "apple", "b": "banana"}, {"a": 1, "A": 2, "B": 3},
                  {"a": 1, 8: 2}, {"Name": "John", "Age": "36", "City": "Houston"},
                  {"STATE": "NC", "ZIP": "12345"}, {"p": 1, "5": 2, "a": 3},
                  {"": 1}, {"123": 0}, {"!": 1}, {"a1": 0, "b-c": None},
                  {"A1": [], "B-C": {}}, {None: "a"}, {(1, 2): "a"}, {False: "a"},
                  {"é": 1, "α": 2}, {"É": 1, "Ω": 2}, {"中": 1}, {"a": "UPPER"}]
        keys = ["a", "b", "abc", "A", "B", "ABC", "Ab", "aB", "", "0", "_",
                "a1", "1A", " a ", " A ", "é", "É", "中", 4, -1, 1.5, None, ("a",)]
        inputs += [{key: "ignored"} for key in keys]
        for _ in range(200):
            inputs.append({k: rng.choice([None, 0, "a", "A", "Aa"])
                           for k in rng.sample(keys, rng.randrange(1, 8))})
        for d in inputs:
            result = bool(d) and (all(isinstance(k, str) and k.islower() for k in d) or
                                  all(isinstance(k, str) and k.isupper() for k in d))
            add((d,), result)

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
        inputs = ["", " ", "   ", "a b c", "a b b a", "a b c a b", "b b b b a",
                  "z", "z z a", "a a z z b", "  a   b a ",
                  " ".join("abcdefghijklmnopqrstuvwxyz"), " ".join(["a"] * 2000)]
        for _ in range(200):
            letters = rng.sample(list("abcdefghijklmnopqrstuvwxyz"), rng.randrange(1, 15))
            tokens = rng.choices(letters, k=rng.randrange(151))
            inputs.append(rng.choice([" ", "  ", "   "]).join(tokens))
        for s in inputs:
            counts = collections.Counter(s.split())
            high = max(counts.values(), default=0)
            add((s,), {k: v for k, v in counts.items() if v == high})

    elif task_id == "P116":
        inputs = [[1, 5, 2, 3, 4], [-2, -3, -4, -5, -6], [1, 0, 2, 3, 4], [],
                  [0, 0, 0], [7, 3, 1, 0, 8, 4, 2], [-1, 0, 1, -2, 2, -3, 3],
                  [3, 3, 1, 1, -3, -3], [2**100, 2**100 - 1, -(2**100), -(2**100 - 1)]]
        for length in range(4):
            inputs.extend(map(list, itertools.product(range(-3, 4), repeat=length)))
        for _ in range(160):
            inputs.append([rng.randrange(-10000, 10001) for _ in range(rng.randrange(81))])
        for a in inputs:
            add((a,), sorted(a, key=lambda x: (abs(x).bit_count(), x)))

    elif task_id == "P121":
        inputs = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321],
                  [-3, -5, -7, -9], [10**50 + 1, 0, -(10**50) + 1]]
        for length in range(1, 5):
            inputs.extend(map(list, itertools.product(range(-2, 3), repeat=length)))
        for _ in range(140):
            inputs.append([rng.randrange(-1000, 1001) for _ in range(rng.randrange(1, 151))])
        for a in inputs:
            add((a,), sum(x for i, x in enumerate(a) if i % 2 == 0 and x % 2 != 0))

    elif task_id == "P125":
        inputs = ["Hello world!", "Hello,world!", "abcdef", "Hello ,Helaabc123lo? rld  !",
                  "", " ", "   ", ",", ",,", ",a,", "a,,b", "a,b c,d", "a, b",
                  " a  b ", "a\t b\n c", "\t a\n", "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
                  "abcdefghijklmnopqrstuvwxyz", "13579!?", "bbbb", "zzzz", "aBcDeF",
                  "é 中 🙂", "é,中"]
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!?_-"
        inputs += list(alphabet)
        for _ in range(120):
            inputs.append("".join(rng.choices(alphabet, k=rng.randrange(101))))
        for _ in range(100):
            tokens = ["".join(rng.choices(alphabet, k=rng.randrange(12)))
                      for _ in range(rng.randrange(2, 15))]
            inputs.append(rng.choice([",", ",,", " ", "  "]).join(tokens))
        for s in inputs:
            if " " in s:
                result = s.split()
            elif "," in s:
                result = s.split(",")
            else:
                result = sum(c in "bdfhjlnprtvxz" for c in s)
            add((s,), result)

    elif task_id == "P131":
        inputs = [1, 4, 235, 2468, 204608, 13579, 11111, 99999, 100000, 1020304050]
        inputs += list(range(1, 1001))
        inputs += [int("9" * 80), int("24680" * 40), int("1234567890" * 20)]
        for _ in range(180):
            inputs.append(rng.randrange(1, 10**rng.randrange(1, 81)))
        for n in inputs:
            odds = [int(c) for c in str(n) if int(c) % 2]
            add((n,), math.prod(odds) if odds else 0)

    elif task_id == "P132":
        inputs = ["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[",
                  "[][][]", "", "[[", "]]", "[[[]", "[[[]]", "][[]]", "[[]]]",
                  "[]" * 200, "[" * 200, "]" * 200, "[" * 100 + "]" * 100]
        for length in range(11):
            inputs.extend("".join(s) for s in itertools.product("[]", repeat=length))
        for _ in range(160):
            inputs.append("".join(rng.choices("[]", k=rng.randrange(1, 201))))
        for s in inputs:
            add((s,), _nested(s))

    elif task_id == "P160":
        operations = ["+", "-", "*", "//", "**"]

        def expression(ops, operands):
            try:
                result = _algebra(ops, operands)
            except (ValueError, ZeroDivisionError):
                return
            add((list(ops), list(operands)), result)

        for ops, operands in [(["+", "*", "-"], [2, 3, 4, 5]),
                              (["**", "*", "+"], [2, 3, 4, 5]),
                              (["**", "**"], [2, 3, 2]),
                              (["//", "*"], [8, 3, 3]),
                              (["-", "//"], [0, 5, 2]),
                              (["-", "-"], [10, 6, 1]),
                              (["**"], [0, 0]), (["**"], [2, 128]),
                              (["*", "**"], [0, 2, 1000]),
                              (["//", "**"], [100, 2, 3]),
                              (["+", "*", "//", "-", "**"], [10, 7, 3, 2, 2, 3])]:
            expression(ops, operands)
        for op in operations:
            for a, b in itertools.product(range(11), repeat=2):
                expression([op], [a, b])
        for ops in itertools.product(operations, repeat=2):
            for operands in itertools.product(range(4), repeat=3):
                expression(ops, operands)
        for _ in range(600):
            n = rng.randrange(1, 9)
            expression(rng.choices(operations, k=n), [rng.randrange(7) for _ in range(n + 1)])

    else:
        raise ValueError("unknown task")
    # Repeated calls also catch implementations with leaking accumulator state.
    cases.extend(cases[:min(8, len(cases))])
    return cases


def _worker(request_path, result_path):
    """Only this child process loads or calls submitted Python."""
    import resource
    import types

    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (_MAX_RESULT_BYTES, _MAX_RESULT_BYTES))
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))

    def expired(signum, frame):
        os._exit(124)

    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, _PER_CALL_SECONDS)
    with open(request_path, encoding="utf-8") as stream:
        request = json.load(stream)
    module = types.ModuleType("submitted_program")
    module.__file__ = os.path.join(os.getcwd(), "submitted_program.py")
    sys.modules[module.__name__] = module
    compiled = compile(request["code"], module.__file__, "exec", dont_inherit=True)
    exec(compiled, module.__dict__)
    function = getattr(module, request["function"])
    if not callable(function):
        raise TypeError("entry point is not callable")
    results = []
    for encoded_args in request["arguments"]:
        signal.setitimer(signal.ITIMER_REAL, _PER_CALL_SECONDS)
        args = _unpack(encoded_args)
        results.append(_pack(function(*args)))
    signal.setitimer(signal.ITIMER_REAL, _PER_CALL_SECONDS)
    payload = json.dumps(results, ensure_ascii=True, allow_nan=False).encode("utf-8")
    if len(payload) > _MAX_RESULT_BYTES:
        raise ValueError("result output limit exceeded")
    with open(result_path, "xb") as stream:
        stream.write(payload)
    signal.setitimer(signal.ITIMER_REAL, 0)


def verify(task_id: str, code: str) -> str:
    """Return PASS/FAIL; malformed, failing or nonterminating submissions fail closed."""
    process = None
    try:
        if type(task_id) is not str or task_id not in _NAMES or type(code) is not str:
            return "FAIL"
        if len(code.encode("utf-8")) > 1024 * 1024:
            return "FAIL"
        cases = _cases(task_id)
        request = {"code": code, "function": _NAMES[task_id],
                   "arguments": [_pack(args) for args, _ in cases]}
        base = os.path.dirname(os.path.abspath(__file__))
        with tempfile.TemporaryDirectory(prefix=".verifier-", dir=base) as directory:
            request_path = os.path.join(directory, "request.json")
            result_path = os.path.join(directory, "result.json")
            with open(request_path, "w", encoding="utf-8") as stream:
                json.dump(request, stream, ensure_ascii=True, allow_nan=False)
            environment = os.environ.copy()
            environment.update({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                                "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                                "TMPDIR": directory, "TMP": directory, "TEMP": directory})
            command = [sys.executable, "-I", "-B", os.path.abspath(__file__),
                       "--worker", request_path, result_path]
            try:
                process = subprocess.Popen(command, cwd=directory, env=environment,
                                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                           stderr=subprocess.DEVNULL, start_new_session=True)
                process.wait(timeout=_WALL_SECONDS)
            finally:
                if process is not None:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=1)
            if process.returncode != 0:
                return "FAIL"
            with open(result_path, "rb") as stream:
                raw = stream.read(_MAX_RESULT_BYTES + 1)
            if len(raw) > _MAX_RESULT_BYTES:
                return "FAIL"
            results = json.loads(raw)
            if type(results) is not list or len(results) != len(cases):
                return "FAIL"
            for packed, (_, expected) in zip(results, cases):
                actual = _unpack(packed)
                if actual != expected:
                    return "FAIL"
            return "PASS"
    except BaseException:
        return "FAIL"


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--worker":
        try:
            _worker(sys.argv[2], sys.argv[3])
        except BaseException:
            os._exit(1)
    else:
        sys.exit("Import verifier and call verify(task_id, code).")
