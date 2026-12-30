import sys, os, json, random, shutil, tempfile, copy
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import env as envmod, verifier

bad = 0
def expect(cond, msg):
    global bad
    if not cond:
        bad += 1; print("FAIL:", msg)

# 1. calls before reset / unknown tools / malformed args never raise
e = envmod.Env()
r = e.call("calendar.search_events", {})
expect(r["ok"] is False and r["error"], "call before reset")
e.reset("calendar/001")
r = e.call("no_such_tool", {})
expect(r == {"tool": "no_such_tool", "args": {}, "ok": False, "result": None, "error": "unknown tool 'no_such_tool'"}, "unknown tool format %r" % r)
rng = random.Random(1)
vals = [None, "", " ", "abc", "00000256", "2023-12-01", "2023-12-01 13:00:00", "x@y.com", 5, 3.5, -1,
        True, [], {}, ["a"], {"a": 1}, "Won", "In Progress", "Front end", "search engine", "bar",
        "total_visits", "event_name", "status", "list_name", "body", "sender", "\x00", "9" * 400]
for tool in list(envmod.TOOL_PARAMS) + ["", None, 5, "email."]:
    params = list(envmod.TOOL_PARAMS.get(tool, {})) + ["bogus"]
    for _ in range(300):
        args = {p: rng.choice(vals) for p in params if rng.random() < 0.7}
        if rng.random() < 0.05:
            args = rng.choice([None, [], "str", 5])
        try:
            out = e.call(tool, args)
            json.dumps(out)
            expect(set(out) == {"tool", "args", "ok", "result", "error"}, "keys")
            expect((out["ok"] and out["error"] is None) or (not out["ok"] and out["result"] is None and isinstance(out["error"], str)), "ok/error consistency %r" % out)
        except Exception as ex:
            expect(False, "call raised %s %r %r" % (tool, args, ex))
json.dumps(e.state())

# 2. verify never raises on junk
pre = e.state()
for args in [(None, None, None, None, None), ("calendar/001", None, None, None, None),
             ("calendar/001", {}, {}, [], ""), ("calendar/001", pre, {"emails": 5}, None, None),
             ("calendar/001", {"calendar_events": []}, {"calendar_events": "x"}, 7, 7),
             ("nope", pre, pre, [], None), (5, pre, pre, [], None)]:
    try:
        v = verifier.verify(*args)
        expect(v in ("PASS", "FAIL"), "verdict value")
    except Exception as ex:
        expect(False, "verify raised %r" % ex)

# 3. EDRIFT_PRE_STATES + index one level up + drifted pre-state
tmp = tempfile.mkdtemp()
try:
    os.makedirs(os.path.join(tmp, "pre_states"))
    st = json.load(open(os.path.join(envmod.DEFAULT_PRE_STATES, "state_000.json")))
    drift = copy.deepcopy(st)
    drift["calendar_events"]["seed"]["00000256"]["event_start"] = "2023-12-14 09:00:00"   # first Dec-13 meeting moves away
    drift["project_tasks"]["seed"]["00000039"]["due_date"] = "2023-11-29"                # carlos now has an overdue task
    drift["emails"]["seed"]["00000412"]["sent_datetime"] = "2023-10-01 09:00:00"         # akira's email no longer the latest
    json.dump(drift, open(os.path.join(tmp, "pre_states", "state_drift.json"), "w"))
    idx = {t: "pre_states/state_drift.json" for t in envmod.TASK_IDS}
    json.dump(idx, open(os.path.join(tmp, "pre_state_index.json"), "w"))
    os.environ["EDRIFT_PRE_STATES"] = os.path.join(tmp, "pre_states")

    def run(tid, calls):
        en = envmod.Env(); en.reset(tid); p = en.state()
        tr = [en.call(c[0], c[1]) for c in calls]
        return verifier.verify(tid, p, en.state(), tr, None), tr
    v, _ = run("calendar/001", [("calendar.delete_event", {"event_id": "00000100"})])
    expect(v == "PASS", "drift: cal/001 new first meeting")
    v, _ = run("calendar/001", [("calendar.delete_event", {"event_id": "00000256"})])
    expect(v == "FAIL", "drift: cal/001 old answer")
    ev = {"event_name": "Catch up on overdue tasks", "participant_email": "carlos.rodriguez@atlas.com",
          "event_start": "2023-12-01 13:00:00", "duration": "30"}
    v, _ = run("multi_domain/089", [("calendar.create_event", ev)])
    expect(v == "PASS", "drift: md/089 now needs meeting")
    v, _ = run("multi_domain/089", [])
    expect(v == "FAIL", "drift: md/089 no meeting")
    v, _ = run("email/072", [("email.forward_email", {"email_id": "00000255", "recipient": r}) for r in ("dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com")])
    expect(v == "PASS", "drift: email/072 latest is now dmitri's 255")
finally:
    os.environ.pop("EDRIFT_PRE_STATES", None)
    shutil.rmtree(tmp)

# 4. state structure preserved
e = envmod.Env(); e.reset("email/028")
s0 = json.load(open(os.path.join(envmod.DEFAULT_PRE_STATES, "state_000.json")))
expect(e.state() == s0, "fresh state equals pre-state file")
e.call("email.send_email", {"recipient": "a@b.com", "subject": "s", "body": "b"})
s1 = e.state()
expect(set(s1) == set(s0) and all(set(s1[k]) == set(s0[k]) for k in s0), "same structure")
print("robustness: %d problems" % bad)
sys.exit(1 if bad else 0)
