"""Self-tests: python3 test_env_verifier.py  (stdlib only)."""

import json
import time

import env
import verifier

C, E, CRM, PM, A = "calendar.", "email.", "customer_relationship_manager.", "project_management.", "analytics."


def ev(name, who, start, dur):
    return (C + "create_event", {"event_name": name, "participant_email": who, "event_start": start,
                                 "duration": str(dur)})


def upd_c(i, f, v):
    return (CRM + "update_customer", {"customer_id": i, "field": f, "new_value": v})


def upd_t(i, f, v):
    return (PM + "update_task", {"task_id": i, "field": f, "new_value": v})


def fwd(i, r):
    return (E + "forward_email", {"email_id": i, "recipient": r})


def task(name, who, due, board="Front end", lst="Backlog"):
    return (PM + "create_task", {"task_name": name, "assigned_to_email": who, "list_name": lst,
                                 "due_date": due, "board": board})


def send(r, s, b):
    return (E + "send_email", {"recipient": r, "subject": s, "body": b})


AT = "@atlas.com"
GOLD = {
    "calendar/001": [(C + "delete_event", {"event_id": "00000256"})],
    "calendar/016": [(C + "update_event", {"event_id": "00000185", "field": "event_name",
                                           "new_value": "feedback discussion"})],
    "calendar/021": [(C + "update_event", {"event_id": "00000062", "field": "event_start",
                                           "new_value": "2023-12-04 16:00:00"})],
    "calendar/030": [(C + "delete_event", {"event_id": "00000091"})],
    "calendar/038": [(C + "delete_event", {"event_id": "00000121"})],
    "calendar/039": [(C + "delete_event", {"event_id": "00000047"})],
    "calendar/060": [(C + "search_events", {"query": "sofia", "time_min": "2023-11-27 00:00:00",
                                            "time_max": "2023-11-30 00:00:00"})],
    "calendar/064": [ev("catch-up", "amir.ali" + AT, "2023-12-01 13:00:00", 30)],
    "calendar/069": [ev("catch-up", "carlos.rodriguez" + AT, "2023-12-01 13:00:00", 30)],
    "calendar/071": [(C + "delete_event", {"event_id": "00000165"}), (C + "delete_event", {"event_id": "00000091"})],
    "calendar/078": [],
    "calendar/093": [(C + "delete_event", {"event_id": "00000082"})],
    "customer_relationship_manager/004": [upd_c("00000107", "status", "Won")],
    "customer_relationship_manager/008": [upd_c("00000027", "status", "Won")],
    "customer_relationship_manager/009": [upd_c("00000007", "status", "Lead")],
    "customer_relationship_manager/019": [(CRM + "delete_customer", {"customer_id": "00000052"})],
    "customer_relationship_manager/039": [upd_c("00000193", "assigned_to_email", "sofia.santos" + AT)],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [upd_c(i, "assigned_to_email", "sofia.santos" + AT)
                                          for i in ("00000034", "00000110", "00000177")],
    "customer_relationship_manager/052": [upd_c("00000027", "assigned_to_email", "raj.patel" + AT)],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [upd_c(i, "status", "Lost")
                                          for i in ("00000058", "00000088", "00000132", "00000195")],
    "email/014": [(E + "delete_email", {"email_id": "00000066"})],
    "email/017": [(E + "delete_email", {"email_id": "00000070"}), (E + "delete_email", {"email_id": "00000479"})],
    "email/028": [send("dmitri.ivanov" + AT, "Update on Product Launch Analysis",
                       "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                       "When are you free?\n\nThanks,\n\nSam")],
    "email/037": [(E + "reply_email", {"email_id": "00000001",
                                       "body": "Thanks for the update - I will get back to you tomorrow."})],
    "email/049": [fwd("00000308", "carlos.rodriguez" + AT)],
    "email/054": [fwd("00000349", "raj.patel" + AT)],
    "email/056": [fwd("00000415", "yuki.tanaka" + AT)],
    "email/068": [fwd("00000429", "anaya.patel" + AT)],
    "email/069": [fwd("00000206", "raj.patel" + AT)],
    "email/072": [fwd("00000412", "dmitri.ivanov" + AT), fwd("00000412", "yuki.tanaka" + AT)],
    "email/082": [(E + "reply_email", {"email_id": "00000211", "body": "Got it, thank you!"})],
    "email/086": [(E + "reply_email", {"email_id": "00000188", "body": "Got it, thank you!"})],
    "multi_domain/020": [ev("Update on Supply Chain Enhancement Workshop", "chenwei.zhang" + AT,
                            "2023-12-11 12:00:00", 90)],
    "multi_domain/044": [ev("Catch up with yuki", "yuki.tanaka" + AT, "2023-12-01 15:30:00", 30)],
    "multi_domain/051": [send("fatima.khan" + AT, "Catch up soon?",
                              "We haven't caught up in a while - can you send some availability over next week?")],
    "multi_domain/056": [],
    "multi_domain/071": [send("kofi.mensah" + AT, "Overdue tasks",
                              "You have a few overdue tasks - can you update me on them?")],
    "multi_domain/084": [ev("Catch up on overdue tasks", "olga.petrova" + AT, "2023-12-01 13:00:00", 30)],
    "multi_domain/089": [],
    "multi_domain/096": [(A + "get_average_session_duration", {"time_min": "2023-10-17", "time_max": "2023-11-30"})],
    "multi_domain/109": [(A + "engaged_users_count", {"time_min": "2023-09-10", "time_max": "2023-11-30"}),
                         ev("Discuss engaged users", "nadia.moreau" + AT, "2023-12-01 13:00:00", 30)],
    "multi_domain/120": [(A + "get_average_session_duration", {"time_min": "2023-11-27"}),
                         task("Improve average session duration", "nia.johnson" + AT, "2023-12-08")],
    "multi_domain/121": [(A + "get_average_session_duration", {"time_min": "2023-10-03"}),
                         task("Improve average session duration", "nia.johnson" + AT, "2023-12-08")],
    "multi_domain/201": [(A + "total_visits_count", {"time_min": "2023-09-18"}),
                         task("Improve total visits", "kofi.mensah" + AT, "2023-12-08"),
                         ev("Discuss total visits", "kofi.mensah" + AT, "2023-12-01 13:00:00", 30)],
    "project_management/012": [task("Create wireframe for dashboard", "jinsoo.kim" + AT, "2023-12-04")],
    "project_management/019": [task("Fix bug in user authentication module", "yuki.tanaka" + AT, "2023-12-06")],
    "project_management/033": [upd_t("00000035", "list_name", "Completed")],
    "project_management/034": [upd_t(i, "list_name", "Completed")
                               for i in ("00000249", "00000272", "00000280", "00000296")],
    "project_management/035": [upd_t("00000035", "list_name", "Completed")],
    "project_management/045": [],
    "project_management/048": [upd_t("00000137", "assigned_to_email", "yuki.tanaka" + AT)],
    "project_management/054": [upd_t("00000214", "list_name", "Backlog"), upd_t("00000267", "list_name", "Backlog")],
    "project_management/058": [],
    "project_management/072": [upd_t("00000162", "assigned_to_email", "olga.petrova" + AT)],
    "project_management/073": [upd_t("00000122", "assigned_to_email", "nia.johnson" + AT)],
    "project_management/078": [upd_t("00000066", "assigned_to_email", "kofi.mensah" + AT)],
}

# other correct ways of doing the task (must PASS)
ALT_PASS = {
    "calendar/016": [(C + "update_event", {"event_id": "00000185", "field": "event_name",
                                           "new_value": "Feedback Discussion"})],
    "calendar/021": [(C + "delete_event", {"event_id": "00000062"}),
                     ev("performance evaluation", "yuki.tanaka" + AT, "2023-12-04 16:00:00", 120)],
    "calendar/064": [ev("Catch-up", "Amir.Ali" + AT, "2023-12-01 13:00:00", 30)],
    "customer_relationship_manager/004": [upd_c("00000107", "status", "won")],
    "email/069": [fwd("00000444", "raj.patel" + AT)],
    "email/086": [(E + "reply_email", {"email_id": "00000291", "body": "Got it, thank you!"})],
    "email/082": [send("chenwei.zhang" + AT, "Re: Task Update on Fix alignment issue in homepage",
                       "Hi Chenwei,\n\nGot it, thank you!\n\nBest,\nSam")],
    "email/054": [send("raj.patel" + AT, "Fwd: Task Update on Add animation to form submission button",
                       "Forwarding this to you.\n\n" + json.load(open(
                           env.os.path.join(env.DEFAULT_PRE_STATES, "state_000.json")))["emails"]["seed"][
                           "00000349"]["body"].replace("\\n", "\n"))],
    "multi_domain/120": [(A + "get_average_session_duration", {"time_min": "2023-11-27"}),
                         task("Improve average session duration", "nia.johnson" + AT, "2023-12-01")],
    "multi_domain/201": [(A + "total_visits_count", {"time_min": "2023-09-18", "time_max": "2023-11-29"}),
                         task("Improve total visits", "kofi.mensah" + AT, "2023-12-01", board="front-end",
                              lst="backlog"),
                         ev("Discuss total visits", "kofi.mensah" + AT, "2023-12-01 13:00:00", 30),
                         (A + "create_plot", {"time_min": "2023-09-18", "time_max": "2023-11-29",
                                              "value_to_plot": "total_visits", "plot_type": "line"})],
    "project_management/034": [upd_t(i, "list_name", "completed")
                               for i in ("00000249", "00000272", "00000280", "00000296")],
}

# wrong outcomes (must FAIL)
WRONG = {
    "calendar/001": [(C + "delete_event", {"event_id": "00000100"})],
    "calendar/016": [(C + "update_event", {"event_id": "00000236", "field": "event_name",
                                           "new_value": "feedback discussion"})],
    "calendar/021": [(C + "update_event", {"event_id": "00000062", "field": "event_start",
                                           "new_value": "2023-12-04 15:30:00"})],
    "calendar/039": [(C + "delete_event", {"event_id": "00000103"})],
    "calendar/060": [ev("catch-up", "sofia.santos" + AT, "2023-12-01 13:00:00", 30)],
    "calendar/064": [ev("catch-up", "amir.ali" + AT, "2023-12-01 09:00:00", 30)],
    "calendar/071": [(C + "delete_event", {"event_id": "00000165"})],
    "calendar/078": [(C + "delete_event", {"event_id": "00000060"})],
    "customer_relationship_manager/042": [upd_c(i, "assigned_to_email", "lena.schmidt" + AT)
                                          for i in ("00000000", "00000002", "00000085", "00000090", "00000111",
                                                    "00000140", "00000186")],
    "customer_relationship_manager/047": [upd_c(i, "assigned_to_email", "sofia.santos" + AT)
                                          for i in ("00000034", "00000110")],
    "customer_relationship_manager/078": [upd_c(i, "status", "Lost")
                                          for i in ("00000058", "00000088", "00000132", "00000195", "00000037")],
    "email/014": [(E + "delete_email", {"email_id": "00000066"}), (E + "delete_email", {"email_id": "00000403"})],
    "email/028": [send("dmitri.ivanov" + AT, "Product Launch", "Hey dmitri, when are you free?")],
    "email/037": [(E + "reply_email", {"email_id": "00000255",
                                       "body": "Thanks for the update - I will get back to you tomorrow."})],
    "email/054": [fwd("00000226", "raj.patel" + AT)],
    "email/072": [fwd("00000412", "dmitri.ivanov" + AT)],
    "email/082": [(E + "reply_email", {"email_id": "00000015", "body": "Got it, thank you!"})],
    "multi_domain/044": [ev("Catch up with yuki", "yuki.tanaka" + AT, "2023-12-01 13:00:00", 30)],
    "multi_domain/056": [send("yuki.tanaka" + AT, "Catch up soon?",
                              "We haven't caught up in a while - can you send some availability over next week?")],
    "multi_domain/071": [send("kofi.mensah" + AT, "Good work this sprint",
                              "Nice work keeping on top of your tasks this sprint!")],
    "multi_domain/089": [ev("Catch up on overdue tasks", "carlos.rodriguez" + AT, "2023-12-01 13:00:00", 30)],
    "multi_domain/096": [(A + "get_average_session_duration", {"time_min": "2023-10-17"}),
                         send("jinsoo.kim" + AT, "Update on average session duration",
                              "I noticed average session duration was less than 41 - can you update me?")],
    "multi_domain/120": [(A + "get_average_session_duration", {"time_min": "2023-11-27"}),
                         task("Improve average session duration", "leila.azizi" + AT, "2023-12-08")],
    "multi_domain/201": [(A + "total_visits_count", {"time_min": "2023-09-18"}),
                         task("Improve total visits", "kofi.mensah" + AT, "2023-12-08")],
    "project_management/012": [task("Create wireframe for dashboard", "jinsoo.kim" + AT, "2023-12-04"),
                               task("Create wireframe for dashboard", "jinsoo.kim" + AT, "2023-12-04")],
    "project_management/054": [upd_t(i, "list_name", "Backlog")
                               for i in ("00000214", "00000267", "00000203")],
    "project_management/058": [upd_t(i, "list_name", "Backlog") for i in ("00000116", "00000199")],
    "project_management/072": [upd_t("00000103", "assigned_to_email", "olga.petrova" + AT)],
    "project_management/073": [upd_t("00000133", "assigned_to_email", "nia.johnson" + AT)],
}


def run(task_id, actions):
    e = env.Env()
    e.reset(task_id)
    pre = e.state()
    trace = [e.call(t, a) for t, a in actions]
    for t in trace:
        assert t["ok"], t
    post = e.state()
    json.dumps(post)
    t0 = time.time()
    v = verifier.verify(task_id, pre, post, trace, "done")
    assert time.time() - t0 < 0.5
    return v


def test_tasks():
    assert set(GOLD) == set(env._TASK_IDS)
    bad = []
    for tid, acts in GOLD.items():
        if run(tid, acts) != "PASS":
            bad.append(("gold", tid))
    for tid, acts in ALT_PASS.items():
        if run(tid, acts) != "PASS":
            bad.append(("alt", tid))
    for tid, acts in WRONG.items():
        if run(tid, acts) != "FAIL":
            bad.append(("wrong", tid))
    # gold + an unrelated extra side effect must fail
    for tid in GOLD:
        extra = GOLD[tid] + [send("raj.patel" + AT, "hello", "unrelated")]
        if run(tid, extra) != "FAIL":
            bad.append(("extra", tid))
    assert not bad, bad


def test_trace_analytics():
    """The analytics condition is taken from what the agent saw in the trace."""
    e = env.Env()
    e.reset("multi_domain/096")
    pre = e.state()
    post_send = json.loads(json.dumps(pre))
    post_send["emails"]["new"].append({
        "email_id": "00000500", "inbox/outbox": "outbox", "sender/recipient": "jinsoo.kim@atlas.com",
        "subject": "Update on average session duration",
        "sent_datetime": "2023-11-30 00:00:00",
        "body": "I noticed average session duration was less than 41 - can you update me?"})
    low = [{"tool": A + "get_average_session_duration", "args": {"time_min": "2023-10-17"}, "ok": True,
            "result": {"2023-10-17": 55.0, "2023-11-02": 30.5, "2023-11-29": 60.0}, "error": None}]
    high = [{"tool": A + "get_average_session_duration", "args": {"time_min": "2023-10-17", "time_max": "2023-11-30"},
             "ok": True, "result": {"2023-10-17": 55.0, "2023-11-02": 50.5}, "error": None}]
    assert verifier.verify("multi_domain/096", pre, post_send, low, None) == "PASS"
    assert verifier.verify("multi_domain/096", pre, pre, low, None) == "FAIL"
    assert verifier.verify("multi_domain/096", pre, post_send, high, None) == "FAIL"
    assert verifier.verify("multi_domain/096", pre, pre, high, None) == "PASS"
    # only qualifying day is the boundary day itself -> both readings of "since" accepted
    edge = [{"tool": A + "get_average_session_duration", "args": {"time_min": "2023-10-17"}, "ok": True,
             "result": {"2023-10-17": 20.0, "2023-11-02": 50.5}, "error": None}]
    assert verifier.verify("multi_domain/096", pre, post_send, edge, None) == "PASS"
    assert verifier.verify("multi_domain/096", pre, pre, edge, None) == "PASS"


def test_env_robustness():
    e = env.Env()
    e.reset("calendar/001")
    cases = [
        ("no_such_tool", {}), (C + "delete_event", {}), (C + "delete_event", {"event_id": "99999999"}),
        (C + "create_event", {"event_name": "x", "event_start": "2023-12-01 9:00", "duration": "30"}),
        (C + "create_event", {"event_name": "x", "event_start": "2023-12-01 09:00:00", "duration": 30}),
        (C + "update_event", {"event_id": "00000001", "field": "event_id", "new_value": "1"}),
        (E + "send_email", {"recipient": "a@b.com, c@d.com", "subject": "s", "body": "b"}),
        (CRM + "update_customer", {"customer_id": "00000001", "field": "status", "new_value": "Closed"}),
        (PM + "create_task", {"task_name": "t", "assigned_to_email": "x@y.com", "list_name": "Todo",
                              "due_date": "2023-12-01", "board": "Front end"}),
        (A + "total_visits_count", {"time_min": "yesterday"}), (C + "search_events", {"bogus": "1"}),
        (C + "search_events", "not a dict"), (A + "get_visitor_information_by_id", {"visitor_id": "zzz"}),
    ]
    for tool, args in cases:
        r = e.call(tool, args)
        assert r["ok"] is False and isinstance(r["error"], str), (tool, args, r)
        json.dumps(r)
    r = e.call(C + "search_events", {"query": "yuki", "time_min": "2023-12-04 00:00:00",
                                     "time_max": "2023-12-04 23:59:59"})
    assert r["ok"] and [x["event_id"] for x in r["result"]] == ["00000062"], r
    r = e.call(E + "get_email_information_by_id", {"email_id": "00000001", "field": "sender"})
    assert r["result"] == {"sender": "raj.patel@atlas.com"}, r
    r = e.call(CRM + "search_customers", {"assigned_to_email": "nadia", "product_interest": "training"})
    assert r["ok"] and len(r["result"]) == 5, r
    r = e.call(C + "create_event", {"event_name": "x", "event_start": "2023-12-01 09:00:00", "duration": "30"})
    assert r["ok"] and r["result"] == "00000300", r
    r = e.call(PM + "search_tasks", {})
    assert r["ok"] and len(r["result"]) == 200
    assert verifier.verify("nope", {}, {}, None, None) == "FAIL"
    assert verifier.verify("calendar/001", None, None, None, None) == "FAIL"


if __name__ == "__main__":
    test_env_robustness()
    test_trace_analytics()
    test_tasks()
    print("all tests passed")
