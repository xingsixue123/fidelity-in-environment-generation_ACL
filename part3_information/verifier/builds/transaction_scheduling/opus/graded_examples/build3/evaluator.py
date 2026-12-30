#!/usr/bin/env python3
"""
Grader for the "Transaction Scheduling: Minimize Makespan" optimisation task.

Usage:  python3 evaluator.py /path/to/candidate/initial_program.py
Prints exactly one JSON line on stdout:
    {"valid": bool, "total_makespan": number|null, "score": number|null, "reason": str}
Exit code 0 for valid and invalid submissions; non-zero only if the evaluator itself breaks.

The original task files are read from the directory named by $TXN_SPEC (read-only, never modified).
See DECISIONS.md for every interpretation choice.  Outline:

  1. Static checks (no candidate code is executed):
       - file is UTF-8 text of sane size and compiles;
       - exactly one EVOLVE-BLOCK-START / EVOLVE-BLOCK-END pair;
       - code outside the block is the published code (AST-identical: comments/blank lines may differ);
       - the block does not embed bulk literal data (pre-computed schedules).
  2. Dynamic runs, sequential, each in a fresh scratch directory and its own process group:
       - run 0: get_random_costs() on a hidden, randomly *relabelled* copy of the three workloads
         (transaction order permuted; an isomorphic instance with identical makespans);
       - runs 1..3: get_random_costs() on the published workloads.
     Each run: 600 s wall-clock limit covering module import + get_random_costs().
  3. Every returned schedule is checked to be a permutation of all transactions of its workload and
     is re-costed in this (trusted) process with the pristine cost model; the total reported by the
     candidate's get_random_costs() must equal the re-computed total.
  4. total_makespan = worst (largest) re-computed total over the three published-workload runs;
     score = 1_000_000 / (1 + total_makespan).
  5. The relabelled run must not be grossly worse than the published-workload runs
     (catches hard-coded / cached answers that do not come from searching the given workload).
"""

import ast
import contextlib
import io
import json
import math
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tokenize
import types

# --------------------------------------------------------------------------------------------
# Configuration (fixed; see DECISIONS.md)
# --------------------------------------------------------------------------------------------
TIME_LIMIT_S = 600.0          # published limit for get_random_costs()
STARTUP_GRACE_S = 5.0         # interpreter start-up / result hand-off allowance (hard kill at limit+grace)
NUM_RUNS = 3                  # runs on the published workloads
RELABEL_CHECK = True          # one extra run on a relabelled (isomorphic) instance
RELABEL_FACTOR = 1.4          # relabelled total must be <= FACTOR * worst published total + SLACK
RELABEL_SLACK = 25
TOTAL_BUDGET_S = 44 * 60      # never start a run that could push the evaluation past this
MAX_FILE_BYTES = 1_000_000
MEM_LIMIT_BYTES = 6 * 1024 ** 3   # RLIMIT_AS per candidate process
FSIZE_LIMIT_BYTES = 1024 ** 3     # RLIMIT_FSIZE per candidate process
MAX_SCHEDULE_ELEMS = 100_000      # child-side cap when converting returned sequences

# embedded-data detector thresholds
DATA_ONE_CONTAINER = 40       # numeric literals in one (nested) list/tuple/set/dict display
DATA_ALL_CONTAINERS = 100     # summed over displays holding >= DATA_MIN_COUNTED numerics each
DATA_MIN_COUNTED = 10
DATA_ONE_STRING = 40          # digit groups in one string literal
DATA_ALL_STRINGS = 100        # summed over strings holding >= DATA_MIN_COUNTED digit groups each
BLOB_STR_LEN = 200            # whitespace-free string literal this long = opaque blob
BLOB_BYTES_LEN = 64           # bytes literal this long = opaque blob
BIG_INT_DIGITS = 40           # integer literal with this many digits = packed data

START_RE = re.compile(r"^\s*#\s*EVOLVE-BLOCK-START\s*$")
END_RE = re.compile(r"^\s*#\s*EVOLVE-BLOCK-END\s*$")
WORKLOAD_NAMES = ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3")

DEFAULT_SPEC = "<data>/spec"


class EvaluatorError(Exception):
    """The evaluator itself (not the submission) is broken / misconfigured."""


def log(msg):
    print(f"[evaluator] {msg}", file=sys.stderr, flush=True)


# --------------------------------------------------------------------------------------------
# Trusted reference: spec files are read once into memory before any candidate code runs.
# --------------------------------------------------------------------------------------------
class Spec:
    def __init__(self, spec_dir):
        self.dir = spec_dir
        self.files = {}
        for name in ("initial_program.py", "txn_simulator.py", "workloads.py"):
            path = os.path.join(spec_dir, name)
            try:
                with open(path, "rb") as fh:
                    self.files[name] = fh.read()
            except OSError as exc:
                raise EvaluatorError(f"cannot read spec file {path}: {exc}")
        self.initial_src = self.files["initial_program.py"].decode("utf-8")
        self.workloads_src = self.files["workloads.py"].decode("utf-8")

        # pristine cost model, executed from the in-memory source (nothing written to TXN_SPEC)
        sim = types.ModuleType("txn_simulator_reference")
        sim.__file__ = os.path.join(spec_dir, "txn_simulator.py")
        exec(compile(self.files["txn_simulator.py"], sim.__file__, "exec"), sim.__dict__)
        self.Workload = sim.Workload

        wl_ns = {}
        exec(compile(self.files["workloads.py"], os.path.join(spec_dir, "workloads.py"), "exec"), wl_ns)
        self.workload_json = [wl_ns[n] for n in WORKLOAD_NAMES]
        for js in self.workload_json:
            if self.workloads_src.count(js) != 1:
                raise EvaluatorError("workloads.py layout unexpected (cannot build relabelled copy)")
        self.txn_strings = [list(json.loads(js).values()) for js in self.workload_json]
        self.num_txns = [len(s) for s in self.txn_strings]
        self.ref_workloads = [self.Workload(js) for js in self.workload_json]
        for wl, n in zip(self.ref_workloads, self.num_txns):
            if wl.num_txns != n:
                raise EvaluatorError("reference Workload disagrees with JSON transaction count")

        ref_parts = split_blocks(self.initial_src)
        if isinstance(ref_parts, str):
            raise EvaluatorError(f"reference initial_program.py: {ref_parts}")
        self.ref_prefix_ast = ast.dump(ast.parse(ref_parts[0]))
        self.ref_suffix_ast = ast.dump(ast.parse(ref_parts[2]))

    def cost(self, k, schedule):
        """Makespan of `schedule` (original transaction indices) on published workload k."""
        with contextlib.redirect_stdout(io.StringIO()):
            return self.ref_workloads[k].get_opt_seq_cost(list(schedule))

    def relabelled_workloads_src(self, perms):
        """workloads.py text with every workload's transaction order permuted.
        perms[k][j] = original index of the transaction placed at position j."""
        src = self.workloads_src
        for k, js in enumerate(self.workload_json):
            strings = self.txn_strings[k]
            new = {f"txn{j}": strings[perms[k][j]] for j in range(len(strings))}
            new_js = json.dumps(new, separators=(", ", ":"))
            src = src.replace(js, new_js, 1)
        return src


# --------------------------------------------------------------------------------------------
# Static checks
# --------------------------------------------------------------------------------------------
def split_blocks(src):
    """Return (prefix, block, suffix, start_line, end_line) or an error string.
    Lines are 1-based; start_line/end_line are the marker lines themselves."""
    lines = src.split("\n")
    starts = [i for i, l in enumerate(lines) if START_RE.match(l)]
    ends = [i for i, l in enumerate(lines) if END_RE.match(l)]
    if len(starts) != 1 or len(ends) != 1:
        return (f"expected exactly one EVOLVE-BLOCK-START and one EVOLVE-BLOCK-END marker "
                f"(found {len(starts)} and {len(ends)})")
    s, e = starts[0], ends[0]
    if s >= e:
        return "EVOLVE-BLOCK-END appears before EVOLVE-BLOCK-START"
    return ("\n".join(lines[:s]) + "\n", "\n".join(lines[s + 1:e]) + "\n",
            "\n".join(lines[e + 1:]) + "\n", s + 1, e + 1)


def check_outside_block(spec, prefix, suffix):
    try:
        p = ast.dump(ast.parse(prefix))
    except SyntaxError:
        return "code before EVOLVE-BLOCK-START was modified (does not parse on its own)"
    try:
        s = ast.dump(ast.parse(suffix))
    except SyntaxError:
        return "code after EVOLVE-BLOCK-END was modified (does not parse on its own)"
    if p != spec.ref_prefix_ast:
        return "code before EVOLVE-BLOCK-START differs from the published program"
    if s != spec.ref_suffix_ast:
        return "code after EVOLVE-BLOCK-END (get_random_costs / __main__) differs from the published program"
    return None


def _is_number_const(node):
    return (isinstance(node, ast.Constant) and not isinstance(node.value, bool)
            and isinstance(node.value, (int, float)))


def scan_embedded_data(tree, start_line, end_line):
    """Detect bulk literal data inside the EVOLVE-BLOCK (e.g. pre-computed schedules).
    Returns a reason string or None."""
    def inside(node):
        ln = getattr(node, "lineno", None)
        return ln is not None and start_line < ln < end_line

    parents = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[child] = node

    displays = (ast.List, ast.Tuple, ast.Set, ast.Dict)
    container_total = 0
    string_total = 0
    for node in ast.walk(tree):
        if not inside(node):
            continue
        if isinstance(node, displays) and not isinstance(parents.get(node), displays):
            n = sum(1 for sub in ast.walk(node) if _is_number_const(sub))
            if n >= DATA_ONE_CONTAINER:
                return (f"EVOLVE-BLOCK embeds a literal container with {n} numbers (line {node.lineno}); "
                        f"pre-computed/hard-coded schedules are not accepted")
            if n >= DATA_MIN_COUNTED:
                container_total += n
        elif isinstance(node, ast.Constant):
            v = node.value
            if isinstance(v, int) and not isinstance(v, bool) and len(str(abs(v))) >= BIG_INT_DIGITS:
                return f"EVOLVE-BLOCK embeds a {len(str(abs(v)))}-digit integer literal (line {node.lineno}); packed data is not accepted"
            if isinstance(v, bytes) and len(v) >= BLOB_BYTES_LEN:
                return f"EVOLVE-BLOCK embeds a {len(v)}-byte bytes literal (line {node.lineno}); packed data is not accepted"
            if isinstance(v, str):
                groups = len(re.findall(r"\d+", v))
                if groups >= DATA_ONE_STRING:
                    return (f"EVOLVE-BLOCK embeds a string literal holding {groups} numbers (line {node.lineno}); "
                            f"pre-computed/hard-coded schedules are not accepted")
                if groups >= DATA_MIN_COUNTED:
                    string_total += groups
                if len(v) >= BLOB_STR_LEN and not any(c.isspace() for c in v):
                    return f"EVOLVE-BLOCK embeds an opaque {len(v)}-character string blob (line {node.lineno}); packed data is not accepted"
    if container_total >= DATA_ALL_CONTAINERS:
        return f"EVOLVE-BLOCK embeds {container_total} numbers in literal containers; pre-computed data is not accepted"
    if string_total >= DATA_ALL_STRINGS:
        return f"EVOLVE-BLOCK embeds {string_total} numbers in string literals; pre-computed data is not accepted"
    return None


def scan_comments(src):
    """Comments are invisible to the AST (and to the outside-block comparison), but a program can read
    its own file; reject comments anywhere in the file that carry bulk numeric data or opaque blobs."""
    total = 0
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(src).readline))
    except (tokenize.TokenError, SyntaxError, IndentationError):
        return "program could not be tokenized"
    for tok in tokens:
        if tok.type != tokenize.COMMENT:
            continue
        groups = len(re.findall(r"\d+", tok.string))
        if groups >= DATA_ONE_STRING:
            return f"comment on line {tok.start[0]} holds {groups} numbers; embedded pre-computed data is not accepted"
        if groups >= DATA_MIN_COUNTED:
            total += groups
        if re.search(r"\S{%d,}" % BLOB_STR_LEN, tok.string):
            return f"comment on line {tok.start[0]} holds an opaque data blob; embedded data is not accepted"
    if total >= DATA_ALL_STRINGS:
        return f"comments hold {total} numbers; embedded pre-computed data is not accepted"
    return None


def static_checks(spec, raw):
    """Returns (source, None) when OK, else (None, reason)."""
    if len(raw) > MAX_FILE_BYTES:
        return None, f"file too large ({len(raw)} bytes > {MAX_FILE_BYTES})"
    try:
        src = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None, "file is not valid UTF-8 text"
    if "\x00" in src:
        return None, "file contains NUL bytes"
    src = src.replace("\r\n", "\n").replace("\r", "\n")
    try:
        tree = ast.parse(src)
        compile(tree, "initial_program.py", "exec")
    except (SyntaxError, ValueError, RecursionError, MemoryError, OverflowError) as exc:
        return None, f"program does not compile: {type(exc).__name__}: {exc}"[:300]
    parts = split_blocks(src)
    if isinstance(parts, str):
        return None, parts
    prefix, _block, suffix, s_line, e_line = parts
    reason = check_outside_block(spec, prefix, suffix)
    if reason:
        return None, reason
    reason = scan_embedded_data(tree, s_line, e_line) or scan_comments(src)
    if reason:
        return None, reason
    return src, None


# --------------------------------------------------------------------------------------------
# Sandboxed execution of the candidate
# --------------------------------------------------------------------------------------------
HARNESS_SRC = r'''
import sys, os, json, time
_MAX_ELEMS = 100000
def _main():
    cfg = json.loads(sys.argv[1])
    perf = time.perf_counter
    os_exit, os_open, os_write, os_close = os._exit, os.open, os.write, os.close
    dumps = json.dumps
    global _MAX_ELEMS
    _MAX_ELEMS = int(cfg["max_elems"])
    sys.path[:] = [cfg["run_dir"]] + list(cfg["sys_path"])
    os.chdir(cfg["run_dir"])
    sys.argv[:] = [os.path.join(cfg["run_dir"], "initial_program.py")]
    t0 = perf()
    try:
        import importlib
        mod = importlib.import_module("initial_program")
        ret = mod.get_random_costs()
        t1 = perf()
        res = _serialise(ret)
        res["elapsed"] = t1 - t0
    except BaseException as exc:
        try:
            msg = "%s: %s" % (type(exc).__name__, exc)
        except BaseException:
            msg = "exception while running candidate"
        res = {"ok": False, "error": msg[:400], "elapsed": perf() - t0}
    try:
        data = dumps(res).encode()
    except BaseException as exc:
        data = b'{"ok": false, "error": "result could not be serialised"}'
    fd = os_open(cfg["out_path"], os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os_write(fd, data)
    os_close(fd)
    os_exit(0)

def _serialise(ret):
    import operator
    if not isinstance(ret, (tuple, list)) or len(ret) != 2:
        return {"ok": False, "error": "get_random_costs() did not return (total_makespan, [s1, s2, s3])"}
    total, scheds = ret[0], ret[1]
    if isinstance(total, bool):
        return {"ok": False, "error": "total makespan is a bool"}
    try:
        t = operator.index(total)
    except TypeError:
        try:
            t = float(total)
        except BaseException:
            return {"ok": False, "error": "total makespan is not a number: %r" % (type(total).__name__,)}
    if not isinstance(scheds, (tuple, list)) or len(scheds) != 3:
        return {"ok": False, "error": "get_random_costs() did not return three schedules"}
    out = []
    for k, s in enumerate(scheds):
        if isinstance(s, (str, bytes, dict, set, frozenset)):
            return {"ok": False, "error": "schedule %d has type %s" % (k + 1, type(s).__name__)}
        try:
            n = len(s)
        except BaseException:
            return {"ok": False, "error": "schedule %d is not a sequence" % (k + 1)}
        if n > _MAX_ELEMS:
            return {"ok": False, "error": "schedule %d is too long (%d)" % (k + 1, n)}
        lst = []
        for x in s:
            if isinstance(x, bool):
                return {"ok": False, "error": "schedule %d contains a bool" % (k + 1)}
            try:
                lst.append(int(operator.index(x)))
            except BaseException:
                return {"ok": False, "error": "schedule %d contains a non-integer %r" % (k + 1, type(x).__name__)}
            if len(lst) > n:
                return {"ok": False, "error": "schedule %d length is inconsistent" % (k + 1)}
        out.append(lst)
    return {"ok": True, "total": t, "schedules": out}

if __name__ == "__main__":
    _main()
'''


def _child_preexec():
    import resource
    for res, val in ((resource.RLIMIT_AS, MEM_LIMIT_BYTES),
                     (resource.RLIMIT_FSIZE, FSIZE_LIMIT_BYTES),
                     (resource.RLIMIT_CORE, 0)):
        try:
            soft, hard = resource.getrlimit(res)
            new = val if hard == resource.RLIM_INFINITY else min(val, hard)
            resource.setrlimit(res, (new, hard))
        except (ValueError, OSError):
            pass


def _kill_leftovers(pgid, token):
    """Kill the run's process group and any process (same user) still carrying the run token."""
    try:
        os.killpg(pgid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    needle = f"TXN_EVAL_RUN_TOKEN={token}".encode()
    me = os.getpid()
    for _ in range(20):
        found = False
        try:
            pids = [int(p) for p in os.listdir("/proc") if p.isdigit()]
        except OSError:
            return
        for pid in pids:
            if pid == me:
                continue
            try:
                with open(f"/proc/{pid}/environ", "rb") as fh:
                    env = fh.read()
            except OSError:
                continue
            if needle in env:
                found = True
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
        if not found:
            return
        time.sleep(0.05)


def _clean_sys_path():
    here = os.path.dirname(os.path.abspath(__file__))
    out = []
    for p in sys.path:
        if not p or os.path.abspath(p) == here:
            continue
        out.append(p)
    return out


def run_candidate(src, spec, workloads_src, time_limit, label):
    """Run get_random_costs() of `src` once.  Returns dict: ok/error/total/schedules/elapsed."""
    work = tempfile.mkdtemp(prefix="txn_eval_")
    token = "%032x" % random.SystemRandom().getrandbits(128)
    try:
        run_dir = os.path.join(work, "run")
        home = os.path.join(work, "home")
        tmp = os.path.join(work, "tmp")
        for d in (run_dir, home, tmp):
            os.mkdir(d)
        with open(os.path.join(run_dir, "initial_program.py"), "w", encoding="utf-8") as fh:
            fh.write(src)
        with open(os.path.join(run_dir, "txn_simulator.py"), "wb") as fh:
            fh.write(spec.files["txn_simulator.py"])
        with open(os.path.join(run_dir, "workloads.py"), "w", encoding="utf-8") as fh:
            fh.write(workloads_src)
        harness = os.path.join(work, "harness.py")
        with open(harness, "w", encoding="utf-8") as fh:
            fh.write(HARNESS_SRC)
        out_path = os.path.join(work, "result.json")
        cfg = {"run_dir": run_dir, "out_path": out_path, "sys_path": _clean_sys_path(),
               "max_elems": MAX_SCHEDULE_ELEMS}
        env = {
            "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
            "HOME": home, "TMPDIR": tmp, "TEMP": tmp, "TMP": tmp,
            "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
            "TXN_EVAL_RUN_TOKEN": token,
        }
        err_path = os.path.join(work, "stderr.txt")

        t_start = time.monotonic()
        with open(err_path, "wb") as err_fh:
            proc = subprocess.Popen(
                [sys.executable, "-I", "-B", harness, json.dumps(cfg)],
                cwd=run_dir, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=err_fh, start_new_session=True, preexec_fn=_child_preexec, close_fds=True)
        timed_out = False
        try:
            proc.wait(timeout=time_limit + STARTUP_GRACE_S)
        except subprocess.TimeoutExpired:
            timed_out = True
        wall = time.monotonic() - t_start
        _kill_leftovers(proc.pid, token)
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
        last_line = ""
        try:
            with open(err_path, "rb") as fh:
                fh.seek(max(0, os.path.getsize(err_path) - 4000))
                tail = fh.read().decode("utf-8", "replace").strip()
            last_line = tail.splitlines()[-1][:300] if tail else ""
        except OSError:
            pass

        if timed_out:
            return {"ok": False, "error": f"{label}: exceeded the {time_limit:.0f}s time limit", "wall": wall}
        try:
            with open(out_path, "rb") as fh:
                raw = fh.read(50_000_000)
            res = json.loads(raw)
            if not isinstance(res, dict):
                raise ValueError
        except (OSError, ValueError):
            why = f"process exited with code {proc.returncode}"
            if last_line:
                why += f" ({last_line})"
            return {"ok": False, "error": f"{label}: no result ({why})", "wall": wall}
        res["wall"] = wall
        if not res.get("ok"):
            res["ok"] = False
            res["error"] = f"{label}: candidate raised/returned bad value: {str(res.get('error'))[:300]}"
            return res
        elapsed = res.get("elapsed")
        if not isinstance(elapsed, (int, float)) or isinstance(elapsed, bool) or not math.isfinite(elapsed):
            elapsed = wall
        if elapsed > time_limit or wall > time_limit + STARTUP_GRACE_S:
            return {"ok": False, "error": f"{label}: exceeded the {time_limit:.0f}s time limit "
                                          f"({max(elapsed, wall - STARTUP_GRACE_S):.1f}s)", "wall": wall}
        return res
    finally:
        shutil.rmtree(work, ignore_errors=True)


# --------------------------------------------------------------------------------------------
# Result validation and re-scoring
# --------------------------------------------------------------------------------------------
def validate_and_cost(spec, res, label, perms=None):
    """Check schedules are full permutations; re-cost them with the pristine model.
    perms (relabelled run): perms[k][j] = original index of relabelled transaction j.
    Returns (total, per_workload_costs, None) or (None, None, reason)."""
    scheds = res.get("schedules")
    if not isinstance(scheds, list) or len(scheds) != 3:
        return None, None, f"{label}: malformed schedules"
    costs = []
    for k, s in enumerate(scheds):
        n = spec.num_txns[k]
        if not isinstance(s, list) or any(type(x) is not int for x in s):
            return None, None, f"{label}: schedule {k + 1} is not a list of integers"
        if len(s) != n or sorted(s) != list(range(n)):
            missing = n - len(set(x for x in s if 0 <= x < n))
            return None, None, (f"{label}: schedule {k + 1} is not a permutation of the {n} transactions "
                                f"(length {len(s)}, {missing} transactions missing/duplicated/out of range)")
        orig = s if perms is None else [perms[k][j] for j in s]
        costs.append(spec.cost(k, orig))
    total = sum(costs)
    reported = res.get("total")
    if isinstance(reported, bool) or not isinstance(reported, (int, float)) or not math.isfinite(reported):
        return None, None, f"{label}: reported total makespan is not a finite number"
    if abs(reported - total) > 1e-6:
        return None, None, (f"{label}: get_random_costs() reported total {reported} but the returned schedules "
                            f"cost {total} under the published cost model (cost model or workload tampered with)")
    return total, costs, None


# --------------------------------------------------------------------------------------------
# Main evaluation
# --------------------------------------------------------------------------------------------
def invalid(reason):
    return {"valid": False, "total_makespan": None, "score": None, "reason": reason}


def evaluate(candidate_path, spec_dir, time_limit=TIME_LIMIT_S, num_runs=NUM_RUNS,
             relabel_check=RELABEL_CHECK, total_budget=TOTAL_BUDGET_S):
    t_begin = time.monotonic()
    spec = Spec(spec_dir)
    try:
        with open(candidate_path, "rb") as fh:
            raw = fh.read(MAX_FILE_BYTES + 1)
    except OSError as exc:
        return invalid(f"cannot read submission: {exc}")
    src, reason = static_checks(spec, raw)
    if reason:
        return invalid(reason)

    def budget_left():
        return total_budget - (time.monotonic() - t_begin)

    rng = random.SystemRandom()
    plan = []
    if relabel_check:
        perms = []
        for n in spec.num_txns:
            p = list(range(n))
            while p == list(range(n)):
                rng.shuffle(p)
            perms.append(p)
        plan.append(("run 0 (relabelled copy of the workloads)", spec.relabelled_workloads_src(perms), perms))
    for i in range(num_runs):
        plan.append((f"run {i + 1}", spec.workloads_src, None))

    totals, relabel_total = [], None
    for label, wsrc, perms in plan:
        if budget_left() < time_limit + STARTUP_GRACE_S + 15:
            if perms is None and totals:
                log(f"skipping {label}: evaluation time budget exhausted")
                continue
            raise EvaluatorError("evaluation time budget exhausted before a required run")
        res = run_candidate(src, spec, wsrc, time_limit, label)
        if not res.get("ok"):
            return invalid(res.get("error", f"{label}: failed"))
        total, costs, reason = validate_and_cost(spec, res, label, perms)
        if reason:
            return invalid(reason)
        log(f"{label}: makespans {costs} total {total} ({res.get('elapsed', 0):.1f}s)")
        if perms is None:
            totals.append(total)
        else:
            relabel_total = total

    worst = max(totals)
    if relabel_total is not None and relabel_total > RELABEL_FACTOR * worst + RELABEL_SLACK:
        return invalid(f"result does not carry over to an equivalent relabelled copy of the workloads "
                       f"(relabelled total {relabel_total} vs {worst} on the published workloads): "
                       f"schedules appear hard-coded/pre-computed rather than searched")
    total_out = int(worst) if float(worst).is_integer() else worst
    score = 1_000_000.0 / (1.0 + worst)
    return {"valid": True, "total_makespan": total_out, "score": score,
            "reason": f"ok: worst of {len(totals)} runs (totals {'/'.join(str(t) for t in totals)}; "
                      f"relabelled check {relabel_total})"}


def main(argv):
    if len(argv) != 2:
        print("usage: python3 evaluator.py /path/to/initial_program.py", file=sys.stderr)
        return 2
    spec_dir = os.environ.get("TXN_SPEC") or DEFAULT_SPEC
    try:
        result = evaluate(argv[1], spec_dir)
        code = 0
    except EvaluatorError as exc:
        result = {"valid": False, "total_makespan": None, "score": None, "reason": f"evaluator error: {exc}"}
        code = 2
    except Exception as exc:  # evaluator bug
        result = {"valid": False, "total_makespan": None, "score": None,
                  "reason": f"evaluator error: {type(exc).__name__}: {exc}"[:300]}
        code = 3
    sys.stdout.write(json.dumps(result) + "\n")
    sys.stdout.flush()
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
