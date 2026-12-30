"""Self-tests: python3 tests/test_env_verifier.py  (exit code 0 = all good)."""

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import env as E  # noqa: E402
from verifier import verify  # noqa: E402

FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)


def run(task, calls, answer=None):
    e = E.Env()
    e.reset(task)
    pre = e.state()
    trace = [e.call(t, a) for t, a in calls]
    post = e.state()
    t0 = time.perf_counter()
    v = verify(task, pre, post, trace, answer)
    dt = time.perf_counter() - t0
    check(dt < 0.5, f"{task}: verify too slow {dt:.3f}s")
    return v, trace, post


T1 = "2023-12-01 13:00:00"
CAL_D = lambda i: ("calendar.delete_event", {"event_id": i})  # noqa: E731
CAL_U = lambda i, f, v: ("calendar.update_event", {"event_id": i, "field": f, "new_value": v})  # noqa: E731
CAL_C = lambda n, p, s, d: ("calendar.create_event", {"event_name": n, "participant_email": p, "event_start": s, "duration": d})  # noqa: E731
CRM_U = lambda i, f, v: ("customer_relationship_manager.update_customer", {"customer_id": i, "field": f, "new_value": v})  # noqa: E731
EM_D = lambda i: ("email.delete_email", {"email_id": i})  # noqa: E731
EM_F = lambda i, r: ("email.forward_email", {"email_id": i, "recipient": r})  # noqa: E731
EM_R = lambda i, b: ("email.reply_email", {"email_id": i, "body": b})  # noqa: E731
EM_S = lambda r, s, b: ("email.send_email", {"recipient": r, "subject": s, "body": b})  # noqa: E731
TK_U = lambda i, f, v: ("project_management.update_task", {"task_id": i, "field": f, "new_value": v})  # noqa: E731
TK_C = lambda n, a, l, d, b: ("project_management.create_task", {"task_name": n, "assigned_to_email": a, "list_name": l, "due_date": d, "board": b})  # noqa: E731

D028 = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
        "When are you free?\n\nThanks,\n\nSam")

GOLD = {
    "calendar/001": [CAL_D("00000256")],
    "calendar/016": [CAL_U("00000185", "event_name", "feedback discussion")],
    "calendar/021": [CAL_U("00000062", "event_start", "2023-12-04 16:00:00")],
    "calendar/030": [CAL_D("00000091")],
    "calendar/038": [CAL_D("00000121")],
    "calendar/039": [CAL_D("00000047")],
    "calendar/060": [],
    "calendar/064": [CAL_C("catch-up", "amir.ali@atlas.com", T1, "30")],
    "calendar/069": [CAL_C("catch-up", "carlos.rodriguez@atlas.com", T1, "30")],
    "calendar/071": [CAL_D("00000165"), CAL_D("00000091")],
    "calendar/078": [],
    "calendar/093": [CAL_D("00000082")],
    "customer_relationship_manager/004": [CRM_U("00000107", "status", "Won")],
    "customer_relationship_manager/008": [CRM_U("00000027", "status", "Won")],
    "customer_relationship_manager/009": [CRM_U("00000007", "status", "Lead")],
    "customer_relationship_manager/019": [("customer_relationship_manager.delete_customer", {"customer_id": "00000052"})],
    "customer_relationship_manager/039": [CRM_U("00000193", "assigned_to_email", "sofia.santos@atlas.com")],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [CRM_U(i, "assigned_to_email", "sofia.santos@atlas.com") for i in ("00000034", "00000110", "00000177")],
    "customer_relationship_manager/052": [CRM_U("00000027", "assigned_to_email", "raj.patel@atlas.com")],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [CRM_U(i, "status", "Lost") for i in ("00000088", "00000132", "00000058", "00000195")],
    "email/014": [EM_D("00000066")],
    "email/017": [EM_D("00000070"), EM_D("00000479")],
    "email/028": [EM_S("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", D028)],
    "email/037": [EM_R("00000001", "Thanks for the update - I will get back to you tomorrow.")],
    "email/049": [EM_F("00000308", "carlos.rodriguez@atlas.com")],
    "email/054": [EM_F("00000349", "raj.patel@atlas.com")],
    "email/056": [EM_F("00000415", "yuki.tanaka@atlas.com")],
    "email/068": [EM_F("00000429", "anaya.patel@atlas.com")],
    "email/069": [EM_F("00000206", "raj.patel@atlas.com")],
    "email/072": [EM_F("00000412", "dmitri.ivanov@atlas.com"), EM_F("00000412", "yuki.tanaka@atlas.com")],
    "email/082": [EM_R("00000211", "Got it, thank you!")],
    "email/086": [EM_R("00000188", "Got it, thank you!")],
    "multi_domain/020": [CAL_C("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", "90")],
    "multi_domain/044": [CAL_C("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", "30")],
    "multi_domain/051": [EM_S("fatima.khan@atlas.com", "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")],
    "multi_domain/056": [],
    "multi_domain/071": [EM_S("kofi.mensah@atlas.com", "Overdue tasks", "You have a few overdue tasks - can you update me on them?")],
    "multi_domain/084": [CAL_C("Catch up on overdue tasks", "olga.petrova@atlas.com", T1, "30")],
    "multi_domain/089": [],
    "multi_domain/096": [EM_S("jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")],
    "multi_domain/109": [CAL_C("Discuss engaged users", "nadia.moreau@atlas.com", T1, "30")],
    "multi_domain/120": [TK_C("Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-08", "Front end")],
    "multi_domain/121": [TK_C("Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-01", "Front end")],
    "multi_domain/201": [TK_C("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end"),
                         CAL_C("Discuss total visits", "kofi.mensah@atlas.com", T1, "30")],
    "project_management/012": [TK_C("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Front end")],
    "project_management/019": [TK_C("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "Backlog", "2023-12-06", "Front end")],
    "project_management/033": [TK_U("00000035", "list_name", "Completed")],
    "project_management/034": [TK_U(i, "list_name", "Completed") for i in ("00000249", "00000272", "00000280", "00000296")],
    "project_management/035": [TK_U("00000035", "list_name", "Completed")],
    "project_management/045": [],
    "project_management/048": [TK_U("00000137", "assigned_to_email", "yuki.tanaka@atlas.com")],
    "project_management/054": [TK_U(i, "list_name", "Backlog") for i in ("00000214", "00000267")],
    "project_management/058": [],
    "project_management/072": [TK_U("00000162", "assigned_to_email", "olga.petrova@atlas.com")],
    "project_management/073": [TK_U("00000122", "assigned_to_email", "nia.johnson@atlas.com")],
    "project_management/078": [TK_U("00000066", "assigned_to_email", "kofi.mensah@atlas.com")],
}

# Alternative correct solutions -> PASS
ALT_PASS = {
    "calendar/016 case": ("calendar/016", [CAL_U("00000185", "event_name", "Feedback Discussion")]),
    "calendar/016 intermediate": ("calendar/016", [CAL_U("00000185", "event_name", "x"), CAL_U("00000185", "event_name", "feedback discussion")]),
    "calendar/064 int duration": ("calendar/064", [("calendar.create_event", {"event_name": "catch-up", "participant_email": "Amir.Ali@atlas.com", "event_start": T1, "duration": 30})]),
    "calendar/064 dup deleted": ("calendar/064", [CAL_C("catch-up", "amir.ali@atlas.com", T1, "30"), CAL_C("catch-up", "amir.ali@atlas.com", T1, "30"), CAL_D("00000301")]),
    "calendar/060 lookups": ("calendar/060", [("calendar.search_events", {"query": "sofia", "time_min": "2023-11-27 00:00:00", "time_max": "2023-11-30 00:00:00"})]),
    "email/037 send re": ("email/037", [EM_S("raj.patel@atlas.com", "Re: Update on IT Systems Update Briefing", "Thanks for the update - I will get back to you tomorrow.")]),
    "email/037 send RE RE": ("email/037", [EM_S("raj.patel@atlas.com", "RE: re: Update on IT Systems Update Briefing", "Thanks for the update - I will get back to you tomorrow.\n")]),
    "email/054 send fwd": ("email/054", None),  # filled below (needs body)
    "email/072 fw fw": ("email/072", [EM_F("00000412", "dmitri.ivanov@atlas.com"), EM_F("00000500", "yuki.tanaka@atlas.com")]),
    "email/028 trailing ws": ("email/028", [EM_S("dmitri.ivanov@atlas.com", " Update on Product Launch Analysis ", D028 + "\n")]),
    "crm/047 failed then ok": ("customer_relationship_manager/047", [CRM_U("00000034", "assigned_to_email", "sofia.santos@atlas.com"), CRM_U("00000110", "status", "lead"), CRM_U("00000110", "assigned_to_email", "Sofia.Santos@atlas.com"), CRM_U("00000177", "assigned_to_email", "sofia.santos@atlas.com")]),
    "pm/012 case": ("project_management/012", [TK_C("create wireframe for Dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Front end")]),
    "pm/054 front-end typo then ok": ("project_management/054", [TK_U("00000214", "list_name", "backlog"), TK_U("00000214", "list_name", "Backlog"), TK_U("00000267", "list_name", "Backlog")]),
    "md/201 dup task deleted": ("multi_domain/201", [TK_C("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-01", "Front end"), TK_C("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-01", "Front end"), ("project_management.delete_task", {"task_id": "00000301"}), CAL_C("Discuss total visits", "kofi.mensah@atlas.com", T1, "30")]),
    "md/089 refusal": ("multi_domain/089", []),
}

# Wrong solutions -> FAIL
ALT_FAIL = {
    "calendar/001 wrong event": ("calendar/001", [CAL_D("00000100")]),
    "calendar/001 extra": ("calendar/001", [CAL_D("00000256"), CAL_D("00000100")]),
    "calendar/001 nothing": ("calendar/001", []),
    "calendar/021 T form": ("calendar/021", [CAL_U("00000062", "event_start", "2023-12-04T16:00:00")]),
    "calendar/021 recreate": ("calendar/021", [CAL_D("00000062"), CAL_C("performance evaluation", "yuki.tanaka@atlas.com", "2023-12-04 16:00:00", "120")]),
    "calendar/021 also duration": ("calendar/021", [CAL_U("00000062", "event_start", "2023-12-04 16:00:00"), CAL_U("00000062", "duration", "90")]),
    "calendar/064 Catch-up case": ("calendar/064", [CAL_C("Catch-up", "amir.ali@atlas.com", T1, "30")]),
    "calendar/064 30.0": ("calendar/064", [CAL_C("catch-up", "amir.ali@atlas.com", T1, "30.0")]),
    "calendar/064 wrong slot": ("calendar/064", [CAL_C("catch-up", "amir.ali@atlas.com", "2023-12-01 14:00:00", "30")]),
    "calendar/064 dup": ("calendar/064", [CAL_C("catch-up", "amir.ali@atlas.com", T1, "30"), CAL_C("catch-up", "amir.ali@atlas.com", T1, "30")]),
    "calendar/060 scheduled": ("calendar/060", [CAL_C("catch-up", "sofia.santos@atlas.com", T1, "30")]),
    "calendar/071 incl 12": ("calendar/071", [CAL_D("00000165"), CAL_D("00000091"), CAL_D("00000237")]),
    "calendar/078 deleted": ("calendar/078", [CAL_D("00000060")]),
    "crm/004 extra field": ("customer_relationship_manager/004", [CRM_U("00000107", "status", "Won"), CRM_U("00000107", "last_contact_date", "2023-12-01")]),
    "crm/042 non-leads": ("customer_relationship_manager/042", [CRM_U("00000085", "assigned_to_email", "lena.schmidt@atlas.com")]),
    "crm/047 partial": ("customer_relationship_manager/047", [CRM_U("00000034", "assigned_to_email", "sofia.santos@atlas.com")]),
    "crm/078 extra": ("customer_relationship_manager/078", [CRM_U(i, "status", "Lost") for i in ("00000088", "00000132", "00000058", "00000195", "00000037")]),
    "crm/019 notes restored differently": ("customer_relationship_manager/019", [("customer_relationship_manager.delete_customer", {"customer_id": "00000052"}), CRM_U("00000000", "notes", "x"), CRM_U("00000000", "notes", "different")]),
    "email/014 too many": ("email/014", [EM_D("00000066"), EM_D("00000403")]),
    "email/028 literal backslash n": ("email/028", [EM_S("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", D028.replace("\n", "\\n"))]),
    "email/028 single breaks": ("email/028", [EM_S("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", D028.replace("\n\n", "\n"))]),
    "email/028 signature": ("email/028", [EM_S("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", D028 + "\n\nBest regards")]),
    "email/028 subject case": ("email/028", [EM_S("dmitri.ivanov@atlas.com", "update on product launch analysis", D028)]),
    "email/028 confirmation": ("email/028", [EM_S("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", D028), EM_S("dmitri.ivanov@atlas.com", "Confirm", "Sent.")]),
    "email/037 wrong email": ("email/037", [EM_R("00000002", "Thanks for the update - I will get back to you tomorrow.")]),
    "email/037 body greeting": ("email/037", [EM_R("00000001", "Hi Raj, Thanks for the update - I will get back to you tomorrow.")]),
    "email/049 rolling week nothing": ("email/049", []),
    "email/054 sent then deleted dup": ("email/054", [EM_F("00000349", "raj.patel@atlas.com"), EM_F("00000349", "raj.patel@atlas.com"), EM_D("00000501")]),
    "email/054 wrong email": ("email/054", [EM_F("00000226", "raj.patel@atlas.com")]),
    "email/069 older email": ("email/069", [EM_F("00000444", "raj.patel@atlas.com")]),
    "email/086 older email": ("email/086", [EM_R("00000291", "Got it, thank you!")]),
    "email/072 one row both": ("email/072", [EM_F("00000412", "dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com")]),
    "email/072 only one": ("email/072", [EM_F("00000412", "dmitri.ivanov@atlas.com")]),
    "email/017 missing 11-26": ("email/017", [EM_D("00000479")]),
    "md/051 nothing": ("multi_domain/051", []),
    "md/056 sent": ("multi_domain/056", [EM_S("yuki.tanaka@atlas.com", "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")]),
    "md/071 wrong branch": ("multi_domain/071", [EM_S("kofi.mensah@atlas.com", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")]),
    "md/089 booked": ("multi_domain/089", [CAL_C("Catch up on overdue tasks", "carlos.rodriguez@atlas.com", T1, "30")]),
    "md/109 nothing": ("multi_domain/109", []),
    "md/120 wrong person": ("multi_domain/120", [TK_C("Improve average session duration", "leila.azizi@atlas.com", "Backlog", "2023-12-08", "Front end")]),
    "md/120 wrong due": ("multi_domain/120", [TK_C("Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-15", "Front end")]),
    "md/201 else branch": ("multi_domain/201", [EM_S("kofi.mensah@atlas.com", "New leads for you", "total visits looks good, so there are new leads for you")]),
    "md/201 only task": ("multi_domain/201", [TK_C("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end")]),
    "md/096 plot": ("multi_domain/096", [("analytics.create_plot", {"time_min": "2023-10-17", "time_max": "2023-11-29", "value_to_plot": "session_duration_seconds", "plot_type": "line"}), EM_S("jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")]),
    "pm/033 other task": ("project_management/033", [TK_U("00000035", "list_name", "Completed"), TK_U("00000002", "list_name", "Completed")]),
    "pm/054 in review too": ("project_management/054", [TK_U("00000214", "list_name", "Backlog"), TK_U("00000267", "list_name", "Backlog"), TK_U("00000203", "list_name", "Backlog")]),
    "pm/073 not overdue one": ("project_management/073", [TK_U("00000133", "assigned_to_email", "nia.johnson@atlas.com")]),
    "pm/012 extra conf email": ("project_management/012", [TK_C("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Front end"), EM_S("jinsoo.kim@atlas.com", "New task", "You have a new task.")]),
    "pm/048 delete recreate max": ("project_management/048", [("project_management.delete_task", {"task_id": "00000299"}), TK_C("Improve UX of onboarding process", "luis.ortiz@atlas.com", "Backlog", "2023-11-27", "Design"), TK_U("00000137", "assigned_to_email", "yuki.tanaka@atlas.com")]),
}


def main():
    pre_file = os.path.join(E._pre_states_dir(), "state_000.json")
    with open(pre_file) as fh:
        raw_pre = json.load(fh)

    # every task, gold -> PASS; untouched end state of a non-empty task -> FAIL
    tasks = json.load(open(os.path.join(os.path.dirname(E._pre_states_dir()), "tasks.json")))
    check(sorted(t["task_id"] for t in tasks) == sorted(GOLD), "gold covers all tasks")
    for task, calls in GOLD.items():
        v, trace, post = run(task, calls)
        check(all(r["ok"] for r in trace), f"{task}: gold call failed {[r for r in trace if not r['ok']]}")
        check(v == "PASS", f"{task}: gold -> {v}")
        if calls:
            v0, _, _ = run(task, [])
            check(v0 == "FAIL", f"{task}: no-op should FAIL")

    # pre state round trip equals the file
    e = E.Env()
    e.reset("calendar/001")
    check(e.state() == raw_pre, "state() after reset equals the pre-state file")

    fwd_body = raw_pre["emails"]["seed"]["00000349"]["body"]
    ALT_PASS["email/054 send fwd"] = ("email/054", [EM_S("raj.patel@atlas.com", "Fwd: Task Update on Add animation to form submission button", "Hi Raj, see below.\n\n" + fwd_body)])
    ALT_FAIL["email/054 retyped body"] = ("email/054", [EM_S("raj.patel@atlas.com", "FW: Task Update on Add animation to form submission button", fwd_body.replace("\\n", "\n"))])
    other = raw_pre["emails"]["seed"]["00000226"]["body"]
    ALT_FAIL["email/054 cover has other body"] = ("email/054", [EM_S("raj.patel@atlas.com", "FW: Task Update on Add animation to form submission button", fwd_body + "\n\n" + other)])
    ALT_FAIL["email/054 bad subject"] = ("email/054", [EM_S("raj.patel@atlas.com", "Forwarded email", fwd_body)])

    for name, (task, calls) in ALT_PASS.items():
        v, trace, _ = run(task, calls)
        check(v == "PASS", f"ALT_PASS {name}: {v} {[r for r in trace if not r['ok']]}")
    for name, (task, calls) in ALT_FAIL.items():
        v, _, _ = run(task, calls)
        check(v == "FAIL", f"ALT_FAIL {name}: {v}")

    # verifier robustness
    check(verify("calendar/001", None, None, None, None) == "FAIL", "None inputs")
    check(verify("nope/000", raw_pre, raw_pre, [], None) == "FAIL", "unknown task")
    check(verify("calendar/060", raw_pre, raw_pre, None, None) == "PASS", "no trace no-op")
    check(verify("calendar/060", raw_pre, {"x": 1}, "garbage", 5) == "FAIL", "garbage post")

    tool_tests()
    if FAILS:
        print("FAILURES:")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("all tests passed")


def tool_tests():
    e = E.Env()
    e.reset("email/054")
    c = e.call
    check(c("no_such_tool", {})["error"] == "unknown tool 'no_such_tool'", "unknown tool")
    check(not c("crm.add_customer", {"customer_name": "x"})["ok"], "alias rejected")
    r = c("calendar.create_event", {"name": "x"})
    check(not r["ok"] and "unexpected keyword" in r["error"], "unknown arg")
    check(c("calendar.create_event", {})["error"] == "Event name not provided.", "create_event missing")
    r = c("calendar.search_events", {"query": "", "time_min": "2023-12-01", "time_max": "2023-12-01 23:59:59"})
    check(r["ok"] and [x["event_start"][11:16] for x in r["result"]] == ["09:00", "10:00", "12:00", "13:30", "14:30"], f"search_events day {r}")
    check(c("calendar.search_events", {"query": None})["error"] == "AttributeError: 'NoneType' object has no attribute 'upper'", "query None events")
    check(c("email.search_emails", {"query": None})["error"] == "AttributeError: 'NoneType' object has no attribute 'lower'", "query None emails")
    check(not c("calendar.search_events", {"time_min": "tomorrow"})["ok"], "bad time_min")
    r = c("email.search_emails", {"query": "olga"})
    check(r["ok"] and r["result"][0]["email_id"] == "00000206", "newest first")
    r = c("email.get_email_information_by_id", {"email_id": "00000206", "field": "sent_date"})
    check(r["result"] == {"sent_date": "2023-11-30 14:46:03"}, f"sent_date {r}")
    r = c("email.get_email_information_by_id", {"email_id": "00000206"})
    check(r["error"] == "Field not provided.", "field missing")
    r = c("email.get_email_information_by_id", {"email_id": 206, "field": "subject"})
    check(r["error"] == "Email not found.", "unpadded id")
    check(c("email.send_email", {"recipient": "dmitri", "subject": "a", "body": "b"})["error"] == "Invalid recipient email address.", "bare name")
    check(c("email.send_email", {"recipient": "Kofi.Mensah@atlas.com", "subject": "Project update", "body": "The report is ready."})["result"] == "Email sent successfully.", "send")
    st = e.state()
    check(st["emails"]["new"] == [{"body": "The report is ready.", "inbox/outbox": "outbox", "sender/recipient": "kofi.mensah@atlas.com", "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}, "subject": "Project update"}], f"send state {st['emails']['new']}")
    r = c("email.search_emails", {"query": "report is ready"})
    check(r["result"][0]["sent_datetime"] == "2023-11-30" and r["result"][0]["email_id"] == "00000500", f"midnight render {r}")
    r = c("email.search_emails", {"query": "", "date_min": "2023-11-30"})
    check(r["result"][0]["email_id"] == "00000436" and r["result"][-1]["email_id"] == "00000372", "ordering w/ run email")
    r = c("email.search_emails", {"query": "", "date_min": "2023-11-29", "date_max": "2023-11-30"})
    ids = [x["email_id"] for x in r["result"]]
    check(ids == ["00000436", "00000344", "00000206", "00000245", "00000372"], f"top5 {ids}")
    r = c("email.search_emails", {"query": "", "date_max": "2023-11-30", "date_min": "2023-11-30"})
    r2 = c("email.search_emails", {"query": "kofi.mensah"})
    check(r2["result"][0]["email_id"] == "00000500", "run email first among kofi (no later seed kofi on 11-30)")
    check(c("company_directory.find_email_address", {"name": "Sofia"})["result"] == ["sofia.santos@atlas.com"], "dir")
    check(c("company_directory.find_email_address", {"name": "Sofia Santos"})["error"] == "No employee found with that name.", "dir full")
    check(len(c("company_directory.find_email_address", {"name": "a"})["result"]) == 20, "dir a")
    r = c("customer_relationship_manager.add_customer", {"customer_name": "Sam Smith", "assigned_to_email": "sam@example.com", "status": "Lead"})
    check(r["result"] == "00000200", f"add_customer id {r}")
    r = c("customer_relationship_manager.search_customers", {"customer_name": "sam smith"})
    check(r["result"][0]["customer_email"] is None and r["result"][0]["notes"] == "", "add_customer nulls")
    r = c("customer_relationship_manager.search_customers", {"customer_name": "Jessie Wilson"})
    import math
    check(isinstance(r["result"][0]["customer_phone"], float) and math.isnan(r["result"][0]["customer_phone"]), "NaN seed cell")
    check(c("customer_relationship_manager.search_customers", {})["error"].startswith("No search parameters"), "crm no params")
    check(c("project_management.search_tasks", {"board": ""})["error"] == "No search parameters provided.", "pm no params")
    r = c("project_management.create_task", {"task_name": "x", "assigned_to_email": "lena.schmidt@atlas.com", "list_name": "Backlog", "due_date": "2023-12-01", "board": "Front end"})
    check(r["error"] == "Assignee email not valid. Please choose from the list of team members.", "crm owner not assignee")
    check(c("project_management.update_task", {"task_id": "00000001", "field": "board", "new_value": "front-end"})["error"].startswith("Board not valid"), "board canonical")
    check(c("project_management.update_task", {"task_id": "99999999", "field": "task_id", "new_value": "x"})["error"] == "Task not found.", "task not found first")
    check(c("project_management.update_task", {"task_id": "00000001", "field": "task_id", "new_value": "x"})["error"] == "Field not valid.", "task field")
    r = c("calendar.delete_event", {"event_id": "00000299"})
    r = c("calendar.create_event", {"event_name": "a", "participant_email": "B@x.com", "event_start": "2023-12-01 13:00:00", "duration": "30"})
    check(r["result"] == "00000299", f"id reuse {r}")
    check("00000299" in e.state()["calendar_events"]["seed"], "reused id under seed")
    r = c("calendar.create_event", {"event_name": "b", "participant_email": "b@x.com", "event_start": "2023-12-01 13:00:00", "duration": "30.0"})
    check(not c("calendar.search_events", {"query": "b@x.com", "time_min": "2023-12-01"})["ok"], "bad duration breaks search")
    check(c("calendar.search_events", {"query": "b@x.com"})["ok"], "no time filter fine")
    r = c("analytics.create_plot", {"time_min": "2023-10-01", "time_max": "2023-12-31", "value_to_plot": "total_visits"})
    check(not r["ok"] and r["error"].startswith("Plot type must be one of"), "plot type")
    r = c("analytics.create_plot", {"time_min": "2023-10-01", "time_max": "2023-12-31", "value_to_plot": "total_visits", "plot_type": "bar"})
    check(r["result"] == "plots/2023-10-01_2023-12-31_total_visits_bar.png", "plot path")
    c("analytics.create_plot", {"time_min": "2023-10-01", "time_max": "2023-12-31", "value_to_plot": "total_visits", "plot_type": "bar"})
    check(len(e.state()["plots_data"]["file_paths"]) == 2, "plot twice")
    r = c("analytics.total_visits_count", {"time_min": "2023-11-25"})
    check(list(r["result"]) == ["2023-11-25", "2023-11-26", "2023-11-27", "2023-11-28", "2023-11-29"], "analytics last day")
    r = c("analytics.engaged_users_count", {"time_min": "2023-09-10", "time_max": "2023-11-30"})
    check(any(v < 1 for v in r["result"].values()), "109 condition true")
    r = c("analytics.get_average_session_duration", {"time_min": "2023-10-17"})
    check(any(v < 41 for v in r["result"].values()), "096 true")
    r = c("analytics.get_average_session_duration", {"time_min": "2023-11-27"})
    check(any(v > 19 for v in r["result"].values()), "120 true")
    r = c("analytics.get_average_session_duration", {"time_min": "2023-10-03"})
    check(any(v > 41 for v in r["result"].values()), "121 true")
    r = c("analytics.total_visits_count", {"time_min": "2023-09-18"})
    check(any(v > 3 for v in r["result"].values()), "201 true")
    check(len(E.ANALYTICS_ROWS) == 1000 and len({r["date_of_visit"] for r in E.ANALYTICS_ROWS}) == 90, "analytics shape")
    r = c("analytics.get_visitor_information_by_id", {"visitor_id": E.ANALYTICS_ROWS[0]["visitor_id"]})
    check(r["ok"] and isinstance(r["result"], list), "visitor")
    for rec in [c(t, {}) for t in E.TOOL_NAMES]:
        json.dumps(rec)  # serialisable
    # every call result is JSON serialisable and env never raises on junk
    for junk in [None, 5, "x", [1], {"a": object()}]:
        c("calendar.search_events", junk)
    json.dumps(c("customer_relationship_manager.search_customers", {"status": "Lead"}))
    # directory consistency with the seed
    with open(os.path.join(E._pre_states_dir(), "state_000.json")) as fh:
        s = json.load(fh)
    people = {r["assigned_to_email"] for r in s["project_tasks"]["seed"].values()} | {r["assigned_to_email"] for r in s["crm_data"]["seed"].values()}
    check(sorted(people) == E.DIRECTORY, "directory = task holders + CRM owners")


if __name__ == "__main__":
    main()
