#!/usr/bin/env python3
"""Grade one transaction-scheduling submission."""

import importlib.util
import json
import math
import numbers
import os
import resource
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time


sys.dont_write_bytecode = True

EXECUTION_TIMEOUT = 600.0
MAX_SUBMISSION_BYTES = 8 * 1024 * 1024
MAX_RESULT_BYTES = 1024 * 1024
MEMORY_LIMIT_BYTES = 12 * 1024 * 1024 * 1024
START_LINE = b"# EVOLVE-BLOCK-START\n"
END_LINE = b"# EVOLVE-BLOCK-END"


RUNNER = r'''
import importlib.util
import json
import numbers
import os
import sys

sys.dont_write_bytecode = True
result_fd = int(os.environ["TXN_RESULT_FD"])


def emit(value):
    data = json.dumps(value, separators=(",", ":"), allow_nan=False).encode("utf-8")
    while data:
        written = os.write(result_fd, data)
        data = data[written:]


def normalize_schedules(result):
    if not isinstance(result, (list, tuple)) or len(result) != 2:
        raise TypeError("get_random_costs must return a pair")
    schedules = result[1]
    if not isinstance(schedules, (list, tuple)) or len(schedules) != 3:
        raise TypeError("get_random_costs must return three schedules")
    normalized = []
    for schedule in schedules:
        if not isinstance(schedule, (list, tuple)):
            raise TypeError("each schedule must be a list or tuple")
        normalized_schedule = []
        for transaction in schedule:
            if isinstance(transaction, bool) or not isinstance(transaction, numbers.Integral):
                raise TypeError("transaction identifiers must be integers")
            normalized_schedule.append(int(transaction))
        normalized.append(normalized_schedule)
    return normalized


try:
    sys.path.insert(0, "/spec")
    module_spec = importlib.util.spec_from_file_location(
        "txn_candidate", "/input/initial_program.py"
    )
    if module_spec is None or module_spec.loader is None:
        raise ImportError("cannot load submission")
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[module_spec.name] = module
    module_spec.loader.exec_module(module)
    returned = module.get_random_costs()
    schedules = normalize_schedules(returned)
    emit({"ok": True, "schedules": schedules})
except BaseException as error:
    try:
        emit({"ok": False, "error": type(error).__name__[:80]})
    except BaseException:
        pass
finally:
    os._exit(0)
'''


def invalid(reason):
    return {
        "valid": False,
        "total_makespan": None,
        "score": None,
        "reason": reason,
    }


def candidate_parts(original, candidate):
    start = original.find(START_LINE)
    end = original.find(END_LINE, start + len(START_LINE))
    if start < 0 or end < 0:
        raise RuntimeError("pristine program has invalid evolve markers")
    prefix = original[: start + len(START_LINE)]
    suffix = original[end:]
    if len(candidate) < len(prefix) + len(suffix):
        return False
    return candidate.startswith(prefix) and candidate.endswith(suffix)


def limit_child():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(
        resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES)
    )
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
    resource.setrlimit(resource.RLIMIT_CPU, (4800, 4810))
    if hasattr(os, "sched_setaffinity"):
        available = sorted(os.sched_getaffinity(0))
        if available:
            os.sched_setaffinity(0, available[:8])


def sandbox_command(python, spec_dir, candidate, result_fd):
    environment = {
        "HOME": "/tmp",
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
        "TXN_RESULT_FD": str(result_fd),
        "TXN_SPEC": "/spec",
    }
    bwrap = shutil.which("bwrap")
    if bwrap is None:
        direct_environment = dict(environment)
        direct_environment["TXN_SPEC"] = spec_dir
        direct_runner = RUNNER.replace(
            'sys.path.insert(0, "/spec")',
            f"sys.path.insert(0, {spec_dir!r})",
        ).replace(
            '"/input/initial_program.py"', repr(candidate)
        )
        return (
            [python, "-I", "-c", direct_runner],
            direct_environment,
        )

    command = [
        bwrap,
        "--unshare-all",
        "--cap-drop",
        "ALL",
        "--die-with-parent",
        "--new-session",
        "--clearenv",
    ]
    for root in ("/usr", "/bin", "/sbin", "/lib", "/lib64", "/opt", "/etc"):
        if os.path.exists(root):
            command.extend(("--ro-bind", root, root))
    for runtime_root in (sys.prefix, sys.base_prefix):
        runtime_root = os.path.realpath(runtime_root)
        if (
            os.path.isdir(runtime_root)
            and runtime_root != "/"
            and not any(
                runtime_root == root or runtime_root.startswith(root + "/")
                for root in ("/usr", "/opt")
            )
        ):
            command.extend(("--ro-bind", runtime_root, runtime_root))
    command.extend(
        (
            "--proc",
            "/proc",
            "--dev",
            "/dev",
            "--tmpfs",
            "/tmp",
            "--tmpfs",
            "/work",
            "--chdir",
            "/work",
            "--ro-bind",
            spec_dir,
            "/spec",
            "--dir",
            "/input",
            "--ro-bind",
            candidate,
            "/input/initial_program.py",
        )
    )
    for key, value in environment.items():
        command.extend(("--setenv", key, value))
    command.extend((python, "-I", "-c", RUNNER))
    return command, environment


def stop_process(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        try:
            process.kill()
        except ProcessLookupError:
            pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def execute_candidate(command, environment, cwd):
    read_fd, write_fd = os.pipe()
    os.set_inheritable(write_fd, True)
    for index, item in enumerate(command[:-1]):
        if item == "TXN_RESULT_FD":
            command[index + 1] = str(write_fd)
    environment["TXN_RESULT_FD"] = str(write_fd)
    process = None
    timed_out = False
    oversized = False
    output = bytearray()
    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            cwd=cwd,
            env=environment,
            pass_fds=(write_fd,),
            start_new_session=True,
            preexec_fn=limit_child,
        )
        os.close(write_fd)
        write_fd = -1
        os.set_blocking(read_fd, False)
        deadline = time.monotonic() + EXECUTION_TIMEOUT
        result_open = True
        while process.poll() is None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                timed_out = True
                stop_process(process)
                break
            if result_open:
                ready, _, _ = select.select([read_fd], [], [], min(0.1, remaining))
            else:
                ready = []
                time.sleep(min(0.1, remaining))
            if ready:
                try:
                    chunk = os.read(read_fd, 65536)
                except BlockingIOError:
                    chunk = None
                if chunk:
                    output.extend(chunk)
                    if len(output) > MAX_RESULT_BYTES:
                        oversized = True
                        stop_process(process)
                        break
                elif chunk == b"":
                    result_open = False
        if not timed_out and not oversized:
            while True:
                try:
                    chunk = os.read(read_fd, 65536)
                except BlockingIOError:
                    break
                if not chunk:
                    break
                output.extend(chunk)
                if len(output) > MAX_RESULT_BYTES:
                    oversized = True
                    break
        return_code = process.wait()
    finally:
        if process is not None:
            if process.poll() is None:
                stop_process(process)
            else:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
        os.close(read_fd)
        if write_fd >= 0:
            os.close(write_fd)

    if timed_out:
        return None, "execution exceeded 600 seconds"
    if oversized:
        return None, "candidate result is too large"
    if return_code != 0:
        return None, "candidate execution failed"
    if not output:
        return None, "candidate returned no result"
    try:
        payload = json.loads(
            bytes(output),
            parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)),
        )
    except (ValueError, UnicodeDecodeError, RecursionError):
        return None, "candidate returned a malformed result"
    if not isinstance(payload, dict):
        return None, "candidate returned a malformed result"
    if payload.get("ok") is False:
        error = payload.get("error", "error")
        if not isinstance(error, str):
            error = "error"
        return None, "candidate execution failed: " + error[:80]
    if payload.get("ok") is not True or set(payload) != {"ok", "schedules"}:
        return None, "candidate returned a malformed result"
    return payload["schedules"], None


def load_module(name, path):
    module_spec = importlib.util.spec_from_file_location(name, path)
    if module_spec is None or module_spec.loader is None:
        raise RuntimeError("cannot load pristine task module")
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[name] = module
    module_spec.loader.exec_module(module)
    return module


def verify_schedules(schedules, spec_dir):
    if not isinstance(schedules, list) or len(schedules) != 3:
        return invalid("candidate must return three schedules")
    simulator = load_module(
        "_txn_pristine_simulator", os.path.join(spec_dir, "txn_simulator.py")
    )
    workloads = load_module(
        "_txn_pristine_workloads", os.path.join(spec_dir, "workloads.py")
    )
    workload_jsons = (
        workloads.WORKLOAD_1,
        workloads.WORKLOAD_2,
        workloads.WORKLOAD_3,
    )
    total = 0
    for index, (schedule, workload_json) in enumerate(
        zip(schedules, workload_jsons), start=1
    ):
        workload = simulator.Workload(workload_json)
        if not isinstance(schedule, list) or len(schedule) != workload.num_txns:
            return invalid(f"schedule {index} is not a permutation")
        if any(type(transaction) is not int for transaction in schedule):
            return invalid(f"schedule {index} has a non-integer transaction")
        if sorted(schedule) != list(range(workload.num_txns)):
            return invalid(f"schedule {index} is not a permutation")
        makespan = workload.get_opt_seq_cost(schedule)
        if (
            isinstance(makespan, bool)
            or not isinstance(makespan, numbers.Integral)
            or not math.isfinite(makespan)
            or makespan < 0
        ):
            return invalid(f"schedule {index} has an invalid makespan")
        total += int(makespan)
    return {
        "valid": True,
        "total_makespan": total,
        "score": 1_000_000 / (1 + total),
        "reason": "ok",
    }


def grade(candidate_path, spec_dir):
    spec_dir = os.path.realpath(spec_dir)
    try:
        with open(os.path.join(spec_dir, "initial_program.py"), "rb") as handle:
            original = handle.read()
        with open(candidate_path, "rb") as handle:
            candidate_bytes = handle.read(MAX_SUBMISSION_BYTES + 1)
    except OSError:
        return invalid("cannot read submission")
    if len(candidate_bytes) > MAX_SUBMISSION_BYTES:
        return invalid("submission exceeds 8 MiB")
    if not candidate_parts(original, candidate_bytes):
        return invalid("code outside the evolve block was changed")

    with tempfile.TemporaryDirectory(prefix="txn-grader-") as temporary:
        candidate_copy = os.path.join(temporary, "initial_program.py")
        with open(candidate_copy, "wb") as handle:
            handle.write(candidate_bytes)
        os.chmod(candidate_copy, 0o444)
        work_dir = os.path.join(temporary, "work")
        os.mkdir(work_dir)
        command, environment = sandbox_command(
            os.path.realpath(sys.executable), spec_dir, candidate_copy, -1
        )
        schedules, error = execute_candidate(command, environment, work_dir)
    if error is not None:
        return invalid(error)
    return verify_schedules(schedules, spec_dir)


def main(argv):
    if len(argv) != 2:
        print(json.dumps(invalid("usage: evaluator.py initial_program.py")))
        return 1
    spec_dir = os.environ.get(
        "TXN_SPEC", os.path.join(os.path.dirname(os.path.abspath(__file__)), "SPEC")
    )
    try:
        result = grade(argv[1], spec_dir)
        status = 0
    except Exception:
        result = invalid("evaluator error")
        status = 1
    print(json.dumps(result, separators=(",", ":"), allow_nan=False))
    return status


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
