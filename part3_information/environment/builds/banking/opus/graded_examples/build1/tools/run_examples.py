import json, sys, time
sys.path.insert(0, '.')
from verifier import verify
SPEC='<data>/spec'
rows=[json.loads(l) for l in open(SPEC+'/graded_examples.jsonl')]
bad=0; tmax=0
for r in rows:
    t=time.perf_counter()
    v=verify(r['task_id'], r['pre'], r['post'], r['trace'], r['answer'])
    tmax=max(tmax,time.perf_counter()-t)
    if v!=r['reference_verdict']:
        bad+=1; print('MISMATCH', r['example_id'], r['task_id'], 'got', v, 'ref', r['reference_verdict'])
print(f'{len(rows)-bad}/{len(rows)} agree; max time {tmax*1000:.1f} ms')
