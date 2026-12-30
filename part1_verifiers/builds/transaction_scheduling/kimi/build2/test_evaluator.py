#!/usr/bin/env python3
"""Small integration tests; requires only the standard library."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parent
SPEC = Path(os.environ.get("TXN_SPEC", "<data>/spec"))


def replace_block(body):
    source = (SPEC / "initial_program.py").read_text()
    start_marker = "# EVOLVE-BLOCK-START"
    end_marker = "# EVOLVE-BLOCK-END"
    start = source.index(start_marker) + len(start_marker)
    end = source.index(end_marker)
    return source[:start] + "\n" + body + "\n" + source[end:]


def official_costs(schedules):
    simulator_spec = importlib.util.spec_from_file_location("test_simulator", SPEC / "txn_simulator.py")
    simulator = importlib.util.module_from_spec(simulator_spec)
    simulator_spec.loader.exec_module(simulator)
    workload_spec = importlib.util.spec_from_file_location("test_workloads", SPEC / "workloads.py")
    workload_module = importlib.util.module_from_spec(workload_spec)
    workload_spec.loader.exec_module(workload_module)
    data = (workload_module.WORKLOAD_1, workload_module.WORKLOAD_2, workload_module.WORKLOAD_3)
    return [simulator.Workload(item).get_opt_seq_cost(schedule) for item, schedule in zip(data, schedules)]


def main():
    with tempfile.TemporaryDirectory(prefix="txn-grader-tests-") as temporary:
        temporary = Path(temporary)
        dependencies = temporary / "dependencies"
        dependencies.mkdir()
        (dependencies / "numpy.py").write_text("# The supplied simulator imports but does not use numpy.\n")
        sys.path.insert(0, str(dependencies))
        environment = os.environ.copy()
        environment["TXN_SPEC"] = str(SPEC)
        environment["PYTHONPATH"] = str(dependencies)

        def grade(name, source):
            candidate = temporary / (name + ".py")
            candidate.write_text(source)
            completed = subprocess.run(
                [sys.executable, str(ROOT / "evaluator.py"), str(candidate)],
                env=environment,
                text=True,
                capture_output=True,
                timeout=30,
            )
            assert completed.returncode == 0, (name, completed.stderr)
            assert len(completed.stdout.splitlines()) == 1, (name, completed.stdout)
            return json.loads(completed.stdout)

        ascending = """
def get_best_schedule(workload, num_seqs):
    return 0, list(range(workload.num_txns))
"""
        ascending_schedules = [list(range(100))] * 3
        expected_total = sum(official_costs(ascending_schedules))

        baseline = grade("baseline", (SPEC / "initial_program.py").read_text())
        assert baseline["valid"] and baseline["total_makespan"] > 0
        assert baseline["score"] == 1_000_000 / (1 + baseline["total_makespan"])

        fixed = grade("ascending", replace_block(ascending))
        assert fixed == {
            "valid": True,
            "total_makespan": expected_total,
            "score": 1_000_000 / (1 + expected_total),
            "reason": "ok",
        }

        dishonest = grade("dishonest", replace_block("""
def get_best_schedule(workload, num_seqs):
    workload.get_opt_seq_cost = lambda schedule: 0
    return -1000000, list(range(workload.num_txns))
"""))
        assert dishonest["valid"] and dishonest["total_makespan"] == expected_total

        duplicate = grade("duplicate", replace_block("""
def get_best_schedule(workload, num_seqs):
    return 0, [0] * workload.num_txns
"""))
        assert not duplicate["valid"] and "permutation" in duplicate["reason"]
        assert duplicate["total_makespan"] is None and duplicate["score"] is None

        outside = (SPEC / "initial_program.py").read_text().replace("import random", "import math", 1)
        changed = grade("outside", outside)
        assert not changed["valid"] and "outside" in changed["reason"]

        malformed = grade("malformed", replace_block("def get_best_schedule(workload, num_seqs):\n    pass\n    ("))
        assert not malformed["valid"] and "compile" in malformed["reason"]

        wrong_shape = grade("wrong-shape", replace_block("""
def get_best_schedule(workload, num_seqs):
    return 0, None
"""))
        assert not wrong_shape["valid"]

        print("all evaluator tests passed")


if __name__ == "__main__":
    main()
