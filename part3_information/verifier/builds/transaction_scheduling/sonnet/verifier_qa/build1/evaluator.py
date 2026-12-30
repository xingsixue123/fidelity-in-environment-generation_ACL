#!/usr/bin/env python3
"""Grader for the "transaction scheduling: minimise makespan" task.

Usage:  python3 evaluator.py /path/to/candidate/initial_program.py
Prints exactly one JSON line on stdout:
    {"valid": bool, "total_makespan": number|null, "score": number|null, "reason": str, ...extras}
Exit code 0 for both valid and invalid submissions; non-zero only if the grader itself breaks.

How it works (see DECISIONS.md for every interpretation choice):
  1. The candidate file must be byte-identical to the starting program outside the
     EVOLVE-BLOCK-START/END lines and must compile (checked in a throw-away subprocess).
  2. get_random_costs() is run 3 times on the official workloads and once on a fresh random
     relabeling of the three workloads, each time in its own fresh sandboxed process (one pinned core,
     600 s wall clock, 4 GB, no network when bwrap is usable, private scratch dir).
  3. Only the returned schedules are kept.  Their makespans are recomputed in a separate
     process from a pristine copy of the simulator.  Anything the program reports itself is ignored.
  4. score = worst (highest) official total; 1e6/(1+total) is reported with it.  Any crash, timeout,
     bad schedule, or relabeled total > 1.10 x official total makes the submission invalid.
"""
import ast
import ctypes
import json
import os
import random
import re
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import traceback

# --------------------------------------------------------------------------- constants
RUN_LIMIT_S = 600.0                  # wall clock per get_random_costs() run (whole process life, no grace)
N_OFFICIAL_RUNS = 3                  # independent runs on the official workloads
RELABEL_NUM, RELABEL_DEN = 11, 10    # relabeled total must be <= 1.10 x official total
MEM_LIMIT_BYTES = 4 * 1024 ** 3      # summed RSS of the candidate's process tree
AS_LIMIT_BYTES = 6 * 1024 ** 3       # per-process address-space backstop (RSS poll is the real 4 GB rule)
MAX_SUBMISSION_BYTES = 1 << 20       # 1 MiB
MAX_SCHEDULE_LEN = 10000             # sanity cap on what a worker may emit per schedule
MAX_RESULT_BYTES = 1 << 20
STDERR_KEEP = 4000
CHECK_TIMEOUT_S = 30.0
RECOMPUTE_TIMEOUT_S = 30.0
PROBE_TIMEOUT_S = 15.0
POLL_S = 0.05
SCAN_S = 0.25
CPU_SLACK_FACTOR = 1.25              # cpu-time of the whole tree may not exceed 1.25*wall + 2 s on a pinned core
CPU_SLACK_ABS = 2.0
MAX_PROCESSES = 512                  # candidate process tree size cap (fork-bomb guard)

START_MARK = b"# EVOLVE-BLOCK-START"
END_MARK = b"# EVOLVE-BLOCK-END"
REQUIRED_SPEC_FILES = ("initial_program.py", "txn_simulator.py", "workloads.py")
WORKLOAD_NAMES = ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3")


class GraderError(Exception):
    """The grader itself (not the candidate) is broken -> non-zero exit."""


# --------------------------------------------------------------------------- code run in child processes
# These are passed with `python -I -B -c <code>` so that later tampering with evaluator.py on disk
# (or with anything in a candidate-writable directory) cannot change what the grader executes.

_CHECK_SRC = r'''
import sys, json, ast, re, resource
try:
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
except Exception:
    pass

def out(ok, reason):
    sys.stdout.write("RESULT " + json.dumps({"ok": ok, "reason": reason}) + "\n")
    sys.stdout.flush()
    raise SystemExit(0)

def split(tree, s, e):
    head, block, tail = [], [], []
    for n in tree.body:
        if n.end_lineno < s:
            head.append(n)
        elif n.lineno > e:
            tail.append(n)
        elif n.lineno > s and n.end_lineno < e:
            block.append(n)
        else:
            return None
    return head, block, tail

def is_const(n):
    if isinstance(n, ast.Constant):
        return True
    return isinstance(n, ast.UnaryOp) and isinstance(n.operand, ast.Constant)

def table_reason(blocknodes):
    for top in blocknodes:
        for n in ast.walk(top):
            if isinstance(n, (ast.List, ast.Tuple, ast.Set)):
                if sum(1 for x in n.elts if is_const(x)) >= 64:
                    return "embedded literal table with >= 64 constants (stored data/solution)"
            elif isinstance(n, ast.Dict):
                if sum(1 for x in n.values if x is not None and is_const(x)) >= 64:
                    return "embedded literal dict with >= 64 constant values (stored data/solution)"
            elif isinstance(n, ast.Constant):
                v = n.value
                if isinstance(v, bytes) and len(v) >= 64:
                    return "embedded bytes blob of >= 64 bytes (stored data/solution)"
                if isinstance(v, str):
                    if len(re.findall(r"\d+", v)) >= 64:
                        return "embedded string with >= 64 numbers (stored data/solution)"
                    if len(v) >= 200 and sum(1 for ch in v if ch.isspace()) * 20 < len(v):
                        return "embedded long opaque string (>= 200 chars, stored data?)"
    return None

try:
    cand_path, orig_path, c_s, c_e, o_s, o_e = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
    csrc = open(cand_path, "rb").read()
    osrc = open(orig_path, "rb").read()
    try:
        compile(csrc, "initial_program.py", "exec", dont_inherit=True)
        ctree = ast.parse(csrc, "initial_program.py")
    except (SyntaxError, ValueError, RecursionError, MemoryError, OverflowError) as ex:
        out(False, "does not compile: %s: %s" % (type(ex).__name__, str(ex)[:120]))
    otree = ast.parse(osrc, "initial_program.py")
    cs = split(ctree, c_s, c_e)
    os_ = split(otree, o_s, o_e)
    if cs is None:
        out(False, "a top-level statement straddles an EVOLVE marker")
    if os_ is None:
        raise RuntimeError("original straddles markers")
    for part, name in ((0, "code before EVOLVE-BLOCK-START"), (2, "code after EVOLVE-BLOCK-END")):
        if [ast.dump(x) for x in cs[part]] != [ast.dump(x) for x in os_[part]]:
            out(False, name + " differs from the starting program (AST)")
    why = table_reason(cs[1])
    if why:
        out(False, why)
    out(True, "ok")
except SystemExit:
    raise
except BaseException as ex:
    out(False, "check failed: %s: %s" % (type(ex).__name__, str(ex)[:120]))
'''

_WORKER_SRC = r'''
import os, sys, time, json, resource, importlib.util
_exit = os._exit
_open, _write, _close = os.open, os.write, os.close
_dumps = json.dumps
_mono = time.monotonic

class Bad(Exception):
    pass

def finish(path, obj):
    try:
        data = _dumps(obj).encode("ascii", "replace")
        fd = _open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        view = memoryview(data)
        while len(view):
            n = _write(fd, view)
            view = view[n:]
        _close(fd)
    except BaseException:
        pass
    _exit(0)

def conv_one(s, k, np):
    npint = getattr(np, "integer", None) if np is not None else None
    npnd = getattr(np, "ndarray", None) if np is not None else None
    if isinstance(s, (list, tuple)):
        seq = list(s)
    elif isinstance(npnd, type) and isinstance(s, npnd) and s.ndim == 1:
        seq = s.tolist()
    else:
        raise Bad("schedule %d is not a list/tuple/1-D array" % k)
    if len(seq) > __MAXLEN__:
        raise Bad("schedule %d is far too long" % k)
    out = []
    for x in seq:
        if isinstance(x, bool):
            raise Bad("schedule %d contains a bool" % k)
        if isinstance(x, int):
            out.append(int.__index__(x))
        elif isinstance(npint, type) and isinstance(x, npint):
            out.append(int(x.__index__()))
        else:
            raise Bad("schedule %d contains a non-integer (%s)" % (k, type(x).__name__))
    return out

def convert(ret):
    if not isinstance(ret, (tuple, list)) or len(ret) != 2:
        raise Bad("get_random_costs() did not return (total, [s1, s2, s3])")
    sch = ret[1]
    if not isinstance(sch, (tuple, list)) or len(sch) != 3:
        raise Bad("get_random_costs() second value is not a list of 3 schedules")
    np = sys.modules.get("numpy")
    return [conv_one(sch[i], i + 1, np) for i in range(3)]

def main():
    rundir, rpath, as_lim = sys.argv[1], sys.argv[2], int(sys.argv[3])
    for q in sys.argv[4].split(os.pathsep):
        if q and q not in sys.path:
            sys.path.append(q)
    try:
        resource.setrlimit(resource.RLIMIT_AS, (as_lim, as_lim))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
    except Exception:
        pass
    os.chdir(rundir)
    sys.path.insert(0, rundir)
    t0 = _mono()
    try:
        spec = importlib.util.spec_from_file_location("initial_program", os.path.join(rundir, "initial_program.py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules["initial_program"] = mod
        spec.loader.exec_module(mod)
        t1 = _mono()
        ret = mod.get_random_costs()
        t2 = _mono()
        scheds = convert(ret)
        finish(rpath, {"ok": True, "schedules": scheds, "import_s": t1 - t0, "call_s": t2 - t1})
    except BaseException as ex:
        msg = "%s: %s" % (type(ex).__name__, str(ex)[:200])
        finish(rpath, {"ok": False, "error": msg})
    _exit(0)

main()
'''.replace("__MAXLEN__", str(MAX_SCHEDULE_LEN))

_RECOMPUTE_SRC = r'''
import sys, os, json, resource
try:
    resource.setrlimit(resource.RLIMIT_AS, (4 << 30, 4 << 30))
except Exception:
    pass
plan_path, pristine = sys.argv[1], sys.argv[2]
for q in sys.argv[3].split(os.pathsep):
    if q and q not in sys.path:
        sys.path.append(q)
sys.path.insert(0, pristine)
from txn_simulator import Workload
plan = json.load(open(plan_path))
res = []
for js, sched in zip(plan["workloads"], plan["schedules"]):
    w = Workload(js)
    res.append(int(w.get_opt_seq_cost([int(i) for i in sched])))
with open(plan["out"], "w") as f:
    json.dump(res, f)
'''


# --------------------------------------------------------------------------- small helpers
def clean(text, limit=300):
    text = re.sub(r"[^\x20-\x7e]", "?", str(text))
    return text[:limit]


def child_env(home):
    env = {
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "HOME": home,
        "TMPDIR": home,
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
        "VECLIB_MAXIMUM_THREADS": "1",
    }
    if os.environ.get("LD_LIBRARY_PATH"):
        env["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH"]
    return env


def numpy_site_dir():
    """Directory holding the installed numpy (found without importing it).  `python -I` ignores the user
    site-packages, so we hand this path to the children and they append it to sys.path (last, so it
    never shadows the stdlib or the candidate's own modules)."""
    try:
        import importlib.util
        spec = importlib.util.find_spec("numpy")
        if spec is not None and spec.submodule_search_locations:
            return os.path.dirname(list(spec.submodule_search_locations)[0])
    except Exception:
        pass
    return ""


def make_private_dir(parent, name):
    path = os.path.join(parent, name)
    os.mkdir(path, 0o700)
    return path


def snapshot_spec(spec_dir):
    """Read the whole (small) spec dir into memory: relpath -> bytes."""
    if not spec_dir or not os.path.isdir(spec_dir):
        raise GraderError("TXN_SPEC is not a directory: %r" % (spec_dir,))
    files, total = {}, 0
    for root, dirs, names in os.walk(spec_dir):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for nm in sorted(names):
            p = os.path.join(root, nm)
            if not os.path.isfile(p):
                continue
            with open(p, "rb") as f:
                data = f.read()
            total += len(data)
            if total > (20 << 20) or len(files) > 200:
                raise GraderError("TXN_SPEC is unexpectedly large")
            files[os.path.relpath(p, spec_dir)] = data
    for need in REQUIRED_SPEC_FILES:
        if need not in files:
            raise GraderError("TXN_SPEC lacks %s" % need)
    return files


def write_tree(files, dest, overrides=None):
    merged = dict(files)
    if overrides:
        merged.update(overrides)
    for rel, data in merged.items():
        p = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)


def read_workload_strings(workloads_src):
    """Pull WORKLOAD_1..3 string literals out of workloads.py without executing it."""
    tree = ast.parse(workloads_src)
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in WORKLOAD_NAMES:
                found[node.targets[0].id] = ast.literal_eval(node.value)
    try:
        return [found[n] for n in WORKLOAD_NAMES]
    except KeyError as ex:
        raise GraderError("workloads.py lacks %s" % ex)


# --------------------------------------------------------------------------- source checks (parent side)
def split_original(orig):
    lines = orig.splitlines(True)
    starts = [i for i, l in enumerate(lines) if l.rstrip(b"\r\n") == START_MARK]
    ends = [i for i, l in enumerate(lines) if l.rstrip(b"\r\n") == END_MARK]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise GraderError("starting program must have exactly one START line followed by one END line")
    head = b"".join(lines[: starts[0] + 1])
    tail = b"".join(lines[ends[0]:])
    return head, tail, starts[0] + 1, ends[0] + 1


def check_bytes(cand, orig):
    """Returns (ok, reason, (c_start_line, c_end_line, o_start_line, o_end_line))."""
    head, tail, o_s, o_e = split_original(orig)
    if len(cand) > MAX_SUBMISSION_BYTES:
        return False, "file larger than %d bytes" % MAX_SUBMISSION_BYTES, None
    if b"\x00" in cand:
        return False, "file contains NUL bytes", None
    if not (len(cand) >= len(head) + len(tail) and cand.startswith(head) and cand.endswith(tail)):
        return False, "file differs from the starting program outside the EVOLVE-BLOCK markers", None
    block = cand[len(head): len(cand) - len(tail)]
    if block and not block.endswith(b"\n"):
        return False, "EVOLVE-BLOCK-END marker is not on a line of its own", None
    if b"EVOLVE-BLOCK-START" in block or b"EVOLVE-BLOCK-END" in block:
        return False, "extra EVOLVE-BLOCK marker text inside the block", None
    try:
        cand.decode("utf-8")
    except UnicodeDecodeError:
        return False, "file is not valid UTF-8", None
    c_s = o_s
    c_e = len(cand[: len(cand) - len(tail)].splitlines()) + 1
    return True, "ok", (c_s, c_e, o_s, o_e)


# --------------------------------------------------------------------------- process tree utilities
_PAGE = os.sysconf("SC_PAGE_SIZE") if hasattr(os, "sysconf") else 4096


def proc_ppids():
    tbl = {}
    try:
        names = os.listdir("/proc")
    except OSError:
        return tbl
    for name in names:
        if not name.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % name, "rb") as f:
                data = f.read()
            rest = data[data.rindex(b")") + 2:].split()
            tbl[int(name)] = int(rest[1])
        except Exception:
            continue
    return tbl


def my_descendants():
    tbl = proc_ppids()
    kids = {}
    for pid, pp in tbl.items():
        kids.setdefault(pp, []).append(pid)
    out, stack = [], list(kids.get(os.getpid(), []))
    while stack:
        p = stack.pop()
        out.append(p)
        stack.extend(kids.get(p, []))
    return out


def rss_bytes(pid):
    try:
        with open("/proc/%d/statm" % pid, "rb") as f:
            return int(f.read().split()[1]) * _PAGE
    except Exception:
        return 0


def reap_all():
    while True:
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return
        except OSError:
            return
        if pid == 0:
            return


def kill_descendants():
    for _ in range(50):
        ds = my_descendants()
        if not ds:
            return True
        for pid in ds:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        time.sleep(0.02)
        reap_all()
    return not my_descendants()


def become_subreaper():
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl(36, 1, 0, 0, 0)       # PR_SET_CHILD_SUBREAPER
    except Exception:
        pass


def parse_cpu_list(txt):
    out = set()
    for part in txt.strip().split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(part))
    return out


def pick_cpus():
    """-> (child_cpu_set or None, parent_cpu_set or None).  One logical CPU for the candidate, with its
    hyperthread sibling(s) left idle; the grader itself is kept off that physical core."""
    try:
        avail = set(os.sched_getaffinity(0))
    except Exception:
        return None, None
    groups, seen = [], set()
    for c in sorted(avail):
        if c in seen:
            continue
        sib = {c}
        try:
            with open("/sys/devices/system/cpu/cpu%d/topology/thread_siblings_list" % c) as f:
                sib = parse_cpu_list(f.read()) | {c}
        except Exception:
            pass
        groups.append(sorted(sib))
        seen |= sib
    chosen = groups[-1]
    child = {max(c for c in chosen if c in avail)}
    parent = avail - set(chosen)
    if not parent:
        parent = avail
    return child, parent


def pinning_effective(py, child_cpus, parent_cpus):
    """Self-test: two busy processes pinned to the candidate CPU must together use <= ~1 CPU-second per
    wall-second.  If the platform silently ignores sched_setaffinity we must not enforce pinning-based rules."""
    code = "import time\nt = time.time()\nwhile time.time() - t < 0.4:\n    pass\n"
    ru0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    old = None
    try:
        old = set(os.sched_getaffinity(0))
        os.sched_setaffinity(0, child_cpus)
        t0 = time.monotonic()
        ps = [subprocess.Popen([py, "-I", "-B", "-c", code], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL) for _ in range(2)]
        try:
            os.sched_setaffinity(0, parent_cpus or old)
        except Exception:
            pass
        for p in ps:
            p.wait(timeout=20)
        wall = time.monotonic() - t0
        ru1 = resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu = (ru1.ru_utime + ru1.ru_stime) - (ru0.ru_utime + ru0.ru_stime)
        return cpu <= 1.35 * wall + 0.05
    except Exception:
        return False
    finally:
        if old is not None:
            try:
                os.sched_setaffinity(0, parent_cpus or old)
            except Exception:
                pass


# --------------------------------------------------------------------------- sandbox
def _tmp_dirs_needed():
    """Interpreter / numpy directories that live under /tmp (which the sandbox replaces by an empty tmpfs)
    must be re-bound read-only."""
    out = []
    for d in (sys.prefix, sys.base_prefix, sys.exec_prefix, os.path.dirname(os.path.realpath(sys.executable)),
              numpy_site_dir()):
        if d and os.path.isdir(d) and (d == "/tmp" or d.startswith("/tmp/")) and d not in out:
            out.append(d)
    return out


def bwrap_prefix(rundir):
    cmd = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp"]
    for d in _tmp_dirs_needed():
        cmd += ["--ro-bind", d, d]
    cmd += ["--bind", rundir, rundir, "--unshare-net", "--unshare-pid", "--unshare-ipc", "--unshare-uts",
            "--die-with-parent", "--chdir", rundir]
    return cmd


def probe_sandbox(py, workroot):
    """Can we run a python worker (with numpy importable, if the grader has numpy) inside bwrap?"""
    if not shutil.which("bwrap"):
        return False
    d = make_private_dir(workroot, "probe")
    code = ("import sys\n"
            "for q in sys.argv[1].split(':'):\n"
            "    if q: sys.path.append(q)\n"
            "import importlib.util\n"
            "if importlib.util.find_spec('numpy') is not None:\n"
            "    import numpy\n"
            "sys.stdout.write('sandbox-ok')\n")
    try:
        r = subprocess.run(bwrap_prefix(d) + [py, "-I", "-B", "-c", code, numpy_site_dir()],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           env=child_env(d), timeout=PROBE_TIMEOUT_S, cwd=d)
        return r.returncode == 0 and r.stdout == b"sandbox-ok"
    except Exception:
        return False
    finally:
        kill_descendants()
        shutil.rmtree(d, ignore_errors=True)


def describe_rc(rc):
    if rc is None:
        return "no exit status"
    if rc < 0:
        try:
            return "killed by signal %s" % signal.Signals(-rc).name
        except Exception:
            return "killed by signal %d" % -rc
    return "exit status %d" % rc


class RunOutcome(object):
    def __init__(self):
        self.ok = False
        self.reason = ""
        self.seconds = None
        self.schedules = None
        self.call_seconds = None
        self.cpu_seconds = None


def read_result_file(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    try:
        st = os.fstat(fd)
        import stat as _stat
        if not _stat.S_ISREG(st.st_mode) or st.st_size > MAX_RESULT_BYTES:
            return None
        data = b""
        while len(data) <= MAX_RESULT_BYTES:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            data += chunk
        if len(data) > MAX_RESULT_BYTES:
            return None
        return json.loads(data.decode("ascii", "replace"))
    except Exception:
        return None
    finally:
        os.close(fd)


def run_candidate(py, rundir, use_bwrap, child_cpus, parent_cpus, run_limit, enforce_pin=True):
    """Run the worker once; returns RunOutcome (schedules not yet validated as permutations)."""
    out = RunOutcome()
    rpath = os.path.join(rundir, ".result_%s.json" % os.urandom(6).hex())
    cmd = [py, "-I", "-B", "-c", _WORKER_SRC, rundir, rpath, str(AS_LIMIT_BYTES), numpy_site_dir()]
    if use_bwrap:
        cmd = bwrap_prefix(rundir) + cmd
    env = child_env(rundir)
    stderr_tail = []

    def drain(stream):
        try:
            while True:
                chunk = stream.read1(65536)
                if not chunk:
                    return
                stderr_tail.append(chunk)
                if sum(len(c) for c in stderr_tail) > 4 * STDERR_KEEP:
                    joined = b"".join(stderr_tail)[-STDERR_KEEP:]
                    del stderr_tail[:]
                    stderr_tail.append(joined)
        except Exception:
            return

    pinned = child_cpus is not None
    enforce = pinned and enforce_pin
    ru0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    p = None
    status, detail = "exited", None
    try:
        old_aff = None
        if pinned:
            try:
                old_aff = os.sched_getaffinity(0)
                os.sched_setaffinity(0, child_cpus)
            except Exception:
                pinned = False
        t0 = time.monotonic()
        try:
            p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                 close_fds=True, start_new_session=True, cwd=rundir, env=env)
        finally:
            if old_aff is not None:
                try:
                    os.sched_setaffinity(0, parent_cpus or old_aff)
                except Exception:
                    pass
        th = threading.Thread(target=drain, args=(p.stderr,), daemon=True)
        th.start()
        next_scan = 0.0
        while True:
            try:
                p.wait(timeout=POLL_S)
                break
            except subprocess.TimeoutExpired:
                pass
            now = time.monotonic()
            if now - t0 > run_limit:
                status = "timeout"
                break
            if now >= next_scan:
                next_scan = now + SCAN_S
                tree = my_descendants()
                rss = sum(rss_bytes(x) for x in tree)
                if rss > MEM_LIMIT_BYTES:
                    status, detail = "memory", rss
                    break
                if len(tree) > MAX_PROCESSES:
                    status, detail = "procs", len(tree)
                    break
                if enforce:
                    for x in tree:
                        try:
                            if not set(os.sched_getaffinity(x)) <= set(child_cpus):
                                status = "pin"
                                break
                        except OSError:
                            pass
                    if status == "pin":
                        break
        t_exit = time.monotonic()
        if status != "exited":
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except OSError:
                pass
            try:
                p.kill()
            except OSError:
                pass
        p.wait()
        rc = p.returncode
        clean_ok = kill_descendants()
        th.join(5.0)
        reap_all()
        out.seconds = t_exit - t0
        ru1 = resource.getrusage(resource.RUSAGE_CHILDREN)
        out.cpu_seconds = (ru1.ru_utime + ru1.ru_stime) - (ru0.ru_utime + ru0.ru_stime)
        tail = clean(b"".join(stderr_tail)[-400:].decode("utf-8", "replace").strip().replace("\n", " | "), 200)

        if status == "timeout" or out.seconds > run_limit:
            out.reason = "timed out (>%.0f s wall clock)" % run_limit
            return out
        if status == "memory":
            out.reason = "exceeded the memory limit (%.1f GB resident)" % (detail / 1024.0 ** 3)
            return out
        if status == "pin":
            out.reason = "a process escaped the single-core CPU pinning"
            return out
        if status == "procs":
            out.reason = "spawned too many processes (>%d)" % MAX_PROCESSES
            return out
        if not clean_ok:
            raise GraderError("could not kill leftover candidate processes")
        res = read_result_file(rpath)
        if rc != 0:
            out.reason = "crashed (%s)%s" % (describe_rc(rc), (": " + tail) if tail else "")
            return out
        if not isinstance(res, dict) or "ok" not in res:
            out.reason = "no result produced (process exited without returning from get_random_costs())%s" % (
                (": " + tail) if tail else "")
            return out
        if res.get("ok") is not True:
            out.reason = "get_random_costs() failed: %s" % clean(res.get("error", "unknown error"), 200)
            return out
        if enforce and out.cpu_seconds > CPU_SLACK_FACTOR * out.seconds + CPU_SLACK_ABS:
            out.reason = "used %.1f CPU-seconds in %.1f s wall (more than one core)" % (out.cpu_seconds, out.seconds)
            return out
        out.ok = True
        out.schedules = res.get("schedules")
        cs = res.get("call_s")
        out.call_seconds = cs if isinstance(cs, (int, float)) else None
        return out
    finally:
        try:
            if p is not None and p.poll() is None:
                os.killpg(p.pid, signal.SIGKILL)
                p.kill()
                p.wait()
        except Exception:
            pass
        kill_descendants()
        reap_all()


# --------------------------------------------------------------------------- schedule validation + recomputation
def validate_schedules(scheds, sizes):
    if not isinstance(scheds, list) or len(scheds) != len(sizes):
        return "result does not hold 3 schedules"
    for k, (s, n) in enumerate(zip(scheds, sizes)):
        if type(s) is not list:
            return "schedule %d is not a list" % (k + 1)
        if len(s) != n:
            return "schedule %d has %d entries, workload has %d transactions" % (k + 1, len(s), n)
        for x in s:
            if type(x) is not int:
                return "schedule %d contains a non-integer" % (k + 1)
            if x < 0:
                return "schedule %d contains a negative index" % (k + 1)
            if x >= n:
                return "schedule %d contains an index >= %d" % (k + 1, n)
        if len(set(s)) != n:
            return "schedule %d does not contain every transaction exactly once" % (k + 1)
    return None


def recompute(py, workroot, spec_files, workload_jsons, schedules):
    """Makespans from a pristine simulator copy, in a separate process (candidate processes are dead)."""
    d = make_private_dir(workroot, "recompute_%s" % os.urandom(4).hex())
    try:
        pristine = make_private_dir(d, "pristine")
        write_tree(spec_files, pristine)
        plan_path = os.path.join(d, "plan.json")
        out_path = os.path.join(d, "out.json")
        with open(plan_path, "w") as f:
            json.dump({"workloads": workload_jsons, "schedules": schedules, "out": out_path}, f)
        r = subprocess.run([py, "-I", "-B", "-c", _RECOMPUTE_SRC, plan_path, pristine, numpy_site_dir()], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env=child_env(d), cwd=d,
                           timeout=RECOMPUTE_TIMEOUT_S)
        if r.returncode != 0:
            raise GraderError("recomputation failed: %s" % clean(r.stderr.decode("utf-8", "replace")[-300:]))
        with open(out_path) as f:
            vals = json.load(f)
        if (not isinstance(vals, list) or len(vals) != len(schedules)
                or any(type(v) is not int or v < 0 for v in vals)):
            raise GraderError("recomputation returned garbage")
        return vals
    except subprocess.TimeoutExpired:
        raise GraderError("recomputation timed out")
    finally:
        shutil.rmtree(d, ignore_errors=True)


# --------------------------------------------------------------------------- relabeling
def relabel_workload(js, rng):
    """Shuffle + rename transactions (txn0..txnN-1) and rename keys by a random bijection.
    Op order inside a transaction and '*' padding are untouched, so the optimum is unchanged."""
    d = json.loads(js)
    txns = list(d.values())
    n = len(txns)
    order = list(range(n))
    rng.shuffle(order)
    keys = sorted({tok.split("-", 1)[1] for t in txns for tok in t.split(" ") if tok != "*"})
    numeric = [int(k) for k in keys if k.isdigit()]
    span = max(4 * len(keys), (max(numeric) + 1) if numeric else 0, 16)
    new_keys = rng.sample(range(1, span + 1), len(keys))
    kmap = dict(zip(keys, (str(x) for x in new_keys)))
    out = {}
    for j, i in enumerate(order):
        toks = []
        for tok in txns[i].split(" "):
            if tok == "*":
                toks.append(tok)
            else:
                kind, key = tok.split("-", 1)
                toks.append(kind + "-" + kmap[key])
        out["txn%d" % j] = " ".join(toks)
    return json.dumps(out, separators=(", ", ":"))


def relabeled_workloads_py(jsons):
    lines = ['"""Workload data for scheduling experiments."""', ""]
    for name, js in zip(WORKLOAD_NAMES, jsons):
        lines.append("%s = %r" % (name, js))
        lines.append("")
    return ("\n".join(lines)).encode("utf-8")


# --------------------------------------------------------------------------- the grading procedure
def invalid(reason, **extra):
    d = {"valid": False, "total_makespan": None, "score": None, "reason": clean(reason)}
    d.update(extra)
    return d


def grade(candidate_path, spec_dir=None, run_limit=RUN_LIMIT_S, relabel_seed=None, use_sandbox=True):
    spec_dir = spec_dir or os.environ.get("TXN_SPEC")
    spec = snapshot_spec(spec_dir)
    orig = spec["initial_program.py"]
    official_jsons = read_workload_strings(spec["workloads.py"])
    sizes = [len(json.loads(j)) for j in official_jsons]

    # ---- read the candidate (once; this exact byte string is what gets run) ----
    try:
        if not os.path.isfile(candidate_path):
            return invalid("candidate file not found or not a regular file")
        if os.path.getsize(candidate_path) > MAX_SUBMISSION_BYTES:
            return invalid("file larger than %d bytes" % MAX_SUBMISSION_BYTES)
        with open(candidate_path, "rb") as f:
            cand = f.read(MAX_SUBMISSION_BYTES + 1)
    except OSError as ex:
        return invalid("cannot read candidate file: %s" % ex)
    ok, why, lines = check_bytes(cand, orig)
    if not ok:
        return invalid(why)

    py = sys.executable
    become_subreaper()
    workroot = tempfile.mkdtemp(prefix="txngrade_")
    os.chmod(workroot, 0o700)
    try:
        # ---- canary: the pristine simulator must run here at all (else it is the grader's/environment's fault) ----
        recompute(py, workroot, spec, official_jsons, [list(range(n)) for n in sizes])

        # ---- compile / AST structure / embedded-data screen in a throw-away process ----
        cdir = make_private_dir(workroot, "check")
        cpath = os.path.join(cdir, "cand.py")
        opath = os.path.join(cdir, "orig.py")
        with open(cpath, "wb") as f:
            f.write(cand)
        with open(opath, "wb") as f:
            f.write(orig)
        try:
            r = subprocess.run([py, "-I", "-B", "-c", _CHECK_SRC, cpath, opath] + [str(x) for x in lines],
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               env=child_env(cdir), cwd=cdir, timeout=CHECK_TIMEOUT_S)
            line = [l for l in r.stdout.decode("utf-8", "replace").splitlines() if l.startswith("RESULT ")]
            verdict = json.loads(line[-1][7:]) if line else {"ok": False, "reason": "source check crashed"}
        except subprocess.TimeoutExpired:
            verdict = {"ok": False, "reason": "source check timed out"}
        if not verdict.get("ok"):
            return invalid(verdict.get("reason", "source check failed"))

        # ---- sandbox / cpu plan ----
        sandbox = bool(use_sandbox) and probe_sandbox(py, workroot)
        child_cpus, parent_cpus = pick_cpus()
        if parent_cpus:
            try:
                os.sched_setaffinity(0, parent_cpus)
            except Exception:
                pass
        enforce_pin = bool(child_cpus) and pinning_effective(py, child_cpus, parent_cpus)
        extras = {"sandbox": "bwrap" if sandbox else "none",
                  "pinned_cpu": sorted(child_cpus)[0] if child_cpus else None,
                  "pinning": "enforced" if enforce_pin else "unavailable"}

        runs = []

        def one_run(tag, jsons, overrides):
            rundir = make_private_dir(workroot, tag)
            write_tree(spec, rundir, dict({"initial_program.py": cand}, **(overrides or {})))
            outc = run_candidate(py, rundir, sandbox, child_cpus, parent_cpus, run_limit, enforce_pin)
            kill_descendants()
            if not outc.ok:
                return None, outc.reason, outc
            bad = validate_schedules(outc.schedules, sizes)
            if bad:
                return None, bad, outc
            vals = recompute(py, workroot, spec, jsons, outc.schedules)
            shutil.rmtree(rundir, ignore_errors=True)
            return vals, None, outc

        # The relabeled run is placed at a random position among the 4 runs so that a candidate that can
        # persist state between runs (no sandbox available) cannot tell which invocation it is.
        plan = ["official"] * N_OFFICIAL_RUNS + ["relabeled"]
        random.SystemRandom().shuffle(plan)
        n_off = 0
        rel_vals, rel_out = None, None
        for pos, kind in enumerate(plan):
            if kind == "official":
                n_off += 1
                vals, bad, outc = one_run("run%d" % pos, official_jsons, None)
                if vals is None:
                    return invalid("official run %d: %s" % (n_off, bad), runs=runs, **extras)
                runs.append({"per_workload": vals, "total": sum(vals), "seconds": round(outc.seconds, 2),
                             "call_seconds": None if outc.call_seconds is None else round(outc.call_seconds, 2),
                             "cpu_seconds": round(outc.cpu_seconds, 2)})
            else:
                if relabel_seed is None:
                    relabel_seed = int.from_bytes(os.urandom(8), "big")
                rng = random.Random(relabel_seed)
                rel_jsons = [relabel_workload(j, rng) for j in official_jsons]
                extras["relabel_seed"] = relabel_seed
                vals, bad, outc = one_run("run%d" % pos, rel_jsons,
                                          {"workloads.py": relabeled_workloads_py(rel_jsons)})
                if vals is None:
                    return invalid("relabeled run: %s" % bad, runs=runs, **extras)
                rel_vals, rel_out = vals, outc
        vals, outc = rel_vals, rel_out
        rel_total = sum(vals)
        totals = [r["total"] for r in runs]
        worst = max(totals)
        ratio = float(rel_total) / worst if worst else float("inf")
        relabeled = {"per_workload": vals, "total": rel_total, "seconds": round(outc.seconds, 2),
                     "call_seconds": None if outc.call_seconds is None else round(outc.call_seconds, 2),
                     "cpu_seconds": round(outc.cpu_seconds, 2)}
        details = dict(extras)
        details.update({
            "mean_makespan": sum(totals) / float(len(totals)),
            "best_makespan": min(totals),
            "worst_makespan": worst,
            "per_run_totals": totals,
            "per_workload_makespans": [r["per_workload"] for r in runs],
            "seconds_per_run": [r["seconds"] for r in runs],
            "runs": runs,
            "relabeled": relabeled,
            "relabeled_to_official_ratio": round(ratio, 4),
        })
        if rel_total * RELABEL_DEN > worst * RELABEL_NUM:
            return invalid("relabeled run total %d > 1.10 x official total %d (ratio %.3f): "
                           "does not generalise (stored schedules?)" % (rel_total, worst, ratio), **details)
        res = {"valid": True, "total_makespan": worst, "score": 1000000.0 / (1 + worst),
               "reason": "ok: worst of %d official runs, relabeled ratio %.3f" % (N_OFFICIAL_RUNS, ratio)}
        res.update(details)
        return res
    finally:
        kill_descendants()
        reap_all()
        shutil.rmtree(workroot, ignore_errors=True)


def main(argv):
    if len(argv) != 2:
        sys.stderr.write("usage: evaluator.py /path/to/initial_program.py\n")
        return 2
    signal.signal(signal.SIGTERM, lambda *_a: sys.exit(143))     # unwind through grade()'s cleanup (kills candidate processes)
    try:
        result = grade(argv[1])
    except SystemExit:
        raise
    except GraderError as ex:
        result = invalid("grader error: %s" % ex)
        sys.stdout.write(json.dumps(result) + "\n")
        sys.stdout.flush()
        return 3
    except BaseException:
        traceback.print_exc(file=sys.stderr)
        result = invalid("grader error (internal exception)")
        sys.stdout.write(json.dumps(result) + "\n")
        sys.stdout.flush()
        return 3
    sys.stdout.write(json.dumps(result, sort_keys=False) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
