"""Hidden grader for the function-level tasks (see DECISIONS.md for the per-task decisions).

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design
------
* Every task has a trusted, in-file oracle (a straightforward implementation of the statement) and a
  deterministic generator of test inputs (hand-written edge cases + seeded random cases).
* The submission is never executed in this process.  It is executed in a fresh `python -I` subprocess
  (own process group, resource limits, stdin/stdout/stderr -> /dev/null, wall-clock timeout).  The child
  runs the test inputs through the submitted function and writes the results as type-tagged JSON to a
  file; this process decodes them and compares them with the oracle's answers.
* Anything unexpected (bad task id, missing function, exception, timeout, wrong type, wrong value, a bug
  in the grader itself) results in "FAIL".  `verify` never raises.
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

TIMEOUT_DEFAULT = 12.0  # seconds, wall clock for the whole submission run (all test cases)


# ----------------------------------------------------------------------------------------------
# Child side: runs the submission.  Source text is written to disk and started with `python -I`.
# ----------------------------------------------------------------------------------------------
RUNNER_SOURCE = r'''
import sys, os, json, copy, re

def _main():
    payload_path, result_path = sys.argv[1], sys.argv[2]
    try:
        sys.set_int_max_str_digits(0)
    except Exception:
        pass
    _open, _json_dump, _replace, _deepcopy = open, json.dump, os.replace, copy.deepcopy
    with _open(payload_path, "r", encoding="utf-8") as f:
        payload = json.load(f)

    def write_result(obj):
        tmp = result_path + ".tmp"
        with _open(tmp, "w", encoding="utf-8") as f:
            _json_dump(obj, f)
        _replace(tmp, result_path)

    # stdin/stdout/stderr -> /dev/null (also catches C-level writes)
    try:
        dn = os.open(os.devnull, os.O_RDWR)
        for fd in (0, 1, 2):
            os.dup2(dn, fd)
    except Exception:
        pass
    # resource limits (best effort)
    try:
        import resource
        cpu = int(payload.get("cpu", 14))
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 2))
        mem = int(payload.get("mem", 4 << 30))
        resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
    except Exception:
        pass

    code = payload["code"]
    if not isinstance(code, str):
        write_result({"status": "nocode"})
        return
    if code.startswith("\ufeff"):
        code = code[1:]
    try:
        try:
            compiled = compile(code, "<submission>", "exec")
        except SyntaxError:
            blocks = re.findall(r"```[A-Za-z0-9_+-]*[ \t]*\r?\n(.*?)```", code, re.S)
            if "```" in code and blocks:
                compiled = compile("\n\n".join(blocks), "<submission>", "exec")
            else:
                raise
    except BaseException as e:
        write_result({"status": "compile_error", "msg": type(e).__name__})
        return

    ns = {"__name__": "submitted_solution", "__file__": "<submission>"}
    exec_msg = None
    try:
        exec(compiled, ns)
    except BaseException as e:  # module-level crash: still try to use the function if it was defined
        exec_msg = type(e).__name__ + ": " + str(e)[:200]

    func = ns.get(payload["func"])
    if not callable(func):
        write_result({"status": "nofunc", "msg": exec_msg})
        return

    def enc(o, depth=0):
        if depth > 50:
            return ["o", "deep"]
        if o is None:
            return ["N"]
        if isinstance(o, bool):
            return ["b", bool(o)]
        if isinstance(o, int):
            return ["i", str(int(o))]
        if isinstance(o, float):
            return ["f", repr(float(o))]
        if isinstance(o, str):
            return ["s", str(o)]
        if isinstance(o, list):
            return ["l", [enc(x, depth + 1) for x in o]]
        if isinstance(o, tuple):
            return ["t", [enc(x, depth + 1) for x in o]]
        tn = type(o)
        if getattr(tn, "__module__", "") == "numpy" and hasattr(o, "item") and getattr(o, "ndim", 1) == 0:
            try:
                return enc(o.item(), depth + 1)
            except Exception:
                pass
        return ["o", tn.__name__]

    outs = []
    status = "ok"
    msg = None
    for idx, args in enumerate(payload["cases"]):
        try:
            res = func(*_deepcopy(args))
            outs.append(enc(res))
        except BaseException as e:
            status = "error"
            msg = "case %d: %s: %s" % (idx, type(e).__name__, str(e)[:200])
            break
    write_result({"status": status, "msg": msg, "outs": outs, "exec_msg": exec_msg})

try:
    _main()
finally:
    try:
        sys.stdout.flush()
    except Exception:
        pass
    os._exit(0)
'''


# ----------------------------------------------------------------------------------------------
# Parent side helpers
# ----------------------------------------------------------------------------------------------
def _dec(t):
    k = t[0]
    if k == "N":
        return None
    if k == "b":
        return bool(t[1])
    if k == "i":
        return int(t[1])
    if k == "f":
        return float(t[1])
    if k == "s":
        return t[1]
    if k == "l":
        return [_dec(x) for x in t[1]]
    if k == "t":
        return tuple(_dec(x) for x in t[1])
    return _Other(t[1])


class _Other(object):
    def __init__(self, name):
        self.name = name


def match(exp, got):
    """Strict structural comparison: types must agree (bool/int/str/list/tuple), floats use a tolerance."""
    if exp is None:
        return got is None
    if isinstance(exp, bool):
        return type(got) is bool and got == exp
    if isinstance(exp, int):
        return type(got) is int and got == exp
    if isinstance(exp, float):
        if type(got) not in (int, float):
            return False
        if got != got or exp != exp:
            return False
        if math.isinf(got) or math.isinf(exp):
            return got == exp
        return abs(got - exp) <= 1e-9 + 1e-9 * abs(exp)
    if isinstance(exp, str):
        return type(got) is str and got == exp
    if isinstance(exp, list):
        return type(got) is list and len(got) == len(exp) and all(match(e, g) for e, g in zip(exp, got))
    if isinstance(exp, tuple):
        return type(got) is tuple and len(got) == len(exp) and all(match(e, g) for e, g in zip(exp, got))
    return False


def _rmtree(path):
    """Best-effort removal (the submission may have left read-only files behind); never raises."""
    try:
        for root, dirs, files in os.walk(path):
            for n in dirs + files:
                try:
                    os.chmod(os.path.join(root, n), 0o700, follow_symlinks=False)
                except Exception:
                    pass
        shutil.rmtree(path, ignore_errors=True)
    except Exception:
        pass


def _run_submission(code, func, cases, timeout):
    """Returns the child's result dict, or None on timeout / crash / no result."""
    d = tempfile.mkdtemp(prefix="hgrader_")
    try:
        ctl = os.path.join(d, "ctl")
        work = os.path.join(d, "work")
        os.mkdir(ctl)
        os.mkdir(work)
        runner = os.path.join(ctl, "runner.py")
        payload = os.path.join(ctl, "payload.json")
        result = os.path.join(ctl, "result.json")
        with open(runner, "w", encoding="utf-8") as f:
            f.write(RUNNER_SOURCE)
        with open(payload, "w", encoding="utf-8") as f:
            json.dump({"code": code, "func": func, "cases": cases,
                       "cpu": int(timeout) + 2, "mem": 4 << 30}, f)
        env = {}
        for k in ("PATH", "LANG", "LC_ALL", "LD_LIBRARY_PATH", "SYSTEMROOT"):
            if k in os.environ:
                env[k] = os.environ[k]
        env.update({"HOME": work, "TMPDIR": work, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                    "MKL_NUM_THREADS": "1", "PYTHONDONTWRITEBYTECODE": "1"})
        proc = subprocess.Popen([sys.executable, "-I", "-B", runner, payload, result], cwd=work, env=env,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            proc.wait(timeout=timeout)
            timed_out = False
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
            try:
                proc.kill()
            except Exception:
                pass
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
        if timed_out:
            return None
        try:
            with open(result, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None
    finally:
        _rmtree(d)


# ----------------------------------------------------------------------------------------------
# Oracles + test generators.  Each gen_* returns a list of (args_list, expected_value).
# ----------------------------------------------------------------------------------------------
def _rng(tag):
    return random.Random("hidden-grader-v1-" + tag)


# ---- P001 separate_paren_groups ----------------------------------------------------------------
def _rand_balanced(rng, n):
    if n == 0:
        return ""
    k = rng.randint(0, n - 1)
    return "(" + _rand_balanced(rng, k) + ")" + _rand_balanced(rng, n - 1 - k)


def _rand_primitive(rng, n):
    return "(" + _rand_balanced(rng, n - 1) + ")"


def _spacify(rng, groups, p_inner, max_gap):
    out = [" " * rng.randint(0, max_gap)]
    for g in groups:
        for ch in g:
            out.append(ch)
            if rng.random() < p_inner:
                out.append(" " * rng.randint(1, 3))
        out.append(" " * rng.randint(0, max_gap))
    return "".join(out)


def gen_P001():
    cases = []
    fixed = [
        ("( ) (( )) (( )( ))", ["()", "(())", "(()())"]),
        ("", []),
        (" ", []),
        ("     ", []),
        ("()", ["()"]),
        (" ( ) ", ["()"]),
        ("()()()", ["()", "()", "()"]),
        ("((()))", ["((()))"]),
        ("(()())(())()", ["(()())", "(())", "()"]),
        ("(()()) ((())) () ((())()())", ["(()())", "((()))", "()", "((())()())"]),
        ("(" * 40 + ")" * 40, ["(" * 40 + ")" * 40]),
        ("()" * 100, ["()"] * 100),
        ("( ( ) ) ( )", ["(())", "()"]),
        ("(()(()))((()))", ["(()(()))", "((()))"]),
    ]
    for s, e in fixed:
        cases.append(([s], e))
    rng = _rng("P001")
    for _ in range(120):
        ng = rng.randint(0, 7)
        groups = [_rand_primitive(rng, rng.randint(1, 7)) for _ in range(ng)]
        if rng.random() < 0.3:
            s = "".join(groups)
            if rng.random() < 0.5:
                s = " " * rng.randint(0, 2) + s
        else:
            s = _spacify(rng, groups, rng.choice([0.0, 0.1, 0.4]), rng.choice([0, 1, 3]))
        cases.append(([s], groups))
    for _ in range(4):
        groups = [_rand_primitive(rng, rng.randint(1, 30)) for _ in range(rng.randint(5, 40))]
        cases.append(([_spacify(rng, groups, 0.1, 2)], groups))
    return cases


# ---- P003 below_zero ---------------------------------------------------------------------------
def _below_zero(ops):
    b = 0
    for o in ops:
        b += o
        if b < 0:
            return True
    return False


def gen_P003():
    rng = _rng("P003")
    lists = [
        [], [0], [1], [-1], [0, 0, 0], [1, 2, 3], [1, 2, -4, 5], [1, -1], [-1, 1], [5, -5, -1], [5, -5, 0],
        [1, 2, -3], [1, 2, -3, 1], [2, -1, -1, -1], [3, -2, -1, 0, 1, -1], [100, -50, -50, -1],
        [10, -3, -3, -3, -1, 1, -2], [0, -1], [-5, 10], [1000000, -999999, -2],
        [7, -3, -4, 0, 0, 0], [7, -3, -4, 0, 0, -1],
    ]
    for _ in range(150):
        n = rng.randint(0, 14)
        mode = rng.random()
        if mode < 0.35:  # never below zero, often touches zero
            ops, b = [], 0
            for _ in range(n):
                v = rng.randint(-6, 6)
                if b + v < 0:
                    v = -b if rng.random() < 0.5 else abs(v)
                ops.append(v)
                b += v
        elif mode < 0.7:
            ops = [rng.randint(-10, 10) for _ in range(n)]
        else:
            ops = [rng.randint(-100, 100) for _ in range(n)]
        lists.append(ops)
    long_ok = [1] * 1000 + [-1] * 1000
    lists.append(long_ok)
    lists.append(long_ok + [-1])
    lists.append([5] * 3000 + [-15000, 1])
    lists.append([10 ** 12, -10 ** 12])
    lists.append([10 ** 12, -10 ** 12 - 1])
    return [([l], _below_zero(l)) for l in lists]


# ---- P021 rescale_to_unit ----------------------------------------------------------------------
def gen_P021():
    rng = _rng("P021")
    lists = [
        [1.0, 2.0, 3.0, 4.0, 5.0], [2.0, 49.9], [100.0, 49.9], [1.0, 2.0, 3.0, 4.0, 5.0][::-1],
        [-1.0, 0.0, 1.0], [0.0, 1.0], [1.0, 0.0], [-5.5, -2.25, -1.0, -7.75], [3.0, 3.0, 5.0],
        [5.0, 3.0, 3.0], [10.0, 20.0, 10.0, 20.0, 15.0], [0.5, 0.25, 0.125], [-100.0, 100.0, 0.0],
        [1e3, 2e3, 1.5e3], [0.001, 0.002, 0.0015, 0.003],
    ]
    for _ in range(120):
        n = rng.randint(2, 20)
        scale = rng.choice([1.0, 10.0, 100.0, 1000.0])
        off = rng.choice([0.0, 0.0, 5.0, -50.0, 200.0])
        l = [round(rng.uniform(-1, 1) * scale + off, rng.choice([1, 2, 6])) for _ in range(n)]
        if max(l) - min(l) < 0.05 * max(1.0, scale):
            continue
        lists.append(l)
    lists.append([float(i) for i in range(200)])
    lists.append([rng.uniform(-50, 50) for _ in range(300)])
    cases = []
    for l in lists:
        mn, mx = min(l), max(l)
        if mx == mn:
            continue
        cases.append(([l], [(x - mn) / (mx - mn) for x in l]))
    return cases


# ---- P044 change_base --------------------------------------------------------------------------
def _change_base(x, b):
    if x == 0:
        return "0"
    s = ""
    while x > 0:
        s = str(x % b) + s
        x //= b
    return s


def gen_P044():
    rng = _rng("P044")
    pairs = [(8, 3), (8, 2), (7, 2), (1, 2), (2, 2), (3, 2), (9, 9), (10, 9), (81, 9), (80, 9), (0, 2), (0, 5),
             (1, 9), (8, 8), (7, 8), (64, 8), (255, 2), (256, 2), (999, 7), (10 ** 18, 2), (10 ** 18, 9),
             (2 ** 64, 3), (2 ** 100 - 1, 2), (4, 3), (5, 5), (6, 6), (35, 6), (36, 6), (1000, 4)]
    for _ in range(110):
        mag = rng.choice([10, 100, 1000, 10 ** 5, 10 ** 9, 10 ** 15])
        pairs.append((rng.randint(0, mag), rng.randint(2, 9)))
    for b in range(2, 10):
        for x in (1, b - 1, b, b + 1, b * b - 1, b * b, b * b + 1):
            pairs.append((x, b))
    return [([x, b], _change_base(x, b)) for x, b in pairs]


# ---- P045 triangle_area ------------------------------------------------------------------------
def gen_P045():
    rng = _rng("P045")
    pairs = [(5, 3), (3, 5), (1, 1), (2, 2), (7, 3), (10, 10), (4, 6), (3, 3), (1, 2), (99, 99), (0.5, 4),
             (2.5, 3.5), (1e6, 1e6), (123456, 654321), (7, 1), (1, 7), (1e-3, 2e-3), (1.5, 1.5)]
    for _ in range(40):
        pairs.append((rng.randint(1, 100), rng.randint(1, 100)))
    for _ in range(30):
        pairs.append((round(rng.uniform(0.1, 100), rng.choice([1, 2, 3])), round(rng.uniform(0.1, 100), 2)))
    for _ in range(20):
        pairs.append((rng.randint(1, 10 ** 6), round(rng.uniform(0.1, 10 ** 3), 3)))
    return [([a, h], a * h / 2.0) for a, h in pairs]


# ---- P049 modp ---------------------------------------------------------------------------------
def gen_P049():
    rng = _rng("P049")
    pairs = [(3, 5), (1101, 101), (0, 101), (3, 11), (100, 101), (0, 2), (1, 2), (5, 2), (0, 3), (1, 3), (2, 3),
             (1, 1), (7, 1), (10, 1000), (30, 1024), (10, 1024), (64, 7), (65, 7), (1000, 13),
             (10 ** 5, 10 ** 9 + 7), (10 ** 6, 10 ** 9 + 7), (999999, 2 ** 61 - 1), (123456, 2 ** 31 - 1),
             (62, 2 ** 64), (63, 2 ** 63 - 1), (10 ** 4, 10 ** 12), (777777, 999983), (500000, 4)]
    for _ in range(90):
        n = rng.choice([rng.randint(0, 20), rng.randint(0, 200), rng.randint(0, 5000), rng.randint(0, 100000)])
        p = rng.choice([rng.randint(2, 30), rng.randint(2, 1000), rng.randint(2, 10 ** 9),
                        rng.choice([101, 997, 10 ** 9 + 7, 998244353, 2 ** 31 - 1, 1009, 65537])])
        pairs.append((n, p))
    return [([n, p], pow(2, n, p)) for n, p in pairs]


# ---- P051 remove_vowels ------------------------------------------------------------------------
def gen_P051():
    rng = _rng("P051")
    strs = ["", "abcdef\nghijklm", "abcdef", "aaaaa", "aaBAA", "zbcd", "AEIOUaeiou", "yY", "Hello, World!",
            "The quick brown fox jumps over the lazy dog", "THE QUICK BROWN FOX", "  a  e  ", "\n\n", "xyz",
            "12345", "a1e2i3o4u5", "bcdfghjklmnpqrstvwxyz", "BCDFGHJKLMNPQRSTVWXYZ", "Programming is fun.",
            "aA eE iI oO uU", "rhythm", "queue", "The \"quick\" brown-fox's tail_\t.", "a", "b", "A", "B"]
    alpha = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for _ in range(100):
        n = rng.randint(0, 40)
        pool = rng.choice([alpha, alpha + "  \n", alpha + " 0123456789.,!?-_'\"\t\n", "aeiouAEIOUbcBC"])
        strs.append("".join(rng.choice(pool) for _ in range(n)))
    strs.append("".join(rng.choice(alpha + " \n") for _ in range(20000)))
    strs.append("a" * 5000 + "b" * 5000)
    vs = set("aeiouAEIOU")
    return [([s], "".join(c for c in s if c not in vs)) for s in strs]


# ---- P068 pluck --------------------------------------------------------------------------------
def _pluck(arr):
    best = None
    for i, v in enumerate(arr):
        if v % 2 == 0 and (best is None or v < best[0]):
            best = [v, i]
    return best if best is not None else []


def gen_P068():
    rng = _rng("P068")
    arrs = [[4, 2, 3], [1, 2, 3], [], [5, 0, 3, 0, 4, 2], [1], [2], [0], [1, 3, 5], [3, 5, 7, 9], [2, 2, 2],
            [6, 4, 4, 6], [7, 8, 8, 6, 6, 9], [0, 0], [1, 0], [10, 20, 30], [30, 20, 10], [9, 7, 5, 4],
            [4, 9, 7, 5], [100, 3, 102, 3, 98], [1, 1, 1, 2], [2, 1, 1, 1], [1000000, 999999, 999998],
            [5, 3, 1, 0, 1], [3, 3, 3, 4, 4, 4, 2, 2, 2]]
    for _ in range(150):
        n = rng.randint(0, 15)
        hi = rng.choice([3, 6, 10, 100, 10 ** 6])
        arrs.append([rng.randint(0, hi) for _ in range(n)])
    for _ in range(10):
        n = rng.randint(1, 12)
        arrs.append([rng.randrange(1, 50, 2) for _ in range(n)])  # all odd
    big = [rng.randint(0, 10 ** 6) for _ in range(10000)]
    arrs.append(big)
    arrs.append([2 * x + 1 for x in big])
    arrs.append([4] * 5000 + [2] + [2] * 4999)
    arrs.append(list(range(10000, 0, -1)))
    arrs.append(list(range(10000)))
    return [([a], _pluck(a)) for a in arrs]


# ---- P079 decimal_to_binary --------------------------------------------------------------------
def gen_P079():
    rng = _rng("P079")
    vals = [15, 32, 0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 16, 31, 63, 64, 100, 127, 128, 255, 256, 1000, 1023, 1024,
            65535, 65536, 10 ** 6, 2 ** 31 - 1, 2 ** 32, 2 ** 63, 2 ** 64 + 1, 10 ** 18]
    for _ in range(100):
        vals.append(rng.randint(0, rng.choice([20, 200, 5000, 10 ** 6, 10 ** 12])))
    return [([v], "db" + bin(v)[2:] + "db") for v in vals]


# ---- P087 get_row ------------------------------------------------------------------------------
def _get_row(lst, x):
    res = []
    for i, row in enumerate(lst):
        for j in range(len(row) - 1, -1, -1):
            if row[j] == x:
                res.append((i, j))
    return res


def gen_P087():
    rng = _rng("P087")
    cases = [
        ([[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 1, 6], [1, 2, 3, 4, 5, 1]], 1),
        ([], 1), ([[], [1], [1, 2, 3]], 3), ([[]], 1), ([[], [], []], 5), ([[1]], 1), ([[1]], 2),
        ([[1, 1, 1], [1, 1], [1]], 1), ([[5, 5, 5, 5]], 5), ([[2, 3], [], [3, 3, 2], [3]], 3),
        ([[0, 1], [1, 0]], 0), ([[7], [8], [7], [8], [7]], 7), ([[1, 2], [3, 4]], 5), ([[-1, 2, -1], [-1]], -1),
        ([[1, 2, 3], [], [], [3, 2, 1, 2]], 2),
    ]
    cases = [(l, x) for l, x in cases]
    for _ in range(120):
        nr = rng.randint(0, 7)
        maxlen = rng.choice([1, 3, 6, 10])
        vmax = rng.choice([2, 3, 5])
        lst = [[rng.randint(1, vmax) for _ in range(rng.randint(0, maxlen))] for _ in range(nr)]
        cases.append((lst, rng.randint(1, vmax + 1)))
    big = [[rng.randint(1, 4) for _ in range(rng.randint(0, 60))] for _ in range(80)]
    cases.append((big, 2))
    cases.append(([[1] * 300, [1] * 200], 1))
    return [([l, x], _get_row(l, x)) for l, x in cases]


# ---- P091 is_bored -----------------------------------------------------------------------------
_BORED_WORDS = ["The", "sky", "is", "blue", "sun", "shining", "love", "this", "weather", "Hello", "world", "am",
                "bored", "you", "We", "He", "said", "what", "why", "Wow", "today", "It", "In", "Is", "Ice",
                "India", "Irish", "Inside", "i", "if", "I", "me", "and", "then", "Hi", "Here", "go", "iPhone"]


def gen_P091():
    rng = _rng("P091")
    fixed = [
        ("Hello world", 0),
        ("The sky is blue. The sun is shining. I love this weather", 1),
        ("", 0),
        ("I am bored", 1),
        ("I am bored. I am bored. I am bored", 3),
        ("Is it? It is! I think so.", 1),
        ("Hi. I am happy. I am sad? Yes! I want more", 3),
        ("It is what it is", 0),
        ("Isn't it? In India! Irish people. Ice cream", 0),
        ("i am here. i am there", 0),
        ("Wow! I like it! I really do? I do.", 3),
        ("Yes.I am", 1),
        ("Yes!I am sure?I know", 2),
        ("Really?! I think so", 1),
        ("Wait... I am here", 1),
        ("Hello. We said I am here", 0),
        ("Why am I here? I do not know", 1),
        ("This is it.   I know   it.  ", 1),
        ("I am", 1),
        ("I  am here", 1),
        ("This is I. I am sure", 1),
        ("I like it. I like you. We like I", 2),
        ("What? Why? I do", 1),
        ("Hello world. ", 0),
        ("Hello world.", 0),
        ("...", 0),
        ("!?.", 0),
        ("The end. I am here.", 1),
        ("Ian is here. Ivy is there! Ivan?", 0),
        ("Hello I am here", 0),
    ]
    cases = [(s, e) for s, e in fixed]
    delims = [".", "?", "!", ".", ".", "..", "?!", "!!", "..."]
    for _ in range(160):
        ns = rng.randint(1, 7)
        sents, count = [], 0
        for _ in range(ns):
            w = rng.randint(1, 6)
            if rng.random() < 0.45:
                words = ["I"] + [rng.choice(_BORED_WORDS) for _ in range(rng.randint(1, 5))]
                count += 1
            else:
                first = rng.choice([x for x in _BORED_WORDS if x != "I"])
                words = [first] + [rng.choice(_BORED_WORDS) for _ in range(w - 1)]
            sents.append(" ".join(words) if rng.random() < 0.9 else "  ".join(words))
        out = []
        for k, s in enumerate(sents):
            out.append(s)
            if k < len(sents) - 1 or rng.random() < 0.6:
                out.append(rng.choice(delims))
                out.append(" " * rng.choice([0, 1, 1, 1, 2]) if k < len(sents) - 1 else rng.choice(["", " "]))
        cases.append(("".join(out), count))
    return [([s], c) for s, c in cases]


# ---- P097 multiply -----------------------------------------------------------------------------
def gen_P097():
    rng = _rng("P097")
    pairs = [(148, 412), (19, 28), (2020, 1851), (14, -15), (76, 67), (17, 27), (0, 1), (0, 0), (-17, 27),
             (-17, -27), (-16, 14), (13, -19), (-13, 19), (-19, -18), (-7, 7), (7, -7), (-1, -1), (-10, 5),
             (-12, -12), (9, 9), (-9, -9), (10, 10), (100, 99), (-100, 99), (-99, -99), (123456789, 987654321),
             (-123456789, 987654321), (-123456789, -987654321), (10 ** 18 + 7, -(10 ** 18 + 3)), (5, 5), (3, -4),
             (-3, 4), (-3, -4), (21, -33), (-21, 33)]
    for _ in range(120):
        mag = rng.choice([10, 100, 10 ** 4, 10 ** 8])
        pairs.append((rng.randint(-mag, mag), rng.randint(-mag, mag)))
    return [([a, b], (abs(a) % 10) * (abs(b) % 10)) for a, b in pairs]


# ---- P108 count_nums ---------------------------------------------------------------------------
def _signed_digit_sum(n):
    s = str(abs(n))
    t = int(s[0]) * (-1 if n < 0 else 1)
    for c in s[1:]:
        t += int(c)
    return t


def gen_P108():
    rng = _rng("P108")
    lists = [[], [-1, 11, -11], [1, 1, 2], [0], [-1], [1], [0, 0, 0], [-10], [10], [-19], [-11], [-12], [-101],
             [-100], [100], [-123], [123], [-1000], [-1001], [-999], [-5, -15, -25, -35, -45, -55, -65, -75, -85,
                                                                                   -95],
             [12, -12, 21, -21, 30, -30, 29, -29], [123456789, -987654321, -100000001, -1999999999],
             [-90, -91, -92, -99, 90, 91], [9, -9, 0, 10, -10, 11, -11, 19, -19]]
    for _ in range(150):
        n = rng.randint(0, 14)
        mag = rng.choice([9, 30, 200, 10 ** 4, 10 ** 9])
        lists.append([rng.randint(-mag, mag) for _ in range(n)])
    lists.append([rng.randint(-10 ** 6, 10 ** 6) for _ in range(5000)])
    return [([l], sum(1 for n in l if _signed_digit_sum(n) > 0)) for l in lists]


# ---- P117 select_words -------------------------------------------------------------------------
_VOW = set("aeiouAEIOU")


def _select_words(s, n):
    return [w for w in s.split() if sum(1 for c in w if c not in _VOW) == n]


def gen_P117():
    rng = _rng("P117")
    cases = [("Mary had a little lamb", 4), ("Mary had a little lamb", 3), ("simple white space", 2),
             ("Hello world", 4), ("Uncle sam", 3), ("", 1), ("", 4), (" ", 2), ("a", 1), ("b", 1), ("B", 1),
             ("a e i o u", 1), ("rhythm", 6), ("rhythm", 5), ("Rhythm myth", 4), ("my by fly", 2),
             ("AEIOU bcdfg", 5), ("AEIOU bcdfg", 1), ("Yellow yaks", 3), ("Yellow yaks", 2),
             ("   leading and trailing   ", 3), ("a  b   c    d", 1), ("hello hello world world", 4),
             ("hello hello world world", 3), ("Queue", 1), ("queue", 2), ("xyz", 3), ("XYZ aBc", 3),
             ("The quick brown fox jumps over the lazy dog", 3), ("The quick brown fox jumps over the lazy dog", 2),
             ("The quick brown fox jumps over the lazy dog", 4), ("The quick brown fox jumps over the lazy dog", 5)]
    letters_c = "bcdfghjklmnpqrstvwxyzBCDFGHJKLMNPQRSTVWXYZ"
    letters_v = "aeiouAEIOU"
    for _ in range(140):
        nw = rng.randint(0, 8)
        words = []
        for _ in range(nw):
            wl = rng.randint(1, 8)
            pc = rng.choice([0.3, 0.5, 0.7])
            words.append("".join(rng.choice(letters_c) if rng.random() < pc else rng.choice(letters_v)
                                 for _ in range(wl)))
        s = " " * rng.choice([0, 0, 1])
        for w in words:
            s += w + " " * rng.choice([1, 1, 1, 2, 3])
        if rng.random() < 0.5:
            s = s.rstrip()
        n = rng.choice([1, 2, 3, 4, 5, 6, 7, 9])
        if words and rng.random() < 0.6:  # make a hit likely
            n = max(1, sum(1 for c in rng.choice(words) if c not in _VOW))
        cases.append((s, n))
    return [([s, n], _select_words(s, n)) for s, n in cases]


# ---- P122 add_elements -------------------------------------------------------------------------
def gen_P122():
    rng = _rng("P122")
    cases = [([111, 21, 3, 4000, 5, 6, 7, 8, 9], 4), ([1, -2, -3, 41, 57, 76, 87, 88, 99], 3),
             ([111, 121, 3, 4000, 5, 6], 2), ([11, 21, 3, 90, 5, 6, 7, 8, 9], 4), ([5], 1), ([100], 1),
             ([99], 1), ([-99], 1), ([-100], 1), ([0], 1), ([-10], 1), ([-9], 1), ([10], 1), ([-57], 1),
             ([-57, -43, -100, 100, 99, -99], 6), ([-57, -43, -100, 100, 99, -99], 2),
             ([-57, -43, -100, 100, 99, -99], 3), ([1000, -1000, 5], 3), ([1000, -1000, 5], 2),
             ([-10, -20, -30, -40, 50, 60, 70], 7), ([-10, -20, -30, -40, 50, 60, 70], 3), ([99, 100, 101], 3),
             ([-99, -100, -101], 3), ([123, 4, 56], 1), ([4, 123, 56], 2), ([4, 123, 56], 3),
             ([-1, -2, -3, -4], 4), ([10 ** 9, 5, 5], 3), ([-(10 ** 9), 5, 5], 3)]
    for _ in range(150):
        n = rng.randint(1, 25)
        arr = []
        for _ in range(n):
            r = rng.random()
            if r < 0.15:
                arr.append(rng.choice([99, 100, -99, -100, 0, 9, 10, -9, -10, 1, -1, 101, -101]))
            elif r < 0.6:
                arr.append(rng.randint(-120, 120))
            elif r < 0.85:
                arr.append(rng.randint(-100000, 100000))
            else:
                arr.append(rng.randint(-99, 99))
        cases.append((arr, rng.randint(1, n)))
    cases.append(([rng.randint(-150, 150) for _ in range(100)], 100))
    cases.append(([rng.randint(-150, 150) for _ in range(100)], 57))
    return [([a, k], sum(x for x in a[:k] if abs(x) < 100)) for a, k in cases]


# ---- P129 minPath ------------------------------------------------------------------------------
def _min_path(grid, k):
    n = len(grid)
    pos = {}
    for r in range(n):
        for c in range(n):
            pos[grid[r][c]] = (r, c)
    r, c = pos[1]
    m = min(grid[r + dr][c + dc] for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
            if 0 <= r + dr < n and 0 <= c + dc < n)
    return [1 if i % 2 == 0 else m for i in range(k)]


def _rand_grid(rng, n):
    vals = list(range(1, n * n + 1))
    rng.shuffle(vals)
    return [vals[i * n:(i + 1) * n] for i in range(n)]


def gen_P129():
    rng = _rng("P129")
    cases = [([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3), ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1),
             ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 1), ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 2),
             ([[1, 2], [3, 4]], 10), ([[1, 2], [3, 4]], 1), ([[4, 3], [2, 1]], 5), ([[2, 1], [4, 3]], 4),
             ([[2, 7, 4], [3, 1, 5], [6, 8, 9]], 8), ([[6, 1, 5], [3, 8, 9], [2, 7, 4]], 8),
             ([[9, 8, 7], [6, 1, 4], [3, 2, 5]], 6), ([[9, 8, 7], [6, 5, 4], [3, 2, 1]], 4),
             ([[9, 8, 7], [6, 5, 4], [3, 2, 1]], 5), ([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 7),
             ([[16, 15, 14, 13], [12, 11, 10, 9], [8, 7, 6, 5], [4, 3, 2, 1]], 6),
             ([[1, 16, 15, 14], [2, 11, 10, 9], [8, 7, 6, 5], [4, 3, 12, 13]], 7),
             ([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 10), ([[3, 2, 1], [4, 5, 6], [7, 8, 9]], 9)]
    # Sizes are chosen so that even an exhaustive search over all paths finishes quickly:
    # (grid side -> max k).  The statement gives no bound on k, so slow-but-correct code is not penalised.
    limits = {2: 12, 3: 10, 4: 8, 5: 6, 6: 5, 8: 4, 10: 3}
    for _ in range(110):
        n = rng.choice([2, 2, 3, 3, 3, 4, 4, 5, 6, 8, 10])
        cases.append((_rand_grid(rng, n), rng.randint(1, limits[n])))
    return [([g, k], _min_path(g, k)) for g, k in cases]


# ---- P140 fix_spaces ---------------------------------------------------------------------------
def _fix_spaces(t):
    out = []
    i, n = 0, len(t)
    while i < n:
        if t[i] == " ":
            j = i
            while j < n and t[j] == " ":
                j += 1
            out.append("-" if j - i > 2 else "_" * (j - i))
            i = j
        else:
            out.append(t[i])
            i += 1
    return "".join(out)


def gen_P140():
    rng = _rng("P140")
    strs = ["Example", "Example 1", " Example 2", " Example   3", "", " ", "  ", "   ", "    ", "     ",
            "a b", "a  b", "a   b", "a    b", "a     b", "a b  c   d    e", "  a", "   a", "    a", "a ", "a  ",
            "a   ", "a    ", "  a  ", "   a   ", " a b c d ", "a_b c-d", "a_ b", "a -b", "a   _b", "a_  b",
            "-  -", "-   -", "x" * 10 + " " * 3 + "y" * 10, " " * 50, " " * 51 + "z", "Hello, World! 1 2  3   4",
            "one two  three   four    five     six", "A  B  C  D", "A   B   C   D"]
    pools = ["abc  ", "ab  ", "abXY12 _-", "a     b"]
    for _ in range(140):
        n = rng.randint(0, 25)
        pool = rng.choice(pools)
        strs.append("".join(rng.choice(pool) for _ in range(n)))
    for _ in range(20):
        runs = rng.randint(1, 8)
        s = ""
        for _ in range(runs):
            s += " " * rng.randint(0, 6) + "".join(rng.choice("abcXYZ09") for _ in range(rng.randint(0, 4)))
        strs.append(s)
    return [([s], _fix_spaces(s)) for s in strs]


# ---- P142 sum_squares --------------------------------------------------------------------------
def _sum_squares(lst):
    t = 0
    for i, x in enumerate(lst):
        if i % 3 == 0:
            t += x * x
        elif i % 4 == 0:
            t += x ** 3
        else:
            t += x
    return t


def gen_P142():
    rng = _rng("P142")
    lists = [[1, 2, 3], [], [-1, -5, 2, -1, -5], [1], [-1], [0], [2], [1, 1, 1, 1, 1], [1, 1, 1, 1, 2],
             [0, 0, 0, 0, 3], [5, 4, 3, 2, 1, 0], [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13],
             [1] * 13, [2] * 13, [-2] * 13, [1, 2, 3, 4], [1, 2, 3, 4, 5], [1, 2, 3, 4, 5, 6, 7, 8],
             [1, 2, 3, 4, 5, 6, 7, 8, 9], [0, 0, 0, 0, 0, 0, 0, 0, -3], [0, 0, 0, 0, 0, 0, 0, 0, 3],
             [10 ** 6, 10 ** 6, 10 ** 6, 10 ** 6, 10 ** 6], [-3, -3, -3, -3, -3, -3, -3, -3, -3, -3, -3, -3, -3]]
    for _ in range(150):
        n = rng.randint(0, 30)
        mag = rng.choice([3, 10, 100, 1000])
        lists.append([rng.randint(-mag, mag) for _ in range(n)])
    lists.append([rng.randint(-100, 100) for _ in range(1000)])
    return [([l], _sum_squares(l)) for l in lists]


# ---- P148 bf -----------------------------------------------------------------------------------
_PLANETS = ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"]


def gen_P148():
    cases = [("Jupiter", "Neptune"), ("Earth", "Mercury"), ("Mercury", "Uranus")]
    for a in _PLANETS:
        for b in _PLANETS:
            cases.append((a, b))
    bad = ["Pluto", "Sun", "Moon", "Ceres", "Vulcan", "", "Xyz", "Jupiter2", "Nibiru", "Planet", "Marss"]
    for b in bad:
        cases.append((b, "Earth"))
        cases.append(("Earth", b))
        cases.append((b, b))
        cases.append((b, "Mercury"))
        cases.append(("Neptune", b))
    cases.append(("Pluto", "Sun"))
    cases.append(("Mercury", "Neptune"))
    cases.append(("Neptune", "Mercury"))
    out = []
    for a, b in cases:
        if a in _PLANETS and b in _PLANETS:
            i, j = _PLANETS.index(a), _PLANETS.index(b)
            lo, hi = min(i, j), max(i, j)
            exp = tuple(_PLANETS[lo + 1:hi])
        else:
            exp = ()
        out.append(([a, b], exp))
    return out


# ---- P150 x_or_y -------------------------------------------------------------------------------
def _is_prime(n):
    if n < 2:
        return False
    i = 2
    while i * i <= n:
        if n % i == 0:
            return False
        i += 1
    return True


def gen_P150():
    rng = _rng("P150")
    ns = list(range(0, 130))
    ns += [131, 133, 137, 139, 143, 149, 169, 187, 221, 241, 289, 361, 391, 437, 491, 529, 561, 841, 961, 1105,
           1729, 2047, 2209, 7919, 7921, 8911, 10007, 10201, 25117, 25121, 104729, 104731, 999983, 1000003,
           994009, 1005973, 1018081, 999961]
    for _ in range(40):
        ns.append(rng.randint(0, 5000))
    cases = []
    for n in ns:
        kind = rng.random()
        if kind < 0.5:
            x, y = rng.randint(-1000, 1000), rng.randint(-1000, 1000)
            if x == y:
                y += 1
        elif kind < 0.75:
            x, y = "prime", "composite"
        elif kind < 0.9:
            x, y = [n, 1], [0]
        else:
            x, y = 34, 12
        cases.append((n, x, y))
    cases += [(7, 34, 12), (15, 8, 5), (2, 1, 0), (1, 1, 0), (0, 1, 2), (0, "a", "b"), (1, "a", "b"),
              (2, "a", "b"), (4, "a", "b"), (97, 1, 2), (91, 1, 2), (1, 100, 5), (13, 0, 1), (9, 0, 1)]
    return [([n, x, y], x if _is_prime(n) else y) for n, x, y in cases]


TASKS = {
    "P001": ("separate_paren_groups", gen_P001),
    "P003": ("below_zero", gen_P003),
    "P021": ("rescale_to_unit", gen_P021),
    "P044": ("change_base", gen_P044),
    "P045": ("triangle_area", gen_P045),
    "P049": ("modp", gen_P049),
    "P051": ("remove_vowels", gen_P051),
    "P068": ("pluck", gen_P068),
    "P079": ("decimal_to_binary", gen_P079),
    "P087": ("get_row", gen_P087),
    "P091": ("is_bored", gen_P091),
    "P097": ("multiply", gen_P097),
    "P108": ("count_nums", gen_P108),
    "P117": ("select_words", gen_P117),
    "P122": ("add_elements", gen_P122),
    "P129": ("minPath", gen_P129),
    "P140": ("fix_spaces", gen_P140),
    "P142": ("sum_squares", gen_P142),
    "P148": ("bf", gen_P148),
    "P150": ("x_or_y", gen_P150),
}

_TIMEOUTS = {}  # per-task override of TIMEOUT_DEFAULT (none needed so far)


def _verify(task_id, code):
    if not isinstance(task_id, str) or task_id not in TASKS:
        return "FAIL"
    if not isinstance(code, str):
        return "FAIL"
    func, gen = TASKS[task_id]
    cases = gen()
    args_list = [c[0] for c in cases]
    res = _run_submission(code, func, args_list, _TIMEOUTS.get(task_id, TIMEOUT_DEFAULT))
    if not isinstance(res, dict) or res.get("status") != "ok":
        return "FAIL"
    outs = res.get("outs")
    if not isinstance(outs, list) or len(outs) != len(cases):
        return "FAIL"
    for (args, exp), o in zip(cases, outs):
        try:
            got = _dec(o)
        except Exception:
            return "FAIL"
        if not match(exp, got):
            return "FAIL"
    return "PASS"


def verify(task_id, code):
    try:
        return "PASS" if _verify(task_id, code) == "PASS" else "FAIL"
    except BaseException:  # never raise
        return "FAIL"


if __name__ == "__main__":  # tiny CLI for manual use: python verifier.py P001 path/to/solution.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], "r", encoding="utf-8", errors="replace") as _f:
            print(verify(sys.argv[1], _f.read()))
