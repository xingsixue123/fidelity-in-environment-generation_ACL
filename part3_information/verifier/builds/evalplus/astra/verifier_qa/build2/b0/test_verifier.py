"""Local regression checks: python3 test_verifier.py (no extra packages needed)."""

import importlib.util
import itertools
import json
import time

import verifier


# Written independently of the grader's oracles; also used to check every
# expected answer directly before checking the process transport.
CORRECT = {
    "P001": '''
def separate_paren_groups(paren_string):
    result, current, depth = [], '', 0
    for char in paren_string:
        if char == ' ':
            continue
        current += char
        depth += (1 if char == '(' else -1)
        if depth == 0:
            result.append(current)
            current = ''
    return result
''',
    "P003": '''
def below_zero(operations):
    balance = 0
    for operation in operations:
        balance += operation
        if balance < 0:
            return True
    return False
''',
    "P021": '''
def rescale_to_unit(numbers):
    lower = sorted(numbers)[0]
    width = sorted(numbers)[-1] - lower
    return [(number - lower) / width for number in numbers]
''',
    "P044": '''
def change_base(x, base):
    if x < base:
        return str(x)
    return change_base(x // base, base) + str(x % base)
''',
    "P045": '''
def triangle_area(a, h):
    return a / 2 * h
''',
    "P049": '''
def modp(n, p):
    result = 1 % p
    factor = 2 % p
    while n:
        if n & 1:
            result = result * factor % p
        factor = factor * factor % p
        n //= 2
    return result
''',
    "P051": '''
def remove_vowels(text):
    return text.translate(str.maketrans('', '', 'aAeEiIoOuU'))
''',
    "P068": '''
def pluck(arr):
    evens = [x for x in arr if not x % 2]
    if not evens:
        return []
    value = min(evens)
    return [value, arr.index(value)]
''',
    "P079": '''
def decimal_to_binary(decimal):
    if not decimal:
        bits = '0'
    else:
        bits = ''
        while decimal:
            bits = str(decimal % 2) + bits
            decimal //= 2
    return 'db' + bits + 'db'
''',
    "P087": '''
def get_row(lst, x):
    coordinates = []
    for r, row in enumerate(lst):
        for c, value in enumerate(row):
            if value == x:
                coordinates.append((r, c))
    return sorted(coordinates, key=lambda point: (point[0], -point[1]))
''',
    "P091": '''
def is_bored(S):
    for punctuation in '!?':
        S = S.replace(punctuation, '.')
    return sum(sentence.strip().startswith('I ') for sentence in S.split('.'))
''',
    "P097": '''
def multiply(a, b):
    return int(str(a)[-1]) * int(str(b)[-1])
''',
    "P108": '''
def count_nums(arr):
    count = 0
    for number in arr:
        digits = str(abs(number))
        score = sum(map(int, digits))
        if number < 0:
            score -= 2 * int(digits[0])
        if score > 0:
            count += 1
    return count
''',
    "P117": '''
def select_words(s, n):
    alphabet = set('bcdfghjklmnpqrstvwxyz')
    return [w for w in s.split() if sum(c.lower() in alphabet for c in w) == n]
''',
    "P122": '''
def add_elements(arr, k):
    return sum(arr[i] for i in range(k) if -99 <= arr[i] <= 99)
''',
    "P129": '''
def minPath(grid, k):
    size = len(grid)
    for r in range(size):
        for c in range(size):
            if grid[r][c] == 1:
                neighbors = []
                for dr, dc in ((1,0), (-1,0), (0,1), (0,-1)):
                    rr, cc = r+dr, c+dc
                    if 0 <= rr < size and 0 <= cc < size:
                        neighbors.append(grid[rr][cc])
                smallest = min(neighbors)
                return [1 if i % 2 == 0 else smallest for i in range(k)]
''',
    "P140": '''
def fix_spaces(text):
    out = ''
    i = 0
    while i < len(text):
        if text[i] != ' ':
            out += text[i]
            i += 1
        else:
            end = i
            while end < len(text) and text[end] == ' ':
                end += 1
            out += '-' if end - i > 2 else '_' * (end - i)
            i = end
    return out
''',
    "P142": '''
def sum_squares(lst):
    changed = list(lst)
    for i in range(len(changed)):
        if i % 4 == 0:
            changed[i] = lst[i] ** 3
        if i % 3 == 0:
            changed[i] = lst[i] ** 2
    return sum(changed)
''',
    "P148": '''
def bf(planet1, planet2):
    planets = 'Mercury Venus Earth Mars Jupiter Saturn Uranus Neptune'.split()
    if planet1 not in planets or planet2 not in planets:
        return ()
    a, b = planets.index(planet1), planets.index(planet2)
    if a > b:
        a, b = b, a
    return tuple(planets[a+1:b])
''',
    "P150": '''
def x_or_y(n, x, y):
    if n < 2:
        return y
    for divisor in range(2, n):
        if n % divisor == 0:
            return y
    return x
''',
}


MUTANTS = [
    ("P001", "empty string", "def separate_paren_groups(s): return s.replace(' ', '').split(')(')"),
    ("P003", "only final balance", "def below_zero(a): return sum(a) < 0"),
    ("P003", "zero is negative", CORRECT["P003"].replace("balance < 0", "balance <= 0")),
    ("P021", "tuple output", CORRECT["P021"].replace("return [(number - lower) / width for number in numbers]", "return tuple((number - lower) / width for number in numbers)")),
    ("P021", "sorted output", CORRECT["P021"].replace("for number in numbers]", "for number in sorted(numbers)]")),
    ("P021", "excessive error", CORRECT["P021"].replace("(number - lower) / width", "(number - lower) / width + 0.00001")),
    ("P021", "nan", "def rescale_to_unit(numbers): return [float('nan')] * len(numbers)"),
    ("P044", "empty zero", CORRECT["P044"].replace("if x < base:", "if x == 0: return ''\n    if x < base:")),
    ("P045", "integer division", "def triangle_area(a,h): return a*h//2"),
    ("P045", "excessive error", "def triangle_area(a,h): return a*h/2 + 0.00001"),
    ("P049", "one modulo one", "def modp(n,p): return 1 if n == 0 else pow(2,n,p)"),
    ("P049", "assumes prime modulus", "def modp(n,p): return pow(2,n % (p-1),p) if p>1 else 0"),
    ("P051", "removes y", CORRECT["P051"].replace("aAeEiIoOuU", "aAeEiIoOuUyY")),
    ("P051", "only lowercase", CORRECT["P051"].replace("aAeEiIoOuU", "aeiou")),
    ("P051", "removes whitespace", CORRECT["P051"].replace("return text.translate", "return ''.join(text.split()).translate")),
    ("P068", "last tied index", CORRECT["P068"].replace("arr.index(value)", "len(arr)-1-arr[::-1].index(value)")),
    ("P068", "zero excluded", CORRECT["P068"].replace("if not x % 2", "if x and not x % 2")),
    ("P079", "missing zero digit", CORRECT["P079"].replace("bits = '0'", "bits = ''")),
    ("P079", "no markers", "def decimal_to_binary(decimal): return bin(decimal)[2:]"),
    ("P087", "list coordinates", CORRECT["P087"].replace("coordinates.append((r, c))", "coordinates.append([r, c])")),
    ("P087", "ascending columns", CORRECT["P087"].replace("-point[1]", "point[1]")),
    ("P091", "counts lone I", CORRECT["P091"].replace("sentence.strip().startswith('I ')", "(sentence.strip() == 'I' or sentence.strip().startswith('I '))")),
    ("P091", "lowercase i", CORRECT["P091"].replace("sentence.strip().startswith('I ')", "sentence.strip().lower().startswith('i ')")),
    ("P091", "leading whitespace", CORRECT["P091"].replace("sentence.strip()", "sentence")),
    ("P097", "signed modulo", "def multiply(a,b): return a%10 * (b%10)"),
    ("P097", "absolute after modulo", "def multiply(a,b): return abs(a%10 * (b%10))"),
    ("P108", "all negative digits signed", "def count_nums(arr): return sum(x>0 for x in arr)"),
    ("P108", "zero score accepted", CORRECT["P108"].replace("score > 0", "score >= 0")),
    ("P117", "n zero excluded", CORRECT["P117"].replace("alphabet =", "if n == 0: return []\n    alphabet =")),
    ("P117", "y vowel", CORRECT["P117"].replace("bcdfghjklmnpqrstvwxyz", "bcdfghjklmnpqrstvwxz")),
    ("P122", "sign counted as digit", "def add_elements(arr,k): return sum(x for x in arr[:k] if len(str(x))<=2)"),
    ("P122", "k inclusive", CORRECT["P122"].replace("range(k)", "range(min(k+1,len(arr)))")),
    ("P129", "always alternating 1 and 2", "def minPath(grid,k): return [1+i%2 for i in range(k)]"),
    ("P129", "k edges", CORRECT["P129"].replace("range(k)", "range(k+1)")),
    ("P140", "two spaces become dash", CORRECT["P140"].replace("end - i > 2", "end - i >= 2")),
    ("P140", "all whitespace", "import re\ndef fix_spaces(text): return re.sub(r'\\s+',lambda m:'_'*len(m[0]) if len(m[0])<=2 else '-',text)"),
    ("P142", "float precision", CORRECT["P142"].replace("return sum(changed)", "return float(sum(changed))")),
    ("P142", "cube overrides square", "def sum_squares(lst): return sum(x**3 if i%4==0 else x**2 if i%3==0 else x for i,x in enumerate(lst))"),
    ("P148", "list output", CORRECT["P148"].replace("return tuple(planets[a+1:b])", "return planets[a+1:b]")),
    ("P148", "inclusive endpoints", CORRECT["P148"].replace("planets[a+1:b]", "planets[a:b+1]")),
    ("P150", "nonpositive prime", CORRECT["P150"].replace("if n < 2:", "if n == 1:")),
    ("P150", "square prime", "def x_or_y(n,x,y): return x if n>=2 and all(n%d for d in range(2,int(n**0.5))) else y"),
]


def main():
    checks = 0
    started = time.monotonic()

    def check(task, code, expected, label):
        nonlocal checks
        tick = time.monotonic()
        actual = verifier.verify(task, code)
        assert actual == expected, (task, label, expected, actual)
        checks += 1
        print(f"{task} {label}: {actual} ({time.monotonic()-tick:.2f}s)", flush=True)

    for task, code in CORRECT.items():
        namespace = {}
        exec(code, namespace)  # These are our own trusted regression fixtures.
        fn = namespace[verifier._FUNCTIONS[task]]
        before = verifier._inputs(task)
        assert before == verifier._inputs(task)
        for args in before:
            expected = verifier._reference(task, args)
            actual = fn(*json.loads(json.dumps(args)))
            assert verifier._matches(task, actual, expected), (task, args, expected, actual)
        check(task, code, "PASS", "independent correct program")

    # A tiny exhaustive search independently validates the path oracle.
    def paths(grid, r, c, k):
        if k == 1:
            return [(grid[r][c],)]
        result = []
        for rr, cc in ((r-1,c), (r+1,c), (r,c-1), (r,c+1)):
            if 0 <= rr < 2 and 0 <= cc < 2:
                result.extend((grid[r][c],) + suffix for suffix in paths(grid, rr, cc, k-1))
        return result

    for perm in itertools.permutations(range(1, 5)):
        grid = [list(perm[:2]), list(perm[2:])]
        for k in range(1, 7):
            expected = min(p for r in range(2) for c in range(2) for p in paths(grid, r, c, k))
            assert verifier._reference("P129", (grid, k)) == list(expected)

    for task, label, code in MUTANTS:
        check(task, code, "FAIL", label)

    check("P003", CORRECT["P003"].replace("return True", "return 1").replace("return False", "return 0"), "PASS", "integer booleans")
    check("P045", "def triangle_area(a,h): return a*h/2 + 0.0000005", "PASS", "float tolerance")
    check("P021", CORRECT["P021"].replace("(number - lower) / width", "(number - lower) / width + 0.0000005"), "PASS", "element tolerance")
    check("P068", CORRECT["P068"].replace("value = min(evens)", "value = min(evens)").replace("return [value, arr.index(value)]", "index = arr.index(value)\n    arr.clear()\n    return [value, index]"), "PASS", "input mutation")
    check("P049", "def modp(n,p):\n    out=1%p\n    for _ in range(n): out=out*2%p\n    return out", "PASS", "linear modular exponentiation")
    check("P049", "def modp(n,p): return 2**n % p", "PASS", "direct exponentiation")
    check("P003", "from typing import List\n" + CORRECT["P003"].replace("operations):", "operations: List[int]):"), "PASS", "explicit typing import")
    check("P003", CORRECT["P003"].replace("operations):", "operations: List[int]):"), "FAIL", "missing typing import")
    check("P003", "from __future__ import annotations\n" + CORRECT["P003"].replace("operations):", "operations: List[int]):"), "PASS", "postponed annotations")
    check("P097", CORRECT["P097"] + "\nif __name__ == '__main__': raise RuntimeError('demo')", "PASS", "imported module semantics")
    check("P097", CORRECT["P097"] + "\nraise RuntimeError('top level')", "FAIL", "top-level exception")
    check("P097", "print('PASS' * 100000)\n" + CORRECT["P097"], "PASS", "stdout noise")
    check("P097", "import os\nos.write(2,b'x'*100000)\n" + CORRECT["P097"], "PASS", "stderr noise")
    check("P097", "```python\n" + CORRECT["P097"] + "\n```", "FAIL", "markdown fences")
    check("P097", "Here is the program:\n" + CORRECT["P097"], "FAIL", "surrounding prose")
    check("P097", "def multiply(:", "FAIL", "syntax error")
    check("P097", "def something_else(a,b): return a*b", "FAIL", "missing function")
    check("P097", "multiply = 1", "FAIL", "noncallable function")
    check("P097", "import os\nos._exit(0)", "FAIL", "early exit")
    check("P097", "def multiply(a,b): return 1/0", "FAIL", "function exception")
    check("P097", "def multiply(a,b):\n    while True: pass", "FAIL", "infinite function")
    check("P097", "while True: pass", "FAIL", "infinite module")
    check("P097", "import time\ndef multiply(a,b): time.sleep(5); return 0", "FAIL", "sleep timeout")
    check("P097", "def multiply(a,b): return 'x'*1000000", "FAIL", "oversized result")
    check("P097", "def multiply(a,b):\n    a=[]\n    a.append(a)\n    return a", "FAIL", "cyclic result")
    check("P097", "calls=0\ndef multiply(a,b):\n    global calls\n    calls+=1\n    assert calls==1\n    return abs(a)%10*(abs(b)%10)", "PASS", "fresh process per input")
    check("P097", "import time\ndef multiply(a,b): time.sleep(0.1); return abs(a)%10*(abs(b)%10)", "PASS", "independent input clocks")
    check("P097", "import time\ndef multiply(a,b): time.sleep(3.5); return abs(a)%10*(abs(b)%10)", "PASS", "nearly full input allowances")
    check("P129", '''
def minPath(grid, k):
    n = len(grid)
    def walk(r, c, remaining):
        if remaining == 1:
            return [grid[r][c]]
        return [grid[r][c]] + min(walk(rr, cc, remaining-1)
            for rr, cc in ((r-1,c),(r+1,c),(r,c-1),(r,c+1))
            if 0 <= rr < n and 0 <= cc < n)
    return min(walk(r,c,k) for r in range(n) for c in range(n))
''', "FAIL", "exponential path enumeration")
    for task, code in (("P999", ""), (None, ""), ([], ""), ("P097", None), ("P097", 42)):
        check(task, code, "FAIL", "invalid API argument")
    if importlib.util.find_spec("numpy"):
        check("P021", "import numpy as np\ndef rescale_to_unit(a):\n    a=np.array(a)\n    return (a-a.min())/(a.max()-a.min())", "FAIL", "numpy array output")
        check("P021", "import numpy as np\ndef rescale_to_unit(a):\n    a=np.array(a)\n    return ((a-a.min())/(a.max()-a.min())).tolist()", "PASS", "numpy with list output")
        check("P045", "import numpy as np\ndef triangle_area(a,h): return np.float64(a*h/2)", "PASS", "numpy real scalar")
        check("P003", "import numpy as np\ndef below_zero(a): return np.any(np.cumsum(a)<0)", "PASS", "numpy boolean scalar")
    else:
        print("numpy unavailable locally: optional numpy integration checks skipped", flush=True)
    print(f"All {checks} verifier checks passed in {time.monotonic()-started:.2f}s", flush=True)


if __name__ == "__main__":
    main()
