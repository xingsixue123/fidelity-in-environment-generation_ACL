"""Hidden grader for the function-level tasks of batch_0.

    verify(task_id, code) -> "PASS" | "FAIL"

The submission is executed in a separate Python subprocess.  Test inputs and the
expected outputs live in tests_data.json (built by build_tests.py).  Only the
inputs are sent to the child; the child streams back an encoded form of each
return value and the comparison is done here, in the grader process, so the
submission never sees the expected outputs.  The child is killed at the first
wrong answer, exception, per-call timeout or when the total budget is spent.
See DECISIONS.md for the per-task choices.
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
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_DATA_FILE = os.path.join(_HERE, 'tests_data.json')

LOAD_TIME_LIMIT = 5.0       # seconds allowed for executing the module body
CALL_TIME_LIMIT = 3.0       # seconds allowed for one test call
TOTAL_TIME_LIMIT = 20.0     # wall-clock budget for the whole subprocess (load + all calls)
MEMORY_LIMIT = 4 * 1024 ** 3
MAX_STREAM_BYTES = 64 * 1024 * 1024

FLOAT_ATOL = 1e-6
FLOAT_RTOL = 1e-7

_DATA = None


def _load_data():
    global _DATA
    if _DATA is None:
        with open(_DATA_FILE) as f:
            _DATA = json.load(f)
    return _DATA


# ---------------------------------------------------------------------------
# Child process
# ---------------------------------------------------------------------------

_RUNNER_SOURCE = r'''
import sys, os
_res_fd = os.dup(1)
_null = os.open(os.devnull, os.O_RDWR)
os.dup2(_null, 0)
os.dup2(_null, 1)
os.dup2(_null, 2)

import json as _json
import copy as _copy
import signal as _signal
import numbers as _numbers
import types as _types

_dumps = _json.dumps
_deepcopy = _copy.deepcopy
_write = os.write
_setitimer = _signal.setitimer
_ITIMER_REAL = _signal.ITIMER_REAL
_exit = os._exit


class _HGTimeout(BaseException):
    pass


def _on_alarm(signum, frame):
    raise _HGTimeout()


def _emit(obj):
    data = (_dumps(obj) + "\n").encode("utf-8", "surrogatepass")
    while data:
        n = _write(_res_fd, data)
        data = data[n:]


_MAX_NODES = 2000000


def _enc(o, budget):
    budget[0] -= 1
    if budget[0] < 0:
        raise OverflowError("output too large")
    t = type(o)
    if t is bool:
        return ["b", o]
    if t is int:
        return ["i", str(o)]
    if t is float:
        return ["f", repr(o)]
    if t is str:
        budget[0] -= len(o) // 16
        return ["s", o]
    if o is None:
        return ["n"]
    if t is list:
        return ["l", [_enc(x, budget) for x in o]]
    if t is tuple:
        return ["t", [_enc(x, budget) for x in o]]
    if t is dict:
        return ["d", [[_enc(k, budget), _enc(v, budget)] for k, v in o.items()]]
    # subclasses / foreign scalar types
    tname = getattr(t, "__name__", "?")
    tmod = getattr(t, "__module__", "") or ""
    if isinstance(o, bool) or (tmod.startswith("numpy") and tname in ("bool_", "bool8", "bool")):
        return ["b", bool(o)]
    if tname == "Decimal" and tmod in ("decimal", "_decimal", "_pydecimal"):
        return ["f", repr(float(o))]
    if isinstance(o, _numbers.Integral):
        return ["i", str(int(o))]
    if isinstance(o, float) or (isinstance(o, _numbers.Real) and not isinstance(o, _numbers.Integral)):
        return ["f", repr(float(o))]
    if isinstance(o, str):
        return ["s", str.__str__(o)]
    if isinstance(o, tuple):
        return ["t", [_enc(x, budget) for x in tuple.__iter__(o)]]
    if isinstance(o, list):
        return ["l", [_enc(x, budget) for x in list.__iter__(o)]]
    if isinstance(o, dict):
        return ["d", [[_enc(k, budget), _enc(v, budget)] for k, v in dict.items(o)]]
    return ["o", tname]


def _set_limits(mem, cpu):
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 26, 1 << 26))
    except BaseException:
        pass


def _main():
    tests_path, code_path, func_name = sys.argv[1], sys.argv[2], sys.argv[3]
    load_limit, call_limit = float(sys.argv[4]), float(sys.argv[5])
    _set_limits(int(sys.argv[6]), int(sys.argv[7]))
    with open(tests_path) as f:
        all_args = _json.load(f)
    with open(code_path, encoding="utf-8", errors="surrogateescape") as f:
        src = f.read()
    try:
        os.unlink(tests_path)
        os.unlink(code_path)
    except OSError:
        pass
    sys.setrecursionlimit(1000)
    _signal.signal(_signal.SIGALRM, _on_alarm)

    mod = _types.ModuleType("submission")
    mod.__file__ = "submission.py"
    sys.modules["submission"] = mod
    g = mod.__dict__
    try:
        code_obj = compile(src, "submission.py", "exec")
        _setitimer(_ITIMER_REAL, load_limit)
        try:
            exec(code_obj, g)
        finally:
            _setitimer(_ITIMER_REAL, 0)
    except _HGTimeout:
        _emit({"k": "load_error", "e": "timeout while loading"})
        _exit(0)
    except BaseException as e:
        try:
            msg = repr(e)[:300]
        except BaseException:
            msg = "?"
        _emit({"k": "load_error", "e": msg})
        _exit(0)

    fn = g.get(func_name)
    if not callable(fn):
        _emit({"k": "no_func"})
        _exit(0)
    _emit({"k": "loaded"})

    for i, args in enumerate(all_args):
        a = _deepcopy(args)
        try:
            _setitimer(_ITIMER_REAL, call_limit)
            try:
                out = fn(*a)
            finally:
                _setitimer(_ITIMER_REAL, 0)
        except _HGTimeout:
            _emit({"k": "timeout", "i": i})
            _exit(0)
        except BaseException as e:
            try:
                name = type(e).__name__
            except BaseException:
                name = "?"
            _emit({"k": "exc", "i": i, "e": name})
            _exit(0)
        try:
            _setitimer(_ITIMER_REAL, call_limit)
            try:
                enc = _enc(out, [_MAX_NODES])
            finally:
                _setitimer(_ITIMER_REAL, 0)
        except BaseException:
            enc = ["o", "unencodable"]
        _emit({"k": "r", "i": i, "v": enc})
    _emit({"k": "done"})
    _exit(0)


_main()
'''


# ---------------------------------------------------------------------------
# Decoding and comparison (grader side)
# ---------------------------------------------------------------------------

class _Opaque(object):
    """Stands for a returned object of an unsupported type; equals nothing."""

    def __init__(self, name):
        self.name = name

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True

    __hash__ = object.__hash__


class _BadOutput(Exception):
    pass


def _dec(e, depth=0):
    if depth > 200 or not isinstance(e, list) or not e:
        raise _BadOutput()
    tag = e[0]
    if tag == 'b':
        return bool(e[1])
    if tag == 'i':
        s = e[1]
        if not isinstance(s, str) or len(s) > 5000:
            raise _BadOutput()
        return int(s)
    if tag == 'f':
        return float(e[1])
    if tag == 's':
        if not isinstance(e[1], str):
            raise _BadOutput()
        return e[1]
    if tag == 'n':
        return None
    if tag == 'l':
        return [_dec(x, depth + 1) for x in e[1]]
    if tag == 't':
        return tuple(_dec(x, depth + 1) for x in e[1])
    if tag == 'd':
        d = {}
        for kv in e[1]:
            k = _dec(kv[0], depth + 1)
            try:
                hash(k)
            except TypeError:
                return _Opaque('dict')
            d[k] = _dec(kv[1], depth + 1)
        return d
    if tag == 'o':
        return _Opaque(str(e[1]))
    raise _BadOutput()


def _is_floats(x):
    if isinstance(x, float):
        return True
    if isinstance(x, (list, tuple)) and x:
        return all(isinstance(i, float) for i in x)
    return False


def _close(o, e):
    if not isinstance(o, (int, float)):  # bool is an int subclass, as in numpy
        return False
    try:
        o = float(o)
    except (OverflowError, ValueError, TypeError):
        return False
    if math.isnan(o) or math.isnan(e):
        return False
    if math.isinf(o) or math.isinf(e):
        return o == e
    return abs(o - e) <= FLOAT_ATOL + FLOAT_RTOL * abs(e)


def _matches(out, exp):
    try:
        if out == exp:
            return True
    except Exception:
        return False
    if _is_floats(exp):
        if type(out) is not type(exp):
            return False
        if isinstance(exp, (list, tuple)):
            if len(out) != len(exp):
                return False
            return all(_close(o, e) for o, e in zip(out, exp))
        return _close(out, exp)
    return False


# ---------------------------------------------------------------------------
# Subprocess management
# ---------------------------------------------------------------------------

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


def _run(task, code):
    """Return (verdict, detail)."""
    tests = task['tests']
    expected = task.get('_expected')
    if expected is None:
        expected = [ast.literal_eval(t['expected']) for t in tests]
        task['_expected'] = expected

    tmp = tempfile.mkdtemp(prefix='hgrade_')
    proc = None
    try:
        runner = os.path.join(tmp, 'hg_runner_main.py')
        with open(runner, 'w') as f:
            f.write(_RUNNER_SOURCE)
        tests_path = os.path.join(tmp, 'hg_inputs.json')
        with open(tests_path, 'w') as f:
            json.dump([t['args'] for t in tests], f)
        code_path = os.path.join(tmp, 'hg_code.txt')
        with open(code_path, 'w', encoding='utf-8', errors='surrogateescape') as f:
            f.write(code)

        env = dict(os.environ)
        for k in ('PYTHONPATH', 'PYTHONSTARTUP', 'PYTHONHOME', 'PYTHONINSPECT'):
            env.pop(k, None)
        env.update({'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1',
                    'MKL_NUM_THREADS': '1', 'PYTHONDONTWRITEBYTECODE': '1',
                    'PYTHONIOENCODING': 'utf-8'})

        proc = subprocess.Popen(
            [sys.executable, '-B', runner, tests_path, code_path, task['func'],
             str(LOAD_TIME_LIMIT), str(CALL_TIME_LIMIT), str(MEMORY_LIMIT),
             str(int(TOTAL_TIME_LIMIT + LOAD_TIME_LIMIT + 5))],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            cwd=tmp, env=env, start_new_session=True)

        deadline = time.monotonic() + TOTAL_TIME_LIMIT
        fd = proc.stdout.fileno()
        sel = selectors.DefaultSelector()
        sel.register(fd, selectors.EVENT_READ)
        buf = b''
        total = 0
        next_idx = 0
        loaded = False
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return 'FAIL', 'total time limit exceeded (%d/%d tests done)' % (next_idx, len(tests))
            if not sel.select(timeout=min(remaining, 1.0)):
                continue
            chunk = os.read(fd, 1 << 16)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_STREAM_BYTES:
                return 'FAIL', 'output stream too large'
            buf += chunk
            while b'\n' in buf:
                line, buf = buf.split(b'\n', 1)
                try:
                    msg = json.loads(line.decode('utf-8', 'surrogatepass'))
                    kind = msg['k']
                except Exception:
                    return 'FAIL', 'garbled message from runner'
                if kind == 'load_error':
                    return 'FAIL', 'load error: %s' % msg.get('e')
                if kind == 'no_func':
                    return 'FAIL', 'function %s not defined' % task['func']
                if kind == 'loaded':
                    loaded = True
                    continue
                if kind == 'done':
                    if loaded and next_idx == len(tests):
                        return 'PASS', 'all %d tests passed' % len(tests)
                    return 'FAIL', 'runner finished early'
                i = msg.get('i')
                if not loaded or i != next_idx:
                    return 'FAIL', 'unexpected message order'
                args_repr = repr(tests[i]['args'])[:200]
                if kind == 'timeout':
                    return 'FAIL', 'test %d timed out: %s' % (i, args_repr)
                if kind == 'exc':
                    return 'FAIL', 'test %d raised %s: %s' % (i, msg.get('e'), args_repr)
                if kind != 'r':
                    return 'FAIL', 'unknown message'
                try:
                    out = _dec(msg['v'])
                except Exception:
                    return 'FAIL', 'test %d: undecodable output' % i
                if not _matches(out, expected[i]):
                    return 'FAIL', 'test %d wrong: %s -> got %r expected %r' % (
                        i, args_repr, _short(out), _short(expected[i]))
                next_idx += 1
        return 'FAIL', 'runner exited prematurely (%d/%d tests done)' % (next_idx, len(tests))
    finally:
        if proc is not None:
            _kill(proc)
            try:
                proc.stdout.close()
            except Exception:
                pass
        shutil.rmtree(tmp, ignore_errors=True)


def _short(x):
    try:
        r = repr(x)
    except Exception:
        r = '?'
    return r if len(r) <= 200 else r[:200] + '...'


def verify_detail(task_id, code):
    """Like verify() but returns (verdict, explanation)."""
    try:
        data = _load_data()
        task = data.get(task_id)
        if task is None:
            return 'FAIL', 'unknown task id'
        if not isinstance(code, str):
            return 'FAIL', 'code is not a string'
        return _run(task, code)
    except Exception as e:  # the grader itself must never raise
        return 'FAIL', 'grader error: %r' % (e,)


def verify(task_id: str, code: str) -> str:
    try:
        verdict, _ = verify_detail(task_id, code)
        return 'PASS' if verdict == 'PASS' else 'FAIL'
    except BaseException:
        return 'FAIL'


if __name__ == '__main__':
    # usage: python3 verifier.py TASK_ID FILE
    tid, path = sys.argv[1], sys.argv[2]
    with open(path) as f:
        src = f.read()
    print(*verify_detail(tid, src))
