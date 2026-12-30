"""Hidden grader for the function-level tasks listed in the README.

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design
------
* The submission is never executed in this process.  For every call a fresh
  interpreter (``sys.executable -I``) is started in a throw-away directory, with
  stdin/stdout/stderr detached, resource limits, its own process group and a
  wall-clock timeout.
* The child only receives the *inputs* of the test cases and returns the *raw
  outputs* (type-faithful JSON encoding).  All expected values and all
  comparisons live in this (parent) process, so a submission cannot tamper
  with the verdict logic.
* Expected values come from independent oracles written for this grader (not
  from the reference solutions, which are known to deviate from the problem
  statement in a few corner cases - see DECISIONS.md).
* Every decision about valid inputs / comparison rules is documented per task in
  DECISIONS.md.
"""
import ast
import json
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
from collections import Counter

TIMEOUT_S = 20.0          # wall clock for the whole task (all cases)
MEM_LIMIT = 4 * 1024 ** 3  # address space limit of the child

# ----------------------------------------------------------------------------
# type faithful codec (shared by parent and child)
# ----------------------------------------------------------------------------
_CODEC_SRC = r'''
import sys
try:
    sys.set_int_max_str_digits(0)
except Exception:
    pass


class Unsupported(object):
    """Placeholder for values that cannot be encoded; never equal to anything."""
    def __init__(self, name):
        self.name = name

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True

    __hash__ = object.__hash__


def enc(x, _d=0):
    if _d > 40:
        return ["O", "too deep"]
    t = type(x)
    if x is None:
        return ["N"]
    if t is bool:
        return ["B", x]
    if t is int:
        return ["I", str(x)]
    if t is float:
        return ["F", repr(x)]
    if t is str:
        return ["S", x]
    if t is list:
        return ["L", [enc(e, _d + 1) for e in x]]
    if t is tuple:
        return ["T", [enc(e, _d + 1) for e in x]]
    if t is dict:
        return ["D", [[enc(k, _d + 1), enc(v, _d + 1)] for k, v in list(x.items())]]
    np = sys.modules.get("numpy")
    if np is not None:
        try:
            if isinstance(x, np.bool_):
                return ["B", bool(x)]
            if isinstance(x, np.integer):
                return ["I", str(int(x))]
            if isinstance(x, np.floating):
                return ["F", repr(float(x))]
        except Exception:
            pass
    return ["O", t.__name__]


def dec(e):
    k = e[0]
    if k == "N":
        return None
    if k == "B":
        return bool(e[1])
    if k == "I":
        return int(e[1])
    if k == "F":
        return float(e[1])
    if k == "S":
        return e[1]
    if k == "L":
        return [dec(i) for i in e[1]]
    if k == "T":
        return tuple(dec(i) for i in e[1])
    if k == "D":
        return {dec(a): dec(b) for a, b in e[1]}
    return Unsupported(e[1] if len(e) > 1 else "?")
'''

exec(compile(_CODEC_SRC, "<codec>", "exec"), globals())  # defines enc, dec, Unsupported

_RUNNER_SRC = _CODEC_SRC + r'''

def _main():
    import json, os
    cfg_path, out_path = sys.argv[1], sys.argv[2]
    with open(cfg_path, encoding="utf-8") as f:
        cfg = json.load(f)
    with open(cfg["src_path"], "rb") as f:
        src = f.read().decode("utf-8", "surrogateescape")
    dumps = json.dumps
    sys.setrecursionlimit(10000)
    devnull = open(os.devnull, "w")
    sys.stdout = devnull
    sys.stderr = devnull
    sys.stdin = open(os.devnull, "r")
    status = "ok"
    results = []
    try:
        ns = {"__name__": "submission"}
        exec(compile(src, "<submission>", "exec"), ns)
        fn = ns.get(cfg["fname"])
        if not callable(fn):
            status = "nofunc"
        else:
            for case in cfg["cases"]:
                args = [dec(a) for a in case]
                try:
                    r = fn(*args)
                    results.append(enc(r))
                except Exception as e:
                    results.append(["X", type(e).__name__])
    except BaseException as e:
        status = "crash"
    data = dumps({"status": status, "results": results})
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os._exit(0)


_main()
'''


def _limits():  # runs in the child before exec
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (MEM_LIMIT, MEM_LIMIT))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024 * 1024, 64 * 1024 * 1024))
        cpu = int(TIMEOUT_S) + 5
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
    except Exception:
        pass


def _run_submission(fname, src, cases_args, timeout=TIMEOUT_S):
    """Run submission on all cases; return (status, [encoded results]) or (status, None)."""
    tmp = tempfile.mkdtemp(prefix="vf_")
    try:
        runner = os.path.join(tmp, "runner.py")
        subp = os.path.join(tmp, "sub.py")
        cfgp = os.path.join(tmp, "cfg.json")
        outp = os.path.join(tmp, "out.json")
        work = os.path.join(tmp, "cwd")
        os.mkdir(work)
        with open(runner, "w", encoding="utf-8") as f:
            f.write(_RUNNER_SRC)
        with open(subp, "wb") as f:
            f.write(src.encode("utf-8", "surrogateescape"))
        cfg = {"fname": fname, "src_path": subp,
               "cases": [[enc(a) for a in args] for args in cases_args]}
        with open(cfgp, "w", encoding="utf-8") as f:
            json.dump(cfg, f)
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
               "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
               "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
               "MKL_NUM_THREADS": "1", "PYTHONHASHSEED": "0"}
        p = subprocess.Popen([sys.executable, "-I", runner, cfgp, outp],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, cwd=work, env=env,
                             start_new_session=True, preexec_fn=_limits)
        try:
            p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill(p)
            return "timeout", None
        finally:
            _kill(p)
        if not os.path.exists(outp):
            return "nooutput", None
        if os.path.getsize(outp) > 200 * 1024 * 1024:
            return "toobig", None
        with open(outp, encoding="utf-8") as f:
            data = json.load(f)
        return data.get("status", "?"), data.get("results")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _kill(p):
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except Exception:
        pass
    try:
        p.kill()
    except Exception:
        pass
    try:
        p.wait(timeout=2)
    except Exception:
        pass


# ----------------------------------------------------------------------------
# comparison helpers
# ----------------------------------------------------------------------------
def strict_eq(a, b):
    """Equal values AND identical types (bool != int != float, tuple != list), deeply."""
    if type(a) is not type(b):
        return False
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(strict_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        if len(a) != len(b):
            return False
        tb = {(type(k), k): v for k, v in b.items()}
        for k, v in a.items():
            if (type(k), k) not in tb:
                return False
            if not strict_eq(v, tb[(type(k), k)]):
                return False
        return True
    return a == b


def num_close(a, b):
    """a is a real number (int/float, not bool) numerically equal to b."""
    if type(a) not in (int, float):
        return False
    if a != a or b != b:
        return False
    return abs(a - b) <= 1e-9 * max(1.0, abs(b))


# ----------------------------------------------------------------------------
# per-task oracles and case generators
#   each GEN returns (function_name, cases, comparator)
#   cases = list of (args_tuple, expected_value)
# ----------------------------------------------------------------------------
def _popcount(x):
    return bin(x).count("1")


def gen_P015():
    ns = list(range(0, 41)) + [63, 64, 99, 100, 101, 255, 256, 999, 1000, 1001, 1500]
    return "string_sequence", [((n,), " ".join(str(i) for i in range(n + 1))) for n in ns], strict_eq


_NUMS = "zero one two three four five six seven eight nine".split()


def gen_P019():
    rng = random.Random(19)
    cases = []
    inputs = ["", "three one five", " ".join(reversed(_NUMS)), " ".join(_NUMS), "one one one",
              "nine nine zero zero", "zero", "nine", "five four", "four five", "two one two one two"]
    inputs += list(_NUMS)
    for _ in range(300):
        k = rng.randint(1, 14)
        inputs.append(" ".join(rng.choice(_NUMS) for _ in range(k)))
    for _ in range(40):
        k = rng.randint(1, 3)
        inputs.append(" ".join(rng.choice(_NUMS[:3] + _NUMS[7:]) for _ in range(k)))
    for s in inputs:
        exp = " ".join(sorted(s.split(), key=_NUMS.index))
        cases.append(((s,), exp))
    return "sort_numbers", cases, strict_eq


def gen_P028():
    rng = random.Random(28)
    lists = [[], [""], ["a"], ["a", "b", "c"], ["", ""], ["hello", " ", "world"], ["x", "", "y", ""],
             ["é", "ü", "日本"], ["a\n", "b\t", "c"], ["abc"] * 5, ["1", "2", "3"], [" ", " ", " "],
             ["long" * 50, "tail"]]
    alpha = "abcxyzABC 0123,.-é\n"
    for _ in range(150):
        k = rng.choice([0, 1, 2, 3, 5, 8, 20, 60, 150, 250])
        k = rng.randint(0, k)
        lists.append(["".join(rng.choice(alpha) for _ in range(rng.randint(0, 6))) for _ in range(k)])
    return "concatenate", [((l,), "".join(l)) for l in lists], strict_eq


def gen_P035():
    rng = random.Random(35)
    lists = [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10], [7], [-7], [0], [-5, -3, -9], [3, 3, 3],
             [10, 9, 8, 7], [1, 2, 3, 4, 5, 6], [2, 100, 2], [-1, -1, -2], [10 ** 30, 5, -10 ** 30],
             [1.5, 2.5, -1.0], [-0.5, -0.25, -3.5], [0.1], [3, 2.5, 1], [-1, -2.5, -3], [2 ** 70, 2 ** 70 - 1]]
    for _ in range(150):
        k = rng.choice([1, 2, 3, 5, 10, 50])
        k = rng.randint(1, k)
        lo, hi = rng.choice([(-10, 10), (-1000, 1000), (-10 ** 9, 10 ** 9), (-50, -1), (1, 50)])
        lists.append([rng.randint(lo, hi) for _ in range(k)])
    for _ in range(40):
        k = rng.randint(1, 20)
        lists.append([round(rng.uniform(-100, 100), 3) for _ in range(k)])
    return "max_element", [((l,), max(l)) for l in lists], lambda r, e: type(r) is type(e) and r == e


def _p043_oracle(l):
    s = set(l)
    if l.count(0) >= 2:
        return True
    return any(x != 0 and -x in s for x in l)


def gen_P043():
    rng = random.Random(43)
    lists = [[1, 3, 5, 0], [1, 3, -2, 1], [1, 2, 3, 7], [2, 4, -5, 3, 5, 7], [1], [], [0], [0, 0], [0, 1, -1],
             [5, -5], [-5, 5], [7, 7, -7], [3, 3, 3], [-1, -1, -1], [1, -1], [0, 5, 0], [0, 5, 6],
             [1, 2, 3, 4, 5, 6, -6], [100, 200, -300], [10 ** 9, -10 ** 9], [4, -2, -2], [-3, 1, 2],
             [1, 2, 3, -4, 5], [0, 0, 0], [9, 8, 7, 6, 5, -5]]
    for _ in range(300):
        k = rng.randint(0, 12)
        r = rng.choice([3, 5, 10, 100])
        lists.append([rng.randint(-r, r) for _ in range(k)])
    for _ in range(60):  # all positive / all negative: never a pair
        k = rng.randint(0, 30)
        lists.append([rng.randint(1, 50) * rng.choice([1, 1]) for _ in range(k)])
    for _ in range(40):  # distinct large values, at most one planted pair
        k = rng.randint(2, 40)
        base = rng.sample(range(1, 10 ** 6), k)
        l = [x if rng.random() < 0.5 else x for x in base]
        if rng.random() < 0.5:
            l[rng.randrange(len(l))] = -l[rng.randrange(len(l))]
        rng.shuffle(l)
        lists.append(l)
    for pair in (False, True):  # long lists
        base = rng.sample(range(1, 10 ** 6), 900)
        if pair:
            base[-1] = -base[0]
        lists.append(base)
        lists.append(base[::-1])
    return "pairs_sum_to_zero", [((l,), _p043_oracle(l)) for l in lists], strict_eq


def _median(l):
    s = sorted(l)
    n = len(s)
    if n % 2:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2


def gen_P047():
    rng = random.Random(47)
    lists = [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [7], [1, 2], [2, 1], [5, 5], [1, 2, 3, 4],
             [4, 3, 2, 1], [-5, -1], [0, 0, 0, 0], [10, 1, 100], [1, 3, 2], [9, 1, 8, 2, 7, 3],
             [1.5, 2.5], [3.5, 1.0, 2.0], [-1, 1], [100, -100, 0, 50], [1, 1, 2, 2, 3, 3]]
    for _ in range(250):
        k = rng.choice([1, 2, 3, 4, 5, 6, 7, 10, 25, 60, 101])
        k = rng.randint(1, k)
        lo, hi = rng.choice([(-10, 10), (-1000, 1000), (-10 ** 6, 10 ** 6), (0, 3)])
        lists.append([rng.randint(lo, hi) for _ in range(k)])
    for _ in range(40):
        k = rng.randint(1, 15)
        lists.append([round(rng.uniform(-100, 100), 2) for _ in range(k)])
    return "median", [((l,), _median(l)) for l in lists], num_close


def gen_P053():
    rng = random.Random(53)
    pairs = [(2, 3), (5, 7), (0, 0), (-1, 1), (10 ** 18, 10 ** 18), (-10 ** 18, 5), (2 ** 62, 2 ** 62),
             (123456789, 987654321), (-7, -8)]
    pairs += [(a, b) for a in range(-12, 13) for b in range(-12, 13)]
    for _ in range(200):
        r = rng.choice([10, 1000, 10 ** 6, 10 ** 12, 10 ** 20])
        pairs.append((rng.randint(-r, r), rng.randint(-r, r)))
    return "add", [((a, b), a + b) for a, b in pairs], strict_eq


def gen_P055():
    def f(n):
        a, b = 0, 1
        for _ in range(n):
            a, b = b, a + b
        return a
    return "fib", [((n,), f(n)) for n in range(1, 31)], strict_eq


def _vc(s):
    c = sum(1 for ch in s if ch in "aeiouAEIOU")
    if s and s[-1] in "yY":
        c += 1
    return c


def gen_P064():
    rng = random.Random(64)
    words = ["abcde", "ACEDY", "", "y", "Y", "yy", "by", "sky", "fly", "yellow", "Yesterday", "rhythm", "xyzzy",
             "hello", "world", "amazing", "YET", "system", "analysis", "key", "bye", "keY", "bYe", "Alone",
             "AEIOU", "aeiouy", "AEIOUY", "bcdfg", "a", "e", "i", "o", "u", "A", "E", "I", "O", "U", "b",
             "yay", "yyy", "mystery", "Syzygy", "pYthon", "PYTHON", "happy", "HAPPY", "queue", "rhythmy"]
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    biased = "aeiouyAEIOUYbcdxyz"
    for _ in range(400):
        k = rng.randint(0, 20)
        pool = rng.choice([letters, biased, "yY" + "bc", "aeiouAEIOU"])
        words.append("".join(rng.choice(pool) for _ in range(k)))
    return "vowels_count", [((w,), _vc(w)) for w in words], strict_eq


def _omega(n):
    c = 0
    d = 2
    while d * d <= n:
        while n % d == 0:
            n //= d
            c += 1
        d += 1
    if n > 1:
        c += 1
    return c


def gen_P075():
    return "is_multiply_prime", [((a,), _omega(a) == 3) for a in range(1, 100)], strict_eq


def _is_cube(a):
    s = abs(a)
    lo, hi = 0, 1 << (s.bit_length() // 3 + 2)
    while lo < hi:
        mid = (lo + hi) // 2
        if mid ** 3 < s:
            lo = mid + 1
        else:
            hi = mid
    return lo ** 3 == s


def gen_P077():
    rng = random.Random(77)
    vals = list(range(-1100, 1101))
    for c in [1111, 2000, 4096, 9999, 10 ** 4, 10 ** 5, 123456, 10 ** 6, 999999, 31415]:
        for sgn in (1, -1):
            vals += [sgn * c ** 3, sgn * (c ** 3 + 1), sgn * (c ** 3 - 1), sgn * (c ** 3 + c), sgn * (c ** 3 - c)]
    for _ in range(300):
        c = rng.randint(1, 10 ** rng.randint(1, 6))
        vals += [rng.choice((1, -1)) * c ** 3]
    for _ in range(300):
        vals.append(rng.randint(-10 ** 12, 10 ** 12))
    vals += [10 ** 18, 10 ** 18 + 1, -10 ** 18, 10 ** 15, 10 ** 15 - 1, 64, -64, 125, -125, 1000, 729, -729]
    seen = []
    done = set()
    for v in vals:
        if v not in done:
            done.add(v)
            seen.append(v)
    return "iscube", [((v,), _is_cube(v)) for v in seen], strict_eq


def _cdc(d):
    if not d:
        return False
    ks = list(d.keys())
    if not all(isinstance(k, str) for k in ks):
        return False
    return all(k.islower() for k in ks) or all(k.isupper() for k in ks)


def gen_P095():
    rng = random.Random(95)
    dicts = [{"a": "apple", "b": "banana"}, {"a": "apple", "A": "banana", "B": "banana"},
             {"a": "apple", 8: "banana"}, {"Name": "John", "Age": "36", "City": "Houston"},
             {"STATE": "NC", "ZIP": "12345"}, {},
             {"a": 1}, {"A": 1}, {"aB": 1}, {"Ab": 1}, {1: "a"}, {None: 1}, {(1, 2): 1}, {1.5: 1},
             {"abc": 1, "def": 2, "ghi": 3}, {"ABC": 1, "DEF": 2, "GHI": 3},
             {"abc": 1, "def": 2, "Ghi": 3}, {"ABC": 1, "DEF": 2, "ghi": 3}, {"abc": 1, "DEF": 2},
             {"apple": 1, "banana": 2, "cherry": 3, "dates": 4}, {"A": 1, "B": 2, "c": 3},
             {"a": 1, "b": 2, 3: 3}, {"A": 1, "B": 2, 3: 3}, {3: 1, "a": 2}, {3: 1, "A": 2},
             {"a": 1, "b": 2, "c": 3, "D": 4}, {"a": 1, "b": 2, "c": 3, "d": 4, "e": 5, "f": 6},
             {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "f": 6}, {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6},
             {1: 1, 2: 2}, {True: 1}, {b"a": 1}, {"a": 1, None: 2}, {"A": 1, None: 2}, {"Z": 0, "z": 0},
             {"hello": "world", "Hello": "World"}, {"a": None, "b": None}]
    lo = "abcdefghijklmnopqrstuvwxyz"
    up = lo.upper()
    for _ in range(400):
        k = rng.randint(0, 6)
        mode = rng.choice(["lower", "upper", "lower", "upper", "mixed", "mixedcase", "nonstr", "nonstr2"])
        d = {}
        for _ in range(k):
            w = "".join(rng.choice(lo) for _ in range(rng.randint(1, 5)))
            if mode == "lower":
                key = w
            elif mode == "upper":
                key = w.upper()
            elif mode == "mixed":
                key = rng.choice([w, w.upper()])
            elif mode == "mixedcase":
                key = "".join(rng.choice([c, c.upper()]) for c in w)
            elif mode == "nonstr":
                key = rng.choice([w, w.upper(), rng.randint(0, 20), None, (1, 2), 2.5])
            else:
                key = w if rng.random() < 0.8 else rng.randint(0, 9)
            d[key] = rng.choice([1, "x", None, [1]])
        if mode == "nonstr2" and d and rng.random() < 0.5:
            d = {k: v for k, v in d.items() if isinstance(k, str)}
        dicts.append(d)
    return "check_dict_case", [((d,), _cdc(d)) for d in dicts], strict_eq


def _is_pal(x):
    s = str(x)
    return s == s[::-1]


def gen_P107():
    cases = []
    for n in range(1, 1001):
        ev = sum(1 for x in range(1, n + 1) if _is_pal(x) and x % 2 == 0)
        od = sum(1 for x in range(1, n + 1) if _is_pal(x) and x % 2 == 1)
        cases.append(((n,), (ev, od)))
    return "even_odd_palindrome", cases, strict_eq


def gen_P111():
    rng = random.Random(111)
    strs = ["a b c", "a b b a", "a b c a b", "b b b b a", "", "a", "z", "a a a", "a b", "x y z x y z",
            "a b c d e f g h i j k l m n o p q r s t u v w x y z", "a a b b c", "c b a", "t e s t",
            "r r r s s t", "m"]
    letters = "abcdefghijklmnopqrstuvwxyz"
    for _ in range(300):
        pool = "".join(rng.sample(letters, rng.randint(1, 6)))
        k = rng.randint(0, 25)
        strs.append(" ".join(rng.choice(pool) for _ in range(k)))
    cases = []
    for s in strs:
        c = Counter(s.split())
        if not c:
            exp = {}
        else:
            m = max(c.values())
            exp = {k: v for k, v in c.items() if v == m}
        cases.append(((s,), exp))
    return "histogram", cases, strict_eq


def gen_P116():
    rng = random.Random(116)
    arrs = [[1, 5, 2, 3, 4], [1, 0, 2, 3, 4], [], [0], [5], [0, 0], [3, 3, 1], [7, 6, 5, 4, 3, 2, 1, 0],
            [1, 2, 4, 8, 16, 32], [31, 15, 7, 3, 1, 0], [8, 3, 5, 9, 6, 12, 10], [10 ** 9, 2 ** 30, 2 ** 30 - 1],
            [2, 2, 1, 1, 0, 0], [3, 5, 6, 9, 10, 12, 17, 18, 20, 24], list(range(40, -1, -1)),
            [1023, 1024, 511, 512, 7, 8]]
    for _ in range(300):
        k = rng.choice([1, 2, 3, 5, 10, 30])
        k = rng.randint(0, k)
        hi = rng.choice([8, 64, 1000, 10 ** 6, 10 ** 9])
        arrs.append([rng.randint(0, hi) for _ in range(k)])
    return ("sort_array",
            [((a,), sorted(a, key=lambda x: (_popcount(x), x))) for a in arrs], strict_eq)


def gen_P121():
    rng = random.Random(121)
    lsts = [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [3], [2], [1], [0], [-3], [-4], [1, 2], [2, 1],
            [2, 3], [3, 2], [1, 1, 1, 1, 1, 1], [2, 4, 6, 8], [1, 3, 5, 7, 9], [9, 2, 9, 2, 9],
            [-1, -1, -1], [-3, 4, -5, 6, -7], [10 ** 15 + 1, 2, 3]]
    for _ in range(300):
        k = rng.choice([1, 2, 3, 4, 6, 10, 25])
        k = rng.randint(1, k)
        lo, hi = rng.choice([(-5, 5), (-50, 50), (0, 100), (-10 ** 6, 10 ** 6)])
        lsts.append([rng.randint(lo, hi) for _ in range(k)])
    return ("solution",
            [((l,), sum(x for i, x in enumerate(l) if i % 2 == 0 and x % 2 == 1)) for l in lsts], strict_eq)


def _sw(txt):
    if " " in txt:
        return txt.split(" ")
    if "," in txt:
        return txt.split(",")
    return sum(1 for c in txt if "a" <= c <= "z" and (ord(c) - 97) % 2 == 1)


def gen_P125():
    rng = random.Random(125)
    texts = ["Hello world!", "Hello,world!", "abcdef", "", "a", "b", "z", "abc", "ABCDEF", "Hello", "Hello World",
             "a b", "a,b", "a b c d", "a,b,c,d", "one,two three", "a,b c", "12345", "!!!", "b!d?f",
             "hello,world,again", "hello world again", "xyz", "aceg", "bdfhjlnprtvxz", "abcdefghijklmnopqrstuvwxyz",
             "ABCdef", "x,y", "a, b", "a ,b"]
    word_alpha = "abcdefghijklmnopqrstuvwxyzABCXYZ0123456789!?.-_"
    for _ in range(120):  # whitespace branch (words may contain commas)
        k = rng.randint(2, 6)
        ws = []
        for _ in range(k):
            ws.append("".join(rng.choice(word_alpha + ",") for _ in range(rng.randint(1, 7))))
        texts.append(" ".join(ws))
    for _ in range(120):  # comma branch
        k = rng.randint(2, 6)
        ws = []
        for _ in range(k):
            ws.append("".join(rng.choice(word_alpha) for _ in range(rng.randint(1, 7))))
        texts.append(",".join(ws))
    for _ in range(200):  # counting branch
        k = rng.randint(0, 30)
        pool = rng.choice([word_alpha, "abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "bdfhjlnprtvxz",
                           "acegikmoqsuwy", "abAB12"])
        texts.append("".join(rng.choice(pool) for _ in range(k)))
    return "split_words", [((t,), _sw(t)) for t in texts], strict_eq


def _digits(n):
    p = 1
    found = False
    for ch in str(n):
        d = int(ch)
        if d % 2:
            p *= d
            found = True
    return p if found else 0


def gen_P131():
    rng = random.Random(131)
    ns = list(range(1, 3001)) + [2468, 20, 11, 111, 1357, 1000000, 8642, 2222222, 9999999999, 13579, 97531,
                                 10 ** 18, 10 ** 18 + 1, 2 * 10 ** 17 + 3, 55555555, 123456789, 987654321]
    for _ in range(300):
        ns.append(rng.randint(1, 10 ** rng.randint(1, 18)))
    for _ in range(100):  # only even digits, or sparse odd digits
        k = rng.randint(1, 12)
        ns.append(int("".join(rng.choice("2468") for _ in range(k))))
        s = [rng.choice("02468") for _ in range(k)]
        s[rng.randrange(k)] = rng.choice("13579")
        if s[0] == "0":
            s[0] = "2"
        ns.append(int("".join(s)))
    return "digits", [((n,), _digits(n)) for n in ns], strict_eq


def _nested(s):
    """True iff '[[]]' is a subsequence (equivalent to: a balanced subsequence with a nested bracket)."""
    target = "[[]]"
    i = 0
    for ch in s:
        if i < 4 and ch == target[i]:
            i += 1
    return i == 4


def gen_P132():
    rng = random.Random(132)
    strs = ["[[]]", "[]]]]]]][[[[[]", "[][]", "[]", "[[][]]", "[[]][[", "", "[", "]", "[[", "]]", "][", "[[]",
            "[]]", "[[[[]]]]", "[]]]]]]]]]]", "[][][[]]", "[[[[[[[[", "]]]]]]]]", "[[][]", "[[]]]", "][[[]]",
            "[][[]", "[[]][", "[]][[]]", "[[][", "[[]]][", "][][][][", "[][][][][]", "[[][][][]]", "[[[]]", "[[]]]]["]
    for L in range(0, 11):  # exhaustive up to length 10
        for m in range(1 << L):
            strs.append("".join("[" if (m >> i) & 1 else "]" for i in range(L)))
    for _ in range(1200):
        L = rng.randint(11, 60)
        p = rng.choice([0.3, 0.5, 0.5, 0.7])
        strs.append("".join("[" if rng.random() < p else "]" for _ in range(L)))
    for _ in range(300):  # "no nesting" shapes: sequences of '][' or ']]]...[[[' with a few extra
        a = rng.randint(0, 8)
        b = rng.randint(0, 8)
        c = rng.randint(0, 3)
        strs.append("]" * a + "[" * b + "[]" * c + "]" * rng.randint(0, 2))
        strs.append("[]" * rng.randint(0, 12))
        strs.append("]" * a + "[]" * c + "[" * b)
    seen = set()
    out = []
    for s in strs:
        if s not in seen:
            seen.add(s)
            out.append(((s,), _nested(s)))
    return "is_nested", out, strict_eq


# --- P160 -----------------------------------------------------------------
class _TooBig(Exception):
    pass


def _ev(node):
    if isinstance(node, ast.Expression):
        return _ev(node.body)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.BinOp):
        l = _ev(node.left)
        r = _ev(node.right)
        op = type(node.op)
        if op is ast.Add:
            v = l + r
        elif op is ast.Sub:
            v = l - r
        elif op is ast.Mult:
            v = l * r
        elif op is ast.FloorDiv:
            v = l // r  # ZeroDivisionError propagates -> case skipped
        elif op is ast.Pow:
            if r > 80 or (l > 1 and r * l.bit_length() > 3000):
                raise _TooBig()
            v = l ** r
        else:
            raise ValueError("op")
        if abs(v).bit_length() > 3000:
            raise _TooBig()
        return v
    raise ValueError("node")


def _alg(operator, operand):
    parts = [str(operand[0])]
    for o, v in zip(operator, operand[1:]):
        parts.append(o)
        parts.append(str(v))
    return _ev(ast.parse(" ".join(parts), mode="eval"))


def gen_P160():
    rng = random.Random(160)
    fixed = [(["+", "*", "-"], [2, 3, 4, 5]), (["+", "*"], [1, 2, 3]), (["*", "+"], [2, 3, 4]),
             (["-", "-"], [10, 3, 2]), (["//", "//"], [100, 5, 2]), (["**", "**"], [2, 3, 2]),
             (["*", "**"], [2, 3, 2]), (["**", "*"], [2, 3, 2]), (["+", "//"], [1, 7, 2]),
             (["//", "**"], [100, 2, 2]), (["//"], [7, 2]), (["+"], [1, 2]), (["-"], [2, 5]),
             (["*"], [6, 7]), (["**"], [2, 10]), (["**"], [5, 0]), (["**"], [0, 5]), (["//"], [0, 5]),
             (["-", "+", "-"], [10, 4, 3, 2]), (["*", "-", "//"], [3, 4, 20, 6]),
             (["+", "**", "*"], [1, 2, 3, 4]), (["-", "**", "-"], [100, 2, 3, 1]),
             (["//", "*"], [20, 3, 3]), (["*", "//"], [3, 20, 3]), (["**", "//"], [3, 2, 4]),
             (["+", "*", "**"], [1, 2, 3, 2]), (["**", "+", "**"], [2, 3, 3, 2]),
             (["//", "-", "//"], [50, 7, 100, 9]), (["*", "*", "*"], [2, 3, 4, 5]),
             (["-", "*", "-"], [1, 2, 3, 4]), (["+", "-", "*", "//", "**"], [5, 6, 7, 8, 9, 2])]
    pool = []
    for o, v in fixed:
        pool.append((o, v))
    ops = ["+", "-", "*", "//", "**"]
    attempts = 0
    while len(pool) < 330 and attempts < 5000:
        attempts += 1
        n = rng.randint(2, 8)
        o = [rng.choice(ops) for _ in range(n - 1)]
        big = rng.choice([5, 12, 30, 100])
        v = []
        for i in range(n):
            prev = o[i - 1] if i > 0 else None
            nxt = o[i] if i < n - 1 else None
            if prev == "**" or nxt == "**":
                v.append(rng.randint(0, 4))
            elif prev == "//":
                v.append(rng.randint(1, big))
            else:
                v.append(rng.randint(0, big))
        pool.append((o, v))
    cases = []
    for o, v in pool:
        try:
            exp = _alg(o, v)
        except (ZeroDivisionError, _TooBig):
            continue
        cases.append(((list(o), list(v)), exp))
    return "do_algebra", cases, strict_eq


GENS = {
    "P015": gen_P015, "P019": gen_P019, "P028": gen_P028, "P035": gen_P035, "P043": gen_P043,
    "P047": gen_P047, "P053": gen_P053, "P055": gen_P055, "P064": gen_P064, "P075": gen_P075,
    "P077": gen_P077, "P095": gen_P095, "P107": gen_P107, "P111": gen_P111, "P116": gen_P116,
    "P121": gen_P121, "P125": gen_P125, "P131": gen_P131, "P132": gen_P132, "P160": gen_P160,
}

_CACHE = {}


def _get_cases(task_id):
    if task_id not in _CACHE:
        _CACHE[task_id] = GENS[task_id]()
    return _CACHE[task_id]


def verify(task_id, code):
    try:
        if task_id not in GENS or not isinstance(code, str):
            return "FAIL"
        fname, cases, cmp = _get_cases(task_id)
        status, results = _run_submission(fname, code, [a for a, _ in cases])
        if status != "ok" or not isinstance(results, list) or len(results) != len(cases):
            return "FAIL"
        for (args, exp), enc_r in zip(cases, results):
            if not isinstance(enc_r, list) or not enc_r or enc_r[0] == "X":
                return "FAIL"
            try:
                r = dec(enc_r)
            except Exception:
                return "FAIL"
            if not cmp(r, exp):
                return "FAIL"
        return "PASS"
    except BaseException:
        return "FAIL"


if __name__ == "__main__":
    # usage: python verifier.py TASK_ID path/to/solution.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding="utf-8") as fh:
            print(verify(sys.argv[1], fh.read()))
