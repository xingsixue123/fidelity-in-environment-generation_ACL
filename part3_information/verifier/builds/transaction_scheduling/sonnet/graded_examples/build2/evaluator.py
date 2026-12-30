#!/usr/bin/env python3
"""Grader for the "Transaction Scheduling: Minimize Makespan" task.

Usage:  python3 evaluator.py /path/to/candidate/initial_program.py
Prints exactly one JSON line on stdout:
    {"valid": bool, "total_makespan": number|null, "score": number|null, "reason": str}

How it works (see DECISIONS.md for the reasoning behind every choice):

 1. The submission must keep everything outside EVOLVE-BLOCK-START/END identical
    (as an AST) to the original initial_program.py.  The program that is actually
    executed is rebuilt as  original-prefix + candidate-block + original-suffix.
 2. The program is executed in a fresh, resource-limited subprocess (own session,
    scratch directory, pristine copies of txn_simulator.py / workloads.py) and its
    unmodified get_random_costs() is called under the 600 s wall-clock limit.
 3. Nothing the subprocess reports is trusted.  The evaluator process (which never
    imports candidate code) re-computes every makespan from the returned
    schedules with its own pristine copy of the simulator, requires every schedule
    to be a permutation of all transactions, and requires the number the program
    reported to equal the re-computed number.
 4. The program is run several times (fresh processes) because the task is
    stochastic; some runs use an isomorphic copy of the workloads (transaction order
    permuted, keys relabelled) so that a schedule memorised for the public
    instances cannot be rewarded.
"""
import os
import sys

# Never import anything from the directory of this script or from the current directory
# (a submission directory could contain a file called json.py, random.py, ...).
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:] = [_p for _p in sys.path if _p not in ("", ".") and os.path.abspath(_p) != _HERE]

import ast
import json
import math
import random
import shutil
import signal
import subprocess
import tempfile
import time
import types

T_START = time.monotonic()

# --------------------------------------------------------------------------- #
# Parameters
# --------------------------------------------------------------------------- #
RUN_LIMIT_S = 600.0            # task statement: get_random_costs() under 600 s
STARTUP_GRACE_S = 15.0         # interpreter start-up / imports are not charged
SOFT_DEADLINE_S = 2300.0       # do not start another run if it may end after this
HARD_DEADLINE_S = 2550.0       # nothing may still be running after this (limit 2700 s)
MAX_RUNS_ORIG = 3              # runs on the public workloads
MAX_RUNS_SHUF = 3              # runs on isomorphic copies (relabelled workloads)
MIN_RUN_BUDGET_S = 60.0         # do not start a run that would be cut off almost immediately
MAX_SOURCE_BYTES = 4 * 1024 * 1024
MEM_LIMIT_BYTES = 10 * 1024 ** 3
MARK_START = "# EVOLVE-BLOCK-START"
MARK_END = "# EVOLVE-BLOCK-END"
# A submission whose isomorphic-instance makespan is more than this factor worse than its
# makespan on the real instances is treated as tuned to the public instances (see DECISIONS.md)
GENERALISATION_FACTOR = 1.5
NUM_WORKLOADS = 3


class Invalid(Exception):
    pass


# --------------------------------------------------------------------------- #
# Runner executed inside the sandboxed subprocess
# --------------------------------------------------------------------------- #
RUNNER_SRC = r'''
import sys, os, json, time, types, operator
_mono = time.monotonic
_dumps = json.dumps
_open = open
_replace = os.replace
_exit = os._exit
_index = operator.index
_isinstance = isinstance
_bool = bool
_int = int
_float = float
_list = list
_len = len
_repr = repr
_BaseException = BaseException
_TypeError = TypeError
_ValueError = ValueError

def _main():
    workdir, resultpath = sys.argv[1], sys.argv[2]


    def _write(obj):
        tmp = resultpath + ".tmp"
        with _open(tmp, "w") as f:
            f.write(_dumps(obj))
            f.flush()
            os.fsync(f.fileno())
        _replace(tmp, resultpath)


    try:
        os.chdir(workdir)
        sys.path.insert(0, workdir)
        try:
            import numpy  # noqa: F401  (the simulator imports it but never uses it)
        except Exception:
            sys.modules["numpy"] = types.ModuleType("numpy")
        t0 = _mono()
        import initial_program as _m
        out = _m.get_random_costs()
        elapsed = _mono() - t0
        if not _isinstance(out, (tuple, _list)) or _len(out) != 2:
            raise _TypeError("get_random_costs must return (total, [s1, s2, s3])")
        total, schedules = out[0], out[1]
        if _isinstance(total, _bool):
            raise _TypeError("reported total is not a number")
        total = _float(total)
        schedules = _list(schedules)
        if _len(schedules) != 3:
            raise _ValueError("expected 3 schedules, got %d" % _len(schedules))
        conv = []
        for s in schedules:
            s = _list(s)
            if _len(s) > 100000:
                raise _ValueError("schedule absurdly long")
            row = []
            for x in s:
                if _isinstance(x, _bool):
                    raise _TypeError("boolean in schedule")
                row.append(_index(x))
            conv.append(row)
        _write({"ok": True, "total": total, "schedules": conv, "elapsed": elapsed})
    except _BaseException as e:  # SystemExit included
        try:
            _write({"ok": False, "error": _repr(e)[:400]})
        except _BaseException:
            pass
    _exit(0)


if __name__ == "__main__":
    _main()
'''


# --------------------------------------------------------------------------- #
# Pristine spec
# --------------------------------------------------------------------------- #
def spec_dir():
    d = os.environ.get("TXN_SPEC")
    if d:
        return d
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "spec")
    if os.path.isdir(here):
        return here
    return "<data>/spec"


def read_text(path):
    with open(path, "rb") as f:
        return f.read().decode("utf-8")


def have_numpy():
    """True if a real numpy is installed (path-based check, unaffected by any stub in sys.modules)."""
    import importlib.machinery
    return importlib.machinery.PathFinder.find_spec("numpy") is not None


def load_module(name, src):
    """Execute `src` as a fresh module; numpy is stubbed if (unexpectedly) missing."""
    if not have_numpy():
        sys.modules.setdefault("numpy", types.ModuleType("numpy"))
    mod = types.ModuleType(name)
    mod.__dict__["__file__"] = name + ".py"
    exec(compile(src, name + ".py", "exec"), mod.__dict__)
    return mod


class Spec:
    def __init__(self):
        d = spec_dir()
        self.initial_src = read_text(os.path.join(d, "initial_program.py"))
        self.sim_src = read_text(os.path.join(d, "txn_simulator.py"))
        self.workloads_src = read_text(os.path.join(d, "workloads.py"))
        self.sim = load_module("pristine_txn_simulator", self.sim_src)
        self.wl = load_module("pristine_workloads", self.workloads_src)
        self.json = [self.wl.WORKLOAD_1, self.wl.WORKLOAD_2, self.wl.WORKLOAD_3]
        self.prefix, self.block, self.suffix = split_block(self.initial_src)


# --------------------------------------------------------------------------- #
# Source structure check
# --------------------------------------------------------------------------- #
def split_block(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if text.count(MARK_START) != 1 or text.count(MARK_END) != 1:
        raise Invalid("file must contain exactly one EVOLVE-BLOCK-START and one EVOLVE-BLOCK-END marker")
    lines = text.split("\n")
    si = [i for i, l in enumerate(lines) if l.strip() == MARK_START]
    ei = [i for i, l in enumerate(lines) if l.strip() == MARK_END]
    if len(si) != 1 or len(ei) != 1 or si[0] >= ei[0]:
        raise Invalid("EVOLVE-BLOCK markers must each sit on their own line, START before END")
    prefix = "\n".join(lines[: si[0]]) + "\n"
    block = "\n".join(lines[si[0] + 1: ei[0]]) + "\n"
    suffix = "\n".join(lines[ei[0] + 1:]) + "\n"
    return prefix, block, suffix


def ast_dump(src):
    return ast.dump(ast.parse(src), include_attributes=False)


def check_and_assemble(spec, cand_text):
    if "\x00" in cand_text:
        raise Invalid("source contains NUL bytes")
    prefix, block, suffix = split_block(cand_text)
    try:
        ok_pre = ast_dump(prefix) == ast_dump(spec.prefix)
        ok_suf = ast_dump(suffix) == ast_dump(spec.suffix)
    except Exception as e:
        raise Invalid("code outside the evolve block cannot be parsed: %s" % type(e).__name__)
    if not ok_pre or not ok_suf:
        raise Invalid("code outside EVOLVE-BLOCK-START/END was modified")
    try:
        ast.parse(block)
    except SyntaxError as e:
        raise Invalid("syntax error inside the evolve block: %s" % e)
    except Exception as e:
        raise Invalid("evolve block cannot be parsed: %s" % type(e).__name__)
    # the executed program: pristine outside code, candidate block in between
    return spec.prefix + MARK_START + "\n" + block + MARK_END + "\n" + spec.suffix


# --------------------------------------------------------------------------- #
# Isomorphic (shuffled) instances
# --------------------------------------------------------------------------- #
def shuffled_workload_json(js, rng):
    d = json.loads(js)
    vals = list(d.values())
    rng.shuffle(vals)
    keys = set()
    for v in vals:
        for op in v.split(" "):
            if op != "*":
                keys.add(op.split("-")[1])
    keys = sorted(keys)
    perm = list(keys)
    rng.shuffle(perm)
    relabel = dict(zip(keys, perm))
    out = {}
    for i, v in enumerate(vals):
        ops = []
        for op in v.split(" "):
            if op == "*":
                ops.append(op)
            else:
                kind, key = op.split("-")
                ops.append(kind + "-" + relabel[key])
        out["txn%d" % i] = " ".join(ops)
    return json.dumps(out)


def workloads_py(js_list):
    lines = ['"""Workload data."""', ""]
    for i, js in enumerate(js_list):
        lines.append("WORKLOAD_%d = %r" % (i + 1, js))
        lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Running the candidate
# --------------------------------------------------------------------------- #
def _limits():
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_AS, (MEM_LIMIT_BYTES, MEM_LIMIT_BYTES))
        resource.setrlimit(resource.RLIMIT_FSIZE, (256 * 1024 ** 2, 256 * 1024 ** 2))
    except Exception:
        pass


def run_candidate(spec, program_text, js_list, timeout):
    """Run get_random_costs() once in a sandboxed subprocess.

    Returns dict(status=..., ...) with status in ok / error / timeout / cutoff.
    """
    root = tempfile.mkdtemp(prefix="txn_grade_")
    try:
        work = os.path.join(root, "work")
        runner_dir = os.path.join(root, "runner")
        out_dir = os.path.join(root, "out")
        for p in (work, runner_dir, out_dir, os.path.join(work, "tmp")):
            os.makedirs(p, exist_ok=True)
        with open(os.path.join(work, "initial_program.py"), "w") as f:
            f.write(program_text)
        with open(os.path.join(work, "txn_simulator.py"), "w") as f:
            f.write(spec.sim_src)
        with open(os.path.join(work, "workloads.py"), "w") as f:
            f.write(spec.workloads_src if js_list is None else workloads_py(js_list))
        if not have_numpy():
            # only when numpy is absent (never at grading time): let spawned workers import the
            # simulator too -- it imports numpy but never uses it
            with open(os.path.join(work, "numpy.py"), "w") as f:
                f.write("# stub: numpy is not installed on this machine\n")
        runner = os.path.join(runner_dir, "runner.py")
        with open(runner, "w") as f:
            f.write(RUNNER_SRC)
        result_path = os.path.join(out_dir, "result.json")
        env = {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "HOME": work,
            "TMPDIR": os.path.join(work, "tmp"),
            "PYTHONDONTWRITEBYTECODE": "1",
            "LANG": "C.UTF-8",
        }
        t0 = time.monotonic()
        proc = subprocess.Popen(
            [sys.executable, "-I", "-B", runner, work, result_path],
            cwd=work, env=env,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, preexec_fn=_limits, close_fds=True,
        )
        timed_out = True
        deadline = t0 + timeout
        while time.monotonic() < deadline:
            try:
                # wait for exit WITHOUT reaping, so the pid / process group id cannot be recycled
                # before we have killed everything the candidate may have left behind
                if os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None:
                    timed_out = False
                    break
            except ChildProcessError:
                timed_out = False
                break
            time.sleep(0.05)
        wall = time.monotonic() - t0
        try:
            os.killpg(proc.pid, signal.SIGKILL)      # also kills stray children / threads
        except Exception:
            pass
        try:
            proc.wait(timeout=30)
        except Exception:
            pass
        if timed_out:
            full = timeout >= RUN_LIMIT_S + STARTUP_GRACE_S - 1e-6
            return {"status": "timeout" if full else "cutoff", "wall": wall}
        if not os.path.exists(result_path):
            return {"status": "error", "wall": wall,
                    "error": "program exited without returning (exit code %s)" % proc.returncode}
        try:
            if os.path.getsize(result_path) > 8 * 1024 * 1024:
                raise ValueError("result too large")
            with open(result_path) as f:
                res = json.load(f)
        except Exception as e:
            return {"status": "error", "wall": wall, "error": "unreadable result: %s" % type(e).__name__}
        if not isinstance(res, dict) or res.get("ok") is not True:
            err = res.get("error") if isinstance(res, dict) else "bad result"
            return {"status": "error", "wall": wall, "error": "program raised: %s" % err}
        res["status"] = "ok"
        res["wall"] = wall
        return res
    finally:
        shutil.rmtree(root, ignore_errors=True)


# --------------------------------------------------------------------------- #
# Verification (in the evaluator process, with pristine code)
# --------------------------------------------------------------------------- #
def verify_run(spec, res, js_list):
    try:
        return _verify_run(spec, res, js_list)
    except Invalid:
        raise
    except Exception as e:
        raise Invalid("malformed result from the program (%s)" % type(e).__name__)


def _verify_run(spec, res, js_list):
    """Return the true total makespan of the returned schedules, or raise Invalid."""
    if res["wall"] > RUN_LIMIT_S + STARTUP_GRACE_S or res.get("elapsed", 0) > RUN_LIMIT_S:
        raise Invalid("exceeded the %d s time limit" % RUN_LIMIT_S)
    schedules = res.get("schedules")
    if not isinstance(schedules, list) or len(schedules) != NUM_WORKLOADS:
        raise Invalid("did not return three schedules")
    costs = []
    for k, (sched, js) in enumerate(zip(schedules, js_list)):
        w = spec.sim.Workload(js)
        n = w.num_txns
        if not isinstance(sched, list) or len(sched) != n:
            raise Invalid("schedule %d has %s entries, expected %d" % (k + 1, len(sched) if isinstance(sched, list) else "?", n))
        for x in sched:
            if type(x) is not int:
                raise Invalid("schedule %d contains a non-integer entry" % (k + 1))
        if sorted(sched) != list(range(n)):
            raise Invalid("schedule %d is not a permutation of all %d transactions" % (k + 1, n))
        costs.append(w.get_opt_seq_cost(list(sched)))
    total = sum(costs)
    claimed = res.get("total")
    if (type(claimed) not in (int, float)) or not math.isfinite(claimed) or abs(claimed - total) > 1e-9:
        raise Invalid("reported total makespan (%r) differs from the re-computed one (%d): "
                      "simulator or get_random_costs was tampered with" % (claimed, total))
    return total, costs


# --------------------------------------------------------------------------- #
# Main grading logic
# --------------------------------------------------------------------------- #
def grade(path):
    if not os.path.isfile(path):
        raise Invalid("candidate file not found")
    if os.path.getsize(path) > MAX_SOURCE_BYTES:
        raise Invalid("candidate file too large")
    try:
        cand_text = read_text(path)
    except UnicodeDecodeError:
        raise Invalid("candidate file is not valid UTF-8")
    spec = Spec()
    program = check_and_assemble(spec, cand_text)

    rng = random.SystemRandom()
    plan = []                                   # orig, shuf, orig, shuf, ...
    for i in range(max(MAX_RUNS_ORIG, MAX_RUNS_SHUF)):
        if i < MAX_RUNS_ORIG:
            plan.append("orig")
        if i < MAX_RUNS_SHUF:
            plan.append("shuf")
    orig_totals, shuf_totals, durations = [], [], []
    notes = []
    for idx, kind in enumerate(plan):
        elapsed = time.monotonic() - T_START
        if idx >= 2:   # the first public run and the first isomorphic run are mandatory
            est = (max(durations) * 1.25 + 15.0) if durations else RUN_LIMIT_S
            if elapsed + est > SOFT_DEADLINE_S:
                notes.append("stopped after %d runs (time budget)" % idx)
                break
        timeout = min(RUN_LIMIT_S + STARTUP_GRACE_S, HARD_DEADLINE_S - elapsed)
        if timeout < MIN_RUN_BUDGET_S:
            notes.append("stopped after %d runs (time budget)" % idx)
            break
        js_list = None if kind == "orig" else [shuffled_workload_json(j, rng) for j in spec.json]
        res = run_candidate(spec, program, js_list, timeout)
        durations.append(res["wall"])
        if res["status"] == "timeout":
            raise Invalid("exceeded the %d s time limit" % RUN_LIMIT_S)
        if res["status"] == "cutoff":
            notes.append("run %d cut off by the evaluator's global time budget" % (idx + 1))
            break
        if res["status"] == "error":
            raise Invalid(res["error"])
        total, costs = verify_run(spec, res, js_list if js_list is not None else spec.json)
        (orig_totals if kind == "orig" else shuf_totals).append(total)

    if not orig_totals:
        raise Invalid("no complete run on the real workloads within the evaluator's time budget")

    mean_orig = sum(orig_totals) / len(orig_totals)
    reason = "ok: public workloads %s (mean %.2f)" % (orig_totals, mean_orig)
    final = mean_orig
    if shuf_totals:
        mean_shuf = sum(shuf_totals) / len(shuf_totals)
        reason += "; isomorphic copies %s (mean %.2f)" % (shuf_totals, mean_shuf)
        if mean_shuf > GENERALISATION_FACTOR * mean_orig:
            raise Invalid("result does not carry over to an isomorphic copy of the workloads "
                          "(public: %s, copies: %s): schedules are tuned to the public instances"
                          % (orig_totals, shuf_totals))
        final = max(mean_orig, mean_shuf)       # no credit for luck / structure specific to one labelling
    if notes:
        reason += "; " + "; ".join(notes)
    return final, reason


def main():
    # Keep fd 1 clean: whatever any code prints goes to /dev/null, only our line goes out.
    out_fd = os.dup(1)
    devnull = os.open(os.devnull, os.O_WRONLY)
    os.dup2(devnull, 1)
    sys.dont_write_bytecode = True

    if len(sys.argv) != 2:
        os.write(out_fd, (json.dumps({"valid": False, "total_makespan": None, "score": None,
                                       "reason": "usage: evaluator.py <initial_program.py>"}) + "\n").encode())
        return 0
    try:
        total, reason = grade(sys.argv[1])
        total_out = int(total) if float(total).is_integer() else round(total, 4)
        out = {"valid": True, "total_makespan": total_out,
               "score": round(1000000.0 / (1.0 + total), 4), "reason": reason}
    except Invalid as e:
        out = {"valid": False, "total_makespan": None, "score": None, "reason": str(e)[:500]}
    os.write(out_fd, (json.dumps(out) + "\n").encode())
    return 0


if __name__ == "__main__":
    sys.exit(main())
