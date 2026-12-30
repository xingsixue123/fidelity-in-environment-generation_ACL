#!/usr/bin/env python3
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import select
import signal
import subprocess
import sys
import tempfile
import time


TIME_LIMIT_SECONDS = 600
MAX_CANDIDATE_BYTES = 4 * 1024 * 1024
MAX_RESULT_BYTES = 1024 * 1024
START_MARKER = "# EVOLVE-BLOCK-START"
END_MARKER = "# EVOLVE-BLOCK-END"

RUNNER = r'''
import functools
import json
import numbers
import os
import random
import sys
import types
import warnings

sys.dont_write_bytecode = True
random.seed(2)
candidate_path, spec_path, result_fd = sys.argv[1], sys.argv[2], int(sys.argv[3])
sys.path.insert(0, spec_path)
warnings.filterwarnings("ignore", message="Not OpenBLAS.*")
try:
    import site
    for package_directory in site.getsitepackages():
        if package_directory not in sys.path:
            sys.path.append(package_directory)
except ImportError:
    pass
open = functools.partial(open, opener=lambda path, flags: os.open(
    path, flags | getattr(os, "O_NOFOLLOW", 0)))


def json_default(value):
    if isinstance(value, numbers.Integral):
        return int(value)
    if isinstance(value, numbers.Real):
        return float(value)
    to_list = getattr(value, "tolist", None)
    if callable(to_list):
        return to_list()
    raise TypeError("result is not JSON serializable")


try:
    module = types.ModuleType("_txn_candidate")
    module.__file__ = candidate_path
    with open(candidate_path, "r", encoding="utf-8") as source_file:
        source = source_file.read()
    exec(compile(source, candidate_path, "exec"), module.__dict__)
    result = module.get_random_costs()
    payload = {"ok": True, "result": result}
except BaseException as exc:
    payload = {
        "ok": False,
        "error": (type(exc).__name__ + ": " + str(exc))[:400],
    }

encoded = json.dumps(payload, default=json_default, allow_nan=False,
                     separators=(",", ":")).encode("utf-8")
view = memoryview(encoded)
while view:
    written = os.write(result_fd, view)
    view = view[written:]
'''


class InvalidCandidate(Exception):
    pass


def load_module(path, name):
    module_spec = importlib.util.spec_from_file_location(name, path)
    if module_spec is None or module_spec.loader is None:
        raise RuntimeError("cannot load task module")
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module


def load_simulator(path):
    module_spec = importlib.util.spec_from_file_location(
        "_trusted_txn_simulator", path)
    if module_spec is None or module_spec.loader is None:
        raise RuntimeError("cannot load task simulator")
    module = importlib.util.module_from_spec(module_spec)
    source = path.read_text(encoding="utf-8")
    source = source.replace("import numpy as np\n", "")
    exec(compile(source, str(path), "exec"), module.__dict__)
    return module


def check_edit_boundaries(candidate_path, initial_path):
    if candidate_path.stat().st_size > MAX_CANDIDATE_BYTES:
        raise InvalidCandidate("candidate file is too large")
    try:
        candidate_text = candidate_path.read_text(encoding="utf-8")
        initial_text = initial_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise InvalidCandidate("candidate is not readable UTF-8") from exc

    def parts(text):
        lines = text.splitlines(keepends=True)
        starts = [i for i, line in enumerate(lines)
                  if line.rstrip("\r\n") == START_MARKER]
        ends = [i for i, line in enumerate(lines)
                if line.rstrip("\r\n") == END_MARKER]
        if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
            raise InvalidCandidate("invalid evolution-block markers")
        return "".join(lines[:starts[0] + 1]), "".join(lines[ends[0]:])

    candidate_prefix, candidate_suffix = parts(candidate_text)
    initial_prefix, initial_suffix = parts(initial_text)
    if candidate_prefix != initial_prefix or candidate_suffix != initial_suffix:
        raise InvalidCandidate("code outside the evolution block was changed")
    try:
        compile(candidate_text, str(candidate_path), "exec")
    except (SyntaxError, ValueError) as exc:
        raise InvalidCandidate("candidate has invalid Python syntax") from exc


def child_limits():
    os.setsid()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU,
                       (TIME_LIMIT_SECONDS + 10, TIME_LIMIT_SECONDS + 10))
    memory_limit = 12 * 1024 ** 3
    resource.setrlimit(resource.RLIMIT_AS, (memory_limit, memory_limit))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 ** 2,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
    if hasattr(resource, "RLIMIT_NPROC"):
        resource.setrlimit(resource.RLIMIT_NPROC, (512, 512))


def stop_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        if process.poll() is None:
            process.kill()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def run_candidate(candidate_path, spec_path):
    read_fd, write_fd = os.pipe()
    process = None
    output = bytearray()
    failure = None
    environment = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "LC_ALL": os.environ.get("LC_ALL", "C.UTF-8"),
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
    }
    with tempfile.TemporaryDirectory(prefix="txn-grader-") as work_dir, \
            tempfile.TemporaryFile(prefix="txn-grader-log-") as log_file:
        try:
            process = subprocess.Popen(
                [sys.executable, "-I", "-c", RUNNER,
                 str(candidate_path), str(spec_path), str(write_fd)],
                stdin=subprocess.DEVNULL,
                stdout=log_file,
                stderr=subprocess.STDOUT,
                cwd=work_dir,
                env=environment,
                pass_fds=(write_fd,),
                preexec_fn=child_limits,
                close_fds=True,
            )
            os.close(write_fd)
            write_fd = -1
            os.set_blocking(read_fd, False)
            deadline = time.monotonic() + TIME_LIMIT_SECONDS
            reached_eof = False
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    failure = "candidate exceeded the 600-second limit"
                    break
                readable, _, _ = select.select(
                    [read_fd], [], [], min(0.2, remaining))
                if readable:
                    try:
                        chunk = os.read(read_fd, 65536)
                    except BlockingIOError:
                        chunk = None
                    if chunk == b"":
                        reached_eof = True
                        break
                    if chunk:
                        output.extend(chunk)
                        if len(output) > MAX_RESULT_BYTES:
                            failure = "candidate returned an oversized result"
                            break
                if process.poll() is not None:
                    while True:
                        try:
                            chunk = os.read(read_fd, 65536)
                        except (BlockingIOError, OSError):
                            break
                        if not chunk:
                            reached_eof = True
                            break
                        output.extend(chunk)
                    break
            if failure is None and process.poll() is None:
                remaining = max(0, deadline - time.monotonic())
                try:
                    process.wait(timeout=remaining)
                except subprocess.TimeoutExpired:
                    failure = "candidate exceeded the 600-second limit"
            if failure is None and process.poll() != 0:
                failure = f"candidate process failed with exit code {process.poll()}"
            if failure is None and len(output) > MAX_RESULT_BYTES:
                failure = "candidate returned an oversized result"
        except (OSError, subprocess.SubprocessError) as exc:
            failure = "could not execute candidate"
        finally:
            if process is not None:
                stop_process_group(process)
            if write_fd >= 0:
                os.close(write_fd)
            os.close(read_fd)

    if failure is not None:
        raise InvalidCandidate(failure)
    try:
        payload = json.loads(bytes(output))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise InvalidCandidate("candidate returned no readable result") from exc
    if not isinstance(payload, dict) or "ok" not in payload:
        raise InvalidCandidate("candidate returned an invalid protocol result")
    if payload["ok"] is not True:
        reason = str(payload.get("error", "unknown error")).replace("\n", " ")
        reason = " ".join(reason.split())
        raise InvalidCandidate("candidate failed: " + reason[:160])
    if "result" not in payload:
        raise InvalidCandidate("candidate returned an invalid protocol result")
    return payload.get("result")


def validate_and_score(result, workload_class, workload_jsons):
    if not isinstance(result, (list, tuple)) or len(result) != 2:
        raise InvalidCandidate("get_random_costs must return (total, schedules)")
    reported_total, schedules = result
    if isinstance(reported_total, bool) or not isinstance(reported_total, (int, float)):
        raise InvalidCandidate("reported total makespan is not numeric")
    if not math.isfinite(reported_total):
        raise InvalidCandidate("reported total makespan is not finite")
    if not isinstance(schedules, list) or len(schedules) != 3:
        raise InvalidCandidate("expected schedules for all three workloads")

    costs = []
    for index, (schedule, workload_json) in enumerate(
            zip(schedules, workload_jsons), start=1):
        if not isinstance(schedule, list) or len(schedule) != 100:
            raise InvalidCandidate(f"schedule {index} must contain 100 transactions")
        if any(type(txn) is not int for txn in schedule):
            raise InvalidCandidate(f"schedule {index} contains a non-integer transaction")
        if sorted(schedule) != list(range(100)):
            raise InvalidCandidate(f"schedule {index} is not a permutation")
        workload = workload_class(workload_json)
        costs.append(workload.get_opt_seq_cost(schedule))

    total = sum(costs)
    if reported_total != total:
        raise InvalidCandidate("reported total does not match recomputed makespan")
    return total, 1000000.0 / (1 + total), costs


def evaluate(candidate_path, spec_path):
    initial_path = spec_path / "initial_program.py"
    check_edit_boundaries(candidate_path, initial_path)
    sys.dont_write_bytecode = True
    simulator = load_simulator(spec_path / "txn_simulator.py")
    workloads = load_module(spec_path / "workloads.py", "_trusted_txn_workloads")
    workload_jsons = [workloads.WORKLOAD_1, workloads.WORKLOAD_2,
                      workloads.WORKLOAD_3]
    result = run_candidate(candidate_path, spec_path)
    return validate_and_score(result, simulator.Workload, workload_jsons)


def main():
    if len(sys.argv) != 2:
        print(json.dumps({"valid": False, "total_makespan": None,
                          "score": None, "reason": "usage: evaluator.py candidate"},
                         separators=(",", ":")))
        return 1
    try:
        spec_path = Path(os.environ["TXN_SPEC"]).resolve(strict=True)
        candidate_path = Path(sys.argv[1]).resolve(strict=True)
        if not candidate_path.is_file():
            raise InvalidCandidate("candidate path is not a file")
        total, score, costs = evaluate(candidate_path, spec_path)
        response = {"valid": True, "total_makespan": total, "score": score,
                    "reason": "valid; workload costs " + "/".join(map(str, costs))}
        return_code = 0
    except InvalidCandidate as exc:
        response = {"valid": False, "total_makespan": None, "score": None,
                    "reason": str(exc)}
        return_code = 0
    except (OSError, KeyError, RuntimeError):
        response = {"valid": False, "total_makespan": None, "score": None,
                    "reason": "evaluator configuration error"}
        return_code = 1
    print(json.dumps(response, separators=(",", ":"), allow_nan=False))
    return return_code


if __name__ == "__main__":
    raise SystemExit(main())
