"""Print the state diff produced by replaying an answer file (debug helper)."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import env  # noqa: E402

REF = '<data>/correct_answers'


def diff(a, b, path=''):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                print(f'  + {path}/{k}: {json.dumps(b[k])}')
            elif k not in b:
                print(f'  - {path}/{k}: {json.dumps(a[k])}')
            else:
                diff(a[k], b[k], f'{path}/{k}')
    elif a != b:
        print(f'  ~ {path}: {json.dumps(a)} -> {json.dumps(b)}')


for tid in sys.argv[1:]:
    ans = json.load(open(os.path.join(REF, tid + '.json')))
    e = env.Env(); e.reset(tid)
    pre = e.state()
    for c in ans['tool_calls']:
        r = e.call(c['tool'], c['args'])
        if c['tool'] == tid.split(':')[0]:
            print(f'{tid}: {c["tool"]} -> {r["result"]}')
    diff(pre, e.state())
