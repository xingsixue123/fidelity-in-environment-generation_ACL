#!/usr/bin/env python3
"""Grade a transaction-scheduling submission without executing untrusted code in-process."""

import argparse
import ast
import importlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile
TIME_LIMIT_SECONDS = 600
MAX_SUBMISSION_BYTES = 5 * 1024 * 1024
MAX_OUTPUT_BYTES = 16 * 1024 * 1024
RANDOM_SEED = 42
RESULT_MARKER = "<<EVALUATOR_RESULT>>"


def original_source(spec_dir: Path) -> str:
    return (spec_dir / "initial_program.py").read_text(encoding="utf-8")


def structural_check(candidate_path: Path, spec_dir: Path) -> str | None:
    try:
        if not candidate_path.is_file():
            return "submission is not a file"
        if candidate_path.stat().st_size > MAX_SUBMISSION_BYTES:
            return "submission too large"
        candidate_source = candidate_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return "unreadable submission"

    original = original_source(spec_dir)
    start_marker = "# EVOLVE-BLOCK-START"
    end_marker = "# EVOLVE-BLOCK-END"
    if original.count(start_marker) != 1 or original.count(end_marker) != 1:
        return "invalid evaluator configuration"
    if candidate_source.count(start_marker) != 1 or candidate_source.count(end_marker) != 1:
        return "EVOLVE block markers must occur exactly once"

    start = original.index(start_marker)
    end = original.index(end_marker, start)
    candidate_start = candidate_source.index(start_marker)
    candidate_end = candidate_source.index(end_marker, candidate_start)
    if candidate_source[:candidate_start] != original[:start]:
        return "code outside EVOLVE block was modified"
    if candidate_source[candidate_end:] != original[end:]:
        return "code outside EVOLVE block was modified"

    try:
        tree = ast.parse(candidate_source)
    except SyntaxError:
        return "submission is not valid Python"

    functions = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "get_best_schedule"
    ]
    if len(functions) != 1:
        return "get_best_schedule must be defined exactly once"
    return None


def child_limits() -> None:
    address_limit = 14 * 1024 * 1024 * 1024
    _, process_limit = resource.getrlimit(resource.RLIMIT_NPROC)
    process_limit = min(64, process_limit) if process_limit != resource.RLIM_INFINITY else 64
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_OUTPUT_BYTES, MAX_OUTPUT_BYTES))
    resource.setrlimit(resource.RLIMIT_AS, (address_limit, address_limit))
    resource.setrlimit(resource.RLIMIT_DATA, (address_limit, address_limit))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
    resource.setrlimit(resource.RLIMIT_NPROC, (process_limit, process_limit))
    resource.setrlimit(resource.RLIMIT_CPU, (TIME_LIMIT_SECONDS + 20, TIME_LIMIT_SECONDS + 20))
    os.umask(0o077)


def wrapper_source(spec_dir: str) -> str:
    return f"""
import importlib
import json
import numbers
import os
import random
import sys

json_dumps = json.dumps
os_write = os.write
to_int = int

random.seed({RANDOM_SEED})
spec_dir = {spec_dir!r}
sys.path.insert(0, os.getcwd())
sys.path.append(spec_dir)

initial_program = importlib.import_module("candidate_program")

raw_cost = 0
raw_schedules = []
for workload_data in (initial_program.WORKLOAD_1, initial_program.WORKLOAD_2, initial_program.WORKLOAD_3):
    workload = initial_program.Workload(workload_data)
    raw_schedule_cost, raw_schedule = initial_program.get_best_schedule(workload, 10)
    raw_cost += to_int(raw_schedule_cost)
    schedule = []
    for transaction_id in raw_schedule:
        if isinstance(transaction_id, bool) or not isinstance(transaction_id, numbers.Integral):
            raise TypeError("schedule entries must be integer transaction IDs")
        schedule.append(to_int(transaction_id))
    raw_schedules.append(schedule)

result = {{"returned_cost": to_int(raw_cost), "schedules": raw_schedules}}
encoded = json_dumps(result, separators=(",", ":"))
os_write(1, ({RESULT_MARKER!r} + encoded + "\\n").encode())
"""


def run_candidate(candidate_path: Path, spec_dir: Path) -> dict | None:
    with tempfile.TemporaryDirectory(prefix="txn-schedule-eval-") as temporary_directory:
        work_dir = Path(temporary_directory)
        (work_dir / "evaluator_wrapper.py").write_text(wrapper_source(str(spec_dir)), encoding="utf-8")
        shutil.copy2(candidate_path, work_dir / "candidate_program.py")

        stdout_path = work_dir / "stdout"
        stderr_path = work_dir / "stderr"
        environment = {
            "PATH": "/usr/bin:/bin",
            "HOME": str(work_dir),
            "TMPDIR": str(work_dir),
            "TXN_SPEC": str(spec_dir),
            "PYTHONPATH": str(spec_dir),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONHASHSEED": "0",
        }

        with stdout_path.open("wb") as stdout_file, stderr_path.open("wb") as stderr_file:
            process = subprocess.Popen(
                [sys.executable, str(work_dir / "evaluator_wrapper.py")],
                cwd=work_dir,
                env=environment,
                stdout=stdout_file,
                stderr=stderr_file,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
                preexec_fn=child_limits,
            )
            timed_out = False
            try:
                returncode = process.wait(timeout=TIME_LIMIT_SECONDS)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(process.pid, 9)
                returncode = process.wait()

        if timed_out:
            return None
        if returncode != 0 and not stdout_path.is_file():
            return None

        try:
            output = stdout_path.read_bytes()
        except OSError:
            return None
        if len(output) >= MAX_OUTPUT_BYTES:
            return None

        result = None
        for line in reversed(output.decode("utf-8", errors="replace").splitlines()):
            if line.startswith(RESULT_MARKER):
                try:
                    result = json.loads(line[len(RESULT_MARKER):])
                except json.JSONDecodeError:
                    return None
                break
        return result


def normalize_schedules(raw_schedules, expected_length: int) -> list[list[int]] | None:
    if not isinstance(raw_schedules, list) or len(raw_schedules) != 3:
        return None
    schedules = []
    for raw_schedule in raw_schedules:
        if not isinstance(raw_schedule, list) or len(raw_schedule) != expected_length:
            return None
        schedule = []
        for transaction_id in raw_schedule:
            if isinstance(transaction_id, bool) or not isinstance(transaction_id, int):
                return None
            schedule.append(transaction_id)
        if sorted(schedule) != list(range(expected_length)):
            return None
        schedules.append(schedule)
    return schedules


def independent_cost(schedule: list[int], workload) -> int:
    cost = workload.get_opt_seq_cost(schedule)
    if isinstance(cost, bool) or not isinstance(cost, int):
        raise ValueError("non-integer schedule cost")
    return cost


def evaluate(candidate_path: Path, spec_dir: Path) -> tuple[bool, int | None, float | None, str]:
    if not spec_dir.is_dir():
        return False, None, None, "TXN_SPEC is not a directory"
    invalid_reason = structural_check(candidate_path, spec_dir)
    if invalid_reason is not None:
        return False, None, None, invalid_reason

    raw_result = run_candidate(candidate_path, spec_dir)
    if raw_result is None:
        return False, None, None, "failed or exceeded 600-second runtime limit"
    if not isinstance(raw_result, dict) or "returned_cost" not in raw_result or "schedules" not in raw_result:
        return False, None, None, "invalid get_random_costs result"

    try:
        returned_cost = raw_result["returned_cost"]
        if isinstance(returned_cost, bool) or not isinstance(returned_cost, int):
            return False, None, None, "invalid returned cost"
    except (TypeError, ValueError):
        return False, None, None, "invalid returned cost"

    try:
        sys.path.insert(0, str(spec_dir))
        txn_simulator = importlib.import_module("txn_simulator")
        workload_module = importlib.import_module("workloads")
        workloads = [
            txn_simulator.Workload(workload_module.WORKLOAD_1),
            txn_simulator.Workload(workload_module.WORKLOAD_2),
            txn_simulator.Workload(workload_module.WORKLOAD_3),
        ]
        expected_length = workloads[0].num_txns
        schedules = normalize_schedules(raw_result["schedules"], expected_length)
        if schedules is None:
            return False, None, None, "invalid schedules"
        true_costs = [independent_cost(schedule, workload) for schedule, workload in zip(schedules, workloads)]
        total_makespan = sum(true_costs)
        if returned_cost != total_makespan:
            return False, None, None, "reported cost does not match schedules"
        score = round(1_000_000 / (1 + total_makespan), 2)
        return True, total_makespan, score, "valid"
    except Exception:
        return False, None, None, "schedule verification failed"


def emit(valid: bool, total_makespan: int | None, score: float | None, reason: str) -> None:
    payload = {
        "valid": bool(valid),
        "total_makespan": total_makespan,
        "score": score,
        "reason": reason,
    }
    print(json.dumps(payload, separators=(",", ":")))


def main() -> None:
    parser = argparse.ArgumentParser(description="Grade an initial_program.py submission")
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()

    spec_variable = os.environ.get("TXN_SPEC")
    if not spec_variable:
        raise RuntimeError("TXN_SPEC is not set")
    spec_dir = Path(spec_variable).resolve()
    candidate_path = args.candidate.resolve()
    valid, total_makespan, score, reason = evaluate(candidate_path, spec_dir)
    emit(valid, total_makespan, score, reason)


if __name__ == "__main__":
    main()
