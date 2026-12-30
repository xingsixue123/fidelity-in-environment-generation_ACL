"""Replay solver answer files (one JSON per task) through Env and grade them with verifier.verify.

usage: python3 tests/run_refs.py [ANSWER_DIR]
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from env import Env  # noqa: E402
from verifier import verify  # noqa: E402

REF = "<data>/correct_answers"


def run(task_id, tool_calls, answer):
    env = Env()
    env.reset(task_id)
    pre = env.state()
    trace = [env.call(tc.get("tool"), tc.get("args", {})) for tc in tool_calls]
    post = env.state()
    t0 = time.perf_counter()
    v = verify(task_id, pre, post, trace, answer)
    return v, trace, time.perf_counter() - t0


def main():
    d = sys.argv[1] if len(sys.argv) > 1 else REF
    bad = 0
    for i in range(40):
        p = os.path.join(d, f"UT{i}.json")
        if not os.path.exists(p):
            continue
        sub = json.load(open(p))
        v, trace, el = run(sub["task_id"], sub.get("tool_calls", []), sub.get("final_answer"))
        errs = [t["error"] for t in trace if not t["ok"]]
        print(f"UT{i:<3} {v}  {el*1000:6.1f}ms  errors={len(errs)} {errs[:2] if errs else ''}")
        bad += v != "PASS"
    print("non-PASS:", bad)


if __name__ == "__main__":
    main()
