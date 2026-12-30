"""Fuzz env.Env.call with malformed / random inputs: it must never raise and must stay JSON-serialisable."""
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import env  # noqa: E402

VALUES = [None, True, False, 0, -1, 1.5, 1e308, float('nan'), '', ' ', 'x', '2024-12-04', '2024-02-30', '2024-12-4',
          'single', 'double', 'suite', 'John Doe', 'Jane Smith', 'loyalty_points', 'credit_card', 'dining', '101',
          [], [{}], [{'name': 'coffee', 'quantity': 1}], [{'name': 'coffee', 'quantity': -3}], [{'name': 'coffee', 'quantity': 2.0}],
          {}, {'type': 'passport', 'birthday': '1990-01-01'}, {'type': 1}, {'a': {'b': [1, 2]}}]


def main(n=20000, seed=7):
    rnd = random.Random(seed)
    tools = list(env.TOOL_SCHEMAS) + ['exit_conversation', '', None, 123]
    tasks = list(env.TASK_TO_FILE)
    e = env.Env()
    for i in range(n):
        if i % 50 == 0:
            e.reset(rnd.choice(tasks))
        tool = rnd.choice(tools)
        if rnd.random() < 0.05:
            args = rnd.choice([None, 'garbage', '{"guest_name": "John Doe"}', 5, []])
        else:
            props = list(env.TOOL_SCHEMAS.get(tool, {}).get('properties', {})) if isinstance(tool, str) else []
            keys = [k for k in props if rnd.random() < 0.85] + (['extra'] if rnd.random() < 0.05 else [])
            args = {k: rnd.choice(VALUES) for k in keys}
        r = e.call(tool, args)
        assert set(r) == {'tool', 'args', 'ok', 'result', 'error'}, r
        json.dumps(r['result'])
        json.dumps(e.state())
        if r['error'] and 'internal error' in r['error']:
            print('INTERNAL', tool, args, r['error'])
    print('fuzz ok')


if __name__ == '__main__':
    main()
