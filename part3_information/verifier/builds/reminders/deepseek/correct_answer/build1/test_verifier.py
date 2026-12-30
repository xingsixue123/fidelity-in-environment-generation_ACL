import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier as V

SPEC = "<data>/spec"
REFS = "<data>/correct_answers"

PRE = json.load(open(os.path.join(SPEC, "pre_states/state_000.json")))
TASKS = {t["task_id"] for t in json.load(open(os.path.join(SPEC, "tasks.json")))}


def make_trace(task_id, calls):
    trace = []
    for i, c in enumerate(calls):
        tool = c["tool"]
        args = c.get("args", {})
        ok, result, error = True, None, None
        if tool == "add_reminder":
            ts = args.get("reminder_timestamp")
            if not isinstance(ts, (int, float)):
                ok, error = False, "timestamp must be a number"
            else:
                result = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{task_id}-{i}"))
        elif tool == "modify_reminder":
            result = args.get("reminder_id")
        elif tool == "remove_reminder":
            result = args.get("reminder_id")
        elif tool == "get_current_timestamp":
            result = V._DEFAULT_NOW
        elif tool == "get_current_location":
            result = {"latitude": 37.334606, "longitude": -122.009102}
        trace.append({"tool": tool, "args": args, "ok": ok,
                      "result": result, "error": error})
    return trace


def build_post(trace):
    post = json.loads(json.dumps(PRE))
    if "REMINDER" not in post:
        post["REMINDER"] = {"columns": [], "seed": {}, "new": [], "id_anomalies": []}
    final = V._apply_trace(V._pre_rows(post), trace)
    post["REMINDER"]["seed"] = final
    post["REMINDER"]["new"] = []
    return post


def main():
    failures = []
    for name in sorted(os.listdir(REFS)):
        if not name.endswith(".json"):
            continue
        ref = json.load(open(os.path.join(REFS, name)))
        tid = ref["task_id"]
        trace = make_trace(tid, ref["tool_calls"])
        post = build_post(trace)
        got = V.verify(tid, PRE, post, trace, ref.get("final_answer"))
        print(f"{tid:40s} {got}")
        if got != "PASS":
            failures.append(tid)
    print("FAILURES:", failures)


if __name__ == "__main__":
    main()
