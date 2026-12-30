#!/usr/bin/env python3
"""Grade a transaction-scheduling submission.  Prints one JSON object."""

import importlib.util
import contextlib
import ctypes
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import types


DEFAULT_SPEC = Path('<data>/spec')
SPEC = Path(os.environ.get('TXN_SPEC', DEFAULT_SPEC))
START = '# EVOLVE-BLOCK-START'
END = '# EVOLVE-BLOCK-END'
TIME_LIMIT = 600
MAX_SOURCE_BYTES = 2_000_000


def result(valid=False, total=None, reason='invalid'):
    return {
        'valid': valid,
        'total_makespan': total if valid else None,
        'score': 1_000_000 / (1 + total) if valid else None,
        'reason': reason,
    }


def sections(source):
    lines = source.splitlines(keepends=True)
    start = [i for i, line in enumerate(lines) if line.rstrip('\r\n') == START]
    end = [i for i, line in enumerate(lines) if line.rstrip('\r\n') == END]
    if len(start) != 1 or len(end) != 1 or start[0] >= end[0]:
        raise ValueError('missing or repeated evolve markers')
    return ''.join(lines[:start[0] + 1]), ''.join(lines[start[0] + 1:end[0]]), ''.join(lines[end[0]:])


def validate_source(candidate):
    if candidate.stat().st_size > MAX_SOURCE_BYTES:
        raise ValueError('candidate file is too large')
    original = (SPEC / 'initial_program.py').read_text(encoding='utf-8')
    submitted = candidate.read_text(encoding='utf-8')
    a, _, c = sections(original)
    x, block, z = sections(submitted)
    if a != x or c != z:
        raise ValueError('code outside evolve block was changed')
    if not block.strip():
        raise ValueError('empty evolve block')
    return submitted


WORKER = r'''
import importlib.util
import json
import operator
import random
import sys
import types

sys.path.insert(0, '/work')
sys.path.insert(0, '/spec')
if importlib.util.find_spec('numpy') is None:
    sys.modules['numpy'] = types.ModuleType('numpy')  # unused simulator import
from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

def save(obj):
    with open('/out/result.json', 'w', encoding='utf-8') as f:
        json.dump(obj, f, separators=(',', ':'))

try:
    random.seed(2778)
    if hasattr(sys.modules['numpy'], 'random'):
        sys.modules['numpy'].random.seed(2778)
    candidate_spec = importlib.util.spec_from_file_location('initial_program', '/work/initial_program.py')
    candidate = importlib.util.module_from_spec(candidate_spec)
    sys.modules['initial_program'] = candidate
    candidate_spec.loader.exec_module(candidate)
    fn = getattr(candidate, 'get_best_schedule', None)
    if not callable(fn):
        raise ValueError('get_best_schedule is missing')
    schedules = []
    for data in (WORKLOAD_1, WORKLOAD_2, WORKLOAD_3):
        workload = Workload(data)
        _, schedule = fn(workload, 10)
        workload.get_opt_seq_cost(schedule)  # unchanged caller's cost check
        if len(schedule) != workload.num_txns:
            raise ValueError('schedule has wrong length')
        items = [schedule[i] for i in range(workload.num_txns)]
        if any(isinstance(item, bool) for item in items):
            raise ValueError('boolean transaction index')
        schedules.append([operator.index(item) for item in items])
    save({'ok': True, 'schedules': schedules})
except BaseException as exc:
    save({'ok': False, 'reason': type(exc).__name__ + ': ' + str(exc)[:160]})
'''


def limits():
    def cap(kind, desired):
        soft, hard = resource.getrlimit(kind)
        new_soft = min(soft, desired) if soft != resource.RLIM_INFINITY else desired
        new_hard = min(hard, desired) if hard != resource.RLIM_INFINITY else desired
        resource.setrlimit(kind, (new_soft, new_hard))
    cap(resource.RLIMIT_AS, 12 * 1024**3)
    cap(resource.RLIMIT_CPU, TIME_LIMIT + 5)
    cap(resource.RLIMIT_FSIZE, 16 * 1024**2)
    cap(resource.RLIMIT_NOFILE, 128)
    cap(resource.RLIMIT_NPROC, 256)
    os.setsid()


def landlock_writes_to(directory):
    """Best-effort Linux fallback: confine child filesystem writes to directory."""
    if os.uname().machine not in ('x86_64', 'aarch64'):
        return
    libc = ctypes.CDLL(None, use_errno=True)
    version = libc.syscall(444, 0, 0, 1)
    if version < 1:
        return
    write_file = 1 << 1
    rights = write_file | sum(1 << bit for bit in range(4, 13))
    if version >= 2:
        rights |= 1 << 13  # REFER
    if version >= 3:
        rights |= 1 << 14  # TRUNCATE

    class Ruleset(ctypes.Structure):
        _fields_ = [('handled_access_fs', ctypes.c_uint64)]

    class PathRule(ctypes.Structure):
        _fields_ = [('allowed_access', ctypes.c_uint64), ('parent_fd', ctypes.c_int32)]

    ruleset = Ruleset(rights)
    ruleset_fd = libc.syscall(444, ctypes.byref(ruleset), ctypes.sizeof(ruleset), 0)
    if ruleset_fd < 0:
        return
    try:
        for path, allowed in ((str(directory), rights), ('/dev/null', write_file)):
            path_fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                rule = PathRule(allowed, path_fd)
                if libc.syscall(445, ruleset_fd, 1, ctypes.byref(rule), 0) < 0:
                    return
            finally:
                os.close(path_fd)
        if libc.prctl(38, 1, 0, 0, 0) < 0:  # PR_SET_NO_NEW_PRIVS
            return
        libc.syscall(446, ruleset_fd, 0)  # landlock_restrict_self
    finally:
        os.close(ruleset_fd)


def child_command(tmp):
    bwrap = shutil.which('bwrap')
    if bwrap:
        probe = [bwrap, '--unshare-all', '--ro-bind', '/usr', '/usr',
                 '--ro-bind', '/bin', '/bin', '--ro-bind', '/lib', '/lib',
                 '--ro-bind', '/lib64', '/lib64', '--', sys.executable, '-c', 'pass']
        try:
            if subprocess.run(probe, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=5).returncode != 0:
                bwrap = None
        except (OSError, subprocess.TimeoutExpired):
            bwrap = None
    if not bwrap:
        return [sys.executable, '-I', str(tmp / 'worker.py')], False
    cmd = [bwrap, '--die-with-parent', '--unshare-all',
           '--ro-bind', '/usr', '/usr',
           '--ro-bind', '/bin', '/bin',
           '--ro-bind', '/lib', '/lib',
           '--ro-bind', '/lib64', '/lib64',
           '--proc', '/proc', '--dev', '/dev',
           '--tmpfs', '/tmp', '--tmpfs', '/dev/shm',
           '--dir', '/work', '--dir', '/spec', '--dir', '/out',
           '--ro-bind', str(tmp / 'worker.py'), '/work/worker.py',
           '--ro-bind', str(tmp / 'initial_program.py'), '/work/initial_program.py',
           '--ro-bind', str(tmp / 'txn_simulator.py'), '/spec/txn_simulator.py',
           '--ro-bind', str(tmp / 'workloads.py'), '/spec/workloads.py',
           '--bind', str(tmp / 'out/result.json'), '/out/result.json',
           '--chdir', '/work', '--', sys.executable, '-I', '/work/worker.py']
    return cmd, True


def execute(source):
    with tempfile.TemporaryDirectory(prefix='txn-grade-') as td:
        tmp = Path(td)
        (tmp / 'out').mkdir()
        (tmp / 'out/result.json').touch()
        (tmp / 'initial_program.py').write_text(source, encoding='utf-8')
        (tmp / 'worker.py').write_text(WORKER, encoding='utf-8')
        for name in ('txn_simulator.py', 'workloads.py'):
            shutil.copyfile(SPEC / name, tmp / name)
        command, sandboxed = child_command(tmp)
        if not sandboxed:
            # The same worker also runs without bwrap on systems lacking it.
            worker = (tmp / 'worker.py').read_text(encoding='utf-8')
            worker = (worker.replace("'/spec'", repr(str(tmp)))
                            .replace("'/work'", repr(str(tmp)))
                            .replace("'/work/initial_program.py'", repr(str(tmp / 'initial_program.py')))
                            .replace("'/out/result.json'", repr(str(tmp / 'out/result.json'))))
            (tmp / 'worker.py').write_text(worker, encoding='utf-8')
        env = {'PATH': '/usr/bin:/bin', 'PYTHONHASHSEED': '0',
               'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1',
               'MKL_NUM_THREADS': '1', 'HOME': '/tmp'}
        def child_setup():
            limits()
            if not sandboxed:
                landlock_writes_to(tmp)

        proc = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                env=env, cwd=tmp, preexec_fn=child_setup)
        try:
            proc.wait(timeout=TIME_LIMIT)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            raise ValueError('600-second time limit exceeded')
        output = tmp / 'out/result.json'
        if not output.exists():
            raise ValueError('candidate process failed before returning schedules')
        if output.stat().st_size > 64_000:
            raise ValueError('candidate result is too large')
        try:
            payload = json.loads(output.read_text(encoding='utf-8'))
        except (ValueError, UnicodeError, RecursionError):
            raise ValueError('candidate result is malformed')
        if not isinstance(payload, dict) or payload.get('ok') is not True:
            msg = payload.get('reason', 'candidate execution failed') if isinstance(payload, dict) else 'candidate execution failed'
            raise ValueError(str(msg)[:180])
        return payload.get('schedules')


def load_trusted():
    if importlib.util.find_spec('numpy') is None:
        sys.modules['numpy'] = types.ModuleType('numpy')
    module_spec = importlib.util.spec_from_file_location('_trusted_txn_simulator', SPEC / 'txn_simulator.py')
    simulator = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(simulator)
    workloads_spec = importlib.util.spec_from_file_location('_trusted_workloads', SPEC / 'workloads.py')
    workloads = importlib.util.module_from_spec(workloads_spec)
    workloads_spec.loader.exec_module(workloads)
    return simulator.Workload, (workloads.WORKLOAD_1, workloads.WORKLOAD_2, workloads.WORKLOAD_3)


def score_schedules(schedules, trusted):
    if not isinstance(schedules, list) or len(schedules) != 3:
        raise ValueError('expected three schedules')
    workload_class, data_set = trusted
    total = 0
    for number, (schedule, data) in enumerate(zip(schedules, data_set), 1):
        workload = workload_class(data)
        n = workload.num_txns
        if (not isinstance(schedule, list) or len(schedule) != n or
                any(type(index) is not int for index in schedule) or
                set(schedule) != set(range(n))):
            raise ValueError(f'workload {number}: schedule is not a permutation of 0..{n-1}')
        total += workload.get_opt_seq_cost(schedule)
    return total


def main():
    if len(sys.argv) != 2:
        raise ValueError('usage: python3 evaluator.py /path/to/initial_program.py')
    source = validate_source(Path(sys.argv[1]))
    trusted = load_trusted()
    return result(True, score_schedules(execute(source), trusted), 'ok')


if __name__ == '__main__':
    try:
        with open(os.devnull, 'w') as sink, contextlib.redirect_stdout(sink):
            answer = main()
    except (ValueError, OSError, UnicodeError, SyntaxError, TypeError, KeyError, IndexError) as exc:
        answer = result(reason=str(exc)[:200])
    print(json.dumps(answer, separators=(',', ':'), allow_nan=False))
