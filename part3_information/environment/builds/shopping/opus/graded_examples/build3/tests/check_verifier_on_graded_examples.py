import json, sys, os, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import verifier
SPEC='<data>/spec'
exs=[json.loads(l) for l in open(SPEC+'/graded_examples.jsonl')]
bad=0; tmax=0
for e in exs:
    t0=time.time()
    v=verifier.verify(e['task_id'],e['pre'],e['post'],e['trace'],e['answer'])
    tmax=max(tmax,time.time()-t0)
    if v!=e['reference_verdict']:
        bad+=1
        print('MISMATCH',e['example_id'],e['task_id'],'ref',e['reference_verdict'],'mine',v)
        if e['task_id'].startswith('UT'):
            # explain
            print('   audit:', verifier._audit(e['pre'],e['post'],e['trace'],verifier.Allow()) [:6])
print('mismatches',bad,'of',len(exs),'max time %.3fs'%tmax)
