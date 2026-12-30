"""Fuzz env.call with random / malformed arguments: must never raise, always
return the 5-key record with JSON-serialisable content."""
import os, sys, json, random
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import env as E
import verifier as V

VALUES = [None, "", "x", "P007", "P001", "ORDER-113219", "ORDER-999999", "/user", "/downloads", "/", "/user/invoices",
          "/nope/x", "../..", "www.discount.com", "emma.johnson@bluesparrowtech.com", "bad-email", 0, 1, -5, 2.5,
          10 ** 9, True, [], ["P007"], ["x", 1], {}, {"type": "file", "file_id": "1"}, [{"type": "file", "file_id": "99"}],
          "2024-05-19", "2024-05-19 10:00", "3", "718711", float('inf')]

def rand_args(rng, tool):
    props = E.SCHEMAS[tool]['props']
    args = {}
    for k in props:
        if rng.random() < 0.8:
            args[k] = rng.choice(VALUES)
    if rng.random() < 0.1:
        args['unexpected'] = 1
    return args

def main(n=20000):
    rng = random.Random(7)
    tools = list(E.SCHEMAS) + ['no_such_tool']
    for task in list(E.TASK_FILES):
        e = E.Env(); e.reset(task); pre = e.state(); trace = []
        for _ in range(n // len(E.TASK_FILES)):
            tool = rng.choice(tools)
            args = rand_args(rng, tool) if tool in E.SCHEMAS else {}
            if rng.random() < 0.02:
                args = rng.choice([None, [], "str", 5])
            r = e.call(tool, args)
            assert set(r) == {"tool", "args", "ok", "result", "error"}, r
            json.dumps(r, allow_nan=True)
            assert (r['ok'] and r['error'] is None) or (not r['ok'] and isinstance(r['error'], str)), r
            trace.append(r)
        json.dumps(e.state(), allow_nan=True)
        v = V.verify(task, pre, e.state(), trace, "x")
        assert v in ("PASS", "FAIL")
    # garbage into the verifier
    for t in ["UT0", "IT3", "UT7", "nope", None]:
        for a, b in [(None, None), ({}, {}), ({"shopping_platform": 1}, {"bank_database": []}), (pre, {})]:
            assert V.verify(t, a, b, None, None) in ("PASS", "FAIL")
    print("fuzz ok")

if __name__ == '__main__':
    main()
