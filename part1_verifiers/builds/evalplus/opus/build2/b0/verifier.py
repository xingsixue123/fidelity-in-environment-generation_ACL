"""Hidden grader for the function-level coding tasks (P001 ... P150).

    verify(task_id, code) -> "PASS" | "FAIL"

The submission is executed in a separate Python subprocess (sys.executable) with a
wall-clock timeout and resource limits.  The subprocess calls the requested function
on every test input stored in tests_data.json (next to this file) and writes back a
type-tagged JSON encoding of each return value.  Results are compared here, in the
grader process, against the expected outputs; untrusted data is never unpickled or
evaluated here.  See DECISIONS.md for per-task input domains, comparison rules and
time limits.
"""
import ast
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
_DATA_FILE = os.path.join(_HERE, "tests_data.json")
_RAW = None          # raw json data (task_id -> dict)
_PARSED = {}         # task_id -> (entry, timeout, [args_repr], [expected])

PASS = "PASS"
FAIL = "FAIL"

_MAX_RESULT_BYTES = 64 * 1024 * 1024
_FLOAT_REL_TOL = 1e-6
_FLOAT_ABS_TOL = 1e-9

# --------------------------------------------------------------------------------------
# Code executed inside the sandbox subprocess.
# --------------------------------------------------------------------------------------
_HARNESS = r'''
import sys, os, json, ast, builtins

def _main():
    work = sys.argv[1]
    _dumps = json.dumps
    _open = builtins.open
    _replace = os.replace
    _exit = os._exit
    _literal_eval = ast.literal_eval
    _join = os.path.join
    out_path = _join(work, "result.json")

    def finish(obj):
        try:
            s = _dumps(obj)
        except BaseException:
            s = '{"status": "encode_error"}'
        try:
            tmp = out_path + ".tmp"
            with _open(tmp, "w", encoding="utf-8") as f:
                f.write(s)
            _replace(tmp, out_path)
        except BaseException:
            pass
        _exit(0)

    with _open(_join(work, "job.json"), "r", encoding="utf-8") as f:
        job = json.load(f)

    # resource limits (best effort)
    try:
        import resource
        lim = job.get("limits", {})
        for name, val in (("RLIMIT_AS", lim.get("as")), ("RLIMIT_CPU", lim.get("cpu")),
                          ("RLIMIT_FSIZE", lim.get("fsize")), ("RLIMIT_CORE", 0)):
            if val is None or not hasattr(resource, name):
                continue
            r = getattr(resource, name)
            try:
                soft, hard = resource.getrlimit(r)
                v = val if hard == resource.RLIM_INFINITY else min(val, hard)
                resource.setrlimit(r, (v, hard))
            except BaseException:
                pass
    except BaseException:
        pass

    code = job["code"]
    entry = job["entry"]
    tests = job["tests"]

    try:
        compiled = compile(code, "<submission>", "exec")
    except BaseException as e:
        finish({"status": "compile_error"})
    ns = {"__name__": "__submission__", "__builtins__": builtins}
    try:
        exec(compiled, ns)
    except BaseException as e:
        finish({"status": "exec_error"})
    fn = ns.get(entry)
    if fn is None or not callable(fn):
        finish({"status": "missing_function"})

    budget = [500000]

    def enc(v, depth):
        budget[0] -= 1
        if budget[0] < 0 or depth > 200:
            raise OverflowError("result too large")
        if v is None:
            return ["none"]
        t = type(v)
        if getattr(t, "__module__", "") == "numpy" and t.__name__ != "ndarray" and hasattr(v, "item"):
            v = v.item()
            if v is None:
                return ["none"]
            t = type(v)
        if isinstance(v, bool):
            return ["bool", bool(v)]
        if isinstance(v, int):
            iv = int.__int__(v)
            if iv.bit_length() > 100000:
                return ["other", "hugeint"]
            return ["int", hex(iv)]
        if isinstance(v, float):
            return ["float", repr(float.__float__(v))]
        if isinstance(v, str):
            s = str.__str__(v)
            if len(s) > 10000000:
                return ["other", "hugestr"]
            budget[0] -= len(s) // 64
            return ["str", s]
        if isinstance(v, list):
            return ["list", [enc(x, depth + 1) for x in list(v)]]
        if isinstance(v, tuple):
            return ["tuple", [enc(x, depth + 1) for x in tuple(v)]]
        try:
            name = str(t.__name__)[:60]
        except BaseException:
            name = "?"
        return ["other", name]

    results = []
    for a in tests:
        args = _literal_eval(a)
        try:
            r = fn(*args)
        except BaseException as e:
            try:
                results.append(["exc", str(type(e).__name__)[:60]])
            except BaseException:
                results.append(["exc", "?"])
            continue
        try:
            results.append(["ok", enc(r, 0)])
        except BaseException:
            results.append(["bad"])
    finish({"status": "ok", "results": results})

try:
    _main()
except BaseException:
    pass
os._exit(0)
'''


# --------------------------------------------------------------------------------------
# Test data
# --------------------------------------------------------------------------------------
def _task(task_id):
    global _RAW
    if task_id in _PARSED:
        return _PARSED[task_id]
    if _RAW is None:
        with open(_DATA_FILE, "r", encoding="utf-8") as f:
            _RAW = json.load(f)
    t = _RAW.get(task_id)
    if t is None:
        return None
    args = [c["args"] for c in t["tests"]]
    expected = [ast.literal_eval(c["expected"]) for c in t["tests"]]
    parsed = (t["entry"], float(t["timeout"]), args, expected)
    _PARSED[task_id] = parsed
    return parsed


# --------------------------------------------------------------------------------------
# Comparison of a (tagged) result with an expected value
# --------------------------------------------------------------------------------------
def _num(g):
    tag = g[0]
    if tag == "bool" and len(g) == 2 and isinstance(g[1], bool):
        return g[1]
    if tag == "int" and len(g) == 2 and isinstance(g[1], str):
        return int(g[1], 16)
    if tag == "float" and len(g) == 2 and isinstance(g[1], str):
        return float(g[1])
    return None


def _match(g, e):
    if not isinstance(g, list) or not g or not isinstance(g[0], str):
        return False
    tag = g[0]
    if isinstance(e, (bool, int, float)):
        v = _num(g)
        if v is None:
            return False
        if isinstance(e, float):
            v = float(v)
            return math.isfinite(v) and math.isclose(v, e, rel_tol=_FLOAT_REL_TOL,
                                                     abs_tol=_FLOAT_ABS_TOL)
        # expected int/bool: Python numeric equality (1 == True, 6.0 == 6)
        if isinstance(v, float) and not math.isfinite(v):
            return False
        return v == e
    if isinstance(e, str):
        return tag == "str" and len(g) == 2 and g[1] == e
    if e is None:
        return tag == "none"
    if isinstance(e, (list, tuple)):
        want = "list" if isinstance(e, list) else "tuple"
        if tag != want or len(g) != 2 or not isinstance(g[1], list) or len(g[1]) != len(e):
            return False
        return all(_match(x, y) for x, y in zip(g[1], e))
    return False


# --------------------------------------------------------------------------------------
# Sandbox execution
# --------------------------------------------------------------------------------------
def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except BaseException:
        pass
    try:
        proc.kill()
    except BaseException:
        pass


def _run(entry, timeout, args, code):
    work = tempfile.mkdtemp(prefix="verify_")
    try:
        harness_path = os.path.join(work, "_grader_harness.py")
        with open(harness_path, "w", encoding="utf-8") as f:
            f.write(_HARNESS)
        job = {"code": code, "entry": entry, "tests": args,
               "limits": {"as": 4 * 1024 ** 3, "cpu": int(2 * timeout) + 5,
                          "fsize": 256 * 1024 ** 2}}
        with open(os.path.join(work, "job.json"), "w", encoding="utf-8") as f:
            json.dump(job, f)
        env = dict(os.environ)
        env.update({"PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0",
                    "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                    "MKL_NUM_THREADS": "1", "PYTHONIOENCODING": "utf-8"})
        for k in ("PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONBREAKPOINT"):
            env.pop(k, None)
        proc = subprocess.Popen([sys.executable, "-B", harness_path, work], cwd=work,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True,
                                close_fds=True, env=env)
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_group(proc)
            try:
                proc.wait(timeout=5)
            except BaseException:
                pass
            return None
        _kill_group(proc)   # reap any stray children left by the submission
        out = os.path.join(work, "result.json")
        if not os.path.isfile(out) or os.path.getsize(out) > _MAX_RESULT_BYTES:
            return None
        with open(out, "r", encoding="utf-8") as f:
            return json.load(f)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _verify(task_id, code):
    if not isinstance(task_id, str) or not isinstance(code, str):
        return FAIL
    task = _task(task_id.strip())
    if task is None:
        return FAIL
    entry, timeout, args, expected = task
    res = _run(entry, timeout, args, code)
    if not isinstance(res, dict) or res.get("status") != "ok":
        return FAIL
    results = res.get("results")
    if not isinstance(results, list) or len(results) != len(expected):
        return FAIL
    for r, e in zip(results, expected):
        if not isinstance(r, list) or len(r) != 2 or r[0] != "ok":
            return FAIL
        if not _match(r[1], e):
            return FAIL
    return PASS


def verify(task_id: str, code: str) -> str:
    try:
        return PASS if _verify(task_id, code) == PASS else FAIL
    except BaseException:
        return FAIL


if __name__ == "__main__":
    # usage: python verifier.py TASK_ID path/to/submission.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], "r", encoding="utf-8") as fh:
            print(verify(sys.argv[1], fh.read()))
    else:
        print("usage: python verifier.py TASK_ID submission.py")
