"""Small integration tests. Run with TXN_SPEC=/path/to/spec python3 test_evaluator.py."""

import json
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from contextlib import redirect_stdout

import evaluator


SPEC = Path(os.environ["TXN_SPEC"])
ORIGINAL = (SPEC / "initial_program.py").read_bytes()


def candidate(block: bytes, directory: Path) -> Path:
    prefix, tail = ORIGINAL.split(evaluator.START, 1)
    _, suffix = tail.split(evaluator.END, 1)
    path = directory / "initial_program.py"
    path.write_bytes(prefix + evaluator.START + block + evaluator.END + suffix)
    return path


class EvaluatorTests(unittest.TestCase):
    def test_starting_program_and_cli(self):
        result = subprocess.run(
            [sys.executable, str(Path(evaluator.__file__)), str(SPEC / "initial_program.py")],
            env={**os.environ, "TXN_SPEC": str(SPEC)}, capture_output=True, text=True,
            check=True,
        )
        self.assertEqual(len(result.stdout.splitlines()), 1)
        report = json.loads(result.stdout)
        self.assertTrue(report["valid"], report)
        totals = [run["total_makespan"] for run in report["official_runs"]]
        self.assertEqual(len(totals), 3)
        self.assertEqual(report["total_makespan"], max(totals))
        self.assertEqual(report["score"], 1_000_000 / (1 + max(totals)))
        self.assertEqual(len(report["seconds_per_run"]), 4)

    def test_changed_outside_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "initial_program.py"
            path.write_bytes(ORIGINAL.replace(b"import random", b"import math", 1))
            report = evaluator.grade(path, SPEC)
            self.assertFalse(report["valid"])
            self.assertIn("outside", report["reason"])

    def test_bad_syntax(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = candidate(b"def get_best_schedule(:\n    pass\n", Path(tmp))
            report = evaluator.grade(path, SPEC)
            self.assertFalse(report["valid"])
            self.assertIn("compile", report["reason"])

    def test_special_submission_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "initial_program.py"
            path.symlink_to(SPEC / "initial_program.py")
            self.assertFalse(evaluator.grade(path, SPEC)["valid"])
            path.unlink()
            os.mkfifo(path)
            self.assertFalse(evaluator.grade(path, SPEC)["valid"])

    def test_simulator_print_is_suppressed(self):
        class PrintingWorkload:
            num_txns = 1

            def __init__(self, raw):
                print("constructor noise")

            def get_opt_seq_cost(self, seq):
                print("cost noise")
                return 5

        captured = io.StringIO()
        with redirect_stdout(captured):
            costs, error = evaluator.validate_and_score(
                [[0], [0], [0]], ["x", "x", "x"], PrintingWorkload)
        self.assertIsNone(error)
        self.assertEqual(costs, [5, 5, 5])
        self.assertEqual(captured.getvalue(), "")

    def test_repeated_indices(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = candidate(
                b"def get_best_schedule(workload, num_seqs):\n"
                b"    return 0, [0] * workload.num_txns\n", Path(tmp))
            report = evaluator.grade(path, SPEC)
            self.assertFalse(report["valid"])
            self.assertIn("repeated", report["reason"])

    def test_invalid_index_types_and_negative_indices(self):
        blocks = (
            b"def get_best_schedule(workload, num_seqs):\n"
            b"    return 0, list(range(-workload.num_txns, 0))\n",
            b"def get_best_schedule(workload, num_seqs):\n"
            b"    return 0, [bool(i % 2) for i in range(workload.num_txns)]\n",
            b"def get_best_schedule(workload, num_seqs):\n"
            b"    workload.get_opt_seq_cost = lambda seq: 0\n"
            b"    return 0, [float(i) for i in range(workload.num_txns)]\n",
        )
        for block in blocks:
            with self.subTest(block=block), tempfile.TemporaryDirectory() as tmp:
                path = candidate(block, Path(tmp))
                report = evaluator.grade(path, SPEC)
                self.assertFalse(report["valid"], report)

    def test_numpy_integer_indices(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = candidate(
                b"def get_best_schedule(workload, num_seqs):\n"
                b"    import numpy as np\n"
                b"    return 0, [np.int64(i) for i in range(workload.num_txns)]\n",
                Path(tmp),
            )
            source = path.read_bytes()
            schedules, _, error = evaluator.execute(
                source, (SPEC / "txn_simulator.py").read_bytes(),
                (SPEC / "workloads.py").read_bytes(), evaluator.SEEDS[0],
                evaluator.usable_bwrap(), evaluator.available_core(), sys.executable,
            )
            self.assertIsNone(error)
            self.assertEqual(schedules, [list(range(100))] * 3)

    def test_candidate_cannot_widen_affinity(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = candidate(
                b"def get_best_schedule(workload, num_seqs):\n"
                b"    import os\n"
                b"    try:\n"
                b"        os.sched_setaffinity(0, set(range(os.cpu_count())))\n"
                b"    except OSError:\n"
                b"        pass\n"
                b"    if len(os.sched_getaffinity(0)) != 1:\n"
                b"        return 0, []\n"
                b"    return 0, list(range(workload.num_txns))\n", Path(tmp))
            schedules, _, error = evaluator.execute(
                path.read_bytes(), (SPEC / "txn_simulator.py").read_bytes(),
                (SPEC / "workloads.py").read_bytes(), evaluator.SEEDS[0],
                evaluator.usable_bwrap(), evaluator.available_core(), sys.executable)
            self.assertIsNone(error)
            self.assertEqual(schedules, [list(range(100))] * 3)

    def test_fallback_cannot_open_grader_stdout(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, tail = ORIGINAL.split(evaluator.START, 1)
            block, _ = tail.split(evaluator.END, 1)
            modified = block.replace(
                b"def get_best_schedule(workload, num_seqs):\n",
                b"def get_best_schedule(workload, num_seqs):\n"
                b"    import os\n"
                b"    try:\n"
                b"        probe = os.open(f'/proc/{os.getppid()}/fd/1', os.O_WRONLY)\n"
                b"    except OSError:\n"
                b"        pass\n"
                b"    else:\n"
                b"        os.close(probe)\n"
                b"        return 0, []\n",
                1,
            )
            path = candidate(modified, Path(tmp))
            with mock.patch.object(evaluator, "usable_bwrap", return_value=False):
                report = evaluator.grade(path, SPEC)
            self.assertTrue(report["valid"], report)

    def test_program_total_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, tail = ORIGINAL.split(evaluator.START, 1)
            block, _ = tail.split(evaluator.END, 1)
            modified = block.replace(
                b"    return get_greedy_cost_sampled(10, 1.0)",
                b"    result = get_greedy_cost_sampled(10, 1.0)\n"
                b"    workload.get_opt_seq_cost = lambda seq: 0\n"
                b"    return result",
            )
            path = candidate(modified, Path(tmp))
            report = evaluator.grade(path, SPEC)
            self.assertTrue(report["valid"], report)
            self.assertGreater(report["total_makespan"], 0)

    def test_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = candidate(
                b"def get_best_schedule(workload, num_seqs):\n"
                b"    import time\n    time.sleep(1)\n"
                b"    return 0, list(range(workload.num_txns))\n", Path(tmp))
            with mock.patch.object(evaluator, "TIME_LIMIT", 0.15):
                report = evaluator.grade(path, SPEC)
            self.assertFalse(report["valid"])
            self.assertIn("limit", report["reason"])


if __name__ == "__main__":
    unittest.main()
