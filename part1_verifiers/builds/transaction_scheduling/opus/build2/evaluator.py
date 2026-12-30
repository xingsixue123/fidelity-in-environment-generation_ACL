#!/usr/bin/env python3
"""Grader for the "Transaction Scheduling: Minimize Makespan" task.

    python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line on stdout:
    {"valid": bool, "total_makespan": number|null, "score": number|null, "reason": str}
Exit code 0 whether or not the submission is valid; non-zero only if the evaluator
itself (or its environment) is broken.

How it works (details and rationale in DECISIONS.md):
  1. The pristine task files are read from $TXN_SPEC and checked against pinned hashes.
  2. Only the EVOLVE-BLOCK of the submission is taken; everything outside it must be
     AST-identical to the original, and the program actually run is
     original prefix + candidate block + original suffix.
  3. The program runs in a separate, sandboxed child process (fresh temp dir, rlimits,
     Landlock write-restriction, seccomp filter against signalling/ptracing the grader,
     uid drop when the grader runs as root).  Candidate code (import + get_random_costs)
     gets 600 s wall clock, measured by the grader.
  4. The grader never trusts numbers coming from the child: it only takes the three
     schedules, checks that each is a permutation of the workload's transaction ids,
     and recomputes the makespans with its own pristine copy of the simulator.
  5. One run on the published workloads (must succeed) plus 2..4 runs on randomly
     relabelled but isomorphic copies of the workloads (transactions shuffled, keys
     renamed).  total_makespan = median over the relabelled runs, so memorised /
     hard-coded / cached answers for the public instance do not pay off.
  6. score = 1_000_000 / (1 + total_makespan).
"""

import ast
import contextlib
import ctypes
import hashlib
import io
import json
import math
import os
import random
import select
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
import types

# --------------------------------------------------------------------------------------
# Protocol constants
# --------------------------------------------------------------------------------------
TIME_LIMIT = float(os.environ.get("TXN_EVAL_TEST_TIME_LIMIT", "600"))  # s per run (test override)
TIME_GRACE = 2.0                 # s, IPC / scheduling slack on top of TIME_LIMIT
STARTUP_LIMIT = 60.0             # s for the (trusted) runner to start before candidate code
PREFLIGHT_LIMIT = 30.0           # s per preflight attempt (startup and run each)
PREFLIGHT_BUDGET = 240.0         # s; after this only the plain configuration is still tried
MIN_RELABELED_RUNS = 2
MAX_RELABELED_RUNS = 4
OPTIONAL_RUN_DEADLINE = 28 * 60  # no optional run is started after this many s of evaluation
MAX_SUBMISSION_BYTES = 5_000_000
MAX_RESULT_BYTES = 8_000_000
MAX_SCHEDULE_LEN = 100_000
NOBODY_UID = 65534
NOBODY_GID = 65534

START_MARKER = "# EVOLVE-BLOCK-START"
END_MARKER = "# EVOLVE-BLOCK-END"
WORKLOAD_NAMES = ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3")

# sha256 of the published task files (text with "\n" line endings) / workload strings.
PINNED = {
    "initial_program.py": "f38cea06e252799611995267f10f019fa4937d9ba51c185f2e08f50986e5894a",
    "txn_simulator.py": "71796ebe55c65541915462762df8969b69fe2f6dc845098af2e16cd171293be2",
    "WORKLOAD_1": "cced5f6c3d9a57ddf666b924637eb2f97c0eb645924f63d142b968330a54f293",
    "WORKLOAD_2": "5f2d28b129f849525f09041ed334368e47c0c8b6d9e77b4767f88776600941da",
    "WORKLOAD_3": "75315ba38600a6b684aab14b3cf1e84f3e8c8afaa3c9242e14f01933b47bcdf6",
}


class Invalid(Exception):
    """The submission is not a valid solution (reported as valid=false, exit 0)."""


class EvaluatorError(Exception):
    """The evaluator or its environment is broken (non-zero exit)."""


def log(msg):
    try:
        sys.stderr.write("[evaluator] %s\n" % msg)
        sys.stderr.flush()
    except Exception:
        pass


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _norm_newlines(text):
    return text.replace("\r\n", "\n").replace("\r", "\n")


# --------------------------------------------------------------------------------------
# Pristine task files
# --------------------------------------------------------------------------------------
class Spec:
    def __init__(self, spec_dir):
        self.dir = spec_dir
        self.template = self._read("initial_program.py")
        self.sim_src = self._read("txn_simulator.py")
        self.workloads_src = self._read("workloads.py")
        self.workloads = self._parse_workloads(self.workloads_src)
        problems = []
        for name, text in (("initial_program.py", self.template), ("txn_simulator.py", self.sim_src)):
            if _sha(text) != PINNED[name]:
                problems.append(name)
        for name in WORKLOAD_NAMES:
            if _sha(self.workloads[name]) != PINNED[name]:
                problems.append(name)
        if problems:
            raise EvaluatorError("task files in %s do not match the published task: %s"
                                 % (spec_dir, ", ".join(problems)))
        self.sim = self._load_simulator()
        self._workload_cache = {}
        self.num_txns = {}
        for name in WORKLOAD_NAMES:
            self.num_txns[name] = self.workload_obj(self.workloads[name]).num_txns

    def _read(self, name):
        path = os.path.join(self.dir, name)
        try:
            with open(path, "rb") as f:
                return _norm_newlines(f.read().decode("utf-8"))
        except (OSError, UnicodeDecodeError) as e:
            raise EvaluatorError("cannot read task file %s: %s" % (path, e))

    @staticmethod
    def _parse_workloads(src):
        out = {}
        for node in ast.parse(src).body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 \
                    and isinstance(node.targets[0], ast.Name) and node.targets[0].id in WORKLOAD_NAMES:
                out[node.targets[0].id] = ast.literal_eval(node.value)
        missing = [n for n in WORKLOAD_NAMES if not isinstance(out.get(n), str)]
        if missing:
            raise EvaluatorError("workloads.py lacks %s" % ", ".join(missing))
        return out

    def _load_simulator(self):
        # txn_simulator imports numpy but never uses it; fall back to a stub so the
        # grader's own cost computation never depends on numpy being importable.
        saved = sys.modules.get("numpy")
        try:
            import numpy  # noqa: F401
        except Exception:
            sys.modules["numpy"] = types.ModuleType("numpy")
        mod = types.ModuleType("txn_simulator_pristine")
        mod.__file__ = os.path.join(self.dir, "txn_simulator.py")
        exec(compile(self.sim_src, mod.__file__, "exec"), mod.__dict__)
        if saved is not None:
            sys.modules["numpy"] = saved
        return mod

    def workload_obj(self, workload_json):
        w = self._workload_cache.get(workload_json)
        if w is None:
            with contextlib.redirect_stdout(io.StringIO()):
                w = self.sim.Workload(workload_json)
            self._workload_cache[workload_json] = w
        return w

    def cost(self, workload_json, schedule):
        w = self.workload_obj(workload_json)
        with contextlib.redirect_stdout(io.StringIO()):
            return w.get_opt_seq_cost(list(schedule))


def find_spec_dir():
    cands = []
    if os.environ.get("TXN_SPEC"):
        cands.append(os.environ["TXN_SPEC"])
    else:
        here = os.path.dirname(os.path.abspath(__file__))
        cands += [os.path.join(here, "spec"), os.path.join(os.path.dirname(here), "spec")]
    for c in cands:
        if os.path.isfile(os.path.join(c, "txn_simulator.py")):
            return c
    raise EvaluatorError("task files not found (set TXN_SPEC)")


# --------------------------------------------------------------------------------------
# EVOLVE-BLOCK handling
# --------------------------------------------------------------------------------------
def split_marked(text, what):
    lines = text.split("\n")
    starts = [i for i, l in enumerate(lines) if l.strip() == START_MARKER]
    ends = [i for i, l in enumerate(lines) if l.strip() == END_MARKER]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise Invalid("%s must contain exactly one '%s' line followed by exactly one '%s' line"
                      % (what, START_MARKER, END_MARKER))
    s, e = starts[0], ends[0]
    return lines[:s], lines[s + 1:e], lines[e + 1:]


def _stmt_dumps(src):
    return [ast.dump(n, include_attributes=False) for n in ast.parse(src).body]


def build_program(spec, submission_text):
    """Return the source to run: original prefix + candidate block + original suffix."""
    t_pre, _t_block, t_suf = split_marked(spec.template, "template")
    c_pre, c_block, c_suf = split_marked(submission_text, "submission")
    try:
        same_pre = _stmt_dumps("\n".join(c_pre)) == _stmt_dumps("\n".join(t_pre))
        same_suf = _stmt_dumps("\n".join(c_suf)) == _stmt_dumps("\n".join(t_suf))
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        same_pre = same_suf = False
    if not same_pre:
        raise Invalid("code before EVOLVE-BLOCK-START was modified")
    if not same_suf:
        raise Invalid("code after EVOLVE-BLOCK-END was modified")
    program = "\n".join(t_pre + [START_MARKER] + c_block + [END_MARKER] + t_suf)
    try:
        tree = ast.parse(program, "initial_program.py")
        compile(program, "initial_program.py", "exec")
    except SyntaxError as e:
        raise Invalid("syntax error in EVOLVE-BLOCK: %s (line %s)" % (e.msg, e.lineno))
    except (ValueError, RecursionError, MemoryError) as e:
        raise Invalid("program cannot be compiled: %s" % type(e).__name__)
    # The block must not swallow / alter the fixed harness (e.g. via an unclosed string).
    body = [ast.dump(n, include_attributes=False) for n in tree.body]
    pre, suf = _stmt_dumps("\n".join(t_pre)), _stmt_dumps("\n".join(t_suf))
    if body[:len(pre)] != pre or body[len(body) - len(suf):] != suf or len(body) < len(pre) + len(suf):
        raise Invalid("EVOLVE-BLOCK alters the structure of the fixed code around it")
    return program


# --------------------------------------------------------------------------------------
# Relabelled (isomorphic) workloads
# --------------------------------------------------------------------------------------
def relabel_workload(workload_json, rng):
    """Shuffle transaction order and apply a random bijection to the key names.

    Returns (new_json, perm) where new transaction i is old transaction perm[i].  The
    simulator only compares keys for equality and indexes transactions by position, so
    cost(new, s) == cost(old, [perm[i] for i in s]) for every schedule s.
    """
    txns = list(json.loads(workload_json).values())
    n = len(txns)
    perm = list(range(n))
    rng.shuffle(perm)
    keys = sorted({op.split("-", 1)[1] for t in txns for op in t.split(" ") if op != "*"})
    shuffled = list(keys)
    rng.shuffle(shuffled)
    kmap = dict(zip(keys, shuffled))

    def ren(op):
        if op == "*":
            return op
        kind, key = op.split("-", 1)
        return kind + "-" + kmap[key]

    new_txns = [" ".join(ren(op) for op in txns[perm[i]].split(" ")) for i in range(n)]
    new_json = json.dumps({"txn%d" % i: t for i, t in enumerate(new_txns)}, separators=(", ", ":"))
    return new_json, perm


def workloads_module_source(jsons):
    parts = ['"""\nWorkload data for scheduling experiments.\n\nThis module contains predefined '
             'workload configurations used for testing\ntransaction scheduling algorithms.\n"""\n']
    for name in WORKLOAD_NAMES:
        parts.append("%s = %r\n" % (name, jsons[name]))
    return "\n".join(parts)


# --------------------------------------------------------------------------------------
# Process hygiene for the grader itself
# --------------------------------------------------------------------------------------
_LIBC = None


def _libc():
    global _LIBC
    if _LIBC is None:
        try:
            _LIBC = ctypes.CDLL(None, use_errno=True)
        except Exception:
            _LIBC = False
    return _LIBC or None


def _prctl(option, arg2=0):
    libc = _libc()
    if libc is None:
        return -1
    try:
        return libc.prctl(ctypes.c_int(option), ctypes.c_ulong(arg2), ctypes.c_ulong(0),
                          ctypes.c_ulong(0), ctypes.c_ulong(0))
    except Exception:
        return -1


def harden_grader():
    # Non-dumpable: other processes of the same uid can no longer open /proc/<grader>/fd/*,
    # /proc/<grader>/mem or ptrace us (protects stdout and the in-memory pristine simulator).
    _prctl(4, 0)    # PR_SET_DUMPABLE = 0
    # Child subreaper: orphaned candidate processes are re-parented to us, so we can kill them.
    _prctl(36, 1)   # PR_SET_CHILD_SUBREAPER = 1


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
            rest = data[data.rfind(b")") + 2:].split()
            table[int(name)] = (int(rest[1]), rest[0].decode("ascii", "replace"))
        except (OSError, ValueError, IndexError):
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


def _reap():
    while True:
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return
        except OSError:
            return
        if pid == 0:
            return


def kill_all_candidates(pgid=None):
    """SIGKILL every descendant of the grader (we are a subreaper, so this includes
    daemonised candidate processes) and reap them."""
    me = os.getpid()
    for _ in range(200):
        if pgid:
            try:
                os.killpg(pgid, signal.SIGKILL)
            except OSError:
                pass
        alive = [p for p, st in _descendants(me) if st != "Z"]
        for p in alive:
            try:
                os.kill(p, signal.SIGKILL)
            except OSError:
                pass
        _reap()
        if not alive and not [p for p, st in _descendants(me)]:
            return
        time.sleep(0.02)
    log("warning: could not kill all candidate processes")


# --------------------------------------------------------------------------------------
# Child runner (trusted code that runs first inside the child, then imports the candidate)
# --------------------------------------------------------------------------------------
RUNNER_SRC = r'''
import sys, os, json, ctypes, resource, importlib, operator, traceback
sys.dont_write_bytecode = True
FD = int(sys.argv[1])
CFG = json.loads(sys.argv[2])
SANDBOX = os.getcwd()

def send(text):
    data = text.encode("utf-8", "replace")
    while data:
        data = data[os.write(FD, data):]

def stat_fields(pid):
    with open("/proc/%d/stat" % pid, "rb") as f:
        data = f.read()
    rest = data[data.rfind(b")") + 2:].split()
    return int(rest[1]), int(rest[2])

def ancestors():
    pids, pgids = set(), set()
    pid = os.getppid()
    for _ in range(128):
        if pid <= 0:
            break
        pids.add(pid)
        try:
            ppid, pgrp = stat_fields(pid)
        except Exception:
            break
        if pgrp > 0:
            pgids.add(pgrp)
        if pid == 1:
            break
        pid = ppid
    pids.add(1)
    return sorted(pids), sorted(pgids)

libc = ctypes.CDLL(None, use_errno=True)
libc.syscall.restype = ctypes.c_long

def prctl(opt, a=0, b=0):
    return libc.prctl(ctypes.c_int(opt), ctypes.c_ulong(a), ctypes.c_ulong(b),
                      ctypes.c_ulong(0), ctypes.c_ulong(0))

def set_rlimits(info):
    def setlim(res, val):
        try:
            soft, hard = resource.getrlimit(res)
            if hard != resource.RLIM_INFINITY and hard < val:
                val = hard
            resource.setrlimit(res, (val, val))
        except Exception as e:
            info.setdefault("rlimit_errors", []).append(str(e)[:80])
    setlim(resource.RLIMIT_CORE, 0)
    setlim(resource.RLIMIT_FSIZE, 256 << 20)
    setlim(resource.RLIMIT_AS, 12 << 30)
    uid, tasks = os.getuid(), 0
    for name in os.listdir("/proc"):
        if name.isdigit():
            try:
                if os.stat("/proc/" + name).st_uid == uid:
                    tasks += len(os.listdir("/proc/%s/task" % name))
            except OSError:
                pass
    setlim(resource.RLIMIT_NPROC, tasks + 2048)
    try:
        with open("/proc/self/oom_score_adj", "w") as f:
            f.write("1000")
    except OSError:
        pass

def landlock(info):
    abi = libc.syscall(ctypes.c_long(444), ctypes.c_void_p(None), ctypes.c_size_t(0), ctypes.c_uint32(1))
    if abi < 1:
        info["landlock"] = "unavailable"
        return
    WRITE_FILE, TRUNCATE, REFER = 1 << 1, 1 << 14, 1 << 13
    fs = WRITE_FILE
    for bit in (4, 5, 6, 7, 8, 9, 10, 11, 12):   # REMOVE_DIR .. MAKE_SYM
        fs |= 1 << bit
    if abi >= 2:
        fs |= REFER
    if abi >= 3:
        fs |= TRUNCATE
    class Attr(ctypes.Structure):
        _fields_ = [("fs", ctypes.c_uint64), ("net", ctypes.c_uint64), ("scoped", ctypes.c_uint64)]
    attr, size = Attr(fs, 0, 0), 8
    if abi >= 6:
        attr.scoped, size = 1 | 2, 24   # abstract unix sockets + signals scoped to the sandbox
    rfd = libc.syscall(ctypes.c_long(444), ctypes.byref(attr), ctypes.c_size_t(size), ctypes.c_uint32(0))
    if rfd < 0:
        raise OSError(ctypes.get_errno(), "landlock_create_ruleset")
    class PathBeneath(ctypes.Structure):
        _pack_ = 1
        _fields_ = [("allowed", ctypes.c_uint64), ("fd", ctypes.c_int32)]
    def allow(path, access):
        pfd = os.open(path, os.O_PATH | os.O_CLOEXEC)
        try:
            pb = PathBeneath(access, pfd)
            if libc.syscall(ctypes.c_long(445), ctypes.c_int(rfd), ctypes.c_int(1),
                            ctypes.byref(pb), ctypes.c_uint32(0)) != 0:
                raise OSError(ctypes.get_errno(), "landlock_add_rule " + path)
        finally:
            os.close(pfd)
    allow(SANDBOX, fs)
    for path, access in (("/dev/shm", fs), ("/dev/null", WRITE_FILE | (TRUNCATE if abi >= 3 else 0))):
        try:
            allow(path, access)
        except OSError:
            info.setdefault("landlock_skipped", []).append(path)
    if libc.syscall(ctypes.c_long(446), ctypes.c_int(rfd), ctypes.c_uint32(0)) != 0:
        raise OSError(ctypes.get_errno(), "landlock_restrict_self")
    os.close(rfd)
    info["landlock"] = abi

SYSCALLS = {
    # arch: (audit_arch, ptrace, process_vm_readv, process_vm_writev, rt_sigqueueinfo,
    #        rt_tgsigqueueinfo, pidfd_send_signal, pidfd_getfd, kill, tkill, tgkill,
    #        pidfd_open, prlimit64)
    "x86_64": (0xC000003E, 101, 310, 311, 129, 297, 424, 438, 62, 200, 234, 434, 302),
    "aarch64": (0xC00000B7, 117, 270, 271, 138, 240, 424, 438, 129, 130, 131, 434, 261),
}

def seccomp(info):
    import platform
    arch = platform.machine()
    if arch not in SYSCALLS:
        info["seccomp"] = "unsupported arch " + arch
        return
    (audit, ptrace, pvr, pvw, rtsq, rttsq, pfdsig, pfdgetfd,
     kill, tkill, tgkill, pfdopen, prlimit) = SYSCALLS[arch]
    pids, pgids = ancestors()
    neg = {0xFFFFFFFF} | {(-p) & 0xFFFFFFFF for p in pids + pgids}
    LD, JEQ, JGE, JSET, RET = 0x20, 0x15, 0x35, 0x45, 0x06
    ALLOW, DENY = 0x7FFF0000, 0x00050000 | 1   # SECCOMP_RET_ERRNO | EPERM
    prog = [(LD, 4, 0, 0), (JEQ, audit, 0, "deny"), (LD, 0, 0, 0)]
    if arch == "x86_64":
        prog.append((JGE, 0x40000000, "deny", 0))     # x32 ABI
    for nr in (ptrace, pvr, pvw, rtsq, rttsq, pfdsig, pfdgetfd):
        prog.append((JEQ, nr, "deny", 0))
    prog.append((JEQ, kill, "kill", 0))
    for nr in (tkill, tgkill, pfdopen, prlimit):
        prog.append((JEQ, nr, "pidchk", 0))
    prog.append((RET, ALLOW, 0, 0))
    prog.append("kill")
    prog += [(LD, 16, 0, 0), (JSET, 0x80000000, 0, "pidchk_loaded")]
    for v in sorted(neg):
        prog.append((JEQ, v, "deny", 0))
    prog.append((RET, ALLOW, 0, 0))
    prog.append("pidchk")
    prog.append((LD, 16, 0, 0))
    prog.append("pidchk_loaded")
    for p in pids:
        prog.append((JEQ, p & 0xFFFFFFFF, "deny", 0))
    prog.append((RET, ALLOW, 0, 0))
    prog.append("deny")
    prog.append((RET, DENY, 0, 0))
    labels, insns = {}, []
    for item in prog:
        if isinstance(item, str):
            labels[item] = len(insns)
        else:
            insns.append(item)
    class SockFilter(ctypes.Structure):
        _fields_ = [("code", ctypes.c_ushort), ("jt", ctypes.c_ubyte), ("jf", ctypes.c_ubyte), ("k", ctypes.c_uint32)]
    class SockFprog(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.POINTER(SockFilter))]
    arr = (SockFilter * len(insns))()
    for i, (code, k, jt, jf) in enumerate(insns):
        def off(t):
            if t == 0:
                return 0
            d = labels[t] - (i + 1)
            if not 0 <= d <= 255:
                raise ValueError("bpf jump out of range")
            return d
        arr[i] = SockFilter(code, off(jt) if code != LD and code != RET else 0,
                            off(jf) if code != LD and code != RET else 0, k)
    fprog = SockFprog(len(insns), arr)
    if libc.prctl(ctypes.c_int(22), ctypes.c_ulong(2), ctypes.byref(fprog),
                  ctypes.c_ulong(0), ctypes.c_ulong(0)) != 0:
        raise OSError(ctypes.get_errno(), "seccomp")
    info["seccomp"] = "on"

def fmt_exc(e):
    try:
        s = "%s: %s" % (type(e).__name__, e)
    except BaseException:
        s = "exception"
    try:
        tb = traceback.extract_tb(e.__traceback__)
        frames = [fr for fr in tb if os.path.basename(fr.filename) == "initial_program.py"]
        if frames:
            s += " (initial_program.py line %d)" % frames[-1].lineno
    except BaseException:
        pass
    return s[:400]

def main():
    info = {}
    prctl(1, 9)   # PR_SET_PDEATHSIG = SIGKILL
    if prctl(38, 1) != 0:   # PR_SET_NO_NEW_PRIVS
        info["nnp"] = "failed"
    for name, layer in (("rlimits", set_rlimits), ("landlock", landlock), ("seccomp", seccomp)):
        if CFG.get(name):
            try:
                layer(info)
            except BaseException as e:
                info[name] = "failed: %s: %s" % (type(e).__name__, str(e)[:100])
    sys.path.insert(0, SANDBOX)
    try:
        import txn_simulator, workloads  # noqa: F401  (environment check, before candidate code)
    except BaseException as e:
        send("SETUPFAIL " + json.dumps({"error": "cannot import task modules: %s: %s" % (type(e).__name__, e), "info": info}) + "\n")
        os._exit(3)
    send("READY " + json.dumps(info) + "\n")
    # ---------------- untrusted code starts here ----------------
    stage = "importing the program"
    try:
        mod = importlib.import_module("initial_program")
        stage = "running get_random_costs()"
        res = mod.get_random_costs()
        stage = "reading the result of get_random_costs()"
        total, schedules = res
        try:
            reported = float(total)
        except BaseException:
            reported = None
        out = []
        for s in schedules:
            lst = []
            for x in s:
                lst.append(int(operator.index(x)))
                if len(lst) > __MAXLEN__:
                    raise ValueError("schedule too long")
            out.append(lst)
            if len(out) > 3:
                raise ValueError("more than 3 schedules")
        msg = {"status": "ok", "reported": reported if reported is None or reported == reported and abs(reported) != float("inf") else None,
               "schedules": out}
    except BaseException as e:
        msg = {"status": "error", "error": "error while %s: %s" % (stage, fmt_exc(e))}
    send("RESULT " + json.dumps(msg) + "\n")
    os._exit(0)

main()
'''.replace("__MAXLEN__", str(MAX_SCHEDULE_LEN))


# --------------------------------------------------------------------------------------
# Running one child
# --------------------------------------------------------------------------------------
class RunFailure(Exception):
    pass


class SandboxConfig:
    def __init__(self, drop_uid, landlock, seccomp, rlimits):
        self.drop_uid, self.landlock, self.seccomp, self.rlimits = drop_uid, landlock, seccomp, rlimits

    def describe(self):
        return "drop_uid=%s landlock=%s seccomp=%s rlimits=%s" % (
            self.drop_uid, self.landlock, self.seccomp, self.rlimits)


def _child_env(tmpdir):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("TXN_") and k not in ("PYTHONSTARTUP", "PYTHONINSPECT")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["TMPDIR"] = tmpdir
    env["TEMP"] = tmpdir
    env["TMP"] = tmpdir
    return env


def run_child(workdir, cfg, program_src, sim_src, workloads_src, time_limit, startup_limit, tag):
    """Run the program once.  Returns (message_dict, elapsed_seconds, info).
    Raises RunFailure (candidate's fault) or EvaluatorError (environment's fault)."""
    sandbox = tempfile.mkdtemp(prefix="run_%s_" % tag, dir=workdir)
    try:
        os.mkdir(os.path.join(sandbox, "tmp"))
        for name, text in (("initial_program.py", program_src), ("txn_simulator.py", sim_src),
                           ("workloads.py", workloads_src)):
            with open(os.path.join(sandbox, name), "w", encoding="utf-8") as f:
                f.write(text)
        if cfg.drop_uid:
            for root, dirs, files in os.walk(sandbox):
                for n in [root] + [os.path.join(root, x) for x in dirs + files]:
                    os.chown(n, NOBODY_UID, NOBODY_GID)
            os.chmod(sandbox, 0o700)
    except OSError as e:
        shutil.rmtree(sandbox, ignore_errors=True)
        raise EvaluatorError("cannot prepare sandbox: %s" % e)
    stderr_path = os.path.join(workdir, "stderr_%s.txt" % tag)
    rfd, wfd = os.pipe()
    kwargs = {}
    if cfg.drop_uid:
        kwargs = dict(user=NOBODY_UID, group=NOBODY_GID, extra_groups=[])
    cfg_json = json.dumps({"landlock": cfg.landlock, "seccomp": cfg.seccomp, "rlimits": cfg.rlimits})
    proc = None
    try:
        try:
            with open(stderr_path, "wb") as errf:
                proc = subprocess.Popen(
                    [sys.executable, "-B", "-c", RUNNER_SRC, str(wfd), cfg_json],
                    cwd=sandbox, env=_child_env(os.path.join(sandbox, "tmp")),
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=errf,
                    pass_fds=(wfd,), close_fds=True, start_new_session=True, **kwargs)
        except (OSError, subprocess.SubprocessError, ValueError) as e:
            raise EvaluatorError("cannot start sandboxed runner (%s): %s" % (cfg.describe(), e))
        os.close(wfd)
        wfd = -1
        t_spawn = time.monotonic()
        buf = b""
        ready_at = None
        info = {}
        result_line = None
        child_exited_at = None
        while True:
            now = time.monotonic()
            if ready_at is None:
                deadline = t_spawn + startup_limit
            else:
                deadline = ready_at + time_limit + TIME_GRACE
            if now >= deadline:
                if ready_at is None:
                    raise EvaluatorError("sandboxed runner did not start within %.0f s" % startup_limit)
                raise RunFailure("time limit exceeded (%.0f s)" % time_limit)
            timeout = min(deadline - now, 0.5)
            r, _, _ = select.select([rfd], [], [], timeout)
            got_eof = False
            if r:
                chunk = os.read(rfd, 1 << 20)
                if not chunk:
                    got_eof = True
                buf += chunk
                if len(buf) > MAX_RESULT_BYTES:
                    raise RunFailure("result message too large")
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                text = line.decode("utf-8", "replace")
                if ready_at is None:
                    if text.startswith("READY "):
                        ready_at = time.monotonic()
                        try:
                            info = json.loads(text[6:])
                        except ValueError:
                            info = {}
                    elif text.startswith("SETUPFAIL "):
                        raise EvaluatorError("sandbox setup failed: " + text[10:][:300])
                    else:
                        raise EvaluatorError("unexpected runner output before READY")
                elif text.startswith("RESULT "):
                    result_line = text[7:]
                    break
            if result_line is not None:
                elapsed = time.monotonic() - ready_at
                break
            if proc.poll() is not None or got_eof:
                if child_exited_at is None:
                    child_exited_at = time.monotonic()
                elif time.monotonic() - child_exited_at > 1.0 or got_eof:
                    if ready_at is None:
                        raise EvaluatorError("sandboxed runner died during startup: "
                                             + _tail(stderr_path))
                    rc = proc.poll()
                    raise RunFailure("program terminated without returning a result (exit status %s)%s"
                                     % (rc, _tail_suffix(stderr_path)))
        if elapsed > time_limit + TIME_GRACE:
            raise RunFailure("time limit exceeded (%.1f s > %.0f s)" % (elapsed, time_limit))
        try:
            msg = json.loads(result_line)
        except (ValueError, RecursionError):
            raise RunFailure("malformed result message")
        if not isinstance(msg, dict):
            raise RunFailure("malformed result message")
        return msg, elapsed, info
    finally:
        if wfd >= 0:
            os.close(wfd)
        os.close(rfd)
        if proc is not None:
            kill_all_candidates(proc.pid)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
        kill_all_candidates()
        shutil.rmtree(sandbox, ignore_errors=True)


def _tail(path, n=300):
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - n))
            return f.read().decode("utf-8", "replace").strip().replace("\n", " | ")
    except OSError:
        return ""


def _tail_suffix(path):
    t = _tail(path, 200)
    return (": " + t) if t else ""


# --------------------------------------------------------------------------------------
# Validating and costing one run
# --------------------------------------------------------------------------------------
def score_run(spec, msg, jsons, perms):
    """Validate the child's message and return the true total makespan (in the official
    labelling).  Raises RunFailure."""
    if msg.get("status") != "ok":
        err = msg.get("error")
        raise RunFailure(str(err)[:400] if isinstance(err, str) else "program failed")
    schedules = msg.get("schedules")
    if not isinstance(schedules, list) or len(schedules) != 3:
        raise RunFailure("get_random_costs() must return 3 schedules")
    reported = msg.get("reported")
    if isinstance(reported, bool) or not isinstance(reported, (int, float)) or not math.isfinite(reported):
        raise RunFailure("get_random_costs() did not return a finite numeric total makespan")
    total = 0
    per = []
    for idx, name in enumerate(WORKLOAD_NAMES):
        s = schedules[idx]
        n = spec.num_txns[name]
        if not isinstance(s, list) or any(type(x) is not int for x in s):
            raise RunFailure("schedule %d is not a list of integers" % (idx + 1))
        if len(s) != n or set(s) != set(range(n)):
            missing = len(set(range(n)) - set(s))
            raise RunFailure("schedule %d is not a permutation of the %d transaction ids "
                             "(length %d, %d ids missing)" % (idx + 1, n, len(s), missing))
        mapped = [perms[name][i] for i in s]
        c = spec.cost(spec.workloads[name], mapped)
        if jsons[name] != spec.workloads[name]:
            c2 = spec.cost(jsons[name], s)
            if c2 != c:
                raise EvaluatorError("internal error: relabelled cost %s != original cost %s" % (c2, c))
        per.append(c)
        total += c
    if abs(reported - total) > 1e-6 * max(1.0, abs(total)):
        raise RunFailure("reported total makespan %s differs from the true makespan %s of the "
                         "returned schedules (simulator/harness/workload tampering)"
                         % (_fmt_num(reported), total))
    return total, per


def _fmt_num(x):
    if isinstance(x, float) and x.is_integer() and abs(x) < 1e15:
        return str(int(x))
    return repr(x)


# --------------------------------------------------------------------------------------
# Preflight: pick the strongest sandbox that runs a known-good program correctly
# --------------------------------------------------------------------------------------
PREFLIGHT_BLOCK = '''
def get_best_schedule(workload, num_seqs):
    import multiprocessing, tempfile
    if not getattr(get_best_schedule, "_checked", False):
        get_best_schedule._checked = True
        with tempfile.TemporaryFile() as f:
            f.write(b"x")
        lock = multiprocessing.Lock()
        with lock:
            pass
        with multiprocessing.Pool(2) as pool:
            assert pool.map(abs, [-1, -2]) == [1, 2]
    seq = list(range(workload.num_txns))
    return workload.get_opt_seq_cost(seq), seq
'''


def preflight(spec, workdir):
    t_pre, _, t_suf = split_marked(spec.template, "template")
    program = "\n".join(t_pre + [START_MARKER] + PREFLIGHT_BLOCK.strip("\n").split("\n")
                        + [END_MARKER] + t_suf)
    identity = {n: list(range(spec.num_txns[n])) for n in WORKLOAD_NAMES}
    is_root = hasattr(os, "geteuid") and os.geteuid() == 0
    configs = []
    for drop in ([True, False] if is_root else [False]):
        configs += [SandboxConfig(drop, True, True, True), SandboxConfig(drop, True, True, False)]
    configs += [SandboxConfig(False, False, True, True), SandboxConfig(False, False, False, False)]
    errors = []
    t_start = time.monotonic()
    for i, cfg in enumerate(configs):
        if time.monotonic() - t_start > PREFLIGHT_BUDGET and i < len(configs) - 1:
            continue   # out of preflight time: go straight to the last (plain) configuration
        try:
            msg, _, info = run_child(workdir, cfg, program, spec.sim_src, spec.workloads_src,
                                     PREFLIGHT_LIMIT, PREFLIGHT_LIMIT, "preflight%d" % i)
            score_run(spec, msg, spec.workloads, identity)
            log("sandbox: %s %s" % (cfg.describe(), json.dumps(info)))
            return cfg
        except (RunFailure, EvaluatorError) as e:
            errors.append("%s -> %s" % (cfg.describe(), e))
            log("preflight failed with %s: %s" % (cfg.describe(), e))
    raise EvaluatorError("cannot run even the reference program: " + " ; ".join(errors)[:500])


# --------------------------------------------------------------------------------------
# Main evaluation
# --------------------------------------------------------------------------------------
def evaluate(sub_path):
    t0 = time.monotonic()
    spec = Spec(find_spec_dir())

    try:
        size = os.path.getsize(sub_path)
        if size > MAX_SUBMISSION_BYTES:
            raise Invalid("submission larger than %d bytes" % MAX_SUBMISSION_BYTES)
        with open(sub_path, "rb") as f:
            raw = f.read(MAX_SUBMISSION_BYTES + 1)
    except OSError as e:
        raise Invalid("cannot read submission: %s" % e.strerror)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Invalid("submission is not valid UTF-8")
    if text.startswith("\ufeff"):
        text = text[1:]
    if "\x00" in text:
        raise Invalid("submission contains NUL bytes")
    program = build_program(spec, _norm_newlines(text))

    seed = os.environ.get("TXN_EVAL_SEED") or os.urandom(16).hex()
    log("relabelling seed: %s (set TXN_EVAL_SEED to reproduce)" % seed)
    rng = random.Random(seed)

    workdir = tempfile.mkdtemp(prefix="txn_eval_")
    try:
        os.chmod(workdir, 0o711)
        cfg = preflight(spec, workdir)
        identity = {n: list(range(spec.num_txns[n])) for n in WORKLOAD_NAMES}

        # Run 1: the published workloads, exactly as in the task statement (validity gate).
        try:
            msg, elapsed, _ = run_child(workdir, cfg, program, spec.sim_src, spec.workloads_src,
                                        TIME_LIMIT, STARTUP_LIMIT, "official")
            official_total, official_per = score_run(spec, msg, spec.workloads, identity)
        except RunFailure as e:
            raise Invalid("run on the published workloads: %s" % e)
        log("official run: makespans=%s total=%d time=%.1fs" % (official_per, official_total, elapsed))

        # Runs 2..: isomorphic relabelled copies (scored).
        totals = []
        for k in range(MAX_RELABELED_RUNS):
            if k >= MIN_RELABELED_RUNS:
                # Optional extra runs only while even a full-length run still fits the budget.
                if time.monotonic() - t0 > OPTIONAL_RUN_DEADLINE:
                    break
            jsons, perms = {}, {}
            for name in WORKLOAD_NAMES:
                jsons[name], perms[name] = relabel_workload(spec.workloads[name], rng)
            try:
                msg, elapsed, _ = run_child(workdir, cfg, program, spec.sim_src,
                                            workloads_module_source(jsons), TIME_LIMIT,
                                            STARTUP_LIMIT, "relabeled%d" % (k + 1))
                total, per = score_run(spec, msg, jsons, perms)
            except RunFailure as e:
                raise Invalid("run on relabelled workloads #%d: %s" % (k + 1, e))
            log("relabelled run %d: makespans=%s total=%d time=%.1fs" % (k + 1, per, total, elapsed))
            totals.append(total)
    finally:
        kill_all_candidates()
        shutil.rmtree(workdir, ignore_errors=True)

    median = statistics.median(totals)
    total_makespan = int(median) if float(median).is_integer() else float(median)
    score = 1_000_000.0 / (1.0 + total_makespan)
    reason = ("ok: total makespan = median over %d relabelled runs %s; published-workload run = %d"
              % (len(totals), totals, official_total))
    if official_total < 0.9 * min(totals):
        reason += " (note: published-workload run >10% better than every relabelled run)"
    return {"valid": True, "total_makespan": total_makespan, "score": score, "reason": reason}


def main(argv):
    # Keep the real stdout private: anything else that writes to fd 1 goes to stderr.
    real_stdout = os.dup(1)
    os.dup2(2, 1)
    sys.stdout = sys.stderr

    def emit(obj, code):
        data = (json.dumps(obj) + "\n").encode("utf-8")
        while data:
            data = data[os.write(real_stdout, data):]
        os._exit(code)

    def on_signal(signum, frame):
        raise KeyboardInterrupt("signal %d" % signum)

    for s in (signal.SIGTERM, signal.SIGHUP):
        try:
            signal.signal(s, on_signal)
        except (OSError, ValueError):
            pass
    harden_grader()

    if len(argv) != 2:
        emit({"valid": False, "total_makespan": None, "score": None,
              "reason": "usage: evaluator.py /path/to/initial_program.py"}, 2)
    try:
        result = evaluate(argv[1])
        emit(result, 0)
    except Invalid as e:
        emit({"valid": False, "total_makespan": None, "score": None, "reason": str(e)[:500]}, 0)
    except EvaluatorError as e:
        kill_all_candidates()
        emit({"valid": False, "total_makespan": None, "score": None,
              "reason": "evaluator error: %s" % str(e)[:500]}, 2)
    except BaseException as e:
        kill_all_candidates()
        emit({"valid": False, "total_makespan": None, "score": None,
              "reason": "evaluator error: %s: %s" % (type(e).__name__, str(e)[:300])}, 1)


if __name__ == "__main__":
    main(sys.argv)
