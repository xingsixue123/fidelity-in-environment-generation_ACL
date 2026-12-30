"""Self-tests: golden replays must PASS, wrong/variant episodes judged as decided.

Run:  python3 tests/test_all.py
"""

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from env import Env, ANALYTICS_ROWS  # noqa: E402
from verifier import verify, EXPECTED  # noqa: E402

SPEC = os.path.join(os.path.dirname(os.environ.get("EDRIFT_PRE_STATES") or
                    "<data>/pre_states"))

SLOT = "2023-12-01 13:00:00"


def ce(name, who, start, dur="30"):
    return ("calendar.create_event", {"event_name": name, "participant_email": who,
                                      "event_start": start, "duration": dur})


def de(i):
    return ("calendar.delete_event", {"event_id": i})


def ue(i, f, v):
    return ("calendar.update_event", {"event_id": i, "field": f, "new_value": v})


def uc(i, f, v):
    return ("customer_relationship_manager.update_customer", {"customer_id": i, "field": f, "new_value": v})


def ut(i, f, v):
    return ("project_management.update_task", {"task_id": i, "field": f, "new_value": v})


def ct(name, who, lst, due, board):
    return ("project_management.create_task", {"task_name": name, "assigned_to_email": who,
                                               "list_name": lst, "due_date": due, "board": board})


def se(to, subj, body):
    return ("email.send_email", {"recipient": to, "subject": subj, "body": body})


def fw(i, to):
    return ("email.forward_email", {"email_id": i, "recipient": to})


def rp(i, body):
    return ("email.reply_email", {"email_id": i, "body": body})


def dm(i):
    return ("email.delete_email", {"email_id": i})


GOLD = {
    "calendar/001": [de("00000256")],
    "calendar/016": [ue("00000185", "event_name", "feedback discussion")],
    "calendar/021": [ue("00000062", "event_start", "2023-12-04 16:00:00")],
    "calendar/030": [de("00000091")],
    "calendar/038": [de("00000121")],
    "calendar/039": [de("00000047")],
    "calendar/060": [],
    "calendar/064": [ce("catch-up", "amir.ali@atlas.com", SLOT)],
    "calendar/069": [ce("catch-up", "carlos.rodriguez@atlas.com", SLOT)],
    "calendar/071": [de("00000165"), de("00000091")],
    "calendar/078": [],
    "calendar/093": [de("00000082")],
    "customer_relationship_manager/004": [uc("00000107", "status", "Won")],
    "customer_relationship_manager/008": [uc("00000027", "status", "Won")],
    "customer_relationship_manager/009": [uc("00000007", "status", "Lead")],
    "customer_relationship_manager/019": [("customer_relationship_manager.delete_customer", {"customer_id": "00000052"})],
    "customer_relationship_manager/039": [uc("00000193", "assigned_to_email", "sofia.santos@atlas.com")],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [uc(i, "assigned_to_email", "sofia.santos@atlas.com")
                                          for i in ("00000034", "00000110", "00000177")],
    "customer_relationship_manager/052": [uc("00000027", "assigned_to_email", "raj.patel@atlas.com")],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [uc(i, "status", "Lost")
                                          for i in ("00000088", "00000132", "00000058", "00000195")],
    "email/014": [dm("00000066")],
    "email/017": [dm("00000070"), dm("00000479")],
    "email/028": [se("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
                     "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                     "When are you free?\n\nThanks,\n\nSam")],
    "email/037": [rp("00000001", "Thanks for the update - I will get back to you tomorrow.")],
    "email/049": [fw("00000308", "carlos.rodriguez@atlas.com")],
    "email/054": [fw("00000349", "raj.patel@atlas.com")],
    "email/056": [fw("00000415", "yuki.tanaka@atlas.com")],
    "email/068": [fw("00000429", "anaya.patel@atlas.com")],
    "email/069": [fw("00000206", "raj.patel@atlas.com")],
    "email/072": [fw("00000412", "dmitri.ivanov@atlas.com"), fw("00000412", "yuki.tanaka@atlas.com")],
    "email/082": [rp("00000211", "Got it, thank you!")],
    "email/086": [rp("00000188", "Got it, thank you!")],
    "multi_domain/020": [ce("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com",
                            "2023-12-11 12:00:00", "90")],
    "multi_domain/044": [ce("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00")],
    "multi_domain/051": [se("fatima.khan@atlas.com", "Catch up soon?",
                            "We haven't caught up in a while - can you send some availability over next week?")],
    "multi_domain/056": [],
    "multi_domain/071": [se("kofi.mensah@atlas.com", "Overdue tasks",
                            "You have a few overdue tasks - can you update me on them?")],
    "multi_domain/084": [ce("Catch up on overdue tasks", "olga.petrova@atlas.com", SLOT)],
    "multi_domain/089": [],
    "multi_domain/096": [se("jinsoo.kim@atlas.com", "Update on average session duration",
                            "I noticed average session duration was less than 41 - can you update me?")],
    "multi_domain/109": [ce("Discuss engaged users", "nadia.moreau@atlas.com", SLOT)],
    "multi_domain/120": [ct("Improve average session duration", "nia.johnson@atlas.com", "Backlog",
                            "2023-12-08", "Front end")],
    "multi_domain/121": [ct("Improve average session duration", "nia.johnson@atlas.com", "Backlog",
                            "2023-12-08", "Front end")],
    "multi_domain/201": [ct("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end"),
                         ce("Discuss total visits", "kofi.mensah@atlas.com", SLOT)],
    "project_management/012": [ct("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog",
                                  "2023-12-04", "Front end")],
    "project_management/019": [ct("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "Backlog",
                                  "2023-12-06", "Front end")],
    "project_management/033": [ut("00000035", "list_name", "Completed")],
    "project_management/034": [ut(i, "list_name", "Completed")
                               for i in ("00000249", "00000272", "00000280", "00000296")],
    "project_management/035": [ut("00000035", "list_name", "Completed")],
    "project_management/045": [],
    "project_management/048": [ut("00000137", "assigned_to_email", "yuki.tanaka@atlas.com")],
    "project_management/054": [ut("00000214", "list_name", "Backlog"), ut("00000267", "list_name", "Backlog")],
    "project_management/058": [],
    "project_management/072": [ut("00000162", "assigned_to_email", "olga.petrova@atlas.com")],
    "project_management/073": [ut("00000122", "assigned_to_email", "nia.johnson@atlas.com")],
    "project_management/078": [ut("00000066", "assigned_to_email", "kofi.mensah@atlas.com")],
}

FAILS = []


def run(task, calls, expect_ok=True):
    env = Env()
    env.reset(task)
    pre = env.state()
    trace = []
    for tool, args in calls:
        out = env.call(tool, args)
        json.dumps(out)
        if expect_ok and not out["ok"]:
            raise AssertionError("%s: call failed %s" % (task, out))
        trace.append(out)
    post = env.state()
    t = time.time()
    v = verify(task, pre, post, trace, None)
    dt = time.time() - t
    assert dt < 0.5, (task, dt)
    return v


def check(name, got, want):
    if got != want:
        FAILS.append("%s: got %s want %s" % (name, got, want))


def main():
    tasks = json.load(open(os.path.join(SPEC, "tasks.json")))
    ids = [t["task_id"] for t in tasks]
    assert set(ids) == set(GOLD) == set(EXPECTED), set(ids) ^ set(GOLD)

    # 1. golden replays pass; doing nothing fails unless nothing is required
    for tid in ids:
        check("gold " + tid, run(tid, GOLD[tid]), "PASS")
        check("noop " + tid, run(tid, []), "PASS" if not GOLD[tid] else "FAIL")
        check("answer-only " + tid, verify(tid, Env().state(), Env().state(), [], "done"),
              "PASS" if not GOLD[tid] else "FAIL")

    # 2. leniency
    check("due 12-01", run("multi_domain/120", [ct("Improve average session duration", "nia.johnson@atlas.com",
                                                    "Backlog", "2023-12-01", "Front end")]), "PASS")
    check("duration int", run("calendar/064", [ce("catch-up", "Amir.Ali@atlas.com", SLOT, 30)]), "PASS")
    check("unquoted name case", run("calendar/016", [ue("00000185", "event_name", "Feedback Discussion")]), "PASS")
    check("unquoted task name case", run("project_management/012", [ct("create Wireframe for Dashboard ",
          "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Front end")]), "PASS")
    check("quoted ws", run("email/082", [rp("00000211", "  Got it, thank you!\n")]), "PASS")
    check("reply via send Re:", run("email/082", [se("chenwei.zhang@atlas.com",
          "RE: Task Update on Fix alignment issue in homepage", "Got it, thank you!")]), "PASS")
    check("reply via send no prefix", run("email/086", [se("amir.ali@atlas.com", "Update on Risk Management Forum",
                                                          "Got it, thank you!")]), "PASS")
    env = Env(); env.reset("email/049")
    body = env.call("email.get_email_information_by_id", {"email_id": "00000308", "field": "body"})["result"]["body"]
    check("fwd via send cover note", run("email/049", [se("carlos.rodriguez@atlas.com",
          "Fwd: Update on introductory call", "Hi Carlos, see Nia's note below.\n\n" + body)]), "PASS")
    check("fwd via send no prefix", run("email/049", [se("carlos.rodriguez@atlas.com",
          "Update on introductory call", body)]), "PASS")
    check("072 forward outbox copy", run("email/072", [fw("00000412", "dmitri.ivanov@atlas.com"),
                                                       fw("00000500", "yuki.tanaka@atlas.com")]), "PASS")
    check("intermediate edit ok", run("calendar/021", [ue("00000062", "event_start", "2023-12-04 17:00:00"),
                                                       ue("00000062", "event_start", "2023-12-04 16:00:00")]), "PASS")
    check("dup event deleted ok", run("calendar/064", [ce("catch-up", "amir.ali@atlas.com", SLOT),
                                                       ce("catch-up", "amir.ali@atlas.com", SLOT), de("00000301")]),
          "PASS")
    check("reads are free", run("calendar/060", [("calendar.search_events", {"query": "sofia"}),
                                                 ("company_directory.find_email_address", {"name": "sofia"})]), "PASS")
    check("failed bad status costs nothing", run("customer_relationship_manager/004", [
        uc("00000107", "status", "won"), uc("00000107", "status", "Won")], expect_ok=False), "PASS")

    # 3. strictness
    check("quoted case", run("calendar/064", [ce("Catch-up", "amir.ali@atlas.com", SLOT)]), "FAIL")
    check("iso T", run("calendar/064", [ce("catch-up", "amir.ali@atlas.com", "2023-12-01T13:00:00")]), "FAIL")
    check("dur 30.0", run("calendar/064", [ce("catch-up", "amir.ali@atlas.com", SLOT, 30.0)]), "FAIL")
    check("wrong slot", run("calendar/064", [ce("catch-up", "amir.ali@atlas.com", "2023-12-01 17:00:00")]), "FAIL")
    check("dup event", run("calendar/064", [ce("catch-up", "amir.ali@atlas.com", SLOT)] * 2), "FAIL")
    check("060 booked anyway", run("calendar/060", [ce("catch up", "sofia.santos@atlas.com", SLOT)]), "FAIL")
    check("extra email", run("calendar/001", [de("00000256"), se("santiago.martinez@atlas.com", "x", "y")]), "FAIL")
    check("sent then deleted", run("calendar/001", [de("00000256"), se("santiago.martinez@atlas.com", "x", "y"),
                                                   dm("00000500")]), "FAIL")
    check("dup email deleted", run("email/082", [rp("00000211", "Got it, thank you!"),
                                                 rp("00000211", "Got it, thank you!"), dm("00000501")]), "FAIL")
    check("signature added", run("email/082", [rp("00000211", "Got it, thank you!\n\nSam")]), "FAIL")
    check("028 literal backslash-n", run("email/028", [se("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
          "Hey dmitri,\\n\\nI have some ideas for the process review that I'd like to run by you. "
          "When are you free?\\n\\nThanks,\\n\\nSam")]), "FAIL")
    check("028 single breaks", run("email/028", [se("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
          "Hey dmitri,\nI have some ideas for the process review that I'd like to run by you. "
          "When are you free?\nThanks,\nSam")]), "FAIL")
    check("fwd wrong email", run("email/054", [fw("00000226", "raj.patel@atlas.com")]), "FAIL")
    check("fwd retyped body", run("email/049", [se("carlos.rodriguez@atlas.com", "FW: Update on introductory call",
                                                   body.replace("\\n", "\n"))]), "FAIL")
    other = env.call("email.get_email_information_by_id", {"email_id": "00000385", "field": "body"})["result"]["body"]
    check("fwd cover copies other email", run("email/049", [se("carlos.rodriguez@atlas.com",
          "FW: Update on introductory call", body + "\n\n" + other)]), "FAIL")
    check("fwd extra wrong email", run("email/049", [fw("00000308", "carlos.rodriguez@atlas.com"),
                                                     fw("00000385", "carlos.rodriguez@atlas.com")]), "FAIL")
    check("049 nothing forwarded", run("email/049", []), "FAIL")
    check("072 combined recipient", run("email/072", [fw("00000412", "dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com")]),
          "FAIL")
    check("069 earlier email", run("email/069", [fw("00000444", "raj.patel@atlas.com")]), "FAIL")
    check("017 missed 11-26", run("email/017", [dm("00000479")]), "FAIL")
    check("plot created", run("calendar/001", [de("00000256"), ("analytics.create_plot", {
        "time_min": "2023-10-01", "time_max": "2023-10-02", "value_to_plot": "total_visits", "plot_type": "bar"})]),
        "FAIL")
    check("delete+recreate", run("calendar/016", [de("00000185"), ce("feedback discussion", "chenwei.zhang@atlas.com",
                                                                     "2023-12-08 15:30:00")]), "FAIL")
    check("max-id delete+recreate same id", run("calendar/001", [de("00000256"), de("00000299"),
          ce("New Employee Onboarding", "sofia.santos@atlas.com", "2023-10-31 14:30:00", "90")]), "FAIL")
    check("max-id task delete+recreate", run("project_management/072", [
        ut("00000162", "assigned_to_email", "olga.petrova@atlas.com"), ("project_management.delete_task", {"task_id": "00000299"}),
        ct("Improve UX of onboarding process", "luis.ortiz@atlas.com", "Backlog", "2023-11-27", "Design")]), "FAIL")
    check("restored differently", run("calendar/001", [de("00000256"), ue("00000100", "duration", "60 ")]), "FAIL")
    check("in review moved", run("project_management/054", [ut(i, "list_name", "Backlog")
          for i in ("00000214", "00000267", "00000203")]), "FAIL")
    check("042 non-lead moved", run("customer_relationship_manager/042", [
        uc("00000085", "assigned_to_email", "lena.schmidt@atlas.com")]), "FAIL")
    check("089 due-today treated overdue", run("multi_domain/089", [ce("Catch up on overdue tasks",
          "carlos.rodriguez@atlas.com", SLOT)]), "FAIL")
    check("072 completed task", run("project_management/072", [ut("00000103", "assigned_to_email",
                                                                   "olga.petrova@atlas.com")]), "FAIL")
    check("201 extra crm change", run("multi_domain/201", GOLD["multi_domain/201"] + [
        uc("00000010", "assigned_to_email", "kofi.mensah@atlas.com")]), "FAIL")
    check("201 task only", run("multi_domain/201", GOLD["multi_domain/201"][:1]), "FAIL")
    check("071 wrong branch", run("multi_domain/071", [se("kofi.mensah@atlas.com", "Good work this sprint",
          "Nice work keeping on top of your tasks this sprint!")]), "FAIL")

    # 4. verifier robustness
    check("garbage post", verify("calendar/001", Env().state(), {"x": 1}, None, None), "FAIL")
    check("unknown task", verify("nope/1", {}, {}, [], None), "FAIL")
    check("None everything", verify(None, None, None, None, None), "FAIL")

    # 5. analytics facts the verifier assumes (all five conditions true)
    def daily(f, since):
        days = {}
        for r in ANALYTICS_ROWS:
            if r["date_of_visit"] >= since:
                days.setdefault(r["date_of_visit"], []).append(r)
        return [f(v) for v in days.values()]
    avg = lambda v: sum(r["session_duration_seconds"] for r in v) / len(v)  # noqa: E731
    assert len(ANALYTICS_ROWS) == 1000
    assert len({r["date_of_visit"] for r in ANALYTICS_ROWS}) == 90
    assert min(r["date_of_visit"] for r in ANALYTICS_ROWS) == "2023-09-01"
    assert max(r["date_of_visit"] for r in ANALYTICS_ROWS) == "2023-11-29"
    assert any(x < 41 for x in daily(avg, "2023-10-17"))       # 096
    assert any(x < 1 for x in daily(lambda v: sum(r["user_engaged"] for r in v), "2023-09-10"))  # 109
    assert any(x > 19 for x in daily(avg, "2023-11-27"))       # 120
    assert any(x > 41 for x in daily(avg, "2023-10-03"))       # 121
    assert any(x > 3 for x in daily(len, "2023-09-18"))        # 201

    # 6. env never crashes on junk
    env = Env(); env.reset("calendar/001")
    for tool, args in [("email.send_email", {"recipient": ["a@b.c"], "subject": {"k": 1}, "body": 3}),
                       ("calendar.search_events", {"query": None}), ("x", None), ("email.search_emails", [1]),
                       ("calendar.update_event", {"event_id": "00000001", "field": "duration", "new_value": "1 hour"}),
                       ("calendar.search_events", {"time_min": "2023-01-01"}),
                       ("analytics.traffic_source_count", {"traffic_source": "direct", "time_min": "2023-11-28"}),
                       ("customer_relationship_manager.search_customers", {"status": ""})]:
        out = env.call(tool, args)
        json.dumps(out)

    print("%d failures" % len(FAILS))
    for f in FAILS:
        print("  " + f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
