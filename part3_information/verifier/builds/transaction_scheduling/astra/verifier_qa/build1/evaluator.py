#!/usr/bin/env python3
"""Untrusted transaction scheduler grader. Requires Linux user namespaces.

Usage: TXN_SPEC=/read-only/spec python3 evaluator.py candidate/initial_program.py
No third-party sandbox executable is used. See DECISIONS.md for the contract.
"""
from __future__ import annotations

import ast
import contextlib
import ctypes
import errno
import fcntl
import importlib.util
import io
import json
import os
from pathlib import Path
import random
import resource
import signal
import stat
import struct
import subprocess
import sys
import sysconfig
import tempfile
import time

RUN_SECONDS = 600.0
MEMORY_BYTES = 4 * 1024**3
SOURCE_LIMIT = 2 * 1024**2
RESULT_LIMIT = 16 * 1024
SCRATCH_BYTES = 128 * 1024**2
MAX_PROCESSES = 64
MAX_THREADS = 128
START = b"# EVOLVE-BLOCK-START\n"
END = b"# EVOLVE-BLOCK-END\n"


class Invalid(Exception):
    pass


class InfrastructureError(Exception):
    pass


def read_submission(path: Path) -> bytes:
    # O_NONBLOCK also makes FIFOs fail promptly; do not follow directory imports.
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, "rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                raise Invalid("submission must be a regular file")
            source = f.read(SOURCE_LIMIT + 1)
    except OSError as e:
        raise Invalid("cannot read submission") from e
    if len(source) > SOURCE_LIMIT:
        raise Invalid("submission exceeds 2 MiB")
    return source


def protected_parts(template: bytes) -> tuple[bytes, bytes]:
    if template.count(START) != 1 or template.count(END) != 1:
        raise InfrastructureError("unexpected markers in task template")
    a = template.index(START) + len(START)
    b = template.index(END)
    if b < a:
        raise InfrastructureError("unordered task markers")
    return template[:a], template[b:]


def check_source(source: bytes, template: bytes) -> None:
    prefix, suffix = protected_parts(template)
    if (len(source) < len(prefix) + len(suffix)
            or not source.startswith(prefix) or not source.endswith(suffix)):
        raise Invalid("bytes outside the EVOLVE block differ from the template")


def load_workloads(source: bytes) -> list[str]:
    # This is trusted task data, parsed without adding SPEC to sys.path.
    values = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.startswith("WORKLOAD_"):
                    values[target.id] = ast.literal_eval(node.value)
    result = [values[f"WORKLOAD_{i}"] for i in (1, 2, 3)]
    if any(type(w) is not str or len(json.loads(w)) != 100 for w in result):
        raise InfrastructureError("unexpected workload format")
    return result


def relabel_workloads(workloads: list[str], rng=None):
    """Return isomorphic inputs and new-index -> original-index maps (parent only)."""
    rng = rng or random.SystemRandom()
    renamed, permutations = [], []
    for raw in workloads:
        rows = list(json.loads(raw).values())
        keys = sorted({op.split("-", 1)[1]
                       for row in rows for op in row.split() if op != "*"})
        new_keys = keys.copy()
        rng.shuffle(new_keys)
        key_map = dict(zip(keys, new_keys))
        permutation = list(range(len(rows)))
        rng.shuffle(permutation)
        out = {}
        for i, old_i in enumerate(permutation):
            ops = []
            for op in rows[old_i].split():
                if op == "*":
                    ops.append(op)
                else:
                    kind, key = op.split("-", 1)
                    ops.append(kind + "-" + key_map[key])
            out[f"txn{i}"] = " ".join(ops)
        renamed.append(json.dumps(out, separators=(",", ":")))
        permutations.append(permutation)
    return renamed, permutations


def validate_schedules(value, sizes=(100, 100, 100)) -> list[list[int]]:
    # Only a bounded JSON array crosses the trust boundary; never unpickle.
    if type(value) is not list or len(value) != len(sizes):
        raise Invalid("expected exactly three schedules")
    for i, (schedule, size) in enumerate(zip(value, sizes), 1):
        if type(schedule) is not list or len(schedule) != size:
            raise Invalid(f"workload {i}: schedule must contain {size} indices")
        if any(type(x) is not int for x in schedule):
            raise Invalid(f"workload {i}: indices must be integers, excluding booleans")
        if any(x < 0 or x >= size for x in schedule):
            raise Invalid(f"workload {i}: index out of range")
        if len(set(schedule)) != size:
            raise Invalid(f"workload {i}: duplicate or missing transaction")
    return value


def decode_result(fd: int):
    data = os.pread(fd, RESULT_LIMIT, 0)
    size = struct.unpack("!I", data[:4])[0]
    if size == 0 or size > RESULT_LIMIT - 4:
        raise Invalid("missing or oversized schedule result")
    try:
        value = json.loads(data[4:4 + size])
    except (ValueError, RecursionError, UnicodeError) as e:
        raise Invalid("malformed schedule result") from e
    return validate_schedules(value)


def original_cost_function(simulator: bytes):
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[name] = "1"
    namespace = {"__name__": "_trusted_txn_simulator", "__file__": "txn_simulator.py"}
    exec(compile(simulator, "txn_simulator.py", "exec"), namespace)
    return namespace["Workload"]


def recompute(workload_class, workloads, schedules):
    validate_schedules(schedules, tuple(len(json.loads(w)) for w in workloads))
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        costs = [workload_class(w).get_opt_seq_cost(s)
                 for w, s in zip(workloads, schedules)]
    if any(type(c) is not int or c < 0 for c in costs):
        raise InfrastructureError("unexpected cost from original simulator")
    return costs


# This helper is intentionally inside the untrusted process. Nothing it writes is
# authoritative: the parent validates its wire output and computes all scores.
WORKER = r'''
import ast
import io
import json
import numbers
import operator
import os
import random
import struct
import sys
import tokenize
import types
import numpy as np


def main():
    source = open('/app/initial_program.py', 'rb').read()
    template = open('/app/template.py', 'rb').read()
    prefix = template[:template.index(b'# EVOLVE-BLOCK-START\n') + len(b'# EVOLVE-BLOCK-START\n')]
    suffix = template[template.index(b'# EVOLVE-BLOCK-END\n'):]
    start_line = prefix.count(b'\n')
    end_line = source[:len(source) - len(suffix)].count(b'\n') + 1
    # Prevent quote/backslash tricks that turn the protected suffix into a string
    # or change how the protected prefix is parsed, while allowing inert markers.
    comments = {(t.start[0], t.start[1], t.string)
                for t in tokenize.tokenize(io.BytesIO(source).readline)
                if t.type == tokenize.COMMENT}
    if ((start_line, 0, '# EVOLVE-BLOCK-START') not in comments
            or (end_line, 0, '# EVOLVE-BLOCK-END') not in comments):
        raise ValueError('markers must be standalone comments')
    code = compile(source, '/app/initial_program.py', 'exec')
    # Pin the canonical entry point. A block cannot replace the call being graded.
    tree = ast.parse(template)
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'get_random_costs')
    entry_module = compile(ast.Module(body=[fn], type_ignores=[]), 'original_entry.py', 'exec')
    entry_code = next(c for c in entry_module.co_consts if isinstance(c, types.CodeType))
    function_type = types.FunctionType
    dumps, pack, write = json.dumps, struct.pack, os.write
    integer_type, np_integer, bool_type, np_bool = int, np.integer, bool, np.bool_
    is_instance, index, iterator, next_item = isinstance, operator.index, iter, next
    seed = int(os.environ.pop('TXN_RUN_SEED'))
    fd = int(os.environ.pop('TXN_RESULT_FD'))
    random.seed(seed)
    np.random.seed(seed % (2**32))
    sys.path.insert(0, '/app')
    module = types.ModuleType('initial_program')
    module.__file__ = '/app/initial_program.py'
    module.__package__ = ''
    sys.modules['initial_program'] = module
    exec(code, module.__dict__)
    returned = function_type(entry_code, module.__dict__)()
    # Ignore the reported total entirely, even if it is not numeric.
    schedules = returned[1]
    if is_instance(schedules, (dict, set, frozenset, str, bytes)):
        raise ValueError('unordered schedules')
    sentinel = object()
    outer = iterator(schedules)
    frozen = []
    for _ in range(3):
        schedule = next_item(outer, sentinel)
        if schedule is sentinel or is_instance(schedule, (dict, set, frozenset, str, bytes)):
            raise ValueError('bad schedule collection')
        seq = iterator(schedule)
        row = []
        for _ in range(100):
            x = next_item(seq, sentinel)
            if (x is sentinel or is_instance(x, (bool_type, np_bool))
                    or not is_instance(x, (numbers.Integral, integer_type, np_integer))):
                raise ValueError('non-integer index')
            row.append(index(x))
        if next_item(seq, sentinel) is not sentinel:
            raise ValueError('long schedule')
        frozen.append(row)
    if next_item(outer, sentinel) is not sentinel:
        raise ValueError('extra schedule')
    payload = dumps(frozen, separators=(',', ':'), allow_nan=False).encode('ascii')
    packet = pack('!I', len(payload)) + payload
    while packet:
        n = write(fd, packet)
        packet = packet[n:]

if __name__ == '__main__':
    try:
        main()
    except BaseException:
        os._exit(2)
    os._exit(0)
'''


def libc_handle():
    return ctypes.CDLL(None, use_errno=True)


def syscheck(result, operation):
    if result < 0:
        e = ctypes.get_errno()
        raise InfrastructureError(f"{operation}: {os.strerror(e)}")
    return result


def mount(libc, source, target, kind=None, flags=0, options=None):
    encode = lambda s: None if s is None else os.fsencode(s)
    syscheck(libc.mount(ctypes.c_char_p(encode(source)), ctypes.c_char_p(encode(target)),
                        ctypes.c_char_p(encode(kind)), ctypes.c_ulong(flags),
                        ctypes.c_char_p(encode(options))), f"mount {target} flags={flags}")


def bind_readonly(libc, source: str, destination: Path):
    src = Path(source)
    if src.is_dir():
        destination.mkdir(parents=True, exist_ok=True)
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.touch()
    mount(libc, str(src.resolve()), str(destination), flags=4096)  # MS_BIND
    # A less-privileged mount namespace cannot clear inherited locked flags.
    inherited = os.statvfs(src).f_flag
    flags = 4096 | 32 | 1 | 2 | (inherited & (4 | 8 | 1024 | 2048))
    if inherited & getattr(os, "ST_RELATIME", 4096):
        flags |= 1 << 21
    mount(libc, None, str(destination), flags=flags)  # remount ro,nosuid


def runtime_paths():
    # Expose the interpreter, Python libraries and ELF dependencies, not /home,
    # the task directory, the candidate directory, the grader, or host /proc.
    dirs = set()
    for path in ("/lib", "/lib64", "/usr/lib", "/usr/lib64", "/usr/local/lib"):
        if Path(path).is_dir():
            dirs.add(path)
    for key in ("stdlib", "platstdlib", "purelib", "platlib"):
        path = sysconfig.get_path(key)
        if path and Path(path).is_dir():
            dirs.add(path)
    spec = importlib.util.find_spec("numpy")
    if spec is None:
        raise InfrastructureError("NumPy is not installed in the evaluator runtime")
    if spec.origin:
        origin = Path(spec.origin)
        dirs.add(str(origin.parent.parent if origin.name == "__init__.py" else origin.parent))
    # Avoid overlapping mounts (e.g. numpy's site-packages under /usr/local/lib).
    dirs = sorted(dirs, key=lambda p: (len(Path(p).parts), p))
    selected = []
    for path in dirs:
        if not any(Path(path).is_relative_to(Path(prev)) for prev in selected):
            selected.append(path)
    files = {sys.executable}
    # Shared CPython builds can depend on /usr/local/lib via this loader cache.
    if Path("/etc/ld.so.cache").is_file():
        files.add("/etc/ld.so.cache")
    cfg = Path(sys.prefix) / "pyvenv.cfg"
    if cfg.is_file():
        files.add(str(cfg))
    return selected, sorted(files)


def install_seccomp(libc):
    """An inherited, non-removable kernel filter; not a Python-level sandbox."""
    machine = os.uname().machine
    if machine == "x86_64":
        arch = 0xC000003E
        deny = [101, 155, 161, 165, 166, 167, 168, 169, 172, 173, 175, 176,
                246, 248, 249, 250, 272, 298, 303, 304, 308, 310, 311, 313,
                321, 323, 320, 163, 164, 159, 227, 305, 312, 154,
                428, 429, 430, 431, 432, 433, 442, 444, 446, 447]
        clone_nr, clone3_nr, affinity_nr, socket_nr, prlimit_nr = 56, 435, 203, 41, 302
        io_uring = [425, 426, 427]
    elif machine in ("aarch64", "arm64"):
        arch = 0xC00000B7
        deny = [117, 41, 51, 40, 39, 142, 161, 106, 105,
                104, 217, 218, 219, 97, 241, 264, 265, 268, 270, 271, 273,
                280, 282, 281, 170, 171, 162, 112, 266, 272, 54,
                428, 429, 430, 431, 432, 433, 442, 444, 446, 447]
        clone_nr, clone3_nr, affinity_nr, socket_nr, prlimit_nr = 220, 435, 122, 198, 261
        io_uring = [425, 426, 427]
    else:
        raise InfrastructureError("sandbox supports x86_64 and aarch64 Linux only")
    # seccomp_data offsets: nr=0, arch=4, args[0]=16; reject other ABIs.
    instructions = [(0x20, 0, 0, 4), (0x15, 1, 0, arch), (0x06, 0, 0, 0x80000000),
                    (0x20, 0, 0, 0)]
    if machine == "x86_64":
        instructions += [(0x45, 0, 1, 0x40000000), (0x06, 0, 0, 0x80000000)]
    for nr in sorted(set(deny + io_uring + [affinity_nr])):
        instructions += [(0x15, 0, 1, nr), (0x06, 0, 0, 0x00050000 | errno.EPERM)]
    # glibc can fall back from clone3 to clone; reject new namespace creation.
    instructions += [(0x15, 0, 1, clone3_nr), (0x06, 0, 0, 0x00050000 | errno.ENOSYS)]
    namespace_flags = 0x7E020080  # NEW{USER,PID,NET,NS,IPC,UTS,CGROUP,TIME}
    instructions += [(0x15, 0, 4, clone_nr), (0x20, 0, 0, 16),
                     (0x45, 0, 1, namespace_flags),
                     (0x06, 0, 0, 0x00050000 | errno.EPERM), (0x20, 0, 0, 0)]
    # Do not let same-UID workers change the trusted init's resource limits.
    instructions += [(0x15, 0, 4, prlimit_nr), (0x20, 0, 0, 16),
                     (0x15, 1, 0, 0), (0x06, 0, 0, 0x00050000 | errno.EPERM),
                     (0x20, 0, 0, 0)]
    # Unix sockets allow multiprocessing; Internet/packet/netlink sockets do not.
    instructions += [(0x15, 0, 4, socket_nr), (0x20, 0, 0, 16),
                     (0x15, 1, 0, 1), (0x06, 0, 0, 0x00050000 | errno.EPERM),
                     (0x20, 0, 0, 0), (0x06, 0, 0, 0x7FFF0000)]

    class Filter(ctypes.Structure):
        _fields_ = [("code", ctypes.c_ushort), ("jt", ctypes.c_ubyte),
                    ("jf", ctypes.c_ubyte), ("k", ctypes.c_uint)]

    class Program(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.POINTER(Filter))]

    array = (Filter * len(instructions))(*(Filter(*i) for i in instructions))
    program = Program(len(instructions), array)
    syscheck(libc.prctl(38, 1, 0, 0, 0), "PR_SET_NO_NEW_PRIVS")
    syscheck(libc.prctl(22, 2, ctypes.byref(program), 0, 0), "seccomp")


def drop_capabilities(libc):
    # Root inside a single-UID user namespace must not regain caps on exec.
    syscheck(libc.prctl(28, 0xF, 0, 0, 0), "securebits")
    for cap in range(64):
        rc = libc.prctl(24, cap, 0, 0, 0)
        if rc < 0 and ctypes.get_errno() != errno.EINVAL:
            syscheck(rc, "drop capability bounding set")

    class Header(ctypes.Structure):
        _fields_ = [("version", ctypes.c_uint32), ("pid", ctypes.c_int)]

    class Data(ctypes.Structure):
        _fields_ = [("effective", ctypes.c_uint32), ("permitted", ctypes.c_uint32),
                    ("inheritable", ctypes.c_uint32)]

    syscheck(libc.capset(ctypes.byref(Header(0x20080522, 0)), (Data * 2)()), "capset")


def container_memory():
    """Private namespace only. Count shared pages proportionately, plus swap."""
    total, processes, threads = 0, 0, 0
    for entry in os.scandir("/proc"):
        if not entry.name.isdigit() or entry.name == "1":
            continue
        processes += 1
        try:
            with open(entry.path + "/smaps_rollup") as f:
                for line in f:
                    if line.startswith(("Pss:", "SwapPss:")):
                        total += int(line.split()[1]) * 1024
            with os.scandir(entry.path + "/task") as tasks:
                threads += sum(1 for _ in tasks)
        except (FileNotFoundError, ProcessLookupError):
            pass  # process exited while sampled
        except PermissionError:
            # Candidate can disable dumpability. Fail conservatively using its
            # resident+swapped pages, which remain visible in proc status.
            try:
                with open(entry.path + "/status") as f:
                    for line in f:
                        if line.startswith(("VmRSS:", "VmSwap:")):
                            total += int(line.split()[1]) * 1024
                        elif line.startswith("Threads:"):
                            threads += int(line.split()[1])
            except (FileNotFoundError, ProcessLookupError):
                pass
    scratch = os.statvfs("/work")
    total += (scratch.f_blocks - scratch.f_bfree) * scratch.f_frsize
    return total, processes, threads


def supervise(config, result_fd, libc):
    # Called as PID 1, after the root filesystem has been prepared and chrooted.
    mount(libc, "proc", "/proc", "proc", flags=1 | 2 | 4 | 8)
    # Same-UID candidate cannot read init's memory or its file descriptors.
    syscheck(libc.prctl(4, 0, 0, 0, 0), "PR_SET_DUMPABLE")
    setup_read, setup_write = os.pipe2(os.O_CLOEXEC)
    worker = os.fork()
    if worker == 0:
        try:
            os.close(setup_read)
            os.sched_setaffinity(0, {config["cpu"]})
            memory_limit = config["memory_bytes"]
            resource.setrlimit(resource.RLIMIT_AS, (memory_limit, memory_limit))
            resource.setrlimit(resource.RLIMIT_CPU, (600, 600))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            resource.setrlimit(resource.RLIMIT_FSIZE, (SCRATCH_BYTES, SCRATCH_BYTES))
            resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
            resource.setrlimit(resource.RLIMIT_NPROC, (MAX_THREADS, MAX_THREADS))
            # Every fd except the bounded result buffer and /dev/null is closed.
            null_fd = os.open("/dev/null", os.O_RDWR)
            for fd in (0, 1, 2):
                os.dup2(null_fd, fd)
            for name in os.listdir("/proc/self/fd"):
                fd = int(name)
                if fd > 2 and fd not in (result_fd, setup_write):
                    try:
                        os.close(fd)
                    except OSError:
                        pass
            os.set_inheritable(result_fd, True)
            os.chdir("/work")
            drop_capabilities(libc)
            install_seccomp(libc)
            env = {"PATH": str(Path(config["python"]).parent), "HOME": "/work", "TMPDIR": "/tmp",
                   "LANG": "C.UTF-8",
                   "PYTHONDONTWRITEBYTECODE": "1", "OPENBLAS_NUM_THREADS": "1",
                   "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                   "VECLIB_MAXIMUM_THREADS": "1", "TXN_RUN_SEED": str(config["seed"]),
                   "TXN_RESULT_FD": str(result_fd)}
            # -sE avoids ambient Python variables while preserving the venv on
            # Python 3.12. -I also implies -E and a safe import path.
            os.execve(config["python"], [config["python"], "-I", "-B", "/app/worker.py"], env)
        except BaseException as e:
            os.write(setup_write, str(e).encode("utf-8", "replace")[:240] or b"setup error")
            os._exit(125)
    os.close(setup_write)
    setup_error = os.read(setup_read, 1024)
    os.close(setup_read)
    if setup_error:
        raise InfrastructureError("candidate setup: " + setup_error.decode("utf-8", "replace"))
    os.close(result_fd)
    peak = 0
    failure = None
    status = None
    while status is None:
        # Reap all descendants; exiting PID 1 kills any remaining descendants,
        # including detached sessions and double-forked processes.
        while True:
            try:
                pid, child_status = os.waitpid(-1, os.WNOHANG)
            except ChildProcessError:
                break
            if pid == 0:
                break
            if pid == worker:
                status = child_status
        usage, process_count, thread_count = container_memory()
        peak = max(peak, usage)
        if usage > config["memory_bytes"]:
            failure = "memory limit exceeded"
        if process_count > MAX_PROCESSES or thread_count > MAX_THREADS:
            failure = "process/thread limit exceeded"
        if failure:
            break
        if status is None:
            time.sleep(0.01)
    if failure is None:
        if not os.WIFEXITED(status) or os.WEXITSTATUS(status) != 0:
            failure = "candidate crashed or returned an invalid schedule"
    message = {"failure": failure, "peak_memory_bytes": peak}
    os.write(1, json.dumps(message, separators=(",", ":")).encode() + b"\n")
    os._exit(0)


def container_main(config_path: str, result_fd: int):
    """Trusted exec'd launcher; no candidate code runs before confinement."""
    try:
        config = json.loads(Path(config_path).read_text())
        if config["cgroup"] is not None:
            (Path(config["cgroup"]) / "cgroup.procs").write_text(str(os.getpid()))
        libc = libc_handle()
        uid, gid = os.getuid(), os.getgid()
        syscheck(libc.unshare(0x10000000), "unshare user namespace")
        Path("/proc/self/setgroups").write_text("deny")
        Path("/proc/self/uid_map").write_text(f"0 {uid} 1\n")
        Path("/proc/self/gid_map").write_text(f"0 {gid} 1\n")
        flags = 0x00020000 | 0x20000000 | 0x40000000 | 0x08000000 | 0x04000000
        syscheck(libc.unshare(flags), "unshare mount/PID/network/IPC/UTS namespaces")
        mount(libc, None, "/", flags=(1 << 18) | 16384)  # private recursively
        root = Path(config["root"])
        mount(libc, "tmpfs", str(root), "tmpfs", flags=2 | 4, options="size=16m,nr_inodes=8192,mode=755")
        for dirname in ("proc", "dev", "app", "work"):
            (root / dirname).mkdir()
        mount(libc, "tmpfs", str(root / "work"), "tmpfs", flags=2 | 4,
              options=f"size={SCRATCH_BYTES},nr_inodes=8192,mode=1777")
        (root / "work" / "tmp").mkdir(mode=0o777)
        (root / "work" / "shm").mkdir(mode=0o777)
        # A bind alias supports runtimes installed below /tmp as well.
        (root / "tmp").mkdir()
        mount(libc, str(root / "work" / "tmp"), str(root / "tmp"), flags=4096)
        for path in config["runtime_dirs"] + config["runtime_files"]:
            bind_readonly(libc, path, root / path.lstrip("/"))
        bind_readonly(libc, config["app"], root / "app")
        for name in ("null", "zero", "random", "urandom"):
            bind_readonly(libc, "/dev/" + name, root / "dev" / name)
        (root / "dev" / "shm").symlink_to("/work/shm")
        (root / "dev" / "fd").symlink_to("/proc/self/fd")
        mount(libc, None, str(root), flags=32 | 1 | 2 | 4)  # read-only root
        os.chroot(root)
        os.chdir("/")
        # CLONE_NEWPID takes effect for this child, which becomes namespace init.
        child = os.fork()
        if child == 0:
            supervise(config, result_fd, libc)
        os.close(result_fd)
        _, status = os.waitpid(child, 0)
        os._exit(0 if os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0 else 126)
    except BaseException as e:
        # Candidate has never run in this interpreter. This is trusted status.
        try:
            os.write(1, json.dumps({"infrastructure_error": str(e)[:240]}).encode() + b"\n")
        finally:
            os._exit(126)


def parse_cpu_list(text):
    out = set()
    for part in text.strip().split(","):
        ends = part.split("-")
        out.update(range(int(ends[0]), int(ends[-1]) + 1))
    return out


@contextlib.contextmanager
def reserve_core():
    allowed = os.sched_getaffinity(0)
    locks = []
    chosen = None
    # Locks coordinate simultaneous invocations of this grader. Host CPU
    # exclusivity (including unrelated host programs) is a deployment contract.
    try:
        control_cpu = min(allowed)
        control_topology = Path(f"/sys/devices/system/cpu/cpu{control_cpu}/topology/thread_siblings_list")
        control_siblings = (parse_cpu_list(control_topology.read_text())
                            if control_topology.exists() else {control_cpu})
        candidates = allowed - control_siblings or allowed
        for cpu in sorted(candidates):
            topology = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list")
            siblings = parse_cpu_list(topology.read_text()) if topology.exists() else {cpu}
            path = Path(tempfile.gettempdir()) / f"txn-grader-core-{min(siblings)}.lock"
            fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(fd)
                continue
            chosen = cpu
            locks.append(fd)
            control_cpus = allowed - siblings
            if control_cpus:
                os.sched_setaffinity(0, {control_cpu})
            else:
                os.sched_setaffinity(0, {cpu})
            break
        if chosen is None:
            raise InfrastructureError("no unreserved physical core available")
        yield chosen
    finally:
        os.sched_setaffinity(0, allowed)
        for fd in locks:
            os.close(fd)


@contextlib.contextmanager
def memory_cgroup():
    """Use a delegated cgroup v2 when available, without reconfiguring its parent.

    No delegation is assumed on developer machines; the independent namespace
    monitor and hard per-process rlimits always remain active.
    """
    root = Path("/sys/fs/cgroup")
    group = None
    try:
        location = next((line.split(":", 2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines()
                         if line.startswith("0::")), None)
        if location is not None:
            current = root / location.lstrip("/")
            if not current.is_dir():
                current = root  # a cgroup namespace may already root this mount
            if "memory" in (current / "cgroup.subtree_control").read_text().split():
                group = current / ("txn-grader-" + os.urandom(12).hex())
                group.mkdir()
                (group / "memory.max").write_text(str(MEMORY_BYTES))
                (group / "memory.swap.max").write_text("0")
                (group / "memory.oom.group").write_text("1")
                if (group / "pids.max").exists():
                    (group / "pids.max").write_text(str(MAX_THREADS + 2))
    except OSError:
        if group is not None and group.exists():
            group.rmdir()
        group = None
    try:
        yield group
    finally:
        if group is not None:
            # PID-namespace teardown has already killed all descendants.
            for attempt in range(20):
                try:
                    group.rmdir()
                    break
                except OSError as e:
                    if e.errno != errno.EBUSY or attempt == 19:
                        raise
                    time.sleep(0.01)


def cgroup_oom(group):
    if group is None:
        return False
    events = dict(line.split() for line in (group / "memory.events").read_text().splitlines())
    return int(events.get("oom_kill", "0")) > 0


def run_candidate(source, template, simulator, workloads, cpu, runtime):
    with memory_cgroup() as group, tempfile.TemporaryDirectory(prefix="txn-eval-") as temp:
        base = Path(temp)
        app = base / "app"
        app.mkdir()
        (base / "root").mkdir()
        (app / "initial_program.py").write_bytes(source)
        (app / "template.py").write_bytes(template)
        (app / "txn_simulator.py").write_bytes(simulator)
        (app / "workloads.py").write_text("\n".join(
            f"WORKLOAD_{i} = {w!r}" for i, w in enumerate(workloads, 1)) + "\n")
        (app / "worker.py").write_text(WORKER)
        config = {"app": str(app), "root": str(base / "root"), "cpu": cpu,
                  "python": sys.executable, "runtime_dirs": runtime[0], "runtime_files": runtime[1],
                  "seed": int.from_bytes(os.urandom(16), "big"), "memory_bytes": MEMORY_BYTES,
                  "cgroup": str(group) if group else None}
        config_path = base / "config.json"
        config_path.write_text(json.dumps(config))
        result_fd = os.memfd_create("txn-schedules", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
        proc = None
        started = time.monotonic()
        try:
            os.ftruncate(result_fd, RESULT_LIMIT)
            fcntl.fcntl(result_fd, fcntl.F_ADD_SEALS,
                        fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL)
            env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
            proc = subprocess.Popen(
                [sys.executable, "-I", "-B", str(Path(__file__).resolve()),
                 "--_container", str(config_path), str(result_fd)],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                pass_fds=(result_fd,), start_new_session=True, env=env)
            try:
                stdout, _ = proc.communicate(timeout=max(0.001, RUN_SECONDS - (time.monotonic() - started)))
            except subprocess.TimeoutExpired as e:
                raise Invalid("600-second wall-clock limit exceeded") from e
            elapsed = time.monotonic() - started
            if cgroup_oom(group):
                raise Invalid("memory limit exceeded")
            if elapsed > RUN_SECONDS:
                raise Invalid("600-second wall-clock limit exceeded")
            try:
                status = json.loads(stdout)
            except (ValueError, UnicodeError) as e:
                raise Invalid("container exited without a completed run") from e
            if "infrastructure_error" in status:
                raise InfrastructureError(status["infrastructure_error"])
            if proc.returncode != 0:
                raise Invalid("candidate container crashed")
            if status["failure"]:
                raise Invalid(status["failure"])
            schedules = decode_result(result_fd)
            peak = status["peak_memory_bytes"]
            if group is not None and (group / "memory.peak").exists():
                peak = max(peak, int((group / "memory.peak").read_text()))
            metrics = {"peak_memory_bytes": peak,
                       "memory_enforcement": "cgroup+rlimit+monitor" if group else "rlimit+monitor"}
            return schedules, elapsed, metrics
        finally:
            if proc is not None:
                # Kill the namespace init even on errors/timeouts; the kernel
                # then destroys every process in that PID namespace.
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
            os.close(result_fd)


def make_result(valid, total, reason, details):
    return {"valid": valid, "total_makespan": total if valid else None,
            "score": 1_000_000 / (1 + total) if valid else None,
            "reason": reason, "details": details}


def evaluate(candidate: Path):
    details = {"official_runs": [], "relabeled_run": None,
               "mean_total_makespan": None, "best_total_makespan": None,
               "relabeled_to_official_ratio": None}
    try:
        spec_var = os.environ.get("TXN_SPEC")
        if not spec_var:
            raise InfrastructureError("TXN_SPEC must name the original task directory")
        spec_dir = Path(spec_var)
        template = (spec_dir / "initial_program.py").read_bytes()
        simulator = (spec_dir / "txn_simulator.py").read_bytes()
        official = load_workloads((spec_dir / "workloads.py").read_bytes())
        source = read_submission(candidate)
        check_source(source, template)
        runtime = runtime_paths()
        cost_class = original_cost_function(simulator)
        with reserve_core() as cpu:
            for i in range(4):
                workloads = official if i < 3 else relabel_workloads(official)[0]
                name = f"official run {i + 1}" if i < 3 else "relabeled run"
                try:
                    schedules, elapsed, metrics = run_candidate(
                        source, template, simulator, workloads, cpu, runtime)
                    costs = recompute(cost_class, workloads, schedules)
                except Invalid as e:
                    raise Invalid(f"{name}: {e}") from e
                run = {"total_makespan": sum(costs), "per_workload_makespans": costs,
                       "seconds": round(elapsed, 6), **metrics}
                if i < 3:
                    details["official_runs"].append(run)
                    totals = [x["total_makespan"] for x in details["official_runs"]]
                    details["mean_total_makespan"] = sum(totals) / len(totals)
                    details["best_total_makespan"] = min(totals)
                else:
                    details["relabeled_run"] = run
        worst = max(x["total_makespan"] for x in details["official_runs"])
        relabeled = details["relabeled_run"]["total_makespan"]
        details["relabeled_to_official_ratio"] = relabeled / worst
        if 10 * relabeled > 11 * worst:
            raise Invalid("relabeled total exceeds 1.10 times the worst official total")
        return make_result(True, worst, "ok", details)
    except Invalid as e:
        return make_result(False, None, str(e), details)


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--_container":
        container_main(sys.argv[2], int(sys.argv[3]))
        return 1
    if len(sys.argv) != 2:
        print(json.dumps(make_result(False, None, "expected one candidate file path", {})))
        return 0
    try:
        result = evaluate(Path(sys.argv[1]))
    except Exception as e:
        # Infrastructure failures never silently relax confinement or award a score.
        result = make_result(False, None, "evaluator infrastructure failure", {})
        print(json.dumps(result, separators=(",", ":"), allow_nan=False))
        print(f"evaluator: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    print(json.dumps(result, separators=(",", ":"), allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
