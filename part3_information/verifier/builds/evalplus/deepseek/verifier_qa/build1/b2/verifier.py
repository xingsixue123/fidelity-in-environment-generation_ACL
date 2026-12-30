"""Hidden grader for the PALL task batch.

Public API:
    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Every submission is executed in a fresh, isolated subprocess.  Reference
answers are computed here, in the grader process, from the problem
statements (plus the clarified semantics supplied by the task owner).  A
submission never runs in this process.
"""

import json
import math
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile

# ---------------------------------------------------------------------------
# Reference implementations (trusted; used only to produce expected values)
# ---------------------------------------------------------------------------

_WORD_VALUE = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
}


def _ref_string_sequence(n):
    return " ".join(str(i) for i in range(int(n) + 1))


def _ref_sort_numbers(numbers):
    if numbers == "":
        return ""
    return " ".join(sorted(numbers.split(" "), key=lambda w: _WORD_VALUE[w]))


def _ref_concatenate(strings):
    return "".join(strings)


def _ref_max_element(l):
    return max(l)


def _ref_pairs_sum_to_zero(l):
    seen = set()
    zeros = 0
    for x in l:
        if x == 0:
            zeros += 1
            if zeros >= 2:
                return True
        elif -x in seen:
            return True
        seen.add(x)
    return False


def _ref_median(l):
    vals = sorted(l)
    n = len(vals)
    mid = n // 2
    if n % 2 == 1:
        return vals[mid]
    return (vals[mid - 1] + vals[mid]) / 2.0


def _ref_add(x, y):
    return x + y


def _ref_fib(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _ref_vowels_count(s):
    count = sum(1 for c in s if c in "aeiouAEIOU")
    if s and s[-1] in "yY":
        count += 1
    return count


def _omega(a):
    """Number of prime factors of a with multiplicity (a >= 1)."""
    count = 0
    d = 2
    while d * d <= a:
        while a % d == 0:
            a //= d
            count += 1
        d += 1
    if a > 1:
        count += 1
    return count


def _ref_is_multiply_prime(a):
    if a < 2:
        return False
    return _omega(a) == 3


def _integer_cube_root(n):
    """Largest k >= 0 with k**3 <= n (n >= 0). Exact for arbitrary ints."""
    if n == 0:
        return 0
    lo, hi = 0, 1
    while hi ** 3 <= n:
        hi *= 2
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if mid ** 3 <= n:
            lo = mid
        else:
            hi = mid
    return lo


def _ref_iscube(a):
    k = _integer_cube_root(abs(a))
    return k ** 3 == abs(a)


def _ref_check_dict_case(d):
    if not d:
        return False
    keys = list(d.keys())
    all_lower = all(isinstance(k, str) and k.islower() for k in keys)
    all_upper = all(isinstance(k, str) and k.isupper() for k in keys)
    return all_lower or all_upper


def _ref_even_odd_palindrome(n):
    even = 0
    odd = 0
    for i in range(1, n + 1):
        s = str(i)
        if s == s[::-1]:
            if i % 2 == 0:
                even += 1
            else:
                odd += 1
    return (even, odd)


def _ref_histogram(text):
    counts = {}
    for word in text.split():
        counts[word] = counts.get(word, 0) + 1
    if not counts:
        return {}
    best = max(counts.values())
    return {k: v for k, v in counts.items() if v == best}


def _ref_sort_array(arr):
    return sorted(arr, key=lambda x: (bin(abs(x)).count("1"), x))


def _ref_solution(lst):
    total = 0
    for i, value in enumerate(lst):
        if i % 2 == 0 and value % 2 != 0:
            total += value
    return total


def _ref_split_words(txt):
    if any(c.isspace() for c in txt):
        return txt.split()
    if "," in txt:
        return txt.split(",")
    return sum(1 for c in txt if c.islower() and (ord(c) - ord("a")) % 2 == 1)


def _ref_digits(n):
    product = 1
    found = False
    for ch in str(n):
        d = int(ch)
        if d % 2 == 1:
            product *= d
            found = True
    return product if found else 0


def _ref_is_nested(s):
    """True iff some contiguous substring is a balanced bracket sequence
    whose nesting depth reaches at least 2."""
    n = len(s)
    for i in range(n):
        bal = 0
        max_depth = 0
        for j in range(i, n):
            if s[j] == "[":
                bal += 1
                if bal > max_depth:
                    max_depth = bal
            else:
                bal -= 1
                if bal < 0:
                    break
                if bal == 0 and max_depth >= 2:
                    return True
    return False


def _ref_do_algebra(operator, operand):
    expr = str(operand[0])
    for op, value in zip(operator, operand[1:]):
        expr += op + str(value)
    return eval(expr, {"__builtins__": {}}, {})


# ---------------------------------------------------------------------------
# Test-case construction.  Each builder returns a list of
# {"args": [positional args...], "expected": trusted value}.
# Only the args (never the expected values) are sent to the child process.
# ---------------------------------------------------------------------------

def _case(args, expected):
    return {"args": list(args), "expected": expected}


def _build_P015():
    ns = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 15, 20, 42, 99,
          100, 101, 999, 1000, 5000, 99999, 100000, 999999, 1000000]
    return [_case([n], _ref_string_sequence(n)) for n in ns]


def _build_P019():
    words = list(_WORD_VALUE.keys())
    cases = ["", "zero", "nine", "three one five",
             "one two three four five six seven eight nine zero",
             "two two three three four five six",
             "nine nine nine one", "five four three two one zero"]
    rng = random.Random(1901)
    for _ in range(30):
        length = rng.randint(0, 12)
        seq = [rng.choice(words) for _ in range(length)]
        cases.append(" ".join(seq))
    return [_case([s], _ref_sort_numbers(s)) for s in cases]


def _build_P028():
    cases = [[], [""], ["a"], ["a", "b", "c"], ["", ""],
             ["hello", " ", "world"], ["ab", "cd", "ef"],
             ["x"] * 10, ["", "a", "", "b", ""]]
    rng = random.Random(2801)
    alphabet = ["", "a", "b", "ab", "xyz", "hello world", "!", "0123"]
    for _ in range(30):
        length = rng.randint(0, 10)
        cases.append([rng.choice(alphabet) for _ in range(length)])
    return [_case([lst], _ref_concatenate(lst)) for lst in cases]


def _build_P035():
    arrays = [
        [1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
        [1], [0], [-1], [-10 ** 30], [10 ** 30], [5, 5, 5],
        [1.5, 2.5, -3.5], [2, 2.0], [1.0, 1], [-1.5, -2.5],
        [0.1, 0.2, 0.2], [-0.0, 0.0],
    ]
    rng = random.Random(3501)
    for _ in range(25):
        length = rng.randint(1, 200)
        arrays.append([rng.randint(-10 ** 6, 10 ** 6) for _ in range(length)])
    for _ in range(25):
        length = rng.randint(1, 200)
        arrays.append([round(rng.uniform(-1000.0, 1000.0), 6) for _ in range(length)])
    for _ in range(8):
        length = rng.randint(1, 100)
        arrays.append([rng.choice([rng.randint(-1000, 1000),
                                   round(rng.uniform(-1000.0, 1000.0), 6)])
                       for _ in range(length)])
    return [_case([arr], _ref_max_element(arr)) for arr in arrays]


def _build_P043():
    arrays = [
        [1, 3, 5, 0], [1, 3, -2, 1], [1, 2, 3, 7],
        [2, 4, -5, 3, 5, 7], [1], [], [0], [0, 0], [0, 0, 1],
        [1, 3, 5, 0, 0], [-1, 1], [-1, 1, 2], [1, -1, 0],
        [5, 5, 5], [-2, 2, -2, 2], [0, 1, -1],
    ]
    rng = random.Random(4301)
    for _ in range(30):
        length = rng.randint(0, 30)
        arrays.append([rng.randint(-10, 10) for _ in range(length)])
    return [_case([arr], _ref_pairs_sum_to_zero(arr)) for arr in arrays]


def _build_P047():
    arrays = [
        [3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20],
        [1], [1, 2], [1, 2, 3], [2, 1], [0, 0], [-5, -1],
        [1.5, 2.5], [1.5, 2.5, 3.5], [-1.5, -2.5],
        [1, 2, 3, 4], [1, 2, 3, 4, 5, 6],
        [10 ** 12, 10 ** 12], [1, 1, 1, 1],
    ]
    rng = random.Random(4701)
    for _ in range(20):
        length = rng.randint(1, 30)
        arrays.append([rng.randint(-10000, 10000) for _ in range(length)])
    for _ in range(20):
        length = rng.randint(1, 30)
        arrays.append([round(rng.uniform(-1000.0, 1000.0), 3) for _ in range(length)])
    return [_case([arr], _ref_median(arr)) for arr in arrays]


def _build_P053():
    pairs = [
        (2, 3), (5, 7), (0, 0), (-5, 5), (-3, -4),
        (True, True), (True, False), (False, False),
        (10 ** 29, 1), (10 ** 29, -10 ** 29 + 7),
        (-10 ** 29, -10 ** 29), (123456789012345678901234567890, 987654321),
    ]
    rng = random.Random(5301)
    for _ in range(20):
        pairs.append((rng.randint(-10 ** 29, 10 ** 29),
                      rng.randint(-10 ** 29, 10 ** 29)))
    return [_case([x, y], _ref_add(x, y)) for x, y in pairs]


def _build_P055():
    cases = [n for n in range(0, 87)]
    cases += [False, True]
    return [_case([n], _ref_fib(n)) for n in cases]


def _build_P064():
    cases = ["", "a", "e", "i", "o", "u", "y", "Y", "by", "yes",
             "sky", "MYTH", "AEIOUY", "abcde", "ACEDY", "xyz",
             "rhythm", "yy", "y" * 10, "AEIOUYaeiouy", "BbCcDd"]
    rng = random.Random(6401)
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for _ in range(30):
        length = rng.randint(0, 30)
        cases.append("".join(rng.choice(letters) for _ in range(length)))
    for _ in range(8):
        length = rng.randint(1, 20)
        cases.append("".join(rng.choice("aeiouyAEIOUY") for _ in range(length)))
    return [_case([s], _ref_vowels_count(s)) for s in cases]


def _build_P075():
    values = list(range(-102, 100))
    return [_case([a], _ref_is_multiply_prime(a)) for a in values]


def _build_P077():
    ks = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 25, 100,
          1000, 12345, 100000, 1000000, 10 ** 7, 10 ** 8,
          215443469, 464158882, 464158883]
    values = [0, 1, -1, 2, 8, -8, 27, -27, 64, -64, 180, -180,
              10 ** 26, -10 ** 26, 10 ** 18, -10 ** 18]
    for k in ks:
        cube = k ** 3
        for v in (cube, cube + 1, cube - 1, -cube, -cube + 1, -cube - 1):
            values.append(v)
    # De-duplicate while preserving order.
    seen = set()
    unique = []
    for v in values:
        if v not in seen:
            seen.add(v)
            unique.append(v)
    return [_case([a], _ref_iscube(a)) for a in unique]


def _build_P095():
    dictionaries = [
        ({}, False),
        ({"a": "apple", "b": "banana"}, True),
        ({"a": "apple", "A": "banana", "B": "banana"}, False),
        ({"Name": "John", "Age": "36", "City": "Houston"}, False),
        ({"STATE": "NC", "ZIP": "12345"}, True),
        ({"A": 1}, True),
        ({"a": 1}, True),
        ({"a": None, "b": [1, 2]}, True),
        ({"p": 1, "5": 2, "a": 3}, False),
        ({"1": 1}, False),
        ({"2019": 1}, False),
        ({"": 1}, False),
        ({"8": 1}, False),
        ({"first_name": 1}, True),
        ({"or$50,00ange": 1}, True),
        ({"A1": 1, "B_2": 2}, True),
        ({"a1": 1, "b_2": 2}, True),
        ({"aB": 1}, False),
        ({"Lower": 1, "UPPER": 2}, False),
        ({"a": 1, "B": 2}, False),
        ({"_": 1}, False),
        ({"$": 1}, False),
    ]
    rng = random.Random(9501)
    lowers = "abcdefghijklmnopqrstuvwxyz"
    uppers = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for _ in range(30):
        mode = rng.choice(["lower", "upper", "mixed", "lower", "upper"])
        count = rng.randint(1, 6)
        d = {}
        for _ in range(count):
            if mode == "lower":
                key = "".join(rng.choice(lowers) for _ in range(rng.randint(1, 6)))
                if rng.random() < 0.4:
                    key += rng.choice(["1", "_", "9", "$", " "])
            elif mode == "upper":
                key = "".join(rng.choice(uppers) for _ in range(rng.randint(1, 6)))
                if rng.random() < 0.4:
                    key += rng.choice(["1", "_", "9", "$", " "])
            else:
                key = (rng.choice(lowers) + rng.choice(uppers)
                       + "".join(rng.choice(lowers + uppers)
                                 for _ in range(rng.randint(0, 4))))
            if rng.random() < 0.05:
                key = rng.choice(["1", "", "2019", "_", "$"])
            d[key] = rng.choice([0, "value", None, [1, 2], {"x": 1}])
        dictionaries.append((d, _ref_check_dict_case(d)))
    return [_case([d], expected) for d, expected in dictionaries]


def _build_P107():
    ns = list(range(1, 201))
    ns += [250, 300, 400, 500, 750, 900, 999, 1000]
    rng = random.Random(10701)
    ns += [rng.randint(1, 1000) for _ in range(30)]
    return [_case([n], _ref_even_odd_palindrome(n)) for n in ns]


def _build_P111():
    texts = ["", "a b c", "a b b a", "a b c a b", "b b b b a",
             " p r", "h  i j j   k l  m  o o  ", "  a  a  b ",
             "a", "a  a", " a ", "z z z y y x", "a b c d e f"]
    rng = random.Random(11101)
    for _ in range(30):
        token_count = rng.randint(0, 30)
        if token_count == 0:
            texts.append("")
            continue
        tokens = [rng.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(token_count)]
        pieces = []
        if rng.random() < 0.4:
            pieces.append("")
        for i, token in enumerate(tokens):
            if i:
                pieces.append(rng.choice([" ", "  ", "   ", "    "]))
            pieces.append(token)
        if rng.random() < 0.4:
            pieces.append("")
        texts.append("".join(pieces))
    return [_case([t], _ref_histogram(t)) for t in texts]


def _build_P116():
    arrays = [
        [1, 5, 2, 3, 4], [-2, -3, -4, -5, -6], [1, 0, 2, 3, 4],
        [], [0], [1], [2], [3], [0, 1], [1, 1, 1],
        [7, 8, 9, 10], [10, 9, 8, 7], [5, 5, 5, 4, 4],
        [1023, 1024, 1022], [0, 0, 0],
    ]
    rng = random.Random(11601)
    for _ in range(30):
        length = rng.randint(0, 30)
        arrays.append([rng.randint(0, 2 ** 20) for _ in range(length)])
    for _ in range(5):
        length = rng.randint(0, 15)
        arrays.append([rng.randint(0, 10 ** 12) for _ in range(length)])
    return [_case([arr], _ref_sort_array(arr)) for arr in arrays]


def _build_P121():
    arrays = [
        [5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321],
        [1], [2], [-1], [-2], [0], [1, 2], [2, 1],
        [-3, -4, -5], [0, 0, 0],
    ]
    rng = random.Random(12101)
    for _ in range(25):
        length = rng.randint(1, 40)
        arrays.append([rng.randint(-50, 50) for _ in range(length)])
    return [_case([arr], _ref_solution(arr)) for arr in arrays]


def _build_P125():
    texts = [
        "Hello world!", "Hello,world!", "abcdef", "a b  c",
        "  leading and trailing  ", "line1\nline2 line3",
        "a,b,c", "a, b", "ABC", "b", "z", "ace", "bdf", "aBcD",
        "", "a\nb", "one, two, three",
        "abc,def", "word", "WORD", "aZbYcX",
    ]
    rng = random.Random(12501)
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for _ in range(15):
        length = rng.randint(0, 30)
        texts.append("".join(rng.choice(letters) for _ in range(length)))
    for _ in range(8):
        length = rng.randint(1, 6)
        texts.append(rng.choice(["hello", "abc", "z", "aBc", "world"]) +
                     rng.choice([" ", "\n", "  "]) +
                     rng.choice(["again", "XYZ", "b"]))
    for _ in range(8):
        length = rng.randint(1, 5)
        pieces = ["".join(rng.choice(letters) for _ in range(rng.randint(1, 6)))
                  for _ in range(length)]
        texts.append(",".join(pieces))
    return [_case([t], _ref_split_words(t)) for t in texts]


def _build_P131():
    values = [1, 4, 235, 10, 20, 30, 101, 102, 105, 111, 222,
              333, 999, 1000, 123456789, 987654321, 9, 99, 9999,
              24680, 13579, 2, 0 + 1, 5, 55, 505, 500]
    rng = random.Random(13101)
    for _ in range(20):
        length = rng.randint(1, 15)
        values.append(rng.randint(1, 10 ** length - 1))
    return [_case([n], _ref_digits(n)) for n in values]


def _build_P132():
    strings = [
        "[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[",
        "[][]]", "[][][]", "[[][][", "[][[]]",
        "[" * 200 + "]" * 200, "[]" * 234, "[" * 234 + "]" * 234,
        "[" * 100 + "]" * 100 + "[" * 100 + "]" * 100,
        "]" * 100 + "[" * 100 + "]" * 100 + "[" * 100,
        "[]" * 100 + "[[]]" + "[]" * 100,
    ]
    rng = random.Random(13201)
    for _ in range(20):
        length = rng.randint(1, 469)
        strings.append("".join(rng.choice("[]") for _ in range(length)))
    for _ in range(12):
        length = rng.randint(300, 469)
        strings.append("".join(rng.choice("[]") for _ in range(length)))
    return [_case([s], _ref_is_nested(s)) for s in strings]


def _build_P160():
    expressions = [
        (["+", "*", "-"], [2, 3, 4, 5]),
        (["+", "+"], [1, 2, 3]),
        (["*", "*"], [2, 3, 4]),
        (["**", "+"], [2, 3, 1]),
        (["+", "**"], [1, 2, 3]),
        (["**", "**"], [2, 3, 2]),
        (["//", "+"], [10, 3, 1]),
        (["+", "//"], [1, 10, 3]),
        (["-", "-"], [10, 3, 2]),
        (["*", "//", "+"], [6, 2, 4, 1]),
        (["-", "*"], [0, 5, 2]),
        (["**"], [0, 0]),
        (["//", "//"], [100, 7, 3]),
        (["+", "-", "*", "//"], [1, 2, 3, 4, 5]),
    ]
    rng = random.Random(16001)
    ops_pool = ["+", "-", "*", "//", "**"]
    for _ in range(30):
        n_operands = rng.randint(2, 7)
        operators = []
        operands = [rng.randint(0, 20) for _ in range(n_operands)]
        for i in range(n_operands - 1):
            choices = list(ops_pool)
            if operators and operators[-1] == "**":
                choices = [op for op in choices if op != "**"]
            op = rng.choice(choices)
            operators.append(op)
            right = operands[i + 1]
            if op == "//" and right == 0:
                right = rng.randint(1, 20)
            if op == "**":
                right = rng.randint(0, 2)
                if operands[i] > 10:
                    operands[i] = rng.randint(0, 10)
            operands[i + 1] = right
        # Guard against a zero divisor produced by precedence, e.g.
        # "a // 0 ** 2" parses as a // (0 ** 2) and divides by zero.
        for i, op in enumerate(operators):
            if op != "//":
                continue
            if i + 1 < len(operators) and operators[i + 1] == "**":
                if operands[i + 1] == 0:
                    operands[i + 1] = rng.randint(1, 10)
            elif operands[i + 1] == 0:
                operands[i + 1] = rng.randint(1, 20)
        expressions.append((operators, operands))
    return [_case([ops, vals], _ref_do_algebra(ops, vals))
            for ops, vals in expressions]


_FUNCTIONS = {
    "P015": ("string_sequence", _build_P015),
    "P019": ("sort_numbers", _build_P019),
    "P028": ("concatenate", _build_P028),
    "P035": ("max_element", _build_P035),
    "P043": ("pairs_sum_to_zero", _build_P043),
    "P047": ("median", _build_P047),
    "P053": ("add", _build_P053),
    "P055": ("fib", _build_P055),
    "P064": ("vowels_count", _build_P064),
    "P075": ("is_multiply_prime", _build_P075),
    "P077": ("iscube", _build_P077),
    "P095": ("check_dict_case", _build_P095),
    "P107": ("even_odd_palindrome", _build_P107),
    "P111": ("histogram", _build_P111),
    "P116": ("sort_array", _build_P116),
    "P121": ("solution", _build_P121),
    "P125": ("split_words", _build_P125),
    "P131": ("digits", _build_P131),
    "P132": ("is_nested", _build_P132),
    "P160": ("do_algebra", _build_P160),
}


# ---------------------------------------------------------------------------
# Child-process runner.  Submission code is exec'd only here, never in the
# grader process.  Results are encoded as tagged JSON so that the parent
# never calls user-defined __eq__ / __repr__ / iteration methods.
# ---------------------------------------------------------------------------

_RUNNER = r'''
import json
import os
import signal
import sys
import time


def _main():
    out_path = sys.argv[1]
    del sys.argv[1:]
    _dump = json.dump
    _open = open

    def write(obj):
        try:
            with _open(out_path, "w", encoding="utf-8") as fh:
                _dump(obj, fh)
        except BaseException:
            pass

    try:
        raw = sys.stdin.buffer.read()
        payload = json.loads(raw.decode("utf-8"))
    except BaseException:
        write({"ok": False, "error": "bad payload"})
        return

    code = payload.get("code", "")
    fname = payload.get("fname", "")
    cases = payload.get("cases", [])
    per_case = float(payload.get("per_case_timeout", 4.0))
    overall = float(payload.get("overall_timeout", 14.0))
    started = time.monotonic()

    class _Timeout(Exception):
        pass

    def _on_alarm(signum, frame):
        raise _Timeout()

    signal.signal(signal.SIGALRM, _on_alarm)
    signal.setitimer(signal.ITIMER_REAL, max(1.0, min(overall, 6.0)))

    namespace = {"__name__": "__submission__", "__file__": "<submission>"}
    try:
        compiled = compile(code, "<submission>", "exec")
        exec(compiled, namespace)
    except _Timeout:
        signal.setitimer(signal.ITIMER_REAL, 0)
        write({"ok": False, "error": "timeout during module execution"})
        return
    except BaseException as exc:
        signal.setitimer(signal.ITIMER_REAL, 0)
        write({"ok": False,
               "error": "module execution error: %s: %s"
                        % (type(exc).__name__, str(exc)[:400])})
        return
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)

    fn = namespace.get(fname)
    if not callable(fn):
        write({"ok": False, "error": "function %r missing or not callable" % (fname,)})
        return

    try:
        import numpy as _np
    except BaseException:
        _np = None

    def enc(x, depth=0):
        if depth > 100:
            return ["opaque", "too-deep"]
        t = type(x)
        if x is None:
            return ["none"]
        if t is bool:
            return ["bool", bool(x)]
        if t is int:
            return ["int", str(x)]
        if t is float:
            return ["float", repr(x)]
        if t is str:
            return ["str", x]
        if t is list:
            return ["list", [enc(v, depth + 1) for v in x]]
        if t is tuple:
            return ["tuple", [enc(v, depth + 1) for v in x]]
        if t is dict:
            return ["dict", [[enc(k, depth + 1), enc(v, depth + 1)]
                             for k, v in x.items()]]
        if _np is not None:
            if isinstance(x, _np.bool_):
                return ["bool", bool(x)]
            if isinstance(x, _np.integer):
                return ["int", str(int(x))]
            if isinstance(x, _np.floating):
                return ["float", repr(float(x))]
            if isinstance(x, _np.str_):
                return ["str", str(x)]
        if isinstance(x, bool):
            return ["bool", bool(x)]
        if isinstance(x, int):
            return ["int", str(int(x))]
        if isinstance(x, float):
            return ["float", repr(float(x))]
        if isinstance(x, str):
            return ["str", str(x)]
        if isinstance(x, dict):
            try:
                return ["dict", [[enc(k, depth + 1), enc(v, depth + 1)]
                                 for k, v in list(x.items())]]
            except BaseException:
                return ["opaque", t.__name__]
        if isinstance(x, list):
            try:
                return ["list", [enc(v, depth + 1) for v in list(x)]]
            except BaseException:
                return ["opaque", t.__name__]
        if isinstance(x, tuple):
            try:
                return ["tuple", [enc(v, depth + 1) for v in tuple(x)]]
            except BaseException:
                return ["opaque", t.__name__]
        return ["opaque", t.__name__]

    def safe_enc(x):
        try:
            return enc(x)
        except BaseException as exc:
            return ["opaque", "encode-error:" + type(exc).__name__]

    results = []
    for index, case in enumerate(cases):
        if time.monotonic() - started > overall - 0.5:
            write({"ok": False, "error": "overall timeout", "index": index})
            return
        args = case.get("args", [])
        signal.signal(signal.SIGALRM, _on_alarm)
        signal.setitimer(signal.ITIMER_REAL, per_case)
        try:
            value = fn(*args)
        except _Timeout:
            signal.setitimer(signal.ITIMER_REAL, 0)
            write({"ok": False, "error": "case timeout", "index": index})
            return
        except BaseException as exc:
            signal.setitimer(signal.ITIMER_REAL, 0)
            write({"ok": False,
                   "error": "exception at case %d: %s: %s"
                            % (index, type(exc).__name__, str(exc)[:400]),
                   "index": index})
            return
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
        results.append(safe_enc(value))

    write({"ok": True, "results": results})


try:
    _main()
finally:
    os._exit(0)
'''


class _Opaque:
    __slots__ = ()

    def __repr__(self):
        return "<opaque>"


def _decode(value):
    """Decode tagged JSON produced by the child into plain Python objects."""
    try:
        if not isinstance(value, list) or not value:
            return _Opaque()
        tag = value[0]
        if tag == "none":
            return None
        if tag == "bool":
            return bool(value[1])
        if tag == "int":
            return int(value[1])
        if tag == "float":
            return float(value[1])
        if tag == "str":
            return value[1]
        if tag == "list":
            return [_decode(v) for v in value[1]]
        if tag == "tuple":
            return tuple(_decode(v) for v in value[1])
        if tag == "dict":
            return {_decode(k): _decode(v) for k, v in value[1]}
        return _Opaque()
    except BaseException:
        return _Opaque()


def _is_number(x):
    return isinstance(x, (bool, int, float)) and not isinstance(x, str)


def _compare(expected, actual):
    """Plain `==` semantics, with a 1e-6 absolute tolerance whenever the
    expected value is a float (also for floats nested in containers)."""
    if isinstance(actual, _Opaque):
        return False

    if _is_number(expected):
        if not _is_number(actual):
            return False
        if isinstance(expected, float):
            try:
                if expected == actual:
                    return True
                if not (math.isfinite(expected) and math.isfinite(actual)):
                    return False
                return abs(expected - actual) <= 1e-6
            except BaseException:
                return False
        try:
            return expected == actual
        except BaseException:
            return False

    if isinstance(expected, str):
        return isinstance(actual, str) and expected == actual

    if expected is None:
        return actual is None

    if isinstance(expected, list):
        if type(actual) is not list or len(actual) != len(expected):
            return False
        return all(_compare(e, a) for e, a in zip(expected, actual))

    if isinstance(expected, tuple):
        if type(actual) is not tuple or len(actual) != len(expected):
            return False
        return all(_compare(e, a) for e, a in zip(expected, actual))

    if isinstance(expected, dict):
        if type(actual) is not dict:
            return False
        try:
            if set(expected.keys()) != set(actual.keys()):
                return False
            return all(_compare(v, actual[k]) for k, v in expected.items())
        except BaseException:
            return False

    return False


# ---------------------------------------------------------------------------
# Subprocess plumbing
# ---------------------------------------------------------------------------

_PARENT_TIMEOUT = 18.0
_PER_CASE_TIMEOUT = 4.0
_CHILD_OVERALL_TIMEOUT = 14.0


def _run_child(payload_text, timeout):
    workdir = tempfile.mkdtemp(prefix=".pall_work_")
    outdir = tempfile.mkdtemp(prefix=".pall_out_")
    path = os.path.join(outdir, "result.json")
    env = dict(os.environ)
    for key in ("PYTHONPATH", "PYTHONSTARTUP", "PYTHONHOME"):
        env.pop(key, None)
    env["PWD"] = workdir
    env["HOME"] = workdir
    env["TMPDIR"] = workdir
    try:
        proc = None
        try:
            proc = subprocess.Popen(
                [sys.executable, "-I", "-c", _RUNNER, path],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                cwd=workdir,
                env=env,
            )
            try:
                proc.stdin.write(payload_text.encode("utf-8"))
                proc.stdin.close()
            except BaseException:
                pass
            try:
                proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                except BaseException:
                    try:
                        proc.kill()
                    except BaseException:
                        pass
                try:
                    proc.wait(timeout=2.0)
                except BaseException:
                    pass
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    return json.loads(fh.read())
            except BaseException:
                return None
        finally:
            if proc is not None:
                try:
                    if proc.poll() is None:
                        try:
                            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                        except BaseException:
                            proc.kill()
                except BaseException:
                    pass
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
        shutil.rmtree(outdir, ignore_errors=True)


def verify(task_id, code):
    """Return "PASS" if `code` correctly implements task `task_id`, else "FAIL"."""
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL"
        spec = _FUNCTIONS.get(task_id)
        if spec is None:
            return "FAIL"
        fname, builder = spec
        cases = builder()
        payload = {
            "code": code,
            "fname": fname,
            "cases": [{"args": case["args"]} for case in cases],
            "per_case_timeout": _PER_CASE_TIMEOUT,
            "overall_timeout": _CHILD_OVERALL_TIMEOUT,
        }
        payload_text = json.dumps(payload)
        outcome = _run_child(payload_text, _PARENT_TIMEOUT)
        if not isinstance(outcome, dict) or not outcome.get("ok"):
            return "FAIL"
        results = outcome.get("results")
        if not isinstance(results, list) or len(results) != len(cases):
            return "FAIL"
        for case, encoded in zip(cases, results):
            actual = _decode(encoded)
            if not _compare(case["expected"], actual):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
