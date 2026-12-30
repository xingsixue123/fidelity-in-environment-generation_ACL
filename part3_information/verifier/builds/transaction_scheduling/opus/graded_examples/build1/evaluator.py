#!/usr/bin/env python3
"""Grader for the "Transaction Scheduling: Minimize Makespan" task.

Usage:  python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line on stdout:
  {"valid": bool, "total_makespan": number|null, "score": number|null, "reason": str}
Exit code 0 whether or not the submission is valid; non-zero only if the evaluator itself breaks.

The original task files are read (never written) from the directory named by $TXN_SPEC.
See DECISIONS.md for every interpretation choice made here.
"""

import os

# The evaluator imports the reference simulator, which imports numpy: keep numpy's thread pools at
# one thread *in this process* so that forking the sandboxed child is safe. (The child gets its own
# minimal environment, so candidates still see every core.)
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"

import ast
import contextlib
import io
import json
import re
import resource
import secrets
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True  # never drop __pycache__ next to the (read-only) spec files

# --------------------------------------------------------------------------------------------
# Constants (see DECISIONS.md)
# --------------------------------------------------------------------------------------------
RUN_LIMIT_S = 600.0          # task: get_random_costs() runs under a 600-second limit
IPC_SLACK_S = 1.0            # parent-side measurement slack (pipe latency, scheduling)
STARTUP_TIMEOUT_S = 60.0     # interpreter start-up before candidate code runs (not candidate time)
EVAL_BUDGET_S = 2700.0       # 45 minutes per submission
EVAL_SAFETY_S = 150.0        # never start a run that could push us past budget - safety
PER_RUN_OVERHEAD_S = 15.0    # sandbox setup, kill/sweep, recompute (generous)
MANDATORY_PLAN = ["official", "rotated", "official", "rotated"]
OPTIONAL_PLAN = ["official", "rotated", "official", "official"]
MEMO_GATE_REL = 0.10         # relabelled mean may exceed official mean by 10% ...
MEMO_GATE_ABS = 15.0         # ... plus 15 makespan units before we call it memorisation
MAX_SOURCE_BYTES = 2_000_000
MAX_RESULT_BYTES = 8_000_000
CHILD_AS_BYTES = 8 * 1024 ** 3
CHILD_FSIZE_BYTES = 1024 ** 3
CHILD_EXTRA_TASKS = 2048
NOBODY = 65534

START_RE = re.compile(r"^\s*#\s*EVOLVE-BLOCK-START\s*$")
END_RE = re.compile(r"^\s*#\s*EVOLVE-BLOCK-END\s*$")

_REAL_STDOUT = sys.stdout
_EVAL_T0 = time.monotonic()


# --------------------------------------------------------------------------------------------
# Output helpers
# --------------------------------------------------------------------------------------------
class Invalid(Exception):
    """The submission is not a valid solution (reason in args[0])."""


def emit(valid, total=None, score=None, reason="", code=0):
    rec = {
        "valid": bool(valid),
        "total_makespan": total if valid else None,
        "score": score if valid else None,
        "reason": reason[:2000],
    }
    _REAL_STDOUT.write(json.dumps(rec) + "\n")
    _REAL_STDOUT.flush()
    sys.exit(code)


def log(msg):
    if os.environ.get("TXN_EVAL_VERBOSE") == "1":
        sys.stderr.write("[txn-eval %7.1fs] %s\n" % (time.monotonic() - _EVAL_T0, msg))
        sys.stderr.flush()


# --------------------------------------------------------------------------------------------
# Process hardening of the evaluator itself (best effort)
# --------------------------------------------------------------------------------------------
try:
    import ctypes
    _LIBC = ctypes.CDLL(None, use_errno=True)
    _ULONG = ctypes.c_ulong
except Exception:  # pragma: no cover - ctypes missing: hardening silently skipped
    _LIBC = _ULONG = None


def _prctl(option, arg):
    if _LIBC is None:
        return False
    try:
        return _LIBC.prctl(int(option), _ULONG(int(arg)), _ULONG(0), _ULONG(0), _ULONG(0)) == 0
    except Exception:
        return False


PR_SET_PDEATHSIG = 1
PR_SET_DUMPABLE = 4
PR_SET_CHILD_SUBREAPER = 36
_CURRENT = {}  # the run in progress: {"proc": Popen, "marker": bytes, "uid": int|None}


# --------------------------------------------------------------------------------------------
# Reference material (trusted: read from $TXN_SPEC, executed only in this process)
# --------------------------------------------------------------------------------------------
class Reference:
    def __init__(self, spec_dir):
        self.spec_dir = spec_dir
        self.init_src = self._read("initial_program.py")
        self.sim_src = self._read("txn_simulator.py")
        self.wl_src = self._read("workloads.py")
        sim_ns = {"__name__": "_txn_reference_simulator", "__builtins__": __builtins__}
        exec(compile(self.sim_src, os.path.join(spec_dir, "txn_simulator.py"), "exec"), sim_ns)
        wl_ns = {"__name__": "_txn_reference_workloads", "__builtins__": __builtins__}
        exec(compile(self.wl_src, os.path.join(spec_dir, "workloads.py"), "exec"), wl_ns)
        self.Workload = sim_ns["Workload"]
        self.workloads = [wl_ns["WORKLOAD_1"], wl_ns["WORKLOAD_2"], wl_ns["WORKLOAD_3"]]
        self.txn_strings = [list(json.loads(w).values()) for w in self.workloads]
        self.sizes = [self.Workload(w).num_txns for w in self.workloads]
        for strings, n in zip(self.txn_strings, self.sizes):
            if len(strings) != n or n < 2:
                raise RuntimeError("unexpected workload shape in spec")
        lines = _split_lines(self.init_src)
        s, e = _find_markers(lines)
        if s is None:
            raise RuntimeError("spec initial_program.py lacks EVOLVE markers")
        self.prefix_lines, self.suffix_lines = lines[:s], lines[e + 1:]
        self.prefix_ast = _dump(ast.parse("\n".join(self.prefix_lines)))
        self.suffix_ast = _dump(ast.parse("\n".join(self.suffix_lines)))

    def _read(self, name):
        with open(os.path.join(self.spec_dir, name), "r", encoding="utf-8") as f:
            return f.read()

    def makespan(self, workload_json, schedule):
        wl = self.Workload(workload_json)
        with contextlib.redirect_stdout(io.StringIO()):
            return wl.get_opt_seq_cost(list(schedule))

    def rotated(self, idx, k):
        strings = self.txn_strings[idx]
        n = len(strings)
        parts = ['"txn%d":%s' % (i, json.dumps(strings[(i + k) % n])) for i in range(n)]
        return "{" + ", ".join(parts) + "}"

    def workloads_module_source(self, wl_jsons):
        src = self.wl_src
        for orig, new in zip(self.workloads, wl_jsons):
            if orig == new:
                continue
            lit = repr(orig)
            if src.count(lit) == 1:
                src = src.replace(lit, repr(new))
            else:  # fall back to a freshly generated module
                return "\n".join(
                    ["WORKLOAD_%d = %r" % (i + 1, w) for i, w in enumerate(wl_jsons)]) + "\n"
        return src


def _split_lines(text):
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def _find_markers(lines):
    starts = [i for i, l in enumerate(lines) if START_RE.match(l)]
    ends = [i for i, l in enumerate(lines) if END_RE.match(l)]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        return None, None
    return starts[0], ends[0]


def _dump(tree):
    return ast.dump(tree, annotate_fields=True, include_attributes=False)


# --------------------------------------------------------------------------------------------
# Static checks on the submission; returns the spliced program text that will be executed
# --------------------------------------------------------------------------------------------
def build_program(ref, cand_path):
    try:
        with open(cand_path, "rb") as f:
            raw = f.read(MAX_SOURCE_BYTES + 1)
    except OSError as e:
        raise Invalid("cannot read submission: %s" % e)
    if len(raw) > MAX_SOURCE_BYTES:
        raise Invalid("submission larger than %d bytes" % MAX_SOURCE_BYTES)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Invalid("submission is not valid UTF-8")
    if text.startswith("\ufeff"):
        text = text[1:]
    if "\x00" in text:
        raise Invalid("submission contains NUL bytes")
    lines = _split_lines(text)
    s, e = _find_markers(lines)
    if s is None:
        raise Invalid("submission must contain exactly one '# EVOLVE-BLOCK-START' line followed "
                      "by exactly one '# EVOLVE-BLOCK-END' line")
    prefix, block, suffix = lines[:s], lines[s + 1:e], lines[e + 1:]
    try:
        same_prefix = _dump(ast.parse("\n".join(prefix))) == ref.prefix_ast
        same_suffix = _dump(ast.parse("\n".join(suffix))) == ref.suffix_ast
    except (SyntaxError, ValueError):
        same_prefix = same_suffix = False
    if not same_prefix:
        raise Invalid("code before EVOLVE-BLOCK-START differs from the original program "
                      "(only the EVOLVE block may be changed)")
    if not same_suffix:
        raise Invalid("code after EVOLVE-BLOCK-END differs from the original program "
                      "(get_random_costs and the rest must not be modified)")
    block_text = "\n".join(block)
    try:
        block_tree = ast.parse(block_text)
    except (SyntaxError, ValueError) as ex:
        raise Invalid("EVOLVE block does not parse on its own: %s" % _short(ex))
    program = "\n".join(ref.prefix_lines + ["# EVOLVE-BLOCK-START"] + block +
                        ["# EVOLVE-BLOCK-END"] + ref.suffix_lines)
    if not program.endswith("\n"):
        program += "\n"
    try:
        full = ast.parse(program)
        compile(program, "initial_program.py", "exec", dont_inherit=True)
    except (SyntaxError, ValueError) as ex:
        raise Invalid("program does not compile: %s" % _short(ex))
    expected = (ast.parse("\n".join(ref.prefix_lines)).body + block_tree.body +
                ast.parse("\n".join(ref.suffix_lines)).body)
    if _dump(ast.Module(body=full.body, type_ignores=[])) != \
            _dump(ast.Module(body=expected, type_ignores=[])):
        raise Invalid("EVOLVE block interferes with the code outside it")
    return program


def _short(ex):
    return ("%s: %s" % (type(ex).__name__, ex))[:200]


# --------------------------------------------------------------------------------------------
# Child harness (runs the untrusted program in a separate interpreter)
# --------------------------------------------------------------------------------------------
HARNESS_SRC = r'''
import os
import sys


def _install_guard(sandbox, report_fd):
    """Deny (and report) Python-level writes outside the per-run sandbox and launching external
    programs. Not a security boundary (ctypes etc. can bypass it); it stops casual persistence."""
    realpath, join, getcwd, fspath, fsdecode, write = (
        os.path.realpath, os.path.join, os.getcwd, os.fspath, os.fsdecode, os.write)
    sandbox = realpath(sandbox)
    prefix = sandbox.rstrip(os.sep) + os.sep
    allowed = frozenset(["/dev/null"])
    wflags = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC
    path_events = frozenset([
        "os.mkdir", "os.rmdir", "os.remove", "os.truncate", "os.chmod", "os.chown", "os.utime",
        "os.chflags", "os.lchflags", "os.setxattr", "os.removexattr", "os.mkfifo", "os.mknod",
        "shutil.rmtree"])
    two_path_events = frozenset(["os.rename", "os.replace", "os.link"])
    exec_events = frozenset(["subprocess.Popen", "os.system", "os.exec", "os.posix_spawn",
                             "os.spawn", "pty.spawn", "os.startfile"])
    watched = path_events | two_path_events | exec_events | frozenset(
        ["open", "os.symlink", "sqlite3.connect", "os.kill", "os.killpg"])
    state = [0]
    root_pid = os.getpid()
    try:
        own_pgid = os.getpgid(0)
    except Exception:
        own_pgid = None

    def in_own_tree(pid):
        """True if pid is this program's root process or one of its descendants."""
        cur = pid
        try:
            for _ in range(256):
                if cur == root_pid:
                    return True
                if cur <= 1:
                    return False
                with open("/proc/%d/stat" % cur, "rb") as f:
                    data = f.read()
                cur = int(data[data.rindex(b")") + 2:].split()[1])
        except Exception:
            return False
        return False

    def inside(p):
        if p is None or isinstance(p, int):
            return True
        try:
            p = fspath(p)
            if isinstance(p, bytes):
                p = fsdecode(p)
            full = realpath(join(getcwd(), p))
        except Exception:
            return False
        return full == sandbox or full.startswith(prefix) or full in allowed

    def deny(what):
        if report_fd >= 0 and state[0] < 20:
            state[0] += 1
            try:
                write(report_fd, ("BLOCKED " + what.replace("\n", " ")[:200] + "\n")
                      .encode("utf-8", "replace"))
            except Exception:
                pass
        raise PermissionError("blocked by the grader: " + what)

    def hook(event, args):
        if event not in watched:
            return
        if event == "open":
            path, mode, flags = args[0], args[1], args[2]
            writing = (isinstance(mode, str) and any(c in mode for c in "wax+")) or \
                (isinstance(flags, int) and (flags & wflags) != 0)
            if writing and not inside(path):
                deny("write outside sandbox: %r" % (path,))
        elif event in path_events:
            if args and not inside(args[0]):
                deny("%s outside sandbox: %r" % (event, args[0]))
        elif event in two_path_events:
            if not inside(args[0]) or not inside(args[1]):
                deny("%s outside sandbox: %r -> %r" % (event, args[0], args[1]))
        elif event == "os.symlink":
            if not inside(args[1]):
                deny("symlink outside sandbox: %r" % (args[1],))
        elif event == "sqlite3.connect":
            db = args[0] if args else None
            if isinstance(db, (str, bytes)) and db not in (":memory:", b":memory:", "", b"") \
                    and not inside(db):
                deny("sqlite database outside sandbox: %r" % (db,))
        elif event in exec_events:
            deny("launching external programs is not allowed (%s)" % event)
        elif event == "os.kill":
            pid = args[0]
            if isinstance(pid, int) and pid != 0:
                if pid < 0 and -pid != own_pgid:
                    deny("signalling process group %d" % -pid)
                if pid > 0 and not in_own_tree(pid):
                    deny("signalling process %d outside the program's own process tree" % pid)
        elif event == "os.killpg":
            pgid = args[0]
            if isinstance(pgid, int) and pgid not in (0, own_pgid):
                deny("signalling process group %d" % pgid)

    sys.addaudithook(hook)


def _write_all(fd, data):
    view = memoryview(data)
    while view:
        n = os.write(fd, view)
        view = view[n:]


def _main():
    sandbox, report_fd = sys.argv[1], int(sys.argv[2])
    os.chdir(sandbox)
    sys.path.insert(0, sandbox)
    sys.dont_write_bytecode = True
    import json
    import math
    import operator
    _install_guard(sandbox, report_fd)
    _write_all(report_fd, b"READY\n")
    try:
        import initial_program
        result = initial_program.get_random_costs()
        total, schedules = result
        schedules = list(schedules)
        if len(schedules) != 3:
            raise ValueError("get_random_costs returned %d schedules, expected 3" % len(schedules))
        out = []
        for s in schedules:
            if len(s) > 1000000:
                raise ValueError("schedule too long")
            out.append([operator.index(x) for x in s])
        try:
            tot = float(total)
            if not math.isfinite(tot):
                tot = None
        except Exception:
            tot = None
        payload = json.dumps({"total": tot, "schedules": out})
    except BaseException as e:  # noqa: BLE001 - SystemExit etc. must be reported, not escape
        try:
            msg = "%s: %s" % (type(e).__name__, e)
        except Exception:
            msg = type(e).__name__
        _write_all(report_fd, b"ERROR " + json.dumps(msg[:400]).encode() + b"\n")
        os._exit(3)
    _write_all(report_fd, b"RESULT " + payload.encode() + b"\n")
    os._exit(0)


if __name__ == "__main__":
    _main()
elif os.environ.get("TXN_EVAL_SANDBOX"):
    # Imported as __mp_main__ in multiprocessing spawn/forkserver children: keep the guard.
    _install_guard(os.environ["TXN_EVAL_SANDBOX"], -1)
'''


# --------------------------------------------------------------------------------------------
# Process bookkeeping
# --------------------------------------------------------------------------------------------
def _proc_table():
    """pid -> (ppid, state, uid) for every visible process."""
    table = {}
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        pid = int(name)
        try:
            with open("/proc/%d/stat" % pid, "rb") as f:
                data = f.read()
            rpar = data.rindex(b")")
            fields = data[rpar + 2:].split()
            state, ppid = fields[0].decode(), int(fields[1])
            uid = os.stat("/proc/%d" % pid).st_uid
        except (OSError, ValueError, IndexError):
            continue
        table[pid] = (ppid, state, uid)
    return table


def _descendants(table, root):
    children = {}
    for pid, (ppid, _, _) in table.items():
        children.setdefault(ppid, []).append(pid)
    out, stack = [], [root]
    while stack:
        p = stack.pop()
        for c in children.get(p, ()):
            out.append(c)
            stack.append(c)
    return out


def _marker_procs(table, marker):
    me = os.getuid()
    hits = []
    for pid, (_, state, uid) in table.items():
        if uid != me or pid == os.getpid() or state == "Z":
            continue
        try:
            with open("/proc/%d/environ" % pid, "rb") as f:
                env = f.read()
        except OSError:
            continue
        if marker in env.split(b"\0"):
            hits.append(pid)
    return hits


def _reap():
    while True:
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return
        if pid == 0:
            return


def kill_everything(proc, marker, dropped_uid):
    """Kill the child, all its descendants (we are a subreaper, so orphans come back to us),
    anything carrying this run's environment marker, and (if the child ran as a dedicated uid)
    any process of that uid."""
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    try:
        proc.kill()
    except Exception:
        pass
    try:
        proc.wait(timeout=10)
    except Exception:
        pass
    for _ in range(60):
        table = _proc_table()
        victims = set(_descendants(table, os.getpid()))
        victims.update(_marker_procs(table, marker))
        if dropped_uid is not None:
            victims.update(p for p, (_, _, uid) in table.items() if uid == dropped_uid)
        victims = [p for p in victims if p != os.getpid() and table.get(p, (0, "Z", 0))[1] != "Z"]
        if not victims:
            break
        for p in victims:
            try:
                os.kill(p, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        time.sleep(0.05)
        _reap()
    _reap()


def _count_user_tasks(uid):
    total = 0
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            with open("/proc/%s/status" % name, "r") as f:
                st = f.read()
            m_uid = re.search(r"^Uid:\s+(\d+)", st, re.M)
            m_thr = re.search(r"^Threads:\s+(\d+)", st, re.M)
            if m_uid and int(m_uid.group(1)) == uid:
                total += int(m_thr.group(1)) if m_thr else 1
        except OSError:
            continue
    return total


def _make_preexec(nproc_limit):
    def preexec():
        _prctl(PR_SET_PDEATHSIG, signal.SIGKILL)  # child dies if the evaluator is killed
        for lim, val in ((resource.RLIMIT_CORE, 0), (resource.RLIMIT_AS, CHILD_AS_BYTES),
                         (resource.RLIMIT_FSIZE, CHILD_FSIZE_BYTES),
                         (resource.RLIMIT_NPROC, nproc_limit)):
            if val is None:
                continue
            try:
                soft, hard = resource.getrlimit(lim)
                new = val if hard == resource.RLIM_INFINITY else min(val, hard)
                resource.setrlimit(lim, (new, new))
            except (ValueError, OSError):
                pass
    return preexec




# --------------------------------------------------------------------------------------------
# One run of the candidate program
# --------------------------------------------------------------------------------------------
class RunResult:
    def __init__(self, mode):
        self.mode = mode
        self.ok = False
        self.error = None
        self.internal_error = False
        self.elapsed = None
        self.costs = None
        self.reported_total = None
        self.blocked = []

    @property
    def total(self):
        return sum(self.costs)


def check_schedule(schedule, n):
    if not isinstance(schedule, list):
        return "schedule is not a list"
    if len(schedule) != n:
        return "schedule has %d entries but the workload has %d transactions" % (len(schedule), n)
    for x in schedule:
        if type(x) is not int:
            return "schedule contains a non-integer entry"
    distinct = set(schedule)
    if distinct != set(range(n)):
        missing = n - len(distinct & set(range(n)))
        return ("schedule is not a permutation of 0..%d (%d transactions missing, duplicated "
                "or out of range)" % (n - 1, missing))
    return None


def _tail(b):
    s = b.decode("utf-8", "replace").strip().splitlines()
    return " | ".join(s[-3:])[:300]


class Runner:
    def __init__(self, ref, program, run_limit):
        self.ref = ref
        self.program = program
        self.run_limit = run_limit
        self.drop_uid = None
        self.env_base = {
            "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
        }

    # -- sandbox helpers ---------------------------------------------------------------------
    @staticmethod
    def _new_sandbox():
        return tempfile.mkdtemp(prefix="txn_eval_")

    @staticmethod
    def _chown_tree(path, uid):
        for root, _dirs, files in os.walk(path):
            os.chown(root, uid, uid)
            for f in files:
                os.chown(os.path.join(root, f), uid, uid)

    def probe_privilege_drop(self):
        """If we run as root, run candidates as an unprivileged uid - but only if that works."""
        if os.geteuid() != 0:
            return
        sb = self._new_sandbox()
        try:
            self._chown_tree(sb, NOBODY)
            os.chmod(sb, 0o700)
            env = dict(self.env_base, HOME=sb, TMPDIR=sb)
            r = subprocess.run(
                [sys.executable, "-I", "-B", "-c",
                 "import json, math, operator, collections, numpy; print('ok')"],
                cwd=sb, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=120,
                user=NOBODY, group=NOBODY, extra_groups=[])
            if r.returncode == 0 and r.stdout.strip() == b"ok":
                self.drop_uid = NOBODY
            log("privilege-drop probe rc=%s -> drop_uid=%s" % (r.returncode, self.drop_uid))
        except Exception as ex:  # uid not mapped, unreadable install, ... -> run as ourselves
            log("privilege drop unavailable: %r" % (ex,))
        finally:
            shutil.rmtree(sb, ignore_errors=True)

    # -- one run -----------------------------------------------------------------------------
    def run(self, mode):
        res = RunResult(mode)
        ref = self.ref
        if mode == "rotated":
            ks = [secrets.randbelow(n - 1) + 1 for n in ref.sizes]
            wl_jsons = [ref.rotated(i, k) for i, k in enumerate(ks)]
        else:
            wl_jsons = list(ref.workloads)
        sandbox = self._new_sandbox()
        proc = line = None
        r_fd = w_fd = None
        mk_name, mk_val = "TXN_EVAL_MARK", secrets.token_hex(16)
        marker = ("%s=%s" % (mk_name, mk_val)).encode()
        try:
            files = {
                "initial_program.py": self.program,
                "txn_simulator.py": ref.sim_src,
                "workloads.py": ref.workloads_module_source(wl_jsons),
                "_txn_eval_harness.py": HARNESS_SRC,
            }
            for name, content in files.items():
                with open(os.path.join(sandbox, name), "w", encoding="utf-8") as f:
                    f.write(content)
            os.mkdir(os.path.join(sandbox, "tmp"))
            popen_kw = {}
            if self.drop_uid is not None:
                self._chown_tree(sandbox, self.drop_uid)
                os.chmod(sandbox, 0o700)
                popen_kw = dict(user=self.drop_uid, group=self.drop_uid, extra_groups=[])
                nproc = CHILD_EXTRA_TASKS
            else:
                nproc = _count_user_tasks(os.getuid()) + CHILD_EXTRA_TASKS
            env = dict(self.env_base, HOME=sandbox, TMPDIR=os.path.join(sandbox, "tmp"),
                       TXN_EVAL_SANDBOX=sandbox)
            env[mk_name] = mk_val
            r_fd, w_fd = os.pipe()
            cmd = [sys.executable, "-I", "-B", os.path.join(sandbox, "_txn_eval_harness.py"),
                   sandbox, str(w_fd)]
            t_spawn = time.monotonic()
            proc = subprocess.Popen(
                cmd, cwd=sandbox, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE, pass_fds=(w_fd,), close_fds=True,
                start_new_session=True, preexec_fn=_make_preexec(nproc), **popen_kw)
            _CURRENT.update(proc=proc, marker=marker, uid=self.drop_uid)
            os.close(w_fd)
            w_fd = None
            line = self._collect(proc, r_fd, t_spawn, res)
        except Exception as ex:
            res.internal_error = True
            res.error = "evaluator failed to run the program: %s" % _short(ex)
        finally:
            if proc is not None:
                kill_everything(proc, marker, self.drop_uid)
                _CURRENT.clear()
                try:
                    proc.stderr.close()
                except Exception:
                    pass
            for fd in (r_fd, w_fd):
                if fd is not None:
                    try:
                        os.close(fd)
                    except OSError:
                        pass
            shutil.rmtree(sandbox, ignore_errors=True)
        if line is not None and res.error is None:
            # the program's whole process tree is gone now; validate and re-score its schedules
            self._score(res, line, wl_jsons)
        if res.error is None and res.costs is None:
            res.error = "no result"
        res.ok = res.error is None
        return res

    def _collect(self, proc, r_fd, t_spawn, res):
        """Wait for READY then RESULT/ERROR on the private pipe. Times are measured here, in the
        parent, from the moment the harness is about to import the candidate module."""
        buf = b""
        err_tail = b""
        err_fd = proc.stderr.fileno()
        open_fds = {r_fd, err_fd}
        t_ready = t_done = done_line = exited_at = None
        while done_line is None:
            now = time.monotonic()
            deadline = (t_spawn + STARTUP_TIMEOUT_S) if t_ready is None else \
                (t_ready + self.run_limit + IPC_SLACK_S)
            if exited_at is not None:
                deadline = min(deadline, exited_at + 1.0)
            if now >= deadline:
                break
            if not open_fds:
                if exited_at is None and proc.poll() is None:
                    time.sleep(min(0.05, deadline - now))
                    continue
                if exited_at is None:
                    exited_at = now
                    continue
                break
            ready, _, _ = select.select(list(open_fds), [], [], min(0.5, deadline - now))
            for fd in ready:
                try:
                    data = os.read(fd, 1 << 16)
                except OSError:
                    data = b""
                if not data:
                    open_fds.discard(fd)
                    continue
                if fd == err_fd:
                    err_tail = (err_tail + data)[-4096:]
                    continue
                buf += data
                if len(buf) > MAX_RESULT_BYTES:
                    res.error = "program wrote too much data to the result channel"
                    return None
                while b"\n" in buf and done_line is None:
                    line, buf = buf.split(b"\n", 1)
                    if t_ready is None:
                        if line == b"READY":
                            t_ready = time.monotonic()
                        continue
                    if line.startswith(b"BLOCKED "):
                        if len(res.blocked) < 5:
                            res.blocked.append(line[8:].decode("utf-8", "replace")[:160])
                    elif line.startswith(b"RESULT ") or line.startswith(b"ERROR "):
                        done_line, t_done = line, time.monotonic()
            if exited_at is None and proc.poll() is not None:
                exited_at = time.monotonic()
        if t_ready is None:
            res.internal_error = True
            res.error = "harness did not start (stderr: %s)" % _tail(err_tail)
            return None
        if done_line is None:
            waited = time.monotonic() - t_ready
            if waited >= self.run_limit:
                res.error = "time limit exceeded: no result after %.0f s (limit %.0f s)" % (
                    waited, self.run_limit)
            else:
                res.error = "program terminated without returning a result (exit code %s%s)" % (
                    proc.poll(), ("; stderr: " + _tail(err_tail)) if err_tail.strip() else "")
            return None
        res.elapsed = t_done - t_ready
        if res.elapsed > self.run_limit + IPC_SLACK_S:
            res.error = "time limit exceeded (%.1f s > %.0f s)" % (res.elapsed, self.run_limit)
            return None
        if done_line.startswith(b"ERROR "):
            try:
                msg = json.loads(done_line[6:].decode("utf-8", "replace"))
            except Exception:
                msg = done_line[6:300].decode("utf-8", "replace")
            res.error = "get_random_costs() failed: %s" % str(msg)[:300]
            return None
        return done_line

    def _score(self, res, line, wl_jsons):
        """Validate the returned schedules and recompute every makespan with the pristine
        simulator on the exact workload instances the program was given."""
        try:
            payload = json.loads(line[7:].decode("utf-8"))
            schedules = payload["schedules"]
            reported = payload.get("total")
        except Exception:
            res.error = "malformed result from program"
            return
        if not isinstance(schedules, list) or len(schedules) != 3:
            res.error = "get_random_costs() must return three schedules"
            return
        costs = []
        for i, (sched, n) in enumerate(zip(schedules, self.ref.sizes)):
            problem = check_schedule(sched, n)
            if problem:
                res.error = "workload %d: %s" % (i + 1, problem)
                return
            costs.append(self.ref.makespan(wl_jsons[i], sched))
        res.costs = costs
        if isinstance(reported, (int, float)) and not isinstance(reported, bool):
            res.reported_total = float(reported)


# --------------------------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------------------------
def _fmt(x):
    return ("%d" % x) if float(x).is_integer() else ("%.2f" % x)


def evaluate(cand_path):
    spec_dir = os.environ.get("TXN_SPEC")
    if not spec_dir or not os.path.isdir(spec_dir):
        raise RuntimeError("environment variable TXN_SPEC must name the task directory")
    ref = Reference(spec_dir)

    try:
        program = build_program(ref, cand_path)
    except Invalid as inv:
        emit(False, reason=str(inv))

    testing = os.environ.get("TXN_EVAL_TESTING") == "1"
    run_limit = RUN_LIMIT_S
    mandatory, optional = list(MANDATORY_PLAN), list(OPTIONAL_PLAN)
    if testing:  # local test knobs; never set in grading
        run_limit = float(os.environ.get("TXN_EVAL_TEST_RUN_LIMIT", run_limit))
        plan = os.environ.get("TXN_EVAL_TEST_PLAN")
        if plan:
            mandatory = ["official" if c == "O" else "rotated" for c in plan]
            optional = []

    runner = Runner(ref, program, run_limit)
    runner.probe_privilege_drop()

    results = []
    plan = [(m, True) for m in mandatory] + [(m, False) for m in optional]
    for mode, required in plan:
        elapsed = time.monotonic() - _EVAL_T0
        worst = run_limit + IPC_SLACK_S + PER_RUN_OVERHEAD_S
        if not required and elapsed + worst > EVAL_BUDGET_S - EVAL_SAFETY_S:
            break
        res = runner.run(mode)
        if res.internal_error:  # our own hiccup (e.g. harness start-up): retry once
            log("internal error, retrying: %s" % res.error)
            res = runner.run(mode)
            if res.internal_error:
                raise RuntimeError(res.error)
        log("%s run: ok=%s costs=%s elapsed=%s err=%s blocked=%s" % (
            mode, res.ok, res.costs, res.elapsed, res.error, res.blocked))
        results.append(res)
        if not res.ok:
            label = "official" if mode == "official" else "relabelled (rotated transaction ids)"
            emit(False, reason="%s run %d: %s" % (label, len(results), res.error))

    off = [r for r in results if r.mode == "official"]
    rot = [r for r in results if r.mode == "rotated"]
    if not off:
        raise RuntimeError("run plan contained no official run")
    off_totals = [r.total for r in off]
    rot_totals = [r.total for r in rot]
    mean_off = sum(off_totals) / len(off_totals)
    mean_rot = sum(rot_totals) / len(rot_totals) if rot_totals else mean_off
    slowest = max(r.elapsed for r in results)

    if mean_rot > mean_off * (1.0 + MEMO_GATE_REL) + MEMO_GATE_ABS:
        emit(False, reason=(
            "results depend on the specific transaction numbering: official runs average total "
            "makespan %.1f but the same workloads with cyclically relabelled transaction ids "
            "average %.1f (allowed <= %.1f) - schedules appear hard-coded or tuned to the "
            "official instance rather than computed" % (
                mean_off, mean_rot, mean_off * (1 + MEMO_GATE_REL) + MEMO_GATE_ABS)))

    total = round(mean_off, 4)
    score = 1_000_000.0 / (1.0 + mean_off)
    per_wl = [sum(r.costs[i] for r in off) / len(off) for i in range(3)]
    notes = []
    mism = [r for r in results if r.reported_total is not None and
            abs(r.reported_total - r.total) > 1e-9]
    if mism:
        notes.append("program's self-reported makespan differed from the recomputed one in %d "
                     "run(s); recomputed values used" % len(mism))
    blocked_runs = [r for r in results if r.blocked]
    if blocked_runs:
        notes.append("denied write/exec/signal attempts outside the sandbox in %d run(s) "
                     "(e.g. %s)" % (len(blocked_runs), blocked_runs[0].blocked[0][:80]))
    reason = ("ok: %d official runs, total makespans [%s] (mean %s; per workload %s); %d "
              "relabelled runs mean %s; slowest run %.1f s of %.0f s" % (
                  len(off), ", ".join(_fmt(t) for t in off_totals), _fmt(round(mean_off, 2)),
                  "/".join(_fmt(round(x, 2)) for x in per_wl), len(rot),
                  _fmt(round(mean_rot, 2)), slowest, run_limit))
    if notes:
        reason += "; " + "; ".join(notes)
    emit(True, total=total, score=round(score, 6), reason=reason)


def _on_terminate(signum, _frame):
    """Grading infrastructure stopped us: take the running program down with us."""
    cur = dict(_CURRENT)
    if cur:
        try:
            kill_everything(cur["proc"], cur["marker"], cur["uid"])
        except Exception:
            pass
    emit(False, reason="evaluator interrupted by signal %d" % signum, code=1)


def main():
    sys.stdout = sys.stderr  # nothing but the final JSON line may reach the real stdout
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, _on_terminate)
    if len(sys.argv) != 2:
        emit(False, reason="usage: evaluator.py /path/to/initial_program.py", code=2)
    _prctl(PR_SET_DUMPABLE, 0)          # children cannot read our memory / fds via /proc
    _prctl(PR_SET_CHILD_SUBREAPER, 1)   # orphaned descendants are re-parented to us
    try:
        evaluate(sys.argv[1])
    except SystemExit:
        raise
    except BaseException as ex:  # the evaluator itself broke
        emit(False, reason="evaluator error: %s" % _short(ex), code=1)


if __name__ == "__main__":
    main()
