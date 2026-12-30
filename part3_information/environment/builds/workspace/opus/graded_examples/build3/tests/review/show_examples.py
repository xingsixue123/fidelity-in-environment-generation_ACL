import json, sys
P='<data>/graded_examples.jsonl'
rows=[json.loads(l) for l in open(P)]
want=set(sys.argv[1:])
def diff(a,b,path=''):
    out=[]
    if isinstance(a,dict) and isinstance(b,dict):
        for k in sorted(set(a)|set(b), key=str):
            if k not in a: out.append(f'+ {path}/{k}: {json.dumps(b[k])[:600]}')
            elif k not in b: out.append(f'- {path}/{k}: {json.dumps(a[k])[:300]}')
            else: out+=diff(a[k],b[k],f'{path}/{k}')
    elif a!=b:
        out.append(f'~ {path}: {json.dumps(a)[:300]} -> {json.dumps(b)[:900]}')
    return out
for r in rows:
    if want and r['task_id'] not in want: continue
    print('=====',r['example_id'],r['task_id'],r['reference_verdict'])
    for d in diff(r['pre'],r['post']): print('  ',d)
    print('  TRACE:',[ (t['tool'],json.dumps(t['args'])[:300]) for t in r['trace']])
    print('  ANSWER:',repr(r['answer'])[:2500])
