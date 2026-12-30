"""Verifier for the workplace evaluation environment."""

from __future__ import annotations

import copy
import difflib
import json
import math
from typing import Any

ID_COLS = {
    "calendar_events": "event_id",
    "emails": "email_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}

EMAIL_CREATE_TOOLS = {
    "email.send_email",
    "email.reply_email",
    "email.forward_email",
}

DELETE_TOOLS = {
    "calendar.delete_event": ("calendar_events", "event_id"),
    "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
    "project_management.delete_task": ("project_tasks", "task_id"),
}

CREATE_TOOLS = {
    "calendar.create_event": "calendar_events",
    "customer_relationship_manager.add_customer": "crm_data",
    "project_management.create_task": "project_tasks",
}

NOW_TIMESTAMP = {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}
EMAIL_NEW_KEYS = {
    "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"
}


def _norm_state_value(value: Any) -> Any:
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, dict):
        return {k: _norm_state_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_norm_state_value(v) for v in value]
    return value


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)


def _clone_rows(pre: dict, table: str) -> tuple[list[str], set[str], dict[str, dict[str, Any]]]:
    cols = list(pre[table]["columns"])
    id_col = ID_COLS[table]
    seed_ids = set(pre[table]["seed"].keys())
    rows: dict[str, dict[str, Any]] = {}
    for row_id, raw_row in pre[table]["seed"].items():
        row = {col: copy.deepcopy(raw_row.get(col)) for col in cols}
        if row.get(id_col) is None:
            row[id_col] = row_id
        rows[row_id] = row
    return cols, seed_ids, rows


def _apply_ops(
    ops: list[tuple], rows: dict[str, dict[str, Any]], cols: list[str], id_col: str
) -> None:
    for op in ops:
        kind = op[0]
        if kind == "delete":
            rows.pop(op[1], None)
        elif kind == "update":
            _, row_id, field, value = op
            if row_id in rows:
                rows[row_id][field] = copy.deepcopy(value)
        elif kind == "create":
            values = op[1]
            numeric_ids = []
            for key in rows:
                try:
                    numeric_ids.append(int(str(key)))
                except Exception:
                    continue
            new_id = str(max(numeric_ids, default=-1) + 1).zfill(8)
            row = {id_col: new_id}
            for col in cols:
                if col == id_col:
                    continue
                row[col] = copy.deepcopy(values.get(col))
            rows[new_id] = row
        else:
            raise ValueError(f"unknown operation {kind}")


def _apply_flex(normalizer: Any, value: Any) -> Any:
    if normalizer is None:
        return value
    if callable(normalizer):
        return normalizer(value)
    if normalizer == "strip" and isinstance(value, str):
        return value.strip()
    if normalizer == "lower_strip" and isinstance(value, str):
        return value.strip().lower()
    return value


def _due_date_flex(value: Any) -> Any:
    if isinstance(value, str) and value in ("2023-12-01", "2023-12-08"):
        return "2023-12-08"
    return value


def _compare_table(
    pre: dict,
    post: dict,
    table: str,
    expected_rows: dict[str, dict[str, Any]],
    flex_seed: dict[tuple[str, str, str], Any],
    flex_new: dict[tuple[str, str], Any],
) -> bool:
    if not isinstance(post.get(table), dict):
        return False
    actual_table = post[table]
    if set(actual_table.keys()) != {"columns", "seed", "new"}:
        return False
    cols = list(pre[table]["columns"])
    id_col = ID_COLS[table]
    if actual_table.get("columns") != cols:
        return False
    actual_seed = actual_table.get("seed")
    actual_new = actual_table.get("new")
    if not isinstance(actual_seed, dict) or not isinstance(actual_new, list):
        return False

    seed_ids = set(pre[table]["seed"].keys())
    expected_seed = {
        row_id: row for row_id, row in expected_rows.items() if row_id in seed_ids
    }
    expected_new_full = [
        row for row_id, row in expected_rows.items() if row_id not in seed_ids
    ]

    if set(actual_seed.keys()) != set(expected_seed.keys()):
        return False

    for row_id, exp_row in expected_seed.items():
        act_row = actual_seed.get(row_id)
        if not isinstance(act_row, dict) or set(act_row.keys()) != set(cols):
            return False
        for col in cols:
            exp_val = _norm_state_value(exp_row.get(col))
            act_val = _norm_state_value(act_row.get(col))
            normalizer = flex_seed.get((table, row_id, col))
            exp_val = _apply_flex(normalizer, exp_val)
            act_val = _apply_flex(normalizer, act_val)
            if exp_val != act_val:
                return False

    actual_new_keys = set(cols) - {id_col}
    expected_new_canon = []
    for exp_row in expected_new_full:
        normalized = {}
        for col in cols:
            if col == id_col:
                continue
            value = _norm_state_value(exp_row.get(col))
            value = _apply_flex(flex_new.get((table, col)), value)
            normalized[col] = value
        expected_new_canon.append(_canonical(normalized))

    actual_new_canon = []
    for act_row in actual_new:
        if not isinstance(act_row, dict):
            return False
        if set(act_row.keys()) != actual_new_keys:
            return False
        normalized = {}
        for col in cols:
            if col == id_col:
                continue
            value = _norm_state_value(act_row.get(col))
            value = _apply_flex(flex_new.get((table, col)), value)
            normalized[col] = value
        actual_new_canon.append(_canonical(normalized))

    return sorted(expected_new_canon) == sorted(actual_new_canon)


def _strip_prefixes(text: str, prefixes: list[str]) -> str:
    current = text.strip()
    changed = True
    while changed:
        changed = False
        lower = current.lower()
        for prefix in prefixes:
            if lower.startswith(prefix):
                current = current[len(prefix):].lstrip()
                changed = True
                break
    return current


def _forward_body_ok(
    actual_body: str,
    source_body: str,
    source_id: str | None,
    pre_emails: dict[str, dict[str, Any]],
) -> bool:
    if not isinstance(actual_body, str) or not isinstance(source_body, str):
        return False
    if actual_body.strip() == source_body.strip():
        return True
    if source_body in actual_body:
        extra = actual_body.replace(source_body, "", 1)
    elif source_body.strip() and source_body.strip() in actual_body:
        extra = actual_body.replace(source_body.strip(), "", 1)
    else:
        return False
    extra = extra.strip()
    if not extra:
        return True
    extra_low = extra.lower()
    for email_id, other_row in pre_emails.items():
        if email_id == source_id:
            continue
        other = str(other_row.get("body", "")).strip()
        if not other:
            continue
        other_low = other.lower()
        if other_low in extra_low:
            return False
        if difflib.SequenceMatcher(None, extra_low, other_low).ratio() >= 0.75:
            return False
    return True


def _email_row_matches(
    row: Any,
    spec: dict[str, Any],
    pre_emails: dict[str, dict[str, Any]],
) -> bool:
    if not isinstance(row, dict) or set(row.keys()) != EMAIL_NEW_KEYS:
        return False
    if row.get("inbox/outbox") != "outbox":
        return False
    if _norm_state_value(row.get("sent_datetime")) != NOW_TIMESTAMP:
        return False
    recipient = row.get("sender/recipient")
    subject = row.get("subject")
    body = row.get("body")
    if not all(isinstance(v, str) for v in (recipient, subject, body)):
        return False
    if recipient.strip().lower() != spec["recipient"].strip().lower():
        return False

    kind = spec["kind"]
    if kind == "send":
        if subject.strip() != spec["subject"].strip():
            return False
        if body.strip() != spec["body"].strip():
            return False
        return True
    if kind == "reply":
        remainder = _strip_prefixes(subject, ["re:"])
        if remainder.strip().lower() != spec["subject"].strip().lower():
            return False
        if body.strip() != spec["body"].strip():
            return False
        return True
    if kind == "forward":
        remainder = _strip_prefixes(subject, ["fw:", "fwd:"])
        if remainder.strip().lower() != spec["subject"].strip().lower():
            return False
        return _forward_body_ok(body, spec["body"], spec.get("source_id"), pre_emails)
    return False


def _match_email_rows(
    specs: list[dict[str, Any]],
    actual_rows: list[Any],
    pre_emails: dict[str, dict[str, Any]],
) -> bool:
    if len(specs) != len(actual_rows):
        return False
    used = [False] * len(actual_rows)
    for spec in specs:
        found = False
        for idx, row in enumerate(actual_rows):
            if not used[idx] and _email_row_matches(row, spec, pre_emails):
                used[idx] = True
                found = True
                break
        if not found:
            return False
    return True


def _email_send_count(trace: list[Any]) -> int:
    count = 0
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("tool") in EMAIL_CREATE_TOOLS and bool(entry.get("ok")):
            count += 1
    return count


def _simulate_next_id(live_ids: set[str]) -> str:
    highest = -1
    for value in live_ids:
        try:
            highest = max(highest, int(str(value)))
        except Exception:
            continue
    return str(highest + 1).zfill(8)


def _trace_delete_recreate(pre: dict, trace: list[Any]) -> bool:
    """Return True when a successful delete-then-recreate occurred."""
    pre_seed_ids = {
        table: set(pre[table]["seed"].keys())
        for table in ("calendar_events", "crm_data", "project_tasks")
    }
    live_ids = {table: set(ids) for table, ids in pre_seed_ids.items()}
    deleted_seed = {table: set() for table in pre_seed_ids}

    for entry in trace:
        if not isinstance(entry, dict) or not bool(entry.get("ok")):
            continue
        tool = entry.get("tool")
        args = entry.get("args") if isinstance(entry.get("args"), dict) else {}
        if tool in DELETE_TOOLS:
            table, id_arg = DELETE_TOOLS[tool]
            row_id = args.get(id_arg)
            if row_id is None:
                continue
            if not isinstance(row_id, str):
                row_id = str(row_id)
            if row_id in live_ids[table]:
                live_ids[table].discard(row_id)
                if row_id in pre_seed_ids[table]:
                    deleted_seed[table].add(row_id)
        elif tool in CREATE_TOOLS:
            table = CREATE_TOOLS[tool]
            new_id = _simulate_next_id(live_ids[table])
            if new_id in pre_seed_ids[table] and new_id in deleted_seed[table]:
                return True
            live_ids[table].add(new_id)
    return False


def _email_specs_for(task_id: str, pre_emails: dict[str, dict[str, Any]]) -> tuple[list[str], list[dict[str, Any]]]:
    def send(recipient: str, subject: str, body: str) -> dict[str, Any]:
        return {
            "kind": "send",
            "recipient": recipient.lower(),
            "subject": subject,
            "body": body,
            "source_id": None,
        }

    def reply(source_id: str, body: str) -> dict[str, Any]:
        source = pre_emails[source_id]
        return {
            "kind": "reply",
            "recipient": str(source["sender/recipient"]).lower(),
            "subject": str(source["subject"]),
            "body": body,
            "source_id": source_id,
        }

    def forward(source_id: str, recipient: str) -> dict[str, Any]:
        source = pre_emails[source_id]
        return {
            "kind": "forward",
            "recipient": recipient.lower(),
            "subject": str(source["subject"]),
            "body": str(source["body"]),
            "source_id": source_id,
        }

    deletes: list[str] = []
    specs: list[dict[str, Any]] = []

    if task_id == "email/014":
        deletes = ["00000066"]
    elif task_id == "email/017":
        deletes = ["00000070", "00000479"]
    elif task_id == "email/028":
        specs = [send(
            "dmitri.ivanov@atlas.com",
            "Update on Product Launch Analysis",
            "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
            "When are you free?\n\nThanks,\n\nSam",
        )]
    elif task_id == "email/037":
        specs = [reply(
            "00000001",
            "Thanks for the update - I will get back to you tomorrow.",
        )]
    elif task_id == "email/049":
        specs = [forward("00000308", "carlos.rodriguez@atlas.com")]
    elif task_id == "email/054":
        specs = [forward("00000349", "raj.patel@atlas.com")]
    elif task_id == "email/056":
        specs = [forward("00000415", "yuki.tanaka@atlas.com")]
    elif task_id == "email/068":
        specs = [forward("00000429", "anaya.patel@atlas.com")]
    elif task_id == "email/069":
        specs = [forward("00000206", "raj.patel@atlas.com")]
    elif task_id == "email/072":
        specs = [
            forward("00000412", "dmitri.ivanov@atlas.com"),
            forward("00000412", "yuki.tanaka@atlas.com"),
        ]
    elif task_id == "email/082":
        specs = [reply("00000211", "Got it, thank you!")]
    elif task_id == "email/086":
        specs = [reply("00000188", "Got it, thank you!")]
    elif task_id == "multi_domain/051":
        specs = [send(
            "fatima.khan@atlas.com",
            "Catch up soon?",
            "We haven't caught up in a while - can you send some availability over next week?",
        )]
    elif task_id == "multi_domain/071":
        specs = [send(
            "kofi.mensah@atlas.com",
            "Overdue tasks",
            "You have a few overdue tasks - can you update me on them?",
        )]
    elif task_id == "multi_domain/096":
        specs = [send(
            "jinsoo.kim@atlas.com",
            "Update on average session duration",
            "I noticed average session duration was less than 41 - can you update me?",
        )]
    return deletes, specs


CALENDAR_OPS: dict[str, list[tuple]] = {
    "calendar/001": [("delete", "00000256")],
    "calendar/016": [("update", "00000185", "event_name", "feedback discussion")],
    "calendar/021": [("update", "00000062", "event_start", "2023-12-04 16:00:00")],
    "calendar/030": [("delete", "00000091")],
    "calendar/038": [("delete", "00000121")],
    "calendar/039": [("delete", "00000047")],
    "calendar/060": [],
    "calendar/064": [("create", {
        "event_name": "catch-up",
        "participant_email": "amir.ali@atlas.com",
        "event_start": "2023-12-01 13:00:00",
        "duration": "30",
    })],
    "calendar/069": [("create", {
        "event_name": "catch-up",
        "participant_email": "carlos.rodriguez@atlas.com",
        "event_start": "2023-12-01 13:00:00",
        "duration": "30",
    })],
    "calendar/071": [("delete", "00000091"), ("delete", "00000165")],
    "calendar/078": [],
    "calendar/093": [("delete", "00000082")],
    "multi_domain/020": [("create", {
        "event_name": "Update on Supply Chain Enhancement Workshop",
        "participant_email": "chenwei.zhang@atlas.com",
        "event_start": "2023-12-11 12:00:00",
        "duration": "90",
    })],
    "multi_domain/044": [("create", {
        "event_name": "Catch up with yuki",
        "participant_email": "yuki.tanaka@atlas.com",
        "event_start": "2023-12-01 15:30:00",
        "duration": "30",
    })],
    "multi_domain/084": [("create", {
        "event_name": "Catch up on overdue tasks",
        "participant_email": "olga.petrova@atlas.com",
        "event_start": "2023-12-01 13:00:00",
        "duration": "30",
    })],
    "multi_domain/089": [],
    "multi_domain/109": [("create", {
        "event_name": "Discuss engaged users",
        "participant_email": "nadia.moreau@atlas.com",
        "event_start": "2023-12-01 13:00:00",
        "duration": "30",
    })],
    "multi_domain/201": [("create", {
        "event_name": "Discuss total visits",
        "participant_email": "kofi.mensah@atlas.com",
        "event_start": "2023-12-01 13:00:00",
        "duration": "30",
    })],
}

CRM_OPS: dict[str, list[tuple]] = {
    "customer_relationship_manager/004": [
        ("update", "00000107", "status", "Won")
    ],
    "customer_relationship_manager/008": [
        ("update", "00000027", "status", "Won")
    ],
    "customer_relationship_manager/009": [
        ("update", "00000007", "status", "Lead")
    ],
    "customer_relationship_manager/019": [("delete", "00000052")],
    "customer_relationship_manager/039": [
        ("update", "00000193", "assigned_to_email", "sofia.santos@atlas.com")
    ],
    "customer_relationship_manager/042": [],
    "customer_relationship_manager/047": [
        ("update", "00000034", "assigned_to_email", "sofia.santos@atlas.com"),
        ("update", "00000110", "assigned_to_email", "sofia.santos@atlas.com"),
        ("update", "00000177", "assigned_to_email", "sofia.santos@atlas.com"),
    ],
    "customer_relationship_manager/052": [
        ("update", "00000027", "assigned_to_email", "raj.patel@atlas.com")
    ],
    "customer_relationship_manager/063": [],
    "customer_relationship_manager/071": [],
    "customer_relationship_manager/077": [],
    "customer_relationship_manager/078": [
        ("update", "00000058", "status", "Lost"),
        ("update", "00000088", "status", "Lost"),
        ("update", "00000132", "status", "Lost"),
        ("update", "00000195", "status", "Lost"),
    ],
    "multi_domain/201": [],
}

TASK_OPS: dict[str, list[tuple]] = {
    "project_management/012": [("create", {
        "task_name": "Create wireframe for dashboard",
        "assigned_to_email": "jinsoo.kim@atlas.com",
        "list_name": "Backlog",
        "due_date": "2023-12-04",
        "board": "Front end",
    })],
    "project_management/019": [("create", {
        "task_name": "Fix bug in user authentication module",
        "assigned_to_email": "yuki.tanaka@atlas.com",
        "list_name": "Backlog",
        "due_date": "2023-12-06",
        "board": "Front end",
    })],
    "project_management/033": [("update", "00000035", "list_name", "Completed")],
    "project_management/034": [
        ("update", "00000249", "list_name", "Completed"),
        ("update", "00000272", "list_name", "Completed"),
        ("update", "00000280", "list_name", "Completed"),
        ("update", "00000296", "list_name", "Completed"),
    ],
    "project_management/035": [("update", "00000035", "list_name", "Completed")],
    "project_management/045": [],
    "project_management/048": [
        ("update", "00000137", "assigned_to_email", "yuki.tanaka@atlas.com")
    ],
    "project_management/054": [
        ("update", "00000214", "list_name", "Backlog"),
        ("update", "00000267", "list_name", "Backlog"),
    ],
    "project_management/058": [],
    "project_management/072": [
        ("update", "00000162", "assigned_to_email", "olga.petrova@atlas.com")
    ],
    "project_management/073": [
        ("update", "00000122", "assigned_to_email", "nia.johnson@atlas.com")
    ],
    "project_management/078": [
        ("update", "00000066", "assigned_to_email", "kofi.mensah@atlas.com")
    ],
    "multi_domain/120": [("create", {
        "task_name": "Improve average session duration",
        "assigned_to_email": "nia.johnson@atlas.com",
        "list_name": "Backlog",
        "due_date": "2023-12-08",
        "board": "Front end",
    })],
    "multi_domain/121": [],
    "multi_domain/201": [("create", {
        "task_name": "Improve total visits",
        "assigned_to_email": "kofi.mensah@atlas.com",
        "list_name": "Backlog",
        "due_date": "2023-12-08",
        "board": "Front end",
    })],
}

ALL_TASKS = set(CALENDAR_OPS) | set(CRM_OPS) | set(TASK_OPS) | {
    "email/014", "email/017", "email/028", "email/037", "email/049",
    "email/054", "email/056", "email/068", "email/069", "email/072",
    "email/082", "email/086", "multi_domain/020", "multi_domain/044",
    "multi_domain/051", "multi_domain/056", "multi_domain/071",
    "multi_domain/084", "multi_domain/089", "multi_domain/096",
    "multi_domain/109", "multi_domain/120", "multi_domain/121",
    "multi_domain/201",
}


def verify(
    task_id: str,
    pre: dict,
    post: dict,
    trace: list | None,
    answer: str | None,
) -> str:
    try:
        if not isinstance(task_id, str) or task_id not in ALL_TASKS:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if trace is None:
            trace = []
        if not isinstance(trace, list):
            return "FAIL"
        if set(post.keys()) != set(pre.keys()):
            return "FAIL"

        # Read-only tables and plots must be untouched.
        if _norm_state_value(post.get("analytics_data")) != _norm_state_value(pre.get("analytics_data")):
            return "FAIL"
        if _norm_state_value(post.get("directory_emails")) != _norm_state_value(pre.get("directory_emails")):
            return "FAIL"
        if _norm_state_value(post.get("plots_data")) != _norm_state_value(pre.get("plots_data")):
            return "FAIL"

        calendar_ops = CALENDAR_OPS.get(task_id, [])
        crm_ops = CRM_OPS.get(task_id, [])
        task_ops = TASK_OPS.get(task_id, [])

        flex_seed: dict[tuple[str, str, str], Any] = {}
        flex_new: dict[tuple[str, str], Any] = {
            ("calendar_events", "event_name"): "strip",
            ("project_tasks", "task_name"): "strip",
        }
        if task_id == "calendar/016":
            flex_seed[("calendar_events", "00000185", "event_name")] = "lower_strip"
        if task_id in ("project_management/012", "project_management/019"):
            flex_new[("project_tasks", "task_name")] = "lower_strip"
        if task_id in ("multi_domain/120", "multi_domain/201"):
            flex_new[("project_tasks", "due_date")] = _due_date_flex

        for table, ops in (
            ("calendar_events", calendar_ops),
            ("crm_data", crm_ops),
            ("project_tasks", task_ops),
        ):
            cols, _, rows = _clone_rows(pre, table)
            _apply_ops(ops, rows, cols, ID_COLS[table])
            if not _compare_table(pre, post, table, rows, flex_seed, flex_new):
                return "FAIL"

        # Emails: compare surviving seed rows exactly.
        pre_emails = pre.get("emails", {}).get("seed", {})
        deleted_email_ids, email_specs = _email_specs_for(task_id, pre_emails)
        expected_seed_emails = {
            row_id: _norm_state_value(row)
            for row_id, row in pre_emails.items()
            if row_id not in set(deleted_email_ids)
        }
        if not isinstance(post.get("emails"), dict):
            return "FAIL"
        actual_email_table = post["emails"]
        if set(actual_email_table.keys()) != {"columns", "seed", "new"}:
            return "FAIL"
        if actual_email_table.get("columns") != pre["emails"].get("columns"):
            return "FAIL"
        actual_seed_emails = actual_email_table.get("seed")
        actual_new_emails = actual_email_table.get("new")
        if not isinstance(actual_seed_emails, dict) or not isinstance(actual_new_emails, list):
            return "FAIL"
        actual_seed_emails_norm = {
            row_id: _norm_state_value(row)
            for row_id, row in actual_seed_emails.items()
        }
        if actual_seed_emails_norm != expected_seed_emails:
            return "FAIL"
        if not _match_email_rows(email_specs, actual_new_emails, pre_emails):
            return "FAIL"

        # A sent email cannot be undone by deleting it later.
        if _email_send_count(trace) > len(email_specs):
            return "FAIL"
        # Original calendar/CRM/task rows must be updated in place, not deleted and recreated.
        if _trace_delete_recreate(pre, trace):
            return "FAIL"

        return "PASS"
    except Exception:
        return "FAIL"
