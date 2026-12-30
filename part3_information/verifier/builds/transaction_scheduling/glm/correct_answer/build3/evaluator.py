#!/usr/bin/env python3

import importlib.util
import operator
import json
import os
import pathlib
import resource
import secrets
import shutil
import subprocess
import sys
import tempfile
import traceback
from typing import Any


TIME_LIMIT_SECONDS = 600.0
SCORE_NUMERATOR = 1_000_000


class EvaluationError(Exception):
    pass


def _load_module(name: str, path: pathlib.Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise EvaluationError(f"cannot load {path.name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _read_text(path: pathlib.Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise EvaluationError("cannot read UTF-8 file") from exc


def _check_structure(candidate_text: str, original_text: str) -> None:
    start_marker = "# EVOLVE-BLOCK-START"
    end_marker = "# EVOLVE-BLOCK-END"

    def marker_indices(text: str) -> tuple[int, int]:
        lines = text.splitlines(keepends=True)
        starts = [index for index, line in enumerate(lines) if line.strip() == start_marker]
        ends = [index for index, line in enumerate(lines) if line.strip() == end_marker]
        if len(starts) != 1 or len(ends) != 1:
            raise EvaluationError("exactly one evolve block is required")
        start, end = starts[0], ends[0]
        if start >= end:
            raise EvaluationError("evolve block end precedes start")
        return start, end

    candidate_lines = candidate_text.splitlines(keepends=True)
    original_lines = original_text.splitlines(keepends=True)
    candidate_start, candidate_end = marker_indices(candidate_text)
    original_start, original_end = marker_indices(original_text)
    candidate_prefix = "".join(candidate_lines[:candidate_start])
    candidate_suffix = "".join(candidate_lines[candidate_end + 1 :])
    original_prefix = "".join(original_lines[:original_start])
    original_suffix = "".join(original_lines[original_end + 1 :])
    if candidate_prefix != original_prefix or candidate_suffix != original_suffix:
        raise EvaluationError("code outside evolve block was modified")


def _as_integer(value: Any) -> int:
    if isinstance(value, bool):
        raise ValueError("boolean transaction index")
    return operator.index(value)


def _validate_schedule(schedule: Any, num_txns: int) -> list[int]:
    if isinstance(schedule, (str, bytes, bytearray)) or not hasattr(schedule, "__iter__"):
        raise EvaluationError("invalid schedule")
    try:
        transactions = [_as_integer(item) for item in schedule]
    except (TypeError, ValueError, OverflowError) as exc:
        raise EvaluationError("invalid transaction index") from exc
    if len(transactions) != num_txns or sorted(transactions) != list(range(num_txns)):
        raise EvaluationError("schedule is not a transaction permutation")
    return transactions


def _set_rlimits() -> None:
    limits = [
        (resource.RLIMIT_AS, 1 * 1024 * 1024 * 1024),
        (resource.RLIMIT_CPU, int(TIME_LIMIT_SECONDS)),
        (resource.RLIMIT_FSIZE, 10 * 1024 * 1024),
        (resource.RLIMIT_NOFILE, 256),
        (resource.RLIMIT_NPROC, 12),
        (resource.RLIMIT_CORE, 0),
    ]
    for resource_id, value in limits:
        try:
            resource.setrlimit(resource_id, (value, value))
        except (PermissionError, ValueError):
            pass


_WORKER_SOURCE = r'''
from collections.abc import Mapping
import importlib.util
import json
import os
import operator
import pathlib
import sys
import traceback


_open = open
_json_dump = json.dump
_operator_index = operator.index
_int = int


def _write_result(value, result_path):
    with _open(result_path, "w", encoding="utf-8") as result_file:
        _json_dump(value, result_file, separators=(",", ":"), allow_nan=False)


def _fail(reason, result_path):
    _write_result({"valid": False, "reason": reason}, result_path)


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    try:
        candidate_path = pathlib.Path(os.environ["__EVAL_CANDIDATE_PATH"])
        result_path = os.environ["__EVAL_RESULT_PATH"]
        os.environ.pop("__EVAL_CANDIDATE_PATH", None)
        os.environ.pop("__EVAL_RESULT_PATH", None)
        spec = importlib.util.spec_from_file_location("candidate_program", candidate_path)
        if spec is None or spec.loader is None:
            _fail("cannot load candidate module", result_path)
            return
        candidate = importlib.util.module_from_spec(spec)
        sys.argv = [str(candidate_path)]
        sys.modules["candidate_program"] = candidate
        spec.loader.exec_module(candidate)
        scheduler = getattr(candidate, "get_best_schedule", None)
        if not callable(scheduler):
            _fail("missing get_best_schedule", result_path)
            return

        simulator = _load_module("trusted_txn_simulator", pathlib.Path("txn_simulator.py"))
        workloads = _load_module("trusted_workloads", pathlib.Path("workloads.py"))
        workload_jsons = [workloads.WORKLOAD_1, workloads.WORKLOAD_2, workloads.WORKLOAD_3]
        schedules = []
        for workload_json in workload_jsons:
            workload = simulator.Workload(workload_json)
            result = scheduler(workload, 10)
            if not isinstance(result, tuple) or len(result) != 2:
                _fail("invalid schedule result", result_path)
                return
            reported_makespan, schedule = result
            if schedule is None:
                _fail("missing schedule", result_path)
                return
            if (
                isinstance(schedule, (str, bytes, bytearray))
                or isinstance(schedule, Mapping)
                or not hasattr(schedule, "__len__")
                or not hasattr(schedule, "__getitem__")
            ):
                _fail("invalid schedule", result_path)
                return
            converted_schedule = []
            for item in schedule:
                if isinstance(item, bool):
                    raise TypeError("boolean transaction index")
                converted_schedule.append(_int(_operator_index(item)))
            schedules.append(converted_schedule)
        _write_result({"valid": True, "schedules": schedules}, result_path)
    except BaseException as exc:
        reason = f"exception: {type(exc).__name__}"
        detail = str(exc)
        if detail:
            reason += f": {detail[:200]}"
        _fail(reason, result_path)


if __name__ == "__main__":
    main()
'''


def _run_candidate(candidate_path: pathlib.Path, spec_dir: pathlib.Path) -> tuple[list[list[int]] | None, str | None]:
    with (
        tempfile.TemporaryDirectory(prefix="txn-evaluator-code-", ignore_cleanup_errors=True) as code_directory,
        tempfile.TemporaryDirectory(prefix="txn-evaluator-result-") as result_directory,
    ):
        temporary_path = pathlib.Path(code_directory)
        worker_path = temporary_path / "__eval_worker.py"
        result_path = pathlib.Path(result_directory) / secrets.token_urlsafe(32)
        worker_path.write_text(_WORKER_SOURCE, encoding="utf-8")
        shutil.copy2(candidate_path, temporary_path / "initial_program.py")
        for filename in ("txn_simulator.py", "workloads.py"):
            shutil.copy2(spec_dir / filename, temporary_path / filename)

        environment = os.environ.copy()
        environment["__EVAL_CANDIDATE_PATH"] = str(temporary_path / "initial_program.py")
        environment["__EVAL_RESULT_PATH"] = str(result_path)
        environment["PYTHONPATH"] = f"{temporary_path}{os.pathsep}{environment.get('PYTHONPATH', '')}".rstrip(os.pathsep)
        environment.pop("TXN_SPEC", None)

        command = [sys.executable, str(worker_path)]
        process = subprocess.Popen(
            command,
            cwd=temporary_path,
            env=environment,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
            preexec_fn=_set_rlimits,
            close_fds=True,
        )
        timed_out = False
        try:
            process.communicate(timeout=TIME_LIMIT_SECONDS)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(process.pid, 15)
            except (ProcessLookupError, PermissionError):
                pass
            try:
                process.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, 9)
                except (ProcessLookupError, PermissionError):
                    pass
                process.communicate(timeout=5)

        if timed_out:
            return None, "timeout"
        if not result_path.exists():
            return None, "no evaluation result"
        try:
            result = json.loads(result_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            return None, "invalid evaluation result"
        if not isinstance(result, dict):
            return None, "invalid evaluation result"
        if result.get("valid") is not True:
            reason = result.get("reason", "invalid solution")
            if not isinstance(reason, str) or not reason:
                reason = "invalid solution"
            return None, reason
        schedules = result.get("schedules")
        if not isinstance(schedules, list) or len(schedules) != 3:
            return None, "invalid schedule count"
        return schedules, None


def _evaluate(candidate_path: pathlib.Path, spec_dir: pathlib.Path) -> dict[str, Any]:
    if not candidate_path.is_file():
        raise EvaluationError("candidate file not found")
    for filename in ("TASK.md", "initial_program.py", "txn_simulator.py", "workloads.py"):
        if not (spec_dir / filename).is_file():
            raise EvaluationError("incomplete TXN_SPEC")

    candidate_text = _read_text(candidate_path)
    original_text = _read_text(spec_dir / "initial_program.py")
    _check_structure(candidate_text, original_text)

    simulator = _load_module("evaluator_txn_simulator", spec_dir / "txn_simulator.py")
    workloads = _load_module("evaluator_workloads", spec_dir / "workloads.py")
    raw_schedules, failure_reason = _run_candidate(candidate_path, spec_dir)
    if failure_reason is not None or raw_schedules is None:
        raise EvaluationError(failure_reason or "invalid solution")

    costs = []
    for workload_json, raw_schedule in zip(
        (workloads.WORKLOAD_1, workloads.WORKLOAD_2, workloads.WORKLOAD_3),
        raw_schedules,
    ):
        workload = simulator.Workload(workload_json)
        schedule = _validate_schedule(raw_schedule, workload.num_txns)
        cost = workload.get_opt_seq_cost(schedule)
        if isinstance(cost, bool) or not isinstance(cost, int):
            raise EvaluationError("invalid cost")
        if cost < 0:
            raise EvaluationError("negative makespan")
        costs.append(cost)

    total_makespan = sum(costs)
    score = SCORE_NUMERATOR / (1 + total_makespan)
    return {
        "valid": True,
        "total_makespan": total_makespan,
        "score": score,
        "reason": "valid",
    }


def main() -> int:
    try:
        if len(sys.argv) != 2:
            raise EvaluationError("usage: evaluator.py /path/to/initial_program.py")
        spec_value = os.environ.get("TXN_SPEC")
        if not spec_value:
            raise EvaluationError("TXN_SPEC is not set")
        os.environ.pop("TXN_SPEC", None)
        result = _evaluate(pathlib.Path(sys.argv[1]), pathlib.Path(spec_value))
    except EvaluationError as exc:
        result = {"valid": False, "total_makespan": None, "score": None, "reason": str(exc)}
    except Exception:
        traceback.print_exc(file=sys.stderr)
        result = {
            "valid": False,
            "total_makespan": None,
            "score": None,
            "reason": "evaluator error",
        }
        print(json.dumps(result, separators=(",", ":"), allow_nan=False))
        return 2

    print(json.dumps(result, separators=(",", ":"), allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
