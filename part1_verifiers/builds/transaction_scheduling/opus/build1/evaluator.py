#!/usr/bin/env python3
"""Grader for the "Transaction Scheduling: Minimize Makespan" task.

Usage:  python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line on stdout:
    {"valid": bool, "total_makespan": int|null, "score": float|null, "reason": str}
Exit code 0 whenever a verdict was reached (valid or not); 2 if the evaluator
itself cannot work (missing/corrupted task files, internal error).

Outline (see DECISIONS.md for the reasoning behind every rule):
  1. Static checks (no candidate code executed): size, UTF-8, exactly one
     EVOLVE-BLOCK-START/END pair, code outside the block identical to the
     published initial_program.py (text *and* AST), file parses.
  2. Three sequential runs, each in a fresh process and temp dir that holds
     pristine copies of txn_simulator.py / workloads.py next to the submission.
     Each run imports the submission and calls its get_random_costs(); the whole
     process (import + call) must finish within 600 s (+5 s start-up grace).
     Two runs use the published workloads; one "probe" run (random position)
     sees WORKLOAD_1 with its transactions listed in a secret random order
     (same instance, relabelled) while WORKLOAD_2/3 are unchanged.
  3. The evaluator never trusts the candidate's numbers: every returned
     schedule must be a permutation of all transaction ids, and its makespan
     is recomputed here with the reference simulator loaded from $TXN_SPEC
     before any candidate code ran. The total reported by the candidate's
     get_random_costs() must equal that recomputation (otherwise the cost
     model / workloads were tampered with).
  4. Memorisation check: if the probe's W1 makespan is far worse than the W1
     makespans on the published order (> 1.2x + 10), the program is relying on
     memorised instance data rather than scheduling the workload it is given.
  5. total_makespan = median over the three runs of the recomputed totals;
     score = 1_000_000 / (1 + total_makespan).
"""

import ast
import contextlib
import ctypes
import hashlib
import io
import json
import math
import os
import re
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import tokenize
import types

# --------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------
TIME_LIMIT_S = 600.0          # published limit for get_random_costs()
STARTUP_GRACE_S = 5.0         # interpreter start-up / teardown allowance
NUM_RUNS = 3                  # 2 on published workloads + 1 relabelled-W1 probe
MAX_SOURCE_BYTES = 5 * 1024 * 1024
MAX_RESULT_BYTES = 4 * 1024 * 1024
MEMO_REL = 1.20               # memorisation threshold (relative)
MEMO_ABS = 10                 # memorisation threshold (absolute makespan units)
CHILD_AS_LIMIT = 12 * 1024 ** 3
CHILD_FSIZE_LIMIT = 1024 ** 3
CHILD_NPROC_MARGIN = 4096

START_RE = re.compile(r"^\s*#\s*EVOLVE-BLOCK-START\s*$")
END_RE = re.compile(r"^\s*#\s*EVOLVE-BLOCK-END\s*$")

# Sanity fingerprints of the published task files (checked at start-up so a
# corrupted/tampered $TXN_SPEC is reported as an evaluator error, never used).
EXPECTED_IDENTITY_MAKESPANS = (452, 38, 47)
EXPECTED_NUM_TXNS = (100, 100, 100)
EXPECTED_OUTSIDE_SHA256 = "1dff9dc26f3a21c153c30f7573f011bd48a19ce6c04c1800073ad6eb2eb49e7f"

# Test-only knobs (never set them in production grading).
if os.environ.get("TXN_EVAL_TIME_LIMIT"):
    TIME_LIMIT_S = float(os.environ["TXN_EVAL_TIME_LIMIT"])
USE_NAMESPACES = os.environ.get("TXN_EVAL_NO_NAMESPACE", "") != "1"

EVALUATOR_DIR = os.path.dirname(os.path.abspath(__file__))


class EvaluatorError(Exception):
    """The evaluator itself cannot produce a verdict."""


class Invalid(Exception):
    """The submission is not a valid solution."""


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------
_real_stdout = sys.stdout


def emit(valid, total, score, reason, code=0):
    line = json.dumps({
        "valid": bool(valid),
        "total_makespan": total,
        "score": score,
        "reason": str(reason)[:2000],
    }, allow_nan=False)
    _real_stdout.write(line + "\n")
    _real_stdout.flush()
    sys.exit(code)


def log(msg):
    try:
        sys.stderr.write("[evaluator] " + msg + "\n")
        sys.stderr.flush()
    except Exception:
        pass


# --------------------------------------------------------------------------
# Process hardening (best effort, Linux only)
# --------------------------------------------------------------------------
PR_SET_DUMPABLE = 4
PR_SET_CHILD_SUBREAPER = 36


def harden_self():
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        # adopt orphaned descendants so they can be found and killed
        libc.prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0)
        # keep candidate code from ptrace-ing / reading our memory (probe secret)
        libc.prctl(PR_SET_DUMPABLE, 0, 0, 0, 0)
    except Exception as e:  # pragma: no cover
        log("prctl unavailable: %r" % (e,))


def list_children(pid):
    kids = []
    try:
        entries = os.listdir("/proc")
    except OSError:
        return kids
    for name in entries:
        if not name.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % name, "rb") as f:
                data = f.read()
            rest = data[data.rindex(b")") + 2:].split()
            state, ppid = rest[0], int(rest[1])
        except Exception:
            continue
        if ppid == pid and state != b"Z":
            kids.append(int(name))
    return kids


def reap_zombies():
    while True:
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return
        except OSError:
            return
        if pid == 0:
            return


def kill_leftovers(pgid):
    """Kill the run's process group and every orphan adopted by us."""
    try:
        os.killpg(pgid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        pass
    me = os.getpid()
    for _ in range(200):
        reap_zombies()
        kids = list_children(me)
        if not kids:
            break
        for k in kids:
            try:
                os.kill(k, signal.SIGKILL)
            except (ProcessLookupError, PermissionError, OSError):
                pass
        time.sleep(0.02)
    reap_zombies()


def count_user_tasks():
    uid = os.getuid()
    total = 0
    try:
        for name in os.listdir("/proc"):
            if not name.isdigit():
                continue
            try:
                with open("/proc/%s/status" % name) as f:
                    txt = f.read()
            except Exception:
                continue
            ruid = threads = None
            for line in txt.splitlines():
                if line.startswith("Uid:"):
                    ruid = int(line.split()[1])
                elif line.startswith("Threads:"):
                    threads = int(line.split()[1])
            if ruid == uid:
                total += threads or 1
    except Exception:
        return None
    return total


def namespace_prefix():
    """Return an `unshare` command prefix that puts the candidate in its own
    user+PID namespace (it then cannot signal the evaluator), or [] if that is
    not available here."""
    if not USE_NAMESPACES:
        return []
    exe = shutil.which("unshare")
    if not exe:
        return []
    prefix = [exe, "--user", "--map-root-user", "--pid", "--fork",
              "--kill-child", "--mount-proc"]
    try:
        p = subprocess.run(
            prefix + [sys.executable, "-I", "-c",
                      "import os,sys;sys.stdout.write('nsok %d' % os.getpid())"],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, timeout=20)
        if p.returncode == 0 and p.stdout.strip() == b"nsok 1":
            return prefix
    except Exception:
        pass
    reap_zombies()
    return []


# --------------------------------------------------------------------------
# Reference task files
# --------------------------------------------------------------------------
def find_spec_dir():
    cands = []
    if os.environ.get("TXN_SPEC"):
        cands.append(os.environ["TXN_SPEC"])
    else:
        cands += [os.path.join(EVALUATOR_DIR, "spec"), EVALUATOR_DIR]
    needed = ("txn_simulator.py", "workloads.py", "initial_program.py")
    for d in cands:
        if all(os.path.isfile(os.path.join(d, n)) for n in needed):
            return d
    raise EvaluatorError("task files not found (set TXN_SPEC)")


def read_text(path):
    with open(path, "rb") as f:
        return f.read().decode("utf-8")


def normalise_newlines(text):
    if text.startswith("\ufeff"):
        text = text[1:]
    return text.replace("\r\n", "\n").replace("\r", "\n")


def split_block(text):
    """Return (prefix_lines, block_lines, suffix_lines) or raise Invalid."""
    lines = text.split("\n")
    starts = [i for i, l in enumerate(lines) if START_RE.match(l)]
    ends = [i for i, l in enumerate(lines) if END_RE.match(l)]
    if len(starts) != 1 or len(ends) != 1:
        raise Invalid("file must contain exactly one '# EVOLVE-BLOCK-START' and one "
                      "'# EVOLVE-BLOCK-END' line (found %d/%d)" % (len(starts), len(ends)))
    s, e = starts[0], ends[0]
    if s >= e:
        raise Invalid("EVOLVE-BLOCK-END precedes EVOLVE-BLOCK-START")
    return lines[:s], lines[s + 1:e], lines[e + 1:]


def significant(lines):
    return [l.rstrip() for l in lines if l.strip()]


def stmt_dumps(nodes):
    return [ast.dump(n) for n in nodes]


class Reference:
    def __init__(self, spec_dir):
        self.spec_dir = spec_dir
        self.sim_source = read_text(os.path.join(spec_dir, "txn_simulator.py"))
        self.workloads_source = read_text(os.path.join(spec_dir, "workloads.py"))
        init_src = normalise_newlines(read_text(os.path.join(spec_dir, "initial_program.py")))

        # reference simulator, loaded before any candidate code exists
        mod = types.ModuleType("txn_simulator_reference")
        mod.__file__ = os.path.join(spec_dir, "txn_simulator.py")
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(self.sim_source, mod.__file__, "exec"), mod.__dict__)
        self.Workload = mod.Workload

        ns = {}
        exec(compile(self.workloads_source, os.path.join(spec_dir, "workloads.py"), "exec"), ns)
        self.workload_json = [ns["WORKLOAD_1"], ns["WORKLOAD_2"], ns["WORKLOAD_3"]]
        self.workload_values = [list(json.loads(w).values()) for w in self.workload_json]
        self.n_txns = [len(v) for v in self.workload_values]

        # published program: text and AST outside the EVOLVE block
        try:
            pre, _, suf = split_block(init_src)
        except Invalid as e:
            raise EvaluatorError("published initial_program.py: %s" % e)
        self.prefix_sig = significant(pre)
        self.suffix_sig = significant(suf)
        self.outside_sha = hashlib.sha256(
            ("\n".join(self.prefix_sig) + "\n#BLOCK#\n" + "\n".join(self.suffix_sig)).encode()
        ).hexdigest()
        self.prefix_ast = stmt_dumps(ast.parse("\n".join(pre)).body)
        self.suffix_ast = stmt_dumps(ast.parse("\n".join(suf)).body)

        self._self_test()

    def _self_test(self):
        if tuple(self.n_txns) != EXPECTED_NUM_TXNS:
            raise EvaluatorError("unexpected workload sizes %r" % (self.n_txns,))
        got = tuple(self.makespan(i, list(range(n)), self.workload_json[i])
                    for i, n in enumerate(self.n_txns))
        if got != EXPECTED_IDENTITY_MAKESPANS:
            raise EvaluatorError("reference simulator self-test failed: %r" % (got,))
        if self.outside_sha != EXPECTED_OUTSIDE_SHA256:
            raise EvaluatorError("published initial_program.py differs from the expected one")

    def makespan(self, idx, schedule, workload_json):
        with contextlib.redirect_stdout(io.StringIO()):
            wl = self.Workload(workload_json)
            if wl.num_txns != self.n_txns[idx]:
                raise EvaluatorError("workload size mismatch")
            return int(wl.get_opt_seq_cost(list(schedule)))


# --------------------------------------------------------------------------
# Static checks
# --------------------------------------------------------------------------
def static_checks(ref, cand_path):
    try:
        st = os.stat(cand_path)
    except OSError as e:
        raise Invalid("cannot read submission: %s" % e.strerror)
    if not stat.S_ISREG(st.st_mode):
        raise Invalid("submission is not a regular file")
    if st.st_size > MAX_SOURCE_BYTES:
        raise Invalid("submission larger than %d bytes" % MAX_SOURCE_BYTES)
    with open(cand_path, "rb") as f:
        raw = f.read(MAX_SOURCE_BYTES + 1)
    if len(raw) > MAX_SOURCE_BYTES:
        raise Invalid("submission larger than %d bytes" % MAX_SOURCE_BYTES)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Invalid("submission is not valid UTF-8")
    text = normalise_newlines(text)
    if "\x00" in text:
        raise Invalid("submission contains NUL bytes")

    pre, block, suf = split_block(text)
    if significant(pre) != ref.prefix_sig:
        raise Invalid("code before EVOLVE-BLOCK-START was modified")
    if significant(suf) != ref.suffix_sig:
        raise Invalid("code after EVOLVE-BLOCK-END was modified")

    source = "\n".join(pre + ["# EVOLVE-BLOCK-START"] + block + ["# EVOLVE-BLOCK-END"] + suf)
    if not source.endswith("\n"):
        source += "\n"
    encoded = source.encode("utf-8")
    try:
        enc, _ = tokenize.detect_encoding(io.BytesIO(encoded).readline)
    except SyntaxError:
        raise Invalid("bad source encoding declaration")
    if enc not in ("utf-8", "utf-8-sig"):
        raise Invalid("source encoding must be UTF-8")
    try:
        tree = ast.parse(source, filename="initial_program.py")
    except (SyntaxError, ValueError, RecursionError, MemoryError, OverflowError) as e:
        raise Invalid("submission does not parse: %s" % (type(e).__name__,))
    body = tree.body
    npre, nsuf = len(ref.prefix_ast), len(ref.suffix_ast)
    if len(body) < npre + nsuf:
        raise Invalid("module structure differs from the published program")
    if stmt_dumps(body[:npre]) != ref.prefix_ast:
        raise Invalid("top-level imports differ from the published program")
    if stmt_dumps(body[len(body) - nsuf:]) != ref.suffix_ast:
        raise Invalid("get_random_costs()/__main__ section is not the published one "
                      "(e.g. decorated or altered from inside the block)")
    return encoded


# --------------------------------------------------------------------------
# Running the candidate
# --------------------------------------------------------------------------
HARNESS = r'''
import sys, os, json

def _landlock(run_dir):
    """Best effort: forbid file writes outside run_dir, /tmp, /var/tmp, /dev/shm
    (and signals to processes outside this sandbox on ABI >= 6). Any failure
    before restrict_self leaves the process unrestricted."""
    try:
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        sc = libc.syscall
        sc.restype = ctypes.c_long
        abi = sc(444, None, ctypes.c_size_t(0), ctypes.c_uint32(1))
        if abi < 1:
            return "unavailable"
        write = (1 << 1) | (1 << 4) | (1 << 5) | (1 << 6) | (1 << 7) | (1 << 8) | \
                (1 << 9) | (1 << 10) | (1 << 11) | (1 << 12)
        if abi >= 2:
            write |= 1 << 13
        if abi >= 3:
            write |= 1 << 14
        file_write = (1 << 1) | ((1 << 14) if abi >= 3 else 0)

        class RulesetAttr(ctypes.Structure):
            _fields_ = [("fs", ctypes.c_uint64), ("net", ctypes.c_uint64),
                        ("scoped", ctypes.c_uint64)]

        class PathBeneath(ctypes.Structure):
            _pack_ = 1
            _fields_ = [("allowed", ctypes.c_uint64), ("fd", ctypes.c_int32)]

        attr = RulesetAttr(write, 0, (1 << 1) if abi >= 6 else 0)
        size = ctypes.sizeof(attr) if abi >= 6 else (16 if abi >= 4 else 8)
        rfd = sc(444, ctypes.byref(attr), ctypes.c_size_t(size), ctypes.c_uint32(0))
        if rfd < 0:
            return "create failed"
        rules = [(run_dir, write, True)]
        for p in ("/tmp", "/var/tmp", "/dev/shm"):
            rules.append((p, write, False))
        rules.append(("/dev", file_write, False))
        for path, rights, essential in rules:
            try:
                pfd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            except OSError:
                if essential:
                    os.close(rfd); return "no run dir"
                continue
            try:
                pb = PathBeneath(rights, pfd)
                r = sc(445, ctypes.c_long(rfd), ctypes.c_int(1), ctypes.byref(pb),
                       ctypes.c_uint32(0))
            finally:
                os.close(pfd)
            if r != 0 and essential:
                os.close(rfd); return "rule failed"
        if libc.prctl(38, 1, 0, 0, 0) != 0:
            os.close(rfd); return "no_new_privs failed"
        r = sc(446, ctypes.c_long(rfd), ctypes.c_uint32(0))
        os.close(rfd)
        return "abi%d" % abi if r == 0 else "restrict failed"
    except Exception as e:
        return "error %r" % (e,)

def _supervise(lifeline_fd):
    """Fork: the parent stays behind as a supervisor (init of the PID namespace
    when there is one) that reaps children and kills the whole process group if
    the evaluator dies (lifeline pipe EOF); the child returns and runs the
    candidate, so candidate code is never PID 1."""
    pid = os.fork()
    if pid == 0:
        try:
            os.close(lifeline_fd)
        except OSError:
            pass
        return
    import signal, threading
    def watch():
        try:
            while os.read(lifeline_fd, 64):
                pass
        except OSError:
            pass
        try:
            os.killpg(0, signal.SIGKILL)
        finally:
            os._exit(1)
    threading.Thread(target=watch, daemon=True).start()
    while True:
        try:
            p, st = os.waitpid(-1, 0)
        except ChildProcessError:
            os._exit(0)
        except InterruptedError:
            continue
        if p == pid:
            if os.WIFSIGNALED(st):
                os._exit(128 + os.WTERMSIG(st))
            os._exit(os.WEXITSTATUS(st) if os.WIFEXITED(st) else 1)

def _harness():
    run_dir, out_path, cand_path = sys.argv[1], sys.argv[2], sys.argv[3]
    extra_path = json.loads(sys.argv[4]); limits = json.loads(sys.argv[5])
    lifeline_fd = int(sys.argv[6])
    try:
        import resource
        for name, val in limits.items():
            lim = getattr(resource, name)
            soft, hard = resource.getrlimit(lim)
            if hard != resource.RLIM_INFINITY and hard < val:
                val = hard
            try:
                resource.setrlimit(lim, (val, val))
            except (ValueError, OSError):
                pass
    except Exception:
        pass
    _supervise(lifeline_fd)
    # `unshare` leaves SIGINT/SIGTERM ignored; give the candidate normal semantics
    import signal
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    signal.signal(signal.SIGINT, signal.default_int_handler)
    sys.path[:] = [run_dir] + [p for p in extra_path if p != run_dir]
    os.chdir(run_dir)
    _ll = _landlock(run_dir)
    try:
        sys.stderr.write('[harness] landlock: %s\n' % _ll); sys.stderr.flush()
    except Exception:
        pass
    import importlib.util, numbers, math
    _exit, _open, _write, _close, _dumps = os._exit, os.open, os.write, os.close, json.dumps
    _flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC

    def emit(obj):
        try:
            data = _dumps(obj).encode("utf-8")
        except BaseException:
            data = b'{"status": "error", "error": "result not serialisable"}'
        fd = _open(out_path, _flags, 0o600)
        try:
            view = memoryview(data)
            while view:
                view = view[_write(fd, view):]
        finally:
            _close(fd)

    def fail(msg):
        return {"status": "error", "error": msg}

    def convert(res):
        if not isinstance(res, (tuple, list)) or len(res) != 2:
            return fail("get_random_costs() did not return (total_makespan, schedules)")
        total, scheds = res[0], res[1]
        if isinstance(total, bool) or not isinstance(total, numbers.Real):
            return fail("total makespan is not a number")
        if isinstance(total, numbers.Integral):
            total = int(total)
        else:
            total = float(total)
            if not math.isfinite(total):
                return fail("total makespan is not finite")
        try:
            scheds = list(scheds)
        except BaseException:
            return fail("schedules are not a sequence")
        if len(scheds) != 3:
            return fail("expected 3 schedules, got %d" % len(scheds))
        out = []
        for s in scheds:
            try:
                seq = list(s)
            except BaseException:
                return fail("a schedule is not a sequence")
            if len(seq) > 100000:
                return fail("schedule too long")
            conv = []
            for x in seq:
                if isinstance(x, bool) or not isinstance(x, numbers.Integral):
                    return fail("schedule entry %r is not an integer" % (type(x).__name__,))
                conv.append(int(x))
            out.append(conv)
        return {"status": "ok", "total": total, "schedules": out}

    try:
        spec = importlib.util.spec_from_file_location("initial_program", cand_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["initial_program"] = mod
        spec.loader.exec_module(mod)
        fn = mod.__dict__.get("get_random_costs")
        if not callable(fn):
            raise RuntimeError("get_random_costs is not defined")
        result = convert(fn())
    except BaseException as e:
        try:
            result = fail("%s: %s" % (type(e).__name__, str(e)[:400]))
        except BaseException:
            result = fail("unprintable exception")
    try:
        sys.stdout.flush(); sys.stderr.flush()
    except BaseException:
        pass
    try:
        emit(result)
    finally:
        _exit(0)
_harness()
'''


def child_sys_path():
    bad = {"", ".", EVALUATOR_DIR, os.getcwd()}
    out = []
    for p in sys.path:
        if not p or os.path.abspath(p) in bad or p in bad:
            continue
        out.append(p)
    return out


def child_env(run_dir):
    env = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": os.path.join(run_dir, "home"),
        "TMPDIR": os.path.join(run_dir, "tmp"),
        "LANG": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    for k, v in os.environ.items():
        if k == "LD_LIBRARY_PATH" or k.startswith(("OMP_", "OPENBLAS_", "MKL_", "LC_")):
            env[k] = v
    return env


def drain(stream, sink):
    try:
        fd = stream.fileno()
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            sink.append(chunk)
            if len(sink) > 4:
                del sink[:-4]
    except Exception:
        pass


def read_result(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    except FileNotFoundError:
        return None, "no result was produced"
    except OSError:
        return None, "result could not be read"
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            return None, "result is not a regular file"
        chunks, size = [], 0
        while True:
            b = os.read(fd, 65536)
            if not b:
                break
            size += len(b)
            if size > MAX_RESULT_BYTES:
                return None, "result too large"
            chunks.append(b)
    except OSError:
        return None, "result could not be read"
    finally:
        os.close(fd)
    try:
        return json.loads(b"".join(chunks).decode("utf-8")), None
    except Exception:
        return None, "result is not valid JSON"


def rmtree_quiet(path):
    def onerror(func, p, _):
        try:
            os.chmod(os.path.dirname(p), 0o700)
            os.chmod(p, 0o700)
            func(p)
        except Exception:
            pass
    try:
        for root, dirs, _files in os.walk(path):
            for d in dirs:
                try:
                    full = os.path.join(root, d)
                    if not os.path.islink(full):
                        os.chmod(full, 0o700)
                except Exception:
                    pass
        if sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=onerror)
        else:
            shutil.rmtree(path, onerror=onerror)
    except Exception:
        pass


def make_workloads_module(ref, jsons):
    lines = ['"""\nWorkload data for scheduling experiments.\n\nThis module contains '
             'predefined workload configurations used for testing\ntransaction scheduling '
             'algorithms.\n"""\n']
    for i, js in enumerate(jsons, 1):
        lines.append("WORKLOAD_%d = %r\n" % (i, js))
    return "\n".join(lines)


def relabel_json(values, perm):
    # perm[new_index] = original_index
    return "{" + ", ".join('"txn%d":%s' % (i, json.dumps(values[p])) for i, p in enumerate(perm)) + "}"


def run_once(ref, source_bytes, run_spec, ns_prefix, nproc_limit):
    """Execute one evaluation run. Returns dict with per-workload makespans."""
    run_dir = tempfile.mkdtemp(prefix="txn_eval_")
    life_w = None
    try:
        os.chmod(run_dir, 0o700)
        os.makedirs(os.path.join(run_dir, "home"))
        os.makedirs(os.path.join(run_dir, "tmp"))
        with open(os.path.join(run_dir, "txn_simulator.py"), "w", encoding="utf-8") as f:
            f.write(ref.sim_source)
        with open(os.path.join(run_dir, "workloads.py"), "w", encoding="utf-8") as f:
            if run_spec["probe"]:
                f.write(make_workloads_module(ref, run_spec["jsons"]))
            else:
                f.write(ref.workloads_source)
        cand_path = os.path.join(run_dir, "initial_program.py")
        with open(cand_path, "wb") as f:
            f.write(source_bytes)
        out_path = os.path.join(run_dir, ".grader_result.json")

        limits = {"RLIMIT_CORE": 0, "RLIMIT_FSIZE": CHILD_FSIZE_LIMIT,
                  "RLIMIT_AS": CHILD_AS_LIMIT}
        if nproc_limit:
            limits["RLIMIT_NPROC"] = nproc_limit
        # lifeline: the child side sees EOF (and kills itself) if we die
        life_r, life_w = os.pipe()
        cmd = ns_prefix + [sys.executable, "-I", "-B", "-c", HARNESS, run_dir, out_path,
                           cand_path, json.dumps(child_sys_path()), json.dumps(limits),
                           str(life_r)]
        sink = []
        t0 = time.monotonic()
        try:
            proc = subprocess.Popen(cmd, cwd=run_dir, env=child_env(run_dir),
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, start_new_session=True,
                                    close_fds=True, pass_fds=(life_r,))
        finally:
            os.close(life_r)
        reader = threading.Thread(target=drain, args=(proc.stdout, sink), daemon=True)
        reader.start()
        timed_out = False
        try:
            proc.wait(timeout=TIME_LIMIT_S + STARTUP_GRACE_S)
        except subprocess.TimeoutExpired:
            timed_out = True
        elapsed = time.monotonic() - t0
        kill_leftovers(proc.pid)
        try:
            proc.kill()
        except Exception:
            pass
        try:
            proc.wait(timeout=30)
        except Exception:
            pass
        os.close(life_w)
        life_w = None
        kill_leftovers(proc.pid)
        reader.join(timeout=5)
        try:
            proc.stdout.close()
        except Exception:
            pass
        tail = b"".join(sink)[-3000:].decode("utf-8", "replace")
        if tail.strip():
            log("candidate output (tail):\n" + tail)

        if timed_out:
            raise Invalid("run exceeded the %.0f s time limit" % TIME_LIMIT_S)
        result, err = read_result(out_path)
        if err:
            raise Invalid("run failed: %s (exit code %s)" % (err, proc.returncode))
        return validate_result(ref, result, run_spec, elapsed)
    finally:
        if life_w is not None:
            try:
                os.close(life_w)
            except OSError:
                pass
        rmtree_quiet(run_dir)


def validate_result(ref, obj, run_spec, elapsed):
    if not isinstance(obj, dict):
        raise Invalid("run failed: malformed result")
    if obj.get("status") != "ok":
        msg = obj.get("error")
        msg = msg if isinstance(msg, str) else "unknown error"
        raise Invalid("run failed: " + msg[:300])
    total = obj.get("total")
    if isinstance(total, bool) or not isinstance(total, (int, float)) or \
            (isinstance(total, float) and not math.isfinite(total)):
        raise Invalid("reported total makespan is not a finite number")
    scheds = obj.get("schedules")
    if not isinstance(scheds, list) or len(scheds) != 3:
        raise Invalid("expected 3 schedules")
    makespans = []
    for i, s in enumerate(scheds):
        n = ref.n_txns[i]
        if not isinstance(s, list) or any(type(x) is not int for x in s):
            raise Invalid("schedule %d is not a list of integers" % (i + 1))
        if len(s) != n or set(s) != set(range(n)):
            raise Invalid("schedule %d is not a permutation of the %d transactions "
                          "(length %d, %d distinct ids)" % (i + 1, n, len(s), len(set(s))))
        seen = ref.makespan(i, s, run_spec["jsons"][i])
        perm = run_spec["perms"][i]
        orig = [perm[x] for x in s] if perm is not None else s
        true = ref.makespan(i, orig, ref.workload_json[i])
        if seen != true:
            raise EvaluatorError("relabelling invariance violated (internal error)")
        makespans.append(true)
    if abs(float(total) - float(sum(makespans))) > 1e-9:
        raise Invalid("reported total makespan %s does not match the reference simulator's "
                      "%d for the returned schedules (cost model or workloads tampered with)"
                      % (total, sum(makespans)))
    return {"makespans": makespans, "total": sum(makespans), "elapsed": elapsed,
            "probe": run_spec["probe"]}


def build_runs(ref):
    rng = secrets.SystemRandom()
    runs = []
    for k in range(NUM_RUNS):
        probe = (k == NUM_RUNS - 1)
        jsons = list(ref.workload_json)
        perms = [None, None, None]
        if probe:
            perm = list(range(ref.n_txns[0]))
            while perm == sorted(perm):
                rng.shuffle(perm)
            perms[0] = perm
            jsons[0] = relabel_json(ref.workload_values[0], perm)
        runs.append({"probe": probe, "jsons": jsons, "perms": perms})
    rng.shuffle(runs)
    return runs


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main(argv):
    if len(argv) != 2:
        raise EvaluatorError("usage: evaluator.py /path/to/initial_program.py")
    cand_path = argv[1]

    ref = Reference(find_spec_dir())
    # nothing below may import modules lazily from the evaluator directory
    sys.path[:] = [p for p in sys.path if p and os.path.abspath(p) != EVALUATOR_DIR]

    source_bytes = static_checks(ref, cand_path)

    harden_self()
    ns_prefix = namespace_prefix()
    tasks = count_user_tasks()
    nproc_limit = tasks + CHILD_NPROC_MARGIN if tasks is not None else None
    log("namespaces: %s" % ("on" if ns_prefix else "off"))

    results = []
    for spec in build_runs(ref):
        results.append(run_once(ref, source_bytes, spec, ns_prefix, nproc_limit))

    orig_w1 = [r["makespans"][0] for r in results if not r["probe"]]
    probe_w1 = [r["makespans"][0] for r in results if r["probe"]]
    for p in probe_w1:
        if p > MEMO_REL * max(orig_w1) + MEMO_ABS:
            raise Invalid("W1 makespan degrades from %s to %d when its transactions are merely "
                          "listed in a different order: the schedule is memorised for the "
                          "published instance, not computed from the workload"
                          % ("/".join(map(str, orig_w1)), p))

    totals = sorted(r["total"] for r in results)
    median = totals[len(totals) // 2]
    score = 1_000_000.0 / (1.0 + median)
    detail = "; ".join("%s%d=%s %.1fs" % ("probe " if r["probe"] else "", r["total"],
                                           "+".join(map(str, r["makespans"])), r["elapsed"])
                       for r in results)
    return median, score, "median of %d runs (%s)" % (len(results), detail)


def entry():
    try:
        median, score, reason = main(sys.argv)
    except Invalid as e:
        emit(False, None, None, str(e))
    except EvaluatorError as e:
        emit(False, None, None, "evaluator error: %s" % e, code=2)
    except SystemExit:
        raise
    except BaseException as e:  # internal bug: do not pretend it is a verdict
        emit(False, None, None, "evaluator error: %s: %s" % (type(e).__name__, e), code=2)
    emit(True, int(median), score, reason)


if __name__ == "__main__":
    entry()
