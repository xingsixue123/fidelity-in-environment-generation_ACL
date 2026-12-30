#!/usr/bin/env python3

import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import tempfile


sys.dont_write_bytecode = True

START_MARKER = "# EVOLVE-BLOCK-START"
END_MARKER = "# EVOLVE-BLOCK-END"
TIME_LIMIT_SECONDS = 600
MAX_CANDIDATE_BYTES = 16 * 1024 * 1024
MAX_RESULT_BYTES = 1024 * 1024


class InvalidCandidate(Exception):
    pass


WORKER_SOURCE = r'''
import importlib.util
import json
import math
import numbers
import os
import sys

sys.dont_write_bytecode = True
result_path = sys.argv[3] if len(sys.argv) > 3 else None
stage = "setup"


def write_result(payload):
    fd = os.open(result_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, separators=(",", ":"), allow_nan=False)


try:
    spec_dir, candidate_path, result_path = sys.argv[1:4]
    sys.path.insert(0, spec_dir)
    stage = "import"
    module_spec = importlib.util.spec_from_file_location("_txn_candidate", candidate_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError("cannot load candidate")
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[module_spec.name] = module
    module_spec.loader.exec_module(module)
    stage = "execution"
    raw_total, raw_schedules = module.get_random_costs()
    stage = "result"
    if isinstance(raw_total, bool) or not isinstance(raw_total, numbers.Real):
        raise TypeError("total must be a real number")
    numeric_total = float(raw_total)
    if not math.isfinite(numeric_total) or not numeric_total.is_integer():
        raise ValueError("total must be a finite integer")
    schedules = []
    for raw_schedule in list(raw_schedules):
        schedule = []
        for value in list(raw_schedule):
            if isinstance(value, bool) or not isinstance(value, numbers.Integral):
                raise TypeError("schedule entries must be integers")
            schedule.append(int(value))
        schedules.append(schedule)
    write_result({"reported_total": int(numeric_total), "schedules": schedules})
except BaseException as exc:
    try:
        if result_path is not None and not os.path.exists(result_path):
            write_result({"error": type(exc).__name__, "stage": stage})
    except BaseException:
        pass
    sys.exit(20)
'''


def normalize_newlines(text):
    return text.replace("\r\n", "\n").replace("\r", "\n")


def read_candidate(candidate_path, baseline_path):
    try:
        file_stat = candidate_path.stat()
    except OSError as exc:
        raise InvalidCandidate("candidate file cannot be read") from exc
    if not stat.S_ISREG(file_stat.st_mode):
        raise InvalidCandidate("candidate is not a regular file")
    if file_stat.st_size > MAX_CANDIDATE_BYTES:
        raise InvalidCandidate("candidate file is too large")
    try:
        candidate = normalize_newlines(candidate_path.read_text(encoding="utf-8"))
        baseline = normalize_newlines(baseline_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as exc:
        raise InvalidCandidate("candidate must be readable UTF-8 Python") from exc
    if candidate.count(START_MARKER) != 1 or candidate.count(END_MARKER) != 1:
        raise InvalidCandidate("evolve markers must occur exactly once")
    base_before, base_marker, base_remainder = baseline.partition(START_MARKER)
    base_block, base_end_marker, base_after = base_remainder.partition(END_MARKER)
    cand_before, cand_marker, cand_remainder = candidate.partition(START_MARKER)
    cand_block, cand_end_marker, cand_after = cand_remainder.partition(END_MARKER)
    if not all((base_marker, base_end_marker, cand_marker, cand_end_marker)):
        raise InvalidCandidate("invalid evolve-block structure")
    if cand_before != base_before or cand_after != base_after:
        raise InvalidCandidate("changes are only allowed inside the evolve block")
    try:
        compile(candidate, str(candidate_path), "exec")
    except (SyntaxError, ValueError) as exc:
        raise InvalidCandidate("candidate has invalid Python syntax") from exc


def load_private_module(name, path):
    path = path.resolve()
    module_spec = importlib.util.spec_from_file_location(name, path)
    if module_spec is None or module_spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[name] = module
    module_spec.loader.exec_module(module)
    return module


def child_limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (12 * 1024**3, 12 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 * 1024, 16 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))


def kill_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def read_worker_result(result_path):
    try:
        if result_path.stat().st_size > MAX_RESULT_BYTES:
            raise InvalidCandidate("candidate result is too large")
        text = result_path.read_text(encoding="utf-8")

        def reject_constant(value):
            raise ValueError(f"invalid JSON constant {value}")

        payload = json.loads(text, parse_constant=reject_constant)
    except InvalidCandidate:
        raise
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
        raise InvalidCandidate("candidate returned no readable result") from exc
    if not isinstance(payload, dict):
        raise InvalidCandidate("candidate returned malformed result data")
    return payload


def run_candidate(candidate_path, spec_dir):
    candidate_path = candidate_path.resolve()
    spec_dir = spec_dir.resolve()
    with tempfile.TemporaryDirectory(prefix="txn-grader-") as temp_name:
        temp_dir = Path(temp_name)
        result_path = temp_dir / "result.json"
        environment = os.environ.copy()
        environment.update(
            {
                "HOME": temp_name,
                "TMPDIR": temp_name,
                "PYTHONNOUSERSITE": "1",
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONUNBUFFERED": "1",
            }
        )
        environment.pop("PYTHONPATH", None)
        environment.pop("PYTHONSTARTUP", None)
        environment.pop("PYTHONINSPECT", None)
        command = [
            sys.executable,
            "-B",
            "-c",
            WORKER_SOURCE,
            str(spec_dir),
            str(candidate_path),
            str(result_path),
        ]
        with (temp_dir / "stdout").open("wb") as stdout, (temp_dir / "stderr").open("wb") as stderr:
            process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=stdout,
                stderr=stderr,
                cwd=temp_name,
                env=environment,
                close_fds=True,
                start_new_session=True,
                preexec_fn=child_limits,
            )
            timed_out = False
            try:
                return_code = process.wait(timeout=TIME_LIMIT_SECONDS)
            except subprocess.TimeoutExpired:
                timed_out = True
                return_code = None
            finally:
                if timed_out or process.poll() is None:
                    kill_process_group(process)
                else:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
        if timed_out:
            raise InvalidCandidate("candidate exceeded the 600-second limit")
        payload = read_worker_result(result_path) if result_path.exists() else None
        if return_code != 0:
            if payload and isinstance(payload.get("error"), str):
                error_name = "".join(character for character in payload["error"] if character.isalnum() or character == "_")[:80]
                stage = payload.get("stage")
                if stage in {"setup", "import", "execution", "result"}:
                    raise InvalidCandidate(f"candidate {stage} failed: {error_name or 'exception'}")
            raise InvalidCandidate(f"candidate exited with status {return_code}")
        if payload is None:
            raise InvalidCandidate("candidate returned no result")
        if "error" in payload:
            raise InvalidCandidate("candidate execution failed")
        return payload


def validate_and_score(payload, simulator, workload_module):
    if set(payload) != {"reported_total", "schedules"}:
        raise InvalidCandidate("candidate returned malformed result data")
    reported_total = payload["reported_total"]
    schedules = payload["schedules"]
    if isinstance(reported_total, bool) or not isinstance(reported_total, int):
        raise InvalidCandidate("returned total must be an integer")
    if not isinstance(schedules, list) or len(schedules) != 3:
        raise InvalidCandidate("expected schedules for exactly three workloads")
    workload_jsons = (
        workload_module.WORKLOAD_1,
        workload_module.WORKLOAD_2,
        workload_module.WORKLOAD_3,
    )
    costs = []
    for index, (schedule, workload_json) in enumerate(zip(schedules, workload_jsons), start=1):
        workload = simulator.Workload(workload_json)
        if not isinstance(schedule, list) or len(schedule) != workload.num_txns:
            raise InvalidCandidate(f"schedule {index} has the wrong length")
        if any(isinstance(value, bool) or not isinstance(value, int) for value in schedule):
            raise InvalidCandidate(f"schedule {index} contains a non-integer")
        if sorted(schedule) != list(range(workload.num_txns)):
            raise InvalidCandidate(f"schedule {index} is not a transaction permutation")
        cost = workload.get_opt_seq_cost(schedule)
        if isinstance(cost, bool) or not isinstance(cost, int) or cost < 0:
            raise RuntimeError("official simulator returned an invalid cost")
        costs.append(cost)
    total = sum(costs)
    if reported_total != total:
        raise InvalidCandidate("returned total does not match the official simulator")
    score = 1_000_000.0 / (1 + total)
    if not math.isfinite(score):
        raise RuntimeError("score is not finite")
    return total, score


def emit(valid, total, score, reason):
    print(
        json.dumps(
            {"valid": valid, "total_makespan": total, "score": score, "reason": reason},
            separators=(",", ":"),
            allow_nan=False,
        ),
        flush=True,
    )


def main():
    if len(sys.argv) != 2:
        emit(False, None, None, "usage: python3 evaluator.py /path/to/initial_program.py")
        return 0
    try:
        spec_value = os.environ.get("TXN_SPEC")
        if not spec_value:
            raise InvalidCandidate("TXN_SPEC is not set")
        spec_dir = Path(spec_value).resolve()
        candidate_path = Path(sys.argv[1]).resolve()
        read_candidate(candidate_path, spec_dir / "initial_program.py")
        simulator = load_private_module("_txn_official_simulator", spec_dir / "txn_simulator.py")
        workloads = load_private_module("_txn_official_workloads", spec_dir / "workloads.py")
        payload = run_candidate(candidate_path, spec_dir)
        total, score = validate_and_score(payload, simulator, workloads)
        emit(True, total, score, "ok")
        return 0
    except InvalidCandidate as exc:
        emit(False, None, None, str(exc))
        return 0
    except Exception as exc:
        emit(False, None, None, f"evaluator error: {type(exc).__name__}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
