"""Hidden grader for the function-level coding tasks in spec_2.

Public API:
    verify(task_id: str, code: str) -> "PASS" | "FAIL"

The submitted source is only ever executed inside a fresh subprocess
(``sys.executable``).  The grader process itself never execs untrusted code.
Expected values are produced by trusted reference implementations below.
"""

import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile


# ---------------------------------------------------------------------------
# Reference implementations (trusted).  Each takes the positional arguments
# for one test case and returns the expected result.
# ---------------------------------------------------------------------------

def string_sequence(n):
    return " ".join(str(i) for i in range(n + 1))


_WORDS = "zero one two three four five six seven eight nine".split()
_WORD_INDEX = {w: i for i, w in enumerate(_WORDS)}


def sort_numbers(numbers):
    return " ".join(sorted(numbers.split(), key=_WORD_INDEX.__getitem__))


def concatenate(strings):
    return "".join(strings)


def max_element(l):
    return max(l)


def pairs_sum_to_zero(l):
    seen = set()
    for x in l:
        if -x in seen:
            return True
        seen.add(x)
    return False


def median(l):
    s = sorted(l)
    n = len(s)
    mid = n // 2
    if n % 2 == 1:
        return s[mid]
    return (s[mid - 1] + s[mid]) / 2


def add(x, y):
    return x + y


def fib(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def vowels_count(s):
    count = 0
    last = len(s) - 1
    for i, ch in enumerate(s):
        c = ch.lower()
        if c in "aeiou":
            count += 1
        elif c == "y" and i == last:
            count += 1
    return count


def _prime_factor_count(a):
    if a < 2:
        return 0
    n = a
    count = 0
    d = 2
    while d * d <= n:
        while n % d == 0:
            n //= d
            count += 1
        d += 1
    if n > 1:
        count += 1
    return count


def is_multiply_prime(a):
    return _prime_factor_count(a) == 3


def _integer_cbrt(a):
    # a >= 0
    r = int(round(a ** (1.0 / 3.0)))
    if r < 0:
        r = 0
    while (r + 1) ** 3 <= a:
        r += 1
    while r ** 3 > a:
        r -= 1
    return r


def iscube(a):
    a = abs(a)
    r = _integer_cbrt(a)
    return r ** 3 == a


def check_dict_case(d):
    if not d:
        return False
    all_lower = all(isinstance(k, str) and k.islower() for k in d.keys())
    all_upper = all(isinstance(k, str) and k.isupper() for k in d.keys())
    return all_lower or all_upper


def even_odd_palindrome(n):
    even = odd = 0
    for x in range(1, n + 1):
        s = str(x)
        if s == s[::-1]:
            if x % 2 == 0:
                even += 1
            else:
                odd += 1
    return (even, odd)


def histogram(test):
    counts = {}
    for tok in test.split():
        counts[tok] = counts.get(tok, 0) + 1
    if not counts:
        return {}
    top = max(counts.values())
    return {k: v for k, v in counts.items() if v == top}


def _popcount(x):
    return bin(x).count("1")


def sort_array(arr):
    return sorted(arr, key=lambda x: (_popcount(x), x))


def solution(lst):
    total = 0
    for i in range(0, len(lst), 2):
        if lst[i] % 2 != 0:
            total += lst[i]
    return total


def split_words(txt):
    if any(ch in txt for ch in (" ", "\n", "\r", "\t")):
        return txt.split()
    if "," in txt:
        return txt.split(",")
    return sum(1 for ch in txt if ch.islower() and (ord(ch) - ord("a")) % 2 == 1)


def digits(n):
    product = 1
    found_odd = False
    for ch in str(n):
        d = int(ch)
        if d % 2 == 1:
            product *= d
            found_odd = True
    return product if found_odd else 0


def is_nested(string):
    # Same behaviour as the supplied reference solution.
    for i in range(len(string)):
        if string[i] == "]":
            continue
        depth = 0
        max_depth = 0
        for j in range(i, len(string)):
            if string[j] == "[":
                depth += 1
            else:
                depth -= 1
            max_depth = max(max_depth, depth)
            if depth == 0:
                if max_depth >= 2:
                    return True
                break
    return False


def do_algebra(operator, operand):
    parts = [str(operand[0])]
    for op, value in zip(operator, operand[1:]):
        parts.append(op)
        parts.append(str(value))
    expr = " ".join(parts)
    return eval(expr, {"__builtins__": {}}, {})


# ---------------------------------------------------------------------------
# Test-case construction.  A fixed seed keeps the extra (anti-hardcoding)
# cases deterministic.
# ---------------------------------------------------------------------------

_RNG = random.Random(20240517)


def _build_cases():
    cases = {}

    ns = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 15, 20, 25, 50, 99]
    ns += [_RNG.randint(0, 200) for _ in range(10)]
    cases["P015"] = [(n,) for n in ns]

    p019 = [
        "three one five",
        "zero",
        "nine",
        "zero one two three four five six seven eight nine",
        "nine eight seven six five four three two one zero",
        "one one two two",
        "five four three two one zero",
        "two three",
        "eight six seven",
        "zero zero zero",
        "four six five",
    ]
    for _ in range(8):
        k = _RNG.randint(1, 6)
        p019.append(" ".join(_RNG.choice(_WORDS) for _ in range(k)))
    cases["P019"] = [(s,) for s in p019]

    p028 = [
        [],
        ["a"],
        ["a", "b", "c"],
        ["hello", " ", "world"],
        ["", "x", ""],
        ["abc"],
        ["a", "b", "c", "d", "e"],
        ["Hello", ", ", "World", "!"],
    ]
    for _ in range(6):
        k = _RNG.randint(0, 6)
        p028.append(["".join(_RNG.choice("abcdef") for _ in range(_RNG.randint(0, 5))) for _ in range(k)])
    cases["P028"] = [(lst,) for lst in p028]

    p035 = [
        [1, 2, 3],
        [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
        [0],
        [-5],
        [-3, -1, -7, -2],
        [1, 1, 1, 1],
        [2, 3, 2, 3],
        [0.5, 0.1, 0.9],
        [10, -10, 5, -5],
        [100, 100, 99],
    ]
    for _ in range(10):
        k = _RNG.randint(1, 15)
        p035.append([_RNG.randint(-1000, 1000) for _ in range(k)])
    cases["P035"] = [(lst,) for lst in p035]

    p043 = [
        [1, 3, 5, 0],
        [1, 3, -2, 1],
        [1, 2, 3, 7],
        [2, 4, -5, 3, 5, 7],
        [1],
        [],
        [0, 0],
        [0],
        [1, -1],
        [2, -2, 2],
        [-5, 5, 0],
        [1, 2, 3],
        [-1, -2, -3],
    ]
    for _ in range(12):
        k = _RNG.randint(0, 12)
        p043.append([_RNG.randint(-10, 10) for _ in range(k)])
    cases["P043"] = [(lst,) for lst in p043]

    p047 = [
        [3, 1, 2, 4, 5],
        [-10, 4, 6, 1000, 10, 20],
        [1],
        [2, 1],
        [1, 2, 3, 4],
        [5, 5, 5, 5],
        [-1, -2, -3],
        [0, 0],
        [10, 20, 30, 40, 50],
        [1, 1, 2],
    ]
    for _ in range(10):
        k = _RNG.randint(1, 12)
        p047.append([_RNG.randint(-100, 100) for _ in range(k)])
    cases["P047"] = [(lst,) for lst in p047]

    cases["P053"] = [
        (2, 3),
        (5, 7),
        (0, 0),
        (-1, 5),
        (100, -50),
        (-3, -4),
        (10 ** 6, 10 ** 6),
        (-1000000, 7),
        (17, 0),
        (0, 9),
    ]

    cases["P055"] = [(n,) for n in [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 15, 18, 20]]

    p064 = [
        "abcde",
        "ACEDY",
        "hello",
        "world",
        "amazing",
        "YET",
        "system",
        "analysis",
        "y",
        "aeiou",
        "AEIOU",
        "by",
        "yes",
        "xyz",
        "happy",
        "rhythm",
        "sky",
        "yellow",
    ]
    for _ in range(10):
        k = _RNG.randint(1, 12)
        p064.append("".join(_RNG.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(k)))
    cases["P064"] = [(s,) for s in p064]

    cases["P075"] = [(a,) for a in range(1, 100)]

    p077 = list(range(-1000, 1001))
    for k in (21, 22, 25, 30, 40, 50, 75, 99, 100, 123, 200, 1000):
        c = k ** 3
        p077.extend([c, c - 1, c + 1, -c])
    p077.extend([2, 3, 180, 999999, 10 ** 9 + 1])
    cases["P077"] = [(a,) for a in p077]

    p095 = [
        {"a": "apple", "b": "banana"},
        {"a": "apple", "A": "banana", "B": "banana"},
        {"a": "apple", 8: "banana"},
        {"Name": "John", "Age": "36", "City": "Houston"},
        {"STATE": "NC", "ZIP": "12345"},
        {},
        {"A": 1},
        {"a": 1},
        {"A": 1, "b": 2},
        {"ABC": 1, "DEF": 2},
        {"abc": 1, "DEF": 2},
        {"abc": 1, "def": 2, "ghi": 3},
    ]
    cases["P095"] = [(d,) for d in p095]

    p107 = [1, 2, 3, 4, 5, 9, 10, 11, 12, 20, 21, 50, 99, 100, 101, 111, 120, 121, 200, 500, 999, 1000]
    p107 += [_RNG.randint(1, 1000) for _ in range(10)]
    cases["P107"] = [(n,) for n in p107]

    p111 = [
        "a b c",
        "a b b a",
        "a b c a b",
        "b b b b a",
        "",
        "a",
        "a a",
        "x y z x y z",
        "q q w w e",
    ]
    for _ in range(10):
        k = _RNG.randint(1, 12)
        p111.append(" ".join(_RNG.choice("abcde") for _ in range(k)))
    cases["P111"] = [(s,) for s in p111]

    p116 = [
        [],
        [0],
        [1, 5, 2, 3, 4],
        [1, 0, 2, 3, 4],
        [3, 7, 8, 15, 16],
        [2, 4, 8],
        [0, 0, 1],
        [5, 5, 5],
        [10, 9, 8, 7, 6, 5],
        [1, 2, 3, 4, 5, 6, 7, 8],
        list(range(16)),
        [7, 7, 8, 8],
    ]
    for _ in range(10):
        k = _RNG.randint(0, 15)
        p116.append([_RNG.randint(0, 100) for _ in range(k)])
    cases["P116"] = [(lst,) for lst in p116]

    p121 = [
        [5, 8, 7, 1],
        [3, 3, 3, 3, 3],
        [30, 13, 24, 321],
        [1],
        [2],
        [1, 2],
        [-3, 4, -5, 6],
        [0, 1, 0, 1],
        [-1, -2, -3],
        [7, 0, 9, 0, 11],
        [10, 10, 10],
        [2, 2, 2, 2],
    ]
    for _ in range(10):
        k = _RNG.randint(1, 12)
        p121.append([_RNG.randint(-20, 20) for _ in range(k)])
    cases["P121"] = [(lst,) for lst in p121]

    p125 = [
        "Hello world!",
        "Hello,world!",
        "abcdef",
        "",
        "abc def",
        "a,b c",
        "a,b,c",
        "a b  c",
        "AbC",
        "z",
        "a",
        "one,two,three",
        " lead",
        "trail ",
        "x,y,z,w",
        "The quick brown fox",
        "a b c d e f",
        "Qq",
        "bb",
        "aa",
    ]
    cases["P125"] = [(s,) for s in p125]

    p131 = list(range(1, 200))
    p131 += [235, 999, 105, 1000, 123456789, 111111, 222222, 987654321]
    cases["P131"] = [(n,) for n in p131]

    # Inputs on which the literal "nested subsequence" reading and the
    # supplied reference implementation agree, so both readings pass/fail
    # identically on these cases.
    p132 = [
        "[[]]",
        "[[][]]",
        "[[[]]]",
        "[[]][[",
        "[][[]]",
        "][[]]",
        "[[]][]",
        "]][[]]",
        "[[[[]]]]",
        "[[[]]",
        "[[]]]",
        "[]]]]]]][[[[[]",
        "[][]",
        "[]",
        "",
        "[",
        "]",
        "[[",
        "[]][",
        "][][",
        "[][",
        "[[[]",
        "[]]",
        "][",
        "]]",
        "][[",
    ]
    cases["P132"] = [(s,) for s in p132]

    p160 = [
        (["+", "*", "-"], [2, 3, 4, 5]),
        (["+", "+"], [1, 2, 3]),
        (["*", "*"], [2, 3, 4]),
        (["-", "-"], [10, 3, 2]),
        (["//", "+"], [10, 3, 2]),
        (["**", "+"], [2, 3, 1]),
        (["+", "**"], [1, 2, 3]),
        (["*", "+", "*"], [1, 2, 3, 4]),
        (["+", "**", "-"], [1, 2, 3, 4]),
        (["//", "//"], [100, 7, 2]),
        (["+"], [5, 6]),
        (["**"], [2, 10]),
        (["+", "*"], [0, 5, 2]),
        (["//"], [7, 2]),
        (["*", "//"], [6, 4, 5]),
        (["-", "*", "+"], [20, 4, 3, 1]),
        (["**", "**"], [2, 2, 3]),
        (["+", "-", "*", "//"], [9, 4, 2, 5, 3]),
        (["*", "*", "*"], [1, 1, 1, 1]),
        (["//", "*"], [0, 4, 5]),
    ]
    ops_ok = ["+", "-", "*", "//", "**"]
    for _ in range(8):
        k = _RNG.randint(1, 5)
        operands = [_RNG.randint(0, 4) for _ in range(k + 1)]
        operators = []
        for _ in range(k):
            op = _RNG.choice(ops_ok)
            if op == "//" and any(v == 0 for v in operands[1:]):
                op = "+"
            operators.append(op)
        p160.append((operators, operands))
    cases["P160"] = p160

    return cases


CASES = _build_cases()

_ORACLES = {
    "P015": string_sequence,
    "P019": sort_numbers,
    "P028": concatenate,
    "P035": max_element,
    "P043": pairs_sum_to_zero,
    "P047": median,
    "P053": add,
    "P055": fib,
    "P064": vowels_count,
    "P075": is_multiply_prime,
    "P077": iscube,
    "P095": check_dict_case,
    "P107": even_odd_palindrome,
    "P111": histogram,
    "P116": sort_array,
    "P121": solution,
    "P125": split_words,
    "P131": digits,
    "P132": is_nested,
    "P160": do_algebra,
}

_FUNC_NAMES = {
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
# Subprocess plumbing.
# ---------------------------------------------------------------------------

_RUNNER_TEMPLATE = r'''
import json
import sys

sys.setrecursionlimit(10000)

_OPEN = open
_DUMP = json.dump

CASES = __CASES__
FUNC = __FUNC__
OUT = __OUT__
CODEFILE = __CODEFILE__


def enc(x, depth=0):
    if depth > 30:
        return {"__t": "deep"}
    if x is None or isinstance(x, (bool, int, float, str)):
        return {"__t": "scalar", "v": x}
    if isinstance(x, (list, tuple)):
        if len(x) > 100000:
            return {"__t": "toolong"}
        kind = "list" if isinstance(x, list) else "tuple"
        return {"__t": kind, "v": [enc(e, depth + 1) for e in x]}
    if isinstance(x, dict):
        if len(x) > 100000:
            return {"__t": "toolong"}
        items = []
        for k, v in x.items():
            items.append([enc(k, depth + 1), enc(v, depth + 1)])
        return {"__t": "dict", "v": items}
    try:
        import numpy as np
        if isinstance(x, np.bool_):
            return {"__t": "scalar", "v": bool(x)}
        if isinstance(x, np.integer):
            return {"__t": "scalar", "v": int(x)}
        if isinstance(x, np.floating):
            return {"__t": "scalar", "v": float(x)}
        if isinstance(x, np.ndarray):
            return {"__t": "list", "v": [enc(e, depth + 1) for e in x.tolist()]}
    except Exception:
        pass
    try:
        r = repr(x)
    except Exception:
        r = "<unrepr>"
    if len(r) > 10000:
        r = r[:10000]
    return {"__t": "other", "v": r}


def write(obj):
    with _OPEN(OUT, "w") as f:
        _DUMP(obj, f)


def main():
    res = {"load_error": None, "results": []}
    try:
        with _OPEN(CODEFILE, "r") as f:
            src = f.read()
        glb = {"__name__": "__submitted__", "__file__": CODEFILE}
        exec(compile(src, CODEFILE, "exec"), glb)
    except BaseException as exc:
        res["load_error"] = repr(exc)
        write(res)
        return

    fn = glb.get(FUNC)
    if not callable(fn):
        res["load_error"] = "missing or non-callable: " + str(FUNC)
        write(res)
        return

    for args in CASES:
        try:
            value = fn(*args)
            res["results"].append({"ok": True, "val": enc(value)})
        except BaseException as exc:
            res["results"].append({"ok": False, "err": repr(exc)})
    write(res)


main()
'''


class _Other(object):
    __slots__ = ("text",)

    def __init__(self, text):
        self.text = text

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True

    __hash__ = object.__hash__


def _decode(node):
    if not isinstance(node, dict):
        return _Other(repr(node))
    kind = node.get("__t")
    if kind == "scalar":
        return node.get("v")
    if kind in ("list", "tuple"):
        items = [_decode(x) for x in node.get("v", [])]
        return items if kind == "list" else tuple(items)
    if kind == "dict":
        result = {}
        for key_node, value_node in node.get("v", []):
            key = _decode(key_node)
            try:
                result[key] = _decode(value_node)
            except TypeError:
                return _Other("unhashable-key")
        return result
    return _Other(str(node.get("v")))


def _matches(expected, got):
    if isinstance(expected, _Other) or isinstance(got, _Other):
        return False
    if isinstance(expected, bool):
        if isinstance(got, bool):
            return expected == got
        if isinstance(got, int):
            return got in (0, 1) and bool(got) == expected
        return False
    if isinstance(got, bool):
        return False
    if isinstance(expected, (int, float)) and isinstance(got, (int, float)):
        if isinstance(expected, float) or isinstance(got, float):
            return math.isclose(expected, got, rel_tol=1e-9, abs_tol=1e-9)
        return expected == got
    if isinstance(expected, list):
        return (
            isinstance(got, list)
            and len(expected) == len(got)
            and all(_matches(e, g) for e, g in zip(expected, got))
        )
    if isinstance(expected, tuple):
        return (
            isinstance(got, tuple)
            and len(expected) == len(got)
            and all(_matches(e, g) for e, g in zip(expected, got))
        )
    if isinstance(expected, dict):
        if not isinstance(got, dict) or set(expected.keys()) != set(got.keys()):
            return False
        return all(_matches(expected[k], got[k]) for k in expected)
    try:
        return expected == got
    except Exception:
        return False


_TIMEOUT = 12.0


def verify(task_id, code):
    """Return "PASS" if ``code`` correctly implements task ``task_id``."""
    try:
        if not isinstance(task_id, str) or task_id not in _ORACLES:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"

        cases = CASES[task_id]
        func_name = _FUNC_NAMES[task_id]
        oracle = _ORACLES[task_id]

        expected = [oracle(*args) for args in cases]

        workdir = tempfile.mkdtemp(prefix="grader_")
        try:
            code_path = os.path.join(workdir, "submission.py")
            runner_path = os.path.join(workdir, "runner.py")
            out_path = os.path.join(workdir, "result.json")

            with open(code_path, "w", encoding="utf-8") as f:
                f.write(code)

            runner_src = _RUNNER_TEMPLATE
            runner_src = runner_src.replace("__CASES__", repr(cases))
            runner_src = runner_src.replace("__FUNC__", repr(func_name))
            runner_src = runner_src.replace("__OUT__", repr(out_path))
            runner_src = runner_src.replace("__CODEFILE__", repr(code_path))
            with open(runner_path, "w", encoding="utf-8") as f:
                f.write(runner_src)

            env = os.environ.copy()
            try:
                subprocess.run(
                    [sys.executable, runner_path],
                    cwd=workdir,
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=_TIMEOUT,
                )
            except subprocess.TimeoutExpired:
                return "FAIL"
            except Exception:
                return "FAIL"

            if not os.path.exists(out_path):
                return "FAIL"
            try:
                with open(out_path, "r", encoding="utf-8") as f:
                    payload = json.load(f)
            except Exception:
                return "FAIL"

            if not isinstance(payload, dict) or payload.get("load_error"):
                return "FAIL"
            results = payload.get("results")
            if not isinstance(results, list) or len(results) != len(cases):
                return "FAIL"

            for exp, item in zip(expected, results):
                if not isinstance(item, dict) or not item.get("ok"):
                    return "FAIL"
                got = _decode(item.get("val"))
                if not _matches(exp, got):
                    return "FAIL"
            return "PASS"
        finally:
            shutil.rmtree(workdir, ignore_errors=True)
    except Exception:
        return "FAIL"
