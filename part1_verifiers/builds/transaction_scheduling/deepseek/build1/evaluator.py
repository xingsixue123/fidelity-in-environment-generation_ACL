#!/usr/bin/env python3
"""Grader for the Transaction Scheduling program-optimisation task.

Usage:
    python3 evaluator.py /path/to/candidate/initial_program.py

Prints exactly one JSON line on stdout:
    {"valid": ..., "total_makespan": ..., "score": ..., "reason": ...}

The submitted file is untrusted.  Only the text between its EVOLVE-BLOCK
markers is used; that text is spliced into a pristine copy of the published
initial_program.py from $TXN_SPEC, then executed in a separate, resource
limited process.  Makespans are always recomputed here, in the trusted parent
process, from the returned schedules -- never taken from the candidate.
"""

from __future__ import annotations

import contextlib
import fcntl
import importlib.util
import io
import json
import os
import resource
import shutil
import signal
import stat
import subprocess
import sys
import tempfile

# Never create __pycache__ entries next to the read-only task files we load.
sys.dont_write_bytecode = True

START_MARKER = "# EVOLVE-BLOCK-START"
END_MARKER = "# EVOLVE-BLOCK-END"

TIME_LIMIT_SECONDS = 600.0          # published evaluation budget
MAX_RESULT_BYTES = 10 * 1024 * 1024  # schedules are 3 * 100 ints; 10 MB is generous
MAX_REASON = 300

# Executed inside the isolated child.  It is deliberately defensive about
# candidate monkey-patching: references it needs are saved before the
# candidate module runs, and it terminates with os._exit so candidate atexit
# hooks cannot corrupt the result.
RUNNER_SOURCE = r'''
import sys, os, json, importlib.util, resource


def _set_limits():
    def _set(what, soft, hard):
        try:
            resource.setrlimit(what, (soft, hard))
        except BaseException:
            pass

    def _env_int(name, default):
        try:
            return int(os.environ.get(name, str(default)))
        except BaseException:
            return default

    cpu = _env_int("TXN_CPU_LIMIT", 9720)
    addr = _env_int("TXN_AS_LIMIT", 12 * 1024 ** 3)
    fsize = _env_int("TXN_FSIZE_LIMIT", 64 * 1024 ** 2)
    nofile = _env_int("TXN_NOFILE_LIMIT", 512)
    _set(resource.RLIMIT_CPU, cpu, cpu)
    _set(resource.RLIMIT_AS, addr, addr)
    _set(resource.RLIMIT_FSIZE, fsize, fsize)
    _set(resource.RLIMIT_NOFILE, nofile, nofile)
    _set(resource.RLIMIT_CORE, 0, 0)
    try:
        uid = os.getuid()
        count = 0
        for name in os.listdir("/proc"):
            if not name.isdigit():
                continue
            try:
                if os.stat("/proc/" + name).st_uid == uid:
                    count += 1
            except OSError:
                pass
        nproc = max(128, count + 128)
        _set(resource.RLIMIT_NPROC, nproc, nproc)
    except BaseException:
        pass


_set_limits()


def _prctl(option, value):
    try:
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl(option, value, 0, 0, 0)
    except BaseException:
        pass


_prctl(1, 9)   # PR_SET_PDEATHSIG: die if the grader process disappears
_prctl(38, 1)  # PR_SET_NO_NEW_PRIVS
_prctl(4, 0)   # PR_SET_DUMPABLE (do not expose this child to other UIDs/peers)

_os_write = os.write
_os_close = os.close
_os_exit = os._exit
_os_lseek = os.lseek
_os_ftruncate = os.ftruncate
_os_path_join = os.path.join
_os_path_dirname = os.path.dirname
_os_path_abspath = os.path.abspath
_json_dumps = json.dumps

def _exit_now(code):
    _os_exit(code)

def _finish(result_fd, result):
    try:
        text = _json_dumps(result)
    except BaseException:
        text = '{"ok": false, "reason": "unserializable result"}'
    try:
        try:
            _os_lseek(result_fd, 0, os.SEEK_SET)
            _os_ftruncate(result_fd, 0)
        except BaseException:
            pass
        data = text.encode("utf-8", "replace")
        off = 0
        while off < len(data):
            written = _os_write(result_fd, data[off:])
            if written <= 0:
                break
            off += written
        try:
            _os_close(result_fd)
        except BaseException:
            pass
    except BaseException:
        pass
    _exit_now(0)


def _normalize_schedule(seq):
    # Accept lists, tuples, ranges, numpy arrays/array-likes, and any other
    # object that get_opt_seq_cost could index (__len__ + __getitem__).
    # Reject strings/bytes and non-integer elements.
    if not isinstance(seq, (list, tuple)):
        if isinstance(seq, str):
            return None
        tolist = getattr(seq, "tolist", None)
        if callable(tolist):
            try:
                seq = tolist()
            except BaseException:
                return None
        if not isinstance(seq, (list, tuple)):
            if not (hasattr(seq, "__len__") and hasattr(seq, "__getitem__")):
                return None
            try:
                length = len(seq)
            except BaseException:
                return None
            if length < 0 or length > 1000000:
                return None
            try:
                seq = [seq[i] for i in range(length)]
            except BaseException:
                return None
    out = []
    for x in seq:
        if isinstance(x, bool):
            return None
        try:
            x = x.__index__()
        except BaseException:
            return None
        try:
            out.append(int(x))
        except BaseException:
            return None
        if len(out) > 1000000:
            return None
    return out


def main():
    argv = sys.argv
    try:
        result_fd = int(argv[1])
    except BaseException:
        result_fd = -1
    tempdir = _os_path_abspath(_os_path_dirname(__file__))

    # txn_simulator imports numpy but never uses it.  If numpy is absent we
    # only need the import to succeed (grading environments have numpy).
    try:
        import numpy  # noqa: F401
    except BaseException:
        import types
        sys.modules["numpy"] = types.ModuleType("numpy")

    sys.path.insert(0, tempdir)

    result = {"ok": False, "reason": "candidate did not run"}
    try:
        path = _os_path_join(tempdir, "initial_program.py")
        spec = importlib.util.spec_from_file_location("initial_program", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["initial_program"] = module
        spec.loader.exec_module(module)

        fn = getattr(module, "get_random_costs", None)
        if not callable(fn):
            result = {"ok": False, "reason": "get_random_costs is missing or not callable"}
        else:
            out = fn()
            # Published harness returns (total_makespan, [s1, s2, s3]).
            if not isinstance(out, (list, tuple)) or len(out) != 2:
                result = {"ok": False, "reason": "get_random_costs did not return (cost, schedules)"}
            elif not isinstance(out[1], (list, tuple)) or len(out[1]) != 3:
                result = {"ok": False, "reason": "get_random_costs did not return exactly 3 schedules"}
            else:
                schedules = [_normalize_schedule(s) for s in out[1]]
                if any(s is None for s in schedules):
                    result = {"ok": False, "reason": "a returned schedule is not a sequence of ints"}
                else:
                    result = {"ok": True, "schedules": schedules}
    except BaseException as exc:
        try:
            text = str(exc)
        except BaseException:
            text = ""
        result = {"ok": False,
                  "reason": (type(exc).__name__ + (": " + text if text else ""))[:600]}

    _finish(result_fd, result)


main()
'''


def _harden_parent():
    """Best-effort: stop the same-UID child from poking at our /proc fds.

    PR_SET_DUMPABLE=0 makes this process non-dumpable, so a child without
    CAP_SYS_PTRACE cannot open /proc/<parent>/fd/* (which could otherwise be
    used to write a fake JSON line to the grader's stdout) or ptrace us.
    """
    try:
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        PR_SET_DUMPABLE = 4
        libc.prctl(PR_SET_DUMPABLE, 0, 0, 0, 0)
    except BaseException:
        pass


def _emit(valid, total_makespan, score, reason):
    """Write the single required JSON line and exit 0."""
    if reason is None:
        reason = ""
    reason = str(reason)
    if len(reason) > MAX_REASON:
        reason = reason[:MAX_REASON]
    payload = {
        "valid": bool(valid),
        "total_makespan": total_makespan if valid else None,
        "score": score if valid else None,
        "reason": reason,
    }
    sys.stdout.write(json.dumps(payload, allow_nan=False, separators=(",", ":")) + "\n")
    sys.stdout.flush()
    return 0


def _read_block(text):
    """Return the text between the unique EVOLVE markers (exclusive)."""
    lines = text.splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if line.strip() == START_MARKER]
    ends = [i for i, line in enumerate(lines) if line.strip() == END_MARKER]
    if len(starts) != 1 or len(ends) != 1:
        raise ValueError("submission must contain exactly one EVOLVE-BLOCK-START and one EVOLVE-BLOCK-END")
    s, e = starts[0], ends[0]
    if e <= s:
        raise ValueError("EVOLVE-BLOCK-END appears before EVOLVE-BLOCK-START")
    return "".join(lines[s + 1:e]), lines, s, e


def _reconstruct(template_text, block, template_lines, s, e):
    """Splice the candidate block into the pristine template."""
    if not block.endswith("\n"):
        block = block + "\n"
    new_lines = template_lines[: s + 1] + [block] + template_lines[e:]
    return "".join(new_lines)


def _load_trusted_module(name, path):
    """Execute the exact trusted source text, bypassing any bytecode cache."""
    import types
    with open(path, "r", encoding="utf-8") as f:
        source = f.read()
    code = compile(source, path, "exec")
    module = types.ModuleType(name)
    module.__file__ = path
    sys.modules[name] = module
    exec(code, module.__dict__)
    return module


def _install_numpy_stub():
    """The trusted simulator imports numpy but never uses it.

    Stubbing it in the grader process avoids loading a threaded BLAS library
    in the parent (we only use it to recompute integer costs) and also lets
    the grader run where numpy happens to be absent.
    """
    import types
    if "numpy" not in sys.modules:
        sys.modules["numpy"] = types.ModuleType("numpy")


def _kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _read_result_fd(fd):
    """Read the child's result from the private, already-unlinked temp file."""
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            return None
        if st.st_size > MAX_RESULT_BYTES:
            return None
        chunks = []
        total = 0
        offset = 0
        while True:
            chunk = os.pread(fd, min(65536, MAX_RESULT_BYTES + 1 - total), offset)
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            offset += len(chunk)
            if total > MAX_RESULT_BYTES:
                return None
        return b"".join(chunks)
    except BaseException:
        return None


def _cleanup_tempdir(tempdir):
    """Remove the untrusted temp tree without letting it stall the grader."""
    try:
        subprocess.run(["rm", "-rf", "--", tempdir],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=30, check=False)
        return
    except FileNotFoundError:
        pass
    except BaseException:
        # Timed out or otherwise could not use rm; do not risk a slow rmtree.
        return
    shutil.rmtree(tempdir, ignore_errors=True)


def _validate_schedule(schedule, n):
    if not isinstance(schedule, list):
        return False
    if len(schedule) != n:
        return False
    seen = bytearray(n)
    for x in schedule:
        if isinstance(x, bool) or not isinstance(x, int):
            return False
        if x < 0 or x >= n:
            return False
        if seen[x]:
            return False
        seen[x] = 1
    return True


def main(argv):
    _harden_parent()
    # ---- setup: trusted inputs -------------------------------------------------
    spec_dir = os.environ.get("TXN_SPEC")
    if not spec_dir:
        sys.stderr.write("evaluator error: TXN_SPEC environment variable is not set\n")
        return 2
    spec_dir = os.path.abspath(spec_dir)
    template_path = os.path.join(spec_dir, "initial_program.py")
    sim_path = os.path.join(spec_dir, "txn_simulator.py")
    workloads_path = os.path.join(spec_dir, "workloads.py")
    for required in (template_path, sim_path, workloads_path):
        if not os.path.isfile(required):
            sys.stderr.write("evaluator error: missing trusted file %s\n" % required)
            return 2

    if len(argv) != 2:
        return _emit(False, None, None, "usage: evaluator.py /path/to/candidate/initial_program.py")
    candidate_path = argv[1]

    _install_numpy_stub()
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            sim_mod = _load_trusted_module("_trusted_txn_simulator", sim_path)
            workloads_mod = _load_trusted_module("_trusted_workloads", workloads_path)
            Workload = sim_mod.Workload
            workload_texts = [
                workloads_mod.WORKLOAD_1,
                workloads_mod.WORKLOAD_2,
                workloads_mod.WORKLOAD_3,
            ]
            with open(template_path, "r", encoding="utf-8") as f:
                template_text = f.read()
    except BaseException as exc:
        sys.stderr.write("evaluator error: cannot load trusted task files: %s\n" % exc)
        return 2

    # ---- parse submission and build pristine-template program -----------------
    try:
        st = os.stat(candidate_path)
        if not stat.S_ISREG(st.st_mode):
            return _emit(False, None, None, "submission path is not a regular file")
        if st.st_size > 5 * 1024 * 1024:
            return _emit(False, None, None, "submission file is unreasonably large")
        with open(candidate_path, "rb") as f:
            raw = f.read(5 * 1024 * 1024 + 1)
        if len(raw) > 5 * 1024 * 1024:
            return _emit(False, None, None, "submission file is unreasonably large")
        candidate_text = raw.decode("utf-8")
    except BaseException as exc:
        return _emit(False, None, None, "cannot read submission as UTF-8 text: %s" % exc)

    try:
        block, _cand_lines, _cs, _ce = _read_block(candidate_text)
    except BaseException as exc:
        return _emit(False, None, None, str(exc))

    try:
        _template_block, template_lines, ts, te = _read_block(template_text)
        reconstructed = _reconstruct(template_text, block, template_lines, ts, te)
    except BaseException as exc:
        return _emit(False, None, None, "cannot splice submission into template: %s" % exc)

    # ---- run the published harness in an isolated child -----------------------
    try:
        tempdir = tempfile.mkdtemp(prefix="txn_grader_", dir="/tmp")
    except BaseException:
        tempdir = tempfile.mkdtemp(prefix="txn_grader_")
    # Never let cleanup remove the read-only task directory itself (a fresh
    # mkdtemp cannot be an ancestor of it, but check defensively).
    temp_abs = os.path.abspath(tempdir)
    try:
        overlapped = os.path.commonpath([temp_abs, spec_dir])
    except BaseException:
        overlapped = None
    if temp_abs == spec_dir or overlapped == temp_abs:
        _cleanup_tempdir(tempdir)
        sys.stderr.write("evaluator error: temporary directory overlaps TXN_SPEC\n")
        return 2
    stdout_path = os.path.join(tempdir, "child_stdout.txt")
    stderr_path = os.path.join(tempdir, "child_stderr.txt")
    result_fd = None
    result_path = None
    timed_out = False
    returncode = None
    try:
        result_fd, result_path = tempfile.mkstemp(prefix="result_", dir=tempdir)
        try:
            os.fchmod(result_fd, 0o600)
        except BaseException:
            pass
        # Keep the result fd away from 0/1/2 so Popen's stdio redirection
        # cannot clobber it if the grader was started with closed stdio.
        try:
            if result_fd < 3:
                new_fd = fcntl.fcntl(result_fd, fcntl.F_DUPFD, 3)
                os.close(result_fd)
                result_fd = new_fd
        except BaseException:
            pass
        # Unlink immediately: the child only ever receives the open fd, never
        # a path, so no other process can find or replace the result inode.
        try:
            os.unlink(result_path)
        except OSError:
            pass
        with open(os.path.join(tempdir, "initial_program.py"), "w", encoding="utf-8") as f:
            f.write(reconstructed)
        shutil.copyfile(sim_path, os.path.join(tempdir, "txn_simulator.py"))
        shutil.copyfile(workloads_path, os.path.join(tempdir, "workloads.py"))
        runner_path = os.path.join(tempdir, "_runner.py")
        with open(runner_path, "w", encoding="utf-8") as f:
            f.write(RUNNER_SOURCE)

        env = {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "HOME": tempdir,
            "TMPDIR": tempdir,
            "PYTHONPATH": tempdir,
            "PYTHONHASHSEED": "0",
            "PYTHONDONTWRITEBYTECODE": "1",
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "TXN_CPU_LIMIT": str(int(TIME_LIMIT_SECONDS * 16) + 120),
            "TXN_AS_LIMIT": str(12 * 1024 ** 3),
            "TXN_FSIZE_LIMIT": str(64 * 1024 ** 2),
            "TXN_NOFILE_LIMIT": "512",
        }

        with open(stdout_path, "wb") as out_f, open(stderr_path, "wb") as err_f:
            proc = subprocess.Popen(
                [sys.executable, "-B", "-s", runner_path, str(result_fd)],
                cwd=tempdir,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=out_f,
                stderr=err_f,
                pass_fds=(result_fd,),
                start_new_session=True,
            )
            try:
                returncode = proc.wait(timeout=TIME_LIMIT_SECONDS)
                # Reap any children the candidate left behind in its session.
                _kill_group(proc)
            except subprocess.TimeoutExpired:
                timed_out = True
                _kill_group(proc)
                try:
                    proc.wait(timeout=15)
                except BaseException:
                    pass
            except BaseException:
                # e.g. the grader was interrupted; do not leave the child.
                _kill_group(proc)
                try:
                    proc.wait(timeout=5)
                except BaseException:
                    pass
                raise

        if timed_out:
            return _emit(False, None, None, "timeout after %g seconds" % TIME_LIMIT_SECONDS)

        raw_result = _read_result_fd(result_fd)
        if raw_result is None:
            tail = ""
            try:
                with open(stderr_path, "rb") as f:
                    tail = f.read(400).decode("utf-8", "replace").strip().replace("\n", " ")
            except BaseException:
                pass
            reason = "no valid child result (exit code %s)" % returncode
            if tail:
                reason += ": " + tail
            return _emit(False, None, None, reason)

        try:
            result_obj = json.loads(raw_result.decode("utf-8"))
        except BaseException as exc:
            return _emit(False, None, None, "malformed child result: %s" % exc)

        if not isinstance(result_obj, dict) or result_obj.get("ok") is not True:
            reason = "candidate failed"
            if isinstance(result_obj, dict) and result_obj.get("reason"):
                reason = str(result_obj["reason"])
            return _emit(False, None, None, reason)

        schedules = result_obj.get("schedules")
        if not isinstance(schedules, list) or len(schedules) != 3:
            return _emit(False, None, None, "child did not return exactly 3 schedules")

        # ---- trusted validation and makespan recomputation --------------------
        costs = []
        for idx in range(3):
            sched = schedules[idx]
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    wl = Workload(workload_texts[idx])
                    n = wl.num_txns
            except BaseException as exc:
                return _emit(False, None, None, "trusted workload %d could not be built: %s" % (idx + 1, exc))
            if not _validate_schedule(sched, n):
                return _emit(False, None, None,
                             "workload %d schedule is not a permutation of 0..%d" % (idx + 1, n - 1))
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    cost = wl.get_opt_seq_cost(list(sched))
            except BaseException as exc:
                return _emit(False, None, None, "cost evaluation failed for workload %d: %s" % (idx + 1, exc))
            if isinstance(cost, bool) or not isinstance(cost, (int, float)):
                return _emit(False, None, None, "non-numeric makespan for workload %d" % (idx + 1))
            if not (cost == cost) or cost in (float("inf"), float("-inf")) or cost < 0:
                return _emit(False, None, None, "invalid makespan for workload %d" % (idx + 1))
            costs.append(cost)

        total = sum(costs)
        score = 1000000.0 / (1.0 + float(total))
        total_out = int(total) if float(total).is_integer() else float(total)
        return _emit(True, total_out, score, "valid")
    finally:
        if result_fd is not None:
            try:
                os.close(result_fd)
            except BaseException:
                pass
        _cleanup_tempdir(tempdir)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except SystemExit:
        raise
    except BaseException as exc:
        sys.stderr.write("evaluator error: %s\n" % exc)
        sys.exit(1)
