#!/usr/bin/env python3
import contextlib
import importlib.util
import json
import math
import os
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time

sys.dont_write_bytecode = True

START_MARKER = "# EVOLVE-BLOCK-START"
END_MARKER = "# EVOLVE-BLOCK-END"
MAX_CANDIDATE_BYTES = 5 * 1024 * 1024
MAX_RESULT_BYTES = 256 * 1024
DEFAULT_TIME_BUDGET = 600.0
HARD_KILL_GRACE = 10.0
NUM_WORKLOADS = 3


class CandidateError(Exception):
    pass


_CHILD_CODE = r'''
import os
import sys

_getattr = getattr
_callable = callable
_isinstance = isinstance
_len = len
_int = int
_float = float
_memoryview = memoryview
_dumps = __import__("json").dumps
_write = os.write
_close = os.close
_exit = os._exit
_signal = __import__("signal")
_setitimer = _signal.setitimer
_signal_signal = _signal.signal
_SIGALRM = _signal.SIGALRM
_SIG_DFL = _signal.SIG_DFL
_ITIMER_REAL = _signal.ITIMER_REAL


def _safe_error(exc):
    try:
        name = type(exc).__name__
    except BaseException:
        name = "Exception"
    try:
        message = str(exc)
    except BaseException:
        message = ""
    message = message[:500]
    return name + ": " + message if message else name


def _set_limits():
    try:
        import resource
    except BaseException:
        return
    limits = (
        ("RLIMIT_CORE", 0),
        ("RLIMIT_CPU", 8000),
        ("RLIMIT_AS", 12 * 1024 * 1024 * 1024),
        ("RLIMIT_FSIZE", 512 * 1024 * 1024),
        ("RLIMIT_NPROC", 1024),
        ("RLIMIT_NOFILE", 256),
    )
    for name, value in limits:
        try:
            key = getattr(resource, name)
            soft, hard = resource.getrlimit(key)
            if hard != resource.RLIM_INFINITY and value > hard:
                value = hard
            resource.setrlimit(key, (value, value))
        except BaseException:
            pass


def _to_number(value):
    if _isinstance(value, bool):
        raise TypeError("makespan must be a number")
    if _isinstance(value, _int):
        return _int(value)
    if _isinstance(value, _float):
        return _float(value)
    index = _getattr(value, "__index__", None)
    if index is not None:
        return _int(index())
    as_float = _getattr(value, "__float__", None)
    if as_float is not None:
        return _float(as_float())
    raise TypeError("makespan must be a number")


def _to_int(value):
    if _isinstance(value, bool):
        raise TypeError("schedule entries must be integers")
    if _isinstance(value, _int):
        return _int(value)
    index = _getattr(value, "__index__", None)
    if index is not None:
        return _int(index())
    raise TypeError("schedule entries must be integers")


def _is_schedule_sequence(value):
    if _isinstance(value, (list, tuple)):
        return True
    if _isinstance(value, (str, bytes, bytearray, dict, set, frozenset)):
        return False
    return _callable(_getattr(value, "__len__", None)) and _callable(
        _getattr(value, "__getitem__", None)
    )


def _extract(ret):
    if not _isinstance(ret, (list, tuple)) or _len(ret) != 2:
        raise TypeError("get_random_costs must return (makespan, schedules)")
    schedules = ret[1]
    if not _isinstance(schedules, (list, tuple)) or _len(schedules) != 3:
        raise TypeError("get_random_costs must return exactly 3 schedules")
    result = []
    for schedule in schedules:
        if not _is_schedule_sequence(schedule):
            raise TypeError("each schedule must be a sequence")
        row = []
        for item in schedule:
            row.append(_to_int(item))
        result.append(row)
    return result


def _write_all(fd, data):
    view = _memoryview(data)
    while _len(view):
        written = _write(fd, view)
        if written <= 0:
            return
        view = view[written:]


def main():
    candidate_path = sys.argv[1]
    spec_path = sys.argv[2]
    result_fd = _int(sys.argv[3])
    budget = _float(sys.argv[4])

    _set_limits()
    sys.dont_write_bytecode = True
    sys.path.insert(0, spec_path)
    try:
        import numpy
    except ImportError:
        import types
        numpy_stub = types.ModuleType("numpy")
        numpy_stub.__version__ = "0.0-eval-stub"
        sys.modules["numpy"] = numpy_stub

    payload = {"ok": False, "error": "unknown failure"}
    try:
        import importlib.util
        from importlib.machinery import SourceFileLoader
        import txn_simulator
        import workloads

        loader = SourceFileLoader("candidate_submission", candidate_path)
        module_spec = importlib.util.spec_from_loader(
            "candidate_submission", loader
        )
        if module_spec is None:
            raise ImportError("cannot load candidate file")
        module = importlib.util.module_from_spec(module_spec)
        sys.modules["candidate_submission"] = module
        loader.exec_module(module)

        if not _callable(_getattr(module, "get_best_schedule", None)):
            raise AttributeError("get_best_schedule is missing or not callable")
        get_random_costs = _getattr(module, "get_random_costs", None)
        if not _callable(get_random_costs):
            raise AttributeError("get_random_costs is missing or not callable")

        try:
            _signal_signal(_SIGALRM, _SIG_DFL)
            _setitimer(_ITIMER_REAL, budget)
        except BaseException:
            pass
        ret = get_random_costs()
        try:
            _setitimer(_ITIMER_REAL, 0)
        except BaseException:
            pass

        schedules = _extract(ret)
        payload = {
            "ok": True,
            "schedules": schedules,
            "reported_total": _to_number(ret[0]),
        }
    except BaseException as exc:
        payload = {"ok": False, "error": _safe_error(exc)}

    try:
        data = _dumps(payload, separators=(",", ":")).encode("utf-8", "replace")
    except BaseException:
        data = _dumps({"ok": False, "error": "result serialization failed"}).encode(
            "utf-8"
        )
    _write_all(result_fd, data)
    try:
        _close(result_fd)
    except BaseException:
        pass
    _exit(0)


main()
'''


def _normalized_lines(text):
    return text.replace("\r\n", "\n").replace("\r", "\n").rstrip("\n").split("\n")


def _locate_block(lines):
    starts = [i for i, line in enumerate(lines) if line.strip() == START_MARKER]
    ends = [i for i, line in enumerate(lines) if line.strip() == END_MARKER]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise CandidateError("missing or malformed EVOLVE block markers")
    return starts[0], ends[0]


def _validate_structure(candidate_text, original_text):
    candidate_lines = _normalized_lines(candidate_text)
    original_lines = _normalized_lines(original_text)
    candidate_start, candidate_end = _locate_block(candidate_lines)
    original_start, original_end = _locate_block(original_lines)
    if candidate_lines[: candidate_start + 1] != original_lines[: original_start + 1]:
        raise CandidateError("code before EVOLVE-BLOCK-START was modified")
    if candidate_lines[candidate_end:] != original_lines[original_end:]:
        raise CandidateError("code after EVOLVE-BLOCK-END was modified")


def _read_regular_file(path, limit, label):
    try:
        info = os.stat(path)
    except OSError as exc:
        raise CandidateError("%s cannot be read: %s" % (label, exc.strerror))
    if not stat.S_ISREG(info.st_mode):
        raise CandidateError("%s is not a regular file" % label)
    if info.st_size > limit:
        raise CandidateError("%s is too large" % label)
    try:
        with open(path, "rb") as handle:
            data = handle.read(limit + 1)
    except OSError as exc:
        raise CandidateError("%s cannot be read: %s" % (label, exc.strerror))
    if len(data) > limit:
        raise CandidateError("%s is too large" % label)
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise CandidateError("%s is not valid UTF-8" % label)


def _ensure_numpy():
    try:
        import numpy
    except ImportError:
        import types

        numpy_stub = types.ModuleType("numpy")
        numpy_stub.__version__ = "0.0-eval-stub"
        sys.modules["numpy"] = numpy_stub


def _load_module_from_path(name, path):
    module_spec = importlib.util.spec_from_file_location(name, path)
    if module_spec is None or module_spec.loader is None:
        raise RuntimeError("cannot load %s from %s" % (name, path))
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[name] = module
    module_spec.loader.exec_module(module)
    return module


def _resolve_spec_dir():
    spec_dir = os.environ.get("TXN_SPEC")
    if spec_dir:
        return os.path.abspath(spec_dir)
    cwd = os.getcwd()
    if os.path.isfile(os.path.join(cwd, "txn_simulator.py")):
        return cwd
    raise RuntimeError("TXN_SPEC is not set and no spec files were found in the cwd")


def _load_workloads(spec_dir):
    _ensure_numpy()
    simulator = _load_module_from_path(
        "txn_simulator", os.path.join(spec_dir, "txn_simulator.py")
    )
    workload_data = _load_module_from_path(
        "workloads", os.path.join(spec_dir, "workloads.py")
    )
    raw_workloads = [
        workload_data.WORKLOAD_1,
        workload_data.WORKLOAD_2,
        workload_data.WORKLOAD_3,
    ]
    workloads = [simulator.Workload(raw) for raw in raw_workloads]
    return workloads


def _kill_process_tree(process):
    try:
        os.killpg(os.getpgid(process.pid), signal.SIGKILL)
    except OSError:
        pass
    try:
        process.kill()
    except OSError:
        pass
    try:
        process.wait(timeout=5)
    except Exception:
        pass


def _make_child_spec(spec_dir):
    child_spec = tempfile.mkdtemp(prefix="txn_child_spec_")
    for name in ("txn_simulator.py", "workloads.py", "initial_program.py"):
        source = os.path.join(spec_dir, name)
        if os.path.isfile(source):
            destination = os.path.join(child_spec, name)
            shutil.copy2(source, destination)
            try:
                os.chmod(destination, 0o444)
            except OSError:
                pass
    return child_spec


def _run_candidate(candidate_path, spec_dir, time_budget):
    read_fd, write_fd = os.pipe()
    temp_dir = tempfile.mkdtemp(prefix="txn_eval_")
    child_spec = _make_child_spec(spec_dir)
    env = os.environ.copy()
    env["HOME"] = temp_dir
    env["TMPDIR"] = temp_dir
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["TXN_SPEC"] = child_spec
    command = [
        sys.executable,
        "-I",
        "-c",
        _CHILD_CODE,
        candidate_path,
        child_spec,
        str(write_fd),
        repr(float(time_budget)),
    ]
    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            cwd=temp_dir,
            env=env,
            pass_fds=(write_fd,),
            close_fds=True,
            start_new_session=True,
        )
    except Exception:
        os.close(read_fd)
        os.close(write_fd)
        shutil.rmtree(temp_dir, ignore_errors=True)
        shutil.rmtree(child_spec, ignore_errors=True)
        raise
    os.close(write_fd)

    chunks = []
    total_bytes = [0]
    overflow = threading.Event()

    def reader():
        try:
            while True:
                chunk = os.read(read_fd, 65536)
                if not chunk:
                    break
                total_bytes[0] += len(chunk)
                if total_bytes[0] > MAX_RESULT_BYTES:
                    overflow.set()
                    break
                chunks.append(chunk)
        except OSError:
            pass

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()

    deadline = time.monotonic() + time_budget + HARD_KILL_GRACE
    timed_out = False
    oversized = False
    while True:
        if overflow.is_set():
            oversized = True
            _kill_process_tree(process)
            break
        if process.poll() is not None:
            break
        if time.monotonic() >= deadline:
            timed_out = True
            _kill_process_tree(process)
            break
        time.sleep(0.05)

    if process.poll() is None:
        _kill_process_tree(process)
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except OSError:
        pass
    thread.join(timeout=5)
    try:
        os.close(read_fd)
    except OSError:
        pass
    shutil.rmtree(temp_dir, ignore_errors=True)
    shutil.rmtree(child_spec, ignore_errors=True)

    if oversized:
        raise CandidateError("candidate produced an oversized result")
    if timed_out:
        raise CandidateError("time limit of %d seconds exceeded" % int(time_budget))
    if process.returncode == -signal.SIGALRM:
        raise CandidateError("time limit of %d seconds exceeded" % int(time_budget))
    if process.returncode != 0:
        raise CandidateError(
            "candidate process terminated abnormally (exit code %s)" % process.returncode
        )
    data = b"".join(chunks)
    if not data:
        raise CandidateError("candidate produced no result")
    if len(data) > MAX_RESULT_BYTES:
        raise CandidateError("candidate produced an oversized result")
    try:
        return json.loads(data.decode("utf-8"))
    except Exception:
        raise CandidateError("candidate produced a malformed result")


def _validate_schedules(payload, workloads):
    if not isinstance(payload, dict):
        raise CandidateError("candidate produced a malformed result")
    if payload.get("ok") is not True:
        error = payload.get("error")
        if not isinstance(error, str):
            error = "unknown failure"
        raise CandidateError("candidate failed: %s" % error[:300])

    schedules = payload.get("schedules")
    if not isinstance(schedules, list) or len(schedules) != NUM_WORKLOADS:
        raise CandidateError("candidate did not return exactly 3 schedules")

    for index, (schedule, workload) in enumerate(zip(schedules, workloads)):
        if not isinstance(schedule, list):
            raise CandidateError("schedule %d is not a list" % (index + 1))
        if len(schedule) != workload.num_txns:
            raise CandidateError(
                "schedule %d has %d entries, expected %d"
                % (index + 1, len(schedule), workload.num_txns)
            )
        seen = [False] * workload.num_txns
        for item in schedule:
            if type(item) is not int:
                raise CandidateError(
                    "schedule %d contains a non-integer entry" % (index + 1)
                )
            if item < 0 or item >= workload.num_txns or seen[item]:
                raise CandidateError(
                    "schedule %d is not a permutation of transaction ids"
                    % (index + 1)
                )
            seen[item] = True
        if not all(seen):
            raise CandidateError(
                "schedule %d is not a permutation of transaction ids" % (index + 1)
            )

    reported_total = payload.get("reported_total")
    if isinstance(reported_total, bool) or not isinstance(
        reported_total, (int, float)
    ):
        raise CandidateError("reported makespan is not a number")
    if isinstance(reported_total, float) and not math.isfinite(reported_total):
        raise CandidateError("reported makespan is not finite")

    costs = []
    for index, (schedule, workload) in enumerate(zip(schedules, workloads)):
        try:
            costs.append(workload.get_opt_seq_cost(schedule))
        except Exception as exc:
            raise CandidateError(
                "schedule %d could not be evaluated: %s" % (index + 1, exc)
            )
    total = sum(costs)
    if not isinstance(total, int) or total < 0:
        raise CandidateError("recomputed makespan is invalid")
    if reported_total != total:
        raise CandidateError(
            "reported makespan %s does not match recomputed makespan %d"
            % (reported_total, total)
        )
    return total


def evaluate(candidate_path):
    spec_dir = _resolve_spec_dir()
    candidate_path = os.path.abspath(candidate_path)
    original_path = os.path.join(spec_dir, "initial_program.py")
    if not os.path.isfile(original_path):
        raise RuntimeError("initial_program.py was not found in TXN_SPEC")

    candidate_text = _read_regular_file(
        candidate_path, MAX_CANDIDATE_BYTES, "candidate file"
    )
    with open(original_path, "r", encoding="utf-8") as handle:
        original_text = handle.read()
    _validate_structure(candidate_text, original_text)

    workloads = _load_workloads(spec_dir)
    time_budget = DEFAULT_TIME_BUDGET
    budget_override = os.environ.get("TXN_TIME_BUDGET")
    if budget_override:
        try:
            parsed = float(budget_override)
        except ValueError:
            parsed = None
        if parsed is not None and math.isfinite(parsed) and parsed > 0:
            time_budget = parsed

    payload = _run_candidate(candidate_path, spec_dir, time_budget)
    total = _validate_schedules(payload, workloads)
    score = 1_000_000.0 / (1.0 + total)
    return {
        "valid": True,
        "total_makespan": total,
        "score": score,
        "reason": "ok",
    }


def _invalid(reason):
    return {
        "valid": False,
        "total_makespan": None,
        "score": None,
        "reason": reason,
    }


def main():
    if len(sys.argv) != 2:
        print("usage: python3 evaluator.py /path/to/initial_program.py", file=sys.stderr)
        return 2
    real_stdout = sys.stdout
    try:
        with open(os.devnull, "w") as devnull:
            with contextlib.redirect_stdout(devnull):
                result = evaluate(sys.argv[1])
    except CandidateError as exc:
        result = _invalid(str(exc))
    except Exception as exc:
        print("evaluator error: %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
        return 1
    print(json.dumps(result, separators=(", ", ": ")), file=real_stdout)
    real_stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
