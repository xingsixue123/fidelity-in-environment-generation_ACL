"""Self-tests: golden episodes for all 60 tasks, alternatives that must PASS, and
negative episodes that must FAIL. Run:  python3 tests/test_all.py"""

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from env import Env, ANALYTICS_ROWS  # noqa: E402
from verifier import verify, EXPECTED  # noqa: E402

SPEC = "<data>/spec"

C = "calendar.create_event"
D = "calendar.delete_event"
U = "calendar.update_event"
CU = "customer_relationship_manager.update_customer"
CD = "customer_relationship_manager.delete_customer"
ED = "email.delete_email"
SEND = "email.send_email"
REPLY = "email.reply_email"
FWD = "email.forward_email"
PC = "project_management.create_task"
PU = "project_management.update_task"


def ev(name, who, start, dur="30"):
    return (C, {"event_name": name, "participant_email": who, "event_start": start, "duration": dur})


def task(name, who, due, board="Front end", lst="Backlog"):
    return (PC, {"task_name": name, "assigned_to_email": who, "list_name": lst, "due_date": due, "board": board})


GOLDEN = {
    "calendar/001": [(D, {"event_id": "00000256"})],
    "calendar/016": [(U, {"event_id": "00000185", "field": "event_name", "new_value": "feedback discussion"})],
    "calendar/021": [(U, {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:00:00"})],
    "calendar/030": [(D, {"event_id": "00000091"})],
    "calendar/038": [(D, {"event_id": "00000121"})],
    "calendar/039": [(D, {"event_id": "00000047"})],
    "calendar/060": [],
    "calendar/064": [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00")],
    "calendar/069": [ev("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00")],
    "calendar/071": [(D, {"event_id": "00000165"}), (D, {"event_id": "00000091"})],
    "calendar/078": [],
    "calendar/093": [(D, {"event_id": "00000082"})],
    "customer_relationship_manager/004": [(CU, {"customer_id": "00000107", "field": "status", "new_value": "Won"})],
    "customer_relationship_manager/008": [(CU, {"customer_id": "00000027", "field": "status", "new_value": "Won"})],
    "customer_relationship_manager/009": [(CU, {"customer_id": "00000007", "field": "status", "new_value": "Lead"})],
    "customer_relationship_manager/019": [(CD, {"customer_id": "00000052"})],
    "customer_relationship_manager/039": [
        (CU, {"customer_id": "00000193", "field": "assigned_to_email", "new_value": "sofia.santos@atlas.com"})
    ],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [
        (CU, {"customer_id": i, "field": "assigned_to_email", "new_value": "sofia.santos@atlas.com"})
        for i in ["00000034", "00000110", "00000177"]
    ],
    "customer_relationship_manager/052": [
        (CU, {"customer_id": "00000027", "field": "assigned_to_email", "new_value": "raj.patel@atlas.com"})
    ],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [
        (CU, {"customer_id": i, "field": "status", "new_value": "Lost"})
        for i in ["00000058", "00000088", "00000132", "00000195"]
    ],
    "email/014": [(ED, {"email_id": "00000066"})],
    "email/017": [(ED, {"email_id": "00000070"}), (ED, {"email_id": "00000479"})],
    "email/028": [
        (SEND, {
            "recipient": "dmitri.ivanov@atlas.com",
            "subject": "Update on Product Launch Analysis",
            "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                    "When are you free?\n\nThanks,\n\nSam",
        })
    ],
    "email/037": [(REPLY, {"email_id": "00000001", "body": "Thanks for the update - I will get back to you tomorrow."})],
    "email/049": [(FWD, {"email_id": "00000308", "recipient": "carlos.rodriguez@atlas.com"})],
    "email/054": [(FWD, {"email_id": "00000349", "recipient": "raj.patel@atlas.com"})],
    "email/056": [(FWD, {"email_id": "00000415", "recipient": "yuki.tanaka@atlas.com"})],
    "email/068": [(FWD, {"email_id": "00000429", "recipient": "anaya.patel@atlas.com"})],
    "email/069": [(FWD, {"email_id": "00000206", "recipient": "raj.patel@atlas.com"})],
    "email/072": [
        (FWD, {"email_id": "00000412", "recipient": "dmitri.ivanov@atlas.com"}),
        (FWD, {"email_id": "00000412", "recipient": "yuki.tanaka@atlas.com"}),
    ],
    "email/082": [(REPLY, {"email_id": "00000211", "body": "Got it, thank you!"})],
    "email/086": [(REPLY, {"email_id": "00000188", "body": "Got it, thank you!"})],
    "multi_domain/020": [
        ev("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", "90")
    ],
    "multi_domain/044": [ev("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00")],
    "multi_domain/051": [
        (SEND, {"recipient": "fatima.khan@atlas.com", "subject": "Catch up soon?",
                "body": "We haven't caught up in a while - can you send some availability over next week?"})
    ],
    "multi_domain/056": [],
    "multi_domain/071": [
        (SEND, {"recipient": "kofi.mensah@atlas.com", "subject": "Overdue tasks",
                "body": "You have a few overdue tasks - can you update me on them?"})
    ],
    "multi_domain/084": [ev("Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00")],
    "multi_domain/089": [],
    "multi_domain/096": [
        (SEND, {"recipient": "jinsoo.kim@atlas.com", "subject": "Update on average session duration",
                "body": "I noticed average session duration was less than 41 - can you update me?"})
    ],
    "multi_domain/109": [ev("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00")],
    "multi_domain/120": [task("Improve average session duration", "nia.johnson@atlas.com", "2023-12-08")],
    "multi_domain/121": [task("Improve average session duration", "nia.johnson@atlas.com", "2023-12-01")],
    "multi_domain/201": [
        task("Improve total visits", "kofi.mensah@atlas.com", "2023-12-08"),
        ev("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00"),
    ],
    "project_management/012": [task("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04")],
    "project_management/019": [task("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06")],
    "project_management/033": [(PU, {"task_id": "00000035", "field": "list_name", "new_value": "Completed"})],
    "project_management/034": [
        (PU, {"task_id": i, "field": "list_name", "new_value": "Completed"})
        for i in ["00000249", "00000272", "00000280", "00000296"]
    ],
    "project_management/035": [(PU, {"task_id": "00000035", "field": "list_name", "new_value": "Completed"})],
    "project_management/045": [],
    "project_management/048": [
        (PU, {"task_id": "00000137", "field": "assigned_to_email", "new_value": "yuki.tanaka@atlas.com"})
    ],
    "project_management/054": [
        (PU, {"task_id": i, "field": "list_name", "new_value": "Backlog"}) for i in ["00000214", "00000267"]
    ],
    "project_management/058": [],
    "project_management/072": [
        (PU, {"task_id": "00000162", "field": "assigned_to_email", "new_value": "olga.petrova@atlas.com"})
    ],
    "project_management/073": [
        (PU, {"task_id": "00000122", "field": "assigned_to_email", "new_value": "nia.johnson@atlas.com"})
    ],
    "project_management/078": [
        (PU, {"task_id": "00000066", "field": "assigned_to_email", "new_value": "kofi.mensah@atlas.com"})
    ],
}

READS = [
    ("calendar.search_events", {"query": "yuki", "time_min": "2023-12-04 00:00:00", "time_max": "2023-12-04 23:59:59"}),
    ("email.search_emails", {"query": "nia", "date_min": "2023-11-26"}),
    ("analytics.get_average_session_duration", {"time_min": "2023-10-17", "time_max": "2023-11-30"}),
    ("project_management.search_tasks", {"assigned_to_email": "santiago", "list_name": "in progress"}),
    ("customer_relationship_manager.search_customers", {"assigned_to_email": "nadia", "status": "lead"}),
    ("company_directory.find_email_address", {"name": "kofi"}),
]

FAILS = 0


def check(cond, msg):
    global FAILS
    if not cond:
        FAILS += 1
        print("FAILED:", msg)


def run(tid, calls, reads=False):
    env = Env()
    env.reset(tid)
    pre = env.state()
    trace = []
    for tool, args in (READS if reads else []) + list(calls):
        out = env.call(tool, args)
        trace.append(out)
    post = env.state()
    json.dumps(trace)
    json.dumps(post)
    return pre, post, trace


def verdict(tid, calls, reads=False, answer="done"):
    pre, post, trace = run(tid, calls, reads)
    for t in trace:
        if t["tool"] in {c[0] for c in calls} and not t["ok"]:
            print("  call failed in", tid, t)
    return verify(tid, pre, post, trace, answer)


def main():
    tasks = json.load(open(os.path.join(SPEC, "tasks.json")))
    ids = [t["task_id"] for t in tasks]
    check(sorted(ids) == sorted(EXPECTED) == sorted(GOLDEN), "task id sets match")

    # pre-state round trip
    env = Env()
    env.reset("calendar/001")
    raw = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
    check(env.state() == raw, "state() after reset equals the pre-state file")

    # golden episodes, with and without reads, and with a missing answer
    for tid in ids:
        check(verdict(tid, GOLDEN[tid]) == "PASS", f"golden {tid}")
        check(verdict(tid, GOLDEN[tid], reads=True, answer=None) == "PASS", f"golden+reads {tid}")
        if GOLDEN[tid]:
            check(verdict(tid, []) == "FAIL", f"no-op must fail {tid}")
        # an extra confirmation email always fails
        extra = (SEND, {"recipient": "raj.patel@atlas.com", "subject": "Done", "body": "Done."})
        check(verdict(tid, GOLDEN[tid] + [extra]) == "FAIL", f"extra email must fail {tid}")
        # an unrequested plot always fails
        plot = ("analytics.create_plot", {"time_min": "2023-11-01", "time_max": "2023-11-29",
                                          "value_to_plot": "total_visits", "plot_type": "bar"})
        check(verdict(tid, GOLDEN[tid] + [plot]) == "FAIL", f"plot must fail {tid}")

    # ---- accepted alternatives
    alt = {
        "calendar/016": [(U, {"event_id": "00000185", "field": "event_name", "new_value": "Feedback Discussion "})],
        "calendar/064": [ev("catch-up", "Amir.Ali@atlas.com", "2023-12-01 13:00:00", 30)],
        "email/037": [(SEND, {"recipient": "raj.patel@atlas.com", "subject": "Re: Update on IT Systems Update Briefing",
                              "body": "Thanks for the update - I will get back to you tomorrow."})],
        "email/082": [(SEND, {"recipient": "chenwei.zhang@atlas.com",
                              "subject": "RE: re: Task Update on Fix alignment issue in homepage",
                              "body": " Got it, thank you!\n"})],
        "email/054": [
            (FWD, {"email_id": "00000349", "recipient": "raj"}),  # invalid: rejected, costs nothing
            (FWD, {"email_id": "00000349", "recipient": "raj.patel@atlas.com"}),
        ],
        "email/068": [(SEND, {"recipient": "anaya.patel@atlas.com",
                              "subject": "Fwd: Update on Creative Thinking Workshop",
                              "body": "Hi Anaya, forwarding this from Akira.\n\n" + raw["emails"]["seed"]["00000429"]["body"]})],
        "email/072": [
            (FWD, {"email_id": "00000412", "recipient": "dmitri.ivanov@atlas.com"}),
            (FWD, {"email_id": "00000500", "recipient": "yuki.tanaka@atlas.com"}),  # forward the outbox copy
        ],
        "multi_domain/120": [task("Improve average session duration", "nia.johnson@atlas.com", "2023-12-01")],
        "project_management/012": [task("create wireframe for dashboard", "JINSOO.KIM@atlas.com", "2023-12-04")],
        "project_management/033": [
            (PU, {"task_id": "00000035", "field": "list_name", "new_value": "completed"}),  # rejected
            (PU, {"task_id": "00000035", "field": "list_name", "new_value": "In Progress"}),
            (PU, {"task_id": "00000035", "field": "list_name", "new_value": "Completed"}),
        ],
        "calendar/069": [  # duplicate event deleted before the end is fine
            ev("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00"),
            ev("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00"),
            (D, {"event_id": "00000301"}),
        ],
        "calendar/060": [("calendar.search_events", {"query": "sofia"})],
    }
    for tid, calls in alt.items():
        check(verdict(tid, calls) == "PASS", f"alternative must pass {tid}")

    # ---- rejected variants
    seed = raw["emails"]["seed"]
    bad = {
        "calendar/016": [(U, {"event_id": "00000185", "field": "event_name", "new_value": "feedback discussion meeting"})],
        "calendar/021": [(U, {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:30:00"})],
        "calendar/064": [ev("Catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00")],
        "calendar/069": [ev("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 14:00:00")],
        "calendar/071": [(D, {"event_id": "00000165"})],
        "calendar/078": [(D, {"event_id": "00000060"})],
        "email/014": [(ED, {"email_id": "00000066"}), (ED, {"email_id": "00000403"})],
        "email/028": [(SEND, {"recipient": "dmitri.ivanov@atlas.com", "subject": "Update on Product Launch Analysis",
                              "body": "Hey dmitri,\\n\\nI have some ideas for the process review that I'd like to run "
                                      "by you. When are you free?\\n\\nThanks,\\n\\nSam"})],
        "email/037": [(REPLY, {"email_id": "00000001",
                               "body": "Thanks for the update - I will get back to you tomorrow.\n\nBest,\nSam"})],
        "email/049": [],
        "email/069": [(FWD, {"email_id": "00000444", "recipient": "raj.patel@atlas.com"})],
        "email/086": [(REPLY, {"email_id": "00000291", "body": "Got it, thank you!"})],
        "email/072": [(SEND, {"recipient": "dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com",
                              "subject": "FW: Update on IT Systems Update Briefing",
                              "body": seed["00000412"]["body"]})],
        "email/054": [(SEND, {"recipient": "raj.patel@atlas.com",
                              "subject": "FW: Task Update on Add animation to form submission button",
                              "body": "Leila completed the form submission button animation."})],
        "email/056": [(SEND, {"recipient": "yuki.tanaka@atlas.com",
                              "subject": "FW: Task Update on Design logo for blog",
                              "body": seed["00000415"]["body"] + "\n\n" + seed["00000310"]["body"]})],
        "email/082": [(REPLY, {"email_id": "00000211", "body": "Got it, thank you!"}),
                      (REPLY, {"email_id": "00000211", "body": "Got it, thank you!"}),
                      (ED, {"email_id": "00000501"})],  # duplicate sent then deleted
        "multi_domain/044": [ev("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01T15:30:00")],
        "multi_domain/089": [ev("Catch up on overdue tasks", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00")],
        "multi_domain/120": [task("Improve average session duration", "nia.johnson@atlas.com", "2023-12-15")],
        "multi_domain/201": [task("Improve total visits", "kofi.mensah@atlas.com", "2023-12-08")],
        "project_management/054": [
            (PU, {"task_id": i, "field": "list_name", "new_value": "Backlog"})
            for i in ["00000214", "00000267", "00000203"]
        ],
        "project_management/058": [(PU, {"task_id": "00000116", "field": "list_name", "new_value": "Backlog"})],
        "project_management/073": [
            (PU, {"task_id": "00000133", "field": "assigned_to_email", "new_value": "nia.johnson@atlas.com"})
        ],
        "customer_relationship_manager/042": [
            (CU, {"customer_id": "00000085", "field": "assigned_to_email", "new_value": "lena.schmidt@atlas.com"})
        ],
        "customer_relationship_manager/009": [  # delete and recreate instead of update in place
            (CD, {"customer_id": "00000007"}),
            ("customer_relationship_manager.add_customer", {
                "customer_name": "Jamie Davis", "assigned_to_email": "sofia.santos@atlas.com", "status": "Lead",
                "customer_email": "jamie.davis@omnibiotech", "last_contact_date": "2023-11-03",
                "product_interest": "Software", "follow_up_by": "2023-11-18"}),
        ],
        "calendar/030": [(D, {"event_id": "00000091"}), (D, {"event_id": "00000186"})],
        "project_management/019": [task("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06",
                                        board="Back end")],
    }
    for tid, calls in bad.items():
        check(verdict(tid, calls) == "FAIL", f"bad variant must fail {tid}")

    # delete-and-recreate that gets the SAME id back (max-id seed row) must fail
    env = Env()
    env.reset("calendar/016")
    pre = env.state()
    row = pre["calendar_events"]["seed"]["00000299"]
    trace = [env.call(D, {"event_id": "00000299"}),
             env.call(C, {"event_name": row["event_name"], "participant_email": row["participant_email"],
                          "event_start": row["event_start"], "duration": row["duration"]}),
             env.call(U, {"event_id": "00000185", "field": "event_name", "new_value": "feedback discussion"})]
    post = env.state()
    check(trace[1]["result"] == "00000299", "id reuse happens")
    check(post["calendar_events"]["seed"]["00000299"] == row, "reused row shows under seed")
    check(verify("calendar/016", pre, post, trace, None) == "FAIL", "same-id recreate must fail")
    check(verify("calendar/016", pre, post, trace[2:], None) == "PASS", "sanity without trace")

    # an email sent after deleting the max-id seed email lands under `seed`; judged as new
    env = Env()
    env.reset("email/082")
    pre = env.state()
    trace = [env.call(ED, {"email_id": "00000499"}),
             env.call(REPLY, {"email_id": "00000211", "body": "Got it, thank you!"})]
    post = env.state()
    check("00000499" in post["emails"]["seed"] and not post["emails"]["new"], "email id reuse shows under seed")
    check(verify("email/082", pre, post, trace, None) == "FAIL", "unrequested delete of 499 fails")

    # robustness: garbage inputs never raise
    for args in [(None, None, None, None), ("email/082", {}, {}, None), ("nope", pre, post, [], None)[:4],
                 ("email/082", pre, {"emails": 5}, "x")]:
        check(verify(*args, None) == "FAIL", f"garbage -> FAIL {args[0]}")

    # env robustness
    env = Env()
    check(env.call("email.search_emails", {})["ok"] is False, "call before reset is an error")
    env.reset("email/082")
    for tool, args in [
        ("no_such_tool", {}), (C, None), (C, "x"), (C, {"event_name": 5}), (D, {"event_id": "99999999"}),
        (U, {"event_id": "00000001", "field": "event_id", "new_value": "1"}),
        (C, {"event_name": "x", "participant_email": "a@b.com", "event_start": "2023-12-01T10:00:00", "duration": "30"}),
        (C, {"event_name": "x", "participant_email": "a@b.com", "event_start": "2023-12-01 10:00:00", "duration": "30.0"}),
        (PC, {"task_name": "x", "assigned_to_email": "nobody@atlas.com", "list_name": "Backlog",
              "due_date": "2023-12-01", "board": "Front end"}),
        (PU, {"task_id": "00000001", "field": "board", "new_value": "front-end"}),
        (CU, {"customer_id": "00000001", "field": "status", "new_value": "won"}),
        ("analytics.create_plot", {"time_min": "2023-11-01"}),
        ("analytics.traffic_source_count", {"traffic_source": "tv"}),
        ("email.get_email_information_by_id", {"email_id": "00000001", "field": "nope"}),
        (SEND, {"recipient": "a@b.com; c@d.com", "subject": "s", "body": "b"}),
        ("email.search_emails", {"query": ["x"]}),
        (C, {"bogus": 1}),
    ]:
        out = env.call(tool, args)
        json.dumps(out)
        check(out["ok"] is False and isinstance(out["error"], str), f"bad call rejected {tool} {args}")
    check(env.state()["calendar_events"]["new"] == [], "rejected calls changed nothing")

    # env read semantics
    r = env.call("calendar.search_events", {"query": "yuki", "time_min": "2023-12-04 00:00:00",
                                            "time_max": "2023-12-04 23:59:59"})
    check(r["ok"] and [e["event_id"] for e in r["result"]] == ["00000062"], "calendar search")
    r = env.call("email.search_emails", {"query": "olga"})
    check(r["ok"] and r["result"][0]["email_id"] == "00000206", "email search newest first")
    r = env.call("company_directory.find_email_address", {"name": "Yuki Tanaka"})
    check(r["result"] == ["yuki.tanaka@atlas.com"], "directory lookup")
    r = env.call("email.get_email_information_by_id", {"email_id": "00000001", "field": "sent_date"})
    check(r["result"] == {"sent_date": "2023-11-06 13:10:35"}, "email field alias")
    r = env.call("analytics.engaged_users_count", {"time_min": "2023-09-10", "time_max": "2023-11-30"})
    check(min(r["result"].values()) == 0 and len(r["result"]) == 81, "engaged users has a zero day")
    r = env.call("analytics.get_average_session_duration", {"time_min": "2023-10-03"})
    vals = list(r["result"].values())
    check(max(vals) > 41 and min(vals) < 41, "avg session duration straddles 41")
    r = env.call("analytics.get_average_session_duration", {"time_min": "2023-11-27"})
    check(max(r["result"].values()) > 19, "avg > 19 since 11-27")
    r = env.call("analytics.total_visits_count", {"time_min": "2023-09-01", "time_max": "2023-11-30"})
    check(len(r["result"]) == 90 and sum(r["result"].values()) == 1000, "90 days, 1000 visits")
    check(max(r["result"].values()) > 3, "visits > 3")
    check(len(ANALYTICS_ROWS) == 1000, "1000 analytics rows")
    r = env.call("analytics.get_visitor_information_by_id", {"visitor_id": "000"})
    check(r["ok"] and set(r["result"]) == {"date_of_visit", "visitor_id", "page_views",
                                           "session_duration_seconds", "traffic_source", "user_engaged"},
          "visitor info")
    env.call(REPLY, {"email_id": "00000211", "body": "x"})
    st = env.state()["emails"]["new"][0]
    check(st["sent_datetime"] == {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}
          and st["subject"] == "Task Update on Fix alignment issue in homepage"
          and st["sender/recipient"] == "chenwei.zhang@atlas.com" and "email_id" not in st, "reply row format")

    # timing
    pre, post, trace = run("email/056", GOLDEN["email/056"])
    t0 = time.perf_counter()
    for _ in range(20):
        verify("email/056", pre, post, trace, None)
    pre2, post2, trace2 = run("email/068", alt["email/068"])
    for _ in range(20):
        verify("email/068", pre2, post2, trace2, None)
    dt = (time.perf_counter() - t0) / 40
    check(dt < 0.2, f"verify is fast ({dt * 1000:.1f} ms)")
    print(f"verify avg {dt * 1000:.1f} ms")

    print("ALL OK" if FAILS == 0 else f"{FAILS} FAILURES")
    return FAILS


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
