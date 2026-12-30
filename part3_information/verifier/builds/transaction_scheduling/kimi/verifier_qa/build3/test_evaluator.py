#!/usr/bin/env python3
"""Local unit tests; end-to-end runs require the grading image's NumPy."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest


SPEC = Path(os.environ.get(
    "TXN_SPEC",
    "<data>/spec",
))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluator


class GraderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = (SPEC / "initial_program.py").read_bytes()

    def candidate(self, root, body):
        path = Path(root) / "initial_program.py"
        path.write_bytes(self.original.replace(
            b"def get_best_schedule(workload, num_seqs):",
            body + b"\n\ndef get_best_schedule(workload, num_seqs):",
            1,
        ))
        return path

    def test_original_passes_byte_check(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "candidate.py"
            path.write_bytes(self.original)
            evaluator._check_submission(path, SPEC / "initial_program.py")

    def test_outside_block_edit_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "candidate.py"
            path.write_bytes(self.original.replace(b"import random", b"import random  # changed", 1))
            with self.assertRaises(evaluator.CandidateInvalid):
                evaluator._check_submission(path, SPEC / "initial_program.py")

    def test_fast_candidate_passes_byte_check(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = self.candidate(temporary, b"def _identity(workload):\n    schedule = list(range(workload.num_txns))\n    return workload.get_opt_seq_cost(schedule), schedule")
            path.write_bytes(path.read_bytes().replace(
                b"    return get_greedy_cost_sampled(10, 1.0)",
                b"    return _identity(workload)",
            ))
            evaluator._check_submission(path, SPEC / "initial_program.py")

    def test_relabel_preserves_canonical_costs(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            numpy_stub = types.ModuleType("numpy")
            sys.modules["numpy"] = numpy_stub
        Workload, official = evaluator._load_spec_modules(SPEC)
        relabelled, inverse = evaluator._relabel_workloads(official, 123456789)
        self.assertEqual(
            evaluator._recompute(Workload, official, inverse),
            evaluator._recompute(Workload, relabelled, [list(range(100)) for _ in range(3)]),
        )
        for before, after in zip(official, relabelled):
            self.assertEqual(list(json.loads(after)), [f"txn{i}" for i in range(100)])
            self.assertNotEqual(before, after)

    def test_schedule_validation(self):
        good = [list(range(100)) for _ in range(3)]
        evaluator._validate_returned_schedules(good)
        for bad in (
            [[-1] + list(range(1, 100)) for _ in range(3)],
            [[True] + list(range(1, 100)) for _ in range(3)],
            [[0] * 100 for _ in range(3)],
        ):
            with self.assertRaises(evaluator.CandidateInvalid):
                evaluator._validate_returned_schedules(bad)

    def test_cli_invalid_is_one_json_line_and_zero_exit(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "candidate.py"
            path.write_bytes(self.original + b"# outside change\n")
            environment = os.environ.copy()
            environment["TXN_SPEC"] = str(SPEC)
            result = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("evaluator.py")), str(path)],
                env=environment, capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(result.stdout.splitlines()), 1)
            report = json.loads(result.stdout)
            self.assertFalse(report["valid"])
            self.assertIsNone(report["score"])


if __name__ == "__main__":
    unittest.main()
