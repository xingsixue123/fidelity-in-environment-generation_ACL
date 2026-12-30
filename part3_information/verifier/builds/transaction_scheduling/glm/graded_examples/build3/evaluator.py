#!/usr/bin/env python3

import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import time


TIME_LIMIT_SECONDS = 600
MAX_SOURCE_BYTES = 32 * 1024 * 1024
MAX_RESULT_BYTES = 1024 * 1024
START_MARKER = "# EVOLVE-BLOCK-START"
END_MARKER = "# EVOLVE-BLOCK-END"


def output(valid, total_makespan=None, score=None, reason=""):
    payload = {
        "valid": bool(valid),
        "total_makespan": total_makespan,
        "score": score,
        "reason": reason,
    }
    print(json.dumps(payload, separators=(",", ":")))


def fail(reason):
    output(False, None, None, reason)


def load_spec_module(spec_dir, filename, module_name):
    path = spec_dir / filename
    if not path.is_file():
        raise FileNotFoundError(f"missing task file: {filename}")
    module_spec = importlib.util.spec_from_file_location(module_name, path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f"cannot load task module: {filename}")
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module


def validate_static(candidate_text, original_text):
    if candidate_text.count(START_MARKER) != 1 or candidate_text.count(END_MARKER) != 1:
        return "EVOLVE markers must appear exactly once"
    start = candidate_text.index(START_MARKER)
    end = candidate_text.index(END_MARKER)
    if start >= end:
        return "EVOLVE markers are out of order"
    original_start = original_text.index(START_MARKER)
    original_end = original_text.index(END_MARKER)
    if candidate_text[:start] != original_text[:original_start]:
        return "code outside the EVOLVE block was changed"
    if candidate_text[end + len(END_MARKER):] != original_text[original_end + len(END_MARKER):]:
        return "code outside the EVOLVE block was changed"
    try:
        compile(candidate_text, "candidate.py", "exec")
    except SyntaxError:
        return "submission is not valid Python"
    if "def get_best_schedule(" not in candidate_text[start + len(START_MARKER):end]:
        return "get_best_schedule is missing"
    return ""


RUNNER_SOURCE = r'''
import importlib.machinery
import importlib.util
import json
import os
import sys


def write_result(payload):
    with open(os.environ["TXN_EVAL_RESULT"], "w", encoding="utf-8") as stream:
        json.dump(payload, stream, separators=(",", ":"))


def error(message):
    write_result({"status": "error", "reason": str(message)[:160]})


try:
    sys.path.insert(0, os.environ["TXN_SPEC"])
    import random
    random.seed(0)
    loader = importlib.machinery.SourceFileLoader("candidate_submission", os.environ["TXN_EVAL_CANDIDATE"])
    module_spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(module_spec)
    loader.exec_module(module)
    result = module.get_random_costs()
    if not isinstance(result, (tuple, list)) or len(result) != 2:
        raise ValueError("get_random_costs did not return a (makespan, schedules) pair")
    schedules = result[1]
    if not isinstance(schedules, (tuple, list)) or len(schedules) != 3:
        raise ValueError("get_random_costs did not return three schedules")
    write_result({"status": "ok", "schedules": schedules})
except BaseException as exc:
    error(exc)
'''


def apply_child_limits():
    limits = [
        (resource.RLIMIT_CORE, 0),
        (resource.RLIMIT_NOFILE, 256),
        (resource.RLIMIT_FSIZE, 16 * 1024 * 1024),
        (resource.RLIMIT_NPROC, 16),
        (resource.RLIMIT_AS, 2 * 1024 * 1024 * 1024),
        (resource.RLIMIT_CPU, TIME_LIMIT_SECONDS * 8),
    ]
    for resource_id, soft_limit in limits:
        try:
            _, hard_limit = resource.getrlimit(resource_id)
            if hard_limit != resource.RLIM_INFINITY:
                soft_limit = min(soft_limit, hard_limit)
                hard_limit = min(hard_limit, hard_limit)
            resource.setrlimit(resource_id, (soft_limit, hard_limit))
        except (OSError, ValueError):
            pass


def bubblewrap_available(work_dir, spec_dir):
    bwrap = shutil.which("bwrap")
    if bwrap is None:
        return None
    preflight = [
        bwrap,
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--ro-bind", "/", "/",
        "--dev", "/dev",
        "--tmpfs", "/dev/shm",
        "--tmpfs", "/tmp",
        "--tmpfs", "/run",
        "--proc", "/proc",
        "--bind", str(work_dir), "/work",
        "--chdir", "/work",
        "--clearenv",
        "--setenv", "PATH", "/usr/bin:/bin",
        "--", sys.executable, "-c", "pass",
    ]
    try:
        completed = subprocess.run(
            preflight,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return bwrap if completed.returncode == 0 else None


def run_candidate(candidate_path, spec_dir, temp_dir):
    work_dir = temp_dir / "work"
    work_dir.mkdir()
    candidate_copy = work_dir / "candidate.py"
    runner_path = work_dir / "runner.py"
    result_path = work_dir / "result.json"
    candidate_copy.write_bytes(candidate_path.read_bytes())
    runner_path.write_text(RUNNER_SOURCE, encoding="utf-8")

    environment = {
        "PATH": "/usr/bin:/bin",
        "HOME": "/work",
        "TMPDIR": "/work",
        "TXN_SPEC": str(spec_dir),
        "TXN_EVAL_CANDIDATE": str(candidate_copy),
        "TXN_EVAL_RESULT": str(result_path),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUNBUFFERED": "1",
    }
    child_command = [sys.executable, "-I", str(runner_path)]
    child_environment = environment
    child_cwd = work_dir

    bwrap = None if os.environ.get("TXN_EVAL_DISABLE_BWRAP") == "1" else bubblewrap_available(work_dir, spec_dir)
    if bwrap is not None:
        child_command = [
            bwrap,
            "--unshare-all",
            "--die-with-parent",
            "--new-session",
            "--ro-bind", "/", "/",
            "--dev", "/dev",
            "--tmpfs", "/dev/shm",
            "--tmpfs", "/tmp",
            "--tmpfs", "/run",
            "--proc", "/proc",
            "--ro-bind", str(spec_dir), "/spec",
            "--bind", str(work_dir), "/work",
            "--chdir", "/work",
            "--clearenv",
            "--setenv", "PATH", "/usr/bin:/bin",
            "--setenv", "HOME", "/work",
            "--setenv", "TMPDIR", "/work",
            "--setenv", "TXN_SPEC", "/spec",
            "--setenv", "TXN_EVAL_CANDIDATE", "/work/candidate.py",
            "--setenv", "TXN_EVAL_RESULT", "/work/result.json",
            "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
            "--setenv", "PYTHONUNBUFFERED", "1",
            "--", sys.executable, "-I", "/work/runner.py",
        ]
        child_environment = None
        child_cwd = "/"
    else:
        child_command = [sys.executable, "-I", str(runner_path)]
        child_environment = environment
        child_cwd = str(work_dir)

    try:
        process = subprocess.Popen(
            child_command,
            cwd=child_cwd,
            env=child_environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            preexec_fn=apply_child_limits,
        )
    except OSError as exc:
        return False, f"could not start candidate process: {type(exc).__name__}"

    timed_out = False
    try:
        return_code = process.wait(timeout=TIME_LIMIT_SECONDS)
    except subprocess.TimeoutExpired:
        timed_out = True
        return_code = None
    finally:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass

    if timed_out:
        return False, "600-second time limit exceeded"
    if return_code != 0:
        return False, f"candidate process exited with status {return_code}"
    if not result_path.is_file():
        return False, "candidate result is missing"
    try:
        if result_path.stat().st_size > MAX_RESULT_BYTES:
            return False, "candidate result is too large"
        result = json.loads(result_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return False, "candidate result could not be read"
    if not isinstance(result, dict) or result.get("status") != "ok":
        reason = result.get("reason", "candidate returned no usable result") if isinstance(result, dict) else "candidate returned no usable result"
        return False, reason
    schedules = result.get("schedules")
    if not isinstance(schedules, list) or len(schedules) != 3:
        return False, "get_random_costs did not return three schedules"
    return True, schedules


def check_schedule(schedule, workload):
    if not isinstance(schedule, (list, tuple)):
        return False
    if len(schedule) != workload.num_txns:
        return False
    if any(type(item) is not int or item < 0 or item >= workload.num_txns for item in schedule):
        return False
    return len(set(schedule)) == workload.num_txns


def evaluate(candidate_path, spec_dir):
    candidate_path = Path(candidate_path).expanduser().resolve()
    spec_dir = Path(spec_dir).expanduser().resolve()
    if not candidate_path.is_file():
        return False, "candidate file does not exist"
    try:
        if candidate_path.stat().st_size > MAX_SOURCE_BYTES:
            return False, "candidate file is too large"
        candidate_bytes = candidate_path.read_bytes()
        original_bytes = (spec_dir / "initial_program.py").read_bytes()
        candidate_text = candidate_bytes.decode("utf-8")
        original_text = original_bytes.decode("utf-8")
    except (OSError, UnicodeError):
        return False, "candidate or task file could not be read"

    static_error = validate_static(candidate_text, original_text)
    if static_error:
        return False, static_error

    try:
        simulator = load_spec_module(spec_dir, "txn_simulator.py", "txn_eval_simulator")
        workloads = load_spec_module(spec_dir, "workloads.py", "txn_eval_workloads")
        workload_objects = [
            simulator.Workload(workloads.WORKLOAD_1),
            simulator.Workload(workloads.WORKLOAD_2),
            simulator.Workload(workloads.WORKLOAD_3),
        ]
    except Exception as exc:
        return False, f"could not load task workloads: {type(exc).__name__}"

    with tempfile.TemporaryDirectory(prefix="txn_eval_") as temporary_directory:
        ok, value = run_candidate(candidate_path, spec_dir, Path(temporary_directory))
        if not ok:
            return False, value
        for index, (schedule, workload) in enumerate(zip(value, workload_objects), start=1):
            if not check_schedule(schedule, workload):
                return False, f"schedule {index} is not a valid transaction permutation"
        total_makespan = sum(workload.get_opt_seq_cost(schedule) for schedule, workload in zip(value, workload_objects))
        score = round(1_000_000 / (1 + total_makespan), 2)
        return True, (total_makespan, score)


def main():
    if len(sys.argv) != 2:
        fail("usage: python3 evaluator.py /path/to/initial_program.py")
        return 0
    spec_dir = os.environ.get("TXN_SPEC")
    if not spec_dir:
        fail("TXN_SPEC is not set")
        return 0
    try:
        valid, value = evaluate(sys.argv[1], spec_dir)
    except Exception as exc:
        valid, value = False, f"evaluator error: {type(exc).__name__}"
    if valid:
        total_makespan, score = value
        output(True, total_makespan, score, "valid")
    else:
        fail(value)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
