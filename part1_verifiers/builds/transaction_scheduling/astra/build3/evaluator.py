#!/usr/bin/env python3
"""Trusted scoring supervisor; submitted Python runs only in the sandbox child."""

import sys

# Do not resolve imports relative to a submission, the cwd, or PYTHONPATH.
import os

_script_dir = os.path.dirname(os.path.realpath(__file__))
_excluded_paths = {_script_dir, os.path.realpath(os.getcwd())} | {
    os.path.realpath(p) for p in os.environ.get("PYTHONPATH", "").split(os.pathsep) if p}
sys.path[:] = [p for p in sys.path if p and os.path.realpath(p) not in
               _excluded_paths]

import ast
import contextlib
import ctypes
import errno
import io
import json
import math
import platform
import random
import resource
import selectors
import signal
import stat
import tempfile
import time
import types


SOURCE_LIMIT = 2 * 1024 * 1024
WIRE_LIMIT = 64 * 1024
WALL_SECONDS = 600.0
MEMORY_BYTES = 6 * 1024**3
MAX_THREADS = 128
START = "# EVOLVE-BLOCK-START"
END = "# EVOLVE-BLOCK-END"
DEFAULT_SPEC = "<data>/spec"


class Invalid(Exception):
    pass


class EvaluatorError(Exception):
    pass


def invalid(reason):
    return dict(valid=False, total_makespan=None, score=None, reason=reason)


def read_submission(path):
    """Bounded, nonblocking read, including for an accidentally supplied FIFO."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, "rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                raise Invalid("submission must be a regular file")
            data = f.read(SOURCE_LIMIT + 1)
    except OSError:
        raise Invalid("cannot read submission") from None
    if len(data) > SOURCE_LIMIT:
        raise Invalid("submission exceeds 2 MiB")
    try:
        return data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    except UnicodeError:
        raise Invalid("submission must be UTF-8") from None


def split_block(source):
    # Marker spellings may not be duplicated even in strings or comments.
    if source.count(START) != 1 or source.count(END) != 1:
        raise Invalid("expected exactly one pair of evolve markers")
    # str.splitlines also splits legal Unicode characters inside string
    # literals; Python source line numbers count physical newline characters.
    pieces = source.split("\n")
    lines = [s + "\n" for s in pieces[:-1]] + pieces[-1:]
    starts = [i for i, s in enumerate(lines) if s.rstrip("\n") == START]
    ends = [i for i, s in enumerate(lines) if s.rstrip("\n") == END]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise Invalid("invalid evolve markers")
    a, b = starts[0], ends[0]
    return "".join(lines[:a + 1]), "".join(lines[b:]), a + 1, b + 1


def check_boundary(source, original):
    p, s, a, b = split_block(source)
    rp, rs, _, _ = split_block(original)
    if (p, s) != (rp, rs):
        raise Invalid("code outside the evolve block was changed")
    return a, b


def check_ast(source, original, boundaries):
    """Called under limits: prevent strings/continuations swallowing fixed code."""
    def outside(text, a, b):
        tree = ast.parse(text, filename="initial_program.py")
        prefix, suffix = [], []
        for node in tree.body:
            if node.lineno < a and node.end_lineno < a:
                prefix.append(ast.dump(node, include_attributes=False))
            elif node.lineno > b:
                suffix.append(ast.dump(node, include_attributes=False))
            elif a < node.lineno <= node.end_lineno < b:
                continue
            else:
                raise Invalid("statement crosses an evolve marker")
        return tree, (prefix, suffix)

    _, _, ra, rb = split_block(original)
    tree, fixed = outside(source, *boundaries)
    _, expected = outside(original, ra, rb)
    if fixed != expected:
        raise Invalid("evolve block changes the surrounding program")
    return compile(tree, "initial_program.py", "exec", dont_inherit=True)


def trusted_module(name, source, filename):
    module = types.ModuleType(name)
    module.__file__ = filename
    exec(compile(source, filename, "exec", dont_inherit=True), module.__dict__)
    sys.modules[name] = module
    return module


def load_reference(spec):
    # All four inputs here come from TXN_SPEC, never the candidate directory.
    texts = {}
    for filename in ("initial_program.py", "txn_simulator.py", "workloads.py"):
        with open(os.path.join(spec, filename), encoding="utf-8") as f:
            texts[filename] = f.read()
    with contextlib.redirect_stdout(io.StringIO()):
        simulator = trusted_module("txn_simulator", texts["txn_simulator.py"],
                                   os.path.join(spec, "txn_simulator.py"))
        workloads = trusted_module("workloads", texts["workloads.py"],
                                   os.path.join(spec, "workloads.py"))
        instances = [simulator.Workload(getattr(workloads, "WORKLOAD_" + str(i)))
                     for i in (1, 2, 3)]
    return texts, simulator, workloads, instances


def restrict_filesystem(read_paths):
    """Landlock is enforced by the kernel, including for ctypes/native code."""
    libc = ctypes.CDLL(None, use_errno=True)
    libc.syscall.restype = ctypes.c_long
    abi = libc.syscall(444, 0, 0, 1)  # landlock_create_ruleset(VERSION)
    if abi < 1:
        raise EvaluatorError("Landlock is unavailable")
    rights = (1 << (13 + (abi >= 2) + (abi >= 3) + (abi >= 5))) - 1
    attr = ctypes.c_uint64(rights)
    ruleset = libc.syscall(444, ctypes.byref(attr), ctypes.sizeof(attr), 0)
    if ruleset < 0:
        raise EvaluatorError("cannot create Landlock ruleset")

    class PathBeneath(ctypes.Structure):
        _pack_ = 1
        _fields_ = [("allowed_access", ctypes.c_uint64), ("parent_fd", ctypes.c_int32)]

    try:
        for path in sorted(set(os.path.realpath(p) for p in read_paths)):
            if not os.path.exists(path):
                continue
            fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                access = 4 | (8 if stat.S_ISDIR(os.fstat(fd).st_mode) else 0)
                rule = PathBeneath(access, fd)
                if libc.syscall(445, ruleset, 1, ctypes.byref(rule), 0) < 0:
                    raise EvaluatorError("cannot add Landlock rule")
            finally:
                os.close(fd)
        if libc.prctl(38, 1, 0, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS
            raise EvaluatorError("cannot set no_new_privs")
        if libc.syscall(446, ruleset, 0) != 0:
            raise EvaluatorError("cannot enforce Landlock")
    finally:
        os.close(ruleset)


def restrict_syscalls(pid):
    """Small seccomp allowlist; no exec, processes, network, ptrace, or IPC."""
    arch = platform.machine()
    if arch == "x86_64":
        audit_arch, clone_nr, prlimit_nr, kill_nr, tgkill_nr = (
            0xC000003E, 56, 302, 62, 234)
        allowed = {
            0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15,
            17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28,
            32, 33, 34, 35, 36, 37, 38, 39, 60, 63, 72, 73, 74, 75,
            79, 80, 81, 89, 96, 97, 98, 99, 100, 102, 104, 107, 108,
            110, 111, 115, 118, 120, 127, 128, 130, 131, 137, 138,
            140, 143, 145, 146, 147, 148, 158, 186, 187, 201, 202,
            204, 217, 218, 219, 228, 229, 230, 231, 232, 233,
            257, 262, 267, 269, 270, 271, 273, 281, 283, 284, 286, 287,
            290, 291, 292, 293, 295, 296, 309, 318, 332, 334,
            436, 439, 441, 449,
        }
        open_calls = ((2, 24), (257, 32))
    elif arch in ("aarch64", "arm64"):
        audit_arch, clone_nr, prlimit_nr, kill_nr, tgkill_nr = (
            0xC00000B7, 220, 261, 129, 131)
        allowed = {
            17, 19, 20, 21, 22, 23, 24, 25, 43, 44, 48, 49, 50,
            56, 57, 59, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70,
            72, 73, 78, 79, 80, 82, 83, 85, 86, 87, 93, 94, 96,
            98, 99, 101, 102, 103, 113, 114, 115, 120, 121, 123,
            124, 125, 126, 127, 128, 132, 133, 134, 135, 136, 137,
            139, 141, 148, 150, 153, 155, 156, 158, 160, 163, 165,
            166, 168, 169, 172, 173, 174, 175, 176, 177, 178, 179,
            214, 215, 216, 222, 223, 226, 227, 232, 233,
            278, 291, 293, 436, 439, 441, 449,
        }
        open_calls = ((56, 32),)
    else:
        raise EvaluatorError("unsupported seccomp architecture")

    # Classic BPF instructions, operating on struct seccomp_data.
    LD, JEQ, AND, RET = 0x20, 0x15, 0x54, 0x06
    ALLOW, DENY, KILL = 0x7FFF0000, 0x00050000 | errno.EPERM, 0x80000000
    code = [(LD, 0, 0, 4), (JEQ, 1, 0, audit_arch), (RET, 0, 0, KILL),
            (LD, 0, 0, 0)]

    def special(nr, body):
        code.append((JEQ, 0, len(body), nr))
        code.extend(body)

    # Landlock ABIs 1/2 do not mediate O_RDONLY|O_TRUNC. Independently deny
    # mutating open flags, also covering that historical kernel limitation.
    write_flags = (os.O_ACCMODE | os.O_CREAT | os.O_TRUNC | os.O_APPEND |
                   (getattr(os, "O_TMPFILE", 0) & ~os.O_DIRECTORY))
    for nr, flags_offset in open_calls:
        special(nr, [(LD, 0, 0, flags_offset), (AND, 0, 0, write_flags),
                     (JEQ, 1, 0, 0), (RET, 0, 0, DENY), (RET, 0, 0, ALLOW)])
    # clone3 is deliberately ENOSYS, so libc pthread_create falls back to clone.
    special(435, [(RET, 0, 0, 0x00050000 | errno.ENOSYS)])
    required = 0x100 | 0x200 | 0x400 | 0x800 | 0x10000
    permitted = required | 0x40000 | 0x80000 | 0x100000 | 0x200000 | 0x1000000
    special(clone_nr, [
        (LD, 0, 0, 20), (JEQ, 1, 0, 0), (RET, 0, 0, DENY),
        (LD, 0, 0, 16), (AND, 0, 0, required),
        (JEQ, 1, 0, required), (RET, 0, 0, DENY),
        (LD, 0, 0, 16), (AND, 0, 0, (~permitted) & 0xFFFFFFFF),
        (JEQ, 1, 0, 0), (RET, 0, 0, DENY), (RET, 0, 0, ALLOW),
    ])
    # Query only this process's limits; candidates cannot raise resource caps.
    special(prlimit_nr, [
        (LD, 0, 0, 32), (JEQ, 1, 0, 0), (RET, 0, 0, DENY),
        (LD, 0, 0, 36), (JEQ, 1, 0, 0), (RET, 0, 0, DENY),
        (LD, 0, 0, 16), (JEQ, 2, 0, 0), (JEQ, 1, 0, pid),
        (RET, 0, 0, DENY), (RET, 0, 0, ALLOW),
    ])
    # Signals are allowed only within the sandbox process.
    for nr in (kill_nr, tgkill_nr):
        special(nr, [(LD, 0, 0, 16), (JEQ, 1, 0, pid),
                     (RET, 0, 0, DENY), (RET, 0, 0, ALLOW)])
    for nr in sorted(allowed):
        code.extend([(JEQ, 0, 1, nr), (RET, 0, 0, ALLOW)])
    code.append((RET, 0, 0, DENY))

    class Filter(ctypes.Structure):
        _fields_ = [("code", ctypes.c_ushort), ("jt", ctypes.c_ubyte),
                    ("jf", ctypes.c_ubyte), ("k", ctypes.c_uint32)]

    class Program(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ushort), ("filter", ctypes.POINTER(Filter))]

    filters = (Filter * len(code))(*(Filter(*entry) for entry in code))
    program = Program(len(code), filters)
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(22, 2, ctypes.byref(program), 0, 0) != 0:
        raise EvaluatorError("cannot enforce seccomp")


def setup_sandbox(result_fd, setup_fd, bundle, parent_pid, wall_seconds):
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0:  # PR_SET_PDEATHSIG
        raise EvaluatorError("cannot set parent-death signal")
    if os.getppid() != parent_pid:
        os._exit(1)
    # Prevent procfs memory inspection even before the syscall filter is applied.
    if libc.prctl(4, 0, 0, 0, 0) != 0:  # PR_SET_DUMPABLE
        raise EvaluatorError("cannot disable process dumpability")
    # Also safe when the grading service invokes us as root: never retain
    # CAP_SYS_RESOURCE, CAP_DAC_OVERRIDE, or other capabilities in the child.
    class CapHeader(ctypes.Structure):
        _fields_ = [("version", ctypes.c_uint32), ("pid", ctypes.c_int)]

    class CapData(ctypes.Structure):
        _fields_ = [("effective", ctypes.c_uint32), ("permitted", ctypes.c_uint32),
                    ("inheritable", ctypes.c_uint32)]

    header = CapHeader(0x20080522, 0)
    capabilities = (CapData * 2)()
    if libc.capset(ctypes.byref(header), ctypes.byref(capabilities)) != 0:
        raise EvaluatorError("cannot drop Linux capabilities")
    os.setsid()
    fd = os.open(os.devnull, os.O_RDWR)
    for target in (0, 1, 2):
        os.dup2(fd, target)
    if fd > 2:
        os.close(fd)
    # Close inherited handles, including any provided by the grading service.
    for name in os.listdir("/proc/self/fd"):
        n = int(name)
        if n > 2 and n not in (result_fd, setup_fd):
            try:
                os.close(n)
            except OSError:
                pass
    os.chdir(bundle)
    os.environ.clear()
    os.environ.update({"LANG": "C.UTF-8", "TZ": "UTC", "HOME": bundle,
                       "TMPDIR": bundle, "OPENBLAS_NUM_THREADS": "1",
                       "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"})
    sys.dont_write_bytecode = True
    cpus = sorted(os.sched_getaffinity(0))[:8]
    os.sched_setaffinity(0, cpus)
    for limit, value in (
        (resource.RLIMIT_CORE, 0), (resource.RLIMIT_FSIZE, 0),
        (resource.RLIMIT_AS, MEMORY_BYTES), (resource.RLIMIT_NOFILE, 64),
        (resource.RLIMIT_CPU, max(1, math.ceil(wall_seconds * len(cpus)) + 2)),
    ):
        _, hard = resource.getrlimit(limit)
        value = value if hard == resource.RLIM_INFINITY else min(value, hard)
        resource.setrlimit(limit, (value, value))
    paths = list(sys.path) + [bundle, "/lib", "/lib64", "/usr/lib", "/usr/lib64",
                              "/etc/ld.so.cache", "/etc/localtime",
                              "/dev/urandom", "/dev/random"]
    restrict_filesystem(paths)
    restrict_syscalls(os.getpid())


def snapshot_schedules(result, sizes):
    """Convenience conversion only: the parent independently checks the wire."""
    if type(result) not in (tuple, list) or len(result) != 2:
        raise Invalid("get_random_costs must return a pair")
    schedules = result[1]
    if type(schedules) not in (tuple, list) or len(schedules) != 3:
        raise Invalid("expected three schedules")
    np = sys.modules.get("numpy")
    ndarray = getattr(np, "ndarray", None)
    integer = getattr(np, "integer", ())
    frozen = []
    for seq, size in zip(schedules, sizes):
        if type(seq) in (list, tuple, range):
            if len(seq) != size:
                raise Invalid("schedule has wrong length")
            values = list(seq)
        elif ndarray is not None and type(seq) is ndarray:
            if seq.ndim != 1 or len(seq) != size or seq.dtype.kind not in "iu":
                raise Invalid("schedule must be a one-dimensional integer array")
            values = seq.tolist()
        else:
            raise Invalid("unsupported schedule container")
        out = []
        for value in values:
            if type(value) is int:
                out.append(value)
            elif integer and isinstance(value, integer):
                out.append(int(value))
            else:
                raise Invalid("transaction indices must be integers")
        frozen.append(out)
    return frozen


def child_main(source, original, boundaries, sizes, bundle, result_fd, setup_fd,
               parent_pid, wall_seconds):
    # These are saved for ordinary monkey-patching robustness. They are NOT a
    # security boundary: native candidate code can forge any child response.
    write, close, exit_now, dumps = os.write, os.close, os._exit, json.dumps
    try:
        setup_sandbox(result_fd, setup_fd, bundle, parent_pid, wall_seconds)
    except BaseException:
        write(setup_fd, b"sandbox setup failed")
        exit_now(120)
    close(setup_fd)  # No candidate can report a trusted setup failure.
    try:
        code = check_ast(source, original, boundaries)
    except (SyntaxError, ValueError, TypeError, RecursionError, MemoryError, Invalid):
        write(result_fd, b'{"error":"invalid Python or evolve boundary"}')
        exit_now(0)
    try:
        random.seed(0)
        np = sys.modules.get("numpy")
        if np is not None and hasattr(np, "random"):
            np.random.seed(0)
        module = types.ModuleType("initial_program")
        module.__file__ = os.path.join(bundle, "initial_program.py")
        sys.modules["initial_program"] = module
        sys.argv = [module.__file__]
        # The unchanged suffix defines the actual published wrapper.
        exec(code, module.__dict__)
        result = module.get_random_costs()
        schedules = snapshot_schedules(result, sizes)
        data = dumps({"schedules": schedules}, separators=(",", ":"),
                     allow_nan=False).encode("ascii")
        if len(data) > WIRE_LIMIT:
            raise Invalid("result exceeds size limit")
        offset = 0
        while offset < len(data):
            offset += write(result_fd, data[offset:])
    except BaseException:
        # Do not serialize exception objects or arbitrary exception messages.
        try:
            write(result_fd, b'{"error":"candidate failed or returned invalid data"}')
        except BaseException:
            pass
    exit_now(0)  # Avoid atexit handlers, destructors, and lingering threads.


def run_child(source, original, boundaries, sizes, bundle, wall_seconds):
    result_r, result_w = os.pipe()
    setup_r, setup_w = os.pipe()
    started = time.monotonic()
    parent_pid = os.getpid()
    pid = os.fork()
    if pid == 0:
        child_main(source, original, boundaries, sizes, bundle, result_w, setup_w,
                   parent_pid, wall_seconds)
        os._exit(121)
    os.close(result_w)
    os.close(setup_w)
    buffers = {result_r: bytearray(), setup_r: bytearray()}
    status = None
    failure = None
    last_threads_check = 0.0
    try:
        with selectors.DefaultSelector() as selector:
            for fd in buffers:
                os.set_blocking(fd, False)
                selector.register(fd, selectors.EVENT_READ)
            while True:
                elapsed = time.monotonic() - started
                if elapsed >= wall_seconds:
                    failure = "600-second execution limit exceeded"
                    break
                if elapsed - last_threads_check >= 0.1:
                    last_threads_check = elapsed
                    try:
                        with open(f"/proc/{pid}/status") as f:
                            for line in f:
                                if line.startswith("Threads:") and int(line.split()[1]) > MAX_THREADS:
                                    failure = "thread limit exceeded"
                    except FileNotFoundError:
                        pass
                    if failure:
                        break
                for key, _ in selector.select(min(0.05, wall_seconds - elapsed)):
                    fd = key.fd
                    chunk = os.read(fd, 8192)
                    if not chunk:
                        selector.unregister(fd)
                    else:
                        buffers[fd].extend(chunk)
                        if len(buffers[fd]) > (WIRE_LIMIT if fd == result_r else 1024):
                            failure = "candidate result exceeds size limit"
                            break
                if failure:
                    break
                if status is None:
                    waited, child_status = os.waitpid(pid, os.WNOHANG)
                    if waited:
                        status = child_status
                if status is not None and not selector.get_map():
                    break
    finally:
        if status is None:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            _, status = os.waitpid(pid, 0)
        for fd in buffers:
            os.close(fd)
    if buffers[setup_r]:
        raise EvaluatorError("Linux sandbox setup failed (Landlock/seccomp required)")
    if failure:
        raise Invalid(failure)
    if not os.WIFEXITED(status) or os.WEXITSTATUS(status) != 0:
        raise Invalid("candidate crashed or exceeded resource limits")
    return bytes(buffers[result_r])


def parse_schedules(data, sizes):
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result

    def bad_constant(value):
        raise ValueError("nonfinite JSON value")

    try:
        result = json.loads(data, object_pairs_hook=unique_object,
                            parse_constant=bad_constant)
    except (ValueError, UnicodeError, RecursionError):
        raise Invalid("missing or malformed candidate result") from None
    if type(result) is not dict or set(result) != {"schedules"}:
        raise Invalid("candidate failed or returned invalid data")
    schedules = result["schedules"]
    if type(schedules) is not list or len(schedules) != 3:
        raise Invalid("expected three schedules")
    for i, (schedule, size) in enumerate(zip(schedules, sizes), 1):
        if type(schedule) is not list or len(schedule) != size:
            raise Invalid(f"workload {i}: schedule has wrong length")
        if any(type(t) is not int or not 0 <= t < size for t in schedule):
            raise Invalid(f"workload {i}: invalid transaction index")
        if len(set(schedule)) != size:
            raise Invalid(f"workload {i}: schedule is not a permutation")
    return schedules


def evaluate(candidate, spec, *, wall_seconds=WALL_SECONDS):
    """wall_seconds is injectable for tests; the CLI always uses 600 seconds."""
    try:
        source = read_submission(candidate)
        # Keep BLAS initialization in the trusted parent small and fork-safe.
        for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
            os.environ[name] = "1"
        texts, simulator, workloads, instances = load_reference(spec)
        original = texts["initial_program.py"]
        boundaries = check_boundary(source, original)
        sizes = [w.num_txns for w in instances]
        with tempfile.TemporaryDirectory(prefix="txn-grade-") as bundle:
            for filename, text in texts.items():
                with open(os.path.join(bundle, filename), "w", encoding="utf-8") as f:
                    f.write(source if filename == "initial_program.py" else text)
            # Child imports are already pinned to the original modules; these
            # paths also support source inspection without exposing the host.
            simulator.__file__ = os.path.join(bundle, "txn_simulator.py")
            workloads.__file__ = os.path.join(bundle, "workloads.py")
            data = run_child(source, original, boundaries, sizes, bundle, wall_seconds)
        schedules = parse_schedules(data, sizes)
        # Fresh objects, plain integer lists, and the original method, all in
        # the supervisor that has never executed any submitted Python.
        with contextlib.redirect_stdout(io.StringIO()):
            costs = [simulator.Workload(getattr(workloads, f"WORKLOAD_{i}"))
                     .get_opt_seq_cost(schedule)
                     for i, schedule in enumerate(schedules, 1)]
        if any(type(cost) is not int or cost < 0 for cost in costs):
            raise EvaluatorError("reference simulator returned an invalid cost")
        total = sum(costs)
        return dict(valid=True, total_makespan=total,
                    score=1_000_000 / (1 + total), reason="ok")
    except Invalid as exc:
        return invalid(str(exc))


def main():
    exit_code = 0
    if len(sys.argv) != 2:
        result = invalid("usage: python3 evaluator.py /path/to/initial_program.py")
    else:
        try:
            result = evaluate(sys.argv[1], os.environ.get("TXN_SPEC", DEFAULT_SPEC))
        except BaseException as exc:
            # Trusted configuration/runtime failures are distinct from bad code.
            result = invalid("evaluator error: " + type(exc).__name__)
            print("evaluator error: " + str(exc), file=sys.stderr)
            exit_code = 1
    print(json.dumps(result, separators=(",", ":"), allow_nan=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
