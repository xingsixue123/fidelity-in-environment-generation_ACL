"""Deterministic hidden checks for the twenty tasks described in DECISIONS.md.

Only the disposable worker executes submitted source. Expected answers and
comparisons stay in the caller. This is process isolation, not an OS sandbox.
"""

from collections import Counter
from functools import lru_cache
from itertools import product
import json
import math
import os
import random
import signal
import subprocess
import sys
import tempfile


_NAMES = {
    "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
    "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
    "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
    "P121": "solution", "P125": "split_words", "P131": "digits",
    "P132": "is_nested", "P160": "do_algebra",
}
_TIMEOUT = 12
_MAX_CODE = 2 * 1024 * 1024
_MAX_RESULT = 8 * 1024 * 1024


def _cube(n):
    """An exact integer oracle, including negative cubes."""
    n = abs(n)
    lo, hi = 0, 1 << ((n.bit_length() + 2) // 3)
    while lo <= hi:
        mid = (lo + hi) // 2
        value = mid * mid * mid
        if value == n:
            return True
        if value < n:
            lo = mid + 1
        else:
            hi = mid - 1
    return False


def _nested_subsequence(s):
    # Any balanced nested subsequence contains the four-symbol pattern [[]].
    matched = 0
    for ch in s:
        if ch == "[[]]"[matched]:
            matched += 1
            if matched == 4:
                return True
    return False


def _nested_substring(s):
    # Track matched pairs: a pair containing a complete pair is nested.
    stack = []
    for ch in s:
        if ch == "[":
            stack.append(False)
        elif stack:
            has_inner_pair = stack.pop()
            if has_inner_pair:
                return True
            if stack:
                stack[-1] = True
    return False


def _algebra(ops, nums):
    """Evaluate precedence with three reduction passes, without eval."""
    values, pending = list(nums), list(ops)
    # Exponentiation associates right to left.
    for i in range(len(pending) - 1, -1, -1):
        if pending[i] == "**":
            a, b = values[i:i + 2]
            # Keep generated expressions small before doing exponentiation.
            if a > 1 and (b > 512 or a.bit_length() * b > 2048):
                raise ValueError("expression too large for the test suite")
            if b < 0:
                raise ValueError("negative exponent is outside the input domain")
            values[i:i + 2] = [pow(a, b)]
            pending.pop(i)
    i = 0
    while i < len(pending):
        op = pending[i]
        if op in ("*", "//"):
            a, b = values[i:i + 2]
            values[i:i + 2] = [a * b if op == "*" else a // b]
            pending.pop(i)
        else:
            i += 1
    answer = values[0]
    for op, value in zip(pending, values[1:]):
        answer = answer + value if op == "+" else answer - value
    if answer.bit_length() > 2048:
        raise ValueError("expression result too large for the test suite")
    return answer


@lru_cache(maxsize=20)
def _cases(task_id):
    """Return tuples of (positional arguments, expected result)."""
    rng = random.Random(0x5EED_2026 + int(task_id[1:]))
    cases = []

    def add(expected, *args):
        cases.append((args, expected))

    if task_id == "P015":
        for n in list(range(41)) + [49, 50, 99, 100, 101, 255, 999, 1024, 2000] + [rng.randrange(2001) for _ in range(40)]:
            add(" ".join(str(i) for i in range(n + 1)), n)

    elif task_id == "P019":
        words = "zero one two three four five six seven eight nine".split()
        samples = [list(xs) for length in range(4) for xs in product(words, repeat=length)]
        samples += [words, words[::-1], words * 5]
        samples += [rng.choices(words, k=rng.randrange(1, 201)) for _ in range(100)]
        for xs in samples:
            expected = " ".join(w for w in words for _ in range(xs.count(w)))
            add(expected, " ".join(xs))
        for s in [" ", "   ", "  one  zero  ", "nine   nine two", " zero "]:
            add(" ".join(sorted(s.split(), key=words.index)), s)

    elif task_id == "P028":
        samples = [[], [""], ["", "", ""], ["a", "b", "c"], ["a", "", "b"],
                   [" ", "\t", "\n"], ["ab", "ab", "c"], ["é", "中", "🙂"],
                   ["a\x00b", "\x00"], ["x" * 10000, "y"], ["a"] * 300]
        samples += [list(xs) for n in range(4) for xs in product(["", "a", "bc", " "], repeat=n)]
        alphabet = "ab AZ09\n\t\x00é中🙂"
        for _ in range(120):
            samples.append(["".join(rng.choices(alphabet, k=rng.randrange(31))) for _ in range(rng.randrange(50))])
        for xs in samples:
            add("".join(xs), xs)

    elif task_id == "P035":
        samples = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
                   [-8], [0], [-100, -9, -21], [9, 1, 9], [10**80, -(10**90), 7],
                   [-0.5, -0.25, -2.0], [1, 1.5, -4, 0.0]]
        samples += [list(xs) for n in range(1, 6) for xs in product([-3, 0, 2], repeat=n)]
        for _ in range(150):
            xs = [rng.randint(-100000, 100000) / 4 for _ in range(rng.randint(1, 100))]
            samples.append(xs)
        for xs in samples:
            add(sorted(xs)[-1], xs)

    elif task_id == "P043":
        samples = [list(xs) for n in range(6) for xs in product([-2, -1, 0, 1, 2], repeat=n)]
        samples += [[1, 3, 5, 0], [1, 3, -2, 1], [2, 4, -5, 3, 5, 7],
                    [10**80, 7, -(10**80)], [10**80, -(10**80) + 1], [0] * 50]
        for _ in range(100):
            xs = [rng.randrange(1, 100000) for _ in range(rng.randrange(80))]
            if xs and rng.randrange(2):
                xs.append(-rng.choice(xs))
            rng.shuffle(xs)
            samples.append(xs)
        for xs in samples:
            add(any(a + b == 0 for i, a in enumerate(xs) for b in xs[i + 1:]), xs)

    elif task_id == "P047":
        samples = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [4], [1, 2],
                   [-2, -1], [1, 100, 2, 3], [0.125, 0.375], [-0.5, 1.25, 0.0],
                   [10**30, 0, -(10**30)], [9] * 100]
        samples += [list(xs) for n in range(1, 6) for xs in product([-3, 0, 2], repeat=n)]
        samples += [[rng.randint(-10000, 10000) / 8 for _ in range(rng.randint(1, 150))] for _ in range(160)]
        for xs in samples:
            ordered = sorted(xs)
            n = len(xs)
            expected = ordered[n // 2] if n % 2 else (ordered[n // 2 - 1] + ordered[n // 2]) / 2
            add(expected, xs)

    elif task_id == "P053":
        vals = list(range(-8, 9)) + [2**53 - 1, 2**53 + 1, 2**63, -(2**63), 10**80, -(10**80)]
        for x, y in product(vals, repeat=2):
            add(x + y, x, y)
        for _ in range(100):
            x, y = rng.randint(-(10**40), 10**40), rng.randint(-(10**40), 10**40)
            add(x + y, x, y)

    elif task_id == "P055":
        sequence = [0, 1]
        for _ in range(299):
            sequence.append(sequence[-2] + sequence[-1])
        for n in list(range(31)) + [35, 40, 50, 70, 71, 78, 100, 127, 200, 300, 2, 1, 0, 10]:
            add(sequence[n], n)

    elif task_id == "P064":
        samples = ["abcde", "ACEDY", "y", "Y", "yy", "YYY", "yaya", "YET", "sky",
                   "rhythm", "AEIOUaeiou", "aeiouy", "byby", "b", "BCDFG", "a" * 300]
        samples += ["".join(xs) for n in range(1, 5) for xs in product("aYyb", repeat=n)]
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        samples += ["".join(rng.choices(alphabet, k=rng.randint(1, 150))) for _ in range(160)]
        for s in samples:
            lower = s.lower()
            add(sum(lower.count(ch) for ch in "aeiou") + int(lower.endswith("y")), s)

    elif task_id == "P075":
        primes = [n for n in range(2, 100) if all(n % d for d in range(2, math.isqrt(n) + 1))]
        valid = {p * q * r for p in primes for q in primes for r in primes if p * q * r < 100}
        for n in list(range(-20, 100)) + [-10000, -(10**30)]:
            add(n in valid, n)

    elif task_id == "P077":
        vals = list(range(-1000, 1001))
        roots = list(range(-30, 31)) + [-1000000, -999983, -65536, -10001, 10001, 65536, 999983, 1000000]
        for root in roots:
            vals += [root**3 + offset for offset in (-2, -1, 0, 1, 2)]
        vals += [rng.randint(-(10**18), 10**18) for _ in range(180)]
        for n in vals:
            add(_cube(n), n)

    elif task_id == "P095":
        samples = [{}, {"a": "apple", "b": "banana"}, {"a": 1, "A": 2, "B": 3},
                   {"a": 1, 8: 2}, {"Name": 1, "Age": 2}, {"STATE": "NC", "ZIP": "12345"}]
        keys = ["a", "b", "A", "B", "Ab", "aB", "abc", "XYZ", "", "123", "_", "a1", "A1", "a-b", "A B", "é", "É", "中", 0, 8, -2, None, False]
        samples += [{k: None} for k in keys]
        samples += [{a: "ignored", b: 123} for a, b in product(keys, repeat=2)]
        for _ in range(150):
            samples.append({k: rng.choice([None, 3, "UPPER", "lower", [], {}]) for k in rng.sample(keys, rng.randrange(1, 9))})
        for d in samples:
            string_keys = all(isinstance(k, str) for k in d)
            expected = bool(d) and string_keys and (all(k.islower() for k in d) or all(k.isupper() for k in d))
            add(expected, d)

    elif task_id == "P107":
        even = odd = 0
        for n in range(1, 1001):
            if str(n) == str(n)[::-1]:
                if n % 2:
                    odd += 1
                else:
                    even += 1
            add((even, odd), n)

    elif task_id == "P111":
        samples = ["", " ", "   ", "a b c", "a b b a", "a b c a b", "b b b b a", " a  b a ", "z"]
        samples += [" ".join(xs) for n in range(7) for xs in product("abc", repeat=n)]
        samples += [" ".join("abcdefghijklmnopqrstuvwxyz"), " ".join("z" * 200 + "a" * 199)]
        samples += [" ".join(rng.choices("abcdefghijklmnopqrstuvwxyz", k=rng.randrange(200))) for _ in range(120)]
        for s in samples:
            counts = Counter(s.split())
            largest = max(counts.values(), default=0)
            add({k: v for k, v in counts.items() if v == largest}, s)

    elif task_id == "P116":
        samples = [[], [1, 5, 2, 3, 4], [1, 0, 2, 3, 4], [0, 0], [8, 4, 2, 1],
                   [15, 8, 7, 3, 2, 1, 0, 8], [2**100, 2**99, 2**100 - 1, 3, 0],
                   list(range(128)), list(range(127, -1, -1))]
        samples += [list(xs) for n in range(5) for xs in product([0, 1, 2, 3, 7], repeat=n)]
        samples += [[rng.getrandbits(rng.randrange(1, 101)) for _ in range(rng.randrange(100))] for _ in range(120)]
        for xs in samples:
            add(sorted(xs, key=lambda n: (n.bit_count(), n)), xs)

    elif task_id == "P121":
        samples = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321],
                   [-3, 5, -7, 9], [10**50 + 1, 3, -(10**50) + 1], [0], [1], [2]]
        samples += [list(xs) for n in range(1, 6) for xs in product([-3, -2, 0, 1, 2], repeat=n)]
        samples += [[rng.randrange(-10000, 10001) for _ in range(rng.randint(1, 100))] for _ in range(120)]
        for xs in samples:
            add(sum(v for i, v in enumerate(xs) if i % 2 == 0 and v % 2 != 0), xs)

    elif task_id == "P125":
        samples = ["Hello world!", "Hello,world!", "abcdef", "", "a", "b", "z", "A", "B",
                   "abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "bdfhjlnprtvxz" * 5,
                   "123!?", "hello, world", " a  b ", "a\tb", "a\nb", "a\rb", " \t\r\n",
                   ",", ",,", ",a", "a,", "a,,b", "a,b c,d", "a,\tb,", "a\n,b", "bbb"]
        samples += ["".join(xs) for n in range(5) for xs in product("abB, ", repeat=n)]
        alphabet = "abcxyzABCXYZ019!?"
        for _ in range(150):
            base = "".join(rng.choices(alphabet, k=rng.randrange(100)))
            samples.append(base)
            samples.append(base + ",,b,")
            samples.append(base + rng.choice([" ", "\t", "\n", "\r", "  "]) + "ab,cd")
        for s in samples:
            if any(ch.isspace() for ch in s):
                expected = s.split()
            elif "," in s:
                expected = s.split(",")
            else:
                expected = sum(ch in "bdfhjlnprtvxz" for ch in s)
            add(expected, s)

    elif task_id == "P131":
        vals = list(range(1, 1001)) + [2222222, 24680, 101, 105, 13579, 90000,
                                      99999, int("9" * 50), int("10" * 50), int("24680" * 20)]
        vals += [rng.randint(1, 10**rng.randrange(1, 101)) for _ in range(200)]
        for n in vals:
            odd_digits = [int(ch) for ch in str(n) if ch in "13579"]
            add(math.prod(odd_digits) if odd_digits else 0, n)

    elif task_id == "P132":
        samples = ["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[", "",
                   "[" * 100, "]" * 100, "[]" * 100, "[" * 100 + "]" * 100,
                   "]" * 60 + "[[][]]" + "[" * 60]
        samples += ["".join(xs) for n in range(11) for xs in product("[]", repeat=n)]
        samples += ["".join(rng.choices("[]", k=rng.randrange(1, 161))) for _ in range(250)]
        for s in samples:
            expected = _nested_subsequence(s)
            # The statement and supplied reference disagree on some unbalanced
            # strings. Do not decide a submission's fate on that ambiguity.
            if expected == _nested_substring(s):
                add(expected, s)

    elif task_id == "P160":
        samples = [(["+", "*", "-"], [2, 3, 4, 5]), (["**", "**"], [2, 3, 2]),
                   (["**", "**"], [2, 0, 0]), (["**"], [0, 0]),
                   (["//", "*"], [9, 2, 2]), (["*", "//"], [7, 3, 2]),
                   (["-", "//"], [1, 3, 2]), (["-", "-"], [5, 3, 1]),
                   (["//", "//"], [20, 3, 2]), (["*", "**"], [2, 3, 4]),
                   (["**", "*"], [2, 3, 4]), (["**", "+"], [2, 100, 1]),
                   (["+", "*"], [10**50, 10**40, 3]), (["-"], [0, 100]),
                   (["//", "**"], [81, 3, 2]), (["**", "//"], [3, 5, 4])]
        operators = ["+", "-", "*", "//", "**"]
        for op in operators:
            samples += [([op], [a, b]) for a, b in product(range(9), repeat=2)]
        for ops in product(operators, repeat=2):
            samples += [(list(ops), list(nums)) for nums in product(range(4), repeat=3)]
        for _ in range(350):
            count = rng.randrange(1, 9)
            samples.append((rng.choices(operators, k=count), [rng.randrange(7) for _ in range(count + 1)]))
        for ops, nums in samples:
            try:
                expected = _algebra(ops, nums)
            except (ZeroDivisionError, ValueError, OverflowError):
                continue
            add(expected, ops, nums)

    else:
        raise ValueError("unknown task")

    # Keep duplicates deliberately: repeated calls must still work. Shuffling
    # prevents an increasing input order from concealing state-related bugs.
    rng.shuffle(cases)
    return tuple(cases)


def _wire(value):
    """Typed JSON encoding (including dictionaries with non-string keys)."""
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
    if isinstance(value, list):
        return ["list", [_wire(v) for v in value]]
    if isinstance(value, tuple):
        return ["tuple", [_wire(v) for v in value]]
    if isinstance(value, dict):
        return ["dict", [[_wire(k), _wire(v)] for k, v in value.items()]]
    raise TypeError("unsupported test data")


def _matches(actual, expected):
    """Compare a worker's tagged value without deserializing executable data."""
    if not isinstance(actual, list) or not actual or not isinstance(actual[0], str):
        return False
    tag = actual[0]
    if expected is None:
        return actual == ["none"]
    if len(actual) != 2:
        return False
    value = actual[1]
    if isinstance(expected, bool):
        return tag == "bool" and type(value) is bool and value == expected
    if isinstance(expected, (int, float)):
        if tag == "int" and isinstance(value, str) and len(value) <= 10000:
            number = int(value)
        elif tag == "float" and type(value) in (int, float):
            number = value
            if not math.isfinite(number):
                return False
        else:
            return False
        return number == expected
    if isinstance(expected, str):
        return tag == "str" and isinstance(value, str) and value == expected
    if isinstance(expected, (list, tuple)):
        wanted = "list" if isinstance(expected, list) else "tuple"
        return tag == wanted and isinstance(value, list) and len(value) == len(expected) and all(
            _matches(a, e) for a, e in zip(value, expected)
        )
    if isinstance(expected, dict):
        if tag != "dict" or not isinstance(value, list) or len(value) != len(expected):
            return False
        seen = set()
        for item in value:
            if not isinstance(item, list) or len(item) != 2:
                return False
            key, val = item
            # The only dictionary-valued task returns string keys.
            if not isinstance(key, list) or len(key) != 2 or key[0] != "str" or not isinstance(key[1], str):
                return False
            k = key[1]
            if k in seen or k not in expected or not _matches(val, expected[k]):
                return False
            seen.add(k)
        return True
    return False


_WORKER = r'''
import json
import math
import numbers
import os
import resource
import sys

# Apply limits inside the child, avoiding preexec_fn in a threaded caller.
resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024**2, 8 * 1024**2))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

def unpack(obj):
    tag = obj[0]
    if tag == "none": return None
    val = obj[1]
    if tag == "int": return int(val)
    if tag in ("float", "str", "bool"): return val
    if tag == "list": return [unpack(v) for v in val]
    if tag == "tuple": return tuple(unpack(v) for v in val)
    if tag == "dict": return {unpack(k): unpack(v) for k, v in val}
    raise ValueError("invalid input protocol")

def pack(obj, depth=0):
    if depth > 20:
        raise ValueError("result nesting too deep")
    if obj is None: return ["none"]
    if isinstance(obj, bool): return ["bool", obj]
    # Accept numpy scalar results without importing numpy for every submission.
    if type(obj).__module__ == "numpy" and type(obj).__name__ in ("bool_", "bool"):
        return ["bool", bool(obj)]
    if isinstance(obj, numbers.Integral):
        if int(obj).bit_length() > 20000: raise ValueError("integer result too large")
        return ["int", str(int(obj))]
    if isinstance(obj, numbers.Real):
        value = float(obj)
        if not math.isfinite(value): raise ValueError("non-finite result")
        return ["float", value]
    if isinstance(obj, str):
        if len(obj) > 1000000: raise ValueError("string result too large")
        return ["str", obj]
    if isinstance(obj, (list, tuple)):
        if len(obj) > 100000: raise ValueError("sequence result too large")
        return ["list" if isinstance(obj, list) else "tuple", [pack(v, depth + 1) for v in obj]]
    if isinstance(obj, dict):
        if len(obj) > 100000: raise ValueError("dictionary result too large")
        return ["dict", [[pack(k, depth + 1), pack(v, depth + 1)] for k, v in obj.items()]]
    raise TypeError("unsupported result type")

def run():
    payload = json.load(sys.stdin)
    result_path = sys.argv[1]
    namespace = {"__name__": "__main__", "__file__": "submission.py"}
    exec(compile(payload["code"], "submission.py", "exec"), namespace)
    fn = namespace.get(payload["name"])
    if not callable(fn): raise TypeError("missing function")
    results = []
    budget = 0
    for encoded_args in payload["cases"]:
        # Decode on each call so mutations cannot affect another test case.
        args = unpack(encoded_args)
        result = pack(fn(*args))
        budget += len(json.dumps(result, ensure_ascii=True))
        if budget > 7 * 1024**2: raise ValueError("result budget exceeded")
        results.append(result)
    # The file is produced only when every call completed and was serializable.
    with open(result_path, "w", encoding="ascii") as out:
        json.dump(results, out, ensure_ascii=True, allow_nan=False)

try:
    run()
except BaseException:
    os._exit(1)
'''


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; submitted code is executed only in a subprocess."""
    process = None
    try:
        if not isinstance(task_id, str) or task_id not in _NAMES or not isinstance(code, str):
            return "FAIL"
        if len(code.encode("utf-8")) > _MAX_CODE:
            return "FAIL"
        cases = _cases(task_id)
        payload = json.dumps({
            "name": _NAMES[task_id], "code": code,
            "cases": [_wire(args) for args, _ in cases],
        }, ensure_ascii=True, allow_nan=False).encode("ascii")
        env = os.environ.copy()
        env.update({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                    "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"})
        with tempfile.TemporaryDirectory(prefix="function-grader-") as directory:
            result_path = os.path.join(directory, "results.json")
            try:
                process = subprocess.Popen(
                    [sys.executable, "-I", "-c", _WORKER, result_path],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    cwd=directory, env=env, start_new_session=True,
                )
                process.communicate(input=payload, timeout=_TIMEOUT)
            finally:
                if process is not None:
                    # Also remove same-session descendants after normal exit.
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except OSError:
                        pass
                    try:
                        process.wait(timeout=1)
                    except BaseException:
                        pass
                    if process.stdin is not None:
                        process.stdin.close()
            if process.returncode != 0:
                return "FAIL"
            # O_NONBLOCK/O_NOFOLLOW avoid hanging on a replacement FIFO/symlink.
            import stat
            descriptor = os.open(result_path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
            with os.fdopen(descriptor, "rb") as result_file:
                info = os.fstat(result_file.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_RESULT:
                    return "FAIL"
                raw = result_file.read(_MAX_RESULT + 1)
            if len(raw) > _MAX_RESULT:
                return "FAIL"
            actual = json.loads(raw)
            if not isinstance(actual, list) or len(actual) != len(cases):
                return "FAIL"
            return "PASS" if all(_matches(value, expected) for value, (_, expected) in zip(actual, cases)) else "FAIL"
    except BaseException:
        # Syntax errors, timeouts, malformed results and local I/O failures all
        # use the required total API rather than escaping into the caller.
        return "FAIL"
