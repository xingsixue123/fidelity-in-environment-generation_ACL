"""State based verifier for the sixty workplace tasks."""

from __future__ import annotations

# For updates and deletes, the identifier is the record in the supplied seed.
# A value of None means delete it; otherwise only the listed fields may change.
EDITS = {
    "calendar/001": ("calendar_events", {"00000256": None}),
    "calendar/016": ("calendar_events", {"00000185": {"event_name": "feedback discussion"}}),
    "calendar/021": ("calendar_events", {"00000062": {"event_start": "2023-12-04 16:00:00"}}),
    "calendar/030": ("calendar_events", {"00000091": None}),
    "calendar/038": ("calendar_events", {"00000121": None}),
    "calendar/039": ("calendar_events", {"00000047": None}),
    "calendar/071": ("calendar_events", {"00000091": None, "00000165": None}),
    "calendar/093": ("calendar_events", {"00000082": None}),
    "customer_relationship_manager/004": ("crm_data", {"00000107": {"status": "Won"}}),
    "customer_relationship_manager/008": ("crm_data", {"00000027": {"status": "Won"}}),
    "customer_relationship_manager/009": ("crm_data", {"00000007": {"status": "Lead"}}),
    "customer_relationship_manager/019": ("crm_data", {"00000052": None}),
    "customer_relationship_manager/039": ("crm_data", {"00000193": {"assigned_to_email": "sofia.santos@atlas.com"}}),
    "customer_relationship_manager/047": ("crm_data", {k: {"assigned_to_email": "sofia.santos@atlas.com"} for k in ("00000034", "00000110", "00000177")}),
    "customer_relationship_manager/052": ("crm_data", {"00000027": {"assigned_to_email": "raj.patel@atlas.com"}}),
    "customer_relationship_manager/078": ("crm_data", {k: {"status": "Lost"} for k in ("00000058", "00000088", "00000132", "00000195")}),
    "email/014": ("emails", {"00000066": None}),
    "email/017": ("emails", {"00000070": None, "00000479": None}),
    "project_management/033": ("project_tasks", {"00000035": {"list_name": "Completed"}}),
    "project_management/034": ("project_tasks", {k: {"list_name": "Completed"} for k in ("00000249", "00000272", "00000280", "00000296")}),
    "project_management/035": ("project_tasks", {"00000035": {"list_name": "Completed"}}),
    "project_management/048": ("project_tasks", {"00000137": {"assigned_to_email": "yuki.tanaka@atlas.com"}}),
    "project_management/054": ("project_tasks", {k: {"list_name": "Backlog"} for k in ("00000214", "00000267")}),
    "project_management/072": ("project_tasks", {"00000162": {"assigned_to_email": "olga.petrova@atlas.com"}}),
    "project_management/073": ("project_tasks", {"00000122": {"assigned_to_email": "nia.johnson@atlas.com"}}),
    "project_management/078": ("project_tasks", {"00000066": {"assigned_to_email": "kofi.mensah@atlas.com"}}),
}

# Named tuple shape: name, participant, start, minutes. Times are those of the
# first free business hours slot in the supplied starting calendar.
EVENTS = {
    "calendar/064": [("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", 30)],
    "calendar/069": [("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", 30)],
    "multi_domain/020": [("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", 90)],
    "multi_domain/044": [("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", 30)],
    "multi_domain/084": [("Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00", 30)],
    "multi_domain/109": [("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", 30)],
    "multi_domain/201": [("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", 30)],
}

# name, assignee, list, due date, board
TASKS = {
    "project_management/012": [("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "Backlog", "2023-12-04", "Front end")],
    "project_management/019": [("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "Backlog", "2023-12-06", "Front end")],
    "multi_domain/120": [("Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-08", "Front end")],
    "multi_domain/121": [("Improve average session duration", "nia.johnson@atlas.com", "Backlog", "2023-12-08", "Front end")],
    "multi_domain/201": [("Improve total visits", "kofi.mensah@atlas.com", "Backlog", "2023-12-08", "Front end")],
}

# recipient, subject, body, source email id. A source id marks a forward: it
# accepts normal forward prefixes and any intact quoted source message.
MAIL = {
    "email/028": [("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam", None)],
    "email/037": [("raj.patel@atlas.com", "Update on IT Systems Update Briefing", "Thanks for the update - I will get back to you tomorrow.", None)],
    "email/049": [("carlos.rodriguez@atlas.com", "Update on introductory call", None, "00000308")],
    "email/054": [("raj.patel@atlas.com", "Task Update on Add animation to form submission button", None, "00000349")],
    "email/056": [("yuki.tanaka@atlas.com", "Task Update on Design logo for blog", None, "00000415")],
    "email/068": [("anaya.patel@atlas.com", "Update on Creative Thinking Workshop", None, "00000429")],
    "email/069": [("raj.patel@atlas.com", "Update on Client Appreciation Gala", None, "00000206")],
    "email/072": [("dmitri.ivanov@atlas.com", "Update on IT Systems Update Briefing", None, "00000412"), ("yuki.tanaka@atlas.com", "Update on IT Systems Update Briefing", None, "00000412")],
    "email/082": [("chenwei.zhang@atlas.com", "Task Update on Fix alignment issue in homepage", "Got it, thank you!", None)],
    "email/086": [("amir.ali@atlas.com", "Update on Risk Management Forum", "Got it, thank you!", None)],
    "multi_domain/051": [("fatima.khan@atlas.com", "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?", None)],
    "multi_domain/071": [("kofi.mensah@atlas.com", "Overdue tasks", "You have a few overdue tasks - can you update me on them?", None)],
    "multi_domain/096": [("jinsoo.kim@atlas.com", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?", None)],
}

NO_CHANGE = {
    "calendar/060", "calendar/078", "customer_relationship_manager/042",
    "customer_relationship_manager/063", "customer_relationship_manager/071",
    "customer_relationship_manager/077", "multi_domain/056", "multi_domain/089",
    "project_management/045", "project_management/058",
}


def _plain(value):
    if isinstance(value, dict) and value.get("$type") == "Timestamp":
        return value.get("value")
    return value


def _norm(value):
    return str(value).strip() if value is not None else ""


def _collection(pre, post, name, edits, new_specs, kind):
    a, b = pre[name], post[name]
    if set(a) != set(b) or a["columns"] != b["columns"]:
        return False
    expected = {k: dict(v) for k, v in a["seed"].items()}
    for key, update in edits.items():
        if key not in expected:
            return False
        if update is None:
            del expected[key]
        else:
            expected[key].update(update)
    if expected != b["seed"]:
        return False
    old_new = a["new"]
    new = b["new"]
    if not isinstance(old_new, list) or not isinstance(new, list) or new[:len(old_new)] != old_new:
        return False
    additions = new[len(old_new):]
    if len(additions) != len(new_specs):
        return False
    if kind == "event":
        def match(item, spec):
            name, attendee, start, minutes = spec
            return (_norm(item.get("event_name")).casefold() == name.casefold()
                    and _norm(item.get("participant_email")).casefold() == attendee
                    and _plain(item.get("event_start")) == start
                    and str(item.get("duration")) == str(minutes)
                    and set(item) <= {"event_id", "event_name", "participant_email", "event_start", "duration"})
    elif kind == "task":
        def match(item, spec):
            name, assignee, status, due, board = spec
            return (_norm(item.get("task_name")) == name
                    and _norm(item.get("assigned_to_email")).casefold() == assignee
                    and _norm(item.get("list_name")).casefold() == status.casefold()
                    and _plain(item.get("due_date")) == due
                    and _norm(item.get("board")).casefold() == board.casefold()
                    and set(item) <= {"task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"})
    else:
        def match(item, spec):
            recipient, subject, body, source = spec
            if set(item) - {"email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"}:
                return False
            if _norm(item.get("inbox/outbox")).casefold() != "outbox":
                return False
            if _norm(item.get("sender/recipient")).casefold() != recipient:
                return False
            if source:
                src = pre["emails"]["seed"].get(source)
                subject_text = _norm(item.get("subject"))
                if ":" in subject_text and subject_text.split(":", 1)[0].casefold() in {"fw", "fwd", "forwarded"}:
                    subject_text = subject_text.split(":", 1)[1].strip()
                if not src or subject_text.casefold() != subject.casefold():
                    return False
                forwarded = _norm(item.get("body"))
                original = _norm(src.get("body"))
                if not forwarded.endswith(original):
                    return False
                prefix = forwarded[:-len(original)] if original else forwarded
                return len(prefix) <= 100 and ">" not in prefix
            return (_norm(item.get("subject")) == subject and _norm(item.get("body")) == body)
    remaining = list(new_specs)
    for item in additions:
        if not isinstance(item, dict):
            return False
        found = next((i for i, spec in enumerate(remaining) if match(item, spec)), None)
        if found is None:
            return False
        remaining.pop(found)
    return not remaining


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the requested outcome and side effect limits hold."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
            return "FAIL"
        if task_id not in EDITS and task_id not in EVENTS and task_id not in TASKS and task_id not in MAIL and task_id not in NO_CHANGE:
            return "FAIL"
        if set(pre) != set(post) or set(pre) != {"analytics_data", "calendar_events", "crm_data", "directory_emails", "emails", "plots_data", "project_tasks"}:
            return "FAIL"
        for name in ("analytics_data", "directory_emails", "plots_data"):
            if pre[name] != post[name]:
                return "FAIL"
        for name, kind in (("calendar_events", "event"), ("crm_data", "crm"), ("emails", "mail"), ("project_tasks", "task")):
            edit_name, edits = EDITS.get(task_id, (None, {}))
            specs = (EVENTS if kind == "event" else MAIL if kind == "mail" else TASKS if kind == "task" else {}).get(task_id, [])
            if not _collection(pre, post, name, edits if name == edit_name else {}, specs, kind):
                return "FAIL"
        # The no-change conditional examples require evidence of an attempted
        # check, except for Santiago's task which has no active work at all.
        if task_id in NO_CHANGE and task_id != "project_management/058" and not trace:
            return "FAIL"
        if (task_id in EDITS or task_id in EVENTS or task_id in TASKS or task_id in MAIL) and not trace:
            return "FAIL"
        # A sent message cannot be unsent. Reject extra sends even when an
        # episode subsequently deletes the new outbox record.
        sent = [x for x in trace if isinstance(x, dict) and x.get("ok") is True and x.get("tool") in ("email.send_email", "email.reply_email", "email.forward_email")]
        if len(sent) > len(MAIL.get(task_id, [])):
            return "FAIL"
        tool_domains = {
            "calendar": ("calendar_events", "event_id"),
            "customer_relationship_manager": ("crm_data", "customer_id"),
            "email": ("emails", "email_id"),
            "project_management": ("project_tasks", "task_id"),
        }
        created = {name: 0 for name in tool_domains}
        changed_by_tool = set()
        for x in trace:
            if not isinstance(x, dict):
                return "FAIL"
            if x.get("ok") is not True:
                continue
            tool = x.get("tool")
            if not isinstance(tool, str) or "." not in tool:
                continue
            namespace, action = tool.split(".", 1)
            if namespace not in tool_domains:
                continue
            domain, id_field = tool_domains[namespace]
            args = x.get("args")
            if not isinstance(args, dict):
                return "FAIL"
            edit_name, edits = EDITS.get(task_id, (None, {}))
            allowed = edits if domain == edit_name else {}
            if action in ("delete_event", "delete_customer", "delete_email", "delete_task"):
                if allowed.get(args.get(id_field), "missing") is not None:
                    return "FAIL"
                changed_by_tool.add((domain, args.get(id_field)))
            elif action in ("create_event", "add_customer", "create_task", "send_email", "reply_email", "forward_email"):
                created[namespace] += 1
            elif action in ("update_event", "update_customer", "update_task"):
                key, field, value = args.get(id_field), args.get("field"), args.get("new_value")
                if key not in pre[domain]["seed"] or not isinstance(field, str):
                    return "FAIL"
                if field not in (allowed.get(key) or {}) and value != pre[domain]["seed"][key].get(field):
                    return "FAIL"
                if field in (allowed.get(key) or {}):
                    changed_by_tool.add((domain, key))
        if created["calendar"] != len(EVENTS.get(task_id, [])) or created["project_management"] != len(TASKS.get(task_id, [])):
            return "FAIL"
        if created["customer_relationship_manager"]:
            return "FAIL"
        if created["email"] != len(MAIL.get(task_id, [])):
            return "FAIL"
        edit_name, edits = EDITS.get(task_id, (None, {}))
        if any((edit_name, key) not in changed_by_tool for key in edits):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
