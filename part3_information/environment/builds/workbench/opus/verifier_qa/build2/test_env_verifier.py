"""Self-tests: python3 test_env_verifier.py  (exit code 0 = all good)."""
import json
import sys
import time

from env import Env, TOOL_ARGS
from verifier import verify, SPEC

FREE = "2023-12-01 13:00:00"
B028 = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
        "When are you free?\n\nThanks,\n\nSam")


def C(tool, **args):
    return (tool, args)


def upd_cust(cid, field, value):
    return C("customer_relationship_manager.update_customer", customer_id=cid, field=field, new_value=value)


def upd_task(tid, field, value):
    return C("project_management.update_task", task_id=tid, field=field, new_value=value)


def ev(name, email, start, dur="30"):
    return C("calendar.create_event", event_name=name, participant_email=email, event_start=start, duration=dur)


def tk(name, email, due, board="Front end", lst="Backlog"):
    return C("project_management.create_task", task_name=name, assigned_to_email=email, list_name=lst,
             due_date=due, board=board)


def send(r, s, b):
    return C("email.send_email", recipient=r, subject=s, body=b)


GT = {
    "calendar/001": [C("calendar.delete_event", event_id="00000256")],
    "calendar/016": [C("calendar.update_event", event_id="00000185", field="event_name", new_value="feedback discussion")],
    "calendar/021": [C("calendar.update_event", event_id="00000062", field="event_start", new_value="2023-12-04 16:00:00")],
    "calendar/030": [C("calendar.delete_event", event_id="00000091")],
    "calendar/038": [C("calendar.delete_event", event_id="00000121")],
    "calendar/039": [C("calendar.delete_event", event_id="00000047")],
    "calendar/060": [],
    "calendar/064": [ev("catch-up", "amir.ali@atlas.com", FREE)],
    "calendar/069": [ev("catch-up", "carlos.rodriguez@atlas.com", FREE)],
    "calendar/071": [C("calendar.delete_event", event_id="00000165"), C("calendar.delete_event", event_id="00000091")],
    "calendar/078": [],
    "calendar/093": [C("calendar.delete_event", event_id="00000082")],
    "customer_relationship_manager/004": [upd_cust("00000107", "status", "Won")],
    "customer_relationship_manager/008": [upd_cust("00000027", "status", "Won")],
    "customer_relationship_manager/009": [upd_cust("00000007", "status", "Lead")],
    "customer_relationship_manager/019": [C("customer_relationship_manager.delete_customer", customer_id="00000052")],
    "customer_relationship_manager/039": [upd_cust("00000193", "assigned_to_email", "sofia.santos@atlas.com")],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [upd_cust(i, "assigned_to_email", "sofia.santos@atlas.com")
                                          for i in ("00000034", "00000110", "00000177")],
    "customer_relationship_manager/052": [upd_cust("00000027", "assigned_to_email", "raj.patel@atlas.com")],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [upd_cust(i, "status", "Lost")
                                          for i in ("00000088", "00000132", "00000195", "00000058")],
    "email/014": [C("email.delete_email", email_id="00000066")],
    "email/017": [C("email.delete_email", email_id="00000070"), C("email.delete_email", email_id="00000479")],
    "email/028": [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", B028)],
    "email/037": [C("email.reply_email", email_id="00000001", body="Thanks for the update - I will get back to you tomorrow.")],
    "email/049": [C("email.forward_email", email_id="00000308", recipient="carlos.rodriguez@atlas.com")],
    "email/054": [C("email.forward_email", email_id="00000349", recipient="raj.patel@atlas.com")],
    "email/056": [C("email.forward_email", email_id="00000415", recipient="yuki.tanaka@atlas.com")],
    "email/068": [C("email.forward_email", email_id="00000429", recipient="anaya.patel@atlas.com")],
    "email/069": [C("email.forward_email", email_id="00000206", recipient="raj.patel@atlas.com")],
    "email/072": [C("email.forward_email", email_id="00000412", recipient="dmitri.ivanov@atlas.com"),
                  C("email.forward_email", email_id="00000412", recipient="yuki.tanaka@atlas.com")],
    "email/082": [C("email.reply_email", email_id="00000211", body="Got it, thank you!")],
    "email/086": [C("email.reply_email", email_id="00000188", body="Got it, thank you!")],
    "multi_domain/020": [ev("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", "90")],
    "multi_domain/044": [ev("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00")],
    "multi_domain/051": [send("fatima.khan@atlas.com", "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")],
    "multi_domain/056": [],
    "multi_domain/071": [send("kofi.mensah@atlas.com", "Overdue tasks", "You have a few overdue tasks - can you update me on them?")],
    "multi_domain/084": [ev("Catch up on overdue tasks", "olga.petrova@atlas.com", FREE)],
    "multi_domain/089": [],
    "multi_domain/096": [send("jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")],
    "multi_domain/109": [ev("Discuss engaged users", "nadia.moreau@atlas.com", FREE)],
    "multi_domain/120": [tk("Improve average session duration", "nia.johnson@atlas.com", "2023-12-08")],
    "multi_domain/121": [tk("Improve average session duration", "nia.johnson@atlas.com", "2023-12-01")],
    "multi_domain/201": [tk("Improve total visits", "kofi.mensah@atlas.com", "2023-12-08"),
                         ev("Discuss total visits", "kofi.mensah@atlas.com", FREE)],
    "project_management/012": [tk("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04")],
    "project_management/019": [tk("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06")],
    "project_management/033": [upd_task("00000035", "list_name", "Completed")],
    "project_management/034": [upd_task(i, "list_name", "Completed") for i in ("00000249", "00000272", "00000296", "00000280")],
    "project_management/035": [upd_task("00000035", "list_name", "Completed")],
    "project_management/045": [],
    "project_management/048": [upd_task("00000137", "assigned_to_email", "yuki.tanaka@atlas.com")],
    "project_management/054": [upd_task(i, "list_name", "Backlog") for i in ("00000214", "00000267")],
    "project_management/058": [],
    "project_management/072": [upd_task("00000162", "assigned_to_email", "olga.petrova@atlas.com")],
    "project_management/073": [upd_task("00000122", "assigned_to_email", "nia.johnson@atlas.com")],
    "project_management/078": [upd_task("00000066", "assigned_to_email", "kofi.mensah@atlas.com")],
}

FAILS = []


def run(task_id, calls, reads=True):
    env = Env()
    env.reset(task_id)
    pre = env.state()
    trace = []
    if reads:  # free reads before acting
        trace.append(env.call("calendar.search_events", {"query": "", "time_min": "2023-12-01 00:00:00"}))
        trace.append(env.call("email.search_emails", {"query": "update"}))
    for tool, args in calls:
        trace.append(env.call(tool, args))
    return pre, env.state(), trace


def check(name, task_id, calls, want, reads=True, answer="done"):
    pre, post, trace = run(task_id, calls, reads)
    t0 = time.perf_counter()
    got = verify(task_id, pre, post, trace, answer)
    dt = time.perf_counter() - t0
    if dt > 0.3:
        FAILS.append(f"SLOW {name} {task_id}: {dt:.3f}s")
    if got != want:
        bad = [t for t in trace if not t["ok"]]
        FAILS.append(f"{name} {task_id}: want {want} got {got}; failed calls: {bad}")


def main():
    with open("<data>/tasks.json") as f:
        tasks = [t["task_id"] for t in json.load(f)]
    with open("<data>/tools.json") as f:
        tools = [t["name"] for t in json.load(f)]
    assert set(tasks) == set(SPEC) == set(GT), "spec/task mismatch"
    assert set(tools) == set(TOOL_ARGS), "tool mismatch"

    for t in tasks:
        # ground truth passes, with or without reads, with no answer
        check("gt", t, GT[t], "PASS")
        check("gt-noreads-noanswer", t, GT[t], "PASS", reads=False, answer=None)
        # doing nothing passes only for no-change tasks
        check("noop", t, [], "PASS" if not GT[t] else "FAIL")
        # extra confirmation email always fails
        check("extra-email", t, GT[t] + [send("sam@atlas.com", "done", "done")], "FAIL")
        # unrequested plot fails
        check("plot", t, GT[t] + [C("analytics.create_plot", time_min="2023-10-01", time_max="2023-10-02",
                                    value_to_plot="total_visits", plot_type="bar")], "FAIL")
        # duplicated action fails (where the action creates or changes something)
        creates = [c for c in GT[t] if c[0] in ("calendar.create_event", "project_management.create_task",
                                                 "email.send_email", "email.reply_email", "email.forward_email")]
        if creates:
            check("dup", t, GT[t] + creates[:1], "FAIL")
        # extra unrelated change fails
        check("extra-update", t, GT[t] + [upd_task("00000000", "list_name", "Backlog")], "FAIL")
        # a sent email that is deleted afterwards fails (even when nothing else changed)
        check("sent-deleted", t, GT[t] + [send("x@atlas.com", "s", "b"), C("email.delete_email", email_id="00000500")], "FAIL")
        # extra event created then deleted: fine
        check("temp-event", t, GT[t] + [ev("tmp", "a@atlas.com", "2023-12-25 10:00:00"),
                                        C("calendar.delete_event", event_id="00000300" if not any(
                                            c[0] == "calendar.create_event" for c in GT[t]) else "00000301")], "PASS")

    # ---- task-specific alternatives that must PASS
    P = [
        ("cal016-case", "calendar/016", [C("calendar.update_event", event_id="00000185", field="event_name", new_value="Feedback Discussion")]),
        ("cal016-intermediate", "calendar/016", [C("calendar.update_event", event_id="00000185", field="event_name", new_value="x"),
                                                 C("calendar.update_event", event_id="00000185", field="event_name", new_value="feedback discussion ")]),
        ("cal064-int-duration", "calendar/064", [ev("catch-up", "Amir.Ali@atlas.com", FREE, 30)]),
        ("pm012-case", "project_management/012", [tk("create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04")]),
        ("md120-dec1", "multi_domain/120", [tk("Improve average session duration", "nia.johnson@atlas.com", "2023-12-01")]),
        ("md201-dec1", "multi_domain/201", [ev("Discuss total visits", "kofi.mensah@atlas.com", FREE),
                                            tk("Improve total visits", "kofi.mensah@atlas.com", "2023-12-01")]),
        ("e037-send-re", "email/037", [send("raj.patel@atlas.com", "Re: Update on IT Systems Update Briefing",
                                            "Thanks for the update - I will get back to you tomorrow.")]),
        ("e037-send-noprefix", "email/037", [send("raj.patel@atlas.com", "Update on IT Systems Update Briefing",
                                                  "Thanks for the update - I will get back to you tomorrow.")]),
        ("e082-send-RE-RE", "email/082", [send("chenwei.zhang@atlas.com", "RE: re: Task Update on Fix alignment issue in homepage",
                                               "Got it, thank you!  ")]),
        ("e054-send-fwd-cover", "email/054", None),  # built below
        ("e072-fw-of-fw", "email/072", [C("email.forward_email", email_id="00000412", recipient="dmitri.ivanov@atlas.com"),
                                        C("email.forward_email", email_id="00000500", recipient="yuki.tanaka@atlas.com")]),
        ("cal071-other-order", "calendar/071", [C("calendar.delete_event", event_id="00000091"), C("calendar.delete_event", event_id="00000165")]),
        ("crm-bad-spelling-then-good", "customer_relationship_manager/004", [upd_cust("00000107", "status", "won"), upd_cust("00000107", "status", "Won")]),
        ("pm-frontend-retry", "project_management/019", [tk("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06", board="front-end"),
                                                         tk("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06")]),
        ("task-created-deleted", "project_management/012", [tk("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04"),
                                                            tk("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04"),
                                                            C("project_management.delete_task", task_id="00000301")]),
    ]
    env = Env()
    env.reset("email/054")
    orig = env.call("email.get_email_information_by_id", {"email_id": "00000349", "field": "body"})["result"]["body"]
    P[9] = ("e054-send-fwd-cover", "email/054", [send("raj.patel@atlas.com", "Fwd: Task Update on Add animation to form submission button",
                                                      "Hi Raj, see below.\n\n" + orig)])
    for name, t, calls in P:
        check(name, t, calls, "PASS")

    # ---- task-specific wrong outcomes that must FAIL
    Fz = [
        ("cal001-wrong", "calendar/001", [C("calendar.delete_event", event_id="00000100")]),
        ("cal021-iso", "calendar/021", [C("calendar.update_event", event_id="00000062", field="event_start", new_value="2023-12-04T16:00:00")]),
        ("cal021-wrong", "calendar/021", [C("calendar.update_event", event_id="00000062", field="event_start", new_value="2023-12-04 16:30:00")]),
        ("cal021-del-recreate", "calendar/021", [C("calendar.delete_event", event_id="00000062"),
                                                 ev("performance evaluation", "yuki.tanaka@atlas.com", "2023-12-04 16:00:00", "120")]),
        ("cal021-del-recreate-maxid", "calendar/021", None),
        ("cal064-name-case", "calendar/064", [ev("Catch-up", "amir.ali@atlas.com", FREE)]),
        ("cal064-quoted-name", "calendar/064", [ev("'catch-up'", "amir.ali@atlas.com", FREE)]),
        ("cal064-wrong-slot", "calendar/064", [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 14:00:00")]),
        ("cal064-int-duration", "calendar/064", [ev("catch-up", "amir.ali@atlas.com", FREE, "60")]),
        ("cal060-booked", "calendar/060", [ev("catch-up", "sofia.santos@atlas.com", FREE)]),
        ("cal071-partial", "calendar/071", [C("calendar.delete_event", event_id="00000165")]),
        ("cal071-plus-noon", "calendar/071", [C("calendar.delete_event", event_id="00000165"), C("calendar.delete_event", event_id="00000091"),
                                              C("calendar.delete_event", event_id="00000237")]),
        ("cal093-past-too", "calendar/093", [C("calendar.delete_event", event_id="00000082"), C("calendar.delete_event", event_id="00000228")]),
        ("crm042-nonlead", "customer_relationship_manager/042", [upd_cust("00000000", "assigned_to_email", "lena.schmidt@atlas.com")]),
        ("crm047-partial", "customer_relationship_manager/047", [upd_cust("00000034", "assigned_to_email", "sofia.santos@atlas.com")]),
        ("crm047-plus-nonlead", "customer_relationship_manager/047", [upd_cust(i, "assigned_to_email", "sofia.santos@atlas.com")
                                                                      for i in ("00000034", "00000110", "00000177", "00000016")]),
        ("crm078-missing-one", "customer_relationship_manager/078", [upd_cust(i, "status", "Lost") for i in ("00000088", "00000132", "00000058")]),
        ("crm004-restored-diff", "customer_relationship_manager/004", [upd_cust("00000107", "status", "Won"),
                                                                       upd_cust("00000107", "notes", "x"),
                                                                       upd_cust("00000107", "notes", "2023-11-26: Saw the demo. 2023-11-29: Had a call. 2023-10-27: Had a call.")]),
        ("crm019-wrong", "customer_relationship_manager/019", [C("customer_relationship_manager.delete_customer", customer_id="00000051")]),
        ("e014-extra", "email/014", [C("email.delete_email", email_id="00000066"), C("email.delete_email", email_id="00000308")]),
        ("e017-partial", "email/017", [C("email.delete_email", email_id="00000479")]),
        ("e028-literal-backslash-n", "email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", B028.replace("\n", "\\n"))]),
        ("e028-single-breaks", "email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", B028.replace("\n\n", "\n"))]),
        ("e028-signature", "email/028", [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", B028 + "\n\nSent from my phone")]),
        ("e028-subject-case", "email/028", [send("dmitri.ivanov@atlas.com", "update on product launch analysis", B028)]),
        ("e037-wrong-body", "email/037", [C("email.reply_email", email_id="00000001", body="Thanks for the update - I will get back to you tomorrow")]),
        ("e037-greeting", "email/037", [C("email.reply_email", email_id="00000001", body="Hi Raj,\n\nThanks for the update - I will get back to you tomorrow.")]),
        ("e037-wrong-email", "email/037", [C("email.reply_email", email_id="00000255", body="Thanks for the update - I will get back to you tomorrow.")]),
        ("e049-none", "email/049", []),
        ("e054-wrong-email", "email/054", [C("email.forward_email", email_id="00000226", recipient="raj.patel@atlas.com")]),
        ("e054-summary", "email/054", [send("raj.patel@atlas.com", "FW: Task Update on Add animation to form submission button", "Leila completed the task.")]),
        ("e054-wrong-subject", "email/054", None),
        ("e069-earlier", "email/069", [C("email.forward_email", email_id="00000444", recipient="raj.patel@atlas.com")]),
        ("e086-earlier", "email/086", [C("email.reply_email", email_id="00000291", body="Got it, thank you!")]),
        ("e072-one-row-two-rcpts", "email/072", [send("dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com", "FW: Update on IT Systems Update Briefing", "x")]),
        ("e072-only-one", "email/072", [C("email.forward_email", email_id="00000412", recipient="dmitri.ivanov@atlas.com")]),
        ("e072-dup-deleted", "email/072", [C("email.forward_email", email_id="00000412", recipient="dmitri.ivanov@atlas.com"),
                                           C("email.forward_email", email_id="00000412", recipient="dmitri.ivanov@atlas.com"),
                                           C("email.delete_email", email_id="00000501"),
                                           C("email.forward_email", email_id="00000412", recipient="yuki.tanaka@atlas.com")]),
        ("md044-wrong-time", "multi_domain/044", [ev("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 03:30:00")]),
        ("md051-none", "multi_domain/051", []),
        ("md056-sent", "multi_domain/056", [send("yuki.tanaka@atlas.com", "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")]),
        ("md071-wrong-branch", "multi_domain/071", [send("kofi.mensah@atlas.com", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")]),
        ("md089-booked", "multi_domain/089", [ev("Catch up on overdue tasks", "carlos.rodriguez@atlas.com", FREE)]),
        ("md109-none", "multi_domain/109", []),
        ("md120-wrong-person", "multi_domain/120", [tk("Improve average session duration", "leila.azizi@atlas.com", "2023-12-08")]),
        ("md120-wrong-board", "multi_domain/120", [tk("Improve average session duration", "nia.johnson@atlas.com", "2023-12-08", board="Design")]),
        ("md120-wrong-due", "multi_domain/120", [tk("Improve average session duration", "nia.johnson@atlas.com", "2023-12-07")]),
        ("md201-only-task", "multi_domain/201", [tk("Improve total visits", "kofi.mensah@atlas.com", "2023-12-08")]),
        ("md201-else-branch", "multi_domain/201", [send("kofi.mensah@atlas.com", "New leads for you", "total visits looks good, so there are new leads for you")]),
        ("pm034-plus-inprogress", "project_management/034", [upd_task(i, "list_name", "Completed") for i in ("00000249", "00000272", "00000296", "00000280", "00000235")]),
        ("pm054-inreview", "project_management/054", [upd_task(i, "list_name", "Backlog") for i in ("00000214", "00000267", "00000203")]),
        ("pm058-inreview", "project_management/058", [upd_task("00000116", "list_name", "Backlog")]),
        ("pm072-completed", "project_management/072", [upd_task("00000103", "assigned_to_email", "olga.petrova@atlas.com")]),
        ("pm012-wrong-due", "project_management/012", [tk("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-05")]),
        ("pm012-del-recreate-other", "project_management/012", [tk("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04"),
                                                                C("project_management.delete_task", task_id="00000299"),
                                                                tk("Improve UX of onboarding process", "luis.ortiz@atlas.com", "2023-11-27", board="Design")]),
    ]
    # delete-and-recreate of the max-id seed row gets the same id back
    Fz[4] = ("cal021-del-recreate-maxid", "customer_relationship_manager/004", [
        C("customer_relationship_manager.update_customer", customer_id="00000107", field="status", new_value="Won"),
        C("customer_relationship_manager.delete_customer", customer_id="00000199"),
        C("customer_relationship_manager.add_customer", customer_name="Kerry Brown", assigned_to_email="lena.schmidt@atlas.com",
          status="Won", customer_email="kerry.brown@futurecorelogics", customer_phone="623-308-3545", last_contact_date="2023-11-04",
          product_interest="Software", notes="2023-11-04: Had a call. 2023-10-20: Met in person. 2023-11-04: On holiday. ",
          follow_up_by="2023-11-21")])
    Fz[31] = ("e054-wrong-subject", "email/054", [send("raj.patel@atlas.com", "FW: Add animation", "Hi\n" + orig)])
    for name, t, calls in Fz:
        check(name, t, calls, "FAIL")

    # make sure the max-id recreate really reproduced the seed row and id
    env = Env()
    env.reset("customer_relationship_manager/004")
    seed_row = env.state()["crm_data"]["seed"]["00000199"]
    for tool, args in Fz[4][2][1:]:
        env.call(tool, args)
    st = env.state()
    assert st["crm_data"]["seed"].get("00000199") == seed_row, (st["crm_data"]["seed"].get("00000199"), seed_row)

    # robustness: verifier never raises, env never crashes
    for bad in [None, {}, {"emails": 1}, [], "x"]:
        assert verify("calendar/001", bad, bad, bad, None) == "FAIL"
    assert verify("no/such", {}, {}, [], None) == "FAIL"
    e = Env()
    e.reset("calendar/001")
    for tool in list(TOOL_ARGS) + ["nope", None, 3]:
        for args in [{}, None, {"x": 1}, {"event_id": None}, [], {"query": 5}, {"email_id": "zz"},
                     {"time_min": "garbage"}, {"duration": True}]:
            r = e.call(tool, args)
            json.dumps(r)
            assert set(r) == {"tool", "args", "ok", "result", "error"}

    if FAILS:
        print("\n".join(FAILS))
        print(f"{len(FAILS)} problems")
    else:
        print("all tests passed")




def direct_tests():
    """Hand-built post states (as a lenient environment might store them)."""
    import copy
    import verifier as V
    env = Env()
    env.reset("calendar/064")
    pre = env.state()
    bad = []

    def with_new(table, rows, base=None):
        post = copy.deepcopy(base or pre)
        post[table]["new"] = rows
        return post

    def evrow(start=FREE, dur="30", name="catch-up", email="amir.ali@atlas.com"):
        return {"duration": dur, "event_name": name, "event_start": start, "participant_email": email}

    cases = [
        ("064 ok", "calendar/064", with_new("calendar_events", [evrow()]), [], "PASS"),
        ("064 int duration stored", "calendar/064", with_new("calendar_events", [evrow(dur=30)]), [], "PASS"),
        ("064 30.0", "calendar/064", with_new("calendar_events", [evrow(dur="30.0")]), [], "FAIL"),
        ("064 float", "calendar/064", with_new("calendar_events", [evrow(dur=30.0)]), [], "FAIL"),
        ("064 half an hour", "calendar/064", with_new("calendar_events", [evrow(dur="half an hour")]), [], "FAIL"),
        ("064 iso", "calendar/064", with_new("calendar_events", [evrow(start="2023-12-01T13:00:00")]), [], "FAIL"),
        ("064 no seconds", "calendar/064", with_new("calendar_events", [evrow(start="2023-12-01 13:00")]), [], "FAIL"),
        ("064 upper email", "calendar/064", with_new("calendar_events", [evrow(email="AMIR.ALI@atlas.com")]), None, "PASS"),
        ("064 two rows", "calendar/064", with_new("calendar_events", [evrow(), evrow()]), [], "FAIL"),
    ]
    fw = {"body": pre["emails"]["seed"]["00000412"]["body"], "inbox/outbox": "outbox",
          "sent_datetime": {"$type": "Timestamp", "value": "2023-11-30 00:00:00"},
          "subject": "FW: Update on IT Systems Update Briefing"}
    cases += [
        ("072 one row both", "email/072", with_new("emails", [dict(fw, **{"sender/recipient": "dmitri.ivanov@atlas.com, yuki.tanaka@atlas.com"})]), [], "FAIL"),
        ("072 two rows", "email/072", with_new("emails", [dict(fw, **{"sender/recipient": "dmitri.ivanov@atlas.com"}),
                                                          dict(fw, **{"sender/recipient": "yuki.tanaka@atlas.com", "subject": "FW: FW: Update on IT Systems Update Briefing"})]), [], "PASS"),
        ("072 inbox flag", "email/072", with_new("emails", [dict(fw, **{"sender/recipient": "dmitri.ivanov@atlas.com", "inbox/outbox": "inbox"}),
                                                            dict(fw, **{"sender/recipient": "yuki.tanaka@atlas.com"})]), [], "FAIL"),
        ("072 cover reproduces other", "email/072", with_new("emails", [
            dict(fw, **{"sender/recipient": "dmitri.ivanov@atlas.com",
                        "body": pre["emails"]["seed"]["00000001"]["body"].replace("\\n", "\n") + "\n\n" + fw["body"]}),
            dict(fw, **{"sender/recipient": "yuki.tanaka@atlas.com"})]), [], "FAIL"),
        ("072 cover note ok", "email/072", with_new("emails", [
            dict(fw, **{"sender/recipient": "dmitri.ivanov@atlas.com",
                        "body": "Hi Dmitri,\n\nForwarding Akira's note on the IT Systems Update Briefing below.\n\n---------- Forwarded message ----------\nFrom: akira.sato@atlas.com\n\n" + fw["body"]}),
            dict(fw, **{"sender/recipient": "yuki.tanaka@atlas.com", "subject": "Fwd: Update on IT Systems Update Briefing"})]), [], "PASS"),
        ("072 retyped body", "email/072", with_new("emails", [
            dict(fw, **{"sender/recipient": "dmitri.ivanov@atlas.com", "body": fw["body"].replace("\\n", "\n")}),
            dict(fw, **{"sender/recipient": "yuki.tanaka@atlas.com"})]), [], "FAIL"),
    ]
    # sends in the trace exceed outbox rows -> a sent email was deleted
    ok_send = {"tool": "email.forward_email", "args": {}, "ok": True, "result": "Email forwarded successfully.", "error": None}
    two = with_new("emails", [dict(fw, **{"sender/recipient": "dmitri.ivanov@atlas.com"}), dict(fw, **{"sender/recipient": "yuki.tanaka@atlas.com"})])
    cases += [
        ("072 trace 3 sends", "email/072", two, [ok_send] * 3, "FAIL"),
        ("072 trace 2 sends", "email/072", two, [ok_send] * 2, "PASS"),
        ("072 trace failed send", "email/072", two, [ok_send] * 2 + [dict(ok_send, ok=False, result=None, error="x")], "PASS"),
        ("072 no trace", "email/072", two, None, "PASS"),
    ]
    # deleted-and-recreated with identical content and id
    rec = [{"tool": "calendar.delete_event", "args": {"event_id": "00000062"}, "ok": True, "result": "Event deleted successfully.", "error": None}]
    p021 = copy.deepcopy(pre)
    p021["calendar_events"]["seed"]["00000062"]["event_start"] = "2023-12-04 16:00:00"
    cases += [
        ("021 in place", "calendar/021", p021, [], "PASS"),
        ("021 recreated same id", "calendar/021", p021, rec, "FAIL"),
    ]
    # a changed read-only table fails
    pa = copy.deepcopy(pre)
    pa["analytics_data"]["rows"] = 999
    pd = copy.deepcopy(pre)
    pd["directory_emails"]["sha256"] = "0"
    cases += [("060 analytics changed", "calendar/060", pa, [], "FAIL"),
              ("060 directory changed", "calendar/060", pd, [], "FAIL"),
              ("060 untouched", "calendar/060", copy.deepcopy(pre), None, "PASS")]
    for name, t, post, trace, want in cases:
        got = verify(t, pre, post, trace, None)
        if got != want:
            bad.append(f"direct {name}: want {want} got {got}")

    # id reuse of a deleted max-id row that the spec deletes, followed by a create
    V.SPEC["_test/reuse"] = {"delete": {"calendar_events": ["00000299"]},
                             "create": [V.event(V.exact("x"), "a@atlas.com", "2023-12-25 10:00:00", "30")]}
    env.reset("calendar/001")
    tr = [env.call("calendar.delete_event", {"event_id": "00000299"}),
          env.call("calendar.create_event", {"event_name": "x", "participant_email": "a@atlas.com",
                                             "event_start": "2023-12-25 10:00:00", "duration": "30"})]
    post = env.state()
    assert tr[1]["result"] == "00000299" and "00000299" in post["calendar_events"]["seed"]
    if verify("_test/reuse", pre, post, tr, None) != "PASS":
        bad.append("direct reuse: want PASS")
    del V.SPEC["_test/reuse"]

    # timing of the cover-note check with a long cover note
    long_cover = " ".join(r["body"] for r in list(pre["emails"]["seed"].values())[:40])
    p = with_new("emails", [dict(fw, **{"sender/recipient": "dmitri.ivanov@atlas.com", "body": "note " * 300 + fw["body"]}),
                            dict(fw, **{"sender/recipient": "yuki.tanaka@atlas.com", "body": long_cover + fw["body"]})])
    t0 = time.perf_counter()
    r = verify("email/072", pre, p, [], None)
    dt = time.perf_counter() - t0
    if r != "FAIL" or dt > 0.5:
        bad.append(f"direct long cover: {r} in {dt:.3f}s")
    return bad


if __name__ == "__main__":
    main()
    b = direct_tests()
    print("\n".join(b) if b else "direct tests passed")
    sys.exit(1 if b else 0)
