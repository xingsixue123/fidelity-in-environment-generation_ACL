"""Hidden grader for the function-level tasks P015 ... P160.

    verify(task_id, code) -> "PASS" | "FAIL"

The submitted program is run in a separate interpreter (sys.executable) by verifier_runner.py.  The
child executes the program exactly as submitted, calls the task's function on every hidden input
from tests.json (one fresh copy of the arguments per call) and reports each result, converted to
plain data, over a private pipe.  This process compares the reported results with the expected
outputs.  See DECISIONS.md for the per-task decisions (inputs, comparison, limits).
"""
import ast
import hashlib
import json
import math
import os
import select
import signal
import subprocess
import sys
import tempfile
import threading
import time
from fractions import Fraction

_HERE = os.path.dirname(os.path.abspath(__file__))
_TESTS_PATH = os.path.join(_HERE, "tests.json")
_RUNNER_PATH = os.path.join(_HERE, "verifier_runner.py")

PER_INPUT_LIMIT = 4.0      # seconds per function call: max(4 s, 4 x reference time) == 4 s for every task
WATCHDOG_GRACE = 2.0       # extra wall time the parent allows per input before killing the child
LOAD_LIMIT = 10.0          # interpreter start-up + executing the submitted module's top-level code
TOTAL_LIMIT = 26.0         # hard cap on the whole child run (one verify call stays under ~30 s)
FLOAT_ABS_TOL = 1e-6       # accepted absolute difference when the expected value is a float
STR_HASH_THRESHOLD = 10000  # must match verifier_runner.py
MAX_LINE_BYTES = 64 << 20
MAX_TOTAL_BYTES = 256 << 20

_lock = threading.Lock()
_cache = {}


# --------------------------------------------------------------------------- comparison values
class _StrHash(object):
    """A long string represented by (length, sha256 of its UTF-8 encoding)."""
    __slots__ = ("n", "h")

    def __init__(self, n, h):
        self.n = n
        self.h = h

    @classmethod
    def of(cls, s):
        return cls(len(s), hashlib.sha256(s.encode("utf-8", "surrogatepass")).hexdigest())

    def __eq__(self, other):
        return isinstance(other, _StrHash) and self.n == other.n and self.h == other.h

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash((self.n, self.h))


class _Opaque(object):
    """A result of a type that is never equal to an expected value (ndarray, generator, ...)."""
    __slots__ = ("what",)

    def __init__(self, what):
        self.what = what

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True

    def __hash__(self):
        return id(self)


def _decode(x, depth=0):
    """Turn the child's tagged JSON into plain Python values (raises on anything malformed)."""
    if depth > 200 or not isinstance(x, list) or not x or not isinstance(x[0], str):
        raise ValueError("malformed")
    tag = x[0]
    if tag == "N":
        return None
    if tag == "b":
        if not isinstance(x[1], bool):
            raise ValueError("malformed")
        return x[1]
    if tag == "i":
        if not isinstance(x[1], str) or len(x[1]) > 200000:
            raise ValueError("malformed")
        return int(x[1], 16)
    if tag == "f":
        return float(x[1])
    if tag == "c":
        return complex(float(x[1]), float(x[2]))
    if tag == "q":
        return Fraction(int(x[1], 16), int(x[2], 16))
    if tag == "s":
        if not isinstance(x[1], str):
            raise ValueError("malformed")
        return x[1]
    if tag == "h":
        return _StrHash(int(x[1]), str(x[2]))
    if tag == "l":
        return [_decode(e, depth + 1) for e in x[1]]
    if tag == "t":
        return tuple(_decode(e, depth + 1) for e in x[1])
    if tag == "d":
        out = {}
        for kv in x[1]:
            out[_decode(kv[0], depth + 1)] = _decode(kv[1], depth + 1)
        return out
    if tag == "S":
        return set(_decode(e, depth + 1) for e in x[1])
    if tag == "F":
        return frozenset(_decode(e, depth + 1) for e in x[1])
    if tag == "X":
        return _Opaque(str(x[1]))
    raise ValueError("malformed")


_NUMERIC = (bool, int, float, Fraction)


def _same(exp, act):
    """Plain Python == between the expected value and the (plain-data) result, except that
    a float expected value also accepts any number within FLOAT_ABS_TOL, and list/tuple/dict
    contents are compared recursively with the same rule."""
    if isinstance(act, _Opaque):
        return False
    if isinstance(exp, _StrHash):
        return isinstance(act, _StrHash) and act == exp
    te = type(exp)
    if te is str:
        if type(act) is str:
            return act == exp
        if isinstance(act, _StrHash):
            return len(exp) > STR_HASH_THRESHOLD and act == _StrHash.of(exp)
        return False
    if te is float:
        if isinstance(act, _NUMERIC):
            try:
                if act == exp:
                    return True
                diff = abs(act - exp)
                return diff <= FLOAT_ABS_TOL and not math.isnan(diff)
            except (OverflowError, ValueError, TypeError, ZeroDivisionError):
                return False
        if type(act) is complex:
            return act == exp
        return False
    if te is list or te is tuple:
        if type(act) is not te or len(act) != len(exp):
            return False
        return all(_same(e, a) for e, a in zip(exp, act))
    if te is dict:
        if type(act) is not dict or len(act) != len(exp):
            return False
        for k, v in exp.items():
            try:
                a = act[k]
            except (KeyError, TypeError):
                return False
            if not _same(v, a):
                return False
        return True
    if isinstance(act, _StrHash):
        return False
    try:
        return bool(exp == act)
    except Exception:
        return False


# --------------------------------------------------------------------------- test data
def _load():
    with _lock:
        if "tests" not in _cache:
            with open(_TESTS_PATH, "r", encoding="utf-8") as f:
                raw = json.load(f)
            tasks = {}
            for tid, t in raw.items():
                args = []
                exps = []
                for row in t["tests"]:
                    args.append(row["args"])
                    if "exp_hash" in row:
                        exps.append(_StrHash(int(row["exp_hash"][0]), str(row["exp_hash"][1])))
                    else:
                        exps.append(ast.literal_eval(row["exp"]))
                tasks[tid] = (t["entry"], args, exps)
            with open(_RUNNER_PATH, "r", encoding="utf-8") as f:
                runner_src = f.read()
            _cache["tests"] = tasks
            _cache["runner"] = runner_src
        return _cache["tests"], _cache["runner"]


def _child_env():
    env = dict(os.environ)
    for k in ("PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONBREAKPOINT", "PYTHONWARNINGS", "PYTHONDEVMODE",
              "PYTHONTRACEMALLOC", "PYTHONPROFILEIMPORTTIME", "PYTHONASYNCIODEBUG", "PYTHONMALLOC"):
        env.pop(k, None)
    env["PYTHONHASHSEED"] = "0"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        env[k] = "1"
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


# --------------------------------------------------------------------------- grading
def _run(entry, args, exps, code, runner_src):
    tmpdir = tempfile.mkdtemp(prefix="verify_")
    r = w = None
    proc = None
    try:
        r, w = os.pipe()
        cfg_path = os.path.join(tmpdir, "config.json")
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump({"fd": w, "entry": entry, "code": code, "args": args}, f, ensure_ascii=True)
        exe = sys.executable
        if not exe:
            import shutil
            exe = shutil.which("python3") or shutil.which("python") or "python3"
        start = time.monotonic()
        proc = subprocess.Popen(
            [exe, "-c", runner_src, cfg_path],
            cwd=tmpdir, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            pass_fds=(w,), close_fds=True, env=_child_env(), start_new_session=True,
        )
        os.close(w)
        w = None

        poller = select.poll()
        poller.register(r, select.POLLIN | select.POLLHUP | select.POLLERR)
        total_deadline = start + TOTAL_LIMIT
        deadline = min(start + LOAD_LIMIT, total_deadline)
        buf = b""
        total_bytes = 0
        state = "load"          # "load" -> "tests" -> finished
        idx = 0
        n = len(args)
        while True:
            # process complete lines already buffered
            while True:
                nl = buf.find(b"\n")
                if nl < 0:
                    break
                line = buf[:nl]
                buf = buf[nl + 1:]
                try:
                    msg = json.loads(line.decode("ascii"))
                except Exception:
                    return "FAIL"
                if not isinstance(msg, dict):
                    return "FAIL"
                if state == "load":
                    if msg.get("loaded") is not True:
                        return "FAIL"           # syntax error, exception at import, missing function
                    state = "tests"
                elif idx < n:
                    if msg.get("i") != idx or "v" not in msg:
                        return "FAIL"           # exception raised, or protocol violation
                    t = msg.get("t")
                    if not isinstance(t, (int, float)) or isinstance(t, bool) or not (t <= PER_INPUT_LIMIT):
                        return "FAIL"           # too slow on this input
                    try:
                        act = _decode(msg["v"])
                    except Exception:
                        return "FAIL"
                    if not _same(exps[idx], act):
                        return "FAIL"           # wrong answer
                    idx += 1
                else:
                    return "PASS" if msg.get("done") is True else "FAIL"
                now = time.monotonic()
                deadline = min(now + PER_INPUT_LIMIT + WATCHDOG_GRACE, total_deadline)
            if len(buf) > MAX_LINE_BYTES:
                return "FAIL"
            timeout = deadline - time.monotonic()
            if timeout <= 0:
                return "FAIL"                   # hang / too slow / startup too slow
            events = poller.poll(max(1, int(timeout * 1000)))
            if not events:
                continue
            chunk = os.read(r, 1 << 20)
            if not chunk:
                return "FAIL"                   # child exited before reporting everything
            total_bytes += len(chunk)
            if total_bytes > MAX_TOTAL_BYTES:
                return "FAIL"
            buf += chunk
    finally:
        _kill(proc)
        for fd in (r, w):
            if fd is not None:
                try:
                    os.close(fd)
                except Exception:
                    pass
        try:
            import shutil
            shutil.rmtree(tmpdir, ignore_errors=True)
        except Exception:
            pass


def verify(task_id: str, code: str) -> str:
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL"
        tasks, runner_src = _load()
        if task_id not in tasks:
            return "FAIL"
        entry, args, exps = tasks[task_id]
        return _run(entry, args, exps, code, runner_src)
    except Exception:
        return "FAIL"


if __name__ == "__main__":
    # usage: python verifier.py P015 path/to/solution.py
    if len(sys.argv) != 3:
        print("usage: python verifier.py TASK_ID SOLUTION.py")
        sys.exit(2)
    with open(sys.argv[2], "r", encoding="utf-8", errors="surrogateescape") as fh:
        src = fh.read()
    t0 = time.time()
    print(verify(sys.argv[1], src), "(%.2fs)" % (time.time() - t0))
