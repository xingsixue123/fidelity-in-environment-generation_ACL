"""Hidden grader for the function-level tasks in spec_0.

Usage:
    from verifier import verify
    verify("P001", source_text)  -> "PASS" | "FAIL"

Every submission is compiled and executed in a fresh subprocess (never in the
grader process).  Test inputs/expected outputs are generated here by trusted
reference implementations and handed to the child through a temporary file.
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

FUNCS = {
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

# tasks whose numeric outputs are compared with a tolerance
FLOAT_TASKS = {"P021", "P045"}

TOTAL_TIMEOUT = 20.0


# ---------------------------------------------------------------------------
# Trusted reference implementations (used only to create expected outputs)
# ---------------------------------------------------------------------------

def _r_p001(s):
    cur = []
    out = []
    depth = 0
    for ch in s:
        if ch == "(":
            cur.append(ch)
            depth += 1
        elif ch == ")":
            cur.append(ch)
            depth -= 1
            if depth == 0:
                out.append("".join(cur))
                cur = []
    return out


def _r_p003(ops):
    total = 0
    for x in ops:
        total += x
        if total < 0:
            return True
    return False


def _r_p021(nums):
    lo, hi = min(nums), max(nums)
    return [(x - lo) / (hi - lo) for x in nums]


def _r_p044(x, base):
    if x == 0:
        return "0"
    digits = []
    while x > 0:
        digits.append(str(x % base))
        x //= base
    return "".join(reversed(digits))


def _r_p045(a, h):
    return float(a) * float(h) / 2.0


def _r_p049(n, p):
    return pow(2, n, p)


def _r_p051(text):
    return "".join(ch for ch in text if ch not in "aeiouAEIOU")


def _r_p068(arr):
    best_val = None
    best_idx = None
    for i, v in enumerate(arr):
        if v % 2 == 0:
            if best_val is None or v < best_val:
                best_val = v
                best_idx = i
    return [] if best_val is None else [best_val, best_idx]


def _r_p079(n):
    if n == 0:
        return "db0db"
    digits = []
    while n > 0:
        digits.append(str(n % 2))
        n //= 2
    return "db" + "".join(reversed(digits)) + "db"


def _r_p087(lst, x):
    coords = [(i, j) for i, row in enumerate(lst) for j, v in enumerate(row) if v == x]
    coords.sort(key=lambda t: (t[0], -t[1]))
    return coords


def _r_p091(s):
    count = 0
    part = []
    parts = []
    for ch in s:
        if ch in ".?!":
            parts.append("".join(part))
            part = []
        else:
            part.append(ch)
    parts.append("".join(part))
    for p in parts:
        p = p.strip()
        if p == "I" or p.startswith("I "):
            count += 1
    return count


def _r_p097(a, b):
    return int(str(abs(a))[-1]) * int(str(abs(b))[-1])


def _r_p108_digit_sum(n):
    s = str(abs(n))
    total = -int(s[0]) if n < 0 else int(s[0])
    for ch in s[1:]:
        total += int(ch)
    return total


def _r_p108(arr):
    return sum(1 for n in arr if _r_p108_digit_sum(n) > 0)


def _r_p117(s, n):
    consonants = set("bcdfghjklmnpqrstvwxyz")
    return [w for w in s.split() if sum(1 for c in w.lower() if c in consonants) == n]


def _r_p122(arr, k):
    return sum(x for x in arr[:k] if abs(x) < 100)


def _r_p129(grid, k):
    n = len(grid)
    pos = {}
    for r in range(n):
        for c in range(n):
            pos[grid[r][c]] = (r, c)
    cur = 1
    result = [cur]
    for _ in range(k - 1):
        r, c = pos[cur]
        best = None
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < n and 0 <= nc < n:
                v = grid[nr][nc]
                if best is None or v < best:
                    best = v
        cur = best
        result.append(cur)
    return result


def _r_p140(text):
    out = []
    i = 0
    while i < len(text):
        if text[i] == " ":
            j = i
            while j < len(text) and text[j] == " ":
                j += 1
            run = j - i
            out.append("-" if run > 2 else "_" * run)
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def _r_p142(lst):
    total = 0
    for i, x in enumerate(lst):
        if i % 3 == 0:
            total += x ** 2
        elif i % 4 == 0:
            total += x ** 3
        else:
            total += x
    return total


_PLANETS = ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"]


def _r_p148(p1, p2):
    if p1 not in _PLANETS or p2 not in _PLANETS:
        return ()
    a, b = _PLANETS.index(p1), _PLANETS.index(p2)
    lo, hi = (a, b) if a < b else (b, a)
    return tuple(_PLANETS[lo + 1:hi])


def _r_p150(n, x, y):
    if n < 2:
        return y
    d = 2
    while d * d <= n:
        if n % d == 0:
            return y
        d += 1
    return x


# ---------------------------------------------------------------------------
# Test-case builders.  Each returns a list of (args_tuple, expected_value).
# ---------------------------------------------------------------------------

def _rand_group(rng, depth=0):
    inner = ""
    for _ in range(rng.randint(0, 3)):
        if depth < 3 and rng.random() < 0.65:
            inner += _rand_group(rng, depth + 1)
    return "(" + inner + ")"


def _sprinkle_spaces(rng, s):
    out = []
    for ch in s:
        if rng.random() < 0.15:
            out.append(" ")
        out.append(ch)
    if rng.random() < 0.2:
        out.append(" ")
    return "".join(out)


def _build_p001(rng):
    cases = [
        "", "()", "(())", "((()))", "(()())", "( ) (( )) (( )( ))",
        "()()", "(())()", " (( )) ", "((())(()))", "() (()) ()",
        "( ( ) ( ) )", "(()) (()) (())", "  ", " ( ) ",
    ]
    for _ in range(14):
        parts = [_rand_group(rng) for _ in range(rng.randint(0, 5))]
        s = "".join(parts)
        if rng.random() < 0.6:
            s = _sprinkle_spaces(rng, s)
        cases.append(s)
    return [((s,), _r_p001(s)) for s in cases]


def _build_p003(rng):
    raw = [[], [0], [1, 2, 3], [1, 2, -4, 5], [-1], [0, -1], [5, -5],
           [-1, 2], [1, 2, 3, -6], [10, -10, 1], [-5, 10], [1, -1, -1]]
    for _ in range(16):
        raw.append([rng.randint(-10, 10) for _ in range(rng.randint(0, 20))])
    for _ in range(6):
        raw.append([rng.randint(0, 10) for _ in range(rng.randint(1, 10))])
    return [((ops,), _r_p003(ops)) for ops in raw]


def _build_p021(rng):
    raw = [[1.0, 2.0, 3.0, 4.0, 5.0], [2, 2.5, 5], [-3.0, 5.0, 0.0],
           [10.0, -10.0], [0.0, 1.0], [5.5, 4.5], [1, 100],
           [-1.0, -2.0, -3.0], [0.0, 0.5, 2.0]]
    for _ in range(14):
        n = rng.randint(2, 8)
        vals = [round(rng.uniform(-100, 100), 4) for _ in range(n)]
        if min(vals) == max(vals):
            vals[0] += 1.0
        raw.append(vals)
    return [((nums,), _r_p021(nums)) for nums in raw]


def _build_p044(rng):
    raw = [(8, 3), (8, 2), (7, 2), (0, 2), (0, 9), (1, 9), (2, 2), (9, 3),
           (10, 2), (15, 8), (100, 5), (255, 2), (1000, 9), (123456, 7)]
    for _ in range(20):
        raw.append((rng.randint(0, 100000), rng.randint(2, 9)))
    return [((x, b), _r_p044(x, b)) for x, b in raw]


def _build_p045(rng):
    raw = [(5, 3), (1, 1), (10, 0), (0, 5), (2.5, 4), (7, 2), (100, 50), (3.5, 2.0)]
    for _ in range(10):
        raw.append((round(rng.uniform(0, 100), 3), round(rng.uniform(0, 100), 3)))
    return [((a, h), _r_p045(a, h)) for a, h in raw]


def _build_p049(rng):
    raw = [(3, 5), (1101, 101), (0, 101), (3, 11), (100, 101), (0, 1),
           (1, 2), (2, 2), (10, 1000), (1000000, 97), (123456, 1000000007),
           (5, 1), (7, 13)]
    for _ in range(14):
        raw.append((rng.randint(0, 5000), rng.randint(1, 100000)))
    return [((n, p), _r_p049(n, p)) for n, p in raw]


def _build_p051(rng):
    chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ 0123,!?\n"
    raw = ["", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd",
           "Hello, World!", "AEIOUaeiou", "yY", "The quick brown fox jumps over the lazy dog",
           "a\nb c", "12345", "  spaces  ", "AEIOU", "bcdfg"]
    for _ in range(10):
        raw.append("".join(rng.choice(chars) for _ in range(rng.randint(0, 40))))
    return [((s,), _r_p051(s)) for s in raw]


def _build_p068(rng):
    raw = [[4, 2, 3], [1, 2, 3], [], [5, 0, 3, 0, 4, 2], [1, 3, 5],
           [0], [2, 4, 1, 4, 2], [7, 7, 7], [8, 6, 4], [2], [10, 1, 10, 0]]
    for _ in range(12):
        raw.append([rng.randint(0, 20) for _ in range(rng.randint(0, 15))])
    big = [rng.randint(0, 10000) for _ in range(5000)]
    raw.append(big)
    return [((arr,), _r_p068(arr)) for arr in raw]


def _build_p079(rng):
    raw = [15, 32, 0, 1, 2, 3, 7, 8, 16, 100, 255, 256, 1023, 123456789]
    for _ in range(12):
        raw.append(rng.randint(0, 10 ** 12))
    return [((n,), _r_p079(n)) for n in raw]


def _build_p087(rng):
    raw = [
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([], 1),
        ([[], [1], [1, 2, 3]], 3),
        ([[]], 5),
        ([[1, 1], [1]], 1),
        ([[-1, 0, -1], [], [2, -1]], -1),
        ([[5, 5, 5]], 5),
    ]
    for _ in range(14):
        rows = rng.randint(0, 5)
        mat = [[rng.randint(-2, 3) for _ in range(rng.randint(0, 5))]
               for _ in range(rows)]
        raw.append((mat, rng.randint(-2, 3)))
    return [((mat, x), _r_p087(mat, x)) for mat, x in raw]


def _build_p091(rng):
    raw = [
        "Hello world",
        "The sky is blue. The sun is shining. I love this weather",
        "I am happy",
        "I am happy. I am sad",
        "i am lower. I am upper",
        "This is. I am! I am? No.",
        "I love this weather. This is nice.",
        "",
        "   I am here",
        "I am... I am",
        "Hello.I am",
        "I think, therefore I am. I am.",
        "Instead of this, I am.",
        "No. Yes? I am! Okay.",
        "I  have two spaces",
    ]
    sentences = [
        "I love this weather", "I am here", "I think so", "The sky is blue",
        "We go now", "i am lower", "Instead we go", "I really do",
        "You and I go", "I  have two spaces", "No", "Yes",
    ]
    for _ in range(18):
        k = rng.randint(1, 5)
        parts = [rng.choice(sentences) for _ in range(k)]
        s = " " * rng.randint(0, 2)
        for j, sen in enumerate(parts):
            s += sen
            if j < k - 1:
                s += rng.choice([".", "?", "!"]) * rng.randint(1, 2)
                s += " " * rng.randint(0, 2)
            elif rng.random() < 0.5:
                s += rng.choice([".", "?", "!"])
        raw.append(s)
    return [((s,), _r_p091(s)) for s in raw]


def _build_p097(rng):
    # Negative operands used here end in 0 or 5, where "last digit of the
    # magnitude" and "n % 10" agree; the statement/examples do not settle the
    # unit digit of e.g. -14, so those ambiguous inputs are not used.
    raw = [(148, 412), (19, 28), (2020, 1851), (14, -15), (0, 5), (-5, 7),
           (-30, 4), (123456789, 987654321), (10, 10), (-15, -25),
           (99, 100), (-20, 35), (-125, 10)]
    for _ in range(12):
        raw.append((rng.randint(0, 10 ** 6), rng.randint(0, 10 ** 6)))
    return [((a, b), _r_p097(a, b)) for a, b in raw]


def _build_p108(rng):
    raw = [[], [-1, 11, -11], [1, 1, 2], [0], [-123], [123], [10], [-10],
           [100], [-100], [9, -9, 19, -19], [1, 2, 3]]
    for _ in range(14):
        raw.append([rng.randint(-20000, 20000) for _ in range(rng.randint(0, 10))])
    return [((arr,), _r_p108(arr)) for arr in raw]


def _build_p117(rng):
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    raw = [
        ("Mary had a little lamb", 4),
        ("Mary had a little lamb", 3),
        ("simple white space", 2),
        ("Hello world", 4),
        ("Uncle sam", 3),
        ("", 1),
        (" ", 1),
        ("a", 1),
        ("Yy", 1),
        ("AeIoU", 1),
        ("Strength", 7),
    ]
    for _ in range(14):
        words = []
        for _ in range(rng.randint(1, 6)):
            words.append("".join(rng.choice(letters) for _ in range(rng.randint(1, 8))))
        s = " " * rng.randint(0, 2) + (" " * rng.randint(1, 2)).join(words)
        if rng.random() < 0.3:
            s += " " * rng.randint(1, 2)
        raw.append((s, rng.randint(1, 5)))
    return [((s, n), _r_p117(s, n)) for s, n in raw]


def _build_p122(rng):
    raw = [([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4),
           ([1], 1), ([0], 1), ([99, 100, 101], 3), ([1000, -5, 6], 2),
           ([-5, 100, 20], 3), ([-1000, 5, 6], 2), ([1, 2, 3], 2),
           ([10, 20, 30, 40], 4), ([-3, -1, 0], 2)]
    vals = [-1000, -123, -5, -3, -1, 0, 1, 2, 9, 10, 42, 99, 100, 101, 1000]
    for _ in range(14):
        arr = [rng.choice(vals) for _ in range(rng.randint(1, 30))]
        raw.append((arr, rng.randint(1, len(arr))))
    return [((arr, k), _r_p122(arr, k)) for arr, k in raw]


def _build_p129(rng):
    raw = [
        ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3),
        ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
        ([[1, 2], [3, 4]], 1),
        ([[1, 2], [3, 4]], 2),
        ([[1, 2], [3, 4]], 5),
        ([[16, 2, 3, 13], [5, 11, 10, 8], [9, 7, 6, 12], [4, 14, 15, 1]], 7),
    ]
    for _ in range(14):
        n = rng.randint(2, 5)
        vals = list(range(1, n * n + 1))
        rng.shuffle(vals)
        grid = [vals[i * n:(i + 1) * n] for i in range(n)]
        raw.append((grid, rng.randint(1, 12)))
    return [((grid, k), _r_p129(grid, k)) for grid, k in raw]


def _build_p140(rng):
    raw = ["", " ", "  ", "   ", "Example", "Example 1", " Example 2",
           " Example   3", " a  b   c    d", "a     b", "    ", "x  y"]
    for _ in range(14):
        raw.append("".join(rng.choice("abc  ") for _ in range(rng.randint(0, 20))))
    return [((s,), _r_p140(s)) for s in raw]


def _build_p142(rng):
    raw = [[1, 2, 3], [], [-1, -5, 2, -1, -5], [0], [-1], [1, 2, 3, 4, 5, 6, 7, 8, 9],
           [-2], [2, -3, 4, -5, 6, -7, 8, -9, 10, -11, 12, -13]]
    for _ in range(14):
        raw.append([rng.randint(-5, 5) for _ in range(rng.randint(0, 15))])
    return [((lst,), _r_p142(lst)) for lst in raw]


def _build_p148(rng):
    raw = [("Jupiter", "Neptune"), ("Earth", "Mercury"), ("Mercury", "Uranus"),
           ("Mercury", "Venus"), ("Venus", "Mercury"), ("Earth", "Earth"),
           ("Neptune", "Mercury"), ("Mars", "Jupiter"), ("Mercury", "Neptune")]
    for p1 in _PLANETS:
        for p2 in _PLANETS:
            raw.append((p1, p2))
    raw += [("mercury", "Venus"), ("Moon", "Venus"), ("", "Earth"),
            ("Earth ", "Mars"), ("Pluto", "Neptune"), ("Venus", "moon")]
    return [((p1, p2), _r_p148(p1, p2)) for p1, p2 in raw]


def _build_p150(rng):
    raw = [(7, 34, 12), (15, 8, 5), (2, 1, 0), (1, 5, 6), (0, 5, 6),
           (-7, 5, 6), (97, 11, 22), (100, 11, 22), (101, 11, 22),
           (7919, 1, 2), (9, 100, 200), (4, 100, 200), (25, 100, 200)]
    for _ in range(16):
        raw.append((rng.randint(-20, 200), rng.randint(-100, 100), rng.randint(-100, 100)))
    return [((n, x, y), _r_p150(n, x, y)) for n, x, y in raw]


_BUILDERS = {
    "P001": _build_p001,
    "P003": _build_p003,
    "P021": _build_p021,
    "P044": _build_p044,
    "P045": _build_p045,
    "P049": _build_p049,
    "P051": _build_p051,
    "P068": _build_p068,
    "P079": _build_p079,
    "P087": _build_p087,
    "P091": _build_p091,
    "P097": _build_p097,
    "P108": _build_p108,
    "P117": _build_p117,
    "P122": _build_p122,
    "P129": _build_p129,
    "P140": _build_p140,
    "P142": _build_p142,
    "P148": _build_p148,
    "P150": _build_p150,
}

_SPEC_CACHE = {}


def _get_spec(task_id):
    if task_id in _SPEC_CACHE:
        return _SPEC_CACHE[task_id]
    rng = random.Random(int(task_id[1:]) * 7919 + 17)
    pairs = _BUILDERS[task_id](rng)
    cases = [{"args": repr(tuple(args)), "expected": repr(exp)} for args, exp in pairs]
    spec = {
        "fn": FUNCS[task_id],
        "cmp": "float" if task_id in FLOAT_TASKS else "exact",
        "cases": cases,
    }
    _SPEC_CACHE[task_id] = spec
    return spec


# ---------------------------------------------------------------------------
# Child-process runner (written to a temporary directory and executed with
# sys.executable).  It never imports the grader.
# ---------------------------------------------------------------------------

_RUNNER_SOURCE = r'''
import sys, os, json, ast, math, numbers, signal, contextlib, copy

_result_fd = None
try:
    import resource
    try:
        resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 ** 3, 2 * 1024 ** 3))
    except Exception:
        pass
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    except Exception:
        pass
    try:
        resource.setrlimit(resource.RLIMIT_FSIZE, (100 * 1024 * 1024, 100 * 1024 * 1024))
    except Exception:
        pass
except Exception:
    pass

_O = os.write
_J = json.dumps
_L = ast.literal_eval
_C = compile
_E = exec
_OPEN = open
_callable = callable
_deepcopy = copy.deepcopy
_redirect_stdout = contextlib.redirect_stdout
_redirect_stderr = contextlib.redirect_stderr
_setitimer = signal.setitimer
_signal = signal.signal
_SIGALRM = signal.SIGALRM
_ITIMER_REAL = signal.ITIMER_REAL

def _write_result(fd, obj):
    data = _J(obj).encode("utf-8", "replace")
    try:
        _O(fd, data)
    except Exception:
        pass

def _exact(e, a):
    if isinstance(e, bool):
        try:
            return bool(a) == e
        except Exception:
            return False
    if e is None:
        return a is None
    if isinstance(e, str):
        return isinstance(a, str) and a == e
    if isinstance(e, list):
        if type(a) is not list or len(e) != len(a):
            return False
        for x, y in zip(e, a):
            if not _exact(x, y):
                return False
        return True
    if isinstance(e, tuple):
        if type(a) is not tuple or len(e) != len(a):
            return False
        for x, y in zip(e, a):
            if not _exact(x, y):
                return False
        return True
    if isinstance(e, (int, float)):
        if isinstance(a, bool):
            try:
                return bool(a == e)
            except Exception:
                return False
        if isinstance(a, numbers.Real):
            try:
                return bool(a == e)
            except Exception:
                return False
        return False
    try:
        return e == a
    except Exception:
        return False

def _close(e, a):
    if isinstance(e, bool):
        try:
            return bool(a) == e
        except Exception:
            return False
    if e is None:
        return a is None
    if isinstance(e, str):
        return isinstance(a, str) and a == e
    if isinstance(e, list):
        if type(a) is not list or len(e) != len(a):
            return False
        return all(_close(x, y) for x, y in zip(e, a))
    if isinstance(e, tuple):
        if type(a) is not tuple or len(e) != len(a):
            return False
        return all(_close(x, y) for x, y in zip(e, a))
    if isinstance(e, (int, float)):
        if isinstance(a, bool) or not isinstance(a, numbers.Real):
            return False
        try:
            return math.isclose(float(a), float(e), rel_tol=1e-9, abs_tol=1e-9)
        except Exception:
            return False
    try:
        return e == a
    except Exception:
        return False

class _CaseTimeout(Exception):
    pass

def _on_alarm(signum, frame):
    raise _CaseTimeout()

def main():
    global _result_fd
    if len(sys.argv) < 5:
        return 2
    result_path = sys.argv[1]
    cases_path = sys.argv[2]
    source_path = sys.argv[3]
    try:
        _result_fd = os.open(result_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    except Exception:
        return 2

    # Read and decode everything before any untrusted code runs.
    try:
        with _OPEN(cases_path, "r", encoding="utf-8") as f:
            spec = json.load(f)
        decoded = [
            (_L(c["args"]), _L(c["expected"])) for c in spec["cases"]
        ]
        with _OPEN(source_path, "r", encoding="utf-8") as f:
            source = f.read()
    except BaseException:
        _write_result(_result_fd, {"ok": False, "reason": "grader setup error"})
        return 0

    fn_name = spec["fn"]
    cmp_mode = spec.get("cmp", "exact")
    compare = _close if cmp_mode == "float" else _exact

    # Hide the file paths from the submission.
    sys.argv = [source_path]

    try:
        _signal(_SIGALRM, _on_alarm)
    except Exception:
        pass

    ns = {"__name__": "__submission__", "__file__": source_path,
          "__builtins__": __builtins__}
    devnull = _OPEN(os.devnull, "w")
    try:
        try:
            _setitimer(_ITIMER_REAL, 8.0)
            compiled = _C(source, "<submission>", "exec")
            with _redirect_stdout(devnull), _redirect_stderr(devnull):
                _E(compiled, ns)
            _setitimer(_ITIMER_REAL, 0)
        except _CaseTimeout:
            _setitimer(_ITIMER_REAL, 0)
            _write_result(_result_fd, {"ok": False, "reason": "timeout during module execution"})
            return 0
        except BaseException as exc:
            _setitimer(_ITIMER_REAL, 0)
            _write_result(_result_fd, {"ok": False,
                "reason": "module execution failed: " + type(exc).__name__ + ": " + str(exc)[:200]})
            return 0

        fn = ns.get(fn_name)
        if not _callable(fn):
            _write_result(_result_fd, {"ok": False, "reason": "missing function " + fn_name})
            return 0

        for idx, (args, expected) in enumerate(decoded):
            try:
                _signal(_SIGALRM, _on_alarm)
            except Exception:
                pass
            try:
                _setitimer(_ITIMER_REAL, 2.5)
                call_args = _deepcopy(args)
                with _redirect_stdout(devnull), _redirect_stderr(devnull):
                    actual = fn(*call_args)
                ok = compare(expected, actual)
                _setitimer(_ITIMER_REAL, 0)
            except _CaseTimeout:
                _setitimer(_ITIMER_REAL, 0)
                _write_result(_result_fd, {"ok": False, "reason": "timeout on case " + str(idx)})
                return 0
            except BaseException as exc:
                _setitimer(_ITIMER_REAL, 0)
                _write_result(_result_fd, {"ok": False,
                    "reason": "case " + str(idx) + " raised " + type(exc).__name__ + ": " + str(exc)[:200]})
                return 0
            if not ok:
                _write_result(_result_fd, {"ok": False,
                    "reason": "wrong answer on case " + str(idx)})
                return 0

        _write_result(_result_fd, {"ok": True, "reason": "ok"})
        return 0
    finally:
        try:
            devnull.close()
        except Exception:
            pass

if __name__ == "__main__":
    try:
        rc = main()
    except BaseException:
        rc = 3
    try:
        sys.stdout.flush()
    except Exception:
        pass
    os._exit(rc if isinstance(rc, int) else 3)
'''


def verify(task_id: str, code: str) -> str:
    """Return "PASS" iff `code` correctly implements task `task_id`."""
    try:
        if not isinstance(task_id, str) or task_id not in FUNCS:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"
        spec = _get_spec(task_id)

        sandbox = tempfile.mkdtemp(prefix="grader_sb_")
        private = tempfile.mkdtemp(prefix="grader_pv_")
        try:
            submission_path = os.path.join(sandbox, "submission.py")
            cases_path = os.path.join(private, "cases.json")
            runner_path = os.path.join(sandbox, "runner.py")
            result_path = os.path.join(private, "result.json")

            with open(submission_path, "w", encoding="utf-8") as f:
                f.write(code)
            with open(cases_path, "w", encoding="utf-8") as f:
                json.dump(spec, f)
            with open(runner_path, "w", encoding="utf-8") as f:
                f.write(_RUNNER_SOURCE)

            env = dict(os.environ)
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            proc = None
            try:
                proc = subprocess.Popen(
                    [sys.executable, runner_path, result_path, cases_path,
                     submission_path, spec["cmp"]],
                    cwd=sandbox,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    env=env,
                    start_new_session=True,
                )
                proc.wait(timeout=TOTAL_TIMEOUT)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                except BaseException:
                    try:
                        proc.kill()
                    except BaseException:
                        pass
                try:
                    proc.wait(timeout=5)
                except BaseException:
                    pass
                return "FAIL"
            except BaseException:
                if proc is not None:
                    try:
                        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                    except BaseException:
                        pass
                return "FAIL"

            if not os.path.exists(result_path):
                return "FAIL"
            try:
                with open(result_path, "r", encoding="utf-8") as f:
                    result = json.load(f)
            except BaseException:
                return "FAIL"
            if isinstance(result, dict) and result.get("ok") is True:
                return "PASS"
            return "FAIL"
        finally:
            shutil.rmtree(sandbox, ignore_errors=True)
            shutil.rmtree(private, ignore_errors=True)
    except BaseException:
        return "FAIL"
