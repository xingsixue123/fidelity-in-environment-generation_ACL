#!/usr/bin/env python3
"""Grader for the "Transaction Scheduling: Minimize Makespan" optimisation task.

Usage:
    python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON object on stdout and always exits 0 for a candidate
that was successfully examined (valid or invalid).  A non-zero exit code is
reserved for failures of the evaluator itself (e.g. a missing SPEC directory).
"""

import json
import os
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import types

START_MARKER = "# EVOLVE-BLOCK-START"
END_MARKER = "# EVOLVE-BLOCK-END"

SEED = 1234
DEFAULT_TIME_LIMIT = 600.0
MAX_CANDIDATE_BYTES = 10 * 1024 * 1024
MAX_ADDRESS_SPACE = 6 * 1024 ** 3
MAX_FILE_SIZE = 512 * 1024 ** 2
MAX_PROCESSES = 512
MAX_OPEN_FILES = 1024
MAX_LOG_BYTES = 16384
MAX_SCHEDULE_LEN = 10000

# The real stdout is moved to a private descriptor; fd 1 is pointed at
# /dev/null so untrusted code in the child cannot pollute the grader's output
# through /proc/<parent>/fd/1.
_OUTPUT_FD = 1


def _setup_output():
    global _OUTPUT_FD
    try:
        private_fd = os.dup(1)
        devnull_fd = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull_fd, 1)
        os.close(devnull_fd)
        _OUTPUT_FD = private_fd
    except Exception:
        _OUTPUT_FD = 1


def _write_output(data):
    view = data
    while view:
        written = os.write(_OUTPUT_FD, view)
        view = view[written:]


# ---------------------------------------------------------------------------
# Extraction of the untrusted evolve block
# ---------------------------------------------------------------------------

def _find_block(text, what):
    """Return (start_line, end_line) of the first evolve block, or raise."""
    lines = text.splitlines(keepends=True)
    start = None
    for i, line in enumerate(lines):
        if START_MARKER in line:
            start = i
            break
    if start is None:
        raise ValueError("%s is missing %s" % (what, START_MARKER))
    end = None
    for i in range(start + 1, len(lines)):
        if END_MARKER in lines[i]:
            end = i
            break
    if end is None:
        raise ValueError("%s is missing %s" % (what, END_MARKER))
    return start, end


def _extract_block(text):
    start, end = _find_block(text, "candidate file")
    lines = text.splitlines(keepends=True)
    block = "".join(lines[start:end + 1])
    if not block.endswith("\n"):
        block += "\n"
    return block


def _splice_candidate(pristine_text, candidate_text):
    """Replace the pristine evolve block with the candidate's evolve block.

    Everything outside the candidate's EVOLVE markers is deliberately ignored:
    the task says the candidate's work is exactly the code between the markers,
    and get_random_costs() plus the module imports are part of the fixed
    scaffold.  Using the pristine scaffold is what makes it impossible to score
    by rewriting get_random_costs(), the workloads, or the imports.
    """
    start, end = _find_block(pristine_text, "initial_program.py")
    lines = pristine_text.splitlines(keepends=True)
    block = _extract_block(candidate_text)
    prefix = "".join(lines[:start])
    suffix = "".join(lines[end + 1:])
    if prefix and not prefix.endswith("\n"):
        prefix += "\n"
    return prefix + block + suffix


# ---------------------------------------------------------------------------
# Child-process runner (the only place candidate code is executed)
# ---------------------------------------------------------------------------

RUNNER_SOURCE = r'''
import json as _json
import os as _os
import random as _random
import sys as _sys

# Capture everything the runner needs before importing untrusted code, so a
# candidate that monkey-patches builtins cannot corrupt the result protocol.
_dumps = _json.dumps
_exit = _os._exit
_write_fd = _os.write
_int = int
_isinstance = isinstance
_len = len
_str = str
_type = type
_BaseException = BaseException

SEED = 1234
MAX_SCHEDULE_LEN = 10000


def _write(fd, obj):
    try:
        payload = _dumps(obj, allow_nan=False)
    except Exception:
        payload = _dumps({"ok": False, "error": "result is not JSON serialisable"})
    data = payload.encode("utf-8")
    while data:
        written = _write_fd(fd, data)
        data = data[written:]


def _seed_everything():
    _random.seed(SEED)
    try:
        import numpy as _np
        _np.random.seed(SEED)
    except Exception:
        pass


def main():
    out_fd = _int(_sys.argv[1])
    try:
        # Seed before import (in case a submission draws at import time) and
        # again immediately before the measured call.
        _seed_everything()
        import candidate_program as _cand
        _seed_everything()

        ret = _cand.get_random_costs()
        if not _isinstance(ret, (tuple, list)) or _len(ret) != 2:
            raise ValueError("get_random_costs() must return (total_makespan, schedules)")
        seqs = ret[1]
        if not _isinstance(seqs, (list, tuple)) or _len(seqs) != 3:
            raise ValueError("get_random_costs() must return exactly 3 schedules")

        schedules = []
        for seq in seqs:
            if _isinstance(seq, (str, bytes, dict)):
                raise ValueError("each schedule must be a sequence of ids")
            try:
                seq_len = _len(seq)
            except Exception:
                raise ValueError("each schedule must be a sized sequence")
            if seq_len > MAX_SCHEDULE_LEN:
                raise ValueError("schedule is unreasonably long")
            schedules.append([_int(x) for x in seq])

        _write(out_fd, {"ok": True, "schedules": schedules})
    except _BaseException as exc:
        try:
            message = _type(exc).__name__ + ": " + _str(exc)
        except Exception:
            message = "candidate raised an exception"
        _write(out_fd, {"ok": False, "error": message[:600]})
    _exit(0)


main()
'''


def _harden_parent():
    """Best-effort: stop same-UID children reading the parent's /proc fds."""
    try:
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl(4, 0, 0, 0, 0)  # PR_SET_DUMPABLE
    except Exception:
        pass


def _limit_child():
    try:
        resource.setrlimit(resource.RLIMIT_AS,
                           (MAX_ADDRESS_SPACE, MAX_ADDRESS_SPACE))
    except Exception:
        pass
    try:
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_FILE_SIZE, MAX_FILE_SIZE))
    except Exception:
        pass
    try:
        resource.setrlimit(resource.RLIMIT_NPROC, (MAX_PROCESSES, MAX_PROCESSES))
    except Exception:
        pass
    try:
        resource.setrlimit(resource.RLIMIT_NOFILE, (MAX_OPEN_FILES, MAX_OPEN_FILES))
    except Exception:
        pass
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (3600, 3600))
    except Exception:
        pass


def _child_env(tmpdir):
    env = dict(os.environ)
    for key in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "TXN_SPEC",
                "PYTHONWARNINGS"):
        env.pop(key, None)
    # Test-only hook: lets the local test-suite provide a numpy stub on a
    # machine that does not have numpy installed.  It is never set at grading
    # time, and the candidate cannot influence the evaluator's environment.
    test_path = env.pop("EVAL_TEST_PYTHONPATH", None)
    if test_path:
        env["PYTHONPATH"] = test_path
    env["HOME"] = tmpdir
    env["TMPDIR"] = tmpdir
    env["PYTHONHASHSEED"] = "0"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _tail(path, limit=MAX_LOG_BYTES):
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            if size > limit:
                f.seek(size - limit)
            data = f.read()
        return data.decode("utf-8", "replace").strip()
    except Exception:
        return ""


def _run_candidate(reconstructed, spec_dir, time_limit):
    tmpdir = tempfile.mkdtemp(prefix="txn_eval_")
    result_file = None
    try:
        for name in ("txn_simulator.py", "workloads.py", "initial_program.py"):
            shutil.copyfile(os.path.join(spec_dir, name),
                            os.path.join(tmpdir, name))

        with open(os.path.join(tmpdir, "candidate_program.py"), "w",
                  encoding="utf-8") as f:
            f.write(reconstructed)
        with open(os.path.join(tmpdir, "_runner.py"), "w", encoding="utf-8") as f:
            f.write(RUNNER_SOURCE)

        log_path = os.path.join(tmpdir, "child.log")

        # The result is written to an already-open, unlinked file descriptor.
        # There is no path a submission could replace with a symlink or
        # hardlink in order to make the grader overwrite something else.
        result_file = tempfile.TemporaryFile()
        result_fd = result_file.fileno()

        _harden_parent()
        with open(log_path, "wb") as log_file:
            proc = subprocess.Popen(
                [sys.executable, os.path.join(tmpdir, "_runner.py"),
                 str(result_fd)],
                cwd=tmpdir,
                env=_child_env(tmpdir),
                stdin=subprocess.DEVNULL,
                stdout=log_file,
                stderr=subprocess.STDOUT,
                start_new_session=True,
                preexec_fn=_limit_child,
                pass_fds=(result_fd,),
            )

        timed_out = False
        try:
            proc.wait(timeout=time_limit)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            try:
                proc.wait(timeout=10)
            except Exception:
                pass

        if timed_out:
            return {"ok": False, "error": "time limit exceeded (%.0f s)" % time_limit}

        # Kill any grandchildren the candidate may have left behind, whether
        # or not the direct child timed out.
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except Exception:
            pass

        result_file.seek(0)
        raw = result_file.read(10 * 1024 * 1024 + 1)
        if not raw:
            tail = _tail(log_path)
            detail = (": " + tail[-300:]) if tail else ""
            return {"ok": False,
                    "error": "candidate produced no result (exit %s)%s"
                             % (proc.returncode, detail)}
        if len(raw) > 10 * 1024 * 1024:
            return {"ok": False, "error": "result is unreasonably large"}
        # The runner emits exactly one newline-free JSON object.  Reading only
        # the first line ignores any trailing bytes from a stray grandchild.
        first_line = raw.decode("utf-8", "replace").split("\n", 1)[0].strip()
        try:
            return json.loads(first_line)
        except Exception as exc:
            return {"ok": False, "error": "unreadable result: %s" % exc}
    finally:
        if result_file is not None:
            try:
                result_file.close()
            except Exception:
                pass
        shutil.rmtree(tmpdir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Pristine scoring
# ---------------------------------------------------------------------------

def _load_module_from_source(name, path, source):
    """Execute pristine task source captured before the candidate ran."""
    module = types.ModuleType(name)
    module.__file__ = path
    exec(compile(source, path, "exec"), module.__dict__)
    return module


def _validate_schedule(seq, n, label):
    if not isinstance(seq, list):
        return "%s is not a list" % label
    if len(seq) != n:
        return "%s has %d transactions, expected %d" % (label, len(seq), n)
    for value in seq:
        if type(value) is not int:
            return "%s contains a non-integer transaction id" % label
    if sorted(seq) != list(range(n)):
        return "%s is not a permutation of 0..%d" % (label, n - 1)
    return None


def _score_schedules(spec_dir, schedules, simulator_source, workloads_source):
    simulator = _load_module_from_source(
        "pristine_txn_simulator",
        os.path.join(spec_dir, "txn_simulator.py"), simulator_source)
    workloads = _load_module_from_source(
        "pristine_workloads",
        os.path.join(spec_dir, "workloads.py"), workloads_source)

    workload_json = [workloads.WORKLOAD_1, workloads.WORKLOAD_2,
                     workloads.WORKLOAD_3]
    total = 0
    for index, (seq, raw) in enumerate(zip(schedules, workload_json), start=1):
        workload = simulator.Workload(raw)
        error = _validate_schedule(seq, workload.num_txns,
                                   "schedule %d" % index)
        if error:
            return None, error
        total += int(workload.get_opt_seq_cost(seq))
    return total, None


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def _find_spec_dir():
    explicit = os.environ.get("TXN_SPEC")
    if explicit:
        return explicit
    here = os.path.dirname(os.path.abspath(__file__))
    for candidate in (os.path.join(here, "spec"),
                      os.path.join(os.path.dirname(here), "spec")):
        if os.path.isfile(os.path.join(candidate, "txn_simulator.py")):
            return candidate
    raise RuntimeError("TXN_SPEC is not set and no SPEC directory was found")


def _emit(valid, total_makespan, score, reason):
    line = json.dumps({
        "valid": bool(valid),
        "total_makespan": total_makespan,
        "score": score,
        "reason": reason,
    }, allow_nan=False)
    _write_output((line + "\n").encode("utf-8"))


def _handle(candidate_path):
    try:
        spec_dir = _find_spec_dir()
        for name in ("txn_simulator.py", "workloads.py", "initial_program.py"):
            if not os.path.isfile(os.path.join(spec_dir, name)):
                raise RuntimeError("SPEC file is missing: %s" % name)
    except Exception as exc:
        print("evaluator error: %s" % exc, file=sys.stderr)
        return 2

    if not os.path.isfile(candidate_path):
        _emit(False, None, None, "candidate file not found")
        return 0
    try:
        if os.path.getsize(candidate_path) > MAX_CANDIDATE_BYTES:
            _emit(False, None, None, "candidate file is too large")
            return 0
        with open(candidate_path, "r", encoding="utf-8") as f:
            candidate_text = f.read()
    except Exception as exc:
        _emit(False, None, None, "cannot read candidate: %s" % exc)
        return 0

    # Capture every pristine source before the untrusted program runs, so
    # scoring cannot be influenced even if the SPEC directory were writable
    # by accident.
    try:
        with open(os.path.join(spec_dir, "initial_program.py"), "r",
                  encoding="utf-8") as f:
            pristine_text = f.read()
        with open(os.path.join(spec_dir, "txn_simulator.py"), "r",
                  encoding="utf-8") as f:
            simulator_source = f.read()
        with open(os.path.join(spec_dir, "workloads.py"), "r",
                  encoding="utf-8") as f:
            workloads_source = f.read()
    except Exception as exc:
        print("evaluator error: cannot read SPEC: %s" % exc, file=sys.stderr)
        return 2

    try:
        reconstructed = _splice_candidate(pristine_text, candidate_text)
    except Exception as exc:
        _emit(False, None, None, str(exc)[:300])
        return 0

    try:
        time_limit = float(os.environ.get("EVAL_TIME_LIMIT", DEFAULT_TIME_LIMIT))
    except ValueError:
        time_limit = DEFAULT_TIME_LIMIT

    run = _run_candidate(reconstructed, spec_dir, time_limit)
    if not run.get("ok"):
        _emit(False, None, None, str(run.get("error", "candidate failed"))[:400])
        return 0

    schedules = run.get("schedules")
    if not isinstance(schedules, list) or len(schedules) != 3:
        _emit(False, None, None, "candidate did not return 3 schedules")
        return 0

    try:
        total, error = _score_schedules(spec_dir, schedules,
                                        simulator_source, workloads_source)
    except Exception as exc:
        print("evaluator error while scoring: %s" % exc, file=sys.stderr)
        return 3
    if error:
        _emit(False, None, None, error)
        return 0

    score = 1000000.0 / (1.0 + total)
    _emit(True, total, score, "ok")
    return 0


def main():
    _setup_output()
    if len(sys.argv) != 2:
        print("usage: python3 evaluator.py /path/to/initial_program.py",
              file=sys.stderr)
        return 2
    try:
        return _handle(sys.argv[1])
    except Exception as exc:
        print("evaluator error: %s" % exc, file=sys.stderr)
        return 4


if __name__ == "__main__":
    sys.exit(main())
