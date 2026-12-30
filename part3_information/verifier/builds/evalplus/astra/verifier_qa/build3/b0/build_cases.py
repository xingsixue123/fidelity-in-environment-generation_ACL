"""Rebuild the committed fixed tests using only the supplied task statements."""

import itertools
import json
import math
from pathlib import Path
import random
import re
import string


PLANETS = ('Mercury', 'Venus', 'Earth', 'Mars', 'Jupiter', 'Saturn', 'Uranus', 'Neptune')
VOWELS = 'aeiouAEIOU'


def oracle(task, *args):
    if task == 'P001':
        result, group, depth = [], '', 0
        for char in args[0]:
            if char == ' ':
                continue
            group += char
            depth += 1 if char == '(' else -1
            if depth == 0:
                result.append(group)
                group = ''
        return result
    if task == 'P003':
        return any(total < 0 for total in itertools.accumulate(args[0]))
    if task == 'P021':
        values = args[0]
        low, high = min(values), max(values)
        return [(value - low) / (high - low) for value in values]
    if task == 'P044':
        number, base = args
        digits = []
        while number:
            number, digit = divmod(number, base)
            digits.append(str(digit))
        return ''.join(reversed(digits)) or '0'
    if task == 'P045':
        return args[0] * args[1] / 2
    if task == 'P049':
        return pow(2, *args)
    if task == 'P051':
        return ''.join(c for c in args[0] if c not in VOWELS)
    if task == 'P068':
        candidates = [(v, i) for i, v in enumerate(args[0]) if v % 2 == 0]
        return list(min(candidates)) if candidates else []
    if task == 'P079':
        return 'db' + format(args[0], 'b') + 'db'
    if task == 'P087':
        return [(i, j) for i, row in enumerate(args[0])
                for j in range(len(row) - 1, -1, -1) if row[j] == args[1]]
    if task == 'P091':
        return sum(s.strip().startswith('I ') for s in re.split('[.!?]', args[0]))
    if task == 'P097':
        return (abs(args[0]) % 10) * (abs(args[1]) % 10)
    if task == 'P108':
        count = 0
        for value in args[0]:
            digits = [int(c) for c in str(abs(value))]
            total = sum(digits) if value >= 0 else sum(digits[1:]) - digits[0]
            count += total > 0
        return count
    if task == 'P117':
        return [word for word in args[0].split()
                if sum(c not in VOWELS for c in word) == args[1]]
    if task == 'P122':
        return sum(value for value in args[0][:args[1]] if abs(value) < 100)
    if task == 'P129':
        # Dynamic programming over all starting cells, independent of the
        # simpler alternating-1-and-smallest-neighbor implementation.
        grid, length = args
        size = len(grid)
        best = {(r, c): [grid[r][c]] for r in range(size) for c in range(size)}
        for _ in range(length - 1):
            best = {(r, c): [grid[r][c]] + min(
                best[nr, nc] for nr, nc in ((r-1, c), (r+1, c), (r, c-1), (r, c+1))
                if 0 <= nr < size and 0 <= nc < size)
                for r in range(size) for c in range(size)}
        return min(best.values())
    if task == 'P140':
        return re.sub(' +', lambda m: '_' * len(m[0]) if len(m[0]) <= 2 else '-', args[0])
    if task == 'P142':
        return sum(value ** (2 if i % 3 == 0 else 3 if i % 4 == 0 else 1)
                   for i, value in enumerate(args[0]))
    if task == 'P148':
        if any(p not in PLANETS for p in args):
            return ()
        first, last = sorted(PLANETS.index(p) for p in args)
        return PLANETS[first + 1:last]
    if task == 'P150':
        n, x, y = args
        prime = n >= 2 and all(n % d for d in range(2, math.isqrt(n) + 1))
        return x if prime else y
    raise KeyError(task)


def encode(value):
    if isinstance(value, (list, tuple)):
        return ['list' if isinstance(value, list) else 'tuple', [encode(v) for v in value]]
    return ['atom', value]


def make_cases():
    cases, seen = {}, {}
    rng = random.Random(20261210)

    def add(task, *args):
        key = json.dumps(args, ensure_ascii=True)
        if key in seen.setdefault(task, set()):
            return
        seen[task].add(key)
        cases.setdefault(task, []).append({'args': args, 'expected': encode(oracle(task, *args))})

    for text in ['', '()', '( ) (( )) (( )( ))', ' () ', '()()()',
                 '(' * 18 + ')' * 18, '()' * 70, '((())())(())(()(()))']:
        add('P001', text)
    for _ in range(65):
        groups = []
        for _ in range(rng.randint(1, 8)):
            pairs = rng.randint(1, 16)
            opened = closed = 0
            group = ''
            while closed < pairs:
                if opened < pairs and (opened == closed or rng.randrange(2)):
                    group += '('; opened += 1
                else:
                    group += ')'; closed += 1
            groups.append(group)
        spaced = ''.join(c + ' ' * rng.randrange(3) for c in ''.join(groups))
        add('P001', (' ' * rng.randrange(3) + spaced)[:650] if len(spaced) <= 648 else ''.join(groups))

    for values in [[], [0], [1, 2, 3], [1, 2, -4, 5], [-1, 1], [1, -1],
                   [0, 0, 0], [10, -11, 100], [10**9, -10**9],
                   [10**9, -10**9 - 0, -1, 10**9]]:
        add('P003', values)
    for length in range(1, 6):
        for values in itertools.product((-1, 0, 1), repeat=length):
            add('P003', list(values))
    for _ in range(65):
        values = [rng.randint(-10**9, 10**9) for _ in range(rng.randint(1, 70))]
        add('P003', values)
        balance = 0
        adjusted = []
        for value in values:
            value = max(value, -balance)
            adjusted.append(value); balance += value
        add('P003', adjusted)

    for values in [[1., 2., 3., 4., 5.], [2., 1.], [-4., -2., -3.],
                   [5., 5., 9., 5., 7., 9.], [0., 1.], [-1., 0., 1.],
                   [0.1, 0.2, 0.3], [1e-9, 2e-9, 4e-9],
                   [1e9, 1e9 + 1, 1e9 + 2], [0., 0., 1., 1.],
                   [-1e6, 1e6, 0., 1.], [100., 200., 150.]]:
        add('P021', values)
    for _ in range(80):
        values = [rng.randint(-10000, 10000) / 8 for _ in range(rng.randint(2, 70))]
        if min(values) != max(values):
            add('P021', values)

    for base in range(2, 10):
        for number in sorted({0, 1, base-1, base, base+1, base**2-1, base**2,
                              base**2+1, base**7-1, base**7, base**7+1, 8, 7, 987654321}):
            add('P044', number, base)
        for _ in range(15):
            add('P044', rng.randrange(10**12), base)

    for a, h in [(5, 3), (1, 1), (2, 5), (3, 2), (0, 5), (5, 0), (0, 0),
                 (0.1, 0.3), (2.5, 3.5), (1e-4, 1e-3), (10000, 10000)]:
        add('P045', a, h)
    for _ in range(60):
        add('P045', rng.randint(0, 10000) / 16, rng.randint(0, 10000) / 16)

    for n, p in [(3, 5), (1101, 101), (0, 101), (3, 11), (100, 101),
                 (0, 1), (1, 1), (1048576, 1), (1048576, 1048573),
                 (1048575, 1048576), (1000003, 1000000)]:
        add('P049', n, p)
    for p in [1, 2, 3, 4, 6, 8, 9, 10, 12, 15, 16, 25, 64, 97, 100, 1024]:
        for n in [0, 1, 2, 7, 16, 31, 100]:
            add('P049', n, p)
    for _ in range(25):
        add('P049', rng.randrange(10000), rng.randint(1, 1048576))

    for text in ['', 'abcdef\nghijklm', 'abcdef', 'aaaaa', 'aaBAA', 'zbcd',
                 'ybcd', 'yY', VOWELS, 'a\te\ni\ro u', ' Hello WORLD! 123 ',
                 'rhythms SKY', '\t\n\r', 'A' * 650]:
        add('P051', text)
    alphabet = string.ascii_letters + string.digits + ' .,!?-_\t\n\r'
    for _ in range(70):
        add('P051', ''.join(rng.choice(alphabet) for _ in range(rng.randrange(651))))

    for values in [[], [4, 2, 3], [1, 2, 3], [5, 0, 3, 0, 4, 2], [1, 3, 5],
                   [0], [2], [7], [8, 2, 2], [3, 2, 1], [0, 0], [5, 4, 4, 2, 2]]:
        add('P068', values)
    for _ in range(90):
        add('P068', [rng.randrange(25) for _ in range(rng.randrange(71))])
    add('P068', [1] * 69 + [2])
    add('P068', [3] * 70)

    for number in range(33):
        add('P079', number)
    for exponent in [6, 7, 8, 15, 31, 32, 53, 64, 80, 100]:
        for offset in [-1, 0, 1]:
            add('P079', 2**exponent + offset)
    for _ in range(50):
        add('P079', rng.randrange(10**31 + 1))

    for grid, x in [([], 1), ([[], [1], [1, 2, 3]], 3),
                    ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
                    ([[], [], []], 0), ([[2, 2, 2], [], [2, 2]], 2),
                    ([[0, -1], [-1], []], -1), ([[1, 2], [3]], 99),
                    ([[0] * 14 for _ in range(8)], 0)]:
        add('P087', grid, x)
    for _ in range(90):
        grid = [[rng.randint(-3, 3) for _ in range(rng.randrange(15))]
                for _ in range(rng.randrange(9))]
        add('P087', grid, rng.randint(-3, 4))

    sentences = ['', 'I', ' I ', 'I am here', '  I am here', 'i am here',
                 'I  agree', 'It is fine', 'Ice melts', 'II agree', 'You and I agree',
                 'Hello world', ' I will return ', 'I?I!I.', 'Hi.I am here',
                 'The sky is blue. The sun is shining. I love this weather',
                 'I am.I go?I stay!I end', '...!? I agree', '   ',
                 'I . I ! I ? i am here', 'I am here...I am there?!I am away']
    for text in sentences:
        add('P091', text)
    fragments = ['I', 'I agree', 'I  agree', 'i agree', 'It is fine', 'Hello',
                 'Someone said I agree', '', 'Ice melts']
    for _ in range(100):
        text = ''.join(' ' * rng.randrange(3) + rng.choice(fragments) +
                       ' ' * rng.randrange(3) + rng.choice(['.', '!', '?', '?!', '...'])
                       for _ in range(rng.randint(1, 15)))
        add('P091', text)

    for a, b in [(148, 412), (19, 28), (2020, 1851), (14, -15), (-13, 4),
                 (-13, -14), (0, -999), (10**10, -10**10)]:
        add('P097', a, b)
    for a in range(-9, 10):
        for b in range(-9, 10):
            add('P097', a, b)
    for _ in range(100):
        add('P097', rng.randint(-10**10, 10**10), rng.randint(-10**10, 10**10))

    for values in [[], [-1, 11, -11], [1, 1, 2], [0], [-9, -1, 0],
                   [-123], [-10, -11, -12, -19], [-90, -900, -909, -999],
                   [-1001, -1002, -2002, -2003],
                   [10**85, -10**85, -(10**85 + 1), -(10**85 + 2)],
                   [-int('9' * 85), int('9' * 85)]]:
        add('P108', values)
    for value in range(-150, 31):
        add('P108', [value])
    for _ in range(80):
        values = [rng.randint(-10000, 10000) for _ in range(rng.randrange(71))]
        add('P108', values)

    for text, n in [('Mary had a little lamb', 4), ('Mary had a little lamb', 3),
                    ('simple white space', 2), ('Hello world', 4), ('Uncle sam', 3),
                    ('', 0), ('', 3), ('   ', 0), ('a', 0), ('AEIOU a E y Y', 0),
                    ('AEIOU a E y Y', 1), ('  Hello   world  ', 3),
                    ('sky SKY rhythms', 3), ('a a a b b', 0), ('abc', 9)]:
        add('P117', text, n)
    for _ in range(85):
        words = [''.join(rng.choice(string.ascii_letters) for _ in range(rng.randint(1, 14)))
                 for _ in range(rng.randint(1, 35))]
        text = ' ' * rng.randrange(3) + (' ' * rng.randint(1, 3)).join(words) + ' ' * rng.randrange(3)
        add('P117', text, rng.randrange(16))

    for values, k in [([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), ([-45], 1),
                      ([-99, -100, -10, -9, 0, 9, 10, 99, 100], 9),
                      ([100, 99], 1), ([0], 1), ([1000], 1), ([-99, 20, 80], 1)]:
        add('P122', values, k)
    for value in range(-105, 106):
        add('P122', [value, 500, 99], 1)
    boundary = [-1000, -101, -100, -99, -45, -10, -9, 0, 9, 10, 45, 99, 100, 101, 1000]
    for _ in range(90):
        values = [rng.choice(boundary) for _ in range(rng.randint(1, 70))]
        add('P122', values, rng.randint(1, len(values)))

    add('P129', [[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3)
    add('P129', [[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1)
    for values in itertools.permutations(range(1, 5)):
        for k in [1, 2, 3, 6, 25]:
            add('P129', [list(values[:2]), list(values[2:])], k)
    for size in [3, 4, 5]:
        # Place 1 in every possible cell, including all corners and edges.
        for position in range(size * size):
            values = list(range(2, size * size + 1)); rng.shuffle(values)
            values.insert(position, 1)
            grid = [values[i:i+size] for i in range(0, len(values), size)]
            for k in [2, rng.randint(3, 24), 25]:
                add('P129', grid, k)

    for text in ['', 'Example', 'Example 1', ' Example 2', ' Example   3',
                 ' ', '  ', '   ', '    ', 'a  b', 'a   b', 'a    b',
                 ' a  b   c    ', 'a\tb\nc', '中  文   字', '_ -  __   --',
                 ' \t  \n   中文 ', ' ' * 650]:
        add('P140', text)
    for _ in range(85):
        add('P140', ''.join(rng.choice(['a', 'B', '中', '文', '_', '-', '\t', '\n'])
                           + ' ' * rng.randrange(7) for _ in range(rng.randint(1, 70))))

    for values in [[], [1, 2, 3], [-1, -5, 2, -1, -5], [2], [-2], [0] * 70,
                   list(range(1, 26)), [-3] * 70, [3000000000] * 70,
                   [-2999999999] * 17]:
        add('P142', values)
    for index in [0, 1, 3, 4, 8, 12, 16, 24, 36, 48, 64, 69]:
        for value in [-2999999999, -3, 2, 2999999999]:
            values = [0] * (index + 1); values[index] = value
            add('P142', values)
    for _ in range(90):
        add('P142', [rng.randint(-50, 50) for _ in range(rng.randrange(71))])

    for a in PLANETS:
        for b in PLANETS:
            add('P148', a, b)
    for invalid in ['', 'Pluto', 'Sun', 'Moon', 'Mercurry', 'Neptun', 'Eart', 'Vulcan']:
        for planet in ['Mercury', 'Earth', 'Neptune', invalid]:
            add('P148', invalid, planet); add('P148', planet, invalid)

    for n in list(range(-101, 151)) + [169, 221, 289, 341, 561, 997, 1024, 1729,
                                      2401, 4096, 5041, 6241, 7901, 7907, 7919, 7920, 7921]:
        add('P150', n, rng.randint(1, 10**9), rng.randint(-10**9, 0))
    for n in [2, 3, 4, 7, 15, -1, 0, 1]:
        for x, y in [(0, 1), (1, 0), (-7, -19), (10**20, -10**20), (3, 3)]:
            add('P150', n, x, y)
    add('P150', 7, 34, 12); add('P150', 15, 8, 5)
    return cases


if __name__ == '__main__':
    cases = make_cases()
    target = Path(__file__).resolve().parent / 'cases.json'
    target.write_text(json.dumps(cases, ensure_ascii=True, separators=(',', ':')) + '\n', encoding='utf-8')
    print(json.dumps({task: len(rows) for task, rows in cases.items()}, indent=2))
    print('Total:', sum(map(len, cases.values())))
