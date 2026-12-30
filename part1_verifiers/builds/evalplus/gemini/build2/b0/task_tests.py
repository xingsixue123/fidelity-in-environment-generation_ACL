"""Task specifications, reference oracles, comparators, and test suites.

Pure Python standard library only (compatible with Python 3.10+ / 3.12).
All randomized tests use fixed deterministic seeds so grading is reproducible.
"""

from __future__ import annotations

import math
import random
import re
import sys
from typing import Any, Callable, Dict, List, Tuple


# ---------------------------------------------------------------------------
# Strict, numpy-safe type and value comparators (rejects custom subclasses)
# ---------------------------------------------------------------------------

_NP_INT_NAMES = frozenset({
    "int8", "int16", "int32", "int64", "intp", "intc", "int_", "longlong",
    "uint8", "uint16", "uint32", "uint64", "uintp", "uintc", "uint", "ulonglong",
})
_NP_FLOAT_NAMES = frozenset({
    "float16", "float32", "float64", "float128", "float_", "longdouble",
})


def _is_real_np_scalar(val: Any, allowed_names: frozenset) -> bool:
    t = type(val)
    if t.__module__ != "numpy" or t.__name__ not in allowed_names:
        return False
    np_mod = sys.modules.get("numpy")
    return np_mod is not None and getattr(np_mod, t.__name__, None) is t


def _is_np_bool(val: Any) -> bool:
    return _is_real_np_scalar(val, frozenset({"bool_"}))


def _is_np_int(val: Any) -> bool:
    return _is_real_np_scalar(val, _NP_INT_NAMES)


def _is_np_float(val: Any) -> bool:
    return _is_real_np_scalar(val, _NP_FLOAT_NAMES)


def _is_bool_like(val: Any) -> bool:
    return type(val) is bool or _is_np_bool(val)


def _is_int_like(val: Any) -> bool:
    return type(val) is int or _is_np_int(val)


def _is_real_like(val: Any) -> bool:
    t = type(val)
    return t is int or t is float or _is_np_int(val) or _is_np_float(val)


def cmp_bool(actual: Any, expected: bool) -> bool:
    return _is_bool_like(actual) and bool(actual) is expected


def cmp_int(actual: Any, expected: int) -> bool:
    return _is_int_like(actual) and int(actual) == expected


def cmp_str(actual: Any, expected: str) -> bool:
    return type(actual) is str and actual == expected


_math_isfinite = math.isfinite
_math_isclose = math.isclose


def cmp_float_close(rel_tol: float = 1e-6, abs_tol: float = 1e-6) -> Callable[[Any, float], bool]:
    def _cmp(actual: Any, expected: float) -> bool:
        if not _is_real_like(actual):
            return False
        try:
            v = float(actual)
        except (TypeError, ValueError, OverflowError):
            return False
        if not _math_isfinite(v):
            return False
        return _math_isclose(v, expected, rel_tol=rel_tol, abs_tol=abs_tol)
    return _cmp


def cmp_list_str(actual: Any, expected: List[str]) -> bool:
    if type(actual) is not list or len(actual) != len(expected):
        return False
    return all(type(a) is str and a == e for a, e in zip(actual, expected))


def cmp_list_int(actual: Any, expected: List[int]) -> bool:
    if type(actual) is not list or len(actual) != len(expected):
        return False
    return all(_is_int_like(a) and int(a) == e for a, e in zip(actual, expected))


def cmp_list_float(rel_tol: float = 1e-6, abs_tol: float = 1e-6) -> Callable[[Any, List[float]], bool]:
    elem_cmp = cmp_float_close(rel_tol=rel_tol, abs_tol=abs_tol)

    def _cmp(actual: Any, expected: List[float]) -> bool:
        if type(actual) is not list or len(actual) != len(expected):
            return False
        return all(elem_cmp(a, e) for a, e in zip(actual, expected))
    return _cmp


def cmp_list_tuple_int2(actual: Any, expected: List[Tuple[int, int]]) -> bool:
    if type(actual) is not list or len(actual) != len(expected):
        return False
    for a, e in zip(actual, expected):
        if type(a) is not tuple or len(a) != 2:
            return False
        if not (_is_int_like(a[0]) and _is_int_like(a[1])):
            return False
        if int(a[0]) != e[0] or int(a[1]) != e[1]:
            return False
    return True


def cmp_tuple_str(actual: Any, expected: Tuple[str, ...]) -> bool:
    if type(actual) is not tuple or len(actual) != len(expected):
        return False
    return all(type(a) is str and a == e for a, e in zip(actual, expected))


def cmp_exact_value(actual: Any, expected: Any) -> bool:
    """Compare arbitrary returned values preserving exact identity/type semantics."""
    if expected is None:
        return actual is None
    if type(expected) is bool:
        return _is_bool_like(actual) and bool(actual) is expected
    if type(expected) is int:
        return _is_int_like(actual) and int(actual) == expected
    if type(expected) is float:
        return (type(actual) is float or _is_np_float(actual)) and float(actual) == expected
    return type(actual) is type(expected) and actual == expected


# ---------------------------------------------------------------------------
# Reference oracles and test generators per task
# ---------------------------------------------------------------------------

def _ref_p001(paren_string: str) -> List[str]:
    result: List[str] = []
    current: List[str] = []
    depth = 0
    for ch in paren_string:
        if ch == "(":
            depth += 1
            current.append(ch)
        elif ch == ")":
            depth -= 1
            current.append(ch)
            if depth == 0:
                result.append("".join(current))
                current = []
    return result


def _gen_balanced_group(rng: random.Random, max_pairs: int) -> str:
    n_pairs = rng.randint(1, max_pairs)
    opened = 0
    closed = 0
    chars: List[str] = []
    while opened < n_pairs or closed < n_pairs:
        if opened == n_pairs:
            chars.append(")")
            closed += 1
        elif opened == closed:
            # Must stay inside single top-level group until the very end
            chars.append("(")
            opened += 1
        else:
            # Avoid closing down to depth 0 before all pairs are opened
            if opened - closed == 1 and opened < n_pairs:
                chars.append("(")
                opened += 1
            elif rng.random() < 0.5:
                chars.append("(")
                opened += 1
            else:
                chars.append(")")
                closed += 1
    return "".join(chars)


def _tests_p001() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs = [
        "( ) (( )) (( )( ))",
        "",
        "   ",
        "()",
        "  ( )  ",
        "()()()",
        "((()))",
        "(()())",
        "(()()) ((())) () ((())()())",
        "() (()) ((())) (((())))",
        "(()(())((())))",
        "( ) (( )) (( )( ))",
        "  ( ( ) )   ( )  ( ( ( ) ) )  ",
        "(" * 25 + ")" * 25,
        " ".join("(" * 15 + ")" * 15),
        "() " * 40,
        "(())(()())((()()))(()(()))",
    ]
    rng = random.Random(1001)
    for _ in range(50):
        n_groups = rng.randint(1, 12)
        groups = [_gen_balanced_group(rng, max_pairs=rng.randint(1, 12)) for _ in range(n_groups)]
        parts: List[str] = []
        if rng.random() < 0.4:
            parts.append(" " * rng.randint(1, 3))
        for idx, g in enumerate(groups):
            for ch in g:
                parts.append(ch)
                if rng.random() < 0.35:
                    parts.append(" " * rng.randint(1, 2))
            if idx + 1 < len(groups) and rng.random() < 0.7:
                parts.append(" " * rng.randint(1, 3))
        if rng.random() < 0.4:
            parts.append(" " * rng.randint(1, 3))
        inputs.append("".join(parts))
    return [((s,), _ref_p001(s)) for s in inputs]


def _ref_p003(operations: List[int]) -> bool:
    balance = 0
    for op in operations:
        balance += op
        if balance < 0:
            return True
    return False


def _tests_p003() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs = [
        [1, 2, 3],
        [1, 2, -4, 5],
        [],
        [0],
        [0, 0, 0],
        [-1],
        [1],
        [1, -1],
        [1, -1, 0, 2, -2, 3, -3],
        [1, -1, -1],
        [1, 2, -3, 1, 2, -3],
        [1, 2, -3, 1, 2, -4],
        [1, 2, -4, 5, 6],
        [-1, 1000],
        [10, -5, -5, -1, 100],
        [1, -2, 2, -2, 5, -5, 4, -4],
        [1, -1, 2, -2, 5, -5, 4, -4],
        [1, -1, 2, -2, 5, -5, 4, -5],
        [10**18, -10**18],
        [10**18, -10**18 - 1, 10**18],
        [1, -1] * 250,
        [1, -1] * 249 + [0, -1],
        [1, -1] * 125 + [-1, 1000] + [1, -1] * 120,
    ]
    rng = random.Random(1003)
    for i in range(60):
        n = rng.randint(1, 80)
        if i % 3 == 0:
            # Construct non-negative walk touching zero often
            bal = 0
            ops: List[int] = []
            for _ in range(n):
                if bal == 0:
                    step = rng.randint(0, 10)
                else:
                    step = rng.randint(-bal, 10)
                bal += step
                ops.append(step)
            inputs.append(ops)
        elif i % 3 == 1:
            # Construct walk that dips below zero once then recovers strongly
            bal = 0
            ops = []
            dip_pos = rng.randint(0, n - 1)
            for j in range(n):
                if j == dip_pos:
                    step = -(bal + rng.randint(1, 5))
                elif j == dip_pos + 1:
                    step = rng.randint(50, 200)
                else:
                    step = rng.randint(-bal, 10) if bal > 0 else rng.randint(0, 10)
                bal += step
                ops.append(step)
            inputs.append(ops)
        else:
            inputs.append([rng.randint(-15, 16) for _ in range(n)])
    return [((ops,), _ref_p003(ops)) for ops in inputs]


def _ref_p021(numbers_list: List[float]) -> List[float]:
    mn = min(numbers_list)
    mx = max(numbers_list)
    span = mx - mn
    return [(x - mn) / span for x in numbers_list]


def _tests_p021() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [5.0, 4.0, 3.0, 2.0, 1.0],
        [2.0, 49.9],
        [100.0, 49.9],
        [2.0, 1.0, 5.0, 3.0, 4.0],
        [12.0, 11.0, 15.0, 13.0, 14.0],
        [-5.0, -3.0, -1.0],
        [-10.0, 0.0, 10.0],
        [0.0, 0.0, 1.0, 1.0],
        [5.0, 5.0, 2.0, 5.0, 2.0],
        [1.0, 2.0, 4.0],
        [0.001, 0.002, 0.005],
        [1e5, 2e5, 3e5],
        [-1e4, -5e3, 0.0, 5e3, 1e4],
        [0.1, 0.2, 0.3],
        [-3.5, -3.5, -1.25, -2.0],
        [0.0, 1e-4, 2e-4],
    ]
    rng = random.Random(1021)
    for i in range(50):
        n = rng.randint(2, 40)
        mode = i % 4
        if mode == 0:
            arr = [rng.uniform(0.0, 100.0) for _ in range(n)]
        elif mode == 1:
            arr = [rng.uniform(-100.0, -1.0) for _ in range(n)]
        elif mode == 2:
            arr = [rng.uniform(-1000.0, 1000.0) for _ in range(n)]
        else:
            vals = [rng.uniform(-50.0, 50.0) for _ in range(rng.randint(2, 5))]
            arr = [rng.choice(vals) for _ in range(n)]
        if max(arr) - min(arr) < 1e-4:
            arr[-1] = arr[0] + 1.0
        inputs.append(arr)
    return [((arr,), _ref_p021(arr)) for arr in inputs]


def _ref_p044(x: int, base: int) -> str:
    if x == 0:
        return "0"
    digits: List[str] = []
    n = x
    while n > 0:
        n, rem = divmod(n, base)
        digits.append(str(rem))
    return "".join(reversed(digits))


def _tests_p044() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[int, int]] = [
        (8, 3),
        (8, 2),
        (7, 2),
        (9, 3),
        (234, 2),
        (16, 2),
        (6, 2),
        (10, 3),
        (11, 3),
        (19, 4),
        (123, 7),
        (10**9, 2),
        (10**9, 3),
        (10**12, 7),
        (9**14 - 1, 9),
        (2**40 + 12345, 2),
    ]
    for b in range(2, 10):
        inputs.append((0, b))
        inputs.append((1, b))
        inputs.append((b - 1, b))
        inputs.append((b, b))
        inputs.append((b + 1, b))
        inputs.append((b * b, b))
        inputs.append((b * b - 1, b))
        inputs.append((b**4 + b * 2 + 1, b))
    rng = random.Random(1044)
    for _ in range(55):
        b = rng.randint(2, 9)
        mag = rng.choice([10, 100, 10**4, 10**8, 10**12])
        x = rng.randint(0, mag)
        inputs.append((x, b))
    return [((x, b), _ref_p044(x, b)) for x, b in inputs]


def _ref_p045(a: float, h: float) -> float:
    return (a * h) / 2.0


def _tests_p045() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[Any, Any]] = [
        (5, 3),
        (1, 1),
        (1, 2),
        (2, 2),
        (10, 8),
        (7, 3),
        (2.5, 4.0),
        (3.5, 2.5),
        (0.1, 0.2),
        (0.001, 0.003),
        (123.45, 67.89),
        (5, 2.4),
        (3.2, 5),
        (10000, 10001),
        (1e6, 3.5),
    ]
    rng = random.Random(1045)
    for i in range(50):
        if i % 3 == 0:
            a = rng.randint(1, 10000)
            h = rng.randint(1, 10000)
        elif i % 3 == 1:
            a = rng.uniform(0.01, 1000.0)
            h = rng.uniform(0.01, 1000.0)
        else:
            a = rng.randint(1, 1000)
            h = rng.uniform(0.01, 1000.0)
        inputs.append((a, h))
    return [((a, h), _ref_p045(a, h)) for a, h in inputs]


def _ref_p049(n: int, p: int) -> int:
    return pow(2, n, p)


def _tests_p049() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[int, int]] = [
        (3, 5),
        (1101, 101),
        (0, 101),
        (3, 11),
        (100, 101),
        (30, 5),
        (31, 5),
        # p = 1 edge cases
        (0, 1),
        (1, 1),
        (5, 1),
        (1000, 1),
        # p = 2 edge cases (kills Fermat's Little Theorem assumptions)
        (0, 2),
        (1, 2),
        (2, 2),
        (3, 2),
        (100, 2),
        # Composite moduli
        (10, 4),
        (10, 6),
        (10, 9),
        (10, 10),
        (100, 12),
        (100, 15),
        (500, 21),
        (1000, 100),
        (1234, 1000),
        (2000, 99),
        (7, 15),
        (8, 16),
        # n = 0 and n = 1
        (0, 3),
        (0, 5),
        (0, 1000000),
        (1, 3),
        (1, 5),
        (1, 2),
        # Past float overflow (2**1024) and 64-bit overflow, still fast for O(n) loop
        (1024, 1000000007),
        (2048, 997),
        (10000, 10007),
        (30000, 65537),
        (50000, 1000000007),
        (50000, 1000),
    ]
    rng = random.Random(1049)
    for _ in range(50):
        n = rng.randint(0, 3000)
        p = rng.choice([
            rng.randint(1, 20),
            rng.randint(21, 500),
            rng.randint(501, 1000000),
        ])
        inputs.append((n, p))
    return [((n, p), _ref_p049(n, p)) for n, p in inputs]


def _ref_p051(text: str) -> str:
    return "".join(ch for ch in text if ch not in "aeiouAEIOU")


def _tests_p051() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs = [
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
        "aeiouAEIOU",
        "a", "e", "i", "o", "u", "A", "E", "I", "O", "U",
        "y", "Y", "rhythm", "RHYTHM",
        "bcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ",
        "0123456789 !@#$%^&*()_+-=[]{}|;:'\",.<>?/\n\t",
        "The Quick Brown Fox Jumps Over The Lazy Dog!",
        "aEbIcOdUfAgEhIjOkUl",
        "AhelloU",
        "Hello\nWorld\tOpenAI\r\nTest",
        "aBcDeFgHiJkLmNoPqRsTuVwXyZ" * 50,
    ]
    rng = random.Random(1051)
    alphabet = (
        "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        "0123456789 .,!?-_\n\t"
    )
    for _ in range(45):
        length = rng.randint(0, 150)
        inputs.append("".join(rng.choice(alphabet) for _ in range(length)))
    return [((s,), _ref_p051(s)) for s in inputs]


def _ref_p068(arr: List[int]) -> List[int]:
    best_val = None
    best_idx = -1
    for idx, val in enumerate(arr):
        if val % 2 == 0 and (best_val is None or val < best_val):
            best_val = val
            best_idx = idx
    return [] if best_val is None else [best_val, best_idx]


def _tests_p068() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs = [
        [4, 2, 3],
        [1, 2, 3],
        [],
        [5, 0, 3, 0, 4, 2],
        [1, 2, 3, 0, 5, 3],
        [5, 4, 8, 4, 8],
        [7, 6, 7, 1],
        [7, 9, 7, 1],
        [1],
        [0],
        [2],
        [100],
        [0, 0, 0],
        [2, 0],
        [4, 2, 2, 2],
        [6, 8, 4],
        [1, 3, 5, 7, 2],
        [2, 1, 3, 5, 7],
        [10**9 + 1, 10**9, 10**9 + 2],
        [10**9 + 4, 10**9 + 2, 10**9 + 2],
        # Constraint boundary len = 10000
        [1] * 10000,
        [3] * 9999 + [100],
        [5] * 5000 + [0] + [2] * 4998 + [0],
    ]
    rng = random.Random(1068)
    for i in range(50):
        n = rng.randint(0, 400)
        if i % 5 == 0:
            arr = [rng.randint(0, 500) * 2 + 1 for _ in range(n)]
        elif i % 5 == 1:
            arr = [rng.choice([0, 1, 2, 3, 4, 5]) for _ in range(n)]
        else:
            hi = rng.choice([20, 1000, 10**9])
            arr = [rng.randint(0, hi) for _ in range(n)]
        inputs.append(arr)
    return [((arr,), _ref_p068(arr)) for arr in inputs]


def _ref_p079(decimal: int) -> str:
    return f"db{decimal:b}db"


def _tests_p079() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs = [
        0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16,
        31, 32, 33, 63, 64, 103, 127, 128, 255, 256, 511, 512,
        1023, 1024, 2**16 - 1, 2**16, 2**20 + 123, 2**31 - 1, 2**32,
        2**50 - 1, 2**50, 10**12,
    ]
    rng = random.Random(1079)
    for _ in range(45):
        hi = rng.choice([100, 10**5, 10**10, 10**15])
        inputs.append(rng.randint(0, hi))
    return [((d,), _ref_p079(d)) for d in inputs]


def _ref_p087(lst: List[List[int]], x: int) -> List[Tuple[int, int]]:
    coords: List[Tuple[int, int]] = []
    for r, row in enumerate(lst):
        for c in range(len(row) - 1, -1, -1):
            if row[c] == x:
                coords.append((r, c))
    return coords


def _tests_p087() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[List[List[int]], int]] = [
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([], 1),
        ([[], [1], [1, 2, 3]], 3),
        ([[], [], []], 1),
        ([[1]], 1),
        ([[1]], 2),
        ([[0, 0, 0]], 0),
        ([[-5, 1, -5], [], [-5]], -5),
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6], [1, 1, 3, 4, 5, 6], [1, 2, 1, 4, 5, 6],
          [1, 2, 3, 1, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        # Multi-digit row and column indices (catches lexicographic/string sorting)
        ([[7 if c in (0, 2, 10, 14) else 0 for c in range(15)] for _ in range(15)], 7),
        ([[1, 2], [3, 4, 5], [6]], 99),
    ]
    rng = random.Random(1087)
    for _ in range(55):
        n_rows = rng.randint(0, 20)
        lo, hi = rng.choice([(-5, 5), (0, 10), (-100, 100)])
        grid = [[rng.randint(lo, hi) for _ in range(rng.randint(0, 20))] for _ in range(n_rows)]
        x = rng.randint(lo, hi)
        inputs.append((grid, x))
    return [((lst, x), _ref_p087(lst, x)) for lst, x in inputs]


def _ref_p091(s: str) -> int:
    sentences = re.split(r"[.?!]", s)
    count = 0
    for sent in sentences:
        words = sent.strip().split()
        if words and words[0] == "I":
            count += 1
    return count


def _ref_p091_alt(s: str) -> int:
    sentences = re.split(r"[.?!]\s*", s)
    return sum(sent[0:2] == "I " for sent in sentences)


def _tests_p091() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs = [
        "Hello world",
        "The sky is blue. The sun is shining. I love this weather",
        "",
        "I am bored",
        "I am bored.",
        "I am here! I am there? I am everywhere.",
        "Is the sky blue? In the morning! Ice is cold.",
        "i am bored. i think so! i really do?",
        "II am not a word. I am a word.",
        "You and I are friends. Do you think I am bored?",
        "Who am I? Not I.",
        "Well, I think so; I really do: I mean it.",
        "Hello.I am here!I think so?I know it.",
        "Hello.  I am here!   I know.",
        "What?! I am here... I guess so!!!",
        "I love it. You love it. I love it again.",
        "I   have extra spaces.",
        "I love It !",
        "bIt",
        "I feel good today. I will be productive. will kill It",
        "You and I are going for a walk",
    ]
    rng = random.Random(1091)
    first_words = ["I", "I", "Is", "In", "i", "II", "The", "We", "He", "You", "It", "Ice", "Into"]
    body_words = ["am", "is", "are", "was", "bored", "happy", "I", "very", "today", "weather", "nice", "sun", "blue"]
    delims = [".", "?", "!"]
    for _ in range(50):
        n_sent = rng.randint(1, 12)
        parts: List[str] = []
        for idx in range(n_sent):
            w0 = rng.choice(first_words)
            rest = [rng.choice(body_words) for _ in range(rng.randint(1, 6))]
            parts.append(" ".join([w0] + rest))
            if idx + 1 < n_sent:
                d = rng.choice(delims)
                if rng.random() < 0.15:
                    d += rng.choice(delims)
                sp = " " * rng.choice([0, 1, 1, 1, 2])
                parts.append(d + sp)
            elif rng.random() < 0.6:
                parts.append(rng.choice(delims))
        s = "".join(parts)
        assert _ref_p091(s) == _ref_p091_alt(s)
        inputs.append(s)
    # Sanity-check every handcrafted case too
    for s in inputs:
        assert _ref_p091(s) == _ref_p091_alt(s), f"Ambiguous P091 case: {s!r}"
    return [((s,), _ref_p091(s)) for s in inputs]


def _ref_p097(a: int, b: int) -> int:
    return (abs(a) % 10) * (abs(b) % 10)


def _tests_p097() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[int, int]] = [
        (148, 412),
        (19, 28),
        (2020, 1851),
        (14, -15),
        (76, 67),
        (17, 27),
        (0, 1),
        (0, 0),
        (0, -9),
        (10, 20),
        (-10, -20),
        # Non-5 negative unit digits (kills naive `(a % 10) * (b % 10)`)
        (14, -12),
        (-14, 12),
        (-14, -12),
        (-1, 9),
        (-1, -1),
        (-19, 13),
        (-17, -18),
        (76, -67),
        (-13, -14),
        (10**30 + 7, -(10**30 + 9)),
        (-(10**30 + 3), -(10**30 + 8)),
    ]
    # Cover every digit pair (0..9, 0..9) with varied signs and magnitudes
    rng = random.Random(1097)
    for d1 in range(10):
        for d2 in range(10):
            s1 = rng.choice([-1, 1])
            s2 = rng.choice([-1, 1])
            a = s1 * (rng.randint(0, 50) * 10 + d1)
            b = s2 * (rng.randint(0, 50) * 10 + d2)
            inputs.append((a, b))
    return [((a, b), _ref_p097(a, b)) for a, b in inputs]


def _ref_p108(arr: List[int]) -> int:
    count = 0
    for n in arr:
        if n == 0:
            continue
        digits = [int(ch) for ch in str(abs(n))]
        if n < 0:
            digits[0] = -digits[0]
        if sum(digits) > 0:
            count += 1
    return count


def _tests_p108() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs = [
        [],
        [-1, 11, -11],
        [1, 1, 2],
        [0],
        [0, 0, 0],
        [-1, -2, -9],
        [-11, -22, -33, -101, -211, -990],
        [-12],
        [-21],
        [-123],
        [-321],
        [-421],
        [-102],
        [-201],
        [-100],
        [100],
        [-999],
        [-9111111111],
        [-91111111111],
        [-1, -2, 0],
        [1, 1, 2, -2, 3, 4, 5],
        [1, 6, 9, -6, 0, 1, 5],
        [1, 100, 98, -7, 1, -1],
        [12, 23, 34, -45, -56, 0],
        [1],
        [-19, -91, -18, -81, -10, -29, -92],
    ]
    rng = random.Random(1108)
    for _ in range(55):
        n = rng.randint(0, 80)
        arr = [
            rng.choice([
                0,
                rng.randint(-9, 9),
                rng.randint(-99, 99),
                rng.randint(-9999, 9999),
                rng.randint(-10**9, 10**9),
            ])
            for _ in range(n)
        ]
        inputs.append(arr)
    return [((arr,), _ref_p108(arr)) for arr in inputs]


def _ref_p117(s: str, n: int) -> List[str]:
    if not s:
        return []
    vowels = set("aeiouAEIOU")
    return [w for w in s.split() if sum(1 for ch in w if ch not in vowels) == n]


def _tests_p117() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[str, int]] = [
        ("Mary had a little lamb", 4),
        ("Mary had a little lamb", 3),
        ("simple white space", 2),
        ("Hello world", 4),
        ("Uncle sam", 3),
        ("", 4),
        ("", 0),
        ("", 1),
        ("Mary had a little lamb", 0),
        ("a e i o u A E I O U", 0),
        ("a e i o u A E I O U", 1),
        ("bcdfg", 0),
        ("fly by sky rhythm MYTH try", 3),
        ("MYTH", 4),
        ("rhythm", 6),
        ("yellow yacht", 4),
        ("AEIOU BCDF aeiou bcdf", 4),
        ("Uncle SAM Orange Apple", 3),
        ("cat dog cat bat dog", 2),
        ("b", 1),
        ("a", 1),
        ("b", 2),
        ("hello world", 10),
        ("a b c d e f", 1),
        ("a b c d e f", 0),
    ]
    rng = random.Random(1117)
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for _ in range(50):
        n_words = rng.randint(1, 20)
        words = [
            "".join(rng.choice(letters) for _ in range(rng.randint(1, 10)))
            for _ in range(n_words)
        ]
        s = " ".join(words)
        n = rng.randint(0, 7)
        inputs.append((s, n))
    return [((s, n), _ref_p117(s, n)) for s, n in inputs]


def _ref_p122(arr: List[int], k: int) -> int:
    return sum(x for x in arr[:k] if -99 <= x <= 99)


def _tests_p122() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[List[int], int]] = [
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
        ([1, -2, -3, 41, 57, 76, 87, 88, 99], 3),
        ([111, 121, 3, 4000, 5, 6], 2),
        ([11, 21, 3, 90, 5, 6, 7, 8, 9], 4),
        ([1], 1),
        ([99], 1),
        ([100], 1),
        ([-99], 1),
        ([-100], 1),
        ([0], 1),
        ([99, 100, -99, -100, 10, -10, 9, -9, 0, 1, -1], 11),
        # Negative 2-digit numbers (catches `len(str(x)) <= 2` bug)
        ([-12, 3, 100], 2),
        ([-99, -10, -100, -500, 50], 5),
        # Negative 3+ digit numbers (catches `x < 100` bug)
        ([-100, -999, -1000, 5], 4),
        # Elements after k that qualify (catches ignoring k / off-by-one)
        ([100, 200, 5, 6, 7], 2),
        ([10, 20, 30, 40], 2),
        ([10, 20, 30, 40], 3),
        ([10, 20, 30, 40], 4),
        ([10, -10, 100, -100] * 25, 100),
        ([10, -10, 100, -100] * 25, 50),
    ]
    rng = random.Random(1122)
    boundary_pool = [-1000, -101, -100, -99, -50, -10, -9, -1, 0, 1, 9, 10, 50, 99, 100, 101, 1000]
    for _ in range(60):
        n = rng.randint(1, 100)
        k = rng.randint(1, n)
        arr = [
            rng.choice(boundary_pool) if rng.random() < 0.4 else rng.randint(-10000, 10000)
            for _ in range(n)
        ]
        inputs.append((arr, k))
    return [((arr, k), _ref_p122(arr, k)) for arr, k in inputs]


def _ref_p129(grid: List[List[int]], k: int) -> List[int]:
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


def _tests_p129() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[List[List[int]], int]] = [
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3),
        ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
        ([[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16]], 4),
        ([[6, 4, 13, 10], [5, 7, 12, 1], [3, 16, 11, 15], [8, 14, 9, 2]], 7),
        ([[8, 14, 9, 2], [6, 4, 13, 15], [5, 7, 1, 12], [3, 10, 11, 16]], 5),
        # 2x2 diagonal & revisit traps
        ([[1, 4], [3, 2]], 1),
        ([[1, 4], [3, 2]], 2),
        ([[1, 4], [3, 2]], 3),
        ([[1, 4], [3, 2]], 4),
        ([[1, 4], [3, 2]], 12),
        ([[2, 3], [4, 1]], 3),
        ([[3, 1], [2, 4]], 4),
        ([[4, 2], [1, 3]], 5),
        # Wrap-around negative-index traps on all 4 corners & edges
        ([[1, 5, 3], [6, 7, 8], [2, 9, 4]], 3),
        ([[1, 7, 2], [6, 5, 8], [3, 9, 4]], 3),
        ([[4, 9, 2], [8, 5, 6], [3, 7, 1]], 3),
        ([[5, 1, 6], [7, 8, 9], [3, 2, 4]], 3),
        ([[5, 7, 3], [1, 8, 2], [6, 9, 4]], 3),
        # Min-sum vs lex-min trap: [1, 8, 1] (sum 10) vs [2, 3, 2] (sum 7)
        ([[1, 9, 7], [8, 2, 3], [6, 5, 4]], 2),
        ([[1, 9, 7], [8, 2, 3], [6, 5, 4]], 3),
        ([[1, 9, 7], [8, 2, 3], [6, 5, 4]], 4),
        # Large neighbor values around 1 (kills hardcoded sentinels like 10 or 20)
        ([
            [2, 3, 4, 5, 6],
            [7, 8, 22, 9, 10],
            [11, 23, 1, 24, 12],
            [13, 14, 25, 15, 16],
            [17, 18, 19, 20, 21],
        ], 5),
    ]
    rng = random.Random(1129)
    for i in range(40):
        if i < 6:
            n = rng.choice([2, 3])
            k = rng.randint(1, 12)
        else:
            n = rng.randint(2, 7)
            k = rng.randint(1, 10)
        vals = list(range(1, n * n + 1))
        rng.shuffle(vals)
        grid = [vals[r * n : (r + 1) * n] for r in range(n)]
        inputs.append((grid, k))
    return [((g, k), _ref_p129(g, k)) for g, k in inputs]


def _ref_p140(text: str) -> str:
    return re.sub(r" {3,}", "-", text).replace(" ", "_")


def _tests_p140() -> List[Tuple[Tuple[Any, ...], Any]]:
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
        "     ",
        "      ",
        " a",
        "  a",
        "   a",
        "    a",
        "a ",
        "a  ",
        "a   ",
        "a    ",
        "a b",
        "a  b",
        "a   b",
        "a    b",
        "a     b",
        "a      b",
        "  a   b c    d  e ",
        "a___b",
        "a__ b",
        "a--b   c__d",
        "___   ---",
        "   a   b    c     ",
        "Mudasir Hanif ",
        "Yellow Yellow  Dirty  Fellow",
        "Exa   mple",
        "   Exa 1 2 2 mple",
    ]
    rng = random.Random(1140)
    tokens = ["a", "b", "x", "1", "_", "__", "-", " ", "  ", "   ", "    ", "     ", "      "]
    for _ in range(55):
        s = "".join(rng.choice(tokens) for _ in range(rng.randint(1, 15)))
        inputs.append(s)
    return [((s,), _ref_p140(s)) for s in inputs]


def _ref_p142(lst: List[int]) -> int:
    total = 0
    for i, x in enumerate(lst):
        if i % 3 == 0:
            total += x * x
        elif i % 4 == 0:
            total += x * x * x
        else:
            total += x
    return total


def _tests_p142() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs = [
        [1, 2, 3],
        [],
        [-1, -5, 2, -1, -5],
        [0],
        [2],
        [-2],
        [2, 3, 4],
        [1, 4, 9],
        [1, 1, 1, 1, 1, 1, 1, 1, 1],
        [-1, -1, -1, -1, -1, -1, -1, -1, -1],
        [0] * 12 + [2],
        [0] * 12 + [-3],
        [2] * 17,
        [-2] * 25,
        [0] * 20,
        [1] * 20,
        [-1] * 13,
        [1000, -1000, 1000, -1000, -1000],
        [-56, -99, 1, 0, -2],
        [-1, 0, 0, 0, 0, 0, 0, 0, -1],
        [-16, -9, -2, 36, 36, 26, -20, 25, -40, 20, -4, 12, -26, 35, 37],
    ]
    rng = random.Random(1142)
    for _ in range(50):
        n = rng.randint(0, 60)
        arr = [rng.randint(-100, 100) for _ in range(n)]
        inputs.append(arr)
    return [((arr,), _ref_p142(arr)) for arr in inputs]


_PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")


def _ref_p148(planet1: str, planet2: str) -> Tuple[str, ...]:
    if planet1 not in _PLANETS or planet2 not in _PLANETS:
        return ()
    i = _PLANETS.index(planet1)
    j = _PLANETS.index(planet2)
    if i < j:
        return _PLANETS[i + 1 : j]
    return _PLANETS[j + 1 : i]


def _tests_p148() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[str, str]] = []
    # Exhaustive check of all 64 ordered valid planet pairs
    for p1 in _PLANETS:
        for p2 in _PLANETS:
            inputs.append((p1, p2))
    # Clearly invalid planet names (including Pluto, empty string, typos, whitespace)
    invalid_pairs = [
        ("Pluto", "Earth"),
        ("Earth", "Pluto"),
        ("Pluto", "Neptune"),
        ("Neptune", "Pluto"),
        ("Pluto", "Pluto"),
        ("Mars", "Makemake"),
        ("Makemake", "Mars"),
        ("Sun", "Earth"),
        ("Earth", "Moon"),
        ("Sun", "Moon"),
        ("", "Earth"),
        ("Earth", ""),
        ("", ""),
        ("Neptun", "Mercury"),
        ("Mercury ", "Mars"),
        (" Earth", "Mars"),
        ("X", "Y"),
        ("Asteroid", "Saturn"),
    ]
    inputs.extend(invalid_pairs)
    return [((p1, p2), _ref_p148(p1, p2)) for p1, p2 in inputs]


def _is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n < 4:
        return True
    if n % 2 == 0 or n % 3 == 0:
        return False
    limit = math.isqrt(n)
    d = 5
    while d <= limit:
        if n % d == 0 or n % (d + 2) == 0:
            return False
        d += 6
    return True


def _ref_p150(n: int, x: Any, y: Any) -> Any:
    return x if _is_prime(n) else y


def _tests_p150() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[int, Any, Any]] = [
        (7, 34, 12),
        (15, 8, 5),
        # Non-positive and 1
        (-100, 1, 2),
        (-7, 1, 2),
        (-2, 1, 2),
        (-1, 1, 2),
        (0, 1, 2),
        (1, 1, 2),
        # Small primes and composites
        (2, 10, 20),
        (3, 33, 5212),
        (4, 10, 20),
        (5, 10, 20),
        (6, 10, 20),
        (8, 10, 20),
        (9, 10, 20),
        (11, 10, 20),
        (12, 10, 20),
        (13, 10, 20),
        (17, 10, 20),
        (19, 10, 20),
        (21, 10, 20),
        (23, 10, 20),
        (25, 10, 20),
        (29, 10, 20),
        (31, 10, 20),
        (49, 10, 20),
        (97, 10, 20),
        (101, 10, 20),
        # Prime squares (kills `range(2, int(n**0.5))` off-by-one)
        (121, 1, 0),
        (169, 1, 0),
        (289, 1, 0),
        (361, 1, 0),
        (529, 1, 0),
        (841, 1, 0),
        (961, 1, 0),
        (1369, 1, 0),
        (1681, 1, 0),
        # Semiprimes
        (91, 1, 0),
        (143, 1, 0),
        (221, 1, 0),
        (323, 1, 0),
        (667, 1, 0),
        (899, 1, 0),
        # Fermat base-2 pseudoprimes and Carmichael numbers
        (341, 1, 0),
        (561, 1, 0),
        (645, 1, 0),
        (1105, 1, 0),
        (1387, 1, 0),
        (1729, 1, 0),
        (1905, 1, 0),
        (2047, 1, 0),
        (2465, 1, 0),
        (2821, 1, 0),
        # Larger primes & composites (still fast for O(n) trial division)
        (7919, 1, 0),
        (7917, 1, 0),
        (10007, 1, 0),
        (10009, 1, 0),
        (10001, 1, 0),
        (32771, 1, 0),
        (65537, 1, 0),
        (65535, 1, 0),
        # Falsy and diverse x, y values
        (7, 0, 1),
        (4, 0, 1),
        (7, False, True),
        (4, True, False),
        (7, "", "nonempty"),
        (4, "prime", "comp"),
        (7, None, 5),
        (4, 5, None),
        (7, 5, 5),
        (4, 5, 5),
        (2, -10, 10),
        (9, -10, 10),
        (13, 3.14, 2.71),
    ]
    rng = random.Random(1150)
    for _ in range(40):
        n = rng.randint(-20, 5000)
        x = rng.randint(-1000, 1000)
        y = rng.randint(-1000, 1000)
        if x == y:
            y += 1
        inputs.append((n, x, y))
    return [((n, x, y), _ref_p150(n, x, y)) for n, x, y in inputs]


# ---------------------------------------------------------------------------
# Task registry
# ---------------------------------------------------------------------------

TASKS: Dict[str, Dict[str, Any]] = {
    "P001": {
        "entry_point": "separate_paren_groups",
        "timeout": 5.0,
        "tests_fn": _tests_p001,
        "comparator": cmp_list_str,
    },
    "P003": {
        "entry_point": "below_zero",
        "timeout": 5.0,
        "tests_fn": _tests_p003,
        "comparator": cmp_bool,
    },
    "P021": {
        "entry_point": "rescale_to_unit",
        "timeout": 5.0,
        "tests_fn": _tests_p021,
        "comparator": cmp_list_float(rel_tol=1e-6, abs_tol=1e-6),
    },
    "P044": {
        "entry_point": "change_base",
        "timeout": 5.0,
        "tests_fn": _tests_p044,
        "comparator": cmp_str,
    },
    "P045": {
        "entry_point": "triangle_area",
        "timeout": 5.0,
        "tests_fn": _tests_p045,
        "comparator": cmp_float_close(rel_tol=1e-9, abs_tol=1e-9),
    },
    "P049": {
        "entry_point": "modp",
        "timeout": 5.0,
        "tests_fn": _tests_p049,
        "comparator": cmp_int,
    },
    "P051": {
        "entry_point": "remove_vowels",
        "timeout": 5.0,
        "tests_fn": _tests_p051,
        "comparator": cmp_str,
    },
    "P068": {
        "entry_point": "pluck",
        "timeout": 5.0,
        "tests_fn": _tests_p068,
        "comparator": cmp_list_int,
    },
    "P079": {
        "entry_point": "decimal_to_binary",
        "timeout": 5.0,
        "tests_fn": _tests_p079,
        "comparator": cmp_str,
    },
    "P087": {
        "entry_point": "get_row",
        "timeout": 5.0,
        "tests_fn": _tests_p087,
        "comparator": cmp_list_tuple_int2,
    },
    "P091": {
        "entry_point": "is_bored",
        "timeout": 5.0,
        "tests_fn": _tests_p091,
        "comparator": cmp_int,
    },
    "P097": {
        "entry_point": "multiply",
        "timeout": 5.0,
        "tests_fn": _tests_p097,
        "comparator": cmp_int,
    },
    "P108": {
        "entry_point": "count_nums",
        "timeout": 5.0,
        "tests_fn": _tests_p108,
        "comparator": cmp_int,
    },
    "P117": {
        "entry_point": "select_words",
        "timeout": 5.0,
        "tests_fn": _tests_p117,
        "comparator": cmp_list_str,
    },
    "P122": {
        "entry_point": "add_elements",
        "timeout": 5.0,
        "tests_fn": _tests_p122,
        "comparator": cmp_int,
    },
    "P129": {
        "entry_point": "minPath",
        "timeout": 8.0,
        "tests_fn": _tests_p129,
        "comparator": cmp_list_int,
    },
    "P140": {
        "entry_point": "fix_spaces",
        "timeout": 5.0,
        "tests_fn": _tests_p140,
        "comparator": cmp_str,
    },
    "P142": {
        "entry_point": "sum_squares",
        "timeout": 5.0,
        "tests_fn": _tests_p142,
        "comparator": cmp_int,
    },
    "P148": {
        "entry_point": "bf",
        "timeout": 5.0,
        "tests_fn": _tests_p148,
        "comparator": cmp_tuple_str,
    },
    "P150": {
        "entry_point": "x_or_y",
        "timeout": 5.0,
        "tests_fn": _tests_p150,
        "comparator": cmp_exact_value,
    },
}
