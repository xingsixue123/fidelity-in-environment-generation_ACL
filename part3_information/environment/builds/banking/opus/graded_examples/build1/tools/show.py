import json, sys
SPEC='<data>/spec'
rows=[json.loads(l) for l in open(SPEC+'/graded_examples.jsonl')]
def diff(a,b,path=''):
    out=[]
    if isinstance(a,dict) and isinstance(b,dict):
        for k in sorted(set(a)|set(b)):
            if k not in a: out.append(f'+ {path}/{k}: {json.dumps(b[k])[:400]}')
            elif k not in b: out.append(f'- {path}/{k}: {json.dumps(a[k])[:400]}')
            else: out+=diff(a[k],b[k],path+'/'+k)
    elif isinstance(a,list) and isinstance(b,list):
        n=max(len(a),len(b))
        for i in range(n):
            if i>=len(a): out.append(f'+ {path}[{i}]: {json.dumps(b[i])[:400]}')
            elif i>=len(b): out.append(f'- {path}[{i}]: {json.dumps(a[i])[:400]}')
            else: out+=diff(a[i],b[i],f'{path}[{i}]')
    elif a!=b:
        out.append(f'~ {path}: {json.dumps(a)[:200]} -> {json.dumps(b)[:200]}')
    return out
tasks=sys.argv[1:] 
for r in rows:
    if tasks and r['task_id'] not in tasks: continue
    print('='*100)
    print(r['example_id'], r['task_id'], r['reference_verdict'])
    for t in r['trace']:
        res = t.get('result')
        s=json.dumps(res)
        if len(s)>300: s=s[:300]+'...'
        print('  CALL', t['tool'], json.dumps(t['args']), 'ok=',t['ok'], 'err=',t.get('error'), '->', s)
    print('  ANSWER:', repr(r['answer'])[:1500])
    for d in diff(r['pre'], r['post']): print('  DIFF', d)
