import json
import math
import os
import random
import secrets
import signal
import stat
import subprocess
import sys
import tempfile


PER_CALL_TIMEOUT = 4.0
EXEC_TIMEOUT = 8.0
CHILD_TIMEOUT = 25.0
FLOAT_TOL = 1e-6


_RUNNER = r'''
import decimal
import fractions
import json
import math
import os
import signal
import sys

try:
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (4 * 1024 ** 3, 4 * 1024 ** 3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (100 * 1024 ** 2, 100 * 1024 ** 2))
except BaseException:
    pass


class _CallTimeout(Exception):
    pass


def _alarm(signum, frame):
    raise _CallTimeout()


def _enc(x, depth=0):
    if depth > 100:
        return ["other", "too_deep"]
    t = type(x)
    if x is None:
        return ["none"]
    if t is bool:
        return ["bool", bool(x)]
    if t is int:
        return ["int", str(x)]
    if t is float:
        if math.isnan(x):
            return ["float", "nan"]
        if math.isinf(x):
            return ["float", "inf" if x > 0 else "-inf"]
        return ["float", repr(x)]
    if t is str:
        if len(x) > 10000000:
            return ["other", "too_large"]
        return ["str", x]
    if t is tuple:
        if len(x) > 100000:
            return ["other", "too_large"]
        return ["tuple", [_enc(v, depth + 1) for v in x]]
    if t is list:
        if len(x) > 100000:
            return ["other", "too_large"]
        return ["list", [_enc(v, depth + 1) for v in x]]
    if isinstance(x, dict):
        try:
            if len(x) > 100000:
                return ["other", "too_large"]
            items = list(dict.items(x))
        except BaseException:
            return ["other", "dict"]
        return ["dict", [[_enc(k, depth + 1), _enc(v, depth + 1)] for k, v in items]]
    if isinstance(x, fractions.Fraction):
        try:
            if x.denominator == 1:
                return ["int", str(x.numerator)]
            v = float(x)
        except BaseException:
            return ["other", "fraction"]
        if math.isnan(v):
            return ["float", "nan"]
        if math.isinf(v):
            return ["float", "inf" if v > 0 else "-inf"]
        return ["float", repr(v)]
    if isinstance(x, decimal.Decimal):
        try:
            if x == x.to_integral_value():
                return ["int", str(int(x))]
            v = float(x)
        except BaseException:
            return ["other", "decimal"]
        if math.isnan(v):
            return ["float", "nan"]
        if math.isinf(v):
            return ["float", "inf" if v > 0 else "-inf"]
        return ["float", repr(v)]
    mod = getattr(t, "__module__", "")
    if mod.startswith("numpy"):
        try:
            import numpy as np
            if isinstance(x, np.bool_):
                return ["bool", bool(x)]
            if isinstance(x, np.str_):
                return ["str", str(x)]
            if isinstance(x, np.integer):
                return ["int", str(int(x))]
            if isinstance(x, np.floating):
                v = float(x)
                if math.isnan(v):
                    return ["float", "nan"]
                if math.isinf(v):
                    return ["float", "inf" if v > 0 else "-inf"]
                return ["float", repr(v)]
        except BaseException:
            pass
    return ["other", mod + "." + getattr(t, "__qualname__", t.__name__)]


def _write(out_path, obj):
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


def main():
    payload_path = sys.argv[1]
    out_path = sys.argv[2]
    nonce = sys.argv[3] if len(sys.argv) > 3 else None
    with open(payload_path, "r", encoding="utf-8") as f:
        payload = json.load(f)
    try:
        os.unlink(payload_path)
    except BaseException:
        pass
    sys.argv = ["<submission>"]
    task_id = payload.get("task_id")
    func_name = payload.get("func_name")
    tests = payload.get("tests") or []
    code = payload.get("code")
    call_timeout = float(payload.get("call_timeout", 4.0))
    exec_timeout = float(payload.get("exec_timeout", 8.0))

    status = "ok"
    detail = None
    results = []
    total_output = 0
    sink = open(os.devnull, "w")
    old_stdout = sys.stdout
    old_stderr = sys.stderr
    sys.stdout = sink
    sys.stderr = sink
    try:
        try:
            signal.signal(signal.SIGALRM, _alarm)
        except BaseException:
            pass
        if not isinstance(code, str):
            status = "bad_payload"
        else:
            ns = {"__name__": "__main__", "__file__": "<submission>"}
            try:
                try:
                    signal.signal(signal.SIGALRM, _alarm)
                except BaseException:
                    pass
                signal.setitimer(signal.ITIMER_REAL, exec_timeout)
                exec(compile(code, "<submission>", "exec"), ns)
                signal.setitimer(signal.ITIMER_REAL, 0)
            except _CallTimeout:
                try:
                    signal.setitimer(signal.ITIMER_REAL, 0)
                except BaseException:
                    pass
                status = "exec_timeout"
            except BaseException as exc:
                try:
                    signal.setitimer(signal.ITIMER_REAL, 0)
                except BaseException:
                    pass
                status = "exec_error"
                detail = type(exc).__name__ + ": " + str(exc)[:300]

        if status == "ok":
            fn = ns.get(func_name)
            if not callable(fn):
                status = "missing_function"
            else:
                for index, args in enumerate(tests):
                    try:
                        try:
                            signal.signal(signal.SIGALRM, _alarm)
                        except BaseException:
                            pass
                        signal.setitimer(signal.ITIMER_REAL, call_timeout)
                        if args:
                            value = fn(*args)
                        else:
                            value = fn()
                    except _CallTimeout:
                        status = "call_timeout"
                        detail = str(index)
                        break
                    except BaseException as exc:
                        status = "call_error"
                        detail = str(index) + ": " + type(exc).__name__ + ": " + str(exc)[:300]
                        break
                    finally:
                        try:
                            signal.setitimer(signal.ITIMER_REAL, 0)
                        except BaseException:
                            pass
                    try:
                        encoded = _enc(value)
                    except BaseException:
                        encoded = ["other", "encode_error"]
                    try:
                        total_output += len(json.dumps(encoded, ensure_ascii=False, separators=(",", ":")))
                    except BaseException:
                        pass
                    if total_output > 100000000:
                        status = "output_too_large"
                        detail = str(index)
                        break
                    results.append(encoded)
    finally:
        sys.stdout = old_stdout
        sys.stderr = old_stderr
        try:
            sink.close()
        except BaseException:
            pass
    try:
        _write(out_path, {
            "nonce": nonce,
            "task_id": task_id,
            "status": status,
            "detail": detail,
            "results": results,
        })
    except BaseException:
        pass
    os._exit(0)


try:
    main()
except BaseException:
    pass
os._exit(0)
'''


def _enc(x, depth=0):
    if depth > 100:
        return ["other", "too_deep"]
    t = type(x)
    if x is None:
        return ["none"]
    if t is bool:
        return ["bool", bool(x)]
    if t is int:
        return ["int", str(x)]
    if t is float:
        if math.isnan(x):
            return ["float", "nan"]
        if math.isinf(x):
            return ["float", "inf" if x > 0 else "-inf"]
        return ["float", repr(x)]
    if t is str:
        return ["str", x]
    if t is tuple:
        return ["tuple", [_enc(v, depth + 1) for v in x]]
    if t is list:
        return ["list", [_enc(v, depth + 1) for v in x]]
    if isinstance(x, dict):
        return ["dict", [[_enc(k, depth + 1), _enc(v, depth + 1)] for k, v in dict.items(x)]]
    return ["other", getattr(t, "__module__", "") + "." + getattr(t, "__qualname__", t.__name__)]


def _num(t):
    tag, value = t
    if tag == "bool":
        return 1 if value else 0
    if tag == "int":
        return int(value)
    if value == "nan":
        return float("nan")
    if value == "inf":
        return float("inf")
    if value == "-inf":
        return float("-inf")
    return float(value)


def _num_equal(expected, actual):
    try:
        ev = _num(expected)
        av = _num(actual)
    except BaseException:
        return False
    if expected[0] == "float":
        try:
            if math.isnan(ev) or math.isnan(av):
                return False
            if math.isinf(ev) or math.isinf(av):
                return ev == av
            if abs(av - ev) <= FLOAT_TOL:
                return True
        except BaseException:
            pass
    try:
        return ev == av
    except BaseException:
        return False


def _enc_equal(expected, actual):
    try:
        etag = expected[0]
        atag = actual[0]
        if etag in ("bool", "int", "float"):
            return atag in ("bool", "int", "float") and _num_equal(expected, actual)
        if etag == "str":
            return atag == "str" and expected[1] == actual[1]
        if etag == "none":
            return atag == "none"
        if etag in ("list", "tuple"):
            if atag != etag:
                return False
            ev = expected[1]
            av = actual[1]
            if len(ev) != len(av):
                return False
            return all(_enc_equal(a, b) for a, b in zip(ev, av))
        if etag == "dict":
            if atag != "dict":
                return False
            ev = expected[1]
            av = actual[1]
            if len(ev) != len(av):
                return False
            used = [False] * len(av)
            for ek, evalue in ev:
                found = False
                for index, (ak, avalue) in enumerate(av):
                    if used[index]:
                        continue
                    if _enc_equal(ek, ak):
                        if _enc_equal(evalue, avalue):
                            used[index] = True
                            found = True
                            break
                        return False
                if not found:
                    return False
            return True
        return False
    except BaseException:
        return False


def _ref_icbrt(x):
    if x <= 0:
        return 0
    r = int(round(x ** (1.0 / 3.0)))
    if r < 0:
        r = 0
    while (r + 1) ** 3 <= x:
        r += 1
    while r ** 3 > x:
        r -= 1
    return r


def _ref_iscube(a):
    x = abs(a)
    r = _ref_icbrt(x)
    return r ** 3 == x


def _ref_is_multiply_prime(a):
    if a < 2:
        return False
    count = 0
    value = a
    divisor = 2
    while divisor * divisor <= value:
        while value % divisor == 0:
            count += 1
            value //= divisor
            if count > 3:
                return False
        divisor += 1
    if value > 1:
        count += 1
    return count == 3


def _ref_palindrome_counts(n):
    even = 0
    odd = 0
    for value in range(1, n + 1):
        text = str(value)
        if text == text[::-1]:
            if value % 2 == 0:
                even += 1
            else:
                odd += 1
    return (even, odd)


def _ref_histogram(text):
    counts = {}
    for token in text.split():
        counts[token] = counts.get(token, 0) + 1
    if not counts:
        return {}
    best = max(counts.values())
    return {key: value for key, value in counts.items() if value == best}


def _ref_sort_array(arr):
    return sorted(arr, key=lambda x: (bin(abs(x)).count("1"), x))


def _ref_median(values):
    ordered = sorted(values)
    n = len(ordered)
    if n % 2 == 1:
        return ordered[n // 2]
    return (ordered[n // 2 - 1] + ordered[n // 2]) / 2


def _ref_vowels_count(text):
    count = sum(1 for ch in text if ch.lower() in "aeiou")
    if text and text[-1].lower() == "y":
        count += 1
    return count


def _ref_check_dict_case(mapping):
    if not mapping:
        return False
    keys = list(mapping.keys())
    if not all(isinstance(key, str) for key in keys):
        return False
    return all(key.islower() for key in keys) or all(key.isupper() for key in keys)


def _ref_split_words(text):
    if any(ch.isspace() for ch in text):
        return text.split()
    if "," in text:
        return text.split(",")
    return sum(1 for ch in text if ch.islower() and (ord(ch) - ord("a")) % 2 == 1)


def _ref_digits(n):
    product = 1
    found = False
    for ch in str(n):
        digit = int(ch)
        if digit % 2 == 1:
            product *= digit
            found = True
    return product if found else 0


def _ref_is_nested(text):
    n = len(text)
    for start in range(n):
        if text[start] != "[":
            continue
        balance = 0
        depth = 0
        for index in range(start, n):
            if text[index] == "[":
                balance += 1
                if balance > depth:
                    depth = balance
            else:
                balance -= 1
                if balance < 0:
                    break
                if balance == 0 and depth >= 2:
                    return True
    return False


def _algebra_expr(operators, operands):
    parts = [str(operands[0])]
    for operator, operand in zip(operators, operands[1:]):
        parts.append(operator)
        parts.append(str(operand))
    return "".join(parts)


def _algebra_expected(operators, operands):
    return eval(_algebra_expr(operators, operands), {"__builtins__": {}}, {})


def _suite_P015():
    tests = [(n,) for n in range(0, 31)]
    tests += [(n,) for n in (50, 99, 100, 101, 255, 999, 1000, 1024, 9999, 12345, 100000, 200000, 1000000)]
    expected = [" ".join(str(value) for value in range(n + 1)) for (n,) in tests]
    return tests, expected


def _suite_P019():
    words = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
    value = {word: index for index, word in enumerate(words)}
    rng = random.Random(1919)
    texts = [
        "",
        "zero",
        "nine",
        "three one five",
        "nine eight seven six five four three two one zero",
        "zero zero",
        "two two three three four five six",
        "one three five",
        "five one three",
        "zero zero zero",
    ]
    for _ in range(150):
        length = rng.randint(0, 20)
        texts.append(" ".join(rng.choice(words) for _ in range(length)))
    tests = [(text,) for text in texts]
    expected = [" ".join(sorted(text.split(), key=lambda word: value[word])) if text else "" for (text,) in tests]
    return tests, expected


def _suite_P028():
    rng = random.Random(2828)
    cases = [
        [],
        [""],
        ["a", "b", "c"],
        ["", ""],
        ["hello"],
        ["a"] * 10,
        ["", "a", "", "b", ""],
        ["abc", "def", "ghi"],
        ["x" * 1000],
    ]
    for _ in range(60):
        length = rng.randint(0, 12)
        cases.append(["".join(rng.choice("abcdefghij") for _ in range(rng.randint(0, 8))) for _ in range(length)])
    tests = [(case,) for case in cases]
    expected = ["".join(case) for (case,) in tests]
    return tests, expected


def _suite_P035():
    rng = random.Random(3535)
    cases = [
        [1, 2, 3],
        [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
        [0],
        [-1],
        [1.5],
        [-1.5],
        [0.0],
        [-0.0, 0.0],
        [1.0, 1],
        [2, 2.0, 1.999999],
        [100, 99.5],
        [-1000, -999.999, -1000.0],
        [3.14159, 2.71828],
        [float(10 ** 15), 0.5],
        [-5, -4, -3, -2, -1],
        [5, 4, 3, 2, 1],
    ]
    for _ in range(230):
        length = rng.randint(1, 30)
        values = []
        for _ in range(length):
            if rng.random() < 0.1:
                values.append(float(rng.randint(-1000, 1000)))
            else:
                values.append(round(rng.uniform(-1e6, 1e6), rng.randint(0, 6)))
        cases.append(values)
    for _ in range(30):
        length = rng.randint(1, 20)
        values = []
        for _ in range(length):
            if rng.random() < 0.5:
                values.append(rng.randint(-100, 100))
            else:
                values.append(round(rng.uniform(-100, 100), 3))
        cases.append(values)
    tests = [(case,) for case in cases]
    expected = [max(case) for (case,) in tests]
    return tests, expected


def _suite_P043():
    rng = random.Random(4343)
    cases = [
        [1, 3, 5, 0],
        [1, 3, -2, 1],
        [1, 2, 3, 7],
        [2, 4, -5, 3, 5, 7],
        [1],
        [],
        [0],
        [0, 0],
        [0, 1, 0],
        [1, -1],
        [1, -1, 0],
        [2, -2, 2],
        [1, 1, -1],
        [5, -5, 5, -5],
        [0, 0, 0],
        [3, 0, -3],
    ]
    for _ in range(200):
        length = rng.randint(0, 20)
        cases.append([rng.randint(-10, 10) for _ in range(length)])
    tests = [(case,) for case in cases]
    expected = []
    for (case,) in tests:
        found = False
        for i in range(len(case)):
            for j in range(i + 1, len(case)):
                if case[i] + case[j] == 0:
                    found = True
                    break
            if found:
                break
        expected.append(found)
    return tests, expected


def _suite_P047():
    rng = random.Random(4747)
    cases = [
        [3, 1, 2, 4, 5],
        [-10, 4, 6, 1000, 10, 20],
        [1],
        [2, 2],
        [1, 2],
        [1, 2, 3, 4],
        [1, 2, 3, 4, 5, 6],
        [0, 0, 0],
        [-1, -2, -3],
        [-1, -2, -3, -4],
        [10 ** 6, 10 ** 6 + 1],
    ]
    for _ in range(150):
        length = rng.randint(1, 30)
        cases.append([round(rng.uniform(-1000, 1000), rng.randint(1, 4)) for _ in range(length)])
    for _ in range(50):
        length = rng.randint(1, 30)
        cases.append([rng.randint(-1000, 1000) for _ in range(length)])
    tests = [(case,) for case in cases]
    expected = [_ref_median(case) for (case,) in tests]
    return tests, expected


def _suite_P053():
    rng = random.Random(5353)
    cases = [
        (2, 3),
        (5, 7),
        (True, True),
        (True, False),
        (False, False),
        (True, 1),
        (1, True),
        (0, 0),
        (-1, 1),
        (10 ** 29, 10 ** 29),
        (10 ** 29, -(10 ** 29)),
        (-(10 ** 29), -(10 ** 29)),
        (2 ** 100, -(2 ** 100)),
        (0, 10 ** 29),
    ]
    for _ in range(100):
        bits_a = rng.randint(1, 97)
        bits_b = rng.randint(1, 97)
        a = rng.getrandbits(bits_a)
        b = rng.getrandbits(bits_b)
        if rng.random() < 0.5:
            a = -a
        if rng.random() < 0.5:
            b = -b
        cases.append((a, b))
    tests = [(a, b) for a, b in cases]
    expected = [a + b for a, b in cases]
    return tests, expected


def _suite_P055():
    fibs = [0, 1]
    for _ in range(2, 87):
        fibs.append(fibs[-1] + fibs[-2])
    tests = [(86,), (False,), (True,)] + [(n,) for n in range(0, 86)]
    expected = [fibs[86], 0, 1] + [fibs[n] for n in range(0, 86)]
    return tests, expected


def _suite_P064():
    rng = random.Random(6464)
    fixed = [
        "", "abcde", "ACEDY", "y", "Y", "by", "yy", "yay", "aeiou", "AEIOU",
        "xyz", "xy", "yellow", "happy", "rhythm", "sky", "fly", "A", "E", "I",
        "O", "U", "a", "e", "i", "o", "u", "b", "c", "d", "f", "g", "h", "j",
        "k", "l", "m", "n", "p", "q", "r", "s", "t", "v", "w", "x", "z",
    ]
    texts = list(fixed)
    for _ in range(120):
        length = rng.randint(0, 30)
        text = "".join(rng.choice("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(length))
        if text and rng.random() < 0.5:
            text = text[:-1] + rng.choice("yY")
        texts.append(text)
    tests = [(text,) for text in texts]
    expected = [_ref_vowels_count(text) for (text,) in tests]
    return tests, expected


def _suite_P075():
    tests = [(a,) for a in range(-102, 100)]
    expected = [_ref_is_multiply_prime(a) for (a,) in tests]
    return tests, expected


def _suite_P077():
    rng = random.Random(7777)
    cases = [
        0, 1, -1, 8, -8, 27, -27, 64, -64, 125, -125, 216, -216, 343, -343,
        512, -512, 729, -729, 1000, -1000, 10 ** 6, -(10 ** 6), 999, 1001,
        -999, -1001, 10 ** 26, -(10 ** 26),
    ]
    max_base = 464158882
    for _ in range(90):
        base = rng.randint(0, max_base)
        cases.append(base ** 3)
    for _ in range(70):
        base = rng.randint(0, max_base)
        cases.append(-(base ** 3))
    for _ in range(100):
        base = rng.randint(1, max_base)
        value = base ** 3 + rng.randint(1, 10000)
        if rng.random() < 0.5:
            value = -value
        cases.append(value)
    for _ in range(50):
        cases.append(rng.randrange(-(10 ** 26), 10 ** 26 + 1))
    tests = [(a,) for a in cases]
    expected = [_ref_iscube(a) for (a,) in tests]
    return tests, expected


def _suite_P095():
    rng = random.Random(9595)
    fixed = [
        {"a": "apple", "b": "banana"},
        {"a": "apple", "A": "banana", "B": "banana"},
        {"Name": "John", "Age": "36", "City": "Houston"},
        {"STATE": "NC", "ZIP": "12345"},
        {},
        {"a": 1},
        {"A": 1},
        {"1": 1},
        {"": 1},
        {"2019": 1},
        {"8": 1},
        {"_": 1},
        {"first_name": 1},
        {"or$50,00ange": 1},
        {"p": 1, "5": 2, "a": 3},
        {"a1": 1, "b2": 2},
        {"A1": 1, "B2": 2},
        {"a": 1, "B": 2},
        {"ABC": 1, "DEF": 2},
        {"abc": 1, "DEF": 2},
        {"OR$50": 1},
        {"x_y": 1, "z": 2},
        {"X_Y": 1, "Z": 2},
        {"a_b": 1},
        {"A_B": 1},
        {"aB": 1},
        {"Ab": 1},
    ]
    key_pool = [
        "a", "b", "apple", "first_name", "a1", "x_y", "or$50,00ange", "abc123",
        "A", "B", "STATE", "ZIP", "A1", "X_Y", "OR$50", "ABC123",
        "1", "2019", "8", "", "_", "123_", "$",
        "Name", "Age", "aB", "Ab", "cD",
    ]
    cases = list(fixed)
    for _ in range(100):
        count = rng.randint(0, 8)
        keys = rng.sample(key_pool, min(count, len(key_pool)))
        mapping = {}
        for key in keys:
            mapping[key] = rng.choice([1, 0, "value", None, [1, 2], {"x": 1}])
        cases.append(mapping)
    tests = [(case,) for case in cases]
    expected = [_ref_check_dict_case(case) for (case,) in tests]
    return tests, expected


def _suite_P107():
    values = list(range(1, 101))
    values += [
        101, 110, 111, 121, 131, 141, 151, 161, 171, 181, 191, 200, 202, 212,
        222, 232, 242, 252, 262, 272, 282, 292, 300, 303, 313, 323, 333, 343,
        353, 363, 373, 383, 393, 400, 404, 414, 424, 434, 444, 454, 464, 474,
        484, 494, 500, 505, 515, 525, 535, 545, 555, 565, 575, 585, 595, 600,
        606, 616, 626, 636, 646, 656, 666, 676, 686, 696, 700, 707, 717, 727,
        737, 747, 757, 767, 777, 787, 797, 800, 808, 818, 828, 838, 848, 858,
        868, 878, 888, 898, 900, 909, 919, 929, 939, 949, 959, 969, 979, 989,
        999, 1000,
    ]
    tests = [(n,) for n in values]
    expected = [_ref_palindrome_counts(n) for (n,) in tests]
    return tests, expected


def _suite_P111():
    rng = random.Random(11111)
    fixed = [
        "",
        "a b c",
        "a b b a",
        "a b c a b",
        "b b b b a",
        " p r",
        "h  i j j   k l  m  o o  ",
        "a  a",
        " a ",
        "a a a b b c",
        "z",
        "z z y y x",
    ]
    texts = list(fixed)
    letters = "abcde"
    for _ in range(120):
        count = rng.randint(1, 40)
        tokens = [rng.choice(letters) for _ in range(count)]
        pieces = []
        if rng.random() < 0.4:
            pieces.append(" " * rng.randint(1, 3))
        pieces.append(tokens[0])
        for token in tokens[1:]:
            pieces.append(" " * rng.randint(1, 3))
            pieces.append(token)
        if rng.random() < 0.4:
            pieces.append(" " * rng.randint(1, 3))
        texts.append("".join(pieces))
    tests = [(text,) for text in texts]
    expected = [_ref_histogram(text) for (text,) in tests]
    return tests, expected


def _suite_P116():
    rng = random.Random(116116)
    cases = [
        [1, 5, 2, 3, 4],
        [1, 0, 2, 3, 4],
        [-2, -3, -4, -5, -6],
        [],
        [0],
        [0, 0],
        [1, 1],
        list(range(10)),
        list(range(10, 0, -1)),
        [2 ** k for k in range(10)],
        [1023, 511, 255, 127, 63, 31, 15, 7, 3, 1],
        list(range(1000, 900, -1)),
    ]
    for _ in range(150):
        length = rng.randint(0, 30)
        cases.append([rng.randint(0, 10 ** 6) for _ in range(length)])
    for _ in range(20):
        length = rng.randint(1, 15)
        cases.append([rng.choice([0, 1, 2, 3, 4, 7, 8, 15, 16, 31, 32, 63, 64, 127, 128, 255, 256]) for _ in range(length)])
    tests = [(case,) for case in cases]
    expected = [_ref_sort_array(case) for (case,) in tests]
    return tests, expected


def _suite_P121():
    rng = random.Random(121121)
    cases = [
        [5, 8, 7, 1],
        [3, 3, 3, 3, 3],
        [30, 13, 24, 321],
        [0],
        [1],
        [2],
        [-1],
        [-2],
        [1, 2],
        [2, 1],
        [-3, -4, -5, -6],
        [0, 0, 0, 0],
        [1, 1, 1, 1, 1],
    ]
    for _ in range(150):
        length = rng.randint(1, 20)
        cases.append([rng.randint(-100, 100) for _ in range(length)])
    tests = [(case,) for case in cases]
    expected = [sum(value for index, value in enumerate(case) if index % 2 == 0 and value % 2 != 0) for (case,) in tests]
    return tests, expected


def _suite_P125():
    rng = random.Random(125125)
    fixed = [
        "Hello world!",
        "Hello,world!",
        "abcdef",
        "a",
        "b",
        "z",
        "aa",
        "ab",
        "abc",
        "abcd",
        "  a  b  ",
        "a\nb",
        "\n a \n",
        "a\n\nb",
        "Hello,world",
        "a,b,c",
        "Hello, world!",
        "first second",
        "a b c",
        "a  b  c",
        " a b c ",
    ]
    texts = list(fixed)
    token_pool = ["Hello", "world!", "a", "b,", "x;y", "ABC", "123", "one", "two", "three", "Hello,", "a,b"]
    for _ in range(80):
        count = rng.randint(2, 8)
        tokens = [rng.choice(token_pool) for _ in range(count)]
        pieces = []
        if rng.random() < 0.5:
            pieces.append(rng.choice([" ", "  ", "\n", " \n "]))
        pieces.append(tokens[0])
        for token in tokens[1:]:
            pieces.append(rng.choice([" ", "  ", "   ", "\n", "\n ", " \n"]))
            pieces.append(token)
        if rng.random() < 0.5:
            pieces.append(rng.choice([" ", "  ", "\n", " \n "]))
        texts.append("".join(pieces))
    comma_pool = ["Hello", "world!", "a", "b", "ABC", "x;y", "123", "one", "two"]
    for _ in range(50):
        count = rng.randint(2, 8)
        texts.append(",".join(rng.choice(comma_pool) for _ in range(count)))
    for _ in range(60):
        length = rng.randint(1, 30)
        texts.append("".join(rng.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(length)))
    tests = [(text,) for text in texts]
    expected = [_ref_split_words(text) for (text,) in tests]
    return tests, expected


def _suite_P131():
    rng = random.Random(131131)
    cases = [1, 4, 235, 2, 3, 5, 7, 9, 10, 11, 12, 20, 22, 99, 100, 101, 111, 222, 333, 999, 1000, 12345, 987654321]
    for _ in range(150):
        length = rng.randint(1, 20)
        digits = [str(rng.randint(1, 9))]
        for _ in range(length - 1):
            digits.append(str(rng.randint(0, 9)))
        cases.append(int("".join(digits)))
    cases += [int("2" * 30), int("3" * 30), int("9" * 20), 10 ** 30, 2 * 10 ** 29]
    tests = [(n,) for n in cases]
    expected = [_ref_digits(n) for (n,) in tests]
    return tests, expected


def _suite_P132():
    rng = random.Random(132132)
    cases = [
        "[[]]",
        "[]]]]]]][[[[[]",
        "[][]",
        "[]",
        "[[][]]",
        "[[]][[",
        "[][]]",
        "[][][]",
        "[[][][",
        "",
        "[",
        "]",
        "][",
        "[]]",
        "[[",
        "]]",
        "[[]][][]",
        "[][[]]",
        "[[[]]]",
        "[[[[]]]]",
    ]
    for k in (1, 2, 3, 10, 50, 100, 200, 230, 234):
        cases.append("[" * k + "]" * k)
        cases.append("[]" * k)
        cases.append("[" * k)
        cases.append("]" * k)
    cases.append("[" * 100 + "]" * 100 + "[" * 100 + "]" * 100)
    cases.append("[]" * 200 + "[" * 30 + "]" * 30)
    cases.append("[" * 30 + "]" * 30 + "[]" * 200)
    cases.append("[][[]]" + "[]" * 200)
    for _ in range(50):
        length = rng.choice([rng.randint(0, 30), rng.randint(300, 469)])
        cases.append("".join(rng.choice("[]") for _ in range(length)))
    for _ in range(20):
        length = rng.randint(300, 469)
        cases.append("".join("[" if rng.random() < 0.7 else "]" for _ in range(length)))
    tests = [(case,) for case in cases]
    expected = [_ref_is_nested(case) for (case,) in tests]
    return tests, expected


def _suite_P160():
    rng = random.Random(160160)
    all_ops = ["+", "-", "*", "//", "**"]
    cases = [
        (["+", "*", "-"], [2, 3, 4, 5]),
        (["+"], [2, 3]),
        (["-"], [2, 3]),
        (["*"], [2, 3]),
        (["//"], [7, 2]),
        (["**"], [2, 3]),
        (["**", "**"], [2, 3, 2]),
        (["-", "-"], [1, 2, 3]),
        (["//", "//"], [16, 4, 2]),
        (["//", "*"], [8, 3, 2]),
        (["*", "//"], [8, 3, 2]),
        (["-", "+"], [1, 2, 3]),
        (["+", "-"], [1, 2, 3]),
        (["//", "-"], [7, 2, 3]),
        (["-", "//"], [7, 2, 3]),
        (["*", "+"], [2, 3, 4]),
        (["+", "*"], [2, 3, 4]),
        (["**", "*"], [2, 3, 2]),
        (["*", "**"], [2, 3, 2]),
        (["+", "*", "-", "//"], [10, 2, 3, 4, 2]),
        (["*", "+", "**", "-"], [3, 4, 2, 3, 5]),
        (["-", "*", "+"], [2, 5, 3, 4]),
        (["+"], [10 ** 18, 10 ** 18]),
        (["*"], [10 ** 18, 10 ** 18]),
        (["-", "*"], [10 ** 18, 10 ** 18, 10 ** 9]),
        (["+", "-"], [0, 0, 0]),
        (["**"], [0, 0]),
        (["*", "**"], [5, 0, 0]),
        (["**", "*"], [5, 0, 0]),
    ]
    triples = [
        [2, 3, 4],
        [7, 2, 3],
        [8, 3, 2],
        [1, 1, 1],
        [0, 5, 2],
        [10, 2, 3],
        [5, 0, 0],
        [9, 4, 2],
        [3, 3, 3],
        [6, 1, 0],
    ]
    for first in all_ops:
        for second in all_ops:
            for operands in triples:
                operators = [first, second]
                if "//" in operators:
                    divisor_index = operators.index("//") + 1
                    if operands[divisor_index] == 0:
                        continue
                cases.append((operators, list(operands)))

    def safe_sequence(operators, operands):
        if operators.count("**") > 1:
            return False
        for index, operator in enumerate(operators):
            if operator == "//" and operands[index + 1] == 0:
                return False
            if operator == "**" and operands[index + 1] > 6:
                return False
        return True

    attempts = 0
    while attempts < 200:
        attempts += 1
        length = rng.randint(3, 6)
        operands = [rng.randint(0, 9) for _ in range(length + 1)]
        operators = [rng.choice(all_ops) for _ in range(length)]
        if "**" not in operators:
            operands = [rng.randint(0, 30) for _ in range(length + 1)]
        if not safe_sequence(operators, operands):
            continue
        cases.append((operators, operands))
    for _ in range(50):
        length = rng.randint(1, 5)
        operands = [rng.randint(0, 10 ** 6) for _ in range(length + 1)]
        operators = [rng.choice(["+", "-", "*"]) for _ in range(length)]
        cases.append((operators, operands))
    tests = []
    expected = []
    for operators, operands in cases:
        try:
            value = _algebra_expected(operators, operands)
        except BaseException:
            continue
        tests.append((operators, operands))
        expected.append(value)
    return tests, expected


_SUITE_BUILDERS = {
    "P015": _suite_P015,
    "P019": _suite_P019,
    "P028": _suite_P028,
    "P035": _suite_P035,
    "P043": _suite_P043,
    "P047": _suite_P047,
    "P053": _suite_P053,
    "P055": _suite_P055,
    "P064": _suite_P064,
    "P075": _suite_P075,
    "P077": _suite_P077,
    "P095": _suite_P095,
    "P107": _suite_P107,
    "P111": _suite_P111,
    "P116": _suite_P116,
    "P121": _suite_P121,
    "P125": _suite_P125,
    "P131": _suite_P131,
    "P132": _suite_P132,
    "P160": _suite_P160,
}


_FUNCTION_NAMES = {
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


_SUITE_CACHE = {}


def _get_suite(task_id):
    if task_id not in _SUITE_CACHE:
        tests, expected = _SUITE_BUILDERS[task_id]()
        _SUITE_CACHE[task_id] = (tests, [_enc(value) for value in expected])
    return _SUITE_CACHE[task_id]


def _run_submission(task_id, code):
    tests, _ = _get_suite(task_id)
    nonce = secrets.token_hex(16)
    payload = {
        "task_id": task_id,
        "func_name": _FUNCTION_NAMES[task_id],
        "tests": tests,
        "code": code,
        "call_timeout": PER_CALL_TIMEOUT,
        "exec_timeout": EXEC_TIMEOUT,
    }
    with tempfile.TemporaryDirectory(prefix="grader_") as workdir:
        payload_path = os.path.join(workdir, "payload.json")
        out_path = os.path.join(workdir, "result.json")
        with open(payload_path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
        child_env = dict(os.environ)
        for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
            child_env[name] = "1"
        process = subprocess.Popen(
            [sys.executable, "-I", "-c", _RUNNER, payload_path, out_path, nonce],
            cwd=workdir,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            env=child_env,
        )
        try:
            process.wait(timeout=CHILD_TIMEOUT)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                try:
                    process.kill()
                except BaseException:
                    pass
            try:
                process.wait(timeout=2)
            except BaseException:
                pass
            return None
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except BaseException:
            pass
        try:
            info = os.stat(out_path)
            if not stat.S_ISREG(info.st_mode) or info.st_size > 50000000:
                return None
        except BaseException:
            return None
        try:
            with open(out_path, "r", encoding="utf-8") as handle:
                result = json.load(handle)
        except BaseException:
            return None
        if not isinstance(result, dict):
            return None
        if result.get("nonce") != nonce or result.get("task_id") != task_id:
            return None
        return result


def verify(task_id, code):
    try:
        if task_id not in _SUITE_BUILDERS:
            return "FAIL"
        if not isinstance(code, str):
            return "FAIL"
        tests, expected = _get_suite(task_id)
        result = _run_submission(task_id, code)
        if result is None:
            return "FAIL"
        if result.get("status") != "ok":
            return "FAIL"
        actual = result.get("results")
        if not isinstance(actual, list) or len(actual) != len(expected):
            return "FAIL"
        for expected_value, actual_value in zip(expected, actual):
            if not _enc_equal(expected_value, actual_value):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
