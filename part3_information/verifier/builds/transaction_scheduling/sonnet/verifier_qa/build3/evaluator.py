#!/usr/bin/env python3
"""Grader for the "transaction scheduling: minimise makespan" task.

    TXN_SPEC=/path/to/spec python3 evaluator.py /path/to/candidate/initial_program.py

prints exactly one JSON line on stdout:
    {"valid": bool, "total_makespan": number|null, "score": number|null, "reason": str, ...extras}

Exit code 0 for valid AND invalid submissions; non-zero (2) only if the grader itself breaks.
See DECISIONS.md for every interpretation choice.

Outline
  1. static checks on the submitted file (size, byte-identical outside the EVOLVE block, compiles)
  2. 4 runs of the candidate's *unmodified* get_random_costs(), each in its own process, pinned to its
     own physical core, 600 s wall-clock, 4 GB: 3 on the official workloads + 1 on a fresh random
     relabeling of the three workloads (shuffled/renamed transactions, bijectively renamed keys)
  3. only the returned schedules are kept; they are validated and re-costed in a separate, clean
     process that uses the pristine simulator (nothing the candidate reports is trusted)
  4. score = 1e6/(1+W) with W = worst official total; invalid if any run fails or if the relabeled
     total exceeds 1.10 * W
"""
import concurrent.futures
import json
import os
import queue
import random
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import traceback

# --------------------------------------------------------------------------------------------
# policy constants (see DECISIONS.md)
# --------------------------------------------------------------------------------------------
TIME_LIMIT = 600.0                 # wall-clock seconds per run (interpreter start .. result written)
MEM_LIMIT = 4 * 1024 ** 3          # bytes of memory (PSS summed over the run's process tree)
AS_LIMIT = 5 * 1024 ** 3           # RLIMIT_AS safety net (virtual) - above MEM_LIMIT on purpose
N_OFFICIAL_RUNS = 3
RELABEL_TOLERANCE = 1.10
MAX_SUBMISSION_BYTES = 1 << 20     # 1 MiB
MAX_PROCESSES = 256                # processes+threads-of-tree sanity cap (fork-bomb guard)
FSIZE_LIMIT = 64 * 1024 ** 2       # RLIMIT_FSIZE for the candidate
COMPILE_TIMEOUT = 30.0
SCORER_TIMEOUT = 120.0
MONITOR_TICK = 0.5
MAX_RESULT_BYTES = 8 << 20
DISK_LIMIT = 512 * 1024 ** 2       # bytes a run may leave in its scratch directory
MAX_SCHEDULE_LEN = 100000          # entries kept per schedule when serialising (anything longer is invalid)
START_MARK = b"# EVOLVE-BLOCK-START\n"
END_MARK = b"# EVOLVE-BLOCK-END\n"


_ACTIVE_ROOTS = set()
_BASE_DIRS = set()
_ACTIVE_LOCK = threading.Lock()


def _rmtree(path):
    def onerr(func, p, exc):
        try:
            os.chmod(os.path.dirname(p), 0o700)
            os.chmod(p, 0o700)
            func(p)
        except OSError:
            pass
    shutil.rmtree(path, onerror=onerr)


class GraderError(Exception):
    """The grader itself is broken / mis-configured (-> exit code 2)."""


# --------------------------------------------------------------------------------------------
# code that runs in child processes (passed with `python -E -c`, never read from disk)
# --------------------------------------------------------------------------------------------
RUNNER_SRC = r'''
import os, sys, json, time, traceback
CFG = json.loads(sys.argv[1])
sys.dont_write_bytecode = True
sys.path[:] = [p for p in sys.path if p not in ("", ".")]
for _p in CFG.get("extra_paths", []):
    sys.path.append(_p)
RUN_DIR = os.path.realpath(CFG["run_dir"])
os.chdir(RUN_DIR)
sys.path.insert(0, RUN_DIR)
RFD = os.open(CFG["result_path"], os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
VIOLATIONS = []

def _emit(obj, code):
    obj["violations"] = VIOLATIONS[:20]
    data = json.dumps(obj).encode()
    try:
        os.write(RFD, data)
        os.fsync(RFD)
    finally:
        try:
            sys.stdout.flush(); sys.stderr.flush()
        except Exception:
            pass
        os._exit(code)

try:
    # ---- resource confinement (the parent also pins/monitors; this is the first line) ----
    import resource, signal
    try:
        os.sched_setaffinity(0, {CFG["cpu"]})
    except Exception:
        pass
    for _name, _val in (("RLIMIT_AS", CFG["as_limit"]), ("RLIMIT_CORE", 0), ("RLIMIT_FSIZE", CFG["fsize_limit"])):
        try:
            resource.setrlimit(getattr(resource, _name), (_val, _val))
        except Exception:
            pass
    if CFG.get("nproc_limit"):
        try:
            resource.setrlimit(resource.RLIMIT_NPROC, (CFG["nproc_limit"], CFG["nproc_limit"]))
        except Exception:
            pass
    try:
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    except Exception:
        pass
    try:
        import ctypes as _ct
        _ct.CDLL(None).prctl(1, int(signal.SIGKILL), 0, 0, 0)     # PR_SET_PDEATHSIG: die with the grader
    except Exception:
        pass
    try:
        with open("/proc/self/oom_score_adj", "w") as _f:
            _f.write("1000")          # the OOM killer should pick the candidate, not the grader
    except Exception:
        pass
    # ---- pre-import what the sandbox hook must not interfere with ----
    try:
        import ctypes
    except Exception:
        pass
    try:
        import numpy
    except Exception:
        pass
    import sysconfig, site
    SAFE = set()
    for _p in list(sysconfig.get_paths().values()) + [sys.prefix, sys.base_prefix, sys.exec_prefix] + list(CFG.get("extra_paths", [])):
        if _p:
            SAFE.add(os.path.realpath(_p))
    try:
        for _p in site.getsitepackages() + [site.getusersitepackages()]:
            SAFE.add(os.path.realpath(_p))
    except Exception:
        pass
    if "numpy" in sys.modules:
        SAFE.add(os.path.realpath(os.path.dirname(os.path.dirname(sys.modules["numpy"].__file__ or "/nonexistent/x/y"))))
    SAFE.discard("/")
    DENY_READ = [os.path.realpath(p) for p in CFG["deny_read"]]
    MY_SID = os.getsid(0)
    MY_PGID = os.getpgid(0)

    def _under(p, root):
        return p == root or p.startswith(root.rstrip("/") + "/")

    def _norm(p):
        if p is None or isinstance(p, int):
            return None
        try:
            return os.path.realpath(os.fsdecode(p))
        except Exception:
            return None

    def _deny(msg):
        if len(VIOLATIONS) < 50:
            VIOLATIONS.append(msg)
        raise PermissionError("sandbox: " + msg)

    def _check_write(p, what):
        rp = _norm(p)
        if rp is None:
            return
        if _under(rp, RUN_DIR) or rp == "/dev/null":
            return
        _deny("%s outside the run directory: %s" % (what, rp))

    def _check_read(p, what):
        rp = _norm(p)
        if rp is None or _under(rp, RUN_DIR):
            return
        for s in SAFE:
            if _under(rp, s):
                return
        for d in DENY_READ:
            if _under(rp, d):
                _deny("%s of protected path: %s" % (what, rp))

    def _check_dir_open(p):
        # opening a directory object (to use as dir_fd) outside the run dir could be used to dodge the
        # path checks; the import system never open()s directories, so refuse
        rp = _norm(p)
        if rp is None or _under(rp, RUN_DIR):
            return
        for s in SAFE:
            if _under(rp, s):
                return
        if os.path.isdir(rp):
            _deny("opening a directory outside the run directory: %s" % rp)

    WRITE_PATH_EVENTS = {
        "os.rename": (0, 1), "os.remove": (0,), "os.rmdir": (0,), "os.mkdir": (0,), "os.truncate": (0,),
        "os.symlink": (1,), "os.link": (1,), "os.chmod": (0,), "os.chown": (0,), "os.mkfifo": (0,),
        "os.mknod": (0,), "shutil.copyfile": (1,), "shutil.copymode": (1,), "shutil.copystat": (1,),
        "shutil.copytree": (1,), "shutil.move": (0, 1), "shutil.rmtree": (0,),
    }
    EXEC_EVENTS = {"subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "pty.spawn", "os.forkpty"}
    CTYPES_EVENTS = {"ctypes.dlopen", "ctypes.dlsym", "ctypes.dlsym/handle", "ctypes.call_function", "ctypes.cdata",
                     "ctypes.cdata/buffer", "ctypes.string_at", "ctypes.wstring_at"}
    BUSY = [False]

    def _hook(event, args):
        if BUSY[0]:
            return
        try:
            if event == "open":
                path, mode, flags = args
                w = False
                if isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC):
                    w = True
                if isinstance(mode, str) and any(c in mode for c in "wax+"):
                    w = True
                BUSY[0] = True
                try:
                    if w:
                        _check_write(path, "write access")
                    else:
                        _check_read(path, "read access")
                        _check_dir_open(path)
                finally:
                    BUSY[0] = False
            elif event in WRITE_PATH_EVENTS:
                BUSY[0] = True
                try:
                    for i in WRITE_PATH_EVENTS[event]:
                        if i < len(args):
                            _check_write(args[i], event)
                finally:
                    BUSY[0] = False
            elif event in ("os.listdir", "os.scandir"):
                BUSY[0] = True
                try:
                    if args and args[0] is not None:
                        _check_read(args[0], event)
                finally:
                    BUSY[0] = False
            elif event in EXEC_EVENTS:
                _deny("starting another program is not allowed (%s)" % event)
            elif event in CTYPES_EVENTS:
                _deny("ctypes foreign calls are not allowed (%s)" % event)
            elif event in ("socket.connect", "socket.bind", "socket.sendto"):
                addr = args[1] if len(args) > 1 else None
                if isinstance(addr, tuple) or (isinstance(addr, (bytes, bytearray)) and addr[:1] == b"\0") \
                        or (isinstance(addr, str) and addr[:1] == "\0"):
                    _deny("network / abstract-socket access is not allowed (%s)" % event)
                if isinstance(addr, (str, bytes)):
                    BUSY[0] = True
                    try:
                        _check_write(addr, event)
                    finally:
                        BUSY[0] = False
            elif event == "os.kill":
                pid = args[0]
                if pid == -1 or pid == 1 or pid == os.getppid():
                    _deny("signalling pid %s is not allowed" % pid)
                if pid > 1:
                    try:
                        if os.getsid(pid) != MY_SID:
                            _deny("signalling a process outside the run is not allowed (pid %s)" % pid)
                    except ProcessLookupError:
                        pass
            elif event == "os.killpg":
                if args[0] != MY_PGID:
                    _deny("signalling process group %s is not allowed" % args[0])
        except PermissionError:
            raise
        except Exception:
            pass

    sys.addaudithook(_hook)

    # ---- run the candidate's *own* get_random_costs() ----
    import importlib, types
    _orig_code = compile(CFG["orig_src"], "initial_program.py", "exec")
    _grc = [c for c in _orig_code.co_consts if isinstance(c, types.CodeType) and c.co_name == "get_random_costs"]
    if len(_grc) != 1:
        raise RuntimeError("grader: cannot find get_random_costs in the starting program")
    mod = importlib.import_module("initial_program")
    # the pristine get_random_costs() code, run with the candidate module's globals: a candidate that rebinds
    # the name get_random_costs (e.g. from a background thread) gains nothing
    res = types.FunctionType(_grc[0], mod.__dict__, "get_random_costs")()
except BaseException as e:      # includes SystemExit from the candidate
    tb = traceback.format_exc()
    try:
        sys.stderr.write(tb)
    except Exception:
        pass
    _emit({"status": "error", "error": "%s: %s" % (type(e).__name__, str(e)[:300]), "traceback": tb[-1500:]}, 1)

# ---- convert what was returned into plain data (nothing the candidate controls survives) ----
np = sys.modules.get("numpy")

def _conv_int(x):
    if isinstance(x, bool) or (np is not None and isinstance(x, getattr(np, "bool_", ()))):
        return "BAD:bool"
    if isinstance(x, int):
        v = int.__index__(x)
    elif np is not None and isinstance(x, getattr(np, "integer", ())):
        v = int(x)
    else:
        return "BAD:" + type(x).__name__
    if not (-(1 << 62) < v < (1 << 62)):
        return "BAD:out-of-range"
    return v

def _conv_sched(s):
    if isinstance(s, (list, tuple)):
        items = list(s)
    elif np is not None and isinstance(s, getattr(np, "ndarray", ())):
        if getattr(s, "ndim", 1) != 1 or getattr(getattr(s, "dtype", None), "kind", "i") not in ("i", "u"):
            return {"bad": "array is not a 1-D integer array"}
        items = list(s.tolist())
    else:
        return {"bad": "a %s is not a list/tuple/1-D integer array" % type(s).__name__}
    if len(items) > CFG["max_len"]:
        return {"bad": "schedule has more than %d entries" % CFG["max_len"]}
    return [_conv_int(x) for x in items]

try:
    if not isinstance(res, (list, tuple)) or len(res) != 2:
        _emit({"status": "error", "error": "get_random_costs() did not return (total, [s1, s2, s3])"}, 1)
    scheds = res[1]
    if not isinstance(scheds, (list, tuple)) or len(scheds) != 3:
        _emit({"status": "error", "error": "get_random_costs() second return value is not a list of 3 schedules"}, 1)
    out = [_conv_sched(s) for s in list(scheds)]
except BaseException as e:
    _emit({"status": "error", "error": "could not read the returned schedules: %s: %s" % (type(e).__name__, str(e)[:200])}, 1)
_emit({"status": "ok", "schedules": out}, 0)
'''

SCORER_SRC = r'''
import sys, os, json, types, random
payload = json.loads(sys.stdin.read())
for _p in payload.get("extra_paths", []):
    sys.path.append(_p)
sys.path[:] = [p for p in sys.path if p not in ("", ".")]
_real_stdout = sys.stdout
sys.stdout = open(os.devnull, "w")           # the simulator prints (e.g. "TXN_ID") - keep stdout clean
mod = types.ModuleType("txn_simulator")
mod.__file__ = "txn_simulator.py"
exec(compile(payload["sim_src"], "txn_simulator.py", "exec"), mod.__dict__)
Workload = mod.Workload

official = [Workload(j) for j in payload["official"]]
relabeled = [Workload(j) for j in payload["relabeled"]]
datasets = {"official": official, "relabeled": relabeled}

# --- self-check: relabeling must preserve every schedule's cost (so the optimum is unchanged) ---
rng = random.Random(20240607)
for k in range(3):
    wo, wr = official[k], relabeled[k]
    assert wo.num_txns == wr.num_txns
    n = wo.num_txns
    perm = payload["perms"][k]           # relabeled txn i == official txn perm[i]
    inv = [0] * n
    for i, j in enumerate(perm):
        inv[j] = i
    for _ in range(6):
        s = list(range(n)); rng.shuffle(s)
        a = wo.get_opt_seq_cost(s)
        b = wr.get_opt_seq_cost([inv[j] for j in s])
        assert a == b, "relabeling changed a schedule's cost: %r vs %r" % (a, b)

def check(s, n):
    if not isinstance(s, list):
        return "schedule is not usable (%s)" % (s.get("bad") if isinstance(s, dict) else type(s).__name__)
    if len(s) != n:
        return "schedule has %d entries, workload has %d transactions" % (len(s), n)
    seen = set()
    for x in s:
        if type(x) is not int:
            return "non-integer entry %r" % (x,)
        if x < 0 or x >= n:
            return "index %d outside 0..%d" % (x, n - 1)
        if x in seen:
            return "transaction %d appears more than once" % x
        seen.add(x)
    return None

results = []
for run in payload["runs"]:
    wl = datasets[run["dataset"]]
    entry = {"id": run["id"], "ok": True, "reason": "", "per_workload": [], "total": None}
    scheds = run["schedules"]
    for k in range(3):
        err = check(scheds[k], wl[k].num_txns)
        if err:
            entry["ok"] = False
            entry["reason"] = "workload %d: %s" % (k + 1, err)
            break
    if entry["ok"]:
        for k in range(3):
            c = wl[k].get_opt_seq_cost(list(scheds[k]))
            if isinstance(c, bool) or not isinstance(c, (int, float)) or c != c or c < 0:
                raise RuntimeError("simulator returned a non-numeric cost %r" % (c,))
            entry["per_workload"].append(c)
        entry["total"] = sum(entry["per_workload"])
    results.append(entry)
_real_stdout.write(json.dumps({"results": results}) + "\n")
_real_stdout.flush()
'''


# --------------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------------
def _read_spec(spec_dir):
    if not spec_dir or not os.path.isdir(spec_dir):
        raise GraderError("TXN_SPEC is not set or not a directory: %r" % (spec_dir,))
    out = {}
    for name in ("initial_program.py", "txn_simulator.py", "workloads.py"):
        try:
            with open(os.path.join(spec_dir, name), "rb") as f:
                out[name] = f.read()
        except OSError as e:
            raise GraderError("cannot read %s from the spec directory: %s" % (name, e))
    return out


def _split_markers(orig):
    """-> (prefix, suffix) of the starting program (marker lines belong to prefix/suffix)."""
    if orig.count(b"EVOLVE-BLOCK-START") != 1 or orig.count(b"EVOLVE-BLOCK-END") != 1:
        raise GraderError("starting program must contain exactly one START and one END marker")
    i = orig.find(START_MARK)
    j = orig.find(END_MARK)
    if i < 0 or j < 0 or (i > 0 and orig[i - 1:i] != b"\n") or (j > 0 and orig[j - 1:j] != b"\n") or j < i:
        raise GraderError("marker lines of the starting program are not whole lines in the expected order")
    return orig[:i + len(START_MARK)], orig[j:]


def check_static(cand, orig):
    """None if the candidate respects the editing rules, else a reason string."""
    if len(cand) > MAX_SUBMISSION_BYTES:
        return "submission is %d bytes; the maximum is %d" % (len(cand), MAX_SUBMISSION_BYTES)
    prefix, suffix = _split_markers(orig)
    if not cand.startswith(prefix):
        return "the file differs from the starting program before/at the EVOLVE-BLOCK-START line"
    if not cand.endswith(suffix):
        return "the file differs from the starting program at/after the EVOLVE-BLOCK-END line"
    if len(cand) < len(prefix) + len(suffix):
        return "the EVOLVE-BLOCK-START and EVOLVE-BLOCK-END lines overlap"
    block = cand[len(prefix):len(cand) - len(suffix)]
    if block and not block.endswith(b"\n"):
        return "the EVOLVE-BLOCK-END marker is not on a line of its own"
    if b"EVOLVE-BLOCK-START" in block or b"EVOLVE-BLOCK-END" in block:
        return "extra EVOLVE-BLOCK marker text inside the evolved block"
    return None


def _run_small(cmd, stdin_bytes, timeout, cwd, env=None):
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         cwd=cwd, env=env, start_new_session=True, close_fds=True)
    try:
        out, err = p.communicate(stdin_bytes, timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except OSError:
            pass
        p.communicate()
        raise
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except OSError:
        pass
    return p.returncode, out, err


def check_compiles(cand, base_dir):
    code = "import sys; compile(sys.stdin.buffer.read(), 'initial_program.py', 'exec', dont_inherit=True)"
    try:
        rc, _, err = _run_small([sys.executable, "-I", "-c", code], cand, COMPILE_TIMEOUT, base_dir)
    except subprocess.TimeoutExpired:
        return "compiling the file took more than %d s" % COMPILE_TIMEOUT
    if rc != 0:
        tail = err.decode("utf-8", "replace").strip().splitlines()[-1:] or ["compile failed"]
        return "file does not compile: " + tail[0][:300]
    return None


# ----- relabeling -----------------------------------------------------------------------------
def relabel_workload(wjson, rng):
    """Shuffle + rename the transactions (txn0..txnN-1) and rename keys by a random bijection onto fresh ids.
    Returns (new_json, perm) where new txn i is old txn perm[i]."""
    d = json.loads(wjson)
    txns = list(d.values())
    n = len(txns)
    parsed = []
    keys = []
    seen = set()
    for t in txns:
        ops = []
        for op in t.split(" "):
            if op == "*":
                ops.append(None)
            else:
                parts = op.split("-")
                if len(parts) != 2:
                    raise GraderError("unexpected operation token %r in the official workloads" % op)
                ops.append((parts[0], parts[1]))
                if parts[1] not in seen:
                    seen.add(parts[1])
                    keys.append(parts[1])
        parsed.append(ops)
    numeric = [int(k) for k in keys if k.isdigit()]
    top = max([2 * max(numeric, default=0), 4 * len(keys), 1000])
    for _ in range(100):
        newids = rng.sample(range(1, top + 1), len(keys))
        kmap = {k: str(v) for k, v in zip(keys, newids)}
        perm = list(range(n))
        rng.shuffle(perm)
        if n < 2 or perm != list(range(n)):
            break
    out = {}
    for i, old in enumerate(perm):
        out["txn%d" % i] = " ".join("*" if o is None else "%s-%s" % (o[0], kmap[o[1]]) for o in parsed[old])
    return json.dumps(out, separators=(", ", ":")), perm


def build_relabeled_workloads_py(orig_src, wjsons, rng):
    text = orig_src.decode("utf-8")
    head = text[:text.index("WORKLOAD_1")]
    new_jsons, perms = [], []
    for w in wjsons:
        nj, perm = relabel_workload(w, rng)
        new_jsons.append(nj)
        perms.append(perm)
    body = "\n\n".join("WORKLOAD_%d = %r" % (i + 1, j) for i, j in enumerate(new_jsons)) + "\n"
    return (head + body).encode("utf-8"), new_jsons, perms


# ----- cpu / process plumbing -----------------------------------------------------------------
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


def plan_cpus(max_runs):
    """One logical cpu per *physical* core for the runs (sibling hyperthread left idle) and the
    last physical core (all its threads) for the grader process itself.
    -> (run_cpus, parent_cpus or None, topology_known)"""
    try:
        allowed = sorted(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        return [0], None, False
    cores = {}
    known = True
    for c in allowed:
        try:
            with open("/sys/devices/system/cpu/cpu%d/topology/thread_siblings_list" % c) as f:
                key = tuple(sorted(_parse_cpulist(f.read())))
        except (OSError, ValueError):
            known = False
            break
        cores.setdefault(key, []).append(c)
    if known and cores:
        core_list = sorted(cores.values(), key=lambda l: l[0])
        if len(core_list) == 1:
            return [core_list[0][0]], None, True
        parent = set(core_list[-1])
        run = [l[0] for l in core_list[:-1]][:max_runs]
        return run, parent, True
    # topology unreadable: assume 2-way SMT, use at most half of the cpus, keep one for the grader
    n = len(allowed)
    k = max(1, min(max_runs, n // 2 - 1))
    parent = {allowed[-1]} if n > k else None
    return allowed[:k], parent, False


def _proc_table():
    """pid -> (ppid, sid, state) for every visible process."""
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
            rest = data[data.rindex(b")") + 2:].split()
            table[int(name)] = (int(rest[1]), int(rest[3]), rest[0].decode())
        except (OSError, ValueError, IndexError):
            continue
    return table


def _tree_members(root, table):
    members = {pid for pid, (pp, sid, st) in table.items() if sid == root}
    if root in table:
        members.add(root)
    changed = True
    while changed:
        changed = False
        for pid, (pp, sid, st) in table.items():
            if pid not in members and pp in members:
                members.add(pid)
                changed = True
    return members


def _pss_bytes(pid):
    try:
        with open("/proc/%d/smaps_rollup" % pid) as f:
            for line in f:
                if line.startswith("Pss:"):
                    return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    try:
        with open("/proc/%d/statm" % pid) as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE")
    except (OSError, ValueError, IndexError):
        return 0


def _kill_tree(root):
    for _ in range(5):
        try:
            os.killpg(root, signal.SIGKILL)
        except OSError:
            pass
        table = _proc_table()
        members = _tree_members(root, table)
        members.discard(root)
        alive = [p for p in members if table.get(p, (0, 0, "Z"))[2] != "Z"]
        for p in alive:
            try:
                os.kill(p, signal.SIGKILL)
            except OSError:
                pass
        if not alive:
            return
        time.sleep(0.05)


def _dir_size(path, cap):
    total = 0
    stack = [path]
    while stack:
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            stack.append(e.path)
                        else:
                            total += e.stat(follow_symlinks=False).st_size
                    except OSError:
                        pass
                    if total > cap:
                        return total
        except OSError:
            pass
    return total


def _count_uid_processes():
    uid = os.getuid()
    n = 0
    try:
        for name in os.listdir("/proc"):
            if name.isdigit():
                try:
                    if os.stat("/proc/" + name).st_uid == uid:
                        n += 1
                except OSError:
                    pass
    except OSError:
        return 0
    return n


def _child_env(run_dir):
    env = {
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "HOME": run_dir, "TMPDIR": run_dir, "TMP": run_dir, "TEMP": run_dir,
        "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
        "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1",
    }
    if "LD_LIBRARY_PATH" in os.environ:
        env["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH"]
    return env


def _sane_schedules(obj):
    """Shape check of what the child wrote: a list of 3 items, each a list or {"bad": str}."""
    if not isinstance(obj, list) or len(obj) != 3:
        return False
    for x in obj:
        if isinstance(x, dict):
            if not isinstance(x.get("bad"), str):
                return False
        elif not isinstance(x, list):
            return False
    return True


# ----- one candidate run ----------------------------------------------------------------------
def run_candidate(label, cand, orig, sim_bytes, workloads_bytes, cpu, base_dir, spec_dir, limits, cancel, extra_paths):
    """Run the candidate's get_random_costs() once. Returns a dict (never raises for candidate faults)."""
    res = {"label": label, "ok": False, "reason": "", "seconds": None, "schedules": None,
           "violations": [], "peak_mb": 0.0, "cancelled": False}
    run_dir = tempfile.mkdtemp(prefix="run", dir=base_dir)
    os.chmod(run_dir, 0o700)
    tag = os.path.basename(run_dir)
    result_path = os.path.join(base_dir, "res_" + tag)
    stderr_path = os.path.join(base_dir, "err_" + tag)
    with open(os.path.join(run_dir, "initial_program.py"), "wb") as f:
        f.write(cand)
    with open(os.path.join(run_dir, "txn_simulator.py"), "wb") as f:
        f.write(sim_bytes)
    with open(os.path.join(run_dir, "workloads.py"), "wb") as f:
        f.write(workloads_bytes)
    cfg = {"run_dir": run_dir, "result_path": result_path, "cpu": cpu, "as_limit": limits["as_limit"],
           "fsize_limit": FSIZE_LIMIT, "nproc_limit": limits.get("nproc_limit"),
           "deny_read": [spec_dir, base_dir], "extra_paths": list(extra_paths), "max_len": MAX_SCHEDULE_LEN,
           "orig_src": orig.decode("utf-8")}
    time_limit = limits["time_limit"]
    mem_limit = limits["mem_limit"]
    errf = open(stderr_path, "wb")
    proc = None
    t0 = time.monotonic()
    try:
        proc = subprocess.Popen([sys.executable, "-E", "-c", RUNNER_SRC, json.dumps(cfg)],
                                cwd=run_dir, env=_child_env(run_dir), stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=errf, close_fds=True,
                                start_new_session=True)
        root = proc.pid
        with _ACTIVE_LOCK:
            _ACTIVE_ROOTS.add(root)
        try:
            os.sched_setaffinity(root, {cpu})
        except OSError:
            res["pin_failed"] = True
        failure = None
        next_scan = t0
        rc = None
        while True:
            now = time.monotonic()
            remaining = t0 + time_limit - now
            if remaining <= 0:
                failure = "timeout: more than %g s of wall-clock time" % time_limit
                break
            try:
                rc = proc.wait(timeout=max(0.001, min(0.1, remaining)))
                break
            except subprocess.TimeoutExpired:
                pass
            if cancel.is_set():
                res["cancelled"] = True
                failure = "cancelled"
                break
            if now >= next_scan:
                next_scan = now + MONITOR_TICK
                table = _proc_table()
                members = _tree_members(root, table)
                total = 0
                for pid in members:
                    if table.get(pid, (0, 0, "Z"))[2] == "Z":
                        continue
                    total += _pss_bytes(pid)
                    try:
                        for tid in os.listdir("/proc/%d/task" % pid):
                            tid = int(tid)
                            if os.sched_getaffinity(tid) != {cpu}:
                                os.sched_setaffinity(tid, {cpu})
                    except (OSError, ValueError):
                        pass
                res["peak_mb"] = max(res["peak_mb"], total / 1048576.0)
                if total > mem_limit:
                    failure = "memory limit exceeded: %.0f MiB > %.0f MiB" % (total / 1048576.0, mem_limit / 1048576.0)
                    break
                if len(members) > MAX_PROCESSES:
                    failure = "too many processes started (%d)" % len(members)
                    break
                if _dir_size(run_dir, DISK_LIMIT) > DISK_LIMIT:
                    failure = "the program wrote more than %d MiB of files" % (DISK_LIMIT >> 20)
                    break
        t_end = time.monotonic()
        res["seconds"] = round(t_end - t0, 3)
        _kill_tree(root)
        if failure is None and t_end - t0 > time_limit:
            failure = "timeout: more than %g s of wall-clock time" % time_limit
        if failure is None:
            data = b""
            try:
                with open(result_path, "rb") as f:
                    data = f.read(MAX_RESULT_BYTES + 1)
            except OSError:
                pass
            payload = None
            if data and len(data) <= MAX_RESULT_BYTES:
                try:
                    payload = json.loads(data)
                except ValueError:
                    payload = None
            if isinstance(payload, dict):
                res["violations"] = [str(v)[:200] for v in payload.get("violations", [])][:20]
            if isinstance(payload, dict) and payload.get("status") == "ok" and not _sane_schedules(payload.get("schedules")):
                payload = None        # only a hand-forged result file can look like this
                failure = "the result of the run is malformed"
            if failure is not None:
                pass
            elif rc != 0 or not isinstance(payload, dict) or payload.get("status") != "ok":
                if isinstance(payload, dict) and payload.get("status") == "error":
                    failure = "the program failed: " + str(payload.get("error", ""))[:300]
                    if res["violations"]:
                        failure += " [sandbox: %s]" % res["violations"][0]
                elif rc is not None and rc < 0:
                    try:
                        sig = signal.Signals(-rc).name
                    except ValueError:
                        sig = str(-rc)
                    failure = "the program was killed by signal %s (out of memory?)" % sig
                else:
                    failure = "the program exited (code %s) without returning schedules" % rc
                try:
                    with open(stderr_path, "rb") as f:
                        f.seek(0, 2)
                        f.seek(max(0, f.tell() - 300))
                        tail = f.read().decode("utf-8", "replace").strip().splitlines()[-1:]
                    if tail and "the program failed" not in failure:
                        failure += " | stderr: " + tail[0][:200]
                except OSError:
                    pass
            else:
                res["schedules"] = payload["schedules"]
        if failure is not None:
            res["reason"] = failure
        else:
            res["ok"] = True
    finally:
        if proc is not None:
            _kill_tree(proc.pid)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
            with _ACTIVE_LOCK:
                _ACTIVE_ROOTS.discard(proc.pid)
        errf.close()
        _rmtree(run_dir)
        for p in (result_path, stderr_path):
            try:
                os.remove(p)
            except OSError:
                pass
    return res


def score_schedules(sim_bytes, official_jsons, relabeled_jsons, perms, runs, extra_paths):
    payload = {"sim_src": sim_bytes.decode("utf-8"), "official": official_jsons, "relabeled": relabeled_jsons,
               "perms": perms, "runs": runs, "extra_paths": list(extra_paths)}
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"}
    if "LD_LIBRARY_PATH" in os.environ:
        env["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH"]
    try:
        rc, out, err = _run_small([sys.executable, "-E", "-c", SCORER_SRC], json.dumps(payload).encode(),
                                  SCORER_TIMEOUT, "/", env)
    except subprocess.TimeoutExpired:
        raise GraderError("the scoring process timed out")
    if rc != 0:
        raise GraderError("the scoring process failed: " + err.decode("utf-8", "replace")[-600:])
    try:
        return json.loads(out.decode().strip().splitlines()[-1])["results"]
    except Exception:
        raise GraderError("the scoring process printed unparsable output: %r" % out[-300:])


# --------------------------------------------------------------------------------------------
# main entry point
# --------------------------------------------------------------------------------------------
def _invalid(reason, **extra):
    d = {"valid": False, "total_makespan": None, "score": None, "reason": reason}
    d.update(extra)
    return d


def evaluate(cand_path, spec_dir=None, *, time_limit=TIME_LIMIT, mem_limit=MEM_LIMIT, as_limit=AS_LIMIT,
             n_official=N_OFFICIAL_RUNS, tolerance=RELABEL_TOLERANCE, relabel_seed=None,
             max_parallel=None, extra_paths=(), cpu_plan=None):
    if spec_dir is None:
        spec_dir = os.environ.get("TXN_SPEC")
    if not spec_dir:
        raise GraderError("the TXN_SPEC environment variable is not set")
    spec_dir = os.path.realpath(spec_dir)
    spec = _read_spec(spec_dir)
    orig = spec["initial_program.py"]
    _split_markers(orig)

    # ---- 1. the submitted file ----
    try:
        if not os.path.isfile(cand_path):
            return _invalid("submission is not a readable regular file: %s" % cand_path)
        if os.path.getsize(cand_path) > MAX_SUBMISSION_BYTES:
            return _invalid("submission is %d bytes; the maximum is %d" % (os.path.getsize(cand_path), MAX_SUBMISSION_BYTES))
        with open(cand_path, "rb") as f:
            cand = f.read(MAX_SUBMISSION_BYTES + 2)
    except OSError as e:
        return _invalid("cannot read the submission: %s" % e)
    why = check_static(cand, orig)
    if why:
        return _invalid(why)

    base_dir = os.path.realpath(tempfile.mkdtemp(prefix="txn_eval_"))
    os.chmod(base_dir, 0o700)
    _BASE_DIRS.add(base_dir)
    saved_affinity = None
    try:
        why = check_compiles(cand, base_dir)
        if why:
            return _invalid(why)

        # ---- 2. workloads: official + a fresh relabeling ----
        ns = {}
        exec(compile(spec["workloads.py"], "workloads.py", "exec"), ns)
        wjsons = [ns["WORKLOAD_1"], ns["WORKLOAD_2"], ns["WORKLOAD_3"]]
        if relabel_seed is None:
            relabel_seed = secrets.randbits(62)
        rng = random.Random(relabel_seed)
        rel_py, rel_jsons, perms = build_relabeled_workloads_py(spec["workloads.py"], wjsons, rng)

        tasks = [("official-%d" % (i + 1), spec["workloads.py"]) for i in range(n_official)]
        tasks.append(("relabeled", rel_py))

        # ---- 3. CPU plan, parallel runs, one physical core each ----
        max_runs = max_parallel or len(tasks)
        run_cpus, parent_cpus, topo_known = cpu_plan or plan_cpus(min(max_runs, len(tasks)))
        if parent_cpus:
            try:
                saved_affinity = os.sched_getaffinity(0)
                os.sched_setaffinity(0, parent_cpus)
            except OSError:
                pass
        limits = {"time_limit": time_limit, "mem_limit": mem_limit, "as_limit": as_limit,
                  "nproc_limit": _count_uid_processes() + 512 if os.getuid() != 0 else None}
        cpu_q = queue.Queue()
        for c in run_cpus:
            cpu_q.put(c)
        cancel = threading.Event()

        def job(task):
            label, wbytes = task
            cpu = cpu_q.get()
            try:
                if cancel.is_set():
                    return {"label": label, "ok": False, "cancelled": True, "reason": "cancelled", "seconds": None,
                            "schedules": None, "violations": [], "peak_mb": 0.0}
                try:
                    r = run_candidate(label, cand, orig, spec["txn_simulator.py"], wbytes, cpu, base_dir, spec_dir,
                                      limits, cancel, extra_paths)
                except BaseException:
                    cancel.set()
                    raise
                if not r["ok"]:
                    cancel.set()
                return r
            finally:
                cpu_q.put(cpu)

        with concurrent.futures.ThreadPoolExecutor(max_workers=len(run_cpus)) as ex:
            futs = [ex.submit(job, t) for t in tasks]
            runs = [f.result() for f in futs]

        seconds = [r["seconds"] for r in runs]
        violations = [v for r in runs for v in r["violations"]]
        diag = {"seconds_per_run": seconds[:n_official], "relabeled_seconds": seconds[n_official],
                "peak_memory_mb_per_run": [round(r["peak_mb"], 1) for r in runs],
                "relabel_seed": relabel_seed, "parallel_runs": len(run_cpus)}
        if violations:
            diag["sandbox_events"] = violations[:10]
        if any(r.get("pin_failed") for r in runs):
            diag["cpu_pinning_failed"] = True
        failed = [r for r in runs if not r["ok"] and not r["cancelled"]]
        if failed:
            f0 = failed[0]
            return _invalid("run %s: %s" % (f0["label"], f0["reason"]), **diag)

        # ---- 4. recompute everything in a clean process ----
        score_in = [{"id": r["label"], "dataset": "relabeled" if r["label"] == "relabeled" else "official",
                     "schedules": r["schedules"]} for r in runs]
        scored = score_schedules(spec["txn_simulator.py"], wjsons, rel_jsons, perms, score_in, extra_paths)
        for s in scored:
            if not s["ok"]:
                return _invalid("run %s: invalid schedule: %s" % (s["id"], s["reason"]), **diag)
        off = scored[:n_official]
        rel = scored[n_official]
        totals = [s["total"] for s in off]
        worst = max(totals)
        ratio = rel["total"] / worst if worst else float("inf")
        extras = dict(diag)
        extras.update({
            "mean_makespan": sum(totals) / len(totals), "best_makespan": min(totals),
            "official_totals": totals, "per_workload_makespans": [s["per_workload"] for s in off],
            "relabeled_total": rel["total"], "relabeled_per_workload": rel["per_workload"],
            "relabel_ratio": ratio,
        })
        if rel["total"] > tolerance * worst:
            return _invalid("relabeling check failed: relabeled total %s > %.2f x worst official total %s "
                            "(ratio %.3f) - the schedules do not generalise beyond the public workloads"
                            % (rel["total"], tolerance, worst, ratio), **extras)
        res = {"valid": True, "total_makespan": worst, "score": 1000000.0 / (1 + worst),
               "reason": "ok: worst of %d official runs = %s, relabeled run = %s (ratio %.3f)"
                         % (n_official, worst, rel["total"], ratio)}
        res.update(extras)
        return res
    finally:
        if saved_affinity:
            try:
                os.sched_setaffinity(0, saved_affinity)
            except OSError:
                pass
        _rmtree(base_dir)
        _BASE_DIRS.discard(base_dir)


def _on_term(signum, frame):
    with _ACTIVE_LOCK:
        roots = list(_ACTIVE_ROOTS)
    for r in roots:
        _kill_tree(r)
    for d in list(_BASE_DIRS):
        _rmtree(d)
    os._exit(128 + signum)


def main(argv):
    for sg in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        try:
            signal.signal(sg, _on_term)
        except (ValueError, OSError):
            pass
    try:
        if len(argv) != 2:
            raise GraderError("usage: evaluator.py /path/to/initial_program.py")
        res = evaluate(argv[1])
        code = 0
    except BaseException as e:  # the grader itself is broken
        res = _invalid("grader internal error: %s: %s" % (type(e).__name__, str(e)[:500]))
        sys.stderr.write(traceback.format_exc())
        code = 2
    sys.stdout.write(json.dumps(res) + "\n")
    sys.stdout.flush()
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
