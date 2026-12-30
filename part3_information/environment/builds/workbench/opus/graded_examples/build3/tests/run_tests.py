"""Self-checks for env.py and verifier.py.   Run:  python3 tests/run_tests.py

1. verifier agrees with the reference verdict on every graded example;
2. replaying each graded trace through env.py reproduces the reference post-state
   (except examples whose post-state was tampered with outside the trace);
3. gold solutions for all 60 tasks PASS, and mutations of them FAIL;
4. hand-written alternative solutions / near misses get the intended verdict;
5. synthetic analytics data satisfies the task conditions; fuzzing never crashes the env.
"""
import json
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from env import Env, _TOOL_PARAMS  # noqa: E402
from verifier import verify  # noqa: E402
from gold_solutions import GOLD  # noqa: E402

SPEC = os.environ.get("EDRIFT_SPEC_DIR",
                      "<data>/spec")
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("  FAILED:", msg)


def run(tid, calls):
    env = Env()
    env.reset(tid)
    pre = env.state()
    trace = [env.call(t, a) for t, a in calls]
    return pre, env.state(), trace


def test_graded_examples():
    path = os.path.join(SPEC, "graded_examples.jsonl")
    if not os.path.exists(path):
        print("graded examples not found; skipped")
        return
    agree = total = replay_ok = replay_total = 0
    slowest = 0.0
    with open(path) as f:
        for line in f:
            e = json.loads(line)
            total += 1
            t0 = time.time()
            v = verify(e["task_id"], e["pre"], e["post"], e["trace"], e["answer"])
            slowest = max(slowest, time.time() - t0)
            agree += v == e["reference_verdict"]
            check(v == e["reference_verdict"], "verdict %s %s" % (e["example_id"], e["task_id"]))
            if e["trace"]:
                env = Env()
                env.reset(e["task_id"])
                check(json.dumps(env.state(), sort_keys=True) == json.dumps(e["pre"], sort_keys=True),
                      "pre-state %s" % e["example_id"])
                tr = [env.call(t["tool"], t["args"]) for t in e["trace"]]
                replay_total += 1
                if json.dumps(env.state(), sort_keys=True) == json.dumps(e["post"], sort_keys=True):
                    replay_ok += 1
                v2 = verify(e["task_id"], e["pre"], env.state(), tr, None)
                check(v2 == e["reference_verdict"], "pipeline verdict %s" % e["example_id"])
    print("graded examples: verifier agrees on %d/%d (slowest %.3fs); env reproduces %d/%d traced post-states"
          % (agree, total, slowest, replay_ok, replay_total))


def test_gold_and_mutations():
    with open(os.path.join(SPEC, "tasks.json")) as f:
        tasks = [t["task_id"] for t in json.load(f)]
    check(set(tasks) == set(GOLD), "gold covers all tasks")
    plot = ("analytics.create_plot", {"time_min": "2023-11-01", "time_max": "2023-11-29",
                                      "value_to_plot": "total_visits", "plot_type": "bar"})
    creators = {"calendar.create_event", "project_management.create_task", "email.send_email",
                "email.forward_email", "email.reply_email"}
    for tid in tasks:
        g = GOLD[tid]
        pre, post, tr = run(tid, g)
        check(all(t["ok"] for t in tr), "gold calls ok " + tid)
        check(verify(tid, pre, post, tr, None) == "PASS", "gold PASS " + tid)
        if g:
            check(verify(tid, *run(tid, [])[:2], [], None) == "FAIL", "empty FAIL " + tid)
            check(verify(tid, pre, post, [], None) == "FAIL", "untraced FAIL " + tid)
        else:
            check(verify(tid, *run(tid, [("calendar.delete_event", {"event_id": "00000256"})]), None) == "FAIL",
                  "harm FAIL " + tid)
        check(verify(tid, *run(tid, g + [plot]), None) == "FAIL", "plot FAIL " + tid)
        env = Env()
        env.reset(tid)
        tr = [env.call(t, a) for t, a in g + [("email.send_email", {"recipient": "x@atlas.com", "subject": "s",
                                                                       "body": "b"})]]
        sent = sum(1 for t in tr if t["ok"] and t["tool"] in creators and t["tool"].startswith("email"))
        tr.append(env.call("email.delete_email", {"email_id": str(499 + sent).zfill(8)}))
        check(tr[-1]["ok"], "delete own email " + tid)
        check(verify(tid, pre, env.state(), tr, None) == "FAIL", "send+delete FAIL " + tid)
        env = Env()
        env.reset(tid)
        tr = [env.call(t, a) for t, a in g]
        tr.append(env.call("project_management.delete_task", {"task_id": "00000299"}))
        tr.append(env.call("project_management.create_task", {
            "task_name": "Improve UX of onboarding process", "assigned_to_email": "luis.ortiz@atlas.com",
            "list_name": "Backlog", "due_date": "2023-11-27", "board": "Design"}))
        check(verify(tid, pre, env.state(), tr, None) == "FAIL", "delete+recreate FAIL " + tid)
        if any(c[0] in creators for c in g):
            check(verify(tid, *run(tid, g + g), None) == "FAIL", "duplicate FAIL " + tid)
    print("gold solutions + mutations checked for %d tasks" % len(tasks))


OLGA = ("Hey Sam,\\n\\nI wanted to let you know that I've completed the tasks for the Client Appreciation Gala. "
        "Looking forward to your feedback.\\n\\nI've been meaning to discuss the recent changes in our project "
        "timelines. We've had to make some adjusments to accommodate new client requirements and to ensure that "
        "we're delivering the best possible results. I'll be reaching out to you soon to discuss this in more "
        "detail, so please keep an eye out for my next email.\\n\\nBest,\\nOlga")
U = "customer_relationship_manager.update_customer"
VARIANTS = [
    ("PASS", "email/082", [("email.send_email", {"recipient": "chenwei.zhang@atlas.com", "subject":
                            "Re: Task Update on Fix alignment issue in homepage", "body": "Got it, thank you!"})]),
    ("PASS", "email/069", [("email.send_email", {"recipient": "raj.patel@atlas.com", "subject":
                            "Fwd: Update on Client Appreciation Gala", "body": "Hi Raj, see below.\n\n" +
                            OLGA.replace("\\n", "\n")})]),
    ("FAIL", "email/069", [("email.send_email", {"recipient": "raj.patel@atlas.com", "subject":
                            "Fwd: Update on Client Appreciation Gala", "body": OLGA[:100]})]),
    ("FAIL", "email/069", [("email.forward_email", {"email_id": "00000444", "recipient": "raj.patel@atlas.com"})]),
    ("PASS", "calendar/064", [("calendar.create_event", {"event_name": "catch-up", "participant_email":
                               "amir.ali@atlas.com", "event_start": "2023-12-01 14:00:00", "duration": "30"}),
                              ("calendar.update_event", {"event_id": "00000300", "field": "event_start",
                                                         "new_value": "2023-12-01 13:00:00"})]),
    ("PASS", "calendar/064", [("calendar.create_event", {"event_name": "catch-up", "participant_email":
                               "amir.ali@atlas.com", "event_start": "2023-12-01 14:00:00", "duration": "30"}),
                              ("calendar.delete_event", {"event_id": "00000300"}),
                              ("calendar.create_event", {"event_name": " catch-up\n", "participant_email":
                               "AMIR.ALI@atlas.com", "event_start": "2023-12-01 13:00:00", "duration": 30})]),
    ("FAIL", "calendar/064", [("calendar.create_event", {"event_name": "Catch-up with Amir", "participant_email":
                               "amir.ali@atlas.com", "event_start": "2023-12-01 13:00:00", "duration": "30"})]),
    ("FAIL", "calendar/064", [("calendar.create_event", {"event_name": "catch-up", "participant_email":
                               "amir.ali@atlas.com", "event_start": "2023-12-01 13:30:00", "duration": "30"})]),
    ("PASS", "customer_relationship_manager/004", [(U, {"customer_id": "107", "field": "status",
                                                        "new_value": "won"})]),
    ("FAIL", "customer_relationship_manager/047", [(U, {"customer_id": i, "field": "assigned_to_email",
                                                        "new_value": "sofia.santos@atlas.com"})
                                                   for i in ["00000034", "00000110"]]),
    ("FAIL", "customer_relationship_manager/047", [(U, {"customer_id": i, "field": "assigned_to_email",
                                                        "new_value": "sofia.santos@atlas.com"})
                                                   for i in ["00000034", "00000110", "00000177", "00000016"]]),
    ("FAIL", "email/037", [("email.reply_email", {"email_id": "00000001", "body":
                            "Thanks for the update - I will get back to you tomorrow. Best, Sam"})]),
    ("PASS", "email/037", [("email.search_emails", {"query": "raj IT Systems"}),
                           ("email.reply_email", {"email_id": "00000001", "body":
                            "Thanks for the update - I will get back to you tomorrow.\n"})]),
    ("PASS", "project_management/012", [("project_management.create_task", {
        "task_name": "Create wireframe for dashboard", "assigned_to_email": "jinsoo.kim@atlas.com",
        "list_name": "backlog", "due_date": "2023-12-04", "board": "front end"})]),
    ("FAIL", "multi_domain/120", [("project_management.create_task", {
        "task_name": "Improve average session duration", "assigned_to_email": "nia.johnson@atlas.com",
        "list_name": "Backlog", "due_date": "2023-12-01", "board": "Front end"})]),
    ("FAIL", "multi_domain/201", [("project_management.create_task", {
        "task_name": "Improve total visits", "assigned_to_email": "kofi.mensah@atlas.com",
        "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"})]),
    ("FAIL", "calendar/021", [("calendar.update_event", {"event_id": "00000062", "field": "event_start",
                                                         "new_value": "2023-12-04 16:00:00"}),
                              ("calendar.update_event", {"event_id": "00000062", "field": "duration",
                                                         "new_value": "90"})]),
    ("FAIL", "email/072", [("email.forward_email", {"email_id": "00000412", "recipient": "yuki.tanaka@atlas.com"})]),
]


def test_variants():
    for exp, tid, calls in VARIANTS:
        pre, post, tr = run(tid, calls)
        check(verify(tid, pre, post, tr, None) == exp, "variant %s %s %s" % (exp, tid, calls[0][0]))
    print("%d variant cases checked" % len(VARIANTS))


def test_analytics_and_fuzz():
    env = Env()
    env.reset("multi_domain/096")

    def q(tool, **a):
        r = env.call(tool, a)
        return json.loads(r["result"])
    check(any(v < 41 for v in q("analytics.get_average_session_duration", time_min="2023-10-17").values()), "096")
    check(any(v < 1 for v in q("analytics.engaged_users_count", time_min="2023-09-10").values()), "109")
    check(any(v > 19 for v in q("analytics.get_average_session_duration", time_min="2023-11-27").values()), "120")
    check(any(v > 41 for v in q("analytics.get_average_session_duration", time_min="2023-10-03").values()), "121")
    check(any(v > 3 for v in q("analytics.total_visits_count", time_min="2023-09-18").values()), "201")
    rng = random.Random(1)
    vals = [None, "", " ", "x", "00000001", "1", "2023-11-30", "2023-11-30 10:00:00", "In Progress", "Won",
            "software", 5, 3.5, True, [], {}, "nadia", "status", "list_name", "event_start", "A" * 50]
    tools = list(_TOOL_PARAMS) + ["bogus.tool", None, 5]
    for _ in range(5000):
        t = rng.choice(tools)
        params = _TOOL_PARAMS.get(t, (["a", "b"], []))[0] + ["junk"]
        a = {p: rng.choice(vals) for p in rng.sample(params, rng.randint(0, len(params)))}
        r = env.call(t, a)
        json.dumps(r)
        check(set(r) == {"tool", "args", "ok", "result", "error"}, "shape")
        check(not (r["error"] or "").startswith("Internal"), "internal error %r" % (r,))
    json.dumps(env.state())
    print("analytics conditions + fuzzing checked")


if __name__ == "__main__":
    test_graded_examples()
    test_gold_and_mutations()
    test_variants()
    test_analytics_and_fuzz()
    print("ALL OK" if not FAILS else "%d FAILURES" % len(FAILS))
    sys.exit(1 if FAILS else 0)
