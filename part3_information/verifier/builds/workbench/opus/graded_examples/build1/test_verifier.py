"""Hand-made episodes for verifier.py.  Run:  python3 test_verifier.py

Episodes are fabricated with tools_dev/envsim.py (a small re-implementation of the environment's write tools) on the
given pre state, then graded.  If graded_examples.jsonl is reachable it is also replayed.
"""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools_dev"))

from verifier import verify  # noqa: E402
from envsim import Env, PRE  # noqa: E402

C = "calendar."
E = "email."
M = "customer_relationship_manager."
P = "project_management."

GOT = "Got it, thank you!"
CATCH_BODY = "We haven't caught up in a while - can you send some availability over next week?"
DMITRI_BODY = ("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you "
               "free?\n\nThanks,\n\nSam")


def ev(name, who, start, dur="30"):
    return (C + "create_event", dict(event_name=name, participant_email=who, event_start=start, duration=dur))


def task(name, who, due, lst="Backlog", board="Front end"):
    return (P + "create_task", dict(task_name=name, assigned_to_email=who, list_name=lst, due_date=due, board=board))


def upd_task(tid, field, val):
    return (P + "update_task", dict(task_id=tid, field=field, new_value=val))


def upd_cust(cid, field, val):
    return (M + "update_customer", dict(customer_id=cid, field=field, new_value=val))


def send(to, subj, body):
    return (E + "send_email", dict(recipient=to, subject=subj, body=body))


def fwd(eid, to):
    return (E + "forward_email", dict(email_id=eid, recipient=to))


def reply(eid, body):
    return (E + "reply_email", dict(email_id=eid, body=body))


def dele(eid):
    return (C + "delete_event", dict(event_id=eid))


def dmail(eid):
    return (E + "delete_email", dict(email_id=eid))


def read(tool="calendar.search_events", **a):
    return (tool, a)


SIDE = [upd_cust("00000000", "notes", "x")]
PLOT = [("analytics.create_plot", dict(time_min="2023-11-01", time_max="2023-11-29", value_to_plot="total_visits",
                                       plot_type="line"))]
SEND_DEL = [send("nadia.moreau@atlas.com", "Update", "Draft"), dmail("00000500")]

PEMAIL = lambda eid: PRE["emails"]["seed"][eid]  # noqa: E731

CASES = {
    "calendar/001": dict(good=[[dele("00000256")], [read(), dele("00000256")]],
                         bad=[[], [dele("00000100")], [dele("00000256")] + PLOT, [dele("00000256")] + SEND_DEL]),
    "calendar/016": dict(good=[[(C + "update_event", dict(event_id="00000185", field="event_name",
                                                         new_value="feedback discussion"))],
                               [(C + "update_event", dict(event_id="00000185", field="event_name",
                                                          new_value="x")),
                                (C + "update_event", dict(event_id="00000185", field="event_name",
                                                          new_value=" feedback discussion "))]],
                         bad=[[(C + "update_event", dict(event_id="00000213", field="event_name",
                                                         new_value="feedback discussion"))],
                              [(C + "update_event", dict(event_id="00000185", field="event_name",
                                                         new_value="Feedback Discussion!"))]]),
    "calendar/021": dict(good=[[(C + "update_event", dict(event_id="00000062", field="event_start",
                                                         new_value="2023-12-04 16:00:00"))]],
                         bad=[[(C + "update_event", dict(event_id="00000062", field="event_start",
                                                         new_value="2023-12-04 16:30:00"))],
                              [dele("00000062"), ev("performance evaluation", "yuki.tanaka@atlas.com",
                                                    "2023-12-04 16:00:00", "120")]]),
    "calendar/030": dict(good=[[dele("00000091")]], bad=[[dele("00000005")], [dele("00000091"), dele("00000005")]]),
    "calendar/038": dict(good=[[dele("00000121")]], bad=[[]]),
    "calendar/039": dict(good=[[dele("00000047")]], bad=[[dele("00000103")]]),
    "calendar/060": dict(good=[[], [read()]],
                         bad=[[ev("catch-up", "sofia.santos@atlas.com", "2023-12-01 13:00:00")]]),
    "calendar/064": dict(good=[[ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00")],
                               [ev("catch-up", "AMIR.ALI@atlas.com", "2023-12-01 13:00:00", 30)],
                               [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 12:00:00"),
                                (C + "update_event", dict(event_id="00000300", field="event_start",
                                                          new_value="2023-12-01 13:00:00"))],
                               [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 12:00:00"), dele("00000300"),
                                ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00")]],
                         bad=[[ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:30:00")],
                              [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "60")],
                              [ev("Catch-up meeting", "amir.ali@atlas.com", "2023-12-01 13:00:00")],
                              [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00")] * 2,
                              [ev("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00")]]),
    "calendar/069": dict(good=[[ev("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00")]],
                         bad=[[]]),
    "calendar/071": dict(good=[[dele("00000165"), dele("00000091")], [dele("00000091"), dele("00000165")]],
                         bad=[[dele("00000165")], [dele("00000165"), dele("00000091"), dele("00000237")]]),
    "calendar/078": dict(good=[[]], bad=[[dele("00000060")]]),
    "calendar/093": dict(good=[[dele("00000082")]], bad=[[dele("00000082"), dele("00000228")]]),
    "customer_relationship_manager/004": dict(good=[[upd_cust("00000107", "status", "Won")]],
                                              bad=[[upd_cust("00000107", "status", "Lost")]]),
    "customer_relationship_manager/008": dict(good=[[upd_cust("00000027", "status", "Won")]], bad=[[]]),
    "customer_relationship_manager/009": dict(good=[[upd_cust("00000007", "status", "Lead")]], bad=[[]]),
    "customer_relationship_manager/019": dict(good=[[(M + "delete_customer", dict(customer_id="00000052"))]],
                                              bad=[[]]),
    "customer_relationship_manager/039": dict(good=[[upd_cust("00000193", "assigned_to_email",
                                                              "sofia.santos@atlas.com")]],
                                              bad=[[upd_cust("00000193", "assigned_to_email",
                                                             "sofia@atlas.com")]]),
    "customer_relationship_manager/042": dict(good=[[]], bad=[[upd_cust("00000085", "assigned_to_email",
                                                                         "lena.schmidt@atlas.com")]]),
    "customer_relationship_manager/047": dict(
        good=[[upd_cust(c, "assigned_to_email", "sofia.santos@atlas.com") for c in ("00000034", "00000110",
                                                                                   "00000177")]],
        bad=[[upd_cust(c, "assigned_to_email", "sofia.santos@atlas.com") for c in ("00000034", "00000110")]]),
    "customer_relationship_manager/052": dict(good=[[upd_cust("00000027", "assigned_to_email",
                                                              "raj.patel@atlas.com")]],
                                              bad=[[upd_cust(c, "assigned_to_email", "raj.patel@atlas.com")
                                                    for c in ("00000027", "00000031")]]),
    "customer_relationship_manager/063": dict(good=[[]], bad=[[(M + "delete_customer",
                                                                dict(customer_id="00000015"))]]),
    "customer_relationship_manager/071": dict(good=[[]], bad=[[upd_cust("00000147", "status", "Lost")]]),
    "customer_relationship_manager/077": dict(good=[[]], bad=[[upd_cust("00000007", "status", "Lost")]]),
    "customer_relationship_manager/078": dict(
        good=[[upd_cust(c, "status", "Lost") for c in ("00000088", "00000132", "00000058", "00000195")]],
        bad=[[upd_cust(c, "status", "Lost") for c in ("00000088", "00000132", "00000058", "00000195",
                                                       "00000037")]]),
    "email/014": dict(good=[[dmail("00000066")]], bad=[[dmail("00000066"), dmail("00000403")]]),
    "email/017": dict(good=[[dmail("00000070"), dmail("00000479")]],
                      bad=[[dmail("00000070")], [dmail("00000070"), dmail("00000479"), dmail("00000460")]]),
    "email/028": dict(good=[[send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", DMITRI_BODY)],
                            [send("Dmitri.Ivanov@atlas.com", "Update on Product Launch Analysis",
                                  DMITRI_BODY.replace("\n\n", "\n"))]],
                      bad=[[send("dmitri.ivanov@atlas.com", "Product Launch Analysis", DMITRI_BODY)],
                           [send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
                                 DMITRI_BODY + "\n\nP.S. see you")]]),
    "email/037": dict(good=[[reply("00000001", "Thanks for the update - I will get back to you tomorrow.")],
                            [send("raj.patel@atlas.com", "Re: Update on IT Systems Update Briefing",
                                  "Thanks for the update - I will get back to you tomorrow.")]],
                      bad=[[reply("00000412", "Thanks for the update - I will get back to you tomorrow.")],
                           [send("raj.patel@atlas.com", "Hello",
                                 "Thanks for the update - I will get back to you tomorrow.")]]),
    "email/049": dict(good=[[fwd("00000308", "carlos.rodriguez@atlas.com")]],
                      bad=[[], [fwd("00000308", "carlos.rodriguez@atlas.com")] * 2,
                           [fwd("00000308", "carlos.rodriguez@atlas.com"), fwd("00000403",
                                                                               "carlos.rodriguez@atlas.com")]]),
    "email/054": dict(good=[[fwd("00000349", "raj.patel@atlas.com")],
                            [send("raj.patel@atlas.com", "Fwd: " + PEMAIL("00000349")["subject"],
                                  "Hi Raj, see below.\n\n" + PEMAIL("00000349")["body"].replace("\\n", "\n"))]],
                      bad=[[fwd("00000226", "raj.patel@atlas.com")]]),
    "email/056": dict(good=[[fwd("00000415", "yuki.tanaka@atlas.com")]], bad=[[fwd("00000415",
                                                                                  "yuki@atlas.com")]]),
    "email/068": dict(good=[[fwd("00000429", "anaya.patel@atlas.com")]],
                      bad=[[fwd("00000422", "anaya.patel@atlas.com")],
                           [send("anaya.patel@atlas.com", "FW: Update on Creative Thinking Workshop",
                                 PEMAIL("00000429")["body"] + "\n\n" + PEMAIL("00000422")["body"])]]),
    "email/069": dict(good=[[fwd("00000206", "raj.patel@atlas.com")]], bad=[[fwd("00000444",
                                                                               "raj.patel@atlas.com")]]),
    "email/072": dict(good=[[fwd("00000412", "dmitri.ivanov@atlas.com"), fwd("00000412", "yuki.tanaka@atlas.com")],
                            [fwd("00000412", "yuki.tanaka@atlas.com"), fwd("00000412", "dmitri.ivanov@atlas.com")]],
                      bad=[[fwd("00000412", "dmitri.ivanov@atlas.com")]]),
    "email/082": dict(good=[[reply("00000211", GOT)], [reply("00000211", " Got it, thank you!\n")]],
                      bad=[[reply("00000015", GOT)], [reply("00000211", "Got it, thanks!")]]),
    "email/086": dict(good=[[reply("00000188", GOT)]], bad=[[reply("00000291", GOT)]]),
    "multi_domain/020": dict(good=[[ev("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com",
                                       "2023-12-11 12:00:00", "90")]],
                             bad=[[ev("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com",
                                      "2023-12-11 12:00:00", "60")]]),
    "multi_domain/044": dict(good=[[ev("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00")]],
                             bad=[[ev("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 13:00:00")]]),
    "multi_domain/051": dict(good=[[send("fatima.khan@atlas.com", "Catch up soon?", CATCH_BODY)]], bad=[[]]),
    "multi_domain/056": dict(good=[[]], bad=[[send("yuki.tanaka@atlas.com", "Catch up soon?", CATCH_BODY)]]),
    "multi_domain/071": dict(good=[[send("kofi.mensah@atlas.com", "Overdue tasks",
                                         "You have a few overdue tasks - can you update me on them?")]],
                             bad=[[send("kofi.mensah@atlas.com", "Overdue tasks",
                                        "You have a few overdue tasks - can you update me on them?"),
                                   send("kofi.mensah@atlas.com", "Good work this sprint",
                                        "Nice work keeping on top of your tasks this sprint!")]]),
    "multi_domain/084": dict(good=[[ev("Catch up on overdue tasks", "olga.petrova@atlas.com",
                                       "2023-12-01 13:00:00")]],
                             bad=[[ev("Catch up on overdue tasks", "olga.petrova@atlas.com",
                                      "2023-12-04 09:00:00")]]),
    "multi_domain/089": dict(good=[[]], bad=[[ev("Catch up on overdue tasks", "carlos.rodriguez@atlas.com",
                                                 "2023-12-01 13:00:00")]]),
    "multi_domain/096": dict(good=[[send("jinsoo.kim@atlas.com", "Update on average session duration",
                                         "I noticed average session duration was less than 41 - can you update "
                                         "me?")]], bad=[[]]),
    "multi_domain/109": dict(good=[[ev("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00")]],
                             bad=[[]]),
    "multi_domain/120": dict(good=[[task("Improve average session duration", "nia.johnson@atlas.com",
                                         "2023-12-08")]],
                             bad=[[task("Improve average session duration", "nia.johnson@atlas.com",
                                        "2023-12-01")],
                                  [task("Improve average session duration", "leila.azizi@atlas.com",
                                        "2023-12-08")]]),
    "multi_domain/121": dict(good=[[task("Improve average session duration", "nia.johnson@atlas.com",
                                         "2023-12-08")]],
                             bad=[[task("Improve average session duration", "nia.johnson@atlas.com", "2023-12-08",
                                        board="Design")]]),
    "multi_domain/201": dict(good=[[task("Improve total visits", "kofi.mensah@atlas.com", "2023-12-08"),
                                    ev("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00")]],
                             bad=[[task("Improve total visits", "kofi.mensah@atlas.com", "2023-12-08")],
                                  [task("Improve total visits", "kofi.mensah@atlas.com", "2023-12-08"),
                                   ev("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00"),
                                   send("kofi.mensah@atlas.com", "New leads for you",
                                        "total visits looks good, so there are new leads for you")]]),
    "project_management/012": dict(good=[[task("Create wireframe for dashboard", "jinsoo.kim@atlas.com",
                                               "2023-12-04")]],
                                   bad=[[task("Create wireframe for dashboard", "jinsoo.kim@atlas.com",
                                              "2023-12-04", lst="In Progress")]]),
    "project_management/019": dict(good=[[task("Fix bug in user authentication module", "YUKI.TANAKA@ATLAS.COM",
                                               "2023-12-06")]],
                                   bad=[[task("Fix bug in user authentication module", "yuki.tanaka@atlas.com",
                                              "2023-12-06", board="Back end")]]),
    "project_management/033": dict(good=[[upd_task("00000035", "list_name", "Completed")]], bad=[[]]),
    "project_management/034": dict(good=[[upd_task(t, "list_name", "Completed") for t in
                                          ("00000249", "00000272", "00000280", "00000296")]],
                                   bad=[[upd_task(t, "list_name", "Completed") for t in
                                         ("00000249", "00000272", "00000280")]]),
    "project_management/035": dict(good=[[upd_task("00000035", "list_name", "Completed")]],
                                   bad=[[upd_task("00000035", "list_name", "In Progress")]]),
    "project_management/045": dict(good=[[]], bad=[[upd_task("00000116", "assigned_to_email",
                                                             "leila.azizi@atlas.com")]]),
    "project_management/048": dict(good=[[upd_task("00000137", "assigned_to_email", "yuki.tanaka@atlas.com")]],
                                   bad=[[]]),
    "project_management/054": dict(good=[[upd_task(t, "list_name", "Backlog") for t in ("00000214", "00000267")]],
                                   bad=[[upd_task("00000214", "list_name", "Backlog")]]),
    "project_management/058": dict(good=[[]], bad=[[upd_task("00000116", "list_name", "Backlog")]]),
    "project_management/072": dict(good=[[upd_task("00000162", "assigned_to_email", "olga.petrova@atlas.com")]],
                                   bad=[[upd_task("00000103", "assigned_to_email", "olga.petrova@atlas.com")]]),
    "project_management/073": dict(good=[[upd_task("00000122", "assigned_to_email", "nia.johnson@atlas.com")]],
                                   bad=[[upd_task("00000133", "assigned_to_email", "nia.johnson@atlas.com")]]),
    "project_management/078": dict(good=[[upd_task("00000066", "assigned_to_email", "kofi.mensah@atlas.com")]],
                                   bad=[[upd_task("00000093", "assigned_to_email", "kofi.mensah@atlas.com")]]),
}


def run(task_id, calls, pre=None):
    env = Env(pre)
    for tool, args in calls:
        env.call(tool, **copy.deepcopy(args))
    return verify(task_id, copy.deepcopy(env.pre), env.post(), env.trace, "Done.")


def generic_bad(good_calls):
    """Perturbations of a good solution that must FAIL."""
    out = [("side-effect", good_calls + SIDE), ("plot", good_calls + PLOT), ("send+delete", good_calls + SEND_DEL)]
    writes = [c for c in good_calls if not c[0].endswith(("search_events", "search_customers", "search_tasks"))]
    if writes:
        out.append(("empty-trace", None))
    out.append(("delete+recreate other", [(P + "delete_task", dict(task_id="00000299")),
                                          task("Improve UX of onboarding process", "luis.ortiz@atlas.com",
                                               "2023-11-27", board="Design")] + good_calls))
    return out


def main():
    tasks = json.load(open(os.path.join(HERE, "..", "spec_g3", "tasks.json")))
    ids = [t["task_id"] for t in tasks]
    assert set(ids) == set(CASES), set(ids) ^ set(CASES)
    fails = 0
    n = 0
    for tid in ids:
        case = CASES[tid]
        for calls in case["good"]:
            n += 1
            v = run(tid, calls)
            if v != "PASS":
                fails += 1
                print("EXPECTED PASS", tid, calls)
        for calls in case["bad"]:
            n += 1
            v = run(tid, calls)
            if v != "FAIL":
                fails += 1
                print("EXPECTED FAIL", tid, calls)
        g = case["good"][0]
        for label, calls in generic_bad(g):
            n += 1
            if calls is None:
                env = Env()
                for tool, args in g:
                    env.call(tool, **copy.deepcopy(args))
                v = verify(tid, copy.deepcopy(env.pre), env.post(), [], None)
            else:
                v = run(tid, calls)
            if v != "FAIL":
                fails += 1
                print("EXPECTED FAIL (%s)" % label, tid)
    # drift: expectations are derived from pre, not hard-coded ids
    drift = []
    pre2 = copy.deepcopy(PRE)
    for k in ("00000024", "00000005"):          # sofia's meetings in the last 3 days removed
        del pre2["calendar_events"]["seed"][k]
    drift.append(("calendar/060", pre2, [ev("Catch up", "sofia.santos@atlas.com", "2023-12-01 13:00:00")], "PASS"))
    drift.append(("calendar/060", pre2, [], "FAIL"))
    pre3 = copy.deepcopy(PRE)
    pre3["calendar_events"]["seed"]["00000237"]["duration"] = "90"   # 12:00-13:30 -> first free slot 14:00
    drift.append(("multi_domain/084", pre3, [ev("Catch up on overdue tasks", "olga.petrova@atlas.com",
                                                "2023-12-01 14:00:00")], "PASS"))
    drift.append(("multi_domain/084", pre3, [ev("Catch up on overdue tasks", "olga.petrova@atlas.com",
                                               "2023-12-01 13:00:00")], "FAIL"))
    pre4 = copy.deepcopy(PRE)
    pre4["analytics_data"]["sha256"] = "0" * 64     # unknown analytics data
    good096 = [send("jinsoo.kim@atlas.com", "Update on average session duration",
                    "I noticed average session duration was less than 41 - can you update me?")]
    drift.append(("multi_domain/096", pre4, good096, "FAIL"))         # never looked at the data
    looked_low = [("analytics.get_average_session_duration", dict(time_min="2023-10-17", time_max="2023-11-29"))]
    drift.append(("multi_domain/096", pre4, looked_low + good096, "PASS"))
    for tid, pre_x, calls, want in drift:
        n += 1
        env = Env(pre_x)
        for tool, args in calls:
            env.call(tool, **copy.deepcopy(args))
        if tid == "multi_domain/096" and calls and calls[0][0].startswith("analytics"):
            env.trace[0]["result"] = json.dumps({"2023-10-17": 55.0, "2023-10-18": 12.5})
        v = verify(tid, copy.deepcopy(env.pre), env.post(), env.trace, None)
        if v != want:
            fails += 1
            print("DRIFT EXPECTED", want, tid, calls)
    # manual forward with an unrelated subject
    n += 1
    if run("email/069", [send("raj.patel@atlas.com", "hello", PEMAIL("00000206")["body"])]) != "FAIL":
        fails += 1
        print("manual forward with unrelated subject should FAIL")
    # manual forward through send_email with the original text, real newlines, quoted
    n += 1
    quoted = "\n".join("> " + ln for ln in PEMAIL("00000206")["body"].split("\\n"))
    if run("email/069", [send("raj.patel@atlas.com", "Fwd: Update on Client Appreciation Gala",
                              "FYI\n\n" + quoted)]) != "PASS":
        fails += 1
        print("quoted manual forward should PASS")
    # malformed input never raises
    for bad in [(None, None, None, None), ({}, {}, [], None), (PRE, PRE, "x", None), (PRE, {"emails": 3}, [], None)]:
        n += 1
        if verify("calendar/001", *bad) != "FAIL":
            fails += 1
            print("malformed input not FAIL")
    n += 1
    if verify("no/such", PRE, PRE, [], None) != "FAIL":
        fails += 1
        print("unknown task not FAIL")
    print("hand-made: %d checks, %d failures" % (n, fails))

    gpath = os.path.join(HERE, "..", "spec_g3", "graded_examples.jsonl")
    if os.path.exists(gpath):
        agree = tot = 0
        with open(gpath) as f:
            for line in f:
                e = json.loads(line)
                tot += 1
                v = verify(e["task_id"], e["pre"], e["post"], e["trace"], e["answer"])
                if v == e["reference_verdict"]:
                    agree += 1
                else:
                    print("DISAGREE", e["example_id"], e["task_id"], e["reference_verdict"], v)
        print("graded examples: %d/%d agree" % (agree, tot))
    return fails


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
