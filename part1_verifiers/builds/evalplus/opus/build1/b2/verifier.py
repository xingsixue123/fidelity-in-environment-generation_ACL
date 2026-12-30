"""Hidden grader for the function-level coding tasks of batch spec_L0_b2.

Public API
----------
    verify(task_id: str, code: str) -> "PASS" | "FAIL"

How it works
------------
* The test inputs and the expected outputs for every task live in
  ``tests_data.json`` next to this file.  That file is produced by
  ``build_tests.py`` (reference implementations + deterministic input
  generators); the per-task decisions are documented in ``DECISIONS.md``.
* The submitted program is NEVER executed in this process.  It is written to a
  fresh temporary directory together with a small harness script and run in a
  separate ``sys.executable`` subprocess (own session / process group, stdin
  closed, stdout/stderr discarded, memory/CPU/file-size rlimits, wall-clock
  timeout, whole process group killed afterwards).
* The harness executes the program once (with ``__name__`` != "__main__"),
  looks up the required function, calls it on every test input (fresh argument
  objects for every call) and writes a type-tagged JSON encoding of each return
  value (or of the exception raised) to a result file.
* This process reads the result file with ``json`` only (never pickle / eval)
  and compares every encoded result with the encoded expected value.
  Everything must match for "PASS".  Any problem at all (syntax error, missing
  function, exception, wrong value or type, timeout, crash, malformed result,
  internal grader error) gives "FAIL".  ``verify`` never raises.
"""

import json
import math
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading

_HERE = os.path.dirname(os.path.abspath(__file__))
_DATA_FILE = os.path.join(_HERE, "tests_data.json")

# ---------------------------------------------------------------------------
# Per-task configuration
#   func     : name of the function the submission must define
#   cmp      : "exact"   -> type-tagged structural equality
#              "numeric" -> result must be an int/float (not bool) and
#                           math.isclose(result, expected, rel 1e-9, abs 1e-9)
#   timeout  : wall-clock seconds for the whole subprocess (all tests)
# ---------------------------------------------------------------------------
TASKS = {
    "P015": {"func": "string_sequence", "cmp": "exact", "timeout": 10},
    "P019": {"func": "sort_numbers", "cmp": "exact", "timeout": 10},
    "P028": {"func": "concatenate", "cmp": "exact", "timeout": 10},
    "P035": {"func": "max_element", "cmp": "exact", "timeout": 10},
    "P043": {"func": "pairs_sum_to_zero", "cmp": "exact", "timeout": 10},
    "P047": {"func": "median", "cmp": "numeric", "timeout": 10},
    "P053": {"func": "add", "cmp": "exact", "timeout": 10},
    "P055": {"func": "fib", "cmp": "exact", "timeout": 20},
    "P064": {"func": "vowels_count", "cmp": "exact", "timeout": 10},
    "P075": {"func": "is_multiply_prime", "cmp": "exact", "timeout": 20},
    "P077": {"func": "iscube", "cmp": "exact", "timeout": 20},
    "P095": {"func": "check_dict_case", "cmp": "exact", "timeout": 10},
    "P107": {"func": "even_odd_palindrome", "cmp": "exact", "timeout": 15},
    "P111": {"func": "histogram", "cmp": "exact", "timeout": 10},
    "P116": {"func": "sort_array", "cmp": "exact", "timeout": 10},
    "P121": {"func": "solution", "cmp": "exact", "timeout": 10},
    "P125": {"func": "split_words", "cmp": "exact", "timeout": 10},
    "P131": {"func": "digits", "cmp": "exact", "timeout": 10},
    "P132": {"func": "is_nested", "cmp": "exact", "timeout": 15},
    "P160": {"func": "do_algebra", "cmp": "exact", "timeout": 10},
}

_MAX_RESULT_BYTES = 64 * 1024 * 1024  # result files larger than this -> FAIL

# ---------------------------------------------------------------------------
# Value encoder.  The same source is used inside the sandbox (to encode the
# submission's return values) and by build_tests.py (to encode the expected
# values), so both sides are encoded identically.
#   None -> ["none"]          bool -> ["bool", b]       int -> ["int", hex]
#   float -> ["float", repr]  str -> ["str", s]          complex -> ["complex", repr]
#   list/tuple -> ["list"/"tuple", [items]]
#   dict -> ["dict", [[k, v], ...]] with pairs sorted canonically
#   set/frozenset -> ["set", [items sorted canonically]]
#   numpy scalars are converted with .item() first; anything else -> ["other", typename]
# ---------------------------------------------------------------------------
_ENCODER_SRC = r'''
import sys as _enc_sys
import json as _enc_json

class _EncTooLarge(Exception):
    pass

_ENC_MAX_NODES = 2000000
_ENC_MAX_DEPTH = 200
_ENC_MAX_STR = 20000000
_ENC_MAX_INT_BITS = 8000000

def _enc_key(e, _dumps=_enc_json.dumps):
    return _dumps(e, sort_keys=True)

def _enc_value(x, depth, budget):
    budget[0] -= 1
    if budget[0] < 0 or depth > _ENC_MAX_DEPTH:
        raise _EncTooLarge()
    np = _enc_sys.modules.get("numpy")
    if np is not None:
        try:
            if isinstance(x, np.generic):
                x = x.item()
        except _EncTooLarge:
            raise
        except Exception:
            return ["other", "numpy"]
    if x is None:
        return ["none"]
    if isinstance(x, bool):
        return ["bool", bool(x)]
    if isinstance(x, int):
        v = int.__index__(x)
        if v.bit_length() > _ENC_MAX_INT_BITS:
            raise _EncTooLarge()
        return ["int", hex(v)]
    if isinstance(x, float):
        return ["float", float.__repr__(float.__float__(x))]
    if isinstance(x, complex):
        return ["complex", complex.__repr__(complex(x))]
    if isinstance(x, str):
        s = str.__str__(x)
        if len(s) > _ENC_MAX_STR:
            raise _EncTooLarge()
        return ["str", s]
    if isinstance(x, (bytes, bytearray)):
        return ["bytes", bytes(x).hex()]
    if isinstance(x, tuple):
        return ["tuple", [_enc_value(i, depth + 1, budget) for i in tuple.__iter__(x)]]
    if isinstance(x, list):
        return ["list", [_enc_value(i, depth + 1, budget) for i in list.__iter__(x)]]
    if isinstance(x, dict):
        pairs = [[_enc_value(k, depth + 1, budget), _enc_value(v, depth + 1, budget)]
                 for k, v in dict.items(x)]
        pairs.sort(key=lambda p: _enc_key(p[0]))
        return ["dict", pairs]
    if isinstance(x, (set, frozenset)):
        items = [_enc_value(i, depth + 1, budget) for i in x]
        items.sort(key=_enc_key)
        return ["set", items]
    return ["other", type(x).__name__]

def encode_value(x):
    """Encode a Python value into the canonical, type-tagged JSON structure."""
    try:
        return _enc_value(x, 0, [_ENC_MAX_NODES])
    except _EncTooLarge:
        return ["toolarge"]
    except RecursionError:
        return ["toolarge"]
    except Exception as e:
        return ["encerror", type(e).__name__]
'''

# ---------------------------------------------------------------------------
# Harness executed inside the sandbox subprocess.
#   argv: code_path tests_path out_path func_name mem_bytes cpu_seconds
# ---------------------------------------------------------------------------
_HARNESS_MAIN_SRC = r'''
import os as _h_os
import ast as _h_ast

def _h_main():
    argv = list(_enc_sys.argv)
    code_path, tests_path, out_path, func_name = argv[1:5]
    mem_bytes, cpu_seconds = int(argv[5]), int(argv[6])
    _write = _h_os.write
    _open = _h_os.open
    _close = _h_os.close
    _exit = _h_os._exit
    _dumps = _enc_json.dumps

    def emit(obj):
        data = _dumps(obj, ensure_ascii=True).encode("ascii")
        tmp = out_path + ".part"
        fd = _open(tmp, _h_os.O_WRONLY | _h_os.O_CREAT | _h_os.O_TRUNC, 0o600)
        view = memoryview(data)
        while len(view):
            n = _write(fd, view)
            view = view[n:]
        _close(fd)
        _h_os.replace(tmp, out_path)

    try:
        import resource
        for lim, val in ((resource.RLIMIT_AS, mem_bytes),
                         (resource.RLIMIT_CPU, cpu_seconds),
                         (resource.RLIMIT_FSIZE, 256 * 1024 * 1024),
                         (resource.RLIMIT_CORE, 0)):
            try:
                soft, hard = resource.getrlimit(lim)
                if hard != resource.RLIM_INFINITY and hard < val:
                    val = hard
                resource.setrlimit(lim, (val, hard))
            except Exception:
                pass
    except Exception:
        pass

    with open(tests_path, "r", encoding="utf-8") as f:
        raw_tests = _enc_json.load(f)
    all_args = [_h_ast.literal_eval(s) for s in raw_tests]
    with open(code_path, "r", encoding="utf-8") as f:
        src = f.read()

    # Silence the submission: stdin/stdout/stderr -> /dev/null.
    try:
        _enc_sys.stdout.flush()
        _enc_sys.stderr.flush()
    except Exception:
        pass
    dn = _h_os.open(_h_os.devnull, _h_os.O_RDWR)
    for fd in (0, 1, 2):
        try:
            _h_os.dup2(dn, fd)
        except Exception:
            pass
    _enc_sys.argv = [code_path]

    g = {"__name__": "__submission__", "__file__": code_path,
         "__builtins__": __builtins__}
    try:
        code_obj = compile(src, code_path, "exec")
        exec(code_obj, g)
    except BaseException as e:
        emit({"status": "load_error", "error": type(e).__name__})
        _exit(0)
    fn = g.get(func_name)
    if not callable(fn):
        emit({"status": "missing_function"})
        _exit(0)

    results = []
    for args in all_args:
        try:
            r = fn(*args)
        except BaseException as e:
            try:
                name = type(e).__name__
            except BaseException:
                name = "?"
            results.append(["exc", str(name)])
            continue
        results.append(["ok", encode_value(r)])
    emit({"status": "ok", "results": results})
    _exit(0)

try:
    _h_main()
except BaseException:
    pass
_h_os._exit(3)
'''

HARNESS_SRC = _ENCODER_SRC + _HARNESS_MAIN_SRC

# Make encode_value available in this module (used by build_tests.py).
_enc_ns = {}
exec(compile(_ENCODER_SRC, "<encoder>", "exec"), _enc_ns)
encode_value = _enc_ns["encode_value"]

# ---------------------------------------------------------------------------
# Test data
# ---------------------------------------------------------------------------
_DATA = None
_DATA_LOCK = threading.Lock()


def _load_data():
    global _DATA
    if _DATA is None:
        with _DATA_LOCK:
            if _DATA is None:
                with open(_DATA_FILE, "r", encoding="utf-8") as f:
                    _DATA = json.load(f)
    return _DATA


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------
def _as_number(enc):
    """Decode an encoded int/float (not bool) to a Python number, else None."""
    if not isinstance(enc, list) or len(enc) != 2:
        return None
    tag, val = enc
    if not isinstance(val, str):
        return None
    try:
        if tag == "int":
            return int(val, 16)
        if tag == "float":
            return float(val)
    except Exception:
        return None
    return None


def _match(cmp_mode, got, expected):
    if cmp_mode == "numeric":
        g = _as_number(got)
        e = _as_number(expected)
        if g is None or e is None:
            return False
        try:
            gf = float(g)
            ef = float(e)
        except (OverflowError, ValueError):
            return g == e
        if math.isnan(gf) or math.isnan(ef):
            return False
        return math.isclose(gf, ef, rel_tol=1e-9, abs_tol=1e-9)
    return got == expected


# ---------------------------------------------------------------------------
# Sandbox execution
# ---------------------------------------------------------------------------
def _child_env():
    env = dict(os.environ)
    for k in ("PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONBREAKPOINT", "PYTHONWARNINGS"):
        env.pop(k, None)
    env.update({
        "PYTHONHASHSEED": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONUTF8": "1",
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
        "VECLIB_MAXIMUM_THREADS": "1",
    })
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


def _run_sandbox(code, func_name, args_reprs, timeout):
    """Run the submission on all inputs.

    Returns (info, results): info is a short status string, results is the
    list decoded from the result file (or None)."""
    tmpdir = tempfile.mkdtemp(prefix="grader_")
    try:
        code_path = os.path.join(tmpdir, "submission.py")
        tests_path = os.path.join(tmpdir, "_grader_inputs.json")
        out_path = os.path.join(tmpdir, "_grader_results.json")
        harness_path = os.path.join(tmpdir, "_grader_harness.py")
        with open(code_path, "w", encoding="utf-8", errors="surrogatepass") as f:
            f.write(code)
        with open(tests_path, "w", encoding="utf-8") as f:
            json.dump(args_reprs, f)
        with open(harness_path, "w", encoding="utf-8") as f:
            f.write(HARNESS_SRC)

        exe = sys.executable or shutil.which("python3") or "python3"
        cmd = [exe, "-B", harness_path, code_path, tests_path, out_path,
               func_name, str(4 * 1024 ** 3), str(int(timeout) + 5)]
        proc = subprocess.Popen(
            cmd, cwd=tmpdir, env=_child_env(),
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, start_new_session=True,
            close_fds=True)
        timed_out = False
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            _kill_group(proc)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
        if timed_out:
            return "timeout", None
        if not os.path.isfile(out_path):
            return "no_result(rc=%s)" % (proc.returncode,), None
        if os.path.getsize(out_path) > _MAX_RESULT_BYTES:
            return "result_too_large", None
        with open(out_path, "r", encoding="ascii") as f:
            payload = json.load(f)
        if not isinstance(payload, dict):
            return "bad_result", None
        status = payload.get("status")
        if status != "ok":
            return str(status), None
        results = payload.get("results")
        if not isinstance(results, list):
            return "bad_result", None
        return "ok", results
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def verify_detail(task_id, code):
    """Like verify() but returns (verdict, explanation) for debugging."""
    try:
        if not isinstance(task_id, str) or task_id not in TASKS:
            return "FAIL", "unknown task id"
        if isinstance(code, (bytes, bytearray)):
            code = bytes(code).decode("utf-8", errors="replace")
        if not isinstance(code, str):
            return "FAIL", "code is not a string"
        cfg = TASKS[task_id]
        data = _load_data()[task_id]
        tests = data["tests"]
        args_reprs = [t["args"] for t in tests]
        info, results = _run_sandbox(code, cfg["func"], args_reprs, cfg["timeout"])
        if info != "ok":
            return "FAIL", info
        if len(results) != len(tests):
            return "FAIL", "wrong number of results"
        for i, (t, r) in enumerate(zip(tests, results)):
            if not isinstance(r, list) or len(r) != 2:
                return "FAIL", "malformed result #%d" % i
            kind, val = r
            if kind != "ok":
                return "FAIL", "test #%d args=%s raised %s" % (i, t["args"][:200], val)
            if not _match(cfg["cmp"], val, t["expected"]):
                return "FAIL", "test #%d args=%s expected=%s got=%s" % (
                    i, t["args"][:200], json.dumps(t["expected"])[:200], json.dumps(val)[:200])
        return "PASS", "all %d tests passed" % len(tests)
    except Exception as e:  # the grader must never raise
        try:
            return "FAIL", "grader error: %r" % (e,)
        except Exception:
            return "FAIL", "grader error"


def verify(task_id: str, code: str) -> str:
    """Return "PASS" if `code` correctly implements task `task_id`, else "FAIL"."""
    try:
        verdict, _ = verify_detail(task_id, code)
        return "PASS" if verdict == "PASS" else "FAIL"
    except BaseException:
        return "FAIL"


if __name__ == "__main__":  # small CLI: python verifier.py P015 solution.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], "r", encoding="utf-8") as fh:
            print(*verify_detail(sys.argv[1], fh.read()))
    else:
        print("usage: python verifier.py TASK_ID FILE")
