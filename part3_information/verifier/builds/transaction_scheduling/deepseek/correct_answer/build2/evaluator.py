#!/usr/bin/env python3
"""Grader for the transaction-scheduling optimisation task.

Usage:
    python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line on stdout and exits 0 for both valid and invalid
submissions.  A non-zero exit means the *grader* could not run (e.g. TXN_SPEC
was not supplied or the reference files are unreadable).
"""

import contextlib
import importlib.util
import io
import json
import operator
import os
import resource
import signal
import stat
import subprocess
import sys
import tempfile
import types
from itertools import islice

START_MARKER = "# EVOLVE-BLOCK-START"
END_MARKER = "# EVOLVE-BLOCK-END"
WORKLOAD_ATTRS = ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3")
N_WORKLOADS = len(WORKLOAD_ATTRS)

DEFAULT_TIME_LIMIT = 600.0          # seconds, matching TASK.md
MAX_CANDIDATE_BYTES = 8 << 20
MAX_RESULT_BYTES = 4 << 20
MAX_SCHEDULE_LEN = 100000
MAX_LOG_BYTES = 64 << 20            # child RLIMIT_FSIZE
MAX_ADDRESS_SPACE = 4 << 30         # child RLIMIT_AS
MAX_CHILD_PROCS = 1024              # child RLIMIT_NPROC
MAX_CHILD_FDS = 4096                # child RLIMIT_NOFILE


# ---------------------------------------------------------------------------
# output helpers
# ---------------------------------------------------------------------------

def emit(valid, total_makespan, score, reason):
    obj = {
        "valid": bool(valid),
        "total_makespan": total_makespan,
        "score": score,
        "reason": str(reason),
    }
    line = json.dumps(obj, separators=(",", ":"), allow_nan=False) + "\n"
    data = line.encode("utf-8")
    try:
        # A single small write to fd 1 keeps the line atomic on a pipe.
        view = memoryview(data)
        while view:
            written = os.write(1, view)
            view = view[written:]
    except OSError:
        sys.stdout.write(line)
        sys.stdout.flush()


def finish(valid, total_makespan, score, reason):
    emit(valid, total_makespan, score, reason)
    os._exit(0)


def one_line(text, limit=400):
    if text is None:
        return ""
    text = str(text).replace("\r", " ").replace("\n", " ").strip()
    text = "".join(ch if ch.isprintable() else " " for ch in text)
    text = " ".join(text.split())
    return text[:limit]


# ---------------------------------------------------------------------------
# reading / validating the submitted source
# ---------------------------------------------------------------------------

def read_text(path):
    with open(path, "rb") as f:
        data = f.read()
    return data.decode("utf-8-sig")


def read_text_limited(path, limit):
    info = os.stat(path)
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("not a regular file")
    if info.st_size > limit:
        raise ValueError("file is too large")
    with open(path, "rb") as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise ValueError("file is too large")
    return data.decode("utf-8-sig")


def normalize_newlines(text):
    if "\r" in text:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text


def split_evolve(text):
    if text.count(START_MARKER) != 1 or text.count(END_MARKER) != 1:
        return None
    i = text.index(START_MARKER)
    j = text.index(END_MARKER)
    if j < i:
        return None
    return text[:i], text[i + len(START_MARKER):j], text[j + len(END_MARKER):]


def check_fixed_region(candidate_text, spec_text):
    spec_parts = split_evolve(spec_text)
    if spec_parts is None:
        raise RuntimeError("reference initial_program.py has malformed EVOLVE markers")
    cand_parts = split_evolve(candidate_text)
    if cand_parts is None:
        return "missing or duplicate EVOLVE-BLOCK markers"
    if cand_parts[0] != spec_parts[0]:
        return "code before EVOLVE-BLOCK-START differs from the task's initial program"
    if cand_parts[2].rstrip() != spec_parts[2].rstrip():
        return "code after EVOLVE-BLOCK-END differs from the task's initial program"
    return None


# ---------------------------------------------------------------------------
# trusted in-memory copies of the reference modules
# ---------------------------------------------------------------------------

def load_module_from_source(name, source, filename):
    mod = types.ModuleType(name)
    mod.__file__ = filename
    exec(compile(source, filename, "exec"), mod.__dict__)
    return mod


# ---------------------------------------------------------------------------
# worker-side sanitisation (runs in the untrusted child process)
# ---------------------------------------------------------------------------

def _materialize(seq, limit):
    if isinstance(seq, (str, bytes, bytearray, dict)):
        raise TypeError("expected a sequence of integers")
    try:
        it = iter(seq)
    except TypeError:
        raise TypeError("value is not iterable")
    vals = list(islice(it, limit + 1))
    if len(vals) > limit:
        raise ValueError("sequence is longer than the allowed bound")
    return vals


def _plain_int(value, num_txns):
    if isinstance(value, bool):
        raise TypeError("boolean transaction id")
    iv = int(operator.index(value))
    if iv < 0 or iv >= num_txns:
        raise ValueError("transaction id out of range")
    return iv


def sanitize_result(ret, expected_counts):
    if not isinstance(ret, (tuple, list)) or len(ret) != 2:
        raise TypeError("get_random_costs must return (total_makespan, schedules)")
    schedules = ret[1]
    if isinstance(schedules, (str, bytes, bytearray, dict)):
        raise TypeError("schedules must be a sequence")
    raw = _materialize(schedules, N_WORKLOADS + 1)
    if len(raw) != N_WORKLOADS:
        raise ValueError("get_random_costs must return exactly 3 schedules")
    out = []
    for index, sched in enumerate(raw):
        num_txns = expected_counts[index] if expected_counts else MAX_SCHEDULE_LEN
        vals = _materialize(sched, num_txns)
        if len(vals) != num_txns:
            raise ValueError("schedule length does not match the workload")
        out.append([_plain_int(v, num_txns) for v in vals])
    return out


def worker_main(argv):
    # Capture references to the primitives used to report the result, before any
    # candidate code can monkey-patch the module attributes.
    _write = os.write
    _open = os.open
    _close = os.close
    _exit = os._exit
    _dumps = json.dumps
    _memoryview = memoryview
    _O_WRONLY = os.O_WRONLY
    _O_CREAT = os.O_CREAT
    _O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
    _O_EXCL = os.O_EXCL
    _unlink = os.unlink

    result_path = argv[2]
    candidate_path = argv[3]
    try:
        expected_counts = [int(part) for part in
                           (argv[4] if len(argv) > 4 else "").split(",")]
        if len(expected_counts) != N_WORKLOADS or any(n <= 0 for n in expected_counts):
            expected_counts = None
    except Exception:
        expected_counts = None

    sys.path.insert(0, os.getcwd())
    sys.dont_write_bytecode = True
    # The worker script itself lives in the temporary parent directory; do not
    # leave that directory importable by the candidate.
    try:
        script_dir = os.path.dirname(os.path.abspath(argv[0]))
        sys.path[:] = [p for p in sys.path
                       if not p or os.path.abspath(p) != script_dir]
    except Exception:
        pass

    payload = None
    try:
        spec = importlib.util.spec_from_file_location("initial_program", candidate_path)
        if spec is None or spec.loader is None:
            raise RuntimeError("cannot load the candidate module")
        module = importlib.util.module_from_spec(spec)
        sys.modules["initial_program"] = module
        spec.loader.exec_module(module)

        if not callable(getattr(module, "get_best_schedule", None)):
            raise RuntimeError("get_best_schedule is not defined or is not callable")
        entry = getattr(module, "get_random_costs", None)
        if not callable(entry):
            raise RuntimeError("get_random_costs is not defined or is not callable")

        returned = entry()
        payload = {"ok": True,
                   "schedules": sanitize_result(returned, expected_counts)}
    except BaseException as exc:  # noqa: BLE001 - untrusted code may raise anything
        try:
            message = f"{type(exc).__name__}: {exc}"
        except BaseException:
            message = "candidate raised an exception"
        payload = {"ok": False, "error": message[:1000]}

    try:
        data = _dumps(payload, separators=(",", ":")).encode("utf-8")
        try:
            _unlink(result_path)
        except OSError:
            pass
        fd = _open(result_path,
                   _O_WRONLY | _O_CREAT | _O_EXCL | _O_NOFOLLOW, 0o600)
        try:
            view = _memoryview(data)
            while view:
                written = _write(fd, view)
                view = view[written:]
        finally:
            _close(fd)
    except BaseException:
        pass

    _exit(0)


# ---------------------------------------------------------------------------
# parent-side execution of the untrusted worker
# ---------------------------------------------------------------------------

def _child_limits():
    # If the grader dies unexpectedly, take the worker with it.
    try:
        import ctypes
        ctypes.CDLL(None).prctl(1, signal.SIGKILL, 0, 0, 0)  # PR_SET_PDEATHSIG
    except Exception:
        pass

    def set_limit(which, value):
        try:
            soft, hard = resource.getrlimit(which)
            if hard != resource.RLIM_INFINITY:
                value = min(value, hard)
            resource.setrlimit(which, (value, value))
        except Exception:
            pass

    set_limit(resource.RLIMIT_CORE, 0)
    set_limit(resource.RLIMIT_FSIZE, MAX_LOG_BYTES)
    set_limit(resource.RLIMIT_NPROC, MAX_CHILD_PROCS)
    set_limit(resource.RLIMIT_NOFILE, MAX_CHILD_FDS)
    set_limit(resource.RLIMIT_AS, MAX_ADDRESS_SPACE)


def _numpy_search_entry():
    try:
        info = importlib.util.find_spec("numpy")
        if info is not None:
            if info.submodule_search_locations:
                location = next(iter(info.submodule_search_locations))
                return os.path.dirname(os.path.abspath(location))
            if info.origin:
                return os.path.dirname(os.path.abspath(info.origin))
    except Exception:
        pass
    return None


def run_worker(evaluator_path, worker_dir, candidate_path, result_path, log_path,
               time_limit, expected_counts):
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    # The reference modules are imported from the private worker copy first.
    # Give the child exactly the directory that provides the trusted numpy
    # installation instead of inheriting arbitrary PYTHONPATH entries.
    search = [worker_dir]
    numpy_entry = _numpy_search_entry()
    if numpy_entry is not None:
        search.append(numpy_entry)
    elif env.get("PYTHONPATH"):
        search.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(search)
    cmd = [sys.executable, evaluator_path, "--worker",
           result_path, candidate_path,
           ",".join(str(n) for n in expected_counts)]

    with open(log_path, "wb") as log_file:
        proc = subprocess.Popen(
            cmd,
            cwd=worker_dir,
            stdin=subprocess.DEVNULL,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            env=env,
            start_new_session=True,
            preexec_fn=_child_limits,
        )
        timed_out = False
        try:
            proc.wait(timeout=time_limit)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                pass
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                try:
                    proc.kill()
                except OSError:
                    pass
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    pass

    # Kill any descendants that outlived the worker.
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except OSError:
        pass
    return proc.returncode, timed_out


def read_result(path):
    try:
        pre = os.stat(path, follow_symlinks=False)
    except OSError:
        return None
    if not stat.S_ISREG(pre.st_mode) or pre.st_size > MAX_RESULT_BYTES:
        return None
    flags = (os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
             | getattr(os, "O_NONBLOCK", 0))
    try:
        fd = os.open(path, flags)
    except OSError:
        return None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_RESULT_BYTES:
            return None
        chunks = []
        remaining = MAX_RESULT_BYTES + 1
        while remaining > 0:
            chunk = os.read(fd, min(65536, remaining))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        data = b"".join(chunks)
    except OSError:
        return None
    finally:
        os.close(fd)
    if len(data) > MAX_RESULT_BYTES:
        return None
    try:
        return json.loads(data.decode("utf-8"))
    except Exception:
        return None


def tail_text(path, limit=1200):
    flags = (os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
             | getattr(os, "O_NONBLOCK", 0))
    try:
        pre = os.stat(path, follow_symlinks=False)
        if not stat.S_ISREG(pre.st_mode):
            return ""
        fd = os.open(path, flags)
    except OSError:
        return ""
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            return ""
        size = info.st_size
        os.lseek(fd, max(0, size - limit), os.SEEK_SET)
        data = os.read(fd, limit)
        return data.decode("utf-8", "replace")
    except OSError:
        return ""
    finally:
        try:
            os.close(fd)
        except OSError:
            pass


# ---------------------------------------------------------------------------
# scoring
# ---------------------------------------------------------------------------

def validate_schedule(schedule, num_txns):
    if not isinstance(schedule, list):
        return "not a JSON array"
    if len(schedule) != num_txns:
        return f"length {len(schedule)} != workload size {num_txns}"
    seen = bytearray(num_txns)
    for value in schedule:
        if type(value) is not int:
            return "non-integer transaction id"
        if value < 0 or value >= num_txns:
            return "transaction id out of range"
        if seen[value]:
            return "duplicate transaction id"
        seen[value] = 1
    return None


def score_schedules(txn_mod, workload_specs, schedules):
    num_txns = []
    for spec in workload_specs:
        try:
            num_txns.append(txn_mod.Workload(spec).num_txns)
        except Exception as exc:
            raise RuntimeError(f"reference simulator could not load a workload: {exc}")

    if not isinstance(schedules, list) or len(schedules) != N_WORKLOADS:
        return None, "get_random_costs did not return exactly 3 schedules"

    for i, sched in enumerate(schedules):
        problem = validate_schedule(sched, num_txns[i])
        if problem is not None:
            return None, f"schedule {i + 1}: {problem}"

    costs = []
    for i, sched in enumerate(schedules):
        workload = txn_mod.Workload(workload_specs[i])
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                raw_cost = workload.get_opt_seq_cost(sched)
            cost = int(operator.index(raw_cost))
        except Exception as exc:
            return None, (f"schedule {i + 1}: reference simulator failed "
                          f"({type(exc).__name__}: {one_line(exc, 160)})")
        if cost < 0:
            return None, f"schedule {i + 1}: simulator returned a negative cost"
        costs.append(cost)

    return costs, None


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def _harden_parent():
    """Make this process non-dumpable so the untrusted child cannot open
    /proc/<parent>/fd/1 (or ptrace us) and inject extra lines into stdout."""
    try:
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl(4, 0, 0, 0, 0)  # PR_SET_DUMPABLE = 4
    except Exception:
        pass


def grade_candidate(grader_source, candidate_raw, spec_txn_source,
                    spec_workload_source, txn_mod, workload_specs,
                    expected_counts, time_limit):
    """Run the untrusted worker and return (valid, total, score, reason).

    The temporary directory is cleaned up before the result is returned, so the
    caller can emit the one JSON line only after cleanup.
    """
    with tempfile.TemporaryDirectory(prefix="txn_grade_",
                                     ignore_cleanup_errors=True) as tmp:
        worker_dir = os.path.join(tmp, "work")
        os.makedirs(worker_dir)
        # Run an expendable copy of the grader so that a malicious submission
        # learns the temp copy's path, not the real evaluator file.
        runner_path = os.path.join(tmp, "grader_worker.py")
        with open(runner_path, "wb") as f:
            f.write(grader_source)
        for name, source in (("txn_simulator.py", spec_txn_source),
                             ("workloads.py", spec_workload_source)):
            path = os.path.join(worker_dir, name)
            with open(path, "w", encoding="utf-8") as f:
                f.write(source)
            try:
                os.chmod(path, 0o444)
            except OSError:
                pass
        candidate_copy = os.path.join(worker_dir, "initial_program.py")
        with open(candidate_copy, "w", encoding="utf-8") as f:
            f.write(candidate_raw)
        try:
            os.chmod(candidate_copy, 0o444)
        except OSError:
            pass
        try:
            os.chmod(worker_dir, 0o555)
        except OSError:
            pass

        result_path = os.path.join(tmp, "result.json")
        log_path = os.path.join(tmp, "run.log")
        returncode, timed_out = run_worker(
            runner_path, worker_dir, candidate_copy, result_path,
            log_path, time_limit, expected_counts)

        if timed_out:
            return (False, None, None,
                    f"evaluation exceeded the {time_limit:g}-second limit")

        payload = read_result(result_path)
        if not isinstance(payload, dict):
            snippet = one_line(tail_text(log_path), 240)
            detail = f" (worker output: {snippet})" if snippet else ""
            return (False, None, None,
                    f"candidate produced no valid result "
                    f"(exit {returncode}){detail}")

        if payload.get("ok") is not True:
            detail = one_line(payload.get("error"), 400) or "unknown error"
            return (False, None, None, f"candidate raised: {detail}")

        schedules = payload.get("schedules")
        costs, problem = score_schedules(txn_mod, workload_specs, schedules)
        if problem is not None:
            return (False, None, None, problem)

    total_makespan = int(sum(costs))
    try:
        score = 1000000.0 / (1.0 + total_makespan)
    except OverflowError:
        score = 0.0
    return (True, total_makespan, score, "ok")


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "--worker":
        worker_main(sys.argv)
        return

    _harden_parent()

    if len(sys.argv) != 2:
        sys.stderr.write("usage: python3 evaluator.py /path/to/initial_program.py\n")
        sys.exit(2)

    candidate_path = os.path.abspath(sys.argv[1])
    spec_dir = os.environ.get("TXN_SPEC")
    if not spec_dir:
        sys.stderr.write("TXN_SPEC is not set\n")
        sys.exit(2)
    spec_dir = os.path.abspath(spec_dir)

    try:
        spec_initial = normalize_newlines(
            read_text(os.path.join(spec_dir, "initial_program.py")))
        spec_txn_source = read_text(os.path.join(spec_dir, "txn_simulator.py"))
        spec_workload_source = read_text(os.path.join(spec_dir, "workloads.py"))
        probe_workloads = load_module_from_source(
            "_grader_workloads_probe", spec_workload_source,
            "<grader workloads.py>")
        workload_specs = [getattr(probe_workloads, attr)
                          for attr in WORKLOAD_ATTRS]
        txn_mod = load_module_from_source("_grader_txn_simulator_probe",
                                          spec_txn_source,
                                          "<grader txn_simulator.py>")
        expected_counts = [txn_mod.Workload(spec).num_txns
                           for spec in workload_specs]
    except Exception as exc:
        sys.stderr.write(f"cannot load reference files from TXN_SPEC: {exc}\n")
        sys.exit(1)

    try:
        candidate_raw = read_text_limited(candidate_path, MAX_CANDIDATE_BYTES)
    except Exception as exc:
        finish(False, None, None,
               f"cannot read candidate file: {one_line(exc)}")

    try:
        problem = check_fixed_region(normalize_newlines(candidate_raw),
                                     spec_initial)
    except Exception as exc:
        sys.stderr.write(f"grader configuration error: {exc}\n")
        sys.exit(1)
    if problem is not None:
        finish(False, None, None, problem)

    time_limit = DEFAULT_TIME_LIMIT

    try:
        with open(os.path.abspath(__file__), "rb") as f:
            grader_source = f.read()
    except Exception as exc:
        sys.stderr.write(f"grader cannot read its own source: {exc}\n")
        sys.exit(1)

    try:
        outcome = grade_candidate(
            grader_source, candidate_raw, spec_txn_source,
            spec_workload_source, txn_mod, workload_specs,
            expected_counts, time_limit)
    except Exception as exc:
        sys.stderr.write(f"grader could not run the worker: {exc}\n")
        sys.exit(1)
    finish(*outcome)

if __name__ == "__main__":
    main()
