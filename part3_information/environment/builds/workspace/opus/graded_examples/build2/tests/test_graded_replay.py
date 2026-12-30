import json, sys, copy
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from env import Env
SPEC='<data>/graded_examples.jsonl'
rows=[json.loads(l) for l in open(SPEC)]

def canon(x):
    # make participant / recipient order irrelevant (reference uses set order)
    if isinstance(x, dict):
        d={k:canon(v) for k,v in x.items()}
        for k in ('participants',):
            if k in d and isinstance(d[k], list): d[k]=sorted(d[k])
        return d
    if isinstance(x, list):
        return [canon(v) for v in x]
    return x
def canon_state(s):
    s=canon(s)
    for sec,key in (('calendar','new_events'),('inbox','new_emails'),('cloud_drive','new_files'),('inbox','new_trash')):
        s[sec][key]=sorted(s[sec][key], key=lambda v: json.dumps(v, sort_keys=True))
    return s

bad_calls=0; bad_states=[]
env=Env()
for r in rows:
    env.reset(r['task_id'])
    st0=env.state()
    if st0!=r['pre']:
        print('PRE MISMATCH', r['example_id'])
    for t in r['trace']:
        out=env.call(t['tool'], t['args'])
        exp={k:t[k] for k in ('ok','result','error')}
        got={k:out[k] for k in ('ok','result','error')}
        if canon(exp)!=canon(got):
            bad_calls+=1
            print('CALL MISMATCH', r['example_id'], t['tool'], json.dumps(t['args'])[:150])
            print('   exp', json.dumps(exp)[:400]); print('   got', json.dumps(got)[:400])
    if canon_state(env.state())!=canon_state(r['post']):
        bad_states.append((r['example_id'], r['task_id'], r['reference_verdict'], len(r['trace'])))
print('call results differing from the recorded trace:', bad_calls)
# Post-states can only differ for hand-tampered episodes (state edited with no trace), all graded FAIL.
expected_only = all(v == 'FAIL' and n == 0 for _, _, v, n in bad_states)
print('post-states not reproduced by replay:', len(bad_states), '(all are tampered empty-trace FAIL examples: %s)' % expected_only)
sys.exit(0 if bad_calls == 0 and expected_only else 1)
