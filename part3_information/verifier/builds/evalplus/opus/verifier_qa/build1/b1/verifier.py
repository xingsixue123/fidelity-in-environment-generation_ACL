"""Hidden grader for the function-level coding tasks.

    verify(task_id, code) -> "PASS" | "FAIL"

The submission is executed in a separate Python subprocess (sys.executable).
The child only receives the test *inputs*; every returned value is encoded into
a restricted, type-tagged JSON form, sent back over a private pipe and compared
against the precomputed expected outputs in *this* process.  See DECISIONS.md.
"""
import ast
import json
import math
import os
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from decimal import Decimal
from fractions import Fraction

_HERE = os.path.dirname(os.path.abspath(__file__))
_DATA_FILE = os.path.join(_HERE, "tests_data.json")

PER_TEST_LIMIT = 4.0       # seconds of wall clock per test input
LOAD_LIMIT = 10.0          # interpreter start + executing the submission's top level
TOTAL_LIMIT = 28.0         # hard cap for one verify() call (README: at most ~30 s)
MEM_LIMIT = 2 << 30        # resident memory of the child (bytes)
FLOAT_ABS_TOL = 1e-6       # truncate_number
ROOT_RESIDUAL = 1e-4       # find_zero: |poly(xs, x)| <= ROOT_RESIDUAL
MAX_OUTPUT = 64 << 20      # bytes accepted from the result pipe

# ---------------------------------------------------------------------------
# child-side runner (executed with  python -c _RUNNER <fd> <workdir>)
# ---------------------------------------------------------------------------
_RUNNER = r'''
import sys, os

def _run():
    import json, ast, types, random, decimal, fractions
    fd = int(sys.argv[1])
    workdir = sys.argv[2]
    _write = os.write
    _dumps = json.dumps
    _isinstance = isinstance
    _type = type
    _len = len
    _modules = sys.modules
    Decimal = decimal.Decimal
    Fraction = fractions.Fraction
    MAX_NODES = 1000000
    MAX_DEPTH = 200
    MAX_LINE = 32 << 20

    def send(obj):
        data = (_dumps(obj) + "\n").encode("ascii")
        while data:
            n = _write(fd, data)
            data = data[n:]

    try:
        import resource
        for lim, val in ((resource.RLIMIT_CORE, 0), (resource.RLIMIT_FSIZE, 64 << 20)):
            try:
                soft, hard = resource.getrlimit(lim)
                if hard != resource.RLIM_INFINITY:
                    val = min(val, hard)
                resource.setrlimit(lim, (val, hard))
            except Exception:
                pass
    except Exception:
        pass

    ppath = os.path.join(workdir, "payload.json")
    with open(ppath, encoding="utf-8") as fh:
        payload = json.load(fh)
    try:
        os.remove(ppath)
    except OSError:
        pass
    code = payload["code"]
    fname = payload["func"]
    all_args = [ast.literal_eval(s) for s in payload["args"]]
    del payload

    class _TooBig(Exception):
        pass

    def enc(x, depth, budget):
        budget[0] -= 1
        if budget[0] < 0 or depth > MAX_DEPTH:
            raise _TooBig()
        t = _type(x)
        if x is None:
            return None
        if t is bool:
            return ["b", x]
        if t is int:
            return ["i", hex(x)]
        if t is float:
            return ["f", float.__repr__(x)]
        if t is str:
            return ["s", x]
        if t is list:
            return ["L", [enc(v, depth + 1, budget) for v in x]]
        if t is tuple:
            return ["T", [enc(v, depth + 1, budget) for v in x]]
        np = _modules.get("numpy")
        if np is not None:
            try:
                is_np = _isinstance(x, np.generic) or (_isinstance(x, np.ndarray) and x.ndim == 0)
            except Exception:
                is_np = False
            if is_np:
                return enc(x.item(), depth + 1, budget)
        if _isinstance(x, bool):
            return ["b", bool(x)]
        if _isinstance(x, int):
            return ["i", hex(int.__index__(x))]
        if _isinstance(x, float):
            return ["f", float.__repr__(float.__float__(x))]
        if _isinstance(x, complex):
            c = complex.__add__(x, 0j)
            return ["c", float.__repr__(c.real), float.__repr__(c.imag)]
        if _isinstance(x, str):
            return ["s", str.__str__(x)]
        if _isinstance(x, Decimal):
            return ["d", Decimal.__str__(x)]
        if _isinstance(x, Fraction):
            return ["q", hex(int.__index__(x.numerator)), hex(int.__index__(x.denominator))]
        try:
            name = str(t.__module__) + "." + str(t.__qualname__)
        except Exception:
            name = "?"
        return ["o", name[:200]]

    def describe(e):
        try:
            name = _type(e).__name__
        except Exception:
            name = "?"
        try:
            msg = str(e)[:300]
        except Exception:
            msg = ""
        return name + ": " + msg

    random.seed(0)
    src_path = os.path.join(workdir, "_submission.py")
    mod = types.ModuleType("submission")
    mod.__file__ = src_path
    sys.modules["submission"] = mod
    sys.argv[:] = [src_path]
    if code.startswith("\ufeff"):      # a UTF-8 BOM is accepted by "python file.py" too
        code = code[1:]
    try:
        code_obj = compile(code, src_path, "exec", dont_inherit=True)
        del code
        exec(code_obj, mod.__dict__)
    except BaseException as e:
        send({"k": "load", "ok": False, "e": describe(e)})
        return
    f = mod.__dict__.get(fname)
    if f is None or not callable(f):
        send({"k": "load", "ok": False, "e": "no callable named %r" % fname})
        return
    send({"k": "load", "ok": True})
    for i, args in enumerate(all_args):
        try:
            r = f(*args)
        except BaseException as e:
            send({"k": "err", "i": i, "e": describe(e)})
            return
        try:
            line = _dumps({"k": "res", "i": i, "r": enc(r, 0, [MAX_NODES])})
            if _len(line) > MAX_LINE:
                raise _TooBig()
        except BaseException:
            line = _dumps({"k": "res", "i": i, "r": ["o", "unencodable or too large"]})
        data = (line + "\n").encode("ascii")
        while data:
            n = _write(fd, data)
            data = data[n:]
    send({"k": "done"})

_run()
'''


# ---------------------------------------------------------------------------
# test data
# ---------------------------------------------------------------------------
_DATA = None
_DATA_LOCK = threading.Lock()


def _load_data():
    global _DATA
    with _DATA_LOCK:
        if _DATA is None:
            with open(_DATA_FILE, encoding="utf-8") as fh:
                raw = json.load(fh)
            data = {}
            for tid, t in raw.items():
                tests = []
                for a_repr, e_repr in t["tests"]:
                    args = ast.literal_eval(a_repr)
                    exp = ast.literal_eval(e_repr) if e_repr is not None else None
                    tests.append((a_repr, args, exp))
                data[tid] = {"func": t["func"], "mode": t["mode"], "tests": tests}
            _DATA = data
        return _DATA


# ---------------------------------------------------------------------------
# decoding / comparison (parent side)
# ---------------------------------------------------------------------------
class _Opaque(object):
    """A returned value of a type the grader does not accept; equal to nothing."""
    __slots__ = ("name",)

    def __init__(self, name):
        self.name = name

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True

    __hash__ = None

    def __repr__(self):
        return "<unsupported %s>" % (self.name,)


def _decode(v, depth=0):
    if depth > 250:
        raise ValueError("too deep")
    if v is None:
        return None
    tag = v[0]
    if tag == "b":
        return bool(v[1])
    if tag == "i":
        return int(v[1], 16)
    if tag == "f":
        return float(v[1])
    if tag == "s":
        if not isinstance(v[1], str):
            raise ValueError("bad str")
        return v[1]
    if tag == "L":
        return [_decode(x, depth + 1) for x in v[1]]
    if tag == "T":
        return tuple(_decode(x, depth + 1) for x in v[1])
    if tag == "c":
        return complex(float(v[1]), float(v[2]))
    if tag == "d":
        return Decimal(v[1])
    if tag == "q":
        return Fraction(int(v[1], 16), int(v[2], 16))
    if tag == "o":
        return _Opaque(str(v[1]))
    raise ValueError("unknown tag")


def _equal(exp, got):
    """Containers (list/tuple) must have exactly the expected type; scalars are
    compared with plain Python ==."""
    if type(exp) in (list, tuple):
        if type(got) is not type(exp) or len(got) != len(exp):
            return False
        return all(_equal(e, g) for e, g in zip(exp, got))
    if type(got) in (list, tuple) or isinstance(got, _Opaque):
        return False
    try:
        return bool(exp == got)
    except Exception:
        return False


def _close(exp, got):
    if type(got) in (list, tuple, str) or got is None or isinstance(got, _Opaque):
        return False
    try:
        if isinstance(got, Decimal):
            got = float(got)
        return bool(abs(got - exp) <= FLOAT_ABS_TOL)
    except Exception:
        return False


def _short_repr(v, limit=200):
    try:
        r = repr(v)
    except Exception:
        r = "<%s>" % type(v).__name__
    return r if len(r) <= limit else r[:limit] + "..."


def _poly(xs, x):
    # exactly the stub's poly()
    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])


def _root_ok(xs, got):
    if not isinstance(got, (int, float, Fraction, Decimal)):   # bool is an int
        return False
    try:
        x = float(got)
    except Exception:
        return False
    if not math.isfinite(x):
        return False
    if not any(xs):
        return True
    try:
        r = _poly(xs, x)
    except Exception:
        return False
    return abs(r) <= ROOT_RESIDUAL


def _check(mode, args, exp, got):
    if mode == "eq":
        return _equal(exp, got)
    if mode == "abs_tol":
        return _close(exp, got)
    if mode == "poly_root":
        return _root_ok(args[0], got)
    return False


# ---------------------------------------------------------------------------
# subprocess management
# ---------------------------------------------------------------------------
def _child_env(workdir):
    env = dict(os.environ)
    for k in ("PYTHONINSPECT", "PYTHONSTARTUP", "PYTHONDEBUG", "PYTHONVERBOSE",
              "PYTHONTRACEMALLOC", "PYTHONPROFILEIMPORTTIME", "PYTHONDEVMODE",
              "PYTHONWARNINGS", "PYTHONINTMAXSTRDIGITS"):
        env.pop(k, None)
    env.update({
        "PYTHONHASHSEED": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8:backslashreplace",
        "PYTHONBREAKPOINT": "0",
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
        "TMPDIR": workdir,
    })
    return env


def _rss_bytes(pid):
    try:
        with open("/proc/%d/statm" % pid) as fh:
            return int(fh.read().split()[1]) * os.sysconf("SC_PAGE_SIZE")
    except Exception:
        return 0


def _kill(proc):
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


def _run(task, code):
    """Return (verdict, reason)."""
    tests = task["tests"]
    mode = task["mode"]
    workdir = tempfile.mkdtemp(prefix="verify_")
    rfd = wfd = None
    proc = None
    try:
        with open(os.path.join(workdir, "payload.json"), "w", encoding="utf-8") as fh:
            json.dump({"code": code, "func": task["func"], "args": [t[0] for t in tests]},
                      fh, ensure_ascii=True)
        try:
            with open(os.path.join(workdir, "_submission.py"), "w", encoding="utf-8",
                      errors="surrogatepass") as fh:
                fh.write(code)
        except Exception:
            pass
        rfd, wfd = os.pipe()
        exe = sys.executable or "python3"
        for attempt in range(3):     # retry only transient spawn errors (EAGAIN, ...)
            try:
                proc = subprocess.Popen(
                    [exe, "-c", _RUNNER, str(wfd), workdir],
                    cwd=workdir, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, pass_fds=(wfd,), env=_child_env(workdir),
                    start_new_session=True, close_fds=True)
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(0.5)
        start = time.monotonic()
        os.close(wfd)
        wfd = None
        poller = select.poll()
        poller.register(rfd, select.POLLIN | select.POLLHUP | select.POLLERR)

        total_deadline = start + TOTAL_LIMIT
        phase_deadline = start + LOAD_LIMIT
        loaded = False
        nxt = 0
        buf = b""
        received = 0
        while True:
            now = time.monotonic()
            deadline = min(phase_deadline, total_deadline)
            if now >= deadline:
                if not loaded:
                    return "FAIL", "timeout while loading the program"
                if now >= total_deadline:
                    return "FAIL", "total time limit exceeded (at test %d)" % nxt
                return "FAIL", "time limit exceeded on test %d: %s" % (nxt, tests[nxt][0][:200])
            ready = poller.poll(max(1, int(min(0.05, deadline - now) * 1000)))
            if _rss_bytes(proc.pid) > MEM_LIMIT:
                return "FAIL", "memory limit exceeded"
            if not ready:
                continue
            chunk = os.read(rfd, 1 << 16)
            if not chunk:
                return "FAIL", "program exited prematurely (at test %d)" % nxt
            received += len(chunk)
            if received > MAX_OUTPUT:
                return "FAIL", "too much output on result channel"
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                msg = json.loads(line.decode("ascii"))
                kind = msg.get("k")
                if not loaded:
                    if kind != "load":
                        return "FAIL", "protocol error"
                    if not msg.get("ok"):
                        return "FAIL", "program failed to load: %s" % msg.get("e")
                    loaded = True
                    if not tests:
                        return "PASS", "no tests"
                    phase_deadline = time.monotonic() + PER_TEST_LIMIT
                    continue
                if kind == "err" and msg.get("i") == nxt:
                    return "FAIL", "exception on test %d %s: %s" % (nxt, tests[nxt][0][:200], msg.get("e"))
                if kind != "res" or msg.get("i") != nxt:
                    return "FAIL", "protocol error"
                a_repr, args, exp = tests[nxt]
                got = _decode(msg.get("r"))
                if not _check(mode, args, exp, got):
                    return "FAIL", "wrong answer on test %d: input %s expected %s got %s" % (
                        nxt, a_repr[:200], _short_repr(exp), _short_repr(got))
                nxt += 1
                if nxt == len(tests):
                    return "PASS", "all %d tests passed" % len(tests)
                phase_deadline = time.monotonic() + PER_TEST_LIMIT
    finally:
        if proc is not None:
            _kill(proc)
        for fd in (rfd, wfd):
            if fd is not None:
                try:
                    os.close(fd)
                except Exception:
                    pass
        shutil.rmtree(workdir, ignore_errors=True)


def verify_detail(task_id, code):
    """Like verify() but returns (verdict, reason)."""
    try:
        data = _load_data()
        if not isinstance(task_id, str) or task_id not in data:
            return "FAIL", "unknown task id"
        if not isinstance(code, str):
            return "FAIL", "code is not a string"
        return _run(data[task_id], code)
    except Exception as e:  # the grader itself must never raise
        return "FAIL", "grader error: %s: %s" % (type(e).__name__, e)


def verify(task_id: str, code: str) -> str:
    return verify_detail(task_id, code)[0]


if __name__ == "__main__":
    # usage: python verifier.py TASK_ID file.py
    tid, path = sys.argv[1], sys.argv[2]
    with open(path, encoding="utf-8") as fh:
        print(*verify_detail(tid, fh.read()))
