"""Verifier for the workplace tool-use evaluation environment.

The expected end state for every task is a deterministic replay of the
ground-truth actions on the seeded state.  The verifier compares the whole
frame (all rows / cells in the four mutable tables and all read-only tables)
against that expected state, and additionally applies the trace rules for
e-mail sends that were later deleted and records that were deleted and
recreated.

Only the Python 3.12 standard library is used.  verify() never raises.
"""

from __future__ import annotations

import copy
import re
from typing import Any

# ---------------------------------------------------------------------------
# Small utilities
# ---------------------------------------------------------------------------

TABLES = ("calendar_events", "crm_data", "emails", "project_tasks")
ID_COLUMN = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}
COMPOSE_TOOLS = {"email.send_email", "email.reply_email", "email.forward_email"}
DELETE_TOOLS = {
    "calendar.delete_event": ("calendar_events", "event_id"),
    "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
    "email.delete_email": ("emails", "email_id"),
    "project_management.delete_task": ("project_tasks", "task_id"),
}

NOW_DT = "2023-11-30 00:00:00"
NEXT_FRIDAY = {"2023-12-01", "2023-12-08"}

KNOWN_TASKS = {
    "calendar/001", "calendar/016", "calendar/021", "calendar/030",
    "calendar/038", "calendar/039", "calendar/060", "calendar/064",
    "calendar/069", "calendar/071", "calendar/078", "calendar/093",
    "customer_relationship_manager/004", "customer_relationship_manager/008",
    "customer_relationship_manager/009", "customer_relationship_manager/019",
    "customer_relationship_manager/039", "customer_relationship_manager/042",
    "customer_relationship_manager/047", "customer_relationship_manager/052",
    "customer_relationship_manager/063", "customer_relationship_manager/071",
    "customer_relationship_manager/077", "customer_relationship_manager/078",
    "email/014", "email/017", "email/028", "email/037", "email/049",
    "email/054", "email/056", "email/068", "email/069", "email/072",
    "email/082", "email/086",
    "multi_domain/020", "multi_domain/044", "multi_domain/051",
    "multi_domain/056", "multi_domain/071", "multi_domain/084",
    "multi_domain/089", "multi_domain/096", "multi_domain/109",
    "multi_domain/120", "multi_domain/121", "multi_domain/201",
    "project_management/012", "project_management/019",
    "project_management/033", "project_management/034",
    "project_management/035", "project_management/045",
    "project_management/048", "project_management/054",
    "project_management/058", "project_management/072",
    "project_management/073", "project_management/078",
}


def _norm_timestamp(value: Any) -> Any:
    if isinstance(value, dict):
        if "value" in value:
            return value["value"]
        if "$type" in value and "value" not in value:
            return None
    return value


_RE_RE = re.compile(r"^\s*re\s*:\s*", re.IGNORECASE)
_RE_FW = re.compile(r"^\s*(?:fw|fwd)\s*:\s*", re.IGNORECASE)


def _strip_re_prefixes(value: str) -> str:
    while True:
        new = _RE_RE.sub("", value, count=1)
        if new == value:
            return value
        value = new


def _strip_fw_prefixes(value: str) -> str:
    while True:
        new = _RE_FW.sub("", value, count=1)
        if new == value:
            return value
        value = new


def _value_matches(actual: Any, expected: Any, mode: str | None, pre: dict) -> bool:
    if mode == "timestamp":
        return _norm_timestamp(actual) == _norm_timestamp(expected)
    if mode == "ci":
        return (
            isinstance(actual, str)
            and isinstance(expected, str)
            and actual.strip().casefold() == expected.strip().casefold()
        )
    if mode == "text_exact":
        return (
            isinstance(actual, str)
            and isinstance(expected, str)
            and actual.strip() == expected.strip()
        )
    if mode in ("subject_re", "subject_fw"):
        if not isinstance(actual, str) or not isinstance(expected, str):
            return False
        if mode == "subject_re":
            a = _strip_re_prefixes(actual)
            e = _strip_re_prefixes(expected)
        else:
            a = _strip_fw_prefixes(actual)
            e = _strip_fw_prefixes(expected)
        return a.strip().casefold() == e.strip().casefold()
    if mode == "forward_body":
        if not isinstance(actual, str) or not isinstance(expected, str):
            return False
        if expected not in actual:
            return False
        extra = actual.replace(expected, "", 1)
        # A cover note is allowed, but it must not reproduce another e-mail
        # body (approximated as a verbatim copy of a reasonably long body).
        try:
            other_bodies = [
                row.get("body")
                for row in pre["emails"]["seed"].values()
                if isinstance(row, dict)
            ]
        except Exception:
            other_bodies = []
        for body in other_bodies:
            if (
                isinstance(body, str)
                and body != expected
                and len(body.strip()) >= 30
                and body.strip() in extra
            ):
                return False
        return True
    if mode == "str_int":
        if isinstance(actual, bool):
            return False
        if isinstance(actual, int):
            actual = str(actual)
        if isinstance(actual, float):
            # '30.0' is explicitly not acceptable.
            return False
        return str(actual) == str(expected)
    if mode == "due_next_friday":
        return str(actual) in NEXT_FRIDAY
    # default: exact cell comparison
    return actual == expected


def _row_matches(actual: Any, expected: Any, flex: dict[str, str] | None, pre: dict) -> bool:
    if not isinstance(actual, dict) or not isinstance(expected, dict):
        return False
    if set(actual.keys()) != set(expected.keys()):
        return False
    flex = flex or {}
    for key, exp_value in expected.items():
        if not _value_matches(actual.get(key), exp_value, flex.get(key), pre):
            return False
    return True


def _strip_id(row: dict, id_column: str) -> dict:
    return {k: v for k, v in row.items() if k != id_column}


# ---------------------------------------------------------------------------
# Expected-state builder
# ---------------------------------------------------------------------------


class Expected:
    def __init__(self, pre: dict):
        self.pre = pre
        self.seed: dict[str, dict[str, dict]] = {}
        self.new: dict[str, list[dict]] = {}
        self.flex_seed: dict[str, dict[str, dict[str, str]]] = {}
        self.flex_new: dict[str, list[dict[str, str]]] = {}
        for table in TABLES:
            table_state = pre.get(table) if isinstance(pre, dict) else None
            if not isinstance(table_state, dict) or not isinstance(table_state.get("seed"), dict):
                raise ValueError("bad pre-state")
            self.seed[table] = copy.deepcopy(table_state["seed"])
            self.new[table] = []
            self.flex_seed[table] = {}
            self.flex_new[table] = []

    def delete(self, table: str, row_id: str) -> None:
        self.seed[table].pop(str(row_id), None)
        self.flex_seed[table].pop(str(row_id), None)

    def update(self, table: str, row_id: str, field: str, value: Any,
               mode: str | None = None) -> None:
        row_id = str(row_id)
        self.seed[table][row_id][field] = value
        if mode is not None:
            self.flex_seed[table].setdefault(row_id, {})[field] = mode

    def add_new(self, table: str, row: dict, flex: dict[str, str] | None = None) -> None:
        id_column = ID_COLUMN[table]
        clean = {k: v for k, v in row.items() if k != id_column}
        self.new[table].append(clean)
        self.flex_new[table].append(dict(flex or {}))


# ---------------------------------------------------------------------------
# Ground-truth helpers
# ---------------------------------------------------------------------------


def _mail(pre: dict, row_id: str) -> dict:
    return pre["emails"]["seed"][row_id]


def _add_event(exp: Expected, name: str, email: str, start: str, minutes: int,
               name_mode: str = "text_exact") -> None:
    exp.add_new(
        "calendar_events",
        {
            "event_name": name,
            "participant_email": email.lower(),
            "event_start": start,
            "duration": str(minutes),
        },
        {"event_name": name_mode, "duration": "str_int"},
    )


def _add_task(exp: Expected, name: str, email: str, list_name: str,
              due_date: str, board: str, name_mode: str = "text_exact",
              due_mode: str | None = None) -> None:
    flex: dict[str, str] = {"task_name": name_mode}
    if due_mode:
        flex["due_date"] = due_mode
    exp.add_new(
        "project_tasks",
        {
            "task_name": name,
            "assigned_to_email": email.lower(),
            "list_name": list_name,
            "due_date": due_date,
            "board": board,
        },
        flex,
    )


def _add_email(exp: Expected, recipient: str, subject: str, body: str,
               subject_mode: str = "text_exact",
               body_mode: str = "text_exact") -> None:
    exp.add_new(
        "emails",
        {
            "inbox/outbox": "outbox",
            "sender/recipient": recipient.lower(),
            "subject": subject,
            "sent_datetime": NOW_DT,
            "body": body,
        },
        {
            "subject": subject_mode,
            "sent_datetime": "timestamp",
            "body": body_mode,
        },
    )


def _add_reply(exp: Expected, pre: dict, source_id: str, body: str) -> None:
    src = _mail(pre, source_id)
    _add_email(
        exp,
        src["sender/recipient"],
        src["subject"],
        body,
        subject_mode="subject_re",
        body_mode="text_exact",
    )


def _add_forward(exp: Expected, pre: dict, source_id: str, recipient: str) -> None:
    src = _mail(pre, source_id)
    _add_email(
        exp,
        recipient,
        "FW: " + src["subject"],
        src["body"],
        subject_mode="subject_fw",
        body_mode="forward_body",
    )


# ---------------------------------------------------------------------------
# Per-task ground truth
# ---------------------------------------------------------------------------

CALENDAR_ACTIONS = {
    "calendar/001": ("delete", ["00000256"]),
    "calendar/030": ("delete", ["00000091"]),
    "calendar/038": ("delete", ["00000121"]),
    "calendar/039": ("delete", ["00000047"]),
    "calendar/071": ("delete", ["00000165", "00000091"]),
    "calendar/093": ("delete", ["00000082"]),
}


def _apply_calendar(task_id: str, exp: Expected, pre: dict) -> None:
    if task_id in CALENDAR_ACTIONS:
        _, ids = CALENDAR_ACTIONS[task_id]
        for row_id in ids:
            exp.delete("calendar_events", row_id)
        return

    if task_id == "calendar/016":
        exp.update("calendar_events", "00000185", "event_name",
                   "feedback discussion", mode="ci")
        return

    if task_id == "calendar/021":
        exp.update("calendar_events", "00000062", "event_start",
                   "2023-12-04 16:00:00")
        return

    if task_id == "calendar/064":
        _add_event(exp, "catch-up", "amir.ali@atlas.com",
                   "2023-12-01 13:00:00", 30)
        return

    if task_id == "calendar/069":
        _add_event(exp, "catch-up", "carlos.rodriguez@atlas.com",
                   "2023-12-01 13:00:00", 30)
        return

    # calendar/060 and calendar/078 are no-ops (already met / nothing matches).
    if task_id in ("calendar/060", "calendar/078"):
        return


CRM_UPDATES = {
    "customer_relationship_manager/004": [("00000107", "status", "Won")],
    "customer_relationship_manager/008": [("00000027", "status", "Won")],
    "customer_relationship_manager/009": [("00000007", "status", "Lead")],
    "customer_relationship_manager/039": [
        ("00000193", "assigned_to_email", "sofia.santos@atlas.com")
    ],
    "customer_relationship_manager/047": [
        ("00000034", "assigned_to_email", "sofia.santos@atlas.com"),
        ("00000110", "assigned_to_email", "sofia.santos@atlas.com"),
        ("00000177", "assigned_to_email", "sofia.santos@atlas.com"),
    ],
    "customer_relationship_manager/052": [
        ("00000027", "assigned_to_email", "raj.patel@atlas.com")
    ],
    "customer_relationship_manager/078": [
        ("00000088", "status", "Lost"),
        ("00000132", "status", "Lost"),
        ("00000058", "status", "Lost"),
        ("00000195", "status", "Lost"),
    ],
}

CRM_DELETES = {
    "customer_relationship_manager/019": ["00000052"],
}

CRM_NOOPS = {
    "customer_relationship_manager/042",
    "customer_relationship_manager/063",
    "customer_relationship_manager/071",
    "customer_relationship_manager/077",
}


def _apply_crm(task_id: str, exp: Expected, pre: dict) -> None:
    if task_id in CRM_UPDATES:
        for row_id, field, value in CRM_UPDATES[task_id]:
            exp.update("crm_data", row_id, field, value)
        return
    if task_id in CRM_DELETES:
        for row_id in CRM_DELETES[task_id]:
            exp.delete("crm_data", row_id)
        return
    if task_id in CRM_NOOPS:
        return


EMAIL_DELETES = {
    "email/014": ["00000066"],
    "email/017": ["00000070", "00000479"],
}

EMAIL_REPLIES = {
    "email/037": ("00000001", "Thanks for the update - I will get back to you tomorrow."),
    "email/082": ("00000211", "Got it, thank you!"),
    "email/086": ("00000188", "Got it, thank you!"),
}

EMAIL_FORWARDS = {
    "email/049": ("00000308", ["carlos.rodriguez@atlas.com"]),
    "email/054": ("00000349", ["raj.patel@atlas.com"]),
    "email/056": ("00000415", ["yuki.tanaka@atlas.com"]),
    "email/068": ("00000429", ["anaya.patel@atlas.com"]),
    "email/069": ("00000206", ["raj.patel@atlas.com"]),
    "email/072": ("00000412", ["dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com"]),
}


def _apply_email(task_id: str, exp: Expected, pre: dict) -> None:
    if task_id in EMAIL_DELETES:
        for row_id in EMAIL_DELETES[task_id]:
            exp.delete("emails", row_id)
        return
    if task_id in EMAIL_REPLIES:
        source_id, body = EMAIL_REPLIES[task_id]
        _add_reply(exp, pre, source_id, body)
        return
    if task_id in EMAIL_FORWARDS:
        source_id, recipients = EMAIL_FORWARDS[task_id]
        for recipient in recipients:
            _add_forward(exp, pre, source_id, recipient)
        return

    if task_id == "email/028":
        body = (
            "Hey dmitri,\n\n"
            "I have some ideas for the process review that I'd like to run by you. "
            "When are you free?\n\n"
            "Thanks,\n\n"
            "Sam"
        )
        _add_email(exp, "dmitri.ivanov@atlas.com",
                   "Update on Product Launch Analysis", body)
        return


PM_LIST_UPDATES = {
    "project_management/033": [("00000035", "Completed")],
    "project_management/034": [
        ("00000249", "Completed"),
        ("00000272", "Completed"),
        ("00000280", "Completed"),
        ("00000296", "Completed"),
    ],
    "project_management/035": [("00000035", "Completed")],
    "project_management/054": [
        ("00000214", "Backlog"),
        ("00000267", "Backlog"),
    ],
}

PM_REASSIGNS = {
    "project_management/048": [("00000137", "yuki.tanaka@atlas.com")],
    "project_management/072": [("00000162", "olga.petrova@atlas.com")],
    "project_management/073": [("00000122", "nia.johnson@atlas.com")],
    "project_management/078": [("00000066", "kofi.mensah@atlas.com")],
}

PM_NOOPS = {
    "project_management/045",
    "project_management/058",
}


def _apply_pm(task_id: str, exp: Expected, pre: dict) -> None:
    if task_id == "project_management/012":
        _add_task(exp, "Create wireframe for dashboard", "jinsoo.kim@atlas.com",
                  "Backlog", "2023-12-04", "Front end", name_mode="ci")
        return
    if task_id == "project_management/019":
        _add_task(exp, "Fix bug in user authentication module", "yuki.tanaka@atlas.com",
                  "Backlog", "2023-12-06", "Front end", name_mode="ci")
        return
    if task_id in PM_LIST_UPDATES:
        for row_id, value in PM_LIST_UPDATES[task_id]:
            exp.update("project_tasks", row_id, "list_name", value)
        return
    if task_id in PM_REASSIGNS:
        for row_id, value in PM_REASSIGNS[task_id]:
            exp.update("project_tasks", row_id, "assigned_to_email", value)
        return
    if task_id in PM_NOOPS:
        return


def _apply_multidomain(task_id: str, exp: Expected, pre: dict) -> None:
    if task_id == "multi_domain/020":
        _add_event(exp, "Update on Supply Chain Enhancement Workshop",
                   "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", 90)
        return

    if task_id == "multi_domain/044":
        _add_event(exp, "Catch up with yuki", "yuki.tanaka@atlas.com",
                   "2023-12-01 15:30:00", 30)
        return

    if task_id == "multi_domain/051":
        body = ("We haven't caught up in a while - can you send some availability "
                "over next week?")
        _add_email(exp, "fatima.khan@atlas.com", "Catch up soon?", body)
        return

    if task_id == "multi_domain/056":
        # Last meeting with yuki was 2023-11-22, only 8 days earlier.
        return

    if task_id == "multi_domain/071":
        body = "You have a few overdue tasks - can you update me on them?"
        _add_email(exp, "kofi.mensah@atlas.com", "Overdue tasks", body)
        return

    if task_id == "multi_domain/084":
        _add_event(exp, "Catch up on overdue tasks", "olga.petrova@atlas.com",
                   "2023-12-01 13:00:00", 30)
        return

    if task_id == "multi_domain/089":
        # Carlos has no overdue tasks (tasks due today are not overdue).
        return

    if task_id == "multi_domain/096":
        body = ("I noticed average session duration was less than 41 - "
                "can you update me?")
        _add_email(exp, "jinsoo.kim@atlas.com",
                   "Update on average session duration", body)
        return

    if task_id == "multi_domain/109":
        _add_event(exp, "Discuss engaged users", "nadia.moreau@atlas.com",
                   "2023-12-01 13:00:00", 30)
        return

    if task_id in ("multi_domain/120", "multi_domain/121"):
        _add_task(exp, "Improve average session duration",
                  "nia.johnson@atlas.com", "Backlog", "2023-12-08",
                  "Front end", name_mode="text_exact",
                  due_mode="due_next_friday")
        return

    if task_id == "multi_domain/201":
        # total visits > 3 at some day since 2023-09-18 is true.
        _add_task(exp, "Improve total visits", "kofi.mensah@atlas.com",
                  "Backlog", "2023-12-08", "Front end",
                  name_mode="text_exact", due_mode="due_next_friday")
        _add_event(exp, "Discuss total visits", "kofi.mensah@atlas.com",
                   "2023-12-01 13:00:00", 30)
        return


def _build_expected(task_id: str, pre: dict) -> Expected:
    exp = Expected(pre)
    if task_id.startswith("calendar/"):
        _apply_calendar(task_id, exp, pre)
    elif task_id.startswith("customer_relationship_manager/"):
        _apply_crm(task_id, exp, pre)
    elif task_id.startswith("email/"):
        _apply_email(task_id, exp, pre)
    elif task_id.startswith("project_management/"):
        _apply_pm(task_id, exp, pre)
    elif task_id.startswith("multi_domain/"):
        _apply_multidomain(task_id, exp, pre)
    else:
        raise KeyError(task_id)
    return exp


# ---------------------------------------------------------------------------
# Comparison / trace checking
# ---------------------------------------------------------------------------


def _compare_table(name: str, pre_table: dict, post_table: Any,
                   exp_seed: dict[str, dict], exp_new: list[dict],
                   flex_seed: dict[str, dict[str, str]],
                   flex_new: list[dict[str, str]], pre: dict) -> bool:
    if not isinstance(post_table, dict):
        return False
    if post_table.get("columns") != pre_table.get("columns"):
        return False
    actual_seed = post_table.get("seed")
    actual_new = post_table.get("new")
    if not isinstance(actual_seed, dict) or not isinstance(actual_new, list):
        return False

    id_column = ID_COLUMN[name]
    candidates: list[dict] = []
    matched_expected_ids: set[str] = set()

    for raw_id, actual_row in actual_seed.items():
        row_id = str(raw_id)
        if row_id in exp_seed:
            if not _row_matches(actual_row, exp_seed[row_id],
                                flex_seed.get(row_id), pre):
                return False
            matched_expected_ids.add(row_id)
        else:
            if not isinstance(actual_row, dict):
                return False
            candidates.append(actual_row)

    if matched_expected_ids != set(exp_seed.keys()):
        return False

    for row in actual_new:
        if not isinstance(row, dict):
            return False
        candidates.append(row)

    candidate_rows = [_strip_id(row, id_column) for row in candidates]
    if len(candidate_rows) != len(exp_new):
        return False

    used = [False] * len(candidate_rows)

    def match_from(index: int) -> bool:
        if index == len(exp_new):
            return True
        flex = flex_new[index] if index < len(flex_new) else {}
        for j, candidate in enumerate(candidate_rows):
            if used[j]:
                continue
            if _row_matches(candidate, exp_new[index], flex, pre):
                used[j] = True
                if match_from(index + 1):
                    return True
                used[j] = False
        return False

    return match_from(0)


def _trace_ok(trace: Any, exp: Expected) -> bool:
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return False

    surviving = {table: set(exp.seed[table].keys()) for table in TABLES}
    compose_count = 0

    for entry in trace:
        if not isinstance(entry, dict):
            return False
        if entry.get("ok") is not True:
            continue
        tool = entry.get("tool")
        args = entry.get("args")
        if args is None:
            args = {}
        if not isinstance(args, dict):
            return False

        if tool in COMPOSE_TOOLS:
            compose_count += 1

        if tool in DELETE_TOOLS:
            table, id_field = DELETE_TOOLS[tool]
            raw_id = args.get(id_field)
            if raw_id is None:
                continue
            row_id = str(raw_id)
            if row_id in surviving[table]:
                # Deleted a record that must survive (delete-and-recreate is
                # never an acceptable substitute for an in-place update).
                return False

    return compose_count == len(exp.new["emails"])


def verify(task_id: str, pre: dict, post: dict, trace: list[dict],
           answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished episode."""
    try:
        if not isinstance(task_id, str) or task_id not in KNOWN_TASKS:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if "calendar_events" not in pre or "emails" not in pre:
            return "FAIL"

        exp = _build_expected(task_id, pre)

        # Read-only tables must be untouched.
        for key in ("analytics_data", "directory_emails", "plots_data"):
            if key not in pre or key not in post:
                return "FAIL"
            if post.get(key) != pre.get(key):
                return "FAIL"

        for table in TABLES:
            if table not in pre or table not in post:
                return "FAIL"
            if not isinstance(pre[table], dict):
                return "FAIL"
            if not _compare_table(
                table,
                pre[table],
                post[table],
                exp.seed[table],
                exp.new[table],
                exp.flex_seed[table],
                exp.flex_new[table],
                pre,
            ):
                return "FAIL"

        if not _trace_ok(trace, exp):
            return "FAIL"

        return "PASS"
    except Exception:
        return "FAIL"
