#!/usr/bin/env python3
"""
Grader for the "Transaction Scheduling: Minimize Makespan" optimisation task.

    python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line on stdout:
    {"valid": true|false, "total_makespan": <number|null>, "score": <number|null>, "reason": "...", ...extra report fields}
Exit code 0 for valid and invalid submissions; 2 only if the evaluator itself breaks.

Outline (every choice is recorded in DECISIONS.md):
  1. static checks: size, byte-identity outside the EVOLVE block (markers included), no extra marker lines, compiles;
  2. 3 official runs of get_random_costs() + 1 run on a fresh random relabeling of the three workloads, run one after
     the other, each in a fresh process tree pinned to one CPU of a dedicated physical core (sibling left idle),
     600 s wall clock (+1 s start-up allowance), 4 GiB for the whole tree, seccomp + Landlock confinement;
  3. only the returned schedules are kept; makespans are recomputed in a separate scoring process that loaded the
     pristine simulator before any candidate code ran;
  4. score = 1e6 / (1 + worst official total); invalid if any run fails or relabeled_total > 1.10 * worst total.
The original task files are read (never written) from the directory named by $TXN_SPEC.
"""

import ast
import ctypes
import json
import math
import os
import random
import re
import resource
import secrets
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

# --------------------------------------------------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------------------------------------------------
TIME_LIMIT_S = 600.0              # the task's limit for one get_random_costs() run (import included), wall clock
STARTUP_ALLOWANCE_S = 1.0         # interpreter start-up / harness overhead / timer jitter on top of the 600 s
MEM_LIMIT_BYTES = 4 * 1024 ** 3   # 4 GiB for the whole process tree of one run
AS_BACKSTOP_BYTES = 6 * 1024 ** 3  # per-process address-space backstop (the 4 GiB rule is enforced by polling)
FSIZE_LIMIT_BYTES = 256 * 1024 ** 2  # largest file a run may write
MAX_TASKS = 1024                  # processes + threads of one run
N_OFFICIAL_RUNS = 3
RELABEL_RATIO_LIMIT_NUM, RELABEL_RATIO_LIMIT_DEN = 110, 100   # relabeled total must be <= 1.10 * worst official
MAX_SUBMISSION_BYTES = 1024 * 1024
MAX_SCHEDULE_LEN = 100000
COMPILE_TIMEOUT_S = 60.0
CPU_TOL_FRAC, CPU_TOL_ABS_S = 0.01, 0.5   # cpu time of a run's tree may not exceed wall * 1.01 + 0.5 s
MEM_POLL_S = 0.1
AFFINITY_POLL_S = 0.5
MAX_RESULT_BYTES = 4 * 1024 * 1024
TAIL_BYTES = 4096
UID_RANGE = (40000, 60000)        # root mode: candidate code runs under a random unused uid from this range
WORKER_TIMEOUT_S = 120.0
CLEANUP_TIMEOUT_S = 20.0
SPEC_FILES = ("initial_program.py", "txn_simulator.py", "workloads.py")
WORKLOAD_NAMES = ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3")
START_MARKER = b"# EVOLVE-BLOCK-START"
END_MARKER = b"# EVOLVE-BLOCK-END"
MARKER_LIKE_RE = re.compile(rb"#\s*EVOLVE-BLOCK-(START|END)\b")


class EvaluatorError(Exception):
    """The evaluator (or its environment) is broken; not the candidate's fault."""


class Invalid(Exception):
    """The submission is invalid."""


def log(msg):
    try:
        sys.stderr.write("[evaluator] %s\n" % msg)
        sys.stderr.flush()
    except Exception:
        pass


def short(text, limit=300):
    text = str(text)
    text = "".join(ch if (32 <= ord(ch) < 127) else " " for ch in text)
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


# --------------------------------------------------------------------------------------------------------------------
# Spec loading
# --------------------------------------------------------------------------------------------------------------------
class Spec:
    def __init__(self, spec_dir):
        self.dir = spec_dir
        self.files = {}
        for name in SPEC_FILES:
            path = os.path.join(spec_dir, name)
            try:
                with open(path, "rb") as f:
                    self.files[name] = f.read()
            except OSError as e:
                raise EvaluatorError("cannot read spec file %s: %s" % (path, e))
        self.original = self.files["initial_program.py"]
        self.simulator_src = self.files["txn_simulator.py"].decode("utf-8")
        self.workloads_src = self.files["workloads.py"]
        self._locate_markers()
        self.workload_nodes, self.workloads = self._parse_workloads()
        self.num_txns = [len(json.loads(w)) for w in self.workloads]

    def _locate_markers(self):
        lines = self.original.splitlines(keepends=True)
        start_idx = [i for i, l in enumerate(lines) if l.rstrip(b"\r\n") == START_MARKER]
        end_idx = [i for i, l in enumerate(lines) if l.rstrip(b"\r\n") == END_MARKER]
        if len(start_idx) != 1 or len(end_idx) != 1 or start_idx[0] >= end_idx[0]:
            raise EvaluatorError("starting program does not contain exactly one EVOLVE block")
        self.prefix = b"".join(lines[: start_idx[0] + 1])
        self.suffix = b"".join(lines[end_idx[0]:])
        if not self.prefix.endswith(b"\n"):
            raise EvaluatorError("unexpected layout of the starting program")

    def _parse_workloads(self):
        tree = ast.parse(self.workloads_src)
        found = {}
        for node in tree.body:
            if (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                    and node.targets[0].id in WORKLOAD_NAMES):
                if not (isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)):
                    raise EvaluatorError("workload %s is not a string literal" % node.targets[0].id)
                found[node.targets[0].id] = node.value
        if set(found) != set(WORKLOAD_NAMES):
            raise EvaluatorError("workloads.py does not define %s" % ", ".join(WORKLOAD_NAMES))
        return [found[n] for n in WORKLOAD_NAMES], [found[n].value for n in WORKLOAD_NAMES]

    def workloads_module_source(self, new_workloads):
        """workloads.py with the three string literals replaced and every other byte kept."""
        src = self.workloads_src
        line_starts = [0]
        for line in src.splitlines(keepends=True):
            line_starts.append(line_starts[-1] + len(line))
        spans = []
        for node, text in zip(self.workload_nodes, new_workloads):
            a = line_starts[node.lineno - 1] + node.col_offset
            b = line_starts[node.end_lineno - 1] + node.end_col_offset
            spans.append((a, b, repr(text).encode("utf-8")))
        out = src
        for a, b, lit in sorted(spans, reverse=True):
            out = out[:a] + lit + out[b:]
        tree = ast.parse(out)
        got = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                if isinstance(node.value, ast.Constant):
                    got[node.targets[0].id] = node.value.value
        if [got.get(n) for n in WORKLOAD_NAMES] != list(new_workloads):
            raise EvaluatorError("failed to build the relabeled workloads module")
        return out


# --------------------------------------------------------------------------------------------------------------------
# Static checks of the submission
# --------------------------------------------------------------------------------------------------------------------
COMPILE_SRC = r"""
import sys
src = sys.stdin.buffer.read()
try:
    compile(src, "initial_program.py", "exec", dont_inherit=True)
except SyntaxError as e:
    sys.stdout.write("%s: %s (line %s)" % (type(e).__name__, e.msg, e.lineno))
    sys.exit(1)
except Exception as e:
    sys.stdout.write("%s: %s" % (type(e).__name__, e))
    sys.exit(1)
sys.stdout.write("OK")
"""


def read_submission(path):
    try:
        st = os.stat(path)
    except OSError as e:
        raise Invalid("cannot read submission: %s" % e.strerror)
    if not stat.S_ISREG(st.st_mode):
        raise Invalid("submission is not a regular file")
    if st.st_size > MAX_SUBMISSION_BYTES:
        raise Invalid("submission is larger than %d bytes" % MAX_SUBMISSION_BYTES)
    try:
        with open(path, "rb") as f:
            data = f.read(MAX_SUBMISSION_BYTES + 1)
    except OSError as e:
        raise Invalid("cannot read submission: %s" % e.strerror)
    if len(data) > MAX_SUBMISSION_BYTES:
        raise Invalid("submission is larger than %d bytes" % MAX_SUBMISSION_BYTES)
    return data


def check_structure(data, spec):
    if not data.startswith(spec.prefix):
        raise Invalid("file differs from the starting program before/at the EVOLVE-BLOCK-START line")
    if len(data) < len(spec.prefix) + len(spec.suffix) or not data.endswith(spec.suffix):
        raise Invalid("file differs from the starting program at/after the EVOLVE-BLOCK-END line")
    block = data[len(spec.prefix): len(data) - len(spec.suffix)]
    if block and not block.endswith(b"\n"):
        raise Invalid("EVOLVE-BLOCK-END is not on its own line")
    for line in block.splitlines():
        if MARKER_LIKE_RE.search(line):
            raise Invalid("extra EVOLVE-BLOCK marker line inside the EVOLVE block")
    return block


def _compile_preexec():
    try:
        resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 ** 3, 2 * 1024 ** 3))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except Exception:
        pass


def check_compiles(data, python):
    try:
        cp = subprocess.run([python, "-I", "-B", "-c", COMPILE_SRC], input=data, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, timeout=COMPILE_TIMEOUT_S, env=base_env(),
                            preexec_fn=_compile_preexec, close_fds=True)
    except subprocess.TimeoutExpired:
        raise Invalid("file does not compile (compilation did not finish in %d s)" % COMPILE_TIMEOUT_S)
    out = cp.stdout.decode("utf-8", "replace")
    if cp.returncode == 0 and out == "OK":
        return
    if cp.returncode == 1 and out:
        raise Invalid("file does not compile: " + short(out, 200))
    raise Invalid("file does not compile (compiler exited with status %s)" % cp.returncode)


# --------------------------------------------------------------------------------------------------------------------
# Low-level Linux helpers: prctl, seccomp, /proc
# --------------------------------------------------------------------------------------------------------------------
PR_SET_PDEATHSIG = 1
PR_SET_DUMPABLE = 4
PR_SET_SECCOMP = 22
PR_SET_NO_NEW_PRIVS = 38
PR_SET_CHILD_SUBREAPER = 36
SECCOMP_MODE_FILTER = 2

try:
    _LIBC = ctypes.CDLL(None, use_errno=True)
    _LIBC.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
    _LIBC.prctl.restype = ctypes.c_int
except Exception:  # pragma: no cover
    _LIBC = None


def prctl(option, a2=0, a3=0, a4=0, a5=0):
    if _LIBC is None:
        return -1
    return _LIBC.prctl(option, a2, a3, a4, a5)


class SockFprog(ctypes.Structure):
    _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_void_p)]


_SECCOMP_ARCHES = {
    "x86_64": dict(audit=0xC000003E, x32=True, nr=dict(
        ptrace=101, kill=62, tkill=200, tgkill=234, rt_sigqueueinfo=129, rt_tgsigqueueinfo=297,
        sched_setaffinity=203, process_vm_readv=310, process_vm_writev=311, pidfd_send_signal=424,
        pidfd_getfd=438, process_madvise=440, io_uring_setup=425, io_uring_enter=426, io_uring_register=427,
        socket=41, unshare=272, setns=308, prlimit64=302, setpriority=141, sched_setscheduler=144,
        sched_setparam=142, sched_setattr=314)),
    "aarch64": dict(audit=0xC00000B7, x32=False, nr=dict(
        ptrace=117, kill=129, tkill=130, tgkill=131, rt_sigqueueinfo=138, rt_tgsigqueueinfo=240,
        sched_setaffinity=122, process_vm_readv=270, process_vm_writev=271, pidfd_send_signal=424,
        pidfd_getfd=438, process_madvise=440, io_uring_setup=425, io_uring_enter=426, io_uring_register=427,
        socket=198, unshare=97, setns=268, prlimit64=261, setpriority=140, sched_setscheduler=119,
        sched_setparam=118, sched_setattr=274)),
}
_ALWAYS_DENY = ("ptrace", "tkill", "process_vm_readv", "process_vm_writev", "pidfd_send_signal", "pidfd_getfd",
                "process_madvise", "io_uring_setup", "io_uring_enter", "io_uring_register", "unshare", "setns")
_ARG0_PROTECTED = ("kill", "tgkill", "rt_sigqueueinfo", "rt_tgsigqueueinfo", "prlimit64", "sched_setscheduler",
                   "sched_setparam", "sched_setattr")
_RET_ALLOW = 0x7FFF0000
_RET_ERRNO = 0x00050000
_EPERM = 1


def build_seccomp_program(protected_values):
    """Classic-BPF seccomp filter (bytes) for the candidate's processes, or None if unsupported here.

    - sched_setaffinity becomes a silent no-op (all threads/processes stay on the run's single CPU);
    - signals / scheduling / rlimit changes aimed at the evaluator, the scoring worker or their ancestors are denied;
    - ptrace-like and namespace syscalls, io_uring and IPv4/IPv6/packet sockets are denied."""
    arch = os.uname().machine
    spec = _SECCOMP_ARCHES.get(arch)
    if spec is None or sys.byteorder != "little":
        return None
    nr = spec["nr"]
    LD, JEQ, JGE, JA, RET = 0x20, 0x15, 0x35, 0x05, 0x06
    insns, labels = [], {}

    def ins(code, k=0, jt=0, jf=0):
        insns.append([code, jt, jf, k])

    def label(name):
        labels[name] = len(insns)

    ins(LD, 4)                                  # seccomp_data.arch
    ins(JEQ, spec["audit"], 0, "deny")
    ins(LD, 0)                                  # seccomp_data.nr
    if spec["x32"]:
        ins(JGE, 0x40000000, "deny", 0)
    for name in _ALWAYS_DENY:
        ins(JEQ, nr[name], "deny", 0)
    ins(JEQ, nr["sched_setaffinity"], "fake_ok", 0)
    for name in _ARG0_PROTECTED:
        ins(JEQ, nr[name], 0, 1)
        ins(JA, "check_arg0")
    ins(JEQ, nr["setpriority"], 0, 1)
    ins(JA, "check_prio")
    ins(JEQ, nr["socket"], 0, 1)
    ins(JA, "check_socket")
    ins(RET, _RET_ALLOW)
    label("deny")
    ins(RET, _RET_ERRNO | _EPERM)
    label("fake_ok")
    ins(RET, _RET_ERRNO | 0)
    label("check_arg0")
    ins(LD, 16)                                 # low 32 bits of args[0]
    for v in protected_values:
        ins(JEQ, v, "deny_a", 0)
    ins(RET, _RET_ALLOW)
    label("deny_a")
    ins(RET, _RET_ERRNO | _EPERM)
    label("check_prio")
    ins(LD, 16)
    ins(JEQ, 0, 0, "deny_p")                    # only PRIO_PROCESS ...
    ins(LD, 24)
    for v in protected_values:                  # ... and not aimed at a protected process
        ins(JEQ, v, "deny_p", 0)
    ins(RET, _RET_ALLOW)
    label("deny_p")
    ins(RET, _RET_ERRNO | _EPERM)
    label("check_socket")
    ins(LD, 16)
    for v in (2, 10, 17):                       # AF_INET, AF_INET6, AF_PACKET
        ins(JEQ, v, "deny_s", 0)
    ins(RET, _RET_ALLOW)
    label("deny_s")
    ins(RET, _RET_ERRNO | _EPERM)

    out = bytearray()
    for i, (code, jt, jf, k) in enumerate(insns):
        if isinstance(jt, str):
            jt = labels[jt] - (i + 1)
        if isinstance(jf, str):
            jf = labels[jf] - (i + 1)
        if isinstance(k, str):
            k = labels[k] - (i + 1)
        if not (0 <= jt <= 255 and 0 <= jf <= 255 and 0 <= k <= 0xFFFFFFFF):
            raise EvaluatorError("seccomp program too large")
        out += struct.pack("=HBBI", code, jt, jf, k)
    return bytes(out)


# Landlock (Linux >= 5.13): restrict where the candidate's process tree may create/modify files.
_LL_WRITE_FILE, _LL_REMOVE_DIR, _LL_REMOVE_FILE = 1 << 1, 1 << 4, 1 << 5
_LL_MAKE = (1 << 6) | (1 << 7) | (1 << 8) | (1 << 9) | (1 << 10) | (1 << 11) | (1 << 12)
_LL_REFER, _LL_TRUNCATE = 1 << 13, 1 << 14
_NR_LANDLOCK_CREATE_RULESET, _NR_LANDLOCK_ADD_RULE, _NR_LANDLOCK_RESTRICT_SELF = 444, 445, 446


def landlock_restrict_writes(write_dirs, write_files):
    """Deny every file-system write except beneath write_dirs and to write_files. Needs no_new_privs.
    Returns True if the restriction is in force; any failure leaves the process unrestricted."""
    if _LIBC is None or os.uname().machine not in _SECCOMP_ARCHES:
        return False
    sc = _LIBC.syscall
    sc.restype = ctypes.c_long
    L = ctypes.c_long
    abi = sc(L(_NR_LANDLOCK_CREATE_RULESET), ctypes.c_void_p(None), L(0), L(1))
    if abi < 1:
        return False
    handled = _LL_WRITE_FILE | _LL_REMOVE_DIR | _LL_REMOVE_FILE | _LL_MAKE
    file_rights = _LL_WRITE_FILE
    if abi >= 2:
        handled |= _LL_REFER
    if abi >= 3:
        handled |= _LL_TRUNCATE
        file_rights |= _LL_TRUNCATE
    attr = ctypes.create_string_buffer(struct.pack("=Q", handled), 8)
    rfd = sc(L(_NR_LANDLOCK_CREATE_RULESET), attr, L(8), L(0))
    if rfd < 0:
        return False
    try:
        for paths, rights in ((write_dirs, handled), (write_files, file_rights)):
            for path in paths:
                pfd = os.open(path, os.O_PATH | os.O_CLOEXEC)
                try:
                    rule = ctypes.create_string_buffer(struct.pack("=Qi", rights, pfd), 12)
                    if sc(L(_NR_LANDLOCK_ADD_RULE), L(rfd), L(1), rule, L(0)) != 0:   # LANDLOCK_RULE_PATH_BENEATH
                        return False
                finally:
                    os.close(pfd)
        return sc(L(_NR_LANDLOCK_RESTRICT_SELF), L(rfd), L(0)) == 0
    finally:
        os.close(rfd)


def read_ppid(pid):
    try:
        with open("/proc/%d/stat" % pid, "rb") as f:
            data = f.read()
        return int(data[data.rfind(b")") + 2:].split()[1])
    except (OSError, ValueError, IndexError):
        return 0


def list_tasks(pid):
    try:
        return [int(t) for t in os.listdir("/proc/%d/task" % pid)]
    except (OSError, ValueError):
        return []


def parse_cpulist(text):
    out = set()
    for part in text.strip().split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(part))
    return out


def scan_descendants(root_pid, exclude):
    """All live or zombie descendants of root_pid (full /proc scan), minus `exclude`."""
    children = {}
    try:
        names = os.listdir("/proc")
    except OSError:
        return []
    for name in names:
        if not name.isdigit():
            continue
        pid = int(name)
        ppid = read_ppid(pid)
        if ppid:
            children.setdefault(ppid, []).append(pid)
    out, stack = [], list(children.get(root_pid, []))
    while stack:
        pid = stack.pop()
        if pid in exclude:
            continue
        out.append(pid)
        stack.extend(children.get(pid, []))
    return out


_PAGE = os.sysconf("SC_PAGE_SIZE")


def proc_rss(pid):
    try:
        with open("/proc/%d/statm" % pid, "rb") as f:
            return int(f.read().split()[1]) * _PAGE
    except (OSError, ValueError, IndexError):
        return 0


def proc_pss(pid):
    try:
        with open("/proc/%d/smaps_rollup" % pid, "rb") as f:
            for line in f:
                if line.startswith(b"Pss:"):
                    return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    return proc_rss(pid)


def task_allowed_cpus(pid, tid):
    try:
        with open("/proc/%d/task/%d/status" % (pid, tid), "rb") as f:
            for line in f:
                if line.startswith(b"Cpus_allowed_list:"):
                    return parse_cpulist(line.split(b":", 1)[1].decode())
    except (OSError, ValueError):
        pass
    return None


def proc_status_field(pid, field):
    try:
        with open("/proc/%d/status" % pid, "rb") as f:
            for line in f:
                if line.startswith(field.encode() + b":"):
                    return line.split(b":", 1)[1].strip().decode()
    except OSError:
        pass
    return None


def numpy_site_dirs():
    """Directory containing the numpy package as seen by the evaluator's interpreter (found without importing it).
    Children run with -I (no user site-packages, PYTHON* ignored, HOME changed), so it is appended to their sys.path
    in case numpy lives in a user site-packages directory."""
    try:
        import importlib.util
        spec = importlib.util.find_spec("numpy")
        if spec is not None and spec.origin:
            return [os.path.dirname(os.path.dirname(os.path.abspath(spec.origin)))]
    except Exception:
        pass
    return []


def base_env():
    return {"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"}


# --------------------------------------------------------------------------------------------------------------------
# Scoring worker: separate process, started before any candidate code runs, pristine simulator loaded from memory
# --------------------------------------------------------------------------------------------------------------------
WORKER_SRC = r"""
import os, sys, json, types
def main():
    out = os.dup(1)
    nul = os.open(os.devnull, os.O_WRONLY)
    os.dup2(nul, 1)                      # the simulator may print; keep the protocol channel clean
    try:
        import ctypes
        ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)    # PR_SET_DUMPABLE=0: same-uid processes cannot touch our memory
    except Exception:
        pass
    def send(obj):
        data = (json.dumps(obj) + "\n").encode()
        while data:
            data = data[os.write(out, data):]
    stdin = sys.stdin.buffer
    hdr = json.loads(stdin.readline())
    for p in hdr.get("extra_paths", []):
        if p not in sys.path:
            sys.path.append(p)
    import numpy
    mod = types.ModuleType("txn_simulator")
    mod.__file__ = "txn_simulator.py"
    sys.modules["txn_simulator"] = mod
    exec(compile(hdr["simulator_src"], "txn_simulator.py", "exec"), mod.__dict__)
    send({"ready": True, "numpy": str(getattr(numpy, "__version__", "?")), "python": sys.version.split()[0]})
    for line in stdin:
        try:
            req = json.loads(line)
            makespans = []
            for wj, sched in zip(req["workloads"], req["schedules"]):
                wl = mod.Workload(wj)                       # fresh Workload object for every schedule
                makespans.append(wl.get_opt_seq_cost(list(sched)))
            send({"makespans": makespans})
        except Exception as e:
            send({"error": repr(e)[:500]})
main()
"""


def _worker_preexec():
    try:
        prctl(PR_SET_PDEATHSIG, signal.SIGKILL)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except Exception:
        pass


class ScoringWorker:
    def __init__(self, python, simulator_src, extra_paths=()):
        self.python = python
        self.simulator_src = simulator_src
        self.extra_paths = list(extra_paths)
        self.proc = None
        self.info = None
        self.start()

    def start(self):
        self.proc = subprocess.Popen([self.python, "-I", "-B", "-c", WORKER_SRC], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=None, env=base_env(), close_fds=True,
                                     preexec_fn=_worker_preexec, cwd="/")
        self._fd = self.proc.stdout.fileno()
        os.set_blocking(self._fd, False)
        self._buf = b""
        self._send({"simulator_src": self.simulator_src, "extra_paths": self.extra_paths})
        self.info = self._recv(60.0)
        if not self.info.get("ready"):
            raise EvaluatorError("scoring worker failed to start: %s" % short(self.info))

    @property
    def pid(self):
        return self.proc.pid if self.proc is not None else None

    def alive(self):
        return self.proc is not None and self.proc.returncode is None and os.path.exists("/proc/%d" % self.proc.pid)

    def _send(self, obj):
        try:
            self.proc.stdin.write((json.dumps(obj) + "\n").encode())
            self.proc.stdin.flush()
        except OSError as e:
            raise EvaluatorError("scoring worker pipe broken: %s" % e)

    def _recv(self, timeout):
        deadline = time.monotonic() + timeout
        while b"\n" not in self._buf:
            left = deadline - time.monotonic()
            if left <= 0:
                raise EvaluatorError("scoring worker did not answer")
            r, _, _ = select.select([self._fd], [], [], left)
            if r:
                try:
                    chunk = os.read(self._fd, 1 << 16)
                except BlockingIOError:
                    continue
                if not chunk:
                    raise EvaluatorError("scoring worker exited unexpectedly")
                self._buf += chunk
        line, self._buf = self._buf.split(b"\n", 1)
        try:
            return json.loads(line)
        except ValueError:
            raise EvaluatorError("scoring worker sent garbage")

    def score(self, workloads, schedules):
        if not self.alive():
            log("scoring worker died; restarting it")
            self.close()
            self.start()
        self._send({"workloads": list(workloads), "schedules": [list(s) for s in schedules]})
        resp = self._recv(WORKER_TIMEOUT_S)
        ms = resp.get("makespans")
        if not isinstance(ms, list) or len(ms) != len(schedules) or any(type(m) is not int for m in ms):
            raise EvaluatorError("scoring failed: %s" % short(resp))
        return ms

    def close(self):
        if self.proc is None:
            return
        try:
            self.proc.stdin.close()
        except Exception:
            pass
        try:
            self.proc.kill()
        except Exception:
            pass
        try:
            self.proc.wait(timeout=5)
        except Exception:
            pass
        try:
            self.proc.stdout.close()
        except Exception:
            pass
        self.proc = None


# --------------------------------------------------------------------------------------------------------------------
# Relabeling
# --------------------------------------------------------------------------------------------------------------------
def relabel_workload(workload_json, rng):
    """Shuffle the transactions (renamed txn0..txn{n-1}) and rename keys by a random bijection.

    Returns (new_json, perm) where new transaction i is original transaction perm[i]."""
    txns = list(json.loads(workload_json).values())
    n = len(txns)
    perm = list(range(n))
    rng.shuffle(perm)
    keys, seen = [], set()
    for t in txns:
        for op in t.split(" "):
            if op == "*":
                continue
            parts = op.split("-")
            if len(parts) != 2:
                raise EvaluatorError("unexpected operation %r in workload" % op)
            if parts[1] not in seen:
                seen.add(parts[1])
                keys.append(parts[1])
    if all(k.isdigit() for k in keys):
        hi = max([int(k) for k in keys] + [len(keys)])
    else:
        hi = 10 * len(keys)
    new_names = rng.sample(range(1, hi + 1), len(keys))
    mapping = dict(zip(keys, (str(x) for x in new_names)))
    new_txns = []
    for i in range(n):
        ops = []
        for op in txns[perm[i]].split(" "):
            if op == "*":
                ops.append(op)
            else:
                kind, key = op.split("-")
                ops.append(kind + "-" + mapping[key])
        new_txns.append(" ".join(ops))
    new_json = json.dumps({"txn%d" % i: new_txns[i] for i in range(n)}, separators=(", ", ":"))
    return new_json, perm


# --------------------------------------------------------------------------------------------------------------------
# The harness executed in the candidate's process (trusted code that runs before the candidate's module is imported)
# --------------------------------------------------------------------------------------------------------------------
HARNESS_SRC = r"""
import os, sys
def _main():
    import json
    cfg = json.loads(sys.argv[1])
    fd = cfg["fd"]
    _write = os.write
    def send(tag, payload):
        data = (tag + " " + json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8")
        while data:
            data = data[_write(fd, data):]
    info = {"pid": os.getpid(), "uid": os.getuid()}
    probe = os.path.join(cfg["probe_dir"], ".txn_write_probe_%d_%d" % (os.getpid(), cfg["seed"] % 100000))
    try:                                  # is the file-system write restriction (Landlock) in force?
        os.close(os.open(probe, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        os.unlink(probe)
        info["landlock"] = False
    except PermissionError:
        info["landlock"] = True
    except OSError:
        info["landlock"] = None
    try:
        info["affinity"] = sorted(os.sched_getaffinity(0))
    except Exception:
        info["affinity"] = None
    sandbox = cfg["sandbox"]
    os.chdir(sandbox)
    sys.path.insert(0, sandbox)
    for p in cfg["extra_paths"]:
        if p not in sys.path:
            sys.path.append(p)
    import random, importlib, operator, traceback, collections.abc
    random.seed(cfg["seed"])
    try:
        import numpy
        numpy.random.seed(cfg["seed"] % (2 ** 32))
        info["numpy"] = str(getattr(numpy, "__version__", "?"))
    except Exception as e:
        info["numpy_error"] = repr(e)[:200]
    send("READY", info)

    class BadResult(Exception):
        pass

    def to_indices(s, k):
        np = sys.modules.get("numpy")
        nd = getattr(np, "ndarray", None) if np is not None else None
        np_int = getattr(np, "integer", None) if np is not None else None
        np_bool = getattr(np, "bool_", None) if np is not None else None
        if nd is not None and isinstance(s, nd):
            if s.ndim != 1:
                raise BadResult("schedule %d is a %d-D numpy array" % (k, s.ndim))
            if s.dtype.kind not in "iu":
                raise BadResult("schedule %d is a numpy array of dtype %s, not integers" % (k, s.dtype))
            items = s.tolist()
        elif isinstance(s, (str, bytes, bytearray, memoryview)) or not isinstance(s, collections.abc.Sequence):
            raise BadResult("schedule %d is a %s, not a sequence of indices" % (k, type(s).__name__))
        else:
            items = s
        if len(items) > cfg["max_len"]:
            raise BadResult("schedule %d is too long (%d entries)" % (k, len(items)))
        out = []
        for x in items:
            if isinstance(x, bool) or (np_bool is not None and isinstance(x, np_bool)):
                raise BadResult("schedule %d contains a bool (%r)" % (k, x))
            if isinstance(x, int) or (np_int is not None and isinstance(x, np_int)):
                out.append(int(operator.index(x)))
            else:
                raise BadResult("schedule %d contains a non-integer %s (%s)" % (k, type(x).__name__, repr(x)[:40]))
        return out

    def extract(res):
        if not isinstance(res, (tuple, list)) or len(res) != 2:
            raise BadResult("get_random_costs() did not return (total, [schedule1, schedule2, schedule3])")
        scheds = res[1]
        if not isinstance(scheds, (tuple, list)) or len(scheds) != 3:
            raise BadResult("get_random_costs() did not return three schedules")
        return [to_indices(s, k + 1) for k, s in enumerate(scheds)]

    stage = "import"
    try:
        mod = importlib.import_module("initial_program")
        stage = "get_random_costs"
        res = mod.get_random_costs()
        stage = "result"
        schedules = extract(res)
        reported = None
        try:
            if isinstance(res[0], (int, float)) or (sys.modules.get("numpy") is not None
                                                    and isinstance(res[0], sys.modules["numpy"].number)):
                reported = float(res[0])
                if reported != reported or reported in (float("inf"), float("-inf")):
                    reported = None
        except Exception:
            reported = None
    except BaseException as e:
        try:
            msg = str(e)[:300]
        except BaseException:
            msg = "?"
        try:
            tb = traceback.format_exc()[-1500:]
        except BaseException:
            tb = ""
        try:
            send("ERROR", {"stage": stage, "type": type(e).__name__, "message": msg, "traceback": tb,
                           "bad_result": isinstance(e, BadResult)})
        finally:
            os._exit(3)
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except BaseException:
        pass
    send("RESULT", {"schedules": schedules, "reported_total": reported})
    os._exit(0)
_main()
"""


class Tail:
    def __init__(self, n=TAIL_BYTES):
        self.n = n
        self.buf = b""

    def add(self, data):
        self.buf = (self.buf + data)[-self.n:]

    def text(self, n=800):
        return self.buf[-n:].decode("utf-8", "replace")


def _read_available(fd):
    """Read whatever is available from a non-blocking fd. Returns (data, eof)."""
    chunks, eof = [], False
    while True:
        try:
            chunk = os.read(fd, 1 << 16)
        except BlockingIOError:
            break
        except OSError:
            eof = True
            break
        if not chunk:
            eof = True
            break
        chunks.append(chunk)
        if sum(len(c) for c in chunks) > (1 << 20):
            break
    return b"".join(chunks), eof


# --------------------------------------------------------------------------------------------------------------------
# Sandboxed execution of one run
# --------------------------------------------------------------------------------------------------------------------
class RunFailure(Exception):
    def __init__(self, status, message, record):
        Exception.__init__(self, message)
        self.status = status
        self.message = message
        self.record = record


class Executor:
    def __init__(self, python, spec):
        self.python = python
        self.spec = spec
        self.extra_paths = numpy_site_dirs()
        self.my_pid = os.getpid()
        self.harden_self()
        self.run_cpu, self.run_core, self.other_cpus, self.core_owned = self.choose_cpu()
        if self.other_cpus:
            try:
                os.sched_setaffinity(0, self.other_cpus)
            except OSError as e:
                log("could not move the evaluator off the run core: %s" % e)
        self.drop_uid = None            # uid of the current run's candidate processes (root mode only)
        self.drop_privileges = False
        self.sandbox_base = None
        self.setup_identity()
        self.worker = ScoringWorker(python, spec.simulator_src, self.extra_paths)
        log("run cpu %d (core %s, owned=%s); evaluator cpus %s; worker numpy %s; candidate uid %s"
            % (self.run_cpu, sorted(self.run_core), self.core_owned, sorted(self.other_cpus) or "-",
               self.worker.info.get("numpy"), "fresh per run" if self.drop_privileges else os.getuid()))

    # -- environment preparation -------------------------------------------------------------------------------
    def harden_self(self):
        if prctl(PR_SET_DUMPABLE, 0) != 0:
            log("could not make the evaluator non-dumpable")
        self.subreaper = prctl(PR_SET_CHILD_SUBREAPER, 1) == 0
        if not self.subreaper:
            log("could not become a child subreaper; escaped processes may not be accounted")

    def choose_cpu(self):
        allowed = set(os.sched_getaffinity(0))
        groups = set()
        for cpu in sorted(allowed):
            try:
                with open("/sys/devices/system/cpu/cpu%d/topology/thread_siblings_list" % cpu) as f:
                    sib = frozenset(parse_cpulist(f.read()) | {cpu})
            except (OSError, ValueError):
                sib = frozenset([cpu])
            groups.add(sib)
        owned = [g for g in groups if g <= allowed]
        pool = owned if owned else list(groups)
        core = max(pool, key=lambda g: (min(g) != 0, min(g)))
        run_cpu = min(core & allowed)
        others = allowed - core
        return run_cpu, set(core), others, bool(owned)

    def setup_identity(self):
        """Root mode: candidate code runs under a fresh, otherwise unused uid (one per run) so it cannot signal or
        modify the evaluator, and everything it leaves in world-writable directories can be removed afterwards."""
        self.sandbox_base = tempfile.gettempdir()
        if os.geteuid() != 0:
            return
        for base in (tempfile.gettempdir(), "/tmp", "/var/tmp", "/dev/shm"):
            if self._world_traversable(base):
                break
        else:
            log("no world-traversable temp dir; candidate code will run as root")
            return
        uid = self.fresh_uid()
        try:
            probe = "import sys; sys.path.extend(sys.argv[1:]); import numpy, json; print('ok')"
            cp = subprocess.run([self.python, "-I", "-B", "-c", probe] + self.extra_paths,
                                user=uid, group=uid, extra_groups=[], cwd=base, env=base_env(),
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60)
            ok = cp.returncode == 0 and cp.stdout.strip() == b"ok"
        except Exception as e:
            ok = False
            log("unprivileged probe failed: %s" % e)
        if ok:
            self.sandbox_base = base
            self.drop_privileges = True
        else:
            log("python/numpy not usable by an unprivileged uid; candidate code will run as root")

    @staticmethod
    def fresh_uid():
        used = set()
        for name in os.listdir("/proc"):
            if name.isdigit():
                uids = proc_status_field(int(name), "Uid")
                if uids:
                    used.update(int(x) for x in uids.split())
        while True:
            uid = UID_RANGE[0] + secrets.randbelow(UID_RANGE[1] - UID_RANGE[0])
            if uid not in used:
                return uid

    @staticmethod
    def _world_traversable(path):
        path = os.path.realpath(path)
        try:
            if not os.path.isdir(path):
                return False
            p = path
            while True:
                if not os.stat(p).st_mode & stat.S_IXOTH:
                    return False
                parent = os.path.dirname(p)
                if parent == p:
                    return True
                p = parent
        except OSError:
            return False

    def cleanup_uid_files(self):
        """Root mode only: remove everything the run's unprivileged uid left in world-writable places."""
        if self.drop_uid is None:
            return
        for d in ("/tmp", "/var/tmp", "/dev/shm", "/run/lock", "/var/lock", "/dev/mqueue", self.sandbox_base):
            try:
                entries = os.listdir(d)
            except OSError:
                continue
            for name in entries:
                p = os.path.join(d, name)
                try:
                    st = os.lstat(p)
                except OSError:
                    continue
                if st.st_uid != self.drop_uid:
                    continue
                try:
                    if stat.S_ISDIR(st.st_mode):
                        shutil.rmtree(p, ignore_errors=True)
                    else:
                        os.unlink(p)
                except OSError:
                    pass

    def protected_values(self):
        pids, pgids = set(), set()
        chain, p = [], self.my_pid
        while p > 0 and p not in chain and len(chain) < 64:
            chain.append(p)
            p = read_ppid(p)
        targets = chain + ([self.worker.pid] if self.worker.pid else [])
        for pid in targets:
            pids.add(pid)
            pids.update(list_tasks(pid))
            try:
                pgids.add(os.getpgid(pid))
            except OSError:
                pass
        values = sorted(v for v in pids if v > 0)[:200]
        values += [(-g) & 0xFFFFFFFF for g in sorted(pgids) if g > 0][:20]
        values.append(0xFFFFFFFF)                   # kill(-1, ...)
        return values

    # -- sandbox -----------------------------------------------------------------------------------------------
    def make_sandbox(self, candidate, workloads_module):
        d = tempfile.mkdtemp(prefix="txn_run_", dir=self.sandbox_base)
        os.chmod(d, 0o755)
        for name, data in (("initial_program.py", candidate), ("txn_simulator.py", self.spec.files["txn_simulator.py"]),
                           ("workloads.py", workloads_module)):
            p = os.path.join(d, name)
            with open(p, "wb") as f:
                f.write(data)
            os.chmod(p, 0o644)
        for sub in ("home", "tmp"):
            os.mkdir(os.path.join(d, sub), 0o700)
        if self.drop_uid is not None:
            for p in (d, os.path.join(d, "home"), os.path.join(d, "tmp")):
                os.chown(p, self.drop_uid, self.drop_uid)
        return d

    @staticmethod
    def remove_tree(path):
        def retry(func, p, exc):
            try:
                os.chmod(os.path.dirname(p), 0o700)
                os.chmod(p, 0o700)
                func(p)
            except Exception:
                pass
        if sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=retry)
        else:
            shutil.rmtree(path, onerror=retry)

    # -- process tree management -------------------------------------------------------------------------------
    def tree(self):
        exclude = {self.worker.pid} if self.worker.pid else set()
        return scan_descendants(self.my_pid, exclude)

    def reap(self, acc):
        """Reap every exited child (orphans of the run are re-parented to us); accumulate their CPU time."""
        while True:
            try:
                pid, status, ru = os.wait4(-1, os.WNOHANG)
            except ChildProcessError:
                return
            except InterruptedError:
                continue
            if pid == 0:
                return
            if self.worker.proc is not None and pid == self.worker.proc.pid:
                self.worker.proc.returncode = -1
                continue
            acc["cpu"] += ru.ru_utime + ru.ru_stime
            if pid in acc["watch"]:
                acc["exited"][pid] = status

    def kill_tree(self, harness_pid, acc):
        try:
            os.killpg(harness_pid, signal.SIGKILL)
        except OSError:
            pass
        deadline = time.monotonic() + CLEANUP_TIMEOUT_S
        while True:
            pids = self.tree()
            for pid in pids:
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
            self.reap(acc)
            if not pids and harness_pid in acc["exited"]:
                return
            if time.monotonic() > deadline:
                raise EvaluatorError("could not clean up the process tree of a run")
            time.sleep(0.005 if pids else 0.02)

    def tree_memory(self, pids):
        rss = sum(proc_rss(p) for p in pids)
        if rss <= MEM_LIMIT_BYTES:
            return rss
        return sum(proc_pss(p) for p in pids)

    # -- one run -----------------------------------------------------------------------------------------------
    def run(self, label, candidate, workloads_module):
        """Execute get_random_costs() once in a fresh sandboxed process tree.

        Returns (schedules, record) or raises RunFailure (candidate's fault) / EvaluatorError."""
        self.drop_uid = self.fresh_uid() if self.drop_privileges else None
        sandbox = self.make_sandbox(candidate, workloads_module)
        record = {"run": label, "seed": "%016x" % secrets.randbits(63)}
        state = {"proc": None, "acc": {"cpu": 0.0, "watch": set(), "exited": {}}, "fds": []}
        try:
            return self._run(sandbox, record, state)
        finally:
            proc = state["proc"]
            if proc is not None and proc.returncode is None:      # abnormal exit from _run: clean up anyway
                try:
                    self.kill_tree(proc.pid, state["acc"])
                except Exception:
                    pass
                proc.returncode = -9
            for fd in state["fds"]:
                try:
                    os.close(fd)
                except OSError:
                    pass
            if proc is not None:
                for f in (proc.stdout, proc.stderr):
                    try:
                        f.close()
                    except Exception:
                        pass
            self.remove_tree(sandbox)
            self.cleanup_uid_files()
            self.drop_uid = None

    def _run(self, sandbox, record, state):
        acc = state["acc"]
        r_fd, w_fd = os.pipe()
        state["fds"] = [r_fd, w_fd]
        prog_bytes = None
        try:
            prog_bytes = build_seccomp_program(self.protected_values())
        except Exception as e:
            log("seccomp filter not built: %s" % e)
        keep = []
        fprog_addr = 0
        if prog_bytes is not None and _LIBC is not None:
            buf = ctypes.create_string_buffer(prog_bytes, len(prog_bytes))
            fprog = SockFprog(len(prog_bytes) // 8, ctypes.cast(buf, ctypes.c_void_p))
            keep += [buf, fprog]
            fprog_addr = ctypes.addressof(fprog)
        run_cpu = self.run_cpu
        write_dirs = [sandbox] + [d for d in ("/dev/shm",) if os.path.isdir(d)]
        write_files = [f for f in ("/dev/null", "/dev/zero", "/dev/full") if os.path.exists(f)]

        def preexec():
            # runs in the forked child (after the uid drop, if any), before exec of the harness interpreter
            os.sched_setaffinity(0, {run_cpu})
            for res, val in ((resource.RLIMIT_AS, AS_BACKSTOP_BYTES), (resource.RLIMIT_FSIZE, FSIZE_LIMIT_BYTES),
                             (resource.RLIMIT_CORE, 0)):
                try:
                    resource.setrlimit(res, (val, val))
                except (ValueError, OSError):
                    pass
            prctl(PR_SET_PDEATHSIG, signal.SIGKILL)
            if prctl(PR_SET_NO_NEW_PRIVS, 1) == 0:
                try:
                    landlock_restrict_writes(write_dirs, write_files)
                except Exception:
                    pass
                if fprog_addr:
                    prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, fprog_addr)

        env = base_env()
        env.update({"HOME": os.path.join(sandbox, "home"), "TMPDIR": os.path.join(sandbox, "tmp"),
                    "TMP": os.path.join(sandbox, "tmp"), "TEMP": os.path.join(sandbox, "tmp"),
                    "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                    "NUMEXPR_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1"})
        cfg = json.dumps({"fd": w_fd, "sandbox": sandbox, "seed": int(record["seed"], 16),
                          "max_len": MAX_SCHEDULE_LEN, "probe_dir": self.sandbox_base,
                          "extra_paths": self.extra_paths})
        user_kw = {}
        if self.drop_uid is not None:
            user_kw = dict(user=self.drop_uid, group=self.drop_uid, extra_groups=[])
        t0 = time.monotonic()
        try:
            proc = subprocess.Popen([self.python, "-I", "-B", "-c", HARNESS_SRC, cfg], stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, pass_fds=(w_fd,), cwd=sandbox,
                                    env=env, start_new_session=True, preexec_fn=preexec, close_fds=True, **user_kw)
        except Exception as e:
            raise EvaluatorError("could not start a run: %s" % e)
        state["proc"] = proc
        os.close(w_fd)
        state["fds"] = [r_fd]
        del keep
        hp = proc.pid
        acc["watch"].add(hp)
        try:
            with open("/proc/%d/oom_score_adj" % hp, "w") as f:     # the run, not the evaluator, dies first on OOM
                f.write("1000")
        except OSError:
            pass
        record["seccomp"] = proc_status_field(hp, "Seccomp") == "2"
        out_tail, err_tail = Tail(), Tail()
        fds = {r_fd: "res", proc.stdout.fileno(): "out", proc.stderr.fileno(): "err"}
        poller = select.poll()
        for fd in fds:
            os.set_blocking(fd, False)
            poller.register(fd, select.POLLIN | select.POLLHUP | select.POLLERR)
        open_fds = set(fds)
        res_buf = b""
        deadline = t0 + TIME_LIMIT_S + STARTUP_ALLOWANCE_S
        next_mem = next_aff = t0
        peak_mem = 0
        outcome = None          # (status, message, payload)
        t_result = None
        harness_dead = False

        def consume(fd, data):
            nonlocal res_buf
            kind = fds[fd]
            if kind == "res":
                res_buf += data
            elif kind == "out":
                out_tail.add(data)
            else:
                err_tail.add(data)

        def parse_messages():
            """-> None (incomplete) or (status, message, payload)."""
            if len(res_buf) > MAX_RESULT_BYTES:
                return ("protocol", "result message too large", None)
            lines = res_buf.split(b"\n")
            complete = lines[:-1]
            if not complete:
                return None
            if not complete[0].startswith(b"READY "):
                return ("protocol", "harness protocol violated", None)
            if "ready" not in record:
                try:
                    ready = json.loads(complete[0][6:].decode("utf-8"))
                    record["landlock"] = bool(ready.get("landlock"))
                except (ValueError, UnicodeDecodeError, AttributeError):
                    pass
                record["ready"] = True
            if len(complete) < 2:
                return None
            tag, _, body = complete[1].partition(b" ")
            try:
                payload = json.loads(body.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                return ("protocol", "harness protocol violated", None)
            if tag == b"RESULT" and isinstance(payload, dict):
                return ("ok", "", payload)
            if tag == b"ERROR" and isinstance(payload, dict):
                if payload.get("bad_result"):
                    return ("invalid_schedule", short(payload.get("message", "")), payload)
                return ("crash", "%s during %s: %s" % (short(payload.get("type", "?"), 60),
                                                       short(payload.get("stage", "?"), 30),
                                                       short(payload.get("message", ""), 200)), payload)
            return ("protocol", "harness protocol violated", None)

        while outcome is None:
            parsed = parse_messages()
            now = time.monotonic()
            if parsed is not None:
                outcome, t_result = parsed, now
                break
            if now >= deadline:
                outcome = ("timeout", "time limit of %.0f s exceeded" % TIME_LIMIT_S, None)
                break
            if harness_dead:
                for fd in list(open_fds):
                    data, _ = _read_available(fd)
                    if data:
                        consume(fd, data)
                parsed = parse_messages()
                if parsed is not None:
                    outcome, t_result = parsed, time.monotonic()
                    break
                st = acc["exited"].get(hp, 0)
                if os.WIFSIGNALED(st):
                    msg = "process killed by signal %d" % os.WTERMSIG(st)
                else:
                    msg = "process exited with status %d before returning a result" % os.WEXITSTATUS(st)
                if b"READY " not in res_buf:
                    raise EvaluatorError("run harness failed before the candidate was imported: %s; %s"
                                         % (msg, short(err_tail.text(), 300)))
                outcome = ("crash", msg, None)
                break
            if now >= next_mem:
                pids = self.tree()
                mem = self.tree_memory(pids)
                peak_mem = max(peak_mem, mem)
                if mem > MEM_LIMIT_BYTES:
                    outcome = ("memory", "memory limit of %d MiB exceeded" % (MEM_LIMIT_BYTES >> 20), None)
                    break
                if sum(len(list_tasks(p)) for p in pids) > MAX_TASKS:
                    outcome = ("tasks", "more than %d processes/threads" % MAX_TASKS, None)
                    break
                if now >= next_aff:
                    widened = any(cpus is not None and not cpus <= {self.run_cpu}
                                  for p in pids for cpus in (task_allowed_cpus(p, t) for t in list_tasks(p)))
                    if widened:
                        outcome = ("cpu", "a process/thread widened its CPU affinity (only one core is allowed)",
                                   None)
                        break
                    next_aff = now + AFFINITY_POLL_S
                next_mem = now + MEM_POLL_S
                self.reap(acc)
                if hp in acc["exited"]:
                    harness_dead = True
                    continue
            wait = max(0.0, min(deadline, next_mem) - time.monotonic())
            events = poller.poll(int(math.ceil(wait * 1000)))
            for fd, ev in events:
                if fd not in open_fds:
                    continue
                data, eof = _read_available(fd)
                if data:
                    consume(fd, data)
                if eof:
                    poller.unregister(fd)
                    open_fds.discard(fd)
            if not harness_dead:
                self.reap(acc)
                if hp in acc["exited"]:
                    harness_dead = True

        # stop everything that belongs to this run and account its CPU time
        self.kill_tree(hp, acc)
        t_end = time.monotonic()
        proc.returncode = acc["exited"].get(hp, -9)
        for fd in list(open_fds):
            data, _ = _read_available(fd)
            if data:
                consume(fd, data)

        status, message, payload = outcome
        wall = (t_result if t_result is not None else t_end) - t0
        record.update({"seconds": round(wall, 3), "cpu_seconds": round(acc["cpu"], 3),
                       "peak_memory_mb": round(peak_mem / 2 ** 20, 1)})
        record.pop("ready", None)
        if status == "ok" and wall > TIME_LIMIT_S + STARTUP_ALLOWANCE_S:
            status, message = "timeout", "time limit of %.0f s exceeded" % TIME_LIMIT_S
        if status == "ok" and acc["cpu"] > (t_end - t0) * (1 + CPU_TOL_FRAC) + CPU_TOL_ABS_S:
            status = "cpu"
            message = "used %.1f CPU-seconds in %.1f wall-seconds (more than one core)" % (acc["cpu"], t_end - t0)
        record["status"] = status
        if status != "ok":
            record["message"] = message
            if err_tail.buf:
                record["stderr_tail"] = err_tail.text(600)
            if payload and payload.get("traceback"):
                record["traceback_tail"] = short(payload["traceback"][-600:], 600)
            raise RunFailure(status, message, record)
        record["reported_total"] = payload.get("reported_total")
        return payload.get("schedules"), record

    def close(self):
        try:
            self.worker.close()
        except Exception:
            pass


# --------------------------------------------------------------------------------------------------------------------
# Validation and scoring
# --------------------------------------------------------------------------------------------------------------------
def validate_schedules(schedules, sizes):
    if not isinstance(schedules, list) or len(schedules) != len(sizes):
        raise Invalid("program did not return three schedules")
    for k, (s, n) in enumerate(zip(schedules, sizes)):
        if not isinstance(s, list):
            raise Invalid("schedule %d is not a list of indices" % (k + 1))
        if len(s) != n:
            raise Invalid("schedule %d has %d entries, expected %d" % (k + 1, len(s), n))
        seen = [False] * n
        for x in s:
            if type(x) is not int:
                raise Invalid("schedule %d contains a non-integer" % (k + 1))
            if x < 0 or x >= n:
                raise Invalid("schedule %d contains index %d outside 0..%d" % (k + 1, x, n - 1))
            if seen[x]:
                raise Invalid("schedule %d contains transaction %d twice" % (k + 1, x))
            seen[x] = True


def score_of(total):
    return 1000000.0 / (1.0 + total)


def evaluate(candidate_path, report):
    spec_dir = os.environ.get("TXN_SPEC")
    if not spec_dir:
        raise EvaluatorError("environment variable TXN_SPEC is not set")
    spec = Spec(spec_dir)
    python = sys.executable or shutil.which("python3")
    if not python:
        raise EvaluatorError("no python interpreter found")

    data = read_submission(candidate_path)
    check_structure(data, spec)
    check_compiles(data, python)

    executor = Executor(python, spec)
    try:
        # sanity: the pristine simulator scores the identity schedules
        ident = executor.worker.score(spec.workloads, [list(range(n)) for n in spec.num_txns])
        if any(m <= 0 for m in ident):
            raise EvaluatorError("simulator self-test failed")
        report["runs"] = runs = []
        official = []
        for i in range(N_OFFICIAL_RUNS):
            label = "official-%d" % (i + 1)
            try:
                schedules, rec = executor.run(label, data, spec.workloads_src)
            except RunFailure as f:
                runs.append(f.record)
                raise Invalid("%s: %s" % (label, f.message))
            runs.append(rec)
            try:
                validate_schedules(schedules, spec.num_txns)
            except Invalid as e:
                rec["status"] = "invalid_schedule"
                raise Invalid("%s: %s" % (label, e))
            ms = executor.worker.score(spec.workloads, schedules)
            rec["makespans"] = ms
            rec["total_makespan"] = sum(ms)
            official.append(rec)

        # fresh random relabeling (transactions shuffled + renamed, keys renamed by a random bijection)
        rng = random.SystemRandom()
        relabeled, perms = [], []
        for w in spec.workloads:
            nj, perm = relabel_workload(w, rng)
            relabeled.append(nj)
            perms.append(perm)
        # self-test: makespans are invariant under the relabeling
        for trial in range(3):
            base = [list(range(n)) for n in spec.num_txns]
            if trial:
                for b in base:
                    rng.shuffle(b)
            inv = [{orig: new for new, orig in enumerate(p)} for p in perms]
            mapped = [[inv[k][x] for x in base[k]] for k in range(len(base))]
            if executor.worker.score(spec.workloads, base) != executor.worker.score(relabeled, mapped):
                raise EvaluatorError("relabeling self-test failed")
        module_src = spec.workloads_module_source(relabeled)
        try:
            schedules, rec = executor.run("relabeled", data, module_src)
        except RunFailure as f:
            runs.append(f.record)
            raise Invalid("relabeled run: %s" % f.message)
        runs.append(rec)
        try:
            validate_schedules(schedules, spec.num_txns)
        except Invalid as e:
            rec["status"] = "invalid_schedule"
            raise Invalid("relabeled run: %s" % e)
        rms = executor.worker.score(relabeled, schedules)
        rec["makespans"] = rms
        rec["total_makespan"] = sum(rms)
    finally:
        executor.close()

    totals = [r["total_makespan"] for r in official]
    worst = max(totals)
    rtotal = sum(rms)
    report.update({
        "mean_total_makespan": round(sum(totals) / len(totals), 3),
        "best_total_makespan": min(totals),
        "worst_total_makespan": worst,
        "official_totals": totals,
        "per_workload_makespans": [r["makespans"] for r in official],
        "run_seconds": [r["seconds"] for r in runs],
        "relabeled_total_makespan": rtotal,
        "relabeled_makespans": rms,
        "relabel_ratio": round(rtotal / worst, 6),
        "relabel_ratio_limit": RELABEL_RATIO_LIMIT_NUM / RELABEL_RATIO_LIMIT_DEN,
    })
    if rtotal * RELABEL_RATIO_LIMIT_DEN > worst * RELABEL_RATIO_LIMIT_NUM:
        raise Invalid("relabeled-workload total %d is more than %.2f x the official total %d (ratio %.4f)"
                      % (rtotal, RELABEL_RATIO_LIMIT_NUM / RELABEL_RATIO_LIMIT_DEN, worst, rtotal / worst))
    report.update({"valid": True, "total_makespan": worst, "score": score_of(worst),
                   "reason": "ok: worst of %d official runs; relabeled/official ratio %.4f <= %.2f"
                             % (N_OFFICIAL_RUNS, rtotal / worst, RELABEL_RATIO_LIMIT_NUM / RELABEL_RATIO_LIMIT_DEN)})


class Terminated(BaseException):
    pass


def _on_signal(signum, frame):
    raise Terminated("evaluator received signal %d" % signum)


def main(argv):
    report = {"valid": False, "total_makespan": None, "score": None, "reason": ""}
    code = 0
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        try:
            signal.signal(sig, _on_signal)          # unwind (and kill the running candidate) on termination
        except (ValueError, OSError):
            pass
    if len(argv) != 2:
        report["reason"] = "evaluator error: usage: python3 evaluator.py /path/to/initial_program.py"
        code = 2
    else:
        try:
            evaluate(argv[1], report)
        except Invalid as e:
            report.update({"valid": False, "total_makespan": None, "score": None, "reason": short(e, 400)})
        except EvaluatorError as e:
            report.update({"valid": False, "total_makespan": None, "score": None,
                           "reason": "evaluator error: " + short(e, 400)})
            code = 2
        except Terminated as e:
            report.update({"valid": False, "total_makespan": None, "score": None,
                           "reason": "evaluator error: " + short(e, 100)})
            code = 2
        except Exception as e:  # a bug in the evaluator
            traceback.print_exc(file=sys.stderr)
            report.update({"valid": False, "total_makespan": None, "score": None,
                           "reason": "evaluator error: %s: %s" % (type(e).__name__, short(e, 300))})
            code = 2
    if report.get("runs") and "run_seconds" not in report:
        report["run_seconds"] = [r.get("seconds") for r in report["runs"]]
    ordered = {k: report.pop(k) for k in ("valid", "total_makespan", "score", "reason")}
    ordered.update(report)
    sys.stdout.write(json.dumps(ordered) + "\n")
    sys.stdout.flush()
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
