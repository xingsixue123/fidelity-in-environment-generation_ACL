import json, sys, copy
from _common import load_examples, diff
import env as E
rows=load_examples()
nres=nstate=0
for r in rows:
    e=E.Env(); e.reset(r['task_id'])
    if e.state()!=r['pre']:
        print(r['example_id'], 'PRE MISMATCH', diff(e.state(), r['pre'], '', [])[:3])
        e._s=copy.deepcopy(r['pre'])
    bad=[]
    for t in r['trace']:
        out=e.call(t['tool'], t['args'])
        if (out['ok'], out['result'], out['error'])!=(t['ok'], t['result'], t['error']):
            bad.append((t['tool'], t['args'], 'GOT', out['ok'], json.dumps(out['result'])[:200], out['error'], 'EXP', t['ok'], json.dumps(t['result'])[:200], t['error']))
    d=diff(e.state(), r['post'], '', []) if r['trace'] else []  # empty-trace examples are hand-constructed post states
    if bad:
        nres+=1
        print('##', r['example_id'], r['task_id'], r['reference_verdict'], 'RESULT MISMATCH')
        for b in bad: print('   ', b)
    if d:
        nstate+=1
        print('##', r['example_id'], r['task_id'], r['reference_verdict'], 'STATE DIFF (mine -> ref)')
        for x in d[:8]: print('   ', x[:300])
print('real-trace examples replayed: result mismatches', nres, '| post-state mismatches', nstate)
