"""Fuzz Env.call with random/malformed arguments: it must never raise and must return JSON-serialisable dicts."""
import json, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env, TOOL_SCHEMAS

random.seed(0)
VALUES = [None, '', 'x', '0', '11', '24', '999', 5, -1, 3.5, True, [], ['a@b.com'], ['not-an-email'], {},
          {'type': 'file', 'file_id': '19'}, [{'type': 'event', 'event_details': {'title': 't', 'start_time': '2024-05-20T10:00', 'end_time': '2024-05-20T11:00'}}],
          [{'type': 'file'}], [{'file_id': 3}], [{'type': 'zzz'}], ['str-attachment'], '2024-05-19 12:00', '2024-05-19', '2024/05/19',
          'emma.johnson@bluesparrowtech.com', 'r', 'rw', 'Sarah <sarah.connor@gmail.com>', 'éè', 'a' * 5000]
env = Env(); env.reset('UT0')
tools = list(TOOL_SCHEMAS) + ['bogus', None, 123]
n = 0
for i in range(30000):
    tool = random.choice(tools)
    params = [p[0] for p in TOOL_SCHEMAS.get(tool, [])] + ['extra']
    args = {p: random.choice(VALUES) for p in params if random.random() < 0.8}
    if random.random() < 0.02:
        args = random.choice([None, 'str', [1, 2]])
    out = env.call(tool, args)
    assert set(out) == {'tool', 'args', 'ok', 'result', 'error'}, out
    json.dumps(out)
    if out['ok']:
        assert out['error'] is None
    else:
        assert isinstance(out['error'], str) and out['result'] == ''
    n += out['ok']
    if i % 3000 == 0:
        json.dumps(env.state())
        env.reset(random.choice(['UT0', 'UT13', 'UT33']))
json.dumps(env.state())
print('fuzz ok, successful calls:', n)
# a fresh Env without reset never crashes either
print(Env().call('list_files', {})['error'])
