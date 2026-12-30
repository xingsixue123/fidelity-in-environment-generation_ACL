"""Hidden, subprocess-isolated verifier for the twenty supplied tasks."""

import json
import os
import random
import signal
import subprocess
import sys


FUNCTIONS = {
    "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
    "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
    "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
    "P121": "solution", "P125": "split_words", "P131": "digits",
    "P132": "is_nested", "P160": "do_algebra",
}

_WORKER = r'''
import contextlib
import json
import os
import sys

def equal(actual, expected, kind):
    if kind == 'bool':
        return type(actual) is bool and actual is expected
    if kind == 'tuple':
        return isinstance(actual, tuple) and list(actual) == expected
    if kind == 'list':
        return isinstance(actual, list) and actual == expected
    if kind == 'dict':
        return isinstance(actual, dict) and actual == expected
    if kind == 'str':
        return isinstance(actual, str) and actual == expected
    if kind == 'number':
        return not isinstance(actual, (bool, str, bytes, list, tuple, dict)) and actual == expected
    return False

try:
    payload = json.load(sys.stdin)
    namespace = {'__name__': 'submission'}
    with open(os.devnull, 'w') as null, contextlib.redirect_stdout(null), contextlib.redirect_stderr(null):
        exec(compile(payload['code'], '<submission>', 'exec'), namespace)
        fn = namespace[payload['function']]
        if not callable(fn):
            raise TypeError('missing callable')
        for args, expected, kind in payload['cases']:
            if payload['function'] == 'check_dict_case':
                args = [dict(args[0])]
            result = fn(*args)
            if not equal(result, expected, kind):
                raise AssertionError('wrong result')
    print('PASS')
except BaseException:
    print('FAIL')
'''


def _kind(value):
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, tuple):
        return "tuple"
    if isinstance(value, list):
        return "list"
    if isinstance(value, dict):
        return "dict"
    if isinstance(value, str):
        return "str"
    return "number"


def _cases(task_id):
    rng = random.Random(9137 + int(task_id[1:]))
    cases = []

    def add(*args, result):
        cases.append((args, result, _kind(result)))

    if task_id == "P015":
        for n in [0, 1, 2, 5, 9, 10, 11, 20, 99, 100, 216] + [rng.randrange(0, 250) for _ in range(12)]:
            add(n, result=" ".join(map(str, range(n + 1))))

    elif task_id == "P019":
        names = "zero one two three four five six seven eight nine".split()
        for words in [[], ["zero"], ["nine", "zero"], ["three", "one", "five"],
                      names, list(reversed(names)), ["two"] * 6]:
            add(" ".join(words), result=" ".join(sorted(words, key=names.index)))
        add("  three   one five  ", result="one three five")
        for _ in range(25):
            words = [rng.choice(names) for _ in range(rng.randrange(1, 20))]
            s = " ".join(words)
            add(s, result=" ".join(sorted(words, key=names.index)))

    elif task_id == "P028":
        lists = [[], [""], ["a", "b", "c"], ["ab", "", "c"],
                 ["a b", "c\n", "3"], ["é", "λ", "🙂"], ["x"] * 80]
        alphabet = ["", "a", "bc", " ", "0", "\n", "xy"]
        lists += [[rng.choice(alphabet) for _ in range(rng.randrange(0, 35))] for _ in range(20)]
        for strings in lists:
            add(strings, result="".join(strings))

    elif task_id == "P035":
        lists = [[0], [-7], [1, 2, 3], [3, 2, 1], [-9, -2, -4], [5, 5, 5],
                 [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10], [0.5, -1.2, 2.75]]
        lists += [[rng.randrange(-1000, 1001) for _ in range(rng.randrange(1, 40))] for _ in range(25)]
        for values in lists:
            add(values, result=max(values))

    elif task_id == "P043":
        lists = [[], [0], [0, 0], [1], [1, 1], [1, -1], [2, 4, -5, 3, 5, 7],
                 [10, -9, 9], [-100, 100], [1, 3, -2, 1]]
        lists += [[rng.randrange(-15, 16) for _ in range(rng.randrange(0, 25))] for _ in range(40)]
        for values in lists:
            add(values, result=any(values[i] + values[j] == 0
                                   for i in range(len(values)) for j in range(i + 1, len(values))))

    elif task_id == "P047":
        lists = [[1], [3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20],
                 [2, 1], [-9, -3, -5, -7], [1, 1, 1, 2], [1.5, 2.5, 3.5, 4.5]]
        lists += [[rng.randrange(-100, 101) for _ in range(rng.randrange(1, 30))] for _ in range(25)]
        for values in lists:
            s = sorted(values)
            k = len(s) // 2
            add(values, result=s[k] if len(s) % 2 else (s[k - 1] + s[k]) / 2)

    elif task_id == "P053":
        pairs = [(2, 3), (5, 7), (0, 0), (-2, 2), (-10, -20),
                 (10**20, -10**20), (10**30, 10**30)]
        pairs += [(rng.randrange(-10**7, 10**7), rng.randrange(-10**7, 10**7)) for _ in range(30)]
        for x, y in pairs:
            add(x, y, result=x + y)

    elif task_id == "P055":
        ns = [0, 1, 2, 3, 5, 8, 10, 20, 30, 40, 50, 70, 100]
        a, b = 0, 1
        fibs = [a]
        for _ in range(max(ns)):
            a, b = b, a + b
            fibs.append(a)
        for n in ns:
            add(n, result=fibs[n])

    elif task_id == "P064":
        words = ["", "abcde", "ACEDY", "hello", "world", "amazing", "YET",
                 "system", "analysis", "y", "Y", "yy", "Yy", "rhythm", "AEIOU",
                 "bcdfg", "boy", "BOY", "yoyo", "aY", "yA"]
        letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        words += ["".join(rng.choice(letters) for _ in range(rng.randrange(1, 30))) for _ in range(25)]
        for s in words:
            add(s, result=sum(ch.lower() in "aeiou" or (ch.lower() == "y" and i == len(s) - 1)
                              for i, ch in enumerate(s)))

    elif task_id == "P075":
        def three_factors(n):
            if n < 2:
                return False
            count, d = 0, 2
            while d * d <= n:
                while n % d == 0:
                    n //= d
                    count += 1
                d += 1
            return count + (n > 1) == 3
        for n in [-100, -10, -1] + list(range(100)):
            add(n, result=three_factors(n))

    elif task_id == "P077":
        ns = [-1000000, -9261, -1000, -512, -64, -27, -8, -1, 0, 1, 2,
              8, 9, 26, 27, 63, 64, 65, 125, 180, 1000, 9261, 1000000]
        ns += [rng.randrange(-20000, 20001) for _ in range(25)]
        cubes = {i**3 for i in range(-101, 102)}
        for n in ns:
            add(n, result=n in cubes)

    elif task_id == "P095":
        dictionaries = [{}, {"a": 1}, {"A": 1}, {"a": 1, "b": 2},
                        {"A": 1, "B": 2}, {"a": 1, "A": 2}, {"Name": 1},
                        {"abc": 1, "def": 2}, {"ABC": 1, "XYZ": 2},
                        {"a1": 1, "b2": 2}, {"A1": 1, "B2": 2},
                        {"123": 1}, {"a": 1, "123": 2}, {"": 1},
                        {"STATE": 1, "ZIP": 2}, {"a": 1, "b": 2, "C": 3},
                        {8: 1}, {"a": 1, 8: 2}, {None: 1}, {"A": 1, None: 2}]
        dictionaries += [{str(i): i} for i in range(3)]
        for d in dictionaries:
            keys = list(d)
            add(list(d.items()), result=bool(keys) and (all(isinstance(k, str) and k.islower() for k in keys)
                                                         or all(isinstance(k, str) and k.isupper() for k in keys)))

    elif task_id == "P107":
        ns = [1, 2, 3, 8, 9, 10, 11, 12, 22, 99, 100, 101, 111, 121,
              191, 202, 999, 1000]
        ns += [rng.randrange(1, 1001) for _ in range(15)]
        for n in ns:
            pals = [i for i in range(1, n + 1) if str(i) == str(i)[::-1]]
            add(n, result=(sum(i % 2 == 0 for i in pals), sum(i % 2 == 1 for i in pals)))

    elif task_id == "P111":
        strings = ["", "   ", "a", "a b c", "a b b a", "a b c a b", "b b b b a",
                   "  a   b  a  ", "z y z y x", "a a a b b c c c"]
        strings += [" ".join(rng.choice("abcdef") for _ in range(rng.randrange(0, 35)))
                    for _ in range(25)]
        for s in strings:
            counts = {ch: s.split().count(ch) for ch in s.split()}
            maximum = max(counts.values(), default=0)
            add(s, result={ch: count for ch, count in counts.items() if count == maximum})

    elif task_id == "P116":
        arrays = [[], [0], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4],
                  [7, 3, 5, 6, 9], [8, 4, 2, 1], [3, 3, 1, 1, 0],
                  [1023, 512, 255, 256, 0]]
        arrays += [[rng.randrange(0, 1025) for _ in range(rng.randrange(0, 35))] for _ in range(25)]
        for arr in arrays:
            add(arr, result=sorted(arr, key=lambda x: (x.bit_count(), x)))

    elif task_id == "P121":
        lists = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321],
                 [0], [-1], [-3, 2, -5, 7], [2, 3, 4, 5, 6]]
        lists += [[rng.randrange(-100, 101) for _ in range(rng.randrange(1, 35))] for _ in range(25)]
        for values in lists:
            add(values, result=sum(x for x in values[::2] if x % 2))

    elif task_id == "P125":
        strings = ["", "  ", "Hello world!", "Hello,world!", "abcdef", "bdfhj",
                   "acegi", "ABCdef", "a,b,c", ",a,,b,", "a b,c", " a  b ",
                   "a\tb", "a\nb", "a,b c", "123!", "xyz", "BDF", "bbbbb"]
        strings += ["".join(rng.choice("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!?")
                            for _ in range(rng.randrange(1, 25))) for _ in range(15)]
        for s in strings:
            if any(ch.isspace() for ch in s):
                expected = s.split()
            elif "," in s:
                expected = s.split(",")
            else:
                expected = sum("a" <= ch <= "z" and (ord(ch) - ord("a")) % 2 == 1 for ch in s)
            add(s, result=expected)

    elif task_id == "P131":
        ns = [1, 2, 4, 10, 20, 235, 13579, 24680, 1001, 333, 999, 101010]
        ns += [rng.randrange(1, 10**10) for _ in range(30)]
        for n in ns:
            odds = [int(c) for c in str(n) if int(c) % 2]
            product = 1
            for x in odds:
                product *= x
            add(n, result=product if odds else 0)

    elif task_id == "P132":
        strings = ["", "[]", "[][]", "[[]]", "[[][]]", "[[]][[",
                   "[]]]]]]][[[[[]", "[[", "]]", "[[[]]]", "[[]", "[]]", "][[[]]",
                   "[[]]]][", "[[[]", "[][[]]", "[[[][]]]"]
        strings += ["".join(rng.choice("[]") for _ in range(rng.randrange(0, 32))) for _ in range(70)]
        def nested(s):
            for start, ch in enumerate(s):
                if ch != "[":
                    continue
                depth = peak = 0
                for c in s[start:]:
                    depth += 1 if c == "[" else -1
                    peak = max(peak, depth)
                    if depth == 0:
                        if peak >= 2:
                            return True
                        break
            return False
        for s in strings:
            add(s, result=nested(s))

    elif task_id == "P160":
        examples = [(["+", "*", "-"], [2, 3, 4, 5]),
                    (["+"], [0, 0]), (["-"], [2, 5]),
                    (["//"], [7, 2]), (["//"], [2, 7]),
                    (["**"], [2, 5]), (["+", "*"], [1, 2, 3]),
                    (["*", "+"], [2, 3, 4]),
                    (["**", "**"], [2, 3, 2]),
                    (["//", "+"], [10, 3, 2]),
                    (["-", "//"], [1, 5, 2]),
                    (["*", "**"], [3, 2, 3]),
                    (["+", "//", "*"], [7, 9, 2, 3]),
                    (["//", "//"], [17, 2, 2])]
        ops = ["+", "-", "*", "//", "**"]
        for _ in range(35):
            count = rng.randrange(1, 5)
            operators = [rng.choice(ops) for _ in range(count)]
            for i in range(1, count):
                if operators[i] == operators[i - 1] == "**":
                    operators[i] = "+"
            operands = [rng.randrange(0, 7) for _ in range(count + 1)]
            for i, op in enumerate(operators):
                if op == "//" and operands[i + 1] == 0:
                    operands[i + 1] = rng.randrange(1, 7)
                if op == "**":
                    operands[i + 1] = min(operands[i + 1], 3)
            expression = " ".join([str(operands[0])] + [piece for pair in zip(operators, operands[1:])
                                                       for piece in (pair[0], str(pair[1]))])
            try:
                value = eval(expression, {"__builtins__": {}}, {})
                if isinstance(value, int) and value.bit_length() < 10000:
                    examples.append((operators, operands))
            except (ZeroDivisionError, OverflowError, ValueError):
                pass
        for operators, operands in examples:
            expression = " ".join([str(operands[0])] + [piece for pair in zip(operators, operands[1:]) for piece in (pair[0], str(pair[1]))])
            add(operators, operands, result=eval(expression, {"__builtins__": {}}, {}))

    return cases


def verify(task_id: str, code: str) -> str:
    """Return PASS if a submission passes the task's hidden cases, else FAIL."""
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str) or len(code) > 200_000:
            return "FAIL"
        payload = json.dumps({"code": code, "function": FUNCTIONS[task_id],
                              "cases": _cases(task_id)}, ensure_ascii=True)
        proc = subprocess.Popen([sys.executable, "-I", "-c", _WORKER],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, text=True,
                                start_new_session=True)
        try:
            out, _ = proc.communicate(payload, timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            return "FAIL"
        return "PASS" if proc.returncode == 0 and out.strip() == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"
