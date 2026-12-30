"""Print, per task, whether the target action must be performed and which conditions fail."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import verifier as V
from env import Env, TASK_TO_FILE, DEFAULT_PRE_STATES

def pre_of(tid):
    return json.load(open(os.path.join(DEFAULT_PRE_STATES, TASK_TO_FILE[tid])))

def explain(tid):
    t = V._TASKS[tid]; pre = pre_of(tid); S = V._S(pre); k = t['known']; a = t['action']
    fails = []
    for c in t['conds']:
        if not V._cond(c, S, k, a):
            fails.append(c['t'] if c['t'] != 'ANY' else 'ANY(' + ','.join(x['t'] for x in c['of']) + ')')
    feas = V._feasible(a, S, k) if a not in V.LOOKUP_ACTIONS else True
    # literal AVAIL for modify
    lit = None
    if a == 'modify_reservation':
        lit = bool(S.free_rooms(k.get('room_type'), V._nights(k.get('check_in_date'), k.get('check_out_date'))))
    return (not fails and feas), fails, feas, lit

if __name__ == '__main__':
    from collections import Counter
    c = Counter()
    for tid in V._TASKS:
        perf, fails, feas, lit = explain(tid)
        a = V._TASKS[tid]['action']
        c[(a, perf)] += 1
        extra = ''
        if lit is not None:
            gb = 'AVAIL' not in fails
            if lit != gb: extra = ' **AVAIL literal=%s giveback=%s' % (lit, gb)
        print(tid, 'PERFORM' if perf else 'decline', fails, '' if feas else 'INFEASIBLE', extra)
    for k in sorted(c): print(k, c[k])
