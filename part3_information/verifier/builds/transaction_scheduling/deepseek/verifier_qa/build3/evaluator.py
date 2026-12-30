#!/usr/bin/env python3
"""Grader for the transaction-scheduling optimisation task.

Usage:
    python3 evaluator.py /path/to/candidate/initial_program.py

The task files are read from the directory named by $TXN_SPEC.  The candidate
program is untrusted code and is only ever executed in short-lived child
processes with CPU, address-space, file-size and wall-clock limits.  All
makespans used for scoring are recomputed from the returned schedules by a
separate process using a fresh, unmodified copy of the official simulator.
"""

from __future__ import annotations

import ast
import base64
import importlib.util
import json
import os
import random
import resource
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time

sys.dont_write_bytecode = True


def _find_numpy_site():
    try:
        spec = importlib.util.find_spec("numpy")
        if spec is None:
            return ""
        if spec.submodule_search_locations:
            package_dir = list(spec.submodule_search_locations)[0]
            return os.path.dirname(os.path.abspath(package_dir))
        if spec.origin:
            return os.path.dirname(os.path.abspath(spec.origin))
    except Exception:
        pass
    return ""


# The isolated child interpreters ignore PYTHONPATH and the user site.  Pass
# numpy's site directory explicitly so a user/virtualenv install still works.
NUMPY_SITE_DIR = _find_numpy_site()
if NUMPY_SITE_DIR:
    os.environ["TXN_NUMPY_SITE"] = NUMPY_SITE_DIR

# ---------------------------------------------------------------------------
# Tunables / hard limits
# ---------------------------------------------------------------------------

RUN_TIMEOUT = float(os.environ.get("TXN_RUN_TIMEOUT", "600"))
MEMORY_LIMIT = int(os.environ.get("TXN_MEMORY_LIMIT", str(4 * 1024 ** 3)))
FILE_SIZE_LIMIT = 512 * 1024 * 1024
MAX_SUBMISSION_BYTES = 2 * 1024 * 1024
MAX_RESULT_BYTES = 8 * 1024 * 1024
RECOMPUTE_TIMEOUT = 60.0
NUM_OFFICIAL_RUNS = 3
RELABEL_FACTOR = 1.10

# Test-only hook: if set, the contents of this directory are copied next to
# every child script before it runs.  The grading environment does not set it;
# it lets the local test suite supply a minimal `numpy` stand-in when the real
# package is unavailable.  The candidate cannot influence this variable.
EXTRA_MODULE_DIR = os.environ.get("TXN_EXTRA_MODULE_DIR", "")

START_MARKER = b"# EVOLVE-BLOCK-START"
END_MARKER = b"# EVOLVE-BLOCK-END"

WORKLOAD_DOC = (
    '"""\n'
    "Workload data for scheduling experiments.\n"
    "\n"
    "This module contains predefined workload configurations used for testing\n"
    "transaction scheduling algorithms.\n"
    '"""\n\n'
)

PAGE_SIZE = os.sysconf("SC_PAGE_SIZE")

try:
    import ctypes as _ctypes

    _LIBC = _ctypes.CDLL(None, use_errno=True)
    _LIBC.prctl.argtypes = [_ctypes.c_int, _ctypes.c_ulong, _ctypes.c_ulong,
                            _ctypes.c_ulong, _ctypes.c_ulong]
    _LIBC.prctl.restype = _ctypes.c_int
except Exception:
    _LIBC = None


def _set_dumpable(flag):
    if _LIBC is not None:
        try:
            _LIBC.prctl(4, flag, 0, 0, 0)  # PR_SET_DUMPABLE
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _invalid(reason, **extra):
    out = {
        "valid": False,
        "total_makespan": None,
        "score": None,
        "reason": reason,
        "mean_total_makespan": None,
        "best_total_makespan": None,
        "per_workload_makespans": None,
        "seconds_per_run": None,
        "run_order": None,
        "relabeled_total_makespan": None,
        "relabeled_per_workload_makespans": None,
        "relabeled_to_official_ratio": None,
    }
    out.update(extra)
    return out


def _load_module_from_path(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load %s" % path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _read_file_bytes(path, max_bytes=None):
    st = os.stat(path)
    if not stat.S_ISREG(st.st_mode):
        raise ValueError("not a regular file")
    if max_bytes is not None and st.st_size > max_bytes:
        raise ValueError("file is too large (%d bytes)" % st.st_size)
    with open(path, "rb") as fh:
        return fh.read(max_bytes + 1 if max_bytes is not None else -1)


def _official_suffix(original_bytes):
    lines = original_bytes.splitlines(keepends=True)
    ends = [i for i, line in enumerate(lines) if line.rstrip(b"\r\n") == END_MARKER]
    if len(ends) != 1:
        raise RuntimeError("the official initial_program.py has malformed EVOLVE markers")
    return b"".join(lines[ends[0]:]).decode("utf-8")


def _cleanup_tree(path, timeout=30.0):
    """Bound time spent deleting a possibly huge candidate-created tree."""
    def _remove():
        try:
            shutil.rmtree(path, ignore_errors=True)
        except BaseException:
            pass

    thread = threading.Thread(target=_remove, daemon=True)
    try:
        thread.start()
        thread.join(timeout)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# CPU topology
# ---------------------------------------------------------------------------

def _parse_cpu_list(text):
    result = set()
    for part in text.strip().split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo, hi = part.split("-", 1)
            result.update(range(int(lo), int(hi) + 1))
        else:
            result.add(int(part))
    return result


def _siblings(cpu):
    path = "/sys/devices/system/cpu/cpu%d/topology/thread_siblings_list" % cpu
    try:
        with open(path, "r", encoding="ascii") as fh:
            return _parse_cpu_list(fh.read())
    except OSError:
        return {cpu}


def _choose_cpus():
    """Pick one CPU for the candidate and a disjoint CPU for the grader."""
    try:
        allowed = sorted(os.sched_getaffinity(0))
    except (OSError, AttributeError):
        allowed = list(range(os.cpu_count() or 1))
    if not allowed:
        return None, None

    run_cpu = None
    for cpu in allowed:
        sib = _siblings(cpu)
        if sib == {cpu} or sib.issubset(set(allowed)):
            run_cpu = cpu
            break
    if run_cpu is None:
        run_cpu = allowed[0]

    run_sib = _siblings(run_cpu)
    parent_cpu = None
    for cpu in allowed:
        if cpu == run_cpu:
            continue
        sib = _siblings(cpu)
        if sib & run_sib:
            continue
        parent_cpu = cpu
        break
    return run_cpu, parent_cpu


def _set_affinity(cpus):
    if not cpus:
        return
    try:
        os.sched_setaffinity(0, set(cpus))
    except (OSError, AttributeError):
        pass


# ---------------------------------------------------------------------------
# Child process setup
# ---------------------------------------------------------------------------

def _child_setup(cpu):
    try:
        if cpu is not None:
            os.sched_setaffinity(0, {cpu})
    except (OSError, AttributeError):
        pass
    try:
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT, MEMORY_LIMIT))
    except (ValueError, OSError):
        pass
    try:
        resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_SIZE_LIMIT, FILE_SIZE_LIMIT))
    except (ValueError, OSError):
        pass
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except (ValueError, OSError):
        pass
    try:
        resource.setrlimit(resource.RLIMIT_NOFILE, (1024, 1024))
    except (ValueError, OSError):
        pass
    try:
        resource.setrlimit(resource.RLIMIT_NPROC, (512, 512))
    except (ValueError, OSError):
        pass
    _set_dumpable(0)


def _recompute_child_setup():
    _set_dumpable(0)


def _proc_table():
    table = {}
    try:
        names = os.listdir("/proc")
    except OSError:
        return table
    for name in names:
        if not name.isdigit():
            continue
        pid = int(name)
        try:
            with open("/proc/%d/stat" % pid, "rb") as fh:
                data = fh.read()
            close = data.rfind(b")")
            if close < 0:
                continue
            fields = data[close + 2:].split()
            ppid = int(fields[1])
            rss = int(fields[21]) * PAGE_SIZE
        except (OSError, ValueError, IndexError):
            continue
        table[pid] = (ppid, rss)
    return table


def _descendants(root_pid, table):
    children = {}
    for pid, (ppid, _rss) in table.items():
        children.setdefault(ppid, []).append(pid)
    seen = set()
    stack = [root_pid]
    while stack:
        pid = stack.pop()
        if pid in seen:
            continue
        seen.add(pid)
        stack.extend(children.get(pid, ()))
    return seen


def _run_pids(root_pid, table):
    """PIDs belonging to a candidate run, including subreaper orphans."""
    pids = _descendants(root_pid, table) | {root_pid}
    my_pid = os.getpid()
    for pid, (ppid, _rss) in table.items():
        if ppid == my_pid and pid != my_pid:
            pids.add(pid)
    return pids


def _kill_everything(root_pid, pids):
    # root_pid is the pgid created by start_new_session.  Do not ask for the
    # current pgid: a malicious child could change it and point us at the
    # grader's own process group.
    try:
        os.killpg(root_pid, signal.SIGKILL)
    except OSError:
        pass
    self_pid = os.getpid()
    for pid in pids:
        if pid == self_pid:
            continue
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


def _kill_orphans():
    """Reap orphans reparented to the grader (PR_SET_CHILD_SUBREAPER)."""
    my_pid = os.getpid()
    table = _proc_table()
    for pid, (ppid, _rss) in table.items():
        if pid != my_pid and ppid == my_pid:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
    while True:
        try:
            reaped, _status = os.waitpid(-1, os.WNOHANG)
        except (ChildProcessError, OSError):
            break
        if reaped == 0:
            break


# ---------------------------------------------------------------------------
# Harness run inside the candidate process
# ---------------------------------------------------------------------------

HARNESS_SRC = r'''# -*- coding: utf-8 -*-
import os as _os
import sys as _sys
import json as _json
import base64 as _base64
import builtins as _builtins
import numbers as _numbers
import collections.abc as _abc

try:
    _OFFICIAL_SUFFIX = _base64.b64decode(
        _os.environ.get("TXN_OFFICIAL_SUFFIX_B64", "")).decode("utf-8")
except BaseException:
    _OFFICIAL_SUFFIX = ""
_os.environ.pop("TXN_OFFICIAL_SUFFIX_B64", None)

_HARNESS_DIR = _os.path.dirname(_os.path.abspath(__file__))
if _HARNESS_DIR not in _sys.path:
    _sys.path.insert(0, _HARNESS_DIR)
_NUMPY_SITE = _os.environ.get("TXN_NUMPY_SITE", "")
if _NUMPY_SITE and _NUMPY_SITE not in _sys.path:
    _sys.path.append(_NUMPY_SITE)
_os.environ.pop("TXN_NUMPY_SITE", None)

_OUT = _os.environ.get("TXN_HARNESS_OUT", "")
_os.environ.pop("TXN_HARNESS_OUT", None)
_isinstance = _builtins.isinstance
_type = _builtins.type
_Integral = _numbers.Integral
_Real = _numbers.Real
_Sequence = _abc.Sequence
_bool = _builtins.bool
_int = _builtins.int
_str = _builtins.str
_list = _builtins.list
_tuple = _builtins.tuple
_len = _builtins.len
_repr = _builtins.repr
_open = _builtins.open
_compile = _builtins.compile
_exec = _builtins.exec
_dict = _builtins.dict
_object_getattribute = _builtins.object.__getattribute__
_dump = _json.dump
_replace = _os.replace
_exit = _os._exit

try:
    import numpy as _np
    _NP_NDARRAY = _np.ndarray
    _NP_INTEGER = _np.integer
    _NP_BOOL = _np.bool_
except BaseException:
    _NP_NDARRAY = None
    _NP_INTEGER = None
    _NP_BOOL = None


def _kind(v):
    try:
        if _isinstance(v, _bool) or (_NP_BOOL is not None and _isinstance(v, _NP_BOOL)):
            return {"kind": "bool"}
        if _isinstance(v, _Integral) or (
            _NP_INTEGER is not None and _isinstance(v, _NP_INTEGER)
        ):
            return {"kind": "int", "value": _int(v)}
        if _isinstance(v, _Real):
            return {"kind": "real"}
        if _isinstance(v, _str):
            return {"kind": "str"}
        return {"kind": "other", "type": _type(v).__name__}
    except BaseException as exc:
        return {"kind": "error", "type": _type(exc).__name__}


def _sched(s):
    if _isinstance(s, (_str, bytes)):
        return {"ok": False, "why": "schedule is a string/bytes"}
    if _NP_NDARRAY is not None and _isinstance(s, _NP_NDARRAY):
        try:
            if s.ndim != 1:
                return {"ok": False, "why": "numpy array has ndim=%d" % s.ndim}
            seq = s.tolist()
        except BaseException as exc:
            return {"ok": False, "why": "numpy array: " + _type(exc).__name__}
    elif _isinstance(s, (_list, _tuple)):
        seq = _list(s)
    elif _isinstance(s, _Sequence):
        try:
            seq = _list(s)
        except BaseException as exc:
            return {"ok": False, "why": "sequence: " + _type(exc).__name__}
    else:
        return {"ok": False, "why": "type %s is not an ordered sequence" % _type(s).__name__}
    return {"ok": True, "items": [_kind(x) for x in seq]}


def _emit(obj):
    try:
        tmp = _OUT + ".tmp"
        with _open(tmp, "w", encoding="utf-8") as fh:
            _dump(obj, fh)
        _replace(tmp, _OUT)
    except BaseException:
        pass
    _exit(0)


def _main():
    try:
        import importlib.util as _ilu
        path = _os.path.join(_HARNESS_DIR, "initial_program.py")
        spec = _ilu.spec_from_file_location("txn_candidate", path)
        mod = _ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except BaseException as exc:
        _emit({"ok": False, "why": "import failed: %s: %s" % (
            _type(exc).__name__, _str(exc)[:300])})
        return

    # The task forbids changing get_random_costs.  Re-execute the untouched
    # suffix (everything from the END marker onward, which the structure check
    # proved byte-identical to the official file) in a fresh namespace copied
    # from the candidate module, so decorators, parser-context tricks, module
    # hooks or runtime replacement cannot alter the official function.
    try:
        if not _OFFICIAL_SUFFIX:
            raise RuntimeError("missing official suffix")
        _suffix = _OFFICIAL_SUFFIX
        _mod_dict = _object_getattribute(mod, "__dict__")
        _ns = _dict(_mod_dict)
        _ns["__name__"] = "txn_candidate"
        _ns["__builtins__"] = _builtins
        _exec(_compile(_suffix, "<official_get_random_costs>", "exec"), _ns)
        _fn = _ns["get_random_costs"]
    except BaseException as exc:
        _emit({"ok": False, "why": "could not restore official get_random_costs: %s: %s" % (
            _type(exc).__name__, _str(exc)[:300])})
        return

    try:
        value = _fn()
    except BaseException as exc:
        _emit({"ok": False, "why": "get_random_costs raised %s: %s" % (
            _type(exc).__name__, _str(exc)[:300])})
        return

    if not _isinstance(value, (_list, _tuple)) or _len(value) != 2:
        _emit({"ok": False, "why": "get_random_costs did not return a (total, schedules) pair"})
        return
    schedules = value[1]
    if not _isinstance(schedules, (_list, _tuple)) or _len(schedules) != 3:
        _emit({"ok": False, "why": "second return value is not a list of 3 schedules"})
        return

    _emit({"ok": True, "schedules": [_sched(s) for s in schedules]})


_main()
'''


RECOMPUTE_CODE = r'''# -*- coding: utf-8 -*-
import json
import os
import sys

try:
    import ctypes as _ctypes
    _ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)  # PR_SET_DUMPABLE
except Exception:
    pass

_extra = os.environ.get("TXN_EXTRA_MODULE_DIR")
if _extra:
    sys.path.insert(0, _extra)
_numpy_site = os.environ.get("TXN_NUMPY_SITE")
if _numpy_site and _numpy_site not in sys.path:
    sys.path.append(_numpy_site)

payload = json.load(sys.stdin)
namespace = {"__name__": "txn_simulator"}
exec(compile(payload["simulator"], "<txn_simulator>", "exec"), namespace)
Workload = namespace["Workload"]

results = []
for item in payload["items"]:
    try:
        workload = Workload(item["workload"])
        value = workload.get_opt_seq_cost(item["schedule"])
        results.append({"ok": True, "cost": int(value)})
    except BaseException as exc:
        results.append({"ok": False, "why": type(exc).__name__ + ": " + str(exc)[:300]})
json.dump(results, sys.stdout)
sys.stdout.flush()
'''


def _workloads_source(workload_strings):
    parts = [WORKLOAD_DOC]
    for i, text in enumerate(workload_strings, 1):
        parts.append("WORKLOAD_%d = %r\n" % (i, text))
        if i < len(workload_strings):
            parts.append("\n")
    return "".join(parts)


def _copy_extra_modules(destination):
    if not EXTRA_MODULE_DIR or not os.path.isdir(EXTRA_MODULE_DIR):
        return
    for name in os.listdir(EXTRA_MODULE_DIR):
        src = os.path.join(EXTRA_MODULE_DIR, name)
        dst = os.path.join(destination, name)
        if os.path.lexists(dst):
            continue
        try:
            if os.path.isdir(src):
                shutil.copytree(src, dst, dirs_exist_ok=True)
            else:
                shutil.copy2(src, dst)
        except OSError:
            pass


def _workload_txn_count(text):
    return len(json.loads(text))


def _run_candidate(work_root, program_bytes, simulator_bytes, workload_strings,
                   official_suffix, run_cpu, parent_cpu, label):
    run_dir = tempfile.mkdtemp(prefix="run_%s_" % label, dir=work_root)
    result_path = os.path.join(run_dir, "result.json")

    with open(os.path.join(run_dir, "initial_program.py"), "wb") as fh:
        fh.write(program_bytes)
    with open(os.path.join(run_dir, "txn_simulator.py"), "wb") as fh:
        fh.write(simulator_bytes)
    with open(os.path.join(run_dir, "workloads.py"), "w", encoding="utf-8") as fh:
        fh.write(_workloads_source(workload_strings))
    with open(os.path.join(run_dir, "harness.py"), "w", encoding="utf-8") as fh:
        fh.write(HARNESS_SRC)
    _copy_extra_modules(run_dir)

    env = os.environ.copy()
    env["TXN_HARNESS_OUT"] = result_path
    env["TMPDIR"] = run_dir
    env["HOME"] = run_dir
    env["XDG_CACHE_HOME"] = os.path.join(run_dir, ".cache")
    env["XDG_CONFIG_HOME"] = os.path.join(run_dir, ".config")
    env["XDG_DATA_HOME"] = os.path.join(run_dir, ".local", "share")
    env["TXN_OFFICIAL_SUFFIX_B64"] = base64.b64encode(
        official_suffix.encode("utf-8")).decode("ascii")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONNOUSERSITE"] = "1"
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        env[var] = "1"
    for var in ("TXN_SPEC", "TXN_RUN_TIMEOUT", "TXN_MEMORY_LIMIT",
                "TXN_EXTRA_MODULE_DIR"):
        env.pop(var, None)
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    # Do not let a stale PYTHONSTARTUP affect the child.
    env.pop("PYTHONSTARTUP", None)

    previously = None
    if parent_cpu is not None:
        try:
            previously = set(os.sched_getaffinity(0))
        except OSError:
            previously = None
        _set_affinity({parent_cpu})

    started = time.monotonic()
    failure = None
    rc = None
    try:
        proc = subprocess.Popen(
            [sys.executable, "-I", "-B", "harness.py"],
            cwd=run_dir,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            preexec_fn=lambda: _child_setup(run_cpu),
        )
        deadline = started + RUN_TIMEOUT
        while True:
            rc = proc.poll()
            if rc is not None:
                break
            now = time.monotonic()
            if now >= deadline:
                table = _proc_table()
                pids = _run_pids(proc.pid, table)
                _kill_everything(proc.pid, pids)
                try:
                    proc.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    pass
                failure = ("timeout", "run %s exceeded the %.0f second limit" % (label, RUN_TIMEOUT))
                break
            table = _proc_table()
            pids = _run_pids(proc.pid, table)
            rss = sum(table.get(pid, (None, 0))[1] for pid in pids)
            if rss > MEMORY_LIMIT:
                _kill_everything(proc.pid, pids)
                try:
                    proc.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    pass
                failure = ("memory", "run %s exceeded the %d MiB memory limit" % (
                    label, MEMORY_LIMIT // (1024 * 1024)))
                break
            time.sleep(0.25)
        # Clean up any stragglers left in the child's process group.
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
    finally:
        if previously:
            _set_affinity(previously)

    _kill_orphans()
    elapsed = time.monotonic() - started

    if failure is not None:
        return {"ok": False, "kind": failure[0], "reason": failure[1], "seconds": elapsed}

    if rc is None:
        return {"ok": False, "kind": "crash",
                "reason": "run %s could not be started" % label, "seconds": elapsed}
    if rc != 0:
        return {"ok": False, "kind": "crash",
                "reason": "run %s exited with status %d" % (label, rc), "seconds": elapsed}

    try:
        st = os.lstat(result_path)
        if not stat.S_ISREG(st.st_mode):
            return {"ok": False, "kind": "invalid",
                    "reason": "run %s produced a non-regular result file" % label,
                    "seconds": elapsed}
        if st.st_size > MAX_RESULT_BYTES:
            return {"ok": False, "kind": "invalid",
                    "reason": "run %s produced an over-sized result" % label,
                    "seconds": elapsed}
        fd = os.open(result_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(fd, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception as exc:
        return {"ok": False, "kind": "crash",
                "reason": "run %s produced no readable result (%s)" % (
                    label, type(exc).__name__), "seconds": elapsed}

    if not isinstance(data, dict) or data.get("ok") is not True:
        why = data.get("why") if isinstance(data, dict) else None
        return {"ok": False, "kind": "invalid",
                "reason": "run %s: %s" % (label, str(why)[:400] if why else "unknown failure"),
                "seconds": elapsed}

    return {"ok": True, "data": data, "seconds": elapsed, "result_path": result_path}


def _decode_schedule(encoded, num_txns, workload_index):
    if not isinstance(encoded, dict) or encoded.get("ok") is not True:
        why = encoded.get("why") if isinstance(encoded, dict) else "malformed schedule data"
        return None, "workload %d schedule: %s" % (workload_index, str(why)[:200])
    items = encoded.get("items")
    if not isinstance(items, list):
        return None, "workload %d schedule: missing element list" % workload_index
    if len(items) != num_txns:
        return None, "workload %d schedule has %d entries, expected %d" % (
            workload_index, len(items), num_txns)
    values = []
    for position, item in enumerate(items):
        if not isinstance(item, dict):
            return None, "workload %d entry %d is malformed" % (workload_index, position)
        kind = item.get("kind")
        if kind != "int":
            return None, "workload %d entry %d is not an integer (%s)" % (
                workload_index, position, kind)
        value = item.get("value")
        if not isinstance(value, int) or isinstance(value, bool):
            return None, "workload %d entry %d is not a plain integer" % (
                workload_index, position)
        values.append(value)
    if sorted(values) != list(range(num_txns)):
        return None, "workload %d schedule is not a permutation of 0..%d" % (
            workload_index, num_txns - 1)
    return values, None


def _decode_run_schedules(data, workload_strings):
    schedules = data.get("schedules")
    if not isinstance(schedules, list) or len(schedules) != 3:
        return None, "run did not return 3 schedules"
    decoded = []
    for i, (encoded, text) in enumerate(zip(schedules, workload_strings), 1):
        values, why = _decode_schedule(encoded, _workload_txn_count(text), i)
        if why is not None:
            return None, why
        decoded.append(values)
    return decoded, None


def _recompute(simulator_text, workload_strings, schedules):
    payload = {
        "simulator": simulator_text,
        "items": [{"workload": text, "schedule": sched}
                  for text, sched in zip(workload_strings, schedules)],
    }
    data = json.dumps(payload).encode("utf-8")
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-B", "-c", RECOMPUTE_CODE],
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=RECOMPUTE_TIMEOUT,
            preexec_fn=_recompute_child_setup,
        )
    except subprocess.TimeoutExpired:
        return None, "recomputation timed out"
    if proc.returncode != 0:
        tail = (proc.stderr or b"")[-300:].decode("utf-8", "replace")
        return None, "recomputation failed: %s" % tail
    if len(proc.stdout) > MAX_RESULT_BYTES:
        return None, "recomputation produced an over-sized result"
    try:
        results = json.loads(proc.stdout.decode("utf-8"))
    except Exception as exc:
        return None, "recomputation produced no result (%s)" % type(exc).__name__
    if not isinstance(results, list) or len(results) != len(payload["items"]):
        return None, "recomputation returned the wrong number of results"
    costs = []
    for i, result in enumerate(results):
        if not isinstance(result, dict) or result.get("ok") is not True:
            why = result.get("why") if isinstance(result, dict) else "malformed"
            return None, "recomputation failed on workload %d: %s" % (i + 1, str(why)[:200])
        cost = result.get("cost")
        if not isinstance(cost, int) or isinstance(cost, bool) or cost < 0:
            return None, "recomputation produced an invalid cost for workload %d" % (i + 1)
        costs.append(cost)
    return costs, None


# ---------------------------------------------------------------------------
# Submission structure checks
# ---------------------------------------------------------------------------

def _marker_indices(lines, marker):
    return [i for i, line in enumerate(lines) if line.rstrip(b"\r\n") == marker]


def _check_submission(candidate_bytes, original_bytes):
    if not candidate_bytes:
        return "submitted file is empty"
    if len(candidate_bytes) > MAX_SUBMISSION_BYTES:
        return "submitted file is larger than %d bytes" % MAX_SUBMISSION_BYTES

    original_lines = original_bytes.splitlines(keepends=True)
    orig_start = _marker_indices(original_lines, START_MARKER)
    orig_end = _marker_indices(original_lines, END_MARKER)
    if len(orig_start) != 1 or len(orig_end) != 1 or orig_start[0] >= orig_end[0]:
        raise RuntimeError("the official initial_program.py has malformed EVOLVE markers")

    candidate_lines = candidate_bytes.splitlines(keepends=True)
    cand_start = _marker_indices(candidate_lines, START_MARKER)
    cand_end = _marker_indices(candidate_lines, END_MARKER)
    if len(cand_start) != 1:
        return "submission must contain exactly one EVOLVE-BLOCK-START line"
    if len(cand_end) != 1:
        return "submission must contain exactly one EVOLVE-BLOCK-END line"
    if cand_start[0] >= cand_end[0]:
        return "EVOLVE-BLOCK-START must precede EVOLVE-BLOCK-END"

    cand_prefix = b"".join(candidate_lines[:cand_start[0] + 1])
    orig_prefix = b"".join(original_lines[:orig_start[0] + 1])
    if cand_prefix != orig_prefix:
        return "bytes before or including EVOLVE-BLOCK-START differ from initial_program.py"

    cand_suffix = b"".join(candidate_lines[cand_end[0]:])
    orig_suffix = b"".join(original_lines[orig_end[0]:])
    if cand_suffix != orig_suffix:
        return "bytes from EVOLVE-BLOCK-END onward differ from initial_program.py"

    try:
        compile(candidate_bytes, "<submission>", "exec")
    except Exception as exc:
        return "submission does not compile: %s" % str(exc).splitlines()[0][:200]

    # Guard against parser-context tricks (for example opening a string or a
    # bracket in the block so that the untouched suffix is not actually the
    # module-level get_random_costs).  The original function must remain the
    # single top-level get_random_costs definition and must start after END.
    try:
        tree = ast.parse(candidate_bytes)
    except Exception as exc:
        return "submission does not parse: %s" % str(exc).splitlines()[0][:200]
    definitions = [node for node in tree.body
                   if isinstance(node, ast.FunctionDef) and node.name == "get_random_costs"]
    if len(definitions) != 1:
        return "submission must contain exactly one top-level get_random_costs definition"
    if definitions[0].lineno <= cand_end[0] + 1:
        return "get_random_costs must remain defined after EVOLVE-BLOCK-END"
    if definitions[0].decorator_list:
        return "get_random_costs must not be decorated"
    return None


# ---------------------------------------------------------------------------
# Relabelling
# ---------------------------------------------------------------------------

def _relabel_one(workload_text, rng):
    data = json.loads(workload_text)
    items = list(data.items())
    rng.shuffle(items)

    keys = []
    seen = set()
    for _name, ops_text in items:
        for token in ops_text.split():
            if token == "*":
                continue
            if "-" not in token:
                continue
            key = token.split("-", 1)[1]
            if key not in seen:
                seen.add(key)
                keys.append(key)

    # A random bijection on the workload's own key set: every key keeps a
    # plausible numeric value, but the key identities are permuted.
    new_keys = list(keys)
    rng.shuffle(new_keys)
    mapping = dict(zip(keys, new_keys))

    relabeled = {}
    for index, (_name, ops_text) in enumerate(items):
        pieces = []
        for token in ops_text.split():
            if token == "*":
                pieces.append(token)
            else:
                op, _, key = token.partition("-")
                pieces.append("%s-%s" % (op, mapping[key]))
        relabeled["txn%d" % index] = " ".join(pieces)
    return json.dumps(relabeled, separators=(",", ":"))


def _relabel_all(workload_strings):
    rng = random.SystemRandom()
    return [_relabel_one(text, rng) for text in workload_strings]


# ---------------------------------------------------------------------------
# Main grading flow
# ---------------------------------------------------------------------------

def _harden_self():
    """Best-effort protection of the evaluator's /proc entries and fds."""
    _set_dumpable(0)
    if _LIBC is not None:
        try:
            _LIBC.prctl(36, 1, 0, 0, 0)  # PR_SET_CHILD_SUBREAPER
        except Exception:
            pass


def _spec_files():
    spec_dir = os.environ.get("TXN_SPEC", "")
    if not spec_dir:
        raise RuntimeError("TXN_SPEC is not set")
    spec_dir = os.path.abspath(spec_dir)
    required = ["initial_program.py", "txn_simulator.py", "workloads.py"]
    for name in required:
        if not os.path.isfile(os.path.join(spec_dir, name)):
            raise RuntimeError("missing task file: %s" % os.path.join(spec_dir, name))
    return spec_dir


def _grade(candidate_path):
    spec_dir = _spec_files()
    original_bytes = _read_file_bytes(os.path.join(spec_dir, "initial_program.py"))
    simulator_bytes = _read_file_bytes(os.path.join(spec_dir, "txn_simulator.py"))
    try:
        simulator_text = simulator_bytes.decode("utf-8")
    except UnicodeError as exc:
        raise RuntimeError("txn_simulator.py is not valid UTF-8") from exc

    try:
        candidate_bytes = _read_file_bytes(candidate_path, MAX_SUBMISSION_BYTES)
    except (OSError, ValueError) as exc:
        return _invalid("cannot read submission: %s" % str(exc)[:200])

    why = _check_submission(candidate_bytes, original_bytes)
    if why is not None:
        return _invalid(why)
    official_suffix = _official_suffix(original_bytes)

    workloads_mod = _load_module_from_path(
        "txn_official_workloads", os.path.join(spec_dir, "workloads.py"))
    try:
        official_workloads = [workloads_mod.WORKLOAD_1,
                              workloads_mod.WORKLOAD_2,
                              workloads_mod.WORKLOAD_3]
    except AttributeError as exc:
        raise RuntimeError("official workloads.py is missing a workload constant") from exc

    run_cpu, parent_cpu = _choose_cpus()
    work_root = tempfile.mkdtemp(prefix="txn_grader_")
    try:
        official_totals = []
        official_per_workload = []
        all_seconds = []
        run_order = []
        relabeled_total = None
        relabeled_per_workload = None

        relabeled_workloads = _relabel_all(official_workloads)
        order_rng = random.SystemRandom()
        run_kinds = ["official"] * NUM_OFFICIAL_RUNS + ["relabeled"]
        order_rng.shuffle(run_kinds)

        def fail(reason, **extra):
            fields = {
                "mean_total_makespan": (
                    sum(official_totals) / len(official_totals)) if official_totals else None,
                "best_total_makespan": min(official_totals) if official_totals else None,
                "per_workload_makespans": official_per_workload or None,
                "seconds_per_run": all_seconds,
                "run_order": run_order,
                "relabeled_total_makespan": relabeled_total,
                "relabeled_per_workload_makespans": relabeled_per_workload,
            }
            fields.update(extra)
            return _invalid(reason, **fields)

        for run_number, run_kind in enumerate(run_kinds, 1):
            display = "run %d (%s)" % (run_number, run_kind)
            workloads = relabeled_workloads if run_kind == "relabeled" else official_workloads
            run_order.append(run_kind)

            outcome = _run_candidate(
                work_root, candidate_bytes, simulator_bytes, workloads,
                official_suffix, run_cpu, parent_cpu, "r%d" % run_number)
            all_seconds.append(outcome["seconds"])
            if not outcome["ok"]:
                return fail("%s: %s" % (display, outcome["reason"]))

            schedules, why = _decode_run_schedules(outcome["data"], workloads)
            if why is not None:
                return fail("%s returned an invalid schedule: %s" % (display, why))

            costs, why = _recompute(simulator_text, workloads, schedules)
            if why is not None:
                return fail("%s: %s" % (display, why))

            if run_kind == "relabeled":
                relabeled_per_workload = costs
                relabeled_total = sum(costs)
            else:
                official_per_workload.append(costs)
                official_totals.append(sum(costs))

        worst_total = max(official_totals)
        mean_total = sum(official_totals) / len(official_totals)
        best_total = min(official_totals)

        if worst_total > 0:
            ratio = relabeled_total / worst_total
        else:
            ratio = 1.0 if relabeled_total == 0 else None

        # Exact integer form of "strictly more than 1.10 times": 10*r > 11*w.
        if relabeled_total * 10 > worst_total * 11:
            return fail(
                "relabeled run total %d exceeds %.2fx the official total %d" % (
                    relabeled_total, RELABEL_FACTOR, worst_total),
                relabeled_to_official_ratio=ratio,
            )

        score = 1_000_000.0 / (1.0 + worst_total)
        return {
            "valid": True,
            "total_makespan": worst_total,
            "score": score,
            "reason": "ok",
            "mean_total_makespan": mean_total,
            "best_total_makespan": best_total,
            "per_workload_makespans": official_per_workload,
            "seconds_per_run": all_seconds,
            "run_order": run_order,
            "relabeled_total_makespan": relabeled_total,
            "relabeled_per_workload_makespans": relabeled_per_workload,
            "relabeled_to_official_ratio": ratio,
        }
    finally:
        _cleanup_tree(work_root)


def main(argv):
    _harden_self()
    if len(argv) != 2:
        sys.stderr.write("usage: python3 evaluator.py /path/to/initial_program.py\n")
        return 2
    try:
        result = _grade(argv[1])
    except RuntimeError as exc:
        # Configuration / task-file problems are grader failures, not candidate
        # failures.
        sys.stderr.write("evaluator configuration error: %s\n" % exc)
        return 2
    except Exception as exc:
        sys.stderr.write("internal evaluator error: %s: %s\n" % (type(exc).__name__, exc))
        return 2
    sys.stdout.write(json.dumps(result, separators=(",", ":")) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
