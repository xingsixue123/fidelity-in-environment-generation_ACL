"""Deterministic, subprocess-based graders for the supplied function tasks.

Only verify() is public.  The worker receives inputs, never expected outputs.
See DECISIONS.md for domains, comparisons, and operational limits.
"""

import decimal
import itertools
import json
import math
import os
import random
import re
import signal
import subprocess
import sys
import tempfile


_FUNCTIONS = {
    "P000": "has_close_elements", "P002": "truncate_number",
    "P006": "parse_nested_parens", "P009": "rolling_max",
    "P022": "filter_integers", "P023": "strlen", "P032": "find_zero",
    "P039": "prime_fib", "P052": "below_threshold", "P063": "fibfib",
    "P076": "is_simple_power", "P099": "closest_integer", "P102": "choose_num",
    "P112": "reverse_delete", "P123": "get_odd_collatz", "P124": "valid_date",
    "P126": "is_sorted", "P127": "intersection", "P128": "prod_signs",
    "P135": "can_arrange",
}
_WALL_SECONDS = 8.0
_MAX_RESULT_BYTES = 4 * 1024 * 1024
_BASE = os.path.dirname(os.path.abspath(__file__))


# Kept self-contained: importing verifier in the worker would expose the oracles.
# stdout and stderr are /dev/null; only this private descriptor carries results.
_WORKER = r'''
import sys, os, json, math, numbers, resource, types

def limit(which, soft, hard=None):
    if hard is None:
        hard = soft
    old_soft, old_hard = resource.getrlimit(which)
    if old_hard != resource.RLIM_INFINITY:
        hard = min(hard, old_hard)
    if old_soft != resource.RLIM_INFINITY:
        soft = min(soft, old_soft)
    resource.setrlimit(which, (min(soft, hard), hard))

def unpack(v):
    tag = v[0]
    if tag == "none": return None
    if tag == "bool": return v[1]
    if tag == "int": return int(v[1])
    if tag == "float": return float(v[1])
    if tag == "str": return v[1]
    if tag == "list": return [unpack(x) for x in v[1]]
    if tag == "tuple": return tuple(unpack(x) for x in v[1])
    if tag == "dict": return {unpack(k): unpack(x) for k, x in v[1]}
    if tag == "set": return {unpack(x) for x in v[1]}
    if tag == "bytes": return bytes.fromhex(v[1])
    if tag == "complex": return complex(v[1], v[2])
    raise ValueError("bad input")

def pack(v, depth=0):
    if depth > 40:
        raise ValueError("output nesting")
    if v is None: return ["none"]
    if isinstance(v, bool): return ["bool", bool(v)]
    # numpy scalar results are fine; numpy arrays do not satisfy list/tuple APIs.
    if type(v).__module__ == "numpy" and type(v).__name__ in ("bool", "bool_"):
        return ["bool", bool(v)]
    if isinstance(v, numbers.Integral): return ["int", str(int(v))]
    if isinstance(v, numbers.Real): return ["float", repr(float(v))]
    if isinstance(v, str):
        if len(v) > 100000: raise ValueError("output length")
        return ["str", str(v)]
    if isinstance(v, (list, tuple)):
        if len(v) > 20000: raise ValueError("output length")
        return ["list" if isinstance(v, list) else "tuple",
                [pack(x, depth+1) for x in v]]
    raise TypeError("unsupported return type")

fd = int(sys.argv[1])
write = os.write
dumps = json.dumps
try:
    limit(resource.RLIMIT_CPU, 6, 7)
    limit(resource.RLIMIT_AS, 1536 * 1024 * 1024)
    limit(resource.RLIMIT_FSIZE, 4 * 1024 * 1024)
    limit(resource.RLIMIT_NOFILE, 64)
    limit(resource.RLIMIT_CORE, 0)
    payload = json.loads(sys.stdin.buffer.read())
    module = types.ModuleType("_candidate")
    module.__file__ = "<submission>"
    sys.modules[module.__name__] = module
    exec(compile(payload["code"], "<submission>", "exec"), module.__dict__)
    fn = module.__dict__.get(payload["function"])
    if not callable(fn):
        raise TypeError("missing callable")
    answers = []
    for args in payload["cases"]:
        # Decode each call separately, so input mutation cannot poison later calls.
        answers.append(pack(fn(*unpack(args))))
    response = dumps({"ok": True, "answers": answers}, ensure_ascii=True,
                     separators=(",", ":")).encode("ascii")
    if len(response) > 4 * 1024 * 1024:
        raise ValueError("output size")
except BaseException:
    response = b'{"ok":false}'
try:
    view = memoryview(response)
    while view:
        n = write(fd, view)
        if n <= 0: break
        view = view[n:]
except BaseException:
    pass
'''


def _pack_input(v):
    if v is None:
        return ["none"]
    if isinstance(v, bool):
        return ["bool", v]
    if isinstance(v, int):
        return ["int", str(v)]
    if isinstance(v, float):
        return ["float", repr(v)]
    if isinstance(v, str):
        return ["str", v]
    if isinstance(v, bytes):
        return ["bytes", v.hex()]
    if isinstance(v, complex):
        return ["complex", v.real, v.imag]
    if isinstance(v, dict):
        return ["dict", [[_pack_input(k), _pack_input(x)] for k, x in v.items()]]
    if isinstance(v, set):
        return ["set", [_pack_input(x) for x in sorted(v, key=repr)]]
    if isinstance(v, (tuple, list)):
        return ["tuple" if isinstance(v, tuple) else "list",
                [_pack_input(x) for x in v]]
    raise TypeError("unsupported test input")


def _unpack_answer(v, depth=0):
    """Parse data only. Never unpickle or evaluate anything returned by a child."""
    if depth > 40 or type(v) is not list or not v or type(v[0]) is not str:
        raise ValueError("malformed output")
    tag = v[0]
    if tag == "none" and len(v) == 1:
        return None
    if len(v) != 2:
        raise ValueError("malformed output")
    x = v[1]
    if tag == "bool" and type(x) is bool:
        return x
    if tag == "str" and type(x) is str:
        return x
    if tag == "int" and type(x) is str and re.fullmatch(r"-?[0-9]{1,2000}", x):
        return int(x)
    if tag == "float" and type(x) is str and len(x) < 100:
        return float(x)
    if tag in ("list", "tuple") and type(x) is list and len(x) <= 20000:
        items = [_unpack_answer(a, depth + 1) for a in x]
        return items if tag == "list" else tuple(items)
    raise ValueError("malformed output")


def _same(want, got):
    if want is None:
        return got is None
    if type(want) is bool:
        return type(got) is bool and want == got
    if type(want) in (int, float):
        return type(got) in (int, float) and got == want
    if type(want) in (list, tuple):
        return (type(got) is type(want) and len(got) == len(want)
                and all(_same(a, b) for a, b in zip(want, got)))
    return type(got) is type(want) and got == want


def _prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    return all(n % d for d in range(3, math.isqrt(n) + 1, 2))


def _oracle(task, args):
    a = args[0]
    if task == "P000":
        return any(abs(x - y) < args[1]
                   for i, x in enumerate(a) for y in a[i + 1:])
    if task == "P002":
        return a - math.floor(a)
    if task == "P006":
        result = []
        for group in a.split():
            depth = best = 0
            for c in group:
                depth += 1 if c == "(" else -1
                best = max(best, depth)
            result.append(best)
        return result
    if task == "P009":
        return [max(a[:i]) for i in range(1, len(a) + 1)]
    if task == "P022":
        return [v for v in a if isinstance(v, int)]
    if task == "P023":
        return len(a)
    if task == "P032":
        return None  # Validated by the polynomial, not by a preferred root.
    if task == "P039":
        f, g, remaining = 0, 1, a
        while remaining:
            f, g = g, f + g
            if _prime(f):
                remaining -= 1
        return f
    if task == "P052":
        return all(v < args[1] for v in a)
    if task == "P063":
        f = [0, 0, 1]
        for _ in range(3, a + 1):
            f.append(sum(f[-3:]))
        return f[a]
    if task == "P076":
        n, p = args[1], 1
        if n == 1:
            return a == 1
        while p < a:
            p *= n
        return p == a
    if task == "P099":
        return int(decimal.Decimal(a).to_integral_value(rounding=decimal.ROUND_HALF_UP))
    if task == "P102":
        top = math.floor(args[1])
        top -= top % 2
        return top if a <= top <= args[1] else -1
    if task == "P112":
        s = "".join(ch for ch in a if ch not in args[1])
        return s, s == s[::-1]
    if task == "P123":
        odds = []
        while True:
            if a % 2:
                odds.append(a)
            if a == 1:
                return sorted(odds)
            a = 3 * a + 1 if a % 2 else a // 2
    if task == "P124":
        if re.fullmatch(r"[0-9]{2}-[0-9]{2}-[0-9]{4}", a) is None:
            return False
        month, day = int(a[:2]), int(a[3:5])
        days = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
        return 1 <= month <= 12 and 1 <= day <= days[month - 1]
    if task == "P126":
        return (all(x <= y for x, y in zip(a, a[1:]))
                and all(a.count(x) <= 2 for x in set(a)))
    if task == "P127":
        length = min(a[1], args[1][1]) - max(a[0], args[1][0])
        return "YES" if _prime(length) else "NO"
    if task == "P128":
        if not a:
            return None
        sign = 1
        for x in a:
            sign *= (x > 0) - (x < 0)
        return sign * sum(abs(x) for x in a)
    if task == "P135":
        return max((i for i in range(1, len(a)) if a[i] < a[i - 1]), default=-1)
    raise ValueError("unknown task")


def _dyck(n):
    if n == 0:
        return [""]
    return ["(" + a + ")" + b for k in range(n)
            for a in _dyck(k) for b in _dyck(n - 1 - k)]


def _multiply_poly(a, b):
    out = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] += x * y
    return out


def _cases(task):
    """Small exhaustive domains plus independently seeded, reproducible cases."""
    rng = random.Random(20261207 + int(task[1:]))
    inputs = []

    def add(*args):
        inputs.append(args)

    if task == "P000":
        add([1.0, 2.0, 3.0], 0.5)
        add([1.0, 2.8, 3.0, 4.0, 5.0, 2.0], 0.3)
        for size in range(4):
            for a in itertools.product((-2.0, 0.0, 2.0), repeat=size):
                for t in (-1.0, 0.0, 0.5, 2.0, math.nextafter(2.0, math.inf), 5.0):
                    add(list(a), t)
        for _ in range(180):
            add([rng.randrange(-100, 101) / 8 for _ in range(rng.randrange(40))],
                rng.choice([0.0, 0.125, 0.25, 1.0, 3.5, 10.0]))
        for a, t in [([0.0, 1e-10], 1e-10), ([0.0, 1e-10], 1.1e-10),
                     ([-1e100, 1e100], 1e100), ([5.0, -10.0, 5.0], 1e-12)]:
            add(a, t)
    elif task == "P002":
        for x in [3.5, 1.0, 2.0, 0.125, 0.1, 1e-7, 1e-12, 17.999,
                  123456.789, 2.0**52, 2.0**40 + 0.25]:
            add(x)
        for n in (1.0, 2.0, 10.0, 1000.0):
            add(math.nextafter(n, 0.0))
            add(math.nextafter(n, math.inf))
        for _ in range(200):
            add(rng.uniform(0.0001, 1000000.0))
    elif task == "P006":
        for s in ["(()()) ((())) () ((())()())", "", " ", "   ", "()",
                  "()()", "(()) () (()())", "  ()   ((()))  ",
                  "(" * 120 + ")" * 120, "()" * 300]:
            add(s)
        words = [s for n in range(1, 6) for s in _dyck(n)]
        for s in words:
            add(s)
        for _ in range(150):
            groups = rng.choices(words, k=rng.randrange(1, 9))
            add(" " * rng.randrange(3) + (" " * rng.randrange(1, 4)).join(groups)
                + " " * rng.randrange(3))
    elif task == "P009":
        for a in [[], [1], [1, 2, 3, 2, 3, 4, 2], [-7, -9, -2, -8],
                  [5, 5, 5], list(range(50)), list(range(50, -1, -1)),
                  [-2**100, -2**99, 0, 2**100, 2**99]]:
            add(a)
        for _ in range(180):
            add([rng.randrange(-1000, 1001) for _ in range(rng.randrange(80))])
    elif task == "P022":
        for a in [[], ['a', 3.14, 5], [1, 2, 3, 'abc', {}, []],
                  [True, False, 0, 1, -1, 1.0, -2.0, None],
                  [[1], (2,), {3}, {4: 5}, b'6', 7 + 0j, '8', 9],
                  [float('nan'), float('inf'), -float('inf'), 2**120, -2**90],
                  [2, 2, -1, 0, -1]]:
            add(a)
        pool = [True, False, None, -99, 0, 1, 2, 2**70, -2**70, 0.0, 2.0,
                1.5, "", "123", "x", [], [2], {}, {"a": 1}, (1,), {2}, b"2", 2j]
        for _ in range(160):
            add(rng.choices(pool, k=rng.randrange(50)))
    elif task == "P023":
        for s in ["", "abc", " ", " a b ", "\n\t\r", "a\x00b", "é漢字😀",
                  "e\u0301", "👩\u200d💻", "🇺🇸", "\ud800", "x" * 5000]:
            add(s)
        alphabet = "ab \t\n0é中😀\u0301\x00"
        for _ in range(160):
            add("".join(rng.choices(alphabet, k=rng.randrange(200))))
    elif task == "P032":
        polys = [[1, 2], [-6, 11, -6, 1], [0, 1], [2, -1], [1000, 1],
                 [-1000, 1], [0.125, 0.5], [1, 0, 0, 1], [-2, 0, 0, 1],
                 [2, 0, 0, -1], [0, 0, 0, 1], [-1, 3, -3, 1],
                 [1, 1, 1, 1], [1, 0, 1, 0, 1, 1], [0, 2, -1, 3],
                 [1e-9, 1e-9], [1e9, -1e9], [3, -2, 1, -4, 0, 2]]
        for p in polys:
            add(p)
        for _ in range(80):
            degree = rng.choice([1, 3, 5, 7])
            p = [rng.randrange(-12, 13) for _ in range(degree)]
            p.append(rng.choice([-5, -2, -1, 1, 2, 5]))
            add(p)
        for _ in range(35):
            # Known real roots, plus quadratics with no real root.
            p = [-rng.choice([-17, -4, -0.5, 0, 0.25, 3, 13]), 1]
            for _ in range(rng.randrange(1, 4)):
                p = _multiply_poly(p, [rng.randrange(1, 6), 0, 1])
            add(p)
        for roots in [(-3, 1, 4), (-2, -2, -2), (0, 0, 3), (-1, 1, 2, 3, 5)]:
            p = [1]
            for root in roots:
                p = _multiply_poly(p, [-root, 1])
            add(p)
    elif task == "P039":
        for n in [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 3, 1, 8]:
            add(n)
    elif task == "P052":
        for a, t in [([], 0), ([1, 2, 4, 10], 100), ([1, 20, 4, 10], 5),
                     ([5], 5), ([-5, -4], -3), ([-1, 0], 0),
                     ([0.5, 0.75], 1), ([2**80], 2**80)]:
            add(a, t)
        for _ in range(200):
            add([rng.randrange(-100, 101) / 4 for _ in range(rng.randrange(40))],
                rng.randrange(-30, 31))
        for i in range(10):
            a = [-1] * 10
            a[i] = 0
            add(a, 0)
    elif task == "P063":
        for n in list(range(46)) + [50, 75, 100, 150, 200, 300, 2, 0, 8]:
            add(n)
        for n in rng.sample(range(46, 150), 30):
            add(n)
    elif task == "P076":
        for x in range(1, 101):
            for n in range(1, 17):
                add(x, n)
        for n in [2, 3, 5, 7, 10, 17, 100]:
            for exponent in [1, 2, 3, 7, 12, 20, 40]:
                p = n**exponent
                for x in [p - 1, p, p + 1]:
                    if x > 0:
                        add(x, n)
        add(1, 10**40)
        add(10**40, 1)
    elif task == "P099":
        for s in ["10", "15.3", "14.5", "-14.5", "0", "-0", "0.49", "-0.49",
                  ".5", "-.5", "+.5", "2.5000", "-2.5000", "3.5", "-3.5",
                  "14.500", "-14.500", "00012.50", "1e2", "-25e-1", "5E-1",
                  " 2.5 ", "1.", "+2.499", "-2.501", "9007199254740992.5",
                  "-9007199254740992.5", "2.49999999999999999999",
                  "-2.49999999999999999999", "1e30", "1e-30"]:
            add(s)
        for whole in range(-25, 26):
            for tail in ["001", "499", "500", "501", "999"]:
                add(("-" if whole < 0 else "") + str(abs(whole)) + "." + tail)
        for _ in range(140):
            numerator = rng.randrange(-10000000, 10000001)
            add(("-" if numerator < 0 else "") + str(abs(numerator) // 1000)
                + "." + f"{abs(numerator) % 1000:03d}")
    elif task == "P102":
        for x in range(1, 26):
            for y in range(1, 26):
                add(x, y)
        bounds = [0.1, 0.5, 1.5, math.nextafter(2.0, 0.0), 2.0,
                  math.nextafter(2.0, math.inf), 3.5, 4.0, 4.5, 10.25]
        for x, y in itertools.product(bounds, repeat=2):
            add(x, y)
        for x, y in [(12, 15), (13, 12), (2**80 + 1, 2**80 + 5),
                     (2**80, 2**80), (3.1, 3.9)]:
            add(x, y)
        for _ in range(120):
            add(rng.randrange(1, 1000) / 8, rng.randrange(1, 1000) / 8)
    elif task == "P112":
        for s, c in [("abcde", "ae"), ("abcdef", "b"), ("abcdedcba", "ab"),
                     ("", ""), ("", "abc"), ("abc", ""), ("aaa", "a"),
                     ("abba", "x"), ("Abba", ""), ("AaA", "a"),
                     ("abacaba", "aa"), ("é😀é", "😀"), ("a b a", " "),
                     ("a\x00a", "\x00"), ("ab" * 300, "b")]:
            add(s, c)
        alphabet = "aAbB01?! é😀"
        for _ in range(220):
            add("".join(rng.choices(alphabet, k=rng.randrange(70))),
                "".join(rng.choices(alphabet, k=rng.randrange(10))))
    elif task == "P123":
        for n in list(range(1, 201)) + [871, 6171, 77031, 837799, 2**120,
                                       5 * 2**60, 2 * (2**54 + 1)]:
            add(n)
        for _ in range(100):
            add(rng.randrange(1, 1000001))
    elif task == "P124":
        for month in range(1, 13):
            for day in [0, 1, 27, 28, 29, 30, 31, 32]:
                for year in [0, 1, 1900, 2000, 2023, 9999]:
                    add(f"{month:02d}-{day:02d}-{year:04d}")
        for s in ["", "03-11-2000", "15-01-2012", "04-0-2040", "06-04-2020",
                  "06/04/2020", "00-01-2000", "13-01-2000", "99-99-9999",
                  "1-01-2000", "01-1-2000", "01-01-00", "01-01-10000",
                  "01-01-200", "01-01-abcd", "aa-bb-cccc", "01--1-2000",
                  "-01-01-2000", "+1-01-2000", "01.01.2000", "01 01 2000",
                  " 01-01-2000", "01-01-2000 ", "01-01-2000\n", "01-01-2000-extra",
                  "2000-01-01", "０１-０１-２０００", "٠١-٠١-٢٠٠٠", "01-01-20\x000"]:
            add(s)
    elif task == "P126":
        for size in range(6):
            for a in itertools.product(range(4), repeat=size):
                add(list(a))
        for a in [[1, 2, 2, 3, 3, 4], [1, 2, 2, 2, 3, 4], [0, 0],
                  [2**80, 2**80, 2**81], list(range(300)), list(range(300, 0, -1))]:
            add(a)
        for _ in range(150):
            a = [rng.randrange(20) for _ in range(rng.randrange(50))]
            if rng.randrange(2):
                a.sort()
            add(a)
    elif task == "P127":
        intervals = [(a, b) for a in range(-2, 4) for b in range(a, 4)]
        for a, b in itertools.product(intervals, repeat=2):
            add(a, b)
        add((-3, -1), (-5, 5))
        for length in [0, 1, 2, 3, 4, 5, 9, 25, 49, 121, 169, 289, 9973, 10007, 10201]:
            for start in [-100, 0, 2**80]:
                add((start, start + length), (start - 10, start + length + 10))
                add((start - 10, start + length + 10), (start, start + length))
        for _ in range(220):
            a, b = sorted(rng.sample(range(-10000, 10001), 2))
            c, d = sorted(rng.sample(range(-10000, 10001), 2))
            add((a, b), (c, d))
    elif task == "P128":
        for size in range(6):
            for a in itertools.product(range(-2, 3), repeat=size):
                add(list(a))
        for a in [[1, 2, 2, -4], [0, 1], [2**100, -2**120],
                  [-2**100, -2**120, 1], [2**200, 0, -1]]:
            add(a)
        for _ in range(150):
            add([rng.randrange(-100, 101) for _ in range(rng.randrange(60))])
    elif task == "P135":
        for size in range(6):
            for a in itertools.permutations(range(5), size):
                add(list(a))
        for a in [[1, 2, 4, 3, 5], [1, 2, 3], [-2**100, 2**100, 0],
                  list(range(100)), list(range(100, -1, -1))]:
            add(a)
        for _ in range(180):
            add(rng.sample(range(-10000, 10001), rng.randrange(80)))
    else:
        raise ValueError("unknown task")

    # Repeat a few inputs to catch state accidentally carried between calls.
    inputs.extend(inputs[:3])
    return [(args, _oracle(task, args)) for args in inputs]


def _root_ok(coefficients, got):
    if type(got) not in (int, float):
        return False
    x = float(got)
    if not math.isfinite(x):
        return False
    norm = max(abs(a) for a in coefficients)
    residual = scale = 0.0
    for a in reversed(coefficients):
        a = a / norm
        residual = residual * x + a
        scale = scale * abs(x) + abs(a)
    return (math.isfinite(residual) and math.isfinite(scale)
            and abs(residual) <= 1e-7 + 1e-8 * scale)


def _result_ok(task, args, expected, got):
    if task == "P032":
        return _root_ok(args[0], got)
    if task == "P002":
        return (type(got) in (int, float) and 0 <= got < 1
                and math.isclose(got, expected, rel_tol=1e-12, abs_tol=1e-12))
    return _same(expected, got)


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL without evaluating submission code in this process."""
    process = None
    try:
        if type(task_id) is not str or task_id not in _FUNCTIONS:
            return "FAIL"
        if type(code) is not str or not code or len(code) > 1_000_000:
            return "FAIL"
        cases = _cases(task_id)
        payload = json.dumps({"code": code, "function": _FUNCTIONS[task_id],
                              "cases": [_pack_input(args) for args, _ in cases]},
                             ensure_ascii=True, separators=(",", ":")).encode("ascii")
        env = os.environ.copy()
        for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                    "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
            env[key] = "1"
        with tempfile.TemporaryDirectory(prefix=".verify-", dir=_BASE) as directory:
            with tempfile.TemporaryFile(dir=directory) as result_file:
                try:
                    process = subprocess.Popen(
                        [sys.executable, "-I", "-B", "-c", _WORKER, str(result_file.fileno())],
                        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL, cwd=directory, env=env,
                        pass_fds=(result_file.fileno(),), start_new_session=True,
                    )
                    process.communicate(payload, timeout=_WALL_SECONDS)
                finally:
                    # Kill descendants in the group on success as well as on timeout.
                    if process is not None:
                        try:
                            os.killpg(process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        process.wait(timeout=1)
                        if process.stdin is not None:
                            process.stdin.close()
                if process.returncode != 0:
                    return "FAIL"
                result_file.seek(0)
                data = result_file.read(_MAX_RESULT_BYTES + 1)
                if len(data) > _MAX_RESULT_BYTES:
                    return "FAIL"
        result = json.loads(data)
        if type(result) is not dict or result.get("ok") is not True:
            return "FAIL"
        answers = result.get("answers")
        if type(answers) is not list or len(answers) != len(cases):
            return "FAIL"
        for (args, expected), answer in zip(cases, answers):
            if not _result_ok(task_id, args, expected, _unpack_answer(answer)):
                return "FAIL"
        return "PASS"
    except BaseException:
        # This includes malformed messages, compiler errors, timeouts, and OS errors.
        return "FAIL"
