import json, sys, time
from _common import load_examples
from verifier import verify
rows=load_examples()
bad=0; tmax=0
for r in rows:
    t=time.time(); v=verify(r['task_id'], r['pre'], r['post'], r['trace'], r['answer']); dt=time.time()-t; tmax=max(tmax,dt)
    if v!=r['reference_verdict']:
        bad+=1; print('MISMATCH', r['example_id'], r['task_id'], 'mine', v, 'ref', r['reference_verdict'])
print('mismatches', bad, 'of', len(rows), 'max time %.3fs'%tmax)
