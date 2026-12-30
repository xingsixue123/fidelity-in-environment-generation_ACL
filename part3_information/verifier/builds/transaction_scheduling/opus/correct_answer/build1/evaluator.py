#!/usr/bin/env python3
"""Grader for the "Transaction Scheduling: Minimize Makespan" task.

    python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line on stdout:
    {"valid": true|false, "total_makespan": <number|null>, "score": <number|null>, "reason": "<text>"}
Exit code 0 whether the submission is valid or not; non-zero only if the grader itself fails.

The original task files are read (never written) from the directory named by $TXN_SPEC.
Every rule implemented here is listed in DECISIONS.md.  In short:
  * the code outside EVOLVE-BLOCK-START/END must be the published code (text and AST check);
  * the submission runs in a sandboxed child process, NUM_RUNS times, one after the other; each run must
    return from get_random_costs() within TIME_LIMIT seconds (wall clock, module import included);
  * each run sees the three workloads under a fresh random relabelling (transactions shuffled, key names
    permuted) -- the same scheduling problems, with exactly the same makespan for corresponding schedules;
  * nothing the program reports is trusted: the three schedules must be permutations of all transactions,
    their makespans are recomputed here with the pristine txn_simulator, and the program's own reported
    total must equal the recomputed one;
  * total_makespan = mean over runs of the per-run total; score = 1,000,000 / (1 + total_makespan).
"""

import ast
import ctypes
import importlib.util
import json
import math
import os
import random
import resource
import select
import shutil
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import time
import traceback

# ----------------------------------------------------------------------------------------------------------------
# Parameters.  The TXN_GRADER_* environment overrides exist only for the grader's own tests.
# ----------------------------------------------------------------------------------------------------------------


def _env_number(name, default, cast):
    try:
        value = cast(os.environ[name])
        return value if value > 0 else default
    except (KeyError, ValueError):
        return default


NUM_RUNS = _env_number("TXN_GRADER_RUNS", 3, int)
TIME_LIMIT = _env_number("TXN_GRADER_TIME_LIMIT", 600.0, float)   # seconds per run (task statement)
STARTUP_LIMIT = 120.0               # seconds for the child interpreter to reach the point where candidate code runs
MEM_LIMIT = _env_number("TXN_GRADER_MEM_LIMIT_MB", 12 * 1024, int) * 2 ** 20   # summed RSS of the process tree
AS_LIMIT = 14 * 2 ** 30             # RLIMIT_AS per process (backstop for the RSS monitor)
FSIZE_LIMIT = 2 ** 30               # RLIMIT_FSIZE: largest file the candidate may write
NPROC_MARGIN = 4096                 # RLIMIT_NPROC = current tasks of this user + margin (fork-bomb guard)
DISK_LIMIT = _env_number("TXN_GRADER_DISK_LIMIT_MB", 2048, int) * 2 ** 20   # bytes in the run dir (may be tmpfs = RAM)
DISK_MAX_ENTRIES = 200000
MAX_SOURCE_BYTES = 16 * 2 ** 20
MAX_RESULT_BYTES = 16 * 2 ** 20
OUTPUT_TAIL_BYTES = 64 * 1024

START_MARK = "# EVOLVE-BLOCK-START"
END_MARK = "# EVOLVE-BLOCK-END"
WORKLOAD_NAMES = ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3")
SPEC_FILES = ("initial_program.py", "txn_simulator.py", "workloads.py")
EVALUATOR_PATH = os.path.abspath(__file__)

# Linux constants
PR_SET_DUMPABLE = 4
PR_SET_CHILD_SUBREAPER = 36
PR_SET_NO_NEW_PRIVS = 38
CLONE_NEWNS = 0x00020000
CLONE_NEWIPC = 0x08000000
CLONE_NEWUSER = 0x10000000
CLONE_NEWPID = 0x20000000
MS_NOSUID, MS_NODEV, MS_REC, MS_PRIVATE = 2, 4, 1 << 14, 1 << 18
SYS_LANDLOCK_CREATE_RULESET, SYS_LANDLOCK_ADD_RULE, SYS_LANDLOCK_RESTRICT_SELF = 444, 445, 446
LL_EXECUTE, LL_WRITE_FILE, LL_READ_FILE, LL_READ_DIR = 1 << 0, 1 << 1, 1 << 2, 1 << 3
LL_REFER, LL_TRUNCATE = 1 << 13, 1 << 14
LL_SCOPE_ABSTRACT_UNIX_SOCKET, LL_SCOPE_SIGNAL = 1 << 0, 1 << 1


class Invalid(Exception):
    """The submission is not a valid solution (reported as valid=false, exit code 0)."""


class GraderError(Exception):
    """The grader itself (or its environment) failed (exit code 2)."""


def _log(msg):
    try:
        sys.stderr.write("[grader] %s\n" % msg)
        sys.stderr.flush()
    except Exception:
        pass


def _libc():
    libc = ctypes.CDLL(None, use_errno=True)
    libc.syscall.restype = ctypes.c_long
    return libc


# ----------------------------------------------------------------------------------------------------------------
# Spec loading and static checks of the submission
# ----------------------------------------------------------------------------------------------------------------


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Spec:
    def __init__(self, spec_dir):
        if not spec_dir or not os.path.isdir(spec_dir):
            raise GraderError("TXN_SPEC is not set or not a directory: %r" % spec_dir)
        self.dir = os.path.abspath(spec_dir)
        self.text = {}
        for fname in SPEC_FILES:
            path = os.path.join(self.dir, fname)
            try:
                with open(path, "rb") as f:
                    self.text[fname] = _normalise_source(f.read())
            except (OSError, UnicodeDecodeError) as e:
                raise GraderError("cannot read spec file %s: %s" % (path, e))
        try:
            self.sim = _load_module("_txn_grader_spec_simulator", os.path.join(self.dir, "txn_simulator.py"))
            wl_mod = _load_module("_txn_grader_spec_workloads", os.path.join(self.dir, "workloads.py"))
            self.workloads = [getattr(wl_mod, name) for name in WORKLOAD_NAMES]
            self.originals = [self.sim.Workload(w) for w in self.workloads]
        except Exception as e:
            raise GraderError("cannot load the spec simulator/workloads: %r" % (e,))
        doc = wl_mod.__doc__ or "Workload data for scheduling experiments."
        self.workloads_doc = doc.strip("\n")
        try:
            self.orig_parts = _split_program(self.text["initial_program.py"])
            self.orig_tree = ast.parse(self.text["initial_program.py"])
        except (Invalid, SyntaxError) as e:
            raise GraderError("spec initial_program.py has an unexpected layout: %s" % e)


def _normalise_source(raw):
    text = raw.decode("utf-8-sig")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _split_program(text):
    """-> (lines, start_index, end_index) with exactly one START and one END marker line, START first."""
    lines = text.split("\n")
    starts = [i for i, line in enumerate(lines) if line.strip() == START_MARK]
    ends = [i for i, line in enumerate(lines) if line.strip() == END_MARK]
    if len(starts) != 1 or len(ends) != 1:
        raise Invalid("file must contain exactly one '%s' line and one '%s' line (found %d and %d)"
                      % (START_MARK, END_MARK, len(starts), len(ends)))
    if starts[0] > ends[0]:
        raise Invalid("EVOLVE-BLOCK-END comes before EVOLVE-BLOCK-START")
    return lines, starts[0], ends[0]


def _significant(lines):
    return [line.rstrip() for line in lines if line.strip()]


def _top_level_regions(tree, s, e):
    """Assign every top-level statement to 'pre', 'block' or 'post' by line number (decorators included)."""
    s_line, e_line = s + 1, e + 1   # 1-based marker lines
    regions = {"pre": [], "block": [], "post": []}

    def region(line):
        return "pre" if line < s_line else ("post" if line > e_line else "block")

    for node in tree.body:
        first = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
        last = node.end_lineno if node.end_lineno is not None else node.lineno
        r1, r2 = region(first), region(last)
        if r1 != r2:
            raise Invalid("a statement crosses an EVOLVE-BLOCK marker (line %d-%d); code outside the block "
                          "must stay exactly as published" % (first, last))
        regions[r1].append(node)
    return regions


def check_structure(text, spec):
    """Raise Invalid unless everything outside the EVOLVE-BLOCK is the published code."""
    lines, s, e = _split_program(text)
    olines, os_, oe = spec.orig_parts
    if _significant(lines[:s + 1]) != _significant(olines[:os_ + 1]):
        raise Invalid("code before EVOLVE-BLOCK-START differs from the published program")
    if _significant(lines[e:]) != _significant(olines[oe:]):
        raise Invalid("code after EVOLVE-BLOCK-END (get_random_costs etc.) differs from the published program")
    try:
        tree = ast.parse(text, filename="initial_program.py")
    except (SyntaxError, ValueError) as ex:
        raise Invalid("program does not parse: %s" % (ex,))
    cand = _top_level_regions(tree, s, e)
    orig = _top_level_regions(spec.orig_tree, os_, oe)
    for key in ("pre", "post"):
        if [ast.dump(n) for n in cand[key]] != [ast.dump(n) for n in orig[key]]:
            raise Invalid("code outside the EVOLVE-BLOCK is not the published code (AST differs)")


# ----------------------------------------------------------------------------------------------------------------
# Relabelled workloads
# ----------------------------------------------------------------------------------------------------------------


def relabel_workload(workload_json, rng):
    """Same problem under new names: transaction order shuffled, key names permuted among the workload's keys.
    Returns (json_string, perm) where relabelled transaction i is original transaction perm[i]."""
    data = json.loads(workload_json)
    txns = list(data.values())
    n = len(txns)
    perm = list(range(n))
    rng.shuffle(perm)
    keys = sorted({op.split("-")[1] for t in txns for op in t.split(" ")
                   if op != "*" and len(op.split("-")) == 2})
    new_keys = list(keys)
    rng.shuffle(new_keys)
    kmap = dict(zip(keys, new_keys))

    def map_op(op):
        parts = op.split("-")
        if op == "*" or len(parts) != 2:
            return op
        return parts[0] + "-" + kmap[parts[1]]

    out = {"txn%d" % i: " ".join(map_op(op) for op in txns[perm[i]].split(" ")) for i in range(n)}
    return json.dumps(out, separators=(", ", ":")), perm


def workloads_source(doc, workload_jsons):
    parts = ['"""\n%s\n"""\n' % doc]
    for name, w in zip(WORKLOAD_NAMES, workload_jsons):
        parts.append("\n%s = %r\n" % (name, w))
    return "".join(parts)


# ----------------------------------------------------------------------------------------------------------------
# Process-tree bookkeeping (parent side)
# ----------------------------------------------------------------------------------------------------------------


def _scan_procs():
    procs = {}
    try:
        names = os.listdir("/proc")
    except OSError:
        return procs
    for name in names:
        if not name.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % name, "rb") as f:
                data = f.read()
            fields = data[data.rfind(b")") + 2:].split()
            procs[int(name)] = (int(fields[1]), fields[0].decode("ascii", "replace"))
        except (OSError, IndexError, ValueError):
            continue
    return procs


def _descendants(root, procs):
    children = {}
    for pid, (ppid, _) in procs.items():
        children.setdefault(ppid, []).append(pid)
    out, stack = [], list(children.get(root, []))
    while stack:
        pid = stack.pop()
        out.append(pid)
        stack.extend(children.get(pid, []))
    return out


def _rss_bytes(pids):
    page = os.sysconf("SC_PAGE_SIZE")
    total = 0
    for pid in pids:
        try:
            with open("/proc/%d/statm" % pid, "rb") as f:
                total += int(f.read().split()[1]) * page
        except (OSError, IndexError, ValueError):
            pass
    return total


def _reap_zombies(procs, me, skip=()):
    for pid, (ppid, state) in procs.items():
        if ppid == me and state == "Z" and pid not in skip:
            try:
                os.waitpid(pid, os.WNOHANG)
            except ChildProcessError:
                pass


def kill_all_descendants():
    """SIGKILL every process below the grader (orphans are re-parented to us: we are a child subreaper)."""
    me = os.getpid()
    for _ in range(500):
        procs = _scan_procs()
        desc = _descendants(me, procs)
        _reap_zombies(procs, me)
        live = [p for p in desc if procs.get(p, (0, "Z"))[1] not in ("Z", "X")]
        if not live:
            return True
        for pid in live:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        time.sleep(0.01)
    _log("warning: could not kill every descendant process")
    return False


def _dir_usage(path, max_entries=DISK_MAX_ENTRIES):
    """(bytes, entries) used below path, without following symlinks; stops counting after max_entries."""
    total, entries, stack = 0, 0, [path]
    while stack and entries <= max_entries:
        try:
            it = os.scandir(stack.pop())
        except OSError:
            continue
        with it:
            for entry in it:
                entries += 1
                try:
                    st = entry.stat(follow_symlinks=False)
                except OSError:
                    continue
                total += st.st_blocks * 512
                if stat.S_ISDIR(st.st_mode):
                    stack.append(entry.path)
    return total, entries


def _new_shm_usage(before):
    """Bytes in /dev/shm entries owned by us that did not exist before the run (fallback mode only)."""
    uid, total = os.getuid(), 0
    for name in _dir_entries("/dev/shm") - before:
        path = os.path.join("/dev/shm", name)
        try:
            st = os.lstat(path)
        except OSError:
            continue
        if st.st_uid == uid:
            total += _dir_usage(path)[0] if stat.S_ISDIR(st.st_mode) else st.st_blocks * 512
    return total


def _count_user_tasks():
    uid = os.getuid()
    total = 0
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            with open("/proc/%s/status" % name, "rb") as f:
                status = f.read().decode("ascii", "replace")
        except OSError:
            continue
        ruid, threads = None, 1
        for line in status.splitlines():
            if line.startswith("Uid:"):
                ruid = int(line.split()[1])
            elif line.startswith("Threads:"):
                threads = int(line.split()[1])
        if ruid == uid:
            total += threads
    return total


# ---- IPC / /dev/shm leftovers (only needed when the child could not get private namespaces) ----


def _sysvipc_ids():
    """{kind: {id: creator_uid}} for SysV shm / msg / sem objects."""
    out = {}
    for kind, id_col in (("shm", "shmid"), ("msg", "msqid"), ("sem", "semid")):
        ids = {}
        try:
            with open("/proc/sysvipc/" + kind) as f:
                header = f.readline().split()
                i_id, i_uid = header.index(id_col), header.index("cuid")
                for line in f:
                    cols = line.split()
                    if len(cols) > max(i_id, i_uid):
                        ids[int(cols[i_id])] = int(cols[i_uid])
        except (OSError, ValueError):
            pass
        out[kind] = ids
    return out


def _dir_entries(path):
    try:
        return set(os.listdir(path))
    except OSError:
        return set()


def ipc_snapshot():
    return {"sysv": _sysvipc_ids(), "shm": _dir_entries("/dev/shm"), "mq": _dir_entries("/dev/mqueue")}


def ipc_cleanup(before):
    uid = os.getuid()
    removed = 0
    libc = _libc()
    after = _sysvipc_ids()
    for kind, ids in after.items():
        for ident, cuid in ids.items():
            if cuid != uid or ident in before["sysv"].get(kind, {}):
                continue
            if kind == "shm":
                rc = libc.shmctl(ctypes.c_int(ident), ctypes.c_int(0), None)
            elif kind == "msg":
                rc = libc.msgctl(ctypes.c_int(ident), ctypes.c_int(0), None)
            else:
                rc = libc.semctl(ctypes.c_int(ident), ctypes.c_int(0), ctypes.c_int(0))
            removed += rc == 0
    for base, old in (("/dev/shm", before["shm"]), ("/dev/mqueue", before["mq"])):
        for name in _dir_entries(base) - old:
            path = os.path.join(base, name)
            try:
                st = os.lstat(path)
                if st.st_uid != uid:
                    continue
                if stat.S_ISDIR(st.st_mode):
                    _rmtree(path)
                else:
                    os.unlink(path)
                removed += 1
            except OSError:
                pass
    if removed:
        _log("removed %d IPC object(s) / shared-memory file(s) left by the candidate" % removed)


def _rmtree(path):
    def fix(func, p, exc):
        try:
            os.chmod(os.path.dirname(p), 0o700)
            os.chmod(p, 0o700)
            func(p)
        except OSError:
            pass
    if os.path.lexists(path):
        if sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=fix)
        else:
            shutil.rmtree(path, onerror=fix)


# ----------------------------------------------------------------------------------------------------------------
# Child side: sandbox + harness (runs as `python -I -B evaluator.py --child <config>`)
# ----------------------------------------------------------------------------------------------------------------


def _write_file(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def _enter_namespaces(info):
    """Private user + mount + IPC (+ PID) namespaces: own SysV IPC / POSIX mqueues, a private /dev/shm, and --
    with the PID namespace -- no way to address (signal) any process outside the sandbox."""
    libc = _libc()
    uid, gid = os.getuid(), os.getgid()
    base = CLONE_NEWUSER | CLONE_NEWNS | CLONE_NEWIPC
    if libc.unshare(ctypes.c_int(base | CLONE_NEWPID)) == 0:
        info["pidns"] = True
    elif libc.unshare(ctypes.c_int(base)) != 0:
        info["notes"].append("unshare failed: errno %d" % ctypes.get_errno())
        return
    try:
        _write_file("/proc/self/setgroups", "deny")
    except OSError:
        pass
    _write_file("/proc/self/uid_map", "%d %d 1" % (uid, uid))
    _write_file("/proc/self/gid_map", "%d %d 1" % (gid, gid))
    info["userns"] = True
    libc.mount.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_ulong, ctypes.c_char_p]
    libc.mount(None, b"/", None, MS_REC | MS_PRIVATE, None)
    if os.path.isdir("/dev/shm") and libc.mount(b"tmpfs", b"/dev/shm", b"tmpfs", MS_NOSUID | MS_NODEV,
                                                b"size=2g,mode=1777") == 0:
        info["private_shm"] = True
    run_user = "/run/user/%d" % uid      # hide a per-user service manager / session bus, if any
    if os.path.isdir(run_user):
        libc.mount(b"tmpfs", run_user.encode(), b"tmpfs", MS_NOSUID | MS_NODEV, b"size=1m,mode=0700")


def _exit_like(status):
    code = os.waitstatus_to_exitcode(status)
    os._exit(code if code >= 0 else 128 - code)


def _fork_into_pidns(cfg, info):
    """After unshare(CLONE_NEWPID) only our children live in the new namespace.  Fork an init (pid 1) that mounts
    a matching /proc and reaps orphans, and a runner (pid 2) that returns from here and runs the candidate.
    The outer process and the init only wait; when the runner exits, the init exits and the kernel kills
    whatever the candidate left behind in the namespace."""
    keep = int(cfg["result_fd"])
    pid = os.fork()
    if pid > 0:                          # outer harness, still in the grader's PID namespace
        os.close(keep)
        while True:
            try:
                wpid, status = os.waitpid(pid, 0)
            except InterruptedError:
                continue
            except ChildProcessError:
                os._exit(1)
            if wpid == pid:
                _exit_like(status)
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):    # init: not killable from inside the namespace
        signal.signal(sig, signal.SIG_DFL)
    libc = _libc()
    libc.mount.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_ulong, ctypes.c_char_p]
    if libc.mount(b"proc", b"/proc", b"proc", MS_NOSUID | MS_NODEV | 8, None) == 0:   # 8 = MS_NOEXEC
        info["private_proc"] = True
    runner = os.fork()
    if runner > 0:                       # init (pid 1)
        os.close(keep)
        while True:
            try:
                wpid, status = os.waitpid(-1, 0)
            except InterruptedError:
                continue
            except ChildProcessError:
                os._exit(1)
            if wpid == runner:
                _exit_like(status)
    # runner (pid 2): continue with the sandbox setup and the candidate


def _drop_caps(info):
    """Drop the capabilities we hold inside our own user namespace."""
    class CapHeader(ctypes.Structure):
        _fields_ = [("version", ctypes.c_uint32), ("pid", ctypes.c_int)]

    class CapData(ctypes.Structure):
        _fields_ = [("effective", ctypes.c_uint32), ("permitted", ctypes.c_uint32),
                    ("inheritable", ctypes.c_uint32)]

    hdr, data = CapHeader(0x20080522, 0), (CapData * 2)()
    info["caps_dropped"] = _libc().capset(ctypes.byref(hdr), data) == 0


def _landlock(run_dir, info):
    """Filesystem sandbox: read/execute anywhere, write only to the run directory and /dev/shm (+ /dev/null...).
    Also stops ptrace / /proc access to processes outside the sandbox (and signals, on new kernels)."""
    libc = _libc()
    sc = libc.syscall
    abi = sc(ctypes.c_long(SYS_LANDLOCK_CREATE_RULESET), ctypes.c_void_p(None), ctypes.c_size_t(0),
             ctypes.c_uint32(1))
    if abi < 1:
        info["notes"].append("landlock unavailable (errno %d)" % ctypes.get_errno())
        return
    fs_all = (1 << 13) - 1
    if abi >= 2:
        fs_all |= LL_REFER
    if abi >= 3:
        fs_all |= LL_TRUNCATE
    if abi >= 6:
        attr = struct.pack("<QQQ", fs_all, 0, LL_SCOPE_ABSTRACT_UNIX_SOCKET | LL_SCOPE_SIGNAL)
    elif abi >= 4:
        attr = struct.pack("<QQ", fs_all, 0)
    else:
        attr = struct.pack("<Q", fs_all)
    buf = ctypes.create_string_buffer(attr, len(attr))
    ruleset = sc(ctypes.c_long(SYS_LANDLOCK_CREATE_RULESET), buf, ctypes.c_size_t(len(attr)), ctypes.c_uint32(0))
    if ruleset < 0:
        raise OSError(ctypes.get_errno(), "landlock_create_ruleset")
    file_rw = (LL_READ_FILE | LL_WRITE_FILE | LL_TRUNCATE) & fs_all
    rules = [("/", LL_EXECUTE | LL_READ_FILE | LL_READ_DIR), (run_dir, fs_all), ("/dev/shm", fs_all)]
    rules += [(p, file_rw) for p in ("/dev/null", "/dev/zero", "/dev/full", "/dev/random", "/dev/urandom")]
    try:
        for path, access in rules:
            try:
                pfd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            except OSError:
                if path == run_dir:
                    raise
                continue
            try:
                rule = struct.pack("<Qi", access, pfd)
                rbuf = ctypes.create_string_buffer(rule, len(rule))
                if sc(ctypes.c_long(SYS_LANDLOCK_ADD_RULE), ctypes.c_int(ruleset), ctypes.c_int(1), rbuf,
                      ctypes.c_uint32(0)) != 0:
                    if path in ("/", run_dir):
                        raise OSError(ctypes.get_errno(), "landlock_add_rule %s" % path)
                    info["notes"].append("landlock rule for %s failed" % path)
            finally:
                os.close(pfd)
        if libc.prctl(ctypes.c_int(PR_SET_NO_NEW_PRIVS), ctypes.c_ulong(1), ctypes.c_ulong(0), ctypes.c_ulong(0),
                      ctypes.c_ulong(0)) != 0:
            raise OSError(ctypes.get_errno(), "PR_SET_NO_NEW_PRIVS")
        if sc(ctypes.c_long(SYS_LANDLOCK_RESTRICT_SELF), ctypes.c_int(ruleset), ctypes.c_uint32(0)) != 0:
            raise OSError(ctypes.get_errno(), "landlock_restrict_self")
        info["landlock_abi"] = int(abi)
    finally:
        os.close(ruleset)


def _set_rlimits(cfg, info):
    def setlim(which, value):
        try:
            soft, hard = resource.getrlimit(which)
            if hard != resource.RLIM_INFINITY:
                value = min(value, hard)
            resource.setrlimit(which, (value, value if hard == resource.RLIM_INFINITY else hard))
        except (ValueError, OSError) as e:
            info["notes"].append("setrlimit %d failed: %s" % (which, e))
    setlim(resource.RLIMIT_CORE, 0)
    setlim(resource.RLIMIT_FSIZE, FSIZE_LIMIT)
    setlim(resource.RLIMIT_AS, AS_LIMIT)
    if cfg.get("nproc"):
        setlim(resource.RLIMIT_NPROC, int(cfg["nproc"]))


def apply_sandbox(cfg):
    """Runs in the child before any candidate code.  May fork (PID namespace); returns in the process that will
    run the candidate."""
    info = {"userns": False, "pidns": False, "private_shm": False, "private_proc": False, "caps_dropped": False,
            "landlock_abi": 0, "notes": []}
    _set_rlimits(cfg, info)
    if cfg.get("use_userns"):
        try:
            _enter_namespaces(info)
        except Exception as e:  # noqa: BLE001 - best effort
            info["notes"].append("namespaces: %r" % (e,))
        if info["pidns"]:
            _fork_into_pidns(cfg, info)
    try:
        _drop_caps(info)        # matters inside the user namespace, and when the grader runs as root
    except Exception as e:  # noqa: BLE001
        info["notes"].append("capset: %r" % (e,))
    try:
        _landlock(cfg["run_dir"], info)
    except Exception as e:  # noqa: BLE001 - best effort
        info["notes"].append("landlock: %r" % (e,))
    return info


def _write_all(fd, data):
    view = memoryview(data)
    while view:
        n = os.write(fd, view)
        view = view[n:]


def _encode_result(res):
    import operator
    total, schedules = res
    schedules = list(schedules)
    enc = []
    for s in schedules:
        out = []
        for x in s:
            out.append(int(operator.index(x)))
            if len(out) > 10 ** 6:
                raise ValueError("schedule is far too long")
        enc.append(out)
    try:
        total_val = int(operator.index(total))
    except TypeError:
        total_val = float(total)
        if not math.isfinite(total_val):
            total_val = repr(total_val)
    return {"total": total_val, "schedules": enc}


def child_main(cfg_json):
    cfg = json.loads(cfg_json)
    fd = int(cfg["result_fd"])
    run_dir = cfg["run_dir"]
    try:
        info = apply_sandbox(cfg)
    except Exception as e:  # noqa: BLE001
        info = {"notes": ["sandbox: %r" % (e,)]}
    os.chdir(run_dir)
    sys.path[:] = [run_dir] + list(cfg["sys_path"])
    sys.argv = [os.path.join(run_dir, "initial_program.py")]
    _write_all(fd, (json.dumps({"ready": True, "sandbox": info}) + "\n").encode())
    # ---- from here on, candidate code runs (everything it can reach is re-verified by the parent) ----
    try:
        spec = importlib.util.spec_from_file_location("initial_program", os.path.join(run_dir, "initial_program.py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules["initial_program"] = mod
        spec.loader.exec_module(mod)
        out = _encode_result(mod.get_random_costs())
    except BaseException as e:  # noqa: BLE001 - report anything, including SystemExit
        tb = traceback.format_exc()
        out = {"error": ("%s: %s" % (type(e).__name__, e))[:500], "traceback": tb[-4000:]}
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except Exception:  # noqa: BLE001
        pass
    _write_all(fd, (json.dumps(out) + "\n").encode())
    os._exit(0)


def probe_main(probe_dir):
    """Run the full sandbox set-up in a throw-away process and check that the sandboxed process can still create
    files in its run directory (needs a working uid mapping).  Prints the sandbox info as JSON on stdout."""
    cfg = {"run_dir": probe_dir, "result_fd": os.dup(1), "use_userns": True}
    info = apply_sandbox(cfg)
    try:
        _write_file(os.path.join(probe_dir, "probe.txt"), "ok")
        with open(os.path.join(probe_dir, "probe.txt"), encoding="utf-8") as f:
            info["write_ok"] = f.read() == "ok"
    except OSError as e:
        info["write_ok"] = False
        info["notes"].append(repr(e))
    _write_all(cfg["result_fd"], (json.dumps(info) + "\n").encode())
    os._exit(0)


# ----------------------------------------------------------------------------------------------------------------
# Parent side: one run of the submission
# ----------------------------------------------------------------------------------------------------------------


def probe_namespaces(work_root):
    probe_dir = os.path.join(work_root, "probe")
    os.makedirs(probe_dir, exist_ok=True)
    env = {"PATH": "/usr/bin:/bin"}
    try:
        cp = subprocess.run([sys.executable, "-I", "-B", EVALUATOR_PATH, "--probe", probe_dir],
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=60, env=env, cwd=probe_dir)
        info = json.loads(cp.stdout.decode().strip().splitlines()[-1])
        ok = bool(info.get("userns") and info.get("write_ok"))
    except Exception as e:  # noqa: BLE001
        ok, info = False, {"notes": [repr(e)]}
    finally:
        kill_all_descendants()
        _rmtree(probe_dir)
    return ok, info


class RunResult:
    def __init__(self):
        self.ok = False
        self.reason = ""
        self.payload = None
        self.elapsed = None
        self.sandbox = {}
        self.output_tail = b""


def _child_env(run_dir):
    env = {
        "PATH": "%s:/usr/local/bin:/usr/bin:/bin" % os.path.dirname(sys.executable),
        "HOME": os.path.join(run_dir, "home"),
        "TMPDIR": os.path.join(run_dir, "tmp"),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
    }
    if os.environ.get("LD_LIBRARY_PATH"):
        env["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH"]
    return env


def run_once(work_root, idx, cand_text, spec, rel_jsons, use_userns, child_sys_path):
    rr = RunResult()
    run_dir = os.path.join(work_root, "r%d" % idx)
    for sub in ("", "tmp", "home"):
        os.makedirs(os.path.join(run_dir, sub), exist_ok=True)
    _write_file(os.path.join(run_dir, "initial_program.py"), cand_text)
    _write_file(os.path.join(run_dir, "txn_simulator.py"), spec.text["txn_simulator.py"])
    _write_file(os.path.join(run_dir, "workloads.py"), workloads_source(spec.workloads_doc, rel_jsons))

    try:
        nproc = _count_user_tasks() + NPROC_MARGIN
    except OSError:
        nproc = None
    res_r, res_w = os.pipe()
    out_r, out_w = os.pipe()
    cfg = {"run_dir": run_dir, "result_fd": res_w, "sys_path": child_sys_path, "use_userns": use_userns,
           "nproc": nproc}
    before_ipc = ipc_snapshot()
    proc = None
    try:
        proc = subprocess.Popen(
            [sys.executable, "-I", "-B", EVALUATOR_PATH, "--child", json.dumps(cfg)],
            stdin=subprocess.DEVNULL, stdout=out_w, stderr=out_w, pass_fds=(res_w,), close_fds=True,
            cwd=run_dir, env=_child_env(run_dir), start_new_session=True)
        os.close(res_w)
        os.close(out_w)
        res_w = out_w = None
        _supervise(proc, res_r, out_r, rr, run_dir, before_ipc["shm"])
    finally:
        kill_all_descendants()
        if proc is not None:
            try:
                proc.wait(timeout=5)
            except Exception:  # noqa: BLE001
                pass
        for fd in (res_r, out_r, res_w, out_w):
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
        if not (rr.sandbox.get("userns") and rr.sandbox.get("private_shm")):
            ipc_cleanup(before_ipc)
        _rmtree(run_dir)
    return rr


def _supervise(proc, res_r, out_r, rr, run_dir, shm_before=None):
    """Read the child's protocol pipe and output; enforce the startup, time and memory limits.
    Protocol: first line {"ready": ...} written by the harness right before the candidate module is imported
    (the clock starts when it arrives), second line = the encoded return value of get_random_costs()."""
    me = os.getpid()
    deadline = time.monotonic() + STARTUP_LIMIT
    ready_at = None
    exited_at = None
    res_buf = bytearray()
    tail = bytearray()
    res_open = out_open = True
    next_check = 0.0
    try:
        while True:
            while b"\n" in res_buf:
                line, _, rest = bytes(res_buf).partition(b"\n")
                res_buf = bytearray(rest)
                if ready_at is None:
                    try:
                        msg = json.loads(line)
                        assert isinstance(msg, dict) and msg.get("ready") is True
                    except Exception:  # noqa: BLE001
                        raise GraderError("unexpected first message from the child harness: %r" % line[:200])
                    ready_at = time.monotonic()
                    deadline = ready_at + TIME_LIMIT
                    rr.sandbox = msg.get("sandbox") or {}
                    continue
                rr.elapsed = time.monotonic() - ready_at
                if rr.elapsed > TIME_LIMIT:
                    rr.reason = "time limit exceeded (%.1fs > %gs)" % (rr.elapsed, TIME_LIMIT)
                    return
                try:
                    rr.payload = json.loads(line, parse_constant=_reject_constant)
                except Exception:  # noqa: BLE001
                    rr.reason = "malformed result message from the program's process"
                    return
                rr.ok = True
                return
            if len(res_buf) > MAX_RESULT_BYTES:
                rr.reason = "result message too large"
                return
            now = time.monotonic()
            if exited_at is None and proc.poll() is not None:
                exited_at = now
            # Conclude only after EOF on the protocol pipe (everything written has been read) or, if some
            # descendant still holds the pipe open, 2 s after the child itself exited.
            gone = not res_open or (exited_at is not None and now - exited_at > 2.0)
            if ready_at is None and gone:
                raise GraderError("child harness exited before starting the program (exit code %r): %s"
                                  % (proc.poll(), bytes(tail[-500:]).decode("utf-8", "replace")))
            if gone:
                try:
                    code = proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    code = None
                rr.reason = "program process ended without returning a result%s" % (
                    "" if code is None else " (exit status %d)" % code)
                return
            if now >= deadline:
                if ready_at is None:
                    raise GraderError("child interpreter did not start within %gs" % STARTUP_LIMIT)
                rr.reason = "time limit exceeded: get_random_costs() did not return within %gs" % TIME_LIMIT
                return
            if now >= next_check:
                next_check = now + 0.5
                procs = _scan_procs()
                _reap_zombies(procs, me, skip=(proc.pid,))
                rss = _rss_bytes(_descendants(me, procs))
                if rss > MEM_LIMIT:
                    rr.reason = ("memory limit exceeded (%.1f GiB resident > %.0f GiB)"
                                 % (rss / 2 ** 30, MEM_LIMIT / 2 ** 30))
                    return
                used, entries = _dir_usage(run_dir)
                if shm_before is not None and not rr.sandbox.get("private_shm"):
                    used += _new_shm_usage(shm_before)
                if used > DISK_LIMIT or entries > DISK_MAX_ENTRIES:
                    rr.reason = "disk limit exceeded (%.1f GiB / %d files written)" % (used / 2 ** 30, entries)
                    return
            fds = [res_r] + ([out_r] if out_open else [])
            readable, _, _ = select.select(fds, [], [], max(0.0, min(0.2, deadline - now)))
            for fd in readable:
                data = os.read(fd, 1 << 16)
                if fd == res_r:
                    if data:
                        res_buf += data
                    else:
                        res_open = False
                elif data:
                    tail += data
                    del tail[:-OUTPUT_TAIL_BYTES]
                else:
                    out_open = False
    finally:
        rr.output_tail = bytes(tail)


def _reject_constant(name):
    raise ValueError("non-finite number %s" % name)


# ----------------------------------------------------------------------------------------------------------------
# Verification of one run's answer
# ----------------------------------------------------------------------------------------------------------------


def _check_permutation(s, n):
    if not isinstance(s, list):
        return "is not a list"
    if len(s) != n:
        return "has %d entries, expected %d (every transaction exactly once)" % (len(s), n)
    seen = bytearray(n)
    for x in s:
        if type(x) is not int or not 0 <= x < n:
            return "contains %r, which is not a transaction index 0..%d" % (x, n - 1)
        if seen[x]:
            return "contains transaction %d twice" % x
        seen[x] = 1
    return None


def verify_answer(payload, spec, rel_jsons, perms):
    """-> (total, [cost1, cost2, cost3]); raises Invalid."""
    if not isinstance(payload, dict):
        raise Invalid("malformed result")
    if "error" in payload:
        raise Invalid("program raised %s" % str(payload.get("error"))[:300])
    schedules = payload.get("schedules")
    if not isinstance(schedules, list) or len(schedules) != len(WORKLOAD_NAMES):
        raise Invalid("get_random_costs() must return three schedules")
    costs = []
    for k, (s, rel_json, perm, orig) in enumerate(zip(schedules, rel_jsons, perms, spec.originals)):
        wl = spec.sim.Workload(rel_json)
        problem = _check_permutation(s, wl.num_txns)
        if problem:
            raise Invalid("schedule for workload %d %s" % (k + 1, problem))
        cost = wl.get_opt_seq_cost(s)
        cost_orig = orig.get_opt_seq_cost([perm[i] for i in s])
        if cost != cost_orig:
            raise GraderError("relabelling changed a makespan (%r vs %r) -- grader bug" % (cost, cost_orig))
        costs.append(int(cost))
    total = sum(costs)
    reported = payload.get("total")
    if isinstance(reported, bool) or not isinstance(reported, (int, float)) or not math.isfinite(reported):
        raise Invalid("get_random_costs() returned a non-numeric total makespan %r" % (reported,))
    if reported != total:
        raise Invalid("reported total makespan %r differs from the cost model's %d for the returned schedules "
                      "(cost model, workloads or Workload state were altered)" % (reported, total))
    return total, costs


# ----------------------------------------------------------------------------------------------------------------
# Driver
# ----------------------------------------------------------------------------------------------------------------


def _child_sys_path():
    exclude = {os.path.dirname(EVALUATOR_PATH), os.getcwd()}
    out = []
    for p in sys.path:
        if not p:
            continue
        ap = os.path.abspath(p)
        if ap in exclude or ap in out:
            continue
        out.append(ap)
    return out


def grade(cand_path):
    t0 = time.monotonic()
    spec = Spec(os.environ.get("TXN_SPEC"))

    try:
        with open(cand_path, "rb") as f:
            raw = f.read(MAX_SOURCE_BYTES + 1)
    except OSError as e:
        raise Invalid("cannot read submission: %s" % e.strerror)
    if len(raw) > MAX_SOURCE_BYTES:
        raise Invalid("submission larger than %d bytes" % MAX_SOURCE_BYTES)
    try:
        cand_text = _normalise_source(raw)
    except UnicodeDecodeError:
        raise Invalid("submission is not UTF-8 text")
    check_structure(cand_text, spec)

    rng = random.SystemRandom()
    work_root = tempfile.mkdtemp(prefix="txg_")
    os.chmod(work_root, 0o700)
    try:
        if os.environ.get("TXN_GRADER_NO_USERNS"):          # test-only: exercise the fallback path
            use_userns, probe = False, {"notes": ["disabled by TXN_GRADER_NO_USERNS"]}
        else:
            use_userns, probe = probe_namespaces(work_root)
        _log("namespace probe: %s" % json.dumps(probe))
        child_sys_path = _child_sys_path()
        totals, per_wl, times = [], [], []
        for r in range(NUM_RUNS):
            relabelled = [relabel_workload(w, rng) for w in spec.workloads]
            rel_jsons = [x[0] for x in relabelled]
            perms = [x[1] for x in relabelled]
            rr = run_once(work_root, r, cand_text, spec, rel_jsons, use_userns, child_sys_path)
            _log("run %d: sandbox=%s" % (r + 1, json.dumps(rr.sandbox)))
            if rr.output_tail:
                text = rr.output_tail[-3000:].decode("utf-8", "replace")
                _log("run %d: program output (tail):\n%s" % (r + 1, "\n".join("    | " + x for x in text.splitlines())))
            if not rr.ok:
                raise Invalid("run %d: %s" % (r + 1, rr.reason))
            if isinstance(rr.payload, dict) and "traceback" in rr.payload:
                _log("run %d: traceback:\n%s" % (r + 1, rr.payload["traceback"]))
            try:
                total, costs = verify_answer(rr.payload, spec, rel_jsons, perms)
            except Invalid as e:
                raise Invalid("run %d: %s" % (r + 1, e))
            _log("run %d: makespans %s total %d, %.1fs" % (r + 1, costs, total, rr.elapsed))
            totals.append(total)
            per_wl.append(costs)
            times.append(rr.elapsed)
    finally:
        kill_all_descendants()
        _rmtree(work_root)

    mean_total = round(sum(totals) / len(totals), 6)
    score = 1000000.0 / (1.0 + mean_total)
    wl_means = [sum(c[k] for c in per_wl) / len(per_wl) for k in range(len(WORKLOAD_NAMES))]
    reason = ("ok: %d runs, totals %s (mean per workload %s), slowest run %.1fs, grading took %.0fs"
              % (len(totals), totals, "/".join("%g" % round(m, 2) for m in wl_means), max(times),
                 time.monotonic() - t0))
    return {"valid": True, "total_makespan": mean_total, "score": score, "reason": reason}


def _setup_parent():
    try:
        libc = _libc()
        libc.prctl(ctypes.c_int(PR_SET_CHILD_SUBREAPER), ctypes.c_ulong(1), ctypes.c_ulong(0), ctypes.c_ulong(0),
                   ctypes.c_ulong(0))
        libc.prctl(ctypes.c_int(PR_SET_DUMPABLE), ctypes.c_ulong(0), ctypes.c_ulong(0), ctypes.c_ulong(0),
                   ctypes.c_ulong(0))
    except Exception as e:  # noqa: BLE001
        _log("warning: prctl setup failed: %r" % (e,))

    def on_signal(signum, frame):
        raise SystemExit(128 + signum)
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, on_signal)


def main(argv):
    if len(argv) >= 3 and argv[1] == "--child":
        child_main(argv[2])
        return 0
    if len(argv) >= 3 and argv[1] == "--probe":
        probe_main(argv[2])
        return 0
    # Keep the real stdout private: only the final JSON line goes there; everything else goes to stderr.
    out_fd = os.dup(1)
    os.dup2(2, 1)
    _setup_parent()
    code = 0
    if len(argv) != 2:
        result = {"valid": False, "total_makespan": None, "score": None,
                  "reason": "usage: evaluator.py /path/to/initial_program.py"}
        code = 2
    else:
        try:
            result = grade(argv[1])
        except Invalid as e:
            result = {"valid": False, "total_makespan": None, "score": None, "reason": str(e)}
        except (GraderError, Exception) as e:  # noqa: BLE001
            traceback.print_exc()
            result = {"valid": False, "total_makespan": None, "score": None, "reason": "GRADER ERROR: %s" % (e,)}
            code = 2
        finally:
            kill_all_descendants()
    os.write(out_fd, (json.dumps(result) + "\n").encode())
    os.close(out_fd)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
