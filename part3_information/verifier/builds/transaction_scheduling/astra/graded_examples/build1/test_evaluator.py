#!/usr/bin/env python3
"""Run with TXN_SPEC=/path/to/spec python3 -m unittest -v test_evaluator.

The optional slow test also runs all owner examples: set TXN_EXAMPLES to their
provided directory. No test edits the spec or imports a candidate in the parent.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

import evaluator as e


class GraderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = Path(os.environ['TXN_SPEC'])
        cls.original, _, _, cls.Workload, cls.workloads, cls.sizes = e._trusted_inputs(cls.spec)
        cls.prefix, _, cls.suffix = e._parts(cls.original)
        cls.identity = e._score([list(range(n)) for n in cls.sizes],
                               cls.Workload, cls.workloads, cls.sizes)

    def grade(self, body, source=None, timeout=None):
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / 'initial_program.py'
            candidate.write_text(source if source is not None else
                                 self.prefix + '\n' + textwrap.dedent(body) + '\n' + self.suffix)
            if timeout is None:
                return e.evaluate(candidate)
            with mock.patch.object(e, 'TIME_LIMIT', timeout):
                return e.evaluate(candidate)

    def test_baseline_seed_and_formula(self):
        result = e.evaluate(self.spec / 'initial_program.py')
        self.assertEqual(result['total_makespan'], 369)
        self.assertEqual(result['score'], 1000000 / 370)

    def test_normal_and_false_costs(self):
        for claimed in ('0', '-100', "float('nan')", 'None'):
            with self.subTest(claimed=claimed):
                result = self.grade('def get_best_schedule(w, n):\n'
                                    '    return ' + claimed + ', list(range(w.num_txns))\n')
                self.assertEqual(result, self.identity)

    def test_mutated_simulator_is_not_authoritative(self):
        result = self.grade('''
            def get_best_schedule(w, n):
                size = w.num_txns
                w.txns.clear()
                w.num_txns = 0
                w.get_opt_seq_cost = lambda _: -1000000
                return 0, list(range(size))
        ''')
        self.assertEqual(result, self.identity)

    def test_class_monkeypatch_is_not_authoritative(self):
        result = self.grade('''
            Workload.get_opt_seq_cost = lambda *args: -1
            def get_best_schedule(w, n):
                return -1, list(range(w.num_txns))
        ''')
        self.assertEqual(result, self.identity)

    def test_bad_sequences(self):
        for seq in ('[]', '[0] * 100', 'list(range(99))', 'list(range(101))',
                    '[-1] + list(range(1, 100))', '[100] + list(range(1, 100))',
                    '[False] + list(range(1, 100))', '[0.0] + list(range(1, 100))',
                    "['0'] + list(range(1, 100))", 'None'):
            with self.subTest(seq=seq):
                result = self.grade('def get_best_schedule(w, n):\n    return 0, ' + seq + '\n')
                self.assertFalse(result['valid'])
                self.assertIsNone(result['score'])
                self.assertIsNone(result['total_makespan'])

    def test_tuple_and_range(self):
        for seq in ('tuple(range(w.num_txns))', 'range(w.num_txns)'):
            self.assertEqual(self.grade('def get_best_schedule(w, n):\n    return 0, ' + seq),
                             self.identity)

    def test_object_with_different_index_and_iteration_is_rescored(self):
        result = self.grade('''
            class Strange(list):
                def __iter__(self):
                    return iter(range(100))
            def get_best_schedule(w, n):
                return 0, Strange(list(reversed(range(100))))
        ''')
        self.assertEqual(result, self.identity)

    def test_wrapper_binding_replacement(self):
        result = self.grade('''
            def get_best_schedule(w, n):
                globals()['get_random_costs'] = lambda: (-1, [])
                return 0, list(range(w.num_txns))
        ''')
        self.assertEqual(result, self.identity)

    def test_outside_edits(self):
        for source in (self.original + '\n# comment\n',
                       self.original.replace('workload_size = 100', 'workload_size = 0'),
                       self.original.replace('import random', 'import random\nprint(42)', 1),
                       self.original.replace('# EVOLVE-BLOCK-END', '# end')):
            self.assertFalse(self.grade('', source=source)['valid'])

    def test_syntax_and_markers(self):
        for body in ('this is ( invalid', 'return 1', '# EVOLVE-BLOCK-START\n',
                     '"""\n# EVOLVE-BLOCK-END\n"""\n'):
            self.assertFalse(self.grade(body)['valid'])

    def test_crlf(self):
        source = (self.prefix + '\ndef get_best_schedule(w, n):\n'
                  '    return 0, list(range(w.num_txns))\n\n' + self.suffix)
        self.assertEqual(self.grade('', source=source.replace('\n', '\r\n')), self.identity)

    def test_exception_hard_exit_and_import_error(self):
        for body in ('raise RuntimeError("fail")', 'import os; os._exit(0)',
                     'import unavailable_module_xyz', 'raise SystemExit(0)'):
            self.assertFalse(self.grade(body)['valid'])

    def test_timeout_in_import_and_function(self):
        for body in ('while True: pass',
                     'def get_best_schedule(w, n):\n    while True: pass',
                     'import time\ntime.sleep(2)'):
            result = self.grade(body, timeout=0.15)
            self.assertFalse(result['valid'])
            self.assertIn('time limit', result['reason'])

    def test_budget_is_shared_across_workloads(self):
        result = self.grade('''
            import time
            def get_best_schedule(w, n):
                time.sleep(0.08)
                return 0, list(range(w.num_txns))
        ''', timeout=0.2)
        self.assertFalse(result['valid'])
        self.assertIn('time limit', result['reason'])

    def test_no_stdout_forgery(self):
        result = self.grade('''
            import os
            os.write(1, b'{"valid":true,"score":1000000}\\n' * 100000)
            os.write(2, b'x' * 1000000)
            def get_best_schedule(w, n):
                return 0, list(range(w.num_txns))
        ''')
        self.assertEqual(result, self.identity)

    def test_wire_result_is_untrusted(self):
        forge = '''
            import os, sys
            f = sys._getframe()
            while f and f.f_code.co_name != '_worker':
                f = f.f_back
            os.write(f.f_locals['result_fd'], PAYLOAD)
            os._exit(0)
        '''
        payload = json.dumps({'schedules': [list(range(n)) for n in self.sizes]}).encode()
        self.assertEqual(self.grade(forge.replace('PAYLOAD', repr(payload))), self.identity)
        for payload in (b'{"score":1000000}', b'{"schedules":[[],[],[]]}', b'[' * 10000,
                        b'x' * (e.RESULT_LIMIT + 1)):
            self.assertFalse(self.grade(forge.replace('PAYLOAD', repr(payload)))['valid'])

    def test_host_isolation(self):
        with tempfile.TemporaryDirectory() as directory:
            sentinel = Path(directory) / 'sentinel'
            sentinel.write_text('untouched')
            body = '''
                import os, ctypes, fcntl, socket, errno
                libc = ctypes.CDLL(None, use_errno=True)
                p = SENTINEL
                checks = [lambda: open(p).read(), lambda: open(p, 'w'),
                          lambda: os.chmod(p, 0o777), lambda: os.unlink(p),
                          lambda: open('/proc/self/mem', 'rb'),
                          lambda: os.kill(os.getppid(), 0), lambda: os.fork(),
                          lambda: socket.socket(), lambda: open('disk-file', 'w'),
                          lambda: fcntl.fcntl(1, fcntl.F_SETOWN, os.getppid())]
                for call in checks:
                    try:
                        call()
                    except OSError:
                        pass
                    else:
                        raise RuntimeError('operation escaped sandbox')
                # Raw native syscalls are restricted too, not just Python APIs.
                if os.uname().machine == 'x86_64':
                    for nr, args in [(62, (os.getppid(), 0)), (101, (0, 0, 0, 0)),
                                     (425, (1, 0)), (319, (b'mem', 0)),
                                     (302, (os.getppid(), 0, 0, 0))]:
                        if libc.syscall(nr, *args) != -1 or ctypes.get_errno() != errno.EPERM:
                            raise RuntimeError('native syscall escaped sandbox')
                def get_best_schedule(w, n):
                    return 0, list(range(w.num_txns))
            '''.replace('SENTINEL', repr(str(sentinel)))
            self.assertEqual(self.grade(body), self.identity)
            self.assertEqual(sentinel.read_text(), 'untouched')
            self.assertEqual(sentinel.stat().st_mode & 0o777, 0o644)

    def test_native_threads(self):
        result = self.grade('''
            import concurrent.futures
            def get_best_schedule(w, n):
                with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                    seq = list(pool.map(int, range(w.num_txns)))
                return 0, seq
        ''')
        self.assertEqual(result, self.identity)

    def test_memory_limit(self):
        result = self.grade('def get_best_schedule(w, n):\n    x = bytearray(9 * 1024**3)\n')
        self.assertFalse(result['valid'])

    def test_other_files_not_imported(self):
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / 'initial_program.py'
            candidate.write_text(self.prefix + '\nimport candidate_sidecar\n' + self.suffix)
            (Path(directory) / 'candidate_sidecar.py').write_text('raise SystemExit(99)')
            self.assertFalse(e.evaluate(candidate)['valid'])

    def test_numpy_if_available(self):
        try:
            import numpy
        except ImportError:
            self.skipTest('local interpreter lacks NumPy; grading environment provides it')
        result = self.grade('''
            import numpy as np
            def get_best_schedule(w, n):
                assert np.linalg.norm(np.eye(10)) > 0
                return 0, np.arange(w.num_txns, dtype=np.int64)
        ''')
        self.assertEqual(result, self.identity)

    def test_cli_one_json_line_and_exit_zero(self):
        for candidate in (self.spec / 'initial_program.py', '/nonexistent/submission.py'):
            result = subprocess.run([sys.executable, 'evaluator.py', str(candidate)],
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(result.stdout.splitlines()), 1)
            parsed = json.loads(result.stdout)
            self.assertEqual(set(parsed), {'valid', 'total_makespan', 'score', 'reason'})

    @unittest.skipUnless(os.environ.get('TXN_EXAMPLES'), 'optional 450+ second example run')
    def test_owner_examples(self):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(e.evaluate, [Path(os.environ['TXN_EXAMPLES']) /
                                                ('example_%d.py' % i) for i in (1, 2, 3)]))
        for i, result in enumerate(results, 1):
            with self.subTest(example=i):
                self.assertTrue(result['valid'], result)
                self.assertEqual(result['score'], 1000000 / (1 + result['total_makespan']))


if __name__ == '__main__':
    unittest.main()
