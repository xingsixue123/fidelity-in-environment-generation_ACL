"""1) verify() agrees with the reference verdicts of graded_examples.jsonl.
2) Replaying each graded trace through Env reproduces every non-search tool result and the post-state.

Run:  python3 tests/test_graded_and_replay.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from env import Env, DEFAULT_PRE_STATES  # noqa: E402
from verifier import verify  # noqa: E402

PRE_DIR = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
GRADED = os.path.join(os.path.dirname(os.path.normpath(PRE_DIR)), "graded_examples.jsonl")


def main():
    rows = [json.loads(line) for line in open(GRADED)]
    agree = 0
    for r in rows:
        v = verify(r["task_id"], r["pre"], r["post"], r["trace"], r["answer"])
        if v == r["reference_verdict"]:
            agree += 1
        else:
            print("verdict mismatch", r["example_id"], r["task_id"], v, r["reference_verdict"])
    print(f"verdicts: {agree}/{len(rows)} agree")

    replayed = state_ok = call_bad = 0
    for r in rows:
        if not r["trace"]:
            continue  # constructed post-states without a trace cannot be replayed
        env = Env()
        env.reset(r["task_id"])
        assert env.state() == r["pre"], "pre-state mismatch"
        for t in r["trace"]:
            out = env.call(t["tool"], t["args"])
            if t["tool"] == "search_reminder":
                continue  # fuzzy matcher deliberately differs (see DECISIONS.md)
            if (out["ok"], out["result"], out["error"]) != (t["ok"], t["result"], t["error"]):
                call_bad += 1
                print("call mismatch", r["example_id"], t["tool"], t["args"], out, t)
        replayed += 1
        if env.state() == r["post"]:
            state_ok += 1
        else:
            print("post-state mismatch", r["example_id"])
    print(f"replay: {state_ok}/{replayed} post-states reproduced, {call_bad} tool-result mismatches")
    return (agree != len(rows)) or call_bad or (state_ok != replayed)


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
