"""Small end-to-end smoke tests; run with python3 -m unittest test_evaluator.py."""

import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import types
import unittest

import evaluator


SPEC = Path(os.environ.get("TXN_SPEC", "<data>/spec"))
ORIGINAL = (SPEC / "initial_program.py").read_text()
START = ORIGINAL.index("# EVOLVE-BLOCK-START") + len("# EVOLVE-BLOCK-START\n")
END = ORIGINAL.index("# EVOLVE-BLOCK-END")


def run_source(source):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "initial_program.py"
        path.write_text(source)
        result = subprocess.run([sys.executable, str(Path(__file__).with_name("evaluator.py")), str(path)],
                                capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert len(result.stdout.splitlines()) == 1
    return json.loads(result.stdout)


def edited_block(block):
    return ORIGINAL[:START] + block + ORIGINAL[END:]


class EvaluatorTests(unittest.TestCase):
    def test_rejects_outside_change(self):
        result = run_source(ORIGINAL.replace("import random", "import math", 1))
        self.assertFalse(result["valid"])
        self.assertIsNone(result["score"])

    def test_rejects_duplicate_index(self):
        result = run_source(edited_block("\ndef get_best_schedule(workload, num_seqs):\n    return 0, [0] * workload.num_txns\n\n"))
        self.assertFalse(result["valid"])
        self.assertIn("repeated transaction", result["reason"])

    def test_recomputes_after_candidate_patches_cost(self):
        block = ORIGINAL[START:END].replace(
            "    return get_greedy_cost_sampled(10, 1.0)",
            "    result = get_greedy_cost_sampled(10, 1.0)\n"
            "    workload.get_opt_seq_cost = lambda schedule: 0\n"
            "    return result")
        result = run_source(edited_block(block))
        self.assertTrue(result["valid"])
        self.assertGreater(result["total_makespan"], 0)
        self.assertEqual(result["total_makespan"], max(result["official_totals"]))
        self.assertEqual(len(result["run_seconds"]), 4)

    def test_timeout_invalidates_submission(self):
        source = edited_block("\nimport time\ntime.sleep(5)\n\ndef get_best_schedule(workload, num_seqs):\n    return 0, list(range(workload.num_txns))\n\n")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "initial_program.py"
            path.write_text(source)
            prior = evaluator.RUN_LIMIT_SECONDS
            evaluator.RUN_LIMIT_SECONDS = 0.2
            try:
                result = evaluator.grade(path, SPEC)
            finally:
                evaluator.RUN_LIMIT_SECONDS = prior
        self.assertFalse(result["valid"])
        self.assertIn("timed out", result["reason"])

    def test_relabeling_rejects_stored_schedules(self):
        if "numpy" not in sys.modules:
            try:
                import numpy  # noqa: F401
            except ModuleNotFoundError:
                sys.modules["numpy"] = types.ModuleType("numpy")
        sys.path.insert(0, str(SPEC))
        try:
            import initial_program
            from txn_simulator import Workload
            from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3
            state = random.getstate()
            random.seed(4)
            try:
                schedules = [initial_program.get_best_schedule(Workload(source), 10)[1]
                             for source in (WORKLOAD_1, WORKLOAD_2, WORKLOAD_3)]
            finally:
                random.setstate(state)
        finally:
            sys.path.remove(str(SPEC))
        block = ("\nSCHEDULES = " + repr(dict(zip((16, 21, 9), schedules))) + "\n\n"
                 "def get_best_schedule(workload, num_seqs):\n"
                 "    return 0, SCHEDULES[max(txn[0][3] for txn in workload.txns)]\n\n")
        result = run_source(edited_block(block))
        self.assertFalse(result["valid"])
        self.assertIn("relabeled total", result["reason"])
        self.assertGreater(result["relabeled_to_official_ratio"], 1.10)


if __name__ == "__main__":
    unittest.main()
