"""Hidden grader for the function-level coding tasks P001 ... P150.

Public API
----------
    verify(task_id: str, code: str) -> "PASS" | "FAIL"

How a submission is judged (details per task in DECISIONS.md):

* The fixed test set lives in ``tests_data.json`` next to this file (generated
  by ``dev/gen_tests.py`` from a fixed seed).  Every call uses exactly that set.
* The submission runs in a fresh ``sys.executable`` subprocess (new session /
  process group, cwd = private temp dir, stdin/stdout/stderr = /dev/null,
  resource limits).  The source text is compiled and executed exactly as
  submitted as a module named ``solution`` (so top-level code runs, but an
  ``if __name__ == '__main__':`` block does not).  Nothing is prepended.
* The child calls the function on every test input in a fixed order (one
  process for all inputs), and streams back one canonical, type-tagged result
  per input over a private pipe.  Expected outputs never enter the child.
* The parent decodes each result into plain Python builtins and compares it
  with the expected value: Python ``==`` for most tasks, abs. tolerance 1e-6
  for the float tasks P021 / P045.  The first wrong answer, exception, crash or
  time-out makes the verdict FAIL.
* Limits: 4 s wall time per input (owner: max(4 s, 4 x reference) and the
  reference takes milliseconds), 10 s for interpreter start-up plus the
  submission's top-level code, 25 s hard cap for the whole call, 4 GiB address
  space, 60 s CPU, 64 MiB file size.
"""

import ast
import json
import os
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

__all__ = ["verify"]

_HERE = os.path.dirname(os.path.abspath(__file__))
_DATA_PATH = os.path.join(_HERE, "tests_data.json")

PER_TEST_LIMIT = 4.0          # seconds per input (measured in the child around the call)
PER_TEST_SLACK = 1.0          # extra parent-side wall slack for IPC / scheduling
LOAD_LIMIT = 10.0             # start-up + executing the submission's top-level code
TOTAL_LIMIT = 25.0            # hard cap for one verify() call
MEMORY_LIMIT = 4 * 1024 ** 3  # RLIMIT_AS of the child, bytes
CPU_LIMIT = 60                # RLIMIT_CPU of the child, seconds
FSIZE_LIMIT = 64 * 1024 ** 2  # RLIMIT_FSIZE of the child, bytes
FLOAT_TOL = 1e-6              # absolute tolerance for P021 / P045
MAX_LINE = 4 * 1024 ** 2      # max size of one serialized result
MAX_BUFFER = 64 * 1024 ** 2   # max bytes accepted from the child in total

# ---------------------------------------------------------------------------
# Code executed inside the child process (passed with ``python -c``).
# argv: payload_path result_fd memory_limit cpu_limit fsize_limit per_test_limit max_line
# ---------------------------------------------------------------------------
_HARNESS = r'''
import sys, os

def _harness_main():
    import json, time, types, ast
    _write = os.write
    _exit = os._exit
    _dumps = json.dumps
    _now = time.perf_counter
    _leval = ast.literal_eval
    _isinstance = isinstance
    _type = type
    _len = len

    payload_path = sys.argv[1]
    out_fd = int(sys.argv[2])
    mem_limit, cpu_limit, fsize_limit = int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
    per_test_limit = float(sys.argv[6])
    max_line = int(sys.argv[7])

    # never import from the working directory
    while '' in sys.path:
        sys.path.remove('')

    try:
        import resource
        def _lim(res, val):
            try:
                soft, hard = resource.getrlimit(res)
                if hard != resource.RLIM_INFINITY and hard < val:
                    val = hard
                resource.setrlimit(res, (val, val))
            except Exception:
                pass
        _lim(resource.RLIMIT_AS, mem_limit)
        _lim(resource.RLIMIT_CPU, cpu_limit)
        _lim(resource.RLIMIT_FSIZE, fsize_limit)
        _lim(resource.RLIMIT_CORE, 0)
    except Exception:
        pass

    def emit(obj):
        data = (_dumps(obj, ensure_ascii=True) + "\n").encode("ascii")
        view = memoryview(data)
        while _len(view):
            n = _write(out_fd, view)
            view = view[n:]

    def describe(e):
        try:
            name = _type(e).__name__
        except BaseException:
            name = "?"
        try:
            text = str(e)[:300]
        except BaseException:
            text = ""
        return name + ": " + text

    with open(payload_path, "r", encoding="utf-8") as f:
        payload = json.load(f)
    try:
        os.unlink(payload_path)
    except OSError:
        pass
    code = payload["code"]
    fname = payload["func"]
    arg_reprs = payload["args"]
    sol_path = payload["sol_path"]

    class _Bad(Exception):
        pass

    def canon(v, depth):
        # Canonical, type-tagged encoding using only builtin semantics.
        if depth > 64:
            raise _Bad("nesting too deep")
        if v is None:
            return ["n"]
        if v is True:
            return ["b", True]
        if v is False:
            return ["b", False]
        if _isinstance(v, int):
            return ["i", int.__int__(v)]
        if _isinstance(v, float):
            return ["f", float.__repr__(v)]
        if _isinstance(v, str):
            return ["s", str.__str__(v)]
        if _isinstance(v, list):
            return ["l", [canon(x, depth + 1) for x in list.__iter__(v)]]
        if _isinstance(v, tuple):
            return ["t", [canon(x, depth + 1) for x in tuple.__iter__(v)]]
        if _isinstance(v, dict):
            return ["d", [[canon(k, depth + 1), canon(x, depth + 1)] for k, x in dict.items(v)]]
        mod = getattr(_type(v), "__module__", "") or ""
        if mod == "numpy" or mod.startswith("numpy."):
            # numpy scalars / 0-d arrays behave like the corresponding Python scalar under ==
            if getattr(v, "shape", None) == () and hasattr(v, "item"):
                return canon(v.item(), depth + 1)
            return ["x", "numpy." + _type(v).__name__]
        import numbers, decimal
        if _isinstance(v, numbers.Integral):
            return ["i", int(v)]
        if _isinstance(v, decimal.Decimal):
            if v.is_finite() and v == v.to_integral_value():
                return ["i", int(v)]
            return ["f", repr(float(v))]
        if _isinstance(v, numbers.Real):
            return ["f", repr(float(v))]
        if _isinstance(v, complex) and v.imag == 0:
            return canon(v.real, depth + 1)
        return ["x", _type(v).__name__]

    # ---- load the submission -------------------------------------------------
    mod = types.ModuleType("solution")
    mod.__file__ = sol_path
    sys.modules["solution"] = mod
    sys.argv = [sol_path]
    if code[:1] == "\ufeff":
        code = code[1:]   # a UTF-8 BOM is accepted by the interpreter when running a file
    try:
        co = compile(code, sol_path, "exec", dont_inherit=True)
    except BaseException as e:
        emit({"ev": "load_error", "msg": "compile: " + describe(e)})
        _exit(0)
    try:
        exec(co, mod.__dict__)
    except SystemExit as e:
        if e.code not in (None, 0):
            emit({"ev": "load_error", "msg": "top-level SystemExit(%r)" % (e.code,)})
            _exit(0)
    except BaseException as e:
        emit({"ev": "load_error", "msg": "top-level: " + describe(e)})
        _exit(0)
    fn = mod.__dict__.get(fname)
    if fn is None or not callable(fn):
        emit({"ev": "load_error", "msg": "function %r not defined" % fname})
        _exit(0)
    emit({"ev": "ready"})

    # ---- run the tests --------------------------------------------------------
    for i in range(_len(arg_reprs)):
        args = _leval(arg_reprs[i])
        t0 = _now()
        try:
            r = fn(*args)
        except BaseException as e:
            dt = _now() - t0
            emit({"ev": "exc", "i": i, "t": dt, "msg": describe(e)})
            _exit(0)
        dt = _now() - t0
        try:
            line = _dumps({"ev": "res", "i": i, "t": dt, "val": canon(r, 0)}, ensure_ascii=True)
            if _len(line) > max_line:
                raise _Bad("result too large")
        except BaseException as e:
            line = _dumps({"ev": "res", "i": i, "t": dt, "val": ["x", "unserializable: " + describe(e)]})
        data = (line + "\n").encode("ascii")
        view = memoryview(data)
        while _len(view):
            n = _write(out_fd, view)
            view = view[n:]
        del r
    emit({"ev": "done"})
    _exit(0)

try:
    _harness_main()
except BaseException:
    pass
os._exit(0)
'''

# ---------------------------------------------------------------------------
# Test data
# ---------------------------------------------------------------------------
_DATA = None
_DATA_LOCK = threading.Lock()


def _load_data():
    global _DATA
    with _DATA_LOCK:
        if _DATA is None:
            with open(_DATA_PATH, "r", encoding="utf-8") as f:
                raw = json.load(f)
            data = {}
            for tid, entry in raw.items():
                tests = entry["tests"]
                data[tid] = {
                    "func": entry["func"],
                    "cmp": entry["cmp"],
                    "args": [t["args"] for t in tests],
                    "expected": [ast.literal_eval(t["expected"]) for t in tests],
                }
            _DATA = data
    return _DATA


# ---------------------------------------------------------------------------
# Decoding and comparison (parent side; only builtin types ever reach ==)
# ---------------------------------------------------------------------------
class _Unsupported(object):
    """Stands for a returned object of a type we do not compare (never equal)."""
    __slots__ = ("desc",)

    def __init__(self, desc):
        self.desc = desc

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True

    def __hash__(self):
        return id(self)

    def __repr__(self):
        return "<unsupported %s>" % self.desc


class _ProtocolError(Exception):
    pass


def _decode(v, depth=0):
    if depth > 80 or type(v) is not list or not v:
        raise _ProtocolError("bad value encoding")
    tag = v[0]
    if tag == "n" and len(v) == 1:
        return None
    if len(v) != 2:
        raise _ProtocolError("bad value encoding")
    x = v[1]
    if tag == "b" and type(x) is bool:
        return x
    if tag == "i" and type(x) is int:
        return x
    if tag == "f" and type(x) is str:
        return float(x)
    if tag == "s" and type(x) is str:
        return x
    if tag in ("l", "t") and type(x) is list:
        items = [_decode(y, depth + 1) for y in x]
        return items if tag == "l" else tuple(items)
    if tag == "d" and type(x) is list:
        out = {}
        for pair in x:
            if type(pair) is not list or len(pair) != 2:
                raise _ProtocolError("bad dict encoding")
            k = _decode(pair[0], depth + 1)
            try:
                out[k] = _decode(pair[1], depth + 1)
            except TypeError:
                return _Unsupported("dict with unhashable key")
        return out
    if tag == "x":
        return _Unsupported(str(x)[:200])
    raise _ProtocolError("bad value encoding")


def _num_close(a, e):
    if type(a) not in (int, float, bool):
        return False
    try:
        return abs(a - e) <= FLOAT_TOL
    except Exception:
        return False


def _compare(mode, actual, expected):
    try:
        if mode == "exact":
            return bool(actual == expected)
        if mode == "float":
            return _num_close(actual, expected)
        if mode == "float_list":
            return (type(actual) is list and len(actual) == len(expected)
                    and all(_num_close(a, e) for a, e in zip(actual, expected)))
    except Exception:
        return False
    return False


# ---------------------------------------------------------------------------
# Running a submission
# ---------------------------------------------------------------------------
def _child_env():
    env = {}
    for k, v in os.environ.items():
        if k.startswith("PYTHON") and k not in ("PYTHONHOME", "PYTHONPATH"):
            continue
        env[k] = v
    if env.get("PYTHONPATH"):
        # keep e.g. a numpy location, but never expose the grader's own directory
        here = os.path.realpath(_HERE)
        keep = [p for p in env["PYTHONPATH"].split(os.pathsep)
                if p and os.path.realpath(p) != here]
        if keep:
            env["PYTHONPATH"] = os.pathsep.join(keep)
        else:
            del env["PYTHONPATH"]
    env.update({
        "PYTHONHASHSEED": "0",            # reproducible str/bytes hashing (set iteration order)
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONBREAKPOINT": "0",          # breakpoint() is a no-op
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
        "VECLIB_MAXIMUM_THREADS": "1",
    })
    return env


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


def _drive(proc, rfd, entry):
    expected = entry["expected"]
    mode = entry["cmp"]
    n = len(expected)
    start = time.monotonic()
    total_deadline = start + TOTAL_LIMIT
    deadline = start + LOAD_LIMIT
    state = "load"
    nxt = 0
    buf = bytearray()
    received = 0
    poller = select.poll()   # poll(), unlike select(), works for any fd number
    poller.register(rfd, select.POLLIN | select.POLLHUP | select.POLLERR)
    while True:
        # handle all complete lines
        while True:
            nl = buf.find(b"\n")
            if nl < 0:
                if len(buf) > MAX_LINE + 4096:
                    return "FAIL", "oversized message from child"
                break
            line = bytes(buf[:nl])
            del buf[:nl + 1]
            try:
                msg = json.loads(line.decode("ascii"))
            except Exception:
                return "FAIL", "unparsable message from child"
            if type(msg) is not dict:
                return "FAIL", "bad message from child"
            ev = msg.get("ev")
            now = time.monotonic()
            if state == "load":
                if ev == "ready":
                    state = "run"
                    deadline = now + PER_TEST_LIMIT + PER_TEST_SLACK
                    if n == 0:
                        return "PASS", "no tests"
                    continue
                if ev == "load_error":
                    return "FAIL", "load error: %s" % str(msg.get("msg"))[:500]
                return "FAIL", "protocol error during load"
            # state == "run"
            if ev == "res" and msg.get("i") == nxt:
                t = msg.get("t")
                if type(t) not in (int, float) or not (0 <= t <= PER_TEST_LIMIT):
                    return "FAIL", "time limit exceeded on test %d (%.2fs)" % (nxt, t if type(t) in (int, float) else -1)
                try:
                    actual = _decode(msg.get("val"))
                except Exception:
                    return "FAIL", "bad result encoding on test %d" % nxt
                if not _compare(mode, actual, expected[nxt]):
                    return "FAIL", "wrong answer on test %d: args=%s expected=%r got=%r" % (
                        nxt, entry["args"][nxt][:300], expected[nxt], actual)
                nxt += 1
                deadline = now + PER_TEST_LIMIT + PER_TEST_SLACK
                continue
            if ev == "exc" and msg.get("i") == nxt:
                return "FAIL", "exception on test %d: args=%s: %s" % (
                    nxt, entry["args"][nxt][:300], str(msg.get("msg"))[:500])
            if ev == "done":
                if nxt == n:
                    return "PASS", "all %d tests passed" % n
                return "FAIL", "child finished early"
            return "FAIL", "protocol error during tests"
        now = time.monotonic()
        limit = min(deadline, total_deadline)
        if now >= limit:
            if now >= total_deadline:
                return "FAIL", "total time limit exceeded (%d/%d tests done)" % (nxt, n)
            if state == "load":
                return "FAIL", "time limit exceeded while loading the program"
            return "FAIL", "time limit exceeded on test %d: args=%s" % (nxt, entry["args"][nxt][:300])
        ready = poller.poll(max(1, int(min(limit - now, 0.25) * 1000)))
        if ready:
            chunk = os.read(rfd, 1 << 16)
            if not chunk:
                return "FAIL", "program terminated unexpectedly (state=%s, test %d)" % (state, nxt)
            received += len(chunk)
            if received > MAX_BUFFER:
                return "FAIL", "too much output from child"
            buf += chunk
        elif proc.poll() is not None:
            # the child is gone; pick up anything it wrote just before exiting
            if not poller.poll(0):
                return "FAIL", "program terminated unexpectedly (state=%s, test %d, rc=%s)" % (
                    state, nxt, proc.returncode)


def _verify_impl(task_id, code):
    try:
        data = _load_data()
    except Exception as e:
        return "FAIL", "grader could not load test data: %r" % (e,)
    if not isinstance(task_id, str) or task_id not in data:
        return "FAIL", "unknown task id %r" % (task_id,)
    if isinstance(code, (bytes, bytearray)):
        try:
            code = bytes(code).decode("utf-8")
        except Exception:
            return "FAIL", "submission is not valid UTF-8"
    if not isinstance(code, str):
        return "FAIL", "submission is not a string"
    entry = data[task_id]

    tmp = None
    proc = None
    rfd = wfd = None
    try:
        tmp = tempfile.mkdtemp(prefix="verifier_")
        sol_path = os.path.join(tmp, "solution.py")
        payload_path = os.path.join(tmp, "payload.json")
        try:
            with open(sol_path, "w", encoding="utf-8", errors="replace") as f:
                f.write(code)   # only used for tracebacks / inspect; the code itself travels in the payload
        except Exception:
            pass
        with open(payload_path, "w", encoding="utf-8") as f:
            json.dump({"code": code, "func": entry["func"], "args": entry["args"], "sol_path": sol_path},
                      f, ensure_ascii=True)
        rfd, wfd = os.pipe()
        exe = sys.executable or "python3"
        cmd = [exe, "-c", _HARNESS, payload_path, str(wfd), str(MEMORY_LIMIT), str(CPU_LIMIT),
               str(FSIZE_LIMIT), repr(PER_TEST_LIMIT), str(MAX_LINE)]
        proc = subprocess.Popen(cmd, cwd=tmp, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, pass_fds=(wfd,), env=_child_env(),
                                start_new_session=True, close_fds=True)
        os.close(wfd)
        wfd = None
        return _drive(proc, rfd, entry)
    except Exception as e:
        return "FAIL", "grader error: %r" % (e,)
    finally:
        if proc is not None:
            _kill(proc)
        for fd in (rfd, wfd):
            if fd is not None:
                try:
                    os.close(fd)
                except Exception:
                    pass
        if tmp is not None:
            shutil.rmtree(tmp, ignore_errors=True)


def verify_with_reason(task_id, code):
    """Like verify() but returns (verdict, human-readable reason); for debugging."""
    try:
        verdict, reason = _verify_impl(task_id, code)
    except Exception as e:  # never raise
        verdict, reason = "FAIL", "grader error: %r" % (e,)
    return ("PASS" if verdict == "PASS" else "FAIL"), reason


def verify(task_id: str, code: str) -> str:
    """Return "PASS" if ``code`` correctly implements task ``task_id``, else "FAIL"."""
    try:
        return verify_with_reason(task_id, code)[0]
    except Exception:
        return "FAIL"


if __name__ == "__main__":
    # usage: python verifier.py TASK_ID path/to/submission.py
    if len(sys.argv) != 3:
        print("usage: python verifier.py TASK_ID SUBMISSION.py", file=sys.stderr)
        sys.exit(2)
    with open(sys.argv[2], "r", encoding="utf-8") as fh:
        src = fh.read()
    v, why = verify_with_reason(sys.argv[1], src)
    print(v, "-", why)
