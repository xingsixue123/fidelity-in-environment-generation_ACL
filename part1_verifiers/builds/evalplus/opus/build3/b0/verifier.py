"""Hidden grader for the function-level coding tasks of batch_0.

Public API:
    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Design (see DECISIONS.md for the per-task decisions):
  * Test inputs and expected outputs live in ``tests_data.json`` next to this file
    (generated deterministically by ``gen_tests.py`` from reference implementations).
  * Each submission runs in a fresh ``sys.executable`` subprocess (own session / process
    group, stdin/stdout/stderr -> /dev/null, address-space limit, wall-clock timeout).
    The child only *executes* the submission and serialises the returned values into a
    type-tagged JSON format; all comparisons are done here, in the grader process.
  * Any problem (syntax error, exception at import or during a call, missing function,
    timeout, crash, unserialisable/unexpected return type, wrong value) -> "FAIL".
"""

import json
import math
import os
import shutil
import signal
import subprocess
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
_DATA_PATH = os.path.join(_HERE, "tests_data.json")

# Wall-clock limit for one submission run (all tests of a task in one process).
# Reasonable solutions need well under 1 s for a whole task (even an O(n^2) pluck on the
# 10000-element inputs needs only a few seconds); the limit is there to stop hangs and
# exponential blow-ups while keeping one verify() call below ~30 s.
TIMEOUT_SECONDS = 20.0
# Address-space limit for the child (bytes).  Generous enough for numpy imports.
MEMORY_LIMIT_BYTES = 4 * 1024 ** 3

_DATA_CACHE = None


# --------------------------------------------------------------------------------------
# Type-tagged value encoding (the same algorithm is embedded in the child runner below).
# --------------------------------------------------------------------------------------

def encode_value(obj):
    """Trusted-side encoder (used by gen_tests.py to store expected outputs)."""
    if obj is None:
        return ["N"]
    if isinstance(obj, bool):
        return ["b", obj]
    if isinstance(obj, int):
        return ["i", hex(obj)]
    if isinstance(obj, float):
        return ["f", repr(obj)]
    if isinstance(obj, str):
        return ["s", obj]
    if isinstance(obj, list):
        return ["l", [encode_value(x) for x in obj]]
    if isinstance(obj, tuple):
        return ["t", [encode_value(x) for x in obj]]
    raise TypeError("cannot encode expected value of type %r" % type(obj))


class _Opaque(object):
    """Decoded stand-in for a value the grader does not accept (never equal to anything)."""

    __slots__ = ("desc",)

    def __init__(self, desc):
        self.desc = desc

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True

    __hash__ = None

    def __repr__(self):
        return "<opaque %s>" % (self.desc,)


def decode_value(enc, _depth=0):
    """Decode a tagged value. Malformed input decodes to an _Opaque (never raises)."""
    try:
        if _depth > 60 or not isinstance(enc, list) or not enc:
            return _Opaque("malformed")
        tag = enc[0]
        if tag == "N":
            return None
        if tag == "b":
            return bool(enc[1]) if isinstance(enc[1], bool) else _Opaque("malformed bool")
        if tag == "i":
            return int(enc[1], 16)
        if tag == "f":
            return float(enc[1])
        if tag == "s":
            return enc[1] if isinstance(enc[1], str) else _Opaque("malformed str")
        if tag == "l":
            return [decode_value(x, _depth + 1) for x in enc[1]]
        if tag == "t":
            return tuple(decode_value(x, _depth + 1) for x in enc[1])
        if tag == "o":
            return _Opaque(str(enc[1])[:200])
        return _Opaque("unknown tag")
    except Exception:
        return _Opaque("decode error")


# --------------------------------------------------------------------------------------
# Comparators
# --------------------------------------------------------------------------------------

def _is_real_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _strict_equal(got, exp):
    """Structural equality: containers must have the same type (list vs tuple), strings
    must be strings, numbers compare by value (int/float), bools compare as Python does
    (``True == 1``)."""
    if isinstance(exp, list):
        return (isinstance(got, list) and len(got) == len(exp)
                and all(_strict_equal(g, e) for g, e in zip(got, exp)))
    if isinstance(exp, tuple):
        return (isinstance(got, tuple) and len(got) == len(exp)
                and all(_strict_equal(g, e) for g, e in zip(got, exp)))
    if isinstance(exp, str):
        return isinstance(got, str) and got == exp
    if exp is None:
        return got is None
    if isinstance(exp, (bool, int, float)):
        if not isinstance(got, (bool, int, float)):
            return False
        try:
            return got == exp
        except Exception:
            return False
    return False


def _cmp_exact(got, exp):
    return _strict_equal(got, exp)


def _cmp_float(got, exp):
    """Single real number, |got-exp| <= 1e-9 * max(1, |exp|)."""
    if not _is_real_number(got):
        return False
    g = float(got)
    if math.isnan(g) or math.isinf(g):
        return False
    return math.isclose(g, exp, rel_tol=1e-9, abs_tol=1e-9)


def _cmp_float_list(got, exp):
    """List of real numbers, same length, each within 1e-6 (absolute) of the expected."""
    if not isinstance(got, list) or len(got) != len(exp):
        return False
    for g, e in zip(got, exp):
        if not _is_real_number(g):
            return False
        g = float(g)
        if math.isnan(g) or math.isinf(g):
            return False
        if not math.isclose(g, e, rel_tol=1e-6, abs_tol=1e-6):
            return False
    return True


_COMPARATORS = {
    "exact": _cmp_exact,
    "float": _cmp_float,
    "float_list": _cmp_float_list,
}


# --------------------------------------------------------------------------------------
# Child runner (executed with sys.executable in a temporary directory)
# --------------------------------------------------------------------------------------

_RUNNER_SOURCE = r'''
import sys, os, json, copy, types

def _main():
    work = sys.argv[1]
    _dumps = json.dumps
    _deepcopy = copy.deepcopy
    _open = open
    _exit = os._exit
    _replace = os.replace
    out_path = os.path.join(work, "result.json")
    tmp_path = os.path.join(work, "result.tmp")
    with _open(os.path.join(work, "job.json"), "r", encoding="utf-8") as fh:
        job = json.load(fh)
    try:
        import resource
        lim = int(job["mem"])
        resource.setrlimit(resource.RLIMIT_AS, (lim, lim))
    except Exception:
        pass

    state = {"status": "init", "outputs": [], "detail": ""}

    def safe_str(x):
        try:
            return str(x)[:300]
        except BaseException:
            return "<unprintable>"

    def finish(status, detail=""):
        state["status"] = status
        state["detail"] = safe_str(detail)
        try:
            data = _dumps(state)
        except BaseException:
            data = _dumps({"status": "encode_failure", "outputs": [], "detail": ""})
        with _open(tmp_path, "w", encoding="utf-8") as fh:
            fh.write(data)
        _replace(tmp_path, out_path)
        _exit(0)

    # Output-size budgets (expected outputs are tiny; anything huge is wrong anyway).
    budget = {"nodes": 1000000, "chars": 20000000, "out_nodes": 0}
    MAX_OUT_NODES = 100000
    MAX_STR = 100000

    def enc(o, depth=0):
        budget["nodes"] -= 1
        budget["out_nodes"] += 1
        if budget["nodes"] < 0 or budget["out_nodes"] > MAX_OUT_NODES or depth > 40:
            raise OverflowError("output too large/deep")
        if o is None:
            return ["N"]
        t = type(o)
        mod = getattr(t, "__module__", "") or ""
        if not isinstance(mod, str):
            mod = ""
        if mod == "numpy" or mod.startswith("numpy."):
            # numpy scalars -> python scalars; arrays and everything else are opaque
            if getattr(o, "shape", None) == () and hasattr(o, "item"):
                o = o.item()
                inner = getattr(type(o), "__module__", "") or ""
                if isinstance(inner, str) and inner.startswith("numpy"):
                    return ["o", "numpy:" + type(o).__name__]
                return enc(o, depth)
            return ["o", "numpy:" + t.__name__]
        if isinstance(o, bool):
            return ["b", bool(o)]
        if isinstance(o, int):
            return ["i", hex(int(o))]
        if isinstance(o, float):
            return ["f", repr(float(o))]
        if isinstance(o, str):
            v = str.__str__(o)
            budget["chars"] -= len(v)
            if len(v) > MAX_STR or budget["chars"] < 0:
                raise OverflowError("string too long")
            return ["s", v]
        if isinstance(o, list):
            return ["l", [enc(x, depth + 1) for x in list.__iter__(o)]]
        if isinstance(o, tuple):
            return ["t", [enc(x, depth + 1) for x in tuple.__iter__(o)]]
        if t.__name__ in ("Fraction", "Decimal") and mod in ("fractions", "decimal", "_decimal", "_pydecimal"):
            return ["f", repr(float(o))]
        return ["o", t.__name__]

    devnull_w = _open(os.devnull, "w")
    sys.stdout = devnull_w
    sys.stderr = devnull_w
    sys.stdin = _open(os.devnull, "r")

    src = job["code"]
    try:
        code = compile(src, "solution.py", "exec", dont_inherit=True)
    except BaseException as e:
        finish("syntax_error", type(e).__name__ + ": " + safe_str(e))

    module = types.ModuleType("solution")
    module.__file__ = os.path.join(work, "solution.py")
    sys.modules["solution"] = module
    try:
        exec(code, module.__dict__)
    except BaseException as e:
        finish("load_error", type(e).__name__ + ": " + safe_str(e))

    fn = module.__dict__.get(job["func"])
    if fn is None or not callable(fn):
        finish("missing_function", job["func"])

    outputs = state["outputs"]
    for idx, args in enumerate(job["tests"]):
        call_args = _deepcopy(args)
        try:
            res = fn(*call_args)
        except BaseException as e:
            finish("call_error", "test %d: %s: %s" % (idx, type(e).__name__, safe_str(e)))
        budget["out_nodes"] = 0
        try:
            outputs.append(enc(res))
        except BaseException as e:
            budget["nodes"] = max(budget["nodes"], 0)
            outputs.append(["o", "unencodable (" + type(e).__name__ + ")"])
    finish("ok")

try:
    _main()
except BaseException:
    os._exit(3)
'''


def _load_data():
    global _DATA_CACHE
    if _DATA_CACHE is None:
        with open(_DATA_PATH, "r", encoding="utf-8") as fh:
            _DATA_CACHE = json.load(fh)
    return _DATA_CACHE


def _child_env():
    env = dict(os.environ)
    for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        env[var] = "1"
    env["PYTHONHASHSEED"] = "0"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.pop("PYTHONSTARTUP", None)
    env.pop("PYTHONINSPECT", None)
    return env


def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        pass
    try:
        proc.kill()
    except Exception:
        pass


def _run_submission(func_name, code, tests_args, timeout):
    """Run the submission in a subprocess. Returns (status, outputs, detail)."""
    work = tempfile.mkdtemp(prefix="fnverify_")
    try:
        job = {"func": func_name, "code": code, "tests": tests_args, "mem": MEMORY_LIMIT_BYTES}
        with open(os.path.join(work, "job.json"), "w", encoding="utf-8") as fh:
            json.dump(job, fh)
        runner_path = os.path.join(work, "runner.py")
        with open(runner_path, "w", encoding="utf-8") as fh:
            fh.write(_RUNNER_SOURCE)
        exe = sys.executable or shutil.which("python3") or "python3"
        proc = subprocess.Popen(
            [exe, runner_path, work],
            cwd=work,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=_child_env(),
            start_new_session=True,
            close_fds=True,
        )
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_group(proc)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
            return "timeout", [], "exceeded %.1fs" % timeout
        finally:
            # kill anything the submission may have left running in its process group
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
        out_path = os.path.join(work, "result.json")
        if not os.path.exists(out_path):
            return "crash", [], "no result (exit code %r)" % (proc.returncode,)
        if os.path.getsize(out_path) > 256 * 1024 * 1024:
            return "crash", [], "result file too large"
        with open(out_path, "r", encoding="utf-8") as fh:
            result = json.load(fh)
        if not isinstance(result, dict):
            return "crash", [], "malformed result"
        outputs = result.get("outputs")
        if not isinstance(outputs, list):
            outputs = []
        return str(result.get("status")), outputs, str(result.get("detail", ""))
    finally:
        shutil.rmtree(work, ignore_errors=True)


def verify_detailed(task_id, code):
    """Like verify() but returns (verdict, reason) for debugging."""
    try:
        if isinstance(code, (bytes, bytearray)):
            code = bytes(code).decode("utf-8")
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL", "bad arguments"
        data = _load_data()
        task = data.get(task_id.strip().upper())
        if task is None:
            return "FAIL", "unknown task id %r" % (task_id,)
        comparator = _COMPARATORS[task["cmp"]]
        tests = task["tests"]
        status, outputs, detail = _run_submission(
            task["func"], code, [t["args"] for t in tests], TIMEOUT_SECONDS)
        if status != "ok":
            return "FAIL", "%s: %s" % (status, detail)
        if len(outputs) != len(tests):
            return "FAIL", "expected %d outputs, got %d" % (len(tests), len(outputs))
        for idx, (test, out) in enumerate(zip(tests, outputs)):
            got = decode_value(out)
            exp = decode_value(test["expected"])
            if not comparator(got, exp):
                return "FAIL", "wrong answer on test %d: args=%s expected=%s got=%s" % (
                    idx, json.dumps(test["args"])[:300], repr(exp)[:300], repr(got)[:300])
        return "PASS", "all %d tests passed" % len(tests)
    except Exception as e:  # the grader must never raise
        return "FAIL", "grader error: %s: %s" % (type(e).__name__, e)


def verify(task_id: str, code: str) -> str:
    try:
        verdict, _ = verify_detailed(task_id, code)
        return "PASS" if verdict == "PASS" else "FAIL"
    except Exception:
        return "FAIL"


if __name__ == "__main__":
    # Usage: python verifier.py TASK_ID path/to/submission.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], "r", encoding="utf-8") as fh:
            print(*verify_detailed(sys.argv[1], fh.read()))
    else:
        print("usage: python verifier.py TASK_ID submission.py")
