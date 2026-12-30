"""Hidden grader for the function-level tasks of batch_2.

    verify(task_id, code) -> "PASS" | "FAIL"

The submission is executed in a separate `sys.executable` subprocess (never in
this process).  The child process loads the submission, looks up the task's
function and calls it on every test case of data/<task_id>.txt in order,
stopping at the first failure.  Every call has its own time limit; the whole
child run has a wall-clock budget as well.  See DECISIONS.md for the per-task
choices (valid inputs, comparison, limits).
"""
import ast
import os
import pickle
import secrets
import signal
import subprocess
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
_DATA_DIR = os.path.join(_HERE, "data")

TASK_IDS = ("P015", "P019", "P028", "P035", "P043", "P047", "P053", "P055", "P064", "P075",
            "P077", "P095", "P107", "P111", "P116", "P121", "P125", "P131", "P132", "P160")

PER_CALL_LIMIT = 4.0      # seconds per test call (as the reference grader)
LOAD_LIMIT = 8.0          # seconds for executing the submission's module-level code
CHILD_BUDGET = 20.0       # total seconds the child may spend running tests
HARD_TIMEOUT = 26.0       # wall-clock kill switch for the child process
MEM_LIMIT = 4 * 1024 ** 3  # address-space limit for the child (bytes)

_cache = {}


def _load_task(task_id):
    if task_id not in _cache:
        with open(os.path.join(_DATA_DIR, task_id + ".txt"), encoding="utf-8") as f:
            _cache[task_id] = ast.literal_eval(f.read())
    return _cache[task_id]


# ----------------------------------------------------------------------------
# Code run inside the child process (python -c).
# ----------------------------------------------------------------------------
_HARNESS = r'''
import sys, os, time, signal, pickle, json, math, builtins

_payload = pickle.loads(sys.stdin.buffer.read())
_nonce = _payload["nonce"]

# private channel for the verdict; everything the submission prints goes to /dev/null
_out_fd = os.dup(1)
_devnull = os.open(os.devnull, os.O_RDWR)
os.dup2(_devnull, 0)
os.dup2(_devnull, 1)
os.dup2(_devnull, 2)
sys.stdin = open(os.devnull, "r")
sys.stdout = open(os.devnull, "w")
sys.stderr = open(os.devnull, "w")

def _report(verdict, detail=""):
    try:
        msg = _nonce + " " + json.dumps({"verdict": verdict, "detail": str(detail)[:500]}) + "\n"
        os.write(_out_fd, msg.encode("utf-8", "replace"))
    except BaseException:
        pass
    os._exit(0)

# import numpy (if the submission uses it) before the address-space limit is set,
# so that the limit cannot break numpy's own start-up allocations
if "numpy" in _payload["code"]:
    try:
        import numpy
    except BaseException:
        pass

try:
    import resource
    _lim = _payload["mem"]
    _soft, _hard = resource.getrlimit(resource.RLIMIT_AS)
    if _hard == resource.RLIM_INFINITY or _hard > _lim:
        resource.setrlimit(resource.RLIMIT_AS, (_lim, _hard if _hard != resource.RLIM_INFINITY else resource.RLIM_INFINITY))
    else:
        resource.setrlimit(resource.RLIMIT_AS, (_hard, _hard))
except BaseException:
    pass

class _Timeout(BaseException):
    pass

def _on_alarm(signum, frame):
    raise _Timeout()

signal.signal(signal.SIGALRM, _on_alarm)

def _arm(seconds):
    signal.signal(signal.SIGALRM, _on_alarm)
    signal.setitimer(signal.ITIMER_REAL, seconds, 0.05)

def _disarm():
    signal.setitimer(signal.ITIMER_REAL, 0, 0)

class _Opaque(object):
    __slots__ = ("name",)
    def __init__(self, name):
        self.name = name
    def __repr__(self):
        return "<" + self.name + ">"

def _norm(x, depth=0):
    """convert a returned value to plain builtin data (strips subclasses / custom __eq__)"""
    if depth > 60:
        return _Opaque("too-deep")
    t = type(x)
    if x is None or t is bool or t is int or t is float or t is str:
        return x
    if isinstance(x, int):
        return int.__int__(x)
    if isinstance(x, float):
        return float.__float__(x)
    if isinstance(x, str):
        return str.__str__(x)
    if isinstance(x, list):
        return [_norm(v, depth + 1) for v in list.__iter__(x)]
    if isinstance(x, tuple):
        return tuple(_norm(v, depth + 1) for v in tuple.__iter__(x))
    if isinstance(x, dict):
        out = {}
        for k, v in dict.items(x):
            out[_norm(k, depth + 1)] = _norm(v, depth + 1)
        return out
    mod = getattr(t, "__module__", "") or ""
    if mod == "numpy" or mod.startswith("numpy."):
        try:
            if getattr(x, "ndim", None) == 0 and hasattr(x, "item"):
                return _norm(x.item(), depth + 1)
        except BaseException:
            pass
        return _Opaque("numpy-" + t.__name__)
    if mod == "fractions" and t.__name__ == "Fraction":
        try:
            if x.denominator == 1:
                return int(x.numerator)
            return float(x)
        except BaseException:
            return _Opaque("fraction")
    if mod == "decimal" and t.__name__ == "Decimal":
        try:
            if x == x.to_integral_value():
                return int(x)
            return float(x)
        except BaseException:
            return _Opaque("decimal")
    return _Opaque(getattr(t, "__name__", "object"))

def _is_num(x):
    return type(x) in (int, float, bool)

def _same(o, e):
    """o: normalized output, e: expected (plain data).  Python == semantics,
    except that a float expectation allows |o-e| <= 1e-6 + 1e-7*|e|."""
    te = type(e)
    if te is float:
        if not _is_num(o):
            return False
        if o == e:
            return True
        if math.isnan(e) or math.isinf(e):
            return False
        try:
            return abs(float(o) - e) <= 1e-6 + 1e-7 * abs(e)
        except BaseException:
            return False
    if te is bool or te is int:
        return _is_num(o) and o == e
    if te is str:
        return type(o) is str and o == e
    if e is None:
        return o is None
    if te is list or te is tuple:
        if type(o) is not te or len(o) != len(e):
            return False
        return all(_same(a, b) for a, b in zip(o, e))
    if te is dict:
        if type(o) is not dict or len(o) != len(e):
            return False
        for k, v in e.items():
            if k not in o:
                return False
            if not _same(o[k], v):
                return False
        return True
    return False

def _short(x, n=200):
    try:
        s = repr(x)
    except BaseException:
        s = "<unrepresentable>"
    return s if len(s) <= n else s[:n] + "..."

_ns = {"__name__": "__submission__", "__builtins__": builtins}
try:
    _code = compile(_payload["code"], "<submission>", "exec")
except BaseException as _e:
    _report("FAIL", "syntax error: " + _short(_e))

try:
    _arm(_payload["load_limit"])
    exec(_code, _ns)
    _disarm()
except _Timeout:
    _disarm()
    _report("FAIL", "module-level code ran past the load time limit")
except BaseException as _e:
    try:
        _disarm()
    except BaseException:
        pass
    _report("FAIL", "could not load: " + _short(_e))

_fn = _ns.get(_payload["func"])
if _fn is None or not callable(_fn):
    _report("FAIL", "function " + _payload["func"] + " not defined")

_t0 = time.monotonic()
_limit = _payload["limit"]
_budget = _payload["budget"]
for _i, (_args, _exp) in enumerate(_payload["tests"]):
    if time.monotonic() - _t0 > _budget:
        _report("FAIL", "total time budget exceeded before test %d" % _i)
    try:
        _arm(_limit)
        _res = _fn(*_args)
        _disarm()
    except _Timeout:
        try:
            _disarm()
        except BaseException:
            pass
        _report("FAIL", "test %d: time limit exceeded" % _i)
    except BaseException as _e:
        try:
            _disarm()
        except BaseException:
            pass
        _report("FAIL", "test %d: raised %s" % (_i, _short(_e)))
    try:
        _ok = _same(_norm(_res), _exp)
    except BaseException as _e:
        _ok = False
    if not _ok:
        _report("FAIL", "test %d: expected %s got %s" % (_i, _short(_exp), _short(_res)))
_report("PASS", "%d tests" % len(_payload["tests"]))
'''


def _run_child(code, func, tests):
    nonce = secrets.token_hex(16)
    payload = pickle.dumps({
        "nonce": nonce, "code": code, "func": func, "tests": tests,
        "limit": PER_CALL_LIMIT, "load_limit": LOAD_LIMIT, "budget": CHILD_BUDGET,
        "mem": MEM_LIMIT,
    }, protocol=pickle.HIGHEST_PROTOCOL)
    env = dict(os.environ)
    env.update({
        "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8",
        "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
    })
    for k in ("PYTHONSTARTUP", "PYTHONINSPECT"):
        env.pop(k, None)
    with tempfile.TemporaryDirectory(prefix="verify_", ignore_cleanup_errors=True) as tmp:
        proc = subprocess.Popen(
            [sys.executable, "-B", "-c", _HARNESS],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            cwd=tmp, env=env, start_new_session=True)
        try:
            out, _ = proc.communicate(payload, timeout=HARD_TIMEOUT)
        except subprocess.TimeoutExpired:
            _kill(proc)
            try:
                proc.communicate(timeout=2)
            except Exception:
                pass
            return "FAIL", "hard timeout"
        finally:
            _kill(proc)
    for line in out.decode("utf-8", "replace").splitlines():
        if line.startswith(nonce + " "):
            try:
                import json
                res = json.loads(line[len(nonce) + 1:])
                return res.get("verdict", "FAIL"), res.get("detail", "")
            except Exception:
                return "FAIL", "bad child report"
    return "FAIL", "no report from child (crash?)"


def _kill(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        pass
    try:
        proc.kill()
    except Exception:
        pass


def verify_detail(task_id, code):
    """Like verify() but returns (verdict, detail)."""
    try:
        if task_id not in TASK_IDS or not isinstance(code, str):
            return "FAIL", "unknown task id or bad code"
        data = _load_task(task_id)
        verdict, detail = _run_child(code, data["func"], data["tests"])
        return ("PASS" if verdict == "PASS" else "FAIL"), detail
    except Exception as e:  # the grader itself must never raise
        return "FAIL", "grader error: %r" % (e,)


def verify(task_id: str, code: str) -> str:
    try:
        return verify_detail(task_id, code)[0]
    except BaseException:
        return "FAIL"


if __name__ == "__main__":
    # usage: python verifier.py TASK_ID FILE
    if len(sys.argv) == 3:
        with open(sys.argv[2], encoding="utf-8") as f:
            v, d = verify_detail(sys.argv[1], f.read())
        print(v, d)
