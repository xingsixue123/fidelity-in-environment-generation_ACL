"""Grade the blind labelled submissions in tests/blind and report disagreements."""
import glob, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from run_refs import run
agree = dis = 0
for p in sorted(glob.glob(os.path.join(HERE, "blind", "*.json"))):
    s = json.load(open(p))
    v, trace, _ = run(s["task_id"], s.get("tool_calls", []), s.get("final_answer"))
    if v == s.get("expected"):
        agree += 1
    else:
        dis += 1
        errs = [t["error"] for t in trace if not t["ok"]]
        print(f"{os.path.basename(p)}: expected {s.get('expected')} got {v} | {s.get('why')} | errors={errs}")
print(f"agree {agree}, disagree {dis}")
