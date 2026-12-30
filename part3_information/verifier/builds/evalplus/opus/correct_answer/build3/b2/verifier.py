"""Hidden grader for the function-level tasks P015 ... P160.

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

Test cases and expected outputs live in tests_data/<task_id>.json (built by
tools/build_tests.py).  The submission is executed in a separate Python
process (sys.executable) with a wall-clock timeout and a memory limit; only
plain data (tagged JSON) comes back, and all comparisons are done here.
See DECISIONS.md for the per-task choices.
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
_DATA_DIR = os.path.join(_HERE, "tests_data")
_MEM_LIMIT = 4 * 1024 ** 3          # address-space limit for the submission process
_MAX_TIMEOUT = 28                   # hard cap on a single verify() run (seconds)
_MAX_RESULT_BYTES = 64 * 1024 ** 2  # larger answer files are rejected unread
_cache = {}

# --------------------------------------------------------------------------- child process
_RUNNER = r'''
import sys, os, json, ast, types, builtins

def _main():
    job_path = sys.argv[1]
    with open(job_path, "r", encoding="utf-8") as fh:
        job = json.load(fh)
    out_path = job["out"]
    _dumps = json.dumps
    _open = builtins.open

    def finish(obj):
        data = _dumps(obj, ensure_ascii=True)
        with _open(out_path, "w", encoding="ascii") as fh:
            fh.write(data)
        os._exit(0)

    try:
        all_args = [ast.literal_eval(a) for a in job["args"]]
    except Exception as ex:          # should never happen
        finish({"status": "internal", "error": repr(ex)})

    try:
        import resource
        lim = int(job.get("mem", 0))
        if lim > 0:
            resource.setrlimit(resource.RLIMIT_AS, (lim, lim))
    except Exception:
        pass
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(0)
    try:
        sys.setrecursionlimit(max(sys.getrecursionlimit(), 10000))
    except Exception:
        pass

    def safe_repr(v):
        try:
            return repr(v)[:200]
        except BaseException:
            return "<unrepresentable>"

    def enc(v, depth=0):
        if depth > 60:
            return ["other", "too-deep", ""]
        if v is None:
            return ["none"]
        if isinstance(v, bool):
            return ["bool", bool(v)]
        if isinstance(v, int):
            return ["int", hex(int(v))]
        if isinstance(v, float):
            return ["float", repr(float(v))]
        if isinstance(v, str):
            return ["str", str(v)]
        if isinstance(v, list):
            return ["list", [enc(x, depth + 1) for x in list(v)]]
        if isinstance(v, tuple):
            return ["tuple", [enc(x, depth + 1) for x in tuple(v)]]
        if isinstance(v, dict):
            return ["dict", [[enc(k, depth + 1), enc(x, depth + 1)] for k, x in list(dict.items(v))]]
        if isinstance(v, (set, frozenset)):
            return ["set", [enc(x, depth + 1) for x in list(v)]]
        t = type(v)
        if getattr(t, "__module__", "") == "numpy":
            try:
                import numpy as np
                if isinstance(v, np.generic):
                    return enc(v.item(), depth + 1)
                if isinstance(v, np.ndarray):
                    return ["other", "ndarray", safe_repr(v)]
            except BaseException:
                pass
        return ["other", getattr(t, "__name__", "?"), safe_repr(v)]

    try:
        with open(job["code_file"], "r", encoding="utf-8", errors="replace") as fh:
            src = fh.read()
        code_obj = compile(src, "<submission>", "exec")
    except BaseException as ex:
        finish({"status": "syntax_error", "error": type(ex).__name__ + ": " + safe_repr(ex)})

    mod = types.ModuleType("submission")
    mod.__dict__["__builtins__"] = builtins
    mod.__dict__["__file__"] = job["code_file"]
    sys.modules["submission"] = mod
    try:
        exec(code_obj, mod.__dict__)
    except BaseException as ex:
        finish({"status": "load_error", "error": type(ex).__name__ + ": " + safe_repr(ex)})

    func = mod.__dict__.get(job["func"])
    if func is None or not callable(func):
        finish({"status": "no_func"})

    if job.get("mode") == "soft":
        # stream one line per case; the parent forgives cases it never sees (time budget)
        fd = os.open(out_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        for i, args in enumerate(all_args):
            try:
                r = func(*args)
                try:
                    item = [i, "ok", enc(r)]
                except BaseException as ex:
                    item = [i, "ok", ["other", "unencodable", type(ex).__name__]]
            except BaseException as ex:
                item = [i, "exc", type(ex).__name__, safe_repr(ex)]
            os.write(fd, (_dumps(item, ensure_ascii=True) + "\n").encode("ascii"))
        os.close(fd)
        os._exit(0)

    results = []
    for i, args in enumerate(all_args):
        try:
            r = func(*args)
        except BaseException as ex:
            finish({"status": "exception", "index": i, "results": results,
                    "error": type(ex).__name__ + ": " + safe_repr(ex)})
        try:
            results.append(enc(r))
        except BaseException as ex:
            results.append(["other", "unencodable", type(ex).__name__])
    finish({"status": "ok", "results": results})

_main()
'''


# --------------------------------------------------------------------------- decoding / comparison
class _Other(object):
    """A returned value of a type no task expects; never equal to anything."""


class _Dict(object):
    def __init__(self, pairs):
        self.pairs = pairs


def _dec(e):
    tag = e[0]
    if tag == "none":
        return None
    if tag == "bool":
        return bool(e[1])
    if tag == "int":
        return int(e[1], 16)
    if tag == "float":
        return float(e[1])
    if tag == "str":
        if not isinstance(e[1], str):
            return _Other()
        return e[1]
    if tag == "list":
        return [_dec(x) for x in e[1]]
    if tag == "tuple":
        return tuple(_dec(x) for x in e[1])
    if tag == "dict":
        return _Dict([(_dec(k), _dec(v)) for k, v in e[1]])
    return _Other()


def _num_close(r, e):
    if type(r) not in (int, float):
        return False
    try:
        return math.isclose(r, e, rel_tol=1e-9, abs_tol=1e-9)
    except (OverflowError, TypeError, ValueError):
        return False


def _match(r, e, approx):
    te = type(e)
    if te is bool:
        return type(r) is bool and r == e
    if te is int or te is float:
        if approx:
            return _num_close(r, e)
        if te is int:
            return type(r) is int and r == e
        return type(r) is float and (r == e or (r != r and e != e))
    if te is str:
        return type(r) is str and r == e
    if e is None:
        return r is None
    if te is list or te is tuple:
        return (type(r) is te and len(r) == len(e)
                and all(_match(x, y, approx) for x, y in zip(r, e)))
    if te is dict:
        if type(r) is not _Dict or len(r.pairs) != len(e):
            return False
        used = set()
        for k, v in r.pairs:
            hit = None
            for idx, (ek, ev) in enumerate(e.items()):
                if idx not in used and type(ek) is type(k) and ek == k:
                    hit = (idx, ev)
                    break
            if hit is None or not _match(v, hit[1], approx):
                return False
            used.add(hit[0])
        return True
    return False


def _load_task(task_id):
    if task_id in _cache:
        return _cache[task_id]
    import ast
    path = os.path.join(_DATA_DIR, task_id + ".json")
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    data["expected_values"] = {name: [ast.literal_eval(x) for x in vals]
                               for name, vals in data["expected"].items()}
    data["soft_expected_values"] = {name: [ast.literal_eval(x) for x in vals]
                                    for name, vals in data.get("soft_expected", {}).items()}
    _cache[task_id] = data
    return data


# --------------------------------------------------------------------------- running
def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _run_submission(code, func, args, timeout, mode="hard"):
    """Run the submission on args in a fresh process.

    hard mode: returns the runner's result dict, or {"status": "timeout"/"crash"}.
    soft mode: runs for at most `timeout` seconds and returns {"lines": [...]} with
               whatever per-case answers were produced in that time.
    """
    tmp = tempfile.mkdtemp(prefix="vfy_")
    try:
        code_file = os.path.join(tmp, "submission_code.py")
        with open(code_file, "w", encoding="utf-8", errors="surrogatepass") as fh:
            fh.write(code)
        runner_file = os.path.join(tmp, "runner_main.py")
        with open(runner_file, "w", encoding="utf-8") as fh:
            fh.write(_RUNNER)
        out_file = os.path.join(tmp, "result.json")
        job_file = os.path.join(tmp, "job.json")
        with open(job_file, "w", encoding="utf-8") as fh:
            json.dump({"code_file": code_file, "func": func, "args": args, "mode": mode,
                       "out": out_file, "mem": _MEM_LIMIT}, fh)
        env = dict(os.environ)
        for k in ("PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONBREAKPOINT"):
            env.pop(k, None)
        env.update({"PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8",
                    "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"})
        proc = subprocess.Popen([sys.executable, runner_file, job_file], cwd=tmp, env=env,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True)
        timed_out = False
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
        _kill_group(proc)  # also reaps anything the submission may have spawned
        try:
            proc.wait(timeout=5)
        except Exception:
            pass
        if os.path.exists(out_file) and os.path.getsize(out_file) > _MAX_RESULT_BYTES:
            return {"status": "result_too_large", "lines": []}
        if mode == "soft":
            lines = []
            if os.path.exists(out_file):
                with open(out_file, "r", encoding="ascii", errors="replace") as fh:
                    for line in fh:
                        try:
                            lines.append(json.loads(line))
                        except ValueError:
                            break  # partially written last line
            return {"lines": lines}
        if timed_out:
            return {"status": "timeout"}
        if not os.path.exists(out_file):
            return {"status": "crash", "returncode": proc.returncode}
        with open(out_file, "r", encoding="ascii") as fh:
            return json.load(fh)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# exceptions on soft cases that are treated like running out of time
_RESOURCE_ERRORS = ("MemoryError", "RecursionError")


def _evaluate(task_id, code):
    data = _load_task(task_id)
    timeout = min(float(data.get("timeout", 10)), _MAX_TIMEOUT)
    res = _run_submission(code, data["func"], data["args"], timeout)
    detail = {"status": res.get("status"), "error": res.get("error")}
    if res.get("status") != "ok":
        if res.get("status") == "exception":
            detail["case"] = data["args"][res.get("index", 0)]
        return False, detail
    raw = res.get("results")
    n = len(data["args"])
    if not isinstance(raw, list) or len(raw) != n:
        detail["status"] = "bad_result_count"
        return False, detail
    got = [_dec(x) for x in raw]
    approx = data.get("compare") == "approx"
    alive = []          # interpretations consistent with every answer so far
    first_bad = {}
    for name, exp in data["expected_values"].items():
        bad = next((i for i in range(n) if not _match(got[i], exp[i], approx)), None)
        if bad is None:
            alive.append(name)
        else:
            first_bad[name] = (data["args"][bad], data["expected"][name][bad], raw[bad])
    if not alive:
        detail["status"] = "wrong_answer"
        detail["mismatch"] = first_bad
        return False, detail

    if data.get("soft_args"):
        budget = float(data.get("soft_budget", 3.0))
        sres = _run_submission(code, data["func"], data["soft_args"], budget, mode="soft")
        checked = 0
        for item in sres.get("lines", []):
            try:
                idx, kind = int(item[0]), item[1]
            except Exception:
                continue
            if not 0 <= idx < len(data["soft_args"]):
                continue
            if kind == "exc":
                if item[2] in _RESOURCE_ERRORS:
                    continue
                detail.update({"status": "soft_exception", "case": data["soft_args"][idx],
                               "error": "%s: %s" % (item[2], item[3])})
                return False, detail
            val = _dec(item[2])
            still = [nm for nm in alive if _match(val, data["soft_expected_values"][nm][idx], approx)]
            if not still:
                detail.update({"status": "soft_wrong_answer", "case": data["soft_args"][idx],
                               "got": item[2]})
                return False, detail
            alive = still
            checked += 1
        detail["soft_checked"] = checked
    detail["interpretation"] = alive[0]
    return True, detail


def verify_detailed(task_id, code):
    """Like verify() but also returns a diagnostic dict (for debugging the grader)."""
    try:
        if not isinstance(task_id, str):
            return "FAIL", {"status": "bad_task_id"}
        task_id = task_id.strip()
        if not (len(task_id) == 4 and task_id[0] == "P" and task_id[1:].isdigit()) or not os.path.exists(os.path.join(_DATA_DIR, task_id + ".json")):
            return "FAIL", {"status": "unknown_task"}
        if isinstance(code, bytes):
            code = code.decode("utf-8", errors="replace")
        if not isinstance(code, str):
            return "FAIL", {"status": "bad_code"}
        if code.startswith("\ufeff"):  # UTF-8 BOM, as Python itself accepts in files
            code = code[1:]
        ok, detail = _evaluate(task_id, code)
        return ("PASS" if ok else "FAIL"), detail
    except Exception as ex:  # the grader itself must never raise
        return "FAIL", {"status": "grader_error", "error": repr(ex)}


def verify(task_id: str, code: str) -> str:
    try:
        return verify_detailed(task_id, code)[0]
    except BaseException:
        return "FAIL"


if __name__ == "__main__":
    # usage: python verifier.py TASK_ID path/to/submission.py
    tid, path = sys.argv[1], sys.argv[2]
    with open(path, "r", encoding="utf-8") as fh:
        verdict, info = verify_detailed(tid, fh.read())
    print(verdict)
    if verdict != "PASS":
        print(info)
