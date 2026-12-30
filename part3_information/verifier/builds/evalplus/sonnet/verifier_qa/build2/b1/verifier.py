"""Hidden grader.  verify(task_id, code) -> "PASS" | "FAIL".

Design (see DECISIONS.md):
  * the submission is executed, unmodified, in a separate Python process
    (sys.executable) by _harness.py; it never receives the expected outputs;
  * the harness calls the task's function on every test input and streams one
    canonical (JSON-only) result per input back over a private pipe;
  * this process compares the results against precomputed expectations
    (tests_data.json) and enforces a hard wall-clock limit per input;
  * everything is deterministic: fixed test data, fixed hash seed, fixed
    random seeds inside the child.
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

_HERE = os.path.dirname(os.path.abspath(__file__))
_DATA_PATH = os.path.join(_HERE, "tests_data.json")
_HARNESS_PATH = os.path.join(_HERE, "_harness.py")

PER_INPUT_TIMEOUT = 4.0      # seconds per test input (max(4 s, 4 x reference time))
LOAD_TIMEOUT = 8.0           # interpreter start + executing the submission's module code
TOTAL_TIMEOUT = 27.0         # absolute cap for one verify() call

_DATA = None
LAST_REASON = ""             # diagnostics only (why the last call returned FAIL)

if hasattr(sys, "set_int_max_str_digits"):
    try:
        sys.set_int_max_str_digits(0)
    except Exception:
        pass


# ----------------------------------------------------------------------------
# comparison of canonical trees
# ----------------------------------------------------------------------------
def _num(node):
    """Python number of a canonical scalar node, or None if it is not numeric."""
    if isinstance(node, dict) and len(node) == 1:
        if "i" in node:
            return int(node["i"])
        if "f" in node:
            return float(node["f"])
    return None


def canon_eq(a, e):
    """Scalars: plain ==, so 15.0 == 15 and 1 == True are accepted.
    Containers: exact type (list vs tuple), same length, element-wise."""
    if e is None:
        return a is None
    if not isinstance(a, dict) or not isinstance(e, dict) or len(a) != 1 or len(e) != 1:
        return False
    (ke, ve), = e.items()
    (ka, va), = a.items()
    if ke in ("L", "T"):
        if ka != ke or not isinstance(va, list) or len(va) != len(ve):
            return False
        for x, y in zip(va, ve):
            if not canon_eq(x, y):
                return False
        return True
    if ke == "s":
        return ka == "s" and va == ve
    if ke in ("i", "f"):
        x, y = _num(a), _num(e)
        if x is None or y is None:
            return False
        return x == y
    return False


def _poly(xs, x):
    """poly() exactly as given in the stub of task P032."""
    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])


def _check(mode, args, expected, actual):
    if mode == "eq":
        return canon_eq(actual, expected)
    if mode == "approx":             # P002: absolute tolerance 1e-6
        x = _num(actual)
        if x is None or not isinstance(x, (int, float)):
            return False
        x = float(x)
        return math.isfinite(x) and abs(x - float(expected)) <= 1e-6
    if mode == "root":               # P032: residual |poly(xs, x)| <= 1e-4
        x = _num(actual)
        if x is None:
            return False
        try:
            x = float(x)
        except OverflowError:
            return False
        if not math.isfinite(x):
            return False
        xs = args[0]
        if all(c == 0 for c in xs):
            return True              # any finite number is a zero of the zero polynomial
        try:
            r = _poly(xs, x)
        except (OverflowError, ValueError, ZeroDivisionError):
            return False
        return abs(r) <= 1e-4
    return False


# ----------------------------------------------------------------------------
# process handling
# ----------------------------------------------------------------------------
def _load_data():
    global _DATA
    if _DATA is None:
        with open(_DATA_PATH, "r", encoding="utf-8") as f:
            _DATA = json.load(f)
    return _DATA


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
    for k in ("PYTHONINSPECT", "PYTHONSTARTUP", "PYTHONBREAKPOINT", "PYTHONSAFEPATH"):
        env.pop(k, None)
    env.update({
        "PYTHONHASHSEED": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUTF8": "1",
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
    })
    return env


def _run(task, code):
    """Returns (verdict, reason)."""
    tests = task["tests"]
    mode = task["check"]
    workdir = tempfile.mkdtemp(prefix="verify_")
    proc = None
    rfd = None
    try:
        try:
            src_bytes = code.encode("utf-8")
        except UnicodeEncodeError:
            return False, "source not encodable"
        if "\x00" in code:
            return False, "null byte in source"
        with open(os.path.join(workdir, "solution_src.txt"), "wb") as f:
            f.write(src_bytes)
        with open(os.path.join(workdir, "job.json"), "w", encoding="utf-8") as f:
            json.dump({"func": task["func"], "inputs": [t["args"] for t in tests]}, f)
        shutil.copyfile(_HARNESS_PATH, os.path.join(workdir, "_harness.py"))

        rfd, wfd = os.pipe()
        try:
            proc = subprocess.Popen(
                [sys.executable or "python3", os.path.join(workdir, "_harness.py"),
                 workdir, str(wfd)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, cwd=workdir, env=_child_env(),
                pass_fds=(wfd,), close_fds=True, start_new_session=True)
        finally:
            os.close(wfd)

        t0 = time.monotonic()
        deadline = t0 + LOAD_TIMEOUT
        hard = t0 + TOTAL_TIMEOUT
        buf = b""
        ready = False
        idx = 0                      # number of results already checked
        poller = select.poll()       # (poll, not select: no FD_SETSIZE limit)
        poller.register(rfd, select.POLLIN | select.POLLHUP | select.POLLERR)
        while True:
            now = time.monotonic()
            limit = min(deadline, hard)
            if now >= limit:
                return False, ("timeout on input %d" % idx) if ready else "load timeout"
            r = poller.poll(max(1, int(min(limit - now, 0.5) * 1000)))
            if r:
                chunk = os.read(rfd, 1 << 16)
                if not chunk:
                    return False, "child ended early (crash/exit) at input %d" % idx
                buf += chunk
                if len(buf) > 8_000_000 and b"\n" not in buf:
                    return False, "oversized output"
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                try:
                    msg = json.loads(line.decode("utf-8"))
                except Exception:
                    return False, "garbled output"
                if not isinstance(msg, dict):
                    return False, "garbled output"
                if "load_error" in msg:
                    return False, "load error: %s" % msg["load_error"]
                if "exc" in msg:
                    return False, "input %d raised: %s" % (idx, msg["exc"])
                if "ready" in msg:
                    ready = True
                    deadline = time.monotonic() + PER_INPUT_TIMEOUT
                    continue
                if "ok" in msg:
                    if not ready or idx >= len(tests):
                        return False, "protocol error"
                    t = tests[idx]
                    try:
                        good = _check(mode, t["args"], t.get("expected"), msg["ok"])
                    except Exception:
                        good = False
                    if not good:
                        return False, "wrong answer on input %d: %r" % (idx, str(t["args"])[:120])
                    idx += 1
                    deadline = time.monotonic() + PER_INPUT_TIMEOUT
                    continue
                if "done" in msg:
                    if idx == len(tests):
                        return True, "ok"
                    return False, "protocol error (done early)"
                return False, "protocol error"
    finally:
        if proc is not None:
            _kill(proc)
        if rfd is not None:
            try:
                os.close(rfd)
            except Exception:
                pass
        shutil.rmtree(workdir, ignore_errors=True)


def verify(task_id: str, code: str) -> str:
    global LAST_REASON
    try:
        if not isinstance(code, str) or not isinstance(task_id, str):
            LAST_REASON = "bad argument types"
            return "FAIL"
        data = _load_data()
        task = data.get(task_id.strip().upper())
        if task is None:
            LAST_REASON = "unknown task id"
            return "FAIL"
        ok, reason = _run(task, code)
        LAST_REASON = reason
        return "PASS" if ok else "FAIL"
    except Exception as e:  # the grader must never raise
        LAST_REASON = "grader exception: %s: %s" % (type(e).__name__, e)
        return "FAIL"


if __name__ == "__main__":
    # usage: python verifier.py TASK_ID submission.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], "r", encoding="utf-8") as fh:
            print(verify(sys.argv[1], fh.read()), LAST_REASON)
