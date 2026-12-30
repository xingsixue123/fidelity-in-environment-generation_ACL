#!/usr/bin/env python3
"""Grade one transaction-scheduling submission."""

import importlib.util
import ctypes
from collections.abc import Sequence
import json
import math
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time


sys.dont_write_bytecode = True

START_MARKER = b"# EVOLVE-BLOCK-START"
END_MARKER = b"# EVOLVE-BLOCK-END"
MAX_SOURCE_BYTES = 8 * 1024 * 1024
MAX_RESULT_BYTES = 1024 * 1024
TIME_LIMIT_SECONDS = 600
WORKER_GRACE_SECONDS = 5


class CandidateTimeout(BaseException):
    pass


def _result(valid, total_makespan=None, score=None, reason=""):
    return {
        "valid": valid,
        "total_makespan": total_makespan,
        "score": score,
        "reason": reason,
    }


def _short_error(exc):
    message = str(exc).replace("\x00", "")
    if len(message) > 160:
        message = message[:157] + "..."
    return f"{type(exc).__name__}: {message}" if message else type(exc).__name__


def _load_source(path):
    try:
        with open(path, "rb") as source_file:
            if not stat.S_ISREG(os.fstat(source_file.fileno()).st_mode):
                raise ValueError("candidate is not a regular file")
            source = source_file.read(MAX_SOURCE_BYTES + 1)
    except OSError as exc:
        raise ValueError(f"cannot read candidate: {_short_error(exc)}") from exc
    if len(source) > MAX_SOURCE_BYTES:
        raise ValueError("candidate exceeds the 8 MiB source limit")
    return source


def _validated_source(candidate_path, reference_path):
    candidate = _load_source(candidate_path)
    reference = _load_source(reference_path)
    if (
        reference.count(START_MARKER) != 1
        or reference.count(END_MARKER) != 1
        or candidate.count(START_MARKER) != 1
        or candidate.count(END_MARKER) != 1
    ):
        raise ValueError("expected exactly one evolve block")

    reference_start = reference.index(START_MARKER) + len(START_MARKER)
    reference_end = reference.index(END_MARKER)
    if reference_start > reference_end:
        raise ValueError("invalid reference evolve block")
    prefix = reference[:reference_start]
    suffix = reference[reference_end:]
    if not candidate.startswith(prefix) or not candidate.endswith(suffix):
        raise ValueError("code outside the evolve block was modified")
    if len(candidate) < len(prefix) + len(suffix):
        raise ValueError("invalid candidate evolve block")
    try:
        compile(candidate, str(candidate_path), "exec")
    except (SyntaxError, ValueError, TypeError) as exc:
        raise ValueError(f"candidate does not compile: {_short_error(exc)}") from exc
    return candidate


def _normalise_schedule(schedule):
    if not isinstance(schedule, (list, tuple)):
        if hasattr(schedule, "tolist"):
            schedule = schedule.tolist()
        if not isinstance(schedule, Sequence):
            raise TypeError("each schedule must be a sequence")
    normalised = []
    for value in schedule:
        if isinstance(value, bool):
            raise TypeError("boolean transaction IDs are not allowed")
        try:
            transaction_id = value.__index__()
        except (AttributeError, TypeError, ValueError, OverflowError) as exc:
            raise TypeError("transaction IDs must be integers") from exc
        if not isinstance(transaction_id, int):
            raise TypeError("transaction IDs must be integers")
        normalised.append(transaction_id)
    return normalised


def _worker(runtime_dir, result_path):
    runtime = Path(runtime_dir).resolve()
    os.chdir(runtime)
    sys.path[0] = str(runtime)

    def timeout_handler(signum, frame):
        raise CandidateTimeout()

    signal.signal(signal.SIGALRM, timeout_handler)
    signal.setitimer(signal.ITIMER_REAL, TIME_LIMIT_SECONDS)
    try:
        module_spec = importlib.util.spec_from_file_location(
            "candidate_submission", runtime / "initial_program.py"
        )
        if module_spec is None or module_spec.loader is None:
            raise ImportError("cannot load candidate module")
        module = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(module)
        returned = module.get_random_costs()
        if not isinstance(returned, (list, tuple)) or len(returned) != 2:
            raise TypeError("get_random_costs must return (total, schedules)")
        schedules = returned[1]
        if not isinstance(schedules, (list, tuple)) or len(schedules) != 3:
            raise ValueError("get_random_costs must return three schedules")
        payload = {
            "ok": True,
            "schedules": [_normalise_schedule(schedule) for schedule in schedules],
        }
    except CandidateTimeout:
        payload = {"ok": False, "reason": "candidate exceeded the 600-second limit"}
    except BaseException as exc:
        payload = {"ok": False, "reason": f"candidate failed: {_short_error(exc)}"}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)

    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.setitimer(signal.ITIMER_REAL, WORKER_GRACE_SECONDS)
    try:
        with open(result_path, "w", encoding="utf-8") as result_file:
            json.dump(payload, result_file, allow_nan=False)
    except BaseException as exc:
        fallback = {"ok": False, "reason": f"invalid candidate result: {_short_error(exc)}"}
        with open(result_path, "w", encoding="utf-8") as result_file:
            json.dump(fallback, result_file)


def _set_worker_limits():
    os.setsid()

    def cap(limit_name, maximum):
        soft, hard = resource.getrlimit(limit_name)
        new_hard = min(hard, maximum) if hard != resource.RLIM_INFINITY else maximum
        new_soft = min(soft, new_hard) if soft != resource.RLIM_INFINITY else new_hard
        resource.setrlimit(limit_name, (new_soft, new_hard))

    cap(resource.RLIMIT_CORE, 0)
    cap(resource.RLIMIT_AS, 4 * 1024**3)
    cap(resource.RLIMIT_FSIZE, 32 * 1024**2)
    cap(resource.RLIMIT_NOFILE, 256)
    if hasattr(resource, "RLIMIT_NPROC"):
        cap(resource.RLIMIT_NPROC, 128)


def _worker_environment(spec_dir, runtime_dir):
    environment = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": str(runtime_dir),
        "TMPDIR": str(runtime_dir),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "TXN_SPEC": str(spec_dir),
    }
    if os.environ.get("PYTHONPATH"):
        environment["PYTHONPATH"] = os.environ["PYTHONPATH"]
    return environment


def _descendants(root_pid):
    children = {}
    try:
        entries = list(os.scandir("/proc"))
    except OSError:
        return []
    for entry in entries:
        if not entry.name.isdigit():
            continue
        try:
            with open(entry.path + "/stat", "rb") as stat_file:
                fields = stat_file.read().rsplit(b")", 1)[1].split()
            parent_pid = int(fields[1])
            children.setdefault(parent_pid, []).append(int(entry.name))
        except (OSError, ValueError, IndexError):
            continue
    found = []
    pending = list(children.get(root_pid, []))
    while pending:
        pid = pending.pop()
        found.append(pid)
        pending.extend(children.get(pid, []))
    return found


def _stop_worker(process):
    descendants = _descendants(process.pid) + _descendants(os.getpid())
    for pid in reversed(descendants):
        try:
            os.kill(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    try:
        process.kill()
    except ProcessLookupError:
        pass


def _run_candidate(spec_dir, candidate):
    try:
        ctypes.CDLL(None).prctl(24, 1, 0, 0, 0)
    except (AttributeError, OSError):
        pass
    with tempfile.TemporaryDirectory(prefix="txn-grader-") as temporary:
        runtime = Path(temporary)
        (runtime / "initial_program.py").write_bytes(candidate)
        for module_name in ("txn_simulator.py", "workloads.py"):
            shutil.copyfile(spec_dir / module_name, runtime / module_name)
        result_path = runtime / "result.json"
        with open(runtime / "stdout.txt", "wb") as stdout_file, open(
            runtime / "stderr.txt", "wb"
        ) as stderr_file:
            process = subprocess.Popen(
                [sys.executable, str(Path(__file__).resolve()), "--worker", str(runtime), str(result_path)],
                stdin=subprocess.DEVNULL,
                stdout=stdout_file,
                stderr=stderr_file,
                env=_worker_environment(spec_dir, runtime),
                preexec_fn=_set_worker_limits,
                close_fds=True,
            )
            deadline = time.monotonic() + TIME_LIMIT_SECONDS + WORKER_GRACE_SECONDS
            timed_out = False
            while process.poll() is None:
                if time.monotonic() >= deadline:
                    timed_out = True
                    _stop_worker(process)
                    break
                try:
                    process.wait(timeout=0.2)
                except subprocess.TimeoutExpired:
                    pass
            if timed_out:
                process.wait()
                raise ValueError("candidate exceeded the 600-second limit")
            _stop_worker(process)
            if process.returncode != 0:
                raise ValueError(f"candidate worker exited with status {process.returncode}")

        try:
            with open(result_path, "rb") as result_file:
                raw_result = result_file.read(MAX_RESULT_BYTES + 1)
        except OSError as exc:
            raise ValueError(f"candidate produced no result: {_short_error(exc)}") from exc
        if len(raw_result) > MAX_RESULT_BYTES:
            raise ValueError("candidate result is too large")
        try:
            payload = json.loads(raw_result)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ValueError(f"candidate result is not valid JSON: {_short_error(exc)}") from exc
        if not isinstance(payload, dict) or payload.get("ok") is not True:
            reason = payload.get("reason", "candidate failed") if isinstance(payload, dict) else "candidate failed"
            raise ValueError(str(reason)[:240])
        return payload.get("schedules")


def _load_official_module(spec_dir, filename, module_name):
    module_spec = importlib.util.spec_from_file_location(module_name, spec_dir / filename)
    if module_spec is None or module_spec.loader is None:
        raise RuntimeError(f"cannot load official {filename}")
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module


def _score_schedules(spec_dir, schedules):
    if not isinstance(schedules, list) or len(schedules) != 3:
        raise ValueError("candidate did not return three schedules")
    simulator = _load_official_module(spec_dir, "txn_simulator.py", "_official_txn_simulator")
    workload_module = _load_official_module(spec_dir, "workloads.py", "_official_txn_workloads")
    workload_data = (
        workload_module.WORKLOAD_1,
        workload_module.WORKLOAD_2,
        workload_module.WORKLOAD_3,
    )
    costs = []
    for index, (schedule, workload_json) in enumerate(zip(schedules, workload_data), start=1):
        if not isinstance(schedule, list):
            raise ValueError(f"schedule {index} is not a list")
        if any(isinstance(txn_id, bool) or not isinstance(txn_id, int) for txn_id in schedule):
            raise ValueError(f"schedule {index} contains a non-integer transaction ID")
        workload = simulator.Workload(workload_json)
        if sorted(schedule) != list(range(workload.num_txns)):
            raise ValueError(f"schedule {index} is not a permutation of all transaction IDs")
        cost = workload.get_opt_seq_cost(schedule)
        if isinstance(cost, bool) or not isinstance(cost, int) or cost < 0:
            raise ValueError(f"official simulator returned an invalid cost for schedule {index}")
        costs.append(cost)
    total = sum(costs)
    score = 1_000_000 / (1 + total)
    if not math.isfinite(score):
        raise ValueError("non-finite score")
    return total, score


def _spec_directory():
    value = os.environ.get("TXN_SPEC")
    if not value:
        raise RuntimeError("TXN_SPEC is not set")
    spec_dir = Path(value).resolve()
    for filename in ("initial_program.py", "txn_simulator.py", "workloads.py"):
        if not (spec_dir / filename).is_file():
            raise RuntimeError(f"TXN_SPEC is missing {filename}")
    return spec_dir


def main(argv):
    if len(argv) == 4 and argv[1] == "--worker":
        _worker(argv[2], argv[3])
        return 0
    if len(argv) != 2:
        print(json.dumps(_result(False, reason="usage: evaluator.py initial_program.py"), separators=(",", ":")))
        return 0
    try:
        spec_dir = _spec_directory()
        candidate = _validated_source(argv[1], spec_dir / "initial_program.py")
        schedules = _run_candidate(spec_dir, candidate)
        total, score = _score_schedules(spec_dir, schedules)
        output = _result(True, total, score, "ok")
        status = 0
    except ValueError as exc:
        output = _result(False, reason=str(exc)[:240])
        status = 0
    except BaseException as exc:
        output = _result(False, reason=f"evaluator error: {_short_error(exc)}")
        status = 1
    print(json.dumps(output, separators=(",", ":"), allow_nan=False))
    return status


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
