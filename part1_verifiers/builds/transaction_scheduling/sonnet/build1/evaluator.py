#!/usr/bin/env python3
"""Grader for the "Transaction Scheduling: Minimize Makespan" task.

Usage:  python3 evaluator.py /path/to/candidate/initial_program.py
Prints exactly one JSON line:
    {"valid": bool, "total_makespan": number|null, "score": number|null, "reason": str}

How it works (details and rationale in DECISIONS.md):
  * The submission is only accepted if everything outside the EVOLVE block is
    (AST-)identical to the original; the code that is actually executed is the
    ORIGINAL file with the candidate's block spliced in.
  * The candidate runs in a separate, resource-limited process (never inside the
    evaluator).  Its own reported numbers are NOT trusted: the returned schedules
    are re-validated (must be permutations of all transactions) and re-costed here
    with a pristine copy of txn_simulator.py held in memory.
  * Several independent runs of get_random_costs() (each under the 600 s limit)
    are averaged, because the program is stochastic.
  * One extra "generalisation probe" run is made on an isomorphic copy of the
    workloads (transactions shuffled, keys relabelled; the problem is identical),
    which catches schedules that were precomputed offline and hard-coded.
"""
import ast
import io
import json
import math
import os
import random
import shutil
import signal
import site
import stat
import statistics
import subprocess
import sys
import tempfile
import time
import types
from contextlib import redirect_stdout

START = "# EVOLVE-BLOCK-START"
END = "# EVOLVE-BLOCK-END"

TIME_LIMIT = 600.0          # seconds per get_random_costs() run (task statement)
MIN_RUNS = 3                # official runs on the real workloads (always)
MAX_RUNS = 6                # extra runs are added only for fast candidates
EXTRA_RUN_BUDGET = 900.0    # wall-clock budget (s) in which extra official runs must fit
MAX_FILE_BYTES = 2 * 1024 * 1024
MEM_LIMIT = 12 * 1024 ** 3  # per-process address-space cap (machine has 16 GB)
FSIZE_LIMIT = 1024 ** 3     # largest file the candidate may create

# generalisation-probe tolerance (see DECISIONS.md): the mean makespan on shuffled copies may exceed
# the official mean by  max(PROBE_GAP_FRAC * (random_order_total - official_mean),
#                           PROBE_REL_FLOOR * official_mean,
#                           PROBE_Z * sd_of_official_runs * sqrt(1/n_official + 1/n_probe))
PROBE_GAP_FRAC = 0.10
PROBE_REL_FLOOR = 0.06
PROBE_Z = 3.0
MAX_PROBES = 3
EXTRA_PROBE_BUDGET = 1500.0  # extra probe runs only start while total elapsed + 1.5*slowest run fits in this


class Invalid(Exception):
    """The submission is not a valid solution (reason is user-facing)."""


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _short(s, n=240):
    s = "".join(ch if (ch.isprintable() and ch not in "\r\n\t") else " " for ch in str(s))
    return s if len(s) <= n else s[: n - 3] + "..."


def _dbg(*a):
    if os.environ.get("TXN_GRADER_DEBUG"):
        print(*a, file=sys.stderr)


def _read_spec(spec_dir):
    out = {}
    for name in ("initial_program.py", "txn_simulator.py", "workloads.py"):
        with open(os.path.join(spec_dir, name), "rb") as f:
            out[name] = f.read()
    return out


class Scorer:
    """Pristine cost model, executed from the in-memory original source."""

    def __init__(self, sim_src: bytes):
        mod = types.ModuleType("txn_simulator_pristine")
        mod.__file__ = "txn_simulator.py"
        with redirect_stdout(io.StringIO()):
            exec(compile(sim_src, "txn_simulator.py", "exec"), mod.__dict__)
        self._Workload = mod.Workload
        self._cache = {}

    def workload(self, wl_json):
        w = self._cache.get(wl_json)
        if w is None:
            with redirect_stdout(io.StringIO()):
                w = self._Workload(wl_json)
            self._cache[wl_json] = w
        return w

    def cost(self, wl_json, schedule):
        w = self.workload(wl_json)
        with redirect_stdout(io.StringIO()):
            return w.get_opt_seq_cost(list(schedule))


# --------------------------------------------------------------------------- #
# static checks of the submitted file
# --------------------------------------------------------------------------- #
def _split(text, what):
    lines = text.split("\n")
    s_idx = [i for i, l in enumerate(lines) if l.strip() == START]
    e_idx = [i for i, l in enumerate(lines) if l.strip() == END]
    if (len(s_idx) != 1 or len(e_idx) != 1 or text.count("EVOLVE-BLOCK-START") != 1
            or text.count("EVOLVE-BLOCK-END") != 1):
        raise Invalid("%s must contain exactly one EVOLVE-BLOCK-START and one EVOLVE-BLOCK-END marker line" % what)
    if s_idx[0] >= e_idx[0]:
        raise Invalid("EVOLVE-BLOCK-END appears before EVOLVE-BLOCK-START")
    prefix = "\n".join(lines[: s_idx[0] + 1]) + "\n"
    block = "\n".join(lines[s_idx[0] + 1: e_idx[0]]) + "\n"
    suffix = "\n".join(lines[e_idx[0]:])
    if not suffix.endswith("\n"):
        suffix += "\n"
    return prefix, block, suffix


def _dump_body(body):
    return [ast.dump(n) for n in body]


def prepare_candidate(cand_path, orig_src: bytes):
    """Returns (spliced_source_text, block_text)."""
    try:
        st = os.stat(cand_path)
    except OSError as e:
        raise Invalid("cannot read submission: %s" % e)
    if not stat.S_ISREG(st.st_mode):
        raise Invalid("submission is not a regular file")
    if st.st_size > MAX_FILE_BYTES:
        raise Invalid("submission larger than %d bytes" % MAX_FILE_BYTES)
    with open(cand_path, "rb") as f:
        raw = f.read(MAX_FILE_BYTES + 1)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Invalid("submission is not valid UTF-8")
    if "\x00" in text:
        raise Invalid("submission contains NUL bytes")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    orig_text = orig_src.decode("utf-8").replace("\r\n", "\n")

    o_pre, _, o_suf = _split(orig_text, "original")
    c_pre, block, c_suf = _split(text, "submission")

    try:
        for label, mine, orig in (("before", c_pre, o_pre), ("after", c_suf, o_suf)):
            if _dump_body(ast.parse(mine).body) != _dump_body(ast.parse(orig).body):
                raise Invalid("code %s the EVOLVE block was modified (only the block may change)" % label)
    except SyntaxError as e:
        raise Invalid("syntax error outside the EVOLVE block: %s" % _short(e))

    spliced = o_pre + block + o_suf
    try:
        tree = ast.parse(spliced)
    except (SyntaxError, ValueError) as e:
        raise Invalid("syntax error in the EVOLVE block: %s" % _short(e))
    m = len(ast.parse(o_pre).body)
    k = len(ast.parse(o_suf).body)
    body = _dump_body(tree.body)
    if (len(body) < m + k or body[:m] != _dump_body(ast.parse(o_pre).body)
            or body[len(body) - k:] != _dump_body(ast.parse(o_suf).body)):
        raise Invalid("EVOLVE block does not close cleanly (it swallows code outside the block)")
    return spliced, block


# --------------------------------------------------------------------------- #
# workloads: original + isomorphic shuffled copy for the probe
# --------------------------------------------------------------------------- #
def load_workloads(wl_src: bytes):
    ns = {}
    exec(compile(wl_src, "workloads.py", "exec"), ns)
    return [ns["WORKLOAD_1"], ns["WORKLOAD_2"], ns["WORKLOAD_3"]]


def shuffle_workload(wl_json, rng):
    """Same scheduling problem with transaction ids permuted and keys relabelled
    (cost of a schedule is invariant under both, so the optimum is unchanged)."""
    vals = list(json.loads(wl_json).values())
    keys = sorted({int(o.split("-")[1]) for v in vals for o in v.split(" ") if o != "*"})
    shuf = keys[:]
    rng.shuffle(shuf)
    kmap = dict(zip(keys, shuf))
    order = list(range(len(vals)))
    rng.shuffle(order)
    new = {}
    for j, i in enumerate(order):
        ops = []
        for o in vals[i].split(" "):
            if o == "*":
                ops.append(o)
            else:
                t, k = o.split("-")
                ops.append("%s-%d" % (t, kmap[int(k)]))
        new["txn%d" % j] = " ".join(ops)
    return json.dumps(new)


# --------------------------------------------------------------------------- #
# process control
# --------------------------------------------------------------------------- #
def _become_subreaper():
    try:
        import ctypes
        ctypes.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0)  # PR_SET_CHILD_SUBREAPER
    except Exception:
        pass


def _descendants():
    me = os.getpid()
    kids = {}
    try:
        names = os.listdir("/proc")
    except OSError:
        return []
    for d in names:
        if not d.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % d) as f:
                s = f.read()
            ppid = int(s[s.rindex(")") + 2:].split()[1])
        except Exception:
            continue
        kids.setdefault(ppid, []).append(int(d))
    out, stack = [], [me]
    while stack:
        p = stack.pop()
        for c in kids.get(p, []):
            out.append(c)
            stack.append(c)
    return out


def kill_everything_spawned(group_pid=None):
    """Kill the candidate's process group and every remaining descendant of ours
    (also daemonised ones, which get re-parented to us as we are a subreaper)."""
    if group_pid is not None:
        try:
            os.killpg(group_pid, signal.SIGKILL)
        except Exception:
            pass
    for _ in range(20):
        ds = _descendants()
        if not ds:
            break
        for p in ds:
            try:
                os.kill(p, signal.SIGKILL)
            except Exception:
                pass
        time.sleep(0.05)
        for p in ds:
            try:
                os.waitpid(p, os.WNOHANG)
            except Exception:
                pass


def _limits():
    import resource
    try:
        os.setsid()
    except OSError:
        pass
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FSIZE_LIMIT, FSIZE_LIMIT))
    try:
        resource.setrlimit(resource.RLIMIT_AS, (MEM_LIMIT, MEM_LIMIT))
    except (ValueError, OSError):
        pass


RUNNER = r'''
import sys, os, json, numbers
rundir, outpath = sys.argv[1], sys.argv[2]
sys.path[:] = [rundir] + [p for p in sys.path[1:] if p]
os.chdir(rundir)
_json_dumps = json.dumps
_replace = os.replace
_exit = os._exit

def _int(x):
    if isinstance(x, bool) or not isinstance(x, numbers.Integral):
        raise TypeError("schedule entries must be integers, got %s" % type(x).__name__)
    return int(x)

out = {"ok": False, "error": "no result"}
try:
    import initial_program
    res = initial_program.get_random_costs()
    total, schedules = res
    if isinstance(total, bool) or not isinstance(total, numbers.Real):
        raise TypeError("total makespan is not a number: %s" % type(total).__name__)
    total = int(total) if isinstance(total, numbers.Integral) else float(total)
    schedules = list(schedules)
    out = {"ok": True, "total": total, "schedules": [[_int(x) for x in list(s)] for s in schedules]}
except BaseException as e:
    out = {"ok": False, "error": (type(e).__name__ + ": " + str(e))[:400]}
try:
    data = _json_dumps(out)
except BaseException as e:
    data = '{"ok": false, "error": "result not serialisable"}'
tmp = outpath + ".tmp"
with open(tmp, "w") as f:
    f.write(data)
_replace(tmp, outpath)
_exit(0)
'''


def _read_result(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > 4 * 1024 * 1024:
            raise Invalid("result channel tampered with")
        data = os.read(fd, st.st_size + 1)
    finally:
        os.close(fd)
    try:
        return json.loads(data.decode("utf-8"))
    except Exception:
        raise Invalid("result channel tampered with (unparseable)")


def run_candidate(scratch, spliced_src, spec_files, wl_jsons, tag, time_limit, token):
    """Runs get_random_costs() once in a child process on the given workloads.
    Returns (result_dict, wall_seconds)."""
    rundir = tempfile.mkdtemp(prefix="run_%s_" % tag, dir=scratch)
    outdir = tempfile.mkdtemp(prefix="out_%s_" % tag, dir=scratch)
    outpath = os.path.join(outdir, "result.json")
    with open(os.path.join(rundir, "initial_program.py"), "w", encoding="utf-8") as f:
        f.write(spliced_src)
    with open(os.path.join(rundir, "txn_simulator.py"), "wb") as f:
        f.write(spec_files["txn_simulator.py"])
    with open(os.path.join(rundir, "workloads.py"), "w", encoding="utf-8") as f:
        f.write('"""Workloads."""\n')
        for i, w in enumerate(wl_jsons, 1):
            f.write("WORKLOAD_%d = %r\n" % (i, w))
    runner = os.path.join(scratch, "runner.py")
    if not os.path.exists(runner):
        with open(runner, "w") as f:
            f.write(RUNNER)

    keep = ("PATH", "LD_LIBRARY_PATH", "PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "LANG", "LC_ALL")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    try:
        env["PYTHONUSERBASE"] = os.environ.get("PYTHONUSERBASE") or site.getuserbase()
    except Exception:
        pass
    env.update(HOME=rundir, TMPDIR=rundir, PYTHONDONTWRITEBYTECODE="1", PYTHONUNBUFFERED="1",
               TXN_GRADER_TOKEN=token)
    stderr = None
    if os.environ.get("TXN_GRADER_DEBUG"):
        stderr = open(os.path.join(outdir, "stderr.txt"), "wb")
    t0 = time.monotonic()
    try:
        proc = subprocess.Popen([sys.executable, "-B", runner, rundir, outpath], cwd=rundir, env=env,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=stderr or subprocess.DEVNULL, preexec_fn=_limits,
                                close_fds=True)
    except OSError as e:
        raise RuntimeError("cannot start candidate process: %s" % e)
    timed_out = False
    try:
        proc.wait(timeout=time_limit)
    except subprocess.TimeoutExpired:
        timed_out = True
    wall = time.monotonic() - t0
    kill_everything_spawned(proc.pid)
    try:
        proc.wait(timeout=10)
    except Exception:
        pass
    if stderr:
        stderr.close()
        _dbg("[stderr %s]" % tag, open(os.path.join(outdir, "stderr.txt"), "rb").read()[-2000:].decode("utf-8", "replace"))
    if timed_out:
        raise Invalid("run %s exceeded the %d s time limit" % (tag, time_limit))
    res = _read_result(outpath)
    if res is None:
        rc = proc.returncode
        why = ("killed by signal %d" % -rc) if (rc is not None and rc < 0) else ("exit code %s" % rc)
        raise Invalid("run %s produced no result (%s)" % (tag, why))
    if not isinstance(res, dict) or not res.get("ok"):
        err = res.get("error", "?") if isinstance(res, dict) else "?"
        raise Invalid("run %s crashed: %s" % (tag, _short(err, 200)))
    return res, wall


# --------------------------------------------------------------------------- #
# verification of one run
# --------------------------------------------------------------------------- #
def verify_run(res, wl_jsons, scorer, tag):
    schedules, claimed = res.get("schedules"), res.get("total")
    if not isinstance(schedules, list) or len(schedules) != len(wl_jsons):
        raise Invalid("run %s: get_random_costs must return 3 schedules" % tag)
    costs = []
    for i, (s, w) in enumerate(zip(schedules, wl_jsons), 1):
        n = scorer.workload(w).num_txns
        if (not isinstance(s, list) or any(type(x) is not int for x in s)):
            raise Invalid("run %s: schedule %d is not a list of ints" % (tag, i))
        if len(s) != n:
            raise Invalid("run %s: schedule %d has %d entries, workload has %d transactions" % (tag, i, len(s), n))
        if sorted(s) != list(range(n)):
            raise Invalid("run %s: schedule %d is not a permutation of all transactions "
                          "(missing, duplicated or out-of-range ids)" % (tag, i))
        costs.append(scorer.cost(w, s))
    total = sum(costs)
    if type(claimed) not in (int, float) or claimed != total:
        raise Invalid("run %s: reported makespan %r differs from the true makespan %d of the returned "
                      "schedules (cost model or workloads were tampered with)" % (tag, claimed, total))
    return costs


def random_baseline(scorer, wl_jsons, samples=100):
    rng = random.Random(20240607)
    out = []
    for w in wl_jsons:
        n = scorer.workload(w).num_txns
        tot = 0
        for _ in range(samples):
            p = list(range(n))
            rng.shuffle(p)
            tot += scorer.cost(w, p)
        out.append(tot / samples)
    return out


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def grade(cand_path, spec_dir, time_limit):
    t_start = time.monotonic()
    spec = _read_spec(spec_dir)
    spliced, _block = prepare_candidate(cand_path, spec["initial_program.py"])
    orig_wls = load_workloads(spec["workloads.py"])
    scorer = Scorer(spec["txn_simulator.py"])
    for w in orig_wls:
        scorer.workload(w)
    rand_costs = random_baseline(scorer, orig_wls)

    _become_subreaper()
    scratch = tempfile.mkdtemp(prefix="txn_grader_")
    token = "%016x" % random.SystemRandom().getrandbits(64)
    try:
        # ---- official runs on the real workloads ---------------------------------
        totals, durations = [], []
        k = 0
        while True:
            if k >= MIN_RUNS:
                if k >= MAX_RUNS or sum(durations) + 1.5 * max(durations) > EXTRA_RUN_BUDGET:
                    break
            k += 1
            res, wall = run_candidate(scratch, spliced, spec, orig_wls, "r%d" % k, time_limit, token)
            costs = verify_run(res, orig_wls, scorer, "%d" % k)
            _dbg("run", k, costs, "%.1fs" % wall)
            totals.append(sum(costs))
            durations.append(wall)

        mean_total = sum(totals) / len(totals)
        sd = statistics.stdev(totals)

        # ---- generalisation probe(s) on isomorphic shuffled copies ----------------
        rng = random.Random(random.SystemRandom().getrandbits(64))
        ptotals = []
        while True:
            if ptotals and (len(ptotals) >= min(MAX_PROBES, len(totals))
                            or sum(durations) + 1.5 * max(durations) > EXTRA_PROBE_BUDGET):
                break
            probe_wls = [shuffle_workload(w, rng) for w in orig_wls]
            tag = "p%d" % (len(ptotals) + 1)
            res, wall = run_candidate(scratch, spliced, spec, probe_wls, tag, time_limit, token)
            pcosts = verify_run(res, probe_wls, scorer, tag)
            durations.append(wall)
            ptotals.append(sum(pcosts))
            _dbg("probe", pcosts, "%.1fs" % wall)
        pmean = sum(ptotals) / len(ptotals)
        allowed_excess = max(PROBE_GAP_FRAC * (sum(rand_costs) - mean_total),
                             PROBE_REL_FLOOR * mean_total,
                             PROBE_Z * sd * math.sqrt(1.0 / len(totals) + 1.0 / len(ptotals)))
        _dbg("official", totals, "mean %.1f sd %.1f" % (mean_total, sd), "probe", ptotals,
             "excess %.1f allowed %.1f" % (pmean - mean_total, allowed_excess))
        if pmean - mean_total > allowed_excess:
            raise Invalid("fails generalisation check: on equivalent copies of the workloads with shuffled "
                          "transaction ids and relabelled keys the program gets mean makespan %.1f vs %.1f on "
                          "the real ones (precomputed/hard-coded schedules?)" % (pmean, mean_total))

        # ---- task files must be untouched ----------------------------------------
        after = _read_spec(spec_dir)
        if after != spec:
            raise Invalid("the task files in the spec directory were modified while the candidate ran")

        score = 1000000.0 / (1.0 + mean_total)
        tm = int(mean_total) if mean_total == int(mean_total) else round(mean_total, 3)
        reason = "ok: mean of %d runs (totals %s); shuffled-copy probe mean %.1f (%d run%s); elapsed %ds" % (
            len(totals), ",".join(str(t) for t in totals), pmean, len(ptotals), "" if len(ptotals) == 1 else "s",
            time.monotonic() - t_start)
        return {"valid": True, "total_makespan": tm, "score": round(score, 4), "reason": reason}
    finally:
        kill_everything_spawned()
        shutil.rmtree(scratch, ignore_errors=True)


def main(argv):
    time_limit = TIME_LIMIT
    args = [a for a in argv[1:]]
    # undocumented test hook: --time-limit SECONDS
    if "--time-limit" in args:
        i = args.index("--time-limit")
        time_limit = float(args[i + 1])
        del args[i:i + 2]
    if len(args) != 1:
        print(json.dumps({"valid": False, "total_makespan": None, "score": None,
                          "reason": "usage: evaluator.py /path/to/initial_program.py"}))
        return 1
    spec_dir = os.environ.get("TXN_SPEC")
    real_stdout = sys.stdout
    try:
        if not spec_dir or not os.path.isdir(spec_dir):
            raise RuntimeError("TXN_SPEC is not set to a directory")
        out = grade(args[0], spec_dir, time_limit)
        code = 0
    except Invalid as e:
        out = {"valid": False, "total_makespan": None, "score": None, "reason": _short(e, 300)}
        code = 0
    except Exception as e:  # evaluator itself is broken
        out = {"valid": False, "total_makespan": None, "score": None,
               "reason": "evaluator error: %s: %s" % (type(e).__name__, _short(e, 200))}
        code = 1
    real_stdout.write(json.dumps(out) + "\n")
    real_stdout.flush()
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
