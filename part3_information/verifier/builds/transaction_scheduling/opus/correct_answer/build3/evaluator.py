#!/usr/bin/env python3
"""Grader for "Transaction Scheduling: Minimize Makespan".

Usage:
    python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line on stdout:
    {"valid": true|false, "total_makespan": <number|null>, "score": <number|null>, "reason": "<text>"}
Exit code 0 for valid and invalid submissions; non-zero only if the evaluator itself breaks.

The original task files are read (never written) from the directory named by $TXN_SPEC.
Diagnostics go to stderr. See DECISIONS.md for every interpretation choice.

Outline
  1. Static check: the submitted file must contain exactly one EVOLVE block; the code outside it must be the
     original code (token-for-token, comments/blank lines/whitespace ignored); the block must parse on its own.
     The program that is run is the ORIGINAL prefix + the candidate's block + the ORIGINAL suffix.
  2. N_RUNS (3) independent runs, sequential, each in a fresh sandbox directory with a pristine copy of
     txn_simulator.py and a workloads.py holding a fresh random *relabeling* of the three workloads
     (transactions shuffled, keys renamed by a random bijection). Relabeling leaves the cost model invariant, so
     an honest scheduler is unaffected, but hard-coded / seed-tuned schedules for the published workloads are
     worthless. The child imports the program and calls get_random_costs() under a 600 s wall-clock limit
     (import included), and hands back only the three schedules.
  3. Each schedule must be a permutation of all transaction ids; its makespan is recomputed here with the
     pristine cost model (on the relabeled workload and, mapped back, on the published workload; both agree).
     Numbers reported by the candidate are ignored.
  4. total_makespan = mean over the runs of (makespan1 + makespan2 + makespan3);
     score = 1,000,000 / (1 + total_makespan). Any failed run makes the submission invalid.
"""

import argparse
import subprocess
import contextlib
import ctypes
import hashlib
import io
import json
import os
import random
import re
import secrets
import select
import shutil
import signal
import sys
import tempfile
import time
import tokenize
import traceback
import types

# ----------------------------------------------------------------------------------------------------------------
# Configuration
# ----------------------------------------------------------------------------------------------------------------
TIME_LIMIT = 600.0            # seconds, per run: import of the program + get_random_costs() (task statement)
GRACE = 3.0                   # tolerance for interpreter/pipe latency on top of TIME_LIMIT
STARTUP_LIMIT = 120.0         # trusted harness start-up (before any candidate code runs)
N_RUNS = 3                    # independent runs, each with its own random relabeling
MEM_LIMIT = 12 * 1024 ** 3    # bytes, summed RSS of the candidate's whole process tree
GLOBAL_BUDGET = 44 * 60.0     # the evaluator must finish within 45 minutes
MAX_SOURCE_BYTES = 10 * 1024 * 1024
MAX_RESULT_BYTES = 4 * 1024 * 1024
OUTPUT_TAIL_BYTES = 8192
MAX_SCHEDULE_LEN = 100000
WORKLOAD_NAMES = ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3")
START_MARK = "# EVOLVE-BLOCK-START"
END_MARK = "# EVOLVE-BLOCK-END"

EXPECTED_SHA256 = {
    "initial_program.py": "f38cea06e252799611995267f10f019fa4937d9ba51c185f2e08f50986e5894a",
    "txn_simulator.py": "71796ebe55c65541915462762df8969b69fe2f6dc845098af2e16cd171293be2",
    "workloads.py": "948b67d47508b4f91ca5d35648a9d1b82dfd5ff9deaac3101c3f8808e712d2e5",
}


class Invalid(Exception):
    """The submission is not a valid solution (reason in the message)."""


class InternalError(Exception):
    """The evaluator itself (or its environment) is broken."""


def log(msg):
    try:
        sys.stderr.write("[evaluator] %s\n" % msg)
        sys.stderr.flush()
    except Exception:
        pass


# ----------------------------------------------------------------------------------------------------------------
# Process hygiene (Linux): child subreaper so that no candidate descendant can escape the final kill,
# and non-dumpable so that candidate processes cannot ptrace / read the memory of the evaluator.
# ----------------------------------------------------------------------------------------------------------------
PR_SET_DUMPABLE = 4
PR_SET_CHILD_SUBREAPER = 36

try:
    _LIBC = ctypes.CDLL(None, use_errno=True)
except Exception:  # pragma: no cover
    _LIBC = None


def _prctl(option, arg):
    if _LIBC is None:
        return False
    try:
        return _LIBC.prctl(ctypes.c_int(option), ctypes.c_ulong(arg), ctypes.c_ulong(0),
                           ctypes.c_ulong(0), ctypes.c_ulong(0)) == 0
    except Exception:
        return False


def _proc_table():
    """pid -> (ppid, state, rss_bytes) for every process visible in /proc."""
    page = os.sysconf("SC_PAGE_SIZE")
    table = {}
    try:
        names = os.listdir("/proc")
    except OSError:
        return table
    for name in names:
        if not name.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % name, "rb") as f:
                data = f.read()
            r = data.rindex(b")")
            fields = data[r + 2:].split()
            table[int(name)] = (int(fields[1]), fields[0], int(fields[21]) * page)
        except (OSError, ValueError, IndexError):
            continue
    return table


def _descendants(root, table):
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


def _reap():
    while True:
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return
        except OSError:
            return
        if pid == 0:
            return


def kill_all_descendants():
    """SIGKILL every descendant of the evaluator (orphans are re-parented to us thanks to the subreaper flag)."""
    me = os.getpid()
    for _ in range(200):
        table = _proc_table()
        alive = [p for p in _descendants(me, table) if table[p][1] != b"Z"]
        for p in alive:
            try:
                os.kill(p, signal.SIGKILL)
            except OSError:
                pass
        _reap()
        if not alive:
            zombies = _descendants(me, _proc_table())
            if not zombies:
                return True
        time.sleep(0.02)
    return False


def tree_rss(root_pid):
    table = _proc_table()
    pids = [root_pid] + _descendants(root_pid, table)
    me = os.getpid()
    # orphans (re-parented to the evaluator) also belong to the candidate
    pids += [p for p in _descendants(me, table) if p not in pids]
    return sum(table[p][2] for p in set(pids) if p in table)


# ----------------------------------------------------------------------------------------------------------------
# Task files
# ----------------------------------------------------------------------------------------------------------------
class Spec:
    def __init__(self, spec_dir):
        self.dir = spec_dir
        self.sources = {}
        for name in ("initial_program.py", "txn_simulator.py", "workloads.py"):
            path = os.path.join(spec_dir, name)
            try:
                with open(path, "rb") as f:
                    raw = f.read()
            except OSError as e:
                raise InternalError("cannot read task file %s: %s" % (path, e))
            digest = hashlib.sha256(raw).hexdigest()
            if digest != EXPECTED_SHA256[name]:
                log("WARNING: %s differs from the published version (sha256 %s)" % (name, digest))
            self.sources[name] = raw.decode("utf-8")

        # trusted cost model, loaded without touching the spec directory (no bytecode written)
        mod = types.ModuleType("_trusted_txn_simulator")
        mod.__file__ = os.path.join(spec_dir, "txn_simulator.py")
        exec(compile(self.sources["txn_simulator.py"], mod.__file__, "exec"), mod.__dict__)
        self.Workload = mod.Workload

        ns = {"__name__": "_trusted_workloads"}
        exec(compile(self.sources["workloads.py"], os.path.join(spec_dir, "workloads.py"), "exec"), ns)
        self.workloads_doc = ns.get("__doc__") or "Workload data for scheduling experiments."
        self.workloads = []
        for wname in WORKLOAD_NAMES:
            text = ns.get(wname)
            if not isinstance(text, str):
                raise InternalError("workloads.py has no string %s" % wname)
            txns = list(json.loads(text).values())
            for t in txns:
                for op in t.split(" "):
                    if op != "*" and not re.fullmatch(r"[rw]-[0-9]+", op):
                        raise InternalError("unexpected op %r in %s" % (op, wname))
            self.workloads.append((wname, text, txns))
        self.orig_wl = [self.new_workload(text) for _, text, _ in self.workloads]

        lines = _split_lines(self.sources["initial_program.py"])
        s, e = _find_markers(lines)
        if s is None:
            raise InternalError("original initial_program.py has no unique EVOLVE block")
        self.prefix_lines = lines[:s]
        self.suffix_lines = lines[e + 1:]
        self.prefix_tokens = _code_tokens("\n".join(self.prefix_lines) + "\n")
        self.suffix_tokens = _code_tokens("\n".join(self.suffix_lines) + "\n")

    def new_workload(self, text):
        with contextlib.redirect_stdout(io.StringIO()):
            return self.Workload(text)

    def cost(self, workload, seq):
        with contextlib.redirect_stdout(io.StringIO()):
            return workload.get_opt_seq_cost(list(seq))


# ----------------------------------------------------------------------------------------------------------------
# Static check of the submission and construction of the program that is actually run
# ----------------------------------------------------------------------------------------------------------------
def _split_lines(text):
    # Python's tokenizer treats \r\n, \r and \n as line ends; nothing else.
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def _find_markers(lines):
    starts = [i for i, l in enumerate(lines) if l.strip() == START_MARK]
    ends = [i for i, l in enumerate(lines) if l.strip() == END_MARK]
    if len(starts) != 1 or len(ends) != 1 or starts[0] > ends[0]:
        return None, None
    return starts[0], ends[0]


def _code_tokens(text):
    """Token stream of `text` with comments, blank lines and indentation width ignored."""
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type in (tokenize.COMMENT, tokenize.NL, tokenize.ENCODING):
            continue
        if tok.type in (tokenize.INDENT, tokenize.DEDENT, tokenize.NEWLINE, tokenize.ENDMARKER):
            out.append((tok.type, ""))
        else:
            out.append((tok.type, tok.string))
    return out


def build_program(spec, cand_path):
    try:
        size = os.path.getsize(cand_path)
    except OSError as e:
        raise Invalid("cannot read submission: %s" % e)
    if size > MAX_SOURCE_BYTES:
        raise Invalid("submission larger than %d bytes" % MAX_SOURCE_BYTES)
    try:
        with open(cand_path, "rb") as f:
            raw = f.read(MAX_SOURCE_BYTES + 1)
    except OSError as e:
        raise Invalid("cannot read submission: %s" % e)
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Invalid("submission is not UTF-8 text")
    if "\x00" in text:
        raise Invalid("submission contains NUL bytes")

    lines = _split_lines(text)
    s, e = _find_markers(lines)
    if s is None:
        raise Invalid("submission must contain exactly one '%s' line followed by one '%s' line"
                      % (START_MARK, END_MARK))
    try:
        same_prefix = _code_tokens("\n".join(lines[:s]) + "\n") == spec.prefix_tokens
        same_suffix = _code_tokens("\n".join(lines[e + 1:]) + "\n") == spec.suffix_tokens
    except (tokenize.TokenError, SyntaxError, IndentationError, ValueError) as ex:
        raise Invalid("code outside the EVOLVE block does not tokenize: %s" % ex)
    if not same_prefix:
        raise Invalid("code before EVOLVE-BLOCK-START was modified (only the EVOLVE block may change)")
    if not same_suffix:
        raise Invalid("code after EVOLVE-BLOCK-END was modified (only the EVOLVE block may change)")

    block = "\n".join(lines[s + 1:e]) + "\n"
    program = "\n".join(spec.prefix_lines + [START_MARK]) + "\n" + block + \
        "\n".join([END_MARK] + spec.suffix_lines)
    if not program.endswith("\n"):
        program += "\n"
    compile_check(block, program)
    return program


COMPILE_CHECK = r"""
import json, sys
data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
res = {"ok": True}
# the block must be self-contained: no open string/bracket/continuation that would swallow the suffix
for stage, src, fname in (("block", data["block"], "<EVOLVE-BLOCK>"), ("program", data["program"], "initial_program.py")):
    try:
        compile(src, fname, "exec", dont_inherit=True)
    except BaseException as ex:
        msg = "%s: %s" % (type(ex).__name__, ex)
        res = {"ok": False, "stage": stage, "error": msg[:200]}
        break
sys.stdout.write(json.dumps(res))
"""


def compile_check(block, program):
    """Byte-compiles (never runs) the block alone and the spliced program, in a throw-away interpreter so that a
    source file crafted to crash the compiler cannot take the evaluator down."""
    payload = json.dumps({"block": block, "program": program}).encode("utf-8")
    try:
        p = subprocess.run([sys.executable, "-I", "-B", "-c", COMPILE_CHECK], input=payload, capture_output=True,
                           timeout=120, env=_child_env(tempfile.gettempdir()), cwd=tempfile.gettempdir())
    except subprocess.TimeoutExpired:
        raise Invalid("compiling the submission took more than 120 s")
    if p.returncode != 0:
        if p.returncode < 0:
            raise Invalid("the Python compiler crashed on the submission (signal %d)" % -p.returncode)
        raise InternalError("compile check failed: %s" % p.stderr.decode("utf-8", "replace")[-500:])
    try:
        res = json.loads(p.stdout.decode("utf-8"))
    except ValueError:
        raise InternalError("compile check produced no verdict")
    if not res.get("ok"):
        if res.get("stage") == "block":
            raise Invalid("EVOLVE block does not compile on its own: %s" % res.get("error"))
        raise Invalid("program does not compile: %s" % res.get("error"))


def _short(ex, n=200):
    s = "%s: %s" % (type(ex).__name__, ex)
    return s if len(s) <= n else s[:n] + "..."


# ----------------------------------------------------------------------------------------------------------------
# Workload relabeling (an isomorphic copy: same cost for corresponding schedules)
# ----------------------------------------------------------------------------------------------------------------
def relabel(txns, rng, identity=False):
    """Returns (json_text, order) where relabeled txn j is original txn order[j] with keys renamed."""
    n = len(txns)
    keys = sorted({op.split("-")[1] for t in txns for op in t.split(" ") if op != "*"}, key=int)
    new_keys = list(keys)
    order = list(range(n))
    if not identity:
        rng.shuffle(new_keys)
        rng.shuffle(order)
    kmap = dict(zip(keys, new_keys))

    def rename(t):
        out = []
        for op in t.split(" "):
            if op == "*":
                out.append(op)
            else:
                typ, key = op.split("-")
                out.append("%s-%s" % (typ, kmap[key]))
        return " ".join(out)

    body = ", ".join('"txn%d":"%s"' % (j, rename(txns[order[j]])) for j in range(n))
    return "{" + body + "}", order


def workloads_module(doc, texts):
    parts = ['"""%s"""\n' % doc.replace('"""', "'''")]
    for name, text in zip(WORKLOAD_NAMES, texts):
        parts.append("\n%s = %r\n" % (name, text))
    return "".join(parts)


# ----------------------------------------------------------------------------------------------------------------
# Trusted harness, executed in the child interpreter BEFORE any candidate code.
# ----------------------------------------------------------------------------------------------------------------
HARNESS = r'''
import os, sys

def _main():
    import json, operator, importlib.util, ctypes, resource, traceback
    cfg = json.loads(sys.argv[1])
    fd = cfg["fd"]
    sandbox = cfg["sandbox"]
    _write, _dumps = os.write, json.dumps

    def send(tag, payload):
        msg = tag + b"%012d" % len(payload) + payload
        view = memoryview(msg)
        while len(view):
            view = view[_write(fd, view):]

    # ---- import path: sandbox first, then the interpreter's own path, then the evaluator's site dirs
    path = [sandbox] + [p for p in sys.path if p and p != sandbox]
    for p in cfg["extra_path"]:
        if p not in path:
            path.append(p)
    sys.path[:] = path
    os.chdir(sandbox)

    # ---- resource limits
    status = {}
    for name, value in (("RLIMIT_CORE", 0), ("RLIMIT_FSIZE", cfg["fsize"])):
        try:
            lim = getattr(resource, name)
            soft, hard = resource.getrlimit(lim)
            v = value if hard == resource.RLIM_INFINITY else min(value, hard)
            resource.setrlimit(lim, (v, v))
        except Exception as e:
            status[name] = repr(e)

    # ---- private user + PID namespace (best effort): the program runs as PID 1 of its own namespace, so it can
    #      neither name nor signal the evaluator, and everything it spawns dies with it. This process stays
    #      outside as a plain waiter that never runs candidate code.
    status["pidns"] = "off"
    if cfg["pidns"]:
        try:
            uid, gid = os.getuid(), os.getgid()
            libc0 = ctypes.CDLL(None, use_errno=True)

            def unshare(flags):
                if hasattr(os, "unshare"):
                    os.unshare(flags)
                elif libc0.unshare(ctypes.c_int(flags)) != 0:
                    raise OSError(ctypes.get_errno(), "unshare failed")

            # CLONE_NEWUSER | CLONE_NEWPID, plus CLONE_NEWNS for a private /dev/shm when allowed
            try:
                unshare(0x10000000 | 0x20000000 | 0x00020000)
                newns = True
            except OSError:
                unshare(0x10000000 | 0x20000000)
                newns = False
            for fname, text in (("setgroups", "deny"), ("uid_map", "%d %d 1" % (uid, uid)),
                                ("gid_map", "%d %d 1" % (gid, gid))):
                try:
                    with open("/proc/self/" + fname, "w") as f:
                        f.write(text)
                except OSError:
                    pass
            # a fresh tmpfs on /dev/shm (multiprocessing semaphores live there): nothing written there survives
            # the run or is shared with other runs / evaluations
            status["shm"] = "shared"
            if newns and os.path.isdir("/dev/shm"):
                libc0.mount.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_ulong,
                                        ctypes.c_char_p]
                MS_NOSUID, MS_NODEV, MS_REC, MS_PRIVATE = 2, 4, 16384, 1 << 18
                if libc0.mount(b"none", b"/", None, MS_REC | MS_PRIVATE, None) == 0 and \
                        libc0.mount(b"tmpfs", b"/dev/shm", b"tmpfs", MS_NOSUID | MS_NODEV,
                                    b"size=%d,mode=1777" % cfg["shm_size"]) == 0:
                    status["shm"] = "private"
            pid = os.fork()
            if pid:
                while True:
                    try:
                        _, st = os.waitpid(pid, 0)
                        break
                    except InterruptedError:
                        continue
                os._exit(0)
            status["pidns"] = "on (pid %d)" % os.getpid()
        except Exception as e:
            status["pidns"] = "unavailable: %r" % (e,)

    # ---- Landlock (best effort): read/execute everywhere, write only in the sandbox, /dev and /dev/shm,
    #      no TCP bind/connect; ptrace of processes outside the sandbox is denied by Landlock itself.
    status["landlock"] = "off"
    if cfg["landlock"]:
        try:
            libc = ctypes.CDLL(None, use_errno=True)
            libc.syscall.restype = ctypes.c_long
            SYS_CREATE, SYS_ADD, SYS_RESTRICT = 444, 445, 446
            abi = libc.syscall(ctypes.c_long(SYS_CREATE), None, ctypes.c_size_t(0), ctypes.c_uint32(1))
            if abi < 1:
                raise OSError(ctypes.get_errno(), "landlock unavailable")
            fs_all = (1 << 13) - 1
            if abi >= 2: fs_all |= 1 << 13          # REFER
            if abi >= 3: fs_all |= 1 << 14          # TRUNCATE
            if abi >= 5: fs_all |= 1 << 15          # IOCTL_DEV
            EXEC, WFILE, RFILE, RDIR = 1, 2, 4, 8
            file_rw = WFILE | RFILE | (fs_all & ((1 << 14) | (1 << 15)))

            class Attr(ctypes.Structure):
                _fields_ = [("fs", ctypes.c_uint64), ("net", ctypes.c_uint64), ("scoped", ctypes.c_uint64)]

            class PathBeneath(ctypes.Structure):
                _pack_ = 1
                _fields_ = [("allowed", ctypes.c_uint64), ("fd", ctypes.c_int32)]

            attr = Attr(fs_all, 3 if abi >= 4 else 0, 3 if abi >= 6 else 0)
            sizes = [24, 16, 8] if abi >= 6 else ([16, 8] if abi >= 4 else [8])
            rfd = -1
            for size in sizes:
                if size <= 16: attr.scoped = 0
                if size <= 8: attr.net = 0
                rfd = libc.syscall(ctypes.c_long(SYS_CREATE), ctypes.byref(attr), ctypes.c_size_t(size),
                                   ctypes.c_uint32(0))
                if rfd >= 0:
                    break
            if rfd < 0:
                raise OSError(ctypes.get_errno(), "landlock_create_ruleset failed")
            rules = [("/", RFILE | RDIR | EXEC), ("/dev", file_rw | RDIR), ("/dev/shm", fs_all),
                     (sandbox, fs_all)]
            for p, allowed in rules:
                if not os.path.isdir(p):
                    continue
                pfd = os.open(p, os.O_PATH | os.O_CLOEXEC)
                try:
                    rule = PathBeneath(allowed & fs_all, pfd)
                    if libc.syscall(ctypes.c_long(SYS_ADD), ctypes.c_int(rfd), ctypes.c_int(1),
                                    ctypes.byref(rule), ctypes.c_uint32(0)) != 0:
                        raise OSError(ctypes.get_errno(), "landlock_add_rule failed for %s" % p)
                finally:
                    os.close(pfd)
            if libc.prctl(ctypes.c_int(38), ctypes.c_ulong(1), ctypes.c_ulong(0), ctypes.c_ulong(0),
                          ctypes.c_ulong(0)) != 0:
                raise OSError(ctypes.get_errno(), "PR_SET_NO_NEW_PRIVS failed")
            if libc.syscall(ctypes.c_long(SYS_RESTRICT), ctypes.c_int(rfd), ctypes.c_uint32(0)) != 0:
                raise OSError(ctypes.get_errno(), "landlock_restrict_self failed")
            os.close(rfd)
            status["landlock"] = "abi%d size%d" % (abi, size)
        except Exception as e:
            status["landlock"] = "unavailable: %r" % (e,)

    send(b"R", _dumps(status).encode())     # the clock starts now: candidate code runs from here on

    try:
        spec = importlib.util.spec_from_file_location("initial_program", os.path.join(sandbox, "initial_program.py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules["initial_program"] = mod
        spec.loader.exec_module(mod)
        result = mod.get_random_costs()
        total, schedules = result
        out = []
        for s in schedules:
            seq = []
            for x in s:
                seq.append(operator.index(x))
                if len(seq) > cfg["max_len"]:
                    raise ValueError("schedule longer than %d" % cfg["max_len"])
            out.append(seq)
            if len(out) > 10:
                raise ValueError("more than 10 schedules returned")
        try:
            claimed = repr(total)[:100]
        except BaseException:
            claimed = "?"
        send(b"D", _dumps({"schedules": out, "claimed": claimed}).encode())
    except BaseException as e:
        try:
            tb = traceback.format_exception(type(e), e, e.__traceback__)
            msg = "%s: %s" % (type(e).__name__, str(e)[:300])
            send(b"E", _dumps({"error": msg, "traceback": "".join(tb)[-3000:]}).encode())
        except BaseException:
            send(b"E", b'{"error": "unprintable exception"}')
    finally:
        os._exit(0)

if __name__ == "__main__":      # not when re-imported as __mp_main__ by multiprocessing's "spawn"
    _main()
'''


# ----------------------------------------------------------------------------------------------------------------
# One run of the candidate program in a sandbox
# ----------------------------------------------------------------------------------------------------------------
def _child_env(sandbox):
    env = {"HOME": sandbox, "TMPDIR": sandbox, "TMP": sandbox, "TEMP": sandbox,
           "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"}
    for k in ("PATH", "LD_LIBRARY_PATH", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        if k in os.environ:
            env[k] = os.environ[k]
    env.setdefault("PATH", "/usr/local/bin:/usr/bin:/bin")
    return env


def _extra_path(cand_path):
    excluded = {os.path.dirname(os.path.abspath(__file__)), os.path.abspath(os.getcwd()),
                os.path.dirname(os.path.abspath(cand_path))}
    out = []
    for p in sys.path:
        if not p:
            continue
        ap = os.path.abspath(p)
        if ap in excluded or not os.path.exists(ap) or ap in out:
            continue
        out.append(ap)
    return out


def _rmtree(path):
    def onerror(func, p, exc):
        try:
            os.chmod(os.path.dirname(p), 0o700)
            os.chmod(p, 0o700)
            func(p)
        except Exception:
            pass
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=onerror)
    else:
        shutil.rmtree(path, onerror=onerror)
    if os.path.exists(path):
        shutil.rmtree(path, ignore_errors=True)


class RunFailure(Exception):
    pass


def run_once(program, wl_module, cand_path, opts):
    """Runs the program once. Returns (schedules, info) or raises Invalid / InternalError."""
    base = tempfile.mkdtemp(prefix="txn_eval_")
    sandbox = os.path.join(base, "sandbox")
    hdir = os.path.join(base, "harness")
    os.mkdir(sandbox, 0o700)
    os.mkdir(hdir, 0o700)
    res_r = out_r = None
    proc = None
    try:
        with open(os.path.join(sandbox, "initial_program.py"), "w", encoding="utf-8") as f:
            f.write(program)
        with open(os.path.join(sandbox, "txn_simulator.py"), "w", encoding="utf-8") as f:
            f.write(opts.spec.sources["txn_simulator.py"])
        with open(os.path.join(sandbox, "workloads.py"), "w", encoding="utf-8") as f:
            f.write(wl_module)
        hpath = os.path.join(hdir, "txn_harness.py")
        with open(hpath, "w", encoding="utf-8") as f:
            f.write(HARNESS)

        res_r, res_w = os.pipe()
        out_r, out_w = os.pipe()
        cfg = {"fd": res_w, "sandbox": sandbox, "extra_path": _extra_path(cand_path),
               "fsize": 1 << 30, "landlock": not opts.no_landlock, "pidns": not opts.no_pidns,
               "max_len": MAX_SCHEDULE_LEN, "shm_size": 2 << 30}
        cmd = [sys.executable, "-I", "-B", hpath, json.dumps(cfg)]
        spawn_at = time.monotonic()
        try:
            proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=out_w, stderr=out_w,
                                    pass_fds=(res_w,), cwd=sandbox, env=_child_env(sandbox),
                                    start_new_session=True, close_fds=True)
        finally:
            os.close(res_w)
            os.close(out_w)
        os.set_blocking(res_r, False)
        os.set_blocking(out_r, False)

        poller = select.poll()
        poller.register(res_r, select.POLLIN)
        poller.register(out_r, select.POLLIN)
        open_fds = {res_r, out_r}
        rbuf = bytearray()
        tail = bytearray()
        result_bytes = 0
        ready_at = None
        status = None
        final = None
        outcome = None
        last_mem = 0.0
        peak_rss = 0

        def drain(fd):
            nonlocal result_bytes, tail
            while True:
                try:
                    chunk = os.read(fd, 65536)
                except BlockingIOError:
                    return True
                except OSError:
                    chunk = b""
                if not chunk:
                    return False
                if fd == res_r:
                    result_bytes += len(chunk)
                    if result_bytes > MAX_RESULT_BYTES:
                        raise RunFailure("result stream larger than %d bytes" % MAX_RESULT_BYTES)
                    rbuf.extend(chunk)
                else:
                    tail.extend(chunk)
                    if len(tail) > 4 * OUTPUT_TAIL_BYTES:
                        del tail[:-OUTPUT_TAIL_BYTES]

        def parse():
            nonlocal ready_at, status, final
            while final is None and len(rbuf) >= 13:
                tag = bytes(rbuf[0:1])
                ln = bytes(rbuf[1:13])
                if tag not in (b"R", b"D", b"E") or not ln.isdigit():
                    raise RunFailure("malformed result stream (written to by the program?)")
                n = int(ln)
                if n > MAX_RESULT_BYTES:
                    raise RunFailure("result stream larger than %d bytes" % MAX_RESULT_BYTES)
                if len(rbuf) < 13 + n:
                    return
                payload = bytes(rbuf[13:13 + n])
                del rbuf[:13 + n]
                if tag == b"R":
                    if ready_at is not None:
                        raise RunFailure("malformed result stream (duplicate start marker)")
                    ready_at = time.monotonic()
                    try:
                        status = json.loads(payload.decode("utf-8"))
                    except Exception:
                        status = {"raw": payload[:200].decode("utf-8", "replace")}
                else:
                    if ready_at is None:
                        raise RunFailure("malformed result stream (no start marker)")
                    final = (tag, payload, time.monotonic())

        try:
            while True:
                now = time.monotonic()
                if ready_at is None:
                    deadline = spawn_at + STARTUP_LIMIT
                else:
                    deadline = ready_at + opts.time_limit + GRACE
                if now >= deadline:
                    outcome = "timeout"
                    break
                wait_ms = int(max(1, min(500, (deadline - now) * 1000)))
                for fd, _ev in poller.poll(wait_ms):
                    if fd in open_fds and not drain(fd):
                        poller.unregister(fd)
                        open_fds.discard(fd)
                parse()
                if final is not None:
                    break
                if proc.poll() is not None:
                    for fd in list(open_fds):
                        drain(fd)
                    parse()
                    if final is None:
                        outcome = "exited"
                    break
                if time.monotonic() - last_mem >= 1.0:
                    last_mem = time.monotonic()
                    rss = tree_rss(proc.pid)
                    peak_rss = max(peak_rss, rss)
                    if rss > opts.mem_limit:
                        outcome = "memory"
                        break
        except RunFailure as ex:
            outcome = "failure:%s" % ex

        end_at = time.monotonic()
        # stop everything the program left behind
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
        try:
            proc.kill()
        except OSError:
            pass
        proc.wait()
        if not kill_all_descendants():
            log("WARNING: could not kill all candidate processes")
        for fd in list(open_fds):
            try:
                drain(fd)
            except RunFailure:
                pass

        out_tail = bytes(tail[-OUTPUT_TAIL_BYTES:]).decode("utf-8", "replace")
        st = status or {}
        info = {"landlock": st.get("landlock"), "pidns": st.get("pidns"), "shm": st.get("shm"),
                "peak_rss_mb": round(peak_rss / 2 ** 20, 1),
                "elapsed": round(((final[2] if final else end_at) - ready_at), 2) if ready_at else None}
        if opts.verbose and out_tail.strip():
            log("program output (tail):\n" + out_tail.rstrip()[-2000:])

        if ready_at is None:
            if outcome and outcome.startswith("failure:"):
                raise Invalid(outcome[len("failure:"):])
            raise InternalError("harness failed to start (outcome=%s, exit=%s): %s"
                                % (outcome, proc.returncode, out_tail[-1500:]))
        if outcome == "timeout":
            raise Invalid("time limit exceeded (%.0f s)" % opts.time_limit)
        if outcome == "memory":
            raise Invalid("memory limit exceeded (%.1f GiB for the process tree)" % (opts.mem_limit / 2 ** 30))
        if outcome and outcome.startswith("failure:"):
            raise Invalid(outcome[len("failure:"):])
        if final is None:
            raise Invalid("program terminated without returning from get_random_costs() (exit code %s)"
                          % proc.returncode)
        tag, payload, _ = final
        try:
            data = json.loads(payload.decode("utf-8"))
        except Exception:
            raise Invalid("malformed result payload")
        if tag == b"E":
            err = data.get("error") if isinstance(data, dict) else None
            if opts.verbose and isinstance(data, dict) and data.get("traceback"):
                log("candidate traceback:\n" + str(data["traceback"]))
            raise Invalid("get_random_costs() raised %s" % str(err)[:300])
        if not isinstance(data, dict) or not isinstance(data.get("schedules"), list):
            raise Invalid("malformed result payload")
        info["claimed"] = str(data.get("claimed"))[:100]
        return data["schedules"], info
    finally:
        if proc is not None and proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                pass
            try:
                proc.kill()
                proc.wait()
            except OSError:
                pass
        kill_all_descendants()
        for fd in (res_r, out_r):
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
        _rmtree(base)


# ----------------------------------------------------------------------------------------------------------------
# Verification
# ----------------------------------------------------------------------------------------------------------------
def check_schedules(spec, schedules, rel_texts, orders):
    if len(schedules) != len(WORKLOAD_NAMES):
        raise Invalid("get_random_costs() returned %d schedules, expected %d" % (len(schedules), len(WORKLOAD_NAMES)))
    makespans = []
    for i, (s, rel_text, order) in enumerate(zip(schedules, rel_texts, orders)):
        n = len(order)
        if not isinstance(s, list) or any(type(x) is not int for x in s):
            raise Invalid("schedule %d is not a list of integers" % (i + 1))
        if len(s) != n or sorted(s) != list(range(n)):
            raise Invalid("schedule %d is not a permutation of the %d transaction ids 0..%d (length %d, %d distinct)"
                          % (i + 1, n, n - 1, len(s), len(set(s))))
        rel_cost = spec.cost(spec.new_workload(rel_text), s)
        orig_cost = spec.cost(spec.orig_wl[i], [order[j] for j in s])
        if rel_cost != orig_cost:  # cannot happen: the cost model is invariant under relabeling
            log("WARNING: relabeled cost %r != original cost %r for workload %d" % (rel_cost, orig_cost, i + 1))
        if not isinstance(orig_cost, int) or orig_cost < 0:
            raise InternalError("cost model returned %r" % (orig_cost,))
        makespans.append(orig_cost)
    return makespans


# ----------------------------------------------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------------------------------------------
def evaluate(opts):
    t0 = time.monotonic()
    program = build_program(opts.spec, opts.candidate)
    rng = random.Random(opts.seed) if opts.seed is not None else random.Random(secrets.randbits(256))
    run_totals, per_wl = [], []
    infos = []
    for r in range(opts.runs):
        elapsed = time.monotonic() - t0
        if r > 0 and elapsed + opts.time_limit + GRACE + 60 > GLOBAL_BUDGET:
            log("global time budget reached after %d runs" % r)
            break
        rel_texts, orders = [], []
        for _, _, txns in opts.spec.workloads:
            text, order = relabel(txns, rng, identity=opts.identity_workloads)
            rel_texts.append(text)
            orders.append(order)
        wl_module = workloads_module(opts.spec.workloads_doc, rel_texts)
        try:
            schedules, info = run_once(program, wl_module, opts.candidate, opts)
            makespans = check_schedules(opts.spec, schedules, rel_texts, orders)
        except Invalid as ex:
            raise Invalid("run %d/%d: %s" % (r + 1, opts.runs, ex))
        total = sum(makespans)
        info["makespans"] = makespans
        infos.append(info)
        log("run %d/%d: makespans %s total %d elapsed %ss landlock=%s pidns=%s shm=%s peak_rss=%sMB claimed=%s"
            % (r + 1, opts.runs, makespans, total, info["elapsed"], info["landlock"], info["pidns"], info["shm"],
               info["peak_rss_mb"],
               info.get("claimed")))
        run_totals.append(total)
        per_wl.append(makespans)
    k = len(run_totals)
    mean_total = sum(run_totals) / k
    if mean_total == int(mean_total):
        mean_total = int(mean_total)
    score = 1000000.0 / (1.0 + mean_total)
    wl_means = [round(sum(m[i] for m in per_wl) / k, 3) for i in range(len(WORKLOAD_NAMES))]
    reason = ("ok: %d run(s) on relabeled workloads; run totals %s; mean per-workload makespans %s"
              % (k, run_totals, wl_means))
    return {"valid": True, "total_makespan": mean_total, "score": score, "reason": reason}


def emit(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def parse_args(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("candidate", help="path to the submitted initial_program.py")
    ap.add_argument("--spec", default=None, help="task directory (default: $TXN_SPEC)")
    ap.add_argument("--runs", type=int, default=N_RUNS, help="number of runs (default %d)" % N_RUNS)
    ap.add_argument("--time-limit", type=float, default=TIME_LIMIT, help="seconds per run (testing only)")
    ap.add_argument("--mem-limit-mb", type=float, default=MEM_LIMIT / 2 ** 20, help="testing only")
    ap.add_argument("--seed", type=int, default=None, help="fixed relabeling seed (testing only)")
    ap.add_argument("--identity-workloads", action="store_true", help="do not relabel (debugging only)")
    ap.add_argument("--no-landlock", action="store_true", help="disable the filesystem sandbox (debugging only)")
    ap.add_argument("--no-pidns", action="store_true", help="do not use a private PID namespace (debugging only)")
    ap.add_argument("-v", "--verbose", action="store_true")
    opts = ap.parse_args(argv)
    opts.mem_limit = int(opts.mem_limit_mb * 2 ** 20)
    if opts.runs < 1:
        ap.error("--runs must be >= 1")
    return opts


def main(argv=None):
    opts = parse_args(sys.argv[1:] if argv is None else argv)

    def on_term(signum, frame):
        raise InternalError("evaluator received signal %d" % signum)

    signal.signal(signal.SIGTERM, on_term)
    _prctl(PR_SET_CHILD_SUBREAPER, 1)
    _prctl(PR_SET_DUMPABLE, 0)
    try:
        spec_dir = opts.spec or os.environ.get("TXN_SPEC")
        if not spec_dir:
            raise InternalError("TXN_SPEC is not set")
        opts.spec = Spec(spec_dir)
        opts.candidate = os.path.abspath(opts.candidate)
        result = evaluate(opts)
    except Invalid as ex:
        result = {"valid": False, "total_makespan": None, "score": None, "reason": str(ex)}
    except (InternalError, Exception) as ex:
        kill_all_descendants()
        log("internal error:\n" + traceback.format_exc())
        emit({"valid": False, "total_makespan": None, "score": None, "reason": "evaluator error: %s" % _short(ex)})
        return 2
    finally:
        kill_all_descendants()
    emit(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
