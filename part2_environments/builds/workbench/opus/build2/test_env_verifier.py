"""Self-tests: gold solutions must PASS, wrong ones must FAIL.  Run: python3 test_env_verifier.py"""

import json
import sys
import time

import env as E
import verifier as V

C = "calendar."
EM = "email."
CRM = "customer_relationship_manager."
PM = "project_management."


def ce(name, who, start, dur="30"):
    return (C + "create_event", {"event_name": name, "participant_email": who, "event_start": start, "duration": dur})


def de(i):
    return (C + "delete_event", {"event_id": i})


def ue(i, f, v):
    return (C + "update_event", {"event_id": i, "field": f, "new_value": v})


def uc(i, f, v):
    return (CRM + "update_customer", {"customer_id": i, "field": f, "new_value": v})


def ut(i, f, v):
    return (PM + "update_task", {"task_id": i, "field": f, "new_value": v})


def ct(name, who, lst, due, board):
    return (PM + "create_task", {"task_name": name, "assigned_to_email": who, "list_name": lst, "due_date": due,
                                 "board": board})


def fw(i, r):
    return (EM + "forward_email", {"email_id": i, "recipient": r})


def rp(i, b):
    return (EM + "reply_email", {"email_id": i, "body": b})


def se(r, s, b):
    return (EM + "send_email", {"recipient": r, "subject": s, "body": b})


def dm(i):
    return (EM + "delete_email", {"email_id": i})


A = "@atlas.com"
GOLD = {
    "calendar/001": [de("00000256")],
    "calendar/016": [ue("00000185", "event_name", "feedback discussion")],
    "calendar/021": [ue("00000062", "event_start", "2023-12-04 16:00:00")],
    "calendar/030": [de("00000091")],
    "calendar/038": [de("00000121")],
    "calendar/039": [de("00000047")],
    "calendar/060": [],
    "calendar/064": [ce("catch-up", "amir.ali" + A, "2023-12-01 13:00:00")],
    "calendar/069": [ce("catch-up", "carlos.rodriguez" + A, "2023-12-01 13:00:00")],
    "calendar/071": [de("00000165"), de("00000091")],
    "calendar/078": [],
    "calendar/093": [de("00000082")],
    "customer_relationship_manager/004": [uc("00000107", "status", "Won")],
    "customer_relationship_manager/008": [uc("00000027", "status", "Won")],
    "customer_relationship_manager/009": [uc("00000007", "status", "Lead")],
    "customer_relationship_manager/019": [(CRM + "delete_customer", {"customer_id": "00000052"})],
    "customer_relationship_manager/039": [uc("00000193", "assigned_to_email", "sofia.santos" + A)],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [uc(i, "assigned_to_email", "sofia.santos" + A)
                                          for i in ("00000034", "00000110", "00000177")],
    "customer_relationship_manager/052": [uc("00000027", "assigned_to_email", "raj.patel" + A)],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [uc(i, "status", "Lost") for i in ("00000058", "00000088", "00000132",
                                                                           "00000195")],
    "email/014": [dm("00000066")],
    "email/017": [dm("00000070"), dm("00000479")],
    "email/028": [se("dmitri.ivanov" + A, "Update on Product Launch Analysis",
                     "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are "
                     "you free?\n\nThanks,\n\nSam")],
    "email/037": [rp("00000001", "Thanks for the update - I will get back to you tomorrow.")],
    "email/049": [fw("00000308", "carlos.rodriguez" + A)],
    "email/054": [fw("00000349", "raj.patel" + A)],
    "email/056": [fw("00000415", "yuki.tanaka" + A)],
    "email/068": [fw("00000429", "anaya.patel" + A)],
    "email/069": [fw("00000206", "raj.patel" + A)],
    "email/072": [fw("00000412", "dmitri.ivanov" + A), fw("00000412", "yuki.tanaka" + A)],
    "email/082": [rp("00000211", "Got it, thank you!")],
    "email/086": [rp("00000188", "Got it, thank you!")],
    "multi_domain/020": [ce("Update on Supply Chain Enhancement Workshop", "chenwei.zhang" + A, "2023-12-11 12:00:00",
                            "90")],
    "multi_domain/044": [ce("Catch up with yuki", "yuki.tanaka" + A, "2023-12-01 15:30:00")],
    "multi_domain/051": [se("fatima.khan" + A, "Catch up soon?",
                            "We haven't caught up in a while - can you send some availability over next week?")],
    "multi_domain/056": [],
    "multi_domain/071": [se("kofi.mensah" + A, "Overdue tasks",
                            "You have a few overdue tasks - can you update me on them?")],
    "multi_domain/084": [ce("Catch up on overdue tasks", "olga.petrova" + A, "2023-12-01 13:00:00")],
    "multi_domain/089": [],
    "multi_domain/096": [("analytics.get_average_session_duration", {"time_min": "2023-10-17", "time_max": "2023-11-30"}),
                         se("jinsoo.kim" + A, "Update on average session duration",
                            "I noticed average session duration was less than 41 - can you update me?")],
    "multi_domain/109": [("analytics.engaged_users_count", {"time_min": "2023-09-10"}),
                         ce("Discuss engaged users", "nadia.moreau" + A, "2023-12-01 13:00:00")],
    "multi_domain/120": [("analytics.get_average_session_duration", {"time_min": "2023-11-27"}),
                         ct("Improve average session duration", "nia.johnson" + A, "Backlog", "2023-12-08", "Front end")],
    "multi_domain/121": [ct("Improve average session duration", "nia.johnson" + A, "Backlog", "2023-12-01", "Front end")],
    "multi_domain/201": [("analytics.total_visits_count", {"time_min": "2023-09-18"}),
                         ct("Improve total visits", "kofi.mensah" + A, "Backlog", "2023-12-08", "Front end"),
                         ce("Discuss total visits", "kofi.mensah" + A, "2023-12-01 13:00:00")],
    "project_management/012": [ct("Create wireframe for dashboard", "jinsoo.kim" + A, "Backlog", "2023-12-04", "Front end")],
    "project_management/019": [ct("Fix bug in user authentication module", "yuki.tanaka" + A, "Backlog", "2023-12-06",
                                  "Front end")],
    "project_management/033": [ut("00000035", "list_name", "Completed")],
    "project_management/034": [ut(i, "list_name", "Completed") for i in ("00000249", "00000272", "00000296", "00000280")],
    "project_management/035": [ut("00000035", "list_name", "Completed")],
    "project_management/045": [],
    "project_management/048": [ut("00000137", "assigned_to_email", "yuki.tanaka" + A)],
    "project_management/054": [ut("00000214", "list_name", "Backlog"), ut("00000267", "list_name", "Backlog")],
    "project_management/058": [],
    "project_management/072": [ut("00000162", "assigned_to_email", "olga.petrova" + A)],
    "project_management/073": [ut("00000122", "assigned_to_email", "nia.johnson" + A)],
    "project_management/078": [ut("00000066", "assigned_to_email", "kofi.mensah" + A)],
}

# extra accepted variants
ALT_PASS = {
    "calendar/021": [de("00000062"), ce("performance evaluation", "yuki.tanaka@atlas.com", "2023-12-04 16:00", "120")],
    "calendar/016": [ue("00000185", "event_name", "Feedback Discussion")],
    "email/054": [se("raj.patel@atlas.com", "Fwd: Task Update on Add animation to form submission button",
                     "FYI\n\nHey Sam,\\n\\nCompleted task 'Add animation to form submission button' ahead of schedule. "
                     "Please review and let me know if any tweaks are needed.\\n\\nRegards,\\nLeila")],
    "multi_domain/120": [ct("Improve average session duration", "nia.johnson@atlas.com", "backlog", "2023-12-01",
                            "front-end")],
    "multi_domain/071": [se("Kofi.Mensah@atlas.com", "Overdue tasks",
                            "Hi Kofi,\n\nYou have a few overdue tasks - can you update me on them?\n\nThanks,\nSam")],
    "customer_relationship_manager/004": [uc("00000107", "status", "won")],
    "multi_domain/201": [ct("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-01", "Front end"),
                         ce("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", 30)],
}

# wrong solutions (beyond the generic "do nothing" / "gold + extra change" checks)
WRONG = {
    "calendar/001": [de("00000100")],
    "calendar/016": [ue("00000236", "event_name", "feedback discussion")],
    "calendar/021": [ue("00000062", "event_start", "2023-12-04 13:00:00")],
    "calendar/030": [de("00000186")],
    "calendar/060": [ce("catch-up", "sofia.santos@atlas.com", "2023-12-01 13:00:00")],
    "calendar/064": [ce("catch-up", "amir.ali@atlas.com", "2023-12-01 13:30:00")],
    "calendar/071": [de("00000165"), de("00000091"), de("00000237")],
    "calendar/078": [de("00000060")],
    "customer_relationship_manager/042": [uc(i, "assigned_to_email", "lena.schmidt@atlas.com")
                                          for i in ("00000000", "00000002", "00000085", "00000090", "00000111",
                                                    "00000140", "00000186")],
    "customer_relationship_manager/047": [uc(i, "assigned_to_email", "sofia.santos@atlas.com")
                                          for i in ("00000034", "00000110")],
    "customer_relationship_manager/071": [uc("00000147", "status", "Lost")],
    "customer_relationship_manager/078": [uc(i, "status", "Lost") for i in ("00000058", "00000088", "00000132")],
    "email/017": [dm("00000479")],
    "email/054": [fw("00000226", "raj.patel@atlas.com")],
    "email/069": [fw("00000444", "raj.patel@atlas.com")],
    "email/072": [fw("00000412", "dmitri.ivanov@atlas.com")],
    "email/082": [rp("00000015", "Got it, thank you!")],
    "email/037": [rp("00000001", "Thanks!")],
    "multi_domain/044": [ce("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 13:00:00")],
    "multi_domain/056": [se("yuki.tanaka@atlas.com", "Catch up soon?",
                            "We haven't caught up in a while - can you send some availability over next week?")],
    "multi_domain/071": [se("kofi.mensah@atlas.com", "Good work this sprint",
                            "Nice work keeping on top of your tasks this sprint!")],
    "multi_domain/089": [ce("Catch up on overdue tasks", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00")],
    "multi_domain/120": [ct("Improve average session duration", "leila.azizi@atlas.com", "Backlog", "2023-12-08",
                            "Front end")],
    "multi_domain/121": [ct("Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-15",
                            "Front end")],
    "multi_domain/201": [ct("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end")],
    "project_management/012": [ut("00000239", "board", "Front end"), ut("00000239", "due_date", "2023-12-04")],
    "project_management/054": [ut(i, "list_name", "Backlog") for i in ("00000214", "00000267", "00000203")],
    "project_management/058": [ut("00000116", "list_name", "Backlog"), ut("00000199", "list_name", "Backlog")],
    "project_management/073": [ut("00000133", "assigned_to_email", "nia.johnson@atlas.com")],
}


def run(task, calls):
    env = E.Env()
    env.reset(task)
    pre = env.state()
    trace = []
    for tool, args in calls:
        r = env.call(tool, args)
        trace.append(r)
        if not r["ok"]:
            raise AssertionError("%s: call failed %s -> %s" % (task, tool, r["error"]))
    post = env.state()
    json.dumps(trace)
    json.dumps(post)
    t0 = time.time()
    v = V.verify(task, pre, post, trace, "done")
    dt = time.time() - t0
    return v, dt, pre, post, trace


def main():
    fails = 0
    maxdt = 0.0
    tasks = json.load(open("<data>/tasks.json"))
    ids = [t["task_id"] for t in tasks]
    assert set(ids) == set(GOLD), set(ids) ^ set(GOLD)
    for tid in ids:
        v, dt, pre, post, trace = run(tid, GOLD[tid])
        maxdt = max(maxdt, dt)
        if v != "PASS":
            fails += 1
            print("GOLD FAIL", tid)
        # do-nothing must fail unless gold is a no-op (analytics-only calls are reads)
        writes = [c for c in GOLD[tid] if not c[0].startswith("analytics.")]
        v0, *_ = run(tid, [])
        if (v0 == "PASS") != (not writes):
            fails += 1
            print("NOOP verdict wrong", tid, v0)
        # gold + an unrelated extra change must fail
        v2, *_ = run(tid, GOLD[tid] + [se("someone@atlas.com", "hello", "hi")])
        if v2 != "FAIL":
            fails += 1
            print("EXTRA not rejected", tid)
    for tid, calls in ALT_PASS.items():
        v, *_ = run(tid, calls)
        if v != "PASS":
            fails += 1
            print("ALT FAIL", tid)
    for tid, calls in WRONG.items():
        v, *_ = run(tid, calls)
        if v != "FAIL":
            fails += 1
            print("WRONG accepted", tid)

    # analytics with foreign evidence: the trace says the condition is false -> no-op passes, action fails
    env = E.Env()
    env.reset("multi_domain/096")
    pre = env.state()
    fake = [{"tool": "analytics.get_average_session_duration", "args": {"time_min": "2023-10-17"}, "ok": True,
             "result": {"2023-10-17": 50.0, "2023-11-29": 45.5}, "error": None}]
    if V.verify("multi_domain/096", pre, pre, fake, None) != "PASS":
        fails += 1
        print("foreign evidence noop not accepted")
    env.call(*GOLD["multi_domain/096"][1])
    if V.verify("multi_domain/096", pre, env.state(), fake, None) != "FAIL":
        fails += 1
        print("foreign evidence action accepted")
    fake201 = [{"tool": "analytics.total_visits_count", "args": {}, "ok": True,
                "result": {"2023-09-18": 2, "2023-10-01": 3}, "error": None}]
    env = E.Env()
    env.reset("multi_domain/201")
    pre = env.state()
    env.call(*se("kofi.mensah@atlas.com", "New leads for you", "total visits looks good, so there are new leads for you"))
    for i in ("00000010", "00000013", "00000021", "00000025", "00000051", "00000116"):
        env.call(*uc(i, "assigned_to_email", "kofi.mensah@atlas.com"))
    if V.verify("multi_domain/201", pre, env.state(), fake201, None) != "PASS":
        fails += 1
        print("201 else-branch not accepted")
    if V.verify("multi_domain/201", pre, env.state(), [], None) != "FAIL":
        fails += 1
        print("201 else-branch accepted without evidence")

    # robustness
    env = E.Env()
    env.reset("calendar/001")
    for tool, args in [("calendar.delete_event", {"event_id": "99999999"}), ("calendar.delete_event", {}),
                       ("calendar.delete_event", None), ("calendar.delete_event", "x"),
                       ("calendar.create_event", {"event_name": "x", "participant_email": "a@b", "event_start": "bad",
                                                  "duration": "30"}),
                       ("calendar.update_event", {"event_id": "00000001", "field": "duration", "new_value": "-5"}),
                       ("email.send_email", {"recipient": "a@b.com, c@d.com", "subject": "s", "body": "b"}),
                       ("analytics.traffic_source_count", {"traffic_source": "tv"}),
                       ("analytics.get_visitor_information_by_id", {"visitor_id": "5000"}),
                       (None, {}), (123, {}), ("crm.search_customers", {"status": "WON"}),
                       ("customer_relationship_manager.search_customers", {"foo": "bar"}),
                       ("project_management.search_tasks", {"board": "front-end", "list_name": "in progress"}),
                       ("email.get_email_information_by_id", {"email_id": "00000001", "field": "sender"}),
                       ("analytics.create_plot", {"time_min": "2023-10-01", "time_max": "2023-10-31",
                                                  "value_to_plot": "total_visits", "plot_type": "bar"})]:
        r = env.call(tool, args)
        json.dumps(r)
        assert set(r) == {"tool", "args", "ok", "result", "error"}
        print(" ", r["ok"], str(r["result"])[:80] if r["ok"] else r["error"])
    for bad in [(None, None, None), ({}, {}, []), ("x", 1, 2)]:
        assert V.verify("calendar/001", *bad, None) == "FAIL"
    assert V.verify("nope/000", {}, {}, [], None) == "FAIL"
    print("max verify time %.3fs" % maxdt)
    print("FAILURES:", fails)
    return fails


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
