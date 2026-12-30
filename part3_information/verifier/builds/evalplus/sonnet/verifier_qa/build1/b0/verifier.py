"""Hidden grader:  verify(task_id, code) -> "PASS" | "FAIL".

Design (details and per-task decisions are in DECISIONS.md):

* The fixed test set lives in tests.json (built by build_tests.py).  Inputs and
  expected outputs are the same for every call.
* The submission is written verbatim to a temp file and imported as module
  "submission" inside a *separate Python process* (sys.executable).  The grader
  process never executes submitted code.
* The child only ever receives inputs (one JSON line per call) and sends back a
  tagged encoding of the returned value; it never sees the expected outputs.
  Comparison happens in the parent with Python ``==`` (or a 1e-6 absolute
  tolerance for P021/P045).
* All calls of one verification run in the same child process (state leaking
  between calls is therefore visible), each with its own wall-clock limit.
* verify() never raises.
"""
import json
import os
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_TESTS_PATH = os.path.join(_HERE, "tests.json")
_PYTHON = os.path.abspath(sys.executable) if sys.executable else "python3"

PASS = "PASS"
FAIL = "FAIL"

LOAD_LIMIT = 10.0        # seconds for interpreter start + import of the submission
CASE_MIN_LIMIT = 4.0     # per input: max(4 s, 4 x reference time)
CASE_REF_FACTOR = 4.0
TOTAL_BUDGET = 25.0      # hard cap for one verify() call (README: "at most about 30 s")
MAX_CODE_BYTES = 2 * 1024 * 1024
MAX_MSG_BYTES = 6 * 1024 * 1024
TOL = 1e-6

# ----------------------------------------------------------------------------
# child-side program (written to a temp file and started with sys.executable)
# ----------------------------------------------------------------------------
_HARNESS_SRC = r'''
import os
import sys
import json


def enc(v, depth=0):
    if depth > 40:
        raise ValueError("too deep")
    if v is None:
        return ["n"]
    if isinstance(v, bool):
        return ["b", bool(v)]
    if isinstance(v, int):
        return ["i", int(v)]
    if isinstance(v, float):
        return ["f", float(v)]
    if isinstance(v, str):
        return ["s", str.__str__(v)]
    if isinstance(v, list):
        return ["l", [enc(x, depth + 1) for x in v]]
    if isinstance(v, tuple):
        return ["t", [enc(x, depth + 1) for x in v]]
    t = type(v)
    if getattr(t, "__module__", "") == "numpy" and t.__name__ != "ndarray" and hasattr(v, "item"):
        # numpy scalars behave like the python scalar they wrap under ==
        return enc(v.item(), depth + 1)
    return ["o", t.__name__]


def main():
    sub_path = sys.argv[1]
    func_name = sys.argv[2]
    cmd = os.fdopen(int(sys.argv[3]), "rb")
    res = os.fdopen(int(sys.argv[4]), "wb")
    dumps = json.dumps
    loads = json.loads

    def send_text(txt):
        res.write(txt.encode("ascii") + b"\n")
        res.flush()

    # best-effort resource limits (the wall clock is enforced by the parent)
    try:
        import resource
        mb = 1024 * 1024
        for name, val in (("RLIMIT_DATA", 2048 * mb), ("RLIMIT_FSIZE", 16 * mb),
                          ("RLIMIT_CORE", 0), ("RLIMIT_CPU", 90)):
            try:
                resource.setrlimit(getattr(resource, name), (val, val))
            except Exception:
                pass
    except Exception:
        pass
    try:  # die together with the grader
        import ctypes
        import signal
        ctypes.CDLL(None).prctl(1, signal.SIGKILL)
    except Exception:
        pass

    sys.dont_write_bytecode = True
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("submission", sub_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["submission"] = mod
        spec.loader.exec_module(mod)
        fn = getattr(mod, func_name, None)
        if not callable(fn):
            send_text(dumps(["loadfail", "function missing"]))
            return
    except BaseException as e:
        try:
            send_text(dumps(["loadfail", type(e).__name__]))
        except BaseException:
            pass
        return
    send_text(dumps(["ready"]))

    while True:
        line = cmd.readline()
        if not line:
            break
        try:
            args = loads(line)
            r = fn(*args)
            payload = dumps(["ok", enc(r)])
            if len(payload) > 4000000:
                payload = dumps(["err", "result too large"])
        except BaseException as e:
            try:
                payload = dumps(["err", type(e).__name__])
            except BaseException:
                payload = '["err","?"]'
        send_text(payload)


main()
'''


# ----------------------------------------------------------------------------
# parent side
# ----------------------------------------------------------------------------
class _Bad(object):
    """Stands for a returned value that can never equal an expected output."""
    __hash__ = None

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True


_BAD = _Bad()
_TIMEOUT = object()
_EOF = object()

_TESTS = None


def _load_tests():
    global _TESTS
    if _TESTS is None:
        with open(_TESTS_PATH, "r") as f:
            _TESTS = json.load(f)["tasks"]
    return _TESTS


def _dec(e):
    t = e[0]
    if t == "n":
        return None
    if t in ("b", "i", "f", "s"):
        return e[1]
    if t == "l":
        return [_dec(x) for x in e[1]]
    if t == "t":
        return tuple(_dec(x) for x in e[1])
    return _BAD


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, _Bad)


def _close_enough(g, e):
    if not _is_num(g):
        return False
    try:
        return bool(abs(g - e) <= TOL)
    except Exception:  # e.g. int too large for float
        return False


def _compare(mode, got, exp):
    try:
        if mode == "eq":
            return bool(got == exp)
        if mode == "tol_scalar":
            return _close_enough(got, exp)
        if mode == "tol_list":
            if not isinstance(got, list) or len(got) != len(exp):
                return False
            for g, e in zip(got, exp):
                if not _close_enough(g, e):
                    return False
            return True
    except Exception:
        return False
    return False


class _Chan(object):
    def __init__(self, fd):
        self.fd = fd
        self.buf = b""

    def readline(self, timeout):
        end = time.monotonic() + timeout
        while True:
            i = self.buf.find(b"\n")
            if i >= 0:
                line = self.buf[:i]
                self.buf = self.buf[i + 1:]
                return line
            if len(self.buf) > MAX_MSG_BYTES:
                return _EOF
            rem = end - time.monotonic()
            if rem <= 0:
                return _TIMEOUT
            r, _, _ = select.select([self.fd], [], [], rem)
            if not r:
                return _TIMEOUT
            chunk = os.read(self.fd, 1 << 16)
            if not chunk:
                return _EOF
            self.buf += chunk


def _child_env(tmp):
    env = dict(os.environ)
    for k in ("PYTHONINSPECT", "PYTHONSTARTUP", "PYTHONBREAKPOINT", "PYTHONFAULTHANDLER", "PYTHONDEVMODE"):
        env.pop(k, None)
    env["PYTHONHASHSEED"] = "0"          # reproducible set/dict ordering of strings
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        env[k] = "1"
    env["HOME"] = tmp
    env["TMPDIR"] = tmp
    return env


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


def _run(code, spec):
    start = time.monotonic()
    deadline = start + TOTAL_BUDGET
    tmp = tempfile.mkdtemp(prefix="hg_verify_")
    proc = None
    fds = []
    try:
        hdir = os.path.join(tmp, "h")
        sdir = os.path.join(tmp, "s")
        os.mkdir(hdir)
        os.mkdir(sdir)
        sub_path = os.path.join(sdir, "submission.py")
        with open(sub_path, "wb") as f:
            f.write(code.encode("utf-8"))
        h_path = os.path.join(hdir, "harness.py")
        with open(h_path, "w") as f:
            f.write(_HARNESS_SRC)

        cmd_r, cmd_w = os.pipe()
        res_r, res_w = os.pipe()
        fds = [cmd_r, cmd_w, res_r, res_w]
        proc = subprocess.Popen(
            [_PYTHON, "-B", h_path, sub_path, spec["func"], str(cmd_r), str(res_w)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            cwd=sdir, env=_child_env(tmp), close_fds=True, pass_fds=(cmd_r, res_w),
            start_new_session=True,
        )
        os.close(cmd_r)
        os.close(res_w)
        fds = [cmd_w, res_r]
        chan = _Chan(res_r)

        # 1. import the submission (all top-level code runs here)
        line = chan.readline(min(LOAD_LIMIT, max(0.1, deadline - time.monotonic())))
        if line is _TIMEOUT or line is _EOF:
            return False
        msg = json.loads(line.decode("ascii"))
        if msg != ["ready"]:
            return False

        # 2. the fixed calls, in order, one process
        mode = spec["mode"]
        for case in spec["cases"]:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False
            limit = min(max(CASE_MIN_LIMIT, CASE_REF_FACTOR * case["t"]), remaining)
            req = (json.dumps(case["args"]) + "\n").encode("ascii")
            try:
                _write_all(cmd_w, req)
            except OSError:
                return False
            line = chan.readline(limit)
            if line is _TIMEOUT or line is _EOF:
                return False
            msg = json.loads(line.decode("ascii"))
            if not isinstance(msg, list) or len(msg) != 2 or msg[0] != "ok":
                return False
            got = _dec(msg[1])
            exp = _dec(case["expected"])
            if not _compare(mode, got, exp):
                return False
        return True
    finally:
        for fd in fds:
            try:
                os.close(fd)
            except OSError:
                pass
        _kill(proc)
        shutil.rmtree(tmp, ignore_errors=True)


def _write_all(fd, data):
    view = memoryview(data)
    while len(view):
        n = os.write(fd, view)
        view = view[n:]


def verify(task_id, code):
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return FAIL
        spec = _load_tests().get(task_id)
        if spec is None:
            return FAIL
        if len(code) > MAX_CODE_BYTES:
            return FAIL
        return PASS if _run(code, spec) else FAIL
    except Exception:
        return FAIL
