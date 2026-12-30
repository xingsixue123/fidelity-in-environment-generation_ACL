"""Hidden grader for the function-level coding tasks P001 ... P150.

Public API:
    verify(task_id: str, code: str) -> "PASS" | "FAIL"
    verify_detailed(task_id, code) -> (verdict, reason)     # same verdict, plus a reason

The submitted program never runs in this process.  For every verify() call the
submission is executed in a fresh child process (sys.executable) that

  * runs the whole program text as a module named "solution" (top-level code runs,
    `if __name__ == "__main__":` blocks do not),
  * looks up the task's function and calls it on every hidden test input
    (fixed, see tests.json), in a fixed order, with fresh copies of the arguments,
  * streams each return value back over a private pipe in a tagged, type-preserving
    encoding.

The expected outputs never leave this process; comparison happens here.
Limits: 4 s per test input, 10 s for program start-up (imports + top-level code),
25 s overall, 4 GiB address space, 60 s CPU, 64 MiB written files.
See DECISIONS.md for the per-task decisions.
"""

import ast
import json
import math
import os
import selectors
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from decimal import Decimal
from fractions import Fraction

_HERE = os.path.dirname(os.path.abspath(__file__))
_TESTS_FILE = os.path.join(_HERE, "tests.json")

PER_TEST_LIMIT = 4.0          # seconds of wall clock per test input
STARTUP_LIMIT = 10.0          # seconds until the program is loaded and the function found
TOTAL_LIMIT = 25.0            # hard cap for one verify() call
FLOAT_TOL = 1e-6              # absolute tolerance (P021, P045)
MAX_MESSAGE_BYTES = 16 * 1024 * 1024

_LIMITS = {
    "RLIMIT_AS": 4 * 1024 ** 3,
    "RLIMIT_CPU": 60,
    "RLIMIT_FSIZE": 64 * 1024 ** 2,
    "RLIMIT_CORE": 0,
}

PASS, FAIL = "PASS", "FAIL"

# ---------------------------------------------------------------------------
# Child-side harness (written to a private temp dir for every call)
# ---------------------------------------------------------------------------

_HARNESS = r'''
import os
import sys


def _harness():
    here = os.path.dirname(os.path.abspath(__file__))
    if sys.path and os.path.abspath(sys.path[0] or os.curdir) == here:
        del sys.path[0]
    import ast
    import json
    import types
    try:
        import resource
    except ImportError:
        resource = None

    res_fd = int(sys.argv[1])
    job_path = sys.argv[2]
    _write, _exit, _dumps, _leval = os.write, os._exit, json.dumps, ast.literal_eval
    _isinstance, _type, _hex, _len = isinstance, type, hex, len

    def send(msg):
        data = (_dumps(msg) + "\n").encode("ascii")
        view = memoryview(data)
        while _len(view):
            view = view[_write(res_fd, view):]

    def describe(e):
        try:
            text = str(e)
        except BaseException:
            text = "?"
        try:
            name = _type(e).__name__
        except BaseException:
            name = "?"
        return (name + ": " + text)[:500]

    with open(job_path, encoding="utf-8", errors="surrogatepass") as f:
        job = json.load(f)
    try:
        os.unlink(job_path)
    except OSError:
        pass

    if resource is not None:
        for name, val in job["limits"].items():
            lim = getattr(resource, name, None)
            if lim is None:
                continue
            try:
                soft, hard = resource.getrlimit(lim)
                if hard != resource.RLIM_INFINITY:
                    val = min(val, hard)
                resource.setrlimit(lim, (val, val))
            except (ValueError, OSError):
                pass

    src = job["src"]
    entry = job["entry"]
    inputs = job["inputs"]

    # ---- type-preserving encoding of return values -------------------------
    budget = [0]

    def enc(o, depth):
        budget[0] += 1
        if budget[0] > 2000000 or depth > 200:
            raise ValueError("returned value too large or too deeply nested")
        t = _type(o)
        if o is None:
            return ["n"]
        if t is bool:
            return ["b", o]
        if t is int:
            return ["i", _hex(o)]
        if t is float:
            return ["f", o.hex()]
        if t is str:
            return ["s", o]
        if t is list:
            return ["l", [enc(x, depth + 1) for x in o]]
        if t is tuple:
            return ["t", [enc(x, depth + 1) for x in o]]
        mod = getattr(t, "__module__", None) or ""
        name = getattr(t, "__qualname__", None) or getattr(t, "__name__", "?")
        if mod == "numpy" or mod.startswith("numpy."):
            # numpy scalars compare like the Python scalars they hold; arrays never
            # equal a list/tuple/str, so they are reported as unsupported.
            if name != "ndarray" and getattr(o, "ndim", None) == 0 and hasattr(o, "item"):
                v = o.item()
                if _type(v) in (bool, int, float, str):
                    return enc(v, depth + 1)
            return ["x", mod + "." + name]
        if _isinstance(o, bool):
            return ["b", bool(o)]
        if _isinstance(o, int):
            return ["i", _hex(int.__index__(o))]
        if _isinstance(o, float):
            return ["f", float.hex(o)]
        if _isinstance(o, str):
            return ["s", str.__str__(o)]
        if _isinstance(o, list):
            return ["l", [enc(x, depth + 1) for x in list.__iter__(o)]]
        if _isinstance(o, tuple):
            return ["t", [enc(x, depth + 1) for x in tuple.__iter__(o)]]
        if mod == "fractions" and name == "Fraction":
            return ["q", _hex(o.numerator), _hex(o.denominator)]
        if mod in ("decimal", "_decimal", "_pydecimal") and name == "Decimal":
            return ["D", str(o)]
        return ["x", mod + "." + name]

    # ---- run the submitted program as module "solution" --------------------
    sol_path = os.path.join(os.getcwd(), "solution.py")
    try:
        with open(sol_path, "w", encoding="utf-8", errors="surrogatepass") as f:
            f.write(src)
    except BaseException:
        pass
    module = types.ModuleType("solution")
    module.__file__ = sol_path
    sys.modules["solution"] = module
    sys.argv = [sol_path]
    try:
        code = compile(src, sol_path, "exec", dont_inherit=True)
        exec(code, module.__dict__)
    except BaseException as e:
        send(["load_error", "program raised " + describe(e)])
        _exit(0)
    fn = module.__dict__.get(entry)
    if fn is None or not callable(fn):
        send(["load_error", "function %r is not defined" % entry])
        _exit(0)
    send(["ready"])

    for i, arg_text in enumerate(inputs):
        args = _leval(arg_text)
        try:
            result = fn(*args)
        except BaseException as e:
            send(["exc", i, describe(e)])
            _exit(0)
        try:
            budget[0] = 0
            payload = enc(result, 0)
        except BaseException as e:
            send(["enc_error", i, describe(e)])
            _exit(0)
        send(["res", i, payload])
    send(["done"])
    _exit(0)


try:
    _harness()
except BaseException:
    pass
os._exit(3)
'''

# ---------------------------------------------------------------------------
# Test data
# ---------------------------------------------------------------------------

_TASKS = None


def _load_tasks():
    global _TASKS
    if _TASKS is None:
        with open(_TESTS_FILE, encoding="utf-8") as f:
            raw = json.load(f)
        tasks = {}
        for tid, t in raw.items():
            tasks[tid] = {
                "entry": t["entry"],
                "cmp": t["cmp"],
                "inputs": [a for a, _ in t["tests"]],
                "expected_text": [e for _, e in t["tests"]],
                "expected": None,   # parsed lazily
            }
        _TASKS = tasks
    return _TASKS


def _get_task(task_id):
    tasks = _load_tasks()
    t = tasks.get(task_id)
    if t is not None and t["expected"] is None:
        t["expected"] = [ast.literal_eval(e) for e in t["expected_text"]]
    return t


# ---------------------------------------------------------------------------
# Decoding / comparison (parent side)
# ---------------------------------------------------------------------------


class _Unsupported(object):
    """A returned object of a type the grader does not accept; equals nothing."""
    __slots__ = ("name",)
    __hash__ = None

    def __init__(self, name):
        self.name = name

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True

    def __repr__(self):
        return "<object of type %s>" % self.name


def _decode(e, depth=0):
    if depth > 250 or not isinstance(e, list) or not e:
        raise ValueError("bad encoding")
    tag = e[0]
    if tag == "n":
        return None
    if tag == "b":
        if not isinstance(e[1], bool):
            raise ValueError("bad bool")
        return e[1]
    if tag == "i":
        return int(e[1], 16)
    if tag == "f":
        return float.fromhex(e[1])
    if tag == "s":
        if not isinstance(e[1], str):
            raise ValueError("bad str")
        return e[1]
    if tag == "l":
        return [_decode(x, depth + 1) for x in e[1]]
    if tag == "t":
        return tuple(_decode(x, depth + 1) for x in e[1])
    if tag == "q":
        return Fraction(int(e[1], 16), int(e[2], 16))
    if tag == "D":
        return Decimal(e[1])
    if tag == "x":
        return _Unsupported(str(e[1]))
    raise ValueError("bad tag")


def _as_real(v):
    if isinstance(v, (bool, int, float, Fraction, Decimal)):
        try:
            f = float(v)
        except (OverflowError, ValueError, ArithmeticError):
            return None
        return f if math.isfinite(f) else None
    return None


def _close(got, exp):
    g = _as_real(got)
    return g is not None and abs(g - exp) <= FLOAT_TOL


def _matches(mode, got, exp):
    try:
        if mode == "float":
            return _close(got, exp)
        if mode == "float_list":
            return (isinstance(got, list) and len(got) == len(exp)
                    and all(_close(g, x) for g, x in zip(got, exp)))
        return bool(got == exp)
    except Exception:
        return False


def _short(v, n=200):
    try:
        s = repr(v)
    except Exception:
        s = "?"
    return s if len(s) <= n else s[:n] + "..."


# ---------------------------------------------------------------------------
# Child process management
# ---------------------------------------------------------------------------


def _child_env(tmp):
    env = {}
    for k in ("PATH", "PYTHONPATH", "PYTHONHOME", "LD_LIBRARY_PATH", "VIRTUAL_ENV",
              "CONDA_PREFIX", "SYSTEMROOT"):
        if k in os.environ:
            env[k] = os.environ[k]
    env.setdefault("PATH", "/usr/local/bin:/usr/bin:/bin")
    env.update({
        "HOME": tmp,
        "TMPDIR": tmp,
        "PYTHONHASHSEED": "0",
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
    })
    return env


def _python():
    return sys.executable or shutil.which("python3") or "python3"


def _kill(proc):
    if proc is None:
        return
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


def _rmtree(path):
    def onerror(func, p, exc_info):
        try:
            os.chmod(os.path.dirname(p), stat.S_IRWXU)
            os.chmod(p, stat.S_IRWXU)
            func(p)
        except Exception:
            pass
    try:
        if sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=onerror)
        else:
            shutil.rmtree(path, onerror=onerror)
    except Exception:
        pass


def _run(task, code):
    tests_n = len(task["inputs"])
    expected = task["expected"]
    mode = task["cmp"]
    tmp = tempfile.mkdtemp(prefix="verifier_")
    proc = None
    rfd = wfd = None
    sel = None
    try:
        os.chmod(tmp, stat.S_IRWXU)
        job_path = os.path.join(tmp, "job.json")
        harness_path = os.path.join(tmp, "harness.py")
        with open(job_path, "w", encoding="utf-8", errors="surrogatepass") as f:
            json.dump({"src": code, "entry": task["entry"], "inputs": task["inputs"],
                       "limits": _LIMITS}, f)
        with open(harness_path, "w", encoding="utf-8") as f:
            f.write(_HARNESS)
        rfd, wfd = os.pipe()
        start = time.monotonic()
        proc = subprocess.Popen(
            [_python(), "-B", harness_path, str(wfd), job_path],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            cwd=tmp, env=_child_env(tmp), pass_fds=(wfd,), close_fds=True,
            start_new_session=True)
        os.close(wfd)
        wfd = None

        sel = selectors.DefaultSelector()
        sel.register(rfd, selectors.EVENT_READ)
        hard_deadline = start + TOTAL_LIMIT
        deadline = start + STARTUP_LIMIT
        ready = False
        done = 0
        buf = b""
        while True:
            now = time.monotonic()
            limit = min(deadline, hard_deadline)
            if now >= limit:
                if now >= hard_deadline:
                    return FAIL, "overall time limit (%.0f s) exceeded after %d/%d tests" % (
                        TOTAL_LIMIT, done, tests_n)
                if not ready:
                    return FAIL, "program did not load within %.0f s" % STARTUP_LIMIT
                return FAIL, "time limit (%.0f s) exceeded on test %d: args=%s" % (
                    PER_TEST_LIMIT, done, _short(task["inputs"][done]))
            if not sel.select(limit - now):
                continue
            chunk = os.read(rfd, 1 << 16)
            if not chunk:
                return FAIL, "process ended unexpectedly after %d/%d tests (crash, exit or killed)" % (
                    done, tests_n)
            buf += chunk
            if len(buf) > MAX_MESSAGE_BYTES:
                return FAIL, "returned value too large"
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                arrival = time.monotonic()
                try:
                    msg = json.loads(line.decode("ascii"))
                    kind = msg[0]
                except Exception:
                    return FAIL, "corrupted result stream"
                if kind == "ready" and not ready:
                    ready = True
                    deadline = arrival + PER_TEST_LIMIT
                elif kind == "load_error":
                    return FAIL, "could not load program: %s" % _short(msg[1:], 600)
                elif kind in ("exc", "enc_error") and ready:
                    return FAIL, "test %s raised %s; args=%s" % (
                        msg[1], _short(msg[2], 400), _short(task["inputs"][done]))
                elif kind == "res" and ready and msg[1] == done:
                    try:
                        got = _decode(msg[2])
                    except Exception:
                        return FAIL, "undecodable result on test %d" % done
                    if not _matches(mode, got, expected[done]):
                        return FAIL, "wrong answer on test %d: args=%s expected=%s got=%s" % (
                            done, _short(task["inputs"][done]), _short(expected[done]),
                            _short(got))
                    done += 1
                    if done == tests_n:
                        return PASS, "all %d tests passed" % tests_n
                    deadline = arrival + PER_TEST_LIMIT
                else:
                    return FAIL, "unexpected message in result stream"
    finally:
        _kill(proc)
        if sel is not None:
            try:
                sel.close()
            except Exception:
                pass
        for fd in (rfd, wfd):
            if fd is not None:
                try:
                    os.close(fd)
                except Exception:
                    pass
        _rmtree(tmp)


def verify_detailed(task_id, code):
    """Like verify(), but returns (verdict, human-readable reason)."""
    try:
        if not isinstance(task_id, str):
            return FAIL, "task id must be a string"
        task = _get_task(task_id.strip())
        if task is None:
            return FAIL, "unknown task id %r" % (task_id,)
        if isinstance(code, (bytes, bytearray)):
            code = bytes(code).decode("utf-8")
        if not isinstance(code, str):
            return FAIL, "code must be a string"
        if code.startswith("\ufeff"):
            code = code[1:]          # a UTF-8 BOM is accepted by CPython for source files
        return _run(task, code)
    except Exception as e:  # the grader itself must never raise
        return FAIL, "grader error: %s: %s" % (type(e).__name__, e)


def verify(task_id: str, code: str) -> str:
    """Return "PASS" if `code` correctly implements task `task_id`, else "FAIL"."""
    try:
        verdict, _ = verify_detailed(task_id, code)
        return PASS if verdict == PASS else FAIL
    except Exception:
        return FAIL


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: python3 verifier.py TASK_ID SOLUTION_FILE")
        sys.exit(2)
    with open(sys.argv[2], encoding="utf-8") as fh:
        print(*verify_detailed(sys.argv[1], fh.read()), sep="\n")
