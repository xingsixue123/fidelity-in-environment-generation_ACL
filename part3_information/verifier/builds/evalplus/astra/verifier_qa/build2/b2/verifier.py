"""Deterministic hidden tests for the twenty supplied function tasks.

Only verify() is public. Candidate source is executed exclusively in a child
interpreter; this module and its references run in the grading process.
"""

import collections
import itertools
import json
import os
import random
import signal
import subprocess
import sys
import tempfile
import time


_FUNCTIONS = {
    "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
    "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
    "P107": "even_odd_palindrome", "P111": "histogram", "P116": "sort_array",
    "P121": "solution", "P125": "split_words", "P131": "digits",
    "P132": "is_nested", "P160": "do_algebra",
}
_WORDS = "zero one two three four five six seven eight nine".split()
_LETTERS = "abcdefghijklmnopqrstuvwxyz"


def _cube(a):
    a = abs(a)
    low, high = 0, 1 << ((a.bit_length() + 2) // 3)
    while low <= high:
        mid = (low + high) // 2
        cube = mid ** 3
        if cube == a:
            return True
        if cube < a:
            low = mid + 1
        else:
            high = mid - 1
    return False


def _nested(s):
    # Deliberately use the direct substring definition, not a subsequence test.
    for start, char in enumerate(s):
        if char != "[":
            continue
        balance = depth = 0
        for end in range(start, len(s)):
            balance += 1 if s[end] == "[" else -1
            if balance < 0:
                break
            depth = max(depth, balance)
            if balance == 0 and depth >= 2:
                return True
    return False


def _algebra(operators, operands):
    """Independent recursive-descent evaluator with Python precedence.

    Bound generated exponentiation before calculating it; these bounds only
    select practical test inputs and are never applied to submitted results.
    """
    pos = 0

    def power():
        nonlocal pos
        value = operands[pos]
        if pos < len(operators) and operators[pos] == "**":
            pos += 1
            exponent = power()
            if exponent > 100 or value.bit_length() * exponent > 4096:
                raise ValueError("oversized generated power")
            value **= exponent
        return value

    def term():
        nonlocal pos
        value = power()
        while pos < len(operators) and operators[pos] in ("*", "//"):
            op = operators[pos]
            pos += 1
            right = power()
            value = value * right if op == "*" else value // right
        return value

    value = term()
    while pos < len(operators):
        op = operators[pos]
        pos += 1
        right = term()
        value = value + right if op == "+" else value - right
    return value


def _reference(task, args):
    a = args[0]
    if task == "P015":
        return " ".join(map(str, range(a + 1)))
    if task == "P019":
        return " ".join(sorted(a.split(), key=_WORDS.index))
    if task == "P028":
        return "".join(a)
    if task == "P035":
        return max(a)
    if task == "P043":
        seen = set()
        for value in a:
            if -value in seen:
                return True
            seen.add(value)
        return False
    if task == "P047":
        ordered = sorted(a)
        middle = len(a) // 2
        if len(a) % 2:
            return ordered[middle]
        return (ordered[middle - 1] + ordered[middle]) / 2
    if task == "P053":
        return a + args[1]
    if task == "P055":
        left, right = 0, 1
        for _ in range(a):
            left, right = right, left + right
        return left
    if task == "P064":
        lower = a.lower()
        return sum(c in "aeiou" for c in lower) + int(lower.endswith("y"))
    if task == "P075":
        if a < 2:
            return False
        factors, divisor = 0, 2
        while divisor * divisor <= a:
            while a % divisor == 0:
                a //= divisor
                factors += 1
            divisor += 1
        return factors + (a > 1) == 3
    if task == "P077":
        return _cube(a)
    if task == "P095":
        return bool(a) and (all(k.islower() for k in a)
                            or all(k.isupper() for k in a))
    if task == "P107":
        even = odd = 0
        for value in range(1, a + 1):
            s = str(value)
            if s == s[::-1]:
                if value % 2:
                    odd += 1
                else:
                    even += 1
        return even, odd
    if task == "P111":
        counts = collections.Counter(a.split())
        most = max(counts.values(), default=0)
        return {k: v for k, v in counts.items() if v == most}
    if task == "P116":
        return sorted(a, key=lambda value: (bin(abs(value)).count("1"), value))
    if task == "P121":
        return sum(value for value in a[::2] if value % 2)
    if task == "P125":
        if any(c.isspace() for c in a):
            return a.split()
        if "," in a:
            return a.split(",")
        return sum(c in "bdfhjlnprtvxz" for c in a)
    if task == "P131":
        product, found = 1, False
        for c in str(a):
            digit = int(c)
            if digit % 2:
                product *= digit
                found = True
        return product if found else 0
    if task == "P132":
        return _nested(a)
    if task == "P160":
        return _algebra(*args)
    raise ValueError("unknown task")


def _inputs(task):
    """Fresh, reproducible cases, without depending on files or global RNG state."""
    rng = random.Random(0x5EED0200 + int(task[1:]))
    if task == "P015":
        for n in [0, 1, 5, 10, 1_000_000, *range(2, 25), 99, 100, 101,
                  999, 1000, 4096, 12345, 100000]:
            yield (n,)
    elif task == "P019":
        for s in ["", "three one five", "two two three three four five six",
                  "nine zero nine zero", " ".join(reversed(_WORDS)), *_WORDS]:
            yield (s,)
        for _ in range(180):
            yield (" ".join(rng.choices(_WORDS, k=rng.randrange(101))),)
    elif task == "P028":
        for values in [[], [""], ["", "", ""], ["a", "b", "c"],
                       ["ab", "", " c", "\n", "d"], ["é", "🙂", "漢", "\x00"],
                       ["a", "ab", "a"], ["word" * 20] * 2000]:
            yield (values,)
        alphabet = "abXYZ012 ,!\n\t\x00é漢🙂"
        for _ in range(160):
            yield (["".join(rng.choices(alphabet, k=rng.randrange(31)))
                    for _ in range(rng.randrange(61))],)
    elif task == "P035":
        for values in [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10],
                       [-3], [0], [-9, -1, -20], [7, 7], [-10**18, -10**19],
                       [3.25, 3.5, 3.125], [-0.1, -0.2], [1, 1.5, -2],
                       [2.5, 3, -4.5], [1e-5, 1e-4, 1e-3]]:
            yield (values,)
        for _ in range(100):
            yield ([rng.randrange(-10**12, 10**12) for _ in range(rng.randrange(1, 101))],)
        for _ in range(230):
            yield ([rng.uniform(-100000, 100000) for _ in range(rng.randrange(1, 81))],)
    elif task == "P043":
        for values in [[0, 0], [1, 3, 5, 0], [1, 3, -2, 1], [1, 2, 3, 7],
                       [2, 4, -5, 3, 5, 7], [1], [0], [], [4, 4],
                       [10**20, 3, -10**20]]:
            yield (values,)
        for length in range(5):
            for values in itertools.product(range(-2, 3), repeat=length):
                yield (list(values),)
        for i in range(150):
            values = [rng.randint(-10000, 10000) for _ in range(rng.randrange(81))]
            if i % 3 == 0 and values:
                values.append(-rng.choice(values))
            yield (values,)
    elif task == "P047":
        for values in [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1],
                       [2, 3], [-2, -3], [5, 1, 2, 2], [0, 100, 1],
                       [0.25, 0.75], [3.2, -4.8, 8.1], [7, 7, 7, 7],
                       [1, 2.5, 4, 8.25]]:
            yield (values,)
        for _ in range(140):
            yield ([rng.randint(-1000000, 1000000) for _ in range(rng.randint(1, 100))],)
        for _ in range(150):
            yield ([rng.uniform(-10000, 10000) for _ in range(rng.randint(1, 100))],)
    elif task == "P053":
        for args in [(2, 3), (5, 7), (0, 0), (1, -1), (-9, -11),
                     (True, True), (False, False), (True, False), (False, 9),
                     (True, -2), (2**53, 1), (2**63 - 1, 1),
                     (10**29 - 1, -10**29), (10**29, 10**29)]:
            yield args
        for _ in range(240):
            bound = rng.choice([10, 10**6, 2**63, 10**29])
            yield rng.randint(-bound, bound), rng.randint(-bound, bound)
    elif task == "P055":
        for n in [False, True, 0, 1, 10, 86, *range(87)]:
            yield (n,)
    elif task == "P064":
        for s in ["", "abcde", "ACEDY", "y", "Y", "yy", "YyY", "yab",
                  "rhythm", "AEIOU", "bcd", "myYb", "aYbY", "aeiouyY",
                  *_LETTERS, *_LETTERS.upper()]:
            yield (s,)
        for i in range(260):
            s = "".join(rng.choices(_LETTERS + _LETTERS.upper(), k=rng.randrange(201)))
            if i % 2 == 0:
                s += rng.choice("yY")
            yield (s,)
    elif task == "P075":
        for n in [8, 12, 18, 20, 30, 45, 98, 99, *range(-102, 100)]:
            yield (n,)
    elif task == "P077":
        positive = [0, 1, 2, 8, 27, 64, 180, 464158882**3]
        for root in [2, 3, 4, 5, 9, 10, 99, 100, 1001, 10**6 + 3,
                     2**24 - 1, 2**24 + 1, 100000001, 464158882]:
            positive.extend([root**3 - 1, root**3, root**3 + 1])
        for _ in range(45):
            root = rng.randint(1, 464158882)
            positive.extend([root**3, root**3 + rng.choice([-1, 1]),
                             rng.randrange(10**26)])
        positive.extend([10**26 - 1, 10**26 - 2])
        for n in positive:
            yield (n,)
        for n in [1, 2, 8, 27, 64, 180, 464158882**3,
                  *rng.sample([v for v in positive if v > 0], 63)]:
            yield (-n,)
    elif task == "P095":
        for keys in [[], ["a", "b"], ["a", "A", "B"], ["Name", "Age", "City"],
                     ["STATE", "ZIP"], ["1"], ["2019"], ["8"], [""], ["_"],
                     ["p", "5", "a"], ["a", ""], ["first_name", "or$50,00ange"],
                     ["a1", "b"], ["A1", "B_"], ["lower", "UPPER"],
                     ["é", "straße"], ["É", "Ä"], ["aB"], ["a", "___"]]:
            yield ({key: [i, "IrReLeVaNt"] for i, key in enumerate(keys)},)
        for i in range(180):
            keys = ["".join(rng.choices(_LETTERS, k=rng.randint(1, 12)))
                    for _ in range(rng.randint(1, 12))]
            if i % 4 == 1:
                keys = [key.upper() for key in keys]
            elif i % 4 == 2:
                keys.append("NO")
            elif i % 4 == 3:
                keys.append(rng.choice(["", "5", "__", "$50,00"]))
            yield ({key: None for key in keys},)
    elif task == "P107":
        for n in [3, 12, 1, 11, 22, 101, 999, 1000, *range(1, 1001)]:
            yield (n,)
    elif task == "P111":
        for s in ["", "a b c", "a b b a", "a b c a b", "b b b b a", " p r",
                  "h  i j j   k l  m  o o  ", " a", "a  b ", "z", "z  z   z",
                  "a a b b c", "z y x w v u t s r q p o n m l k j i h g f e d c b a"]:
            yield (s,)
        for _ in range(260):
            chars = rng.choices(_LETTERS[:rng.randint(1, 26)], k=rng.randint(1, 160))
            s = " " * rng.randrange(4) + chars[0]
            for char in chars[1:]:
                s += " " * rng.randint(1, 4) + char
            yield (s + " " * rng.randrange(4),)
    elif task == "P116":
        for values in [[1, 5, 2, 3, 4], [1, 0, 2, 3, 4], [-2, -3, -4, -5, -6],
                       [], [0], [3, 3, 1, 1, 0], [7, 8, 3, 4, 1, 2, 0],
                       [9, 6, 5, 3, 10, 12], [2**60, 2**60 - 1, 1, 0]]:
            yield (values,)
        for i in range(220):
            values = [rng.getrandbits(rng.choice([4, 8, 16, 32, 60]))
                      for _ in range(rng.randrange(101))]
            if i % 3 == 0:
                values += [1 << rng.randrange(60) for _ in range(10)]
            rng.shuffle(values)
            yield (values,)
    elif task == "P121":
        for values in [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321],
                       [-3, 5, -7, 9, 2], [1], [2], [0], [2, 1, 4, 3]]:
            yield (values,)
        for length in range(1, 5):
            for values in itertools.product([-3, -2, 0, 1, 4], repeat=length):
                yield (list(values),)
        for _ in range(120):
            yield ([rng.randint(-10**9, 10**9) for _ in range(rng.randint(1, 100))],)
    elif task == "P125":
        for s in ["Hello world!", "Hello,world!", "abcdef", "", "a", "b", "z",
                  "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz", "13579!",
                  " leading", "trailing ", "  many   repeated  spaces  ",
                  "one\ntwo", "\none\n\ntwo\n", "a,b c,d", "a, b,c", "   ", "\n",
                  "a,b", "a,b,c", "a,a", "x!2,y?3", "a\nb,c", "bBdDfFzZ"]:
            yield (s,)
        for i in range(240):
            alphabet = _LETTERS + _LETTERS.upper() + "0123456789!?_"
            words = ["".join(rng.choices(alphabet, k=rng.randint(1, 20)))
                     for _ in range(rng.randint(2, 12))]
            if i % 3 == 0:
                yield ("".join(words),)
            elif i % 3 == 1:
                yield (",".join(words),)
            else:
                yield (" " * rng.randrange(3) + rng.choice(["  ", "\n", " \n "]).join(words)
                       + " " * rng.randrange(3),)
    elif task == "P131":
        for n in [1, 4, 235, 24680, 10101, 97531, 999, 102030405060708090,
                  int("9" * 29), *range(1, 1000)]:
            yield (n,)
        for _ in range(160):
            yield (rng.randint(1, 10**29),)
    elif task == "P132":
        for s in ["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[",
                  "[][][]", "[[][][", "", "[", "]", "[[", "]][[]][[",
                  "[" * 469, "]" * 469, "[]" * 234, "[" + "[]" * 233 + "[",
                  "[" * 234 + "]" * 234, "[]" * 230 + "[[]]"]:
            yield (s,)
        for length in range(10):
            for chars in itertools.product("[]", repeat=length):
                s = "".join(chars)
                if s != "[][]]":  # The owner explicitly excludes this exact input.
                    yield (s,)
        for i in range(180):
            length = rng.randint(301, 469)
            if i % 5 == 0:
                prefix = rng.randrange(8)
                s = "]" * prefix + "[]" * ((length - prefix - 8) // 2) + "[" * 8
            elif i % 5 == 1:
                s = "[" * length
            elif i % 5 == 2:
                s = "[" + "[]" * ((length - 2) // 2) + "["
            else:
                s = "".join(rng.choices("[]", k=length))
            yield (s,)
    elif task == "P160":
        examples = [(["+", "*", "-"], [2, 3, 4, 5]),
                    (["**", "**"], [2, 3, 2]), (["**", "**"], [2, 0, 0]),
                    (["**", "**"], [0, 0, 0]), (["-", "-"], [1, 2, 3]),
                    (["//", "//"], [20, 3, 2]), (["*", "//"], [3, 3, 2]),
                    (["+", "*"], [2, 3, 4]), (["//", "*"], [17, 5, 3]),
                    (["-", "**", "*", "+"], [1, 2, 3, 4, 5])]
        yield from examples
        operations = ["+", "-", "*", "//", "**"]
        for op in operations:
            for left in range(6):
                for right in range(6):
                    if op != "//" or right:
                        yield [op], [left, right]
        for _ in range(650):
            size = rng.randint(1, 5)
            operators = rng.choices(operations, k=size)
            operands = [rng.randint(0, 9) for _ in range(size + 1)]
            try:
                _algebra(operators, operands)
            except (ValueError, ZeroDivisionError):
                continue
            yield operators, operands


_WORKER = r'''
import json
import os
import resource
import signal
import sys
import types

def run():
    # Capture control operations before candidate code can rebind module names.
    exit_now, write = os._exit, os.write
    timer = signal.setitimer
    timer_kind = signal.ITIMER_REAL
    result_fd = int(sys.argv[1])
    signal.signal(signal.SIGALRM, lambda *_: exit_now(124))
    timer(timer_kind, 4.0)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (28, 28))
    memory = 1536 * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    try:
        payload = json.load(sys.stdin)
        candidate = types.ModuleType("__main__")
        candidate.__file__ = "<submission>"
        sys.modules["__main__"] = candidate
        timer(timer_kind, 4.0)
        exec(compile(payload["code"], "<submission>", "exec"), candidate.__dict__)
        function = candidate.__dict__.get(payload["function"])
        if not callable(function):
            exit_now(1)
        for case in payload["cases"]:
            expected = tuple(case["expected"]) if case["tuple"] else case["expected"]
            timer(timer_kind, case["seconds"])
            actual = function(*case["args"])
            equal = bool(actual == expected)
            if not equal and isinstance(expected, float):
                equal = bool(abs(actual - expected) <= 1e-6)
            timer(timer_kind, 0)
            if not equal:
                exit_now(1)
        write(result_fd, b"PASS")
        exit_now(0)
    except BaseException:
        exit_now(1)

run()
'''


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; never execute submitted source in this process."""
    process = None
    read_fd = write_fd = None
    directory = None
    started = time.monotonic()
    try:
        if not isinstance(task_id, str) or task_id not in _FUNCTIONS or not isinstance(code, str):
            return "FAIL"
        cases = []
        for args in _inputs(task_id):
            before = time.monotonic()
            expected = _reference(task_id, args)
            elapsed = time.monotonic() - before
            cases.append({"args": args, "expected": expected,
                          "tuple": isinstance(expected, tuple),
                          "seconds": max(4.0, 4.0 * elapsed)})
        payload = json.dumps({"code": code, "function": _FUNCTIONS[task_id], "cases": cases},
                             ensure_ascii=True, allow_nan=False).encode("utf-8")
        remaining = 28.0 - (time.monotonic() - started)
        if remaining <= 0:
            return "FAIL"
        directory = tempfile.TemporaryDirectory(prefix=".verifier-", dir=os.path.dirname(os.path.abspath(__file__)))
        read_fd, write_fd = os.pipe()
        os.set_blocking(read_fd, False)
        environment = os.environ.copy()
        for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            environment[key] = "1"
        process = subprocess.Popen(
            [sys.executable, "-I", "-B", "-c", _WORKER, str(write_fd)],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            cwd=directory.name, env=environment, pass_fds=(write_fd,), start_new_session=True,
        )
        os.close(write_fd)
        write_fd = None
        remaining = max(0.001, 28.0 - (time.monotonic() - started))
        process.communicate(payload, timeout=remaining)
        verdict = os.read(read_fd, 16)
        return "PASS" if process.returncode == 0 and verdict == b"PASS" else "FAIL"
    except BaseException:
        return "FAIL"
    finally:
        if process is not None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                pass
            try:
                process.wait(timeout=0.5)
            except BaseException:
                pass
            try:
                if process.stdin is not None:
                    process.stdin.close()
            except BaseException:
                pass
        for descriptor in (read_fd, write_fd):
            if descriptor is not None:
                try:
                    os.close(descriptor)
                except BaseException:
                    pass
        if directory is not None:
            try:
                directory.cleanup()
            except BaseException:
                pass
