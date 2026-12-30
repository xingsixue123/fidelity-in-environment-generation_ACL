"""Offline: build the verifier's task table and splice it into ../verifier.py."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import sop, decide

d = sop.main()
rows = []
for tid, t in d.items():
    S = json.load(open(sop.SPEC + "/pre_states/state_%s.json" % t["state"]))
    R = decide.evaluate(tid, t["info"], t["sop"], S)
    failed = [n for n, ok, _ in R if not ok and "(info)" not in n]
    perform = not failed
    action = tid.split(":")[0]
    reason = "all conditions hold" if perform else "fails: " + ", ".join(failed)
    if action in ("find_booking_info", "show_available_rooms"):
        reason = "lookup"
    rows.append('  %s: %s' % (json.dumps(tid), json.dumps([action, t["info"], perform, reason], sort_keys=True)))
table = "{\n" + ",\n".join(rows) + "\n}"
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "verifier.py")).read()
start = src.index('_TASKS_JSON = r"""') + len('_TASKS_JSON = r"""')
end = src.index('"""', start)
src = src[:start] + "\n" + table + "\n" + src[end:]
open("../verifier.py", "w").write(src)
print(len(rows), sum(1 for r in rows if ', true, ' in r))
