"""Verifier for the 60 tasks in the workplace evaluation environment."""

from __future__ import annotations

import copy
import difflib
import json
import math
import re


NOW_STR = "2023-11-30 00:00:00"

TABLES = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

COMPARE_EXACT = "exact"
COMPARE_CI = "ci"
COMPARE_EXACT_STRIP = "exact_strip"
COMPARE_IN = "in"

STATUS_EXACT = COMPARE_EXACT
LIST_BOARD_EXACT = COMPARE_EXACT
LOWER_EMAIL = COMPARE_CI

NEXT_FRIDAY_OPTIONS = {"2023-12-08", "2023-12-01"}


def _is_nan(value):
    return isinstance(value, float) and math.isnan(value)


def _norm_cell(value):
    if value is None or _is_nan(value):
        return None
    return value


def _eq_exact(a, b):
    a = _norm_cell(a)
    b = _norm_cell(b)
    return a == b


def _eq_ci(a, b):
    if _is_nan(a):
        a = None
    if _is_nan(b):
        b = None
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, str) and isinstance(b, str):
        return a.strip().lower() == b.strip().lower()
    return a == b


def _eq_exact_strip(a, b):
    if _is_nan(a):
        a = None
    if _is_nan(b):
        b = None
    if isinstance(a, str) and isinstance(b, str):
        return a.strip() == b.strip()
    return a == b


def _compare_cell(actual, expected, rule):
    if rule == COMPARE_CI:
        return _eq_ci(actual, expected)
    if rule == COMPARE_EXACT_STRIP:
        return _eq_exact_strip(actual, expected)
    if isinstance(rule, tuple) and rule and rule[0] == COMPARE_IN:
        if not isinstance(actual, str):
            return False
        return actual in rule[1]
    return _eq_exact(actual, expected)


def _spec():
    return {
        "delete": {},
        "updates": {},
        "new_rows": {},
        "new_emails": [],
    }


def _add_delete(spec, table, ids):
    spec["delete"].setdefault(table, []).extend(ids)


def _add_update(spec, table, row_id, col, value, rule=COMPARE_EXACT):
    spec["updates"].setdefault(table, {}).setdefault(row_id, {})[col] = (value, rule)


def _add_new_row(spec, table, fields, rules=None):
    spec["new_rows"].setdefault(table, []).append(
        {"fields": dict(fields), "rules": dict(rules or {})}
    )


def _new_event(spec, name, participant, start, duration):
    _add_new_row(
        spec,
        "calendar_events",
        {
            "event_name": name,
            "participant_email": participant,
            "event_start": start,
            "duration": duration,
        },
        {
            "event_name": COMPARE_EXACT_STRIP,
            "participant_email": LOWER_EMAIL,
            "event_start": COMPARE_EXACT,
            "duration": COMPARE_EXACT,
        },
    )


def _new_task(spec, name, assignee, list_name, due_date, board, name_rule, due_rule=COMPARE_EXACT):
    _add_new_row(
        spec,
        "project_tasks",
        {
            "task_name": name,
            "assigned_to_email": assignee,
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
        },
        {
            "task_name": name_rule,
            "assigned_to_email": LOWER_EMAIL,
            "list_name": COMPARE_EXACT,
            "due_date": due_rule,
            "board": COMPARE_EXACT,
        },
    )


def _email_send(spec, recipient, subject, body):
    spec["new_emails"].append(
        {
            "kind": "send",
            "recipient": recipient,
            "subject": subject,
            "body": body,
        }
    )


def _email_reply(spec, source_id, body):
    spec["new_emails"].append({"kind": "reply", "source_id": source_id, "body": body})


def _email_forward(spec, source_id, recipient):
    spec["new_emails"].append(
        {"kind": "forward", "source_id": source_id, "recipient": recipient}
    )


def _build_specs():
    specs = {}

    def make(task_id):
        specs[task_id] = _spec()
        return specs[task_id]

    # Calendar -----------------------------------------------------------
    s = make("calendar/001")
    _add_delete(s, "calendar_events", ["00000256"])

    s = make("calendar/016")
    _add_update(s, "calendar_events", "00000185", "event_name", "feedback discussion", COMPARE_CI)

    s = make("calendar/021")
    _add_update(s, "calendar_events", "00000062", "event_start", "2023-12-04 16:00:00")

    s = make("calendar/030")
    _add_delete(s, "calendar_events", ["00000091"])

    s = make("calendar/038")
    _add_delete(s, "calendar_events", ["00000121"])

    s = make("calendar/039")
    _add_delete(s, "calendar_events", ["00000047"])

    make("calendar/060")

    s = make("calendar/064")
    _new_event(s, "catch-up", "amir.ali@atlas.com", "2023-12-01 13:00:00", "30")

    s = make("calendar/069")
    _new_event(s, "catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 13:00:00", "30")

    s = make("calendar/071")
    _add_delete(s, "calendar_events", ["00000165", "00000091"])

    make("calendar/078")

    s = make("calendar/093")
    _add_delete(s, "calendar_events", ["00000082"])

    # CRM ----------------------------------------------------------------
    s = make("customer_relationship_manager/004")
    _add_update(s, "crm_data", "00000107", "status", "Won", STATUS_EXACT)

    s = make("customer_relationship_manager/008")
    _add_update(s, "crm_data", "00000027", "status", "Won", STATUS_EXACT)

    s = make("customer_relationship_manager/009")
    _add_update(s, "crm_data", "00000007", "status", "Lead", STATUS_EXACT)

    s = make("customer_relationship_manager/019")
    _add_delete(s, "crm_data", ["00000052"])

    s = make("customer_relationship_manager/039")
    _add_update(
        s, "crm_data", "00000193", "assigned_to_email", "sofia.santos@atlas.com", LOWER_EMAIL
    )

    make("customer_relationship_manager/042")

    s = make("customer_relationship_manager/047")
    for cid in ["00000034", "00000110", "00000177"]:
        _add_update(s, "crm_data", cid, "assigned_to_email", "sofia.santos@atlas.com", LOWER_EMAIL)

    s = make("customer_relationship_manager/052")
    _add_update(s, "crm_data", "00000027", "assigned_to_email", "raj.patel@atlas.com", LOWER_EMAIL)

    make("customer_relationship_manager/063")

    make("customer_relationship_manager/071")
    make("customer_relationship_manager/077")

    s = make("customer_relationship_manager/078")
    for cid in ["00000058", "00000088", "00000132", "00000195"]:
        _add_update(s, "crm_data", cid, "status", "Lost", STATUS_EXACT)

    # Email --------------------------------------------------------------
    s = make("email/014")
    _add_delete(s, "emails", ["00000066"])

    s = make("email/017")
    _add_delete(s, "emails", ["00000070", "00000479"])

    s = make("email/028")
    _email_send(
        s,
        "dmitri.ivanov@atlas.com",
        "Update on Product Launch Analysis",
        "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
    )

    s = make("email/037")
    _email_reply(s, "00000001", "Thanks for the update - I will get back to you tomorrow.")

    s = make("email/049")
    _email_forward(s, "00000308", "carlos.rodriguez@atlas.com")

    s = make("email/054")
    _email_forward(s, "00000349", "raj.patel@atlas.com")

    s = make("email/056")
    _email_forward(s, "00000415", "yuki.tanaka@atlas.com")

    s = make("email/068")
    _email_forward(s, "00000429", "anaya.patel@atlas.com")

    s = make("email/069")
    _email_forward(s, "00000206", "raj.patel@atlas.com")

    s = make("email/072")
    _email_forward(s, "00000412", "dmitri.ivanov@atlas.com")
    _email_forward(s, "00000412", "yuki.tanaka@atlas.com")

    s = make("email/082")
    _email_reply(s, "00000211", "Got it, thank you!")

    s = make("email/086")
    _email_reply(s, "00000188", "Got it, thank you!")

    # Multi-domain -------------------------------------------------------
    s = make("multi_domain/020")
    _new_event(
        s,
        "Update on Supply Chain Enhancement Workshop",
        "chenwei.zhang@atlas.com",
        "2023-12-11 12:00:00",
        "90",
    )

    s = make("multi_domain/044")
    _new_event(s, "Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", "30")

    s = make("multi_domain/051")
    _email_send(
        s,
        "fatima.khan@atlas.com",
        "Catch up soon?",
        "We haven't caught up in a while - can you send some availability over next week?",
    )

    make("multi_domain/056")

    s = make("multi_domain/071")
    _email_send(
        s,
        "kofi.mensah@atlas.com",
        "Overdue tasks",
        "You have a few overdue tasks - can you update me on them?",
    )

    s = make("multi_domain/084")
    _new_event(
        s, "Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00", "30"
    )

    make("multi_domain/089")

    s = make("multi_domain/096")
    _email_send(
        s,
        "jinsoo.kim@atlas.com",
        "Update on average session duration",
        "I noticed average session duration was less than 41 - can you update me?",
    )

    s = make("multi_domain/109")
    _new_event(
        s, "Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", "30"
    )

    s = make("multi_domain/120")
    _new_task(
        s,
        "Improve average session duration",
        "nia.johnson@atlas.com",
        "Backlog",
        "2023-12-08",
        "Front end",
        COMPARE_EXACT_STRIP,
        (COMPARE_IN, NEXT_FRIDAY_OPTIONS),
    )

    make("multi_domain/121")

    s = make("multi_domain/201")
    _new_task(
        s,
        "Improve total visits",
        "kofi.mensah@atlas.com",
        "Backlog",
        "2023-12-08",
        "Front end",
        COMPARE_EXACT_STRIP,
        (COMPARE_IN, NEXT_FRIDAY_OPTIONS),
    )
    _new_event(
        s, "Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", "30"
    )

    # Project management ------------------------------------------------
    s = make("project_management/012")
    _new_task(
        s,
        "Create wireframe for dashboard",
        "jinsoo.kim@atlas.com",
        "Backlog",
        "2023-12-04",
        "Front end",
        COMPARE_CI,
    )

    s = make("project_management/019")
    _new_task(
        s,
        "Fix bug in user authentication module",
        "yuki.tanaka@atlas.com",
        "Backlog",
        "2023-12-06",
        "Front end",
        COMPARE_CI,
    )

    s = make("project_management/033")
    _add_update(s, "project_tasks", "00000035", "list_name", "Completed", LIST_BOARD_EXACT)

    s = make("project_management/034")
    for tid in ["00000249", "00000272", "00000280", "00000296"]:
        _add_update(s, "project_tasks", tid, "list_name", "Completed", LIST_BOARD_EXACT)

    s = make("project_management/035")
    _add_update(s, "project_tasks", "00000035", "list_name", "Completed", LIST_BOARD_EXACT)

    make("project_management/045")

    s = make("project_management/048")
    _add_update(
        s, "project_tasks", "00000137", "assigned_to_email", "yuki.tanaka@atlas.com", LOWER_EMAIL
    )

    s = make("project_management/054")
    for tid in ["00000214", "00000267"]:
        _add_update(s, "project_tasks", tid, "list_name", "Backlog", LIST_BOARD_EXACT)

    make("project_management/058")

    s = make("project_management/072")
    _add_update(
        s, "project_tasks", "00000162", "assigned_to_email", "olga.petrova@atlas.com", LOWER_EMAIL
    )

    s = make("project_management/073")
    _add_update(
        s, "project_tasks", "00000122", "assigned_to_email", "nia.johnson@atlas.com", LOWER_EMAIL
    )

    s = make("project_management/078")
    _add_update(
        s, "project_tasks", "00000066", "assigned_to_email", "kofi.mensah@atlas.com", LOWER_EMAIL
    )

    return specs


SPECS = _build_specs()


def _strip_id(row: dict, id_col: str):
    return {k: v for k, v in row.items() if k != id_col}


def _match_new_rows(expected_specs, actual_rows, columns):
    if len(expected_specs) != len(actual_rows):
        return False
    cleaned_actual = []
    for row in actual_rows:
        if not isinstance(row, dict):
            return False
        row = {k: _norm_cell(v) for k, v in row.items()}
        if set(row.keys()) != set(columns):
            return False
        cleaned_actual.append(row)
    used = [False] * len(cleaned_actual)
    for expected in expected_specs:
        fields = expected["fields"]
        rules = expected["rules"]
        found = False
        for index, actual in enumerate(cleaned_actual):
            if used[index]:
                continue
            ok = True
            for col in columns:
                expected_value = fields.get(col)
                rule = rules.get(col, COMPARE_EXACT)
                if not _compare_cell(actual.get(col), expected_value, rule):
                    ok = False
                    break
            if ok:
                used[index] = True
                found = True
                break
        if not found:
            return False
    return all(used)


def _compare_plain_table(pre_table, post_table, table, spec):
    columns = pre_table["columns"]
    id_col = TABLES[table]
    if not isinstance(post_table, dict):
        return False
    if post_table.get("columns") != columns:
        return False
    if not isinstance(post_table.get("seed"), dict) or not isinstance(post_table.get("new"), list):
        return False

    deleted_ids = set(spec["delete"].get(table, []))
    updates = spec["updates"].get(table, {})
    pre_seed = pre_table["seed"]
    post_seed = post_table["seed"]
    expected_seed_ids = set(pre_seed.keys()) - deleted_ids
    if set(post_seed.keys()) != expected_seed_ids:
        return False

    for row_id in expected_seed_ids:
        expected_row = pre_seed[row_id]
        actual_row = post_seed[row_id]
        if not isinstance(actual_row, dict):
            return False
        if set(actual_row.keys()) != set(columns):
            return False
        row_updates = updates.get(row_id, {})
        for col in columns:
            if col in row_updates:
                expected_value, rule = row_updates[col]
            else:
                expected_value, rule = expected_row.get(col), COMPARE_EXACT
            if not _compare_cell(actual_row.get(col), expected_value, rule):
                return False

    new_columns = [col for col in columns if col != id_col]
    cleaned_new = []
    for row in post_table["new"]:
        if not isinstance(row, dict):
            return False
        row = _strip_id(row, id_col)
        cleaned_new.append(row)
    expected_new = spec["new_rows"].get(table, [])
    return _match_new_rows(expected_new, cleaned_new, new_columns)


def _normalize_timestamp(value):
    if isinstance(value, dict):
        if value.get("$type") == "Timestamp" and isinstance(value.get("value"), str):
            return value.get("value")
        return None
    if isinstance(value, str):
        return value
    return None


def _timestamp_is_now(value):
    text = _normalize_timestamp(value)
    if text is None:
        return False
    return text == NOW_STR or text == "2023-11-30T00:00:00"


def _strip_subject_prefixes(subject, prefixes):
    text = str(subject).strip()
    changed = True
    while changed:
        changed = False
        for prefix in prefixes:
            match = re.match(r"(?i)^" + re.escape(prefix) + r"\s*", text)
            if match:
                text = text[match.end():]
                changed = True
                break
    return text.strip()


def _cover_note_ok(body, original_body, all_bodies):
    if not isinstance(body, str) or original_body not in body:
        return False
    remainder = body.replace(original_body, "", 1).strip()
    if not remainder:
        return True
    normalized_remainder = remainder.lower()
    for other in all_bodies:
        if not isinstance(other, str) or not other.strip():
            continue
        other_norm = other.strip().lower()
        if other_norm == original_body.strip().lower() or len(other_norm) < 25:
            continue
        if other_norm in normalized_remainder:
            return False
        if (
            len(normalized_remainder) >= int(0.65 * len(other_norm))
            and len(normalized_remainder) <= int(1.5 * len(other_norm))
        ):
            ratio = difflib.SequenceMatcher(None, normalized_remainder, other_norm).ratio()
            if ratio >= 0.82:
                return False
    return True


def _match_email_rows(pre, post, spec):
    pre_table = pre["emails"]
    if not isinstance(post, dict):
        return False
    columns = pre_table["columns"]
    if post.get("columns") != columns:
        return False
    if not isinstance(post.get("seed"), dict) or not isinstance(post.get("new"), list):
        return False

    deleted_ids = set(spec["delete"].get("emails", []))
    pre_seed = pre_table["seed"]
    post_seed = post.get("seed", {})
    expected_seed_ids = set(pre_seed.keys()) - deleted_ids
    if set(post_seed.keys()) != expected_seed_ids:
        return False
    for row_id in expected_seed_ids:
        expected_row = pre_seed[row_id]
        actual_row = post_seed[row_id]
        if not isinstance(actual_row, dict) or set(actual_row.keys()) != set(columns):
            return False
        for col in columns:
            if not _eq_exact(actual_row.get(col), expected_row.get(col)):
                return False

    new_columns = [col for col in columns if col != "email_id"]
    actual_new = []
    for row in post.get("new", []):
        if not isinstance(row, dict):
            return False
        row = _strip_id(row, "email_id")
        if set(row.keys()) != set(new_columns):
            return False
        actual_new.append(row)

    expected_emails = spec["new_emails"]
    if len(actual_new) != len(expected_emails):
        return False
    if not expected_emails:
        return True

    all_bodies = [
        row.get("body")
        for row in pre_seed.values()
        if isinstance(row, dict) and isinstance(row.get("body"), str)
    ]
    used = [False] * len(actual_new)
    for email_spec in expected_emails:
        found = False
        for index, actual in enumerate(actual_new):
            if used[index]:
                continue
            if _email_row_matches(actual, email_spec, pre_seed, all_bodies):
                used[index] = True
                found = True
                break
        if not found:
            return False
    return all(used)


def _email_row_matches(row, email_spec, pre_seed, all_bodies):
    if row.get("inbox/outbox") != "outbox":
        return False
    if not _timestamp_is_now(row.get("sent_datetime")):
        return False
    recipient = row.get("sender/recipient")
    subject = row.get("subject")
    body = row.get("body")
    if not isinstance(recipient, str) or not isinstance(subject, str) or not isinstance(body, str):
        return False
    kind = email_spec["kind"]
    if kind == "send":
        return (
            recipient.strip().lower() == email_spec["recipient"].lower()
            and subject.strip() == email_spec["subject"].strip()
            and body.strip() == email_spec["body"].strip()
        )
    source = pre_seed.get(email_spec["source_id"])
    if not isinstance(source, dict):
        return False
    original_subject = str(source.get("subject") or "")
    if kind == "reply":
        expected_recipient = str(source.get("sender/recipient") or "").strip().lower()
        base_subject = _strip_subject_prefixes(subject, ["Re:"])
        if recipient.strip().lower() != expected_recipient:
            return False
        if base_subject.lower() != original_subject.strip().lower():
            return False
        return body.strip() == email_spec["body"].strip()
    if kind == "forward":
        expected_recipient = email_spec["recipient"].strip().lower()
        base_subject = _strip_subject_prefixes(subject, ["FW:", "Fwd:"])
        if recipient.strip().lower() != expected_recipient:
            return False
        if base_subject.lower() != original_subject.strip().lower():
            return False
        original_body = source.get("body")
        if not isinstance(original_body, str):
            return False
        return _cover_note_ok(body, original_body, all_bodies)
    return False


def _replay_trace(pre, trace, expected_seed_ids):
    if not isinstance(trace, list):
        return True
    create_tools = {
        "email.send_email": "emails",
        "email.reply_email": "emails",
        "email.forward_email": "emails",
        "calendar.create_event": "calendar_events",
        "customer_relationship_manager.add_customer": "crm_data",
        "project_management.create_task": "project_tasks",
    }
    delete_tools = {
        "email.delete_email": ("emails", "email_id"),
        "calendar.delete_event": ("calendar_events", "event_id"),
        "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
        "project_management.delete_task": ("project_tasks", "task_id"),
    }
    current_ids = {}
    origin = {}
    seed_ids = {}
    for table, id_col in TABLES.items():
        ids = list(pre.get(table, {}).get("seed", {}).keys())
        current_ids[table] = ids
        origin[table] = {row_id: "seed" for row_id in ids}
        seed_ids[table] = set(ids)

    deleted_seed = set()
    sent_then_deleted = False
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        tool = entry.get("tool")
        ok = entry.get("ok")
        if ok is None:
            ok = entry.get("error") in (None, "")
        if not ok:
            continue
        if tool in create_tools:
            table = create_tools[tool]
            ids = current_ids[table]
            if ids:
                new_id = str(max(int(x) for x in ids) + 1).zfill(8)
            else:
                new_id = "00000000"
            ids.append(new_id)
            origin[table][new_id] = "created"
        elif tool in delete_tools:
            table, arg_name = delete_tools[tool]
            args = entry.get("args") if isinstance(entry.get("args"), dict) else {}
            raw_id = args.get(arg_name)
            if raw_id is None:
                continue
            row_id = raw_id if isinstance(raw_id, str) else str(raw_id)
            ids = current_ids[table]
            if row_id in ids:
                ids.remove(row_id)
            if table == "emails" and origin[table].get(row_id) == "created":
                sent_then_deleted = True
            if row_id in seed_ids[table]:
                deleted_seed.add((table, row_id))
            origin[table].pop(row_id, None)
    if sent_then_deleted:
        return False
    for table, ids in expected_seed_ids.items():
        for row_id in ids:
            if (table, row_id) in deleted_seed:
                return False
    return True


def _verify(task_id, pre, post, trace, answer):
    if task_id not in SPECS:
        return "FAIL"
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    spec = SPECS[task_id]

    # Read-only tables and plots.
    for key in ("analytics_data", "directory_emails"):
        if post.get(key) != pre.get(key):
            return "FAIL"
    pre_plots = pre.get("plots_data", {})
    post_plots = post.get("plots_data", {})
    if not isinstance(post_plots, dict):
        return "FAIL"
    if post_plots.get("columns") != pre_plots.get("columns"):
        return "FAIL"
    pre_paths = sorted(pre_plots.get("file_paths", []))
    post_paths = post_plots.get("file_paths")
    if not isinstance(post_paths, list) or sorted(post_paths) != pre_paths:
        return "FAIL"

    for table in ("calendar_events", "crm_data", "project_tasks"):
        if table not in pre or table not in post:
            return "FAIL"
        if not _compare_plain_table(pre[table], post[table], table, spec):
            return "FAIL"

    if "emails" not in pre or "emails" not in post:
        return "FAIL"
    if not _match_email_rows(pre, post["emails"], spec):
        return "FAIL"

    expected_seed_ids = {}
    for table in TABLES:
        deleted = set(spec["delete"].get(table, []))
        expected_seed_ids[table] = set(pre.get(table, {}).get("seed", {}).keys()) - deleted
    if not _replay_trace(pre, trace, expected_seed_ids):
        return "FAIL"

    return "PASS"


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
