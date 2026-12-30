"""Hidden grader for the function-level tasks in this batch.

The public entry point is ``verify(task_id, code)``.  Submitted programs are
never executed in this process: a small runner is started in a fresh Python
subprocess, given a time limit, and its typed results are compared here with
oracle values computed from the problem statements.
"""

from __future__ import annotations

import itertools
import json
import math
import os
import shutil
import random
import signal
import subprocess
import sys
import tempfile


TASK_IDS = (
    "P015", "P019", "P028", "P035", "P043", "P047", "P053", "P055",
    "P064", "P075", "P077", "P095", "P107", "P111", "P116", "P121",
    "P125", "P131", "P132", "P160",
)

FUNCTION_NAMES = {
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

# A generous per-call limit.  The reference solutions finish in well under a
# second; this leaves room for ordinary slow-but-finite implementations while
# still rejecting hangs promptly.
TIME_LIMIT_SECONDS = 8.0
MAX_RESULT_BYTES = 10_000_000
MAX_ENCODED_NODES = 200_000


def _encode_value(value, depth=0, state=None):
    """Encode a Python value so that tuple/list/dict types survive JSON."""
    if state is None:
        state = {"nodes": 0}
    state["nodes"] += 1
    if state["nodes"] > MAX_ENCODED_NODES:
        raise ValueError("value too large to encode")
    if depth > 20:
        raise ValueError("value nested too deeply")

    if value is None:
        return {"t": "none"}
    if type(value) is bool:
        return {"t": "bool", "v": value}
    if type(value) is int:
        return {"t": "int", "v": value}
    if type(value) is float:
        if math.isnan(value):
            return {"t": "float", "v": "nan"}
        if math.isinf(value):
            return {"t": "float", "v": "inf" if value > 0 else "-inf"}
        return {"t": "float", "v": value}
    if type(value) is str:
        if len(value) > 1_000_000:
            raise ValueError("string too large to encode")
        return {"t": "str", "v": value}
    if type(value) is list:
        return {
            "t": "list",
            "v": [_encode_value(item, depth + 1, state) for item in value],
        }
    if type(value) is tuple:
        return {
            "t": "tuple",
            "v": [_encode_value(item, depth + 1, state) for item in value],
        }
    if type(value) is dict:
        return {
            "t": "dict",
            "v": [
                [
                    _encode_value(key, depth + 1, state),
                    _encode_value(item, depth + 1, state),
                ]
                for key, item in value.items()
            ],
        }
    raise TypeError("unsupported result type")


def _decode_value(obj):
    """Inverse of _encode_value for values produced by the child runner."""
    kind = obj["t"]
    if kind == "none":
        return None
    if kind == "bool":
        return bool(obj["v"])
    if kind == "int":
        return int(obj["v"])
    if kind == "float":
        raw = obj["v"]
        if raw == "nan":
            return float("nan")
        if raw == "inf":
            return float("inf")
        if raw == "-inf":
            return float("-inf")
        return float(raw)
    if kind == "str":
        return str(obj["v"])
    if kind == "list":
        return [_decode_value(item) for item in obj["v"]]
    if kind == "tuple":
        return tuple(_decode_value(item) for item in obj["v"])
    if kind == "dict":
        return {
            _decode_value(key): _decode_value(item) for key, item in obj["v"]
        }
    raise ValueError("unknown encoded type")


def _is_multiply_prime(a):
    if a < 2:
        return False
    n = a
    count = 0
    divisor = 2
    while divisor * divisor <= n:
        while n % divisor == 0:
            n //= divisor
            count += 1
            if count > 3:
                return False
        divisor += 1
    if n > 1:
        count += 1
    return count == 3


def _integer_cube_root(n):
    """Largest x with x**3 <= n, for n >= 0."""
    if n <= 0:
        return 0
    x = int(round(n ** (1.0 / 3.0)))
    if x < 0:
        x = 0
    while (x + 1) ** 3 <= n:
        x += 1
    while x ** 3 > n:
        x -= 1
    return x


def _is_integer_cube(a):
    n = abs(a)
    x = _integer_cube_root(n)
    return x ** 3 == n


def _is_palindrome_number(x):
    return str(x) == str(x)[::-1]


def _even_odd_palindrome(n):
    even = 0
    odd = 0
    for x in range(1, n + 1):
        if _is_palindrome_number(x):
            if x % 2 == 0:
                even += 1
            else:
                odd += 1
    return (even, odd)


def _histogram_expected(test):
    counts = {}
    for char in test.split():
        counts[char] = counts.get(char, 0) + 1
    if not counts:
        return {}
    best = max(counts.values())
    return {char: count for char, count in counts.items() if count == best}


def _sort_array_expected(arr):
    return sorted(arr, key=lambda value: (bin(abs(value)).count("1"), value))


def _split_words_expected(txt):
    if any(ch in txt for ch in (" ", "\n", "\r", "\t", "\v", "\f")):
        return txt.split()
    if "," in txt:
        return txt.split(",")
    return sum(
        1
        for ch in txt
        if "a" <= ch <= "z" and (ord(ch) - ord("a")) % 2 == 1
    )


def _digits_expected(n):
    product = 1
    saw_odd = False
    for ch in str(n):
        digit = int(ch)
        if digit % 2 == 1:
            saw_odd = True
            product *= digit
    return product if saw_odd else 0


def _has_nested_balanced_substring(string):
    """Whether some contiguous balanced bracket substring has depth >= 2.

    This is the interpretation supported by the supplied examples and used by
    the reference implementation: depth is reached inside a valid bracket
    substring whose balance returns to zero.
    """
    length = len(string)
    for start in range(length):
        balance = 0
        max_balance = 0
        for end in range(start, length):
            balance += 1 if string[end] == "[" else -1
            if balance < 0:
                break
            if balance > max_balance:
                max_balance = balance
            if balance == 0 and max_balance >= 2:
                return True
    return False


def _algebra_expression(operators, operands):
    parts = [str(operands[0])]
    for operator, operand in zip(operators, operands[1:]):
        parts.append(operator)
        parts.append(str(operand))
    return " ".join(parts)


def _algebra_expected(operators, operands):
    expression = _algebra_expression(operators, operands)
    # The expression is assembled by the grader from fixed integer/operator
    # literals, never from the submission.
    return eval(expression, {"__builtins__": {}}, {})


def _pairs_sum_to_zero_expected(values):
    seen = set()
    for value in values:
        if -value in seen:
            return True
        seen.add(value)
    return False


def _median_expected(values):
    ordered = sorted(values)
    length = len(ordered)
    middle = length // 2
    if length % 2 == 1:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def _check_dict_case_expected(mapping):
    if not mapping:
        return False
    all_lower = all(
        isinstance(key, str) and key.islower() for key in mapping.keys()
    )
    all_upper = all(
        isinstance(key, str) and key.isupper() for key in mapping.keys()
    )
    return all_lower or all_upper


def _vowels_count_expected(word):
    count = 0
    last = len(word) - 1
    for index, char in enumerate(word):
        lower = char.lower()
        if lower in "aeiou":
            count += 1
        elif lower == "y" and index == last:
            count += 1
    return count


def _is_nested_subsequence(string):
    """Literal subsequence reading: [ [ ] ] as a subsequence."""
    length = len(string)
    for a in range(length):
        if string[a] != "[":
            continue
        for b in range(a + 1, length):
            if string[b] != "[":
                continue
            for c in range(b + 1, length):
                if string[c] != "]":
                    continue
                for d in range(c + 1, length):
                    if string[d] == "]":
                        return True
    return False


def _build_cases():
    cases = {}
    rng = random.Random(20261211)

    cases["P015"] = [
        ((0,), "0"),
        ((1,), "0 1"),
        ((2,), "0 1 2"),
        ((5,), "0 1 2 3 4 5"),
        ((9,), " ".join(str(i) for i in range(10))),
        ((10,), " ".join(str(i) for i in range(11))),
        ((37,), " ".join(str(i) for i in range(38))),
        ((100,), " ".join(str(i) for i in range(101))),
    ]

    numeral_rank = {
        word: number
        for number, word in enumerate(
            "zero one two three four five six seven eight nine".split()
        )
    }
    p019_inputs = [
        "",
        "zero",
        "nine",
        "three one five",
        "zero nine two",
        "two two one",
        "five four five",
        "nine eight seven six five four three two one zero",
        "four zero eight one",
        "six six two two nine",
    ]
    cases["P019"] = [
        (
            (text,),
            " ".join(sorted(text.split(), key=numeral_rank.__getitem__)),
        )
        for text in p019_inputs
    ]

    cases["P028"] = [
        (([],), ""),
        ((["a", "b", "c"],), "abc"),
        (([""],), ""),
        ((["", "x", ""],), "x"),
        ((["hello", " ", "world"],), "hello world"),
        ((["ab", "cd", "ef", "gh"],), "abcdefgh"),
        ((["a"] * 64,), "a" * 64),
        ((["é", "ü", "ß"],), "éüß"),
    ]

    cases["P035"] = [
        (([1, 2, 3],), 3),
        (([5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],), 123),
        (([0],), 0),
        (([-5, -2, -9],), -2),
        (([7, 7, 7],), 7),
        (([-1000000000, 42, 999999999],), 999999999),
        (([1, 1, 0, 1],), 1),
    ]

    cases["P043"] = [
        (([1, 3, 5, 0],), False),
        (([1, 3, -2, 1],), False),
        (([1, 2, 3, 7],), False),
        (([2, 4, -5, 3, 5, 7],), True),
        (([1],), False),
        (([],), False),
        (([0],), False),
        (([0, 0],), True),
        (([-1, 1],), True),
        (([5, -5],), True),
        (([2, 2, -2],), True),
        (([0, 1, -1],), True),
        (([1, -1, 2, -2],), True),
        (([-3, -2, -1],), False),
        (([1000000000, -1000000000],), True),
    ]

    cases["P047"] = [
        (([3, 1, 2, 4, 5],), 3),
        (([-10, 4, 6, 1000, 10, 20],), 8.0),
        (([1, 2],), 1.5),
        (([5],), 5),
        (([-5],), -5),
        (([1, 1],), 1.0),
        (([0, 0, 0],), 0),
        (([-3, -1, -2],), -2),
        (([10, 2, 8, 4],), 6.0),
        (([1, 2, 3, 4],), 2.5),
        (([3, 1, 2],), 2),
        (([7, 1, 7],), 7),
        (([1.5, 2.5],), 2.0),
    ]

    cases["P053"] = [
        ((2, 3), 5),
        ((5, 7), 12),
        ((0, 0), 0),
        ((-1, 2), 1),
        ((-3, -4), -7),
        ((123, -23), 100),
        ((1000000000, 1000000000), 2000000000),
    ]

    fib_values = [0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55]
    fib_cases = []
    for n in range(len(fib_values)):
        fib_cases.append(((n,), fib_values[n]))
    for n, value in [
        (15, 610),
        (20, 6765),
        (25, 75025),
        (30, 832040),
    ]:
        fib_cases.append(((n,), value))
    cases["P055"] = fib_cases

    cases["P064"] = [
        (("abcde",), 2),
        (("ACEDY",), 3),
        (("",), 0),
        (("y",), 1),
        (("Y",), 1),
        (("yes",), 1),
        (("yellow",), 2),
        (("sky",), 1),
        (("skyY",), 1),
        (("rhythm",), 0),
        (("system",), 1),
        (("analysis",), 3),
        (("aeiou",), 5),
        (("bcd",), 0),
        (("xyz",), 0),
        (("ay",), 2),
        (("by",), 1),
        (("YET",), 1),
    ]

    cases["P075"] = [
        ((a,), _is_multiply_prime(a)) for a in range(100)
    ]

    cube_inputs = list(range(-100, 101))
    cube_inputs += [
        -1000, -729, -512, -343, -216, -125, -64, -27, -8, -1,
        1, 8, 27, 64, 125, 216, 343, 512, 729, 1000,
        -999, -65, -28, 2, 3, 4, 26, 28, 63, 65, 124, 126, 180, 999,
    ]
    seen_cube_inputs = set()
    cube_cases = []
    for a in cube_inputs:
        if a in seen_cube_inputs:
            continue
        seen_cube_inputs.add(a)
        cube_cases.append(((a,), _is_integer_cube(a)))
    cases["P077"] = cube_cases

    cases["P095"] = [
        (({},), False),
        (({"a": "apple", "b": "banana"},), True),
        (({"a": "apple", "A": "banana", "B": "banana"},), False),
        (({"a": "apple", 8: "banana"},), False),
        (
            (
                {"Name": "John", "Age": "36", "City": "Houston"},
            ),
            False,
        ),
        (({"STATE": "NC", "ZIP": "12345"},), True),
        (({"A": "x", "B": "y"},), True),
        (({"a": "x"},), True),
        (({"A": "x", "b": "y"},), False),
        (({"a": "x", "b": "y", "c": 1},), True),
        (({"ABC": "x", "DEF": "y"},), True),
        (({"abc": "x", "DEF": "y"},), False),
        (({"lower": 1, "UPPER": 2},), False),
    ]

    cases["P107"] = [
        ((n,), _even_odd_palindrome(n)) for n in range(1, 1001)
    ]

    histogram_inputs = [
        "",
        "a",
        "a b c",
        "a b b a",
        "a b c a b",
        "b b b b a",
        "z y x",
        "a a b b c",
        "a b c c",
        "m m n n n",
        "q r r s s t",
    ]
    cases["P111"] = [
        ((text,), _histogram_expected(text)) for text in histogram_inputs
    ]

    sort_array_inputs = [
        [],
        [0],
        [1, 5, 2, 3, 4],
        [1, 0, 2, 3, 4],
        [0, 1, 2, 3, 4, 5, 6, 7, 8],
        [7, 7, 1, 2, 3],
        [8, 4, 2, 1],
        [1024, 512, 256, 128],
        [15, 7, 3, 1, 0, 2, 4, 8],
        [100, 99, 98, 97, 96],
        [123456, 654321, 111111, 222222],
    ]
    cases["P116"] = [
        ((arr,), _sort_array_expected(arr)) for arr in sort_array_inputs
    ]

    cases["P121"] = [
        (([5, 8, 7, 1],), 12),
        (([3, 3, 3, 3, 3],), 9),
        (([30, 13, 24, 321],), 0),
        (([1],), 1),
        (([2],), 0),
        (([1, 100, 3, 100, 5],), 9),
        (([-1, 2, -3, 4, -5],), -9),
        (([2, 3, 4],), 0),
        (([0, 0, 0],), 0),
        (([7, 7, 7, 7],), 14),
        (([1, 2],), 1),
    ]

    split_inputs = [
        "Hello world!",
        "Hello,world!",
        "abcdef",
        "",
        "a b,c",
        "foo,bar,baz",
        "Hello, world!",
        "abc",
        "ace",
        "bdf",
        "A,B",
        "ABCDEF",
        "ABCdef",
        "aBcDeF",
        "hello\tworld",
        "hello\nworld",
        "no_whitespace_or_comma",
        "z",
        "az",
    ]
    cases["P125"] = [
        ((text,), _split_words_expected(text)) for text in split_inputs
    ]

    digit_inputs = [
        1, 4, 5, 10, 12, 100, 101, 111, 235, 24680, 506, 999,
        222, 123456789, 987654321, 700000001,
    ]
    cases["P131"] = [
        ((n,), _digits_expected(n)) for n in digit_inputs
    ]

    nested_inputs = [
        "",
        "[",
        "]",
        "[]",
        "[[]]",
        "[]]]]]]][[[[[]",
        "[][]",
        "[[][]]",
        "[[]][[",
        "[[]",
        "[]]",
        "[][[]]",
        "[[[]]]",
        "[[[][]]]",
        "[][][[]][]",
        "[[][",
        "[[]]]",
        "[[[]]",
    ]
    # Add all short bracket strings for which the contiguous-substring and
    # literal-subsequence readings agree.  Ambiguous strings are deliberately
    # not graded, so either reasonable interpretation is accepted.
    for length in range(9):
        for chars in itertools.product("[]", repeat=length):
            text = "".join(chars)
            contiguous = _has_nested_balanced_substring(text)
            subsequence = _is_nested_subsequence(text)
            if contiguous == subsequence:
                nested_inputs.append(text)
    unique_nested_inputs = []
    seen_nested = set()
    for text in nested_inputs:
        if text not in seen_nested:
            seen_nested.add(text)
            unique_nested_inputs.append(text)
    cases["P132"] = [
        ((text,), _has_nested_balanced_substring(text))
        for text in unique_nested_inputs
    ]

    algebra_inputs = [
        (["+", "*", "-"], [2, 3, 4, 5]),
        (["**", "+"], [2, 3, 1]),
        (["+", "**"], [2, 3, 2]),
        (["//", "*"], [20, 3, 4]),
        (["**", "**"], [2, 3, 2]),
        (["-", "-"], [10, 3, 2]),
        (["//", "//"], [100, 5, 2]),
        (["*", "//"], [7, 8, 3]),
        (["+", "//", "**"], [100, 7, 2, 3]),
        (["**", "-", "**", "+"], [2, 3, 4, 2, 1]),
        (["+", "+", "+"], [0, 1, 2, 3]),
        (["*", "*", "*"], [2, 3, 4, 5]),
        (["//", "+"], [9, 4, 1]),
        (["-", "+"], [5, 3, 2]),
        (["**", "*"], [2, 3, 4]),
        (["*", "**"], [2, 3, 2]),
        (["//", "**"], [100, 3, 2]),
        (["-", "*"], [2, 3, 4]),
        (["*", "-"], [2, 3, 4]),
        (["+", "**", "-"], [1, 2, 3, 4]),
        (["//", "-"], [10, 2, 3]),
        (["**", "+", "*"], [2, 3, 4, 5]),
        (["*", "+"], [1000000, 1000000, 1000000]),
    ]
    cases["P160"] = [
        ((operators, operands), _algebra_expected(operators, operands))
        for operators, operands in algebra_inputs
    ]

    # Deterministic pseudo-random coverage.  Every generator below is
    # constrained to the valid input domain described in DECISIONS.md.
    extra_p015 = set()
    while len(extra_p015) < 12:
        extra_p015.add(rng.randrange(0, 201))
    for n in sorted(extra_p015):
        cases["P015"].append(((n,), " ".join(str(i) for i in range(n + 1))))

    numeral_words = "zero one two three four five six seven eight nine".split()
    for _ in range(15):
        words = [rng.choice(numeral_words) for _ in range(rng.randrange(0, 13))]
        text = " ".join(words)
        cases["P019"].append(
            (
                (text,),
                " ".join(sorted(words, key=numeral_rank.__getitem__)),
            )
        )

    string_pool = ["", "a", "b", "bc", "xyz", " ", "hello", "é", "ZZ"]
    for _ in range(15):
        values = [
            rng.choice(string_pool) for _ in range(rng.randrange(0, 41))
        ]
        cases["P028"].append(((values,), "".join(values)))

    for _ in range(15):
        values = [
            rng.randrange(-1000, 1001)
            for _ in range(rng.randrange(1, 31))
        ]
        cases["P035"].append(((values,), max(values)))

    for _ in range(25):
        values = [
            rng.randrange(-20, 21)
            for _ in range(rng.randrange(0, 21))
        ]
        cases["P043"].append(((values,), _pairs_sum_to_zero_expected(values)))

    for _ in range(15):
        values = [
            rng.randrange(-100, 101)
            for _ in range(rng.randrange(1, 21))
        ]
        cases["P047"].append(((values,), _median_expected(values)))

    for _ in range(15):
        x = rng.randrange(-1000000, 1000001)
        y = rng.randrange(-1000000, 1000001)
        cases["P053"].append(((x, y), x + y))

    existing_fib_ns = {args[0] for args, _expected in cases["P055"]}
    fib_all = [0, 1]
    for _ in range(2, 31):
        fib_all.append(fib_all[-1] + fib_all[-2])
    for n in range(31):
        if n not in existing_fib_ns:
            cases["P055"].append(((n,), fib_all[n]))

    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for _ in range(20):
        word = "".join(
            rng.choice(letters) for _ in range(rng.randrange(0, 17))
        )
        cases["P064"].append(((word,), _vowels_count_expected(word)))

    key_pool = ["a", "b", "abc", "hello", "A", "B", "ABC", "STATE", "Name", "aB", "Ab"]
    for _ in range(20):
        mapping = {}
        for _ in range(rng.randrange(0, 6)):
            key = rng.choice(key_pool)
            mapping[key] = rng.randrange(0, 5)
        if rng.random() < 0.15:
            mapping[rng.randrange(0, 5)] = "value"
        cases["P095"].append(((mapping,), _check_dict_case_expected(mapping)))

    lower_letters = "abcdefghijklmnopqrstuvwxyz"
    for _ in range(20):
        tokens = [
            rng.choice(lower_letters) for _ in range(rng.randrange(0, 21))
        ]
        text = " ".join(tokens)
        cases["P111"].append(((text,), _histogram_expected(text)))

    for _ in range(20):
        arr = [
            rng.randrange(0, 501) for _ in range(rng.randrange(0, 21))
        ]
        cases["P116"].append(((arr,), _sort_array_expected(arr)))

    for _ in range(20):
        values = [
            rng.randrange(-100, 101)
            for _ in range(rng.randrange(1, 21))
        ]
        expected = sum(value for index, value in enumerate(values) if index % 2 == 0 and value % 2 != 0)
        cases["P121"].append(((values,), expected))

    split_chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ, \t\n"
    for _ in range(20):
        text = "".join(
            rng.choice(split_chars) for _ in range(rng.randrange(0, 21))
        )
        cases["P125"].append(((text,), _split_words_expected(text)))

    for _ in range(20):
        n = rng.randrange(1, 1000000001)
        cases["P131"].append(((n,), _digits_expected(n)))

    algebra_operators = ["+", "-", "*", "//", "**"]
    for _ in range(20):
        operator_count = rng.randrange(1, 6)
        while True:
            operators = [rng.choice(algebra_operators) for _ in range(operator_count)]
            if all(not (operators[i] == "**" and operators[i + 1] == "**") for i in range(operator_count - 1)):
                break
        operands = [rng.randrange(1, 10)]
        for operator in operators:
            if operator == "**":
                operands.append(rng.randrange(1, 5))
            else:
                operands.append(rng.randrange(1, 10))
        cases["P160"].append(
            ((operators, operands), _algebra_expected(operators, operands))
        )

    return cases


_CASES = _build_cases()


_RUNNER_SOURCE = r'''
import json
import math
import sys

MAX_NODES = 200000


def enc(value, depth=0, state=None):
    if state is None:
        state = {"nodes": 0}
    state["nodes"] += 1
    if state["nodes"] > MAX_NODES:
        raise ValueError("result too large")
    if depth > 20:
        raise ValueError("result nested too deeply")

    if value is None:
        return {"t": "none"}
    if type(value) is bool:
        return {"t": "bool", "v": value}
    if type(value) is int:
        return {"t": "int", "v": value}
    if type(value) is float:
        if math.isnan(value):
            return {"t": "float", "v": "nan"}
        if math.isinf(value):
            return {"t": "float", "v": "inf" if value > 0 else "-inf"}
        return {"t": "float", "v": value}
    if type(value) is str:
        if len(value) > 1000000:
            raise ValueError("result string too large")
        return {"t": "str", "v": value}
    if type(value) is list:
        return {"t": "list", "v": [enc(item, depth + 1, state) for item in value]}
    if type(value) is tuple:
        return {"t": "tuple", "v": [enc(item, depth + 1, state) for item in value]}
    if type(value) is dict:
        return {
            "t": "dict",
            "v": [
                [enc(key, depth + 1, state), enc(item, depth + 1, state)]
                for key, item in value.items()
            ],
        }
    raise TypeError("unsupported result type")


def dec(obj):
    kind = obj["t"]
    if kind == "none":
        return None
    if kind == "bool":
        return bool(obj["v"])
    if kind == "int":
        return int(obj["v"])
    if kind == "float":
        raw = obj["v"]
        if raw == "nan":
            return float("nan")
        if raw == "inf":
            return float("inf")
        if raw == "-inf":
            return float("-inf")
        return float(raw)
    if kind == "str":
        return str(obj["v"])
    if kind == "list":
        return [dec(item) for item in obj["v"]]
    if kind == "tuple":
        return tuple(dec(item) for item in obj["v"])
    if kind == "dict":
        return {dec(key): dec(item) for key, item in obj["v"]}
    raise ValueError("unknown encoded type")


_open = open
_dump = json.dump


def main():
    code_path, tests_path, result_path, func_name = sys.argv[1:5]
    result = {"status": "ok", "results": []}
    try:
        with _open(code_path, "r", encoding="utf-8") as handle:
            source = handle.read()
        with _open(tests_path, "r", encoding="utf-8") as handle:
            specs = json.load(handle)

        namespace = {
            "__name__": "__submission__",
            "__file__": code_path,
            "__builtins__": __builtins__,
        }
        compiled = compile(source, code_path, "exec")
        exec(compiled, namespace, namespace)

        function = namespace.get(func_name)
        if not callable(function):
            result = {"status": "missing_function", "results": []}
        else:
            for spec in specs:
                args = [dec(item) for item in spec["args"]]
                try:
                    value = function(*args)
                    result["results"].append({"ok": True, "value": enc(value)})
                except BaseException as exc:
                    result["results"].append(
                        {"ok": False, "error": type(exc).__name__}
                    )
    except BaseException as exc:
        result = {"status": "load_error", "error": type(exc).__name__, "results": []}

    try:
        with _open(result_path, "w", encoding="utf-8") as handle:
            _dump(result, handle)
    except BaseException:
        pass


if __name__ == "__main__":
    main()
'''


def _run_in_subprocess(task_id, code, cases):
    temp_dir = tempfile.mkdtemp(prefix="hidden_grader_")
    try:
        code_path = os.path.join(temp_dir, "submission.py")
        tests_path = os.path.join(temp_dir, "tests.json")
        runner_path = os.path.join(temp_dir, "runner.py")
        result_path = os.path.join(temp_dir, "result.json")

        with open(code_path, "w", encoding="utf-8") as handle:
            handle.write(code)

        specs = []
        for args, _expected in cases:
            specs.append({"args": [_encode_value(arg) for arg in args]})
        with open(tests_path, "w", encoding="utf-8") as handle:
            json.dump(specs, handle)

        with open(runner_path, "w", encoding="utf-8") as handle:
            handle.write(_RUNNER_SOURCE)

        command = [
            sys.executable,
            "-I",
            runner_path,
            code_path,
            tests_path,
            result_path,
            FUNCTION_NAMES[task_id],
        ]
        process = subprocess.Popen(
            command,
            cwd=temp_dir,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )
        timed_out = False
        try:
            process.wait(timeout=TIME_LIMIT_SECONDS)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(os.getpgid(process.pid), signal.SIGKILL)
            except BaseException:
                try:
                    process.kill()
                except BaseException:
                    pass
            try:
                process.wait(timeout=2)
            except BaseException:
                pass

        # Remove any descendant processes a submission may have left behind.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except BaseException:
            pass

        if timed_out:
            return None
        if not os.path.isfile(result_path):
            return None
        try:
            if os.path.getsize(result_path) > MAX_RESULT_BYTES:
                return None
            with open(result_path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except BaseException:
            return None
    except BaseException:
        return None
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def _values_equal(expected, actual):
    if type(expected) is bool:
        return type(actual) is bool and actual == expected

    if type(expected) in (int, float):
        if type(actual) is bool:
            return False
        if type(actual) not in (int, float):
            return False
        if type(expected) is int and type(actual) is int:
            return actual == expected
        try:
            return math.isclose(
                actual,
                expected,
                rel_tol=1e-9,
                abs_tol=1e-9,
            )
        except (TypeError, ValueError, OverflowError):
            return False

    if type(expected) is str:
        return type(actual) is str and actual == expected

    if type(expected) is list:
        if type(actual) is not list or len(actual) != len(expected):
            return False
        return all(
            _values_equal(exp_item, act_item)
            for exp_item, act_item in zip(expected, actual)
        )

    if type(expected) is tuple:
        if type(actual) is not tuple or len(actual) != len(expected):
            return False
        return all(
            _values_equal(exp_item, act_item)
            for exp_item, act_item in zip(expected, actual)
        )

    if type(expected) is dict:
        if type(actual) is not dict or len(actual) != len(expected):
            return False
        actual_items = list(actual.items())
        used = [False] * len(actual_items)
        for exp_key, exp_value in expected.items():
            found = False
            for index, (act_key, act_value) in enumerate(actual_items):
                if used[index]:
                    continue
                if _values_equal(exp_key, act_key) and _values_equal(
                    exp_value, act_value
                ):
                    used[index] = True
                    found = True
                    break
            if not found:
                return False
        return True

    if expected is None:
        return actual is None

    return expected == actual


def verify(task_id: str, code: str) -> str:
    """Return ``"PASS"`` iff ``code`` solves the requested task."""
    try:
        if not isinstance(task_id, str) or task_id not in TASK_IDS:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"

        cases = _CASES.get(task_id)
        if not cases:
            return "FAIL"

        payload = _run_in_subprocess(task_id, code, cases)
        if not isinstance(payload, dict):
            return "FAIL"
        if payload.get("status") != "ok":
            return "FAIL"

        encoded_results = payload.get("results")
        if not isinstance(encoded_results, list):
            return "FAIL"
        if len(encoded_results) != len(cases):
            return "FAIL"

        for (_args, expected), encoded in zip(cases, encoded_results):
            if not isinstance(encoded, dict) or encoded.get("ok") is not True:
                return "FAIL"
            try:
                actual = _decode_value(encoded["value"])
            except BaseException:
                return "FAIL"
            if not _values_equal(expected, actual):
                return "FAIL"

        return "PASS"
    except BaseException:
        return "FAIL"
