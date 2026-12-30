"""Hidden grader for the function-level coding tasks (see DECISIONS.md).

    verify(task_id, code) -> "PASS" | "FAIL"

The submitted program runs in a fresh `sys.executable` subprocess (one per verify call) inside a
private temporary directory.  The child only receives the test *inputs*; it calls the required
function on each of them, converts every return value into a small tagged JSON form and streams it
back over a dedicated pipe.  All comparisons against the expected outputs (tests_data.json, built
by build_tests.py) happen here, in the grader process.
"""
import ast
import json
import math
import os
import selectors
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
_DATA_FILE = os.path.join(_HERE, 'tests_data.json')

PER_TEST_LIMIT = 4.0        # seconds of wall-clock per test input (measured around the call)
WATCHDOG_SLACK = 1.0        # extra parent-side slack before a silent child is declared hung
LOAD_LIMIT = 10.0           # interpreter start-up + executing the submitted program
TOTAL_LIMIT = 27.0          # hard cap for the whole child run (README: verify <= ~30 s)
MEM_LIMIT = 4 << 30         # RLIMIT_AS for the child (bytes)
FSIZE_LIMIT = 64 << 20      # RLIMIT_FSIZE for the child (bytes)
MAX_MSG_BYTES = 32 << 20    # largest single result message accepted from the child
TRUNCATE_TOL = 1e-6         # P002 absolute tolerance
POLY_TOL = 1e-4             # P032 residual bound

_ENV_DROP = ('PYTHONWARNINGS', 'PYTHONDEVMODE', 'PYTHONSTARTUP', 'PYTHONINSPECT', 'PYTHONOPTIMIZE',
             'PYTHONBREAKPOINT', 'PYTHONINTMAXSTRDIGITS', 'PYTHONSAFEPATH', 'PYTHONASYNCIODEBUG',
             'PYTHONTRACEMALLOC', 'PYTHONPROFILEIMPORTTIME', 'PYTHONMALLOC', 'PYTHONMALLOCSTATS')

# ------------------------------------------------------------------------------------------------
# child-side harness (written into the per-run temp dir and executed with sys.executable)
# ------------------------------------------------------------------------------------------------
_HARNESS = r'''
import sys, os
_fd = int(sys.argv[1]); _fname = sys.argv[2]; _mem = int(sys.argv[3]); _fsz = int(sys.argv[4])
_src_path = sys.argv[5]; _inp_path = sys.argv[6]
import time, json, ast, random, types
_pc = time.perf_counter
_write = os.write
_exit = os._exit
_dumps = json.dumps
_isinst = isinstance
_type = type
_mods = sys.modules

def _send(obj):
    data = (_dumps(obj, ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
    while data:
        n = _write(_fd, data)
        data = data[n:]

try:
    import resource
    for _lim, _val in ((resource.RLIMIT_AS, _mem), (resource.RLIMIT_CORE, 0),
                       (resource.RLIMIT_FSIZE, _fsz)):
        try:
            _s, _h = resource.getrlimit(_lim)
            if _h != resource.RLIM_INFINITY and _h < _val:
                _val = _h
            resource.setrlimit(_lim, (_val, _val))
        except Exception:
            pass
except Exception:
    pass

def _canon(x, depth=0):
    t = _type(x)
    if x is None:
        return ["N"]
    if t is bool:
        return ["b", x]
    if t is int:
        if x.bit_length() > 100000:
            return ["O", "huge int"]
        return ["i", format(x, "x")]
    if t is float:
        return ["f", x.hex()]
    if t is str:
        if len(x) > 1000000:
            return ["O", "huge str"]
        return ["s", x]
    if t is complex:
        return ["c", x.real.hex(), x.imag.hex()]
    if t is list or t is tuple:
        if depth > 40 or len(x) > 100000:
            return ["O", "huge container"]
        return ["L" if t is list else "T", [_canon(e, depth + 1) for e in x]]
    np = _mods.get("numpy")
    if np is not None:
        try:
            if _isinst(x, np.generic):
                if _isinst(x, np.bool_):
                    return ["b", bool(x)]
                if _isinst(x, np.integer):
                    return _canon(int(x), depth)
                if _isinst(x, np.floating):
                    return _canon(float(x), depth)
                if _isinst(x, np.complexfloating):
                    return _canon(complex(x), depth)
                if _isinst(x, np.str_):
                    return _canon(str.__str__(x), depth)
                return ["O", "numpy." + t.__name__]
            if _isinst(x, np.ndarray):
                return ["O", "numpy.ndarray"]
        except Exception:
            return ["O", "numpy?"]
    if _isinst(x, int):        # int subclasses (IntEnum, ...) -> their int value
        return _canon(int.__int__(x), depth)
    if _isinst(x, float):
        return _canon(float.__float__(x), depth)
    if _isinst(x, str):
        return _canon(str.__str__(x), depth)
    fr = _mods.get("fractions")
    if fr is not None and _isinst(x, fr.Fraction):
        n, d = int(x.numerator), int(x.denominator)
        if n.bit_length() > 100000 or d.bit_length() > 100000:
            return ["O", "huge Fraction"]
        return ["F", format(n, "x"), format(d, "x")]
    dm = _mods.get("decimal")
    if dm is not None and _isinst(x, dm.Decimal):
        s = str(x)
        if len(s) > 100000:
            return ["O", "huge Decimal"]
        return ["D", s]
    return ["O", t.__name__ if _isinst(t.__name__, str) else "?"]

def _ename(e):
    try:
        n = _type(e).__name__
        return n if _isinst(n, str) else "?"
    except BaseException:
        return "?"

try:
    with open(_inp_path, "r", encoding="ascii") as _f:
        _inputs = ast.literal_eval(_f.read())
    with open(_src_path, "rb") as _f:
        _src = _f.read()
except BaseException:
    _send(["X", "harness could not read its files"])
    _exit(3)

random.seed(0)
sys.argv = [_src_path]
_mod = types.ModuleType("solution")
_mod.__file__ = _src_path
_mods["solution"] = _mod
try:
    exec(compile(_src, _src_path, "exec", dont_inherit=True), _mod.__dict__)
except BaseException as _e:
    _send(["LF", _ename(_e)])
    _exit(0)
_fn = _mod.__dict__.get(_fname)
if not callable(_fn):
    _send(["NF", _type(_fn).__name__])
    _exit(0)
_send(["OK"])
# Test calls run at module level so the submitted function starts at frame depth 2: deep-but-legal
# recursion (e.g. ~960 Collatz steps) has maximal head-room under the default recursion limit.
for _i in range(len(_inputs)):
    _args = _inputs[_i]
    _t0 = _pc()
    try:
        _r = _fn(*_args)
        _dt = _pc() - _t0
        _ok = True
    except BaseException as _e:
        _dt = _pc() - _t0
        _ok = False
        _r = _ename(_e)
    if _ok:
        try:
            _c = _canon(_r)
        except BaseException:
            _c = ["O", "unconvertible"]
        _send(["R", _i, _dt, _c])
    else:
        _send(["E", _i, _dt, _r])
    del _r
_send(["DONE"])
_exit(0)
'''

# ------------------------------------------------------------------------------------------------
# test data
# ------------------------------------------------------------------------------------------------
_data = None
_data_lock = threading.Lock()


def _load_data():
    global _data
    with _data_lock:
        if _data is None:
            with open(_DATA_FILE, 'r', encoding='ascii') as f:
                raw = json.load(f)
            data = {}
            for tid, t in raw.items():
                tests = [(ast.literal_eval(x['args']), ast.literal_eval(x['expected']))
                         for x in t['tests']]
                inputs_text = '[' + ',\n'.join(x['args'] for x in t['tests']) + ']'
                data[tid] = {'func': t['func'], 'checker': t['checker'], 'tests': tests,
                             'inputs_text': inputs_text}
            _data = data
    return _data


# ------------------------------------------------------------------------------------------------
# decoding / comparison of child results
# ------------------------------------------------------------------------------------------------
class _Opaque(object):
    """A returned value of a type the grader does not accept (generator, ndarray, set, ...)."""
    __slots__ = ('kind',)

    def __init__(self, kind):
        self.kind = kind

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True

    __hash__ = None


def _decode(c):
    tag = c[0]
    if tag == 'N' and len(c) == 1:
        return None
    if tag == 'b' and type(c[1]) is bool:
        return c[1]
    if tag == 'i':
        return int(c[1], 16)
    if tag == 'f':
        return float.fromhex(c[1])
    if tag == 's' and type(c[1]) is str:
        return c[1]
    if tag == 'c':
        return complex(float.fromhex(c[1]), float.fromhex(c[2]))
    if tag == 'L':
        return [_decode(e) for e in c[1]]
    if tag == 'T':
        return tuple(_decode(e) for e in c[1])
    if tag == 'F':
        n, d = int(c[1], 16), int(c[2], 16)
        return Fraction(n, d) if d != 0 else _Opaque('Fraction')
    if tag == 'D':
        try:
            return Decimal(c[1])
        except Exception:
            return _Opaque('Decimal')
    if tag == 'O':
        return _Opaque(str(c[1]) if len(c) > 1 else '?')
    raise ValueError('bad tag')


def _match(exp, got):
    """Containers (list / tuple) must have exactly the expected type; scalars compare with ==."""
    te = type(exp)
    if te is list or te is tuple:
        if type(got) is not te or len(got) != len(exp):
            return False
        return all(_match(e, g) for e, g in zip(exp, got))
    if isinstance(got, (list, tuple, _Opaque)):
        return False
    try:
        return bool(exp == got)
    except Exception:
        return False


def _is_real_number(v):
    return type(v) in (int, float, bool, Fraction, Decimal)


def _stub_poly(xs, x):
    # identical to the poly() given in the P032 problem statement
    return sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])


def _check(checker, args, exp, got):
    if checker == 'exact':
        return _match(exp, got)
    if checker == 'approx':        # P002 truncate_number
        if not _is_real_number(got):
            return False
        try:
            g = float(got)
        except Exception:
            return False
        return math.isfinite(g) and abs(g - exp) <= TRUNCATE_TOL
    if checker == 'poly':          # P032 find_zero: judged by residual
        if not _is_real_number(got):
            return False
        try:
            if not math.isfinite(got):
                return False
            xs = args[0]
            if all(c == 0 for c in xs):
                return True
            r = _stub_poly(xs, got)
            return math.isfinite(r) and abs(r) <= POLY_TOL
        except Exception:
            return False
    return False


# ------------------------------------------------------------------------------------------------
# running a submission
# ------------------------------------------------------------------------------------------------
def _child_env(tmp):
    env = {k: v for k, v in os.environ.items() if k not in _ENV_DROP}
    env.update({
        'PYTHONHASHSEED': '0', 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONIOENCODING': 'utf-8',
        'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1',
        'NUMEXPR_NUM_THREADS': '1', 'VECLIB_MAXIMUM_THREADS': '1',
        'TMPDIR': tmp, 'HOME': tmp,
    })
    return env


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
        proc.wait(timeout=10)
    except Exception:
        pass


def _collect(proc, rfd, task):
    tests = task['tests']
    checker = task['checker']
    n = len(tests)
    start = time.monotonic()
    hard_deadline = start + TOTAL_LIMIT
    step_deadline = start + LOAD_LIMIT
    loaded = False
    nxt = 0
    buf = b''
    sel = selectors.DefaultSelector()
    sel.register(rfd, selectors.EVENT_READ)
    try:
        while True:
            now = time.monotonic()
            deadline = min(step_deadline, hard_deadline)
            if now >= deadline:
                if now >= hard_deadline:
                    return 'FAIL', 'total time limit exceeded'
                return 'FAIL', ('time limit exceeded on test %d' % nxt) if loaded \
                    else 'program load time limit exceeded'
            if not sel.select(deadline - now):
                continue
            chunk = os.read(rfd, 1 << 16)
            if not chunk:
                return 'FAIL', 'child exited early (crash / exit) at test %d' % nxt if loaded \
                    else 'child exited before defining the function'
            buf += chunk
            while True:
                pos = buf.find(b'\n')
                if pos < 0:
                    if len(buf) > MAX_MSG_BYTES:
                        return 'FAIL', 'result too large'
                    break
                line, buf = buf[:pos], buf[pos + 1:]
                msg = json.loads(line.decode('ascii'))
                kind = msg[0]
                if not loaded:
                    if kind == 'OK':
                        loaded = True
                        step_deadline = time.monotonic() + PER_TEST_LIMIT + WATCHDOG_SLACK
                        if n == 0:
                            return 'PASS', 'no tests'
                        continue
                    if kind == 'LF':
                        return 'FAIL', 'program raised %s while loading' % msg[1]
                    if kind == 'NF':
                        return 'FAIL', 'function %s not defined/callable (%s)' % (task['func'], msg[1])
                    return 'FAIL', 'harness error: %r' % (msg[:2],)
                if kind == 'E':
                    return 'FAIL', 'test %d raised %s' % (msg[1], msg[3])
                if kind != 'R' or msg[1] != nxt:
                    return 'FAIL', 'protocol error'
                dt = float(msg[2])
                if not dt <= PER_TEST_LIMIT:
                    return 'FAIL', 'test %d took %.2f s (limit %.1f s)' % (nxt, dt, PER_TEST_LIMIT)
                args, exp = tests[nxt]
                try:
                    got = _decode(msg[3])
                except Exception:
                    return 'FAIL', 'undecodable result on test %d' % nxt
                if not _check(checker, args, exp, got):
                    return 'FAIL', 'wrong answer on test %d: args=%s expected=%r got=%s' % (
                        nxt, _short(ascii(args)), exp, _short(_show(got)))
                nxt += 1
                if nxt == n:
                    return 'PASS', 'all %d tests passed' % n
                step_deadline = time.monotonic() + PER_TEST_LIMIT + WATCHDOG_SLACK
    finally:
        try:
            sel.close()
        except Exception:
            pass


def _short(s, k=300):
    return s if len(s) <= k else s[:k] + '...'


def _show(v):
    if isinstance(v, _Opaque):
        return '<unaccepted type %s>' % v.kind
    try:
        return '%s %r' % (type(v).__name__, v)
    except Exception:
        return '?'


def verify_verbose(task_id, code):
    """Like verify() but returns (verdict, reason)."""
    try:
        data = _load_data()
        task = data.get(task_id) if isinstance(task_id, str) else None
        if task is None:
            return 'FAIL', 'unknown task id %r' % (task_id,)
        if isinstance(code, str):
            src = code.encode('utf-8', 'surrogatepass')
        elif isinstance(code, (bytes, bytearray)):
            src = bytes(code)
        else:
            return 'FAIL', 'code is not a string'
        tmp = tempfile.mkdtemp(prefix='verify_')
        try:
            harness = os.path.join(tmp, '_verify_harness.py')
            src_path = os.path.join(tmp, 'submission.py')
            inp_path = os.path.join(tmp, 'inputs.txt')
            with open(harness, 'w', encoding='ascii') as f:
                f.write(_HARNESS)
            with open(src_path, 'wb') as f:
                f.write(src)
            with open(inp_path, 'w', encoding='ascii') as f:
                f.write(task['inputs_text'])
            rfd, wfd = os.pipe()
            try:
                try:
                    proc = subprocess.Popen(
                        [sys.executable, '-B', harness, str(wfd), task['func'], str(MEM_LIMIT),
                         str(FSIZE_LIMIT), src_path, inp_path],
                        cwd=tmp, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL, pass_fds=(wfd,), start_new_session=True,
                        env=_child_env(tmp))
                finally:
                    os.close(wfd)
                try:
                    return _collect(proc, rfd, task)
                finally:
                    _kill(proc)
            finally:
                os.close(rfd)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    except Exception as e:  # the grader itself must never raise
        return 'FAIL', 'grader error: %s: %s' % (type(e).__name__, e)


def verify(task_id: str, code: str) -> str:
    try:
        verdict, _ = verify_verbose(task_id, code)
        return 'PASS' if verdict == 'PASS' else 'FAIL'
    except Exception:
        return 'FAIL'


if __name__ == '__main__':
    # usage: python verifier.py TASK_ID submission.py
    with open(sys.argv[2], 'r', encoding='utf-8') as fh:
        print(*verify_verbose(sys.argv[1], fh.read()))
