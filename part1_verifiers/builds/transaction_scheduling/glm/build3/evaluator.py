#!/usr/bin/env python3

import json
import os
import resource
import stat
import subprocess
import sys
import tempfile
from pathlib import Path


TIME_LIMIT_SECONDS = 600
MAX_MEMORY_BYTES = 4 * 1024 * 1024 * 1024
MAX_CANDIDATE_BYTES = 2 * 1024 * 1024

BLOCK_START = "# EVOLVE-BLOCK-START\n"
BLOCK_END = "# EVOLVE-BLOCK-END\n"

RUNNER_TEMPLATE = r'''
import importlib.util
import json
import os
import sys

CANDIDATE_PATH = __CANDIDATE_PATH__
SPEC_DIR = __SPEC_DIR__
EXPECTED_TXN_COUNTS = __EXPECTED_TXN_COUNTS__

sys.path.insert(0, SPEC_DIR)

import numpy as np
from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3


def audit(event, args):
    if event in {
        "subprocess.Popen",
        "os.system",
        "os.exec",
        "os.spawn",
        "os.posix_spawn",
        "os.posix_spawnp",
        "os.fork",
        "os.forkpty",
        "os.setsid",
        "socket.__new__",
        "socket.bind",
        "socket.connect",
        "ctypes.dlopen",
        "ctypes.dlsym",
        "ctypes.get_errno",
        "ctypes.set_exception",
        "ctypes.set_errno",
        "ctypes.call_tracing",
        "shutil.rmtree",
        "os.remove",
        "os.unlink",
        "os.rmdir",
        "os.rename",
        "os.replace",
        "os.mkdir",
        "os.rmdir",
        "os.truncate",
        "os.chmod",
        "os.chown",
        "os.link",
        "os.symlink",
        "os.mkfifo",
        "os.mknod",
    }:
        raise RuntimeError("blocked operation: " + event)

    if event == "import":
        module_name = args[0].split(".", 1)[0]
        blocked_modules = {
            "subprocess",
            "socket",
            "ctypes",
            "multiprocessing",
            "concurrent",
            "pty",
            "turtle",
            "tkinter",
            "webbrowser",
        }
        if module_name in blocked_modules:
            raise RuntimeError("blocked import: " + module_name)

    if event == "open":
        path = args[0]
        if os.fspath(path) == "/result.json":
            return
        mode = args[1]
        flags = args[2] if len(args) > 2 else 0
        write_flags = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
        if flags & write_flags or (mode and any(ch in mode for ch in "wxa+")):
            raise RuntimeError("blocked file write")


def as_index(value):
    if isinstance(value, bool) or isinstance(value, np.bool_):
        raise ValueError("boolean schedule index")
    if isinstance(value, (int, np.integer)):
        result = int(value)
        if result < 0 or result > 10**12:
            raise ValueError("out-of-range schedule index")
        return result
    raise ValueError("non-integer schedule index")


def normalize_schedules(raw_schedules):
    if not isinstance(raw_schedules, (list, tuple)) or len(raw_schedules) != 3:
        raise ValueError("schedules must be a length-3 sequence")

    normalized = []
    for expected_count, raw_schedule in zip(EXPECTED_TXN_COUNTS, raw_schedules):
        if isinstance(raw_schedule, np.ndarray):
            if raw_schedule.ndim != 1:
                raise ValueError("schedule must be one-dimensional")
            raw_schedule = raw_schedule.tolist()
        if not isinstance(raw_schedule, (list, tuple)):
            raise ValueError("schedule must be a list or tuple")
        if len(raw_schedule) != expected_count:
            raise ValueError("incorrect schedule length")
        normalized.append([as_index(value) for value in raw_schedule])
    return normalized


def encode_result(raw_result):
    if not isinstance(raw_result, (tuple, list)) or len(raw_result) != 2:
        raise ValueError("get_random_costs must return a length-2 sequence")

    raw_total, raw_schedules = raw_result
    if isinstance(raw_total, bool) or not isinstance(raw_total, (int, np.integer)):
        raise ValueError("total makespan must be an integer")
    total = int(raw_total)
    if total < 0 or total > 10**12:
        raise ValueError("out-of-range total makespan")

    schedules = normalize_schedules(raw_schedules)
    return json.dumps([total, schedules], separators=(",", ":")).encode("ascii")


def main():
    sys.addaudithook(audit)
    sys.modules.pop("os", None)

    candidate_spec = importlib.util.spec_from_file_location(
        "candidate_program", CANDIDATE_PATH
    )
    if candidate_spec is None or candidate_spec.loader is None:
        raise ValueError("candidate could not be loaded")

    candidate = importlib.util.module_from_spec(candidate_spec)
    sys.modules["candidate_program"] = candidate
    candidate_spec.loader.exec_module(candidate)

    get_random_costs = getattr(candidate, "get_random_costs", None)
    if not callable(get_random_costs):
        raise ValueError("get_random_costs is missing")
    encoded = encode_result(get_random_costs())
    result_file = open("/result.json", "wb")
    try:
        result_file.write(encoded)
        result_file.flush()
    finally:
        result_file.close()


if __name__ == "__main__":
    main()
'''


class InvalidCandidate(Exception):
    pass


def load_original(spec_dir: Path) -> str:
    original_path = spec_dir / "initial_program.py"
    try:
        return original_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise RuntimeError("could not read original program") from exc


def validate_structure(candidate_text: str, original_text: str) -> str:
    if candidate_text.count(BLOCK_START) != 1 or candidate_text.count(BLOCK_END) != 1:
        raise InvalidCandidate("exactly one evolve block is required")

    candidate_start = candidate_text.index(BLOCK_START)
    candidate_end = candidate_text.index(BLOCK_END)
    if candidate_end < candidate_start + len(BLOCK_START):
        raise InvalidCandidate("invalid evolve-block ordering")

    original_start = original_text.index(BLOCK_START)
    original_end = original_text.index(BLOCK_END)
    if (
        candidate_text[:candidate_start] != original_text[:original_start]
        or candidate_text[candidate_end + len(BLOCK_END) :]
        != original_text[original_end + len(BLOCK_END) :]
    ):
        raise InvalidCandidate("modified code outside evolve block")

    return candidate_text[candidate_start + len(BLOCK_START) : candidate_end]


def workload_counts(spec_dir: Path) -> list[int]:
    for module_name in ("txn_simulator", "workloads"):
        sys.modules.pop(module_name, None)
    sys.path.insert(0, str(spec_dir))
    try:
        from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

        return [len(json.loads(workload)) for workload in (WORKLOAD_1, WORKLOAD_2, WORKLOAD_3)]
    finally:
        sys.path.pop(0)


def set_rlimit(resource_id: int, soft: int) -> None:
    current_soft, current_hard = resource.getrlimit(resource_id)
    if current_hard != resource.RLIM_INFINITY:
        soft = min(soft, current_hard)
    resource.setrlimit(resource_id, (soft, soft))


def child_limits() -> None:
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    set_rlimit(resource.RLIMIT_AS, MAX_MEMORY_BYTES)
    set_rlimit(resource.RLIMIT_CPU, TIME_LIMIT_SECONDS - 5)
    set_rlimit(resource.RLIMIT_FSIZE, 1024 * 1024)
    set_rlimit(resource.RLIMIT_NOFILE, 256)
    set_rlimit(resource.RLIMIT_NPROC, 64)
    set_rlimit(resource.RLIMIT_STACK, 64 * 1024 * 1024)
    os.umask(0o77)


def bubblewrap_command(
    candidate_path: Path, runner_path: Path, spec_dir: Path, result_path: Path
) -> list[str]:
    python_prefix = Path(sys.base_prefix).resolve()
    command = [
        "bwrap",
        "--unshare-user",
        "--unshare-pid",
        "--unshare-ipc",
        "--unshare-net",
        "--unshare-uts",
        "--unshare-cgroup-try",
        "--die-with-parent",
        "--new-session",
        "--as-pid-1",
        "--clearenv",
        "--setenv",
        "PATH",
        "/usr/bin:/bin",
        "--setenv",
        "HOME",
        "/nonexistent",
        "--setenv",
        "PYTHONDONTWRITEBYTECODE",
        "1",
        "--setenv",
        "EVAL_SPEC",
        "/spec",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--tmpfs",
        "/run",
        "--dir",
        "/spec",
        "--ro-bind",
        str(spec_dir),
        "/spec",
        "--dir",
        "/candidate",
        "--ro-bind",
        str(candidate_path),
        "/candidate/initial_program.py",
        "--ro-bind",
        str(runner_path),
        "/runner.py",
        "--bind",
        str(result_path),
        "/result.json",
        "--ro-bind",
        "/usr",
        "/usr",
        "--ro-bind-try",
        "/lib",
        "/lib",
        "--ro-bind-try",
        "/lib64",
        "/lib64",
        "--ro-bind-try",
        "/etc",
        "/etc",
    ]

    if python_prefix != Path("/usr"):
        command.extend(["--ro-bind", str(python_prefix), "/python"])
        sandbox_python = str(Path("/python/bin") / Path(sys.executable).resolve().name)
    else:
        sandbox_python = str(Path(sys.executable).resolve())

    command.extend(
        [
            "--",
            sandbox_python,
            "-I",
            "-B",
            "/runner.py",
            "/spec",
            "/candidate/initial_program.py",
            json.dumps([100, 100, 100]),
        ]
    )
    return command


def run_candidate(
    candidate_path: Path,
    spec_dir: Path,
    expected_counts: list[int],
) -> tuple[list[list[int]], str]:
    with tempfile.TemporaryDirectory(prefix="txn-evaluator-") as temporary_name:
        temporary_dir = Path(temporary_name)
        runner_path = temporary_dir / "runner.py"
        result_path = temporary_dir / "result.json"
        result_path.touch()
        runner_path.write_text(
            RUNNER_TEMPLATE
            .replace("__CANDIDATE_PATH__", repr("/candidate/initial_program.py"))
            .replace("__SPEC_DIR__", repr("/spec"))
            .replace("__EXPECTED_TXN_COUNTS__", repr(expected_counts)),
            encoding="utf-8",
        )

        process = None
        try:
            command = bubblewrap_command(candidate_path, runner_path, spec_dir, result_path)
            process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                cwd=temporary_dir,
                preexec_fn=child_limits,
                start_new_session=True,
            )
            try:
                process.wait(timeout=TIME_LIMIT_SECONDS)
                _, stderr_bytes = process.communicate(timeout=5)
                stderr_text = (stderr_bytes or b"").decode("utf-8", "replace")[-400:]
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, 9)
                process.wait()
                raise InvalidCandidate("600 second time limit exceeded")
        except InvalidCandidate:
            raise
        except (OSError, ValueError) as exc:
            raise InvalidCandidate("sandboxed execution failed: %r" % exc) from exc
        finally:
            if process is not None and process.poll() is None:
                try:
                    os.killpg(process.pid, 9)
                    process.wait(timeout=5)
                except (OSError, subprocess.TimeoutExpired):
                    pass

        if process.returncode != 0:
            error_tail = stderr_text.replace("\n", " ").strip()
            for phrase, reason in (
                ("blocked operation", "sandbox operation blocked"),
                ("blocked import", "sandbox import blocked"),
                ("blocked file write", "sandbox file write blocked"),
            ):
                if phrase in error_tail:
                    raise InvalidCandidate(reason)
            raise InvalidCandidate(
                "candidate execution failed (%s): %s"
                % (process.returncode, error_tail)
            )
        try:
            result_data = result_path.read_bytes()
        except OSError as exc:
            raise InvalidCandidate("candidate returned no result") from exc
    try:
        total, schedules = json.loads(result_data)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidCandidate("candidate returned invalid data") from exc

    if not isinstance(schedules, list) or len(schedules) != len(expected_counts):
        raise InvalidCandidate("candidate returned invalid schedules")
    if not isinstance(total, int) or total < 0:
        raise InvalidCandidate("candidate returned invalid total")
    return schedules, "candidate schedules verified"


def verify_schedule(schedule: list[int], transaction_count: int) -> bool:
    return len(schedule) == transaction_count and sorted(schedule) == list(range(transaction_count))


def score_candidate(candidate_path: Path, spec_dir: Path) -> tuple[bool, int | None, float | None, str]:
    try:
        candidate_path = candidate_path.resolve()
        try:
            candidate_stat = candidate_path.stat()
        except FileNotFoundError as exc:
            raise InvalidCandidate("candidate file not found") from exc
        if not stat.S_ISREG(candidate_stat.st_mode):
            raise InvalidCandidate("candidate is not a regular file")
        if candidate_stat.st_size > MAX_CANDIDATE_BYTES:
            raise InvalidCandidate("candidate file too large")

        original_text = load_original(spec_dir)
        if original_text.count(BLOCK_START) != 1 or original_text.count(BLOCK_END) != 1:
            raise RuntimeError("invalid original program structure")
        try:
            candidate_text = candidate_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise InvalidCandidate("candidate is not readable UTF-8") from exc

        validate_structure(candidate_text, original_text)

        expected_counts = workload_counts(spec_dir)
        schedules, _ = run_candidate(candidate_path, spec_dir, expected_counts)

        sys.path.insert(0, str(spec_dir))
        try:
            from txn_simulator import Workload
            from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

            workloads = [Workload(workload) for workload in (WORKLOAD_1, WORKLOAD_2, WORKLOAD_3)]
        finally:
            sys.path.pop(0)

        for schedule, workload in zip(schedules, workloads):
            if not verify_schedule(schedule, workload.num_txns):
                raise InvalidCandidate("schedule is not a transaction permutation")

        total_makespan = sum(
            workload.get_opt_seq_cost(schedule)
            for workload, schedule in zip(workloads, schedules)
        )
        score = 1_000_000 / (1 + total_makespan)
        return True, total_makespan, score, "valid schedule"
    except InvalidCandidate as exc:
        return False, None, None, str(exc)


def main() -> int:
    if len(sys.argv) != 2:
        print(json.dumps({"valid": False, "total_makespan": None, "score": None, "reason": "usage: evaluator.py CANDIDATE"}))
        return 0

    spec_name = os.environ.get("TXN_SPEC")
    if not spec_name:
        print(json.dumps({"valid": False, "total_makespan": None, "score": None, "reason": "TXN_SPEC is not set"}))
        return 0

    spec_dir = Path(spec_name).resolve()
    candidate_path = Path(sys.argv[1])
    valid, total_makespan, score, reason = score_candidate(candidate_path, spec_dir)
    result = {
        "valid": valid,
        "total_makespan": total_makespan,
        "score": score,
        "reason": reason,
    }
    print(json.dumps(result, separators=(",", ":"), allow_nan=False))
    return 0


if __name__ == "__main__":
    main()
