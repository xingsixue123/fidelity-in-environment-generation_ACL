"""Run verifier.verify on all graded examples and report agreement with reference_verdict."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from verifier import verify

SPEC = '<data>/spec'
rows = [json.loads(l) for l in open(SPEC + '/graded_examples.jsonl')]
agree = 0; worst = 0.0
for r in rows:
    t0 = time.perf_counter()
    v = verify(r['task_id'], r['pre'], r['post'], r['trace'], r['answer'])
    worst = max(worst, time.perf_counter() - t0)
    if v == r['reference_verdict']:
        agree += 1
    else:
        print('DISAGREE', r['example_id'], r['task_id'], 'ref', r['reference_verdict'], 'mine', v, repr(r['answer'])[:200])
print(f'agree {agree}/{len(rows)}  worst time {worst*1000:.1f} ms')
