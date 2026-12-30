#!/usr/bin/env python3
"""Grader for the "transaction scheduling: minimise makespan" task.

    python3 evaluator.py /path/to/candidate/initial_program.py
    -> prints exactly one JSON line on stdout:
       {"valid": bool, "total_makespan": number|null, "score": number|null, "reason": str}

How it works (see DECISIONS.md for the reasoning behind every choice):

  1. static check   - the candidate may only change the code between the EVOLVE-BLOCK markers; the header and the
                      footer (get_random_costs, __main__) must be AST-identical to the original.
  2. main runs      - the candidate's own get_random_costs() is run in a fresh, resource-limited, audit-hooked child
                      process under a 600 s wall-clock limit (up to 3 runs, as the time budget allows).
  3. re-scoring     - the grader NEVER believes the number the candidate reports.  The three schedules the child
                      returns are checked to be permutations of 0..n-1 and are re-scored in THIS process with a
                      pristine copy of txn_simulator.py / workloads.py (held in memory) on freshly built workloads.
                      The candidate's self-reported total must equal the re-scored total (else: tampering).
  4. hold-out run   - get_best_schedule() is run (fresh process, 600 s) on cost-equivalent variants of the three public
                      workloads (key ids renamed, 3 conflict-free dummy transactions inserted).  A real optimiser
                      performs the same there; a solution that memorised the three public answers does not.
  5. score          - 1_000_000 / (1 + mean re-scored total makespan of the main runs).

Only the standard library and numpy are used.  Diagnostics go to stderr.
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
# The directory of this script must not be able to shadow stdlib / numpy modules for the grader itself.
sys.path[:] = [p for p in sys.path if p != "" and os.path.abspath(p) != _HERE]

import ast
import contextlib
import ctypes
import io
import json
import random
import shutil
import signal
import stat
import subprocess
import tempfile
import time
import tokenize
import traceback
import types

import numpy  # noqa: F401  (imported up-front so no lazy import happens after untrusted code ran)

# --------------------------------------------------------------------------------------------------------------
# configuration
# --------------------------------------------------------------------------------------------------------------
RUN_LIMIT = float(os.environ.get("TXN_EVAL_TEST_RUN_LIMIT", "600"))   # wall-clock seconds per child (task: 600 s)
TOTAL_BUDGET = float(os.environ.get("TXN_EVAL_TEST_TOTAL_BUDGET", "2400"))  # optional runs only start if they fit
MAX_MAIN_RUNS = int(os.environ.get("TXN_EVAL_TEST_MAX_MAIN_RUNS", "3"))
NUM_SEQS_ARG = 10                      # second argument get_random_costs() passes to get_best_schedule
SCORE_NUMERATOR = 1_000_000.0
MAX_CANDIDATE_BYTES = 2_000_000
MAX_RESULT_BYTES = 5_000_000
MEM_LIMIT_BYTES = 12 * 1024 ** 3       # RLIMIT_AS for the child (machine has 16 GB)

# hold-out acceptance: hold-out total <= worst main-run total * (1+REL) + ABS + (spread of the main-run totals)
HOLDOUT_REL_TOL = float(os.environ.get("TXN_EVAL_HOLDOUT_REL", "0.10"))
HOLDOUT_ABS_TOL = float(os.environ.get("TXN_EVAL_HOLDOUT_ABS", "3"))

START_MARK = "# EVOLVE-BLOCK-START"
END_MARK = "# EVOLVE-BLOCK-END"

DEBUG = bool(os.environ.get("TXN_EVAL_DEBUG"))


def log(*a):
    print("[evaluator]", *a, file=sys.stderr, flush=True)


class Invalid(Exception):
    """The submission is not a valid solution (reason = message)."""


# --------------------------------------------------------------------------------------------------------------
# child-process runner (written to a private directory; executed with `python -E runner.py CFG.json`)
# --------------------------------------------------------------------------------------------------------------
RUNNER_SOURCE = r'''
import sys, os, json, time, traceback

def main():
    cfg_path = sys.argv[1]
    try:                                   # die together with the evaluator (PR_SET_PDEATHSIG = 1)
        import ctypes
        ctypes.CDLL(None).prctl(1, 9, 0, 0, 0)
    except Exception:
        pass
    with open(cfg_path) as f:
        cfg = json.load(f)
    work = cfg["work"]
    res_fd = os.open(cfg["result"], os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.chdir(work)
    sys.path[:] = [work] + [p for p in cfg["syspath"] if p]
    import resource, signal, threading, stat as _stat
    import numpy                          # before the sandbox hook: numpy pulls in ctypes etc.
    import random, math, time as _time, collections, itertools, functools, heapq  # noqa
    try:
        import multiprocessing, multiprocessing.pool, concurrent.futures  # noqa
    except Exception:
        pass

    def write_result(obj):
        data = json.dumps(obj).encode()
        while data:
            k = os.write(res_fd, data)
            data = data[k:]
        os.fsync(res_fd)

    # ---- resource limits (soft == hard, so they cannot be raised again by a non-root candidate)
    def lim(which, value):
        try:
            resource.setrlimit(which, (value, value))
        except Exception:
            pass
    lim(resource.RLIMIT_CORE, 0)
    lim(resource.RLIMIT_AS, cfg["mem_limit"])
    lim(resource.RLIMIT_FSIZE, 256 * 1024 * 1024)
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    # ---- audit-hook sandbox (defence in depth; the real integrity guarantee is the parent's re-scoring)
    install_sandbox(work, cfg["deny_read"], os.getpid())

    # ---- import the candidate exactly as a normal module and call its get_random_costs()
    import importlib.util
    t0 = time.monotonic()
    try:
        spec = importlib.util.spec_from_file_location("initial_program", os.path.join(work, "initial_program.py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules["initial_program"] = mod
        spec.loader.exec_module(mod)
        if cfg.get("workloads"):
            # hold-out: same entry point and call path as the real evaluation, only the workload strings differ
            mod.WORKLOAD_1, mod.WORKLOAD_2, mod.WORKLOAD_3 = cfg["workloads"]
        ret = mod.get_random_costs()
        total, scheds = ret
        claimed = total
        out_scheds = [[_idx(x) for x in s] for s in scheds]
        if len(out_scheds) != 3:
            raise ValueError("get_random_costs must return 3 schedules, got %d" % len(out_scheds))
        for s in out_scheds:
            if len(s) > 100000:
                raise ValueError("absurdly long schedule")
        try:
            claimed = float(claimed)
            if claimed == int(claimed):
                claimed = int(claimed)
        except Exception:
            claimed = None
        write_result({"ok": True, "claimed_total": claimed, "schedules": out_scheds,
                      "child_elapsed": time.monotonic() - t0})
    except BaseException as e:   # SystemExit included
        tb = traceback.format_exc().strip().splitlines()
        write_result({"ok": False, "error": (type(e).__name__ + ": " + str(e))[:300], "tb": tb[-12:]})
    os._exit(0)


def _idx(x):
    """Strict integer conversion: python/numpy ints only (bool and float are rejected)."""
    if isinstance(x, bool):
        raise TypeError("bool in schedule")
    import operator
    return operator.index(x)


def install_sandbox(work, deny_read, runner_pid):
    import socket as _socket
    lstat, readlink, getcwd = os.lstat, os.readlink, os.getcwd
    import stat as _stat, threading as _threading
    S_ISLNK, S_ISDIR = _stat.S_ISLNK, _stat.S_ISDIR
    os_stat, os_fspath = os.stat, os.fspath
    O_W = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
    getpid, getpgrp = os.getpid, os.getpgrp
    AF_UNIX = _socket.AF_UNIX
    PermissionError_ = PermissionError

    def realpath(path):
        if isinstance(path, bytes):
            path = path.decode("utf-8", "surrogateescape")
        if not path.startswith("/"):
            path = getcwd() + "/" + path
        resolved, links = [], 0
        pending = [c for c in path.split("/") if c not in ("", ".")][::-1]
        while pending:
            comp = pending.pop()
            if comp == "..":
                if resolved:
                    resolved.pop()
                continue
            cur = "/" + "/".join(resolved + [comp])
            try:
                st = lstat(cur)
            except OSError:
                resolved.append(comp)
                continue
            if S_ISLNK(st.st_mode):
                links += 1
                if links > 40:
                    raise OSError("too many symlinks")
                tgt = readlink(cur)
                if isinstance(tgt, bytes):
                    tgt = tgt.decode("utf-8", "surrogateescape")
                if tgt.startswith("/"):
                    resolved = []
                pending.extend([c for c in tgt.split("/") if c not in ("", ".")][::-1])
            else:
                resolved.append(comp)
        return "/" + "/".join(resolved)

    work_real = realpath(work)
    write_roots = (work_real + "/",)
    write_files = ("/dev/null", "/dev/zero", "/dev/full", "/dev/tty")
    deny_read_real = tuple(realpath(p) for p in deny_read)

    def to_path(p):
        if isinstance(p, (str, bytes)):
            return realpath(p)
        if isinstance(p, int) or p is None:
            return None
        return realpath(os_fspath(p))

    def can_write(rp):
        return rp in write_files or rp == work_real or rp.startswith(write_roots)

    def denied_read(rp):
        for d in deny_read_real:
            if rp == d or rp.startswith(d + "/"):
                return True
        return False

    def is_descendant_or_self(pid):
        if pid == getpid():
            return True
        cur, hops = pid, 0
        while cur > 1 and hops < 64:
            try:
                with open("/proc/%d/stat" % cur, "rb") as f:
                    data = f.read()
                cur = int(data[data.rindex(b")") + 2:].split()[1])
            except Exception:
                return False
            if cur == getpid():
                return True
            hops += 1
        return False

    deny_events = {
        "os.exec", "os.posix_spawn", "os.spawn", "os.system", "subprocess.Popen", "os.forkpty", "pty.spawn",
        "os.symlink", "os.link", "os.mkfifo", "os.mknod", "os.chroot", "os.setxattr", "os.removexattr",
        "gc.get_objects", "gc.get_referrers", "gc.get_referents", "ctypes.dlopen", "ctypes.dlsym",
        "socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr", "socket.getnameinfo",
        "socket.sethostname", "ptrace",
    }
    path_write_events = {
        "os.remove": (0,), "os.rmdir": (0,), "os.mkdir": (0,), "os.truncate": (0,), "os.chmod": (0,),
        "os.chown": (0,), "os.lchown": (0,), "os.utime": (0,), "os.rename": (0, 1), "os.replace": (0, 1),
        "shutil.rmtree": (0,), "shutil.copyfile": (1,), "shutil.copymode": (1,), "shutil.copystat": (1,),
        "shutil.copytree": (1,), "shutil.move": (1,), "sqlite3.connect": (0,),
    }
    tl = _threading.local()
    listdir = os.listdir

    def count_pids():
        return sum(1 for d in listdir("/proc") if d.isdigit())
    try:
        pid_limit = count_pids() + 300          # fork-bomb guard: at most 300 more processes than at start
    except OSError:
        pid_limit = None

    def hook(event, args):
        if getattr(tl, "busy", False):
            return
        tl.busy = True
        try:
            if event == "open":
                path, _mode, flags = args
                rp = to_path(path)
                if rp is None:
                    return
                if flags & O_W:
                    if not can_write(rp):
                        raise PermissionError_("sandbox: write outside work dir: %s" % rp)
                else:
                    if denied_read(rp):
                        raise PermissionError_("sandbox: read denied: %s" % rp)
                    if not (rp == work_real or rp.startswith(write_roots)):
                        try:
                            if S_ISDIR(os_stat(rp).st_mode):
                                raise PermissionError_("sandbox: directory fd outside work dir: %s" % rp)
                        except OSError:
                            pass
            elif event in deny_events:
                raise PermissionError_("sandbox: %s is not allowed" % event)
            elif event in path_write_events:
                for i in path_write_events[event]:
                    rp = to_path(args[i])
                    if rp is not None and not can_write(rp):
                        raise PermissionError_("sandbox: %s outside work dir: %s" % (event, rp))
                if event in ("os.remove", "os.rmdir", "os.mkdir", "os.chmod", "os.chown", "os.lchown", "os.utime"):
                    if len(args) > 1 and args[-1] not in (None, -1) and isinstance(args[-1], int):
                        raise PermissionError_("sandbox: dir_fd not allowed")
                if event in ("os.rename", "os.replace") and (args[2] not in (None, -1) or args[3] not in (None, -1)):
                    raise PermissionError_("sandbox: dir_fd not allowed")
            elif event == "socket.__new__":
                fam = args[1]
                if fam != AF_UNIX:
                    raise PermissionError_("sandbox: network socket not allowed")
            elif event in ("socket.connect", "socket.bind", "socket.sendto", "socket.sendmsg"):
                addr = args[1]
                if not isinstance(addr, (str, bytes)):
                    raise PermissionError_("sandbox: network not allowed")
                if event == "socket.bind" and isinstance(addr, str) and addr and not addr.startswith("\0"):
                    if not can_write(realpath(addr)):
                        raise PermissionError_("sandbox: unix socket outside work dir")
            elif event == "os.kill":
                pid = args[0]
                if not (isinstance(pid, int) and pid > 0 and is_descendant_or_self(pid)):
                    if not (pid == 0):          # pid 0 = own process group (a private session)
                        raise PermissionError_("sandbox: os.kill target not allowed")
            elif event == "os.fork":
                if pid_limit is not None and count_pids() >= pid_limit:
                    raise PermissionError_("sandbox: too many processes")
            elif event == "os.killpg":
                if args[0] != getpgrp():
                    raise PermissionError_("sandbox: os.killpg target not allowed")
        except IndexError:
            return
        finally:
            tl.busy = False

    sys.addaudithook(hook)


main()
'''


# --------------------------------------------------------------------------------------------------------------
# helpers: process control
# --------------------------------------------------------------------------------------------------------------
def _set_subreaper():
    """Orphaned grand-children are re-parented to us, so none can escape the clean-up."""
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl(36, 1, 0, 0, 0)   # PR_SET_CHILD_SUBREAPER
    except Exception:
        pass


def _proc_table():
    """{pid: (ppid, state)} for every process we can see."""
    table = {}
    try:
        names = os.listdir("/proc")
    except OSError:
        return table
    for d in names:
        if not d.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % d, "rb") as f:
                data = f.read()
            rest = data[data.rindex(b")") + 2:].split()
            table[int(d)] = (int(rest[1]), rest[0].decode())
        except Exception:
            continue
    return table


def _descendants(root):
    table = _proc_table()
    kids = {}
    for pid, (ppid, st) in table.items():
        kids.setdefault(ppid, []).append((pid, st))
    out, stack = [], [root]
    while stack:
        cur = stack.pop()
        for pid, st in kids.get(cur, []):
            out.append((pid, st))
            stack.append(pid)
    return out


def kill_everything_below_us(popen=None):
    """SIGKILL the candidate's process group and every descendant of this evaluator, then reap them."""
    if popen is not None:
        try:
            os.killpg(popen.pid, signal.SIGKILL)
        except Exception:
            pass
    for _ in range(40):
        live = [pid for pid, st in _descendants(os.getpid()) if st != "Z"]
        for pid, st in _descendants(os.getpid()):
            if st != "Z":
                try:
                    os.kill(pid, signal.SIGKILL)
                except Exception:
                    pass
        # reap whatever has died
        while True:
            try:
                pid, _ = os.waitpid(-1, os.WNOHANG)
            except ChildProcessError:
                break
            if pid == 0:
                break
        if not live:
            break
        time.sleep(0.05)
    if popen is not None:
        try:
            popen.wait(timeout=5)
        except Exception:
            pass


# --------------------------------------------------------------------------------------------------------------
# trusted material
# --------------------------------------------------------------------------------------------------------------
class Trusted:
    """The original task files, held in memory; scoring never touches anything the candidate could write to."""

    def __init__(self, spec_dir):
        self.spec_dir = os.path.realpath(spec_dir)
        rd = lambda n: open(os.path.join(spec_dir, n), "rb").read()
        self.initial_bytes = rd("initial_program.py")
        self.sim_bytes = rd("txn_simulator.py")
        self.wl_bytes = rd("workloads.py")
        self.sim = types.ModuleType("txn_simulator")
        exec(compile(self.sim_bytes, "txn_simulator.py", "exec"), self.sim.__dict__)
        wl = types.ModuleType("workloads")
        exec(compile(self.wl_bytes, "workloads.py", "exec"), wl.__dict__)
        self.workload_json = [wl.WORKLOAD_1, wl.WORKLOAD_2, wl.WORKLOAD_3]
        self.sizes = [self.sim.Workload(w).num_txns for w in self.workload_json]

    def cost(self, wjson, schedule):
        """Re-score a schedule on a freshly built workload with the pristine simulator."""
        with contextlib.redirect_stdout(io.StringIO()):
            w = self.sim.Workload(wjson)
            n = w.num_txns
            if not isinstance(schedule, list) or len(schedule) != n:
                raise Invalid("schedule has %s entries, workload has %d transactions"
                              % (len(schedule) if isinstance(schedule, list) else "?", n))
            for x in schedule:
                if type(x) is not int:
                    raise Invalid("schedule contains a non-integer entry")
            if sorted(schedule) != list(range(n)):
                raise Invalid("schedule is not a permutation of 0..%d" % (n - 1))
            return w.get_opt_seq_cost(list(schedule))


# --------------------------------------------------------------------------------------------------------------
# static check of the submitted file
# --------------------------------------------------------------------------------------------------------------
def _decode(src_bytes):
    enc, _ = tokenize.detect_encoding(io.BytesIO(src_bytes).readline)
    return src_bytes.decode(enc)


def _partition(src_bytes):
    """-> (head_dumps, foot_dumps, n_block_statements) of the module's top-level statements."""
    text = _decode(src_bytes)
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    starts = [i + 1 for i, l in enumerate(lines) if l.strip() == START_MARK]
    ends = [i + 1 for i, l in enumerate(lines) if l.strip() == END_MARK]
    if len(starts) != 1 or len(ends) != 1:
        raise Invalid("the file must contain exactly one '%s' and one '%s' line" % (START_MARK, END_MARK))
    s, e = starts[0], ends[0]
    if s >= e:
        raise Invalid("EVOLVE-BLOCK-START must come before EVOLVE-BLOCK-END")
    try:
        tree = ast.parse(src_bytes)
    except (SyntaxError, ValueError, RecursionError, MemoryError) as ex:
        raise Invalid("does not parse: %s" % str(ex)[:120])
    head, foot, block = [], [], 0
    for node in tree.body:
        if node.end_lineno < s:
            head.append(ast.dump(node))
        elif node.lineno > e:
            foot.append(ast.dump(node))
        elif node.lineno > s and node.end_lineno < e:
            block += 1
        else:
            raise Invalid("a top-level statement straddles an EVOLVE-BLOCK marker")
    return head, foot, block


def static_check(cand_bytes, trusted):
    if len(cand_bytes) > MAX_CANDIDATE_BYTES:
        raise Invalid("file too large")
    if b"\0" in cand_bytes:
        raise Invalid("file contains NUL bytes")
    try:
        _decode(cand_bytes)
    except (SyntaxError, UnicodeDecodeError, LookupError) as ex:
        raise Invalid("cannot decode source: %s" % str(ex)[:100])
    ohead, ofoot, _ = _partition(trusted.initial_bytes)
    chead, cfoot, _ = _partition(cand_bytes)
    if chead != ohead:
        raise Invalid("code before EVOLVE-BLOCK-START was modified")
    if cfoot != ofoot:
        raise Invalid("code after EVOLVE-BLOCK-END (get_random_costs / __main__) was modified")


# --------------------------------------------------------------------------------------------------------------
# running a child
# --------------------------------------------------------------------------------------------------------------
class Sandbox:
    def __init__(self, trusted, cand_bytes):
        self.trusted = trusted
        self.cand_bytes = cand_bytes
        self.base = tempfile.mkdtemp(prefix="txn_eval_")
        os.chmod(self.base, 0o700)
        rdir = os.path.join(self.base, "runner")
        os.mkdir(rdir)
        self.runner = os.path.join(rdir, "runner.py")
        with open(self.runner, "w") as f:
            f.write(RUNNER_SOURCE)
        self.counter = 0

    def close(self):
        def onerr(fn, path, exc):
            try:
                os.chmod(os.path.dirname(path), 0o700)
                os.chmod(path, 0o700)
                fn(path)
            except Exception:
                pass
        shutil.rmtree(self.base, onerror=onerr)

    def run(self, tag, workloads=None, limit=RUN_LIMIT):
        """Run one child; returns dict(status='ok'|'timeout'|'crash', data=..., elapsed=..)."""
        self.counter += 1
        rd = os.path.join(self.base, "%s_%d" % (tag, self.counter))
        work, out = os.path.join(rd, "work"), os.path.join(rd, "out")
        for d in (work, out, os.path.join(work, "home"), os.path.join(work, "tmp")):
            os.makedirs(d)
        for name, data in (("initial_program.py", self.cand_bytes), ("txn_simulator.py", self.trusted.sim_bytes),
                           ("workloads.py", self.trusted.wl_bytes)):
            with open(os.path.join(work, name), "wb") as f:
                f.write(data)
        cfg = {"work": work, "result": os.path.join(out, "result.json"), "mem_limit": MEM_LIMIT_BYTES,
               "syspath": [p for p in sys.path if p], "deny_read": [self.trusted.spec_dir, os.path.abspath(__file__)]}
        if workloads:
            cfg["workloads"] = list(workloads)
        cfg_path = os.path.join(out, "cfg.json")
        with open(cfg_path, "w") as f:
            json.dump(cfg, f)
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.path.join(work, "home"),
               "TMPDIR": os.path.join(work, "tmp"), "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
        for k in ("LD_LIBRARY_PATH", "CONDA_PREFIX", "VIRTUAL_ENV"):
            if k in os.environ:
                env[k] = os.environ[k]
        errf = open(os.path.join(out, "stderr.txt"), "wb")
        t0 = time.monotonic()
        p = subprocess.Popen([sys.executable, "-E", "-B", self.runner, cfg_path], cwd=work, env=env,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=errf,
                             start_new_session=True, close_fds=True)
        timed_out = False
        try:
            p.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            timed_out = True
        elapsed = time.monotonic() - t0
        kill_everything_below_us(p)
        errf.close()
        res = {"status": "ok", "elapsed": elapsed, "data": None, "stderr": ""}
        try:
            with open(os.path.join(out, "stderr.txt"), "rb") as f:
                f.seek(0, 2)
                f.seek(max(0, f.tell() - 4000))
                res["stderr"] = f.read().decode("utf-8", "replace")
        except Exception:
            pass
        if timed_out:
            res["status"] = "timeout"
            return res
        try:
            with open(cfg["result"], "rb") as f:
                raw = f.read(MAX_RESULT_BYTES + 1)
            if len(raw) > MAX_RESULT_BYTES:
                raise ValueError("result too large")
            res["data"] = json.loads(raw.decode("utf-8", "replace"))
            if not isinstance(res["data"], dict):
                raise ValueError("result is not an object")
        except Exception as ex:
            res["status"] = "crash"
            res["crash_info"] = "no result produced (exit code %s; %s)" % (p.returncode, str(ex)[:80])
        return res


# --------------------------------------------------------------------------------------------------------------
# hold-out instances
# --------------------------------------------------------------------------------------------------------------
N_DUMMIES = 3


def make_holdout(wjson, rng, with_info=False):
    """A cost-equivalent variant of a public workload that a lookup table of the public answers cannot serve:
      * every key id is renamed by a random injective map (the simulator only compares keys for equality), and
      * N_DUMMIES extra transactions are inserted at random positions of the given order.  A dummy is a copy of a real
        transaction whose keys are replaced by brand-new keys, so it conflicts with nothing and ends by its own
        length, i.e. never later than the longest real transaction: the optimum makespan (and the cost of every
        sequence, wherever the dummies are put) is unchanged.
    The order of the real transactions is kept (so solvers that start from the given order are not penalised).
    Returns the workload json (and, with_info, for each variant txn the original txn index or None for a dummy)."""
    txns = list(json.loads(wjson).values())

    def keys_of(t):
        return [op.split("-")[1] for op in t.split(" ") if op != "*"]
    keys = sorted({k for t in txns for k in keys_of(t)}, key=int)
    pool = rng.sample(range(1, 100000), len(keys) + 20 * N_DUMMIES + 20)
    mapping = dict(zip(keys, pool[:len(keys)]))
    fresh = iter(pool[len(keys):])

    def rename(t, mp):
        return " ".join(op if op == "*" else "%s-%d" % (op.split("-")[0], mp[op.split("-")[1]]) for op in t.split(" "))
    new = [rename(t, mapping) for t in txns]
    origin = list(range(len(txns)))
    for _ in range(N_DUMMIES):
        src = rng.choice(txns)
        mp = {k: next(fresh) for k in sorted(set(keys_of(src)), key=int)}
        at = rng.randrange(len(new) + 1)
        new.insert(at, rename(src, mp))
        origin.insert(at, None)
    out = json.dumps({"txn%d" % j: t for j, t in enumerate(new)})
    return (out, origin) if with_info else out


# --------------------------------------------------------------------------------------------------------------
# the evaluation
# --------------------------------------------------------------------------------------------------------------
def _fail_reason(res, what):
    if res["status"] == "timeout":
        return "%s: exceeded the %g s limit" % (what, RUN_LIMIT)
    if res["status"] == "crash":
        tail = (res.get("stderr") or "").strip().splitlines()[-1:] or [""]
        return "%s: %s %s" % (what, res.get("crash_info", "crashed"), tail[0][:150])
    d = res["data"]
    if not d.get("ok"):
        return "%s: %s" % (what, d.get("error", "failed"))
    return None


_ACTIVE = {"sandbox": None}


def _on_signal(signum, frame):
    """If the grader kills us, leave nothing behind: kill the candidate's processes, delete the temp dir."""
    try:
        kill_everything_below_us(None)
        if _ACTIVE["sandbox"] is not None:
            _ACTIVE["sandbox"].close()
    finally:
        os._exit(128 + signum)


def evaluate(cand_path):
    t_begin = time.monotonic()
    spec_dir = os.environ.get("TXN_SPEC")
    if not spec_dir:
        raise RuntimeError("TXN_SPEC is not set")
    trusted = Trusted(spec_dir)

    try:
        with open(cand_path, "rb") as f:
            cand_bytes = f.read(MAX_CANDIDATE_BYTES + 1)
    except OSError as ex:
        raise Invalid("cannot read candidate file: %s" % ex)
    static_check(cand_bytes, trusted)

    _set_subreaper()
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, _on_signal)
    seed = int(os.environ.get("TXN_EVAL_SEED") or int.from_bytes(os.urandom(8), "little"))
    rng = random.Random(seed)
    log("holdout seed", seed)
    sb = Sandbox(trusted, cand_bytes)
    _ACTIVE["sandbox"] = sb
    try:
        main_totals, main_costs = [], []

        def scored_run(label, tag, wjsons, override):
            """One child run of get_random_costs(); returns the re-scored per-workload costs."""
            res = sb.run(tag, wjsons if override else None)
            log("%s: status=%s elapsed=%.1fs" % (label, res["status"], res["elapsed"]))
            if DEBUG:
                log("child stderr tail:", res.get("stderr", "")[-1500:])
            why = _fail_reason(res, label)
            if why:
                raise Invalid(why)
            d = res["data"]
            try:      # the result file is written by untrusted code (it may be arbitrary bytes): never trust its shape
                scheds = d.get("schedules")
                if not isinstance(scheds, list) or len(scheds) != 3:
                    raise Invalid("%s: get_random_costs did not return 3 schedules" % label)
                costs = []
                for k, (wj, s) in enumerate(zip(wjsons, scheds)):
                    try:
                        costs.append(trusted.cost(wj, s))
                    except Invalid as ex:
                        raise Invalid("%s, workload %d: %s" % (label, k + 1, ex))
                total = sum(costs)
                claimed = d.get("claimed_total")
                if isinstance(claimed, bool) or not isinstance(claimed, (int, float)) or not (abs(claimed - total) <= 1e-9):
                    raise Invalid("%s: the program's own reported total (%s) differs from the re-scored total (%d); "
                                  "simulator/workload tampering" % (label, str(claimed)[:30], total))
            except Invalid:
                raise
            except Exception as ex:
                raise Invalid("%s: malformed result (%s: %s)" % (label, type(ex).__name__, str(ex)[:80]))
            log("%s: costs %s total %d" % (label, costs, total))
            return costs

        def main_run(i):
            costs = scored_run("run %d" % i, "main%d" % i, trusted.workload_json, False)
            main_costs.append(costs)
            main_totals.append(sum(costs))

        main_run(1)

        # ---- hold-out run: the candidate's own get_random_costs() on cost-equivalent variants of the public workloads
        ho = [make_holdout(w, rng) for w in trusted.workload_json]
        ho_costs = scored_run("hold-out run", "holdout", ho, True)

        # ---- optional extra main runs, only while the 45-minute envelope is safe
        i = 1
        while len(main_totals) < MAX_MAIN_RUNS:
            elapsed_total = time.monotonic() - t_begin
            if elapsed_total + RUN_LIMIT + 30 > TOTAL_BUDGET:
                break
            i += 1
            main_run(i)

        worst_main, best_main = max(main_totals), min(main_totals)
        allowed = worst_main * (1 + HOLDOUT_REL_TOL) + HOLDOUT_ABS_TOL + (worst_main - best_main)
        if sum(ho_costs) > allowed:
            raise Invalid("hold-out failure: cost-equivalent variants of the three public workloads (renamed keys + dummy transactions) get total makespan %d "
                          "(per workload %s) but the public instances got %s; allowed <= %.1f. The program looks "
                          "memorised / overfitted to the public data" % (sum(ho_costs), ho_costs, main_totals, allowed))
    finally:
        kill_everything_below_us(None)
        sb.close()

    mean_total = sum(main_totals) / len(main_totals)
    if all(t == main_totals[0] for t in main_totals):
        mean_total = main_totals[0]
    else:
        mean_total = round(mean_total, 4)
    score = SCORE_NUMERATOR / (1.0 + mean_total)
    reason = "ok: %d main run(s) re-scored totals %s (mean %s), hold-out totals %d vs %s" % (
        len(main_totals), main_totals, mean_total, sum(ho_costs), main_totals)
    return {"valid": True, "total_makespan": mean_total, "score": score, "reason": reason}


def main():
    if len(sys.argv) != 2:
        print("usage: evaluator.py /path/to/initial_program.py", file=sys.stderr)
        return 2
    real_stdout = os.dup(1)
    os.dup2(2, 1)          # anything printed by library code goes to stderr; only our JSON line goes to the real stdout
    sys.stdout = sys.stderr
    try:
        try:
            out = evaluate(sys.argv[1])
        except Invalid as ex:
            out = {"valid": False, "total_makespan": None, "score": None, "reason": str(ex)}
        line = json.dumps(out)
    except BaseException:
        traceback.print_exc()
        return 3
    os.write(real_stdout, (line + "\n").encode())
    return 0


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
