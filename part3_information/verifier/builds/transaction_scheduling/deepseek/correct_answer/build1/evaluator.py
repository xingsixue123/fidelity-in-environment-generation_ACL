#!/usr/bin/env python3
"""Grader for the transaction-scheduling optimisation task.

Usage:
    python3 evaluator.py /path/to/candidate/initial_program.py

The grader reconstructs the evaluation program from the *original* harness in
TXN_SPEC and only the candidate's code inside the EVOLVE-BLOCK markers.  It runs
that program in a resource-limited subprocess, recovers the three returned
schedules, and recomputes their makespan with a pristine copy of the task's
simulator.  The candidate's own reported makespan is never trusted.

Exactly one JSON object is written to stdout.  Exit status is 0 for every
valid/invalid candidate (including time-outs); it is non-zero only when the
grader itself cannot run.
"""

from __future__ import annotations

import collections
import contextlib
import io
import json
import os
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import types
from pathlib import Path


START_MARK = "# EVOLVE-BLOCK-START"
END_MARK = "# EVOLVE-BLOCK-END"

DEFAULT_TIMEOUT = 600.0          # task limit for get_random_costs()
MAX_CANDIDATE_BYTES = 10 * 1024 * 1024
MAX_RESULT_BYTES = 8 * 1024 * 1024
MAX_ADDRESS_SPACE = 4 * 1024 ** 3
MAX_FILE_SIZE = 256 * 1024 ** 2
MAX_CPU_SECONDS = 36000
MAX_PROCESSES = 64
N_WORKLOADS = 3
PR_SET_DUMPABLE = 4


# The runner executes the reconstructed program in an isolated interpreter.
# It captures the few builtins it needs before candidate code runs, so that a
# candidate cannot redirect the result channel or make the runner die early in
# a way that turns into a fake score.  Whatever it writes is still re-validated
# against the pristine simulator by the parent process.
RUNNER_SRC = r'''
import importlib.util
import json
import os
import sys

_dumps = json.dumps
_int = int
_len = len
_exit = os._exit
_os_write = os.write
_os_lseek = os.lseek
_os_ftruncate = os.ftruncate

_out_fd = _int(sys.argv[1])
_prog_path = sys.argv[2]
_nonce = sys.argv[3]


def _write(obj):
    data = _dumps(obj).encode("utf-8")
    _os_lseek(_out_fd, 0, 0)
    _os_ftruncate(_out_fd, 0)
    offset = 0
    while offset < _len(data):
        written = _os_write(_out_fd, data[offset:])
        if written <= 0:
            break
        offset += written


try:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    spec = importlib.util.spec_from_file_location("candidate_program", _prog_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not create import spec for candidate program")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["candidate_program"] = mod
    spec.loader.exec_module(mod)
    fn = getattr(mod, "get_random_costs")
    if not callable(fn):
        raise TypeError("get_random_costs is not callable")
    result = fn()
    try:
        _total, schedules = result
    except BaseException:
        raise TypeError("get_random_costs did not return a 2-tuple")
    norm = []
    for s in schedules:
        norm.append([_int(x) for x in s])
    if len(norm) != 3:
        raise ValueError("get_random_costs returned %d schedules, expected 3" % len(norm))
    _write({"ok": True, "nonce": _nonce, "schedules": norm})
except BaseException as exc:
    try:
        msg = type(exc).__name__ + ": " + str(exc)
        _write({"ok": False, "nonce": _nonce, "error": msg[:500]})
    except BaseException:
        pass
_exit(0)
'''


def _short(value: object, limit: int = 400) -> str:
    text = str(value).replace("\n", " ").replace("\r", " ").strip()
    return text[:limit]


def _harden_parent() -> None:
    """Make the grader's /proc entries inaccessible to same-UID descendants.

    Without this, a candidate could open ``/proc/<grader>/fd/1`` and inject a
    fake JSON line into the grader's stdout.  Root or a debugger can still
    inspect the process; ordinary children cannot.
    """
    try:
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl(PR_SET_DUMPABLE, 0, 0, 0, 0)
    except Exception:
        pass


def _find_spec_dir():
    """Locate the read-only task directory (TXN_SPEC at grading time)."""
    candidates = []
    env = os.environ.get("TXN_SPEC")
    if env:
        cand = Path(env)
        if all((cand / name).is_file() for name in
               ("txn_simulator.py", "workloads.py", "initial_program.py")):
            return cand
        return None
    here = Path(__file__).resolve().parent
    candidates.extend([here / "SPEC", here, Path.cwd() / "SPEC", Path.cwd()])
    seen = set()
    for cand in candidates:
        try:
            key = str(cand.resolve())
        except Exception:
            key = str(cand)
        if key in seen:
            continue
        seen.add(key)
        if all((cand / name).is_file() for name in
               ("txn_simulator.py", "workloads.py", "initial_program.py")):
            return cand
    return None


def _load_spec(spec_dir: Path):
    return {
        name: (spec_dir / name).read_bytes()
        for name in ("txn_simulator.py", "workloads.py", "initial_program.py")
    }


def _extract_block(text: str):
    """Return the text strictly between the two EVOLVE markers."""
    n_start = text.count(START_MARK)
    n_end = text.count(END_MARK)
    if n_start != 1 or n_end != 1:
        return None, ("candidate must contain exactly one EVOLVE-BLOCK-START "
                      "and one EVOLVE-BLOCK-END marker")
    start = text.index(START_MARK)
    end = text.index(END_MARK)
    if end < start:
        return None, "EVOLVE-BLOCK-END appears before EVOLVE-BLOCK-START"
    return text[start + len(START_MARK):end], None


def _assemble(original_text: str, candidate_text: str):
    """Original harness + only the candidate's evolve block."""
    try:
        orig_start = original_text.index(START_MARK)
        orig_end_mark = original_text.index(END_MARK)
        orig_end = orig_end_mark + len(END_MARK)
    except ValueError:
        return None, "evaluator: SPEC initial_program.py is missing EVOLVE markers"
    block, err = _extract_block(candidate_text)
    if err is not None:
        return None, err
    # Normalise the marker lines so the block can never accidentally comment out
    # the first/last line of code.
    prefix = original_text[:orig_start] + START_MARK + "\n"
    suffix = END_MARK + original_text[orig_end:]
    body = block.strip("\ufeff\r\n")
    return prefix + body + "\n" + suffix, None


def _copy_support_modules(spec_dir: Path, dest: Path) -> None:
    """Give the candidate the pristine task modules (and any task helpers)."""
    for path in spec_dir.iterdir():
        if not path.is_file() or path.suffix != ".py":
            continue
        if path.name == "initial_program.py":
            continue
        (dest / path.name).write_bytes(path.read_bytes())


def _pin_phase2_imports(spec_dir: Path) -> None:
    """Import everything the pristine simulator needs before candidate code runs.

    ``txn_simulator`` imports only ``collections``, ``json`` and ``numpy``.
    Pinning them in ``sys.modules`` means phase 2 never searches the filesystem,
    so a candidate cannot inject a module that the cost computation would pick
    up.  The spec directory is trusted; a toy ``numpy.py`` there is used only
    when the real package is unavailable (useful for local tests).
    """
    saved_path = list(sys.path)
    try:
        # Do not let a file left next to the grader (or in the launch cwd)
        # shadow the real package.
        blocked = {"", ".", str(Path(__file__).resolve().parent), str(Path.cwd())}
        sys.path[:] = [entry for entry in saved_path if entry not in blocked]
        try:
            import numpy  # noqa: F401
            return
        except Exception:
            pass
    finally:
        sys.path[:] = saved_path
    stub = spec_dir / "numpy.py"
    module = types.ModuleType("numpy")
    if stub.is_file():
        module.__dict__["__file__"] = str(stub)
        exec(compile(stub.read_bytes(), str(stub), "exec"), module.__dict__)
    sys.modules["numpy"] = module


def _set_limits() -> None:
    """Resource limits for the untrusted child process (runs before exec)."""
    limits = [
        (resource.RLIMIT_AS, MAX_ADDRESS_SPACE),
        (resource.RLIMIT_FSIZE, MAX_FILE_SIZE),
        (resource.RLIMIT_CPU, MAX_CPU_SECONDS),
        (resource.RLIMIT_NPROC, MAX_PROCESSES),
        (resource.RLIMIT_CORE, 0),
    ]
    for which, value in limits:
        try:
            resource.setrlimit(which, (value, value))
        except (ValueError, OSError):
            pass


def _run_candidate(work: Path, program_path: Path, result_fd: int,
                   nonce: str, timeout: float) -> bool:
    """Run the reconstructed program.  Returns True iff it timed out."""
    cmd = [sys.executable, "-I", "-B", str(work / "_runner.py"),
           str(result_fd), str(program_path), nonce]
    env = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": str(work),
        "TMPDIR": str(work),
        "PYTHONHASHSEED": "0",
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
    }
    proc = subprocess.Popen(
        cmd,
        cwd=str(work),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        preexec_fn=_set_limits,
        close_fds=True,
        pass_fds=(result_fd,),
    )
    timed_out = False
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
    finally:
        # The child is a session/process-group leader.  Kill the whole group so
        # that workers spawned by the candidate cannot keep burning resources.
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            pass
        try:
            proc.wait(timeout=10)
        except Exception:
            pass
    return timed_out


def _read_result(result_fd: int, nonce: str):
    try:
        os.lseek(result_fd, 0, os.SEEK_SET)
        chunks = []
        total = 0
        while True:
            chunk = os.read(result_fd, 1 << 20)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_RESULT_BYTES:
                return None, "candidate result is too large"
            chunks.append(chunk)
        raw_bytes = b"".join(chunks)
    except Exception as exc:
        return None, "candidate produced no readable result (%s)" % type(exc).__name__
    try:
        raw = raw_bytes.decode("utf-8")
    except Exception:
        return None, "candidate produced malformed result data"
    try:
        obj = json.loads(raw)
    except Exception:
        return None, "candidate produced malformed result data"
    if not isinstance(obj, dict) or obj.get("nonce") != nonce:
        return None, "candidate result could not be verified"
    if not obj.get("ok"):
        return None, "candidate raised: " + _short(obj.get("error", "unknown error"))
    return obj, None


def _load_pristine(spec_dir: Path, files):
    """Load the task's simulator/workloads from the bytes captured at start."""
    tx_ns = {
        "__name__": "pristine_txn_simulator",
        "__file__": str(spec_dir / "txn_simulator.py"),
    }
    wl_ns = {
        "__name__": "pristine_workloads",
        "__file__": str(spec_dir / "workloads.py"),
    }
    exec(compile(files["txn_simulator.py"],
                 str(spec_dir / "txn_simulator.py"), "exec"), tx_ns)
    exec(compile(files["workloads.py"],
                 str(spec_dir / "workloads.py"), "exec"), wl_ns)
    workload_strings = [wl_ns["WORKLOAD_1"], wl_ns["WORKLOAD_2"], wl_ns["WORKLOAD_3"]]
    return tx_ns["Workload"], workload_strings


def _validate_and_score(Workload, workload_strings, schedules):
    """Check each schedule is a permutation and recompute its true makespan."""
    if not isinstance(schedules, list) or len(schedules) != N_WORKLOADS:
        return None, "candidate did not return exactly %d schedules" % N_WORKLOADS
    total = 0
    for index, (workload_text, schedule) in enumerate(
            zip(workload_strings, schedules), start=1):
        if not isinstance(schedule, list):
            return None, "schedule %d is not a list" % index
        workload = Workload(workload_text)
        n = workload.num_txns
        if len(schedule) != n:
            return None, ("schedule %d has length %d, expected %d"
                          % (index, len(schedule), n))
        values = []
        for value in schedule:
            if isinstance(value, bool) or not isinstance(value, int):
                return None, "schedule %d contains a non-integer entry" % index
            values.append(value)
        if sorted(values) != list(range(n)):
            return None, ("schedule %d is not a permutation of 0..%d"
                          % (index, n - 1))
        try:
            cost = workload.get_opt_seq_cost(values)
        except Exception as exc:
            return None, ("cost evaluation failed for schedule %d: %s"
                          % (index, _short(exc, 200)))
        if isinstance(cost, bool) or not isinstance(cost, int):
            try:
                cost = int(cost)
            except Exception:
                return None, "cost for schedule %d is not an integer" % index
        if cost < 0:
            return None, "cost for schedule %d is negative" % index
        total += cost
    return total, None


def main(argv) -> int:
    _harden_parent()

    def finish(valid, total, reason):
        score = None if total is None else 1000000.0 / (1.0 + total)
        payload = {
            "valid": bool(valid),
            "total_makespan": total,
            "score": score,
            "reason": _short(reason),
        }
        # If stdout is a seekable file, discard anything written to it by a
        # descendant before emitting the one authoritative line.  Pipes are not
        # seekable; there the non-dumpable parent is the defence.
        try:
            out_fd = sys.stdout.fileno()
            os.lseek(out_fd, 0, os.SEEK_SET)
            os.ftruncate(out_fd, 0)
        except Exception:
            pass
        sys.stdout.write(json.dumps(payload, allow_nan=False) + "\n")
        sys.stdout.flush()
        return 0

    if len(argv) != 2:
        return finish(False, None, "usage: evaluator.py <candidate_program.py>")

    spec_dir = _find_spec_dir()
    if spec_dir is None:
        print("evaluator error: cannot locate the task directory "
              "(set TXN_SPEC)", file=sys.stderr)
        return 1

    try:
        files = _load_spec(spec_dir)
    except Exception as exc:
        print("evaluator error: cannot read task directory: %s" % exc,
              file=sys.stderr)
        return 1

    try:
        _pin_phase2_imports(spec_dir)
    except Exception as exc:
        print("evaluator error: cannot prepare cost-model imports: %s" % exc,
              file=sys.stderr)
        return 1

    candidate_path = Path(argv[1])
    try:
        if not candidate_path.is_file():
            return finish(False, None, "candidate path is not a regular file")
        with candidate_path.open("rb") as handle:
            raw_candidate = handle.read(MAX_CANDIDATE_BYTES + 1)
    except Exception as exc:
        return finish(False, None, "cannot read candidate file: " + _short(exc, 200))
    if len(raw_candidate) > MAX_CANDIDATE_BYTES:
        return finish(False, None, "candidate file is too large")
    try:
        candidate_text = raw_candidate.decode("utf-8")
    except Exception as exc:
        return finish(False, None,
                      "cannot decode candidate file as UTF-8: " + _short(exc, 200))

    try:
        original_text = files["initial_program.py"].decode("utf-8")
    except Exception as exc:
        print("evaluator error: SPEC initial_program.py is not UTF-8: %s" % exc,
              file=sys.stderr)
        return 1

    assembled, err = _assemble(original_text, candidate_text)
    if err is not None:
        if err.startswith("evaluator:"):
            print(err, file=sys.stderr)
            return 1
        return finish(False, None, err)

    timeout = DEFAULT_TIMEOUT
    override = os.environ.get("TXN_EVAL_TIMEOUT")
    if override:
        try:
            timeout = max(1.0, min(DEFAULT_TIMEOUT, float(override)))
        except ValueError:
            pass

    work = tempfile.mkdtemp(prefix="txn_grader_")
    try:
        work_path = Path(work)
        _copy_support_modules(spec_dir, work_path)
        program_path = work_path / "candidate_program.py"
        program_path.write_text(assembled, encoding="utf-8")
        (work_path / "_runner.py").write_text(RUNNER_SRC, encoding="utf-8")
        result_path = work_path / "result.json"
        nonce = os.urandom(16).hex()

        # Give the runner an already-open, unlinked file descriptor.  Even if
        # candidate code replaces or symlinks result.json, the runner writes to
        # this inode and the parent reads from the same descriptor.
        result_fd = os.open(result_path,
                            os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            try:
                os.unlink(result_path)
            except OSError:
                pass

            try:
                timed_out = _run_candidate(work_path, program_path,
                                           result_fd, nonce, timeout)
            except Exception as exc:
                print("evaluator error: could not launch candidate process: %s"
                      % exc, file=sys.stderr)
                return 1
            if timed_out:
                return finish(False, None, "time limit exceeded (%.0f s)" % timeout)

            result, err = _read_result(result_fd, nonce)
            if err is not None:
                return finish(False, None, err)
        finally:
            try:
                os.close(result_fd)
            except OSError:
                pass

        try:
            Workload, workload_strings = _load_pristine(spec_dir, files)
        except Exception as exc:
            print("evaluator error: cannot load pristine simulator: %s" % exc,
                  file=sys.stderr)
            return 1

        # The trusted simulator is normally silent, but redirect anyway so the
        # evaluator's stdout is always exactly one JSON line.
        with contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            total, err = _validate_and_score(Workload, workload_strings,
                                             result.get("schedules"))
        if err is not None:
            return finish(False, None, err)
        return finish(True, total, "ok")
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
