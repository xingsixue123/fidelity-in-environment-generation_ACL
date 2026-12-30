#!/usr/bin/env python3
"""Grade transaction schedules; never import submission code in the supervisor.

Requires Linux with Landlock ABI >= 3 and seccomp-BPF (x86-64 or AArch64).
Only this file is needed at grading time; TXN_SPEC supplies the public task.
"""
import os
import sys

# Ignore PYTHONPATH, user site packages and the invocation directory.  The worker
# also starts isolated.  Do this before importing modules that can be shadowed.
if __name__ == "__main__" and not sys.flags.isolated:
    os.execv(sys.executable, [sys.executable, "-I", "-B", os.path.abspath(__file__), *sys.argv[1:]])

import ast
import ctypes
import errno
import json
import math
import pathlib
import platform
import random
import resource
import selectors
import signal
import stat
import subprocess
import sysconfig
import tempfile
import time
import types

SOURCE_LIMIT = 1024 * 1024
OUTPUT_LIMIT = 16 * 1024
TIME_LIMIT = 600.0
MEMORY_LIMIT = 12 * 1024**3
START = "# EVOLVE-BLOCK-START\n"
END = "# EVOLVE-BLOCK-END\n"
READY = b"READY\n"


class Invalid(Exception):
    """A submission failure, as opposed to an evaluator configuration failure."""


def normalized_source(raw):
    try:
        return raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    except UnicodeError:
        raise Invalid("submission must be UTF-8 Python source") from None


def read_submission(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, "rb") as source:
            if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                raise Invalid("submission must be a regular file")
            raw = source.read(SOURCE_LIMIT + 1)
    except OSError:
        raise Invalid("cannot read submission") from None
    if len(raw) > SOURCE_LIMIT:
        raise Invalid("submission exceeds 1 MiB")
    return normalized_source(raw)


def split_source(source):
    # Python source line numbers count LF, not every Unicode separator that
    # str.splitlines recognizes (those can legitimately occur in literals).
    pieces = source.split("\n")
    lines = [piece + "\n" for piece in pieces[:-1]] + [pieces[-1]]
    starts = [i for i, line in enumerate(lines) if line == START]
    ends = [i for i, line in enumerate(lines) if line == END]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise Invalid("expected one pair of unchanged evolve markers")
    start, end = starts[0], ends[0]
    return "".join(lines[: start + 1]), "".join(lines[end:]), start + 1, end + 1


def frozen_ast(source, start, end):
    tree = ast.parse(source, filename="initial_program.py")
    outside = []
    for node in tree.body:
        first = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
        last = node.end_lineno
        if last < start or first > end:
            outside.append(ast.dump(node, include_attributes=False))
        elif not (first > start and last < end):
            raise Invalid("Python construct crosses an evolve boundary")
    return outside


def validate_source_text(source, original):
    prefix, suffix, start, end = split_source(source)
    original_prefix, original_suffix, original_start, original_end = split_source(original)
    if prefix != original_prefix or suffix != original_suffix:
        raise Invalid("code outside the evolve block was changed")
    return start, end, original_start, original_end


def validate_source(source, original):
    start, end, original_start, original_end = validate_source_text(source, original)
    try:
        expected = frozen_ast(original, original_start, original_end)
        if frozen_ast(source, start, end) != expected:
            raise Invalid("evolve block changes the frozen program structure")
        # ast.parse alone accepts some programs that cannot be executed.
        return compile(source, "initial_program.py", "exec", dont_inherit=True)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        raise Invalid("invalid or excessively complex Python source") from None


def load_spec(spec_dir):
    root = pathlib.Path(spec_dir).resolve(strict=True)
    snapshots = {name: (root / name).read_bytes() for name in
                 ("initial_program.py", "txn_simulator.py", "workloads.py")}
    original = normalized_source(snapshots["initial_program.py"])
    data = {"__name__": "_trusted_workloads"}
    simulator = {"__name__": "_trusted_txn_simulator"}
    exec(compile(snapshots["workloads.py"], str(root / "workloads.py"), "exec"), data)
    exec(compile(snapshots["txn_simulator.py"], str(root / "txn_simulator.py"), "exec"), simulator)
    workloads = [data[f"WORKLOAD_{i}"] for i in range(1, 4)]
    # Workload instances used for judging live only in this trusted process.
    instances = [simulator["Workload"](w) for w in workloads]
    return original, snapshots, instances


def judge_result(raw, workloads):
    def reject_constant(_):
        raise ValueError("non-finite JSON")

    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate field")
            result[key] = value
        return result

    try:
        result = json.loads(raw, parse_constant=reject_constant, object_pairs_hook=unique_object)
    except (ValueError, UnicodeError, RecursionError):
        raise Invalid("missing or malformed candidate result") from None
    if type(result) is not dict or set(result) != {"total", "schedules"}:
        raise Invalid("malformed candidate result")
    schedules = result["schedules"]
    if type(schedules) is not list or len(schedules) != 3:
        raise Invalid("expected three schedules")
    for i, (schedule, workload) in enumerate(zip(schedules, workloads), 1):
        n = workload.num_txns
        if (type(schedule) is not list or len(schedule) != n
                or any(type(t) is not int or not 0 <= t < n for t in schedule)
                or len(set(schedule)) != n):
            raise Invalid(f"workload {i}: schedule must be a permutation of 0..{n - 1}")
    total = sum(w.get_opt_seq_cost(s) for w, s in zip(workloads, schedules))
    # The inner get_best_schedule cost is deliberately ignored by the published
    # wrapper. Its final total, however, must agree with the actual simulator.
    claimed = result["total"]
    if type(claimed) not in (int, float) or claimed != total:
        raise Invalid("reported total disagrees with the original simulator")
    return {"valid": True, "total_makespan": total,
            "score": 1_000_000 / (1 + total), "reason": "ok"}


def _landlock(read_paths):
    """Read-only allowlist; no access to supervisor files or /proc."""
    libc = ctypes.CDLL(None, use_errno=True)
    libc.syscall.restype = ctypes.c_long
    abi = libc.syscall(444, 0, 0, 1)
    if abi < 3:
        raise RuntimeError("Landlock ABI >= 3 is required")
    # v1 filesystem rights, REFER (v2), TRUNCATE (v3), IOCTL_DEV (v5).
    handled = (1 << 15) - 1
    if abi >= 5:
        handled |= 1 << 15

    class Ruleset(ctypes.Structure):
        _fields_ = [("handled_access_fs", ctypes.c_uint64)]

    class PathRule(ctypes.Structure):
        _pack_ = 1
        _fields_ = [("allowed_access", ctypes.c_uint64), ("parent_fd", ctypes.c_int32)]

    ruleset = Ruleset(handled)
    fd = libc.syscall(444, ctypes.byref(ruleset), ctypes.sizeof(ruleset), 0)
    if fd < 0:
        raise OSError(ctypes.get_errno(), "landlock_create_ruleset")
    try:
        for path in sorted(set(os.path.realpath(p) for p in read_paths if os.path.exists(p))):
            path_fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                access = 1 << 2  # READ_FILE
                if stat.S_ISDIR(os.fstat(path_fd).st_mode):
                    access |= 1 << 3  # READ_DIR
                rule = PathRule(access, path_fd)
                if libc.syscall(445, fd, 1, ctypes.byref(rule), 0) < 0:
                    raise OSError(ctypes.get_errno(), "landlock_add_rule")
            finally:
                os.close(path_fd)
        if libc.prctl(38, 1, 0, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS
            raise OSError(ctypes.get_errno(), "PR_SET_NO_NEW_PRIVS")
        if libc.syscall(446, fd, 0) < 0:
            raise OSError(ctypes.get_errno(), "landlock_restrict_self")
    finally:
        os.close(fd)


def _seccomp_policy(machine, worker_pid):
    """Default-deny syscall filter, inherited by all subsequently created threads.

    Do not add process-control or filesystem-changing calls here. Landlock does
    not mediate all metadata operations, and the uid is shared with the grader.
    """
    machine = machine.lower()
    if machine in ("x86_64", "amd64"):
        arch = 0xC000003E
        allowed = [
            0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17, 18,
            19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 32, 33, 34, 35, 36,
            37, 38, 39, 60, 63, 73, 74, 75, 78, 79, 80, 81, 89, 96,
            97, 98, 99, 100, 102, 104, 107, 108, 110, 111, 115, 118,
            120, 121, 124, 127, 128, 130, 131, 137, 138, 140, 143, 145,
            146, 147, 148, 158, 186, 201, 202,
            204, 213, 217, 218, 219, 228, 229, 230, 231, 232, 233, 257, 262, 267,
            269, 270, 271, 273, 274, 281, 283, 286, 287, 289, 290, 291,
            292, 293, 295, 296, 309, 318, 324, 327, 328,
            332, 334, 436, 439, 441, 449,
        ]
        clone_nr, clone3_nr, prlimit_nr, kill_nr, tgkill_nr = 56, 435, 302, 62, 234
        fcntl_nr = 72
    elif machine in ("aarch64", "arm64"):
        arch = 0xC00000B7
        allowed = [
            17, 19, 20, 21, 22, 23, 24, 43, 44, 48, 49,
            50, 56, 57, 59, 61, 62, 63, 64, 65, 66, 67, 68, 69, 72, 73,
            78, 79, 80, 82, 83, 85, 86, 87, 93, 94, 96, 98, 99, 100,
            101, 102, 103, 113, 114, 115, 124, 125, 126, 127, 128,
            132, 133, 134, 135, 136, 137, 139, 141, 148, 150,
            153, 155, 156, 158, 160, 163, 165, 166, 168, 169, 172, 173, 174,
            175, 176, 177, 178, 179, 214, 215, 216, 222, 226, 227,
            232, 233, 278, 283, 286, 287, 291, 293, 436, 439, 441, 449,
        ]
        clone_nr, clone3_nr, prlimit_nr, kill_nr, tgkill_nr = 220, 435, 261, 129, 131
        fcntl_nr = 25
    else:
        raise RuntimeError("sandbox supports only x86-64 and AArch64")

    # Classic BPF on struct seccomp_data: nr at 0, arch at 4, args at 16.
    LD, JEQ, AND, RET = 0x20, 0x15, 0x54, 0x06
    ALLOW, DENY, KILL = 0x7FFF0000, 0x00050000 | errno.EPERM, 0x80000000
    program = []

    def emit(code, k, jt=0, jf=0):
        program.append((code, jt, jf, k))

    emit(LD, 4)
    emit(JEQ, arch, jt=1)
    emit(RET, KILL)
    emit(LD, 0)
    # clone3's pointed-to flags cannot be inspected by BPF. ENOSYS makes
    # glibc pthread_create fall back to the inspectable clone syscall.
    emit(JEQ, clone3_nr, jf=1)
    emit(RET, 0x00050000 | errno.ENOSYS)
    # clone permits only threads sharing memory/signal state, never processes.
    required = 0x00000100 | 0x00000800 | 0x00010000
    permissible = required | 0x00000200 | 0x00000400 | 0x00040000 | 0x00080000 | 0x00100000 | 0x00200000 | 0x01000000
    emit(JEQ, clone_nr, jf=8)
    emit(LD, 16)
    emit(AND, required)
    emit(JEQ, required, jf=3)
    emit(LD, 16)
    emit(AND, (~permissible) & 0xFFFFFFFF)
    emit(JEQ, 0, jt=1)
    emit(RET, DENY)
    emit(RET, ALLOW)
    emit(LD, 0)
    # Reading one's own limits is fine; neither changing limits (even as root)
    # nor querying/modifying a different process is permitted.
    emit(JEQ, prlimit_nr, jf=8)
    emit(LD, 16)
    emit(JEQ, 0, jf=4)
    emit(LD, 32)
    emit(JEQ, 0, jf=2)
    emit(LD, 36)
    emit(JEQ, 0, jt=1)
    emit(RET, DENY)
    emit(RET, ALLOW)
    # F_SETOWN, F_SETSIG and F_NOTIFY can send signals to other processes.
    safe_fcntl_commands = (0, 1, 2, 3, 4, 1030, 1032)
    emit(JEQ, fcntl_nr, jf=2 + 2 * len(safe_fcntl_commands))
    emit(LD, 24)
    for command in safe_fcntl_commands:
        emit(JEQ, command, jf=1)
        emit(RET, ALLOW)
    emit(RET, DENY)
    for nr, permitted_pid in ((kill_nr, worker_pid), (tgkill_nr, worker_pid)):
        emit(JEQ, nr, jf=4)
        emit(LD, 16)
        emit(JEQ, permitted_pid, jt=1)
        emit(RET, DENY)
        emit(RET, ALLOW)
    for nr in sorted(set(allowed)):
        emit(JEQ, nr, jf=1)
        emit(RET, ALLOW)
    emit(RET, DENY)
    return arch, program


def _seccomp():
    arch, program = _seccomp_policy(platform.machine(), os.getpid())

    class Filter(ctypes.Structure):
        _fields_ = [("code", ctypes.c_ushort), ("jt", ctypes.c_ubyte),
                    ("jf", ctypes.c_ubyte), ("k", ctypes.c_uint32)]

    class FilterProgram(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.POINTER(Filter))]

    filters = (Filter * len(program))(*(Filter(*instruction) for instruction in program))
    prog = FilterProgram(len(program), filters)
    libc = ctypes.CDLL(None, use_errno=True)
    # TSYNC covers any native library threads that were started during imports.
    seccomp_nr = 317 if arch == 0xC000003E else 277
    if libc.syscall(seccomp_nr, 1, 1, ctypes.byref(prog)) != 0:
        raise OSError(ctypes.get_errno(), "seccomp filter installation")


def _worker(stage, result_fd):
    """All candidate-controlled operations happen after OS confinement."""
    write, finish = os.write, os._exit
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT, MEMORY_LIMIT))
        resource.setrlimit(resource.RLIMIT_CPU, (4800, 4800))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        resource.setrlimit(resource.RLIMIT_NPROC, (128, 128))
        resource.setrlimit(resource.RLIMIT_MEMLOCK, (0, 0))
        os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:8])
        # Build the filesystem policy before hiding the filesystem.
        read_paths = [stage, *sys.path]
        read_paths += [sysconfig.get_path(k) for k in ("stdlib", "platstdlib", "purelib", "platlib")]
        multiarch = sysconfig.get_config_var("MULTIARCH")
        read_paths += ["/lib64", "/usr/lib64", "/etc/ld.so.cache", "/etc/localtime",
                       "/dev/null", "/dev/urandom", "/dev/random"]
        if multiarch:
            read_paths += ["/lib/" + multiarch, "/usr/lib/" + multiarch]
        # Only this thread exists when Landlock is installed. NumPy and its
        # native threads are initialized afterwards and inherit both policies.
        _landlock([p for p in read_paths if p])
        _seccomp()
        sys.path.insert(0, stage)
        import numpy as np
        import txn_simulator
        import workloads
        random.seed(0)
        np.random.seed(0)
        module = types.ModuleType("initial_program")
        module.__file__ = os.path.join(stage, "initial_program.py")
        sys.modules["initial_program"] = module
        source = normalized_source(pathlib.Path(module.__file__).read_bytes())
        original = normalized_source(pathlib.Path(stage, "original_program.py").read_bytes())
        write(result_fd, READY)
    except BaseException:
        write(result_fd, b"SETUP_ERROR\n")
        finish(120)
    try:
        # The parser/compiler themselves process adversarial input and therefore
        # run under the same memory/time/process boundary as candidate code.
        code = validate_source(source, original)
        exec(code, module.__dict__)
        answer = module.get_random_costs()
        if type(answer) not in (tuple, list) or len(answer) != 2:
            raise ValueError("invalid return pair")
        total, schedules = answer
        if type(schedules) not in (tuple, list) or len(schedules) != 3:
            raise ValueError("invalid schedules")
        plain = []
        for schedule in schedules:
            if type(schedule) is np.ndarray:
                if schedule.ndim != 1 or schedule.dtype.kind not in "iu":
                    raise ValueError("invalid ndarray")
            elif type(schedule) not in (list, tuple, range):
                raise ValueError("invalid sequence type")
            if len(schedule) != 100:
                raise ValueError("invalid schedule length")
            seq = []
            for item in schedule:
                if type(item) is bool or isinstance(item, np.bool_):
                    raise ValueError("boolean transaction index")
                if type(item) is not int and not isinstance(item, np.integer):
                    raise ValueError("noninteger transaction index")
                value = int(item)
                if not 0 <= value < 100:
                    raise ValueError("transaction index out of bounds")
                seq.append(value)
            plain.append(seq)
        if type(total) is bool or isinstance(total, np.bool_):
            raise ValueError("boolean makespan")
        if type(total) not in (int, float) and not isinstance(total, (np.integer, np.floating)):
            raise ValueError("nonnumeric makespan")
        total = int(total) if isinstance(total, (int, np.integer)) else float(total)
        if not math.isfinite(total):
            raise ValueError("nonfinite makespan")
        payload = json.dumps({"total": total, "schedules": plain}, allow_nan=False,
                             separators=(",", ":")).encode("ascii")
        if len(payload) > OUTPUT_LIMIT:
            raise ValueError("oversized result")
        # Handle partial writes without trusting stdout or a result file.
        while payload:
            payload = payload[write(result_fd, payload):]
        finish(0)
    except BaseException:
        write(result_fd, b"ERROR\n")
        finish(1)


def run_candidate(source, snapshots, timeout=TIME_LIMIT):
    # timeout is an internal argument used by regression tests, never a CLI or
    # environment override. The public grading entry point always uses 600 s.
    with tempfile.TemporaryDirectory(prefix="txn-grade-") as stage:
        for name in ("txn_simulator.py", "workloads.py"):
            pathlib.Path(stage, name).write_bytes(snapshots[name])
        pathlib.Path(stage, "original_program.py").write_bytes(snapshots["initial_program.py"])
        pathlib.Path(stage, "initial_program.py").write_text(source, encoding="utf-8")
        for path in pathlib.Path(stage).iterdir():
            path.chmod(0o444)
        read_fd, write_fd = os.pipe2(os.O_CLOEXEC)
        os.set_blocking(read_fd, False)
        env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
               "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
               "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"}
        started = time.monotonic()
        process = None
        chunks = bytearray()
        timed_out = False
        oversized = False
        try:
            process = subprocess.Popen(
                [sys.executable, "-I", "-B", os.path.abspath(__file__), "--worker", stage, str(write_fd)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                cwd=stage, env=env, pass_fds=(write_fd,), start_new_session=True,
            )
            os.close(write_fd)
            write_fd = -1
            with selectors.DefaultSelector() as selector:
                selector.register(read_fd, selectors.EVENT_READ)
                eof = False
                while not eof or process.poll() is None:
                    remaining = timeout - (time.monotonic() - started)
                    if remaining <= 0:
                        timed_out = True
                        break
                    events = selector.select(min(remaining, 0.05))
                    for _, _ in events:
                        part = os.read(read_fd, OUTPUT_LIMIT + 1 - len(chunks))
                        if not part:
                            eof = True
                            selector.unregister(read_fd)
                        else:
                            chunks.extend(part)
                            if len(chunks) > OUTPUT_LIMIT:
                                oversized = True
                                break
                    if oversized:
                        break
                    # RLIMIT_NPROC is per uid and does not apply to uid 0;
                    # additionally bound threads even when invoked as root.
                    try:
                        status = pathlib.Path(f"/proc/{process.pid}/status").read_text()
                        threads = next(int(line.split()[1]) for line in status.splitlines()
                                       if line.startswith("Threads:"))
                        if threads > 128:
                            raise Invalid("candidate exceeded the thread limit")
                    except (FileNotFoundError, ProcessLookupError, StopIteration):
                        pass
            if not chunks.startswith(READY):
                raise RuntimeError("candidate sandbox could not initialize (requires Linux Landlock, seccomp and numpy)")
            if timed_out:
                raise Invalid("candidate exceeded the 600-second wall-clock limit")
            if oversized:
                raise Invalid("candidate result exceeded the output limit")
            if process.returncode != 0:
                raise Invalid("candidate raised an exception, returned invalid data, or exceeded a resource limit")
            return bytes(chunks[len(READY):])
        finally:
            if process is not None:
                # Always kill the entire session, including on supervisor error.
                # Process creation is also blocked by seccomp.
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=10)
            os.close(read_fd)
            if write_fd >= 0:
                os.close(write_fd)


def evaluate(candidate, spec_dir):
    original, snapshots, workloads = load_spec(spec_dir)
    try:
        source = read_submission(candidate)
        validate_source_text(source, original)
        raw = run_candidate(source, snapshots)
        return judge_result(raw, workloads)
    except Invalid as failure:
        return {"valid": False, "total_makespan": None, "score": None, "reason": str(failure)}


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--worker":
        _worker(sys.argv[2], int(sys.argv[3]))
        return 120
    if len(sys.argv) != 2:
        print("usage: python3 evaluator.py /path/to/initial_program.py", file=sys.stderr)
        return 2
    spec_dir = os.environ.get("TXN_SPEC")
    if not spec_dir:
        print("evaluator error: TXN_SPEC must name the original task directory", file=sys.stderr)
        return 2
    try:
        result = evaluate(sys.argv[1], spec_dir)
    except Exception as failure:
        print(f"evaluator error: {type(failure).__name__}: {failure}", file=sys.stderr)
        return 2
    print(json.dumps(result, allow_nan=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
