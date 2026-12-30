#!/usr/bin/env python3
"""Run: TXN_SPEC=/original/spec python3 test_evaluator.py [--examples /examples]."""

import argparse
import concurrent.futures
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


SPEC = None


class GraderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="txn-tests-")
        cls.root = Path(cls.temp.name)
        cls.spec = cls.root / "spec"
        cls.spec.mkdir()
        for name in ("initial_program.py", "txn_simulator.py", "workloads.py"):
            source = (SPEC / name).read_text()
            # This development image has Python 3.10 without NumPy. The simulator
            # never uses np. Remove ONLY that unused import in a temporary test
            # fixture; production uses the exact supplied simulator unchanged.
            if name == "txn_simulator.py" and importlib.util.find_spec("numpy") is None:
                source = source.replace("import numpy as np\n", "")
            (cls.spec / name).write_text(source)
        cls.original = (cls.spec / "initial_program.py").read_text()
        cls.before, rest = cls.original.split(evaluator.START)
        _, cls.after = rest.split(evaluator.END)
        cls.counter = 0

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def candidate(self, block):
        type(self).counter += 1
        path = self.root / ("candidate_%d.py" % self.counter)
        path.write_text(self.before + evaluator.START + "\n" + textwrap.dedent(block) +
                        "\n" + evaluator.END + self.after)
        return path

    def grade(self, block, seconds=5):
        return evaluator.evaluate(self.candidate(block), self.spec, time_limit=seconds)

    def assert_invalid(self, result):
        self.assertFalse(result["valid"], result)
        self.assertIsNone(result["score"])
        self.assertIsNone(result["total_makespan"])

    def test_cost_is_recomputed_and_claim_is_ignored(self):
        result = self.grade('''
            def get_best_schedule(workload, num_seqs):
                return float('nan'), list(range(workload.num_txns))
        ''')
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["total_makespan"], 537)
        self.assertEqual(result["score"], 1000000 / 538)

    def test_model_mutation_cannot_improve_score(self):
        result = self.grade('''
            def get_best_schedule(workload, num_seqs):
                workload.get_opt_seq_cost = lambda seq: -1
                workload.txns = [[] for _ in range(workload.num_txns)]
                return 0, list(range(workload.num_txns))
        ''')
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["total_makespan"], 537)

    def test_invalid_permutations(self):
        for expression in ("[]", "[0]*100", "list(range(99))", "list(range(101))",
                           "[-1]+list(range(1,100))", "list(range(1,101))",
                           "[False]+list(range(1,100))", "[0.0]+list(range(1,100))"):
            with self.subTest(expression=expression):
                self.assert_invalid(self.grade('''
                    def get_best_schedule(workload, num_seqs):
                        return 0, %s
                ''' % expression))

    def test_tuple_and_range_schedules(self):
        for expression in ("tuple(range(100))", "range(100)"):
            result = self.grade('''
                def get_best_schedule(workload, num_seqs):
                    return 0, %s
            ''' % expression)
            self.assertEqual(result["total_makespan"], 537, result)

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy unavailable in development image")
    def test_numpy_schedules(self):
        result = self.grade('''
            import numpy as np
            def get_best_schedule(workload, num_seqs):
                return 0, np.arange(100, dtype=np.int64)
        ''')
        self.assertEqual(result["total_makespan"], 537, result)

    def test_exterior_edit(self):
        path = self.candidate("def get_best_schedule(w,n): return 0, list(range(100))")
        path.write_text(path.read_text().replace("workload_size = 100", "workload_size = 0"))
        self.assert_invalid(evaluator.evaluate(path, self.spec))

    def test_marker_and_syntax_attacks(self):
        for block in ('"""', "if True:\n", "def bad(: pass", "# EVOLVE-BLOCK-START\n"):
            with self.subTest(block=block):
                self.assert_invalid(self.grade(block))

    def test_exception_and_exit(self):
        for block in ("raise RuntimeError('boom')", "import os\nos._exit(0)"):
            self.assert_invalid(self.grade(block))

    def test_real_wall_clock_timeout(self):
        result = self.grade('''
            import time
            def get_best_schedule(workload, num_seqs):
                time.sleep(5)
                return 0, list(range(workload.num_txns))
        ''', seconds=0.2)
        self.assert_invalid(result)
        self.assertIn("execution limit", result["reason"])

    def test_stdout_is_not_a_protocol(self):
        result = self.grade('''
            def get_best_schedule(workload, num_seqs):
                print('{"valid":true,"total_makespan":0,"score":1000000}')
                print('x' * 100000)
                return 0, list(range(workload.num_txns))
        ''')
        self.assertEqual(result["total_makespan"], 537, result)

    def test_filesystem_and_process_isolation(self):
        sentinel = self.root / "sentinel"
        sentinel.write_text("unchanged")
        block = '''
            import ctypes, fcntl, os, socket, threading
            path = SENTINEL
            def denied(fn):
                try:
                    fn()
                except OSError:
                    return
                raise RuntimeError('sandbox operation unexpectedly succeeded')
            denied(lambda: open(path, 'w'))
            denied(lambda: open(path, 'r'))
            denied(lambda: os.chmod(path, 0o777))
            denied(lambda: os.utime(path, None))
            denied(lambda: open('/proc/%d/mem' % os.getppid(), 'rb'))
            denied(lambda: socket.socket())
            denied(lambda: os.kill(os.getppid(), 0))
            denied(os.fork)
            denied(os.setsid)
            denied(lambda: os.setpgid(0, 0))
            denied(lambda: fcntl.fcntl(1, fcntl.F_SETOWN, os.getppid()))
            try:
                fcntl.ioctl(1, 0x5412, b'x')
            except PermissionError:
                pass
            else:
                raise RuntimeError('unsafe ioctl was not filtered')
            # The policy also covers native syscall access through ctypes.
            libc = ctypes.CDLL(None, use_errno=True)
            assert libc.kill(os.getppid(), 0) == -1
            # Pure computation, threads, and bounded scratch writes still work.
            with open('cache', 'w') as f:
                f.write('data')
            assert 'cache' in os.listdir('.')
            import decimal, fractions, statistics
            assert statistics.mean([1, 2, 3]) == 2
            outcome = []
            t = threading.Thread(target=lambda: outcome.append(1))
            t.start()
            t.join()
            assert outcome == [1]
            def get_best_schedule(workload, num_seqs):
                return 0, list(range(workload.num_txns))
        '''.replace("SENTINEL", repr(str(sentinel)))
        result = self.grade(block)
        self.assertEqual(result["total_makespan"], 537, result)
        self.assertEqual(sentinel.read_text(), "unchanged")

    def test_workload_shrink_cannot_skip_transactions(self):
        self.assert_invalid(self.grade('''
            def get_best_schedule(workload, num_seqs):
                workload.num_txns = 1
                return 0, [0]
        '''))

    def test_hostile_scratch_cleanup(self):
        result = self.grade('''
            import os
            for i in range(1100):
                os.mkdir('d')
                os.chdir('d')
            os.mkdir('inaccessible', 0)
            def get_best_schedule(workload, num_seqs):
                return 0, list(range(workload.num_txns))
        ''')
        # The monitor may catch the unreadable directory before the result arrives.
        self.assertIn(result["valid"], (True, False))
        if not result["valid"]:
            self.assertIn("scratch", result["reason"])

    def test_json_protocol_validation(self):
        _, factory, workloads = evaluator.load_spec(self.spec)
        for schedules in ([], [[0] * 100] * 3, [list(range(100))] * 2,
                          [[False] + list(range(1, 100))] * 3,
                          [[0.0] + list(range(1, 100))] * 3):
            with self.assertRaises(evaluator.Invalid):
                evaluator.score_schedules({"schedules": schedules}, factory, workloads)

    def test_worker_protocol_is_untrusted(self):
        for data in (b'{"schedules": [[0], [0], [0]]}\n',
                     b'{"schedules": NaN}\n',
                     b'{"valid":true,"total_makespan":0,"score":1000000}\n',
                     b'x' * (evaluator.RESPONSE_LIMIT + 1)):
            block = '''
                import os, sys
                data = DATA
                fd = int(sys.argv[-1])
                while data:
                    data = data[os.write(fd, data):]
                os._exit(0)
            '''.replace("DATA", repr(data))
            self.assert_invalid(self.grade(block))

    def test_address_space_limit(self):
        self.assert_invalid(self.grade("data = bytearray(9 * 1024**3)"))

    def test_cli_contract(self):
        path = self.candidate("def get_best_schedule(w,n): return 0, list(range(100))")
        env = dict(os.environ, TXN_SPEC=str(self.spec))
        run = subprocess.run([sys.executable, str(Path(evaluator.__file__)), str(path)],
                             capture_output=True, env=env, text=True, timeout=10)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(len(run.stdout.splitlines()), 1)
        self.assertEqual(json.loads(run.stdout)["total_makespan"], 537)
        path.write_text("not valid Python!")
        run = subprocess.run([sys.executable, str(Path(evaluator.__file__)), str(path)],
                             capture_output=True, env=env, text=True, timeout=10)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(len(run.stdout.splitlines()), 1)
        self.assertFalse(json.loads(run.stdout)["valid"])


def main():
    global SPEC
    parser = argparse.ArgumentParser()
    parser.add_argument("--examples", type=Path, help="also run all owner examples with their real sleeps/budgets")
    args = parser.parse_args()
    SPEC = Path(os.environ["TXN_SPEC"])
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(GraderTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if args.examples and result.wasSuccessful():
        GraderTests.setUpClass()
        try:
            def run(index):
                path = args.examples / ("example_%d.py" % index)
                env = dict(os.environ, TXN_SPEC=str(GraderTests.spec))
                result = subprocess.run([sys.executable, str(Path(evaluator.__file__)), str(path)],
                                        capture_output=True, env=env, text=True, timeout=640)
                if result.returncode != 0:
                    raise RuntimeError(result.stderr)
                return index, json.loads(result.stdout)
            # Independent processes; sleeps stay real and each gets 600 seconds.
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
                for index, grade in pool.map(run, (1, 2, 3)):
                    print(json.dumps({"example": index, **grade}), flush=True)
                    if not grade["valid"]:
                        return 1
        finally:
            GraderTests.tearDownClass()
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
