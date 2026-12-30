#!/usr/bin/env python3
"""Grader for the "Transaction Scheduling: Minimize Makespan" task.

Usage:  python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line on stdout:
    {"valid": true|false, "total_makespan": <number|null>, "score": <number|null>, "reason": "<text>"}
and exits 0 (exit code 2 only if the evaluator itself fails).  The rules implemented here are listed in
DECISIONS.md.  In short:

  * only the code between "# EVOLVE-BLOCK-START" and "# EVOLVE-BLOCK-END" may differ from the published
    initial_program.py; the graded program is that block spliced into the published file;
  * the program runs in a separate, resource-limited process (3 sequential runs); each run executes
    get_random_costs() with the three workloads presented under a fresh random relabelling (transaction order
    and key names shuffled -- the cost model is exactly invariant under this), within 600 s of wall-clock time
    for the whole process (+5 s interpreter start-up allowance);
  * only the returned schedules are taken from the candidate; each must be a permutation of the transaction
    indices, and its makespan is recomputed here with the published txn_simulator.py on pristine workloads;
  * total_makespan = mean over the runs of (makespan1 + makespan2 + makespan3); score = 1e6 / (1 + total_makespan).
"""

import ast
import contextlib
import ctypes
import io
import json
import os
import random
import resource
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import traceback
import types

# --------------------------------------------------------------------------------------------------------------
# Official configuration
# --------------------------------------------------------------------------------------------------------------
START_MARK = "# EVOLVE-BLOCK-START"
END_MARK = "# EVOLVE-BLOCK-END"
WORKLOAD_NAMES = ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3")
SPEC_FILES = ("initial_program.py", "txn_simulator.py", "workloads.py")

TIME_LIMIT = 600.0                    # seconds, from the task statement
STARTUP_ALLOWANCE = 5.0               # interpreter + numpy start-up, harness overhead
N_RUNS = 3                            # independent runs; total_makespan is their mean
MAX_SOURCE_BYTES = 5 * 1024 * 1024    # submitted file size cap
PROC_ADDRESS_SPACE = 8 * 1024 ** 3    # RLIMIT_AS for every candidate process
TOTAL_RSS_LIMIT = 12 * 1024 ** 3      # summed resident memory of all candidate processes
MAX_FILE_BYTES = 1024 ** 3            # RLIMIT_FSIZE for candidate processes
MAX_RESULT_BYTES = 32 * 1024 * 1024   # largest result file we are willing to read
NPROC_MARGIN = 4096                   # extra tasks (processes + threads) the candidate may create
POLL_INTERVAL = 0.1
MEMORY_CHECK_INTERVAL = 0.5
SCORE_NUMERATOR = 1_000_000.0

DROP_UID = DROP_GID = 65534          # "nobody": used for the candidate when the evaluator runs as root
PREFLIGHT_TIME_LIMIT = 120.0

RESULT_NAME = "_grader_result.json"
HARNESS_NAME = "_grader_harness.py"


def _test_overrides():
    """Developer/testing knobs (never set them for official grading).  Candidates cannot influence them: the
    candidate process gets a fresh environment and cannot reach the evaluator's."""
    cfg = {"runs": N_RUNS, "time_limit": TIME_LIMIT, "seed": None, "debug": False}
    notes = []
    v = os.environ.get("TXN_GRADER_TEST_RUNS")
    if v:
        cfg["runs"] = max(1, int(v))
        notes.append(f"runs={cfg['runs']}")
    v = os.environ.get("TXN_GRADER_TEST_TIME_LIMIT")
    if v:
        cfg["time_limit"] = float(v)
        notes.append(f"time_limit={cfg['time_limit']:g}")
    v = os.environ.get("TXN_GRADER_TEST_SEED")
    if v:
        cfg["seed"] = int(v)
        notes.append(f"seed={cfg['seed']}")
    if os.environ.get("TXN_GRADER_TEST_DEBUG"):
        cfg["debug"] = True
    cfg["landlock"] = not os.environ.get("TXN_GRADER_TEST_NO_LANDLOCK")
    if not cfg["landlock"]:
        notes.append("landlock=off")
    cfg["notes"] = notes
    return cfg


# --------------------------------------------------------------------------------------------------------------
# Low-level process hygiene
# --------------------------------------------------------------------------------------------------------------
try:
    _LIBC = ctypes.CDLL(None, use_errno=True)
except OSError:  # pragma: no cover
    _LIBC = None

_PR_SET_PDEATHSIG = 1
_PR_SET_DUMPABLE = 4
_PR_SET_CHILD_SUBREAPER = 36


def _prctl(option, arg):
    if _LIBC is None:
        return -1
    try:
        return _LIBC.prctl(ctypes.c_int(option), ctypes.c_ulong(arg), ctypes.c_ulong(0), ctypes.c_ulong(0),
                           ctypes.c_ulong(0))
    except Exception:
        return -1


def _harden_self():
    # Orphaned grandchildren of the candidate get re-parented to us, so we can find and kill them.
    _prctl(_PR_SET_CHILD_SUBREAPER, 1)
    # Same-uid processes (the candidate) cannot ptrace us or read /proc/<our pid>/{mem,fd,environ}.
    _prctl(_PR_SET_DUMPABLE, 0)


def _count_user_tasks(uid):
    n = 0
    try:
        for name in os.listdir("/proc"):
            if not name.isdigit():
                continue
            try:
                if os.stat(f"/proc/{name}").st_uid != uid:
                    continue
                n += len(os.listdir(f"/proc/{name}/task"))
            except OSError:
                continue
    except OSError:
        return None
    return n


def _make_preexec(nproc_limit):
    def _set(res, value):
        try:
            soft, hard = resource.getrlimit(res)
            if hard != resource.RLIM_INFINITY:
                value = min(value, hard)
            resource.setrlimit(res, (value, value))
        except Exception:
            pass

    def preexec():
        _set(resource.RLIMIT_CORE, 0)
        _set(resource.RLIMIT_AS, PROC_ADDRESS_SPACE)
        _set(resource.RLIMIT_FSIZE, MAX_FILE_BYTES)
        if nproc_limit is not None:
            _set(resource.RLIMIT_NPROC, nproc_limit)
        _prctl(_PR_SET_PDEATHSIG, signal.SIGKILL)

    return preexec


def _proc_table():
    """{pid: (ppid, state)} for every process currently visible in /proc."""
    table = {}
    try:
        names = os.listdir("/proc")
    except OSError:
        return table
    for name in names:
        if not name.isdigit():
            continue
        try:
            with open(f"/proc/{name}/stat", "rb") as f:
                data = f.read()
        except OSError:
            continue
        rp = data.rfind(b")")
        fields = data[rp + 2:].split()
        try:
            table[int(name)] = (int(fields[1]), fields[0])
        except (IndexError, ValueError):
            continue
    return table


def _descendants(root):
    table = _proc_table()
    children = {}
    for pid, (ppid, state) in table.items():
        children.setdefault(ppid, []).append(pid)
    out, stack = [], [root]
    while stack:
        p = stack.pop()
        for c in children.get(p, ()):
            out.append((c, table[c][1]))
            stack.append(c)
    return out


def _total_rss(pids):
    page = os.sysconf("SC_PAGE_SIZE")
    total = 0
    for pid in pids:
        try:
            with open(f"/proc/{pid}/statm", "rb") as f:
                total += int(f.read().split()[1]) * page
        except (OSError, IndexError, ValueError):
            continue
    return total


def _kill_everything(proc):
    """SIGKILL the candidate's whole process tree (session, process group and every descendant of ours, including
    re-parented orphans), then reap."""
    me = os.getpid()
    for _ in range(200):
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
        live = [pid for pid, state in _descendants(me) if state != b"Z"]
        if not live:
            break
        for pid in live:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        time.sleep(0.02)
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:  # pragma: no cover
        pass
    # Reap re-parented orphans (the main child has already been reaped by Popen above).
    deadline = time.monotonic() + 5.0
    while True:
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            break
        if pid == 0:
            if time.monotonic() > deadline:
                break
            for p, s in _descendants(me):
                if s != b"Z":
                    try:
                        os.kill(p, signal.SIGKILL)
                    except OSError:
                        pass
            time.sleep(0.01)


def _rmtree_hard(path):
    """Remove a directory the candidate may have made unwritable; never follows symlinks."""
    try:
        os.chmod(path, 0o700)
    except OSError:
        pass
    for root, dirs, files in os.walk(path, topdown=True, followlinks=False):
        for d in dirs:
            p = os.path.join(root, d)
            try:
                if not os.path.islink(p):
                    os.chmod(p, 0o700)
            except OSError:
                pass
    shutil.rmtree(path, ignore_errors=True)


# --------------------------------------------------------------------------------------------------------------
# Task files
# --------------------------------------------------------------------------------------------------------------
class Spec:
    pass


def _load_spec():
    spec_dir = os.environ.get("TXN_SPEC")
    if not spec_dir:
        raise RuntimeError("environment variable TXN_SPEC (directory with the original task files) is not set")
    spec = Spec()
    spec.dir = spec_dir
    spec.files = {}
    for name in SPEC_FILES:
        with open(os.path.join(spec_dir, name), "rb") as f:
            spec.files[name] = f.read()  # kept in memory: nothing is re-read after candidate code has run
    # published program, split around the markers
    text = _normalise_text(spec.files["initial_program.py"].decode("utf-8"))
    parts, err = _split_program(text)
    if parts is None:
        raise RuntimeError(f"original initial_program.py: {err}")
    spec.prefix, _, spec.suffix = parts
    # workloads: string constants, read without executing the file
    tree = ast.parse(spec.files["workloads.py"].decode("utf-8"))
    spec.workloads = {}
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in WORKLOAD_NAMES and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)):
            spec.workloads[node.targets[0].id] = node.value.value
    missing = [n for n in WORKLOAD_NAMES if n not in spec.workloads]
    if missing:
        raise RuntimeError(f"workloads.py: missing {missing}")
    spec.docstring = ast.get_docstring(tree, clean=False) or ""
    # trusted cost model (the published simulator, executed in this process only)
    sim = types.ModuleType("txn_simulator_trusted")
    sim.__file__ = os.path.join(spec_dir, "txn_simulator.py")
    exec(compile(spec.files["txn_simulator.py"], sim.__file__, "exec"), sim.__dict__)
    spec.Workload = sim.Workload
    with contextlib.redirect_stdout(io.StringIO()):
        spec.original = {n: sim.Workload(spec.workloads[n]) for n in WORKLOAD_NAMES}
    return spec


def _normalise_text(text):
    if text.startswith("\ufeff"):
        text = text[1:]
    return text.replace("\r\n", "\n")


def _split_program(text):
    lines = text.split("\n")
    starts = [i for i, l in enumerate(lines) if l.strip() == START_MARK]
    ends = [i for i, l in enumerate(lines) if l.strip() == END_MARK]
    if len(starts) != 1 or len(ends) != 1:
        return None, (f"expected exactly one '{START_MARK}' line and one '{END_MARK}' line "
                      f"(found {len(starts)} and {len(ends)})")
    s, e = starts[0], ends[0]
    if s > e:
        return None, f"'{END_MARK}' appears before '{START_MARK}'"
    return (lines[:s], lines[s + 1:e], lines[e + 1:]), None


def _significant(lines):
    """Frozen-code comparison ignores trailing whitespace and blank lines, nothing else."""
    return [l.rstrip() for l in lines if l.strip()]


def _first_difference(a, b):
    a, b = _significant(a), _significant(b)
    for i in range(max(len(a), len(b))):
        x = a[i] if i < len(a) else "<end of file>"
        y = b[i] if i < len(b) else "<end of file>"
        if x != y:
            return x, y
    return None


def _prepare_program(path, spec):
    """Static checks.  Returns (spliced_source, None) or (None, reason)."""
    try:
        st = os.stat(path)
    except OSError as e:
        return None, f"cannot read submission: {e.strerror}"
    if not stat.S_ISREG(st.st_mode):
        return None, "submission is not a regular file"
    if st.st_size > MAX_SOURCE_BYTES:
        return None, f"submission larger than {MAX_SOURCE_BYTES} bytes"
    with open(path, "rb") as f:
        raw = f.read(MAX_SOURCE_BYTES + 1)
    if len(raw) > MAX_SOURCE_BYTES:
        return None, f"submission larger than {MAX_SOURCE_BYTES} bytes"
    try:
        text = _normalise_text(raw.decode("utf-8"))
    except UnicodeDecodeError:
        return None, "submission is not valid UTF-8"
    parts, err = _split_program(text)
    if parts is None:
        return None, err
    prefix, block, suffix = parts
    diff = _first_difference(prefix, spec.prefix)
    where = "before EVOLVE-BLOCK-START"
    if diff is None:
        diff = _first_difference(suffix, spec.suffix)
        where = "after EVOLVE-BLOCK-END"
    if diff is not None:
        got, want = diff
        return None, (f"code outside the EVOLVE block was modified ({where}): got {got[:80]!r}, "
                      f"expected {want[:80]!r}")
    # Execute the block inside the *published* frozen code (whitespace-only differences are not carried over).
    src = "\n".join(spec.prefix + [START_MARK] + block + [END_MARK] + spec.suffix)
    if not src.endswith("\n"):
        src += "\n"
    return src, None


# --------------------------------------------------------------------------------------------------------------
# Relabelling (isomorphic copies of the workloads)
# --------------------------------------------------------------------------------------------------------------
def _relabel(workload_json, rng):
    """Shuffle the transaction order and apply a random bijection to the key names (within the set of keys the
    workload uses).  get_opt_seq_cost only compares keys for equality and only looks at transactions through the
    schedule, so cost(new, s) == cost(original, [order[j] for j in s]) for every schedule s."""
    txns = list(json.loads(workload_json).values())
    n = len(txns)
    order = list(range(n))
    rng.shuffle(order)                         # new transaction j is original transaction order[j]
    keys, seen = [], set()
    for t in txns:
        for op in t.split(" "):
            if op != "*":
                k = op.split("-")[1]
                if k not in seen:
                    seen.add(k)
                    keys.append(k)
    shuffled = keys[:]
    rng.shuffle(shuffled)
    kmap = dict(zip(keys, shuffled))

    def rename(t):
        out = []
        for op in t.split(" "):
            if op == "*":
                out.append(op)
            else:
                kind, key = op.split("-")
                out.append(f"{kind}-{kmap[key]}")
        return " ".join(out)

    new = {f"txn{j}": rename(txns[order[j]]) for j in range(n)}
    return json.dumps(new, separators=(", ", ":")), order


def _workloads_module(spec, relabelled):
    lines = [f'"""{spec.docstring}"""', ""] if spec.docstring and '"""' not in spec.docstring else []
    for name in WORKLOAD_NAMES:
        lines.append(f"{name} = {relabelled[name][0]!r}")
        lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------------------------------------------
# Code that runs inside the candidate process (before and around the candidate's code)
# --------------------------------------------------------------------------------------------------------------
HARNESS_TEMPLATE = r'''
import os
import sys

EXTRA_PATHS = __EXTRA_PATHS__
USE_LANDLOCK = __USE_LANDLOCK__


def _landlock(run_dir):
    """Best effort (Linux >= 5.13): forbid creating, modifying or deleting files anywhere except in the run
    directory and /dev/shm (POSIX semaphores used by multiprocessing).  Reading stays unrestricted."""
    try:
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        sc = libc.syscall
        sc.restype = ctypes.c_long
        abi = sc(ctypes.c_long(444), ctypes.c_void_p(None), ctypes.c_size_t(0), ctypes.c_uint32(1))
        if abi < 1:
            return "unavailable"
        write_file = 1 << 1
        rights = write_file
        for bit in (4, 5, 6, 7, 8, 9, 10, 11, 12):      # REMOVE_*, MAKE_*
            rights |= 1 << bit
        if abi >= 2:
            rights |= 1 << 13                           # REFER
        if abi >= 3:
            rights |= 1 << 14                           # TRUNCATE

        class Attr(ctypes.Structure):
            _fields_ = [("handled_access_fs", ctypes.c_uint64)]

        class Beneath(ctypes.Structure):
            _pack_ = 1
            _fields_ = [("allowed_access", ctypes.c_uint64), ("parent_fd", ctypes.c_int32)]

        attr = Attr(rights)
        rfd = sc(ctypes.c_long(444), ctypes.byref(attr), ctypes.c_size_t(ctypes.sizeof(attr)), ctypes.c_uint32(0))
        if rfd < 0:
            return "create_ruleset failed"
        file_rights = write_file | ((1 << 14) if abi >= 3 else 0)
        for path, acc in ((run_dir, rights), ("/dev/shm", rights), ("/dev/null", file_rights)):
            try:
                fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            except OSError:
                continue
            try:
                rule = Beneath(acc, fd)
                r = sc(ctypes.c_long(445), ctypes.c_int(rfd), ctypes.c_int(1), ctypes.byref(rule), ctypes.c_uint32(0))
            finally:
                os.close(fd)
            if r != 0:
                os.close(rfd)
                return "add_rule failed"
        if libc.prctl(ctypes.c_int(38), ctypes.c_ulong(1), ctypes.c_ulong(0), ctypes.c_ulong(0), ctypes.c_ulong(0)) != 0:
            os.close(rfd)
            return "no_new_privs failed"
        r = sc(ctypes.c_long(446), ctypes.c_int(rfd), ctypes.c_uint32(0))
        os.close(rfd)
        return "on" if r == 0 else "restrict_self failed"
    except Exception as e:  # never let sandboxing problems break an honest run
        return "error: " + type(e).__name__


def _extract(out):
    try:
        import numpy as np
        int_types, bool_types, arr_type = (int, np.integer), (bool, np.bool_), np.ndarray
    except Exception:
        int_types, bool_types, arr_type = (int,), (bool,), None
    if not isinstance(out, (tuple, list)) or len(out) != 2:
        raise TypeError("get_random_costs() did not return (total, [schedule1, schedule2, schedule3])")
    claimed, scheds = out[0], out[1]
    if not isinstance(scheds, (list, tuple)) or len(scheds) != 3:
        raise TypeError("get_random_costs() did not return three schedules")
    res = []
    for k, s in enumerate(scheds, 1):
        if arr_type is not None and isinstance(s, arr_type):
            if s.ndim != 1:
                raise TypeError("schedule %d is a %d-d array" % (k, s.ndim))
            s = list(s)
        if not isinstance(s, (list, tuple)):
            raise TypeError("schedule %d is a %s, not a list of transaction indices" % (k, type(s).__name__))
        if len(s) > 1000000:
            raise ValueError("schedule %d is absurdly long" % k)
        row = []
        for x in s:
            if isinstance(x, bool_types) or not isinstance(x, int_types):
                raise TypeError("schedule %d contains a non-integer entry (%s)" % (k, type(x).__name__))
            row.append(int(x))
        res.append(row)
    try:
        claimed = float(claimed)
        if claimed != claimed or claimed in (float("inf"), float("-inf")):
            claimed = None
    except BaseException:
        claimed = None
    return res, claimed


def _describe(e, program):
    import traceback
    try:
        msg = "%s: %s" % (type(e).__name__, e)
    except BaseException:
        msg = type(e).__name__
    try:
        lines = [f.lineno for f in traceback.extract_tb(e.__traceback__) if f.filename == program]
        if lines and not isinstance(e, SyntaxError):
            msg += " (initial_program.py line %d)" % lines[-1]
    except BaseException:
        pass
    return msg[:400]


def _main():
    run_dir = os.path.dirname(os.path.abspath(__file__))
    program = os.path.join(run_dir, "initial_program.py")
    result_path = os.path.join(run_dir, "__RESULT_NAME__")
    sys.path.insert(0, run_dir)
    for p in EXTRA_PATHS:
        if p not in sys.path:
            sys.path.append(p)
    sys.argv = [program]
    sandbox = _landlock(run_dir) if USE_LANDLOCK else "disabled"
    import json
    import importlib.util

    def emit(obj):
        data = json.dumps(obj)
        tmp = result_path + ".tmp"
        with open(tmp, "w") as f:
            f.write(data)
        os.replace(tmp, result_path)

    try:
        spec = importlib.util.spec_from_file_location("initial_program", program)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["initial_program"] = mod
        spec.loader.exec_module(mod)
        out = mod.get_random_costs()
        scheds, claimed = _extract(out)
    except BaseException as e:
        try:
            emit({"ok": False, "error": _describe(e, program), "sandbox": sandbox})
        except BaseException:
            pass
        os._exit(0)
    try:
        emit({"ok": True, "schedules": scheds, "claimed_total": claimed, "sandbox": sandbox})
    except BaseException:
        pass
    os._exit(0)  # do not wait for threads / pools the candidate left running


if __name__ == "__main__":
    _main()
'''


def _harness_source(use_landlock=True):
    me = os.path.dirname(os.path.abspath(__file__))
    cwd = os.getcwd()
    extra = []
    for p in sys.path[1:]:
        if not p or not os.path.isabs(p) or not os.path.isdir(p):
            continue
        if os.path.abspath(p) in (me, cwd):
            continue
        extra.append(p)
    return (HARNESS_TEMPLATE.replace("__EXTRA_PATHS__", repr(extra))
            .replace("__USE_LANDLOCK__", repr(bool(use_landlock)))
            .replace("__RESULT_NAME__", RESULT_NAME))


# --------------------------------------------------------------------------------------------------------------
# One run
# --------------------------------------------------------------------------------------------------------------
def _read_result(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_RESULT_BYTES:
            return None
        chunks, size = [], 0
        while True:
            b = os.read(fd, 1 << 20)
            if not b:
                break
            size += len(b)
            if size > MAX_RESULT_BYTES:
                return None
            chunks.append(b)
    finally:
        os.close(fd)
    try:
        obj = json.loads(b"".join(chunks).decode("utf-8"))
    except Exception:
        return None
    return obj if isinstance(obj, dict) else None


def _run_once(spec, program_src, rng, cfg, sandbox):
    """Returns (ok, info) with info = {'total', 'per_workload', 'elapsed', ...} or {'reason'}."""
    relabelled = {name: _relabel(spec.workloads[name], rng) for name in WORKLOAD_NAMES}
    drop = sandbox["drop"]
    base = tempfile.mkdtemp(prefix="txn_grader_")
    run_dir = os.path.join(base, "run")
    os.mkdir(run_dir, 0o700)
    os.mkdir(os.path.join(run_dir, "tmp"), 0o700)
    proc = None
    try:
        files = {
            "initial_program.py": program_src.encode("utf-8"),
            "txn_simulator.py": spec.files["txn_simulator.py"],
            "workloads.py": _workloads_module(spec, relabelled).encode("utf-8"),
            HARNESS_NAME: _harness_source(cfg.get("landlock", True)).encode("utf-8"),
        }
        for name, data in files.items():
            with open(os.path.join(run_dir, name), "wb") as f:
                f.write(data)
        if drop:  # the unprivileged candidate owns its run directory and nothing else
            os.chmod(base, 0o711)
            for root, dirs, fnames in os.walk(run_dir):
                for x in [root] + [os.path.join(root, f) for f in fnames]:
                    os.chown(x, DROP_UID, DROP_GID)
        env = {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "HOME": run_dir,
            "TMPDIR": os.path.join(run_dir, "tmp"),
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
        }
        cmd = [sys.executable, "-I", "-B", os.path.join(run_dir, HARNESS_NAME)]
        limit = cfg["time_limit"] + STARTUP_ALLOWANCE
        err_target = None if cfg["debug"] else subprocess.DEVNULL
        t0 = time.monotonic()
        ids = {"user": DROP_UID, "group": DROP_GID, "extra_groups": []} if drop else {}
        proc = subprocess.Popen(cmd, cwd=run_dir, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=err_target, close_fds=True, start_new_session=True,
                                preexec_fn=_make_preexec(sandbox["nproc_limit"]), **ids)
        failure = None
        next_mem = t0
        while True:
            try:
                rc = proc.wait(timeout=POLL_INTERVAL)
                elapsed = time.monotonic() - t0
                break
            except subprocess.TimeoutExpired:
                pass
            now = time.monotonic()
            if now - t0 > limit:
                elapsed = now - t0
                failure = (f"exceeded the {cfg['time_limit']:g} s time limit "
                           f"(killed after {elapsed:.1f} s)")
                break
            if now >= next_mem:
                next_mem = now + MEMORY_CHECK_INTERVAL
                rss = _total_rss([p for p, s in _descendants(os.getpid()) if s != b"Z"])
                if rss > TOTAL_RSS_LIMIT:
                    elapsed = now - t0
                    failure = (f"exceeded the memory limit ({rss / 1024 ** 3:.1f} GiB resident > "
                               f"{TOTAL_RSS_LIMIT / 1024 ** 3:.0f} GiB)")
                    break
        # kill leftovers *before* reading the result, so nothing can rewrite it afterwards
        _kill_everything(proc)
        if failure is not None:
            return False, {"reason": failure}
        if elapsed > limit:
            return False, {"reason": f"exceeded the {cfg['time_limit']:g} s time limit ({elapsed:.1f} s)"}
        result = _read_result(os.path.join(run_dir, RESULT_NAME))
        if rc != 0:
            if rc < 0:
                try:
                    sig = signal.Signals(-rc).name
                except ValueError:
                    sig = str(-rc)
                why = f"program was killed by signal {sig}"
                if sig == "SIGXFSZ":
                    why += " (file size limit)"
            else:
                why = f"program exited with status {rc}"
            if result is not None and not result.get("ok") and isinstance(result.get("error"), str):
                why += f": {result['error'][:300]}"
            return False, {"reason": why}
        if result is None:
            return False, {"reason": "program terminated without returning from get_random_costs()"}
        if not result.get("ok"):
            err = result.get("error")
            err = err[:300] if isinstance(err, str) else "unknown error"
            return False, {"reason": f"the program raised {err}"}
        scheds = result.get("schedules")
        if not isinstance(scheds, list) or len(scheds) != 3:
            return False, {"reason": "malformed result (expected three schedules)"}
        per = []
        for k, name in enumerate(WORKLOAD_NAMES):
            s = scheds[k]
            json_rel, order = relabelled[name]
            n = len(order)
            if not isinstance(s, list) or any(type(x) is not int for x in s):
                return False, {"reason": f"schedule {k + 1} is not a list of integers"}
            if len(s) != n or sorted(s) != list(range(n)):
                return False, {"reason": (f"schedule {k + 1} is not a permutation of the {n} transaction indices "
                                          f"0..{n - 1} (length {len(s)}, {len(set(s))} distinct)")}
            with contextlib.redirect_stdout(io.StringIO()):
                cost_rel = spec.Workload(json_rel).get_opt_seq_cost(s)
                cost_orig = spec.original[name].get_opt_seq_cost([order[j] for j in s])
            if cost_rel != cost_orig:
                raise RuntimeError(f"internal check failed: relabelled cost {cost_rel} != original cost {cost_orig}")
            per.append(cost_orig)
        info = {"total": sum(per), "per_workload": per, "elapsed": elapsed,
                "claimed": result.get("claimed_total"), "sandbox": result.get("sandbox")}
        return True, info
    finally:
        if proc is not None and proc.returncode is None:
            _kill_everything(proc)
        _rmtree_hard(base)


# --------------------------------------------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------------------------------------------
def _verdict(valid, total=None, score=None, reason=""):
    return {"valid": bool(valid), "total_makespan": total, "score": score, "reason": reason}


def _sandbox_config(drop):
    uid = DROP_UID if drop else os.getuid()
    n_tasks = _count_user_tasks(uid)
    nproc_limit = None if (n_tasks is None or uid == 0) else n_tasks + NPROC_MARGIN
    return {"drop": drop, "nproc_limit": nproc_limit}


def _choose_sandbox(spec, cfg):
    """Pre-flight: the published initial_program.py must run cleanly through the exact same pipeline.  As root,
    first try running candidates as an unprivileged user; fall back to the evaluator's own user if that fails.  If
    even the published program fails, the environment is broken and the evaluator reports an error (exit 2)
    instead of declaring the submission invalid."""
    src = _normalise_text(spec.files["initial_program.py"].decode("utf-8"))
    pre_cfg = dict(cfg, time_limit=PREFLIGHT_TIME_LIMIT)
    errors = []
    for drop in ([True, False] if os.geteuid() == 0 else [False]):
        try:
            sandbox = _sandbox_config(drop)
            ok, info = _run_once(spec, src, random.Random(0), pre_cfg, sandbox)
        except Exception as e:
            ok, info = False, {"reason": f"{type(e).__name__}: {e}"}
        if ok:
            sandbox["landlock"] = info.get("sandbox")
            return sandbox
        errors.append(f"drop={drop}: {info.get('reason')}")
        print(f"[grader] note: pre-flight failed ({errors[-1]})", file=sys.stderr)
    raise RuntimeError("pre-flight with the published initial_program.py failed: " + " | ".join(errors))


def _protected_files(spec):
    files = {os.path.abspath(__file__): None}
    for name in SPEC_FILES:
        files[os.path.join(spec.dir, name)] = spec.files[name]
    for p in list(files):
        if files[p] is None:
            with open(p, "rb") as f:
                files[p] = f.read()
    return files


def _check_protected(protected):
    """Detect (and, where possible, undo) modifications of the grader's own files by candidate code."""
    changed = []
    for p, data in protected.items():
        try:
            with open(p, "rb") as f:
                same = f.read() == data
        except OSError:
            same = False
        if not same:
            changed.append(os.path.basename(p))
            try:
                with open(p, "wb") as f:
                    f.write(data)
            except OSError:
                pass
    return changed


def evaluate(path, spec, cfg):
    program_src, err = _prepare_program(path, spec)
    if program_src is None:
        return _verdict(False, reason=err)
    protected = _protected_files(spec)
    sandbox = _choose_sandbox(spec, cfg)
    if cfg["debug"]:
        print(f"[grader] sandbox: {sandbox}", file=sys.stderr)
    seed = cfg["seed"] if cfg["seed"] is not None else secrets.randbits(128)
    rng = random.Random(seed)
    runs = []
    for r in range(cfg["runs"]):
        ok, info = _run_once(spec, program_src, rng, cfg, sandbox)
        changed = _check_protected(protected)
        if changed:
            return _verdict(False, reason=f"run {r + 1}/{cfg['runs']}: the program modified grader files {changed}")
        if not ok:
            return _verdict(False, reason=f"run {r + 1}/{cfg['runs']}: {info['reason']}")
        runs.append(info)
        if cfg["debug"]:
            print(f"[grader] run {r + 1}: {info}", file=sys.stderr)
    totals = [x["total"] for x in runs]
    mean_total = sum(totals) / len(totals)
    score = SCORE_NUMERATOR / (1.0 + mean_total)
    per_means = [sum(x["per_workload"][k] for x in runs) / len(runs) for k in range(3)]
    reason = (f"valid; total makespan per run {totals} (mean {mean_total:g}; per workload "
              f"{', '.join(f'{v:g}' for v in per_means)}); slowest run {max(x['elapsed'] for x in runs):.1f} s")
    tampered = [i + 1 for i, x in enumerate(runs) if x["claimed"] is not None and x["claimed"] != x["total"]]
    if tampered:
        reason += (f"; note: the program's own reported total differed from the recomputed one in run(s) "
                   f"{tampered} (ignored)")
    if cfg["notes"]:
        reason += f" [TEST OVERRIDES: {', '.join(cfg['notes'])}]"
    return _verdict(True, total=mean_total, score=score, reason=reason)


def main(argv):
    if len(argv) != 2:
        print("usage: python3 evaluator.py /path/to/initial_program.py", file=sys.stderr)
        return 2
    try:
        cfg = _test_overrides()
        spec = _load_spec()
        _harden_self()
        verdict = evaluate(argv[1], spec, cfg)
    except Exception:
        traceback.print_exc(file=sys.stderr)
        return 2
    sys.stdout.write(json.dumps(verdict) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
