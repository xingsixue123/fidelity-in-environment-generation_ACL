"""Small end-to-end checks; run with a Python that has numpy installed."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


SPEC = Path(os.environ.get("TXN_SPEC", "<data>/spec"))
BASE = (SPEC / "initial_program.py").read_text()
BEFORE, rest = BASE.split("# EVOLVE-BLOCK-START\n", 1)
_, AFTER = rest.split("# EVOLVE-BLOCK-END\n", 1)
EVALUATOR = Path(__file__).with_name("evaluator.py")


def check(block, valid, reason_fragment=None, outside=None):
    source = (BEFORE + "# EVOLVE-BLOCK-START\n" + block +
              "# EVOLVE-BLOCK-END\n" + AFTER)
    if outside:
        source = source.replace("import random\n", outside + "\nimport random\n", 1)
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "initial_program.py"
        path.write_text(source)
        run = subprocess.run([sys.executable, str(EVALUATOR), str(path)],
                             text=True, capture_output=True, timeout=30,
                             env={**os.environ, "TXN_SPEC": str(SPEC)})
        assert run.returncode == 0, run.stderr
        assert len(run.stdout.splitlines()) == 1, run.stdout
        result = json.loads(run.stdout)
        assert result["valid"] is valid, result
        if valid:
            assert result["total_makespan"] > 0, result
            assert result["score"] == 1_000_000 / (1 + result["total_makespan"]), result
        else:
            assert result["score"] is None and result["total_makespan"] is None, result
        if reason_fragment:
            assert reason_fragment in result["reason"], result
        print(result)


IDENTITY = "def get_best_schedule(workload, num_seqs):\n    return 0, list(range(workload.num_txns))\n\n"
check(IDENTITY, True)
check(IDENTITY, False, "outside", outside="x = 1")
check("def get_best_schedule(workload, num_seqs):\n    return 0, [0] * workload.num_txns\n\n",
      False, "permutation")
check("from txn_simulator import Workload\nWorkload.get_opt_seq_cost = lambda self, seq: 0\n" + IDENTITY,
      False, "reported total")
