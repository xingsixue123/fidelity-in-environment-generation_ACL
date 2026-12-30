"""Self-tests for env.py and verifier.py.   Run:  python3 tests/test_suite.py   (or pytest)"""

import inspect
import json
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import env as E  # noqa: E402
import verifier as V  # noqa: E402

C = "calendar."
CRM = "customer_relationship_manager."
EM = "email."
PM = "project_management."


def ev(name, who, start, dur):
    return (C + "create_event", {"event_name": name, "participant_email": who, "event_start": start, "duration": dur})


def upd_c(i, v, f="status"):
    return (CRM + "update_customer", {"customer_id": i, "field": f, "new_value": v})


def upd_t(i, f, v):
    return (PM + "update_task", {"task_id": i, "field": f, "new_value": v})


def send(to, s, b):
    return (EM + "send_email", {"recipient": to, "subject": s, "body": b})


def fwd(i, to):
    return (EM + "forward_email", {"email_id": i, "recipient": to})


def rep(i, b):
    return (EM + "reply_email", {"email_id": i, "body": b})


def dele(i):
    return (C + "delete_event", {"event_id": i})


def task(name, who, due, lst="Backlog", board="Front end"):
    return (PM + "create_task", {"task_name": name, "assigned_to_email": who, "list_name": lst,
                                 "due_date": due, "board": board})


CATCH_BODY = "We haven't caught up in a while - can you send some availability over next week?"
DMITRI_BODY = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
               "When are you free?\n\nThanks,\n\nSam")

GOLDEN = {
    "calendar/001": [dele("00000256")],
    "calendar/016": [(C + "update_event", {"event_id": "00000185", "field": "event_name", "new_value": "feedback discussion"})],
    "calendar/021": [(C + "update_event", {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:00:00"})],
    "calendar/030": [dele("00000091")],
    "calendar/038": [dele("00000121")],
    "calendar/039": [dele("00000047")],
    "calendar/060": [],
    "calendar/064": [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")],
    "calendar/069": [ev("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")],
    "calendar/071": [dele("00000165"), dele("00000091")],
    "calendar/078": [],
    "calendar/093": [dele("00000082")],
    "customer_relationship_manager/004": [upd_c("00000107", "Won")],
    "customer_relationship_manager/008": [upd_c("00000027", "Won")],
    "customer_relationship_manager/009": [upd_c("00000007", "Lead")],
    "customer_relationship_manager/019": [(CRM + "delete_customer", {"customer_id": "00000052"})],
    "customer_relationship_manager/039": [upd_c("00000193", "sofia.santos@atlas.com", "assigned_to_email")],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [upd_c(i, "sofia.santos@atlas.com", "assigned_to_email")
                                          for i in ("00000034", "00000110", "00000177")],
    "customer_relationship_manager/052": [upd_c("00000027", "raj.patel@atlas.com", "assigned_to_email")],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [upd_c(i, "Lost") for i in ("00000088", "00000132", "00000058", "00000195")],
    "email/014": [(EM + "delete_email", {"email_id": "00000066"})],
    "email/017": [(EM + "delete_email", {"email_id": "00000070"}), (EM + "delete_email", {"email_id": "00000479"})],
    "email/028": [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", DMITRI_BODY)],
    "email/037": [rep("00000001", "Thanks for the update - I will get back to you tomorrow.")],
    "email/049": [fwd("00000308", "carlos.rodriguez@atlas.com")],
    "email/054": [fwd("00000349", "raj.patel@atlas.com")],
    "email/056": [fwd("00000415", "yuki.tanaka@atlas.com")],
    "email/068": [fwd("00000429", "anaya.patel@atlas.com")],
    "email/069": [fwd("00000206", "raj.patel@atlas.com")],
    "email/072": [fwd("00000412", "dmitri.ivanov@atlas.com"), fwd("00000412", "yuki.tanaka@atlas.com")],
    "email/082": [rep("00000211", "Got it, thank you!")],
    "email/086": [rep("00000188", "Got it, thank you!")],
    "multi_domain/020": [ev("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", "90")],
    "multi_domain/044": [ev("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", "30")],
    "multi_domain/051": [send("fatima.khan@atlas.com", "Catch up soon?", CATCH_BODY)],
    "multi_domain/056": [],
    "multi_domain/071": [send("kofi.mensah@atlas.com", "Overdue tasks", "You have a few overdue tasks - can you update me on them?")],
    "multi_domain/084": [ev("Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00", "30")],
    "multi_domain/089": [],
    "multi_domain/096": [send("jinsoo.kim@atlas.com", "Update on average session duration",
                              "I noticed average session duration was less than 41 - can you update me?")],
    "multi_domain/109": [ev("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", "30")],
    "multi_domain/120": [task("Improve average session duration", "nia.johnson@atlas.com", "2023-12-01")],
    "multi_domain/121": [task("Improve average session duration", "nia.johnson@atlas.com", "2023-12-01")],
    "multi_domain/201": [task("Improve total visits", "kofi.mensah@atlas.com", "2023-12-01"),
                         ev("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", "30")],
    "project_management/012": [task("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04")],
    "project_management/019": [task("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06")],
    "project_management/033": [upd_t("00000035", "list_name", "Completed")],
    "project_management/034": [upd_t(i, "list_name", "Completed") for i in ("00000249", "00000272", "00000296", "00000280")],
    "project_management/035": [upd_t("00000035", "list_name", "Completed")],
    "project_management/045": [],
    "project_management/048": [upd_t("00000137", "assigned_to_email", "yuki.tanaka@atlas.com")],
    "project_management/054": [upd_t("00000214", "list_name", "Backlog"), upd_t("00000267", "list_name", "Backlog")],
    "project_management/058": [],
    "project_management/072": [upd_t("00000162", "assigned_to_email", "olga.petrova@atlas.com")],
    "project_management/073": [upd_t("00000122", "assigned_to_email", "nia.johnson@atlas.com")],
    "project_management/078": [upd_t("00000066", "assigned_to_email", "kofi.mensah@atlas.com")],
}

# Other reasonable ways of doing the task that must PASS.
ALT_PASS = {
    "calendar/016": [(C + "update_event", {"event_id": "00000185", "field": "event_name", "new_value": "Feedback Discussion"})],
    "calendar/021": [dele("00000062"), ev("performance evaluation", "yuki.tanaka@atlas.com", "2023-12-04 16:00:00", 120)],
    "calendar/064": [ev("Catch-up", "Amir.Ali@atlas.com", "2023-12-01T13:00:00", 30)],
    "email/037": [send("raj.patel@atlas.com", "Re: Update on IT Systems Update Briefing",
                       "Thanks for the update - I will get back to you tomorrow.")],
    "email/054": [send("raj.patel@atlas.com", "Fwd: Task Update on Add animation to form submission button",
                       "FYI.\n\nSam,\\n\\nCompleted task 'Add animation to form submission button' ahead of schedule. Please review and let me know if any tweaks are needed.\\n\\nRegards,\\nLeila")],
    "email/069": [fwd("00000444", "raj.patel@atlas.com")],
    "email/086": [rep("00000291", "Got it, thank you!")],
    "multi_domain/051": [send("fatima.khan@atlas.com", "Catch up soon?", "Hi Fatima,\n\n" + CATCH_BODY + "\n\nBest,\nSam")],
    "multi_domain/120": [task("Improve average session duration", "nia.johnson@atlas.com", "2023-12-08", "backlog", "front end")],
    "multi_domain/201": [ev("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", "30"),
                         task("Improve total visits", "kofi.mensah@atlas.com", "2023-12-08")],
    "calendar/093": [(C + "search_events", {"query": "health"}), dele("00000082"),
                     ("analytics.create_plot", {"time_min": "2023-10-01", "time_max": "2023-10-02",
                                                "value_to_plot": "total_visits", "plot_type": "bar"})],
    "calendar/001": [ev("tmp", "a@b.com", "2023-12-20 10:00:00", 30), dele("00000256"), dele("00000300")],
}

# Wrong outcomes that must FAIL.
WRONG = {
    "calendar/001": [[dele("00000100")], [dele("00000256"), dele("00000100")]],
    "calendar/016": [[(C + "update_event", {"event_id": "00000213", "field": "event_name", "new_value": "feedback discussion"})]],
    "calendar/021": [[(C + "update_event", {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 15:30:00"})]],
    "calendar/030": [[dele("00000186")]],
    "calendar/060": [[ev("catch-up", "sofia.santos@atlas.com", "2023-12-01 13:00:00", "30")]],
    "calendar/064": [[ev("catch-up", "amir.ali@atlas.com", "2023-12-01 14:00:00", "30")],
                     [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "60")],
                     [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30"),
                      ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")]],
    "calendar/071": [[dele("00000165")], [dele("00000165"), dele("00000091"), dele("00000237")]],
    "calendar/078": [[dele("00000060")]],
    "calendar/093": [[dele("00000082"), dele("00000228")]],
    "customer_relationship_manager/004": [[upd_c("00000107", "Lost")]],
    "customer_relationship_manager/019": [[upd_c("00000052", "Lost")]],
    "customer_relationship_manager/042": [[upd_c("00000085", "lena.schmidt@atlas.com", "assigned_to_email")]],
    "customer_relationship_manager/047": [[upd_c(i, "sofia.santos@atlas.com", "assigned_to_email")
                                           for i in ("00000034", "00000110")]],
    "customer_relationship_manager/077": [[upd_c("00000147", "Lost")]],
    "customer_relationship_manager/078": [[upd_c(i, "Lost") for i in ("00000088", "00000132", "00000058")]],
    "email/014": [[(EM + "delete_email", {"email_id": "00000403"})]],
    "email/017": [[(EM + "delete_email", {"email_id": "00000479"})]],
    "email/028": [[send("dmitri.ivanov@atlas.com", "Update on Product Launch", DMITRI_BODY)],
                  [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", "Hey dmitri, when are you free?")]],
    "email/037": [[rep("00000255", "Thanks for the update - I will get back to you tomorrow.")]],
    "email/049": [[fwd("00000308", "carlos.rodriguez@atlas.com"), fwd("00000385", "carlos.rodriguez@atlas.com")]],
    "email/054": [[fwd("00000226", "raj.patel@atlas.com")]],
    "email/068": [[fwd("00000429", "akira.sato@atlas.com")]],
    "email/072": [[fwd("00000412", "dmitri.ivanov@atlas.com")]],
    "email/082": [[rep("00000211", "Thanks")]],
    "email/069": [[fwd("00000206", "raj.patel@atlas.com"), fwd("00000444", "raj.patel@atlas.com")]],
    "email/086": [[rep("00000188", "Got it, thank you!"), rep("00000291", "Got it, thank you!")]],
    "multi_domain/020": [[ev("Update on Supply Chain Enhancement Workshop", "aisha.chen@atlas.com", "2023-12-11 12:00:00", "90")]],
    "multi_domain/051": [[send("fatima.khan@atlas.com", "Catch up", CATCH_BODY)]],
    "multi_domain/056": [[send("yuki.tanaka@atlas.com", "Catch up soon?", CATCH_BODY)]],
    "multi_domain/071": [[send("kofi.mensah@atlas.com", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")]],
    "multi_domain/089": [[ev("Catch up on overdue tasks", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")]],
    "multi_domain/120": [[task("Improve average session duration", "leila.azizi@atlas.com", "2023-12-01")],
                         [task("Improve average session duration", "nia.johnson@atlas.com", "2023-12-01", "In Progress")]],
    "multi_domain/201": [[task("Improve total visits", "kofi.mensah@atlas.com", "2023-12-01")]],
    "project_management/012": [[task("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04", board="Design")]],
    "project_management/034": [[upd_t(i, "list_name", "Completed") for i in ("00000249", "00000272", "00000296")]],
    "project_management/054": [[upd_t(i, "list_name", "Backlog") for i in ("00000214", "00000267", "00000203")]],
    "project_management/058": [[upd_t("00000002", "list_name", "Backlog")]],
    "project_management/073": [[upd_t("00000133", "assigned_to_email", "nia.johnson@atlas.com")]],
}


def run(task_id, calls):
    env = E.Env()
    env.reset(task_id)
    pre = env.state()
    trace = []
    for tool, args in calls:
        r = env.call(tool, args)
        trace.append(r)
    post = env.state()
    return pre, post, trace


def check(task_id, calls, want, label):
    pre, post, trace = run(task_id, calls)
    bad = [t for t in trace if not t["ok"]]
    assert not bad, "%s %s: tool errors %s" % (task_id, label, bad)
    got = V.verify(task_id, pre, post, trace, "done")
    assert got == want, "%s %s: expected %s got %s" % (task_id, label, want, got)


def test_task_list_complete():
    spec = os.environ.get("EDRIFT_PRE_STATES", E.DEFAULT_PRE_STATES)
    with open(os.path.join(os.path.dirname(spec.rstrip("/")), "tasks.json")) as f:
        ids = [t["task_id"] for t in json.load(f)]
    assert sorted(ids) == sorted(E.TASK_IDS) == sorted(V.TASKS) == sorted(GOLDEN)


def test_golden_pass():
    for tid, calls in GOLDEN.items():
        check(tid, calls, "PASS", "golden")


def test_alternatives_pass():
    for tid, calls in ALT_PASS.items():
        check(tid, calls, "PASS", "alt")


def test_wrong_fail():
    for tid, variants in WRONG.items():
        for i, calls in enumerate(variants):
            check(tid, calls, "FAIL", "wrong#%d" % i)


def test_noop_and_collateral_fail():
    for tid, calls in GOLDEN.items():
        if calls:
            check(tid, [], "FAIL", "noop")
        extra = [(PM + "update_task", {"task_id": "00000299", "field": "due_date", "new_value": "2024-01-01"})]
        check(tid, calls + extra, "FAIL", "collateral")


def test_unsent_email_detected():
    calls = GOLDEN["multi_domain/051"] + [send("raj.patel@atlas.com", "oops", "oops")]
    pre, post, trace = run("multi_domain/051", calls)
    # erase the stray outbox copy
    post["emails"]["new"] = [r for r in post["emails"]["new"] if r["sender/recipient"] != "raj.patel@atlas.com"]
    assert V.verify("multi_domain/051", pre, post, trace, None) == "FAIL"
    assert V.verify("multi_domain/051", pre, post, trace[:1], None) == "PASS"


def test_analytics_from_trace():
    env = E.Env()
    env.reset("multi_domain/109")
    pre = env.state()
    days = ["2023-09-%02d" % d for d in range(10, 31)] + ["2023-10-%02d" % d for d in range(1, 32)] + \
           ["2023-11-%02d" % d for d in range(1, 30)]
    full = {"tool": "analytics.engaged_users_count", "args": {"time_min": "2023-09-10"}, "ok": True,
            "result": {d: 2 for d in days}, "error": None}
    # all days >= 1 engaged, full coverage -> condition false -> no change expected
    assert V.verify("multi_domain/109", pre, pre, [full], None) == "PASS"
    meeting = env.call(*ev("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", "30"))
    post = env.state()
    assert V.verify("multi_domain/109", pre, post, [full, meeting], None) == "FAIL"
    zero = dict(full, result=dict(full["result"], **{"2023-10-05": 0}))
    assert V.verify("multi_domain/109", pre, post, [zero, meeting], None) == "PASS"
    assert V.verify("multi_domain/109", pre, pre, [zero], None) == "FAIL"
    # partial coverage, nothing satisfying observed -> fall back to the env's own data (condition true)
    part = dict(full, args={"time_min": "2023-09-10", "time_max": "2023-09-20"},
                result={d: 2 for d in days[:11]})
    assert V.verify("multi_domain/109", pre, post, [part, meeting], None) == "PASS"


def test_synth_in_sync():
    assert inspect.getsource(E.synth_analytics_rows) == inspect.getsource(V.synth_analytics_rows)
    assert E.synth_analytics_rows(1000) == V.synth_analytics_rows(1000)


def test_verifier_robust_and_fast():
    env = E.Env()
    env.reset("email/014")
    pre = env.state()
    for args in [("nope", pre, pre, [], None), ("email/014", None, None, None, None),
                 ("email/014", {}, {}, "x", 5), ("email/014", pre, {"emails": 3}, [1, None], None),
                 ("multi_domain/096", pre, pre, [{"tool": "analytics.get_average_session_duration", "ok": True,
                                                  "args": "bad", "result": {"x": "y"}}], None)]:
        assert V.verify(*args) in ("PASS", "FAIL")
    t0 = time.time()
    for tid in V.TASKS:
        V.verify(tid, pre, pre, [], None)
    assert (time.time() - t0) / len(V.TASKS) < 0.2


def test_env_never_crashes():
    rng = random.Random(7)
    env = E.Env()
    env.reset("calendar/001")
    vals = [None, "", "x", "00000001", "2023-12-01", "2023-12-01 10:00:00", 5, 1.5, True, [], {}, "a@b.com",
            "Won", "Backlog", "Front end", "nan", "-3", "inf", "\n", "status", "event_start", "duration"]
    names = sorted({a for v in E.TOOL_ARGS.values() for a in v}) + ["bogus"]
    for _ in range(3000):
        tool = rng.choice(list(E.TOOL_ARGS) + ["bad.tool"])
        args = {rng.choice(names): rng.choice(vals) for _ in range(rng.randint(0, 4))}
        r = env.call(tool, args)
        json.dumps(r)
        assert set(r) == {"tool", "args", "ok", "result", "error"}
        assert (r["ok"] and r["error"] is None) or (not r["ok"] and isinstance(r["error"], str))
        assert "internal error" not in (r["error"] or ""), r
    assert env.call("x", "notadict")["ok"] is False
    json.dumps(env.state())


def test_env_basics():
    env = E.Env()
    env.reset("email/069")
    r = env.call("email.search_emails", {"query": "olga"})
    assert r["ok"] and r["result"][0]["email_id"] == "00000206" and len(r["result"]) == 5
    r = env.call("calendar.search_events", {"query": "yuki", "time_min": "2023-12-04 00:00:00",
                                            "time_max": "2023-12-04 23:59:59"})
    assert [x["event_id"] for x in r["result"]] == ["00000062"]
    assert env.call("company_directory.find_email_address", {"name": "raj"})["result"] == ["raj.patel@atlas.com"]
    assert env.call("calendar.delete_event", {"event_id": "99999999"})["ok"] is False
    assert env.call("project_management.update_task", {"task_id": "00000001", "field": "assigned_to_email",
                                                       "new_value": "nobody@atlas.com"})["ok"] is False
    r = env.call("email.reply_email", {"email_id": "00000001", "body": "hi"})
    st = env.state()
    new = st["emails"]["new"][-1]
    assert new["sender/recipient"] == "raj.patel@atlas.com" and new["subject"].startswith("Re: ")
    assert new["sent_datetime"] == "2023-11-30 00:00:00"
    assert set(st) == set(json.load(open(os.path.join(E.DEFAULT_PRE_STATES, "state_000.json"))))



def _days(since, until="2023-11-29"):
    from datetime import date, timedelta
    d, e = date.fromisoformat(since), date.fromisoformat(until)
    out = []
    while d <= e:
        out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def test_analytics_else_branches():
    # 201 else-branch: total visits never > 3 since 09-18 (as observed in the trace)
    obs = {"tool": "analytics.total_visits_count", "args": {"time_min": "2023-09-18", "time_max": "2023-11-30"},
           "ok": True, "result": {d: 3 for d in _days("2023-09-18")}, "error": None}
    leads = ["00000010", "00000013", "00000021", "00000025", "00000051", "00000116"]
    calls = [send("kofi.mensah@atlas.com", "New leads for you", "total visits looks good, so there are new leads for you")]
    calls += [upd_c(i, "kofi.mensah@atlas.com", "assigned_to_email") for i in leads]
    pre, post, trace = run("multi_domain/201", calls)
    assert V.verify("multi_domain/201", pre, post, [obs] + trace, None) == "PASS"
    pre2, post2, trace2 = run("multi_domain/201", calls[:-1])
    assert V.verify("multi_domain/201", pre2, post2, [obs] + trace2, None) == "FAIL"
    pre3, post3, trace3 = run("multi_domain/201", GOLDEN["multi_domain/201"])
    assert V.verify("multi_domain/201", pre3, post3, [obs] + trace3, None) == "FAIL"
    # 096: average never < 41 since 10-17 -> nothing to do
    obs = {"tool": "analytics.get_average_session_duration", "args": {"time_min": "2023-10-17"},
           "ok": True, "result": {d: 45.5 for d in _days("2023-10-17")}, "error": None}
    pre, post, trace = run("multi_domain/096", [])
    assert V.verify("multi_domain/096", pre, post, [obs], None) == "PASS"
    pre, post, trace = run("multi_domain/096", GOLDEN["multi_domain/096"])
    assert V.verify("multi_domain/096", pre, post, [obs] + trace, None) == "FAIL"
    # 121 with real rows embedded in the pre-state: no day > 41 -> no change expected
    pre, post, trace = run("multi_domain/121", [])
    pre = json.loads(json.dumps(pre))
    pre["analytics_data"]["rows"] = [{"date_of_visit": d, "visitor_id": str(i), "page_views": "1",
                                      "session_duration_seconds": "30.0", "traffic_source": "direct",
                                      "user_engaged": "True"} for i, d in enumerate(_days("2023-09-01"))]
    assert V.verify("multi_domain/121", pre, pre, [], None) == "PASS"


def test_foreign_state_representation():
    # deletions as null seed entries, creations placed in seed -- still graded correctly
    pre, post, trace = run("calendar/071", [])
    post = json.loads(json.dumps(pre))
    post["calendar_events"]["seed"]["00000165"] = None
    del post["calendar_events"]["seed"]["00000091"]
    assert V.verify("calendar/071", pre, post, [], None) == "PASS"
    pre, post, trace = run("project_management/012", [])
    post = json.loads(json.dumps(pre))
    post["project_tasks"]["seed"]["00000300"] = {"task_id": "00000300", "task_name": "create wireframe for dashboard",
                                                "assigned_to_email": "JINSOO.KIM@atlas.com", "list_name": "backlog",
                                                "due_date": "2023-12-04", "board": "Front-end"}
    assert V.verify("project_management/012", pre, post, [], None) == "PASS"
    # reply stored without "Re:" prefix and with literal \n escapes
    pre, post, trace = run("email/082", [])
    post = json.loads(json.dumps(pre))
    post["emails"]["new"].append({"email_id": "00000500", "inbox/outbox": "outbox",
                                  "sender/recipient": "chenwei.zhang@atlas.com",
                                  "subject": "Task Update on Fix alignment issue in homepage",
                                  "sent_datetime": "2023-11-30 00:00:00", "body": "Got it, thank you!"})
    assert V.verify("email/082", pre, post, [], None) == "PASS"


def test_pre_state_perturbation():
    # move the first 12-13 meeting: the expected deletion follows the data, not a hard-coded id
    env = E.Env()
    env.reset("calendar/001")
    env._state["calendar_events"]["seed"]["00000100"]["event_start"] = "2023-12-13 08:00:00"
    pre = env.state()
    env.call(*dele("00000256"))
    assert V.verify("calendar/001", pre, env.state(), [], None) == "FAIL"
    env2 = E.Env()
    env2.reset("calendar/001")
    env2._state = json.loads(json.dumps(pre))
    env2.call(*dele("00000100"))
    assert V.verify("calendar/001", pre, env2.state(), [], None) == "PASS"


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("ok   ", name)
            except AssertionError as e:
                fails += 1
                print("FAIL ", name, e)
    sys.exit(1 if fails else 0)
