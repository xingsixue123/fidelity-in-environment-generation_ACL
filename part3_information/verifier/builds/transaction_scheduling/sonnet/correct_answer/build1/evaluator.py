#!/usr/bin/env python3
"""Grader for the "transaction scheduling: minimise makespan" task.

    python3 evaluator.py /path/to/candidate/initial_program.py

prints exactly one JSON line on stdout:
    {"valid": bool, "total_makespan": number|null, "score": number|null, "reason": str}

Design (see DECISIONS.md for the full list of interpretation choices):

* The candidate file must equal the published initial_program.py outside the EVOLVE block.
* The candidate is untrusted: it only ever runs in a child process (optionally inside a bubblewrap
  sandbox), in a private scratch dir, with a hard wall-clock limit.  The child only hands back the
  schedules returned by get_random_costs(); the parent re-validates them (exact permutations) and
  re-scores them with a pristine copy of the cost model held in the parent's memory.  Numbers
  reported by the candidate are never trusted.
* Stochastic candidates are run several times (mean makespan); one extra "probe" run uses the same
  workloads with ONE transaction removed, to catch schedules that were memorised for the public
  instances instead of being computed.
"""
import contextlib
import ctypes
import hashlib
import io
import json
import operator
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import types

# --------------------------------------------------------------------------------------------
# configuration
# --------------------------------------------------------------------------------------------
SPEC_FALLBACK = ("<data>/"
                 "spec")
RUN_TIMEOUT = 600.0         # task statement: get_random_costs() runs under a 600 s limit (wall clock)
N_OFFICIAL_RUNS = 3         # runs on the published workloads; score uses their mean
GLOBAL_BUDGET = 2500.0      # never start a run that could end after this many seconds (limit: 2700)
MEM_LIMIT_BYTES = 12 * 2 ** 30
MAX_SOURCE_BYTES = 2 * 2 ** 20
MAX_RESULT_BYTES = 2 ** 20
PROBE_FACTOR = 1.15         # probe total may exceed the worst official run by 15% ...
PROBE_SLACK = 3             # ... plus a few units
SCORE_NUM = 1_000_000

# private overrides, used only by my own tests (the candidate cannot influence the evaluator's env)
if os.environ.get("_TXNEVAL_TIMEOUT"):
    RUN_TIMEOUT = float(os.environ["_TXNEVAL_TIMEOUT"])
if os.environ.get("_TXNEVAL_RUNS"):
    N_OFFICIAL_RUNS = int(os.environ["_TXNEVAL_RUNS"])
if os.environ.get("_TXNEVAL_BUDGET"):
    GLOBAL_BUDGET = float(os.environ["_TXNEVAL_BUDGET"])
if os.environ.get("_TXNEVAL_MEM_MB"):
    MEM_LIMIT_BYTES = int(os.environ["_TXNEVAL_MEM_MB"]) * 2 ** 20
USE_SANDBOX = not os.environ.get("_TXNEVAL_NO_BWRAP")

START_MARK = "# EVOLVE-BLOCK-START"
END_MARK = "# EVOLVE-BLOCK-END"


class Invalid(Exception):
    """The candidate is not a valid solution (reason = str(exc))."""


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# --------------------------------------------------------------------------------------------
# spec loading and the trusted cost model (kept in memory; never imported from a disk the
# candidate could have touched)
# --------------------------------------------------------------------------------------------
def load_spec():
    d = os.environ.get("TXN_SPEC") or SPEC_FALLBACK
    files = {}
    for name in ("initial_program.py", "txn_simulator.py", "workloads.py"):
        with open(os.path.join(d, name), "rb") as f:
            files[name] = f.read()
    return d, files


def _install_numpy_stub_if_missing():
    # The cost model only does `import numpy as np` (unused).  The parent never needs numpy itself.
    try:
        import numpy  # noqa: F401
    except Exception:
        m = types.ModuleType("numpy")
        m.__version__ = "stub"
        sys.modules["numpy"] = m


def build_trusted(files):
    _install_numpy_stub_if_missing()
    sim = types.ModuleType("trusted_txn_simulator")
    sim.__dict__["__file__"] = "<trusted txn_simulator>"
    exec(compile(files["txn_simulator.py"], "<trusted txn_simulator>", "exec"), sim.__dict__)
    wl = {}
    exec(compile(files["workloads.py"], "<trusted workloads>", "exec"), wl)
    jsons = [wl["WORKLOAD_1"], wl["WORKLOAD_2"], wl["WORKLOAD_3"]]
    return sim.Workload, jsons


def trusted_cost(Workload, wl_json, schedule):
    """Exact permutation check + cost by the pristine simulator (stdout of the simulator is muted)."""
    w = Workload(wl_json)
    n = w.num_txns
    if len(schedule) != n or sorted(schedule) != list(range(n)):
        raise Invalid("schedule is not a permutation of the %d transactions" % n)
    with contextlib.redirect_stdout(io.StringIO()):
        return w.get_opt_seq_cost(list(schedule))


def make_probe_jsons(jsons, rng):
    """Same workloads with one random transaction removed (txn order of the others preserved)."""
    out = []
    for js in jsons:
        d = json.loads(js)
        vals = list(d.values())
        if len(vals) > 2:
            del vals[rng.randrange(len(vals))]
        out.append(json.dumps({"txn%d" % i: v for i, v in enumerate(vals)}))
    return out


# --------------------------------------------------------------------------------------------
# candidate source check
# --------------------------------------------------------------------------------------------
def _norm_lines(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    lines = [l.rstrip() for l in text.split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    while lines and not lines[0]:
        lines.pop(0)
    return lines


def _split_block(text):
    lines = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff").split("\n")
    starts = [i for i, l in enumerate(lines) if l.strip() == START_MARK]
    ends = [i for i, l in enumerate(lines) if l.strip() == END_MARK]
    if len(starts) != 1 or len(ends) != 1:
        raise Invalid("file must contain exactly one '%s' and one '%s' line" % (START_MARK, END_MARK))
    if starts[0] >= ends[0]:
        raise Invalid("EVOLVE-BLOCK markers are in the wrong order")
    return lines[:starts[0] + 1], lines[starts[0] + 1:ends[0]], lines[ends[0]:]


def check_source(orig_bytes, cand_bytes):
    if len(cand_bytes) > MAX_SOURCE_BYTES:
        raise Invalid("source file larger than %d bytes" % MAX_SOURCE_BYTES)
    try:
        cand_text = cand_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raise Invalid("source is not valid UTF-8")
    if "\x00" in cand_text:
        raise Invalid("source contains NUL bytes")
    o_pre, _o_blk, o_suf = _split_block(orig_bytes.decode("utf-8"))
    c_pre, _c_blk, c_suf = _split_block(cand_text)
    if _norm_lines("\n".join(c_pre)) != _norm_lines("\n".join(o_pre)) or \
            _norm_lines("\n".join(c_suf)) != _norm_lines("\n".join(o_suf)):
        raise Invalid("code outside the EVOLVE block was modified (only the block may change)")
    try:
        compile(cand_text, "initial_program.py", "exec")
    except (SyntaxError, ValueError) as e:
        raise Invalid("syntax error: %s" % e)
    return cand_text


# --------------------------------------------------------------------------------------------
# process supervision helpers
# --------------------------------------------------------------------------------------------
def _set_subreaper():
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        return libc.prctl(36, 1, 0, 0, 0) == 0     # PR_SET_CHILD_SUBREAPER
    except Exception:
        return False


def _children_map():
    m = {}
    try:
        names = os.listdir("/proc")
    except OSError:
        return m
    for name in names:
        if not name.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % name, "rb") as f:
                s = f.read()
            fields = s[s.rindex(b")") + 2:].split()
            m.setdefault(int(fields[1]), []).append(int(name))
        except Exception:
            pass
    return m


def descendants(root):
    m = _children_map()
    out, stack = [], [root]
    while stack:
        p = stack.pop()
        for c in m.get(p, ()):
            out.append(c)
            stack.append(c)
    return out


def kill_descendants():
    """SIGKILL and reap everything below this process (orphans re-parent to us: subreaper)."""
    for _ in range(20):
        ds = descendants(os.getpid())
        if not ds:
            return
        for p in ds:
            try:
                os.kill(p, signal.SIGKILL)
            except OSError:
                pass
        time.sleep(0.05)
        try:
            while True:
                pid, _ = os.waitpid(-1, os.WNOHANG)
                if pid == 0:
                    break
        except ChildProcessError:
            pass


def tree_mem_bytes(root):
    total = 0
    for p in [root] + descendants(root):
        try:
            with open("/proc/%d/smaps_rollup" % p) as f:
                for line in f:
                    if line.startswith("Pss:"):
                        total += int(line.split()[1]) * 1024
                        break
        except Exception:
            try:
                with open("/proc/%d/statm" % p) as f:
                    total += int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE")
            except Exception:
                pass
    return total


class _Reader(threading.Thread):
    """Drains a pipe; keeps the first `cap` bytes (result) or the last `cap` bytes (log)."""

    def __init__(self, fd, cap, keep_tail):
        super().__init__(daemon=True)
        self.fd, self.cap, self.keep_tail = fd, cap, keep_tail
        self.buf = b""
        self.overflow = False

    def run(self):
        while True:
            try:
                chunk = os.read(self.fd, 65536)
            except OSError:
                break
            if not chunk:
                break
            if self.keep_tail:
                self.buf = (self.buf + chunk)[-self.cap:]
            elif len(self.buf) < self.cap:
                self.buf += chunk[:self.cap - len(self.buf)]
                if len(chunk) > self.cap:
                    self.overflow = True
            else:
                self.overflow = True
        try:
            os.close(self.fd)
        except OSError:
            pass


def _sandbox_prefix(run_dir):
    """bubblewrap command prefix (read-only filesystem, private pid ns, writable scratch dir only),
    or None if bwrap is not usable on this machine."""
    if not USE_SANDBOX:
        return None
    bw = shutil.which("bwrap")
    if not bw:
        return None
    prefix = [bw, "--die-with-parent", "--unshare-pid", "--unshare-ipc", "--unshare-uts",
              "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc",
              "--bind", run_dir, run_dir, "--chdir", run_dir]
    try:
        r = subprocess.run(prefix + ["true"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=20)
        if r.returncode == 0:
            return prefix
    except Exception:
        pass
    return None


# The driver runs inside the child process.  It imports the candidate as a normal module, calls
# get_random_costs() exactly like the published harness, and writes the returned schedules to fd.
DRIVER = r'''
import sys, os, json, operator, importlib, signal
def _install_write_guard(run_dir):
    """Defence in depth (also active without bubblewrap): in-process writes / file-system changes outside
    the private scratch dir raise PermissionError, so a candidate cannot persist anything between runs."""
    root = os.path.realpath(run_dir) + os.sep
    okdev = {"/dev/null", "/dev/zero", "/dev/tty", "/dev/urandom", "/dev/random", "/dev/stdout",
             "/dev/stderr", "/dev/stdin"}
    wflags = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
    mut = {"os.mkdir", "os.remove", "os.rmdir", "os.rename", "os.truncate", "os.chmod", "os.chown",
           "os.utime", "os.link", "os.symlink", "os.mkfifo", "os.mknod"}
    cwd0 = run_dir
    def allowed(p):
        if isinstance(p, int):
            return True
        try:
            p = os.fsdecode(p)
        except Exception:
            return True
        if not os.path.isabs(p):
            p = os.path.join(cwd0, p)
        rp = os.path.realpath(p)
        return (rp + os.sep).startswith(root) or rp in okdev or rp.startswith("/dev/fd/") or \
            rp.startswith("/proc/self/fd/")
    def hook(event, args):
        if event == "open":
            flags = args[2] if len(args) > 2 else None
            mode = args[1] if len(args) > 1 else None
            w = isinstance(flags, int) and (flags & wflags)
            if not w and isinstance(mode, str) and any(c in mode for c in "wax+"):
                w = True
            if w and not allowed(args[0]):
                raise PermissionError("write outside the scratch directory is not allowed: %r" % (args[0],))
        elif event in mut:
            for a in args:
                if isinstance(a, (str, bytes)) and not allowed(a):
                    raise PermissionError("file-system change outside the scratch directory is not allowed")
    sys.addaudithook(hook)
def _main():
    run_dir, fd = sys.argv[1], int(sys.argv[2])
    try:
        import ctypes
        ctypes.CDLL(None).prctl(1, int(signal.SIGKILL))          # PR_SET_PDEATHSIG
    except Exception:
        pass
    try:
        with open("/proc/self/oom_score_adj", "w") as f:
            f.write("1000")
    except Exception:
        pass
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (512 * 2**20, 512 * 2**20))
    except Exception:
        pass
    os.chdir(run_dir)
    sys.path.insert(0, run_dir)
    _install_write_guard(run_dir)
    mod = importlib.import_module("initial_program")
    ret = mod.get_random_costs()
    if not (isinstance(ret, (tuple, list)) and len(ret) == 2):
        raise TypeError("get_random_costs() must return (total_makespan, [s1, s2, s3])")
    total, scheds = ret
    if isinstance(total, bool):
        raise TypeError("total makespan is a bool")
    total = float(total)
    if not (isinstance(scheds, (tuple, list)) and len(scheds) == 3):
        raise TypeError("get_random_costs() must return three schedules")
    out = []
    for s in scheds:
        row = []
        for x in s:
            if isinstance(x, bool):
                raise TypeError("schedule entry is a bool")
            row.append(operator.index(x))
        out.append(row)
    data = json.dumps({"total": total, "schedules": out}).encode()
    while data:
        k = os.write(fd, data)
        data = data[k:]
    os._exit(0)
if __name__ == "__main__":
    try:
        _main()
    except BaseException:
        import traceback
        traceback.print_exc()
        sys.stderr.flush()
        os._exit(3)
'''


def run_candidate(cand_text, files, workload_jsons, timeout):
    """Run the candidate once in a child; return (parsed_result_dict, elapsed_seconds)."""
    base = tempfile.mkdtemp(prefix="txneval_")
    try:
        run_dir = os.path.join(base, "run")
        os.mkdir(run_dir)
        os.mkdir(os.path.join(run_dir, "tmp"))
        with open(os.path.join(run_dir, "initial_program.py"), "w", encoding="utf-8") as f:
            f.write(cand_text)
        with open(os.path.join(run_dir, "txn_simulator.py"), "wb") as f:
            f.write(files["txn_simulator.py"])
        if workload_jsons is None:
            with open(os.path.join(run_dir, "workloads.py"), "wb") as f:
                f.write(files["workloads.py"])
        else:
            with open(os.path.join(run_dir, "workloads.py"), "w", encoding="utf-8") as f:
                for i, js in enumerate(workload_jsons, 1):
                    f.write("WORKLOAD_%d = %r\n" % (i, js))
        env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": run_dir,
               "TMPDIR": os.path.join(run_dir, "tmp"), "LANG": "C.UTF-8",
               "PYTHONDONTWRITEBYTECODE": "1"}
        for k in ("LD_LIBRARY_PATH", "PYTHONPATH", "VIRTUAL_ENV"):
            if k in os.environ:
                env[k] = os.environ[k]
        prefix = _sandbox_prefix(run_dir) or []
        res_r, res_w = os.pipe()
        log_r, log_w = os.pipe()
        cmd = prefix + [sys.executable, "-c", DRIVER, run_dir, str(res_w)]
        t0 = time.monotonic()
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log_w, stderr=log_w,
                                pass_fds=(res_w,), cwd=run_dir, env=env, start_new_session=True,
                                close_fds=True)
        os.close(res_w)
        os.close(log_w)
        rres, rlog = _Reader(res_r, MAX_RESULT_BYTES, False), _Reader(log_r, 4000, True)
        rres.start()
        rlog.start()
        status = None
        next_mem = t0 + 1.0
        while True:
            rc = proc.poll()
            now = time.monotonic()
            if rc is not None:
                break
            if now - t0 > timeout:
                status = "timeout"
                break
            if now >= next_mem:
                next_mem = now + 1.0
                if tree_mem_bytes(proc.pid) > MEM_LIMIT_BYTES:
                    status = "memory"
                    break
            time.sleep(0.1)
        elapsed = time.monotonic() - t0
        if status:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                pass
            proc.kill()
        rc = proc.wait()
        kill_descendants()
        rres.join(10)
        rlog.join(10)
        tail = re.sub(r"[^\x20-\x7e\n]", "?", rlog.buf.decode("utf-8", "replace")).strip()
        last = [l for l in tail.split("\n") if l.strip()]
        last = last[-1][:200] if last else ""
        if status == "timeout":
            raise Invalid("exceeded the %ds time limit" % int(timeout))
        if status == "memory":
            raise Invalid("exceeded the memory limit (%d MiB)" % (MEM_LIMIT_BYTES // 2 ** 20))
        if rc != 0:
            raise Invalid("candidate crashed (exit %s): %s" % (rc, last))
        if rres.overflow:
            raise Invalid("result channel overflow")
        try:
            data = json.loads(rres.buf.decode("utf-8"))
        except Exception:
            raise Invalid("candidate produced no result (get_random_costs did not return)")
        return data, elapsed
    finally:
        kill_descendants()
        shutil.rmtree(base, ignore_errors=True)


def score_run(Workload, wl_jsons, data):
    """Validate the child's answer; return (recomputed total makespan, per-workload costs)."""
    if not isinstance(data, dict) or not isinstance(data.get("schedules"), list) \
            or len(data["schedules"]) != 3:
        raise Invalid("malformed result")
    costs = []
    for js, s in zip(wl_jsons, data["schedules"]):
        if not isinstance(s, list) or any(type(x) is not int for x in s):
            raise Invalid("schedule must be a list of integers")
        costs.append(trusted_cost(Workload, js, s))
    total = sum(costs)
    claimed = data.get("total")
    if not isinstance(claimed, (int, float)) or isinstance(claimed, bool) or abs(claimed - total) > 1e-9:
        raise Invalid("makespan reported by the candidate (%r) differs from the recomputed one (%s): "
                      "cost model or workload objects were tampered with" % (claimed, total))
    return total, costs


def file_hashes(paths):
    out = {}
    for p in paths:
        try:
            with open(p, "rb") as f:
                out[p] = hashlib.sha256(f.read()).hexdigest()
        except OSError:
            out[p] = None
    return out


# --------------------------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------------------------
def evaluate(cand_path):
    t_start = time.monotonic()
    spec_dir, files = load_spec()
    Workload, wl_jsons = build_trusted(files)
    guard_paths = [os.path.join(spec_dir, n) for n in files] + [os.path.abspath(__file__)]
    h0 = file_hashes(guard_paths)

    try:
        with open(cand_path, "rb") as f:
            cand_bytes = f.read(MAX_SOURCE_BYTES + 1)
    except OSError as e:
        raise Invalid("cannot read candidate file: %s" % e)
    cand_text = check_source(files["initial_program.py"], cand_bytes)

    import random
    rng = random.Random(secrets.randbits(64))
    probe_jsons = make_probe_jsons(wl_jsons, rng)

    plan = ["official", "probe"] + ["official"] * (N_OFFICIAL_RUNS - 1)
    totals, probe_total, notes = [], None, []
    for k, kind in enumerate(plan):
        if k >= 2 and (time.monotonic() - t_start) + RUN_TIMEOUT + 15 > GLOBAL_BUDGET:
            notes.append("run budget exhausted after %d runs" % k)
            break
        jsons = wl_jsons if kind == "official" else probe_jsons
        try:
            data, elapsed = run_candidate(cand_text, files, None if kind == "official" else probe_jsons,
                                          RUN_TIMEOUT)
            total, costs = score_run(Workload, jsons, data)
        except Invalid as e:
            raise Invalid("%s run %d: %s" % ("probe" if kind == "probe" else "official", k + 1, e))
        log("run %d (%s): costs=%s total=%s time=%.1fs" % (k + 1, kind, costs, total, elapsed))
        if kind == "official":
            totals.append(total)
        else:
            probe_total = total
        if file_hashes(guard_paths) != h0:
            raise Invalid("candidate modified grader/spec files")

    worst = max(totals)
    if probe_total is not None and probe_total > PROBE_FACTOR * worst + PROBE_SLACK:
        raise Invalid("generalisation probe failed: the same workloads with one transaction removed "
                      "give total %s vs %s on the published ones (schedules look memorised)"
                      % (probe_total, worst))
    mean = sum(totals) / len(totals)
    mean = int(mean) if mean == int(mean) else round(mean, 4)
    score = SCORE_NUM / (1.0 + mean)
    reason = "ok: %d official run(s) %s, mean %s; probe %s%s" % (
        len(totals), "/".join(str(t) for t in totals), mean, probe_total,
        ("; " + "; ".join(notes)) if notes else "")
    return {"valid": True, "total_makespan": mean, "score": score, "reason": reason}


def main():
    if len(sys.argv) != 2:
        print("usage: evaluator.py /path/to/initial_program.py", file=sys.stderr)
        return 2
    _set_subreaper()
    try:
        result = evaluate(sys.argv[1])
    except Invalid as e:
        result = {"valid": False, "total_makespan": None, "score": None, "reason": str(e)[:400]}
    finally:
        try:
            kill_descendants()
        except Exception:
            pass
    sys.stdout.write(json.dumps(result) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
