"""Hidden grader for the function-level tasks in this batch.

The public entry point is::

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

All submitted code is executed in a separate Python process.  Expected values
are kept in this process; only inputs are sent to the child process.
"""

import json
import os
import random
import shutil
import subprocess
import sys
import tempfile


# ---------------------------------------------------------------------------
# Task table
# ---------------------------------------------------------------------------

TASKS = {
    "P015": "string_sequence",
    "P019": "sort_numbers",
    "P028": "concatenate",
    "P035": "max_element",
    "P043": "pairs_sum_to_zero",
    "P047": "median",
    "P053": "add",
    "P055": "fib",
    "P064": "vowels_count",
    "P075": "is_multiply_prime",
    "P077": "iscube",
    "P095": "check_dict_case",
    "P107": "even_odd_palindrome",
    "P111": "histogram",
    "P116": "sort_array",
    "P121": "solution",
    "P125": "split_words",
    "P131": "digits",
    "P132": "is_nested",
    "P160": "do_algebra",
}


# ---------------------------------------------------------------------------
# Reference helpers
# ---------------------------------------------------------------------------

_WORD_VALUES = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
}


def _ref_sort_numbers(numbers):
    if numbers == "":
        return ""
    words = sorted(numbers.split(" "), key=lambda w: _WORD_VALUES[w])
    return " ".join(words)


def _ref_pairs_sum_to_zero(values):
    if values.count(0) >= 2:
        return True
    seen = set(values)
    for value in values:
        if value != 0 and -value in seen:
            return True
    return False


def _ref_median(values):
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2


def _ref_fib(n):
    n = int(n)
    prev, cur = 0, 1
    for _ in range(n):
        prev, cur = cur, prev + cur
    return prev


def _ref_vowels_count(s):
    text = s.lower()
    count = sum(text.count(vowel) for vowel in "aeiou")
    if text.endswith("y"):
        count += 1
    return count


def _ref_is_multiply_prime(a):
    if a < 2:
        return False
    remaining = a
    factors = 0
    divisor = 2
    while divisor * divisor <= remaining:
        while remaining % divisor == 0:
            remaining //= divisor
            factors += 1
            if factors > 3:
                return False
        divisor += 1
    if remaining > 1:
        factors += 1
    return factors == 3


def _integer_cube_root(n):
    if n < 0:
        return -_integer_cube_root(-n)
    if n == 0:
        return 0
    x = int(round(n ** (1.0 / 3.0)))
    if x < 0:
        x = 0
    while (x + 1) ** 3 <= n:
        x += 1
    while x ** 3 > n:
        x -= 1
    return x


def _ref_iscube(a):
    root = _integer_cube_root(a)
    return root ** 3 == a


def _ref_check_dict_case(d):
    if not d:
        return False
    keys = list(d)
    all_lower = all(isinstance(k, str) and k.islower() for k in keys)
    all_upper = all(isinstance(k, str) and k.isupper() for k in keys)
    return all_lower or all_upper


def _is_palindrome_int(value):
    text = str(value)
    return text == text[::-1]


def _ref_even_odd_palindrome(n):
    even = 0
    odd = 0
    for value in range(1, n + 1):
        if _is_palindrome_int(value):
            if value % 2 == 0:
                even += 1
            else:
                odd += 1
    return (even, odd)


def _ref_histogram(test):
    counts = {}
    for token in test.split():
        counts[token] = counts.get(token, 0) + 1
    if not counts:
        return {}
    best = max(counts.values())
    return {key: value for key, value in counts.items() if value == best}


def _ref_sort_array(values):
    return sorted(values, key=lambda x: (bin(abs(x)).count("1"), x))


def _ref_solution(values):
    return sum(
        value for index, value in enumerate(values)
        if index % 2 == 0 and value % 2 == 1
    )


def _ref_split_words(txt):
    if any(char.isspace() for char in txt):
        return txt.split()
    if "," in txt:
        return txt.split(",")
    return sum(
        1 for char in txt
        if char.islower() and (ord(char) - ord("a")) % 2 == 1
    )


def _ref_digits(n):
    product = 1
    found_odd = False
    for char in str(n):
        digit = int(char)
        if digit % 2 == 1:
            found_odd = True
            product *= digit
    return product if found_odd else 0


def _ref_is_nested(string):
    # True iff some *contiguous* substring is a balanced bracket sequence
    # whose nesting depth reaches at least 2.
    length = len(string)
    for start in range(length):
        balance = 0
        max_depth = 0
        for pos in range(start, length):
            if string[pos] == "[":
                balance += 1
            else:
                balance -= 1
            if balance < 0:
                break
            if balance > max_depth:
                max_depth = balance
            if balance == 0 and max_depth >= 2:
                return True
    return False


def _ref_do_algebra(operator, operand):
    expression = str(operand[0])
    for op, value in zip(operator, operand[1:]):
        expression += " " + op + " " + str(value)
    return eval(expression, {"__builtins__": {}}, {})


# ---------------------------------------------------------------------------
# Test-case builders
# ---------------------------------------------------------------------------

def _build_P015():
    values = [0, 1, 2, 3, 5, 10, 100, 1000, 10000, 100000, 1000000]
    return [([n], " ".join(str(i) for i in range(n + 1))) for n in values]


def _build_P019():
    words = list(_WORD_VALUES)
    rng = random.Random(1019)
    cases = [
        ([""], ""),
        (["zero"], "zero"),
        (["three one five"], "one three five"),
        (["nine eight seven six five four three two one zero"],
         "zero one two three four five six seven eight nine"),
        (["two two three three four five six"],
         "two two three three four five six"),
    ]
    for _ in range(200):
        count = rng.randint(1, 30)
        chosen = [rng.choice(words) for _ in range(count)]
        text = " ".join(chosen)
        cases.append(([text], _ref_sort_numbers(text)))
    return cases


def _build_P028():
    rng = random.Random(1028)
    cases = [
        ([[]], ""),
        ([["a", "b", "c"]], "abc"),
        ([[""]], ""),
        ([["", "", ""]], ""),
        ([["hello", " ", "world"]], "hello world"),
    ]
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 _-"
    for _ in range(60):
        count = rng.randint(0, 20)
        parts = []
        for _ in range(count):
            length = rng.randint(0, 12)
            parts.append("".join(rng.choice(alphabet) for _ in range(length)))
        cases.append(([parts], "".join(parts)))
    return cases


def _build_P035():
    rng = random.Random(1035)
    cases = [
        ([[1, 2, 3]], 3),
        ([[5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10]], 123),
        ([[-7]], -7),
        ([[10 ** 100, -(10 ** 100), 0]], 10 ** 100),
    ]
    for _ in range(230):
        length = rng.randint(1, 40)
        if rng.random() < 0.72:
            values = [rng.uniform(-1e6, 1e6) for _ in range(length)]
        else:
            values = [rng.randint(-10 ** 12, 10 ** 12) for _ in range(length)]
        cases.append(([values], max(values)))
    for _ in range(15):
        length = rng.randint(2, 20)
        values = []
        for _ in range(length):
            if rng.random() < 0.5:
                values.append(rng.randint(-1000, 1000))
            else:
                values.append(rng.uniform(-1000, 1000))
        cases.append(([values], max(values)))
    return cases


def _build_P043():
    rng = random.Random(1043)
    cases = [
        ([[1, 3, 5, 0]], False),
        ([[1, 3, -2, 1]], False),
        ([[1, 2, 3, 7]], False),
        ([[2, 4, -5, 3, 5, 7]], True),
        ([[1]], False),
        ([[0, 0]], True),
        ([[0]], False),
        ([[0, 1, 0]], True),
        ([[1, -1]], True),
        ([[1, 1, -1]], True),
        ([[5, 5]], False),
        ([[-2, 2, -2]], True),
    ]
    for _ in range(100):
        length = rng.randint(0, 200)
        values = [rng.randint(-20, 20) for _ in range(length)]
        cases.append(([values], _ref_pairs_sum_to_zero(values)))
    return cases


def _build_P047():
    rng = random.Random(1047)
    cases = [
        ([[3, 1, 2, 4, 5]], 3),
        # The statement's second doctest prints 15.0, but the true median of
        # [-10, 4, 6, 10, 20, 1000] is 8.0; grade the mathematical definition.
        ([[-10, 4, 6, 1000, 10, 20]],
         _ref_median([-10, 4, 6, 1000, 10, 20])),
        ([[1]], 1),
        ([[1, 2]], 1.5),
        ([[2, 2, 2, 2]], 2),
        ([[-1, -2]], -1.5),
    ]
    for _ in range(90):
        length = rng.randint(1, 30)
        values = [rng.randint(-10000, 10000) for _ in range(length)]
        cases.append(([values], _ref_median(values)))
    for _ in range(80):
        length = rng.randint(1, 30)
        values = [rng.uniform(-1e5, 1e5) for _ in range(length)]
        cases.append(([values], _ref_median(values)))
    for _ in range(15):
        length = rng.randint(1, 20)
        values = []
        for _ in range(length):
            if rng.random() < 0.5:
                values.append(rng.randint(-100, 100))
            else:
                values.append(rng.uniform(-100, 100))
        cases.append(([values], _ref_median(values)))
    return cases


def _build_P053():
    rng = random.Random(1053)
    cases = [
        ([2, 3], 5),
        ([5, 7], 12),
        ([True, True], 2),
        ([True, False], 1),
        ([False, False], 0),
        ([0, 0], 0),
        ([-4, 9], 5),
        ([10 ** 29, 1], 10 ** 29 + 1),
        ([10 ** 29, -(10 ** 29)], 0),
        ([-(10 ** 29), 10 ** 28], -(9 * 10 ** 28)),
    ]
    for _ in range(60):
        x = rng.randint(-10 ** 15, 10 ** 15)
        y = rng.randint(-10 ** 15, 10 ** 15)
        cases.append(([x, y], x + y))
    for _ in range(10):
        x = rng.randint(-10 ** 29, 10 ** 29)
        y = rng.randint(-10 ** 29, 10 ** 29)
        cases.append(([x, y], x + y))
    return cases


def _build_P055():
    expected = [_ref_fib(n) for n in range(87)]
    cases = [([86], expected[86])]
    for n in range(87):
        cases.append(([n], expected[n]))
    cases.append(([False], 0))
    cases.append(([True], 1))
    return cases


def _build_P064():
    rng = random.Random(1064)
    fixed = [
        "", "a", "e", "i", "o", "u", "y", "Y", "A", "E", "I", "O", "U",
        "abcde", "ACEDY", "aeiou", "AEIOU", "rhythm", "xyz", "xy", "aye",
        "ay", "by", "bY", "cry", "CRY", "buy", "BUY", "YyY", "aeY",
    ]
    cases = [([s], _ref_vowels_count(s)) for s in fixed]
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for _ in range(120):
        length = rng.randint(0, 24)
        text = "".join(rng.choice(alphabet) for _ in range(length))
        if rng.random() < 0.45:
            text += rng.choice("yY")
        cases.append(([text], _ref_vowels_count(text)))
    return cases


def _build_P075():
    cases = []
    for value in [8, 12, 18, 20, 30, 45, 98, 99]:
        cases.append(([value], _ref_is_multiply_prime(value)))
    for value in range(-102, 100):
        if value in {8, 12, 18, 20, 30, 45, 98, 99}:
            continue
        cases.append(([value], _ref_is_multiply_prime(value)))
    return cases


def _build_P077():
    rng = random.Random(1077)
    limit = 10 ** 26
    cases = [
        ([limit], _ref_iscube(limit)),
        ([10 ** 26 - 1], _ref_iscube(10 ** 26 - 1)),
        ([0], True),
        ([1], True),
        ([-1], True),
        ([2], False),
        ([64], True),
        ([180], False),
    ]
    bases = [2, 3, 4, 5, 9, 10, 11, 99, 100, 101, 1000, 9999,
             10 ** 4, 10 ** 5, 10 ** 6, 10 ** 7, 10 ** 8, 464158883]
    for k in bases:
        cube = k ** 3
        if cube > limit:
            continue
        cases.append(([cube], True))
        cases.append(([-cube], True))
        if cube + 1 <= limit:
            cases.append(([cube + 1], False))
        if cube - 1 >= 0:
            cases.append(([-(cube - 1)], False))
    for _ in range(70):
        k = rng.randint(1, 464158883)
        cube = k ** 3
        cases.append(([rng.choice([cube, -cube])], True))
        delta = rng.choice([-3, -2, -1, 1, 2, 3])
        candidate = cube + delta
        if 0 <= candidate <= limit:
            cases.append(([rng.choice([candidate, -candidate])],
                          _ref_iscube(candidate)))
    for _ in range(30):
        candidate = rng.randint(0, limit)
        cases.append(([candidate], _ref_iscube(candidate)))
    for _ in range(40):
        candidate = rng.randint(0, 5 * 10 ** 25)
        cases.append(([-candidate], _ref_iscube(-candidate)))
    return cases


def _build_P095():
    cases = [
        ([{}], False),
        ([{"a": "apple", "b": "banana"}], True),
        ([{"a": "apple", "A": "banana", "B": "banana"}], False),
        ([{"STATE": "NC", "ZIP": "12345"}], True),
        ([{"Name": "John", "Age": "36", "City": "Houston"}], False),
        ([{"first_name": 1, "last_name": 2}], True),
        ([{"or$50,00ange": 1}], True),
        ([{"FIRST_NAME": 1, "LAST$NAME": 2}], True),
        ([{"1": 1}], False),
        ([{"2019": 1}], False),
        ([{"8": 1}], False),
        ([{"": 1}], False),
        ([{"_": 1}], False),
        ([{"a1": 1, "b2": 2}], True),
        ([{"A1": 1, "B2": 2}], True),
        ([{"a1": 1, "B2": 2}], False),
        ([{"a": "x", "1": "y", "c": "z"}], False),
        ([{"a": "x", "B": "y"}], False),
        ([{"abc": 1, "def": 2}], True),
        ([{"ABC": 1, "DEF": 2}], True),
    ]
    rng = random.Random(1095)
    lower_chars = "abcdefghijklmnopqrstuvwxyz0123456789_$.,-"
    upper_chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_$.,-"
    for _ in range(80):
        count = rng.randint(0, 6)
        d = {}
        style = rng.choice(["lower", "upper", "mixed", "noletter"])
        for i in range(count):
            if style == "lower":
                key = rng.choice("abcdefghijklmnopqrstuvwxyz")
                key += "".join(rng.choice(lower_chars) for _ in range(rng.randint(0, 5)))
            elif style == "upper":
                key = rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
                key += "".join(rng.choice(upper_chars) for _ in range(rng.randint(0, 5)))
            elif style == "mixed":
                key = rng.choice("abcdefghijklmnopqrstuvwxyz")
                key += rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
                key += "".join(rng.choice(lower_chars) for _ in range(rng.randint(0, 3)))
            else:
                key = "".join(rng.choice("0123456789_$.,-") for _ in range(rng.randint(0, 5)))
            d[key] = i
        cases.append(([d], _ref_check_dict_case(d)))
    return cases


def _build_P107():
    rng = random.Random(1107)
    values = list(range(1, 21)) + [50, 99, 100, 101, 500, 900, 998, 999, 1000]
    values += [rng.randint(1, 1000) for _ in range(100)]
    seen = set()
    cases = []
    for n in [1000, 999, 998, 900, 500] + values:
        if n in seen:
            continue
        seen.add(n)
        cases.append(([n], _ref_even_odd_palindrome(n)))
    return cases


def _build_P111():
    rng = random.Random(1111)
    fixed = [
        "", "a", "a b c", "a b b a", "a b c a b", "b b b b a",
        "a a a b b c", " p r", "h  i j j   k l  m  o o  ",
        "  a  ", "z z  y y   x",
    ]
    cases = [([s], _ref_histogram(s)) for s in fixed]
    letters = "abcdefghijklmnopqrstuvwxyz"
    separators = [" ", "  ", "   ", "    "]
    for _ in range(120):
        count = rng.randint(0, 30)
        parts = [rng.choice(letters) for _ in range(count)]
        sep = rng.choice(separators)
        text = sep.join(parts)
        if parts and rng.random() < 0.4:
            text = sep + text
        if parts and rng.random() < 0.4:
            text = text + sep
        if text.strip() == "":
            text = "a"
        cases.append(([text], _ref_histogram(text)))
    return cases


def _build_P116():
    rng = random.Random(1116)
    cases = [
        ([[1, 5, 2, 3, 4]], [1, 2, 4, 3, 5]),
        ([[-2, -3, -4, -5, -6]], [-4, -2, -6, -5, -3]),
        ([[1, 0, 2, 3, 4]], [0, 1, 2, 4, 3]),
        ([[]], []),
        ([[0]], [0]),
    ]
    for _ in range(120):
        length = rng.randint(0, 200)
        values = [rng.randint(0, 10 ** 9) for _ in range(length)]
        cases.append(([values], _ref_sort_array(values)))
    big = [rng.randint(0, 10 ** 6) for _ in range(5000)]
    cases.append(([big], _ref_sort_array(big)))
    return cases


def _build_P121():
    rng = random.Random(1121)
    cases = [
        ([[5, 8, 7, 1]], 12),
        ([[3, 3, 3, 3, 3]], 9),
        ([[30, 13, 24, 321]], 0),
        ([[1]], 1),
        ([[2]], 0),
        ([[-3, 1, -5]], -8),
        ([[-1, 1, -1]], -2),
    ]
    for _ in range(100):
        length = rng.randint(1, 100)
        values = [rng.randint(-1000, 1000) for _ in range(length)]
        cases.append(([values], _ref_solution(values)))
    return cases


def _build_P125():
    rng = random.Random(1125)
    fixed = [
        "Hello world!",
        "Hello,world!",
        "abcdef",
        "",
        "Hello",
        "hello",
        "aceg",
        "bdfh",
        "a1b2",
        "A1B2",
        "  a  b  ",
        "a\nb",
        "a\n\nb  c",
        "Hello, world!",
        "a,b,c",
        "one,two,three",
        " leading and trailing ",
        "multiple   spaces",
        "y",
        "Y",
        "az",
    ]
    cases = [([s], _ref_split_words(s)) for s in fixed]
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for _ in range(50):
        count = rng.randint(1, 8)
        parts = []
        for _ in range(count):
            length = rng.randint(1, 8)
            parts.append("".join(rng.choice(letters) for _ in range(length)))
        sep = rng.choice([" ", "  ", "   ", "\n", " \n "])
        text = sep.join(parts)
        if rng.random() < 0.5:
            text = sep + text
        if rng.random() < 0.5:
            text = text + sep
        cases.append(([text], _ref_split_words(text)))
    for _ in range(25):
        count = rng.randint(2, 8)
        parts = []
        for _ in range(count):
            length = rng.randint(1, 8)
            parts.append("".join(rng.choice(letters) for _ in range(length)))
        text = ",".join(parts)
        cases.append(([text], _ref_split_words(text)))
    for _ in range(25):
        length = rng.randint(0, 20)
        chars = letters + "0123456789!@#$%^&*()-"
        text = "".join(rng.choice(chars) for _ in range(length))
        if " " in text or "," in text:
            continue
        cases.append(([text], _ref_split_words(text)))
    return cases


def _build_P131():
    rng = random.Random(1131)
    cases = [
        ([1], 1),
        ([4], 0),
        ([235], 15),
        ([101], 1),
        ([111], 1),
        ([222], 0),
        ([10], 1),
        ([9], 9),
        ([10 ** 18], _ref_digits(10 ** 18)),
    ]
    for _ in range(100):
        n = rng.randint(1, 10 ** 18)
        cases.append(([n], _ref_digits(n)))
    return cases


def _build_P132():
    rng = random.Random(1132)
    fixed = [
        "[[]]",
        "[]]]]]]][[[[[]",
        "[][]",
        "[]",
        "[[][]]",
        "[[]][[",
        "[][]]",
        "[][][]",
        "[[][][",
        "[[[]]]",
        "[[",
        "]]",
        "[[][[]]]",
        "][[]][",
    ]
    cases = [([s], _ref_is_nested(s)) for s in fixed]
    # Put very long cases next: an exponential subsequence enumerator then
    # fails on its first long input instead of grinding through medium ones.
    cases.append((["[" * 469], False))
    cases.append((["]" * 469], False))
    cases.append((["[]" * 234 + "["], False))
    for k in [234, 150, 50, 10]:
        text = "[]" * k
        cases.append(([text], _ref_is_nested(text)))
    for k in [234, 100, 10, 2]:
        text = "[" * k + "]" * k
        cases.append(([text], _ref_is_nested(text)))
    for k in [1, 2, 5, 50]:
        text = "]]" + "[" * k + "]" * k + "[["
        cases.append(([text], _ref_is_nested(text)))
    for _ in range(110):
        length = rng.randint(1, 469)
        probability = rng.choice([0.3, 0.4, 0.5, 0.6])
        text = "".join(
            "[" if rng.random() < probability else "]"
            for _ in range(length)
        )
        cases.append(([text], _ref_is_nested(text)))
    return cases


def _build_P160():
    rng = random.Random(1160)
    cases = []
    operator_sets = [
        (["+"], [2, 3]),
        (["*"], [4, 5]),
        (["-"], [9, 2]),
        (["//"], [9, 2]),
        (["**"], [2, 5]),
        (["**", "**"], [2, 3, 2]),
        (["+", "*", "-"], [2, 3, 4, 5]),
        (["*", "+", "*"], [2, 3, 4, 5]),
        (["**", "+", "*"], [2, 3, 4, 5]),
        (["//", "*", "-"], [20, 3, 4, 5]),
        (["+", "//", "+"], [7, 6, 4, 1]),
    ]
    for operator, operand in operator_sets:
        cases.append(([operator, operand], _ref_do_algebra(operator, operand)))
    ops_pool = ["+", "-", "*", "//", "**"]
    for _ in range(120):
        n_ops = rng.randint(1, 6)
        if rng.random() < 0.35:
            operators = [rng.choice(ops_pool) for _ in range(n_ops)]
        else:
            operators = [rng.choice(["+", "-", "*", "//"]) for _ in range(n_ops)]
        if operators.count("**") > 1:
            operators = [op if op != "**" else "+" for op in operators]
        if "**" in operators:
            operands = [rng.randint(0, 6) for _ in range(n_ops + 1)]
        else:
            operands = [rng.randint(0, 12) for _ in range(n_ops + 1)]
        for i, op in enumerate(operators):
            if op == "//" and operands[i + 1] == 0:
                operands[i + 1] = 1
        try:
            expected = _ref_do_algebra(operators, operands)
        except Exception:
            continue
        if isinstance(expected, int) and expected.bit_length() > 2000:
            continue
        cases.append(([operators, operands], expected))
    return cases


_BUILDERS = {
    "P015": _build_P015,
    "P019": _build_P019,
    "P028": _build_P028,
    "P035": _build_P035,
    "P043": _build_P043,
    "P047": _build_P047,
    "P053": _build_P053,
    "P055": _build_P055,
    "P064": _build_P064,
    "P075": _build_P075,
    "P077": _build_P077,
    "P095": _build_P095,
    "P107": _build_P107,
    "P111": _build_P111,
    "P116": _build_P116,
    "P121": _build_P121,
    "P125": _build_P125,
    "P131": _build_P131,
    "P132": _build_P132,
    "P160": _build_P160,
}

_CASE_CACHE = {}


def _get_cases(task_id):
    if task_id not in _CASE_CACHE:
        _CASE_CACHE[task_id] = _BUILDERS[task_id]()
    return _CASE_CACHE[task_id]


# ---------------------------------------------------------------------------
# Child-process runner (embedded; written into the temporary directory)
# ---------------------------------------------------------------------------

HARNESS_SOURCE = r'''
import sys
import os
import json
import signal
import builtins


class _CaseTimeout(BaseException):
    pass


def _handler(signum, frame):
    raise _CaseTimeout()


def _encode(obj, depth=0):
    if depth > 60:
        return ["unsupported", "depth"]
    if obj is None:
        return ["none", None]
    if isinstance(obj, bool):
        return ["bool", bool(obj)]
    if isinstance(obj, int):
        return ["int", int(obj)]
    if isinstance(obj, float):
        return ["float", repr(float(obj))]
    if isinstance(obj, str):
        return ["str", str(obj)]
    if isinstance(obj, list):
        return ["list", [_encode(item, depth + 1) for item in obj]]
    if isinstance(obj, tuple):
        return ["tuple", [_encode(item, depth + 1) for item in obj]]
    if isinstance(obj, dict):
        return [
            "dict",
            [[_encode(key, depth + 1), _encode(value, depth + 1)]
             for key, value in obj.items()],
        ]
    module = getattr(type(obj), "__module__", "")
    if module.startswith("numpy"):
        try:
            import numpy as np
        except Exception:
            return ["unsupported", "numpy"]
        if isinstance(obj, np.bool_):
            return ["bool", bool(obj)]
        if isinstance(obj, np.integer):
            return ["int", int(obj)]
        if isinstance(obj, np.floating):
            return ["float", repr(float(obj))]
        if isinstance(obj, np.str_):
            return ["str", str(obj)]
        if isinstance(obj, np.ndarray):
            if obj.ndim == 0:
                return _encode(obj.item(), depth + 1)
            return _encode(obj.tolist(), depth + 1)
    return ["unsupported", type(obj).__name__]


def _emit(handle, obj):
    handle.write(json.dumps(obj) + "\n")
    handle.flush()


def main():
    src_path, in_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    with open(in_path, "r", encoding="utf-8") as handle:
        meta = json.load(handle)
    # The input file is no longer needed once the cases are in memory.
    try:
        os.unlink(in_path)
    except OSError:
        pass
    func_name = meta["func"]
    cases = meta["cases"]
    per_test = float(meta.get("per_test", 4.0))
    exec_timeout = float(meta.get("exec_timeout", 4.0))

    out = open(out_path, "w", encoding="utf-8")

    def fatal(message):
        try:
            _emit(out, {"i": -1, "ok": False, "e": str(message)[:2000]})
        except Exception:
            pass
        try:
            out.close()
        except Exception:
            pass
        os._exit(0)

    sys.argv = [src_path]

    try:
        with open(src_path, "r", encoding="utf-8") as handle:
            source = handle.read()
        compiled = compile(source, src_path, "exec")
    except BaseException as exc:
        fatal("compile: " + type(exc).__name__ + ": " + str(exc))

    signal.signal(signal.SIGALRM, _handler)
    namespace = {
        "__name__": "submission",
        "__file__": src_path,
        "__builtins__": builtins,
    }
    try:
        signal.setitimer(signal.ITIMER_REAL, exec_timeout)
        try:
            exec(compiled, namespace)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0.0)
    except BaseException as exc:
        fatal("exec: " + type(exc).__name__ + ": " + str(exc))

    func = namespace.get(func_name)
    if not callable(func):
        fatal("missing or non-callable function: " + func_name)

    for index, args in enumerate(cases):
        try:
            signal.signal(signal.SIGALRM, _handler)
            signal.setitimer(signal.ITIMER_REAL, per_test)
            try:
                result = func(*args)
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0.0)
            _emit(out, {"i": index, "ok": True, "v": _encode(result)})
        except _CaseTimeout:
            _emit(out, {"i": index, "ok": False, "e": "timeout"})
            try:
                out.close()
            except Exception:
                pass
            os._exit(0)
        except BaseException as exc:
            _emit(out, {
                "i": index,
                "ok": False,
                "e": type(exc).__name__ + ": " + str(exc)[:1000],
            })
            try:
                out.close()
            except Exception:
                pass
            os._exit(0)

    try:
        out.close()
    except Exception:
        pass
    os._exit(0)


if __name__ == "__main__":
    main()
'''


# ---------------------------------------------------------------------------
# Result comparison
# ---------------------------------------------------------------------------

class _Unsupported:
    pass


_UNSUPPORTED = _Unsupported()


def _decode(encoded):
    tag = encoded[0]
    if tag == "none":
        return None
    if tag == "bool":
        return bool(encoded[1])
    if tag == "int":
        return int(encoded[1])
    if tag == "float":
        return float(encoded[1])
    if tag == "str":
        return encoded[1]
    if tag == "list":
        return [_decode(item) for item in encoded[1]]
    if tag == "tuple":
        return tuple(_decode(item) for item in encoded[1])
    if tag == "dict":
        return {_decode(key): _decode(value) for key, value in encoded[1]}
    return _UNSUPPORTED


def _equal(expected, actual):
    if actual is _UNSUPPORTED:
        return False
    if isinstance(expected, bool):
        return expected == actual
    if isinstance(expected, float):
        if isinstance(actual, (int, float)) and not isinstance(actual, bool):
            try:
                return abs(actual - expected) <= 1e-6
            except Exception:
                return False
        return expected == actual
    if isinstance(expected, int):
        return expected == actual
    if isinstance(expected, (str, type(None))):
        return expected == actual
    if isinstance(expected, tuple):
        if not isinstance(actual, tuple) or len(expected) != len(actual):
            return False
        return all(_equal(e, a) for e, a in zip(expected, actual))
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(expected) != len(actual):
            return False
        return all(_equal(e, a) for e, a in zip(expected, actual))
    if isinstance(expected, dict):
        if not isinstance(actual, dict) or len(expected) != len(actual):
            return False
        for key, value in expected.items():
            if key not in actual:
                return False
            if not _equal(value, actual[key]):
                return False
        return True
    try:
        return expected == actual
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

PER_TEST_TIMEOUT = 4.0
EXEC_TIMEOUT = 4.0
TOTAL_TIMEOUT = 28.0


def verify(task_id, code):
    """Return "PASS" or "FAIL" for a submission.  Never raises."""
    try:
        if not isinstance(task_id, str) or task_id not in TASKS:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"

        cases = _get_cases(task_id)
        payload = {
            "func": TASKS[task_id],
            "cases": [list(args) for args, _expected in cases],
            "per_test": PER_TEST_TIMEOUT,
            "exec_timeout": EXEC_TIMEOUT,
        }

        temp_dir = tempfile.mkdtemp(prefix="grader_", dir=None)
        run_dir = tempfile.mkdtemp(prefix="grader_run_", dir=None)
        try:
            src_path = os.path.join(temp_dir, "submission.py")
            input_path = os.path.join(temp_dir, "cases.json")
            output_path = os.path.join(temp_dir, "results.jsonl")
            harness_path = os.path.join(temp_dir, "runner.py")

            with open(src_path, "w", encoding="utf-8") as handle:
                handle.write(code)
            with open(input_path, "w", encoding="utf-8") as handle:
                json.dump(payload, handle)
            with open(harness_path, "w", encoding="utf-8") as handle:
                handle.write(HARNESS_SOURCE)

            env = os.environ.copy()
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            try:
                subprocess.run(
                    [sys.executable, "-I", harness_path,
                     src_path, input_path, output_path],
                    # The submission's working directory contains none of the
                    # grader's files, so accidental file probing finds nothing.
                    cwd=run_dir,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    env=env,
                    timeout=TOTAL_TIMEOUT,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                return "FAIL"

            if not os.path.exists(output_path):
                return "FAIL"

            results = {}
            try:
                with open(output_path, "r", encoding="utf-8") as handle:
                    for line in handle:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            record = json.loads(line)
                        except Exception:
                            return "FAIL"
                        index = record.get("i")
                        if index is None or index in results:
                            continue
                        results[index] = record
            except Exception:
                return "FAIL"

            for index, (_args, expected) in enumerate(cases):
                record = results.get(index)
                if record is None or not record.get("ok"):
                    return "FAIL"
                try:
                    actual = _decode(record["v"])
                except Exception:
                    return "FAIL"
                if not _equal(expected, actual):
                    return "FAIL"
            return "PASS"
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
            shutil.rmtree(run_dir, ignore_errors=True)
    except BaseException:
        return "FAIL"
