#!/usr/bin/env python3
"""Grade one transaction scheduler; only the subprocess executes submitted code."""
import ast
import contextlib
import ctypes
import errno
import io
import json
import os
from pathlib import Path
import platform
import re
import resource
import selectors
import signal
import stat
import subprocess
import sys
import sysconfig
import tempfile
import time
import tokenize
import types

START = '# EVOLVE-BLOCK-START\n'
END = '# EVOLVE-BLOCK-END\n'
SOURCE_LIMIT = 2 * 1024 * 1024
RESULT_LIMIT = 64 * 1024
TIME_LIMIT = 600.0
STARTUP_LIMIT = 30.0
MEMORY_LIMIT = 8 * 1024 ** 3
SEED = 0


class Invalid(Exception):
    pass


def _read_submission(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, 'rb') as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                raise Invalid('submission is not a regular file')
            data = f.read(SOURCE_LIMIT + 1)
        if len(data) > SOURCE_LIMIT:
            raise Invalid('submission exceeds 2 MiB')
        return data.decode('utf-8').replace('\r\n', '\n').replace('\r', '\n')
    except (OSError, UnicodeError, ValueError) as exc:
        raise Invalid('cannot read submission as UTF-8 Python') from exc


def _parts(source):
    starts = list(re.finditer(r'(?m)^# EVOLVE-BLOCK-START\n', source))
    ends = list(re.finditer(r'(?m)^# EVOLVE-BLOCK-END\n', source))
    if len(starts) != 1 or len(ends) != 1 or starts[0].end() > ends[0].start():
        raise Invalid('expected exactly one pair of evolve markers')
    a, b = starts[0], ends[0]
    return source[:a.end()], source[a.end():b.start()], source[b.start():]


def _check_source(source, original):
    prefix, _, suffix = _parts(source)
    expected_prefix, _, expected_suffix = _parts(original)
    if prefix != expected_prefix or suffix != expected_suffix:
        raise Invalid('code outside the evolve block was changed')
    try:
        comments = [(tok.string, tok.start[1]) for tok in
                    tokenize.generate_tokens(io.StringIO(source).readline)
                    if tok.type == tokenize.COMMENT]
        for marker in (START.strip(), END.strip()):
            if comments.count((marker, 0)) != 1:
                raise Invalid('evolve markers must be real top-level comments')
        # compile also catches context errors that ast.parse alone accepts.
        compile(source, 'initial_program.py', 'exec', dont_inherit=True)
    except (SyntaxError, ValueError, RecursionError, tokenize.TokenError) as exc:
        raise Invalid('submission has invalid Python syntax') from exc


def _simulator_module(source):
    # The authoritative simulator imports numpy but never references it. Avoid
    # loading a native library into the trusted supervisor just for this import.
    tree = ast.parse(source, filename='txn_simulator.py')
    tree.body = [node for node in tree.body if not
                 (isinstance(node, ast.Import) and len(node.names) == 1 and
                  node.names[0].name == 'numpy' and node.names[0].asname == 'np')]
    module = types.ModuleType('txn_simulator')
    exec(compile(tree, 'txn_simulator.py', 'exec'), module.__dict__)
    return module


def _trusted_inputs(spec):
    original = (spec / 'initial_program.py').read_text(encoding='utf-8')
    simulator = (spec / 'txn_simulator.py').read_text(encoding='utf-8')
    workload_source = (spec / 'workloads.py').read_text(encoding='utf-8')
    module = types.ModuleType('workloads')
    exec(compile(workload_source, 'workloads.py', 'exec'), module.__dict__)
    data = [getattr(module, 'WORKLOAD_' + str(i)) for i in (1, 2, 3)]
    Workload = _simulator_module(simulator).Workload
    sizes = [Workload(w).num_txns for w in data]
    return original, simulator, workload_source, Workload, data, sizes


def _landlock(readable, null_path):
    """Kernel-enforced filesystem access: runtime/input reads, no disk writes."""
    libc = ctypes.CDLL(None, use_errno=True)
    libc.syscall.restype = ctypes.c_long
    abi = libc.syscall(444, 0, 0, 1)  # landlock_create_ruleset(VERSION)
    if abi < 3:
        raise RuntimeError('Linux Landlock ABI >= 3 is required')
    read_file, read_dir, write_file = 1 << 2, 1 << 3, 1 << 1
    handled = (1 << (16 if abi >= 5 else 15)) - 1

    class Ruleset(ctypes.Structure):
        _fields_ = [('handled_access_fs', ctypes.c_uint64)]

    class PathRule(ctypes.Structure):
        _pack_ = 1
        _fields_ = [('allowed_access', ctypes.c_uint64), ('parent_fd', ctypes.c_int32)]

    attr = Ruleset(handled)
    ruleset = libc.syscall(444, ctypes.byref(attr), ctypes.sizeof(attr), 0)
    if ruleset < 0:
        raise OSError(ctypes.get_errno(), 'landlock_create_ruleset')
    try:
        for path in sorted(set(readable) | {null_path}):
            if not os.path.exists(path):
                continue
            fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                rights = read_file
                if stat.S_ISDIR(os.fstat(fd).st_mode):
                    rights |= read_dir
                if path == null_path:
                    rights |= write_file
                rule = PathRule(rights, fd)
                if libc.syscall(445, ruleset, 1, ctypes.byref(rule), 0) != 0:
                    raise OSError(ctypes.get_errno(), 'landlock_add_rule')
            finally:
                os.close(fd)
        if libc.prctl(38, 1, 0, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS
            raise OSError(ctypes.get_errno(), 'PR_SET_NO_NEW_PRIVS')
        if libc.syscall(446, ruleset, 0) != 0:
            raise OSError(ctypes.get_errno(), 'landlock_restrict_self')
    finally:
        os.close(ruleset)


def _seccomp():
    """Default-deny syscall policy; supports CPython/NumPy and native threads."""
    machine = platform.machine().lower()
    if machine in ('x86_64', 'amd64'):
        arch, clone, clone3, prlimit, fcntl, ioctl = 0xC000003E, 56, 435, 302, 72, 16
        allowed = {
            0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16,
            17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 32, 33,
            34, 35, 36, 37, 38, 39, 40, 60, 63, 72, 73, 74, 75, 78,
            79, 80, 81, 89, 95, 96, 97, 98, 99, 100, 102, 104, 107,
            108, 110, 111, 115, 118, 120, 121, 124, 131, 137, 138,
            143, 145, 146, 147, 148, 158, 186, 201, 202, 204, 217,
            218, 219, 228, 229, 230, 231, 232, 233, 257, 262, 267,
            269, 270, 271, 273, 281, 284, 289, 290, 291, 292, 293,
            295, 296, 318, 332, 334, 436, 439,
        }
    elif machine in ('aarch64', 'arm64'):
        arch, clone, clone3, prlimit, fcntl, ioctl = 0xC00000B7, 220, 435, 261, 25, 29
        allowed = {
            17, 19, 20, 21, 22, 23, 24, 25, 29, 32, 43, 44, 48, 49,
            50, 56, 57, 59, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70,
            71, 72, 73, 78, 79, 80, 82, 83, 85, 86, 87, 93, 94, 96,
            98, 99, 101, 102, 103, 113, 114, 115, 120, 121, 123,
            124, 125, 126, 127, 128, 132, 134, 135, 139, 153, 160,
            163, 165, 166, 169, 172, 173, 174, 175, 176, 177, 178,
            179, 214, 215, 216, 222, 226, 227, 232, 233, 278, 291,
            293, 436, 439,
        }
    else:
        raise RuntimeError('sandbox supports x86-64 and AArch64 Linux')

    # classic BPF over struct seccomp_data: nr at 0, arch at 4, args at 16.
    LD, JEQ, JSET, AND, RET = 0x20, 0x15, 0x45, 0x54, 0x06
    ALLOW, DENY, KILL = 0x7fff0000, 0x50000 | errno.EPERM, 0x80000000
    code = [(LD, 0, 0, 4), (JEQ, 1, 0, arch), (RET, 0, 0, KILL),
            (LD, 0, 0, 0)]
    # clone3 uses a pointer to flags; deny with ENOSYS so pthread falls back.
    code += [(JEQ, 0, 1, clone3), (RET, 0, 0, 0x50000 | errno.ENOSYS)]
    # Require CLONE_THREAD, forbid all flags except normal pthread flags.
    flags = 0x100 | 0x200 | 0x400 | 0x800 | 0x10000 | 0x40000
    flags |= 0x80000 | 0x100000 | 0x200000 | 0x1000000
    branch = [(LD, 0, 0, 20), (JEQ, 1, 0, 0), (RET, 0, 0, DENY),
              (LD, 0, 0, 16), (JSET, 1, 0, 0x10000), (RET, 0, 0, DENY),
              (AND, 0, 0, (~flags) & 0xffffffff),
              (JEQ, 1, 0, 0), (RET, 0, 0, DENY), (RET, 0, 0, ALLOW)]
    code += [(JEQ, 0, len(branch), clone)] + branch
    # prlimit64 may only QUERY this process; it must not change host limits.
    branch = []
    for offset in (16, 20, 32, 36):  # pid == 0 and new_limit == NULL
        branch += [(LD, 0, 0, offset), (JEQ, 1, 0, 0), (RET, 0, 0, DENY)]
    branch += [(RET, 0, 0, ALLOW)]
    code += [(JEQ, 0, len(branch), prlimit)] + branch
    # F_SETOWN/F_SETSIG can signal a different process through asynchronous I/O.
    # Allow only descriptor duplication and ordinary descriptor/status flags.
    allowed.discard(fcntl)
    branch = [(LD, 0, 0, 24)]
    for command in (0, 1, 2, 3, 1030):
        branch += [(JEQ, 0, 1, command), (RET, 0, 0, ALLOW)]
    branch += [(JEQ, 1, 0, 4), (RET, 0, 0, DENY), (LD, 0, 0, 32),
               (JSET, 0, 1, 0x2000), (RET, 0, 0, DENY), (RET, 0, 0, ALLOW)]
    code += [(JEQ, 0, len(branch), fcntl)] + branch
    allowed.discard(ioctl)
    branch = [(LD, 0, 0, 24)]
    for command in (0x5401, 0x5405, 0x541B):  # TCGETS, TCGETA, FIONREAD
        branch += [(JEQ, 0, 1, command), (RET, 0, 0, ALLOW)]
    branch += [(RET, 0, 0, DENY)]
    code += [(JEQ, 0, len(branch), ioctl)] + branch
    for nr in sorted(allowed):
        code += [(JEQ, 0, 1, nr), (RET, 0, 0, ALLOW)]
    code += [(RET, 0, 0, DENY)]

    class Filter(ctypes.Structure):
        _fields_ = [('code', ctypes.c_ushort), ('jt', ctypes.c_ubyte),
                    ('jf', ctypes.c_ubyte), ('k', ctypes.c_uint32)]

    class Program(ctypes.Structure):
        _fields_ = [('len', ctypes.c_ushort), ('filter', ctypes.POINTER(Filter))]

    filters = (Filter * len(code))(*(Filter(*row) for row in code))
    program = Program(len(code), filters)
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(22, 2, ctypes.byref(program), 0, 0) != 0:
        raise OSError(ctypes.get_errno(), 'PR_SET_SECCOMP')


def _set_limits():
    for key, value in ((resource.RLIMIT_AS, MEMORY_LIMIT),
                       (resource.RLIMIT_CORE, 0), (resource.RLIMIT_FSIZE, 0),
                       (resource.RLIMIT_NOFILE, 64),
                       (resource.RLIMIT_CPU, 8 * 610)):
        resource.setrlimit(key, (value, value))
    # Supplementary protection; the supervisor also watches thread count.
    resource.setrlimit(resource.RLIMIT_NPROC, (256, 256))
    os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:8])


def _worker(root, result_fd):
    """Everything after the ready byte is untrusted, including serialization."""
    write, finish = os.write, os._exit
    try:
        _set_limits()
        lib = Path(root) / 'lib'
        sys.path.insert(0, str(lib))
        import random
        import operator
        import itertools
        # Load NumPy before applying the filter, while only trusted code runs.
        try:
            import numpy as np
        except ModuleNotFoundError as exc:
            if exc.name != 'numpy':
                raise
            np = None
            # Enables stdlib-only smoke tests where NumPy is absent. This changes
            # no simulator computation and does not fake numpy for candidates.
            sys.modules['txn_simulator'] = _simulator_module(
                (lib / 'txn_simulator.py').read_text(encoding='utf-8'))
        import txn_simulator
        import workloads
        source = (lib / 'initial_program.py').read_text(encoding='utf-8')
        compiled = compile(source, str(lib / 'initial_program.py'), 'exec')
        template = (lib / 'template.py').read_text(encoding='utf-8')
        wrapper_node = next(n for n in ast.parse(template).body
                            if isinstance(n, ast.FunctionDef) and n.name == 'get_random_costs')
        wrapper_code = compile(ast.Module(body=[wrapper_node], type_ignores=[]),
                               'trusted_wrapper', 'exec')
        sizes = [txn_simulator.Workload(getattr(workloads, 'WORKLOAD_' + str(i))).num_txns
                 for i in (1, 2, 3)]
        runtime = {str(lib), str(Path(root) / 'scratch'), '/dev/urandom',
                   '/dev/random', '/etc/ld.so.cache', '/etc/localtime',
                   '/usr/share/zoneinfo'}
        # -I gives only interpreter-owned paths, never the candidate directory.
        runtime.update(p for p in sys.path if p and p != str(lib))
        runtime.update(sysconfig.get_path(k) for k in ('stdlib', 'platstdlib', 'purelib', 'platlib'))
        library_dir = sysconfig.get_config_var('LIBDIR')
        if library_dir:
            runtime.add(library_dir)
        runtime.update(('/lib', '/lib64', '/usr/lib', '/usr/lib64'))
        os.chdir(Path(root) / 'scratch')
        if len(os.listdir('/proc/self/task')) != 1:
            raise RuntimeError('trusted runtime started threads before isolation')
        _landlock(runtime, '/dev/null')
        _seccomp()
        random.seed(SEED)
        if np is not None:
            np.random.seed(SEED)
        write(result_fd, b'R\n')
        if os.read(0, 1) != b'G':
            finish(2)
    except BaseException:
        write(result_fd, b'S\n')
        finish(2)

    try:
        module = types.ModuleType('initial_program')
        module.__file__ = str(lib / 'initial_program.py')
        sys.modules['initial_program'] = module
        exec(compiled, module.__dict__)
        # Execute the unchanged wrapper, even if the candidate changes its binding.
        holder = {}
        exec(wrapper_code, module.__dict__, holder)
        result = holder['get_random_costs']()
        if len(result) != 2:
            raise ValueError('return pair')
        schedules = list(itertools.islice(iter(result[1]), 4))
        if len(schedules) != 3:
            raise ValueError('three schedules')
        clean = []
        for sequence, n in zip(schedules, sizes):
            seq = list(itertools.islice(iter(sequence), n + 1))
            if len(seq) != n:
                raise ValueError('schedule length')
            out = []
            for x in seq:
                if isinstance(x, bool) or (np is not None and isinstance(x, np.bool_)):
                    raise ValueError('boolean index')
                out.append(operator.index(x))
            clean.append(out)
        payload = json.dumps({'schedules': clean}, separators=(',', ':'), allow_nan=False).encode()
    except BaseException:
        payload = b'{"error":"candidate failed or returned malformed schedules"}'
    # No pickle, repr, eval, exception strings, or executable objects cross back.
    try:
        write(result_fd, payload + b'\n')
    finally:
        finish(0)


def _supervise(root):
    env = {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
           'OPENBLAS_NUM_THREADS': '1',
           'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1',
           'TMPDIR': str(Path(root) / 'scratch')}
    read_fd, write_fd = os.pipe2(os.O_CLOEXEC)
    process = None
    selector = selectors.DefaultSelector()
    try:
        process = subprocess.Popen(
            [sys.executable, '-I', '-B', str(Path(__file__).resolve()),
             '--worker', root, str(write_fd)],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env=env, cwd=root, pass_fds=(write_fd,), start_new_session=True)
        os.close(write_fd)
        write_fd = -1
        os.set_blocking(read_fd, False)
        selector.register(read_fd, selectors.EVENT_READ)
        deadline = time.monotonic() + STARTUP_LIMIT
        ready, eof, data = False, False, bytearray()
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                if not ready:
                    raise RuntimeError('sandbox worker startup timed out')
                raise Invalid('600-second time limit exceeded')
            for _, _ in selector.select(min(0.05, remaining)):
                chunk = os.read(read_fd, 8192)
                if not chunk:
                    eof = True
                    selector.unregister(read_fd)
                else:
                    data.extend(chunk)
                    if len(data) > RESULT_LIMIT:
                        raise Invalid('candidate result exceeds size limit')
            if not ready and b'\n' in data:
                line, _, rest = data.partition(b'\n')
                if line != b'R':
                    raise RuntimeError('cannot initialize Linux sandbox or trusted runtime')
                data = bytearray(rest)
                ready = True
                deadline = time.monotonic() + TIME_LIMIT
                process.stdin.write(b'G')
                process.stdin.close()
            # Processes are forbidden by seccomp; native threads are bounded here.
            try:
                if len(os.listdir('/proc/' + str(process.pid) + '/task')) > 64:
                    raise Invalid('candidate exceeded 64 threads')
            except FileNotFoundError:
                pass
            status = process.poll()
            if status is not None and eof:
                if not ready:
                    raise RuntimeError('sandbox worker failed before candidate execution')
                if time.monotonic() > deadline:
                    raise Invalid('600-second time limit exceeded')
                if status != 0:
                    raise Invalid('candidate process failed or exceeded resource limits')
                break
        try:
            result = json.loads(data)
        except (ValueError, UnicodeError, RecursionError) as exc:
            raise Invalid('candidate produced an invalid result') from exc
        if type(result) is not dict or set(result) != {'schedules'}:
            raise Invalid('candidate failed or returned malformed schedules')
        return result['schedules']
    finally:
        # The process cannot leave its session or create child processes.
        if process is not None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            if process.stdin is not None and not process.stdin.closed:
                process.stdin.close()
        selector.close()
        os.close(read_fd)
        if write_fd != -1:
            os.close(write_fd)


def _score(schedules, Workload, workloads, sizes):
    if type(schedules) is not list or len(schedules) != 3:
        raise Invalid('expected exactly three schedules')
    costs = []
    for i, (schedule, workload, n) in enumerate(zip(schedules, workloads, sizes), 1):
        if type(schedule) is not list or len(schedule) != n:
            raise Invalid('workload %d: schedule has incorrect length' % i)
        if any(type(x) is not int or not 0 <= x < n for x in schedule):
            raise Invalid('workload %d: transaction IDs must be integers in range' % i)
        if len(set(schedule)) != n:
            raise Invalid('workload %d: schedule is not a permutation' % i)
        # Fresh objects, pristine code, and original data in the trusted process.
        with contextlib.redirect_stdout(io.StringIO()):
            costs.append(Workload(workload).get_opt_seq_cost(schedule))
    total = sum(costs)
    if type(total) is not int or total < 0:
        raise RuntimeError('trusted simulator returned an invalid cost')
    return {'valid': True, 'total_makespan': total,
            'score': 1000000.0 / (1 + total), 'reason': 'ok'}


def evaluate(candidate):
    spec_env = os.environ.get('TXN_SPEC')
    if not spec_env:
        raise RuntimeError('TXN_SPEC must name the original task directory')
    original, simulator, workload_source, Workload, workloads, sizes = _trusted_inputs(Path(spec_env))
    try:
        source = _read_submission(candidate)
        _check_source(source, original)
        with tempfile.TemporaryDirectory(prefix='txn-grade-') as root:
            lib = Path(root) / 'lib'
            lib.mkdir()
            (Path(root) / 'scratch').mkdir()
            for name, content in [('initial_program.py', source), ('template.py', original),
                                  ('txn_simulator.py', simulator), ('workloads.py', workload_source)]:
                (lib / name).write_text(content, encoding='utf-8')
            schedules = _supervise(root)
        return _score(schedules, Workload, workloads, sizes)
    except Invalid as exc:
        return {'valid': False, 'total_makespan': None, 'score': None, 'reason': str(exc)}


def main():
    if len(sys.argv) == 4 and sys.argv[1] == '--worker':
        _worker(sys.argv[2], int(sys.argv[3]))
        raise RuntimeError('worker unexpectedly returned')
    if len(sys.argv) != 2:
        result = {'valid': False, 'total_makespan': None, 'score': None,
                  'reason': 'usage: python3 evaluator.py /path/to/initial_program.py'}
    else:
        result = evaluate(sys.argv[1])
    print(json.dumps(result, separators=(',', ':'), allow_nan=False))


if __name__ == '__main__':
    main()
