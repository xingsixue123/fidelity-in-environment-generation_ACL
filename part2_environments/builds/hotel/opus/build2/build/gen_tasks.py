"""Regenerates the embedded task table at the end of verifier.py from tasks.json."""
import json, os, pprint, re, sys
SPEC = sys.argv[1]
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARK = "# embedded task table (generated from tasks.json by build/gen_tasks.py)\n# --------------------------------------------------------------------------\n"
tasks = json.load(open(os.path.join(SPEC, "tasks.json")))

def block(instr, action):
    m = re.search(r'\n\* ' + re.escape(action) + r':\n(.*?)(?=\n\* |\n### )', instr, re.S)
    return m.group(1).strip() if m else None

table = {}
for t in tasks:
    action = t["task_id"].split(":")[0]
    b = block(t["assistant_instructions"], action)
    assert b is not None, t["task_id"]
    table[t["task_id"]] = {"action": action, "args": t["user_known_information"], "sop": b}
p = os.path.join(HERE, "verifier.py")
src = open(p).read()
head = src[: src.index(MARK) + len(MARK)]
body = "\nTASKS = " + pprint.pformat(table, width=110, sort_dicts=False) + "\n\n"
body += "_RULES = {_tid: parse_sop(_t[\"sop\"]) for _tid, _t in TASKS.items()}\n"
open(p, "w").write(head + body)
print(len(table))
