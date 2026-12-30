"""Small regression suite; run with TXN_SPEC pointing at the task spec."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SPEC = Path(os.environ["TXN_SPEC"])
EVALUATOR = Path(__file__).with_name("evaluator.py")
ORIGINAL = (SPEC / "initial_program.py").read_text()


def variant(block):
    start_marker = "# EVOLVE-BLOCK-START"
    end_marker = "# EVOLVE-BLOCK-END"
    start = ORIGINAL.index(start_marker) + len(start_marker)
    end = ORIGINAL.index(end_marker)
    return ORIGINAL[:start] + "\n" + block + "\n" + ORIGINAL[end:]


def evaluate(source):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "initial_program.py"
        path.write_text(source)
        run = subprocess.run([sys.executable, str(EVALUATOR), str(path)],
                             capture_output=True, text=True, env=os.environ,
                             timeout=30)
        assert run.returncode == 0, run.stderr
        assert len(run.stdout.splitlines()) == 1, run.stdout
        return json.loads(run.stdout)


class EvaluatorTests(unittest.TestCase):
    def test_valid_identity(self):
        output = evaluate(variant("""
def get_best_schedule(workload, num_seqs):
    sequence = list(range(workload.num_txns))
    return workload.get_opt_seq_cost(sequence), sequence
"""))
        self.assertTrue(output["valid"])
        self.assertGreater(output["total_makespan"], 0)
        self.assertEqual(output["score"], 1_000_000 / (1 + output["total_makespan"]))

    def test_duplicate_transaction(self):
        output = evaluate(variant("""
def get_best_schedule(workload, num_seqs):
    return 0, [0] * workload.num_txns
"""))
        self.assertFalse(output["valid"])
        self.assertIsNone(output["score"])

    def test_forged_simulator_cost(self):
        output = evaluate(variant("""
Workload.get_opt_seq_cost = lambda self, sequence: 1
def get_best_schedule(workload, num_seqs):
    return 1, list(range(workload.num_txns))
"""))
        self.assertFalse(output["valid"])

    def test_edit_outside_block(self):
        output = evaluate(ORIGINAL.replace("import random", "import os", 1))
        self.assertFalse(output["valid"])


if __name__ == "__main__":
    unittest.main()
