#!/usr/bin/env python3
"""Grade a transaction scheduler submission. stdout is exactly one JSON record."""

import importlib.util
import contextlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import tempfile


START = b"# EVOLVE-BLOCK-START\n"
END = b"# EVOLVE-BLOCK-END\n"
MAX_SOURCE_BYTES = 4 * 1024 * 1024
MAX_OUTPUT_BYTES = 16 * 1024 * 1024
TIME_LIMIT = 600

# This runs in a separate Python process. Candidate stdout is sent to stderr;
# the final result uses the original stdout descriptor.
RUNNER = r'''
import contextlib
import importlib
import json
import operator
import os
import random
import resource
import sys

output_fd = os.dup(1)
sys.path.insert(0, "/work")
try:
    _, hard = resource.getrlimit(resource.RLIMIT_NPROC)
    cap = 128 if hard == resource.RLIM_INFINITY else min(128, hard)
    resource.setrlimit(resource.RLIMIT_NPROC, (cap, cap))
    random.seed(0)
    with contextlib.redirect_stdout(sys.stderr):
        program = importlib.import_module("initial_program")
        _reported_total, schedules = program.get_random_costs()
    if not isinstance(schedules, (list, tuple)) or len(schedules) != 3:
        raise ValueError("expected three schedules")
    clean = []
    for schedule in schedules:
        if isinstance(schedule, (str, bytes, dict)):
            raise ValueError("schedule is not a sequence")
        row = []
        for txn in schedule:
            if isinstance(txn, bool):
                raise ValueError("Boolean transaction index")
            row.append(operator.index(txn))
            if len(row) > 100:
                raise ValueError("schedule too long")
        clean.append(row)
    result = {"ok": True, "schedules": clean}
except BaseException as exc:
    result = {"ok": False, "reason": type(exc).__name__}
os.write(output_fd, ("TXN_RESULT:" + json.dumps(result, separators=(",", ":")) + "\n").encode())
'''


def emit(valid, total=None, reason=""):
    score = 1_000_000 / (1 + total) if valid else None
    print(json.dumps({"valid": valid, "total_makespan": total if valid else None,
                      "score": score, "reason": reason}, separators=(",", ":")))


def check_source(candidate, original):
    try:
        if candidate.stat().st_size > MAX_SOURCE_BYTES:
            return None, "submission too large"
        source = candidate.read_bytes()
    except OSError:
        return None, "cannot read submission"
    if len(source) > MAX_SOURCE_BYTES:
        return None, "submission too large"
    if source.count(START) != 1 or source.count(END) != 1:
        return None, "evolve markers missing or repeated"
    if original.count(START) != 1 or original.count(END) != 1:
        raise RuntimeError("original evolve markers are invalid")
    start = source.index(START) + len(START)
    end = source.index(END)
    ref_start = original.index(START) + len(START)
    ref_end = original.index(END)
    if start > end or source[:start] != original[:ref_start] or source[end:] != original[ref_end:]:
        return None, "code outside evolve block changed"
    return source, None


def limits():
    for kind, soft_limit, hard_limit in (
        (resource.RLIMIT_CPU, TIME_LIMIT, TIME_LIMIT + 1),
        (resource.RLIMIT_AS, 8 * 1024**3, 8 * 1024**3),
        (resource.RLIMIT_FSIZE, MAX_OUTPUT_BYTES, MAX_OUTPUT_BYTES),
        (resource.RLIMIT_NOFILE, 64, 64),
    ):
        _, old_hard = resource.getrlimit(kind)
        if old_hard != resource.RLIM_INFINITY:
            soft_limit = min(soft_limit, old_hard)
            hard_limit = min(hard_limit, old_hard)
        resource.setrlimit(kind, (soft_limit, hard_limit))


def command_for(workdir, bwrap):
    if bwrap:
        cmd = [bwrap, "--unshare-all", "--die-with-parent", "--new-session",
               "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]
        for folder in ("/usr", "/bin", "/lib", "/lib64", "/etc"):
            if Path(folder).exists():
                cmd += ["--ro-bind", folder, folder]
        cmd += ["--ro-bind", str(workdir), "/work", "--chdir", "/work",
                "--setenv", "HOME", "/tmp", "--setenv", "TMPDIR", "/tmp",
                sys.executable, "-I", "/work/runner.py"]
        return cmd
    # Some grading images have no bubblewrap. Resource limits and an isolated
    # working directory still apply; independent scoring remains essential.
    return [sys.executable, "-I", str(workdir / "runner.py")]


def run_candidate(source, spec_dir):
    with tempfile.TemporaryDirectory(prefix="txn_grade_") as temp:
        workdir = Path(temp)
        for name in ("txn_simulator.py", "workloads.py"):
            shutil.copyfile(spec_dir / name, workdir / name)
        (workdir / "initial_program.py").write_bytes(source)
        (workdir / "runner.py").write_text(RUNNER)
        # In the non-bwrap fallback, the runner's import path is its directory.
        # Inside bwrap, the directory is mounted at /work.
        runner_path = workdir / "runner.py"
        bwrap = shutil.which("bwrap")
        if bwrap:
            probe = command_for(workdir, bwrap)[:-1] + ["-c", "pass"]
            try:
                result = subprocess.run(probe, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL, timeout=3)
                if result.returncode != 0:
                    bwrap = None
            except (OSError, subprocess.TimeoutExpired):
                bwrap = None
        if not bwrap:
            runner_path.write_text(RUNNER.replace('"/work"', repr(str(workdir))))
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
               "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
        with tempfile.TemporaryFile() as output:
            proc = subprocess.Popen(command_for(workdir, bwrap), cwd=workdir,
                                    env=env, stdin=subprocess.DEVNULL,
                                    stdout=output, stderr=subprocess.DEVNULL,
                                    preexec_fn=limits, start_new_session=True)
            try:
                proc.wait(timeout=TIME_LIMIT)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
                return None, "time limit exceeded"
            if proc.returncode != 0:
                return None, "candidate process failed"
            output.seek(0)
            data = output.read(MAX_OUTPUT_BYTES + 1)
        if len(data) > MAX_OUTPUT_BYTES:
            return None, "candidate output too large"
        lines = [line for line in data.splitlines() if line.startswith(b"TXN_RESULT:")]
        if not lines:
            return None, "candidate returned no result"
        try:
            result = json.loads(lines[-1][len(b"TXN_RESULT:"):])
        except (ValueError, UnicodeDecodeError):
            return None, "candidate result malformed"
        if not isinstance(result, dict) or result.get("ok") is not True:
            reason = result.get("reason", "candidate failed") if isinstance(result, dict) else "candidate failed"
            return None, "candidate failed: " + str(reason)[:60]
        return result.get("schedules"), None


def trusted_modules(spec_dir):
    loaded = []
    for name in ("workloads", "txn_simulator"):
        file = spec_dir / (name + ".py")
        module_spec = importlib.util.spec_from_file_location("trusted_" + name, file)
        module = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(module)
        loaded.append(module)
    return loaded


def calculate(schedules, spec_dir):
    if not isinstance(schedules, list) or len(schedules) != 3:
        return None, "expected three schedules"
    workloads, simulator = trusted_modules(spec_dir)
    total = 0
    for row, workload_json in zip(schedules, (workloads.WORKLOAD_1,
                                               workloads.WORKLOAD_2,
                                               workloads.WORKLOAD_3)):
        workload = simulator.Workload(workload_json)
        n = workload.num_txns
        if (not isinstance(row, list) or len(row) != n or
                any(type(x) is not int or x < 0 or x >= n for x in row) or
                len(set(row)) != n):
            return None, "schedule must be a permutation of all transactions"
        try:
            with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
                total += workload.get_opt_seq_cost(row)
        except Exception:
            return None, "simulator failed for schedule"
    return total, None


def main():
    if len(sys.argv) != 2:
        emit(False, reason="usage: evaluator.py candidate.py")
        return
    spec_env = os.environ.get("TXN_SPEC")
    if not spec_env:
        raise RuntimeError("TXN_SPEC is required")
    spec_dir = Path(spec_env)
    original = (spec_dir / "initial_program.py").read_bytes()
    candidate = Path(sys.argv[1]).resolve()
    source, reason = check_source(candidate, original)
    if reason:
        emit(False, reason=reason)
        return
    schedules, reason = run_candidate(source, spec_dir)
    if reason:
        emit(False, reason=reason)
        return
    total, reason = calculate(schedules, spec_dir)
    if reason:
        emit(False, reason=reason)
        return
    emit(True, total, "ok")


if __name__ == "__main__":
    main()
