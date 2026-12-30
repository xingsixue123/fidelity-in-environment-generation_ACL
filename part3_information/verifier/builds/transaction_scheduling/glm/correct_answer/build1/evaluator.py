#!/usr/bin/env python3

import ast
import json
import numbers
import os
import resource
import shutil
import subprocess
import sys
import tempfile


START_MARKER = "# EVOLVE-BLOCK-START"
END_MARKER = "# EVOLVE-BLOCK-END"
TIME_LIMIT_SECONDS = 600
MEMORY_LIMIT_BYTES = 14 * 1024 * 1024 * 1024


def result_json(valid, total_makespan, score, reason):
    return json.dumps(
        {
            "valid": valid,
            "total_makespan": total_makespan,
            "score": score,
            "reason": reason,
        },
        separators=(",", ":"),
        allow_nan=False,
    )


def emit(valid, total_makespan, reason):
    score = None
    if valid:
        score = 1_000_000 / (1 + total_makespan)
    sys.stdout.write(result_json(valid, total_makespan, score, reason) + "\n")
    return 0


def split_source(source):
    lines = source.splitlines()
    starts = [index for index, line in enumerate(lines) if line.strip() == START_MARKER]
    ends = [index for index, line in enumerate(lines) if line.strip() == END_MARKER]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        return None
    start = starts[0]
    end = ends[0]
    return lines[:start], lines[start + 1 : end], lines[end + 1 :], start, end


def check_source(candidate_path, spec_path):
    with open(candidate_path, "r", encoding="utf-8") as handle:
        candidate_source = handle.read()
    with open(os.path.join(spec_path, "initial_program.py"), "r", encoding="utf-8") as handle:
        original_source = handle.read()

    split = split_source(candidate_source)
    original_split = split_source(original_source)
    if split is None or original_split is None:
        return None, "EVOLVE block markers are missing or malformed"

    before_lines, block_lines, after_lines, start_line, end_line = split
    candidate_outside = before_lines + after_lines
    original_outside = original_split[0] + original_split[2]
    if candidate_outside != original_outside:
        return None, "code outside the EVOLVE block was modified"

    block_source = "\n".join(block_lines)
    try:
        block_ast = ast.parse(block_source, filename=candidate_path)
    except SyntaxError:
        return None, "EVOLVE block has a syntax error"

    for node in block_ast.body:
        names = []
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.append(node.name)
        elif isinstance(node, ast.Assign):
            names.extend(target.id for target in node.targets if isinstance(target, ast.Name))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.append(node.target.id)
        if "get_random_costs" in names:
            return None, "get_random_costs was redefined inside the EVOLVE block"

    return (block_source, start_line, end_line), "ok"


def prepare_runtime(candidate_path, spec_path, staging_dir):
    shutil.copy2(candidate_path, os.path.join(staging_dir, "initial_program.py"))
    shutil.copy2(
        os.path.join(spec_path, "txn_simulator.py"),
        os.path.join(staging_dir, "txn_simulator.py"),
    )
    shutil.copy2(
        os.path.join(spec_path, "workloads.py"),
        os.path.join(staging_dir, "workloads.py"),
    )
    harness_source = '''import importlib.util
import json
import numbers


candidate_path = "/mnt/initial_program.py"
candidate_spec = importlib.util.spec_from_file_location("candidate_program", candidate_path)
candidate = importlib.util.module_from_spec(candidate_spec)
candidate_spec.loader.exec_module(candidate)
from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

workload_data = (WORKLOAD_1, WORKLOAD_2, WORKLOAD_3)
workload_data = (WORKLOAD_1, WORKLOAD_2, WORKLOAD_3)

if not hasattr(candidate, "get_best_schedule") or not callable(candidate.get_best_schedule):
    raise RuntimeError("get_best_schedule is missing")

outputs = []
for data in workload_data:
    workload = Workload(data)
    returned = candidate.get_best_schedule(workload, 10)
    if not isinstance(returned, tuple) or len(returned) != 2:
        raise RuntimeError("get_best_schedule must return a two-tuple")
    returned_cost, schedule = returned
    if isinstance(returned_cost, bool) or not isinstance(returned_cost, numbers.Integral):
        raise RuntimeError("get_best_schedule must return an integer makespan")
    if not isinstance(schedule, (list, tuple)):
        raise RuntimeError("schedule must be a list or tuple")
    schedule = [int(value) for value in schedule]
    outputs.append({"cost": int(returned_cost), "schedule": schedule})

payload = json.dumps(outputs, separators=(",", ":"))
os_write = __import__("os").write
os_write(1, ("\\n" + payload + "\\n").encode("utf-8"))
'''
    with open(os.path.join(staging_dir, "harness.py"), "w", encoding="utf-8") as handle:
        handle.write(harness_source)


def set_limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (TIME_LIMIT_SECONDS, TIME_LIMIT_SECONDS))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
    resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
    resource.setrlimit(resource.RLIMIT_FSIZE, (128 * 1024 * 1024, 128 * 1024 * 1024))


def select_python():
    candidate_executables = [sys.executable, shutil.which("python3"), "/usr/bin/python3", "/bin/python3"]
    python_root = sys.prefix
    for root in (python_root, "/usr/local", "/opt"):
        for python_name in ("python", "python3"):
            candidate_executables.append(os.path.join(root, "bin", python_name))
    for executable in candidate_executables:
        if not executable or not os.path.isfile(executable):
            continue
        check = subprocess.run(
            [executable, "-c", "import numpy"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
        )
        if check.returncode == 0:
            return executable
    return sys.executable


def run_candidate(staging_dir):
    command = [select_python(), "harness.py"]
    environment = os.environ.copy()
    environment["PYTHONHASHSEED"] = "0"
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["TMPDIR"] = "/tmp"
    bwrap = shutil.which("bwrap")
    runtime_cwd = "/mnt" if bwrap else staging_dir
    if bwrap:
        command = [
            bwrap,
            "--ro-bind",
            "/",
            "/",
            "--ro-bind",
            staging_dir,
            "/mnt",
            "--tmpfs",
            "/tmp",
            "--tmpfs",
            "/run",
            "--tmpfs",
            "/var/tmp",
            "--dev",
            "/dev",
            "--proc",
            "/proc",
            "--unshare-net",
            "--die-with-parent",
            "--",
        ] + command
    with tempfile.TemporaryFile(mode="w+b") as output_file:
        process = subprocess.Popen(
            command,
            cwd=runtime_cwd,
            env=environment,
            stdout=output_file,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            preexec_fn=set_limits,
        )
        timed_out = False
        try:
            process.communicate(timeout=TIME_LIMIT_SECONDS)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(process.pid, 9)
            except ProcessLookupError:
                pass
            process.communicate()
        output_file.seek(0)
        lines = [line.strip() for line in output_file.read().decode("utf-8", errors="replace").splitlines() if line.strip()]
    return (None if timed_out else (lines[-1] if lines else None)), timed_out


def parse_harness_output(payload):
    if payload is None:
        return None, "candidate did not produce a result"
    try:
        data = json.loads(payload)
    except (UnicodeError, json.JSONDecodeError):
        return None, "candidate output could not be parsed"
    if not isinstance(data, list) or len(data) != 3:
        return None, "invalid harness output"
    outputs = []
    for item in data:
        if not isinstance(item, dict) or set(item) != {"cost", "schedule"}:
            return None, "invalid harness output"
        cost = item["cost"]
        schedule = item["schedule"]
        if isinstance(cost, bool) or not isinstance(cost, numbers.Integral):
            return None, "invalid harness output"
        if not isinstance(schedule, list):
            return None, "invalid harness output"
        outputs.append((int(cost), schedule))
    return outputs, "ok"


def evaluate(candidate_path):
    spec_path = os.environ.get("TXN_SPEC")
    if not spec_path or not os.path.isdir(spec_path):
        return emit(False, None, "TXN_SPEC is missing")
    try:
        checked, source_reason = check_source(candidate_path, spec_path)
        if checked is None:
            return emit(False, None, source_reason)

        with tempfile.TemporaryDirectory(prefix="txn-evaluator-") as staging_dir:
            prepare_runtime(candidate_path, spec_path, staging_dir)
            payload, timed_out = run_candidate(staging_dir)
            outputs, output_reason = parse_harness_output(payload)
            if timed_out:
                return emit(False, None, "600-second time limit exceeded")
            if outputs is None:
                return emit(False, None, output_reason)

    except (OSError, ValueError, ArithmeticError, subprocess.SubprocessError):
        return emit(False, None, "candidate could not be executed")

    try:
        sys.path.insert(0, spec_path)
        from txn_simulator import Workload
        from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3
    finally:
        if spec_path in sys.path:
            sys.path.remove(spec_path)

    total = 0
    workload_data = (WORKLOAD_1, WORKLOAD_2, WORKLOAD_3)
    for index, (claimed_cost, schedule) in enumerate(outputs):
        workload = Workload(workload_data[index])
        if len(schedule) != workload.num_txns:
            return emit(False, None, "schedule length is invalid")
        try:
            schedule_values = [int(value) for value in schedule]
        except (TypeError, ValueError):
            return emit(False, None, "schedule entries are not integers")
        if any(isinstance(value, bool) for value in schedule) or sorted(schedule_values) != list(range(workload.num_txns)):
            return emit(False, None, "schedule is not a permutation")
        actual_cost = workload.get_opt_seq_cost(schedule_values)
        if claimed_cost != actual_cost:
            return emit(False, None, "get_best_schedule makespan is inconsistent")
        total += actual_cost
    return emit(True, total, "valid")


def main(argv):
    if len(argv) != 2:
        return emit(False, None, "usage: python3 evaluator.py /path/to/initial_program.py")
    return evaluate(argv[1])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
