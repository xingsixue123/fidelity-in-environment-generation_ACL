import random


random.seed(20261210)


def _pairs_sum_to_zero_expected(values):
    for first_index, first_value in enumerate(values):
        for second_value in values[first_index + 1:]:
            if first_value + second_value == 0:
                return True
    return False


def _median(values):
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def _palindrome_counts(limit):
    even_count = 0
    odd_count = 0
    for value in range(1, limit + 1):
        if str(value) == str(value)[::-1]:
            if value % 2 == 0:
                even_count += 1
            else:
                odd_count += 1
    return (even_count, odd_count)


def _histogram_expected(text):
    counts = {}
    for letter in text.split():
        counts[letter] = counts.get(letter, 0) + 1
    if not counts:
        return {}
    highest = max(counts.values())
    return {letter: count for letter, count in counts.items() if count == highest}


def _sort_array_expected(values):
    return sorted(values, key=lambda value: (bin(value).count("1"), value))


def _split_words_expected(text):
    if any(character.isspace() for character in text):
        return text.split()
    if "," in text:
        return text.split(",")
    return sum(
        1
        for character in text
        if "a" <= character <= "z" and (ord(character) - ord("a")) % 2 == 1
    )


def _is_nested_expected(text):
    for first_index, first_character in enumerate(text):
        if first_character != "[":
            continue
        for second_index in range(first_index + 1, len(text)):
            if text[second_index] != "[":
                continue
            for third_index in range(second_index + 1, len(text)):
                if text[third_index] != "]":
                    continue
                for fourth_index in range(third_index + 1, len(text)):
                    if text[fourth_index] == "]":
                        return True
    return False


def _do_algebra_cases(count):
    cases = []
    fixed_cases = [
        (["+"], [2, 3]),
        (["-"], [5, 2]),
        (["*"], [2, 3]),
        (["//"], [7, 2]),
        (["**"], [2, 3]),
        (["+", "*"], [2, 3, 4]),
        (["*", "+"], [2, 3, 4]),
        (["+ ", "//"], [10, 3, 4]),
        (["//", "*"], [7, 2, 3]),
        (["- ", "**"], [5, 2, 3]),
        (["**", "*"], [2, 3, 4]),
        (["*", "**"], [2, 3, 4]),
        (["**", "**"], [2, 3, 2]),
    ]
    for operators, operands in fixed_cases:
        expression = str(operands[0])
        for operator, operand in zip(operators, operands[1:]):
            expression += f" {operator.strip()} {operand}"
        cases.append({"args": [operators, operands], "expected": eval(expression)})

    operator_choices = ["+", "-", "*", "//", "**"]
    for _ in range(count):
        length = random.randint(1, 4)
        operators = []
        operands = [random.randint(0, 9)]
        exponent_count = 0
        for _ in range(length):
            operator = random.choice(operator_choices)
            if operator == "**" and (exponent_count or operands[-1] > 4):
                operator = random.choice(["+", "-", "*", "//"])
            if operator == "**":
                exponent_count = 1
                next_operand = random.randint(0, 3)
            elif operator == "//":
                next_operand = random.randint(1, 9)
            else:
                next_operand = random.randint(0, 9)
            operators.append(operator)
            operands.append(next_operand)
        expression = str(operands[0])
        for operator, operand in zip(operators, operands[1:]):
            expression += f" {operator} {operand}"
        cases.append({"args": [operators, operands], "expected": eval(expression)})
    return cases


def _build_tests():
    tests = {}

    tests["P015"] = {
        "function": "string_sequence",
        "cases": [
            {
                "args": [n],
                "expected": " ".join(str(value) for value in range(n + 1)),
            }
            for n in [0, 1, 2, 5, 10, 20]
        ],
    }

    number_words = [
        "zero", "one", "two", "three", "four",
        "five", "six", "seven", "eight", "nine",
    ]
    word_order = {word: index for index, word in enumerate(number_words)}
    p019_inputs = [
        [],
        ["three"],
        ["three", "one", "five"],
        ["nine", "zero", "one", "five"],
        ["five", "five", "zero", "nine", "one", "eight"],
    ]
    for _ in range(15):
        p019_inputs.append(
            random.choices(number_words, k=random.randint(1, 12))
        )
    tests["P019"] = {
        "function": "sort_numbers",
        "cases": [
            {
                "args": [" ".join(words)],
                "expected": " ".join(sorted(words, key=word_order.get)),
            }
            for words in p019_inputs
        ],
    }

    tests["P028"] = {
        "function": "concatenate",
        "cases": [
            {"args": [[]], "expected": ""},
            {"args": [["a"]], "expected": "a"},
            {"args": [["a", "b", "c"]], "expected": "abc"},
            {"args": [["abc", "", "de"]], "expected": "abcde"},
            {"args": [["", "", ""]], "expected": ""},
        ],
    }

    p035_inputs = [
        [1],
        [1, 2, 3],
        [3, 1, 2],
        [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
        [-10, -9, -8],
        [0, 0, 0],
    ]
    for _ in range(15):
        p035_inputs.append(
            [random.randint(-1000, 1000) for _ in range(random.randint(1, 30))]
        )
    tests["P035"] = {
        "function": "max_element",
        "cases": [
            {"args": [values], "expected": max(values)} for values in p035_inputs
        ],
    }

    p043_inputs = [
        [],
        [0],
        [1, 3, 5, 0],
        [1, 3, -2, 1],
        [1, 2, 3, 7],
        [2, 4, -5, 3, 5, 7],
        [1],
        [0, 0],
        [1, -1],
        [1, 1, -1],
        [1, -1, 1],
    ]
    for _ in range(20):
        p043_inputs.append(
            [random.randint(-50, 50) for _ in range(random.randint(0, 20))]
        )
    tests["P043"] = {
        "function": "pairs_sum_to_zero",
        "cases": [
            {
                "args": [values],
                "expected": _pairs_sum_to_zero_expected(values),
            }
            for values in p043_inputs
        ],
    }

    p047_inputs = [
        [3, 1, 2, 4, 5],
        [-10, 4, 6, 1000, 10, 20],
        [1],
        [1, 2],
        [2, 97, 4, 1],
        [0, 0, 0],
        [-5, -1, -3],
    ]
    for _ in range(20):
        p047_inputs.append(
            [random.randint(-1000, 1000) for _ in range(random.randint(1, 30))]
        )
    tests["P047"] = {
        "function": "median",
        "cases": [
            {"args": [values], "expected": _median(values)}
            for values in p047_inputs
        ],
    }

    tests["P053"] = {
        "function": "add",
        "cases": [
            {"args": [x, y], "expected": x + y}
            for x, y in [
                (0, 0),
                (0, 5),
                (2, 3),
                (5, 7),
                (-2, 3),
                (-5, -7),
                (1000000, 2000000),
            ]
        ],
    }

    fibonacci = [0, 1]
    for _ in range(30):
        fibonacci.append(fibonacci[-1] + fibonacci[-2])
    tests["P055"] = {
        "function": "fib",
        "cases": [
            {"args": [n], "expected": fibonacci[n]} for n in range(26)
        ],
    }

    vowels = set("aeiou")
    p064_inputs = ["abcde", "ACEDY", "a", "A", "y", "Y", "xyz", "bcdfgY"]
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for _ in range(25):
        word = "".join(random.choice(alphabet) for _ in range(random.randint(1, 30)))
        p064_inputs.append(word)
    tests["P064"] = {
        "function": "vowels_count",
        "cases": [
            {
                "args": [word],
                "expected": sum(
                    character.lower() in vowels
                    for character in word[:-1]
                )
                + (word[-1].lower() == "y"),
            }
            for word in p064_inputs
        ],
    }

    def prime_factor_count(value):
        count = 0
        divisor = 2
        while divisor * divisor <= value:
            while value % divisor == 0:
                count += 1
                value //= divisor
            divisor += 1
        if value > 1:
            count += 1
        return count

    tests["P075"] = {
        "function": "is_multiply_prime",
        "cases": [
            {
                "args": [value],
                "expected": 1 <= value < 100 and prime_factor_count(value) == 3,
            }
            for value in range(1, 100)
        ],
    }

    cubes = {value ** 3 for value in range(-25, 26)}
    p077_values = sorted(cubes)
    for value in range(-25, 26):
        for offset in (1, -1):
            candidate = value ** 3 + offset
            if -16000 <= candidate <= 16000 and candidate not in cubes:
                p077_values.append(candidate)
    p077_values = sorted(set(p077_values))
    tests["P077"] = {
        "function": "iscube",
        "cases": [
            {
                "args": [value],
                "expected": (
                    round(abs(value) ** (1 / 3))
                    * (1 if value >= 0 else -1)
                ) ** 3
                == value,
            }
            for value in p077_values
        ],
    }

    p095_cases = [
        {},
        {"a": 1},
        {"A": 1},
        {"a": 1, "b": 2},
        {"A": 1, "B": 2},
        {"a": 1, "A": 2},
        {"a": 1, 8: 2},
        {"Name": "John", "Age": "36", "City": "Houston"},
        {"STATE": "NC", "ZIP": "12345"},
        {"a": 1, "b": 2, "C": 3},
    ]
    tests["P095"] = {
        "function": "check_dict_case",
        "cases": [
            {
                "args": [mapping],
                "expected": bool(mapping)
                and all(isinstance(key, str) for key in mapping)
                and (
                    all(key.islower() for key in mapping)
                    or all(key.isupper() for key in mapping)
                ),
            }
            for mapping in p095_cases
        ],
    }

    tests["P107"] = {
        "function": "even_odd_palindrome",
        "cases": [
            {"args": [n], "expected": _palindrome_counts(n)}
            for n in range(1, 1001)
        ],
    }

    p111_inputs = [
        "",
        "a",
        "a b",
        "a b c",
        "a b b a",
        "a b c a b",
        "b b b b a",
        "a a b b c c",
        "z z y",
    ]
    for _ in range(20):
        p111_inputs.append(
            " ".join(random.choice("abcxyz") for _ in range(random.randint(0, 15)))
        )
    tests["P111"] = {
        "function": "histogram",
        "cases": [
            {"args": [text], "expected": _histogram_expected(text)}
            for text in p111_inputs
        ],
    }

    p116_inputs = [
        [],
        [0],
        [1],
        [0, 1],
        [1, 5, 2, 3, 4],
        [1, 0, 2, 3, 4],
        [7, 8, 9, 10, 11, 12],
        [255, 256, 257, 258],
    ]
    for _ in range(25):
        p116_inputs.append(
            [random.randint(0, 1000) for _ in range(random.randint(0, 40))]
        )
    tests["P116"] = {
        "function": "sort_array",
        "cases": [
            {"args": [values], "expected": _sort_array_expected(values)}
            for values in p116_inputs
        ],
    }

    p121_inputs = [
        [5, 8, 7, 1],
        [3, 3, 3, 3, 3],
        [30, 13, 24, 321],
        [1],
        [2],
        [-1, -2, -3, -4],
    ]
    for _ in range(25):
        p121_inputs.append(
            [random.randint(-100, 100) for _ in range(random.randint(1, 30))]
        )
    tests["P121"] = {
        "function": "solution",
        "cases": [
            {
                "args": [values],
                "expected": sum(
                    value
                    for index, value in enumerate(values)
                    if index % 2 == 0 and value % 2 != 0
                ),
            }
            for values in p121_inputs
        ],
    }

    p125_inputs = [
        "Hello world!",
        "Hello,world!",
        "abcdef",
        "",
        "a,b,c",
        "a b,c",
        "a,b c",
        "a  b",
        "a\tb",
        "Hello world, foo",
        "bcdfg",
        "aeiou",
        "Abcde",
        "hello",
    ]
    tests["P125"] = {
        "function": "split_words",
        "cases": [
            {"args": [text], "expected": _split_words_expected(text)}
            for text in p125_inputs
        ],
    }

    p131_values = [
        1,
        4,
        235,
        10,
        24680,
        999,
        123456789,
    ]
    for _ in range(25):
        p131_values.append(random.randint(1, 10 ** 9))
    tests["P131"] = {
        "function": "digits",
        "cases": [],
    }
    for value in p131_values:
        product = 1
        for character in str(value):
            digit = int(character)
            if digit % 2:
                product *= digit
        if all(int(character) % 2 == 0 for character in str(value)):
            product = 0
        tests["P131"]["cases"].append({"args": [value], "expected": product})

    p132_inputs = []
    for length in range(9):
        for mask in range(2 ** length):
            p132_inputs.append(
                "".join("[" if (mask >> index) & 1 else "]" for index in range(length))
            )
    alphabet_brackets = "[]"
    for _ in range(25):
        p132_inputs.append(
            "".join(
                random.choice(alphabet_brackets)
                for _ in range(random.randint(9, 20))
            )
        )
    tests["P132"] = {
        "function": "is_nested",
        "cases": [
            {"args": [text], "expected": _is_nested_expected(text)}
            for text in p132_inputs
        ],
    }

    tests["P160"] = {
        "function": "do_algebra",
        "cases": _do_algebra_cases(75),
    }

    return tests


TESTS = _build_tests()
