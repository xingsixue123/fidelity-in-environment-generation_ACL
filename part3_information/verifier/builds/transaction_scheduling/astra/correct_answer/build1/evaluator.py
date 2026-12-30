#!/usr/bin/env python3
"""Trusted schedule verifier; candidate execution is confined to a Linux worker."""
from __future__ import annotations

import ast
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

DEFAULT_SPEC = Path('<data>/spec')
START = b'# EVOLVE-BLOCK-START\n'
END = b'# EVOLVE-BLOCK-END\n'
SOURCE_LIMIT = 1024 * 1024
REPLY_LIMIT = 32768
TIME_LIMIT = 600.0
MEMORY_LIMIT = 12 * 1024 ** 3
SEED = 0


class Invalid(Exception):
    pass


class InfrastructureError(Exception):
    pass


def read_candidate(path):
    # Nonblocking open also makes FIFO/device submissions fail promptly.
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, 'rb') as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                raise Invalid('submission must be a regular file')
            data = f.read(SOURCE_LIMIT + 1)
    except OSError as exc:
        raise Invalid('cannot read submission') from exc
    if len(data) > SOURCE_LIMIT:
        raise Invalid('submission exceeds 1 MiB')
    return data.replace(b'\r\n', b'\n')


def check_edit_boundary(candidate, original):
    original = original.replace(b'\r\n', b'\n')
    if original.count(START) != 1 or original.count(END) != 1:
        raise InfrastructureError('invalid task template')
    prefix, rest = original.split(START)
    _, suffix = rest.split(END)
    prefix += START
    suffix = END + suffix
    if (candidate.count(START) != 1 or candidate.count(END) != 1
            or not candidate.startswith(prefix) or not candidate.endswith(suffix)
            or len(candidate) < len(prefix) + len(suffix)):
        raise Invalid('changes outside the evolve block')
    try:
        candidate.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise Invalid('submission is not UTF-8 Python source') from exc
    return original


def check_ast_boundary(source, original):
    """Prevent strings, decorators, or continuations from swallowing fixed code."""
    def fixed_nodes(data):
        tree = ast.parse(data)
        first = data[:data.index(START)].count(b'\n') + 1
        last = data[:data.index(END)].count(b'\n') + 1
        fixed = []
        for node in tree.body:
            begin = min([node.lineno] + [d.lineno for d in getattr(node, 'decorator_list', [])])
            finish = node.end_lineno
            if begin > first and finish < last:
                continue
            if finish < first or begin > last:
                fixed.append(ast.dump(node, include_attributes=False))
            else:
                raise Invalid('Python statement crosses the evolve boundary')
        return fixed
    if fixed_nodes(source) != fixed_nodes(original):
        raise Invalid('fixed program structure was changed')


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    # These are exclusively trusted, snapshotted task files.
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _syscall(libc, number, *args):
    result = libc.syscall(ctypes.c_long(number), *args)
    if result < 0:
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e))
    return result


def install_landlock(libc, paths):
    """Allow reading runtime libraries and the snapshot; deny all filesystem writes."""
    # Syscall numbers are shared by x86_64 and aarch64.
    abi = _syscall(libc, 444, ctypes.c_void_p(), ctypes.c_size_t(0), ctypes.c_uint(1))
    if abi < 3:
        raise InfrastructureError('Landlock ABI 3 or newer is required')
    # ABI 3 includes REFER and TRUNCATE; ABI 5 adds device ioctl control.
    handled = (1 << 15) - 1
    if abi >= 5:
        handled |= 1 << 15

    class Ruleset(ctypes.Structure):
        _fields_ = [('handled_access_fs', ctypes.c_uint64)]

    class PathRule(ctypes.Structure):
        _pack_ = 1
        _fields_ = [('allowed_access', ctypes.c_uint64), ('parent_fd', ctypes.c_int32)]

    ruleset = Ruleset(handled)
    rules_fd = _syscall(libc, 444, ctypes.byref(ruleset), ctypes.sizeof(ruleset), 0)
    try:
        for path in sorted(set(str(Path(p).resolve()) for p in paths if Path(p).exists())):
            fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                access = (1 << 2)  # READ_FILE
                if stat.S_ISDIR(os.fstat(fd).st_mode):
                    access |= 1 << 3  # READ_DIR
                rule = PathRule(access, fd)
                _syscall(libc, 445, rules_fd, 1, ctypes.byref(rule), 0)
            finally:
                os.close(fd)
        _syscall(libc, 446, rules_fd, 0)
    finally:
        os.close(rules_fd)


# A syscall allowlist, not a list of known attacks. No networking, subprocesses,
# exec, ptrace, process_vm_*, mounts, io_uring, filesystem mutations, or signals
# to other processes. Unknown syscalls fail with EPERM.
SYSCALLS_X86 = {
    'read': 0, 'write': 1, 'open': 2, 'close': 3, 'stat': 4, 'fstat': 5,
    'lstat': 6, 'poll': 7, 'lseek': 8, 'mmap': 9, 'mprotect': 10,
    'munmap': 11, 'brk': 12, 'rt_sigaction': 13, 'rt_sigprocmask': 14,
    'rt_sigreturn': 15, 'pread64': 17, 'pwrite64': 18, 'readv': 19,
    'writev': 20, 'access': 21, 'pipe': 22, 'select': 23, 'sched_yield': 24,
    'mremap': 25, 'mincore': 27, 'madvise': 28, 'dup': 32, 'dup2': 33,
    'nanosleep': 35, 'getitimer': 36, 'alarm': 37, 'setitimer': 38,
    'getpid': 39, 'sendfile': 40, 'exit': 60, 'uname': 63,
    'flock': 73, 'fsync': 74, 'fdatasync': 75, 'getdents': 78,
    'getcwd': 79, 'chdir': 80, 'fchdir': 81, 'readlink': 89,
    'umask': 95, 'gettimeofday': 96, 'getrlimit': 97, 'getrusage': 98,
    'sysinfo': 99, 'times': 100, 'getuid': 102, 'getgid': 104,
    'geteuid': 107, 'getegid': 108, 'getppid': 110, 'getpgrp': 111,
    'getgroups': 115, 'getresuid': 118, 'getresgid': 120, 'getpgid': 121,
    'getsid': 124, 'sigaltstack': 131, 'statfs': 137, 'fstatfs': 138,
    'getpriority': 140, 'sched_getparam': 143, 'sched_getscheduler': 145,
    'sched_get_priority_max': 146, 'sched_get_priority_min': 147,
    'sched_rr_get_interval': 148, 'arch_prctl': 158, 'gettid': 186,
    'time': 201, 'futex': 202, 'sched_getaffinity': 204,
    'getdents64': 217, 'set_tid_address': 218, 'restart_syscall': 219,
    'clock_gettime': 228, 'clock_getres': 229, 'clock_nanosleep': 230,
    'exit_group': 231, 'epoll_wait': 232, 'epoll_ctl': 233,
    'openat': 257, 'newfstatat': 262, 'readlinkat': 267, 'faccessat': 269,
    'pselect6': 270, 'ppoll': 271, 'set_robust_list': 273,
    'get_robust_list': 274, 'epoll_pwait': 281, 'eventfd': 284,
    'eventfd2': 290, 'epoll_create1': 291, 'dup3': 292, 'pipe2': 293,
    'getcpu': 309, 'getrandom': 318, 'membarrier': 324, 'statx': 332,
    'rseq': 334, 'close_range': 436, 'faccessat2': 439, 'epoll_pwait2': 441,
}
SYSCALLS_ARM = {
    'getcwd': 17, 'eventfd2': 19, 'epoll_create1': 20, 'epoll_ctl': 21,
    'epoll_pwait': 22, 'dup': 23, 'dup3': 24,
    'flock': 32, 'statfs': 43, 'fstatfs': 44, 'faccessat': 48,
    'chdir': 49, 'fchdir': 50, 'openat': 56, 'close': 57, 'pipe2': 59,
    'getdents64': 61, 'lseek': 62, 'read': 63, 'write': 64,
    'readv': 65, 'writev': 66, 'pread64': 67, 'pwrite64': 68,
    'sendfile': 71, 'pselect6': 72, 'ppoll': 73, 'readlinkat': 78,
    'newfstatat': 79, 'fstat': 80, 'fsync': 82, 'fdatasync': 83,
    'exit': 93, 'exit_group': 94, 'set_tid_address': 96, 'futex': 98,
    'set_robust_list': 99, 'get_robust_list': 100, 'nanosleep': 101,
    'getitimer': 102, 'setitimer': 103, 'clock_gettime': 113,
    'clock_getres': 114, 'clock_nanosleep': 115,
    'sched_getscheduler': 120, 'sched_getparam': 121,
    'sched_getaffinity': 123, 'sched_yield': 124,
    'sched_get_priority_max': 125, 'sched_get_priority_min': 126,
    'sched_rr_get_interval': 127, 'restart_syscall': 128,
    'sigaltstack': 132, 'rt_sigaction': 134, 'rt_sigprocmask': 135,
    'rt_sigreturn': 139, 'getpriority': 141, 'times': 153,
    'getpgid': 155, 'getsid': 156, 'getgroups': 158, 'uname': 160,
    'getrlimit': 163, 'getrusage': 165, 'umask': 166,
    'gettimeofday': 169, 'getpid': 172, 'getppid': 173, 'getuid': 174,
    'geteuid': 175, 'getgid': 176, 'getegid': 177, 'gettid': 178,
    'sysinfo': 179, 'brk': 214, 'munmap': 215, 'mremap': 216,
    'mmap': 222, 'mprotect': 226, 'mincore': 232, 'madvise': 233,
    'getcpu': 168, 'getrandom': 278, 'membarrier': 283, 'statx': 291,
    'rseq': 293, 'close_range': 436, 'faccessat2': 439, 'epoll_pwait2': 441,
}


def install_seccomp(libc):
    machine = platform.machine()
    if machine == 'x86_64':
        calls, arch, clone_nr, tgkill_nr, fcntl_nr = SYSCALLS_X86, 0xC000003E, 56, 234, 72
    elif machine in ('aarch64', 'arm64'):
        calls, arch, clone_nr, tgkill_nr, fcntl_nr = SYSCALLS_ARM, 0xC00000B7, 220, 131, 25
    else:
        raise InfrastructureError('unsupported sandbox architecture')
    ALLOW, KILL, DENY = 0x7FFF0000, 0x80000000, 0x00050000 | errno.EPERM
    instructions = []

    def emit(code, jt=0, jf=0, k=0):
        instructions.append((code, jt, jf, k))

    # BPF load absolute, equality, return, AND; seccomp_data offsets.
    emit(0x20, k=4)
    emit(0x15, jt=1, k=arch)
    emit(0x06, k=KILL)
    emit(0x20, k=0)
    # glibc falls back to inspectable clone() flags when clone3 is ENOSYS.
    emit(0x15, jf=1, k=435)
    emit(0x06, k=0x00050000 | errno.ENOSYS)
    # Only ordinary POSIX threads sharing VM, FS, files, and signal handlers.
    required, permitted = 0x10F00, 0x3D0F00
    emit(0x15, jf=12, k=clone_nr)
    emit(0x20, k=20)
    emit(0x15, jt=1, k=0)
    emit(0x06, k=DENY)
    emit(0x20, k=16)
    emit(0x54, k=required)
    emit(0x15, jt=1, k=required)
    emit(0x06, k=DENY)
    emit(0x20, k=16)
    emit(0x54, k=(~permitted) & 0xFFFFFFFF)
    emit(0x15, jt=1, k=0)
    emit(0x06, k=DENY)
    emit(0x06, k=ALLOW)
    # F_SETOWN/F_SETSIG and leases can deliver signals to other processes.
    # Permit descriptor operations only, and disallow O_ASYNC in F_SETFL.
    emit(0x15, jf=18, k=fcntl_nr)
    emit(0x20, k=24)
    for command in (0, 1, 2, 3, 1030):
        emit(0x15, jf=1, k=command)
        emit(0x06, k=ALLOW)
    emit(0x15, jt=1, k=4)
    emit(0x06, k=DENY)
    emit(0x20, k=32)
    emit(0x54, k=0x2000)
    emit(0x15, jt=1, k=0)
    emit(0x06, k=DENY)
    emit(0x06, k=ALLOW)
    # Thread-directed signals are confined to this process.
    emit(0x15, jf=4, k=tgkill_nr)
    emit(0x20, k=16)
    emit(0x15, jt=1, k=os.getpid())
    emit(0x06, k=DENY)
    emit(0x06, k=ALLOW)
    for number in sorted(set(n for n in calls.values() if n >= 0)):
        emit(0x15, jf=1, k=number)
        emit(0x06, k=ALLOW)
    emit(0x06, k=DENY)

    class Filter(ctypes.Structure):
        _fields_ = [('code', ctypes.c_ushort), ('jt', ctypes.c_ubyte),
                    ('jf', ctypes.c_ubyte), ('k', ctypes.c_uint)]

    class Program(ctypes.Structure):
        _fields_ = [('len', ctypes.c_ushort), ('filter', ctypes.POINTER(Filter))]

    filters = (Filter * len(instructions))(*(Filter(*i) for i in instructions))
    program = Program(len(instructions), filters)
    if libc.prctl(22, 2, ctypes.byref(program), 0, 0) != 0:
        raise OSError(ctypes.get_errno(), 'seccomp installation failed')


def sandbox(snapshot):
    if sys.platform != 'linux' or platform.machine() not in ('x86_64', 'aarch64', 'arm64'):
        raise InfrastructureError('Linux x86_64 or aarch64 is required')
    # RLIMIT_NPROC does not constrain real UID 0. Root-run graders must give the
    # worker an ordinary UID; only the public snapshot becomes world-readable.
    if os.geteuid() == 0:
        os.chmod(snapshot, 0o555)
        for path in Path(snapshot).iterdir():
            os.chmod(path, 0o444)
        os.setgroups([])
        os.setresgid(65534, 65534, 65534)
        os.setresuid(65534, 65534, 65534)
    # Set hard limits before candidate code can run; they cannot be raised later.
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT, MEMORY_LIMIT))
    resource.setrlimit(resource.RLIMIT_CPU, (4800, 4801))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_NPROC, (128, 128))
    cpus = sorted(os.sched_getaffinity(0))[:8]
    os.sched_setaffinity(0, cpus)
    libc = ctypes.CDLL(None, use_errno=True)
    # Also remove capabilities if Python was launched with file capabilities.
    class CapHeader(ctypes.Structure):
        _fields_ = [('version', ctypes.c_uint32), ('pid', ctypes.c_int)]

    class CapData(ctypes.Structure):
        _fields_ = [('effective', ctypes.c_uint32), ('permitted', ctypes.c_uint32),
                    ('inheritable', ctypes.c_uint32)]

    cap_header = CapHeader(0x20080522, 0)
    caps = (CapData * 2)()
    capset_nr = 126 if platform.machine() == 'x86_64' else 91
    _syscall(libc, capset_nr, ctypes.byref(cap_header), ctypes.byref(caps))
    if libc.prctl(38, 1, 0, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS
        raise OSError(ctypes.get_errno(), 'no_new_privs failed')
    if libc.prctl(4, 0, 0, 0, 0) != 0:  # PR_SET_DUMPABLE
        raise OSError(ctypes.get_errno(), 'disabling dumps failed')
    paths = [snapshot, '/dev/null', '/dev/urandom', '/dev/random',
             '/etc/ld.so.cache', '/etc/localtime', '/usr/share/zoneinfo']
    paths.extend(p for p in sys.path if p and Path(p).exists())
    paths.extend(sysconfig.get_paths()[key] for key in ('stdlib', 'platstdlib', 'purelib', 'platlib'))
    paths.extend(['/lib', '/lib64', '/usr/lib', '/usr/lib64'])
    # A Python installation may put its extension dependencies beside its binary.
    paths.append(str(Path(sys.base_prefix) / 'lib'))
    install_landlock(libc, paths)
    install_seccomp(libc)


def worker(snapshot, result_fd):
    """No candidate bytecode runs until the kernel sandbox is active."""
    try:
        snapshot = Path(snapshot).resolve()
        source = (snapshot / 'initial_program.py').read_bytes()
        original = (snapshot / 'template.py').read_bytes()
        sys.dont_write_bytecode = True
        os.chdir(snapshot)
        # -I excludes the caller's directory and PYTHONPATH. Only trusted copies
        # of these two task modules are present in the added directory.
        sys.path.insert(0, str(snapshot))
        import numpy as np
        import random
        random.seed(SEED)
        np.random.seed(SEED)
        load_module('txn_simulator', snapshot / 'txn_simulator.py')
        load_module('workloads', snapshot / 'workloads.py')
        # Both confinement mechanisms must precede every candidate-controlled
        # thread; subsequently created threads inherit them from this thread.
        if len(os.listdir('/proc/self/task')) != 1:
            raise InfrastructureError('worker setup unexpectedly created native threads')
        sandbox(snapshot)
        os.write(result_fd, b'R\n')
    except BaseException:
        os.write(result_fd, b'E\n')
        os._exit(73)
    # Capture helpers now; none of these are a trust boundary. The parent treats
    # even correctly framed replies as attacker-controlled schedule proposals.
    write, dumps, exit_process = os.write, json.dumps, os._exit
    try:
        check_ast_boundary(source, original)
        candidate_spec = importlib.util.spec_from_file_location('initial_program', snapshot / 'initial_program.py')
        candidate_module = importlib.util.module_from_spec(candidate_spec)
        sys.modules['initial_program'] = candidate_module
        exec(compile(source, candidate_module.__file__, 'exec', dont_inherit=True), candidate_module.__dict__)
        result = candidate_module.get_random_costs()
        if not isinstance(result, (tuple, list)) or len(result) != 2:
            raise Invalid('bad return shape')
        schedules = result[1]
        if not isinstance(schedules, (tuple, list)) or len(schedules) != 3:
            raise Invalid('expected three schedules')
        plain = []
        for seq in schedules:
            # The simulator uses len(seq) and seq[i], not iteration. Support
            # ranges, array.array, and other indexable schedules on that basis.
            if len(seq) != 100:
                raise Invalid('schedule must have 100 transaction IDs')
            if isinstance(seq, np.ndarray) and seq.ndim != 1:
                raise Invalid('schedule must be one-dimensional')
            row = []
            for index in range(100):
                value = seq[index]
                if isinstance(value, (int, np.integer)) and not isinstance(value, (bool, np.bool_)):
                    row.append(int(value))
                else:
                    raise Invalid('transaction IDs must be integers, not booleans or floats')
            plain.append(row)
        reply = {'schedules': plain}
    except BaseException as exc:
        # Only fixed messages leave the worker: no arbitrary exception __str__.
        if isinstance(exc, SyntaxError):
            reply = {'error': 'submission has invalid Python syntax'}
        elif isinstance(exc, Invalid):
            reply = {'error': 'invalid return value or evolve block structure'}
        else:
            reply = {'error': 'candidate raised an exception'}
    try:
        data = dumps(reply, separators=(',', ':'), allow_nan=False).encode('utf-8')
        while data:
            data = data[write(result_fd, data):]
    except BaseException:
        exit_process(1)
    # Avoid candidate atexit handlers, finalizers, and non-daemon threads.
    exit_process(0)


def run_worker(snapshot, time_limit=TIME_LIMIT):
    read_fd, write_fd = os.pipe2(os.O_CLOEXEC)
    proc = None
    try:
        env = {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
               'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1',
               'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1'}
        deadline = time.monotonic() + time_limit
        proc = subprocess.Popen(
            [sys.executable, '-I', '-B', str(Path(__file__).resolve()),
             '--worker', str(snapshot), str(write_fd)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            close_fds=True, pass_fds=(write_fd,), start_new_session=True, env=env,
            cwd=snapshot,
        )
        os.close(write_fd)
        write_fd = -1
        os.set_blocking(read_fd, False)
        data = bytearray()
        eof = False
        with selectors.DefaultSelector() as selector:
            selector.register(read_fd, selectors.EVENT_READ)
            while not (eof and proc.poll() is not None):
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise Invalid('600-second time limit exceeded')
                if eof:
                    try:
                        proc.wait(timeout=remaining)
                    except subprocess.TimeoutExpired:
                        raise Invalid('600-second time limit exceeded') from None
                    break
                for _, _ in selector.select(min(remaining, 0.1)):
                    part = os.read(read_fd, 8192)
                    if not part:
                        eof = True
                        selector.unregister(read_fd)
                        break
                    data.extend(part)
                    if len(data) > REPLY_LIMIT:
                        raise Invalid('worker response exceeds size limit')
        if data[:2] != b'R\n':
            raise InfrastructureError('worker setup failed (requires numpy, Landlock ABI >= 3 and seccomp)')
        if proc.returncode != 0:
            raise Invalid('candidate worker crashed or exceeded a resource limit')
        return bytes(data[2:])
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait()
        os.close(read_fd)
        if write_fd >= 0:
            os.close(write_fd)


def parse_schedules(raw):
    def object_pairs(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError('duplicate JSON key')
            obj[key] = value
        return obj

    def bad_constant(value):
        raise ValueError('non-finite JSON number')

    try:
        reply = json.loads(raw, object_pairs_hook=object_pairs, parse_constant=bad_constant)
    except (ValueError, RecursionError, UnicodeError):
        raise Invalid('malformed worker response') from None
    if type(reply) is not dict or set(reply) != {'schedules'}:
        # Do not reflect arbitrary worker-controlled text into the result.
        known_errors = ('submission has invalid Python syntax',
                        'invalid return value or evolve block structure',
                        'candidate raised an exception')
        if type(reply) is dict and type(reply.get('error')) is str and reply['error'] in known_errors:
            raise Invalid(reply['error'])
        raise Invalid('candidate failed to return three schedules')
    schedules = reply['schedules']
    if type(schedules) is not list or len(schedules) != 3:
        raise Invalid('expected three schedules')
    for i, seq in enumerate(schedules, 1):
        if type(seq) is not list or len(seq) != 100:
            raise Invalid(f'workload {i}: expected 100 transaction IDs')
        if any(type(x) is not int for x in seq):
            raise Invalid(f'workload {i}: transaction IDs must be integers')
        if sorted(seq) != list(range(100)):
            raise Invalid(f'workload {i}: schedule is not a permutation of 0..99')
    return schedules


def score_schedules(schedules, snapshot):
    # Only the original modules are imported here, after the untrusted process
    # has terminated. No returned objects, imports, or numeric claims are reused.
    sys.dont_write_bytecode = True
    simulator = load_module('_trusted_txn_simulator', snapshot / 'txn_simulator.py')
    workloads = load_module('_trusted_workloads', snapshot / 'workloads.py')
    total = 0
    for i, schedule in enumerate(schedules, 1):
        workload = simulator.Workload(getattr(workloads, f'WORKLOAD_{i}'))
        if workload.num_txns != 100:
            raise InfrastructureError('unexpected task workload size')
        cost = workload.get_opt_seq_cost(schedule)
        if type(cost) is not int or cost <= 0:
            raise InfrastructureError('invalid trusted simulator cost')
        total += cost
    return total


def evaluate(candidate_path, spec_path=None):
    spec_path = Path(spec_path or os.environ.get('TXN_SPEC', str(DEFAULT_SPEC)))
    try:
        candidate = read_candidate(candidate_path)
        original = check_edit_boundary(candidate, (spec_path / 'initial_program.py').read_bytes())
        # Snapshot only explicitly named trusted files; never import candidate
        # neighbors, accept cached bytecode, or write anything into TXN_SPEC.
        with tempfile.TemporaryDirectory(prefix='txn-grader-') as directory:
            snapshot = Path(directory)
            (snapshot / 'initial_program.py').write_bytes(candidate)
            (snapshot / 'template.py').write_bytes(original)
            for name in ('txn_simulator.py', 'workloads.py'):
                (snapshot / name).write_bytes((spec_path / name).read_bytes())
            raw = run_worker(snapshot)
            schedules = parse_schedules(raw)
            total = score_schedules(schedules, snapshot)
        return {'valid': True, 'total_makespan': total,
                'score': 1_000_000 / (1 + total), 'reason': 'ok'}
    except Invalid as exc:
        return {'valid': False, 'total_makespan': None, 'score': None, 'reason': str(exc)}


def main():
    if len(sys.argv) == 4 and sys.argv[1] == '--worker':
        worker(sys.argv[2], int(sys.argv[3]))
        return 1
    try:
        if len(sys.argv) != 2:
            raise Invalid('usage: python3 evaluator.py /path/to/initial_program.py')
        answer = evaluate(sys.argv[1])
        status = 0
    except Invalid as exc:
        answer = {'valid': False, 'total_makespan': None, 'score': None, 'reason': str(exc)}
        status = 0
    except BaseException as exc:
        # Infrastructure failure is distinct from an invalid submission.
        print(f'evaluator error: {type(exc).__name__}: {exc}', file=sys.stderr)
        answer = {'valid': False, 'total_makespan': None, 'score': None,
                  'reason': 'evaluator infrastructure failure'}
        status = 1
    print(json.dumps(answer, separators=(',', ':'), allow_nan=False))
    return status


if __name__ == '__main__':
    raise SystemExit(main())
