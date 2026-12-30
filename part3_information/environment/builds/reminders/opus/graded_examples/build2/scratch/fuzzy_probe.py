import json
def lcs(a,b):
    prev=[0]*(len(b)+1)
    for x in a:
        cur=[0]
        for j,y in enumerate(b):
            cur.append(prev[j]+1 if x==y else max(prev[j+1],cur[j]))
        prev=cur
    return prev[-1]
def ratio(a,b):
    if not a and not b: return 100.0
    return 200.0*lcs(a,b)/(len(a)+len(b))
def partial_ratio(a,b):
    if len(a)>len(b): a,b=b,a
    n=len(a); best=0
    wins=[b[:i] for i in range(1,n)]+[b[i:i+n] for i in range(0,len(b)-n+1)]+[b[i:] for i in range(len(b)-n+1,len(b))]
    for w in wins: best=max(best,ratio(a,w))
    return best
def token_sort(a,b): return ratio(' '.join(sorted(a.split())),' '.join(sorted(b.split())))
def token_set(a,b):
    A=set(a.split());B=set(b.split());I=' '.join(sorted(A&B));da=' '.join(sorted(A-B));db=' '.join(sorted(B-A))
    s1=(I+' '+da).strip(); s2=(I+' '+db).strip()
    return max(ratio(I,s1) if I else 0, ratio(I,s2) if I else 0, ratio(s1,s2))
rows=[json.loads(l) for l in open('<data>/graded_examples.jsonl')]
seed=json.load(open('<data>/state_000.json'))['REMINDER']['seed']
contents={k:v['content'] for k,v in seed.items()}
seen=set()
for r in rows:
  for e in r['trace']:
    if e['tool']=='search_reminder' and e['ok'] and list(e['args'])==['content']:
      q=e['args']['content']
      if q in seen: continue
      seen.add(q)
      matched={x['reminder_id'] for x in e['result']}
      print('QUERY',q)
      for k,c in sorted(contents.items(), key=lambda kv:-partial_ratio(q.lower(),kv[1].lower())):
        print('   ', 'M' if k in matched else ' ', c.ljust(45), 'pr_lc=%.1f pr=%.1f r=%.1f ts=%.1f tset=%.1f'%(partial_ratio(q.lower(),c.lower()),partial_ratio(q,c),ratio(q.lower(),c.lower()),token_sort(q.lower(),c.lower()),token_set(q.lower(),c.lower())))
