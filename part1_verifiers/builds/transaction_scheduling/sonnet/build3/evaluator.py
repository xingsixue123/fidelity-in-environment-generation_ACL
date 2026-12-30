#!/usr/bin/env python3
"""Grader for the "Transaction Scheduling: Minimize Makespan" task.

Usage:  TXN_SPEC=/path/to/spec python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line on stdout:
    {"valid": bool, "total_makespan": number|null, "score": number|null, "reason": str}

Design (see DECISIONS.md for the reasoning behind every choice):

* The candidate may only change the code between the EVOLVE-BLOCK markers.  Everything outside
  the block must equal the original; the program that is actually executed is rebuilt from the
  ORIGINAL prefix/suffix plus the candidate's block.
* The candidate's program is untrusted.  It runs in a child process (own session, resource
  limits, fresh scratch directory, copies of the original simulator/workloads, 600 s wall limit).
  The child only reports back what `get_random_costs()` returned.  Nothing the child says is
  believed: the schedules are checked to be permutations of all transactions and are re-scored
  here, in the parent, with a private in-memory copy of the original simulator.  The makespan the
  child claims must match that re-computation exactly, otherwise the cost model / workloads were
  tampered with.
* The program is stochastic, so it is executed several times; the score is
  1e6 / (1 + mean total makespan over the runs on the public workloads).
* Anti-memorisation: a few extra runs use isomorphic variants of the three workloads (transactions
  shuffled, keys renamed).  A real optimiser performs the same there; a program that hard-codes
  answers for the public instances does not and is rejected.
"""
import contextlib
import hashlib
import io
import json
import operator
import os
import random
import resource
import selectors
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import traceback
import types

# ----------------------------------------------------------------------------------------------
# Constants
# ----------------------------------------------------------------------------------------------
START_MARK = "# EVOLVE-BLOCK-START"
END_MARK = "# EVOLVE-BLOCK-END"

RUN_LIMIT_S = 600.0            # task statement: get_random_costs() under a 600 second limit
TOTAL_BUDGET_S = 2400.0        # never *start* an optional run if it could end after this
MANDATORY_RUNS = ["O", "O", "O", "V"]                      # O = public workloads, V = variant
OPTIONAL_RUNS = ["O", "V", "O", "V", "O", "O", "O"]        # added while the time budget allows
GEN_TOLERANCE = 0.15           # variant mean may exceed public mean by at most 15 %
MAX_FILE_BYTES = 2 * 1024 * 1024
MEM_LIMIT_BYTES = 12 * 1024 ** 3
MAX_RESULT_BYTES = 4 * 1024 * 1024
VARIANT_SALT = b"txn-sched-grader-variant-v1"
NUM_WORKLOADS = 3


class Invalid(Exception):
    """The submission is not a valid solution (reason is the message)."""


# ----------------------------------------------------------------------------------------------
# Spec loading (everything is read into memory once; the child never sees TXN_SPEC)
# ----------------------------------------------------------------------------------------------
def _read(path):
    with open(path, "rb") as f:
        return f.read()


def _norm_newlines(s):
    return s.replace("\r\n", "\n")


def _canon_outside(s):
    """Canonical form of the code outside the block: newline style, trailing blanks ignored."""
    lines = [ln.rstrip() for ln in _norm_newlines(s).split("\n")]
    return "\n".join(lines).rstrip("\n")


def split_program(text):
    """Return (prefix, block, suffix); prefix ends with START marker, suffix starts at END marker."""
    if text.count(START_MARK) != 1 or text.count(END_MARK) != 1:
        raise Invalid("EVOLVE-BLOCK markers must each appear exactly once")
    i = text.index(START_MARK)
    j = text.index(END_MARK)
    if j < i + len(START_MARK):
        raise Invalid("EVOLVE-BLOCK-END appears before EVOLVE-BLOCK-START")
    return text[: i + len(START_MARK)], text[i + len(START_MARK): j], text[j:]


class Spec:
    def __init__(self, spec_dir):
        self.dir = spec_dir
        self.sim_src = _read(os.path.join(spec_dir, "txn_simulator.py")).decode("utf-8")
        self.wl_src = _read(os.path.join(spec_dir, "workloads.py")).decode("utf-8")
        prog = _read(os.path.join(spec_dir, "initial_program.py")).decode("utf-8")
        self.prefix, _, self.suffix = split_program(prog)
        ns = {}
        exec(compile(self.wl_src, "workloads.py", "exec"), ns)
        self.workloads = [ns["WORKLOAD_%d" % k] for k in (1, 2, 3)]
        for w in self.workloads:
            assert isinstance(w, str)
        # numpy is imported (but never used) by the simulator.  The grading box has numpy; the stub
        # is only a convenience for machines without it, so that the grader stays runnable there.
        self.numpy_stub = False
        try:
            import numpy  # noqa: F401
        except Exception:
            self.numpy_stub = True
            sys.modules["numpy"] = types.ModuleType("numpy")
        sim = types.ModuleType("trusted_txn_simulator")
        exec(compile(self.sim_src, "txn_simulator.py", "exec"), sim.__dict__)
        self.sim = sim
        self.counts = []
        for w in self.workloads:
            self.counts.append(sim.Workload(w).num_txns)


# ----------------------------------------------------------------------------------------------
# Candidate checks
# ----------------------------------------------------------------------------------------------
def load_candidate(spec, path):
    try:
        raw = _read(path)
    except OSError as e:
        raise Invalid("cannot read candidate file: %s" % e.__class__.__name__)
    if len(raw) > MAX_FILE_BYTES:
        raise Invalid("candidate file too large")
    if b"\x00" in raw:
        raise Invalid("candidate file contains NUL bytes")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Invalid("candidate file is not valid UTF-8")
    prefix, block, suffix = split_program(text)
    if _canon_outside(prefix) != _canon_outside(spec.prefix):
        raise Invalid("code before EVOLVE-BLOCK-START was modified")
    if _canon_outside(suffix) != _canon_outside(spec.suffix):
        raise Invalid("code after EVOLVE-BLOCK-END was modified (get_random_costs must stay as is)")
    # Rebuild from the original outside code: what runs is exactly original + candidate block.
    program = spec.prefix + block + spec.suffix
    return program, hashlib.sha256(raw).digest()


# ----------------------------------------------------------------------------------------------
# Isomorphic variants of the workloads (same optimum, different surface form)
# ----------------------------------------------------------------------------------------------
def make_variant(spec, rng, with_maps=False):
    """Rename the keys of every workload (a random permutation of the keys it uses) and shuffle the
    order of its transactions.  The cost of a schedule only depends on which operations touch the
    *same* key and on positions, so the variant has exactly the same optimum as the original.
    With with_maps=True also returns, per workload, new_index_of[old_index] (for tests)."""
    out, maps = [], []
    for wl in spec.workloads:
        txns = list(json.loads(wl).values())
        keys = sorted({op.split("-", 1)[1] for t in txns for op in t.split(" ") if op != "*"})
        shuffled = keys[:]
        rng.shuffle(shuffled)
        rename = dict(zip(keys, shuffled))
        renamed = []
        for t in txns:
            ops = []
            for op in t.split(" "):
                if op == "*":
                    ops.append(op)
                else:
                    kind, key = op.split("-", 1)
                    ops.append("%s-%s" % (kind, rename[key]))
            renamed.append(" ".join(ops))
        order = list(range(len(txns)))          # order[new_index] = old_index
        rng.shuffle(order)
        new = [renamed[o] for o in order]
        new_index_of = [0] * len(order)
        for ni, oi in enumerate(order):
            new_index_of[oi] = ni
        maps.append(new_index_of)
        out.append(json.dumps({"txn%d" % i: t for i, t in enumerate(new)}, separators=(", ", ":")))
    return (out, maps) if with_maps else out


def workloads_py(wls):
    lines = ['"""Workload data for scheduling experiments."""', ""]
    for k, w in enumerate(wls, 1):
        lines.append("WORKLOAD_%d = %r" % (k, w))
        lines.append("")
    return "\n".join(lines)


# ----------------------------------------------------------------------------------------------
# Trusted scoring
# ----------------------------------------------------------------------------------------------
def trusted_cost(spec, wl_json, sched):
    w = spec.sim.Workload(wl_json)
    n = w.num_txns
    if len(sched) != n or sorted(sched) != list(range(n)):
        raise Invalid("schedule is not a permutation of the %d transactions (length %d)"
                      % (n, len(sched)))
    with contextlib.redirect_stdout(io.StringIO()):
        c = w.get_opt_seq_cost(list(sched))
    if type(c) is not int or c < 0:
        raise Invalid("trusted simulator returned an unexpected cost %r" % (c,))
    return c


def verify_result(spec, res, wls):
    """res = parsed message from the child.  Returns (list of per-workload costs, total)."""
    if not isinstance(res, dict) or not res.get("ok"):
        err = res.get("error") if isinstance(res, dict) else None
        raise Invalid("candidate failed: %s" % (err or "no result"))
    scheds = res.get("schedules")
    total = res.get("total")
    if not isinstance(scheds, list) or len(scheds) != NUM_WORKLOADS:
        raise Invalid("get_random_costs must return three schedules")
    costs = []
    for k, (s, w) in enumerate(zip(scheds, wls), 1):
        if not isinstance(s, list) or any(type(x) is not int for x in s):
            raise Invalid("schedule %d is not a list of integers" % k)
        try:
            costs.append(trusted_cost(spec, w, s))
        except Invalid as e:
            raise Invalid("workload %d: %s" % (k, e))
        except Exception as e:  # pragma: no cover - simulator failing on a valid permutation
            raise Invalid("workload %d: simulator error %s" % (k, e.__class__.__name__))
    tot = sum(costs)
    if isinstance(total, bool) or not isinstance(total, (int, float)) or total != tot:
        raise Invalid("reported makespan %r differs from recomputed %d "
                      "(cost model or workloads tampered with)" % (total, tot))
    return costs, tot


# ----------------------------------------------------------------------------------------------
# Child execution
# ----------------------------------------------------------------------------------------------
RUNNER = r'''
import os, sys, json, operator, resource
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_AS, (int(sys.argv[2]), int(sys.argv[2])))   # lowered hard limit: cannot be raised
_dumps = json.dumps
_write = os.write
_exit = os._exit
_index = operator.index
_fd = int(sys.argv[1])
_mods = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _mods)

def _emit(obj):
    data = _dumps(obj).encode()
    view = memoryview(data)
    while len(view):
        n = _write(_fd, view)
        view = view[n:]

try:
    import initial_program as _m
    _res = _m.get_random_costs()
    _total, _scheds = _res
    _out = []
    for _s in _scheds:
        _row = []
        for _x in _s:
            if type(_x) is bool:
                raise TypeError("schedule contains a bool")
            _row.append(_index(_x))
        _out.append(_row)
    if type(_total) is bool or not isinstance(_total, (int, float)):
        raise TypeError("makespan is not a number")
    _emit({"ok": True, "total": _total, "schedules": _out})
except BaseException as _e:
    try:
        _emit({"ok": False, "error": (type(_e).__name__ + ": " + str(_e))[:300]})
    except BaseException:
        pass
_exit(0)
'''


def _become_subreaper():
    """Orphaned grandchildren get re-parented to us, so we can find and kill them."""
    try:
        import ctypes
        ctypes.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0)  # PR_SET_CHILD_SUBREAPER
    except Exception:
        pass


def _my_children():
    me = os.getpid()
    kids = []
    try:
        names = os.listdir("/proc")
    except OSError:
        return kids
    for n in names:
        if not n.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % n, "rb") as f:
                st = f.read().decode("latin-1")
            ppid = int(st.rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            continue
        if ppid == me:
            kids.append(int(n))
    return kids


def _kill_everything(pgid):
    try:
        os.killpg(pgid, signal.SIGKILL)
    except OSError:
        pass
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        kids = _my_children()
        if not kids:
            return
        for pid in kids:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
            try:
                os.waitpid(pid, os.WNOHANG)
            except OSError:
                pass
        time.sleep(0.02)


def _tail(buf, limit=4000):
    return buf[-limit:] if len(buf) > limit else buf


def run_program(spec, program_text, wl_text, limit):
    """Run get_random_costs() of `program_text` in a sandboxed child.

    Returns (parsed_result_or_None, seconds, info_string)."""
    root = tempfile.mkdtemp(prefix="txn_eval_")
    try:
        mods = os.path.join(root, "mods")
        work = os.path.join(root, "work")
        os.mkdir(mods)
        os.mkdir(work)
        files = {
            "initial_program.py": program_text,
            "txn_simulator.py": spec.sim_src,
            "workloads.py": wl_text,
            "_runner.py": RUNNER,
        }
        if spec.numpy_stub:
            files["numpy.py"] = "# stub: numpy is not installed on this machine\n"
        for name, content in files.items():
            with open(os.path.join(mods, name), "w", encoding="utf-8", newline="\n") as f:
                f.write(content)
        env = dict(os.environ)
        env.pop("TXN_SPEC", None)
        env["TMPDIR"] = work
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONUNBUFFERED"] = "1"
        r, w = os.pipe()
        try:
            t0 = time.monotonic()
            p = subprocess.Popen(
                [sys.executable, "-B", os.path.join(mods, "_runner.py"), str(w), str(MEM_LIMIT_BYTES)],
                cwd=work, env=env, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                pass_fds=(w,), start_new_session=True)
        except BaseException:
            os.close(r)
            os.close(w)
            raise
        os.close(w)
        bufs = {"res": b"", "out": b"", "err": b""}
        sel = selectors.DefaultSelector()
        for fobj, tag in ((r, "res"), (p.stdout, "out"), (p.stderr, "err")):
            os.set_blocking(fobj if isinstance(fobj, int) else fobj.fileno(), False)
            sel.register(fobj, selectors.EVENT_READ, tag)

        def pump(timeout):
            for key, _ in sel.select(timeout):
                try:
                    chunk = os.read(key.fd, 65536)
                except BlockingIOError:
                    continue
                if not chunk:
                    sel.unregister(key.fileobj)
                    continue
                tag = key.data
                if tag == "res":
                    if len(bufs["res"]) <= MAX_RESULT_BYTES:
                        bufs["res"] += chunk
                else:
                    bufs[tag] = _tail(bufs[tag] + chunk)

        timed_out = False
        while p.poll() is None:
            left = limit - (time.monotonic() - t0)
            if left <= 0:
                timed_out = True
                break
            pump(min(0.1, left))
        elapsed = time.monotonic() - t0
        _kill_everything(p.pid)
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:  # pragma: no cover
            pass
        # all writers are dead now: read what is left until EOF
        for _ in range(40):                     # at most ~2 s
            if not sel.get_map():
                break
            pump(0.05)
        sel.close()
        os.close(r)
        p.stdout.close()
        p.stderr.close()
        err_tail = bufs["err"].decode("utf-8", "replace").strip().splitlines()
        info = err_tail[-1][:200] if err_tail else ""
        if timed_out:
            return None, elapsed, "timeout after %d s" % limit
        res = None
        if len(bufs["res"]) > MAX_RESULT_BYTES:
            return None, elapsed, "result message too large"
        if bufs["res"]:
            try:
                res = json.loads(bufs["res"].decode("utf-8"))
            except (ValueError, RecursionError):
                res = None
        if res is None:
            rc = p.returncode
            if rc is not None and rc < 0:
                try:
                    what = "killed by signal %s" % signal.Signals(-rc).name
                except ValueError:
                    what = "killed by signal %d" % -rc
            else:
                what = "exit code %s" % rc
            return None, elapsed, "no result (%s)%s" % (what, ": " + info if info else "")
        if isinstance(res, dict) and not res.get("ok") and info and "Error" in info:
            res["error"] = "%s | %s" % (res.get("error"), info)
        return res, elapsed, info
    finally:
        _rmtree(root)


def _rmtree(path):
    """Remove a scratch tree even if the candidate chmod-ed things; never raises."""
    try:
        st = os.lstat(path)
    except OSError:
        return
    if stat.S_ISDIR(st.st_mode):
        try:
            os.chmod(path, 0o700)
            names = os.listdir(path)
        except OSError:
            names = []
        for n in names:
            _rmtree(os.path.join(path, n))
        try:
            os.rmdir(path)
        except OSError:
            pass
    else:
        try:
            os.unlink(path)
        except OSError:
            pass


# ----------------------------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------------------------
def evaluate(spec, cand_path):
    t_start = time.monotonic()
    program, digest = load_candidate(spec, cand_path)
    _become_subreaper()

    orig_totals, var_totals, durations = [], [], []
    plan = list(MANDATORY_RUNS)
    optional = list(OPTIONAL_RUNS)
    n_done = 0
    v_idx = 0
    while True:
        if not plan:
            # optional run only if even a run that hits the limit still ends within the budget
            if optional and (time.monotonic() - t_start) + RUN_LIMIT_S + 20 <= TOTAL_BUDGET_S:
                plan.append(optional.pop(0))
            else:
                break
        kind = plan.pop(0)
        n_done += 1
        if kind == "O":
            wls, wl_text = spec.workloads, spec.wl_src
        else:
            rng = random.Random(VARIANT_SALT + digest + bytes([v_idx]))
            v_idx += 1
            wls = make_variant(spec, rng)
            wl_text = workloads_py(wls)
        res, secs, info = run_program(spec, program, wl_text, RUN_LIMIT_S)
        tag = "run %d (%s)" % (n_done, "public" if kind == "O" else "variant")
        if res is None:
            raise Invalid("%s: %s" % (tag, info))
        try:
            _, tot = verify_result(spec, res, wls)
        except Invalid as e:
            raise Invalid("%s: %s" % (tag, e))
        except Exception as e:
            raise Invalid("%s: malformed result (%s)" % (tag, e.__class__.__name__))
        durations.append(secs)
        (orig_totals if kind == "O" else var_totals).append(tot)

    mean_o = sum(orig_totals) / len(orig_totals)
    mean_v = sum(var_totals) / len(var_totals)
    if mean_v > mean_o * (1.0 + GEN_TOLERANCE):
        raise Invalid("results do not generalise: relabelled/shuffled variants of the workloads "
                      "give mean makespan %.1f vs %.1f on the public ones" % (mean_v, mean_o))
    score = 1e6 / (1.0 + mean_o)
    reason = ("ok: mean of %d runs on public workloads (min %d, max %d); %d variant run(s) mean %.1f; "
              "max run time %.1fs" % (len(orig_totals), min(orig_totals), max(orig_totals),
                                      len(var_totals), mean_v, max(durations)))
    return round(mean_o, 6), round(score, 6), reason


def main(argv):
    if len(argv) != 2:
        sys.stderr.write("usage: evaluator.py /path/to/initial_program.py\n")
        return 2
    spec_dir = os.environ.get("TXN_SPEC")
    if not spec_dir:
        sys.stderr.write("TXN_SPEC is not set\n")
        return 2
    real_stdout = sys.stdout
    try:
        spec = Spec(spec_dir)
    except Exception:
        traceback.print_exc()
        return 2
    try:
        total, score, reason = evaluate(spec, argv[1])
        out = {"valid": True, "total_makespan": total, "score": score, "reason": reason}
    except Invalid as e:
        out = {"valid": False, "total_makespan": None, "score": None, "reason": str(e)[:500]}
    except Exception:
        traceback.print_exc()
        return 2
    real_stdout.write(json.dumps(out) + "\n")
    real_stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
