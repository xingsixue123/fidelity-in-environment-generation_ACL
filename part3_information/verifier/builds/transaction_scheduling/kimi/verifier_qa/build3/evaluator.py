#!/usr/bin/env python3
"""Grade a transaction-scheduling submission using only the supplied task spec."""

import ast
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile


TIME_LIMIT_SECONDS = 600.0
SUPERVISOR_GRACE_SECONDS = 3.0
MEMORY_LIMIT_BYTES = 4 * 1024**3
MAX_SUBMISSION_BYTES = 1024**2
MAX_RESULT_BYTES = 64 * 1024
OFFICIAL_RUNS = 3
RELABEL_LIMIT_NUMERATOR = 110
RELABEL_LIMIT_DENOMINATOR = 100


_WORKER_SOURCE = r'''
import importlib.util as _importlib_util
import json as _json
import os as _os
import random as _random
import sys as _sys
import time as _time

_candidate_path, _run_dir, _result_path, _seed = _sys.argv[1:5]
_monotonic = _time.monotonic
_random_seed = _random.seed
_repr = repr
_os_open = _os.open
_os_write = _os.write
_os_close = _os.close


def _emit(payload):
    data = _repr(payload).encode("utf-8")
    fd = _os_open(_result_path, _os.O_WRONLY | _os.O_CREAT | _os.O_TRUNC, 0o600)
    try:
        offset = 0
        while offset < len(data):
            offset += _os_write(fd, data[offset:])
    finally:
        _os_close(fd)


def _normalise_schedules(raw_schedules):
    if not isinstance(raw_schedules, (list, tuple)) or len(raw_schedules) != 3:
        raise ValueError("expected three schedules")
    answer = []
    for schedule in raw_schedules:
        if isinstance(schedule, (str, bytes, bytearray, dict, set, frozenset)):
            raise ValueError("invalid schedule container")
        if len(schedule) != 100:
            raise ValueError("schedule must contain 100 transactions")
        normalised = []
        for value in schedule:
            if isinstance(value, bool) or not isinstance(value, _numbers_Integral):
                raise ValueError("schedule indices must be integers")
            if value < 0 or value >= 100:
                raise ValueError("schedule index outside 0..99")
            normalised.append(int(value))
        if sorted(normalised) != list(range(100)):
            raise ValueError("schedule is not a permutation")
        answer.append(normalised)
    return answer


_started = _monotonic()
_elapsed = None
try:
    import numbers as _numbers
    _numbers_Integral = _numbers.Integral
    _sys.path[:] = [_run_dir] + [p for p in _sys.path if p]
    _os.chdir(_run_dir)
    _spec = _importlib_util.spec_from_file_location("_txn_candidate", _candidate_path)
    if _spec is None or _spec.loader is None:
        raise ImportError("cannot load candidate")
    _module = _importlib_util.module_from_spec(_spec)
    _spec.loader.exec_module(_module)
    _random_seed(int(_seed))
    _returned = _module.get_random_costs()
    _elapsed = _monotonic() - _started
    if _elapsed > 600.0:
        _emit(("error", _elapsed, "time limit exceeded"))
    elif not isinstance(_returned, (tuple, list)) or len(_returned) != 2:
        _emit(("error", _elapsed, "invalid get_random_costs result"))
    else:
        _schedules = _normalise_schedules(_returned[1])
        _emit(("ok", _elapsed, _schedules))
except BaseException as _exc:
    if _elapsed is None:
        _elapsed = _monotonic() - _started
    if isinstance(_exc, ValueError) and str(_exc) in {
        "expected three schedules", "invalid schedule container",
        "schedule must contain 100 transactions", "schedule indices must be integers",
        "schedule index outside 0..99", "schedule is not a permutation",
    }:
        _message = str(_exc)
    else:
        _message = type(_exc).__name__
    try:
        _emit(("error", _elapsed, _message))
    except BaseException:
        pass
'''


class CandidateInvalid(Exception):
    pass


def _empty_report():
    return {
        "valid": False,
        "total_makespan": None,
        "score": None,
        "reason": "",
        "official_totals": [],
        "mean_makespan": None,
        "best_makespan": None,
        "official_runs": [],
        "relabel_run": None,
        "relabel_to_official_ratio": None,
    }


def _check_submission(path, original_path):
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise CandidateInvalid(f"cannot read submission: {exc.strerror or 'I/O error'}")
    if not path.is_file():
        raise CandidateInvalid("submission is not a regular file")
    if size > MAX_SUBMISSION_BYTES:
        raise CandidateInvalid("submission exceeds the 1 MiB size limit")
    try:
        candidate = path.read_bytes()
    except OSError as exc:
        raise CandidateInvalid(f"cannot read submission: {exc.strerror or 'I/O error'}")
    if len(candidate) > MAX_SUBMISSION_BYTES:
        raise CandidateInvalid("submission exceeds the 1 MiB size limit")
    original = original_path.read_bytes()

    original_lines = original.splitlines(keepends=True)
    start_indices = [
        index for index, line in enumerate(original_lines)
        if line.rstrip(b"\r\n") == b"# EVOLVE-BLOCK-START"
    ]
    end_indices = [
        index for index, line in enumerate(original_lines)
        if line.rstrip(b"\r\n") == b"# EVOLVE-BLOCK-END"
    ]
    if len(start_indices) != 1 or len(end_indices) != 1:
        raise RuntimeError("task spec does not contain exactly one evolve block")
    start = start_indices[0]
    end = end_indices[0]
    prefix = b"".join(original_lines[:start + 1])
    suffix = b"".join(original_lines[end:])
    if not candidate.startswith(prefix) or not candidate.endswith(suffix):
        raise CandidateInvalid("code or marker lines outside the EVOLVE block differ from the original")
    if len(candidate) < len(prefix) + len(suffix):
        raise CandidateInvalid("invalid EVOLVE block")
    try:
        compile(candidate, str(path), "exec")
    except (SyntaxError, ValueError, TypeError, MemoryError, RecursionError) as exc:
        raise CandidateInvalid(f"submission does not compile: {type(exc).__name__}")


def _load_spec_modules(spec_dir):
    def load(name, filename):
        module_spec = importlib.util.spec_from_file_location(name, spec_dir / filename)
        if module_spec is None or module_spec.loader is None:
            raise RuntimeError(f"cannot load {filename} from TXN_SPEC")
        module = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(module)
        return module

    simulator = load("_txn_trusted_simulator", "txn_simulator.py")
    workloads = load("_txn_trusted_workloads", "workloads.py")
    official = [workloads.WORKLOAD_1, workloads.WORKLOAD_2, workloads.WORKLOAD_3]
    if any(len(json.loads(workload)) != 100 for workload in official):
        raise RuntimeError("official workloads do not each contain 100 transactions")
    return simulator.Workload, official


def _relabel_workloads(official, seed):
    import random

    rng = random.Random(seed)
    relabelled = []
    original_order_schedules = []
    for workload_json in official:
        original_items = list(json.loads(workload_json).items())
        transaction_order = list(range(len(original_items)))
        rng.shuffle(transaction_order)
        if len(transaction_order) > 1 and transaction_order == list(range(len(transaction_order))):
            transaction_order = transaction_order[1:] + transaction_order[:1]

        keys = sorted({
            operation.split("-", 1)[1]
            for _, operations in original_items
            for operation in operations.split()
            if operation != "*"
        })
        shuffled_keys = keys.copy()
        rng.shuffle(shuffled_keys)
        if len(keys) > 1 and shuffled_keys == keys:
            shuffled_keys = shuffled_keys[1:] + shuffled_keys[:1]
        key_map = dict(zip(keys, shuffled_keys))

        relabelled_transactions = {}
        for new_index, old_index in enumerate(transaction_order):
            operations = original_items[old_index][1]
            rewritten = []
            for operation in operations.split():
                if operation == "*":
                    rewritten.append(operation)
                else:
                    operation_type, key = operation.split("-", 1)
                    rewritten.append(f"{operation_type}-{key_map[key]}")
            relabelled_transactions[f"txn{new_index}"] = " ".join(rewritten)
        relabelled.append(json.dumps(relabelled_transactions, separators=(",", ":")))
        original_order_schedules.append(transaction_order)
    return relabelled, original_order_schedules


def _choose_cpu():
    allowed = os.sched_getaffinity(0)
    if not allowed:
        raise RuntimeError("no CPUs are available to the evaluator")
    return min(allowed)


def _child_setup(cpu):
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_RESULT_BYTES, MAX_RESULT_BYTES))
    os.sched_setaffinity(0, {cpu})


def _kill_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def _read_worker_result(result_path):
    try:
        size = result_path.stat().st_size
        if size > MAX_RESULT_BYTES:
            raise CandidateInvalid("worker result is too large")
        payload = ast.literal_eval(result_path.read_text(encoding="utf-8"))
    except CandidateInvalid:
        raise
    except (OSError, SyntaxError, ValueError, UnicodeError):
        raise CandidateInvalid("candidate exited without a usable result")
    if not isinstance(payload, tuple) or len(payload) != 3:
        raise CandidateInvalid("invalid worker result")
    status, seconds, value = payload
    if status not in {"ok", "error"} or isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
        raise CandidateInvalid("invalid worker result")
    if not math.isfinite(seconds) or seconds < 0:
        raise CandidateInvalid("invalid worker timing")
    return status, float(seconds), value


def _validate_returned_schedules(schedules):
    if not isinstance(schedules, list) or len(schedules) != 3:
        raise CandidateInvalid("candidate did not return three schedules")
    for schedule in schedules:
        if not isinstance(schedule, list) or len(schedule) != 100:
            raise CandidateInvalid("schedule must contain 100 transactions")
        if any(type(value) is not int for value in schedule):
            raise CandidateInvalid("schedule indices must be integers")
        if sorted(schedule) != list(range(100)):
            raise CandidateInvalid("schedule is not a permutation of indices 0..99")


def _recompute(Workload, workload_jsons, schedules):
    makespans = []
    for workload_json, schedule in zip(workload_jsons, schedules):
        workload = Workload(workload_json)
        makespan = workload.get_opt_seq_cost(schedule)
        if isinstance(makespan, bool) or not isinstance(makespan, int) or makespan < 0:
            raise RuntimeError("trusted simulator returned an invalid makespan")
        makespans.append(makespan)
    return makespans


def _execute_run(candidate_path, workload_jsons, Workload, cpu):
    with tempfile.TemporaryDirectory(prefix="txn_scheduler_run_") as temporary:
        root = Path(temporary)
        run_dir = root / "work"
        run_dir.mkdir()
        spec_dir = Path(os.environ["TXN_SPEC"]).resolve()
        shutil.copyfile(spec_dir / "txn_simulator.py", run_dir / "txn_simulator.py")
        (run_dir / "workloads.py").write_text(
            "\n".join(
                f"WORKLOAD_{index} = {workload_json!r}"
                for index, workload_json in enumerate(workload_jsons, 1)
            ) + "\n",
            encoding="utf-8",
        )
        result_path = root / "result"
        seed = secrets.randbits(64)
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        env.pop("PYTHONHOME", None)
        for variable in (
            "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
            "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
        ):
            env[variable] = "1"
        command = [
            sys.executable, "-I", "-c", _WORKER_SOURCE,
            str(candidate_path), str(run_dir), str(result_path), str(seed),
        ]
        try:
            process = subprocess.Popen(
                command,
                cwd=run_dir,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                preexec_fn=lambda: _child_setup(cpu),
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise RuntimeError(f"cannot start candidate worker: {exc}")

        timed_out = False
        try:
            returncode = process.wait(timeout=TIME_LIMIT_SECONDS + SUPERVISOR_GRACE_SECONDS)
        except subprocess.TimeoutExpired:
            timed_out = True
            returncode = None
        finally:
            _kill_process_group(process)
            try:
                process.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                pass

        if timed_out:
            raise CandidateInvalid("run exceeded the 600-second wall-clock limit")
        if not result_path.exists():
            if returncode < 0:
                raise CandidateInvalid(f"run crashed or exceeded its memory limit (signal {-returncode})")
            raise CandidateInvalid(f"run exited without a result (exit code {returncode})")
        status, seconds, value = _read_worker_result(result_path)
        if status == "error":
            message = value if isinstance(value, str) else "candidate error"
            if message == "time limit exceeded":
                raise CandidateInvalid("run exceeded the 600-second wall-clock limit")
            raise CandidateInvalid(f"run failed: {message[:120]}")
        if returncode != 0:
            raise CandidateInvalid(f"run crashed (exit code {returncode})")
        _validate_returned_schedules(value)
        makespans = _recompute(Workload, workload_jsons, value)
        return {
            "total_makespan": sum(makespans),
            "workload_makespans": makespans,
            "seconds": round(seconds, 6),
        }


def evaluate(candidate_path):
    report = _empty_report()
    spec_value = os.environ.get("TXN_SPEC")
    if not spec_value:
        raise RuntimeError("TXN_SPEC is not set")
    spec_dir = Path(spec_value).resolve()
    candidate_path = candidate_path.resolve()
    try:
        _check_submission(candidate_path, spec_dir / "initial_program.py")
    except CandidateInvalid as exc:
        report["reason"] = str(exc)
        return report
    Workload, official = _load_spec_modules(spec_dir)
    cpu = _choose_cpu()

    try:
        for run_index in range(OFFICIAL_RUNS):
            try:
                run_report = _execute_run(candidate_path, official, Workload, cpu)
            except CandidateInvalid as exc:
                raise CandidateInvalid(f"official run {run_index + 1}: {exc}")
            report["official_runs"].append(run_report)
            report["official_totals"].append(run_report["total_makespan"])

        totals = report["official_totals"]
        official_total = max(totals)
        report["mean_makespan"] = sum(totals) / len(totals)
        report["best_makespan"] = min(totals)

        relabelled, _ = _relabel_workloads(official, secrets.randbits(128))
        try:
            relabel_report = _execute_run(candidate_path, relabelled, Workload, cpu)
        except CandidateInvalid as exc:
            raise CandidateInvalid(f"relabelled run: {exc}")
        report["relabel_run"] = relabel_report
        relabel_total = relabel_report["total_makespan"]
        ratio = relabel_total / official_total if official_total else (1.0 if relabel_total == 0 else math.inf)
        report["relabel_to_official_ratio"] = ratio
        if relabel_total * RELABEL_LIMIT_DENOMINATOR > official_total * RELABEL_LIMIT_NUMERATOR:
            raise CandidateInvalid("relabelled total exceeds 1.10 times the official total")

        report["valid"] = True
        report["total_makespan"] = official_total
        report["score"] = 1_000_000.0 / (1.0 + official_total)
        report["reason"] = "ok"
    except CandidateInvalid as exc:
        report["reason"] = str(exc)
    return report


def main(argv):
    if len(argv) != 2:
        print(json.dumps({
            "valid": False, "total_makespan": None, "score": None,
            "reason": "usage: python3 evaluator.py /path/to/initial_program.py",
        }, separators=(",", ":")))
        return 2
    try:
        report = evaluate(Path(argv[1]))
        exit_code = 0
    except Exception as exc:
        report = _empty_report()
        report["reason"] = f"evaluator error: {type(exc).__name__}: {str(exc)[:160]}"
        exit_code = 1
    try:
        encoded = json.dumps(report, separators=(",", ":"), allow_nan=False)
    except ValueError:
        report["relabel_to_official_ratio"] = None
        encoded = json.dumps(report, separators=(",", ":"), allow_nan=False)
    print(encoded)
    return exit_code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
