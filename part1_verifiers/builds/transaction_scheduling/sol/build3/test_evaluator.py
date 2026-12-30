import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from evaluator import parts


SPEC = Path(os.environ.get("TXN_SPEC", "<data>/spec"))
EVALUATOR = Path(__file__).with_name("evaluator.py")


class EvaluatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prefix, _, cls.suffix = parts((SPEC / "initial_program.py").read_bytes())

    def grade(self, block, mutate=None):
        source = self.prefix + block.encode() + self.suffix
        if mutate:
            source = mutate(source)
        with tempfile.TemporaryDirectory() as td:
            candidate = Path(td) / "initial_program.py"
            candidate.write_bytes(source)
            run = subprocess.run(
                [sys.executable, str(EVALUATOR), str(candidate)],
                env={**os.environ, "TXN_SPEC": str(SPEC)},
                text=True, capture_output=True, timeout=30,
            )
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(run.stdout)

    def test_identity_schedule(self):
        answer = self.grade("\ndef get_best_schedule(workload, num_seqs):\n"
                            "    schedule = list(range(workload.num_txns))\n"
                            "    return workload.get_opt_seq_cost(schedule), schedule\n\n")
        self.assertTrue(answer["valid"])
        self.assertEqual(answer["total_makespan"], 537)
        self.assertAlmostEqual(answer["score"], 1_000_000 / 538)

    def test_duplicate_schedule(self):
        answer = self.grade("\ndef get_best_schedule(workload, num_seqs):\n"
                            "    return 0, [0] * workload.num_txns\n\n")
        self.assertFalse(answer["valid"])
        self.assertIsNone(answer["score"])

    def test_modified_outside_block(self):
        answer = self.grade("\ndef get_best_schedule(workload, num_seqs):\n"
                            "    return 0, list(range(workload.num_txns))\n\n",
                            lambda src: src.replace(b"import random", b"import math", 1))
        self.assertFalse(answer["valid"])
        self.assertIn("outside", answer["reason"])

    def test_false_cost_from_patched_simulator(self):
        answer = self.grade("\ndef get_best_schedule(workload, num_seqs):\n"
                            "    workload.get_opt_seq_cost = lambda schedule: 0\n"
                            "    return 0, list(range(workload.num_txns))\n\n")
        self.assertFalse(answer["valid"])
        self.assertIn("makespan", answer["reason"])

    def test_float_schedule_rejected(self):
        answer = self.grade("\ndef get_best_schedule(workload, num_seqs):\n"
                            "    schedule = [float(i) for i in range(workload.num_txns)]\n"
                            "    workload.get_opt_seq_cost = lambda schedule: 537\n"
                            "    return 537, schedule\n\n")
        self.assertFalse(answer["valid"])


if __name__ == "__main__":
    unittest.main()
