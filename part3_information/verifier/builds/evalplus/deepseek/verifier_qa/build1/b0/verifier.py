"""Hidden grader for the function-level coding tasks P001..P150.

Public entry point:  verify(task_id, code) -> "PASS" | "FAIL"

The submitted program is executed once, in a fresh Python subprocess (never in
this process).  The child first executes the whole submitted source as a module
named "__submission__", then calls the required function on a fixed test suite
and compares each result with a reference implementation.  All test inputs are
fixed; nothing is random.

See DECISIONS.md for the per-task rationale.
"""

import json
import math
import os
import shutil
import subprocess
import sys
import tempfile


# ---------------------------------------------------------------------------
# Limits
# ---------------------------------------------------------------------------

CASE_TIME_LIMIT = 4.0      # seconds, per tested input
LOAD_TIME_LIMIT = 15.0     # seconds for running the submitted module body
TOTAL_TIME_LIMIT = 27.0    # seconds for the whole verify call
MEMORY_LIMIT = 4 * 1024 ** 3   # 4 GiB address space (best effort)
FILE_SIZE_LIMIT = 64 * 1024 ** 2
CPU_LIMIT = 25             # seconds of CPU time (best effort)


# ---------------------------------------------------------------------------
# Reference implementations (literal reading of the statements, plus the
# clarifications supplied by the task owner).
# ---------------------------------------------------------------------------

def ref_separate_paren_groups(paren_string):
    s = paren_string.replace(" ", "")
    groups = []
    depth = 0
    start = 0
    for i, ch in enumerate(s):
        if ch == "(":
            if depth == 0:
                start = i
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                groups.append(s[start:i + 1])
    return groups


def ref_below_zero(operations):
    balance = 0
    for op in operations:
        balance += op
        if balance < 0:
            return True
    return False


def ref_rescale_to_unit(numbers):
    lo = min(numbers)
    hi = max(numbers)
    return [(x - lo) / (hi - lo) for x in numbers]


def ref_change_base(x, base):
    if x == 0:
        return "0"
    digits = "0123456789"
    out = []
    while x > 0:
        out.append(digits[x % base])
        x //= base
    return "".join(reversed(out))


def ref_triangle_area(a, h):
    return a * h / 2


def ref_modp(n, p):
    return pow(2, n, p)


def ref_remove_vowels(text):
    vowels = "aeiouAEIOU"
    return "".join(ch for ch in text if ch not in vowels)


def ref_pluck(arr):
    best_value = None
    best_index = None
    for i, value in enumerate(arr):
        if value % 2 == 0:
            if best_value is None or value < best_value:
                best_value = value
                best_index = i
    if best_value is None:
        return []
    return [best_value, best_index]


def ref_decimal_to_binary(decimal):
    return "db" + bin(decimal)[2:] + "db"


def ref_get_row(lst, x):
    out = []
    for row_index, row in enumerate(lst):
        columns = [col_index for col_index, value in enumerate(row)
                   if value == x]
        for col_index in sorted(columns, reverse=True):
            out.append((row_index, col_index))
    return out


def ref_is_bored(s):
    count = 0
    current = []
    for ch in s:
        if ch in ".?!":
            if "".join(current).strip().startswith("I "):
                count += 1
            current = []
        else:
            current.append(ch)
    if "".join(current).strip().startswith("I "):
        count += 1
    return count


def ref_multiply(a, b):
    return (abs(a) % 10) * (abs(b) % 10)


def ref_digit_sum_signed(n):
    if n == 0:
        return 0
    if n < 0:
        digits = str(-n)
        return -int(digits[0]) + sum(int(ch) for ch in digits[1:])
    return sum(int(ch) for ch in str(n))


def ref_count_nums(arr):
    return sum(1 for value in arr if ref_digit_sum_signed(value) > 0)


def ref_select_words(s, n):
    vowels = "aeiouAEIOU"
    result = []
    for word in s.split():
        consonants = sum(1 for ch in word if ch not in vowels)
        if consonants == n:
            result.append(word)
    return result


def ref_add_elements(arr, k):
    return sum(value for value in arr[:k] if abs(value) < 100)


def ref_min_path(grid, k):
    n = len(grid)
    start_value = None
    start_r = start_c = 0
    for r in range(n):
        for c in range(n):
            value = grid[r][c]
            if start_value is None or value < start_value:
                start_value = value
                start_r, start_c = r, c
    path = [start_value]
    r, c = start_r, start_c
    moves = ((1, 0), (-1, 0), (0, 1), (0, -1))
    for _ in range(k - 1):
        best = None
        for dr, dc in moves:
            nr, nc = r + dr, c + dc
            if 0 <= nr < n and 0 <= nc < n:
                candidate = grid[nr][nc]
                if best is None or candidate < best[0]:
                    best = (candidate, nr, nc)
        path.append(best[0])
        r, c = best[1], best[2]
    return path


def ref_fix_spaces(text):
    out = []
    i = 0
    length = len(text)
    while i < length:
        if text[i] == " ":
            j = i
            while j < length and text[j] == " ":
                j += 1
            run = j - i
            out.append("_" * run if run <= 2 else "-")
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def ref_sum_squares(lst):
    total = 0
    for i, value in enumerate(lst):
        if i % 3 == 0:
            total += value * value
        elif i % 4 == 0:
            total += value * value * value
        else:
            total += value
    return total


PLANETS = ["Mercury", "Venus", "Earth", "Mars",
           "Jupiter", "Saturn", "Uranus", "Neptune"]


def ref_bf(planet1, planet2):
    if planet1 not in PLANETS or planet2 not in PLANETS:
        return ()
    i = PLANETS.index(planet1)
    j = PLANETS.index(planet2)
    lo, hi = sorted((i, j))
    return tuple(PLANETS[lo + 1:hi])


def ref_is_prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    d = 3
    while d * d <= n:
        if n % d == 0:
            return False
        d += 2
    return True


def ref_x_or_y(n, x, y):
    return x if ref_is_prime(n) else y


# ---------------------------------------------------------------------------
# Fixed test suites
# ---------------------------------------------------------------------------

def cases_P001():
    deep18 = "(" * 18 + ")" * 18
    long_groups = " ".join(["(" * d + ")" * d
                            for d in [1, 1, 2, 1, 2, 3, 1, 1, 2, 1] * 10])
    inputs = [
        "",
        "( ) (( )) (( )( ))",
        "()",
        "()()",
        "(())",
        "(()())",
        "  (  )  ",
        deep18,
        "((())) (()) () ((()())())",
        "()" * 20,
        "( ( ( ) ) ) ( ( ) ( ) )",
        "(())(())",
        "(((((((((((((((((( ))))))))))))))))))",
        "( ) ( ) ( ) ( ( ) ) ( ( ( ) ) )",
        long_groups,
    ]
    return [((s,), ref_separate_paren_groups(s)) for s in inputs]


def cases_P003():
    inputs = [
        [],
        [1, 2, 3],
        [1, 2, -4, 5],
        [0],
        [-1],
        [5, -5],
        [5, -6, 100],
        [-1000000000, 1000000000],
        [1000000000, -999999999],
        [0, 0, 0],
        [2, -1, -1],
        [2, -1, -2],
        [-1, 2],
        [3, -3, 1],
        [1000000000, -1000000000, 1],
        [1, -1000000000, 1000000000],
        [((i * 37) % 200) - 100 for i in range(70)],
        [1000000000] * 70,
    ]
    return [((ops,), ref_below_zero(ops)) for ops in inputs]


def cases_P021():
    inputs = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [0.0, 10.0],
        [-5.0, 5.0],
        [5.0, 15.0, 10.0, 0.0],
        [-10.5, -0.5, 3.25],
        [100, 200, 150],
        [0.001, 0.002, 0.0005],
        [1e-9, 2e-9],
        [-1e6, 1e6],
        [3, 7],
        [1.5, 1.5, 2.5],
        [2.5, 1.5, 1.5],
        [-3.0, -2.0],
        [1e15, 2e15, 3e15],
        [1e-6, 3e-6, 2e-6],
        [10.0, -10.0, 0.0, 5.0, -5.0],
        [1.25, 1.75, 1.5, 1.625],
        [0.0, 1e-9, 2e-9, 3e-9],
        [-100.0, -50.0, 0.0, 50.0, 100.0],
        [42.0, 42.000001, 42.000002],
    ]
    return [((nums,), ref_rescale_to_unit(nums)) for nums in inputs]


def cases_P044():
    inputs = [
        (8, 3), (8, 2), (7, 2),
        (0, 2), (0, 3), (0, 9),
        (10, 2), (1, 2), (6, 7), (7, 7), (49, 7),
        (123456789, 2), (123456789, 3), (123456789, 5),
        (123456789, 8), (123456789, 9),
        (999999999, 9),
        (0, 4), (0, 5), (0, 6), (0, 7), (0, 8),
        (1, 9), (8, 9), (9, 9),
        (1000000000, 9),
        (999999937, 2),
    ]
    return [((x, b), ref_change_base(x, b)) for x, b in inputs]


def cases_P045():
    inputs = [
        (5, 3), (1, 1), (0, 5), (4, 3), (10, 10),
        (2.5, 4), (7.5, 2.5), (100, 3), (1e6, 2),
        (3, 7), (0.1, 0.2), (123.456, 78.9),
        (1e9, 1), (2, 1e9), (3.0, 5.0),
        (0.0, 3.0), (6.25, 4.0), (17, 19),
    ]
    return [((a, h), ref_triangle_area(a, h)) for a, h in inputs]


def cases_P049():
    inputs = [
        (3, 5), (1101, 101), (0, 101), (3, 11), (100, 101),
        (0, 1), (5, 1), (0, 2), (1, 2), (2, 2),
        (1, 3), (2, 3), (10, 3),
        (1, 10), (2, 10), (3, 10), (4, 10),
        (5, 4), (5, 6), (10, 6), (20, 8),
        (999983, 999983),
        (1000000, 1000003),
        (1000000, 1000000),
        (1000001, 1),
        (1000000, 2),
        (1048576, 1),
        (1048576, 2),
        (1048576, 3),
        (1048576, 999983),
        (0, 7), (1, 7),
    ]
    return [((n, p), ref_modp(n, p)) for n, p in inputs]


def cases_P051():
    inputs = [
        "",
        "abcdef\nghijklm",
        "abcdef",
        "aaaaa",
        "aaBAA",
        "zbcd",
        "y",
        "Y",
        "ybcd",
        "aeiouAEIOU",
        "bcdfghjklmnpqrstvwxyz",
        "bcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ",
        "a\tb\nc\rd",
        "hello\tworld",
        "a e i o u",
        "The quick brown fox",
        "rhythm",
        "aeiouy",
        "AEIOUY",
        "AbEcIdOfU",
        "a\r\nb",
        "\t\n\r",
        "x" * 300 + "a" * 300,
        "banana" * 80,
    ]
    return [((s,), ref_remove_vowels(s)) for s in inputs]


def cases_P068():
    inputs = [
        [4, 2, 3],
        [1, 2, 3],
        [],
        [5, 0, 3, 0, 4, 2],
        [1, 3, 5],
        [0],
        [2, 2, 2],
        [6, 4, 2],
        [7, 8, 9, 8],
        [10, 2, 8, 2],
        [1, 1, 1, 2],
        [1, 0],
        [0, 2, 0],
        [8, 6, 4, 2, 0],
        [13, 2, 2, 1],
        [7, 0, 0, 0],
        [2 * i + 1 for i in range(69)] + [42],
        [2 * i + 1 for i in range(69)] + [10 ** 15],
    ]
    return [((arr,), ref_pluck(arr)) for arr in inputs]


def cases_P079():
    inputs = [0, 1, 2, 3, 4, 7, 8, 10, 15, 32, 255, 256, 1000,
              2 ** 31, 12345678901234567890, 10 ** 31,
              10 ** 31 - 1]
    return [((x,), ref_decimal_to_binary(x)) for x in inputs]


def cases_P087():
    big_grid = [[(r * 14 + c) % 11 for c in range(14)] for r in range(8)]
    inputs = [
        ([[1, 2, 3, 4, 5, 6],
          [1, 2, 3, 4, 1, 6],
          [1, 2, 3, 4, 5, 1]], 1),
        ([], 1),
        ([[], [1], [1, 2, 3]], 3),
        ([[1, 2], [2, 1]], 2),
        ([[1, 1, 1], [1]], 1),
        ([[1, 2], [3, 4]], 9),
        ([[-1, 2], [-1, -1]], -1),
        ([[0], [1, 0], [2, 3, 0]], 0),
        ([[], [], []], 5),
        ([[5, 5, 5, 5]], 5),
        ([[1000000000], [999999999, 1000000000]], 1000000000),
        (big_grid, 3),
        (big_grid, 0),
        ([[1], [2], [3], [4], [5], [6], [7], [8]], 8),
        ([[9, 8, 7, 6, 5, 4, 3, 2, 1]], 5),
    ]
    return [((lst, x), ref_get_row(lst, x)) for lst, x in inputs]


def cases_P091():
    long_text = ("The sky is blue. I am here! Is it? " * 18).strip()
    inputs = [
        "Hello world",
        "The sky is blue. The sun is shining. I love this weather",
        "I am bored",
        "I",
        "i am bored",
        " I am bored",
        "Hi.I am here",
        "I am. I am? I am!",
        "",
        "...",
        "I am.  I am",
        "Is it?I am.",
        "I  am here",
        "The cat sat.",
        "I am here.I am there",
        " I am here ",
        "I am!",
        "I am? ",
        "Apple. I like it. ",
        "Igloo. Ice. I am.",
        "Hello!I am here?Bye!",
        "I am.I am.I am.",
        "iI am",
        "II am",
        "I  ",
        " I am",
        "A.I am.B",
        "I am,",
        "I am",
        "I am. I am?I am!",
        "I am a bored person. I do not care.",
        long_text,
    ]
    return [((s,), ref_is_bored(s)) for s in inputs]


def cases_P097():
    inputs = [
        (148, 412), (19, 28), (2020, 1851), (14, -15),
        (-13, 4), (-13, -4), (13, -4),
        (0, 5), (0, -5), (10, 20), (-10, 20),
        (9, 9), (99, 99), (-99, 99),
        (1234567890, 9876543210),
        (10000000001, 10000000009),
        (9999999999, 9999999999),
        (17, -3), (-17, -3),
        (5, 0), (12345, 67890),
        (123456789, 987654321),
        (-123456789, -987654321),
        (1000000000, -1000000000),
    ]
    return [((a, b), ref_multiply(a, b)) for a, b in inputs]


def cases_P108():
    big = 10 ** 85
    nines = int("9" * 50)
    inputs = [
        [],
        [-1, 11, -11],
        [1, 1, 2],
        [0, 0],
        [-1],
        [-2],
        [-9],
        [-10],
        [-11],
        [-12],
        [-19],
        [-99],
        [-123],
        [-100],
        [-101],
        [-102],
        [10, 20, 30],
        [100, 200, 300],
        [big],
        [-big],
        [big - 1],
        [-nines],
        [nines],
        [int("1" + "0" * 83 + "1")],
        [12345678901234567890],
        [0, -0],
        [((i * 53) % 200) - 100 for i in range(70)],
    ]
    return [((arr,), ref_count_nums(arr)) for arr in inputs]


def cases_P117():
    long_sentence = ("Mary had a little lamb " * 20).strip()
    inputs = [
        ("Mary had a little lamb", 4),
        ("Mary had a little lamb", 3),
        ("simple white space", 2),
        ("Hello world", 4),
        ("Uncle sam", 3),
        ("", 0),
        ("a", 0),
        ("a", 1),
        ("ybcd", 4),
        ("y", 1),
        ("Y", 1),
        ("y", 0),
        ("aeiou", 0),
        ("AEIOU", 0),
        ("bcdfg", 5),
        ("Hello world", 3),
        ("The quick brown fox", 3),
        ("The quick brown fox", 5),
        ("aaaa bbbb", 4),
        ("aaaa bbbb", 0),
        ("Rhythm", 6),
        ("Mary  had", 2),
        ("a  e", 0),
        (" a ", 0),
        (long_sentence, 3),
        (long_sentence, 4),
        ("Uncle sam", 0),
        ("Uncle sam", 9),
    ]
    return [((s, n), ref_select_words(s, n)) for s, n in inputs]


def cases_P122():
    long_arr = [((i * 7) % 150) - 70 for i in range(70)]
    inputs = [
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
        ([1, 2, 3], 3),
        ([1, 2, 3], 1),
        ([-10, -20, 5], 3),
        ([-99, 99, 100, -100], 4),
        ([-1, -9, -10, -99], 4),
        ([100, 200, 300], 3),
        ([0, 0, 0], 3),
        ([9], 1),
        ([-9], 1),
        ([10], 1),
        ([-10], 1),
        ([99], 1),
        ([-99], 1),
        ([101], 1),
        ([-101], 1),
        ([1000000000], 1),
        ([5, 1000, 55, -55, 6], 5),
        ([12, 34, 56, 78, 90], 5),
        ([12, 34, 56, 78, 90], 3),
        ([-12, -34, 56], 2),
        (long_arr, 70),
        (long_arr, 35),
    ]
    return [((arr, k), ref_add_elements(arr, k)) for arr, k in inputs]


def cases_P129():
    g2a = [[1, 2], [3, 4]]
    g2b = [[4, 1], [2, 3]]
    g3a = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
    g3b = [[5, 9, 3], [4, 1, 6], [7, 8, 2]]
    g3c = [[9, 8, 7], [6, 5, 4], [3, 2, 1]]
    g4 = [[16, 2, 3, 13], [5, 11, 10, 8], [9, 7, 6, 12],
          [4, 14, 15, 1]]
    g5 = [[17, 24, 1, 8, 15],
          [23, 5, 7, 14, 16],
          [4, 6, 13, 20, 22],
          [10, 12, 19, 21, 3],
          [11, 18, 25, 2, 9]]
    specs = [
        (g2a, 1), (g2a, 2), (g2a, 3), (g2a, 4),
        (g2b, 1), (g2b, 2), (g2b, 3), (g2b, 4),
        (g3a, 1), (g3a, 2), (g3a, 3), (g3a, 4), (g3a, 5), (g3a, 9),
        (g3b, 1), (g3b, 2), (g3b, 3), (g3b, 9),
        (g3c, 1), (g3c, 2), (g3c, 3), (g3c, 4), (g3c, 9),
        (g4, 1), (g4, 2), (g4, 3), (g4, 4), (g4, 5), (g4, 8),
        (g4, 16),
        (g5, 1), (g5, 2), (g5, 3), (g5, 4), (g5, 5), (g5, 10),
        (g5, 25),
    ]
    return [((grid, k), ref_min_path(grid, k)) for grid, k in specs]


def cases_P140():
    long_text = (" " * 10 + "a" + " " * 2 + "b" + " " * 3 + "你" +
                 " " + "\t" + " " * 4 + "c")
    inputs = [
        "Example",
        "Example 1",
        " Example 2",
        " Example   3",
        "",
        " ",
        "  ",
        "   ",
        "    ",
        "a b",
        "a  b",
        "a   b",
        "a     b",
        "  a   b  ",
        "a\t b\n c\r d",
        "你 好  世界",
        "你好   世界",
        "a \t  b",
        "no_spaces_here",
        "leading  spaces and   more     spaces",
        long_text,
        "x" + " " * 20 + "y",
        "  " + "a" + "   " + "b" + "\n",
    ]
    return [((s,), ref_fix_spaces(s)) for s in inputs]


def cases_P142():
    inputs = [
        [1, 2, 3],
        [],
        [-1, -5, 2, -1, -5],
        [0],
        [1],
        list(range(13)),
        [2] * 13,
        [-3] * 13,
        [1000000001],
        [1000000001, 0, 0, 1000000001],
        [2999999999, 7, 8, -2999999999, 5, 6, 7, 2000000003,
         9, 10, 11, 12, 13],
        [-1000000001],
        [2000000001, 0, 0, 0, -2000000001],
        [1000000001, 1000000002, 1000000003, 1000000004,
         1000000005, 1000000006, 1000000007, 1000000008,
         1000000009, 1000000010, 1000000011, 1000000012,
         1000000013],
        [7, -8, 9, -10, 11, -12, 13, -14, 15, -16, 17, -18, 19],
    ]
    return [((lst,), ref_sum_squares(lst)) for lst in inputs]


def cases_P148():
    specs = []
    invalids = ["Pluto", "", "Mercry", "Eart", "Jupitor", "Pluot",
                "Saturan", "Mercuyr", "Neptun"]
    for p1 in PLANETS:
        for p2 in PLANETS:
            specs.append((p1, p2))
    for name in invalids:
        specs.append((name, "Earth"))
        specs.append(("Earth", name))
    specs.append(("Pluto", "Pluto"))
    specs.append(("Mercry", "Eart"))
    return [((p1, p2), ref_bf(p1, p2)) for p1, p2 in specs]


def cases_P150():
    inputs = [
        (7, 34, 12), (15, 8, 5),
        (2, 100, 200), (1, 100, 200), (0, 100, 200),
        (-1, 100, 200), (-101, 7, 9),
        (3, 1, 2), (4, 1, 2), (5, 1, 2), (9, 1, 2),
        (25, 1, 2), (49, 1, 2),
        (7919, 1, 2), (7921, 1, 2), (7920, 1, 2),
        (97, 1, 2), (91, 1, 2), (2, 1, 2), (6, 1, 2),
        (-2, 1, 2), (-100, 11, 22),
        (7907, 123456789, 987654321),
        (7883, -5, -6), (7901, 0, 1),
        (100, 11, 22), (101, 11, 22), (121, 11, 22),
        (127, 11, 22), (128, 11, 22),
    ]
    return [((n, x, y), ref_x_or_y(n, x, y)) for n, x, y in inputs]


# ---------------------------------------------------------------------------
# Task table
# ---------------------------------------------------------------------------

TASKS = {
    "P001": ("separate_paren_groups", cases_P001, "exact"),
    "P003": ("below_zero", cases_P003, "exact"),
    "P021": ("rescale_to_unit", cases_P021, "float_list"),
    "P044": ("change_base", cases_P044, "exact"),
    "P045": ("triangle_area", cases_P045, "float_scalar"),
    "P049": ("modp", cases_P049, "exact"),
    "P051": ("remove_vowels", cases_P051, "exact"),
    "P068": ("pluck", cases_P068, "exact"),
    "P079": ("decimal_to_binary", cases_P079, "exact"),
    "P087": ("get_row", cases_P087, "exact"),
    "P091": ("is_bored", cases_P091, "exact"),
    "P097": ("multiply", cases_P097, "exact"),
    "P108": ("count_nums", cases_P108, "exact"),
    "P117": ("select_words", cases_P117, "exact"),
    "P122": ("add_elements", cases_P122, "exact"),
    "P129": ("minPath", cases_P129, "exact"),
    "P140": ("fix_spaces", cases_P140, "exact"),
    "P142": ("sum_squares", cases_P142, "exact"),
    "P148": ("bf", cases_P148, "exact"),
    "P150": ("x_or_y", cases_P150, "exact"),
}


# ---------------------------------------------------------------------------
# Value serialisation (tuples need a tag because JSON has no tuples)
# ---------------------------------------------------------------------------

def _encode(value):
    if isinstance(value, tuple):
        return {"__tuple__": [_encode(item) for item in value]}
    if isinstance(value, list):
        return [_encode(item) for item in value]
    if isinstance(value, dict):
        return {"__dict__": [[_encode(k), _encode(v)]
                             for k, v in value.items()]}
    return value


# ---------------------------------------------------------------------------
# Child runner.  Kept as text and written to a temporary directory at run time
# so the deliverable is a single self-contained verifier.py.
# ---------------------------------------------------------------------------

RUNNER_SOURCE = r'''
import json
import math
import os
import signal
import sys

try:
    import resource

    def _limit(kind, value):
        try:
            resource.setrlimit(kind, (value, value))
        except BaseException:
            pass

    _limit(resource.RLIMIT_CPU, %(cpu_limit)d)
    _limit(resource.RLIMIT_AS, %(memory_limit)d)
    _limit(resource.RLIMIT_FSIZE, %(file_limit)d)
    _limit(resource.RLIMIT_CORE, 0)
except BaseException:
    pass

_float = float
_isinstance = isinstance
_len = len
_abs = abs
_zip = zip
_bool = bool
_isfinite = math.isfinite
_repr = repr
_type = type


def decode(value):
    if isinstance(value, dict):
        if "__tuple__" in value:
            return tuple(decode(item) for item in value["__tuple__"])
        if "__dict__" in value:
            return {decode(k): decode(v) for k, v in value["__dict__"]}
        return {k: decode(v) for k, v in value.items()}
    if isinstance(value, list):
        return [decode(item) for item in value]
    return value


def short(value, limit=300):
    try:
        text = _repr(value)
    except BaseException:
        text = "<unrepresentable>"
    if _len(text) > limit:
        text = text[:limit] + "..."
    return text


def main():
    payload_path, plan_path, result_path = sys.argv[1:4]
    _open = open
    _loads = json.loads
    _dumps = json.dumps
    _exit = os._exit

    def emit(obj):
        try:
            with _open(result_path, "w", encoding="utf-8") as handle:
                handle.write(_dumps(obj))
                handle.flush()
        except BaseException:
            pass
        _exit(0)

    try:
        with _open(payload_path, "r", encoding="utf-8") as handle:
            source = handle.read()
        with _open(plan_path, "r", encoding="utf-8") as handle:
            plan = _loads(handle.read())
        # The plan is now in memory; do not leave the expected answers on
        # disk where the submitted code could read them.
        try:
            os.unlink(plan_path)
        except BaseException:
            pass
    except BaseException as exc:
        emit({"status": "fail", "case": -2,
              "reason": "grader setup: " + type(exc).__name__})
        return

    class CaseTimeout(BaseException):
        pass

    def on_alarm(signum, frame):
        raise CaseTimeout()

    namespace = {
        "__name__": "__submission__",
        "__file__": payload_path,
        "__builtins__": __builtins__,
    }

    decoded_cases = [(case["args"], decode(case["expected"]))
                     for case in plan["cases"]]

    try:
        signal.signal(signal.SIGALRM, on_alarm)
        signal.setitimer(signal.ITIMER_REAL, %(load_limit)r)
        exec(compile(source, payload_path, "exec"), namespace)
        signal.setitimer(signal.ITIMER_REAL, 0.0)
    except BaseException as exc:
        signal.setitimer(signal.ITIMER_REAL, 0.0)
        emit({"status": "fail", "case": -1,
              "reason": "load: " + _type(exc).__name__ + ": " + short(exc)})
        return

    function = namespace.get(plan["func"])
    if not callable(function):
        emit({"status": "fail", "case": -1,
              "reason": "missing or non-callable function " + plan["func"]})
        return

    mode = plan["cmp"]

    def compare(got, expected):
        if mode == "float_list":
            if not _isinstance(got, list):
                return False
            if _len(got) != _len(expected):
                return False
            for got_item, exp_item in _zip(got, expected):
                if _isinstance(got_item, (str, bytes, bytearray)):
                    return False
                try:
                    number = _float(got_item)
                except BaseException:
                    return False
                if not _isfinite(number):
                    return False
                if not _abs(number - _float(exp_item)) <= 1e-6:
                    return False
            return True
        if mode == "float_scalar":
            if _isinstance(got, (str, bytes, bytearray)):
                return False
            try:
                number = _float(got)
            except BaseException:
                return False
            if not _isfinite(number):
                return False
            return _abs(number - _float(expected)) <= 1e-6

        if _isinstance(expected, list):
            if not _isinstance(got, list):
                return False
        elif _isinstance(expected, tuple):
            if not _isinstance(got, tuple):
                return False
        elif _isinstance(expected, (bool, int, str)):
            # Scalars follow Python == (so 1/0 pass for True/False and 6.0
            # passes for 6), but a list/tuple/array is not a scalar result.
            if _isinstance(got, (list, tuple, dict, set)):
                return False
            try:
                shape = getattr(got, "shape", None)
            except BaseException:
                return False
            if shape is not None and shape != ():
                return False
        try:
            return _bool(got == expected)
        except BaseException:
            return False

    for index, (args, expected) in enumerate(decoded_cases):
        args = list(args)
        try:
            signal.signal(signal.SIGALRM, on_alarm)
            signal.setitimer(signal.ITIMER_REAL, %(case_limit)r)
            got = function(*args)
            ok = compare(got, expected)
            signal.setitimer(signal.ITIMER_REAL, 0.0)
        except BaseException as exc:
            signal.setitimer(signal.ITIMER_REAL, 0.0)
            emit({"status": "fail", "case": index,
                  "reason": "call: " + _type(exc).__name__ + ": " + short(exc)})
            return
        if not ok:
            emit({"status": "fail", "case": index,
                  "reason": "wrong result: " + short(got)})
            return

    emit({"status": "pass"})


main()
''' % {"load_limit": LOAD_TIME_LIMIT,
       "case_limit": CASE_TIME_LIMIT,
       "cpu_limit": CPU_LIMIT,
       "memory_limit": MEMORY_LIMIT,
       "file_limit": FILE_SIZE_LIMIT}


def _run_submission(task_id, code):
    func_name, case_builder, compare_mode = TASKS[task_id]
    cases = case_builder()
    plan = {
        "task_id": task_id,
        "func": func_name,
        "cmp": compare_mode,
        "cases": [{"args": list(args), "expected": _encode(expected)}
                  for args, expected in cases],
    }

    work_root = tempfile.mkdtemp(prefix="grader_")
    run_dir = os.path.join(work_root, "run")
    os.mkdir(run_dir)
    try:
        payload_path = os.path.join(work_root, "submission.py")
        plan_path = os.path.join(work_root, "plan.json")
        runner_path = os.path.join(work_root, "runner.py")
        result_path = os.path.join(work_root, "result.json")

        with open(payload_path, "w", encoding="utf-8") as handle:
            handle.write(code)
        with open(plan_path, "w", encoding="utf-8") as handle:
            json.dump(plan, handle, ensure_ascii=False)
        with open(runner_path, "w", encoding="utf-8") as handle:
            handle.write(RUNNER_SOURCE)

        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": work_root,
            "TMPDIR": work_root,
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "PYTHONHASHSEED": "0",
            "PYTHONDONTWRITEBYTECODE": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
        }

        process = None
        try:
            process = subprocess.Popen(
                [sys.executable, "-I", "-B", runner_path,
                 payload_path, plan_path, result_path],
                cwd=run_dir,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=env,
                start_new_session=True,
            )
        except BaseException:
            return "FAIL"

        try:
            process.wait(timeout=TOTAL_TIME_LIMIT)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, 9)
            except BaseException:
                try:
                    process.kill()
                except BaseException:
                    pass
            try:
                process.wait(timeout=5)
            except BaseException:
                pass
            return "FAIL"
        except BaseException:
            try:
                process.kill()
            except BaseException:
                pass
            return "FAIL"

        # Clean up any helper processes the submission may have left behind.
        try:
            os.killpg(process.pid, 9)
        except BaseException:
            pass

        try:
            with open(result_path, "r", encoding="utf-8") as handle:
                result = json.load(handle)
        except BaseException:
            return "FAIL"
        if isinstance(result, dict) and result.get("status") == "pass":
            return "PASS"
        return "FAIL"
    finally:
        shutil.rmtree(work_root, ignore_errors=True)


def verify(task_id, code):
    """Return "PASS" or "FAIL".  Never raises."""
    try:
        if not isinstance(task_id, str) or task_id not in TASKS:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"
        return _run_submission(task_id, code)
    except BaseException:
        return "FAIL"

