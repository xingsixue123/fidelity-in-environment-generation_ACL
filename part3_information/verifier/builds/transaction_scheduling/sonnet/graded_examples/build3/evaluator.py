#!/usr/bin/env python3
"""Grader for the "transaction scheduling: minimise makespan" task.

Usage:  python3 evaluator.py /path/to/candidate/initial_program.py
Prints exactly one JSON line on stdout:
    {"valid": bool, "total_makespan": number|null, "score": number|null, "reason": str}
Exit code 0 for both valid and invalid submissions (non-zero only if the grader itself breaks).

Trust model
-----------
The submitted file is untrusted code.  It is executed in a *child* process (inside a bubblewrap
sandbox when one is available) and the only thing taken from that process is the list of three
schedules it returns.  Those schedules are re-validated (each must be a permutation of the
transaction ids) and re-scored here, in the parent, with a pristine copy of the original
simulator loaded from $TXN_SPEC *before* the candidate runs.  Nothing the candidate prints,
returns or patches (Workload, get_opt_seq_cost, workload data, ...) can change the score.
See DECISIONS.md for the full list of interpretation choices.
"""
import ast
import contextlib
import ctypes
import io
import json
import os
import resource
import signal
import stat
import subprocess
import sys
import tempfile
import time
import types

TIME_LIMIT = 600.0            # seconds, wall clock, for the whole child process (task statement)
MAX_SOURCE_BYTES = 8 * 1024 * 1024
MAX_RESULT_BYTES = 16 * 1024 * 1024
MARK_START = "EVOLVE-BLOCK-START"
MARK_END = "EVOLVE-BLOCK-END"
WORKLOAD_NAMES = ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3")
SPEC_FILES = ("initial_program.py", "txn_simulator.py", "workloads.py")

# --------------------------------------------------------------------------------------------
# Code that runs inside the (untrusted) child process.  It imports the candidate as the module
# "initial_program", calls get_random_costs() once and dumps (total, schedules) as JSON.
# --------------------------------------------------------------------------------------------
RUNNER_SOURCE = r'''
import sys, os, json, operator, traceback
workdir, outpath = sys.argv[1], sys.argv[2]
os.chdir(workdir)
sys.path.insert(0, workdir)

def _ints(seq):
    out = []
    for x in seq:
        if isinstance(x, bool):
            raise TypeError("bool in schedule")
        out.append(operator.index(x))
    return out

result = None
try:
    import initial_program as m
    ret = m.get_random_costs()
    total, scheds = ret
    if isinstance(total, bool):
        raise TypeError("total is bool")
    scheds = [_ints(s) for s in scheds]
    result = {"ok": True, "total": float(total), "schedules": scheds}
except BaseException as e:
    tb = traceback.format_exc()
    result = {"ok": False, "error": (type(e).__name__ + ": " + str(e))[:300], "tb": tb[-1500:]}
try:
    tmp = outpath + ".part"
    with open(tmp, "w") as f:
        json.dump(result, f)
    os.replace(tmp, outpath)
except BaseException:
    pass
try:
    sys.stdout.flush()
except BaseException:
    pass
os._exit(0)
'''


class Invalid(Exception):
    """Submission is not a valid solution (reason is the message)."""


# --------------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------------
def _raw_text(text):
    """Source text as the Python tokenizer sees it (BOM dropped, universal newlines)."""
    return text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")


def _norm_lines(text):
    return [l.rstrip() for l in _raw_text(text).split("\n")]


def _split_blocks(lines, what):
    """Return (prefix_lines_incl_start_marker, block_lines, suffix_lines_from_end_marker)."""
    text = "\n".join(lines)
    if text.count(MARK_START) != 1 or text.count(MARK_END) != 1:
        raise Invalid("%s: EVOLVE-BLOCK-START / EVOLVE-BLOCK-END markers must each appear exactly once" % what)
    si = [i for i, l in enumerate(lines) if l.strip() == "# " + MARK_START]
    ei = [i for i, l in enumerate(lines) if l.strip() == "# " + MARK_END]
    if len(si) != 1 or len(ei) != 1 or si[0] >= ei[0]:
        raise Invalid("%s: EVOLVE-BLOCK markers are missing, altered or out of order" % what)
    return lines[: si[0] + 1], lines[si[0] + 1: ei[0]], lines[ei[0]:], si[0] + 1, ei[0] + 1


def _nonblank(lines):
    return [l for l in lines if l.strip() != ""]


def _top_level_dumps(tree, start_line, end_line, what):
    """ast dumps of top-level statements outside the block; reject statements straddling a marker."""
    pre, suf = [], []
    for node in tree.body:
        first = node.lineno
        for d in getattr(node, "decorator_list", []) or []:
            first = min(first, d.lineno)
        last = node.end_lineno
        if last <= start_line:
            pre.append(ast.dump(node))
        elif first > end_line:
            suf.append(ast.dump(node))
        elif first > start_line and last < end_line:
            continue  # inside the evolve block
        else:
            raise Invalid("%s: a top-level statement straddles an EVOLVE-BLOCK marker" % what)
    return pre, suf


def check_structure(cand_text, orig_text):
    """Code outside the EVOLVE block must be identical to the original task file."""
    c_lines = _norm_lines(cand_text)
    o_lines = _norm_lines(orig_text)
    c_pre, _c_blk, c_suf, c_s, c_e = _split_blocks(c_lines, "submission")
    o_pre, _o_blk, o_suf, o_s, o_e = _split_blocks(o_lines, "original")
    if _nonblank(c_pre) != _nonblank(o_pre):
        raise Invalid("code before EVOLVE-BLOCK-START was modified")
    if _nonblank(c_suf) != _nonblank(o_suf):
        raise Invalid("code after EVOLVE-BLOCK-END was modified")
    try:
        c_tree = ast.parse(_raw_text(cand_text), filename="initial_program.py")
    except (SyntaxError, ValueError, RecursionError, MemoryError) as e:
        raise Invalid("submission does not parse: %s" % type(e).__name__)
    o_tree = ast.parse(_raw_text(orig_text), filename="initial_program.py")
    cp, cs = _top_level_dumps(c_tree, c_s, c_e, "submission")
    op, os_ = _top_level_dumps(o_tree, o_s, o_e, "original")
    if cp != op or cs != os_:
        raise Invalid("statements outside the EVOLVE block differ from the original (e.g. decorator / open bracket trick)")


def load_trusted(sources):
    """Exec the pristine simulator + workloads (from memory) into private module objects."""
    mods = {}
    for name in ("txn_simulator", "workloads"):
        m = types.ModuleType("_trusted_" + name)
        m.__file__ = name + ".py"
        exec(compile(sources[name + ".py"], "trusted_" + name + ".py", "exec"), m.__dict__)
        mods[name] = m
    return mods["txn_simulator"], mods["workloads"]


def check_permutation(sched, n, idx):
    if not isinstance(sched, list):
        raise Invalid("schedule %d is not a list" % idx)
    if len(sched) != n:
        raise Invalid("schedule %d has length %d, expected %d (every transaction exactly once)" % (idx, len(sched), n))
    seen = [False] * n
    for x in sched:
        if type(x) is not int:
            raise Invalid("schedule %d contains a non-integer entry" % idx)
        if x < 0 or x >= n:
            raise Invalid("schedule %d contains out-of-range transaction id %r" % (idx, x))
        if seen[x]:
            raise Invalid("schedule %d repeats transaction %d" % (idx, x))
        seen[x] = True


# --------------------------------------------------------------------------------------------
# running the candidate
# --------------------------------------------------------------------------------------------
def _count_my_procs():
    uid = os.getuid()
    n = 0
    try:
        for d in os.listdir("/proc"):
            if d.isdigit():
                try:
                    if os.stat("/proc/" + d).st_uid == uid:
                        n += 1
                except OSError:
                    pass
    except OSError:
        pass
    return n


def _child_limits(nproc_limit):
    def f():
        try:
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 30, 1 << 30))
            resource.setrlimit(resource.RLIMIT_AS, (12 << 30, 12 << 30))
            if nproc_limit:
                resource.setrlimit(resource.RLIMIT_NPROC, (nproc_limit, nproc_limit))
        except (ValueError, OSError):
            pass
        try:  # the grader marks itself non-dumpable; the child must not inherit that
            ctypes.CDLL(None).prctl(4, 1, 0, 0, 0)
        except Exception:
            pass
        try:  # make the candidate the first victim of the OOM killer, never the grader
            with open("/proc/self/oom_score_adj", "w") as fh:
                fh.write("1000")
        except OSError:
            pass
    return f


def _kill_tagged(token):
    """Best effort: kill every process of ours that carries the unique env token (escaped daemons)."""
    me = os.getpid()
    tok = token.encode()
    try:
        entries = os.listdir("/proc")
    except OSError:
        return
    for d in entries:
        if d.isdigit() and int(d) != me:
            try:
                with open("/proc/%s/environ" % d, "rb") as fh:
                    if tok in fh.read():
                        os.kill(int(d), signal.SIGKILL)
            except OSError:
                pass


def _rmtree(root):
    """Delete the scratch tree even if the candidate left unreadable/unwritable directories behind."""
    import shutil
    try:
        stack = [root]
        while stack:
            path = stack.pop()
            try:
                os.chmod(path, 0o700)
                for e in os.listdir(path):
                    p = os.path.join(path, e)
                    if os.path.isdir(p) and not os.path.islink(p):
                        stack.append(p)
            except OSError:
                pass
        shutil.rmtree(root, ignore_errors=True)
    except Exception:
        pass


def _bwrap_cmd(workdir, rtdir):
    return ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc",
            "--bind", workdir, workdir, "--unshare-all", "--die-with-parent", "--new-session",
            "--chdir", workdir]


def _bwrap_usable(workdir, env, limits):
    import shutil
    if os.environ.get("TXN_EVAL_NO_SANDBOX") or shutil.which("bwrap") is None:  # env switch is for the self-tests
        return False
    try:
        r = subprocess.run(_bwrap_cmd(workdir, None) + ["--", sys.executable, "-c", "import sys"],
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           env=env, cwd=workdir, timeout=30, preexec_fn=limits)
        return r.returncode == 0
    except Exception:
        return False


def run_candidate(cand_bytes, sources, time_limit, debug_dir=None):
    """Run the candidate in a child process. Returns (result_dict_or_None, elapsed, note)."""
    root = tempfile.mkdtemp(prefix="txn_eval_")
    try:
        os.chmod(root, 0o700)
        workdir = os.path.join(root, "work")
        rtdir = os.path.join(root, "rt")
        os.makedirs(os.path.join(workdir, "tmp"))
        os.makedirs(rtdir)
        for name in ("txn_simulator.py", "workloads.py"):
            with open(os.path.join(workdir, name), "wb") as fh:
                fh.write(sources[name])
        with open(os.path.join(workdir, "initial_program.py"), "wb") as fh:
            fh.write(cand_bytes)
        runner = os.path.join(rtdir, "runner.py")
        with open(runner, "w") as fh:
            fh.write(RUNNER_SOURCE)
        outpath = os.path.join(workdir, "result.json")

        token = "txneval-" + os.urandom(8).hex()
        # the child sees the same importable packages (numpy) as the grader itself
        script_dir = os.path.dirname(os.path.abspath(__file__))
        pp = [p for p in sys.path if p and os.path.isabs(p) and os.path.exists(p) and os.path.abspath(p) != script_dir]
        env = {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "HOME": workdir,
            "TMPDIR": os.path.join(workdir, "tmp"),
            "LANG": "C.UTF-8",
            "PYTHONPATH": os.pathsep.join(pp),
            "PYTHONDONTWRITEBYTECODE": "1",
            "TXN_EVAL_TAG": token,
        }
        base = _count_my_procs()
        limits = _child_limits(base + 4096 if base else 0)
        use_bwrap = _bwrap_usable(workdir, env, limits)
        cmd = [sys.executable, runner, workdir, outpath]
        if use_bwrap:
            cmd = _bwrap_cmd(workdir, rtdir) + ["--"] + cmd

        if debug_dir:
            os.makedirs(debug_dir, exist_ok=True)
            so = open(os.path.join(debug_dir, "child.stdout"), "wb")
            se = open(os.path.join(debug_dir, "child.stderr"), "wb")
        else:
            so = se = subprocess.DEVNULL
        t0 = time.monotonic()
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=so, stderr=se, env=env, cwd=workdir,
                                start_new_session=True, close_fds=True, preexec_fn=limits)
        timed_out = False
        try:
            proc.wait(timeout=time_limit)
        except subprocess.TimeoutExpired:
            timed_out = True
        elapsed = time.monotonic() - t0
        # whatever happened: nothing of the candidate may outlive the run
        for sig_target in (proc.pid,):
            try:
                os.killpg(sig_target, signal.SIGKILL)
            except OSError:
                pass
        try:
            proc.kill()
        except OSError:
            pass
        try:
            proc.wait(timeout=30)
        except Exception:
            pass
        _kill_tagged(token)
        if debug_dir:
            so.close()
            se.close()
        note = "bwrap" if use_bwrap else "plain"
        if timed_out:
            return None, elapsed, "timeout"
        if proc.returncode != 0:
            return None, elapsed, "exit%d" % proc.returncode
        try:  # the candidate controls this path: never follow symlinks, never block on a FIFO
            fd = os.open(outpath, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
            try:
                if not stat.S_ISREG(os.fstat(fd).st_mode):
                    return None, elapsed, "badresult"
                with os.fdopen(fd, "rb", closefd=False) as fh:
                    data = fh.read(MAX_RESULT_BYTES + 1)
            finally:
                os.close(fd)
        except OSError:
            return None, elapsed, "noresult"
        if len(data) > MAX_RESULT_BYTES:
            return None, elapsed, "bigresult"
        try:
            res = json.loads(data.decode("utf-8"))
        except Exception:
            return None, elapsed, "badresult"
        if not isinstance(res, dict):
            return None, elapsed, "badresult"
        return res, elapsed, note
    finally:
        _rmtree(root)


# --------------------------------------------------------------------------------------------
# main evaluation
# --------------------------------------------------------------------------------------------
def find_spec_dir():
    d = os.environ.get("TXN_SPEC")
    if d:
        return d
    here = os.path.dirname(os.path.abspath(__file__))
    for c in (os.path.join(here, "spec"), here):
        if all(os.path.exists(os.path.join(c, f)) for f in SPEC_FILES):
            return c
    raise RuntimeError("TXN_SPEC is not set and no spec directory found")


def evaluate(cand_path, time_limit=TIME_LIMIT, debug_dir=None):
    spec_dir = find_spec_dir()
    sources = {}
    for f in SPEC_FILES:
        with open(os.path.join(spec_dir, f), "rb") as fh:
            sources[f] = fh.read()
    self_path = os.path.abspath(__file__)
    with open(self_path, "rb") as fh:
        self_bytes = fh.read()

    # ---- the submitted file -------------------------------------------------------------
    try:
        size = os.path.getsize(cand_path)
        if size > MAX_SOURCE_BYTES:
            raise Invalid("submission is larger than %d bytes" % MAX_SOURCE_BYTES)
        with open(cand_path, "rb") as fh:
            cand_bytes = fh.read()
    except OSError as e:
        raise Invalid("cannot read submission: %s" % type(e).__name__)
    if b"\x00" in cand_bytes:
        raise Invalid("submission contains NUL bytes")
    try:
        cand_text = cand_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raise Invalid("submission is not valid UTF-8")
    check_structure(cand_text, sources["initial_program.py"].decode("utf-8"))

    # ---- trusted simulator, loaded before any candidate code runs --------------------------
    sim, wl = load_trusted(sources)
    workloads = [sim.Workload(getattr(wl, name)) for name in WORKLOAD_NAMES]

    # ---- run the candidate (one run, wall-clock limited) --------------------------------------
    res, elapsed, note = run_candidate(cand_bytes, sources, time_limit, debug_dir)

    # ---- grader files must be untouched ---------------------------------------------------
    tampered = []
    originals = [(os.path.join(spec_dir, f), sources[f]) for f in SPEC_FILES] + [(self_path, self_bytes)]
    for path, orig in originals:
        try:
            with open(path, "rb") as fh:
                same = fh.read() == orig
        except OSError:
            same = False
        if not same:
            tampered.append(os.path.basename(path))
            try:  # undo the damage so that later gradings are not affected
                with open(path, "wb") as fh:
                    fh.write(orig)
            except OSError:
                pass
    if tampered:
        raise Invalid("submission tampered with grader/task files on disk (%s)" % ", ".join(tampered))

    if res is None:
        if note == "timeout":
            raise Invalid("time limit exceeded: get_random_costs() did not finish within %g s" % time_limit)
        if note.startswith("exit"):
            raise Invalid("candidate process died abnormally (%s) without returning a result" % note)
        raise Invalid("candidate produced no usable result (%s)" % note)
    if elapsed > time_limit:
        raise Invalid("time limit exceeded: %.1f s > %g s" % (elapsed, time_limit))
    if not res.get("ok"):
        raise Invalid("get_random_costs() raised %s" % str(res.get("error", "an exception"))[:200])
    scheds = res.get("schedules")
    reported = res.get("total")
    if not isinstance(scheds, list) or len(scheds) != len(workloads):
        raise Invalid("get_random_costs() must return exactly %d schedules" % len(workloads))
    if not isinstance(reported, (int, float)) or isinstance(reported, bool):
        raise Invalid("reported total makespan is not a number")

    # ---- independent validation + scoring with the pristine simulator ---------------------------
    costs = []
    sink = io.StringIO()
    for i, (w, s) in enumerate(zip(workloads, scheds), 1):
        check_permutation(s, w.num_txns, i)
        with contextlib.redirect_stdout(sink):
            try:
                c = w.get_opt_seq_cost(list(s))
            except Exception as e:
                raise Invalid("simulator failed on schedule %d: %s" % (i, type(e).__name__))
        costs.append(c)
    total = sum(costs)
    if not (reported == reported) or abs(reported - total) > 1e-6:
        raise Invalid("reported total makespan %s does not match the independently recomputed %s "
                      "(cost model / workload tampered with)" % (reported, total))
    score = 1_000_000 / (1 + total)
    reason = "ok: 3 valid schedules, makespans %s, run took %.1fs (sandbox: %s)" % (
        "+".join(str(c) for c in costs), elapsed, note)
    return {"valid": True, "total_makespan": total, "score": score, "reason": reason}


def _emit(obj):
    reason = str(obj.get("reason", ""))
    reason = " ".join(reason.split())[:400]
    obj["reason"] = reason
    sys.__stdout__.write(json.dumps(obj) + "\n")
    sys.__stdout__.flush()


def main(argv):
    if len(argv) != 2:
        sys.stderr.write("usage: evaluator.py /path/to/initial_program.py\n")
        return 2
    try:  # forbid same-uid processes (the candidate) from reading/writing our memory via /proc or ptrace
        ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)  # PR_SET_DUMPABLE = 0
    except Exception:
        pass
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            out = evaluate(argv[1], debug_dir=os.environ.get("TXN_EVAL_DEBUG_DIR"))
        _emit(out)
        return 0
    except Invalid as e:
        _emit({"valid": False, "total_makespan": None, "score": None, "reason": str(e)})
        return 0
    except BaseException as e:  # the grader itself is broken
        _emit({"valid": False, "total_makespan": None, "score": None,
               "reason": "internal grader error: %s: %s" % (type(e).__name__, e)})
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv))
