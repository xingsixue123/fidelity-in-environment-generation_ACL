#!/usr/bin/env python3
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent
SPEC = Path(os.environ.get("TXN_SPEC", "<data>/spec"))
EVALUATOR = ROOT / "evaluator.py"
START = b"# EVOLVE-BLOCK-START\n"
END = b"# EVOLVE-BLOCK-END"


def replace_block(body, outside_change=False):
    original = (SPEC / "initial_program.py").read_bytes()
    prefix_end = original.index(START) + len(START)
    suffix_start = original.rfind(b"\n", 0, original.index(END))
    prefix = original[:prefix_end]
    if outside_change:
        prefix = prefix.replace(b"import random", b"import random  # changed", 1)
    return prefix + body.encode() + original[suffix_start:]


IDENTITY = '''
def get_best_schedule(workload, num_seqs):
    schedule = list(range(workload.num_txns))
    return workload.get_opt_seq_cost(schedule), schedule
'''


class EvaluatorTests(unittest.TestCase):
    def grade(self, source):
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "initial_program.py"
            candidate.write_bytes(source)
            completed = subprocess.run(
                [sys.executable, str(EVALUATOR), str(candidate)],
                env={**os.environ, "TXN_SPEC": str(SPEC)},
                text=True,
                capture_output=True,
                timeout=30,
                check=True,
            )
        self.assertEqual(len(completed.stdout.splitlines()), 1)
        return json.loads(completed.stdout)

    def test_valid_identity_schedules(self):
        outcome = self.grade(replace_block(IDENTITY))
        self.assertTrue(outcome["valid"], outcome)
        self.assertIsInstance(outcome["total_makespan"], int)
        self.assertAlmostEqual(outcome["score"], 1_000_000 / (1 + outcome["total_makespan"]))

    def test_rejects_outside_change(self):
        outcome = self.grade(replace_block(IDENTITY, outside_change=True))
        self.assertFalse(outcome["valid"])
        self.assertIsNone(outcome["score"])

    def test_rejects_non_permutation(self):
        body = '''
def get_best_schedule(workload, num_seqs):
    schedule = [0] * workload.num_txns
    return workload.get_opt_seq_cost(schedule), schedule
'''
        outcome = self.grade(replace_block(body))
        self.assertFalse(outcome["valid"])
        self.assertIn("permutation", outcome["reason"])

    def test_rejects_forged_cost_model(self):
        body = IDENTITY + '''
Workload.get_opt_seq_cost = lambda self, schedule: 1
'''
        outcome = self.grade(replace_block(body))
        self.assertFalse(outcome["valid"])
        self.assertIn("does not match", outcome["reason"])

    def test_rejects_runtime_error(self):
        body = '''
def get_best_schedule(workload, num_seqs):
    raise RuntimeError("deliberate test failure")
'''
        outcome = self.grade(replace_block(body))
        self.assertFalse(outcome["valid"])
        self.assertIn("deliberate test failure", outcome["reason"])


if __name__ == "__main__":
    unittest.main()
