#!/usr/bin/env python3
"""Smoke tests for evaluator.py. Set TXN_SPEC to a spec directory to run."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def run_eval(spec_dir, candidate_path):
    env = os.environ.copy()
    env["TXN_SPEC"] = str(spec_dir)
    result = subprocess.run(
        [sys.executable, str(Path(__file__).parent / "evaluator.py"), str(candidate_path)],
        capture_output=True,
        text=True,
        env=env,
    )
    return json.loads(result.stdout.strip()), result.returncode


def main():
    spec = Path(os.environ.get("TXN_SPEC", ""))
    if not spec.is_dir():
        print("SKIP: set TXN_SPEC to a valid spec directory", file=sys.stderr)
        return

    here = Path(__file__).parent

    out, _ = run_eval(spec, spec / "initial_program.py")
    assert out["valid"] is True, f"original program rejected: {out}"
    assert out["score"] is not None and out["total_makespan"] is not None
    assert len(out["workload_makespans_by_run"]) == 3
    assert len(out["seconds_per_run"]) == 4
    assert "relabeled_to_official_ratio" in out
    assert out["relabeled_to_official_ratio"] <= 1.10
    print("PASS: original program valid")

    original = (spec / "initial_program.py").read_bytes()
    modified = original.replace(b"def get_random_costs():", b"def get_random_costsX():", 1)
    if modified != original:
        with tempfile.TemporaryDirectory() as tmp:
            candidate = Path(tmp) / "bad.py"
            candidate.write_bytes(modified)
            out, _ = run_eval(spec, candidate)
            assert out["valid"] is False, f"modification accepted: {out}"
            assert "modified" in out["reason"].lower()
        print("PASS: outside-block modification rejected")

    env = os.environ.copy()
    env["TXN_SPEC"] = str(spec)
    result = subprocess.run(
        [sys.executable, str(here / "evaluator.py")],
        capture_output=True,
        text=True,
        env=env,
    )
    out = json.loads(result.stdout.strip())
    assert out["valid"] is False and "usage" in out["reason"].lower()
    print("PASS: usage error handled")

    env = os.environ.copy()
    env.pop("TXN_SPEC", None)
    result = subprocess.run(
        [sys.executable, str(here / "evaluator.py"), str(spec / "initial_program.py")],
        capture_output=True,
        text=True,
        env=env,
    )
    out = json.loads(result.stdout.strip())
    assert out["valid"] is False and "TXN_SPEC" in out["reason"]
    print("PASS: missing TXN_SPEC handled")

    print("All tests passed.")


if __name__ == "__main__":
    main()
