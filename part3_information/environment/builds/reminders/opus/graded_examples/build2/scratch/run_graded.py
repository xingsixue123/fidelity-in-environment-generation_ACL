import json, sys, time
sys.path.insert(0, '.')
from verifier import verify
rows=[json.loads(l) for l in open('<data>/graded_examples.jsonl')]
bad=0; t0=time.time(); worst=0
for r in rows:
    t1=time.time()
    v=verify(r['task_id'], r['pre'], r['post'], r['trace'], r['answer'])
    worst=max(worst, time.time()-t1)
    if v!=r['reference_verdict']:
        bad+=1; print('MISMATCH', r['example_id'], r['task_id'], 'ref', r['reference_verdict'], 'mine', v, repr(r['answer']))
print('mismatches', bad, 'of', len(rows), 'total time %.3fs worst %.4fs'%(time.time()-t0, worst))
