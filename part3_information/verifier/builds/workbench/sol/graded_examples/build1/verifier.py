"""Verifier for the fixed workplace evaluation tasks.

The state is authoritative for final effects; the trace establishes that the
effects were actually produced by the agent's tools.
"""

from __future__ import annotations

NOW = "2023-11-30 00:00:00"
DOMAINS = ("calendar_events", "crm_data", "emails", "project_tasks")
MUTATORS = {
    "analytics.create_plot",
    "calendar.create_event", "calendar.delete_event", "calendar.update_event",
    "customer_relationship_manager.add_customer",
    "customer_relationship_manager.delete_customer",
    "customer_relationship_manager.update_customer",
    "email.delete_email", "email.forward_email", "email.reply_email", "email.send_email",
    "project_management.create_task", "project_management.delete_task",
    "project_management.update_task",
}
PREFIX = {
    "calendar_events": "calendar",
    "crm_data": "customer_relationship_manager",
    "emails": "email",
    "project_tasks": "project_management",
}
ID_FIELD = {
    "calendar_events": "event_id", "crm_data": "customer_id",
    "emails": "email_id", "project_tasks": "task_id",
}

# Only the requested field of an existing row may change.
UPDATES = {
    "calendar/016": ("calendar_events", {"00000185": ("event_name", "feedback discussion")}),
    "calendar/021": ("calendar_events", {"00000062": ("event_start", "2023-12-04 16:00:00")}),
    "customer_relationship_manager/004": ("crm_data", {"00000107": ("status", "Won")}),
    "customer_relationship_manager/008": ("crm_data", {"00000027": ("status", "Won")}),
    "customer_relationship_manager/009": ("crm_data", {"00000007": ("status", "Lead")}),
    "customer_relationship_manager/039": ("crm_data", {"00000193": ("assigned_to_email", "sofia.santos@atlas.com")}),
    "customer_relationship_manager/047": ("crm_data", {i: ("assigned_to_email", "sofia.santos@atlas.com") for i in ("00000034", "00000110", "00000177")}),
    "customer_relationship_manager/052": ("crm_data", {"00000027": ("assigned_to_email", "raj.patel@atlas.com")}),
    "customer_relationship_manager/078": ("crm_data", {i: ("status", "Lost") for i in ("00000058", "00000088", "00000132", "00000195")}),
    "project_management/033": ("project_tasks", {"00000035": ("list_name", "Completed")}),
    "project_management/034": ("project_tasks", {i: ("list_name", "Completed") for i in ("00000249", "00000272", "00000280", "00000296")}),
    "project_management/035": ("project_tasks", {"00000035": ("list_name", "Completed")}),
    "project_management/048": ("project_tasks", {"00000137": ("assigned_to_email", "yuki.tanaka@atlas.com")}),
    "project_management/054": ("project_tasks", {i: ("list_name", "Backlog") for i in ("00000214", "00000267")}),
    "project_management/072": ("project_tasks", {"00000162": ("assigned_to_email", "olga.petrova@atlas.com")}),
    "project_management/073": ("project_tasks", {"00000122": ("assigned_to_email", "nia.johnson@atlas.com")}),
    "project_management/078": ("project_tasks", {"00000066": ("assigned_to_email", "kofi.mensah@atlas.com")}),
}

DELETES = {
    "calendar/001": ("calendar_events", ("00000256",)),
    "calendar/030": ("calendar_events", ("00000091",)),
    "calendar/038": ("calendar_events", ("00000121",)),
    "calendar/039": ("calendar_events", ("00000047",)),
    "calendar/071": ("calendar_events", ("00000091", "00000165")),
    "calendar/093": ("calendar_events", ("00000082",)),
    "customer_relationship_manager/019": ("crm_data", ("00000052",)),
    "email/014": ("emails", ("00000066",)),
    "email/017": ("emails", ("00000070", "00000479")),
}


def event(name, who, when, minutes):
    return {"event_name": name, "participant_email": who,
            "event_start": when, "duration": str(minutes)}


def project(name, who, due):
    return {"task_name": name, "assigned_to_email": who,
            "list_name": "Backlog", "due_date": due, "board": "Front end"}


CREATES = {
    "calendar/064": ("calendar_events", [event("catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", 30)]),
    "calendar/069": ("calendar_events", [event("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", 30)]),
    "multi_domain/020": ("calendar_events", [event("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", 90)]),
    "multi_domain/044": ("calendar_events", [event("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", 30)]),
    "multi_domain/084": ("calendar_events", [event("Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00", 30)]),
    "multi_domain/109": ("calendar_events", [event("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", 30)]),
    "multi_domain/201": ("calendar_events", [event("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", 30)]),
    "multi_domain/120": ("project_tasks", [project("Improve average session duration", "nia.johnson@atlas.com", "2023-12-08")]),
    "multi_domain/121": ("project_tasks", [project("Improve average session duration", "nia.johnson@atlas.com", "2023-12-08")]),
    "project_management/012": ("project_tasks", [project("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04")]),
    "project_management/019": ("project_tasks", [project("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06")]),
}
CREATES["multi_domain/201"] = [CREATES["multi_domain/201"],
                               ("project_tasks", [project("Improve total visits", "kofi.mensah@atlas.com", "2023-12-08")])]

# (recipient, subject, body or source message ID). For forwards, source is the
# original inbox email. A new outbox row does not itself record that source.
EMAILS = {
    "email/028": [("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
                   "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam", None)],
    "email/037": [("raj.patel@atlas.com", "Update on IT Systems Update Briefing",
                   "Thanks for the update - I will get back to you tomorrow.", "00000001")],
    "email/049": [("carlos.rodriguez@atlas.com", "Update on introductory call", None, "00000308")],
    "email/054": [("raj.patel@atlas.com", "Task Update on Add animation to form submission button", None, "00000349")],
    "email/056": [("yuki.tanaka@atlas.com", "Task Update on Design logo for blog", None, "00000415")],
    "email/068": [("anaya.patel@atlas.com", "Update on Creative Thinking Workshop", None, "00000429")],
    "email/069": [("raj.patel@atlas.com", "Update on Client Appreciation Gala", None, "00000206")],
    "email/072": [("dmitri.ivanov@atlas.com", "Update on IT Systems Update Briefing", None, "00000412"),
                  ("yuki.tanaka@atlas.com", "Update on IT Systems Update Briefing", None, "00000412")],
    "email/082": [("chenwei.zhang@atlas.com", "Task Update on Fix alignment issue in homepage", "Got it, thank you!", "00000211")],
    "email/086": [("amir.ali@atlas.com", "Update on Risk Management Forum", "Got it, thank you!", "00000188")],
    "multi_domain/051": [("fatima.khan@atlas.com", "Catch up soon?",
                          "We haven't caught up in a while - can you send some availability over next week?", None)],
    "multi_domain/071": [("kofi.mensah@atlas.com", "Overdue tasks",
                          "You have a few overdue tasks - can you update me on them?", None)],
    "multi_domain/096": [("jinsoo.kim@atlas.com", "Update on average session duration",
                          "I noticed average session duration was less than 41 - can you update me?", None)],
}

NO_CHANGE = {
    "calendar/060", "calendar/078", "customer_relationship_manager/042",
    "customer_relationship_manager/063", "customer_relationship_manager/071",
    "customer_relationship_manager/077", "multi_domain/056", "multi_domain/089",
    "project_management/045", "project_management/058",
}
TASKS = set(UPDATES) | set(DELETES) | set(CREATES) | set(EMAILS) | NO_CHANGE


def eq(field, actual, expected):
    if not isinstance(actual, str) or not isinstance(expected, str):
        return False
    if field in ("participant_email", "assigned_to_email", "sender/recipient", "recipient"):
        return actual.strip().casefold() == expected.strip().casefold()
    if field == "duration":
        try:
            return int(actual) == int(expected)
        except ValueError:
            return False
    if field in ("event_name", "task_name", "subject", "body"):
        return actual.strip() == expected.strip()
    return actual == expected


def create_specs(task_id):
    spec = CREATES.get(task_id, [])
    if isinstance(spec, tuple):
        return [spec]
    return spec


def added(pre, post, domain):
    a, b = pre[domain]["new"], post[domain]["new"]
    if not isinstance(a, list) or not isinstance(b, list) or b[:len(a)] != a:
        raise ValueError("existing new records changed")
    return b[len(a):]


def email_content(pre, row, spec):
    recipient, subject, body, source_id = spec
    if row.get("inbox/outbox") != "outbox" or not eq("sender/recipient", row.get("sender/recipient"), recipient):
        return False
    actual_subject = row.get("subject")
    if not isinstance(actual_subject, str):
        return False
    actual_subject = actual_subject.strip()
    if body is None:  # Forward: ordinary FW/Fwd prefix and complete original content.
        if actual_subject.lower().startswith("fw:"):
            actual_subject = actual_subject[3:].strip()
        elif actual_subject.lower().startswith("fwd:"):
            actual_subject = actual_subject[4:].strip()
        else:
            return False
        original = pre["emails"]["seed"].get(source_id)
        if not isinstance(original, dict) or actual_subject != original.get("subject"):
            return False
        actual_body = row.get("body")
        original_body = original.get("body")
        if not isinstance(actual_body, str) or not isinstance(original_body, str):
            return False
        # A forwarding header or short preface is fine; a second quoted
        # message before the source content is not.
        pos = actual_body.find(original_body)
        preface = actual_body[:pos] if pos >= 0 else ""
        header = any(mark in preface.casefold() for mark in ("forwarded", "from:", "fyi", "please see"))
        if (pos < 0 or len(preface) > 500 or (len(preface) > 100 and not header)
                or any(line.lstrip().startswith(">") for line in preface.splitlines())
                or actual_body[pos + len(original_body):].strip()):
            return False
    else:
        if actual_subject != subject or not eq("body", row.get("body"), body):
            return False
    stamp = row.get("sent_datetime")
    if isinstance(stamp, dict):
        stamp = stamp.get("value")
    return isinstance(stamp, str) and stamp[:10] == NOW[:10]


def state_ok(task_id, pre, post):
    if set(pre) != set(post) or not set(DOMAINS).issubset(pre):
        return False
    for key in pre:
        if key not in DOMAINS and pre[key] != post[key]:
            return False
    for domain in DOMAINS:
        a, b = pre[domain], post[domain]
        if not isinstance(a, dict) or not isinstance(b, dict) or set(a) != set(b) or a.get("columns") != b.get("columns"):
            return False
        old, new = a.get("seed"), b.get("seed")
        if not isinstance(old, dict) or not isinstance(new, dict):
            return False
        updates = UPDATES.get(task_id)
        changes = updates[1] if updates and updates[0] == domain else {}
        deletes = DELETES.get(task_id)
        removed = set(deletes[1]) if deletes and deletes[0] == domain else set()
        if set(old) - set(new) != removed or set(new) - set(old):
            return False
        if not removed.issubset(old):
            return False
        for id_, old_row in old.items():
            if id_ in removed:
                continue
            new_row = new[id_]
            if id_ in changes:
                field, value = changes[id_]
                if not isinstance(old_row, dict) or not isinstance(new_row, dict):
                    return False
                if {k: v for k, v in old_row.items() if k != field} != {k: v for k, v in new_row.items() if k != field}:
                    return False
                if not eq(field, new_row.get(field), value):
                    return False
            elif old_row != new_row:
                return False
        for id_ in changes:
            if id_ not in old:
                return False
        rows = added(pre, post, domain)
        specifications = [row for d, group in create_specs(task_id) if d == domain for row in group]
        if domain == "emails":
            specs = EMAILS.get(task_id, [])
            if len(rows) != len(specs):
                return False
            remaining = specs.copy()
            for row in rows:
                match = next((spec for spec in remaining if email_content(pre, row, spec)), None)
                if match is None:
                    return False
                remaining.remove(match)
        else:
            if len(rows) != len(specifications):
                return False
            remaining = specifications.copy()
            for row in rows:
                if not isinstance(row, dict):
                    return False
                # A generated ID on a new record is optional.
                clean = {k: v for k, v in row.items() if k != ID_FIELD[domain]}
                match = next((spec for spec in remaining if set(clean) == set(spec) and all(eq(k, clean[k], v) for k, v in spec.items())), None)
                if match is None:
                    return False
                remaining.remove(match)
    return True


def trace_ok(task_id, pre, trace):
    expected = []
    if task_id in UPDATES:
        domain, changes = UPDATES[task_id]
        expected.extend((PREFIX[domain] + ".update_" + ID_FIELD[domain].split("_")[0], id_, field, value)
                        for id_, (field, value) in changes.items())
    if task_id in DELETES:
        domain, ids = DELETES[task_id]
        expected.extend((PREFIX[domain] + ".delete_" + ID_FIELD[domain].split("_")[0], id_, None, None)
                        for id_ in ids)
    for domain, records in create_specs(task_id):
        expected.extend((PREFIX[domain] + ".create_" + ID_FIELD[domain].split("_")[0], None, None, row)
                        for row in records)
    for spec in EMAILS.get(task_id, []):
        expected.append(("email.outbound", None, None, spec))
    matched = [False] * len(expected)
    for item in trace:
        if not isinstance(item, dict) or not isinstance(item.get("tool"), str) or not isinstance(item.get("args"), dict):
            return False
        tool, args = item["tool"], item["args"]
        if not item.get("ok") or tool not in MUTATORS:
            continue
        if tool == "analytics.create_plot":
            return False
        found = None
        for i, (operation, id_, field, value) in enumerate(expected):
            if matched[i]:
                continue
            if operation == "email.outbound":
                if tool not in ("email.send_email", "email.reply_email", "email.forward_email"):
                    continue
                recipient, subject, body, source_id = value
                if tool == "email.forward_email":
                    good = body is None and args.get("email_id") == source_id and eq("recipient", args.get("recipient"), recipient)
                elif tool == "email.reply_email":
                    good = body is not None and source_id is not None and args.get("email_id") == source_id and eq("body", args.get("body"), body)
                else:
                    good = eq("recipient", args.get("recipient"), recipient) and isinstance(args.get("subject"), str)
                    if good and body is None:
                        s = args["subject"].strip()
                        good = (s.lower().startswith("fw:") and s[3:].strip() == subject) or (s.lower().startswith("fwd:") and s[4:].strip() == subject)
                        original = pre["emails"]["seed"][source_id]["body"]
                        good = good and isinstance(args.get("body"), str) and original in args["body"]
                    elif good:
                        good = eq("subject", args.get("subject"), subject) and eq("body", args.get("body"), body)
            elif tool != operation:
                continue
            elif ".update_" in operation:
                domain = next(d for d in DOMAINS if PREFIX[d] == operation.split(".")[0])
                good = args.get(ID_FIELD[domain]) == id_ and args.get("field") == field and eq(field, args.get("new_value"), value)
            elif ".delete_" in operation:
                domain = next(d for d in DOMAINS if PREFIX[d] == operation.split(".")[0])
                good = args.get(ID_FIELD[domain]) == id_
            else:
                good = all(eq(k, args.get(k), v) for k, v in value.items())
            if good:
                found = i
                break
        if found is not None:
            matched[found] = True
            continue
        # Corrections to the same requested field are acceptable when the
        # last successful update leaves it at the requested value.
        if ".update_" in tool:
            corrected = False
            for i, (operation, id_, field, value) in enumerate(expected):
                domain = next((d for d in DOMAINS if tool.startswith(PREFIX[d] + ".")), None)
                if domain and operation == tool and args.get(ID_FIELD[domain]) == id_ and args.get("field") == field:
                    matched[i] = eq(field, args.get("new_value"), value)
                    corrected = True
                    break
            if corrected:
                continue
        # A successful update to an already held value is harmless; deletions,
        # creations, and changed values always need a requested effect.
        if ".update_" in tool:
            domain = next((d for d in DOMAINS if tool.startswith(PREFIX[d] + ".")), None)
            if domain:
                row = pre[domain]["seed"].get(args.get(ID_FIELD[domain]))
                if isinstance(row, dict) and args.get("field") in row and eq(args["field"], args.get("new_value"), row[args["field"]]):
                    continue
        return False
    return all(matched)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS only for a complete, supported and side effect free outcome."""
    try:
        if task_id not in TASKS or not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
            return "FAIL"
        if answer is not None and not isinstance(answer, str):
            return "FAIL"
        return "PASS" if state_ok(task_id, pre, post) and trace_ok(task_id, pre, trace) else "FAIL"
    except Exception:
        return "FAIL"
