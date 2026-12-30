#!/usr/bin/env python3
"""Grade one transaction-scheduling candidate."""

import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import tempfile


START_MARKER = b"# EVOLVE-BLOCK-START"
END_MARKER = b"# EVOLVE-BLOCK-END"
MAX_SOURCE_BYTES = 8 * 1024 * 1024
MAX_RESULT_BYTES = 32 * 1024 * 1024
CANDIDATE_TIMEOUT = 600


class InvalidCandidate(Exception):
    pass


def _outside_evolve_block(source):
    if source.count(START_MARKER) != 1 or source.count(END_MARKER) != 1:
        raise InvalidCandidate("expected exactly one evolve block")
    start = source.index(START_MARKER)
    end = source.index(END_MARKER, start + len(START_MARKER))
    return source[: start + len(START_MARKER)], source[end:]


def _read_regular_file(path, limit):
    try:
        if not Path(path).is_file():
            raise InvalidCandidate("candidate must be a regular file")
        flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0)
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        descriptor = os.open(path, flags)
        with os.fdopen(descriptor, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise InvalidCandidate("candidate must be a regular file")
            data = stream.read(limit + 1)
    except InvalidCandidate:
        raise
    except OSError as error:
        raise InvalidCandidate(f"cannot read candidate: {error.strerror or 'I/O error'}")
    if len(data) > limit:
        raise InvalidCandidate("candidate file is too large")
    return data


def _validate_source(candidate_path, spec_dir):
    source = _read_regular_file(candidate_path, MAX_SOURCE_BYTES)
    try:
        reference = (spec_dir / "initial_program.py").read_bytes()
    except OSError:
        raise
    if _outside_evolve_block(source) != _outside_evolve_block(reference):
        raise InvalidCandidate("code outside the evolve block was changed")
    try:
        compile(source, str(candidate_path), "exec")
    except (SyntaxError, ValueError, TypeError) as error:
        raise InvalidCandidate(f"candidate does not compile: {type(error).__name__}")
    return source


def _set_resource_limits():
    memory_limit = 12 * 1024**3
    resource.setrlimit(resource.RLIMIT_AS, (memory_limit, memory_limit))
    resource.setrlimit(resource.RLIMIT_CPU, (CANDIDATE_TIMEOUT + 10,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_RESULT_BYTES,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (1024, 1024))
    if hasattr(resource, "RLIMIT_NPROC"):
        resource.setrlimit(resource.RLIMIT_NPROC, (128, 128))


def _worker_source():
    return r'''
import importlib.util
import json
import os
import random
import sys

candidate_path, result_path, spec_dir = sys.argv[1:4]
sys.path.insert(0, spec_dir)


def write_result(payload):
    temporary_path = result_path + "." + str(os.getpid())
    with open(temporary_path, "w", encoding="utf-8") as stream:
        json.dump(payload, stream, separators=(",", ":"), allow_nan=False)
    os.replace(temporary_path, result_path)


try:
    module_spec = importlib.util.spec_from_file_location("_txn_candidate", candidate_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError("cannot load candidate")
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[module_spec.name] = module
    module_spec.loader.exec_module(module)
    random.seed(42)
    import numpy
    numpy.random.seed(42)
    returned = module.get_random_costs()
    if not isinstance(returned, (tuple, list)) or len(returned) != 2:
        raise TypeError("get_random_costs must return (total, schedules)")
    total, schedules = returned
    write_result({"ok": True, "total": total, "schedules": schedules})
except BaseException as error:
    try:
        write_result({"ok": False, "error": type(error).__name__})
    except BaseException:
        pass
    sys.exit(1)
'''


def _kill_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


def _run_candidate(source):
    with tempfile.TemporaryDirectory(prefix="txn_sched_grader_") as directory:
        candidate_path = Path(directory) / "candidate.py"
        result_path = Path(directory) / "result.json"
        candidate_path.write_bytes(source)
        environment = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "LC_ALL": "C",
            "PYTHONHASHSEED": "0",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        with tempfile.TemporaryFile(prefix="txn_candidate_stderr_") as stderr:
            process = subprocess.Popen(
                [sys.executable, "-B", "-c", _worker_source(),
                 str(candidate_path), str(result_path), str(_SPEC_DIR)],
                cwd=directory,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=stderr,
                start_new_session=True,
                preexec_fn=_set_resource_limits,
            )
            try:
                return_code = process.wait(timeout=CANDIDATE_TIMEOUT)
            except subprocess.TimeoutExpired:
                _kill_process_group(process)
                raise InvalidCandidate("candidate exceeded the 600-second limit")

        if not result_path.exists():
            raise InvalidCandidate(f"candidate exited without a result (status {return_code})")
        result_data = _read_regular_file(result_path, MAX_RESULT_BYTES)
        try:
            result = json.loads(
                result_data,
                parse_constant=lambda value: (_ for _ in ()).throw(
                    ValueError(f"invalid JSON constant {value}")
                ),
            )
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError):
            raise InvalidCandidate("candidate returned an unreadable result")
        if not isinstance(result, dict) or not isinstance(result.get("ok"), bool):
            raise InvalidCandidate("candidate returned an invalid result envelope")
        if not result["ok"]:
            error_name = result.get("error", "error")
            if not isinstance(error_name, str) or len(error_name) > 80:
                error_name = "error"
            raise InvalidCandidate(f"candidate raised {error_name}")
        if return_code != 0:
            raise InvalidCandidate(f"candidate exited with status {return_code}")
        return result


def _load_module(path, name):
    module_spec = importlib.util.spec_from_file_location(name, path)
    if module_spec is None or module_spec.loader is None:
        raise RuntimeError(f"cannot load required task module {path}")
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[name] = module
    module_spec.loader.exec_module(module)
    return module


def _verify_result(result, spec_dir):
    total = result.get("total")
    schedules = result.get("schedules")
    if type(total) is not int:
        raise InvalidCandidate("reported total makespan must be an integer")
    if not isinstance(schedules, list) or len(schedules) != 3:
        raise InvalidCandidate("expected schedules for exactly three workloads")

    sys.dont_write_bytecode = True
    spec_path_string = str(spec_dir)
    sys.path.insert(0, spec_path_string)
    simulator = _load_module(spec_dir / "txn_simulator.py", "_txn_pristine_simulator")
    workload_module = _load_module(spec_dir / "workloads.py", "_txn_pristine_workloads")
    sys.path.remove(spec_path_string)
    workload_jsons = [
        workload_module.WORKLOAD_1,
        workload_module.WORKLOAD_2,
        workload_module.WORKLOAD_3,
    ]
    costs = []
    for index, (schedule, workload_json) in enumerate(zip(schedules, workload_jsons), 1):
        workload = simulator.Workload(workload_json)
        if not isinstance(schedule, list) or len(schedule) != workload.num_txns:
            raise InvalidCandidate(f"schedule {index} has the wrong length")
        if any(type(transaction) is not int for transaction in schedule):
            raise InvalidCandidate(f"schedule {index} contains a non-integer transaction")
        if sorted(schedule) != list(range(workload.num_txns)):
            raise InvalidCandidate(f"schedule {index} is not a transaction permutation")
        costs.append(workload.get_opt_seq_cost(schedule))

    actual_total = sum(costs)
    if total != actual_total:
        raise InvalidCandidate("reported total does not match the recomputed schedules")
    return actual_total


def _print_result(valid, total=None, score=None, reason=""):
    print(json.dumps({
        "valid": valid,
        "total_makespan": total,
        "score": score,
        "reason": reason,
    }, separators=(",", ":")))


def main(argv):
    if len(argv) != 2:
        print(f"usage: {argv[0]} /path/to/initial_program.py", file=sys.stderr)
        return 2
    try:
        spec_value = os.environ["TXN_SPEC"]
        spec_dir = Path(spec_value).resolve(strict=True)
        if not spec_dir.is_dir():
            raise NotADirectoryError(spec_value)
    except (KeyError, OSError) as error:
        print(f"evaluator error: invalid TXN_SPEC: {error}", file=sys.stderr)
        return 2

    global _SPEC_DIR
    _SPEC_DIR = spec_dir
    try:
        source = _validate_source(argv[1], spec_dir)
        result = _run_candidate(source)
        total = _verify_result(result, spec_dir)
    except InvalidCandidate as error:
        _print_result(False, reason=str(error))
        return 0
    except Exception as error:
        print(f"evaluator error: {type(error).__name__}: {error}", file=sys.stderr)
        return 1

    score = 1_000_000 / (1 + total)
    _print_result(True, total=total, score=score, reason="ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
