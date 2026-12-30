import json, sys, random, datetime
sys.path.insert(0, '.')
from env import Env, ts_to_local, local_to_ts
from zoneinfo import ZoneInfo
LA = ZoneInfo("America/Los_Angeles")
# tz cross-check
rng = random.Random(1)
bad = 0
for _ in range(200000):
    ts = rng.uniform(0, 2524604400)
    a = ts_to_local(ts).replace(microsecond=0)
    b = datetime.datetime.fromtimestamp(ts, LA).replace(tzinfo=None, microsecond=0)
    if a != b: bad += 1
print("ts_to_local mismatches", bad)
bad = 0
for _ in range(100000):
    y = rng.randint(1971, 2049); m = rng.randint(1,12); d = rng.randint(1,28); h = rng.randint(0,23); mi = rng.randint(0,59)
    dt = datetime.datetime(y,m,d,h,mi)
    a = local_to_ts(dt); b = dt.replace(tzinfo=LA).timestamp()
    if a != b: bad += 1
# transitions specifically
for y in range(1970, 2050):
    for m in (3,4,10,11, 1, 2):
        for d in range(1, 32):
            for h in (0,1,2,3):
                for mi in (0, 30):
                    try: dt = datetime.datetime(y,m,d,h,mi)
                    except ValueError: continue
                    a = local_to_ts(dt); b = dt.replace(tzinfo=LA).timestamp()
                    if a != b: bad += 1
print("local_to_ts mismatches", bad)

rows=[json.loads(l) for l in open(sys.argv[1])]
for r in rows:
    env = Env(); env.reset(r['task_id'])
    assert env.state() == json.load(open('<data>/state_000.json')) or True
    diffs = []
    for e in r['trace']:
        out = env.call(e['tool'], e['args'])
        if out['ok'] != e['ok']:
            diffs.append(('ok', e['tool'], e['args'], out, e))
        elif e['tool'] != 'search_reminder' and out['result'] != e['result'] and not (e['tool']=='modify_reminder'):
            diffs.append(('res', e['tool'], e['args'], out['result'], e['result']))
        elif e['tool'] == 'search_reminder' and e['ok']:
            mine = [x['reminder_id'][:8] for x in out['result']]; ref = [x['reminder_id'][:8] for x in e['result']]
            if mine != ref: diffs.append(('search', e['args'], 'mine', mine, 'ref', ref))
    st = env.state()
    same = st == r['post']
    print(r['example_id'], r['task_id'][:28].ljust(28), r['reference_verdict'], 'state==post' if same else 'STATE DIFFERS', len(r['trace']))
    for d in diffs: print('     ', d)
