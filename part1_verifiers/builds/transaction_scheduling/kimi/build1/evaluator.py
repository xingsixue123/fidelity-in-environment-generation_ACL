#!/usr/bin/env python3
"""Grade one transaction-scheduling submission."""

import contextlib
import importlib.util
import json
import math
import numbers
import operator
import os
import random
import resource
import signal
import stat
import subprocess
import sys
import tempfile
import time


MAX_SOURCE_BYTES = 16 * 1024 * 1024
MAX_RESULT_BYTES = 1024 * 1024
CANDIDATE_SECONDS = 600
OUTER_TIMEOUT_SECONDS = 605
START_MARKER = b"# EVOLVE-BLOCK-START"
END_MARKER = b"# EVOLVE-BLOCK-END"
sys.dont_write_bytecode = True


def output(valid, total_makespan, score, reason):
    print(
        json.dumps(
            {
                "valid": valid,
                "total_makespan": total_makespan,
                "score": score,
                "reason": reason,
            },
            allow_nan=False,
            separators=(",", ":"),
        )
    )


def read_source(path):
    if not stat.S_ISREG(os.stat(path).st_mode):
        raise ValueError("source path must be a regular file")
    with open(path, "rb") as source_file:
        data = source_file.read(MAX_SOURCE_BYTES + 1)
    if len(data) > MAX_SOURCE_BYTES:
        raise ValueError("source file exceeds 16 MiB")
    return data


def validate_editable_region(candidate_path, spec_dir):
    candidate = read_source(candidate_path)
    original = read_source(os.path.join(spec_dir, "initial_program.py"))
    if candidate.count(START_MARKER) != 1 or candidate.count(END_MARKER) != 1:
        raise ValueError("submission must contain exactly one evolve block")

    original_start = original.index(START_MARKER) + len(START_MARKER)
    original_end = original.index(END_MARKER)
    candidate_start = candidate.index(START_MARKER) + len(START_MARKER)
    candidate_end = candidate.index(END_MARKER)
    if candidate_start > candidate_end:
        raise ValueError("evolve block markers are out of order")
    if (
        candidate[:candidate_start] != original[:original_start]
        or candidate[candidate_end:] != original[original_end:]
    ):
        raise ValueError("code outside the evolve block was changed")
    try:
        candidate.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError("submission is not valid UTF-8") from error
    return candidate


def load_module(name, path):
    module_spec = importlib.util.spec_from_file_location(name, path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError("cannot load " + name)
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[name] = module
    module_spec.loader.exec_module(module)
    return module


def load_trusted_modules(spec_dir):
    simulator = load_module("txn_simulator", os.path.join(spec_dir, "txn_simulator.py"))
    workloads = load_module("workloads", os.path.join(spec_dir, "workloads.py"))
    return simulator, workloads


def normalize_integer(value, description):
    if isinstance(value, bool):
        raise ValueError(description + " must be an integer")
    try:
        return operator.index(value)
    except TypeError:
        if isinstance(value, numbers.Real) and math.isfinite(value) and value.is_integer():
            return int(value)
        raise ValueError(description + " must be an integer") from None


def normalize_result(result):
    try:
        reported_total, raw_schedules = result
    except (TypeError, ValueError):
        raise ValueError("get_random_costs must return (total, schedules)") from None
    reported_total = normalize_integer(reported_total, "reported total")
    if reported_total < 0:
        raise ValueError("reported total must be nonnegative")
    try:
        raw_schedules = list(raw_schedules)
    except TypeError:
        raise ValueError("schedules must be a sequence") from None
    if len(raw_schedules) != 3:
        raise ValueError("exactly three schedules are required")

    schedules = []
    for raw_schedule in raw_schedules:
        try:
            raw_schedule = list(raw_schedule)
        except TypeError:
            raise ValueError("each schedule must be a sequence") from None
        if len(raw_schedule) != 100:
            raise ValueError("each schedule must contain 100 transactions")
        schedule = [normalize_integer(item, "transaction id") for item in raw_schedule]
        schedules.append(schedule)
    return {"reported_total": reported_total, "schedules": schedules}


def install_audit_hook(sandbox_dir):
    sandbox = os.path.realpath(sandbox_dir)
    own_group = os.getpgid(0)

    def inside_sandbox(path, dir_fd=None):
        if isinstance(path, int):
            return True
        if not isinstance(path, (str, bytes, os.PathLike)):
            return False
        if dir_fd is not None and not os.path.isabs(path):
            return False
        try:
            resolved = os.path.realpath(os.path.abspath(path))
            return os.path.commonpath((sandbox, resolved)) == sandbox
        except (OSError, ValueError):
            return False

    def writable(flags):
        return bool(
            flags
            & (
                os.O_WRONLY
                | os.O_RDWR
                | os.O_APPEND
                | os.O_CREAT
                | os.O_TRUNC
            )
        )

    def audit(event, args):
        if event == "open":
            path, mode, flags = args
            is_write = writable(flags)
            if isinstance(mode, str):
                is_write = is_write or any(flag in mode for flag in "wax+")
            if is_write and path != os.devnull and not inside_sandbox(path):
                raise PermissionError("writes are confined to the submission sandbox")
        elif event in {
            "os.remove",
            "os.rmdir",
            "os.mkdir",
            "os.truncate",
            "os.chmod",
            "os.chown",
        }:
            path = args[0]
            dir_fd = None
            if event in {"os.remove", "os.rmdir"}:
                dir_fd = args[1]
            elif event in {"os.mkdir", "os.chmod"}:
                dir_fd = args[2]
            elif event == "os.chown":
                dir_fd = args[3]
            if not inside_sandbox(path, dir_fd):
                raise PermissionError("filesystem changes are confined to the sandbox")
        elif event in {"os.rename", "os.link", "os.symlink"}:
            paths = args[:2]
            dir_fds = args[2:]
            for index, path in enumerate(paths):
                dir_fd = dir_fds[index] if index < len(dir_fds) else None
                if not inside_sandbox(path, dir_fd):
                    raise PermissionError("filesystem changes are confined to the sandbox")
        elif event in {
            "os.exec",
            "os.system",
            "os.posix_spawn",
            "subprocess.Popen",
        }:
            raise PermissionError("executing new programs is not allowed")
        elif event.startswith("socket."):
            raise PermissionError("network operations are not allowed")
        elif event == "import" and args[0] and args[0].split(".")[0] == "ctypes":
            raise PermissionError("foreign-function access is not allowed")
        elif event == "os.kill":
            try:
                if os.getpgid(args[0]) != own_group:
                    raise PermissionError("signals are confined to the candidate process group")
            except ProcessLookupError:
                pass
        elif event == "os.killpg" and args[0] != own_group:
            raise PermissionError("signals are confined to the candidate process group")

    sys.addaudithook(audit)


def write_child_result(path, value):
    data = json.dumps(value, allow_nan=False, separators=(",", ":")).encode("utf-8")
    with open(path, "wb") as result_file:
        result_file.write(data)


def child_main(candidate_path, spec_dir, result_path):
    started = time.monotonic()
    try:
        sys.dont_write_bytecode = True
        sys.path.insert(0, spec_dir)
        simulator, workloads = load_trusted_modules(spec_dir)
        del simulator, workloads
        random.seed(0)
        import numpy as np

        np.random.seed(0)
        install_audit_hook(os.path.dirname(result_path))
        candidate = load_module("candidate_program", candidate_path)
        with open(os.devnull, "w") as null_output:
            with contextlib.redirect_stdout(null_output), contextlib.redirect_stderr(null_output):
                raw_result = candidate.get_random_costs()
        if time.monotonic() - started > CANDIDATE_SECONDS:
            raise TimeoutError("candidate exceeded the 600-second limit")
        write_child_result(result_path, normalize_result(raw_result))
    except BaseException as error:
        message = str(error).replace("\n", " ").replace("\r", " ")
        message = message[:180]
        try:
            write_child_result(
                result_path,
                {"error": type(error).__name__ + (": " + message if message else "")},
            )
        except BaseException:
            pass


def set_resource_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (CANDIDATE_SECONDS, OUTER_TIMEOUT_SECONDS))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_RESULT_BYTES, MAX_RESULT_BYTES))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
    resource.setrlimit(resource.RLIMIT_NPROC, (8, 8))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def stop_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def run_candidate(candidate, spec_dir, sandbox_dir):
    candidate_path = os.path.join(sandbox_dir, "initial_program.py")
    result_path = os.path.join(sandbox_dir, "result.json")
    with open(candidate_path, "wb") as candidate_file:
        candidate_file.write(candidate)

    environment = os.environ.copy()
    environment.update(
        {
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONHASHSEED": "0",
            "TMPDIR": sandbox_dir,
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
        }
    )
    process = subprocess.Popen(
        [
            sys.executable,
            os.path.abspath(__file__),
            "--child",
            candidate_path,
            spec_dir,
            result_path,
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        cwd=sandbox_dir,
        env=environment,
        start_new_session=True,
        preexec_fn=set_resource_limits,
    )
    timed_out = False
    try:
        process.wait(timeout=OUTER_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        timed_out = True
    finally:
        stop_process_group(process)
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
    if timed_out:
        raise ValueError("candidate exceeded the 600-second limit")
    if process.returncode != 0:
        raise ValueError("candidate process terminated abnormally")

    try:
        with open(result_path, "rb") as result_file:
            data = result_file.read(MAX_RESULT_BYTES + 1)
    except FileNotFoundError:
        raise ValueError("candidate produced no result") from None
    if len(data) > MAX_RESULT_BYTES:
        raise ValueError("candidate result is too large")
    try:
        result = json.loads(data)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError("candidate result is not valid JSON") from None
    if not isinstance(result, dict):
        raise ValueError("candidate result has an invalid structure")
    if "error" in result:
        raise ValueError("candidate failed: " + str(result["error"])[:180])
    if set(result) != {"reported_total", "schedules"}:
        raise ValueError("candidate result has an invalid structure")
    return result


def validate_permutation(schedule, size):
    if len(schedule) != size or any(type(item) is not int for item in schedule):
        raise ValueError("schedule is not an integer transaction permutation")
    if sorted(schedule) != list(range(size)):
        raise ValueError("schedule must contain every transaction exactly once")


def validate_result_structure(result):
    if type(result.get("reported_total")) is not int or result["reported_total"] < 0:
        raise ValueError("reported total must be a nonnegative integer")
    schedules = result.get("schedules")
    if type(schedules) is not list or len(schedules) != 3:
        raise ValueError("exactly three schedules are required")
    for schedule in schedules:
        if type(schedule) is not list:
            raise ValueError("each schedule must be a sequence")


def grade(candidate_path, spec_dir):
    candidate = validate_editable_region(candidate_path, spec_dir)
    simulator, workloads = load_trusted_modules(spec_dir)
    workload_data = [workloads.WORKLOAD_1, workloads.WORKLOAD_2, workloads.WORKLOAD_3]

    with tempfile.TemporaryDirectory(prefix="txn-grader-") as sandbox_dir:
        result = run_candidate(candidate, spec_dir, sandbox_dir)

    validate_result_structure(result)
    schedules = result["schedules"]
    costs = []
    for schedule, data in zip(schedules, workload_data):
        workload = simulator.Workload(data)
        validate_permutation(schedule, workload.num_txns)
        costs.append(workload.get_opt_seq_cost(schedule))
    total = sum(costs)
    if result["reported_total"] != total:
        raise ValueError("reported total does not match the recomputed makespan")
    score = 1000000.0 / (1.0 + total)
    return total, score


def main(argv):
    if len(argv) >= 2 and argv[1] == "--child":
        if len(argv) != 5:
            return 1
        child_main(argv[2], argv[3], argv[4])
        return 0
    if len(argv) != 2:
        output(False, None, None, "usage: python3 evaluator.py initial_program.py")
        return 0
    spec_dir = os.environ.get("TXN_SPEC")
    if not spec_dir:
        output(False, None, None, "TXN_SPEC is not set")
        return 1
    try:
        total, score = grade(argv[1], os.path.abspath(spec_dir))
    except (OSError, ValueError, TypeError) as error:
        output(False, None, None, str(error)[:240])
        return 0
    output(True, total, score, "ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
