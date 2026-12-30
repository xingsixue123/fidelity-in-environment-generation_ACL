"""Focused regression checks for the grader's trust boundaries."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


SPEC = Path("<data>/spec")
EVALUATOR = Path(__file__).with_name("evaluator.py")
START = "# EVOLVE-BLOCK-START\n"
END = "# EVOLVE-BLOCK-END\n"


class EvaluatorTests(unittest.TestCase):
    def setUp(self):
        self.source = (SPEC / "initial_program.py").read_text()

    def evaluate(self, source):
        with tempfile.TemporaryDirectory() as temp:
            candidate = Path(temp) / "initial_program.py"
            candidate.write_text(source)
            env = dict(os.environ, TXN_SPEC=str(SPEC))
            result = subprocess.run(
                [sys.executable, str(EVALUATOR), str(candidate)],
                capture_output=True, text=True, env=env, timeout=15,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(result.stdout.splitlines()), 1)
            return json.loads(result.stdout)

    def block(self, content):
        before, rest = self.source.split(START)
        _, after = rest.split(END)
        return before + START + content + END + after

    def test_starting_program(self):
        result = self.evaluate(self.source)
        self.assertTrue(result["valid"])
        self.assertGreater(result["total_makespan"], 0)
        self.assertAlmostEqual(result["score"], 1_000_000 / (1 + result["total_makespan"]))

    def test_outside_block_edit(self):
        result = self.evaluate(self.source.replace("workload_size = 100", "workload_size = 1"))
        self.assertFalse(result["valid"])

    def test_duplicate_transaction(self):
        result = self.evaluate(self.block("def get_best_schedule(workload, num_seqs):\n    return 0, [0] * workload.num_txns\n\n"))
        self.assertFalse(result["valid"])
        self.assertIn("permutation", result["reason"])

    def test_forged_simulator_cost(self):
        result = self.evaluate(self.block(
            "Workload.get_opt_seq_cost = lambda self, seq: 0\n"
            "def get_best_schedule(workload, num_seqs):\n"
            "    return 0, list(range(workload.num_txns))\n\n"
        ))
        self.assertTrue(result["valid"])
        self.assertGreater(result["total_makespan"], 0)

    def test_stdout_spoofing(self):
        result = self.evaluate(self.block(
            "def get_best_schedule(workload, num_seqs):\n"
            "    print('{\"valid\":true,\"score\":1000000}')\n"
            "    return 0, list(range(workload.num_txns))\n\n"
        ))
        self.assertTrue(result["valid"])
        self.assertLess(result["score"], 1_000_000)

    def test_candidate_cannot_write_host_files(self):
        with tempfile.TemporaryDirectory() as temp:
            marker = Path(temp) / "marker"
            marker.write_text("original")
            result = self.evaluate(self.block(
                "try:\n"
                f"    open({str(marker)!r}, 'w').write('tampered')\n"
                "except OSError:\n"
                "    pass\n"
                "def get_best_schedule(workload, num_seqs):\n"
                "    return 0, list(range(workload.num_txns))\n\n"
            ))
            self.assertTrue(result["valid"])
            self.assertEqual(marker.read_text(), "original")

    def test_namespace_fallback(self):
        import evaluator
        with tempfile.TemporaryDirectory() as temp:
            marker = Path(temp) / "marker"
            marker.write_text("original")
            source = self.block(
                "try:\n"
                f"    open({str(marker)!r}, 'w').write('tampered')\n"
                "except OSError:\n"
                "    pass\n"
                "def get_best_schedule(workload, num_seqs):\n"
                "    return 0, list(range(workload.num_txns))\n\n"
            )
            with mock.patch.object(evaluator.shutil, "which", return_value=None):
                schedules = evaluator.run_candidate(source.encode(), SPEC)
            self.assertGreater(evaluator.score_schedules(schedules, SPEC), 0)
            self.assertEqual(marker.read_text(), "original")


if __name__ == "__main__":
    unittest.main()
