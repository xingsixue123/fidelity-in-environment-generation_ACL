"""Deterministic, subprocess-isolated grader for the twenty supplied tasks.

Only verify() is public.  This file is self-contained and needs no source task
files or reference implementations at grading time.
"""

import collections
import itertools
import json
import math
import os
import random
import signal
import subprocess
import sys
import tempfile


_FUNCTIONS = {
    "P015": "string_sequence", "P019": "sort_numbers",
    "P028": "concatenate", "P035": "max_element",
    "P043": "pairs_sum_to_zero", "P047": "median", "P053": "add",
    "P055": "fib", "P064": "vowels_count", "P075": "is_multiply_prime",
    "P077": "iscube", "P095": "check_dict_case",
    "P107": "even_odd_palindrome", "P111": "histogram",
    "P116": "sort_array", "P121": "solution", "P125": "split_words",
    "P131": "digits", "P132": "is_nested", "P160": "do_algebra",
}
_TIMEOUT = 8.0
_MAX_RESULT_BYTES = 8 * 1024 * 1024


def _pack(value):
    """JSON-safe typed values, including dictionaries with non-string keys."""
    if value is None:
        return ["n", None]
    if isinstance(value, bool):
        return ["b", value]
    if isinstance(value, int):
        return ["i", str(value)]
    if isinstance(value, float):
        return ["f", value]
    if isinstance(value, str):
        return ["s", value]
    if isinstance(value, list):
        return ["l", [_pack(x) for x in value]]
    if isinstance(value, tuple):
        return ["t", [_pack(x) for x in value]]
    if isinstance(value, dict):
        return ["d", [[_pack(k), _pack(v)] for k, v in value.items()]]
    raise TypeError("Unsupported test value")


def _unpack(value):
    if type(value) is not list or len(value) != 2:
        raise ValueError("Invalid result encoding")
    tag, data = value
    if tag == "n" and data is None:
        return None
    if tag == "b" and type(data) is bool:
        return data
    if tag == "i" and type(data) is str:
        return int(data)
    if tag == "f" and type(data) in (int, float) and math.isfinite(data):
        return float(data)
    if tag == "s" and type(data) is str:
        return data
    if tag in ("l", "t") and type(data) is list:
        items = [_unpack(x) for x in data]
        return items if tag == "l" else tuple(items)
    if tag == "d" and type(data) is list:
        result = {}
        for pair in data:
            if type(pair) is not list or len(pair) != 2:
                raise ValueError("Invalid dictionary entry")
            key, val = map(_unpack, pair)
            if key in result:
                raise ValueError("Duplicate result key")
            result[key] = val
        return result
    raise ValueError("Invalid result type")


def _equal(actual, expected):
    if type(expected) is bool:
        return type(actual) is bool and actual == expected
    if type(expected) in (int, float):
        # Exact numeric equality accepts, e.g., 3 and 3.0, but never True.
        return type(actual) in (int, float) and actual == expected
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, (list, tuple)):
        return len(actual) == len(expected) and all(
            _equal(a, b) for a, b in zip(actual, expected)
        )
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            _equal(actual[k], expected[k]) for k in expected
        )
    return actual == expected


def _is_cube(n):
    target = abs(n)
    lo, hi = 0, 1 << ((target.bit_length() + 2) // 3)
    while lo <= hi:
        mid = (lo + hi) // 2
        cube = mid * mid * mid
        if cube == target:
            return True
        if cube < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return False


def _nested(text):
    # A completed pair is nested if it contains a previously completed pair.
    stack = []
    for char in text:
        if char == "[":
            stack.append(False)
        elif stack:
            contains_pair = stack.pop()
            if contains_pair:
                return True
            if stack:
                stack[-1] = True
    return False


def _algebra(operators, operands):
    """Independent shunting-yard oracle, with bounded generated arithmetic."""
    precedence = {"+": 1, "-": 1, "*": 2, "//": 2, "**": 3}
    values, pending = [operands[0]], []

    def reduce_once():
        op = pending.pop()
        right, left = values.pop(), values.pop()
        if op == "+":
            answer = left + right
        elif op == "-":
            answer = left - right
        elif op == "*":
            answer = left * right
        elif op == "//":
            if right == 0:
                raise ValueError("Undefined division")
            answer = left // right
        else:
            if not 0 <= right <= 128 or left.bit_length() * right > 2048:
                raise ValueError("Outside generated power budget")
            answer = left ** right
        if abs(answer).bit_length() > 2048:
            raise ValueError("Outside generated integer budget")
        values.append(answer)

    for op, operand in zip(operators, operands[1:]):
        while pending and (
            precedence[pending[-1]] > precedence[op]
            or (precedence[pending[-1]] == precedence[op] and op != "**")
        ):
            reduce_once()
        pending.append(op)
        values.append(operand)
    while pending:
        reduce_once()
    return values[0]


def _cases(task_id):
    rng = random.Random(0x5EED_2026 + int(task_id[1:]))
    cases = []

    def add(args, answer):
        cases.append((args, answer))

    def words(alphabet, maximum, minimum=0):
        for size in range(minimum, maximum + 1):
            yield from itertools.product(alphabet, repeat=size)

    if task_id == "P015":
        ns = list(range(65)) + [99, 100, 127, 255, 256, 999, 1000, 2000]
        ns += [rng.randrange(2001) for _ in range(35)]
        for n in ns:
            add((n,), " ".join(str(i) for i in range(n + 1)))

    elif task_id == "P019":
        names = "zero one two three four five six seven eight nine".split()
        inputs = ["", " ", "   ", "three one five", " ".join(names),
                  " ".join(reversed(names)), "  nine zero  one   zero  "]
        inputs += [" ".join(t) for t in words([names[i] for i in (0, 1, 2, 9)], 4)]
        for _ in range(180):
            tokens = rng.choices(names, k=rng.randrange(101))
            inputs.append(" " * rng.randrange(3) +
                          (" " * rng.randrange(1, 4)).join(tokens) +
                          " " * rng.randrange(3))
        for text in inputs:
            counts = collections.Counter(text.split())
            add((text,), " ".join(w for w in names for _ in range(counts[w])))

    elif task_id == "P028":
        inputs = [[], [""], ["a", "b", "c"], ["", "alpha", "", "beta", ""],
                  ["\0", "\n", "\t", "é", "e\u0301", "🙂"],
                  ["x" * 10000, "end"], [str(i) for i in range(256)]]
        inputs += [list(t) for t in words(["", "a", "bc", "\n", "Ω"], 3)]
        for _ in range(150):
            inputs.append(["".join(rng.choices("ab Z9\t\n\0éΩ🙂", k=rng.randrange(25)))
                           for _ in range(rng.randrange(65))])
        for values in inputs:
            add((values,), "".join(values))

    elif task_id == "P035":
        inputs = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
                  [-10**100, -10**101], [10**100, 10**100 + 1],
                  [-1e120, -1e100, -1e110], [0.5, 0.25, -0.25],
                  [""], ["9", "10", "2"], ["apple", "Zoo", "zoo", "Ω"]]
        inputs += [list(t) for t in words([-3, -1, 0, 2], 4, 1)]
        for _ in range(180):
            values = [rng.randrange(-10**12, 10**12) for _ in range(rng.randrange(1, 101))]
            if rng.randrange(3) == 0:
                values = [v / 4 for v in values]
            inputs.append(values)
        for values in inputs:
            add((values,), sorted(values)[-1])

    elif task_id == "P043":
        inputs = [[], [0], [0, 0], [0, 1], [1], [1, 3, 5, 0], [1, 3, -2, 1],
                  [2, 4, -5, 3, 5, 7], [10**100, 3, -10**100],
                  [2**64, -(2**64) + 1]]
        inputs += [list(t) for t in words([-2, -1, 0, 1, 2], 5)]
        for index in range(180):
            values = [rng.randrange(1, 10000) for _ in range(rng.randrange(81))]
            if index % 3 == 0:
                values = [-v for v in values]
            elif index % 3 == 1:
                values = [v * rng.choice([-1, 1]) for v in values]
                if values:
                    values.append(-rng.choice(values))
                rng.shuffle(values)
            inputs.append(values)
        for values in inputs:
            answer = any(values[i] + values[j] == 0
                         for i in range(len(values)) for j in range(i + 1, len(values)))
            add((values,), answer)

    elif task_id == "P047":
        inputs = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [0],
                  [1, 2], [-2, -1], [1, 100, 2, 3], [1, 1, 1, 10, 100],
                  [0.25, 0.5], [-1e100, 1e100], [10**20, 10**20 + 2]]
        inputs += [list(t) for t in words([-2, -1, 0, 1, 3], 4, 1)]
        for _ in range(180):
            values = [rng.randrange(-100000, 100001) for _ in range(rng.randrange(1, 101))]
            if rng.randrange(2):
                values = [v / 4 for v in values]
            inputs.append(values)
        for values in inputs:
            ordered = sorted(values)
            middle = len(values) // 2
            answer = (ordered[middle] if len(values) % 2 else
                      (ordered[middle - 1] + ordered[middle]) / 2)
            add((values,), answer)

    elif task_id == "P053":
        inputs = list(itertools.product(range(-12, 13), repeat=2))
        for a in [2**31, 2**53 + 1, 2**63, 10**100]:
            inputs.extend([(a, 1), (-a, -1), (a, -a), (a, a), (-a, a - 1)])
        inputs += [(rng.randrange(-2**150, 2**150), rng.randrange(-2**150, 2**150))
                   for _ in range(180)]
        for a, b in inputs:
            add((a, b), a + b)

    elif task_id == "P055":
        table = [0, 1]
        for _ in range(249):
            table.append(table[-1] + table[-2])
        ns = list(range(101)) + [125, 150, 200, 249, 250]
        ns += [rng.randrange(251) for _ in range(45)]
        for n in ns:
            add((n,), table[n])

    elif task_id == "P064":
        inputs = ["abcde", "ACEDY", "y", "Y", "yy", "YYY", "yby", "YbY",
                  "sky", "rhythm", "system", "queue", "AEIOU", "aEiOuY", "YET"]
        inputs += list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")
        inputs += ["".join(t) for t in words("aeiouybAEIOUYB", 3, 1)]
        for _ in range(160):
            inputs.append("".join(rng.choices("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ",
                                               k=rng.randrange(1, 201))))
        for text in inputs:
            lower = text.lower()
            add((text,), sum(c in "aeiou" for c in lower) + int(lower.endswith("y")))

    elif task_id == "P075":
        primes = [p for p in range(2, 100) if all(p % d for d in range(2, math.isqrt(p) + 1))]
        products = {a * b * c for a in primes for b in primes for c in primes if a * b * c < 100}
        for a in list(range(-100, 100)) + [-10**100, -10**9]:
            add((a,), a in products)

    elif task_id == "P077":
        inputs = list(range(-2048, 2049))
        roots = list(range(101)) + [127, 128, 999, 1000, 1001, 65535, 65536,
                                     10**6, 10**9, 10**12]
        roots += [rng.randrange(10**9) for _ in range(100)]
        for root in roots:
            for delta in [-2, -1, 0, 1, 2]:
                inputs.extend([root**3 + delta, -(root**3 + delta)])
        inputs += [2**63 - 1, -(2**63), 2**63, 2**64 - 1]
        inputs += [rng.randrange(-10**30, 10**30) for _ in range(150)]
        for a in inputs:
            add((a,), _is_cube(a))

    elif task_id == "P095":
        inputs = [{}, {"a": "apple", "b": "banana"},
                  {"a": 1, "A": 2, "B": 3}, {"a": 0, 8: "banana"},
                  {"Name": "John", "Age": "36", "City": "Houston"},
                  {"STATE": "NC", "ZIP": "12345"}]
        keys = ["a", "b", "A", "B", "aA", "Name", "", "123", "!", "a1", "A1",
                " a ", " A ", "é", "É", "ß", "Σ", "σ", "中文", "Ⅰ", "ⅰ",
                0, 1, -5, None, ("a",), True]
        vals = [None, "A", "a", 0, 42, [], {"ignored": "VALUE"}]
        for key in keys:
            inputs.append({key: rng.choice(vals)})
        for first, second in itertools.product(keys, repeat=2):
            inputs.append({first: "LOWER", second: "upper"})
        for _ in range(240):
            inputs.append({k: rng.choice(vals) for k in rng.sample(keys, rng.randrange(1, 10))})
        for mapping in inputs:
            answer = bool(mapping) and (
                all(isinstance(k, str) and k.islower() for k in mapping)
                or all(isinstance(k, str) and k.isupper() for k in mapping))
            add((mapping,), answer)

    elif task_id == "P107":
        even, odd = 0, 0
        for n in range(1, 1001):
            digits = str(n)
            if digits == digits[::-1]:
                if n % 2:
                    odd += 1
                else:
                    even += 1
            add((n,), (even, odd))

    elif task_id == "P111":
        inputs = ["", " ", "   ", "a b c", "a b b a", "a b c a b", "b b b b a",
                  "a", "z z z a a b b", "  a  b   a  "]
        inputs += [" ".join(t) for t in words("abc", 5)]
        for _ in range(200):
            alphabet = rng.sample(list("abcdefghijklmnopqrstuvwxyz"), rng.randrange(1, 27))
            tokens = rng.choices(alphabet, k=rng.randrange(121))
            inputs.append(" " * rng.randrange(3) +
                          (" " * rng.randrange(1, 4)).join(tokens) +
                          " " * rng.randrange(3))
        for text in inputs:
            counts = collections.Counter(text.split())
            high = max(counts.values(), default=0)
            add((text,), {k: n for k, n in counts.items() if n == high})

    elif task_id == "P116":
        inputs = [[], [0], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4],
                  [8, 3, 2, 7, 4, 0, 1], [3, 3, 2, 2, 0, 0],
                  [2**256, 2**128 - 1, 2**64, 2**64 + 1, 0, 1],
                  list(range(127, -1, -1))]
        inputs += [list(t) for t in words([0, 1, 2, 3, 4, 7, 8], 4)]
        for _ in range(160):
            pool = [rng.randrange(2**70) for _ in range(12)]
            pool += [1 << rng.randrange(100) for _ in range(12)]
            inputs.append(rng.choices(pool, k=rng.randrange(101)))
        for values in inputs:
            add((values,), sorted(values, key=lambda n: (n.bit_count(), n)))

    elif task_id == "P121":
        inputs = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321],
                  [-5, 7, -3, 11], [0, 1, 0, 3],
                  [10**100 + 1, 10**100 + 3, -(10**100 + 5)]]
        inputs += [list(t) for t in words([-3, -2, 0, 1, 2, 5], 4, 1)]
        for _ in range(200):
            inputs.append([rng.randrange(-10**12, 10**12) for _ in range(rng.randrange(1, 151))])
        for values in inputs:
            add((values,), sum(v for i, v in enumerate(values) if i % 2 == 0 and v % 2 != 0))

    elif task_id == "P125":
        inputs = ["", "Hello world!", "Hello,world!", "abcdef", "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
                  "abcdefghijklmnopqrstuvwxyz", "a,b c,d", "a, b", ",", ",,", ",a,", "a,,b",
                  "  a   b  ", "\ta\tb\t", "a\nb", "a\rb", "\r\n", "  ,  ", "12345!?",
                  "bbbDDDzzz", "!b?d!f?", "Hello\tworld!", "Hello,world\nagain"]
        inputs += [chr(i) for i in range(32, 127)]
        inputs += ["".join(t) for t in words(["a", "b", "Z", ",", " ", "\t"], 4)]
        for _ in range(240):
            alphabet = rng.choice([
                "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!?",
                "abCD0123,!;", "abCD0123,!; \t\n\r"])
            inputs.append("".join(rng.choices(alphabet, k=rng.randrange(161))))
        for text in inputs:
            if any(c in " \t\n\r" for c in text):
                answer = text.split()
            elif "," in text:
                answer = text.split(",")
            else:
                answer = sum(c in "bdfhjlnprtvxz" for c in text)
            add((text,), answer)

    elif task_id == "P131":
        inputs = list(range(1, 2001))
        inputs += [235, 24680, 1001, 10507, 9999999999999999,
                   int("9" * 200), int("20" * 100), int("1234567890" * 20)]
        for index in range(240):
            alphabet = "02468" if index % 3 == 0 else "0123456789"
            inputs.append(int(rng.choice("2468" if index % 3 == 0 else "123456789") +
                              "".join(rng.choices(alphabet, k=rng.randrange(150)))))
        for n in inputs:
            odd = [int(c) for c in str(n) if c in "13579"]
            add((n,), math.prod(odd) if odd else 0)

    elif task_id == "P132":
        inputs = ["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[",
                  "[][][]", "[[[]", "[[]", "]][[]][[", "[" * 200, "]" * 200,
                  "[]" * 100, "[" * 100 + "]" * 100,
                  "[" * 100 + "]", "[" * 100 + "]]", "[" + "[]" * 100 + "]"]
        inputs += ["".join(t) for t in words("[]", 11)]
        for _ in range(240):
            inputs.append("".join(rng.choices("[]", k=rng.randrange(161))))
        for text in inputs:
            add((text,), _nested(text))

    elif task_id == "P160":
        operations = ["+", "-", "*", "//", "**"]
        inputs = [(["+", "*", "-"], [2, 3, 4, 5]),
                  (["**", "**"], [2, 3, 2]), (["**", "**"], [2, 2, 3]),
                  (["//", "*"], [9, 2, 2]), (["*", "//"], [9, 2, 4]),
                  (["-", "//"], [1, 7, 2]), (["-", "-"], [10, 3, 2]),
                  (["**"], [0, 0]), (["**", "**"], [0, 0, 0]),
                  (["//"], [2**100 + 3, 3]), (["+"], [10**100, 1]),
                  (["**", "//", "-"], [3, 40, 7, 10])]
        for op in operations:
            for operands in itertools.product(range(13), repeat=2):
                inputs.append(([op], list(operands)))
        for ops in itertools.product(operations, repeat=2):
            for operands in itertools.product([0, 1, 2, 3, 5], repeat=3):
                inputs.append((list(ops), list(operands)))
        for ops in itertools.product(operations, repeat=3):
            for operands in [[2, 3, 2, 2], [9, 2, 3, 2], [0, 1, 2, 3], [12, 5, 3, 2]]:
                inputs.append((list(ops), operands[:]))
        for _ in range(650):
            size = rng.randrange(2, 10)
            ops = rng.choices(operations, weights=[3, 3, 3, 3, 1], k=size - 1)
            operands = [rng.randrange(16) for _ in range(size)]
            inputs.append((ops, operands))
        for ops, operands in inputs:
            try:
                answer = _algebra(ops, operands)
            except ValueError:
                continue
            add((ops, operands), answer)

    else:
        raise ValueError("Unknown task")

    # Vary call order, and repeat a few inputs to expose stale state.  Each call's
    # arguments are independently decoded in the worker; in-place changes are OK.
    rng.shuffle(cases)
    cases.extend(cases[:min(12, len(cases))])
    return cases


_WORKER = r'''
import json
import math
import numbers
import os
import resource
import sys
import types

# Limits apply before importing or executing any submission code.
resource.setrlimit(resource.RLIMIT_CPU, (7, 8))
resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

def unpack(value):
    tag, data = value
    if tag == "n": return None
    if tag == "b": return data
    if tag == "i": return int(data)
    if tag == "f": return data
    if tag == "s": return data
    if tag == "l": return [unpack(x) for x in data]
    if tag == "t": return tuple(unpack(x) for x in data)
    if tag == "d": return {unpack(k): unpack(v) for k, v in data}
    raise ValueError("Bad input")

def pack(value, depth=0):
    if depth > 40:
        raise ValueError("Excessive result nesting")
    if value is None:
        return ["n", None]
    kind = type(value)
    if isinstance(value, bool) or (kind.__module__.startswith("numpy") and
                                   kind.__name__ in ("bool", "bool_")):
        return ["b", bool(value)]
    if isinstance(value, numbers.Integral):
        return ["i", str(int(value))]
    if isinstance(value, numbers.Real):
        value = float(value)
        if not math.isfinite(value):
            raise ValueError("Non-finite result")
        return ["f", value]
    if isinstance(value, str):
        if len(value) > 1000000:
            raise ValueError("Oversized result")
        return ["s", str(value)]
    if isinstance(value, (list, tuple)):
        if len(value) > 100000:
            raise ValueError("Oversized result")
        return ["l" if isinstance(value, list) else "t",
                [pack(x, depth + 1) for x in value]]
    if isinstance(value, dict):
        if len(value) > 100000:
            raise ValueError("Oversized result")
        return ["d", [[pack(k, depth + 1), pack(v, depth + 1)] for k, v in value.items()]]
    raise TypeError("Unsupported return type")

def main():
    payload = json.load(sys.stdin)
    # A private result descriptor keeps print(), os.write(1, ...), and stderr
    # out of the machine-readable channel.  Expected answers never enter here.
    result = os.fdopen(int(sys.argv[1]), "w", encoding="utf-8")
    module = types.ModuleType("submission")
    module.__file__ = os.path.join(os.getcwd(), "submission.py")
    sys.modules["submission"] = module
    with open(module.__file__, "r", encoding="utf-8") as source:
        compiled = compile(source.read(), module.__file__, "exec")
    exec(compiled, module.__dict__)
    function = module.__dict__.get(payload["function"])
    if not callable(function):
        raise TypeError("Missing callable")
    # Stream records so repeated oversized outputs cannot build up in memory.
    for encoded_args in payload["args"]:
        actual = function(*unpack(encoded_args))
        record = json.dumps(pack(actual), ensure_ascii=True, allow_nan=False,
                            separators=(",", ":"))
        result.write(record + "\n")
    result.flush()
    result.close()

try:
    main()
except BaseException:
    os._exit(1)
'''


def _stop_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        pass
    try:
        process.wait(timeout=1)
    except BaseException:
        pass


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; never execute the submission in this process."""
    process = None
    try:
        if type(task_id) is not str or task_id not in _FUNCTIONS or type(code) is not str:
            return "FAIL"
        cases = _cases(task_id)
        payload = json.dumps({"function": _FUNCTIONS[task_id],
                              "args": [_pack(args) for args, _ in cases]},
                             ensure_ascii=True, allow_nan=False,
                             separators=(",", ":")).encode("utf-8")
        # Keep all temporary work beside this deliverable and remove it afterward.
        base = os.path.dirname(os.path.abspath(__file__))
        with tempfile.TemporaryDirectory(prefix=".verify-", dir=base) as directory:
            source_path = os.path.join(directory, "submission.py")
            with open(source_path, "w", encoding="utf-8") as source:
                source.write(code)
            result_path = os.path.join(directory, "results.jsonl")
            env = dict(os.environ)
            env.update({"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                        "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                        "VECLIB_MAXIMUM_THREADS": "1"})
            with open(result_path, "w+b") as result_file:
                process = subprocess.Popen(
                    [sys.executable, "-I", "-B", "-c", _WORKER, str(result_file.fileno())],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    cwd=directory, env=env, pass_fds=(result_file.fileno(),),
                    start_new_session=True,
                )
                try:
                    process.communicate(input=payload, timeout=_TIMEOUT)
                    returncode = process.returncode
                finally:
                    # Also terminate children that outlive a completed submission.
                    _stop_process_group(process)
                if returncode != 0:
                    return "FAIL"
                result_file.seek(0, os.SEEK_END)
                if result_file.tell() > _MAX_RESULT_BYTES:
                    return "FAIL"
                result_file.seek(0)
                for _, expected in cases:
                    line = result_file.readline(_MAX_RESULT_BYTES + 1)
                    if not line or not _equal(_unpack(json.loads(line)), expected):
                        return "FAIL"
                if result_file.read(1):
                    return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
    finally:
        if process is not None and process.poll() is None:
            _stop_process_group(process)
