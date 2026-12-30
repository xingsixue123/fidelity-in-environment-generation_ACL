"""Hidden grader for the function-level coding tasks in this batch.

    verify(task_id, code) -> "PASS" | "FAIL"

How it works
------------
* tests.json (next to this file) holds a fixed list of argument tuples per task
  (docstring examples + hand-picked edge cases + seeded random cases; produced
  by gen_tests.py, domain decisions documented in DECISIONS.md).
* Expected outputs are computed here, in the grader process, by the trusted
  reference implementations below.  They are never sent to the submission.
* The submission is executed in a separate subprocess (sys.executable) with a
  wall-clock timeout, CPU/memory/file-size rlimits, stdin/stdout/stderr bound to
  /dev/null and its own session (the whole process group is killed afterwards).
  The child calls the function on every test input and writes the results, in a
  type-tagged JSON encoding, to a file; the grader then compares them with the
  expected values using the task's comparison rule.
* verify() never raises: any internal problem yields "FAIL".
"""
import json
import math
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS_PATH = os.path.join(HERE, "tests.json")

# =====================================================================
# Reference implementations (trusted; run only in the grader process)
# =====================================================================
PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
VOWELS = set("aeiouAEIOU")


def ref_P001(paren_string):
    res, cur, depth = [], [], 0
    for c in paren_string:
        if c == " ":
            continue
        cur.append(c)
        if c == "(":
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                res.append("".join(cur))
                cur = []
    return res


def ref_P003(operations):
    bal = 0
    for op in operations:
        bal += op
        if bal < 0:
            return True
    return False


def ref_P021(numbers):
    mn, mx = min(numbers), max(numbers)
    return [(x - mn) / (mx - mn) for x in numbers]


def ref_P044(x, base):
    if x == 0:
        return "0"
    digits = []
    while x > 0:
        digits.append(str(x % base))
        x //= base
    return "".join(reversed(digits))


def ref_P045(a, h):
    return a * h / 2


def ref_P049(n, p):
    return pow(2, n, p)


def ref_P051(text):
    return "".join(c for c in text if c not in VOWELS)


def ref_P068(arr):
    best = None
    for i, v in enumerate(arr):
        if v % 2 == 0 and (best is None or v < best[0]):
            best = [v, i]
    return best if best is not None else []


def ref_P079(decimal):
    return "db" + bin(decimal)[2:] + "db"


def ref_P087(lst, x):
    out = []
    for i, row in enumerate(lst):
        for j in range(len(row) - 1, -1, -1):
            if row[j] == x:
                out.append((i, j))
    return out


def ref_P091(S):
    count = 0
    for sentence in re.split(r"[.?!]", S):
        words = sentence.split()
        if words and words[0] == "I":
            count += 1
    return count


def ref_P097(a, b):
    return (abs(a) % 10) * (abs(b) % 10)


def _signed_digit_sum(n):
    digits = [int(c) for c in str(abs(n))]
    if n < 0:
        digits[0] = -digits[0]
    return sum(digits)


def ref_P108(arr):
    return sum(1 for n in arr if _signed_digit_sum(n) > 0)


def _consonants(word):
    return sum(1 for c in word if c.isalpha() and c not in VOWELS)


def ref_P117(s, n):
    return [w for w in s.split() if _consonants(w) == n]


def ref_P122(arr, k):
    return sum(x for x in arr[:k] if abs(x) <= 99)


def ref_P129(grid, k):
    n = len(grid)
    for i in range(n):
        for j in range(n):
            if grid[i][j] == 1:
                r, c = i, j
    m = min(grid[r + dr][c + dc]
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
            if 0 <= r + dr < n and 0 <= c + dc < n)
    return [1 if i % 2 == 0 else m for i in range(k)]


def ref_P140(text):
    return re.sub(r" +", lambda mo: "-" if len(mo.group()) > 2 else "_" * len(mo.group()), text)


def ref_P142(lst):
    total = 0
    for i, x in enumerate(lst):
        if i % 3 == 0:
            total += x ** 2
        elif i % 4 == 0:
            total += x ** 3
        else:
            total += x
    return total


def ref_P148(planet1, planet2):
    if planet1 not in PLANETS or planet2 not in PLANETS:
        return ()
    i, j = sorted((PLANETS.index(planet1), PLANETS.index(planet2)))
    return PLANETS[i + 1:j]


def _is_prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    d = 3
    while d * d <= n:
        if n % d == 0:
            return False
        d += 2
    return True


def ref_P150(n, x, y):
    return x if _is_prime(n) else y


REFERENCES = {name[4:]: fn for name, fn in list(globals().items()) if name.startswith("ref_P")}

# =====================================================================
# Per-task configuration
# =====================================================================
# func:    name the submission must define
# float:   (rel_tol, abs_tol) for float-valued outputs, None -> exact compare
# timeout: wall-clock seconds for the whole submission run (load + all tests)
DEFAULT_TIMEOUT = 15.0
TASKS = {
    "P001": {"func": "separate_paren_groups"},
    "P003": {"func": "below_zero"},
    "P021": {"func": "rescale_to_unit", "float": (1e-6, 1e-6)},
    "P044": {"func": "change_base"},
    "P045": {"func": "triangle_area", "float": (1e-9, 1e-12)},
    "P049": {"func": "modp"},
    "P051": {"func": "remove_vowels"},
    "P068": {"func": "pluck"},
    "P079": {"func": "decimal_to_binary"},
    "P087": {"func": "get_row"},
    "P091": {"func": "is_bored"},
    "P097": {"func": "multiply"},
    "P108": {"func": "count_nums"},
    "P117": {"func": "select_words"},
    "P122": {"func": "add_elements"},
    "P129": {"func": "minPath"},
    "P140": {"func": "fix_spaces"},
    "P142": {"func": "sum_squares"},
    "P148": {"func": "bf"},
    "P150": {"func": "x_or_y"},
}

MEM_LIMIT = 3 * 1024 ** 3       # RLIMIT_AS for the child (bytes)
CPU_LIMIT = 25                  # RLIMIT_CPU for the child (seconds)
MAX_RESULT_BYTES = 64 * 1024 ** 2

# =====================================================================
# Child-process runner (written to a fresh temp dir for every run)
# =====================================================================
RUNNER_SRC = r'''
import sys, os, json

def _main():
    payload_path, result_path = sys.argv[1], sys.argv[2]
    with open(payload_path, "r", encoding="utf-8") as f:
        payload = json.load(f)
    _dumps, _loads, _open, _exit = json.dumps, json.loads, open, os._exit
    _isinstance, _len, _type, _repr = isinstance, len, type, repr

    try:
        import resource
        for lim, val in ((resource.RLIMIT_CORE, 0),
                         (resource.RLIMIT_AS, payload["mem"]),
                         (resource.RLIMIT_CPU, payload["cpu"]),
                         (resource.RLIMIT_FSIZE, 1 << 27)):
            try:
                soft, hard = resource.getrlimit(lim)
                if hard != resource.RLIM_INFINITY:
                    val = min(val, hard)
                resource.setrlimit(lim, (val, hard))
            except Exception:
                pass
    except Exception:
        pass
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(0)

    # Anything the submission prints goes nowhere.
    try:
        fd = os.open(os.devnull, os.O_RDWR)
        for k in (0, 1, 2):
            os.dup2(fd, k)
        sys.stdin = _open(os.devnull, "r")
        sys.stdout = _open(os.devnull, "w")
        sys.stderr = sys.stdout
    except Exception:
        pass

    out = {"load_error": None, "results": []}
    result_file = _open(result_path, "w", encoding="utf-8")   # opened before any user code runs

    def finish():
        try:
            data = _dumps(out)
        except BaseException as e:
            data = _dumps({"load_error": "could not serialise results", "results": []})
        result_file.write(data)
        result_file.flush()
        result_file.close()
        _exit(0)

    def fmt(e):
        try:
            return (_type(e).__name__ + ": " + str(e))[:300]
        except BaseException:
            return "exception"

    def enc(o, depth=0):
        if depth > 60:
            raise ValueError("result nested too deeply")
        np = sys.modules.get("numpy")
        if np is not None:
            if _isinstance(o, np.ndarray):
                return ["ndarray", enc(o.tolist(), depth + 1)]
            if _isinstance(o, np.generic):
                o = o.item()
        if o is None:
            return ["none"]
        if _isinstance(o, bool):
            return ["bool", True if o else False]
        if _isinstance(o, int):
            return ["int", int.__repr__(o)]
        if _isinstance(o, float):
            return ["float", float.__repr__(o)]
        if _isinstance(o, str):
            return ["str", str.__str__(o)]
        if _isinstance(o, list):
            return ["list", [enc(x, depth + 1) for x in list.__iter__(o)]]
        if _isinstance(o, tuple):
            return ["tuple", [enc(x, depth + 1) for x in tuple.__iter__(o)]]
        return ["other", _type(o).__name__]

    ns = {"__name__": "__submission__", "__builtins__": __builtins__,
          "__file__": payload["code_path"]}
    try:
        exec(compile(payload["code"], payload["code_path"], "exec"), ns)
    except BaseException as e:
        out["load_error"] = "program crashed while loading: " + fmt(e)
        finish()
    fn = ns.get(payload["func"])
    if not callable(fn):
        out["load_error"] = "function %s is not defined" % payload["func"]
        finish()
    for t in payload["tests"]:
        try:
            args = _loads(t)
            res = fn(*args)
            item = {"ok": True, "v": enc(res)}
        except BaseException as e:
            out["results"].append({"ok": False, "e": fmt(e)})
            break                      # the verdict is FAIL anyway
        out["results"].append(item)
    finish()

_main()
'''

# =====================================================================
# Test data / expected outputs (loaded lazily, cached, thread-safe)
# =====================================================================
_LOCK = threading.Lock()
_TESTS = None
_EXPECTED = {}


def _load_tests():
    global _TESTS
    with _LOCK:
        if _TESTS is None:
            with open(TESTS_PATH, "r", encoding="utf-8") as f:
                _TESTS = json.load(f)
        return _TESTS


def _expected(task_id):
    with _LOCK:
        if task_id in _EXPECTED:
            return _EXPECTED[task_id]
    cases = _load_tests()[task_id]
    ref = REFERENCES[task_id]
    exp = [ref(*json.loads(json.dumps(args))) for args in cases]
    with _LOCK:
        _EXPECTED[task_id] = exp
    return exp


# =====================================================================
# Comparison of a tagged child result against an expected value
# =====================================================================
def _match(exp, got, ftol):
    """exp: python value from the reference; got: tagged value from the child."""
    try:
        tag = got[0]
        if isinstance(exp, bool):
            return tag == "bool" and got[1] is exp
        if isinstance(exp, int):
            if tag == "int":
                return int(got[1]) == exp
            if tag == "float":
                v = float(got[1])
                return math.isfinite(v) and v == exp
            return False
        if isinstance(exp, float):
            if tag == "int":
                v = float(int(got[1]))
            elif tag == "float":
                v = float(got[1])
            else:
                return False
            if not math.isfinite(v):
                return False
            if ftol is None:
                return v == exp
            return math.isclose(v, exp, rel_tol=ftol[0], abs_tol=ftol[1])
        if isinstance(exp, str):
            return tag == "str" and isinstance(got[1], str) and got[1] == exp
        if isinstance(exp, (list, tuple)):
            want = "list" if isinstance(exp, list) else "tuple"
            if tag != want or not isinstance(got[1], list) or len(got[1]) != len(exp):
                return False
            return all(_match(e, g, ftol) for e, g in zip(exp, got[1]))
        return False
    except Exception:
        return False


def _describe(got):
    try:
        s = json.dumps(got)
    except Exception:
        s = "?"
    return s if len(s) <= 200 else s[:200] + "..."


# =====================================================================
# Running a submission
# =====================================================================
def _child_env():
    env = dict(os.environ)
    for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
              "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        env[k] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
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


def _run_submission(task_id, code, cases, timeout):
    """Returns (child_output_dict | None, error_message | None)."""
    with tempfile.TemporaryDirectory(prefix="verify_%s_" % task_id, ignore_cleanup_errors=True) as td:
        runner = os.path.join(td, "_runner.py")
        code_path = os.path.join(td, "submission.py")
        with open(code_path, "w", encoding="utf-8", errors="surrogatepass") as f:
            f.write(code)
        payload_path = os.path.join(td, "payload.json")
        result_path = os.path.join(td, "result.json")
        with open(runner, "w", encoding="utf-8") as f:
            f.write(RUNNER_SRC)
        payload = {"code": code, "code_path": code_path, "func": TASKS[task_id]["func"],
                   "tests": [json.dumps(a) for a in cases],
                   "mem": MEM_LIMIT, "cpu": CPU_LIMIT}
        with open(payload_path, "w", encoding="utf-8") as f:
            json.dump(payload, f)
        workdir = os.path.join(td, "work")
        os.mkdir(workdir)
        exe = sys.executable or "python3"
        proc = subprocess.Popen([exe, "-B", runner, payload_path, result_path], cwd=workdir,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, env=_child_env(),
                                start_new_session=True, close_fds=True)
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
            return None, "timeout after %.0fs" % timeout
        try:
            if os.path.getsize(result_path) > MAX_RESULT_BYTES:
                return None, "result file too large"
            with open(result_path, "r", encoding="utf-8") as f:
                return json.load(f), None
        except Exception:
            return None, "no results (process died, exit code %s)" % proc.returncode


def verify_detail(task_id, code):
    """Like verify() but returns (verdict, reason)."""
    try:
        if task_id not in TASKS:
            return "FAIL", "unknown task id"
        if not isinstance(code, str):
            return "FAIL", "code is not a string"
        cfg = TASKS[task_id]
        cases = _load_tests()[task_id]
        expected = _expected(task_id)
        out, err = _run_submission(task_id, code, cases, cfg.get("timeout", DEFAULT_TIMEOUT))
        if err:
            return "FAIL", err
        if not isinstance(out, dict):
            return "FAIL", "malformed child output"
        if out.get("load_error"):
            return "FAIL", str(out["load_error"])
        results = out.get("results")
        if not isinstance(results, list):
            return "FAIL", "malformed child output"
        ftol = cfg.get("float")
        for i, (args, exp) in enumerate(zip(cases, expected)):
            if i >= len(results):
                return "FAIL", "missing result for test %d" % i
            r = results[i]
            if not isinstance(r, dict) or not r.get("ok"):
                return "FAIL", "test %d %s raised %s" % (i, _describe(args), r.get("e") if isinstance(r, dict) else "?")
            if not _match(exp, r.get("v"), ftol):
                return "FAIL", "test %d %s: expected %r, got %s" % (
                    i, _describe(args), exp if len(repr(exp)) < 200 else "...", _describe(r.get("v")))
        if len(results) != len(cases):
            return "FAIL", "result count mismatch"
        return "PASS", "all %d tests passed" % len(cases)
    except Exception as e:  # never raise
        return "FAIL", "grader error: %s: %s" % (type(e).__name__, e)


def verify(task_id: str, code: str) -> str:
    try:
        return verify_detail(task_id, code)[0]
    except BaseException:
        return "FAIL"


if __name__ == "__main__":
    # usage: python verifier.py TASK_ID submission.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], "r", encoding="utf-8") as f:
            print(*verify_detail(sys.argv[1], f.read()))
    else:
        print("usage: python verifier.py TASK_ID submission.py")
