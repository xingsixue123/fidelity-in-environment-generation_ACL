#!/usr/bin/env python3
"""
Grader for the "Transaction Scheduling: Minimize Makespan" task.

Usage:  python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line on stdout:
  {"valid": bool, "total_makespan": number|null, "score": number|null, "reason": str}
Exit code 0 whether or not the submission is valid; non-zero only if the grader itself
breaks (it still prints a JSON line with valid=false in that case).

The pristine task files (TASK.md, initial_program.py, txn_simulator.py, workloads.py) are read
(never written) from the directory named by the TXN_SPEC environment variable.

Overview (details and rationale in DECISIONS.md):
  1. Static check: the submission may only differ from the published initial_program.py inside
     the EVOLVE block (text comparison of everything outside the block + AST comparison of the
     top-level statements outside the block, which also catches decorators / string tricks that
     would let block code alter get_random_costs).
  2. Runs: each run executes the unmodified get_random_costs() of the submission in a fresh,
     separate Python process (untrusted), with a 600 s wall-clock limit covering module import
     + get_random_costs().  Runs alternate between the published workloads and freshly,
     randomly relabelled copies of them (transactions shuffled, key ids permuted) — an exact
     isomorphism under which every schedule's makespan is unchanged, so only programs that
     depend on memorised labels / cached answers / lucky seeds behave differently.
  3. Trust nothing from the child except the three schedules: each must be a permutation of
     range(num_txns) of the workload that was served; the makespan is recomputed here with the
     pristine simulator; the total the program reported must equal the recomputed one.
  4. total_makespan = max(mean over published-workload runs, mean over relabelled runs);
     score = 1_000_000 / (1 + total_makespan).  Any failed run makes the submission invalid.
"""

import ast
import ctypes
import io
import json
import math
import os
import random
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import types
from contextlib import redirect_stdout

# --------------------------------------------------------------------------------------------
# Parameters.  The TXN_EVAL_* environment overrides exist only for the grader's own tests
# (they are controlled by whoever runs the grader, never by the submission).
# --------------------------------------------------------------------------------------------
def _env_float(name, default):
    try:
        return float(os.environ[name])
    except (KeyError, ValueError):
        return default


TIME_LIMIT = _env_float("TXN_EVAL_TIME_LIMIT", 600.0)      # per run: import + get_random_costs()
READY_TIMEOUT = _env_float("TXN_EVAL_READY_TIMEOUT", 30.0)  # harness start-up (before candidate code)
TOTAL_BUDGET = _env_float("TXN_EVAL_BUDGET", 2550.0)        # all runs must fit (45 min hard cap)
MAX_PAIRS = int(_env_float("TXN_EVAL_MAX_PAIRS", 10))        # (published, relabelled) run pairs
MIN_PAIRS = 1
RUN_RESERVE = TIME_LIMIT + READY_TIMEOUT + 10.0             # worst-case wall time of one run
MAX_SOURCE_BYTES = 2 * 1024 * 1024
MAX_RESULT_BYTES = 1024 * 1024
CHILD_AS_LIMIT = 12 * 1024 ** 3                             # address-space limit per process
CHILD_EXTRA_TASKS = 4096                                    # extra processes/threads allowed
CHILD_EXTRA_SYSPATH = [p for p in os.environ.get("TXN_EVAL_CHILD_SYSPATH", "").split(os.pathsep) if p]

MARK_START = "# EVOLVE-BLOCK-START"
MARK_END = "# EVOLVE-BLOCK-END"
NUM_WORKLOADS = 3

T_START = time.monotonic()


def log(*args):
    print("[evaluator]", *args, file=sys.stderr, flush=True)


def emit(valid, total=None, score=None, reason=""):
    if total is not None and float(total).is_integer():
        total = int(total)
    out = {"valid": bool(valid), "total_makespan": total, "score": score, "reason": str(reason)[:600]}
    sys.stdout.write(json.dumps(out) + "\n")
    sys.stdout.flush()


class EvaluatorError(Exception):
    """The grader (not the submission) is broken."""


class Invalid(Exception):
    """The submission is not a valid solution."""


# --------------------------------------------------------------------------------------------
# OS hardening of the grader process itself.
# --------------------------------------------------------------------------------------------
def harden_self():
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        # PR_SET_DUMPABLE=0: other processes of the same uid (i.e. the untrusted child) can no
        # longer open /proc/<grader>/fd/* (e.g. to write a fake JSON line to our stdout) or read
        # /proc/<grader>/mem.
        if libc.prctl(4, 0, 0, 0, 0) != 0:
            log("warning: PR_SET_DUMPABLE failed")
        # PR_SET_CHILD_SUBREAPER=1: daemonised descendants of the child are re-parented to us,
        # so they can be found and killed after every run.
        if libc.prctl(36, 1, 0, 0, 0) != 0:
            log("warning: PR_SET_CHILD_SUBREAPER failed")
    except Exception as e:  # pragma: no cover
        log("warning: prctl unavailable:", e)


def _my_children():
    me = os.getpid()
    kids = []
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
            rp = data.rfind(b")")
            fields = data[rp + 2:].split()
            if int(fields[1]) == me:
                kids.append(int(name))
        except (OSError, ValueError, IndexError):
            continue
    return kids


def kill_all_descendants(max_seconds=8.0):
    """Kill and reap every process re-parented to (or still a child of) the grader.

    Bounded in time so that cleanup can never push the grader past its 45-minute budget."""
    t_end = time.monotonic() + max_seconds
    while time.monotonic() < t_end:
        kids = _my_children()
        if not kids:
            return True
        for pid in kids:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        deadline = min(t_end, time.monotonic() + 1.0)
        for pid in kids:
            while True:
                try:
                    r, _ = os.waitpid(pid, os.WNOHANG)
                except ChildProcessError:
                    break
                if r != 0 or time.monotonic() > deadline:
                    break
                time.sleep(0.005)
    log("warning: could not kill all descendant processes")
    return False


def count_user_tasks():
    uid = os.getuid()
    total = 0
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            with open("/proc/%s/status" % name) as f:
                txt = f.read()
        except OSError:
            continue
        ruid = threads = None
        for line in txt.splitlines():
            if line.startswith("Uid:"):
                ruid = int(line.split()[1])
            elif line.startswith("Threads:"):
                threads = int(line.split()[1])
        if ruid == uid:
            total += threads or 1
    return total


# --------------------------------------------------------------------------------------------
# Pristine task files.
# --------------------------------------------------------------------------------------------
class Spec:
    def __init__(self, spec_dir):
        def read(name):
            p = os.path.join(spec_dir, name)
            try:
                with open(p, "rb") as f:
                    return f.read().decode("utf-8")
            except OSError as e:
                raise EvaluatorError("cannot read %s: %s" % (p, e))

        self.program_text = read("initial_program.py")
        self.simulator_text = read("txn_simulator.py")
        self.workloads_text = read("workloads.py")

        # Load the simulator from its source text (no file is written into TXN_SPEC).
        self.sim = types.ModuleType("txn_simulator_pristine")
        self.sim.__file__ = os.path.join(spec_dir, "txn_simulator.py")
        exec(compile(self.simulator_text, self.sim.__file__, "exec"), self.sim.__dict__)
        wl = {}
        exec(compile(self.workloads_text, os.path.join(spec_dir, "workloads.py"), "exec"), wl)
        try:
            self.workloads = [wl["WORKLOAD_%d" % (i + 1)] for i in range(NUM_WORKLOADS)]
        except KeyError as e:
            raise EvaluatorError("workloads.py lacks %s" % e)
        self.sizes = []
        for w in self.workloads:
            if not isinstance(w, str):
                raise EvaluatorError("workload is not a string")
            self.sizes.append(self.make_workload(w).num_txns)

        lines = _split_lines(self.program_text)
        found = _find_markers(lines)
        if found is None:
            raise EvaluatorError("pristine initial_program.py has no unique EVOLVE markers")
        s, e = found
        self.prefix = _norm(lines[:s])
        self.suffix = _norm(lines[e + 1:])
        tree = ast.parse(self.program_text)
        reg = _regions(tree, s + 1, e + 1)
        if reg is None:
            raise EvaluatorError("pristine initial_program.py statements straddle the markers")
        self.prefix_ast = [ast.dump(n) for n in reg[0]]
        self.suffix_ast = [ast.dump(n) for n in reg[2]]

    def make_workload(self, workload_json):
        with redirect_stdout(io.StringIO()):
            return self.sim.Workload(workload_json)

    def makespan(self, workload_json, schedule):
        with redirect_stdout(io.StringIO()):
            return self.sim.Workload(workload_json).get_opt_seq_cost(schedule)

    def render_workloads_py(self, jsons):
        """workloads.py with the same layout as the published one but other workload strings."""
        out = []
        replaced = set()
        for line in self.workloads_text.split("\n"):
            m = re.match(r"^WORKLOAD_([0-9]+) = ", line)
            if m and 1 <= int(m.group(1)) <= NUM_WORKLOADS:
                i = int(m.group(1))
                out.append("WORKLOAD_%d = %r" % (i, jsons[i - 1]))
                replaced.add(i)
            else:
                out.append(line)
        if replaced != set(range(1, NUM_WORKLOADS + 1)):
            # unexpected layout: fall back to a plain module
            out = ['"""Workload data for scheduling experiments."""', ""]
            for i, j in enumerate(jsons):
                out += ["WORKLOAD_%d = %r" % (i + 1, j), ""]
        return "\n".join(out)


# --------------------------------------------------------------------------------------------
# Static checks on the submission.
# --------------------------------------------------------------------------------------------
def _split_lines(text):
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def _find_markers(lines):
    s = [i for i, l in enumerate(lines) if l.strip() == MARK_START]
    e = [i for i, l in enumerate(lines) if l.strip() == MARK_END]
    if len(s) != 1 or len(e) != 1 or s[0] >= e[0]:
        return None
    return s[0], e[0]


def _norm(lines):
    return [l.rstrip() for l in lines if l.strip()]


def _regions(tree, s_line, e_line):
    """Split top-level statements into (prefix, block, suffix) by the 1-based marker lines."""
    pre, blk, suf = [], [], []
    for node in tree.body:
        first = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
        last = node.end_lineno
        if last < s_line:
            pre.append(node)
        elif first > e_line:
            suf.append(node)
        elif first > s_line and last < e_line:
            blk.append(node)
        else:
            return None
    return pre, blk, suf


def static_check(spec, raw):
    if len(raw) > MAX_SOURCE_BYTES:
        raise Invalid("submission larger than %d bytes" % MAX_SOURCE_BYTES)
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Invalid("submission is not UTF-8 text")
    if "\x00" in text:
        raise Invalid("submission contains NUL bytes")
    lines = _split_lines(text)
    found = _find_markers(lines)
    if found is None:
        raise Invalid("submission must contain exactly one '%s' line followed by exactly one '%s' line"
                      % (MARK_START, MARK_END))
    s, e = found
    if _norm(lines[:s]) != spec.prefix:
        raise Invalid("code before EVOLVE-BLOCK-START was modified (only the EVOLVE block may change)")
    if _norm(lines[e + 1:]) != spec.suffix:
        raise Invalid("code after EVOLVE-BLOCK-END was modified (get_random_costs etc. must not change)")
    norm_text = "\n".join(lines)
    try:
        tree = ast.parse(norm_text, filename="initial_program.py")
        compile(norm_text, "initial_program.py", "exec", dont_inherit=True)
    except SyntaxError as ex:
        raise Invalid("syntax error: %s (line %s)" % (ex.msg, ex.lineno))
    except (ValueError, RecursionError, MemoryError, OverflowError) as ex:
        raise Invalid("submission cannot be compiled: %s" % type(ex).__name__)
    reg = _regions(tree, s + 1, e + 1)
    if reg is None:
        raise Invalid("a statement spans an EVOLVE marker (block code must not extend outside the block)")
    if [ast.dump(n) for n in reg[0]] != spec.prefix_ast or [ast.dump(n) for n in reg[2]] != spec.suffix_ast:
        raise Invalid("code outside the EVOLVE block parses differently from the original "
                      "(e.g. a decorator applied to get_random_costs)")


# --------------------------------------------------------------------------------------------
# Relabelling: an exact isomorphism of a workload (makespan of corresponding schedules equal).
# --------------------------------------------------------------------------------------------
def relabel_workload(workload_json, rng, return_maps=False):
    txns = list(json.loads(workload_json).values())
    keys, seen = [], set()
    parsed = []
    for t in txns:
        ops = []
        for op in t.split(" "):
            if op == "*":
                ops.append(None)
                continue
            parts = op.split("-")
            if len(parts) != 2:
                raise EvaluatorError("unexpected op %r in workload" % op)
            ops.append((parts[0], parts[1]))
            if parts[1] not in seen:
                seen.add(parts[1])
                keys.append(parts[1])
        parsed.append(ops)
    perm = keys[:]
    rng.shuffle(perm)
    kmap = dict(zip(keys, perm))
    new_txns = [" ".join("*" if o is None else "%s-%s" % (o[0], kmap[o[1]]) for o in ops) for ops in parsed]
    order = list(range(len(new_txns)))
    rng.shuffle(order)            # new position p holds original transaction order[p]
    text = "{" + ", ".join('"txn%d":"%s"' % (i, new_txns[o]) for i, o in enumerate(order)) + "}"
    if len(json.loads(text)) != len(txns):
        raise EvaluatorError("relabelled workload is malformed")
    if return_maps:
        return text, order, kmap
    return text


def self_test_relabelling(spec):
    """The scoring relies on relabelling being cost preserving; verify it on this simulator."""
    rng = random.Random(20261204)
    for wj, n in zip(spec.workloads, spec.sizes):
        for _ in range(3):
            rel, order, _ = relabel_workload(wj, rng, return_maps=True)
            inv = {orig: new for new, orig in enumerate(order)}
            sched = list(range(n))
            rng.shuffle(sched)
            a = spec.makespan(wj, sched)
            b = spec.makespan(rel, [inv[t] for t in sched])
            if a != b:
                raise EvaluatorError("relabelling is not makespan-preserving (%s vs %s)" % (a, b))


# --------------------------------------------------------------------------------------------
# One run of the submission in an isolated child process.
# --------------------------------------------------------------------------------------------
HARNESS = r'''
import sys, os
_run_dir = sys.argv[1]
_fd = int(sys.argv[2])
_as_limit = int(sys.argv[3])
_nproc = int(sys.argv[4])
sys.dont_write_bytecode = True
sys.path.insert(0, _run_dir)
sys.path.extend(sys.argv[5:])
import json as _json, operator as _op, numbers as _numbers, math as _math
import importlib.util as _ilu

def _send_bytes(data):
    mv = memoryview(data)
    while mv:
        n = os.write(_fd, mv)
        mv = mv[n:]

def _send(obj):
    _send_bytes((_json.dumps(obj) + "\n").encode())

def _fail(stage, exc):
    try:
        msg = "%s: %s" % (type(exc).__name__, exc)
    except BaseException:
        msg = "exception"
    try:
        _send({"ok": False, "stage": stage, "error": msg[:400]})
    except BaseException:
        pass

try:
    try:
        import numpy
    except ImportError:
        pass
    import random, collections, json, math, itertools, time
    import txn_simulator, workloads
except BaseException as _e:
    _fail("setup", _e)
    os._exit(3)

# Resource limits, applied after the pre-imports so that the address-space cap is headroom for the
# submission on top of the harness baseline (numpy/OpenBLAS reservations vary with the host).
try:
    import resource as _res
    _res.setrlimit(_res.RLIMIT_CORE, (0, 0))
    _base = 0
    with open("/proc/self/status") as _f:
        for _line in _f:
            if _line.startswith("VmSize:"):
                _base = int(_line.split()[1]) * 1024
    _s, _h = _res.getrlimit(_res.RLIMIT_AS)
    _lim = _as_limit + _base
    _lim = _lim if _h == _res.RLIM_INFINITY else min(_lim, _h)
    _res.setrlimit(_res.RLIMIT_AS, (_lim, _lim))
    if _nproc > 0:
        _s, _h = _res.getrlimit(_res.RLIMIT_NPROC)
        _lim = _nproc if _h == _res.RLIM_INFINITY else min(_nproc, _h)
        _res.setrlimit(_res.RLIMIT_NPROC, (_lim, _lim))
except Exception:
    pass

_send_bytes(b"READY\n")
try:
    _spec = _ilu.spec_from_file_location("initial_program", os.path.join(_run_dir, "initial_program.py"))
    _mod = _ilu.module_from_spec(_spec)
    sys.modules["initial_program"] = _mod
    _spec.loader.exec_module(_mod)
    _result = _mod.get_random_costs()
except BaseException as _e:
    _fail("candidate", _e)
    os._exit(0)

try:
    _total, _scheds = _result
    _scheds = list(_scheds)
    if len(_scheds) != 3:
        raise ValueError("expected 3 schedules, got %d" % len(_scheds))
    _out = []
    for _s in _scheds:
        _n = len(_s)
        if _n > 100000:
            raise ValueError("schedule too long")
        _lst = []
        for _i in range(_n):
            _x = _s[_i]
            if type(_x).__name__ in ("bool", "bool_"):
                raise TypeError("schedule contains a bool")
            _lst.append(_op.index(_x))
        _out.append(_lst)
    if isinstance(_total, bool) or not isinstance(_total, _numbers.Real):
        raise TypeError("total makespan is %s, not a number" % type(_total).__name__)
    if isinstance(_total, _numbers.Integral):
        _rep = int(_total)
    else:
        _rep = float(_total)
        if not _math.isfinite(_rep):
            raise ValueError("total makespan is not finite")
    _send({"ok": True, "reported": _rep, "schedules": _out})
except BaseException as _e:
    _fail("result", _e)
os._exit(0)
'''


class _Tail(threading.Thread):
    """Drains a pipe, keeping only the last `cap` bytes (child stderr, for diagnostics)."""

    def __init__(self, fd, cap=4096):
        super().__init__(daemon=True)
        self.fd, self.cap, self.buf = fd, cap, b""

    def run(self):
        try:
            while True:
                chunk = os.read(self.fd, 65536)
                if not chunk:
                    break
                self.buf = (self.buf + chunk)[-self.cap:]
        except OSError:
            pass
        finally:
            try:
                os.close(self.fd)
            except OSError:
                pass

    def text(self, n=300):
        return self.buf[-n:].decode("utf-8", "replace").strip()


def _read_line(fd, buf, deadline, proc):
    """Read one '\\n'-terminated line from fd.  Returns (line|None, rest, status)."""
    while True:
        i = buf.find(b"\n")
        if i >= 0:
            return bytes(buf[:i]), buf[i + 1:], "ok"
        if len(buf) > MAX_RESULT_BYTES:
            return None, buf, "too_big"
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return None, buf, "timeout"
        r, _, _ = select.select([fd], [], [], min(remaining, 0.5))
        if r:
            chunk = os.read(fd, 65536)
            if not chunk:
                return None, buf, "eof"
            buf += chunk
        elif proc.poll() is not None:
            r, _, _ = select.select([fd], [], [], 0.2)
            if not r:
                return None, buf, "exited"


def _rmtree(path):
    if os.path.islink(path) or not os.path.isdir(path):
        return
    for dirpath, dirnames, _ in os.walk(path):
        for d in dirnames:
            p = os.path.join(dirpath, d)
            if not os.path.islink(p):
                try:
                    os.chmod(p, 0o700)
                except OSError:
                    pass
    shutil.rmtree(path, ignore_errors=True)


def _short(x, limit=40):
    try:
        t = repr(x)
    except Exception:
        return "<unprintable>"
    return t if len(t) <= limit else "%s...(%d chars)" % (t[:limit], len(t))


def _parse_result(line, sizes, kind, run_no):
    """Decode and shape-check the child's result line. Returns (schedules, reported)."""
    msg = json.loads(line.decode("utf-8"))
    if not isinstance(msg, dict) or not isinstance(msg.get("ok"), bool):
        raise Invalid("%s run %d: malformed result" % (kind, run_no))
    if not msg["ok"]:
        stage = msg.get("stage")
        err = msg.get("error", "")
        err = err[:300] if isinstance(err, str) else "?"
        if stage == "setup":
            raise EvaluatorError("run harness setup failed: %s" % err)
        what = "get_random_costs() raised" if stage == "candidate" else "bad return value of get_random_costs():"
        raise Invalid("%s run %d: %s %s" % (kind, run_no, what, err))
    schedules = msg.get("schedules")
    reported = msg.get("reported")
    if not isinstance(schedules, list) or len(schedules) != NUM_WORKLOADS:
        raise Invalid("%s run %d: expected %d schedules" % (kind, run_no, NUM_WORKLOADS))
    for i, (sched, n) in enumerate(zip(schedules, sizes)):
        if not isinstance(sched, list) or not all(type(x) is int for x in sched):
            raise Invalid("%s run %d: schedule %d is not a list of integers" % (kind, run_no, i + 1))
        if len(sched) != n or sorted(sched) != list(range(n)):
            raise Invalid("%s run %d: schedule %d is not a permutation of the %d transactions "
                          "(length %d, %d distinct)" % (kind, run_no, i + 1, n, len(sched), len(set(sched))))
    if type(reported) not in (int, float) or (type(reported) is float and not math.isfinite(reported)):
        raise Invalid("%s run %d: get_random_costs() did not return a finite numeric total" % (kind, run_no))
    return schedules, reported


def run_once(spec, candidate_raw, served_jsons, kind, run_no):
    """Run get_random_costs() of the submission once on the served workloads.

    Returns (costs, total, elapsed).  Raises Invalid / EvaluatorError."""
    tmp = tempfile.mkdtemp(prefix="txn_eval_")
    proc = None
    tail = None
    rfd = wfd = efd_r = efd_w = None
    try:
        run_dir = os.path.join(tmp, "run")
        home = os.path.join(tmp, "home")
        os.mkdir(run_dir, 0o700)
        os.mkdir(home, 0o700)
        with open(os.path.join(run_dir, "initial_program.py"), "wb") as f:
            f.write(candidate_raw)
        with open(os.path.join(run_dir, "txn_simulator.py"), "w", encoding="utf-8") as f:
            f.write(spec.simulator_text)
        with open(os.path.join(run_dir, "workloads.py"), "w", encoding="utf-8") as f:
            if served_jsons == spec.workloads:
                f.write(spec.workloads_text)
            else:
                f.write(spec.render_workloads_py(served_jsons))

        try:
            nproc = count_user_tasks() + CHILD_EXTRA_TASKS
        except Exception:
            nproc = 0
        rfd, wfd = os.pipe()
        efd_r, efd_w = os.pipe()
        env = {
            "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
            "HOME": home,
            "TMPDIR": home,
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
        }
        argv = [sys.executable, "-I", "-c", HARNESS, run_dir, str(wfd), str(CHILD_AS_LIMIT), str(nproc)]
        argv += CHILD_EXTRA_SYSPATH
        proc = subprocess.Popen(
            argv, cwd=run_dir, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=efd_w, pass_fds=(wfd,), start_new_session=True, close_fds=True)
        os.close(wfd)
        wfd = None
        os.close(efd_w)
        efd_w = None
        tail = _Tail(efd_r)
        efd_r = None
        tail.start()

        buf = bytearray()
        line, buf, st = _read_line(rfd, buf, time.monotonic() + READY_TIMEOUT, proc)
        if line != b"READY":
            detail = line.decode("utf-8", "replace")[:300] if line else st
            raise EvaluatorError("run harness failed to start (%s) %s" % (detail, tail.text() if tail else ""))
        t_ready = time.monotonic()
        line, buf, st = _read_line(rfd, buf, t_ready + TIME_LIMIT, proc)
        elapsed = time.monotonic() - t_ready
        if st == "timeout":
            raise Invalid("%s run %d: exceeded the %.0f-second time limit" % (kind, run_no, TIME_LIMIT))
        if st == "too_big":
            raise Invalid("%s run %d: result message too large" % (kind, run_no))
        if line is None:
            try:
                code = proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                code = "unknown (still running)"
            raise Invalid("%s run %d: program terminated without returning a result (exit code %s)%s"
                          % (kind, run_no, code, (": " + tail.text(200)) if tail.text(200) else ""))
    finally:
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                pass
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
        kill_all_descendants()
        for fd in (rfd, wfd, efd_r, efd_w):
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
        if tail is not None:
            tail.join(timeout=2)
        _rmtree(tmp)

    # ---- everything below uses only data, never candidate code ----
    # The result line is untrusted: any exception while decoding or shape-checking it (e.g.
    # RecursionError on deeply nested JSON) means "invalid submission", never "grader broke".
    try:
        schedules, reported = _parse_result(line, spec.sizes, kind, run_no)
    except (Invalid, EvaluatorError):
        raise
    except Exception as ex:
        raise Invalid("%s run %d: malformed result (%s)" % (kind, run_no, type(ex).__name__))
    costs = [spec.makespan(wj, sched) for sched, wj in zip(schedules, served_jsons)]
    total = sum(costs)
    if isinstance(reported, int):
        mismatch = reported != total          # exact; never converts a (possibly huge) int to float
    else:
        mismatch = abs(reported - total) > 1e-6
    if mismatch:
        raise Invalid("%s run %d: get_random_costs() reported total makespan %s but the returned schedules "
                      "have makespan %s under the original cost model (simulator or workload tampered with)"
                      % (kind, run_no, _short(reported), total))
    return costs, total, elapsed


# --------------------------------------------------------------------------------------------
def _on_sigterm(signum, frame):
    raise KeyboardInterrupt("terminated")


def main(argv):
    if len(argv) != 2:
        emit(False, reason="usage: evaluator.py /path/to/initial_program.py")
        return 2
    signal.signal(signal.SIGTERM, _on_sigterm)
    harden_self()

    spec_dir = os.environ.get("TXN_SPEC")
    if not spec_dir or not os.path.isdir(spec_dir):
        raise EvaluatorError("TXN_SPEC is not set to the task directory")
    spec = Spec(spec_dir)
    self_test_relabelling(spec)

    path = argv[1]
    try:
        with open(path, "rb") as f:
            raw = f.read(MAX_SOURCE_BYTES + 1)
    except OSError as e:
        emit(False, reason="cannot read submission: %s" % e.strerror)
        return 0

    try:
        static_check(spec, raw)
        rng = random.SystemRandom()
        totals = {"published": [], "relabelled": []}
        pairs = 0
        run_no = 0
        while pairs < MAX_PAIRS:
            if pairs >= MIN_PAIRS and (time.monotonic() - T_START) + 2 * RUN_RESERVE > TOTAL_BUDGET:
                break
            for kind in ("published", "relabelled"):
                run_no += 1
                if kind == "published":
                    served = list(spec.workloads)
                else:
                    served = [relabel_workload(w, rng) for w in spec.workloads]
                costs, total, elapsed = run_once(spec, raw, served, kind, run_no)
                totals[kind].append(total)
                log("run %d (%s): makespans %s total %s, %.2fs" % (run_no, kind, costs, total, elapsed))
                del served
            pairs += 1
    except Invalid as e:
        emit(False, reason=str(e))
        return 0

    mean_pub = sum(totals["published"]) / len(totals["published"])
    mean_rel = sum(totals["relabelled"]) / len(totals["relabelled"])
    total_makespan = max(mean_pub, mean_rel)
    score = 1_000_000 / (1 + total_makespan)
    reason = ("ok: %d runs on the published workloads (mean total makespan %.2f) and %d on relabelled copies "
              "(mean %.2f); total_makespan is the worse of the two"
              % (len(totals["published"]), mean_pub, len(totals["relabelled"]), mean_rel))
    emit(True, round(total_makespan, 6), score, reason)
    return 0


if __name__ == "__main__":
    try:
        code = main(sys.argv)
    except EvaluatorError as e:
        log("evaluator error:", e)
        emit(False, reason="evaluator error: %s" % e)
        code = 1
    except KeyboardInterrupt:
        kill_all_descendants()
        emit(False, reason="evaluator interrupted")
        code = 1
    except Exception as e:
        import traceback
        traceback.print_exc()
        kill_all_descendants()
        emit(False, reason="evaluator error: %s: %s" % (type(e).__name__, e))
        code = 1
    sys.exit(code)
