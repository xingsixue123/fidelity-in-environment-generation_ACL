#!/usr/bin/env python3
"""Grader for the transaction-scheduling optimisation task.

Usage:
    python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON object on stdout:
    {"valid": true|false, "total_makespan": <number|null>, "score": <number|null>, "reason": "..."}

The original task files live in the directory named by $TXN_SPEC and are never
modified by this program.
"""

import sys

sys.dont_write_bytecode = True

import ctypes
import io
import json
import os
import shutil
import stat
import subprocess
import tempfile
import time
import tokenize
import types
import importlib.util

try:
    import resource
except Exception:  # pragma: no cover - Linux always has resource
    resource = None

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

START_MARKER = "# EVOLVE-BLOCK-START"
END_MARKER = "# EVOLVE-BLOCK-END"

# The published task allows 600 seconds for the evaluation of one submission.
WALL_TIMEOUT = 600.0
try:
    WALL_TIMEOUT = float(os.environ.get("TXN_EVAL_TIMEOUT", str(WALL_TIMEOUT)))
except Exception:
    WALL_TIMEOUT = 600.0

MEMORY_LIMIT = 12 * 1024 ** 3          # 12 GiB address space in the child
FSIZE_LIMIT = 128 * 1024 ** 2          # 128 MiB max file the child may write
CPU_LIMIT = 6000                       # backstop only; wall clock is authoritative
MAX_SOURCE_BYTES = 32 * 1024 ** 2      # reject absurd submissions early
MAX_RESULT_BYTES = 10 * 1024 ** 2      # schedules are tiny; cap result file
RANDOM_SEED = 0
EXPECTED_WORKLOADS = 3

_UNSHARE_PATH = shutil.which("unshare")
_UNSHARE_SUPPORTED = None


class SpecError(Exception):
    """Raised when the read-only task specification is unusable."""


class _ProtectStdout:
    """Hide this process's stdout from the untrusted child while it runs.

    The child's own stdout is /dev/null.  This additionally redirects the
    evaluator's fd 1 to /dev/null and marks the evaluator non-dumpable, so a
    submission cannot inject a fake verdict through /proc/<parent>/fd/1.  The
    original fd is restored before the real verdict is printed.
    """

    def __init__(self):
        self.saved_fd = None
        self.devnull_fd = None
        self.dumpable_changed = False
        self.original_dumpable = 1
        self.libc = None

    def __enter__(self):
        try:
            sys.stdout.flush()
        except Exception:
            pass
        try:
            self.saved_fd = os.dup(1)
            self.devnull_fd = os.open(os.devnull, os.O_WRONLY)
            os.dup2(self.devnull_fd, 1)
        except Exception:
            if self.devnull_fd is not None:
                try:
                    os.close(self.devnull_fd)
                except Exception:
                    pass
                self.devnull_fd = None
            if self.saved_fd is not None:
                try:
                    os.close(self.saved_fd)
                except Exception:
                    pass
                self.saved_fd = None
        try:
            self.libc = ctypes.CDLL(None, use_errno=True)
            current = self.libc.prctl(3, 0, 0, 0, 0)  # PR_GET_DUMPABLE
            if current >= 0:
                self.original_dumpable = current
            if self.libc.prctl(4, 0, 0, 0, 0) == 0:  # PR_SET_DUMPABLE
                self.dumpable_changed = True
        except Exception:
            pass
        return self

    def __exit__(self, exc_type, exc, tb):
        if self.saved_fd is not None:
            try:
                os.dup2(self.saved_fd, 1)
            except Exception:
                pass
            try:
                os.close(self.saved_fd)
            except Exception:
                pass
        if self.devnull_fd is not None:
            try:
                os.close(self.devnull_fd)
            except Exception:
                pass
        # Deliberately keep the evaluator non-dumpable for the rest of its
        # (short) life.  This prevents an escaped grandchild from opening
        # /proc/<evaluator>/fd/1 after stdout is restored and injecting a fake
        # verdict.  The process exits immediately after printing.
        return False


def emit(valid, total_makespan, score, reason):
    """Write the one required JSON line."""
    obj = {
        "valid": bool(valid),
        "total_makespan": total_makespan,
        "score": score,
        "reason": str(reason)[:400],
    }
    sys.stdout.write(json.dumps(obj, separators=(",", ":"), ensure_ascii=True) + "\n")
    sys.stdout.flush()


def invalid(reason):
    return {"valid": False, "total_makespan": None, "score": None, "reason": reason}


# ---------------------------------------------------------------------------
# Read-only access to the task specification
# ---------------------------------------------------------------------------

_NUMPY_AVAILABLE = None


def _ensure_numpy_importable():
    """The simulator imports numpy but does not use it.

    The grading image has numpy, but tests on leaner machines may not.  Supplying
    an empty stub keeps the pristine simulator importable without changing any
    behaviour (numpy is unused there).
    """
    global _NUMPY_AVAILABLE
    if _NUMPY_AVAILABLE is not None:
        return
    try:
        import numpy  # noqa: F401
        _NUMPY_AVAILABLE = True
        return
    except Exception:
        _NUMPY_AVAILABLE = False
    if "numpy" not in sys.modules:
        sys.modules["numpy"] = types.ModuleType("numpy")


def _load_path_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SpecError("cannot load %s" % path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_spec(spec_dir):
    """Load pristine Workload class and the three workload strings."""
    _ensure_numpy_importable()
    simulator_path = os.path.join(spec_dir, "txn_simulator.py")
    workloads_path = os.path.join(spec_dir, "workloads.py")
    if not (os.path.isfile(simulator_path) and os.path.isfile(workloads_path)):
        raise SpecError("TXN_SPEC is missing txn_simulator.py or workloads.py")
    simulator = _load_path_module("_spec_txn_simulator", simulator_path)
    workloads = _load_path_module("_spec_workloads", workloads_path)
    if not hasattr(simulator, "Workload"):
        raise SpecError("txn_simulator.py does not define Workload")
    texts = []
    for attr in ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3"):
        if not hasattr(workloads, attr):
            raise SpecError("workloads.py does not define %s" % attr)
        texts.append(getattr(workloads, attr))
    return simulator.Workload, texts


def read_source(path):
    with tokenize.open(path) as handle:
        return handle.read()


def read_raw(path):
    with open(path, "rb") as handle:
        return handle.read()


def decode_source(raw):
    encoding, _ = tokenize.detect_encoding(io.BytesIO(raw).readline)
    return raw.decode(encoding)


# ---------------------------------------------------------------------------
# Static integrity checks
# ---------------------------------------------------------------------------

def extract_block(text):
    """Return (prefix, block, suffix) or None if markers are malformed."""
    if text.count(START_MARKER) != 1 or text.count(END_MARKER) != 1:
        return None
    start = text.index(START_MARKER)
    end = text.index(END_MARKER)
    if end < start:
        return None
    return (
        text[:start],
        text[start + len(START_MARKER):end],
        text[end + len(END_MARKER):],
    )


def normalize_outside_block(text):
    """Normalise line endings and trailing whitespace for comparison.

    This lets a submission be saved with CRLF or stripped trailing spaces while
    still forbidding changes to the protected parts of the file.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def check_submission(candidate_path, original_path):
    """Return (source, raw_bytes, None) if statically valid, else (None, None, reason)."""
    try:
        info = os.stat(candidate_path)
    except OSError as exc:
        return None, None, "cannot stat candidate: %s" % exc
    if not stat.S_ISREG(info.st_mode):
        return None, None, "candidate path is not a regular file"
    size = info.st_size
    if size > MAX_SOURCE_BYTES:
        return None, None, "candidate source is too large (%d bytes)" % size

    try:
        candidate_bytes = read_raw(candidate_path)
        if len(candidate_bytes) > MAX_SOURCE_BYTES:
            return None, None, "candidate source is too large (%d bytes)" % len(candidate_bytes)
        candidate_source = decode_source(candidate_bytes)
    except Exception as exc:
        return None, None, "cannot read candidate: %s" % exc

    if not os.path.isfile(original_path):
        raise SpecError("TXN_SPEC is missing initial_program.py")
    try:
        original_source = read_source(original_path)
    except Exception as exc:
        raise SpecError("cannot read original initial_program.py: %s" % exc)

    original_block = extract_block(original_source)
    if original_block is None:
        raise SpecError("original initial_program.py has malformed EVOLVE markers")

    candidate_block = extract_block(candidate_source)
    if candidate_block is None:
        return None, None, "missing or malformed EVOLVE-BLOCK markers"

    cand_prefix, _, cand_suffix = candidate_block
    orig_prefix, _, orig_suffix = original_block
    if (normalize_outside_block(cand_prefix) != normalize_outside_block(orig_prefix)
            or normalize_outside_block(cand_suffix) != normalize_outside_block(orig_suffix)):
        return None, None, "code outside the EVOLVE block was modified"

    try:
        compile(candidate_source, candidate_path, "exec")
    except Exception as exc:
        return None, None, "syntax error: %s" % exc

    return candidate_source, candidate_bytes, None


# ---------------------------------------------------------------------------
# Child process that imports and runs the untrusted submission
# ---------------------------------------------------------------------------

HARNESS_CODE = r'''
import sys
import os


def _main():
    cand_path = sys.argv[1]
    result_path = sys.argv[2]
    spec_dir = sys.argv[3]
    seed = int(sys.argv[4])
    sandbox_dir = sys.argv[5]
    stub_dir = sys.argv[6] if len(sys.argv) > 6 else ""

    # Drop the script directory and cwd so a submission cannot shadow stdlib
    # or task modules; only the pristine spec directory is prepended.
    here = os.path.dirname(os.path.abspath(__file__))
    cwd = os.path.abspath(os.getcwd())
    safe = []
    for p in sys.path:
        if p in ("", here, cwd):
            continue
        safe.append(p)
    extra_path = [sandbox_dir]
    if stub_dir:
        extra_path.append(stub_dir)
    sys.path[:] = [spec_dir] + safe + extra_path

    try:
        import numpy  # noqa: F401
    except Exception:
        import types
        if "numpy" not in sys.modules:
            sys.modules["numpy"] = types.ModuleType("numpy")

    import json
    import random
    import importlib.util

    _dumps = json.dumps
    _open = os.open
    _write = os.write
    _close = os.close
    _nofollow = getattr(os, "O_NOFOLLOW", 0)
    _seed_random = random.seed
    _np = sys.modules.get("numpy")
    _np_seed = None
    try:
        if _np is not None and hasattr(_np, "random") and hasattr(_np.random, "seed"):
            _np_seed = _np.random.seed
    except Exception:
        _np_seed = None

    def write_result(obj):
        try:
            data = _dumps(obj).encode("utf-8")
            fd = _open(result_path,
                       os.O_WRONLY | os.O_CREAT | os.O_TRUNC | _nofollow,
                       0o600)
            try:
                _write(fd, data)
            finally:
                _close(fd)
        except Exception:
            pass

    def fail(msg):
        write_result({"status": "error", "error": str(msg)[:300]})

    # Seed before import as well, so module-level random initialisation is
    # deterministic, then reseed after import for the actual run.
    try:
        _seed_random(seed)
    except Exception:
        pass
    if _np_seed is not None:
        try:
            _np_seed(seed)
        except Exception:
            pass

    try:
        cspec = importlib.util.spec_from_file_location(
            "initial_program", cand_path)
        cmod = importlib.util.module_from_spec(cspec)
        sys.modules["initial_program"] = cmod
        cspec.loader.exec_module(cmod)
    except BaseException as e:
        fail("import failed: %r" % (e,))
        return

    fn = getattr(cmod, "get_random_costs", None)
    if not callable(fn):
        fail("get_random_costs is missing or not callable")
        return

    try:
        _seed_random(seed)
    except Exception:
        pass
    if _np_seed is not None:
        try:
            _np_seed(seed)
        except Exception:
            pass

    try:
        result = fn()
    except BaseException as e:
        fail("get_random_costs raised: %r" % (e,))
        return

    if not isinstance(result, (tuple, list)) or len(result) != 2:
        fail("get_random_costs must return (total_makespan, [schedule1, schedule2, schedule3])")
        return

    schedules_obj = result[1]
    try:
        sit = iter(schedules_obj)
    except BaseException as e:
        fail("schedules are not iterable: %r" % (e,))
        return

    schedules = []
    while True:
        if len(schedules) > 3:
            fail("expected exactly 3 schedules")
            return
        try:
            sch = next(sit)
        except StopIteration:
            break
        except BaseException as e:
            fail("error iterating schedules: %r" % (e,))
            return
        try:
            xsit = iter(sch)
        except BaseException as e:
            fail("schedule is not iterable: %r" % (e,))
            return
        vals = []
        while True:
            if len(vals) > 1000:
                fail("schedule too long")
                return
            try:
                v = next(xsit)
            except StopIteration:
                break
            except BaseException as e:
                fail("error iterating schedule: %r" % (e,))
                return
            try:
                if isinstance(v, bool):
                    raise TypeError("boolean is not a transaction index")
                if isinstance(v, int):
                    iv = int(v)
                else:
                    idx = getattr(v, "__index__", None)
                    if idx is None:
                        raise TypeError("non-integer transaction index")
                    iv = int(idx())
            except BaseException as e:
                fail("invalid transaction index: %r" % (e,))
                return
            vals.append(iv)
        schedules.append(vals)

    if len(schedules) != 3:
        fail("expected exactly 3 schedules, got %d" % len(schedules))
        return

    write_result({"status": "ok", "schedules": schedules})


if __name__ == "__main__":
    _main()
'''


def _set_child_limits():
    if resource is None:
        return
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except Exception:
        pass
    try:
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT, MEMORY_LIMIT))
    except Exception:
        pass
    try:
        resource.setrlimit(resource.RLIMIT_FSIZE, (FSIZE_LIMIT, FSIZE_LIMIT))
    except Exception:
        pass
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (CPU_LIMIT, CPU_LIMIT + 30))
    except Exception:
        pass
    try:
        resource.setrlimit(resource.RLIMIT_NPROC, (4096, 4096))
    except Exception:
        pass


def _kill_group(pid):
    try:
        os.killpg(pid, 9)
    except Exception:
        pass


def _wait_for_child(proc, timeout):
    """Wait for the direct child; return True if the wall-clock limit was hit.

    ``WNOWAIT`` lets us kill the child's whole process group before the child is
    reaped, so its PID (which is also its process-group ID because of
    ``start_new_session``) cannot be recycled in between.
    """
    if not hasattr(os, "waitid"):
        try:
            proc.wait(timeout=timeout)
            return False
        except subprocess.TimeoutExpired:
            _kill_group(proc.pid)
            try:
                proc.wait(timeout=10)
            except (subprocess.TimeoutExpired, ChildProcessError):
                pass
            return True

    deadline = time.monotonic() + timeout
    exited = False
    while True:
        try:
            info = os.waitid(
                os.P_PID, proc.pid,
                os.WEXITED | os.WNOWAIT | os.WNOHANG,
            )
        except ChildProcessError:
            exited = True
            break
        except Exception:
            # Fall back to the ordinary blocking wait.
            try:
                proc.wait(timeout=max(0.1, deadline - time.monotonic()))
                return False
            except subprocess.TimeoutExpired:
                _kill_group(proc.pid)
                try:
                    proc.wait(timeout=10)
                except (subprocess.TimeoutExpired, ChildProcessError):
                    pass
                return True
        if info is not None:
            exited = True
            break
        if time.monotonic() >= deadline:
            break
        time.sleep(0.05)

    # Clean up any children of the submission as well.
    _kill_group(proc.pid)
    try:
        proc.wait(timeout=10)
    except (subprocess.TimeoutExpired, ChildProcessError):
        pass
    return not exited


def _use_pid_namespace():
    """Return True if util-linux unshare can create a usable user+PID namespace.

    This is an optional hardening layer.  If namespaces are unavailable (common
    in locked-down containers) the evaluator falls back to ordinary subprocess
    isolation.
    """
    global _UNSHARE_SUPPORTED
    if _UNSHARE_SUPPORTED is not None:
        return _UNSHARE_SUPPORTED
    if not _UNSHARE_PATH:
        _UNSHARE_SUPPORTED = False
        return False
    probe_python = [sys.executable, "-B"]
    if sys.version_info >= (3, 11):
        probe_python.append("-P")
    probe_python += ["-c", "print('TXN_UNSHARE_OK')"]
    try:
        probe = subprocess.run(
            [_UNSHARE_PATH, "--user", "--map-root-user", "--pid", "--fork",
             "--mount-proc", "--kill-child", "--"] + probe_python,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=10,
        )
        _UNSHARE_SUPPORTED = (
            probe.returncode == 0 and b"TXN_UNSHARE_OK" in probe.stdout
        )
    except Exception:
        _UNSHARE_SUPPORTED = False
    return _UNSHARE_SUPPORTED


def run_submission(candidate_bytes, spec_dir):
    """Run get_random_costs in an isolated child; return (schedules, None) or (None, reason)."""
    with tempfile.TemporaryDirectory(
        prefix="txn_eval_", ignore_cleanup_errors=True
    ) as workdir:
        # Work from a private copy of the specification as well as a private
        # copy of the submission, so the child cannot affect the real spec.
        spec_copy = os.path.join(workdir, "spec")
        os.mkdir(spec_copy, 0o700)
        try:
            for name in ("txn_simulator.py", "workloads.py"):
                source = os.path.join(spec_dir, name)
                if not os.path.isfile(source):
                    raise SpecError("TXN_SPEC is missing %s" % name)
                shutil.copyfile(source, os.path.join(spec_copy, name))
        except SpecError:
            raise
        except OSError as exc:
            raise SpecError("cannot stage specification: %s" % exc)

        sandbox = os.path.join(workdir, "sandbox")
        os.mkdir(sandbox, 0o700)
        candidate_copy = os.path.join(sandbox, "initial_program.py")
        try:
            with open(candidate_copy, "wb") as handle:
                handle.write(candidate_bytes)
        except OSError as exc:
            return None, "cannot stage candidate: %s" % exc

        # If numpy is unavailable on this machine, expose a harmless stub file
        # to the child and to subprocesses it may spawn (e.g. multiprocessing
        # spawn workers), which do not inherit sys.modules.  The simulator only
        # imports numpy and never calls it.
        stub_dir = ""
        if not _NUMPY_AVAILABLE:
            stub_dir = os.path.join(workdir, "stub")
            os.mkdir(stub_dir, 0o700)
            try:
                with open(os.path.join(stub_dir, "numpy.py"), "w", encoding="utf-8") as handle:
                    handle.write("# minimal numpy stub; txn_simulator does not use numpy\n")
            except OSError:
                stub_dir = ""

        harness_path = os.path.join(workdir, "harness.py")
        result_path = os.path.join(workdir, "result.json")
        with open(harness_path, "w", encoding="utf-8") as handle:
            handle.write(HARNESS_CODE)

        env = {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "HOME": workdir,
            "TMPDIR": workdir,
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "PYTHONHASHSEED": "0",
            "PYTHONDONTWRITEBYTECODE": "1",
        }

        command = [sys.executable, "-B"]
        if sys.version_info >= (3, 11):
            command.append("-P")
        command += [harness_path, candidate_copy, result_path, spec_copy,
                    str(RANDOM_SEED), sandbox, stub_dir]

        if _use_pid_namespace():
            command = [
                _UNSHARE_PATH, "--user", "--map-root-user", "--pid", "--fork",
                "--mount-proc", "--kill-child", "--",
            ] + command

        with _ProtectStdout():
            try:
                proc = subprocess.Popen(
                    command,
                    cwd=workdir,
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                    preexec_fn=_set_child_limits,
                )
            except Exception as exc:
                return None, "cannot start evaluation process: %s" % exc

            try:
                timed_out = _wait_for_child(proc, WALL_TIMEOUT)
            except Exception as exc:
                _kill_group(proc.pid)
                return None, "error while waiting for evaluation: %s" % exc

            if timed_out:
                return None, "time limit exceeded (%gs)" % WALL_TIMEOUT

            if proc.returncode != 0:
                return None, "evaluation process exited with status %s" % proc.returncode

            payload = _read_result_file(result_path)
        if payload is None:
            return None, "evaluation process produced no readable result"

        if not isinstance(payload, dict):
            return None, "malformed evaluation result"

        if payload.get("status") != "ok":
            reason = payload.get("error", "submission failed")
            return None, str(reason)[:300]

        schedules = payload.get("schedules")
        if not isinstance(schedules, list) or len(schedules) != EXPECTED_WORKLOADS:
            return None, "expected exactly three schedules in the result"
        return schedules, None


def _read_result_file(path):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
    except OSError:
        return None
    try:
        try:
            info = os.fstat(fd)
        except OSError:
            return None
        if not stat.S_ISREG(info.st_mode):
            return None
        if info.st_size > MAX_RESULT_BYTES:
            return None
        chunks = []
        total = 0
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_RESULT_BYTES:
                return None
            chunks.append(chunk)
    except OSError:
        return None
    finally:
        try:
            os.close(fd)
        except OSError:
            pass
    try:
        return json.loads(b"".join(chunks).decode("utf-8"))
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Independent grading with the pristine cost model
# ---------------------------------------------------------------------------

def validate_schedule(schedule, num_txns):
    """Return None if schedule is a permutation of range(num_txns), else a reason."""
    if not isinstance(schedule, list):
        return "schedule is not a list"
    if len(schedule) != num_txns:
        return "schedule has %d entries, expected %d" % (len(schedule), num_txns)
    seen = [False] * num_txns
    for value in schedule:
        if type(value) is not int:
            return "schedule contains a non-integer index"
        if value < 0 or value >= num_txns:
            return "schedule index %d is out of range" % value
        if seen[value]:
            return "schedule contains duplicate index %d" % value
        seen[value] = True
    return None


def grade_schedules(schedules, workload_class, workload_texts):
    """Recompute makespans with pristine code. Return (total, costs, None) or (None, None, reason)."""
    if not isinstance(schedules, list) or len(schedules) != len(workload_texts):
        return None, None, "wrong number of schedules"

    costs = []
    for index, (schedule, text) in enumerate(zip(schedules, workload_texts)):
        try:
            workload = workload_class(text)
        except Exception as exc:
            raise SpecError("cannot build pristine workload %d: %s" % (index + 1, exc))

        problem = validate_schedule(schedule, workload.num_txns)
        if problem is not None:
            return None, None, "schedule %d: %s" % (index + 1, problem)

        try:
            cost = workload.get_opt_seq_cost(schedule)
        except Exception as exc:
            return None, None, "schedule %d could not be simulated: %s" % (index + 1, exc)

        if type(cost) is not int or cost < 0:
            return None, None, "schedule %d produced an invalid makespan" % (index + 1)
        costs.append(cost)

    total = sum(costs)
    return total, costs, None


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main(argv):
    if len(argv) != 2:
        sys.stderr.write("usage: python3 evaluator.py /path/to/candidate/initial_program.py\n")
        return 2

    candidate_path = argv[1]
    spec_dir = os.environ.get("TXN_SPEC")
    if not spec_dir:
        sys.stderr.write("TXN_SPEC environment variable is not set\n")
        return 2

    try:
        workload_class, workload_texts = load_spec(spec_dir)
    except SpecError as exc:
        sys.stderr.write("specification error: %s\n" % exc)
        return 2
    except Exception as exc:
        sys.stderr.write("cannot load specification: %s\n" % exc)
        return 2

    original_path = os.path.join(spec_dir, "initial_program.py")

    try:
        source, candidate_bytes, reason = check_submission(candidate_path, original_path)
    except SpecError as exc:
        sys.stderr.write("specification error: %s\n" % exc)
        return 2

    if source is None:
        emit(False, None, None, reason)
        return 0

    try:
        schedules, reason = run_submission(candidate_bytes, spec_dir)
    except SpecError as exc:
        sys.stderr.write("specification error: %s\n" % exc)
        return 2
    if schedules is None:
        emit(False, None, None, reason)
        return 0

    try:
        total, costs, reason = grade_schedules(schedules, workload_class, workload_texts)
    except SpecError as exc:
        sys.stderr.write("specification error: %s\n" % exc)
        return 2

    if total is None:
        emit(False, None, None, reason)
        return 0

    score = 1_000_000.0 / (1.0 + total)
    emit(True, total, score, "ok; makespans=%s" % ",".join(str(c) for c in costs))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except KeyboardInterrupt:
        sys.exit(130)
    except SystemExit:
        raise
    except BaseException as exc:
        # An unexpected evaluator failure is the only case with a non-zero exit.
        sys.stderr.write("evaluator internal error: %r\n" % (exc,))
        sys.exit(3)
