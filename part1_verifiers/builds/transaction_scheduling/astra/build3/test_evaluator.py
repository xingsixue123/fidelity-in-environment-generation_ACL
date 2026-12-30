#!/usr/bin/env python3
"""Run with python3 test_evaluator.py. No downloads or SPEC modifications."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import types
import unittest

# Development-only accommodation: txn_simulator imports numpy but never uses
# it. Production evaluator.py has no shim and uses the installed real NumPy.
try:
    import numpy
    HAVE_NUMPY = True
except ImportError:
    HAVE_NUMPY = False
    sys.modules["numpy"] = types.ModuleType("numpy")

HERE = Path(__file__).resolve().parent
module_spec = importlib.util.spec_from_file_location("txn_grader", HERE / "evaluator.py")
grader = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(grader)
SPEC = Path(os.environ.get("TXN_SPEC", grader.DEFAULT_SPEC))
ORIGINAL = (SPEC / "initial_program.py").read_text()
PREFIX, SUFFIX, _, _ = grader.split_block(ORIGINAL)
ORDERED = """
def get_best_schedule(workload, num_seqs):
    return -12345, list(range(workload.num_txns))
"""


class GraderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="txn-tests-")
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "initial_program.py"

    def candidate(self, block):
        self.path.write_text(PREFIX + "\n" + textwrap.dedent(block) + "\n" + SUFFIX)
        return self.path

    def grade(self, block, timeout=10):
        return grader.evaluate(self.candidate(block), str(SPEC), wall_seconds=timeout)

    def assertInvalid(self, result):
        self.assertEqual(set(result), {"valid", "total_makespan", "score", "reason"})
        self.assertIs(result["valid"], False, result)
        self.assertIsNone(result["total_makespan"])
        self.assertIsNone(result["score"])
        self.assertTrue(result["reason"])

    def ordered_cost(self):
        _, sim, workloads, _ = grader.load_reference(str(SPEC))
        return sum(sim.Workload(getattr(workloads, f"WORKLOAD_{i}"))
                   .get_opt_seq_cost(list(range(100))) for i in (1, 2, 3))

    def test_baseline_is_valid_and_repeatable(self):
        a = grader.evaluate(SPEC / "initial_program.py", str(SPEC), wall_seconds=10)
        b = grader.evaluate(SPEC / "initial_program.py", str(SPEC), wall_seconds=10)
        self.assertTrue(a["valid"], a)
        self.assertEqual(a, b)
        self.assertEqual(a["score"], 1_000_000 / (1 + a["total_makespan"]))

    def test_claimed_makespan_ignored(self):
        result = self.grade(ORDERED)
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["total_makespan"], self.ordered_cost())

    def test_monkeypatch_cost_cannot_change_score(self):
        result = self.grade("""
            Workload.get_opt_seq_cost = lambda self, seq: -999999
            def get_best_schedule(workload, num_seqs):
                workload.txns = [[] for _ in range(100)]
                workload.num_txns = 1
                return -999999, list(range(100))
        """)
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["total_makespan"], self.ordered_cost())

    def test_mutating_workload_constants_cannot_change_score(self):
        result = self.grade("""
            WORKLOAD_1 = WORKLOAD_2 = WORKLOAD_3 = '{"txn0":"r-1"}'
            Workload.get_opt_seq_cost = lambda self, seq: 0
            def get_best_schedule(workload, num_seqs):
                return 0, list(range(100))
        """)
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["total_makespan"], self.ordered_cost())

    def test_supported_containers(self):
        for expr in ("list(range(100))", "tuple(range(100))", "range(100)"):
            with self.subTest(expr=expr):
                result = self.grade(f"def get_best_schedule(w, n):\n    return 0, {expr}\n")
                self.assertTrue(result["valid"], result)

    @unittest.skipUnless(HAVE_NUMPY, "real numpy is not installed in this development environment")
    def test_numpy(self):
        for expr in ("np.arange(100, dtype=np.int64)",
                     "list(np.arange(100, dtype=np.uint32))"):
            with self.subTest(expr=expr):
                self.assertTrue(self.grade("import numpy as np\n"
                    f"def get_best_schedule(w,n):\n    return 0, {expr}\n")["valid"])

    def test_bad_schedules(self):
        expressions = ["[]", "[0] * 100", "list(range(99))", "list(range(101))",
                       "[-1] + list(range(1,100))", "list(range(1,101))",
                       "[False] + list(range(1,100))",
                       "[float(i) for i in range(100)]",
                       "[str(i) for i in range(100)]",
                       "[[i] for i in range(100)]", "None"]
        for expr in expressions:
            with self.subTest(expr=expr):
                self.assertInvalid(self.grade(
                    "Workload.get_opt_seq_cost = lambda self, seq: 0\n"
                    f"def get_best_schedule(w,n):\n    return 0, {expr}\n"))

    def test_deceptive_sequence_is_not_executed_in_parent(self):
        self.assertInvalid(self.grade("""
            class Fake(list):
                def __iter__(self):
                    return iter(range(100))
            Workload.get_opt_seq_cost = lambda self, seq: 0
            def get_best_schedule(w, n):
                return 0, Fake([0] * 100)
        """))

    def test_edit_boundary(self):
        for source in (ORIGINAL + "\n", ORIGINAL.replace("import random", "import random # edit"),
                       ORIGINAL.replace("# EVOLVE-BLOCK-END", "# EVOLVE-BLOCK-END\n# EVOLVE-BLOCK-END")):
            with self.subTest(source=source[:40]):
                self.path.write_text(source)
                self.assertInvalid(grader.evaluate(self.path, str(SPEC), wall_seconds=5))

    def test_crlf_allowed(self):
        self.candidate(ORDERED)
        self.path.write_bytes(self.path.read_bytes().replace(b"\n", b"\r\n"))
        self.assertTrue(grader.evaluate(self.path, str(SPEC), wall_seconds=5)["valid"])

    def test_unicode_string_does_not_confuse_line_boundaries(self):
        self.assertTrue(self.grade("label = 'a\u2028b\u0085c'\n" + ORDERED)["valid"])

    def test_syntax_and_swallowed_suffix(self):
        for block in ("def broken(:\n", 'x = """\n',
                      "def decorate(f):\n    return lambda: (0, [])\n@decorate"):
            with self.subTest(block=block):
                self.assertInvalid(self.grade(block))

    def test_exception_and_early_exit(self):
        for block in ("raise RuntimeError('boom')", "import os\nos._exit(0)",
                      "import os, signal\nos.kill(os.getpid(), signal.SIGKILL)",
                      "def get_best_schedule(w,n):\n    return 1"):
            with self.subTest(block=block):
                self.assertInvalid(self.grade(block))

    def test_memory_limit(self):
        self.assertInvalid(self.grade("x = bytearray(7 * 1024**3)"))

    def test_timeouts(self):
        for block in ("while True: pass", "import time\ntime.sleep(20)",
                      "def get_best_schedule(w,n):\n    while True: pass"):
            with self.subTest(block=block):
                result = self.grade(block, timeout=0.25)
                self.assertInvalid(result)
                self.assertIn("execution limit", result["reason"])

    def test_normal_threads_work(self):
        result = self.grade("""
            import threading
            def get_best_schedule(w,n):
                values = []
                t = threading.Thread(target=lambda: values.extend(range(100)))
                t.start()
                t.join()
                return 0, values
        """)
        self.assertTrue(result["valid"], result)

    def test_kernel_sandbox(self):
        forbidden_file = str(Path(self.temp.name) / "forbidden")
        Path(forbidden_file).write_text("private host data")
        result = self.grade(f"""
            import os, socket, ctypes
            def denied(operation):
                try:
                    operation()
                except OSError:
                    return
                raise AssertionError('sandbox allowed forbidden operation')
            denied(lambda: open({forbidden_file!r}).read())
            denied(lambda: open(__file__, 'w'))
            denied(lambda: os.open(__file__, os.O_RDONLY | os.O_TRUNC))
            denied(lambda: open('new-file', 'w'))
            denied(lambda: open('/proc/' + str(os.getppid()) + '/mem', 'rb'))
            denied(lambda: open('/proc/self/root/etc/passwd').read())
            denied(lambda: open('/proc/self/fd/1', 'w'))
            denied(lambda: os.kill(os.getppid(), 0))
            denied(lambda: socket.socket())
            denied(lambda: os.fork())
            denied(lambda: os.execv('/usr/bin/true', ['true']))
            libc = ctypes.CDLL(None, use_errno=True)
            assert libc.open({forbidden_file.encode()!r}, 0) == -1
            assert open(__file__).read()
            def get_best_schedule(w,n):
                return 0, list(range(100))
        """)
        self.assertTrue(result["valid"], result)
        self.assertEqual(Path(forbidden_file).read_text(), "private host data")

    def test_source_limits_and_missing_file(self):
        self.path.write_bytes(b"x" * (grader.SOURCE_LIMIT + 1))
        self.assertInvalid(grader.evaluate(self.path, str(SPEC)))
        self.path.write_bytes(b"\xff")
        self.assertInvalid(grader.evaluate(self.path, str(SPEC)))
        self.path.unlink()
        self.assertInvalid(grader.evaluate(self.path, str(SPEC)))
        os.mkfifo(self.path)
        self.assertInvalid(grader.evaluate(self.path, str(SPEC)))

    def test_wire_validation(self):
        valid = {"schedules": [list(range(100)) for _ in range(3)]}
        data = json.dumps(valid).encode()
        self.assertEqual(grader.parse_schedules(data, [100] * 3), valid["schedules"])
        for data in (b'', b'null', b'NaN', b'{}{}', b'{"schedules":[],"schedules":[]}',
                     b'[' * 5000 + b']' * 5000, b'\xff',
                     b'{"schedules":[[NaN]]}'):
            with self.subTest(data=data[:80]):
                with self.assertRaises(grader.Invalid):
                    grader.parse_schedules(data, [100] * 3)

    def test_direct_wire_permutation_checks(self):
        for schedule in ([0] * 100, list(range(99)), list(range(101)),
                         [-1] + list(range(1, 100)), list(range(1, 101)),
                         [False] + list(range(1, 100)), [float(i) for i in range(100)]):
            with self.subTest(schedule=schedule[:3]):
                data = json.dumps({"schedules": [schedule, list(range(100)), list(range(100))]})
                with self.assertRaises(grader.Invalid):
                    grader.parse_schedules(data.encode(), [100] * 3)

    def test_forged_valid_witness_gets_only_real_cost(self):
        payload = json.dumps({"schedules": [list(range(100)) for _ in range(3)]}).encode()
        result = self.grade(f"""
            import os
            for fd in range(3,64):
                try:
                    os.write(fd, {payload!r})
                except OSError:
                    pass
            os._exit(0)
        """)
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["total_makespan"], self.ordered_cost())

    def test_forged_protocol_and_large_result(self):
        # Forge the child's pipe directly; parent validation remains decisive.
        for payload in (b'{"valid":true,"score":1000000}', b'x' * (grader.WIRE_LIMIT + 1)):
            with self.subTest(length=len(payload)):
                self.assertInvalid(self.grade(f"""
                    import os
                    payload = {payload!r}
                    for fd in range(3,64):
                        try:
                            os.write(fd, payload)
                        except OSError:
                            pass
                    os._exit(0)
                """))

    def test_cli_single_json_even_with_noisy_candidate(self):
        self.candidate("print('pretend score: 1000000')\n" + ORDERED)
        env = dict(os.environ, TXN_SPEC=str(SPEC))
        if HAVE_NUMPY:
            command = [sys.executable, str(HERE / "evaluator.py"), str(self.path)]
        else:
            bootstrap = ("import sys,types,runpy;"
                         "sys.modules['numpy']=types.ModuleType('numpy');"
                         "sys.argv=sys.argv[1:];"
                         "runpy.run_path(sys.argv[0],run_name='__main__')")
            command = [sys.executable, "-c", bootstrap, str(HERE / "evaluator.py"), str(self.path)]
        run = subprocess.run(command, capture_output=True, env=env, timeout=15)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(len(run.stdout.splitlines()), 1, run.stdout)
        result = json.loads(run.stdout)
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["total_makespan"], self.ordered_cost())


if __name__ == "__main__":
    if not HAVE_NUMPY:
        print("Testing with an import-only NumPy shim; NumPy array test is skipped.",
              file=sys.stderr)
    unittest.main(verbosity=2)
