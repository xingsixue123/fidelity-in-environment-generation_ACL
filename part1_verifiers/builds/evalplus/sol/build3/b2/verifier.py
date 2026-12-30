"""Subprocess based verifier for the twenty function tasks in this batch."""

import collections
import json
import random
import subprocess
import sys
import tempfile


FUNCTIONS = {
    "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
    "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
    "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
    "P121": "solution", "P125": "split_words", "P131": "digits",
    "P132": "is_nested", "P160": "do_algebra",
}


def _is_prime(x):
    return x >= 2 and all(x % d for d in range(2, int(x ** 0.5) + 1))


def _prime_product3(x):
    # Count factors with multiplicity; 2 * 2 * 2 qualifies.
    factors = 0
    for p in range(2, x + 1):
        if _is_prime(p):
            while x % p == 0:
                factors += 1
                x //= p
    return factors == 3


def _nested(s):
    # A nested valid subsequence exists exactly when "[[]]" is a subsequence.
    stage = 0
    for ch in s:
        if ch == "[[]]"[stage]:
            stage += 1
            if stage == 4:
                return True
    return False


def _expected(task, args):
    if task == "P015":
        return " ".join(map(str, range(args[0] + 1)))
    if task == "P019":
        names = "zero one two three four five six seven eight nine".split()
        return " ".join(sorted(args[0].split(), key=names.index))
    if task == "P028":
        return "".join(args[0])
    if task == "P035":
        return max(args[0])
    if task == "P043":
        seen = set()
        for x in args[0]:
            if -x in seen:
                return True
            seen.add(x)
        return False
    if task == "P047":
        a = sorted(args[0])
        n = len(a)
        return a[n // 2] if n % 2 else (a[n // 2 - 1] + a[n // 2]) / 2
    if task == "P053":
        return args[0] + args[1]
    if task == "P055":
        a, b = 0, 1
        for _ in range(args[0]):
            a, b = b, a + b
        return a
    if task == "P064":
        s = args[0].lower()
        return sum(c in "aeiou" for c in s) + (s.endswith("y"))
    if task == "P075":
        return _prime_product3(args[0])
    if task == "P077":
        x = args[0]
        return any(k ** 3 == x for k in range(-101, 102))
    if task == "P095":
        d = args[0]
        return bool(d) and (all(type(k) is str and k.islower() for k in d)
                            or all(type(k) is str and k.isupper() for k in d))
    if task == "P107":
        pals = [i for i in range(1, args[0] + 1) if str(i) == str(i)[::-1]]
        return (sum(i % 2 == 0 for i in pals), sum(i % 2 == 1 for i in pals))
    if task == "P111":
        counts = collections.Counter(args[0].split())
        largest = max(counts.values(), default=0)
        return {c: n for c, n in counts.items() if n == largest}
    if task == "P116":
        return sorted(args[0], key=lambda x: (x.bit_count(), x))
    if task == "P121":
        return sum(x for i, x in enumerate(args[0]) if i % 2 == 0 and x % 2)
    if task == "P125":
        s = args[0]
        if any(c.isspace() for c in s):
            return s.split()
        if "," in s:
            return s.split(",")
        return sum(c in "bdfhjlnprtvxz" for c in s)
    if task == "P131":
        odds = [int(c) for c in str(args[0]) if int(c) % 2]
        product = 1
        for x in odds:
            product *= x
        return product if odds else 0
    if task == "P132":
        return _nested(args[0])
    if task == "P160":
        ops, nums = args
        expr = "".join(str(n) + op for n, op in zip(nums, ops)) + str(nums[-1])
        return eval(expr, {"__builtins__": {}}, {})
    raise ValueError(task)


def _inputs(task):
    rng = random.Random(93021)
    if task == "P015":
        return [(n,) for n in [0, 1, 2, 5, 9, 10, 11, 25, 100]]
    if task == "P019":
        words = "zero one two three four five six seven eight nine".split()
        items = ["three one five", "zero", "nine zero nine", " ".join(reversed(words)),
                 " ".join(words), "two two one one", "eight seven eight six"]
        for _ in range(15):
            items.append(" ".join(rng.choices(words, k=rng.randint(1, 20))))
        return [(x,) for x in items]
    if task == "P028":
        return [(x,) for x in [[], [""], ["a", "b", "c"], ["ab", "", "cd"],
                              ["hello", " ", "world"], ["é", "中", "🙂"],
                              ["123", "4", "5"], ["x"] * 20]]
    if task == "P035":
        return [(x,) for x in [[1], [-3], [1, 2, 3], [5, 3, -5, 2, 123, 1],
                              [-9, -3, -7], [0, 0], [2.5, -1.5, 3.5],
                              [10**20, 5, -10**20], ["a", "z", "b"]]]
    if task == "P043":
        arrays = [[], [0], [0, 0], [1], [1, -1], [1, 1], [2, 4, -5, 3, 5, 7],
                  [1, 3, -2, 1], [-3, 2, 3], [2, 2, -2], [-8, 9, 8],
                  [7, 0, -7], [0, 1, 2, 3]]
        arrays += [[rng.randint(-10, 10) for _ in range(rng.randrange(0, 15))]
                   for _ in range(20)]
        return [(x,) for x in arrays]
    if task == "P047":
        return [(x,) for x in [[1], [3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20],
                              [1, 2], [2, 1], [-5, -1], [-7, -3, -1],
                              [4, 4, 4, 4], [0, -1, 1, 0], [10, 2, 8, 4],
                              [10**12, 2, 3]]]
    if task == "P053":
        return [(x, y) for x, y in [(0, 0), (2, 3), (5, 7), (-1, 1), (-9, -8),
                                   (10**20, 10**20), (123456, -123457), (0, -100)]]
    if task == "P055":
        return [(n,) for n in list(range(0, 16)) + [17, 19, 20, 25, 30]]
    if task == "P064":
        return [(s,) for s in ["abcde", "ACEDY", "sky", "rhythm", "Y", "y",
                              "yellow", "yes", "try", "YAY", "AEIOU", "aeiou",
                              "banana", "bcd", "boy", "yoyo", "BY"]]
    if task == "P075":
        return [(n,) for n in range(1, 100)]
    if task == "P077":
        vals = [-1000000, -100000, -1000, -729, -125, -64, -27, -8, -2, -1,
                0, 1, 2, 3, 4, 7, 8, 9, 26, 27, 63, 64, 65, 125, 126,
                216, 343, 512, 729, 1000, 1001, 1000000]
        vals += [n**3 + rng.choice([-1, 0, 1]) for n in range(-15, 16)]
        return [(n,) for n in vals]
    if task == "P095":
        return [(x,) for x in [{}, {"a": 1}, {"A": 1}, {"a": 1, "b": 2},
                              {"A": 1, "B": 2}, {"a": 1, "A": 2}, {"Name": 1},
                              {"STATE": "NC", "ZIP": "12345"}, {8: "a"},
                              {"a": 1, 8: 2}, {"A": 1, "b": 2},
                              {"abc": 1, "def": 2}, {"ABC": 1, "DEF": 2}]]
    if task == "P107":
        vals = [1, 2, 3, 8, 9, 10, 11, 12, 22, 33, 44, 99, 100, 101,
                121, 131, 191, 200, 222, 555, 909, 999, 1000]
        vals += [rng.randint(1, 1000) for _ in range(12)]
        return [(n,) for n in vals]
    if task == "P111":
        return [(s,) for s in ["", "a", "a b c", "a b b a", "a b c a b",
                              "b b b b a", "z y x z y", "d c b a a b c d",
                              "k k k j j i", "a a b b c c d d"]]
    if task == "P116":
        arrays = [[], [0], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4],
                  [8, 4, 2, 1], [7, 3, 5, 6], [0, 0, 1, 1],
                  [15, 8, 7, 16, 3, 31], [255, 256, 0, 127, 128]]
        arrays += [[rng.randrange(0, 128) for _ in range(rng.randrange(0, 16))]
                   for _ in range(15)]
        return [(x,) for x in arrays]
    if task == "P121":
        arrays = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321],
                  [1], [2], [-3, 2, -5], [0, 1, 0, 3], [-1, -3, -5, -7]]
        arrays += [[rng.randint(-10, 10) for _ in range(rng.randint(1, 12))]
                   for _ in range(20)]
        return [(x,) for x in arrays]
    if task == "P125":
        return [(s,) for s in ["Hello world!", "Hello,world!", "abcdef", "",
                              "a b,c", "a,b c", "a\tb", "a\nb", " two  words ",
                              "bdf", "ace", "xyz", "ABCdef", "123b!d", "a,b,c"]]
    if task == "P131":
        vals = [1, 2, 4, 9, 10, 20, 22, 31, 40, 101, 235, 2468, 13579,
                222222, 10000001, 9075, 999, 102030405, 86420]
        vals += [rng.randint(1, 10**8) for _ in range(20)]
        return [(n,) for n in vals]
    if task == "P132":
        strings = ["", "[", "]", "[]", "[][]", "[[]]", "[[][]]", "[[]][[",
                   "[]]]]]]][[[[[]", "[[", "[[[]", "[[]", "[[]]", "]][[]]",
                   "[[]][]", "[][[]]", "[[[]]]", "]]][[[]]]", "[[]]][[",
                   "[[[]", "[[]][[]]", "[]][[[]"]
        strings += ["".join(rng.choices("[]", k=rng.randint(0, 20)))
                    for _ in range(25)]
        return [(s,) for s in strings]
    if task == "P160":
        cases = [(["+", "*", "-"], [2, 3, 4, 5]), (["+"], [4, 9]),
                 (["-"], [2, 9]), (["*"], [0, 9]), (["//"], [10, 3]),
                 (["**"], [2, 5]), (["**"], [0, 0]),
                 (["**", "**"], [2, 3, 2]), (["*", "**"], [3, 2, 3]),
                 (["+", "//", "*"], [9, 10, 3, 2]),
                 (["-", "//"], [7, 9, 2]),
                 (["//", "*"], [10, 3, 2]),
                 (["**", "//"], [2, 4, 3]),
                 (["-", "*", "+"], [1, 3, 2, 5])]
        ops = ["+", "-", "*", "//", "**"]
        for _ in range(35):
            k = rng.randint(1, 4)
            operator = [rng.choice(ops) for _ in range(k)]
            if any(a == b == "**" for a, b in zip(operator, operator[1:])):
                continue
            operand = [rng.randint(0, 5) for _ in range(k + 1)]
            try:
                value = _expected("P160", (operator, operand))
                if isinstance(value, int) and value.bit_length() <= 100:
                    cases.append((operator, operand))
            except (ZeroDivisionError, OverflowError, ValueError):
                pass
        return cases
    return []


_RUNNER = r'''
import ast, contextlib, json, numbers, os, sys

def encode(x):
    if isinstance(x, bool):
        return ["bool", x]
    if isinstance(x, numbers.Integral):
        return ["int", int(x)]
    if isinstance(x, numbers.Real):
        return ["float", float(x)]
    if isinstance(x, str):
        return ["str", str(x)]
    if x is None:
        return ["none", None]
    if isinstance(x, (list, tuple)):
        return ["list" if isinstance(x, list) else "tuple", [encode(v) for v in x]]
    if isinstance(x, dict):
        return ["dict", [[encode(k), encode(v)] for k, v in x.items()]]
    return ["unsupported", None]

payload = json.load(sys.stdin)
results = []
try:
    namespace = {"__name__": "__submission__"}
    with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        exec(compile(payload["code"], "<submission>", "exec"), namespace)
        function = namespace.get(payload["function"])
        if not callable(function):
            raise TypeError("missing function")
        for raw in payload["cases"]:
            args = ast.literal_eval(raw)
            results.append(encode(function(*args)))
    sys.stdout.write(json.dumps(results, ensure_ascii=True))
except BaseException:
    sys.stdout.write("null")
'''


def _decode(value):
    tag, payload = value
    if tag in ("bool", "int", "float", "str", "none"):
        return payload
    if tag == "list":
        return [_decode(v) for v in payload]
    if tag == "tuple":
        return tuple(_decode(v) for v in payload)
    if tag == "dict":
        return {_decode(k): _decode(v) for k, v in payload}
    raise ValueError("unsupported return value")


def _matches(task, actual, expected):
    if task in {"P043", "P075", "P077", "P095", "P132"}:
        return type(actual) is bool and actual == expected
    if task == "P107":
        return type(actual) is tuple and actual == expected
    if task in {"P116", "P125"} and isinstance(expected, list):
        return type(actual) is list and actual == expected
    if task == "P111":
        return type(actual) is dict and actual == expected
    if task in {"P015", "P019", "P028"}:
        return type(actual) is str and actual == expected
    if task == "P035" and type(expected) is str:
        return type(actual) is str and actual == expected
    return type(actual) in (int, float) and actual == expected


def verify(task_id: str, code: str) -> str:
    """Return PASS exactly when all valid test cases agree with the specification."""
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        cases = _inputs(task_id)
        expected = [_expected(task_id, args) for args in cases]
        payload = {"code": code, "function": FUNCTIONS[task_id],
                   "cases": [repr(tuple(args)) for args in cases]}
        with tempfile.TemporaryFile(mode="w+t", encoding="utf-8") as output:
            proc = subprocess.run(
                [sys.executable, "-I", "-c", _RUNNER],
                input=json.dumps(payload), text=True, stdout=output,
                stderr=subprocess.DEVNULL, timeout=5, check=False,
            )
            if proc.returncode != 0:
                return "FAIL"
            output.seek(0)
            raw = output.read(2_000_001)
        if len(raw) > 2_000_000:
            return "FAIL"
        results = json.loads(raw)
        if not isinstance(results, list) or len(results) != len(cases):
            return "FAIL"
        return "PASS" if all(_matches(task_id, _decode(a), e)
                             for a, e in zip(results, expected)) else "FAIL"
    except BaseException:
        return "FAIL"
