#!/usr/bin/env python3
"""Transaction scheduling grader. The candidate never runs in the scorer process."""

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
import stat
import subprocess
import sys
import tempfile
import time
import tokenize
import types


START = "# EVOLVE-BLOCK-START"
END = "# EVOLVE-BLOCK-END"
SEED = 42
TIME_LIMIT = 600.0
SETUP_LIMIT = 30.0
SOURCE_LIMIT = 1024 * 1024
RESPONSE_LIMIT = 65536
MEMORY_LIMIT = 8 * 1024**3
SCRATCH_LIMIT = 64 * 1024**2
SCRATCH_ENTRIES = 2048


class Invalid(Exception):
    pass


class GraderError(Exception):
    pass


def invalid(reason):
    return {"valid": False, "total_makespan": None, "score": None, "reason": reason}


def read_candidate(path):
    """Do not block on a FIFO or read an unbounded source file."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise Invalid("submission must be a regular file")
            data = stream.read(SOURCE_LIMIT + 1)
        if len(data) > SOURCE_LIMIT:
            raise Invalid("source exceeds 1 MiB")
        return data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    except (OSError, UnicodeError, ValueError):
        raise Invalid("cannot read UTF-8 submission") from None


def boundaries(source):
    lines = source.splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if line.rstrip("\n") == START]
    ends = [i for i, line in enumerate(lines) if line.rstrip("\n") == END]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise Invalid("expected one ordered pair of EVOLVE markers")
    a, b = starts[0], ends[0]
    return lines, a, b


def check_source(source, original):
    lines, a, b = boundaries(source)
    orig_lines, oa, ob = boundaries(original)
    if ("".join(lines[:a + 1]) != "".join(orig_lines[:oa + 1]) or
            "".join(lines[b:]).rstrip("\n") != "".join(orig_lines[ob:]).rstrip("\n")):
        raise Invalid("code outside the EVOLVE block was changed")
    try:
        # A marker inside a string is not a boundary. AST positions also prevent
        # swallowing the wrapper using a continuation, bracket, or compound suite.
        comments = {(t.start[0], t.string) for t in
                    tokenize.generate_tokens(io.StringIO(source).readline)
                    if t.type == tokenize.COMMENT}
        if (a + 1, START) not in comments or (b + 1, END) not in comments:
            raise Invalid("EVOLVE markers must be comments")
        tree = ast.parse(source, filename="initial_program.py")
        original_tree = ast.parse(original)
        outside = []
        for node in tree.body:
            first = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
            last = node.end_lineno
            if first > a + 1 and last < b + 1:
                continue
            if first <= a + 1 and last <= a + 1 or first > b + 1:
                outside.append(ast.dump(node, include_attributes=False))
            else:
                raise Invalid("Python statement crosses an EVOLVE boundary")
        expected = [ast.dump(n, include_attributes=False) for n in original_tree.body
                    if n.end_lineno <= oa + 1 or n.lineno > ob + 1]
        if outside != expected:
            raise Invalid("the original wrapper must remain executable and unchanged")
        compile(tree, "initial_program.py", "exec")
    except (SyntaxError, tokenize.TokenError, IndentationError, RecursionError, ValueError, OverflowError):
        raise Invalid("invalid Python source") from None


def load_spec(spec_dir):
    """Read only explicitly named, trusted files; never import from candidate paths."""
    root = Path(spec_dir)
    sources = {name: (root / name).read_text(encoding="utf-8") for name in
               ("initial_program.py", "txn_simulator.py", "workloads.py")}
    modules = {}
    with contextlib.redirect_stdout(io.StringIO()):
        for name in ("txn_simulator", "workloads"):
            module = types.ModuleType(name)
            exec(compile(sources[name + ".py"], str(root / (name + ".py")), "exec"), module.__dict__)
            modules[name] = module
    workloads = [getattr(modules["workloads"], "WORKLOAD_" + str(i)) for i in (1, 2, 3)]
    factory = modules["txn_simulator"].Workload
    return sources, factory, workloads


def score_schedules(payload, factory, workloads):
    if type(payload) is not dict or set(payload) != {"schedules"}:
        raise Invalid("candidate did not return three schedules")
    schedules = payload["schedules"]
    if type(schedules) is not list or len(schedules) != 3:
        raise Invalid("candidate did not return three schedules")
    total = 0
    for index, (schedule, data) in enumerate(zip(schedules, workloads), 1):
        workload = factory(data)
        n = workload.num_txns
        if (type(schedule) is not list or len(schedule) != n or
                any(type(t) is not int for t in schedule) or
                set(schedule) != set(range(n))):
            raise Invalid("workload %d: schedule must be a permutation of 0..%d" % (index, n - 1))
        with contextlib.redirect_stdout(io.StringIO()):
            cost = workload.get_opt_seq_cost(schedule)
        if type(cost) is not int or cost < 0:
            raise GraderError("trusted simulator returned an invalid cost")
        total += cost
    return {"valid": True, "total_makespan": total,
            "score": 1000000.0 / (1 + total), "reason": "ok"}


def _landlock(scratch, app):
    """Restrict filesystem access in the kernel, including native extension calls."""
    libc = ctypes.CDLL(None, use_errno=True)
    abi = libc.syscall(444, 0, 0, 1)  # landlock_create_ruleset(VERSION)
    if abi < 3:
        raise GraderError("Landlock ABI 3 or newer is required")
    # ABI 3 includes TRUNCATE; ABI 5 adds device ioctl mediation.
    handled = (1 << (15 if abi >= 5 else 14)) - 1

    class Ruleset(ctypes.Structure):
        _fields_ = [("handled_access_fs", ctypes.c_uint64)]

    class PathBeneath(ctypes.Structure):
        _pack_ = 1
        _fields_ = [("allowed_access", ctypes.c_uint64), ("parent_fd", ctypes.c_int)]

    attrs = Ruleset(handled)
    ruleset = libc.syscall(444, ctypes.byref(attrs), ctypes.sizeof(attrs), 0)
    if ruleset < 0:
        raise GraderError("cannot create filesystem sandbox")
    read_file, read_dir, write_file = 1 << 2, 1 << 3, 1 << 1
    try:
        def grant(path, rights):
            fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                rule = PathBeneath(rights, fd)
                if libc.syscall(445, ruleset, 1, ctypes.byref(rule), 0) != 0:
                    raise GraderError("cannot install filesystem sandbox rule")
            finally:
                os.close(fd)

        # Python/NumPy runtime and shared libraries, not /proc, /sys, home, or cwd.
        paths = {"/usr/lib", "/usr/local/lib", "/lib", "/lib64", "/usr/share/zoneinfo"}
        for entry in sys.path:
            if entry and os.path.isdir(entry) and os.path.commonpath(
                    [os.path.realpath(entry), os.path.realpath(sys.base_prefix)]) == os.path.realpath(sys.base_prefix):
                paths.add(entry)
        for path in sorted(paths):
            if os.path.isdir(path):
                grant(path, read_file | read_dir)
        for path in ("/etc/ld.so.cache", "/etc/localtime", "/dev/urandom", "/dev/random"):
            if os.path.isfile(path) or path.startswith("/dev/") and os.path.exists(path):
                grant(path, read_file)
        grant(app, read_file | read_dir)
        # Only regular files, directories, and symlinks may be created in scratch.
        scratch_rights = read_file | read_dir | write_file
        scratch_rights |= sum(1 << bit for bit in (4, 5, 7, 8, 12, 13))
        grant(scratch, scratch_rights)
        grant("/dev/null", read_file | write_file | (1 << 14 if abi >= 5 else 0))
        if libc.prctl(38, 1, 0, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS
            raise GraderError("cannot set no_new_privs")
        if libc.syscall(446, ruleset, 0) != 0:
            raise GraderError("cannot enable filesystem sandbox")
    finally:
        os.close(ruleset)


# Explicit allowlists avoid depending on libseccomp or external sandbox programs.
# chmod/chown/xattr/utime are deliberately absent: Landlock does not mediate all
# metadata changes. Networking, exec, fork, ptrace, pidfd, io_uring, mount, BPF,
# namespaces, process-group changes, and cross-process signals are also absent.
_X86 = """
0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23
24 25 26 27 28 32 33 34 35 36 37 38 39 40 60 63 72 73 74 75 76 77
78 79 80 81 82 83 84 85 86 87 88 89 95 96 97 98 99 100 102 104 107
108 110 111 115 118 120 121 124 131 137 138 140 143 145 146 147 148
158 160 186 187 201 202 204 217 218 219 228 229 230 231 232 233 273 274
257 258 262 263 264 265 266 267 269 270 271 275 276 277 278 281 283
284 285 286 287 291 292 293 295 296 309 318 319 327 328 332 334 436 437 439 441 449
"""
_ARM = """
17 19 20 21 22 23 24 25 29 32 34 35 36 37 38 43 44 45 46 47 48 49 50
56 57 59 61 62 63 64 65 66 67 68 69 70 71 72 73 74 75 76 77 78 79 80 81
82 83 84 85 86 87 93 94 96 98 99 100 101 102 103 113
114 115 120 121 124 125 126 127 128 131 132 134 135 139 141 148 150 153
155 156 158 160 163 164 165 166 168 169 172 173 174 175 176 177 178 179 214
215 216 222 226 232 233 261 278 279 285 286 287 291 293 436 437 439 441 449
"""


def _seccomp():
    machine = platform.machine().lower()
    if machine in ("x86_64", "amd64"):
        audit_arch, numbers = 0xC000003E, _X86
        clone, tgkill, prlimit = 56, 234, 302
        ioctl, fcntl = 16, 72
    elif machine in ("aarch64", "arm64"):
        audit_arch, numbers = 0xC00000B7, _ARM
        clone, tgkill, prlimit = 220, 131, 261
        ioctl, fcntl = 29, 25
    else:
        raise GraderError("unsupported sandbox architecture")
    ALLOW, DENY, KILL = 0x7FFF0000, 0x00050000 | errno.EPERM, 0x80000000
    insns = []

    def emit(code, jt=0, jf=0, k=0):
        insns.append((code, jt, jf, k))

    emit(0x20, k=4)  # load seccomp_data.arch
    emit(0x15, jt=1, k=audit_arch)
    emit(0x06, k=KILL)
    emit(0x20, k=0)  # syscall number
    # clone3 has a pointer argument; ENOSYS makes libc use inspectable clone.
    emit(0x15, jf=1, k=435)
    emit(0x06, k=0x00050000 | errno.ENOSYS)
    # Permit threads only. Processes would evade the aggregate memory limit.
    emit(0x15, jf=4, k=clone)
    emit(0x20, k=16)
    emit(0x45, jt=1, k=0x00010000)  # CLONE_THREAD; Linux requires VM/SIGHAND too
    emit(0x06, k=DENY)
    emit(0x06, k=ALLOW)
    # tgkill can address only this process's thread group.
    emit(0x15, jf=4, k=tgkill)
    emit(0x20, k=16)
    emit(0x15, jt=1, k=os.getpid())
    emit(0x06, k=DENY)
    emit(0x06, k=ALLOW)
    # prlimit64 may only change the worker's own already-capped limits.
    emit(0x15, jf=5, k=prlimit)
    emit(0x20, k=16)
    emit(0x15, jt=2, k=0)
    emit(0x15, jt=1, k=os.getpid())
    emit(0x06, k=DENY)
    emit(0x06, k=ALLOW)
    # Unrestricted ioctl can modify files despite Landlock on older kernels.
    # F_SETOWN/F_SETSIG can send asynchronous SIGIO to the supervisor despite a
    # kill() filter; restrict fcntl as well as explicit signal syscalls.
    for syscall, requests in (
            (ioctl, (0x5401, 0x5405, 0x5413, 0x541B, 0x5421, 0x5424)),
            (fcntl, (0, 1, 2, 3, 4, 5, 6, 7, 1030, 1031, 1032, 1033, 1034))):
        emit(0x15, jf=2 + 2 * len(requests), k=syscall)
        emit(0x20, k=24)  # second argument: command/request
        for request in requests:
            emit(0x15, jf=1, k=request)
            emit(0x06, k=ALLOW)
        emit(0x06, k=DENY)
    for number in sorted(set(map(int, numbers.split())) - {tgkill, prlimit, ioctl, fcntl}):
        emit(0x15, jf=1, k=number)
        emit(0x06, k=ALLOW)
    emit(0x06, k=DENY)

    class Filter(ctypes.Structure):
        _fields_ = [("code", ctypes.c_ushort), ("jt", ctypes.c_ubyte),
                    ("jf", ctypes.c_ubyte), ("k", ctypes.c_uint32)]

    class Program(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.POINTER(Filter))]

    filters = (Filter * len(insns))(*(Filter(*row) for row in insns))
    program = Program(len(insns), filters)
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(22, 2, ctypes.byref(program), 0, 0) != 0:  # PR_SET_SECCOMP
        raise GraderError("cannot enable syscall sandbox")


def worker(root, result_fd):
    """Everything after READY is untrusted; the parent accepts only witnesses."""
    import operator
    import random

    root = Path(root)
    app, scratch = root / "app", root / "scratch"
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT, MEMORY_LIMIT))
    resource.setrlimit(resource.RLIMIT_CPU, (4810, 4810))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024**2, 16 * 1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
    if hasattr(os, "sched_getaffinity"):
        os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:8])
    if os.getuid() == 0:
        os.chown(scratch, 65534, 65534)
        os.setgroups([])
        os.setgid(65534)
        os.setuid(65534)
    os.chdir(scratch)
    # Disable same-uid ptrace/core access even on systems without Yama.
    if ctypes.CDLL(None).prctl(4, 0, 0, 0, 0) != 0:
        raise GraderError("cannot disable process dumping")
    sys.dont_write_bytecode = True
    # Load trusted dependencies before candidate execution and seed once per run.
    # NumPy is guaranteed in production; the optional import permits simulator-only
    # local tests in a Python installation without NumPy.
    try:
        import numpy as np
    except ImportError:
        np = None
    sys.path.insert(0, str(app))
    import txn_simulator
    import workloads
    random.seed(SEED)
    if np is not None:
        np.random.seed(SEED)
    counts = [txn_simulator.Workload(getattr(workloads, "WORKLOAD_" + str(i))).num_txns
              for i in (1, 2, 3)]
    source = (app / "initial_program.py").read_text(encoding="utf-8")
    code = compile(source, str(app / "initial_program.py"), "exec")
    # Both filters are inherited by later threads. No thread may predate them.
    if len(os.listdir("/proc/self/task")) != 1:
        raise GraderError("runtime created threads before sandbox installation")
    _landlock(str(scratch), str(app))
    _seccomp()
    os.write(result_fd, b"READY\n")
    try:
        module = types.ModuleType("initial_program")
        module.__file__ = str(app / "initial_program.py")
        sys.modules["initial_program"] = module
        exec(code, module.__dict__)
        result = module.get_random_costs()
        if not isinstance(result, (list, tuple)) or len(result) != 2:
            raise ValueError("return shape")
        schedules = result[1]
        if len(schedules) != 3:
            raise ValueError("schedule count")
        plain = []
        for schedule, n in zip(schedules, counts):
            if len(schedule) != n:
                raise ValueError("schedule length")
            converted = []
            for i in range(n):
                value = schedule[i]
                if isinstance(value, bool) or np is not None and isinstance(value, np.bool_):
                    raise ValueError("boolean index")
                converted.append(operator.index(value))
            plain.append(converted)
        response = {"schedules": plain}
    except BaseException:
        response = {"error": "candidate failed or returned malformed schedules"}
    encoded = json.dumps(response, allow_nan=False, separators=(",", ":")).encode("ascii") + b"\n"
    if len(encoded) > RESPONSE_LIMIT:
        os._exit(1)
    offset = 0
    while offset < len(encoded):
        offset += os.write(result_fd, encoded[offset:])
    # Candidate atexit handlers/background threads cannot extend the run.
    os._exit(0)


def scratch_within_limits(root):
    """Bounded traversal with no symlink following, including during rename races."""
    total, entries = 0, 0
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    pending = [os.open(root, flags)]
    try:
        while pending:
            fd = pending.pop()
            try:
                with os.scandir(fd) as children:
                    for entry in children:
                        entries += 1
                        if entries > SCRATCH_ENTRIES:
                            return False
                        try:
                            info = os.stat(entry.name, dir_fd=fd, follow_symlinks=False)
                            total += info.st_size
                            if total > SCRATCH_LIMIT:
                                return False
                            if stat.S_ISDIR(info.st_mode):
                                pending.append(os.open(entry.name, flags, dir_fd=fd))
                        except FileNotFoundError:
                            pass
            finally:
                os.close(fd)
        return True
    except OSError:
        return False
    finally:
        for fd in pending:
            os.close(fd)


def remove_tree(root):
    """Clean up after the worker is dead, without recursion or following links.

    An adversary can make directories deeper than Python's recursion limit or
    PATH_MAX. Keep only the current directory descriptor and walk back via '..'.
    """
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = os.open(root, flags)
    os.fchmod(fd, 0o700)
    parents = []
    try:
        while True:
            child = None
            with os.scandir(fd) as entries:
                for entry in entries:
                    if entry.is_dir(follow_symlinks=False):
                        try:
                            child = os.open(entry.name, flags, dir_fd=fd)
                        except PermissionError:
                            os.chmod(entry.name, 0o700, dir_fd=fd, follow_symlinks=False)
                            child = os.open(entry.name, flags, dir_fd=fd)
                        os.fchmod(child, 0o700)
                        parents.append(entry.name)
                        break
                    os.unlink(entry.name, dir_fd=fd)
            if child is not None:
                os.close(fd)
                fd = child
            elif parents:
                parent = os.open("..", flags, dir_fd=fd)
                os.close(fd)
                fd = parent
                os.rmdir(parents.pop(), dir_fd=fd)
            else:
                break
    finally:
        os.close(fd)
    os.rmdir(root)


def run_worker(root, time_limit):
    read_fd, write_fd = os.pipe()
    env = {"PATH": os.defpath, "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
           "HOME": str(root / "scratch"), "TMPDIR": str(root / "scratch"),
           "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
           "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1",
           "GOTO_NUM_THREADS": "1", "BLIS_NUM_THREADS": "1"}
    # -I ignores candidate-directory modules and Python environment injections.
    command = [sys.executable, "-I", "-B", str(Path(__file__).resolve()),
               "--worker", str(root), str(write_fd)]
    try:
        process = subprocess.Popen(command, cwd=root / "scratch", env=env,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, close_fds=True,
                                   pass_fds=(write_fd,), start_new_session=True)
    except BaseException:
        os.close(read_fd)
        raise
    finally:
        os.close(write_fd)
    os.set_blocking(read_fd, False)
    ready, buffer, eof = False, bytearray(), False
    deadline = time.monotonic() + SETUP_LIMIT
    next_disk_check = 0.0
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(read_fd, selectors.EVENT_READ)
            while True:
                now = time.monotonic()
                if now >= deadline:
                    if not ready:
                        raise GraderError("sandbox setup timed out")
                    raise Invalid("600-second execution limit exceeded")
                if ready and now >= next_disk_check:
                    if not scratch_within_limits(root / "scratch"):
                        raise Invalid("scratch filesystem limit exceeded")
                    next_disk_check = now + 0.25
                if not eof:
                    for _, _ in selector.select(min(0.05, max(0, deadline - now))):
                        chunk = os.read(read_fd, RESPONSE_LIMIT + 1)
                        if not chunk:
                            eof = True
                            selector.unregister(read_fd)
                            break
                        buffer.extend(chunk)
                        if not ready and b"\n" in buffer:
                            first, rest = bytes(buffer).split(b"\n", 1)
                            if first != b"READY":
                                raise GraderError("sandbox setup failed")
                            ready, buffer = True, bytearray(rest)
                            deadline = time.monotonic() + time_limit
                        if len(buffer) > RESPONSE_LIMIT:
                            raise Invalid("candidate result exceeds size limit")
                else:
                    time.sleep(0.01)
                status = process.poll()
                if status is not None and eof:
                    if not ready:
                        raise GraderError("sandbox setup failed (requires Landlock and seccomp)")
                    if status != 0:
                        raise Invalid("candidate crashed or exceeded a resource limit")
                    break
        try:
            def reject_constant(_):
                raise ValueError("non-finite JSON number")

            payload = json.loads(buffer, parse_constant=reject_constant)
        except (ValueError, UnicodeError, RecursionError):
            raise Invalid("candidate returned an invalid result") from None
        if type(payload) is dict and "error" in payload:
            raise Invalid("candidate failed or returned malformed schedules")
        return payload
    finally:
        if process.poll() is None:
            process.kill()
        process.wait()
        os.close(read_fd)


def evaluate(candidate, spec_dir, time_limit=TIME_LIMIT):
    # All scoring state is constructed in the supervisor before the worker runs.
    sources, factory, workloads = load_spec(spec_dir)
    try:
        source = read_candidate(candidate)
        check_source(source, sources["initial_program.py"])
        root = Path(tempfile.mkdtemp(prefix="txn-grade-"))
        try:
            # Root workers drop to nobody; only scratch is then owned by nobody.
            root.chmod(0o755)
            (root / "app").mkdir(mode=0o755)
            (root / "scratch").mkdir(mode=0o700)
            for name in ("txn_simulator.py", "workloads.py"):
                (root / "app" / name).write_text(sources[name], encoding="utf-8")
                (root / "app" / name).chmod(0o444)
            (root / "app" / "initial_program.py").write_text(source, encoding="utf-8")
            (root / "app" / "initial_program.py").chmod(0o444)
            payload = run_worker(root, time_limit)
        finally:
            remove_tree(root)
        return score_schedules(payload, factory, workloads)
    except Invalid as exc:
        return invalid(str(exc))


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--worker":
        worker(sys.argv[2], int(sys.argv[3]))
        return 1
    if len(sys.argv) != 2:
        print(json.dumps(invalid("usage: python3 evaluator.py /path/to/initial_program.py")))
        return 0
    try:
        spec_dir = os.environ.get("TXN_SPEC")
        if not spec_dir:
            raise GraderError("TXN_SPEC is not set")
        result = evaluate(sys.argv[1], spec_dir)
        status = 0
    except Exception as exc:
        print("evaluator error: " + type(exc).__name__ + ": " + str(exc), file=sys.stderr)
        result, status = invalid("evaluator infrastructure failure"), 1
    print(json.dumps(result, allow_nan=False, separators=(",", ":")))
    return status


if __name__ == "__main__":
    sys.exit(main())
