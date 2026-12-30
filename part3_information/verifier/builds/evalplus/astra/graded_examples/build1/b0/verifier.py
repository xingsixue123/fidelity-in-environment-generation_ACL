"""Deterministic, subprocess-isolated graders for the twenty supplied tasks.

Only verify() is public. No submitted source or submitted object is evaluated
in this process; the child returns a bounded JSON representation of values.
"""

import itertools
import json
import math
import os
import random
import re
import selectors
import signal
import subprocess
import sys
import time


_NAMES = {
    "P001": "separate_paren_groups", "P003": "below_zero",
    "P021": "rescale_to_unit", "P044": "change_base",
    "P045": "triangle_area", "P049": "modp", "P051": "remove_vowels",
    "P068": "pluck", "P079": "decimal_to_binary", "P087": "get_row",
    "P091": "is_bored", "P097": "multiply", "P108": "count_nums",
    "P117": "select_words", "P122": "add_elements", "P129": "minPath",
    "P140": "fix_spaces", "P142": "sum_squares", "P148": "bf",
    "P150": "x_or_y",
}
_PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn",
            "Uranus", "Neptune")
_WALL_SECONDS = 8
_MAX_RESPONSE = 16 * 1024 * 1024


def _oracle(task, args):
    """Small independent specification implementations, run only in the parent."""
    if task == "P001":
        clean = args[0].replace(" ", "")
        depth, start, result = 0, 0, []
        for i, c in enumerate(clean):
            depth += 1 if c == "(" else -1
            if depth == 0:
                result.append(clean[start:i + 1])
                start = i + 1
        return result
    if task == "P003":
        return any(x < 0 for x in itertools.accumulate(args[0]))
    if task == "P021":
        xs = args[0]
        low, high = min(xs), max(xs)
        return [(x - low) / (high - low) for x in xs]
    if task == "P044":
        x, base = args
        digits = []
        while x:
            x, digit = divmod(x, base)
            digits.append(str(digit))
        return "".join(reversed(digits)) or "0"
    if task == "P045":
        return args[0] * args[1] / 2
    if task == "P049":
        return pow(2, args[0], args[1])
    if task == "P051":
        return args[0].translate(str.maketrans("", "", "aeiouAEIOU"))
    if task == "P068":
        candidates = [(v, i) for i, v in enumerate(args[0]) if v % 2 == 0]
        return list(min(candidates)) if candidates else []
    if task == "P079":
        return "db" + format(args[0], "b") + "db"
    if task == "P087":
        rows, target = args
        coords = [(r, c) for r, row in enumerate(rows)
                  for c, value in enumerate(row) if value == target]
        return sorted(coords, key=lambda p: (p[0], -p[1]))
    if task == "P091":
        return sum(part.strip().startswith("I ") for part in re.split(r"[.!?]", args[0]))
    if task == "P097":
        return (abs(args[0]) % 10) * (abs(args[1]) % 10)
    if task == "P108":
        count = 0
        for value in args[0]:
            digits = [int(c) for c in str(abs(value))]
            total = sum(digits) - (2 * digits[0] if value < 0 else 0)
            count += total > 0
        return count
    if task == "P117":
        text, count = args
        consonants = frozenset("bcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ")
        return [w for w in text.split() if sum(c in consonants for c in w) == count]
    if task == "P122":
        return sum(v for v in args[0][:args[1]] if -100 < v < 100)
    if task == "P129":
        grid, k = args
        n = len(grid)
        r, c = next((r, c) for r in range(n) for c in range(n) if grid[r][c] == 1)
        neighbor = min(grid[i][j] for i, j in
                       ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1))
                       if 0 <= i < n and 0 <= j < n)
        return [1 if step % 2 == 0 else neighbor for step in range(k)]
    if task == "P140":
        return re.sub(r" +", lambda m: "_" * len(m[0]) if len(m[0]) <= 2 else "-", args[0])
    if task == "P142":
        return sum(v ** (2 if i % 3 == 0 else 3 if i % 4 == 0 else 1)
                   for i, v in enumerate(args[0]))
    if task == "P148":
        a, b = args
        if a not in _PLANETS or b not in _PLANETS:
            return ()
        lo, hi = sorted((_PLANETS.index(a), _PLANETS.index(b)))
        return _PLANETS[lo + 1:hi]
    if task == "P150":
        n, x, y = args
        prime = n >= 2 and all(n % d for d in range(2, math.isqrt(n) + 1))
        return x if prime else y
    raise ValueError("Unknown task")


def _cases(task):
    """Return fresh arguments; randomness is local and reproducible."""
    rng = random.Random(871903 + int(task[1:]))
    cases = []

    def add(*args):
        cases.append(args)

    if task == "P001":
        for s in ("", " ", "       ", "()", "( ) (( )) (( )( ))",
                  "( ) (( )) (( )( ))       ()()()", "(()()) ((())) () ((())()())",
                  "    ()     ", "(" * 200 + ")" * 200, "() " * 500):
            add(s)
        def balanced(left, right, prefix):
            if left == right == 0:
                add(prefix)
                add("  " + " ".join(prefix) + "   ")
            if left:
                balanced(left - 1, right, prefix + "(")
            if right > left:
                balanced(left, right - 1, prefix + ")")
        for n in range(1, 6):
            balanced(n, n, "")
        for _ in range(150):
            remaining = rng.randrange(1, 70)
            opened, chars = 0, []
            while remaining or opened:
                if remaining and (not opened or rng.random() < .55):
                    chars.append("(")
                    remaining -= 1
                    opened += 1
                else:
                    chars.append(")")
                    opened -= 1
            add(" " * rng.randrange(5) + "".join(c + " " * rng.randrange(5) for c in chars))
    elif task == "P003":
        for xs in ([1, 2, 3], [1, 2, -4, 5], [-1, 2], [1, -1],
                   [10**60, -10**60, -1, 10**60], [1] * 1000 + [-1001, 1001]):
            add(xs)
        for n in range(5):
            for xs in itertools.product((-2, -1, 0, 1, 2), repeat=n):
                add(list(xs))
        for _ in range(180):
            xs = [rng.randrange(-100, 101) for _ in range(rng.randrange(1, 100))]
            add(xs)
            needed = -min([0] + list(itertools.accumulate(xs)))
            add([needed] + xs)
            add([needed] + xs + [-sum(xs) - needed - 1, 1000])
    elif task == "P021":
        for xs in ([1., 2., 3., 4., 5.], [10., 5., 2.5, 0., -2.5, -5., -10.],
                   [2., 49.9], [3., 2., 1.], [-5., -3., -4.], [2., 2., 5., 5., 2.],
                   [0., 1., 3.], [1., 1. + 2**-50, 1. + 2**-49],
                   [-1e-12, 0., 2e-12], [1e12, 1e12 + 1, 1e12 + 3]):
            add(xs)
        for _ in range(220):
            scale = rng.choice((1e-6, .1, 1., 1e3, 1e6))
            xs = [rng.randint(-10000, 10000) * scale for _ in range(rng.randrange(2, 100))]
            if min(xs) != max(xs):
                add(xs)
                add(list(reversed(xs)))
    elif task == "P044":
        for base in range(2, 10):
            for x in range(65):
                add(x, base)
            for exponent in (2, 3, 5, 10, 25):
                for offset in (-1, 0, 1):
                    add(base**exponent + offset, base)
            add(2**127 + 123456789, base)
        add(2**512 + 1, 2)
        for _ in range(120):
            add(rng.randrange(10**30), rng.randrange(2, 10))
    elif task == "P045":
        for a, h in ((5, 3), (10.5, 3.5), (0, 8), (8, 0), (0, 0), (1, 1),
                     (.1, .1), (1e-6, 1e-6), (.123456789, 98.7654321),
                     (1e6, 1e6), (1e-8, 2e5)):
            add(a, h)
        for a in range(1, 16):
            for h in range(1, 16):
                add(a, h)
        for _ in range(150):
            a, h = rng.uniform(.001, 1000), rng.uniform(.001, 1000)
            add(a, h)
            add(h, a)
    elif task == "P049":
        for pair in ((3, 5), (1101, 101), (0, 101), (3, 11), (100, 101), (0, 1), (19, 2)):
            add(*pair)
        for n in range(33):
            for p in range(1, 33):
                add(n, p)
        for _ in range(180):
            add(rng.randrange(5001), rng.randrange(1, 10**9))
        for n, p in ((9999, 8192), (10000, 997), (65537, 65536), (100000, 1009),
                     (67, 2**70), (101, 2**64 + 1), (1000, 10**30 + 6)):
            add(n, p)
    elif task == "P051":
        for s in ("", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd", "ybcd",
                  "AEIOUaeiou", "yY", "Hello WORLD! 123", "  a\tE\nI\rO\0u  ",
                  "café naïve Ω中🙂", "aeiou" * 1000, "rhythmY" * 500):
            add(s)
        for i in range(128):
            add(chr(i))
        alphabet = "aeiouAEIOUbcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ 0123456789!?_\t\n"
        for _ in range(160):
            add("".join(rng.choice(alphabet) for _ in range(rng.randrange(250))))
    elif task == "P068":
        for xs in ([4, 2, 3], [1, 2, 3], [], [5, 0, 3, 0, 4, 2], [10000, 1, 1, 7, 1, 1],
                   [10**30 + 2, 10**30, 10**30], [3] * 9999 + [2], [0] * 10000):
            add(xs)
        for n in range(5):
            for xs in itertools.product(range(5), repeat=n):
                add(list(xs))
        for _ in range(180):
            xs = [rng.randrange(100000) for _ in range(rng.randrange(1, 100))]
            add(xs)
            add([2 * x + 1 for x in xs])
    elif task == "P079":
        for n in range(130):
            add(n)
        for power in range(1, 130):
            for delta in (-1, 0, 1):
                add(2**power + delta)
        add(2**512 + 37)
        for _ in range(100):
            add(rng.randrange(2**128))
    elif task == "P087":
        add([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1)
        add([], 1)
        add([[], [1], [1, 2, 3]], 3)
        add([[], [], []], -1)
        rows = [list(row) for n in range(4) for row in itertools.product((0, 1), repeat=n)]
        for a in rows:
            for b in rows:
                for x in (0, 1, 2):
                    add([a[:], b[:]], x)
        for _ in range(180):
            xs = [[rng.randrange(-3, 4) for _ in range(rng.randrange(21))]
                  for _ in range(rng.randrange(21))]
            add(xs, rng.randrange(-4, 5))
        add([[7] * 100, [], [7] * 50, [1, 7]], 7)
    elif task == "P091":
        for s in ("Hello world", "The sky is blue. The sun is shining. I love this weather",
                  "I", "I.", " I ! I? I. ", "I ", "I am", "I am. I am! I am?",
                  "Have you ever gone skydiving before? I did it once and it was amazing.",
                  "", "...?!", "I'm happy. Ice melts. Iota. II am. i am. You and I are.",
                  " I  am ", "I\tam", "I\nam", "\tI am\n", "Hello\nI am", "I, am",
                  "I am!I agree?I object.I rest", "I am; I agree: I rest"):
            add(s)
        parts = ("I am here", "I  like it", "I", "I'm ready", "Ice is cold", "i am here",
                 "We see I am", "You know", "", "II am", "I\tam", "I\nam", "I, yes")
        for _ in range(260):
            chunks = []
            for _ in range(rng.randrange(1, 18)):
                chunks.append(rng.choice(("", " ", "  ", "\n", "\t")) + rng.choice(parts)
                              + rng.choice(("", " ", "  ")))
                chunks.append(rng.choice((".", "!", "?", "?!", "...")))
            add("".join(chunks) + rng.choice(parts))
    elif task == "P097":
        for pair in ((148, 412), (19, 28), (2020, 1851), (14, -15), (-6, -9)):
            add(*pair)
        for a in range(-20, 21):
            for b in range(-20, 21):
                add(a, b)
        for _ in range(200):
            add(rng.randrange(-10**60, 10**60), rng.randrange(-10**60, 10**60))
    elif task == "P108":
        for xs in ([], [-1, 11, -11], [1, 1, 2], [-1, -2, 0], [12, 23, 34, -45, -56, 0],
                   [-10, -11, -12, -19, -90, -99, -100, -101, -109, -190, -900, -909, -999],
                   [-99] * 30, [0] * 30):
            add(xs)
        for n in range(-1000, 1001):
            add([n])
        for _ in range(150):
            add([rng.randrange(-10**15, 10**15) for _ in range(rng.randrange(100))])
        add([-10**100, -(10**100 + 1), -(10**100 + 2), 10**100])
    elif task == "P117":
        for s in ("", " ", "   ", "Mary had a little lamb", "simple white space", "Hello world",
                  "Uncle sam", "  a  A   I e O u  ", "Y y rhythm RHYTHM", "B b bb BBB bbbb",
                  "Apple AEIOU sky Sky", "little little Little", "a  a a   a"):
            for n in range(9):
                add(s, n)
        letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        for _ in range(180):
            words = ["".join(rng.choice(letters) for _ in range(rng.randrange(1, 25)))
                     for _ in range(rng.randrange(1, 30))]
            s = " " * rng.randrange(4) + "".join(w + " " * rng.randrange(1, 5) for w in words)
            for n in (0, rng.randrange(1, 12), 1000):
                add(s, n)
    elif task == "P122":
        add([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4)
        add([-100, -89, -77, -55, 900, -44, -22, -11], 7)
        add([-99, -88, -77, -66, -55, -44, -33, -22, -11], 5)
        for n in range(-120, 121):
            add([n], 1)
        for length in (2, 3):
            for xs in itertools.product((-100, -99, -10, 0, 9, 99, 100), repeat=length):
                for k in range(1, length + 1):
                    add(list(xs), k)
        for _ in range(160):
            xs = [rng.choice((rng.randrange(-150, 151), rng.randrange(-10**20, 10**20)))
                  for _ in range(rng.randrange(1, 101))]
            add(xs, rng.randrange(1, len(xs) + 1))
        add([99] * 100, 100)
        add([-99] * 100, 100)
    elif task == "P129":
        add([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3)
        add([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1)
        for values in itertools.permutations(range(1, 5)):
            grid = [list(values[:2]), list(values[2:])]
            for k in range(1, 10):
                add([row[:] for row in grid], k)
        for n in (3, 4, 5):
            for one_position in range(n * n):
                values = list(range(2, n * n + 1))
                rng.shuffle(values)
                values.insert(one_position, 1)
                grid = [values[i:i + n] for i in range(0, n * n, n)]
                add(grid, rng.randrange(2, 30))
        for _ in range(100):
            n = rng.randrange(2, 12)
            values = list(range(1, n * n + 1))
            rng.shuffle(values)
            add([values[i:i + n] for i in range(0, n * n, n)], rng.randrange(1, 80))
        add([[4, 3], [2, 1]], 257)
        values = list(range(1, 401))
        rng.shuffle(values)
        add([values[i:i + 20] for i in range(0, 400, 20)], 101)
    elif task == "P140":
        for s in ("Example", "Example 1", " Example 2", " Example   3", "Hey    there!",
                  "Mudasir Hanif ", "a\tb\nc\rd", "é 中🙂", "a" + " " * 10000 + "b"):
            add(s)
        for n in range(21):
            for s in (" " * n, " " * n + "a", "a" + " " * n, "a" + " " * n + "b"):
                add(s)
        for length in range(5):
            for chars in itertools.product((" ", "a", "_", "-", "\t", "\n"), repeat=length):
                add("".join(chars))
        for _ in range(140):
            add("".join(rng.choice(("a", "_", "-", "\t", "\n", " " * rng.randrange(1, 15)))
                        for _ in range(rng.randrange(1, 60))))
    elif task == "P142":
        for xs in ([1, 2, 3], [], [-1, -5, 2, -1, -5], list(range(-20, 21)),
                   [-2] * 49, [2] * 49):
            add(xs)
        for length in range(5):
            for xs in itertools.product((-2, -1, 0, 1, 2), repeat=length):
                add(list(xs))
        for i in range(41):
            for value in (-3, 2, 10**20):
                xs = [0] * 41
                xs[i] = value
                add(xs)
        for _ in range(180):
            add([rng.randrange(-1000, 1001) for _ in range(rng.randrange(101))])
    elif task == "P148":
        for a in _PLANETS:
            for b in _PLANETS:
                add(a, b)
        invalid = ("", "Pluto", "Sun", "Moon", "earth", "EARTH", "Mercury ", " Venus",
                   "Neptun", "Mars\n", "Mercury Venus", "None", "地球")
        for a in invalid:
            for b in _PLANETS:
                add(a, b)
                add(b, a)
            add(a, a)
    elif task == "P150":
        add(7, 34, 12)
        add(15, 8, 5)
        add(-2, 0, 1)
        for n in range(-30, 501):
            x, y = rng.randrange(-100, 101), rng.randrange(-100, 101)
            add(n, x, y if x != y else y + 1)
        for n in (-10**20, 0, 1, 2, 3, 4, 25, 49, 121, 169, 289, 561, 1105, 1729,
                  2465, 2821, 6601, 99991, 104729, 1000003, 997**2, 991 * 997):
            for x, y in ((0, 1), (1, 0), (-7, 13), (10**30, -10**30), (5, 5)):
                add(n, x, y)
        for _ in range(140):
            add(rng.randrange(-1000, 100000), rng.randrange(-10**6, 10**6), rng.randrange(-10**6, 10**6))
    return cases


# The worker knows arguments, but never receives the oracle or expected results.
# Its stdout is a private protocol channel after descriptor-level redirection;
# ordinary prints, native writes to fd 1/2, and tracebacks go to /dev/null.
_WORKER = r'''
import json, math, numbers, os, resource, sys, types

def main():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (6, 7))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024**2, 16 * 1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    request = json.load(sys.stdin)
    send = os.write
    finish = os._exit
    dumps = json.dumps
    protocol = os.dup(1)
    null = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(null, fd)
    os.close(null)
    sys.stdin = open(os.devnull, 'r')
    sys.stdout = open(os.devnull, 'w')
    sys.stderr = open(os.devnull, 'w')

    # Only plain, typed data crosses back to the trusted parent. In particular,
    # no pickle, repr/eval, or user-defined equality is involved there.
    def freeze(value, budget, depth=0):
        budget[0] -= 1
        if budget[0] < 0 or depth > 16:
            raise ValueError('oversized result')
        if value is None:
            return ['none']
        if isinstance(value, str):
            if len(value) > 250000:
                raise ValueError('oversized string')
            return ['str', str(value)]
        if isinstance(value, (list, tuple)):
            if len(value) > 250000:
                raise ValueError('oversized sequence')
            return ['list' if isinstance(value, list) else 'tuple',
                    [freeze(v, budget, depth + 1) for v in value]]
        if isinstance(value, numbers.Integral):
            return ['int', int(value)]
        if isinstance(value, numbers.Real):
            number = float(value)
            if not math.isfinite(number):
                raise ValueError('nonfinite result')
            return ['float', number]
        numpy = sys.modules.get('numpy')
        if numpy is not None and isinstance(value, numpy.generic):
            return freeze(value.item(), budget, depth + 1)
        raise TypeError('unsupported result type')

    try:
        module = types.ModuleType('__submission__')
        module.__file__ = '<submission>'
        sys.modules['__submission__'] = module
        exec(compile(request['code'], '<submission>', 'exec'), module.__dict__)
        fn = module.__dict__.get(request['name'])
        if not callable(fn):
            raise TypeError('missing function')
        results = []
        for args in request['cases']:
            results.append(freeze(fn(*args), [250000]))
        payload = dumps(results, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode('ascii')
        if len(payload) > 16 * 1024**2:
            raise ValueError('oversized response')
        while payload:
            count = send(protocol, payload)
            payload = payload[count:]
        finish(0)
    except BaseException:
        finish(1)

try:
    main()
except BaseException:
    os._exit(1)
'''


def _matches(encoded, expected, task):
    if not isinstance(encoded, list) or not encoded:
        return False
    tag = encoded[0]
    if isinstance(expected, (list, tuple)):
        wanted = "list" if isinstance(expected, list) else "tuple"
        return (tag == wanted and len(encoded) == 2 and isinstance(encoded[1], list)
                and len(encoded[1]) == len(expected)
                and all(_matches(a, b, task) for a, b in zip(encoded[1], expected)))
    if isinstance(expected, str):
        return tag == "str" and len(encoded) == 2 and encoded[1] == expected
    if tag not in ("int", "float") or len(encoded) != 2 or type(encoded[1]) not in (int, float):
        return False
    actual = encoded[1]
    if task in ("P021", "P045"):
        absolute = 1e-9 if task == "P021" else 1e-12
        return math.isfinite(actual) and math.isclose(actual, expected, rel_tol=1e-9, abs_tol=absolute)
    return actual == expected


def _exchange(process, request):
    """Bound both elapsed time and parent memory, even for a corrupted worker."""
    deadline = time.monotonic() + _WALL_SECONDS
    response = bytearray()
    pending = memoryview(request)
    os.set_blocking(process.stdin.fileno(), False)
    os.set_blocking(process.stdout.fileno(), False)
    with selectors.DefaultSelector() as selector:
        selector.register(process.stdin, selectors.EVENT_WRITE)
        selector.register(process.stdout, selectors.EVENT_READ)
        while selector.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("submission timed out")
            for key, _ in selector.select(remaining):
                if key.fileobj is process.stdin:
                    try:
                        sent = os.write(key.fd, pending[:65536])
                        pending = pending[sent:]
                    except BlockingIOError:
                        continue
                    except BrokenPipeError:
                        pending = pending[len(pending):]
                    if not pending:
                        selector.unregister(key.fileobj)
                        process.stdin.close()
                else:
                    try:
                        data = os.read(key.fd, 65536)
                    except BlockingIOError:
                        continue
                    if not data:
                        selector.unregister(key.fileobj)
                        continue
                    if len(response) + len(data) > _MAX_RESPONSE:
                        raise ValueError("submission response too large")
                    response.extend(data)
        process.wait(timeout=max(0.001, deadline - time.monotonic()))
    return response


def verify(task_id: str, code: str) -> str:
    """Return PASS/FAIL, including FAIL for loading errors, crashes and timeouts."""
    process = None
    try:
        if type(task_id) is not str or task_id not in _NAMES or type(code) is not str:
            return "FAIL"
        if len(code) > 1024 * 1024:
            return "FAIL"
        cases = _cases(task_id)
        expected = [_oracle(task_id, args) for args in cases]
        request = json.dumps({"code": code, "name": _NAMES[task_id], "cases": cases},
                             ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("ascii")
        env = os.environ.copy()
        env.update({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                    "NUMEXPR_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1"})
        process = subprocess.Popen([sys.executable, "-I", "-B", "-c", _WORKER],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, start_new_session=True,
                                   close_fds=True, env=env)
        response = _exchange(process, request)
        if process.returncode != 0 or len(response) > _MAX_RESPONSE:
            return "FAIL"
        values = json.loads(response)
        if not isinstance(values, list) or len(values) != len(expected):
            return "FAIL"
        return "PASS" if all(_matches(a, b, task_id) for a, b in zip(values, expected)) else "FAIL"
    except BaseException:
        return "FAIL"
    finally:
        if process is not None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except BaseException:
                pass
            try:
                process.wait(timeout=1)
            except BaseException:
                pass
            for stream in (process.stdin, process.stdout):
                try:
                    if stream is not None:
                        stream.close()
                except BaseException:
                    pass
