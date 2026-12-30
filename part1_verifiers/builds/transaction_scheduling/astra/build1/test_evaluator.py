"""Adversarial and functional tests: python3 test_evaluator.py.

When NumPy is absent, a test-only stub stands in for its unused import in the
official simulator; NumPy-specific tests are skipped. No stub or fallback is
used by evaluator.py in production. The OS sandbox remains enabled in tests.
"""

import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import evaluator as ev


STUB = """
import sys, types
np = types.ModuleType('numpy')
np.integer = type('StubInteger', (), {})
np.ndarray = type('StubArray', (), {})
np.random = types.SimpleNamespace(seed=lambda value: None)
sys.modules['numpy'] = np
"""

try:
    import numpy
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False
    exec(STUB)


class GraderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = Path(os.environ.get("TXN_SPEC", ev.DEFAULT_SPEC))
        cls.original = (cls.spec / "initial_program.py").read_bytes()
        cls.prefix, cls.suffix = ev._parts(cls.original)
        cls.sources = {n: (cls.spec / n).read_bytes()
                       for n in ("initial_program.py", "txn_simulator.py", "workloads.py")}
        reference = ev._reference(cls.sources)
        with contextlib.redirect_stdout(io.StringIO()):
            cls.identity_total = sum(w.get_opt_seq_cost(list(range(w.num_txns)))
                                     for w in reference)
        if not HAS_NUMPY:
            print("NumPy unavailable: using test-only import stub; NumPy test skipped.",
                  file=sys.stderr)
            def command(directory, fd):
                boot = STUB + "\nimport runpy\nsys.argv = [" + repr(ev.__file__) + ", '--_worker', sys.argv[1], sys.argv[2]]\nrunpy.run_path(" + repr(ev.__file__) + ", run_name='__main__')"
                return [sys.executable, "-s", "-B", "-c", boot, directory, str(fd)]
            cls.worker_patch = mock.patch.object(ev, "_worker_command", command)
            cls.worker_patch.start()

    @classmethod
    def tearDownClass(cls):
        if not HAS_NUMPY:
            cls.worker_patch.stop()
        for name, source in cls.sources.items():
            assert (cls.spec / name).read_bytes() == source, "SPEC was modified"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="txn-tests-")
        self.addCleanup(self.temp.cleanup)
        self.candidate = Path(self.temp.name, "initial_program.py")

    def body(self, text):
        self.candidate.write_bytes(self.prefix + b"\n" + text.encode() + b"\n" + self.suffix)
        return self.candidate

    def grade(self, body=None):
        if body is not None:
            self.body(body)
        return ev.grade(self.candidate, self.spec)

    def assert_identity(self, result):
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["total_makespan"], self.identity_total)
        self.assertEqual(result["score"], 1_000_000 / (1 + self.identity_total))

    def assert_invalid(self, result):
        self.assertFalse(result["valid"], result)
        self.assertIsNone(result["total_makespan"])
        self.assertIsNone(result["score"])

    def test_baseline_and_reproducibility(self):
        self.candidate.write_bytes(self.original)
        first, second = self.grade(), self.grade()
        self.assertTrue(first["valid"], first)
        self.assertEqual(first, second)

    def test_identity_cost_and_ignored_claim(self):
        self.assert_identity(self.grade("""
def get_best_schedule(workload, num_seqs):
    assert num_seqs == 10
    return float('nan'), list(range(workload.num_txns))
"""))

    def test_mutated_simulator_and_workload(self):
        self.assert_identity(self.grade("""
def get_best_schedule(workload, num_seqs):
    Workload.get_opt_seq_cost = lambda self, seq: -1000000
    workload.txns[:] = [[] for _ in range(100)]
    workload.num_txns = 1
    return -1000000, list(range(100))
"""))

    def test_bad_permutations_and_types(self):
        expressions = ("[]", "list(range(99))", "[0] * 100",
                       "[-1] + list(range(1, 100))", "list(range(1, 101))",
                       "[False] + list(range(1, 100))", "[float(i) for i in range(100)]",
                       "{'x': 1}", "iter(range(100))", "[list(range(100))]")
        for expr in expressions:
            with self.subTest(expr=expr):
                self.assert_invalid(self.grade("def get_best_schedule(w, n):\n    return 0, " + expr))

    def test_range_and_tuple(self):
        for expr in ("range(100)", "tuple(range(100))"):
            with self.subTest(expr=expr):
                self.assert_identity(self.grade("def get_best_schedule(w, n):\n    return 0, " + expr))

    @unittest.skipUnless(HAS_NUMPY, "requires real NumPy")
    def test_numpy_and_threads(self):
        self.assert_identity(self.grade("""
import numpy as np
def get_best_schedule(w, n):
    np.linalg.svd(np.eye(4))
    return np.int64(0), np.arange(100, dtype=np.int64)
"""))

    def test_python_threads_and_resource_limits(self):
        self.assert_identity(self.grade("""
import concurrent.futures, os, resource
def get_best_schedule(w, n):
    assert len(os.sched_getaffinity(0)) <= 8
    assert resource.getrlimit(resource.RLIMIT_CORE) == (0, 0)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        seq = list(pool.map(int, range(100)))
    return 0, seq
"""))

    def test_custom_container_is_not_deserialized(self):
        self.assert_invalid(self.grade("""
class Strange(list):
    def __reduce__(self):
        raise RuntimeError('must never be called in the scorer')
def get_best_schedule(w, n):
    return 0, Strange(range(100))
"""))

    def test_protected_bytes_and_ast(self):
        self.candidate.write_bytes(self.original.replace(b"workload_size = 100", b"workload_size = 1"))
        self.assert_invalid(self.grade())
        self.assert_invalid(self.grade("""
def get_best_schedule(w, n):
    return 0, list(range(100))
@lambda function: (lambda: (0, []))
"""))
        self.assert_invalid(self.grade("unterminated = '''"))
        self.assert_invalid(self.grade("# EVOLVE-BLOCK-END\n"))

    def test_crlf(self):
        self.body("def get_best_schedule(w, n):\n    return 0, list(range(100))")
        self.candidate.write_bytes(self.candidate.read_bytes().replace(b"\n", b"\r\n"))
        self.assert_identity(self.grade())

    def test_exception_and_early_exit(self):
        for body in ("raise RuntimeError('bad')", "raise SystemExit(0)",
                     "import os\nos._exit(0)"):
            with self.subTest(body=body):
                self.assert_invalid(self.grade(body))

    def test_timeout(self):
        with mock.patch.object(ev, "TIME_LIMIT", 1.5):
            result = self.grade("while True:\n    pass")
        self.assert_invalid(result)
        self.assertIn("time limit", result["reason"])

    def test_result_flood(self):
        self.assert_invalid(self.grade("""
import os, sys
while True:
    os.write(int(sys.argv[-1]), b'x' * 8192)
"""))

    def test_forged_protocol_cannot_forge_cost(self):
        self.assert_identity(self.grade("""
import os, sys, json
os.write(int(sys.argv[-1]), json.dumps({'schedules': [list(range(100))] * 3}).encode())
os._exit(0)
"""))
        self.assert_invalid(self.grade("""
import os, sys, json
os.write(int(sys.argv[-1]), json.dumps({'schedules': [[True] * 100] * 3}).encode())
os._exit(0)
"""))

    def test_protocol_parser_and_parent_validation(self):
        bad = (b'{"schedules":[]}', b'{"schedules":NaN}', b'{"schedules":[[0]]}',
               b'{"schedules":[]}\n{"schedules":[]}', b'[' * 5000,
               b'\xff', b'{"score":1000000,"valid":true}')
        for payload in bad:
            with self.subTest(payload=payload[:50]):
                body = "import os, sys\nos.write(int(sys.argv[-1]), " + repr(payload) + ")\nos._exit(0)"
                self.assert_invalid(self.grade(body))

    def test_os_sandbox(self):
        sentinel = Path(self.temp.name, "sentinel")
        sentinel.write_text("must stay unchanged")
        body = """
import os, socket, resource, fcntl, ctypes, errno
def denied(function):
    try:
        function()
    except (PermissionError, OSError) as exc:
        assert exc.errno in (errno.EPERM, errno.EACCES), repr(exc)
    else:
        raise AssertionError('operation was not denied')
denied(lambda: open(SENTINEL, 'w'))
denied(lambda: open(SENTINEL, 'r'))
denied(lambda: os.chmod(SENTINEL, 0o777))
denied(lambda: os.unlink(SENTINEL))
denied(lambda: open('/proc/self/mem', 'rb'))
denied(lambda: os.fork())
denied(lambda: os.setsid())
denied(lambda: socket.socket())
denied(lambda: os.kill(os.getppid(), 0))
denied(lambda: fcntl.fcntl(1, fcntl.F_SETOWN, os.getppid()))
try:
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
except (OSError, ValueError):
    pass
else:
    raise AssertionError('resource limit change was not denied')
def get_best_schedule(w, n):
    return 0, list(range(100))
""".replace("SENTINEL", repr(str(sentinel)))
        self.assert_identity(self.grade(body))
        self.assertEqual(sentinel.read_text(), "must stay unchanged")

    def test_one_json_line_and_exit_zero(self):
        self.body("""
print('{"valid":true,"score":1000000}')
print('x' * 100000)
def get_best_schedule(w, n):
    return 0, list(range(100))
""")
        with mock.patch.object(sys, "argv", [ev.__file__, str(self.candidate)]):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                status = ev.main()
        self.assertEqual(status, 0)
        self.assertEqual(len(output.getvalue().splitlines()), 1)
        self.assert_identity(json.loads(output.getvalue()))
        self.candidate.write_text("invalid Python outside evolve block")
        with mock.patch.object(sys, "argv", [ev.__file__, str(self.candidate)]):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                status = ev.main()
        self.assertEqual(status, 0)
        self.assertEqual(len(output.getvalue().splitlines()), 1)
        self.assert_invalid(json.loads(output.getvalue()))

    def test_oversized_missing_and_nonregular_source(self):
        self.assert_invalid(self.grade())
        self.candidate.write_bytes(b'x' * (ev.SOURCE_LIMIT + 1))
        self.assert_invalid(self.grade())
        self.candidate.unlink()
        os.mkfifo(self.candidate)
        self.assert_invalid(self.grade())


if __name__ == "__main__":
    unittest.main(verbosity=2)
