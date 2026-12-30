"""Hidden grader for the function-level tasks listed in README.md.

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design (see DECISIONS.md for the per-task rules):
  * The submission is compiled and executed *unchanged* (no code extraction, no added imports) in a
    separate Python process (sys.executable) with a scratch working directory, a fixed hash seed and
    memory / file-size / CPU rlimits.  After the program ran, the callable bound to the task's function
    name is called on the pre-generated inputs from tests.json.
  * The child only ever receives the inputs.  Expected outputs never enter the child process: it
    returns a type-tagged normalisation of each result over a private pipe and the parent compares.
  * Every input has its own wall-clock limit (CASE_LIMIT, measured in the parent), a timeout / crash /
    exception on any input is a FAIL, there is no retry.  The process group is always SIGKILLed.
  * verify() never raises.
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

_HERE = os.path.dirname(os.path.abspath(__file__))

FUNC = {
    "P000": "has_close_elements",
    "P002": "truncate_number",
    "P006": "parse_nested_parens",
    "P009": "rolling_max",
    "P022": "filter_integers",
    "P023": "strlen",
    "P032": "find_zero",
    "P039": "prime_fib",
    "P052": "below_threshold",
    "P063": "fibfib",
    "P076": "is_simple_power",
    "P099": "closest_integer",
    "P102": "choose_num",
    "P112": "reverse_delete",
    "P123": "get_odd_collatz",
    "P124": "valid_date",
    "P126": "is_sorted",
    "P127": "intersection",
    "P128": "prod_signs",
    "P135": "can_arrange",
}

# comparison mode per task (default: structural comparison, scalars by value, containers by exact type)
MODE = {"P002": "trunc", "P032": "zero"}

CASE_LIMIT = 4.0      # seconds per test input (reference needs milliseconds -> max(4 s, 4 x ref) == 4 s)
LOAD_LIMIT = 10.0     # seconds for interpreter start + executing the submission's top level
TOTAL_LIMIT = 27.0    # hard cap for one verify() call (README: at most ~30 s)
GAP_LIMIT = 6.0       # slack between a result and the next "start" message
MAX_PIPE_BYTES = 40 * 1024 * 1024
MEM_LIMIT = 3 * 1024 ** 3
TRUNC_TOL = 1e-6
ZERO_TOL = 1e-4

_TESTS = None


def _tests():
    global _TESTS
    if _TESTS is None:
        try:
            with open(os.path.join(_HERE, "tests.json"), "r", encoding="utf-8") as f:
                _TESTS = json.load(f)
        except Exception:
            # data file missing/corrupt: rebuild the identical (deterministic) test set in-process
            sys.path.insert(0, _HERE)
            try:
                import build_tests
                _TESTS = {tid: gen() for tid, gen in build_tests.GEN.items()}
            finally:
                try:
                    sys.path.remove(_HERE)
                except ValueError:
                    pass
    return _TESTS


# --------------------------------------------------------------------------------------------
# child process: runs the submission and the calls (source text, written to a scratch dir)
# --------------------------------------------------------------------------------------------
_HARNESS = r'''
import sys, os, json, time, copy, numbers, decimal

def main():
    payload_path = sys.argv[1]
    with open(payload_path, "rb") as f:
        payload = json.loads(f.read().decode("utf-8"))
    try:
        os.unlink(payload_path)
    except OSError:
        pass
    out_fd = os.dup(1)
    nul = os.open(os.devnull, os.O_RDWR)
    os.dup2(nul, 0)
    os.dup2(nul, 1)
    os.dup2(nul, 2)
    os.close(nul)
    _write = os.write
    _dumps = json.dumps
    _exit = os._exit
    _clock = time.perf_counter
    _deepcopy = copy.deepcopy
    _Rational, _Real = numbers.Rational, numbers.Real
    _Decimal = decimal.Decimal
    INF = float("inf")
    OTHER = {"t": "o"}

    def send(obj):
        data = (_dumps(obj) + "\n").encode("ascii")
        while data:
            n = _write(out_fd, data)
            data = data[n:]

    try:
        import resource
        for lim, val in ((resource.RLIMIT_AS, payload["mem"]), (resource.RLIMIT_FSIZE, 64 * 1024 * 1024),
                         (resource.RLIMIT_CORE, 0), (resource.RLIMIT_CPU, 45)):
            soft, hard = resource.getrlimit(lim)
            if hard != resource.RLIM_INFINITY:
                val = min(val, hard)
            resource.setrlimit(lim, (val, hard))
    except Exception:
        pass

    def norm(x, depth):
        if depth > 6:
            return OTHER
        if x is None:
            return {"t": "n"}
        np = sys.modules.get("numpy")
        if np is not None and isinstance(x, np.generic):
            try:
                x = x.item()
            except Exception:
                return OTHER
        if isinstance(x, str):
            if len(x) > 2000000:
                return OTHER
            return {"t": "s", "v": "".join([x])}
        n = None
        if isinstance(x, float):
            if x != x or x == INF or x == -INF:
                return {"t": "x"}
            n, d = x.as_integer_ratio()
        elif isinstance(x, _Rational):
            n, d = int(x.numerator), int(x.denominator)
        elif isinstance(x, _Decimal):
            try:
                n, d = x.as_integer_ratio()
            except Exception:
                return {"t": "x"}
        elif isinstance(x, _Real):
            try:
                n, d = float(x).as_integer_ratio()
            except Exception:
                return {"t": "x"}
        if n is not None:
            return {"t": "q", "n": str(n), "d": str(d)}
        if isinstance(x, list):
            t = "l"
        elif isinstance(x, tuple):
            t = "t"
        else:
            return OTHER
        if len(x) > 100000:
            return OTHER
        return {"t": t, "v": [norm(e, depth + 1) for e in x]}

    name = payload["name"]
    cases = payload["cases"]
    ns = {"__name__": "submission", "__file__": "submission.py"}
    try:
        co = compile(payload["code"], "submission.py", "exec")
        exec(co, ns)
    except BaseException as e:
        send({"k": "err", "w": "load", "e": type(e).__name__})
        _exit(0)
    fn = ns.get(name)
    if not callable(fn):
        send({"k": "err", "w": "missing"})
        _exit(0)
    send({"k": "loaded"})
    for i in range(len(cases)):
        a = _deepcopy(cases[i])
        send({"k": "start", "i": i})
        t0 = _clock()
        try:
            r = fn(*a)
        except BaseException as e:
            send({"k": "exc", "i": i, "e": type(e).__name__})
            _exit(0)
        dt = _clock() - t0
        try:
            nr = norm(r, 0)
        except BaseException:
            nr = OTHER
        send({"k": "res", "i": i, "dt": dt, "r": nr})
    send({"k": "done"})
    _exit(0)

if __name__ == "__main__":
    main()
'''


# --------------------------------------------------------------------------------------------
# parent: comparison of normalised results
# --------------------------------------------------------------------------------------------
def _same(e, g):
    """expected (tagged) vs got (tagged): scalars by value (so 15.0 == 15, 1 == True), containers by type."""
    if not isinstance(g, dict):
        return False
    t = e["t"]
    if g.get("t") != t:
        return False
    if t == "n":
        return True
    if t == "q":
        return e["n"] == g.get("n") and e["d"] == g.get("d")
    if t == "s":
        return e["v"] == g.get("v")
    if t in ("l", "t"):
        ev, gv = e["v"], g.get("v")
        if not isinstance(gv, list) or len(ev) != len(gv):
            return False
        for a, b in zip(ev, gv):
            if not _same(a, b):
                return False
        return True
    return False


def _num(tagged):
    return float(Fraction(int(tagged["n"]), int(tagged["d"])))


def _poly(xs, x):
    """poly() exactly as in the P032 stub"""
    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])


def _check(task_id, case, got):
    mode = MODE.get(task_id, "exact")
    if mode == "exact":
        return _same(case["exp"], got)
    if not isinstance(got, dict) or got.get("t") != "q":
        return False                      # must be a finite real number
    if mode == "trunc":
        return abs(_num(got) - _num(case["exp"])) <= TRUNC_TOL
    if mode == "zero":
        xs = case["args"][0]
        if not any(xs):
            return True                   # zero polynomial: any finite number is a root
        x = _num(got)
        if not math.isfinite(x):
            return False
        try:
            v = _poly(xs, x)
        except (OverflowError, ValueError, ZeroDivisionError):
            return False
        return math.isfinite(v) and abs(v) <= ZERO_TOL
    return False


# --------------------------------------------------------------------------------------------
# parent: process handling
# --------------------------------------------------------------------------------------------
def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        pass
    try:
        proc.kill()
    except Exception:
        pass


def _grade(task_id, code):
    cases = _tests()[task_id]
    try:
        tmp = tempfile.mkdtemp(prefix="vfy_")
    except Exception:
        tmp = tempfile.mkdtemp(prefix="vfy_", dir=_HERE)
    proc = None
    try:
        hpath = os.path.join(tmp, "_vfy_harness_.py")
        ppath = os.path.join(tmp, "_vfy_payload_.json")
        with open(hpath, "w", encoding="utf-8") as f:
            f.write(_HARNESS)
        payload = {"name": FUNC[task_id], "code": code, "cases": [c["args"] for c in cases], "mem": MEM_LIMIT}
        with open(ppath, "wb") as f:
            f.write(json.dumps(payload).encode("ascii"))
        env = dict(os.environ)
        for k in ("PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONBREAKPOINT", "PYTHONOPTIMIZE", "PYTHONDEBUG",
                  "PYTHONVERBOSE", "PYTHONWARNINGS", "PYTHONFAULTHANDLER", "PYTHONDEVMODE"):
            env.pop(k, None)
        env.update({"PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1",
                    "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                    "NUMEXPR_NUM_THREADS": "1"})
        cmd = [sys.executable or shutil.which("python3") or "python3"]
        if sys.version_info >= (3, 11):
            cmd.append("-P")              # do not put the script directory on sys.path
        cmd += [hpath, ppath]
        t_start = time.monotonic()
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                cwd=tmp, env=env, start_new_session=True, close_fds=True)
        fd = proc.stdout.fileno()
        total_deadline = t_start + TOTAL_LIMIT
        phase_deadline = t_start + LOAD_LIMIT
        buf = b""
        cur = -1
        passed = 0
        n_cases = len(cases)
        while True:
            now = time.monotonic()
            deadline = min(total_deadline, phase_deadline)
            if now >= deadline:
                return False                                  # timeout
            ready, _, _ = select.select([fd], [], [], deadline - now)
            if not ready:
                continue
            chunk = os.read(fd, 1 << 16)
            if not chunk:
                return False                                  # child died / exited without finishing
            buf += chunk
            if len(buf) > MAX_PIPE_BYTES:
                return False
            while True:
                nl = buf.find(b"\n")
                if nl < 0:
                    break
                line, buf = buf[:nl], buf[nl + 1:]
                msg = json.loads(line.decode("ascii"))
                k = msg.get("k")
                now = time.monotonic()
                if k == "loaded":
                    phase_deadline = now + GAP_LIMIT
                elif k == "start":
                    if msg.get("i") != cur + 1:
                        return False
                    cur += 1
                    phase_deadline = now + CASE_LIMIT
                elif k == "res":
                    if msg.get("i") != cur or float(msg.get("dt", 1e9)) > CASE_LIMIT:
                        return False
                    if not _check(task_id, cases[cur], msg.get("r")):
                        return False
                    passed += 1
                    phase_deadline = now + GAP_LIMIT
                elif k == "done":
                    return passed == n_cases and cur == n_cases - 1
                else:                                         # "err" / "exc" / anything unexpected
                    return False
    finally:
        if proc is not None:
            _kill_group(proc)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
            try:
                proc.stdout.close()
            except Exception:
                pass
        shutil.rmtree(tmp, ignore_errors=True)


def verify(task_id, code):
    try:
        if task_id not in FUNC:
            return "FAIL"
        if isinstance(code, (bytes, bytearray)):
            code = bytes(code).decode("utf-8")
        if not isinstance(code, str):
            return "FAIL"
        if code.startswith("\ufeff"):
            code = code[1:]
        return "PASS" if _grade(task_id, code) else "FAIL"
    except Exception:
        return "FAIL"
