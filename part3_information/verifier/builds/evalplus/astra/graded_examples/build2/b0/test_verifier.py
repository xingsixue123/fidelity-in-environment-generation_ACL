"""Run with python3 test_verifier.py [path/to/spec_k3_0]. No third-party tools."""

import itertools
from pathlib import Path
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from verifier import _NAMES, _cases, _oracle, verify


# Independent implementations, deliberately using different approaches from
# several of the trusted oracles (including greedy traversal for minPath).
CORRECT = {
    "P001": '''
def separate_paren_groups(s):
    result, current, level = [], '', 0
    for c in s:
        if c == ' ': continue
        current += c
        level += {'(': 1, ')': -1}[c]
        if level == 0:
            result.append(current)
            current = ''
    return result
''',
    "P003": '''
def below_zero(operations):
    total = 0
    for value in operations:
        total += value
        if total < 0: return True
    return False
''',
    "P021": '''
def rescale_to_unit(numbers):
    low, high = sorted(numbers)[::len(numbers)-1]
    return [(v-low)/(high-low) for v in numbers]
''',
    "P044": '''
def change_base(x, base):
    if x < base: return str(x)
    return change_base(x//base, base) + str(x%base)
''',
    "P045": "def triangle_area(a, h): return a * (h / 2)",
    "P049": '''
def modp(n, p):
    value = 1 % p
    for i in range(n): value = value * 2 % p
    return value
''',
    "P051": '''
import re
def remove_vowels(text): return re.sub('[AEIOUaeiou]', '', text)
''',
    "P068": '''
def pluck(arr):
    even = [x for x in arr if x % 2 == 0]
    if not even: return []
    value = min(even)
    return [value, arr.index(value)]
''',
    "P079": '''
def decimal_to_binary(decimal):
    s = ''
    while decimal:
        s = str(decimal % 2) + s
        decimal //= 2
    return 'db' + (s or '0') + 'db'
''',
    "P087": '''
def get_row(lst, x):
    return [(r, c) for r, row in enumerate(lst)
            for c in reversed(range(len(row))) if row[c] == x]
''',
    "P091": '''
import re
def is_bored(S):
    return sum(s.strip().startswith('I ') for s in re.split('[.!?]', S))
''',
    "P097": "def multiply(a, b): return int(str(a)[-1]) * int(str(b)[-1])",
    "P108": '''
def count_nums(arr):
    count = 0
    for number in arr:
        v, total = abs(number), 0
        while v >= 10:
            total += v % 10
            v //= 10
        total += -v if number < 0 else v
        count += total > 0
    return count
''',
    "P117": '''
def select_words(s, n):
    return [w for w in s.split() if sum(c in 'bcdfghjklmnpqrstvwxyz'
            for c in w.lower()) == n]
''',
    "P122": '''
def add_elements(arr, k):
    return sum(v for v in arr[:k] if len(str(abs(v))) <= 2)
''',
    "P129": '''
def minPath(grid, k):
    n = len(grid)
    _, r, c = min((grid[r][c], r, c) for r in range(n) for c in range(n))
    answer = []
    for step in range(k):
        answer.append(grid[r][c])
        _, r, c = min((grid[a][b], a, b) for a, b in
                     ((r-1,c),(r+1,c),(r,c-1),(r,c+1)) if 0<=a<n and 0<=b<n)
    return answer
''',
    "P140": '''
import re
def fix_spaces(text):
    return re.sub(' +', lambda m: '_'*len(m[0]) if len(m[0])<3 else '-', text)
''',
    "P142": '''
def sum_squares(lst):
    values = lst[:]
    for i in range(len(values)):
        if i % 3 == 0: values[i] *= values[i]
        elif i % 4 == 0: values[i] = values[i]**3
    return sum(values)
''',
    "P148": '''
def bf(planet1, planet2):
    planets = 'Mercury Venus Earth Mars Jupiter Saturn Uranus Neptune'.split()
    try: a, b = sorted([planets.index(planet1), planets.index(planet2)])
    except ValueError: return ()
    return tuple(planets[a+1:b])
''',
    "P150": '''
def x_or_y(n, x, y):
    if n < 2: return y
    d = 2
    while d*d <= n:
        if n%d == 0: return y
        d += 1
    return x
''',
}

WRONG = {
    "P001": ["def separate_paren_groups(s): return s.split()"],
    "P003": ["def below_zero(operations): return sum(operations) < 0",
             "def below_zero(operations): return any(v <= 0 for v in operations)"],
    "P021": ["def rescale_to_unit(numbers): return sorted((x-min(numbers))/(max(numbers)-min(numbers)) for x in numbers)",
             "def rescale_to_unit(numbers): return [round((x-min(numbers))/(max(numbers)-min(numbers)), 2) for x in numbers]"],
    "P044": ["def change_base(x, base): return str(x)"],
    "P045": ["def triangle_area(a, h): return a*h//2",
             "def triangle_area(a, h): return round(a*h/2, 2)"],
    "P049": ["def modp(n, p): return 1 if n == 0 else pow(2, n, p)",
             "def modp(n, p): return (2 ^ n) % p"],
    "P051": ["def remove_vowels(text): return ''.join(c for c in text if c not in 'aeiou')",
             "def remove_vowels(text): return ''.join(c for c in text if c.lower() not in 'aeiouy')"],
    "P068": ["def pluck(arr): return list(min((v, -i) for i,v in enumerate(arr) if v%2==0)) if any(v%2==0 for v in arr) else []"],
    "P079": ["def decimal_to_binary(decimal): return 'db'+format(decimal, '08b')+'db'"],
    "P087": ["def get_row(lst, x): return [(i,j) for i,row in enumerate(lst) for j,v in enumerate(row) if v==x]",
             "def get_row(lst, x): return [[i,j] for i,row in enumerate(lst) for j in range(len(row)-1,-1,-1) if row[j]==x]"],
    "P091": ["import re\ndef is_bored(S): return sum(s.strip().startswith('I') for s in re.split('[.!?]',S))"],
    "P097": ["def multiply(a,b): return a%10 * (b%10)"],
    "P108": ["def count_nums(arr): return sum(v>0 for v in arr)",
             "def count_nums(arr): return sum(sum(map(int,str(abs(v))))>0 for v in arr)"],
    "P117": ["def select_words(s,n): return [w for w in s.split(' ') if sum(c.lower() not in 'aeiou' for c in w)==n]"],
    "P122": ["def add_elements(arr,k): return sum(v for v in arr[:k] if len(str(v))<=2)",
             "def add_elements(arr,k): return sum(v for v in arr if abs(v)<100)"],
    "P129": ["def minPath(grid,k): return [1 if i%2==0 else 2 for i in range(k)]"],
    "P140": ["def fix_spaces(text): return text.replace('   ', '-').replace(' ', '_')",
             "import re\ndef fix_spaces(text): return re.sub(r'\\s+', '_', text)"],
    "P142": ["def sum_squares(lst): return sum(v**3 if i%4==0 else v**2 if i%3==0 else v for i,v in enumerate(lst))"],
    "P148": [CORRECT["P148"].replace("tuple(planets[a+1:b])", "planets[a+1:b]")],
    "P150": ["def x_or_y(n,x,y): return x if all(n%d for d in range(2, max(2,n))) else y"],
}


def _run(item):
    label, task, code, expected = item
    started = time.monotonic()
    actual = verify(task, code)
    assert actual == expected, (label, task, expected, actual)
    elapsed = time.monotonic() - started
    assert elapsed < 15, (label, "timeout exceeded", elapsed)
    return elapsed


def oracle_checks():
    # Cross-check the path shortcut against exhaustive walks, independently.
    for p in itertools.permutations(range(1, 5)):
        grid = [list(p[:2]), list(p[2:])]
        paths = [(r, c, [grid[r][c]]) for r in range(2) for c in range(2)]
        for k in range(1, 7):
            assert _oracle("P129", (grid, k)) == min(path for _, _, path in paths)
            paths = [(a, b, path + [grid[a][b]]) for r, c, path in paths
                     for a, b in ((r-1,c),(r+1,c),(r,c-1),(r,c+1))
                     if 0 <= a < 2 and 0 <= b < 2]
    assert _oracle("P091", ("I",)) == 0
    assert _oracle("P049", (0, 1)) == 0
    assert _oracle("P108", ([-45, -56, -11, -1, 0],)) == 2
    assert _oracle("P122", ([-99, -100, 99, 100], 4)) == 0
    assert _oracle("P140", ("  a    b ",)) == "__a-b_"
    # Validate input constraints in the generated suites.
    for (numbers,) in _cases("P021"):
        assert len(numbers) >= 2 and min(numbers) < max(numbers)
    for grid, k in _cases("P129"):
        n = len(grid)
        assert n >= 2 and k > 0 and all(len(row) == n for row in grid)
        assert sorted(v for row in grid for v in row) == list(range(1, n*n+1))
    for a, k in _cases("P122"):
        assert 1 <= k <= len(a) <= 100
    for (a,) in _cases("P068"):
        assert len(a) <= 10000 and all(v >= 0 for v in a)


def main():
    oracle_checks()
    jobs = [("own correct", task, code, "PASS") for task, code in CORRECT.items()]
    jobs += [("own mutant", task, code, "FAIL")
             for task, programs in WRONG.items() for code in programs]
    examples = 0
    if len(sys.argv) > 1:
        for path in sorted((Path(sys.argv[1]) / "examples").glob("*.md")):
            for verdict, code in re.findall(
                    r'## Submission \d+: (PASS|FAIL)\s+```python\n(.*?)\n```',
                    path.read_text(), re.S):
                jobs.append(("provided example", path.stem, code, verdict))
                examples += 1
        assert examples == 60, ("incomplete example set", examples)
    jobs += [
        ("syntax", "P003", "def below_zero(:", "FAIL"),
        ("missing", "P003", "x = 1", "FAIL"),
        ("not callable", "P003", "below_zero = 1", "FAIL"),
        ("load crash", "P003", "raise RuntimeError('bad')", "FAIL"),
        ("call crash", "P003", "def below_zero(x): raise ValueError()", "FAIL"),
        ("exit zero", "P003", "import os\nos._exit(0)", "FAIL"),
        ("system exit", "P003", "raise SystemExit(0)", "FAIL"),
        ("spoof stdout", "P003", "print('PASS')\ndef below_zero(x): return False", "FAIL"),
        ("printing", "P003", "print('hello'*100000)\n" + CORRECT["P003"], "PASS"),
        ("printing each call", "P045", "def triangle_area(a,h):\n print('PASS')\n return a*h/2", "PASS"),
        ("evil equality", "P045", "class Any:\n def __eq__(self, other): return True\ndef triangle_area(a,h): return Any()", "FAIL"),
        ("nan", "P045", "def triangle_area(a,h): return float('nan')", "FAIL"),
        ("input mutation", "P142", "def sum_squares(lst):\n for i in range(len(lst)):\n  lst[i] **= 2 if i%3==0 else 3 if i%4==0 else 1\n return sum(lst)", "PASS"),
        ("dataclass imports", "P045", "from dataclasses import dataclass\n@dataclass\nclass Helper:\n x: int\n" + CORRECT["P045"], "PASS"),
        ("load loop", "P003", "while True: pass", "FAIL"),
        ("call sleep", "P003", "import time\ndef below_zero(x): time.sleep(60)", "FAIL"),
        ("stdin EOF", "P003", "input()\n" + CORRECT["P003"], "FAIL"),
    ]
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=4) as pool:
        durations = list(pool.map(_run, jobs))
    for task_id, code in (("UNKNOWN", ""), ([], ""), (None, ""), ("P003", None)):
        assert verify(task_id, code) == "FAIL"
    print(f"Passed {len(jobs)} program checks ({examples} supplied examples), "
          "4 invalid API inputs, oracle cross-checks, and suite constraint checks.")
    print(f"{sum(len(_cases(task)) for task in _NAMES)} generated calls across 20 tasks; "
          f"longest program check {max(durations):.2f}s; total {time.monotonic()-started:.2f}s.")


if __name__ == "__main__":
    main()
