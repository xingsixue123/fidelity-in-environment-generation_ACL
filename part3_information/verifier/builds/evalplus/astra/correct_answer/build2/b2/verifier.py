"""Deterministic function-task grader; submissions execute only in child Python.

No reference files or third-party packages are needed at grading time.
"""

import functools
import itertools
import json
import math
import os
import random
import signal
import subprocess
import sys
import tempfile
from collections import Counter


_NAMES = {
    "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
    "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
    "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
    "P121": "solution", "P125": "split_words", "P131": "digits",
    "P132": "is_nested", "P160": "do_algebra",
}
_TIMEOUT = 8
_OUTPUT_LIMIT = 4 * 1024 * 1024


def _pack(value):
    """Typed JSON, including dictionaries with non-string keys."""
    if value is None:
        return ["none"]
    if isinstance(value, bool):
        return ["bool", value]
    if isinstance(value, int):
        return ["int", str(value)]
    if isinstance(value, float):
        return ["float", value]
    if isinstance(value, str):
        return ["str", value]
    if isinstance(value, (tuple, list)):
        return ["tuple" if isinstance(value, tuple) else "list", [_pack(v) for v in value]]
    if isinstance(value, dict):
        return ["dict", [[_pack(k), _pack(v)] for k, v in value.items()]]
    raise TypeError("Unsupported test value")


def _unpack(value):
    tag = value[0]
    if tag == "none" and len(value) == 1:
        return None
    if len(value) != 2:
        raise ValueError("Invalid result")
    body = value[1]
    if tag == "bool" and type(body) is bool:
        return body
    if tag == "int" and type(body) is str:
        return int(body)
    if tag == "float" and type(body) in (int, float) and math.isfinite(body):
        return float(body)
    if tag == "str" and type(body) is str:
        return body
    if tag == "list":
        return [_unpack(v) for v in body]
    if tag == "tuple":
        return tuple(_unpack(v) for v in body)
    if tag == "dict":
        return {_unpack(k): _unpack(v) for k, v in body}
    raise ValueError("Invalid result type")


def _same(actual, expected, approximate=False):
    if type(expected) is bool:
        return type(actual) is bool and actual == expected
    if type(expected) in (int, float):
        if type(actual) not in (int, float):
            return False
        if actual == expected:
            return True
        return (approximate and type(expected) is float
                and math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-12))
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, (tuple, list)):
        return len(actual) == len(expected) and all(
            _same(a, b, approximate) for a, b in zip(actual, expected))
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            _same(actual[k], v, approximate) for k, v in expected.items())
    return actual == expected


def _cube(n):
    n = abs(n)
    lo, hi = 0, 1 << ((n.bit_length() + 2) // 3)
    while lo <= hi:
        mid = (lo + hi) // 2
        v = mid * mid * mid
        if v == n:
            return True
        if v < n:
            lo = mid + 1
        else:
            hi = mid - 1
    return False


def _nested_region(s):
    stack = []
    for ch in s:
        if ch == "[":
            stack.append(False)
        elif stack:
            nested = stack.pop()
            if nested:
                return True
            if stack:
                stack[-1] = True
    return False


def _nested_subsequence(s):
    progress = 0
    for ch in s:
        if ch == "[[]]"[progress]:
            progress += 1
            if progress == 4:
                return True
    return False


def _algebra(ops, values):
    """Independent precedence parser; never eval submitted or generated text."""
    i = 0

    def power():
        nonlocal i
        result = values[i]
        i += 1
        if i <= len(ops) and ops[i - 1] == "**":
            exponent = power()
            if exponent > 4096 and result > 1:
                raise ValueError("Oversized generated power")
            result = result ** exponent
            if result.bit_length() > 8192:
                raise ValueError("Oversized generated value")
        return result

    def product():
        result = power()
        while i <= len(ops) and ops[i - 1] in ("*", "//"):
            op = ops[i - 1]
            rhs = power()
            result = result * rhs if op == "*" else result // rhs
        return result

    result = product()
    while i <= len(ops):
        op = ops[i - 1]
        rhs = product()
        result = result + rhs if op == "+" else result - rhs
    return result


@functools.lru_cache(maxsize=20)
def _cases(task):
    rng = random.Random(0x71AC93 + int(task[1:]))
    cases = []

    def add(args, result):
        cases.append((args, result))

    if task == "P015":
        for n in list(range(81)) + [99, 100, 101, 255, 1000, 2000] + [rng.randrange(500) for _ in range(40)]:
            add((n,), " ".join(map(str, range(n + 1))))

    elif task == "P019":
        words = "zero one two three four five six seven eight nine".split()
        rank = {word: i for i, word in enumerate(words)}
        strings = ["", "three one five", " ".join(words[::-1]), "zero zero", "nine zero nine"]
        strings += words
        strings += [" ".join(rng.choices(words, k=rng.randrange(100))) for _ in range(160)]
        strings += ["  three   zero one  ", " ", "   nine   nine zero"]
        for s in strings:
            add((s,), " ".join(sorted(s.split(), key=rank.__getitem__)))

    elif task == "P028":
        arrays = [[], [""], ["", "", ""], ["a", "b", "c"], ["ab", "c", "de"],
                  [" ", "\n", "\t"], ["é", "🙂", "汉字", "\x00"], ["x" * 4096, "y", "z" * 1000]]
        alphabet = "abCD 09\n\t,é🙂\x00"
        for _ in range(140):
            arrays.append(["".join(rng.choices(alphabet, k=rng.randrange(20)))
                           for _ in range(rng.randrange(100))])
        for a in arrays:
            add((a,), "".join(a))

    elif task == "P035":
        arrays = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10], [-8], [0],
                  [-9, -3, -20], [5, 5, 5], [10**100, 10**100 - 1, -10**101],
                  [-1.25, -1.5, -9.0], [""], ["z", "aa", "B"], ["é", "汉", "🙂"]]
        for _ in range(150):
            arrays.append([rng.randrange(-10000, 10001) for _ in range(rng.randrange(1, 100))])
        for _ in range(40):
            arrays.append([rng.randrange(-10000, 10001) / 8 for _ in range(rng.randrange(1, 50))])
        for a in arrays:
            add((a,), sorted(a)[-1])

    elif task == "P043":
        arrays = [list(a) for n in range(5) for a in itertools.product((-2, -1, 0, 1, 2), repeat=n)]
        arrays += [[1, 3, 5, 0], [1, 3, -2, 1], [1, 2, 3, 7], [2, 4, -5, 3, 5, 7],
                   [10**80, -10**80], [0] * 20, [1] * 60 + [-1]]
        arrays += [[rng.randrange(-100, 101) for _ in range(rng.randrange(60))] for _ in range(100)]
        for a in arrays:
            add((a,), any(a[i] + a[j] == 0 for i in range(len(a)) for j in range(i)))

    elif task == "P047":
        arrays = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [9], [1, 2], [-5, -2],
                  [4, 4, 4, 4], [100, 0, 0], [2, 3, 2, 3], [0.1, 0.2], [-1.5, 0.5, 4.25]]
        for n in range(1, 101):
            arrays.append([rng.randrange(-1000, 1001) for _ in range(n)])
            arrays.append([rng.randrange(-1000, 1001) / 8 for _ in range(n)])
        for a in arrays:
            b = sorted(a)
            m = len(b) // 2
            add((a,), b[m] if len(b) % 2 else (b[m - 1] + b[m]) / 2)

    elif task == "P053":
        pairs = list(itertools.product(range(-10, 11), repeat=2))
        pairs += [(10**100, 1), (10**100, -10**100), (-(2**63), -1), (2**53, 1), (2**64, 2**64)]
        pairs += [(rng.randrange(-10**30, 10**30), rng.randrange(-10**30, 10**30)) for _ in range(120)]
        for x, y in pairs:
            add((x, y), x + y)

    elif task == "P055":
        a, b = 0, 1
        chosen = set(range(26)) | {30, 31, 32, 40, 50, 70, 71, 78, 79, 90, 100, 150, 200, 300}
        for n in range(301):
            if n in chosen:
                add((n,), a)
            a, b = b, a + b

    elif task == "P064":
        words = ["abcde", "ACEDY", "y", "Y", "yyy", "YyY", "YET", "rhythm", "sky",
                 "AEIOU", "aeiouy", "system", "analysis", "b", "queue", "SYZYGY"]
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        words += list(alphabet)
        words += ["".join(rng.choices(alphabet, k=rng.randrange(1, 100))) for _ in range(160)]
        for s in words:
            add((s,), sum(ch in "aeiouAEIOU" for ch in s) + int(s[-1] in "yY"))

    elif task == "P075":
        primes = [p for p in range(2, 100) if all(p % d for d in range(2, math.isqrt(p) + 1))]
        products = {p * q * r for p in primes for q in primes for r in primes if p * q * r < 100}
        for n in range(-100, 100):
            add((n,), n in products)

    elif task == "P077":
        nums = set(range(-600, 601))
        for r in list(range(2, 65)) + [99, 100, 999, 10000, 65536, 1000000, 10**9]:
            for delta in (-2, -1, 0, 1, 2):
                nums.update((r**3 + delta, -(r**3 + delta)))
        nums.update(rng.randrange(-10**20, 10**20) for _ in range(100))
        for n in sorted(nums):
            add((n,), _cube(n))

    elif task == "P095":
        dictionaries = [{}, {"a": "apple", "b": "banana"}, {"a": 1, "A": 2, "B": 3},
                        {"a": 1, 8: "banana"}, {"Name": "John", "Age": "36"}, {"STATE": "NC", "ZIP": "12345"},
                        {"": 1}, {"123": 1}, {"!": 1}, {"a1": 1, "z_": 2}, {"A1": 2, "Z_": 3},
                        {None: 0}, {(1, 2): "a"}, {False: "A"}, {"é": None, "ß": []}, {"É": "a", "Ω": "b"}]
        keys = ["a", "Z", "abc", "ABC", "Ab", "aBc", "", "0", "_", "a-1", "A 2", 7, None, ("a",)]
        for _ in range(220):
            dictionaries.append({k: rng.choice([None, 0, "IGNORE", "ignore"]) for k in rng.sample(keys, rng.randrange(1, 9))})
        for d in dictionaries:
            expected = bool(d) and (all(isinstance(k, str) and k.islower() for k in d)
                                    or all(isinstance(k, str) and k.isupper() for k in d))
            add((d,), expected)

    elif task == "P107":
        even = odd = 0
        for n in range(1, 1001):
            if str(n) == str(n)[::-1]:
                if n % 2:
                    odd += 1
                else:
                    even += 1
            add((n,), (even, odd))

    elif task == "P111":
        strings = ["", "a b c", "a b b a", "a b c a b", "b b b b a", "z", "a a a", "z y x"]
        for n in range(1, 7):
            strings += [" ".join(a) for a in itertools.product("ab", repeat=n)]
        strings += [" ".join(rng.choices("abcdefghijklmnopqrstuvwxyz", k=rng.randrange(120))) for _ in range(180)]
        for s in strings:
            counts = Counter(s.split())
            maximum = max(counts.values(), default=0)
            add((s,), {k: v for k, v in counts.items() if v == maximum})

    elif task == "P116":
        arrays = [[], [0], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4], [3, 4], [7, 8, 3, 16, 0],
                  [8, 4, 2, 1], [5, 3, 6, 9, 10, 12], [3, 0, 3, 0, 1],
                  [2**100, 2**100 - 1, 2**90 + 1, 0], list(range(100, -1, -1))]
        arrays += [list(a) for n in range(4) for a in itertools.product((0, 1, 2, 3, 4), repeat=n)]
        arrays += [[rng.randrange(2**rng.randrange(1, 80)) for _ in range(rng.randrange(100))] for _ in range(150)]
        for a in arrays:
            add((a,), sorted(a, key=lambda n: (n.bit_count(), n)))

    elif task == "P121":
        arrays = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [-1, -3, -5, -7],
                  [0], [1], [2, 9], [10**50 + 1, 3, -(10**50 + 3)]]
        arrays += [list(a) for n in range(1, 5) for a in itertools.product((-2, -1, 0, 1, 2), repeat=n)]
        arrays += [[rng.randrange(-10000, 10001) for _ in range(rng.randrange(1, 100))] for _ in range(120)]
        for a in arrays:
            add((a,), sum(v for i, v in enumerate(a) if i % 2 == 0 and v % 2))

    elif task == "P125":
        strings = ["Hello world!", "Hello,world!", "abcdef", "", " ", "  a   b  ", "a\tb", "a\nb", "a\rb",
                   "a, b,c", "a,b c,d", "a,b\tc,d", ",", ",a,,b,", "a,", ",a", "ABCDEF",
                   "abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "bdfhjlnprtvxz", "acegikmoqsuwy", "01234!_-"]
        alphabet = "abcdeXYZ09!_"
        for _ in range(180):
            parts = ["".join(rng.choices(alphabet, k=rng.randrange(8))) for _ in range(rng.randrange(1, 10))]
            strings.append(rng.choice(["", ",", " ", "  ", "\n", "\t", "\r"]).join(parts))
        for s in strings:
            if any(ch in " \t\n\r" for ch in s):
                result = s.split()
            elif "," in s:
                result = s.split(",")
            else:
                result = sum(ch in "bdfhjlnprtvxz" for ch in s)
            add((s,), result)

    elif task == "P131":
        nums = list(range(1, 1001)) + [235, 24680, 10101, 13579, 90009, int("9" * 100), int("2" * 100)]
        nums += [rng.randrange(1, 10**rng.randrange(1, 90)) for _ in range(160)]
        for n in nums:
            odds = [int(c) for c in str(n) if c in "13579"]
            add((n,), math.prod(odds) if odds else 0)

    elif task == "P132":
        strings = ["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[", "[" * 100, "]" * 100,
                   "[" * 100 + "]" * 100, "]" * 30 + "[[]]" + "[" * 30]
        strings += ["".join(s) for n in range(11) for s in itertools.product("[]", repeat=n)]
        strings += ["".join(rng.choices("[]", k=rng.randrange(1, 100))) for _ in range(200)]
        for s in strings:
            result = _nested_region(s)
            if result == _nested_subsequence(s):
                add((s,), result)

    elif task == "P160":
        expressions = [(["+", "*", "-"], [2, 3, 4, 5]), (["**", "**"], [2, 3, 2]),
                       (["-", "-"], [10, 3, 2]), (["//", "*"], [8, 3, 2]), (["*", "//"], [7, 5, 3]),
                       (["-", "//"], [1, 7, 2]), (["**"], [0, 0]), (["**"], [3, 50]),
                       (["+", "*"], [10**40, 3, 10**40]), (["**", "**"], [2, 0, 0]),
                       (["//", "**"], [100, 2, 3]), (["**", "//"], [2, 5, 3])]
        operators = ["+", "-", "*", "//", "**"]
        for op in operators:
            for x in range(10):
                for y in range(7):
                    expressions.append(([op], [x, y]))
        for ops in itertools.product(operators, repeat=2):
            for vals in ([2, 3, 2], [7, 2, 3], [0, 1, 0], [5, 0, 2]):
                expressions.append((list(ops), list(vals)))
        for _ in range(300):
            count = rng.randrange(2, 8)
            ops = rng.choices(operators, weights=[4, 4, 4, 3, 1], k=count - 1)
            vals = [rng.randrange(5) for _ in range(count)]
            expressions.append((ops, vals))
        for ops, vals in expressions:
            try:
                result = _algebra(ops, vals)
            except (ZeroDivisionError, ValueError, OverflowError):
                continue
            add((ops, vals), result)
    else:
        raise ValueError("Unknown task")

    # Fixed permutation and repeated calls expose order assumptions and stale state.
    rng.shuffle(cases)
    cases.extend(cases[:min(8, len(cases))])
    return tuple(cases)


_WORKER = r'''
import json, math, numbers, os, resource, sys, types

resource.setrlimit(resource.RLIMIT_CPU, (7, 7))
resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2, 4 * 1024**2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

# Keep the result channel separate from both Python and native-code printing.
result_fd = os.dup(1)
null_fd = os.open(os.devnull, os.O_RDWR)
os.dup2(null_fd, 1)
os.dup2(null_fd, 2)
os.close(null_fd)

def unpack(value):
    tag = value[0]
    if tag == 'none': return None
    body = value[1]
    if tag == 'int': return int(body)
    if tag in ('str', 'float', 'bool'): return body
    if tag == 'list': return [unpack(v) for v in body]
    if tag == 'tuple': return tuple(unpack(v) for v in body)
    if tag == 'dict': return {unpack(k): unpack(v) for k, v in body}
    raise ValueError('input type')

def pack(value, depth=0):
    if depth > 30: raise ValueError('result nesting')
    if value is None: return ['none']
    if isinstance(value, bool): return ['bool', bool(value)]
    if type(value).__module__ == 'numpy' and type(value).__name__ in ('bool_', 'bool'):
        return ['bool', bool(value)]
    if isinstance(value, numbers.Integral): return ['int', str(int(value))]
    if isinstance(value, numbers.Real):
        v = float(value)
        if not math.isfinite(v): raise ValueError('nonfinite result')
        return ['float', v]
    if isinstance(value, str):
        if len(value) > 1000000: raise ValueError('result size')
        return ['str', str(value)]
    if isinstance(value, (list, tuple)):
        if len(value) > 100000: raise ValueError('result size')
        return ['tuple' if isinstance(value, tuple) else 'list', [pack(v, depth+1) for v in value]]
    if isinstance(value, dict):
        if len(value) > 100000: raise ValueError('result size')
        return ['dict', [[pack(k, depth+1), pack(v, depth+1)] for k, v in value.items()]]
    raise TypeError('result type')

def main():
    request = json.loads(sys.stdin.buffer.read())
    # Submissions reading stdin see EOF rather than blocking on grader input.
    with open(os.devnull, 'rb') as null_input:
        os.dup2(null_input.fileno(), 0)
    module = types.ModuleType('submission')
    module.__file__ = 'submission.py'
    sys.modules['submission'] = module
    namespace = module.__dict__
    exec(compile(request['code'], 'submission.py', 'exec'), namespace, namespace)
    function = namespace.get(request['name'])
    if not callable(function): raise TypeError('missing function')
    results = []
    for arguments in request['args']:
        results.append(pack(function(*unpack(arguments))))
    data = json.dumps(results, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode('ascii')
    if len(data) > 4 * 1024**2: raise ValueError('result size')
    with os.fdopen(result_fd, 'wb') as stream:
        stream.write(data)

try:
    main()
except BaseException:
    os._exit(1)
os._exit(0)
'''


def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except BaseException:
        pass
    try:
        proc.wait(timeout=1)
    except BaseException:
        pass


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL, including for malformed, crashing or hanging code."""
    proc = None
    try:
        if type(task_id) is not str or task_id not in _NAMES or type(code) is not str:
            return "FAIL"
        if len(code) > 1024 * 1024:
            return "FAIL"
        cases = _cases(task_id)
        payload = json.dumps({"code": code, "name": _NAMES[task_id],
                              "args": [_pack(args) for args, _ in cases]},
                             ensure_ascii=True, separators=(",", ":")).encode("ascii")
        env = os.environ.copy()
        for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            env[name] = "1"
        env["PYTHONHASHSEED"] = "0"
        root = os.path.dirname(os.path.abspath(__file__))
        with tempfile.TemporaryDirectory(prefix=".grader-", dir=root) as directory:
            path = os.path.join(directory, "results.json")
            with open(path, "w+b") as output:
                proc = subprocess.Popen(
                    [sys.executable, "-I", "-c", _WORKER], stdin=subprocess.PIPE,
                    stdout=output, stderr=subprocess.DEVNULL, cwd=directory,
                    env=env, start_new_session=True,
                )
                try:
                    proc.communicate(input=payload, timeout=_TIMEOUT)
                finally:
                    _kill_group(proc)
                    returncode = proc.returncode
                    proc = None
                if returncode != 0:
                    return "FAIL"
                output.seek(0)
                raw = output.read(_OUTPUT_LIMIT + 1)
                if len(raw) > _OUTPUT_LIMIT:
                    return "FAIL"
            results = json.loads(raw)
            if type(results) is not list or len(results) != len(cases):
                return "FAIL"
            for packed, (_, expected) in zip(results, cases):
                if not _same(_unpack(packed), expected, approximate=task_id == "P047"):
                    return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"
    finally:
        if proc is not None:
            _kill_group(proc)
