#!/usr/bin/env python3
"""Independent, Linux-sandboxed grader for the published transaction task.

Usage: TXN_SPEC=/read/only/spec python3 evaluator.py candidate/initial_program.py
No candidate code or candidate-controlled serialized Python objects enter the parent.
"""
from __future__ import annotations

import ast
import contextlib
import ctypes
import errno
import io
import json
import math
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
import tokenize
import types

START = '# EVOLVE-BLOCK-START'
END = '# EVOLVE-BLOCK-END'
SEED = 432  # Set once for all submissions; see DECISIONS.md.
TIME_LIMIT = 600.0
STARTUP_LIMIT = 30.0
SOURCE_LIMIT = 4 * 1024 * 1024
RESULT_LIMIT = 64 * 1024
MEMORY_LIMIT = 12 * 1024**3
DEFAULT_SPEC = '<data>/spec'


class Invalid(Exception):
    """A candidate failed a contract or resource check."""


class InfrastructureError(Exception):
    """A trusted prerequisite failed, rather than a candidate."""


def source_text(data):
    try:
        return data.decode('utf-8').replace('\r\n', '\n').replace('\r', '\n')
    except UnicodeError:
        raise Invalid('source must be UTF-8') from None


def split_source(source):
    # Only physical Python newlines count, not form feeds inside string literals.
    lines = source.split('\n')
    starts = [i for i, line in enumerate(lines) if line == START]
    ends = [i for i, line in enumerate(lines) if line == END]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise Invalid('expected exactly one ordered pair of EVOLVE markers')
    a, b = starts[0], ends[0]
    return '\n'.join(lines[:a + 1]) + '\n', '\n'.join(lines[b:]), a + 1, b + 1


def check_exterior(source, original):
    prefix, suffix, _, _ = split_source(original)
    actual_prefix, actual_suffix, _, _ = split_source(source)
    if (actual_prefix, actual_suffix) != (prefix, suffix):
        raise Invalid('code outside the EVOLVE block was changed')


def check_syntax_boundary(source, original):
    """Run only in the resource-limited child: even AST parsing is untrusted work."""
    def outside(text):
        _, _, a, b = split_source(text)
        comments = {(tok.start[0], tok.string) for tok in
                    tokenize.generate_tokens(io.StringIO(text).readline)
                    if tok.type == tokenize.COMMENT and tok.start[1] == 0}
        if (a, START) not in comments or (b, END) not in comments:
            raise Invalid('EVOLVE markers must be real top-level comments')
        tree = ast.parse(text, filename='initial_program.py')
        external = []
        for node in tree.body:
            first = min([node.lineno] + [d.lineno for d in getattr(node, 'decorator_list', [])])
            last = node.end_lineno
            if last < a or first > b:
                external.append(ast.dump(node, include_attributes=False))
            elif not (a < first and last < b):
                raise Invalid('a Python statement crosses an EVOLVE boundary')
        return external
    try:
        if outside(source) != outside(original):
            raise Invalid('parsed code outside the EVOLVE block was changed')
    except (SyntaxError, tokenize.TokenError, IndentationError, RecursionError):
        raise Invalid('invalid Python source or EVOLVE boundary') from None


def read_candidate(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise Invalid('candidate must be a regular file')
            data = stream.read(SOURCE_LIMIT + 1)
    except OSError:
        raise Invalid('cannot read candidate file') from None
    if len(data) > SOURCE_LIMIT:
        raise Invalid('candidate exceeds the 4 MiB source limit')
    return source_text(data)


def trusted_modules(spec):
    """Explicit files, no imports from the candidate's directory, no .pyc writes."""
    modules = []
    for name in ('txn_simulator', 'workloads'):
        module = types.ModuleType(name)
        module.__file__ = str(spec / (name + '.py'))
        exec(compile((spec / (name + '.py')).read_bytes(), module.__file__, 'exec'), module.__dict__)
        modules.append(module)
    return modules


def _checked(result, operation):
    if result < 0:
        value = ctypes.get_errno()
        raise InfrastructureError(f'{operation} failed (errno {value})')
    return result


def restrict_filesystem(libc, read_paths):
    """Landlock is enforced in the kernel, including for ctypes/native code."""
    # Syscall numbers are shared by x86_64 and aarch64.
    abi = _checked(libc.syscall(444, 0, 0, 1), 'Landlock ABI query')
    if abi < 3:
        raise InfrastructureError('Landlock ABI >= 3 is required')
    # Handle all file access, including REFER (v2), TRUNCATE (v3), IOCTL_DEV (v5).
    handled = (1 << 15) - 1
    if abi >= 5:
        handled |= 1 << 15

    class Ruleset(ctypes.Structure):
        _fields_ = [('handled_access_fs', ctypes.c_uint64)]

    class PathRule(ctypes.Structure):
        _pack_ = 1
        _fields_ = [('allowed_access', ctypes.c_uint64), ('parent_fd', ctypes.c_int)]

    attr = Ruleset(handled)
    ruleset = _checked(libc.syscall(444, ctypes.byref(attr), ctypes.sizeof(attr), 0), 'Landlock ruleset')
    try:
        for path, rights in read_paths:
            if not os.path.exists(path):
                continue
            fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                rule = PathRule(rights, fd)
                _checked(libc.syscall(445, ruleset, 1, ctypes.byref(rule), 0), 'Landlock path rule')
            finally:
                os.close(fd)
        _checked(libc.prctl(38, 1, 0, 0, 0), 'no_new_privs')
        _checked(libc.syscall(446, ruleset, 0), 'Landlock enforcement')
    finally:
        os.close(ruleset)


def restrict_syscalls(libc):
    """Small BPF allowlist, without a libseccomp or external-program dependency."""
    arch = platform.machine().lower()
    if arch in ('x86_64', 'amd64'):
        audit_arch = 0xC000003E
        # Reads/descriptor I/O, memory, clocks, local synchronization and identity.
        allowed = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16,
                   17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 32, 33, 34,
                   35, 36, 37, 38, 39, 60, 63, 72, 73, 74, 75, 78, 79, 80, 81,
                   89, 96, 97, 98, 99, 100, 102, 104, 107, 108, 110, 111, 115, 121,
                   124, 127, 128, 130, 131, 140, 142, 143, 144, 145, 146, 147,
                   148, 158, 160, 186, 187, 201, 202, 203, 204, 217, 218, 219,
                   228, 229, 230, 231, 232, 233, 234, 257, 262, 267, 269, 270,
                   271, 273, 274, 281, 284, 285, 286, 287, 288, 289, 290, 291,
                   292, 293, 295, 296, 302, 309, 318, 324, 327, 328, 332, 334,
                   436, 439, 441, 449]
        # Remove mutation of other processes, signal delivery, sockets, kernel I/O.
        allowed = [n for n in allowed if n not in (16, 72, 73, 142, 144, 203, 234, 274, 288, 302)]
        clone_nr, prlimit_nr, fcntl_nr = 56, 302, 72
    elif arch in ('aarch64', 'arm64'):
        audit_arch = 0xC00000B7
        allowed = [17, 19, 20, 21, 22, 23, 24, 25, 29, 46, 48, 49, 50, 56, 57,
                   59, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 72, 73, 78,
                   79, 80, 82, 83, 93, 94, 96, 98, 99, 101, 113, 114, 115,
                   123, 124, 127, 128, 129, 130, 132, 133, 134, 135, 136, 137,
                   138, 139, 153, 155, 158, 160, 163, 164, 165, 166, 168, 169,
                   172, 173, 174, 175, 176, 177, 178, 179, 214, 215, 216,
                   222, 226, 227, 232, 233, 260, 261, 278, 283, 286, 287,
                   291, 293, 436, 439, 441, 449]
        clone_nr, prlimit_nr, fcntl_nr = 220, 261, 25
        allowed = [n for n in allowed if n not in (25, 29, 129, 130, 138, 261)]
    else:
        raise InfrastructureError('sandbox supports Linux x86_64 and aarch64')

    # sock_filter: code, jump-if-true, jump-if-false, constant.
    instructions = []
    def ins(code, jt=0, jf=0, k=0):
        instructions.append((code, jt, jf, k))
    LD, JEQ, JSET, RET = 0x20, 0x15, 0x45, 0x06
    ALLOW, KILL, DENY = 0x7fff0000, 0x80000000, 0x00050000 | errno.EPERM
    ins(LD, k=4)  # struct seccomp_data.arch
    ins(JEQ, 1, 0, audit_arch)
    ins(RET, k=KILL)
    ins(LD, k=0)  # syscall number; x32 numbers cannot match the allowlist
    # glibc must fall back to clone(), whose flags can be checked by classic BPF.
    ins(JEQ, 0, 1, 435)  # clone3
    ins(RET, k=0x00050000 | errno.ENOSYS)
    # Only pthread-style clones, never a new process. No namespace/vfork flags.
    ins(JEQ, 0, 7, clone_nr)
    ins(LD, k=16)  # args[0], low 32 bits
    ins(JSET, 0, 4, 0x10000)  # CLONE_THREAD required
    thread_flags = 0x100 | 0x200 | 0x400 | 0x800 | 0x10000 | 0x40000 | 0x80000 | 0x100000 | 0x200000 | 0x1000000
    ins(JSET, 3, 0, (~thread_flags) & 0xffffffff)
    ins(LD, k=20)  # args[0], high 32 bits
    ins(JEQ, 0, 1, 0)
    ins(RET, k=ALLOW)
    ins(RET, k=DENY)
    # F_SETOWN/F_SETSIG and O_ASYNC could otherwise send signals to the parent
    # through an inherited pipe without a kill() syscall.
    fcntl_body = [(LD, 0, 0, 24)]
    for command in (0, 1, 2, 3, 1030, 1031, 1032):
        fcntl_body.extend([(JEQ, 0, 1, command), (RET, 0, 0, ALLOW)])
    fcntl_body.extend([(JEQ, 1, 0, 4), (RET, 0, 0, DENY),
                       (LD, 0, 0, 32), (JSET, 1, 0, 0x2000),
                       (RET, 0, 0, ALLOW), (RET, 0, 0, DENY)])
    ins(JEQ, 0, len(fcntl_body), fcntl_nr)
    instructions.extend(fcntl_body)
    # prlimit may only read/change the worker's own limits (pid == 0).
    ins(JEQ, 0, 6, prlimit_nr)
    ins(LD, k=16)
    ins(JEQ, 0, 3, 0)
    ins(LD, k=20)
    ins(JEQ, 0, 1, 0)
    ins(RET, k=ALLOW)
    ins(RET, k=DENY)
    for number in sorted(set(allowed)):
        ins(JEQ, 0, 1, number)
        ins(RET, k=ALLOW)
    ins(RET, k=DENY)

    class Filter(ctypes.Structure):
        _fields_ = [('code', ctypes.c_ushort), ('jt', ctypes.c_ubyte),
                    ('jf', ctypes.c_ubyte), ('k', ctypes.c_uint)]
    class Program(ctypes.Structure):
        _fields_ = [('len', ctypes.c_ushort), ('filter', ctypes.POINTER(Filter))]
    filters = (Filter * len(instructions))(*(Filter(*i) for i in instructions))
    program = Program(len(instructions), filters)
    _checked(libc.prctl(38, 1, 0, 0, 0), 'no_new_privs')
    # TSYNC ensures the filter also covers any library-created threads.
    seccomp_nr = 317 if audit_arch == 0xC000003E else 277
    result = libc.syscall(seccomp_nr, 1, 1, ctypes.byref(program))
    if result != 0:
        raise InfrastructureError(f'seccomp enforcement failed (result {result})')


def sandbox(root):
    if not sys.platform.startswith('linux'):
        raise InfrastructureError('Linux sandbox required')
    libc = ctypes.CDLL(None, use_errno=True)
    # Lower hard limits before executing any candidate code.
    for kind, limit in [(resource.RLIMIT_AS, MEMORY_LIMIT), (resource.RLIMIT_CORE, 0),
                        (resource.RLIMIT_FSIZE, 1024 * 1024),
                        (resource.RLIMIT_NOFILE, 64),
                        (resource.RLIMIT_NPROC, 256),
                        (resource.RLIMIT_CPU, int(TIME_LIMIT * 8) + 10)]:
        _, hard = resource.getrlimit(kind)
        if hard != resource.RLIM_INFINITY:
            limit = min(limit, hard)
        resource.setrlimit(kind, (limit, limit))
    if hasattr(os, 'sched_getaffinity'):
        available = sorted(os.sched_getaffinity(0))[:8]
        os.sched_setaffinity(0, available)
    _checked(libc.prctl(4, 0, 0, 0, 0), 'disable dumpability')
    os.umask(0o077)
    os.chdir(root)
    # READ_FILE | READ_DIR. No WRITE_FILE, EXECUTE, creation or deletion rights.
    paths = [(str(root), 12)]
    # Python and extension modules, including NumPy's shared-library dependencies.
    for path in set([sys.base_prefix, sys.prefix, '/usr/lib', '/usr/lib64',
                     '/usr/local/lib', '/lib', '/lib64'] +
                    [p for p in sys.path if p and ('site-packages' in p or 'dist-packages' in p)]):
        resolved = str(Path(path).resolve())
        if resolved == '/':
            raise InfrastructureError('refusing a filesystem-wide sandbox exception')
        paths.append((resolved, 12 if os.path.isdir(resolved) else 4))
    for path in ['/etc/ld.so.cache', '/etc/localtime', '/dev/urandom', '/dev/random']:
        paths.append((path, 4))
    paths.append(('/dev/null', 6))  # READ_FILE | WRITE_FILE
    restrict_filesystem(libc, paths)
    restrict_syscalls(libc)


def worker(root):
    root = Path(root)
    # The only inherited writable descriptor is the bounded result pipe.
    protocol = os.dup(1)
    null = os.open('/dev/null', os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(null, fd)
    os.close(null)
    send = os.write
    finish = os._exit
    encode = json.dumps
    try:
        if os.geteuid() == 0:
            # RLIMIT_NPROC does not constrain root; discard all root credentials.
            for path in root.iterdir():
                os.chown(path, 65534, 65534)
            os.chown(root, 65534, 65534)
            os.setgroups([])
            os.setresgid(65534, 65534, 65534)
            os.setresuid(65534, 65534, 65534)
        sandbox(root)
        sys.path.insert(0, str(root))
        import random
        try:
            import numpy as np
        except ImportError:
            np = None
        simulator, workloads = trusted_modules(root)
        sys.modules['txn_simulator'] = simulator
        sys.modules['workloads'] = workloads
        source = (root / 'initial_program.py').read_text(encoding='utf-8')
        original = (root / 'original.py').read_text(encoding='utf-8')
    except BaseException as error:
        send(protocol, ('SETUP_ERROR: ' + str(error)[:1000] + '\n').encode('ascii', 'replace'))
        finish(0)
    send(protocol, b'READY\n')
    try:
        check_syntax_boundary(source, original)
        random.seed(SEED)
        if np is not None:
            np.random.seed(SEED)
        module = types.ModuleType('candidate')
        module.__file__ = str(root / 'initial_program.py')
        sys.modules['candidate'] = module
        exec(compile(source, module.__file__, 'exec'), module.__dict__)
        answer = module.get_random_costs()
        # Consume candidate-owned objects only inside the sandbox.
        if not isinstance(answer, (list, tuple)) or len(answer) != 2:
            raise Invalid('get_random_costs must return (total, schedules)')
        reported, schedules = answer
        if not isinstance(schedules, (list, tuple)) or len(schedules) != 3:
            raise Invalid('expected three schedules')
        import itertools
        import operator
        converted = []
        for schedule in schedules:
            items = list(itertools.islice(iter(schedule), 101))
            if len(items) != 100:
                raise Invalid('each schedule must contain exactly 100 transactions')
            indices = []
            for item in items:
                if isinstance(item, bool) or (np is not None and isinstance(item, np.bool_)):
                    raise Invalid('boolean transaction indices are not allowed')
                indices.append(operator.index(item))
            converted.append(indices)
        if isinstance(reported, bool) or (np is not None and isinstance(reported, np.bool_)):
            raise Invalid('invalid reported total')
        # Accept equivalent real numeric totals without rounding or truncation.
        import numbers
        if isinstance(reported, numbers.Integral):
            reported = operator.index(reported)
        elif isinstance(reported, numbers.Real):
            reported = float(reported)
            if not math.isfinite(reported):
                raise Invalid('non-finite reported total')
        else:
            raise Invalid('invalid reported total')
        payload = {'status': 'ok', 'schedules': converted, 'reported': reported}
    except BaseException:
        payload = {'status': 'invalid'}
    try:
        message = encode(payload, allow_nan=False, separators=(',', ':')).encode('ascii') + b'\n'
        if len(message) > RESULT_LIMIT:
            finish(1)
        while message:
            count = send(protocol, message)
            message = message[count:]
    except BaseException:
        finish(1)
    finish(0)  # Skip candidate atexit handlers and join-free non-daemon threads.


def run_worker(root):
    env = {'PATH': os.defpath, 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
           'PYTHONHASHSEED': str(SEED), 'PYTHONDONTWRITEBYTECODE': '1',
           'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1',
           'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1'}
    # -I/-E would ignore PYTHONHASHSEED. Instead use -s, a clean environment and
    # a sanitized sys.path, preserving the fixed seed without loading user sites.
    command = [sys.executable, '-s', '-B', str(Path(__file__).resolve()), '--_worker', str(root)]
    process = subprocess.Popen(command, cwd=root, env=env, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               start_new_session=True, close_fds=True)
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ)
    os.set_blocking(process.stdout.fileno(), False)
    data = bytearray()
    ready = False
    deadline = time.monotonic() + STARTUP_LIMIT
    try:
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                if not ready:
                    raise InfrastructureError('sandbox initialization timed out')
                raise Invalid('600-second time limit exceeded')
            events = selector.select(min(remaining, 0.2))
            for key, _ in events:
                chunk = os.read(key.fd, 8192)
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                data.extend(chunk)
                if len(data) > RESULT_LIMIT:
                    raise Invalid('result exceeds the 64 KiB limit')
                if not ready and b'\n' in data:
                    first, _, rest = data.partition(b'\n')
                    if first != b'READY':
                        raise InfrastructureError('sandbox initialization failed: ' + first.decode('ascii', 'replace'))
                    ready = True
                    data = bytearray(rest)
                    deadline = time.monotonic() + TIME_LIMIT
            if process.poll() is not None and not selector.get_map():
                break
        if not ready:
            raise InfrastructureError('sandbox initialization failed')
        if process.returncode != 0:
            raise Invalid('candidate process failed')
        try:
            payload = json.loads(data)
        except (ValueError, UnicodeError, RecursionError):
            raise Invalid('malformed candidate result') from None
        if type(payload) is not dict or payload.get('status') != 'ok':
            raise Invalid('candidate failed or returned an invalid result')
        return payload
    finally:
        # killpg also handles any process created before sandbox installation;
        # after installation only threads are possible and die with the worker.
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        process.wait()
        selector.close()
        process.stdout.close()


def evaluate(candidate, spec):
    source = read_candidate(candidate)
    try:
        original = source_text((spec / 'initial_program.py').read_bytes())
        simulator_source = (spec / 'txn_simulator.py').read_bytes()
        workloads_source = (spec / 'workloads.py').read_bytes()
    except (OSError, Invalid):
        raise InfrastructureError('cannot read original task files') from None
    check_exterior(source, original)
    # Read and instantiate the reference model before executing the submission.
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            simulator, workloads = trusted_modules(spec)
            references = [simulator.Workload(getattr(workloads, f'WORKLOAD_{i}')) for i in (1, 2, 3)]
        if [w.num_txns for w in references] != [100, 100, 100]:
            raise ValueError('unexpected public workloads')
    except BaseException as error:
        raise InfrastructureError('cannot initialize the reference simulator') from error
    with tempfile.TemporaryDirectory(prefix='txn-grader-') as directory:
        root = Path(directory)
        for name, data in [('initial_program.py', source.encode('utf-8')),
                           ('original.py', original.encode('utf-8')),
                           ('txn_simulator.py', simulator_source),
                           ('workloads.py', workloads_source)]:
            (root / name).write_bytes(data)
            (root / name).chmod(0o400)
        payload = run_worker(root)
    schedules = payload.get('schedules')
    if type(schedules) is not list or len(schedules) != 3:
        raise Invalid('expected three schedules')
    for i, (schedule, reference) in enumerate(zip(schedules, references), 1):
        if (type(schedule) is not list or len(schedule) != reference.num_txns or
                any(type(t) is not int for t in schedule) or
                set(schedule) != set(range(reference.num_txns))):
            raise Invalid(f'schedule {i} is not a complete transaction permutation')
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        total = sum(w.get_opt_seq_cost(s) for w, s in zip(references, schedules))
    if type(total) is not int or total <= 0:
        raise InfrastructureError('reference simulator returned an invalid cost')
    if type(payload.get('reported')) not in (int, float) or payload['reported'] != total:
        raise Invalid('reported total disagrees with the reference simulator')
    return {'valid': True, 'total_makespan': total, 'score': 1_000_000 / (1 + total), 'reason': 'ok'}


def main():
    sys.dont_write_bytecode = True
    if len(sys.argv) == 3 and sys.argv[1] == '--_worker':
        # Remove the evaluator directory as an import source. Standard-library
        # and installed system packages remain; the worker adds its private copy.
        script_dir = str(Path(__file__).resolve().parent)
        sys.path[:] = [p for p in sys.path if p and str(Path(p).resolve()) != script_dir]
        worker(sys.argv[2])
        return 1
    status = 0
    try:
        if len(sys.argv) != 2:
            raise Invalid('usage: python3 evaluator.py /path/to/initial_program.py')
        spec = Path(os.environ.get('TXN_SPEC', DEFAULT_SPEC)).resolve()
        result = evaluate(sys.argv[1], spec)
    except Invalid as error:
        result = {'valid': False, 'total_makespan': None, 'score': None, 'reason': str(error)}
    except BaseException:
        result = {'valid': False, 'total_makespan': None, 'score': None,
                  'reason': 'evaluator infrastructure failure'}
        # Infrastructure diagnostics never contaminate the one-line JSON output.
        import traceback
        traceback.print_exc(file=sys.stderr)
        status = 1
    print(json.dumps(result, allow_nan=False, separators=(',', ':')))
    return status


if __name__ == '__main__':
    raise SystemExit(main())
