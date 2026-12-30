"""Hidden grader for the function-level tasks (see DECISIONS.md for per-task decisions).

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design
------
* The submission is never executed in this process.  A fresh subprocess
  (``sys.executable``) runs a small runner script that exec()s the submission, calls
  the requested function on every test input and writes the *outputs only* to a result
  file (type-preserving tagged JSON, no pickle).
* All expected values are computed here, in the grader process, by independent oracle
  implementations written from the problem statements; the subprocess never sees them.
* Any crash / wrong value / wrong type / timeout / missing function => "FAIL".
* ``verify`` never raises.
"""
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction

TIMEOUT_S = 15.0          # wall-clock limit for the whole submission run
MEM_LIMIT_BYTES = 4 * 1024 ** 3
RECURSION_LIMIT = 10000   # generous, so that plain recursive solutions are not penalised

# --------------------------------------------------------------------------------------
# Runner executed inside the subprocess
# --------------------------------------------------------------------------------------
_RUNNER_SRC_TEMPLATE = r'''
import sys, os, json, types, typing

def _enc(x, depth=0):
    if depth > 200:
        raise ValueError("too deep")
    if x is None:
        return {"t": "n"}
    if isinstance(x, bool):
        return {"t": "b", "v": bool(x)}
    mod = type(x).__module__
    if mod == "numpy" or (isinstance(mod, str) and mod.startswith("numpy")):
        if hasattr(x, "tolist"):
            return _enc(x.tolist(), depth + 1)
    if isinstance(x, int):
        return {"t": "i", "v": int(x)}
    if isinstance(x, float):
        return {"t": "f", "v": repr(float(x))}
    if isinstance(x, str):
        return {"t": "s", "v": str(x)}
    if isinstance(x, tuple):
        return {"t": "t", "v": [_enc(e, depth + 1) for e in x]}
    if isinstance(x, list):
        return {"t": "l", "v": [_enc(e, depth + 1) for e in x]}
    if isinstance(x, dict):
        return {"t": "d", "v": [[_enc(k, depth + 1), _enc(v, depth + 1)] for k, v in x.items()]}
    return {"t": "x", "v": type(x).__name__}

def _dec(o):
    t = o["t"]
    if t == "n":
        return None
    if t in ("b", "i", "s"):
        return o["v"]
    if t == "f":
        return float(o["v"])
    if t == "l":
        return [_dec(e) for e in o["v"]]
    if t == "t":
        return tuple(_dec(e) for e in o["v"])
    if t == "d":
        return {_dec(k): _dec(v) for k, v in o["v"]}
    raise ValueError("bad tag")

def main():
    code_path, cases_path, out_path, fname = sys.argv[1:5]
    jdumps = json.dumps
    jloads = json.loads
    result = {"ok": False, "results": [], "error": ""}

    def finish():
        with open(out_path, "w", encoding="utf-8") as fo:
            fo.write(jdumps(result))

    try:
        with open(cases_path, encoding="utf-8") as f:
            cases = jloads(f.read())
        with open(code_path, encoding="utf-8", errors="replace") as f:
            code = f.read()
        devnull = open(os.devnull, "w")
        sys.stdout = devnull
        if not os.environ.get("VERIFIER_DEBUG"):
            sys.stderr = devnull
        sys.setrecursionlimit(RECURSION_LIMIT_PLACEHOLDER)
        mod = types.ModuleType("solution")
        for name in getattr(typing, "__all__", []):
            try:
                setattr(mod, name, getattr(typing, name))
            except Exception:
                pass
        sys.modules["solution"] = mod
        exec(compile(code, "<submission>", "exec"), mod.__dict__)
        fn = mod.__dict__.get(fname)
        if not callable(fn):
            result["error"] = "function not defined"
            finish()
            return
        for c in cases:
            args = [_dec(a) for a in c]
            r = fn(*args)
            result["results"].append(_enc(r))
        result["ok"] = True
    except BaseException as e:  # noqa
        result["error"] = "%s: %s" % (type(e).__name__, str(e)[:200])
        if os.environ.get("VERIFIER_DEBUG"):
            import traceback
            traceback.print_exc(file=sys.__stderr__)
    try:
        finish()
    except BaseException:
        pass

main()
'''
_RUNNER_SRC = _RUNNER_SRC_TEMPLATE.replace("RECURSION_LIMIT_PLACEHOLDER", str(RECURSION_LIMIT))

# --------------------------------------------------------------------------------------
# Type-preserving (de)serialisation shared with the runner protocol
# --------------------------------------------------------------------------------------


def _enc(x):
    if x is None:
        return {"t": "n"}
    if isinstance(x, bool):
        return {"t": "b", "v": x}
    if isinstance(x, int):
        return {"t": "i", "v": x}
    if isinstance(x, float):
        return {"t": "f", "v": repr(x)}
    if isinstance(x, str):
        return {"t": "s", "v": x}
    if isinstance(x, tuple):
        return {"t": "t", "v": [_enc(e) for e in x]}
    if isinstance(x, list):
        return {"t": "l", "v": [_enc(e) for e in x]}
    if isinstance(x, dict):
        return {"t": "d", "v": [[_enc(k), _enc(v)] for k, v in x.items()]}
    raise TypeError("cannot encode %r" % (type(x),))


class _Bad:
    """Placeholder for an output of an unsupported type (never equal to anything)."""

    def __eq__(self, other):
        return False

    __hash__ = None


def _dec(o):
    t = o["t"]
    if t == "n":
        return None
    if t in ("b", "i", "s"):
        return o["v"]
    if t == "f":
        return float(o["v"])
    if t == "l":
        return [_dec(e) for e in o["v"]]
    if t == "t":
        return tuple(_dec(e) for e in o["v"])
    if t == "d":
        return {_dec(k): _dec(v) for k, v in o["v"]}
    return _Bad()


def strict_equal(a, b):
    """Equality that also requires identical types (int != float != bool, list != tuple)."""
    if type(a) is not type(b):
        return False
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(strict_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        if len(a) != len(b):
            return False
        for k, v in a.items():
            if k not in b or not strict_equal(v, b[k]):
                return False
        return True
    if isinstance(a, float):
        return a == b or (math.isnan(a) and math.isnan(b))
    return a == b


# --------------------------------------------------------------------------------------
# Sandboxed execution
# --------------------------------------------------------------------------------------


def _limits():
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (MEM_LIMIT_BYTES, MEM_LIMIT_BYTES))
        resource.setrlimit(resource.RLIMIT_CPU, (int(TIMEOUT_S) + 5, int(TIMEOUT_S) + 5))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024 * 1024, 64 * 1024 * 1024))
    except Exception:
        pass


def _kill_group(proc):
    try:
        os.killpg(proc.pid, 9)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def run_submission(code, fname, cases, timeout=TIMEOUT_S):
    """Run `fname` of the submission on every case (list of arg lists).

    Returns (results, error): results is the list of decoded outputs (None on failure),
    error is a string ('' on success).
    """
    tmp = tempfile.mkdtemp(prefix="vfy_")
    try:
        sub_dir = os.path.join(tmp, "files")
        work_dir = os.path.join(tmp, "work")
        os.mkdir(sub_dir)
        os.mkdir(work_dir)
        runner = os.path.join(sub_dir, "runner.py")
        code_path = os.path.join(sub_dir, "submission.txt")
        cases_path = os.path.join(sub_dir, "cases.json")
        out_path = os.path.join(sub_dir, "out.json")
        with open(runner, "w", encoding="utf-8") as f:
            f.write(_RUNNER_SRC)
        with open(code_path, "w", encoding="utf-8", errors="replace") as f:
            f.write(code)
        with open(cases_path, "w", encoding="utf-8") as f:
            f.write(json.dumps([[_enc(a) for a in c] for c in cases]))
        env = dict(os.environ)
        for k in ("PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONBREAKPOINT"):
            env.pop(k, None)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            env[k] = "1"
        err_target = None if os.environ.get("VERIFIER_DEBUG") else subprocess.DEVNULL
        proc = subprocess.Popen(
            [sys.executable or "python3", runner, code_path, cases_path, out_path, fname],
            cwd=work_dir, env=env,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=err_target,
            start_new_session=True, preexec_fn=_limits,
        )
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_group(proc)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
            return None, "timeout"
        finally:
            _kill_group(proc)
        if not os.path.exists(out_path):
            return None, "no output (crash/exit)"
        with open(out_path, encoding="utf-8", errors="replace") as f:
            data = json.loads(f.read())
        if not data.get("ok"):
            return None, data.get("error") or "failed"
        res = data["results"]
        if len(res) != len(cases):
            return None, "result count mismatch"
        return [_dec(r) for r in res], ""
    except Exception as e:  # grader-side problem => treat as failure
        return None, "grader error: %r" % (e,)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# --------------------------------------------------------------------------------------
# Oracles (written from the statements) and test-case generators
# --------------------------------------------------------------------------------------

WORDS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine']


def _rng(task):
    return random.Random("grader-" + task)


# ---- P015 -----------------------------------------------------------------------------
def p015_cases():
    r = _rng("P015")
    ns = list(range(0, 41)) + [50, 99, 100, 101, 500, 1000, 2000]
    ns += [r.randint(41, 3000) for _ in range(8)]
    return [[n] for n in ns]


def p015_oracle(n):
    return " ".join(str(i) for i in range(n + 1))


# ---- P019 -----------------------------------------------------------------------------
def p019_cases():
    r = _rng("P019")
    cs = [['three one five'], [''], ['zero'], ['nine'], ['nine zero'], ['zero nine'],
          ['one one one'], ['two one two one'],
          [' '.join(WORDS)], [' '.join(reversed(WORDS))],
          ['five four three two one zero'], ['nine eight seven six five four three two one zero'],
          ['four four zero zero nine nine']]
    for w in WORDS:
        cs.append([w])
    for _ in range(40):
        k = r.randint(1, 30)
        cs.append([' '.join(r.choice(WORDS) for _ in range(k))])
    for _ in range(10):
        k = r.randint(1, 10)
        cs.append([' '.join(r.sample(WORDS, k))])
    k = 300
    cs.append([' '.join(r.choice(WORDS) for _ in range(k))])
    return cs


def p019_oracle(s):
    return " ".join(sorted(s.split(), key=WORDS.index))


# ---- P028 -----------------------------------------------------------------------------
def p028_cases():
    r = _rng("P028")
    cs = [[[]], [['']], [['a', 'b', 'c']], [['', 'a', '']], [['hello', ' ', 'world']],
          [['abc']], [['', '', '']], [['x'] * 50], [['ab\n', 'cd\t', ' ef']],
          [['é', '中文', 'z']], [['Hello, ', 'World', '!']],
          [['1', '2', '3', '4', '5', '6', '7', '8', '9', '10']],
          [['a' * 1000, 'b' * 1000]], [['a' * 100000]]]
    alpha = 'abcXYZ019 _-,.'
    for _ in range(25):
        k = r.randint(0, 40)
        cs.append([[''.join(r.choice(alpha) for _ in range(r.randint(0, 8))) for _ in range(k)]])
    for k in (100, 250, 400):
        cs.append([[''.join(r.choice(alpha) for _ in range(r.randint(0, 5))) for _ in range(k)]])
    return cs


def p028_oracle(strings):
    return "".join(strings)


# ---- P035 -----------------------------------------------------------------------------
def p035_cases():
    r = _rng("P035")
    cs = [[[1, 2, 3]], [[5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10]], [[7]], [[-7]], [[0]],
          [[-5, -3, -9]], [[-1, -1, -1]], [[3, 3, 3]], [[10, 9, 8, 7]], [[1, 2, 3, 4, 5, 6]],
          [[0, -1]], [[-1, 0]], [[10 ** 20, 5, 10 ** 19]], [[-10 ** 20, -10 ** 19]],
          [[1.5, 2.5, -3.0]], [[-1.5, -0.5, -2.25]], [[0.1, 0.2, 0.3]], [[2.5]],
          [[1, 5, 5, 2]], [[5, 5, 1, 2]], [[4, 9, 9, 9, 1]]]
    for _ in range(25):
        k = r.randint(1, 40)
        cs.append([[r.randint(-100, 100) for _ in range(k)]])
    for _ in range(5):
        k = r.randint(1, 40)
        cs.append([[round(r.uniform(-50, 50), 3) for _ in range(k)]])
    cs.append([[r.randint(-10 ** 6, 10 ** 6) for _ in range(5000)]])
    cs.append([list(range(3000))])
    cs.append([list(range(3000, 0, -1))])
    return cs


def p035_oracle(l):
    return max(l)


# ---- P043 -----------------------------------------------------------------------------
def p043_oracle(l):
    seen = set()
    for x in l:
        if -x in seen:
            return True
        seen.add(x)
    return False


def p043_cases():
    r = _rng("P043")
    cs = [[[1, 3, 5, 0]], [[1, 3, -2, 1]], [[1, 2, 3, 7]], [[2, 4, -5, 3, 5, 7]], [[1]], [[]],
          [[0]], [[0, 0]], [[0, 1, 2, 3]], [[-1, 1]], [[1, -1]], [[5, -5, 5]], [[2, 2, -4]],
          [[3, 3, 3]], [[-3, -3]], [[0, 5, 7]], [[5, 0, 0]], [[1, 2, 3, 4, 5, -6]],
          [[10, 20, 30, -20]], [[-10, -20, -30, 40]], [[7, 7, -7]], [[-7, 7]],
          [[1000000, -1000000]], [[1000000, -999999]], [[1, 2, 3, 4, -5, 5]],
          [[4, 1, 3, 2, -1, -4]], [[-1, -2, -3]], [[1, 2, 3]],
          [[0, 0, 0]], [[1, 0, -1, 0]]]
    for _ in range(60):
        k = r.randint(0, 12)
        cs.append([[r.randint(-6, 6) for _ in range(k)]])
    for _ in range(25):
        k = r.randint(2, 15)
        cs.append([[r.randint(1, 30) for _ in range(k)]])          # all positive -> False
    for _ in range(15):
        k = r.randint(2, 15)
        cs.append([[r.randint(-40, -1) for _ in range(k)]])        # all negative -> False
    for _ in range(15):
        k = r.randint(2, 25)
        cs.append([[r.randint(-1000, 1000) for _ in range(k)]])
    big = list(range(1, 1200))
    cs.append([big])                                               # False
    cs.append([big + [-1199]])                                     # True, pair at the end
    cs.append([big + [-1]])                                        # True
    cs.append([[x * 2 + 1 for x in range(1000)] + [0]])            # False
    cs.append([[r.randint(1, 10 ** 9) for _ in range(1500)]])
    return cs


# ---- P047 -----------------------------------------------------------------------------
def p047_oracle(l):
    s = sorted(l)
    n = len(s)
    if n % 2 == 1:
        return s[n // 2]
    return (Fraction(s[n // 2 - 1]) + Fraction(s[n // 2])) / 2


def p047_cases():
    r = _rng("P047")
    cs = [[[3, 1, 2, 4, 5]], [[-10, 4, 6, 1000, 10, 20]], [[1]], [[5]], [[-5]], [[1, 2]],
          [[2, 1]], [[1, 3]], [[3, 1]], [[-1, 1]], [[0, 0]], [[7, 7, 7]], [[7, 7, 7, 7]],
          [[5, 3, 6, 10, 2, 9]], [[9, 8, 7, 6, 5, 4, 3, 2, 1]], [[9, 8, 7, 6, 5, 4, 3, 2]],
          [[1, 2, 3, 4]], [[4, 3, 2, 1]], [[1, 100, 2, 99, 3, 98]],
          [[1.5, 2.5, 3.5]], [[1.5, 2.5]], [[0.5, -0.5, 2.0, 4.0]], [[2.5]],
          [[-3, -1, -2]], [[-4, -3, -2, -1]], [[10 ** 12, 1, 10 ** 12 + 2]],
          [[1, 2, 2, 3, 3, 3]], [[0, 1, 0, 1]], [[1, 2, 3, 4, 100]], [[1, 2, 3, 4, 5, 6, 7]]]
    for _ in range(40):
        k = r.randint(1, 30)
        cs.append([[r.randint(-50, 50) for _ in range(k)]])
    for _ in range(10):
        k = r.randint(1, 20)
        cs.append([[r.randint(-1000, 1000) / 4 for _ in range(k)]])
    cs.append([[r.randint(-10 ** 6, 10 ** 6) for _ in range(1001)]])
    cs.append([[r.randint(-10 ** 6, 10 ** 6) for _ in range(1000)]])
    return cs


def p047_cmp(got, exp, inp):
    if isinstance(got, bool) or not isinstance(got, (int, float)):
        return False
    if isinstance(got, float) and (math.isnan(got) or math.isinf(got)):
        return False
    n = len(inp[0])
    if n % 2 == 1:
        # the middle element itself (int stays int, float stays float; int<->float tolerated)
        return Fraction(got) == Fraction(exp)
    e = float(exp)
    return abs(float(got) - e) <= 1e-9 * max(1.0, abs(e))


# ---- P053 -----------------------------------------------------------------------------
def p053_cases():
    r = _rng("P053")
    cs = [[2, 3], [5, 7], [0, 0], [0, 5], [5, 0], [-1, 1], [1, -1], [-3, -4], [-10, 3], [3, -10],
          [100, 200], [10 ** 15, 1], [10 ** 30, 10 ** 30], [-10 ** 30, 5], [2 ** 63, 2 ** 63],
          [123456789, 987654321], [-2 ** 31, 2 ** 31 - 1]]
    for _ in range(40):
        cs.append([r.randint(-1000, 1000), r.randint(-1000, 1000)])
    for _ in range(20):
        cs.append([r.randint(-10 ** 12, 10 ** 12), r.randint(-10 ** 12, 10 ** 12)])
    return cs


def p053_oracle(x, y):
    return x + y


# ---- P055 -----------------------------------------------------------------------------
def p055_cases():
    return [[n] for n in range(0, 31)] + [[10], [8], [1], [11], [12], [30]]


def p055_oracle(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


# ---- P064 -----------------------------------------------------------------------------
def p064_oracle(s):
    c = sum(1 for ch in s.lower() if ch in "aeiou")
    if s and s[-1] in "yY":
        c += 1
    return c


def p064_cases():
    r = _rng("P064")
    words = ["abcde", "ACEDY", "", "a", "y", "Y", "yy", "YY", "key", "keY", "bye", "bYe", "Alone",
             "hello", "world", "amazing", "YET", "system", "analysis", "rhythm", "sky", "SKY",
             "fly", "sly", "yellow", "Yellow", "YELLOW", "yay", "AEIOU", "aeiou", "AEIOUY", "aeiouy",
             "bcdfg", "BCDFG", "xyz", "xyzy", "happy", "HAPPY", "Happy", "mystery", "EYE", "eye",
             "queue", "QUEUE", "strengths", "syzygy", "SYZYGY", "cwm", "hymn", "myth", "abstemiously",
             "yesterday", "boy", "BOY", "Boy", "yyyy", "ay", "ya", "Ey", "eY", "uuuuu", "ooooy",
             "supercalifragilisticexpialidocious", "pneumonoultramicroscopicsilicovolcanoconiosis"]
    cs = [[w] for w in words]
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for _ in range(80):
        k = r.randint(1, 15)
        cs.append([''.join(r.choice(letters) for _ in range(k))])
    for _ in range(40):                      # y-heavy words
        k = r.randint(1, 10)
        cs.append([''.join(r.choice("yYaeiouAEIOUbc") for _ in range(k))])
    cs.append(["a" * 2000 + "y"])
    cs.append(["y" * 500])
    return cs


# ---- P075 -----------------------------------------------------------------------------
def p075_oracle(a):
    n = a
    cnt = 0
    d = 2
    while d * d <= n:
        while n % d == 0:
            n //= d
            cnt += 1
        d += 1
    if n > 1:
        cnt += 1
    return cnt == 3


def p075_cases():
    return [[a] for a in range(1, 100)] + [[30], [8], [27], [12], [60], [64], [99], [98], [90]]


# ---- P077 -----------------------------------------------------------------------------
def p077_cases():
    r = _rng("P077")
    vals = list(range(-300, 301))
    for k in list(range(-60, 61)):
        vals += [k ** 3, k ** 3 + 1, k ** 3 - 1]
    for k in (100, 101, 127, 128, 999, 1000, 1001, 4096, 9999, 10000, 12345, 65535, 65536,
              99999, 100000):
        for s in (1, -1):
            kk = k * s
            vals += [kk ** 3, kk ** 3 + 1, kk ** 3 - 1]
    for _ in range(60):
        k = r.randint(-100000, 100000)
        vals.append(k ** 3)
        vals.append(k ** 3 + r.choice([-2, -1, 1, 2]))
    for _ in range(40):
        vals.append(r.randint(-10 ** 15, 10 ** 15))
    vals += [1729, 180, 64, 1000, 0, 1, -1, 2, -2, 8, -8, 7, 9, 26, 27, 28, 63, 65, -63, -65, 124, 125, 126,
             215, 216, 217, 342, 343, 344, 511, 512, 513]
    seen = set()
    out = []
    for v in vals:
        if v not in seen:
            seen.add(v)
            out.append([v])
    return out


def _icbrt_is_cube(a):
    k = round(abs(a) ** (1 / 3))
    for c in (k - 1, k, k + 1):
        if c >= 0 and c ** 3 == abs(a):
            return True
    return False


def p077_oracle(a):
    return _icbrt_is_cube(a)


# ---- P095 -----------------------------------------------------------------------------
def p095_cases():
    cs = [
        [{"a": "apple", "b": "banana"}],
        [{"a": "apple", "A": "banana", "B": "banana"}],
        [{"a": "apple", 8: "banana"}],
        [{"Name": "John", "Age": "36", "City": "Houston"}],
        [{"STATE": "NC", "ZIP": "12345"}],
        [{}],
        [{"a": 1}], [{"A": 1}], [{"Ab": 1}], [{"aB": 1}], [{"abc": 1}], [{"ABC": 1}],
        [{"a": 1, "b": 2, "c": 3}], [{"A": 1, "B": 2, "C": 3}],
        [{"a": 1, "b": 2, "C": 3}], [{"A": 1, "B": 2, "c": 3}],
        [{"a": 1, "B": 2, "c": 3}], [{"A": 1, "b": 2, "C": 3}],
        [{"a": 1, "b": 2, "c": 3, "d": 4, "E": 5}],
        [{"A": 1, "B": 2, "C": 3, "D": 4, "e": 5}],
        [{"a": 1, "b": 2, "c": 3, "d": 4, "e": 5, "f": 6}],
        [{"p": "pineapple", 5: "banana", "a": "apple"}],
        [{"p": "pineapple", "a": "apple", 5: "banana"}],
        [{5: "banana", "p": "pineapple"}],
        [{1: "a", 2: "b"}], [{1: "a"}], [{0: 1}], [{None: 1}], [{None: 1, "a": 2}],
        [{"a": 1, None: 2}], [{"A": 1, None: 2}], [{(1, 2): 3}], [{True: 1}], [{1.5: 1}],
        [{"a": 1, 1.5: 2}], [{"A": 1, "B": 2, 3: 4}], [{"A": 1, "B": 2, "C": 3, 4: 4}],
        [{"first_name": "x", "last_name": "y"}], [{"FIRST_NAME": "x", "LAST_NAME": "y"}],
        [{"first_name": "x", "Last_Name": "y"}], [{"a1": 1, "b2": 2}], [{"A1": 1, "B2": 2}],
        [{"a1": 1, "B2": 2}], [{"key one": 1, "key two": 2}], [{"KEY ONE": 1, "KEY TWO": 2}],
        [{"key one": 1, "KEY TWO": 2}], [{"a": 1, "aa": 2, "aaa": 3, "aaaa": 4}],
        [{"zip": "1", "state": "NC", "city": "Houston", "name": "john", "age": "36"}],
        [{"ZIP": "1", "STATE": "NC", "CITY": "Houston", "NAME": "JOHN", "AGE": "36"}],
        [{"ZIP": "1", "STATE": "NC", "CITY": "Houston", "NAME": "JOHN", "Age": "36"}],
        [{"zip": "1", "state": "NC", "city": "Houston", "name": "john", "Age": "36"}],
        [{"Zip": "1", "State": "NC"}],
        [{"a": "Apple", "b": "BANANA"}],      # values' case must not matter
        [{"A": "apple", "B": "banana"}],
        [{"a": None, "b": None}],
        [{"x": [1, 2], "y": {"z": 1}}],
        [{"X": [1, 2], "Y": {"z": 1}}],
    ]
    return cs


def p095_oracle(d):
    if len(d) == 0:
        return False
    keys = list(d.keys())
    if not all(isinstance(k, str) for k in keys):
        return False
    return all(k.islower() for k in keys) or all(k.isupper() for k in keys)


# ---- P107 -----------------------------------------------------------------------------
def p107_cases():
    return [[n] for n in range(1, 1001)]


def p107_oracle(n):
    e = o = 0
    for x in range(1, n + 1):
        s = str(x)
        if s == s[::-1]:
            if x % 2 == 0:
                e += 1
            else:
                o += 1
    return (e, o)


# ---- P111 -----------------------------------------------------------------------------
def p111_cases():
    r = _rng("P111")
    cs = [['a b c'], ['a b b a'], ['a b c a b'], ['b b b b a'], [''], ['a'], ['z'], ['a a'],
          ['a a a a a'], ['a b'], ['b a'], ['a b c d e f g h i j k l m n o p q r s t u v w x y z'],
          ['x y z x y z x'], ['x y z x y z'], ['m m n n o'], ['m m n n o o o'],
          ['a b b c c c'], ['c c c b b a'], ['t e s t'], ['r e p e a t'],
          ['a a b b c c d d'], ['q'], ['q q q q q q q q q q q q q q q q q q q q'],
          ['h e l l o w o r l d']]
    for _ in range(60):
        k = r.randint(0, 25)
        alpha = r.choice(["ab", "abc", "abcd", "abcdefg", "abcdefghijklmnopqrstuvwxyz"])
        cs.append([' '.join(r.choice(alpha) for _ in range(k))])
    return cs


def p111_oracle(s):
    d = {}
    for ch in s.split(' ') if s else []:
        d[ch] = d.get(ch, 0) + 1
    if not d:
        return {}
    m = max(d.values())
    return {k: v for k, v in d.items() if v == m}


# ---- P116 -----------------------------------------------------------------------------
def p116_cases():
    r = _rng("P116")
    cs = [[[1, 5, 2, 3, 4]], [[1, 0, 2, 3, 4]], [[]], [[0]], [[5]], [[0, 0]], [[3, 3]],
          [[3, 2, 1]], [[1, 2, 3]], [[7, 6, 5, 4, 3, 2, 1, 0]], [[0, 1, 2, 3, 4, 5, 6, 7]],
          [[8, 4, 2, 1]], [[1, 2, 4, 8]], [[3, 5, 6, 9, 10, 12]], [[12, 10, 9, 6, 5, 3]],
          [[15, 14, 13, 12, 11, 10, 9, 8]], [[31, 16, 15, 8, 7, 4, 3, 2, 1]],
          [[2, 2, 1, 1, 3, 3, 4, 4]], [[1023, 1024, 511, 512]], [[10 ** 6, 2 ** 19, 2 ** 20 - 1]],
          [[5, 3, 4, 1, 2, 6, 7]], [[255, 256, 257]], [[0, 7, 0, 7, 1, 1]],
          [[63, 32, 31, 16, 15, 8, 7]], [[9, 5, 3, 6, 12, 10]]]
    for _ in range(40):
        k = r.randint(0, 20)
        cs.append([[r.randint(0, 64) for _ in range(k)]])
    for _ in range(15):
        k = r.randint(1, 30)
        cs.append([[r.randint(0, 10 ** 6) for _ in range(k)]])
    cs.append([[r.randint(0, 10 ** 9) for _ in range(2000)]])
    cs.append([[r.randint(0, 100) for _ in range(2000)]])
    return cs


def p116_oracle(arr):
    return sorted(arr, key=lambda x: (bin(x).count("1"), x))


# ---- P121 -----------------------------------------------------------------------------
def p121_cases():
    r = _rng("P121")
    cs = [[[5, 8, 7, 1]], [[3, 3, 3, 3, 3]], [[30, 13, 24, 321]], [[5, 9]], [[2, 4, 8]],
          [[30, 13, 23, 32]], [[3, 13, 2, 9]], [[1]], [[2]], [[0]], [[-1]], [[-2]], [[7]],
          [[2, 3]], [[3, 2]], [[1, 1]], [[1, 2, 3]], [[2, 1, 2]], [[1, 2, 3, 4, 5, 6, 7]],
          [[-3, 5, -7, 9, -11]], [[-3, -5, -7]], [[4, -5, 6, -7, 8]], [[0, 1, 0, 1, 0]],
          [[1, 0, 1, 0, 1, 0]], [[11, 22, 33, 44, 55, 66, 77, 88]], [[100001, 2, 100003]],
          [[2, 2, 2, 2, 3, 3, 3]], [[9, 9, 9, 9]], [[10 ** 12 + 1, 4, 10 ** 12 + 3]],
          [[-9, 8, -7, 6, -5, 4]]]
    for _ in range(50):
        k = r.randint(1, 20)
        cs.append([[r.randint(-20, 20) for _ in range(k)]])
    for _ in range(15):
        k = r.randint(1, 30)
        cs.append([[r.randint(0, 1000) for _ in range(k)]])
    cs.append([[r.randint(-1000, 1000) for _ in range(5000)]])
    return cs


def p121_oracle(lst):
    return sum(x for i, x in enumerate(lst) if i % 2 == 0 and x % 2 == 1)


# ---- P125 -----------------------------------------------------------------------------
def p125_cases():
    r = _rng("P125")
    cs = [["Hello world!"], ["Hello,world!"], ["abcdef"], [""], ["a"], ["b"], ["z"], ["A"], ["B"],
          ["ABC"], ["abc"], ["abcdefghijklmnopqrstuvwxyz"], ["ABCDEFGHIJKLMNOPQRSTUVWXYZ"],
          ["aaabb"], ["bbb"], ["1234"], ["!@#$%"], ["a1b2c3d4"], ["AbCdEf"], ["hello"],
          ["Hello,world"], ["a,b"], ["a,b,c"], ["one,two,three,four"], ["a b"], ["a b c"],
          ["hello world"], ["Hello, world"], ["a,b c"], ["a b,c"], ["x y,z w"],
          ["The quick brown fox"], ["The,quick,brown,fox"], ["Hello world, how are you"],
          ["ab,cd ef,gh"], ["a-b_c"], ["zyxwvutsrqponmlkjihgfedcba"], ["Zebra"], ["zEbRa"],
          ["xyz"], ["mnop"], ["ace"], ["bdf"], ["BDF"], ["bdfBDF"], ["a" * 100], ["b" * 101],
          ["abcdefg1234567"], ["lower UPPER"], ["lower,UPPER"], ["word1,word2"], ["word1 word2"],
          ["123,456"], ["1 2"], ["1,2,3,4,5"], ["a,B"], ["A,b,C"], ["x,y,z"]]
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!?.-_;:"
    for _ in range(30):                          # whitespace case (single spaces)
        k = r.randint(2, 6)
        ws = [''.join(r.choice(letters + ",") for _ in range(r.randint(1, 7))) for _ in range(k)]
        cs.append([' '.join(ws)])
    for _ in range(30):                          # comma case
        k = r.randint(2, 6)
        ws = [''.join(r.choice(letters) for _ in range(r.randint(1, 7))) for _ in range(k)]
        cs.append([','.join(ws)])
    for _ in range(40):                          # counting case
        cs.append([''.join(r.choice(letters) for _ in range(r.randint(1, 30)))])
    return cs


def p125_oracle(txt):
    if ' ' in txt:
        return txt.split(' ')
    if ',' in txt:
        return txt.split(',')
    return sum(1 for ch in txt if 'a' <= ch <= 'z' and (ord(ch) - ord('a')) % 2 == 1)


# ---- P131 -----------------------------------------------------------------------------
def p131_cases():
    r = _rng("P131")
    ns = list(range(1, 2001)) + [2468, 13579, 24680, 9999999, 11111111, 22222222, 123456789,
                                 987654321, 10 ** 9, 10 ** 12, 10 ** 12 + 1, 35, 53, 5, 7, 9, 99999,
                                 135, 531, 1357911, 80808, 80801, 18, 81, 357, 753, 3 ** 20]
    ns += [r.randint(2001, 10 ** 15) for _ in range(40)]
    ns += [int(''.join(r.choice('02468') for _ in range(r.randint(1, 15)))) or 2 for _ in range(10)]
    return [[n] for n in ns]


def p131_oracle(n):
    p = 1
    has = False
    for ch in str(n):
        d = int(ch)
        if d % 2 == 1:
            p *= d
            has = True
    return p if has else 0


# ---- P132 -----------------------------------------------------------------------------
def p132_oracle(s):
    """True iff '[[]]' is a subsequence, i.e. a valid bracket subsequence with nesting exists."""
    pat = "[[]]"
    k = 0
    for ch in s:
        if k < 4 and ch == pat[k]:
            k += 1
    return k == 4


def p132_cases():
    r = _rng("P132")
    cs = [['[[]]'], ['[]]]]]]][[[[[]'], ['[][]'], ['[]'], ['[[][]]'], ['[[]][['], [''], ['['], [']'],
          ['[[[[[[[['], [']]]]]]]]'], ['[[]'], ['[]]'], [']['], ['[[]]]'], ['[[[]]]'], ['][[]]['],
          ['[][][]'], ['[][]]'], ['[[][]'], ['[]][[]'], [']]][[['], ['[]]][[]'], ['[[]]]]]['],
          ['[]' * 10], ['[' * 10 + ']' * 10], [']' * 10 + '[' * 10], ['[' * 3 + ']' * 1],
          ['[' * 1 + ']' * 3], ['[]' * 3 + ']'], ['[' + '[]' * 5], ['[]' * 5 + ']'],
          ['[' + ']' + '[' + ']' + ']' + '['], ['[[' + ']' * 5 + '['], ['][[]'], ['[]]['],
          ['[[[[]]]]'], ['[[[]]'], ['[]]]['], ['[[]][]'], ['[][[]]'], ['[[]]' + '[]' * 3]]
    import itertools
    for L in range(0, 9):                         # every string up to length 8
        for t in itertools.product('[]', repeat=L):
            cs.append([''.join(t)])
    for _ in range(150):
        L = r.randint(9, 30)
        p = r.choice([0.2, 0.35, 0.5, 0.65, 0.8])
        cs.append([''.join('[' if r.random() < p else ']' for _ in range(L))])
    cs.append(['[]' * 50])
    cs.append([']' * 50 + '[' * 50])
    cs.append([']' * 50 + '[' * 2 + ']' * 2])
    cs.append(['[' * 50 + ']' * 1 + '[' * 5])
    cs.append(['[' * 1 + ']' * 50 + '[' * 5])
    cs.append(['[' * 1 + ']' * 50])
    cs.append(['[' * 25 + ']' * 25])
    cs.append([']' * 40 + '[]' + '[' * 40 + ']'])
    seen = set()
    out = []
    for c in cs:
        if c[0] not in seen:
            seen.add(c[0])
            out.append(c)
    return out


# ---- P160 -----------------------------------------------------------------------------
class _Skip(Exception):
    pass


def _eval_expr(ops, vals):
    """Evaluate `v0 op0 v1 op1 ...` with Python semantics (** right-assoc and tightest,
    then * //, then + -), guarding against absurdly large powers / zero division."""
    vals = list(vals)
    ops = list(ops)
    i = len(ops) - 1
    while i >= 0:
        if ops[i] == '**':
            b, e = vals[i], vals[i + 1]
            if b > 1 and e * b.bit_length() > 3000:
                raise _Skip()
            vals[i] = b ** e
            del vals[i + 1]
            del ops[i]
        i -= 1
    j = 0
    while j < len(ops):
        if ops[j] in ('*', '//'):
            if ops[j] == '*':
                vals[j] = vals[j] * vals[j + 1]
            else:
                if vals[j + 1] == 0:
                    raise _Skip()
                vals[j] = vals[j] // vals[j + 1]
            del vals[j + 1]
            del ops[j]
        else:
            j += 1
    res = vals[0]
    for o, v in zip(ops, vals[1:]):
        res = res + v if o == '+' else res - v
    return res


def p160_cases():
    r = _rng("P160")
    cs = [[['+', '*', '-'], [2, 3, 4, 5]], [['**', '*', '+'], [2, 3, 4, 5]],
          [['+'], [1, 2]], [['-'], [1, 2]], [['*'], [3, 4]], [['//'], [7, 2]], [['**'], [2, 10]],
          [['**', '**'], [2, 3, 2]], [['**', '**'], [3, 2, 2]], [['-', '-'], [10, 3, 2]],
          [['//', '//'], [100, 5, 3]], [['//', '*'], [7, 2, 3]], [['*', '//'], [7, 2, 3]],
          [['-', '*'], [10, 2, 3]], [['*', '-'], [10, 2, 3]], [['+', '//'], [1, 9, 4]],
          [['-', '**'], [10, 2, 3]], [['**', '-'], [2, 3, 5]], [['+', '**', '*'], [1, 2, 3, 4]],
          [['*', '**', '//'], [3, 2, 3, 5]], [['**', '//'], [2, 5, 3]], [['//', '**'], [100, 2, 3]],
          [['+', '+', '+'], [1, 2, 3, 4]], [['-', '-', '-'], [1, 2, 3, 4]], [['*', '*', '*'], [2, 3, 4, 5]],
          [['//', '//', '//'], [1000, 3, 3, 3]], [['**', '**', '**'], [2, 2, 2, 2]],
          [['+'], [0, 0]], [['*'], [0, 5]], [['**'], [0, 0]], [['**'], [5, 0]], [['**'], [0, 5]],
          [['-'], [0, 5]], [['//'], [0, 5]], [['//'], [3, 5]], [['-', '//'], [0, 7, 2]],
          [['+', '-', '*', '//', '**'], [1, 2, 3, 4, 5, 2]], [['**', '*', '//', '-', '+'], [2, 3, 4, 5, 6, 7]],
          [['-'], [5, 100]], [['-', '-'], [1, 5, 10]], [['+', '*'], [10 ** 12, 10 ** 12, 10 ** 12]]]
    opset = ['+', '-', '*', '//', '**']
    target = 150
    tries = 0
    while target > 0 and tries < 5000:
        tries += 1
        k = r.randint(1, 7)
        ops = [r.choice(opset) for _ in range(k)]
        if r.random() < 0.5:
            vals = [r.randint(0, 9) for _ in range(k + 1)]
        else:
            vals = [r.randint(0, 40) for _ in range(k + 1)]
        # keep exponents modest so results stay tame, and avoid zero divisors
        for i, o in enumerate(ops):
            if o == '**':
                vals[i + 1] = r.randint(0, 5)
            if o == '//' and vals[i + 1] == 0:
                vals[i + 1] = r.randint(1, 9)
        try:
            _eval_expr(ops, vals)
        except _Skip:
            continue
        cs.append([ops, vals])
        target -= 1
    out = []
    for c in cs:
        try:
            _eval_expr(c[0], c[1])
        except _Skip:
            continue
        out.append(c)
    return out


def p160_oracle(operator, operand):
    return _eval_expr(operator, operand)


# --------------------------------------------------------------------------------------
# Task table
# --------------------------------------------------------------------------------------

# task id -> (function name, case generator, oracle, comparator or None for strict_equal)
TASKS = {
    "P015": ("string_sequence", p015_cases, p015_oracle, None),
    "P019": ("sort_numbers", p019_cases, p019_oracle, None),
    "P028": ("concatenate", p028_cases, p028_oracle, None),
    "P035": ("max_element", p035_cases, p035_oracle, None),
    "P043": ("pairs_sum_to_zero", p043_cases, p043_oracle, None),
    "P047": ("median", p047_cases, p047_oracle, p047_cmp),
    "P053": ("add", p053_cases, p053_oracle, None),
    "P055": ("fib", p055_cases, p055_oracle, None),
    "P064": ("vowels_count", p064_cases, p064_oracle, None),
    "P075": ("is_multiply_prime", p075_cases, p075_oracle, None),
    "P077": ("iscube", p077_cases, p077_oracle, None),
    "P095": ("check_dict_case", p095_cases, p095_oracle, None),
    "P107": ("even_odd_palindrome", p107_cases, p107_oracle, None),
    "P111": ("histogram", p111_cases, p111_oracle, None),
    "P116": ("sort_array", p116_cases, p116_oracle, None),
    "P121": ("solution", p121_cases, p121_oracle, None),
    "P125": ("split_words", p125_cases, p125_oracle, None),
    "P131": ("digits", p131_cases, p131_oracle, None),
    "P132": ("is_nested", p132_cases, p132_oracle, None),
    "P160": ("do_algebra", p160_cases, p160_oracle, None),
}


def verify(task_id, code):
    """Return "PASS" if `code` defines a correct implementation for `task_id`, else "FAIL"."""
    try:
        if not isinstance(code, str) or task_id not in TASKS:
            return "FAIL"
        fname, gen, oracle, cmp = TASKS[task_id]
        cases = gen()
        expected = [oracle(*[_deepcopy(a) for a in c]) for c in cases]
        results, err = run_submission(code, fname, cases)
        if results is None:
            return "FAIL"
        for c, exp, got in zip(cases, expected, results):
            if cmp is None:
                ok = strict_equal(got, exp)
            else:
                ok = cmp(got, exp, c)
            if not ok:
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"


def _deepcopy(x):
    import copy
    return copy.deepcopy(x)


if __name__ == "__main__":
    # usage: python verifier.py TASK_ID path/to/solution.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding="utf-8") as _f:
            print(verify(sys.argv[1], _f.read()))
