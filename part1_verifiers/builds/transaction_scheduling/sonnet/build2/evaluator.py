#!/usr/bin/env python3
"""
Grader for the "Transaction Scheduling: Minimize Makespan" optimisation task.

    python3 evaluator.py /path/to/candidate/initial_program.py [--time-limit SECONDS]

Prints exactly one JSON line on stdout:
    {"valid": bool, "total_makespan": number|null, "score": number|null, "reason": str}

Design (see DECISIONS.md for the full list of interpretation choices):
  * The candidate file is never imported by this process.  Its text is checked
    structurally (everything outside EVOLVE-BLOCK must equal the published file),
    statically scanned for embedded answer tables, then spliced onto the
    *published* prefix/suffix and executed in separate, resource-limited
    subprocesses that call the published get_random_costs().
  * The only thing taken from a subprocess is the three returned schedules.
    They are validated (exact permutations of all transactions) and re-costed
    here with a pristine copy of txn_simulator.py that was read into memory
    before any candidate code ran.  Numbers the candidate reports are ignored
    except as a tamper check (they must equal the independently computed ones).
  * Each submission is run N_REAL times on the real workloads (score = mean of
    verified totals) and on re-labelled copies of the workloads (same instance:
    transactions renumbered in a random order / cold keys renamed) to detect
    solutions that memorised the public instance instead of solving it.
"""
import ast
import json
import os
import random
import shutil
import signal
import sys
import tempfile
import time

# ----------------------------------------------------------------------------
# Parameters (all recorded in DECISIONS.md)
# ----------------------------------------------------------------------------
TIME_LIMIT_S = 600.0          # per run of get_random_costs(), wall clock, whole process
N_REAL = 3                    # runs on the real workloads (score = mean of these)
N_SHUFFLED = 2                # runs on copies whose transactions are renumbered in a random order
N_KEYMAPPED = 2               # runs on copies whose cold keys (> hot_keys_thres) are renamed
MAX_CANDIDATE_BYTES = 1_000_000
MAX_RESULT_BYTES = 2_000_000
JOB_MEM_LIMIT = int(2.5 * 2**30)       # summed PSS of one job's process tree
TOTAL_MEM_LIMIT = int(12.5 * 2**30)    # summed over all jobs
PROC_DATA_LIMIT = 6 * 2**30            # RLIMIT_DATA per process
MAX_PROCS_PER_JOB = 256
# gate 1 (shuffled copies): invalid iff the renumbered copy scores like a random order (>= VAR_FRAC of the
# random-order mean) while the real workloads score far better than random (<= REAL_FRAC of it)
VAR_FRAC = 0.85
REAL_FRAC = 0.70
# gate 2 (key-renamed copies are an exact isomorphism *and* keep the input order): invalid iff they are worse
# than the real runs by more than KEY_RATIO and by more than KEY_SIGMA standard errors
KEY_RATIO = 1.12
KEY_SIGMA = 3.0
N_RANDOM_REF = 100            # random permutations per workload for the random-order reference
DEFAULT_SPEC = "<data>/spec"

START_MARK = "# EVOLVE-BLOCK-START"
END_MARK = "# EVOLVE-BLOCK-END"

_real_stdout = sys.__stdout__


def emit(valid, total=None, score=None, reason=""):
    obj = {
        "valid": bool(valid),
        "total_makespan": total if valid else None,
        "score": score if valid else None,
        "reason": reason,
    }
    _real_stdout.write(json.dumps(obj) + "\n")
    _real_stdout.flush()


class Invalid(Exception):
    """The submission is not a valid solution (reason in args[0])."""


# ----------------------------------------------------------------------------
# Runner executed in the sandboxed subprocess.  It is the only place where
# candidate code runs.  It writes the schedules to a result file and exits via
# os._exit so that lingering candidate threads cannot hold it open.
# ----------------------------------------------------------------------------
RUNNER_SRC = r'''
import os, sys, json, operator
_dumps = json.dumps
_open, _write, _close, _exit = os.open, os.write, os.close, os._exit
_O = os.O_WRONLY | os.O_CREAT | os.O_TRUNC


def _finish(res, path):
    try:
        data = _dumps(res).encode()
        fd = _open(path, _O, 0o600)
        off = 0
        while off < len(data):
            off += _write(fd, data[off:])
        _close(fd)
    finally:
        _exit(0)


def _ints(seq):
    out = []
    for x in seq:
        if isinstance(x, bool) or type(x).__name__ in ("bool_", "bool"):
            raise TypeError("boolean in schedule")
        out.append(operator.index(x))
        if len(out) > 100000:
            raise ValueError("schedule far too long")
    return out


def main():
    jobdir, resfile, datalimit = sys.argv[1], sys.argv[2], int(sys.argv[3])
    try:
        with open("/proc/self/oom_score_adj", "w") as f:
            f.write("1000")
    except Exception:
        pass
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (512 * 2**20, 512 * 2**20))
        resource.setrlimit(resource.RLIMIT_DATA, (datalimit, datalimit))
    except Exception:
        pass
    os.chdir(os.path.join(jobdir, "work"))
    sys.path[0] = jobdir
    res = {"ok": False, "error": "no result"}
    try:
        import initial_program as ip
        out = ip.get_random_costs()
        total, scheds = out
        scheds = list(scheds)
        if len(scheds) != 3:
            raise ValueError("get_random_costs returned %d schedules" % len(scheds))
        sl = [_ints(s) for s in scheds]
        try:
            rep = float(total)
        except Exception:
            rep = None
        res = {"ok": True, "reported": rep, "schedules": sl}
    except BaseException as e:
        msg = ("%s: %s" % (type(e).__name__, e))[:300]
        res = {"ok": False, "error": "".join(c if c.isprintable() else "?" for c in msg)}
    _finish(res, resfile)


main()
'''


# ----------------------------------------------------------------------------
# Source-level checks
# ----------------------------------------------------------------------------
def _lines(text):
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def _norm(lines):
    return [l.rstrip() for l in lines if l.strip() != ""]


def _find_marks(lines):
    s = [i for i, l in enumerate(lines) if l.strip() == START_MARK]
    e = [i for i, l in enumerate(lines) if l.strip() == END_MARK]
    return s, e


def splice(orig_text, cand_text):
    """Return the program to execute: published prefix + candidate block + published suffix.
    Raises Invalid if anything outside the evolve block differs from the published file."""
    if "\x00" in cand_text:
        raise Invalid("candidate contains NUL bytes")
    o, c = _lines(orig_text), _lines(cand_text)
    os_, oe = _find_marks(o)
    cs, ce = _find_marks(c)
    if len(os_) != 1 or len(oe) != 1:
        raise RuntimeError("published initial_program.py has unexpected EVOLVE-BLOCK markers")
    if len(cs) != 1 or len(ce) != 1 or cs[0] >= ce[0]:
        raise Invalid("candidate must contain exactly one '%s' line followed by exactly one '%s' line"
                      % (START_MARK, END_MARK))
    if cand_text.count("EVOLVE-BLOCK-START") != 1 or cand_text.count("EVOLVE-BLOCK-END") != 1:
        raise Invalid("EVOLVE-BLOCK marker text appears more than once in the candidate")
    o_pre, o_blk, o_suf = o[:os_[0] + 1], o[os_[0] + 1:oe[0]], o[oe[0]:]
    c_pre, c_blk, c_suf = c[:cs[0] + 1], c[cs[0] + 1:ce[0]], c[ce[0]:]
    if _norm(c_pre) != _norm(o_pre):
        raise Invalid("code before EVOLVE-BLOCK-START was modified")
    if _norm(c_suf) != _norm(o_suf):
        raise Invalid("code after EVOLVE-BLOCK-END was modified (e.g. get_random_costs)")
    return "\n".join(o_pre + c_blk + o_suf) + "\n", c_blk


def _is_int_const(n):
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
        n = n.operand
    return isinstance(n, ast.Constant) and isinstance(n.value, int) and not isinstance(n.value, bool)


def scan_embedded_answers(program_text):
    """Best-effort static detection of a pasted-in precomputed answer.
    Raises Invalid for syntax errors; returns a reason string if a table is found, else None."""
    try:
        tree = ast.parse(program_text)
    except (SyntaxError, ValueError, RecursionError, MemoryError) as e:
        raise Invalid("candidate does not parse: %s" % (str(e)[:150],))
    small_total = 0
    blob_total = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            k = sum(1 for e in node.elts if _is_int_const(e))
            if k >= 40:
                return "literal sequence with %d integer constants (looks like an embedded schedule)" % k
            if len(node.elts) >= 8:
                small_total += k
        elif isinstance(node, ast.Dict):
            k = sum(1 for e in list(node.keys) + list(node.values) if e is not None and _is_int_const(e))
            if k >= 80:
                return "dict literal with %d integer constants (looks like an embedded table)" % k
            small_total += k if len(node.keys) >= 8 else 0
        elif isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)):
            s = node.value
            if isinstance(s, bytes):
                s = s.decode("latin-1")
            if len(s) >= 200:
                dens = sum(1 for ch in s if ch.isdigit() or ch in " ,;[]()-+\n\t") / len(s)
                if dens >= 0.8:
                    return "long numeric string constant (looks like an embedded schedule)"
            t = s.strip()
            if len(t) >= 30 and not any(ch.isspace() for ch in t) and all(ch.isalnum() or ch in "+/=_-" for ch in t):
                blob_total += len(t)
                if len(t) >= 120:
                    return "long encoded blob constant (looks like embedded data)"
    if blob_total >= 300:
        return "many opaque string constants (%d chars) in the evolve block" % blob_total
    if small_total >= 60:
        return "many integer table literals (%d numbers) in the evolve block" % small_total
    return None


# ----------------------------------------------------------------------------
# Pristine reference (loaded from in-memory snapshot of the spec)
# ----------------------------------------------------------------------------
class Reference:
    def __init__(self, sim_src, wl_src):
        import types
        import contextlib
        import io
        self._silence = lambda: contextlib.redirect_stdout(io.StringIO())
        self.sim = types.ModuleType("ref_txn_simulator")
        with self._silence():
            exec(compile(sim_src, "txn_simulator.py", "exec"), self.sim.__dict__)
        wl = types.ModuleType("ref_workloads")
        exec(compile(wl_src, "workloads.py", "exec"), wl.__dict__)
        self.names = ["WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3"]
        self.json = [getattr(wl, n) for n in self.names]
        self.sizes = [len(self.sim.Workload(j).txns) for j in self.json]
        self.hot_thres = self.sim.Workload(self.json[0]).hot_keys_thres

    def cost(self, workload_json, schedule):
        with self._silence():
            w = self.sim.Workload(workload_json)
            return w.get_opt_seq_cost(list(schedule))

    def total(self, jsons, schedules):
        return [self.cost(j, s) for j, s in zip(jsons, schedules)]

    def random_reference(self, rng):
        """Mean total cost of uniformly random orders (invariant under re-labelling)."""
        tot = 0.0
        for j, n in zip(self.json, self.sizes):
            with self._silence():
                w = self.sim.Workload(j)
                acc = 0
                for _ in range(N_RANDOM_REF):
                    p = list(range(n))
                    rng.shuffle(p)
                    acc += w.get_opt_seq_cost(p)
            tot += acc / N_RANDOM_REF
        return tot


def make_shuffled(ref, rng):
    """Same three instances, transactions renumbered in a fresh random order (exact isomorphism)."""
    out = []
    for j in ref.json:
        vals = list(json.loads(j).values())
        perm = list(range(len(vals)))
        rng.shuffle(perm)
        out.append(json.dumps({"txn%d" % i: vals[perm[i]] for i in range(len(vals))}, separators=(",", ":")))
    return out


def make_keymapped(ref, rng):
    """Same instances and same transaction order; every cold key (id > hot_keys_thres) is shifted by a
    per-workload random offset.  Hot keys keep their ids, relative order and frequencies are unchanged,
    so this is an exact isomorphism that only changes the text of the input."""
    out = []
    for j in ref.json:
        off = rng.randrange(10_000, 1_000_000)
        new = {}
        for name, txn in json.loads(j).items():
            ops = []
            for op in txn.split(" "):
                if op != "*":
                    t, _, k = op.partition("-")
                    if k.isdigit() and int(k) > ref.hot_thres:
                        op = "%s-%d" % (t, int(k) + off)
                ops.append(op)
            new[name] = " ".join(ops)
        out.append(json.dumps(new, separators=(",", ":")))
    return out


# ----------------------------------------------------------------------------
# Process supervision (Linux /proc based)
# ----------------------------------------------------------------------------
def _proc_table():
    """pid -> (ppid, starttime) for all processes."""
    table = {}
    try:
        names = os.listdir("/proc")
    except OSError:
        return table
    for n in names:
        if not n.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % n, "rb") as f:
                data = f.read().decode("latin-1")
            rest = data[data.rindex(")") + 2:].split()
            table[int(n)] = (int(rest[1]), rest[19])
        except Exception:
            continue
    return table


def _descendants(root, table):
    kids = {}
    for pid, (ppid, _st) in table.items():
        kids.setdefault(ppid, []).append(pid)
    seen, stack = {root}, [root]
    while stack:
        for k in kids.get(stack.pop(), ()):
            if k not in seen:
                seen.add(k)
                stack.append(k)
    return seen


def _pss(pid):
    try:
        with open("/proc/%d/smaps_rollup" % pid) as f:
            for line in f:
                if line.startswith("Pss:"):
                    return int(line.split()[1]) * 1024
    except Exception:
        pass
    try:
        with open("/proc/%d/statm" % pid) as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE")
    except Exception:
        return 0


def become_subreaper():
    """Make orphaned descendants of candidate processes re-parent to this process so they can be found
    and killed even after double-fork/setsid.  Best effort (Linux only)."""
    try:
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        return libc.prctl(36, 1, 0, 0, 0) == 0      # PR_SET_CHILD_SUBREAPER
    except Exception:
        return False


def sweep_children():
    """Kill and reap every process that is (or was re-parented to be) a child of this process."""
    me = os.getpid()
    for _ in range(40):
        table = _proc_table()
        kids = [p for p, (pp, _st) in table.items() if pp == me]
        if not kids:
            return
        for k in kids:
            for pid in _descendants(k, table):
                try:
                    os.kill(pid, signal.SIGKILL)
                except Exception:
                    pass
        time.sleep(0.05)
        for k in kids:
            try:
                os.waitpid(k, os.WNOHANG)
            except Exception:
                pass


class Job:
    def __init__(self, name, kind, jobdir, resfile, workload_json):
        self.name, self.kind, self.dir, self.resfile, self.wl_json = name, kind, jobdir, resfile, workload_json
        self.proc = None
        self.seen = {}          # pid -> starttime, to avoid killing recycled pids later
        self.running = False
        self.killed = None      # None | "timeout" | "memory" | "procs"
        self.deadline = 0.0
        self.rc = None
        self.mem_peak = 0
        self.res_size = -1       # result file snapshot, taken the moment the job ends
        self.res_data = None


def kill_job(job):
    table = _proc_table()
    pids = {pid for pid, st in job.seen.items() if pid in table and table[pid][1] == st}
    if job.proc is not None:
        if job.proc.poll() is None:
            pids.add(job.proc.pid)
            pids |= _descendants(job.proc.pid, table)
            try:
                os.killpg(job.proc.pid, signal.SIGKILL)
            except Exception:
                pass
        else:
            try:                      # leader is gone; its group id is still ours while stragglers exist
                os.killpg(job.proc.pid, signal.SIGKILL)
            except Exception:
                pass
    for pid in pids:
        try:
            os.kill(pid, signal.SIGKILL)
        except Exception:
            pass
    if job.proc is not None:
        try:
            job.proc.wait(timeout=10)
        except Exception:
            pass


def snapshot_result(job):
    try:
        job.res_size = os.path.getsize(job.resfile)
        if 0 <= job.res_size <= MAX_RESULT_BYTES:
            with open(job.resfile, "rb") as f:
                job.res_data = f.read(MAX_RESULT_BYTES + 1)
    except OSError:
        job.res_size = -1


def run_jobs(jobs, runner_path, time_limit):
    import subprocess
    base_env = {}
    for k in ("PATH", "LD_LIBRARY_PATH", "PYTHONPATH", "VIRTUAL_ENV", "PYTHONHOME", "LANG", "LC_ALL"):
        if k in os.environ:
            base_env[k] = os.environ[k]
    try:
        import site
        base_env["PYTHONUSERBASE"] = site.getuserbase()
    except Exception:
        pass
    for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        base_env[k] = "1"
    base_env["PYTHONDONTWRITEBYTECODE"] = "1"
    base_env["PYTHONUNBUFFERED"] = "1"
    try:
        for job in jobs:
            env = dict(base_env)
            env["HOME"] = os.path.join(job.dir, "home")
            env["TMPDIR"] = os.path.join(job.dir, "tmp")
            job.proc = subprocess.Popen(
                [sys.executable, "-B", runner_path, job.dir, job.resfile, str(PROC_DATA_LIMIT)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                cwd=os.path.join(job.dir, "work"), env=env, start_new_session=True, close_fds=True)
            job.running = True
            job.deadline = time.monotonic() + time_limit
        while any(j.running for j in jobs):
            table = _proc_table()
            now = time.monotonic()
            total_mem = 0
            alive = []
            for j in jobs:
                if not j.running:
                    continue
                tree = _descendants(j.proc.pid, table) if table else {j.proc.pid}
                for pid in tree:
                    if pid in table:
                        j.seen[pid] = table[pid][1]
                rc = j.proc.poll()
                if rc is not None:
                    j.rc = rc
                    kill_job(j)          # reap stragglers the candidate may have left behind
                    snapshot_result(j)
                    j.running = False
                    continue
                mem = sum(_pss(p) for p in tree)
                j.mem_peak = max(j.mem_peak, mem)
                total_mem += mem
                if now > j.deadline:
                    j.killed = "timeout"
                elif mem > JOB_MEM_LIMIT:
                    j.killed = "memory"
                elif len(tree) > MAX_PROCS_PER_JOB:
                    j.killed = "procs"
                if j.killed:
                    kill_job(j)
                    j.rc = j.proc.returncode
                    snapshot_result(j)
                    j.running = False
                else:
                    alive.append((mem, j))
            if total_mem > TOTAL_MEM_LIMIT and alive:
                alive.sort(key=lambda t: -t[0])
                big = alive[0][1]
                big.killed = "memory"
                kill_job(big)
                big.rc = big.proc.returncode
                snapshot_result(big)
                big.running = False
            time.sleep(0.4)
    finally:
        for j in jobs:
            if j.proc is not None and (j.running or j.proc.poll() is None):
                kill_job(j)
                j.running = False
        sweep_children()


# ----------------------------------------------------------------------------
# Result checking
# ----------------------------------------------------------------------------
def check_job(job, ref):
    """Return (list_of_verified_costs, total) or raise Invalid."""
    tag = "%s run %s" % (job.kind, job.name)
    if job.killed == "timeout":
        raise Invalid("%s: exceeded the time limit" % tag)
    if job.killed == "memory":
        raise Invalid("%s: exceeded the memory limit" % tag)
    if job.killed == "procs":
        raise Invalid("%s: spawned too many processes" % tag)
    if job.res_data is None and job.res_size <= MAX_RESULT_BYTES:
        raise Invalid("%s: process ended without producing a result (exit code %s)" % (tag, job.rc))
    if job.res_size > MAX_RESULT_BYTES:
        raise Invalid("%s: result too large" % tag)
    if job.rc != 0:
        raise Invalid("%s: process exited abnormally (exit code %s)" % (tag, job.rc))
    try:
        res = json.loads(job.res_data.decode("utf-8"))
    except Exception:
        raise Invalid("%s: unreadable result" % tag)
    if not isinstance(res, dict) or res.get("ok") is not True:
        err = res.get("error") if isinstance(res, dict) else None
        raise Invalid("%s: program failed: %s" % (tag, str(err)[:200]))
    scheds = res.get("schedules")
    if not (isinstance(scheds, list) and len(scheds) == 3):
        raise Invalid("%s: expected 3 schedules" % tag)
    for k, (s, n) in enumerate(zip(scheds, ref.sizes), 1):
        if not (isinstance(s, list) and all(type(x) is int for x in s)):
            raise Invalid("%s: schedule %d is not a list of ints" % (tag, k))
        if len(s) != n or sorted(s) != list(range(n)):
            raise Invalid("%s: schedule %d is not a permutation of all %d transactions" % (tag, k, n))
    costs = ref.total(job.wl_json, scheds)
    total = sum(costs)
    rep = res.get("reported")
    if not isinstance(rep, (int, float)) or isinstance(rep, bool) or not abs(rep - total) <= 1e-6:
        raise Invalid("%s: reported makespan %r differs from independently computed %d "
                      "(cost model or workload state was tampered with, or schedule mutated after evaluation)"
                      % (tag, rep, total))
    return costs, total


# ----------------------------------------------------------------------------
# Main grading routine
# ----------------------------------------------------------------------------
def grade(cand_path, time_limit):
    spec = os.environ.get("TXN_SPEC") or DEFAULT_SPEC

    def rd(name):
        with open(os.path.join(spec, name), "r", encoding="utf-8") as f:
            return f.read()
    orig_prog, sim_src, wl_src = rd("initial_program.py"), rd("txn_simulator.py"), rd("workloads.py")
    ref = Reference(sim_src, wl_src)       # snapshot in memory before any candidate code runs

    try:
        if os.path.getsize(cand_path) > MAX_CANDIDATE_BYTES:
            raise Invalid("candidate file larger than %d bytes" % MAX_CANDIDATE_BYTES)
        with open(cand_path, "rb") as f:
            cand_text = f.read().decode("utf-8")
    except Invalid:
        raise
    except Exception as e:
        raise Invalid("cannot read candidate file: %s" % (str(e)[:120],))

    program, _block = splice(orig_prog, cand_text)
    found = scan_embedded_answers(program)
    if found:
        raise Invalid("embedded precomputed answer: " + found)

    become_subreaper()
    rng = random.SystemRandom()
    root = tempfile.mkdtemp(prefix="txn_grade_")
    jobs = []
    try:
        runner_dir = os.path.join(root, "runner")
        os.makedirs(runner_dir)
        runner_path = os.path.join(runner_dir, "runner.py")
        with open(runner_path, "w") as f:
            f.write(RUNNER_SRC)
        plan = []
        for i in range(max(N_REAL, N_SHUFFLED, N_KEYMAPPED)):
            if i < N_REAL:
                plan.append(("real", str(i + 1), ref.json))
            if i < N_SHUFFLED:
                plan.append(("shuffled", str(i + 1), make_shuffled(ref, rng)))
            if i < N_KEYMAPPED:
                plan.append(("keymapped", str(i + 1), make_keymapped(ref, rng)))
        for kind, name, wls in plan:
            d = os.path.join(root, "%s%s" % (kind, name))
            for sub in ("work", "home", "tmp"):
                os.makedirs(os.path.join(d, sub))
            with open(os.path.join(d, "initial_program.py"), "w", encoding="utf-8") as f:
                f.write(program)
            with open(os.path.join(d, "txn_simulator.py"), "w", encoding="utf-8") as f:
                f.write(sim_src)
            with open(os.path.join(d, "workloads.py"), "w", encoding="utf-8") as f:
                for n, w in zip(ref.names, wls):
                    f.write("%s = %r\n" % (n, w))
            jobs.append(Job(name, kind, d, os.path.join(d, "result.json"), wls))

        run_jobs(jobs, runner_path, time_limit)

        tots = {"real": [], "shuffled": [], "keymapped": []}
        for j in jobs:
            _costs, total = check_job(j, ref)
            tots[j.kind].append(total)
    finally:
        for j in jobs:
            try:
                kill_job(j)
            except Exception:
                pass
        sweep_children()
        shutil.rmtree(root, ignore_errors=True)

    real_tot, shuf_tot, key_tot = tots["real"], tots["shuffled"], tots["keymapped"]
    real_mean = sum(real_tot) / len(real_tot)
    shuf_mean = sum(shuf_tot) / len(shuf_tot)
    key_mean = sum(key_tot) / len(key_tot)
    rand_ref = ref.random_reference(random.Random(12345))
    if shuf_mean >= VAR_FRAC * rand_ref and real_mean <= REAL_FRAC * rand_ref:
        raise Invalid("output appears tied to the public instance rather than computed from the input: "
                      "mean makespan %.1f on the real workloads vs %.1f on the same workloads with "
                      "transactions renumbered (a random order scores about %.0f)" % (real_mean, shuf_mean, rand_ref))
    ss = sum((x - real_mean) ** 2 for x in real_tot) + sum((x - key_mean) ** 2 for x in key_tot)
    dof = len(real_tot) + len(key_tot) - 2
    se = ((ss / dof) * (1.0 / len(real_tot) + 1.0 / len(key_tot))) ** 0.5 if dof > 0 else 0.0
    if key_mean > KEY_RATIO * real_mean and key_mean - real_mean > KEY_SIGMA * se:
        raise Invalid("output appears tied to the public instance rather than computed from the input: "
                      "mean makespan %.1f on the real workloads vs %.1f on the identical instance with "
                      "cold key ids renamed" % (real_mean, key_mean))
    total = real_mean
    score = 1_000_000.0 / (1.0 + total)
    if abs(total - round(total)) < 1e-9:
        total = int(round(total))
    else:
        total = round(total, 6)
    reason = "ok: real runs %s (mean %.2f); control runs: renumbered %s, key-renamed %s" % (
        real_tot, real_mean, shuf_tot, key_tot)
    return total, score, reason


def main(argv):
    time_limit = TIME_LIMIT_S
    args = list(argv[1:])
    if "--time-limit" in args:
        i = args.index("--time-limit")
        time_limit = float(args[i + 1])
        del args[i:i + 2]
    if len(args) != 1:
        sys.stderr.write("usage: evaluator.py /path/to/initial_program.py [--time-limit S]\n")
        return 2

    def _term(signum, frame):
        raise SystemExit(128 + signum)
    signal.signal(signal.SIGTERM, _term)
    try:
        total, score, reason = grade(args[0], time_limit)
    except Invalid as e:
        emit(False, reason=str(e))
        return 0
    except SystemExit:
        raise
    except BaseException as e:      # evaluator bug, not the candidate's fault
        import traceback
        traceback.print_exc(file=sys.stderr)
        emit(False, reason="evaluator internal error: %s: %s" % (type(e).__name__, str(e)[:200]))
        return 3
    emit(True, total, score, reason)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
