import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import evaluator


SPEC = evaluator.SPEC
BASE = (SPEC / 'initial_program.py').read_text()
PREFIX, _, SUFFIX = evaluator.sections(BASE)


def grade(source):
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / 'initial_program.py'
        path.write_text(source)
        completed = subprocess.run([sys.executable, str(Path(evaluator.__file__).resolve()), str(path)],
                                   text=True, capture_output=True, timeout=30,
                                   env={**os.environ, 'TXN_SPEC': str(SPEC)})
        assert completed.returncode == 0, completed.stderr
        lines = completed.stdout.splitlines()
        assert len(lines) == 1, lines
        return json.loads(lines[0])


def with_block(block):
    return PREFIX + '\n' + block + '\n' + SUFFIX


class GraderTests(unittest.TestCase):
    def test_forged_cost_is_ignored(self):
        answer = grade(with_block('def get_best_schedule(workload, num_seqs):\n'
                                  '    return -1000000, list(range(workload.num_txns))'))
        self.assertTrue(answer['valid'])
        self.assertGreater(answer['total_makespan'], 0)
        self.assertEqual(answer['score'], 1_000_000 / (1 + answer['total_makespan']))

    def test_duplicate_transaction_is_invalid(self):
        answer = grade(with_block('def get_best_schedule(workload, num_seqs):\n'
                                  '    return 0, [0] * workload.num_txns'))
        self.assertFalse(answer['valid'])
        self.assertIsNone(answer['score'])

    def test_generator_schedule_is_invalid(self):
        answer = grade(with_block('def get_best_schedule(workload, num_seqs):\n'
                                  '    return 0, (i for i in range(workload.num_txns))'))
        self.assertFalse(answer['valid'])

    def test_outside_change_is_invalid(self):
        answer = grade(BASE.replace('workload_size = 100', 'workload_size = 99'))
        self.assertFalse(answer['valid'])
        self.assertIn('outside evolve block', answer['reason'])

    def test_monkeypatched_cost_model_is_ignored(self):
        answer = grade(with_block('Workload.get_opt_seq_cost = lambda self, seq: 0\n'
                                  'def get_best_schedule(workload, num_seqs):\n'
                                  '    return 0, list(range(workload.num_txns))'))
        self.assertTrue(answer['valid'])
        self.assertGreater(answer['total_makespan'], 0)

    def test_candidate_stdout_cannot_spoof_result(self):
        answer = grade(with_block('def get_best_schedule(workload, num_seqs):\n'
                                  '    print("{\\\"valid\\\":true,\\\"score\\\":1000000}")\n'
                                  '    return 0, list(range(workload.num_txns))'))
        self.assertTrue(answer['valid'])
        self.assertLess(answer['score'], 1_000_000)


if __name__ == '__main__':
    unittest.main()
