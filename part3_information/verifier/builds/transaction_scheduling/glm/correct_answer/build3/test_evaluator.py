#!/usr/bin/env python3

import json
import os
import pathlib
import shutil
import subprocess
import tempfile


FAKE_SIMULATOR = '''\
import json


class Workload:
    def __init__(self, workload_json):
        self.workload = list(json.loads(workload_json).values())
        self.txns = [[("r", str(index), 1, 1)] for index in range(len(self.workload))]
        self.num_txns = len(self.txns)
        self.debug = False

    def get_opt_seq_cost(self, sequence):
        return sum((position + 1) for position in sequence)
'''

FAKE_WORKLOADS = '''\
WORKLOAD_1 = '{"txn0":"r-0", "txn1":"r-0", "txn2":"r-0"}'
WORKLOAD_2 = '{"txn0":"r-0", "txn1":"r-0", "txn2":"r-0", "txn3":"r-0"}'
WORKLOAD_3 = '{"txn0":"r-0", "txn1":"r-0"}'
'''


def _prepare_spec(root):
    spec = root / "spec"
    spec.mkdir()
    original = pathlib.Path(__file__).with_name("reference_initial.py")
    candidate = root / "initial_program.py"
    subprocess.run(["cp", str(original), str(candidate)], check=True)
    shutil.copy2(candidate, spec / "initial_program.py")
    (spec / "TASK.md").write_text("test", encoding="utf-8")
    (spec / "txn_simulator.py").write_text(FAKE_SIMULATOR, encoding="utf-8")
    (spec / "workloads.py").write_text(FAKE_WORKLOADS, encoding="utf-8")
    return spec, candidate


def _run(spec, candidate):
    environment = os.environ.copy()
    environment["TXN_SPEC"] = str(spec)
    return subprocess.run(
        ["python3", str(pathlib.Path(__file__).with_name("evaluator.py")), str(candidate)],
        env=environment,
        text=True,
        capture_output=True,
        check=False,
    )


def main():
    with tempfile.TemporaryDirectory() as temporary_directory:
        root = pathlib.Path(temporary_directory)
        spec, candidate = _prepare_spec(root)
        result = _run(spec, candidate)
        assert result.returncode == 0, result.stderr
        parsed = json.loads(result.stdout)
        assert parsed["valid"] is True, parsed
        assert parsed["total_makespan"] > 0, parsed
        assert parsed["score"] == 1_000_000 / (1 + parsed["total_makespan"]), parsed

        modified = root / "modified.py"
        modified.write_text(candidate.read_text(encoding="utf-8") + "\n\nimport os\n", encoding="utf-8")
        result = _run(spec, modified)
        assert result.returncode == 0, result.stderr
        parsed = json.loads(result.stdout)
        assert parsed["valid"] is False, parsed
        assert parsed["total_makespan"] is None and parsed["score"] is None, parsed

    print("all tests passed")


if __name__ == "__main__":
    main()
