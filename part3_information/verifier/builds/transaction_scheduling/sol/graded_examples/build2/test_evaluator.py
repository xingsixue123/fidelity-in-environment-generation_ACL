"""Small end-to-end checks for evaluator.py; run with python3 test_evaluator.py."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


SPEC = Path(os.environ.get("TXN_SPEC", "<data>/spec"))
SOURCE = (SPEC / "initial_program.py").read_text()
START = SOURCE.index("# EVOLVE-BLOCK-START")
END = SOURCE.index("# EVOLVE-BLOCK-END")
PREFIX = SOURCE[:START + len("# EVOLVE-BLOCK-START")]
SUFFIX = SOURCE[END:]


def run(source):
    with tempfile.TemporaryDirectory() as tmp:
        candidate = Path(tmp) / "initial_program.py"
        candidate.write_text(source)
        command = [sys.executable, str(Path(__file__).with_name("evaluator.py")), str(candidate)]
        result = subprocess.run(command, capture_output=True, text=True,
                                env={**os.environ, "TXN_SPEC": str(SPEC)}, timeout=30)
        assert result.returncode == 0, result.stderr
        assert len(result.stdout.splitlines()) == 1, result.stdout
        return json.loads(result.stdout)


def make(body):
    return PREFIX + "\n" + body + "\n" + SUFFIX


def main():
    correct = run(make("def get_best_schedule(workload, num_seqs):\n    return 0, list(range(workload.num_txns))"))
    assert correct["valid"] and correct["total_makespan"] > 0, correct

    wrong = run(make("def get_best_schedule(workload, num_seqs):\n    return 0, [0] * workload.num_txns"))
    assert not wrong["valid"] and wrong["score"] is None, wrong

    tampered = run(make("def get_best_schedule(workload, num_seqs):\n    workload.get_opt_seq_cost = lambda seq: 0\n    return -999, list(range(workload.num_txns))"))
    assert tampered["valid"] and tampered["total_makespan"] == correct["total_makespan"], tampered

    outside = run(SOURCE.replace("import random", "import math", 1))
    assert not outside["valid"] and "outside" in outside["reason"], outside
    print("evaluator checks passed")


if __name__ == "__main__":
    main()
