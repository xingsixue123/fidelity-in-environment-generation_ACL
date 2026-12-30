#!/usr/bin/env python3
"""Grader for the "Transaction Scheduling: Minimize Makespan" task.

    python3 evaluator.py /path/to/candidate/initial_program.py

prints exactly one JSON line
    {"valid": bool, "total_makespan": number|null, "score": number|null, "reason": str}
and exits 0 (also for invalid submissions).  Non-zero exit only if the evaluator itself breaks.

How it works (see DECISIONS.md for the reasoning):
  * the candidate source must keep everything outside its single EVOLVE block identical to the published file;
  * the candidate is never imported into this process.  Its get_random_costs() is run in a child process
    (own temp dir, optional bubblewrap sandbox, 600 s wall-clock limit for the whole process, killed afterwards);
  * the child only hands back the three schedules.  Every schedule is checked to be a permutation of
    0..n-1 and is re-costed HERE with the trusted txn_simulator from $TXN_SPEC; the makespan the program
    reports must equal the trusted one;
  * three independent runs: run 1 on the published workloads, runs 2-3 on freshly randomised, cost-isomorphic
    relabellings of them (keys renamed, transactions shuffled).  total_makespan is the median of the three
    trusted totals, score = 1e6 / (1 + total_makespan).  Every run must be valid.
"""
import contextlib
import ctypes
import importlib.util
import json
import operator
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

sys.dont_write_bytecode = True

TIME_LIMIT_S = 600.0                       # wall-clock limit of one run (whole child process), as in the task text
RUN_PLAN = ("official", "variant", "variant")
MEM_LIMIT_BYTES = 12 << 30                 # address-space cap for the candidate (machine has 16 GB)
MAX_SOURCE_BYTES = 1 << 20
MAX_RESULT_BYTES = 8 << 20
START_MARK = "# EVOLVE-BLOCK-START"
END_MARK = "# EVOLVE-BLOCK-END"
DEFAULT_SPEC = "<data>/spec"

# --------------------------------------------------------------------------------------------------------------
# Code that runs inside the (untrusted) child process.  It only calls the candidate's get_random_costs() and
# serialises the three schedules; nothing it reports is trusted by the parent without re-validation.
# --------------------------------------------------------------------------------------------------------------
RUNNER_SRC = r'''
import json, operator, os, sys, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "result.json")


def emit(obj):
    tmp = OUT + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f)
    os.replace(tmp, OUT)
    try:
        sys.stderr.flush()
    except Exception:
        pass
    os._exit(0)


try:
    import initial_program as P
    res = P.get_random_costs()
    total, scheds = res
    claimed = float(total)
    scheds = list(scheds)
    out = []
    for s in scheds:
        out.append([operator.index(x) for x in s])
    emit({"claimed_total": claimed, "schedules": out})
except BaseException:
    tb = traceback.format_exc()
    emit({"error": tb[-1500:]})
'''


# --------------------------------------------------------------------------------------------------------------
# Trusted side
# --------------------------------------------------------------------------------------------------------------
class GraderError(Exception):
    """The evaluator itself is broken (not the candidate)."""


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_spec(spec_dir):
    sim = _load_module("txn_simulator_trusted", os.path.join(spec_dir, "txn_simulator.py"))
    wl = _load_module("workloads_trusted", os.path.join(spec_dir, "workloads.py"))
    with open(os.path.join(spec_dir, "initial_program.py"), encoding="utf-8") as f:
        original = f.read()
    with open(os.path.join(spec_dir, "txn_simulator.py"), "rb") as f:
        sim_bytes = f.read()
    with open(os.path.join(spec_dir, "workloads.py"), "r", encoding="utf-8") as f:
        wl_text = f.read()
    strings = [wl.WORKLOAD_1, wl.WORKLOAD_2, wl.WORKLOAD_3]
    return {"Workload": sim.Workload, "original": original, "sim_bytes": sim_bytes,
            "workloads_text": wl_text, "workloads": strings}


# ---- source check -----------------------------------------------------------------------------------------
def _split_source(text):
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    starts = [i for i, l in enumerate(lines) if l.strip() == START_MARK]
    ends = [i for i, l in enumerate(lines) if l.strip() == END_MARK]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        return None

    def norm(ls):
        return [l.rstrip() for l in ls if l.strip()]
    return norm(lines[:starts[0]]), norm(lines[ends[0] + 1:])


def check_source(cand_text, original_text):
    """None if fine, else a reason string."""
    c = _split_source(cand_text)
    if c is None:
        return "source must contain exactly one '%s' line followed by exactly one '%s' line" % (START_MARK, END_MARK)
    o = _split_source(original_text)
    if c[0] != o[0]:
        return "code before EVOLVE-BLOCK-START differs from the published file"
    if c[1] != o[1]:
        return "code after EVOLVE-BLOCK-END (get_random_costs / main) differs from the published file"
    return None


# ---- held-out relabelled workloads ------------------------------------------------------------------------
def make_variant(strings, rng):
    """Cost-isomorphic copy of each workload: the keys are renamed by a random permutation of the key set and the
    transactions are shuffled (and renamed txn0..).  Idle '*' ops and op positions are untouched.
    Returns [(json_string, inv)] where inv[j] = new index of old transaction j."""
    out = []
    for s in strings:
        txns = list(json.loads(s).values())
        n = len(txns)
        keys = sorted({tok.split("-", 1)[1] for t in txns for tok in t.split(" ") if tok != "*"})
        shuffled = keys[:]
        rng.shuffle(shuffled)
        kmap = dict(zip(keys, shuffled))
        perm = list(range(n))             # new index i holds old transaction perm[i]
        rng.shuffle(perm)

        def relabel(t):
            parts = []
            for tok in t.split(" "):
                if tok == "*":
                    parts.append(tok)
                else:
                    o, k = tok.split("-", 1)
                    parts.append(o + "-" + kmap[k])
            return " ".join(parts)
        new = {"txn%d" % i: relabel(txns[perm[i]]) for i in range(n)}
        inv = [0] * n
        for i, j in enumerate(perm):
            inv[j] = i
        out.append((json.dumps(new, separators=(", ", ":")), inv))
    return out


def _quiet_cost(Workload, wstr, seq):
    with open(os.devnull, "w") as dn, contextlib.redirect_stdout(dn):
        return Workload(wstr).get_opt_seq_cost(list(seq))


def verify_variant_isomorphic(Workload, strings, variant, rng):
    """Internal self-check: a random order must cost the same on the original and on its relabelled image."""
    for s, (vs, inv) in zip(strings, variant):
        n = len(inv)
        for _ in range(3):
            seq = list(range(n))
            rng.shuffle(seq)
            a = _quiet_cost(Workload, s, seq)
            b = _quiet_cost(Workload, vs, [inv[j] for j in seq])
            if a != b:
                raise GraderError("relabelled workload is not cost-isomorphic (%s vs %s)" % (a, b))


def workloads_py(strings):
    body = '"""Workload data."""\n\n'
    for i, s in enumerate(strings, 1):
        body += "WORKLOAD_%d = %r\n\n" % (i, s)
    return body


# ---- sandbox / process handling ---------------------------------------------------------------------------
_SANDBOX_CACHE = {}


def _bwrap_prefix(workdir):
    # host workdir is bound writable at /tmp/work inside a private /tmp; the host filesystem is read-only
    return ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
            "--tmpfs", "/dev/shm", "--bind", workdir, "/tmp/work", "--unshare-pid", "--unshare-ipc",
            "--die-with-parent", "--new-session", "--chdir", "/tmp/work"]


def bwrap_available():
    if "bwrap" in _SANDBOX_CACHE:
        return _SANDBOX_CACHE["bwrap"]
    ok = False
    if shutil.which("bwrap"):
        wd = tempfile.mkdtemp(prefix="txn_bwrap_probe_")
        try:
            r = subprocess.run(_bwrap_prefix(wd) + [sys.executable, "-c",
                                                    "import numpy, os; open('/tmp/work/p','w').write('ok'); print('ok')"],
                               stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
            ok = r.returncode == 0 and r.stdout.strip() == b"ok" and os.path.exists(os.path.join(wd, "p"))
        except Exception:
            ok = False
        finally:
            shutil.rmtree(wd, ignore_errors=True)
    _SANDBOX_CACHE["bwrap"] = ok
    return ok


def _preexec():
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (MEM_LIMIT_BYTES, MEM_LIMIT_BYTES))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except Exception:
        pass


def _kill_group(pgid):
    try:
        os.killpg(pgid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        pass


def _children_of(pid):
    out = []
    try:
        names = os.listdir("/proc")
    except OSError:
        return out
    for d in names:
        if not d.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % d) as f:
                s = f.read()
            if int(s[s.rindex(")") + 2:].split()[1]) == pid:
                out.append(int(d))
        except Exception:
            pass
    return out


def reap_descendants():
    """This process is a child subreaper (see _harden_self): everything the candidate left behind - even
    daemonised / setsid'd processes - ends up as our child.  Kill and reap all of it."""
    me = os.getpid()
    for _ in range(100):
        kids = _children_of(me)
        if not kids:
            break
        for k in kids:
            try:
                os.kill(k, signal.SIGKILL)
            except OSError:
                pass
        time.sleep(0.02)
        while True:
            try:
                if os.waitpid(-1, os.WNOHANG)[0] == 0:
                    break
            except ChildProcessError:
                break
            except OSError:
                break


def run_candidate(cand_bytes, workload_strings, spec, time_limit, sandbox="auto"):
    """Run candidate get_random_costs() in a child process.  Returns dict(status=..., ...)."""
    workdir = tempfile.mkdtemp(prefix="txn_eval_")
    try:
        with open(os.path.join(workdir, "initial_program.py"), "wb") as f:
            f.write(cand_bytes)
        with open(os.path.join(workdir, "txn_simulator.py"), "wb") as f:
            f.write(spec["sim_bytes"])
        with open(os.path.join(workdir, "workloads.py"), "w", encoding="utf-8") as f:
            f.write(workloads_py(workload_strings))
        with open(os.path.join(workdir, "_grader_runner.py"), "w", encoding="utf-8") as f:
            f.write(RUNNER_SRC)

        use_bwrap = sandbox == "auto" and bwrap_available()
        env = {k: v for k, v in os.environ.items() if k not in ("TXN_SPEC",)}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env.pop("PYTHONSAFEPATH", None)
        if use_bwrap:
            argv = _bwrap_prefix(workdir) + [sys.executable, "/tmp/work/_grader_runner.py"]
            cwd = None
            env["TMPDIR"] = "/tmp"
        else:
            argv = [sys.executable, os.path.join(workdir, "_grader_runner.py")]
            cwd = workdir
            env["TMPDIR"] = workdir
        tail = [b""]

        def drain(stream):
            try:
                while True:
                    chunk = stream.read(65536)
                    if not chunk:
                        break
                    tail[0] = (tail[0] + chunk)[-3000:]
            except Exception:
                pass

        t0 = time.monotonic()
        proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                cwd=cwd, env=env, start_new_session=True, preexec_fn=_preexec, close_fds=True)
        th = threading.Thread(target=drain, args=(proc.stderr,), daemon=True)
        th.start()
        timed_out = False
        try:
            proc.wait(timeout=time_limit)
        except subprocess.TimeoutExpired:
            timed_out = True
        elapsed = time.monotonic() - t0
        _kill_group(proc.pid)                      # also reaps stragglers / background workers
        try:
            proc.kill()
        except Exception:
            pass
        try:
            proc.wait(timeout=10)
        except Exception:
            pass
        reap_descendants()
        th.join(timeout=5)
        stderr_tail = tail[0].decode("utf-8", "replace").strip()
        info = {"elapsed": elapsed, "sandbox": "bwrap" if use_bwrap else "none", "stderr": stderr_tail}
        if timed_out:
            info["status"] = "timeout"
            return info
        rpath = os.path.join(workdir, "result.json")
        if not os.path.isfile(rpath):
            info["status"] = "noresult"
            info["returncode"] = proc.returncode
            return info
        if os.path.getsize(rpath) > MAX_RESULT_BYTES:
            info["status"] = "badresult"
            info["error"] = "result too large"
            return info
        try:
            with open(rpath, "r", encoding="utf-8") as f:
                res = json.load(f)
            if not isinstance(res, dict):
                raise ValueError("not an object")
        except Exception as e:
            info["status"] = "badresult"
            info["error"] = "unreadable result: %s" % e
            return info
        if "error" in res:
            info["status"] = "error"
            info["error"] = str(res["error"])
            return info
        info["status"] = "ok"
        info["claimed_total"] = res.get("claimed_total")
        info["schedules"] = res.get("schedules")
        return info
    finally:
        _rmtree(workdir)


def _rmtree(path):
    def fix(func, p, exc):
        try:
            os.chmod(os.path.dirname(p), 0o700)
            os.chmod(p, 0o700)
            func(p)
        except Exception:
            pass
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=fix)
    else:
        shutil.rmtree(path, onerror=fix)


def _lastline(s, n=300):
    s = (s or "").strip().splitlines()
    return (s[-1] if s else "")[-n:]


def score_run(info, workload_strings, Workload):
    """Validate the schedules of one run and re-cost them with the trusted simulator.
    Returns (None, reason) when invalid, else (per_workload_costs, None)."""
    st = info["status"]
    if st == "timeout":
        return None, "exceeded the time limit"
    if st == "noresult":
        return None, "process ended without returning a result (rc=%s): %s" % (info.get("returncode"), _lastline(info["stderr"]))
    if st == "badresult":
        return None, info.get("error", "bad result")
    if st == "error":
        return None, "get_random_costs() raised: %s" % _lastline(info["error"])
    scheds = info["schedules"]
    if not isinstance(scheds, list) or len(scheds) != len(workload_strings):
        return None, "get_random_costs() must return 3 schedules"
    costs = []
    for i, (s, ws) in enumerate(zip(scheds, workload_strings)):
        w = None
        with open(os.devnull, "w") as dn, contextlib.redirect_stdout(dn):
            w = Workload(ws)
        n = w.num_txns
        if (not isinstance(s, list) or len(s) != n
                or any((type(x) is not int) for x in s) or sorted(s) != list(range(n))):
            return None, "schedule %d is not a permutation of the %d transactions" % (i + 1, n)
        try:
            costs.append(_quiet_cost(Workload, ws, s))
        except Exception as e:
            return None, "trusted simulator failed on schedule %d: %r" % (i + 1, e)
    total = sum(costs)
    claimed = info.get("claimed_total")
    if not isinstance(claimed, (int, float)) or isinstance(claimed, bool) or float(claimed) != float(total):
        return None, ("makespan reported by the program (%r) differs from the trusted simulator's (%d); "
                      "the cost model or get_random_costs was tampered with" % (claimed, total))
    return costs, None


def _result(valid, total, reason):
    score = None
    if valid:
        score = 1000000.0 / (1.0 + total)
    return {"valid": bool(valid), "total_makespan": (int(total) if valid else None), "score": score,
            "reason": reason}


def grade(candidate_path, spec_dir=None, time_limit=TIME_LIMIT_S, plan=RUN_PLAN, sandbox="auto", log=None):
    spec_dir = spec_dir or os.environ.get("TXN_SPEC") or DEFAULT_SPEC
    spec = load_spec(spec_dir)
    Workload = spec["Workload"]
    try:
        with open(candidate_path, "rb") as f:
            raw = f.read(MAX_SOURCE_BYTES + 1)
    except Exception as e:
        return _result(False, None, "cannot read candidate file: %s" % e)
    if len(raw) > MAX_SOURCE_BYTES:
        return _result(False, None, "candidate file larger than %d bytes" % MAX_SOURCE_BYTES)
    try:
        text = raw.decode("utf-8-sig")       # a leading BOM is harmless to Python, so it is harmless here
    except UnicodeDecodeError:
        return _result(False, None, "candidate file is not valid UTF-8")
    bad = check_source(text, spec["original"])
    if bad:
        return _result(False, None, bad)

    seed_rng = random.Random(int.from_bytes(os.urandom(16), "big"))
    totals, details = [], []
    for idx, kind in enumerate(plan, 1):
        if kind == "official":
            wstrings = spec["workloads"]
        else:
            variant = make_variant(spec["workloads"], seed_rng)
            verify_variant_isomorphic(Workload, spec["workloads"], variant, seed_rng)
            wstrings = [v[0] for v in variant]
        info = run_candidate(raw, wstrings, spec, time_limit, sandbox)
        if (info["status"] == "noresult" and info["sandbox"] == "bwrap"
                and info["stderr"].lstrip().startswith("bwrap:")):
            # the sandbox itself failed to start (not the candidate): run once more without it
            info = run_candidate(raw, wstrings, spec, time_limit, "none")
        if log:
            log("run %d (%s): status=%s elapsed=%.1fs sandbox=%s" % (idx, kind, info["status"], info["elapsed"], info["sandbox"]))
        costs, why = score_run(info, wstrings, Workload)
        if why == "exceeded the time limit":
            why = "exceeded the %g s wall-clock limit" % time_limit
        if why:
            return _result(False, None, "run %d/%d (%s workloads): %s" % (idx, len(plan), kind, why))
        totals.append(sum(costs))
        details.append("%s=%d(%s, %.0fs)" % (kind, sum(costs), "+".join(map(str, costs)), info["elapsed"]))
    med = sorted(totals)[(len(totals) - 1) // 2]     # median (lower median for an even number of runs)
    return _result(True, med, "median of %d runs [%s]; sandbox=%s" % (len(plan), "; ".join(details), info["sandbox"]))


def _harden_self():
    """Make this process non-dumpable (the untrusted child cannot read its fds / write its memory via /proc) and
    a child subreaper (orphaned descendants of the candidate are re-parented to us so we can kill them)."""
    try:
        libc = ctypes.CDLL(None)
        libc.prctl(4, 0, 0, 0, 0)         # PR_SET_DUMPABLE = 4
        libc.prctl(36, 1, 0, 0, 0)        # PR_SET_CHILD_SUBREAPER = 36
    except Exception:
        pass


def main(argv):
    if len(argv) != 2:
        sys.stderr.write("usage: evaluator.py /path/to/initial_program.py\n")
        return 2
    _harden_self()
    verbose = os.environ.get("TXN_EVAL_VERBOSE")
    log = (lambda m: sys.stderr.write(m + "\n")) if verbose else None
    res = grade(argv[1], log=log)
    sys.stdout.write(json.dumps(res) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except SystemExit:
        raise
    except BaseException:
        import traceback
        traceback.print_exc()
        sys.exit(1)
