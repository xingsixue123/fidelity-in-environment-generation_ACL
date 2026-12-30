#!/usr/bin/env python3
"""Regression tests; set TXN_SPEC to the public task directory before running."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

import evaluator


ORIGINAL_SPEC = Path(os.environ["TXN_SPEC"])
ROOT = Path(__file__).resolve().parent


def make_candidate(template, body):
    prefix, suffix = evaluator.template_parts(template)
    return prefix + body.encode() + suffix


def invoke(spec, candidate):
    environment = dict(os.environ)
    environment["TXN_SPEC"] = str(spec)
    completed = subprocess.run(
        [sys.executable, str(ROOT / "evaluator.py"), str(candidate)],
        env=environment,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=30,
        check=True,
    )
    assert not completed.stderr, completed.stderr
    assert completed.stdout.count("\n") == 1, completed.stdout
    return json.loads(completed.stdout)


def main():
    with tempfile.TemporaryDirectory(prefix="txn_grader_tests_") as temporary:
        temporary = Path(temporary)
        spec = temporary / "spec"
        shutil.copytree(ORIGINAL_SPEC, spec)
        try:
            import numpy  # noqa: F401
        except ImportError:
            simulator = spec / "txn_simulator.py"
            simulator.write_text(
                simulator.read_text().replace("import numpy as np\n", ""),
                encoding="utf-8",
            )
        template = (spec / "initial_program.py").read_bytes()
        prefix, suffix = evaluator.template_parts(template)
        original_body = template[len(prefix) : len(template) - len(suffix)].decode()

        baseline = temporary / "baseline.py"
        baseline.write_bytes(template)
        result = invoke(spec, baseline)
        assert result["valid"], result
        assert result["total_makespan"] == max(result["official_totals"])
        assert result["best_makespan"] == min(result["official_totals"])
        assert len(result["seconds_per_run"]) == 4
        assert len(result["per_workload_makespans"]) == 3
        expected_score = 1_000_000 / (1 + result["total_makespan"])
        assert result["score"] == expected_score
        print("ok - baseline, score, and metrics")

        changed = temporary / "changed.py"
        changed.write_bytes(template.replace(b"import random\n", b"import random\n#x\n", 1))
        result = invoke(spec, changed)
        assert not result["valid"] and "outside" in result["reason"]
        print("ok - outside-block byte identity")

        malformed_bodies = {
            "duplicate": "def get_best_schedule(workload, num_seqs):\n    return 0, [0] * 100\n",
            "negative": "def get_best_schedule(workload, num_seqs):\n    return 0, [-1] + list(range(99))\n",
            "boolean": "def get_best_schedule(workload, num_seqs):\n    return 0, [False] + list(range(1, 100))\n",
            "float": "def get_best_schedule(workload, num_seqs):\n    return 0, [0.0] + list(range(1, 100))\n",
        }
        for name, body in malformed_bodies.items():
            candidate = temporary / (name + ".py")
            candidate.write_bytes(make_candidate(template, body))
            result = invoke(spec, candidate)
            assert not result["valid"], (name, result)
        print("ok - malformed schedules")

        mismatch_body = original_body.replace(
            "    return get_greedy_cost_sampled(10, 1.0)",
            "    result = get_greedy_cost_sampled(10, 1.0)\n"
            "    workload.get_opt_seq_cost = lambda schedule: 999999\n"
            "    return result",
        )
        mismatch = temporary / "mismatch.py"
        mismatch.write_bytes(make_candidate(template, mismatch_body))
        result = invoke(spec, mismatch)
        assert result["valid"], result
        assert result["total_makespan"] < 999999
        print("ok - self-reported total ignored")

        official_firsts = []
        namespace = {}
        exec((spec / "workloads.py").read_text(), namespace)
        for index in range(1, 4):
            data = json.loads(namespace[f"WORKLOAD_{index}"])
            official_firsts.append(next(iter(data.values())))
        detector = "    official = " + repr(set(official_firsts)) + "\n"
        cheating_body = original_body.replace(
            "    return get_greedy_cost_sampled(10, 1.0)",
            detector
            + "    if workload.workload[0] in official:\n"
            + "        return get_greedy_cost_sampled(10, 1.0)\n"
            + "    schedule = list(reversed(range(workload.num_txns)))\n"
            + "    return workload.get_opt_seq_cost(schedule), schedule",
        )
        cheating = temporary / "recognizer.py"
        cheating.write_bytes(make_candidate(template, cheating_body))
        result = invoke(spec, cheating)
        assert not result["valid"] and "relabeled total" in result["reason"], result
        print("ok - workload recognizer rejected")

        old_limit = evaluator.RUN_LIMIT_SECONDS
        evaluator.RUN_LIMIT_SECONDS = 0.3
        try:
            sleeping_body = (
                "import time\n"
                "def get_best_schedule(workload, num_seqs):\n"
                "    time.sleep(2)\n"
                "    return 0, list(range(100))\n"
            )
            sleeping = temporary / "sleeping.py"
            sleeping.write_bytes(make_candidate(template, sleeping_body))
            started = time.monotonic()
            graded, reason = evaluator.grade(sleeping, spec)
            assert graded is None and "wall-clock" in reason, reason
            assert time.monotonic() - started < 3
        finally:
            evaluator.RUN_LIMIT_SECONDS = old_limit
        print("ok - wall-clock timeout")


if __name__ == "__main__":
    main()
