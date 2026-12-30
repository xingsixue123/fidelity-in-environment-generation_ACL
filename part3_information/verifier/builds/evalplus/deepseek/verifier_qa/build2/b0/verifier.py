#!/usr/bin/env python3
"""Hidden grader for the function-level tasks in spec_0.

Public entry point:

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

The submitted source is executed exactly as written (no imports are prepended)
in a fresh ``sys.executable`` subprocess.  Only the returned value is compared
with the expected value; argument mutation is therefore harmless.

Data crossing the process boundary is serialised as small tagged JSON values,
never as pickle, so an untrusted return value cannot execute code in the
grader process.
"""

from __future__ import annotations

import json
import numbers
import os
import signal
import subprocess
import sys
import tempfile

# ---------------------------------------------------------------------------
# task table
# ---------------------------------------------------------------------------

TASKS = {
    "P001": "separate_paren_groups",
    "P003": "below_zero",
    "P021": "rescale_to_unit",
    "P044": "change_base",
    "P045": "triangle_area",
    "P049": "modp",
    "P051": "remove_vowels",
    "P068": "pluck",
    "P079": "decimal_to_binary",
    "P087": "get_row",
    "P091": "is_bored",
    "P097": "multiply",
    "P108": "count_nums",
    "P117": "select_words",
    "P122": "add_elements",
    "P129": "minPath",
    "P140": "fix_spaces",
    "P142": "sum_squares",
    "P148": "bf",
    "P150": "x_or_y",
}

# float-output tasks use an absolute tolerance of 1e-6 per value
TOLERANT_TASKS = frozenset(("P021", "P045"))
TOLERANCE = 1e-6


# ---------------------------------------------------------------------------
# trusted reference implementations
# ---------------------------------------------------------------------------

def _p001(paren_string):
    s = paren_string.replace(" ", "")
    groups = []
    depth = 0
    start = 0
    for i, ch in enumerate(s):
        if ch == "(":
            if depth == 0:
                start = i
            depth += 1
        else:  # ')', inputs are guaranteed balanced
            depth -= 1
            if depth == 0:
                groups.append(s[start:i + 1])
    return groups


def _p003(operations):
    balance = 0
    for op in operations:
        balance += op
        if balance < 0:
            return True
    return False


def _p021(numbers):
    lo = min(numbers)
    hi = max(numbers)
    return [(x - lo) / (hi - lo) for x in numbers]


def _p044(x, base):
    if x == 0:
        return "0"
    digits = "0123456789"
    out = ""
    while x > 0:
        out = digits[x % base] + out
        x //= base
    return out


def _p045(a, h):
    return a * h / 2.0


def _p049(n, p):
    return pow(2, n, p)


def _p051(text):
    return "".join(ch for ch in text if ch not in "aeiouAEIOU")


def _p068(arr):
    best = None
    for i, value in enumerate(arr):
        if value % 2 == 0:
            if best is None or value < best[0]:
                best = (value, i)
    return [] if best is None else [best[0], best[1]]


def _p079(decimal):
    return "db" + bin(decimal)[2:] + "db"


def _p087(lst, x):
    result = []
    for row_index, row in enumerate(lst):
        for col_index in range(len(row) - 1, -1, -1):
            if row[col_index] == x:
                result.append((row_index, col_index))
    return result


def _p091(s):
    parts = []
    current = []
    for ch in s:
        if ch in ".?!":
            parts.append("".join(current))
            current = []
        else:
            current.append(ch)
    parts.append("".join(current))
    return sum(1 for part in parts if part.strip().startswith("I "))


def _p097(a, b):
    return (abs(a) % 10) * (abs(b) % 10)


def _p108_digit_sum(x):
    text = str(x)
    if text.startswith("-"):
        # signed digits: the first digit is negative
        return -int(text[1]) + sum(int(ch) for ch in text[2:])
    return sum(int(ch) for ch in text)


def _p108(arr):
    return sum(1 for value in arr if _p108_digit_sum(value) > 0)


def _p117(s, n):
    vowels = set("aeiouAEIOU")
    out = []
    for word in s.split():
        consonants = sum(1 for ch in word if ch not in vowels)
        if consonants == n:
            out.append(word)
    return out


def _p122(arr, k):
    return sum(value for value in arr[:k] if abs(value) <= 99)


def _p129(grid, k):
    """Exact lexicographically-minimal length-k walk (DP over suffix length).

    With revisits allowed, this is equivalent to the usual greedy solution:
    start at 1, move to its smallest neighbour, return to 1, and alternate.
    The DP is used here because it is obviously correct for every grid.
    """
    n = len(grid)
    from functools import lru_cache

    @lru_cache(maxsize=None)
    def best(r, c, length):
        if length == 1:
            return (grid[r][c],)
        tail = None
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < n and 0 <= nc < n:
                candidate = best(nr, nc, length - 1)
                if tail is None or candidate < tail:
                    tail = candidate
        return (grid[r][c],) + tail

    answer = None
    for r in range(n):
        for c in range(n):
            candidate = best(r, c, k)
            if answer is None or candidate < answer:
                answer = candidate
    return list(answer)


def _p140(text):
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


def _p142(lst):
    total = 0
    for i, value in enumerate(lst):
        if i % 3 == 0:
            total += value * value
        elif i % 4 == 0:
            total += value * value * value
        else:
            total += value
    return total


_PLANETS = (
    "Mercury",
    "Venus",
    "Earth",
    "Mars",
    "Jupiter",
    "Saturn",
    "Uranus",
    "Neptune",
)


def _p148(planet1, planet2):
    if planet1 not in _PLANETS or planet2 not in _PLANETS:
        return ()
    i = _PLANETS.index(planet1)
    j = _PLANETS.index(planet2)
    lo, hi = sorted((i, j))
    return tuple(_PLANETS[lo + 1:hi])


def _is_prime(n):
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


def _p150(n, x, y):
    return x if _is_prime(n) else y


# ---------------------------------------------------------------------------
# fixed test cases
# ---------------------------------------------------------------------------

def _cases_p001():
    values = [
        "( ) (( )) (( )( ))",
        "()",
        "(())",
        "(()())",
        "",
        "()()()",
        "((()))",
        "(())()((()))",
        "( () ) ( () () )",
        "(" * 18 + ")" * 18,
        "() " * 50,
        "((())(()))(()())(())()",
        " ( ) (( )) ",
        "(()((())))",
        "(((())))",
        " () (()) ()() ((())) ",
        "(()())(()())",
        "( ) " * 40,
        "(())" + "()" * 20 + "((()))",
        "((" + "()" * 10 + "))",
        "() " * 200,
    ]
    return [((value,), _p001(value)) for value in values]


def _cases_p003():
    values = [
        [],
        [1, 2, 3],
        [1, 2, -4, 5],
        [-1],
        [0],
        [1, -1],
        [1, -1, -1],
        [5, -2, -2, -2],
        [10 ** 9, -(10 ** 9)],
        [10 ** 9, -(10 ** 9), -1],
        [2] * 35 + [-71],
        [2] * 70,
        [1] * 69 + [-69],
        [1] * 69 + [-70],
        [0, 0, 0],
        [-1000000000],
        [1000000000, -999999999],
        [1000000000, -1000000001],
        [3, -5],
        [3, -3, 5, -6],
    ]
    return [((value,), _p003(value)) for value in values]


def _cases_p021():
    values = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [1.0, 2.0],
        [-5.0, 0.0, 5.0],
        [5.0, 4.0, 3.0, 2.0, 1.0],
        [1.5, 2.5, 3.5],
        [0.0, 1000000.0],
        [2.0, 1.0, 2.0, 1.0],
        [-1e6, 1e6],
        [3.0, 3.0, 1.0],
        [0.0, 0.5],
        [-10.0, -5.0, 0.0, 5.0, 10.0],
        [100.0, 200.0, 300.0, 400.0],
        [1e-9, 2e-9, 5e-9],
        [float(i) for i in range(70)],
        [float(i % 7) for i in range(40)],
        [-3.25, -3.0, -2.75, -2.5],
        [7.5, 7.5, 7.5, 1.25],
    ]
    return [((value,), _p021(value)) for value in values]


def _cases_p044():
    cases = [
        ((8, 3), _p044(8, 3)),
        ((8, 2), _p044(8, 2)),
        ((7, 2), _p044(7, 2)),
    ]
    seen = set()
    for base in range(2, 10):
        for x in (0, 1, base - 1, base, base ** 2, base ** 3 + 1, 10 ** 9 + 7):
            if (x, base) in seen:
                continue
            seen.add((x, base))
            cases.append(((x, base), _p044(x, base)))
    for x in (63, 64, 100, 255, 256, 9999, 123456789, 10 ** 9):
        for base in (2, 5, 9):
            if (x, base) not in seen:
                seen.add((x, base))
                cases.append(((x, base), _p044(x, base)))
    return cases


def _cases_p045():
    values = [
        (5, 3),
        (10, 10),
        (0, 5),
        (1, 1),
        (2.5, 4),
        (3, 7),
        (7, 3),
        (100, 100),
        (1e6, 2),
        (0.5, 0.5),
        (12, 0.5),
        (2, 3),
        (6, 4),
        (1.25, 8.0),
        (12345, 6789),
        (0.1, 0.2),
        (1000000.0, 1000000.0),
    ]
    return [(pair, _p045(*pair)) for pair in values]


def _cases_p049():
    values = [
        (3, 5),
        (1101, 101),
        (0, 101),
        (3, 11),
        (100, 101),
        (0, 2),
        (1, 2),
        (0, 1),
        (5, 1),
        (100, 1),
        (10, 2),
        (10, 3),
        (10, 4),
        (0, 999983),
        (1, 999983),
        (2, 999983),
        (1000000, 1),
        (1000000, 2),
        (1000000, 999983),
        (1048576, 1048576),
        (1048576, 1000003),
        (1050000, 999999),
        (999999, 1000000),
        (7, 10),
        (13, 8),
        (2, 1),
        (2, 2),
        (2, 3),
        (2, 4),
        (1050000, 1),
        (0, 1048576),
    ]
    return [(pair, _p049(*pair)) for pair in values]


def _cases_p051():
    values = [
        "",
        "abcdef\nghijklm",
        "abcdef",
        "aaaaa",
        "aaBAA",
        "zbcd",
        "ybcd",
        "yY",
        "aeiouAEIOU",
        "a\tb\r\nc",
        " a b ",
        "caf\u00e9",
        "na\u00efve",
        "\u0410\u0411\u0412",
        "Hello, World!",
        "x" * 650,
        "aeiou" * 100,
        "The quick brown fox jumps over the lazy dog",
        "\t\n\r",
        "Yy Aa",
        "bcdfghjklmnpqrstvwxyz",
        "BCDFGHJKLMNPQRSTVWXYZ",
        "a1e2i3o4u5",
        "Why so serious?",
    ]
    return [((value,), _p051(value)) for value in values]


def _cases_p068():
    values = [
        [4, 2, 3],
        [1, 2, 3],
        [],
        [5, 0, 3, 0, 4, 2],
        [1, 3, 5],
        [2, 4, 6],
        [4, 2, 2],
        [0],
        [7, 8, 9, 8],
        [10, 2, 2, 10],
        [6, 6, 6],
        [1000000000, 999999999],
        [3, 4, 5, 2],
        [2, 3, 4],
        [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
        [1, 1, 1, 2],
        list(range(70)),
        [69] + list(range(68, -1, -1)),
        [10 ** 9 + 1, 10 ** 9, 10 ** 9 - 2],
        [2, 0, 2, 0],
    ]
    return [((value,), _p068(value)) for value in values]


def _cases_p079():
    values = [
        15,
        32,
        0,
        1,
        2,
        7,
        1024,
        2047,
        2048,
        10 ** 31,
        10 ** 31 + 12345,
        2 ** 100,
        123456789,
        999999999999,
        10 ** 18,
    ]
    return [((value,), _p079(value)) for value in values]


def _cases_p087():
    grid8 = [[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14] for _ in range(8)]
    values = [
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([], 1),
        ([[], [1], [1, 2, 3]], 3),
        ([[1, 2], [3, 4]], 5),
        ([[1, 1, 1]], 1),
        ([[1], [1], [1]], 1),
        ([[1, 2, 1], [1], [2, 1]], 1),
        ([[1, 2, 3], [4, 5, 6]], 4),
        ([[0, 0], [0]], 0),
        ([[5]], 5),
        ([[5]], 4),
        ([[7, 7, 7, 7]], 7),
        ([[1, 2], [3, 4], [5, 6], [7, 8]], 8),
        (grid8, 7),
        ([[-1, 2], [-1]], -1),
        ([[1, 2], [1, 2], [1, 2]], 2),
        ([[2, 1, 2], [2, 2], [1, 2, 2]], 2),
        ([[], [], [9], []], 9),
    ]
    return [(pair, _p087(*pair)) for pair in values]


def _cases_p091():
    values = [
        "Hello world",
        "The sky is blue. The sun is shining. I love this weather",
        "",
        "I am here",
        "I",
        "I ",
        " I ",
        "i am here",
        " I am here",
        "Hi.I am here",
        "Hi. I am here",
        "I am. I am. I am!",
        "I am?You are!I like it.",
        "I am.I am",
        "I am.I",
        "i am. I am",
        "I love this weather",
        "He said. I am.",
        "I am",
        "I am!",
        "No. Yes? I think so.",
        "I am.I am.I am.I am.I am.",
        " I am.  I am  . I am",
        "I am not. I am.",
        "I  am here",
        "  I am here  ",
        ".I am.",
        "!I am?",
        "abc.def",
        "I am not bored.I am",
        "I am here. " * 50 + "I",
        "Hi.I am. " * 70,
    ]
    return [((value,), _p091(value)) for value in values]


def _cases_p097():
    values = [
        (148, 412),
        (19, 28),
        (2020, 1851),
        (14, -15),
        (-13, 4),
        (-13, -4),
        (13, -4),
        (-5, -5),
        (-10, 7),
        (-1, -9),
        (-99, -99),
        (-100, 3),
        (0, 0),
        (0, 7),
        (7, 0),
        (1234567890, 9876543210),
        (-1000000003, 4),
        (1000000007, 1000000009),
        (9, 9),
        (-9, 9),
        (10, 10),
        (-10, -10),
        (123, 456),
        (-123, -456),
        (1, -1),
        (-1, 1),
        (10000000007, -10000000009),
        (-105, -215),
        (25, -36),
        (-7, -8),
    ]
    return [(pair, _p097(*pair)) for pair in values]


def _cases_p108():
    big = 10 ** 85
    values = [
        [],
        [-1, 11, -11],
        [1, 1, 2],
        [0],
        [-123],
        [-1],
        [-9],
        [-19],
        [-99],
        [-100],
        [10],
        [100],
        [101],
        [-101],
        [-102],
        [-109],
        [1000000000],
        [-1000000000],
        [big],
        [-big],
        [big - 1],
        [-(big - 1)],
        [big + 7],
        [-(big + 7)],
        [123, -123, 0, -1, 10, -10, -11, -12, 12, -99, -98, 99, 98],
        [1, -1, 11, -11, 111, -111, 123, -123],
        [big, -big, big + 123, -(big + 123)],
        [0, 0, 0],
        [-11, -12, -21, -20, -29, -90, -91],
        [90000000000000000000000000000000000000000000000000],
        list(range(-35, 35)),
        [big + i for i in range(70)],
    ]
    return [((value,), _p108(value)) for value in values]


def _cases_p117():
    values = [
        ("Mary had a little lamb", 4),
        ("Mary had a little lamb", 3),
        ("simple white space", 2),
        ("Hello world", 4),
        ("Uncle sam", 3),
        ("", 0),
        ("", 1),
        ("a", 0),
        ("a", 1),
        ("I", 0),
        ("bcdf", 4),
        ("ybcd", 4),
        ("ybcd", 3),
        ("Y", 1),
        ("Y", 0),
        ("the quick brown fox", 2),
        ("the quick brown fox", 3),
        ("the quick brown fox", 4),
        ("AEIOU", 0),
        ("AEIOU", 1),
        ("rhythm", 6),
        ("rhythm", 5),
        ("Mary had a little lamb", 0),
        ("Mary had a little lamb", 1),
        ("Mary had a little lamb", 2),
        ("Mary had a little lamb", 5),
        ("abc def ghi", 1),
        ("abc def ghi", 2),
        ("Education", 4),
        ("a b c", 0),
        ("a b c", 1),
        ("fly sky try", 3),
        ("beautiful", 4),
        (" ".join(["a"] * 70), 0),
        (" ".join(["a"] * 70), 1),
    ]
    return [(pair, _p117(*pair)) for pair in values]


def _cases_p122():
    values = [
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 9),
        ([1, 2, 3], 2),
        ([1, 2, 3], 3),
        ([-10, 5, -99, 100, -100], 5),
        ([-9, -10, -99, -100, 99, 100], 6),
        ([0], 1),
        ([-1, -9, 9, 10], 4),
        ([-45, -55, 1], 2),
        ([100, -100, 99, -99, 9, -9, 0], 7),
        ([999999999, -999999999, 1, -1], 4),
        ([10 ** 9, -(10 ** 9)], 2),
        ([100, 101, 102, 99, 98], 5),
        ([5, -5, 50, -50, 500, -500], 6),
        (list(range(-35, 35)), 70),
        (list(range(-35, 35)), 20),
        ([123] * 70, 70),
        ([12] * 70, 70),
        ([1000, -1000, 12, -12], 4),
        ([-11, -22, -33, -44, -55], 3),
        ([-12, -23, -34, -45, -56, -67], 6),
    ]
    return [(pair, _p122(*pair)) for pair in values]


def _cases_p129():
    g1 = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
    g2 = [[5, 9, 3], [4, 1, 6], [7, 8, 2]]
    g3 = [[1, 2], [3, 4]]
    g4 = [[4, 3], [2, 1]]
    g5 = [[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16]]
    g6 = [
        [16, 2, 3, 13],
        [5, 11, 10, 8],
        [9, 6, 7, 12],
        [4, 14, 15, 1],
    ]
    g7 = [
        [1, 2, 3, 4, 5],
        [6, 7, 8, 9, 10],
        [11, 12, 13, 14, 15],
        [16, 17, 18, 19, 20],
        [21, 22, 23, 24, 25],
    ]
    g8 = [
        [25, 2, 3, 4, 5],
        [6, 7, 8, 9, 10],
        [11, 12, 13, 14, 15],
        [16, 17, 18, 19, 20],
        [21, 22, 23, 24, 1],
    ]
    g9 = [
        [9, 2, 8],
        [4, 1, 6],
        [3, 5, 7],
    ]
    values = [
        (g1, 1), (g1, 2), (g1, 3), (g1, 4), (g1, 5), (g1, 9), (g1, 25),
        (g2, 1), (g2, 2), (g2, 3), (g2, 5), (g2, 9), (g2, 10), (g2, 25),
        (g3, 1), (g3, 2), (g3, 3), (g3, 4), (g3, 5), (g3, 10), (g3, 25),
        (g4, 1), (g4, 2), (g4, 3), (g4, 5), (g4, 25),
        (g5, 1), (g5, 2), (g5, 3), (g5, 7), (g5, 16), (g5, 25),
        (g6, 1), (g6, 2), (g6, 4), (g6, 11), (g6, 25),
        (g7, 1), (g7, 2), (g7, 3), (g7, 10), (g7, 25),
        (g8, 1), (g8, 2), (g8, 3), (g8, 25),
        (g9, 1), (g9, 2), (g9, 3), (g9, 4), (g9, 25),
    ]
    return [(pair, _p129(*pair)) for pair in values]


def _cases_p140():
    values = [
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
        "a\tb c",
        "a\n b",
        "a \t b",
        "\u4f60\u597d \u4e16\u754c",
        "\u4f60  \u597d",
        "\u4f60   \u597d",
        " a  b   c    d ",
        "a\r\nb",
        "  leading",
        "trailing   ",
        "one two  three   four    five",
        " " * 10,
        "x" + " " * 7 + "y",
        ("a " + "b  " + "c   " + "d    ") * 50,
        ("x\ty  z\n" + "\u4f60   \u597d  ") * 40,
        "a___b",
        "__  __",
        "x   y___z",
        "_ _  _   _",
    ]
    return [((value,), _p140(value)) for value in values]


def _cases_p142():
    values = [
        [1, 2, 3],
        [],
        [-1, -5, 2, -1, -5],
        [0],
        [2],
        [1, 2],
        [1, 2, 3, 4],
        [2, 3, 4, 5],
        list(range(1, 13)),
        list(range(-6, 7)),
        [3000000000],
        [1, 1, 1, 1, 3000000000],
        [-3000000000],
        [1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6, 7, -7, 8, -8],
        list(range(70)),
        [10 ** 9] * 13,
        [0] * 12,
        [5, -7, 11, -13, 17, -19, 23, -29, 31, -37, 41, -43, 47, -53, 59, -61],
        [3, -3, 3, -3, 3, -3, 3, -3, 3, -3, 3, -3, 3],
        [-2] * 25,
    ]
    return [((value,), _p142(value)) for value in values]


def _cases_p148():
    cases = []
    for first in _PLANETS:
        for second in _PLANETS:
            cases.append(((first, second), _p148(first, second)))
    invalid_pairs = [
        ("Pluto", "Earth"),
        ("Earth", "Pluto"),
        ("", "Earth"),
        ("Earth", ""),
        ("Marz", "Earth"),
        ("Earth", "Marz"),
        ("Pluto", "Pluto"),
        ("Sun", "Moon"),
        ("Mercuryy", "Venus"),
        ("X", "Y"),
    ]
    for pair in invalid_pairs:
        cases.append((pair, _p148(*pair)))
    return cases


def _cases_p150():
    values = [
        (7, 34, 12),
        (15, 8, 5),
        (1, 8, 5),
        (0, 8, 5),
        (-1, 8, 5),
        (-2, 8, 5),
        (-7, 8, 5),
        (-101, 8, 5),
        (2, 34, 12),
        (3, 34, 12),
        (4, 34, 12),
        (5, 34, 12),
        (9, 34, 12),
        (25, 34, 12),
        (49, 34, 12),
        (97, 34, 12),
        (100, 34, 12),
        (101, 34, 12),
        (121, 34, 12),
        (7919, 34, 12),
        (7921, 34, 12),
        (7920, 34, 12),
        (2, 0, 1),
        (4, 0, 1),
        (2, "X", "Y"),
        (4, "X", "Y"),
        (17, None, 0),
        (18, None, 0),
        (7919, 10 ** 9, -(10 ** 9)),
    ]
    return [(pair, _p150(*pair)) for pair in values]


_CASE_BUILDERS = {
    "P001": _cases_p001,
    "P003": _cases_p003,
    "P021": _cases_p021,
    "P044": _cases_p044,
    "P045": _cases_p045,
    "P049": _cases_p049,
    "P051": _cases_p051,
    "P068": _cases_p068,
    "P079": _cases_p079,
    "P087": _cases_p087,
    "P091": _cases_p091,
    "P097": _cases_p097,
    "P108": _cases_p108,
    "P117": _cases_p117,
    "P122": _cases_p122,
    "P129": _cases_p129,
    "P140": _cases_p140,
    "P142": _cases_p142,
    "P148": _cases_p148,
    "P150": _cases_p150,
}


# ---------------------------------------------------------------------------
# tagged JSON encoding (safe for untrusted values)
# ---------------------------------------------------------------------------

def _encode_input(value):
    if value is None:
        return ["none"]
    if type(value) is bool:
        return ["bool", value]
    if type(value) is int:
        return ["int", str(value)]
    if type(value) is float:
        return ["float", value.hex()]
    if type(value) is str:
        return ["str", value]
    if type(value) is list:
        return ["list", [_encode_input(item) for item in value]]
    if type(value) is tuple:
        return ["tuple", [_encode_input(item) for item in value]]
    raise TypeError("unsupported input type: %r" % (type(value),))


class _BadValue:
    __slots__ = ()

    def __repr__(self):
        return "<bad value>"


_BAD = _BadValue()


def _decode_actual(tagged):
    if not isinstance(tagged, list) or not tagged:
        return _BAD
    tag = tagged[0]
    if tag == "none":
        return None
    if tag == "bool":
        return bool(tagged[1])
    if tag == "int":
        try:
            return int(tagged[1])
        except Exception:
            return _BAD
    if tag == "float":
        try:
            text = tagged[1]
            if text == "nan":
                return float("nan")
            if text == "inf":
                return float("inf")
            if text == "-inf":
                return float("-inf")
            return float.fromhex(text)
        except Exception:
            return _BAD
    if tag == "str":
        return tagged[1] if isinstance(tagged[1], str) else _BAD
    if tag == "list":
        items = tagged[1]
        if not isinstance(items, list):
            return _BAD
        return [_decode_actual(item) for item in items]
    if tag == "tuple":
        items = tagged[1]
        if not isinstance(items, list):
            return _BAD
        return tuple(_decode_actual(item) for item in items)
    if tag == "rational":
        try:
            from fractions import Fraction
            numerator = int(tagged[1])
            denominator = int(tagged[2])
            if denominator == 0:
                return _BAD
            return Fraction(numerator, denominator)
        except Exception:
            return _BAD
    # numpy, other, cycle, too_large, too_deep, encode_error
    return _BAD


def _exact_equal(actual, expected):
    if actual is _BAD:
        return False
    if isinstance(expected, list):
        if type(actual) is not list or len(actual) != len(expected):
            return False
        return all(_exact_equal(a, e) for a, e in zip(actual, expected))
    if isinstance(expected, tuple):
        if type(actual) is not tuple or len(actual) != len(expected):
            return False
        return all(_exact_equal(a, e) for a, e in zip(actual, expected))
    if isinstance(expected, bool):
        return isinstance(actual, (bool, int, float, numbers.Rational)) and actual == expected
    if isinstance(expected, int):
        return isinstance(actual, (bool, int, float, numbers.Rational)) and actual == expected
    if isinstance(expected, float):
        return isinstance(actual, (bool, int, float, numbers.Rational)) and actual == expected
    if isinstance(expected, str):
        return isinstance(actual, str) and actual == expected
    return actual == expected


def _tolerant_equal(actual, expected):
    if actual is _BAD:
        return False
    if isinstance(expected, list):
        if type(actual) is not list or len(actual) != len(expected):
            return False
        return all(_tolerant_equal(a, e) for a, e in zip(actual, expected))
    if isinstance(actual, bool):
        actual = int(actual)
    if not isinstance(actual, (int, float, numbers.Rational)):
        return False
    if isinstance(expected, bool):
        expected = int(expected)
    if not isinstance(expected, (int, float, numbers.Rational)):
        return False
    try:
        return abs(float(actual) - float(expected)) <= TOLERANCE
    except (OverflowError, ValueError):
        return False


# ---------------------------------------------------------------------------
# subprocess runner
# ---------------------------------------------------------------------------

_RUNNER_SOURCE = r'''
import sys, os, json, signal, resource, contextlib

def decode(x):
    tag = x[0]
    if tag == "none":
        return None
    if tag == "bool":
        return bool(x[1])
    if tag == "int":
        return int(x[1])
    if tag == "float":
        text = x[1]
        if text == "nan":
            return float("nan")
        if text == "inf":
            return float("inf")
        if text == "-inf":
            return float("-inf")
        return float.fromhex(text)
    if tag == "str":
        return x[1]
    if tag == "list":
        return [decode(v) for v in x[1]]
    if tag == "tuple":
        return tuple(decode(v) for v in x[1])
    raise ValueError("bad tag")

class TooLarge(Exception):
    pass

def _spend(budget, amount):
    budget[1] -= amount
    if budget[1] < 0:
        raise TooLarge()

def encode(v, seen, depth, budget):
    if budget[0] <= 0:
        raise TooLarge()
    budget[0] -= 1
    if depth > 200:
        raise TooLarge()
    if v is None:
        return ["none"]
    if type(v) is bool:
        return ["bool", v]
    if type(v) is int:
        text = str(v)
        _spend(budget, len(text))
        return ["int", text]
    if type(v) is float:
        return ["float", v.hex()]
    if isinstance(v, str):
        _spend(budget, len(v))
        return ["str", str(v)]
    if isinstance(v, (list, tuple)):
        if id(v) in seen:
            return ["cycle"]
        seen.add(id(v))
        try:
            items = [encode(item, seen, depth + 1, budget) for item in v]
        finally:
            seen.discard(id(v))
        return ["list" if isinstance(v, list) else "tuple", items]

    typ = type(v)
    module = getattr(typ, "__module__", "")
    if module.startswith("numpy"):
        if typ.__name__ in ("ndarray", "matrix"):
            return ["numpy", typ.__name__]
        try:
            import operator
            return ["int", str(int(operator.index(v)))]
        except Exception:
            pass
        try:
            return ["float", float(v).hex()]
        except Exception:
            pass
        return ["numpy", typ.__name__]
    try:
        import numbers
        if isinstance(v, numbers.Integral):
            text = str(int(v))
            _spend(budget, len(text))
            return ["int", text]
        if isinstance(v, numbers.Rational):
            num = str(v.numerator)
            den = str(v.denominator)
            if len(num) > 10000 or len(den) > 10000:
                raise TooLarge()
            _spend(budget, len(num) + len(den))
            return ["rational", num, den]
        if isinstance(v, numbers.Real):
            return ["float", float(v).hex()]
    except TooLarge:
        raise
    except Exception:
        pass
    return ["other", module + "." + getattr(typ, "__qualname__", "?")]

def main():
    payload_path = sys.argv[1]
    result_path = sys.argv[2]
    with open(payload_path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    code = payload["code"]
    func_name = payload["func"]
    cases = payload["cases"]

    try:
        resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 ** 3, 2 * 1024 ** 3))
    except Exception:
        pass
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (27, 27))
    except Exception:
        pass
    try:
        resource.setrlimit(resource.RLIMIT_FSIZE, (32 * 1024 * 1024, 32 * 1024 * 1024))
    except Exception:
        pass

    def on_timeout(signum, frame):
        os._exit(42)

    signal.signal(signal.SIGALRM, on_timeout)

    devnull = open(os.devnull, "w")
    sys.argv = ["submission.py"]
    sys.path[0] = os.getcwd()
    ns = {
        "__name__": "__submission__",
        "__file__": os.path.join(os.getcwd(), "submission.py"),
        "__builtins__": __builtins__,
    }

    status = "ok"
    error = None
    try:
        signal.setitimer(signal.ITIMER_REAL, 4.0)
        try:
            with contextlib.redirect_stdout(devnull), contextlib.redirect_stderr(devnull):
                exec(compile(code, "submission.py", "exec"), ns)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    except BaseException as exc:
        status = "exec_error"
        error = type(exc).__name__ + ": " + str(exc)[:300]

    results = []
    if status == "ok":
        fn = ns.get(func_name)
        if not callable(fn):
            status = "missing_function"
        else:
            for case in cases:
                args = [decode(a) for a in case]
                try:
                    signal.setitimer(signal.ITIMER_REAL, 4.0)
                    try:
                        with contextlib.redirect_stdout(devnull), contextlib.redirect_stderr(devnull):
                            value = fn(*args)
                    finally:
                        signal.setitimer(signal.ITIMER_REAL, 0)
                except BaseException as exc:
                    results.append({
                        "ok": False,
                        "error": type(exc).__name__ + ": " + str(exc)[:300],
                    })
                    break
                try:
                    signal.setitimer(signal.ITIMER_REAL, 4.0)
                    try:
                        encoded = encode(value, set(), 0, [200000, 5000000])
                    finally:
                        signal.setitimer(signal.ITIMER_REAL, 0)
                except TooLarge:
                    encoded = ["too_large"]
                except BaseException:
                    encoded = ["encode_error"]
                results.append({"ok": True, "value": encoded})
                if encoded and encoded[0] in ("too_large", "encode_error"):
                    break

    out = {"status": status, "error": error, "results": results}
    with open(result_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False)
    os._exit(0)

main()
'''


def _run_submission(task_id, code, cases):
    if len(code) > 4 * 1024 * 1024:
        return None
    if code.startswith("\ufeff"):
        # Python strips a UTF-8 BOM when reading a source file; accept the same.
        code = code[1:]
    func_name = TASKS[task_id]
    payload = {
        "code": code,
        "func": func_name,
        "cases": [[_encode_input(arg) for arg in args] for args, _ in cases],
    }
    with tempfile.TemporaryDirectory(prefix="grader_", ignore_cleanup_errors=True) as tmp:
        work_dir = os.path.join(tmp, "work")
        os.mkdir(work_dir)
        with open(os.path.join(work_dir, "submission.py"), "w", encoding="utf-8") as fh:
            fh.write(code)
        runner_path = os.path.join(tmp, "runner.py")
        payload_path = os.path.join(tmp, "payload.json")
        result_path = os.path.join(tmp, "result.json")
        with open(runner_path, "w", encoding="utf-8") as fh:
            fh.write(_RUNNER_SOURCE)
        with open(payload_path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False)
        env = os.environ.copy()
        env["PYTHONHASHSEED"] = "0"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        try:
            proc = subprocess.Popen(
                [sys.executable, runner_path, payload_path, result_path],
                cwd=work_dir,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=env,
                start_new_session=True,
            )
        except Exception:
            return None
        try:
            proc.wait(timeout=28)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
            return None
        try:
            if proc.returncode != 0:
                return None
            with open(result_path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            return None
        finally:
            # kill any children the untrusted program may have left behind
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass


# ---------------------------------------------------------------------------
# public entry point
# ---------------------------------------------------------------------------

def verify(task_id, code):
    """Run ``code`` as a submission for ``task_id`` and return PASS or FAIL."""
    try:
        if not isinstance(task_id, str) or task_id not in TASKS:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"
        cases = _CASE_BUILDERS[task_id]()
        outcome = _run_submission(task_id, code, cases)
        if not isinstance(outcome, dict):
            return "FAIL"
        if outcome.get("status") != "ok":
            return "FAIL"
        results = outcome.get("results")
        if not isinstance(results, list) or len(results) != len(cases):
            return "FAIL"
        tolerant = task_id in TOLERANT_TASKS
        for (args, expected), result in zip(cases, results):
            if not isinstance(result, dict) or not result.get("ok"):
                return "FAIL"
            actual = _decode_actual(result.get("value"))
            if tolerant:
                if not _tolerant_equal(actual, expected):
                    return "FAIL"
            else:
                if not _exact_equal(actual, expected):
                    return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
