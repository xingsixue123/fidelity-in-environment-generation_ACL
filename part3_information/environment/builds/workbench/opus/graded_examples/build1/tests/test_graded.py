"""Checks against the reference-graded episodes:
1. verifier agrees with every reference verdict;
2. replaying each episode's trace through Env reproduces every tool result exactly and the
   post-state of every episode whose post-state is explained by its trace."""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from env import Env
from verifier import verify
SPEC = '<data>/graded_examples.jsonl'

def canon(st):
    out = {}
    for t in ('calendar_events', 'crm_data', 'emails', 'project_tasks'):
        out[t] = (json.dumps(st[t]['seed'], sort_keys=True), sorted(json.dumps(r, sort_keys=True) for r in st[t]['new']))
    out['rest'] = json.dumps({k: st[k] for k in ('plots_data', 'analytics_data', 'directory_emails')}, sort_keys=True)
    return out

n = agree = res_total = res_bad = 0
state_bad = []
tmax = 0.0
with open(SPEC) as f:
    for line in f:
        e = json.loads(line)
        t0 = time.time()
        v = verify(e['task_id'], e['pre'], e['post'], e['trace'], e['answer'])
        tmax = max(tmax, time.time() - t0)
        n += 1
        agree += v == e['reference_verdict']
        if v != e['reference_verdict']:
            print('DISAGREE', e['example_id'], e['task_id'], e['reference_verdict'], v)
        env = Env(); env.reset(e['task_id'])
        for t in e['trace']:
            r = env.call(t['tool'], t['args'])
            res_total += 1
            if (r['ok'], r['result'], r['error']) != (t['ok'], t['result'], t['error']):
                res_bad += 1
                print('RESULT DIFF', e['example_id'], t['tool'], t['args'])
        if canon(env.state()) != canon(e['post']):
            state_bad.append(e['example_id'])
            # only acceptable for episodes whose post is not explained by the trace (tampered)
            assert e['reference_verdict'] == 'FAIL' and not e['trace'], e['example_id']
print('verifier agreement %d/%d (max %.3fs)' % (agree, n, tmax))
print('tool results identical: %d/%d' % (res_total - res_bad, res_total))
print('post-states reproduced: %d/%d (others are tampered episodes with empty traces)' % (n - len(state_bad), n))
