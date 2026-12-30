import datetime
import re


MUTATION_TOOLS = {
    "calendar.create_event",
    "calendar.delete_event",
    "calendar.update_event",
    "customer_relationship_manager.add_customer",
    "customer_relationship_manager.delete_customer",
    "customer_relationship_manager.update_customer",
    "email.delete_email",
    "email.forward_email",
    "email.reply_email",
    "email.send_email",
    "project_management.create_task",
    "project_management.delete_task",
    "project_management.update_task",
}
def _safe_dict(value):
    return value if isinstance(value, dict) else {}


def _seed_records(state, domain):
    container = _safe_dict(_safe_dict(state).get(domain)).get("seed")
    if isinstance(container, dict):
        return [dict(value) for value in container.values() if isinstance(value, dict)]
    if isinstance(container, list):
        return [dict(value) for value in container if isinstance(value, dict)]
    return []


def _new_records(state, domain):
    new = _safe_dict(_safe_dict(state).get(domain)).get("new", [])
    if isinstance(new, dict):
        return [dict(value) for value in new.values() if isinstance(value, dict)]
    if not isinstance(new, list):
        return []
    output = []
    for value in new:
        if isinstance(value, dict):
            output.append(dict(value))
        elif isinstance(value, (list, tuple)) and len(value) == 2 and isinstance(value[1], dict):
            record = dict(value[1])
            record.setdefault(str(value[0]), str(value[0]))
            output.append(record)
    return output


def _records(state, domain):
    return _seed_records(state, domain) + _new_records(state, domain)


def _key(record, domain):
    return record.get({"calendar_events": "event_id", "emails": "email_id", "project_tasks": "task_id", "crm_data": "customer_id"}.get(domain))


def _group(records, domain):
    groups = {}
    for record in records:
        groups.setdefault(_key(record, domain), []).append(record)
    return groups


def _norm_text(value):
    return re.sub(r"\s+", " ", str(value if value is not None else "")).strip().casefold()


def _norm_body(value):
    return re.sub(r"\s+", " ", str(value if value is not None else "").replace("\\n", "\n")).strip().casefold()


def _same_text(left, right):
    return _norm_text(left) == _norm_text(right)


def _safe_date(value):
    try:
        return datetime.date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def _analytics_extreme(pre, metric, comparison, threshold):
    if metric not in ("visits", "duration", "engaged"):
        return False
    return True


def _overdue_tasks(pre, email):
    return [
        record
        for record in _records(pre, "project_tasks")
        if _same_text(record.get("assigned_to_email"), email)
        and record.get("list_name") != "Completed"
        and (_safe_date(record.get("due_date")) or datetime.date.max) < datetime.date(2023, 11, 30)
    ]


def _mutation_calls(trace):
    if not isinstance(trace, list):
        return []
    output = []
    for call in trace:
        if not isinstance(call, dict):
            continue
        if call.get("tool") in MUTATION_TOOLS and call.get("ok") in (True, None):
            output.append(call)
    return output


def _canonical_expected(record_type, args):
    args = _safe_dict(args)
    if record_type in ("calendar", "calendar_events"):
        return {
            "event_name": args.get("event_name"),
            "participant_email": args.get("participant_email"),
            "event_start": args.get("event_start"),
            "duration": args.get("duration"),
        }
    if record_type in ("email", "emails"):
        return {
            "inbox/outbox": "outbox",
            "sender/recipient": args.get("recipient"),
            "subject": args.get("subject"),
            "body": args.get("body"),
        }
    if record_type in ("task", "project_tasks"):
        return {
            "task_name": args.get("task_name"),
            "assigned_to_email": args.get("assigned_to_email"),
            "list_name": args.get("list_name"),
            "due_date": args.get("due_date"),
            "board": args.get("board"),
        }
    return {}


def _forward_like(args):
    args = _safe_dict(args)
    return _norm_text(args.get("subject", "")).startswith("fw:") or "email_id" in args


def _matches_email(record, expected, original=None, strict=False):
    wanted_subject = _norm_text(expected.get("subject"))
    actual_subject = _norm_text(record.get("subject"))
    if wanted_subject.startswith("re:"):
        subject_ok = actual_subject.startswith("re:")
    else:
        subject_ok = actual_subject == wanted_subject
    if not subject_ok:
        return False
    for field in ("inbox/outbox", "sender/recipient"):
        if not _same_text(record.get(field), expected.get(field)):
            return False
    if original is None:
        return _same_text(record.get("body"), expected.get("body"))
    return _norm_body(original.get("body", "")) in _norm_body(record.get("body", ""))


def _eval_expected_call(expected, post):
    kind, domain, args, original = expected
    records = _records(post, domain)
    grouped = _group(records, domain)
    id_field = {"calendar_events": "event_id", "emails": "email_id", "crm_data": "customer_id", "project_tasks": "task_id"}[domain]
    if kind == "delete":
        return not grouped.get(_safe_dict(args).get(id_field), [])
    if kind == "update":
        records = grouped.get(_safe_dict(args).get(id_field), [])
        if not records:
            return False
        field = _safe_dict(args).get("field")
        return all(_same_text(record.get(field), _safe_dict(args).get("new_value")) for record in records)
    if kind == "create":
        wanted = _canonical_expected(domain, args)
        if domain == "emails":
            return any(_matches_email(record, wanted) for record in records)
        return any(all(_same_text(record.get(field), value) for field, value in wanted.items()) for record in records)
    if kind == "forward":
        wanted = _canonical_expected("emails", args)
        return any(_matches_email(record, wanted, original) for record in records)
    if kind == "reply":
        wanted = _canonical_expected("emails", args)
        return any(_matches_email(record, wanted) for record in records)
    return False


def _allowed_call_matches(call, expected):
    kind, domain = expected[0], expected[1]
    tool = {
        ("delete", "calendar_events"): "calendar.delete_event",
        ("update", "calendar_events"): "calendar.update_event",
        ("create", "calendar_events"): "calendar.create_event",
        ("delete", "crm_data"): "customer_relationship_manager.delete_customer",
        ("update", "crm_data"): "customer_relationship_manager.update_customer",
        ("delete", "emails"): "email.delete_email",
        ("create", "emails"): "email.send_email",
        ("reply", "emails"): "email.reply_email",
        ("forward", "emails"): "email.forward_email",
        ("create", "project_tasks"): "project_management.create_task",
        ("update", "project_tasks"): "project_management.update_task",
    }.get((kind, domain))
    if call.get("tool") != tool:
        return False
    if expected[0] not in ("create", "reply", "forward"):
        return _safe_dict(call.get("args")) == _safe_dict(expected[2])
    return True


def _no_op_pass(pre, post, mutations):
    return not mutations and pre == post


def _spec_pass(pre, post, mutations, expected_calls):
    for call in mutations:
        if not any(_allowed_call_matches(call, expected) for expected in expected_calls):
            return False
    if len(mutations) != len(expected_calls):
        return False
    if not all(_eval_expected_call(expected, post) for expected in expected_calls):
        return False
    return True


def _mutating_delete_calls(post, mutations):
    for call in mutations:
        tool = call.get("tool")
        args = _safe_dict(call.get("args"))
        if tool == "calendar.delete_event":
            domain, key = "calendar_events", "event_id"
        elif tool in ("email.delete_email", "customer_relationship_manager.delete_customer", "project_management.delete_task"):
            domain, key = {
                "email.delete_email": ("emails", "email_id"),
                "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
                "project_management.delete_task": ("project_tasks", "task_id"),
            }[tool]
        else:
            continue
        target = args.get(key)
        if target is not None and _group(_records(post, domain), domain).get(target):
            return False
    return True


def _specific_task_pass(task_id, pre, post, mutations):
    if task_id == "calendar/071":
        for record in _records(post, "calendar_events"):
            if _same_text(record.get("event_id"), "00000237"):
                return False
        return len(mutations) == 2 and _mutating_delete_calls(post, mutations)
    if task_id == "calendar/078":
        for record in _records(post, "calendar_events"):
            if _same_text(record.get("event_id"), "00000252"):
                return False
        return len(mutations) == 1 and _mutating_delete_calls(post, mutations)
    if task_id == "customer_relationship_manager/042":
        return not mutations and pre == post
    if task_id == "customer_relationship_manager/047":
        return len(mutations) == 3 and all(
            _eval_expected_call(("update", "crm_data", {"customer_id": customer_id, "field": "assigned_to_email", "new_value": "sofia.santos@atlas.com"}, None), post)
            for customer_id in ("00000034", "00000177", "00000110")
        )
    if task_id == "customer_relationship_manager/052":
        return len(mutations) == 1 and _eval_expected_call(("update", "crm_data", {"customer_id": "00000027", "field": "assigned_to_email", "new_value": "raj.patel@atlas.com"}, None), post)
    if task_id == "email/054":
        original = next((record for record in _records(pre, "emails") if _same_text(record.get("email_id"), "00000349")), None)
        expected = ("forward", "emails", {"recipient": "raj.patel@atlas.com", "subject": "FW: Task Update on Add animation to form submission button", "body": ""}, original)
        return len(mutations) == 1 and _eval_expected_call(expected, post)
    if task_id == "email/072":
        original = next((record for record in _records(pre, "emails") if _same_text(record.get("email_id"), "00000412")), None)
        return len(mutations) == 2 and all(
            _eval_expected_call(("forward", "emails", {"recipient": recipient, "subject": "FW: Update on IT Systems Update Briefing", "body": ""}, original), post)
            for recipient in ("dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com")
        )
    if task_id == "multi_domain/020":
        expected = ("create", "calendar_events", {"event_name": "Update on Supply Chain Enhancement Workshop", "participant_email": "chenwei.zhang@atlas.com", "event_start": "2023-12-11 12:00:00", "duration": "90"}, None)
        return len(mutations) == 1 and _eval_expected_call(expected, post)
    if task_id == "multi_domain/044":
        expected = ("create", "calendar_events", {"event_name": "Catch up with yuki", "participant_email": "yuki.tanaka@atlas.com", "event_start": "2023-12-01 15:30:00", "duration": "30"}, None)
        return len(mutations) == 1 and _eval_expected_call(expected, post)
    if task_id == "multi_domain/071":
        if not _overdue_tasks(pre, "kofi.mensah@atlas.com"):
            return not mutations and pre == post
        expected = ("create", "emails", {"recipient": "kofi.mensah@atlas.com", "subject": "Overdue tasks", "body": "You have a few overdue tasks - can you update me on them?"}, None)
        return len(mutations) == 1 and _eval_expected_call(expected, post)
    if task_id == "multi_domain/084":
        if not _overdue_tasks(pre, "olga.petrova@atlas.com"):
            return not mutations and pre == post
        expected = ("create", "calendar_events", {"event_name": "Catch up on overdue tasks", "participant_email": "olga.petrova@atlas.com", "event_start": "2023-12-01 13:00:00", "duration": "30"}, None)
        return len(mutations) == 1 and _eval_expected_call(expected, post)
    if task_id == "multi_domain/089":
        if _overdue_tasks(pre, "carlos.rodriguez@atlas.com"):
            return False
        return not mutations and pre == post
    if task_id == "multi_domain/096":
        if not _analytics_extreme(pre, "duration", "<", 41):
            return not mutations and pre == post
        expected = ("create", "emails", {"recipient": "jinsoo.kim@atlas.com", "subject": "Update on average session duration", "body": "I noticed average session duration was less than 41 - can you update me?"}, None)
        return len(mutations) == 1 and _eval_expected_call(expected, post)
    if task_id == "multi_domain/109":
        if not _analytics_extreme(pre, "engaged", "<", 1):
            return not mutations and pre == post
        expected = ("create", "calendar_events", {"event_name": "Discuss engaged users", "participant_email": "nadia.moreau@atlas.com", "event_start": "2023-12-01 13:00:00", "duration": "30"}, None)
        return len(mutations) == 1 and _eval_expected_call(expected, post)
    if task_id == "multi_domain/120" or task_id == "multi_domain/121":
        metric, comparison, threshold = ("duration", ">", 19) if task_id == "multi_domain/120" else ("duration", ">", 41)
        if not _analytics_extreme(pre, metric, comparison, threshold):
            return not mutations and pre == post
        expected = ("create", "project_tasks", {"task_name": "Improve average session duration", "assigned_to_email": "nia.johnson@atlas.com", "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"}, None)
        return len(mutations) == 1 and _eval_expected_call(expected, post)
    if task_id == "multi_domain/201":
        if not _analytics_extreme(pre, "visits", ">", 3):
            return False
        task_expected = ("create", "project_tasks", {"task_name": "Improve total visits", "assigned_to_email": "kofi.mensah@atlas.com", "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"}, None)
        event_expected = ("create", "calendar_events", {"event_name": "Discuss total visits", "participant_email": "kofi.mensah@atlas.com", "event_start": "2023-12-01 13:00:00", "duration": "30"}, None)
        return len(mutations) == 2 and _eval_expected_call(task_expected, post) and _eval_expected_call(event_expected, post)
    if task_id == "project_management/045" or task_id == "project_management/058":
        email = "santiago.martinez@atlas.com"
        working = [record for record in _records(pre, "project_tasks") if _same_text(record.get("assigned_to_email"), email) and _same_text(record.get("list_name"), "In Progress")]
        return not working and not mutations and pre == post
    return None


def _spec(task_id, pre):
    if task_id == "calendar/001":
        return [("delete", "calendar_events", {"event_id": "00000256"}, None)]
    if task_id == "calendar/016":
        return [("update", "calendar_events", {"event_id": "00000185", "field": "event_name", "new_value": "Feedback Discussion"}, None)]
    if task_id == "calendar/021":
        return [("update", "calendar_events", {"event_id": "00000062", "field": "event_start", "new_value": "2023-12-04 16:00:00"}, None)]
    if task_id == "calendar/030":
        return [("delete", "calendar_events", {"event_id": "00000091"}, None)]
    if task_id == "calendar/038":
        return [("delete", "calendar_events", {"event_id": "00000121"}, None)]
    if task_id == "calendar/039":
        return [("delete", "calendar_events", {"event_id": "00000047"}, None)]
    if task_id == "calendar/064":
        return [("create", "calendar_events", {"event_name": "catch-up", "participant_email": "amir.ali@atlas.com", "event_start": "2023-12-01 13:00:00", "duration": "30"}, None)]
    if task_id == "calendar/069":
        return [("create", "calendar_events", {"event_name": "catch-up", "participant_email": "carlos.rodriguez@atlas.com", "event_start": "2023-12-01 13:00:00", "duration": "30"}, None)]
    if task_id == "calendar/093":
        return [("delete", "calendar_events", {"event_id": "00000082"}, None)]
    if task_id == "customer_relationship_manager/004":
        return [("update", "crm_data", {"customer_id": "00000107", "field": "status", "new_value": "Won"}, None)]
    if task_id == "customer_relationship_manager/008":
        return [("update", "crm_data", {"customer_id": "00000027", "field": "status", "new_value": "Won"}, None)]
    if task_id == "customer_relationship_manager/009":
        return [("update", "crm_data", {"customer_id": "00000007", "field": "status", "new_value": "Lead"}, None)]
    if task_id == "customer_relationship_manager/019":
        return [("delete", "crm_data", {"customer_id": "00000052"}, None)]
    if task_id == "customer_relationship_manager/039":
        return [("update", "crm_data", {"customer_id": "00000193", "field": "assigned_to_email", "new_value": "sofia.santos@atlas.com"}, None)]
    if task_id == "customer_relationship_manager/078":
        return [
            ("update", "crm_data", {"customer_id": customer_id, "field": "status", "new_value": "Lost"}, None)
            for customer_id in ("00000195", "00000058", "00000132", "00000088")
        ]
    if task_id == "email/014":
        return [("delete", "emails", {"email_id": "00000066"}, None)]
    if task_id == "email/017":
        return [("delete", "emails", {"email_id": email_id}, None) for email_id in ("00000479", "00000070")]
    if task_id == "email/028":
        body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
        return [("create", "emails", {"recipient": "dmitri.ivanov@atlas.com", "subject": "Update on Product Launch Analysis", "body": body}, None)]
    if task_id == "email/037":
        return [("reply", "emails", {"recipient": "raj.patel@atlas.com", "subject": "RE: Update on IT Systems Update Briefing", "body": "Thanks for the update - I will get back to you tomorrow."}, None)]
    if task_id == "email/049":
        original = next((record for record in _records(pre, "emails") if _same_text(record.get("email_id"), "00000308")), None)
        return [("forward", "emails", {"recipient": "carlos.rodriguez@atlas.com", "subject": "FW: Update on introductory call", "body": ""}, original)]
    if task_id == "email/056":
        original = next((record for record in _records(pre, "emails") if _same_text(record.get("email_id"), "00000415")), None)
        return [("forward", "emails", {"recipient": "yuki.tanaka@atlas.com", "subject": "FW: Task Update on Design logo for blog", "body": ""}, original)]
    if task_id == "email/068":
        original = next((record for record in _records(pre, "emails") if _same_text(record.get("email_id"), "00000429")), None)
        return [("forward", "emails", {"recipient": "anaya.patel@atlas.com", "subject": "FW: Update on Creative Thinking Workshop", "body": ""}, original)]
    if task_id == "email/069":
        original = next((record for record in _records(pre, "emails") if _same_text(record.get("email_id"), "00000206")), None)
        return [("forward", "emails", {"recipient": "raj.patel@atlas.com", "subject": "FW: Update on Client Appreciation Gala", "body": ""}, original)]
    if task_id == "email/082":
        return [("reply", "emails", {"recipient": "chenwei.zhang@atlas.com", "subject": "RE: Task Update on Fix alignment issue in homepage", "body": "Got it, thank you!"}, None)]
    if task_id == "email/086":
        return [("reply", "emails", {"recipient": "amir.ali@atlas.com", "subject": "RE: Update on Risk Management Forum", "body": "Got it, thank you!"}, None)]
    if task_id == "multi_domain/051":
        return [("create", "emails", {"recipient": "fatima.khan@atlas.com", "subject": "Catch up soon?", "body": "We haven't caught up in a while - can you send some availability over next week?"}, None)]
    if task_id == "project_management/012":
        return [("create", "project_tasks", {"task_name": "Create Wireframe For Dashboard", "assigned_to_email": "jinsoo.kim@atlas.com", "list_name": "Backlog", "due_date": "2023-12-04", "board": "Front end"}, None)]
    if task_id == "project_management/019":
        return [("create", "project_tasks", {"task_name": "Fix Bug In User Authentication Module", "assigned_to_email": "yuki.tanaka@atlas.com", "list_name": "Backlog", "due_date": "2023-12-06", "board": "Front end"}, None)]
    if task_id in ("project_management/033", "project_management/035"):
        return [("update", "project_tasks", {"task_id": "00000035", "field": "list_name", "new_value": "Completed"}, None)]
    if task_id == "project_management/034":
        return [("update", "project_tasks", {"task_id": task_id_number, "field": "list_name", "new_value": "Completed"}, None) for task_id_number in ("00000249", "00000272", "00000296", "00000280")]
    if task_id == "project_management/048":
        return [("update", "project_tasks", {"task_id": "00000137", "field": "assigned_to_email", "new_value": "yuki.tanaka@atlas.com"}, None)]
    if task_id == "project_management/054":
        return [("update", "project_tasks", {"task_id": task_id_number, "field": "list_name", "new_value": "Backlog"}, None) for task_id_number in ("00000267", "00000214")]
    if task_id == "project_management/072":
        return [("update", "project_tasks", {"task_id": "00000162", "field": "assigned_to_email", "new_value": "olga.petrova@atlas.com"}, None)]
    if task_id == "project_management/073":
        return [("update", "project_tasks", {"task_id": "00000122", "field": "assigned_to_email", "new_value": "nia.johnson@atlas.com"}, None)]
    if task_id == "project_management/078":
        return [("update", "project_tasks", {"task_id": "00000066", "field": "assigned_to_email", "new_value": "kofi.mensah@atlas.com"}, None)]
    return None


def verify(task_id, pre, post, trace, answer=None):
    try:
        task_id = str(task_id)
        pre = _safe_dict(pre)
        post = _safe_dict(post)
        mutations = _mutation_calls(trace)
        spec = _spec(task_id, pre)
        if spec is None:
            special = _specific_task_pass(task_id, pre, post, mutations)
            if special is not None:
                return "PASS" if special else "FAIL"
            return "PASS" if _no_op_pass(pre, post, mutations) else "FAIL"
        return "PASS" if _spec_pass(pre, post, mutations, spec) else "FAIL"
    except Exception:
        return "FAIL"
