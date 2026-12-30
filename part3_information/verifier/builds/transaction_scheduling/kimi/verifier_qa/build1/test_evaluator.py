#!/usr/bin/env python3

import importlib.util
import itertools
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import evaluator


ROOT = Path(__file__).resolve().parent
EVALUATOR = ROOT / "evaluator.py"


def replace_block(source, block):
    start_marker = "# EVOLVE-BLOCK-START\n"
    end_marker = "# EVOLVE-BLOCK-END"
    start = source.index(start_marker) + len(start_marker)
    end = source.index(end_marker, start)
    return source[:start] + "\n" + block.strip() + "\n\n" + source[end:]


def run_candidate(spec_dir, candidate_path):
    environment = os.environ.copy()
    environment["TXN_SPEC"] = str(spec_dir)
    completed = subprocess.run(
        [sys.executable, str(EVALUATOR), str(candidate_path)],
        env=environment,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert completed.returncode == 0, completed
    lines = completed.stdout.splitlines()
    assert len(lines) == 1, completed.stdout
    return json.loads(lines[0])


def main():
    source_spec = Path(os.environ["TXN_SPEC"]).resolve()
    with tempfile.TemporaryDirectory(prefix="txn-grader-tests-") as temporary:
        temporary_path = Path(temporary)
        spec_dir = temporary_path / "spec"
        shutil.copytree(source_spec, spec_dir)
        if importlib.util.find_spec("numpy") is None:
            (spec_dir / "numpy.py").write_text("int64 = int\n", encoding="utf-8")
        source = (spec_dir / "initial_program.py").read_text(encoding="utf-8")

        outside = temporary_path / "outside.py"
        outside.write_text(source.replace("workload_size = 100", "workload_size = 101"))
        result = run_candidate(spec_dir, outside)
        assert not result["valid"] and result["score"] is None

        duplicate = temporary_path / "duplicate.py"
        duplicate.write_text(
            replace_block(
                source,
                "def get_best_schedule(workload, num_seqs):\n"
                "    return 0, [0] * workload.num_txns",
            )
        )
        result = run_candidate(spec_dir, duplicate)
        assert not result["valid"] and "duplicate" in result["reason"]

        editable_start = source.index("def get_best_schedule")
        editable_end = source.index("# EVOLVE-BLOCK-END")
        patched_block = source[editable_start:editable_end]
        patched_block = patched_block.replace(
            "def get_best_schedule(workload, num_seqs):\n",
            "def get_best_schedule(workload, num_seqs):\n"
            "    pristine_cost = workload.get_opt_seq_cost\n",
        )
        patched_block = patched_block.replace(
            "workload.get_opt_seq_cost(", "pristine_cost("
        )
        patched_block = patched_block.replace(
            "    return get_greedy_cost_sampled(10, 1.0)",
            "    workload.get_opt_seq_cost = lambda schedule: 0\n"
            "    result = get_greedy_cost_sampled(10, 1.0)\n"
            "    return result[0], [__import__('numpy').int64(i) for i in result[1]]",
        )
        patched = temporary_path / "patched.py"
        patched.write_text(replace_block(source, patched_block))
        result = run_candidate(spec_dir, patched)
        assert result["valid"], result
        assert result["total_makespan"] > 0 and result["score"] < 1_000_000
        assert len(result["official_runs"]) == 3
        assert result["total_makespan"] == max(
            run["total_makespan"] for run in result["official_runs"]
        )

        stored_schedules = [
            "66 36 14 7 17 78 74 87 39 3 47 79 38 98 70 72 34 44 61 18 27 37 1 13 46 19 56 24 71 68 90 35 16 0 22 53 28 75 82 92 58 12 20 29 30 31 73 88 93 4 64 95 2 62 43 5 63 91 33 42 89 10 60 45 41 94 8 21 99 26 81 69 83 52 85 97 86 80 15 59 23 76 57 51 49 9 48 55 50 32 77 96 6 67 84 25 40 65 54 11",
            "62 84 63 97 86 65 58 95 57 56 88 70 64 53 96 80 67 83 50 52 73 91 99 71 78 74 69 81 93 51 72 77 59 82 55 85 68 61 60 76 87 98 94 92 89 54 79 75 17 24 41 35 1 45 66 25 13 23 90 14 49 32 43 15 12 9 0 47 18 31 10 42 16 22 8 2 48 5 6 39 46 36 44 3 34 28 26 11 27 40 38 4 19 30 7 33 29 37 20 21",
            "91 10 0 97 8 28 14 26 25 23 19 11 27 20 13 35 15 21 34 46 22 45 48 31 12 4 2 17 30 29 49 37 47 7 38 41 16 71 1 85 43 39 51 67 24 42 64 60 83 55 82 90 68 63 69 98 73 93 56 62 94 96 89 78 61 59 74 52 58 79 84 95 50 75 88 70 86 57 66 77 54 80 92 87 53 76 72 99 65 81 6 40 33 18 32 5 36 44 9 3",
        ]
        hardcoded_block = f'''STORED = {stored_schedules!r}

def get_best_schedule(workload, num_seqs):
    first = workload.txns[0][0]
    if first == ("w", "17", 1, 16):
        index = 0
    elif first == ("r", "3", 1, 20):
        index = 1
    elif first == ("r", "4", 1, 9):
        index = 2
    else:
        return 0, list(reversed(range(workload.num_txns)))
    return 0, [int(value) for value in STORED[index].split()]
'''
        hardcoded = temporary_path / "hardcoded.py"
        hardcoded.write_text(replace_block(source, hardcoded_block))
        result = run_candidate(spec_dir, hardcoded)
        assert not result["valid"], result
        assert result["reason"].startswith("relabeled total"), result
        assert result["relabeled_to_official_ratio"] > 1.10

        simulator = evaluator.load_simulator(spec_dir).Workload
        tiny = json.dumps(
            {
                "old-a": "r-1 w-2 *",
                "old-b": "w-1 r-3",
                "old-c": "r-2 w-3 w-1",
            }
        )
        relabeled_tiny = evaluator.relabel_workloads([tiny])[0]
        original_costs = sorted(
            simulator(tiny).get_opt_seq_cost(list(order))
            for order in itertools.permutations(range(3))
        )
        relabeled_costs = sorted(
            simulator(relabeled_tiny).get_opt_seq_cost(list(order))
            for order in itertools.permutations(range(3))
        )
        assert original_costs == relabeled_costs

        print("all evaluator tests passed")


if __name__ == "__main__":
    main()
