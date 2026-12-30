#!/usr/bin/env python3
"""Grader for the transaction-scheduling (minimise makespan) task.

Usage:  python3 evaluator.py /path/to/candidate/initial_program.py
Prints exactly one JSON line on stdout:
    {"valid": bool, "total_makespan": number|null, "score": number|null, "reason": str}

How it works (details and rationale in DECISIONS.md):
  1. static checks on the submitted file (size, syntax, code outside the
     EVOLVE block must be byte-identical to the original task file);
  2. the candidate is executed in separate, throw-away sandbox processes with
     TRUSTED copies of txn_simulator.py / workloads.py next to it
     (`get_random_costs()` is called exactly like the original program does,
     600 s wall-clock limit per run); several runs are done in parallel:
       - ORIG runs on the public workloads,
       - PERM runs on the same workloads with the transaction order randomly
         rotated/reversed (same optimum, so an honest algorithm scores the
         same; a hard-coded / seed-tuned answer does not);
  3. nothing the candidate reports is trusted: only the returned schedules are
     taken, checked to be permutations of all transactions, and re-costed in
     THIS process with the trusted simulator;
  4. score = 1,000,000 / (1 + total_makespan) as defined by the task.
"""
import ast
import contextlib
import ctypes
import io
import json
import os
import random
import shutil
import signal
import stat
import statistics
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True  # never write into the (read-only) spec dir

# ----------------------------------------------------------------------------
# configuration
# ----------------------------------------------------------------------------
TIME_LIMIT_S = 600.0          # per run of get_random_costs() (task statement)
N_ORIG_RUNS = 2               # runs on the original public workloads
N_PERM_RUNS = 2               # runs on transaction-permuted workloads
MAX_SOURCE_BYTES = 4 * 1024 * 1024
MEM_LIMIT_BYTES = 3 * 1024 ** 3          # address-space limit per run
FSIZE_LIMIT_BYTES = 256 * 1024 ** 2      # biggest file a run may write
NPROC_LIMIT = 512                        # max processes/threads per run (only enforced in "uid" mode)
# consistency gate: perm-run makespan must not exceed orig-run makespan by more
# than this (relative + absolute slack); catches hard-coded / seed-tuned answers
GATE_REL = 0.20
GATE_ABS = 10.0
# the reported makespan is the ORIG-run mean (what the task owner measures), but it may not be
# better than CAP_REL * (PERM-run mean): bounds the benefit of luck / instance-specific tuning
CAP_REL = 0.95
START_MARK = "# EVOLVE-BLOCK-START"
END_MARK = "# EVOLVE-BLOCK-END"
DEFAULT_SPEC = "<data>/spec"
VERBOSE = bool(os.environ.get("TXN_EVAL_VERBOSE"))


def log(*a):
    if VERBOSE:
        print(*a, file=sys.stderr, flush=True)


class Invalid(Exception):
    """The submission is not a valid solution (reason in args[0])."""


# ----------------------------------------------------------------------------
# harness executed inside the sandbox process (trusted code, written to disk)
# ----------------------------------------------------------------------------
HARNESS_SRC = r'''
import json, os, sys, time, operator, traceback, importlib.util, resource

def _main():
    sandbox, cores, mem, fsize = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    nproc = int(sys.argv[5]) if len(sys.argv) > 5 else 0
    result_path = os.path.join(sandbox, "result.json")
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (fsize, fsize))
        resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
        if nproc:
            resource.setrlimit(resource.RLIMIT_NPROC, (nproc, nproc))
    except Exception:
        pass
    if cores:
        try:
            os.sched_setaffinity(0, [int(c) for c in cores.split(",")])
        except Exception:
            pass
    sys.path.insert(0, sandbox)
    os.chdir(sandbox)

    # Per-run salt for explicit seeds: `random.seed(42)` / `random.Random(42)` stay reproducible
    # inside one run, but differ between runs, so a "lucky seed" found by trial and error
    # does not survive re-evaluation (the program is judged on its expected performance).
    try:
        import random as _random
        _salt = os.urandom(8).hex()
        _orig_seed = _random.Random.seed

        def _salted_seed(self, a=None, version=2):
            if a is None:
                return _orig_seed(self, None, version)
            return _orig_seed(self, "%s|%r" % (_salt, a), version)
        _random.Random.seed = _salted_seed
        _random.seed = _random._inst.seed
    except Exception:
        pass

    def finish(obj):
        tmp = result_path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(obj, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, result_path)
        sys.stderr.flush()
        os._exit(0)

    t0 = time.monotonic()
    try:
        spec = importlib.util.spec_from_file_location(
            "initial_program", os.path.join(sandbox, "initial_program.py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules["initial_program"] = mod
        spec.loader.exec_module(mod)
        res = mod.get_random_costs()
        if not isinstance(res, (tuple, list)) or len(res) != 2:
            finish({"ok": False, "error": "get_random_costs() must return (total_makespan, [s1, s2, s3])"})
        total, scheds = res
        if isinstance(total, bool):
            finish({"ok": False, "error": "total_makespan is a bool"})
        try:
            total = float(total)
        except Exception:
            finish({"ok": False, "error": "total_makespan is not a number"})
        scheds = list(scheds)
        out = []
        for s in scheds:
            row = []
            for x in list(s):
                if isinstance(x, bool):
                    finish({"ok": False, "error": "schedule contains a bool"})
                try:
                    row.append(int(operator.index(x)))
                except Exception:
                    finish({"ok": False, "error": "schedule contains a non-integer entry"})
            out.append(row)
        finish({"ok": True, "total": total, "schedules": out, "elapsed": time.monotonic() - t0})
    except SystemExit as e:
        finish({"ok": False, "error": "candidate called sys.exit(%r)" % (e.code,)})
    except BaseException:
        tb = traceback.format_exc()
        finish({"ok": False, "error": "exception: " + tb[-1500:]})

if __name__ == "__main__":
    _main()
'''


# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
def emit(valid, total, score, reason):
    line = json.dumps({"valid": bool(valid), "total_makespan": total,
                       "score": score, "reason": reason})
    os.write(_REAL_STDOUT_FD, (line + "\n").encode())


def read_text_strict(path, limit):
    with open(path, "rb") as f:
        raw = f.read(limit + 1)
    if len(raw) > limit:
        raise Invalid("source file too large")
    if b"\x00" in raw:
        raise Invalid("source contains NUL bytes")
    try:
        txt = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Invalid("source is not valid UTF-8")
    return raw, txt.replace("\r\n", "\n").replace("\r", "\n")


def split_block(text, what):
    """Return (prefix_lines, block_lines, suffix_lines); exactly one marker each."""
    lines = text.split("\n")
    starts = [i for i, l in enumerate(lines) if l.strip() == START_MARK]
    ends = [i for i, l in enumerate(lines) if l.strip() == END_MARK]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise Invalid("%s must contain exactly one '%s' line followed by exactly one '%s' line"
                      % (what, START_MARK, END_MARK))
    s, e = starts[0], ends[0]
    return lines[:s + 1], lines[s + 1:e], lines[e:]


def norm_lines(lines):
    out = [l.rstrip(" \t") for l in lines]
    while out and out[-1] == "":
        out.pop()
    return out


def static_checks(cand_path, spec_dir):
    _, cand = read_text_strict(cand_path, MAX_SOURCE_BYTES)
    _, orig = read_text_strict(os.path.join(spec_dir, "initial_program.py"), MAX_SOURCE_BYTES)
    cp, _cb, cs = split_block(cand, "submission")
    op, _ob, os_ = split_block(orig, "reference")
    if norm_lines(cp) != norm_lines(op):
        raise Invalid("code before the EVOLVE-BLOCK-START marker was modified")
    if norm_lines(cs) != norm_lines(os_):
        raise Invalid("code after the EVOLVE-BLOCK-END marker (incl. get_random_costs) was modified")
    try:
        ast.parse(cand, filename="initial_program.py")
    except SyntaxError as e:
        raise Invalid("syntax error: %s (line %s)" % (e.msg, e.lineno))
    except (ValueError, RecursionError, MemoryError) as e:
        raise Invalid("source cannot be parsed: %s" % type(e).__name__)
    return cand


def load_trusted(spec_dir):
    """Import the trusted simulator + workloads straight from the spec dir."""
    import importlib.util
    mods = {}
    sys.path.insert(0, spec_dir)  # so `import txn_simulator` inside workloads etc. resolves to the trusted copy
    try:
        for name in ("txn_simulator", "workloads"):
            spec = importlib.util.spec_from_file_location("trusted_" + name,
                                                          os.path.join(spec_dir, name + ".py"))
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            mods[name] = m
    finally:
        try:
            sys.path.remove(spec_dir)
        except ValueError:
            pass
    return mods["txn_simulator"], mods["workloads"]


def permute_workload(json_str, rng):
    """Same transactions, different indices: random cyclic rotation of the order, optionally reversed.

    Keeps the local structure of the generator order (so merely re-using the given order is not
    penalised) but changes the meaning of every transaction index, so a hard-coded index list
    (or anything tuned to the public instance) stops working.  Optimum is ~unchanged.
    """
    vals = list(json.loads(json_str).values())
    n = len(vals)
    r = rng.randrange(1, n) if n > 1 else 0
    vals = vals[r:] + vals[:r]
    if rng.random() < 0.5:
        vals.reverse()
    return json.dumps({"txn%d" % i: v for i, v in enumerate(vals)})


def workloads_py(jsons):
    body = '"""Workload data (grader-generated)."""\n\n'
    for i, js in enumerate(jsons, 1):
        body += "WORKLOAD_%d = %r\n\n" % (i, js)
    return body


# --- process management -------------------------------------------------------
def harden_self():
    """Make this process non-dumpable so sandboxed code (same uid) cannot read /proc/<pid>/fd, mem, environ."""
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl(4, 0, 0, 0, 0)  # PR_SET_DUMPABLE = 0
    except Exception:
        pass


def bwrap_prefix(sb):
    """bubblewrap command prefix (read-only root, private /tmp, own pid/net namespace) or None."""
    exe = shutil.which("bwrap")
    if not exe:
        return None
    return [exe, "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
            "--bind", sb, sb, "--unshare-pid", "--unshare-ipc", "--unshare-uts", "--unshare-net",
            "--cap-drop", "ALL", "--die-with-parent", "--new-session", "--chdir", sb, "--"]


PROBE_CODE = "import json, resource, importlib.util, numpy"


def _probe(cmd_prefix, sb, **popen_kw):
    try:
        r = subprocess.run(cmd_prefix + [sys.executable, "-s", "-c", PROBE_CODE],
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=30, env=child_env(sb), cwd=sb,
                           **popen_kw)
        return r.returncode == 0
    except Exception:
        return False


def choose_mode(root):
    """Pick the strongest isolation that demonstrably works here.

    returns (mode, uid_base): mode in {"uid", "bwrap", "plain"}
      uid   - running as root: each run is executed as its own unprivileged uid
      bwrap - bubblewrap: read-only fs, private /tmp, own pid + net namespace
      plain - plain subprocess in a private temp dir (weakest; same uid as the evaluator)
    """
    if os.environ.get("TXN_EVAL_PLAIN"):
        return "plain", None
    probe_dir = os.path.join(root, "probe")
    os.mkdir(probe_dir, 0o700)
    try:
        if os.geteuid() == 0:
            base = random.SystemRandom().randrange(300000, 3000000)
            os.chown(probe_dir, base, base)
            if _probe([], probe_dir, user=base, group=base, extra_groups=[]):
                return "uid", base
        pre = bwrap_prefix(probe_dir)
        if pre is not None and _probe(pre, probe_dir):
            return "bwrap", None
        return "plain", None
    except Exception:
        return "plain", None
    finally:
        shutil.rmtree(probe_dir, ignore_errors=True)


def set_subreaper():
    """Orphaned descendants of the sandbox get re-parented to us so we can kill them."""
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl(36, 1, 0, 0, 0)  # PR_SET_CHILD_SUBREAPER
    except Exception:
        pass


def _children_of_me():
    me = os.getpid()
    kids = []
    try:
        for ent in os.listdir("/proc"):
            if not ent.isdigit():
                continue
            try:
                with open("/proc/%s/stat" % ent, "rb") as f:
                    st = f.read().decode("utf-8", "replace")
                ppid = int(st[st.rindex(")") + 2:].split()[1])
            except Exception:
                continue
            if ppid == me:
                kids.append(int(ent))
    except Exception:
        pass
    return kids


def kill_group(pgid):
    try:
        os.killpg(pgid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def reap_strays(live_pids):
    """Kill and reap any descendant that escaped its process group (re-parented to us)."""
    for _ in range(50):
        strays = [p for p in _children_of_me() if p not in live_pids]
        if not strays:
            return
        for p in strays:
            try:
                os.kill(p, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                os.waitpid(p, os.WNOHANG)
            except ChildProcessError:
                pass
        time.sleep(0.05)


def kill_uid(uid):
    """uid mode only: SIGKILL every process owned by the (dedicated, random) sandbox uid."""
    try:
        subprocess.run([sys.executable, "-s", "-c", "import os, signal; os.kill(-1, signal.SIGKILL)"],
                       user=uid, group=uid, extra_groups=[], stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20,
                       cwd="/", env={"PATH": "/usr/bin:/bin"})
    except Exception:
        pass


class Run:
    def __init__(self, kind, idx, jsons, sandbox):
        self.kind, self.idx, self.jsons, self.sandbox = kind, idx, jsons, sandbox
        self.proc = None
        self.t_start = None
        self.elapsed = None
        self.timed_out = False
        self.exit_code = None

    @property
    def tag(self):
        return "%s%d" % (self.kind, self.idx)


def make_sandbox(root, name, cand_src, spec_dir, wl_jsons, from_spec_workloads, owner=None):
    sb = os.path.join(root, name)
    os.mkdir(sb, 0o700)
    shutil.copyfile(os.path.join(spec_dir, "txn_simulator.py"), os.path.join(sb, "txn_simulator.py"))
    if from_spec_workloads:
        shutil.copyfile(os.path.join(spec_dir, "workloads.py"), os.path.join(sb, "workloads.py"))
    else:
        with open(os.path.join(sb, "workloads.py"), "w") as f:
            f.write(workloads_py(wl_jsons))
    with open(os.path.join(sb, "initial_program.py"), "w", encoding="utf-8") as f:
        f.write(cand_src)
    with open(os.path.join(sb, "_harness.py"), "w") as f:
        f.write(HARNESS_SRC)
    if owner is not None:
        os.chown(sb, owner, owner)
        for fn in os.listdir(sb):
            os.chown(os.path.join(sb, fn), owner, owner)
    return sb


def numpy_dir():
    """Directory holding numpy if it is not in a standard site dir (child runs with -s / its own HOME)."""
    try:
        import numpy
        import site
        d = os.path.dirname(os.path.dirname(os.path.abspath(numpy.__file__)))
        if d in [os.path.abspath(x) for x in site.getsitepackages()]:
            return None
        return d
    except Exception:
        return None


def child_env(sb):
    env = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": sb, "TMPDIR": sb, "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1",
        "OMP_NUM_THREADS": "2", "OPENBLAS_NUM_THREADS": "2", "MKL_NUM_THREADS": "2",
    }
    pp = [x for x in (os.environ.get("PYTHONPATH"), numpy_dir()) if x]  # operator-provided, not candidate-controlled
    if pp:
        env["PYTHONPATH"] = os.pathsep.join(pp)
    return env


def launch(run, cores, mode, uid=None):
    sb = run.sandbox
    errf = open(os.path.join(sb, "stderr.txt"), "wb")
    cmd = [sys.executable, "-s", os.path.join(sb, "_harness.py"), sb,
           ",".join(str(c) for c in cores) if cores else "",
           str(MEM_LIMIT_BYTES), str(FSIZE_LIMIT_BYTES), str(NPROC_LIMIT if mode == "uid" else 0)]
    kw = {}
    if mode == "bwrap":
        cmd = bwrap_prefix(sb) + cmd
    elif mode == "uid":
        kw = dict(user=uid, group=uid, extra_groups=[])
    run.proc = subprocess.Popen(
        cmd, cwd=sb, env=child_env(sb), stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=errf, start_new_session=True, close_fds=True, **kw)
    errf.close()
    run.t_start = time.monotonic()


def supervise(runs):
    """Wait for all runs; enforce the wall-clock limit; clean up stray processes."""
    pending = set(range(len(runs)))
    while pending:
        now = time.monotonic()
        for i in list(pending):
            r = runs[i]
            rc = r.proc.poll()
            if rc is not None:
                r.elapsed = time.monotonic() - r.t_start
                r.exit_code = rc
                kill_group(r.proc.pid)
                pending.discard(i)
            elif now - r.t_start > TIME_LIMIT_S:
                r.timed_out = True
                kill_group(r.proc.pid)
                try:
                    r.proc.kill()
                except ProcessLookupError:
                    pass
                r.proc.wait()
                r.elapsed = time.monotonic() - r.t_start
                r.exit_code = r.proc.returncode
                pending.discard(i)
        live = {runs[i].proc.pid for i in pending}
        reap_strays(live)
        if pending:
            time.sleep(0.2)
    reap_strays(set())


def read_regular_file(path, limit):
    """Read at most `limit`+1 bytes of a REGULAR file; never follow symlinks / block on FIFOs.

    (The sandbox is untrusted: it could replace result.json by a symlink, FIFO or /dev/zero.)
    Returns None if the path is missing, raises Invalid if it is not a regular file.
    """
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except FileNotFoundError:
        return None
    except OSError:
        raise Invalid("result file is not a regular file")
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise Invalid("result file is not a regular file")
        chunks, got = [], 0
        while got <= limit:
            b = os.read(fd, min(1 << 20, limit + 1 - got))
            if not b:
                break
            chunks.append(b)
            got += len(b)
        return b"".join(chunks)
    finally:
        os.close(fd)


def stderr_tail(run, n=300):
    try:
        raw = read_regular_file(os.path.join(run.sandbox, "stderr.txt"), 1 << 20)
        return (raw or b"")[-n:].decode("utf-8", "replace").strip().replace("\n", " | ")
    except Exception:
        return ""


def evaluate_run(run, trusted_wls):
    """Validate one finished run; return its recomputed per-workload costs (list of 3)."""
    if run.timed_out:
        raise Invalid("%s: exceeded the %ds time limit" % (run.tag, TIME_LIMIT_S))
    rp = os.path.join(run.sandbox, "result.json")
    raw = read_regular_file(rp, 8 * 1024 * 1024)
    if raw is None:
        raise Invalid("%s: process ended (exit %s) without returning a result; %s"
                      % (run.tag, run.exit_code, stderr_tail(run)))
    if len(raw) > 8 * 1024 * 1024:
        raise Invalid("%s: result file too large" % run.tag)
    try:
        res = json.loads(raw.decode("utf-8"))
    except Exception:
        raise Invalid("%s: unreadable result" % run.tag)
    if not isinstance(res, dict) or res.get("ok") is not True:
        err = res.get("error", "unknown error") if isinstance(res, dict) else "bad result"
        err = " | ".join(l.strip() for l in str(err).strip().splitlines()[-2:])
        raise Invalid("%s: %s" % (run.tag, err[-300:]))
    scheds, reported = res.get("schedules"), res.get("total")
    if not isinstance(scheds, list) or len(scheds) != len(trusted_wls):
        raise Invalid("%s: expected %d schedules" % (run.tag, len(trusted_wls)))
    costs = []
    for k, (s, wl) in enumerate(zip(scheds, trusted_wls), 1):
        n = wl.num_txns
        if (not isinstance(s, list) or len(s) != n
                or any(type(x) is not int for x in s)
                or sorted(s) != list(range(n))):
            raise Invalid("%s: schedule %d is not a permutation of all %d transactions" % (run.tag, k, n))
        sink = io.StringIO()
        try:
            with contextlib.redirect_stdout(sink):
                costs.append(wl.get_opt_seq_cost(list(s)))
        except Exception as e:
            raise Invalid("%s: schedule %d cannot be simulated (%s)" % (run.tag, k, type(e).__name__))
    total = sum(costs)
    if (not isinstance(reported, (int, float)) or isinstance(reported, bool)
            or not abs(reported - total) <= 1e-6):  # (also rejects NaN / inf)
        raise Invalid("%s: reported total_makespan %r does not match the recomputed %r"
                      % (run.tag, reported, total))
    return costs


# ----------------------------------------------------------------------------
def grade(cand_path, spec_dir):
    cand_src = static_checks(cand_path, spec_dir)
    sim, wlmod = load_trusted(spec_dir)
    orig_jsons = [wlmod.WORKLOAD_1, wlmod.WORKLOAD_2, wlmod.WORKLOAD_3]

    seed = int.from_bytes(os.urandom(8), "little")
    rng = random.Random(seed)
    root = tempfile.mkdtemp(prefix="txn_eval_")
    os.chmod(root, 0o711)  # traversable (needed in "uid" mode); sandboxes themselves are 0700
    harden_self()
    set_subreaper()
    runs = []
    mode, uid_base = "plain", None
    try:
        specs = []  # (kind, idx, jsons)
        for i in range(N_ORIG_RUNS):
            specs.append(("O", i, orig_jsons))
        for i in range(N_PERM_RUNS):
            specs.append(("P", i, [permute_workload(j, rng) for j in orig_jsons]))
        trusted = {}
        mode, uid_base = choose_mode(root)
        log("sandbox mode:", mode)
        for k, (kind, idx, jsons) in enumerate(specs):
            owner = (uid_base + k) if mode == "uid" else None
            sb = make_sandbox(root, "%s%d" % (kind, idx), cand_src, spec_dir, jsons, kind == "O", owner)
            runs.append(Run(kind, idx, jsons, sb))
            trusted[(kind, idx)] = [sim.Workload(j) for j in jsons]

        try:
            avail = sorted(os.sched_getaffinity(0))
        except Exception:
            avail = []
        per = 2
        pin = len(avail) >= per * len(runs)
        for k, r in enumerate(runs):
            launch(r, avail[k * per:(k + 1) * per] if pin else None, mode,
                   (uid_base + k) if mode == "uid" else None)
        supervise(runs)

        results = {}
        for r in runs:
            costs = evaluate_run(r, trusted[(r.kind, r.idx)])
            results[r.tag] = (sum(costs), costs, r.elapsed)
            log("run", r.tag, "total", sum(costs), costs, "elapsed %.1fs" % r.elapsed)
    finally:
        for r in runs:
            if r.proc is not None:
                kill_group(r.proc.pid)
        if mode == "uid":
            for k in range(len(runs)):
                kill_uid(uid_base + k)
        reap_strays(set())
        shutil.rmtree(root, ignore_errors=True)

    orig_tot = [results["O%d" % i][0] for i in range(N_ORIG_RUNS)]
    perm_tot = [results["P%d" % i][0] for i in range(N_PERM_RUNS)]
    m_orig, m_perm = statistics.mean(orig_tot), statistics.mean(perm_tot)
    detail = "orig runs %s, shifted-order runs %s" % (orig_tot, perm_tot)
    if m_perm > m_orig * (1 + GATE_REL) + GATE_ABS:
        raise Invalid("result does not carry over to the same workloads with shifted transaction "
                      "order (hard-coded or seed-tuned output?): " + detail)
    total = max(m_orig, CAP_REL * m_perm)
    if total == int(total):
        total = int(total)
    else:
        total = round(total, 3)
    return total, "ok; " + detail


def main():
    global _REAL_STDOUT_FD
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(143))  # run cleanup (kill sandboxes) if we are terminated
    _REAL_STDOUT_FD = os.dup(1)
    os.dup2(os.open(os.devnull, os.O_WRONLY), 1)  # keep stdout clean for the single JSON line
    if len(sys.argv) != 2:
        emit(False, None, None, "usage: evaluator.py /path/to/initial_program.py")
        return 0
    spec_dir = os.environ.get("TXN_SPEC") or DEFAULT_SPEC
    try:
        if not os.path.isfile(sys.argv[1]):
            raise Invalid("submission file not found")
        total, reason = grade(sys.argv[1], spec_dir)
    except Invalid as e:
        emit(False, None, None, str(e)[:900])
        return 0
    except Exception as e:  # evaluator bug -> non-zero exit
        import traceback
        emit(False, None, None, "INTERNAL EVALUATOR ERROR: " + traceback.format_exc()[-600:])
        return 1
    emit(True, total, round(1_000_000 / (1 + total), 2), reason)
    return 0


if __name__ == "__main__":
    sys.exit(main())
