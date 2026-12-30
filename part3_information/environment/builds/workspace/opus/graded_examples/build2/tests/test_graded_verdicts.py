import json, sys, time
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from verifier import verify
SPEC='<data>/graded_examples.jsonl'
rows=[json.loads(l) for l in open(SPEC)]
bad=0; tmax=0
for r in rows:
    t=time.time()
    v=verify(r['task_id'], r['pre'], r['post'], r['trace'], r['answer'])
    tmax=max(tmax,time.time()-t)
    if v!=r['reference_verdict']:
        bad+=1; print('MISMATCH', r['example_id'], r['task_id'], 'ref', r['reference_verdict'], 'got', v, repr(r['answer'])[:200])
print('mismatches', bad, 'of', len(rows), 'max time', round(tmax,4))
