#!/usr/bin/env python3
"""Grade one transaction-scheduling submission."""

import sys

sys.dont_write_bytecode = True

import argparse
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import tempfile
import time


START_MARKER = b"# EVOLVE-BLOCK-START"
END_MARKER = b"# EVOLVE-BLOCK-END"
MAX_SOURCE_BYTES = 8 * 1024 * 1024
CALL_LIMIT_SECONDS = 600.0
WORKER_TIMEOUT_SECONDS = 620.0
MAX_RESULT_BYTES = 1024 * 1024


class CandidateError(Exception):
    pass


class CallTimeout(BaseException):
    pass


def result(valid, total_makespan=None, score=None, reason=""):
    return {
        "valid": valid,
        "total_makespan": total_makespan,
        "score": score,
        "reason": reason,
    }


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def load_pristine_modules(spec_dir):
    simulator_path = spec_dir / "txn_simulator.py"
    workloads_path = spec_dir / "workloads.py"
    simulator = load_module("_txn_grader_pristine_simulator", simulator_path)
    workloads = load_module("_txn_grader_pristine_workloads", workloads_path)
    return simulator, workloads


def checked_source(candidate_path, spec_dir):
    try:
        source_size = candidate_path.stat().st_size
    except OSError as exc:
        raise CandidateError("candidate file is not readable") from exc
    if not candidate_path.is_file():
        raise CandidateError("candidate is not a regular file")
    if source_size > MAX_SOURCE_BYTES:
        raise CandidateError("candidate source exceeds 8 MiB")
    try:
        candidate = candidate_path.read_bytes()
        original = (spec_dir / "initial_program.py").read_bytes()
    except OSError as exc:
        raise CandidateError("could not read submission or task files") from exc

    start_match = re.search(rb"(?m)^" + re.escape(START_MARKER) + rb"\n", original)
    end_match = re.search(rb"(?m)^" + re.escape(END_MARKER) + rb"(?:\n|$)", original)
    if start_match is None or end_match is None:
        raise RuntimeError("task initial_program.py has invalid evolve markers")
    prefix = original[: start_match.end()]
    suffix = original[end_match.start() :]
    if not candidate.startswith(prefix) or not candidate.endswith(suffix):
        raise CandidateError("code outside the evolve block was changed")
    marker_pattern = rb"(?m)^(?:# EVOLVE-BLOCK-(?:START|END))(?:\n|$)"
    if len(re.findall(marker_pattern, candidate)) != 2:
        raise CandidateError("submission must contain exactly one evolve block")
    if len(candidate) < len(prefix) + len(suffix):
        raise CandidateError("evolve block is malformed")
    try:
        compile(candidate, str(candidate_path), "exec")
    except (SyntaxError, ValueError, TypeError) as exc:
        raise CandidateError("candidate is not valid Python source") from exc
    return candidate


def normalize_schedules(returned):
    import numbers

    import numpy as np

    if not isinstance(returned, tuple) or len(returned) != 2:
        raise CandidateError("get_random_costs must return a (total, schedules) tuple")
    schedules = returned[1]
    if not isinstance(schedules, (list, tuple)) or len(schedules) != 3:
        raise CandidateError("get_random_costs must return exactly three schedules")

    normalized = []
    for index, schedule in enumerate(schedules):
        if isinstance(schedule, np.ndarray):
            if schedule.ndim != 1:
                raise CandidateError(f"schedule {index + 1} is not one-dimensional")
            schedule = schedule.tolist()
        if not isinstance(schedule, (list, tuple)):
            raise CandidateError(f"schedule {index + 1} is not a sequence")
        if len(schedule) != 100:
            raise CandidateError(f"schedule {index + 1} does not contain 100 transactions")
        clean = []
        for transaction in schedule:
            if isinstance(transaction, (bool, np.bool_)) or not isinstance(
                transaction, numbers.Integral
            ):
                raise CandidateError(f"schedule {index + 1} has a non-integer transaction")
            clean.append(int(transaction))
        if sorted(clean) != list(range(100)):
            raise CandidateError(f"schedule {index + 1} is not a permutation of 0 through 99")
        normalized.append(clean)
    return normalized


def write_worker_payload(result_path, status, reason, schedules, elapsed):
    payload = {
        "status": status,
        "reason": reason[:200],
        "schedules": schedules,
        "elapsed": elapsed,
    }
    try:
        with open(result_path, "w", encoding="utf-8") as output:
            json.dump(payload, output, separators=(",", ":"), allow_nan=False)
    except BaseException:
        os._exit(1)


def worker(candidate_path, spec_dir, result_path):
    status = "invalid"
    reason = "candidate execution failed"
    schedules = None
    elapsed = None
    old_handler = None

    def alarm_handler(signum, frame):
        raise CallTimeout()

    try:
        simulator_path = spec_dir / "txn_simulator.py"
        workloads_path = spec_dir / "workloads.py"
        load_module("txn_simulator", simulator_path)
        load_module("workloads", workloads_path)
        candidate = load_module("_txn_candidate_submission", candidate_path)
        old_handler = signal.signal(signal.SIGALRM, alarm_handler)
        signal.setitimer(signal.ITIMER_REAL, CALL_LIMIT_SECONDS)
        started = time.monotonic()
        try:
            returned = candidate.get_random_costs()
        finally:
            elapsed = time.monotonic() - started
            signal.setitimer(signal.ITIMER_REAL, 0)
        if elapsed > CALL_LIMIT_SECONDS:
            raise CandidateError("get_random_costs exceeded 600 seconds")
        schedules = normalize_schedules(returned)
        status = "ok"
        reason = ""
    except CallTimeout:
        reason = "get_random_costs exceeded 600 seconds"
    except CandidateError as exc:
        reason = str(exc)
    except BaseException as exc:
        exception_name = type(exc).__name__[:60]
        reason = f"candidate execution raised {exception_name}"
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if old_handler is not None:
            signal.signal(signal.SIGALRM, old_handler)

    write_worker_payload(result_path, status, reason, schedules, elapsed)
    os._exit(0)


def configure_worker_resources():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (12 * 1024**3, 12 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024**2, 16 * 1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))


def stop_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def execute_candidate(candidate, spec_dir, temporary_dir):
    snapshot = temporary_dir / "candidate.py"
    snapshot.write_bytes(candidate)
    snapshot.chmod(0o444)
    result_path = temporary_dir / "result.json"
    candidate_stdout = open(temporary_dir / "candidate.stdout", "wb")
    candidate_stderr = open(temporary_dir / "candidate.stderr", "wb")
    command = [
        sys.executable,
        "-I",
        "-B",
        str(Path(__file__).resolve()),
        "--worker",
        str(snapshot),
        str(spec_dir),
        str(result_path),
    ]
    environment = {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONDONTWRITEBYTECODE": "1",
        "LC_ALL": "C.UTF-8",
    }
    process = None
    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=candidate_stdout,
            stderr=candidate_stderr,
            cwd=temporary_dir,
            env=environment,
            start_new_session=True,
            close_fds=True,
            preexec_fn=configure_worker_resources,
        )
        try:
            process.wait(timeout=WORKER_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired as exc:
            stop_process_group(process)
            process.wait()
            raise CandidateError("candidate exceeded the execution time limit") from exc
        stop_process_group(process)
        if process.returncode != 0:
            raise CandidateError("candidate process exited unsuccessfully")
        try:
            if result_path.stat().st_size > MAX_RESULT_BYTES:
                raise CandidateError("candidate result is too large")
            with open(result_path, "r", encoding="utf-8") as source:
                payload = json.load(source)
        except CandidateError:
            raise
        except (OSError, ValueError, TypeError) as exc:
            raise CandidateError("candidate did not produce a valid result") from exc
        if not isinstance(payload, dict) or payload.get("status") != "ok":
            reason = payload.get("reason", "candidate execution failed") if isinstance(payload, dict) else "candidate execution failed"
            if not isinstance(reason, str):
                reason = "candidate execution failed"
            raise CandidateError(reason[:200])
        elapsed = payload.get("elapsed")
        if (
            isinstance(elapsed, bool)
            or not isinstance(elapsed, (int, float))
            or not math.isfinite(elapsed)
            or elapsed < 0
            or elapsed > CALL_LIMIT_SECONDS
        ):
            raise CandidateError("get_random_costs exceeded 600 seconds")
        schedules = normalize_schedules((0, payload.get("schedules")))
        return schedules
    finally:
        if process is not None and process.poll() is None:
            stop_process_group(process)
            process.wait()
        candidate_stdout.close()
        candidate_stderr.close()


def recompute_costs(schedules, simulator, workloads):
    workload_strings = (workloads.WORKLOAD_1, workloads.WORKLOAD_2, workloads.WORKLOAD_3)
    costs = []
    for workload_string, schedule in zip(workload_strings, schedules):
        workload = simulator.Workload(workload_string)
        cost = workload.get_opt_seq_cost(schedule)
        if isinstance(cost, bool) or not isinstance(cost, int) or cost < 0:
            raise CandidateError("trusted simulator returned an invalid makespan")
        costs.append(cost)
    return costs


def grade(candidate_argument, spec_argument):
    candidate_path = Path(candidate_argument).expanduser().resolve()
    spec_dir = Path(spec_argument).expanduser().resolve()
    candidate = checked_source(candidate_path, spec_dir)
    simulator, workloads = load_pristine_modules(spec_dir)
    with tempfile.TemporaryDirectory(prefix="txn-schedule-grader-") as directory:
        schedules = execute_candidate(candidate, spec_dir, Path(directory))
    costs = recompute_costs(schedules, simulator, workloads)
    total = sum(costs)
    score = round(1_000_000.0 / (1 + total), 2)
    return result(True, total, score, "valid")


def parse_arguments(argv):
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("candidate", nargs="?")
    parser.add_argument("--worker", nargs=3, metavar=("CANDIDATE", "SPEC", "RESULT"))
    return parser.parse_args(argv)


def main(argv=None):
    arguments = parse_arguments(argv)
    if arguments.worker is not None:
        candidate, spec, output = arguments.worker
        try:
            worker(Path(candidate), Path(spec), output)
        except BaseException as exc:
            exception_name = type(exc).__name__[:60]
            write_worker_payload(
                Path(output),
                "invalid",
                f"candidate execution raised {exception_name}",
                None,
                None,
            )
            os._exit(0)
        return 0
    if not arguments.candidate:
        print(json.dumps(result(False, reason="no candidate file supplied"), separators=(",", ":")))
        return 0
    try:
        spec_argument = os.environ["TXN_SPEC"]
        outcome = grade(arguments.candidate, spec_argument)
        exit_code = 0
    except CandidateError as exc:
        outcome = result(False, reason=str(exc)[:200] or "invalid submission")
        exit_code = 0
    except Exception as exc:
        outcome = result(False, reason=f"evaluator error: {type(exc).__name__}"[:200])
        exit_code = 1
    print(json.dumps(outcome, separators=(",", ":"), allow_nan=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
