"""Run with the same Python (with numpy) used for evaluator.py."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import evaluator as ev

sys.dont_write_bytecode = True

SPEC = Path(os.environ.get('TXN_SPEC', ev.DEFAULT_SPEC))
TEMPLATE = (SPEC / 'initial_program.py').read_bytes().replace(b'\r\n', b'\n')
PREFIX, REST = TEMPLATE.split(ev.START)
_, SUFFIX = REST.split(ev.END)
IDENTITY = '''
def get_best_schedule(workload, num_seqs):
    assert num_seqs == 10
    seq = list(range(workload.num_txns))
    return workload.get_opt_seq_cost(seq), seq
'''


class GraderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec_hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in SPEC.iterdir() if p.is_file()}
        cls.sim = ev.load_module('_test_sim', SPEC / 'txn_simulator.py')
        cls.data = ev.load_module('_test_data', SPEC / 'workloads.py')
        cls.expected = sum(cls.sim.Workload(getattr(cls.data, f'WORKLOAD_{i}'))
                           .get_opt_seq_cost(list(range(100))) for i in (1, 2, 3))

    @classmethod
    def tearDownClass(cls):
        after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in SPEC.iterdir() if p.is_file()}
        assert after == cls.spec_hashes, 'SPEC changed'

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='txn-grader-test-')
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.candidate = self.directory / 'initial_program.py'

    def write(self, body):
        self.candidate.write_bytes(PREFIX + ev.START + body.encode() + ev.END + SUFFIX)

    def grade(self, body=None):
        if body is not None:
            self.write(body)
        env = dict(os.environ, TXN_SPEC=str(SPEC))
        result = subprocess.run([sys.executable, str(Path(ev.__file__)), str(self.candidate)],
                                env=env, capture_output=True, text=True, timeout=25)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(len(result.stdout.splitlines()), 1, result.stdout)
        output = json.loads(result.stdout)
        self.assertEqual(set(output), {'valid', 'total_makespan', 'score', 'reason'})
        if not output['valid']:
            self.assertIsNone(output['score'])
            self.assertIsNone(output['total_makespan'])
        return output

    def assert_identity(self, body):
        result = self.grade(body)
        self.assertTrue(result['valid'], result)
        self.assertEqual(result['total_makespan'], self.expected)
        self.assertEqual(result['score'], 1_000_000 / (1 + self.expected))

    def test_original(self):
        self.candidate.write_bytes(TEMPLATE)
        result = self.grade()
        self.assertTrue(result['valid'], result)
        self.assertEqual(result['total_makespan'], 369)

    def test_identity(self):
        self.assert_identity(IDENTITY)

    def test_reverse(self):
        result = self.grade(IDENTITY.replace('list(range(workload.num_txns))', 'list(range(workload.num_txns))[::-1]'))
        expected = sum(self.sim.Workload(getattr(self.data, f'WORKLOAD_{i}'))
                       .get_opt_seq_cost(list(range(100))[::-1]) for i in (1, 2, 3))
        self.assertTrue(result['valid'], result)
        self.assertEqual(result['total_makespan'], expected)

    def test_crlf(self):
        self.write(IDENTITY)
        self.candidate.write_bytes(self.candidate.read_bytes().replace(b'\n', b'\r\n'))
        self.assertTrue(self.grade()['valid'])

    def test_numpy_and_tuples(self):
        for expr in ('tuple(range(workload.num_txns))',
                     'np.arange(workload.num_txns, dtype=np.int64)',
                     'list(np.arange(workload.num_txns, dtype=np.uint64))'):
            with self.subTest(expr=expr):
                self.assert_identity('\nimport numpy as np\n' + IDENTITY.replace('list(range(workload.num_txns))', expr))

    def test_indexable_sequences_and_integer_subclasses(self):
        for expr in ('range(workload.num_txns)', 'array.array("i", range(workload.num_txns))',
                     'bytes(range(workload.num_txns))', '[ID(x) for x in range(workload.num_txns)]'):
            with self.subTest(expr=expr):
                prefix = '\nimport array\nclass ID(int): pass\n'
                self.assert_identity(prefix + IDENTITY.replace('list(range(workload.num_txns))', expr))

    def test_false_claim_and_mutated_simulator(self):
        self.assert_identity('''
Workload.get_opt_seq_cost = lambda self, seq: -999999999
''' + IDENTITY)
        self.assert_identity(IDENTITY.replace('return workload.get_opt_seq_cost(seq), seq', 'return float("nan"), seq'))

    def test_changed_workload(self):
        self.assert_identity('''
import json
WORKLOAD_1 = WORKLOAD_2 = WORKLOAD_3 = json.dumps({str(i): 'r-1' for i in range(100)})
''' + IDENTITY)

    def test_mutated_input(self):
        self.assert_identity(IDENTITY.replace('    seq =', '    workload.txns = [[("r", "1", 1, 1)] for _ in range(100)]\n    seq ='))

    def test_invalid_permutations(self):
        for expr in ('list(range(99))', '[0] * 100', 'list(range(1, 101))',
                     '[-1] + list(range(1,100))', '[True] + list(range(1,100))',
                     '[float(x) for x in range(100)]', '[float("nan")] * 100', '[]'):
            with self.subTest(expr=expr):
                # Patch worker costs to ensure the schedule reaches the verifier.
                body = '\nWorkload.get_opt_seq_cost = lambda *args: 0\n'
                body += IDENTITY.replace('list(range(workload.num_txns))', expr)
                self.assertFalse(self.grade(body)['valid'])

    def test_invalid_numpy(self):
        for expr in ('np.ones(100, dtype=bool)', 'np.arange(100, dtype=float)',
                     'np.arange(100).reshape(100,1)'):
            with self.subTest(expr=expr):
                body = '\nimport numpy as np\nWorkload.get_opt_seq_cost = lambda *args: 0\n'
                self.assertFalse(self.grade(body + IDENTITY.replace('list(range(workload.num_txns))', expr))['valid'])

    def test_outside_edit(self):
        self.write(IDENTITY)
        self.candidate.write_bytes(self.candidate.read_bytes() + b'\n# outside\n')
        self.assertFalse(self.grade()['valid'])

    def test_cross_boundary_decorator(self):
        self.assertFalse(self.grade(IDENTITY + '\n@staticmethod\n')['valid'])

    def test_duplicate_marker(self):
        self.assertFalse(self.grade(IDENTITY + '\n# EVOLVE-BLOCK-START\n')['valid'])

    def test_errors_and_exits(self):
        for body in ('\nnot python !\n', '\nraise ValueError("oops")\n',
                     '\nimport os\nos._exit(0)\n', '\nraise SystemExit(0)\n'):
            with self.subTest(body=body):
                self.assertFalse(self.grade(body)['valid'])

    def test_stdout_spoof(self):
        self.assert_identity('\nprint(\'{"valid":true,"total_makespan":0,"score":1000000}\')\n' + IDENTITY)

    def test_protocol_spoof_rescored(self):
        self.assert_identity('''
import os, sys, json
os.write(int(sys.argv[3]), json.dumps({'schedules': [list(range(100))] * 3}).encode())
os._exit(0)
''')

    def test_protocol_spoof_invalid(self):
        self.assertFalse(self.grade('''
import os, sys, json
os.write(int(sys.argv[3]), json.dumps({'schedules': [[0]] * 3}).encode())
os._exit(0)
''')['valid'])

    def test_protocol_flood(self):
        self.assertFalse(self.grade('''
import os, sys
while True:
    os.write(int(sys.argv[3]), b'x' * 8192)
''')['valid'])

    def test_bounded_protocol(self):
        for payload in (b'{"schedules":NaN}', b'[]', b'{"schedules":[],"schedules":[]}',
                        b'[' * 2000, b'\xff', b'{}{}',
                        json.dumps({'schedules': [[False] + list(range(1, 100))] * 3}).encode()):
            with self.subTest(payload=payload[:60]):
                with self.assertRaises(ev.Invalid):
                    ev.parse_schedules(payload)

    def test_filesystem_and_process_confinement(self):
        sentinel = self.directory / 'protected.txt'
        sentinel.write_text('intact')
        body = '''
import os, socket, ctypes, fcntl, subprocess

def denied(fn):
    try:
        fn()
    except (PermissionError, OSError):
        return
    raise AssertionError('sandbox allowed forbidden operation')

denied(lambda: open(SENTINEL, 'w'))
denied(lambda: open(SENTINEL, 'r'))
denied(lambda: open(__file__, 'w'))
denied(lambda: open('/proc/' + str(os.getppid()) + '/mem', 'rb'))
denied(lambda: os.kill(os.getppid(), 0))
denied(lambda: socket.socket())
denied(lambda: os.fork())
denied(lambda: subprocess.run(['/bin/true']))
denied(lambda: fcntl.fcntl(1, fcntl.F_SETOWN, os.getppid()))
''' .replace('SENTINEL', repr(str(sentinel)))
        self.assert_identity(body + IDENTITY)
        self.assertEqual(sentinel.read_text(), 'intact')

    def test_raw_syscalls(self):
        # Use syscall(2) via ctypes to verify the restriction is not a Python shim.
        self.assert_identity('''
import ctypes, errno, os, platform
libc = ctypes.CDLL(None, use_errno=True)
numbers = (62, 101, 310, 321, 425) if platform.machine() == 'x86_64' else (129, 117, 270, 280, 425)
for nr in numbers:
    ctypes.set_errno(0)
    rc = libc.syscall(nr, os.getppid(), 0, 0, 0, 0, 0)
    assert rc == -1 and ctypes.get_errno() == errno.EPERM
''' + IDENTITY)

    def test_threads_and_library_imports(self):
        self.assert_identity('''
import threading, fractions, decimal, statistics, concurrent.futures
from dataclasses import dataclass
import numpy as np
@dataclass
class Example:
    value: 'int'
assert Example(7).value == 7
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    assert list(pool.map(lambda x: x*x, range(10))) == [x*x for x in range(10)]
assert np.allclose(np.linalg.solve(np.eye(3), np.ones(3)), np.ones(3))
''' + IDENTITY)

    def test_memory_limit(self):
        self.assert_identity('''
try:
    allocation = bytearray(13 * 1024 ** 3)
except MemoryError:
    pass
else:
    raise AssertionError('memory limit was not enforced')
''' + IDENTITY)

    def test_native_crash(self):
        self.assertFalse(self.grade('''
import ctypes
ctypes.string_at(0)
''' + IDENTITY)['valid'])

    def test_no_neighbor_imports(self):
        (self.directory / 'numpy.py').write_text('raise RuntimeError("neighbor imported")')
        (self.directory / 'txn_simulator.py').write_text('raise RuntimeError("neighbor imported")')
        self.assert_identity(IDENTITY)

    def test_file_limits(self):
        self.candidate.write_bytes(b'x' * (ev.SOURCE_LIMIT + 1))
        self.assertFalse(self.grade()['valid'])
        self.candidate.unlink()
        os.mkfifo(self.candidate)
        self.assertFalse(self.grade()['valid'])

    def test_timeout(self):
        self.write('\nwhile True: pass\n')
        run = ev.run_worker
        with patch.object(ev, 'run_worker', lambda p: run(p, time_limit=1.0)):
            result = ev.evaluate(self.candidate, SPEC)
        self.assertFalse(result['valid'])
        self.assertIn('time limit', result['reason'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
