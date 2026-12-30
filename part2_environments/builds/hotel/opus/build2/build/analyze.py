import sys, json, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import verifier as v
from env import Env, interaction_dt
def conds(rule, s, a, now, out):
    if rule[0] == 'COND':
        out.append((rule[1] + ('' if not rule[2] else str(rule[2])), v.eval_rule(rule, s, a, now)))
    else:
        sub = []
        for r in rule[1]: conds(r, s, a, now, sub)
        if rule[0] == 'ANY': out.append(('ANY' + str(sub), v.eval_rule(rule, s, a, now)))
        else: out.extend(sub)
only = sys.argv[1] if len(sys.argv) > 1 else ''
for tid, t in v.TASKS.items():
    if not tid.startswith(only): continue
    e = Env(); e.reset(tid); pre = e.state()
    now = interaction_dt(pre)
    out = []; conds(v._RULES[tid], pre, t['args'], now, out)
    should = v.sop_satisfied(tid, pre, t['args'])
    sim = Env(pre); r = sim.call(t['action'], t['args'])
    fails = [c for c, ok in out if not ok]
    print(f"{tid:28s} {pre['interaction_time']} should={should!s:5} replay={str(r['result'])[:60]!s:12} fails={fails}")
