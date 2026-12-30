"""Subprocess based functional grader for the twenty supplied tasks."""

import copy
import json
import math
import numbers
import os
import random
import re
import resource
import subprocess
import sys
import tempfile


FUNCTIONS = {
    "P001": "separate_paren_groups", "P003": "below_zero",
    "P021": "rescale_to_unit", "P044": "change_base",
    "P045": "triangle_area", "P049": "modp",
    "P051": "remove_vowels", "P068": "pluck",
    "P079": "decimal_to_binary", "P087": "get_row",
    "P091": "is_bored", "P097": "multiply",
    "P108": "count_nums", "P117": "select_words",
    "P122": "add_elements", "P129": "minPath",
    "P140": "fix_spaces", "P142": "sum_squares",
    "P148": "bf", "P150": "x_or_y",
}


def _oracle(task, *args):
    if task == "P001":
        depth, group, result = 0, "", []
        for ch in args[0]:
            if ch == " ":
                continue
            group += ch
            depth += 1 if ch == "(" else -1
            if depth == 0:
                result.append(group)
                group = ""
        return result
    if task == "P003":
        total = 0
        for op in args[0]:
            total += op
            if total < 0:
                return True
        return False
    if task == "P021":
        values = args[0]
        lo, hi = min(values), max(values)
        return [0.0] * len(values) if lo == hi else [(x - lo) / (hi - lo) for x in values]
    if task == "P044":
        x, base = args
        if x == 0:
            return "0"
        digits = []
        while x:
            digits.append(str(x % base))
            x //= base
        return "".join(reversed(digits))
    if task == "P045":
        return args[0] * args[1] / 2
    if task == "P049":
        return pow(2, args[0], args[1])
    if task == "P051":
        return "".join(ch for ch in args[0] if ch not in "aeiouAEIOU")
    if task == "P068":
        even = [(v, i) for i, v in enumerate(args[0]) if v % 2 == 0]
        return list(min(even)) if even else []
    if task == "P079":
        return "db" + format(args[0], "b") + "db"
    if task == "P087":
        rows, target = args
        return [(i, j) for i, row in enumerate(rows) for j in range(len(row) - 1, -1, -1) if row[j] == target]
    if task == "P091":
        return sum(bool(re.match(r"^I(?:\s|$)", sentence.strip())) for sentence in re.split(r"[.?!]", args[0]))
    if task == "P097":
        return abs(args[0]) % 10 * (abs(args[1]) % 10)
    if task == "P108":
        def signed_sum(n):
            digits = str(abs(n))
            return (-1 if n < 0 else 1) * int(digits[0]) + sum(map(int, digits[1:]))
        return sum(signed_sum(n) > 0 for n in args[0])
    if task == "P117":
        s, n = args
        return [word for word in s.split() if sum(ch.lower() not in "aeiou" for ch in word) == n]
    if task == "P122":
        arr, k = args
        return sum(v for v in arr[:k] if abs(v) < 100)
    if task == "P129":
        grid, k = args
        n = len(grid)
        pos = {grid[i][j]: (i, j) for i in range(n) for j in range(n)}
        out = [1]
        for _ in range(k - 1):
            i, j = pos[out[-1]]
            out.append(min(grid[x][y] for x, y in ((i-1,j),(i+1,j),(i,j-1),(i,j+1)) if 0 <= x < n and 0 <= y < n))
        return out
    if task == "P140":
        return re.sub(r" +", lambda m: "-" if len(m.group()) > 2 else "_" * len(m.group()), args[0])
    if task == "P142":
        return sum(v*v if i % 3 == 0 else v*v*v if i % 4 == 0 else v for i, v in enumerate(args[0]))
    if task == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
        a, b = args
        if a not in planets or b not in planets:
            return ()
        i, j = sorted((planets.index(a), planets.index(b)))
        return planets[i+1:j]
    if task == "P150":
        n, x, y = args
        if n < 2:
            return y
        for divisor in range(2, math.isqrt(n) + 1):
            if n % divisor == 0:
                return y
        return x
    raise ValueError("unknown task")


def _inputs(task):
    rng = random.Random(23179 + int(task[1:]))
    cases = []
    def add(*args):
        cases.append(args)

    if task == "P001":
        for s in ("", "   ", "()", "( ) (( )) (( )( ))", "(()())()((()))", "(((())))  ()", "()()()"):
            add(s)
        for _ in range(35):
            groups = []
            for _ in range(rng.randrange(1, 7)):
                depth, chars = 0, []
                for _ in range(rng.randrange(1, 12)):
                    if depth == 0 or rng.random() < .59:
                        chars.append("("); depth += 1
                    else:
                        chars.append(")"); depth -= 1
                chars.extend(")" * depth)
                groups.append("".join(chars))
            raw = "".join(groups)
            add("".join((" " * rng.randrange(3)) + ch for ch in raw) + " " * rng.randrange(3))
    elif task == "P003":
        for x in ([], [0], [-1], [1, 2, -4, 5], [10, -10], [10, -11, 100], [0, 0, -1], [100, -2, -99]): add(x)
        for _ in range(48): add([rng.randint(-20, 20) for _ in range(rng.randrange(1, 65))])
    elif task == "P021":
        for x in ([1.,2.,3.,4.,5.], [1.,1.], [-3.,0.,9.], [4.,4.,4.], [10.,-10.], [0.,.5,1.], [100.,100.001,100.002]): add(x)
        for _ in range(40): add([rng.randint(-300,300) / 4 for _ in range(rng.randrange(2, 15))])
    elif task == "P044":
        for base in range(2, 10):
            for x in (0,1,2,base-1,base,base+1,base**4-1,base**4,123456789): add(x,base)
        for _ in range(40): add(rng.randrange(0, 10**12), rng.randrange(2, 10))
    elif task == "P045":
        for a,h in ((5,3),(0,4),(4,0),(1,1),(2.5,3.2),(.1,.9),(10000,7)): add(a,h)
        for _ in range(35): add(rng.randrange(0,2000)/10, rng.randrange(0,2000)/10)
    elif task == "P049":
        for n,p in ((3,5),(1101,101),(0,101),(3,11),(100,101),(0,1),(1,1),(100000,97),(2048,2),(10,1024)): add(n,p)
        for _ in range(45): add(rng.randrange(0, 10001), rng.randrange(1, 1001))
    elif task == "P051":
        for s in ("", "abcdef\nghijklm", "aaBAA", "AEIOUaeiou", "The QUICK brown fox!", "123 ?_\t\n", "yY"): add(s)
        alphabet = "aeiouAEIOUbcdfghjklmnpqrstvwxyz BC!?,.09\n"
        for _ in range(35): add("".join(rng.choices(alphabet, k=rng.randrange(0, 100))))
    elif task == "P068":
        for x in ([],[1],[2],[0],[4,2,3],[5,0,3,0,4,2],[3,5,7],[8,4,4,2,2],[999999999, 1000000000]): add(x)
        for _ in range(45): add([rng.randrange(0,1000) for _ in range(rng.randrange(0,100))])
        add([2*i+1 for i in range(9999)] + [0])
    elif task == "P079":
        for n in (0,1,2,3,15,32,63,64,65,255,256,1023,2**64-1): add(n)
        for _ in range(40): add(rng.randrange(0, 2**80))
    elif task == "P087":
        for rows,x in (([],1),([[],[1],[1,2,3]],3),([[1,2,1],[1],[1,1,1]],1),([[0,0,0],[],[0]],0),([[1,2],[3,4]],9)): add(rows,x)
        for _ in range(45): add([[rng.randrange(-3,5) for _ in range(rng.randrange(0,12))] for _ in range(rng.randrange(0,12))], rng.randrange(-3,5))
    elif task == "P091":
        for s in ("", "Hello world", "The sky is blue. The sun is shining. I love this weather", "I am here!I go?I return.", "Ice cream. I see it! Hi! I do too?", "  I like it. We agree! I do.") : add(s)
        starters = ("I see birds", "I feel fine", "Ice is cold", "You are here", "We go", "This is it")
        for _ in range(45):
            add("".join((" " * rng.randrange(0,3)) + rng.choice(starters) + rng.choice(".?!") for _ in range(rng.randrange(1,14))))
    elif task == "P097":
        for a,b in ((148,412),(19,28),(2020,1851),(14,-15),(-19,-28),(0,999),(1001,-1009)): add(a,b)
        for _ in range(50): add(rng.randrange(-10**9,10**9),rng.randrange(-10**9,10**9))
    elif task == "P108":
        for x in ([],[-1,11,-11],[1,1,2],[0],[-19],[-10,-111,101],[-9009,-1999,999],[-1,0,1]): add(x)
        for _ in range(45): add([rng.randrange(-1000000,1000001) for _ in range(rng.randrange(0,35))])
    elif task == "P117":
        for s,n in (("",0),("Mary had a little lamb",4),("Mary had a little lamb",3),("simple white space",2),("Hello world",4),("Uncle sam",3),("a e I O u",0),("why rhythm SKY",3),("  Hello   world  ",3)): add(s,n)
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        for _ in range(45):
            words = ["".join(rng.choices(alphabet,k=rng.randrange(1,11))) for _ in range(rng.randrange(0,10))]
            add((" " * rng.randrange(1,4)).join(words), rng.randrange(0,9))
    elif task == "P122":
        for a,k in (([111,21,3,4000,5,6,7,8,9],4),([100],1),([-99,-100,99,100],4),([0],1),([1,2,3],1),([1,2,3],3)): add(a,k)
        for _ in range(50):
            a = [rng.randrange(-1000,1001) for _ in range(rng.randrange(1,101))]
            add(a,rng.randrange(1,len(a)+1))
    elif task == "P129":
        for grid,k in (([[1,2,3],[4,5,6],[7,8,9]],3),([[5,9,3],[4,1,6],[7,8,2]],1),([[4,1],[2,3]],8),([[1,3],[4,2]],20)): add(grid,k)
        for _ in range(45):
            n = rng.randrange(2,6)
            values = list(range(1,n*n+1)); rng.shuffle(values)
            add([values[i*n:(i+1)*n] for i in range(n)],rng.randrange(1,21))
    elif task == "P140":
        for s in ("", "Example", "Example 1", " Example 2", " Example   3", "a  b", "   ", " a   b    c  ", "\t  hi\n there"): add(s)
        alphabet = "abCD09_ -\t\n"
        for _ in range(45): add("".join(rng.choices(alphabet,k=rng.randrange(0,90))))
    elif task == "P142":
        for x in ([],[1,2,3],[-1,-5,2,-1,-5],[2],[0]*13,list(range(-8,9)),[-2]*17): add(x)
        for _ in range(50): add([rng.randrange(-10,11) for _ in range(rng.randrange(0,35))])
    elif task == "P148":
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
        for a in planets:
            for b in planets: add(a,b)
        for a,b in (("Pluto","Earth"),("earth","Mars"),("Mars","X"),("",""),("Neptune","Mercury")): add(a,b)
    elif task == "P150":
        for n in (-10,-1,0,1,2,3,4,7,9,15,25,49,97,101,121,9973,10000,10007): add(n,34,12)
        for _ in range(45): add(rng.randrange(0,20000),rng.randrange(-1000,1001),rng.randrange(-1000,1001))
        add(7,"prime","composite")
        add(8,"prime","composite")
    return cases


def _same(task, actual, expected):
    if task == "P003":
        return type(actual) is bool and actual == expected
    if task in ("P045",):
        return isinstance(actual, numbers.Real) and not isinstance(actual, bool) and math.isfinite(actual) and math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9)
    if task == "P021":
        return isinstance(actual, list) and len(actual) == len(expected) and all(isinstance(a, numbers.Real) and not isinstance(a, bool) and math.isfinite(a) and math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9) for a,b in zip(actual,expected))
    if task in ("P044","P051","P079","P140"):
        return isinstance(actual, str) and actual == expected
    if task in ("P001","P068","P087","P117","P129"):
        return isinstance(actual, list) and actual == expected and all(not isinstance(v,bool) for v in actual)
    if task == "P148":
        return isinstance(actual, tuple) and actual == expected
    if task == "P150":
        return type(actual) is type(expected) and actual == expected
    return isinstance(actual, numbers.Integral) and not isinstance(actual, bool) and actual == expected


def _worker(task):
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (9, 10))
        resource.setrlimit(resource.RLIMIT_FSIZE, (4096, 4096))
        code = json.loads(sys.stdin.read())
        tests = [(args, _oracle(task, *args)) for args in _inputs(task)]
        with open(os.devnull, "w") as sink:
            old_out, old_err = sys.stdout, sys.stderr
            try:
                sys.stdout = sys.stderr = sink
                namespace = {"__name__": "submission"}
                exec(compile(code, "<submission>", "exec"), namespace)
                fn = namespace.get(FUNCTIONS[task])
                if not callable(fn):
                    return False
                for args, expected in tests:
                    actual = fn(*copy.deepcopy(args))
                    if not _same(task, actual, expected):
                        return False
            finally:
                sys.stdout, sys.stderr = old_out, old_err
        return True
    except BaseException:
        return False


def verify(task_id: str, code: str) -> str:
    """Return PASS iff the submitted program passes the task's functional cases."""
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str) or len(code) > 1_000_000:
            return "FAIL"
        with tempfile.TemporaryFile() as output:
            result = subprocess.run(
                [sys.executable, "-I", os.path.abspath(__file__), "--worker", task_id],
                input=json.dumps(code), text=True, stdout=output,
                stderr=subprocess.DEVNULL, timeout=12,
            )
            output.seek(0)
            return "PASS" if result.returncode == 73 and output.read(32) == b"PASS\n" else "FAIL"
    except BaseException:
        return "FAIL"


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--worker":
    if _worker(sys.argv[2]):
        os.write(1, b"PASS\n")
        sys.exit(73)
    sys.exit(74)
