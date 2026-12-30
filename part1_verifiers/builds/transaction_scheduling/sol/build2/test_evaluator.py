"""Small adversarial smoke tests. Run with TXN_SPEC=/path/to/spec python3 -m unittest."""

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent


class GraderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="txn_grader_tests_")
        cls.directory = Path(cls.temp.name)
        cls.spec = cls.directory / "spec"
        cls.spec.mkdir()
        for name in ("TASK.md", "initial_program.py", "txn_simulator.py", "workloads.py"):
            shutil.copyfile(Path(os.environ["TXN_SPEC"]) / name, cls.spec / name)
        # The simulator imports numpy but never uses it. This lets the tests
        # run on development hosts without numpy; grading uses the real file.
        if importlib.util.find_spec("numpy") is None:
            simulator = cls.spec / "txn_simulator.py"
            simulator.write_text(simulator.read_text().replace("import numpy as np\n", ""))
        cls.original = (cls.spec / "initial_program.py").read_text()

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def candidate(self, block):
        start = self.original.index("# EVOLVE-BLOCK-START\n") + len("# EVOLVE-BLOCK-START\n")
        end = self.original.index("# EVOLVE-BLOCK-END\n")
        path = self.directory / "candidate.py"
        path.write_text(self.original[:start] + block + "\n" + self.original[end:])
        return path

    def grade(self, candidate):
        result = subprocess.run([sys.executable, str(ROOT / "evaluator.py"), str(candidate)],
                                env={**os.environ, "TXN_SPEC": str(self.spec)},
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(result.stdout.splitlines()), 1, result.stdout)
        return json.loads(result.stdout)

    def test_starter(self):
        result = self.grade(self.spec / "initial_program.py")
        self.assertTrue(result["valid"])
        self.assertGreater(result["total_makespan"], 0)
        self.assertAlmostEqual(result["score"], 1_000_000 / (1 + result["total_makespan"]))

    def test_incomplete_schedule(self):
        path = self.candidate("def get_best_schedule(workload, num_seqs):\n"
                              "    return 0, [0] * workload.num_txns")
        result = self.grade(path)
        self.assertFalse(result["valid"])
        self.assertIsNone(result["score"])

    def test_cost_model_patch_does_not_change_score(self):
        from evaluator import calculate

        path = self.candidate("from txn_simulator import Workload\n"
                              "Workload.get_opt_seq_cost = lambda self, seq: 0\n"
                              "def get_best_schedule(workload, num_seqs):\n"
                              "    return 0, list(range(workload.num_txns))")
        result = self.grade(path)
        self.assertTrue(result["valid"])
        expected, reason = calculate([list(range(100)) for _ in range(3)], self.spec)
        self.assertIsNone(reason)
        self.assertGreater(expected, 0)
        self.assertEqual(result["total_makespan"], expected)

    def test_outside_block_change(self):
        path = self.directory / "changed.py"
        path.write_text(self.original.replace("workload_size = 100", "workload_size = 1"))
        result = self.grade(path)
        self.assertFalse(result["valid"])
        self.assertIn("outside", result["reason"])


if __name__ == "__main__":
    unittest.main()
