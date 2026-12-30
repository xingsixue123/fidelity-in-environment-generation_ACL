"""Hidden grader for the function-level tasks P001 ... P150.

    verify(task_id, code) -> "PASS" | "FAIL"

The submission runs in a separate ``sys.executable`` subprocess (fresh temporary
working directory, resource limits, own process group).  The child process only
*reports* return values; all comparisons against the expected outputs happen in
this (parent) process, and the parent also enforces every time limit.  Test
inputs and expected outputs live in ``tests.json`` next to this file (generated
by ``build_tests.py``).  See DECISIONS.md for the per-task decisions.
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
from decimal import Decimal
from fractions import Fraction

_HERE = os.path.dirname(os.path.abspath(__file__))
_TESTS_FILE = os.path.join(_HERE, "tests.json")

# ---------------------------------------------------------------- limits ----
PER_TEST_LIMIT = 4.0       # seconds per input: max(4 s, 4 x reference time) = 4 s
LOAD_LIMIT = 10.0          # interpreter start-up + running the submitted program text
TOTAL_LIMIT = 28.0         # hard cap for one verify() call (README: at most about 30 s)
MAX_LINE_BYTES = 1 << 20   # one reported return value may not exceed 1 MiB of JSON
MAX_TOTAL_BYTES = 16 << 20
MEM_LIMIT_BYTES = 4 << 30  # RLIMIT_AS of the child
FILE_LIMIT_BYTES = 16 << 20
CPU_LIMIT_SECONDS = 60
FLOAT_ABS_TOL = 1e-6

_TESTS = None


def _load_tests():
    global _TESTS
    if _TESTS is None:
        with open(_TESTS_FILE, "r", encoding="utf-8") as f:
            _TESTS = json.load(f)
    return _TESTS


# ------------------------------------------------------- child harness ------
# Runs inside the subprocess.  Protocol on the private result fd (one line each):
#   L            program text executed, function found
#   S <i>        about to call test i
#   R <i> <json> encoded return value of test i
#   E <info>     error (load error, missing function, exception in a call, ...)
#   D            all tests done
_HARNESS = r'''
import sys, os, json, types

def _main():
    payload_path = sys.argv[1]
    with open(payload_path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    try:
        os.remove(payload_path)
    except OSError:
        pass

    try:
        import resource
        def _lim(which, value):
            try:
                soft, hard = resource.getrlimit(which)
                if hard != resource.RLIM_INFINITY and hard < value:
                    value = hard
                resource.setrlimit(which, (value, value))
            except Exception:
                pass
        _lim(resource.RLIMIT_AS, payload["mem"])
        _lim(resource.RLIMIT_FSIZE, payload["fsize"])
        _lim(resource.RLIMIT_CPU, payload["cpu"])
        _lim(resource.RLIMIT_CORE, 0)
    except Exception:
        pass

    _write = os.write
    _exit = os._exit
    _dumps = json.dumps
    _loads = json.loads
    _isinstance = isinstance
    _type = type
    _modules = sys.modules

    res_fd = os.dup(1)                      # private result channel (non-inheritable)
    devnull = os.open(os.devnull, os.O_RDWR)
    os.dup2(devnull, 1)                     # the program's own prints go nowhere
    os.dup2(devnull, 0)

    def emit(text):
        data = (text + "\n").encode("utf-8", "backslashreplace")
        while data:
            n = _write(res_fd, data)
            data = data[n:]

    def enc(v, depth=0):
        if depth > 60:
            raise ValueError("nesting too deep")
        t = _type(v)
        if v is None or t is bool or t is int or t is float or t is str:
            return v
        if t is list:
            return [enc(x, depth + 1) for x in v]
        if t is tuple:
            return {"T": [enc(x, depth + 1) for x in v]}
        np = _modules.get("numpy")
        if np is not None and _isinstance(v, np.generic):
            if _isinstance(v, (np.bool_, np.integer, np.floating)):
                return enc(v.item(), depth + 1)
            if _isinstance(v, np.str_):
                return str.__str__(v)
            return {"X": t.__name__}
        if _isinstance(v, bool):
            return bool(v)
        if _isinstance(v, int):
            return int.__int__(v)
        if _isinstance(v, float):
            return float.__float__(v)
        if _isinstance(v, str):
            return str.__str__(v)
        if _isinstance(v, list):
            return [enc(x, depth + 1) for x in list.__iter__(v)]
        if _isinstance(v, tuple):
            return {"T": [enc(x, depth + 1) for x in tuple.__iter__(v)]}
        fr = _modules.get("fractions")
        if fr is not None and _isinstance(v, fr.Fraction):
            return {"Q": [int.__int__(v.numerator), int.__int__(v.denominator)]}
        dm = _modules.get("decimal")
        if dm is not None and _isinstance(v, dm.Decimal):
            return {"Dec": str(dm.Decimal.__str__(v))}
        return {"X": getattr(t, "__name__", "?")}

    sol_path = os.path.join(os.getcwd(), "solution.py")
    src = payload["code"]
    if src.startswith("\ufeff"):
        src = src[1:]
    mod = types.ModuleType("solution")
    mod.__file__ = sol_path
    sys.modules["solution"] = mod
    try:
        code_obj = compile(src, sol_path, "exec")
        exec(code_obj, mod.__dict__)
    except BaseException as e:
        try:
            emit("E load %s: %s" % (_type(e).__name__, str(e)[:200].replace("\n", " ")))
        finally:
            _exit(0)
    func = mod.__dict__.get(payload["func"])
    if func is None or not callable(func):
        emit("E missing function %s" % payload["func"])
        _exit(0)
    emit("L")
    for i, arg_json in enumerate(payload["tests"]):
        args = _loads(arg_json)
        emit("S %d" % i)
        try:
            r = func(*args)
            line = _dumps(enc(r), allow_nan=True)
        except BaseException as e:
            try:
                emit("E test %d %s: %s" % (i, _type(e).__name__, str(e)[:200].replace("\n", " ")))
            finally:
                _exit(0)
        emit("R %d %s" % (i, line))
    emit("D")
    _exit(0)

try:
    _main()
except BaseException:
    os._exit(3)
'''


# ------------------------------------------------------ decode / compare ----
class _Unsupported:
    """Stands for a returned object of a type that can never be a valid answer."""

    def __init__(self, name):
        self.name = name

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True

    __hash__ = None

    def __repr__(self):
        return "<unsupported %s>" % self.name


def _decode(j):
    if isinstance(j, list):
        return [_decode(x) for x in j]
    if isinstance(j, dict):
        if "T" in j and isinstance(j["T"], list):
            return tuple(_decode(x) for x in j["T"])
        if "Q" in j:
            return Fraction(int(j["Q"][0]), int(j["Q"][1]))
        if "Dec" in j:
            return Decimal(str(j["Dec"]))
        return _Unsupported(str(j.get("X", "?")))
    return j


def _is_number(v):
    return type(v) in (int, float, bool, Fraction, Decimal)


def _close(got, exp):
    if not _is_number(got):
        return False
    try:
        if got == exp:
            return True
        g = float(got)
    except Exception:
        return False
    if math.isnan(g) or math.isinf(g):
        return False
    return abs(g - exp) <= FLOAT_ABS_TOL


def _matches(mode, got, exp):
    try:
        if mode == "exact":
            return bool(exp == got)
        if mode == "float":
            return _close(got, exp)
        if mode == "float_list":
            if type(got) is not list or len(got) != len(exp):
                return False
            return all(_close(g, e) for g, e in zip(got, exp))
    except Exception:
        return False
    return False


# ------------------------------------------------------------ the runner ----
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


def _child_env():
    env = dict(os.environ)
    for k in ("PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONBREAKPOINT", "PYTHONWARNINGS"):
        env.pop(k, None)
    env.update({
        "PYTHONHASHSEED": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONUTF8": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
    })
    return env


def _run(task, code):
    """Return (verdict, reason)."""
    tests = task["tests"]
    expected = [_decode(t["expected"]) for t in tests]
    mode = task["cmp"]
    tmpdir = tempfile.mkdtemp(prefix="verify_")
    proc = None
    try:
        harness_path = os.path.join(tmpdir, "harness.py")
        with open(harness_path, "w", encoding="utf-8") as f:
            f.write(_HARNESS)
        payload_path = os.path.join(tmpdir, "payload.json")
        payload = {
            "code": code,
            "func": task["func"],
            "tests": [json.dumps(t["args"]) for t in tests],
            "mem": MEM_LIMIT_BYTES,
            "fsize": FILE_LIMIT_BYTES,
            "cpu": CPU_LIMIT_SECONDS,
        }
        with open(payload_path, "w", encoding="utf-8") as f:
            json.dump(payload, f)

        start = time.monotonic()
        proc = subprocess.Popen(
            [sys.executable, harness_path, payload_path],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            cwd=tmpdir, env=_child_env(), close_fds=True, start_new_session=True,
        )
        fd = proc.stdout.fileno()
        total_deadline = start + TOTAL_LIMIT
        step_deadline = start + LOAD_LIMIT
        buf = b""
        nbytes = 0
        loaded = False
        current = None          # index of the test currently running
        next_index = 0          # index of the next result we expect
        while True:
            # handle complete lines first
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                text = line.decode("utf-8", "replace")
                now = time.monotonic()
                if text == "L" and not loaded:
                    loaded = True
                    step_deadline = now + PER_TEST_LIMIT
                elif text.startswith("S ") and loaded and current is None:
                    if text[2:] != str(next_index):
                        return "FAIL", "protocol error: " + text[:80]
                    current = next_index
                    step_deadline = now + PER_TEST_LIMIT
                elif text.startswith("R ") and current is not None:
                    parts = text.split(" ", 2)
                    if len(parts) != 3 or parts[1] != str(current):
                        return "FAIL", "protocol error: " + text[:80]
                    try:
                        got = _decode(json.loads(parts[2]))
                    except Exception as e:
                        return "FAIL", "test %d: undecodable result (%s)" % (current, type(e).__name__)
                    if not _matches(mode, got, expected[current]):
                        return "FAIL", "test %d: args=%s expected=%r got=%r" % (
                            current, json.dumps(tests[current]["args"])[:300],
                            expected[current], got if len(repr(got)) < 300 else repr(got)[:300])
                    current = None
                    next_index += 1
                    step_deadline = now + PER_TEST_LIMIT
                elif text == "D" and loaded and current is None:
                    if next_index == len(tests):
                        return "PASS", "all %d tests passed" % len(tests)
                    return "FAIL", "protocol error: early D"
                elif text.startswith("E "):
                    return "FAIL", text[2:400]
                else:
                    return "FAIL", "protocol error: " + text[:80]
            if len(buf) > MAX_LINE_BYTES:
                return "FAIL", "result too large"
            now = time.monotonic()
            remaining = min(step_deadline, total_deadline) - now
            if remaining <= 0:
                if now >= total_deadline:
                    return "FAIL", "total time limit exceeded"
                if not loaded:
                    return "FAIL", "time limit exceeded while loading the program"
                return "FAIL", "time limit exceeded on test %s" % (current if current is not None else next_index)
            ready, _, _ = select.select([fd], [], [], remaining)
            if not ready:
                continue
            chunk = os.read(fd, 1 << 16)
            if not chunk:
                return "FAIL", "process exited before finishing (exit code %r)" % proc.poll()
            nbytes += len(chunk)
            if nbytes > MAX_TOTAL_BYTES:
                return "FAIL", "too much output on the result channel"
            buf += chunk
    finally:
        if proc is not None:
            _kill(proc)
            try:
                proc.stdout.close()
            except Exception:
                pass
        shutil.rmtree(tmpdir, ignore_errors=True)


def verify_detail(task_id, code):
    """Like verify() but returns (verdict, human-readable reason)."""
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL", "bad arguments"
        tests = _load_tests()
        task = tests.get(task_id.strip())
        if task is None:
            return "FAIL", "unknown task id %r" % (task_id,)
        return _run(task, code)
    except BaseException as e:  # the grader itself must never raise
        if isinstance(e, KeyboardInterrupt):
            raise
        return "FAIL", "grader error: %s: %s" % (type(e).__name__, e)


def verify(task_id: str, code: str) -> str:
    try:
        verdict, _ = verify_detail(task_id, code)
        return "PASS" if verdict == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"


if __name__ == "__main__":
    # usage: python verifier.py TASK_ID solution.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], "r", encoding="utf-8") as fh:
            print(*verify_detail(sys.argv[1], fh.read()))
    else:
        print("usage: python verifier.py TASK_ID solution.py")
