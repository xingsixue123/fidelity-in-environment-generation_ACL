import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import verifier, env
SPEC = "<data>/spec"
idx = json.load(open(f"{SPEC}/pre_state_index.json"))
for tid, t in verifier.TASKS.items():
    if t["action"] in ("find_booking_info", "show_available_rooms"):
        continue
    e = env.Env(); e.reset(tid); pre = e.state()
    perf, reasons = verifier.decide(tid, pre)
    print(f"{tid:30s} {idx[tid][-8:-5]} {'PERFORM' if perf else 'decline'} {reasons}")
