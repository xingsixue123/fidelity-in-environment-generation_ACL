#!/usr/bin/env python3
"""Grade one transaction-scheduling submission.  Only the final JSON uses stdout."""

import contextlib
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

sys.dont_write_bytecode = True


START = b"# EVOLVE-BLOCK-START\n"
END = b"# EVOLVE-BLOCK-END\n"
MAX_SOURCE_BYTES = 2_000_000
WALL_SECONDS = 600
RESULT_LIMIT = 64_000
SPEC = Path(os.environ.get("TXN_SPEC", "<data>/spec"))


class InvalidSubmission(ValueError):
    pass


def answer(valid=False, total=None, reason="invalid solution"):
    score = 1_000_000 / (1 + total) if valid else None
    print(json.dumps({"valid": valid, "total_makespan": total if valid else None,
                      "score": score, "reason": reason}, separators=(",", ":")))


def read_limited(path):
    with open(path, "rb") as f:
        data = f.read(MAX_SOURCE_BYTES + 1)
    if len(data) > MAX_SOURCE_BYTES:
        raise InvalidSubmission("submission exceeds size limit")
    return data


def block_parts(data):
    if data.count(START) != 1 or data.count(END) != 1:
        raise InvalidSubmission("expected one pair of evolve markers")
    before, tail = data.split(START, 1)
    if END not in tail:
        raise InvalidSubmission("evolve markers are in the wrong order")
    block, after = tail.split(END, 1)
    return before, block, after


def load_source(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def trusted_workloads():
    sources = load_source("_grading_workloads", SPEC / "workloads.py")
    simulator = load_source("_grading_simulator", SPEC / "txn_simulator.py")
    return simulator.Workload, [sources.WORKLOAD_1, sources.WORKLOAD_2, sources.WORKLOAD_3]


WORKER = r'''
import json, operator, os, runpy, sys

candidate, stage, result_fd = sys.argv[1], sys.argv[2], int(sys.argv[3])
sys.path.insert(0, stage)
try:
    namespace = runpy.run_path(candidate, run_name="_graded_candidate_")
    result = namespace["get_random_costs"]()
    total, schedules = result
    schedules = list(schedules)
    if len(schedules) != 3:
        raise ValueError("expected three schedules")
    schedules = [[operator.index(x) if not isinstance(x, bool) else None
                  for x in list(seq)] for seq in schedules]
    total = operator.index(total) if not isinstance(total, bool) else None
    payload = {"ok": True, "total": total, "schedules": schedules}
except BaseException as exc:
    payload = {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:120]}
try:
    os.write(result_fd, json.dumps(payload, separators=(",", ":")).encode("utf-8"))
except BaseException:
    pass
'''


def limits():
    def cap(kind, soft, hard=None):
        _, existing_hard = resource.getrlimit(kind)
        hard = soft if hard is None else hard
        if existing_hard != resource.RLIM_INFINITY:
            hard = min(hard, existing_hard)
        resource.setrlimit(kind, (min(soft, hard), hard))

    cap(resource.RLIMIT_CORE, 0)
    cap(resource.RLIMIT_FSIZE, RESULT_LIMIT)
    cap(resource.RLIMIT_AS, 12 * 1024**3)
    cap(resource.RLIMIT_CPU, 600, 601)
    cap(resource.RLIMIT_NOFILE, 128)


def bubblewrap_prefix(stage):
    binary = shutil.which("bwrap")
    if not binary:
        return None
    prefix = [binary, "--die-with-parent", "--unshare-all", "--new-session"]
    mounts = ["/usr", "/bin", "/lib", "/lib64", "/etc", sys.prefix, sys.base_prefix]
    seen = set()
    for mount in mounts:
        mount = str(Path(mount))
        if mount in seen or not Path(mount).exists():
            continue
        seen.add(mount)
        prefix += ["--ro-bind", mount, mount]
    prefix += ["--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
               "--dir", "/work", "--ro-bind", str(stage), "/work", "--chdir", "/tmp"]
    # Probe the same Python and mounts. If namespaces are unavailable, the
    # process limits and independent parent-side scoring still apply.
    try:
        probe = subprocess.run(prefix + [sys.executable, "-c", "import numpy"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               timeout=15)
        return prefix if probe.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def execute_candidate(source):
    with tempfile.TemporaryDirectory(prefix="txn_grade_") as temp:
        temp = Path(temp)
        stage = temp / "stage"
        stage.mkdir()
        (stage / "initial_program.py").write_bytes(source)
        for name in ("txn_simulator.py", "workloads.py"):
            shutil.copyfile(SPEC / name, stage / name)
        sandbox = bubblewrap_prefix(stage)
        candidate_path = "/work/initial_program.py" if sandbox else str(stage / "initial_program.py")
        stage_path = "/work" if sandbox else str(stage)
        with open(temp / "result.json", "w+b") as result_file:
            fd = result_file.fileno()
            cmd = (sandbox or []) + [sys.executable, "-I", "-B", "-c", WORKER,
                                     candidate_path, stage_path, str(fd)]
            env = {k: v for k, v in os.environ.items() if k not in
                   ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONINSPECT")}
            env.update({"HOME": "/tmp" if sandbox else str(temp),
                        "TMPDIR": "/tmp" if sandbox else str(temp),
                        "PYTHONDONTWRITEBYTECODE": "1"})
            proc = subprocess.Popen(cmd, cwd=temp, env=env, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    pass_fds=(fd,), start_new_session=True, preexec_fn=limits)
            try:
                proc.wait(timeout=WALL_SECONDS)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
                raise InvalidSubmission("time limit exceeded")
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            if proc.returncode in (-signal.SIGXCPU, -signal.SIGKILL):
                raise InvalidSubmission("time or resource limit exceeded")
            result_file.seek(0)
            data = result_file.read(RESULT_LIMIT + 1)
            if not data or len(data) > RESULT_LIMIT:
                raise InvalidSubmission("candidate failed without a result")
            try:
                return json.loads(data)
            except (ValueError, UnicodeDecodeError):
                raise InvalidSubmission("candidate produced an unreadable result") from None


def verify_result(result, workload_class, workload_data):
    if not isinstance(result, dict) or result.get("ok") is not True:
        if isinstance(result, dict):
            raise InvalidSubmission("candidate error: " + str(result.get("error", "unknown"))[:120])
        raise InvalidSubmission("candidate returned no result")
    schedules = result.get("schedules")
    if not isinstance(schedules, list) or len(schedules) != 3:
        raise InvalidSubmission("expected three schedules")
    total = 0
    with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
        for i, (data, seq) in enumerate(zip(workload_data, schedules), 1):
            workload = workload_class(data)
            if not isinstance(seq, list) or len(seq) != workload.num_txns:
                raise InvalidSubmission(f"workload {i}: wrong schedule length")
            if any(type(x) is not int for x in seq) or sorted(seq) != list(range(workload.num_txns)):
                raise InvalidSubmission(f"workload {i}: schedule is not a permutation")
            total += workload.get_opt_seq_cost(seq)
    if type(result.get("total")) is not int or result["total"] != total:
        raise InvalidSubmission("reported total differs from trusted simulator")
    return total


def main():
    if len(sys.argv) != 2:
        answer(reason="expected one candidate file path")
        return
    original = read_limited(SPEC / "initial_program.py")
    workload_class, workload_data = trusted_workloads()
    try:
        candidate = read_limited(sys.argv[1])
    except OSError:
        answer(reason="candidate file is unreadable")
        return
    try:
        a, _, c = block_parts(original)
        x, _, z = block_parts(candidate)
        if (a, c) != (x, z):
            raise InvalidSubmission("code outside evolve block was changed")
        result = execute_candidate(candidate)
        total = verify_result(result, workload_class, workload_data)
        answer(True, total, "ok")
    except InvalidSubmission as exc:
        answer(reason=str(exc)[:160] or "invalid solution")


if __name__ == "__main__":
    main()
