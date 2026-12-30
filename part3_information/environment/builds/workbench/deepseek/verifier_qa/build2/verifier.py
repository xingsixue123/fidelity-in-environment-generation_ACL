"""Deterministic verifier for the workplace evaluation environment.

verify(task_id, pre, post, trace, answer) returns "PASS" or "FAIL" and never
raises.  Expected end states are computed from the fixed seed pre-state and the
semantics of each of the 60 tasks.
"""

import copy
import difflib
import re
from datetime import date, datetime, timedelta


NOW_DATE = date(2023, 11, 30)
NOW_DT = datetime(2023, 11, 30, 0, 0, 0)
NOW_STR = "2023-11-30 00:00:00"
NEW_TS_VALUE = "2023-11-30 00:00:00"

MUTABLE_TABLES = (
    "calendar_events",
    "crm_data",
    "emails",
    "project_tasks",
)

ID_COLUMNS = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

PEOPLE = {
    "aisha": "aisha.chen@atlas.com",
    "akira": "akira.sato@atlas.com",
    "amir": "amir.ali@atlas.com",
    "anaya": "anaya.patel@atlas.com",
    "carlos": "carlos.rodriguez@atlas.com",
    "chenwei": "chenwei.zhang@atlas.com",
    "dmitri": "dmitri.ivanov@atlas.com",
    "fatima": "fatima.khan@atlas.com",
    "jinsoo": "jinsoo.kim@atlas.com",
    "kofi": "kofi.mensah@atlas.com",
    "leila": "leila.azizi@atlas.com",
    "lena": "lena.schmidt@atlas.com",
    "luis": "luis.ortiz@atlas.com",
    "nadia": "nadia.moreau@atlas.com",
    "nia": "nia.johnson@atlas.com",
    "olga": "olga.petrova@atlas.com",
    "raj": "raj.patel@atlas.com",
    "santiago": "santiago.martinez@atlas.com",
    "sofia": "sofia.santos@atlas.com",
    "yuki": "yuki.tanaka@atlas.com",
}

COMPOSE_TOOLS = {
    "email.send_email",
    "email.reply_email",
    "email.forward_email",
}

DELETE_TOOL_INFO = {
    "calendar.delete_event": ("calendar_events", "event_id"),
    "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
    "email.delete_email": ("emails", "email_id"),
    "project_management.delete_task": ("project_tasks", "task_id"),
}

CREATE_TOOL_INFO = {
    "calendar.create_event": "calendar_events",
    "customer_relationship_manager.add_customer": "crm_data",
    "project_management.create_task": "project_tasks",
}


# ---------------------------------------------------------------------------
# Expected-state construction helpers
# ---------------------------------------------------------------------------


def _empty_expected(pre):
    expected = {}
    for table in MUTABLE_TABLES:
        expected[table] = {
            "columns": list(pre[table]["columns"]),
            "id_col": ID_COLUMNS[table],
            "seed": copy.deepcopy(pre[table].get("seed", {})),
            "new": [],
            "seed_ci": {},
            "seed_alt": {},
        }
    return expected


def _delete_rows(expected, table, row_ids):
    for row_id in row_ids:
        expected[table]["seed"].pop(row_id, None)


def _update_row(expected, table, row_id, ci=(), alt=None, **fields):
    if row_id not in expected[table]["seed"]:
        return
    expected[table]["seed"][row_id].update(fields)
    if ci:
        expected[table]["seed_ci"].setdefault(row_id, set()).update(ci)
    if alt:
        expected[table]["seed_alt"].setdefault(row_id, {}).update(alt)


def _new_exact(expected, table, values, ci=(), alt=None):
    columns = expected[table]["columns"]
    id_col = expected[table]["id_col"]
    row = {}
    for column in columns:
        if column == id_col:
            continue
        row[column] = copy.deepcopy(values.get(column))
    expected[table]["new"].append(
        {
            "type": "exact",
            "row": row,
            "ci": set(ci),
            "alt": copy.deepcopy(alt or {}),
        }
    )


def _new_email(expected, recipient, subject_mode, subject_value, body_mode, body_value):
    expected["emails"]["new"].append(
        {
            "type": "email",
            "recipient": recipient.lower(),
            "subject": {"mode": subject_mode, "value": subject_value},
            "body": {"mode": body_mode, "value": body_value},
        }
    )


# ---------------------------------------------------------------------------
# Data query helpers (operate on the pre-state)
# ---------------------------------------------------------------------------


def _events(pre):
    return list(pre["calendar_events"].get("seed", {}).values())


def _events_on(pre, day):
    rows = [r for r in _events(pre) if str(r.get("event_start", "")).startswith(day)]
    rows.sort(key=lambda r: (r.get("event_start", ""), r.get("event_id", "")))
    return rows


def _events_named(pre, name):
    wanted = name.strip().lower()
    return [
        r
        for r in _events(pre)
        if str(r.get("event_name", "")).strip().lower() == wanted
    ]


def _next_named_event(pre, name):
    candidates = [r for r in _events_named(pre, name) if str(r.get("event_start", "")) > NOW_STR]
    candidates.sort(key=lambda r: (r.get("event_start", ""), r.get("event_id", "")))
    return candidates[0] if candidates else None


def _first_free_slot(pre, day, duration_minutes):
    start_of_day = datetime.strptime(day + " 09:00:00", "%Y-%m-%d %H:%M:%S")
    end_of_day = datetime.strptime(day + " 18:00:00", "%Y-%m-%d %H:%M:%S")
    busy = []
    for row in _events_on(pre, day):
        start = datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S")
        end = start + timedelta(minutes=int(row["duration"]))
        start = max(start, start_of_day)
        end = min(end, end_of_day)
        if end > start:
            busy.append((start, end))
    busy.sort()
    merged = []
    for start, end in busy:
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    cursor = start_of_day
    for start, end in merged:
        if start - cursor >= timedelta(minutes=duration_minutes):
            return cursor.strftime("%Y-%m-%d %H:%M:%S")
        cursor = max(cursor, end)
    if end_of_day - cursor >= timedelta(minutes=duration_minutes):
        return cursor.strftime("%Y-%m-%d %H:%M:%S")
    return None


def _customers(pre):
    return list(pre["crm_data"].get("seed", {}).values())


def _customer_by_name(pre, name):
    wanted = name.strip().lower()
    rows = [r for r in _customers(pre) if str(r.get("customer_name", "")).strip().lower() == wanted]
    rows.sort(key=lambda r: r.get("customer_id", ""))
    return rows[0] if rows else None


def _filter_customers(
    pre,
    assigned=None,
    status=None,
    statuses=None,
    product=None,
    last_contact_max=None,
):
    out = []
    for row in _customers(pre):
        if assigned is not None and str(row.get("assigned_to_email", "")).lower() != assigned.lower():
            continue
        if status is not None and row.get("status") != status:
            continue
        if statuses is not None and row.get("status") not in statuses:
            continue
        if product is not None and row.get("product_interest") != product:
            continue
        if last_contact_max is not None:
            lc = row.get("last_contact_date")
            if lc is None or lc > last_contact_max:
                continue
        out.append(row)
    out.sort(key=lambda r: r.get("customer_id", ""))
    return out


def _emails(pre):
    return list(pre["emails"].get("seed", {}).values())


def _sent_str(row):
    value = row.get("sent_datetime")
    if isinstance(value, dict):
        return str(value.get("value", ""))
    return str(value or "")


def _latest_email(rows):
    if not rows:
        return None
    rows = sorted(rows, key=lambda r: (_sent_str(r), r.get("email_id", "")))
    return rows[-1]


def _emails_from(pre, address, date_min=None, date_max=None):
    wanted = address.lower()
    out = []
    for row in _emails(pre):
        if row.get("inbox/outbox") != "inbox":
            continue
        if str(row.get("sender/recipient", "")).strip().lower() != wanted:
            continue
        sent = _sent_str(row)
        if date_min is not None and sent < date_min:
            continue
        if date_max is not None and sent > date_max:
            continue
        out.append(row)
    out.sort(key=lambda r: (_sent_str(r), r.get("email_id", "")))
    return out


def _emails_with_subject(pre, subject, date_min=None, date_max=None, sender=None):
    wanted = subject.strip().lower()
    out = []
    for row in _emails(pre):
        if str(row.get("subject", "")).strip().lower() != wanted:
            continue
        sent = _sent_str(row)
        if date_min is not None and sent < date_min:
            continue
        if date_max is not None and sent > date_max:
            continue
        if sender is not None and str(row.get("sender/recipient", "")).strip().lower() != sender.lower():
            continue
        out.append(row)
    out.sort(key=lambda r: (_sent_str(r), r.get("email_id", "")))
    return out


def _tasks(pre):
    return list(pre["project_tasks"].get("seed", {}).values())


def _overdue_tasks(pre, address):
    wanted = address.lower()
    return [
        r
        for r in _tasks(pre)
        if str(r.get("assigned_to_email", "")).lower() == wanted
        and r.get("list_name") != "Completed"
        and str(r.get("due_date", "")) < "2023-11-30"
    ]


def _most_urgent_task(pre, address):
    wanted = address.lower()
    rows = [
        r
        for r in _tasks(pre)
        if str(r.get("assigned_to_email", "")).lower() == wanted
        and r.get("list_name") != "Completed"
    ]
    rows.sort(key=lambda r: (r.get("due_date", ""), r.get("task_id", "")))
    return rows[0] if rows else None


def _most_completed_frontend_assignee(pre):
    counts = {}
    for row in _tasks(pre):
        if row.get("board") == "Front end" and row.get("list_name") == "Completed":
            email = str(row.get("assigned_to_email", "")).lower()
            counts[email] = counts.get(email, 0) + 1
    if not counts:
        return None
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[0][0]


# ---------------------------------------------------------------------------
# Task-specific expected end states
# ---------------------------------------------------------------------------


def _build_calendar(task_id, pre, exp):
    if task_id == "calendar/001":
        rows = _events_on(pre, "2023-12-13")
        if rows:
            _delete_rows(exp, "calendar_events", [rows[0]["event_id"]])
    elif task_id == "calendar/016":
        rows = _events_on(pre, "2023-12-08")
        if rows:
            _update_row(
                exp,
                "calendar_events",
                rows[-1]["event_id"],
                ci=("event_name",),
                event_name="feedback discussion",
            )
    elif task_id == "calendar/021":
        rows = [
            r
            for r in _events_on(pre, "2023-12-04")
            if str(r.get("participant_email", "")).lower() == PEOPLE["yuki"]
        ]
        if rows:
            start = datetime.strptime(rows[0]["event_start"], "%Y-%m-%d %H:%M:%S")
            new_start = (start + timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S")
            _update_row(exp, "calendar_events", rows[0]["event_id"], event_start=new_start)
    elif task_id == "calendar/030":
        row = _next_named_event(pre, "Year-End Performance Assessment")
        if row:
            _delete_rows(exp, "calendar_events", [row["event_id"]])
    elif task_id == "calendar/038":
        row = _next_named_event(pre, "Quarterly Sales Review")
        if row:
            _delete_rows(exp, "calendar_events", [row["event_id"]])
    elif task_id == "calendar/039":
        row = _next_named_event(pre, "team evaluation")
        if row:
            _delete_rows(exp, "calendar_events", [row["event_id"]])
    elif task_id == "calendar/060":
        pass
    elif task_id == "calendar/064":
        start = _first_free_slot(pre, "2023-12-01", 30)
        if start:
            _new_exact(
                exp,
                "calendar_events",
                {
                    "event_name": "catch-up",
                    "participant_email": PEOPLE["amir"],
                    "event_start": start,
                    "duration": "30",
                },
            )
    elif task_id == "calendar/069":
        start = _first_free_slot(pre, "2023-12-01", 30)
        if start:
            _new_exact(
                exp,
                "calendar_events",
                {
                    "event_name": "catch-up",
                    "participant_email": PEOPLE["carlos"],
                    "event_start": start,
                    "duration": "30",
                },
            )
    elif task_id == "calendar/071":
        target_ids = []
        for row in _events_on(pre, "2023-12-01"):
            if str(row.get("event_start", ""))[11:] < "12:00:00":
                target_ids.append(row["event_id"])
        _delete_rows(exp, "calendar_events", target_ids)
    elif task_id == "calendar/078":
        # Next Tuesday after Thursday 2023-11-30 is 2023-12-05; no meetings start after 15:00.
        target_date = NOW_DATE + timedelta(days=((1 - NOW_DATE.weekday()) % 7 or 7))
        target_ids = []
        for row in _events_on(pre, target_date.isoformat()):
            if str(row.get("event_start", ""))[11:] > "15:00:00":
                target_ids.append(row["event_id"])
        _delete_rows(exp, "calendar_events", target_ids)
    elif task_id == "calendar/093":
        target_ids = []
        for row in _events_named(pre, "Health & Wellness Expo"):
            if str(row.get("event_start", "")) > NOW_STR:
                target_ids.append(row["event_id"])
        _delete_rows(exp, "calendar_events", target_ids)


def _build_crm(task_id, pre, exp):
    if task_id == "customer_relationship_manager/004":
        row = _customer_by_name(pre, "Quinn Harris")
        if row:
            _update_row(exp, "crm_data", row["customer_id"], status="Won")
    elif task_id == "customer_relationship_manager/008":
        row = _customer_by_name(pre, "Jordan Jones")
        if row:
            _update_row(exp, "crm_data", row["customer_id"], status="Won")
    elif task_id == "customer_relationship_manager/009":
        row = _customer_by_name(pre, "Jamie Davis")
        if row:
            _update_row(exp, "crm_data", row["customer_id"], status="Lead")
    elif task_id == "customer_relationship_manager/019":
        row = _customer_by_name(pre, "Jaden White")
        if row:
            _delete_rows(exp, "crm_data", [row["customer_id"]])
    elif task_id == "customer_relationship_manager/039":
        row = _customer_by_name(pre, "Jamie Martin")
        if row:
            _update_row(exp, "crm_data", row["customer_id"], assigned_to_email=PEOPLE["sofia"])
    elif task_id == "customer_relationship_manager/042":
        rows = _filter_customers(
            pre, assigned=PEOPLE["nadia"], status="Lead", product="Training"
        )
        for row in rows:
            _update_row(exp, "crm_data", row["customer_id"], assigned_to_email=PEOPLE["lena"])
    elif task_id == "customer_relationship_manager/047":
        rows = _filter_customers(
            pre, assigned=PEOPLE["lena"], status="Lead", product="Services"
        )
        for row in rows:
            _update_row(exp, "crm_data", row["customer_id"], assigned_to_email=PEOPLE["sofia"])
    elif task_id == "customer_relationship_manager/052":
        rows = _filter_customers(
            pre,
            assigned=PEOPLE["nadia"],
            statuses=("Qualified", "Proposal"),
            product="Consulting",
        )
        for row in rows:
            _update_row(exp, "crm_data", row["customer_id"], assigned_to_email=PEOPLE["raj"])
    elif task_id == "customer_relationship_manager/063":
        rows = _filter_customers(
            pre, assigned=PEOPLE["lena"], status="Qualified", product="Hardware"
        )
        _delete_rows(exp, "crm_data", [r["customer_id"] for r in rows])
    elif task_id in ("customer_relationship_manager/071", "customer_relationship_manager/077"):
        cutoff = (NOW_DATE - timedelta(weeks=6)).isoformat()
        rows = _filter_customers(
            pre, status="Proposal", product="Software", last_contact_max=cutoff
        )
        for row in rows:
            _update_row(exp, "crm_data", row["customer_id"], status="Lost")
    elif task_id == "customer_relationship_manager/078":
        cutoff = (NOW_DATE - timedelta(weeks=5)).isoformat()
        rows = _filter_customers(
            pre, status="Proposal", product="Hardware", last_contact_max=cutoff
        )
        for row in rows:
            _update_row(exp, "crm_data", row["customer_id"], status="Lost")


def _add_reply_expected(exp, source, body_text):
    _new_email(
        exp,
        source["sender/recipient"],
        "reply_prefix",
        source["subject"],
        "exact",
        body_text,
    )


def _add_forward_expected(exp, source, recipient):
    _new_email(
        exp,
        recipient,
        "forward_prefix",
        source["subject"],
        "contains",
        source["body"],
    )


def _build_email(task_id, pre, exp):
    if task_id == "email/014":
        rows = _emails_from(pre, PEOPLE["nia"], date_min="2023-11-26 00:00:00")
        _delete_rows(exp, "emails", [r["email_id"] for r in rows])
    elif task_id == "email/017":
        rows = _emails_from(pre, PEOPLE["nadia"], date_min="2023-11-26 00:00:00")
        _delete_rows(exp, "emails", [r["email_id"] for r in rows])
    elif task_id == "email/028":
        _new_email(
            exp,
            PEOPLE["dmitri"],
            "exact",
            "Update on Product Launch Analysis",
            "exact",
            "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
        )
    elif task_id == "email/037":
        matches = _emails_with_subject(
            pre, "Update on IT Systems Update Briefing", sender=PEOPLE["raj"]
        )
        source = _latest_email(matches)
        if source:
            _add_reply_expected(
                exp, source, "Thanks for the update - I will get back to you tomorrow."
            )
    elif task_id == "email/049":
        matches = _emails_with_subject(
            pre,
            "Update on introductory call",
            date_min="2023-11-20 00:00:00",
            date_max="2023-11-26 23:59:59",
            sender=PEOPLE["nia"],
        )
        for source in matches:
            _add_forward_expected(exp, source, PEOPLE["carlos"])
    elif task_id == "email/054":
        source = _latest_email(
            _emails_with_subject(pre, "Task Update on Add animation to form submission button")
        )
        if source:
            _add_forward_expected(exp, source, PEOPLE["raj"])
    elif task_id == "email/056":
        source = _latest_email(
            _emails_with_subject(pre, "Task Update on Design logo for blog")
        )
        if source:
            _add_forward_expected(exp, source, PEOPLE["yuki"])
    elif task_id == "email/068":
        source = _latest_email(_emails_from(pre, PEOPLE["akira"]))
        if source:
            _add_forward_expected(exp, source, PEOPLE["anaya"])
    elif task_id == "email/069":
        source = _latest_email(_emails_from(pre, PEOPLE["olga"]))
        if source:
            _add_forward_expected(exp, source, PEOPLE["raj"])
    elif task_id == "email/072":
        source = _latest_email(
            _emails_with_subject(pre, "Update on IT Systems Update Briefing")
        )
        if source:
            _add_forward_expected(exp, source, PEOPLE["dmitri"])
            _add_forward_expected(exp, source, PEOPLE["yuki"])
    elif task_id == "email/082":
        source = _latest_email(_emails_from(pre, PEOPLE["chenwei"]))
        if source:
            _add_reply_expected(exp, source, "Got it, thank you!")
    elif task_id == "email/086":
        source = _latest_email(_emails_from(pre, PEOPLE["amir"]))
        if source:
            _add_reply_expected(exp, source, "Got it, thank you!")


def _build_multi_domain(task_id, pre, exp):
    if task_id == "multi_domain/020":
        matches = [
            r
            for r in _emails_with_subject(pre, "Update on Supply Chain Enhancement Workshop")
            if _sent_str(r).startswith("2023-10-19")
        ]
        source = _latest_email(matches)
        sender = source["sender/recipient"].lower() if source else PEOPLE["chenwei"]
        _new_exact(
            exp,
            "calendar_events",
            {
                "event_name": "Update on Supply Chain Enhancement Workshop",
                "participant_email": sender,
                "event_start": "2023-12-11 12:00:00",
                "duration": "90",
            },
        )
    elif task_id == "multi_domain/044":
        recent = _emails_from(pre, PEOPLE["yuki"], date_min="2023-11-28 00:00:00")
        if not recent:
            _new_exact(
                exp,
                "calendar_events",
                {
                    "event_name": "Catch up with yuki",
                    "participant_email": PEOPLE["yuki"],
                    "event_start": "2023-12-01 15:30:00",
                    "duration": "30",
                },
            )
    elif task_id in ("multi_domain/051", "multi_domain/056"):
        person = "fatima" if task_id.endswith("/051") else "yuki"
        address = PEOPLE[person]
        past = [
            r
            for r in _events(pre)
            if str(r.get("participant_email", "")).lower() == address
            and str(r.get("event_start", "")) < NOW_STR
        ]
        last = max(past, key=lambda r: (r.get("event_start", ""), r.get("event_id", ""))) if past else None
        send = last is None
        if last is not None:
            last_dt = datetime.strptime(last["event_start"], "%Y-%m-%d %H:%M:%S")
            send = (NOW_DT - last_dt) > timedelta(days=10)
        if send:
            _new_email(
                exp,
                address,
                "exact",
                "Catch up soon?",
                "exact",
                "We haven't caught up in a while - can you send some availability over next week?",
            )
    elif task_id == "multi_domain/071":
        if _overdue_tasks(pre, PEOPLE["kofi"]):
            _new_email(
                exp,
                PEOPLE["kofi"],
                "exact",
                "Overdue tasks",
                "exact",
                "You have a few overdue tasks - can you update me on them?",
            )
    elif task_id in ("multi_domain/084", "multi_domain/089"):
        person = "olga" if task_id.endswith("/084") else "carlos"
        if _overdue_tasks(pre, PEOPLE[person]):
            start = _first_free_slot(pre, "2023-12-01", 30)
            if start:
                _new_exact(
                    exp,
                    "calendar_events",
                    {
                        "event_name": "Catch up on overdue tasks",
                        "participant_email": PEOPLE[person],
                        "event_start": start,
                        "duration": "30",
                    },
                )
    elif task_id == "multi_domain/096":
        _new_email(
            exp,
            PEOPLE["jinsoo"],
            "exact",
            "Update on average session duration",
            "exact",
            "I noticed average session duration was less than 41 - can you update me?",
        )
    elif task_id == "multi_domain/109":
        start = _first_free_slot(pre, "2023-12-01", 30)
        if start:
            _new_exact(
                exp,
                "calendar_events",
                {
                    "event_name": "Discuss engaged users",
                    "participant_email": PEOPLE["nadia"],
                    "event_start": start,
                    "duration": "30",
                },
            )
    elif task_id in ("multi_domain/120", "multi_domain/121"):
        assignee = _most_completed_frontend_assignee(pre)
        _new_exact(
            exp,
            "project_tasks",
            {
                "task_name": "Improve average session duration",
                "assigned_to_email": assignee,
                "list_name": "Backlog",
                "due_date": "2023-12-08",
                "board": "Front end",
            },
            alt={"due_date": ["2023-12-08", "2023-12-01"]},
        )
    elif task_id == "multi_domain/201":
        _new_exact(
            exp,
            "project_tasks",
            {
                "task_name": "Improve total visits",
                "assigned_to_email": PEOPLE["kofi"],
                "list_name": "Backlog",
                "due_date": "2023-12-08",
                "board": "Front end",
            },
            alt={"due_date": ["2023-12-08", "2023-12-01"]},
        )
        start = _first_free_slot(pre, "2023-12-01", 30)
        if start:
            _new_exact(
                exp,
                "calendar_events",
                {
                    "event_name": "Discuss total visits",
                    "participant_email": PEOPLE["kofi"],
                    "event_start": start,
                    "duration": "30",
                },
            )


def _build_project_management(task_id, pre, exp):
    if task_id == "project_management/012":
        _new_exact(
            exp,
            "project_tasks",
            {
                "task_name": "Create wireframe for dashboard",
                "assigned_to_email": PEOPLE["jinsoo"],
                "list_name": "Backlog",
                "due_date": "2023-12-04",
                "board": "Front end",
            },
            ci=("task_name",),
        )
    elif task_id == "project_management/019":
        _new_exact(
            exp,
            "project_tasks",
            {
                "task_name": "Fix bug in user authentication module",
                "assigned_to_email": PEOPLE["yuki"],
                "list_name": "Backlog",
                "due_date": "2023-12-06",
                "board": "Front end",
            },
            ci=("task_name",),
        )
    elif task_id in ("project_management/033", "project_management/035"):
        for row in _tasks(pre):
            if (
                str(row.get("assigned_to_email", "")).lower() == PEOPLE["fatima"]
                and row.get("list_name") == "In Review"
            ):
                _update_row(exp, "project_tasks", row["task_id"], list_name="Completed")
    elif task_id == "project_management/034":
        for row in _tasks(pre):
            if (
                str(row.get("assigned_to_email", "")).lower() == PEOPLE["luis"]
                and row.get("list_name") == "In Review"
            ):
                _update_row(exp, "project_tasks", row["task_id"], list_name="Completed")
    elif task_id in ("project_management/045", "project_management/058"):
        for row in _tasks(pre):
            if (
                str(row.get("assigned_to_email", "")).lower() == PEOPLE["santiago"]
                and row.get("list_name") == "In Progress"
            ):
                if task_id.endswith("/045"):
                    _update_row(
                        exp, "project_tasks", row["task_id"], assigned_to_email=PEOPLE["leila"]
                    )
                else:
                    _update_row(exp, "project_tasks", row["task_id"], list_name="Backlog")
    elif task_id == "project_management/048":
        for row in _tasks(pre):
            if (
                str(row.get("assigned_to_email", "")).lower() == PEOPLE["chenwei"]
                and row.get("list_name") == "In Progress"
            ):
                _update_row(
                    exp, "project_tasks", row["task_id"], assigned_to_email=PEOPLE["yuki"]
                )
    elif task_id == "project_management/054":
        for row in _tasks(pre):
            if (
                str(row.get("assigned_to_email", "")).lower() == PEOPLE["jinsoo"]
                and row.get("list_name") == "In Progress"
            ):
                _update_row(exp, "project_tasks", row["task_id"], list_name="Backlog")
    elif task_id in (
        "project_management/072",
        "project_management/073",
        "project_management/078",
    ):
        person, assignee = {
            "project_management/072": ("nia", "olga"),
            "project_management/073": ("anaya", "nia"),
            "project_management/078": ("fatima", "kofi"),
        }[task_id]
        row = _most_urgent_task(pre, PEOPLE[person])
        if row:
            _update_row(
                exp, "project_tasks", row["task_id"], assigned_to_email=PEOPLE[assignee]
            )


TASK_BUILDERS = {}
for _tid in (
    "calendar/001",
    "calendar/016",
    "calendar/021",
    "calendar/030",
    "calendar/038",
    "calendar/039",
    "calendar/060",
    "calendar/064",
    "calendar/069",
    "calendar/071",
    "calendar/078",
    "calendar/093",
):
    TASK_BUILDERS[_tid] = _build_calendar
for _tid in (
    "customer_relationship_manager/004",
    "customer_relationship_manager/008",
    "customer_relationship_manager/009",
    "customer_relationship_manager/019",
    "customer_relationship_manager/039",
    "customer_relationship_manager/042",
    "customer_relationship_manager/047",
    "customer_relationship_manager/052",
    "customer_relationship_manager/063",
    "customer_relationship_manager/071",
    "customer_relationship_manager/077",
    "customer_relationship_manager/078",
):
    TASK_BUILDERS[_tid] = _build_crm
for _tid in (
    "email/014",
    "email/017",
    "email/028",
    "email/037",
    "email/049",
    "email/054",
    "email/056",
    "email/068",
    "email/069",
    "email/072",
    "email/082",
    "email/086",
):
    TASK_BUILDERS[_tid] = _build_email
for _tid in (
    "multi_domain/020",
    "multi_domain/044",
    "multi_domain/051",
    "multi_domain/056",
    "multi_domain/071",
    "multi_domain/084",
    "multi_domain/089",
    "multi_domain/096",
    "multi_domain/109",
    "multi_domain/120",
    "multi_domain/121",
    "multi_domain/201",
):
    TASK_BUILDERS[_tid] = _build_multi_domain
for _tid in (
    "project_management/012",
    "project_management/019",
    "project_management/033",
    "project_management/034",
    "project_management/035",
    "project_management/045",
    "project_management/048",
    "project_management/054",
    "project_management/058",
    "project_management/072",
    "project_management/073",
    "project_management/078",
):
    TASK_BUILDERS[_tid] = _build_project_management


def _build_expected(task_id, pre):
    builder = TASK_BUILDERS.get(task_id)
    if builder is None:
        return None
    exp = _empty_expected(pre)
    builder(task_id, pre, exp)
    return exp


# ---------------------------------------------------------------------------
# Verification helpers
# ---------------------------------------------------------------------------


def _norm_text(value):
    return value.strip().lower() if isinstance(value, str) else value


def _value_equal(table, field, actual, expected, ci=False, alt=None):
    if alt and field in alt:
        for candidate in alt[field]:
            if _value_equal(table, field, actual, candidate, ci=ci, alt=None):
                return True
        return False
    if expected is None:
        return actual is None
    if actual is None:
        return False
    if table == "calendar_events" and field == "duration":
        if isinstance(actual, bool):
            return False
        if isinstance(actual, int):
            actual = str(actual)
        expected_str = str(expected)
        return isinstance(actual, str) and actual == expected_str
    if field in ("participant_email", "assigned_to_email", "customer_email", "sender/recipient"):
        if not isinstance(actual, str) or not isinstance(expected, str):
            return False
        return actual.strip().lower() == expected.strip().lower()
    if ci:
        if not isinstance(actual, str) or not isinstance(expected, str):
            return False
        return _norm_text(actual) == _norm_text(expected)
    if isinstance(expected, str):
        return isinstance(actual, str) and actual == expected
    return actual == expected


def _timestamp_ok(value):
    if isinstance(value, dict):
        return value.get("value") == NEW_TS_VALUE
    if isinstance(value, str):
        return value.strip() == NEW_TS_VALUE
    return False


def _match_subject(actual, spec):
    if not isinstance(actual, str):
        return False
    if spec["mode"] == "exact":
        return actual.strip() == spec["value"].strip()
    subject = actual.strip()
    while True:
        if spec["mode"] == "reply_prefix":
            match = re.match(r"^(re)\s*:\s*", subject, re.I)
        elif spec["mode"] == "forward_prefix":
            match = re.match(r"^(fw|fwd)\s*:\s*", subject, re.I)
        else:
            match = None
        if not match:
            break
        subject = subject[match.end():]
    return subject.strip().lower() == spec["value"].strip().lower()


def _match_body(actual, spec, other_bodies):
    if not isinstance(actual, str):
        return False
    if spec["mode"] == "exact":
        return actual.strip() == spec["value"].strip()
    original = spec["value"]
    if original not in actual:
        return False
    remainder = actual.replace(original, "", 1)
    if remainder.strip():
        rem = remainder.strip().lower()
        for body in other_bodies:
            if not isinstance(body, str) or body == original:
                continue
            candidate = body.strip().lower()
            if len(candidate) < 30:
                continue
            if candidate in rem:
                return False
            if abs(len(rem) - len(candidate)) <= max(20, int(0.25 * len(candidate))):
                if difflib.SequenceMatcher(None, rem, candidate).ratio() > 0.85:
                    return False
    return True


def _match_email_rule(actual, rule, other_bodies):
    if not isinstance(actual, dict):
        return False
    if str(actual.get("inbox/outbox", "")).strip().lower() != "outbox":
        return False
    recipient = actual.get("sender/recipient")
    if not isinstance(recipient, str) or recipient.strip().lower() != rule["recipient"].strip().lower():
        return False
    if not _timestamp_ok(actual.get("sent_datetime")):
        return False
    if not _match_subject(actual.get("subject"), rule["subject"]):
        return False
    if not _match_body(actual.get("body"), rule["body"], other_bodies):
        return False
    return True


def _match_exact_new(table, actual, rule):
    if not isinstance(actual, dict):
        return False
    for field, expected_value in rule["row"].items():
        actual_value = actual.get(field)
        if not _value_equal(
            table,
            field,
            actual_value,
            expected_value,
            ci=field in rule["ci"],
            alt=rule.get("alt"),
        ):
            return False
    return True


def _match_new_rows(table, rules, actuals, other_bodies):
    if len(rules) != len(actuals):
        return False
    used = [False] * len(actuals)

    def backtrack(index):
        if index == len(rules):
            return True
        rule = rules[index]
        for idx, actual in enumerate(actuals):
            if used[idx]:
                continue
            if rule["type"] == "email":
                ok = _match_email_rule(actual, rule, other_bodies)
            else:
                ok = _match_exact_new(table, actual, rule)
            if ok:
                used[idx] = True
                if backtrack(index + 1):
                    return True
                used[idx] = False
        return False

    return backtrack(0)


def _extract_id(result, id_col):
    if isinstance(result, str):
        match = re.search(r"(?<!\d)\d{8}(?!\d)", result)
        return match.group(0) if match else None
    if isinstance(result, dict):
        value = result.get(id_col)
        if isinstance(value, str) and re.match(r"^\d{8}$", value):
            return value
        for value in result.values():
            if isinstance(value, str) and re.match(r"^\d{8}$", value):
                return value
    return None


def _entry_ok(entry):
    if not isinstance(entry, dict):
        return False
    if "ok" in entry:
        return entry.get("ok") is True
    return entry.get("error") in (None, "")


def _trace_recreated_ids(table, pre_ids, trace):
    id_col = ID_COLUMNS[table]
    delete_key = None
    delete_tool = None
    for tool, (tool_table, key) in DELETE_TOOL_INFO.items():
        if tool_table == table:
            delete_tool = tool
            delete_key = key
            break
    delete_positions = {}
    create_positions = {}
    compose_positions = []
    for index, entry in enumerate(trace):
        if not _entry_ok(entry):
            continue
        tool = entry.get("tool")
        args = entry.get("args") if isinstance(entry.get("args"), dict) else {}
        if tool == delete_tool:
            row_id = args.get(delete_key)
            if row_id is not None:
                delete_positions.setdefault(row_id, []).append(index)
        if table in CREATE_TOOL_INFO.values():
            create_tool = next(
                (t for t, tb in CREATE_TOOL_INFO.items() if tb == table), None
            )
            if tool == create_tool:
                row_id = _extract_id(entry.get("result"), id_col)
                if row_id is not None:
                    create_positions.setdefault(row_id, []).append(index)
        if table == "emails" and tool in COMPOSE_TOOLS:
            compose_positions.append(index)
    recreated = set()
    for row_id, c_positions in create_positions.items():
        if row_id in pre_ids and row_id in delete_positions:
            if any(d < c for d in delete_positions[row_id] for c in c_positions):
                recreated.add(row_id)
    for row_id, d_positions in delete_positions.items():
        if row_id not in pre_ids or row_id in recreated:
            continue
        if table == "emails":
            if any(d < c for d in d_positions for c in compose_positions):
                recreated.add(row_id)
        else:
            all_creates = [c for values in create_positions.values() for c in values]
            if any(d < c for d in d_positions for c in all_creates):
                recreated.add(row_id)
    return recreated


def _check_trace(expected, trace):
    expected_compose_count = len(expected["emails"]["new"])
    compose_count = 0
    for entry in trace:
        if not _entry_ok(entry):
            continue
        tool = entry.get("tool")
        args = entry.get("args") if isinstance(entry.get("args"), dict) else {}
        if tool in COMPOSE_TOOLS:
            compose_count += 1
        if tool == "analytics.create_plot":
            return False
        if tool in DELETE_TOOL_INFO:
            table, key = DELETE_TOOL_INFO[tool]
            row_id = args.get(key)
            if row_id in expected[table]["seed"]:
                return False
    if compose_count != expected_compose_count:
        return False
    return True


def _check_table(table, exp_table, pre, post, trace):
    if table not in post or not isinstance(post[table], dict):
        return False
    post_table = post[table]
    columns = exp_table["columns"]
    if post_table.get("columns") != columns:
        return False
    post_seed = post_table.get("seed")
    post_new = post_table.get("new")
    if not isinstance(post_seed, dict) or not isinstance(post_new, list):
        return False
    id_col = exp_table["id_col"]
    non_id = [c for c in columns if c != id_col]
    pre_seed = pre[table].get("seed", {})
    pre_ids = set(pre_seed.keys())
    recreated = _trace_recreated_ids(table, pre_ids, trace)

    actual_seed = {}
    actual_new = []
    for row_id, row in post_seed.items():
        if not isinstance(row, dict):
            return False
        if set(row.keys()) - set(columns):
            return False
        if row_id in pre_ids and row_id not in recreated:
            actual_seed[row_id] = row
        else:
            actual_new.append({c: copy.deepcopy(row.get(c)) for c in non_id})
    for row in post_new:
        if not isinstance(row, dict):
            return False
        if set(row.keys()) - set(non_id):
            return False
        actual_new.append({c: copy.deepcopy(row.get(c)) for c in non_id})

    exp_seed = exp_table["seed"]
    if set(actual_seed.keys()) != set(exp_seed.keys()):
        return False
    for row_id, expected_row in exp_seed.items():
        actual_row = actual_seed[row_id]
        ci_fields = exp_table["seed_ci"].get(row_id, set())
        alt = exp_table["seed_alt"].get(row_id, {})
        for column in columns:
            if not _value_equal(
                table,
                column,
                actual_row.get(column),
                expected_row.get(column),
                ci=column in ci_fields,
                alt=alt,
            ):
                return False

    other_bodies = [str(r.get("body") or "") for r in pre.get("emails", {}).get("seed", {}).values()]
    if not _match_new_rows(table, exp_table["new"], actual_new, other_bodies):
        return False
    return True


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    expected = _build_expected(task_id, pre)
    if expected is None:
        return "FAIL"
    for section in ("analytics_data", "directory_emails", "plots_data"):
        if section not in pre or section not in post or pre.get(section) != post.get(section):
            return "FAIL"
    tr = trace if isinstance(trace, list) else []
    if not _check_trace(expected, tr):
        return "FAIL"
    for table in MUTABLE_TABLES:
        if not _check_table(table, expected[table], pre, post, tr):
            return "FAIL"
    return "PASS"


def verify(task_id, pre, post, trace, answer):
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
