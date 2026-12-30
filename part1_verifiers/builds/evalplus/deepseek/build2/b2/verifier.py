"""Hidden grader for the function-level tasks in this batch.

Public entry point::

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Every submission is executed in a separate ``sys.executable`` subprocess with a
wall-clock timeout.  Expected values are computed in this (trusted) process;
the child only reports the values the submitted function produced.
"""

import json
import numbers
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile


# ---------------------------------------------------------------------------
# Tagged JSON serialization shared by the grader and the child runner.
# It keeps tuple/list/dict/int/float/bool distinctions while never unpickling
# anything produced by the untrusted child.
# ---------------------------------------------------------------------------

_SERDE = r'''
import numbers as _numbers


def _enc(x, _budget=None, _depth=0):
    if _budget is None:
        _budget = [200000]
    _budget[0] -= 1
    if _budget[0] < 0:
        raise ValueError("result too large")
    if _depth > 100:
        raise ValueError("result too deep")
    if x is None:
        return {"t": "none", "v": None}
    if isinstance(x, bool):
        return {"t": "bool", "v": bool(x)}
    if isinstance(x, _numbers.Integral):
        return {"t": "int", "v": str(int(x))}
    if isinstance(x, _numbers.Real):
        return {"t": "float", "v": repr(float(x))}
    if isinstance(x, str):
        return {"t": "str", "v": str(x)}
    if isinstance(x, (bytes, bytearray)):
        return {"t": "bytes", "v": bytes(x).hex()}
    if isinstance(x, tuple):
        return {"t": "tuple",
                "v": [_enc(e, _budget, _depth + 1) for e in x]}
    if isinstance(x, list):
        return {"t": "list",
                "v": [_enc(e, _budget, _depth + 1) for e in x]}
    if isinstance(x, dict):
        return {"t": "dict",
                "v": [[_enc(k, _budget, _depth + 1),
                       _enc(val, _budget, _depth + 1)]
                      for k, val in x.items()]}
    if isinstance(x, frozenset):
        return {"t": "frozenset",
                "v": [_enc(e, _budget, _depth + 1) for e in x]}
    if isinstance(x, set):
        return {"t": "set",
                "v": [_enc(e, _budget, _depth + 1) for e in x]}
    try:
        rendered = repr(x)
    except BaseException:
        rendered = "<unreprable>"
    return {"t": "other", "v": rendered[:200]}


def _dec(o):
    t = o.get("t")
    v = o.get("v")
    if t == "none":
        return None
    if t == "bool":
        return bool(v)
    if t == "int":
        return int(v)
    if t == "float":
        return float(v)
    if t == "str":
        return v
    if t == "bytes":
        return bytes.fromhex(v)
    if t == "list":
        return [_dec(e) for e in v]
    if t == "tuple":
        return tuple(_dec(e) for e in v)
    if t == "dict":
        return {_dec(k): _dec(val) for k, val in v}
    if t == "set":
        return {_dec(e) for e in v}
    if t == "frozenset":
        return frozenset(_dec(e) for e in v)
    raise ValueError("bad encoding tag: %r" % (t,))
'''


exec(_SERDE, globals())  # defines _enc / _dec in this trusted module


# ---------------------------------------------------------------------------
# Child runner.  Source/cases go in via a JSON file; results come back via a
# JSON file.  The submitted code runs only inside this child process.
# ---------------------------------------------------------------------------

_RUNNER_MAIN = r'''

import sys as _sys
import json as _json


def _runner_main():
    spec_path = _sys.argv[1]
    out_path = _sys.argv[2]
    _open = open
    _dump = _json.dump

    def _flush(payload):
        try:
            with _open(out_path, "w", encoding="utf-8") as fh:
                _dump(payload, fh)
        except BaseException:
            try:
                with _open(out_path, "w", encoding="utf-8") as fh:
                    fh.write('{"ok": false, "results": [], '
                             '"error": "write"}')
            except BaseException:
                pass

    out = {"ok": False, "results": [], "error": None}
    try:
        with _open(spec_path, "r", encoding="utf-8") as fh:
            spec = _json.load(fh)
    except BaseException:
        _flush(out)
        return

    source = spec.get("source", "")
    fname = spec.get("func", "")
    cases = spec.get("cases", [])
    ns = {"__name__": "__submission__", "__file__": "<submission>"}

    try:
        code_obj = compile(source, "<submission>", "exec")
    except BaseException as exc:
        out["error"] = "compile:" + exc.__class__.__name__
        _flush(out)
        return

    try:
        exec(code_obj, ns)
    except BaseException as exc:
        out["error"] = "exec:" + exc.__class__.__name__
        _flush(out)
        return

    fn = ns.get(fname)
    if not callable(fn):
        out["error"] = "missing-function"
        _flush(out)
        return

    results = out["results"]
    for index, args_enc in enumerate(cases):
        try:
            args = [_dec(a) for a in args_enc]
            value = fn(*args)
        except BaseException as exc:
            out["error"] = "call%d:%s" % (index, exc.__class__.__name__)
            _flush(out)
            return
        try:
            results.append(_enc(value))
        except BaseException as exc:
            out["error"] = "encode%d:%s" % (index, exc.__class__.__name__)
            _flush(out)
            return

    out["ok"] = True
    _flush(out)


_runner_main()
'''

_RUNNER_SOURCE = _SERDE + _RUNNER_MAIN


# ---------------------------------------------------------------------------
# Task definitions: function name + test-case builder.
# ---------------------------------------------------------------------------

_WORD_ORDER = ["zero", "one", "two", "three", "four",
               "five", "six", "seven", "eight", "nine"]
_WORD_VALUE = {word: i for i, word in enumerate(_WORD_ORDER)}


# P015 ---------------------------------------------------------------------

def _cases_p015():
    rng = random.Random(15015)
    ns = [0, 1, 2, 3, 4, 5, 6, 7, 10, 15, 20, 50, 100, 250, 500]
    ns += [rng.randint(0, 300) for _ in range(20)]
    return [((n,), " ".join(str(i) for i in range(n + 1))) for n in ns]


# P019 ---------------------------------------------------------------------

def _cases_p019():
    rng = random.Random(19019)
    cases = [((word,), word) for word in _WORD_ORDER]
    cases += [
        (("three one five",), "one three five"),
        (("zero",), "zero"),
    ]
    for _ in range(25):
        count = rng.randint(1, 10)
        words = [rng.choice(_WORD_ORDER) for _ in range(count)]
        expected = " ".join(sorted(words, key=lambda w: _WORD_VALUE[w]))
        cases.append(((" ".join(words),), expected))
    return cases


# P028 ---------------------------------------------------------------------

def _cases_p028():
    rng = random.Random(28028)
    cases = [
        (([],), ""),
        (([""],), ""),
        ((["a"],), "a"),
        ((["a", "b", "c"],), "abc"),
        ((["", "x", ""],), "x"),
    ]
    alphabet = "abcXYZ012 "
    for _ in range(20):
        count = rng.randint(0, 8)
        strings = [
            "".join(rng.choice(alphabet)
                    for _ in range(rng.randint(0, 5)))
            for _ in range(count)
        ]
        cases.append(((strings,), "".join(strings)))
    return cases


# P035 ---------------------------------------------------------------------

def _cases_p035():
    rng = random.Random(35035)
    fixed = [
        [1, 2, 3],
        [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
        [1],
        [-5, -2, -9],
        [0],
        [3, 3, 3],
    ]
    cases = [((lst,), max(lst)) for lst in fixed]
    for _ in range(20):
        lst = [rng.randint(-100, 100) for _ in range(rng.randint(1, 10))]
        cases.append(((lst,), max(lst)))
    return cases


# P043 ---------------------------------------------------------------------

def _pairs_sum_to_zero(lst):
    for i in range(len(lst)):
        for j in range(i + 1, len(lst)):
            if lst[i] + lst[j] == 0:
                return True
    return False


def _cases_p043():
    rng = random.Random(43043)
    fixed = [
        [],
        [1],
        [0, 0],
        [1, -1],
        [1, 3, 5, 0],
        [1, 3, -2, 1],
        [1, 2, 3, 7],
        [2, 4, -5, 3, 5, 7],
        [0, 1, 2],
        [5, -5, 5, -5],
        [-2, 2, 0],
    ]
    cases = [((lst,), _pairs_sum_to_zero(lst)) for lst in fixed]
    for _ in range(30):
        lst = [rng.randint(-6, 6) for _ in range(rng.randint(0, 8))]
        cases.append(((lst,), _pairs_sum_to_zero(lst)))
    return cases


# P047 ---------------------------------------------------------------------

def _median(lst):
    ordered = sorted(lst)
    n = len(ordered)
    if n % 2 == 1:
        return ordered[n // 2]
    return (ordered[n // 2 - 1] + ordered[n // 2]) / 2


def _cases_p047():
    rng = random.Random(47047)
    fixed = [
        [3, 1, 2, 4, 5],
        [-10, 4, 6, 1000, 10, 20],
        [1],
        [1, 2],
        [1, 2, 3, 4],
        [-5, -1, -3],
        [7, 7, 7],
        [0, 0, 1, 1],
    ]
    cases = [((lst,), _median(lst)) for lst in fixed]
    for _ in range(20):
        lst = [rng.randint(-20, 20) for _ in range(rng.randint(1, 9))]
        cases.append(((lst,), _median(lst)))
    return cases


# P053 ---------------------------------------------------------------------

def _cases_p053():
    pairs = [
        (2, 3),
        (5, 7),
        (0, 0),
        (-1, 1),
        (-5, 3),
        (1000000, 234567),
        (-7, -8),
        (10, -3),
    ]
    return [((x, y), x + y) for x, y in pairs]


# P055 ---------------------------------------------------------------------

def _fib(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _cases_p055():
    ns = list(range(0, 31))
    return [((n,), _fib(n)) for n in ns]


# P064 ---------------------------------------------------------------------

def _vowels_count(text):
    lowered = text.lower()
    count = sum(1 for ch in lowered if ch in "aeiou")
    if lowered.endswith("y"):
        count += 1
    return count


def _cases_p064():
    words = [
        "abcde", "ACEDY", "yes", "y", "Y", "happy", "HELLO", "Sky",
        "yellow", "rhythm", "aeiou", "AEIOUY", "by", "babY", "xyz",
        "xyzY", "Why", "b", "E", "aEIOU",
    ]
    return [((word,), _vowels_count(word)) for word in words]


# P075 ---------------------------------------------------------------------

def _omega(n):
    if n < 2:
        return 0
    count = 0
    divisor = 2
    while divisor * divisor <= n:
        while n % divisor == 0:
            count += 1
            n //= divisor
        divisor += 1
    if n > 1:
        count += 1
    return count


def _cases_p075():
    # "Multiplication of 3 prime numbers" allows repeated primes, so the
    # condition is exactly Omega(a) == 3.
    return [((a,), _omega(a) == 3) for a in range(1, 100)]


# P077 ---------------------------------------------------------------------

def _is_perfect_cube(value):
    if value < 0:
        return _is_perfect_cube(-value)
    if value == 0:
        return True
    approx = int(round(value ** (1.0 / 3.0)))
    for candidate in range(max(0, approx - 3), approx + 4):
        if candidate * candidate * candidate == value:
            return True
    return False


def _cases_p077():
    values = list(range(-300, 301))
    values += [
        27, 64, 125, 216, -27, -64, 1000, -1000, 9261, 19683,
        1000000, -1000000, 999999, 1000001, 999983, 4096, 8000, -8000,
    ]
    seen = set()
    unique = []
    for value in values:
        if value not in seen:
            seen.add(value)
            unique.append(value)
    return [((value,), _is_perfect_cube(value)) for value in unique]


# P095 ---------------------------------------------------------------------

def _check_dict_case(mapping):
    if len(mapping) == 0:
        return False
    all_lower = all(isinstance(k, str) and k.islower() for k in mapping)
    all_upper = all(isinstance(k, str) and k.isupper() for k in mapping)
    return bool(all_lower or all_upper)


def _cases_p095():
    mappings = [
        {},
        {"a": "apple", "b": "banana"},
        {"a": "apple", "A": "banana", "B": "banana"},
        {"a": "apple", 8: "banana"},
        {"Name": "John", "Age": "36", "City": "Houston"},
        {"STATE": "NC", "ZIP": "12345"},
        {"A": "x", "B": "y"},
        {"A": "x", "b": "y"},
        {"a1": "x", "b2": "y"},
        {"A1": "x", "B2": "y"},
        {"123": "x"},
        {"a": "x", "1": "y"},
        {"": "x"},
        {"a": 1},
        {"Z": 1},
        {"lower": "x", "UPPER": "y"},
    ]
    return [((mapping,), _check_dict_case(mapping)) for mapping in mappings]


# P107 ---------------------------------------------------------------------

def _even_odd_palindrome(n):
    even = 0
    odd = 0
    for value in range(1, n + 1):
        rendered = str(value)
        if rendered == rendered[::-1]:
            if value % 2 == 0:
                even += 1
            else:
                odd += 1
    return (even, odd)


def _cases_p107():
    ns = list(range(1, 1001))
    return [((n,), _even_odd_palindrome(n)) for n in ns]


# P111 ---------------------------------------------------------------------

def _histogram(text):
    tokens = text.split()
    if not tokens:
        return {}
    counts = {}
    for token in tokens:
        counts[token] = counts.get(token, 0) + 1
    maximum = max(counts.values())
    return {key: value for key, value in counts.items() if value == maximum}


def _cases_p111():
    rng = random.Random(111111)
    texts = ["", "a b c", "a b b a", "a b c a b", "b b b b a",
             "a", "a a a", "x y z"]
    for _ in range(25):
        count = rng.randint(0, 15)
        texts.append(" ".join(rng.choice("abcd") for _ in range(count)))
    return [((text,), _histogram(text)) for text in texts]


# P116 ---------------------------------------------------------------------

def _sort_array(values):
    return sorted(values, key=lambda v: (bin(v).count("1"), v))


def _cases_p116():
    rng = random.Random(116116)
    fixed = [
        [],
        [0],
        [1, 5, 2, 3, 4],
        [1, 0, 2, 3, 4],
        [7],
        [5, 5, 5],
        [0, 0, 1],
        [8, 1, 2, 3, 4, 5, 6, 7],
    ]
    cases = [((values,), _sort_array(values)) for values in fixed]
    for _ in range(30):
        values = [rng.randint(0, 255) for _ in range(rng.randint(0, 12))]
        cases.append(((values,), _sort_array(values)))
    return cases


# P121 ---------------------------------------------------------------------

def _solution(lst):
    return sum(lst[i] for i in range(0, len(lst), 2) if lst[i] % 2 != 0)


def _cases_p121():
    rng = random.Random(121121)
    fixed = [
        [5, 8, 7, 1],
        [3, 3, 3, 3, 3],
        [30, 13, 24, 321],
        [1],
        [2, 4, 6],
        [-5, -8, -7, -1],
        [-1, -2, -3],
        [0, -1, 0, -1, 5],
    ]
    cases = [((lst,), _solution(lst)) for lst in fixed]
    for _ in range(25):
        lst = [rng.randint(-20, 20) for _ in range(rng.randint(1, 10))]
        cases.append(((lst,), _solution(lst)))
    return cases


# P125 ---------------------------------------------------------------------

def _count_odd_letters(text):
    count = 0
    for ch in text:
        if ch.islower() and "a" <= ch <= "z":
            if (ord(ch) - ord("a")) % 2 == 1:
                count += 1
    return count


def _split_words(text):
    if any(ch.isspace() for ch in text):
        return text.split()
    if "," in text:
        return text.split(",")
    return _count_odd_letters(text)


def _cases_p125():
    texts = [
        "Hello world!",
        "Hello,world!",
        "abcdef",
        "abc",
        "ace",
        "bdf",
        "a",
        "z",
        "Hello",
        "hEllo",
        "a b c",
        "  a  b ",
        "a,b,c",
        ",",
        "a, b",
        "Hello, World",
        "zyx",
        "xYz",
        "abcdefghijklmnopqrstuvwxyz",
        "ABC",
        "Hello World again",
        "one,two three",
        "no_sep",
        "CamelCase",
        "",
    ]
    return [((text,), _split_words(text)) for text in texts]


# P131 ---------------------------------------------------------------------

def _digits(n):
    product = 1
    found = False
    for ch in str(n):
        digit = int(ch)
        if digit % 2 == 1:
            found = True
            product *= digit
    return product if found else 0


def _cases_p131():
    ns = [
        1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 20, 22, 30, 101, 111,
        135, 235, 246, 999, 1000, 1234, 24680, 10001, 987654321, 555, 8080,
    ]
    return [((n,), _digits(n)) for n in ns]


# P132 ---------------------------------------------------------------------

def _is_nested(text):
    n = len(text)
    for j in range(n):
        if text[j] == "[":
            if text[:j].count("[") >= 1 and text[j + 1:].count("]") >= 2:
                return True
    return False


def _cases_p132():
    rng = random.Random(132132)
    strings = []
    for length in range(0, 9):
        for mask in range(1 << length):
            strings.append(
                "".join("[" if (mask >> i) & 1 else "]" for i in range(length))
            )
    strings += [
        "[[]]",
        "[]]]]]]][[[[[]",
        "[][]",
        "[]",
        "[[][]]",
        "[[]][[",
    ]
    for _ in range(150):
        length = rng.randint(9, 12)
        strings.append("".join(rng.choice("[]") for _ in range(length)))
    seen = set()
    unique = []
    for text in strings:
        if text not in seen:
            seen.add(text)
            unique.append(text)
    return [((text,), _is_nested(text)) for text in unique]


# P160 ---------------------------------------------------------------------

def _eval_algebra(operators, operands):
    expression = str(operands[0])
    for operator, operand in zip(operators, operands[1:]):
        expression += operator + str(operand)
    return eval(expression, {"__builtins__": {}}, {})


def _cases_p160():
    rng = random.Random(160160)
    fixed = [
        (["+", "*", "-"], [2, 3, 4, 5]),
        (["*", "+"], [2, 3, 4]),
        (["+", "*"], [2, 3, 4]),
        (["//", "+"], [7, 2, 3]),
        (["**", "*"], [2, 3, 2]),
        (["-", "-"], [10, 3, 2]),
        (["//", "//"], [100, 3, 2]),
        (["*", "-"], [5, 2, 3]),
        (["-", "*"], [10, 2, 3]),
        (["+", "*"], [0, 5, 2]),
        (["*", "+"], [0, 5, 2]),
        (["**", "+"], [2, 3, 1]),
        (["+", "**"], [1, 2, 3]),
        (["**", "**"], [2, 3, 2]),
        (["+"], [5, 7]),
        (["*"], [0, 9]),
        (["//"], [7, 2]),
        (["-"], [2, 10]),
        (["//", "-"], [2, 5, 9]),
        (["-", "+"], [10, 2, 3]),
        (["+", "-"], [10, 2, 3]),
        (["//", "*", "+"], [20, 3, 4, 1]),
        (["*", "//", "-"], [5, 3, 2, 1]),
    ]
    cases = [((ops, operands), _eval_algebra(ops, operands))
             for ops, operands in fixed]
    for _ in range(40):
        count = rng.randint(2, 6)
        operands = [rng.randint(0, 6) for _ in range(count)]
        operators = [rng.choice(["+", "-", "*", "//"])
                     for _ in range(count - 1)]
        for i, operator in enumerate(operators):
            if operator == "//" and operands[i + 1] == 0:
                operands[i + 1] = rng.randint(1, 6)
        try:
            value = _eval_algebra(operators, operands)
        except BaseException:
            continue
        if abs(value) > 10 ** 12:
            continue
        cases.append(((operators, operands), value))
    return cases


# ---------------------------------------------------------------------------
# Comparators
# ---------------------------------------------------------------------------

def _is_bool(value):
    return isinstance(value, bool)


def _is_int(value):
    return isinstance(value, numbers.Integral) and not isinstance(value, bool)


def _is_num(value):
    return isinstance(value, numbers.Real) and not isinstance(value, bool)


def _list_int_equal(actual, expected):
    if not isinstance(actual, list) or len(actual) != len(expected):
        return False
    for got, want in zip(actual, expected):
        if not _is_int(got) or int(got) != want:
            return False
    return True


def _compare(task_id, actual, expected):
    if task_id in ("P043", "P075", "P077", "P095", "P132"):
        return _is_bool(actual) and actual == expected

    if task_id in ("P015", "P019", "P028"):
        return isinstance(actual, str) and actual == expected

    if task_id in ("P047", "P053"):
        return bool(_is_num(actual) and actual == expected)

    if task_id in ("P035", "P055", "P064", "P121", "P131", "P160"):
        return _is_int(actual) and int(actual) == int(expected)

    if task_id == "P107":
        return (
            isinstance(actual, tuple)
            and len(actual) == 2
            and _is_int(actual[0])
            and _is_int(actual[1])
            and int(actual[0]) == expected[0]
            and int(actual[1]) == expected[1]
        )

    if task_id == "P111":
        if not isinstance(actual, dict) or len(actual) != len(expected):
            return False
        for key, want in expected.items():
            if key not in actual:
                return False
            got = actual[key]
            if not _is_int(got) or int(got) != want:
                return False
        return True

    if task_id == "P116":
        return _list_int_equal(actual, expected)

    if task_id == "P125":
        if isinstance(expected, list):
            return (
                isinstance(actual, list)
                and len(actual) == len(expected)
                and all(isinstance(item, str) for item in actual)
                and actual == expected
            )
        return _is_int(actual) and int(actual) == int(expected)

    return False


# ---------------------------------------------------------------------------
# Registry and subprocess plumbing
# ---------------------------------------------------------------------------

_TASKS = {
    "P015": ("string_sequence", _cases_p015),
    "P019": ("sort_numbers", _cases_p019),
    "P028": ("concatenate", _cases_p028),
    "P035": ("max_element", _cases_p035),
    "P043": ("pairs_sum_to_zero", _cases_p043),
    "P047": ("median", _cases_p047),
    "P053": ("add", _cases_p053),
    "P055": ("fib", _cases_p055),
    "P064": ("vowels_count", _cases_p064),
    "P075": ("is_multiply_prime", _cases_p075),
    "P077": ("iscube", _cases_p077),
    "P095": ("check_dict_case", _cases_p095),
    "P107": ("even_odd_palindrome", _cases_p107),
    "P111": ("histogram", _cases_p111),
    "P116": ("sort_array", _cases_p116),
    "P121": ("solution", _cases_p121),
    "P125": ("split_words", _cases_p125),
    "P131": ("digits", _cases_p131),
    "P132": ("is_nested", _cases_p132),
    "P160": ("do_algebra", _cases_p160),
}

_TIMEOUT_SECONDS = 15.0
_MAX_OUTPUT_BYTES = 8 * 1024 * 1024


def _kill_process_group(proc):
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except BaseException:
        try:
            proc.kill()
        except BaseException:
            pass


def verify(task_id: str, code: str) -> str:
    """Return ``"PASS"`` iff ``code`` correctly implements ``task_id``."""
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL"
        entry = _TASKS.get(task_id)
        if entry is None:
            return "FAIL"
        function_name, build_cases = entry

        cases = build_cases()
        if not cases:
            return "FAIL"
        encoded_cases = [[_enc(arg) for arg in args] for args, _ in cases]
        spec = {
            "source": code,
            "func": function_name,
            "cases": encoded_cases,
        }

        temp_dir = tempfile.mkdtemp(prefix="hidden_grader_")
        try:
            spec_path = os.path.join(temp_dir, "spec.json")
            out_path = os.path.join(temp_dir, "out.json")
            runner_path = os.path.join(temp_dir, "runner.py")

            with open(spec_path, "w", encoding="utf-8") as handle:
                json.dump(spec, handle)
            with open(runner_path, "w", encoding="utf-8") as handle:
                handle.write(_RUNNER_SOURCE)

            environment = os.environ.copy()
            environment["PYTHONIOENCODING"] = "utf-8"
            environment.pop("PYTHONPATH", None)

            proc = subprocess.Popen(
                [sys.executable, runner_path, spec_path, out_path],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                cwd=temp_dir,
                env=environment,
                start_new_session=True,
            )

            try:
                proc.wait(timeout=_TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                _kill_process_group(proc)
                try:
                    proc.wait(timeout=2.0)
                except BaseException:
                    pass
                return "FAIL"

            if proc.returncode != 0:
                return "FAIL"

            try:
                if os.path.getsize(out_path) > _MAX_OUTPUT_BYTES:
                    return "FAIL"
                with open(out_path, "r", encoding="utf-8") as handle:
                    payload = json.load(handle)
            except BaseException:
                return "FAIL"

            if not isinstance(payload, dict) or payload.get("ok") is not True:
                return "FAIL"
            encoded_results = payload.get("results")
            if (not isinstance(encoded_results, list)
                    or len(encoded_results) != len(cases)):
                return "FAIL"

            for (_, expected), encoded_actual in zip(cases, encoded_results):
                try:
                    actual = _dec(encoded_actual)
                except BaseException:
                    return "FAIL"
                if not _compare(task_id, actual, expected):
                    return "FAIL"
            return "PASS"
        finally:
            try:
                shutil.rmtree(temp_dir, ignore_errors=True)
            except BaseException:
                pass
    except BaseException:
        return "FAIL"
