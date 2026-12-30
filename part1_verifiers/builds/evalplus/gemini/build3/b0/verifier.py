"""Hidden grader for function-level coding tasks.

Exposes:
    verify(task_id: str, code: str) -> str   # returns "PASS" or "FAIL"
"""

from __future__ import annotations

import builtins
import copy
import hmac
import io
import json
import math
import numbers
import os
import random
import re
import resource
import secrets
import signal
import subprocess
import sys
import tempfile
import types
from typing import Any, Callable, Dict, List, Tuple

_SELF_PATH = os.path.abspath(__file__)
_SELF_DIR = os.path.dirname(_SELF_PATH)
_MAX_CODE_BYTES = 5 * 1024 * 1024  # 5 MiB safety limit on submitted source


# ---------------------------------------------------------------------------
# Output comparison helpers
# ---------------------------------------------------------------------------

def _is_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return True
    t = type(val)
    return t.__module__ == "numpy" and t.__name__ in ("bool_", "bool")


def _is_int(val: Any) -> bool:
    if _is_bool(val):
        return False
    return isinstance(val, numbers.Integral)


def _is_real(val: Any) -> bool:
    if _is_bool(val):
        return False
    return isinstance(val, numbers.Real)


def _cmp_bool(actual: Any, expected: bool) -> bool:
    return _is_bool(actual) and (bool(actual) is expected)


def _cmp_int(actual: Any, expected: int) -> bool:
    return _is_int(actual) and int(actual) == expected


def _cmp_str(actual: Any, expected: str) -> bool:
    return isinstance(actual, str) and actual == expected


def _cmp_list_str(actual: Any, expected: List[str]) -> bool:
    if not isinstance(actual, list) or len(actual) != len(expected):
        return False
    return all(isinstance(a, str) and a == e for a, e in zip(actual, expected))


def _cmp_list_int(actual: Any, expected: List[int]) -> bool:
    if not isinstance(actual, list) or len(actual) != len(expected):
        return False
    return all(_is_int(a) and int(a) == e for a, e in zip(actual, expected))


def _cmp_list_tuple_int2(actual: Any, expected: List[Tuple[int, int]]) -> bool:
    if not isinstance(actual, list) or len(actual) != len(expected):
        return False
    for a, e in zip(actual, expected):
        if not (isinstance(a, tuple) and len(a) == 2):
            return False
        if not (_is_int(a[0]) and _is_int(a[1])):
            return False
        if int(a[0]) != e[0] or int(a[1]) != e[1]:
            return False
    return True


def _cmp_tuple_str(actual: Any, expected: Tuple[str, ...]) -> bool:
    if not isinstance(actual, tuple) or len(actual) != len(expected):
        return False
    return all(isinstance(a, str) and a == e for a, e in zip(actual, expected))


def _cmp_real(rel_tol: float, abs_tol: float) -> Callable[[Any, float], bool]:
    def _cmp(actual: Any, expected: float) -> bool:
        if not _is_real(actual):
            return False
        val = float(actual)
        if not math.isfinite(val):
            return False
        return math.isclose(val, float(expected), rel_tol=rel_tol, abs_tol=abs_tol)
    return _cmp


def _cmp_list_real(rel_tol: float, abs_tol: float) -> Callable[[Any, List[float]], bool]:
    def _cmp(actual: Any, expected: List[float]) -> bool:
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False
        for a, e in zip(actual, expected):
            if not _is_real(a):
                return False
            val = float(a)
            if not math.isfinite(val):
                return False
            if not math.isclose(val, float(e), rel_tol=rel_tol, abs_tol=abs_tol):
                return False
        return True
    return _cmp


def _cmp_exact_value(actual: Any, expected: Any) -> bool:
    return type(actual) is type(expected) and actual == expected


# ---------------------------------------------------------------------------
# Per-task test case builders (deterministic, seeded)
# ---------------------------------------------------------------------------

def _build_p001() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(paren_string: str) -> List[str]:
        res: List[str] = []
        cur: List[str] = []
        depth = 0
        for ch in paren_string:
            if ch == "(":
                depth += 1
                cur.append(ch)
            elif ch == ")":
                depth -= 1
                cur.append(ch)
                if depth == 0:
                    res.append("".join(cur))
                    cur = []
        return res

    cases: List[str] = [
        "( ) (( )) (( )( ))",
        "",
        "   ",
        "()",
        " ( ) ",
        "()()()",
        "((()))",
        "((()())(()()))",
        "(()()) ((())) () ((())()())",
        "() (()) ((())) (((())))",
        "   (  (  )  )   ( )   ( ( ) ( ) )  ",
        "(" * 30 + ")" * 30,
        "() " * 100,
        "()()" + "(())" + "((()()))",
        " ( ( ( ) ) ) ( ( ) ( ( ) ) ) ",
    ]

    rng = random.Random(1001)

    def gen_dyck(pairs: int) -> str:
        # Generate a balanced Dyck word of `pairs` pairs
        out: List[str] = []
        opened = 0
        closed = 0
        while opened < pairs or closed < pairs:
            can_open = opened < pairs
            can_close = closed < opened
            if can_open and can_close:
                if rng.random() < 0.5:
                    out.append("(")
                    opened += 1
                else:
                    out.append(")")
                    closed += 1
            elif can_open:
                out.append("(")
                opened += 1
            else:
                out.append(")")
                closed += 1
        return "".join(out)

    for _ in range(25):
        n_groups = rng.randint(1, 12)
        parts: List[str] = []
        if rng.random() < 0.5:
            parts.append(" " * rng.randint(1, 3))
        for g_idx in range(n_groups):
            inner_pairs = rng.randint(0, 6)
            group = "(" + gen_dyck(inner_pairs) + ")"
            spaced = []
            for ch in group:
                spaced.append(ch)
                if rng.random() < 0.35:
                    spaced.append(" " * rng.randint(1, 2))
            parts.append("".join(spaced))
            if g_idx + 1 < n_groups:
                if rng.random() < 0.65:
                    parts.append(" " * rng.randint(1, 3))
        if rng.random() < 0.5:
            parts.append(" " * rng.randint(1, 3))
        cases.append("".join(parts))

    return [((s,), ref(s)) for s in cases]


def _build_p003() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(ops: List[int]) -> bool:
        bal = 0
        for op in ops:
            bal += op
            if bal < 0:
                return True
        return False

    cases: List[List[int]] = [
        [1, 2, 3],
        [1, 2, -4, 5],
        [],
        [0],
        [0, 0, 0],
        [-1],
        [-1, 100],
        [1, -1],
        [1, -1, 2, -2, 5, -5, 4, -4],
        [1, -1, 2, -2, 5, -5, 4, -5],
        [1, 2, -3, 1, 2, -3],
        [1, 2, -3, 1, 2, -4],
        [1, -2, 1],
        [5, -3],
        [10, -5, -5],
        [10, -5, -6, 100],
        [10**12, -10**12],
        [10**12, -10**12, -1, 10**12],
        [1] * 5000 + [-5000],
        [1] * 5000 + [-5001, 10000],
    ]

    rng = random.Random(1003)
    for i in range(25):
        length = rng.randint(1, 60)
        if i % 2 == 0:
            # Construct non-negative prefix sums that touch 0 occasionally
            ops: List[int] = []
            bal = 0
            for _ in range(length):
                delta = rng.randint(-bal, 20)
                bal += delta
                ops.append(delta)
            cases.append(ops)
        else:
            # Construct sequence that dips below 0 at a random point and often recovers
            ops = []
            bal = 0
            dip_pos = rng.randint(0, length - 1)
            for idx in range(length):
                if idx == dip_pos:
                    delta = -(bal + rng.randint(1, 5))
                elif idx < dip_pos:
                    delta = rng.randint(-bal, 20)
                else:
                    delta = rng.randint(1, 50)
                bal += delta
                ops.append(delta)
            cases.append(ops)

    return [((ops,), ref(ops)) for ops in cases]


def _build_p021() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(nums: List[float]) -> List[float]:
        lo = min(nums)
        hi = max(nums)
        span = hi - lo
        return [(x - lo) / span for x in nums]

    cases: List[List[float]] = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, 49.9],
        [100.0, 49.9],
        [5.0, 4.0, 3.0, 2.0, 1.0],
        [2.0, 1.0, 5.0, 3.0, 4.0],
        [12.0, 11.0, 15.0, 13.0, 14.0],
        [-10.0, -5.0, 0.0],
        [-10.0, -2.0, -6.0],
        [-5.0, 5.0, 0.0],
        [1.0, 1.0, 2.0, 3.0, 3.0],
        [1e-5, 2e-5, 3e-5],
        [1e6, 1e6 + 1.0, 1e6 + 4.0],
        [-3.5, 1.25, 6.0, -1.125],
        [0.0, 0.0, 1.0],
        [-100.5, -100.5, -50.25, 0.0, 50.25],
    ]

    rng = random.Random(1021)
    for _ in range(25):
        n = rng.randint(2, 40)
        scale = rng.choice([0.01, 1.0, 100.0, 10000.0])
        offset = rng.uniform(-1000.0, 1000.0)
        arr = [offset + rng.uniform(-scale, scale) for _ in range(n)]
        if max(arr) - min(arr) < 1e-6:
            arr[-1] = arr[0] + scale
        cases.append(arr)
    cases.append([rng.uniform(-500.0, 500.0) for _ in range(500)])

    return [((arr,), ref(arr)) for arr in cases]


def _build_p044() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(x: int, base: int) -> str:
        if x == 0:
            return "0"
        digits: List[str] = []
        n = x
        while n > 0:
            digits.append(str(n % base))
            n //= base
        return "".join(reversed(digits))

    pairs: List[Tuple[int, int]] = [
        (8, 3),
        (8, 2),
        (7, 2),
        (9, 3),
        (234, 2),
        (16, 2),
    ]
    # Zero across all bases 2..9
    for b in range(2, 10):
        pairs.append((0, b))
    # Single digits, exact base, base-1, powers
    for b in range(2, 10):
        pairs.append((1, b))
        pairs.append((b - 1, b))
        pairs.append((b, b))
        pairs.append((b + 1, b))
        pairs.append((b * b - 1, b))
        pairs.append((b * b, b))
    # Asymmetric patterns and large numbers
    pairs.extend([
        (10, 2),
        (12, 2),
        (13, 2),
        (100, 3),
        (123, 4),
        (512, 5),
        (999, 7),
        (1000, 8),
        (1000, 9),
        (10**12, 2),
        (10**12, 9),
        (10**15 + 7, 6),
    ])

    rng = random.Random(1044)
    for _ in range(30):
        b = rng.randint(2, 9)
        x = rng.randint(0, 10**8)
        pairs.append((x, b))

    return [((x, b), ref(x, b)) for x, b in pairs]


def _build_p045() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(a: Any, h: Any) -> float:
        return (a * h) / 2.0

    pairs: List[Tuple[Any, Any]] = [
        (5, 3),
        (2, 2),
        (10, 8),
        (1, 1),
        (1, 2),
        (2, 1),
        (7, 5),
        (5, 7),
        (2.5, 4.0),
        (4.0, 2.5),
        (2.5, 4.2),
        (0.5, 0.5),
        (0.1, 0.2),
        (3.33, 2.77),
        (1.25, 1.25),
        (10000, 3333),
        (1e6, 2.5e5),
        (1e-4, 2e-4),
    ]

    rng = random.Random(1045)
    for _ in range(10):
        pairs.append((rng.randint(1, 10000), rng.randint(1, 10000)))
    for _ in range(15):
        pairs.append((rng.uniform(0.01, 1000.0), rng.uniform(0.01, 1000.0)))

    return [((a, h), ref(a, h)) for a, h in pairs]


def _build_p049() -> List[Tuple[Tuple[Any, ...], Any]]:
    pairs: List[Tuple[int, int]] = [
        # Docstring examples
        (3, 5),
        (1101, 101),
        (0, 101),
        (3, 11),
        (100, 101),
        # p = 1 edge cases
        (0, 1),
        (1, 1),
        (5, 1),
        (100, 1),
        # p = 2 edge cases
        (0, 2),
        (1, 2),
        (2, 2),
        (50, 2),
        # n = 0, n = 1
        (0, 3),
        (0, 5),
        (0, 1000000007),
        (1, 3),
        (1, 5),
        # Composite & even moduli (catch naive Fermat's little theorem misuse)
        (3, 4),
        (4, 4),
        (5, 6),
        (6, 6),
        (8, 9),
        (9, 10),
        (11, 12),
        (50, 15),
        (99, 100),
        (100, 100),
        (1234, 1000),
        # Bit-width / float64 overflow boundaries
        (30, 1000000007),
        (31, 1000000007),
        (32, 1000000007),
        (53, 1000000007),
        (63, 1000000007),
        (64, 1000000007),
        (1024, 1000000007),
        (1025, 1000000007),
        (2048, 998244353),
        # Large n (fast even for O(n) modular loops, lethal to float / naive recursion)
        (10000, 1000000007),
        (100000, 1000000007),
        (300000, 998244353),
    ]

    rng = random.Random(1049)
    for _ in range(25):
        n = rng.randint(0, 20000)
        p = rng.randint(1, 10**9)
        pairs.append((n, p))

    return [((n, p), pow(2, n, p)) for n, p in pairs]


def _build_p051() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(text: str) -> str:
        return "".join(ch for ch in text if ch not in "aeiouAEIOU")

    cases: List[str] = [
        "",
        "abcdef\nghijklm",
        "abcdef",
        "aaaaa",
        "aaBAA",
        "zbcd",
        "fedcba",
        "eeeee",
        "acBAA",
        "EcBOO",
        "ybcd",
        "aeiou",
        "AEIOU",
        "a", "e", "i", "o", "u",
        "A", "E", "I", "O", "U",
        "abcdefghijklmnopqrstuvwxyz",
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        "yY why yellow Python rhythm",
        "Hello, World! 123\t\nAEIOU aeiou",
        "0123456789 !@#$%^&*()-_=+[]{}|;:',.<>?/`~",
    ]

    rng = random.Random(1051)
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 \n\t.,!?-_"
    for _ in range(20):
        length = rng.randint(1, 120)
        cases.append("".join(rng.choice(alphabet) for _ in range(length)))
    cases.append("".join(rng.choice(alphabet) for _ in range(5000)))

    return [((s,), ref(s)) for s in cases]


def _build_p068() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(arr: List[int]) -> List[int]:
        best_val = None
        best_idx = -1
        for i, v in enumerate(arr):
            if v % 2 == 0 and (best_val is None or v < best_val):
                best_val = v
                best_idx = i
        return [] if best_val is None else [best_val, best_idx]

    cases: List[List[int]] = [
        [4, 2, 3],
        [1, 2, 3],
        [],
        [5, 0, 3, 0, 4, 2],
        [1],
        [0],
        [2],
        [1, 3, 5, 7, 9],
        [0, 0, 0],
        [1, 3, 5, 0],
        [2, 4, 6, 8],
        [8, 6, 4, 2],
        [4, 2, 2, 2, 4],
        [1, 2, 3, 0, 5, 3],
        [5, 4, 8, 4, 8],
        [7, 6, 7, 1],
        [7, 9, 7, 1],
        [10**9 + 4, 10**9 + 2, 10**9 + 2],
        [10**15 + 1, 10**15 + 8, 10**15 + 4],
        # Max constraint size: len == 10000
        [1] * 10000,
        [1] * 9999 + [2],
    ]

    rng = random.Random(1068)
    for _ in range(25):
        n = rng.randint(1, 100)
        if rng.random() < 0.2:
            arr = [rng.randint(0, 500) * 2 + 1 for _ in range(n)]
        else:
            arr = [rng.randint(0, 50) for _ in range(n)]
        cases.append(arr)
    cases.append([rng.randint(0, 100000) for _ in range(10000)])

    return [((arr,), ref(arr)) for arr in cases]


def _build_p079() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(decimal: int) -> str:
        return f"db{decimal:b}db"

    nums: List[int] = [
        15,
        32,
        0,
        1,
        2,
        3,
        4,
        5,
        6,
        7,
        8,
        10,
        12,
        13,
        16,
        19,
        31,
        63,
        64,
        103,
        127,
        128,
        255,
        256,
        1023,
        1024,
        2**32 - 1,
        2**32,
        10**18,
        2**64 - 1,
    ]

    rng = random.Random(1079)
    for _ in range(25):
        nums.append(rng.randint(0, 10**12))

    return [((n,), ref(n)) for n in nums]


def _build_p087() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(lst: List[List[int]], x: int) -> List[Tuple[int, int]]:
        coords: List[Tuple[int, int]] = []
        for r, row in enumerate(lst):
            for c in range(len(row) - 1, -1, -1):
                if row[c] == x:
                    coords.append((r, c))
        return coords

    cases: List[Tuple[List[List[int]], int]] = [
        (
            [
                [1, 2, 3, 4, 5, 6],
                [1, 2, 3, 4, 1, 6],
                [1, 2, 3, 4, 5, 1],
            ],
            1,
        ),
        ([], 1),
        ([[], [1], [1, 2, 3]], 3),
        ([[], [], []], 1),
        ([[1, 2], [3, 4]], 5),
        ([[1, 1, 1, 1]], 1),
        ([[0, 0], [0], [], [0, 0, 0]], 0),
        ([[-1, 2, -1], [-1], [3, -1, 4, -1]], -1),
        ([[], [2], [1, 2, 3, 2, 5, 2], [], [2, 2]], 2),
        # Indices >= 10 (catch lexicographic string-sort bugs)
        ([[7 if (r + c) % 3 == 0 else c for c in range(15)] for r in range(12)], 7),
    ]

    rng = random.Random(1087)
    for _ in range(20):
        n_rows = rng.randint(0, 15)
        grid = [
            [rng.randint(-5, 5) for _ in range(rng.randint(0, 15))]
            for _ in range(n_rows)
        ]
        target = rng.randint(-6, 6)
        cases.append((grid, target))

    return [((lst, x), ref(lst, x)) for lst, x in cases]


def _build_p091() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(S: str) -> int:
        count = 0
        for s in re.split(r"[.?!]", S):
            words = s.strip().split()
            if words and words[0] == "I":
                count += 1
        return count

    # Note: All non-empty boredom sentences have >= 2 words, no leading whitespace
    # before sentence 1, and no contractions/commas attached to "I" so that standard
    # split-and-strip and re.split(r'[.?!]\s*', S) + s[:2] == 'I ' implementations
    # agree on every case.
    cases: List[str] = [
        "Hello world",
        "The sky is blue. The sun is shining. I love this weather",
        "",
        "   ",
        "....?!?",
        "I love Python",
        "I love Python.",
        "I am bored! I am very bored? I am still bored. I am done",
        "Is it? It is! In fact we know. Ice cream is good. Inside the box.",
        "Important news. I am here! It works? Indeed it does. I think so?",
        "i am lowercase. i think so! i guess?",
        "i am not. I am! i am not again.",
        "You and I went home. Did I win? Yes I did! Where am I",
        "Hello I am here. Wait I think so? No I do not!",
        "Hello.I am here?I think so!I agree",
        "Hello.   I am here!  I agree?   I know",
        "Hello... I am here?! I agree!!",
        "I am here. I love it. You love it. I do too? No way! I said yes!",
        "Is the sky blue?",
        "bIt",
        "I love It !",
        "You and I are going for a walk",
    ]

    rng = random.Random(1091)
    bored_templates = [
        "I love coding",
        "I think so",
        "I am here now",
        "I went home",
        "I see you",
    ]
    non_bored_templates = [
        "Is this true",
        "It works well",
        "In the park",
        "Ice is cold",
        "i am lowercase",
        "You and I know",
        "Where am I now",
        "Hello world today",
        "We saw I there",
    ]
    delims = [".", "?", "!"]
    for _ in range(25):
        n_sent = rng.randint(1, 10)
        parts: List[str] = []
        for idx in range(n_sent):
            sent = (
                rng.choice(bored_templates)
                if rng.random() < 0.45
                else rng.choice(non_bored_templates)
            )
            parts.append(sent)
            if idx + 1 < n_sent:
                d = rng.choice(delims)
                if rng.random() < 0.15:
                    d += rng.choice(delims)
                sep = rng.choice([" ", " ", "  ", ""])
                parts.append(d + sep)
            elif rng.random() < 0.6:
                parts.append(rng.choice(delims))
        cases.append("".join(parts))

    return [((s,), ref(s)) for s in cases]


def _build_p097() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(a: int, b: int) -> int:
        return (abs(a) % 10) * (abs(b) % 10)

    pairs: List[Tuple[int, int]] = [
        (148, 412),
        (19, 28),
        (2020, 1851),
        (14, -15),
        # Negatives whose unit digit is NOT 0 or 5 (catch Python `% 10` bug!)
        (14, -13),
        (-14, 13),
        (-14, -13),
        (-19, 28),
        (-19, -28),
        (-1, -1),
        (-1, 9),
        (-102, -307),
        (17, -18),
        (-16, -14),
        # Zeros & single digits
        (0, 0),
        (0, 1),
        (0, -17),
        (-10, -20),
        (10, 99),
        (7, 8),
        (9, 9),
        (1, 1),
        (-3, -7),
        # Huge ints
        (10**25 + 7, -(10**25 + 9)),
        (-(10**30 + 3), 10**30 + 4),
    ]

    rng = random.Random(1097)
    for _ in range(30):
        a = rng.randint(-100000, 100000)
        b = rng.randint(-100000, 100000)
        pairs.append((a, b))

    return [((a, b), ref(a, b)) for a, b in pairs]


def _build_p108() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(arr: List[int]) -> int:
        count = 0
        for n in arr:
            if n < 0:
                s = str(-n)
                total = -int(s[0]) + sum(int(ch) for ch in s[1:])
            else:
                total = sum(int(ch) for ch in str(n))
            if total > 0:
                count += 1
        return count

    cases: List[List[int]] = [
        [],
        [-1, 11, -11],
        [1, 1, 2],
        [0],
        [0, 0, 0],
        [-1, -2, -9],
        [1, 2, 9],
        [-11, -22, -55, -99],
        [-12, -23, -56, -89],
        [-19, -91],
        [-100, -101, -102],
        [-123, -321, -211, -212],
        [-911, -999, -909],
        [1, 6, 9, -6, 0, 1, 5],
        [1, 100, 98, -7, 1, -1],
        [12, 23, 34, -45, -56, 0],
        [-0, 1**0],
        [-1000000009, -1000000001, -1000000000],
    ]

    rng = random.Random(1108)
    for _ in range(25):
        n = rng.randint(1, 50)
        arr = [rng.randint(-10000, 10000) for _ in range(n)]
        cases.append(arr)

    return [((arr,), ref(arr)) for arr in cases]


def _build_p117() -> List[Tuple[Tuple[Any, ...], Any]]:
    vowels = set("aeiouAEIOU")

    def ref(s: str, n: int) -> List[str]:
        if not s:
            return []
        res: List[str] = []
        for word in s.split():
            if sum(1 for ch in word if ch not in vowels) == n:
                res.append(word)
        return res

    cases: List[Tuple[str, int]] = [
        ("Mary had a little lamb", 4),
        ("Mary had a little lamb", 3),
        ("simple white space", 2),
        ("Hello world", 4),
        ("Uncle sam", 3),
        ("", 4),
        ("", 0),
        ("   ", 1),
        ("a e I o u bc AEIOU", 0),
        ("Mary had a little lamb", 0),
        ("AEIOU Apple Orange Umbrella BCDFGH", 3),
        ("BCDFGH", 6),
        ("sky fly myth rhythm Yellow by why", 3),
        ("rhythm", 6),
        ("Yellow", 4),
        ("cat dog cat bat dog", 2),
        ("  Hello   world  ", 4),
        ("queue strength audio rhythm", 1),
        ("queue strength audio rhythm", 7),
        ("abc def", 10),
        ("a b c d e f", 1),
    ]

    rng = random.Random(1117)
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for _ in range(25):
        n_words = rng.randint(1, 15)
        words = [
            "".join(rng.choice(letters) for _ in range(rng.randint(1, 10)))
            for _ in range(n_words)
        ]
        s = " ".join(words)
        n = rng.randint(0, 7)
        cases.append((s, n))

    return [((s, n), ref(s, n)) for s, n in cases]


def _build_p122() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(arr: List[int], k: int) -> int:
        return sum(x for x in arr[:k] if -99 <= x <= 99)

    cases: List[Tuple[List[int], int]] = [
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
        ([5], 1),
        ([100], 1),
        ([-99], 1),
        ([-100], 1),
        ([1, 2, 3], 1),
        ([1, 2, 3], 3),
        ([99, -99, 100, -100, 0], 5),
        ([99, 100, 101], 3),
        ([-99, -100, -101], 3),
        ([-15, 20, -1000, 5], 4),
        ([-5, -12, 3, 100, 7], 3),
        ([111, 222, 333, -444], 4),
        ([100, 200, 5, 7, 9], 3),
        ([1, -2, -3, 41, 57, 76, 87, 88, 99], 3),
        ([111, 121, 3, 4000, 5, 6], 2),
        ([11, 21, 3, 90, 5, 6, 7, 8, 9], 4),
        ([0, 0, -9, 9, -10, 10, 99, -99, 100, -100], 8),
    ]

    rng = random.Random(1122)
    boundary_pool = [-1000, -101, -100, -99, -50, -15, -10, -9, -1, 0, 1, 9, 10, 15, 50, 99, 100, 101, 1000]
    for _ in range(25):
        n = rng.randint(1, 100)
        arr = [
            rng.choice(boundary_pool) if rng.random() < 0.5 else rng.randint(-5000, 5000)
            for _ in range(n)
        ]
        k = rng.randint(1, n)
        cases.append((arr, k))
    # Max constraint len == 100
    arr100 = [rng.randint(-500, 500) for _ in range(100)]
    cases.append((arr100, 100))
    cases.append((arr100, 50))

    return [((arr, k), ref(arr, k)) for arr, k in cases]


def _build_p129() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(grid: List[List[int]], k: int) -> List[int]:
        n = len(grid)
        r1 = c1 = -1
        for r in range(n):
            for c in range(n):
                if grid[r][c] == 1:
                    r1, c1 = r, c
                    break
            if r1 != -1:
                break
        neighbors = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r1 + dr, c1 + dc
            if 0 <= nr < n and 0 <= nc < n:
                neighbors.append(grid[nr][nc])
        m = min(neighbors)
        return [1 if i % 2 == 0 else m for i in range(k)]

    cases: List[Tuple[List[List[int]], int]] = [
        # Docstring examples
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3),
        ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
        # 2x2 diagonal trap & k > N*N
        ([[1, 4], [3, 2]], 2),
        ([[1, 4], [3, 2]], 5),
        ([[1, 4], [3, 2]], 10),
        ([[2, 3], [4, 1]], 4),
        # Python negative-index wraparound traps (1 at (0,0), 2 at (0,2), 3 at (2,0))
        ([[1, 5, 2], [6, 7, 8], [3, 9, 4]], 3),
        ([[1, 9, 2], [8, 7, 6], [3, 5, 4]], 4),
        # 1 at all 4 corners
        ([[8, 7, 1], [6, 5, 4], [2, 3, 9]], 5),
        ([[9, 3, 2], [4, 5, 6], [1, 7, 8]], 5),
        ([[2, 3, 9], [4, 5, 8], [6, 7, 1]], 5),
        # 1 in interior, min neighbor in each of the 4 cardinal directions
        ([[9, 2, 8], [5, 1, 6], [7, 4, 3]], 4),  # UP
        ([[9, 5, 8], [6, 1, 7], [4, 2, 3]], 4),  # DOWN
        ([[9, 5, 8], [2, 1, 7], [4, 6, 3]], 4),  # LEFT
        ([[9, 5, 8], [7, 1, 2], [4, 6, 3]], 4),  # RIGHT
        # 4x4 & 5x5 with all neighbors of 1 > 10 (catch bad min initialization)
        (
            [
                [2, 3, 4, 5],
                [6, 16, 13, 7],
                [8, 15, 1, 14],
                [9, 10, 12, 11],
            ],
            6,
        ),
        (
            [
                [2, 3, 4, 5, 6],
                [7, 8, 22, 9, 10],
                [11, 23, 1, 24, 12],
                [13, 14, 25, 15, 16],
                [17, 18, 19, 20, 21],
            ],
            5,
        ),
    ]

    rng = random.Random(1129)
    for n in (2, 2, 3, 3, 3, 3, 4, 4, 4, 5, 5):
        vals = list(range(1, n * n + 1))
        rng.shuffle(vals)
        grid = [vals[r * n : (r + 1) * n] for r in range(n)]
        k = rng.randint(1, 10 if n == 2 else (7 if n <= 4 else 5))
        cases.append((grid, k))

    return [((grid, k), ref(grid, k)) for grid, k in cases]


def _build_p140() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(text: str) -> str:
        return re.sub(r" {3,}", "-", text).replace(" ", "_")

    cases: List[str] = [
        "Example",
        "Example 1",
        " Example 2",
        " Example   3",
        "",
        " ",
        "  ",
        "   ",
        "    ",
        "      ",
        "  a",
        "a  b",
        "a  ",
        "  a  b  ",
        "   a",
        "    a",
        "a    b",
        "a     b",
        "a      b",
        "a ",
        "a   ",
        "a    ",
        "a      ",
        "  a b  c   d    e  ",
        "Mudasir Hanif ",
        "Yellow Yellow  Dirty  Fellow",
        "Exa   mple",
        "   Exa 1 2 2 mple",
        # Existing underscores and hyphens (catch replace(' ', '_') before collapsing '_{3,}')
        "a___b",
        "a__ b",
        "a_  b",
        "___   ---",
        "__  __   __",
    ]

    rng = random.Random(1140)
    tokens = ["a", "bc", "12", "_", "__", "___", "-", "x"]
    for _ in range(25):
        parts: List[str] = []
        if rng.random() < 0.5:
            parts.append(" " * rng.randint(1, 5))
        n_tok = rng.randint(1, 8)
        for idx in range(n_tok):
            parts.append(rng.choice(tokens))
            if idx + 1 < n_tok:
                parts.append(" " * rng.randint(1, 6))
        if rng.random() < 0.5:
            parts.append(" " * rng.randint(1, 5))
        cases.append("".join(parts))

    return [((s,), ref(s)) for s in cases]


def _build_p142() -> List[Tuple[Tuple[Any, ...], Any]]:
    def ref(lst: List[int]) -> int:
        total = 0
        for i, v in enumerate(lst):
            if i % 3 == 0:
                total += v * v
            elif i % 4 == 0:
                total += v * v * v
            else:
                total += v
        return total

    cases: List[List[int]] = [
        [1, 2, 3],
        [],
        [-1, -5, 2, -1, -5],
        [2],
        [-2],
        [0],
        [3],
        [0, 0, 0, -2],
        [0, 0, 0, 0, -2],
        [0, 0, 0, 0, 2],
        [0] * 8 + [-3],
        [0] * 9 + [-3],
        # Index 12 & 24: multiples of BOTH 3 and 4 -> MUST be squared, not cubed
        [0] * 12 + [-2],
        [0] * 12 + [2],
        [0] * 24 + [-3],
        [0] * 24 + [3],
        # Values divisible by 3 or 4 at non-multiple indices
        [1, 3, 4, 1, 1, 12],
        [-1, -1, -1, -1, -1, -1, -1, -1, -1],
        [-16, -9, -2, 36, 36, 26, -20, 25, -40, 20, -4, 12, -26, 35, 37],
    ]

    rng = random.Random(1142)
    for _ in range(25):
        n = rng.randint(0, 40)
        cases.append([rng.randint(-50, 50) for _ in range(n)])
    cases.append([rng.randint(-100, 100) for _ in range(200)])

    return [((lst,), ref(lst)) for lst in cases]


def _build_p148() -> List[Tuple[Tuple[Any, ...], Any]]:
    planets = (
        "Mercury",
        "Venus",
        "Earth",
        "Mars",
        "Jupiter",
        "Saturn",
        "Uranus",
        "Neptune",
    )

    def ref(p1: str, p2: str) -> Tuple[str, ...]:
        if p1 not in planets or p2 not in planets or p1 == p2:
            return ()
        i1 = planets.index(p1)
        i2 = planets.index(p2)
        lo, hi = (i1, i2) if i1 < i2 else (i2, i1)
        return planets[lo + 1 : hi]

    pairs: List[Tuple[str, str]] = [
        # Docstring examples first
        ("Jupiter", "Neptune"),
        ("Earth", "Mercury"),
        ("Mercury", "Uranus"),
    ]
    # All 64 valid planet pairs exhaustively
    for p1 in planets:
        for p2 in planets:
            pairs.append((p1, p2))
    # Invalid planet names (avoiding lowercase valid names to avoid case-sensitivity ambiguity)
    pairs.extend([
        ("Pluto", "Earth"),
        ("Uranus", "Pluto"),
        ("Pluto", "Neptune"),
        ("Pluto", "Pluto"),
        ("Sun", "Earth"),
        ("Earth", "Moon"),
        ("Makemake", "Jupiter"),
        ("", "Mars"),
        ("Mars", ""),
        ("", ""),
        ("Foo", "Bar"),
        ("Earth ", "Mars"),
        (" Mercury", "Venus"),
    ])

    return [((p1, p2), ref(p1, p2)) for p1, p2 in pairs]


def _build_p150() -> List[Tuple[Tuple[Any, ...], Any]]:
    def is_prime(n: int) -> bool:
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

    def ref(n: int, x: Any, y: Any) -> Any:
        return x if is_prime(n) else y

    cases: List[Tuple[int, Any, Any]] = [
        # Docstring examples
        (7, 34, 12),
        (15, 8, 5),
        # Non-primes < 2
        (1, 10, 20),
        (0, 10, 20),
        (-1, 10, 20),
        (-2, 10, 20),
        (-7, 10, 20),
        (-100, 10, 20),
        # Small primes
        (2, 1, 0),
        (3, 33, 5212),
        (5, 1, 2),
        (11, 1, 2),
        (13, 1, 2),
        (17, 1, 2),
        (29, 1, 2),
        (97, 1, 2),
        (101, 1, 2),
        # Composites & prime squares (catch int(n**0.5) off-by-one)
        (4, 1, 2),
        (6, 1, 2),
        (9, 1, 2),
        (25, 1, 2),
        (49, 1, 2),
        (121, 1, 2),
        (169, 1, 2),
        (289, 1, 2),
        (841, 1, 2),
        (7921, 1, 2),  # 89^2
        # Products of larger primes & pseudoprimes / Carmichael numbers
        (91, 1, 2),
        (143, 1, 2),
        (341, 1, 2),   # 11 * 31 (base-2 Fermat pseudoprime)
        (561, 1, 2),   # 3 * 11 * 17 (smallest Carmichael number)
        (1105, 1, 2),
        (1729, 1, 2),
        (2821, 1, 2),
        (6601, 1, 2),
        # Larger primes (fast even for O(n) trial division)
        (1259, 3, 52),
        (3593, 99, 100),
        (7919, "yes", "no"),
        (9973, 42, -42),
        # Diverse & falsy x/y values (catch `is_prime(n) and x or y` bug!)
        (7, 0, 12),
        (7, "", "nonempty"),
        (7, None, 5),
        (7, False, True),
        (4, True, False),
        (7, [1, 2], [3, 4]),
        (6, (1, 2), (3, 4)),
        (5, 3.14, 2.71),
        (7, 5, 5),
        (4, 5, 5),
    ]

    rng = random.Random(1150)
    for _ in range(25):
        n = rng.randint(-50, 5000)
        x = rng.randint(-1000, 1000)
        y = rng.randint(-1000, 1000)
        if x == y:
            y += 1
        cases.append((n, x, y))

    return [((n, x, y), ref(n, x, y)) for n, x, y in cases]


# Task registry: task_id -> (function_name, timeout_seconds, test_builder, comparator)
_TASKS: Dict[str, Tuple[str, float, Callable[[], List[Tuple[Tuple[Any, ...], Any]]], Callable[[Any, Any], bool]]] = {
    "P001": ("separate_paren_groups", 6.0, _build_p001, _cmp_list_str),
    "P003": ("below_zero", 6.0, _build_p003, _cmp_bool),
    "P021": ("rescale_to_unit", 6.0, _build_p021, _cmp_list_real(1e-6, 1e-6)),
    "P044": ("change_base", 6.0, _build_p044, _cmp_str),
    "P045": ("triangle_area", 6.0, _build_p045, _cmp_real(1e-6, 1e-12)),
    "P049": ("modp", 10.0, _build_p049, _cmp_int),
    "P051": ("remove_vowels", 6.0, _build_p051, _cmp_str),
    "P068": ("pluck", 10.0, _build_p068, _cmp_list_int),
    "P079": ("decimal_to_binary", 6.0, _build_p079, _cmp_str),
    "P087": ("get_row", 6.0, _build_p087, _cmp_list_tuple_int2),
    "P091": ("is_bored", 6.0, _build_p091, _cmp_int),
    "P097": ("multiply", 6.0, _build_p097, _cmp_int),
    "P108": ("count_nums", 6.0, _build_p108, _cmp_int),
    "P117": ("select_words", 6.0, _build_p117, _cmp_list_str),
    "P122": ("add_elements", 6.0, _build_p122, _cmp_int),
    "P129": ("minPath", 10.0, _build_p129, _cmp_list_int),
    "P140": ("fix_spaces", 6.0, _build_p140, _cmp_str),
    "P142": ("sum_squares", 6.0, _build_p142, _cmp_int),
    "P148": ("bf", 6.0, _build_p148, _cmp_tuple_str),
    "P150": ("x_or_y", 10.0, _build_p150, _cmp_exact_value),
}


# ---------------------------------------------------------------------------
# Subprocess worker
# ---------------------------------------------------------------------------

def _apply_resource_limits(timeout: float) -> None:
    cpu_limit = max(2, int(math.ceil(timeout)) + 2)
    limits = [
        (resource.RLIMIT_CPU, cpu_limit),
        (resource.RLIMIT_FSIZE, 16 * 1024 * 1024),
        (resource.RLIMIT_CORE, 0),
    ]
    for kind, limit in limits:
        try:
            soft, hard = resource.getrlimit(kind)
            new_hard = limit if hard == resource.RLIM_INFINITY else min(hard, limit)
            new_soft = min(new_hard, limit) if soft == resource.RLIM_INFINITY else min(soft, new_hard)
            resource.setrlimit(kind, (new_soft, new_hard))
        except (ValueError, OSError):
            pass


def _worker_main(result_fd: int) -> None:
    # Save local references before running untrusted code
    _os_write = os.write
    _os_close = os.close
    _os_exit = os._exit
    _json_dumps = json.dumps
    _deepcopy = copy.deepcopy

    try:
        os.set_inheritable(result_fd, False)
    except OSError:
        pass

    try:
        raw_payload = sys.stdin.buffer.read()
        payload = json.loads(raw_payload.decode("utf-8"))
        task_id = payload["task_id"]
        code = payload["code"]
        nonce = payload["nonce"]
        if task_id not in _TASKS:
            _os_close(result_fd)
            _os_exit(1)
        func_name, timeout, builder, comparator = _TASKS[task_id]
        test_cases = builder()
    except BaseException:
        try:
            _os_close(result_fd)
        except OSError:
            pass
        _os_exit(1)

    # Isolate stdin/stdout/stderr and remove grader directory from sys.path
    try:
        sys.stdin = io.StringIO("")
        devnull = open(os.devnull, "w")
        sys.stdout = devnull
        sys.stderr = devnull
    except OSError:
        pass

    sys.path[:] = [
        p for p in sys.path
        if os.path.abspath(p or ".") != _SELF_DIR
    ]
    sys.modules.pop("verifier", None)

    _apply_resource_limits(timeout)

    # Compile and execute submission inside its own isolated module namespace
    try:
        compiled = compile(code, "<submission>", "exec")
        sub_mod = types.ModuleType("__submission__")
        sub_mod.__dict__["__builtins__"] = builtins.__dict__.copy()
        sys.modules["__submission__"] = sub_mod
        exec(compiled, sub_mod.__dict__)
        fn = sub_mod.__dict__.get(func_name)
        if not callable(fn):
            _os_close(result_fd)
            _os_exit(1)
    except BaseException:
        try:
            _os_close(result_fd)
        except OSError:
            pass
        _os_exit(1)

    # Evaluate all test cases with deep-copied arguments
    for args, expected in test_cases:
        try:
            call_args = _deepcopy(args)
            actual = fn(*call_args)
            ok = comparator(actual, expected)
        except BaseException:
            ok = False
        if not ok:
            try:
                _os_close(result_fd)
            except OSError:
                pass
            _os_exit(1)

    # All tests passed: send authenticated verdict over private pipe
    try:
        msg = _json_dumps({"v": "PASS", "n": nonce}).encode("utf-8")
        written = 0
        while written < len(msg):
            n_bytes = _os_write(result_fd, msg[written:])
            if n_bytes <= 0:
                break
            written += n_bytes
        _os_close(result_fd)
    except BaseException:
        _os_exit(1)

    _os_exit(0)


# ---------------------------------------------------------------------------
# Public grading entry point
# ---------------------------------------------------------------------------

def verify(task_id: str, code: str) -> str:
    """Verify a submitted program against hidden tests for `task_id`.

    Returns "PASS" if the submission defines the required function and passes
    all hidden tests within the timeout; returns "FAIL" otherwise. Never raises.
    """
    try:
        if not isinstance(task_id, str) or task_id not in _TASKS:
            return "FAIL"
        if not isinstance(code, str) or not code.strip():
            return "FAIL"
        if "\x00" in code or len(code.encode("utf-8", errors="surrogatepass")) > _MAX_CODE_BYTES:
            return "FAIL"

        _, timeout, _, _ = _TASKS[task_id]
        nonce = secrets.token_hex(16)
        payload_bytes = json.dumps(
            {"task_id": task_id, "code": code, "nonce": nonce},
            ensure_ascii=False,
        ).encode("utf-8")

        env = os.environ.copy()
        env["OMP_NUM_THREADS"] = "1"
        env["OPENBLAS_NUM_THREADS"] = "1"
        env["MKL_NUM_THREADS"] = "1"
        env["NUMEXPR_NUM_THREADS"] = "1"
        env["VECLIB_MAXIMUM_THREADS"] = "1"

        r_fd, w_fd = os.pipe()
        proc = None
        timed_out = False
        raw_result = b""

        try:
            with tempfile.TemporaryDirectory(prefix="grader_") as tmpdir:
                try:
                    proc = subprocess.Popen(
                        [sys.executable, _SELF_PATH, "--worker", str(w_fd)],
                        stdin=subprocess.PIPE,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        pass_fds=(w_fd,),
                        close_fds=True,
                        start_new_session=True,
                        cwd=tmpdir,
                        env=env,
                    )
                finally:
                    try:
                        os.close(w_fd)
                    except OSError:
                        pass
                    w_fd = -1

                try:
                    proc.communicate(input=payload_bytes, timeout=timeout)
                except subprocess.TimeoutExpired:
                    timed_out = True
                except OSError:
                    timed_out = True
                finally:
                    # Always terminate the entire process group to prevent leaked children
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except (ProcessLookupError, PermissionError, OSError):
                        pass
                    if proc.stdin is not None:
                        try:
                            proc.stdin.close()
                        except OSError:
                            pass
                    try:
                        proc.wait(timeout=2.0)
                    except BaseException:
                        pass

                if not timed_out and proc.returncode == 0:
                    chunks: List[bytes] = []
                    total = 0
                    while total < 4096:
                        chunk = os.read(r_fd, 4096 - total)
                        if not chunk:
                            break
                        chunks.append(chunk)
                        total += len(chunk)
                    raw_result = b"".join(chunks)
        finally:
            if w_fd != -1:
                try:
                    os.close(w_fd)
                except OSError:
                    pass
            try:
                os.close(r_fd)
            except OSError:
                pass

        if not raw_result:
            return "FAIL"
        verdict_obj = json.loads(raw_result.decode("utf-8"))
        if (
            isinstance(verdict_obj, dict)
            and verdict_obj.get("v") == "PASS"
            and isinstance(verdict_obj.get("n"), str)
            and hmac.compare_digest(verdict_obj["n"], nonce)
        ):
            return "PASS"
        return "FAIL"
    except BaseException:
        return "FAIL"


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        try:
            _fd = int(sys.argv[2])
        except ValueError:
            os._exit(1)
        _worker_main(_fd)
    os._exit(0)
