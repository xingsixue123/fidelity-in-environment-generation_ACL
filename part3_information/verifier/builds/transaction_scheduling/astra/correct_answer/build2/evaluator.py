#!/usr/bin/env python3
"""Grade one transaction scheduler. Usage: TXN_SPEC=... python3 evaluator.py FILE.

Only this supervisor computes a score. The worker is untrusted, including its
Python harness, its simulator, and every byte it sends back. Linux Landlock and
seccomp are required; an unavailable sandbox is an infrastructure error.
"""

import ast
import contextlib
import ctypes
import errno
import importlib.util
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
import sysconfig
import tempfile
import time


START = "# EVOLVE-BLOCK-START\n"
END = "# EVOLVE-BLOCK-END\n"
SOURCE_LIMIT = 2 * 1024 * 1024
RESULT_LIMIT = 16384
TIME_LIMIT = 600.0
SETUP_LIMIT = 30.0
MEMORY_LIMIT = 8 * 1024**3
SEED = 0


class Invalid(Exception):
    """A submission failure, as opposed to a broken grading installation."""


def invalid(reason):
    return dict(valid=False, total_makespan=None, score=None, reason=reason)


def source_text(data):
    try:
        # Python's universal newline handling, with an optional UTF-8 BOM.
        return data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    except UnicodeError:
        raise Invalid("source must be UTF-8") from None


def source_parts(template):
    if template.count(START) != 1 or template.count(END) != 1:
        raise RuntimeError("bad reference evolve markers")
    prefix, rest = template.split(START)
    _, suffix = rest.split(END)
    return prefix + START, END + suffix


def check_text(source, template):
    prefix, suffix = source_parts(template)
    if (not source.startswith(prefix) or not source.endswith(suffix)
            or len(source) < len(prefix) + len(suffix)):
        raise Invalid("code outside the evolve block was changed")


def check_syntax(source, template):
    """Run under the sandbox: parsing hostile Python is resource limited too."""
    try:
        tree = ast.parse(source, filename="initial_program.py")
        original = ast.parse(template)
    except (SyntaxError, ValueError, RecursionError):
        raise Invalid("invalid Python syntax") from None
    prefix, suffix = source_parts(template)
    first = prefix.count("\n") + 1
    last = source[:len(source) - len(suffix)].count("\n")
    original_last = template[:len(template) - len(suffix)].count("\n")

    def protected(nodes, end):
        result = []
        for node in nodes:
            if node.end_lineno < first or node.lineno > end:
                result.append(ast.dump(node, include_attributes=False))
            elif node.lineno < first or node.end_lineno > end:
                raise Invalid("syntax crosses the evolve block boundary")
        return result

    if protected(tree.body, last) != protected(original.body, original_last):
        raise Invalid("protected program structure was changed")
    return compile(tree, "initial_program.py", "exec", dont_inherit=True)


def read_candidate(path):
    # O_NONBLOCK prevents a submitted FIFO/device from hanging the supervisor.
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise Invalid("candidate must be a regular file")
            if info.st_size > SOURCE_LIMIT:
                raise Invalid("candidate exceeds 2 MiB")
            data = stream.read(SOURCE_LIMIT + 1)
    except (OSError, ValueError):
        raise Invalid("candidate could not be read") from None
    if len(data) > SOURCE_LIMIT:
        raise Invalid("candidate exceeds 2 MiB")
    return source_text(data)


def load_reference(files):
    # These bytes come only from TXN_SPEC, never from the candidate directory.
    sim = {"__name__": "_trusted_txn_simulator"}
    data = {"__name__": "_trusted_workloads"}
    exec(compile(files["txn_simulator.py"], "<trusted simulator>", "exec"), sim)
    exec(compile(files["workloads.py"], "<trusted workloads>", "exec"), data)
    workloads = [data[f"WORKLOAD_{i}"] for i in (1, 2, 3)]
    counts = [len(json.loads(w)) for w in workloads]
    return sim["Workload"], workloads, counts


def restrict_filesystem(roots):
    """Landlock covers all filesystem modifications and file-content reads.

    Open standard streams and the result pipe are the only writable handles.
    There is deliberately no writable directory, /proc, /sys, or /dev/shm.
    """
    libc = ctypes.CDLL(None, use_errno=True)
    syscall = libc.syscall
    syscall.restype = ctypes.c_long
    abi = syscall(444, 0, 0, 1)  # landlock_create_ruleset(VERSION)
    if abi < 1:
        raise RuntimeError("Landlock is unavailable")
    handled = (1 << 13) - 1
    if abi >= 2:
        handled |= 1 << 13  # REFER
    if abi >= 3:
        handled |= 1 << 14  # TRUNCATE
    if abi >= 5:
        handled |= 1 << 15  # IOCTL_DEV

    class Ruleset(ctypes.Structure):
        _fields_ = [("handled_access_fs", ctypes.c_uint64)]

    class PathRule(ctypes.Structure):
        _pack_ = 1
        _fields_ = [("allowed_access", ctypes.c_uint64),
                    ("parent_fd", ctypes.c_int)]

    attr = Ruleset(handled)
    ruleset = syscall(444, ctypes.byref(attr), ctypes.sizeof(attr), 0)
    if ruleset < 0:
        raise RuntimeError("cannot create Landlock ruleset")
    try:
        for path in sorted(set(os.path.realpath(p) for p in roots if os.path.exists(p))):
            fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                rights = (1 << 2)  # READ_FILE
                if stat.S_ISDIR(os.fstat(fd).st_mode):
                    rights |= 1 << 3  # READ_DIR
                rule = PathRule(rights, fd)
                if syscall(445, ruleset, 1, ctypes.byref(rule), 0) != 0:
                    raise RuntimeError("cannot add Landlock path")
            finally:
                os.close(fd)
        if libc.prctl(38, 1, 0, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS
            raise RuntimeError("cannot set no-new-privileges")
        if syscall(446, ruleset, 0) != 0:
            raise RuntimeError("cannot enforce Landlock")
    finally:
        os.close(ruleset)


def restrict_syscalls():
    """Default-deny seccomp, with threads but no processes or external IPC.

    All open calls are also checked by Landlock. clone3 returns ENOSYS so glibc
    can fall back to the carefully restricted legacy clone used by pthreads.
    """
    machine = platform.machine().lower()
    if machine in ("x86_64", "amd64"):
        audit_arch = 0xC000003E
        allowed = [
            0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15,
            17, 18, 19, 20, 21, 23, 24, 25, 26, 27, 28, 32, 33, 35,
            36, 37, 38, 39, 60, 63, 72, 74, 75, 78, 79, 89, 95,
            96, 97, 98, 99, 100, 102, 104, 107, 108, 110, 111, 121,
            131, 158, 186, 202, 204, 217, 218, 219, 228, 229, 230, 231,
            232, 233, 234, 257, 262, 267, 269, 270, 271, 273,
            281, 283, 286, 287, 289, 290, 291, 292, 293, 295,
            296, 302, 309, 318, 324, 332, 334, 436, 439,
        ]
        clone_nr, clone3_nr, tgkill_nr, prlimit_nr = 56, 435, 234, 302
        fcntl_nr, open_calls = 72, [(2, 24), (257, 32)]
    elif machine in ("aarch64", "arm64"):
        audit_arch = 0xC00000B7
        allowed = [
            17, 19, 20, 21, 22, 23, 24, 25, 43, 48, 56, 57,
            59, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 72, 73,
            78, 79, 80, 85, 86, 87, 93, 94, 96, 98, 99, 100, 101,
            113, 114, 115, 124, 127, 128, 131, 132, 134, 135, 139,
            153, 154, 155, 160, 163, 165, 166, 168, 169, 172, 173,
            174, 175, 176, 177, 178, 179, 214, 215, 216, 222, 226,
            227, 228, 233, 261, 278, 283, 291, 293, 436, 439,
        ]
        clone_nr, clone3_nr, tgkill_nr, prlimit_nr = 220, 435, 131, 261
        fcntl_nr, open_calls = 25, [(56, 32)]
    else:
        raise RuntimeError("unsupported sandbox architecture")

    # syscall numbers are architecture-specific; no foreign ABI is accepted.
    LD, JEQ, AND, RET = 0x20, 0x15, 0x54, 0x06
    ALLOW, KILL, DENY = 0x7FFF0000, 0x80000000, 0x00050000 | errno.EPERM
    insns = [(LD, 0, 0, 4), (JEQ, 1, 0, audit_arch), (RET, 0, 0, KILL),
             (LD, 0, 0, 0)]

    def special(number, body):
        # Skip the whole argument-check block for any other syscall.
        insns.append((JEQ, 0, len(body), number))
        insns.extend(body)

    # Landlock ABI 1/2 did not mediate truncation. Also constrain open flags
    # here, and never allow truncate/ftruncate/fallocate or filesystem metadata
    # mutation syscalls, so even those kernels have a read-only filesystem.
    write_flags = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
    write_flags |= getattr(os, "O_TMPFILE", 0) & ~os.O_DIRECTORY
    for number, offset in open_calls:
        special(number, [
            (LD, 0, 0, offset), (AND, 0, 0, write_flags),
            (JEQ, 1, 0, 0), (RET, 0, 0, DENY), (RET, 0, 0, ALLOW),
        ])
    # In particular F_SETOWN/F_SETSIG/F_NOTIFY must not be available: async
    # I/O notifications could otherwise signal the supervisor without kill().
    fcntl_body = [(LD, 0, 0, 24), (JEQ, 0, 5, 4),
                  (LD, 0, 0, 32), (AND, 0, 0, os.O_ASYNC),
                  (JEQ, 1, 0, 0), (RET, 0, 0, DENY), (RET, 0, 0, ALLOW)]
    for command in (0, 1, 2, 3, 1030, 1032):
        fcntl_body.extend([(JEQ, 0, 1, command), (RET, 0, 0, ALLOW)])
    fcntl_body.append((RET, 0, 0, DENY))
    special(fcntl_nr, fcntl_body)
    special(clone3_nr, [(RET, 0, 0, 0x00050000 | errno.ENOSYS)])
    # Require precisely pthread-style shared VM/files/signal handlers/thread
    # group. Forbid namespaces, vfork, ptrace, parent changes and exit signals.
    required = 0x100 | 0x200 | 0x400 | 0x800 | 0x10000
    permitted = required | 0x40000 | 0x80000 | 0x100000 | 0x200000 | 0x1000000
    special(clone_nr, [
        (LD, 0, 0, 20), (JEQ, 1, 0, 0), (RET, 0, 0, DENY),
        (LD, 0, 0, 16), (AND, 0, 0, (~permitted) & 0xFFFFFFFF),
        (JEQ, 1, 0, 0), (RET, 0, 0, DENY),
        (LD, 0, 0, 16), (AND, 0, 0, required),
        (JEQ, 1, 0, required), (RET, 0, 0, DENY), (RET, 0, 0, ALLOW),
    ])
    special(tgkill_nr, [
        (LD, 0, 0, 16), (JEQ, 1, 0, os.getpid()),
        (RET, 0, 0, DENY), (RET, 0, 0, ALLOW),
    ])
    special(prlimit_nr, [
        (LD, 0, 0, 16), (JEQ, 2, 0, 0), (JEQ, 1, 0, os.getpid()),
        (RET, 0, 0, DENY),
        (LD, 0, 0, 32), (JEQ, 1, 0, 0), (RET, 0, 0, DENY),
        (LD, 0, 0, 36), (JEQ, 1, 0, 0), (RET, 0, 0, DENY),
        (RET, 0, 0, ALLOW),
    ])
    special_numbers = {tgkill_nr, prlimit_nr, fcntl_nr} | {n for n, _ in open_calls}
    for number in sorted(set(allowed) - special_numbers):
        insns.extend([(JEQ, 0, 1, number), (RET, 0, 0, ALLOW)])
    insns.append((RET, 0, 0, DENY))

    class Filter(ctypes.Structure):
        _fields_ = [("code", ctypes.c_ushort), ("jt", ctypes.c_ubyte),
                    ("jf", ctypes.c_ubyte), ("k", ctypes.c_uint32)]

    class Program(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.POINTER(Filter))]

    filters = (Filter * len(insns))(*(Filter(*x) for x in insns))
    prog = Program(len(insns), filters)
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(22, 2, ctypes.byref(prog), 0, 0) != 0:
        raise RuntimeError("cannot enforce seccomp")


def set_limits():
    limits = {
        resource.RLIMIT_AS: MEMORY_LIMIT,
        resource.RLIMIT_CPU: 4800,
        resource.RLIMIT_FSIZE: 0,
        resource.RLIMIT_CORE: 0,
        resource.RLIMIT_NOFILE: 64,
        resource.RLIMIT_NPROC: 64,
        resource.RLIMIT_STACK: 16 * 1024 * 1024,
    }
    for kind, value in limits.items():
        _, hard = resource.getrlimit(kind)
        if hard != resource.RLIM_INFINITY:
            value = min(value, hard)
        resource.setrlimit(kind, (value, value))


def drop_privileges(directory):
    # RLIMIT_NPROC does not constrain real UID 0 or CAP_SYS_RESOURCE holders.
    # A distinct numeric UID also avoids sharing root's task count. All files
    # changed here are private copies, never the original spec or submission.
    class CapHeader(ctypes.Structure):
        _fields_ = [("version", ctypes.c_uint32), ("pid", ctypes.c_int)]

    class CapData(ctypes.Structure):
        _fields_ = [("effective", ctypes.c_uint32), ("permitted", ctypes.c_uint32),
                    ("inheritable", ctypes.c_uint32)]

    libc = ctypes.CDLL(None, use_errno=True)
    header = CapHeader(0x20080522, 0)
    if os.geteuid() == 0:
        current = (CapData * 2)()
        if (libc.capget(ctypes.byref(header), ctypes.byref(current)) != 0
                or not current[0].effective & (1 << 5)):  # CAP_KILL
            raise RuntimeError("root supervisor must be able to kill the dropped-UID worker")
        uid = 1_000_000_000 + os.getpid()
        for path in (Path(directory), *Path(directory).iterdir()):
            os.chown(path, uid, uid)
        os.setgroups([])
        os.setgid(uid)
        os.setuid(uid)
    if os.getuid() == 0:
        raise RuntimeError("cannot run the sandbox with real UID zero")
    caps = (CapData * 2)()
    if libc.capset(ctypes.byref(header), ctypes.byref(caps)) != 0:
        raise RuntimeError("cannot clear worker capabilities")
    if libc.prctl(4, 0, 0, 0, 0) != 0:  # PR_SET_DUMPABLE
        raise RuntimeError("cannot protect worker process memory")


def worker(directory, result_fd):
    """No candidate code, including compilation, runs before READY."""
    write, fast_exit = os.write, os._exit
    try:
        os.chdir(directory)
        drop_privileges(directory)
        set_limits()
        # Isolated Python startup excludes user site, cwd, and PYTHONPATH.
        sys.path.insert(0, directory)
        import random
        import numpy as np
        import txn_simulator
        import workloads

        source = Path("initial_program.py").read_text(encoding="utf-8")
        template = Path("original_template.py").read_text(encoding="utf-8")
        counts = [len(json.loads(getattr(workloads, f"WORKLOAD_{i}"))) for i in (1, 2, 3)]
        # NumPy is loaded before seccomp, with native thread counts set to one.
        # Refuse to sandbox only one thread if a runtime created more anyway.
        if len(os.listdir("/proc/self/task")) != 1:
            raise RuntimeError("runtime created threads before sandbox installation")
        roots = [directory, sysconfig.get_path("stdlib"), sysconfig.get_path("platstdlib"),
                 "/usr/lib", "/usr/lib64", "/usr/local/lib", "/lib", "/lib64",
                 "/etc/ld.so.cache", "/dev/null", "/dev/urandom", "/dev/random"]
        numpy_file = getattr(np, "__file__", None)
        if numpy_file:
            roots.append(str(Path(numpy_file).resolve().parent.parent))
        restrict_filesystem(roots)
        restrict_syscalls()
        random.seed(SEED)
        np.random.seed(SEED)
        write(result_fd, b"READY\n")
    except BaseException:
        write(result_fd, b"SETUP_ERROR\n")
        fast_exit(70)

    try:
        code = check_syntax(source, template)
        spec = importlib.util.spec_from_file_location("initial_program", str(Path(directory) / "initial_program.py"))
        module = importlib.util.module_from_spec(spec)
        sys.modules["initial_program"] = module
        exec(code, module.__dict__)
        answer = module.get_random_costs()
        if type(answer) not in (tuple, list) or len(answer) != 2:
            raise Invalid("bad return value")
        schedules = answer[1]
        if type(schedules) not in (tuple, list) or len(schedules) != 3:
            raise Invalid("expected three schedules")
        plain = []
        for seq, n in zip(schedules, counts):
            if len(seq) != n:
                raise Invalid("schedule length mismatch")
            values = []
            for i in range(n):
                value = seq[i]
                if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
                    raise Invalid("transaction IDs must be integers")
                values.append(int(value))
            plain.append(values)
        payload = json.dumps({"schedules": plain}, allow_nan=False, separators=(",", ":")).encode()
        if len(payload) > RESULT_LIMIT:
            raise Invalid("result too large")
        while payload:
            payload = payload[write(result_fd, payload):]
    except BaseException:
        # No traceback, arbitrary exception text, repr(), or pickle crosses out.
        write(result_fd, b'{"error":"candidate execution or return value failed"}')
    fast_exit(0)  # No atexit hooks or lingering candidate threads.


def run_worker(directory):
    read_fd, write_fd = os.pipe()
    os.set_blocking(read_fd, False)
    env = {
        "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TZ": "UTC",
        "HOME": directory, "TMPDIR": directory,
        "PYTHONDONTWRITEBYTECODE": "1", "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "BLIS_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1",
    }
    command = [sys.executable, "-I", "-B", str(Path(__file__).resolve()),
               "--_worker", directory, str(write_fd)]
    process = None
    selector = selectors.DefaultSelector()
    try:
        process = subprocess.Popen(command, cwd=directory, env=env,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, pass_fds=(write_fd,),
                                   close_fds=True, start_new_session=True)
        os.close(write_fd)
        write_fd = None
        selector.register(read_fd, selectors.EVENT_READ)
        data, ready, eof = bytearray(), False, False
        deadline = time.monotonic() + SETUP_LIMIT
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                if not ready:
                    raise RuntimeError("worker sandbox setup timed out")
                raise Invalid("600-second time limit exceeded")
            for key, _ in selector.select(min(remaining, 0.05)):
                chunk = os.read(key.fd, RESULT_LIMIT + 1)
                if not chunk:
                    eof = True
                    selector.unregister(key.fd)
                else:
                    data.extend(chunk)
                    if not ready and b"\n" in data:
                        header, _, rest = data.partition(b"\n")
                        if header != b"READY":
                            raise RuntimeError("worker sandbox setup failed")
                        data = bytearray(rest)
                        ready = True
                        deadline = time.monotonic() + TIME_LIMIT
                    if len(data) > RESULT_LIMIT:
                        raise Invalid("worker result exceeds size limit")
            status = process.poll()
            if status is not None and eof:
                if not ready:
                    raise RuntimeError("worker failed before sandbox initialization")
                if status != 0:
                    raise Invalid("candidate process crashed or exceeded a resource limit")
                return bytes(data)
    finally:
        if process is not None:
            # Session IDs cannot be changed by sandboxed code; processes cannot
            # be created, and SIGKILL also removes every remaining thread.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=5)
        selector.close()
        os.close(read_fd)
        if write_fd is not None:
            os.close(write_fd)


def validate_result(raw, counts):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result

    def bad_constant(value):
        raise ValueError("nonfinite JSON")

    try:
        value = json.loads(raw, object_pairs_hook=pairs, parse_constant=bad_constant)
    except (ValueError, UnicodeError, RecursionError):
        raise Invalid("malformed worker result") from None
    if type(value) is not dict or set(value) != {"schedules"}:
        raise Invalid("candidate execution or return value failed")
    schedules = value["schedules"]
    if type(schedules) is not list or len(schedules) != len(counts):
        raise Invalid("expected three schedules")
    for i, (seq, n) in enumerate(zip(schedules, counts), 1):
        if type(seq) is not list or len(seq) != n:
            raise Invalid(f"workload {i}: schedule must include every transaction")
        if any(type(x) is not int or not 0 <= x < n for x in seq):
            raise Invalid(f"workload {i}: transaction IDs must be integers in range")
        if len(set(seq)) != n:
            raise Invalid(f"workload {i}: duplicate or missing transaction")
    return schedules


def evaluate(candidate, spec_directory):
    files = {name: (Path(spec_directory) / name).read_bytes()
             for name in ("initial_program.py", "txn_simulator.py", "workloads.py")}
    template = source_text(files["initial_program.py"])
    Workload, workloads, counts = load_reference(files)
    try:
        source = read_candidate(candidate)
        check_text(source, template)
        # /tmp is traversable after a root-launched worker drops its UID; the
        # random job directory itself remains mode 0700.
        with tempfile.TemporaryDirectory(prefix="txn-grade-", dir="/tmp") as directory:
            root = Path(directory)
            (root / "initial_program.py").write_text(source, encoding="utf-8")
            (root / "original_template.py").write_text(template, encoding="utf-8")
            for name in ("txn_simulator.py", "workloads.py"):
                (root / name).write_bytes(files[name])
            raw = run_worker(directory)
        schedules = validate_result(raw, counts)
        # Fresh, pristine objects; no candidate-defined Python objects exist in
        # this interpreter, and candidate costs are never consulted.
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
            costs = [Workload(w).get_opt_seq_cost(s) for w, s in zip(workloads, schedules)]
        if any(type(c) is not int or c < 0 for c in costs):
            raise RuntimeError("reference simulator returned an invalid cost")
        total = sum(costs)
        return dict(valid=True, total_makespan=total,
                    score=1_000_000 / (1 + total), reason="ok")
    except Invalid as exc:
        return invalid(str(exc))


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--_worker":
        worker(sys.argv[2], int(sys.argv[3]))
        return 70
    status = 0
    if len(sys.argv) != 2:
        result = invalid("usage: python3 evaluator.py /path/to/initial_program.py")
    else:
        try:
            if not os.environ.get("TXN_SPEC"):
                raise RuntimeError("TXN_SPEC is not set")
            result = evaluate(sys.argv[1], os.environ["TXN_SPEC"])
        except Exception as exc:
            result = invalid("evaluator infrastructure error")
            print(f"Evaluator error: {type(exc).__name__}: {exc}", file=sys.stderr)
            status = 1
    print(json.dumps(result, allow_nan=False, separators=(",", ":")))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
