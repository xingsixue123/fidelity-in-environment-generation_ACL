#!/usr/bin/env python3

import json
import numbers
import os
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import importlib
from pathlib import Path


TIME_LIMIT = 600.0
AS_MAX_BYTES = 8_000_000_000
SOURCE_MAX_BYTES = 5_000_000
NOFILE_LIMIT = 64
NPROC_LIMIT = 256
FILE_SIZE_LIMIT = 100_000_000
START_MARKER = "# EVOLVE-BLOCK-START"
END_MARKER = "# EVOLVE-BLOCK-END"
REQUIRED_OUTPUT_KEYS = {"valid", "total_makespan", "score", "reason"}


def read_source(path):
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def validate_layout(candidate_path, spec_path):
    try:
        candidate_bytes = candidate_path.read_bytes()
    except OSError:
        return False, None, "cannot read candidate file"
    if len(candidate_bytes) > SOURCE_MAX_BYTES:
        return False, None, "candidate file is too large"
    try:
        text = candidate_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return False, None, "candidate file is not UTF-8 source code"

    original = read_source(spec_path / "initial_program.py")
    if original is None:
        return False, None, "cannot read original program"

    start = original.find(START_MARKER)
    end = original.find(END_MARKER, start + len(START_MARKER))
    if start < 0 or end < 0:
        return False, None, "original EVOLVE block is malformed"
    candidate_start = text.find(START_MARKER)
    candidate_end = text.find(END_MARKER, candidate_start + len(START_MARKER))
    if candidate_start < 0 or candidate_end < 0:
        return False, None, "EVOLVE block markers are missing"
    if text[: candidate_start] != original[: start]:
        return False, None, "code before EVOLVE block was modified"
    if text[candidate_end:] != original[end:]:
        return False, None, "code after EVOLVE block was modified"
    if text[candidate_start : candidate_end + len(END_MARKER)].strip() == (
        START_MARKER + "\n" + END_MARKER
    ).strip():
        return False, None, "EVOLVE block must define get_best_schedule"

    return True, text, "accepted layout"


def make_sandbox(spec_path, candidate_text):
    root = Path(tempfile.mkdtemp(prefix="txn-grader-"))
    candidate_dir = root / "candidate"
    candidate_dir.mkdir()
    (candidate_dir / "initial_program.py").write_text(candidate_text, encoding="utf-8")
    for name in ("txn_simulator.py", "workloads.py"):
        shutil.copyfile(spec_path / name, candidate_dir / name)
        os.chmod(candidate_dir / name, 0o444)
    return root, candidate_dir


def prepare_resource_limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (NOFILE_LIMIT, NOFILE_LIMIT))
    resource.setrlimit(resource.RLIMIT_NPROC, (NPROC_LIMIT, NPROC_LIMIT))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_SIZE_LIMIT, FILE_SIZE_LIMIT))
    resource.setrlimit(resource.RLIMIT_AS, (AS_MAX_BYTES, AS_MAX_BYTES))


def terminate_process_group(process_id):
    try:
        os.killpg(process_id, signal.SIGKILL)
    except ProcessLookupError:
        pass


def run_candidate(root, candidate_dir, timeout):
    command = [sys.executable, "-s", "-u", str(candidate_dir / "initial_program.py")]
    environment = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(root),
        "TMPDIR": str(root),
        "LC_ALL": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "PYTHONPATH": str(candidate_dir),
    }
    stdout_file = tempfile.TemporaryFile(dir=root)
    stderr_file = tempfile.TemporaryFile(dir=root)
    try:
        process = subprocess.Popen(
            command,
            cwd=candidate_dir,
            env=environment,
            stdout=stdout_file,
            stderr=stderr_file,
            preexec_fn=prepare_resource_limits,
            start_new_session=True,
        )
        process.communicate(timeout=timeout)
        stdout = read_tail(stdout_file)
        stderr = read_tail(stderr_file)
        return process.returncode, stdout, stderr, "completed"
    except subprocess.TimeoutExpired:
        terminate_process_group(process.pid)
        try:
            process.communicate(timeout=2)
        except subprocess.TimeoutExpired:
            terminate_process_group(process.pid)
            process.communicate()
        return None, "", "candidate exceeded the 600-second limit", "timeout"
    except OSError as error:
        return None, "", f"could not start candidate: {error}", "startup"
    finally:
        stdout_file.close()
        stderr_file.close()


def read_tail(stream):
    stream.seek(0, os.SEEK_END)
    stream.seek(max(0, stream.tell() - 1_000_000))
    return stream.read().decode("utf-8", errors="replace")


def parse_result(stdout):
    candidates = []
    for line in reversed(stdout.splitlines()):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and REQUIRED_OUTPUT_KEYS.issubset(value):
            candidates.append(value)
    if not candidates:
        return None, "candidate did not print its required JSON result"
    return candidates[0], "parsed"


def is_sequence(value):
    return isinstance(value, (list, tuple))


def evaluate(spec_path, candidate_path):
    ok, candidate_text, reason = validate_layout(candidate_path, spec_path)
    if not ok:
        return invalid(reason)

    root = None
    try:
        root, candidate_dir = make_sandbox(spec_path, candidate_text)
        returncode, stdout, stderr, status = run_candidate(root, candidate_dir, TIME_LIMIT)
    finally:
        if root is not None:
            shutil.rmtree(root, ignore_errors=True)

    if status == "timeout":
        return invalid("candidate exceeded the 600-second limit")
    if status == "startup":
        return invalid(stderr)
    if returncode != 0:
        detail = stderr.splitlines()[-1] if stderr.splitlines() else f"exit code {returncode}"
        return invalid(f"candidate failed: {detail}")

    result, reason = parse_result(stdout)
    if result is None:
        return invalid(reason)

    value = result.get("total_makespan")
    schedules = result.get("score")
    if not is_sequence(value) or len(value) != 3 or not is_sequence(schedules) or len(schedules) != 3:
        return invalid("candidate JSON has the wrong result shape")
    if any(not is_sequence(schedule) for schedule in schedules):
        return invalid("each candidate score must be a schedule sequence")

    sys.path.insert(0, str(spec_path))
    txn_simulator = importlib.import_module("txn_simulator")
    workloads = importlib.import_module("workloads")
    workload_jsons = [workloads.WORKLOAD_1, workloads.WORKLOAD_2, workloads.WORKLOAD_3]
    total_makespan = 0
    per_workload_costs = []
    try:
        for workload_json, schedule in zip(workload_jsons, schedules):
            workload = txn_simulator.Workload(workload_json)
            if len(schedule) != workload.num_txns:
                return invalid("schedule length does not match workload")
            if any(not isinstance(index, numbers.Integral) or isinstance(index, bool) for index in schedule):
                return invalid("schedule entries must be integer transaction indices")
            if sorted(schedule) != list(range(workload.num_txns)):
                return invalid("schedule is not a permutation of transaction indices")
            if workload.num_txns == 0:
                cost = 0
            else:
                cost = int(workload.get_opt_seq_cost(list(schedule)))
            per_workload_costs.append(cost)
            total_makespan += cost
    except Exception as error:
        return invalid(f"schedule verification failed: {error}")
    finally:
        sys.path.remove(str(spec_path))

    reported = [int(item) for item in value]
    if reported != per_workload_costs:
        return invalid("reported per-workload costs do not match schedules")

    score = 1_000_000 / (1 + total_makespan)
    return valid(total_makespan, score)


def valid(total_makespan, score):
    return {
        "valid": True,
        "total_makespan": total_makespan,
        "score": score,
        "reason": "verified",
    }


def invalid(reason):
    return {"valid": False, "total_makespan": None, "score": None, "reason": reason}


def main():
    try:
        spec_path = Path(os.environ["TXN_SPEC"]).resolve()
        candidate_path = Path(sys.argv[1]).resolve()
        if len(sys.argv) != 2:
            raise ValueError("usage: python3 evaluator.py /path/to/initial_program.py")
        if not spec_path.is_dir():
            raise ValueError("TXN_SPEC is not a directory")
        if not candidate_path.is_file():
            raise ValueError("candidate file does not exist")
        for name in ("TASK.md", "txn_simulator.py", "workloads.py", "initial_program.py"):
            path = spec_path / name
            if not path.is_file():
                raise ValueError(f"missing specification file: {name}")
        result = evaluate(spec_path, candidate_path)
    except Exception as error:
        result = invalid(f"evaluator error: {error}")
    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    main()
