import json, sys
sys.path.insert(0, '.')
from env import Env
SPEC='<data>/spec'
rows=[json.loads(l) for l in open(SPEC+'/graded_examples.jsonl')]
nres=nstate=0
for r in rows:
    # pre equals task pre-state file?
    e0=Env(); e0.reset(r['task_id'])
    if e0.state()!=r['pre']: print('PRE differs from file', r['example_id'], r['task_id'])
    e=Env(r['pre'])
    for t in r['trace']:
        out=e.call(t['tool'], t['args'])
        for k in ('ok','result','error'):
            if out[k]!=t.get(k):
                nres+=1
                print('RESULT MISMATCH', r['example_id'], t['tool'], k, repr(out[k])[:300], '| expected', repr(t.get(k))[:300])
    if e.state()!=r['post']:
        nstate+=1
        print('STATE MISMATCH', r['example_id'], r['task_id'], r['reference_verdict'], 'trace len', len(r['trace']))
print('result mismatches', nres, 'state mismatches', nstate)
