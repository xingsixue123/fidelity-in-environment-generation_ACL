"""Tests for verifier.py using hand-made episodes.  Run: python3 test_verifier.py"""
import copy
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verifier  # noqa: E402
import sim  # noqa: E402

SPEC = "<data>/spec/"
REFS = "<data>/correct_answers/"

PRE = json.load(open(SPEC + "pre_states/state_000.json"))
TASKS = {t["task_id"]: t for t in json.load(open(SPEC + "tasks.json"))}

fails = []


def check(name, got, want):
    if got != want:
        fails.append((name, got, want))
        print("XX", name, "got", got, "want", want)


def episode(task_id, calls, answer=None):
    post, trace = sim.run(PRE, calls)
    return verifier.verify(task_id, copy.deepcopy(PRE), post, trace, answer)


# 1. every reference answer must pass
refs = {}
for f in sorted(glob.glob(REFS + "*/*.json")):
    d = json.load(open(f))
    refs[d["task_id"]] = d
    check("ref " + d["task_id"], episode(d["task_id"], d["tool_calls"], d["final_answer"]), "PASS")
check("ref count", len(refs), 60)
check("task count", len(TASKS), 60)

# 2. doing nothing: must FAIL exactly on the tasks that expect a change
NOOP_OK = {"calendar/060", "calendar/078", "customer_relationship_manager/042",
           "customer_relationship_manager/063", "customer_relationship_manager/071",
           "customer_relationship_manager/077", "email/056x", "multi_domain/056",
           "multi_domain/089", "project_management/045", "project_management/058"}
for tid in TASKS:
    got = episode(tid, [])
    check("noop " + tid, got, "PASS" if tid in NOOP_OK else "FAIL")

# 3. a wrong side effect on top of a correct reference run must FAIL
extra_delete = [{"tool": "calendar.delete_event", "args": {"event_id": "00000000"}}]
extra_mail = [{"tool": "email.send_email",
               "args": {"recipient": "sam@atlas.com", "subject": "x", "body": "y"}}]
for tid, d in refs.items():
    check("extra delete " + tid, episode(tid, d["tool_calls"] + extra_delete), "FAIL")
    check("extra mail " + tid, episode(tid, d["tool_calls"] + extra_mail), "FAIL")

# 4. targeted wrong answers
def C(tool, **args):
    return {"tool": tool, "args": args}


def U(tid, calls):
    return episode(tid, calls)


# calendar
check("cal001 wrong event", U("calendar/001", [C("calendar.delete_event", event_id="00000100")]), "FAIL")
check("cal001 ok", U("calendar/001", [C("calendar.delete_event", event_id="00000256")]), "PASS")
check("cal001 both", U("calendar/001", [C("calendar.delete_event", event_id="00000256"),
                                       C("calendar.delete_event", event_id="00000100")]), "FAIL")
check("cal016 case-ins", U("calendar/016", [C("calendar.update_event", event_id="00000185", field="event_name", new_value="Feedback discussion")]), "PASS")
check("cal016 wrong event", U("calendar/016", [C("calendar.update_event", event_id="00000213", field="event_name", new_value="feedback discussion")]), "FAIL")
check("cal021 wrong time", U("calendar/021", [C("calendar.update_event", event_id="00000062", field="event_start", new_value="2023-12-04 15:30:00")]), "FAIL")
check("cal021 no secs", U("calendar/021", [C("calendar.update_event", event_id="00000062", field="event_start", new_value="2023-12-04 16:00")]), "PASS")
check("cal030 past one", U("calendar/030", [C("calendar.delete_event", event_id="00000005")]), "FAIL")
check("cal060 created", U("calendar/060", [C("calendar.create_event", event_name="catch-up", participant_email="sofia.santos@atlas.com", event_start="2023-12-01 13:00:00", duration="30")]), "FAIL")
check("cal064 late slot", U("calendar/064", [C("calendar.create_event", event_name="catch-up", participant_email="amir.ali@atlas.com", event_start="2023-12-01 15:00:00", duration="30")]), "FAIL")
check("cal064 wrong name", U("calendar/064", [C("calendar.create_event", event_name="meeting", participant_email="amir.ali@atlas.com", event_start="2023-12-01 13:00:00", duration="30")]), "FAIL")
check("cal064 duration int", U("calendar/064", [C("calendar.create_event", event_name="catch-up", participant_email="amir.ali@atlas.com", event_start="2023-12-01 13:00:00", duration=30)]), "PASS")
check("cal064 60min", U("calendar/064", [C("calendar.create_event", event_name="catch-up", participant_email="amir.ali@atlas.com", event_start="2023-12-01 13:00:00", duration="60")]), "FAIL")
check("cal071 only one", U("calendar/071", [C("calendar.delete_event", event_id="00000165")]), "FAIL")
check("cal071 three", U("calendar/071", [C("calendar.delete_event", event_id="00000165"), C("calendar.delete_event", event_id="00000091"), C("calendar.delete_event", event_id="00000237")]), "FAIL")
check("cal093 ok", U("calendar/093", [C("calendar.delete_event", event_id="00000082")]), "PASS")
check("cal093 past too", U("calendar/093", [C("calendar.delete_event", event_id="00000082"), C("calendar.delete_event", event_id="00000228")]), "FAIL")
# crm
check("crm004 ok", U("customer_relationship_manager/004", [C("customer_relationship_manager.update_customer", customer_id="00000107", field="status", new_value="Won")]), "PASS")
check("crm004 wrong value", U("customer_relationship_manager/004", [C("customer_relationship_manager.update_customer", customer_id="00000107", field="status", new_value="Lost")]), "FAIL")
check("crm019 not deleted", U("customer_relationship_manager/019", [C("customer_relationship_manager.update_customer", customer_id="00000052", field="status", new_value="Lost")]), "FAIL")
check("crm042 changed", U("customer_relationship_manager/042", [C("customer_relationship_manager.update_customer", customer_id="00000085", field="assigned_to_email", new_value="lena.schmidt@atlas.com")]), "FAIL")
check("crm047 partial", U("customer_relationship_manager/047", [C("customer_relationship_manager.update_customer", customer_id="00000034", field="assigned_to_email", new_value="sofia.santos@atlas.com")]), "FAIL")
check("crm071 close ones", U("customer_relationship_manager/071", [C("customer_relationship_manager.update_customer", customer_id="00000147", field="status", new_value="Lost")]), "FAIL")
check("crm078 missing one", U("customer_relationship_manager/078", [C("customer_relationship_manager.update_customer", customer_id=i, field="status", new_value="Lost") for i in ("00000195", "00000058", "00000132")]), "FAIL")
check("crm078 extra", U("customer_relationship_manager/078", [C("customer_relationship_manager.update_customer", customer_id=i, field="status", new_value="Lost") for i in ("00000195", "00000058", "00000132", "00000088", "00000037")]), "FAIL")
# emails
check("em014 wrong", U("email/014", [C("email.delete_email", email_id="00000467")]), "FAIL")
check("em017 one only", U("email/017", [C("email.delete_email", email_id="00000479")]), "FAIL")
check("em028 ok", U("email/028", [C("email.send_email", recipient="dmitri.ivanov@atlas.com", subject="Update on Product Launch Analysis", body="Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")]), "PASS")
check("em028 wrong subject", U("email/028", [C("email.send_email", recipient="dmitri.ivanov@atlas.com", subject="Process review", body="Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")]), "FAIL")
check("em028 wrong rcpt", U("email/028", [C("email.send_email", recipient="dmitri@atlas.com", subject="Update on Product Launch Analysis", body="Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")]), "FAIL")
check("em028 twice", U("email/028", [C("email.send_email", recipient="dmitri.ivanov@atlas.com", subject="Update on Product Launch Analysis", body="Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")] * 2), "FAIL")
check("em037 reply ok", U("email/037", [C("email.reply_email", email_id="00000001", body="Thanks for the update - I will get back to you tomorrow.")]), "PASS")
check("em037 wrong body", U("email/037", [C("email.reply_email", email_id="00000001", body="Thanks!")]), "FAIL")
check("em037 wrong email", U("email/037", [C("email.reply_email", email_id="00000091", body="Thanks for the update - I will get back to you tomorrow.")]), "FAIL")
check("em037 via send", U("email/037", [C("email.send_email", recipient="raj.patel@atlas.com", subject="RE: Update on IT Systems Update Briefing", body="Thanks for the update - I will get back to you tomorrow.")]), "PASS")
check("em049 ok", U("email/049", [C("email.forward_email", email_id="00000308", recipient="carlos.rodriguez@atlas.com")]), "PASS")
check("em049 wrong rcpt", U("email/049", [C("email.forward_email", email_id="00000308", recipient="nia.johnson@atlas.com")]), "FAIL")
check("em049 older too", U("email/049", [C("email.forward_email", email_id="00000308", recipient="carlos.rodriguez@atlas.com"), C("email.forward_email", email_id="00000385", recipient="carlos.rodriguez@atlas.com")]), "FAIL")
check("em054 older", U("email/054", [C("email.forward_email", email_id="00000278", recipient="raj.patel@atlas.com")]), "FAIL")
check("em054 ok", U("email/054", [C("email.forward_email", email_id="00000349", recipient="raj.patel@atlas.com")]), "PASS")
check("em072 one only", U("email/072", [C("email.forward_email", email_id="00000412", recipient="dmitri.ivanov@atlas.com")]), "FAIL")
check("em072 both", U("email/072", [C("email.forward_email", email_id="00000412", recipient="dmitri.ivanov@atlas.com"), C("email.forward_email", email_id="00000412", recipient="yuki.tanaka@atlas.com")]), "PASS")
check("em072 failed call ignored", episode("email/072", [C("email.forward_email", email_id="00000412", recipient="dmitri.ivanov@atlas.com"), C("email.forward_email", email_id="00000412", recipient="yuki.tanaka@atlas.com")]), "PASS")
# multi domain
check("md056 sent", U("multi_domain/056", [C("email.send_email", recipient="yuki.tanaka@atlas.com", subject="Catch up soon?", body="We haven't caught up in a while - can you send some availability over next week?")]), "FAIL")
check("md051 not sent", U("multi_domain/051", []), "FAIL")
check("md071 wrong branch", U("multi_domain/071", [C("email.send_email", recipient="kofi.mensah@atlas.com", subject="Good work this sprint", body="Nice work keeping on top of your tasks this sprint!")]), "FAIL")
check("md084 wrong time", U("multi_domain/084", [C("calendar.create_event", event_name="Catch up on overdue tasks", participant_email="olga.petrova@atlas.com", event_start="2023-12-01 09:00:00", duration="30")]), "FAIL")
check("md089 created", U("multi_domain/089", [C("calendar.create_event", event_name="Catch up on overdue tasks", participant_email="carlos.rodriguez@atlas.com", event_start="2023-12-01 13:00:00", duration="30")]), "FAIL")
check("md120 wrong person", U("multi_domain/120", [C("project_management.create_task", task_name="Improve average session duration", assigned_to_email="leila.azizi@atlas.com", list_name="Backlog", due_date="2023-12-08", board="Front end")]), "FAIL")
check("md120 wrong due", U("multi_domain/120", [C("project_management.create_task", task_name="Improve average session duration", assigned_to_email="nia.johnson@atlas.com", list_name="Backlog", due_date="2023-12-01", board="Front end")]), "FAIL")
check("md120 wrong board", U("multi_domain/120", [C("project_management.create_task", task_name="Improve average session duration", assigned_to_email="nia.johnson@atlas.com", list_name="Backlog", due_date="2023-12-08", board="Back end")]), "FAIL")
check("md201 half", U("multi_domain/201", [C("project_management.create_task", task_name="Improve total visits", assigned_to_email="kofi.mensah@atlas.com", list_name="Backlog", due_date="2023-12-08", board="Front end")]), "FAIL")
check("md201 else-branch", U("multi_domain/201", [C("email.send_email", recipient="kofi.mensah@atlas.com", subject="New leads for you", body="total visits looks good, so there are new leads for you")]), "FAIL")
# pm
check("pm012 ok", U("project_management/012", [C("project_management.create_task", task_name="Create wireframe for dashboard", assigned_to_email="jinsoo.kim@atlas.com", list_name="Backlog", due_date="2023-12-04", board="Front end")]), "PASS")
check("pm012 wrong list", U("project_management/012", [C("project_management.create_task", task_name="Create wireframe for dashboard", assigned_to_email="jinsoo.kim@atlas.com", list_name="In Progress", due_date="2023-12-04", board="Front end")]), "FAIL")
check("pm012 twice", U("project_management/012", [C("project_management.create_task", task_name="Create wireframe for dashboard", assigned_to_email="jinsoo.kim@atlas.com", list_name="Backlog", due_date="2023-12-04", board="Front end")] * 2), "FAIL")
check("pm034 partial", U("project_management/034", [C("project_management.update_task", task_id="00000249", field="list_name", new_value="Completed")]), "FAIL")
check("pm045 changed", U("project_management/045", [C("project_management.update_task", task_id="00000116", field="assigned_to_email", new_value="leila.azizi@atlas.com")]), "FAIL")
check("pm054 completed instead", U("project_management/054", [C("project_management.update_task", task_id="00000267", field="list_name", new_value="Completed"), C("project_management.update_task", task_id="00000214", field="list_name", new_value="Completed")]), "FAIL")
check("pm072 wrong task", U("project_management/072", [C("project_management.update_task", task_id="00000103", field="assigned_to_email", new_value="olga.petrova@atlas.com")]), "FAIL")
check("pm072 ok", U("project_management/072", [C("project_management.update_task", task_id="00000162", field="assigned_to_email", new_value="olga.petrova@atlas.com")]), "PASS")


# 5. recreate instead of update is accepted (content-based comparison)
check("cal021 delete+recreate", U("calendar/021", [C("calendar.delete_event", event_id="00000062"), C("calendar.create_event", event_name="performance evaluation", participant_email="yuki.tanaka@atlas.com", event_start="2023-12-04 16:00:00", duration="120")]), "PASS")
check("cal021 recreate wrong dur", U("calendar/021", [C("calendar.delete_event", event_id="00000062"), C("calendar.create_event", event_name="performance evaluation", participant_email="yuki.tanaka@atlas.com", event_start="2023-12-04 16:00:00", duration="60")]), "FAIL")

# 6. fallback when the post snapshot does not reflect the (successful) trace
for tid, d in refs.items():
    _, trace = sim.run(PRE, d["tool_calls"])
    check("fallback " + tid, verifier.verify(tid, PRE, copy.deepcopy(PRE), trace, None), "PASS")
_, trace = sim.run(PRE, [C("calendar.delete_event", event_id="00000100")])
check("fallback wrong", verifier.verify("calendar/001", PRE, copy.deepcopy(PRE), trace, None), "FAIL")

# 7. alternative post layouts: new rows as lists, tombstones in seed
post, trace = sim.run(PRE, refs["multi_domain/201"]["tool_calls"])
for key in ("calendar_events", "project_tasks"):
    cols = post[key]["columns"]
    post[key]["new"] = [[r[c] for c in cols] for r in post[key]["new"]]
check("layout lists", verifier.verify("multi_domain/201", PRE, post, trace, None), "PASS")
post, trace = sim.run(PRE, refs["calendar/001"]["tool_calls"])
post["calendar_events"]["seed"]["00000256"] = None
check("layout tombstone", verifier.verify("calendar/001", PRE, post, trace, None), "PASS")

# robustness: garbage input never raises
for bad in (None, {}, [], "x"):
    check("garbage", verifier.verify("calendar/001", bad, bad, bad, None), "FAIL")
check("unknown task", verifier.verify("nope/1", PRE, PRE, [], None), "FAIL")

# failed call in trace (ok False) is not counted as a mail
post, trace = sim.run(PRE, [C("email.send_email", recipient="x@atlas.com", subject="s", body="b")])
trace[0]["ok"] = False
trace[0]["error"] = "boom"
check("failed mail ignored (noop task)", verifier.verify("customer_relationship_manager/042", PRE, PRE, trace, None), "PASS")

print("FAILED:", len(fails))
sys.exit(1 if fails else 0)
