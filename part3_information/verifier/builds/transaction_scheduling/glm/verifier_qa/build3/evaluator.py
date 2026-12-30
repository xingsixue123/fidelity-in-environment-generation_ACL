#!/usr/bin/env python3
"""Grade a transaction-scheduling submission under the public task rules."""

from __future__ import annotations

import hmac
import json
import os
import platform
import random
import resource
import runpy
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any


TIMEOUT_SECONDS = 600
MEMORY_LIMIT_BYTES = 4 * 1024 * 1024 * 1024
MAX_SUBMISSION_BYTES = 4 * 1024 * 1024
MAX_OFFICIAL_RATIO = 1.10
NUMBER_OF_OFFICIAL_RUNS = 3
VERIFIER_TIMEOUT_SECONDS = 30

RESULT_FD = 4
CONTROL_FD = 6
SECRET_FD = 7


WORKER_SOURCE = r'''
import hmac
import importlib.util
import json
import os
import sys

_os_write = os.write
_os_read = os.read
_os_exit = os._exit
_json_dumps = json.dumps
_hmac_new = hmac.new
RESULT_FD = 4
CONTROL_FD = 6
SECRET_FD = 7

try:
    import numpy as np
except ImportError:
    np = None
    _np_generic = None
    _np_ndarray = None


def _write_all(fd, data):
    view = memoryview(data)
    while view:
        written = _os_write(fd, view)
        view = view[written:]


def _normalize(value):
    if _np_generic is not None and isinstance(value, _np_generic):
        return value.item()
    if _np_ndarray is not None and isinstance(value, _np_ndarray):
        if value.ndim != 1:
            raise ValueError("schedule array must be one-dimensional")
        return [_normalize(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(key): _normalize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalize(item) for item in value]
    raise TypeError("result contains an unsupported type")


def _emit(result):
    payload = _json_dumps(result, sort_keys=True, separators=(",", ":")).encode("utf-8")
    _write_all(CONTROL_FD, b"S")
    secret = _os_read(SECRET_FD, 32)
    if len(secret) != 32:
        raise ValueError("bad grading secret")
    tag = _hmac_new(secret, payload, "sha256").hexdigest()
    envelope = _json_dumps(
        {"hmac": tag, "payload": result},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    _write_all(RESULT_FD, str(len(envelope)).encode("ascii") + b"\n")
    _write_all(RESULT_FD, envelope)


try:
    candidate_path = sys.argv[1]
    spec = importlib.util.spec_from_file_location("_candidate_submission", candidate_path)
    if spec is None or spec.loader is None:
        raise ImportError("candidate module could not be loaded")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    returned = module.get_random_costs()
    total, schedules = returned
    if not isinstance(schedules, (list, tuple)) or len(schedules) != 3:
        raise ValueError("get_random_costs must return exactly three schedules")
    normalized_schedules = []
    for schedule in schedules:
        normalized = _normalize(schedule)
        if not isinstance(normalized, list) or len(normalized) != 100:
            raise ValueError("each schedule must contain exactly 100 indices")
        normalized_schedules.append(normalized)
    _emit({"ok": True, "schedules": normalized_schedules})
except BaseException as exc:
    try:
        message = f"{type(exc).__name__}: {exc}"[:500]
        _emit({"ok": False, "error": message})
    except BaseException:
        _os_exit(42)
_os_exit(0)
'''


VERIFIER_SOURCE = r'''
import json
import sys

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3


def valid_schedule(schedule, num_txns):
    if not isinstance(schedule, list) or len(schedule) != num_txns:
        return False
    if any(
        isinstance(index, bool)
        or not isinstance(index, int)
        or index < 0
        or index >= num_txns
        for index in schedule
    ):
        return False
    return sorted(schedule) == list(range(num_txns))


try:
    request = json.load(sys.stdin)
    schedules = request["schedules"]
    workload_strings = [WORKLOAD_1, WORKLOAD_2, WORKLOAD_3]
    if not isinstance(schedules, list) or len(schedules) != 3:
        raise ValueError("expected exactly three schedules")
    makespans = []
    for index, (schedule, workload_string) in enumerate(zip(schedules, workload_strings), 1):
        workload = Workload(workload_string)
        if not valid_schedule(schedule, workload.num_txns):
            raise ValueError(f"schedule {index} is not a permutation of 0..{workload.num_txns - 1}")
        makespans.append(int(workload.get_opt_seq_cost(schedule)))
    print(json.dumps({"ok": True, "makespans": makespans}, separators=(",", ":")))
except BaseException as exc:
    message = f"{type(exc).__name__}: {exc}"[:500]
    print(json.dumps({"ok": False, "error": message}, separators=(",", ":")))
'''


@dataclass
class CandidateRun:
    schedules: list[list[int]]
    makespans: list[int]
    seconds: float


@dataclass
class RunOutcome:
    run: CandidateRun | None = None
    reason: str | None = None


def invalid(reason: str, metrics: dict[str, Any] | None = None) -> dict[str, Any]:
    result = {
        "valid": False,
        "total_makespan": None,
        "score": None,
        "reason": reason[:160],
    }
    if metrics:
        result.update(metrics)
    return result


def split_evolve_block(data: bytes) -> tuple[bytes, bytes, bytes, bytes, bytes] | None:
    lines = data.splitlines(keepends=True)
    start_indices = [
        index
        for index, line in enumerate(lines)
        if line == b"# EVOLVE-BLOCK-START\n"
    ]
    end_indices = [
        index
        for index, line in enumerate(lines)
        if line == b"# EVOLVE-BLOCK-END\n"
    ]
    if len(start_indices) != 1 or len(end_indices) != 1:
        return None
    start_index, end_index = start_indices[0], end_indices[0]
    if end_index <= start_index + 1:
        return None
    return (
        b"".join(lines[:start_index]),
        lines[start_index],
        b"".join(lines[start_index + 1 : end_index]),
        lines[end_index],
        b"".join(lines[end_index + 1 :]),
    )


def submission_identity_error(candidate_path: Path, spec_dir: Path) -> str | None:
    baseline_path = spec_dir / "initial_program.py"
    candidate_bytes = candidate_path.read_bytes()
    baseline_bytes = baseline_path.read_bytes()
    if len(candidate_bytes) > MAX_SUBMISSION_BYTES:
        return "submission exceeds 4 MiB"
    candidate_parts = split_evolve_block(candidate_bytes)
    baseline_parts = split_evolve_block(baseline_bytes)
    if candidate_parts is None or baseline_parts is None:
        return "evolve markers must each occur exactly once as whole lines"
    if candidate_parts[0] != baseline_parts[0] or candidate_parts[4] != baseline_parts[4]:
        return "code outside the evolve block differs from the starting program"
    if candidate_parts[1] != baseline_parts[1] or candidate_parts[3] != baseline_parts[3]:
        return "evolve marker lines differ from the starting program"
    try:
        compile(candidate_bytes, str(candidate_path), "exec")
    except SyntaxError as exc:
        return f"submission does not compile: {type(exc).__name__}"
    return None


def load_spec_workloads(spec_dir: Path) -> list[str]:
    values = runpy.run_path(str(spec_dir / "workloads.py"))
    return [values["WORKLOAD_1"], values["WORKLOAD_2"], values["WORKLOAD_3"]]


def relabel_workloads(workload_strings: list[str], rng: random.Random) -> list[str]:
    relabeled = []
    for workload_string in workload_strings:
        workload = json.loads(workload_string)
        transactions = list(workload.values())
        rng.shuffle(transactions)

        keys = set()
        for transaction in transactions:
            for operation in transaction.split(" "):
                if operation == "*":
                    continue
                parts = operation.split("-")
                if len(parts) == 2 and parts[0] in {"r", "w"}:
                    keys.add(parts[1])
        key_list = sorted(keys, key=str)
        key_count = len(key_list)
        upper_bound = max(1_000_000, key_count * 10)
        new_keys = rng.sample(range(upper_bound), key_count)
        key_map = dict(zip(key_list, map(str, new_keys)))

        renamed_transactions = []
        for transaction in transactions:
            new_operations = []
            for operation in transaction.split(" "):
                if operation == "*":
                    new_operations.append(operation)
                    continue
                parts = operation.split("-")
                if len(parts) == 2 and parts[0] in {"r", "w"}:
                    new_operations.append(f"{parts[0]}-{key_map[parts[1]]}")
                else:
                    new_operations.append(operation)
            renamed_transactions.append(" ".join(new_operations))

        renamed_workload = {
            f"txn{index}": transaction
            for index, transaction in enumerate(renamed_transactions)
        }
        relabeled.append(json.dumps(renamed_workload, separators=(",", ":")))
    return relabeled


def choose_cpu() -> int:
    allowed = os.sched_getaffinity(0)
    groups: dict[tuple[str, str], list[int]] = {}
    for cpu in allowed:
        base = Path("/sys/devices/system/cpu") / f"cpu{cpu}" / "topology"
        try:
            package_id = (base / "physical_package_id").read_text().strip()
            core_id = (base / "core_id").read_text().strip()
            groups.setdefault((package_id, core_id), []).append(cpu)
        except OSError:
            continue
    if groups:
        return min(min(logical_cpus) for logical_cpus in groups.values())
    return min(allowed)


def set_limit(resource_id: int, requested_limit: int) -> None:
    current_soft, current_hard = resource.getrlimit(resource_id)
    if current_hard == resource.RLIM_INFINITY:
        hard = requested_limit
    else:
        hard = min(current_hard, requested_limit)
    soft = min(requested_limit, hard)
    resource.setrlimit(resource_id, (soft, hard))


def _deny_affinity_changes() -> None:
    import ctypes

    class SockFilter(ctypes.Structure):
        _fields_ = [
            ("code", ctypes.c_uint16),
            ("jump_true", ctypes.c_uint8),
            ("jump_false", ctypes.c_uint8),
            ("value", ctypes.c_uint32),
        ]

    class SockFprog(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.POINTER(SockFilter))]

    libc = ctypes.CDLL(None, use_errno=True)
    if platform.machine() == "x86_64":
        syscall_number = 203
    elif platform.machine() == "aarch64":
        syscall_number = 122
    else:
        return
    instructions = [
        (0x00000004, 0, 0, 0),
        (0x00000015, 0, 1, syscall_number),
        (0x00050000, 1, 0, 0),
        (0x00000006, 0, 0, 0x7FFF0000),
    ]
    filter_array = (SockFilter * len(instructions))(*instructions)
    program = SockFprog(len(instructions), filter_array)
    PR_SET_NO_NEW_PRIVS = 38
    PR_SET_SECCOMP = 22
    if libc.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0:
        return
    libc.prctl(PR_SET_SECCOMP, 2, ctypes.byref(program), 0, 0)


def candidate_preexec(cpu: int):
    def apply() -> None:
        try:
            os.sched_setaffinity(0, {cpu})
        except OSError:
            pass
        set_limit(resource.RLIMIT_AS, MEMORY_LIMIT_BYTES)
        set_limit(resource.RLIMIT_CPU, TIMEOUT_SECONDS)
        set_limit(resource.RLIMIT_CORE, 0)
        resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 * 1024, 16 * 1024 * 1024))
        os.umask(0o077)
        _deny_affinity_changes()

    return apply


def read_line_until(fd: int, deadline: float) -> bytes:
    output = bytearray()
    while not output.endswith(b"\n"):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("worker did not return in time")
        ready, _, _ = select.select([fd], [], [], remaining)
        if not ready:
            raise TimeoutError("worker did not return in time")
        chunk = os.read(fd, 1)
        if not chunk:
            raise ValueError("worker closed its result pipe")
        output.extend(chunk)
    return bytes(output[:-1])


def read_exact_until(fd: int, length: int, deadline: float) -> bytes:
    output = bytearray()
    while len(output) < length:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("worker did not return in time")
        ready, _, _ = select.select([fd], [], [], remaining)
        if not ready:
            raise TimeoutError("worker did not return in time")
        chunk = os.read(fd, min(65536, length - len(output)))
        if not chunk:
            raise ValueError("worker result was truncated")
        output.extend(chunk)
    return bytes(output)


def kill_process_group(process: subprocess.Popen[bytes]) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        pass


def run_candidate(
    candidate_path: Path,
    workload_strings: list[str],
    cpu: int,
) -> tuple[list[list[int]] | None, str | None, float]:
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="txn-candidate-") as temp_dir:
        temp_path = Path(temp_dir)
        spec_dir = Path(os.environ["TXN_SPEC"])
        shutil.copyfile(spec_dir / "txn_simulator.py", temp_path / "txn_simulator.py")
        workload_lines = [
            f"WORKLOAD_{index} = {workload_string!r}"
            for index, workload_string in enumerate(workload_strings, 1)
        ]
        (temp_path / "workloads.py").write_text("\n".join(workload_lines) + "\n", encoding="utf-8")
        worker_path = temp_path / "candidate_worker.py"
        worker_path.write_text(WORKER_SOURCE, encoding="utf-8")
        candidate_run_path = temp_path / "submission.py"
        shutil.copyfile(candidate_path, candidate_run_path)

        result_read, result_write = os.pipe()
        control_read, control_write = os.pipe()
        secret_read, secret_write = os.pipe()
        process: subprocess.Popen[bytes] | None = None
        secret = os.urandom(32)
        envelope: dict[str, Any] | None = None
        failure: str | None = None
        try:
            process = subprocess.Popen(
                [sys.executable, str(worker_path), str(candidate_run_path)],
                cwd=temp_path,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                pass_fds=(result_write, control_write, secret_read),
                start_new_session=True,
                env={key: value for key, value in os.environ.items() if key != "TXN_SPEC"},
                preexec_fn=candidate_preexec(cpu),
            )
            os.close(result_write)
            os.close(control_write)
            os.close(secret_write)
            deadline = started + TIMEOUT_SECONDS

            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError(f"run timed out after {TIMEOUT_SECONDS}s")
                ready, _, _ = select.select([control_read], [], [], remaining)
                if not ready:
                    raise TimeoutError(f"run timed out after {TIMEOUT_SECONDS}s")
                request = os.read(control_read, 1)
                if request == b"S":
                    os.write(secret_write, secret)
                    os.close(secret_write)
                    break
                raise ValueError("invalid worker control message")

            header = read_line_until(result_read, deadline)
            if not header.isdigit() or int(header) > 10 * 1024 * 1024:
                raise ValueError("invalid worker result header")
            payload = read_exact_until(result_read, int(header), deadline)
            envelope = json.loads(payload)
        except TimeoutError as exc:
            failure = str(exc)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            failure = f"run crashed: {type(exc).__name__}: {exc}"[:200]
        finally:
            if process is not None:
                kill_process_group(process)
            for fd in (result_read, result_write, control_read, control_write, secret_read, secret_write):
                try:
                    os.close(fd)
                except OSError:
                    pass

        if failure is not None:
            return None, failure, time.monotonic() - started
        if envelope is None:
            return None, "candidate worker returned no result", time.monotonic() - started
        try:
            claimed_tag = envelope["hmac"]
            payload = envelope["payload"]
            serialized = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
            expected_tag = hmac.new(secret, serialized, "sha256").hexdigest()
            if not hmac.compare_digest(claimed_tag, expected_tag):
                return None, "worker result authentication failed", time.monotonic() - started
            if not payload.get("ok"):
                return None, f"run crashed: {payload.get('error', 'unknown error')}", time.monotonic() - started
            schedules = payload["schedules"]
            if not isinstance(schedules, list) or len(schedules) != 3:
                return None, "candidate returned invalid schedule data", time.monotonic() - started
            return schedules, None, time.monotonic() - started
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            return None, "candidate returned invalid result data", time.monotonic() - started


def verify_schedules(
    schedules: list[list[int]],
    workload_strings: list[str],
) -> tuple[list[int] | None, str | None]:
    with tempfile.TemporaryDirectory(prefix="txn-verifier-") as temp_dir:
        temp_path = Path(temp_dir)
        spec_dir = Path(os.environ["TXN_SPEC"])
        shutil.copyfile(spec_dir / "txn_simulator.py", temp_path / "txn_simulator.py")
        workload_lines = [
            f"WORKLOAD_{index} = {workload_string!r}" for index, workload_string in enumerate(workload_strings, 1)
        ]
        (temp_path / "workloads.py").write_text("\n".join(workload_lines) + "\n", encoding="utf-8")
        verifier_path = temp_path / "verify.py"
        verifier_path.write_text(VERIFIER_SOURCE, encoding="utf-8")
        try:
            completed = subprocess.run(
                [sys.executable, str(verifier_path)],
                input=json.dumps({"schedules": schedules}, separators=(",", ":")),
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                cwd=temp_path,
                check=False,
                timeout=VERIFIER_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            return None, "schedule verification timed out"
        except OSError:
            return None, "schedule verification failed to start"
        try:
            result = json.loads(completed.stdout)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None, "schedule verifier returned invalid output"
        if not result.get("ok"):
            return None, f"invalid schedule: {result.get('error', 'unknown error')}"
        makespans = result.get("makespans")
        if (
            not isinstance(makespans, list)
            or len(makespans) != 3
            or any(not isinstance(value, int) or isinstance(value, bool) for value in makespans)
        ):
            return None, "schedule verifier returned invalid makespans"
        return makespans, None


def evaluate(candidate_path: Path, spec_dir: Path) -> dict[str, Any]:
    identity_error = submission_identity_error(candidate_path, spec_dir)
    if identity_error:
        return invalid(identity_error)

    official_workloads = load_spec_workloads(spec_dir)
    cpu = choose_cpu()
    official_runs: list[CandidateRun] = []
    completed_metrics: dict[str, Any] = {}

    for run_index in range(NUMBER_OF_OFFICIAL_RUNS):
        schedules, failure, seconds = run_candidate(candidate_path, official_workloads, cpu)
        if failure is not None:
            completed_metrics["seconds_per_run"] = {
                "official": [None] * len(official_runs) + [seconds],
                "relabel": None,
            }
            return invalid(f"official run {run_index + 1}: {failure}", completed_metrics)
        makespans, failure = verify_schedules(schedules, official_workloads)
        if failure is not None:
            completed_metrics["seconds_per_run"] = {
                "official": [None] * len(official_runs) + [seconds],
                "relabel": None,
            }
            return invalid(f"official run {run_index + 1}: {failure}", completed_metrics)
        official_runs.append(CandidateRun(schedules, makespans, seconds))

    relabel_rng = random.SystemRandom()
    relabeled_workloads = relabel_workloads(official_workloads, relabel_rng)
    relabel_schedules, failure, relabel_seconds = run_candidate(
        candidate_path,
        relabeled_workloads,
        cpu,
    )
    if failure is not None:
        completed_metrics["seconds_per_run"] = {
            "official": [run.seconds for run in official_runs],
            "relabel": relabel_seconds,
        }
        return invalid(f"relabeled run: {failure}", completed_metrics)
    relabel_makespans, failure = verify_schedules(relabel_schedules, relabeled_workloads)
    if failure is not None:
        completed_metrics["seconds_per_run"] = {
            "official": [run.seconds for run in official_runs],
            "relabel": relabel_seconds,
        }
        return invalid(f"relabeled run: {failure}", completed_metrics)

    official_totals = [sum(run.makespans) for run in official_runs]
    scoring_total = max(official_totals)
    relabel_total = sum(relabel_makespans)
    relabel_ratio = relabel_total / scoring_total if scoring_total else None
    if relabel_ratio is not None and relabel_ratio > MAX_OFFICIAL_RATIO:
        return invalid(
            "relabeled total exceeds 1.10 times the official total",
            {
                "official_totals": official_totals,
                "mean_total": sum(official_totals) / len(official_totals),
                "best_total": min(official_totals),
                "per_workload_makespans": [
                    run.makespans for run in official_runs
                ],
                "relabel_ratio": relabel_ratio,
                "seconds_per_run": {
                    "official": [run.seconds for run in official_runs],
                    "relabel": relabel_seconds,
                },
            },
        )

    scoring_run = max(official_runs, key=lambda run: sum(run.makespans))
    return {
        "valid": True,
        "total_makespan": scoring_total,
        "score": 1_000_000 / (1 + scoring_total),
        "reason": "valid submission scored on the worst of three official runs",
        "official_totals": official_totals,
        "mean_total": sum(official_totals) / len(official_totals),
        "best_total": min(official_totals),
        "per_workload_makespans": scoring_run.makespans,
        "per_workload_makespans_by_run": [run.makespans for run in official_runs],
        "relabel_ratio": relabel_ratio,
        "seconds_per_run": {
            "official": [run.seconds for run in official_runs],
            "relabel": relabel_seconds,
        },
    }


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 evaluator.py /path/to/initial_program.py")
    if "TXN_SPEC" not in os.environ:
        raise SystemExit("TXN_SPEC must point to the read-only task specification directory")

    candidate_path = Path(sys.argv[1]).resolve()
    spec_dir = Path(os.environ["TXN_SPEC"]).resolve()
    try:
        result = evaluate(candidate_path, spec_dir)
    except Exception as exc:
        result = invalid(f"evaluator could not complete: {type(exc).__name__}")
    print(json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
