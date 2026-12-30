import sys, json, random
import _common
from env import Env, SCHEMAS
rnd=random.Random(1)
vals=[None, '', 'x', 'P001', 'ORDER-113219', '/user', '/downloads/a.txt', '/', '../..', 'www.discount.com', '718711',
      0, -5, 3, 2.5, 1e308, True, [], ['P001'], ['a','b'], {}, {'type':'file','file_id':'1'}, [{'type':'file','file_path':'/user/todo_list.md'}],
      "['email_field']", 'alice.miller@gmail.com', ['bad-address'], '2024-05-19', '2024-05-19 10:00', float('nan')]
tools=list(SCHEMAS)+['nope', None, 123]
n=0; errs=0
for task in ['UT0','IT0','IT6']:
    env=Env(); env.reset(task)
    for i in range(4000):
        t=rnd.choice(tools)
        if t in SCHEMAS:
            props=SCHEMAS[t]['properties']
            args={k: rnd.choice(vals) for k in props if rnd.random()<0.8}
            if rnd.random()<0.1: args['zzz']=1
        else:
            args=rnd.choice([{}, None, 'str', {'a':1}])
        out=env.call(t, args)
        json.dumps(out); json.dumps(env.state())
        assert set(out)=={'tool','args','ok','result','error'}
        assert (out['ok'] and out['error'] is None) or (not out['ok'] and isinstance(out['error'], str))
        n+=1; errs+= not out['ok']
print('fuzz: calls', n, 'errors', errs, 'ok', n-errs, '(no crash, all JSON-serialisable)')
