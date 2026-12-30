"""Perturb the pre-state, load it via EDRIFT_PRE_STATES, and check the verifier re-derives targets from `pre`."""
import copy, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import env, verifier as V

SRC = os.path.join(env.DEFAULT_PRE_STATES, "state_000.json")
base = json.load(open(SRC))


def episode(state, tid, calls, with_index):
    with tempfile.TemporaryDirectory() as d:
        sub = os.path.join(d, "pre_states" if with_index else "drifted")
        os.makedirs(sub)
        json.dump(state, open(os.path.join(sub, "state_000.json"), "w"))
        if with_index:
            json.dump({tid: "pre_states/state_000.json"}, open(os.path.join(d, "pre_state_index.json"), "w"))
        os.environ["EDRIFT_PRE_STATES"] = sub
        try:
            E = env.Env(); E.reset(tid); pre = E.state()
            assert pre == state, "env must load the drifted pre-state verbatim"
            trace = [E.call(t, a) for t, a in calls]
            return V.verify(tid, pre, E.state(), trace, None), trace
        finally:
            del os.environ["EDRIFT_PRE_STATES"]


checks = []
# 1. first Dec-13 meeting removed from the calendar -> the 10:00 meeting becomes "first"
s = copy.deepcopy(base); del s["calendar_events"]["seed"]["00000256"]
checks.append(("PASS", s, "calendar/001", [("calendar.delete_event", {"event_id": "00000100"})]))
checks.append(("FAIL", s, "calendar/001", [("calendar.delete_event", {"event_id": "00000120"})]))
# 2. an extra Nadia email inside the 4-day window must also be deleted
s = copy.deepcopy(base)
s["emails"]["seed"]["00000500"] = {"body": "hi", "email_id": "00000500", "inbox/outbox": "inbox",
                                   "sender/recipient": "nadia.moreau@atlas.com", "sent_datetime": "2023-11-27 10:00:00", "subject": "x"}
dels = [("email.delete_email", {"email_id": i}) for i in ("00000070", "00000479")]
checks.append(("FAIL", s, "email/017", dels))
checks.append(("PASS", s, "email/017", dels + [("email.delete_email", {"email_id": "00000500"})]))
# 3. Carlos gets a genuinely overdue task -> the meeting becomes required
s = copy.deepcopy(base); s["project_tasks"]["seed"]["00000039"]["due_date"] = "2023-11-29"
mtg = [("calendar.create_event", {"event_name": "Catch up on overdue tasks", "participant_email": "carlos.rodriguez@atlas.com",
                                  "event_start": "2023-12-01 13:00:00", "duration": "30"})]
checks.append(("PASS", s, "multi_domain/089", mtg))
checks.append(("FAIL", s, "multi_domain/089", []))
# 4. tomorrow's 13:00 gap filled -> first free slot moves to 13:30? no: 13:30 is taken, so 14:00
s = copy.deepcopy(base)
s["calendar_events"]["seed"]["00000400"] = {"duration": "30", "event_id": "00000400", "event_name": "busy",
                                            "event_start": "2023-12-01 13:00:00", "participant_email": "x@atlas.com"}
mk = lambda t: [("calendar.create_event", {"event_name": "catch-up", "participant_email": "amir.ali@atlas.com", "event_start": t, "duration": "30"})]
checks.append(("PASS", s, "calendar/064", mk("2023-12-01 14:00:00")))
checks.append(("FAIL", s, "calendar/064", mk("2023-12-01 13:00:00")))
# 5. new ids continue after the largest existing id
s = copy.deepcopy(base)
res = None
for expect, st, tid, calls in checks:
    for with_index in (True, False):
        got, trace = episode(st, tid, calls, with_index)
        print(("ok  " if got == expect else "BAD ") + f"{tid} index={with_index} expected {expect} got {got}")
        assert got == expect
got, trace = episode(s, "calendar/064", mk("2023-12-01 13:00:00"), True)
assert trace[0]["result"] == "00000300", trace
print("drift tests OK")
