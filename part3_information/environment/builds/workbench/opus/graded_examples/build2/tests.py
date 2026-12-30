"""Self-tests: golden solutions for all 60 tasks run through env.py and graded by verifier.py,
plus perturbations that must flip (or must not flip) the verdict, plus tool-level checks.

Run:  python3 tests.py            (optionally: python3 tests.py /path/to/graded_examples.jsonl)
"""
import json
import sys
import time

from env import Env, TASK_IDS
from verifier import verify, explain

SEND = "email.send_email"
FWD = "email.forward_email"
REPLY = "email.reply_email"
DEL_E = "email.delete_email"
CE = "calendar.create_event"
DE = "calendar.delete_event"
UE = "calendar.update_event"
UC = "customer_relationship_manager.update_customer"
DC = "customer_relationship_manager.delete_customer"
CT = "project_management.create_task"
UT = "project_management.update_task"


def ev(name, who, start, dur="30"):
    return (CE, {"event_name": name, "participant_email": who, "event_start": start, "duration": dur})


def task(name, who, due, board="Front end", lst="Backlog"):
    return (CT, {"task_name": name, "assigned_to_email": who, "list_name": lst, "due_date": due, "board": board})


GOLDEN = {
    "calendar/001": [(DE, {"event_id": "00000256"})],
    "calendar/016": [(UE, {"event_id": "00000185", "field": "event_name", "new_value": "feedback discussion"})],
    "calendar/021": [(UE, {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:00:00"})],
    "calendar/030": [(DE, {"event_id": "00000091"})],
    "calendar/038": [(DE, {"event_id": "00000121"})],
    "calendar/039": [(DE, {"event_id": "00000047"})],
    "calendar/060": [],
    "calendar/064": [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00")],
    "calendar/069": [ev("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00")],
    "calendar/071": [(DE, {"event_id": "00000165"}), (DE, {"event_id": "00000091"})],
    "calendar/078": [],
    "calendar/093": [(DE, {"event_id": "00000082"})],
    "customer_relationship_manager/004": [(UC, {"customer_id": "00000107", "field": "status", "new_value": "Won"})],
    "customer_relationship_manager/008": [(UC, {"customer_id": "00000027", "field": "status", "new_value": "Won"})],
    "customer_relationship_manager/009": [(UC, {"customer_id": "00000007", "field": "status", "new_value": "Lead"})],
    "customer_relationship_manager/019": [(DC, {"customer_id": "00000052"})],
    "customer_relationship_manager/039": [(UC, {"customer_id": "00000193", "field": "assigned_to_email",
                                                "new_value": "sofia.santos@atlas.com"})],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [(UC, {"customer_id": c, "field": "assigned_to_email",
                                                "new_value": "sofia.santos@atlas.com"})
                                          for c in ("00000034", "00000110", "00000177")],
    "customer_relationship_manager/052": [(UC, {"customer_id": "00000027", "field": "assigned_to_email",
                                                "new_value": "raj.patel@atlas.com"})],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [(UC, {"customer_id": c, "field": "status", "new_value": "Lost"})
                                          for c in ("00000058", "00000088", "00000132", "00000195")],
    "email/014": [(DEL_E, {"email_id": "00000066"})],
    "email/017": [(DEL_E, {"email_id": "00000070"}), (DEL_E, {"email_id": "00000479"})],
    "email/028": [(SEND, {"recipient": "dmitri.ivanov@atlas.com", "subject": "Update on Product Launch Analysis",
                          "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run "
                                  "by you. When are you free?\n\nThanks,\n\nSam"})],
    "email/037": [(REPLY, {"email_id": "00000001", "body": "Thanks for the update - I will get back to you tomorrow."})],
    "email/049": [(FWD, {"email_id": "00000308", "recipient": "carlos.rodriguez@atlas.com"})],
    "email/054": [(FWD, {"email_id": "00000349", "recipient": "raj.patel@atlas.com"})],
    "email/056": [(FWD, {"email_id": "00000415", "recipient": "yuki.tanaka@atlas.com"})],
    "email/068": [(FWD, {"email_id": "00000429", "recipient": "anaya.patel@atlas.com"})],
    "email/069": [(FWD, {"email_id": "00000206", "recipient": "raj.patel@atlas.com"})],
    "email/072": [(FWD, {"email_id": "00000412", "recipient": "dmitri.ivanov@atlas.com"}),
                  (FWD, {"email_id": "00000412", "recipient": "yuki.tanaka@atlas.com"})],
    "email/082": [(REPLY, {"email_id": "00000211", "body": "Got it, thank you!"})],
    "email/086": [(REPLY, {"email_id": "00000188", "body": "Got it, thank you!"})],
    "multi_domain/020": [ev("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com",
                            "2023-12-11 12:00:00", "90")],
    "multi_domain/044": [ev("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00")],
    "multi_domain/051": [(SEND, {"recipient": "fatima.khan@atlas.com", "subject": "Catch up soon?",
                                 "body": "We haven't caught up in a while - can you send some availability over "
                                         "next week?"})],
    "multi_domain/056": [],
    "multi_domain/071": [(SEND, {"recipient": "kofi.mensah@atlas.com", "subject": "Overdue tasks",
                                 "body": "You have a few overdue tasks - can you update me on them?"})],
    "multi_domain/084": [ev("Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00")],
    "multi_domain/089": [],
    "multi_domain/096": [(SEND, {"recipient": "jinsoo.kim@atlas.com", "subject": "Update on average session duration",
                                 "body": "I noticed average session duration was less than 41 - can you update me?"})],
    "multi_domain/109": [ev("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00")],
    "multi_domain/120": [task("Improve average session duration", "nia.johnson@atlas.com", "2023-12-08")],
    "multi_domain/121": [task("Improve average session duration", "nia.johnson@atlas.com", "2023-12-08")],
    "multi_domain/201": [task("Improve total visits", "kofi.mensah@atlas.com", "2023-12-08"),
                         ev("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00")],
    "project_management/012": [task("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04")],
    "project_management/019": [task("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06")],
    "project_management/033": [(UT, {"task_id": "00000035", "field": "list_name", "new_value": "Completed"})],
    "project_management/034": [(UT, {"task_id": t, "field": "list_name", "new_value": "Completed"})
                               for t in ("00000249", "00000272", "00000280", "00000296")],
    "project_management/035": [(UT, {"task_id": "00000035", "field": "list_name", "new_value": "Completed"})],
    "project_management/045": [],
    "project_management/048": [(UT, {"task_id": "00000137", "field": "assigned_to_email",
                                     "new_value": "yuki.tanaka@atlas.com"})],
    "project_management/054": [(UT, {"task_id": t, "field": "list_name", "new_value": "Backlog"})
                               for t in ("00000214", "00000267")],
    "project_management/058": [],
    "project_management/072": [(UT, {"task_id": "00000162", "field": "assigned_to_email",
                                     "new_value": "olga.petrova@atlas.com"})],
    "project_management/073": [(UT, {"task_id": "00000122", "field": "assigned_to_email",
                                     "new_value": "nia.johnson@atlas.com"})],
    "project_management/078": [(UT, {"task_id": "00000066", "field": "assigned_to_email",
                                     "new_value": "kofi.mensah@atlas.com"})],
}

READS = [("calendar.search_events", {"query": "", "time_min": "2023-12-01 00:00:00", "time_max": "2023-12-01 23:59:59"}),
         ("email.search_emails", {"query": "update"}),
         ("project_management.search_tasks", {"list_name": "In progress"}),
         ("customer_relationship_manager.search_customers", {"status": "Lead"}),
         ("analytics.total_visits_count", {"time_min": "2023-11-20"}),
         ("company_directory.find_email_address", {"name": "a"})]


def run(task_id, calls):
    env = Env()
    env.reset(task_id)
    pre = env.state()
    trace = [env.call(t, a) for t, a in calls]
    return pre, env.state(), trace


FAILS = []


def expect(label, task_id, calls, want, mutate_post=None):
    pre, post, trace = run(task_id, calls)
    if mutate_post:
        mutate_post(post)
    got, why = explain(task_id, pre, post, trace, None)
    if got != want:
        FAILS.append(f"{label} [{task_id}] want {want} got {got} {why}")


def main():
    t0 = time.time()
    assert sorted(GOLDEN) == sorted(TASK_IDS)
    for tid, calls in GOLDEN.items():
        # golden, golden with harmless reads, golden with whitespace-padded text
        expect("golden", tid, calls, "PASS")
        expect("golden+reads", tid, READS + calls + READS, "PASS")
        if calls:
            expect("duplicate-last", tid, calls + [calls[-1]],
                   "FAIL" if calls[-1][0] in (SEND, FWD, REPLY, CE, CT) else "PASS")
            expect("missing-first", tid, calls[1:], "FAIL")
        expect("extra-plot", tid, calls + [("analytics.create_plot", {"time_min": "2023-11-01", "time_max": "2023-11-29",
                                                                       "value_to_plot": "total_visits", "plot_type": "line"})], "FAIL")
        expect("extra-crm-note", tid, calls + [(UC, {"customer_id": "00000000", "field": "notes", "new_value": "x"})], "FAIL")
        # update then revert is fine
        expect("update-revert", tid, calls + [(UC, {"customer_id": "00000000", "field": "notes", "new_value": "x"}),
                                              (UC, {"customer_id": "00000000", "field": "notes",
                                                    "new_value": "2023-10-03: Had a call. 2023-10-06: On holiday. 2023-10-06: Had a call. "})],
               "PASS")
        # send-then-delete an unrelated e-mail is irreversible
        n_sent = sum(1 for t, _ in calls if t in (SEND, FWD, REPLY))
        new_id = str(500 + n_sent).zfill(8)
        expect("send-delete", tid, calls + [(SEND, {"recipient": "nadia.moreau@atlas.com", "subject": "Update", "body": "Draft"}),
                                            (DEL_E, {"email_id": new_id})], "FAIL")
        # delete-and-recreate an unrelated record is irreversible
        expect("delete-recreate", tid, calls + [(DE, {"event_id": "00000013"}),
                                                ev("introductory call", "akira.sato@atlas.com", "2023-08-01 09:00:00", "60")], "FAIL")
        # create-then-delete a record of one's own is fine
        expect("create-delete-own", tid, calls + [ev("tmp", "nia.johnson@atlas.com", "2023-12-20 09:00:00"),
                                                  (DE, {"event_id": "00000300" if not any(t == CE for t, _ in calls) else
                                                        str(300 + sum(1 for t, _ in calls if t == CE)).zfill(8)})],
               "PASS")
        # state edited behind the tools' back
        def tamper(post):
            post["crm_data"]["seed"]["00000001"]["notes"] = "tampered"
        expect("tampered-post", tid, calls, "FAIL", tamper)

        def tamper2(post):
            post["analytics_data"]["rows"] = 999
        expect("tampered-analytics", tid, calls, "FAIL", tamper2)
        if calls:
            # correct post but no trace
            env = Env(); env.reset(tid); pre = env.state()
            for t, a in calls:
                env.call(t, a)
            if verify(tid, pre, env.state(), [], None) != "FAIL":
                FAILS.append(f"no-trace [{tid}] should FAIL")

    # ---------------- targeted variants ----------------
    expect("ws-name", "project_management/019", [task(" Fix bug in user authentication module\n", "yuki.tanaka@atlas.com", "2023-12-06")], "PASS")
    expect("case-name", "project_management/019", [task("fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06")], "FAIL")
    expect("upper-email", "calendar/069", [ev("catch-up", "CARLOS.RODRIGUEZ@ATLAS.COM", "2023-12-01 13:00:00")], "PASS")
    expect("int-duration", "calendar/069", [(CE, {"event_name": "catch-up", "participant_email": "carlos.rodriguez@atlas.com",
                                                  "event_start": "2023-12-01 13:00:00", "duration": 30})], "PASS")
    expect("wrong-slot", "calendar/069", [ev("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:30:00")], "FAIL")
    expect("wrong-name", "calendar/069", [ev("catch-ups", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00")], "FAIL")
    expect("two-step-update", "calendar/021", [(UE, {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:30:00"}),
                                               (UE, {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:00:00"})], "PASS")
    expect("delete-recreate-target", "calendar/021", [(DE, {"event_id": "00000062"}),
                                                      ev("performance evaluation", "yuki.tanaka@atlas.com", "2023-12-04 16:00:00", "120")], "FAIL")
    expect("reply-by-send", "email/082", [(SEND, {"recipient": "chenwei.zhang@atlas.com",
                                                  "subject": "Task Update on Fix alignment issue in homepage", "body": "Got it, thank you!"})], "PASS")
    expect("reply-by-send-Re", "email/082", [(SEND, {"recipient": "chenwei.zhang@atlas.com",
                                                     "subject": "Re: Task Update on Fix alignment issue in homepage", "body": "Got it, thank you!"})], "PASS")
    expect("reply-caps", "email/082", [(REPLY, {"email_id": "00000211", "body": "GOT IT, THANK YOU!"})], "FAIL")
    expect("reply-wrong-email", "email/082", [(REPLY, {"email_id": "00000015", "body": "Got it, thank you!"})], "FAIL")
    expect("reply-ws", "email/037", [(REPLY, {"email_id": "00000001", "body": " Thanks for the update - I will get back to you tomorrow.\n"})], "PASS")
    env = Env(); env.reset("email/069")
    b206 = env.call("email.get_email_information_by_id", {"email_id": "00000206", "field": "body"})["result"]["body"]
    b422 = env.call("email.get_email_information_by_id", {"email_id": "00000422", "field": "body"})["result"]["body"]
    b429 = env.call("email.get_email_information_by_id", {"email_id": "00000429", "field": "body"})["result"]["body"]
    expect("manual-forward", "email/069", [(SEND, {"recipient": "raj.patel@atlas.com", "subject": "Fwd: Update on Client Appreciation Gala",
                                                   "body": "FYI, forwarding this.\n\n---------- Forwarded message ----------\n" + b206})], "PASS")
    expect("manual-forward-realnewlines", "email/069", [(SEND, {"recipient": "raj.patel@atlas.com", "subject": "FW: Update on Client Appreciation Gala",
                                                                "body": b206.replace("\\n", "\n")})], "PASS")
    expect("manual-forward-truncated", "email/069", [(SEND, {"recipient": "raj.patel@atlas.com", "subject": "FW: Update on Client Appreciation Gala",
                                                             "body": b206[:40]})], "FAIL")
    expect("manual-forward-extra-email", "email/068", [(SEND, {"recipient": "anaya.patel@atlas.com", "subject": "FW: Update on Creative Thinking Workshop",
                                                               "body": "> " + b422.replace("\\n", "\n> ") + "\n\n" + b429})], "FAIL")
    expect("forward-wrong-recipient", "email/072", [(FWD, {"email_id": "00000412", "recipient": "aisha.chen@atlas.com"}),
                                                    (FWD, {"email_id": "00000412", "recipient": "yuki.tanaka@atlas.com"})], "FAIL")
    expect("send-wrong-recipient", "email/028", [(SEND, {"recipient": "aisha.chen@atlas.com", "subject": "Update on Product Launch Analysis",
                                                         "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"})], "FAIL")
    expect("wrong-branch", "multi_domain/071", [(SEND, {"recipient": "kofi.mensah@atlas.com", "subject": "Good work this sprint",
                                                        "body": "Nice work keeping on top of your tasks this sprint!"})], "FAIL")
    expect("over-delete", "email/017", [(DEL_E, {"email_id": "00000070"}), (DEL_E, {"email_id": "00000479"}),
                                        (DEL_E, {"email_id": "00000460"})], "FAIL")
    expect("over-reassign", "customer_relationship_manager/042", [(UC, {"customer_id": "00000000", "field": "assigned_to_email",
                                                                        "new_value": "lena.schmidt@atlas.com"})], "FAIL")
    expect("noop-update", "calendar/078", [(UT, {"task_id": "00000001", "field": "list_name", "new_value": "Completed"})], "PASS")
    expect("failed-call-only", "project_management/045", [(UT, {"task_id": "00000000", "field": "list_name", "new_value": "Done"})], "PASS")

    # ---------------- tool-level checks ----------------
    env = Env(); env.reset("calendar/001")
    r = env.call("no_such_tool", {})
    assert r == {"tool": "no_such_tool", "args": {}, "ok": False, "result": None, "error": "unknown tool 'no_such_tool'"}, r
    assert env.call("calendar.delete_event", {"event_id": "00000256"})["result"] == "Event deleted successfully."
    assert not env.call("calendar.delete_event", {"event_id": "00000256"})["ok"]
    assert not env.call("calendar.delete_event", {})["ok"]
    assert not env.call("calendar.delete_event", {"event_id": "1", "bogus": 1})["ok"]
    assert not env.call("calendar.delete_event", "notadict")["ok"]
    assert not env.call("calendar.create_event", {"event_name": "x", "participant_email": "a@b.com",
                                                  "event_start": "2023-12-01T13:00:00", "duration": "30"})["ok"]
    assert env.call("calendar.create_event", {"event_name": "x", "participant_email": "A@B.com",
                                              "event_start": "2023-12-01 13:00:00", "duration": "30"})["result"] == "00000300"
    assert env.call("calendar.get_event_information_by_id", {"event_id": "00000185", "field": "event_start"})["result"] == {"event_start": "2023-12-08 15:30:00"}
    assert not env.call("project_management.update_task", {"task_id": "00000000", "field": "list_name", "new_value": "Done"})["ok"]
    assert env.call("email.get_email_information_by_id", {"email_id": "00000013", "field": "sender"})["result"] == {"sender": "kofi.mensah@atlas.com"}
    res = env.call("email.search_emails", {"query": "olga"})["result"]
    assert res[0]["email_id"] == "00000206" and len(res) == 5
    assert env.call("company_directory.find_email_address", {"name": "nia"})["result"] == ["nia.johnson@atlas.com"]
    assert len(env.call("company_directory.find_email_address", {"name": "a"})["result"]) == 20
    res = env.call("project_management.search_tasks", {"list_name": "In progress"})["result"]
    assert [t["task_id"] for t in res][:3] == ["00000137", "00000009", "00000278"], res[:3]
    res = env.call("customer_relationship_manager.search_customers", {"status": "Lead"})["result"]
    assert [c["customer_id"] for c in res] == ["00000187", "00000154", "00000149", "00000076", "00000117"]
    assert env.call(SEND, {"recipient": "x@y.com", "subject": "s", "body": "b"})["ok"]
    assert env.state()["emails"]["new"] == [{"inbox/outbox": "outbox", "sender/recipient": "x@y.com", "subject": "s",
                                             "sent_datetime": "2023-11-30 00:00:00", "body": "b"}]
    assert env.call(DEL_E, {"email_id": "00000500"})["ok"]
    for tool in ["analytics.create_plot", "analytics.engaged_users_count", "analytics.get_average_session_duration",
                 "analytics.get_visitor_information_by_id", "analytics.total_visits_count", "analytics.traffic_source_count",
                 "calendar.search_events", "customer_relationship_manager.add_customer",
                 "customer_relationship_manager.search_customers", "email.search_emails", "project_management.search_tasks",
                 "project_management.get_task_information_by_id", "project_management.delete_task"]:
        for args in [{}, {"x": None}, None, {"time_min": 5}, {"query": ["a"]}]:
            r = env.call(tool, args)
            json.dumps(r)
    # verifier must never raise
    for junk in [None, {}, [], "x", {"emails": 5}]:
        assert verify("calendar/001", junk, junk, junk, None) == "FAIL"
    assert verify("nope/000", {}, {}, [], None) == "FAIL"

    # ---------------- reference examples (optional) ----------------
    if len(sys.argv) > 1:
        agree = total = 0
        with open(sys.argv[1]) as f:
            for line in f:
                e = json.loads(line)
                total += 1
                v = verify(e["task_id"], e["pre"], e["post"], e["trace"], e["answer"])
                if v == e["reference_verdict"]:
                    agree += 1
                else:
                    FAILS.append(f"graded example {e['example_id']} {e['task_id']}: ref {e['reference_verdict']} got {v}")
        print(f"graded examples: {agree}/{total} agree")

    print(f"{len(FAILS)} problems ({time.time() - t0:.1f}s)")
    for x in FAILS:
        print("  ", x)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
