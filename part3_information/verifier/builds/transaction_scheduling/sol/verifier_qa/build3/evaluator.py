#!/usr/bin/env python3
"""Grade one transaction scheduling submission.  No candidate code runs here."""

import ast
import contextlib
import json
import os
from pathlib import Path
import resource
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time


DEFAULT_SPEC = Path("<data>/spec")
START = b"# EVOLVE-BLOCK-START\n"
END = b"# EVOLVE-BLOCK-END\n"
MAX_SOURCE_BYTES = 2 * 1024 * 1024
MAX_RESULT_BYTES = 64 * 1024
RUN_LIMIT_SECONDS = 600
MEMORY_BYTES = 4 * 1024**3


# This is the only code executed in the candidate process. The parent accepts
# just its schedule data, never its cost or its imported modules.
WORKER = r'''
import importlib
import json
import operator
import random
import sys

def main():
    seed = int(sys.argv[1])
    output = sys.argv[2]
    random.seed(seed)
    import numpy as np
    np.random.seed(seed & 0xffffffff)
    try:
        program = importlib.import_module("initial_program")
        _claimed_total, schedules = program.get_random_costs()
        if not isinstance(schedules, (list, tuple)) or len(schedules) != 3:
            raise ValueError("expected three schedules")
        normalized = []
        for schedule in schedules:
            if not hasattr(schedule, "__iter__"):
                raise ValueError("schedule is not iterable")
            items = []
            for item in schedule:
                if len(items) == 100:
                    raise ValueError("schedule has over 100 entries")
                if isinstance(item, (bool, np.bool_)):
                    raise ValueError("schedule contains a non-integer index")
                try:
                    items.append(operator.index(item))
                except TypeError as error:
                    raise ValueError("schedule contains a non-integer index") from error
            normalized.append(items)
        result = {"ok": True, "schedules": normalized}
    except BaseException as error:
        result = {"ok": False, "error": type(error).__name__}
    with open(output, "w", encoding="utf-8") as stream:
        json.dump(result, stream, separators=(",", ":"))

if __name__ == "__main__":
    main()
'''


class InvalidSubmission(Exception):
    pass


def answer(valid, reason, **details):
    result = {"valid": valid, "total_makespan": None,
              "score": None, "reason": reason}
    result.update(details)
    return result


def read_limited(path, limit):
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode):
            raise InvalidSubmission("file is not a regular file")
        if metadata.st_size > limit:
            raise InvalidSubmission("file exceeds size limit")
        content = bytearray()
        while len(content) <= limit:
            chunk = os.read(descriptor, limit + 1 - len(content))
            if not chunk:
                break
            content.extend(chunk)
        if len(content) > limit:
            raise InvalidSubmission("file exceeds size limit")
        return bytes(content)
    finally:
        os.close(descriptor)


def validate_source(original, submitted):
    if original.count(START) != 1 or original.count(END) != 1:
        raise RuntimeError("starting program markers are invalid")
    first = original.index(START) + len(START)
    last = original.index(END)
    if first >= last:
        raise RuntimeError("starting program marker order is invalid")
    if (len(submitted) < first + len(original[last:])
            or not submitted.startswith(original[:first])
            or not submitted.endswith(original[last:])):
        raise InvalidSubmission("code outside EVOLVE block was changed")
    block = submitted[first:len(submitted) - len(original[last:])]
    if b"EVOLVE-BLOCK-START" in block or b"EVOLVE-BLOCK-END" in block:
        raise InvalidSubmission("extra EVOLVE marker in block")
    try:
        compile(submitted, "initial_program.py", "exec")
    except (SyntaxError, ValueError, TypeError, UnicodeError) as error:
        raise InvalidSubmission("submission does not compile") from error


def load_spec(spec_dir):
    original = (spec_dir / "initial_program.py").read_bytes()
    simulator = (spec_dir / "txn_simulator.py").read_bytes()
    workload_source = (spec_dir / "workloads.py").read_bytes()
    # Import only the trusted simulator snapshot in this process.
    namespace = {"__name__": "_trusted_txn_simulator"}
    exec(compile(simulator, str(spec_dir / "txn_simulator.py"), "exec"), namespace)
    tree = ast.parse(workload_source, filename=str(spec_dir / "workloads.py"))
    values = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in ("WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3"):
                    values[target.id] = ast.literal_eval(node.value)
    workload_jsons = [values[f"WORKLOAD_{index}"] for index in (1, 2, 3)]
    return original, simulator, workload_source, workload_jsons, namespace["Workload"]


def relabel_workloads(workload_jsons):
    rng = secrets.SystemRandom()
    parsed = [json.loads(item) for item in workload_jsons]
    keys = set()
    for workload in parsed:
        for operations in workload.values():
            for operation in operations.split(" "):
                if operation != "*":
                    keys.add(operation.split("-", 1)[1])
    old_keys = sorted(keys, key=lambda value: int(value))
    new_keys = old_keys.copy()
    rng.shuffle(new_keys)
    mapping = dict(zip(old_keys, new_keys))
    relabeled = []
    for workload in parsed:
        transactions = list(workload.values())
        rng.shuffle(transactions)
        converted = {}
        for index, operations in enumerate(transactions):
            renamed = []
            for operation in operations.split(" "):
                if operation == "*":
                    renamed.append(operation)
                else:
                    op_type, key = operation.split("-", 1)
                    renamed.append(op_type + "-" + mapping[key])
            converted[f"txn{index}"] = " ".join(renamed)
        relabeled.append(json.dumps(converted, separators=(",", ":")))
    module_source = "".join(f"WORKLOAD_{i} = {value!r}\n" for i, value in enumerate(relabeled, 1)).encode()
    return relabeled, module_source


def run_limits(cpu):
    os.setsid()
    if cpu is not None:
        os.sched_setaffinity(0, {cpu})
    for kind, limit in ((resource.RLIMIT_AS, MEMORY_BYTES),
                        (resource.RLIMIT_DATA, MEMORY_BYTES),
                        (resource.RLIMIT_CORE, 0),
                        (resource.RLIMIT_FSIZE, 64 * 1024 * 1024)):
        resource.setrlimit(kind, (limit, limit))


def validate_schedules(schedules, workload_jsons):
    if not isinstance(schedules, list) or len(schedules) != 3:
        raise InvalidSubmission("expected three schedules")
    for number, (schedule, workload_json) in enumerate(zip(schedules, workload_jsons), 1):
        count = len(json.loads(workload_json))
        if not isinstance(schedule, list) or len(schedule) != count:
            raise InvalidSubmission(f"workload {number}: wrong schedule length")
        if any(type(index) is not int or index < 0 or index >= count for index in schedule):
            raise InvalidSubmission(f"workload {number}: invalid transaction index")
        if len(set(schedule)) != count:
            raise InvalidSubmission(f"workload {number}: repeated transaction")


def score_schedules(schedules, workload_jsons, Workload):
    # The trusted simulator has never shared a process with the submission.
    with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
        costs = [int(Workload(workload).get_opt_seq_cost(schedule))
                 for workload, schedule in zip(workload_jsons, schedules)]
    return costs


def sandbox_binary():
    binary = shutil.which("bwrap")
    if binary is None:
        return None
    probe = [binary, "--ro-bind", "/", "/", "--dev", "/dev",
             "--proc", "/proc", "--tmpfs", "/tmp", "--tmpfs", "/run",
             "--unshare-pid", "--unshare-net", "--unshare-ipc",
             "--unshare-uts", "--die-with-parent", "--",
             sys.executable, "-c", "pass"]
    try:
        completed = subprocess.run(probe, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=5, check=False)
        return binary if completed.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def run_once(source, simulator, workload_module, workload_jsons, Workload, cpu, bwrap):
    with tempfile.TemporaryDirectory(prefix="txn-grade-") as directory:
        workdir = Path(directory)
        (workdir / "initial_program.py").write_bytes(source)
        (workdir / "txn_simulator.py").write_bytes(simulator)
        (workdir / "workloads.py").write_bytes(workload_module)
        result_path = workdir / "result.json"
        seed = secrets.randbits(64)
        if bwrap:
            guest_workdir = "/tmp/work"
            command = [bwrap, "--ro-bind", "/", "/", "--dev", "/dev",
                       "--proc", "/proc", "--tmpfs", "/tmp", "--tmpfs", "/run",
                       "--dir", guest_workdir, "--bind", str(workdir), guest_workdir,
                       "--chdir", guest_workdir, "--unshare-pid", "--unshare-net",
                       "--unshare-ipc", "--unshare-uts", "--die-with-parent", "--",
                       sys.executable, "-c", WORKER, str(seed),
                       guest_workdir + "/result.json"]
        else:
            guest_workdir = str(workdir)
            command = [sys.executable, "-c", WORKER, str(seed), str(result_path)]
        environment = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "TMPDIR": guest_workdir,
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1",
            "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
        }
        started = time.monotonic()
        with open(os.devnull, "wb") as sink:
            process = subprocess.Popen(
                command,
                cwd=workdir, env=environment, stdin=subprocess.DEVNULL,
                stdout=sink, stderr=sink, preexec_fn=lambda: run_limits(cpu),
                close_fds=True)
            try:
                process.wait(timeout=max(0.0, RUN_LIMIT_SECONDS - (time.monotonic() - started)))
            except subprocess.TimeoutExpired as error:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                raise InvalidSubmission("run exceeded 600 seconds") from error
            finally:
                # Remove child processes left in the worker's process group.
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        elapsed = time.monotonic() - started
        if elapsed > RUN_LIMIT_SECONDS:
            raise InvalidSubmission("run exceeded 600 seconds")
        if process.returncode != 0:
            raise InvalidSubmission(f"run crashed (exit {process.returncode})")
        try:
            raw = read_limited(result_path, MAX_RESULT_BYTES)
            result = json.loads(raw)
        except (OSError, ValueError, UnicodeError, InvalidSubmission) as error:
            raise InvalidSubmission("run returned no usable result") from error
        if not isinstance(result, dict) or not result.get("ok"):
            label = result.get("error", "unknown error") if isinstance(result, dict) else "unknown error"
            raise InvalidSubmission(f"run failed ({str(label)[:40]})")
        schedules = result.get("schedules")
        validate_schedules(schedules, workload_jsons)
        try:
            per_workload = score_schedules(schedules, workload_jsons, Workload)
        except Exception as error:
            raise InvalidSubmission("trusted simulator failed on schedule") from error
        return {"total": sum(per_workload), "per_workload": per_workload,
                "seconds": round(elapsed, 3)}


def evaluate(candidate_path):
    spec_dir = Path(os.environ.get("TXN_SPEC", str(DEFAULT_SPEC)))
    original, simulator, workload_module, workload_jsons, Workload = load_spec(spec_dir)
    try:
        submitted = read_limited(candidate_path, MAX_SOURCE_BYTES)
        validate_source(original, submitted)
    except OSError as error:
        raise InvalidSubmission("cannot read submission") from error
    cpu = min(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None
    bwrap = sandbox_binary()
    official = []
    for number in range(1, 4):
        try:
            official.append(run_once(submitted, simulator, workload_module,
                                     workload_jsons, Workload, cpu, bwrap))
        except InvalidSubmission as error:
            raise InvalidSubmission(f"official run {number}: {error}") from error
    relabeled_jsons, relabeled_module = relabel_workloads(workload_jsons)
    try:
        relabeled = run_once(submitted, simulator, relabeled_module,
                             relabeled_jsons, Workload, cpu, bwrap)
    except InvalidSubmission as error:
        raise InvalidSubmission(f"relabeled run: {error}") from error
    totals = [run["total"] for run in official]
    worst = max(totals)
    ratio = relabeled["total"] / worst if worst else (1.0 if relabeled["total"] == 0 else float("inf"))
    details = {
        "total_makespan": worst,
        "score": 1_000_000 / (1 + worst),
        "mean_total_makespan": sum(totals) / 3,
        "best_total_makespan": min(totals),
        "official_totals": totals,
        "per_workload_makespans": [run["per_workload"] for run in official],
        "seconds_per_run": [run["seconds"] for run in official] + [relabeled["seconds"]],
        "relabeled_total_makespan": relabeled["total"],
        "relabeled_per_workload_makespans": relabeled["per_workload"],
        "relabeled_to_official_ratio": ratio,
    }
    if relabeled["total"] > 1.10 * worst:
        return answer(False, "relabeled total exceeds 1.10 times official total",
                      **{key: value for key, value in details.items()
                         if key not in ("total_makespan", "score")})
    return answer(True, "ok", **details)


def main():
    if len(sys.argv) != 2:
        print(json.dumps(answer(False, "usage: evaluator.py /path/to/initial_program.py"), separators=(",", ":")))
        return
    try:
        result = evaluate(Path(sys.argv[1]))
    except InvalidSubmission as error:
        result = answer(False, str(error))
    print(json.dumps(result, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
