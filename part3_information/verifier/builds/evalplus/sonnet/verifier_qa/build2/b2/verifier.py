"""Hidden grader for 20 function-level coding tasks.

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design (see DECISIONS.md for the per-task decisions):

* The submission is executed in a separate Python process (``sys.executable -I``),
  never in the grader's process.  The child receives only *inputs*; the expected
  outputs live exclusively in the parent.
* Parent and child talk over private pipe fds (the child dup()s them away and points
  fd 0/1/2 at /dev/null, so prints / input() in the submission are harmless).
* The child converts every return value into a tagged, JSON-safe structure by *exact
  type whitelist* (numbers, str, list, tuple, dict).  Objects with a custom __eq__ or
  any other unknown type cannot survive the trip and therefore FAIL.
* The parent compares with plain ``==`` semantics (1 == True == 1.0, Counter == dict,
  list != tuple) plus an absolute tolerance of 1e-6 where the expected value is a float.
* Every input has a hard wall-clock limit max(4 s, 4 x reference time); on expiry the
  child's process group is killed.  The whole run is capped at ~24 s.
* The code runs exactly as submitted (no fence stripping, no import injection).
"""
import copy
import json
import os
import random
import select
import shutil
import signal
import string
import subprocess
import sys
import tempfile
import time

PASS = "PASS"
FAIL = "FAIL"

_MIN_CASE_LIMIT = 4.0       # seconds per input (or 4 x reference time if larger)
_LOAD_LIMIT = 10.0          # seconds to import/exec the submission
_TOTAL_LIMIT = 24.0         # seconds for the whole verify() call
_FLOAT_TOL = 1e-6


# --------------------------------------------------------------------------------------
# Child-side harness (runs inside the sandbox process; passed with ``python -I -c``)
# --------------------------------------------------------------------------------------
_HARNESS = r'''
import sys, os, json


def _main():
    import resource, numbers, operator
    import collections.abc as cabc

    dumps = json.dumps
    loads = json.loads
    rfd = os.dup(0)
    wfd = os.dup(1)
    dn = os.open(os.devnull, os.O_RDWR)
    os.dup2(dn, 0)
    os.dup2(dn, 1)
    os.dup2(dn, 2)
    if dn > 2:
        os.close(dn)
    sys.stdin = open(os.devnull, "r")
    sys.stdout = open(os.devnull, "w")
    sys.stderr = open(os.devnull, "w")
    rin = os.fdopen(rfd, "rb")
    wout = os.fdopen(wfd, "wb")

    def lim(res, v):
        try:
            hard = resource.getrlimit(res)[1]
            if hard != resource.RLIM_INFINITY and v > hard:
                v = hard
            resource.setrlimit(res, (v, v))
        except Exception:
            pass

    lim(resource.RLIMIT_AS, 4 << 30)
    lim(resource.RLIMIT_CPU, 60)
    lim(resource.RLIMIT_FSIZE, 64 << 20)
    lim(resource.RLIMIT_CORE, 0)

    def send(obj):
        wout.write(dumps(obj, separators=(",", ":")).encode("ascii") + b"\n")
        wout.flush()

    int_index = int.__index__
    float_float = float.__float__
    str_str = str.__str__
    list_iter = list.__iter__
    tuple_iter = tuple.__iter__
    dict_items = dict.items
    op_index = operator.index
    Integral = numbers.Integral
    Real = numbers.Real
    Mapping = cabc.Mapping

    def canon(v, depth=0):
        if depth > 60:
            raise ValueError("too deep")
        if v is None:
            return ["z"]
        if isinstance(v, bool):
            return ["n", 1 if v else 0]
        if isinstance(v, int):
            return ["n", int_index(v)]
        if isinstance(v, float):
            return ["n", float_float(v)]
        if isinstance(v, str):
            return ["s", str_str(v)]
        if isinstance(v, list):
            return ["l", [canon(x, depth + 1) for x in list_iter(v)]]
        if isinstance(v, tuple):
            return ["t", [canon(x, depth + 1) for x in tuple_iter(v)]]
        if isinstance(v, dict):
            return ["d", [[canon(k, depth + 1), canon(x, depth + 1)] for k, x in dict_items(v)]]
        if isinstance(v, Integral):
            return ["n", int(op_index(v))]
        if isinstance(v, Real):
            return ["n", float(v)]
        tn = type(v)
        if tn.__name__ == "bool_" and tn.__module__.split(".")[0] == "numpy":
            return ["n", 1 if v else 0]
        if isinstance(v, Mapping):
            return ["d", [[canon(k, depth + 1), canon(x, depth + 1)] for k, x in v.items()]]
        return ["x", tn.__name__]

    try:
        first = loads(rin.readline())
        ns = {"__name__": "submission"}
        exec(compile(first["code"], "<submission>", "exec"), ns)
        fn = ns[first["name"]]
        if not callable(fn):
            raise TypeError("not callable")
        send({"loaded": True})
    except BaseException as e:
        try:
            send({"loaded": False, "e": type(e).__name__})
        except BaseException:
            pass
        os._exit(0)

    while True:
        line = rin.readline()
        if not line:
            break
        m = loads(line)
        if m.get("quit"):
            break
        try:
            r = fn(*m["a"])
            payload = {"i": m["i"], "ok": True, "r": canon(r)}
            data = dumps(payload, separators=(",", ":")).encode("ascii") + b"\n"
        except BaseException as e:
            data = dumps({"i": m["i"], "ok": False, "e": type(e).__name__},
                         separators=(",", ":")).encode("ascii") + b"\n"
        wout.write(data)
        wout.flush()
    os._exit(0)


_main()
'''


# --------------------------------------------------------------------------------------
# Parent-side plumbing
# --------------------------------------------------------------------------------------
class _Timeout(Exception):
    pass


class _ChildGone(Exception):
    pass


def _send(fd, data, deadline):
    view = memoryview(data)
    while len(view):
        rem = deadline - time.monotonic()
        if rem <= 0:
            raise _Timeout()
        _, w, _ = select.select([], [fd], [], rem)
        if not w:
            raise _Timeout()
        try:
            n = os.write(fd, view[:65536])
        except BlockingIOError:
            continue
        view = view[n:]


def _recv_line(fd, buf, deadline):
    while True:
        rem = deadline - time.monotonic()
        if rem <= 0:
            raise _Timeout()
        r, _, _ = select.select([fd], [], [], rem)
        if not r:
            raise _Timeout()
        chunk = os.read(fd, 1 << 20)
        if not chunk:
            raise _ChildGone()
        i = chunk.find(b"\n")
        if i >= 0:
            buf += chunk[:i]
            rest = chunk[i + 1:]
            line = bytes(buf)
            del buf[:]
            buf += rest
            return line
        buf += chunk
        if len(buf) > (256 << 20):
            raise _ChildGone()


def _match(e, g):
    """Compare expected python object ``e`` with canonical child output ``g``."""
    if not isinstance(g, list) or not g:
        return False
    tag = g[0]
    if e is None:
        return tag == "z"
    if isinstance(e, (bool, int, float)):
        if tag != "n":
            return False
        v = g[1]
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            return False
        try:
            if isinstance(e, float):
                return v == e or abs(v - e) <= _FLOAT_TOL
            return v == e
        except Exception:
            return False
    if isinstance(e, str):
        return tag == "s" and g[1] == e
    if isinstance(e, tuple):
        return (tag == "t" and isinstance(g[1], list) and len(g[1]) == len(e)
                and all(_match(a, b) for a, b in zip(e, g[1])))
    if isinstance(e, list):
        return (tag == "l" and isinstance(g[1], list) and len(g[1]) == len(e)
                and all(_match(a, b) for a, b in zip(e, g[1])))
    if isinstance(e, dict):
        if tag != "d" or not isinstance(g[1], list) or len(g[1]) != len(e):
            return False
        got = {}
        for kv in g[1]:
            k, v = kv
            if not isinstance(k, list) or len(k) != 2 or k[0] != "s":
                return False
            got[k[1]] = v
        if len(got) != len(e):
            return False
        for k, v in e.items():
            if k not in got or not _match(v, got[k]):
                return False
        return True
    return False


def _kill(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        pass
    try:
        proc.kill()
    except Exception:
        pass
    for f in (proc.stdin, proc.stdout):
        try:
            if f:
                f.close()
        except Exception:
            pass
    try:
        proc.wait(timeout=5)
    except Exception:
        pass


_HERE = os.path.dirname(os.path.abspath(__file__))


def _same_dir(p):
    try:
        return os.path.abspath(p or os.getcwd()) == _HERE
    except Exception:
        return False


def _child_env():
    """Environment for the sandbox process.

    The interpreter is *not* started with -I (that would hide a numpy that is provided via
    PYTHONPATH / user site).  Instead: drop every PYTHON* variable except path-related ones,
    forward the interpreter's own library directories, and never expose the directory that
    holds verifier.py.
    """
    keep = ("PYTHONHOME", "PYTHONUSERBASE", "PYTHONPLATLIBDIR")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON") or k in keep}
    paths = []
    for p in os.environ.get("PYTHONPATH", "").split(os.pathsep):
        if p and not _same_dir(p):
            paths.append(p)
    prefixes = [x for x in {sys.prefix, sys.base_prefix, sys.exec_prefix,
                            getattr(sys, "base_exec_prefix", sys.prefix)} if x]
    for p in sys.path:
        if not p or not isinstance(p, str) or _same_dir(p):
            continue
        ap = os.path.abspath(p)
        parts = ap.split(os.sep)
        if "site-packages" in parts or "dist-packages" in parts or \
                any(ap == q or ap.startswith(q.rstrip(os.sep) + os.sep) for q in prefixes):
            paths.append(ap)
    seen = set()
    uniq = [p for p in paths if not (p in seen or seen.add(p))]
    if uniq:
        env["PYTHONPATH"] = os.pathsep.join(uniq)
    env.setdefault("PATH", "/usr/bin:/bin")
    for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        env[k] = "1"
    return env


def _run_cases(func_name, code, cases):
    t0 = time.monotonic()
    try:
        tmp = tempfile.mkdtemp(prefix="grader_")     # empty private cwd for the submission
    except Exception:
        tmp = None
    proc = None
    try:
        env = _child_env()
        exe = sys.executable or "python3"
        proc = subprocess.Popen(
            [exe, "-B", "-c", _HARNESS],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            cwd=tmp or "/", env=env, start_new_session=True, close_fds=True,
        )
        wfd = proc.stdin.fileno()
        rfd = proc.stdout.fileno()
        os.set_blocking(wfd, False)
        buf = bytearray()
        hard_end = t0 + _TOTAL_LIMIT

        first = json.dumps({"code": code, "name": func_name}).encode("ascii") + b"\n"
        _send(wfd, first, min(t0 + _LOAD_LIMIT, hard_end))
        reply = json.loads(_recv_line(rfd, buf, min(t0 + _LOAD_LIMIT, hard_end)))
        if not (isinstance(reply, dict) and reply.get("loaded") is True):
            return False

        for i, c in enumerate(cases):
            now = time.monotonic()
            if now >= hard_end:
                return False
            deadline = min(now + c.limit, hard_end)
            msg = json.dumps({"i": i, "a": c.args}).encode("ascii") + b"\n"
            _send(wfd, msg, deadline)
            rep = json.loads(_recv_line(rfd, buf, deadline))
            if not (isinstance(rep, dict) and rep.get("i") == i and rep.get("ok") is True):
                return False
            if not _match(c.exp, rep.get("r")):
                return False
        return True
    finally:
        if proc is not None:
            _kill(proc)
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


# --------------------------------------------------------------------------------------
# Reference solutions
# --------------------------------------------------------------------------------------
_NUMS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine']


def _ref_string_sequence(n):
    return ' '.join(map(str, range(n + 1)))


def _ref_sort_numbers(numbers):
    return ' '.join(sorted(numbers.split(), key=_NUMS.index))


def _ref_concatenate(strings):
    return ''.join(strings)


def _ref_max_element(l):
    return max(l)


def _ref_pairs_sum_to_zero(l):
    seen = set()
    for x in l:
        if -x in seen:
            return True
        seen.add(x)
    return False


def _ref_median(l):
    s = sorted(l)
    n = len(s)
    if n % 2:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2


def _ref_add(x, y):
    return x + y


def _ref_fib(n):
    a, b = 0, 1
    for _ in range(int(n)):
        a, b = b, a + b
    return a


def _ref_vowels_count(s):
    c = sum(1 for ch in s if ch in 'aeiouAEIOU')
    if s and s[-1] in 'yY':
        c += 1
    return c


def _ref_is_multiply_prime(a):
    if a < 2:
        return False
    cnt = 0
    p = 2
    while p * p <= a:
        while a % p == 0:
            a //= p
            cnt += 1
        p += 1
    if a > 1:
        cnt += 1
    return cnt == 3


def _icbrt(n):
    """floor of the cube root of n >= 0, exact integer arithmetic"""
    if n < 2:
        return n
    lo, hi = 0, 1 << (n.bit_length() // 3 + 2)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if mid * mid * mid <= n:
            lo = mid
        else:
            hi = mid - 1
    return lo


def _ref_iscube(a):
    r = _icbrt(abs(a))
    return r * r * r == abs(a)


def _ref_check_dict_case(d):
    if not d:
        return False
    return all(k.islower() for k in d) or all(k.isupper() for k in d)


def _ref_even_odd_palindrome(n):
    even = odd = 0
    for i in range(1, n + 1):
        s = str(i)
        if s == s[::-1]:
            if i % 2 == 0:
                even += 1
            else:
                odd += 1
    return (even, odd)


def _ref_histogram(test):
    counts = {}
    for t in test.split():
        counts[t] = counts.get(t, 0) + 1
    if not counts:
        return {}
    m = max(counts.values())
    return {k: v for k, v in counts.items() if v == m}


def _ref_sort_array(arr):
    return sorted(arr, key=lambda x: (bin(abs(x)).count('1'), x))


def _ref_solution(lst):
    return sum(x for i, x in enumerate(lst) if i % 2 == 0 and x % 2 == 1)


def _ref_split_words(txt):
    if any(ch.isspace() for ch in txt):
        return txt.split()
    if ',' in txt:
        return txt.split(',')
    return sum(1 for ch in txt if 'a' <= ch <= 'z' and (ord(ch) - ord('a')) % 2 == 1)


def _ref_digits(n):
    p = 1
    found = False
    for ch in str(n):
        d = int(ch)
        if d % 2:
            p *= d
            found = True
    return p if found else 0


def _ref_is_nested(string):
    # stack matching; True iff some matched pair directly/indirectly encloses another
    # matched pair  <=>  some contiguous balanced substring has depth >= 2.
    stack = []          # one flag per open bracket: "has a matched child pair"
    for ch in string:
        if ch == '[':
            stack.append(False)
        elif stack:
            had_child = stack.pop()
            if had_child:
                return True
            if stack:
                stack[-1] = True
    return False


def _ref_do_algebra(operator, operand):
    expr = str(operand[0])
    for op, x in zip(operator, operand[1:]):
        expr += ' ' + op + ' ' + str(x)
    return eval(expr, {"__builtins__": {}}, {})


# --------------------------------------------------------------------------------------
# Test-input generators (deterministic; heavy / stress inputs first)
# --------------------------------------------------------------------------------------
def _gen_P015(r):
    a = [1000000, 250000, 30000, 1000, 1001, 4000]
    a += list(range(0, 61))
    a += [r.randrange(61, 3000) for _ in range(40)]
    return [(n,) for n in a]


def _gen_P019(r):
    out = []
    for _ in range(4):
        out.append(' '.join(r.choice(_NUMS) for _ in range(r.randrange(100, 400))))
    out += ['', 'three one five', 'two two three three four five six',
            ' '.join(_NUMS), ' '.join(reversed(_NUMS)), 'nine nine nine', 'zero zero one zero']
    out += list(_NUMS)
    for _ in range(150):
        out.append(' '.join(r.choice(_NUMS) for _ in range(r.randrange(1, 13))))
    for _ in range(40):
        pool = r.sample(_NUMS, r.randrange(1, 4))
        out.append(' '.join(r.choice(pool) for _ in range(r.randrange(2, 25))))
    return [(s,) for s in out]


def _gen_P028(r):
    pool = string.ascii_letters + string.digits + ' ,.!?-_\n\t'
    uni = ['é', 'ß', 'ñ', '日本', '\U0001F600', 'Ж']

    def s(maxlen):
        n = r.randrange(0, maxlen + 1)
        return ''.join(r.choice(pool) if r.random() < 0.93 else r.choice(uni) for _ in range(n))

    out = [[s(20) for _ in range(r.randrange(1000, 3000))] for _ in range(2)]
    out += [[], [''], ['a', 'b', 'c'], ['a'], ['', ''], ['ab', ' ', 'cd'], ['x', '', 'y'],
            ['hello', ' ', 'world'], ['1', '2', '3'], ['\n', 'a']]
    for _ in range(120):
        out.append([s(15) for _ in range(r.randrange(0, 20))])
    return [(l,) for l in out]


def _gen_P035(r):
    out = []
    for _ in range(3):
        out.append([r.randrange(-10**6, 10**6) for _ in range(100000)])
    out.append([r.uniform(-1e4, 1e4) for _ in range(50000)])
    out += [[1, 2, 3], [5, 3, -5, 2, -3, 3, 9, 0, 123, 1, -10], [1], [-1], [0], [-5, -3, -9],
            [7, 7, 7], [3, 2, 1], [-1, -1], [0, -1], [-7, -2.5], [10**18, 1], [-10**18, -10**17],
            [2.5], [-2.5], [-0.5, -0.25, -1.5], [1, 1.5], [2, 1.5], [-3, -2.5]]
    for _ in range(150):                         # ints, varied ranges
        rng = r.choice([5, 100, 10**4, 10**9, 10**18])
        out.append([r.randrange(-rng, rng + 1) for _ in range(r.randrange(1, 30))])
    for _ in range(60):                          # all negative
        out.append([-r.randrange(1, 1000) for _ in range(r.randrange(1, 15))])
    for _ in range(230):                         # float lists
        sign = r.choice([-1, 1, 0])
        n = r.randrange(1, 25)
        if sign == 0:
            out.append([r.uniform(-1e3, 1e3) for _ in range(n)])
        else:
            out.append([sign * r.uniform(0.001, 1e3) for _ in range(n)])
    for _ in range(25):                          # mixed int/float
        n = r.randrange(2, 15)
        out.append([r.randrange(-100, 100) if r.random() < 0.5 else r.uniform(-100, 100)
                    for _ in range(n)])
    return [(l,) for l in out]


def _gen_P043(r):
    out = []
    # large lists (quadratic-friendly sizes)
    for want in (False, True, False, True):
        n = r.randrange(300, 600)
        vals = r.sample(range(1, 10**6), n)
        # distinct absolute values => no accidental pair that sums to zero
        l = [v * r.choice([-1, 1]) for v in vals]
        if want:
            i, j = r.sample(range(n), 2)
            l[j] = -l[i]
        out.append(l)
    out += [[1, 3, 5, 0], [1, 3, -2, 1], [1, 2, 3, 7], [2, 4, -5, 3, 5, 7], [1], [],
            [0, 0], [0, 0, 0], [0], [0, 1], [1, 0], [5, -5], [-5, 5], [1, -1, 1], [3, 3, -3],
            [1, 2, 0, 3, 0], [0, 4, 5, 6, 0], [7, 0, 8, 0], [-3, 0, 3], [0, -4], [5, 5, 5], [-2, -2],
            [10**18, -10**18], [10**18, 10**18 - 1], [-10**18, 0, 0], [2, 2, -4, 4, -2]]
    for _ in range(150):                          # collision-heavy small values
        out.append([r.randrange(-5, 6) for _ in range(r.randrange(0, 9))])
    for _ in range(150):                          # constructed False / True
        k = r.randrange(1, 30)
        absv = r.sample(range(1, 200), k)
        l = [v * r.choice([-1, 1]) for v in absv]
        if r.random() < 0.3:
            l.append(0)                           # a single 0 never pairs
        if r.random() < 0.5 and k >= 1:
            x = r.choice(l)
            l.append(-x if x != 0 else 0)         # injects a pair (second 0 for x == 0)
        r.shuffle(l)
        out.append(l)
    for _ in range(60):                           # duplicates
        base = [r.randrange(-6, 7) for _ in range(r.randrange(2, 8))]
        out.append(base + base)
    return [(l,) for l in out]


def _gen_P047(r):
    out = []
    for n in (3001, 2000, 2501, 1000):
        out.append([r.randrange(-10**6, 10**6) for _ in range(n)])
    out.append([r.uniform(-1e4, 1e4) for _ in range(2001)])
    out.append([r.uniform(-1e4, 1e4) for _ in range(1500)])
    out += [[3, 1, 2, 4, 5], [-10, 4, 6, 1000, 10, 20], [1], [1, 2], [2, 2], [5, 3], [1, 2, 3, 4],
            [4, 3, 2, 1], [-1, -2], [0, 0, 1], [1, 2, 2, 3], [1.5], [1.5, 2.5], [10**9, 10**9 - 1],
            [7, 7, 7, 7], [1, 2, 3, 4, 5, 6], [-5, -4, -3], [100, 1, 50]]
    for _ in range(200):
        rng = r.choice([5, 100, 1000, 10**6, 10**9])
        out.append([r.randrange(-rng, rng + 1) for _ in range(r.randrange(1, 40))])
    for _ in range(150):
        out.append([r.uniform(-1e4, 1e4) for _ in range(r.randrange(1, 40))])
    for _ in range(30):
        n = r.randrange(2, 20)
        out.append([r.randrange(-50, 50) if r.random() < 0.5 else r.uniform(-50, 50)
                    for _ in range(n)])
    return [(l,) for l in out]


def _gen_P053(r):
    out = [(2, 3), (5, 7), (0, 0), (True, True), (True, False), (False, True), (False, False),
           (True, 5), (-3, True), (10**29, 10**29), (-10**29, 10**29), (2**63 - 1, 1),
           (2**63, 2**63), (-2**63, -1), (2**64, 1), (2**31 - 1, 1), (2**32, 2**32),
           (-2**31, -1), (10**29, -1), (2**53 + 1, 0), (2**53, 1), (-2**53 - 1, -1),
           (10**18, 10**18), (9223372036854775807, 9223372036854775807)]
    for _ in range(120):
        out.append((r.randrange(-20, 21), r.randrange(-20, 21)))
    for _ in range(250):
        def big():
            return r.getrandbits(r.randrange(1, 97)) * r.choice([-1, 1])
        out.append((big(), big()))
    return out


def _gen_P055(r):
    ns = list(range(86, -1, -1))
    return [(n,) for n in ns] + [(False,), (True,)]


def _gen_P064(r):
    letters = string.ascii_letters
    vowels = 'aeiouAEIOU'
    out = []
    for _ in range(5):
        out.append(''.join(r.choice(letters) for _ in range(r.randrange(2000, 20000))))
    out += ['', 'y', 'Y', 'abcde', 'ACEDY', 'yes', 'sky', 'happy', 'AEIOU', 'aeiouy', 'AEIOUY',
            'yyy', 'bcd', 'by', 'Yy', 'rhythm', 'myth', 'fly', 'FLY', 'yellow', 'youth', 'quay',
            'a', 'A', 'b', 'yA', 'Ay', 'aY', 'yay', 'eYe', 'xyz', 'XYZ', 'sYnchrony']
    for _ in range(300):
        n = r.randrange(1, 25)
        s = ''.join(r.choice(vowels) if r.random() < 0.4 else r.choice(letters) for _ in range(n))
        if r.random() < 0.4:
            s = s[:-1] + r.choice('yY')
        out.append(s)
    for _ in range(100):
        n = r.randrange(1, 10)
        out.append(''.join(r.choice('yYaeibcd') for _ in range(n)))
    return [(s,) for s in out]


def _gen_P075(r):
    return [(a,) for a in range(-102, 100)]


def _gen_P077(r):
    out = []
    lim = 10**26
    # large first (slow solutions die early)
    kmax = 464158883
    for _ in range(120):
        bits = r.randrange(20, 30)
        k = min(r.getrandbits(bits) + 1, kmax)
        sgn = r.choice([-1, 1])
        a = sgn * k**3
        t = r.randrange(8)
        if t == 0:
            a += r.choice([-1, 1])
        elif t == 1:
            a += r.choice([-2, 2, -k, k])
        elif t == 2:
            a = sgn * r.randrange(1, lim)
        if abs(a) <= lim:
            out.append(a)
    for _ in range(40):
        a = r.randrange(-lim, lim + 1)
        out.append(a)
    out += [10**18, -10**18, 10**24, -10**24, 10**26, -10**26, 10**21, 10**21 + 1, 10**21 - 1,
            kmax**3, -kmax**3, (kmax - 1)**3, (kmax - 1)**3 + 1, 10**15, 10**15 + 1, 999999999999999999,
            1000000000000000000000000, 10**27 // 10, 3**50 if 3**50 <= lim else 3**49, 2**75, 2**78 - 1,
            -(2**75), 7**30, -(7**30), 7**30 + 7**29]
    out = [a for a in out if abs(a) <= lim]
    out += [1, 2, -1, 64, 0, 180, 8, -8, 27, -27, 26, 28, -26, -28, 125, 216, 343, 512, 729, 1000,
            1331, 1728, -1000, -125, -64, 63, 65, 999, 1001, 4, 3, -2, -3]
    out += list(range(-130, 131))
    for _ in range(150):
        k = r.randrange(-2000, 2001)
        out.append(k**3)
        out.append(k**3 + r.choice([-1, 1, 2, -2]))
    for _ in range(40):
        k = r.randrange(-10**6, 10**6)
        out.append(k**3)
        out.append(k**3 + r.choice([-1, 1]))
    return [(a,) for a in out]


def _gen_P095(r):
    low = ['a', 'b', 'name', 'first_name', 'or$50,00ange', 'a1', 'key_1', 'banana', 'apple',
           'x_y_z', 'p', 'abc123', 'city', 'zip_code', 'k!']
    up = ['A', 'B', 'STATE', 'ZIP', 'FIRST_NAME', 'A1', 'KEY_1', 'ABC123', 'X', 'CITY', 'K!', 'OR$50']
    mix = ['Name', 'Age', 'City', 'aB', 'Ab', 'Z_y', 'sTATE', 'Key_1']
    neither = ['1', '2019', '8', '', '_', '$', '1_2', ' ', '--', '5']
    vals = ['apple', 'banana', 'John', '36', 'Houston', 'NC', '12345', 1, 2, 0, -3, '', 'x y']
    out = [
        {"a": "apple", "b": "banana"},
        {"a": "apple", "A": "banana", "B": "banana"},
        {"Name": "John", "Age": "36", "City": "Houston"},
        {"STATE": "NC", "ZIP": "12345"},
        {}, {"a": 1}, {"A": 1}, {"1": 1}, {"": 1}, {"a1": 1, "b": 2}, {"p": 1, "5": 2, "a": 3},
        {"first_name": "x"}, {"or$50,00ange": 1}, {"A1": 1, "B": 2}, {"a": 1, "B": 2},
        {"2019": "x", "8": "y"}, {"abc": 1, "ABC": 2}, {"_": 1}, {"a_b": 1, "c_d": 2},
        {"A_B": 1, "C_D": 2}, {"a_B": 1}, {"a": 1, "": 2},
    ]
    for _ in range(380):
        k = r.randrange(1, 7)
        t = r.random()
        if t < 0.28:
            pool = [low]
        elif t < 0.56:
            pool = [up]
        elif t < 0.70:
            pool = [low, up]
        elif t < 0.80:
            pool = [low, mix]
        elif t < 0.90:
            pool = [low, neither]
        else:
            pool = [up, neither]
        d = {}
        for _ in range(k):
            d[r.choice(r.choice(pool))] = r.choice(vals)
        if r.random() < 0.15:
            d[r.choice(neither)] = r.choice(vals)
        out.append(d)
    big = {}
    for i in range(60):
        big['k%d' % i] = i
    out.append(big)
    big2 = dict(big)
    big2['K1'] = 1
    out.append(big2)
    out.append({k.upper(): v for k, v in big.items()})
    return [(d,) for d in out]


def _gen_P107(r):
    return [(n,) for n in range(1000, 0, -1)]


def _gen_P111(r):
    out = []
    letters = string.ascii_lowercase

    def spaced(toks, lead, trail, multi):
        s = ' ' * lead
        for i, t in enumerate(toks):
            s += t
            if i < len(toks) - 1:
                s += ' ' * (r.choice([1, 1, 2, 3]) if multi else 1)
        return s + ' ' * trail

    for _ in range(3):
        alpha = r.sample(letters, 6)
        out.append(spaced([r.choice(alpha) for _ in range(r.randrange(3000, 6000))], 1, 2, True))
    out += ['', 'a b c', 'a b b a', 'a b c a b', 'b b b b a', 'a', 'a a', 'z', ' p r',
            'h  i j j   k l  m  o o  ', 'a  b ', ' a', 'a b', 'b a', 'a  a  b', 'x y z x y z',
            'a b b c c c', 'c c c b b a', 'q  ', '  q', 'q q', ' q  q ', 'a b c d e f g h i j k l m n o p q r s t u v w x y z',
            'z z y y x']
    for _ in range(400):
        alpha = r.sample(letters, r.randrange(1, 9))
        n = r.randrange(1, 22)
        toks = [r.choice(alpha) for _ in range(n)]
        multi = r.random() < 0.8
        lead = r.choice([0, 0, 1, 2]) if r.random() < 0.5 else 0
        trail = r.choice([0, 0, 1, 2, 3]) if r.random() < 0.5 else 0
        out.append(spaced(toks, lead, trail, multi))
    return [(s,) for s in out]


def _gen_P116(r):
    out = []
    for _ in range(4):
        out.append([r.getrandbits(r.choice([10, 20, 31])) for _ in range(r.randrange(2000, 5000))])
    out += [[1, 5, 2, 3, 4], [-2, -3, -4, -5, -6], [1, 0, 2, 3, 4], [], [0], [5], [0, 0, 0],
            [3, 3, 1, 1], [7, 6, 5, 4, 3, 2, 1, 0], [8, 4, 2, 1], [1, 2, 4, 8, 16, 3, 5, 6, 9, 10],
            [15, 14, 13, 12, 11, 10], [2**40, 2**40 - 1, 2**39 + 1, 1], [10**18, 10**18 - 1, 3, 3]]
    bits = [3, 5, 8, 12, 20, 31, 40, 62]
    for _ in range(200):
        b = r.choice(bits)
        out.append([r.getrandbits(b) for _ in range(r.randrange(0, 30))])
    for _ in range(60):
        pool = [r.getrandbits(r.choice([3, 6, 10])) for _ in range(r.randrange(1, 6))]
        out.append([r.choice(pool) for _ in range(r.randrange(1, 40))])
    return [(l,) for l in out]


def _gen_P121(r):
    out = []
    for _ in range(3):
        out.append([r.randrange(-1000, 1000) for _ in range(r.randrange(20000, 50000))])
    out += [[5, 8, 7, 1], [3, 3, 3, 3, 3], [30, 13, 24, 321], [1], [2], [0], [-3], [-4], [1, 2],
            [2, 1], [4, 5, 6, 7], [-1, -2, -3, -4, -5], [3, 4, 5, 6, 7, 8, 9], [10**15 + 1, 2, 10**15 + 3],
            [1, 1, 1, 1, 1, 1], [2, 3, 4, 5, 6, 7], [9, 9, 9], [0, 1, 0, 1, 0, 1]]
    for _ in range(200):
        rng = r.choice([3, 10, 50, 1000, 10**9])
        out.append([r.randrange(-rng, rng + 1) for _ in range(r.randrange(1, 30))])
    for _ in range(60):
        out.append([r.randrange(0, 100) for _ in range(r.randrange(1, 12))])
    return [(l,) for l in out]


def _gen_P125(r):
    chars = string.ascii_letters + string.digits + "!.?-'"

    def word(extra=''):
        pool = chars + extra
        return ''.join(r.choice(pool) for _ in range(r.randrange(1, 9)))

    out = ["Hello world!", "Hello,world!", "abcdef", "", "a", "b", "z", "y", "abc def", "a b",
           "Hello, world", "a,b c", "ABC", "ABCdef", "hello", "xyz", "az", "bdfhjlnprtvxz",
           "acegikmoqsuwy", "Hello world! how are you", "a,b,c", "one,two", "one two\nthree",
           "a\nb", "a\n\nb", " a", "a ", " a ", "  a  b  ", "x  y", "12345", "!!!", "b-d.f",
           "the quick brown fox", "the,quick,brown,fox", "Abc,Def", "a,bc", "ab,c"]
    # whitespace path
    for _ in range(260):
        k = r.randrange(1, 8)
        words = [word(',') for _ in range(k)]
        s = r.choice(['', '', ' ', '  '])
        for i, w in enumerate(words):
            s += w
            if i < k - 1:
                s += r.choice([' ', ' ', ' ', '  ', '   ', '\n', ' \n', '\n ', '\n\n'])
        s += r.choice(['', '', ' ', '  ', '\n'])
        if not any(ch.isspace() for ch in s):
            s += ' '
        out.append(s)
    # comma path (no empty pieces)
    for _ in range(130):
        k = r.randrange(2, 8)
        out.append(','.join(word() for _ in range(k)))
    # counting path
    for _ in range(170):
        n = r.randrange(0, 30)
        pool = string.ascii_lowercase if r.random() < 0.5 else (chars + "_")
        out.append(''.join(r.choice(pool) for _ in range(n)))
    for _ in range(5):
        out.append(''.join(r.choice(string.ascii_lowercase + 'AZ09!') for _ in range(r.randrange(300, 1200))))
    return [(s,) for s in out]


def _gen_P131(r):
    out = list(range(1, 1300))
    for digs in range(4, 19):
        for _ in range(6):
            out.append(r.randrange(10**(digs - 1), 10**digs))
    out += [10**k for k in range(0, 19)] + [10**k + 1 for k in range(1, 19)] + \
           [int('9' * k) for k in range(1, 19)] + [int('2' * k) for k in range(1, 19)] + \
           [int('13579' * k) for k in range(1, 4)] + [int('2468' * k + '1') for k in range(1, 4)] + \
           [235, 105, 1005, 20301, 4040404, 8080807, 4, 20, 200, 2468, 86420, 1357913579]
    return [(n,) for n in out]


def _rand_balanced_free(r, n):
    """string (length ~n) with NO contiguous balanced substring of depth >= 2:
       (']' | '[]')* ('[' | '[]')*"""
    s = []
    total = 0
    cut = r.random()
    p1 = r.random()
    while total < n:
        if total < n * cut:
            t = ']' if r.random() < p1 else '[]'
        else:
            t = '[' if r.random() < p1 else '[]'
        s.append(t)
        total += len(t)
    return ''.join(s)[:n]


def _gen_P132(r):
    out = []
    # long strings first (stress for slow solutions)
    for _ in range(60):
        n = r.randrange(100, 470)
        out.append(_rand_balanced_free(r, n))
    for _ in range(60):
        n = r.randrange(100, 470)
        s = _rand_balanced_free(r, n)
        if r.random() < 0.5:                       # break it: insert '[[]]' somewhere
            i = r.randrange(len(s) + 1)
            s = (s[:i] + '[[]]' + s[i:])[:469]
        else:                                      # or wrap a '[]' into a pair
            i = s.find('[]')
            if i >= 0:
                s = s[:i] + '[[]]' + s[i + 2:]
        out.append(s[:469])
    for _ in range(40):
        n = r.randrange(200, 470)
        out.append(''.join(r.choice('[]') for _ in range(n)))
    for _ in range(30):
        n = r.randrange(200, 470)
        p = r.choice([0.2, 0.35, 0.65, 0.8])
        out.append(''.join('[' if r.random() < p else ']' for _ in range(n)))
    out += ['[' * 234 + ']' * 234, '[' * 469, ']' * 469, '[]' * 234, '][' * 234, ']' * 200 + '[' * 200,
            '[]' * 100 + '[' * 200, '[' * 100 + ']' * 99 + '[' * 100, '[' * 233 + ']' * 233 + '[',
            ']' * 100 + '[' * 100 + ']' * 100, '[]' * 100 + ']' * 100, '[' * 200 + '[]' * 100,
            '[' * 150 + ']' * 150 + '[' * 150, '[]' * 233 + '[[', ('[]' * 50 + ']') * 4,
            ('[' + '[]' * 50) * 4, '[' * 468 + ']', '[' + ']' * 468, '[[' + ']' * 467]
    out += ['[[]]', '[]]]]]]][[[[[]', '[][]', '[]', '[[][]]', '[[]][[', '[[[[]]]]', '[]]]]]]]]]]',
            '[][][[]]', '[[]', '[]]', '', '[[[[[[[[', ']]]]]]]]', '[][][]', '[[][][', '[[', '[', ']',
            '[[]]]', '][[', '[][', '[]]', '[][][][][]', '[[][][]', '[][][]]', '[[][]', '[][[]', '[[]][]',
            '[]][[]]', '][', '[]][', '[]][]']
    # exhaustive up to length 9
    for n in range(1, 10):
        for m in range(1 << n):
            out.append(''.join('[' if (m >> j) & 1 else ']' for j in range(n)))
    return [(s,) for s in out]


def _gen_P160(r):
    OPS = ['+', '-', '*', '//', '**']
    out = [(['+', '*', '-'], [2, 3, 4, 5]), (['+'], [1, 2]), (['**'], [2, 3]), (['//'], [7, 2]),
           (['-'], [3, 5]), (['*'], [0, 9]), (['**', '**'], [2, 3, 2]), (['//', '*'], [9, 2, 3]),
           (['*', '//'], [9, 2, 3]), (['-', '-'], [10, 3, 2]), (['**'], [0, 0]), (['**', '+'], [3, 0, 4]),
           (['+', '*', '**'], [1, 2, 3, 2]), (['*', '**', '*'], [2, 3, 2, 5]),
           (['-', '//', '+'], [10, 9, 3, 1]), (['//', '//'], [100, 7, 2]), (['-', '**'], [2, 3, 3])]
    guard = 0
    while len(out) < 450 and guard < 5000:
        guard += 1
        k = r.randrange(1, 10)
        ops = [r.choice(OPS) for _ in range(k)]
        for i in range(2, k):
            if ops[i] == '**' and ops[i - 1] == '**' and ops[i - 2] == '**':
                ops[i] = '+'
        mag = r.choice([10, 10, 100, 1000, 10**6])
        xs = [r.randrange(0, mag + 1) for _ in range(k + 1)]
        i = 0
        while i < k:
            if ops[i] == '**':
                j = i
                while j < k and ops[j] == '**':
                    j += 1
                L = j - i
                if L == 1:
                    xs[i] = r.randrange(0, 31)
                    xs[i + 1] = r.randrange(0, 9)
                else:
                    for q in range(i, j + 1):
                        xs[q] = r.randrange(0, 5)
                i = j
            else:
                i += 1
        for i in range(k):
            if ops[i] == '//' and xs[i + 1] == 0:
                xs[i + 1] = r.randrange(1, 10)
        try:
            _ref_do_algebra(ops, xs)
        except Exception:
            continue
        out.append((ops, xs))
    return out


# task id -> (function name, reference, generator, seed)
_TASKS = {
    'P015': ('string_sequence', _ref_string_sequence, _gen_P015, 15),
    'P019': ('sort_numbers', _ref_sort_numbers, _gen_P019, 19),
    'P028': ('concatenate', _ref_concatenate, _gen_P028, 28),
    'P035': ('max_element', _ref_max_element, _gen_P035, 35),
    'P043': ('pairs_sum_to_zero', _ref_pairs_sum_to_zero, _gen_P043, 43),
    'P047': ('median', _ref_median, _gen_P047, 47),
    'P053': ('add', _ref_add, _gen_P053, 53),
    'P055': ('fib', _ref_fib, _gen_P055, 55),
    'P064': ('vowels_count', _ref_vowels_count, _gen_P064, 64),
    'P075': ('is_multiply_prime', _ref_is_multiply_prime, _gen_P075, 75),
    'P077': ('iscube', _ref_iscube, _gen_P077, 77),
    'P095': ('check_dict_case', _ref_check_dict_case, _gen_P095, 95),
    'P107': ('even_odd_palindrome', _ref_even_odd_palindrome, _gen_P107, 107),
    'P111': ('histogram', _ref_histogram, _gen_P111, 111),
    'P116': ('sort_array', _ref_sort_array, _gen_P116, 116),
    'P121': ('solution', _ref_solution, _gen_P121, 121),
    'P125': ('split_words', _ref_split_words, _gen_P125, 125),
    'P131': ('digits', _ref_digits, _gen_P131, 131),
    'P132': ('is_nested', _ref_is_nested, _gen_P132, 132),
    'P160': ('do_algebra', _ref_do_algebra, _gen_P160, 160),
}


class _Case(object):
    __slots__ = ("args", "exp", "limit")

    def __init__(self, args, exp, limit):
        self.args = args
        self.exp = exp
        self.limit = limit


_CACHE = {}


def _build_cases(task_id):
    if task_id in _CACHE:
        return _CACHE[task_id]
    name, ref, gen, seed = _TASKS[task_id]
    r = random.Random(seed * 7919 + 13)
    cases = []
    for args in gen(r):
        a = copy.deepcopy(args)
        t = time.perf_counter()
        exp = ref(*a)
        dt = time.perf_counter() - t
        cases.append(_Case(list(args), exp, max(_MIN_CASE_LIMIT, 4.0 * dt)))
    _CACHE[task_id] = cases
    return cases


def verify(task_id, code):
    """Return "PASS" or "FAIL". Never raises."""
    try:
        if not isinstance(task_id, str) or task_id not in _TASKS:
            return FAIL
        if not isinstance(code, str):
            return FAIL
        name = _TASKS[task_id][0]
        cases = _build_cases(task_id)
        return PASS if _run_cases(name, code, cases) else FAIL
    except BaseException:
        return FAIL
