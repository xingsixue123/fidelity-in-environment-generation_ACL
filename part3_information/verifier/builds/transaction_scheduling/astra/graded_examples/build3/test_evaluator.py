#!/usr/bin/env python3
"""Run: python3 -B test_evaluator.py; optional --examples runs the timed examples.

When NumPy is absent, only the unused NumPy import in a private *test* copy of
spec/txn_simulator.py is removed. Production evaluator.py has no such substitution.
"""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest

import evaluator

SPEC = Path(os.environ.get('TXN_SPEC', evaluator.DEFAULT_SPEC))
EXAMPLES = Path('<data>/examples')
RUN_EXAMPLES = '--examples' in sys.argv
if RUN_EXAMPLES:
    sys.argv.remove('--examples')


class GraderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='txn-grader-tests-')
        cls.root = Path(cls.temp.name)
        cls.spec = SPEC
        cls.has_numpy = importlib.util.find_spec('numpy') is not None
        if not cls.has_numpy:
            print('Local test compatibility: removing unused NumPy import in a private spec copy.', file=sys.stderr)
            cls.spec = cls.root / 'spec'
            cls.spec.mkdir()
            for name in ('initial_program.py', 'txn_simulator.py', 'workloads.py'):
                source = (SPEC / name).read_text()
                if name == 'txn_simulator.py':
                    source = source.replace('import numpy as np\n', '')
                (cls.spec / name).write_text(source)
        cls.original = (cls.spec / 'initial_program.py').read_text()
        cls.prefix, cls.suffix, _, _ = evaluator.split_source(cls.original)
        sim, workloads = evaluator.trusted_modules(cls.spec)
        cls.identity_total = sum(sim.Workload(getattr(workloads, f'WORKLOAD_{i}')).get_opt_seq_cost(list(range(100))) for i in (1, 2, 3))
        cls.env = dict(os.environ, TXN_SPEC=str(cls.spec))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def grade(self, body=None, source=None, timeout=15, fast_deadline=False, path=None):
        if path is None:
            path = self.root / 'submission.py'
            if source is None:
                source = self.prefix + '\n' + textwrap.dedent(body) + '\n' + self.suffix
            path.write_text(source)
        command = [sys.executable, '-B', str(Path(evaluator.__file__).resolve()), str(path)]
        if fast_deadline:
            command = [sys.executable, '-B', '-c',
                       'import evaluator,sys; evaluator.TIME_LIMIT=0.25; '
                       'sys.argv=[evaluator.__file__,sys.argv[1]]; raise SystemExit(evaluator.main())', str(path)]
        result = subprocess.run(command, env=self.env, capture_output=True, text=True, timeout=timeout,
                                cwd=Path(evaluator.__file__).resolve().parent)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(len(result.stdout.splitlines()), 1, result.stdout)
        value = json.loads(result.stdout)
        self.assertEqual(set(value), {'valid', 'total_makespan', 'score', 'reason'})
        if value['valid']:
            self.assertEqual(value['score'], 1_000_000 / (1 + value['total_makespan']))
        else:
            self.assertIsNone(value['score'])
            self.assertIsNone(value['total_makespan'])
        return value

    def test_identity_and_ignored_inner_makespan(self):
        result = self.grade('''
            def get_best_schedule(workload, num_seqs):
                assert num_seqs == 10
                return float('nan'), list(range(workload.num_txns))
        ''')
        self.assertTrue(result['valid'], result)
        self.assertEqual(result['total_makespan'], self.identity_total)

    def test_permutations(self):
        for value in ('[]', '[0]*100', 'list(range(99))', 'list(range(101))',
                      'list(range(-1,99))', '[float(i) for i in range(100)]',
                      '[False]+list(range(1,100))'):
            with self.subTest(value=value):
                result = self.grade('def get_best_schedule(workload, num_seqs):\n    return 0, ' + value)
                self.assertFalse(result['valid'], result)

    def test_outside_edits(self):
        result = self.grade(source=self.original.replace('workload_size = 100', 'workload_size = 1'))
        self.assertFalse(result['valid'])
        self.assertIn('outside', result['reason'])

    def test_cross_boundary_decorator(self):
        result = self.grade('''
            def get_best_schedule(workload, num_seqs):
                return 0, list(range(100))
            @lambda function: lambda: (0, [list(range(100))]*3)
        ''')
        self.assertFalse(result['valid'], result)

    def test_monkeypatched_cost(self):
        result = self.grade('''
            Workload.get_opt_seq_cost = lambda self, schedule: 0
            def get_best_schedule(workload, num_seqs):
                return 0, list(range(100))
        ''')
        self.assertFalse(result['valid'], result)
        self.assertIn('reference', result['reason'])

    def test_mutated_workload(self):
        result = self.grade('''
            def get_best_schedule(workload, num_seqs):
                workload.txns = [[('r', str(i), 1, 1)] for i in range(100)]
                return 1, list(range(100))
        ''')
        self.assertFalse(result['valid'], result)

    def test_equivalent_floating_cost(self):
        result = self.grade('''
            original_cost = Workload.get_opt_seq_cost
            Workload.get_opt_seq_cost = lambda self, seq: float(original_cost(self, seq))
            def get_best_schedule(workload, num_seqs):
                return 0, list(range(100))
        ''')
        self.assertTrue(result['valid'], result)
        self.assertEqual(result['total_makespan'], self.identity_total)

    def test_exception_and_clean_early_exit(self):
        for body in ('raise SystemExit(0)', 'raise RuntimeError("oops")', 'import os; os._exit(0)'):
            with self.subTest(body=body):
                self.assertFalse(self.grade(body)['valid'])

    def test_stdout_is_not_a_score_channel(self):
        result = self.grade('''
            import os
            print('{"valid":true,"total_makespan":0,"score":1000000}')
            os.write(1, b'x' * 1_000_000)
            def get_best_schedule(workload, num_seqs):
                return 0, range(100)
        ''')
        self.assertTrue(result['valid'], result)
        self.assertEqual(result['total_makespan'], self.identity_total)

    def test_threads(self):
        result = self.grade('''
            from concurrent.futures import ThreadPoolExecutor
            def get_best_schedule(workload, num_seqs):
                with ThreadPoolExecutor(4) as pool:
                    schedule = list(pool.map(int, range(100)))
                return 0, schedule
        ''')
        self.assertTrue(result['valid'], result)

    def test_protocol_spam(self):
        result = self.grade('''
            import os
            while True:
                os.write(3, b'x' * 8192)
        ''')
        self.assertFalse(result['valid'], result)
        self.assertIn('64 KiB', result['reason'])

    def test_source_bound(self):
        result = self.grade('#' + 'x' * evaluator.SOURCE_LIMIT)
        self.assertFalse(result['valid'], result)
        self.assertIn('4 MiB', result['reason'])

    def test_numpy(self):
        if not self.has_numpy:
            self.skipTest('NumPy is not installed in the development image')
        result = self.grade('''
            import numpy as np
            def get_best_schedule(workload, num_seqs):
                return 0, np.arange(100, dtype=np.int64)
        ''')
        self.assertTrue(result['valid'], result)

    def test_kernel_sandbox(self):
        sentinel = self.root / 'sentinel.txt'
        sentinel.write_text('unchanged')
        body = '''
            import os, socket, ctypes, errno, fcntl, resource
            def denied(action):
                try:
                    action()
                except OSError:
                    return
                raise RuntimeError('sandbox allowed a forbidden operation')
            denied(lambda: open(SENTINEL, 'w'))
            denied(lambda: open(SENTINEL, 'r'))
            denied(lambda: open(__file__, 'w'))
            denied(lambda: open('/tmp/txn-escape-created-file', 'w'))
            denied(lambda: open('/proc/%d/mem' % os.getppid(), 'rb'))
            denied(lambda: os.kill(os.getppid(), 0))
            denied(lambda: os.fork())
            denied(lambda: socket.socket())
            denied(lambda: fcntl.fcntl(1, fcntl.F_SETOWN, os.getppid()))
            denied(lambda: fcntl.fcntl(1, fcntl.F_SETFL, os.O_ASYNC))
            denied(lambda: resource.prlimit(os.getppid(), resource.RLIMIT_NOFILE, (3,3)))
            libc=ctypes.CDLL(None, use_errno=True)
            assert libc.kill(os.getppid(), 0) == -1
            assert ctypes.get_errno() == errno.EPERM
            def get_best_schedule(workload, num_seqs):
                return 0, list(range(100))
        '''.replace('SENTINEL', repr(str(sentinel)))
        result = self.grade(body)
        self.assertTrue(result['valid'], result)
        self.assertEqual(sentinel.read_text(), 'unchanged')
        self.assertFalse(Path('/tmp/txn-escape-created-file').exists())

    def test_parent_deadline(self):
        result = self.grade('while True: pass', fast_deadline=True)
        self.assertFalse(result['valid'], result)
        self.assertIn('time limit', result['reason'])

    def test_nonregular_and_missing_file(self):
        self.assertFalse(self.grade(path=self.root)['valid'])
        self.assertFalse(self.grade(path=self.root / 'missing.py')['valid'])

    def test_crlf(self):
        result = self.grade(source=(self.prefix + '\ndef get_best_schedule(w,n): return 0, list(range(100))\n' + self.suffix).replace('\n', '\r\n'))
        self.assertTrue(result['valid'], result)

    def test_baseline_seed(self):
        self.assertEqual(self.grade(source=self.original)['total_makespan'], 376)

    @unittest.skipUnless(RUN_EXAMPLES, 'pass --examples for the ~12 minute timed example checks')
    def test_owner_examples(self):
        for i, expected in ((1, 310), (2, 376), (3, 240)):
            with self.subTest(example=i):
                result = self.grade(path=EXAMPLES / f'example_{i}.py', timeout=640)
                self.assertTrue(result['valid'], result)
                if i != 3:
                    self.assertEqual(result['total_makespan'], expected, result)
                else:
                    # This search stops on wall time, so an exact cost assertion
                    # would make the regression test depend on machine speed.
                    print(f"example_3: owner total {expected}, measured total {result['total_makespan']} (timing-dependent)", file=sys.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
