#!/usr/bin/env python3
"""Hidden grader for 20 HumanEval-style function tasks.

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Every submission is executed in its own subprocess (``sys.executable -I``), in a fresh
namespace, with a per-call time limit.  The same file doubles as the child-process
entry point (``verifier.py --child <task> <src> <result>``).

Everything that matters (valid inputs, comparison rules, time limits) is documented
per task in DECISIONS.md.
"""
import os
import sys

_THIS = os.path.abspath(__file__)

PER_CALL_LIMIT = 4.0      # seconds per call of the submitted function (same as reference grader)
LOAD_LIMIT = 6.0          # seconds allowed for executing the submission's top level
CHILD_BUDGET = 21.0       # total seconds of test execution inside the child
PARENT_TIMEOUT = 27.0     # hard wall-clock limit for the whole child process

# --------------------------------------------------------------------------------------
# reference implementations (trusted, used only to compute expected values)
# --------------------------------------------------------------------------------------
NUMW = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine']


def ref_string_sequence(n):
    return ' '.join(str(i) for i in range(n + 1))


def ref_sort_numbers(s):
    return ' '.join(sorted(s.split(), key=NUMW.index))


def ref_concatenate(strings):
    r = ''
    for s in strings:
        r += s
    return r


def ref_max_element(l):
    m = l[0]
    for x in l:
        if x > m:
            m = x
    return m


def ref_pairs_sum_to_zero(l):
    n = len(l)
    for i in range(n):
        for j in range(i + 1, n):
            if l[i] + l[j] == 0:
                return True
    return False


def ref_median(l):
    s = sorted(l)
    n = len(s)
    if n % 2:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2


def ref_add(x, y):
    return x + y


def ref_fib(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def ref_vowels_count(s):
    n = sum(1 for c in s if c in 'aeiouAEIOU')
    if s and s[-1] in 'yY':
        n += 1
    return n


def _omega(a):
    cnt = 0
    p = 2
    while p * p <= a:
        while a % p == 0:
            a //= p
            cnt += 1
        p += 1
    if a > 1:
        cnt += 1
    return cnt


def ref_is_multiply_prime(a):
    return a >= 2 and _omega(a) == 3


def _icbrt(n):
    if n < 2:
        return n
    lo, hi = 0, 1 << ((n.bit_length() + 2) // 3 + 1)
    while lo < hi:
        mid = (lo + hi) // 2
        if mid ** 3 < n:
            lo = mid + 1
        else:
            hi = mid
    return lo


def ref_iscube(a):
    n = abs(a)
    return _icbrt(n) ** 3 == n


def ref_check_dict_case(d):
    if not d:
        return False
    return (all(isinstance(k, str) and k.islower() for k in d)
            or all(isinstance(k, str) and k.isupper() for k in d))


def ref_even_odd_palindrome(n):
    e = o = 0
    for i in range(1, n + 1):
        s = str(i)
        if s == s[::-1]:
            if i % 2 == 0:
                e += 1
            else:
                o += 1
    return (e, o)


def ref_histogram(t):
    toks = t.split()
    if not toks:
        return {}
    cnt = {}
    for x in toks:
        cnt[x] = cnt.get(x, 0) + 1
    m = max(cnt.values())
    return {k: v for k, v in cnt.items() if v == m}


def ref_sort_array(arr):
    # popcount of the binary representation of |x| (bin(x)[2:] for negatives is 'b101'...), then value
    return sorted(sorted(arr), key=lambda x: bin(x)[2:].count('1'))


def ref_solution(lst):
    return sum(x for i, x in enumerate(lst) if i % 2 == 0 and x % 2 == 1)


def ref_split_words(txt):
    if ' ' in txt:
        return txt.split()
    if ',' in txt:
        return txt.split(',')
    return sum(1 for c in txt if c.islower() and (ord(c) - ord('a')) % 2 == 1)


def ref_digits(n):
    prod = 1
    odd = False
    for ch in str(n):
        d = int(ch)
        if d % 2 == 1:
            prod *= d
            odd = True
    return prod if odd else 0


def ref_is_nested(s):
    """True iff some stack-matched pair of brackets encloses another stack-matched pair."""
    stack = []          # one flag per currently unmatched '[' : "contains a matched pair"
    for ch in s:
        if ch == '[':
            stack.append(False)
        elif stack:
            has_child = stack.pop()
            if has_child:
                return True
            if stack:
                stack[-1] = True
    return False


def ref_do_algebra(operator, operand):
    expr = str(operand[0])
    for op, x in zip(operator, operand[1:]):
        expr += op + str(x)
    return eval(expr, {'__builtins__': {}}, {})


# --------------------------------------------------------------------------------------
# test-case generators: each returns a list of (args_tuple, expected_value)
# --------------------------------------------------------------------------------------
def _mk(ref, inputs):
    return [(args, ref(*args)) for args in inputs]


def _cases_P015():
    import random
    ns = list(range(0, 31)) + [49, 50, 99, 100, 101, 250, 500]
    return _mk(ref_string_sequence, [(n,) for n in ns])


def _cases_P019():
    import random
    rng = random.Random(19)
    ins = ['', 'three', 'zero', 'nine', 'three one five', 'three five nine',
           'five zero four seven nine eight', 'six five four three two one zero',
           'nine eight seven six five four three two one zero',
           'zero one two three four five six seven eight nine',
           'two two three three four five six', 'nine nine nine', 'one one', 'zero zero one',
           'eight seven', 'seven eight', 'nine eight', 'four three', 'one zero', 'six six five five']
    ins += list(NUMW)
    for _ in range(6):
        p = NUMW[:]
        rng.shuffle(p)
        ins.append(' '.join(p))
    for _ in range(70):
        k = rng.randint(1, 16)
        ins.append(' '.join(rng.choice(NUMW) for _ in range(k)))
    return _mk(ref_sort_numbers, [(s,) for s in ins])


def _cases_P028():
    import random
    rng = random.Random(28)
    ins = [[], [''], ['a'], ['a', 'b', 'c'], ['Hello', ' ', 'world', '!'], ['', '', ''],
           ['abc', '', 'def'], ['x\ny', '\t'], ['é', 'ü', '日本'], ['1', '2', '3'],
           ['hello world'], ['ab', 'cd', 'ef', 'gh'], ['a'] * 50, [' ', ' ', ' ']]
    alpha = 'abcdefghijklmnopqrstuvwxyz ABC,.!0123'
    for _ in range(30):
        ins.append([''.join(rng.choice(alpha) for _ in range(rng.randint(0, 8)))
                    for _ in range(rng.randint(0, 12))])
    ins.append([''.join(rng.choice(alpha) for _ in range(rng.randint(1, 6))) for _ in range(1000)])
    return _mk(ref_concatenate, [(l,) for l in ins])


def _cases_P035():
    import random
    rng = random.Random(35)
    ins = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10], [7], [0], [-1], [-1, -2, -3, -4, -5],
           [0, 0, 0], [3, 3, 3], [-5, -5], [10, 9, 8, 7], [1, 3], [3, 1], [-100, -50, -75],
           [-1000000, -2000000, -1500000], [1000000, 999999], [5, -5], [-3, 0, -2],
           [1.5, -2.25, 3.75, 0.0], [-1.5, -2.5],
           [1, 3, 3, 5, 6, 6, 6, 8, 8, 9, 9, 9, 9, 10, 10, 10, 12, 12, 13, 13, 13, 13, 13, 14, 14,
            15, 15, 15, 17, 17, 18, 19, 20]]
    ins.insert(0, list(range(1, 41)))                    # ascending (kills 2^n recursion) - run first
    ins.append(list(range(40, 0, -1)))
    ins.append(list(range(-40, 0)))
    ins.append(list(range(-1, -41, -1)))
    for _ in range(40):
        k = rng.randint(1, 30)
        ins.append([rng.randint(-100, 100) for _ in range(k)])
    for _ in range(10):
        k = rng.randint(1, 30)
        ins.append([rng.randint(-1000, -1) for _ in range(k)])
    ins.append([rng.randint(-10000, 10000) for _ in range(200)])
    return _mk(ref_max_element, [(l,) for l in ins])


def _cases_P043():
    import random
    rng = random.Random(43)
    ins = [[1, 3, 5, 0], [1, 3, -2, 1], [1, 2, 3, 7], [2, 4, -5, 3, 5, 7], [1], [], [0], [0, 0],
           [0, 0, 0], [5, -5], [-5, 5], [1, -1, 2], [3, 3, -3], [1, 1, 1], [5, 5], [-5, -5],
           [0, 1, 2, 3], [0, 1, 0], [1, 2, 3, 4, 5, 6, 7, 8, 9, -9], [-1, -2, -3, 4],
           [2, 2, -2, 7], [10, -10, 10], [7, 8, 9, -6], [100, 200, -300, 50],
           list(range(1, 150)), list(range(1, 100)) + [-1], list(range(1, 100)) + [-99],
           list(range(-100, 0)), list(range(1, 101)) + [0], [0] + list(range(1, 100))]
    for _ in range(80):
        k = rng.randint(0, 10)
        ins.append([rng.randint(-10, 10) for _ in range(k)])
    for _ in range(30):
        k = rng.randint(2, 40)
        ins.append([rng.randint(-1000, 1000) for _ in range(k)])
    for _ in range(20):
        k = rng.randint(2, 25)
        ins.append([rng.randint(1, 50) for _ in range(k)])        # all positive -> False
    cases = _mk(ref_pairs_sum_to_zero, [(l,) for l in ins])
    # the reference grader also feeds an empty *string*; it must simply yield False
    cases.append((('',), False))
    return cases


def _cases_P047():
    import random
    rng = random.Random(47)
    ins = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1], [1, 2], [2, 1], [5, 5, 5, 5], [-1, -2],
           [7, 7], [0], [0, 0], [1, 2, 3], [3, 2, 1], [1, 3], [10, 20, 30, 40], [-5, -1, -3],
           [1.5, 2.5, 3.5], [0.5, 1.5], [1, 2, 3, 4], [9, 1, 8, 2, 7, 3], [100, 1, 50],
           [1, 1, 2, 2], [-3, -3, -3], [1000000, 1], [4, 4, 5, 5, 6, 6],
           list(range(1000, 0, -1)), list(range(1, 1002))]
    for _ in range(60):
        k = rng.randint(1, 25)
        ins.append([rng.randint(-100, 100) for _ in range(k)])
    for _ in range(10):
        k = rng.randint(1, 200)
        ins.append([rng.randint(-10 ** 6, 10 ** 6) for _ in range(k)])
    return _mk(ref_median, [(l,) for l in ins])


def _cases_P053():
    import random
    rng = random.Random(53)
    ins = [(2, 3), (5, 7), (0, 1), (1, 0), (0, 0), (-1, 1), (-5, -7), (10 ** 18, 10 ** 18),
           (123456789, 987654321), (-10 ** 12, 5), (100, -1), (-100, 1), (1, 1), (999, 1)]
    for _ in range(40):
        ins.append((rng.randint(-1000, 1000), rng.randint(-1000, 1000)))
    return _mk(ref_add, ins)


def _cases_P055():
    # large n first so that exponential-time solutions fail fast
    ns = [66, 63] + [n for n in range(0, 67) if n not in (66, 63)]
    return _mk(ref_fib, [(n,) for n in ns])


def _cases_P064():
    import random
    rng = random.Random(64)
    ins = ['', 'abcde', 'ACEDY', 'why', 'y', 'Y', 'yy', 'yes', 'key', 'sky', 'rhythm', 'AEIOU',
           'aeiouy', 'aeiouyy', 'bcdfg', 'a', 'e', 'i', 'o', 'u', 'b', 'quiet', 'Syzygy', 'YELLOW',
           'happy', 'myth', 'eye', 'yay', 'Yacht', 'fly', 'abcdy', 'ABCDEY', 'xyz', 'ycY',
           'beautiful', 'rhythmy', 'queue', 'Bye', 'bY', 'yearly', 'syzygy', 'EXAMPLE']
    alpha = 'abcdefghijklmnopqrstuvwxyzAEIOUYy'
    for _ in range(120):
        k = rng.randint(0, 12)
        ins.append(''.join(rng.choice(alpha) for _ in range(k)))
    return _mk(ref_vowels_count, [(s,) for s in ins])


def _smooth97(a):
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79,
              83, 89, 97):
        while a % p == 0:
            a //= p
    return a == 1


def _cases_P075():
    ins = list(range(-100, 100))
    ins += [a for a in range(100, 1101) if _smooth97(a)]       # incl. 105,125,126,729,891,1001
    return _mk(ref_is_multiply_prime, [(a,) for a in ins])


def _cases_P077():
    ins = list(range(-130, 131))
    ins += [180, 1000, -1000, 1001, 999, -1001, -999, 4096, 4097, 3375, 12345, 987654321,
            -987654321, 99999999999999999999999999, -99999999999999999999999999]
    for k in (10, 99, 100, 101, 999, 1000, 1001, 12345, 99999, 100000, 1000003, 10 ** 7 + 1,
              123456789, 10 ** 8, 10 ** 8 + 1, 10 ** 9 + 7):
        c = k ** 3
        ins += [c, -c, c + 1, c - 1, -c + 1, -c - 1]
    ins += [2 ** 60, 2 ** 61, -(2 ** 60), 10 ** 18, 10 ** 18 + 1, 10 ** 24, 10 ** 24 - 1]
    seen = set()
    out = []
    for a in ins:
        if a not in seen:
            seen.add(a)
            out.append(a)
    return _mk(ref_iscube, [(a,) for a in out])


def _cases_P095():
    import random
    rng = random.Random(95)
    ins = [
        {"a": "apple", "b": "banana"},
        {"a": "apple", "A": "banana", "B": "banana"},
        {"a": "apple", 8: "banana", "a": "apple"},
        {"Name": "John", "Age": "36", "City": "Houston"},
        {"STATE": "NC", "ZIP": "12345"},
        {"p": "pineapple", "b": "banana"},
        {"p": "pineapple", "A": "banana", "B": "banana"},
        {"p": "pineapple", 5: "banana", "a": "apple"},
        {"p": "pineapple", "5": "banana", "a": "apple"},
        {"fruit": "Orange", "taste": "Sweet"},
        {},
        {"A": 1}, {"a": 1}, {"Ab": 1}, {"aB": 1}, {1: "a"}, {1: "a", 2: "b"},
        {"a": 1, "b": 2, "C": 3}, {"A": 1, "B": 2, "c": 3}, {"a": 1, "b": 2, "c": 3, "d": 4},
        {"A": 1, "B": 2, "C": 3, "D": 4}, {"a": 1, "B": 2}, {"A": 1, "b": 2}, {"a": 1, 2: 3},
        {1: 2, "a": 3}, {"a": 1, "b": 2, "c": 3, "D": 4}, {"A": 1, "B": 2, "C": 3, "d": 4},
        {"5": 1}, {"a": 1, "5": 2}, {"A": 1, "5": 2}, {"5": 1, "a": 2}, {"5": 1, "A": 2},
        {"abc": 1, "def": 2, "ghi": 3}, {"ABC": 1, "DEF": 2, "GHI": 3}, {"abc": 1, "DEF": 2},
        {"Abc": 1, "def": 2}, {"abc": 1, "dEf": 2}, {"x": 1, "y": 2, "z": 3, "w": 4, "V": 5},
        {None: 1}, {"a": 1, None: 2}, {(1, 2): 3}, {"a": 1, 1.5: 2},
    ]
    low = ['apple', 'banana', 'cherry', 'date', 'elder', 'fig', 'grape', 'hazel', 'kiwi', 'lemon']
    keys_pool = low + [w.upper() for w in low] + [w.capitalize() for w in low]
    odd = ['5', '12', 7, 3.5, None]
    for _ in range(80):
        k = rng.randint(1, 6)
        mode = rng.choice(['low', 'up', 'mixed', 'mixed', 'odd'])
        d = {}
        for _ in range(k):
            if mode == 'low':
                key = rng.choice(low)
            elif mode == 'up':
                key = rng.choice(low).upper()
            elif mode == 'mixed':
                key = rng.choice(keys_pool)
            else:
                key = rng.choice(low + [w.upper() for w in low] + odd)
            d[key] = rng.randint(0, 9)
        ins.append(d)
    return _mk(ref_check_dict_case, [(d,) for d in ins])


def _cases_P107():
    ns = list(range(1, 61)) + [99, 100, 101, 111, 121, 122, 123, 150, 200, 252, 300, 500, 555,
                               777, 888, 998, 999, 1000]
    return _mk(ref_even_odd_palindrome, [(n,) for n in ns])


def _cases_P111():
    import random
    rng = random.Random(111)
    ins = ['', 'a', 'a b c', 'a b b a', 'a b c a b', 'b b b b a', 'a a a', 'a b', 'b a', 'z', 'z y x',
           'a a b', 'a b b', 'c b a', 'a b c d e f g', 'a a b b c', 'x x y y z z', 'q q q r r',
           'a b a b a b c', 'm n o p m n o p', 'h e l l o', 't e s t', 'r a c e c a r']
    for _ in range(100):
        alpha = 'abcdefghijklmnopqrstuvwxyz'[:rng.choice([2, 3, 4, 6, 26])]
        k = rng.randint(1, 18)
        ins.append(' '.join(rng.choice(alpha) for _ in range(k)))
    return _mk(ref_histogram, [(s,) for s in ins])


def _cases_P116():
    import random
    rng = random.Random(116)
    ins = [[], [1, 5, 2, 3, 4], [-2, -3, -4, -5, -6], [1, 0, 2, 3, 4], [0], [1], [3, 3, 3], [8, 4, 2, 1],
           [7, 6, 5, 4, 3, 2, 1, 0], [15, 8, 7, 3], [1, 1, 0, 0], [2, 2, 1], [-1, 1], [-1, -2, -3],
           [0, -1, 1, -2, 2], [-8, -7, 7, 8], [9, 17, 33, 5, 3, 6], [31, 16, 8, 24, 12],
           [1024, 1023, 512, 511], [255, 256, 257, 254], [100, 200, 300, 400, 500]]
    for _ in range(50):
        k = rng.randint(0, 15)
        ins.append([rng.randint(0, 100) for _ in range(k)])
    for _ in range(30):
        k = rng.randint(0, 15)
        ins.append([rng.randint(-40, 40) for _ in range(k)])
    for _ in range(10):
        k = rng.randint(1, 40)
        ins.append([rng.randint(0, 10 ** 6) for _ in range(k)])
    return _mk(ref_sort_array, [(l,) for l in ins])


def _cases_P121():
    import random
    rng = random.Random(121)
    ins = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [5], [4], [2, 3], [3, 2], [1, 1],
           [0], [-3], [-3, 4, -5], [2, 4, 6, 8], [1, 3, 5, 7, 9], [9, 9, 9, 9, 9, 9], [0, 1, 0, 1, 0],
           [7, 2, 7, 2, 7], [-1, -1, -1], [100, 99, 98, 97, 96], [11, 22, 33, 44, 55, 66, 77]]
    for _ in range(60):
        k = rng.randint(1, 15)
        ins.append([rng.randint(-50, 50) for _ in range(k)])
    for _ in range(10):
        k = rng.randint(1, 100)
        ins.append([rng.randint(-10 ** 6, 10 ** 6) for _ in range(k)])
    return _mk(ref_solution, [(l,) for l in ins])


def _cases_P125():
    import random
    rng = random.Random(125)
    ins = ['Hello world!', 'Hello,world!', 'abcdef', 'aaabb', 'aaaBb', '', 'abc', 'ABC', 'ABCDEF',
           'a,b,c', 'a b c', 'abc,def,ghi', '1,2,3', 'xyz', '12345', '!@#', 'a1b2c3d4', 'zzzz',
           'Hello ,Helaabc123lo? rld  !', 'hello  world', ' a', 'a ', 'a  ', '   ', '  hello  world  ',
           'a, b', 'one,two three', 'Hello, world', 'ab cd,ef', 'lorem ipsum dolor', 'Hello',
           'bdfhjlnprtvxz', 'acegikmoqsuwy', 'a', 'b', 'B', 'abcdefghijklmnopqrstuvwxyz',
           'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abc!def', 'hello,', 'Hello world,again,ok', 'x  y   z',
           'Hello!', 'Hello,World,Foo', 'aa,bb', 'a,b']
    ins = [s for s in ins if not (',' in s and ' ' not in s and
                                  (s.startswith(',') or s.endswith(',') or ',,' in s))]
    letters = 'abcdefghijklmnopqrstuvwxyzABCXYZ0123456789!?.'
    for _ in range(50):
        toks = [''.join(rng.choice(letters) for _ in range(rng.randint(1, 6)))
                for _ in range(rng.randint(1, 6))]
        mode = rng.choice(['sp', 'sp', 'sp2', 'comma', 'plain'])
        if mode == 'sp':
            s = ' '.join(toks)
        elif mode == 'sp2':
            s = ''.join(t + ' ' * rng.randint(1, 3) for t in toks)
            if rng.random() < 0.5:
                s = ' ' * rng.randint(1, 2) + s
            if len(toks) > 1 and rng.random() < 0.5:
                s = s.replace(' ', ',', 1)
        elif mode == 'comma':
            s = ','.join(toks)
        else:
            s = ''.join(toks)
        ins.append(s)
    for s in ins:
        if ' ' not in s and ',' in s:
            assert not (s.startswith(',') or s.endswith(',') or ',,' in s), s
        assert not any(c in s for c in '\t\n\r\x0b\x0c'), s
    return _mk(ref_split_words, [(s,) for s in ins])


def _cases_P131():
    ns = list(range(1, 101)) + [235, 2468, 13579, 24680, 123456789, 111111, 999999999, 1000000,
                                1000001, 86420, 97531, 246810, 357, 2222223, 4444449, 10 ** 12 + 1,
                                10 ** 12, 987654321, 55555, 77777777, 20406080, 8642097]
    return _mk(ref_digits, [(n,) for n in ns])


def _cases_P132():
    import random
    import itertools
    rng = random.Random(132)
    ins = ['[[]]', '[]]]]]]][[[[[]', '[][]', '[]', '[[][]]', '[[]][[', '[][][]', '[[[[]]]]',
           '[]]]]]]]]]]', '[][][[]]', '[[]', '[]]', '', '[[[[[[[[', ']]]]]]]]', '[', ']', '][',
           '[[][]', '[[]]]', ']][[]]', '[][[]', '[[]][]', '[[[]]]', '[[[]][]]', '[][][][]',
           '[[]][[]]', '[]][[]', '[]][]', '[][][', '][][][', '[]]]][[[]]', '[[][][]]']
    for n in range(1, 11):
        for t in itertools.product('[]', repeat=n):
            ins.append(''.join(t))
    for _ in range(80):
        k = rng.randint(11, 40)
        p = rng.choice([0.3, 0.5, 0.7])
        ins.append(''.join('[' if rng.random() < p else ']' for _ in range(k)))
    seen = set()
    out = []
    for s in ins:
        if s not in seen:
            seen.add(s)
            out.append(s)
    return _mk(ref_is_nested, [(s,) for s in out])


def _cases_P160():
    import random
    rng = random.Random(160)
    fixed = [(['+', '*', '-'], [2, 3, 4, 5]), (['**', '*', '+'], [2, 3, 4, 5]), (['+'], [1, 2]),
             (['-'], [5, 3]), (['-'], [3, 5]), (['*'], [4, 6]), (['//'], [7, 2]), (['**'], [2, 10]),
             (['**', '**'], [2, 3, 2]), (['//', '*'], [10, 3, 3]), (['-', '//'], [10, 9, 2]),
             (['+', '**', '*'], [1, 2, 3, 4]), (['*', '**'], [3, 2, 3]), (['-', '-', '-'], [10, 2, 3, 4]),
             (['//', '//'], [100, 3, 2]), (['+', '+'], [0, 0, 0]), (['**'], [0, 0]), (['**'], [5, 0]),
             (['*', '+', '*'], [2, 3, 4, 5]), (['-', '*'], [2, 3, 4]), (['+', '//'], [1, 8, 3]),
             (['**', '-', '**'], [2, 3, 2, 3]), (['-', '**'], [1, 2, 3]), (['*', '//', '+'], [7, 8, 3, 1]),
             (['-', '//', '-'], [2, 9, 2, 5]), (['+', '-', '*', '//', '**'], [2, 3, 4, 5, 6, 2])]
    ins = [(list(o), list(x)) for o, x in fixed]
    ops = ['+', '-', '*', '//', '**']
    tries = 0
    while len(ins) < 330 and tries < 5000:
        tries += 1
        n = rng.randint(2, 7)
        o = [rng.choice(ops) for _ in range(n - 1)]
        big = rng.random() < 0.3
        x = [rng.randint(0, 99 if big else 9) for _ in range(n)]
        i = 0
        while i < len(o):
            if o[i] == '**':
                j = i
                while j + 1 < len(o) and o[j + 1] == '**':
                    j += 1
                run = j - i + 1
                if run > 2:
                    o[i + 2] = '+'
                    j = i + 1
                    run = 2
                if run == 1:
                    x[i] = min(x[i], 12)
                    x[i + 1] = min(x[i + 1], 5)
                else:
                    for t in range(i, j + 2):
                        x[t] = min(x[t], 4)
                i = j + 1
            else:
                i += 1
        try:
            ref_do_algebra(o, x)
        except ZeroDivisionError:
            continue
        ins.append((o, x))
    cases = []
    for o, x in ins:
        try:
            cases.append(((o, x), ref_do_algebra(o, x)))
        except ZeroDivisionError:
            pass
    return cases


TASKS = {
    'P015': ('string_sequence', _cases_P015),
    'P019': ('sort_numbers', _cases_P019),
    'P028': ('concatenate', _cases_P028),
    'P035': ('max_element', _cases_P035),
    'P043': ('pairs_sum_to_zero', _cases_P043),
    'P047': ('median', _cases_P047),
    'P053': ('add', _cases_P053),
    'P055': ('fib', _cases_P055),
    'P064': ('vowels_count', _cases_P064),
    'P075': ('is_multiply_prime', _cases_P075),
    'P077': ('iscube', _cases_P077),
    'P095': ('check_dict_case', _cases_P095),
    'P107': ('even_odd_palindrome', _cases_P107),
    'P111': ('histogram', _cases_P111),
    'P116': ('sort_array', _cases_P116),
    'P121': ('solution', _cases_P121),
    'P125': ('split_words', _cases_P125),
    'P131': ('digits', _cases_P131),
    'P132': ('is_nested', _cases_P132),
    'P160': ('do_algebra', _cases_P160),
}


# --------------------------------------------------------------------------------------
# comparison
# --------------------------------------------------------------------------------------
def _norm(x):
    """numpy scalar -> python scalar (without importing numpy ourselves)."""
    try:
        if type(x).__module__ == 'numpy' and getattr(x, 'shape', None) == () and hasattr(x, 'item'):
            return x.item()
    except Exception:
        pass
    return x


def _same(exp, got):
    import math
    got = _norm(got)
    if isinstance(exp, (bool, int)):
        # bool/int/float are interchangeable when numerically equal (Python ``==``)
        return isinstance(got, (bool, int, float)) and got == exp
    if isinstance(exp, float):
        if not isinstance(got, (bool, int, float)):
            return False
        if got == exp:
            return True
        try:
            return math.isclose(got, exp, rel_tol=1e-9, abs_tol=1e-6)
        except Exception:
            return False
    if isinstance(exp, str):
        return isinstance(got, str) and got == exp
    if isinstance(exp, list):
        return (isinstance(got, list) and len(got) == len(exp)
                and all(_same(e, g) for e, g in zip(exp, got)))
    if isinstance(exp, tuple):
        return (isinstance(got, tuple) and len(got) == len(exp)
                and all(_same(e, g) for e, g in zip(exp, got)))
    if isinstance(exp, dict):
        if not isinstance(got, dict) or len(got) != len(exp):
            return False
        for k, v in exp.items():
            if k not in got or not _same(v, got[k]):
                return False
        return True
    return type(got) is type(exp) and got == exp


# --------------------------------------------------------------------------------------
# child process
# --------------------------------------------------------------------------------------
class _Timeout(BaseException):
    pass


def _child_main(task_id, src_path, res_path):
    import copy
    import signal
    import time

    def finish(verdict, reason=''):
        try:
            with open(res_path, 'w') as f:
                f.write(verdict + '\n' + reason + '\n')
        except BaseException:
            pass
        os._exit(0)

    try:
        t0 = time.monotonic()
        try:
            import resource
            resource.setrlimit(resource.RLIMIT_AS, (6 << 30, 6 << 30))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
            resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
        except Exception:
            pass
        dn = os.open(os.devnull, os.O_RDWR)
        for fd in (0, 1, 2):
            os.dup2(dn, fd)
        sys.stdin = open(os.devnull, 'r')
        sys.stdout = open(os.devnull, 'w')
        sys.stderr = open(os.devnull, 'w')

        state = {'n': 0}

        def on_alarm(signum, frame):
            # first expiry: raise inside the submission; if the submission swallowed it and is
            # still running 0.25 s later, give up hard
            state['n'] += 1
            if state['n'] == 1:
                raise _Timeout()
            finish('FAIL', 'timeout (exception swallowed by submission)')

        signal.signal(signal.SIGALRM, on_alarm)

        def arm(sec):
            state['n'] = 0
            signal.setitimer(signal.ITIMER_REAL, sec, 0.25)

        def disarm():
            signal.setitimer(signal.ITIMER_REAL, 0)

        fname, gen = TASKS[task_id]
        cases = gen()
        with open(src_path, 'rb') as f:
            src = f.read()

        ns = {'__name__': 'submission', '__doc__': None}
        arm(LOAD_LIMIT)
        try:
            exec(compile(src, 'submission.py', 'exec'), ns)
        except _Timeout:
            finish('FAIL', 'timeout while loading')
        except BaseException as e:
            finish('FAIL', 'load error: %r' % (e,))
        finally:
            disarm()

        fn = ns.get(fname)
        if not callable(fn):
            finish('FAIL', 'function %s not defined' % fname)

        for idx, (args, exp) in enumerate(cases):
            remaining = CHILD_BUDGET - (time.monotonic() - t0)
            if remaining <= 0.2:
                finish('FAIL', 'total time budget exceeded')
            a = copy.deepcopy(args)
            arm(min(PER_CALL_LIMIT, remaining))
            try:
                got = fn(*a)
            except _Timeout:
                finish('FAIL', 'timeout on case %d %r' % (idx, args))
            except BaseException as e:
                finish('FAIL', 'exception %r on case %d' % (e, idx))
            finally:
                disarm()
            try:
                ok = _same(exp, got)
            except BaseException:
                ok = False
            if not ok:
                finish('FAIL', 'wrong result on case %d' % idx)
        finish('PASS')
    except BaseException as e:      # grader-internal problem or something nasty: never PASS
        finish('FAIL', 'internal: %r' % (e,))


# --------------------------------------------------------------------------------------
# public entry point
# --------------------------------------------------------------------------------------
def verify(task_id, code):
    tmp = None
    proc = None
    try:
        if not isinstance(task_id, str) or task_id not in TASKS or not isinstance(code, str):
            return "FAIL"
        import shutil
        import signal
        import subprocess
        import tempfile

        try:
            tmp = tempfile.mkdtemp(prefix='hv_grade_')
        except Exception:
            tmp = tempfile.mkdtemp(prefix='hv_grade_', dir=os.path.dirname(_THIS))
        work = os.path.join(tmp, 'work')
        os.mkdir(work)
        src = os.path.join(tmp, 'src.py')
        res = os.path.join(tmp, 'res.txt')
        with open(src, 'wb') as f:
            f.write(code.encode('utf-8', 'surrogatepass'))
        env = {
            'PATH': os.environ.get('PATH', '/usr/bin:/bin'),
            'HOME': work,
            'TMPDIR': work,
            'LANG': 'C.UTF-8',
            'OMP_NUM_THREADS': '1',
            'OPENBLAS_NUM_THREADS': '1',
            'MKL_NUM_THREADS': '1',
        }
        exe = sys.executable or 'python3'
        proc = subprocess.Popen(
            [exe, '-I', _THIS, '--child', task_id, src, res],
            cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)
        try:
            proc.wait(timeout=PARENT_TIMEOUT)
        except subprocess.TimeoutExpired:
            return "FAIL"
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
        try:
            with open(res, 'r') as f:
                first = f.readline().strip()
        except Exception:
            return "FAIL"
        return "PASS" if first == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"
    finally:
        try:
            if proc is not None and proc.poll() is None:
                proc.kill()
        except BaseException:
            pass
        try:
            if tmp:
                import shutil
                shutil.rmtree(tmp, ignore_errors=True)
        except BaseException:
            pass


def _verify_detail(task_id, code):
    """Debug helper: like verify() but returns (verdict, reason)."""
    import subprocess
    import tempfile
    import shutil
    tmp = tempfile.mkdtemp(prefix='hv_dbg_')
    try:
        work = os.path.join(tmp, 'work')
        os.mkdir(work)
        src = os.path.join(tmp, 'src.py')
        res = os.path.join(tmp, 'res.txt')
        with open(src, 'wb') as f:
            f.write(code.encode('utf-8', 'surrogatepass'))
        try:
            subprocess.run([sys.executable, '-I', _THIS, '--child', task_id, src, res], cwd=work,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=PARENT_TIMEOUT)
        except subprocess.TimeoutExpired:
            return 'FAIL', 'parent timeout'
        try:
            with open(res) as f:
                lines = f.read().split('\n')
            return lines[0], lines[1] if len(lines) > 1 else ''
        except Exception:
            return 'FAIL', 'no result file'
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__' and len(sys.argv) >= 5 and sys.argv[1] == '--child':
    _child_main(sys.argv[2], sys.argv[3], sys.argv[4])
