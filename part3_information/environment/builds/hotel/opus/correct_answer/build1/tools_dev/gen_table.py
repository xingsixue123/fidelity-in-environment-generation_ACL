"""Generate the embedded task table for verifier.py from the spec (dev-time only)."""
import json, sys, re, pprint
sys.path.insert(0, 'tools_dev')
from readings import R, params, AMBIGUOUS
SPEC='<data>/spec/'
tasks=json.load(open(SPEC+'tasks.json'))

def action_block(instructions, action):
    part = instructions.split("### Actions with Constraints:", 1)[1].split("### Internal Verification Functions:", 1)[0]
    for chunk in re.split(r"\n\* ", "\n" + part):
        name, sep, body = chunk.partition(":\n")
        if sep and name.strip() == action:
            return body.strip()
    raise SystemExit('no block '+action)

blocks = []
table = {}
for x in tasks:
    tid = x['task_id']; act = tid.split(':')[0]
    b = action_block(x['assistant_instructions'], act)
    if b not in blocks: blocks.append(b)
    ent = {"c": blocks.index(b), "k": x['user_known_information']}
    if tid in R:
        ent["alt"] = [params(tid, x['user_known_information'])]
    if tid in AMBIGUOUS:
        ent["amb"] = True
    table[tid] = ent
out = ("# --- generated from spec/tasks.json by tools_dev/gen_table.py: SOP constraint blocks of the target action ---\n"
       "CONSTRAINT_BLOCKS = " + pprint.pformat(blocks, width=120) + "\n\n"
       "# task id -> c: index into CONSTRAINT_BLOCKS, k: user_known_information,\n"
       "#            alt: alternative parameter readings taken from the user_prompt text when it conflicts with k,\n"
       "#            amb: request text contradicts k without a complete alternative (no change is acceptable too)\n"
       "TASKS = " + pprint.pformat(table, width=120, sort_dicts=False) + "\n")
import os
vp = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'verifier.py')
code = open(vp).read()
marker = '# --- generated from spec/tasks.json'
code = code[:code.index(marker)] if marker in code else code + '\n\n'
open(vp, 'w').write(code + out)
print(len(table), len(blocks), len(out))
