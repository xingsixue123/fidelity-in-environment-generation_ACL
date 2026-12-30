"""Random / malformed tool calls must never raise, always return the trace-entry shape, keep the state
JSON-serialisable, and leave the state untouched when the call fails. The verifier must never raise.
Run: python3 tests/test_fuzz.py"""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env, TOOL_SCHEMAS  # noqa: E402
from verifier import verify  # noqa: E402

VALUES = [None, "", "0", "5", "11", "27", "999", "x", 3, -1, 2.5, True, [], {}, ["a@b.com"], [1, 2],
          ["not an email"], {"type": "file", "file_id": "19"}, [{"type": "file", "file_id": "19"}],
          [{"type": "event", "event_details": {"title": "t", "start_time": "2024-05-20 10:00", "end_time": "2024-05-20 11:00"}}],
          [{"type": "event", "event_details": {"id_": "5"}}], [{"type": "weird"}], [{"file_id": "nope"}], ["str"],
          "2024-05-15", "2024-05-15 10:00", "2024-05-15T10:00:00", "2024-13-45 99:99", "r", "rw", "emma.johnson@bluesparrowtech.com",
          "john.doe@gmail.com", "Lunch", "feedback.xlsx", "a" * 300, "é中", "2024-05-15 10:00:00"]


def main():
    rnd = random.Random(1234)
    tools = list(TOOL_SCHEMAS) + ["nope", "", None, 5]
    n = 0
    for episode in range(60):
        env = Env()
        env.reset(f"UT{episode % 40}")
        pre = env.state()
        trace = []
        for _ in range(120):
            tool = rnd.choice(tools)
            props = list((TOOL_SCHEMAS.get(tool) or {}).get("properties", {})) + ["bogus"]
            if rnd.random() < 0.05:
                args = rnd.choice([None, [], "x", 5])
            else:
                args = {k: rnd.choice(VALUES) for k in props if rnd.random() < 0.8}
            before = json.dumps(env.state(), sort_keys=True)
            r = env.call(tool, args)
            n += 1
            assert set(r) == {"tool", "args", "ok", "result", "error"}, r
            json.dumps(r)
            if not r["ok"]:
                assert isinstance(r["error"], str) and r["error"], r
                assert r["error"].find("Internal error") < 0, r
                after = json.dumps(env.state(), sort_keys=True)
                if tool != "get_unread_emails":
                    assert before == after, (tool, args, r)
            trace.append(r)
        post = env.state()
        json.dumps(post)
        for t in (f"UT{i}" for i in range(40)):
            assert verify(t, pre, post, trace, rnd.choice([None, "", "x", 5, {"a": 1}])) in ("PASS", "FAIL")
    # garbage verifier inputs
    for args in [("UT0", None, None, None, None), ("UT99", {}, {}, [], ""), ("UT8", {"calendar": 5}, [], "x", 3),
                 (None, None, None, None, None), ("UT25", {"inbox": {"emails": []}}, {"inbox": None}, [None, 1], b"x")]:
        assert verify(*args) in ("PASS", "FAIL")
    print("fuzz ok,", n, "calls")


if __name__ == "__main__":
    main()
