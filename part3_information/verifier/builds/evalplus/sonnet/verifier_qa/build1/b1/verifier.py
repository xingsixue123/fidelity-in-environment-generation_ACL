"""Hidden grader: verify(task_id, code) -> "PASS" | "FAIL".

Design (see DECISIONS.md for the per-task rules):
  * tests.json (next to this file, built by gen_tests.py) holds the test inputs and the precomputed
    expected outputs.  The submission only ever sees the inputs.
  * The submission is run unmodified in a separate Python process (sys.executable) by a small harness
    (_HARNESS below).  The harness executes the program as a module called "submission" (so an
    ``if __name__ == "__main__"`` block does not run), looks up the task's function name in the module
    namespace, calls it on every test input in a fixed order with a per-input time limit, and sends the
    returned values back over a private pipe in a tagged JSON encoding.
  * The parent process compares the returned values with the expected ones (rules per task below),
    enforces hard deadlines and kills the whole process group at the end.
  * Never raises: any internal problem is reported as "FAIL".
"""
import json
import math
import os
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))

TEST_LIMIT = 4.0       # seconds per test input (max(4 s, 4 x reference time); reference is ~ms everywhere)
GRACE = 2.0            # extra wall time the parent grants before it kills a stuck child
LOAD_LIMIT = 8.0       # seconds for running the submission's module-level code
OVERALL_LIMIT = 25.0   # absolute wall-clock cap for one verify() call
MEM_LIMIT = 4 << 30    # RLIMIT_AS for the child (address space; generous so that importing numpy is safe)
MAX_CODE = 2_000_000   # characters
MAX_MSG = 16 << 20     # bytes of pending (unparsed) pipe data

# --------------------------------------------------------------------------- child harness
_HARNESS = r'''
import sys, os, json, time, signal, types, copy, random, numbers, decimal


class _Timeout(BaseException):
    pass


_fired = [False]


def _on_alarm(signum, frame):
    _fired[0] = True
    raise _Timeout()


def _desc(e):
    try:
        return (type(e).__name__ + ": " + str(e))[:300]
    except BaseException:
        return type(e).__name__


def enc(v, depth=0, budget=None):
    if budget is None:
        budget = [200000]
    budget[0] -= 1
    if budget[0] < 0 or depth > 40:
        return ["o", "too big"]
    if v is None:
        return ["n"]
    t = type(v)
    if t is bool:
        return ["b", v]
    if t is int:
        return ["i", str(v)]
    if t is float:
        return ["f", repr(v)]
    if t is str:
        return ["s", v]
    if t is list:
        return ["l", [enc(e, depth + 1, budget) for e in v]]
    if t is tuple:
        return ["t", [enc(e, depth + 1, budget) for e in v]]
    np = sys.modules.get("numpy")
    if np is not None and isinstance(v, np.generic):
        return enc(v.item(), depth + 1, budget)
    if isinstance(v, (list, tuple, dict, set, frozenset, bytes, bytearray, str)):
        return ["o", t.__name__]
    if isinstance(v, int):
        return ["i", str(int(v))]
    if isinstance(v, float):
        return ["f", repr(float(v))]
    if isinstance(v, (numbers.Real, decimal.Decimal)):
        try:
            n, d = v.as_integer_ratio()
        except BaseException:
            try:
                n, d = v.numerator, v.denominator
            except BaseException:
                return ["o", t.__name__]
        return ["q", str(n), str(d)]
    return ["o", t.__name__]


def main():
    workdir, fname, wfd, limit, mem = sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4]), int(sys.argv[5])
    out = os.fdopen(wfd, "w", encoding="utf-8", newline="\n")

    def send(o):
        out.write(json.dumps(o) + "\n")
        out.flush()

    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
    except BaseException:
        pass
    path = os.path.join(workdir, "submission.py")
    with open(path, "rb") as f:
        src = f.read().decode("utf-8", "surrogatepass")
    if src.startswith("\ufeff"):
        src = src[1:]
    with open(os.path.join(workdir, "cases.json"), "r", encoding="utf-8") as f:
        cases = json.load(f)
    random.seed(0)
    mod = types.ModuleType("submission")
    mod.__file__ = path
    sys.modules["submission"] = mod
    try:
        code_obj = compile(src, path, "exec", dont_inherit=True)
        exec(code_obj, mod.__dict__)
    except BaseException as e:
        send(["E", "load", _desc(e)])
        return
    fn = mod.__dict__.get(fname)
    if not callable(fn):
        send(["E", "nofunc", fname])
        return
    send(["L"])
    signal.signal(signal.SIGALRM, _on_alarm)
    for idx in range(len(cases)):
        args = copy.deepcopy(cases[idx])
        random.seed(idx)
        np = sys.modules.get("numpy")
        if np is not None:
            try:
                np.random.seed(idx)
            except BaseException:
                pass
        el = 0.0
        _fired[0] = False
        try:
            signal.setitimer(signal.ITIMER_REAL, limit)
            t0 = time.perf_counter()
            try:
                res = fn(*args)
            finally:
                el = time.perf_counter() - t0
                signal.setitimer(signal.ITIMER_REAL, 0)
        except _Timeout:
            send(["T", idx])
            return
        except BaseException as e:
            send(["X", idx, _desc(e)])
            return
        if _fired[0]:   # the alarm went off even though the submission swallowed the exception
            send(["T", idx])
            return
        try:
            payload = enc(res)
        except BaseException:
            payload = ["o", "enc"]
        send(["R", idx, el, payload])
    send(["D"])


main()
'''

# --------------------------------------------------------------------------- tests
_TESTS = None


def _load_tests():
    global _TESTS
    if _TESTS is None:
        with open(os.path.join(HERE, "tests.json"), "r", encoding="utf-8") as f:
            _TESTS = json.load(f)
    return _TESTS


# --------------------------------------------------------------------------- comparison (parent side)
_NUM = ("b", "i", "f", "q")


def _num(e):
    t = e[0]
    if t == "b":
        return 1 if e[1] else 0
    if t == "i":
        return int(e[1])
    if t == "f":
        return float(e[1])
    if t == "q":
        return Fraction(int(e[1]), int(e[2]))
    raise ValueError("not numeric")


def _same(exp, got):
    """Scalars: plain Python == (15.0 == 15, 1 == True ...).  Containers: exact type, same length,
    elements compared recursively.  Strings exact, None only matches None."""
    try:
        if not isinstance(got, list) or not got:
            return False
        te, tg = exp[0], got[0]
        if te in _NUM:
            if tg not in _NUM:
                return False
            return bool(_num(exp) == _num(got))
        if te == "n":
            return tg == "n"
        if te == "s":
            return tg == "s" and isinstance(got[1], str) and exp[1] == got[1]
        if te in ("l", "t"):
            if tg != te or not isinstance(got[1], list) or len(got[1]) != len(exp[1]):
                return False
            return all(_same(a, b) for a, b in zip(exp[1], got[1]))
    except Exception:
        return False
    return False


def _poly(xs, x):  # exactly the stub's poly()
    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])


def _check(mode, args, exp, got):
    if mode == "exact":
        return _same(exp, got)
    try:
        if not isinstance(got, list) or not got or got[0] not in _NUM:
            return False
        g = float(_num(got))
        if not math.isfinite(g):
            return False
        if mode == "approx":          # P002: absolute tolerance 1e-6
            return abs(g - float(exp[1])) <= 1e-6
        if mode == "zero":            # P032: residual of the stub's poly()
            xs = args[0]
            if all(c == 0 for c in xs):
                return True           # any finite number is a root of the zero polynomial
            return abs(_poly(xs, g)) <= 1e-4
    except Exception:   # OverflowError, ValueError, ZeroDivisionError ...
        return False
    return False


# --------------------------------------------------------------------------- runner
def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
    try:
        proc.wait(timeout=5)
    except Exception:
        pass


def _child_env(workdir):
    env = dict(os.environ)
    for k in ("PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONBREAKPOINT", "PYTHONFAULTHANDLER", "PYTHONDEVMODE",
              "PYTHONTRACEMALLOC", "PYTHONWARNINGS", "PYTHONHASHSEED"):
        env.pop(k, None)
    env.update({
        "PYTHONHASHSEED": "0",               # reproducible set/dict-of-str iteration order
        "PYTHONDONTWRITEBYTECODE": "1",
        "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
        "HOME": workdir, "TMPDIR": workdir,
    })
    return env


def _run(task, code):
    """returns (verdict, info)"""
    entry = _load_tests()[task]
    fname, mode, cases = entry["fn"], entry["mode"], entry["cases"]
    n = len(cases)
    workdir = tempfile.mkdtemp(prefix="vfy_")
    proc = None
    rfd = wfd = None
    try:
        with open(os.path.join(workdir, "submission.py"), "wb") as f:
            f.write(code.encode("utf-8", "surrogatepass"))
        with open(os.path.join(workdir, "cases.json"), "w", encoding="utf-8") as f:
            json.dump([c["args"] for c in cases], f)
        rfd, wfd = os.pipe()
        cmd = [sys.executable or "python3", "-X", "utf8"]
        if sys.version_info >= (3, 11):
            cmd.append("-P")  # do not put the cwd on sys.path
        cmd += ["-c", _HARNESS, workdir, fname, str(wfd), repr(TEST_LIMIT), str(MEM_LIMIT)]
        try:
            proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, cwd=workdir, env=_child_env(workdir),
                                    pass_fds=(wfd,), start_new_session=True, close_fds=True)
        finally:
            os.close(wfd)
            wfd = None
        t_start = time.monotonic()
        overall = t_start + OVERALL_LIMIT
        phase = t_start + LOAD_LIMIT
        buf = b""
        nxt = 0
        while True:
            now = time.monotonic()
            limit_t = min(phase, overall)
            if now >= limit_t:
                return "FAIL", "timeout (idx %d)" % nxt
            ready, _, _ = select.select([rfd], [], [], limit_t - now)
            if not ready:
                continue
            chunk = os.read(rfd, 1 << 20)
            if not chunk:
                return "FAIL", "child ended early (idx %d)" % nxt
            buf += chunk
            if len(buf) > MAX_MSG:
                return "FAIL", "output too large"
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                try:
                    msg = json.loads(line.decode("utf-8"))
                    kind = msg[0]
                except Exception:
                    return "FAIL", "bad message"
                if kind == "L":
                    phase = time.monotonic() + TEST_LIMIT + GRACE
                elif kind == "R":
                    try:
                        idx, el, payload = msg[1], float(msg[2]), msg[3]
                    except Exception:
                        return "FAIL", "bad result message"
                    if idx != nxt:
                        return "FAIL", "out-of-order result"
                    if el > TEST_LIMIT + 0.05:
                        return "FAIL", "too slow on idx %d (%.2fs)" % (idx, el)
                    c = cases[idx]
                    if not _check(mode, c["args"], c["exp"], payload):
                        return "FAIL", "wrong answer idx %d args=%s got=%s" % (
                            idx, json.dumps(c["args"])[:150], json.dumps(payload)[:150])
                    nxt += 1
                    if nxt == n:
                        return "PASS", "ok"
                    phase = time.monotonic() + TEST_LIMIT + GRACE
                elif kind == "D":
                    return ("PASS", "ok") if nxt == n else ("FAIL", "incomplete")
                else:  # "E" load error / missing function, "T" timeout, "X" exception
                    return "FAIL", "%s %s" % (kind, " ".join(str(m) for m in msg[1:])[:300])
    finally:
        if proc is not None:
            _kill_group(proc)
        for fd in (rfd, wfd):
            if fd is not None:
                try:
                    os.close(fd)
                except Exception:
                    pass
        shutil.rmtree(workdir, ignore_errors=True)


def verify_detail(task_id, code):
    try:
        if isinstance(code, (bytes, bytearray)):
            code = bytes(code).decode("utf-8")
        if not isinstance(code, str) or len(code) > MAX_CODE:
            return "FAIL", "bad code"
        task = str(task_id).strip().upper()
        if task not in _load_tests():
            return "FAIL", "unknown task"
        return _run(task, code)
    except Exception as e:  # never raise
        return "FAIL", "internal: %s: %s" % (type(e).__name__, e)


def verify(task_id: str, code: str) -> str:
    return verify_detail(task_id, code)[0]


if __name__ == "__main__":
    if len(sys.argv) == 3:
        with open(sys.argv[2], "r", encoding="utf-8") as fh:
            print(verify_detail(sys.argv[1], fh.read()))
