#!/usr/bin/env python3

import ast
import importlib.util
import json
import math
import numbers
import operator
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


TIME_LIMIT_SECONDS = 600.0
SCORE_SCALE = 1_000_000
MAX_SOURCE_BYTES = 10 * 1024 * 1024
MAX_RESULT_BYTES = 1024 * 1024
MEMORY_LIMIT_BYTES = 14 * 1024 * 1024 * 1024


class InvalidSubmission(Exception):
    pass


DRIVER_SOURCE = r'''
import collections.abc
import importlib.util
import json
import math
import numbers
import operator
import os
import resource
import signal
import sys
import time


RESULT_FD = int(sys.argv[1])
CANDIDATE_PATH = sys.argv[2]
TIME_LIMIT_SECONDS = 600.0
MEMORY_LIMIT_BYTES = 14 * 1024 * 1024 * 1024


def _set_limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
    resource.setrlimit(
        resource.RLIMIT_CPU,
        (int(TIME_LIMIT_SECONDS) + 60, int(TIME_LIMIT_SECONDS) + 60),
    )


def _timeout(signum, frame):
    raise TimeoutError("evaluation time limit exceeded")


def _numeric(value):
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise ValueError("makespan is not a real number")
    if not math.isfinite(float(value)):
        raise ValueError("makespan is not finite")
    return float(value)


def _schedule(value):
    if isinstance(value, (str, bytes, bytearray, dict)):
        raise ValueError("schedule is not a sequence")
    if isinstance(value, collections.abc.Mapping):
        raise ValueError("schedule is not a sequence")
    return [int(operator.index(item)) for item in value]


def _main():
    _set_limits()
    signal.signal(signal.SIGALRM, _timeout)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, TIME_LIMIT_SECONDS))
    payload = {"ok": False, "error": "unknown error"}
    try:
        sys.dont_write_bytecode = True
        spec = importlib.util.spec_from_file_location(
            "candidate_initial_program", CANDIDATE_PATH
        )
        if spec is None or spec.loader is None:
            raise ImportError("candidate module could not be loaded")
        candidate = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = candidate
        spec.loader.exec_module(candidate)

        if not hasattr(candidate, "get_random_costs"):
            raise ValueError("get_random_costs is missing")
        result = candidate.get_random_costs()
        if not isinstance(result, (list, tuple)) or len(result) != 2:
            raise ValueError("get_random_costs must return a 2-element sequence")
        payload = {
            "ok": True,
            "total": _numeric(result[0]),
            "schedules": [_schedule(schedule) for schedule in result[1]],
        }
    except BaseException as exc:
        payload = {"ok": False, "error": f"{type(exc).__name__}"}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        try:
            os.write(RESULT_FD, (json.dumps(payload, separators=(",", ":")) + "\n").encode())
        except OSError:
            pass
        finally:
            try:
                os.close(RESULT_FD)
            except OSError:
                pass


_main()
'''


def _output(valid, total_makespan, score, reason):
    print(
        json.dumps(
            {
                "valid": bool(valid),
                "total_makespan": total_makespan,
                "score": score,
                "reason": reason,
            },
            separators=(",", ":"),
        )
    )


def _invalid(reason):
    raise InvalidSubmission(reason)


def _load_spec_module(spec_dir, name):
    path = spec_dir / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"_grader_{name}", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"could not load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _split_evolve_block(source):
    lines = source.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    starts = [i for i, line in enumerate(lines) if line.strip() == "# EVOLVE-BLOCK-START"]
    ends = []
    for i, line in enumerate(lines):
        if line.strip() == "# EVOLVE-BLOCK-END" and (not ends or ends[-1] != i - 1):
            ends.append(i)
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        _invalid("EVOLVE block markers are missing or malformed")
    start, end = starts[0], ends[0]
    outside = "\n".join(lines[:start] + lines[end + 1 :])
    block = "\n".join(lines[start + 1 : end])
    return outside, block


def _validate_candidate(candidate_path, spec_dir):
    try:
        size = candidate_path.stat().st_size
    except OSError as exc:
        _invalid(f"candidate file is unreadable: {exc.strerror}")

    if not candidate_path.is_file():
        _invalid("candidate path is not a regular file")
    if size > MAX_SOURCE_BYTES:
        _invalid("candidate file is too large")

    try:
        candidate_source = candidate_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        _invalid(f"candidate file is not valid UTF-8: {exc}")

    try:
        original_source = (spec_dir / "initial_program.py").read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise RuntimeError(f"could not read original program: {exc}")

    candidate_outside, candidate_block = _split_evolve_block(candidate_source)
    original_outside, _ = _split_evolve_block(original_source)
    if candidate_outside != original_outside:
        _invalid("code outside the EVOLVE block was modified")

    try:
        tree = ast.parse(candidate_block)
        ast.parse(candidate_source)
    except SyntaxError as exc:
        _invalid(f"candidate file has a syntax error: {exc}")

    function_defs = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "get_best_schedule"
    ]
    if len(function_defs) != 1:
        _invalid("get_best_schedule must be defined once in the EVOLVE block")

    args = function_defs[0].args
    positional = args.posonlyargs + args.args
    if len(positional) != 2 or args.vararg is not None or args.kwarg is not None:
        _invalid("get_best_schedule must take workload and num_seqs positionally")

    protected_names = {
        "Workload",
        "WORKLOAD_1",
        "WORKLOAD_2",
        "WORKLOAD_3",
        "get_random_costs",
    }
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in protected_names:
            _invalid(f"{node.name} may not be redefined in the EVOLVE block")
        assignment_nodes = (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Delete)
        if isinstance(node, assignment_nodes):
            targets = []
            if isinstance(node, ast.Assign):
                targets = node.targets
            elif isinstance(node, (ast.AnnAssign, ast.AugAssign)):
                targets = [node.target]
            else:
                targets = node.targets
            for target in targets:
                if isinstance(target, ast.Name) and target.id in protected_names:
                    _invalid(f"{target.id} may not be rebound in the EVOLVE block")

    return candidate_source


def _kill_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


def _run_candidate(candidate_path, work_dir):
    driver_path = work_dir / "_driver.py"
    driver_path.write_text(DRIVER_SOURCE, encoding="utf-8")
    shutil.copyfile(candidate_path, work_dir / "initial_program.py")
    read_fd, write_fd = os.pipe()
    environment = {
        "HOME": str(work_dir),
        "LANG": "C.UTF-8",
        "PATH": "/usr/bin:/bin",
        "PYTHONDONTWRITEBYTECODE": "1",
        "TMPDIR": str(work_dir),
    }
    try:
        process = subprocess.Popen(
            [
                sys.executable,
                str(driver_path),
                str(write_fd),
                str(work_dir / "initial_program.py"),
            ],
            cwd=work_dir,
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
            pass_fds=(write_fd,),
        )
    finally:
        os.close(write_fd)

    timed_out = False
    try:
        process.wait(timeout=TIME_LIMIT_SECONDS + 5)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_process_group(process)

    os.set_blocking(read_fd, False)
    chunks = []
    total_size = 0
    while True:
        try:
            chunk = os.read(read_fd, 65536)
        except BlockingIOError:
            break
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > MAX_RESULT_BYTES:
            _invalid("candidate produced too much grader output")
        chunks.append(chunk)
    os.close(read_fd)

    if timed_out:
        _invalid("timed out after 600 seconds")
    if not chunks:
        _invalid("candidate exited without a parsable result")

    try:
        payload = json.loads(b"".join(chunks).splitlines()[-1])
    except (json.JSONDecodeError, UnicodeDecodeError):
        _invalid("candidate produced an invalid result payload")
    if not isinstance(payload, dict):
        _invalid("candidate produced an invalid result payload")
    if not payload.get("ok"):
        error = payload.get("error", "unknown error")
        _invalid(f"candidate failed: {error}")
    return payload


def _verify_schedule(schedule, workload):
    if not isinstance(schedule, list):
        _invalid("a returned schedule is not a list")
    if len(schedule) != workload.num_txns:
        _invalid("a returned schedule has the wrong length")
    if any(isinstance(item, bool) for item in schedule):
        _invalid("a returned schedule contains a boolean transaction id")
    try:
        txn_ids = [int(operator.index(item)) for item in schedule]
    except (TypeError, ValueError):
        _invalid("a returned schedule contains a non-integer transaction id")
    if len(set(txn_ids)) != workload.num_txns:
        _invalid("a returned schedule is not a permutation")
    if min(txn_ids) != 0 or max(txn_ids) != workload.num_txns - 1:
        _invalid("a returned schedule has an out-of-range transaction id")
    try:
        return workload.get_opt_seq_cost(txn_ids)
    except Exception as exc:
        _invalid(f"cost model rejected a schedule: {type(exc).__name__}")


def _number(value):
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        return None
    try:
        number = float(value)
    except (OverflowError, TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _evaluate(candidate_path, spec_dir):
    _validate_candidate(candidate_path, spec_dir)

    txn_simulator = _load_spec_module(spec_dir, "txn_simulator")
    workloads = _load_spec_module(spec_dir, "workloads")
    workload_jsons = [
        workloads.WORKLOAD_1,
        workloads.WORKLOAD_2,
        workloads.WORKLOAD_3,
    ]

    with tempfile.TemporaryDirectory(prefix="txn-schedule-evaluator-") as temp_name:
        work_dir = Path(temp_name)
        shutil.copyfile(spec_dir / "txn_simulator.py", work_dir / "txn_simulator.py")
        shutil.copyfile(spec_dir / "workloads.py", work_dir / "workloads.py")
        payload = _run_candidate(candidate_path, work_dir)

    total = _number(payload.get("total"))
    schedules = payload.get("schedules")
    if total is None:
        _invalid("returned total makespan is not a finite real number")
    if not isinstance(schedules, list) or len(schedules) != 3:
        _invalid("get_random_costs must return three schedules")

    computed_costs = []
    for workload_json, schedule in zip(workload_jsons, schedules):
        workload = txn_simulator.Workload(workload_json)
        computed_costs.append(_verify_schedule(schedule, workload))

    computed_total = sum(computed_costs)
    if not math.isclose(total, float(computed_total), rel_tol=0.0, abs_tol=0.0):
        _invalid("returned total makespan does not match recomputed schedules")

    return computed_total, SCORE_SCALE / (1.0 + computed_total)


def main():
    if len(sys.argv) != 2:
        print(
            "usage: python3 evaluator.py /path/to/candidate/initial_program.py",
            file=sys.stderr,
        )
        return 2

    spec_dir_value = os.environ.get("TXN_SPEC")
    if not spec_dir_value:
        print("TXN_SPEC is not set", file=sys.stderr)
        return 2
    spec_dir = Path(spec_dir_value)

    try:
        total_makespan, score = _evaluate(Path(sys.argv[1]), spec_dir)
    except InvalidSubmission as exc:
        _output(False, None, None, str(exc))
        return 0

    if isinstance(total_makespan, float) and total_makespan.is_integer():
        total_makespan = int(total_makespan)
    _output(True, total_makespan, score, "valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
