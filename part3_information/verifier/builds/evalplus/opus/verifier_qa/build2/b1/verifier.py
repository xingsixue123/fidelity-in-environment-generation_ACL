"""Hidden grader for the function-level coding tasks.

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

The submitted program is run in a separate Python subprocess (sys.executable).
The child process loads the program, calls the task's function on every test
input and streams back an encoding of each return value.  All comparisons
against the expected outputs (stored in tests_data.json next to this file)
are done here, in the grader process; the child never sees expected outputs.
See DECISIONS.md for the rules applied per task.
"""
import ast
import json
import math
import os
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from fractions import Fraction

_HERE = os.path.dirname(os.path.abspath(__file__))
_DATA_FILE = os.path.join(_HERE, "tests_data.json")

# ---- limits (seconds / bytes)
START_LIMIT = 10.0       # interpreter start-up until the runner is ready
LOAD_LIMIT = 10.0        # executing the submitted program (imports, top level code)
TEST_LIMIT = 4.0         # per test input: max(4 s, 4 x reference time) == 4 s here
TOTAL_LIMIT = 25.0       # safety cap for one whole run (README: <= ~30 s per verify)
MEM_LIMIT = 4 * 1024 ** 3        # RLIMIT_AS of the child
FSIZE_LIMIT = 16 * 1024 ** 2     # RLIMIT_FSIZE of the child
CPU_LIMIT = 40                   # RLIMIT_CPU of the child (backstop)
MAX_PROTO_BYTES = 32 * 1024 ** 2  # cap on data accepted from the child

TRUNCATE_TOL = 1e-6      # P002
FIND_ZERO_TOL = 1e-4     # P032

_TASKS = None
_TASKS_LOCK = threading.Lock()


def _load_tasks():
    global _TASKS
    with _TASKS_LOCK:
        if _TASKS is None:
            with open(_DATA_FILE, "r", encoding="utf-8") as f:
                raw = json.load(f)
            tasks = {}
            for tid, entry in raw.items():
                tests = []
                for args_repr, exp_repr in entry["tests"]:
                    tests.append((args_repr, ast.literal_eval(args_repr),
                                  ast.literal_eval(exp_repr)))
                tasks[tid] = (entry["func"], tests)
            _TASKS = tasks
    return _TASKS


# =========================================================================
# Child runner (written to a fresh temp directory for every run)
# =========================================================================
_RUNNER_SRC = r'''
import sys, os
_os_write = os.write
_os_exit = os._exit


def _main():
    import json, ast, types, builtins
    cfg_path = sys.argv[1]
    with open(cfg_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    sol_path = cfg["solution"]
    with open(sol_path, "rb") as f:
        src = f.read()
    func_name = cfg["func"]
    tests = [ast.literal_eval(a) for a in cfg["tests"]]
    tmp = os.path.realpath(cfg["tmp"])
    protected = frozenset(os.path.realpath(p) for p in cfg["protected"])

    # protocol channel = original stdout; the program's own stdin/stdout/stderr
    # all go to /dev/null.
    proto = os.dup(1)
    dn = os.open(os.devnull, os.O_RDWR)
    os.dup2(dn, 0)
    os.dup2(dn, 1)
    os.dup2(dn, 2)

    def send(s):
        data = (s + "\n").encode("ascii")
        while data:
            n = _os_write(proto, data)
            data = data[n:]

    # resource limits (both soft and hard so the program cannot raise them)
    try:
        import resource
        for name, val in (("RLIMIT_AS", cfg["mem"]), ("RLIMIT_FSIZE", cfg["fsize"]),
                          ("RLIMIT_CPU", cfg["cpu"])):
            res = getattr(resource, name, None)
            if res is None:
                continue
            soft, hard = resource.getrlimit(res)
            if hard != resource.RLIM_INFINITY:
                val = min(val, hard)
            try:
                resource.setrlimit(res, (val, val))
            except (ValueError, OSError):
                pass
    except Exception:
        pass

    # keep the grader's files out of reach, block process creation, signals to
    # other processes, network access and writes outside the temp directory.
    realpath, fsdecode, join, getcwd = os.path.realpath, os.fsdecode, os.path.join, os.getcwd
    dirname = os.path.dirname
    mypid = str(os.getpid())
    sep = os.sep
    WFLAGS = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC
    DENY = frozenset(["os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.fork",
                      "os.forkpty", "subprocess.Popen", "os.kill", "os.killpg",
                      "os.pidfd_open", "os.setxattr", "os.removexattr", "os.chflags",
                      "os.lchflags", "os.chown", "os.lchown"])
    # file-system changes: allowed only when every path involved is inside tmp
    FS_ONE = frozenset(["os.remove", "os.rmdir", "shutil.rmtree", "os.truncate",
                        "os.chmod", "os.mkdir", "os.utime"])
    FS_TWO = frozenset(["os.rename", "os.link"])

    def in_tmp(path):
        if isinstance(path, int):
            return True
        try:
            return under(realpath(join(getcwd(), fsdecode(path))), tmp)
        except Exception:
            return False

    def under(p, d):
        return p == d or p.startswith(d.rstrip(sep) + sep)

    def hook(event, args):
        if event == "open":
            try:
                path = args[0]
                if path is None or isinstance(path, int):
                    return
                p = fsdecode(path)
                rp = realpath(join(getcwd(), p))
                mode = args[1] if len(args) > 1 else None
                flags = args[2] if len(args) > 2 else 0
            except Exception:
                raise PermissionError("blocked by grader")
            if not under(rp, tmp) and dirname(rp) in protected:
                raise PermissionError("blocked by grader")
            if rp.startswith("/proc/"):
                # other processes' /proc entries (e.g. the grader's memory)
                head = rp[6:].split("/", 1)[0]
                if head.isdigit() and head != mypid:
                    raise PermissionError("blocked by grader")
            writing = bool((flags or 0) & WFLAGS) or (
                isinstance(mode, str) and any(c in mode for c in "wax+"))
            if writing and not (under(rp, tmp) or rp == os.devnull):
                raise PermissionError("blocked by grader")
        elif event in DENY or event.startswith("socket."):
            raise PermissionError("blocked by grader: " + event)
        elif event in FS_ONE:
            if not (args and in_tmp(args[0])):
                raise PermissionError("blocked by grader: " + event)
        elif event in FS_TWO:
            if not (len(args) >= 2 and in_tmp(args[0]) and in_tmp(args[1])):
                raise PermissionError("blocked by grader: " + event)
        elif event == "os.symlink":
            if not (len(args) >= 2 and in_tmp(args[1])):
                raise PermissionError("blocked by grader: " + event)

    # captured builtins (the program may monkeypatch the builtins module)
    _type, _issub, _len, _ascii, _callable, _float, _int, _str, _bool, _complex = (
        type, issubclass, len, ascii, callable, float, int, str, bool, complex)
    _list, _tuple, _format, _range = list, tuple, format, range
    _float_hex = float.hex
    _int_index = int.__index__
    _str_str = str.__str__
    _c_real = complex.real.__get__
    _c_imag = complex.imag.__get__
    _modules = sys.modules
    MAX_NODES, MAX_CHARS, MAX_DEPTH = 100000, 1000000, 64
    budget = [0, 0]

    def num_q(n, d):
        return ("Q", _format(n, "x"), _format(d, "x"))

    def enc(v, depth):
        budget[0] += 1
        if budget[0] > MAX_NODES or depth > MAX_DEPTH:
            raise OverflowError("result too large")
        t = _type(v)
        if v is None:
            return ("N",)
        if t is _bool:
            return ("B", 1 if v else 0)
        if t is _int:
            s = _format(v, "x")
            budget[1] += _len(s)
            if budget[1] > MAX_CHARS:
                raise OverflowError("result too large")
            return ("I", s)
        if t is _float:
            return ("F", _float_hex(v))
        if t is _str:
            budget[1] += _len(v)
            if budget[1] > MAX_CHARS:
                raise OverflowError("result too large")
            return ("S", v)
        if t is _list or t is _tuple:
            return ("L" if t is _list else "T", [enc(x, depth + 1) for x in v])
        if t is _complex:
            return ("C", _float_hex(_c_real(v)), _float_hex(_c_imag(v)))
        np = _modules.get("numpy")
        if np is not None:
            try:
                if _issub(t, np.bool_):
                    return ("B", 1 if v else 0)
                if _issub(t, np.integer):
                    return ("I", _format(_int(v), "x"))
                if _issub(t, np.floating):
                    return ("F", _float_hex(_float(v)))
                if _issub(t, np.complexfloating):
                    c = _complex(v)
                    return ("C", _float_hex(c.real), _float_hex(c.imag))
            except OverflowError:
                raise
            except Exception:
                return ("O", "numpy")
        if _issub(t, _int):          # int subclasses (bool handled above)
            return ("I", _format(_int_index(v), "x"))
        if _issub(t, _float):
            return ("F", _float_hex(v))
        if _issub(t, _str):
            s = _str_str(v)
            budget[1] += _len(s)
            if budget[1] > MAX_CHARS:
                raise OverflowError("result too large")
            return ("S", s)
        if _issub(t, _complex):
            return ("C", _float_hex(_c_real(v)), _float_hex(_c_imag(v)))
        fr = _modules.get("fractions")
        if fr is not None and _issub(t, fr.Fraction):
            n, d = v.numerator, v.denominator
            if _type(n) is _int and _type(d) is _int and d > 0:
                return num_q(n, d)
            return ("O", "Fraction")
        dm = _modules.get("decimal")
        if dm is not None and _issub(t, dm.Decimal):
            if v.is_nan():
                return ("F", "nan")
            if v.is_infinite():
                return ("F", "-inf" if v.is_signed() else "inf")
            if abs(v.adjusted()) > 5000:
                return ("O", "Decimal")
            n, d = dm.Decimal.as_integer_ratio(v)
            return num_q(n, d)
        try:
            name = t.__module__ + "." + t.__qualname__
        except Exception:
            name = "?"
        return ("O", _str(name)[:100])

    def encode(v):
        budget[0] = budget[1] = 0
        try:
            return _ascii(enc(v, 0))
        except OverflowError:
            return _ascii(("X", "too large"))
        except RecursionError:
            return _ascii(("X", "too deep"))
        except BaseException:
            return _ascii(("X", "unencodable"))

    def exc_name(e):
        try:
            return _str(_type(e).__name__)[:80]
        except BaseException:
            return "?"

    code_obj = None
    try:
        code_obj = compile(src, sol_path, "exec", dont_inherit=True)
    except BaseException as e:
        send("R")
        send("L\tfail\tcompile:" + exc_name(e))
        return
    import random
    random.seed(0)
    mod = types.ModuleType("solution")
    mod.__file__ = sol_path
    sys.modules["solution"] = mod
    sys.argv = [sol_path]
    sys.addaudithook(hook)
    send("R")
    try:
        exec(code_obj, mod.__dict__)
    except SystemExit as e:
        if e.code is not None and e.code != 0:
            send("L\tfail\tSystemExit")
            return
    except BaseException as e:
        send("L\tfail\tload:" + exc_name(e))
        return
    try:
        fn = mod.__dict__.get(func_name)
        ok = fn is not None and _callable(fn)
    except BaseException:
        ok = False
    if not ok:
        send("L\tfail\tmissing function")
        return
    np = _modules.get("numpy")
    if np is not None:
        try:
            np.random.seed(0)
        except BaseException:
            pass
    send("L\tok")
    for i in _range(_len(tests)):
        args = tests[i]
        try:
            res = fn(*args)
        except BaseException as e:
            send("T\t%d\texc\t%s" % (i, exc_name(e)))
            return
        send("T\t%d\tok\t%s" % (i, encode(res)))
    send("D")


try:
    _main()
finally:
    _os_exit(0)
'''


# =========================================================================
# comparison of decoded results with expected values
# =========================================================================
_NUM_TAGS = ("B", "I", "F", "Q", "C")


def _to_number(enc):
    tag = enc[0]
    if tag == "B":
        return bool(enc[1])
    if tag == "I":
        return int(enc[1], 16)
    if tag == "F":
        return float.fromhex(enc[1])
    if tag == "Q":
        d = int(enc[2], 16)
        if d <= 0:
            raise ValueError
        return Fraction(int(enc[1], 16), d)
    if tag == "C":
        return complex(float.fromhex(enc[1]), float.fromhex(enc[2]))
    raise ValueError


def _match(exp, enc):
    """Expected value vs encoded result.  Scalars: plain Python ==.
    Containers: exact type (list / tuple) and element-wise match."""
    if not isinstance(enc, tuple) or not enc:
        return False
    tag = enc[0]
    if exp is None:
        return tag == "N"
    te = type(exp)
    if te in (bool, int, float):
        if tag not in _NUM_TAGS:
            return False
        try:
            return bool(exp == _to_number(enc))
        except Exception:
            return False
    if te is str:
        return tag == "S" and len(enc) == 2 and enc[1] == exp
    if te in (list, tuple):
        want = "L" if te is list else "T"
        if tag != want or len(enc) != 2 or not isinstance(enc[1], list):
            return False
        items = enc[1]
        if len(items) != len(exp):
            return False
        return all(_match(e, g) for e, g in zip(exp, items))
    return False


def _real_value(enc):
    """Finite-or-not real number from an encoded scalar, or None."""
    if not isinstance(enc, tuple) or not enc or enc[0] not in ("B", "I", "F", "Q"):
        return None
    try:
        return _to_number(enc)
    except Exception:
        return None


def _stub_poly(xs, x):
    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])


def _check(task_id, args, exp, enc):
    if task_id == "P002":
        g = _real_value(enc)
        if g is None:
            return False
        try:
            return bool(abs(g - exp) <= TRUNCATE_TOL)
        except Exception:
            return False
    if task_id == "P032":
        g = _real_value(enc)
        if g is None:
            return False
        try:
            x = float(g)
            if not math.isfinite(x):
                return False
            r = _stub_poly(args[0], x)
            return bool(abs(r) <= FIND_ZERO_TOL)
        except Exception:
            return False
    return _match(exp, enc)


# =========================================================================
# running a submission
# =========================================================================
def _child_env(tmp):
    keep = {"PYTHONPATH", "PYTHONHOME", "PYTHONUSERBASE", "PYTHONPLATLIBDIR"}
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("PYTHON") or k in keep}
    env.update({
        "PYTHONHASHSEED": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONUTF8": "1",
        "PYTHONBREAKPOINT": "0",
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
        "TMPDIR": tmp, "TEMP": tmp, "TMP": tmp,
    })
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
    try:
        if proc.stdout is not None:
            proc.stdout.close()
    except Exception:
        pass


def _run(task_id, code):
    """Returns (verdict, reason)."""
    tasks = _load_tasks()
    if not isinstance(task_id, str) or task_id not in tasks:
        return "FAIL", "unknown task id"
    if not isinstance(code, str):
        return "FAIL", "code is not a string"
    try:
        code_bytes = code.encode("utf-8")
    except UnicodeEncodeError:
        return "FAIL", "code is not encodable as UTF-8"
    func, tests = tasks[task_id]

    tmp = None
    proc = None
    try:
        tmp = os.path.realpath(tempfile.mkdtemp(prefix="hgrade_"))
        runner = os.path.join(tmp, "runner.py")
        sol = os.path.join(tmp, "solution.py")
        cfg = os.path.join(tmp, "config.json")
        with open(runner, "w", encoding="utf-8") as f:
            f.write(_RUNNER_SRC)
        with open(sol, "wb") as f:
            f.write(code_bytes)
        with open(cfg, "w", encoding="utf-8") as f:
            json.dump({"solution": sol, "func": func, "tmp": tmp,
                       "tests": [a for a, _, _ in tests],
                       "protected": [_HERE],
                       "mem": MEM_LIMIT, "fsize": FSIZE_LIMIT, "cpu": CPU_LIMIT}, f)
        exe = sys.executable or "python3"
        t0 = time.monotonic()
        proc = subprocess.Popen([exe, "-B", runner, cfg], cwd=tmp,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, env=_child_env(tmp),
                                close_fds=True, start_new_session=True)
        fd = proc.stdout.fileno()
        poller = select.poll()
        poller.register(fd, select.POLLIN | select.POLLHUP | select.POLLERR)
        hard_deadline = t0 + TOTAL_LIMIT
        deadline = t0 + START_LIMIT
        phase = "start"
        nxt = 0
        buf = b""
        total = 0
        while True:
            now = time.monotonic()
            limit = min(deadline, hard_deadline)
            if now >= limit:
                if limit == hard_deadline and deadline > hard_deadline:
                    return "FAIL", "total time limit exceeded"
                if phase == "tests":
                    return "FAIL", "timeout on test %d" % nxt
                return "FAIL", "timeout in phase " + phase
            if not poller.poll(max(1, int(math.ceil((limit - now) * 1000)))):
                continue
            chunk = os.read(fd, 1 << 16)
            now = time.monotonic()
            if not chunk:
                return "FAIL", "child exited unexpectedly (phase %s, test %d)" % (phase, nxt)
            total += len(chunk)
            if total > MAX_PROTO_BYTES:
                return "FAIL", "too much output"
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                try:
                    parts = line.decode("ascii").split("\t", 3)
                except UnicodeDecodeError:
                    return "FAIL", "protocol error"
                kind = parts[0]
                if kind == "R" and phase == "start":
                    phase = "load"
                    deadline = now + LOAD_LIMIT
                elif kind == "L" and phase == "load":
                    if len(parts) >= 2 and parts[1] == "ok":
                        phase = "tests"
                        deadline = now + TEST_LIMIT
                    else:
                        return "FAIL", "load failed: " + "/".join(parts[1:])
                elif kind == "T" and phase == "tests" and len(parts) == 4:
                    if parts[1] != str(nxt):
                        return "FAIL", "protocol error (test index)"
                    if parts[2] != "ok":
                        return "FAIL", "test %d raised %s" % (nxt, parts[3])
                    try:
                        enc = ast.literal_eval(parts[3])
                    except Exception:
                        return "FAIL", "protocol error (payload)"
                    _, args, exp = tests[nxt]
                    if not _check(task_id, args, exp, enc):
                        return "FAIL", "wrong answer on test %d: args=%s got=%s" % (
                            nxt, tests[nxt][0][:200], parts[3][:200])
                    nxt += 1
                    deadline = now + TEST_LIMIT
                elif kind == "D" and phase == "tests":
                    if nxt == len(tests):
                        return "PASS", "all %d tests passed" % nxt
                    return "FAIL", "protocol error (missing results)"
                else:
                    return "FAIL", "protocol error"
    except Exception as e:  # never raise
        return "FAIL", "grader error: %r" % (e,)
    finally:
        _kill(proc)
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def verify(task_id: str, code: str) -> str:
    try:
        verdict, _ = _run(task_id, code)
        return "PASS" if verdict == "PASS" else "FAIL"
    except Exception:
        return "FAIL"


def verify_verbose(task_id, code):
    """(verdict, reason) - for debugging the grader."""
    try:
        return _run(task_id, code)
    except Exception as e:
        return "FAIL", "grader error: %r" % (e,)


if __name__ == "__main__":
    # usage: python verifier.py TASK_ID solution.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], "r", encoding="utf-8") as fh:
            print(*verify_verbose(sys.argv[1], fh.read()))
