import copy
import json


NOW = "2023-11-30 00:00:00"
SENT_DATETIME = {"$type": "Timestamp", "value": NOW}

PERSON_EMAIL = {
    "akira": "akira.sato@atlas.com",
    "amir": "amir.ali@atlas.com",
    "anaya": "anaya.patel@atlas.com",
    "carlos": "carlos.rodriguez@atlas.com",
    "chenwei": "chenwei.zhang@atlas.com",
    "dmitri": "dmitri.ivanov@atlas.com",
    "fatima": "fatima.khan@atlas.com",
    "jinsoo": "jinsoo.kim@atlas.com",
    "kofi": "kofi.mensah@atlas.com",
    "lena": "lena.schmidt@atlas.com",
    "nadia": "nadia.moreau@atlas.com",
    "olga": "olga.petrova@atlas.com",
    "raj": "raj.patel@atlas.com",
    "sofia": "sofia.santos@atlas.com",
    "yuki": "yuki.tanaka@atlas.com",
}

EMAIL_SOURCE = {
    "email/037": "00000001",
    "email/049": "00000308",
    "email/054": "00000349",
    "email/056": "00000415",
    "email/068": "00000429",
    "email/069": "00000206",
    "email/072": "00000412",
    "email/082": "00000211",
    "email/086": "00000188",
    "multi_domain/020": "00000452",
}

EMAIL_DELETES = {
    "email/014": {"00000066"},
    "email/017": {"00000070", "00000479"},
}

TABLE_DELETE = {
    "calendar/001": {"calendar_events": {"00000256"}},
    "calendar/030": {"calendar_events": {"00000091"}},
    "calendar/038": {"calendar_events": {"00000121"}},
    "calendar/039": {"calendar_events": {"00000047"}},
    "calendar/071": {"calendar_events": {"00000165", "00000091"}},
    "calendar/093": {"calendar_events": {"00000082"}},
    "customer_relationship_manager/019": {"crm_data": {"00000052"}},
}

LOOSE_TEXT = {
    "calendar/016": {"calendar_events": {"seed": {"00000185": {"event_name"}}, "new": set()}},
    "project_management/012": {"project_tasks": {"seed": {}, "new": {"task_name"}}},
    "project_management/019": {"project_tasks": {"seed": {}, "new": {"task_name"}}},
}

TRIM_TEXT = {
    "calendar/064": {"calendar_events": {"new": {"event_name"}}},
    "calendar/069": {"calendar_events": {"new": {"event_name"}}},
    "multi_domain/020": {"calendar_events": {"new": {"event_name"}}},
    "multi_domain/044": {"calendar_events": {"new": {"event_name"}}},
    "multi_domain/084": {"calendar_events": {"new": {"event_name"}}},
    "multi_domain/109": {"calendar_events": {"new": {"event_name"}}},
    "multi_domain/201": {"calendar_events": {"new": {"event_name"}}},
}


def _new_event(event_name, participant_email, event_start, duration):
    return {
        "event_name": event_name,
        "participant_email": participant_email.lower(),
        "event_start": event_start,
        "duration": duration,
    }


def _new_task(task_name, assigned_to_email, due_date):
    return {
        "task_name": task_name,
        "assigned_to_email": assigned_to_email.lower(),
        "list_name": "Backlog",
        "due_date": due_date,
        "board": "Front end",
    }


def _email_operation(kind, recipient, subject, body, source_id=None):
    return {
        "kind": kind,
        "recipient": recipient.lower(),
        "subject": subject,
        "body": body,
        "source_id": source_id,
    }


def _task_plan(task_id):
    email_operations = []
    pm_create = None
    pm_due_variants = False

    if task_id in TABLE_DELETE:
        return None
    if task_id in EMAIL_DELETES:
        return None

    if task_id == "calendar/016":
        return ("calendar_events", "00000185", "event_name", "feedback discussion")
    if task_id == "calendar/021":
        return ("calendar_events", "00000062", "event_start", "2023-12-04 16:00:00")

    if task_id == "calendar/064":
        return ("calendar_events", _new_event("catch-up", PERSON_EMAIL["amir"], "2023-12-01 12:00:00", "30"))
    if task_id == "calendar/069":
        return ("calendar_events", _new_event("catch-up", PERSON_EMAIL["carlos"], "2023-12-01 12:00:00", "30"))

    if task_id == "customer_relationship_manager/004":
        return ("crm_data", "00000107", "status", "Won")
    if task_id == "customer_relationship_manager/008":
        return ("crm_data", "00000027", "status", "Won")
    if task_id == "customer_relationship_manager/009":
        return ("crm_data", "00000007", "status", "Lead")
    if task_id == "customer_relationship_manager/039":
        return ("crm_data", "00000193", "assigned_to_email", PERSON_EMAIL["sofia"])
    if task_id == "customer_relationship_manager/047":
        return ("crm_data", ["00000034", "00000110", "00000177"], "assigned_to_email", PERSON_EMAIL["sofia"])
    if task_id == "customer_relationship_manager/052":
        return ("crm_data", "00000027", "assigned_to_email", PERSON_EMAIL["raj"])
    if task_id == "customer_relationship_manager/078":
        return ("crm_data", ["00000058", "00000088", "00000132", "00000195"], "status", "Lost")

    if task_id == "email/028":
        email_operations = [
            _email_operation(
                "send",
                PERSON_EMAIL["dmitri"],
                "Update on Product Launch Analysis",
                "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
            )
        ]
    elif task_id == "email/037":
        email_operations = [
            _email_operation(
                "reply",
                PERSON_EMAIL["raj"],
                "Update on IT Systems Update Briefing",
                "Thanks for the update - I will get back to you tomorrow.",
                EMAIL_SOURCE["email/037"],
            )
        ]
    elif task_id == "email/049":
        email_operations = [
            _email_operation("forward", PERSON_EMAIL["carlos"], None, None, EMAIL_SOURCE["email/049"])
        ]
    elif task_id == "email/054":
        email_operations = [
            _email_operation("forward", PERSON_EMAIL["raj"], None, None, EMAIL_SOURCE["email/054"])
        ]
    elif task_id == "email/056":
        email_operations = [
            _email_operation("forward", PERSON_EMAIL["yuki"], None, None, EMAIL_SOURCE["email/056"])
        ]
    elif task_id == "email/068":
        email_operations = [
            _email_operation("forward", PERSON_EMAIL["anaya"], None, None, EMAIL_SOURCE["email/068"])
        ]
    elif task_id == "email/069":
        email_operations = [
            _email_operation("forward", PERSON_EMAIL["raj"], None, None, EMAIL_SOURCE["email/069"])
        ]
    elif task_id == "email/072":
        email_operations = [
            _email_operation("forward", PERSON_EMAIL["dmitri"], None, None, EMAIL_SOURCE["email/072"]),
            _email_operation("forward", PERSON_EMAIL["yuki"], None, None, EMAIL_SOURCE["email/072"]),
        ]
    elif task_id == "email/082":
        email_operations = [
            _email_operation("reply", PERSON_EMAIL["chenwei"], "Task Update on Fix alignment issue in homepage", "Got it, thank you!", EMAIL_SOURCE["email/082"])
        ]
    elif task_id == "email/086":
        email_operations = [
            _email_operation("reply", PERSON_EMAIL["amir"], "Update on Risk Management Forum", "Got it, thank you!", EMAIL_SOURCE["email/086"])
        ]

    elif task_id == "multi_domain/020":
        return ("calendar_events", _new_event("Update on Supply Chain Enhancement Workshop", PERSON_EMAIL["chenwei"], "2023-12-11 12:00:00", "90"))
    elif task_id == "multi_domain/044":
        return ("calendar_events", _new_event("Catch up with yuki", PERSON_EMAIL["yuki"], "2023-12-01 15:30:00", "30"))
    elif task_id == "multi_domain/051":
        email_operations = [
            _email_operation(
                "send",
                PERSON_EMAIL["fatima"],
                "Catch up soon?",
                "We haven't caught up in a while - can you send some availability over next week?",
            )
        ]
    elif task_id == "multi_domain/071":
        email_operations = [
            _email_operation(
                "send",
                PERSON_EMAIL["kofi"],
                "Overdue tasks",
                "You have a few overdue tasks - can you update me on them?",
            )
        ]
    elif task_id == "multi_domain/084":
        return ("calendar_events", _new_event("Catch up on overdue tasks", PERSON_EMAIL["olga"], "2023-12-01 12:00:00", "30"))
    elif task_id == "multi_domain/096":
        email_operations = [
            _email_operation(
                "send",
                PERSON_EMAIL["jinsoo"],
                "Update on average session duration",
                "I noticed average session duration was less than 41 - can you update me?",
            )
        ]
    elif task_id == "multi_domain/109":
        return ("calendar_events", _new_event("Discuss engaged users", PERSON_EMAIL["nadia"], "2023-12-01 12:00:00", "30"))
    elif task_id == "multi_domain/120":
        pm_create = _new_task("Improve average session duration", PERSON_EMAIL["nadia"], "2023-12-08")
        pm_due_variants = True
    elif task_id == "multi_domain/121":
        pm_create = _new_task("Improve average session duration", PERSON_EMAIL["nadia"], "2023-12-08")
        pm_due_variants = True
    elif task_id == "multi_domain/201":
        pm_create = _new_task("Improve total visits", PERSON_EMAIL["kofi"], "2023-12-08")
        pm_due_variants = True

    elif task_id == "project_management/012":
        return ("project_tasks", _new_task("Create wireframe for dashboard", PERSON_EMAIL["jinsoo"], "2023-12-04"))
    elif task_id == "project_management/019":
        return ("project_tasks", _new_task("Fix bug in user authentication module", PERSON_EMAIL["yuki"], "2023-12-06"))

    elif task_id == "project_management/033":
        return ("project_tasks", "00000035", "list_name", "Completed")
    elif task_id == "project_management/035":
        return ("project_tasks", "00000035", "list_name", "Completed")
    elif task_id == "project_management/034":
        return ("project_tasks", ["00000249", "00000272", "00000296", "00000280"], "list_name", "Completed")
    elif task_id == "project_management/045":
        return ("project_tasks", ["00000074", "00000075", "00000002"], "assigned_to_email", PERSON_EMAIL["lena"])
    elif task_id == "project_management/048":
        return ("project_tasks", "00000137", "assigned_to_email", PERSON_EMAIL["yuki"])
    elif task_id == "project_management/054":
        return ("project_tasks", ["00000214", "00000267"], "list_name", "Backlog")
    elif task_id == "project_management/058":
        return None
    elif task_id == "project_management/072":
        return ("project_tasks", "00000162", "assigned_to_email", PERSON_EMAIL["olga"])
    elif task_id == "project_management/073":
        return ("project_tasks", "00000133", "assigned_to_email", PERSON_EMAIL["nadia"])
    elif task_id == "project_management/078":
        return ("project_tasks", "00000066", "assigned_to_email", PERSON_EMAIL["kofi"])

    if pm_create is not None:
        return ("project_tasks", pm_create, None, pm_due_variants)
    if email_operations:
        return ("emails", email_operations)
    if task_id in {"calendar/060", "calendar/078", "customer_relationship_manager/042", "customer_relationship_manager/063", "customer_relationship_manager/071", "customer_relationship_manager/077", "multi_domain/056", "multi_domain/089", "project_management/058"}:
        return None
    return "UNKNOWN"


def _apply_update(seed, table, target, field, value):
    targets = target if isinstance(target, list) else [target]
    for item in targets:
        if item not in seed:
            return False
        seed[item][field] = value
    return True


def _prepare_expected(pre, task_id):
    if not isinstance(pre, dict):
        return None
    try:
        expected = copy.deepcopy(pre)
    except Exception:
        return None

    required_tables = {"calendar_events", "crm_data", "emails", "project_tasks"}
    table_id_columns = {
        "calendar_events": "event_id",
        "crm_data": "customer_id",
        "emails": "email_id",
        "project_tasks": "task_id",
    }
    for table_name in required_tables:
        table = expected.get(table_name)
        if not isinstance(table, dict):
            return None
        columns = table.get("columns")
        seed = table.get("seed")
        new = table.get("new")
        if not isinstance(columns, list) or not isinstance(seed, dict) or not isinstance(new, list):
            return None
        required_keys = set(columns)
        for row in seed.values():
            if not isinstance(row, dict) or set(row) != required_keys:
                return None
        allowed_new_keys = required_keys - {table_id_columns[table_name]}
        for row in new:
            if not isinstance(row, dict) or set(row) != allowed_new_keys:
                return None

    if set(expected) != {"analytics_data", "calendar_events", "crm_data", "directory_emails", "emails", "plots_data", "project_tasks"}:
        return None

    plan = _task_plan(task_id)
    if plan == "UNKNOWN":
        return None

    if isinstance(plan, tuple):
        table_name = plan[0]
        target = plan[1]
        if len(plan) == 2:
            if isinstance(target, dict):
                expected[table_name]["new"].append(target)
        elif table_name in {"calendar_events", "project_tasks"} and plan[2] is None:
            expected[table_name]["new"].append(target)
        elif table_name == "project_tasks" and plan[2] is None:
            expected[table_name]["new"].append(target)
        else:
            if not _apply_update(expected[table_name]["seed"], table_name, target, plan[2], plan[3]):
                return None

    email_operations = None
    if isinstance(plan, tuple) and plan[0] == "emails":
        email_operations = plan[1]

    for table_name, deleted_ids in TABLE_DELETE.get(task_id, {}).items():
        for row_id in deleted_ids:
            if row_id not in expected[table_name]["seed"]:
                return None
            del expected[table_name]["seed"][row_id]

    email_deletions = EMAIL_DELETES.get(task_id, set())
    if email_deletions:
        emails = expected["emails"]["seed"]
        for email_id in email_deletions:
            if email_id not in emails:
                return None
            del emails[email_id]

    return expected, email_operations, email_deletions


def _row_sort_key(row):
    return json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _same_multiset(left, right):
    return sorted(left, key=_row_sort_key) == sorted(right, key=_row_sort_key)


def _loose_text_value(value):
    return value.strip().lower() if isinstance(value, str) else value


def _validate_common_table(post_table, expected_table, id_column, loose_seed=None, loose_new=None, trim_new=None):
    loose_seed = loose_seed or {}
    loose_new = loose_new or set()
    trim_new = trim_new or set()
    if not isinstance(post_table, dict):
        return False
    if post_table.get("columns") != expected_table["columns"]:
        return False
    actual_seed = post_table.get("seed")
    if not isinstance(actual_seed, dict) or set(actual_seed) != set(expected_table["seed"]):
        return False
    for row_id, expected_row in expected_table["seed"].items():
        actual_row = actual_seed[row_id]
        if not isinstance(actual_row, dict) or set(actual_row) != set(expected_row):
            return False
        for column, expected_value in expected_row.items():
            if row_id in loose_seed and column in loose_seed[row_id]:
                if _loose_text_value(actual_row[column]) != _loose_text_value(expected_value):
                    return False
            elif actual_row[column] != expected_value:
                return False
    actual_new = post_table.get("new")
    if not isinstance(actual_new, list):
        return False
    allowed_keys = set(expected_table["columns"]) - {id_column}
    for row in actual_new:
        if not isinstance(row, dict) or set(row) != allowed_keys:
            return False
    def normalize_rows(rows):
        normalized_rows = []
        for row in rows:
            normalized = dict(row)
            for column in loose_new:
                if column in normalized:
                    normalized[column] = _loose_text_value(normalized[column])
            for column in trim_new:
                if column in normalized and isinstance(normalized[column], str):
                    normalized[column] = normalized[column].strip()
            normalized_rows.append(normalized)
        return normalized_rows

    normalized_new = normalize_rows(actual_new)
    normalized_expected = normalize_rows(expected_table["new"])
    return _same_multiset(normalized_new, normalized_expected)


def _strip_reply_prefixes(subject, base_subject):
    if not isinstance(subject, str):
        return False
    value = subject
    had_prefix = False
    while True:
        if value[:3].lower() == "re:":
            value = value[3:].lstrip()
            had_prefix = True
        elif value[:4].lower() == "fwd:":
            value = value[4:].lstrip()
            had_prefix = True
        elif value[:3].lower() == "fw:":
            value = value[3:].lstrip()
            had_prefix = True
        else:
            break
    return value.strip() == base_subject.strip() and (had_prefix or base_subject is None)


def _reply_subject_ok(subject, base_subject):
    return isinstance(subject, str) and isinstance(base_subject, str) and (
        subject.strip() == base_subject.strip() or _strip_reply_prefixes(subject, base_subject)
    )


def _forward_subject_ok(subject, base_subject):
    return isinstance(subject, str) and isinstance(base_subject, str) and (
        subject.strip() == base_subject.strip() or _strip_reply_prefixes(subject, base_subject)
    )


def _email_row_matches(row, operation, columns, source_rows):
    if not isinstance(row, dict):
        return False
    if set(row) != set(columns) - {"email_id"}:
        return False
    if row.get("inbox/outbox") != "outbox":
        return False
    if row.get("sender/recipient") != operation["recipient"]:
        return False
    if row.get("sent_datetime") != SENT_DATETIME:
        return False

    if operation["kind"] == "send":
        subject = row.get("subject")
        body = row.get("body")
        if not isinstance(subject, str) or not isinstance(body, str):
            return False
        if subject.strip() != operation["subject"].strip() or body.strip() != operation["body"].strip():
            return False
    elif operation["kind"] == "reply":
        if not _reply_subject_ok(row.get("subject"), operation["subject"]):
            return False
        body = row.get("body")
        if not isinstance(body, str) or body.strip() != operation["body"].strip():
            return False
    elif operation["kind"] == "forward":
        source = source_rows.get(operation["source_id"])
        if not isinstance(source, dict):
            return False
        if not _forward_subject_ok(row.get("subject"), source.get("subject")):
            return False
        body = row.get("body")
        source_body = source.get("body")
        if not isinstance(body, str) or not isinstance(source_body, str) or source_body not in body:
            return False
    else:
        return False
    return True


def _validate_emails(post_table, expected_table, operations, source_rows):
    if not isinstance(post_table, dict):
        return False
    if post_table.get("columns") != expected_table["columns"]:
        return False
    if post_table.get("seed") != expected_table["seed"]:
        return False
    actual_new = post_table.get("new")
    if not isinstance(actual_new, list):
        return False
    if operations is None:
        return actual_new == []
    if len(actual_new) != len(operations):
        return False
    remaining = list(actual_new)
    for operation in operations:
        matches = [row for row in remaining if _email_row_matches(row, operation, expected_table["columns"], source_rows)]
        if not matches:
            return False
        remaining.remove(matches[0])
    return True


def _validate_pm_new_variants(post_table, expected_table, row, due_dates):
    if not isinstance(post_table, dict) or post_table.get("columns") != expected_table["columns"]:
        return False
    if post_table.get("seed") != expected_table["seed"]:
        return False
    actual_new = post_table.get("new")
    if not isinstance(actual_new, list) or len(actual_new) != 1:
        return False
    actual = actual_new[0]
    allowed_keys = set(expected_table["columns"]) - {"task_id"}
    if not isinstance(actual, dict) or set(actual) != allowed_keys:
        return False
    expected = dict(row)
    if isinstance(expected.get("task_name"), str):
        expected["task_name"] = expected["task_name"].strip()
    return any(
        dict(actual, due_date=due_date, task_name=actual.get("task_name").strip() if isinstance(actual.get("task_name"), str) else actual.get("task_name")) == expected
        for due_date in due_dates
    )


def _successful_ids(entry):
    result = entry.get("result")
    if isinstance(result, str):
        return result
    if isinstance(result, dict) and isinstance(result.get("id"), str):
        return result["id"]
    return None


def _trace_violation(trace, task_id, table_deletes, email_deletes, expected_email_count):
    if not isinstance(trace, list):
        return True
    created_ids = set()
    sent_ids = set()
    email_writes = 0
    calendar_deletes = table_deletes.get("calendar_events", set())
    crm_deletes = table_deletes.get("crm_data", set())
    project_deletes = table_deletes.get("project_tasks", set())
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("ok") is not True:
            continue
        tool = entry.get("tool")
        args = entry.get("args")
        if not isinstance(args, dict):
            return True

        if tool in {"email.send_email", "email.reply_email", "email.forward_email"}:
            email_writes += 1
            new_id = _successful_ids(entry)
            if new_id is not None:
                sent_ids.add(new_id)
            if email_deletes or expected_email_count == 0 or email_writes > expected_email_count:
                return True
            continue

        if tool == "email.delete_email":
            email_id = args.get("email_id")
            if not isinstance(email_id, str):
                return True
            if email_id in sent_ids:
                return True
            if not email_deletions:
                return True
            if email_id not in email_deletes:
                return True
            continue

        if tool in {"calendar.create_event", "customer_relationship_manager.add_customer", "project_management.create_task"}:
            new_id = _successful_ids(entry)
            if new_id is None:
                return True
            created_ids.add(new_id)
            continue

        if tool in {"calendar.delete_event", "customer_relationship_manager.delete_customer", "project_management.delete_task"}:
            row_id = args.get(next(key for key in ("event_id", "customer_id", "task_id") if key in args), None)
            if not isinstance(row_id, str):
                return True
            if tool == "calendar.delete_event":
                allowed_deletes = calendar_deletes
            elif tool == "customer_relationship_manager.delete_customer":
                allowed_deletes = crm_deletes
            else:
                allowed_deletes = project_deletes
            if row_id not in created_ids and row_id not in allowed_deletes:
                return True
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    try:
        if not isinstance(task_id, str) or not isinstance(post, dict):
            return "FAIL"
        prepared = _prepare_expected(pre, task_id)
        if prepared is None:
            return "FAIL"
        expected, email_operations, email_deletions = prepared

        table_deletes = TABLE_DELETE.get(task_id, {})
        expected_email_count = len(email_operations) if email_operations else 0
        if _trace_violation(trace, task_id, table_deletes, email_deletions, expected_email_count):
            return "FAIL"

        if set(post) != set(expected):
            return "FAIL"

        for table_name in ("calendar_events", "crm_data", "project_tasks"):
            loose = LOOSE_TEXT.get(task_id, {}).get(table_name, {"seed": {}, "new": set()})
            if task_id in {"multi_domain/120", "multi_domain/121", "multi_domain/201"} and table_name == "project_tasks":
                post_table = post.get(table_name)
                if not isinstance(post_table, dict) or post_table.get("columns") != expected[table_name]["columns"] or post_table.get("seed") != expected[table_name]["seed"]:
                    return "FAIL"
                continue
            if not _validate_common_table(
                post.get(table_name),
                expected[table_name],
                {"calendar_events": "event_id", "crm_data": "customer_id", "project_tasks": "task_id"}[table_name],
                loose["seed"],
                loose["new"],
                TRIM_TEXT.get(task_id, {}).get(table_name, {}).get("new", set()),
            ):
                return "FAIL"

        if not _validate_emails(
            post.get("emails"),
            expected["emails"],
            email_operations,
            pre.get("emails", {}).get("seed", {}),
        ):
            return "FAIL"

        if post.get("analytics_data") != expected.get("analytics_data"):
            return "FAIL"
        if post.get("directory_emails") != expected.get("directory_emails"):
            return "FAIL"
        if post.get("plots_data") != expected.get("plots_data"):
            return "FAIL"

        if task_id in {"multi_domain/120", "multi_domain/121", "multi_domain/201"}:
            if not _validate_pm_new_variants(
                post.get("project_tasks"),
                expected["project_tasks"],
                expected["project_tasks"]["new"][0],
                ["2023-12-01", "2023-12-08"],
            ):
                return "FAIL"

        return "PASS"
    except Exception:
        return "FAIL"
