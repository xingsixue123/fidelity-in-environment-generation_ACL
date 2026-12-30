#!/usr/bin/env python3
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

MAX_CANDIDATE_BYTES = 16 * 1024 * 1024
MAX_RESULT_BYTES = 2 * 1024 * 1024
TIME_LIMIT_SECONDS = 600
MEMORY_LIMIT_BYTES = 12 * 1024 * 1024 * 1024

CHILD_RUNNER = r'''
import importlib.util
import json
import os
import sys

sys.dont_write_bytecode = True
candidate_path, spec_path, result_path = sys.argv[1:4]
sys.path[:] = [spec_path] + [p for p in sys.path[1:] if p and os.path.isdir(p)]

def write_result(value):
    with open(result_path, "w", encoding="utf-8") as stream:
        json.dump(value, stream, allow_nan=False, separators=(",", ":"))

try:
    module_spec = importlib.util.spec_from_file_location("txn_candidate", candidate_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError("cannot load candidate")
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[module_spec.name] = module
    module_spec.loader.exec_module(module)
    result = module.get_random_costs()
    write_result({"ok": True, "result": result})
except BaseException as exc:
    try:
        write_result({"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:300]})
    except BaseException:
        pass
'''


def invalid(reason):
    return {"valid": False, "total_makespan": None, "score": None, "reason": reason}


def read_candidate(path):
    try:
        file_stat = path.stat()
        if not stat.S_ISREG(file_stat.st_mode):
            return None, "candidate is not a regular file"
        if file_stat.st_size > MAX_CANDIDATE_BYTES:
            return None, "candidate file is too large"
        data = path.read_bytes()
    except (OSError, ValueError) as exc:
        return None, "cannot read candidate: " + str(exc)[:160]
    if len(data) > MAX_CANDIDATE_BYTES:
        return None, "candidate file is too large"
    return data, None


def unchanged_outside_block(candidate, original):
    start_marker = b"# EVOLVE-BLOCK-START\n"
    end_marker = b"# EVOLVE-BLOCK-END"
    if original.count(start_marker) != 1 or original.count(end_marker) != 1:
        raise RuntimeError("invalid evolve markers in original program")
    if candidate.count(start_marker) != 1 or candidate.count(end_marker) != 1:
        return False
    prefix_end = original.index(start_marker) + len(start_marker)
    end_start = original.index(end_marker)
    suffix_start = original.rfind(b"\n", 0, end_start)
    if suffix_start < 0:
        raise RuntimeError("invalid end marker in original program")
    return candidate.startswith(original[:prefix_end]) and candidate.endswith(original[suffix_start:])


def child_limits():
    os.setsid()
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_RESULT_BYTES * 8, MAX_RESULT_BYTES * 8))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if hasattr(resource, "RLIMIT_NPROC"):
        resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
    resource.setrlimit(resource.RLIMIT_CPU, (TIME_LIMIT_SECONDS + 30, TIME_LIMIT_SECONDS + 30))


def stop_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def run_candidate(candidate_path, spec_path, workdir):
    result_path = workdir / "result.json"
    env = {
        "PATH": os.defpath,
        "LC_ALL": "C",
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "OPENBLAS_NUM_THREADS": "8",
        "OMP_NUM_THREADS": "8",
        "MKL_NUM_THREADS": "8",
        "TXN_SPEC": str(spec_path),
    }
    command = [
        sys.executable,
        "-I",
        "-c",
        CHILD_RUNNER,
        str(candidate_path),
        str(spec_path),
        str(result_path),
    ]
    with open(os.devnull, "rb") as stdin, open(os.devnull, "wb") as null_output:
        process = subprocess.Popen(
            command,
            stdin=stdin,
            stdout=null_output,
            stderr=null_output,
            cwd=spec_path,
            env=env,
            preexec_fn=child_limits,
        )
        timed_out = False
        try:
            return_code = process.wait(timeout=TIME_LIMIT_SECONDS)
        except subprocess.TimeoutExpired:
            timed_out = True
            return_code = None
        finally:
            stop_process_group(process)
            if return_code is None:
                process.wait()
    if timed_out:
        return None, "candidate exceeded the 600-second limit"
    if return_code != 0:
        return None, "candidate process exited unsuccessfully"
    try:
        if result_path.stat().st_size > MAX_RESULT_BYTES:
            return None, "candidate result is too large"
        raw_result = result_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None, "candidate did not produce a readable result"

    def reject_constant(value):
        raise ValueError("non-finite number " + value)

    try:
        payload = json.loads(raw_result, parse_constant=reject_constant)
    except (ValueError, RecursionError):
        return None, "candidate returned an unreadable result"
    if not isinstance(payload, dict) or payload.get("ok") is not True:
        if isinstance(payload, dict) and isinstance(payload.get("error"), str):
            return None, "candidate raised an error: " + payload["error"][:240]
        return None, "candidate did not complete successfully"
    return payload.get("result"), None


def validate_and_score(result, spec_path):
    if not isinstance(result, list) or len(result) != 2:
        return invalid("get_random_costs must return (total_makespan, schedules)")
    reported_total, schedules = result
    if type(reported_total) not in (int, float) or not math.isfinite(reported_total):
        return invalid("reported total makespan is not a finite number")
    if not isinstance(schedules, list) or len(schedules) != 3:
        return invalid("expected schedules for exactly three workloads")

    sys.path.insert(0, str(spec_path))
    from txn_simulator import Workload
    from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

    costs = []
    for index, (schedule, workload_json) in enumerate(
        zip(schedules, (WORKLOAD_1, WORKLOAD_2, WORKLOAD_3)), start=1
    ):
        workload = Workload(workload_json)
        if not isinstance(schedule, list) or any(type(txn) is not int for txn in schedule):
            return invalid("schedule %d is not a list of integer transaction ids" % index)
        if sorted(schedule) != list(range(workload.num_txns)):
            return invalid("schedule %d is not a permutation of all transactions" % index)
        costs.append(workload.get_opt_seq_cost(schedule))
    total = sum(costs)
    if reported_total != total:
        return invalid("reported total makespan does not match the schedules")
    return {
        "valid": True,
        "total_makespan": total,
        "score": 1_000_000 / (1 + total),
        "reason": "ok",
    }


def evaluate(candidate_path):
    spec_path = Path(os.environ["TXN_SPEC"]).resolve()
    original_path = spec_path / "initial_program.py"
    original = original_path.read_bytes()
    candidate_data, error = read_candidate(candidate_path)
    if error:
        return invalid(error)
    if not unchanged_outside_block(candidate_data, original):
        return invalid("code outside the evolve block was changed")

    with tempfile.TemporaryDirectory(prefix="txn-grader-") as temporary_directory:
        result, error = run_candidate(candidate_path.resolve(), spec_path, Path(temporary_directory))
    if error:
        return invalid(error)
    return validate_and_score(result, spec_path)


def main():
    if len(sys.argv) != 2:
        print("usage: python3 evaluator.py /path/to/initial_program.py", file=sys.stderr)
        return 2
    try:
        outcome = evaluate(Path(sys.argv[1]))
    except (OSError, KeyError, ImportError) as exc:
        print("evaluator error: " + str(exc), file=sys.stderr)
        return 1
    print(json.dumps(outcome, allow_nan=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
