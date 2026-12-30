"""Replay solution files (one JSON per task: task_id, tool_calls, final_answer)
through env.Env and grade them with verifier.verify.

Usage: python3 tests/run_refs.py [answers_dir] [-v]
"""
import glob
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import env  # noqa: E402
import verifier  # noqa: E402

REF = "<data>/correct_answers"


def run(sol):
    e = env.Env()
    e.reset(sol["task_id"])
    pre = e.state()
    trace = [e.call(c.get("tool"), c.get("args")) for c in sol.get("tool_calls") or []]
    post = e.state()
    t0 = time.perf_counter()
    v = verifier.verify(sol["task_id"], pre, post, trace, sol.get("final_answer"))
    return v, time.perf_counter() - t0, pre, post, trace


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    verbose = "-v" in sys.argv
    d = args[0] if args else REF
    files = sorted(glob.glob(os.path.join(d, "*.json")))
    fails, slowest = [], 0.0
    for f in files:
        sol = json.load(open(f, encoding="utf-8"))
        v, dt, pre, post, trace = run(sol)
        slowest = max(slowest, dt)
        task = verifier.TASKS[sol["task_id"]]
        allowed = verifier.sop_allows(task, pre) if task["action"] not in ("find_booking_info", "show_available_rooms") else None
        did = any(t["tool"] == task["action"] and t["ok"] and t["result"] not in (False, None) for t in trace)
        if v != "PASS" or verbose:
            print(sol["task_id"], v, "sop_allows=", allowed, "did=", did,
                  verifier.explain(sol["task_id"], pre) if allowed is not None else "")
        if v != "PASS":
            fails.append(sol["task_id"])
    print(f"{len(files) - len(fails)}/{len(files)} PASS; slowest verify {slowest*1000:.1f} ms")


if __name__ == "__main__":
    main()
