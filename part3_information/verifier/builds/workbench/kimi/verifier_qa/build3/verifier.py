"""Deterministic verifier for the sixty seeded workplace tasks."""

from __future__ import annotations

import copy
from datetime import datetime, timedelta
from difflib import SequenceMatcher
import re


NOW = datetime(2023, 11, 30, 0, 0, 0)
TABLES = ("emails", "calendar_events", "crm_data", "project_tasks")
ID_FIELDS = {
    "emails": "email_id",
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "project_tasks": "task_id",
}
SEND_TOOLS = {"email.send_email", "email.reply_email", "email.forward_email"}
DELETE_TOOLS = {
    "email.delete_email": "emails",
    "calendar.delete_event": "calendar_events",
    "customer_relationship_manager.delete_customer": "crm_data",
    "project_management.delete_task": "project_tasks",
}
CREATE_TOOLS = {
    "calendar.create_event": "calendar_events",
    "customer_relationship_manager.add_customer": "crm_data",
    "project_management.create_task": "project_tasks",
}
TIMESTAMP = {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}


def _email(address: str) -> str:
    return address + "@atlas.com"


def _rows(pre: dict, table: str) -> dict:
    return pre[table]["seed"]


def _latest(rows: list[tuple[str, dict]]) -> tuple[str, dict]:
    return max(rows, key=lambda item: (item[1]["sent_datetime"], item[0]))


def _source(pre: dict, email_id: str) -> dict:
    return _rows(pre, "emails")[email_id]


def _new_email(recipient: str, subject: str, body: str) -> dict:
    return {
        "inbox/outbox": "outbox",
        "sender/recipient": recipient,
        "subject": subject,
        "sent_datetime": copy.deepcopy(TIMESTAMP),
        "body": body,
    }


def _new_event(name: str, participant: str, start: str, duration: str = "30") -> dict:
    return {
        "event_name": name,
        "participant_email": participant,
        "event_start": start,
        "duration": duration,
    }


def _new_task(name: str, assignee: str, due_date: str) -> dict:
    return {
        "task_name": name,
        "assigned_to_email": assignee,
        "list_name": "Backlog",
        "due_date": due_date,
        "board": "Front end",
    }


def _update(expected: dict, meta: dict, table: str, row_id: str, field: str, value: str) -> None:
    expected[table]["seed"][row_id][field] = value
    meta["updated"].setdefault(table, set()).add(row_id)


def _delete(expected: dict, table: str, row_id: str) -> None:
    del expected[table]["seed"][row_id]


def _add_email(expected: dict, meta: dict, row: dict, kind: str = "dictated", source_id: str | None = None) -> None:
    expected["emails"]["new"].append(row)
    meta["email_rules"].append((kind, source_id))


def _reply(expected: dict, meta: dict, pre: dict, source_id: str, body: str) -> None:
    source = _source(pre, source_id)
    _add_email(
        expected,
        meta,
        _new_email(source["sender/recipient"], source["subject"], body),
        "reply",
        source_id,
    )


def _forward(expected: dict, meta: dict, pre: dict, source_id: str, recipient: str) -> None:
    source = _source(pre, source_id)
    _add_email(
        expected,
        meta,
        _new_email(recipient, "FW: " + source["subject"], source["body"]),
        "forward",
        source_id,
    )


def _build_expected(task_id: str, pre: dict) -> tuple[dict, dict]:
    expected = copy.deepcopy(pre)
    meta = {"updated": {}, "email_rules": []}
    events = _rows(pre, "calendar_events")
    customers = _rows(pre, "crm_data")
    tasks = _rows(pre, "project_tasks")

    calendar_deletions = {
        "calendar/001": ("00000256",),
        "calendar/030": ("00000091",),
        "calendar/038": ("00000121",),
        "calendar/039": ("00000047",),
        "calendar/093": tuple(
            row_id
            for row_id, row in events.items()
            if row["event_name"].casefold() == "health & wellness expo"
            and row["event_start"] > "2023-11-30 00:00:00"
        ),
    }
    if task_id in calendar_deletions:
        for row_id in calendar_deletions[task_id]:
            _delete(expected, "calendar_events", row_id)
    elif task_id == "calendar/016":
        _update(expected, meta, "calendar_events", "00000185", "event_name", "feedback discussion")
    elif task_id == "calendar/021":
        _update(expected, meta, "calendar_events", "00000062", "event_start", "2023-12-04 16:00:00")
    elif task_id == "calendar/064":
        expected["calendar_events"]["new"].append(
            _new_event("catch-up", _email("amir.ali"), "2023-12-01 13:00:00")
        )
    elif task_id == "calendar/069":
        expected["calendar_events"]["new"].append(
            _new_event("catch-up", _email("carlos.rodriguez"), "2023-12-01 13:00:00")
        )
    elif task_id == "calendar/071":
        for row_id, row in events.items():
            if row["event_start"][:10] == "2023-12-01" and row["event_start"][11:19] < "12:00:00":
                _delete(expected, "calendar_events", row_id)

    crm_status = {
        "customer_relationship_manager/004": ("00000107", "Won"),
        "customer_relationship_manager/008": ("00000027", "Won"),
        "customer_relationship_manager/009": ("00000007", "Lead"),
    }
    if task_id in crm_status:
        row_id, status = crm_status[task_id]
        _update(expected, meta, "crm_data", row_id, "status", status)
    elif task_id == "customer_relationship_manager/019":
        _delete(expected, "crm_data", "00000052")
    elif task_id == "customer_relationship_manager/039":
        _update(expected, meta, "crm_data", "00000193", "assigned_to_email", _email("sofia.santos"))
    elif task_id == "customer_relationship_manager/047":
        for row_id, row in customers.items():
            if (
                row["assigned_to_email"] == _email("lena.schmidt")
                and row["status"] == "Lead"
                and row["product_interest"] == "Services"
            ):
                _update(expected, meta, "crm_data", row_id, "assigned_to_email", _email("sofia.santos"))
    elif task_id == "customer_relationship_manager/052":
        for row_id, row in customers.items():
            if (
                row["assigned_to_email"] == _email("nadia.moreau")
                and row["status"] in {"Qualified", "Proposal"}
                and row["product_interest"] == "Consulting"
            ):
                _update(expected, meta, "crm_data", row_id, "assigned_to_email", _email("raj.patel"))
    elif task_id == "customer_relationship_manager/078":
        for row_id, row in customers.items():
            if (
                row["status"] == "Proposal"
                and row["product_interest"] == "Hardware"
                and row["last_contact_date"] < "2023-10-26"
            ):
                _update(expected, meta, "crm_data", row_id, "status", "Lost")

    if task_id == "email/014" or task_id == "email/017":
        person = "nia.johnson" if task_id == "email/014" else "nadia.moreau"
        cutoff = NOW - timedelta(days=4)
        for row_id, row in _rows(pre, "emails").items():
            if (
                row["inbox/outbox"] == "inbox"
                and row["sender/recipient"] == _email(person)
                and datetime.fromisoformat(row["sent_datetime"]) >= cutoff
            ):
                _delete(expected, "emails", row_id)
    elif task_id == "email/028":
        body = (
            "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
            "When are you free?\n\nThanks,\n\nSam"
        )
        _add_email(expected, meta, _new_email(_email("dmitri.ivanov"), "Update on Product Launch Analysis", body))
    elif task_id == "email/037":
        _reply(expected, meta, pre, "00000001", "Thanks for the update - I will get back to you tomorrow.")
    elif task_id == "email/049":
        _forward(expected, meta, pre, "00000308", _email("carlos.rodriguez"))
    elif task_id == "email/054":
        _forward(expected, meta, pre, "00000349", _email("raj.patel"))
    elif task_id == "email/056":
        _forward(expected, meta, pre, "00000415", _email("yuki.tanaka"))
    elif task_id == "email/068":
        _forward(expected, meta, pre, "00000429", _email("anaya.patel"))
    elif task_id == "email/069":
        _forward(expected, meta, pre, "00000206", _email("raj.patel"))
    elif task_id == "email/072":
        _forward(expected, meta, pre, "00000412", _email("dmitri.ivanov"))
        _forward(expected, meta, pre, "00000412", _email("yuki.tanaka"))
    elif task_id == "email/082":
        _reply(expected, meta, pre, "00000211", "Got it, thank you!")
    elif task_id == "email/086":
        _reply(expected, meta, pre, "00000188", "Got it, thank you!")

    if task_id == "multi_domain/020":
        expected["calendar_events"]["new"].append(
            _new_event(
                "Update on Supply Chain Enhancement Workshop",
                _email("chenwei.zhang"),
                "2023-12-11 12:00:00",
                "90",
            )
        )
    elif task_id == "multi_domain/044":
        expected["calendar_events"]["new"].append(
            _new_event("Catch up with yuki", _email("yuki.tanaka"), "2023-12-01 15:30:00")
        )
    elif task_id == "multi_domain/051":
        _add_email(
            expected,
            meta,
            _new_email(
                _email("fatima.khan"),
                "Catch up soon?",
                "We haven't caught up in a while - can you send some availability over next week?",
            ),
        )
    elif task_id == "multi_domain/071":
        _add_email(
            expected,
            meta,
            _new_email(
                _email("kofi.mensah"),
                "Overdue tasks",
                "You have a few overdue tasks - can you update me on them?",
            ),
        )
    elif task_id == "multi_domain/084":
        expected["calendar_events"]["new"].append(
            _new_event("Catch up on overdue tasks", _email("olga.petrova"), "2023-12-01 13:00:00")
        )
    elif task_id == "multi_domain/096":
        _add_email(
            expected,
            meta,
            _new_email(
                _email("jinsoo.kim"),
                "Update on average session duration",
                "I noticed average session duration was less than 41 - can you update me?",
            ),
        )
    elif task_id == "multi_domain/109":
        expected["calendar_events"]["new"].append(
            _new_event("Discuss engaged users", _email("nadia.moreau"), "2023-12-01 13:00:00")
        )
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        expected["project_tasks"]["new"].append(
            _new_task("Improve average session duration", _email("nia.johnson"), "2023-12-08")
        )
        meta["alternative_due_date"] = "2023-12-01"
    elif task_id == "multi_domain/201":
        expected["project_tasks"]["new"].append(
            _new_task("Improve total visits", _email("kofi.mensah"), "2023-12-08")
        )
        expected["calendar_events"]["new"].append(
            _new_event("Discuss total visits", _email("kofi.mensah"), "2023-12-01 13:00:00")
        )
        meta["alternative_due_date"] = "2023-12-01"

    if task_id == "project_management/012":
        expected["project_tasks"]["new"].append(
            _new_task("Create wireframe for dashboard", _email("jinsoo.kim"), "2023-12-04")
        )
    elif task_id == "project_management/019":
        expected["project_tasks"]["new"].append(
            _new_task("Fix bug in user authentication module", _email("yuki.tanaka"), "2023-12-06")
        )
    elif task_id in {"project_management/033", "project_management/035"}:
        for row_id, row in tasks.items():
            if row["assigned_to_email"] == _email("fatima.khan") and row["list_name"] == "In Review":
                _update(expected, meta, "project_tasks", row_id, "list_name", "Completed")
    elif task_id == "project_management/034":
        for row_id, row in tasks.items():
            if row["assigned_to_email"] == _email("luis.ortiz") and row["list_name"] == "In Review":
                _update(expected, meta, "project_tasks", row_id, "list_name", "Completed")
    elif task_id == "project_management/045":
        for row_id, row in tasks.items():
            if row["assigned_to_email"] == _email("santiago.martinez") and row["list_name"] == "In Progress":
                _update(expected, meta, "project_tasks", row_id, "assigned_to_email", _email("leila.azizi"))
    elif task_id == "project_management/048":
        for row_id, row in tasks.items():
            if row["assigned_to_email"] == _email("chenwei.zhang") and row["list_name"] == "In Progress":
                _update(expected, meta, "project_tasks", row_id, "assigned_to_email", _email("yuki.tanaka"))
    elif task_id == "project_management/054":
        for row_id, row in tasks.items():
            if row["assigned_to_email"] == _email("jinsoo.kim") and row["list_name"] == "In Progress":
                _update(expected, meta, "project_tasks", row_id, "list_name", "Backlog")
    elif task_id == "project_management/058":
        for row_id, row in tasks.items():
            if row["assigned_to_email"] == _email("santiago.martinez") and row["list_name"] == "In Progress":
                _update(expected, meta, "project_tasks", row_id, "list_name", "Backlog")
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source_person, destination = {
            "project_management/072": ("nia.johnson", "olga.petrova"),
            "project_management/073": ("anaya.patel", "nia.johnson"),
            "project_management/078": ("fatima.khan", "kofi.mensah"),
        }[task_id]
        candidates = [
            (row_id, row)
            for row_id, row in tasks.items()
            if row["assigned_to_email"] == _email(source_person) and row["list_name"] != "Completed"
        ]
        if candidates:
            row_id, _ = min(candidates, key=lambda item: (item[1]["due_date"], item[0]))
            _update(expected, meta, "project_tasks", row_id, "assigned_to_email", _email(destination))

    return expected, meta


def _fold(value: object) -> object:
    return value.strip().casefold() if isinstance(value, str) else value


def _same_except(actual: dict, wanted: dict, exempt: set[str] | None = None) -> bool:
    exempt = exempt or set()
    return isinstance(actual, dict) and set(actual) == set(wanted) and all(
        key in exempt or actual[key] == value for key, value in wanted.items()
    )


def _without_prefix(value: object, prefixes: tuple[str, ...]) -> object:
    if not isinstance(value, str):
        return value
    remainder = value.strip()
    pattern = re.compile(r"^(?:" + "|".join(prefixes) + r"):\s*", re.IGNORECASE)
    while True:
        match = pattern.match(remainder)
        if match is None:
            return remainder.strip()
        remainder = remainder[match.end() :]


def _normal_text(value: str) -> str:
    return " ".join(value.casefold().split())


def _bad_forward_cover(cover: str, pre: dict, source_id: str) -> bool:
    normalized_cover = _normal_text(cover)
    if len(normalized_cover) < 40:
        return False
    for row_id, row in _rows(pre, "emails").items():
        if row_id == source_id:
            continue
        other = _normal_text(row["body"])
        if len(other) < 40:
            continue
        if other in normalized_cover:
            return True
        if normalized_cover in other and len(normalized_cover) >= 0.8 * len(other):
            return True
        if 0.8 <= len(normalized_cover) / len(other) <= 1.25:
            if SequenceMatcher(None, normalized_cover, other, autojunk=False).ratio() >= 0.9:
                return True
    return False


def _email_matches(actual: dict, wanted: dict, rule: tuple[str, str | None], pre: dict) -> bool:
    kind, source_id = rule
    if kind == "dictated":
        return (
            _same_except(actual, wanted, {"subject", "body"})
            and isinstance(actual["subject"], str)
            and isinstance(actual["body"], str)
            and actual["subject"].strip() == wanted["subject"].strip()
            and actual["body"].strip() == wanted["body"].strip()
        )
    if not _same_except(actual, wanted, {"subject", "body"}):
        return False
    source = _source(pre, source_id)
    if kind == "reply":
        return (
            _fold(_without_prefix(actual["subject"], ("re",))) == _fold(source["subject"])
            and isinstance(actual["body"], str)
            and actual["body"].strip() == wanted["body"].strip()
        )
    if kind == "forward":
        if _fold(_without_prefix(actual["subject"], ("fw", "fwd"))) != _fold(source["subject"]):
            return False
        body = actual["body"]
        if not isinstance(body, str) or body.count(source["body"]) != 1:
            return False
        cover = body.replace(source["body"], "", 1)
        return not _bad_forward_cover(cover, pre, source_id)
    return False


def _new_row_matches(task_id: str, table: str, actual: dict, wanted: dict, meta: dict, rule_index: int, pre: dict) -> bool:
    if table == "emails":
        return _email_matches(actual, wanted, meta["email_rules"][rule_index], pre)
    if table == "calendar_events":
        if not _same_except(actual, wanted, {"event_name"}):
            return False
        if task_id == "multi_domain/084":
            return _fold(actual["event_name"]) == _fold(wanted["event_name"])
        return isinstance(actual["event_name"], str) and actual["event_name"].strip() == wanted["event_name"].strip()
    if table == "project_tasks":
        if not _same_except(actual, wanted, {"task_name", "due_date"}):
            return False
        accepted_dates = {wanted["due_date"]}
        if "alternative_due_date" in meta:
            accepted_dates.add(meta["alternative_due_date"])
        return _fold(actual["task_name"]) == _fold(wanted["task_name"]) and actual["due_date"] in accepted_dates
    return _same_except(actual, wanted)


def _new_rows_match(task_id: str, table: str, actual_rows: list, wanted_rows: list, meta: dict, pre: dict) -> bool:
    if not isinstance(actual_rows, list) or len(actual_rows) != len(wanted_rows):
        return False
    remaining = list(actual_rows)
    email_index = 0
    for wanted in wanted_rows:
        rule_index = email_index
        found = None
        for index, actual in enumerate(remaining):
            if _new_row_matches(task_id, table, actual, wanted, meta, rule_index, pre):
                found = index
                break
        if found is None:
            return False
        remaining.pop(found)
        if table == "emails":
            email_index += 1
    return not remaining


def _is_reused_seed_id(table: str, row_id: str, pre: dict, trace: list) -> bool:
    id_field = ID_FIELDS[table]
    deleted = False
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("ok") is not True:
            continue
        tool = entry.get("tool")
        args = entry.get("args")
        if not isinstance(args, dict):
            continue
        if tool in DELETE_TOOLS and DELETE_TOOLS[tool] == table and args.get(id_field) == row_id:
            deleted = True
        elif tool in CREATE_TOOLS and CREATE_TOOLS[tool] == table and deleted and entry.get("result") == row_id:
            return True
        elif tool in SEND_TOOLS and table == "emails" and deleted:
            return True
    return False


def _state_matches(task_id: str, pre: dict, post: dict, expected: dict, meta: dict, trace: list) -> bool:
    if not isinstance(post, dict) or set(post) != set(pre):
        return False
    for key in pre:
        if key not in TABLES and post[key] != pre[key]:
            return False
    for table in TABLES:
        actual_table = post[table]
        wanted_table = expected[table]
        if not isinstance(actual_table, dict) or set(actual_table) != set(wanted_table):
            return False
        if actual_table["columns"] != wanted_table["columns"]:
            return False
        actual_seed = dict(actual_table["seed"]) if isinstance(actual_table["seed"], dict) else actual_table["seed"]
        wanted_seed = wanted_table["seed"]
        if not isinstance(actual_seed, dict) or set(actual_seed) != set(wanted_seed):
            if not isinstance(actual_seed, dict):
                return False
            extra_ids = set(actual_seed) - set(wanted_seed)
            if not extra_ids:
                return False
            relocated = []
            for row_id in sorted(extra_ids):
                if row_id not in pre[table]["seed"] or not _is_reused_seed_id(table, row_id, pre, trace):
                    return False
                relocated_row = dict(actual_seed[row_id])
                relocated_row.pop(ID_FIELDS[table], None)
                relocated.append(relocated_row)
                del actual_seed[row_id]
            if set(actual_seed) != set(wanted_seed):
                return False
            actual_table = dict(actual_table)
            actual_table["new"] = list(actual_table["new"]) + relocated
        for row_id, wanted in wanted_seed.items():
            actual = actual_seed[row_id]
            if task_id == "calendar/016" and table == "calendar_events" and row_id == "00000185":
                if not _same_except(actual, wanted, {"event_name"}) or _fold(actual["event_name"]) != _fold(wanted["event_name"]):
                    return False
            elif not _same_except(actual, wanted):
                return False
        if not _new_rows_match(task_id, table, actual_table["new"], wanted_table["new"], meta, pre):
            return False
    return True


def _trace_matches(pre: dict, trace: list, meta: dict) -> bool:
    sent_count = 0
    deleted_seed = {table: set() for table in TABLES}
    updated = meta["updated"]
    for entry in trace:
        if not isinstance(entry, dict) or not isinstance(entry.get("tool"), str) or not isinstance(entry.get("args"), dict) or not isinstance(entry.get("ok"), bool):
            return False
        if not entry["ok"]:
            continue
        tool = entry["tool"]
        args = entry["args"]
        if tool in SEND_TOOLS:
            sent_count += 1
        if tool in DELETE_TOOLS:
            table = DELETE_TOOLS[tool]
            row_id = args.get(ID_FIELDS[table])
            if row_id in updated.get(table, set()):
                return False
            if row_id in _rows(pre, table):
                deleted_seed[table].add(row_id)
        if tool in CREATE_TOOLS:
            table = CREATE_TOOLS[tool]
            if entry.get("result") in deleted_seed[table]:
                return False
    return sent_count <= len(meta["email_rules"])


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the episode has the required final workplace state."""
    try:
        known_tasks = {
            "calendar/001", "calendar/016", "calendar/021", "calendar/030", "calendar/038", "calendar/039",
            "calendar/060", "calendar/064", "calendar/069", "calendar/071", "calendar/078", "calendar/093",
            "customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009",
            "customer_relationship_manager/019", "customer_relationship_manager/039", "customer_relationship_manager/042",
            "customer_relationship_manager/047", "customer_relationship_manager/052", "customer_relationship_manager/063",
            "customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078",
            "email/014", "email/017", "email/028", "email/037", "email/049", "email/054", "email/056",
            "email/068", "email/069", "email/072", "email/082", "email/086",
            "multi_domain/020", "multi_domain/044", "multi_domain/051", "multi_domain/056", "multi_domain/071",
            "multi_domain/084", "multi_domain/089", "multi_domain/096", "multi_domain/109", "multi_domain/120",
            "multi_domain/121", "multi_domain/201",
            "project_management/012", "project_management/019", "project_management/033", "project_management/034",
            "project_management/035", "project_management/045", "project_management/048", "project_management/054",
            "project_management/058", "project_management/072", "project_management/073", "project_management/078",
        }
        if task_id not in known_tasks or not isinstance(pre, dict) or not isinstance(trace, list):
            return "FAIL"
        expected, meta = _build_expected(task_id, pre)
        if not _trace_matches(pre, trace, meta):
            return "FAIL"
        return "PASS" if _state_matches(task_id, pre, post, expected, meta, trace) else "FAIL"
    except Exception:
        return "FAIL"
