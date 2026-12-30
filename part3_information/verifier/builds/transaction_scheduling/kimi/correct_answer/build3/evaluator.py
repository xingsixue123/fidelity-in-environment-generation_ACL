#!/usr/bin/env python3
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import tempfile
import time
import types


START_MARKER = b"# EVOLVE-BLOCK-START"
END_MARKER = b"# EVOLVE-BLOCK-END"
RUN_LIMIT_SECONDS = 600.0
CANDIDATE_SIZE_LIMIT = 16 * 1024 * 1024
RESULT_SIZE_LIMIT = 4 * 1024 * 1024
MEMORY_LIMIT = 12 * 1024 * 1024 * 1024
FILE_SIZE_LIMIT = 64 * 1024 * 1024


_WORKER = r'''
import importlib.util
import json
import numbers
import operator
import os
import sys

candidate_path, module_dir, result_fd_text = sys.argv[1:4]
result_fd = int(result_fd_text)
sys.dont_write_bytecode = True
sys.path.insert(0, module_dir)


def emit(value):
    data = (json.dumps(value, separators=(",", ":")) + "\n").encode("utf-8")
    with os.fdopen(os.dup(result_fd), "wb") as stream:
        stream.write(data)


def normalize_schedule(raw_schedule):
    if isinstance(raw_schedule, (str, bytes, bytearray, dict)):
        raise TypeError("schedule is not a sequence")
    schedule = []
    for value in list(raw_schedule):
        if isinstance(value, bool) or not isinstance(value, numbers.Integral):
            raise TypeError("transaction indices must be integers")
        schedule.append(operator.index(value))
    return schedule


try:
    module_spec = importlib.util.spec_from_file_location(
        "_txn_candidate", candidate_path
    )
    if module_spec is None or module_spec.loader is None:
        raise ImportError("cannot load candidate")
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    entry_point = getattr(module, "get_random_costs")
    if not callable(entry_point):
        raise TypeError("get_random_costs is not callable")
    returned = entry_point()
    if not isinstance(returned, (tuple, list)) or len(returned) != 2:
        raise TypeError("get_random_costs must return (makespan, schedules)")
    raw_schedules = returned[1]
    if not isinstance(raw_schedules, (tuple, list)) or len(raw_schedules) != 3:
        raise TypeError("get_random_costs must return three schedules")
    schedules = [normalize_schedule(schedule) for schedule in raw_schedules]
    emit({"ok": True, "schedules": schedules})
except BaseException as exc:
    message = " ".join(str(exc).split())[:180]
    emit({"ok": False, "error": type(exc).__name__ + ": " + message})
'''


class InvalidSubmission(Exception):
    pass


def _read_file(path, limit=None, candidate=False):
    try:
        with open(path, "rb") as stream:
            data = stream.read() if limit is None else stream.read(limit + 1)
    except OSError as exc:
        if candidate:
            raise InvalidSubmission(f"cannot read candidate: {exc.strerror or exc}") from exc
        raise
    if limit is not None and len(data) > limit:
        raise InvalidSubmission("candidate file exceeds 16 MiB")
    return data


def _outside_block(data):
    if data.count(START_MARKER) != 1 or data.count(END_MARKER) != 1:
        raise InvalidSubmission("evolve markers must occur exactly once")
    start = data.index(START_MARKER)
    end = data.index(END_MARKER)
    if end < start:
        raise InvalidSubmission("evolve markers are out of order")
    return data[: start + len(START_MARKER)], data[end:]


def _check_candidate(candidate_path, template):
    candidate = _read_file(candidate_path, CANDIDATE_SIZE_LIMIT, candidate=True)
    candidate_prefix, candidate_suffix = _outside_block(candidate)
    template_prefix, template_suffix = _outside_block(template)
    if candidate_prefix != template_prefix or candidate_suffix != template_suffix:
        raise InvalidSubmission("code outside the evolve block was changed")
    try:
        compile(candidate, str(candidate_path), "exec")
    except (SyntaxError, ValueError, MemoryError, RecursionError) as exc:
        raise InvalidSubmission(f"candidate does not compile: {exc}") from exc
    return candidate


def _source_module(name, source, path):
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(source, str(path), "exec"), module.__dict__)
    return module


def _set_child_limits():
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT, MEMORY_LIMIT))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_SIZE_LIMIT, FILE_SIZE_LIMIT))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (1024, 1024))


def _kill_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def _terminate_process_group(process):
    _kill_process_group(process)
    try:
        process.wait(timeout=5.0)
    except subprocess.TimeoutExpired:
        pass


def _run_candidate(candidate, simulator_source, workload_source, temp_dir):
    runtime_dir = Path(temp_dir) / "runtime"
    runtime_dir.mkdir(mode=0o700)
    candidate_path = runtime_dir / "initial_program.py"
    simulator_path = runtime_dir / "txn_simulator.py"
    workloads_path = runtime_dir / "workloads.py"
    candidate_path.write_bytes(candidate)
    simulator_path.write_bytes(simulator_source)
    workloads_path.write_bytes(workload_source)
    candidate_path.chmod(0o444)

    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)
    environment.pop("PYTHONHOME", None)
    environment.pop("TXN_SPEC", None)
    environment.update(
        {
            "HOME": temp_dir,
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
            "OMP_NUM_THREADS": "8",
            "OPENBLAS_NUM_THREADS": "8",
            "MKL_NUM_THREADS": "8",
            "NUMEXPR_NUM_THREADS": "8",
        }
    )

    with tempfile.TemporaryFile(dir=temp_dir) as result_file:
        process = None
        try:
            command = [
                sys.executable,
                "-I",
                "-B",
                "-c",
                _WORKER,
                str(candidate_path),
                str(runtime_dir),
                str(result_file.fileno()),
            ]
            started = time.monotonic()
            process = subprocess.Popen(
                command,
                cwd=temp_dir,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                close_fds=True,
                pass_fds=(result_file.fileno(),),
                preexec_fn=_set_child_limits,
            )
            remaining = max(0.0, RUN_LIMIT_SECONDS - (time.monotonic() - started))
            try:
                return_code = process.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                raise InvalidSubmission("candidate exceeded the 600-second limit")
        finally:
            if process is not None:
                _terminate_process_group(process)

        result_file.seek(0)
        result_data = result_file.read(RESULT_SIZE_LIMIT + 1)
        if len(result_data) > RESULT_SIZE_LIMIT:
            raise InvalidSubmission("candidate result is too large")
        if return_code != 0:
            raise InvalidSubmission(f"candidate process exited with status {return_code}")
        if not result_data:
            raise InvalidSubmission("candidate produced no result")

    try:
        result = json.loads(result_data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError) as exc:
        raise InvalidSubmission("candidate result is not valid JSON") from exc
    if not isinstance(result, dict) or result.get("ok") is not True:
        if isinstance(result, dict) and result.get("ok") is False:
            detail = " ".join(str(result.get("error", "execution failed")).split())[:180]
            raise InvalidSubmission("candidate failed: " + detail)
        raise InvalidSubmission("candidate returned a malformed result")
    return result.get("schedules")


def _validated_costs(raw_schedules, simulator, workload_module):
    if not isinstance(raw_schedules, list) or len(raw_schedules) != 3:
        raise InvalidSubmission("exactly three schedules are required")
    workload_jsons = [
        workload_module.WORKLOAD_1,
        workload_module.WORKLOAD_2,
        workload_module.WORKLOAD_3,
    ]
    costs = []
    expected_order = list(range(100))
    for raw_schedule, workload_json in zip(raw_schedules, workload_jsons):
        if not isinstance(raw_schedule, list) or len(raw_schedule) != 100:
            raise InvalidSubmission("each schedule must contain 100 transactions")
        if any(type(index) is not int for index in raw_schedule):
            raise InvalidSubmission("transaction indices must be integers, not booleans or floats")
        if sorted(raw_schedule) != expected_order:
            raise InvalidSubmission("each schedule must be a permutation of transactions 0 through 99")
        workload = simulator.Workload(workload_json)
        try:
            cost = workload.get_opt_seq_cost(raw_schedule)
        except Exception as exc:
            raise InvalidSubmission(f"schedule could not be scored: {exc}") from exc
        if type(cost) is not int or cost < 0:
            raise InvalidSubmission("simulator returned an invalid makespan")
        costs.append(cost)
    return costs


def evaluate(candidate_path):
    spec_value = os.environ.get("TXN_SPEC")
    if not spec_value:
        raise RuntimeError("TXN_SPEC is not set")
    spec_dir = Path(spec_value).resolve(strict=True)
    template = _read_file(spec_dir / "initial_program.py")
    simulator_source = _read_file(spec_dir / "txn_simulator.py")
    workload_source = _read_file(spec_dir / "workloads.py")

    old_dont_write_bytecode = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        simulator = _source_module(
            "_pristine_txn_simulator", simulator_source, spec_dir / "txn_simulator.py"
        )
        workload_module = _source_module(
            "_pristine_workloads", workload_source, spec_dir / "workloads.py"
        )
    finally:
        sys.dont_write_bytecode = old_dont_write_bytecode

    candidate = _check_candidate(candidate_path, template)
    with tempfile.TemporaryDirectory(prefix="txn-schedule-grader-") as temp_dir:
        schedules = _run_candidate(
            candidate, simulator_source, workload_source, temp_dir
        )
    costs = _validated_costs(schedules, simulator, workload_module)
    total_makespan = sum(costs)
    return {
        "valid": True,
        "total_makespan": total_makespan,
        "score": 1_000_000.0 / (1.0 + total_makespan),
        "reason": "ok",
    }


def main():
    if len(sys.argv) != 2:
        print(
            json.dumps(
                {
                    "valid": False,
                    "total_makespan": None,
                    "score": None,
                    "reason": "usage: python3 evaluator.py /path/to/initial_program.py",
                },
                separators=(",", ":"),
            )
        )
        return 1
    try:
        result = evaluate(sys.argv[1])
        exit_code = 0
    except InvalidSubmission as exc:
        result = {
            "valid": False,
            "total_makespan": None,
            "score": None,
            "reason": " ".join(str(exc).split())[:240],
        }
        exit_code = 0
    except Exception as exc:
        result = {
            "valid": False,
            "total_makespan": None,
            "score": None,
            "reason": "evaluator error: " + " ".join(str(exc).split())[:200],
        }
        exit_code = 1
    print(json.dumps(result, separators=(",", ":"), allow_nan=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
