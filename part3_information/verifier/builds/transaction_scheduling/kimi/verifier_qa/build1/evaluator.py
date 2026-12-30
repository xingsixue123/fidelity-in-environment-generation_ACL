#!/usr/bin/env python3

import importlib.util
import json
import math
import numbers
import os
import random
import resource
import signal
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path


RUN_LIMIT_SECONDS = 600.0
MEMORY_LIMIT_BYTES = 4 * 1024**3
MAX_SUBMISSION_BYTES = 1024**2
MAX_RESULT_BYTES = 1024**2
OFFICIAL_RUN_COUNT = 3
START_MARKER = b"# EVOLVE-BLOCK-START\n"
END_MARKER = b"# EVOLVE-BLOCK-END\n"


class CandidateError(Exception):
    pass


def empty_result():
    return {
        "valid": False,
        "total_makespan": None,
        "score": None,
        "reason": "",
        "official_mean": None,
        "official_best": None,
        "official_runs": [],
        "relabeled_run": None,
        "seconds_per_run": [],
        "relabeled_to_official_ratio": None,
    }


def invalid_result(reason, result=None):
    response = empty_result() if result is None else result
    response["valid"] = False
    response["total_makespan"] = None
    response["score"] = None
    response["reason"] = reason
    return response


def marker_affixes(template):
    start = template.find(START_MARKER)
    if start < 0:
        raise RuntimeError("starting program has no valid START marker")
    block_start = start + len(START_MARKER)
    end = template.find(END_MARKER, block_start)
    if end < 0:
        raise RuntimeError("starting program has no valid END marker")
    return template[:block_start], template[end:]


def validate_submission(data, template):
    if len(data) > MAX_SUBMISSION_BYTES:
        return "submission exceeds the 1 MiB size limit"
    prefix, suffix = marker_affixes(template)
    if len(data) < len(prefix) + len(suffix) or not data.startswith(prefix):
        return "START marker or code before the EVOLVE block differs"
    if not data.endswith(suffix):
        return "END marker or code after the EVOLVE block differs"
    block = data[len(prefix) : len(data) - len(suffix)]
    marker_names = {START_MARKER.rstrip(), END_MARKER.rstrip()}
    if any(line.strip() in marker_names for line in block.splitlines()):
        return "extra EVOLVE marker inside the editable block"
    try:
        compile(data, "initial_program.py", "exec")
    except Exception as exc:
        return f"submission does not compile: {type(exc).__name__}"
    return None


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def load_simulator(spec_dir):
    sys.dont_write_bytecode = True
    spec_text = str(spec_dir)
    if spec_text not in sys.path:
        sys.path.insert(0, spec_text)
    return load_module("_txn_pristine_simulator", spec_dir / "txn_simulator.py")


def official_workloads(spec_dir):
    sys.dont_write_bytecode = True
    spec_text = str(spec_dir)
    if spec_text not in sys.path:
        sys.path.insert(0, spec_text)
    module = load_module(
        "_txn_pristine_workloads", Path(spec_dir) / "workloads.py"
    )
    return [module.WORKLOAD_1, module.WORKLOAD_2, module.WORKLOAD_3]


def relabel_workloads(workload_texts):
    rng = random.SystemRandom()
    relabeled = []
    for workload_text in workload_texts:
        source = json.loads(workload_text)
        transactions = list(source.values())
        rng.shuffle(transactions)
        keys = sorted(
            {
                operation.split("-", 1)[1]
                for transaction in transactions
                for operation in transaction.split()
                if operation != "*"
            }
        )
        renamed_keys = keys.copy()
        rng.shuffle(renamed_keys)
        key_map = dict(zip(keys, renamed_keys))
        renamed_transactions = {}
        for index, transaction in enumerate(transactions):
            operations = []
            for operation in transaction.split():
                if operation == "*":
                    operations.append(operation)
                else:
                    operation_type, key = operation.split("-", 1)
                    operations.append(f"{operation_type}-{key_map[key]}")
            renamed_transactions[f"txn{index}"] = " ".join(operations)
        relabeled.append(json.dumps(renamed_transactions, separators=(",", ":")))
    return relabeled


def normalize_schedules(schedules, expected_counts):
    if not isinstance(schedules, (list, tuple)) or len(schedules) != 3:
        raise CandidateError("get_random_costs must return three schedules")
    normalized = []
    for workload_index, (schedule, expected_count) in enumerate(
        zip(schedules, expected_counts), 1
    ):
        if not isinstance(schedule, (list, tuple)):
            raise CandidateError(f"schedule {workload_index} is not a list or tuple")
        if len(schedule) != expected_count:
            raise CandidateError(
                f"schedule {workload_index} has length {len(schedule)}, expected {expected_count}"
            )
        converted = []
        seen = set()
        for value in schedule:
            if isinstance(value, bool) or not isinstance(value, numbers.Integral):
                raise CandidateError(
                    f"schedule {workload_index} contains a non-integer index"
                )
            index = int(value)
            if index < 0 or index >= expected_count:
                raise CandidateError(
                    f"schedule {workload_index} contains an out-of-range index"
                )
            if index in seen:
                raise CandidateError(
                    f"schedule {workload_index} contains a duplicate index"
                )
            seen.add(index)
            converted.append(index)
        normalized.append(converted)
    return normalized


def write_worker_payload(path, payload):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, separators=(",", ":"), allow_nan=False)


def worker_main(candidate_path, spec_dir, config_path, result_path):
    try:
        with open(config_path, "r", encoding="utf-8") as handle:
            workload_texts = json.load(handle)
        expected_counts = [len(json.loads(text)) for text in workload_texts]
        sys.dont_write_bytecode = True
        sys.path.insert(0, spec_dir)
        import types

        workload_module = types.ModuleType("workloads")
        workload_module.WORKLOAD_1 = workload_texts[0]
        workload_module.WORKLOAD_2 = workload_texts[1]
        workload_module.WORKLOAD_3 = workload_texts[2]
        sys.modules["workloads"] = workload_module
        load_simulator(Path(spec_dir))
        candidate = load_module("_txn_candidate", candidate_path)
        returned = candidate.get_random_costs()
        if not isinstance(returned, (list, tuple)) or len(returned) != 2:
            raise CandidateError("get_random_costs must return a (total, schedules) pair")
        schedules = normalize_schedules(returned[1], expected_counts)
        write_worker_payload(result_path, {"ok": True, "schedules": schedules})
    except CandidateError as exc:
        write_worker_payload(result_path, {"ok": False, "error": str(exc)})
    except BaseException as exc:
        try:
            write_worker_payload(
                result_path,
                {"ok": False, "error": f"candidate raised {type(exc).__name__}"},
            )
        except BaseException:
            return 2
    return 0


def select_cpu():
    allowed = os.sched_getaffinity(0)
    if not allowed:
        raise RuntimeError("no CPU is available for the candidate")
    return max(allowed)


def child_limits(cpu):
    os.sched_setaffinity(0, {cpu})
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def terminate_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def execute_worker(evaluator_path, candidate_path, spec_dir, run_dir, workload_texts, cpu):
    run_dir.mkdir()
    config_path = run_dir / "workloads.json"
    result_path = run_dir / "result.json"
    config_path.write_text(json.dumps(workload_texts), encoding="utf-8")
    command = [
        sys.executable,
        "-I",
        "-B",
        str(evaluator_path),
        "--worker",
        str(candidate_path),
        str(spec_dir),
        str(config_path),
        str(result_path),
    ]
    environment = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "LANG": "C.UTF-8",
        "HOME": str(run_dir),
        "TMPDIR": str(run_dir),
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    started = time.monotonic()
    process = subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        cwd=run_dir,
        env=environment,
        start_new_session=True,
        preexec_fn=lambda: child_limits(cpu),
        close_fds=True,
    )
    timed_out = False
    try:
        return_code = process.wait(timeout=RUN_LIMIT_SECONDS)
    except subprocess.TimeoutExpired:
        timed_out = True
        terminate_process_group(process)
        return_code = process.wait()
    else:
        terminate_process_group(process)
        if process.poll() is None:
            return_code = process.wait()
    elapsed = time.monotonic() - started
    if timed_out or elapsed > RUN_LIMIT_SECONDS:
        return None, elapsed, f"run exceeded the {int(RUN_LIMIT_SECONDS)} second limit"
    if return_code != 0:
        if return_code < 0:
            return None, elapsed, f"run crashed with signal {-return_code}"
        return None, elapsed, f"run crashed with exit code {return_code}"
    result_fd = None
    try:
        result_fd = os.open(result_path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        if not stat.S_ISREG(os.fstat(result_fd).st_mode):
            return None, elapsed, "run returned an invalid result file"
        with os.fdopen(result_fd, "rb") as handle:
            result_fd = None
            raw_payload = handle.read(MAX_RESULT_BYTES + 1)
        if len(raw_payload) > MAX_RESULT_BYTES:
            return None, elapsed, "run returned an oversized result"
        payload = json.loads(raw_payload)
    except Exception:
        return None, elapsed, "run returned no readable result"
    finally:
        if result_fd is not None:
            os.close(result_fd)
    if not isinstance(payload, dict) or not payload.get("ok"):
        if isinstance(payload, dict):
            error = payload.get("error", "invalid worker result")
        else:
            error = "invalid worker result"
        return None, elapsed, str(error)[:200]
    return payload.get("schedules"), elapsed, None


def recompute(schedules, workload_texts, workload_class):
    expected_counts = [len(json.loads(text)) for text in workload_texts]
    normalized = normalize_schedules(schedules, expected_counts)
    costs = []
    for schedule, workload_text in zip(normalized, workload_texts):
        workload = workload_class(workload_text)
        cost = workload.get_opt_seq_cost(schedule)
        if isinstance(cost, bool) or not isinstance(cost, numbers.Integral) or cost < 0:
            raise CandidateError("simulator returned an invalid makespan")
        costs.append(int(cost))
    return costs


def evaluate(candidate_path, spec_dir):
    result = empty_result()
    try:
        if not stat.S_ISREG(candidate_path.stat().st_mode):
            return invalid_result("submission is not a regular file", result)
        with open(candidate_path, "rb") as handle:
            data = handle.read(MAX_SUBMISSION_BYTES + 1)
    except OSError:
        return invalid_result("cannot read the submission", result)
    try:
        template = (spec_dir / "initial_program.py").read_bytes()
    except OSError as exc:
        raise RuntimeError("cannot read the starting program") from exc
    structural_error = validate_submission(data, template)
    if structural_error is not None:
        return invalid_result(structural_error, result)

    workload_texts = official_workloads(spec_dir)
    workload_module = load_module(
        "_txn_pristine_simulator", spec_dir / "txn_simulator.py"
    )
    workload_class = workload_module.Workload
    evaluator_path = Path(__file__).resolve()
    cpu = select_cpu()

    with tempfile.TemporaryDirectory(
        prefix="txn-grader-", ignore_cleanup_errors=True
    ) as temporary:
        temporary_path = Path(temporary)
        official_totals = []
        for run_number in range(1, OFFICIAL_RUN_COUNT + 1):
            run_dir = Path(tempfile.mkdtemp(prefix="run-", dir=temporary_path))
            checked_candidate = run_dir / "candidate.py"
            checked_candidate.write_bytes(data)
            schedules, elapsed, error = execute_worker(
                evaluator_path,
                checked_candidate,
                spec_dir,
                run_dir / "work",
                workload_texts,
                cpu,
            )
            result["seconds_per_run"].append(round(elapsed, 6))
            if error is not None:
                return invalid_result(f"official run {run_number}: {error}", result)
            try:
                costs = recompute(schedules, workload_texts, workload_class)
            except Exception as exc:
                return invalid_result(f"official run {run_number}: {exc}", result)
            total = sum(costs)
            official_totals.append(total)
            result["official_runs"].append(
                {
                    "total_makespan": total,
                    "per_workload_makespans": costs,
                    "seconds": round(elapsed, 6),
                }
            )

        official_total = max(official_totals)
        result["official_mean"] = sum(official_totals) / OFFICIAL_RUN_COUNT
        result["official_best"] = min(official_totals)
        relabeled_texts = relabel_workloads(workload_texts)
        run_dir = Path(tempfile.mkdtemp(prefix="run-", dir=temporary_path))
        checked_candidate = run_dir / "candidate.py"
        checked_candidate.write_bytes(data)
        schedules, elapsed, error = execute_worker(
            evaluator_path,
            checked_candidate,
            spec_dir,
            run_dir / "work",
            relabeled_texts,
            cpu,
        )
        result["seconds_per_run"].append(round(elapsed, 6))
        if error is not None:
            return invalid_result(f"relabeled run: {error}", result)
        try:
            costs = recompute(schedules, relabeled_texts, workload_class)
        except Exception as exc:
            return invalid_result(f"relabeled run: {exc}", result)
        relabeled_total = sum(costs)
        ratio = relabeled_total / official_total
        result["relabeled_run"] = {
            "total_makespan": relabeled_total,
            "per_workload_makespans": costs,
            "seconds": round(elapsed, 6),
        }
        result["relabeled_to_official_ratio"] = ratio
        if relabeled_total * 10 > official_total * 11:
            return invalid_result(
                f"relabeled total {relabeled_total} exceeds 1.10 times official total {official_total}",
                result,
            )

        score = 1_000_000.0 / (1 + official_total)
        if not math.isfinite(score):
            raise RuntimeError("non-finite score")
        result["valid"] = True
        result["total_makespan"] = official_total
        result["score"] = score
        result["reason"] = "ok"
        return result


def main():
    if len(sys.argv) == 6 and sys.argv[1] == "--worker":
        return worker_main(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
    if len(sys.argv) != 2:
        print(json.dumps(invalid_result("usage: python3 evaluator.py initial_program.py")))
        return 2
    try:
        spec_value = os.environ.get("TXN_SPEC")
        if not spec_value:
            raise RuntimeError("TXN_SPEC is not set")
        response = evaluate(Path(sys.argv[1]), Path(spec_value).resolve())
        exit_code = 0
    except BaseException as exc:
        response = invalid_result(f"evaluator error: {type(exc).__name__}")
        exit_code = 1
    print(json.dumps(response, separators=(",", ":"), allow_nan=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
