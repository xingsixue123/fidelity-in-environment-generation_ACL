import ast
import json
import unittest

import evaluator


def specification():
    source = (evaluator.DEFAULT_SPEC / "initial_program.py").read_bytes()
    tree = ast.parse((evaluator.DEFAULT_SPEC / "workloads.py").read_text())
    workloads = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.startswith("WORKLOAD_"):
                    workloads[target.id] = ast.literal_eval(node.value)
    return source, [workloads[f"WORKLOAD_{i}"] for i in (1, 2, 3)]


class EvaluatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source, cls.workloads = specification()

    def test_byte_boundary(self):
        evaluator.validate_source(self.source, self.source)
        with self.assertRaises(evaluator.InvalidSubmission):
            evaluator.validate_source(self.source, self.source.replace(b"import random", b"import os", 1))
        with self.assertRaises(evaluator.InvalidSubmission):
            evaluator.validate_source(self.source, self.source.replace(evaluator.END,
                b"# EVOLVE-BLOCK-START\n" + evaluator.END, 1))
        with self.assertRaises(evaluator.InvalidSubmission):
            evaluator.validate_source(self.source,
                self.source.replace(b"def get_best_schedule(", b"def (", 1))

    def test_schedule_indices(self):
        schedules = [list(range(100)) for _ in range(3)]
        evaluator.validate_schedules(schedules, self.workloads)
        schedules[0][0] = -1
        with self.assertRaises(evaluator.InvalidSubmission):
            evaluator.validate_schedules(schedules, self.workloads)
        schedules[0][0] = True
        with self.assertRaises(evaluator.InvalidSubmission):
            evaluator.validate_schedules(schedules, self.workloads)

    def test_relabel_preserves_transaction_shapes(self):
        relabeled, _module = evaluator.relabel_workloads(self.workloads)
        for original, changed in zip(self.workloads, relabeled):
            before = json.loads(original)
            after = json.loads(changed)
            self.assertEqual(list(after), [f"txn{i}" for i in range(100)])
            shape = lambda value: tuple(op[0] if op != "*" else "*"
                                        for op in value.split(" "))
            self.assertEqual(sorted(map(shape, before.values())),
                             sorted(map(shape, after.values())))


if __name__ == "__main__":
    unittest.main()
