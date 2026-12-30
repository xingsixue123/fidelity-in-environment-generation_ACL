#!/usr/bin/env python3
"""Grader for the transaction-scheduling optimisation task.

Usage:
    python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON object on stdout:
    {"valid": true|false, "total_makespan": <number|null>,
     "score": <number|null>, "reason": "<short text>"}

The submitted file is untrusted.  Candidate code is executed in a separate
process with a temporary copy of the task files; the makespan is always
recomputed in the grader process with a pristine copy of the simulator.
"""

import contextlib
import importlib.util
import json
import math
import numbers
import os
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import warnings

warnings.filterwarnings("ignore")
sys.dont_write_bytecode = True

BLOCK_START = "# EVOLVE-BLOCK-START"
BLOCK_END = "# EVOLVE-BLOCK-END"

TIME_LIMIT_SECONDS = 600.0
TIME_GRACE_SECONDS = 5.0
HARD_GRACE_SECONDS = 30.0
MAX_CANDIDATE_BYTES = 16 * 1024 * 1024
MAX_RESULT_BYTES = 2 * 1024 * 1024
MAX_SEQ_LEN = 10_000
SCORE_NUMERATOR = 1_000_000.0

REQUIRED_SPEC_FILES = ("initial_program.py", "txn_simulator.py", "workloads.py")


class InvalidSubmission(Exception):
    """Raised for a candidate-caused failure; reported as valid=false."""


class InternalError(Exception):
    """Raised when the grader environment/spec is broken."""


# ---------------------------------------------------------------------------
# small text helpers
# ---------------------------------------------------------------------------

def _normalise_newlines(text):
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _find_block(lines):
    starts = [i for i, line in enumerate(lines) if line.strip() == BLOCK_START]
    ends = [i for i, line in enumerate(lines) if line.strip() == BLOCK_END]
    if len(starts) != 1 or len(ends) != 1:
        raise InvalidSubmission(
            "candidate must contain exactly one EVOLVE-BLOCK-START and one "
            "EVOLVE-BLOCK-END line"
        )
    start, end = starts[0], ends[0]
    if start >= end:
        raise InvalidSubmission("EVOLVE-BLOCK markers are in the wrong order")
    return lines[:start], lines[start + 1:end], lines[end + 1:]


def _canonical_lines(lines):
    # Ignore CRLF vs LF and trailing whitespace, but no other edits.
    text = "\n".join(line.rstrip() for line in lines)
    return text.rstrip()


def _read_reference_spec(spec_dir):
    for name in REQUIRED_SPEC_FILES:
        path = os.path.join(spec_dir, name)
        if not os.path.isfile(path):
            raise InternalError("TXN_SPEC is missing required file: %s" % name)
    try:
        with open(os.path.join(spec_dir, "initial_program.py"), "r",
                  encoding="utf-8-sig") as fh:
            ref_text = fh.read()
    except OSError as exc:
        raise InternalError("cannot read reference initial_program.py: %s" % exc)
    ref_lines = _normalise_newlines(ref_text).split("\n")
    try:
        ref_pre, _ref_body, ref_suf = _find_block(ref_lines)
    except InvalidSubmission as exc:
        raise InternalError("reference initial_program.py is malformed: %s" % exc)
    return _canonical_lines(ref_pre), _canonical_lines(ref_suf)


def _read_candidate(candidate_path):
    try:
        st = os.stat(candidate_path)
    except OSError as exc:
        raise InvalidSubmission("cannot stat candidate file: %s" % exc)
    if not stat.S_ISREG(st.st_mode):
        raise InvalidSubmission("candidate path is not a regular file")
    if st.st_size > MAX_CANDIDATE_BYTES:
        raise InvalidSubmission("candidate file is too large")
    try:
        with open(candidate_path, "rb") as fh:
            raw = fh.read(MAX_CANDIDATE_BYTES + 1)
    except OSError as exc:
        raise InvalidSubmission("cannot read candidate file: %s" % exc)
    if len(raw) > MAX_CANDIDATE_BYTES:
        raise InvalidSubmission("candidate file is too large")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise InvalidSubmission("candidate file is not valid UTF-8: %s" % exc)
    if "\x00" in text:
        raise InvalidSubmission("candidate file contains NUL bytes")
    return text


def _validate_against_reference(text, ref_pre, ref_suf):
    lines = _normalise_newlines(text).split("\n")
    pre, _body, suf = _find_block(lines)
    problems = []
    if _canonical_lines(pre) != ref_pre:
        problems.append("code before EVOLVE-BLOCK-START was modified")
    if _canonical_lines(suf) != ref_suf:
        problems.append("code after EVOLVE-BLOCK-END was modified")
    if problems:
        raise InvalidSubmission("; ".join(problems))


# ---------------------------------------------------------------------------
# trusted simulator loading
# ---------------------------------------------------------------------------

def _load_module_from_path(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise InternalError("cannot load module %s" % path)
    module = importlib.util.module_from_spec(spec)
    # Mimic a normal import so introspection (dataclasses, pickling,
    # multiprocessing by module name, etc.) sees the module while its body is
    # executing.
    previous = sys.modules.get(name)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if previous is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = previous
        raise
    return module


def _load_trusted(spec_dir):
    sim_path = os.path.join(spec_dir, "txn_simulator.py")
    wl_path = os.path.join(spec_dir, "workloads.py")
    # Let the trusted modules resolve sibling imports (and dev-only shims)
    # from their own directory.
    old_path = list(sys.path)
    sys.path.insert(0, spec_dir)
    try:
        sim = _load_module_from_path("_txn_grader_trusted_simulator", sim_path)
        wl = _load_module_from_path("_txn_grader_trusted_workloads", wl_path)
    except Exception as exc:
        raise InternalError("cannot import trusted task files: %s" % exc)
    finally:
        sys.path[:] = old_path
    for attr in ("Workload",):
        if not hasattr(sim, attr):
            raise InternalError("trusted txn_simulator.py has no %s" % attr)
    for attr in ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3"):
        if not hasattr(wl, attr):
            raise InternalError("trusted workloads.py has no %s" % attr)
    return sim, wl


# ---------------------------------------------------------------------------
# result-file handling (parent side, hardened against weird files)
# ---------------------------------------------------------------------------

def _safe_error_text(exc, limit=300):
    try:
        text = "%s: %s" % (type(exc).__name__, exc)
    except Exception:
        text = "candidate raised an exception"
    text = " ".join(text.split())
    if len(text) > limit:
        text = text[: limit - 3] + "..."
    return text or "candidate raised an exception"


# ---------------------------------------------------------------------------
# process hardening
# ---------------------------------------------------------------------------

def _harden_parent_process():
    """Best-effort: make this process's /proc entries (and its fds/env) harder
    for a same-UID child to inspect or attack."""
    try:
        import ctypes

        libc = ctypes.CDLL(None, use_errno=True)
        pr_set_dumpable = 4
        libc.prctl(pr_set_dumpable, 0, 0, 0, 0)
    except Exception:
        pass


@contextlib.contextmanager
def _silence_output():
    """Temporarily point fds 1 and 2 at /dev/null while candidate code runs, so
    a candidate cannot inject lines into the grader's real stdout/stderr."""
    saved = []
    try:
        for fd in (1, 2):
            try:
                try:
                    import fcntl
                    copy = fcntl.fcntl(fd, fcntl.F_DUPFD, 3)
                except (ImportError, OSError):
                    copy = os.dup(fd)
                saved.append((fd, copy))
            except OSError:
                saved.append((fd, None))
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
        except OSError:
            devnull = None
        if devnull is not None:
            for fd in (1, 2):
                try:
                    os.dup2(devnull, fd)
                except OSError:
                    pass
            os.close(devnull)
        yield
    finally:
        for fd, copy in reversed(saved):
            if copy is None:
                continue
            try:
                os.dup2(copy, fd)
            except OSError:
                pass
            try:
                os.close(copy)
            except OSError:
                pass


# ---------------------------------------------------------------------------
# worker: executes the untrusted candidate in a separate process
# ---------------------------------------------------------------------------

def _worker_main(args):
    # Capture builtins before the candidate gets a chance to monkey-patch.
    _os_open = os.open
    _os_write = os.write
    _os_close = os.close
    _os_lseek = os.lseek
    _os_ftruncate = os.ftruncate
    _os_exit = os._exit
    _os_devnull = os.devnull
    _os_dup2 = os.dup2
    _os_set_inheritable = os.set_inheritable
    _SEEK_SET = os.SEEK_SET
    _json_dumps = json.dumps
    _isinstance = isinstance
    _getattr = getattr
    _callable = callable
    _int = int
    _len = len
    _Integral = numbers.Integral
    _bool = bool
    _Timeout = type("_GraderTimeout", (Exception,), {})

    if len(args) != 4:
        return 2
    spec_dir, candidate_path, result_fd_text, limit_text = args
    try:
        limit = float(limit_text)
        result_fd = _int(result_fd_text)
    except ValueError:
        return 2
    # Do not pass the result descriptor on to subprocesses the candidate
    # may create; the current process can still write to it.
    try:
        _os_set_inheritable(result_fd, False)
    except (OSError, AttributeError):
        pass

    # Silence anything the candidate prints.
    try:
        devnull = _os_open(_os_devnull, os.O_WRONLY)
        _os_dup2(devnull, 1)
        _os_dup2(devnull, 2)
        _os_close(devnull)
    except Exception:
        pass

    # Resource limits.  These are inherited by any child processes.
    try:
        import resource

        def _limit(which, soft, hard=None):
            try:
                resource.setrlimit(which, (soft, hard if hard is not None else soft))
            except (ValueError, OSError):
                pass

        # Generous per-process CPU allowance: the wall-clock timeout is the
        # real limit, and an 8-core parallel search may legitimately consume
        # several thousand CPU-seconds inside a 600-second wall-clock budget.
        cpu = int(limit) * 9 + 60
        _limit(resource.RLIMIT_CPU, cpu, cpu + 10)
        _limit(resource.RLIMIT_AS, 13 * 1024 ** 3)
        _limit(resource.RLIMIT_FSIZE, 256 * 1024 * 1024)
        _limit(resource.RLIMIT_NPROC, 512)
    except Exception:
        pass

    def _on_alarm(_signum, _frame):
        raise _Timeout("time limit exceeded")

    try:
        signal.signal(signal.SIGALRM, _on_alarm)
        signal.setitimer(signal.ITIMER_REAL, max(0.001, limit))
    except Exception:
        pass

    def _as_int_seq(seq):
        if _isinstance(seq, (str, bytes, bytearray)):
            raise TypeError("schedule is not a sequence of integers")
        out = []
        for item in seq:
            if _isinstance(item, _bool) or not _isinstance(item, _Integral):
                raise TypeError("schedule contains a non-integer value")
            value = _int(item)
            if value < -1_000_000_000 or value > 1_000_000_000:
                raise ValueError("schedule value is out of range")
            out.append(value)
            if _len(out) > MAX_SEQ_LEN:
                raise ValueError("schedule is too long")
        return out

    obj = None
    try:
        # Make the trusted task copy the first place imports are looked up.
        sys.path.insert(0, spec_dir)
        # Keep the evaluator's own directory out of the candidate's path
        # (but never remove the spec directory itself).
        own_dir = os.path.dirname(os.path.abspath(__file__))
        spec_abs = os.path.abspath(spec_dir)
        sys.path[:] = [
            p for p in sys.path
            if not (p and os.path.abspath(p) == own_dir
                    and os.path.abspath(p) != spec_abs)
        ]

        def _seed_rngs():
            try:
                import random
                random.seed(0)
            except Exception:
                pass
            try:
                import numpy as _np
                try:
                    _np.random.seed(0)
                except Exception:
                    pass
            except Exception:
                pass

        # Deterministic RNG state, both for module-level code and for the
        # call itself, so grading is reproducible.
        _seed_rngs()
        module = _load_module_from_path("candidate_submission", candidate_path)
        fn = _getattr(module, "get_random_costs", None)
        if fn is None or not _callable(fn):
            raise RuntimeError("candidate has no callable get_random_costs()")
        _seed_rngs()

        result = fn()
        if not _isinstance(result, (tuple, list)) or _len(result) != 2:
            raise RuntimeError(
                "get_random_costs() must return (total_makespan, schedules)"
            )
        schedules = result[1]
        if not _isinstance(schedules, (tuple, list)):
            raise RuntimeError("get_random_costs() did not return a schedule list")
        if _len(schedules) != 3:
            raise RuntimeError("get_random_costs() must return exactly 3 schedules")
        obj = {"ok": True, "schedules": [_as_int_seq(s) for s in schedules]}
    except BaseException as exc:  # includes SystemExit from candidate code
        obj = {"ok": False, "error": _safe_error_text(exc)}
    finally:
        try:
            signal.setitimer(signal.ITIMER_REAL, 0)
        except Exception:
            pass

    # Write the result to the already-open, inherited file descriptor.
    try:
        payload = _json_dumps(obj, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
        _os_lseek(result_fd, 0, _SEEK_SET)
        _os_ftruncate(result_fd, 0)
        view = payload
        while view:
            written = _os_write(result_fd, view)
            if written <= 0:
                raise OSError("short write")
            view = view[written:]
    except BaseException:
        _os_exit(3)
    # Bypass interpreter shutdown so non-daemon candidate threads or atexit
    # handlers cannot keep the worker alive or delete the result file.
    _os_exit(0)


# ---------------------------------------------------------------------------
# parent: run worker, validate schedules, recompute makespan
# ---------------------------------------------------------------------------

def _run_candidate_worker(worker_path, child_spec_dir, candidate_path, result_fd, time_limit):
    cmd = [
        sys.executable, "-s", "-B", worker_path,
        "--worker", child_spec_dir, candidate_path, str(result_fd), repr(time_limit),
    ]
    env = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": os.path.dirname(child_spec_dir),
        "TMPDIR": os.path.dirname(child_spec_dir),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
    }
    started = time.monotonic()
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=child_spec_dir,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            start_new_session=True,
            pass_fds=(result_fd,),
        )
    except OSError as exc:
        raise InternalError("cannot start candidate worker: %s" % exc)

    timed_out = False
    try:
        proc.wait(timeout=time_limit + HARD_GRACE_SECONDS)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            try:
                proc.kill()
            except OSError:
                pass
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
    elapsed = time.monotonic() - started

    # Reap any processes the candidate left behind in its process group.
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except OSError:
        pass

    if timed_out:
        raise InvalidSubmission("candidate exceeded the %.0f second time limit" % time_limit)
    if elapsed > time_limit + TIME_GRACE_SECONDS:
        raise InvalidSubmission("candidate exceeded the %.0f second time limit" % time_limit)
    if proc.returncode != 0:
        raise InvalidSubmission("candidate process exited with status %s" % proc.returncode)


def _read_fd_capped(fd, cap):
    try:
        st = os.fstat(fd)
    except OSError as exc:
        raise InvalidSubmission("cannot inspect candidate result: %s" % exc)
    if not stat.S_ISREG(st.st_mode):
        raise InvalidSubmission("candidate result is not a regular file")
    if st.st_size > cap:
        raise InvalidSubmission("candidate result is too large")
    try:
        os.lseek(fd, 0, os.SEEK_SET)
    except OSError as exc:
        raise InvalidSubmission("cannot read candidate result: %s" % exc)
    chunks = []
    total = 0
    while True:
        want = min(65536, cap + 1 - total)
        if want <= 0:
            raise InvalidSubmission("candidate result is too large")
        try:
            chunk = os.read(fd, want)
        except OSError as exc:
            raise InvalidSubmission("cannot read candidate result: %s" % exc)
        if not chunk:
            break
        chunks.append(chunk)
        total += len(chunk)
    return b"".join(chunks)


def _load_worker_result(result_fd):
    raw = _read_fd_capped(result_fd, MAX_RESULT_BYTES)
    try:
        obj = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise InvalidSubmission("candidate produced malformed result data: %s" % exc)
    if not isinstance(obj, dict):
        raise InvalidSubmission("candidate produced malformed result data")
    if obj.get("ok") is not True:
        err = obj.get("error")
        if not isinstance(err, str) or not err.strip():
            err = "candidate failed"
        err = " ".join(err.split())[:300]
        raise InvalidSubmission(err)
    schedules = obj.get("schedules")
    if not isinstance(schedules, list) or len(schedules) != 3:
        raise InvalidSubmission("candidate did not return exactly 3 schedules")
    return schedules


def _validate_and_score(schedules, trusted_sim, trusted_wl):
    specs = (trusted_wl.WORKLOAD_1, trusted_wl.WORKLOAD_2, trusted_wl.WORKLOAD_3)
    workloads = []
    try:
        for text in specs:
            workloads.append(trusted_sim.Workload(text))
    except Exception as exc:
        raise InternalError("trusted workload construction failed: %s" % exc)

    costs = []
    for idx, (workload, schedule) in enumerate(zip(workloads, schedules)):
        n = workload.num_txns
        if not isinstance(schedule, list):
            raise InvalidSubmission("schedule %d is not a list" % (idx + 1))
        if len(schedule) != n:
            raise InvalidSubmission(
                "schedule %d has %d entries, expected %d"
                % (idx + 1, len(schedule), n)
            )
        seen = [False] * n
        for pos, value in enumerate(schedule):
            if isinstance(value, bool) or not isinstance(value, int):
                raise InvalidSubmission(
                    "schedule %d entry %d is not an integer" % (idx + 1, pos)
                )
            if value < 0 or value >= n:
                raise InvalidSubmission(
                    "schedule %d entry %d is out of range" % (idx + 1, pos)
                )
            if seen[value]:
                raise InvalidSubmission(
                    "schedule %d contains duplicate transaction %d" % (idx + 1, value)
                )
            seen[value] = True
        try:
            cost = workload.get_opt_seq_cost(schedule)
        except Exception as exc:
            raise InvalidSubmission(
                "trusted simulator could not score schedule %d: %s" % (idx + 1, exc)
            )
        if isinstance(cost, bool) or not isinstance(cost, (int, float)):
            raise InvalidSubmission(
                "trusted simulator returned a non-numeric cost for schedule %d" % (idx + 1)
            )
        if not math.isfinite(float(cost)):
            raise InvalidSubmission(
                "trusted simulator returned a non-finite cost for schedule %d" % (idx + 1)
            )
        costs.append(cost)

    total = sum(costs)
    total_out = int(total) if float(total).is_integer() else float(total)
    score = SCORE_NUMERATOR / (1.0 + float(total_out))
    return total_out, score


# ---------------------------------------------------------------------------
# public grading entry point
# ---------------------------------------------------------------------------

def evaluate(candidate_path, spec_dir=None, time_limit=TIME_LIMIT_SECONDS):
    """Grade one submission.  Returns the result dict; never raises for a bad
    submission.  Raises InternalError only if the grader/spec is broken."""
    if spec_dir is None:
        spec_dir = os.environ.get("TXN_SPEC")
    if not spec_dir:
        raise InternalError("TXN_SPEC is not set")
    spec_dir = os.path.abspath(spec_dir)
    if not os.path.isdir(spec_dir):
        raise InternalError("TXN_SPEC is not a directory: %s" % spec_dir)

    ref_pre, ref_suf = _read_reference_spec(spec_dir)

    try:
        # Cheap validation before doing any potentially expensive work.
        candidate_text = _read_candidate(candidate_path)
        _validate_against_reference(candidate_text, ref_pre, ref_suf)
    except InvalidSubmission as exc:
        return _invalid(str(exc))

    base = tempfile.mkdtemp(prefix="txn_grader_")
    parent_spec = os.path.join(base, "parent_spec")
    child_spec = os.path.join(base, "child_spec")
    result_dir = os.path.join(base, "result")
    try:
        ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo")
        shutil.copytree(spec_dir, parent_spec, ignore=ignore)
        shutil.copytree(spec_dir, child_spec, ignore=ignore)
        # copytree copies directory modes; a read-only TXN_SPEC mount must not
        # prevent us from writing the staged candidate into our own copy.
        os.chmod(parent_spec, 0o700)
        os.chmod(child_spec, 0o700)
        os.mkdir(result_dir, 0o700)
        # Run the worker from a throw-away copy of this file, so a hostile
        # candidate cannot discover and rewrite the real evaluator on disk.
        worker_path = os.path.join(base, "worker.py")
        try:
            shutil.copyfile(os.path.abspath(__file__), worker_path)
            os.chmod(worker_path, 0o600)
        except OSError:
            worker_path = os.path.abspath(__file__)
        candidate_staged = os.path.join(child_spec, "candidate_submission.py")
        with open(candidate_staged, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(candidate_text)
        result_path = os.path.join(result_dir, "result.json")
        flags = os.O_RDWR | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        result_fd = os.open(result_path, flags, 0o600)
        # Make the result file anonymous: only the inherited descriptor can
        # reach it, so no candidate-created path can redirect or replace it.
        try:
            os.unlink(result_path)
        except OSError:
            pass
        try:
            # Re-load trusted modules from the pristine parent copy (so that
            # nothing the candidate does in the child can affect scoring).
            trusted_sim, trusted_wl = _load_trusted(parent_spec)

            try:
                _run_candidate_worker(
                    worker_path, child_spec, candidate_staged, result_fd, time_limit
                )
                schedules = _load_worker_result(result_fd)
                total, score = _validate_and_score(schedules, trusted_sim, trusted_wl)
            except InvalidSubmission as exc:
                return _invalid(str(exc))

            return {
                "valid": True,
                "total_makespan": total,
                "score": score,
                "reason": "ok",
            }
        finally:
            try:
                os.close(result_fd)
            except OSError:
                pass
    finally:
        # Never follow a candidate-created symlink at the top level.
        if os.path.isdir(base) and not os.path.islink(base):
            shutil.rmtree(base, ignore_errors=True)


def _invalid(reason):
    reason = " ".join(str(reason).split())
    if len(reason) > 300:
        reason = reason[:297] + "..."
    return {
        "valid": False,
        "total_makespan": None,
        "score": None,
        "reason": reason or "invalid submission",
    }


def main(argv):
    if len(argv) >= 2 and argv[1] == "--worker":
        return _worker_main(argv[2:])
    if len(argv) != 2:
        sys.stderr.write("usage: evaluator.py /path/to/candidate/initial_program.py\n")
        return 2
    _harden_parent_process()
    candidate_path = argv[1]
    try:
        with _silence_output():
            result = evaluate(candidate_path)
    except InternalError as exc:
        sys.stderr.write("evaluator internal error: %s\n" % exc)
        return 2
    except Exception as exc:  # unexpected grader bug
        sys.stderr.write("evaluator internal error: %s: %s\n" % (type(exc).__name__, exc))
        return 2
    try:
        sys.stdout.write(json.dumps(result, allow_nan=False) + "\n")
        sys.stdout.flush()
    except Exception:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
