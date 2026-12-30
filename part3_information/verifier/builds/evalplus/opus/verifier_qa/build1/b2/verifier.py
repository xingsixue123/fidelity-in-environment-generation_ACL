"""Hidden grader for the function-level coding tasks of this batch.

Public entry point:

    verify(task_id: str, code: str) -> "PASS" | "FAIL"

How a submission is graded
--------------------------
* The test inputs (and expected outputs) live in ``verifier_tests.json`` next to
  this file.  The file is produced by ``tools/gen_tests.py`` (seeded,
  reproducible) from the reference implementations in that script.
* The submission is written to a fresh temporary directory and executed by a
  small harness in a *separate* ``sys.executable`` process.  The child gets only
  the inputs; expected outputs never leave this process.
* The harness imports the code exactly as submitted (module name ``solution``,
  so ``if __name__ == "__main__":`` blocks do not run), looks up the entry point
  and calls it once per input (fresh copy of the arguments each time).  Each
  return value is converted to a restricted, tagged JSON encoding (builtin
  scalars/containers only; numpy scalars and builtin-subclass values such as
  ``Counter`` or ``namedtuple`` are converted to their plain builtin value; any
  other object is rejected) and sent over a private pipe -- stdout/stderr of the
  child go to /dev/null, so prints cannot interfere.
* This process compares every result as soon as it arrives with plain Python
  ``==`` semantics (plus an absolute tolerance of 1e-6 where the expected value
  is a float) and stops at the first mismatch, exception, or timeout.
* Time limits: 4 s per input (measured from the previous result), 10 s for
  interpreter start-up + module import, and 25 s for the whole child run.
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
import threading
import time
from decimal import Decimal
from fractions import Fraction

_HERE = os.path.dirname(os.path.abspath(__file__))
_DATA_FILE = os.path.join(_HERE, "verifier_tests.json")

PER_TEST_TIMEOUT = 4.0      # seconds per input
STARTUP_TIMEOUT = 10.0      # interpreter start + submission import
TOTAL_TIMEOUT = 25.0        # whole child run
FLOAT_TOL = 1e-6            # absolute tolerance when the expected value is a float
MAX_LINE_BYTES = 64 << 20   # cap on one encoded result

# Entry-point name of every task (also stored in the data file).
ENTRY_POINTS = {
    "P015": "string_sequence",
    "P019": "sort_numbers",
    "P028": "concatenate",
    "P035": "max_element",
    "P043": "pairs_sum_to_zero",
    "P047": "median",
    "P053": "add",
    "P055": "fib",
    "P064": "vowels_count",
    "P075": "is_multiply_prime",
    "P077": "iscube",
    "P095": "check_dict_case",
    "P107": "even_odd_palindrome",
    "P111": "histogram",
    "P116": "sort_array",
    "P121": "solution",
    "P125": "split_words",
    "P131": "digits",
    "P132": "is_nested",
    "P160": "do_algebra",
}


# --------------------------------------------------------------------------
# Tagged value codec (shared by the data file and the child -> parent channel)
#   ["N"] None | ["B",0/1] bool | ["I",hex] int | ["F",float.hex] float
#   ["S",str] | ["L",[..]] list | ["T",[..]] tuple | ["D",[[k,v],..]] dict
#   ["C",re.hex,im.hex] complex | ["Q",num_hex,den_hex] Fraction | ["Z",str] Decimal
# --------------------------------------------------------------------------

def encode_value(v, _depth=0):
    """Encode a trusted value built from builtin types (used by the generator)."""
    if _depth > 500:
        raise ValueError("value nested too deeply")
    t = type(v)
    if v is None:
        return ["N"]
    if t is bool:
        return ["B", 1 if v else 0]
    if t is int:
        return ["I", format(v, "x")]
    if t is float:
        return ["F", v.hex()]
    if t is str:
        return ["S", v]
    if t is list:
        return ["L", [encode_value(x, _depth + 1) for x in v]]
    if t is tuple:
        return ["T", [encode_value(x, _depth + 1) for x in v]]
    if t is dict:
        return ["D", [[encode_value(k, _depth + 1), encode_value(x, _depth + 1)]
                      for k, x in v.items()]]
    if t is complex:
        return ["C", v.real.hex(), v.imag.hex()]
    if t is Fraction:
        return ["Q", format(v.numerator, "x"), format(v.denominator, "x")]
    if t is Decimal:
        return ["Z", str(v)]
    raise TypeError("cannot encode %r" % (t,))


def decode_value(e, _depth=0):
    """Strictly decode a tagged value; raises ValueError/TypeError on malformed data."""
    if _depth > 500:
        raise ValueError("value nested too deeply")
    if type(e) is not list or not e or type(e[0]) is not str:
        raise ValueError("malformed value")
    tag = e[0]
    n = len(e)
    if tag == "N" and n == 1:
        return None
    if tag == "B" and n == 2 and type(e[1]) is int and e[1] in (0, 1):
        return bool(e[1])
    if tag == "I" and n == 2 and type(e[1]) is str:
        return _parse_hex_int(e[1])
    if tag == "F" and n == 2 and type(e[1]) is str:
        return float.fromhex(e[1])
    if tag == "S" and n == 2 and type(e[1]) is str:
        return e[1]
    if tag in ("L", "T") and n == 2 and type(e[1]) is list:
        items = [decode_value(x, _depth + 1) for x in e[1]]
        return items if tag == "L" else tuple(items)
    if tag == "D" and n == 2 and type(e[1]) is list:
        out = {}
        for pair in e[1]:
            if type(pair) is not list or len(pair) != 2:
                raise ValueError("malformed dict item")
            out[decode_value(pair[0], _depth + 1)] = decode_value(pair[1], _depth + 1)
        return out
    if tag == "C" and n == 3 and type(e[1]) is str and type(e[2]) is str:
        return complex(float.fromhex(e[1]), float.fromhex(e[2]))
    if tag == "Q" and n == 3 and type(e[1]) is str and type(e[2]) is str:
        den = _parse_hex_int(e[2])
        if den <= 0:
            raise ValueError("bad fraction")
        return Fraction(_parse_hex_int(e[1]), den)
    if tag == "Z" and n == 2 and type(e[1]) is str and len(e[1]) < 100000:
        return Decimal(e[1])
    raise ValueError("malformed value")


def _parse_hex_int(s):
    body = s[1:] if s.startswith("-") else s
    if not body or any(c not in "0123456789abcdef" for c in body):
        raise ValueError("bad int")
    return int(s, 16)


# --------------------------------------------------------------------------
# Output comparison: plain ``==`` semantics, plus |diff| <= 1e-6 where the
# expected value is a float.  ``got`` is always a decoded value made only of
# builtin / stdlib types, so ``==`` cannot run submission code.
# --------------------------------------------------------------------------

def _match(exp, got):
    te = type(exp)
    if te is float:
        try:
            if exp == got:
                return True
        except Exception:
            return False
        if type(got) in (bool, int, float, Fraction, complex):
            try:
                return abs(exp - got) <= FLOAT_TOL
            except Exception:
                return False
        if type(got) is Decimal:
            try:
                return abs(exp - float(got)) <= FLOAT_TOL
            except Exception:
                return False
        return False
    if te is list or te is tuple:
        if type(got) is not te or len(got) != len(exp):
            return False
        return all(_match(a, b) for a, b in zip(exp, got))
    if te is dict:
        if type(got) is not dict or len(got) != len(exp):
            return False
        try:
            for k, v in exp.items():
                if k not in got:
                    return False
                if not _match(v, got[k]):
                    return False
        except Exception:
            return False
        return True
    try:
        return bool(exp == got)
    except Exception:
        return False


# --------------------------------------------------------------------------
# Test data
# --------------------------------------------------------------------------

def _ref_string_sequence(n):
    return " ".join(str(i) for i in range(n + 1))


# Tasks whose expected outputs are recomputed here instead of being stored
# (P015 outputs reach ~7 MB for n = 10**6).
_COMPUTED_EXPECTED = {
    "P015": lambda args: _ref_string_sequence(*args),
}

_cache = {}
_cache_lock = threading.Lock()


def _load_task(task_id):
    with _cache_lock:
        if "__all__" not in _cache:
            with open(_DATA_FILE, "r", encoding="utf-8") as f:
                _cache["__all__"] = json.load(f)
        if task_id in _cache:
            return _cache[task_id]
        raw = _cache["__all__"].get(task_id)
        if raw is None:
            return None
        task = {
            "entry": raw["entry"],
            "args_enc": [t["args"] for t in raw["tests"]],
            "expected_enc": [t.get("expected") for t in raw["tests"]],
        }
        _cache[task_id] = task
        return task


def _expected(task_id, task, i):
    fn = _COMPUTED_EXPECTED.get(task_id)
    if fn is not None:
        return fn(decode_value(task["args_enc"][i]))
    return decode_value(task["expected_enc"][i])


# --------------------------------------------------------------------------
# Child-side harness (written to the temp dir and run with sys.executable)
# --------------------------------------------------------------------------

_HARNESS = r'''
import sys, os, json

def _main():
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        cfg = json.load(f)
    fd = cfg["fd"]
    _write = os.write
    _dumps = json.dumps
    _exit = os._exit

    def send(obj):
        data = (_dumps(obj, separators=(",", ":")) + "\n").encode("ascii")
        mv = memoryview(data)
        while len(mv):
            k = _write(fd, mv)
            mv = mv[k:]

    with open(cfg["inputs"], "r", encoding="utf-8") as f:
        inputs = json.load(f)
    with open(cfg["source"], "r", encoding="utf-8", errors="surrogatepass") as f:
        source = f.read()
    entry = cfg["entry"]
    sys.path[:] = cfg["sys_path"]

    import types
    from fractions import Fraction
    from decimal import Decimal

    # numpy (if the submission mentions it) is imported before the memory limit
    # and the audit hook are installed, so its import is never affected by them.
    if "numpy" in source:
        try:
            import numpy  # noqa: F401
        except BaseException:
            pass

    # ---- resource limits (soft == hard so the submission cannot raise them).
    # Address space: 4 GiB, or current size + 2 GiB if numpy already reserved more.
    vm = 0
    try:
        with open("/proc/self/status", "r") as f:
            for line in f:
                if line.startswith("VmSize:"):
                    vm = int(line.split()[1]) * 1024
                    break
    except Exception:
        vm = 0
    try:
        import resource
        for name, val in (("RLIMIT_AS", max(4 << 30, vm + (2 << 30))), ("RLIMIT_FSIZE", 64 << 20),
                          ("RLIMIT_CORE", 0), ("RLIMIT_CPU", 60)):
            lim = getattr(resource, name, None)
            if lim is None:
                continue
            try:
                soft, hard = resource.getrlimit(lim)
                new = val if hard == resource.RLIM_INFINITY else min(val, hard)
                resource.setrlimit(lim, (new, new))
            except Exception:
                pass
    except Exception:
        pass


    _type, _isinstance, _len, _format = type, isinstance, len, format
    _int, _float, _str, _list, _tuple, _dict = int, float, str, list, tuple, dict
    _bool, _complex, _slice = bool, complex, slice
    _int_int, _float_float, _str_str = int.__int__, float.__float__, str.__str__
    _list_copy, _dict_copy, _tuple_getitem = list.copy, dict.copy, tuple.__getitem__
    _modules = sys.modules

    def dec(e):
        tag = e[0]
        if tag == "N":
            return None
        if tag == "B":
            return _bool(e[1])
        if tag == "I":
            return _int(e[1], 16)
        if tag == "F":
            return _float.fromhex(e[1])
        if tag == "S":
            return e[1]
        if tag == "L":
            return [dec(x) for x in e[1]]
        if tag == "T":
            return _tuple(dec(x) for x in e[1])
        if tag == "D":
            return {dec(k): dec(v) for k, v in e[1]}
        raise ValueError("bad input encoding")

    def enc(v, d=0):
        if d > 200:
            raise ValueError("result nested too deeply")
        t = _type(v)
        if v is None:
            return ["N"]
        if t is _bool:
            return ["B", 1 if v else 0]
        if t is _int:
            return ["I", _format(v, "x")]
        if t is _float:
            return ["F", v.hex()]
        if t is _str:
            return ["S", v]
        if t is _list:
            return ["L", [enc(x, d + 1) for x in v]]
        if t is _tuple:
            return ["T", [enc(x, d + 1) for x in v]]
        if t is _dict:
            return ["D", [[enc(k, d + 1), enc(x, d + 1)] for k, x in v.items()]]
        if t is _complex:
            return ["C", v.real.hex(), v.imag.hex()]
        if t is Fraction:
            return ["Q", _format(v.numerator, "x"), _format(v.denominator, "x")]
        if t is Decimal:
            return ["Z", _str(v)]
        np = _modules.get("numpy")
        if np is not None:
            if _isinstance(v, np.ndarray):
                raise TypeError("numpy arrays are not accepted")
            if _isinstance(v, np.generic):
                item = v.item()
                if _type(item) is t:
                    raise TypeError("unsupported numpy scalar")
                return enc(item, d + 1)
        # Subclasses of builtins (Counter, OrderedDict, defaultdict, namedtuple,
        # IntEnum, str subclasses, ...): use the plain builtin value, so that no
        # overridden __eq__/__iter__/items of the submission is ever used.
        if _isinstance(v, _bool):
            return ["B", 1 if v else 0]
        if _isinstance(v, _int):
            return enc(_int_int(v), d + 1)
        if _isinstance(v, _float):
            return enc(_float_float(v), d + 1)
        if _isinstance(v, _str):
            return enc(_str_str(v), d + 1)
        if _isinstance(v, _list):
            return enc(_list_copy(v), d + 1)
        if _isinstance(v, _tuple):
            return enc(_tuple_getitem(v, _slice(None)), d + 1)
        if _isinstance(v, _dict):
            return enc(_dict_copy(v), d + 1)
        raise TypeError("unsupported result type")

    def ename(e):
        try:
            n = _type(e).__name__
            return n if _type(n) is _str else "?"
        except BaseException:
            return "?"

    # ---- best-effort guard: no access to the grader's directory or to other
    # processes' /proc entries, no process spawning, no ctypes symbol lookup,
    # no rewriting of function code objects (which could disable this hook).
    import os.path as _osp
    import pathlib as _pl

    def _guard(event, args,
               _prot=tuple(cfg["protected"]), _exempt=tuple(cfg["exempt"]),
               _realpath=_osp.realpath,
               _fsdecode=os.fsdecode, _pid=str(os.getpid()),
               _type=type, _str=str, _bytes=bytes, _int=int, _len=len,
               _isinstance=isinstance, _FunctionType=types.FunctionType,
               _pathtypes=(_pl.PurePosixPath, _pl.PosixPath),
               _PE=PermissionError,
               _spawn=frozenset(("os.system", "os.exec", "os.posix_spawn",
                                 "os.spawn", "os.fork", "os.forkpty",
                                 "subprocess.Popen", "pty.spawn",
                                 "ctypes.dlsym", "ctypes.dlsym/handle",
                                 "os.kill", "os.killpg", "signal.pthread_kill")),
               _funcattrs=frozenset(("__code__", "__defaults__", "__kwdefaults__"))):
        if event == "open":
            p = args[0]
            tp = _type(p)
            if tp is _int:
                return
            if tp is _bytes:
                p = _fsdecode(p)
            elif tp is not _str:
                if tp in _pathtypes:
                    p = _str(p)
                else:
                    raise _PE("blocked by grader")
            rp = _realpath(p)
            for d in _prot:
                if rp == d or rp.startswith(d + "/"):
                    for x in _exempt:
                        if rp == x or rp.startswith(x + "/"):
                            break
                    else:
                        raise _PE("blocked by grader")
            if rp.startswith("/proc/"):
                part = rp[6:].split("/", 1)[0]
                if part.isdigit() and part != _pid:
                    raise _PE("blocked by grader")
            return
        if event in _spawn:
            raise _PE("blocked by grader")
        if event == "ctypes.dlopen":
            if _len(args) and args[0] is not None:
                raise _PE("blocked by grader")
            return
        if event == "object.__setattr__":
            if (_len(args) > 1 and _isinstance(args[0], _FunctionType)
                    and args[1] in _funcattrs):
                raise _PE("blocked by grader")
            return

    sys.addaudithook(_guard)
    del _guard

    mod = types.ModuleType("solution")
    mod.__file__ = cfg["source"]
    sys.modules["solution"] = mod
    try:
        code = compile(source, cfg["source"], "exec")
        exec(code, mod.__dict__)
    except BaseException as e:
        send({"k": "err", "stage": "import", "e": ename(e)})
        _exit(0)
    try:
        fn = mod.__dict__.get(entry)
        ok = fn is not None and callable(fn)
    except BaseException:
        ok = False
    if not ok:
        send({"k": "err", "stage": "lookup", "e": "missing function " + entry})
        _exit(0)
    send({"k": "ready"})

    for i in range(_len(inputs)):
        args = dec(inputs[i])
        try:
            res = fn(*args)
        except BaseException as e:
            send({"k": "err", "i": i, "stage": "call", "e": ename(e)})
            _exit(0)
        try:
            out = enc(res)
        except BaseException as e:
            send({"k": "err", "i": i, "stage": "result", "e": ename(e)})
            _exit(0)
        send({"k": "res", "i": i, "v": out})
    _exit(0)

try:
    _main()
except BaseException:
    pass
os._exit(0)
'''


# --------------------------------------------------------------------------
# Running one submission
# --------------------------------------------------------------------------

def _child_env():
    env = dict(os.environ)
    for k in ("PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONBREAKPOINT", "PYTHONPATH",
              "PYTHONWARNINGS", "PYTHONDEVMODE", "PYTHONTRACEMALLOC",
              "PYTHONFAULTHANDLER", "PYTHONPROFILEIMPORTTIME"):
        env.pop(k, None)
    env["PYTHONHASHSEED"] = "0"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
              "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        env[k] = "1"
    return env


def _child_sys_path(here):
    """The grader's own sys.path minus the grader directory itself."""
    out = []
    for p in sys.path:
        if not isinstance(p, str):
            continue
        ap = os.path.realpath(os.path.abspath(p or os.curdir))
        if ap == here or ap in out:
            continue
        out.append(ap)
    return out


def _exempt_dirs(here, child_path, tmp):
    """Directories strictly inside the grader directory that the child may still
    read (interpreter installation, import path entries, its own temp dir)."""
    cands = list(child_path) + [tmp]
    for p in (sys.prefix, sys.base_prefix, sys.exec_prefix):
        if isinstance(p, str) and p:
            cands.append(os.path.realpath(p))
    out = []
    for c in cands:
        c = os.path.realpath(c)
        if c.startswith(here + os.sep) and c not in out:
            out.append(c)
    return out


def _kill(proc):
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


def _run(task_id, task, code, debug=None):
    tmp = tempfile.mkdtemp(prefix="verify_%s_" % task_id)
    proc = None
    rfd = wfd = None
    try:
        here = os.path.realpath(_HERE)
        child_path = _child_sys_path(here)
        src_path = os.path.join(tmp, "submission.py")
        with open(src_path, "w", encoding="utf-8", errors="surrogatepass") as f:
            f.write(code)
        inputs_path = os.path.join(tmp, "inputs.json")
        with open(inputs_path, "w", encoding="utf-8") as f:
            json.dump(task["args_enc"], f, separators=(",", ":"))
        harness_path = os.path.join(tmp, "harness.py")
        with open(harness_path, "w", encoding="utf-8") as f:
            f.write(_HARNESS)

        rfd, wfd = os.pipe()
        cfg = {
            "fd": wfd,
            "entry": task["entry"],
            "source": src_path,
            "inputs": inputs_path,
            "sys_path": child_path,
            "protected": [here],
            "exempt": _exempt_dirs(here, child_path, os.path.realpath(tmp)),
        }
        cfg_path = os.path.join(tmp, "config.json")
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f)

        start = time.monotonic()
        proc = subprocess.Popen(
            [sys.executable, "-B", harness_path, cfg_path],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            cwd=tmp,
            env=_child_env(),
            pass_fds=(wfd,),
            start_new_session=True,
        )
        os.close(wfd)
        wfd = None

        n = len(task["args_enc"])
        total_deadline = start + TOTAL_TIMEOUT
        deadline = start + STARTUP_TIMEOUT
        ready = False
        next_i = 0
        buf = bytearray()
        scan_from = 0
        poller = select.poll()
        poller.register(rfd, select.POLLIN | select.POLLHUP | select.POLLERR)

        def note(msg):
            if debug is not None:
                debug.append(msg)

        while True:
            now = time.monotonic()
            remaining = min(deadline, total_deadline) - now
            if remaining <= 0:
                note("timeout (%s)" % ("test %d" % next_i if ready else "startup/import"))
                return "FAIL"
            events = poller.poll(max(1, int(remaining * 1000)))
            if not events:
                continue
            chunk = os.read(rfd, 1 << 20)
            if not chunk:
                note("child exited early (ready=%s, next test %d)" % (ready, next_i))
                return "FAIL"
            buf += chunk
            while True:
                nl = buf.find(b"\n", scan_from)
                if nl < 0:
                    scan_from = len(buf)
                    if len(buf) > MAX_LINE_BYTES:
                        note("result too large")
                        return "FAIL"
                    break
                line = bytes(buf[:nl])
                del buf[:nl + 1]
                scan_from = 0
                try:
                    msg = json.loads(line)
                except Exception:
                    note("malformed message")
                    return "FAIL"
                if type(msg) is not dict:
                    note("malformed message")
                    return "FAIL"
                kind = msg.get("k")
                if kind == "err":
                    note("error: %r" % (msg,))
                    return "FAIL"
                if not ready:
                    if kind != "ready":
                        note("unexpected message before ready")
                        return "FAIL"
                    ready = True
                    deadline = time.monotonic() + PER_TEST_TIMEOUT
                    if n == 0:
                        return "PASS"
                    continue
                if kind != "res" or msg.get("i") != next_i:
                    note("unexpected message %r" % (kind,))
                    return "FAIL"
                try:
                    got = decode_value(msg.get("v"))
                except Exception:
                    note("undecodable result for test %d" % next_i)
                    return "FAIL"
                exp = _expected(task_id, task, next_i)
                if not _match(exp, got):
                    note("wrong answer on test %d: args=%s expected=%s got=%s" % (
                        next_i,
                        _short(decode_value(task["args_enc"][next_i])),
                        _short(exp), _short(got)))
                    return "FAIL"
                next_i += 1
                if next_i == n:
                    return "PASS"
                deadline = time.monotonic() + PER_TEST_TIMEOUT
    finally:
        if wfd is not None:
            try:
                os.close(wfd)
            except Exception:
                pass
        if proc is not None:
            _kill(proc)
        if rfd is not None:
            try:
                os.close(rfd)
            except Exception:
                pass
        shutil.rmtree(tmp, ignore_errors=True)


def _short(v, limit=300):
    try:
        s = repr(v)
    except Exception:
        s = "<unrepresentable>"
    return s if len(s) <= limit else s[:limit] + "...(%d chars)" % len(s)


def verify(task_id: str, code: str) -> str:
    """Return "PASS" if ``code`` correctly implements task ``task_id``, else "FAIL"."""
    try:
        if not isinstance(task_id, str) or not isinstance(code, str):
            return "FAIL"
        task = _load_task(task_id)
        if task is None:
            return "FAIL"
        return _run(task_id, task, code)
    except Exception:
        return "FAIL"


def verify_debug(task_id, code):
    """Like verify() but also returns a list of diagnostic notes (for local testing)."""
    notes = []
    try:
        task = _load_task(task_id)
        if task is None:
            return "FAIL", ["unknown task"]
        return _run(task_id, task, code, debug=notes), notes
    except Exception as e:
        return "FAIL", notes + ["grader exception: %r" % (e,)]


if __name__ == "__main__":
    # Usage: python verifier.py TASK_ID path/to/submission.py
    if len(sys.argv) == 3:
        with open(sys.argv[2], "r", encoding="utf-8") as fh:
            verdict, info = verify_debug(sys.argv[1], fh.read())
        print(verdict)
        for line in info:
            print("  " + line)
    else:
        print("usage: python verifier.py TASK_ID submission.py")
