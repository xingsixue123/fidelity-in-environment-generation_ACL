"""Start from valid args for each tool, mutate one argument; no call may hit the internal-error safety net."""
import itertools, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import env

VALID = {
    "analytics.create_plot": {"time_min": "2023-10-01", "time_max": "2023-11-01", "value_to_plot": "total_visits", "plot_type": "bar"},
    "analytics.engaged_users_count": {"time_min": "2023-10-01", "time_max": "2023-10-05"},
    "analytics.get_average_session_duration": {"time_min": "2023-10-01", "time_max": "2023-10-05"},
    "analytics.get_visitor_information_by_id": {"visitor_id": "005"},
    "analytics.total_visits_count": {"time_min": "2023-10-01", "time_max": "2023-10-05"},
    "analytics.traffic_source_count": {"time_min": "2023-10-01", "time_max": "2023-10-05", "traffic_source": "direct"},
    "calendar.create_event": {"event_name": "x", "participant_email": "a@b.c", "event_start": "2023-12-01 13:00:00", "duration": "30"},
    "calendar.delete_event": {"event_id": "00000001"},
    "calendar.get_event_information_by_id": {"event_id": "00000002", "field": "event_name"},
    "calendar.search_events": {"query": "yuki", "time_min": "2023-12-01 00:00:00", "time_max": "2023-12-31 00:00:00"},
    "calendar.update_event": {"event_id": "00000003", "field": "event_start", "new_value": "2023-12-01 10:00:00"},
    "company_directory.find_email_address": {"name": "yuki"},
    "customer_relationship_manager.add_customer": {"customer_name": "A B", "assigned_to_email": "a@b.c", "status": "Lead", "customer_email": "x@y.z",
                                                   "customer_phone": "1", "last_contact_date": "2023-11-01", "product_interest": "Software", "notes": "n", "follow_up_by": "2023-12-01"},
    "customer_relationship_manager.delete_customer": {"customer_id": "00000004"},
    "customer_relationship_manager.search_customers": {"customer_name": "a", "customer_email": "a", "product_interest": "Software", "status": "Lead",
                                                       "assigned_to_email": "a", "last_contact_date_min": "2023-10-01", "last_contact_date_max": "2023-12-01",
                                                       "follow_up_by_min": "2023-10-01", "follow_up_by_max": "2023-12-31"},
    "customer_relationship_manager.update_customer": {"customer_id": "00000005", "field": "status", "new_value": "Won"},
    "email.delete_email": {"email_id": "00000006"},
    "email.forward_email": {"email_id": "00000007", "recipient": "a@b.c"},
    "email.get_email_information_by_id": {"email_id": "00000008", "field": "sender"},
    "email.reply_email": {"email_id": "00000009", "body": "ok"},
    "email.search_emails": {"query": "update", "date_min": "2023-10-01", "date_max": "2023-11-30"},
    "email.send_email": {"recipient": "a@b.c", "subject": "s", "body": "b"},
    "project_management.create_task": {"task_name": "t", "assigned_to_email": "a@b.c", "list_name": "Backlog", "due_date": "2023-12-01", "board": "Design"},
    "project_management.delete_task": {"task_id": "00000010"},
    "project_management.get_task_information_by_id": {"task_id": "00000011", "field": "board"},
    "project_management.search_tasks": {"task_name": "a", "assigned_to_email": "a", "list_name": "Backlog", "due_date": "2023-12-01", "board": "Design"},
    "project_management.update_task": {"task_id": "00000012", "field": "due_date", "new_value": "2023-12-02"},
}
assert set(VALID) == set(env.SCHEMAS)
POOL = ["", " ", "x", "00000000", "99999999", "2023-12-01", "2023-12-01 13:00:00", "2023-12-01T13:00", "2023-13-45",
        "2023-02-30", "2023-12-01 25:00:00", "12/01/2023", "-5", "0", "30", "nan", "inf", "1e400", "In Progress", "won",
        "Front end", "a@b.c", "a@@b", "a@b.c,d@e.f", "event_name", "status", "notes", "customer_id", "task_id", "board",
        "list_name", "due_date", "duration", "event_start", "participant_email", "last_contact_date", "follow_up_by",
        "customer_phone", "customer_email", "product_interest", "assigned_to_email", "sender", "sent_date",
        "inbox/outbox", "&amp;", "é", "x" * 3000, None, 7, 2.5, True, [], {}]
E = env.Env()
bad = 0; total = 0
for tool, base in VALID.items():
    E.reset("calendar/001")
    out = E.call(tool, dict(base))
    assert out["ok"], (tool, out)
    for k in list(base) + ["extra"]:
        for v in POOL:
            for drop in (False, True):
                E.reset("calendar/001")
                args = dict(base)
                if drop:
                    args.pop(k, None)
                else:
                    args[k] = v
                out = E.call(tool, args)
                json.dumps(out)
                total += 1
                if out["error"] and out["error"].startswith("internal error"):
                    bad += 1
                    print(tool, k, repr(v)[:30], out["error"])
print(f"{total} mutated calls, {bad} internal errors")
sys.exit(1 if bad else 0)
