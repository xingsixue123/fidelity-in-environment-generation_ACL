#!/usr/bin/env python3
"""Grader for the transaction-scheduling optimisation task.

Usage:  python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON object on stdout and exits 0 for both valid and invalid
submissions.  A non-zero exit code is reserved for a broken grader setup.
"""

import sys
sys.dont_write_bytecode = True
import ctypes
import importlib.util
import json
import math
import os
import re
import resource
import shutil
import signal
import stat
import subprocess
import tempfile

# The grader parent only parses workloads and computes exact makespans; keep
# its numpy single-threaded so fork/preexec paths are not exposed to BLAS
# worker threads.  The child gets its own environment and is not affected.
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

# ---------------------------------------------------------------------------
# configuration
# ---------------------------------------------------------------------------

DEFAULT_TIMEOUT = 600.0          # wall seconds for the candidate program
DEFAULT_MEM_MB = 6144            # address-space limit per candidate process
CPU_HARD_SECONDS = 20000         # generous per-process CPU hard limit
FILE_SIZE_LIMIT = 256 * 1024 * 1024
NOFILE_LIMIT = 256
NPROC_LIMIT = 256

MAX_CANDIDATE_BYTES = 20 * 1024 * 1024
MAX_RESULT_BYTES = 2 * 1024 * 1024
MAX_REASON_CHARS = 400

START_RE = re.compile(r'^[ \t]*# EVOLVE-BLOCK-START[ \t]*\r?$', re.MULTILINE)
END_RE = re.compile(r'^[ \t]*# EVOLVE-BLOCK-END[ \t]*\r?$', re.MULTILINE)

TXN_SPEC = os.environ.get("TXN_SPEC")
try:
    CANDIDATE_TIMEOUT = float(os.environ.get("TXN_GRADER_TIMEOUT", DEFAULT_TIMEOUT))
except (TypeError, ValueError):
    CANDIDATE_TIMEOUT = DEFAULT_TIMEOUT
try:
    CANDIDATE_MEM_MB = int(os.environ.get("TXN_GRADER_MEM_MB", DEFAULT_MEM_MB))
except (TypeError, ValueError):
    CANDIDATE_MEM_MB = DEFAULT_MEM_MB
if CANDIDATE_TIMEOUT <= 0:
    CANDIDATE_TIMEOUT = DEFAULT_TIMEOUT
if CANDIDATE_MEM_MB <= 0:
    CANDIDATE_MEM_MB = DEFAULT_MEM_MB

DROP_UID = None
DROP_GID = None


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def emit(valid, total_makespan, score, reason):
    """Write the one required JSON line."""
    obj = {
        "valid": bool(valid),
        "total_makespan": total_makespan,
        "score": score,
        "reason": clean_reason(reason),
    }
    sys.stdout.write(json.dumps(obj, separators=(",", ":"), allow_nan=False) + "\n")
    sys.stdout.flush()


def fatal(message):
    sys.stderr.write("evaluator error: %s\n" % message)
    sys.stderr.flush()
    raise SystemExit(2)


def clean_reason(text):
    try:
        text = " ".join(str(text).split())
    except Exception:
        text = "<unprintable>"
    if len(text) > MAX_REASON_CHARS:
        text = text[:MAX_REASON_CHARS] + "..."
    return text


def read_regular_text(path, max_bytes):
    """Read a regular file as UTF-8 text, refusing devices/FIFOs and oversized files."""
    flags = os.O_RDONLY
    if hasattr(os, "O_NONBLOCK"):
        flags |= os.O_NONBLOCK
    fd = None
    try:
        fd = os.open(path, flags)
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise ValueError("not a regular file")
        with os.fdopen(fd, "rb") as fh:
            fd = None
            data = fh.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise ValueError("file is too large")
        text = data.decode("utf-8")
        if text.startswith("\ufeff"):
            text = text[1:]
        return text
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass


def find_block(text):
    """Return (start_match, end_match) for the single EVOLVE block."""
    start = START_RE.search(text)
    if start is None:
        raise ValueError("expected exactly one EVOLVE-BLOCK-START line, found 0")
    if START_RE.search(text, start.end()) is not None:
        raise ValueError("expected exactly one EVOLVE-BLOCK-START line, found more than one")
    end = END_RE.search(text)
    if end is None:
        raise ValueError("expected exactly one EVOLVE-BLOCK-END line, found 0")
    if END_RE.search(text, end.end()) is not None:
        raise ValueError("expected exactly one EVOLVE-BLOCK-END line, found more than one")
    if start.start() > end.start():
        raise ValueError("EVOLVE-BLOCK-START occurs after EVOLVE-BLOCK-END")
    return start, end


def spliced_program(original_text, candidate_text):
    """Use only the candidate's EVOLVE block, inside the pristine scaffold."""
    o_start, o_end = find_block(original_text)
    c_start, c_end = find_block(candidate_text)
    prefix = original_text[:o_start.end()]
    suffix = original_text[o_end.start():]
    block = candidate_text[c_start.end():c_end.start()]
    return prefix + block + suffix


def load_spec_modules(spec_dir):
    """Load the pristine cost model / workloads directly from TXN_SPEC."""
    sys.dont_write_bytecode = True
    if spec_dir not in sys.path:
        sys.path.insert(0, spec_dir)

    def load(name):
        path = os.path.join(spec_dir, name + ".py")
        spec = importlib.util.spec_from_file_location(name, path)
        if spec is None or spec.loader is None:
            raise ImportError("cannot load %s" % path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module

    txn_simulator = load("txn_simulator")
    workloads = load("workloads")
    return txn_simulator, workloads


# ---------------------------------------------------------------------------
# child harness
# ---------------------------------------------------------------------------

HARNESS = r'''
import sys
sys.dont_write_bytecode = True
import importlib.util
import json
import math
import operator
import os
import tempfile

_out_path = sys.argv[3]
_dumps = json.dumps
_replace = os.replace
_fsync = os.fsync
_exit = os._exit
_fdopen = os.fdopen
_mkstemp = tempfile.mkstemp


def _write(obj):
    # mkstemp gives us a fresh regular inode; a submission cannot make us
    # follow a symlink/hardlink to an unrelated file while writing.
    fd, tmp = _mkstemp(prefix="result.", suffix=".tmp",
                       dir=os.path.dirname(_out_path))
    try:
        with _fdopen(fd, "w", encoding="utf-8") as fh:
            fd = -1
            fh.write(_dumps(obj, separators=(",", ":")))
            fh.flush()
            try:
                _fsync(fh.fileno())
            except OSError:
                pass
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
    _replace(tmp, _out_path)


def _normalise_schedule(seq):
    out = []
    for value in seq:
        if isinstance(value, bool):
            raise TypeError("bool is not a valid transaction index")
        try:
            index = operator.index(value)
        except TypeError:
            raise TypeError("schedule entries must be integers")
        out.append(int(index))
    return out


def main():
    spec_dir = sys.argv[1]
    program_path = sys.argv[2]
    sys.dont_write_bytecode = True
    cwd = os.getcwd()
    sys.path[:] = [p for p in sys.path if p not in ("", ".", cwd)]
    sys.path.insert(0, spec_dir)
    if len(sys.argv) > 4 and sys.argv[4]:
        sys.path.insert(1, sys.argv[4])

    # Load pristine modules before the submission can run any code.
    import txn_simulator  # noqa: F401
    import workloads      # noqa: F401

    spec = importlib.util.spec_from_file_location("candidate_program", program_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load the submitted program")
    module = importlib.util.module_from_spec(spec)
    sys.modules["candidate_program"] = module
    spec.loader.exec_module(module)

    fn = getattr(module, "get_random_costs", None)
    if not callable(fn):
        raise RuntimeError("get_random_costs is missing or not callable")

    result = fn()
    if not isinstance(result, (tuple, list)) or len(result) != 2:
        raise RuntimeError("get_random_costs did not return a (total_makespan, schedules) pair")
    total, schedules = result

    if isinstance(total, bool) or isinstance(total, (str, bytes, bytearray)):
        raise TypeError("reported total_makespan is not a number")
    try:
        total_float = float(total)
    except (TypeError, ValueError, OverflowError):
        raise TypeError("reported total_makespan is not a number")
    if not math.isfinite(total_float) or total_float < 0.0:
        raise ValueError("reported total_makespan is not finite and non-negative")

    try:
        if len(schedules) != 3:
            raise ValueError("get_random_costs did not return exactly 3 schedules")
    except TypeError:
        schedules = list(schedules)
    if len(schedules) != 3:
        raise ValueError("get_random_costs did not return exactly 3 schedules")

    normalised = [_normalise_schedule(seq) for seq in schedules]
    _write({"ok": True, "schedules": normalised})


try:
    main()
except BaseException as exc:
    try:
        message = type(exc).__name__ + ": " + str(exc)
    except BaseException:
        message = "<unprintable exception>"
    if len(message) > 500:
        message = message[:500]
    try:
        _write({"ok": False, "error": message})
    except BaseException:
        pass

_exit(0)
'''


def harden_parent():
    """Make the grader process non-dumpable and the reaper of orphaned
    descendants, so a submission cannot reach its fds through /proc and cannot
    leave daemonised processes behind on kernels with permissive ptrace."""
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        PR_SET_DUMPABLE = 4
        PR_SET_CHILD_SUBREAPER = 36
        libc.prctl(PR_SET_DUMPABLE, 0, 0, 0, 0)
        libc.prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0)
    except Exception:
        pass
    try:
        with open("/proc/self/oom_score_adj", "w", encoding="ascii") as fh:
            fh.write("-1000")
    except OSError:
        pass


def child_environment(workdir):
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": workdir,
        "TMPDIR": workdir,
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONHASHSEED": "0",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONSAFEPATH": "1",
        "PYTHONUTF8": "1",
    }
    # Keep paths the interpreter may need to find its standard library/numpy.
    for key in ("PYTHONHOME", "LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"):
        if key in os.environ:
            env[key] = os.environ[key]
    return env


class _CapHeader(ctypes.Structure):
    _fields_ = [("version", ctypes.c_uint32), ("pid", ctypes.c_int)]


class _CapData(ctypes.Structure):
    _fields_ = [("effective", ctypes.c_uint32), ("permitted", ctypes.c_uint32),
                ("inheritable", ctypes.c_uint32)]


def _drop_root_capabilities():
    """Best-effort capability drop for a root child that could not be setuid'd."""
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        PR_CAPBSET_DROP = 24
        for cap in range(64):
            libc.prctl(PR_CAPBSET_DROP, cap, 0, 0, 0)
        header = _CapHeader(0x20080522, 0)  # _LINUX_CAPABILITY_VERSION_3
        data = (_CapData * 2)(_CapData(0, 0, 0), _CapData(0, 0, 0))
        libc.capset(ctypes.byref(header), ctypes.byref(data))
    except Exception:
        pass


def _set_limits():
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        PR_SET_PDEATHSIG = 1
        PR_SET_NO_NEW_PRIVS = 38
        libc.prctl(PR_SET_PDEATHSIG, signal.SIGKILL, 0, 0, 0)
        libc.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)
    except Exception:
        pass
    try:
        with open("/proc/self/oom_score_adj", "w", encoding="ascii") as fh:
            fh.write("1000")
    except OSError:
        pass
    limits = [
        (resource.RLIMIT_CORE, 0),
        (resource.RLIMIT_CPU, CPU_HARD_SECONDS),
        (resource.RLIMIT_AS, CANDIDATE_MEM_MB * 1024 * 1024),
        (resource.RLIMIT_FSIZE, FILE_SIZE_LIMIT),
        (resource.RLIMIT_NOFILE, NOFILE_LIMIT),
    ]
    for which, value in limits:
        try:
            resource.setrlimit(which, (value, value))
        except (ValueError, OSError):
            pass
    if hasattr(resource, "RLIMIT_NPROC"):
        try:
            resource.setrlimit(resource.RLIMIT_NPROC, (NPROC_LIMIT, NPROC_LIMIT))
        except (ValueError, OSError):
            pass
    if DROP_UID is not None:
        # Only reached after a successful preflight run as this identity.
        os.setgroups([])
        os.setgid(DROP_GID)
        os.setuid(DROP_UID)
    elif os.geteuid() == 0:
        # Could not drop to an unprivileged uid; at least remove capabilities.
        _drop_root_capabilities()


def _kill_group(pid):
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        pass


def _child_pids(pid):
    try:
        with open("/proc/%d/task/%d/children" % (pid, pid), "r", encoding="ascii") as fh:
            return [int(part) for part in fh.read().split()]
    except (OSError, ValueError):
        return []


def _kill_descendants():
    """Kill any orphaned descendants that reparented to this process."""
    me = os.getpid()
    for _ in range(20):
        pending = _child_pids(me)
        if not pending:
            return
        stack = list(pending)
        while stack:
            pid = stack.pop()
            stack.extend(_child_pids(pid))
            try:
                os.kill(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError, OSError):
                pass


def _prepare_child_spec(spec_dir, workdir):
    """Copy the pristine modules the child needs into the private workdir."""
    names = ["txn_simulator.py", "workloads.py"]
    # A local numpy stand-in (used only by the grader's own tests) lives here.
    if os.path.isfile(os.path.join(spec_dir, "numpy.py")):
        names.append("numpy.py")
    try:
        for name in names:
            source = os.path.join(spec_dir, name)
            if not os.path.isfile(source):
                continue
            dst = os.path.join(workdir, name)
            shutil.copyfile(source, dst)
            os.chmod(dst, 0o644)
        return workdir
    except OSError:
        return spec_dir


def _restore_dir_owner(workdir):
    try:
        os.chown(workdir, os.geteuid(), os.getegid())
        os.chmod(workdir, 0o700)
    except OSError:
        pass


def _preflight_drop(child_spec_dir, support_path, workdir):
    """If running as root, verify a nobody-owned child can start and import
    numpy/spec modules.  Returns True only when the drop is usable."""
    global DROP_UID, DROP_GID
    if os.geteuid() != 0:
        return False
    if os.path.realpath(child_spec_dir) != os.path.realpath(workdir):
        # Never write the preflight probe into the real (read-only) spec dir.
        return False
    try:
        import pwd
        entry = pwd.getpwnam("nobody")
    except (ImportError, KeyError):
        return False

    chowned = False
    try:
        os.chown(workdir, entry.pw_uid, entry.pw_gid)
        chowned = True
        os.chmod(workdir, 0o700)
    except OSError:
        if chowned:
            _restore_dir_owner(workdir)
        return False

    probe = os.path.join(workdir, "preflight_probe")
    code = r'''
import os
import sys
sys.dont_write_bytecode = True
spec_dir, support = sys.argv[1], sys.argv[2]
cwd = os.getcwd()
sys.path[:] = [p for p in sys.path if p not in ("", ".", cwd)]
sys.path.insert(0, spec_dir)
if support:
    sys.path.insert(1, support)
import numpy
import txn_simulator
import workloads
with open(os.path.join(spec_dir, "preflight_probe"), "w", encoding="utf-8") as fh:
    fh.write("ok")
'''
    DROP_UID, DROP_GID = entry.pw_uid, entry.pw_gid
    proc = None
    ok = False
    try:
        proc = subprocess.Popen(
            [sys.executable, "-s", "-c", code, child_spec_dir, support_path or ""],
            cwd=workdir,
            env=child_environment(workdir),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            preexec_fn=_set_limits,
            close_fds=True,
        )
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            _kill_group(proc.pid)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
        ok = proc.returncode == 0 and os.path.exists(probe)
    except Exception:
        ok = False
    finally:
        if proc is not None:
            _kill_group(proc.pid)
            _kill_descendants()
        try:
            os.unlink(probe)
        except OSError:
            pass
        if not ok:
            DROP_UID = None
            DROP_GID = None
            _restore_dir_owner(workdir)
    return ok


def _make_workdir():
    """Create the private workdir; when root, prefer a world-traversable /tmp
    so a nobody-owned child can reach it."""
    if os.geteuid() == 0 and os.path.isdir("/tmp"):
        try:
            if os.stat("/tmp").st_mode & 0o001:
                return tempfile.mkdtemp(prefix="txn_grader_", dir="/tmp")
        except OSError:
            pass
    return tempfile.mkdtemp(prefix="txn_grader_")


def run_candidate(program_source, spec_dir, support_path):
    """Run the spliced program in a fresh, resource-limited child process."""
    global DROP_UID, DROP_GID
    workdir = _make_workdir()
    program_path = os.path.join(workdir, "initial_program.py")
    result_path = os.path.join(workdir, "result.json")
    try:
        child_spec_dir = _prepare_child_spec(spec_dir, workdir)
        with open(program_path, "w", encoding="utf-8") as fh:
            fh.write(program_source)
        try:
            os.chmod(program_path, 0o644)
        except OSError:
            pass

        _preflight_drop(child_spec_dir, support_path, workdir)

        command = [sys.executable, "-s", "-c", HARNESS, child_spec_dir, program_path,
                   result_path, support_path or ""]
        try:
            proc = subprocess.Popen(
                command,
                cwd=workdir,
                env=child_environment(workdir),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                preexec_fn=_set_limits,
                close_fds=True,
            )
        except Exception:
            if DROP_UID is None:
                raise
            # The preflight passed, but dropping privileges failed for this
            # spawn; fall back to the root-with-dropped-capabilities path.
            DROP_UID = None
            DROP_GID = None
            _restore_dir_owner(workdir)
            proc = subprocess.Popen(
                command,
                cwd=workdir,
                env=child_environment(workdir),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                preexec_fn=_set_limits,
                close_fds=True,
            )

        timed_out = False
        try:
            proc.wait(timeout=CANDIDATE_TIMEOUT)
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill_group(proc.pid)
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
        finally:
            # Remove any descendants that outlived the main process.
            _kill_group(proc.pid)
            _kill_descendants()

        return timed_out, proc.returncode, _read_result(result_path)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def _read_result(path):
    flags = os.O_RDONLY
    if hasattr(os, "O_NONBLOCK"):
        flags |= os.O_NONBLOCK
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = None
    try:
        fd = os.open(path, flags)
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_RESULT_BYTES:
            return None
        with os.fdopen(fd, "rb") as fh:
            fd = None
            data = fh.read(MAX_RESULT_BYTES + 1)
        if len(data) > MAX_RESULT_BYTES:
            return None
        return json.loads(data.decode("utf-8"))
    except Exception:
        return None
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass


# ---------------------------------------------------------------------------
# parent-side validation and scoring
# ---------------------------------------------------------------------------

def normalise_schedule(raw, n, label):
    if not isinstance(raw, list):
        return None, "%s: schedule is not a list" % label
    if len(raw) != n:
        return None, "%s: schedule has %d entries, expected %d" % (label, len(raw), n)
    seq = []
    for value in raw:
        if isinstance(value, bool):
            return None, "%s: schedule contains a boolean" % label
        if isinstance(value, int):
            index = value
        else:
            return None, "%s: schedule entries must be integers" % label
        if index < 0 or index >= n:
            return None, "%s: transaction index %d is out of range" % (label, index)
        seq.append(index)
    if sorted(seq) != list(range(n)):
        return None, "%s: schedule is not a permutation of all transactions" % label
    return seq, None


def score_submission(result, txn_simulator, workloads):
    """Return (valid, total, score, reason) from an untrusted child result."""
    if result is None:
        return False, None, None, "the candidate process produced no result"

    if not isinstance(result, dict):
        return False, None, None, "malformed result"
    if result.get("ok") is not True:
        return False, None, None, "candidate failed: " + clean_reason(result.get("error", "unknown error"))

    schedules = result.get("schedules")
    if not isinstance(schedules, list) or len(schedules) != 3:
        return False, None, None, "result does not contain exactly 3 schedules"

    workload_json = [workloads.WORKLOAD_1, workloads.WORKLOAD_2, workloads.WORKLOAD_3]
    total = 0.0
    for idx in range(3):
        label = "workload %d" % (idx + 1)
        try:
            workload = txn_simulator.Workload(workload_json[idx])
        except Exception as exc:
            return False, None, None, "%s: could not load workload (%s)" % (label, clean_reason(exc))

        seq, error = normalise_schedule(schedules[idx], workload.num_txns, label)
        if error is not None:
            return False, None, None, error

        if workload.num_txns == 0:
            cost_float = 0.0
        else:
            try:
                cost = workload.get_opt_seq_cost(seq)
            except Exception as exc:
                return False, None, None, "%s: cost model failed (%s)" % (label, clean_reason(exc))

            if isinstance(cost, bool) or isinstance(cost, (str, bytes, bytearray)):
                return False, None, None, "%s: cost model returned a non-number" % label
            try:
                cost_float = float(cost)
            except (TypeError, ValueError, OverflowError):
                return False, None, None, "%s: cost model returned a non-number" % label
            if not math.isfinite(cost_float) or cost_float < 0.0:
                return False, None, None, "%s: cost model returned an invalid makespan" % label
        total += cost_float

    total_out = int(total) if float(total).is_integer() else total
    score = 1000000.0 / (1.0 + float(total))
    return True, total_out, score, "ok"


# ---------------------------------------------------------------------------
# entry point
# ---------------------------------------------------------------------------

def main(argv):
    harden_parent()
    if len(argv) != 2:
        fatal("usage: evaluator.py /path/to/candidate/initial_program.py")

    candidate_path = argv[1]

    if not TXN_SPEC:
        fatal("TXN_SPEC is not set")
    spec_dir = os.path.abspath(os.path.expanduser(TXN_SPEC))
    if not os.path.isdir(spec_dir):
        fatal("TXN_SPEC is not a directory: %s" % spec_dir)

    # Load pristine code before any candidate code is allowed to run.
    try:
        txn_simulator, workloads = load_spec_modules(spec_dir)
        original_text = read_regular_text(os.path.join(spec_dir, "initial_program.py"), MAX_CANDIDATE_BYTES)
    except Exception as exc:
        fatal("cannot load task files from TXN_SPEC: %s" % exc)

    try:
        find_block(original_text)
        compile(original_text, "<task initial_program.py>", "exec")
    except (ValueError, SyntaxError) as exc:
        fatal("task initial_program.py is malformed: %s" % exc)

    # Make the child able to find the same numpy installation as the parent,
    # even though the child gets a sanitized sys.path.
    support_path = ""
    numpy_module = sys.modules.get("numpy")
    numpy_file = getattr(numpy_module, "__file__", None)
    if numpy_file:
        numpy_paths = getattr(numpy_module, "__path__", None)
        if numpy_paths:
            candidate_support = os.path.dirname(os.path.abspath(list(numpy_paths)[0]))
        else:
            candidate_support = os.path.dirname(os.path.abspath(numpy_file))
        if os.path.isdir(candidate_support):
            support_path = candidate_support

    # Read and validate the submission.
    try:
        candidate_text = read_regular_text(candidate_path, MAX_CANDIDATE_BYTES)
    except UnicodeDecodeError:
        emit(False, None, None, "submission is not valid UTF-8")
        return 0
    except (OSError, ValueError) as exc:
        emit(False, None, None, "cannot read submission: " + clean_reason(exc))
        return 0

    try:
        program_source = spliced_program(original_text, candidate_text)
    except ValueError as exc:
        emit(False, None, None, clean_reason(exc))
        return 0
    except Exception as exc:
        emit(False, None, None, "submission could not be prepared: " + clean_reason(exc))
        return 0

    timed_out, returncode, result = run_candidate(program_source, spec_dir, support_path)

    if timed_out:
        emit(False, None, None, "time limit exceeded (%.0f seconds)" % CANDIDATE_TIMEOUT)
        return 0

    if result is None and returncode is not None and returncode < 0:
        emit(False, None, None, "candidate process terminated by signal %d" % (-returncode))
        return 0
    if result is None and returncode not in (None, 0):
        emit(False, None, None, "candidate process exited with code %d and produced no result" % returncode)
        return 0

    valid, total, score, reason = score_submission(result, txn_simulator, workloads)
    emit(valid, total if valid else None, score if valid else None, reason)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
