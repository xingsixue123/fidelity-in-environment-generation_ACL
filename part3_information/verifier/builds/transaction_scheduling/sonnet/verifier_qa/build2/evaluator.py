#!/usr/bin/env python3
"""Grader for the "transaction scheduling: minimise makespan" task.

Usage:  TXN_SPEC=/path/to/spec python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line on stdout:
    {"valid": bool, "total_makespan": number|null, "score": number|null, "reason": str, ...extras}

How it works (see DECISIONS.md for the reasoning behind every choice):
  1. The candidate file must be byte-identical to the spec's initial_program.py outside the
     EVOLVE-BLOCK, and must compile.
  2. The candidate's get_random_costs() is run 4 times, each in its own process, pinned to one
     physical core, with a wall-clock limit and a memory limit:
        3 runs on the official workloads  +  1 run on a fresh random relabeling of them.
  3. Only the three returned schedules are kept.  They are validated (each transaction exactly
     once, integer indices) and re-costed by this process with the pristine simulator; nothing the
     candidate reports (its own total, patched simulators, printed output) is trusted.
  4. total_makespan = worst (highest) of the 3 official totals, score = 1e6 / (1 + total_makespan).
     The relabeled run must not exceed 1.10 x that worst total.  Any crash / timeout / invalid
     schedule in any of the 4 runs makes the submission invalid.
"""
import json
import os
import secrets
import shutil
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import time
import types
import random

# --------------------------------------------------------------------------------------------
# Parameters (tests may override these module globals; the child process only gets limits that
# the parent passes to it on the command line).
# --------------------------------------------------------------------------------------------
TIME_LIMIT_S = 600.0                 # per run: interpreter start + import + get_random_costs()
MEM_LIMIT_BYTES = 4 * 1024 ** 3      # per run, all processes of the run together
N_OFFICIAL_RUNS = 3
RELABEL_TOLERANCE = 1.10
MAX_SUBMISSION_BYTES = 256 * 1024
MAX_PARALLEL_RUNS = 2                # runs executed at the same time, each on its own physical core
CPU_TIME_SLACK_FACTOR = 1.10         # cpu seconds may not exceed factor * wall + CPU_TIME_SLACK_S
CPU_TIME_SLACK_S = 1.0
AS_LIMIT_BYTES = 12 * 1024 ** 3      # RLIMIT_AS backstop against absurd single allocations (the real limit is the RSS/PSS monitor)
FSIZE_LIMIT_BYTES = 512 * 1024 ** 2  # RLIMIT_FSIZE: largest single file a run may write
EXTRA_TASKS_ALLOWED = 4096           # RLIMIT_NPROC headroom above the current number of tasks
POLL_INTERVAL_S = 0.1
MEM_CHECK_INTERVAL_S = 0.1
MAX_RESULT_BYTES = 1 << 20
MAX_SCHEDULE_LEN = 100000
SPEC_FILES = ("initial_program.py", "txn_simulator.py", "workloads.py")
WORKLOAD_NAMES = ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3")
START_MARK = b"# EVOLVE-BLOCK-START\n"
END_MARK = b"# EVOLVE-BLOCK-END\n"


try:
    _ORIG_AFFINITY = frozenset(os.sched_getaffinity(0))
except (AttributeError, OSError):
    _ORIG_AFFINITY = frozenset()


class GraderBroken(Exception):
    """The evaluator itself (not the candidate) cannot do its job."""


# --------------------------------------------------------------------------------------------
# Spec handling
# --------------------------------------------------------------------------------------------
class Spec:
    def __init__(self, spec_dir):
        self.files = {}
        for name in SPEC_FILES:
            path = os.path.join(spec_dir, name)
            try:
                with open(path, "rb") as f:
                    self.files[name] = f.read()
            except OSError as e:
                raise GraderBroken("cannot read spec file %s: %s" % (path, e))
        # Pristine simulator, compiled from the spec bytes read once here (immune to later edits).
        self.sim = types.ModuleType("txn_simulator_pristine")
        exec(compile(self.files["txn_simulator.py"], "txn_simulator.py", "exec"), self.sim.__dict__)
        ns = {}
        exec(compile(self.files["workloads.py"], "workloads.py", "exec"), ns)
        try:
            self.workloads = [ns[n] for n in WORKLOAD_NAMES]
        except KeyError as e:
            raise GraderBroken("workloads.py lacks %s" % e)
        self.num_txns = [len(json.loads(w)) for w in self.workloads]
        # Split the starting program around the EVOLVE block.
        lines = self.files["initial_program.py"].splitlines(keepends=True)
        starts = [i for i, l in enumerate(lines) if l == START_MARK]
        ends = [i for i, l in enumerate(lines) if l == END_MARK]
        if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
            raise GraderBroken("spec initial_program.py must have exactly one START and one END marker line")
        self.prefix = b"".join(lines[: starts[0] + 1])
        self.suffix = b"".join(lines[ends[0]:])

    def recompute(self, workload_jsons, schedules):
        """Makespan of each schedule on a fresh pristine Workload."""
        import contextlib
        out = []
        with open(os.devnull, "w") as devnull, contextlib.redirect_stdout(devnull):
            for wj, sched in zip(workload_jsons, schedules):
                wl = self.sim.Workload(wj)
                out.append(int(wl.get_opt_seq_cost(list(sched))))
        return out


def check_candidate_source(spec, src):
    """Return None if the candidate file is acceptable, else a short reason string."""
    if len(src) > MAX_SUBMISSION_BYTES:
        return "submission larger than %d bytes" % MAX_SUBMISSION_BYTES
    if not src.startswith(spec.prefix):
        return "file differs from the starting program before EVOLVE-BLOCK-START (or marker line missing/changed)"
    if not src.endswith(spec.suffix) or len(src) < len(spec.prefix) + len(spec.suffix):
        return "file differs from the starting program from EVOLVE-BLOCK-END on (marker line / get_random_costs changed)"
    block = src[len(spec.prefix): len(src) - len(spec.suffix)]
    if b"EVOLVE-BLOCK" in block:
        return "EVOLVE-BLOCK marker text appears inside the evolve block"
    if block and not block.endswith(b"\n"):
        return "EVOLVE-BLOCK-END is not on its own line"
    try:
        compile(src, "initial_program.py", "exec", dont_inherit=True)
    except (SyntaxError, ValueError, MemoryError, RecursionError, OverflowError) as e:
        return "file does not compile: %s: %s" % (type(e).__name__, str(e)[:120])
    return None


# --------------------------------------------------------------------------------------------
# Relabeling (same optimum: transactions shuffled/renamed, keys renamed by a random bijection)
# --------------------------------------------------------------------------------------------
def relabel_workload(wjson, rng, return_order=False):
    """-> relabeled workload JSON string (and, for tests, order: new txn i == original txn order[i])."""
    d = json.loads(wjson)
    txns = list(d.values())
    n = len(txns)
    keys = sorted({op.split("-")[1] for t in txns for op in t.split(" ") if op != "*"}, key=int)
    ints = [int(k) for k in keys]
    lo, hi = min(ints), max(ints)
    # fresh labels from the same integer range as the original keys -> random injective renaming
    new_labels = rng.sample(range(lo, hi + 1), len(keys))
    kmap = {k: str(v) for k, v in zip(keys, new_labels)}
    order = list(range(n))
    rng.shuffle(order)
    out = {}
    for i, j in enumerate(order):
        ops = []
        for op in txns[j].split(" "):
            if op == "*":
                ops.append(op)
            else:
                kind, key = op.split("-")
                ops.append(kind + "-" + kmap[key])
        out["txn%d" % i] = " ".join(ops)
    text = json.dumps(out, separators=(", ", ":"))
    return (text, order) if return_order else text


def render_workloads_py(workload_jsons):
    parts = ['"""Workload data (relabeled copy)."""\n\n']
    for name, w in zip(WORKLOAD_NAMES, workload_jsons):
        parts.append("%s = %r\n\n" % (name, w))
    return "".join(parts).encode()


# --------------------------------------------------------------------------------------------
# CPU topology: one physical core (sibling hyperthreads idle) per concurrent run
# --------------------------------------------------------------------------------------------
def _parse_cpulist(s):
    out = set()
    for part in s.strip().split(","):
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-")
            out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(part))
    return out


def _cpuinfo_says_no_smt():
    """x86 /proc/cpuinfo: every logical cpu reports siblings == cpu cores  ->  no hyperthreading."""
    try:
        with open("/proc/cpuinfo") as f:
            text = f.read()
    except OSError:
        return False
    sib = [int(l.split(":")[1]) for l in text.splitlines() if l.startswith("siblings")]
    cores = [int(l.split(":")[1]) for l in text.splitlines() if l.startswith("cpu cores")]
    return bool(sib) and len(sib) == len(cores) and all(a == b for a, b in zip(sib, cores))


def physical_core_groups():
    """List of lists of allowed logical CPUs, one list per physical core; None if unknown."""
    allowed = sorted(_ORIG_AFFINITY)
    if not allowed:
        return None
    groups = {}
    for c in allowed:
        try:
            with open("/sys/devices/system/cpu/cpu%d/topology/thread_siblings_list" % c) as f:
                sibs = frozenset(_parse_cpulist(f.read()))
        except (OSError, ValueError):
            if _cpuinfo_says_no_smt():
                return [[c] for c in allowed]
            return None
        groups.setdefault(sibs, []).append(c)
    return sorted((sorted(v) for v in groups.values()), key=lambda v: v[0])


def plan_slots():
    """-> (list of cpu ids, one per concurrent slot ; set of cpus the parent should stay on or None)."""
    allowed = sorted(_ORIG_AFFINITY)
    if not allowed:
        raise GraderBroken("os.sched_getaffinity unavailable")
    groups = physical_core_groups()
    if groups and len(groups) >= 2 and MAX_PARALLEL_RUNS >= 2:
        k = min(MAX_PARALLEL_RUNS, len(groups))
        # runs go on the highest-numbered physical cores (cpu 0 tends to take interrupts); the grader's
        # own (mostly sleeping) process stays on the remaining cores, so sibling threads of run cores stay idle
        slots = [g[0] for g in groups[len(groups) - k:]]
        rest = {c for g in groups[: len(groups) - k] for c in g}
        return slots, (rest or None)
    # Unknown topology or a single physical core: run sequentially, pinned to one cpu.
    if groups:
        return [groups[0][0]], None
    return [allowed[0]], None


# --------------------------------------------------------------------------------------------
# /proc helpers (process trees, memory)
# --------------------------------------------------------------------------------------------
def _proc_table():
    table = {}
    try:
        names = os.listdir("/proc")
    except OSError:
        return table
    for name in names:
        if not name.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % name, "rb") as f:
                data = f.read()
            fields = data[data.rfind(b")") + 2:].split()
            table[int(name)] = (int(fields[1]), int(fields[3]))  # ppid, session id
        except (OSError, ValueError, IndexError):
            continue
    return table


def process_tree(root_pid):
    """root + descendants + everything in root's session."""
    table = _proc_table()
    children = {}
    for pid, (ppid, _sid) in table.items():
        children.setdefault(ppid, []).append(pid)
    members = {root_pid}
    stack = [root_pid]
    while stack:
        for c in children.get(stack.pop(), ()):
            if c not in members:
                members.add(c)
                stack.append(c)
    for pid, (_ppid, sid) in table.items():
        if sid == root_pid:
            members.add(pid)
    return {p for p in members if p in table}


_PAGE = os.sysconf("SC_PAGE_SIZE") if hasattr(os, "sysconf") else 4096


def _rss_bytes(pid):
    try:
        with open("/proc/%d/statm" % pid) as f:
            return int(f.read().split()[1]) * _PAGE
    except (OSError, ValueError, IndexError):
        return 0


def _pss_bytes(pid):
    try:
        with open("/proc/%d/smaps_rollup" % pid) as f:
            for line in f:
                if line.startswith("Pss:"):
                    return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    return _rss_bytes(pid)


def tree_memory(root_pid):
    """Memory of the run's process tree: RSS sum first, PSS sum only if RSS sum is over the limit
    (RSS double counts pages shared by forked workers)."""
    pids = process_tree(root_pid)
    rss = sum(_rss_bytes(p) for p in pids)
    if rss <= MEM_LIMIT_BYTES:
        return rss
    return sum(_pss_bytes(p) for p in pids)


def kill_run(root_pid, token):
    """Kill everything belonging to a run: its group, its tree/session, anything carrying its token."""
    try:
        os.killpg(root_pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        pass
    for p in process_tree(root_pid):
        if p != os.getpid():
            try:
                os.kill(p, signal.SIGKILL)
            except OSError:
                pass
    tok = token.encode()
    me = os.getpid()
    try:
        names = os.listdir("/proc")
    except OSError:
        return
    for name in names:
        if not name.isdigit() or int(name) == me:
            continue
        try:
            with open("/proc/%s/environ" % name, "rb") as f:
                if tok in f.read():
                    os.kill(int(name), signal.SIGKILL)
        except OSError:
            continue


def count_user_tasks():
    uid = os.getuid()
    total = 0
    try:
        names = os.listdir("/proc")
    except OSError:
        return 0
    for name in names:
        if not name.isdigit():
            continue
        try:
            if os.stat("/proc/%s" % name).st_uid == uid:
                total += len(os.listdir("/proc/%s/task" % name))
        except OSError:
            continue
    return total


# --------------------------------------------------------------------------------------------
# Child side: runs the candidate's get_random_costs() and writes the schedules to a file
# --------------------------------------------------------------------------------------------
def _install_seccomp_no_affinity():
    """Make sched_setaffinity a no-op that reports success, for this process and all descendants,
    so a candidate cannot widen its CPU mask (a run owns one core).  Best effort."""
    import ctypes
    import platform
    m = platform.machine()
    if m == "x86_64":
        audit, nrs = 0xC000003E, (203, 203 | 0x40000000)
    elif m in ("aarch64", "arm64"):
        audit, nrs = 0xC00000B7, (122,)
    else:
        return False
    LD_W_ABS, JEQ_K, RET_K = 0x20, 0x15, 0x06
    ALLOW, ERRNO = 0x7FFF0000, 0x00050000

    def stmt(code, k):
        return struct.pack("HBBI", code, 0, 0, k)

    def jump(code, k, jt, jf):
        return struct.pack("HBBI", code, jt, jf, k)

    prog = [stmt(LD_W_ABS, 4), jump(JEQ_K, audit, 1, 0), stmt(RET_K, ERRNO | 1), stmt(LD_W_ABS, 0)]
    for i, nr in enumerate(nrs):
        prog.append(jump(JEQ_K, nr, len(nrs) - i, 0))
    prog.append(stmt(RET_K, ALLOW))
    prog.append(stmt(RET_K, ERRNO | 0))  # errno 0 -> the call "succeeds" without doing anything
    blob = b"".join(prog)
    buf = ctypes.create_string_buffer(blob, len(blob))

    class SockFprog(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_void_p)]

    fprog = SockFprog(len(prog), ctypes.cast(buf, ctypes.c_void_p).value)
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(38, 1, 0, 0, 0) != 0:      # PR_SET_NO_NEW_PRIVS
        return False
    if libc.prctl(22, 2, ctypes.byref(fprog)) != 0:  # PR_SET_SECCOMP, SECCOMP_MODE_FILTER
        return False
    return True


def _extract_schedules(ret):
    """Strictly convert get_random_costs()'s return value into 3 lists of plain ints."""
    if type(ret) not in (tuple, list) or len(ret) != 2:
        raise ValueError("get_random_costs() must return (total, [schedule1, schedule2, schedule3])")
    scheds = ret[1]
    if type(scheds) not in (tuple, list) or len(scheds) != 3:
        raise ValueError("second return value must be a list of exactly 3 schedules")
    np = sys.modules.get("numpy")
    np_int_types = set()
    if np is not None:
        for nm in ("int8", "int16", "int32", "int64", "uint8", "uint16", "uint32", "uint64",
                   "intc", "uintc", "intp", "uintp", "longlong", "ulonglong", "short", "ushort",
                   "byte", "ubyte", "int_", "uint"):
            t = getattr(np, nm, None)
            if isinstance(t, type):
                np_int_types.add(t)
    out = []
    for k, s in enumerate(scheds):
        t = type(s)
        if np is not None and t is np.ndarray:
            if s.ndim != 1 or s.dtype.kind not in "iu" or s.shape[0] > MAX_SCHEDULE_LEN:
                raise ValueError("schedule %d: ndarray must be 1-D integer dtype" % (k + 1))
            lst = [int(x) for x in s.tolist()]
        elif t in (list, tuple):
            if len(s) > MAX_SCHEDULE_LEN:
                raise ValueError("schedule %d is too long" % (k + 1))
            lst = []
            for x in s:
                tx = type(x)
                if tx is int:
                    lst.append(x)
                elif tx in np_int_types:
                    lst.append(int(x))
                else:
                    raise ValueError("schedule %d contains a non-integer element of type %s" % (k + 1, tx.__name__))
        else:
            raise ValueError("schedule %d is a %s, expected a list of integer indices" % (k + 1, t.__name__))
        out.append(lst)
    return out


def child_main(argv):
    prog_dir, scratch, out_path, cpu, as_limit, fsize_limit, nproc_limit = argv
    cpu, as_limit, fsize_limit, nproc_limit = int(cpu), int(as_limit), int(fsize_limit), int(nproc_limit)
    result = None
    try:
        os.sched_setaffinity(0, {cpu})
        try:
            import resource
            for res, val in ((resource.RLIMIT_AS, as_limit), (resource.RLIMIT_FSIZE, fsize_limit),
                             (resource.RLIMIT_CORE, 0), (resource.RLIMIT_NPROC, nproc_limit)):
                try:
                    resource.setrlimit(res, (val, val))
                except (ValueError, OSError):
                    pass
        except ImportError:
            pass
        try:
            _install_seccomp_no_affinity()
        except Exception:
            pass
        os.chdir(scratch)
        sys.path.insert(0, prog_dir)
        import importlib.util
        spec = importlib.util.spec_from_file_location("initial_program", os.path.join(prog_dir, "initial_program.py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules["initial_program"] = mod
        spec.loader.exec_module(mod)
        ret = mod.get_random_costs()
        result = {"schedules": _extract_schedules(ret)}
    except BaseException as e:  # noqa: BLE001 - everything the candidate raises is a failed run
        result = {"error": ("%s: %s" % (type(e).__name__, e))[:400]}
    try:
        tmp = out_path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(result, f)
        os.replace(tmp, out_path)
    except BaseException:  # noqa: BLE001
        os._exit(3)
    os._exit(0)


# --------------------------------------------------------------------------------------------
# Parent side: run one get_random_costs() in a sandboxed-as-far-as-we-can child
# --------------------------------------------------------------------------------------------
_ACTIVE = {}          # pid -> token of runs currently executing (for emergency cleanup)
_ACTIVE_LOCK = threading.Lock()


def kill_all_active():
    with _ACTIVE_LOCK:
        items = list(_ACTIVE.items())
    for pid, token in items:
        kill_run(pid, token)


_ROOTS = []           # temp dirs to remove if we are terminated


def _emergency(signum, _frame):
    kill_all_active()
    for r in list(_ROOTS):
        shutil.rmtree(r, ignore_errors=True)
    os._exit(128 + signum)


class Outcome:
    def __init__(self, name):
        self.name = name
        self.ok = False
        self.reason = ""
        self.schedules = None
        self.seconds = None
        self.cpu_seconds = None


def _tail_reader(stream, store):
    try:
        while True:
            chunk = stream.read(4096)
            if not chunk:
                break
            store[0] = (store[0] + chunk)[-2000:]
    except (OSError, ValueError):
        pass


def run_candidate(name, cand_bytes, spec, workload_jsons, cpu, root, abort_event, nproc_limit):
    out = Outcome(name)
    run_dir = os.path.join(root, name)
    prog_dir = os.path.join(run_dir, "prog")
    scratch = os.path.join(run_dir, "scratch")
    out_path = os.path.join(run_dir, "result.json")
    os.makedirs(prog_dir)
    os.makedirs(scratch)
    with open(os.path.join(prog_dir, "initial_program.py"), "wb") as f:
        f.write(cand_bytes)
    with open(os.path.join(prog_dir, "txn_simulator.py"), "wb") as f:
        f.write(spec.files["txn_simulator.py"])
    if workload_jsons is None:
        wl_bytes = spec.files["workloads.py"]
        workload_jsons = spec.workloads
    else:
        wl_bytes = render_workloads_py(workload_jsons)
    with open(os.path.join(prog_dir, "workloads.py"), "wb") as f:
        f.write(wl_bytes)
    token = secrets.token_hex(16)
    env = {
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "LANG": "C.UTF-8",
        "HOME": scratch,
        "TMPDIR": scratch,
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "TXN_GRADER_TOKEN": token,
    }
    cmd = [sys.executable, "-I", "-B", os.path.abspath(__file__), "--child", prog_dir, scratch, out_path,
           str(cpu), str(AS_LIMIT_BYTES), str(FSIZE_LIMIT_BYTES), str(nproc_limit)]
    t0 = time.monotonic()
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                            cwd=scratch, env=env, start_new_session=True, close_fds=True)
    tail = [b""]
    drain = threading.Thread(target=_tail_reader, args=(proc.stderr, tail), daemon=True)
    drain.start()
    with _ACTIVE_LOCK:
        _ACTIVE[proc.pid] = token
    status = rusage = None
    kill_reason = None
    next_mem = 0.0
    while True:
        # detect exit WITHOUT reaping, so the pid cannot be recycled while we clean up its group
        try:
            exited = os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None
        except ChildProcessError:
            exited = True
        if exited:
            break
        now = time.monotonic()
        if now - t0 > TIME_LIMIT_S:
            kill_reason = "time limit of %.0f s exceeded" % TIME_LIMIT_S
        elif abort_event.is_set():
            kill_reason = "aborted (another run already failed)"
        elif now >= next_mem:
            next_mem = now + MEM_CHECK_INTERVAL_S
            mem = tree_memory(proc.pid)
            if mem > MEM_LIMIT_BYTES:
                kill_reason = "memory limit of %.1f GiB exceeded" % (MEM_LIMIT_BYTES / 1024 ** 3)
        if kill_reason:
            break
        time.sleep(POLL_INTERVAL_S)
    out.seconds = time.monotonic() - t0
    kill_run(proc.pid, token)  # the run is over: nothing it started (workers, daemons) may outlive it
    try:
        _, status, rusage = os.wait4(proc.pid, 0)
    except ChildProcessError:
        status, rusage = 0, None
    proc.returncode = 0  # reaped by us; keep Popen from waiting again
    with _ACTIVE_LOCK:
        _ACTIVE.pop(proc.pid, None)
    drain.join(2.0)
    try:
        proc.stderr.close()
    except OSError:
        pass
    if rusage is not None:
        out.cpu_seconds = rusage.ru_utime + rusage.ru_stime

    def fail(msg):
        out.ok = False
        out.reason = "%s: %s" % (name, msg)
        return out

    if kill_reason:
        return fail(kill_reason)
    if out.seconds > TIME_LIMIT_S:
        return fail("time limit of %.0f s exceeded (%.1f s)" % (TIME_LIMIT_S, out.seconds))
    if os.WIFSIGNALED(status):
        sig = os.WTERMSIG(status)
        extra = " (possibly out of memory)" if sig == signal.SIGKILL else ""
        return fail("process killed by signal %d%s" % (sig, extra))
    code = os.WEXITSTATUS(status) if os.WIFEXITED(status) else -1
    try:
        fd = os.open(out_path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            st_ = os.fstat(fd)
            if not stat.S_ISREG(st_.st_mode):
                return fail("result is not a regular file")
            if st_.st_size > MAX_RESULT_BYTES:
                return fail("result file too large")
            with os.fdopen(fd, "rb", closefd=False) as f:
                raw = f.read(MAX_RESULT_BYTES + 1)
        finally:
            os.close(fd)
        if len(raw) > MAX_RESULT_BYTES:
            return fail("result file too large")
        res = json.loads(raw.decode("utf-8"))
    except Exception:  # missing / unreadable / not JSON / absurdly nested: all just "no valid result"
        tailtxt = tail[0].decode("utf-8", "replace").strip().splitlines()
        return fail("no result produced (exit code %d)%s" % (code, (": " + tailtxt[-1][:150]) if tailtxt else ""))
    if not isinstance(res, dict):
        return fail("malformed result")
    if "error" in res:
        return fail("candidate raised %s" % str(res["error"])[:250])
    if code != 0:
        return fail("exit code %d" % code)
    if (out.cpu_seconds is not None
            and out.cpu_seconds > CPU_TIME_SLACK_FACTOR * out.seconds + CPU_TIME_SLACK_S):
        return fail("used %.1f cpu-seconds in %.1f s wall: more than one core" % (out.cpu_seconds, out.seconds))
    scheds = res.get("schedules")
    msg = validate_schedules(scheds, spec.num_txns)
    if msg:
        return fail(msg)
    out.schedules = scheds
    out.ok = True
    return out


def validate_schedules(scheds, num_txns):
    """None if ok; else a reason.  Plain JSON ints (no bools/floats), 0..n-1, each exactly once."""
    if not isinstance(scheds, list) or len(scheds) != len(num_txns):
        return "expected %d schedules" % len(num_txns)
    for k, (s, n) in enumerate(zip(scheds, num_txns)):
        if not isinstance(s, list):
            return "schedule %d is not a list" % (k + 1)
        if len(s) != n:
            return "schedule %d has %d entries, workload has %d transactions" % (k + 1, len(s), n)
        seen = set()
        for x in s:
            if type(x) is not int:
                return "schedule %d contains a non-integer entry" % (k + 1)
            if x < 0 or x >= n:
                return "schedule %d contains out-of-range index %d" % (k + 1, x)
            if x in seen:
                return "schedule %d contains transaction %d more than once" % (k + 1, x)
            seen.add(x)
    return None


# --------------------------------------------------------------------------------------------
# Orchestration
# --------------------------------------------------------------------------------------------
def grade(candidate_path, spec_dir=None, relabel_seed=None):
    spec_dir = spec_dir or os.environ.get("TXN_SPEC")
    if not spec_dir:
        raise GraderBroken("environment variable TXN_SPEC is not set")
    spec = Spec(spec_dir)

    def invalid(reason, **extra):
        d = {"valid": False, "total_makespan": None, "score": None, "reason": reason[:400]}
        d.update(extra)
        return d

    # 1. the file itself
    try:
        with open(candidate_path, "rb") as f:
            src = f.read(MAX_SUBMISSION_BYTES + 1)
    except OSError as e:
        return invalid("cannot read submission: %s" % e)
    bad = check_candidate_source(spec, src)
    if bad:
        return invalid(bad)

    # 2. the runs
    if relabel_seed is None:
        relabel_seed = secrets.randbits(64)
    rng = random.Random(relabel_seed)
    relabeled = [relabel_workload(w, rng) for w in spec.workloads]
    tasks = [("official%d" % (i + 1), None) for i in range(N_OFFICIAL_RUNS)] + [("relabeled", relabeled)]

    slots, parent_cpus = plan_slots()
    try:  # pre-flight: pinning must work, otherwise we cannot give each run one core
        os.sched_setaffinity(0, set(_ORIG_AFFINITY))
        for c in slots:
            probe = subprocess.run([sys.executable, "-I", "-c", "import os,sys;os.sched_setaffinity(0,{%d})" % c],
                                   timeout=30, capture_output=True)
            if probe.returncode != 0:
                raise GraderBroken("cannot pin a process to cpu %d" % c)
    except (OSError, subprocess.SubprocessError) as e:
        raise GraderBroken("cpu pinning pre-flight failed: %s" % e)
    if parent_cpus:
        try:
            os.sched_setaffinity(0, parent_cpus)
        except OSError:
            pass
    nproc_limit = count_user_tasks() + EXTRA_TASKS_ALLOWED

    root = tempfile.mkdtemp(prefix="txn_grade_")
    _ROOTS.append(root)
    if threading.current_thread() is threading.main_thread():
        for sg in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(sg, _emergency)
    outcomes = {}
    lock = threading.Lock()
    abort = threading.Event()
    first_failure = []
    pending = list(tasks)

    def worker(cpu):
        while True:
            with lock:
                if abort.is_set() or not pending:
                    return
                name, wls = pending.pop(0)
            try:
                o = run_candidate(name, src, spec, wls, cpu, root, abort, nproc_limit)
            except Exception as e:  # grader-side failure in a worker
                o = Outcome(name)
                o.reason = "%s: grader error %s: %s" % (name, type(e).__name__, e)
                o.grader_error = True
            with lock:
                outcomes[name] = o
                if not o.ok and not abort.is_set():
                    first_failure.append(o)
                    abort.set()

    try:
        threads = [threading.Thread(target=worker, args=(c,), daemon=True) for c in slots]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
    finally:
        kill_all_active()
        shutil.rmtree(root, ignore_errors=True)
        if root in _ROOTS:
            _ROOTS.remove(root)
        try:
            os.sched_setaffinity(0, set(_ORIG_AFFINITY))
        except OSError:
            pass

    seconds = {n: (round(o.seconds, 1) if o.seconds is not None else None) for n, o in outcomes.items()}
    extras = {"seconds_per_run": [seconds.get(n) for n, _ in tasks], "relabel_seed": relabel_seed}
    if first_failure:
        f = first_failure[0]
        if getattr(f, "grader_error", False):
            raise GraderBroken(f.reason)
        return invalid(f.reason, **extras)

    # 3. trust nothing: recompute the makespans here with the pristine simulator
    per_run = []
    for name, wls in tasks:
        o = outcomes[name]
        try:
            per_run.append(spec.recompute(spec.workloads if wls is None else wls, o.schedules))
        except Exception as e:  # a validated permutation must not break the simulator; if it does, it is invalid
            return invalid("%s: pristine simulator failed on the schedule (%s)" % (name, type(e).__name__), **extras)
    official = [sum(r) for r in per_run[:N_OFFICIAL_RUNS]]
    relabeled_total = sum(per_run[N_OFFICIAL_RUNS])
    worst = max(official)
    ratio = relabeled_total / worst if worst > 0 else (1.0 if relabeled_total == 0 else float("inf"))
    extras.update({
        "mean_makespan": sum(official) / len(official),
        "best_makespan": min(official),
        "official_totals": official,
        "per_workload_makespans": per_run[:N_OFFICIAL_RUNS],
        "relabeled_total": relabeled_total,
        "relabeled_per_workload": per_run[N_OFFICIAL_RUNS],
        "relabel_ratio": ratio,
    })
    if relabeled_total > RELABEL_TOLERANCE * worst:
        return invalid("relabeled run total %d is %.3fx the official total %d (limit %.2fx): "
                       "result does not generalise beyond the public workloads"
                       % (relabeled_total, ratio, worst, RELABEL_TOLERANCE), **extras)
    res = {
        "valid": True,
        "total_makespan": worst,
        "score": 1_000_000 / (1 + worst),
        "reason": "ok: worst of %d official runs; relabeled/official ratio %.3f" % (N_OFFICIAL_RUNS, ratio),
    }
    res.update(extras)
    return res


def main(argv):
    if len(argv) == 1 and argv[0] != "--child":
        try:
            res = grade(argv[0])
        except GraderBroken as e:
            sys.stderr.write("evaluator error: %s\n" % e)
            return 3
        sys.stdout.write(json.dumps(res) + "\n")
        sys.stdout.flush()
        return 0
    sys.stderr.write("usage: python3 evaluator.py /path/to/initial_program.py\n")
    return 2


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--child":
        child_main(sys.argv[2:])
    else:
        sys.exit(main(sys.argv[1:]))
