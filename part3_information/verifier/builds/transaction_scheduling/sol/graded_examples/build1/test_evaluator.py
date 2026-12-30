#!/usr/bin/env python3
"""Fast regression checks for the evaluator protocol and trusted scoring."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SPEC = Path(os.environ.get("TXN_SPEC", "<data>/spec"))
REFERENCE = (SPEC / "initial_program.py").read_text()
START = "# EVOLVE-BLOCK-START\n"
END = "# EVOLVE-BLOCK-END\n"


def make_candidate(block):
    before, rest = REFERENCE.split(START)
    _, after = rest.split(END)
    return before + START + block + END + after


class GraderTests(unittest.TestCase):
    def grade(self, source):
        with tempfile.TemporaryDirectory() as temp:
            candidate = Path(temp) / "initial_program.py"
            candidate.write_text(source)
            run = subprocess.run([sys.executable, str(HERE / "evaluator.py"), str(candidate)],
                                 env={**os.environ, "TXN_SPEC": str(SPEC)},
                                 capture_output=True, text=True, timeout=20, check=True)
            self.assertEqual(len(run.stdout.splitlines()), 1)
            return json.loads(run.stdout)

    def test_ignores_reported_cost_and_candidate_simulator_patch(self):
        source = make_candidate('''
from txn_simulator import Workload
Workload.get_opt_seq_cost = lambda self, schedule: -999
def get_best_schedule(workload, num_seqs):
    print("noise")
    return -999, list(range(workload.num_txns))
\n''')
        result = self.grade(source)
        self.assertTrue(result["valid"])
        self.assertEqual(result["total_makespan"], 537)
        self.assertAlmostEqual(result["score"], 1_000_000 / 538)

    def test_rejects_repeated_transaction(self):
        source = make_candidate('''
def get_best_schedule(workload, num_seqs):
    return 0, [0] * workload.num_txns
\n''')
        result = self.grade(source)
        self.assertFalse(result["valid"])
        self.assertIsNone(result["score"])

    def test_rejects_change_outside_block(self):
        source = make_candidate('''
def get_best_schedule(workload, num_seqs):
    return 0, list(range(workload.num_txns))
\n''').replace("workload_size = 100", "workload_size = 101")
        result = self.grade(source)
        self.assertFalse(result["valid"])
        self.assertIn("outside", result["reason"])

    def test_rejects_missing_marker(self):
        result = self.grade(REFERENCE.replace(START, ""))
        self.assertFalse(result["valid"])


if __name__ == "__main__":
    unittest.main()
