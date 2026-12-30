"""Tiny simulator of the environment tools (test helper, not graded).

It applies the *mutating* tool calls of a trace to a copy of a state, using the
assumed state layout: table = {"columns", "seed": {id: row}, "new": [rows]};
deleted rows disappear, updated rows change in place, created rows are appended
to "new" with the next free 8-digit id.
"""
import copy

TABLE = {"calendar": ("calendar_events", "event_id"),
         "customer_relationship_manager": ("crm_data", "customer_id"),
         "project_management": ("project_tasks", "task_id"),
         "email": ("emails", "email_id")}


def _find(st, key, rid):
    t = st[key]
    if rid in t["seed"]:
        return t["seed"], rid
    for r in t["new"]:
        if r.get(t["columns"][0]) == rid:
            return t["new"], r
    return None, None


def _next_id(st, key):
    t = st[key]
    ids = [int(k) for k in t["seed"]] + [int(r[t["columns"][0]]) for r in t["new"]]
    return "%08d" % (max(ids) + 1 if ids else 0)


def _row(st, key, rid):
    t = st[key]
    if rid in t["seed"]:
        return t["seed"][rid]
    for r in t["new"]:
        if r.get(t["columns"][0]) == rid:
            return r
    return None


def _delete(st, key, rid):
    t = st[key]
    if rid in t["seed"]:
        del t["seed"][rid]
        return True
    for i, r in enumerate(t["new"]):
        if r.get(t["columns"][0]) == rid:
            del t["new"][i]
            return True
    return False


def _add_email(st, rcpt, subject, body):
    eid = _next_id(st, "emails")
    st["emails"]["new"].append({"email_id": eid, "inbox/outbox": "outbox",
                                "sender/recipient": rcpt, "subject": subject,
                                "sent_datetime": "2023-11-30 00:00:00", "body": body})


def apply_call(st, tool, a):
    """Apply one call; returns (ok, result)."""
    dom, fn = tool.split(".", 1) if "." in tool else (tool, "")
    if tool == "calendar.create_event":
        rid = _next_id(st, "calendar_events")
        st["calendar_events"]["new"].append({
            "event_id": rid, "event_name": a.get("event_name"),
            "participant_email": a.get("participant_email"),
            "event_start": a.get("event_start"), "duration": str(a.get("duration"))})
        return True, rid
    if tool == "calendar.delete_event":
        return (True, "Event deleted successfully.") if _delete(st, "calendar_events", a.get("event_id")) \
            else (True, "Event not found.")
    if tool == "calendar.update_event":
        r = _row(st, "calendar_events", a.get("event_id"))
        if r is None:
            return True, "Event not found."
        r[a["field"]] = a["new_value"]
        return True, "Event updated successfully."
    if tool == "customer_relationship_manager.update_customer":
        r = _row(st, "crm_data", a.get("customer_id"))
        if r is None:
            return True, "Customer not found."
        r[a["field"]] = a["new_value"]
        return True, "Customer updated successfully."
    if tool == "customer_relationship_manager.delete_customer":
        return (True, "Customer deleted successfully.") if _delete(st, "crm_data", a.get("customer_id")) \
            else (True, "Customer not found.")
    if tool == "project_management.create_task":
        rid = _next_id(st, "project_tasks")
        st["project_tasks"]["new"].append({
            "task_id": rid, "task_name": a.get("task_name"),
            "assigned_to_email": a.get("assigned_to_email"),
            "list_name": a.get("list_name"), "due_date": a.get("due_date"),
            "board": a.get("board")})
        return True, rid
    if tool == "project_management.update_task":
        r = _row(st, "project_tasks", a.get("task_id"))
        if r is None:
            return True, "Task not found."
        r[a["field"]] = a["new_value"]
        return True, "Task updated successfully."
    if tool == "project_management.delete_task":
        return (True, "Task deleted successfully.") if _delete(st, "project_tasks", a.get("task_id")) \
            else (True, "Task not found.")
    if tool == "email.delete_email":
        return (True, "Email deleted successfully.") if _delete(st, "emails", a.get("email_id")) \
            else (True, "Email not found.")
    if tool == "email.send_email":
        _add_email(st, a.get("recipient"), a.get("subject"), a.get("body"))
        return True, "Email sent successfully."
    if tool == "email.forward_email":
        r = _row(st, "emails", a.get("email_id"))
        if r is None:
            return True, "Email not found."
        name = a["recipient"].split("@")[0].split(".")[0].capitalize()
        _add_email(st, a["recipient"], "FW: " + r["subject"],
                   "Hi %s,\n\nForwarding this one below. Please review and let me know if you "
                   "have any questions.\n\nThanks,\nSam\n\n%s" % (name, r["body"]))
        return True, "Email forwarded successfully."
    if tool == "email.reply_email":
        r = _row(st, "emails", a.get("email_id"))
        if r is None:
            return True, "Email not found."
        _add_email(st, r["sender/recipient"], "RE: " + r["subject"], a.get("body"))
        return True, "Email replied successfully."
    return True, "ok-readonly"


MUT = {"calendar.create_event", "calendar.delete_event", "calendar.update_event",
       "customer_relationship_manager.update_customer", "customer_relationship_manager.delete_customer",
       "customer_relationship_manager.add_customer",
       "project_management.create_task", "project_management.update_task",
       "project_management.delete_task", "email.delete_email", "email.send_email",
       "email.forward_email", "email.reply_email"}


def run(pre, calls):
    """calls: list of {"tool","args"}; returns (post, trace)."""
    st = copy.deepcopy(pre)
    trace = []
    for c in calls:
        tool, args = c["tool"], c.get("args", {})
        if tool in MUT:
            try:
                ok, res = apply_call(st, tool, args)
            except (KeyError, TypeError, AttributeError) as e:
                ok, res = False, None
                trace.append({"tool": tool, "args": args, "ok": False, "result": None,
                              "error": "bad arguments: %r" % (e,)})
                continue
        else:
            ok, res = True, "read-only result"
        trace.append({"tool": tool, "args": args, "ok": ok, "result": res, "error": None})
    return st, trace
