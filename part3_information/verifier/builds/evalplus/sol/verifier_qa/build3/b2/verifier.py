"""Subprocess-based hidden grader for the twenty supplied function tasks."""

import hashlib
import json
import math
import os
import random
import subprocess
import sys
import tempfile
from collections import Counter
from functools import lru_cache


_NAMES = {
    "P015": "string_sequence", "P019": "sort_numbers",
    "P028": "concatenate", "P035": "max_element",
    "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube",
    "P095": "check_dict_case", "P107": "even_odd_palindrome",
    "P111": "histogram", "P116": "sort_array",
    "P121": "solution", "P125": "split_words", "P131": "digits",
    "P132": "is_nested", "P160": "do_algebra",
}


def _reference(task, *args):
    if task == "P015":
        return " ".join(map(str, range(args[0] + 1)))
    if task == "P019":
        words = "zero one two three four five six seven eight nine".split()
        order = {word: i for i, word in enumerate(words)}
        return " ".join(sorted(args[0].split(), key=order.__getitem__))
    if task == "P028":
        return "".join(args[0])
    if task == "P035":
        return max(args[0])
    if task == "P043":
        seen = set()
        for x in args[0]:
            if -x in seen:
                return True
            seen.add(x)
        return False
    if task == "P047":
        data = sorted(args[0])
        m = len(data) // 2
        return data[m] if len(data) % 2 else (data[m - 1] + data[m]) / 2
    if task == "P053":
        return args[0] + args[1]
    if task == "P055":
        a, b = 0, 1
        for _ in range(args[0]):
            a, b = b, a + b
        return a
    if task == "P064":
        s = args[0].lower()
        return sum(c in "aeiou" for c in s) + int(s.endswith("y"))
    if task == "P075":
        a = args[0]
        if a < 2:
            return False
        count = 0
        p = 2
        while p * p <= a:
            while a % p == 0:
                a //= p
                count += 1
            p += 1
        return count + (a > 1) == 3
    if task == "P077":
        a = abs(args[0])
        lo, hi = 0, 1
        while hi ** 3 < a:
            hi *= 2
        while lo <= hi:
            mid = (lo + hi) // 2
            cube = mid ** 3
            if cube == a:
                return True
            if cube < a:
                lo = mid + 1
            else:
                hi = mid - 1
        return False
    if task == "P095":
        d = args[0]
        return bool(d) and (all(k.islower() for k in d) or all(k.isupper() for k in d))
    if task == "P107":
        n = args[0]
        evens = odds = 0
        for i in range(1, n + 1):
            if str(i) == str(i)[::-1]:
                if i % 2:
                    odds += 1
                else:
                    evens += 1
        return evens, odds
    if task == "P111":
        counts = Counter(args[0].split())
        peak = max(counts.values(), default=0)
        return {k: v for k, v in counts.items() if v == peak}
    if task == "P116":
        return sorted(args[0], key=lambda x: (abs(x).bit_count(), x))
    if task == "P121":
        return sum(x for x in args[0][::2] if x % 2)
    if task == "P125":
        txt = args[0]
        if any(c.isspace() for c in txt):
            return txt.split()
        if "," in txt:
            return txt.split(",")
        return sum(c in "bdfhjlnprtvxz" for c in txt)
    if task == "P131":
        result = 1
        found = False
        for c in str(args[0]):
            d = int(c)
            if d % 2:
                result *= d
                found = True
        return result if found else 0
    if task == "P132":
        s = args[0]
        for start in range(len(s)):
            if s[start] != "[":
                continue
            depth = 0
            nested = False
            for c in s[start:]:
                depth += 1 if c == "[" else -1
                if depth < 0:
                    break
                if depth >= 2:
                    nested = True
                if depth == 0 and nested:
                    return True
        return False
    if task == "P160":
        operators, operands = args
        expression = str(operands[0])
        for op, value in zip(operators, operands[1:]):
            expression += op + str(value)
        return eval(expression, {"__builtins__": {}}, {})
    raise ValueError("unknown task")


@lru_cache(maxsize=None)
def _cases(task):
    rng = random.Random(91153 + int(task[1:]))
    cases = []
    def add(*args):
        cases.append(list(args))

    if task == "P015":
        for n in (0, 1, 2, 5, 9, 10, 25, 100, 999, 10000, 1000000):
            add(n)
    elif task == "P019":
        words = "zero one two three four five six seven eight nine".split()
        for s in ("", "one", "nine zero", "three one five", "two two three three four five six", "nine eight seven six five four three two one zero"):
            add(s)
        for _ in range(55):
            add(" ".join(rng.choices(words, k=rng.randrange(1, 32))))
    elif task == "P028":
        for values in ([], [""], ["a", "b", "c"], ["ab", "", "c"], ["é", "λ", "🙂"], ["a b", "c\n", "d"]):
            add(values)
        alphabet = ["", "a", "b", "12", " ", "é", "\n", "xy"]
        for _ in range(65):
            add(rng.choices(alphabet, k=rng.randrange(0, 40)))
    elif task == "P035":
        for values in ([1], [-1], [1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10], [0.2, 0.1], [-1.4, -1.3, -1.9], [3, 3.5, 2]):
            add(values)
        for _ in range(230):
            add([round(rng.uniform(-10000, 10000), 5) for _ in range(rng.randrange(1, 30))])
        for _ in range(8):
            add([rng.randrange(-10, 10), rng.uniform(-10, 10), rng.randrange(-10, 10)])
    elif task == "P043":
        for values in ([], [0], [0, 0], [1], [1, -1], [1, 3, 5, 0], [2, 4, -5, 3, 5, 7], [0, 1, 0], [1, 2, 3, 7], [1000000, -1000000]):
            add(values)
        for _ in range(95):
            add([rng.randrange(-20, 21) for _ in range(rng.randrange(0, 25))])
    elif task == "P047":
        for values in ([1], [3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [2, 3], [-5, -2], [2, 2, 2], [1, 2, 2, 3]):
            add(values)
        for _ in range(150):
            add([round(rng.uniform(-100, 100), 4) for _ in range(rng.randrange(1, 31))])
        for _ in range(35):
            add([rng.randrange(-100, 101) for _ in range(rng.randrange(1, 31))])
    elif task == "P053":
        for a, b in ((2, 3), (5, 7), (0, 0), (-7, 12), (True, True), (True, 5), (10**29, 10**29), (-10**29, 10**29), (10**29, -1)):
            add(a, b)
        for _ in range(90):
            add(rng.randrange(-10**29, 10**29), rng.randrange(-10**29, 10**29))
    elif task == "P055":
        add(False)
        add(True)
        for n in [86, 71] + [x for x in range(87) if x not in (86, 71)]:
            add(n)
    elif task == "P064":
        for s in ("", "a", "y", "Y", "by", "boy", "ACEDY", "abcde", "AEIOU", "BCDFG", "yY", "YY", "xyY"):
            add(s)
        for _ in range(100):
            add("".join(rng.choices("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ", k=rng.randrange(1, 35))))
    elif task == "P075":
        nonpositive = sorted([-102, -2, -1, 0] + rng.sample(range(-101, -2), 26))
        for n in nonpositive + list(range(1, 100)):
            add(n)
    elif task == "P077":
        for n in (0, 1, -1, 2, -2, 8, -8, 27, -27, 64, 180, -180):
            add(n)
        for _ in range(35):
            root = rng.randrange(1, 450000000)
            cube = root ** 3
            add(cube)
            add(cube + rng.choice((-1, 1)))
            add(-cube)
            add(-cube + rng.choice((-1, 1)))
        for _ in range(25):
            add(rng.randrange(0, 10**26))
    elif task == "P095":
        for d in ({}, {"a": 1}, {"A": 1}, {"a": 1, "b": 2}, {"A": 1, "B": 2}, {"a": 1, "A": 2}, {"Name": 1, "Age": 2}, {"first_name": 1, "or$50,00ange": 2}, {"p": 1, "5": 2, "a": 3}, {"": 1}, {"1": 1}, {"8": 1}, {"2019": 1}, {"a1": 1, "b": 2}, {"A_1": 1, "B": 2}, {"abC": 1}):
            add(d)
        letters = "abcdeXYZ"
        extras = ["", "_1", "$2", "-9", "5"]
        for _ in range(80):
            keys = [rng.choice(letters) + rng.choice(extras) for _ in range(rng.randrange(1, 8))]
            add({key: i for i, key in enumerate(keys)})
    elif task == "P107":
        for n in list(range(1, 26)) + [31, 99, 100, 101, 111, 121, 500, 999, 1000]:
            add(n)
        for _ in range(75):
            add(rng.randrange(1, 1001))
    elif task == "P111":
        for s in ("", "a", "a b c", "a b b a", "b b b b a", " a", "a  b ", "h  i j j   k l  m  o o  ", " p r"):
            add(s)
        alphabet = "abcdefghijklmnop"
        for _ in range(110):
            tokens = rng.choices(alphabet, k=rng.randrange(1, 35))
            sep = [" ", "  ", "   "]
            s = "".join(rng.choice(sep) + t for t in tokens)
            s += rng.choice(["", " ", "  "])
            add(s)
    elif task == "P116":
        for values in ([], [1], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4], [-2, -3, -4, -5, -6], [7, 3, 7, 0], [8, 4, 2, 1]):
            add(values)
        for _ in range(95):
            add([rng.randrange(0, 100000) for _ in range(rng.randrange(0, 40))])
    elif task == "P121":
        for values in ([5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [1], [2], [-3, 2, -5, 4], [0, 1, 0, 1]):
            add(values)
        for _ in range(100):
            add([rng.randrange(-1000, 1001) for _ in range(rng.randrange(1, 55))])
    elif task == "P125":
        for txt in ("", "Hello world!", "Hello,world!", "abcdef", " a  b ", "a\nb", " a\n  b ", "a,b c", "a,b", "x,y,z", "b", "B", "bb", "bB2d", "   ", "\na b\n"):
            add(txt)
        alphabet = "abcdeXYZ"
        for _ in range(45):
            add("".join(rng.choices(alphabet, k=rng.randrange(1, 30))))
        for _ in range(40):
            parts = ["".join(rng.choices(alphabet, k=rng.randrange(1, 8))) for _ in range(rng.randrange(2, 8))]
            add(",".join(parts))
        for _ in range(40):
            parts = ["".join(rng.choices(alphabet, k=rng.randrange(1, 8))) for _ in range(rng.randrange(2, 8))]
            add(rng.choice(["", " ", "  "]) + rng.choice([" ", "  ", "\n"]).join(parts) + rng.choice(["", " "]))
    elif task == "P131":
        for n in (1, 2, 4, 8, 9, 10, 135, 235, 2468, 1111, 9999, 102030405):
            add(n)
        for _ in range(95):
            add(rng.randrange(1, 10**18))
    elif task == "P132":
        for s in ("", "[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[", "[][]]", "[][][]", "[[][][", "]][[", "[[[]]]", "[[]", "[[[]", "[[]]" * 100, "[]" * 200, "]" * 200 + "[" * 200, "[" * 230 + "]" * 239):
            add(s)
        for _ in range(90):
            add("".join(rng.choices("[]", k=rng.randrange(1, 470))))
    elif task == "P160":
        for ops, nums in ((["+", "*", "-"], [2, 3, 4, 5]), (["**", "**"], [2, 3, 2]), (["-", "//"], [1, 8, 3]), (["//", "*"], [7, 3, 2]), (["*", "+"], [4, 5, 6]), (["**"], [0, 0]), (["//"], [1, 2]), (["-", "-"], [2, 5, 7])):
            add(ops, nums)
        operators = ["+", "-", "*", "//", "**"]
        while len(cases) < 105:
            count = rng.randrange(1, 6)
            ops = rng.choices(operators, k=count)
            if any(a == b == "**" for a, b in zip(ops, ops[1:])):
                continue
            nums = [rng.randrange(0, 12) for _ in range(count + 1)]
            try:
                result = _reference(task, ops, nums)
                if isinstance(result, int) and result.bit_length() > 2048:
                    continue
            except (ZeroDivisionError, OverflowError, ValueError):
                continue
            add(ops, nums)

    expected = [_reference(task, *args) for args in cases]
    return cases, expected


_WORKER = r'''
import contextlib
import hashlib
import json
import os
import signal
import sys

def limit(signum, frame):
    raise TimeoutError()

def pack(x):
    if type(x).__module__.startswith('numpy') and hasattr(x, 'item'):
        x = x.item()
    if isinstance(x, bool):
        return ['bool', bool(x)]
    if isinstance(x, int):
        return ['int', str(int(x))]
    if isinstance(x, float):
        return ['float', repr(float(x))]
    if isinstance(x, str):
        if len(x) > 1000000:
            return ['strhash', len(x), hashlib.sha256(x.encode('utf-8')).hexdigest()]
        return ['str', str(x)]
    if isinstance(x, list):
        return ['list', [pack(v) for v in x]]
    if isinstance(x, tuple):
        return ['tuple', [pack(v) for v in x]]
    if isinstance(x, dict):
        if not all(type(k) is str for k in x):
            raise TypeError('unsupported result key')
        return ['dict', [[k, pack(v)] for k, v in x.items()]]
    raise TypeError('unsupported result')

try:
    fd = int(sys.argv[1])
    payload = json.load(sys.stdin)
    signal.signal(signal.SIGALRM, limit)
    with open(os.devnull, 'w') as null, contextlib.redirect_stdout(null), contextlib.redirect_stderr(null):
        namespace = {'__name__': '__submission__'}
        signal.setitimer(signal.ITIMER_REAL, 4.0)
        exec(compile(payload['code'], '<submission>', 'exec'), namespace)
        signal.setitimer(signal.ITIMER_REAL, 0)
        func = namespace.get(payload['name'])
        if not callable(func):
            raise TypeError('missing function')
        results = []
        for args in payload['cases']:
            signal.setitimer(signal.ITIMER_REAL, 4.0)
            value = func(*args)
            results.append(pack(value))
            signal.setitimer(signal.ITIMER_REAL, 0)
    output = json.dumps({'ok': True, 'results': results}, ensure_ascii=False).encode('utf-8')
except BaseException:
    output = b'{"ok": false}'
try:
    os.write(fd, output)
except BaseException:
    pass
'''


def _unpack(item):
    tag = item[0]
    if tag == "bool":
        return bool(item[1])
    if tag == "int":
        return int(item[1])
    if tag == "float":
        return float(item[1])
    if tag == "str":
        return item[1]
    if tag == "list":
        return [_unpack(v) for v in item[1]]
    if tag == "tuple":
        return tuple(_unpack(v) for v in item[1])
    if tag == "dict":
        return {k: _unpack(v) for k, v in item[1]}
    raise ValueError("bad result tag")


def _matches(item, expected):
    if item[0] == "strhash":
        return isinstance(expected, str) and item[1] == len(expected) and item[2] == hashlib.sha256(expected.encode("utf-8")).hexdigest()
    actual = _unpack(item)
    if actual == expected:
        return True
    if isinstance(expected, float) and isinstance(actual, (int, float)):
        return math.isfinite(actual) and math.isfinite(expected) and abs(actual - expected) <= 1e-6
    return False


def verify(task_id: str, code: str) -> str:
    """Return PASS when the submitted function passes this task's hidden cases."""
    try:
        if task_id not in _NAMES or not isinstance(code, str) or len(code) > 1_000_000:
            return "FAIL"
        cases, expected = _cases(task_id)
        payload = json.dumps({"code": code, "name": _NAMES[task_id], "cases": cases}, ensure_ascii=False)
        with tempfile.TemporaryFile() as result_file:
            subprocess.run(
                [sys.executable, "-I", "-c", _WORKER, str(result_file.fileno())],
                input=payload, text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                pass_fds=(result_file.fileno(),), timeout=28, check=False,
            )
            result_file.seek(0)
            raw = result_file.read(20_000_001)
        if len(raw) > 20_000_000:
            return "FAIL"
        output = json.loads(raw)
        if not output.get("ok") or len(output.get("results", [])) != len(expected):
            return "FAIL"
        return "PASS" if all(_matches(item, want) for item, want in zip(output["results"], expected)) else "FAIL"
    except BaseException:
        return "FAIL"
