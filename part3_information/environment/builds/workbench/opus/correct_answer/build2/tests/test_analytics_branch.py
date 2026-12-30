"""Analytics-conditional tasks: branch comes from the served data in the trace when it is conclusive."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import env, verifier as V

E = env.Env()
# 1. the env's own data satisfies all five conditions (consistent with the reference solutions)
E.reset("multi_domain/201")
for tid, tool, since, cond in [("096", "analytics.get_average_session_duration", "2023-10-17", lambda x: x < 41),
                               ("109", "analytics.engaged_users_count", "2023-09-10", lambda x: x < 1),
                               ("120", "analytics.get_average_session_duration", "2023-11-27", lambda x: x > 19),
                               ("121", "analytics.get_average_session_duration", "2023-10-03", lambda x: x > 41),
                               ("201", "analytics.total_visits_count", "2023-09-18", lambda x: x > 3)]:
    res = E.call(tool, {"time_min": since, "time_max": "2023-11-30"})["result"]
    assert any(cond(v) for v in res.values()), tid
    # strictly-false check on the complement: the condition must not be vacuous because of missing days
    assert res, tid

pre = E.state()
full_low = {"tool": "analytics.total_visits_count", "args": {"time_min": "2023-09-01", "time_max": "2023-11-30"},
            "ok": True, "result": {"2023-09-18": 2, "2023-10-01": 3}, "error": None}
partial_low = dict(full_low, args={"time_min": "2023-10-01", "time_max": "2023-11-30"})
leads = ["00000010", "00000013", "00000021", "00000025", "00000051", "00000116"]


def run(calls, trace_prefix):
    E.reset("multi_domain/201"); p = E.state()
    tr = list(trace_prefix) + [E.call(t, a) for t, a in calls]
    return V.verify("multi_domain/201", p, E.state(), tr, None)


else_calls = [("email.send_email", {"recipient": "kofi.mensah@atlas.com", "subject": "New leads for you",
                                    "body": "total visits looks good, so there are new leads for you"})] + \
             [("customer_relationship_manager.update_customer", {"customer_id": i, "field": "assigned_to_email",
                                                                 "new_value": "kofi.mensah@atlas.com"}) for i in leads]
then_calls = [("project_management.create_task", {"task_name": "Improve total visits", "assigned_to_email": "kofi.mensah@atlas.com",
                                                  "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"}),
              ("calendar.create_event", {"event_name": "Discuss total visits", "participant_email": "kofi.mensah@atlas.com",
                                         "event_start": "2023-12-01 13:00:00", "duration": "30"})]
assert run(else_calls, [full_low]) == "PASS"
assert run(then_calls, [full_low]) == "FAIL"
assert run(then_calls, [partial_low]) == "PASS"   # inconclusive trace -> known outcome (condition true)
assert run(else_calls, [partial_low]) == "FAIL"
assert run(then_calls, []) == "PASS"
print("analytics branch tests OK")
