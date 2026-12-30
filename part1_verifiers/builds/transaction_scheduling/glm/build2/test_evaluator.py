#!/usr/bin/env python3

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


EXPECTED_KEYS = {"valid", "total_makespan", "score", "reason"}


def write_candidate(temp_dir, name, source):
    path = Path(temp_dir) / name
    path.write_text(source, encoding="utf-8")
    return path


def run_evaluator(candidate_path):
    return subprocess.run(
        [sys.executable, "evaluator.py", str(candidate_path)],
        env={**os.environ, "TXN_SPEC": SPEC_DIR},
        text=True,
        capture_output=True,
        timeout=610,
        check=False,
    )


def assert_result(result, valid):
    assert result.returncode == 0, (result.returncode, result.stderr)
    lines = result.stdout.splitlines()
    assert len(lines) == 1, result.stdout
    output = json.loads(lines[0])
    assert set(output) == EXPECTED_KEYS
    assert output["valid"] is valid
    if valid:
        assert isinstance(output["total_makespan"], int)
        assert output["score"] == 1_000_000 / (1 + output["total_makespan"])
    else:
        assert output["total_makespan"] is None
        assert output["score"] is None
    return output


if len(sys.argv) != 2:
    raise SystemExit("usage: python3 test_evaluator.py /path/to/spec")

SPEC_DIR = sys.argv[1]
original_source = (Path(SPEC_DIR) / "initial_program.py").read_text(encoding="utf-8")
start_marker = "# EVOLVE-BLOCK-START"
end_marker = "# EVOLVE-BLOCK-END"
start_index = original_source.index(start_marker)
end_index = original_source.index(end_marker)

with tempfile.TemporaryDirectory() as temp_dir:
    baseline_path = write_candidate(temp_dir, "baseline.py", original_source)
    baseline_result = run_evaluator(baseline_path)
    baseline_output = assert_result(baseline_result, True)

    modified_source = original_source.replace(
        "import random", "import random  # outside the evolve block"
    )
    modified_path = write_candidate(temp_dir, "modified.py", modified_source)
    modified_output = assert_result(run_evaluator(modified_path), False)
    assert modified_output["reason"] == "code outside EVOLVE-BLOCK was modified"

    bad_block = (
        "\ndef get_best_schedule(workload, num_seqs):\n"
        "    schedule = list(range(workload.num_txns))\n"
        "    return workload.get_opt_seq_cost(schedule) + 1, schedule\n\n"
    )
    bad_source = (
        original_source[:start_index]
        + start_marker
        + bad_block
        + end_marker
        + original_source[end_index + len(end_marker):]
    )
    bad_path = write_candidate(temp_dir, "bad_makespan.py", bad_source)
    bad_output = assert_result(run_evaluator(bad_path), False)
    assert bad_output["reason"] == "returned makespan does not match the cost model"

print("all evaluator tests passed")
