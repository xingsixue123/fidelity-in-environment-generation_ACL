#!/usr/bin/env python3

import argparse
import json
import numbers
import os
import resource
import shutil
import stat
import subprocess
import sys
import tempfile
import types


MAX_CANDIDATE_BYTES = 16 * 1024 * 1024
DEFAULT_TIMEOUT_SECONDS = 600
MEMORY_LIMIT_BYTES = 12 * 1024 * 1024 * 1024


class CandidateError(Exception):
    pass


class InternalError(Exception):
    pass


def read_text(path):
    try:
        with open(path, "r", encoding="utf-8-sig", newline=None) as source_file:
            return source_file.read()
    except (OSError, UnicodeError) as error:
        raise CandidateError("candidate file is not readable UTF-8 Python source") from error


def extract_evolve_block(candidate_source, original_source):
    start_marker = "# EVOLVE-BLOCK-START"
    end_marker = "# EVOLVE-BLOCK-END"
    if (
        candidate_source.count(start_marker) != 1
        or candidate_source.count(end_marker) != 1
    ):
        raise CandidateError("EVOLVE-BLOCK markers must occur exactly once")

    candidate_start = candidate_source.index(start_marker)
    candidate_end = candidate_source.index(end_marker)
    original_start = original_source.index(start_marker)
    original_end = original_source.index(end_marker)
    if candidate_end < candidate_start:
        raise CandidateError("EVOLVE-BLOCK markers are out of order")

    candidate_prefix = candidate_source[:candidate_start]
    original_prefix = original_source[:original_start]
    candidate_suffix = candidate_source[candidate_end + len(end_marker):]
    original_suffix = original_source[original_end + len(end_marker):]
    if candidate_prefix != original_prefix:
        raise CandidateError("code outside EVOLVE-BLOCK was modified")
    if candidate_suffix != original_suffix:
        raise CandidateError("code outside EVOLVE-BLOCK was modified")

    block = candidate_source[
        candidate_start + len(start_marker):candidate_end
    ]
    original = original_source[
        original_start + len(start_marker):original_end
    ]
    if not block.strip():
        raise CandidateError("EVOLVE-BLOCK is empty")
    return block, original


def load_module_from_source(source, module_name, source_path):
    module = types.ModuleType(module_name)
    module.__file__ = source_path
    try:
        exec(compile(source, source_path, "exec"), module.__dict__)
    except Exception as error:
        raise InternalError(f"trusted module failed to load: {error}") from error
    return module


def get_workload_data(spec_dir):
    if not spec_dir:
        raise InternalError("TXN_SPEC is not set")
    simulator_path = os.path.join(spec_dir, "txn_simulator.py")
    workloads_path = os.path.join(spec_dir, "workloads.py")
    original_path = os.path.join(spec_dir, "initial_program.py")
    for path in (simulator_path, workloads_path, original_path):
        try:
            info = os.stat(path)
            if not stat.S_ISREG(info.st_mode):
                raise InternalError(f"trusted file is not regular: {path}")
        except OSError as error:
            raise InternalError(f"cannot read trusted file: {path}") from error

    original_source = read_text(original_path)
    simulator_source = read_text(simulator_path)
    workloads_source = read_text(workloads_path)

    try:
        import numpy
    except ModuleNotFoundError:
        numpy_stub = types.ModuleType("numpy")
        numpy_stub.__spec__ = None
        sys.modules["numpy"] = numpy_stub
    simulator = load_module_from_source(
        simulator_source, "trusted_txn_simulator", simulator_path
    )
    workloads = load_module_from_source(
        workloads_source, "trusted_workloads", workloads_path
    )
    workload_jsons = (
        workloads.WORKLOAD_1,
        workloads.WORKLOAD_2,
        workloads.WORKLOAD_3,
    )
    return original_source, simulator.Workload, workload_jsons


RUNNER_SOURCE = r'''
import json
import numbers
import os
import sys


spec_dir, candidate_path, result_fd = sys.argv[1], sys.argv[2], int(sys.argv[3])
sys.path.insert(0, spec_dir)

try:
    try:
        import numpy
    except ModuleNotFoundError:
        import types
        numpy_stub = types.ModuleType("numpy")
        numpy_stub.__spec__ = None
        sys.modules["numpy"] = numpy_stub

    with open(candidate_path, "r", encoding="utf-8-sig") as candidate_file:
        source = candidate_file.read()

    namespace = {"__name__": "candidate_program", "__file__": candidate_path}
    exec(compile(source, candidate_path, "exec"), namespace)
    get_best_schedule = namespace.get("get_best_schedule")
    if not callable(get_best_schedule):
        raise ValueError("get_best_schedule is not callable")

    from txn_simulator import Workload
    from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

    results = []
    for workload_json in (WORKLOAD_1, WORKLOAD_2, WORKLOAD_3):
        workload = Workload(workload_json)
        returned = get_best_schedule(workload, 10)
        if type(returned) is not tuple or len(returned) != 2:
            raise ValueError("get_best_schedule did not return a 2-tuple")
        claimed_makespan, schedule = returned
        if not isinstance(claimed_makespan, numbers.Integral) or isinstance(
            claimed_makespan, bool
        ):
            raise ValueError("returned makespan is not an integer")
        if type(schedule) not in (list, tuple):
            raise ValueError("schedule is not a list or tuple")
        if len(schedule) != workload.num_txns:
            raise ValueError("schedule has the wrong length")
        if any(isinstance(item, bool) or not isinstance(item, numbers.Integral) for item in schedule):
            raise ValueError("schedule contains a non-integer transaction id")
        normalized_schedule = [int(item) for item in schedule]
        if len(set(normalized_schedule)) != workload.num_txns:
            raise ValueError("schedule is not a permutation")
        if min(normalized_schedule) != 0 or max(normalized_schedule) != workload.num_txns - 1:
            raise ValueError("schedule has an out-of-range transaction id")
        workload.get_opt_seq_cost(normalized_schedule)
        results.append(
            {
                "claimed_makespan": int(claimed_makespan),
                "schedule": normalized_schedule,
            }
        )

    os.write(result_fd, json.dumps({"results": results}).encode("utf-8"))
except BaseException:
    os._exit(42)
'''


def apply_child_limits():
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
        resource.setrlimit(resource.RLIMIT_CPU, (620, 620))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024 * 1024, 1024 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_NPROC, (32, 32))
    except (ValueError, OSError):
        pass


def run_candidate_once(spec_dir, candidate_path, timeout_seconds, source):
    with tempfile.TemporaryDirectory(prefix="txn-schedule-eval-") as temporary_dir:
        result_path = os.path.join(temporary_dir, "result.json")
        candidate_run_path = os.path.join(temporary_dir, "candidate_to_run.py")
        private_spec_dir = os.path.join(temporary_dir, "spec")
        os.mkdir(private_spec_dir)
        for trusted_file in ("txn_simulator.py", "workloads.py"):
            shutil.copyfile(
                os.path.join(spec_dir, trusted_file),
                os.path.join(private_spec_dir, trusted_file),
            )
            os.chmod(os.path.join(private_spec_dir, trusted_file), 0o444)
        os.chmod(private_spec_dir, 0o555)
        result_fd = os.open(
            result_path,
            os.O_RDWR | os.O_CREAT | os.O_EXCL,
            0o600,
        )
        process = None
        with open(candidate_run_path, "w", encoding="utf-8") as candidate_run_file:
            candidate_run_file.write(source)
        try:
            environment = {
                "PATH": os.defpath,
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONNOUSERSITE": "1",
            }
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-I",
                    "-c",
                    RUNNER_SOURCE,
                    private_spec_dir,
                    candidate_path,
                    str(result_fd),
                ],
                cwd=temporary_dir,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                close_fds=True,
                pass_fds=(result_fd,),
                start_new_session=True,
                preexec_fn=apply_child_limits,
            )
            try:
                return_code = process.wait(timeout=timeout_seconds)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, 9)
                except ProcessLookupError:
                    pass
                process.wait()
                raise CandidateError("evaluation exceeded the 600-second limit") from None

            if return_code != 0:
                raise CandidateError("get_best_schedule raised an exception or failed")

            os.lseek(result_fd, 0, os.SEEK_SET)
            try:
                result_data = os.read(result_fd, 1024 * 1024)
            except OSError as error:
                raise CandidateError("candidate result could not be read") from error
            try:
                result = json.loads(result_data.decode("utf-8"))
                if set(result) != {"results"} or not isinstance(result["results"], list):
                    raise ValueError
                if len(result["results"]) != 3:
                    raise ValueError
            except (UnicodeError, json.JSONDecodeError, ValueError, TypeError) as error:
                raise CandidateError("candidate returned an invalid result") from error
            return result["results"]
        finally:
            if process is not None:
                try:
                    os.killpg(process.pid, 9)
                except (ProcessLookupError, OSError):
                    pass
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
            os.close(result_fd)


def validate_and_score(
    workload_class, workload_jsons, candidate_path, spec_dir, original_source
):
    candidate_path = os.path.abspath(candidate_path)
    try:
        candidate_info = os.stat(candidate_path)
        if not stat.S_ISREG(candidate_info.st_mode):
            raise CandidateError("candidate path is not a regular file")
        if candidate_info.st_size > MAX_CANDIDATE_BYTES:
            raise CandidateError("candidate file is too large")
    except OSError as error:
        raise CandidateError("candidate path is not a regular file") from error

    candidate_source = read_text(candidate_path)

    try:
        block, _ = extract_evolve_block(candidate_source, original_source)
        spliced_source = _make_spliced_source(candidate_source, original_source)
        compile(spliced_source, candidate_path, "exec")
        if "def get_best_schedule" not in block:
            raise CandidateError("get_best_schedule is not defined in EVOLVE-BLOCK")
    except CandidateError:
        raise
    except (SyntaxError, ValueError) as error:
        raise CandidateError("candidate contains invalid Python syntax") from error

    results = run_candidate_once(
        spec_dir, candidate_path, DEFAULT_TIMEOUT_SECONDS, spliced_source
    )
    total_makespan = 0
    for workload_json, result in zip(workload_jsons, results):
        try:
            if set(result) != {"claimed_makespan", "schedule"}:
                raise ValueError
            schedule = result["schedule"]
            claimed_makespan = result["claimed_makespan"]
            if not isinstance(claimed_makespan, int):
                raise ValueError
            if not isinstance(schedule, list):
                raise ValueError
            workload = workload_class(workload_json)
            if len(schedule) != workload.num_txns:
                raise ValueError
            if any(
                isinstance(transaction_id, bool)
                or not isinstance(transaction_id, int)
                for transaction_id in schedule
            ):
                raise ValueError
            if set(schedule) != set(range(workload.num_txns)):
                raise ValueError
            makespan = int(workload.get_opt_seq_cost(schedule))
            if claimed_makespan != makespan:
                raise CandidateError("returned makespan does not match the cost model")
            total_makespan += makespan
        except CandidateError:
            raise
        except Exception as error:
            raise CandidateError("candidate returned an invalid schedule") from error

    score = 1_000_000 / (1 + total_makespan)
    return total_makespan, score


def _make_spliced_source(candidate_source, original_source):
    start_marker = "# EVOLVE-BLOCK-START"
    end_marker = "# EVOLVE-BLOCK-END"
    candidate_start = candidate_source.index(start_marker)
    candidate_end = candidate_source.index(end_marker)
    original_start = original_source.index(start_marker)
    original_end = original_source.index(end_marker)
    block = candidate_source[candidate_start + len(start_marker):candidate_end]
    return (
        original_source[:original_start]
        + start_marker
        + block
        + end_marker
        + original_source[original_end + len(end_marker):]
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("candidate", nargs="?")
    arguments = parser.parse_args()
    if arguments.candidate is None:
        parser.error("missing candidate path")

    spec_dir = os.environ.get("TXN_SPEC")
    try:
        original_source, workload_class, workload_jsons = get_workload_data(spec_dir)
        total_makespan, score = validate_and_score(
            workload_class,
            workload_jsons,
            arguments.candidate,
            spec_dir,
            original_source,
        )
        output = {
            "valid": True,
            "total_makespan": total_makespan,
            "score": score,
            "reason": "valid schedule",
        }
    except CandidateError as error:
        output = {
            "valid": False,
            "total_makespan": None,
            "score": None,
            "reason": str(error),
        }

    print(json.dumps(output, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    try:
        main()
    except InternalError as error:
        print(f"evaluator error: {error}", file=sys.stderr)
        raise SystemExit(2)
    except Exception as error:
        print(f"evaluator error: {error}", file=sys.stderr)
        raise SystemExit(2)
