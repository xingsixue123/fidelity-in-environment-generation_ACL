"""Subprocess-based functional grader for the twenty supplied tasks."""

import json
import math
import os
import random
import signal
import subprocess
import sys


NAMES = {
    "P001": "separate_paren_groups", "P003": "below_zero",
    "P021": "rescale_to_unit", "P044": "change_base",
    "P045": "triangle_area", "P049": "modp", "P051": "remove_vowels",
    "P068": "pluck", "P079": "decimal_to_binary", "P087": "get_row",
    "P091": "is_bored", "P097": "multiply", "P108": "count_nums",
    "P117": "select_words", "P122": "add_elements", "P129": "minPath",
    "P140": "fix_spaces", "P142": "sum_squares", "P148": "bf",
    "P150": "x_or_y",
}

PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")


def _answer(task, args):
    if task == "P001":
        depth, group, result = 0, "", []
        for char in args[0].replace(" ", ""):
            group += char
            depth += 1 if char == "(" else -1
            if depth == 0:
                result.append(group)
                group = ""
        return result
    if task == "P003":
        balance = 0
        for value in args[0]:
            balance += value
            if balance < 0:
                return True
        return False
    if task == "P021":
        low, high = min(args[0]), max(args[0])
        return [(v - low) / (high - low) for v in args[0]]
    if task == "P044":
        number, base = args
        if number == 0:
            return "0"
        digits = ""
        while number:
            digits = str(number % base) + digits
            number //= base
        return digits
    if task == "P045":
        return args[0] * args[1] / 2
    if task == "P049":
        return pow(2, args[0], args[1])
    if task == "P051":
        return "".join(c for c in args[0] if c not in "aeiouAEIOU")
    if task == "P068":
        candidates = [(v, i) for i, v in enumerate(args[0]) if v % 2 == 0]
        return list(min(candidates)) if candidates else []
    if task == "P079":
        return "db" + bin(args[0])[2:] + "db"
    if task == "P087":
        return [(r, c) for r, row in enumerate(args[0]) for c in range(len(row) - 1, -1, -1) if row[c] == args[1]]
    if task == "P091":
        import re
        return sum(s.strip().startswith("I ") for s in re.split(r"[.?!]", args[0]))
    if task == "P097":
        return (abs(args[0]) % 10) * (abs(args[1]) % 10)
    if task == "P108":
        def signed_sum(n):
            digits = str(n)
            if digits[0] == "-":
                return -int(digits[1]) + sum(map(int, digits[2:]))
            return sum(map(int, digits))
        return sum(signed_sum(n) > 0 for n in args[0])
    if task == "P117":
        return [w for w in args[0].split() if sum(c.lower() in "bcdfghjklmnpqrstvwxyz" for c in w) == args[1]]
    if task == "P122":
        return sum(v for v in args[0][:args[1]] if abs(v) < 100)
    if task == "P129":
        grid, k = args
        n = len(grid)
        r, c = next((r, c) for r in range(n) for c in range(n) if grid[r][c] == 1)
        path = []
        for _ in range(k):
            path.append(grid[r][c])
            neighbors = [(grid[nr][nc], nr, nc) for nr, nc in ((r-1,c),(r+1,c),(r,c-1),(r,c+1)) if 0 <= nr < n and 0 <= nc < n]
            _, r, c = min(neighbors)
        return path
    if task == "P140":
        import re
        return re.sub(r" +", lambda m: "-" if len(m.group()) > 2 else "_" * len(m.group()), args[0])
    if task == "P142":
        return sum(v*v if i % 3 == 0 else v*v*v if i % 4 == 0 else v for i, v in enumerate(args[0]))
    if task == "P148":
        a, b = args
        if a not in PLANETS or b not in PLANETS:
            return ()
        i, j = sorted((PLANETS.index(a), PLANETS.index(b)))
        return PLANETS[i+1:j]
    if task == "P150":
        n, x, y = args
        if n < 2:
            return y
        for d in range(2, math.isqrt(n) + 1):
            if n % d == 0:
                return y
        return x
    raise ValueError(task)


def _cases(task):
    rng = random.Random(int(task[1:]) * 1103515245)
    cases = []
    add = lambda *args: cases.append(list(args))
    if task == "P001":
        for s in ("", " ", "()", "( ) (( )) (( )( ))", "( ) (( )) (( )( ))       ()()()", "(()()) ((())) () ((())()())"):
            add(s)
        def group(depth):
            if depth == 0 or rng.random() < .25:
                return "()"
            return "(" + "".join(group(depth-1) for _ in range(rng.randint(1, 3))) + ")"
        for _ in range(30):
            add((" " * rng.randrange(4)).join(group(3) for _ in range(rng.randrange(1, 7))))
    elif task == "P003":
        for a in ([], [1,2,3], [1,2,-4,5], [-1], [0,0], [5,-5], [5,-6,2], [5,-4,-2,10]): add(a)
        for _ in range(45): add([rng.randint(-20, 20) for _ in range(rng.randrange(0, 35))])
    elif task == "P021":
        for a in ([1.,2.,3.,4.,5.], [10.,5.,2.5,0.,-2.5,-5.,-10.], [2.,49.9], [-3.,-1.], [4.,0.,4.]): add(a)
        for _ in range(36):
            a = [rng.randrange(-100,101)/4 for _ in range(rng.randrange(2, 15))]
            if min(a) != max(a): add(a)
    elif task == "P044":
        for base in range(2,10):
            for x in (0,1,base-1,base,base+1,base*base-1,base*base,12345): add(x,base)
        for _ in range(20): add(rng.randrange(0,1000000),rng.randrange(2,10))
    elif task == "P045":
        for a,h in ((5,3),(10.5,3.5),(0,10),(1,1),(.1,.3),(999,777)) : add(a,h)
        for _ in range(35): add(rng.randrange(0,2000)/8,rng.randrange(0,2000)/8)
    elif task == "P049":
        for n,p in ((3,5),(1101,101),(0,101),(3,11),(100,101),(0,1),(19,2),(1,1),(100000,97),(0,2)): add(n,p)
        for _ in range(45): add(rng.randrange(0,10000),rng.randrange(1,1000))
    elif task == "P051":
        for s in ("", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd", "ybcd", "AEIOUaeiou", "Why Y?", "a b\tc\nd", "0123 !?.") : add(s)
        alphabet = "AaEeIiOoUuYybcdfgHJKLMNprst  \n!"
        for _ in range(35): add("".join(rng.choice(alphabet) for _ in range(rng.randrange(0,70))))
    elif task == "P068":
        for a in ([],[4,2,3],[1,2,3],[5,0,3,0,4,2],[10000,1,1,7,1,1],[1,3,5],[2,2,2],[0],[9999,10000]): add(a)
        for _ in range(45): add([rng.randrange(0,20001) for _ in range(rng.randrange(0,35))])
    elif task == "P079":
        for n in (0,1,2,3,7,15,32,64,127,128,255,256,1024,65535): add(n)
        for _ in range(35): add(rng.randrange(0,2**25))
    elif task == "P087":
        add([[1,2,3,4,5,6],[1,2,3,4,1,6],[1,2,3,4,5,1]],1)
        for a,x in (([],1),([[],[1],[1,2,3]],3),([[1,1,1]],1),([[],[]],0),([[0],[0,0],[]],0)): add(a,x)
        for _ in range(40): add([[rng.randrange(-3,4) for _ in range(rng.randrange(0,10))] for _ in range(rng.randrange(0,10))],rng.randrange(-3,4))
    elif task == "P091":
        for s in ("", "I", "Hello world", "The sky is blue. The sun is shining. I love this weather", "Have you ever gone skydiving before? I did it once and it was amazing.", "I am here!I went. I do? I can", "Inside I go.  I walk", "I. I am", "I! I am", "I  ", " Hi!  I like it?"): add(s)
        starts = ["I think so", "I go", "You go", "Inside", " Hello", "I ", "we go", "I am fine"]
        for _ in range(35): add("".join(rng.choice(starts)+rng.choice([".","?","!",""]) for _ in range(rng.randrange(1,10))))
    elif task == "P097":
        for a,b in ((148,412),(19,28),(2020,1851),(14,-15),(-6,-9),(0,0),(-101,77),(999,10)): add(a,b)
        for _ in range(45): add(rng.randrange(-100000,100001),rng.randrange(-100000,100001))
    elif task == "P108":
        for a in ([],[-1,11,-11],[1,1,2],[-1,-2,0],[12,23,34,-45,-56,0],[-123],[-19,-91,-99],[-10,-101,10]): add(a)
        for _ in range(40): add([rng.randrange(-10000,10001) for _ in range(rng.randrange(0,25))])
    elif task == "P117":
        for s,n in (("Mary had a little lamb",4),("Mary had a little lamb",3),("simple white space",2),("Hello world",4),("Uncle sam",3),("",0),("a  a   a",0),("aaa bbb",0),("WHY why",3),("A E I O U",0)): add(s,n)
        words = ["Mary","had","a","little","lamb","Python","programming","y","b","AeIoU","why","Sky"]
        for _ in range(40): add((" "*rng.randrange(1,5)).join(rng.choice(words) for _ in range(rng.randrange(0,15))),rng.randrange(0,9))
    elif task == "P122":
        for a,k in (([111,21,3,4000,5,6,7,8,9],4),([-100,-89,-77,-55,900,-44,-22,-11],7),([-99,-88,-77,-66,-55,-44,-33,-22,-11],5),([99,100,-99,-100,0],5),([999,1],1)): add(a,k)
        for _ in range(45):
            a = [rng.choice([-1000,-101,-100,-99,-10,-1,0,1,9,10,99,100,101,1000,rng.randrange(-500,501)]) for _ in range(rng.randrange(1,35))]
            add(a,rng.randrange(1,len(a)+1))
    elif task == "P129":
        add([[1,2,3],[4,5,6],[7,8,9]],3)
        add([[5,9,3],[4,1,6],[7,8,2]],1)
        add([[1,2],[3,4]],20)
        for _ in range(35):
            n = rng.randrange(2,6)
            values = list(range(1,n*n+1)); rng.shuffle(values)
            add([values[i*n:(i+1)*n] for i in range(n)],rng.randrange(1,31))
    elif task == "P140":
        for s in ("Example", "Example 1", " Example 2", " Example   3", "Hey    there!", "Mudasir Hanif ", "", " ", "  ", "   ", "a  b", "a   b", "a    b", "a      b", "  a   b  "): add(s)
        for _ in range(35): add("".join(rng.choice("abcXYZ123      !") for _ in range(rng.randrange(0,70))))
    elif task == "P142":
        for a in ([1,2,3],[],[-1,-5,2,-1,-5],[2],[-2,1,2,3,4,5,6,7,8,9,10,11,12],list(range(15))): add(a)
        for _ in range(40): add([rng.randrange(-10,11) for _ in range(rng.randrange(0,35))])
    elif task == "P148":
        for a in PLANETS + ("Pluto","earth",""):
            for b in PLANETS + ("Pluto",): add(a,b)
    elif task == "P150":
        for n in (-10,-2,-1,0,1,2,3,4,5,7,9,15,17,25,49,97,101,121,997,1000,1009,10007): add(n,34,12)
        add(-2,0,1); add(7,34,12)
        add(2, "prime", "composite"); add(1, ["prime"], ["not prime"])
        for _ in range(45): add(rng.randrange(-100,10000),rng.randrange(-100,101),rng.randrange(-100,101))
    return cases


def _encode(value):
    if isinstance(value, tuple):
        return {"tuple": [_encode(x) for x in value]}
    if isinstance(value, list):
        return [_encode(x) for x in value]
    return value


WORKER = r'''
import contextlib, json, math, os, sys

def decode(value):
    if isinstance(value, dict) and set(value) == {"tuple"}:
        return tuple(decode(x) for x in value["tuple"])
    if isinstance(value, list):
        return [decode(x) for x in value]
    return value

def same(actual, expected):
    if isinstance(expected, (tuple, list)):
        return type(actual) is type(expected) and len(actual) == len(expected) and all(same(a, e) for a, e in zip(actual, expected))
    if isinstance(expected, bool):
        return type(actual) is bool and actual == expected
    if isinstance(expected, (int, float)):
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            return False
        if isinstance(expected, float) or isinstance(actual, float):
            return math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9)
        return actual == expected
    return type(actual) is type(expected) and actual == expected

try:
    payload = json.loads(sys.stdin.read())
    with open(os.devnull, "w") as null, contextlib.redirect_stdout(null), contextlib.redirect_stderr(null):
        namespace = {"__name__": "__submission__"}
        exec(payload["code"], namespace)
        function = namespace.get(payload["name"])
        if not callable(function):
            raise ValueError("missing function")
        for args, want in payload["tests"]:
            actual = function(*args)
            if not same(actual, decode(want)):
                raise ValueError("wrong answer")
except BaseException:
    sys.stdout.write("FAIL")
else:
    sys.stdout.write("PASS")
'''


def verify(task_id: str, code: str) -> str:
    """Return PASS iff the submitted program passes all tests for task_id."""
    try:
        if task_id not in NAMES or not isinstance(code, str):
            return "FAIL"
        tests = [(args, _encode(_answer(task_id, args))) for args in _cases(task_id)]
        payload = json.dumps({"code": code, "name": NAMES[task_id], "tests": tests})
        proc = subprocess.Popen(
            [sys.executable, "-I", "-c", WORKER],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, start_new_session=True,
        )
        try:
            output, _ = proc.communicate(payload, timeout=8)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate(timeout=1)
            return "FAIL"
        return "PASS" if proc.returncode == 0 and output == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"
