import json, os, sys, random
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
from env import Env, SCHEMAS
from verifier import verify
from golden import G, P, se, fw, rp, de, ce, ut, uc, dm, ct, dc
def run(task, calls):
    env = Env(); env.reset(task); pre = env.state(); trace = [env.call(t, a) for t, a in calls]
    return verify(task, pre, env.state(), trace, "done")
env = Env(); env.reset("email/069"); E = env._tables["emails"]
b206 = E["00000206"]["body"]; b429 = E["00000429"]["body"]; b422 = E["00000422"]["body"]
cases = [
 ("email/082", [se(P['chenwei'], "Re: Task Update on Fix alignment issue in homepage", "Got it, thank you!")], "PASS"),
 ("email/082", [se(P['chenwei'], "Task Update on Fix alignment issue in homepage", "Got it, thank you!")], "PASS"),
 ("email/082", [rp("00000211", "GOT IT, THANK YOU!")], "FAIL"),
 ("email/082", [rp("00000211", "  Got it, thank you!\n")], "PASS"),
 ("email/082", [rp("00000015", "Got it, thank you!")], "FAIL"),
 ("email/069", [se(P['raj'], "Fwd: Update on Client Appreciation Gala", "FYI, forwarding this.\n\n---------- Forwarded message ----------\n" + b206)], "PASS"),
 ("email/069", [se(P['raj'], "Fwd: Update on Client Appreciation Gala", "FYI\n\n" + b206.replace("\\n", "\n"))], "PASS"),
 ("email/069", [se(P['raj'], "Fwd: Update on Client Appreciation Gala", b206[:60])], "FAIL"),
 ("email/069", [fw("00000444", P['raj'])], "FAIL"),
 ("email/068", [se(P['anaya'], "FW: Update on Creative Thinking Workshop", "> " + b422.replace("\\n", "\n> ") + "\n\n" + b429)], "FAIL"),
 ("email/068", [fw("00000429", "ANAYA.PATEL@ATLAS.COM")], "PASS"),
 ("email/072", [fw("00000412", P['dmitri'])], "FAIL"),
 ("email/072", [fw("00000412", P['yuki']), fw("00000412", P['dmitri'])], "PASS"),
 ("email/017", [dm("00000479")], "FAIL"),
 ("email/017", [dm("00000479"), dm("00000070"), dm("00000460")], "FAIL"),
 ("email/028", [se(P['dmitri'], "Update on Product Launch Analysis", "Hey dmitri,\nI have some ideas for the process review that I'd like to run by you. When are you free?\nThanks,\nSam")], "PASS"),
 ("email/028", [se(P['dmitri'], "Update on Product Launch Analysis", "Hey dmitri, I have some ideas for the process review. When are you free? Thanks, Sam")], "FAIL"),
 ("calendar/021", [ue for ue in [("calendar.update_event", {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:30:00"}), ("calendar.update_event", {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:00:00"})]], "PASS"),
 ("calendar/021", [("calendar.update_event", {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:00"})], "FAIL"),
 ("calendar/021", [de("00000062"), ce("performance evaluation", P['yuki'], "2023-12-04 16:00:00", "120")], "FAIL"),
 ("calendar/069", [ce("catch-up", "CARLOS.RODRIGUEZ@ATLAS.COM", "2023-12-01 13:00:00", 30)], "PASS"),
 ("calendar/069", [ce("catch-ups", P['carlos'], "2023-12-01 13:00:00", "30")], "FAIL"),
 ("calendar/069", [ce("catch-up", P['carlos'], "2023-12-01T13:00:00", "30")], "FAIL"),
 ("calendar/069", [ce("catch-up", P['carlos'], "2023-12-01 13:30:00", "30")], "FAIL"),
 ("calendar/069", [ce("catch-up", P['carlos'], "2023-12-01 13:00:00", "60")], "FAIL"),
 ("calendar/069", [ce("catch-up", P['carlos'], "2023-12-02 13:00:00", "30"), de("00000300"), ce("catch-up", P['carlos'], "2023-12-01 13:00:00", "30")], "PASS"),
 ("calendar/093", [de("00000082"), de("00000063")], "FAIL"),
 ("customer_relationship_manager/008", [dc("00000027"), ("customer_relationship_manager.add_customer", {"customer_name": "Jordan Jones", "assigned_to_email": P['nadia'], "status": "Won"})], "FAIL"),
 ("customer_relationship_manager/047", [uc("00000034", "assigned_to_email", P['akira']), uc("00000034", "assigned_to_email", P['sofia']), uc("00000110", "assigned_to_email", "SOFIA.SANTOS@ATLAS.COM"), uc("00000177", "assigned_to_email", P['sofia'])], "PASS"),
 ("customer_relationship_manager/047", [uc("00000034", "assigned_to_email", P['sofia']), uc("00000110", "assigned_to_email", P['sofia'])], "FAIL"),
 ("customer_relationship_manager/077", [uc("00000147", "status", "Lost")], "FAIL"),
 ("customer_relationship_manager/009", [uc("00000007", "status", "lead")], "FAIL"),  # env rejects -> nothing changed
 ("project_management/012", [ct("Create wireframe for dashboard", "JINSOO.KIM@atlas.com", "Backlog", "2023-12-04", "Front end")], "PASS"),
 ("project_management/012", [ct("Create wireframe for dashboard", P['jinsoo'], "Backlog", "2023-12-04", "Design")], "FAIL"),
 ("project_management/012", [ct("Create wireframe for dashboard", P['jinsoo'], "In Progress", "2023-12-04", "Front end")], "FAIL"),
 ("project_management/045", [ut("00000000", "list_name", "Done")], "PASS"),
 ("project_management/072", [ut("00000162", "assigned_to_email", P['aisha']), ut("00000162", "assigned_to_email", P['olga'])], "PASS"),
 ("project_management/072", [ut("00000169", "assigned_to_email", P['olga'])], "FAIL"),
 ("multi_domain/201", [ct("Improve total visits", P['kofi'], "Backlog", "2023-12-08", "Front end")], "FAIL"),
 ("multi_domain/201", [ct("Improve total visits", P['kofi'], "Backlog", "2023-12-01", "Front end"), ce("Discuss total visits", P['kofi'], "2023-12-01 13:00:00", "30")], "FAIL"),
 ("multi_domain/120", [ct("Improve average session duration", P['leila'], "Backlog", "2023-12-08", "Front end")], "FAIL"),
 ("multi_domain/051", [se(P['fatima'], " Catch up soon?\n", " We haven't caught up in a while - can you send some availability over next week?\n")], "PASS"),
 ("multi_domain/096", [se("jinsoo.kim@atlas.com", "UPDATE ON AVERAGE SESSION DURATION", "I noticed average session duration was less than 41 - can you update me?")], "FAIL"),
 ("multi_domain/071", [se(P['kofi'], "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")], "FAIL"),
]
bad = 0
for task, calls, want in cases:
    got = run(task, calls)
    if got != want:
        bad += 1; print("MISMATCH", task, want, got, calls)
print("variant cases:", len(cases), "mismatches:", bad)

# fuzz: env never crashes, always returns the 5 keys, results JSON-serialisable
rng = random.Random(0)
vals = [None, "", "x", "00000001", "2023-12-01", "2023-12-01 10:00:00", 5, 3.5, True, [], {}, "Backlog", "Won",
        "nadia.moreau@atlas.com", "status", "event_start", "duration", "list_name", "-1", "bar", "total_visits"]
tools = list(SCHEMAS) + ["bogus.tool", None, 7]
env = Env(); env.reset("calendar/001")
for i in range(20000):
    tool = rng.choice(tools)
    params = list(SCHEMAS.get(tool, {"a": 0})) + ["junk"]
    args = {p: rng.choice(vals) for p in rng.sample(params, rng.randint(0, len(params)))}
    if rng.random() < 0.02: args = rng.choice([None, "str", [1]])
    r = env.call(tool, args)
    assert set(r) == {"tool", "args", "ok", "result", "error"}, r
    json.dumps(r)
    assert (r["ok"] and r["error"] is None) or (not r["ok"] and isinstance(r["error"], str)), r
    if "internal error" in str(r["error"]): print("INTERNAL", r); break
json.dumps(env.state())
print("fuzz ok")
