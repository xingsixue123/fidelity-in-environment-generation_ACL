#!/usr/bin/env python3
"""Grader for the "Transaction Scheduling: Minimize Makespan" optimisation task.

Usage:  python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line on stdout:
    {"valid": bool, "total_makespan": int|null, "score": float|null, "reason": str}

The original task files are read (never written) from the directory named by the
environment variable TXN_SPEC.  See DECISIONS.md for every interpretation choice.

Outline
  1. Static check: the code outside "# EVOLVE-BLOCK-START/END" must be the original
     code (compared as ASTs).  The program that is run is the ORIGINAL file text with
     only the candidate's EVOLVE block spliced in.
  2. The program's get_random_costs() is run N_OFFICIAL times on the published
     workloads, plus once on a randomly relabelled (isomorphic) copy of the three
     workloads.  The runs happen in parallel, each in its own throw-away directory, in its
     own process group, with resource limits and a best-effort audit-hook sandbox.
     The time limit is 600 s of wall-clock time, measured by this process, from the
     moment the candidate module starts loading until its result arrives.
  3. This (trusted) process validates each returned schedule (it must be a
     permutation of all transaction ids) and recomputes every makespan with a
     pristine copy of txn_simulator.py.  The total reported by get_random_costs()
     must equal the recomputed total, otherwise the cost model/workloads/harness were
     tampered with and the submission is invalid.
  4. total_makespan = the WORST (largest) recomputed total over the official runs.
     score = 1_000_000 / (1 + total_makespan).
  5. Anti-hard-coding check: on the relabelled copy the program must also return
     valid schedules, and their total must not be grossly worse than the official
     total (an honest search does equally well on an isomorphic problem; a
     precomputed answer does not).
"""

import ast
import json
import math
import os
import random
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import types

# --------------------------------------------------------------------------- config

TIME_LIMIT_S = 600.0          # task statement: "under a 600-second limit"
TIME_GRACE_S = 1.0            # measurement slack for the official runs
RELABEL_EXTRA_S = 60.0        # extra slack for the (non-scoring) relabelled run
STARTUP_TIMEOUT_S = 180.0     # interpreter + numpy start-up before the clock starts
N_OFFICIAL = 5                # official runs; the worst one is the score
HARDCODE_RATIO = 1.5          # relabelled total > max(RATIO*T, T+ABS)  => hard-coded
HARDCODE_ABS = 30
MAX_CANDIDATE_BYTES = 2_000_000
MAX_CHANNEL_BYTES = 8_000_000
MAX_SCHEDULE_LEN = 100_000
WALL_BUDGET_S = 40 * 60       # whole evaluation must stay well inside 45 min

START_MARK = "# EVOLVE-BLOCK-START"
END_MARK = "# EVOLVE-BLOCK-END"
WORKLOAD_NAMES = ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3")
SPEC_FILES = ("initial_program.py", "txn_simulator.py", "workloads.py")


class EvaluatorError(Exception):
    """The evaluator itself is broken / mis-configured (not the candidate's fault)."""


def log(msg):
    try:
        sys.stderr.write("[evaluator] %s\n" % msg)
        sys.stderr.flush()
    except Exception:
        pass


def _short(text, n=300):
    text = "".join(ch if (32 <= ord(ch) < 127) else " " for ch in str(text))
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 3] + "..."


# ------------------------------------------------------------------ spec loading

class Spec:
    def __init__(self, spec_dir):
        self.dir = spec_dir
        self.text = {}
        self.raw = {}
        for name in SPEC_FILES:
            p = os.path.join(spec_dir, name)
            try:
                with open(p, "rb") as f:
                    raw = f.read()
            except OSError as e:
                raise EvaluatorError("cannot read spec file %s: %s" % (p, e))
            self.raw[name] = raw
            self.text[name] = raw.decode("utf-8")
        # Pristine simulator, loaded into this (trusted) process only.
        self.sim = types.ModuleType("txn_simulator_pristine")
        self.sim.__file__ = os.path.join(spec_dir, "txn_simulator.py")
        try:
            import numpy  # noqa: F401  (txn_simulator imports it)
        except Exception:
            # numpy is unused by the cost model; keep the grader working without it.
            sys.modules.setdefault("numpy", types.ModuleType("numpy"))
        exec(compile(self.text["txn_simulator.py"], self.sim.__file__, "exec"), self.sim.__dict__)
        ns = {}
        exec(compile(self.text["workloads.py"], os.path.join(spec_dir, "workloads.py"), "exec"), ns)
        try:
            self.workloads = [ns[n] for n in WORKLOAD_NAMES]
        except KeyError as e:
            raise EvaluatorError("workloads.py lacks %s" % e)
        self.orig_prefix, _, self.orig_suffix = split_evolve(self.text["initial_program.py"])
        if self.orig_prefix is None:
            raise EvaluatorError("original initial_program.py has no EVOLVE block")

    def cost(self, workload_json, schedule):
        wl = self.sim.Workload(workload_json)
        return wl.get_opt_seq_cost(schedule), wl.num_txns

    def num_txns(self, workload_json):
        return self.sim.Workload(workload_json).num_txns


# ------------------------------------------------------------ static validation

def split_evolve(text):
    """Return (prefix_lines, block_lines, suffix_lines) or (None, None, msg)."""
    lines = text.splitlines()
    starts = [i for i, l in enumerate(lines) if l.strip() == START_MARK]
    ends = [i for i, l in enumerate(lines) if l.strip() == END_MARK]
    if not starts or not ends:
        return None, None, "missing EVOLVE-BLOCK-START/END marker"
    s, e = starts[0], ends[-1]
    if e <= s:
        return None, None, "EVOLVE-BLOCK markers out of order"
    return lines[:s], lines[s + 1:e], lines[e + 1:]


def _ast_dump(src):
    return [ast.dump(n) for n in ast.parse(src).body]


def build_program(spec, cand_text):
    """Return (program_text, None) or (None, reason)."""
    prefix, block, suffix = split_evolve(cand_text)
    if prefix is None:
        return None, suffix
    try:
        same_prefix = _ast_dump("\n".join(prefix)) == _ast_dump("\n".join(spec.orig_prefix))
        same_suffix = _ast_dump("\n".join(suffix)) == _ast_dump("\n".join(spec.orig_suffix))
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None, "code outside the EVOLVE block was modified (does not parse)"
    if not (same_prefix and same_suffix):
        return None, "code outside the EVOLVE block was modified"
    program = "\n".join(spec.orig_prefix + [START_MARK] + block + [END_MARK] + spec.orig_suffix) + "\n"
    try:
        tree = ast.parse(program)
    except SyntaxError as e:
        return None, "syntax error in EVOLVE block: %s (line %s)" % (_short(e.msg, 80), e.lineno)
    except (ValueError, RecursionError, MemoryError) as e:
        return None, "program cannot be compiled: %s" % type(e).__name__
    # The original statements before/after the block must still be top-level
    # statements of the spliced program (guards against a block that swallows them).
    pre = _ast_dump("\n".join(spec.orig_prefix))
    suf = _ast_dump("\n".join(spec.orig_suffix))
    body = [ast.dump(n) for n in tree.body]
    if body[: len(pre)] != pre or (suf and body[-len(suf):] != suf) or len(body) < len(pre) + len(suf):
        return None, "EVOLVE block alters the structure of the surrounding code"
    lit = _embedded_schedule_literal(tree.body[len(pre): len(tree.body) - len(suf)])
    if lit:
        return None, ("EVOLVE block embeds a precomputed schedule (literal with %d transaction ids at line %d); "
                      "schedules must be computed by the program" % lit)
    has_gbs = any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == "get_best_schedule"
                  for n in tree.body[len(pre): len(tree.body) - len(suf)])
    if not has_gbs:
        # Not fatal by itself (it could be bound another way); the run decides.
        log("note: no top-level 'def get_best_schedule' in the EVOLVE block")
    return program, None


def _embedded_schedule_literal(stmts, n_txns=100, min_len=50):
    """Find a list/tuple/set literal that looks like a (partial) schedule: >= min_len
    integer constants, all valid transaction ids, at least 90% of them distinct."""
    for stmt in stmts:
        for node in ast.walk(stmt):
            if isinstance(node, (ast.List, ast.Tuple, ast.Set)) and len(node.elts) >= min_len:
                vals = [e.value for e in node.elts
                        if isinstance(e, ast.Constant) and type(e.value) is int]
                if (len(vals) == len(node.elts) and all(0 <= v < n_txns for v in vals)
                        and len(set(vals)) >= 0.9 * len(vals)):
                    return len(vals), getattr(node, "lineno", 0)
    return None


# ----------------------------------------------------------------- relabelling

def relabel_workload(workload_json, rng):
    """Isomorphic copy: random transaction order and a random bijection of key ids."""
    d = json.loads(workload_json)
    vals = list(d.values())
    n = len(vals)
    perm = list(range(n))
    rng.shuffle(perm)
    keys = sorted({op.split("-")[1] for v in vals for op in v.split(" ") if op != "*"})
    shuffled = keys[:]
    rng.shuffle(shuffled)
    kmap = dict(zip(keys, shuffled))

    def map_txn(v):
        out = []
        for op in v.split(" "):
            if op == "*":
                out.append(op)
            else:
                t, k = op.split("-")
                out.append(t + "-" + kmap[k])
        return " ".join(out)

    new = {"txn%d" % i: map_txn(vals[perm[i]]) for i in range(n)}
    return json.dumps(new, separators=(", ", ":")), perm


def relabelled_workloads_source(spec, new_jsons):
    src = spec.text["workloads.py"]
    for old, new in zip(spec.workloads, new_jsons):
        if src.count(old) != 1:
            src = None
            break
        src = src.replace(old, new, 1)
    if src is not None:
        ns = {}
        try:
            exec(compile(src, "workloads.py", "exec"), ns)
            if [ns.get(n) for n in WORKLOAD_NAMES] == list(new_jsons):
                return src
        except Exception:
            pass
    return '"""\nWorkload data for scheduling experiments.\n"""\n\n' + "".join(
        "%s = %r\n\n" % (n, j) for n, j in zip(WORKLOAD_NAMES, new_jsons))


# -------------------------------------------------------------- child runner
# Executed with `python -I -B -c RUNNER <json-config>` inside the run directory.
# Everything before the "S" marker is trusted; after it, candidate code runs.

RUNNER = r'''
import sys, os
def _runner():
    import json
    cfg = json.loads(sys.argv[1])
    fd = cfg["fd"]
    _write = os.write
    _exit = os._exit
    def send(b):
        while b:
            b = b[_write(fd, b):]
    import resource
    for name, val in cfg["rlimits"]:
        lim = getattr(resource, name, None)
        if lim is None:
            continue
        try:
            resource.setrlimit(lim, (val, val))
        except (ValueError, OSError):
            try:
                soft, hard = resource.getrlimit(lim)
                if hard == resource.RLIM_INFINITY or val <= hard:
                    resource.setrlimit(lim, (val, hard))
            except (ValueError, OSError):
                pass
    try:
        with open("/proc/self/oom_score_adj", "w") as f:
            f.write("1000")
    except OSError:
        pass
    sandbox = cfg["sandbox"]
    os.chdir(sandbox)
    sys.path.insert(0, sandbox)
    sys.dont_write_bytecode = True
    for m in cfg["preimport"]:
        try:
            __import__(m)
        except Exception:
            pass
    import operator, numbers
    # Make the raw process-spawning primitive unreachable (no audit event of its own).
    ps = sys.modules.pop("_posixsubprocess", None)
    if ps is not None:
        class _NoSpawn(object):
            def __getattr__(self, name):
                raise PermissionError("process spawning is disabled by the grader")
        for mod in list(sys.modules.values()):
            try:
                if getattr(mod, "_posixsubprocess", None) is ps:
                    setattr(mod, "_posixsubprocess", _NoSpawn())
            except Exception:
                pass
        del ps
    _install_guard(sandbox)
    _index = operator.index
    _Real = numbers.Real
    _isinstance = isinstance
    _type = type
    _str = str
    _repr_float = float.__repr__
    _float = float
    _len = len
    _list = list
    _BaseException = BaseException
    send(b"S\n")
    try:
        import initial_program as prog
        res = prog.get_random_costs()
        total, scheds = res
        if _type(total) is bool:
            tot = "null"
        else:
            try:
                tot = _str(_index(total))
            except _BaseException:
                if _isinstance(total, _Real):
                    tot = _repr_float(_float(total))
                    if tot in ("nan", "inf", "-inf"):
                        tot = "null"
                else:
                    tot = "null"
        out = []
        count = 0
        for s in scheds:
            count += 1
            if count > 10:
                raise ValueError("too many schedules returned")
            items = []
            for x in s:
                if _len(items) >= cfg["max_len"]:
                    raise ValueError("schedule too long")
                items.append(_str(_index(x)))
            out.append("[" + ",".join(items) + "]")
        payload = '{"total":' + tot + ',"schedules":[' + ",".join(out) + "]}"
    except _BaseException as e:
        try:
            msg = _type(e).__name__ + ": " + _str(e)
        except _BaseException:
            msg = "exception while running the program"
        try:
            send(("E" + json.dumps(msg[:500]) + "\n").encode("utf-8", "replace"))
        finally:
            _exit(3)
    send(("R" + payload + "\n").encode("ascii"))
    _exit(0)

def _install_guard(sandbox):
    import os, sys, socket
    realpath, join, getcwd = os.path.realpath, os.path.join, os.getcwd
    fsdecode, getpgid, getpid = os.fsdecode, os.getpgid, os.getpid
    sep = os.sep
    root = realpath(sandbox)
    own_pgrp = os.getpgrp()
    wmask = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
    af_unix = getattr(socket, "AF_UNIX", 1)
    ok_exact = frozenset(["/dev/null", "/dev/stdout", "/dev/stderr"])
    deny_events = frozenset([
        "os.system", "os.exec", "os.posix_spawn", "os.spawn", "subprocess.Popen",
        "pty.spawn", "os.startfile", "gc.get_objects", "gc.get_referrers",
        "gc.get_referents", "webbrowser.open",
    ])
    blocked_imports = frozenset(["_posixsubprocess", "ctypes", "_ctypes", "cffi", "_cffi_backend"])
    # event -> (indices of path args to check, index of dir_fd args that must be None)
    fs_events = {
        "os.remove": ((0,), (1,)), "os.rmdir": ((0,), (1,)), "os.mkdir": ((0,), (2,)),
        "os.rename": ((0, 1), (2, 3)), "os.link": ((0, 1), (2, 3)),
        "os.symlink": ((1,), (2,)), "os.truncate": ((0,), ()),
        "os.chmod": ((0,), (2,)), "os.chown": ((0,), (3,)), "os.utime": ((0,), (3,)),
        "os.chflags": ((0,), ()), "os.lchflags": ((0,), ()), "os.lchmod": ((0,), ()),
        "os.setxattr": ((0,), ()), "os.removexattr": ((0,), ()),
        "shutil.rmtree": ((0,), (1,)), "shutil.copyfile": ((1,), ()), "shutil.copymode": ((1,), ()),
        "shutil.copystat": ((1,), ()), "shutil.copytree": ((1,), ()), "shutil.move": ((0, 1), ()),
        "shutil.chown": ((0,), ()), "shutil.make_archive": ((0,), ()),
        "shutil.unpack_archive": ((1,), ()), "dbm.open": ((0,), ()),
        "tempfile.mkstemp": ((0,), ()), "tempfile.mkdtemp": ((0,), ()),
    }

    def inside(p):
        if p is None:
            return True
        t = type(p)
        if t is int:
            return True
        if t is not str and t is not bytes:
            return False
        try:
            p = fsdecode(p)
            if "\x00" in p:
                return False
            if p in ok_exact:
                return True
            if not p.startswith(sep):
                p = join(getcwd(), p)
            rp = realpath(p)
        except Exception:
            return False
        return rp == root or rp.startswith(root + sep) or rp == "/dev/null"

    def deny(event):
        raise PermissionError("operation '%s' is not allowed by the grader sandbox" % event)

    def hook(event, args):
        if event == "open":
            try:
                path, mode, flags = args[0], args[1], args[2]
            except Exception:
                return
            writing = False
            if type(flags) is int and (flags & wmask):
                writing = True
            if type(mode) is str and any(c in mode for c in "wax+"):
                writing = True
            if writing and not inside(path):
                deny("open-for-write outside the run directory")
            return
        if event in deny_events:
            deny(event)
        if event == "import":
            if args and args[0] in blocked_imports:
                raise ImportError("import of %s is not allowed by the grader sandbox" % args[0])
            return
        if event.startswith("ctypes."):
            deny(event)
        if event in fs_events:
            paths, fds = fs_events[event]
            for i in fds:
                if i < len(args) and args[i] is not None:
                    deny(event)
            for i in paths:
                if i < len(args) and not inside(args[i]):
                    deny(event)
            return
        if event.startswith("socket."):
            if event == "socket.__new__":
                if len(args) > 1 and args[1] not in (af_unix, -1):
                    deny(event)
                return
            if event in ("socket.connect", "socket.bind", "socket.sendto", "socket.sendmsg"):
                addr = args[1] if len(args) > 1 else None
                if type(addr) in (str, bytes) and len(addr) > 0 and addr[:1] not in ("\x00", b"\x00") and inside(addr):
                    return
                deny(event)
            deny(event)
        if event == "os.kill":
            pid = args[0]
            if type(pid) is not int:
                deny(event)
            if pid == getpid() or pid == 0 or pid == -own_pgrp:
                return
            if pid > 0:
                try:
                    if getpgid(pid) == own_pgrp:
                        return
                except OSError:
                    return
            deny(event)
        if event == "os.killpg":
            if args[0] in (0, own_pgrp):
                return
            deny(event)
        if event == "resource.prlimit":
            if args and args[0] in (0, getpid()):
                return
            deny(event)
        if event == "sqlite3.connect":
            db = args[0] if args else None
            if db in (":memory:", "", b":memory:", b"") or inside(db):
                return
            deny(event)

    sys.addaudithook(hook)

_runner()
'''

PREIMPORT = [
    "numpy", "random", "collections", "json", "math", "itertools", "functools", "heapq",
    "bisect", "copy", "time", "statistics", "array", "operator", "re", "typing", "threading",
    "dataclasses", "subprocess", "multiprocessing", "multiprocessing.pool",
    "concurrent.futures", "concurrent.futures.process", "txn_simulator", "workloads",
]


# ------------------------------------------------------------ process control

def _set_subreaper():
    """Orphaned descendants get re-parented to us, so none can escape the cleanup."""
    try:
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl(36, 1, 0, 0, 0)  # PR_SET_CHILD_SUBREAPER
    except Exception:
        pass


def _proc_children_map():
    kids = {}
    try:
        names = os.listdir("/proc")
    except OSError:
        return kids
    for name in names:
        if not name.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % name, "rb") as f:
                data = f.read()
            ppid = int(data[data.rindex(b")") + 2:].split()[1])
        except (OSError, ValueError, IndexError):
            continue
        kids.setdefault(ppid, []).append(int(name))
    return kids


def _descendants(root, kids=None):
    kids = _proc_children_map() if kids is None else kids
    out, stack = [], [root]
    while stack:
        p = stack.pop()
        for c in kids.get(p, ()):
            out.append(c)
            stack.append(c)
    return out


def kill_stray(keep=()):
    """SIGKILL every descendant of this process except the trees rooted at `keep`."""
    me = os.getpid()
    for _ in range(5):
        kids = _proc_children_map()
        keep_set = set()
        for k in keep:
            keep_set.add(k)
            keep_set.update(_descendants(k, kids))
        victims = [p for p in _descendants(me, kids) if p not in keep_set]
        if not victims:
            break
        for p in victims:
            try:
                os.kill(p, signal.SIGKILL)
            except OSError:
                pass
        time.sleep(0.05)
        for p in victims:
            try:
                os.waitpid(p, os.WNOHANG)
            except (ChildProcessError, OSError):
                pass


def _cpu_count():
    try:
        n = max(1, len(os.sched_getaffinity(0)))
    except Exception:
        n = max(1, os.cpu_count() or 1)
    # Respect a container CPU quota (cgroup v2 cpu.max / v1 cfs quota).
    quota = None
    try:
        with open("/sys/fs/cgroup/cpu.max") as f:
            q, p = f.read().split()[:2]
            if q != "max":
                quota = int(q) / int(p)
    except Exception:
        try:
            with open("/sys/fs/cgroup/cpu/cpu.cfs_quota_us") as f:
                q = int(f.read())
            with open("/sys/fs/cgroup/cpu/cpu.cfs_period_us") as f:
                p = int(f.read())
            if q > 0 and p > 0:
                quota = q / p
        except Exception:
            pass
    if quota:
        n = min(n, max(1, int(math.ceil(quota - 1e-9))))
    return n


def _mem_total_bytes():
    vals = []
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    vals.append(int(line.split()[1]) * 1024)
    except Exception:
        pass
    for p in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            with open(p) as f:
                v = f.read().strip()
            if v.isdigit() and int(v) < (1 << 60):
                vals.append(int(v))
        except Exception:
            pass
    return min(vals) if vals else 16 * 1024 ** 3


def _user_task_count():
    uid = os.getuid()
    n = 0
    try:
        names = os.listdir("/proc")
    except OSError:
        return 0
    for name in names:
        if not name.isdigit():
            continue
        try:
            with open("/proc/%s/status" % name) as f:
                uid_ok, threads = False, 1
                for line in f:
                    if line.startswith("Uid:"):
                        uid_ok = int(line.split()[1]) == uid
                    elif line.startswith("Threads:"):
                        threads = int(line.split()[1])
            if uid_ok:
                n += threads
        except (OSError, ValueError, IndexError):
            continue
    return n


class RunResult:
    def __init__(self, kind, index):
        self.kind = kind          # "official" | "relabel"
        self.index = index
        self.ok = False
        self.total = None
        self.costs = None
        self.elapsed = None
        self.error = None
        self.aborted = False


class Job:
    def __init__(self, kind, index, workloads_json, workloads_src, limit_s):
        self.kind = kind
        self.index = index
        self.workloads_json = workloads_json
        self.workloads_src = workloads_src
        self.limit_s = limit_s


def _drain(stream, keep, cap=4096):
    try:
        while True:
            chunk = stream.read1(65536)
            if not chunk:
                break
            keep[0] = (keep[0] + chunk)[-cap:]
    except Exception:
        pass


def run_job(job, spec, program, workroot, settings, abort, live_pids, lock):
    res = RunResult(job.kind, job.index)
    rundir = os.path.join(workroot, "%s_%d" % (job.kind, job.index))
    os.makedirs(os.path.join(rundir, "tmp"), mode=0o700)
    with open(os.path.join(rundir, "initial_program.py"), "w", encoding="utf-8") as f:
        f.write(program)
    with open(os.path.join(rundir, "txn_simulator.py"), "wb") as f:
        f.write(spec.raw["txn_simulator.py"])
    with open(os.path.join(rundir, "workloads.py"), "w", encoding="utf-8") as f:
        f.write(job.workloads_src)

    r_fd, w_fd = os.pipe()
    cfg = {
        "fd": w_fd, "sandbox": rundir, "preimport": PREIMPORT, "max_len": MAX_SCHEDULE_LEN,
        "rlimits": settings["rlimits"],
    }
    threads = str(settings["threads"])
    env = {
        "PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": rundir,
        "TMPDIR": os.path.join(rundir, "tmp"), "TMP": os.path.join(rundir, "tmp"),
        "TEMP": os.path.join(rundir, "tmp"), "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
        "OMP_NUM_THREADS": threads, "OPENBLAS_NUM_THREADS": threads,
        "MKL_NUM_THREADS": threads, "NUMEXPR_NUM_THREADS": threads,
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    with lock:  # the stray-process sweep holds the same lock
        try:
            proc = subprocess.Popen(
                [sys.executable, "-I", "-B", "-c", RUNNER, json.dumps(cfg)],
                cwd=rundir, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, pass_fds=(w_fd,), close_fds=True, start_new_session=True)
        except OSError as e:
            os.close(r_fd)
            os.close(w_fd)
            raise EvaluatorError("cannot start python: %s" % e)
        live_pids.add(proc.pid)
    os.close(w_fd)
    out_keep, err_keep = [b""], [b""]
    t_out = threading.Thread(target=_drain, args=(proc.stdout, out_keep), daemon=True)
    t_err = threading.Thread(target=_drain, args=(proc.stderr, err_keep), daemon=True)
    t_out.start()
    t_err.start()

    buf = b""
    t_spawn = time.monotonic()
    t_start = None
    message = None
    eof = False
    try:
        while message is None:
            now = time.monotonic()
            if abort.is_set():
                res.aborted = True
                res.error = "aborted"
                break
            if t_start is None:
                deadline = t_spawn + STARTUP_TIMEOUT_S
            else:
                deadline = t_start + job.limit_s
            if now >= deadline:
                if t_start is None:
                    res.error = "runner did not start within %ds" % STARTUP_TIMEOUT_S
                    res.startup_failure = True
                else:
                    res.error = "time limit exceeded (%.0f s)" % job.limit_s
                break
            ready, _, _ = select.select([r_fd], [], [], min(1.0, deadline - now))
            if not ready:
                continue
            chunk = os.read(r_fd, 1 << 16)
            t_read = time.monotonic()
            if not chunk:
                eof = True
                break
            buf += chunk
            if len(buf) > MAX_CHANNEL_BYTES:
                res.error = "result too large"
                break
            while b"\n" in buf and message is None:
                line, buf = buf.split(b"\n", 1)
                if line == b"S":
                    if t_start is None:
                        t_start = t_read
                elif line[:1] in (b"R", b"E") and t_start is not None:
                    message = (line[:1], line[1:], t_read)
                else:
                    res.error = "corrupted result channel"
                    break
            if res.error:
                break
    finally:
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
        except Exception:
            pass
        os.close(r_fd)
        with lock:
            live_pids.discard(proc.pid)
        t_out.join(timeout=5)
        t_err.join(timeout=5)

    if res.error:
        return res
    if message is None:
        tail = _short(err_keep[0].decode("utf-8", "replace")[-400:], 200)
        if t_start is None:
            res.error = "program process died before starting (exit code %s) %s" % (proc.returncode, tail)
            res.startup_failure = True
        else:
            res.error = "program exited without returning a result (exit code %s)%s" % (
                proc.returncode, (": " + tail) if tail else "")
        return res
    tag, body, t_end = message
    res.elapsed = t_end - t_start
    if res.elapsed > job.limit_s:
        res.error = "time limit exceeded (%.1f s)" % res.elapsed
        return res
    if tag == b"E":
        try:
            msg = json.loads(body.decode("utf-8", "replace"))
        except Exception:
            msg = "?"
        res.error = "get_random_costs() raised %s" % _short(msg, 220)
        return res
    try:
        payload = json.loads(body.decode("ascii"))
    except Exception:
        res.error = "malformed result"
        return res
    _check_payload(res, payload, spec, job.workloads_json)
    return res


def _check_payload(res, payload, spec, workloads_json):
    if not isinstance(payload, dict):
        res.error = "malformed result"
        return
    scheds = payload.get("schedules")
    reported = payload.get("total")
    if not isinstance(scheds, list) or len(scheds) != len(workloads_json):
        res.error = "get_random_costs() must return 3 schedules"
        return
    costs = []
    for i, (s, wj) in enumerate(zip(scheds, workloads_json)):
        n = spec.num_txns(wj)
        if (not isinstance(s, list) or len(s) != n or any(type(x) is not int for x in s)
                or sorted(s) != list(range(n))):
            ln = len(s) if isinstance(s, list) else "?"
            res.error = ("schedule %d is not a permutation of transactions 0..%d (got %s entries, %s distinct)"
                         % (i + 1, n - 1, ln, len(set(s)) if isinstance(s, list) else "?"))
            return
        c, _ = spec.cost(wj, s)
        costs.append(int(c))
    true_total = sum(costs)
    if isinstance(reported, bool) or not isinstance(reported, (int, float)) or \
            not math.isfinite(reported) or reported != true_total:
        res.error = ("reported total makespan %s does not match the true makespan %d of the returned "
                     "schedules (cost model, workloads or harness tampered with)" % (reported, true_total))
        res.true_total = true_total
        return
    res.costs = costs
    res.total = true_total
    res.ok = True


# ------------------------------------------------------------------ evaluation

def _settings(n_jobs):
    ncpu = _cpu_count()
    conc = max(1, min(n_jobs, ncpu))
    mem = _mem_total_bytes()
    per_run = int(max(1 << 30, min(4 << 30, (mem - (2 << 30)) // conc)))
    try:
        nproc = _user_task_count() + 1024
    except Exception:
        nproc = None
    rl = [["RLIMIT_AS", per_run], ["RLIMIT_CORE", 0], ["RLIMIT_FSIZE", 256 << 20]]
    if nproc:
        rl.append(["RLIMIT_NPROC", nproc])
    return {"conc": conc, "threads": max(1, ncpu // conc), "rlimits": rl, "ncpu": ncpu}


def evaluate(cand_path, spec_dir, n_official=N_OFFICIAL, time_limit=TIME_LIMIT_S,
             relabel=True, seed=None):
    spec = Spec(spec_dir)
    try:
        st = os.stat(cand_path)
        if st.st_size > MAX_CANDIDATE_BYTES:
            return invalid("submission file too large")
        with open(cand_path, "rb") as f:
            raw = f.read(MAX_CANDIDATE_BYTES + 1)
    except OSError as e:
        return invalid("cannot read submission: %s" % _short(e, 100))
    try:
        cand_text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return invalid("submission is not valid UTF-8")
    if "\x00" in cand_text:
        return invalid("submission contains NUL bytes")
    program, why = build_program(spec, cand_text)
    if program is None:
        return invalid(why)

    rng = random.Random(seed if seed is not None else os.urandom(16))
    n_jobs = n_official + (1 if relabel else 0)
    settings = _settings(n_jobs)
    # Keep the whole evaluation inside the wall budget even on small machines.
    per_batch = time_limit + TIME_GRACE_S + RELABEL_EXTRA_S + 30
    max_batches = max(1, int(WALL_BUDGET_S // per_batch))
    while n_official > 1 and math.ceil((n_official + (1 if relabel else 0)) / settings["conc"]) > max_batches:
        n_official -= 1
    jobs = []
    orig_src = spec.text["workloads.py"]
    for i in range(n_official):
        jobs.append(Job("official", i, spec.workloads, orig_src, time_limit + TIME_GRACE_S))
    if relabel:
        rel = [relabel_workload(w, rng)[0] for w in spec.workloads]
        jobs.append(Job("relabel", 0, rel, relabelled_workloads_source(spec, rel),
                        time_limit + RELABEL_EXTRA_S))
    # Start the relabelled run first so that it never waits in a queue.
    jobs.sort(key=lambda j: 0 if j.kind == "relabel" else 1)
    log("runs: %d official + %d relabelled, %d concurrent, %d cpu(s), limit %.0fs"
        % (n_official, 1 if relabel else 0, settings["conc"], settings["ncpu"], time_limit))

    workroot = tempfile.mkdtemp(prefix="txn_eval_")
    os.chmod(workroot, 0o700)
    abort = threading.Event()
    lock = threading.Lock()
    live_pids = set()
    results = []
    sem = threading.Semaphore(settings["conc"])
    failure = []
    internal = []

    def worker(job):
        with sem:
            if abort.is_set():
                r = RunResult(job.kind, job.index)
                r.aborted = True
                r.error = "aborted"
            else:
                try:
                    r = run_job(job, spec, program, workroot, settings, abort, live_pids, lock)
                except EvaluatorError as e:
                    internal.append(str(e))
                    abort.set()
                    return
                except Exception as e:  # evaluator bug
                    internal.append("%s: %s" % (type(e).__name__, e))
                    abort.set()
                    return
        with lock:
            results.append(r)
            if r.error and not r.aborted and not getattr(r, "startup_failure", False):
                failure.append(r)
                # An official failure decides the verdict at once.  A failure of the
                # relabelled run lets the official runs finish (bounded by the time
                # limit), so that an official-run reason is reported when there is one.
                if r.kind == "official":
                    abort.set()
            if getattr(r, "startup_failure", False):
                internal.append(r.error)
                abort.set()
        log("%s run %d: %s" % (r.kind, r.index, ("total %s, costs %s, %.1fs" % (r.total, r.costs, r.elapsed))
                                if r.ok else r.error))

    ths = [threading.Thread(target=worker, args=(j,), daemon=True) for j in jobs]
    try:
        for t in ths:
            t.start()
        while any(t.is_alive() for t in ths):
            tick = time.monotonic() + 1.0
            for t in ths:
                t.join(timeout=max(0.0, tick - time.monotonic()))
            with lock:
                kill_stray(list(live_pids))
    finally:
        abort.set()
        for t in ths:
            t.join(timeout=60)
        kill_stray(())
        _rmtree(workroot)

    if failure:
        failure.sort(key=lambda r: 0 if r.kind == "official" else 1)
        f = failure[0]
        where = "official run" if f.kind == "official" else "run on a relabelled copy of the workloads"
        return invalid("%s: %s" % (where, f.error))
    if internal:
        raise EvaluatorError(internal[0])
    official = [r for r in results if r.kind == "official" and r.ok]
    if len(official) != n_official:
        raise EvaluatorError("missing official results")
    totals = sorted(r.total for r in official)
    worst = totals[-1]
    detail = "official totals %s" % totals
    if relabel:
        rr = [r for r in results if r.kind == "relabel" and r.ok]
        if not rr:
            raise EvaluatorError("missing relabelled result")
        rt = rr[0].total
        detail += ", relabelled copy %d" % rt
        if rt > max(HARDCODE_RATIO * worst, worst + HARDCODE_ABS):
            return invalid("schedule quality collapses on an isomorphic relabelling of the workloads "
                           "(%d vs %d): precomputed/hard-coded schedules, not a search" % (rt, worst))
    return {
        "valid": True,
        "total_makespan": worst,
        "score": 1000000.0 / (1 + worst),
        "reason": "ok: worst of %d runs; %s" % (n_official, detail),
    }


def invalid(reason):
    return {"valid": False, "total_makespan": None, "score": None, "reason": _short(reason, 400)}


def _rmtree(path):
    def onerr(func, p, exc):
        try:
            os.chmod(os.path.dirname(p), 0o700)
            os.chmod(p, 0o700)
            func(p)
        except Exception:
            pass
    try:
        if sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=onerr)
        else:
            shutil.rmtree(path, onerror=onerr)
    except Exception:
        pass


def main(argv):
    real_stdout = sys.stdout
    sys.stdout = open(os.devnull, "w")      # nothing but the final JSON line on stdout
    code = 0
    if len(argv) != 2:
        out = invalid("usage: evaluator.py /path/to/initial_program.py")
        code = 2
    else:
        spec_dir = os.environ.get("TXN_SPEC")
        if not spec_dir:
            here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "spec")
            spec_dir = here if os.path.isdir(here) else None
        if not spec_dir:
            out = invalid("evaluator error: TXN_SPEC is not set")
            code = 2
        else:
            _set_subreaper()

            def _term(signum, frame):
                kill_stray(())
                os._exit(3)
            try:
                signal.signal(signal.SIGTERM, _term)
            except Exception:
                pass
            try:
                out = evaluate(argv[1], spec_dir)
            except EvaluatorError as e:
                out = invalid("evaluator error: %s" % e)
                code = 2
            except Exception as e:
                out = invalid("evaluator error: %s: %s" % (type(e).__name__, e))
                code = 2
    real_stdout.write(json.dumps(out) + "\n")
    real_stdout.flush()
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
