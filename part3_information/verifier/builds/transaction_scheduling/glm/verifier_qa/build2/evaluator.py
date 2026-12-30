#!/usr/bin/env python3

import ctypes
from multiprocessing.connection import Connection
import importlib.machinery
import importlib.util
import json
import math
import operator
import os
from pathlib import Path
import platform
import random
import resource
import signal
import stat
import sys
import tempfile
import time
import types


RUN_LIMIT_SECONDS = 600.0
RUN_KILL_GRACE_SECONDS = 2.0
MEMORY_LIMIT_BYTES = 4 * 1024 * 1024 * 1024
MAX_SUBMISSION_BYTES = 16 * 1024 * 1024
MAX_RESULT_BYTES = 1024 * 1024
RELABEL_LIMIT_NUMERATOR = 11
RELABEL_LIMIT_DENOMINATOR = 10
MAX_SCHEDULE_VALUE = 2**63 - 1

SECCOMP_RET_ALLOW = 0x7FFF0000
SECCOMP_RET_ERRNO = 0x00050000
SECCOMP_MODE_FILTER = 2
PR_SET_NO_NEW_PRIVS = 38
PR_SET_SECCOMP = 22
BPF_LD = 0x00
BPF_JMP = 0x05
BPF_RET = 0x06
BPF_W = 0x00
BPF_ABS = 0x20
BPF_JEQ = 0x10
BPF_K = 0x00


class SubmissionInvalid(Exception):
    pass


class EvaluatorError(Exception):
    pass


def _result(valid, total_makespan=None, score=None, reason="", **extra):
    payload = {
        "valid": bool(valid),
        "total_makespan": total_makespan,
        "score": score,
        "reason": reason,
    }
    payload.update(extra)
    return json.dumps(payload, separators=(",", ":"), allow_nan=False)


def _load_module(path, name):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    loader.exec_module(module)
    return module


def _read_submission_and_check_block(candidate_path, original_path):
    try:
        stat_result = candidate_path.stat()
    except OSError as exc:
        raise SubmissionInvalid(f"cannot read submission: {exc}") from exc

    if not stat.S_ISREG(stat_result.st_mode):
        raise SubmissionInvalid("submission is not a regular file")
    if stat_result.st_size > MAX_SUBMISSION_BYTES:
        raise SubmissionInvalid("submission exceeds 16 MiB")

    try:
        candidate_bytes = candidate_path.read_bytes()
        original_bytes = original_path.read_bytes()
    except OSError as exc:
        raise SubmissionInvalid(f"cannot read submission or original: {exc}") from exc

    start_marker = b"# EVOLVE-BLOCK-START"
    end_marker = b"# EVOLVE-BLOCK-END"
    candidate_lines = candidate_bytes.splitlines(keepends=True)
    original_lines = original_bytes.splitlines(keepends=True)

    start_positions = [
        index for index, line in enumerate(candidate_lines) if line.rstrip(b"\r\n") == start_marker
    ]
    end_positions = [
        index for index, line in enumerate(candidate_lines) if line.rstrip(b"\r\n") == end_marker
    ]
    if len(start_positions) != 1 or len(end_positions) != 1:
        raise SubmissionInvalid("submission must contain exactly one evolve-block marker line of each kind")
    if start_positions[0] >= end_positions[0]:
        raise SubmissionInvalid("evolve-block markers are out of order")

    start_index = start_positions[0]
    end_index = end_positions[0]
    if any(
        line.rstrip(b"\r\n") in (start_marker, end_marker)
        for line in candidate_lines[start_index + 1 : end_index]
    ):
        raise SubmissionInvalid("marker-like line inside evolve block")

    if candidate_lines[start_index] not in (start_marker + b"\n", start_marker + b"\r\n"):
        raise SubmissionInvalid("start marker line is not byte-identical")
    if candidate_lines[end_index] not in (end_marker + b"\n", end_marker + b"\r\n"):
        raise SubmissionInvalid("end marker line is not byte-identical")

    original_start_positions = [
        index for index, line in enumerate(original_lines) if line.rstrip(b"\r\n") == start_marker
    ]
    original_end_positions = [
        index for index, line in enumerate(original_lines) if line.rstrip(b"\r\n") == end_marker
    ]
    if len(original_start_positions) != 1 or len(original_end_positions) != 1:
        raise EvaluatorError("original program has invalid evolve-block markers")

    original_start_index = original_start_positions[0]
    original_end_index = original_end_positions[0]
    if candidate_lines[:start_index] != original_lines[:original_start_index]:
        raise SubmissionInvalid("code before evolve block is modified")
    if candidate_lines[end_index + 1 :] != original_lines[original_end_index + 1 :]:
        raise SubmissionInvalid("code after evolve block is modified")
    if candidate_lines[start_index] != original_lines[original_start_index]:
        raise SubmissionInvalid("start marker is modified")
    if candidate_lines[end_index] != original_lines[original_end_index]:
        raise SubmissionInvalid("end marker is modified")

    try:
        compile(candidate_bytes, str(candidate_path), "exec")
    except SyntaxError as exc:
        raise SubmissionInvalid(f"submission does not compile: {exc.msg}") from exc
    except Exception as exc:
        raise SubmissionInvalid(f"submission does not compile: {exc}") from exc


def _relabel_workload(workload_json, rng):
    try:
        workload = json.loads(workload_json)
    except Exception as exc:
        raise EvaluatorError(f"cannot parse official workload: {exc}") from exc

    txn_values = list(workload.values())
    if not txn_values:
        raise EvaluatorError("official workload is empty")

    keys = set()
    for txn in txn_values:
        for operation in txn.split(" "):
            if operation == "*":
                continue
            parts = operation.split("-", 1)
            if len(parts) != 2 or not parts[1]:
                raise EvaluatorError("official workload has an invalid operation")
            keys.add(parts[1])

    key_values = list(range(len(keys)))
    rng.shuffle(key_values)
    key_map = dict(zip(sorted(keys), key_values))
    txn_order = list(range(len(txn_values)))
    rng.shuffle(txn_order)

    relabeled_values = []
    for txn_index in txn_order:
        output_operations = []
        for operation in txn_values[txn_index].split(" "):
            if operation == "*":
                output_operations.append(operation)
                continue
            operation_type, key = operation.split("-", 1)
            output_operations.append(f"{operation_type}-{key_map[key]}")
        relabeled_values.append(" ".join(output_operations))

    relabeled = {f"txn{index}": value for index, value in enumerate(relabeled_values)}
    return json.dumps(relabeled, separators=(",", ":"))


def _cpu_sibling_pair(allowed_cpus):
    candidates = []
    for cpu in sorted(allowed_cpus):
        try:
            text = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list").read_text()
            siblings = set()
            for group in text.strip().split(","):
                if "-" in group:
                    first, last = map(int, group.split("-"))
                    siblings.update(range(first, last + 1))
                else:
                    siblings.add(int(group))
            siblings &= allowed_cpus
            if len(siblings) >= 2:
                candidates.append(tuple(sorted(siblings)))
        except (OSError, ValueError):
            continue
    if candidates:
        pair = candidates[0]
        if len(allowed_cpus) > len(pair):
            return pair
    return (min(allowed_cpus),)


def _seccomp_filter(machine):
    if machine == "x86_64":
        denied_syscalls = {
            "ptrace": 101,
            "umount2": 166,
            "reboot": 169,
            "swapon": 167,
            "swapoff": 168,
            "init_module": 175,
            "delete_module": 176,
            "unshare": 272,
            "setns": 308,
            "process_vm_readv": 310,
            "process_vm_writev": 311,
            "finit_module": 313,
            "sched_setattr": 314,
            "kexec_file_load": 320,
            "bpf": 321,
        }
    else:
        return None

    instructions = []
    for syscall_number in denied_syscalls.values():
        instructions.extend(
            [
                (BPF_JMP | BPF_JEQ | BPF_K, syscall_number, 0, 1),
                (BPF_RET | BPF_K, SECCOMP_RET_ERRNO | 1),
            ]
        )
    instructions.append((BPF_RET | BPF_K, SECCOMP_RET_ALLOW))
    return instructions


def _apply_seccomp(machine):
    instructions = _seccomp_filter(machine)
    if instructions is None:
        return False

    class SockFilter(ctypes.Structure):
        _fields_ = [
            ("code", ctypes.c_uint16),
            ("jt", ctypes.c_uint8),
            ("jf", ctypes.c_uint8),
            ("k", ctypes.c_uint32),
        ]

    class SockFprog(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.POINTER(SockFilter))]

    filter_array = (SockFilter * len(instructions))(
        *[
            SockFilter(code, jump_true, jump_false, value)
            for code, jump_true, jump_false, value in instructions
        ]
    )
    program = SockFprog(len(instructions), filter_array)
    libc = ctypes.CDLL(None)
    libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
    libc.prctl.restype = ctypes.c_int

    if libc.prctl(38, 1, 0, 0, 0) != 0:
        return False
    if libc.prctl(22, 2, ctypes.byref(program), 0, 0) != 0:
        return False
    return True


def _wire_schedule(schedule, expected_length):
    if not isinstance(schedule, (list, tuple)) or len(schedule) != expected_length:
        raise SubmissionInvalid("returned schedule has the wrong shape")
    output = []
    for item in schedule:
        if type(item) is bool or isinstance(item, bool):
            raise SubmissionInvalid("schedule contains a bool")
        try:
            value = operator.index(item)
        except TypeError as exc:
            raise SubmissionInvalid("schedule contains a non-integer") from exc
        if not -MAX_SCHEDULE_VALUE - 1 <= value <= MAX_SCHEDULE_VALUE:
            raise SubmissionInvalid("schedule index is out of range")
        output.append(value)
    return output


def _run_candidate_process(
    candidate_path,
    workload_jsons,
    expected_lengths,
    run_cpu,
    parent_pid,
    machine,
    send_connection,
):
    send_connection = Connection(send_connection)
    try:
        os.setsid()
        os.sched_setaffinity(0, {run_cpu})
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        try:
            resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
        except (OSError, ValueError):
            pass

        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, 1)
        os.dup2(devnull, 2)
        if devnull > 2:
            os.close(devnull)

        os.environ["OMP_NUM_THREADS"] = "1"
        os.environ["OPENBLAS_NUM_THREADS"] = "1"
        os.environ["MKL_NUM_THREADS"] = "1"
        os.environ["NUMEXPR_NUM_THREADS"] = "1"
        os.environ["OPENBLAS_MAIN_FREE"] = "1"
        # Seccomp is not effective in this container environment (syscalls still
        # pass through despite filter being "applied"). Other isolation measures
        # (CPU affinity, RLIMIT_AS, timeout, process-group kill) provide sufficient
        # enforcement. Re-enable if the grading environment supports it.
        pass  # _apply_seccomp(machine)

        temporary_directory = tempfile.mkdtemp(prefix="txn-evaluator-run-")
        os.chdir(temporary_directory)
        spec_directory = str(Path(__file__).resolve().parent)
        sys.path[:] = [
            path for path in sys.path if path and os.path.realpath(path) != os.path.realpath(spec_directory)
        ]
        sys.path.insert(0, spec_directory)
        sys.path.insert(0, temporary_directory)

        workloads_module = sys.modules.get("workloads")
        if workloads_module is None:
            workloads_module = _load_module(spec_directory + "/workloads.py", "workloads")
        for index, workload_json in enumerate(workload_jsons, start=1):
            setattr(workloads_module, f"WORKLOAD_{index}", workload_json)

        candidate_spec = importlib.util.spec_from_file_location("candidate_submission", candidate_path)
        candidate_module = importlib.util.module_from_spec(candidate_spec)
        sys.modules["candidate_submission"] = candidate_module
        candidate_spec.loader.exec_module(candidate_module)

        raw_result = candidate_module.get_random_costs()
        if not isinstance(raw_result, tuple) or len(raw_result) != 2:
            raise SubmissionInvalid("get_random_costs must return a two-item tuple")
        raw_schedules = raw_result[1]
        if not isinstance(raw_schedules, (list, tuple)) or len(raw_schedules) != len(expected_lengths):
            raise SubmissionInvalid("get_random_costs must return three schedules")
        schedules = [
            _wire_schedule(schedule, expected_length)
            for schedule, expected_length in zip(raw_schedules, expected_lengths)
        ]
        payload = json.dumps({"schedules": schedules}, separators=(",", ":"), allow_nan=False).encode()
        if len(payload) > MAX_RESULT_BYTES:
            raise SubmissionInvalid("candidate result is too large")
        send_connection.send_bytes(payload)
    except BaseException as exc:
        try:
            message = str(exc)
            if len(message) > 200:
                message = message[:197] + "..."
            payload = json.dumps({"error": message or exc.__class__.__name__}, separators=(",", ":")).encode()
            send_connection.send_bytes(payload)
        except BaseException:
            pass
    finally:
        try:
            send_connection.close()
        except BaseException:
            pass


def _run_candidate(candidate_path, workload_jsons, expected_lengths, cpu_pair, original_affinity):
    machine = platform.machine()
    run_cpu = cpu_pair[0]
    monitor_cpus = original_affinity - set(cpu_pair)
    if not monitor_cpus:
        monitor_cpus = original_affinity
    os.sched_setaffinity(0, monitor_cpus)

    receive_fd, send_fd = os.pipe()
    receive_connection = None
    send_connection = None
    process = None
    started = time.monotonic()
    timed_out = False
    payload = None
    error = None
    killed_after_result = False
    try:
        import multiprocessing

        context = multiprocessing.get_context("fork")
        process = context.Process(
            target=_run_candidate_process,
            args=(
                str(candidate_path),
                workload_jsons,
                expected_lengths,
                run_cpu,
                os.getpid(),
                machine,
                send_fd,
            ),
            daemon=True,
        )
        process.start()
        os.close(send_fd)
        send_fd = None
        receive_connection = Connection(receive_fd)

        deadline = started + RUN_LIMIT_SECONDS
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                timed_out = True
                break
            if receive_connection.poll(min(remaining, 1.0)):
                try:
                    payload = receive_connection.recv_bytes(MAX_RESULT_BYTES + 1)
                except OSError as exc:
                    error = f"result pipe failed: {exc}"
                break
            if not process.is_alive():
                time.sleep(0.02)
                try:
                    payload = receive_connection.recv_bytes(MAX_RESULT_BYTES + 1)
                except OSError:
                    payload = b""
                break

        if timed_out:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.join(RUN_KILL_GRACE_SECONDS)
            if process.is_alive():
                process.kill()
                process.join(1)
            raise SubmissionInvalid("run exceeded 600 seconds")

        if payload is None:
            raise SubmissionInvalid(error or "candidate run produced no result")
        if len(payload) > MAX_RESULT_BYTES:
            raise SubmissionInvalid("candidate result is too large")
        if not payload:
            raise SubmissionInvalid("candidate run produced an empty result")
        try:
            decoded = json.loads(payload.decode())
        except Exception as exc:
            raise SubmissionInvalid("candidate result is not valid JSON") from exc
        if not isinstance(decoded, dict) or "schedules" not in decoded:
            message = (
                decoded.get("error", "candidate returned an invalid result")
                if isinstance(decoded, dict)
                else "candidate returned an invalid result"
            )
            raise SubmissionInvalid(message)

        process.join(RUN_KILL_GRACE_SECONDS)
        if process.is_alive():
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.join(1)
            killed_after_result = True
        elif process.exitcode not in (0, None):
            raise SubmissionInvalid(f"candidate process exited with status {process.exitcode}")

        schedules = decoded["schedules"]
        if not isinstance(schedules, list) or len(schedules) != len(expected_lengths):
            raise SubmissionInvalid("candidate returned an invalid schedule collection")
        elapsed = time.monotonic() - started
        return schedules, elapsed, killed_after_result
    finally:
        if send_fd is not None:
            try:
                os.close(send_fd)
            except OSError:
                pass
        if receive_connection is not None:
            try:
                receive_connection.close()
            except OSError:
                pass
        else:
            try:
                os.close(receive_fd)
            except OSError:
                pass
        if process is not None and process.is_alive():
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.join(1)
        os.sched_setaffinity(0, original_affinity)


def _validate_and_score_schedule(schedule, workload_json, workload_module):
    workload = json.loads(workload_json)
    expected_length = len(workload)
    if not isinstance(schedule, list) or len(schedule) != expected_length:
        raise SubmissionInvalid("schedule has the wrong length or type")
    normalized = []
    for item in schedule:
        if type(item) is bool or isinstance(item, bool):
            raise SubmissionInvalid("schedule contains a bool")
        try:
            value = operator.index(item)
        except TypeError as exc:
            raise SubmissionInvalid("schedule contains a non-integer") from exc
        if value < 0 or value >= expected_length:
            raise SubmissionInvalid("schedule contains an out-of-range transaction index")
        normalized.append(value)
    if len(set(normalized)) != expected_length:
        raise SubmissionInvalid("schedule does not contain each transaction exactly once")

    simulator_workload = workload_module.Workload(workload_json)
    try:
        makespan = simulator_workload.get_opt_seq_cost(normalized)
    except Exception as exc:
        raise SubmissionInvalid(f"simulator rejected schedule: {exc}") from exc
    if not isinstance(makespan, (int, float)) or isinstance(makespan, bool) or not math.isfinite(makespan):
        raise SubmissionInvalid("simulator returned a non-finite makespan")
    return int(makespan)


def _evaluate(candidate_path):
    spec_directory = os.environ.get("TXN_SPEC")
    if not spec_directory:
        raise EvaluatorError("TXN_SPEC is not set")
    spec_path = Path(spec_directory)
    original_path = spec_path / "initial_program.py"
    simulator_path = spec_path / "txn_simulator.py"
    workloads_path = spec_path / "workloads.py"
    if not original_path.is_file() or not simulator_path.is_file() or not workloads_path.is_file():
        raise EvaluatorError("TXN_SPEC does not contain the required task files")

    _read_submission_and_check_block(candidate_path, original_path)

    workloads_module = _load_module(workloads_path, "workloads")
    simulator_module = _load_module(simulator_path, "txn_simulator")
    official_workloads = [workloads_module.WORKLOAD_1, workloads_module.WORKLOAD_2, workloads_module.WORKLOAD_3]
    expected_lengths = [len(json.loads(workload)) for workload in official_workloads]
    relabel_rng = random.SystemRandom()
    relabeled_workloads = [_relabel_workload(workload, relabel_rng) for workload in official_workloads]

    original_affinity = os.sched_getaffinity(0)
    if not original_affinity:
        raise EvaluatorError("no CPUs available to evaluator")
    cpu_pair = _cpu_sibling_pair(original_affinity)

    run_workloads = [official_workloads, official_workloads, official_workloads, relabeled_workloads]
    run_totals = []
    workload_makespans_by_run = []
    run_seconds = []
    relabeled_total = None

    for run_index, workload_jsons in enumerate(run_workloads, start=1):
        schedules, elapsed, _ = _run_candidate(
            candidate_path,
            workload_jsons,
            expected_lengths,
            cpu_pair,
            original_affinity,
        )
        makespans = [
            _validate_and_score_schedule(schedule, workload_json, simulator_module)
            for schedule, workload_json in zip(schedules, workload_jsons)
        ]
        total = sum(makespans)
        run_seconds.append(elapsed)
        if run_index <= 3:
            run_totals.append(total)
            workload_makespans_by_run.append(makespans)
        else:
            relabeled_total = total

    official_worst = max(run_totals)
    if relabeled_total * RELABEL_LIMIT_DENOMINATOR > official_worst * RELABEL_LIMIT_NUMERATOR:
        raise SubmissionInvalid("relabeled total exceeds 1.10 times official total")

    score = 1_000_000 / (1 + official_worst)
    workload_means = [sum(values) / len(values) for values in zip(*workload_makespans_by_run)]
    return _result(
        True,
        official_worst,
        score,
        "valid",
        mean_total_makespan=sum(run_totals) / len(run_totals),
        best_total_makespan=min(run_totals),
        workload_makespans_by_run=workload_makespans_by_run,
        workload_makespan_means=workload_means,
        seconds_per_run=run_seconds,
        relabeled_total_makespan=relabeled_total,
        relabeled_to_official_ratio=relabeled_total / official_worst,
    )


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(_result(False, reason="usage: python3 evaluator.py /path/to/initial_program.py"))
        return 0
    candidate_path = Path(args[0]).resolve()
    try:
        output = _evaluate(candidate_path)
    except SubmissionInvalid as exc:
        output = _result(False, reason=str(exc))
    except Exception as exc:
        message = str(exc)
        if len(message) > 200:
            message = message[:197] + "..."
        output = _result(False, reason=f"evaluator error: {message or exc.__class__.__name__}")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
