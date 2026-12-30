"""Run with TXN_SPEC=/path/to/spec python3 -m unittest -v test_evaluator.

If NumPy is unavailable, these tests use a temporary, explicitly test-only numpy
stub (the simulator never calls numpy). Real numpy-specific tests are skipped.
The evaluator itself has no dependency substitution or insecure execution mode.
"""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import evaluator as ev

SPEC = Path(os.environ.get('TXN_SPEC', '<data>/spec'))
TEMPLATE = (SPEC / 'initial_program.py').read_bytes()
SIMULATOR = (SPEC / 'txn_simulator.py').read_bytes()
WORKLOADS = ev.load_workloads((SPEC / 'workloads.py').read_bytes())
PREFIX, SUFFIX = ev.protected_parts(TEMPLATE)
HAVE_NUMPY = importlib.util.find_spec('numpy') is not None
STUB = '''class integer(int): pass
class bool_: pass
class _Random:
    def seed(self, seed): pass
random = _Random()
'''


def candidate(body):
    return PREFIX + b'\n' + body.encode() + b'\n' + SUFFIX


class UnitTests(unittest.TestCase):
    def test_byte_boundaries(self):
        ev.check_source(TEMPLATE, TEMPLATE)
        ev.check_source(candidate('# EVOLVE-BLOCK-END\ndef get_best_schedule(w, n): return 0, range(100)'), TEMPLATE)
        for altered in (b' ' + TEMPLATE, TEMPLATE + b'\n', TEMPLATE.replace(b'print(cost1', b'print(cost2')):
            with self.assertRaises(ev.Invalid):
                ev.check_source(altered, TEMPLATE)

    def test_wire_indices(self):
        valid = [list(range(100)) for _ in range(3)]
        ev.validate_schedules(valid)
        for value in (True, 0.0, -1, 100, 'txn0', None, 1):
            bad = [row[:] for row in valid]
            bad[0][0] = value
            with self.assertRaises(ev.Invalid):
                ev.validate_schedules(bad)
        for bad in ([], valid[:2], [[], valid[1], valid[2]], {'schedules': valid}):
            with self.assertRaises(ev.Invalid):
                ev.validate_schedules(bad)

    def test_relabel_is_isomorphic(self):
        # Use the actual simulator bytes; only its unused numpy import is stubbed
        # on development machines where numpy is absent.
        if HAVE_NUMPY:
            cls = ev.original_cost_function(SIMULATOR)
        else:
            import types
            with mock.patch.dict(sys.modules, {'numpy': types.ModuleType('numpy')}):
                cls = ev.original_cost_function(SIMULATOR)
        renamed, maps = ev.relabel_workloads(WORKLOADS, random.Random(222))
        for i in range(3):
            self.assertEqual(list(json.loads(renamed[i])), [f'txn{j}' for j in range(100)])
            self.assertNotEqual(maps[i], list(range(100)))
            for trial in range(4):
                order = list(range(100))
                random.Random(trial).shuffle(order)
                with contextlib.redirect_stdout(io.StringIO()):
                    before = cls(WORKLOADS[i]).get_opt_seq_cost([maps[i][j] for j in order])
                    after = cls(renamed[i]).get_opt_seq_cost(order)
                self.assertEqual(before, after)

    def test_aggregation_and_threshold(self):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / 'initial_program.py'
            path.write_bytes(TEMPLATE)
            env = {'TXN_SPEC': str(SPEC)}
            for costs, valid in (([[100, 100, 100], [101, 101, 101], [110, 110, 110], [121, 121, 121]], True),
                                 ([[100, 100, 100], [101, 101, 101], [110, 110, 110], [121, 121, 122]], False)):
                with mock.patch.dict(os.environ, env), mock.patch.object(ev, 'runtime_paths', return_value=([], [])), \
                     mock.patch.object(ev, 'original_cost_function'), \
                     mock.patch.object(ev, 'reserve_core', return_value=contextlib.nullcontext(0)), \
                     mock.patch.object(ev, 'run_candidate', return_value=([list(range(100))] * 3, 0.1, {})), \
                     mock.patch.object(ev, 'recompute', side_effect=costs):
                    result = ev.evaluate(path)
                self.assertEqual(result['valid'], valid)
                self.assertEqual(result['details']['best_total_makespan'], 300)
                self.assertEqual(result['details']['mean_total_makespan'], 311)
                if valid:
                    self.assertEqual(result['total_makespan'], 330)
                    self.assertEqual(result['score'], 1_000_000 / 331)
                    self.assertEqual(result['details']['relabeled_to_official_ratio'], 1.1)
                else:
                    self.assertIsNone(result['score'])

    def test_any_run_failure_invalidates(self):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / 'initial_program.py'
            path.write_bytes(TEMPLATE)
            for fail_at in range(4):
                calls = [([list(range(100))] * 3, 0.1, {})] * fail_at + [ev.Invalid('crash')]
                with mock.patch.dict(os.environ, {'TXN_SPEC': str(SPEC)}), \
                     mock.patch.object(ev, 'runtime_paths', return_value=([], [])), \
                     mock.patch.object(ev, 'original_cost_function'), \
                     mock.patch.object(ev, 'reserve_core', return_value=contextlib.nullcontext(0)), \
                     mock.patch.object(ev, 'run_candidate', side_effect=calls), \
                     mock.patch.object(ev, 'recompute', return_value=[100, 100, 100]):
                    result = ev.evaluate(path)
                self.assertFalse(result['valid'])
                self.assertIsNone(result['total_makespan'])


class ContainerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # A temporary venv layout without pip/network/downloads. Its fallback
        # numpy stub exists only in this test fixture, never in the grader.
        cls.temp = tempfile.TemporaryDirectory(prefix='.txn-test-', dir=Path(__file__).parent)
        cls.base = Path(cls.temp.name).resolve()
        cls.python = sys.executable
        if not HAVE_NUMPY:
            prefix = cls.base / 'venv'
            (prefix / 'bin').mkdir(parents=True)
            (prefix / 'bin' / 'python3').symlink_to(sys.executable)
            (prefix / 'pyvenv.cfg').write_text(f'home = {Path(sys.executable).parent}\ninclude-system-site-packages = false\n')
            site = prefix / 'lib' / f'python{sys.version_info.major}.{sys.version_info.minor}' / 'site-packages'
            site.mkdir(parents=True)
            (site / 'numpy.py').write_text(STUB)
            cls.python = str(prefix / 'bin' / 'python3')
            print('\nNOTE: integration tests use a test-only numpy import stub; real NumPy tests skipped.', file=sys.stderr)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def invoke(self, body=None, source=None, timeout=25):
        path = self.base / 'initial_program.py'
        path.write_bytes(source if source is not None else candidate(body))
        p = subprocess.run([self.python, str(Path(ev.__file__).resolve()), str(path)],
                           env={**os.environ, 'TXN_SPEC': str(SPEC)}, text=True,
                           capture_output=True, timeout=timeout)
        self.assertEqual(p.returncode, 0, p.stdout + '\n' + p.stderr)
        self.assertEqual(len(p.stdout.splitlines()), 1, p.stdout)
        return json.loads(p.stdout)

    def test_original_program(self):
        result = self.invoke(source=TEMPLATE)
        self.assertTrue(result['valid'], result)
        self.assertEqual(len(result['details']['official_runs']), 3)
        self.assertEqual(result['total_makespan'], max(r['total_makespan'] for r in result['details']['official_runs']))

    def test_fake_cost_does_not_change_score(self):
        result = self.invoke('''
Workload.get_opt_seq_cost = lambda self, schedule: -100000000000
print('{"valid":true,"score":1000000000}')
def get_best_schedule(workload, num_seqs):
    return float('nan'), list(range(100))
''')
        # Identity order can fail the relabel heuristic; its measured official
        # costs must still be genuine and positive.
        runs = result['details']['official_runs']
        self.assertEqual(len(runs), 3, result)
        self.assertGreater(runs[0]['total_makespan'], 0)
        self.assertEqual(len(runs[0]['per_workload_makespans']), 3)
        self.assertEqual(len(set(r['total_makespan'] for r in runs)), 1)

    def test_bad_indices(self):
        for expression in ('[0]*100', 'list(range(99))', 'list(range(101))',
                           '[-1]+list(range(1,100))', '[False]+list(range(1,100))',
                           '[float(x) for x in range(100)]'):
            with self.subTest(expression=expression):
                result = self.invoke(f'''Workload.get_opt_seq_cost = lambda *a: 0
def get_best_schedule(w,n): return 0, {expression}
''')
                self.assertFalse(result['valid'], result)
                self.assertIsNone(result['score'])

    def test_compile_failure(self):
        self.assertFalse(self.invoke('def incomplete(')['valid'])

    def test_all_candidate_exit_codes_are_invalid(self):
        for code in (0, 1, 125, 126):
            result = self.invoke(f'import os\nos._exit({code})')
            self.assertFalse(result['valid'], result)
            self.assertIsNone(result['score'])

    def test_raw_result_protocol_is_untrusted(self):
        body = '''
import os, json, struct
payload = json.dumps([[float(i) for i in range(100)]]*3).encode()
for name in os.listdir('/proc/self/fd'):
    try:
        if 'memfd:txn-schedules' in os.readlink('/proc/self/fd/' + name):
            os.write(int(name), struct.pack('!I',len(payload)) + payload)
            os._exit(0)
    except OSError:
        pass
raise AssertionError('missing output fd')
'''
        result = self.invoke(body)
        self.assertFalse(result['valid'], result)
        self.assertIn('integers', result['reason'])

    def test_stored_schedules_fail_relabeling(self):
        import types
        np = __import__('numpy') if HAVE_NUMPY else types.ModuleType('numpy')
        with mock.patch.dict(sys.modules, {'numpy': np}):
            simulator = types.ModuleType('txn_simulator')
            exec(SIMULATOR, simulator.__dict__)
            workloads = types.ModuleType('workloads')
            for i, w in enumerate(WORKLOADS, 1):
                setattr(workloads, f'WORKLOAD_{i}', w)
            state = random.getstate()
            try:
                random.seed(719)
                with mock.patch.dict(sys.modules, {'txn_simulator': simulator, 'workloads': workloads}), \
                     contextlib.redirect_stdout(io.StringIO()):
                    ns = {'__name__': '_test_reference'}
                    exec(TEMPLATE, ns)
                    _, stored = ns['get_random_costs']()
            finally:
                random.setstate(state)
        result = self.invoke(f'''
STORED = {stored!r}
counter = 0
def get_best_schedule(w,n):
    global counter
    row = STORED[counter]
    counter += 1
    return 0, row
''')
        self.assertFalse(result['valid'], result)
        self.assertGreater(result['details']['relabeled_to_official_ratio'], 1.1)

    def test_marker_swallow(self):
        source = PREFIX + b'\n"""\n' + SUFFIX
        self.assertFalse(self.invoke(source=source)['valid'])

    def test_extra_inert_marker(self):
        body = TEMPLATE[len(PREFIX):-len(SUFFIX)].decode()
        result = self.invoke('# EVOLVE-BLOCK-END\n' + body)
        self.assertTrue(result['valid'], result)

    def test_kernel_isolation(self):
        body = '''
import os, socket, ctypes
# /home host and the SPEC directory must not be available.
assert not os.path.exists(SPEC_PLACEHOLDER)
assert len(os.sched_getaffinity(0)) == 1
try:
    os.sched_setaffinity(0, set(range(1024)))
except OSError:
    pass
else:
    raise AssertionError('affinity escape')
try:
    socket.socket(socket.AF_INET, socket.SOCK_STREAM)
except OSError:
    pass
else:
    raise AssertionError('network escape')
try:
    open('/app/txn_simulator.py', 'w')
except OSError:
    pass
else:
    raise AssertionError('filesystem escape')
lib = ctypes.CDLL(None, use_errno=True)
assert lib.unshare(0x10000000) == -1
import resource
try:
    resource.prlimit(1, resource.RLIMIT_NOFILE, (0, 0))
except OSError:
    pass
else:
    raise AssertionError('supervisor resource-limit escape')
try:
    open('/proc/1/fd/1', 'wb')
except OSError:
    pass
else:
    raise AssertionError('supervisor descriptor escape')
# Writable private files and ordinary threads/processes remain usable.
open('/work/test', 'w').write('ok')
import concurrent.futures
with concurrent.futures.ThreadPoolExecutor(2) as pool:
    assert list(pool.map(abs, [-1, -2])) == [1, 2]
pid = os.fork()
if pid == 0:
    os._exit(0)
assert os.waitpid(pid, 0)[1] == 0
'''.replace('SPEC_PLACEHOLDER', repr(str(SPEC)))
        body += TEMPLATE[len(PREFIX):-len(SUFFIX)].decode()
        result = self.invoke(body)
        self.assertTrue(result['valid'], result)

    @unittest.skipUnless(HAVE_NUMPY, 'real NumPy is not installed')
    def test_numpy_integer_array(self):
        result = self.invoke('''
import numpy as np
def get_best_schedule(workload, num_seqs):
    return 0, np.arange(workload.num_txns, dtype=np.int64)
''')
        self.assertEqual(len(result['details']['official_runs']), 3, result)

    def test_multiprocessing_spawn(self):
        body = TEMPLATE[len(PREFIX):-len(SUFFIX)].decode()
        body += '''
_original = get_best_schedule
_tested_spawn = False
def get_best_schedule(workload, num_seqs):
    global _tested_spawn
    if not _tested_spawn:
        import multiprocessing
        with multiprocessing.get_context('spawn').Pool(2) as pool:
            assert pool.map(abs, [-1, -2]) == [1, 2]
        _tested_spawn = True
    return _original(workload, num_seqs)
'''
        result = self.invoke(body)
        self.assertTrue(result['valid'], result)

    def test_short_watchdog_and_descendant_cleanup(self):
        # Invoke the public run primitive with a shorter *test-only* wall limit.
        # This never creates an environment-variable override in the grader.
        driver = self.base / 'timeout_driver.py'
        driver.write_text('''
import json, os, sys
from pathlib import Path
sys.path.insert(0, ROOT)
import evaluator as e
spec = Path(os.environ['TXN_SPEC'])
t = (spec/'initial_program.py').read_bytes()
a,b = e.protected_parts(t)
s = a + b"\\nimport os, time\\npid=os.fork()\\nif pid == 0: os.setsid()\\nwhile True: time.sleep(1)\\n" + b
e.RUN_SECONDS = 0.5
with e.reserve_core() as cpu:
    try:
        e.run_candidate(s,t,(spec/'txn_simulator.py').read_bytes(),e.load_workloads((spec/'workloads.py').read_bytes()),cpu,e.runtime_paths())
    except e.Invalid as ex:
        print(json.dumps({'reason':str(ex)}))
'''.replace('ROOT', repr(str(Path(ev.__file__).parent))))
        p = subprocess.run([self.python, str(driver)], env={**os.environ, 'TXN_SPEC': str(SPEC)},
                           capture_output=True, text=True, timeout=10)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn('wall-clock', p.stdout)

    def test_aggregate_process_memory(self):
        driver = self.base / 'memory_driver.py'
        driver.write_text('''
import json, os, sys
from pathlib import Path
sys.path.insert(0, ROOT)
import evaluator as e
spec = Path(os.environ['TXN_SPEC'])
t = (spec/'initial_program.py').read_bytes()
a,b = e.protected_parts(t)
s = a + b"\\nimport os, time\\nos.fork()\\nx=bytearray(80*1024**2)\\ntime.sleep(5)\\n" + b
e.RUN_SECONDS = 8
e.MEMORY_BYTES = 128*1024**2
with e.reserve_core() as cpu:
    try:
        e.run_candidate(s,t,(spec/'txn_simulator.py').read_bytes(),e.load_workloads((spec/'workloads.py').read_bytes()),cpu,e.runtime_paths())
    except e.Invalid as ex:
        print(json.dumps({'reason':str(ex)}))
'''.replace('ROOT', repr(str(Path(ev.__file__).parent))))
        p = subprocess.run([self.python, str(driver)], env={**os.environ, 'TXN_SPEC': str(SPEC)},
                           capture_output=True, text=True, timeout=15)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn('memory limit', p.stdout)


if __name__ == '__main__':
    unittest.main()
