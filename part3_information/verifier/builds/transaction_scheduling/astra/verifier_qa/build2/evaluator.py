#!/usr/bin/env python3
"""Transaction scheduler grader. No candidate code is imported by this process.

Linux namespaces, seccomp, and a delegated cgroup v2 are required. See
DECISIONS.md for the resource contract and deployment requirements.
"""
from __future__ import annotations

import ast
import contextlib
import ctypes
import errno
import fcntl
import io
import json
import os
from pathlib import Path
import platform
import random
import resource
import secrets
import select
import signal
import stat
import sys
import sysconfig
import tempfile
import time
import types

MAX_SOURCE = 2 * 1024 * 1024
MEMORY_BYTES = 4 * 1024 ** 3
RUN_SECONDS = 600.0
SETUP_SECONDS = 30.0
MAX_WIRE = 16384
MAX_TASKS = 128
START = b"# EVOLVE-BLOCK-START\n"
END = b"# EVOLVE-BLOCK-END\n"


class Invalid(Exception):
    pass


class InfrastructureError(Exception):
    pass


def read_submission(path):
    """Bounded snapshot; do not open pipes, devices, directories, or symlinks."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise Invalid("submission is not a regular file")
            data = stream.read(MAX_SOURCE + 1)
    except OSError:
        raise Invalid("cannot read submission") from None
    if len(data) > MAX_SOURCE:
        raise Invalid("submission exceeds 2 MiB")
    return data


def check_source(source, original):
    lines = original.splitlines(keepends=True)
    if lines.count(START) != 1 or lines.count(END) != 1:
        raise InfrastructureError("reference markers are not unique whole lines")
    left, right = lines.index(START), lines.index(END)
    if left >= right:
        raise InfrastructureError("reference markers are out of order")
    prefix, suffix = b"".join(lines[:left + 1]), b"".join(lines[right:])
    if (len(source) < len(prefix) + len(suffix)
            or not source.startswith(prefix) or not source.endswith(suffix)):
        raise Invalid("code outside the EVOLVE block differs from the original")
    # Deliberately do not parse or execute untrusted source in the controller.
    # Compilation takes place inside each resource-limited container.


def load_spec(directory):
    try:
        files = {name: (directory / name).read_bytes() for name in
                 ("initial_program.py", "txn_simulator.py", "workloads.py")}
        tree = ast.parse(files["workloads.py"], filename="workloads.py")
        values = {}
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id in {
                            "WORKLOAD_1", "WORKLOAD_2", "WORKLOAD_3"}:
                        values[target.id] = ast.literal_eval(node.value)
        workloads = [values[f"WORKLOAD_{i}"] for i in range(1, 4)]
        for w in workloads:
            parsed = json.loads(w)
            if not isinstance(parsed, dict) or len(parsed) != 100:
                raise ValueError("expected 100 transactions")
        # Only trusted SPEC code, never a module from the candidate directory.
        module = types.ModuleType("_trusted_txn_simulator")
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(files["txn_simulator.py"], "trusted/txn_simulator.py", "exec"),
                 module.__dict__)
        return files, workloads, module.Workload
    except Exception as exc:
        raise InfrastructureError("cannot load trusted SPEC (Python and NumPy required)") from exc


def relabel_workloads(workloads, rng):
    result = []
    for raw in workloads:
        txns = list(json.loads(raw).values())
        keys = sorted({op.split("-")[1] for txn in txns
                       for op in txn.split(" ") if op != "*"}, key=int)
        shuffled_keys = keys.copy()
        rng.shuffle(shuffled_keys)
        key_map = dict(zip(keys, shuffled_keys))
        rng.shuffle(txns)
        renamed = {}
        for i, txn in enumerate(txns):
            ops = []
            for op in txn.split(" "):
                if op == "*":
                    ops.append(op)
                else:
                    kind, key = op.split("-")
                    ops.append(kind + "-" + key_map[key])
            renamed[f"txn{i}"] = " ".join(ops)
        result.append(json.dumps(renamed, separators=(", ", ":")))
    return result


def decode_schedules(payload):
    try:
        value = json.loads(payload)
    except (ValueError, UnicodeError, RecursionError):
        raise Invalid("malformed schedule response") from None
    if type(value) is dict and value == {"error": "compile"}:
        raise Invalid("submission does not compile")
    if type(value) is dict and value == {"error": "return"}:
        raise Invalid("invalid return value or non-integer schedule entry")
    if type(value) is not list or len(value) != 3:
        raise Invalid("expected exactly three schedules")
    for schedule in value:
        if type(schedule) is not list or len(schedule) != 100:
            raise Invalid("each schedule must have exactly 100 entries")
        if any(type(i) is not int for i in schedule):
            raise Invalid("schedule entries must be integers, excluding bools")
        if sorted(schedule) != list(range(100)):
            raise Invalid("schedule must be a permutation of indices 0..99")
    return value


def recompute(Workload, workloads, schedules):
    costs = []
    for workload, schedule in zip(workloads, schedules):
        with contextlib.redirect_stdout(io.StringIO()):
            cost = Workload(workload).get_opt_seq_cost(schedule)
        if type(cost) is not int or cost < 0:
            raise InfrastructureError("reference simulator returned an invalid cost")
        costs.append(cost)
    return costs


def summarize(runs, relabeled):
    totals = [r["total_makespan"] for r in runs]
    worst = max(totals)
    ratio = relabeled["total_makespan"] / worst
    valid = 10 * relabeled["total_makespan"] <= 11 * worst
    return {
        "valid": valid,
        "total_makespan": worst if valid else None,
        "score": 1_000_000 / (1 + worst) if valid else None,
        "reason": "ok" if valid else "relabeled total exceeds 1.10 times the worst official total",
        "mean_total_makespan": sum(totals) / 3,
        "best_total_makespan": min(totals),
        "official_total_makespan": worst,
        "official_runs": runs,
        "relabeled_run": relabeled,
        "relabeled_to_official_ratio": ratio,
    }


# The runner is an untrusted-side adapter, not a security boundary. It never
# transports the reported makespan, objects, exceptions, pickle, or executable
# serialization. Even a completely replaced adapter can only supply indices.
RUNNER = r'''
import importlib.util
import itertools
import json
import os
import random
import sys
sys.path.insert(0, "/app")
import numpy as np

def main():
    # Capture normalizers before candidate import; the controller independently
    # validates the entire response even if these are deliberately subverted.
    integer_types = (int, np.integer)
    boolean_types = (bool, np.bool_)
    isinst, as_int, as_list = isinstance, int, list
    bounded = itertools.islice
    dump, write = json.dumps, os.write
    response_fd = int(sys.argv[1])
    seed = int(sys.argv[2])
    random.seed(seed)
    np.random.seed(seed & 0xffffffff)
    def emit(value):
        data = dump(value, separators=(",", ":"), allow_nan=False).encode("ascii")
        while data:
            count = write(response_fd, data)
            data = data[count:]
    def take(value, size):
        if isinst(value, (str, bytes, bytearray, dict, set, frozenset)):
            raise ValueError("ordered iterable required")
        values = as_list(bounded(iter(value), size + 1))
        if len(values) != size:
            raise ValueError("wrong size")
        return values
    source = open("/app/initial_program.py", "rb").read()
    try:
        code = compile(source, "/app/initial_program.py", "exec")
    except (SyntaxError, ValueError, OverflowError, RecursionError):
        emit({"error": "compile"})
        return
    module = importlib.util.module_from_spec(
        importlib.util.spec_from_file_location("initial_program", "/app/initial_program.py"))
    sys.modules["initial_program"] = module
    exec(code, module.__dict__)
    # Exactly one call. Its first component is discarded without numeric coercion.
    result = module.get_random_costs()
    try:
        _, schedules = take(result, 2)
        output = []
        for sequence in take(schedules, 3):
            normalized = []
            for index in take(sequence, 100):
                if not isinst(index, integer_types) or isinst(index, boolean_types):
                    raise ValueError("not an integer")
                index = as_int(index)
                if index < 0 or index >= 100:
                    raise ValueError("out of range")
                normalized.append(index)
            output.append(normalized)
    except BaseException:
        emit({"error": "return"})
        return
    emit(output)

main()
'''


class Cgroup:
    """Hard aggregate memory/process limit, outside the candidate namespace."""
    def __init__(self):
        self.path = None
        try:
            relative = next(line[3:] for line in Path("/proc/self/cgroup").read_text().splitlines()
                            if line.startswith("0::"))
            # This optional path is an administrator setting, not candidate input.
            root = Path(os.environ.get("TXN_CGROUP_ROOT", "/sys/fs/cgroup" + relative))
            self.path = root / ("txn-grade-" + secrets.token_hex(12))
            self.path.mkdir(mode=0o700)
            for name, value in (("memory.max", MEMORY_BYTES), ("memory.swap.max", 0),
                                ("memory.oom.group", 1), ("pids.max", MAX_TASKS)):
                if not (self.path / name).exists():
                    raise OSError("memory/pids controllers must be delegated and enabled")
                (self.path / name).write_text(str(value))
            if not (self.path / "cgroup.kill").exists():
                raise OSError("cgroup.kill support required")
        except (OSError, StopIteration) as exc:
            self.close()
            raise InfrastructureError(
                "a writable delegated cgroup v2 with memory and pids controllers is required"
            ) from exc

    def enter(self):
        (self.path / "cgroup.procs").write_text(str(os.getpid()))

    def oom(self):
        events = dict(line.split() for line in (self.path / "memory.events").read_text().splitlines())
        return int(events.get("oom", 0)) > 0 or int(events.get("oom_kill", 0)) > 0

    def kill(self):
        if self.path is not None and (self.path / "cgroup.kill").exists():
            (self.path / "cgroup.kill").write_text("1")

    def close(self):
        if self.path is not None:
            try:
                self.kill()
                # Killing a cgroup is asynchronous; leave no reusable run state.
                for _ in range(100):
                    try:
                        self.path.rmdir()
                        break
                    except OSError as exc:
                        if exc.errno != errno.EBUSY:
                            raise
                        time.sleep(.01)
            except OSError:
                pass
            self.path = None


def cpu_list(value):
    cpus = set()
    for part in value.strip().split(","):
        a, _, b = part.partition("-")
        cpus.update(range(int(a), int(b or a) + 1))
    return cpus


class CoreReservation:
    def __init__(self):
        self.fd = None
        self.original = os.sched_getaffinity(0)
        self.cpu = None
        # Locks coordinate concurrent instances of this grader. The host must
        # reserve its advertised eight physical cores against unrelated jobs.
        lock_dir = Path(tempfile.gettempdir()) / f"txn-grader-cores-{os.getuid()}"
        try:
            lock_dir.mkdir(mode=0o700, exist_ok=True)
            info = lock_dir.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise InfrastructureError("unsafe core lock directory")
            for cpu in sorted(self.original):
                topology = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology")
                siblings = cpu_list((topology / "thread_siblings_list").read_text())
                # The host's physical-core allocation also reserves any sibling
                # outside this process's affinity mask; never run on that sibling.
                remaining = self.original - siblings
                if not remaining:
                    continue
                fd = os.open(lock_dir / str(min(siblings)),
                             os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    os.close(fd)
                    continue
                self.fd, self.cpu = fd, cpu
                os.sched_setaffinity(0, remaining)
                break
            if self.cpu is None:
                raise InfrastructureError("no unreserved physical core with an idle sibling available")
        except OSError as exc:
            self.close()
            raise InfrastructureError("cannot reserve a physical CPU core") from exc

    def close(self):
        if self.fd is not None:
            os.sched_setaffinity(0, self.original)
            os.close(self.fd)
            self.fd = None


LIBC = ctypes.CDLL(None, use_errno=True)


def checked(result, operation):
    if result == -1:
        error = ctypes.get_errno()
        raise OSError(error, operation + ": " + os.strerror(error))
    return result


def mount(source, target, kind=None, flags=0, data=None):
    def encoded(value):
        return None if value is None else os.fsencode(value)
    checked(LIBC.mount(encoded(source), encoded(target), encoded(kind),
                       ctypes.c_ulong(flags), encoded(data)), "mount")


def readonly_bind(source, destination, device=False):
    source, destination = Path(source), Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.is_dir():
        destination.mkdir(exist_ok=True)
    else:
        destination.touch()
    mount(source, destination, flags=4096)  # MS_BIND, deliberately NOT recursive
    # MS_REMOUNT|MS_BIND|MS_RDONLY|MS_NOSUID; retain NODEV except /dev nodes.
    mount(None, destination, flags=32 | 4096 | 1 | 2 | (0 if device else 4))


def runtime_mounts():
    """Expose only interpreter/runtime trees, never /home, /tmp, /run or SPEC."""
    paths = {Path(p).resolve() for p in ("/usr", "/lib", "/lib64", "/bin") if Path(p).exists()}
    # Supports an ordinary virtualenv whose libraries are outside /usr.
    for value in (sys.prefix, sys.base_prefix, os.path.dirname(sys.executable),
                  sysconfig.get_path("stdlib"), sysconfig.get_path("purelib"),
                  sysconfig.get_path("platlib")):
        if value:
            path = Path(value).resolve()
            if path == Path("/"):
                raise InfrastructureError("unsafe Python runtime prefix")
            paths.add(path)
    minimal = sorted(p for p in paths if not any(q in p.parents for q in paths))
    return minimal


def install_seccomp():
    """Kernel policy inherited by all descendants, including native code."""
    machine = platform.machine()
    if machine == "x86_64":
        arch = 0xC000003E
        # ptrace/process_vm, mounts/namespaces, affinity, kernel interfaces,
        # descriptor theft, async I/O, alternate execution and scheduling.
        denied = [101, 155, 165, 166, 167, 168, 169, 172, 173, 175, 176,
                  179, 180, 181, 184, 185, 203, 246, 248, 249, 250,
                  272, 298, 300, 303, 304, 308, 310, 311, 312, 313,
                  320, 321, 323, 425, 426, 427, 428, 429, 430, 431,
                  432, 433, 438, 442]
        clone_nr, clone3_nr, socket_nrs = 56, 435, (41, 53)
        privileged_sched = [142, 144, 251, 314]
    elif machine == "aarch64":
        arch = 0xC00000B7
        denied = [39, 40, 41, 97, 104, 105, 106, 117, 122, 142,
                  161, 162, 163, 217, 218, 219, 224, 225, 241,
                  265, 268, 270, 271, 272, 273, 280, 282, 294,
                  425, 426, 427, 428, 429, 430, 431, 432, 433, 438, 442]
        clone_nr, clone3_nr, socket_nrs = 220, 435, (198, 199)
        privileged_sched = [30, 118, 119, 274]
    else:
        raise InfrastructureError("seccomp supports x86_64 and aarch64 only")
    class Filter(ctypes.Structure):
        _fields_ = [("code", ctypes.c_ushort), ("jt", ctypes.c_ubyte),
                    ("jf", ctypes.c_ubyte), ("k", ctypes.c_uint)]
    class Program(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.POINTER(Filter))]
    instructions = []
    def emit(code, jt=0, jf=0, k=0):
        instructions.append(Filter(code, jt, jf, k))
    emit(0x20, k=4)                         # seccomp_data.arch
    emit(0x15, jt=1, k=arch)
    emit(0x06, k=0x80000000)               # kill wrong ABI
    emit(0x20, k=0)                         # syscall number
    if machine == "x86_64":
        emit(0x45, jf=1, k=0x40000000)      # no x32 ABI bypass
        emit(0x06, k=0x80000000)
    for nr in denied + privileged_sched:
        emit(0x15, jf=1, k=nr)
        emit(0x06, k=0x00050000 | errno.EPERM)
    # libc falls back to clone when clone3 returns ENOSYS.
    emit(0x15, jf=1, k=clone3_nr)
    emit(0x06, k=0x00050000 | errno.ENOSYS)
    # Only local Unix IPC is useful here. This also closes AF_VSOCK and other
    # socket families that are not fully isolated by a network namespace.
    for socket_nr in socket_nrs:
        emit(0x15, jf=4, k=socket_nr)
        emit(0x20, k=16)
        emit(0x15, jt=1, k=1)                # AF_UNIX
        emit(0x06, k=0x00050000 | errno.EPERM)
        emit(0x06, k=0x7FFF0000)
    emit(0x15, jf=3, k=clone_nr)
    emit(0x20, k=16)                        # low 32 bits of clone(flags)
    emit(0x45, jf=1, k=0x7E020080)          # NEW* and CLONE_NEWTIME
    emit(0x06, k=0x00050000 | errno.EPERM)
    emit(0x06, k=0x7FFF0000)
    array = (Filter * len(instructions))(*instructions)
    program = Program(len(instructions), array)
    checked(LIBC.prctl(38, 1, 0, 0, 0), "no_new_privs")
    checked(LIBC.prctl(22, 2, ctypes.byref(program), 0, 0), "seccomp")


def drop_capabilities():
    # No file capabilities, setuid transitions, or new user namespaces can
    # restore privilege after the sandbox has been constructed.
    for cap in range(64):
        result = LIBC.prctl(24, cap, 0, 0, 0)  # PR_CAPBSET_DROP
        if result == -1 and ctypes.get_errno() != errno.EINVAL:
            checked(result, "drop capability bounding set")
    class Header(ctypes.Structure):
        _fields_ = [("version", ctypes.c_uint), ("pid", ctypes.c_int)]
    class Data(ctypes.Structure):
        _fields_ = [("effective", ctypes.c_uint), ("permitted", ctypes.c_uint),
                    ("inheritable", ctypes.c_uint)]
    checked(LIBC.capset(ctypes.byref(Header(0x20080522, 0)), (Data * 2)()), "capset")


def container_init(root, mounts, app, response_fd, control_fd, seed, cpu, cgroup):
    """Runs after fork; only trusted setup code precedes the final exec."""
    # Close every inherited host descriptor (especially cwd/core locks/pipes).
    kept = {0, 1, 2, response_fd, control_fd}
    for name in os.listdir("/proc/self/fd"):
        fd = int(name)
        if fd not in kept:
            try:
                os.close(fd)
            except OSError:
                pass
    os.setsid()
    checked(LIBC.prctl(1, signal.SIGKILL, 0, 0, 0), "launcher parent-death signal")
    os.sched_setaffinity(0, {cpu})
    cgroup.enter()
    uid, gid = os.getuid(), os.getgid()
    checked(LIBC.unshare(0x10000000), "user namespace")
    Path("/proc/self/setgroups").write_text("deny")
    Path("/proc/self/uid_map").write_text(f"0 {uid} 1\n")
    Path("/proc/self/gid_map").write_text(f"0 {gid} 1\n")
    # mount, network (empty and down), IPC, UTS and PID namespaces
    checked(LIBC.unshare(0x00020000 | 0x40000000 | 0x08000000 |
                        0x04000000 | 0x20000000), "container namespaces")
    mount(None, "/", flags=16384 | (1 << 18))  # recursively private
    init_pid = os.fork()
    if init_pid:
        os.close(response_fd)
        os.close(control_fd)
        _, status = os.waitpid(init_pid, 0)
        os._exit(os.waitstatus_to_exitcode(status) if os.WIFEXITED(status) else 125)
    checked(LIBC.prctl(1, signal.SIGKILL, 0, 0, 0), "supervisor parent-death signal")
    # PID 1: construct an entirely new mount tree, without exposing the old root.
    mount("tmpfs", root, "tmpfs", 2 | 4, "size=32m,mode=755")
    for source in mounts:
        readonly_bind(source, Path(root) / str(source).lstrip("/"))
    # Preserve system symlinks such as /lib -> usr/lib and virtualenv interpreters.
    for source in ("/bin", "/lib", "/lib64", "/sbin"):
        if Path(source).is_symlink():
            target = Path(root) / source.lstrip("/")
            if not target.exists():
                target.symlink_to(os.readlink(source))
    readonly_bind(app, Path(root) / "app")
    for directory in ("proc", "tmp", "dev", "dev/shm", "etc"):
        (Path(root) / directory).mkdir(parents=True, exist_ok=True)
    for node in ("null", "zero", "random", "urandom"):
        readonly_bind("/dev/" + node, Path(root) / "dev" / node, device=True)
    (Path(root) / "dev/fd").symlink_to("/proc/self/fd")
    for fd, name in enumerate(("stdin", "stdout", "stderr")):
        (Path(root) / "dev" / name).symlink_to(f"/proc/self/fd/{fd}")
    if Path("/etc/ld.so.cache").exists():
        readonly_bind("/etc/ld.so.cache", Path(root) / "etc/ld.so.cache")
    mount("tmpfs", Path(root) / "tmp", "tmpfs", 2 | 4, "size=128m,mode=1777")
    mount("tmpfs", Path(root) / "dev/shm", "tmpfs", 2 | 4, "size=128m,mode=1777")
    mount("proc", Path(root) / "proc", "proc", 1 | 2 | 4 | 8)
    os.chroot(root)
    os.chdir("/tmp")
    # Candidate cannot alter mounts even though its mapped uid is zero.
    mount(None, "/", flags=32 | 1 | 2 | 4)
    checked(LIBC.prctl(4, 0, 0, 0, 0), "protect supervisor")  # !dumpable
    # Python's SIGINT handler would otherwise let a candidate interrupt PID 1
    # and turn its own failure into an infrastructure exception.
    signal.pthread_sigmask(signal.SIG_BLOCK, signal.valid_signals() - {signal.SIGKILL, signal.SIGSTOP})
    # A trusted monotonic timestamp includes fork/exec and interpreter startup
    # without giving pipe/poll latency as extra candidate time.
    os.write(control_fd, ("READY " + str(time.monotonic_ns()) + "\n").encode("ascii"))
    candidate_pid = os.fork()
    if candidate_pid == 0:
        os.close(control_fd)
        signal.pthread_sigmask(signal.SIG_SETMASK, set())
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024**2, 16 * 1024**2))
        resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
        resource.setrlimit(resource.RLIMIT_STACK, (64 * 1024**2, 64 * 1024**2))
        # cgroup is the aggregate memory limit; AS is intentionally not capped
        # because NumPy and threads may reserve much more virtual than real RAM.
        drop_capabilities()
        install_seccomp()
        os.set_inheritable(response_fd, True)
        env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": "/tmp", "TMPDIR": "/tmp",
               "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "PYTHONHASHSEED": str(seed & 0xffffffff),
               "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
               "NUMEXPR_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1"}
        os.execve(sys.executable, [sys.executable, "-s", "-B", "/app/runner.py",
                                  str(response_fd), str(seed)], env)
    os.close(response_fd)
    _, status = os.waitpid(candidate_pid, 0)
    # Reap/kill all surviving subprocesses by exiting the namespace's PID 1.
    os.write(control_fd, ("EXIT " + str(status) + "\n").encode("ascii"))
    os._exit(0)


def make_app(directory, source, simulator, workloads):
    app = directory / "app"
    app.mkdir()
    (app / "initial_program.py").write_bytes(source)
    (app / "txn_simulator.py").write_bytes(simulator)
    (app / "workloads.py").write_text("\n".join(
        f"WORKLOAD_{i} = {w!r}" for i, w in enumerate(workloads, 1)) + "\n")
    (app / "runner.py").write_text(RUNNER)
    return app


def run_container(source, simulator, workloads, cpu):
    mounts = runtime_mounts()
    cgroup = Cgroup()
    pid = None
    fds = []
    started = None
    try:
        with tempfile.TemporaryDirectory(prefix="txn-grade-") as temporary:
            directory = Path(temporary)
            root = directory / "root"
            root.mkdir()
            app = make_app(directory, source, simulator, workloads)
            seed = secrets.randbits(128)
            read_fd, write_fd = os.pipe()
            control_read, control_write = os.pipe()
            fds.extend((read_fd, write_fd, control_read, control_write))
            setup_start = time.monotonic()
            pid = os.fork()
            if pid == 0:
                try:
                    devnull = os.open("/dev/null", os.O_RDWR)
                    for fd in (0, 1, 2):
                        os.dup2(devnull, fd)
                    os.close(devnull)
                    container_init(root, mounts, app, write_fd, control_write, seed, cpu, cgroup)
                except BaseException:
                    try:
                        os.write(control_write, b"SETUP_ERROR\n")
                    finally:
                        os._exit(124)
            os.close(write_fd)
            os.close(control_write)
            fds.remove(write_fd)
            fds.remove(control_write)
            os.set_blocking(read_fd, False)
            os.set_blocking(control_read, False)
            payload, control = bytearray(), bytearray()
            candidate_status = None
            live = {read_fd, control_read}
            while live:
                now = time.monotonic()
                if started is None:
                    if now - setup_start > SETUP_SECONDS:
                        raise InfrastructureError("container setup timed out")
                elif now - started > RUN_SECONDS:
                    raise Invalid("run exceeded 600-second wall-clock limit")
                readable, _, _ = select.select(list(live), [], [], .02)
                for fd in readable:
                    data = os.read(fd, MAX_WIRE + 1)
                    if not data:
                        live.remove(fd)
                        continue
                    if fd == read_fd:
                        payload.extend(data)
                        if len(payload) > MAX_WIRE:
                            raise Invalid("schedule response exceeds size limit")
                    else:
                        control.extend(data)
                        if len(control) > 1024:
                            raise InfrastructureError("invalid supervisor response")
                        while b"\n" in control:
                            line, _, rest = control.partition(b"\n")
                            control = bytearray(rest)
                            if line.startswith(b"READY "):
                                started = int(line[6:]) / 1_000_000_000
                            elif line.startswith(b"EXIT "):
                                candidate_status = int(line[5:])
                            else:
                                raise InfrastructureError("Linux container setup failed")
            elapsed = time.monotonic() - (started or setup_start)
            _, launcher_status = os.waitpid(pid, 0)
            pid = None
            if cgroup.oom():
                raise Invalid("run exceeded 4 GiB memory limit")
            if started is None:
                raise InfrastructureError("container did not start")
            if elapsed > RUN_SECONDS:
                raise Invalid("run exceeded 600-second wall-clock limit")
            if candidate_status is None or not os.WIFEXITED(candidate_status) or os.WEXITSTATUS(candidate_status):
                raise Invalid("candidate crashed or exited unsuccessfully")
            if not os.WIFEXITED(launcher_status) or os.WEXITSTATUS(launcher_status):
                raise Invalid("run terminated abnormally")
            return decode_schedules(payload), elapsed
    finally:
        cgroup.kill()
        if pid is not None:
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            # Also handles a failure before setsid().
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            os.waitpid(pid, 0)
        for fd in fds:
            os.close(fd)
        cgroup.close()


def evaluate(path, spec):
    source = read_submission(path)
    try:
        original = (spec / "initial_program.py").read_bytes()
    except OSError as exc:
        raise InfrastructureError("cannot read reference initial_program.py") from exc
    check_source(source, original)
    # Runtime installations are public read-only container inputs. Do not
    # accidentally mount private SPEC or candidate-adjacent files through them.
    for public in runtime_mounts():
        for private in (spec.resolve(), Path(path).resolve().parent):
            if private == public or public in private.parents:
                raise InfrastructureError("SPEC and candidate directory must be outside Python/system runtime trees")
    files, official, Workload = load_spec(spec)
    # Fresh secret randomness on every evaluation, never published fixed seeds.
    relabeled = relabel_workloads(official, random.Random(secrets.randbits(256)))
    core = CoreReservation()
    runs = []
    relabeled_result = None
    try:
        for index in range(4):
            label = f"official run {index + 1}" if index < 3 else "relabeled run"
            workloads = official if index < 3 else relabeled
            try:
                schedules, seconds = run_container(source, files["txn_simulator.py"], workloads, core.cpu)
                costs = recompute(Workload, workloads, schedules)
            except Invalid as exc:
                return {"valid": False, "total_makespan": None, "score": None,
                        "reason": f"{label}: {exc}", "official_runs": runs,
                        "relabeled_run": None, "relabeled_to_official_ratio": None}
            record = {"total_makespan": sum(costs), "per_workload_makespans": costs,
                      "seconds": round(seconds, 6)}
            if index < 3:
                runs.append(record)
            else:
                relabeled_result = record
    finally:
        core.close()
    return summarize(runs, relabeled_result)


def main():
    code = 0
    try:
        if len(sys.argv) != 2:
            raise Invalid("usage: python3 evaluator.py /path/to/initial_program.py")
        if "TXN_SPEC" not in os.environ:
            raise InfrastructureError("TXN_SPEC must name the trusted specification directory")
        result = evaluate(sys.argv[1], Path(os.environ["TXN_SPEC"]).resolve())
    except Invalid as exc:
        result = {"valid": False, "total_makespan": None, "score": None, "reason": str(exc)}
    except InfrastructureError as exc:
        result = {"valid": False, "total_makespan": None, "score": None,
                  "reason": "evaluator infrastructure error: " + str(exc)}
        code = 1
    except Exception:
        result = {"valid": False, "total_makespan": None, "score": None,
                  "reason": "evaluator internal error"}
        code = 1
    print(json.dumps(result, separators=(",", ":"), allow_nan=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
