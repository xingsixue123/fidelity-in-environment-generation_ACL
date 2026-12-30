"""Replay every graded example's trace through env.Env and compare with recorded results/states."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env

SPEC = '<data>/spec'
rows = [json.loads(l) for l in open(SPEC + '/graded_examples.jsonl')]

def first_diff(a, b, path=''):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in list(a) + [k for k in b if k not in a]:
            if k not in a or k not in b:
                return f'{path}/{k}: missing in {"a" if k not in a else "b"}'
            d = first_diff(a[k], b[k], f'{path}/{k}')
            if d: return d
        return None
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b): return f'{path}: len {len(a)} != {len(b)}'
        for i, (x, y) in enumerate(zip(a, b)):
            d = first_diff(x, y, f'{path}[{i}]')
            if d: return d
        return None
    return None if a == b else f'{path}: {json.dumps(a)[:200]} != {json.dumps(b)[:200]}'

def set_participants(x):
    # participants order in reference env is set-like; compare as sorted
    if isinstance(x, dict):
        return {k: (sorted(v) if k == 'participants' and isinstance(v, list) else set_participants(v)) for k, v in x.items()}
    if isinstance(x, list):
        return [set_participants(v) for v in x]
    return x

n_call_mismatch = n_state_mismatch = n_state_checked = 0
for r in rows:
    env = Env(); env.reset(r['task_id'])
    pre = env.state()
    if pre != r['pre']:
        print('PRE MISMATCH', r['example_id'], first_diff(pre, r['pre']))
    if json.dumps(pre) != json.dumps(r['pre']):
        pass
    for t in r['trace']:
        out = env.call(t['tool'], t['args'])
        a = set_participants({k: out[k] for k in ('ok', 'result', 'error')})
        b = set_participants({k: t[k] for k in ('ok', 'result', 'error')})
        if a != b:
            n_call_mismatch += 1
            print('CALL MISMATCH', r['example_id'], t['tool'], first_diff(a, b))
    post = env.state()
    if set_participants(post) == set_participants(r['post']):
        n_state_checked += 1
    else:
        n_state_mismatch += 1
        print('STATE DIFF', r['example_id'], r['task_id'], r['reference_verdict'], first_diff(set_participants(post), set_participants(r['post'])))
print('call mismatches', n_call_mismatch, 'state equal', n_state_checked, 'state diff', n_state_mismatch)
