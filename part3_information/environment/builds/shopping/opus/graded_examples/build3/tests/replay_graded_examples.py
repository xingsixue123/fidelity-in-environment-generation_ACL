import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env
SPEC='<data>/spec'
exs=[json.loads(l) for l in open(SPEC+'/graded_examples.jsonl')]
def diff(a,b,p='',out=None):
    if type(a)!=type(b) and not (isinstance(a,(int,float)) and isinstance(b,(int,float))):
        out.append('TYPE %s %s -> %s'%(p,repr(a)[:150],repr(b)[:150]));return
    if isinstance(a,dict):
        for k in sorted(set(a)|set(b),key=str):
            if k not in a: out.append('ONLY_MINE %s/%s %s'%(p,k,json.dumps(b[k])[:300]))
            elif k not in b: out.append('ONLY_REF %s/%s %s'%(p,k,json.dumps(a[k])[:300]))
            else: diff(a[k],b[k],p+'/'+str(k),out)
    elif isinstance(a,list):
        if len(a)!=len(b): out.append('LEN %s %s -> %s'%(p,json.dumps(a)[:300],json.dumps(b)[:300])); return
        for i,(x,y) in enumerate(zip(a,b)): diff(x,y,p+'[%d]'%i,out)
    elif a!=b: out.append('CHG %s %r -> %r'%(p,a if not isinstance(a,str) else a[:200],b if not isinstance(b,str) else b[:200]))
verbose='-v' in sys.argv
nbad=0
for e in exs:
    if not e['trace']: continue
    env=Env()
    env.reset(e['task_id'])
    if env.state()!=e['pre']:
        print(e['example_id'],'PRE MISMATCH')
    msgs=[]
    for i,t in enumerate(e['trace']):
        r=env.call(t['tool'],t['args'])
        if r['ok']!=t['ok'] or r['result']!=t['result'] or (r['error'] or None)!=(t['error'] or None):
            msgs.append('  call %d %s %s\n    REF: %s %s\n    MINE:%s %s'%(i,t['tool'],json.dumps(t['args'])[:150],t['ok'],(json.dumps(t['result'])[:300]+' | '+str(t['error'])[:200]),r['ok'],json.dumps(r['result'])[:300]+' | '+str(r['error'])[:200]))
    out=[]
    diff(e['post'],env.state(),'',out)
    if msgs or out:
        nbad+=1
        print('=====',e['example_id'],e['task_id'],e['reference_verdict'])
        for m in msgs: print(m)
        for o in out[:40]: print('  S:',o)
print('examples with differences:',nbad)
