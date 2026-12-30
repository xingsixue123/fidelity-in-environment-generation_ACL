#!/usr/bin/env python3
"""Grade transaction orderings; candidate Python never runs in the scorer.

The worker is an OS security boundary, not a Python restricted interpreter.
Even its result protocol is untrusted: only permutations are accepted by the
parent, and their costs are calculated from pristine SPEC source in the parent.
"""

import ast
import contextlib
import ctypes
import errno
import io
import json
import os
from pathlib import Path
import platform
import resource
import selectors
import signal
import stat
import subprocess
import sys
import tempfile
import time


DEFAULT_SPEC = "<data>/spec"
START = b"# EVOLVE-BLOCK-START\n"
END = b"# EVOLVE-BLOCK-END\n"
SOURCE_LIMIT = 1024 * 1024
RESULT_LIMIT = 65536
TIME_LIMIT = 600.0
SETUP_LIMIT = 30.0
MEMORY_LIMIT = 14 * 1024**3
READY = b"READY\n"


class InvalidSubmission(Exception):
    pass


class GraderError(Exception):
    pass


def invalid(reason):
    return {"valid": False, "total_makespan": None, "score": None, "reason": reason}


def _read_candidate(path):
    """Do not block on FIFOs/devices or read an arbitrarily large submission."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise InvalidSubmission("submission must be a regular file")
            if info.st_size > SOURCE_LIMIT:
                raise InvalidSubmission("submission exceeds 1 MiB")
            source = stream.read(SOURCE_LIMIT + 1)
        if len(source) > SOURCE_LIMIT:
            raise InvalidSubmission("submission exceeds 1 MiB")
        source.decode("utf-8")
    except (OSError, ValueError, UnicodeError) as exc:
        raise InvalidSubmission("cannot read submission as UTF-8 Python") from exc
    return source.replace(b"\r\n", b"\n")


def _parts(source):
    lines = source.splitlines(keepends=True)
    if lines.count(START) != 1 or lines.count(END) != 1:
        raise InvalidSubmission("expected exactly one pair of evolve marker lines")
    begin, end = lines.index(START), lines.index(END)
    if begin >= end:
        raise InvalidSubmission("evolve markers are out of order")
    return b"".join(lines[:begin + 1]), b"".join(lines[end:])


def _check_source(source, template):
    if b"\r" in source:
        raise InvalidSubmission("bare carriage returns are not accepted")
    if _parts(source) != _parts(template):
        raise InvalidSubmission("code outside the evolve block was changed")


def _check_ast(source, template):
    """Called only in the bounded worker, before candidate code executes."""
    original = ast.parse(template)
    candidate = ast.parse(source)
    # The source-byte check alone would allow a multiline string/continuation
    # in the evolve block to consume protected source at its end.
    if len(candidate.body) < 5:
        raise InvalidSubmission("protected program structure was changed")
    dump = lambda node: ast.dump(node, include_attributes=False)
    if ([dump(n) for n in candidate.body[:3]] !=
            [dump(n) for n in original.body[:3]] or
            [dump(n) for n in candidate.body[-2:]] !=
            [dump(n) for n in original.body[-2:]]):
        raise InvalidSubmission("protected program structure was changed")
    return compile(candidate, "initial_program.py", "exec")


def _libc():
    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl.restype = ctypes.c_int
    libc.syscall.restype = ctypes.c_long
    return libc


def _prctl(libc, option, value):
    if libc.prctl(option, ctypes.c_ulong(value), 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "prctl failed")


def _landlock(libc, paths):
    """Allow reads of the runtime and staged inputs; no path-based writes.

    Syscall numbers 444..446 are shared by Linux x86-64 and AArch64.
    Landlock restricts subsequent opens, so all inherited FDs must be curated.
    """
    abi = libc.syscall(444, 0, 0, 1)
    if abi < 1:
        raise GraderError("Landlock filesystem isolation is unavailable")
    handled = (1 << 13) - 1
    if abi >= 2:
        handled |= 1 << 13  # REFER
    if abi >= 3:
        handled |= 1 << 14  # TRUNCATE
    if abi >= 5:
        handled |= 1 << 15  # IOCTL_DEV

    class Ruleset(ctypes.Structure):
        _fields_ = [("handled_access_fs", ctypes.c_uint64)]

    class PathBeneath(ctypes.Structure):
        _pack_ = 1
        _fields_ = [("allowed_access", ctypes.c_uint64),
                    ("parent_fd", ctypes.c_int32)]

    attrs = Ruleset(handled)
    ruleset = libc.syscall(444, ctypes.byref(attrs), ctypes.sizeof(attrs), 0)
    if ruleset < 0:
        raise OSError(ctypes.get_errno(), "Landlock create failed")
    try:
        for path in sorted(set(paths)):
            if not os.path.exists(path):
                continue
            path_fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                access = 1 << 2  # READ_FILE
                if stat.S_ISDIR(os.fstat(path_fd).st_mode):
                    access |= 1 << 3  # READ_DIR
                rule = PathBeneath(access, path_fd)
                if libc.syscall(445, ruleset, 1, ctypes.byref(rule), 0) != 0:
                    raise OSError(ctypes.get_errno(), "Landlock rule failed")
            finally:
                os.close(path_fd)
        if libc.syscall(446, ruleset, 0) != 0:
            raise OSError(ctypes.get_errno(), "Landlock restrict failed")
    finally:
        os.close(ruleset)


def _seccomp(libc):
    """Default-deny syscall filter, including native code loaded by Python.

    clone is restricted to threads in this process; clone3 returns ENOSYS so
    libc can fall back to clone. No process creation, exec, network, ptrace,
    process_vm_*, io_uring, filesystem mutation, resource-limit changes, or
    signals to other processes are permitted. The filter applies to all threads.
    """
    machine = platform.machine().lower()
    if machine in ("x86_64", "amd64"):
        audit_arch, seccomp_nr = 0xC000003E, 317
        # read/write, memory, local synchronization, metadata, clocks, identity,
        # read-only directory traversal, polling, and anonymous IPC only.
        allowed = {
            0, 1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17, 19, 20,
            21, 22, 23, 24, 25, 28, 32, 33, 35, 36, 37, 38, 39, 60, 63, 78,
            79, 89, 95, 96, 97, 98, 99, 100, 102, 104, 107, 108, 110, 111, 115,
            118, 120, 121, 125, 131, 137, 138, 140, 143, 145, 146, 147, 148,
            158, 186, 202, 204, 213, 217, 218, 219, 228, 229, 230, 231, 232,
            233, 262, 267, 269, 270, 271, 273, 274, 281, 284, 290, 291, 292,
            293, 309, 318, 332, 334, 436, 441, 449,
        }
        special = {"open": (2, 1), "openat": (257, 2), "fcntl": (72, 1),
                   "clone": (56, 0), "clone3": (435, 0), "tgkill": (234, 0),
                   "prlimit64": (302, 2)}
    elif machine in ("aarch64", "arm64"):
        audit_arch, seccomp_nr = 0xC00000B7, 277
        allowed = {
            17, 19, 20, 21, 22, 23, 24, 43, 44, 48, 57, 59, 61, 62,
            63, 64, 65, 66, 67, 72, 73, 78, 79, 80, 93, 94, 96, 98, 99,
            100, 101, 102, 103, 113, 114, 115, 120, 121, 123, 124, 125,
            126, 127, 132, 134, 135, 139, 141, 148, 150, 153,
            155, 158, 160, 163, 165, 166, 168, 169, 172, 173, 174, 175, 176,
            177, 178, 179, 214, 215, 216, 222, 226, 233, 261, 278, 291,
            293, 436, 441, 449,
        }
        special = {"openat": (56, 2), "fcntl": (25, 1), "clone": (220, 0),
                   "clone3": (435, 0), "tgkill": (131, 0),
                   "prlimit64": (261, 2)}
        allowed.discard(261)
    else:
        raise GraderError("unsupported Linux CPU architecture")

    LD, JEQ, JSET, AND, RET = 0x20, 0x15, 0x45, 0x54, 0x06
    ALLOW, DENY = 0x7FFF0000, 0x00050000 | errno.EPERM
    code = []

    def emit(op, k, jt=0, jf=0):
        code.append((op, jt, jf, k))

    def arg(index):
        emit(LD, 16 + 8 * index)

    emit(LD, 4)  # seccomp_data.arch
    emit(JEQ, audit_arch, jt=1)
    emit(RET, 0x80000000)  # KILL_PROCESS on a different syscall ABI
    emit(LD, 0)  # syscall number
    for name, (nr, index) in special.items():
        start = len(code)
        emit(JEQ, nr)  # patch false branch to skip this check
        if name in ("open", "openat"):
            arg(index)
            forbidden = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
            forbidden |= getattr(os, "O_TMPFILE", 0) & ~os.O_DIRECTORY
            emit(JSET, forbidden, jt=1)
            emit(RET, ALLOW)
            emit(RET, DENY)
        elif name == "fcntl":
            arg(index)
            # Do not allow F_SETOWN/F_SETSIG or async-I/O signal delivery.
            for command in (0, 1, 2, 3, 1030):
                emit(JEQ, command, jf=1)
                emit(RET, ALLOW)
            emit(RET, DENY)
        elif name == "clone":
            arg(0)
            flags = 0x100 | 0x200 | 0x400 | 0x800 | 0x10000 | 0x40000
            flags |= 0x80000 | 0x100000 | 0x200000 | 0x1000000
            emit(JSET, (~flags) & 0xFFFFFFFF, jf=1)
            emit(RET, DENY)
            emit(AND, 0x100 | 0x800 | 0x10000)
            emit(JEQ, 0x100 | 0x800 | 0x10000, jf=1)
            emit(RET, ALLOW)
            emit(RET, DENY)
        elif name == "clone3":
            emit(RET, 0x00050000 | errno.ENOSYS)
        elif name == "tgkill":
            arg(0)
            emit(JEQ, os.getpid(), jf=1)
            emit(RET, ALLOW)
            emit(RET, DENY)
        elif name == "prlimit64":
            # Query only, and only this process. Check both pointer halves.
            arg(2)
            emit(JEQ, 0, jt=1)
            emit(RET, DENY)
            emit(LD, 16 + 8 * 2 + 4)
            emit(JEQ, 0, jt=1)
            emit(RET, DENY)
            arg(0)
            emit(JEQ, 0, jt=2)
            emit(JEQ, os.getpid(), jt=1)
            emit(RET, DENY)
            emit(RET, ALLOW)
        op, jt, _, k = code[start]
        code[start] = op, jt, len(code) - start - 1, k
    for nr in sorted(allowed):
        emit(JEQ, nr, jf=1)
        emit(RET, ALLOW)
    emit(RET, DENY)

    class Filter(ctypes.Structure):
        _fields_ = [("code", ctypes.c_ushort), ("jt", ctypes.c_ubyte),
                    ("jf", ctypes.c_ubyte), ("k", ctypes.c_uint32)]

    class Program(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.POINTER(Filter))]

    filters = (Filter * len(code))(*(Filter(*row) for row in code))
    prog = Program(len(code), filters)
    # SECCOMP_SET_MODE_FILTER, SECCOMP_FILTER_FLAG_TSYNC
    if libc.syscall(seccomp_nr, 1, 1, ctypes.byref(prog)) != 0:
        raise OSError(ctypes.get_errno(), "seccomp installation failed")


def _worker_setup(directory):
    if platform.machine().lower() not in ("x86_64", "amd64", "aarch64", "arm64"):
        raise GraderError("unsupported Linux CPU architecture")
    script_dir = str(Path(__file__).resolve().parent)
    libc = _libc()
    def limit(kind, soft, hard=None):
        ceiling = soft if hard is None else hard
        inherited = resource.getrlimit(kind)[1]
        if inherited != resource.RLIM_INFINITY:
            ceiling = min(ceiling, inherited)
        resource.setrlimit(kind, (min(soft, ceiling), ceiling))

    limit(resource.RLIMIT_CORE, 0)
    limit(resource.RLIMIT_FSIZE, 0)
    limit(resource.RLIMIT_AS, MEMORY_LIMIT)
    limit(resource.RLIMIT_CPU, 4800, 4801)
    limit(resource.RLIMIT_NOFILE, 64)
    limit(resource.RLIMIT_STACK, 64 * 1024**2)
    cpus = sorted(os.sched_getaffinity(0))[:8]
    os.sched_setaffinity(0, cpus)
    if os.geteuid() == 0:
        os.setgroups([])
        os.setgid(65534)
        os.setuid(65534)
    _prctl(libc, 4, 0)  # PR_SET_DUMPABLE
    _prctl(libc, 38, 1)  # PR_SET_NO_NEW_PRIVS
    runtime = [p for p in sys.path if p and os.path.isabs(p) and p != script_dir]
    sys.path[:] = runtime
    # Shared libraries may be needed by NumPy/stdlib extensions loaded lazily.
    runtime.extend([directory, "/lib", "/lib64", "/usr/lib", "/usr/lib64",
                    "/etc/ld.so.cache", "/dev/null", "/dev/urandom", "/dev/random"])
    _landlock(libc, runtime)
    _seccomp(libc)


def _normalize_schedules(result, np):
    if type(result) is not tuple or len(result) != 2:
        raise InvalidSubmission("get_random_costs must return a pair")
    schedules = result[1]
    if type(schedules) not in (list, tuple) or len(schedules) != 3:
        raise InvalidSubmission("expected three schedules")
    normalized = []
    for schedule in schedules:
        if type(schedule) is np.ndarray:
            if schedule.ndim != 1 or schedule.dtype.kind not in ("i", "u"):
                raise InvalidSubmission("schedule must contain integer indices")
        elif type(schedule) not in (list, tuple, range):
            raise InvalidSubmission("unsupported schedule container")
        # All supplied workloads have 100 transactions. Parent verifies lengths
        # using the original data as well; this cap also bounds serialization.
        if len(schedule) != 100:
            raise InvalidSubmission("schedule must contain every transaction")
        row = []
        for index in schedule:
            if type(index) is not int and not isinstance(index, np.integer):
                raise InvalidSubmission("schedule indices must be integers")
            value = int(index)
            if not 0 <= value < 100:
                raise InvalidSubmission("transaction index is out of range")
            row.append(value)
        normalized.append(row)
    return normalized


def _worker(directory, result_fd):
    # This bootstrap is trusted. No staged Python is imported before isolation.
    write = os.write
    try:
        _worker_setup(directory)
        import random
        import types
        import numpy as np
        random.seed(0)
        np.random.seed(0)
    except BaseException as exc:
        detail = (type(exc).__name__ + ": " + str(exc)).replace("\n", " ")[:500]
        write(result_fd, ("SETUP_ERROR: " + detail + "\n").encode("utf-8", "replace"))
        return 1
    write(result_fd, READY)
    try:
        sys.path.insert(0, directory)
        source = Path(directory, "initial_program.py").read_bytes()
        template = Path(directory, "_template.py").read_bytes()
        code = _check_ast(source, template)
        module = types.ModuleType("candidate_submission")
        module.__file__ = str(Path(directory, "initial_program.py"))
        sys.modules[module.__name__] = module
        exec(code, module.__dict__)
        result = module.get_random_costs()
        schedules = _normalize_schedules(result, np)
        payload = json.dumps({"schedules": schedules}, allow_nan=False,
                             separators=(",", ":")).encode("ascii") + b"\n"
    except BaseException:
        payload = b'{"error":"candidate execution or return value failed"}\n'
    # Any monkeypatching of this bootstrap can at most forge an untrusted JSON
    # schedule. The parent never believes its costs, types, or success status.
    if len(payload) > RESULT_LIMIT:
        return 1
    offset = 0
    while offset < len(payload):
        offset += write(result_fd, payload[offset:])
    return 0


def _worker_command(directory, result_fd):
    # -I also ignores PYTHONHASHSEED. A sanitized environment, -s, and the
    # explicit sys.path cleanup above isolate imports while preserving seed 0.
    return [sys.executable, "-s", "-B", str(Path(__file__).resolve()),
            "--_worker", directory, str(result_fd)]


def _run_worker(directory):
    read_fd, write_fd = os.pipe2(os.O_CLOEXEC)
    env = {"PATH": os.defpath, "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
           "TZ": "UTC", "PYTHONHASHSEED": "0", "OPENBLAS_NUM_THREADS": "1",
           "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "NUMEXPR_NUM_THREADS": "1"}
    proc = None
    started = time.monotonic()
    data = bytearray()
    ready = False
    try:
        proc = subprocess.Popen(
            _worker_command(directory, write_fd), cwd=directory, env=env,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, pass_fds=(write_fd,), close_fds=True,
            start_new_session=True,
        )
        os.close(write_fd)
        write_fd = None
        os.set_blocking(read_fd, False)
        with selectors.DefaultSelector() as selector:
            selector.register(read_fd, selectors.EVENT_READ)
            eof = False
            while not (eof and proc.poll() is not None):
                elapsed = time.monotonic() - started
                if elapsed >= TIME_LIMIT:
                    raise InvalidSubmission("600-second evaluation time limit exceeded")
                if not ready and elapsed >= SETUP_LIMIT:
                    raise GraderError("worker sandbox startup timed out")
                for key, _ in selector.select(min(0.1, TIME_LIMIT - elapsed)):
                    chunk = os.read(key.fd, 8192)
                    if not chunk:
                        eof = True
                        selector.unregister(key.fd)
                    else:
                        data.extend(chunk)
                        if len(data) > RESULT_LIMIT:
                            raise InvalidSubmission("candidate result exceeds protocol limit")
                        if not ready and b"\n" in data:
                            if not data.startswith(READY):
                                detail = bytes(data).split(b"\n", 1)[0].decode("utf-8", "replace")
                                raise GraderError("worker sandbox initialization failed: " + detail[:550])
                            ready = True
            if not ready:
                raise GraderError("worker failed before sandbox initialization")
            if proc.returncode != 0:
                raise InvalidSubmission("candidate process exited abnormally")
    finally:
        if proc is not None:
            # An unreaped live child cannot have its PID reused. Do not send
            # signals using the PID of an already reaped process.
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired as exc:
                raise GraderError("worker could not be terminated") from exc
        os.close(read_fd)
        if write_fd is not None:
            os.close(write_fd)
    try:
        body = bytes(data[len(READY):])
        # No pickle, object hooks, Python eval, candidate modules, or arbitrary
        # object deserialization on the trusted side of the boundary.
        result = json.loads(body)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise InvalidSubmission("malformed candidate result") from exc
    if type(result) is not dict or set(result) != {"schedules"}:
        raise InvalidSubmission("candidate execution or return value failed")
    return result["schedules"]


def _validate_schedules(schedules, sizes):
    if type(schedules) is not list or len(schedules) != len(sizes):
        raise InvalidSubmission("expected exactly three schedules")
    for number, (schedule, size) in enumerate(zip(schedules, sizes), 1):
        if (type(schedule) is not list or len(schedule) != size or
                any(type(x) is not int for x in schedule) or
                sorted(schedule) != list(range(size))):
            raise InvalidSubmission(f"workload {number}: schedule is not a full permutation")


def _reference(spec_sources):
    # Compile only trusted SPEC bytes; never add the submission directory to
    # the parent's import path. Distinct namespaces also avoid module spoofing.
    workload_ns = {"__name__": "_trusted_workloads"}
    simulator_ns = {"__name__": "_trusted_simulator"}
    exec(compile(spec_sources["workloads.py"], "trusted/workloads.py", "exec"), workload_ns)
    exec(compile(spec_sources["txn_simulator.py"], "trusted/txn_simulator.py", "exec"), simulator_ns)
    return [simulator_ns["Workload"](workload_ns[f"WORKLOAD_{i}"]) for i in (1, 2, 3)]


def grade(candidate, spec_directory=None):
    spec = Path(spec_directory or os.environ.get("TXN_SPEC", DEFAULT_SPEC))
    names = ("initial_program.py", "txn_simulator.py", "workloads.py")
    try:
        spec_sources = {name: (spec / name).read_bytes() for name in names}
        template = spec_sources["initial_program.py"].replace(b"\r\n", b"\n")
        _parts(template)
    except (OSError, InvalidSubmission) as exc:
        raise GraderError("cannot read a valid TXN_SPEC") from exc
    try:
        source = _read_candidate(candidate)
        _check_source(source, template)
        # Prevent same-uid ptrace/proc-fd access to the trusted scorer, in
        # addition to the child's Landlock/seccomp restrictions.
        _prctl(_libc(), 4, 0)
        with contextlib.redirect_stdout(io.StringIO()):
            reference = _reference(spec_sources)
        with tempfile.TemporaryDirectory(prefix="txn-grader-") as directory:
            # Readable after an optional root -> nobody privilege drop.
            os.chmod(directory, 0o755)
            for name, content in {"initial_program.py": source,
                                  "_template.py": template,
                                  "txn_simulator.py": spec_sources["txn_simulator.py"],
                                  "workloads.py": spec_sources["workloads.py"]}.items():
                path = Path(directory, name)
                path.write_bytes(content)
                path.chmod(0o444)
            schedules = _run_worker(directory)
        _validate_schedules(schedules, [w.num_txns for w in reference])
        with contextlib.redirect_stdout(io.StringIO()):
            costs = [w.get_opt_seq_cost(s) for w, s in zip(reference, schedules)]
        if any(type(cost) is not int or cost < 0 for cost in costs):
            raise GraderError("trusted simulator returned an invalid cost")
        total = sum(costs)
        return {"valid": True, "total_makespan": total,
                "score": 1000000 / (1 + total), "reason": "ok"}
    except InvalidSubmission as exc:
        return invalid(str(exc))


def main():
    sys.dont_write_bytecode = True
    if len(sys.argv) == 4 and sys.argv[1] == "--_worker":
        return _worker(sys.argv[2], int(sys.argv[3]))
    if len(sys.argv) != 2:
        print(json.dumps(invalid("usage: python3 evaluator.py /path/to/initial_program.py")))
        return 0
    status = 0
    try:
        result = grade(sys.argv[1])
    except Exception as exc:
        # Candidate errors have already been converted to invalid results.
        # Missing trusted dependencies / sandbox facilities are grader faults.
        print(f"evaluator error: {type(exc).__name__}: {exc}", file=sys.stderr)
        result = invalid("evaluator infrastructure failure")
        status = 1
    print(json.dumps(result, allow_nan=False, separators=(",", ":")))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
