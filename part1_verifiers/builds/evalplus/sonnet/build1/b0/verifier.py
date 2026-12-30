"""Hidden grader for the batch_0 function-level tasks.

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

How it works
------------
* For every task there is a trusted reference implementation and a deterministic
  (fixed-seed) test generator, both living in this file.  Inputs are restricted to what the
  problem statement allows (see DECISIONS.md for the per-task decisions).
* The submission is never executed in this process.  It is written, together with the
  test inputs, into a fresh temp dir and run by a tiny runner script in a separate
  `sys.executable` subprocess (own session, rlimits, wall-clock timeout, stdout/stderr
  discarded).  The runner only *calls* the function and serialises the return values
  (type-tagged JSON); all comparing is done here, in the parent.
* verify() never raises (set VERIFIER_DEBUG=1 to re-raise internal grader errors while
  developing).
"""
import json
import math
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import tempfile

# ---------------------------------------------------------------------------------------
# Sub-process runner (written to a temp dir and run with `sys.executable`)
# ---------------------------------------------------------------------------------------

_RUNNER = r'''
import sys, os, json

def _main():
    d = sys.argv[1]
    with open(os.path.join(d, "_vfy_job.json")) as f:
        job = json.load(f)
    out_path = os.path.join(d, "_vfy_result.json")

    def finish(obj):
        tmp = out_path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(obj, f)
        os.replace(tmp, out_path)
        os._exit(0)

    try:
        import resource
        mem = job["mem"]
        resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
        fs = 64 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_FSIZE, (fs, fs))
        cpu = job["cpu"]
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 2))
    except Exception:
        pass

    devnull = open(os.devnull, "w")
    sys.stdout = devnull
    sys.stderr = devnull
    try:
        sys.stdin = open(os.devnull, "r")
    except Exception:
        pass

    def enc(o, depth=0):
        if depth > 8:
            return ["other", "too deep"]
        np = sys.modules.get("numpy")
        if np is not None and isinstance(o, np.generic):
            o = o.item()
        if o is None:
            return ["none"]
        if isinstance(o, bool):
            return ["bool", bool(o)]
        if isinstance(o, int):
            return ["int", int(o)]
        if isinstance(o, float):
            return ["float", repr(float(o))]
        if isinstance(o, str):
            return ["str", str.__str__(o)]
        if type(o) is list or isinstance(o, list):
            return ["list", [enc(x, depth + 1) for x in o]]
        if isinstance(o, tuple):
            return ["tuple", [enc(x, depth + 1) for x in o]]
        return ["other", type(o).__name__]

    ns = {"__name__": "submission", "__file__": "submission.py"}
    try:
        exec(compile(job["code"], "submission.py", "exec"), ns)
    except BaseException as e:
        finish({"status": "load_error", "error": repr(e)[:300]})
    fn = ns.get(job["fn"])
    if not callable(fn):
        finish({"status": "no_function"})
    results = []
    for args in job["cases"]:
        try:
            r = fn(*args)
            results.append(["ok", enc(r)])
        except BaseException as e:
            results.append(["err", type(e).__name__])
            break
    finish({"status": "done", "results": results})

try:
    _main()
except BaseException:
    pass
os._exit(3)
'''


def _decode(e):
    tag = e[0]
    if tag == "none":
        return None
    if tag in ("bool", "int", "str"):
        return e[1]
    if tag == "float":
        return float(e[1])
    if tag == "list":
        return [_decode(x) for x in e[1]]
    if tag == "tuple":
        return tuple(_decode(x) for x in e[1])
    return _Other(e[1] if len(e) > 1 else "?")


class _Other(object):
    def __init__(self, name):
        self.name = name


def _same(got, exp):
    """Strict structural comparison.  Type-exact (bool != int, list != tuple); floats are
    compared with a tolerance and may be returned as int/float."""
    te = type(exp)
    try:
        if te is bool:
            return type(got) is bool and got == exp
        if te is int:
            return type(got) is int and got == exp
        if te is float:
            return (type(got) in (int, float) and math.isfinite(got)
                    and math.isclose(got, exp, rel_tol=1e-9, abs_tol=1e-9))
        if te is str:
            return type(got) is str and got == exp
        if te is list:
            return (type(got) is list and len(got) == len(exp)
                    and all(_same(g, x) for g, x in zip(got, exp)))
        if te is tuple:
            return (type(got) is tuple and len(got) == len(exp)
                    and all(_same(g, x) for g, x in zip(got, exp)))
    except (OverflowError, ValueError, TypeError):
        return False
    return False


def _run_submission(code, fn, cases, timeout):
    """Returns the job result dict, or None on timeout / crash."""
    tmp = tempfile.mkdtemp(prefix="vfy_")
    try:
        rt = os.path.join(tmp, "rt")
        wd = os.path.join(tmp, "wd")
        os.mkdir(rt)
        os.mkdir(wd)
        runner = os.path.join(rt, "_vfy_runner.py")
        with open(runner, "w") as f:
            f.write(_RUNNER)
        job = {"code": code, "fn": fn, "cases": cases,
               "mem": 3 * 1024 ** 3, "cpu": int(timeout) + 2}
        with open(os.path.join(rt, "_vfy_job.json"), "w") as f:
            json.dump(job, f)
        env = dict(os.environ)
        env.update({"PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1",
                    "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                    "MKL_NUM_THREADS": "1", "PYTHONIOENCODING": "utf-8"})
        p = subprocess.Popen([sys.executable, runner, rt], cwd=wd, env=env,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        timed_out = False
        try:
            p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            try:
                os.killpg(p.pid, signal.SIGKILL)  # also reaps stray grandchildren
            except Exception:
                pass
            try:
                p.wait(timeout=5)
            except Exception:
                pass
        if timed_out:
            return None
        res_path = os.path.join(rt, "_vfy_result.json")
        if not os.path.exists(res_path):
            return None
        with open(res_path) as f:
            return json.load(f)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------------------------------
# Helpers for generators
# ---------------------------------------------------------------------------------------

_LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
_VOWELS = "aeiouAEIOU"


def _rstr(rng, alphabet, lo, hi):
    return "".join(rng.choice(alphabet) for _ in range(rng.randint(lo, hi)))


def _is_prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    i = 3
    while i * i <= n:
        if n % i == 0:
            return False
        i += 2
    return True


# ---------------------------------------------------------------------------------------
# P001 separate_paren_groups
# ---------------------------------------------------------------------------------------

def ref_P001(s):
    res, cur, depth = [], [], 0
    for c in s:
        if c == " ":
            continue
        cur.append(c)
        depth += 1 if c == "(" else -1
        if depth == 0:
            res.append("".join(cur))
            cur = []
    return res


def _prim_group(rng, L, p_open):
    s, d = ["("], 1
    while d > 0:
        rem = L - len(s)
        if rem == d:
            c = ")"
        elif d == 1:
            c = "("
        else:
            c = "(" if rng.random() < p_open else ")"
        s.append(c)
        d += 1 if c == "(" else -1
    return "".join(s)


def _sprinkle(rng, s, p):
    out = []
    for c in s:
        if rng.random() < p:
            out.append(" " * rng.randint(1, 3))
        out.append(c)
    if rng.random() < 0.3:
        out.append(" " * rng.randint(1, 3))
    return "".join(out)


def gen_P001():
    rng = random.Random(1001)
    cases = [["( ) (( )) (( )( ))"], [""], ["   "], ["()"], ["(())"], ["()()()"],
             ["( ) ( ) ( )"], ["(()())(())"], [" ( ( ( ) ) ) "], ["(()()) ((())) () ((())()())"]]
    for _ in range(300):
        ng = rng.randint(1, 8)
        groups = [_prim_group(rng, 2 * rng.randint(1, 12), rng.choice([0.3, 0.5, 0.7, 0.9]))
                  for _ in range(ng)]
        s = "".join(groups)
        cases.append([_sprinkle(rng, s, rng.choice([0.0, 0.1, 0.3, 0.6]))])
    # deeper nesting and a big input
    cases.append(["(" * 150 + ")" * 150])
    cases.append([_sprinkle(rng, "(" * 100 + ")" * 100 + "()" + "(" * 50 + ")" * 50, 0.2)])
    big = "".join(_prim_group(rng, 2 * rng.randint(1, 10), 0.5) for _ in range(60))
    cases.append([_sprinkle(rng, big, 0.2)])
    return cases


# ---------------------------------------------------------------------------------------
# P003 below_zero
# ---------------------------------------------------------------------------------------

def ref_P003(ops):
    b = 0
    for x in ops:
        b += x
        if b < 0:
            return True
    return False


def gen_P003():
    rng = random.Random(1003)
    cases = [[[1, 2, 3]], [[1, 2, -4, 5]], [[]], [[0]], [[-1]], [[1, -1]], [[5, -5, 3, -3]],
             [[1, 2, -3]], [[1, 2, -4]], [[5, -6]], [[5, -5, -1]], [[1, -2, 5]], [[0, 0, 0]],
             [[-5, 10]], [[3, -3, 3, -3, 3, -3]], [[100, -50, -50]], [[100, -50, -51]]]
    for _ in range(220):
        n = rng.randint(1, 25)
        mode = rng.random()
        if mode < 0.4:
            ops = [rng.randint(-100, 100) for _ in range(n)]
        elif mode < 0.8:
            ops = [rng.randint(-4, 4) for _ in range(n)]
        else:
            # stay >= 0 until (maybe) the very last op
            ops, b = [], 0
            for _ in range(n):
                x = rng.randint(-5, 5)
                if b + x < 0:
                    x = -b
                ops.append(x)
                b += x
            if rng.random() < 0.5:
                ops.append(-b - 1)
        cases.append([ops])
    cases.append([[1] * 300 + [-300] * 1 + [0] * 300])
    cases.append([[1] * 300 + [-301]])
    return cases


# ---------------------------------------------------------------------------------------
# P021 rescale_to_unit
# ---------------------------------------------------------------------------------------

def ref_P021(nums):
    lo, hi = min(nums), max(nums)
    return [(x - lo) / (hi - lo) for x in nums]


def gen_P021():
    rng = random.Random(1021)
    cases = [[[1.0, 2.0, 3.0, 4.0, 5.0]], [[2.0, 49.9]], [[100.0, 49.9]], [[1.0, 2.0, 3.0, 4.0, 5.0]],
             [[2.0, 1.0, 5.0, 3.0, 4.0]], [[12.0, 11.0, 15.0, 13.0, 14.0]], [[0, 1]], [[1, 0]],
             [[5, 3, 3, 5]], [[-1.5, 0.0, 1.5]], [[0.1, 0.2]], [[3, 1, 2]]]

    def good(nums):
        # keep the problem well-conditioned so that any algebraically equivalent formula
        # (e.g. x/r - lo/r) agrees with the reference to ~1e-12
        r = max(nums) - min(nums)
        return r >= 0.01 and max(abs(x) for x in nums) / r <= 2000

    for _ in range(150):
        n = rng.randint(2, 12)
        mode = rng.randint(0, 5)
        if mode == 0:
            nums = [rng.uniform(-100, 100) for _ in range(n)]
        elif mode == 1:
            nums = [float(rng.randint(-50, 50)) for _ in range(n)]
        elif mode == 2:
            nums = [rng.randint(-20, 20) for _ in range(n)]  # ints
        elif mode == 3:
            off = rng.choice([1e3, -1e4, 1e6])
            nums = [off + rng.uniform(0, 1000) for _ in range(n)]
        elif mode == 4:
            nums = [round(rng.uniform(0, 1), 3) for _ in range(n)]
        else:
            nums = [rng.uniform(-1, 1) * 10 ** rng.randint(-1, 3) for _ in range(n)]
        if good(nums):
            cases.append([nums])
    big = [rng.uniform(-500, 500) for _ in range(500)]
    cases.append([big])
    return cases


# ---------------------------------------------------------------------------------------
# P044 change_base
# ---------------------------------------------------------------------------------------

def ref_P044(x, base):
    digits = []
    while x > 0:
        digits.append(str(x % base))
        x //= base
    return "".join(reversed(digits))


def gen_P044():
    rng = random.Random(1044)
    cases = [[8, 3], [8, 2], [7, 2], [9, 3], [234, 2], [16, 2], [1, 2], [1, 9], [9, 9], [10, 9],
             [81, 9], [80, 9]]
    for x in range(2, 8):
        cases.append([x, x + 1])
    for _ in range(150):
        base = rng.randint(2, 9)
        x = rng.choice([rng.randint(1, 100), rng.randint(1, 10 ** 4), rng.randint(1, 10 ** 9),
                        rng.randint(1, 10 ** 18)])
        cases.append([x, base])
    return cases


# ---------------------------------------------------------------------------------------
# P045 triangle_area
# ---------------------------------------------------------------------------------------

def ref_P045(a, h):
    return a * h / 2.0


def gen_P045():
    rng = random.Random(1045)
    cases = [[5, 3], [2, 2], [3, 5], [1, 1], [7, 3], [4, 6], [10, 10], [5.0, 3.0], [0.5, 4]]
    for _ in range(80):
        mode = rng.randint(0, 3)
        if mode == 0:
            a, h = rng.randint(1, 100), rng.randint(1, 100)
        elif mode == 1:
            a, h = round(rng.uniform(0.1, 100), 2), round(rng.uniform(0.1, 100), 2)
        elif mode == 2:
            a, h = rng.randint(1, 10 ** 6), rng.uniform(0.5, 1000)
        else:
            a, h = rng.uniform(0.01, 10), rng.randint(1, 50)
        cases.append([a, h])
    return cases


# ---------------------------------------------------------------------------------------
# P049 modp
# ---------------------------------------------------------------------------------------

def ref_P049(n, p):
    return pow(2, n, p)


def gen_P049():
    rng = random.Random(1049)
    cases = [[3, 5], [1101, 101], [0, 101], [3, 11], [100, 101], [0, 2], [1, 2], [5, 2], [0, 7],
             [10, 1000], [64, 10 ** 9 + 7], [1000, 1024], [12, 4095]]
    for _ in range(120):
        n = rng.choice([rng.randint(0, 20), rng.randint(0, 300), rng.randint(0, 5000)])
        p = rng.choice([rng.randint(2, 20), rng.randint(2, 1000), rng.randint(2, 10 ** 6),
                        rng.choice([101, 7919, 10 ** 9 + 7, 998244353, 2 ** 31 - 1])])
        cases.append([n, p])
    for n in (10 ** 5, 3 * 10 ** 5, 10 ** 6):
        cases.append([n, rng.choice([101, 10 ** 9 + 7, 1000003])])
    return cases


# ---------------------------------------------------------------------------------------
# P051 remove_vowels
# ---------------------------------------------------------------------------------------

def ref_P051(text):
    return "".join(c for c in text if c not in _VOWELS)


def gen_P051():
    rng = random.Random(1051)
    cases = [[""], ["abcdef\nghijklm"], ["abcdef"], ["aaaaa"], ["aaBAA"], ["zbcd"], ["AEIOUaeiou"],
             ["yY"], ["The quick brown fox jumps over the lazy dog."], ["\n\n"], ["  a  "],
             ["Hello, World! 123"], ["rhythm"], ["queue"], ["\tab\tcd\n"]]
    printable = [chr(c) for c in range(32, 127)] + ["\n", "\t"]
    for _ in range(100):
        mode = rng.randint(0, 3)
        if mode == 0:
            s = _rstr(rng, printable, 0, 40)
        elif mode == 1:
            s = _rstr(rng, _LETTERS + " ", 0, 60)
        elif mode == 2:
            s = _rstr(rng, _VOWELS + "bcxyzBCXYZ ", 0, 30)
        else:
            s = _rstr(rng, _VOWELS, 0, 20)
        cases.append([s])
    cases.append([_rstr(rng, _LETTERS + " \n", 600, 600)])
    return cases


# ---------------------------------------------------------------------------------------
# P068 pluck
# ---------------------------------------------------------------------------------------

def ref_P068(arr):
    best = None
    for i, v in enumerate(arr):
        if v % 2 == 0 and (best is None or v < best[0]):
            best = [v, i]
    return best if best is not None else []


def gen_P068():
    rng = random.Random(1068)
    cases = [[[4, 2, 3]], [[1, 2, 3]], [[]], [[5, 0, 3, 0, 4, 2]], [[0]], [[1]], [[2]], [[1, 3, 5]],
             [[7, 7, 7, 8]], [[8, 7, 7, 7]], [[2, 2, 2]], [[6, 4, 4, 6]], [[1, 3, 5, 0]],
             [[10, 9, 8, 7, 6, 5, 4]], [[3, 1000, 5, 1000]], [[1, 1, 1, 1, 2]]]
    for _ in range(150):
        n = rng.randint(1, 30)
        hi = rng.choice([3, 10, 100, 10 ** 6])
        arr = [rng.randint(0, hi) for _ in range(n)]
        if rng.random() < 0.15:
            arr = [2 * rng.randint(0, hi) + 1 for _ in range(n)]  # all odd
        cases.append([arr])
    cases.append([[rng.randint(0, 10 ** 6) for _ in range(10000)]])
    cases.append([[2 * rng.randint(0, 10 ** 6) + 1 for _ in range(9999)] + [10 ** 6]])
    cases.append([[2 * rng.randint(1, 10 ** 6) for _ in range(10000)]])
    cases.append([list(range(10000, 0, -1))])
    return cases


# ---------------------------------------------------------------------------------------
# P079 decimal_to_binary
# ---------------------------------------------------------------------------------------

def ref_P079(n):
    return "db" + bin(n)[2:] + "db"


def gen_P079():
    rng = random.Random(1079)
    cases = [[15], [32], [0], [1], [2], [3], [255], [256], [1023], [2 ** 31], [2 ** 40 - 1]]
    cases += [[i] for i in range(4, 70)]
    for _ in range(60):
        cases.append([rng.choice([rng.randint(0, 10 ** 4), rng.randint(0, 10 ** 9),
                                  rng.randint(0, 2 ** 64)])])
    return cases


# ---------------------------------------------------------------------------------------
# P087 get_row
# ---------------------------------------------------------------------------------------

def ref_P087(lst, x):
    res = []
    for i, row in enumerate(lst):
        for j in range(len(row) - 1, -1, -1):
            if row[j] == x:
                res.append((i, j))
    return res


def gen_P087():
    rng = random.Random(1087)
    cases = [[[[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1], [[], 1],
             [[[], [1], [1, 2, 3]], 3], [[[1]], 1], [[[1]], 2], [[[]], 1], [[[], [], []], 1],
             [[[1, 1, 1], [1, 1], [1]], 1], [[[0, 0], [0]], 0], [[[5, 4], [3, 5, 5]], 5],
             [[[1, 2], [3, 4]], 9], [[[-1, 2, -1], [-1]], -1]]
    for _ in range(250):
        nrows = rng.randint(0, 8)
        hi = rng.choice([2, 4, 9])
        lst = [[rng.randint(0, hi) for _ in range(rng.randint(0, 8))] for _ in range(nrows)]
        x = rng.randint(0, hi + 1)
        cases.append([lst, x])
    lst = [[rng.randint(0, 3) for _ in range(rng.randint(0, 300))] for _ in range(100)]
    cases.append([lst, 2])
    return cases


# ---------------------------------------------------------------------------------------
# P091 is_bored
# ---------------------------------------------------------------------------------------

def ref_P091(s):
    cnt = 0
    for piece in re.split(r"[.?!]", s):
        words = piece.split()
        if words and words[0] == "I":
            cnt += 1
    return cnt


_P091_WORDS = ["Hello", "world", "The", "sky", "is", "blue", "sun", "shining", "love", "this",
               "weather", "It", "Is", "In", "Ice", "Island", "Idea", "i", "bIt", "walk", "You",
               "and", "think", "we", "feel", "good", "today", "will", "kill", "Ill", "Ik", "A",
               "a", "Instead", "Iris"]


def gen_P091():
    rng = random.Random(1091)
    cases = [["Hello world"], ["The sky is blue. The sun is shining. I love this weather"],
             ["Is the sky blue?"], ["I love It !"], ["bIt"],
             ["I feel good today. I will be productive. will kill It"],
             ["You and I are going for a walk"], [""], ["I am bored"], ["I am bored."],
             ["I am. I am? I am!"], ["Hi. i am here. I am here"], ["It is. In it. Ice."],
             ["Wow! I see. You and I know. I do."]]
    terms = [".", "?", "!", ".", "?", "!", "...", "?!", "!!"]
    for _ in range(300):
        nsent = rng.randint(1, 6)
        parts = []
        for k in range(nsent):
            p_i = rng.choice([0.2, 0.5, 0.8])
            if rng.random() < p_i:
                first = ["I"]
                nrest = rng.randint(1, 5)  # never a lone "I" sentence
            else:
                first = [rng.choice(_P091_WORDS)]
                nrest = rng.randint(0, 5)
            rest = []
            for _ in range(nrest):
                w = "I" if rng.random() < 0.2 else rng.choice(_P091_WORDS)
                if w != "I" and rng.random() < 0.1:
                    w += ","
                rest.append(w)
            sent = " ".join(first + rest)
            last = (k == nsent - 1)
            if last and rng.random() < 0.4:
                parts.append(sent)  # last sentence without terminator
            else:
                parts.append(sent + rng.choice(terms))
        cases.append([" ".join(parts)])
    return cases


# ---------------------------------------------------------------------------------------
# P097 multiply
# ---------------------------------------------------------------------------------------

def ref_P097(a, b):
    return (abs(a) % 10) * (abs(b) % 10)


def gen_P097():
    rng = random.Random(1097)
    cases = [[148, 412], [19, 28], [2020, 1851], [14, -15], [76, 67], [17, 27], [0, 1], [0, 0],
             [9, 9], [-9, -9], [-19, 28], [10, 10], [-10, 5], [5, -5], [123456789, 987654321],
             [-1, 1], [1, 1]]
    for _ in range(150):
        r = rng.choice([20, 1000, 10 ** 6, 10 ** 12])
        cases.append([rng.randint(-r, r), rng.randint(-r, r)])
    return cases


# ---------------------------------------------------------------------------------------
# P108 count_nums
# ---------------------------------------------------------------------------------------

def _signed_digit_sum(n):
    s = str(abs(n))
    v = sum(int(c) for c in s)
    if n < 0:
        v -= 2 * int(s[0])
    return v


def ref_P108(arr):
    return sum(1 for n in arr if _signed_digit_sum(n) > 0)


def gen_P108():
    rng = random.Random(1108)
    cases = [[[]], [[-1, 11, -11]], [[1, 1, 2]], [[-1, -2, 0]], [[0]], [[-10]], [[-12]], [[-100]],
             [[-101]], [[10]], [[-1, -1, 14, -12]], [[12, 23, 34, -45, -56, 0]], [[1]], [[-1]],
             [[-123, 123, -999, 999]], [[-20, -11, -10, -19, -21]]]
    for _ in range(170):
        n = rng.randint(0, 15)
        r = rng.choice([12, 100, 2000, 10 ** 9, 10 ** 15])
        cases.append([[rng.randint(-r, r) for _ in range(n)]])
    cases.append([[rng.randint(-10 ** 6, 10 ** 6) for _ in range(500)]])
    return cases


# ---------------------------------------------------------------------------------------
# P117 select_words
# ---------------------------------------------------------------------------------------

def ref_P117(s, n):
    return [w for w in s.split() if sum(1 for c in w if c not in _VOWELS) == n]


def gen_P117():
    rng = random.Random(1117)
    cases = [["Mary had a little lamb", 4], ["Mary had a little lamb", 3], ["simple white space", 2],
             ["Hello world", 4], ["Uncle sam", 3], ["", 4], ["a b c d e f", 1], ["", 1],
             ["Hello world", 5], ["Hello world", 1], ["yyy", 3], ["Yes", 2], ["AEIOU xyz", 3],
             ["aeiou", 1], ["BCDFG", 5], ["the quick brown fox", 3], ["the quick brown fox", 2]]
    wordpool = ["Mary", "had", "a", "little", "lamb", "simple", "white", "space", "Hello", "world",
                "Uncle", "sam", "I", "Yo", "rhythm", "sky", "Queue", "AEIOU", "xyz", "bcd",
                "Strengths", "oOo", "Ant", "ant", "Eat", "my"]
    for _ in range(300):
        nw = rng.randint(0, 8)
        words = []
        for _ in range(nw):
            if rng.random() < 0.5:
                words.append(rng.choice(wordpool))
            else:
                words.append(_rstr(rng, _LETTERS, 1, 9))
        n = rng.randint(1, 6)
        if rng.random() < 0.3:
            seps = [" " * rng.randint(1, 3) for _ in range(nw + 1)]
            s = seps[0] * rng.randint(0, 1)
            for w, sp in zip(words, seps[1:]):
                s += w + sp
        else:
            s = " ".join(words)
        cases.append([s, n])
    return cases


# ---------------------------------------------------------------------------------------
# P122 add_elements
# ---------------------------------------------------------------------------------------

def ref_P122(arr, k):
    return sum(x for x in arr[:k] if abs(x) < 100)


def _p122_value(rng):
    # Negative numbers with 2 digits (-10..-99) are deliberately never generated: the
    # statement does not say whether the minus sign counts as a "digit" (see DECISIONS.md).
    m = rng.random()
    if m < 0.25:
        return rng.randint(0, 9)
    if m < 0.5:
        return rng.randint(10, 99)
    if m < 0.65:
        return rng.randint(100, 999)
    if m < 0.75:
        return rng.randint(1000, 10 ** 6)
    if m < 0.85:
        return rng.randint(-9, -1)
    return rng.randint(-10 ** 6, -100)


def gen_P122():
    rng = random.Random(1122)
    cases = [[[111, 21, 3, 4000, 5, 6, 7, 8, 9], 4], [[1], 1], [[1, -2, -3, 41, 57, 76, 87, 88, 99], 3],
             [[111, 121, 3, 4000, 5, 6], 2], [[11, 21, 3, 90, 5, 6, 7, 8, 9], 4],
             [[111, 21, 3, 4000, 5, 6, 7, 8, 9], 4], [[100], 1], [[99], 1], [[0], 1], [[-5], 1],
             [[-100], 1], [[5, 100, 5], 3], [[5, 100, 5], 2], [[999, 10, 99, 100, 9], 5],
             [[10, 20, 30], 1], [[10, 20, 30], 3], [[1000, 2000], 2]]
    for _ in range(200):
        n = rng.randint(1, 20)
        arr = [_p122_value(rng) for _ in range(n)]
        cases.append([arr, rng.randint(1, n)])
    arr = [_p122_value(rng) for _ in range(100)]
    cases.append([arr, 100])
    cases.append([arr, 57])
    cases.append([arr, 1])
    return cases


# ---------------------------------------------------------------------------------------
# P129 minPath
# ---------------------------------------------------------------------------------------

def ref_P129(grid, k):
    n = len(grid)
    pos = None
    for i in range(n):
        for j in range(n):
            if grid[i][j] == 1:
                pos = (i, j)
    i, j = pos
    m = min(grid[i + di][j + dj] for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1))
            if 0 <= i + di < n and 0 <= j + dj < n)
    return [1 if t % 2 == 0 else m for t in range(k)]


def _rand_grid(rng, n):
    vals = list(range(1, n * n + 1))
    rng.shuffle(vals)
    return [vals[r * n:(r + 1) * n] for r in range(n)]


def gen_P129():
    rng = random.Random(1129)
    cases = [[[[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3], [[[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1],
             [[[1, 2, 3], [4, 5, 6], [7, 8, 9]], 1], [[[1, 3], [4, 2]], 10],
             [[[1, 2], [3, 4]], 2], [[[4, 3], [2, 1]], 5], [[[2, 4], [3, 1]], 6],
             [[[6, 4, 13, 10], [5, 7, 12, 1], [3, 16, 11, 15], [8, 14, 9, 2]], 7],
             [[[8, 14, 9, 2], [6, 4, 13, 15], [5, 7, 1, 12], [3, 10, 11, 16]], 5],
             [[[11, 8, 7, 2], [5, 16, 14, 4], [9, 3, 15, 6], [12, 13, 10, 1]], 9],
             [[[12, 13, 10, 1], [9, 3, 15, 6], [5, 16, 14, 4], [11, 8, 7, 2]], 12],
             [[[2, 7, 4], [3, 1, 5], [6, 8, 9]], 8], [[[6, 1, 5], [3, 8, 9], [2, 7, 4]], 8],
             [[[1, 10, 4, 11, 12], [14, 2, 15, 5, 9], [3, 6, 20, 21, 7], [13, 19, 25, 22, 8],
               [16, 23, 17, 24, 18]], 5]]
    for _ in range(200):
        n = rng.randint(2, 6)
        k = rng.choice([rng.randint(1, 5), rng.randint(1, 10), rng.randint(1, 10)])
        cases.append([_rand_grid(rng, n), k])
    for n, k in ((2, 11), (3, 17), (4, 25), (3, 40), (5, 60), (2, 100), (4, 99)):
        cases.append([_rand_grid(rng, n), k])
    return cases


# ---------------------------------------------------------------------------------------
# P140 fix_spaces
# ---------------------------------------------------------------------------------------

def ref_P140(text):
    text = re.sub(r" {3,}", "-", text)
    return text.replace(" ", "_")


def gen_P140():
    rng = random.Random(1140)
    cases = [["Example"], ["Example 1"], [" Example 2"], [" Example   3"], [""], [" "], ["  "], ["   "],
             ["    "], ["a b"], ["a  b"], ["a   b"], ["a    b"], ["a b  c   d    e"], ["abc  "],
             ["abc   "], ["  abc"], ["   abc"], ["a_b c-d"], ["a - b"], ["a _ b"], ["  a  b  "],
             ["   a   b   "], ["Mudasir Hanif "], ["Yellow Yellow  Dirty  Fellow"],
             ["Exa   mple"], ["-Exa 1 2 2 mple"]]
    alpha = "abcXYZ019.,;!?_-"
    for _ in range(300):
        parts = []
        for _ in range(rng.randint(0, 10)):
            if rng.random() < 0.5:
                parts.append(" " * rng.choice([1, 1, 2, 3, 4, 7]))
            else:
                parts.append(_rstr(rng, alpha, 1, 4))
        cases.append(["".join(parts)])
    cases.append([("ab" + " " * 5 + "c ") * 60])
    return cases


# ---------------------------------------------------------------------------------------
# P142 sum_squares
# ---------------------------------------------------------------------------------------

def ref_P142(lst):
    tot = 0
    for i, v in enumerate(lst):
        if i % 3 == 0:
            tot += v * v
        elif i % 4 == 0:
            tot += v ** 3
        else:
            tot += v
    return tot


def gen_P142():
    rng = random.Random(1142)
    cases = [[[1, 2, 3]], [[]], [[-1, -5, 2, -1, -5]], [[1, 1, 1, 1, 1]], [[0]], [[3]], [[-3]],
             [[1, 2]], [[1, 2, 3, 4]], [[1, 2, 3, 4, 5]], [[-16, -9, -2, 36, 36, 26, -20, 25, -40, 20, -4, 12, -26, 35, 37]],
             [[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]], [[2] * 13], [[-2] * 13],
             [[1, -2, 3, -4, 5, -6, 7, -8, 9]]]
    for _ in range(180):
        n = rng.randint(0, 30)
        r = rng.choice([3, 10, 100, 10 ** 5])
        cases.append([[rng.randint(-r, r) for _ in range(n)]])
    cases.append([[rng.randint(-1000, 1000) for _ in range(500)]])
    return cases


# ---------------------------------------------------------------------------------------
# P148 bf
# ---------------------------------------------------------------------------------------

_PLANETS = ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"]


def ref_P148(p1, p2):
    if p1 not in _PLANETS or p2 not in _PLANETS:
        return ()
    i, j = _PLANETS.index(p1), _PLANETS.index(p2)
    lo, hi = min(i, j), max(i, j)
    return tuple(_PLANETS[lo + 1:hi])


def gen_P148():
    cases = [[a, b] for a in _PLANETS for b in _PLANETS]
    for a, b in [["Jupiter", "Neptune"], ["Earth", "Mercury"], ["Mercury", "Uranus"],
                 ["Neptune", "Mercury"], ["Pluto", "Mercury"], ["Mercury", "Pluto"], ["Pluto", "Pluto"],
                 ["Earth", "Sun"], ["Sun", "Earth"], ["", ""], ["", "Earth"], ["Earth", ""],
                 ["Moon", "Earth"], ["Earth Mars", "Venus"], ["Mercury ", "Neptune"],
                 ["Neptune", "Neptune"], ["Mercury", "Mercury"], ["Saturn", "Earth"],
                 ["Uranus", "Venus"], ["Jupiter", "Makemake"], ["Ceres", "Haumea"]]:
        cases.append([a, b])
    return cases


# ---------------------------------------------------------------------------------------
# P150 x_or_y
# ---------------------------------------------------------------------------------------

def ref_P150(n, x, y):
    return x if _is_prime(n) else y


def gen_P150():
    rng = random.Random(1150)
    cases = [[7, 34, 12], [15, 8, 5], [3, 33, 5212], [1259, 3, 52], [7919, -1, 12], [3609, 1245, 583],
             [91, 56, 129], [6, 34, 1234], [1, 2, 0], [2, 2, 0]]
    ns = list(range(1, 130)) + [169, 221, 289, 361, 529, 561, 841, 961, 1105, 1681, 2047, 3481,
                                7921, 10201, 10403, 104729, 104730, 1000003, 999983]
    for n in ns:
        x, y = rng.randint(-100, 100), rng.randint(-100, 100)
        if x == y:
            y += 1
        cases.append([n, x, y])
    for _ in range(40):
        n = rng.randint(1, 50000)
        x, y = rng.randint(-1000, 1000), rng.randint(-1000, 1000)
        if x == y:
            y += 1
        cases.append([n, x, y])
    return cases


# ---------------------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------------------

# task id -> (function name, reference, generator, wall-clock timeout in seconds)
_TASKS = {
    "P001": ("separate_paren_groups", ref_P001, gen_P001, 10),
    "P003": ("below_zero", ref_P003, gen_P003, 10),
    "P021": ("rescale_to_unit", ref_P021, gen_P021, 10),
    "P044": ("change_base", ref_P044, gen_P044, 10),
    "P045": ("triangle_area", ref_P045, gen_P045, 10),
    "P049": ("modp", ref_P049, gen_P049, 15),
    "P051": ("remove_vowels", ref_P051, gen_P051, 10),
    "P068": ("pluck", ref_P068, gen_P068, 10),
    "P079": ("decimal_to_binary", ref_P079, gen_P079, 10),
    "P087": ("get_row", ref_P087, gen_P087, 10),
    "P091": ("is_bored", ref_P091, gen_P091, 10),
    "P097": ("multiply", ref_P097, gen_P097, 10),
    "P108": ("count_nums", ref_P108, gen_P108, 10),
    "P117": ("select_words", ref_P117, gen_P117, 10),
    "P122": ("add_elements", ref_P122, gen_P122, 10),
    "P129": ("minPath", ref_P129, gen_P129, 12),
    "P140": ("fix_spaces", ref_P140, gen_P140, 10),
    "P142": ("sum_squares", ref_P142, gen_P142, 10),
    "P148": ("bf", ref_P148, gen_P148, 10),
    "P150": ("x_or_y", ref_P150, gen_P150, 15),
}


def _strip_fence(code):
    """Tolerate a submission that is wrapped in one markdown code fence."""
    t = code.strip()
    if t.startswith("```") and t.endswith("```") and len(t) >= 6:
        lines = t.split("\n")
        if len(lines) >= 2 and lines[-1].strip() == "```":
            return "\n".join(lines[1:-1])
    return code


def _verify(task_id, code):
    spec = _TASKS.get(task_id)
    if spec is None or not isinstance(code, str):
        return "FAIL"
    fn, ref, gen, timeout = spec
    code = _strip_fence(code)
    cases = gen()
    expected = [ref(*c) for c in cases]
    res = _run_submission(code, fn, cases, timeout)
    if not res or res.get("status") != "done":
        return "FAIL"
    results = res.get("results")
    if not isinstance(results, list) or len(results) != len(cases):
        return "FAIL"
    for r, exp in zip(results, expected):
        if r[0] != "ok":
            return "FAIL"
        if not _same(_decode(r[1]), exp):
            return "FAIL"
    return "PASS"


def verify(task_id, code):
    try:
        return _verify(task_id, code)
    except BaseException:
        if os.environ.get("VERIFIER_DEBUG"):
            raise
        return "FAIL"
