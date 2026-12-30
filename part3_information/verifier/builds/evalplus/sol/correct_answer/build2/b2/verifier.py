"""Subprocess-based grader for the twenty function tasks in this batch."""

import json
import os
import random
import subprocess
import sys


FUNCTIONS = {
    "P015": "string_sequence", "P019": "sort_numbers", "P028": "concatenate",
    "P035": "max_element", "P043": "pairs_sum_to_zero", "P047": "median",
    "P053": "add", "P055": "fib", "P064": "vowels_count",
    "P075": "is_multiply_prime", "P077": "iscube", "P095": "check_dict_case",
    "P107": "even_odd_palindrome", "P111": "histogram",
    "P116": "sort_array", "P121": "solution", "P125": "split_words",
    "P131": "digits", "P132": "is_nested", "P160": "do_algebra",
}

NAMES = "zero one two three four five six seven eight nine".split()


def _nested(s):
    # A balanced contiguous subsequence containing a pair inside a pair.
    for start in range(len(s)):
        if s[start] != "[":
            continue
        depth = peak = 0
        for ch in s[start:]:
            depth += 1 if ch == "[" else -1
            peak = max(peak, depth)
            if depth == 0:
                if peak >= 2:
                    return True
                break
    return False


def _oracle(task, args):
    if task == "P015":
        return " ".join(map(str, range(args[0] + 1)))
    if task == "P019":
        return " ".join(sorted(args[0].split(), key=NAMES.index))
    if task == "P028":
        return "".join(args[0])
    if task == "P035":
        return max(args[0])
    if task == "P043":
        seen = set()
        for n in args[0]:
            if -n in seen:
                return True
            seen.add(n)
        return False
    if task == "P047":
        a = sorted(args[0]); n = len(a)
        return a[n // 2] if n % 2 else (a[n // 2 - 1] + a[n // 2]) / 2
    if task == "P053":
        return args[0] + args[1]
    if task == "P055":
        a, b = 0, 1
        for _ in range(args[0]):
            a, b = b, a + b
        return a
    if task == "P064":
        s = args[0].lower()
        return sum(ch in "aeiou" for ch in s) + int(s.endswith("y"))
    if task == "P075":
        n = args[0]; count = 0; d = 2
        while d * d <= n:
            while n % d == 0:
                n //= d; count += 1
            d += 1
        return count + (n > 1) == 3
    if task == "P077":
        n = abs(args[0]); lo, hi = 0, n + 1
        while lo < hi:
            mid = (lo + hi) // 2
            if mid ** 3 < n:
                lo = mid + 1
            else:
                hi = mid
        return lo ** 3 == n
    if task == "P095":
        d = args[0]
        return bool(d) and (all(isinstance(k, str) and k.islower() for k in d) or
                            all(isinstance(k, str) and k.isupper() for k in d))
    if task == "P107":
        evens = odds = 0
        for i in range(1, args[0] + 1):
            if str(i) == str(i)[::-1]:
                if i % 2:
                    odds += 1
                else:
                    evens += 1
        return (evens, odds)
    if task == "P111":
        counts = {}
        for ch in args[0].split():
            counts[ch] = counts.get(ch, 0) + 1
        return {k: v for k, v in counts.items() if v == max(counts.values())} if counts else {}
    if task == "P116":
        return sorted(args[0], key=lambda x: (abs(x).bit_count(), x))
    if task == "P121":
        return sum(x for x in args[0][::2] if x % 2)
    if task == "P125":
        s = args[0]
        if any(c in s for c in " \t\r\n"):
            return s.split()
        if "," in s:
            return s.split(",")
        return sum(c in "bdfhjlnprtvxz" for c in s)
    if task == "P131":
        odd = [int(c) for c in str(args[0]) if int(c) % 2]
        product = 1
        for d in odd:
            product *= d
        return product if odd else 0
    if task == "P132":
        return _nested(args[0])
    if task == "P160":
        ops, nums = args
        expression = str(nums[0]) + "".join(" " + op + " " + str(n) for op, n in zip(ops, nums[1:]))
        return eval(expression, {"__builtins__": {}}, {})
    raise ValueError(task)


def _cases(task):
    rng = random.Random(72131 + int(task[1:]))
    cases = []
    def add(*args):
        cases.append(list(args))

    if task == "P015":
        for n in [0, 1, 2, 5, 9, 10, 11, 27, 100, 150]: add(n)
    elif task == "P019":
        for s in ["", "zero", "three one five", "nine zero nine", "five five five", " ".join(reversed(NAMES))]: add(s)
        for _ in range(45): add(" ".join(rng.choices(NAMES, k=rng.randrange(0, 19))))
    elif task == "P028":
        for a in [[], [""], ["a", "b", "c"], ["ab", "", "c"], ["0", " 1", "2\n"], ["é", "😊"]]: add(a)
        for _ in range(35): add(["".join(rng.choices("ab 09", k=rng.randrange(5))) for _ in range(rng.randrange(20))])
    elif task == "P035":
        for a in [[1], [-1], [1,2,3], [-5,-2,-9], [0,0,0], [10,-100,9,11], [0.5,1.25,-2.5], [-0.5,-1.25]]: add(a)
        for _ in range(45): add([rng.randint(-10000, 10000) for _ in range(rng.randrange(1, 30))])
    elif task == "P043":
        for a in [[], [0], [0,0], [1,-1], [5,5], [1,2,3], [-2,3,2], [7,-1,1], [0,1]]: add(a)
        for _ in range(65): add([rng.randint(-15, 15) for _ in range(rng.randrange(21))])
    elif task == "P047":
        for a in [[1], [1,2], [3,1,2,4,5], [-10,4,6,1000,10,20], [-5,-2], [0,0,0,0], [0.5,1.5,2.5], [-1.25,0.25]]: add(a)
        for _ in range(55): add([rng.randint(-1000, 1000) for _ in range(rng.randrange(1, 20))])
    elif task == "P053":
        for x,y in [(0,0),(2,3),(5,7),(-3,2),(3,-9),(-100,-1),(10**30,-10**29)]: add(x,y)
        for _ in range(50): add(rng.randint(-10**8,10**8), rng.randint(-10**8,10**8))
    elif task == "P055":
        for n in list(range(31)) + [35,40,50,75,100]: add(n)
    elif task == "P064":
        for s in ["", "abcde", "ACEDY", "Y", "yY", "YET", "system", "analysis", "rhythm", "AEIOU", "bcd", "boy", "Yay"]: add(s)
        for _ in range(55): add("".join(rng.choices("aeiouybcdfghAEIOUY", k=rng.randrange(25))))
    elif task == "P075":
        for n in range(-10, 100): add(n)
    elif task == "P077":
        for n in list(range(-30, 31)) + [-(k**3) for k in range(2, 100)] + [k**3 for k in range(2, 100)]: add(n)
        for _ in range(70): add(rng.randint(-10**9, 10**9))
    elif task == "P095":
        for d in [{}, {"a":1}, {"A":1}, {"a":1,"b":2}, {"a":1,"B":2}, {"A":1,"B":2}, {8:1}, {"a":1, 8:2}, {"Name":1}, {"a1":1}, {"1":1}, {"a-b":1}, {"A_B":1}]: add(d)
        keys = ["a","b","A","B","lower","UPPER","Ab","x1","Z9", "2", ""]
        for _ in range(45): add({k: rng.randrange(10) for k in rng.sample(keys, rng.randrange(0,7))})
    elif task == "P107":
        for n in [1,2,3,9,10,11,12,22,99,100,101,111,121,200,500,999,1000]: add(n)
        for _ in range(45): add(rng.randrange(1,1001))
    elif task == "P111":
        for s in ["", "a", "a b c", "a b b a", "b b b b a", "  a   b\ta\n", "z z x x y"]: add(s)
        for _ in range(55):
            words = rng.choices("abcdef", k=rng.randrange(30))
            add(" ".join(words))
    elif task == "P116":
        for a in [[], [0], [1,5,2,3,4], [-2,-3,-4,-5,-6], [1,0,2,3,4], [7,3,5,6], [8,4,2,1], [-1,1,-2,2,0]]: add(a)
        for _ in range(55): add([rng.randint(-200, 200) for _ in range(rng.randrange(0,21))])
    elif task == "P121":
        for a in [[], [5,8,7,1], [3,3,3,3,3], [30,13,24,321], [-3,2,-5], [1], [2,1]]: add(a)
        for _ in range(55): add([rng.randint(-50,50) for _ in range(rng.randrange(25))])
    elif task == "P125":
        for s in ["Hello world!", "Hello,world!", "abcdef", "", "bdf", "ace", "a,b,", ",", " a  b ", "a\tb", "a\nb", "HELLO", "bBdz"]: add(s)
        alphabet = "abcdefxyzABCDEFGHIJKLMNOPQRSTUVWXYZ!"
        for _ in range(60):
            s = "".join(rng.choices(alphabet, k=rng.randrange(18)))
            if rng.randrange(3) == 0: s += rng.choice([" ", "\t", "\n", ","]) + "x"
            add(s)
    elif task == "P131":
        for n in [1,2,4,7,10,235,2468,999,1000,10305,222222,13579,987654321]: add(n)
        for _ in range(65): add(rng.randint(1,10**12))
    elif task == "P132":
        for s in ["", "[]", "[[]]", "[][]", "[[][]]", "[[]][[", "[]]]]]]][[[[[]", "[[[]]]", "[[", "]]", "[[[]", "[[[]]", "][[]]"] : add(s)
        for length in range(1,9):
            for bits in range(1 << length): add("".join("[" if bits & (1 << i) else "]" for i in range(length)))
        for _ in range(80): add("".join(rng.choices("[]", k=rng.randrange(9,26))))
    elif task == "P160":
        for ops, nums in [(["+","*","-"],[2,3,4,5]), (["**","**"],[2,3,2]), (["-","**"],[1,2,2]), (["*","//"],[8,3,2]), (["//","*"],[7,2,3]), (["+"],[0,0]), (["**"],[0,0]), (["-","//"],[2,7,2])]: add(ops,nums)
        opset = ["+","-","*","//","**"]
        for _ in range(130):
            for attempt in range(30):
                n = rng.randrange(2,6)
                nums = [rng.randrange(0,7) for _ in range(n)]
                ops = rng.choices(opset, k=n-1)
                if ops.count("**") > 1: continue
                try:
                    result = _oracle(task, [ops,nums])
                    if isinstance(result,int) and result.bit_length() < 200: break
                except (ZeroDivisionError, OverflowError, ValueError):
                    continue
            else:
                continue
            add(ops,nums)
    return cases


_WORKER = r'''
import json, os, sys, resource
resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 * 1024 * 1024, 2 * 1024 * 1024 * 1024))
payload = json.load(sys.stdin)
out = os.fdopen(os.dup(1), 'w')
null = os.open(os.devnull, os.O_WRONLY)
os.dup2(null, 1); os.dup2(null, 2)
os.close(null)
def encode(x):
    t = type(x)
    if t.__module__.startswith('numpy') and hasattr(x, 'item'):
        return encode(x.item())
    if t in (type(None), bool, int, float, str):
        return [t.__name__, x]
    if t in (tuple, list):
        return [t.__name__, [encode(v) for v in x]]
    if t is dict:
        return ['dict', [[encode(k), encode(v)] for k, v in x.items()]]
    raise TypeError('unsupported output type')
try:
    ns = {'__name__': '__submission__'}
    exec(compile(payload['code'], '<submission>', 'exec'), ns)
    fn = ns[payload['function']]
    if not callable(fn): raise TypeError('function missing')
    results = [encode(fn(*args)) for args in payload['cases']]
    out.write(json.dumps(results, allow_nan=False))
except BaseException:
    out.write('FAIL')
out.flush()
'''


def _matches(task, actual, expected):
    if not isinstance(actual, list) or len(actual) != 2:
        return False
    kind, value = actual
    if isinstance(expected, bool):
        return kind == "bool" and value is expected
    if isinstance(expected, (int, float)):
        return kind in ("int", "float") and isinstance(value, (int, float)) and not isinstance(value, bool) and value == expected
    if isinstance(expected, str):
        return kind == "str" and value == expected
    if isinstance(expected, tuple):
        return kind == "tuple" and len(value) == len(expected) and all(_matches(task, a, e) for a, e in zip(value, expected))
    if isinstance(expected, list):
        return kind == "list" and len(value) == len(expected) and all(_matches(task, a, e) for a, e in zip(value, expected))
    if isinstance(expected, dict):
        if kind != "dict" or not isinstance(value, list) or len(value) != len(expected): return False
        seen = set()
        for entry in value:
            if not isinstance(entry, list) or len(entry) != 2: return False
            key, item = entry
            if not isinstance(key, list) or len(key) != 2 or key[0] != "str": return False
            if key[1] not in expected or key[1] in seen: return False
            if not _matches(task, item, expected[key[1]]): return False
            seen.add(key[1])
        return len(seen) == len(expected)
    return False


def verify(task_id: str, code: str) -> str:
    """Return PASS if code survives the hidden cases, otherwise FAIL."""
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str) or len(code) > 200_000:
            return "FAIL"
        cases = _cases(task_id)
        expected = [_oracle(task_id, args) for args in cases]
        payload = {"code": code, "function": FUNCTIONS[task_id], "cases": cases}
        env = os.environ.copy()
        env["PYTHONHASHSEED"] = "0"
        result = subprocess.run(
            [sys.executable, "-I", "-c", _WORKER],
            input=json.dumps(payload), text=True, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, timeout=8, env=env,
            cwd=os.path.dirname(os.path.abspath(__file__)),
        )
        if result.returncode != 0 or len(result.stdout) > 2_000_000:
            return "FAIL"
        actual = json.loads(result.stdout)
        if not isinstance(actual, list) or len(actual) != len(expected):
            return "FAIL"
        return "PASS" if all(_matches(task_id, a, e) for a, e in zip(actual, expected)) else "FAIL"
    except BaseException:
        return "FAIL"
