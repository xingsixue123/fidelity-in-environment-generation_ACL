"""Hidden grader for function-level Python coding tasks.

Public API:
    verify(task_id: str, code: str) -> str   # returns "PASS" or "FAIL"
"""

from __future__ import annotations

import copy
import math
import numbers
import os
import random
import re
import secrets
import signal
import subprocess
import sys
import tempfile
from typing import Any, Callable, Dict, List, Sequence, Tuple

# Default per-verify wall-clock timeout (seconds).
DEFAULT_TIMEOUT_SECONDS = 8.0

# Virtual memory limit (bytes) inside the worker subprocess.
# 4 GiB gives ample headroom for Python 3.12 + numpy/OpenBLAS virtual mappings
# while still stopping runaway memory allocations cleanly.
MEMORY_LIMIT_BYTES = 4 * 1024 * 1024 * 1024
CPU_LIMIT_SECONDS = 12
FSIZE_LIMIT_BYTES = 10 * 1024 * 1024

_PLANETS: Tuple[str, ...] = (
    "Mercury",
    "Venus",
    "Earth",
    "Mars",
    "Jupiter",
    "Saturn",
    "Uranus",
    "Neptune",
)

# ---------------------------------------------------------------------------
# Type-aware comparison helpers (stdlib only; also compatible with numpy scalars)
# ---------------------------------------------------------------------------


def _is_numpy_type(val: Any, type_name: str) -> bool:
    t = type(val)
    return t.__module__ == "numpy" and t.__name__ == type_name


def _is_bool(val: Any) -> bool:
    return isinstance(val, bool) or _is_numpy_type(val, "bool_")


def _is_int(val: Any) -> bool:
    if _is_bool(val):
        return False
    if isinstance(val, int):
        return True
    if type(val).__module__ == "numpy" and isinstance(val, numbers.Integral):
        return True
    return False


def _is_real_number(val: Any) -> bool:
    if _is_bool(val):
        return False
    if isinstance(val, (int, float)):
        return True
    if type(val).__module__ == "numpy" and isinstance(val, numbers.Real):
        return True
    return False


def _is_str(val: Any) -> bool:
    return isinstance(val, str)


def _eq_bool(actual: Any, expected: bool) -> bool:
    return _is_bool(actual) and bool(actual) == expected


def _eq_int(actual: Any, expected: int) -> bool:
    return _is_int(actual) and int(actual) == expected


def _eq_str(actual: Any, expected: str) -> bool:
    return _is_str(actual) and str(actual) == expected


def _eq_float(
    actual: Any,
    expected: float,
    rel_tol: float = 1e-6,
    abs_tol: float = 1e-6,
) -> bool:
    if not _is_real_number(actual):
        return False
    try:
        fv = float(actual)
    except (ValueError, OverflowError, TypeError):
        return False
    if math.isnan(fv) or math.isinf(fv):
        return False
    return math.isclose(fv, float(expected), rel_tol=rel_tol, abs_tol=abs_tol)


def _eq_list_str(actual: Any, expected: List[str]) -> bool:
    if not isinstance(actual, list) or len(actual) != len(expected):
        return False
    return all(_eq_str(a, b) for a, b in zip(actual, expected))


def _eq_list_int(actual: Any, expected: List[int]) -> bool:
    if not isinstance(actual, list) or len(actual) != len(expected):
        return False
    return all(_eq_int(a, b) for a, b in zip(actual, expected))


def _eq_list_float(
    actual: Any,
    expected: List[float],
    rel_tol: float = 1e-6,
    abs_tol: float = 1e-6,
) -> bool:
    if not isinstance(actual, list) or len(actual) != len(expected):
        return False
    return all(
        _eq_float(a, b, rel_tol=rel_tol, abs_tol=abs_tol)
        for a, b in zip(actual, expected)
    )


def _eq_list_tuple_int2(actual: Any, expected: List[Tuple[int, int]]) -> bool:
    if not isinstance(actual, list) or len(actual) != len(expected):
        return False
    for a, b in zip(actual, expected):
        if not isinstance(a, tuple) or len(a) != 2:
            return False
        if not (_eq_int(a[0], b[0]) and _eq_int(a[1], b[1])):
            return False
    return True


def _eq_tuple_str(actual: Any, expected: Tuple[str, ...]) -> bool:
    if not isinstance(actual, tuple) or len(actual) != len(expected):
        return False
    return all(_eq_str(a, b) for a, b in zip(actual, expected))


def _eq_exact_value(actual: Any, expected: Any) -> bool:
    if isinstance(expected, bool):
        return _eq_bool(actual, expected)
    if isinstance(expected, int):
        return _eq_int(actual, expected)
    if isinstance(expected, str):
        return _eq_str(actual, expected)
    if expected is None:
        return actual is None
    return type(actual) is type(expected) and actual == expected


# ---------------------------------------------------------------------------
# Reference oracles
# ---------------------------------------------------------------------------


def _ref_p001(paren_string: str) -> List[str]:
    result: List[str] = []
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
                result.append("".join(cur))
                cur = []
    return result


def _ref_p003(operations: List[int]) -> bool:
    balance = 0
    for op in operations:
        balance += op
        if balance < 0:
            return True
    return False


def _ref_p021(numbers: List[float]) -> List[float]:
    mn = min(numbers)
    mx = max(numbers)
    span = mx - mn
    return [(x - mn) / span for x in numbers]


def _ref_p044(x: int, base: int) -> str:
    if x == 0:
        return "0"
    digits: List[str] = []
    n = x
    while n > 0:
        digits.append(str(n % base))
        n //= base
    digits.reverse()
    return "".join(digits)


def _ref_p045(a: float, h: float) -> float:
    return a * h / 2.0


def _ref_p049(n: int, p: int) -> int:
    return pow(2, n, p)


def _ref_p051(text: str) -> str:
    vowels = set("aeiouAEIOU")
    return "".join(ch for ch in text if ch not in vowels)


def _ref_p068(arr: List[int]) -> List[int]:
    best_val = None
    best_idx = -1
    for idx, val in enumerate(arr):
        if val % 2 == 0:
            if best_val is None or val < best_val:
                best_val = val
                best_idx = idx
    return [] if best_val is None else [best_val, best_idx]


def _ref_p079(decimal: int) -> str:
    return f"db{decimal:b}db"


def _ref_p087(lst: List[List[int]], x: int) -> List[Tuple[int, int]]:
    coords: List[Tuple[int, int]] = []
    for r, row in enumerate(lst):
        for c in range(len(row) - 1, -1, -1):
            if row[c] == x:
                coords.append((r, c))
    return coords


def _ref_p091(S: str) -> int:
    sentences = re.split(r"[.?!]\s*", S)
    count = 0
    for s in sentences:
        words = s.strip().split()
        if words and words[0] == "I":
            count += 1
    return count


def _ref_p097(a: int, b: int) -> int:
    return (abs(a) % 10) * (abs(b) % 10)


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


def _ref_p117(s: str, n: int) -> List[str]:
    if not s:
        return []
    vowels = set("aeiouAEIOU")
    return [w for w in s.split() if sum(1 for ch in w if ch not in vowels) == n]


def _ref_p122(arr: List[int], k: int) -> int:
    return sum(x for x in arr[:k] if -99 <= x <= 99)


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
    min_nb = n * n + 1
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = r1 + dr, c1 + dc
        if 0 <= nr < n and 0 <= nc < n and grid[nr][nc] < min_nb:
            min_nb = grid[nr][nc]
    return [1 if i % 2 == 0 else min_nb for i in range(k)]


def _ref_p140(text: str) -> str:
    return re.sub(r" {3,}", "-", text).replace(" ", "_")


def _ref_p142(lst: List[int]) -> int:
    total = 0
    for idx, val in enumerate(lst):
        if idx % 3 == 0:
            total += val ** 2
        elif idx % 4 == 0:
            total += val ** 3
        else:
            total += val
    return total


def _ref_p148(planet1: str, planet2: str) -> Tuple[str, ...]:
    if planet1 not in _PLANETS or planet2 not in _PLANETS:
        return ()
    i1 = _PLANETS.index(planet1)
    i2 = _PLANETS.index(planet2)
    if i1 > i2:
        i1, i2 = i2, i1
    return _PLANETS[i1 + 1 : i2]


def _is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n == 2:
        return True
    if n % 2 == 0:
        return False
    d = 3
    while d * d <= n:
        if n % d == 0:
            return False
        d += 2
    return True


def _ref_p150(n: int, x: Any, y: Any) -> Any:
    return x if _is_prime(n) else y


# ---------------------------------------------------------------------------
# Deterministic test case builders (hand-crafted edge cases + seeded randoms)
# ---------------------------------------------------------------------------


def _rand_balanced_group(rng: random.Random, max_depth: int, max_pairs: int) -> str:
    """Generate a single non-empty top-level balanced parenthesis group."""
    pairs = rng.randint(1, max_pairs)
    # Build inside an outer '(' ... ')' so it stays a single top-level group.
    if pairs == 1:
        return "()"
    inner_pairs = pairs - 1
    out: List[str] = ["("]
    opened = 0
    closed = 0
    while opened < inner_pairs or closed < inner_pairs:
        depth = opened - closed
        can_open = opened < inner_pairs and (depth + 1) < max_depth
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
    out.append(")")
    return "".join(out)


def _insert_random_spaces(rng: random.Random, s: str) -> str:
    parts: List[str] = []
    if rng.random() < 0.4:
        parts.append(" " * rng.randint(1, 3))
    for ch in s:
        parts.append(ch)
        if rng.random() < 0.35:
            parts.append(" " * rng.randint(1, 3))
    return "".join(parts)


def _tests_p001() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[str] = [
        "( ) (( )) (( )( ))",
        "()",
        " ( ) ",
        "   (   )   ",
        "((()))",
        "(( ( ) ( () ) ))",
        "()()",
        "()()()()",
        "()(())(()())((()))",
        "  ()  (())  (()())  ",
        " ( ( ) )   ( ( ( ) ) ) ",
        "(()()) ((())) () ((())()())",
        "() (()) ((())) (((())))",
        "(()(())((())))",
        "( ) ( ( ) ) ( ( ) ( ) )",
        "(()(()(()))) (()()) ((()())())",
        "((()())(()())) () (()((())))",
        "((((((((()))))))))",
    ]
    rng = random.Random(1001)
    for _ in range(15):
        n_groups = rng.randint(1, 12)
        raw = "".join(_rand_balanced_group(rng, max_depth=12, max_pairs=10) for _ in range(n_groups))
        inputs.append(_insert_random_spaces(rng, raw))
    # Stress test: 80 groups, bounded depth (<= 15) so recursive implementations stay well within recursion limit.
    stress_raw = "".join(_rand_balanced_group(rng, max_depth=15, max_pairs=8) for _ in range(80))
    inputs.append(_insert_random_spaces(rng, stress_raw))
    return [((s,), _ref_p001(s)) for s in inputs]


def _tests_p003() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[List[int]] = [
        [1, 2, 3],
        [1, 2, -4, 5],
        [],
        [0],
        [1],
        [-1],
        [-100],
        [0, 0, 0],
        [1, -1],
        [1, -1, 2, -2, 5, -5],
        [10, -5, -5, 10, -10],
        [-1, 1000],
        [-5, 10, 20, 30],
        [1, 2, -3, 1, 2, -4, 100],
        [5, -5, -1, 10],
        [1, 2, -4],
        [10, -5, -5, -1],
        [0, 0, 0, -1],
        [1, 2, -3, 1, 2, -3],
        [1, -2, 2, -2, 5, -5, 4, -4],
        [10**9, -10**9],
        [10**9, -10**9 - 1, 10**9],
        [10**9, 10**9, -2 * 10**9 - 1, 10**9],
        [10**9, 10**9, -2 * 10**9],
    ]
    rng = random.Random(1003)
    for _ in range(25):
        length = rng.randint(1, 150)
        if rng.random() < 0.5:
            # Random walk biased to hover near zero
            ops: List[int] = []
            bal = 0
            dip = rng.random() < 0.5
            dip_pos = rng.randint(0, length - 1) if dip else -1
            for i in range(length):
                if i == dip_pos:
                    step = -bal - 1
                else:
                    step = rng.randint(-bal, 10)
                bal += step
                ops.append(step)
            inputs.append(ops)
        else:
            inputs.append([rng.randint(-50, 55) for _ in range(length)])
    # Larger cases: 5000 elements
    large_ok = [1, -1] * 2500
    large_fail = [1, -1] * 2499 + [-1, 1000]
    inputs.extend([large_ok, large_fail])
    return [((ops,), _ref_p003(ops)) for ops in inputs]


def _tests_p021() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[List[float]] = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, 49.9],
        [100.0, 49.9],
        [-5.0, 5.0],
        [10.5, -3.5],
        [5.0, 4.0, 3.0, 2.0, 1.0],
        [2.0, 1.0, 5.0, 3.0, 4.0],
        [12.0, 11.0, 15.0, 13.0, 14.0],
        [1.0, 1.0, 5.0, 5.0],
        [3.0, 1.0, 1.0, 2.0, 3.0],
        [0.0, 0.0, 0.0, 1.0],
        [-10.0, -5.0, -2.0],
        [-1.0, -100.0, -50.0],
        [-10.0, 0.0, 10.0],
        [-2.5, 0.0, 7.5, 2.5],
        [10.0, 15.0, 20.0],
        [1000.0, 1001.0, 1004.0],
        [1e-5, 2e-5, 5e-5],
        [1e5, 1e5 + 1.0, 1e5 + 4.0],
        [-1e4, 0.0, 3e4],
        [0.0, 0.5, 1.0],
        [1.0, 0.0],
    ]
    rng = random.Random(1021)
    for _ in range(20):
        length = rng.randint(2, 80)
        offset = rng.uniform(-500.0, 500.0)
        scale = rng.uniform(0.01, 500.0)
        nums = [offset + rng.uniform(-scale, scale) for _ in range(length)]
        if min(nums) == max(nums):
            nums[-1] += 1.0
        inputs.append(nums)
    # Larger list
    big = [rng.uniform(-1000.0, 1000.0) for _ in range(1000)]
    if min(big) == max(big):
        big[-1] += 1.0
    inputs.append(big)
    return [((nums,), _ref_p021(nums)) for nums in inputs]


def _tests_p044() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[int, int]] = [
        (8, 3),
        (8, 2),
        (7, 2),
        # Zero across bases
        (0, 2),
        (0, 3),
        (0, 5),
        (0, 8),
        (0, 9),
        # Single-digit & boundary around base
        (1, 2),
        (1, 5),
        (1, 9),
        (2, 2),
        (2, 3),
        (3, 3),
        (6, 7),
        (7, 8),
        (8, 9),
        (9, 9),
        # Powers of base and base^k - 1 across all bases 2..9
        (9, 3),
        (26, 3),
        (27, 3),
        (15, 4),
        (16, 4),
        (63, 4),
        (64, 4),
        (24, 5),
        (25, 5),
        (125, 5),
        (35, 6),
        (36, 6),
        (216, 6),
        (48, 7),
        (49, 7),
        (343, 7),
        (63, 8),
        (64, 8),
        (512, 8),
        (80, 9),
        (81, 9),
        (729, 9),
        # Asymmetric digit orders (catch missing reversal)
        (10, 2),
        (12, 2),
        (19, 3),
        (100, 7),
        (101, 7),
        (234, 2),
        (123456, 9),
        (987654, 6),
        # Larger numbers
        (10**9, 2),
        (10**9, 5),
        (10**9, 7),
        (10**9, 9),
        (9**12 - 1, 9),
    ]
    rng = random.Random(1044)
    for base in range(2, 10):
        for _ in range(3):
            inputs.append((rng.randint(1, 10**7), base))
    return [((x, b), _ref_p044(x, b)) for x, b in inputs]


def _tests_p045() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[Any, Any]] = [
        (5, 3),
        (2, 2),
        (10, 8),
        (1, 1),
        (1, 2),
        (2, 1),
        (3, 5),
        (7, 9),
        (100, 101),
        (10000, 10001),
        (2, 100),
        (100, 2),
        (2.5, 4.0),
        (1.5, 3.5),
        (0.5, 0.5),
        (0.1, 0.2),
        (123.45, 67.89),
        (5, 2.5),
        (3.2, 5),
        (1e-4, 2e-4),
        (1e5, 3.5),
    ]
    rng = random.Random(1045)
    for _ in range(15):
        if rng.random() < 0.5:
            inputs.append((rng.randint(1, 10000), rng.randint(1, 10000)))
        else:
            inputs.append((round(rng.uniform(0.01, 1000.0), 4), round(rng.uniform(0.01, 1000.0), 4)))
    return [((a, h), _ref_p045(a, h)) for a, h in inputs]


def _tests_p049() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[int, int]] = [
        # Doctests
        (3, 5),
        (1101, 101),
        (0, 101),
        (3, 11),
        (100, 101),
        # Small edge cases (n = 0, 1, 2; p >= 2)
        (0, 2),
        (0, 3),
        (0, 4),
        (0, 1000000007),
        (1, 2),
        (1, 3),
        (2, 2),
        (2, 3),
        (2, 4),
        (30, 5),
        (31, 5),
        # Composite & even moduli (catch blind Fermat's Little Theorem)
        (10, 2),
        (10, 4),
        (10, 6),
        (10, 8),
        (10, 9),
        (10, 10),
        (10, 12),
        (100, 100),
        (999, 1000),
        (1000, 999),
        (500, 15),
        # Numeric precision / overflow boundaries (int32, float64, int64, 2^1024)
        (31, 1000000007),
        (32, 1000000007),
        (53, 97),
        (54, 97),
        (60, 1000000007),
        (62, 101),
        (63, 101),
        (64, 101),
        (65, 1000000007),
        (1023, 1009),
        (1024, 1009),
        (1025, 1009),
        (5000, 997),
        (10000, 1000003),
        (50000, 1000000007),
    ]
    rng = random.Random(1049)
    for _ in range(20):
        n = rng.randint(0, 5000)
        p = rng.randint(2, 10**6)
        inputs.append((n, p))
    return [((n, p), _ref_p049(n, p)) for n, p in inputs]


def _tests_p051() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[str] = [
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
        "aAeEiIoOuU",
        "a",
        "e",
        "i",
        "o",
        "u",
        "A",
        "E",
        "I",
        "O",
        "U",
        "y",
        "Y",
        "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ",
        "HeLLo WoRLd",
        "rhythm",
        "YELLOW",
        "  a  b \n\t c  ",
        "12345!@#$%^&*()",
        "a1e2i3o4u5 A6E7I8O9U0",
        "\n\n\n",
        "The Quick Brown Fox Jumps Over The Lazy Dog!",
    ]
    rng = random.Random(1051)
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 \n\t!?,.-_"
    for _ in range(15):
        length = rng.randint(1, 200)
        inputs.append("".join(rng.choice(alphabet) for _ in range(length)))
    inputs.append("".join(rng.choice(alphabet) for _ in range(2000)))
    return [((s,), _ref_p051(s)) for s in inputs]


def _tests_p068() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[List[int]] = [
        [4, 2, 3],
        [1, 2, 3],
        [],
        [5, 0, 3, 0, 4, 2],
        [0],
        [1],
        [2],
        [999],
        [1000000],
        [1, 3, 5, 7, 9],
        [1, 1, 1],
        [2, 2, 2],
        [6, 4, 2, 2, 4],
        [0, 0, 0],
        [4, 0, 2, 0],
        [1, 4, 2, 3],
        [1, 6, 3, 4],
        [2, 4, 6, 8],
        [9, 7, 5, 3, 4],
        [9, 7, 5, 3, 0],
        [1, 2, 3, 0, 5, 3],
        [5, 4, 8, 4, 8],
        [7, 6, 7, 1],
        [7, 9, 7, 1],
        [10**6 + 2, 10**6 + 1, 10**6],
        [10**9 + 1, 10**9 + 4, 10**9 + 2, 10**9 + 2],
    ]
    rng = random.Random(1068)
    for _ in range(20):
        length = rng.randint(1, 200)
        mode = rng.randint(0, 3)
        if mode == 0:
            arr = [rng.randint(0, 10) for _ in range(length)]
        elif mode == 1:
            arr = [rng.randint(0, 500) * 2 + 1 for _ in range(length)]
        elif mode == 2:
            arr = [rng.randint(0, 10**8) for _ in range(length)]
        else:
            arr = [rng.choice([0, 1, 2, 3, 4, 5, 10, 100]) for _ in range(length)]
        inputs.append(arr)
    # Max constraint length 10000 with smallest even duplicated near the end
    big = [rng.randint(5, 50000) * 2 + 1 for _ in range(10000)]
    big[9990] = 42
    big[9995] = 42
    big[9999] = 44
    inputs.append(big)
    return [((arr,), _ref_p068(arr)) for arr in inputs]


def _tests_p079() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[int] = [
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
        18,
        31,
        33,
        42,
        103,
        254,
        255,
        256,
        1023,
        1024,
        1025,
        65535,
        65536,
        10**9,
        (1 << 40) + 1234567,
        (1 << 50) - 1,
    ]
    rng = random.Random(1079)
    for _ in range(20):
        inputs.append(rng.randint(0, 10**9))
    return [((d,), _ref_p079(d)) for d in inputs]


def _tests_p087() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[List[List[int]], int]] = [
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([], 1),
        ([[], [1], [1, 2, 3]], 3),
        ([[], [], []], 0),
        ([[], [0], [], [0, 0]], 0),
        ([[1, 1, 1, 1]], 1),
        ([[1, 2, 1], [1, 1, 2], [2, 1, 1, 1]], 1),
        ([[1, 2, 3, 4, 1], [1], [], [2, 1]], 1),
        ([[1, 2], [3, 4]], 5),
        ([[-1, 0, -1], [0, -1, 0]], -1),
        ([[-1, 0, -1], [0, -1, 0]], 0),
        ([[1]], 1),
        ([[1]], 2),
        (
            [
                [1, 2, 3, 4, 5, 6],
                [1, 2, 3, 4, 5, 6],
                [1, 1, 3, 4, 5, 6],
                [1, 2, 1, 4, 5, 6],
                [1, 2, 3, 1, 5, 6],
                [1, 2, 3, 4, 1, 6],
                [1, 2, 3, 4, 5, 1],
            ],
            1,
        ),
    ]
    rng = random.Random(1087)
    for _ in range(15):
        n_rows = rng.randint(1, 20)
        lst = [[rng.randint(-5, 5) for _ in range(rng.randint(0, 25))] for _ in range(n_rows)]
        x = rng.randint(-5, 5)
        inputs.append((lst, x))
    return [((lst, x), _ref_p087(lst, x)) for lst, x in inputs]


def _tests_p091() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[str] = [
        "Hello world",
        "The sky is blue. The sun is shining. I love this weather",
        "",
        "Is the sky blue?",
        "I love It !",
        "bIt",
        "I feel good today. I will be productive. will kill It",
        "You and I are going for a walk",
        "I am here. I am there? I am everywhere!",
        "Hello? I am here! Are you? I think so. Great! I know this.",
        "First! I start after exclamation? I start after question. I start after period",
        "Is it raining? It is cold! Interesting idea. Into the woods. Indeed! Ice cream.",
        "Interesting news. In fact, I am very bored! Is that true? I guess so?",
        "i love this weather. i am bored! i think so?",
        "i am not counted. I am counted! i am not? I am counted.",
        "I think I know that I am bored.",
        "I and I and I! You and I and I.",
        "I am bored",
        "I am bored.",
        "I am bored!",
        "I am bored?",
        "Hello, I am here; I think so: I agree.",
        "I think, therefore I am; wait, I know.",
        "I was walking. Then I stopped? No! I kept going.",
        "Where am I? I am right here! Is this fine? I believe so",
    ]
    rng = random.Random(1091)
    templates = [
        "I like sunny days",
        "I went to the park",
        "I think I saw a bird",
        "i want to sleep",
        "Is this a boredom",
        "It looks nice today",
        "In the morning we run",
        "Indeed it is very late",
        "You and I can go",
        "We saw I on the board",
        "The sun is bright",
        "Hello there friend",
    ]
    delims = [". ", "? ", "! "]
    endings = ["", ".", "?", "!"]
    for _ in range(20):
        n_sent = rng.randint(1, 10)
        parts: List[str] = []
        for i in range(n_sent):
            parts.append(rng.choice(templates))
            if i + 1 < n_sent:
                parts.append(rng.choice(delims))
        parts.append(rng.choice(endings))
        inputs.append("".join(parts))
    return [((s,), _ref_p091(s)) for s in inputs]


def _tests_p097() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[int, int]] = [
        (148, 412),
        (19, 28),
        (2020, 1851),
        (14, -15),
        # Negative unit-digit traps (non-0, non-5, non-complementary)
        (14, -12),
        (-13, 14),
        (-12, -13),
        (-19, -28),
        (-11, 11),
        (-1, -1),
        (-7, 3),
        (3, -7),
        (-17, -24),
        # Zeros
        (0, 0),
        (0, 1),
        (1, 0),
        (0, -9),
        (-9, 0),
        (-10, -20),
        # Single digits & large numbers
        (7, 8),
        (9, 9),
        (1, 1),
        (76, 67),
        (17, 27),
        (123456789, 987654321),
        (-999999998, 888888887),
        (-10**12 - 3, -10**12 - 4),
    ]
    rng = random.Random(1097)
    for _ in range(25):
        inputs.append((rng.randint(-10**6, 10**6), rng.randint(-10**6, 10**6)))
    return [((a, b), _ref_p097(a, b)) for a, b in inputs]


def _tests_p108() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[List[int]] = [
        [],
        [-1, 11, -11],
        [1, 1, 2],
        [0],
        [0, 0, 0],
        [0, 1, 0],
        [-11],
        [-22],
        [-101],
        [-523],
        [-9111111111],
        [-12],
        [-21],
        [-102],
        [-524],
        [-9111111112],
        [-123],
        [-321],
        [-421],
        [-19],
        [-91],
        [-1, -2, -5, -9],
        [-100, -1000, -1001, -1002],
        [1, 6, 9, -6, 0, 1, 5],
        [1, 100, 98, -7, 1, -1],
        [12, 23, 34, -45, -56, 0],
        [-1000000002, -2000000001, 1000000000],
        [1],
        [-1],
    ]
    rng = random.Random(1108)
    for _ in range(20):
        length = rng.randint(1, 80)
        arr = [
            rng.choice([rng.randint(-999, 999), rng.randint(-10**6, 10**6), 0, -11, -12, -21])
            for _ in range(length)
        ]
        inputs.append(arr)
    return [((arr,), _ref_p108(arr)) for arr in inputs]


def _tests_p117() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[str, int]] = [
        ("Mary had a little lamb", 4),
        ("Mary had a little lamb", 3),
        ("simple white space", 2),
        ("Hello world", 4),
        ("Uncle sam", 3),
        ("", 4),
        ("", 1),
        ("", 0),
        ("a b c d e f", 1),
        ("APPLE ORANGE IGLOO UMBRELLA ELEPHANT", 3),
        ("APPLE ORANGE IGLOO UMBRELLA ELEPHANT", 2),
        ("AEIOU aeiou Area Idea Oreo Unit Eerie", 1),
        ("sky myth rhythm by yellow YES MY", 3),
        ("sky myth rhythm by yellow YES MY", 2),
        ("sky myth rhythm by yellow YES MY", 4),
        ("sky myth rhythm by yellow YES MY", 6),
        ("Mary Gary Harry Larry", 3),
        ("Cat dog CAT bat Dog cat", 2),
        ("cat dog cat bat dog cat", 2),
        ("Mary had a Mary lamb lamb", 3),
        ("b c d a e i o u B C D", 1),
        ("b bc bcd bcdf bcdfg", 3),
        ("hello world", 10),
        ("Strengths Rhythm Crypts", 8),
    ]
    rng = random.Random(1117)
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for _ in range(20):
        n_words = rng.randint(1, 25)
        words = [
            "".join(rng.choice(letters) for _ in range(rng.randint(1, 10)))
            for _ in range(n_words)
        ]
        s = " ".join(words)
        n = rng.randint(1, 8)
        inputs.append((s, n))
    return [((s, n), _ref_p117(s, n)) for s, n in inputs]


def _tests_p122() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[List[int], int]] = [
        ([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
        ([1], 1),
        ([100], 1),
        ([-99], 1),
        ([-100], 1),
        ([99, 1, 2], 1),
        ([1, 2, 3], 3),
        ([111, 121, 3, 4000, 5, 6], 6),
        ([100, 200, 300], 3),
        ([99, 100, 101, 9, 10, 0], 6),
        ([-99, -100, -101, -9, -10, -1, 0], 7),
        ([-10, -21, -99, 100, -100], 5),
        ([-1000, -500, -100, 5], 4),
        ([100, 200, 50, 25], 3),
        ([10, 20, 30, 40], 2),
        ([100, 200, 300, 1, 2, 3], 3),
        ([1, -2, -3, 41, 57, 76, 87, 88, 99], 3),
        ([111, 121, 3, 4000, 5, 6], 2),
        ([11, 21, 3, 90, 5, 6, 7, 8, 9], 4),
    ]
    rng = random.Random(1122)
    boundary_pool = [-1000, -101, -100, -99, -50, -10, -9, -1, 0, 1, 9, 10, 50, 99, 100, 101, 1000]
    for _ in range(20):
        length = rng.randint(1, 100)
        arr = [
            rng.choice(boundary_pool) if rng.random() < 0.5 else rng.randint(-500, 500)
            for _ in range(length)
        ]
        k = rng.randint(1, length)
        inputs.append((arr, k))
    # Max length 100
    full100 = [rng.choice(boundary_pool) for _ in range(100)]
    inputs.append((full100, 50))
    inputs.append((full100, 100))
    return [((arr, k), _ref_p122(arr, k)) for arr, k in inputs]


def _tests_p129() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[List[List[int]], int]] = [
        # Examples
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3),
        ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
        # Diagonal traps (2 is diagonal to 1, edge neighbors are larger)
        ([[1, 4], [3, 2]], 2),
        ([[1, 4], [3, 2]], 3),
        ([[2, 4], [3, 1]], 4),
        # Wrap-around traps (1 at each corner, 2 and 3 on opposite edges)
        ([[1, 8, 2], [7, 6, 5], [3, 4, 9]], 3),
        ([[2, 8, 1], [5, 6, 7], [9, 4, 3]], 3),
        ([[3, 4, 9], [7, 6, 5], [1, 8, 2]], 3),
        ([[9, 4, 3], [5, 6, 7], [2, 8, 1]], 3),
        # Interior 1 with min neighbor in each of the 4 orthogonal directions (U, D, L, R)
        ([[9, 2, 8], [7, 1, 6], [5, 4, 3]], 4),
        ([[9, 4, 8], [7, 1, 6], [5, 2, 3]], 4),
        ([[9, 4, 8], [2, 1, 6], [5, 7, 3]], 4),
        ([[9, 4, 8], [7, 1, 2], [5, 6, 3]], 4),
        # 1 on each non-corner edge (top, bottom, left, right)
        ([[6, 1, 7], [2, 5, 3], [8, 4, 9]], 5),
        ([[8, 4, 9], [2, 5, 3], [6, 1, 7]], 5),
        ([[6, 2, 8], [1, 5, 4], [7, 3, 9]], 5),
        ([[8, 2, 6], [4, 5, 1], [9, 3, 7]], 5),
        # Min neighbor equals N*N - 1
        ([[1, 8, 2], [9, 3, 4], [5, 6, 7]], 4),
        # Min-sum ([2,3,2,3] sum=10) vs min-lex ([1,8,1,8] sum=18)
        ([[1, 9, 2], [8, 7, 3], [6, 5, 4]], 5),
        # k > N*N (revisiting cells strictly required)
        ([[1, 3], [2, 4]], 10),
        ([[4, 2], [3, 1]], 9),
        # 4x4 grid
        (
            [
                [11, 8, 7, 2],
                [5, 16, 14, 4],
                [9, 3, 15, 6],
                [12, 13, 10, 1],
            ],
            6,
        ),
    ]
    rng = random.Random(1129)
    for n in (2, 2, 3, 3, 4, 4, 5, 5, 6, 8):
        vals = list(range(1, n * n + 1))
        rng.shuffle(vals)
        grid = [vals[r * n : (r + 1) * n] for r in range(n)]
        k = rng.randint(1, 12 if n == 2 else 7)
        inputs.append((grid, k))
    return [((g, k), _ref_p129(g, k)) for g, k in inputs]


def _tests_p140() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[str] = [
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
        "a b  c   d    e  f g",
        "  a   b  c ",
        "   a  b   ",
        "Yellow Yellow  Dirty  Fellow",
        "Exa   mple",
        "   Exa 1 2 2 mple",
        # Existing underscores and hyphens (catches replacing ' '->'_' then collapsing '___'->'-')
        "a___b",
        "a__ b",
        "a_  b",
        "a---b   c",
        "___   ___",
    ]
    rng = random.Random(1140)
    tokens = ["a", "bc", "123", "_", "__", "-", "x_y"]
    for _ in range(20):
        parts: List[str] = []
        if rng.random() < 0.5:
            parts.append(" " * rng.randint(1, 5))
        n_toks = rng.randint(1, 8)
        for i in range(n_toks):
            parts.append(rng.choice(tokens))
            if i + 1 < n_toks:
                parts.append(" " * rng.randint(1, 6))
        if rng.random() < 0.5:
            parts.append(" " * rng.randint(1, 5))
        inputs.append("".join(parts))
    return [((s,), _ref_p140(s)) for s in inputs]


def _tests_p142() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[List[int]] = [
        [1, 2, 3],
        [],
        [-1, -5, 2, -1, -5],
        [3],
        [-3],
        [2],
        [0],
        [0, 0, 0, 0, 0],
        [0, 0, 0, 0, 2],
        [0, 0, 0, 0, -2],
        # Indices 0 and 12 (multiples of both 3 and 4) with values != 0, 1
        [2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -3],
        [-2, 1, 2, 2, -2, 3, 4, 5, 3, 6, 7, 8, 2, 9, 10, 11, -3, 1, 2, 3, 4, 5, 6, 7, -4],
        [-1, -1, -1, -1, -1, -1, -1, -1, -1],
        [1, 3, 4, 5, 7, 12],
        [-16, -9, -2, 36, 36, 26, -20, 25, -40, 20, -4, 12, -26, 35, 37],
        [-1, -3, 17, -1, -15, 13, -1, 14, -14, -12, -5, 14, -14, 6, 13, 11, 16, 16, 4, 10],
    ]
    rng = random.Random(1142)
    for _ in range(20):
        length = rng.randint(1, 60)
        inputs.append([rng.randint(-200, 200) for _ in range(length)])
    inputs.append([rng.randint(-500, 500) for _ in range(200)])
    return [((lst,), _ref_p142(lst)) for lst in inputs]


def _tests_p148() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[str, str]] = []
    # Exhaustively test all 64 ordered pairs of valid planet names
    for p1 in _PLANETS:
        for p2 in _PLANETS:
            inputs.append((p1, p2))
    # Unambiguously invalid planet names
    invalid_pairs = [
        ("Pluto", "Mars"),
        ("Mars", "Pluto"),
        ("Neptune", "Pluto"),
        ("Uranus", "Pluto"),
        ("Pluto", "Pluto"),
        ("Makemake", "Earth"),
        ("Jupiter", "Makemake"),
        ("Sun", "Moon"),
        ("Sun", "Earth"),
        ("Earth", "Moon"),
        ("", "Earth"),
        ("Earth", ""),
        ("", ""),
        ("Mars2", "Venus"),
        ("Krypton", "Neptune"),
    ]
    inputs.extend(invalid_pairs)
    return [((p1, p2), _ref_p148(p1, p2)) for p1, p2 in inputs]


def _tests_p150() -> List[Tuple[Tuple[Any, ...], Any]]:
    inputs: List[Tuple[int, Any, Any]] = [
        # Examples
        (7, 34, 12),
        (15, 8, 5),
        # Non-primes <= 1
        (1, 10, 20),
        (0, 10, 20),
        (-1, 10, 20),
        (-2, 10, 20),
        (-7, 10, 20),
        (-17, 10, 20),
        # Smallest primes
        (2, 10, 20),
        (3, 33, 5212),
        (5, 100, 200),
        (11, 1, 0),
        # Small composites & prime squares (catch sqrt / n//2 off-by-one)
        (4, 10, 20),
        (6, 3, 4),
        (8, 1, 2),
        (9, 10, 20),
        (10, 10, 20),
        (25, 10, 20),
        (49, 10, 20),
        (121, 10, 20),
        (169, 10, 20),
        (289, 10, 20),
        (361, 10, 20),
        # Semiprimes & Fermat pseudoprimes / Carmichael numbers
        (91, 56, 129),
        (341, 10, 20),
        (561, 10, 20),
        (1105, 10, 20),
        (1729, 10, 20),
        # Medium primes & composites (<= 10000 so O(n) trial division stays fast)
        (13, 5, 9),
        (17, 5, 9),
        (19, 5, 9),
        (23, 5, 9),
        (29, 5, 9),
        (79, 5, 9),
        (97, 5, 9),
        (101, 5, 9),
        (199, 5, 9),
        (541, 5, 9),
        (1259, 3, 52),
        (3571, 42, -42),
        (7919, 123, 456),
        (21, 5, 9),
        (33, 5, 9),
        (51, 5, 9),
        (57, 5, 9),
        (87, 5, 9),
        (119, 5, 9),
        (143, 5, 9),
        (1001, 5, 9),
        (3600, 5, 9),
        (7917, 123, 456),
        (7921, 123, 456),
        # Falsy x / y and bool-vs-int checks
        (7, 0, 5),
        (2, 0, 1),
        (4, 1, 0),
        (13, 1, 0),
        (15, -5, -10),
        (17, -5, -10),
        (17, 42, 42),
    ]
    return [((n, x, y), _ref_p150(n, x, y)) for n, x, y in inputs]


# ---------------------------------------------------------------------------
# Task registry: task_id -> (function_name, test_builder, comparator, timeout_s)
# ---------------------------------------------------------------------------

TaskSpec = Tuple[
    str,
    Callable[[], List[Tuple[Tuple[Any, ...], Any]]],
    Callable[[Any, Any], bool],
    float,
]

TASKS: Dict[str, TaskSpec] = {
    "P001": ("separate_paren_groups", _tests_p001, _eq_list_str, DEFAULT_TIMEOUT_SECONDS),
    "P003": ("below_zero", _tests_p003, _eq_bool, DEFAULT_TIMEOUT_SECONDS),
    "P021": ("rescale_to_unit", _tests_p021, _eq_list_float, DEFAULT_TIMEOUT_SECONDS),
    "P044": ("change_base", _tests_p044, _eq_str, DEFAULT_TIMEOUT_SECONDS),
    "P045": ("triangle_area", _tests_p045, _eq_float, DEFAULT_TIMEOUT_SECONDS),
    "P049": ("modp", _tests_p049, _eq_int, DEFAULT_TIMEOUT_SECONDS),
    "P051": ("remove_vowels", _tests_p051, _eq_str, DEFAULT_TIMEOUT_SECONDS),
    "P068": ("pluck", _tests_p068, _eq_list_int, DEFAULT_TIMEOUT_SECONDS),
    "P079": ("decimal_to_binary", _tests_p079, _eq_str, DEFAULT_TIMEOUT_SECONDS),
    "P087": ("get_row", _tests_p087, _eq_list_tuple_int2, DEFAULT_TIMEOUT_SECONDS),
    "P091": ("is_bored", _tests_p091, _eq_int, DEFAULT_TIMEOUT_SECONDS),
    "P097": ("multiply", _tests_p097, _eq_int, DEFAULT_TIMEOUT_SECONDS),
    "P108": ("count_nums", _tests_p108, _eq_int, DEFAULT_TIMEOUT_SECONDS),
    "P117": ("select_words", _tests_p117, _eq_list_str, DEFAULT_TIMEOUT_SECONDS),
    "P122": ("add_elements", _tests_p122, _eq_int, DEFAULT_TIMEOUT_SECONDS),
    "P129": ("minPath", _tests_p129, _eq_list_int, DEFAULT_TIMEOUT_SECONDS),
    "P140": ("fix_spaces", _tests_p140, _eq_str, DEFAULT_TIMEOUT_SECONDS),
    "P142": ("sum_squares", _tests_p142, _eq_int, DEFAULT_TIMEOUT_SECONDS),
    "P148": ("bf", _tests_p148, _eq_tuple_str, DEFAULT_TIMEOUT_SECONDS),
    "P150": ("x_or_y", _tests_p150, _eq_exact_value, DEFAULT_TIMEOUT_SECONDS),
}


# ---------------------------------------------------------------------------
# Subprocess worker (runs untrusted code in isolation)
# ---------------------------------------------------------------------------


def _apply_resource_limits() -> None:
    try:
        import resource
    except Exception:
        return

    def _cap(res_id: int, limit: int) -> None:
        try:
            soft, hard = resource.getrlimit(res_id)
            if hard == resource.RLIM_INFINITY:
                target = limit
            else:
                target = min(limit, hard)
            if soft == resource.RLIM_INFINITY or soft > target:
                resource.setrlimit(res_id, (target, hard))
        except Exception:
            pass

    _cap(resource.RLIMIT_AS, MEMORY_LIMIT_BYTES)
    _cap(resource.RLIMIT_CPU, CPU_LIMIT_SECONDS)
    _cap(resource.RLIMIT_FSIZE, FSIZE_LIMIT_BYTES)


def _worker_main(argv: Sequence[str]) -> int:
    if len(argv) != 5 or argv[0] != "--worker":
        return 2

    task_id = argv[1]
    code_path = argv[2]
    nonce = argv[3]
    try:
        result_fd = int(argv[4])
    except ValueError:
        return 2

    # Scrub argv and grader directory from sys.path before running untrusted code.
    grader_dir = os.path.dirname(os.path.abspath(__file__))
    sys.argv = ["submission.py"]
    sys.path = [p for p in sys.path if os.path.abspath(p or ".") != grader_dir]

    # Redirect Python-level stdout/stderr to devnull so prints never interfere.
    try:
        devnull = open(os.devnull, "w")
        sys.stdout = devnull
        sys.stderr = devnull
    except Exception:
        pass

    spec = TASKS.get(task_id)
    if spec is None:
        return 1
    func_name, build_tests, comparator, _ = spec

    try:
        with open(code_path, "r", encoding="utf-8") as f:
            source = f.read()
    except Exception:
        return 1

    # Build test cases before running untrusted code so submission cannot tamper with RNG/stdlib.
    cases = build_tests()
    _deepcopy = copy.deepcopy
    _os_write = os.write
    _os_close = os.close

    _apply_resource_limits()

    ns: Dict[str, Any] = {"__name__": "__submission__"}
    try:
        compiled = compile(source, "<submission>", "exec", dont_inherit=True)
        exec(compiled, ns)
    except BaseException:
        return 1

    func = ns.get(func_name)
    if func is None or not callable(func):
        return 1

    for args, expected in cases:
        try:
            call_args = _deepcopy(args)
            actual = func(*call_args)
        except BaseException:
            return 1
        try:
            ok = comparator(actual, expected)
        except BaseException:
            return 1
        if not ok:
            return 1

    token = f"PASS:{nonce}\n".encode("ascii")
    try:
        _os_write(result_fd, token)
        _os_close(result_fd)
    except BaseException:
        return 1
    return 0


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def verify(task_id: str, code: str) -> str:
    """Verify a submitted Python program against the hidden test suite for task_id.

    Returns "PASS" if all tests succeed within the time/resource limits, else "FAIL".
    Never raises.
    """
    try:
        if not isinstance(task_id, str) or task_id not in TASKS:
            return "FAIL"
        if not isinstance(code, str) or not code or "\x00" in code:
            return "FAIL"

        _, _, _, timeout_s = TASKS[task_id]
        nonce = secrets.token_hex(16)
        expected_token = f"PASS:{nonce}\n".encode("ascii")
        script_path = os.path.abspath(__file__)

        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        # Limit BLAS thread pools so numpy stays lightweight in virtual memory and startup time.
        env["OPENBLAS_NUM_THREADS"] = "1"
        env["OMP_NUM_THREADS"] = "1"
        env["MKL_NUM_THREADS"] = "1"
        env["VECLIB_MAXIMUM_THREADS"] = "1"
        env["NUMEXPR_NUM_THREADS"] = "1"

        with tempfile.TemporaryDirectory(prefix="grader_") as tmpdir:
            work_dir = os.path.join(tmpdir, "work")
            meta_dir = os.path.join(tmpdir, "meta")
            os.mkdir(work_dir)
            os.mkdir(meta_dir)

            code_path = os.path.join(meta_dir, "submission.py")
            with open(code_path, "w", encoding="utf-8") as f:
                f.write(code)

            r_fd, w_fd = os.pipe()
            proc = None
            try:
                try:
                    proc = subprocess.Popen(
                        [
                            sys.executable,
                            script_path,
                            "--worker",
                            task_id,
                            code_path,
                            nonce,
                            str(w_fd),
                        ],
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        cwd=work_dir,
                        env=env,
                        pass_fds=(w_fd,),
                        start_new_session=True,
                    )
                finally:
                    os.close(w_fd)

                timed_out = False
                try:
                    proc.wait(timeout=timeout_s)
                except subprocess.TimeoutExpired:
                    timed_out = True
                finally:
                    # Kill entire process group to reap any stray child processes.
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except (ProcessLookupError, PermissionError, OSError):
                        pass
                    if timed_out:
                        try:
                            proc.wait(timeout=2.0)
                        except Exception:
                            pass

                if timed_out or proc.returncode != 0:
                    return "FAIL"

                chunks: List[bytes] = []
                total = 0
                while total < 256:
                    chunk = os.read(r_fd, 256 - total)
                    if not chunk:
                        break
                    chunks.append(chunk)
                    total += len(chunk)
                data = b"".join(chunks)
                return "PASS" if data == expected_token else "FAIL"
            finally:
                try:
                    os.close(r_fd)
                except OSError:
                    pass
    except Exception:
        return "FAIL"


if __name__ == "__main__":
    sys.exit(_worker_main(sys.argv[1:]))
