#!/usr/bin/env python3
"""Grade one transaction-scheduling submission."""

import ast
import json
import os
import random
import resource
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path


RUN_LIMIT_SECONDS = 600
MEMORY_LIMIT_BYTES = 4 * 1024**3
MAX_SUBMISSION_BYTES = 1024**2
MAX_RESULT_BYTES = 1024**2
OFFICIAL_RUNS = 3
START_MARKER = b"# EVOLVE-BLOCK-START\n"
END_MARKER = b"# EVOLVE-BLOCK-END\n"


WORKER_SOURCE = r'''
import importlib.util as _importlib_util
import numbers as _numbers
import os as _os
import sys as _sys

_isinstance = isinstance
_iter = iter
_next = next
_len = len
_int = int
_repr = repr
_str = str
_range = range
_Exception = Exception
_BaseException = BaseException
_TypeError = TypeError
_ValueError = ValueError
_StopIteration = StopIteration
_os_write = _os.write
_os_open = _os.open
_os_close = _os.close

_run_dir, _result_path, _candidate_path = _sys.argv[1:4]
_os.chdir(_run_dir)
_sys.path.insert(0, _run_dir)
_result_fd = _os_open(
    _result_path, _os.O_WRONLY | _os.O_CREAT | _os.O_TRUNC, 0o600
)


def _write_result(value):
    data = _repr(value).encode("utf-8", "backslashreplace")
    while data:
        written = _os_write(_result_fd, data)
        data = data[written:]


def _finite_items(value, expected, label):
    if _isinstance(value, (str, bytes, bytearray, dict)):
        raise _TypeError(label + " must be a finite iterable")
    iterator = _iter(value)
    items = []
    for _ in _range(expected):
        try:
            items.append(_next(iterator))
        except _StopIteration:
            raise _ValueError(label + " has too few items")
    try:
        _next(iterator)
    except _StopIteration:
        return items
    raise _ValueError(label + " has too many items")


try:
    _spec = _importlib_util.spec_from_file_location(
        "initial_program", _candidate_path
    )
    if _spec is None or _spec.loader is None:
        raise _ValueError("cannot load candidate module")
    _module = _importlib_util.module_from_spec(_spec)
    _sys.modules["initial_program"] = _module
    _spec.loader.exec_module(_module)
    _raw_result = _module.get_random_costs()
    if not _isinstance(_raw_result, (list, tuple)) or _len(_raw_result) != 2:
        raise _TypeError("get_random_costs must return (total, schedules)")
    _raw_schedules = _finite_items(_raw_result[1], 3, "schedules")
    _schedules = []
    for _raw_schedule in _raw_schedules:
        _raw_indices = _finite_items(_raw_schedule, 100, "schedule")
        _schedule = []
        for _value in _raw_indices:
            if _isinstance(_value, bool) or not _isinstance(
                _value, _numbers.Integral
            ):
                raise _TypeError("schedule indices must be integers, not bools")
            _schedule.append(_int(_value))
        _schedules.append(_schedule)
    _write_result({"schedules": _schedules})
except _BaseException as _exc:
    try:
        _message = (_str(type(_exc).__name__) + ": " + _str(_exc))[:300]
        _write_result({"error": _message})
    except _BaseException:
        pass
finally:
    try:
        _os_close(_result_fd)
    except _BaseException:
        pass
'''


def output(valid, total=None, score=None, reason="", **metrics):
    result = {
        "valid": valid,
        "total_makespan": total,
        "score": score,
        "reason": reason,
    }
    result.update(metrics)
    print(json.dumps(result, separators=(",", ":"), allow_nan=False), flush=True)


def template_parts(data):
    start = data.index(START_MARKER)
    body_start = start + len(START_MARKER)
    end = data.index(END_MARKER, body_start)
    return data[:body_start], data[end:]


def validate_submission(path, template):
    try:
        if not path.is_file():
            return None, "submission is not a regular file"
        with path.open("rb") as handle:
            data = handle.read(MAX_SUBMISSION_BYTES + 1)
    except OSError as exc:
        return None, "cannot read submission: " + str(exc)[:160]
    if len(data) > MAX_SUBMISSION_BYTES:
        return None, "submission exceeds 1 MiB"
    prefix, suffix = template_parts(template)
    if not data.startswith(prefix) or not data.endswith(suffix):
        return None, "bytes outside the EVOLVE block differ from the template"
    if len(data) < len(prefix) + len(suffix):
        return None, "malformed EVOLVE block"
    body = data[len(prefix) : len(data) - len(suffix)]
    marker_names = (START_MARKER.rstrip(b"\n"), END_MARKER.rstrip(b"\n"))
    if any(line.strip() in marker_names for line in body.splitlines()):
        return None, "extra marker line inside the EVOLVE block"
    try:
        compile(data, str(path), "exec")
    except (
        SyntaxError,
        ValueError,
        TypeError,
        MemoryError,
        RecursionError,
        OverflowError,
    ) as exc:
        return None, "submission does not compile: " + str(exc)[:200]
    return data, ""


def load_spec(spec_dir):
    template = (spec_dir / "initial_program.py").read_bytes()
    template_parts(template)
    namespace = {}
    path = spec_dir / "workloads.py"
    exec(compile(path.read_bytes(), str(path), "exec"), namespace)
    workloads = [namespace[f"WORKLOAD_{index}"] for index in range(1, 4)]
    if any(len(json.loads(value)) != 100 for value in workloads):
        raise ValueError("each official workload must contain 100 transactions")
    return template, workloads


def relabel_workloads(workloads):
    rng = random.SystemRandom()
    relabeled = []
    for workload_json in workloads:
        source = json.loads(workload_json)
        transactions = list(source.items())
        rng.shuffle(transactions)
        keys = set()
        for _, operations in transactions:
            for operation in operations.split(" "):
                if operation != "*":
                    keys.add(operation.split("-", 1)[1])
        destinations = list(keys)
        rng.shuffle(destinations)
        key_map = dict(zip(keys, destinations))
        renamed = {}
        for index, (_, operations) in enumerate(transactions):
            new_operations = []
            for operation in operations.split(" "):
                if operation == "*":
                    new_operations.append(operation)
                else:
                    kind, key = operation.split("-", 1)
                    new_operations.append(kind + "-" + key_map[key])
            renamed[f"txn{index}"] = " ".join(new_operations)
        relabeled.append(json.dumps(renamed, separators=(",", ":")))
    return relabeled


def choose_cpu():
    allowed = os.sched_getaffinity(0)
    if not allowed:
        raise RuntimeError("no CPUs available")
    return min(allowed)


def prepare_run_directory(root, candidate_bytes, spec_dir, workloads=None):
    run_dir = Path(tempfile.mkdtemp(prefix="run_", dir=root))
    candidate_path = run_dir / "initial_program.py"
    candidate_path.write_bytes(candidate_bytes)
    shutil.copyfile(spec_dir / "txn_simulator.py", run_dir / "txn_simulator.py")
    if workloads is None:
        shutil.copyfile(spec_dir / "workloads.py", run_dir / "workloads.py")
    else:
        lines = ["# Freshly relabeled public workloads.\n"]
        for index, workload in enumerate(workloads, 1):
            lines.append(f"WORKLOAD_{index} = {workload!r}\n")
        (run_dir / "workloads.py").write_text("".join(lines), encoding="utf-8")
    return run_dir, candidate_path


def terminate_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        try:
            process.kill()
        except ProcessLookupError:
            pass


def group_rss_bytes(process_group):
    total = 0
    page_size = os.sysconf("SC_PAGE_SIZE")
    try:
        entries = os.scandir("/proc")
    except OSError:
        return 0
    with entries:
        for entry in entries:
            if not entry.name.isdigit():
                continue
            try:
                stat = Path(entry.path, "stat").read_bytes()
                fields = stat[stat.rindex(b")") + 2 :].split()
                if int(fields[2]) == process_group:
                    total += int(fields[21]) * page_size
            except (OSError, ValueError, IndexError):
                continue
    return total


def run_candidate(candidate_bytes, spec_dir, root, cpu, workloads=None):
    run_dir, candidate_path = prepare_run_directory(
        root, candidate_bytes, spec_dir, workloads
    )
    result_path = Path(root) / (run_dir.name + "_result.txt")

    def limits():
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {cpu})

    environment = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(run_dir),
        "TMPDIR": str(run_dir),
        "LC_ALL": "C",
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
        "VECLIB_MAXIMUM_THREADS": "1",
    }
    start = time.monotonic()
    try:
        process = subprocess.Popen(
            [sys.executable, "-I", "-c", WORKER_SOURCE, str(run_dir), str(result_path), str(candidate_path)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            cwd=run_dir,
            env=environment,
            start_new_session=True,
            preexec_fn=limits,
        )
    except Exception:
        return {"error": "could not start candidate worker"}, time.monotonic() - start
    timed_out = False
    memory_exceeded = False
    deadline = start + RUN_LIMIT_SECONDS
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            timed_out = True
            return_code = None
            break
        try:
            return_code = process.wait(timeout=min(0.2, remaining))
            break
        except subprocess.TimeoutExpired:
            if group_rss_bytes(process.pid) > MEMORY_LIMIT_BYTES:
                memory_exceeded = True
                return_code = None
                break
    if timed_out or memory_exceeded:
        terminate_group(process)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
    else:
        terminate_group(process)
    elapsed = time.monotonic() - start
    if timed_out or elapsed > RUN_LIMIT_SECONDS:
        return {"error": f"exceeded {RUN_LIMIT_SECONDS} s wall-clock limit"}, elapsed
    if memory_exceeded:
        return {"error": "exceeded 4 GiB memory limit"}, elapsed
    if return_code != 0:
        return {"error": f"candidate worker exited with status {return_code}"}, elapsed
    try:
        if result_path.stat().st_size > MAX_RESULT_BYTES:
            return {"error": "candidate result is too large"}, elapsed
        payload = ast.literal_eval(result_path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError) as exc:
        return {"error": "cannot read candidate result: " + str(exc)[:160]}, elapsed
    if not isinstance(payload, dict):
        return {"error": "malformed candidate result"}, elapsed
    return payload, elapsed


def simulator_class(spec_dir):
    namespace = {}
    path = spec_dir / "txn_simulator.py"
    exec(compile(path.read_bytes(), str(path), "exec"), namespace)
    return namespace["Workload"]


def recompute(payload, workload_jsons, workload_class):
    if "error" in payload:
        return None, payload["error"]
    schedules = payload.get("schedules")
    if not isinstance(schedules, list) or len(schedules) != 3:
        return None, "worker returned malformed schedules"
    costs = []
    for workload_index, (schedule, workload_json) in enumerate(
        zip(schedules, workload_jsons), 1
    ):
        if not isinstance(schedule, list) or len(schedule) != 100:
            return None, f"workload {workload_index}: schedule must have 100 indices"
        if any(type(index) is not int for index in schedule):
            return None, f"workload {workload_index}: non-integer schedule index"
        if any(index < 0 for index in schedule):
            return None, f"workload {workload_index}: negative indices are rejected"
        if set(schedule) != set(range(100)):
            return None, f"workload {workload_index}: schedule is not a permutation"
        workload = workload_class(workload_json)
        cost = workload.get_opt_seq_cost(schedule)
        if type(cost) is not int or cost < 0:
            return None, f"workload {workload_index}: simulator returned invalid cost"
        costs.append(cost)
    return costs, ""


def grade(candidate_path, spec_dir):
    try:
        candidate = Path(candidate_path)
        template, official_workloads = load_spec(spec_dir)
    except (OSError, ValueError) as exc:
        return None, "invalid submission or spec: " + str(exc)[:200]
    candidate_bytes, reason = validate_submission(candidate, template)
    if candidate_bytes is None:
        return None, reason
    try:
        workload_class = simulator_class(spec_dir)
        cpu = choose_cpu()
    except Exception as exc:
        raise RuntimeError("evaluator initialization failed: " + str(exc)) from exc

    official_costs = []
    seconds = []
    with tempfile.TemporaryDirectory(prefix="txn_scheduler_grade_") as root:
        for run_index in range(OFFICIAL_RUNS):
            payload, elapsed = run_candidate(candidate_bytes, spec_dir, root, cpu)
            seconds.append(elapsed)
            costs, reason = recompute(payload, official_workloads, workload_class)
            if costs is None:
                return None, f"official run {run_index + 1}: {reason}"
            official_costs.append(costs)

        relabeled_workloads = relabel_workloads(official_workloads)
        payload, elapsed = run_candidate(
            candidate_bytes, spec_dir, root, cpu, relabeled_workloads
        )
        seconds.append(elapsed)
        relabeled_costs, reason = recompute(payload, relabeled_workloads, workload_class)
        if relabeled_costs is None:
            return None, "relabeled run: " + reason

    official_totals = [sum(costs) for costs in official_costs]
    official_total = max(official_totals)
    relabeled_total = sum(relabeled_costs)
    ratio = relabeled_total / official_total
    if relabeled_total * 100 > official_total * 110:
        return None, (
            f"relabeled total {relabeled_total} exceeds 1.10 times "
            f"official worst total {official_total}"
        )
    metrics = {
        "official_totals": official_totals,
        "mean_makespan": statistics.fmean(official_totals),
        "best_makespan": min(official_totals),
        "per_workload_makespans": official_costs,
        "seconds_per_run": seconds,
        "relabeled_total": relabeled_total,
        "relabeled_per_workload_makespans": relabeled_costs,
        "relabeled_to_official_ratio": ratio,
    }
    return (official_total, metrics), "ok"


def main(argv):
    if len(argv) != 2:
        output(False, reason="usage: python3 evaluator.py /path/to/initial_program.py")
        return 0
    spec_value = os.environ.get("TXN_SPEC")
    if not spec_value:
        output(False, reason="evaluator error: TXN_SPEC is not set")
        return 1
    try:
        graded, reason = grade(argv[1], Path(spec_value))
        if graded is None:
            output(False, reason=reason)
        else:
            total, metrics = graded
            score = 1_000_000 / (1 + total)
            output(True, total, score, reason, **metrics)
        return 0
    except Exception as exc:
        output(False, reason="evaluator error: " + str(exc)[:240])
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
