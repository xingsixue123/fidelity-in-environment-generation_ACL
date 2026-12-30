"""Hidden grader for the function-level tasks P001 ... P150.

    verify(task_id, code) -> "PASS" | "FAIL"

The submission is executed in a separate Python subprocess (sys.executable -I)
with a wall-clock timeout, rlimits on memory / CPU / file size, stdin closed
and its own stdout/stderr discarded.  The subprocess only receives the test
*inputs*; it sends back a type-tagged encoding of every return value, and the
comparison against the expected values (tests.json, produced by
build_tests.py) happens here, in the grader process.  See DECISIONS.md.
"""
import json
import math
import os
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading

_HERE = os.path.dirname(os.path.abspath(__file__))
_TESTS_PATH = os.path.join(_HERE, "tests.json")

WALL_TIMEOUT = 15.0          # seconds for the whole submission run (all tests)
CPU_LIMIT = 20               # seconds (RLIMIT_CPU, safety net)
MEM_LIMIT = 4 * 1024 ** 3    # bytes (RLIMIT_AS)
FSIZE_LIMIT = 64 * 1024 ** 2 # bytes (RLIMIT_FSIZE)
MAX_OUTPUT = 64 * 1024 ** 2  # bytes accepted from the runner
REL_TOL = 1e-9
ABS_TOL = 1e-9

_tests_cache = None
_tests_lock = threading.Lock()


def _load_tests():
    global _tests_cache
    if _tests_cache is None:
        with _tests_lock:
            if _tests_cache is None:
                with open(_TESTS_PATH, "r", encoding="utf-8") as f:
                    _tests_cache = json.load(f)
    return _tests_cache


# ---------------------------------------------------------------------------
# Runner executed inside the sandbox subprocess.
# ---------------------------------------------------------------------------
_RUNNER = r'''
import sys, os

def _setlimits(cpu, mem, fsize):
    try:
        import resource
    except Exception:
        return
    for name, val in (("RLIMIT_CPU", cpu), ("RLIMIT_AS", mem),
                      ("RLIMIT_FSIZE", fsize), ("RLIMIT_CORE", 0)):
        lim = getattr(resource, name, None)
        if lim is None:
            continue
        try:
            resource.setrlimit(lim, (val, val))
        except Exception:
            pass

def main():
    import json, copy, types
    workdir = sys.argv[1]
    with open(os.path.join(workdir, "job.json"), "r", encoding="utf-8") as f:
        job = json.load(f)
    nonce = job["nonce"]
    fname = job["func"]
    arglists = job["args"]
    code = job["code"]
    _setlimits(job["cpu"], job["mem"], job["fsize"])

    out_fd = os.dup(1)          # private channel back to the grader
    try:
        dn = os.open(os.devnull, os.O_RDWR)
        os.dup2(dn, 0)
        os.dup2(dn, 1)
        os.dup2(dn, 2)
    except Exception:
        pass

    def emit(obj):
        data = ("\n" + nonce + json.dumps(obj) + "\n").encode("utf-8")
        view = memoryview(data)
        while len(view):
            n = os.write(out_fd, view)
            view = view[n:]

    budget = [0]

    def enc(v):
        budget[0] += 1
        if budget[0] > 3000000:
            raise OverflowError("result too large")
        np = sys.modules.get("numpy")
        if v is None:
            return ["none"]
        if isinstance(v, bool):
            return ["bool", bool(v)]
        if np is not None:
            try:
                if isinstance(v, np.bool_):
                    return ["bool", bool(v)]
                if isinstance(v, np.integer):
                    v = int(v)
                elif isinstance(v, np.floating):
                    v = float(v)
            except Exception:
                pass
        if isinstance(v, int):
            v = int(v)
            if v.bit_length() > 3000:
                return ["int_huge"]
            return ["int", v]
        if isinstance(v, float):
            return ["float", repr(float(v))]
        if isinstance(v, str):
            return ["str", str(v)]
        if isinstance(v, list):
            return ["list", [enc(x) for x in v]]
        if isinstance(v, tuple):
            return ["tuple", [enc(x) for x in v]]
        return ["other", type(v).__name__[:50]]

    path = os.path.join(workdir, "solution.py")
    try:
        with open(path, "w", encoding="utf-8", errors="surrogatepass") as f:
            f.write(code)
    except Exception:
        pass
    mod = types.ModuleType("solution")
    mod.__file__ = path
    sys.modules["solution"] = mod
    try:
        exec(compile(code, path, "exec"), mod.__dict__)
    except BaseException as e:
        emit({"status": "load_error", "error": type(e).__name__})
        return
    fn = mod.__dict__.get(fname)
    if fn is None or not callable(fn):
        emit({"status": "missing"})
        return
    results = []
    for args in arglists:
        try:
            a = copy.deepcopy(args)
            r = fn(*a)
            budget[0] = 0
            results.append(enc(r))
        except BaseException as e:
            try:
                name = type(e).__name__
            except BaseException:
                name = "?"
            results.append(["error", name])
    emit({"status": "ok", "results": results})

try:
    sys.setrecursionlimit(20000)
except Exception:
    pass
main()
sys.stdout = None
os._exit(0)
'''


# ---------------------------------------------------------------------------
# comparison
# ---------------------------------------------------------------------------
def _num(node):
    if not isinstance(node, list) or len(node) != 2:
        return None
    tag, val = node
    try:
        if tag == "int" and type(val) is int:
            return float(val)
        if tag == "float" and type(val) is str:
            return float(val)
    except (OverflowError, ValueError):
        return None
    return None


def _match(got, exp, approx):
    if not isinstance(got, list) or not got:
        return False
    tag = exp[0]
    if approx and tag in ("int", "float"):
        g, e = _num(got), _num(exp)
        if g is None or e is None or math.isnan(g) or math.isinf(g):
            return False
        return math.isclose(g, e, rel_tol=REL_TOL, abs_tol=ABS_TOL)
    if got[0] != tag:
        return False
    if tag in ("list", "tuple"):
        if len(got) != 2 or not isinstance(got[1], list) or len(got[1]) != len(exp[1]):
            return False
        return all(_match(g, e, approx) for g, e in zip(got[1], exp[1]))
    if tag == "none":
        return len(got) == 1
    if len(got) != 2:
        return False
    gv, ev = got[1], exp[1]
    if tag == "int":
        return type(gv) is int and gv == ev
    if tag == "bool":
        return type(gv) is bool and gv == ev
    if tag == "str":
        return type(gv) is str and gv == ev
    if tag == "float":
        try:
            return type(gv) is str and float(gv) == float(ev)
        except ValueError:
            return False
    return False


# ---------------------------------------------------------------------------
# sandboxed execution
# ---------------------------------------------------------------------------
def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        pass
    try:
        proc.kill()
    except Exception:
        pass


def _run_submission(code, func, arglists):
    """Returns the decoded runner message (dict) or None on any failure."""
    workdir = tempfile.mkdtemp(prefix="verify_")
    proc = None
    try:
        nonce = "@@RESULT-" + secrets.token_hex(16) + "@@"
        job = {"nonce": nonce, "func": func, "args": arglists, "code": code,
               "cpu": CPU_LIMIT, "mem": MEM_LIMIT, "fsize": FSIZE_LIMIT}
        with open(os.path.join(workdir, "job.json"), "w", encoding="utf-8") as f:
            json.dump(job, f)
        runner_path = os.path.join(workdir, "_runner.py")
        with open(runner_path, "w", encoding="utf-8") as f:
            f.write(_RUNNER)
        env = dict(os.environ)
        for k in list(env):
            if k.startswith("PYTHON"):
                del env[k]
        env.update({"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                    "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                    "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"})
        python = sys.executable or shutil.which("python3") or "python3"
        proc = subprocess.Popen(
            [python, "-I", runner_path, workdir],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            cwd=workdir, env=env, start_new_session=True, close_fds=True)
        try:
            out, _ = proc.communicate(timeout=WALL_TIMEOUT)
        except subprocess.TimeoutExpired:
            _kill_group(proc)
            try:
                proc.communicate(timeout=5)
            except Exception:
                pass
            return None
        if not out or len(out) > MAX_OUTPUT:
            return None
        text = out.decode("utf-8", errors="replace")
        pos = text.rfind(nonce)
        if pos < 0:
            return None
        line = text[pos + len(nonce):].split("\n", 1)[0]
        msg = json.loads(line)
        return msg if isinstance(msg, dict) else None
    except Exception:
        return None
    finally:
        if proc is not None:
            _kill_group(proc)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
        shutil.rmtree(workdir, ignore_errors=True)


def _verify(task_id, code):
    tests = _load_tests()
    if not isinstance(task_id, str) or task_id not in tests:
        return "FAIL"
    if not isinstance(code, str) or not code.strip():
        return "FAIL"
    spec = tests[task_id]
    func, mode, cases = spec["func"], spec["mode"], spec["tests"]
    msg = _run_submission(code, func, [c["args"] for c in cases])
    if msg is None or msg.get("status") != "ok":
        return "FAIL"
    results = msg.get("results")
    if not isinstance(results, list) or len(results) != len(cases):
        return "FAIL"
    approx = mode == "approx"
    for got, case in zip(results, cases):
        if not _match(got, case["expected"], approx):
            return "FAIL"
    return "PASS"


def verify(task_id: str, code: str) -> str:
    try:
        return "PASS" if _verify(task_id, code) == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"


def explain(task_id, code, limit=5):
    """Debug helper (not used by verify): lists the first failing tests."""
    tests = _load_tests()
    spec = tests[task_id]
    msg = _run_submission(code, spec["func"], [c["args"] for c in spec["tests"]])
    if msg is None:
        return ["no result (timeout / crash / no output)"]
    if msg.get("status") != "ok":
        return [str(msg)]
    out = []
    for got, case in zip(msg["results"], spec["tests"]):
        if not _match(got, case["expected"], spec["mode"] == "approx"):
            out.append("args=%r expected=%r got=%r" % (case["args"], case["expected"], got))
            if len(out) >= limit:
                break
    return out


if __name__ == "__main__":
    # usage: python3 verifier.py TASK_ID solution.py [--explain]
    tid, p = sys.argv[1], sys.argv[2]
    with open(p, encoding="utf-8") as fh:
        src = fh.read()
    if "--explain" in sys.argv[3:]:
        for line in explain(tid, src):
            print(line[:500])
    print(verify(tid, src))
