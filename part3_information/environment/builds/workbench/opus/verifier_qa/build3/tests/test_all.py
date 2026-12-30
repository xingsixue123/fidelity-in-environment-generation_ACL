"""Run: python3 tests/test_all.py   (from the deliverable directory)"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import env as envmod  # noqa: E402
import verifier  # noqa: E402
from solutions import SOLUTIONS  # noqa: E402

SPEC = "<data>/spec"
TASKS = {t["task_id"]: t for t in json.load(open(os.path.join(SPEC, "tasks.json")))}

failures = []


def check(cond, msg):
    if not cond:
        failures.append(msg)


def run(task_id, calls):
    e = envmod.Env()
    e.reset(task_id)
    pre = e.state()
    trace = [e.call(t, a) for t, a in calls]
    return pre, e.state(), trace


def verdict(task_id, calls, expect, label=""):
    pre, post, trace = run(task_id, calls)
    v, why = verifier.explain(task_id, pre, post, trace)
    check(v == expect, f"{task_id} {label}: got {v} expected {expect} ({why}); "
                       f"errors={[x['error'] for x in trace if not x['ok']]}")
    return pre, post, trace


# 1. every task has a solution, an expectation, and the solution passes with all calls ok
check(set(TASKS) == set(SOLUTIONS) == set(verifier.EXPECTED) == set(envmod.TASK_FILES), "task id sets differ")
for tid, calls in SOLUTIONS.items():
    pre, post, trace = verdict(tid, calls, "PASS", "reference solution")
    check(all(x["ok"] for x in trace), f"{tid}: a reference call failed {trace}")
    json.dumps(trace)

# 2. doing nothing passes exactly on the no-change tasks
for tid in TASKS:
    verdict(tid, [], "PASS" if not verifier.EXPECTED[tid] else "FAIL", "no-op")

# 3. a solution for another task fails (unless both tasks require the same end state)
same = [{"project_management/033", "project_management/035"},
        {"multi_domain/120", "multi_domain/121"}]
for a, ca in SOLUTIONS.items():
    for b in TASKS:
        if a == b or not ca:
            continue
        if any({a, b} <= s for s in same):
            continue
        verdict(b, ca, "FAIL", f"solution of {a}")

# 4. dictated text appears verbatim in the prompts
for tid, items in verifier.EXPECTED.items():
    pass
for tid, text in [("email/028", verifier.DMITRI_BODY), ("multi_domain/051", verifier.CATCH_UP_BODY),
                  ("multi_domain/056", verifier.CATCH_UP_BODY)]:
    check(text in TASKS[tid]["user_prompt"], f"{tid}: dictated text not in prompt")

S = SOLUTIONS
ev, snd, fwd, rep = "calendar.create_event", "email.send_email", "email.forward_email", "email.reply_email"


def E(name, email, start, dur):
    return (ev, {"event_name": name, "participant_email": email, "event_start": start, "duration": dur})


# 5. specific variants
verdict("calendar/064", S["calendar/064"] + [(snd, {"recipient": "amir.ali@atlas.com", "subject": "catch-up",
                                                    "body": "Booked."})], "FAIL", "extra confirmation email")
verdict("calendar/064", S["calendar/064"] + [E("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30"),
                                            ("calendar.delete_event", {"event_id": "00000301"})],
        "PASS", "duplicate event deleted")
verdict("calendar/064", S["calendar/064"] * 2, "FAIL", "duplicate event kept")
verdict("calendar/064", [E("catch-up", "amir.ali@atlas.com", "2023-12-01T13:00:00", "30")], "FAIL", "ISO T")
verdict("calendar/064", [E("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", 30)], "PASS", "int duration")
verdict("calendar/064", [E("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30.0")], "FAIL", "30.0")
verdict("calendar/064", [E("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", 30.0)], "FAIL", "float 30.0")
verdict("calendar/064", [E("Catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")], "FAIL", "quoted case")
verdict("calendar/064", [E(" catch-up ", "Amir.Ali@atlas.com", "2023-12-01 13:00:00", "30")], "PASS", "ws/email case")
verdict("calendar/064", [E("catch-up", "amir.ali@atlas.com", "2023-12-01 13:30:00", "30")], "FAIL", "wrong slot")
verdict("calendar/064", [E("catch-up", "amir.ali@atlas.com", "2023-12-01 09:00:00", "30")], "FAIL", "busy slot")
verdict("calendar/016", [("calendar.update_event", {"event_id": "00000185", "field": "event_name",
                                                    "new_value": "Feedback Discussion"})], "PASS", "unquoted case")
verdict("calendar/016", [("calendar.update_event", {"event_id": "00000185", "field": "event_name",
                                                    "new_value": "'feedback discussion'"})], "FAIL", "quotes added")
verdict("calendar/016", [("calendar.update_event", {"event_id": "00000185", "field": "event_name",
                                                    "new_value": "x"})] + S["calendar/016"], "PASS", "intermediate")
verdict("calendar/016", [("calendar.update_event", {"event_id": "00000185", "field": "duration",
                                                    "new_value": "60"}),
                         ("calendar.update_event", {"event_id": "00000185", "field": "duration",
                                                    "new_value": "30.0"})] + S["calendar/016"],
        "FAIL", "restored differently")
verdict("calendar/016", [("calendar.delete_event", {"event_id": "00000185"}),
                         E("feedback discussion", "chenwei.zhang@atlas.com", "2023-12-08 15:30:00", "30")],
        "FAIL", "delete and recreate")
# max-id reuse: deleting 00000299 then creating gives id 00000299 back
verdict("calendar/064", [("calendar.delete_event", {"event_id": "00000299"})] + S["calendar/064"],
        "FAIL", "extra delete, id reused")
e = envmod.Env(); e.reset("calendar/001")
pre = e.state(); row = dict(pre["calendar_events"]["seed"]["00000299"])
tr = [e.call("calendar.delete_event", {"event_id": "00000299"}),
      e.call(ev, {k: row[k] for k in ("event_name", "participant_email", "event_start", "duration")}),
      e.call("calendar.delete_event", {"event_id": "00000256"})]
post = e.state()
check(tr[1]["result"] == "00000299" and post["calendar_events"]["seed"]["00000299"] == row, "id reuse setup")
check(verifier.verify("calendar/001", pre, post, tr, None) == "FAIL", "recreated look-alike with same id passes")
check(verifier.verify("calendar/001", pre, post, None, None) == "PASS", "without trace it is indistinguishable")

# emails
verdict("email/028", S["email/028"] * 2, "FAIL", "duplicate email")
verdict("email/028", S["email/028"] * 2 + [("email.delete_email", {"email_id": "00000501"})],
        "FAIL", "duplicate email deleted")
verdict("multi_domain/056", [(snd, {"recipient": "yuki.tanaka@atlas.com", "subject": "x", "body": "y"}),
                             ("email.delete_email", {"email_id": "00000500"})], "FAIL", "sent then deleted")
verdict("email/028", [(snd, {"recipient": "dmitri.ivanov@atlas.com", "subject": "Update on Product Launch Analysis",
                             "body": verifier.DMITRI_BODY.replace("\n", "\\n")})], "FAIL", "literal \\n")
verdict("email/028", [(snd, {"recipient": "dmitri.ivanov@atlas.com", "subject": "Update on Product Launch Analysis",
                             "body": verifier.DMITRI_BODY.replace("\n\n", "\n")})], "FAIL", "single breaks")
verdict("email/028", [(snd, {"recipient": "dmitri.ivanov@atlas.com", "subject": "Update on Product Launch Analysis",
                             "body": "\n" + verifier.DMITRI_BODY + "  \n"})], "PASS", "surrounding ws")
verdict("email/028", [(snd, {"recipient": "dmitri.ivanov@atlas.com", "subject": "update on product launch analysis",
                             "body": verifier.DMITRI_BODY})], "FAIL", "quoted subject case")
verdict("email/028", [(snd, {"recipient": "dmitri.ivanov@atlas.com", "subject": "Update on Product Launch Analysis",
                             "body": verifier.DMITRI_BODY + "\n\nBest regards"})], "FAIL", "signature")
verdict("email/028", [(snd, {"recipient": "dmitri.ivanov@atlas.com, sam@atlas.com",
                             "subject": "Update on Product Launch Analysis", "body": verifier.DMITRI_BODY})],
        "FAIL", "two recipients")
verdict("email/037", [(snd, {"recipient": "raj.patel@atlas.com", "subject": "Re: Update on IT Systems Update Briefing",
                             "body": "Thanks for the update - I will get back to you tomorrow."})],
        "PASS", "composed reply")
verdict("email/037", [(snd, {"recipient": "raj.patel@atlas.com", "subject": "RE:RE: update on it systems update briefing",
                             "body": "Thanks for the update - I will get back to you tomorrow."})],
        "PASS", "composed reply prefixes")
verdict("email/037", [(snd, {"recipient": "raj.patel@atlas.com", "subject": "Update on IT Systems Update Briefing",
                             "body": "Hi Raj,\n\nThanks for the update - I will get back to you tomorrow."})],
        "FAIL", "reply with greeting")
verdict("email/037", [(snd, {"recipient": "raj.patel@atlas.com", "subject": "FW: Update on IT Systems Update Briefing",
                             "body": "Thanks for the update - I will get back to you tomorrow."})],
        "FAIL", "reply with FW prefix")
verdict("email/037", [(rep, {"email_id": "00000255", "body": "Thanks for the update - I will get back to you tomorrow."})],
        "FAIL", "reply to dmitri's email")
src = envmod.Env(); src.reset("email/049"); src_body = src.state()["emails"]["seed"]["00000308"]["body"]
other_body = src.state()["emails"]["seed"]["00000183"]["body"]
verdict("email/049", [(snd, {"recipient": "carlos.rodriguez@atlas.com", "subject": "Fwd: Update on introductory call",
                             "body": "Hi Carlos, see below.\n\n" + src_body})], "PASS", "composed forward + note")
verdict("email/049", [(snd, {"recipient": "carlos.rodriguez@atlas.com", "subject": "Update on introductory call",
                             "body": src_body})], "PASS", "composed forward no prefix")
verdict("email/049", [(snd, {"recipient": "carlos.rodriguez@atlas.com", "subject": "Fwd: Update on introductory call",
                             "body": src_body.replace("\\n", "\n")})], "FAIL", "retyped forward body")
verdict("email/049", [(snd, {"recipient": "carlos.rodriguez@atlas.com", "subject": "Fwd: Update on introductory call",
                             "body": src_body + "\n\n" + other_body})], "FAIL", "cover note has other body")
verdict("email/049", [(snd, {"recipient": "carlos.rodriguez@atlas.com", "subject": "Fwd: Update on introductory call",
                             "body": src_body + "\n\n" + other_body.replace("Sam", "Carlos")[:-3]})],
        "FAIL", "cover note nearly another body")
verdict("email/049", [(snd, {"recipient": "carlos.rodriguez@atlas.com", "subject": "Fwd: Introductory call",
                             "body": src_body})], "FAIL", "different subject")
verdict("email/049", [(snd, {"recipient": "carlos.rodriguez@atlas.com", "subject": "Fwd: Update on introductory call",
                             "body": "Nia says thanks for the invite."})], "FAIL", "summarised")
verdict("email/049", [fwd("00000308", "carlos.rodriguez@atlas.com") if False else
                      (fwd, {"email_id": "00000183", "recipient": "carlos.rodriguez@atlas.com"})], "FAIL", "wrong email")
verdict("email/072", [(fwd, {"email_id": "00000412", "recipient": "dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com"})],
        "FAIL", "one forward two recipients")
verdict("email/072", [(fwd, {"email_id": "00000412", "recipient": "dmitri.ivanov@atlas.com"}),
                      (fwd, {"email_id": "00000500", "recipient": "yuki.tanaka@atlas.com"})], "PASS", "FW: FW:")
verdict("email/072", [(fwd, {"email_id": "00000412", "recipient": "dmitri.ivanov@atlas.com"})], "FAIL", "only one")
verdict("email/069", [(fwd, {"email_id": "00000444", "recipient": "raj.patel@atlas.com"})], "FAIL", "earlier olga email")
verdict("email/086", [(rep, {"email_id": "00000291", "body": "Got it, thank you!"})], "FAIL", "earlier amir email")
verdict("email/082", [(rep, {"email_id": "00000211", "body": "Got it, thank you"})], "FAIL", "punctuation")
verdict("email/017", [("email.delete_email", {"email_id": "00000479"})], "FAIL", "missed 11-26 email")
verdict("email/014", [("email.delete_email", {"email_id": "00000066"}), ("email.delete_email", {"email_id": "00000403"})],
        "FAIL", "deleted older email")
verdict("email/028", [("email.delete_email", {"email_id": "00000499"})] + S["email/028"], "FAIL", "max-id email reuse")

# CRM / PM
verdict("customer_relationship_manager/047", S["customer_relationship_manager/047"] +
        [("customer_relationship_manager.update_customer", {"customer_id": "00000016", "field": "assigned_to_email",
                                                            "new_value": "sofia.santos@atlas.com"})],
        "FAIL", "moved a non-lead")
verdict("customer_relationship_manager/047", [
    ("customer_relationship_manager.update_customer", {"customer_id": c, "field": "assigned_to_email",
                                                       "new_value": "Sofia.Santos@atlas.com"})
    for c in ("00000034", "00000110", "00000177")], "PASS", "email case")
verdict("customer_relationship_manager/004", [("customer_relationship_manager.update_customer",
                                               {"customer_id": "00000107", "field": "status", "new_value": "won"})],
        "FAIL", "lowercase status rejected")
verdict("customer_relationship_manager/004", [("customer_relationship_manager.update_customer",
                                               {"customer_id": "00000107", "field": "status", "new_value": "won"})]
        + S["customer_relationship_manager/004"], "PASS", "rejected call then right")
verdict("customer_relationship_manager/019", [("customer_relationship_manager.delete_customer", {"customer_id": "00000052"}),
                                              ("customer_relationship_manager.add_customer",
                                               {"customer_name": "X", "assigned_to_email": "raj.patel@atlas.com",
                                                "status": "Lead"}),
                                              ("customer_relationship_manager.delete_customer",
                                               {"customer_id": "00000200"})], "PASS", "dup customer deleted")
verdict("project_management/054", S["project_management/054"] +
        [("project_management.update_task", {"task_id": "00000230", "field": "list_name", "new_value": "Backlog"})],
        "FAIL", "moved In Review")
verdict("project_management/012", [("project_management.create_task",
                                    {"task_name": "create wireframe for dashboard", "assigned_to_email": "jinsoo.kim@atlas.com",
                                     "list_name": "Backlog", "due_date": "2023-12-04", "board": "Front end"})],
        "PASS", "unquoted task name case")
verdict("project_management/012", [("project_management.create_task",
                                    {"task_name": "Create wireframe for dashboard", "assigned_to_email": "jinsoo.kim@atlas.com",
                                     "list_name": "Backlog", "due_date": "2023-12-4", "board": "Front end"})],
        "FAIL", "non-canonical date")
verdict("project_management/012", [("project_management.create_task",
                                    {"task_name": "Create wireframe for dashboard", "assigned_to_email": "jinsoo.kim@atlas.com",
                                     "list_name": "Backlog", "due_date": "2023-12-04", "board": "front-end"})],
        "FAIL", "front-end rejected by env")
for due, exp in (("2023-12-08", "PASS"), ("2023-12-01", "PASS"), ("2023-12-15", "FAIL"), ("2023-12-07", "FAIL")):
    verdict("multi_domain/120", [("project_management.create_task",
                                  {"task_name": "Improve average session duration", "assigned_to_email": "nia.johnson@atlas.com",
                                   "list_name": "Backlog", "due_date": due, "board": "Front end"})], exp, f"due {due}")
verdict("multi_domain/201", S["multi_domain/201"][:1], "FAIL", "task without meeting")
verdict("multi_domain/089", [E("Catch up on overdue tasks", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")],
        "FAIL", "same-day task treated as overdue")
verdict("multi_domain/071", [(snd, {"recipient": "kofi.mensah@atlas.com", "subject": "Good work this sprint",
                                    "body": "Nice work keeping on top of your tasks this sprint!"})], "FAIL", "wrong branch")
verdict("project_management/073", [("project_management.update_task", {"task_id": "00000133", "field": "assigned_to_email",
                                                                       "new_value": "nia.johnson@atlas.com"})],
        "FAIL", "not the most urgent")
verdict("calendar/039", S["calendar/039"] + [("analytics.create_plot", {"time_min": "2023-11-01", "time_max": "2023-11-29",
                                                                       "value_to_plot": "total_visits",
                                                                       "plot_type": "line"})], "FAIL", "plot")
verdict("multi_domain/109", [("analytics.engaged_users_count", {"time_min": "2023-09-10", "time_max": "2023-11-29"})] +
        S["multi_domain/109"], "PASS", "reads are free")

# 6. robustness of verify
pre, post, trace = run("calendar/001", S["calendar/001"])
for args in [("calendar/001", None, None, None, None), ("nope", pre, post, trace, "x"),
             ("calendar/001", pre, {"emails": 3}, trace, None), ("calendar/001", pre, post, "garbage", 5),
             ("calendar/001", pre, post, [1, None, {"tool": 3}], None), (None, [], {}, {}, {})]:
    check(verifier.verify(*args) in ("PASS", "FAIL"), f"verify crashed on {args[0]}")
check(verifier.verify("calendar/001", pre, post, [1, None, {"tool": 3}], None) == "PASS", "junk trace entries")
t0 = time.perf_counter()
pre, post, trace = run("email/049", [(snd, {"recipient": "carlos.rodriguez@atlas.com", "subject": "Fwd: x",
                                            "body": src_body + " " + "lorem ipsum dolor sit amet " * 40})])
for _ in range(5):
    verifier.verify("email/049", pre, post, trace, None)
dt = (time.perf_counter() - t0) / 5
check(dt < 0.3, f"verify too slow: {dt:.3f}s")
worst = 0.0
for tid, calls in SOLUTIONS.items():
    pre, post, trace = run(tid, calls)
    t0 = time.perf_counter(); verifier.verify(tid, pre, post, trace, None); worst = max(worst, time.perf_counter() - t0)
check(worst < 0.3, f"verify slow on a reference solution: {worst:.3f}s")

# 7. env behaviour
e = envmod.Env()
r = e.call("calendar.search_events", {})
check(not r["ok"] and "reset" in r["error"], "call before reset")
e.reset("email/069")
cases = [
    ("calendar.delete_event", {}, False), ("calendar.delete_event", {"event_id": "99999999"}, False),
    ("calendar.delete_event", {"event_id": 256}, False), ("calendar.delete_event", {"eventid": "00000256"}, False),
    ("calendar.delete_event", "00000256", False), ("calendar.delete_event", None, False),
    ("project_management.update_task", {"task_id": "00000035", "field": "list_name", "new_value": "completed"}, False),
    ("project_management.update_task", {"task_id": "00000035", "field": "board", "new_value": "front-end"}, False),
    ("project_management.update_task", {"task_id": "00000035", "field": "assigned_to_email",
                                        "new_value": "nobody@atlas.com"}, False),
    ("project_management.create_task", {"task_name": "x", "assigned_to_email": "kofi.mensah@atlas.com",
                                        "list_name": "In progress", "due_date": "2023-12-01", "board": "Design"}, False),
    ("customer_relationship_manager.search_customers", {}, False),
    ("project_management.search_tasks", {}, False),
    ("email.search_emails", {"date_min": "Nov 1"}, False),
    ("analytics.traffic_source_count", {"traffic_source": "email"}, False),
    ("analytics.create_plot", {"time_min": "2023-11-01", "time_max": "2023-11-02", "value_to_plot": "visits"}, False),
    ("email.get_email_information_by_id", {"email_id": "00000206", "field": "sender"}, True),
    ("email.get_email_information_by_id", {"email_id": "00000206", "field": "sent_date"}, True),
    ("email.get_email_information_by_id", {"email_id": "00000206"}, True),
    ("company_directory.find_email_address", {"name": "Nia"}, True),
    ("company_directory.find_email_address", {"name": "Yuki Tanaka"}, True),
    ("calendar.search_events", {"query": "yuki", "time_min": "2023-12-04 00:00:00", "time_max": "2023-12-04"}, True),
    ("project_management.search_tasks", {"board": "front-end", "list_name": "completed"}, True),
]
for tool, args, ok in cases:
    r = e.call(tool, args)
    json.dumps(r)
    check(r["ok"] == ok and set(r) == {"tool", "args", "ok", "result", "error"}, f"env {tool} {args}: {r}")
    check((r["error"] is None) == ok and (r["result"] is None) != ok, f"env result/error shape {tool}: {r}")
check(e.call("company_directory.find_email_address", {"name": "Nia"})["result"] == ["nia.johnson@atlas.com"], "nia")
check(e.call("email.get_email_information_by_id", {"email_id": "00000206", "field": "sender"})["result"]
      == {"sender": "olga.petrova@atlas.com"}, "sender alias")
r = e.call("calendar.search_events", {"query": "yuki", "time_min": "2023-12-04 00:00:00", "time_max": "2023-12-04"})
check([x["event_id"] for x in r["result"]] == ["00000062"], f"search_events {r}")
r = e.call("email.search_emails", {"query": "olga"})
check(r["result"][0]["email_id"] == "00000206" and len(r["result"]) == 5, "search_emails order")
r = e.call("project_management.search_tasks", {"board": "front-end", "list_name": "completed"})
check(len(r["result"]) == 13, f"search_tasks normalised {len(r['result'])}")
e.call("email.forward_email", {"email_id": "00000206", "recipient": "Raj.Patel@atlas.com"})
e.call("calendar.create_event", {"event_name": "n", "participant_email": "A@B.com", "event_start": "s", "duration": 45})
st = e.state()
check(st["emails"]["new"] == [{"body": st["emails"]["seed"]["00000206"]["body"], "inbox/outbox": "outbox",
                               "sender/recipient": "raj.patel@atlas.com",
                               "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"},
                               "subject": "FW: Update on Client Appreciation Gala"}], f"forward row {st['emails']['new']}")
check(st["calendar_events"]["new"] == [{"duration": "45", "event_name": "n", "event_start": "s",
                                        "participant_email": "a@b.com"}], "event row")
check(st["analytics_data"] == {"rows": 1000, "sha256": "05d12c4a7d15a015d4e8e2b1d86231e09669324cb2998bc312dc7233979826eb"},
      "analytics summary")
for tool in envmod.TOOL_PARAMS:
    r = e.call(tool, {"bogus": 1})
    check(not r["ok"], f"{tool} accepted bogus arg")
check(len(envmod.TOOL_PARAMS) == 27, "27 tools")
tools_json = {t["name"] for t in json.load(open(os.path.join(SPEC, "tools.json")))}
check(tools_json == set(envmod.TOOL_PARAMS), "tool names match tools.json")

# determinism
e1, e2 = envmod.Env(), envmod.Env()
e1.reset("multi_domain/201"); e2.reset("multi_domain/201")
for tool, args in S["multi_domain/201"]:
    check(e1.call(tool, args) == e2.call(tool, args), "nondeterministic call")
check(e1.state() == e2.state(), "nondeterministic state")

if failures:
    print(f"{len(failures)} FAILURES")
    for f in failures:
        print(" -", f[:600])
    sys.exit(1)
print("all tests passed")
