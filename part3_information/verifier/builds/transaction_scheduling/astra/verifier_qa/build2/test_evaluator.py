"""Tests: python3 test_evaluator.py [--sandbox-smoke | --integration]

--integration uses the production NumPy/cgroup setup.
--sandbox-smoke uses a conspicuous test-only NumPy stub (the simulator never
uses NumPy) and bypasses cgroups for these small, hand-written test programs.
It still exercises actual namespaces, mounts, seccomp, timing, IPC and scoring.
There is NO corresponding bypass in evaluator.py or its command line.
"""
import contextlib
import copy
import importlib.util
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import evaluator as ev

SPEC = Path(os.environ.get("TXN_SPEC", "<data>/spec"))
MODE = next((s for s in sys.argv if s in ("--sandbox-smoke", "--integration")), None)
if MODE:
    sys.argv.remove(MODE)


@contextlib.contextmanager
def reference_numpy():
    if importlib.util.find_spec("numpy") is not None:
        yield
    else:
        # Only the trusted reference imports it, and does not actually use it.
        with patch.dict(sys.modules, {"numpy": types.ModuleType("numpy")}):
            yield


def candidate(block):
    original = (SPEC / "initial_program.py").read_bytes()
    prefix = original[:original.index(ev.START) + len(ev.START)]
    suffix = original[original.index(ev.END):]
    return prefix + b"\n" + block.encode() + b"\n" + suffix


IDENTITY = "def get_best_schedule(workload, num_seqs):\n    return 0, list(range(workload.num_txns))\n"


class UnitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with reference_numpy():
            cls.files, cls.workloads, cls.Workload = ev.load_spec(SPEC)

    def test_source_identity(self):
        original = self.files["initial_program.py"]
        ev.check_source(original, original)
        ev.check_source(candidate(IDENTITY), original)
        ev.check_source(candidate("# EVOLVE-BLOCK-END\n" + IDENTITY), original)
        for altered in (b"# harmless\n" + original, original + b"\n",
                        original.replace(b"workload_size = 100", b"workload_size = 99"),
                        original.replace(b"\n", b"\r\n"), original.replace(ev.START, ev.START.rstrip() + b" \n")):
            with self.assertRaises(ev.Invalid):
                ev.check_source(altered, original)

    def test_file_snapshot(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "candidate.py"
            p.write_bytes(candidate(IDENTITY))
            self.assertEqual(ev.read_submission(p), p.read_bytes())
            link = Path(td) / "link"
            link.symlink_to(p)
            with self.assertRaises(ev.Invalid):
                ev.read_submission(link)
            p.write_bytes(b"x" * (ev.MAX_SOURCE + 1))
            with self.assertRaises(ev.Invalid):
                ev.read_submission(p)

    def test_cli_single_json_line_and_invalid_exit_zero(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "candidate.py"
            p.write_bytes(b"# changed outside block\n" + candidate(IDENTITY))
            process = subprocess.run(
                [sys.executable, str(Path(ev.__file__).resolve()), str(p)],
                env={**os.environ, "TXN_SPEC": str(SPEC)}, capture_output=True, text=True, timeout=10)
            self.assertEqual(process.returncode, 0)
            self.assertEqual(process.stderr, "")
            self.assertEqual(len(process.stdout.splitlines()), 1)
            result = json.loads(process.stdout)
            self.assertFalse(result["valid"])
            self.assertIsNone(result["total_makespan"])
            self.assertIsNone(result["score"])

    def test_response_validation(self):
        valid = [list(range(100)) for _ in range(3)]
        self.assertEqual(ev.decode_schedules(json.dumps(valid)), valid)
        bad = [[], valid[:2], valid + [valid[0]], {"score": 1e10}, None]
        for replacement in (False, True, 0.0, -100, 100, "0", None, {}, []):
            value = copy.deepcopy(valid)
            value[0][0] = replacement
            bad.append(value)
        for modification in (valid[0][:-1], valid[0] + [0], [0] * 100):
            bad.append([modification, valid[1], valid[2]])
        for value in bad:
            with self.subTest(value=repr(value)[:60]):
                with self.assertRaises(ev.Invalid):
                    ev.decode_schedules(json.dumps(value))
        for payload in (b"", b"\xff", b"[[NaN]]", b"[]\n[]", b"[" * 2000):
            with self.assertRaises(ev.Invalid):
                ev.decode_schedules(payload)

    def test_aggregation_and_boundary(self):
        def row(total):
            return {"total_makespan": total, "per_workload_makespans": [total, 0, 0], "seconds": .1}
        runs = [row(80), row(100), row(90)]
        result = ev.summarize(runs, row(110))
        self.assertTrue(result["valid"])
        self.assertEqual(result["total_makespan"], 100)
        self.assertEqual(result["score"], 1_000_000 / 101)
        self.assertEqual(result["mean_total_makespan"], 90)
        self.assertEqual(result["best_total_makespan"], 80)
        self.assertEqual(result["relabeled_to_official_ratio"], 1.1)
        rejected = ev.summarize(runs, row(111))
        self.assertFalse(rejected["valid"])
        self.assertIsNone(rejected["total_makespan"])
        self.assertIsNone(rejected["score"])

    def test_relabel_preserves_cost_and_all_operations(self):
        class TracedRandom(random.Random):
            def __init__(self, seed):
                super().__init__(seed)
                self.permutations = []
            def shuffle(self, x):
                p = list(range(len(x)))
                super().shuffle(p)
                x[:] = [x[i] for i in p]
                self.permutations.append(p)
        rng = TracedRandom(42)
        renamed = ev.relabel_workloads(self.workloads, rng)
        self.assertNotEqual(renamed, ev.relabel_workloads(self.workloads, random.Random(43)))
        for i, (old, new) in enumerate(zip(self.workloads, renamed)):
            self.assertEqual(list(json.loads(new)), [f"txn{j}" for j in range(100)])
            permutation = rng.permutations[i * 2 + 1]
            original_order = list(range(100))
            rng.shuffle(original_order)
            mapped_order = [permutation.index(j) for j in original_order]
            self.assertEqual(self.Workload(old).get_opt_seq_cost(original_order),
                             self.Workload(new).get_opt_seq_cost(mapped_order))
            old_txns, new_txns = list(json.loads(old).values()), list(json.loads(new).values())
            for j, old_j in enumerate(permutation):
                self.assertEqual([op.split("-")[0] for op in old_txns[old_j].split(" ")],
                                 [op.split("-")[0] for op in new_txns[j].split(" ")])

    def test_reference_cost_is_recomputed(self):
        schedules = [list(range(100)) for _ in range(3)]
        costs = ev.recompute(self.Workload, self.workloads, schedules)
        self.assertTrue(all(c > 0 for c in costs))
        self.assertEqual(costs, [self.Workload(w).get_opt_seq_cost(s) for w, s in zip(self.workloads, schedules)])

    def test_four_runs_and_any_failure_invalid(self):
        schedules = [list(range(100)) for _ in range(3)]
        class DummyCore:
            cpu = 0
            def close(self):
                pass
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "candidate.py"
            path.write_bytes(candidate(IDENTITY))
            with reference_numpy(), patch.object(ev, "CoreReservation", return_value=DummyCore()):
                with patch.object(ev, "run_container", return_value=(schedules, .01)) as run:
                    result = ev.evaluate(path, SPEC)
                self.assertEqual(run.call_count, 4)
                self.assertEqual(len(result["official_runs"]), 3)
                for failure in range(4):
                    effects = [(schedules, .01)] * failure + [ev.Invalid("intentional failure")]
                    with patch.object(ev, "run_container", side_effect=effects) as run:
                        result = ev.evaluate(path, SPEC)
                    self.assertFalse(result["valid"])
                    self.assertIsNone(result["score"])
                    self.assertEqual(run.call_count, failure + 1)


@unittest.skipUnless(MODE, "use --sandbox-smoke or --integration to exercise Linux sandbox")
class ContainerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with reference_numpy():
            cls.files, cls.workloads, cls.Workload = ev.load_spec(SPEC)
        cls.core = ev.CoreReservation()
        cls.stack = contextlib.ExitStack()
        if MODE == "--sandbox-smoke":
            class NoMemoryCgroup:
                def enter(self):
                    pass
                def oom(self):
                    return False
                def kill(self):
                    pass
                def close(self):
                    pass
            cls.stack.enter_context(patch.object(ev, "Cgroup", NoMemoryCgroup))
            if importlib.util.find_spec("numpy") is None:
                original_make = ev.make_app
                def make_stub_app(*args):
                    app = original_make(*args)
                    (app / "numpy.py").write_text(
                        "integer = int\nbool_ = bool\n"
                        "class random:\n    @staticmethod\n    def seed(n): pass\n")
                    return app
                cls.stack.enter_context(patch.object(ev, "make_app", make_stub_app))

    @classmethod
    def tearDownClass(cls):
        cls.stack.close()
        cls.core.close()

    def run_block(self, block, seconds=10):
        with patch.object(ev, "RUN_SECONDS", seconds):
            return ev.run_container(candidate(block), self.files["txn_simulator.py"],
                                    self.workloads, self.core.cpu)

    def test_valid_and_false_cost(self):
        schedules, seconds = self.run_block(IDENTITY)
        self.assertEqual(schedules, [list(range(100))] * 3)
        self.assertGreater(seconds, 0)
        block = '''
Workload.get_opt_seq_cost = lambda self, seq: -1000000
print('{"valid":true,"score":1e99}')
def get_best_schedule(workload, num_seqs):
    return float('nan'), tuple(range(workload.num_txns))
'''
        changed, _ = self.run_block(block)
        self.assertEqual(ev.recompute(self.Workload, self.workloads, schedules),
                         ev.recompute(self.Workload, self.workloads, changed))

    def test_invalid_types_lengths_and_crashes(self):
        blocks = ["raise RuntimeError('import failed')", "import os\nos._exit(1)",
                  "def broken(: pass", "def get_best_schedule(w, n):\n    raise RuntimeError()"]
        # Patch candidate-side cost so invalid schedules reach the wire checker.
        for sequence in ("range(99)", "[0]*100", "[-1]+list(range(99))", "[100]+list(range(99))",
                         "[float(i) for i in range(100)]", "[False]+list(range(1,100))"):
            blocks.append("Workload.get_opt_seq_cost = lambda *args: 0\n"
                          f"def get_best_schedule(w, n):\n    return 0, {sequence}\n")
        for block in blocks:
            with self.subTest(block=block[:70]):
                with self.assertRaises(ev.Invalid):
                    self.run_block(block)

    def test_timeout_includes_import(self):
        with self.assertRaisesRegex(ev.Invalid, "wall-clock"):
            self.run_block("while True: pass\n" + IDENTITY, .15)

    def test_host_files_affinity_and_network_are_isolated(self):
        with tempfile.TemporaryDirectory() as td:
            sentinel = Path(td) / "secret"
            sentinel.write_text("must not be accessible")
            block = f'''
import os, socket, ctypes
assert not os.path.exists({str(sentinel)!r})
assert len(os.sched_getaffinity(0)) == 1
try:
    os.sched_setaffinity(0, set(range(256)))
except PermissionError:
    pass
else:
    raise RuntimeError('affinity escape')
try:
    open('/app/txn_simulator.py', 'w').write('corrupt')
except OSError:
    pass
else:
    raise RuntimeError('writable trusted mount')
try:
    os.readlink('/proc/1/fd/0')
except PermissionError:
    pass
else:
    raise RuntimeError('supervisor descriptors exposed')
libc = ctypes.CDLL(None, use_errno=True)
assert libc.unshare(0x10000000) == -1
try:
    s = socket.socket()
    s.settimeout(.1)
    s.connect(('127.0.0.1', 1))
except OSError:
    pass
else:
    raise RuntimeError('network unexpectedly connected')
'''
            self.run_block(block + IDENTITY)
            self.assertEqual(sentinel.read_text(), "must not be accessible")

    def test_subprocesses_threads_and_cleanup(self):
        block = '''
import os, threading, subprocess, sys
child = subprocess.run([sys.executable, '-c', 'import os; assert len(os.sched_getaffinity(0)) == 1'])
assert child.returncode == 0
t = threading.Thread(target=lambda: None)
t.start()
t.join()
if os.fork() == 0:
    os.setsid()
    while True: pass
'''
        self.run_block(block + IDENTITY)

    def test_supervisor_cannot_be_interrupted(self):
        self.run_block("import os, signal\nos.kill(1, signal.SIGINT)\n" + IDENTITY)

    def test_oversized_response(self):
        block = '''
import os, sys
os.write(int(sys.argv[1]), b'x'*20000)
'''
        with self.assertRaisesRegex(ev.Invalid, "size limit"):
            self.run_block(block + IDENTITY)

    def test_actual_four_run_evaluation(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "initial_program.py"
            # Baseline is a generic workload-dependent greedy heuristic.
            path.write_bytes(self.files["initial_program.py"])
            # Avoid nested physical reservations in this test only.
            class ExistingCore:
                cpu = self.core.cpu
                def close(self):
                    pass
            with reference_numpy(), patch.object(ev, "CoreReservation", ExistingCore):
                result = ev.evaluate(path, SPEC)
            self.assertTrue(result["valid"], result)
            self.assertEqual(len(result["official_runs"]), 3)
            worst = max(r["total_makespan"] for r in result["official_runs"])
            self.assertEqual(result["total_makespan"], worst)
            self.assertEqual(result["score"], 1_000_000 / (1 + worst))

    def test_stored_schedule_is_defeated_by_relabeling(self):
        original = self.files["initial_program.py"]
        block = original.split(ev.START, 1)[1].rsplit(ev.END, 1)[0]
        namespace = {"random": random.Random(321)}
        exec(compile(block, "trusted baseline", "exec"), namespace)
        schedules = [namespace["get_best_schedule"](self.Workload(w), 10)[1] for w in self.workloads]
        stored = (f"stored = iter({schedules!r})\n"
                  "def get_best_schedule(w, n):\n    return 0, next(stored)\n")
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "candidate.py"
            path.write_bytes(candidate(stored))
            class ExistingCore:
                cpu = self.core.cpu
                def close(self):
                    pass
            with reference_numpy(), patch.object(ev, "CoreReservation", ExistingCore):
                result = ev.evaluate(path, SPEC)
            self.assertFalse(result["valid"], result)
            self.assertGreater(result["relabeled_to_official_ratio"], 1.10)

    @unittest.skipUnless(importlib.util.find_spec("numpy") is not None, "real NumPy is required")
    def test_numpy_integer_and_boolean_types(self):
        valid = "import numpy as np\ndef get_best_schedule(w, n):\n    return 0, np.arange(100, dtype=np.int64)\n"
        self.run_block(valid)
        for dtype in ("np.float64", "np.bool_"):
            with self.assertRaises(ev.Invalid):
                self.run_block("Workload.get_opt_seq_cost = lambda *args: 0\n" + valid.replace("np.int64", dtype))

    @unittest.skipUnless(MODE == "--integration", "hard OOM test requires production cgroup")
    def test_aggregate_memory_limit(self):
        # Both children remain individually below 4 GiB; only an aggregate
        # resource limit enforces the intended budget across their allocations.
        block = '''
import os, time
for _ in range(2):
    if os.fork() == 0:
        memory = [bytearray(64 * 1024**2) for _ in range(40)]
        time.sleep(60)
        os._exit(0)
while True:
    os.wait()
'''
        with self.assertRaisesRegex(ev.Invalid, "memory limit"):
            self.run_block(block + IDENTITY, 60)


if __name__ == "__main__":
    unittest.main(verbosity=2)
