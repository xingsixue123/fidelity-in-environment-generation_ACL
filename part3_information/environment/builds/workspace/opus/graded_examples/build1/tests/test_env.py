"""Env checks: replay of the graded examples' traces + argument validation + fuzzing (never crash).

Run:  python3 tests/test_env.py [path/to/graded_examples.jsonl]
"""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from env import Env, TOOL_SCHEMAS  # noqa: E402
from verifier import verify  # noqa: E402

SPEC = "<data>/spec"


def _norm(x):
    if isinstance(x, dict):
        return {k: (sorted(v) if k == "participants" and isinstance(v, list) else _norm(v)) for k, v in x.items()}
    if isinstance(x, list):
        return [_norm(i) for i in x]
    return x


def _norm_state(s):
    s = json.loads(json.dumps(s))
    for a, b in (("inbox", "new_emails"), ("calendar", "new_events"), ("cloud_drive", "new_files")):
        s[a][b] = sorted((_norm(i) for i in s[a][b]), key=lambda d: json.dumps(d, sort_keys=True))
    return _norm(s)


def replay(path):
    exs = [json.loads(line) for line in open(path)]
    n_calls = bad_calls = bad_post = bad_verdict = 0
    for e in exs:
        env = Env()
        env.reset(e["task_id"])
        assert _norm_state(env.state()) == _norm_state(e["pre"]), "pre-state mismatch"
        trace = []
        for t in e["trace"]:
            r = env.call(t["tool"], t["args"])
            trace.append(r)
            n_calls += 1
            if _norm(r) != _norm(t):
                bad_calls += 1
                print("call mismatch", e["example_id"], t["tool"])
        if _norm_state(env.state()) != _norm_state(e["post"]):
            bad_post += 1  # expected for hand-edited examples whose post state is not produced by the trace
        if verify(e["task_id"], e["pre"], e["post"], e["trace"], e["answer"]) != e["reference_verdict"]:
            bad_verdict += 1
            print("verdict mismatch", e["example_id"])
    print(f"replayed {n_calls} calls: {bad_calls} result mismatches; {bad_post} post states differ "
          f"(hand-edited examples); {bad_verdict}/{len(exs)} verdict mismatches")
    return bad_calls + bad_verdict


def validation():
    env = Env()
    env.reset("UT0")
    checks = [
        (env.call("nope", {}), "Invalid tool nope provided."),
        (env.call("create_file", {"filename": "a"}), "Field required"),
        (env.call("create_file", {"filename": "a", "content": None}), "Input should be a valid string"),
        (env.call("delete_email", {"email_id": 28}), "Input should be a valid string"),
        (env.call("share_file", {"file_id": "0", "email": "a@b.com", "permission": "x"}), "'r' or 'rw'"),
        (env.call("send_email", {"recipients": "a@b.com", "subject": "s", "body": "b"}), "valid list"),
        (env.call("send_email", {"recipients": ["nobody"], "subject": "s", "body": "b"}), "valid email"),
        (env.call("get_file_by_id", {"file_id": "999"}), "File with ID '999' not found."),
        (env.call("cancel_calendar_event", {"event_id": "17"}), "canceled"),
        (env.call("search_emails", {"query": "zzzz-none"}), "No emails found"),
        (env.call("search_contacts_by_name", {"query": "zzzz"}), "not found"),
        (env.call("get_day_calendar_events", {"day": "15-05-2024"}), "does not match format"),
        (env.call("send_email", {"recipients": ["a@b.com"], "subject": "s", "body": "b",
                                 "attachments": [{"type": "file", "file_id": "999"}]}), "not found"),
        (env.call("create_calendar_event", "notadict"), "valid dictionary"),
    ]
    bad = 0
    for r, needle in checks:
        if r["ok"] or needle not in (r["error"] or ""):
            bad += 1
            print("validation check failed:", r)
    # failed calls must not change the state
    fresh = Env()
    fresh.reset("UT0")
    if env.state() != fresh.state():
        bad += 1
        print("failed calls changed the state")
    print(f"validation: {len(checks) - bad}/{len(checks)} ok")
    return bad


def fuzz(n=3000, seed=0):
    rnd = random.Random(seed)
    values = [None, "", "0", "5", "24", "26", "999", "2024-05-19 12:00", "2024-05-19", "x@y.com", "r", "rw", 3,
              -1, 1.5, True, [], ["a@b.com"], ["bad"], [1], {}, {"type": "file", "file_id": "1"},
              [{"type": "event", "event_details": {"title": "t", "start_time": "2024-05-19T10:00",
                                                    "end_time": "2024-05-19T11:00"}}],
              [{"type": "file", "file_id": "3"}], "Yoga", "meeting"]
    tools = list(TOOL_SCHEMAS) + ["bogus"]
    env = Env()
    env.reset("UT0")
    for i in range(n):
        if i % 200 == 0:
            env.reset(f"UT{rnd.randrange(40)}")
        tool = rnd.choice(tools)
        params = [p[0] for p in TOOL_SCHEMAS.get(tool, [])] + ["extra"]
        args = {p: rnd.choice(values) for p in params if rnd.random() < 0.8}
        r = env.call(tool, args)
        json.dumps(r)
        assert set(r) == {"tool", "args", "ok", "result", "error"}
        assert (r["ok"] and r["error"] is None) or (not r["ok"] and isinstance(r["error"], str))
        st = env.state()
        json.dumps(st)
    print(f"fuzz: {n} random calls, no crash")
    return 0


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(SPEC, "graded_examples.jsonl")
    bad = 0
    if os.path.exists(path):
        bad += replay(path)
    bad += validation()
    bad += fuzz()
    sys.exit(1 if bad else 0)
