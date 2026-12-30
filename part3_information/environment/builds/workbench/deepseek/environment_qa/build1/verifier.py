import difflib
import math
import re


ID_COLUMNS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}
TABLE_NAMES = ["calendar_events", "crm_data", "emails", "project_tasks"]
NOW_TIMESTAMP = {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}


def _exact_text(expected):
    wanted = expected.strip()

    def matcher(actual):
        return isinstance(actual, str) and actual.strip() == wanted

    return matcher


def _ci_text(expected):
    wanted = expected.strip().casefold()

    def matcher(actual):
        return isinstance(actual, str) and actual.strip().casefold() == wanted

    return matcher


def _in_values(values):
    allowed = set(values)

    def matcher(actual):
        return actual in allowed

    return matcher


def _strip_subject_prefixes(subject, allowed_prefixes):
    text = subject.strip()
    while True:
        match = re.match(r"^([A-Za-z]+):\s*", text)
        if match is None:
            return text
        prefix = match.group(1).lower()
        if prefix not in allowed_prefixes:
            return None
        text = text[match.end():]


def _reply_subject(source_subject):
    wanted = source_subject.strip()

    def matcher(actual):
        if not isinstance(actual, str):
            return False
        base = _strip_subject_prefixes(actual, {"re"})
        if base is None:
            return False
        return base.strip() == wanted

    return matcher


def _forward_subject(source_subject):
    wanted = source_subject.strip()

    def matcher(actual):
        if not isinstance(actual, str):
            return False
        base = _strip_subject_prefixes(actual, {"fw", "fwd"})
        if base is None:
            return False
        return base.strip() == wanted

    return matcher


def _normalise_text(text):
    return " ".join(text.lower().split())


def _forward_body(source_body, other_bodies):
    def matcher(actual):
        if not isinstance(actual, str):
            return False
        if source_body not in actual:
            return False
        extra = actual.replace(source_body, "", 1).strip()
        if not extra:
            return True
        extra_normal = _normalise_text(extra)
        if not extra_normal:
            return True
        if len(extra_normal) < 20:
            return True
        for body in other_bodies:
            if not isinstance(body, str):
                continue
            body_normal = _normalise_text(body)
            if len(body_normal) < 20:
                continue
            if body_normal in extra_normal:
                return False
            if abs(len(body_normal) - len(extra_normal)) <= max(len(body_normal), len(extra_normal)) * 0.3:
                ratio = difflib.SequenceMatcher(None, extra_normal, body_normal).ratio()
                if ratio >= 0.85:
                    return False
        return True

    return matcher


def _call_matcher(spec, value):
    if callable(spec):
        return bool(spec(value))
    return value == spec


def _values_equal(actual, expected):
    if actual == expected:
        return True
    if isinstance(actual, float) and isinstance(expected, float):
        if math.isnan(actual) and math.isnan(expected):
            return True
    return False


def _email_outbox_spec(recipient, subject_spec, body_spec):
    return {
        "inbox/outbox": "outbox",
        "sender/recipient": recipient.lower(),
        "subject": subject_spec,
        "sent_datetime": NOW_TIMESTAMP,
        "body": body_spec,
    }


def _event_create_spec(name_spec, participant_email, start, duration):
    return {
        "event_name": name_spec,
        "participant_email": participant_email.lower(),
        "event_start": start,
        "duration": duration,
    }


def _task_create_spec(name_spec, assignee_email, list_name, due_spec, board):
    return {
        "task_name": name_spec,
        "assigned_to_email": assignee_email.lower(),
        "list_name": list_name,
        "due_date": due_spec,
        "board": board,
    }


def _empty_expectation():
    return {
        "calendar_events": {"deletes": set(), "updates": {}, "creates": []},
        "crm_data": {"deletes": set(), "updates": {}, "creates": []},
        "emails": {"deletes": set(), "updates": {}, "creates": []},
        "project_tasks": {"deletes": set(), "updates": {}, "creates": []},
    }


def _build_expectation(task_id, pre):
    exp = _empty_expectation()
    email_seed = pre.get("emails", {}).get("seed", {})

    def source_email(email_id):
        return email_seed[email_id]

    def add_email_forward(email_id, recipient):
        source = source_email(email_id)
        other_bodies = [
            row.get("body")
            for row_id, row in email_seed.items()
            if row_id != email_id and isinstance(row, dict)
        ]
        exp["emails"]["creates"].append(
            _email_outbox_spec(
                recipient,
                _forward_subject(source.get("subject", "")),
                _forward_body(source.get("body", ""), other_bodies),
            )
        )

    def add_email_reply(email_id, recipient, body):
        source = source_email(email_id)
        exp["emails"]["creates"].append(
            _email_outbox_spec(
                recipient,
                _reply_subject(source.get("subject", "")),
                _exact_text(body),
            )
        )

    if task_id == "calendar/001":
        exp["calendar_events"]["deletes"].add("00000256")
    elif task_id == "calendar/016":
        exp["calendar_events"]["updates"]["00000185"] = {"event_name": _ci_text("feedback discussion")}
    elif task_id == "calendar/021":
        exp["calendar_events"]["updates"]["00000062"] = {"event_start": "2023-12-04 16:00:00"}
    elif task_id == "calendar/030":
        exp["calendar_events"]["deletes"].add("00000091")
    elif task_id == "calendar/038":
        exp["calendar_events"]["deletes"].add("00000121")
    elif task_id == "calendar/039":
        exp["calendar_events"]["deletes"].add("00000047")
    elif task_id == "calendar/060":
        pass
    elif task_id == "calendar/064":
        exp["calendar_events"]["creates"].append(
            _event_create_spec(_exact_text("catch-up"), "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")
        )
    elif task_id == "calendar/069":
        exp["calendar_events"]["creates"].append(
            _event_create_spec(_exact_text("catch-up"), "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")
        )
    elif task_id == "calendar/071":
        exp["calendar_events"]["deletes"].update({"00000165", "00000091"})
    elif task_id == "calendar/078":
        pass
    elif task_id == "calendar/093":
        exp["calendar_events"]["deletes"].add("00000082")
    elif task_id == "customer_relationship_manager/004":
        exp["crm_data"]["updates"]["00000107"] = {"status": "Won"}
    elif task_id == "customer_relationship_manager/008":
        exp["crm_data"]["updates"]["00000027"] = {"status": "Won"}
    elif task_id == "customer_relationship_manager/009":
        exp["crm_data"]["updates"]["00000007"] = {"status": "Lead"}
    elif task_id == "customer_relationship_manager/019":
        exp["crm_data"]["deletes"].add("00000052")
    elif task_id == "customer_relationship_manager/039":
        exp["crm_data"]["updates"]["00000193"] = {"assigned_to_email": "sofia.santos@atlas.com"}
    elif task_id == "customer_relationship_manager/042":
        pass
    elif task_id == "customer_relationship_manager/047":
        for customer_id in ["00000034", "00000110", "00000177"]:
            exp["crm_data"]["updates"][customer_id] = {"assigned_to_email": "sofia.santos@atlas.com"}
    elif task_id == "customer_relationship_manager/052":
        exp["crm_data"]["updates"]["00000027"] = {"assigned_to_email": "raj.patel@atlas.com"}
    elif task_id == "customer_relationship_manager/063":
        pass
    elif task_id == "customer_relationship_manager/071":
        pass
    elif task_id == "customer_relationship_manager/077":
        pass
    elif task_id == "customer_relationship_manager/078":
        for customer_id in ["00000058", "00000088", "00000132", "00000195"]:
            exp["crm_data"]["updates"][customer_id] = {"status": "Lost"}
    elif task_id == "email/014":
        exp["emails"]["deletes"].add("00000066")
    elif task_id == "email/017":
        exp["emails"]["deletes"].update({"00000479", "00000070"})
    elif task_id == "email/028":
        body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
        exp["emails"]["creates"].append(
            _email_outbox_spec(
                "dmitri.ivanov@atlas.com",
                _exact_text("Update on Product Launch Analysis"),
                _exact_text(body),
            )
        )
    elif task_id == "email/037":
        add_email_reply(
            "00000001",
            "raj.patel@atlas.com",
            "Thanks for the update - I will get back to you tomorrow.",
        )
    elif task_id == "email/049":
        add_email_forward("00000308", "carlos.rodriguez@atlas.com")
    elif task_id == "email/054":
        add_email_forward("00000349", "raj.patel@atlas.com")
    elif task_id == "email/056":
        add_email_forward("00000415", "yuki.tanaka@atlas.com")
    elif task_id == "email/068":
        add_email_forward("00000429", "anaya.patel@atlas.com")
    elif task_id == "email/069":
        add_email_forward("00000206", "raj.patel@atlas.com")
    elif task_id == "email/072":
        add_email_forward("00000412", "dmitri.ivanov@atlas.com")
        add_email_forward("00000412", "yuki.tanaka@atlas.com")
    elif task_id == "email/082":
        add_email_reply("00000211", "chenwei.zhang@atlas.com", "Got it, thank you!")
    elif task_id == "email/086":
        add_email_reply("00000188", "amir.ali@atlas.com", "Got it, thank you!")
    elif task_id == "multi_domain/020":
        exp["calendar_events"]["creates"].append(
            _event_create_spec(
                _exact_text("Update on Supply Chain Enhancement Workshop"),
                "chenwei.zhang@atlas.com",
                "2023-12-11 12:00:00",
                "90",
            )
        )
    elif task_id == "multi_domain/044":
        exp["calendar_events"]["creates"].append(
            _event_create_spec(_exact_text("Catch up with yuki"), "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", "30")
        )
    elif task_id == "multi_domain/051":
        exp["emails"]["creates"].append(
            _email_outbox_spec(
                "fatima.khan@atlas.com",
                _exact_text("Catch up soon?"),
                _exact_text("We haven't caught up in a while - can you send some availability over next week?"),
            )
        )
    elif task_id == "multi_domain/056":
        pass
    elif task_id == "multi_domain/071":
        exp["emails"]["creates"].append(
            _email_outbox_spec(
                "kofi.mensah@atlas.com",
                _exact_text("Overdue tasks"),
                _exact_text("You have a few overdue tasks - can you update me on them?"),
            )
        )
    elif task_id == "multi_domain/084":
        exp["calendar_events"]["creates"].append(
            _event_create_spec(_exact_text("Catch up on overdue tasks"), "olga.petrova@atlas.com", "2023-12-01 13:00:00", "30")
        )
    elif task_id == "multi_domain/089":
        pass
    elif task_id == "multi_domain/096":
        exp["emails"]["creates"].append(
            _email_outbox_spec(
                "jinsoo.kim@atlas.com",
                _exact_text("Update on average session duration"),
                _exact_text("I noticed average session duration was less than 41 - can you update me?"),
            )
        )
    elif task_id == "multi_domain/109":
        exp["calendar_events"]["creates"].append(
            _event_create_spec(_exact_text("Discuss engaged users"), "nadia.moreau@atlas.com", "2023-12-01 13:00:00", "30")
        )
    elif task_id == "multi_domain/120":
        exp["project_tasks"]["creates"].append(
            _task_create_spec(
                _exact_text("Improve average session duration"),
                "nia.johnson@atlas.com",
                "Backlog",
                _in_values({"2023-12-01", "2023-12-08"}),
                "Front end",
            )
        )
    elif task_id == "multi_domain/121":
        exp["project_tasks"]["creates"].append(
            _task_create_spec(
                _exact_text("Improve average session duration"),
                "nia.johnson@atlas.com",
                "Backlog",
                _in_values({"2023-12-01", "2023-12-08"}),
                "Front end",
            )
        )
    elif task_id == "multi_domain/201":
        exp["project_tasks"]["creates"].append(
            _task_create_spec(
                _exact_text("Improve total visits"),
                "kofi.mensah@atlas.com",
                "Backlog",
                _in_values({"2023-12-01", "2023-12-08"}),
                "Front end",
            )
        )
        exp["calendar_events"]["creates"].append(
            _event_create_spec(_exact_text("Discuss total visits"), "kofi.mensah@atlas.com", "2023-12-01 13:00:00", "30")
        )
    elif task_id == "project_management/012":
        exp["project_tasks"]["creates"].append(
            _task_create_spec(
                _ci_text("Create wireframe for dashboard"),
                "jinsoo.kim@atlas.com",
                "Backlog",
                "2023-12-04",
                "Front end",
            )
        )
    elif task_id == "project_management/019":
        exp["project_tasks"]["creates"].append(
            _task_create_spec(
                _ci_text("Fix bug in user authentication module"),
                "yuki.tanaka@atlas.com",
                "Backlog",
                "2023-12-06",
                "Front end",
            )
        )
    elif task_id == "project_management/033":
        exp["project_tasks"]["updates"]["00000035"] = {"list_name": "Completed"}
    elif task_id == "project_management/034":
        for task_id_value in ["00000249", "00000272", "00000296", "00000280"]:
            exp["project_tasks"]["updates"][task_id_value] = {"list_name": "Completed"}
    elif task_id == "project_management/035":
        exp["project_tasks"]["updates"]["00000035"] = {"list_name": "Completed"}
    elif task_id == "project_management/045":
        pass
    elif task_id == "project_management/048":
        exp["project_tasks"]["updates"]["00000137"] = {"assigned_to_email": "yuki.tanaka@atlas.com"}
    elif task_id == "project_management/054":
        for task_id_value in ["00000214", "00000267"]:
            exp["project_tasks"]["updates"][task_id_value] = {"list_name": "Backlog"}
    elif task_id == "project_management/058":
        pass
    elif task_id == "project_management/072":
        exp["project_tasks"]["updates"]["00000162"] = {"assigned_to_email": "olga.petrova@atlas.com"}
    elif task_id == "project_management/073":
        exp["project_tasks"]["updates"]["00000122"] = {"assigned_to_email": "nia.johnson@atlas.com"}
    elif task_id == "project_management/078":
        exp["project_tasks"]["updates"]["00000066"] = {"assigned_to_email": "kofi.mensah@atlas.com"}
    else:
        return None
    return exp


def _check_new_rows(post_new, creates, expected_columns):
    if not isinstance(post_new, list) or len(post_new) != len(creates):
        return False
    expected_keys = set(expected_columns)
    for row in post_new:
        if not isinstance(row, dict) or set(row.keys()) != expected_keys:
            return False
    used = [False] * len(post_new)

    def matches(actual_row, spec_row):
        for column in expected_columns:
            if column not in spec_row:
                return False
            if not _call_matcher(spec_row[column], actual_row.get(column)):
                return False
        return True

    def backtrack(index):
        if index == len(creates):
            return True
        for position, row in enumerate(post_new):
            if not used[position] and matches(row, creates[index]):
                used[position] = True
                if backtrack(index + 1):
                    return True
                used[position] = False
        return False

    return backtrack(0)


def _check_table(table_name, pre, post, spec):
    pre_table = pre.get(table_name)
    post_table = post.get(table_name)
    if not isinstance(pre_table, dict) or not isinstance(post_table, dict):
        return False
    columns = pre_table.get("columns")
    if post_table.get("columns") != columns:
        return False
    id_column = ID_COLUMNS[table_name]
    pre_seed = pre_table.get("seed")
    post_seed = post_table.get("seed")
    post_new = post_table.get("new")
    if not isinstance(pre_seed, dict) or not isinstance(post_seed, dict) or not isinstance(post_new, list):
        return False
    deletes = spec.get("deletes", set())
    updates = spec.get("updates", {})
    creates = spec.get("creates", [])
    expected_seed_ids = set(pre_seed.keys()) - set(deletes)
    if set(post_seed.keys()) != expected_seed_ids:
        return False
    if any(seed_id not in expected_seed_ids for seed_id in updates):
        return False
    for seed_id in expected_seed_ids:
        pre_row = pre_seed.get(seed_id)
        post_row = post_seed.get(seed_id)
        if not isinstance(pre_row, dict) or not isinstance(post_row, dict):
            return False
        if set(post_row.keys()) != set(columns):
            return False
        column_updates = updates.get(seed_id, {})
        for column in columns:
            actual = post_row.get(column)
            if column in column_updates:
                if not _call_matcher(column_updates[column], actual):
                    return False
            else:
                if not _values_equal(actual, pre_row.get(column)):
                    return False
    expected_new_columns = [column for column in columns if column != id_column]
    return _check_new_rows(post_new, creates, expected_new_columns)


def _check_trace(pre, post, trace, spec):
    if trace is None:
        trace = []
    if not isinstance(trace, (list, tuple)):
        return False
    delete_tools = {
        "calendar.delete_event": ("calendar_events", "event_id"),
        "email.delete_email": ("emails", "email_id"),
        "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
        "project_management.delete_task": ("project_tasks", "task_id"),
    }
    send_tools = {"email.send_email", "email.reply_email", "email.forward_email"}
    email_ids = set(pre.get("emails", {}).get("seed", {}).keys())
    sent_ids = set()
    live_outbox_ids = set()

    def converted(args, key):
        value = args.get(key)
        if value is not None and not isinstance(value, str):
            value = str(value)
        return value

    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if not entry.get("ok"):
            continue
        tool = entry.get("tool")
        args = entry.get("args")
        if not isinstance(args, dict):
            args = {}
        if tool in send_tools:
            numeric_ids = []
            for value in email_ids:
                try:
                    numeric_ids.append(int(str(value)))
                except Exception:
                    continue
            maximum = max(numeric_ids) if numeric_ids else -1
            new_id = str(maximum + 1).zfill(8)
            email_ids.add(new_id)
            sent_ids.add(new_id)
            live_outbox_ids.add(new_id)
        elif tool == "email.delete_email":
            email_id = converted(args, "email_id")
            if email_id in sent_ids:
                return False
            live_outbox_ids.discard(email_id)
            email_ids.discard(email_id)
        if tool in delete_tools:
            table_name, arg_name = delete_tools[tool]
            record_id = converted(args, arg_name)
            seed_ids = pre.get(table_name, {}).get("seed", {})
            expected_deletes = spec.get(table_name, {}).get("deletes", set())
            if record_id in seed_ids and record_id not in expected_deletes:
                return False
    pre_emails = pre.get("emails", {})
    post_emails = post.get("emails", {}) if isinstance(post, dict) else {}
    pre_outbox = sum(
        1
        for row in list(pre_emails.get("seed", {}).values()) + list(pre_emails.get("new", []))
        if isinstance(row, dict) and row.get("inbox/outbox") == "outbox"
    )
    post_outbox = sum(
        1
        for row in list(post_emails.get("seed", {}).values()) + list(post_emails.get("new", []))
        if isinstance(row, dict) and row.get("inbox/outbox") == "outbox"
    )
    if post_outbox - pre_outbox != len(live_outbox_ids):
        return False
    return True


def verify(task_id, pre, post, trace, answer):
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if set(pre.keys()) != set(post.keys()):
            return "FAIL"
        for key in ["analytics_data", "directory_emails", "plots_data"]:
            if pre.get(key) != post.get(key):
                return "FAIL"
        for table_name in TABLE_NAMES:
            if not isinstance(pre.get(table_name), dict) or not isinstance(post.get(table_name), dict):
                return "FAIL"
        expectation = _build_expectation(task_id, pre)
        if expectation is None:
            return "FAIL"
        if not _check_trace(pre, post, trace, expectation):
            return "FAIL"
        for table_name in TABLE_NAMES:
            if not _check_table(table_name, pre, post, expectation[table_name]):
                return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
