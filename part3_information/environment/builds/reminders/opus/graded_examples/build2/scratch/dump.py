import json, sys, datetime
from zoneinfo import ZoneInfo
LA = ZoneInfo("America/Los_Angeles")
def fmt(ts):
    try: return datetime.datetime.fromtimestamp(ts, LA).strftime("%a %Y-%m-%d %H:%M:%S")
    except Exception: return str(ts)
rows=[json.loads(l) for l in open(sys.argv[1])]
sel = sys.argv[2] if len(sys.argv)>2 else None
for r in rows:
    if sel and sel not in r['task_id']: continue
    print("="*100)
    print(r['example_id'], r['task_id'], r['reference_verdict'])
    pre, post = r['pre'], r['post']
    # top-level key diffs
    for k in sorted(set(pre)|set(post)):
        if k=='REMINDER': continue
        if pre.get(k)!=post.get(k): print("  DIFF top-level", k, json.dumps(pre.get(k))[:300], '->', json.dumps(post.get(k))[:300])
    pr, po = pre['REMINDER'], post['REMINDER']
    for k in sorted(set(pr)|set(po)):
        if k=='seed': continue
        if pr.get(k)!=po.get(k): print("  DIFF REMINDER.",k, json.dumps(po.get(k)))
    ps, qs = pr.get('seed',{}), po.get('seed',{})
    for rid in sorted(set(ps)|set(qs)):
        a,b = ps.get(rid), qs.get(rid)
        if a!=b: print("  SEED", rid[:8], json.dumps(a), '->', json.dumps(b))
    for e in r['trace']:
        res = e.get('result')
        extra=''
        if isinstance(res,(int,float)) and not isinstance(res,bool) and res>1e9: extra=' ['+fmt(res)+']'
        print("  T", e['tool'], json.dumps(e['args']), 'ok=',e['ok'], json.dumps(res)[:400], extra, e.get('error') or '')
    print("  ANSWER:", repr(r['answer']))
