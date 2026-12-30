#!/usr/bin/env python3
"""Regression tests. Use TXN_SPEC=/original/spec python3 test_evaluator.py.

--allow-numpy-shim runs Python-only cases on development hosts without NumPy;
that shim is injected into a temporary TEST COPY, never into evaluator.py.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import struct
import sys
import tempfile
import textwrap
import unittest

OPTIONS = None
SPEC = None
ORIGINAL = None
GRADER = None
RUN_ROOT = None
EVALUATOR = None
SHIM = False


def candidate(body):
    start = ORIGINAL.index('# EVOLVE-BLOCK-START\n') + len('# EVOLVE-BLOCK-START\n')
    end = ORIGINAL.index('# EVOLVE-BLOCK-END\n')
    return ORIGINAL[:start] + '\n' + textwrap.dedent(body).strip() + '\n\n' + ORIGINAL[end:]


IDENTITY = '''
def get_best_schedule(workload, num_seqs):
    assert num_seqs == 10
    return None, list(range(workload.num_txns))
'''


class GraderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original, cls.snapshots, cls.workloads = EVALUATOR.load_spec(SPEC)
        cls.expected_total = sum(w.get_opt_seq_cost(list(range(w.num_txns))) for w in cls.workloads)
        cls.spec_bytes = {p.name: p.read_bytes() for p in Path(SPEC).iterdir() if p.is_file()}

    @classmethod
    def tearDownClass(cls):
        for name, content in cls.spec_bytes.items():
            assert (Path(SPEC) / name).read_bytes() == content, f'SPEC was changed: {name}'

    def grade(self, source, *, valid, grader=None):
        with tempfile.TemporaryDirectory(dir=RUN_ROOT) as folder:
            path = Path(folder) / 'initial_program.py'
            path.write_text(source)
            # Sibling modules must never shadow the trusted simulator.
            (Path(folder) / 'txn_simulator.py').write_text('raise RuntimeError("SHADOW IMPORT")')
            result = subprocess.run([sys.executable, str(grader or GRADER), str(path)],
                                    env={**os.environ, 'TXN_SPEC': str(SPEC)},
                                    capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, '')
        self.assertEqual(len(result.stdout.splitlines()), 1, result.stdout[:1000])
        value = json.loads(result.stdout)
        self.assertEqual(set(value), {'valid', 'total_makespan', 'score', 'reason'})
        self.assertIs(value['valid'], valid, value)
        if not valid:
            self.assertIsNone(value['total_makespan'])
            self.assertIsNone(value['score'])
        return value

    def test_identity_and_exact_score(self):
        result = self.grade(candidate(IDENTITY), valid=True)
        self.assertEqual(result['total_makespan'], self.expected_total)
        self.assertEqual(result['score'], 1_000_000 / (1 + self.expected_total))

    def test_original_and_seed_reproducibility(self):
        first = self.grade(ORIGINAL, valid=True)
        second = self.grade(ORIGINAL, valid=True)
        self.assertEqual(first, second)

    def test_incorrect_inner_cost_is_unused(self):
        self.grade(candidate(IDENTITY.replace('return None,', 'return float("nan"),')), valid=True)

    def test_tuple_and_range(self):
        for seq in ('tuple(range(workload.num_txns))', 'range(workload.num_txns)'):
            with self.subTest(seq=seq):
                self.grade(candidate(IDENTITY.replace('list(range(workload.num_txns))', seq)), valid=True)

    def test_numpy_indices(self):
        if SHIM:
            self.skipTest('real NumPy unavailable on this development host')
        self.grade(candidate('''
            import numpy as np
            def get_best_schedule(workload, num_seqs):
                return 0, np.arange(workload.num_txns, dtype=np.int64)
        '''), valid=True)

    def test_numpy_math_and_threads(self):
        if SHIM:
            self.skipTest('real NumPy unavailable on this development host')
        self.grade(candidate('''
            import numpy as np
            def get_best_schedule(workload, num_seqs):
                a = np.arange(256.0).reshape(16, 16)
                assert np.linalg.svd(a)[1][0] > 0
                return 0, list(range(workload.num_txns))
        '''), valid=True)

    def test_threads_and_stdlib_imports(self):
        self.grade(candidate('''
            import threading, concurrent.futures, heapq, itertools, statistics, fractions
            def get_best_schedule(workload, num_seqs):
                with concurrent.futures.ThreadPoolExecutor(2) as pool:
                    seq = list(pool.map(int, range(workload.num_txns)))
                return 0, seq
        '''), valid=True)

    def test_line_endings_and_bom(self):
        self.grade('\ufeff' + candidate(IDENTITY).replace('\n', '\r\n'), valid=True)
        self.grade(candidate('label = "left\u2028right"\n' + IDENTITY), valid=True)

    def test_outside_change(self):
        self.grade(candidate(IDENTITY).replace('workload_size = 100', 'workload_size = 99'), valid=False)

    def test_trailing_text(self):
        self.grade(candidate(IDENTITY) + '\n# extra text\n', valid=False)

    def test_syntax_error(self):
        self.grade(candidate('def get_best_schedule(:\n    pass'), valid=False)

    def test_boundary_decorator(self):
        self.grade(candidate(IDENTITY + '\n@lambda f: (lambda: (0, []))'), valid=False)

    def test_boundary_multiline_string(self):
        # A string that eats the wrapper is not equivalent frozen code.
        self.grade(candidate(IDENTITY + '\n"""'), valid=False)

    def test_duplicates_and_omissions(self):
        for seq in ('[0] * 100', 'list(range(99))', '[]', 'list(range(101))'):
            with self.subTest(seq=seq):
                self.grade(candidate(IDENTITY.replace('list(range(workload.num_txns))', seq)), valid=False)

    def test_noninteger_indices(self):
        for seq in ('[False] + list(range(1, 100))', '[float(i) for i in range(100)]',
                    '[str(i) for i in range(100)]', '[-1] + list(range(1, 100))'):
            with self.subTest(seq=seq):
                self.grade(candidate(IDENTITY.replace('list(range(workload.num_txns))', seq)), valid=False)

    def test_mutated_workload_cost(self):
        self.grade(candidate('''
            def get_best_schedule(workload, num_seqs):
                workload.get_opt_seq_cost = lambda seq: 0
                return 0, list(range(100))
        '''), valid=False)

    def test_mutated_workload_transactions(self):
        self.grade(candidate('''
            def get_best_schedule(workload, num_seqs):
                workload.txns = [[('r', str(i), 1, 1)] for i in range(100)]
                return 0, list(range(100))
        '''), valid=False)

    def test_mutated_class_and_input(self):
        for body in (
            'Workload.get_opt_seq_cost = lambda *args: 0\n' + IDENTITY,
            'WORKLOAD_1 = WORKLOAD_2 = WORKLOAD_3 = \'{"txn0":"r-1"}\'\n' + IDENTITY,
        ):
            self.grade(candidate(body), valid=False)

    def test_stdout_cannot_spoof_score(self):
        self.grade(candidate(textwrap.dedent('''
            print('{"valid":true,"total_makespan":0,"score":1000000,"reason":"ok"}')
            import os
            os.write(1, b'garbage' * 100000)
        ''') + IDENTITY), valid=True)

    def test_forged_pipe_results_are_checked(self):
        for wire in (
            json.dumps({'total': 0, 'schedules': [list(range(100))] * 3}).encode(),
            json.dumps({'total': 1, 'schedules': [[0] * 100] * 3}).encode(),
            b'x' * 20000,
        ):
            self.grade(candidate(f'''
                import os, sys
                os.write(int(sys.argv[3]), {wire!r})
                os._exit(0)
            '''), valid=False)

    def test_exception_and_early_exit(self):
        for code in ('raise RuntimeError("bad")', 'raise SystemExit(0)', 'import os; os._exit(0)'):
            self.grade(candidate(code), valid=False)

    def test_side_effects_and_native_syscalls_denied(self):
        sentinel = Path(RUN_ROOT) / 'must-not-change'
        sentinel.write_text('sentinel')
        self.grade(candidate(f'''
            import os, ctypes, socket, subprocess, fcntl, resource
            def denied(f):
                try:
                    f()
                except (OSError, ValueError):
                    return
                raise AssertionError('sandbox did not deny operation')
            denied(lambda: open({str(sentinel)!r}, 'w'))
            denied(lambda: open({str(sentinel)!r}, 'r'))
            denied(lambda: open('/proc/self/mem', 'rb'))
            denied(lambda: os.chmod('workloads.py', 0o600))
            denied(lambda: open('workloads.py', 'w'))
            denied(lambda: os.kill(os.getppid(), 0))
            denied(lambda: os.fork())
            denied(lambda: socket.socket())
            denied(lambda: subprocess.run(['/bin/true']))
            denied(lambda: fcntl.fcntl(1, fcntl.F_SETOWN, os.getppid()))
            denied(lambda: resource.setrlimit(resource.RLIMIT_AS, (1, 1)))
            denied(lambda: resource.prlimit(os.getppid(), resource.RLIMIT_AS))
            assert resource.getrlimit(resource.RLIMIT_AS)[1] > 0
            libc = ctypes.CDLL(None, use_errno=True)
            assert libc.kill(os.getppid(), 0) == -1
            assert libc.ptrace(16, os.getppid(), 0, 0) == -1
            def get_best_schedule(workload, num_seqs):
                return 0, list(range(100))
        '''), valid=True)
        self.assertEqual(sentinel.read_text(), 'sentinel')

    def test_timeout_including_module_initialization(self):
        fast = Path(RUN_ROOT) / 'fast_evaluator.py'
        fast.write_text(Path(GRADER).read_text().replace('TIME_LIMIT = 600.0', 'TIME_LIMIT = 0.5'))
        value = self.grade(candidate('while True: pass'), valid=False, grader=fast)
        self.assertIn('wall-clock', value['reason'])

    def test_oversized_source(self):
        self.grade(candidate('#' + 'x' * (1024 * 1024)), valid=False)

    def test_excessively_recursive_source(self):
        # A parser/compiler failure must only take down the sandboxed worker.
        self.grade(candidate('x = ' + '+ ' * 20000 + '1\n' + IDENTITY), valid=False)

    def test_wire_validation(self):
        schedules = [list(range(100)) for _ in range(3)]
        result = {'total': self.expected_total, 'schedules': schedules}
        valid = EVALUATOR.judge_result(json.dumps(result), self.workloads)
        self.assertTrue(valid['valid'])
        for total in (0, -1, True, float('inf'), float('nan'), '123'):
            with self.subTest(total=total):
                with self.assertRaises(EVALUATOR.Invalid):
                    EVALUATOR.judge_result(json.dumps({**result, 'total': total}), self.workloads)
        for raw in ('{}', 'null', '[]', 'NaN', '[[[',
                    '{"total":0,"total":1,"schedules":[]}', '[' * 1500 + ']' * 1500):
            with self.subTest(raw=raw[:40]):
                with self.assertRaises(EVALUATOR.Invalid):
                    EVALUATOR.judge_result(raw, self.workloads)
        for seq in ([False] + list(range(1, 100)), list(range(99)), [0] * 100,
                    [-1] + list(range(1, 100)), [float(i) for i in range(100)]):
            with self.assertRaises(EVALUATOR.Invalid):
                EVALUATOR.judge_result(json.dumps({'total': 0, 'schedules': [seq] * 3}), self.workloads)

    def test_seccomp_bpf_branches_for_both_architectures(self):
        # Execute the actual generated filter in a small classic-BPF interpreter.
        # These assertions cover argument branches even on the other CPU ISA.
        for machine, numbers in (
            ('x86_64', (56, 435, 302, 62, 234, 72, 0, 1,
                        [41, 57, 58, 59, 101, 160, 200, 297, 310, 311, 322, 424, 425])),
            ('aarch64', (220, 435, 261, 129, 131, 25, 63, 64,
                         [117, 130, 138, 164, 198, 221, 240, 270, 271, 281, 424, 425])),
        ):
            arch, program = EVALUATOR._seccomp_policy(machine, 12345)
            clone, clone3, prlimit, kill, tgkill, fcntl, read, write, forbidden = numbers

            def run(nr, args=(), architecture=arch):
                args = list(args) + [0] * (6 - len(args))
                packet = struct.pack('<IIQ6Q', nr, architecture, 0, *args)
                pc, accumulator = 0, 0
                for _ in range(2000):
                    code, yes, no, value = program[pc]
                    pc += 1
                    if code == 0x20:
                        accumulator = struct.unpack_from('<I', packet, value)[0]
                    elif code == 0x15:
                        pc += yes if accumulator == value else no
                    elif code == 0x54:
                        accumulator &= value
                    elif code == 0x06:
                        return value
                    else:
                        self.fail('unexpected BPF opcode')
                self.fail('nonterminating BPF program')

            allow = 0x7fff0000
            deny = 0x50001
            with self.subTest(machine=machine):
                self.assertEqual(run(read), allow)
                self.assertEqual(run(write), allow)
                self.assertEqual(run(read, architecture=0), 0x80000000)
                for nr in forbidden + [0x40000000, 999999]:
                    self.assertEqual(run(nr), deny, nr)
                for flags in (0, 17, 0x100, 0x10000, 0x10900 | 17, 0x10900 | 0x20000000):
                    self.assertEqual(run(clone, (flags,)), deny, flags)
                self.assertEqual(run(clone, (0x3d0f00,)), allow)
                self.assertEqual(run(clone3), 0x50026)
                self.assertEqual(run(prlimit, (0, 9, 0)), allow)
                for pid, pointer in ((1, 0), (12345, 0), (0, 1), (0, 2**32), (12346, 1)):
                    self.assertEqual(run(prlimit, (pid, 9, pointer)), deny)
                for nr in (kill, tgkill):
                    self.assertEqual(run(nr, (12345,)), allow)
                    for pid in (0, 12346, 2**32 - 1):
                        self.assertEqual(run(nr, (pid,)), deny)
                for cmd in (0, 1, 2, 3, 4, 1030, 1032):
                    self.assertEqual(run(fcntl, (1, cmd)), allow)
                for cmd in (6, 8, 10, 15, 16, 1024, 1026, 1031):
                    self.assertEqual(run(fcntl, (1, cmd)), deny)


def main():
    global OPTIONS, SPEC, ORIGINAL, GRADER, RUN_ROOT, EVALUATOR, SHIM
    parser = argparse.ArgumentParser()
    parser.add_argument('--allow-numpy-shim', action='store_true')
    OPTIONS = parser.parse_args()
    SPEC = os.environ.get('TXN_SPEC')
    if not SPEC:
        parser.error('set TXN_SPEC to the original public task directory')
    ORIGINAL = (Path(SPEC) / 'initial_program.py').read_text()
    source = Path(__file__).with_name('evaluator.py').read_text()
    with tempfile.TemporaryDirectory(prefix='txn-grader-tests-') as root:
        RUN_ROOT = root
        try:
            import numpy
        except ImportError:
            if not OPTIONS.allow_numpy_shim:
                parser.error('NumPy is unavailable; --allow-numpy-shim permits Python-only tests')
            SHIM = True
            print('TEST-ONLY NumPy shim: numerical NumPy cases will be skipped.', file=sys.stderr)
            shim = Path(root) / 'shim'
            shim.mkdir()
            (shim / 'numpy.py').write_text('''
import random
class ndarray: pass
class integer: pass
class floating: pass
class bool_: pass
''')
            source = source.replace('import types\n', f'import types\nsys.path.insert(0, {str(shim)!r})\n')
        GRADER = Path(root) / 'evaluator.py'
        GRADER.write_text(source)
        spec = importlib.util.spec_from_file_location('_grader_under_test', GRADER)
        EVALUATOR = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(EVALUATOR)
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(GraderTests)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        return not result.wasSuccessful()


if __name__ == '__main__':
    sys.exit(main())
