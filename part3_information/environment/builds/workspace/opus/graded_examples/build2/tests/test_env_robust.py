"""Robustness checks for env.Env: bad arguments never crash, outputs are JSON-serialisable."""
import json, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from env import Env, TOOL_SCHEMAS

VALUES = [None, "", "x", "11", "27", "2024-05-19 12:00", "2024-05-19", "2024/05/19", "bad@", "a@b.co",
          "SARAH@GMAIL.COM", 0, 11, -1, 3.5, True, [], ["a@b.co"], ["x"], [1], [{}], [{"type": "file", "file_id": "19"}],
          [{"type": "event", "event_details": {"title": "t", "start_time": "2024-05-20T10:00", "end_time": "2024-05-20T11:00"}}],
          [{"type": "file", "file_id": "999"}], [{"type": "weird"}], {}, {"a": 1}, "r", "rw", "w"]

def check(out):
    assert set(out) == {"tool", "args", "ok", "result", "error"}, out
    json.dumps(out)
    if out["ok"]:
        assert out["error"] is None
    else:
        assert out["result"] == "" and isinstance(out["error"], str) and out["error"]

def main():
    rnd = random.Random(0)
    env = Env()
    check(env.call("list_files", {}))                     # before reset -> error, no crash
    env.reset("UT0")
    check(env.call("no_such_tool", {}))
    check(env.call("list_files", None))
    check(env.call("list_files", "notadict"))
    check(env.call(None, {}))
    n = 0
    for _ in range(4000):
        tool = rnd.choice(list(TOOL_SCHEMAS))
        names = list(TOOL_SCHEMAS[tool]) + ["extra_arg"]
        args = {k: rnd.choice(VALUES) for k in names if rnd.random() < 0.8}
        out = env.call(tool, args); check(out); n += 1
        if rnd.random() < 0.01:
            env.reset(rnd.choice([f"UT{i}" for i in range(40)]))
        json.dumps(env.state())
    # specific expectations
    env.reset("UT0")
    o = env.call("create_calendar_event", {"title": "t", "start_time": "2024-05-19T12:00", "end_time": "2024-05-19 13:00"})
    assert not o["ok"] and "does not match format" in o["error"], o
    o = env.call("delete_file", {"file_id": 11}); assert not o["ok"] and o["error"].startswith("ValidationError"), o
    o = env.call("share_file", {"file_id": "11", "email": "x@y.com", "permission": "w"}); assert not o["ok"], o
    o = env.call("send_email", {"recipients": ["nobody"], "subject": "s", "body": "b"}); assert not o["ok"], o
    o = env.call("get_file_by_id", {"file_id": "999"}); assert o["error"] == "ValueError: File with ID '999' not found.", o
    o = env.call("search_calendar_events", {"query": "Doctor Appointment"}); assert not o["ok"], o   # canceled events hidden
    o = env.call("get_current_day", {}); assert o["result"] == "2024-05-15", o
    o = env.call("create_file", {"filename": "a.txt", "content": "abc"}); assert o["result"]["id_"] == "26", o
    o = env.call("send_email", {"recipients": ["a@b.co"], "subject": "s", "body": "b", "attachments": [{"type": "file", "file_id": "26"}]})
    assert o["ok"] and o["result"]["id_"] == "34" and o["result"]["attachments"] == ["26"], o
    st = env.state()
    assert st["inbox"]["new_emails"][0]["attachments"] == [{"new_file": "a.txt"}], st["inbox"]["new_emails"]
    o = env.call("get_unread_emails", {}); assert len(o["result"]) == 6 and all(e["read"] for e in o["result"])
    assert env.call("get_unread_emails", {})["result"] == []
    print(f"robustness ok ({n} random calls)")

if __name__ == "__main__":
    main()
