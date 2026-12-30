#!/usr/bin/env python3
"""Grader for the "Transaction Scheduling: Minimize Makespan" optimisation task.

    TXN_SPEC=/path/to/spec python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line on stdout and exits 0, whether the submission is valid or not.
It exits 1 only when the evaluator itself fails; even then it prints a JSON line with
"valid": false and a reason that starts with "evaluator error".

    {"valid": bool, "total_makespan": int|null, "score": float|null, "reason": str, ...details}

How it works (DECISIONS.md lists every rule):
  1. The submission must match the starting program byte for byte outside the EVOLVE block,
     marker lines included. The block may not contain extra marker text. The file must be
     at most 1 MiB and must compile.
  2. The submission runs 4 times. Each run is a fresh, sandboxed process that imports the module
     and calls get_random_costs() once, with a 600 s wall-clock limit (+2 s start-up grace), 4 GiB
     of memory and one physical CPU core. Runs 1-3 use the official workloads. Run 4 uses a fresh
     random relabelling of them: transactions are shuffled and renamed txn0..txn99, and keys are
     renamed by a random bijection.
  3. Only the three returned schedules are kept from each run. Each must be a permutation of
     0..n-1 given as Python or numpy integers. A separate trusted process recomputes their
     makespans with the unmodified simulator. Totals the program reports are ignored.
  4. total_makespan is the worst (highest) of the 3 official totals, and
     score = 1e6 / (1 + total_makespan). Any failed run makes the submission invalid. It is also
     invalid if the relabelled total is more than 1.10 * total_makespan.
"""

import sys
import os

_THIS_FILE = os.path.realpath(os.path.abspath(__file__))
_THIS_DIR = os.path.dirname(_THIS_FILE)


def _strip_dir_from_path(paths, bad_dir):
    """sys.path without '' (cwd) and without `bad_dir` (the evaluator's own directory)."""
    out = []
    for p in paths:
        if not p or not isinstance(p, str):
            continue
        try:
            if os.path.realpath(p) == bad_dir:
                continue
        except (OSError, ValueError):
            continue
        if p not in out:
            out.append(p)
    return out


# Never resolve imports from the evaluator's own directory or the current directory.
sys.path[:] = _strip_dir_from_path(sys.path, _THIS_DIR)

import ast  # noqa: E402
import ctypes  # noqa: E402
import hashlib  # noqa: E402
import importlib  # noqa: E402
import io  # noqa: E402
import contextlib  # noqa: E402
import json  # noqa: E402
import random  # noqa: E402
import resource  # noqa: E402
import shutil  # noqa: E402
import signal  # noqa: E402
import stat  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402

# --------------------------------------------------------------------------------------------
# Rules / limits
# --------------------------------------------------------------------------------------------
TIME_LIMIT_S = 600.0            # per run: one get_random_costs() call (module import included)
TIME_GRACE_S = 2.0              # tolerance for interpreter start-up / teardown
MEM_LIMIT_BYTES = 4 * 1024 ** 3  # per run (whole process tree), also RLIMIT_AS per process
N_OFFICIAL_RUNS = 3
RELABEL_RATIO_NUM, RELABEL_RATIO_DEN = 11, 10   # relabelled total may be at most 1.10 x official
MAX_SUBMISSION_BYTES = 1024 * 1024
COMPILE_TIMEOUT_S = 60.0
CANARY_TIME_LIMIT_S = 120.0
RECOMPUTE_TIMEOUT_S = 300.0
MAX_RESULT_BYTES = 16 * 1024 * 1024
MAX_SCHEDULE_LEN = 100000
FILE_SIZE_LIMIT = 1024 ** 3      # RLIMIT_FSIZE for the submission's processes
MAX_PROCESSES = 1024             # live processes per run (checked by the evaluator's monitor)
NPROC_BACKSTOP_MARGIN = 16384    # loose per-user RLIMIT_NPROC margin, only a fork-bomb backstop
CPU_OVERUSE_FACTOR = 1.05        # CPU-seconds may exceed wall-seconds by 5% + 1 s (accounting noise)
CPU_OVERUSE_SLACK_S = 1.0
MEM_POLL_S = 0.25
MAX_SANDBOX_BYTES = 1024 ** 3     # data a run may leave in its working directory
MAX_SANDBOX_ENTRIES = 100000
SANDBOX_POLL_S = 2.0
TAIL_BYTES = 4000
NOBODY = 65534

SPEC_SHA256 = {
    "initial_program.py": "f38cea06e252799611995267f10f019fa4937d9ba51c185f2e08f50986e5894a",
    "txn_simulator.py": "71796ebe55c65541915462762df8969b69fe2f6dc845098af2e16cd171293be2",
    "workloads.py": "948b67d47508b4f91ca5d35648a9d1b82dfd5ff9deaac3101c3f8808e712d2e5",
}
WORKLOAD_NAMES = ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3")
IDENTITY_COSTS = [452, 38, 47]   # makespans of the schedule [0..99] on the three workloads
# txn_simulator.py does `import numpy as np` but never uses np; the trusted recomputation process
# runs without site-packages (-S) and gets this inert module instead, so nothing a submission could
# have planted in a site-packages directory can run inside it.
NUMPY_PLACEHOLDER = b'"""Inert placeholder: txn_simulator imports numpy but never uses it."""\n'
START_MARKER = b"# EVOLVE-BLOCK-START"
END_MARKER = b"# EVOLVE-BLOCK-END"


class EvaluatorError(Exception):
    """The evaluator itself (not the submission) failed."""


class Invalid(Exception):
    """The submission is invalid; the message is the reason."""


def _short(text, limit=300):
    try:
        text = str(text)
    except Exception:
        text = "<unprintable>"
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


# --------------------------------------------------------------------------------------------
# Linux helpers (prctl, Landlock, CPU topology, process tree)
# --------------------------------------------------------------------------------------------
PR_SET_PDEATHSIG = 1
PR_SET_DUMPABLE = 4
PR_SET_CHILD_SUBREAPER = 36
PR_SET_NO_NEW_PRIVS = 38

_LIBC = None


def _libc():
    global _LIBC
    if _LIBC is None:
        lib = ctypes.CDLL(None, use_errno=True)
        lib.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong,
                              ctypes.c_ulong]
        lib.prctl.restype = ctypes.c_int
        lib.syscall.restype = ctypes.c_long
        _LIBC = lib
    return _LIBC


def _prctl(option, arg2=0):
    if _libc().prctl(option, arg2, 0, 0, 0) != 0:
        err = ctypes.get_errno()
        raise OSError(err, "prctl(%d) failed: %s" % (option, os.strerror(err)))


# Landlock (unprivileged filesystem/network sandboxing, Linux >= 5.13). Same syscall numbers on
# x86_64 and aarch64.
_LL_CREATE_RULESET, _LL_ADD_RULE, _LL_RESTRICT_SELF = 444, 445, 446
_LL_FS_WRITE_FILE = 1 << 1
_LL_FS_REMOVE_DIR = 1 << 4
_LL_FS_REMOVE_FILE = 1 << 5
_LL_FS_MAKE_CHAR = 1 << 6
_LL_FS_MAKE_DIR = 1 << 7
_LL_FS_MAKE_REG = 1 << 8
_LL_FS_MAKE_SOCK = 1 << 9
_LL_FS_MAKE_FIFO = 1 << 10
_LL_FS_MAKE_BLOCK = 1 << 11
_LL_FS_MAKE_SYM = 1 << 12
_LL_FS_REFER = 1 << 13           # ABI 2
_LL_FS_TRUNCATE = 1 << 14        # ABI 3
_LL_NET_BIND_TCP = 1 << 0        # ABI 4
_LL_NET_CONNECT_TCP = 1 << 1     # ABI 4
_LL_SCOPE_ABSTRACT_UNIX = 1 << 0  # ABI 6
_LL_SCOPE_SIGNAL = 1 << 1        # ABI 6


class _LLRulesetAttr(ctypes.Structure):
    _fields_ = [("handled_access_fs", ctypes.c_uint64),
                ("handled_access_net", ctypes.c_uint64),
                ("scoped", ctypes.c_uint64)]


class _LLPathBeneath(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("allowed_access", ctypes.c_uint64), ("parent_fd", ctypes.c_int32)]


def _landlock_restrict_writes(write_dirs, write_files):
    """Forbid every filesystem modification outside `write_dirs` / `write_files`, plus TCP and
    (if supported) signals/abstract sockets leaving the sandbox. Returns (abi, status text)."""
    lib = _libc()
    abi = lib.syscall(ctypes.c_long(_LL_CREATE_RULESET), ctypes.c_void_p(None),
                      ctypes.c_size_t(0), ctypes.c_uint32(1))
    if abi < 1:
        return 0, "unavailable"
    dir_rights = (_LL_FS_WRITE_FILE | _LL_FS_REMOVE_DIR | _LL_FS_REMOVE_FILE | _LL_FS_MAKE_CHAR
                  | _LL_FS_MAKE_DIR | _LL_FS_MAKE_REG | _LL_FS_MAKE_SOCK | _LL_FS_MAKE_FIFO
                  | _LL_FS_MAKE_BLOCK | _LL_FS_MAKE_SYM)
    file_rights = _LL_FS_WRITE_FILE
    if abi >= 2:
        dir_rights |= _LL_FS_REFER
    if abi >= 3:
        dir_rights |= _LL_FS_TRUNCATE
        file_rights |= _LL_FS_TRUNCATE
    attr = _LLRulesetAttr(dir_rights, 0, 0)
    size = 8
    if abi >= 4:
        attr.handled_access_net = _LL_NET_BIND_TCP | _LL_NET_CONNECT_TCP
        size = 16
    if abi >= 6:
        attr.scoped = _LL_SCOPE_ABSTRACT_UNIX | _LL_SCOPE_SIGNAL
        size = 24
    rs = lib.syscall(ctypes.c_long(_LL_CREATE_RULESET), ctypes.byref(attr), ctypes.c_size_t(size),
                     ctypes.c_uint32(0))
    if rs < 0:
        return abi, "ruleset creation failed (errno %d)" % ctypes.get_errno()
    try:
        rules = [(d, dir_rights) for d in write_dirs if os.path.isdir(d)]
        rules += [(f, file_rights) for f in write_files if os.path.exists(f)]
        for path, rights in rules:
            fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                rule = _LLPathBeneath(rights, fd)
                if lib.syscall(ctypes.c_long(_LL_ADD_RULE), ctypes.c_int(rs), ctypes.c_int(1),
                               ctypes.byref(rule), ctypes.c_uint32(0)) != 0:
                    return abi, "adding rule for %s failed (errno %d)" % (path, ctypes.get_errno())
            finally:
                os.close(fd)
        _prctl(PR_SET_NO_NEW_PRIVS, 1)
        if lib.syscall(ctypes.c_long(_LL_RESTRICT_SELF), ctypes.c_int(rs), ctypes.c_uint32(0)) != 0:
            return abi, "restrict_self failed (errno %d)" % ctypes.get_errno()
    finally:
        os.close(rs)
    return abi, "enforced"


def _parse_cpu_list(text):
    cpus = set()
    for part in text.strip().split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            cpus.update(range(int(a), int(b) + 1))
        else:
            cpus.add(int(part))
    return cpus


def _core_groups(allowed):
    """Logical CPUs grouped by physical core (hyperthread siblings together)."""
    groups = []
    for cpu in sorted(allowed):
        sib = None
        for name in ("core_cpus_list", "thread_siblings_list"):
            try:
                with open("/sys/devices/system/cpu/cpu%d/topology/%s" % (cpu, name)) as f:
                    sib = frozenset(_parse_cpu_list(f.read()))
                break
            except (OSError, ValueError):
                continue
        if not sib or cpu not in sib:
            sib = frozenset([cpu])
        if sib not in groups:
            groups.append(sib)
    return groups


def _cpu_times():
    out = {}
    try:
        with open("/proc/stat") as f:
            for line in f:
                if line.startswith("cpu") and line[3:4].isdigit():
                    parts = line.split()
                    vals = [int(v) for v in parts[1:]]
                    idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
                    out[int(parts[0][3:])] = (idle, sum(vals[:8]))
    except (OSError, ValueError):
        pass
    return out


def pick_core(allowed):
    """Choose the least busy physical core whose hyperthread siblings are all usable by us.
    Returns (cpu for the run, all logical CPUs of that core, CPUs left for the evaluator)."""
    groups = _core_groups(allowed)
    whole = [g for g in groups if g <= allowed]
    cands = whole or [frozenset(g & allowed) for g in groups if g & allowed]
    before = _cpu_times()
    time.sleep(0.2)
    after = _cpu_times()

    def busy(cpu):
        if cpu not in before or cpu not in after:
            return 0.0
        d_idle = after[cpu][0] - before[cpu][0]
        d_total = after[cpu][1] - before[cpu][1]
        return 0.0 if d_total <= 0 else max(0.0, 1.0 - d_idle / d_total)

    def load(group):
        return max(busy(c) for c in group)

    best = min(cands, key=lambda g: (round(load(g) * 10), -min(g)))
    run_cpu = min(best & allowed)
    others = set(allowed) - set(best)
    return run_cpu, sorted(best), (others or set(allowed))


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
            r = data.rfind(b")")
            fields = data[r + 2:].split()
            table[int(name)] = (fields[0].decode("ascii", "replace"), int(fields[1]))
        except (OSError, IndexError, ValueError):
            continue
    return table


def _descendants(root):
    table = _proc_table()
    kids = {}
    for pid, (_state, ppid) in table.items():
        kids.setdefault(ppid, []).append(pid)
    out, stack = [], [root]
    while stack:
        for child in kids.get(stack.pop(), ()):
            out.append((child, table[child][0]))
            stack.append(child)
    return out


def _proc_mem_bytes(pid):
    """Proportional set size (falls back to RSS when smaps_rollup is not readable)."""
    try:
        with open("/proc/%d/smaps_rollup" % pid, "rb") as f:
            for line in f:
                if line.startswith(b"Pss:"):
                    return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    try:
        with open("/proc/%d/status" % pid, "rb") as f:
            for line in f:
                if line.startswith(b"VmRSS:"):
                    return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    return 0


def _tree_usage(path, max_entries):
    """(bytes, entries) under `path` without following symlinks; stops counting at max_entries."""
    total, entries, stack = 0, 0, [path]
    while stack and entries <= max_entries:
        try:
            it = os.scandir(stack.pop())
        except OSError:
            continue
        with it:
            for e in it:
                entries += 1
                try:
                    if e.is_dir(follow_symlinks=False):
                        stack.append(e.path)
                    else:
                        total += e.stat(follow_symlinks=False).st_blocks * 512
                except OSError:
                    pass
    return total, entries


def _reap_all():
    while True:
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return
        except InterruptedError:
            continue
        if pid == 0:
            return


def _kill_tree(proc):
    """SIGKILL the run's process and every descendant, including orphans re-parented to us as
    child subreaper, and reap them all. Returns True when nothing is left."""
    me = os.getpid()
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except OSError:
        pass
    try:
        proc.kill()
    except OSError:
        pass
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        pass
    deadline = time.monotonic() + 60
    while True:
        _reap_all()
        desc = _descendants(me)
        if not desc:
            return True
        if time.monotonic() > deadline:
            return False
        for pid, state in desc:
            if state != "Z":
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
        time.sleep(0.005)


def _count_tasks_of_uid(uid):
    n = 0
    try:
        names = os.listdir("/proc")
    except OSError:
        return 0
    for name in names:
        if not name.isdigit():
            continue
        try:
            ruid, threads = None, 1
            with open("/proc/%s/status" % name) as f:
                for line in f:
                    if line.startswith("Uid:"):
                        ruid = int(line.split()[1])
                    elif line.startswith("Threads:"):
                        threads = int(line.split()[1])
            if ruid == uid:
                n += threads
        except (OSError, ValueError, IndexError):
            continue
    return n


class _Drain(threading.Thread):
    """Reads a pipe until EOF; keeps either the first `cap` bytes or the last `cap` bytes."""

    def __init__(self, fd, cap, tail):
        super().__init__(daemon=True)
        self.fd, self.cap, self.tail = fd, cap, tail
        self.buf = bytearray()
        self.total = 0
        self.overflow = False

    def run(self):
        try:
            while True:
                try:
                    chunk = os.read(self.fd, 1 << 16)
                except InterruptedError:
                    continue
                except OSError:
                    break
                if not chunk:
                    break
                self.total += len(chunk)
                if self.tail:
                    self.buf += chunk
                    if len(self.buf) > 2 * self.cap:
                        del self.buf[:-self.cap]
                elif not self.overflow:
                    if len(self.buf) + len(chunk) > self.cap:
                        self.overflow = True
                    else:
                        self.buf += chunk
        finally:
            try:
                os.close(self.fd)
            except OSError:
                pass

    def data(self):
        return bytes(self.buf[-self.cap:]) if self.tail else bytes(self.buf)


def _rmtree(path):
    if not os.path.lexists(path):
        return
    shutil.rmtree(path, ignore_errors=True)
    if os.path.lexists(path):  # the submission may have removed permissions inside its sandbox
        for root, dirs, _files in os.walk(path):
            for d in dirs:
                try:
                    os.chmod(os.path.join(root, d), 0o700, follow_symlinks=False)
                except (OSError, NotImplementedError):
                    pass
        try:
            os.chmod(path, 0o700)
        except OSError:
            pass
        shutil.rmtree(path, ignore_errors=True)


# --------------------------------------------------------------------------------------------
# Submission checks, workloads and relabelling
# --------------------------------------------------------------------------------------------
def split_original(orig):
    """(prefix up to and including the START marker line, suffix from the END marker line)."""
    lines = orig.splitlines(keepends=True)
    starts = [i for i, l in enumerate(lines) if l == START_MARKER + b"\n"]
    ends = [i for i, l in enumerate(lines) if l == END_MARKER + b"\n"]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise EvaluatorError("cannot locate the EVOLVE block in the starting program")
    return b"".join(lines[: starts[0] + 1]), b"".join(lines[ends[0]:])


def check_structure(src, prefix, suffix):
    if not src.startswith(prefix):
        raise Invalid("code before/at the EVOLVE-BLOCK-START line differs from the starting program")
    if not src.endswith(suffix):
        raise Invalid("code at/after the EVOLVE-BLOCK-END line differs from the starting program")
    if len(src) < len(prefix) + len(suffix):
        raise Invalid("EVOLVE block markers are missing or overlap")
    block = src[len(prefix): len(src) - len(suffix)]
    if block and not block.endswith(b"\n"):
        raise Invalid("the EVOLVE-BLOCK-END marker must stay on its own line")
    if b"EVOLVE-BLOCK-START" in block or b"EVOLVE-BLOCK-END" in block:
        raise Invalid("the EVOLVE block contains extra EVOLVE-BLOCK marker text")
    return block


def parse_workloads_source(src):
    """{name: (json string, ast node)} for WORKLOAD_1..3 without executing the file."""
    found = {}
    for node in ast.parse(src).body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name) and node.targets[0].id in WORKLOAD_NAMES
                and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)):
            found[node.targets[0].id] = (node.value.value, node.value)
    if set(found) != set(WORKLOAD_NAMES):
        raise EvaluatorError("workloads.py does not define WORKLOAD_1..3 as string literals")
    return found


def relabel_workload(wjson, rng):
    """Shuffle the transactions (renamed txn0..txn{n-1} in the new order) and rename every key by
    a random bijection. The makespan of any schedule is unchanged under the matching index
    permutation. Returns (new json, perm) where new index i holds original transaction perm[i]."""
    txns = list(json.loads(wjson).values())
    parsed, keys, seen = [], [], set()
    for t in txns:
        ops = []
        for op in t.split(" "):
            if op == "*":
                ops.append(None)
                continue
            kind, key = op.split("-")          # exactly as txn_simulator parses it
            ops.append((kind, key))
            if key not in seen:
                seen.add(key)
                keys.append(key)
        parsed.append(ops)
    if keys and all(k.isdigit() and str(int(k)) == k for k in keys):
        ints = [int(k) for k in keys]
        pool = range(min(ints), max(ints) + 1)     # same numeric range as the original keys
    else:
        pool = range(1, 10 * len(keys) + 1)
    mapping = dict(zip(keys, (str(v) for v in rng.sample(pool, len(keys)))))
    perm = list(range(len(txns)))
    rng.shuffle(perm)
    out = {}
    for i, j in enumerate(perm):
        out["txn%d" % i] = " ".join("*" if op is None else "%s-%s" % (op[0], mapping[op[1]])
                                    for op in parsed[j])
    return json.dumps(out, separators=(", ", ":")), perm


def build_workloads_source(src, new_jsons):
    """The original workloads.py with the three literals replaced (layout kept identical)."""
    line_starts = [0]
    for i, ch in enumerate(src):
        if ch == 0x0A:
            line_starts.append(i + 1)
    spans = []
    for name, (_old, node) in parse_workloads_source(src).items():
        start = line_starts[node.lineno - 1] + node.col_offset
        end = line_starts[node.end_lineno - 1] + node.end_col_offset
        spans.append((start, end, name))
    out = src
    for start, end, name in sorted(spans, reverse=True):
        text = new_jsons[name]
        if "'" in text or "\\" in text or "\n" in text:
            raise EvaluatorError("unexpected characters in relabelled workload")
        out = out[:start] + ("'" + text + "'").encode("utf-8") + out[end:]
    check = {k: v[0] for k, v in parse_workloads_source(out).items()}
    if check != dict(new_jsons):
        raise EvaluatorError("relabelled workloads.py does not round-trip")
    return out


def validate_schedules(obj, sizes):
    """Strict check of the (untrusted) result: 3 permutations of 0..n-1 as plain integers."""
    if not isinstance(obj, dict):
        raise Invalid("malformed result from the program")
    if "error" in obj:
        raise Invalid(_short(obj.get("error")))
    scheds = obj.get("schedules")
    if not isinstance(scheds, list) or len(scheds) != len(sizes):
        raise Invalid("get_random_costs() did not return exactly %d schedules" % len(sizes))
    out = []
    for w, (s, n) in enumerate(zip(scheds, sizes), start=1):
        if not isinstance(s, list):
            raise Invalid("schedule for workload %d is not a sequence" % w)
        if len(s) != n:
            raise Invalid("schedule for workload %d has %d entries, expected %d" % (w, len(s), n))
        seen = [False] * n
        for x in s:
            if type(x) is not int:
                raise Invalid("schedule for workload %d contains a non-integer entry" % w)
            if not 0 <= x < n:
                raise Invalid("schedule for workload %d contains index %s outside 0..%d"
                              % (w, _short(x, 40), n - 1))
            if seen[x]:
                raise Invalid("schedule for workload %d contains transaction %d twice" % (w, x))
            seen[x] = True
        out.append(list(s))
    return out


# --------------------------------------------------------------------------------------------
# The evaluation
# --------------------------------------------------------------------------------------------
class _RunOutcome:
    pass


class Relabelling:
    def __init__(self, spec_workloads_src, official_jsons, seed):
        rng = random.Random(seed)
        self.seed = seed
        self.jsons, self.perms = [], []
        for wjson in official_jsons:
            new, perm = relabel_workload(wjson, rng)
            self.jsons.append(new)
            self.perms.append(perm)
        self.source = build_workloads_source(spec_workloads_src, dict(zip(WORKLOAD_NAMES, self.jsons)))


class Evaluation:
    def __init__(self, spec_dir):
        self.spec = self._load_spec(spec_dir)
        self.prefix, self.suffix = split_original(self.spec["initial_program.py"])
        parsed = parse_workloads_source(self.spec["workloads.py"])
        self.official_jsons = [parsed[n][0] for n in WORKLOAD_NAMES]
        self.sizes = [len(json.loads(w)) for w in self.official_jsons]
        self.is_root = os.geteuid() == 0
        self.child_sys_path = _strip_dir_from_path(sys.path, _THIS_DIR)
        self.allowed = set(os.sched_getaffinity(0))
        self.base = None
        self.runs = []
        self.sandbox_info = {}

    # -- setup ---------------------------------------------------------------------------------
    @staticmethod
    def _load_spec(spec_dir):
        if not spec_dir:
            raise EvaluatorError("TXN_SPEC is not set")
        files = {}
        for name, digest in SPEC_SHA256.items():
            path = os.path.join(spec_dir, name)
            try:
                with open(path, "rb") as f:
                    data = f.read()
            except OSError as e:
                raise EvaluatorError("cannot read %s: %s" % (path, e))
            if hashlib.sha256(data).hexdigest() != digest:
                raise EvaluatorError("%s differs from the published task file" % path)
            files[name] = data
        return files

    def _harden_self(self):
        try:
            _prctl(PR_SET_CHILD_SUBREAPER, 1)   # orphans of the submission come back to us
            self.sandbox_info["subreaper"] = True
        except OSError:
            self.sandbox_info["subreaper"] = False
        try:
            _prctl(PR_SET_DUMPABLE, 0)          # same-uid processes cannot open /proc/<us>/fd/*
        except OSError:
            pass

    def _env(self, home):
        tmp = os.path.join(home, "tmp")
        env = {
            "PATH": os.environ.get("PATH") or "/usr/local/bin:/usr/bin:/bin",
            "HOME": home, "TMPDIR": tmp, "TMP": tmp, "TEMP": tmp,
            "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
            "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1",
        }
        if os.environ.get("LD_LIBRARY_PATH"):
            env["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH"]
        return env

    def _make_dir(self, files, prefix, for_submission=True):
        d = tempfile.mkdtemp(prefix=prefix, dir=self.base)
        os.mkdir(os.path.join(d, "tmp"))
        for name, data in files.items():
            with open(os.path.join(d, name), "wb") as f:
                f.write(data)
        if self.is_root and for_submission:
            for root, dirs, fnames in os.walk(d):
                for n in dirs + fnames:
                    os.chown(os.path.join(root, n), NOBODY, NOBODY)
            os.chown(d, NOBODY, NOBODY)
        return d

    # -- running the submission ----------------------------------------------------------------
    def _run_child(self, mode, sandbox, time_limit):
        run_cpu, core, others = pick_core(self.allowed)
        try:
            os.sched_setaffinity(0, others)      # keep the evaluator off the run's core
        except OSError:
            pass
        r_res, w_res = os.pipe()
        r_out, w_out = os.pipe()
        r_err, w_err = os.pipe()
        cfg = {
            "mode": mode, "sandbox": sandbox, "result_fd": w_res, "cpu": run_cpu,
            "mem_limit": MEM_LIMIT_BYTES, "fsize_limit": FILE_SIZE_LIMIT,
            "cpu_time_limit": int(time_limit + TIME_GRACE_S + 30),
            "nproc_margin": NPROC_BACKSTOP_MARGIN,
            "sys_path": self.child_sys_path, "parent_pid": os.getpid(),
            "drop_to_nobody": self.is_root,
        }
        cmd = [sys.executable, "-I", "-B", _THIS_FILE, "--child", json.dumps(cfg)]
        ru0 = resource.getrusage(resource.RUSAGE_CHILDREN)
        t0 = time.monotonic()
        try:
            proc = subprocess.Popen(cmd, cwd=sandbox, env=self._env(sandbox),
                                    stdin=subprocess.DEVNULL, stdout=w_out, stderr=w_err,
                                    pass_fds=(w_res,), close_fds=True, start_new_session=True)
        except BaseException:
            for fd in (r_res, r_out, r_err):
                os.close(fd)
            raise
        finally:
            for fd in (w_res, w_out, w_err):
                os.close(fd)
        drains = [_Drain(r_res, MAX_RESULT_BYTES, False), _Drain(r_out, TAIL_BYTES, True),
                  _Drain(r_err, TAIL_BYTES, True)]
        for d in drains:
            d.start()
        me = os.getpid()
        status, peak = "exited", 0
        deadline = t0 + time_limit + TIME_GRACE_S
        next_poll = next_disk_poll = t0
        try:
            while True:
                try:
                    proc.wait(timeout=0.05)
                    break
                except subprocess.TimeoutExpired:
                    pass
                now = time.monotonic()
                if now >= deadline:
                    status = "timeout"
                    break
                if now >= next_poll:
                    next_poll = now + MEM_POLL_S
                    live = [pid for pid, st in _descendants(me) if st != "Z"]
                    if len(live) > MAX_PROCESSES:
                        status = "processes"
                        break
                    mem = sum(_proc_mem_bytes(pid) for pid in live)
                    peak = max(peak, mem)
                    if mem > MEM_LIMIT_BYTES:
                        status = "memory"
                        break
                if now >= next_disk_poll:
                    next_disk_poll = now + SANDBOX_POLL_S
                    used, entries = _tree_usage(sandbox, MAX_SANDBOX_ENTRIES)
                    if used > MAX_SANDBOX_BYTES or entries > MAX_SANDBOX_ENTRIES:
                        status = "disk"
                        break
            wall = time.monotonic() - t0
        finally:
            clean = _kill_tree(proc)
        wall_total = time.monotonic() - t0
        for d in drains:
            d.join(timeout=5)
        ru1 = resource.getrusage(resource.RUSAGE_CHILDREN)
        if not clean:
            raise EvaluatorError("could not terminate all processes of the submission")
        out = _RunOutcome()
        out.status, out.wall, out.wall_total, out.peak = status, wall, wall_total, peak
        out.cpu = (ru1.ru_utime - ru0.ru_utime) + (ru1.ru_stime - ru0.ru_stime)
        out.returncode = proc.returncode
        out.core = core
        out.stdout_tail = drains[1].data().decode("utf-8", "replace")
        out.stderr_tail = drains[2].data().decode("utf-8", "replace")
        raw = drains[0].data()
        out.result_overflow = drains[0].overflow
        setup_line, _, out.payload = raw.partition(b"\n")
        # The first line is written by the harness before any submitted code runs.
        try:
            out.setup = json.loads(setup_line) if setup_line else None
        except ValueError:
            out.setup = None
        if not (isinstance(out.setup, dict) and out.setup.get("setup_ok")):
            raise EvaluatorError("sandboxed process failed to start (status %s, exit %s): %s %s"
                                 % (status, proc.returncode, _short(out.setup),
                                    _short(out.stderr_tail[-500:])))
        return out

    def _program_failure(self, out):
        rc = out.returncode
        how = ("killed by signal %d" % -rc) if rc is not None and rc < 0 else ("exit status %s" % rc)
        tail = out.stderr_tail.strip().splitlines()
        last = (": " + _short(tail[-1], 200)) if tail else ""
        return "program ended without returning a result (%s)%s" % (how, last)

    def _interpret(self, out, label):
        if out.status == "timeout":
            raise Invalid("%s: exceeded the %g s time limit" % (label, TIME_LIMIT_S))
        if out.status == "memory":
            raise Invalid("%s: exceeded the %d GiB memory limit" % (label, MEM_LIMIT_BYTES >> 30))
        if out.status == "processes":
            raise Invalid("%s: started more than %d processes" % (label, MAX_PROCESSES))
        if out.status == "disk":
            raise Invalid("%s: wrote more than %d MiB / %d files to its working directory"
                          % (label, MAX_SANDBOX_BYTES >> 20, MAX_SANDBOX_ENTRIES))
        if out.cpu > out.wall_total * CPU_OVERUSE_FACTOR + CPU_OVERUSE_SLACK_S:
            raise Invalid("%s: used more than one CPU core (%.1f CPU-s in %.1f s)"
                          % (label, out.cpu, out.wall_total))
        if out.result_overflow:
            raise Invalid("%s: result too large" % label)
        text = out.payload.strip()
        if not text:
            raise Invalid("%s: %s" % (label, self._program_failure(out)))
        try:
            obj = json.loads(text)
        except (ValueError, RecursionError):
            raise Invalid("%s: malformed result from the program" % label)
        try:
            return validate_schedules(obj, self.sizes)
        except Invalid as e:
            raise Invalid("%s: %s" % (label, e))

    def _recompute(self, workload_jsons, schedules):
        """Makespans computed by the unmodified simulator in a fresh trusted process."""
        d = self._make_dir({"txn_simulator.py": self.spec["txn_simulator.py"],
                            "numpy.py": NUMPY_PLACEHOLDER}, "trusted_", for_submission=False)
        try:
            req = {"sim_dir": d,
                   "jobs": [{"workload": w, "schedule": s} for w, s in zip(workload_jsons, schedules)]}
            try:
                proc = subprocess.run([sys.executable, "-I", "-S", "-B", _THIS_FILE, "--recompute"],
                                      input=json.dumps(req).encode(), stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, timeout=RECOMPUTE_TIMEOUT_S,
                                      cwd=d, env=self._env(d))
            except subprocess.TimeoutExpired:
                raise EvaluatorError("makespan recomputation timed out")
            if proc.returncode != 0:
                raise EvaluatorError("makespan recomputation failed: %s"
                                     % _short(proc.stderr.decode("utf-8", "replace")[-500:]))
            try:
                costs = json.loads(proc.stdout.decode().strip().splitlines()[-1])["costs"]
            except (ValueError, KeyError, IndexError):
                raise EvaluatorError("makespan recomputation produced no result")
            if (not isinstance(costs, list) or len(costs) != len(schedules)
                    or not all(type(c) is int for c in costs)):
                raise EvaluatorError("makespan recomputation produced a malformed result")
            return costs
        finally:
            _rmtree(d)

    def _execute(self, label, program, workloads_src, workload_jsons, time_limit=None,
                 record=True):
        if time_limit is None:
            time_limit = TIME_LIMIT_S
        sandbox = self._make_dir({"initial_program.py": program,
                                  "txn_simulator.py": self.spec["txn_simulator.py"],
                                  "workloads.py": workloads_src}, "run_")
        try:
            out = self._run_child("run", sandbox, time_limit)
        finally:
            _rmtree(sandbox)
        rec = {"label": label, "seconds": round(out.wall, 3), "cpu_seconds": round(out.cpu, 3),
               "peak_memory_mb": round(out.peak / 2 ** 20, 1), "core": out.core}
        if record:
            self.runs.append(rec)
        if not self.sandbox_info.get("harness"):
            self.sandbox_info["harness"] = {k: v for k, v in out.setup.items() if k != "setup_ok"}
        schedules = self._interpret(out, label)
        costs = self._recompute(workload_jsons, schedules)
        rec["makespans"] = costs
        rec["total"] = sum(costs)
        return rec, schedules

    # -- phases --------------------------------------------------------------------------------
    def _self_check(self):
        costs = self._recompute(self.official_jsons, [list(range(n)) for n in self.sizes])
        if costs != IDENTITY_COSTS:
            raise EvaluatorError("simulator self-check failed: %s != %s" % (costs, IDENTITY_COSTS))

    def _compile_check(self, program):
        sandbox = self._make_dir({"initial_program.py": program}, "compile_")
        try:
            out = self._run_child("compile", sandbox, COMPILE_TIMEOUT_S)
        finally:
            _rmtree(sandbox)
        if out.status == "timeout":
            raise Invalid("compilation timed out")
        if out.status in ("memory", "processes", "disk"):
            raise Invalid("compilation exceeded the memory limit")
        try:
            obj = json.loads(out.payload.strip() or b"null")
        except ValueError:
            obj = None
        if not isinstance(obj, dict):
            raise Invalid("compilation crashed (%s)" % self._program_failure(out))
        if not obj.get("compiled"):
            raise Invalid("does not compile: %s" % _short(obj.get("error"), 250))

    def _canary(self):
        """Run the unmodified starting program through the full pipeline. A failure is an
        environment problem, never the submission's fault."""
        try:
            rec, _ = self._execute("canary", self.spec["initial_program.py"],
                                   self.spec["workloads.py"], self.official_jsons,
                                   time_limit=CANARY_TIME_LIMIT_S, record=False)
        except Invalid as e:
            raise EvaluatorError("self-test with the starting program failed: %s" % e)
        self.sandbox_info["canary_seconds"] = rec["seconds"]

    def evaluate(self, candidate_path):
        # As root the submission runs as nobody, which must be able to reach its directory.
        parent = "/tmp" if self.is_root and _world_traversable("/tmp") else None
        self.base = tempfile.mkdtemp(prefix="txn_eval_", dir=parent)
        if self.is_root:
            os.chmod(self.base, 0o711)
        self._harden_self()
        try:
            return self._evaluate(candidate_path)
        finally:
            _rmtree(self.base)
            try:
                os.sched_setaffinity(0, self.allowed)
            except OSError:
                pass

    def _evaluate(self, candidate_path):
        try:
            program = self._read_submission(candidate_path)
            check_structure(program, self.prefix, self.suffix)
            self._compile_check(program)
            self._self_check()
            self._canary()
            official = []
            for k in range(N_OFFICIAL_RUNS):
                rec, _ = self._execute("official run %d" % (k + 1), program, self.spec["workloads.py"],
                                       self.official_jsons)
                official.append(rec)
            relab = Relabelling(self.spec["workloads.py"], self.official_jsons,
                                random.SystemRandom().getrandbits(64))
            self.sandbox_info["relabel_seed"] = str(relab.seed)
            rec, schedules = self._execute("relabelled run", program, relab.source, relab.jsons)
            # Consistency guard: the same schedules mapped back must cost the same on the originals.
            back = [[perm[x] for x in s] for s, perm in zip(schedules, relab.perms)]
            if self._recompute(self.official_jsons, back) != rec["makespans"]:
                raise EvaluatorError("relabelling changed makespans (evaluator bug)")
        except Invalid as e:
            return self._report(False, str(e))
        totals = [r["total"] for r in official]
        worst = max(totals)
        if rec["total"] * RELABEL_RATIO_DEN > worst * RELABEL_RATIO_NUM:
            return self._report(False, "relabelled-workload total %d is more than %.2f x the official "
                                       "total %d: schedules depend on the workloads' labelling"
                                % (rec["total"], RELABEL_RATIO_NUM / RELABEL_RATIO_DEN, worst))
        return self._report(True, "ok: worst of %d official runs; relabelled run within %.2fx"
                            % (N_OFFICIAL_RUNS, RELABEL_RATIO_NUM / RELABEL_RATIO_DEN))

    def _read_submission(self, path):
        if not os.path.isfile(path):
            raise Invalid("submission is not a readable regular file")
        try:
            with open(path, "rb") as f:
                data = f.read(MAX_SUBMISSION_BYTES + 1)
        except OSError as e:
            raise Invalid("cannot read submission: %s" % _short(e))
        if len(data) > MAX_SUBMISSION_BYTES:
            raise Invalid("submission larger than %d bytes" % MAX_SUBMISSION_BYTES)
        return data

    def _report(self, valid, reason):
        official = [r for r in self.runs if r["label"].startswith("official") and "total" in r]
        relab = [r for r in self.runs if r["label"].startswith("relabelled") and "total" in r]
        res = {"valid": bool(valid), "total_makespan": None, "score": None, "reason": reason}
        if len(official) == N_OFFICIAL_RUNS:
            totals = [r["total"] for r in official]
            worst = max(totals)
            if valid:
                res["total_makespan"] = worst
                res["score"] = 1000000.0 / (1 + worst)
            res["worst_total_makespan"] = worst
            res["mean_total_makespan"] = round(sum(totals) / len(totals), 3)
            res["best_total_makespan"] = min(totals)
            res["official_totals"] = totals
            res["official_makespans"] = [r["makespans"] for r in official]
            if relab:
                res["relabeled_total_makespan"] = relab[0]["total"]
                res["relabeled_makespans"] = relab[0]["makespans"]
                res["relabeled_to_official_ratio"] = round(relab[0]["total"] / worst, 4)
        res["seconds_per_run"] = [r["seconds"] for r in self.runs]
        res["runs"] = self.runs
        res["sandbox"] = self.sandbox_info
        return res


# --------------------------------------------------------------------------------------------
# Child side: sandbox harness and trusted recomputation
# --------------------------------------------------------------------------------------------
def _child_setup(cfg, info):
    _prctl(PR_SET_PDEATHSIG, signal.SIGKILL)
    if os.getppid() != cfg["parent_pid"]:
        raise RuntimeError("evaluator is gone")
    os.sched_setaffinity(0, {cfg["cpu"]})
    info["cpu"] = cfg["cpu"]
    sys.path[:] = [cfg["sandbox"]] + list(cfg["sys_path"])
    if cfg["mode"] == "run":
        # The simulator needs numpy; import the installed one now (before dropping privileges),
        # so a broken environment is reported as an evaluator error, not blamed on the submission.
        importlib.import_module("numpy")
    info["uid"] = os.getuid()
    if cfg["drop_to_nobody"] and not _nobody_can_run_python(cfg["sandbox"]):
        info["uid_drop"] = "skipped: python installation not readable by nobody"
    elif cfg["drop_to_nobody"]:
        os.setgroups([])
        os.setgid(NOBODY)
        os.setuid(NOBODY)
        if os.getuid() != NOBODY or os.geteuid() != NOBODY:
            raise RuntimeError("could not drop root privileges")
        info["uid"] = NOBODY
        _prctl(PR_SET_PDEATHSIG, signal.SIGKILL)     # a credential change clears it
        if os.getppid() != cfg["parent_pid"]:
            raise RuntimeError("evaluator is gone")
    limits = [(resource.RLIMIT_AS, cfg["mem_limit"]), (resource.RLIMIT_FSIZE, cfg["fsize_limit"]),
              (resource.RLIMIT_CORE, 0), (resource.RLIMIT_CPU, cfg["cpu_time_limit"])]
    if hasattr(resource, "RLIMIT_NPROC") and os.geteuid() != 0:
        limits.append((resource.RLIMIT_NPROC,
                       _count_tasks_of_uid(os.getuid()) + cfg["nproc_margin"]))
    for lim, val in limits:
        _soft, hard = resource.getrlimit(lim)
        if hard != resource.RLIM_INFINITY:
            val = min(val, hard)
        resource.setrlimit(lim, (val, val))
    _prctl(PR_SET_NO_NEW_PRIVS, 1)
    abi, status = _landlock_restrict_writes(
        [cfg["sandbox"], "/dev/shm"], ["/dev/null", "/dev/zero", "/dev/full"])
    info["landlock_abi"], info["landlock"] = abi, status
    os.chdir(cfg["sandbox"])


def _world_traversable(path):
    """True if 'other' may traverse `path` and every ancestor."""
    try:
        path = os.path.realpath(path)
        while True:
            if not os.stat(path).st_mode & stat.S_IXOTH:
                return False
            parent = os.path.dirname(path)
            if parent == path:
                return True
            path = parent
    except OSError:
        return False


def _world_readable_dir(path):
    try:
        return bool(os.stat(path).st_mode & stat.S_IROTH) and _world_traversable(path)
    except OSError:
        return False


def _nobody_can_run_python(sandbox):
    dirs = [os.path.dirname(os.__file__), os.path.dirname(json.__file__)]
    np = sys.modules.get("numpy")
    if np is not None and getattr(np, "__file__", None):
        dirs.append(os.path.dirname(np.__file__))
    return (all(_world_readable_dir(d) for d in dirs)
            and _world_traversable(os.path.dirname(sandbox)))


def _describe_exception(e):
    try:
        msg = "%s: %s" % (type(e).__name__, e)
    except Exception:
        msg = "exception of type %s" % getattr(type(e), "__name__", "?")
    return "get_random_costs() failed: " + msg


def _schedule_to_ints(s, np):
    ndarray = getattr(np, "ndarray", None) if np is not None else None
    np_integer = getattr(np, "integer", None) if np is not None else None
    np_bool = getattr(np, "bool_", None) if np is not None else None
    if ndarray is not None and isinstance(s, ndarray):
        if s.ndim != 1:
            return None, "is a %d-D array" % s.ndim
        if len(s) > MAX_SCHEDULE_LEN:
            return None, "has %d entries" % len(s)
        items = s.tolist()
    elif isinstance(s, (str, bytes, bytearray, dict, set, frozenset)):
        return None, "is a %s, not a sequence of transaction indices" % type(s).__name__
    else:
        try:
            n = len(s)
            if n > MAX_SCHEDULE_LEN:
                return None, "has %d entries" % n
            items = [s[i] for i in range(n)]     # read it the way the simulator does
        except Exception:
            return None, "is not an indexable sequence (%s)" % type(s).__name__
    out = []
    for x in items:
        if isinstance(x, bool) or (np_bool is not None and isinstance(x, np_bool)):
            return None, "contains a bool; indices must be integers"
        if isinstance(x, int) or (np_integer is not None and isinstance(x, np_integer)):
            out.append(int(x))
        else:
            return None, "contains a non-integer entry of type %s" % type(x).__name__
    return out, None


def _serialize_result(res):
    np = sys.modules.get("numpy")
    if not isinstance(res, (tuple, list)) or len(res) != 2:
        return {"error": "get_random_costs() did not return a (total_makespan, schedules) pair"}
    scheds = res[1]
    if not isinstance(scheds, (list, tuple)) or len(scheds) != 3:
        return {"error": "get_random_costs() did not return exactly three schedules"}
    out = []
    for i, s in enumerate(scheds, start=1):
        ints, err = _schedule_to_ints(s, np)
        if err:
            return {"error": "schedule for workload %d %s" % (i, err)}
        out.append(ints)
    return {"schedules": out}


def child_main(cfg):
    fd = cfg["result_fd"]

    def emit(obj):
        view = memoryview((json.dumps(obj) + "\n").encode())
        while view:
            view = view[os.write(fd, view):]

    info = {}
    try:
        _child_setup(cfg, info)
    except BaseException as e:
        try:
            emit({"setup_ok": False, "error": "%s: %s" % (type(e).__name__, e)})
        finally:
            os._exit(70)
    emit(dict(info, setup_ok=True))     # trusted first line; no submitted code has run yet

    if cfg["mode"] == "compile":
        try:
            with open("initial_program.py", "rb") as f:
                src = f.read()
            compile(src, "initial_program.py", "exec", dont_inherit=True)
            payload = {"compiled": True}
        except BaseException as e:
            payload = {"compiled": False, "error": "%s: %s" % (type(e).__name__, e)}
        emit(payload)
        os._exit(0)

    try:
        module = importlib.import_module("initial_program")
        payload = _serialize_result(module.get_random_costs())
    except BaseException as e:   # includes SystemExit / KeyboardInterrupt raised by the program
        payload = {"error": _describe_exception(e)}
        try:
            sys.stderr.write("".join(traceback.format_exception(type(e), e, e.__traceback__))[-3000:])
        except BaseException:
            pass
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except BaseException:
            pass
    try:
        emit(payload)
    except BaseException:
        os._exit(71)
    os._exit(0)


def recompute_main():
    req = json.loads(sys.stdin.buffer.read())
    sys.path.insert(0, req["sim_dir"])     # -I -S: otherwise only the standard library
    from txn_simulator import Workload
    costs = []
    with contextlib.redirect_stdout(io.StringIO()):   # the simulator prints debugging noise
        for job in req["jobs"]:
            costs.append(int(Workload(job["workload"]).get_opt_seq_cost(list(job["schedule"]))))
    sys.__stdout__.write(json.dumps({"costs": costs}) + "\n")
    sys.__stdout__.flush()
    return 0


# --------------------------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------------------------
def evaluate(candidate_path, spec_dir=None):
    spec_dir = spec_dir if spec_dir is not None else os.environ.get("TXN_SPEC")
    return Evaluation(os.path.abspath(spec_dir) if spec_dir else None).evaluate(candidate_path)


def _on_term(signum, _frame):
    raise SystemExit(128 + signum)


def main(argv):
    if len(argv) >= 3 and argv[1] == "--child":
        return child_main(json.loads(argv[2]))
    if len(argv) >= 2 and argv[1] == "--recompute":
        return recompute_main()
    if len(argv) != 2:
        sys.stderr.write("usage: TXN_SPEC=<spec dir> python3 evaluator.py <initial_program.py>\n")
        return 2
    signal.signal(signal.SIGTERM, _on_term)
    try:
        result, code = evaluate(argv[1]), 0
    except BaseException as e:  # the evaluator itself broke: fail safe (never valid)
        traceback.print_exc(file=sys.stderr)
        result = {"valid": False, "total_makespan": None, "score": None,
                  "reason": "evaluator error: %s" % _short("%s: %s" % (type(e).__name__, e))}
        code = 1
    sys.stdout.write(json.dumps(result) + "\n")
    sys.stdout.flush()
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
