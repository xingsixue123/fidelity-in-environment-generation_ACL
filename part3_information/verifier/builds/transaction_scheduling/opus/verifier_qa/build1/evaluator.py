#!/usr/bin/env python3
"""
Grader for the "Transaction Scheduling: Minimize Makespan" optimisation task.

    python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line on stdout:

    {"valid": true|false, "total_makespan": <int|null>, "score": <float|null>,
     "reason": "<short text>", ...diagnostics...}

Exit status is 0 whenever a verdict was reached (valid or invalid); it is non-zero
only if the grader itself could not work (missing TXN_SPEC, broken sandbox, ...).

Pipeline (details and rationale in DECISIONS.md):
  1. static gate: size cap, byte-identity outside the EVOLVE block, marker hygiene,
     the file must compile (compiled in a sandboxed child, never executed);
  2. sandbox self-test (probe) that picks the strongest isolation the machine allows;
  3. four sequential runs, each a fresh process that imports the candidate and calls
     get_random_costs() once: three on the official workloads and one on a fresh
     random relabeling (transactions shuffled and renamed, keys renamed by a random
     bijection).  The first run is always official; the relabeled run's position
     among runs 2-4 is random.  Each run: 600 s wall clock (candidate import +
     get_random_costs), one physical core with its SMT sibling idle, 4 GiB memory;
  4. only the returned schedules leave the candidate's process; they are validated
     and their makespans recomputed in a separate verifier process from pristine,
     in-memory copies of the task's simulator and workloads;
  5. score = 1,000,000 / (1 + worst official total); the relabeled total must not
     exceed 1.10 x the worst official total.  Any failed run => invalid.

The candidate is untrusted.  Everything the grader runs after candidate code has
started (supervisors, verifier) is launched from this file's source as it was read
into memory at start-up, so rewriting files on disk cannot subvert the grader.
"""

import ctypes
import errno
import io
import json
import os
import re
import resource
import secrets
import select
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import traceback
import types

# --------------------------------------------------------------------------------------
# Policy constants (see DECISIONS.md)
# --------------------------------------------------------------------------------------
TIME_LIMIT_S = 600.0                 # per run: candidate import + one get_random_costs()
MEM_LIMIT_BYTES = 4 * 1024 ** 3      # per run (4 GiB)
N_OFFICIAL_RUNS = 3
RELABEL_RATIO_NUM, RELABEL_RATIO_DEN = 110, 100   # relabeled total <= 1.10 x official
MAX_SUBMISSION_BYTES = 1024 * 1024   # 1 MiB
STARTUP_TIMEOUT_S = 45.0             # interpreter + numpy + simulator import (not timed)
PROBE_STARTUP_TIMEOUT_S = 30.0
COMPILE_TIMEOUT_S = 30.0
VERIFY_TIMEOUT_S = 60.0
TOTAL_BUDGET_S = 44 * 60.0           # hard ceiling on the whole evaluation
MAX_RESULT_BYTES = 8 * 1024 * 1024   # bytes a run may send back
MAX_SCHEDULE_LEN = 100000
FSIZE_LIMIT_BYTES = 512 * 1024 ** 2  # largest file a candidate process may write
STDERR_TAIL_BYTES = 4000
MAX_TASKS = 1024                     # threads+processes a run may have alive
POLL_S = 0.2
SPEC_FILES = ("initial_program.py", "txn_simulator.py", "workloads.py")
START_MARK = b"# EVOLVE-BLOCK-START"
END_MARK = b"# EVOLVE-BLOCK-END"

# prctl / seccomp constants (linux/prctl.h, linux/seccomp.h)
PR_SET_PDEATHSIG = 1
PR_SET_DUMPABLE = 4
PR_SET_SECCOMP = 22
PR_SET_CHILD_SUBREAPER = 36
PR_SET_NO_NEW_PRIVS = 38
SECCOMP_MODE_FILTER = 2

# Landlock (linux/landlock.h); syscall numbers are the same on x86_64 and aarch64
SYS_LANDLOCK_CREATE_RULESET, SYS_LANDLOCK_ADD_RULE, SYS_LANDLOCK_RESTRICT_SELF = 444, 445, 446
LL_FS_WRITE_FILE, LL_FS_REMOVE_DIR, LL_FS_REMOVE_FILE = 1 << 1, 1 << 4, 1 << 5
LL_FS_MAKE_ALL = sum(1 << b for b in range(6, 13))   # MAKE_CHAR .. MAKE_SYM
LL_FS_REFER, LL_FS_TRUNCATE = 1 << 13, 1 << 14       # ABI >= 2, ABI >= 3
LL_NET_ALL = 1 | 2                                   # BIND_TCP | CONNECT_TCP (ABI >= 4)
LL_SCOPE_ALL = 1 | 2                                 # abstract unix sockets | signals (ABI >= 6)

# Syscalls the candidate may not make (errno EPERM instead):
#   sched_setaffinity (one core per run), ptrace, process_vm_readv/writev,
#   pidfd_send_signal; kill/tkill/tgkill only when aimed at the grader's processes.
_SECCOMP_TABLE = {
    "x86_64": {"arch": 0xC000003E, "x32": True,
               "deny": [203, 101, 310, 311, 424], "signal": [62, 200, 234]},
    "aarch64": {"arch": 0xC00000B7, "x32": False,
                "deny": [122, 117, 270, 271, 424], "signal": [129, 130, 131]},
}


def _read_self_source():
    path = globals().get("__file__")
    if not path:
        return None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return None


# Captured before any candidate code can run; children are started from this copy.
SELF_SRC = _read_self_source()


class Invalid(Exception):
    """The submission is not a valid solution (reason in the message)."""


class GraderError(Exception):
    """The grader itself cannot produce a verdict."""


# --------------------------------------------------------------------------------------
# Small OS helpers
# --------------------------------------------------------------------------------------
_LIBC = None


def _libc():
    global _LIBC
    if _LIBC is None:
        _LIBC = ctypes.CDLL(None, use_errno=True)
    return _LIBC


def _prctl(option, a2=0, a3=0, a4=0, a5=0):
    rc = _libc().prctl(ctypes.c_int(option), ctypes.c_ulong(a2), ctypes.c_ulong(a3),
                       ctypes.c_ulong(a4), ctypes.c_ulong(a5))
    if rc != 0:
        err = ctypes.get_errno()
        raise OSError(err, "prctl(%d): %s" % (option, os.strerror(err)))


def _try_prctl(*args):
    try:
        _prctl(*args)
        return True
    except Exception:
        return False


def _parse_cpulist(text):
    cpus = set()
    for part in text.strip().split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo, hi = part.split("-", 1)
            cpus.update(range(int(lo), int(hi) + 1))
        else:
            cpus.add(int(part))
    return cpus


def _ppid_map():
    """pid -> ppid for every visible process (thread-group leaders)."""
    result = {}
    try:
        names = os.listdir("/proc")
    except OSError:
        return result
    for name in names:
        if not name.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % name, "rb") as fh:
                data = fh.read()
            rest = data[data.rindex(b")") + 2:].split()
            result[int(name)] = int(rest[1])
        except (OSError, ValueError, IndexError):
            pass
    return result


def _descendants(root):
    """(all descendants of root, direct children of root)."""
    children = {}
    for pid, ppid in _ppid_map().items():
        children.setdefault(ppid, []).append(pid)
    out, stack = [], [root]
    while stack:
        for child in children.get(stack.pop(), ()):
            out.append(child)
            stack.append(child)
    return out, list(children.get(root, ()))


def _proc_status_field(pid, field, tid=None):
    path = "/proc/%d/status" % pid if tid is None else "/proc/%d/task/%s/status" % (pid, tid)
    try:
        with open(path, "r") as fh:
            for line in fh:
                if line.startswith(field + ":"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        return None
    return None


def _proc_mem_bytes(pid, pss=False):
    if pss:
        try:
            with open("/proc/%d/smaps_rollup" % pid, "r") as fh:
                for line in fh:
                    if line.startswith("Pss:"):
                        return int(line.split()[1]) * 1024
        except (OSError, ValueError):
            pass
    value = _proc_status_field(pid, "VmRSS")
    try:
        return int(value.split()[0]) * 1024 if value else 0
    except ValueError:
        return 0


def _reap(pid, popen=None, timeout=5.0):
    if popen is not None and pid == popen.pid:
        try:
            popen.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            pass
        return
    deadline = time.monotonic() + timeout
    while True:
        try:
            done, _ = os.waitpid(pid, os.WNOHANG)
        except ChildProcessError:
            return
        except OSError:
            return
        if done or time.monotonic() > deadline:
            return
        time.sleep(0.01)


def _kill_descendants(root, popen=None):
    """SIGKILL every descendant of root (root must be a child subreaper) and reap."""
    for _ in range(500):
        desc, direct = _descendants(root)
        if not desc:
            return True
        for pid in desc:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        for pid in direct:
            _reap(pid, popen)
    return False




def _limits_preexec(as_bytes, cpu_seconds):
    def preexec():
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_AS, (as_bytes, as_bytes))
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
    return preexec


def _base_env():
    env = {"PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
           "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"}
    if "LD_LIBRARY_PATH" in os.environ:
        env["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH"]
    return env


def _rmtree(path):
    def onerror(func, p, exc_info):
        try:
            os.chmod(p, stat.S_IRWXU)
            parent = os.path.dirname(p)
            os.chmod(parent, stat.S_IRWXU)
            func(p)
        except Exception:
            pass
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=lambda f, p, e: onerror(f, p, None))
    else:
        shutil.rmtree(path, onerror=onerror)


# --------------------------------------------------------------------------------------
# seccomp filter (built in the supervisor, installed in the worker before exec)
# --------------------------------------------------------------------------------------
class _SockFilter(ctypes.Structure):
    _fields_ = [("code", ctypes.c_ushort), ("jt", ctypes.c_ubyte),
                ("jf", ctypes.c_ubyte), ("k", ctypes.c_uint32)]


class _SockFprog(ctypes.Structure):
    _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.POINTER(_SockFilter))]


def _seccomp_supported():
    machine = os.uname().machine
    machine = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
    return machine if machine in _SECCOMP_TABLE else None


def _build_seccomp(protected_signal_targets):
    machine = _seccomp_supported()
    if machine is None:
        return None
    tbl = _SECCOMP_TABLE[machine]
    LD, JEQ, JGE, RET = 0x20, 0x15, 0x35, 0x06       # BPF_LD|W|ABS, JMP|JEQ|K, JMP|JGE|K, RET|K
    ALLOW, DENY = 0x7FFF0000, 0x00050000 | errno.EPERM
    prog = [(LD, 0, 0, 4),                           # seccomp_data.arch
            (JEQ, 0, "deny", tbl["arch"]),
            (LD, 0, 0, 0)]                           # seccomp_data.nr
    if tbl["x32"]:
        prog.append((JGE, "deny", 0, 0x40000000))    # no x32 ABI
    for nr in tbl["deny"]:
        prog.append((JEQ, "deny", 0, nr))
    for nr in tbl["signal"]:
        prog.append((JEQ, "sigchk", 0, nr))
    prog.append((RET, 0, 0, ALLOW))
    labels = {"sigchk": len(prog)}
    prog.append((LD, 0, 0, 16))                      # low 32 bits of args[0]
    for value in sorted({v & 0xFFFFFFFF for v in protected_signal_targets}):
        prog.append((JEQ, "deny", 0, value))
    prog.append((RET, 0, 0, ALLOW))
    labels["deny"] = len(prog)
    prog.append((RET, 0, 0, DENY))
    arr = (_SockFilter * len(prog))()
    for i, (code, jt, jf, k) in enumerate(prog):
        jt = labels[jt] - (i + 1) if isinstance(jt, str) else jt
        jf = labels[jf] - (i + 1) if isinstance(jf, str) else jf
        arr[i] = _SockFilter(code, jt, jf, k)
    fprog = _SockFprog(len(prog), ctypes.cast(arr, ctypes.POINTER(_SockFilter)))
    return fprog, arr   # keep arr alive


# --------------------------------------------------------------------------------------
# Landlock (unprivileged LSM, Linux >= 5.13): the candidate may write only inside its run
# directory, /dev/shm and /dev character devices; it also cannot ptrace-access (and so
# cannot open /proc/<pid>/fd/* of) any process outside its sandbox, cannot use TCP and,
# on ABI >= 6, cannot signal or connect to abstract sockets outside it.
# --------------------------------------------------------------------------------------
class _LLRulesetAttr(ctypes.Structure):
    _fields_ = [("handled_access_fs", ctypes.c_uint64), ("handled_access_net", ctypes.c_uint64),
                ("scoped", ctypes.c_uint64)]


class _LLPathBeneath(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("allowed_access", ctypes.c_uint64), ("parent_fd", ctypes.c_int32)]


def _landlock_abi():
    try:
        r = _libc().syscall(ctypes.c_long(SYS_LANDLOCK_CREATE_RULESET), None,
                            ctypes.c_size_t(0), ctypes.c_uint32(1))
    except Exception:
        return 0
    return int(r) if r and r > 0 else 0


def _prepare_landlock(run_dir):
    abi = _landlock_abi()
    if abi < 1:
        raise RuntimeError("Landlock is not available")
    fs = LL_FS_WRITE_FILE | LL_FS_REMOVE_DIR | LL_FS_REMOVE_FILE | LL_FS_MAKE_ALL
    if abi >= 2:
        fs |= LL_FS_REFER
    if abi >= 3:
        fs |= LL_FS_TRUNCATE
    attr = _LLRulesetAttr(fs, LL_NET_ALL if abi >= 4 else 0, LL_SCOPE_ALL if abi >= 6 else 0)
    size = 8 if abi < 4 else (16 if abi < 6 else 24)
    dev_rights = LL_FS_WRITE_FILE | (LL_FS_TRUNCATE if abi >= 3 else 0)
    rules = []
    for path, rights in ((run_dir, fs), ("/dev/shm", fs), ("/dev", dev_rights)):
        if os.path.isdir(path):
            fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            rules.append(_LLPathBeneath(rights, fd))
    return {"abi": abi, "attr": attr, "size": size, "rules": rules}


def _apply_landlock(ll):
    libc = _libc()
    fd = libc.syscall(ctypes.c_long(SYS_LANDLOCK_CREATE_RULESET), ctypes.byref(ll["attr"]),
                      ctypes.c_size_t(ll["size"]), ctypes.c_uint32(0))
    if fd < 0:
        raise OSError(ctypes.get_errno(), "landlock_create_ruleset failed")
    for rule in ll["rules"]:
        if libc.syscall(ctypes.c_long(SYS_LANDLOCK_ADD_RULE), ctypes.c_int(fd), ctypes.c_int(1),
                        ctypes.byref(rule), ctypes.c_uint32(0)) != 0:
            raise OSError(ctypes.get_errno(), "landlock_add_rule failed")
    if libc.syscall(ctypes.c_long(SYS_LANDLOCK_RESTRICT_SELF), ctypes.c_int(fd),
                    ctypes.c_uint32(0)) != 0:
        raise OSError(ctypes.get_errno(), "landlock_restrict_self failed")
    os.close(fd)


# --------------------------------------------------------------------------------------
# Code executed inside the candidate's process (the "worker")
# --------------------------------------------------------------------------------------
WORKER_SRC = r'''
import os, sys

def _harness():
    fd = int(sys.argv[1])
    run_dir = sys.argv[2]
    mode = sys.argv[3]
    import json, numbers, operator, traceback
    sys.dont_write_bytecode = True
    sys.path.insert(0, run_dir)

    def send(tag, obj):
        data = memoryview(tag + json.dumps(obj).encode("utf-8") + b"\n")
        while len(data):
            data = data[os.write(fd, data):]

    try:
        import txn_simulator, workloads          # harness overhead, not timed
        np = sys.modules.get("numpy")
        info = {"python": sys.version.split()[0], "uid": os.getuid(),
                "numpy": getattr(np, "__version__", None),
                "affinity": sorted(os.sched_getaffinity(0)), "seccomp": None}
        with open("/proc/self/status") as fh:
            for line in fh:
                if line.startswith("Seccomp:"):
                    info["seccomp"] = line.split()[1]
        try:
            os.sched_setaffinity(0, os.sched_getaffinity(0))
            info["setaffinity_blocked"] = False
        except OSError:
            info["setaffinity_blocked"] = True
        outside = os.path.join(os.path.dirname(run_dir), ".write-probe-%d" % os.getpid())
        try:
            os.close(os.open(outside, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
            os.unlink(outside)
            info["outside_write_blocked"] = False
        except OSError:
            info["outside_write_blocked"] = True
    except BaseException:
        send(b"F", {"error": traceback.format_exc()[-2000:]})
        os._exit(3)
    send(b"R", info)                             # the supervisor's clock starts here
    if mode == "probe":
        send(b"D", {"probe": True})
        os._exit(0)

    class Bad(Exception):
        pass

    def convert(k, s):
        if isinstance(s, (str, bytes, bytearray, dict, set, frozenset)):
            raise Bad("schedule %d is a %s, not a sequence of transaction indices"
                      % (k + 1, type(s).__name__))
        if getattr(s, "ndim", 1) != 1:
            raise Bad("schedule %d is not one-dimensional" % (k + 1))
        try:
            n = len(s)
        except Exception:
            raise Bad("schedule %d has no length" % (k + 1))
        if n > __MAX_LEN__:
            raise Bad("schedule %d is far too long (%d entries)" % (k + 1, n))
        out = []
        for i, x in enumerate(s):
            if i >= n:
                raise Bad("schedule %d yields more items than its length" % (k + 1))
            if isinstance(x, bool) or not isinstance(x, numbers.Integral):
                raise Bad("schedule %d, position %d: %s is not an integer index"
                          % (k + 1, i, type(x).__name__))
            out.append(int(operator.index(x)))
        return out

    try:
        import importlib.util
        path = os.path.join(run_dir, "initial_program.py")
        spec = importlib.util.spec_from_file_location("initial_program", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["initial_program"] = module
        spec.loader.exec_module(module)
        result = module.get_random_costs()
        try:
            if not (isinstance(result, tuple) and len(result) == 2):
                raise Bad("get_random_costs() did not return (total, schedules)")
            schedules = result[1]
            if not isinstance(schedules, (list, tuple)) or len(schedules) != 3:
                raise Bad("get_random_costs() did not return three schedules")
            payload = {"schedules": [convert(k, s) for k, s in enumerate(schedules)]}
        except Bad as exc:
            payload = {"invalid": str(exc)}
    except BaseException:
        payload = {"error": traceback.format_exc()[-3000:]}
    send(b"D", payload)
    os._exit(0)

_harness()
'''.replace("__MAX_LEN__", str(MAX_SCHEDULE_LEN))


# --------------------------------------------------------------------------------------
# Supervisor: one per run.  Child subreaper; spawns the sandboxed worker, enforces the
# wall-clock limit, the memory limit and single-core affinity, then kills every process
# the candidate created.  Reports one JSON line on stdout.
# --------------------------------------------------------------------------------------
def _supervise_main():
    cfg = json.loads(sys.stdin.read())
    _try_prctl(PR_SET_PDEATHSIG, signal.SIGKILL)
    if os.getppid() != cfg["evaluator_pid"]:
        os._exit(70)
    _try_prctl(PR_SET_DUMPABLE, 0)
    subreaper = _try_prctl(PR_SET_CHILD_SUBREAPER, 1)
    try:
        os.sched_setaffinity(0, set(cfg["housekeeping_cpus"]))
    except OSError:
        pass
    try:
        result = _supervise_run(cfg)
    except Exception:
        _kill_descendants(os.getpid())
        result = {"status": "supervisor_error", "detail": traceback.format_exc()[-3000:]}
    result["subreaper"] = subreaper
    sys.stdout.write(json.dumps(result) + "\n")
    sys.stdout.flush()
    return 0


def _supervise_run(cfg):
    run_dir = cfg["run_dir"]
    run_cpu = int(cfg["run_cpu"])
    time_limit = float(cfg["time_limit"])
    mem_limit = int(cfg["mem_limit"])
    startup_timeout = float(cfg["startup_timeout"])
    drop = cfg.get("drop")                       # [uid, gid] or None
    me = os.getpid()

    fprog = None
    if cfg.get("seccomp"):
        protected = {-1, me, -me}                # everyone, supervisor, its process group
        protected.update(cfg.get("protected_pids", []))
        protected.update(-g for g in cfg.get("protected_pgids", []))
        built = _build_seccomp(protected)
        if built is None:
            raise RuntimeError("seccomp requested but unsupported on this architecture")
        fprog, _keep_alive = built

    landlock = _prepare_landlock(run_dir) if cfg.get("landlock") else None
    _libc()                                      # resolve libc before fork

    def preexec():
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_AS, (mem_limit, mem_limit))
        resource.setrlimit(resource.RLIMIT_FSIZE, (FSIZE_LIMIT_BYTES, FSIZE_LIMIT_BYTES))
        os.sched_setaffinity(0, {run_cpu})
        _prctl(PR_SET_PDEATHSIG, signal.SIGKILL)
        if fprog is not None or landlock is not None:
            _prctl(PR_SET_NO_NEW_PRIVS, 1)
        if landlock is not None:
            _apply_landlock(landlock)
        if fprog is not None:
            _prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, ctypes.addressof(fprog))

    rfd, wfd = os.pipe()
    efd_r, efd_w = os.pipe()
    argv = [cfg["python"]] + list(cfg["python_flags"]) + [
        "-c", cfg["worker_src"], str(wfd), run_dir, cfg["mode"]]
    kwargs = dict(cwd=run_dir, env=dict(cfg["env"]), stdin=subprocess.DEVNULL,
                  stdout=subprocess.DEVNULL, stderr=efd_w, pass_fds=(wfd,),
                  close_fds=True, start_new_session=True, preexec_fn=preexec)
    if drop:
        kwargs.update(user=drop[0], group=drop[1], extra_groups=[])
    try:
        proc = subprocess.Popen(argv, **kwargs)
    except Exception as exc:
        for fd in (rfd, wfd, efd_r, efd_w):
            os.close(fd)
        return {"status": "spawn_failed", "detail": "%s: %s" % (type(exc).__name__, exc)}
    finally:
        for rule in (landlock or {}).get("rules", []):
            os.close(rule.parent_fd)
    os.close(wfd)
    os.close(efd_w)

    state = {"ready": None, "t_ready": None, "payload": None, "elapsed": None,
             "status": None, "detail": ""}
    buf = bytearray()
    err_tail = bytearray()
    counters = {"received": 0}
    open_fds = {rfd, efd_r}

    def consume(now):
        while state["status"] is None and state["payload"] is None:
            nl = buf.find(b"\n")
            if nl < 0:
                return
            line = bytes(buf[:nl])
            del buf[:nl + 1]
            tag, body = line[:1], line[1:]
            if state["ready"] is None:
                if tag == b"R":
                    state["ready"] = json.loads(body.decode("utf-8"))
                    state["t_ready"] = now            # the clock starts here
                else:
                    state["status"] = "startup_failed"
                    state["detail"] = body.decode("utf-8", "replace")[-2000:]
                continue
            state["elapsed"] = now - state["t_ready"]
            try:
                if tag != b"D":
                    raise ValueError("bad tag")
                obj = json.loads(body.decode("utf-8"))
                if not isinstance(obj, dict):
                    raise ValueError("not an object")
                state["payload"] = obj
            except (ValueError, UnicodeDecodeError, RecursionError):
                state["status"] = "bad_result"
                state["detail"] = "the run produced a malformed result"

    def pump(block_s):
        """Wait up to block_s for output; read whatever is available."""
        if not open_fds:
            if block_s > 0:
                time.sleep(block_s)
            return
        try:
            readable, _, _ = select.select(list(open_fds), [], [], max(0.0, block_s))
        except InterruptedError:
            return
        now = time.monotonic()
        for fd in readable:
            chunk = os.read(fd, 65536)
            if not chunk:
                open_fds.discard(fd)
                continue
            if fd == efd_r:
                err_tail.extend(chunk)
                del err_tail[:-STDERR_TAIL_BYTES]
            else:
                counters["received"] += len(chunk)
                buf.extend(chunk)
        consume(now)

    t_spawn = time.monotonic()
    peak_mem = 0
    peak_tasks = 0
    exited_at = None
    while state["status"] is None and state["payload"] is None:
        now = time.monotonic()
        if state["ready"] is None:
            deadline = t_spawn + startup_timeout
        else:
            deadline = state["t_ready"] + time_limit
        if now >= deadline:
            state["status"] = "startup_timeout" if state["ready"] is None else "timeout"
            if state["t_ready"] is not None:
                state["elapsed"] = now - state["t_ready"]
            break
        pump(min(POLL_S, deadline - now))
        if state["status"] is not None or state["payload"] is not None:
            break
        if counters["received"] > MAX_RESULT_BYTES:
            state["status"], state["detail"] = "bad_result", "the run's result is too large"
            break
        # --- monitoring: memory, CPU affinity and task count of the whole tree -----------
        desc, direct = _descendants(me)
        mem = 0
        tasks = 0
        bad_affinity = None
        for pid in desc:
            mem += _proc_mem_bytes(pid)
            try:
                tids = os.listdir("/proc/%d/task" % pid)
            except OSError:
                tids = []
            tasks += len(tids)
            for tid in tids:
                aff = _proc_status_field(pid, "Cpus_allowed_list", tid)
                if aff is None:
                    continue
                try:
                    if _parse_cpulist(aff) != {run_cpu}:
                        bad_affinity = aff
                except ValueError:
                    pass
        if mem > mem_limit:                       # confirm with PSS (no double counting)
            mem = sum(_proc_mem_bytes(pid, pss=True) for pid in desc)
        peak_mem = max(peak_mem, mem)
        peak_tasks = max(peak_tasks, tasks)
        if mem > mem_limit:
            state["status"] = "memory"
            state["detail"] = "its processes used %.2f GiB" % (mem / 1024.0 ** 3)
            break
        if bad_affinity is not None:
            state["status"] = "affinity"
            state["detail"] = "a thread of the run was allowed CPUs %s" % bad_affinity
            break
        if tasks > MAX_TASKS:
            state["status"] = "tasks"
            state["detail"] = "%d threads/processes alive (limit %d)" % (tasks, MAX_TASKS)
            break
        for pid in direct:                        # reap exited orphans (zombies)
            if pid != proc.pid:
                try:
                    os.waitpid(pid, os.WNOHANG)
                except OSError:
                    pass
        if proc.poll() is not None:
            if exited_at is None:
                exited_at = time.monotonic()
            elif time.monotonic() - exited_at > 0.5:
                pump(0)
                if state["status"] is None and state["payload"] is None:
                    state["status"] = "exited" if state["ready"] is not None else "startup_failed"
                    state["detail"] = _describe_exit(proc.returncode) + " without returning schedules"
                break

    if (state["payload"] is not None and state["elapsed"] is not None
            and state["elapsed"] > time_limit):
        state["status"] = "timeout"
    _kill_descendants(me, proc)
    if proc.poll() is None:
        try:
            proc.kill()
        except OSError:
            pass
        _reap(proc.pid, proc)
    t_drain = time.monotonic()                    # collect the rest of stderr
    while open_fds and time.monotonic() - t_drain < 2.0:
        pump(0.05)
    for fd in (rfd, efd_r):
        try:
            os.close(fd)
        except OSError:
            pass
    status = state["status"] or "ok"
    if status == "startup_failed" and err_tail:
        state["detail"] = (state["detail"] + " | stderr: " +
                           err_tail.decode("utf-8", "replace")[-1500:])
    if landlock is not None and state["ready"] is not None:
        state["ready"]["landlock_abi"] = landlock["abi"]
    return {"status": status, "detail": state["detail"], "ready": state["ready"],
            "payload": state["payload"] if status == "ok" else None,
            "seconds": state["elapsed"], "returncode": proc.returncode,
            "peak_mem_bytes": peak_mem, "peak_tasks": peak_tasks,
            "stderr_tail": err_tail.decode("utf-8", "replace"),
            "leftover_cleaned": not _descendants(me)[0]}


def _describe_exit(rc):
    if rc is None:
        return "process state unknown"
    if rc < 0:
        try:
            name = signal.Signals(-rc).name
        except ValueError:
            name = "signal %d" % -rc
        return "process killed by %s" % name
    return "process exited with code %d" % rc


# --------------------------------------------------------------------------------------
# Verifier: recomputes makespans with a pristine simulator, in its own process
# --------------------------------------------------------------------------------------
def _check_permutation(schedule, n):
    if not isinstance(schedule, list):
        return "schedule is not a list of indices"
    if len(schedule) != n:
        return "schedule has %d entries; expected each of the %d transactions exactly once" % (
            len(schedule), n)
    seen = [False] * n
    for pos, x in enumerate(schedule):
        if type(x) is not int:
            return "position %d: %s is not an integer index" % (pos, type(x).__name__)
        if x < 0:
            return "position %d: negative index %d" % (pos, x)
        if x >= n:
            return "position %d: index %d out of range 0..%d" % (pos, x, n - 1)
        if seen[x]:
            return "transaction %d appears more than once" % x
        seen[x] = True
    return None


def _verify_impl(data):
    # txn_simulator imports numpy but never uses it; a stub keeps this process free of
    # site-packages (started with -I -S) and of anything a candidate could have touched.
    saved_numpy = sys.modules.get("numpy")
    sys.modules["numpy"] = types.ModuleType("numpy")
    sim = types.ModuleType("txn_simulator")
    sim.__dict__["__file__"] = "txn_simulator.py"
    try:
        exec(compile(data["simulator"], "txn_simulator.py", "exec"), sim.__dict__)
    finally:
        if saved_numpy is None:
            del sys.modules["numpy"]
        else:
            sys.modules["numpy"] = saved_numpy
    Workload = sim.Workload
    schedules = data["schedules"]
    if not isinstance(schedules, list) or len(schedules) != 3:
        return {"ok": False, "error": "expected three schedules"}
    makespans = []
    for k in range(3):
        wl = Workload(data["workloads"][k])
        err = _check_permutation(schedules[k], wl.num_txns)
        if err:
            return {"ok": False, "error": "workload %d: %s" % (k + 1, err)}
        cost = wl.get_opt_seq_cost(list(schedules[k]))
        if type(cost) is not int:
            return {"ok": False, "internal": "simulator returned %r" % (cost,)}
        perms = data.get("perms")
        if perms:
            # relabeling sanity check: same schedule expressed on the original workload
            original = Workload(data["original_workloads"][k])
            back = [perms[k][i] for i in schedules[k]]
            if original.get_opt_seq_cost(back) != cost:
                return {"ok": False, "internal": "relabeling changed the makespan"}
        makespans.append(cost)
    return {"ok": True, "makespans": makespans}


def _verify_main():
    data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    real_stdout = sys.stdout
    sys.stdout = io.StringIO()            # the simulator may print
    try:
        result = _verify_impl(data)
    except Exception:
        result = {"ok": False, "internal": traceback.format_exc()[-3000:]}
    finally:
        sys.stdout = real_stdout
    real_stdout.write(json.dumps(result) + "\n")
    real_stdout.flush()
    return 0


def _compile_main():
    source = sys.stdin.buffer.read()
    try:
        compile(source, "initial_program.py", "exec", dont_inherit=True)
        result = {"ok": True}
    except (SyntaxError, ValueError, MemoryError, RecursionError, OverflowError) as exc:
        result = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    sys.stdout.write(json.dumps(result) + "\n")
    sys.stdout.flush()
    return 0


# --------------------------------------------------------------------------------------
# Spec handling, static checks, relabeling
# --------------------------------------------------------------------------------------
class Spec(object):
    pass


def _split_template(original):
    lines = original.splitlines(True)
    starts = [i for i, l in enumerate(lines) if l.rstrip(b"\r\n") == START_MARK]
    ends = [i for i, l in enumerate(lines) if l.rstrip(b"\r\n") == END_MARK]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise GraderError("starting program has unexpected EVOLVE markers")
    prefix = b"".join(lines[:starts[0] + 1])
    suffix = b"".join(lines[ends[0]:])
    if not prefix.endswith(b"\n"):
        raise GraderError("starting program: START marker line has no newline")
    return prefix, suffix


def _load_spec():
    spec_dir = os.environ.get("TXN_SPEC")
    if not spec_dir:
        raise GraderError("environment variable TXN_SPEC is not set")
    spec = Spec()
    spec.dir = spec_dir
    spec.files = {}
    for name in SPEC_FILES:
        with open(os.path.join(spec_dir, name), "rb") as fh:
            spec.files[name] = fh.read()
    namespace = {}
    exec(compile(spec.files["workloads.py"], "workloads.py", "exec"), namespace)
    spec.workloads = [namespace["WORKLOAD_%d" % i] for i in (1, 2, 3)]
    for wl in spec.workloads:
        if not isinstance(wl, str):
            raise GraderError("workloads.py: unexpected content")
    spec.prefix, spec.suffix = _split_template(spec.files["initial_program.py"])
    spec.simulator_src = spec.files["txn_simulator.py"].decode("utf-8")
    return spec


def _read_submission(path):
    try:
        st = os.stat(path)
    except OSError as exc:
        raise Invalid("cannot read submission: %s" % exc.strerror)
    if not stat.S_ISREG(st.st_mode):
        raise Invalid("submission is not a regular file")
    if st.st_size > MAX_SUBMISSION_BYTES:
        raise Invalid("submission larger than %d bytes" % MAX_SUBMISSION_BYTES)
    with open(path, "rb") as fh:
        data = fh.read(MAX_SUBMISSION_BYTES + 1)
    if len(data) > MAX_SUBMISSION_BYTES:
        raise Invalid("submission larger than %d bytes" % MAX_SUBMISSION_BYTES)
    return data


def _check_structure(data, spec):
    if not data.startswith(spec.prefix):
        raise Invalid("code before the EVOLVE-BLOCK-START line differs from the starting "
                      "program (only the EVOLVE block may change)")
    if len(data) < len(spec.prefix) + len(spec.suffix) or not data.endswith(spec.suffix):
        raise Invalid("code from the EVOLVE-BLOCK-END line onwards differs from the starting "
                      "program (only the EVOLVE block may change)")
    block = data[len(spec.prefix):len(data) - len(spec.suffix)]
    if block and not block.endswith(b"\n"):
        raise Invalid("the EVOLVE-BLOCK-END marker must stay on its own line")
    if b"EVOLVE-BLOCK-START" in block or b"EVOLVE-BLOCK-END" in block:
        raise Invalid("EVOLVE-BLOCK marker text inside the EVOLVE block")
    return block


def _relabel(workload_json, rng):
    """Shuffle + rename transactions (txn0..txnN-1) and rename keys by a random
    bijection of the workload's own key names.  Returns (json, perm) where relabeled
    transaction i is original transaction perm[i]."""
    txns = list(json.loads(workload_json).values())
    perm = list(range(len(txns)))
    rng.shuffle(perm)
    keys = sorted({op.split("-")[1] for t in txns for op in t.split(" ") if op != "*"})
    images = list(keys)
    rng.shuffle(images)
    key_map = dict(zip(keys, images))
    out = {}
    for i, j in enumerate(perm):
        ops = []
        for op in txns[j].split(" "):
            if op == "*":
                ops.append(op)
            else:
                kind, key = op.split("-")
                ops.append(kind + "-" + key_map[key])
        out["txn%d" % i] = " ".join(ops)
    return json.dumps(out, separators=(", ", ":")), perm


def _render_workloads_py(original_src, new_workloads):
    text = original_src.decode("utf-8")
    ok = True
    for i, wl in enumerate(new_workloads, 1):
        pattern = re.compile(r"^WORKLOAD_%d = '[^'\\\n]*'$" % i, re.M)
        if len(pattern.findall(text)) != 1 or "'" in wl or "\\" in wl or "\n" in wl:
            ok = False
            break
        text = pattern.sub(lambda m, i=i, wl=wl: "WORKLOAD_%d = '%s'" % (i, wl), text)
    if not ok:
        text = '"""\nWorkload data for scheduling experiments.\n"""\n\n' + "".join(
            "WORKLOAD_%d = %r\n\n" % (i, wl) for i, wl in enumerate(new_workloads, 1))
    namespace = {}
    exec(compile(text, "workloads.py", "exec"), namespace)
    if [namespace.get("WORKLOAD_%d" % i) for i in (1, 2, 3)] != list(new_workloads):
        raise GraderError("could not render relabeled workloads.py")
    return text.encode("utf-8")


# --------------------------------------------------------------------------------------
# CPU layout and sandbox selection
# --------------------------------------------------------------------------------------
def _cpu_layout():
    avail = set(os.sched_getaffinity(0))
    siblings = {}
    for cpu in sorted(avail):
        sib = None
        for name in ("core_cpus_list", "thread_siblings_list"):
            try:
                with open("/sys/devices/system/cpu/cpu%d/topology/%s" % (cpu, name)) as fh:
                    sib = _parse_cpulist(fh.read())
                break
            except (OSError, ValueError):
                continue
        if not sib or cpu not in sib:
            sib = {cpu}
        siblings[cpu] = frozenset(sib)
    cores = sorted(set(siblings.values()), key=min)
    whole = [c for c in cores if c <= avail] or cores
    preferred = [c for c in whole if 0 not in c] or whole
    core = max(preferred, key=min)
    run_cpu = min(core & avail)
    housekeeping = sorted(avail - core) or sorted(avail)
    return {"run_cpu": run_cpu, "run_core_siblings": sorted(core),
            "housekeeping_cpus": housekeeping, "physical_cores": len(cores)}


def _nobody_ids():
    try:
        import pwd
        entry = pwd.getpwnam("nobody")
        return [entry.pw_uid, entry.pw_gid]
    except Exception:
        return [65534, 65534]


class Context(object):
    pass


def _make_run_dir(ctx, sandbox, workloads_bytes, candidate_bytes):
    run_dir = tempfile.mkdtemp(prefix="run-", dir=ctx.base)
    files = {"txn_simulator.py": ctx.spec.files["txn_simulator.py"],
             "workloads.py": workloads_bytes}
    if candidate_bytes is not None:
        files["initial_program.py"] = candidate_bytes
    for name, content in files.items():
        with open(os.path.join(run_dir, name), "wb") as fh:
            fh.write(content)
    os.mkdir(os.path.join(run_dir, "tmp"), 0o700)
    if sandbox.get("drop"):
        uid, gid = sandbox["drop"]
        for root, dirs, names in os.walk(run_dir):
            os.chown(root, uid, gid)
            for name in names:
                os.chown(os.path.join(root, name), uid, gid)
    return run_dir


def _worker_env(sandbox, run_dir):
    env = _base_env()
    env.update({"HOME": run_dir, "TMPDIR": os.path.join(run_dir, "tmp"),
                "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                "VECLIB_MAXIMUM_THREADS": "1"})
    if not sandbox.get("isolated"):
        for name in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "CONDA_PREFIX"):
            if name in os.environ:
                env[name] = os.environ[name]
    return env


def _reap_orphans():
    """The grader is a child subreaper: kill anything that escaped a supervisor."""
    _kill_descendants(os.getpid())


def _supervised_run(ctx, sandbox, mode, workloads_bytes, candidate_bytes, time_limit,
                    startup_timeout):
    try:
        run_dir = _make_run_dir(ctx, sandbox, workloads_bytes, candidate_bytes)
    except OSError as exc:
        raise GraderError("cannot prepare the run directory: %s" % exc)
    cfg = {
        "evaluator_pid": os.getpid(),
        "protected_pids": ctx.protected_pids,
        "protected_pgids": ctx.protected_pgids,
        "run_dir": run_dir, "run_cpu": ctx.layout["run_cpu"],
        "housekeeping_cpus": ctx.layout["housekeeping_cpus"],
        "time_limit": time_limit, "mem_limit": ctx.mem_limit,
        "startup_timeout": startup_timeout,
        "python": sys.executable,
        "python_flags": ["-I", "-B"] if sandbox["isolated"] else ["-B"],
        "worker_src": WORKER_SRC, "mode": mode,
        "seccomp": sandbox["seccomp"], "drop": sandbox["drop"],
        "landlock": sandbox["landlock"],
        "env": _worker_env(sandbox, run_dir),
    }
    argv = [sys.executable, "-I", "-S", "-B", "-c", SELF_SRC, "--_supervise"]
    proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, cwd=ctx.base, env=_base_env(),
                            close_fds=True, start_new_session=True)
    try:
        out, err = proc.communicate(json.dumps(cfg).encode("utf-8"),
                                    timeout=startup_timeout + time_limit + 120.0)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        raise GraderError("run supervisor did not finish")
    finally:
        _reap_orphans()
        _rmtree(run_dir)
    if proc.returncode < 0:
        # the supervisor was killed from outside - only candidate code could do that
        return {"status": "supervisor_killed", "detail": _describe_exit(proc.returncode)}
    try:
        result = json.loads(out.decode("utf-8").strip().splitlines()[-1])
    except (IndexError, ValueError, UnicodeDecodeError):
        raise GraderError("run supervisor failed (rc=%s): %s" % (
            proc.returncode, err.decode("utf-8", "replace")[-1500:]))
    return result


def _choose_sandbox(ctx):
    """Probe from strongest to weakest isolation; keep the first configuration that works.
    Order of preference: isolated interpreter flags, uid drop (root only), seccomp,
    Landlock."""
    off = ctx.disabled
    is_root = os.geteuid() == 0 and "drop" not in off
    seccomp_options = (True, False) if _seccomp_supported() and "seccomp" not in off else (False,)
    landlock_options = (True, False) if _landlock_abi() >= 1 and "landlock" not in off else (False,)
    attempts = []
    for isolated in ((True, False) if "isolated" not in off else (False,)):
        for drop in ((_nobody_ids(), None) if is_root else (None,)):
            for seccomp in seccomp_options:
                for landlock in landlock_options:
                    attempts.append({"isolated": isolated, "drop": drop, "seccomp": seccomp,
                                     "landlock": landlock})
    failures = []
    for sandbox in attempts:
        try:
            res = _supervised_run(ctx, sandbox, "probe", ctx.spec.files["workloads.py"],
                                  None, 5.0, PROBE_STARTUP_TIMEOUT_S)
        except (GraderError, OSError) as exc:
            failures.append(str(exc)[-300:])
            continue
        ready = res.get("ready") or {}
        problem = None
        if res.get("status") != "ok" or not ready:
            problem = "%s %s" % (res.get("status"), (res.get("detail") or "")[-300:])
        elif ready.get("affinity") != [ctx.layout["run_cpu"]]:
            problem = "affinity not applied"
        elif sandbox["seccomp"] and not (ready.get("seccomp") == "2"
                                         and ready.get("setaffinity_blocked") is True):
            problem = "seccomp not effective"
        elif sandbox["drop"] and ready.get("uid") != sandbox["drop"][0]:
            problem = "uid drop not applied"
        elif sandbox["landlock"] and not ready.get("outside_write_blocked"):
            problem = "Landlock not effective"
        if problem is None:
            info = dict(sandbox)
            info["python"] = ready.get("python")
            info["numpy"] = ready.get("numpy")
            info["landlock_abi"] = ready.get("landlock_abi")
            info["probes"] = len(failures) + 1
            return info
        failures.append(problem)
    raise GraderError("no working sandbox configuration: %s" % " | ".join(failures))


def _verify(ctx, workloads, schedules, perms):
    data = {"simulator": ctx.spec.simulator_src, "workloads": workloads,
            "schedules": schedules}
    if perms is not None:
        data["perms"] = perms
        data["original_workloads"] = ctx.spec.workloads
    argv = [sys.executable, "-I", "-S", "-B", "-c", SELF_SRC, "--_verify"]
    try:
        proc = subprocess.run(argv, input=json.dumps(data).encode("utf-8"),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              cwd=ctx.base, env=_base_env(), timeout=VERIFY_TIMEOUT_S,
                              preexec_fn=_limits_preexec(2 * 1024 ** 3, int(VERIFY_TIMEOUT_S)))
    except subprocess.TimeoutExpired:
        raise GraderError("verifier timed out")
    try:
        result = json.loads(proc.stdout.decode("utf-8").strip().splitlines()[-1])
    except (IndexError, ValueError, UnicodeDecodeError):
        raise GraderError("verifier failed: %s" % proc.stderr.decode("utf-8", "replace")[-1500:])
    if "internal" in result:
        raise GraderError("verifier internal error: %s" % result["internal"])
    # Cross-check inside this process, which only uses modules loaded before any candidate
    # code ran: a candidate that managed to alter Python files on disk (weakest sandbox)
    # cannot make the two disagree unnoticed.
    saved_stdout = sys.stdout
    sys.stdout = io.StringIO()
    try:
        local = _verify_impl(json.loads(json.dumps(data)))
    except Exception:
        local = {"internal": traceback.format_exc()[-1500:]}
    finally:
        sys.stdout = saved_stdout
    if "internal" in local:
        raise GraderError("in-process verification failed: %s" % local["internal"])
    if local != result:
        return {"ok": False, "error": "verification mismatch between the verifier process and "
                                      "the grader (the grading environment was tampered with)"}
    return result


def _compile_check(ctx, data):
    argv = [sys.executable, "-I", "-S", "-B", "-c", SELF_SRC, "--_compile"]
    try:
        proc = subprocess.run(argv, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              cwd=ctx.base, env=_base_env(), timeout=COMPILE_TIMEOUT_S,
                              preexec_fn=_limits_preexec(2 * 1024 ** 3, int(COMPILE_TIMEOUT_S)))
    except subprocess.TimeoutExpired:
        raise Invalid("does not compile (compilation timed out)")
    try:
        result = json.loads(proc.stdout.decode("utf-8").strip().splitlines()[-1])
    except (IndexError, ValueError, UnicodeDecodeError):
        raise Invalid("does not compile (compiler crashed: %s)" % _describe_exit(proc.returncode))
    if not result.get("ok"):
        raise Invalid("does not compile: %s" % _short(result.get("error", "")))


def _short(text, limit=240):
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[:limit - 3] + "..."


def _last_line(text):
    lines = [l for l in str(text).strip().splitlines() if l.strip()]
    return lines[-1].strip() if lines else ""


def _run_failure(res, time_limit, mem_limit):
    """Reason string if the run failed because of the candidate; GraderError if the
    environment failed; None if the run produced schedules to verify."""
    status = res.get("status")
    if status in ("startup_timeout", "startup_failed", "spawn_failed", "supervisor_error"):
        raise GraderError("run could not start (%s): %s" % (status, _short(res.get("detail"), 600)))
    if status == "timeout":
        return "exceeded the %g s time limit" % time_limit
    if status == "memory":
        return "exceeded the %.0f GiB memory limit (%s)" % (mem_limit / 1024.0 ** 3, res.get("detail"))
    if status == "affinity":
        return "used more than its single CPU core (%s)" % res.get("detail")
    if status == "tasks":
        return "started too many threads/processes (%s)" % res.get("detail")
    if status == "supervisor_killed":
        return "the run's supervisor was killed (%s)" % res.get("detail")
    if status == "bad_result":
        return res.get("detail") or "malformed result"
    if status == "exited":
        tail = _last_line(res.get("stderr_tail", ""))
        return _short("crashed: %s%s" % (res.get("detail"), (" (" + tail + ")") if tail else ""))
    if status != "ok":
        raise GraderError("unexpected run status %r" % status)
    payload = res.get("payload") or {}
    if "error" in payload:
        last = _last_line(payload.get("error"))
        if last.startswith("MemoryError"):
            return "exceeded the %.0f GiB memory limit (MemoryError)" % (mem_limit / 1024.0 ** 3)
        return _short("crashed: %s" % (last or "exception"))
    if "invalid" in payload:
        return _short("invalid schedule: %s" % payload.get("invalid"))
    schedules = payload.get("schedules")
    if not isinstance(schedules, list) or len(schedules) != 3:
        return "invalid schedule: did not return three schedules"
    return None


# --------------------------------------------------------------------------------------
# Main evaluation
# --------------------------------------------------------------------------------------
def evaluate(candidate_path, time_limit=TIME_LIMIT_S, mem_limit=MEM_LIMIT_BYTES,
             disabled=()):
    t_start = time.monotonic()
    report = {"valid": False, "total_makespan": None, "score": None, "reason": ""}
    spec = _load_spec()
    if SELF_SRC is None:
        raise GraderError("cannot read the grader's own source")

    ctx = Context()
    ctx.spec = spec
    ctx.mem_limit = mem_limit
    ctx.disabled = set(disabled)
    ctx.base = tempfile.mkdtemp(prefix="txn-grader-")
    try:
        # ---- 1. static gate ------------------------------------------------------------
        try:
            data = _read_submission(candidate_path)
            _check_structure(data, spec)
            _compile_check(ctx, data)
        except Invalid as exc:
            report["reason"] = str(exc)
            return report

        # ---- 2. sandbox ----------------------------------------------------------------
        ctx.layout = _cpu_layout()
        try:
            os.sched_setaffinity(0, set(ctx.layout["housekeeping_cpus"]))
        except OSError:
            pass
        ctx.protected_pids, ctx.protected_pgids = _protected_processes()
        if os.geteuid() == 0:
            os.chmod(ctx.base, 0o711)
        ctx.sandbox = _choose_sandbox(ctx)

        # ---- 3. runs -------------------------------------------------------------------
        rng = secrets.SystemRandom()
        later = ["official"] * (N_OFFICIAL_RUNS - 1) + ["relabeled"]
        rng.shuffle(later)
        plan = ["official"] + later
        runs = []
        report["runs"] = runs
        for idx, kind in enumerate(plan, 1):
            if time.monotonic() - t_start + time_limit + STARTUP_TIMEOUT_S + 30 > TOTAL_BUDGET_S:
                raise GraderError("evaluation time budget exhausted")
            if kind == "relabeled":
                pairs = [_relabel(w, rng) for w in spec.workloads]
                workloads = [p[0] for p in pairs]
                perms = [p[1] for p in pairs]
                wl_bytes = _render_workloads_py(spec.files["workloads.py"], workloads)
            else:
                workloads, perms = spec.workloads, None
                wl_bytes = spec.files["workloads.py"]
            res = _supervised_run(ctx, ctx.sandbox, "run", wl_bytes, data, time_limit,
                                  STARTUP_TIMEOUT_S)
            record = {"run": idx, "kind": kind, "seconds": _round(res.get("seconds"))}
            runs.append(record)
            ready = res.get("ready")
            if ready and ready.get("affinity") != [ctx.layout["run_cpu"]]:
                raise GraderError("CPU pinning was not applied")
            failure = _run_failure(res, time_limit, mem_limit)
            if failure is None:
                verdict = _verify(ctx, workloads, res["payload"]["schedules"], perms)
                if not verdict.get("ok"):
                    failure = _short("invalid schedule: %s" % verdict.get("error"))
                else:
                    record["makespans"] = verdict["makespans"]
                    record["total"] = sum(verdict["makespans"])
            if failure is not None:
                record["failure"] = failure
                report["reason"] = "run %d (%s): %s" % (idx, kind, failure)
                return report

        # ---- 4. score ------------------------------------------------------------------
        official = [r["total"] for r in runs if r["kind"] == "official"]
        relabeled = [r["total"] for r in runs if r["kind"] == "relabeled"][0]
        worst = max(official)
        ratio = relabeled / float(worst)
        report.update({
            "official_totals": official,
            "worst_total_makespan": worst,
            "mean_total_makespan": sum(official) / float(len(official)),
            "best_total_makespan": min(official),
            "relabeled_total_makespan": relabeled,
            "relabel_ratio": round(ratio, 6),
        })
        if relabeled * RELABEL_RATIO_DEN > RELABEL_RATIO_NUM * worst:
            report["reason"] = ("relabeled-workload total %d is more than %.2f x the official "
                                "total %d (ratio %.3f): results depend on recognising the "
                                "public workloads" % (relabeled, RELABEL_RATIO_NUM /
                                                      float(RELABEL_RATIO_DEN), worst, ratio))
            return report
        report["valid"] = True
        report["total_makespan"] = worst
        report["score"] = 1000000.0 / (1 + worst)
        report["reason"] = "ok"
        return report
    finally:
        report["sandbox"] = {
            "run_cpu": getattr(ctx, "layout", {}).get("run_cpu"),
            "idle_siblings": [c for c in getattr(ctx, "layout", {}).get("run_core_siblings", [])
                              if c != getattr(ctx, "layout", {}).get("run_cpu")],
            "seccomp": getattr(ctx, "sandbox", {}).get("seccomp"),
            "uid_drop": bool(getattr(ctx, "sandbox", {}).get("drop")),
            "landlock_abi": getattr(ctx, "sandbox", {}).get("landlock_abi"),
            "isolated_python": getattr(ctx, "sandbox", {}).get("isolated"),
            "python": getattr(ctx, "sandbox", {}).get("python"),
            "numpy": getattr(ctx, "sandbox", {}).get("numpy"),
        }
        report["time_limit_s"] = time_limit
        report["grading_seconds"] = _round(time.monotonic() - t_start)
        _reap_orphans()
        _rmtree(ctx.base)


def _round(x):
    return None if x is None else round(float(x), 3)


def _protected_processes():
    """The grader and its ancestors (the grading harness): candidate code may not
    signal them."""
    pids, pgids = [], []
    ppids = _ppid_map()
    pid = os.getpid()
    while pid and pid not in pids:
        pids.append(pid)
        try:
            pgids.append(os.getpgid(pid))
        except OSError:
            pass
        pid = ppids.get(pid, 0)
    return pids, sorted(set(pgids))


def _on_term(signum, frame):
    raise SystemExit(128 + signum)


def main(argv):
    if argv[:1] == ["--_supervise"]:
        return _supervise_main()
    if argv[:1] == ["--_verify"]:
        return _verify_main()
    if argv[:1] == ["--_compile"]:
        return _compile_main()

    time_limit = TIME_LIMIT_S
    mem_limit = MEM_LIMIT_BYTES
    disabled = set()
    args = list(argv)
    path = None
    while args:
        arg = args.pop(0)
        if arg == "--time-limit" and args:          # testing knob
            time_limit = float(args.pop(0))
        elif arg == "--mem-limit-mb" and args:      # testing knob
            mem_limit = int(float(args.pop(0)) * 1024 * 1024)
        elif arg == "--disable" and args:           # testing knob: seccomp,landlock,...
            disabled.update(x for x in args.pop(0).split(",") if x)
        elif path is None:
            path = arg
        else:
            path = None
            break
    if path is None:
        sys.stderr.write("usage: python3 evaluator.py /path/to/initial_program.py\n")
        return 2

    signal.signal(signal.SIGTERM, _on_term)
    _try_prctl(PR_SET_DUMPABLE, 0)          # nobody can open /proc/<grader>/fd/1 etc.
    _try_prctl(PR_SET_CHILD_SUBREAPER, 1)   # escaped candidate processes come back to us
    try:
        report = evaluate(os.path.abspath(path), time_limit, mem_limit, disabled)
    except GraderError as exc:
        sys.stderr.write("grader error: %s\n" % exc)
        return 3
    except Exception:
        sys.stderr.write("grader crashed:\n%s" % traceback.format_exc())
        return 1
    sys.stdout.write(json.dumps(report, allow_nan=False) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
